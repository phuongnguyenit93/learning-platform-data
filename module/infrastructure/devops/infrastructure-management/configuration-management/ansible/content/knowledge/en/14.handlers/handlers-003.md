# Understanding Execution Timing and Notification Deduplication

## Lesson Objectives

In Ansible, one task may update a configuration file while another needs to restart a service to load the new configuration. If the configuration task made no changes, restarting the service is unnecessary. **Handlers** solve this through a mechanism that receives notifications (`notify`) from tasks that report changes and runs at the appropriate point.

After this lesson, you will be able to:

- Explain the handler lifecycle: notified, queued, deduplicated, and executed at the end of a play.
- Use `notify` to trigger handlers only when a task reports `changed`.
- Distinguish the number of times tasks send notifications from the number of times a handler actually runs on each host.
- Understand handler execution order, per-host scope, and why a handler may run at a different time than the notifying task.
- Use `listen` so multiple handlers subscribe to a single notification topic; design stable topic names.
- Explicitly flush the queue with `meta: flush_handlers` when a subsequent task requires the handler's outcome.
- Handle handler behavior when tasks fail, using `force_handlers`, `changed_when`, and conditions.
- Build playbooks testable on localhost and then safely apply them to real services in Ansible infrastructure configuration automation.

## 1. What problem do handlers solve?

Suppose a playbook manages two configuration files for a web service. When a file changes, the service needs to reload. If files do not change, reloading is pointless and can cause disruption.

If you call the service module directly after each copy, the playbook may restart the service multiple times:

```yaml
tasks:
  - name: Copy web configuration
    ansible.builtin.copy:
      src: files/site.conf
      dest: /etc/example/site.conf
    notify: Reload web service

  - name: Copy TLS configuration
    ansible.builtin.copy:
      src: files/tls.conf
      dest: /etc/example/tls.conf

  - name: Restart service directly
    ansible.builtin.service:
      name: example-web
      state: restarted
```

The final task runs every time the playbook reaches it, even if no files changed. Handlers connect **actual changes** to **reactive actions**:

```text
Task copying configuration file
       |
       | changed?
       +---- no ----------------------> Do not notify
       |
       +---- yes ---- notify ---------+
                                      |
Other task notifies same handler -----+
                                      |
                                      v
                               Handler queue
                                      |
                         End of play or flush_handlers
                                      |
                                      v
                               Handler runs
                               (once per host in
                                processing batch)
```

A handler is typically used for tasks such as:

- Reloading/restarting a service after configuration files are updated.
- Running a cache-refresh command after a component changes.
- Reloading daemon configuration after file modifications.
- Triggering a conditional reaction step after one or more tasks report changes.

**Principle:** tasks describe the desired state change; handlers describe the reaction required when that change actually occurs.

## 2. Handler structure in a playbook

Handlers are declared in the `handlers:` section at the play level, alongside `tasks:`:

```yaml
---
- name: Manage web service
  hosts: web
  become: true
  gather_facts: false

  tasks:
    - name: Copy configuration file
      ansible.builtin.copy:
        src: files/site.conf
        dest: /etc/example/site.conf
        owner: root
        group: root
        mode: "0644"
      notify: Reload example web

  handlers:
    - name: Reload example web
      ansible.builtin.service:
        name: example-web
        state: reloaded
```

Key points:

- The task sends a notification with `notify: Reload example web`.
- The handler is named `Reload example web`; the name must match the notified name when calling by name.
- The handler does not execute immediately on the `notify` line; Ansible queues it.
- If the copy task returns `ok` because the file is already correct, the handler is not notified.
- If the copy task returns `changed`, the handler is notified and will run at handler execution time.

Handler names should be concise, describe the action, and be unique within the play. Avoid reusing the same handler name for two different actions, as handlers are tracked by name and can collide.

## 3. When does a task send notify?

**A task notifies a handler only when the task executes and reports `changed: true`.** This condition prevents handlers from running unnecessarily.

