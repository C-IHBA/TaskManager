document.addEventListener('DOMContentLoaded', function () {
    // Drag and drop
    var taskList = document.getElementById('task-list');
    if (taskList) {
        new Sortable(taskList, {
            animation: 150,
            ghostClass: 'blue-background-class',
            onEnd: function (evt) {
                var taskIds = [];
                var items = taskList.children;
                for (var i = 0; i < items.length; i++) {
                    taskIds.push(items[i].getAttribute('data-task-id'));
                }

                fetch('/update_task_priority', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({ task_ids: taskIds }),
                })
                .then(response => {
                    if (!response.ok) {
                        console.error('Failed to update task priority');
                    }
                });
            }
        });
    }

    // Dynamic background colors using CSS classes
    var today = new Date();
    today.setHours(0, 0, 0, 0); // Normalize today's date
    var taskItems = document.querySelectorAll('.list-group-item[data-task-id]');
    taskItems.forEach(function(item) {
        var endDateStr = item.dataset.endDate;
        if (endDateStr) {
            var endDate = new Date(endDateStr);
            var timeDiff = endDate.getTime() - today.getTime();
            var dayDiff = Math.ceil(timeDiff / (1000 * 3600 * 24));

            item.classList.remove('task-overdue', 'task-due-today', 'task-due-orange', 'task-due-yellow', 'task-due-green');

            if (dayDiff < 0) {
                item.classList.add('task-overdue');
            } else if (dayDiff <= 1) {
                item.classList.add('task-due-today');
            } else if (dayDiff <= 3) {
                item.classList.add('task-due-orange');
            } else if (dayDiff <= 7) {
                item.classList.add('task-due-yellow');
            } else {
                item.classList.add('task-due-green');
            }
        }
    });
});