| Task status | Sends notify? | Explanation |
| --- | --- | --- |
| `changed` | Yes | Task reported creating/updating state |
| `ok` | No | Task succeeded without changing state |
| `skipped` | No | Task did not execute due to conditions or skipping |
| `failed` | Not as a successful change result | Task failed; not treated as a completed change to notify |
| `unreachable` | No | Task could not execute successfully on the host |

Example:

```yaml
tasks:
  - name: Ensure application directory
    ansible.builtin.file:
      path: /opt/example
      state: directory
      mode: "0755"
    notify: Refresh application

handlers:
  - name: Refresh application
    ansible.builtin.debug:
      msg: "Application directory changed; refresh requested."
```

On the first run, if the directory does not exist, the task reports `changed` and invokes the handler. On subsequent runs, if the directory and mode already match, the task usually reports `ok`, so the handler does not run.

**Handlers do not re-verify what the task changed.** They react purely to the changed status Ansible receives from the task. Therefore, using `changed_when: true` on a read-only command can cause handlers to run unnecessarily. Conversely, misplacing `changed_when: false` on a task that actually makes changes can prevent required handlers from running.

## 4. Notification deduplication: a handler notified multiple times still runs once

Suppose three tasks update three different files and all notify the same handler:

```yaml
tasks:
  - name: Copy main configuration
    ansible.builtin.copy:
      src: files/main.conf
      dest: /etc/example/main.conf
    notify: Reload example service

  - name: Copy upstream configuration
    ansible.builtin.copy:
      src: files/upstream.conf
      dest: /etc/example/upstream.conf
    notify: Reload example service

  - name: Copy TLS configuration
    ansible.builtin.copy:
      src: files/tls.conf
      dest: /etc/example/tls.conf
    notify: Reload example service

handlers:
  - name: Reload example service
    ansible.builtin.service:
      name: example
      state: reloaded
```

If all three tasks report changes on the same host, the `Reload example service` handler is queued only once. When processing handlers, Ansible runs it **once on that host**, instead of reloading three times.

| Task results on one host | Notifications generated | Handler executions in the queue flush |
| --- | ---: | ---: |
| All three tasks `changed` | 3 | 1 |
| Two tasks `changed`, one `ok` | 2 | 1 |
| One task `changed`, two `skipped` | 1 | 1 |
| All three tasks `ok` | 0 | 0 |
| All three tasks `skipped` | 0 | 0 |

This is **per-handler notification deduplication per host**. If a play runs across 10 hosts and all 10 have changes, the handler normally runs once on each notified host, not once globally for the whole play.

### 4.1. Handler queues are per host

Each host maintains its own execution state and notifications. Example:

| Host | Copy task result | Handler queued? |
| --- | --- | --- |
| `web01` | `changed` | Yes |
| `web02` | `ok` | No |
| `web03` | `changed` | Yes |

When it is time to run handlers, Ansible executes the handler on `web01` and `web03`; `web02` does not run it. Do not assume that because one host changed, every host in the group also needs a reload.

### 4.2. One handler receiving multiple notifications

A handler can be notified by multiple tasks. Either the handler name matches or the tasks notify the same `listen` topic. Ansible deduplicates duplicate notifications targeting the same handler in the current queue.

Deduplication does not ignore differences across hosts: the same handler may run on some hosts while not running on others.

## 5. When do handlers run?

By default, handlers are processed **at the end of each play**, after the play's regular tasks finish. Ansible does not run a handler immediately when the notifying task finishes.

Example:

```yaml
---
- name: Update configuration and verify
  hosts: web
  gather_facts: false

  tasks:
    - name: Update first file
      ansible.builtin.debug:
        msg: "Simulate first configuration update"
      changed_when: true
      notify: Reload service

    - name: Run another task before handler
      ansible.builtin.debug:
        msg: "This task runs before the handler by default."

    - name: Update second file
      ansible.builtin.debug:
        msg: "Simulate second configuration update"
      changed_when: true
      notify: Reload service

    - name: Continue normal task sequence
      ansible.builtin.debug:
        msg: "Normal tasks finish before handler."

  handlers:
    - name: Reload service
      ansible.builtin.debug:
        msg: "Handler runs at the end of this play."
```

In this example, `changed_when: true` is used to simulate changing tasks to observe the handler lifecycle; in real configurations, use changed status that accurately reflects actual actions.

Expected sequence:

1. The first task reports `changed` and notifies the handler.
2. The next task runs; the handler has not run yet.
3. The second task notifies the same handler; the notification is deduplicated.
4. Remaining regular tasks in the play complete.
5. The handler runs once on notified hosts.

### 5.1. Multiple plays in the same playbook

Handlers are processed at the end of **their respective play**, rather than waiting for the entire playbook to finish. If a playbook contains:

```yaml
- name: Configure web
  hosts: web
  tasks:
    - name: Update configuration
      ansible.builtin.copy:
        src: files/site.conf
        dest: /etc/example/site.conf
      notify: Reload web
  handlers:
    - name: Reload web
      ansible.builtin.service:
        name: example-web
        state: reloaded

- name: Verify application
  hosts: web
  tasks:
    - name: Check application
      ansible.builtin.debug:
        msg: "The next play starts after prior play handlers are processed."
```

Handlers from the first play are processed before the next play begins. This is helpful when the next play needs the service to have loaded the new configuration. However, if the first play has host limits or a host fails, review the actual host scope and error-handling policy.

## 6. Handler execution order

Handlers run in the **order they are defined in the handlers section**, not the order in which tasks sent notifications.

Example:

```yaml
tasks:
  - name: Update config
    ansible.builtin.debug:
      msg: "changed"
    changed_when: true
    notify:
      - Restart application
      - Reload proxy

handlers:
  - name: Reload proxy
    ansible.builtin.debug:
      msg: "1 - Reload proxy"

  - name: Restart application
    ansible.builtin.debug:
      msg: "2 - Restart application"
```

Although the task lists `Restart application` before `Reload proxy` in `notify`, the handlers execute in handler declaration order: `Reload proxy` first, then `Restart application`.

Therefore, if execution order has operational dependencies, arrange the handlers section explicitly or design appropriate topics/dependencies. Never use the order of items in `notify` to assume execution order.

### 6.1. Handlers declared via roles and includes

In playbooks using roles, handlers can be loaded from role handler files. Handlers with identical names can be shadowed according to handler loading rules; therefore, use namespaced names, such as:

- `webserver : reload nginx`
- `database : reload postgresql`
- `monitoring : refresh agent`

When designing reusable roles, `listen` topics are often more stable than forcing external tasks to know internal role handler names.

## 7. Using listen so multiple handlers subscribe to one topic

Instead of notifying a handler name directly, a task can send a **topic**. Multiple handlers can subscribe to that topic with `listen`.

```yaml
tasks:
  - name: Copy configuration
    ansible.builtin.copy:
      src: files/site.conf
      dest: /etc/example/site.conf
    notify: example service changed

handlers:
  - name: Reload web service
    ansible.builtin.service:
      name: example-web
      state: reloaded
    listen: example service changed

  - name: Refresh monitoring metadata
    ansible.builtin.debug:
      msg: "Monitoring metadata refresh requested."
    listen: example service changed
```

When the task reports `changed`, both handlers listening to `example service changed` are queued for processing on that host. Each handler keeps its own lifecycle and deduplication state.

Benefits:

- Tasks only need to know the **operational event**: service configuration changed.
- Roles can provide one or more reactive handlers without coupling tasks to each handler's internal name.
- Multiple components can react to the same event, such as reloading the application and refreshing monitoring metadata.

### 7.1. Listen topic vs. handler name

In the example:

- The handler name is `Reload web service`.
- The listened topic is `example service changed`.
- The task notifies the topic without calling the handler name.

Topic names should be stable, semantically unique, and independent of implementation details. Avoid overly generic names like `changed` or `restart` that could collide with other handlers.

### 7.2. When to use handler name vs. listen?

| Approach | Advantage | Use when |
| --- | --- | --- |
| `notify: Reload web service` | Explicit specific handler | Small playbook with a single reaction |
| `notify: example service changed` with `listen` | Decouples tasks from handlers, supports multiple consumers | Roles/collections, multiple reactions to one event |

A handler can have its own name and also listen to a topic. Tasks can notify either the handler name or the topic by design. Avoid notifying both the handler name and topic if they refer to the same handler in the same queue, as it adds no extra effect.

## 8. Explicitly running the queue with meta: flush_handlers

Sometimes you need handlers to run **mid-play**, for instance updating configuration, requesting a service reload, and then running a service health-check task right afterward.

Use:

```yaml
- name: Update service configuration
  ansible.builtin.copy:
    src: files/app.conf
    dest: /etc/example/app.conf
  notify: Reload example service

- name: Flush all notified handlers now
  ansible.builtin.meta: flush_handlers

- name: Verify service after reload
  ansible.builtin.command:
    argv:
      - /usr/bin/systemctl
      - is-active
      - example-web
  register: service_state
  changed_when: false
```

When Ansible encounters `meta: flush_handlers`, all pending handlers on the corresponding host are processed in declaration order. The next task runs after that queue is processed.

**Flushing does not run all handlers unconditionally.** Only handlers that have been notified and are currently pending will run. If no task reported `changed`, flushing does not reload the service.

### 8.1. After flushing, new tasks can notify again

A play can have multiple update waves:

1. Task group A notifies a handler.
2. `flush_handlers` runs pending handlers.
3. Task group B modifies configuration and notifies again.
4. A later flush or the end of play processes the new notifications.

This is useful if a later step requires the reloaded service before proceeding. However, each flush can trigger another reload; use it only when dependencies genuinely require it.

### 8.2. Flush is per host, not a cluster-wide restart command

Handlers still execute only on notified hosts. If only `web01` changed, flushing does not reload `web02`. This mechanism is crucial when deploying across grouped machines or during rolling updates.

## 9. What happens when a task fails after notify?

By default, if a host receives a handler notification and then **another task on that same host fails**, Ansible normally skips pending handlers on that host. The goal is to avoid reacting on a host left in an incomplete error state.

Example:

```yaml
tasks:
  - name: Update application config
    ansible.builtin.copy:
      src: files/app.conf
      dest: /etc/example/app.conf
    notify: Reload application

  - name: A later task fails
    ansible.builtin.command:
      argv:
        - /usr/bin/false

handlers:
  - name: Reload application
    ansible.builtin.debug:
      msg: "Would reload application"
```

If the `copy` task reports `changed` and the `false` task fails, the host enters a failed state; pending handlers may be skipped by default. The system may now have a new configuration file while the service has not loaded it. This is a situation that playbook design must address.

### 9.1. force_handlers

You can set `force_handlers: true` at the play level:

```yaml
- name: Update and apply service configuration
  hosts: web
  force_handlers: true
  tasks:
    - name: Update config
      ansible.builtin.copy:
        src: files/app.conf
        dest: /etc/example/app.conf
      notify: Reload application

    - name: A later task fails
      ansible.builtin.command:
        argv:
          - /usr/bin/false

  handlers:
    - name: Reload application
      ansible.builtin.service:
        name: example
        state: reloaded
```

With `force_handlers: true`, notified handlers can still execute even when another task on the host fails. This can be configured at the play level or via corresponding Ansible settings.

**Limitation:** `force_handlers` cannot execute handlers on unreachable hosts (`UNREACHABLE`). Nor does it turn an un-notified handler into one that runs. Evaluate whether reloading during an incomplete deployment is safe before enabling this option.

### 9.2. Choosing a policy per service

| Situation | Approach |
| --- | --- |
| New file is valid, unrelated check task fails | Handler may need to run so the service does not keep stale config |
| File may be incomplete or prerequisite task failed | Do not automatically force reload without validation |
| Host loses connection after notify | Cannot rely on `force_handlers` to run remotely |
| Playbook includes config validation | Validate before allowing reload; use proper task/handler ordering |

For critical services, a better approach is validating syntax before replacing the file using the `validate` parameter of `copy`/`template` (if supported by the tool), or clearly separating validation and apply steps.

## 10. Handlers, changed_when, and failed_when

Handlers depend on the `changed` status of the notifying task. Therefore, use `changed_when` and `failed_when` carefully.

### 10.1. changed_when: false prevents notify

Read-only command example:

```yaml
- name: Read service version
  ansible.builtin.command:
    argv:
      - /usr/bin/example
      - --version
  register: version_result
  changed_when: false
  notify: Refresh service
```

The task is marked unchanged, so no notification is emitted even though the command ran. If you mistakenly put `changed_when: false` on a task that actually updates configuration, the handler will not run as expected.

### 10.2. Conditional changed_when

If a command manages changes internally and Ansible cannot infer the state, you can specify it explicitly:

```yaml
- name: Run configuration command
  ansible.builtin.command:
    argv:
      - /usr/local/bin/app-config
      - apply
  register: config_result
  changed_when: "'updated' in config_result.stdout"
  notify: Reload application
```

In this example, the task reports `changed` and notifies only when the output contains `updated`. The condition must reflect the tool's real output; never pick an arbitrary string just to force a handler to trigger.

### 10.3. failed_when is not a notify mechanism

`failed_when` determines whether a task result is considered failed; it does not replace `changed` logic. A task that does not fail but has `changed: false` still will not notify. A task with `changed: true` followed by the host entering a failed state may cause the handler to be skipped under default policy.

## 11. Handlers can use variables and become

Handlers are Ansible tasks, so they can use modules, variables, conditions, and privilege escalation just like regular tasks.

```yaml
handlers:
  - name: Reload selected daemon
    ansible.builtin.service:
      name: "{{ service_name }}"
      state: reloaded
    become: true
    when: service_name is defined
```

When using variables in handlers:

- Variables are resolved in the host and handler execution context.
- If a variable is mandatory, validate it before sending `notify`; do not wait until the end of the play for the handler to discover missing data.
- The same handler can run on multiple hosts with different variable values.
- For secrets, avoid printing them in output and apply appropriate `no_log` policies.

If a handler must run on a specific host or be delegated, clearly define the originating host, the delegated host, and where the service actually runs. `notify` is raised in the context of the task's host; do not assume one host's notification automatically triggers a reaction on another host.

## 12. Handlers in roles and collections

When organizing automation into roles, tasks and handlers are typically separated:

```text
roles/
└── webserver/
    ├── tasks/
    │   └── main.yml
    ├── handlers/
    │   └── main.yml
    ├── templates/
    │   └── site.conf.j2
    └── defaults/
        └── main.yml
```

In `roles/webserver/tasks/main.yml`:

```yaml
- name: Deploy site configuration
  ansible.builtin.template:
    src: site.conf.j2
    dest: /etc/example/site.conf
    owner: root
    group: root
    mode: "0644"
  notify: webserver : reload service
```

In `roles/webserver/handlers/main.yml`:

```yaml
- name: Reload webserver service
  ansible.builtin.service:
    name: example-web
    state: reloaded
  listen: webserver : reload service
```

Namespaced topics help avoid collisions when multiple roles are loaded together. You can also use full handler names following Ansible rules, though `listen` separates the role's event interface from internal action names.

**Note:** Role-provided handlers can only be notified once the role/handler has been loaded into the play in the proper order. If a task notifies a handler name not yet known to Ansible, a handler-not-found or unhandled-notify error will occur. Structure role/include order and topic names clearly to avoid this.

## 13. Self-contained lab on localhost: observing notify and deduplication

This example does not require SSH to a real machine. It uses `debug` and `changed_when: true` to **simulate tasks with changes**, strictly to observe the handler mechanism. Do not force `changed` this way on read-only tasks or in real configurations.

Create `handlers-lab.yml`:

```yaml
---
- name: Observe timing and notify deduplication
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Simulate first config change
      ansible.builtin.debug:
        msg: "First configuration updated"
      changed_when: true
      notify: Apply service reaction

    - name: Simulate second config change
      ansible.builtin.debug:
        msg: "Second configuration updated"
      changed_when: true
      notify: Apply service reaction

    - name: Simulate a task with no change
      ansible.builtin.debug:
        msg: "Nothing changed here"
      changed_when: false
      notify: Apply service reaction

    - name: Normal task before handlers
      ansible.builtin.debug:
        msg: "Normal task runs before the handler."

  handlers:
    - name: Print one merged reaction
      ansible.builtin.debug:
        msg: "Handler executed once after two notifications."
      listen: Apply service reaction
```

Run:

```bash
ansible-playbook -i localhost, handlers-lab.yml
```

Expected results to observe:

1. The first two tasks report `changed`; both notify the same topic.
2. The third task reports `ok` due to `changed_when: false`, so it adds no notification.
3. The last regular task runs before the handler.
4. The handler executes once on localhost at the end of the play.

This simulates the notify flow without starting or reloading a real service. When using a service module, you need an environment with a service manager and appropriate privileges.

### 13.1. Testing flush_handlers

Replace the tasks section with:

```yaml
tasks:
  - name: Simulate configuration update
    ansible.builtin.debug:
      msg: "Configuration changed"
    changed_when: true
    notify: Apply service reaction

  - name: Flush handler queue
    ansible.builtin.meta: flush_handlers

  - name: Task after flush
    ansible.builtin.debug:
      msg: "This runs after handler."
```

Keep the `handlers:` section as in the previous example. The expected result is that the handler prints its message **before** `Task after flush`. Remove `flush_handlers`, and the handler will run after regular tasks at the end of the play.

### 13.2. Testing notify deduplication across multiple hosts

You can create a logical localhost inventory with multiple aliases to learn about scope, bearing in mind each alias counts as a separate inventory host. In real deployments, use managed nodes with separate connections to observe per-host handler execution. The rule is: each host has its own queue; duplicate notifications for the same handler on one host are deduplicated, while other hosts with changes still run their own handlers.

## 14. Troubleshooting common handler errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Task reports `changed` but handler does not run | A task failed after notify and handler was skipped due to failed host; handler not loaded; wrong notify name/topic | Check per-host logs, handler/`listen` name, and failure policy |
| Copy task reports `ok` so handler does not run | File already has expected content/metadata | This is expected behavior; verify if file actually needs changes |
| Handler runs multiple times in one play | Different handlers triggered, or multiple flush/re-notify cycles | Check exactly which handler ran and where flushes occur |
| Handler runs at end of play instead of after notify | That is the default | Add `meta: flush_handlers` if a later task needs the handler finished |
| Handlers run in unexpected order | Handlers execute in declaration order, not notify order | Reorder `handlers:` or design clear topics |
| One host reloads even though its file did not change | Task inaccurately reported `changed` or another task on that host notified | Check `changed_when`, all notifying tasks, and host results |
| Handler does not run on unreachable host | No connectivity to execute handler | Restore connection and handle the host via a separate procedure |
| Notify topic does not trigger handler | Topic name does not match `listen` or handler not loaded | Verify exact spelling, role order, and play scope |
| Handler notified from a loop task | Multiple items changed but the same handler is deduplicated | Useful behavior; handler normally runs once on the host |
| Using `force_handlers` still fails to handle disconnected host | Force cannot bypass `unreachable` status | Restore connectivity or plan separate host recovery |
| Handler reloads invalid config | Task notified before successful validation or validator missing | Validate before deploying/notifying; reload only valid files |
| `changed_when: false` stops service from reloading | Changing task was forced to report unchanged | Fix changed status logic to reflect real changes |

When debugging, start with three questions:

1. Did the notifying task actually report `changed` on that host?
2. Is the handler or topic loaded and spelled identically?
3. Did the host become `failed` or `unreachable` before handler processing time?

If all three answers match your design, inspect `when` conditions on handlers, `flush_handlers` tasks, handler order, and other notification sources.

## 15. Safe handler design workflow for real services

For a production service, organize the workflow in sequence:

1. **Render/copy configuration files** with proper paths and permissions.
2. **Validate files** with an appropriate tool before applying, if the module supports `validate`.
3. Only when files change successfully, **notify a meaningful topic** such as `example service config changed`.
4. Let handlers **reload** the service at the end of the play, avoiding multiple reloads across multiple files.
5. If the next task requires the service with the new configuration, insert `meta: flush_handlers` deliberately.
6. After the handler runs, verify status or health endpoints.
7. When rolling out across multiple hosts, combine `serial`, `max_fail_percentage`, host limits, and an appropriate rollback strategy; avoid arbitrary flushes that reload hosts prematurely.
8. Control `force_handlers`: enable only after assessing the impact of running handlers after an error.

Skeleton example:

```yaml
---
- name: Deploy validated service configuration
  hosts: web
  become: true
  serial: 1
  gather_facts: false

  tasks:
    - name: Install service configuration
      ansible.builtin.copy:
        src: files/example.conf
        dest: /etc/example/example.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
        validate: "/usr/bin/example-web --check-config %s"
      notify: Reload example web

    - name: Validate and apply queued changes before health check
      ansible.builtin.meta: flush_handlers

    - name: Check service state
      ansible.builtin.command:
        argv:
          - /usr/bin/systemctl
          - is-active
          - example-web
      changed_when: false
      register: web_state
      failed_when: web_state.rc != 0

  handlers:
    - name: Reload example web
      ansible.builtin.service:
        name: example-web
        state: reloaded
```

This is an illustrative skeleton; validator paths, service names, and reload capabilities depend on the actual software and configuration. Substitute valid values in a test environment first. If the `copy` module cannot run a suitable validation command, separate an explicit validation step before the task replaces the file.

### 15.1. Why not place a restart directly after every file?

If five configuration files affect one daemon, all five copy tasks can notify the same handler. Deduplicating notifications reloads the daemon once at the end of the play, reducing operations and avoiding reloading the service while configuration is only partially updated.

However, if the first file requires a reload before the next file can be processed, those are two intentional change phases. In that case, group the tasks and place a flush at the required boundary.

## 16. Self-check questions

Before running against a real service, check syntax and host list:

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff
```

Check mode only simulates modules that support it; service handlers and tasks depending on prior state may not fully reflect a real run. Diff output can expose sensitive file content, so control output or disable diff on tasks handling secrets.

1. When is a handler queued: when the task starts, when the task finishes, or only when the task reports `changed`?
2. If three tasks on the same host notify the same handler, how many times does the handler run in that processing phase?
3. Why might a handler run on `web01` but not on `web02`?
4. Where in a play do handlers run by default?
5. Why does handler execution order not necessarily follow the order in the `notify` list?
6. How does `listen` decouple tasks from handlers?
7. Does `meta: flush_handlers` run all handlers or only pending handlers?
8. After a flush, can a subsequent task notify a handler again?
9. When a task after `notify` fails, how are handlers handled by default?
10. Can `force_handlers: true` recover from an unreachable host?
11. Why can `changed_when: false` prevent a configuration task from triggering a handler?
12. When deploying a service, why validate configuration before reloading?
13. If a role needs to broadcast a notification to multiple consumers, should you use a direct handler name or a `listen` topic?
14. Why should handlers be designed per host rather than assuming one notification updates the entire cluster?

**Completion criteria:** You can accurately predict which hosts and when handlers will run, explain notification deduplication, choose between handler names and `listen` topics, flush explicitly when needed, and handle failures/`force_handlers` with proper risk assessment.

## References

- [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible — Defining handlers](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html#defining-handlers)
- [Ansible — Running handlers](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html#running-handlers)
- [Ansible — Handler insertion order](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html#handler-insertion-order)
- [Ansible — Error handling and force handlers](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — ansible.builtin.meta](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/meta_module.html)
- [Ansible — ansible.builtin.service](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/service_module.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
