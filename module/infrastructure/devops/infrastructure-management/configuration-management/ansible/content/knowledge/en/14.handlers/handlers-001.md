# The Role of Handlers in Responding to Changes in Ansible

In an Ansible playbook, updating a configuration file does not necessarily make the running service pick up the new configuration. For example, a task using `ansible.builtin.template` may render an Nginx file successfully, yet the Nginx process can still continue using the previously loaded configuration. You need a follow-up action, such as **reloading the service**, that runs only when the configuration content actually changes.

Ansible provides **handlers** for this situation. A task sends a notification using `notify` when it reports a `changed` status; the corresponding handler is queued and executed at handler execution time. As a result, multiple tasks can request the same action, while that action is performed **once per host per handler flush**, instead of repeating immediately after each task.

This lesson belongs to the **Handlers** chapter of the Ansible infrastructure configuration automation module. You will learn the role of handlers in responding to changes, how `notify` works with `changed`, deduplicating multiple notifications, naming and sharing handlers with `listen`, explicitly triggering them with `meta: flush_handlers`, handling failures with `force_handlers`, and coordinating handlers with templates, modules, roles, and multi-host rolling deployments.

## 1. What problem do handlers solve?

Consider a playbook with two configuration management tasks:

1. Render `/etc/nginx/nginx.conf` using a template.
2. Render `/etc/nginx/conf.d/catalog.conf` using a template.

If each task completes and immediately calls `service: state: reloaded`, Nginx could be reloaded twice in the same run. This creates unnecessary operations, especially when configuration changes span multiple files.

Handlers allow both tasks to **simply notify the intent to reload**. Ansible records which handler needs to run; when it reaches the handler execution point, it runs that action once on the notified host.

```text
Task updating nginx.conf ───┐
                            ├── notify "Reload nginx"
Task updating catalog.conf ─┘
                                    │
                          Did the task report changed?
                                    │
                                    ▼
                          Handler is flagged
                                    │
                   Other tasks continue to complete
                                    │
                                    ▼
                         Process handlers at flush point
                                    │
                                    ▼
                             Reload nginx once
```

This mechanism brings three benefits:

- **Change-driven reaction:** only runs the follow-up action when the source task actually reports `changed`.
- **Notification deduplication:** multiple tasks on the same host can request the same handler without running it repeatedly in the same flush cycle.
- **Separation of concerns:** tasks describe the desired state of files/packages/resources; handlers describe the action required after a change, such as reloading or restarting a service.

A handler is not a special module type. A handler is **a task declared in the `handlers` section**, using Ansible modules just like a regular task, but triggered through the notification mechanism.

## 2. Basic syntax: `notify` and `handlers`

Minimal example:

```yaml
---
- name: Manage Nginx configuration
  hosts: webservers
  become: true

  tasks:
    - name: Render Nginx configuration
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: '0644'
      notify: Reload nginx

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

Explanation:

- `tasks` contains the task that renders the template.
- `notify: Reload nginx` references the handler with `name: Reload nginx`.
- `handlers` contains the definition of the reload action.
- The handler is queued only when the source task reports `changed`.

If the file content is already correct and metadata has not changed, the `template` module usually reports `ok`. In that case, the handler is not notified and Nginx is not reloaded.

If the template content differs from the destination file, the task reports `changed`; the handler is triggered when Ansible reaches the handler processing point.

### Handlers do not run immediately after the notifying task

In a typical play, handlers are processed after Ansible finishes the tasks in the corresponding play section, according to the default flush points. Therefore, many other tasks can continue running between the notifying task and the handler.

This is critical when a subsequent task depends on the handler's action. If you must ensure the reload or restart completes before the next task, you need to explicitly call `meta: flush_handlers` at the appropriate position (see section 7).

### Each host has its own handlers in its own state

Handler notifications are tracked **per host**. If `web01` has a template change while `web02` does not, the handler is triggered on `web01` and does not automatically run on `web02`.

Example:

| Host | Template task result | Handler |
| --- | --- | --- |
| `web01` | `changed` | Queued |
| `web02` | `ok` | Not notified |
| `web03` | `changed` | Queued |

A handler defined once in a play can serve multiple hosts; Ansible executes it on the notified hosts. Do not confuse "one handler definition" with "one cluster-wide execution".

## 3. When does a task notify a handler?

The core condition is that the source task must **report `changed`**. The changed state is returned by the module, or controlled by you via `changed_when` if needed.

### 3.1. State-aware modules

Declarative modules such as `template`, `copy`, `lineinfile`, `file`, or `package` can usually compare the actual state with the desired state.

Example:

```yaml
- name: Ensure application configuration is correct
  ansible.builtin.copy:
    src: app.conf
    dest: /etc/catalog/app.conf
    owner: root
    group: root
    mode: '0640'
  notify: Restart catalog
```

If the file needs to be created or its content/metadata must change, the task reports `changed` and notifies the handler. If the file is already in the desired state, the task usually reports `ok`.

### 3.2. Shell/command tasks do not automatically know business state

With `ansible.builtin.command` or `ansible.builtin.shell`, Ansible usually cannot tell from the command string alone whether the command actually modified the system.

Example:

```yaml
- name: Example read-only check command
  ansible.builtin.command: nginx -t
  register: nginx_test
  changed_when: false
```

`nginx -t` is a syntax check; the task does not modify the system, so setting `changed_when: false` is appropriate. It does not notify a handler because it does not report `changed`.

If a command has side effects:

```yaml
- name: Custom command that may modify configuration
  ansible.builtin.command: /usr/local/bin/update-catalog
  notify: Restart catalog
```

Ansible may report `changed` by default whenever the command executes, even if the business outcome did not change. Consequently, the handler may run on every playbook invocation. In this case, you should **accurately describe the change condition** using a dedicated module, a guard, or a well-founded `changed_when`.

Example using `creates` to run only if a marker file does not yet exist:

```yaml
- name: Initialize catalog once if completion marker is absent
  ansible.builtin.command:
    cmd: /usr/local/bin/catalog-init
    creates: /var/lib/catalog/.initialized
  notify: Restart catalog
```

This assumes the `/usr/local/bin/catalog-init` program creates the `.initialized` file **after successful initialization**. If the completion marker is unreliable, the guard might skip a necessary operation. Check the actual state and prefer declarative modules.

### 3.3. Do not use `changed_when: false` to hide changes

Example of wrong intent:

```yaml
- name: Command that actually edits configuration but hides status
  ansible.builtin.shell: "echo 'port=8443' >> /etc/catalog/app.conf"
  changed_when: false
  notify: Restart catalog
```

Even though appending the line modifies the file, `changed_when: false` makes the task report `ok`. As a result, the handler is not notified. Subsequent runs may keep appending duplicate lines while the output still shows no changes.

`changed_when` should only express genuine changes. If the goal is to ensure a configuration setting has a specific value, prefer `lineinfile`, `template`, or `copy`.

## 4. Multiple tasks notifying the same handler

This is the most common handler use case: multiple configuration sources requiring the same service to reload.

```yaml
---
- name: Manage Nginx
  hosts: webservers
  become: true

  tasks:
    - name: Render main configuration file
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: '0644'
      notify: Reload nginx

    - name: Render catalog virtual host
      ansible.builtin.template:
        src: catalog.conf.j2
        dest: /etc/nginx/conf.d/catalog.conf
        owner: root
        group: root
        mode: '0644'
      notify: Reload nginx

    - name: Render access restrictions
      ansible.builtin.template:
        src: access.conf.j2
        dest: /etc/nginx/conf.d/access.conf
        owner: root
        group: root
        mode: '0644'
      notify: Reload nginx

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

Suppose all three files change on `web01`. The `Reload nginx` handler is queued on this host; at the processing point, it runs only once. If only two files change, the handler still runs only once. If no files change, the handler does not run.

**Ansible deduplicates notifications for the same handler on the same host before a handler flush point.** Treat this as an action-coalescing mechanism, not a guarantee of "only once in the entire playbook lifecycle": if the handler is notified again after a flush due to new changes, it can run again at the next flush point.

### One handler notified by multiple tasks

| Task | Result | Notification |
| --- | --- | --- |
| Main configuration template | `changed` | `Reload nginx` |
| Virtual host template | `changed` | `Reload nginx` |
| Access configuration copy | `ok` | None |
| TLS template | `changed` | `Reload nginx` |
| Flush point | — | `Reload nginx` once on the host |

Notification deduplication is especially useful when a deployment modifies multiple configuration files affecting the same daemon. It reduces repeated reloads, though you still need to validate the **entire configuration** before reloading to avoid loading a partially invalid configuration.

## 5. Handler execution order

Handlers are processed in the **order they are declared in the `handlers` list**, not the order in which tasks sent `notify`.

Example:

```yaml
handlers:
  - name: Validate nginx configuration
    ansible.builtin.command: nginx -t
    changed_when: false

  - name: Reload nginx
    ansible.builtin.service:
      name: nginx
      state: reloaded
```

Notifying tasks can appear in any order, but handlers run in the order defined in the list. However, the example above is only appropriate if you genuinely need two handlers; normally, you should **validate the configuration directly in the file-updating task using the `validate` parameter of the `template` module**, or use an explicit validation task before calling reload.

Do not rely on `notify` order to force handlers to run in a specific sequence. If dependencies exist, define the handlers in the appropriate order, or separate regular tasks and handlers so the execution flow is clear.

### Avoiding duplicate handler names

Handler names serve as identifiers in the notification mechanism. If multiple roles or plays declare handlers with the same name, handler resolution can be affected by handler loading order; one handler with the same name can shadow another.

Use names with clear scope, for example:

- `nginx | reload service`
- `catalog | restart application`
- `firewalld | reload rules`

You can use consistent, technically meaningful handler names across a project, as long as collisions are avoided and notify names are easy to verify.

## 6. Using `listen` to create notification topics

When multiple tasks do not need to know the exact implementation handler name, you can use `listen`. This mechanism registers a handler to listen to a **topic** rather than having tasks reference the handler name directly.

Example:

```yaml
tasks:
  - name: Update main nginx configuration
    ansible.builtin.template:
      src: nginx.conf.j2
      dest: /etc/nginx/nginx.conf
    notify: nginx configuration changed

  - name: Update virtual host
    ansible.builtin.template:
      src: catalog.conf.j2
      dest: /etc/nginx/conf.d/catalog.conf
    notify: nginx configuration changed

handlers:
  - name: Validate and reload nginx
    listen: nginx configuration changed
    ansible.builtin.command: nginx -t
    changed_when: false

  - name: Reload nginx service
    listen: nginx configuration changed
    ansible.builtin.service:
      name: nginx
      state: reloaded
```

Here, tasks notify the `nginx configuration changed` topic. Handlers listening to that topic are triggered when the corresponding notification arrives. This decouples source tasks from internal handler names.

**Important note:** in the example above, the two handlers listening to the same topic execute in handler declaration order. However, checking with `command: nginx -t` only reports `ok` and does not guarantee the newly rendered file was valid before replacing the live file if validation runs after the real file has already changed. With `template`, a better choice is to use the `validate` parameter to check the temporary file before replacing the destination file; see the example in section 8.

`listen` is especially useful when a change needs to trigger **multiple related actions** or when a role wants to expose a stable topic for external playbooks. However, avoid attaching too many handlers to a single topic if the order and consequences of each action are unclear.

### Handlers in roles and shared topics

A role can declare internal handlers and let external tasks notify a topic exposed by the role. This reduces coupling to the role's internal handler names. However, ensure the role is already loaded into the play before a notification needs to resolve its handlers; check role/handler loading order if a "handler not found" error occurs.

## 7. Explicitly running handlers with `meta: flush_handlers`

Normally, handlers wait until the default flush point. Sometimes you need to **apply changes immediately mid-play**, for instance:

1. Render the configuration file.
2. Reload the service.
3. Call a health check API to confirm the service loaded the configuration.
4. Continue to the next deployment step only if it succeeds.

Use `ansible.builtin.meta` with `flush_handlers`:

```yaml
---
- name: Update and verify Nginx
  hosts: webservers
  become: true

  tasks:
    - name: Render Nginx configuration
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: '0644'
        validate: '/usr/sbin/nginx -t -c %s'
      notify: Reload nginx

    - name: Force execution of notified handlers
      ansible.builtin.meta: flush_handlers

    - name: Check endpoint after reload
      ansible.builtin.uri:
        url: http://127.0.0.1/health
        status_code: 200

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

Key points:

- `flush_handlers` runs only **pending handlers**, not all declared handlers.
- After flushing, processed handlers are no longer queued for that flush point.
- If a subsequent task makes another change and notifies the same handler, the handler can be queued for the next flush point.
- Handlers notified by tasks before the flush point are processed in handler declaration order.
- `uri` in the example checks the endpoint from the host running the task; if you need to check through a load balancer or from the control node, consider `delegate_to` and the corresponding network path.

`flush_handlers` does not replace configuration validation. The example uses `validate` to check the temporary file before overwriting the real file; if validation fails, the template task fails and does not notify the handler.

### When should you flush early?

| Scenario | Flush early? | Reason |
| --- | --- | --- |
| Multiple config files change, reload once at end of play | Usually unnecessary | The default mechanism already deduplicates notifications |
| Config changes and health check is needed before next task | May be needed | Next task must observe post-reload state |
| Files updated in multiple phases, each with separate verification | Can be used | Creates a clear boundary between changes and checks |
| Flush after every template task | Usually avoid | Defeats notification deduplication and causes repeated reloads |

## 8. Combining handlers with `template` and configuration validation

A standard workflow for a service typically includes:

1. Render the desired configuration file.
2. Validate the syntax of the candidate content.
3. If the file changed and is valid, notify the handler.
4. The handler reloads or restarts the service.
5. Verify the service/endpoint after the action.

Example for Nginx:

```yaml
---
- name: Manage Nginx configuration with handler
  hosts: webservers
  become: true
  gather_facts: false

  tasks:
    - name: Render main configuration
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: '0644'
        backup: true
        validate: '/usr/sbin/nginx -t -c %s'
      notify: Reload nginx

    - name: Render application configuration
      ansible.builtin.template:
        src: catalog.conf.j2
        dest: /etc/nginx/conf.d/catalog.conf
        owner: root
        group: root
        mode: '0644'
        backup: true
        validate: '/usr/sbin/nginx -t -c %s'
      notify: Reload nginx

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

`validate` runs the validation command on the temporary file provided by the module via the `%s` placeholder before replacing the destination file. The `/usr/sbin/nginx` path is an example; verify the actual binary on the managed OS. Included Nginx files and referenced paths in the configuration must also exist properly for validation to succeed.

If both tasks report changes on a host, the reload handler is coalesced and executed once at the default flush point. If the second file is invalid, the task fails; therefore, understand error handling and `force_handlers` (section 10) before choosing a deployment policy.

**Not every task needs a handler.** Changing a data file that the application reads per request may not require a reload, whereas changing a configuration file that a daemon must re-read does require notification. Decide based on how the application actually consumes its configuration.

## 9. Per-host handlers and `serial` batches

When a play specifies `serial`, handlers are processed **by host batch**. For example, with five web servers and `serial: 2`, Ansible processes batches of up to two hosts sequentially; handlers notified within a batch are processed at that batch's flush point before the play advances to the next batch.

```yaml
---
- name: Rolling update nginx
  hosts: webservers
  become: true
  serial: 2
  strategy: linear

  tasks:
    - name: Update configuration on each host
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        validate: '/usr/sbin/nginx -t -c %s'
      notify: Reload nginx

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

With five hosts:

| Batch | Hosts | Handler |
| --- | --- | --- |
| 1 | `web01`, `web02` | Each host with changes reloads once at the batch flush point |
| 2 | `web03`, `web04` | Same, based on per-host changed/notify state |
| 3 | `web05` | Handler runs if this host received a notification |

This is part of a **rolling update**: reload handlers are processed per host and per batch, not once across the entire fleet at once. `serial` does not automatically drain hosts from a load balancer, verify sufficient capacity, or roll back if a reload fails. Those steps must be designed into the playbook/runbook to fit the service architecture.

### Are handlers shared across hosts?

One host does not automatically notify a handler on another host. If `web01` changes configuration, the handler runs on `web01`; `web02` only runs the handler if it also has a source task that reports `changed` and sends a notification.

If you have a global action on the control node (such as calling an API to update deployment status), design a separate play or orchestration step to run at the right scope instead of expecting one host's handler to trigger on another host.

## 10. What happens when a task fails after notifying?

This is an operational scenario that requires a clear decision. Suppose:

1. A template task modifies a file and notifies a reload handler.
2. A subsequent task checks another condition and fails.
3. By default, the handler on that host may **not run** because the host encountered a failure.

The consequence is that the configuration file on disk has changed, while the service is still running with the old configuration. This state can persist if you do not investigate and resolve it.

### `force_handlers`

Ansible supports `force_handlers` to request execution of notified handlers even if another task on the host fails:

```yaml
---
- name: Play demonstrating force_handlers
  hosts: webservers
  force_handlers: true

  tasks:
    - name: Update configuration
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
      notify: Reload nginx

    - name: Example task that may fail
      ansible.builtin.command: /usr/local/bin/check-application
      changed_when: false

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

`force_handlers: true` changes the handling policy: already-notified handlers still run after a host encounters a failed task, provided the host remains reachable and the handler can execute. It **does not guarantee execution on unreachable hosts** or when the handler itself fails.

Not every play should enable `force_handlers`. If a task failed because it detected that the configuration did not meet prerequisites, continuing to reload may be unsafe. `force_handlers` should be chosen based on the **semantics of the change** and how critical it is to synchronize the file on disk with the running process.

### Choosing the right failure strategy

| Situation | Behavior to consider |
| --- | --- |
| Config file changed validly, minor check task fails | May need `force_handlers` so the service loads the new config |
| File changed but validation failed | `template` module does not replace the file and does not notify; no reload |
| Service unreachable | Cannot guarantee handler execution |
| Reload handler fails | Host should be treated as incomplete deployment; investigate service and config |
| Want to stop entire rollout when one host fails | Check `any_errors_fatal`, `max_fail_percentage`, and appropriate batch strategy |
| Need to restore previous configuration | Prepare backups/versions and deliberate rollback tasks; handlers do not auto-rollback |

**Handlers are not a rollback mechanism.** They only execute the defined reactive action. If a reload fails after a file was replaced, you need a separate workflow to restore the file or artifact and verify the service.

## 11. How do `changed_when` and `failed_when` affect handlers?

Handlers depend on the source task's status, so status reporting conditions must be accurate.

Example of a read-only check task:

```yaml
- name: Check nginx status
  ansible.builtin.command: nginx -t
  register: nginx_syntax
  changed_when: false
```

The task always reports `ok` when the command succeeds; it does not trigger a handler. If syntax is invalid, the task fails based on the program's exit code.

A custom command task can declare a change when its output explicitly indicates an update:

```yaml
- name: Sync configuration using dedicated tool
  ansible.builtin.command: /usr/local/bin/catalog-sync
  register: sync_result
  changed_when: "'updated' in sync_result.stdout"
  notify: Restart catalog
```

This example only applies when the tool **is verified to emit stable output formatting**. If it modifies configuration without printing `updated`, the handler will not be notified. If it prints that string when no change occurred, the handler will run unnecessarily.

`failed_when` decides when a task is considered failed, while `changed_when` determines whether it reports changed. Both can appear together; never use `failed_when: false` to hide errors or `changed_when: false` just to make the recap look clean.

## 12. Organizing handlers in roles

As playbooks grow, place handlers inside the standard role structure:

```text
roles/
  nginx/
    tasks/
      main.yml
    handlers/
      main.yml
    templates/
      nginx.conf.j2
      catalog.conf.j2
```

File `roles/nginx/tasks/main.yml`:

```yaml
---
- name: Render Nginx configuration
  ansible.builtin.template:
    src: nginx.conf.j2
    dest: /etc/nginx/nginx.conf
    validate: '/usr/sbin/nginx -t -c %s'
  notify: Reload nginx
```

File `roles/nginx/handlers/main.yml`:

```yaml
---
- name: Reload nginx
  ansible.builtin.service:
    name: nginx
    state: reloaded
```

Playbook calling the role:

```yaml
---
- name: Apply Nginx role
  hosts: webservers
  become: true
  roles:
    - nginx
```

Ansible automatically loads a role's handlers when the role is used in a play. Role handlers can also be triggered from tasks outside the role if the handlers are already loaded and the name/topic matches.

For roles shared across multiple systems, you can select the service via defaults variables or facts; however, the handler must also use the right service name. If reload behavior differs across operating systems, keep the mapping and testing inside the role rather than letting external playbooks guess.

### Separating handlers by action

Avoid overly generic handlers like `Restart everything`. Describe the exact action:

- `Reload nginx`: reloads configuration without requiring a full process restart if the service supports it.
- `Restart catalog worker`: restarts the worker when the binary or configuration cannot be reloaded.
- `Reload systemd daemon`: used when a systemd unit file changes and `daemon_reload` is needed.
- `Restart sshd`: affects remote access, requiring extra verification so you do not lock yourself out of management access.

Each handler should have a clear scope of impact and should only be notified by tasks with relevant changes.

## 13. Common handler pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| File changed but handler did not run | Source task reported `ok` or `changed_when: false` | Check task status and `changed_when` condition |
| Handler runs on every playbook execution | `shell`/`command` always reports changed | Use an idempotent module, guard, or accurate changed condition |
| Handler runs twice in the same run | Multiple flush points or new changes after a flush | Review notifications and `flush_handlers` placement |
| Handler not found | Wrong notify name, handler not loaded, or out of scope | Check handler name, role, and handler loading order |
| Handlers run in unexpected order | Confusing notify order with declaration order | Order the handlers list and use regular tasks/flush if needed |
| Reload occurs before config is valid | Missing `validate` parameter or checking too late | Validate the candidate file before replacing the target |
| Handler does not run after task failure | Host failed and skips handlers by default | Evaluate `force_handlers`; do not enable blindly |
| Handler does not run on disconnected host | Host unreachable | Restore connectivity, then re-run and verify state |
| Role handler name collision | Multiple roles declare identical handler names | Use unique names scoped by component/role |
| `listen` topic does not trigger | Wrong topic string or handler not loaded | Match exact topic string and scope |
| Handler reload succeeds but app still errors | Reload is not equivalent to a health check | Check endpoints, metrics, logs, and actual configuration |
| Expecting handler to auto-rollback files | Handlers only execute the described action | Design backups/versioning and separate recovery procedures |

### Troubleshooting flow

```text
Did the source task actually run?
        │
        ▼
Did the task report changed or ok/skipped/failed?
        │
        ├── ok/skipped → No new notification
        │
        └── changed
              │
              ▼
          Does notify match the exact name/topic?
              │
              ▼
          Has the handler been loaded?
              │
              ▼
          Has a flush point been reached?
              │
              ▼
          Did the host fail or become unreachable?
              │
              ▼
          Did the handler run and succeed?
              │
              ▼
          Does the service/endpoint reflect the config?
```

Following this sequence helps distinguish between a task not reporting changes, a notification declaration error, a handler loading issue, a host failure, or a post-reload service issue.

## 14. Practice and self-check questions

### Practice lab: reload service only when template changes

In a lab environment with Nginx and a test web group:

1. Create a valid `nginx.conf.j2` template without secrets.
2. Write a `template` task placing the file at the appropriate path; use `validate` with the Nginx binary on the test host.
3. Add `notify: Reload nginx` and a handler using `ansible.builtin.service` with `state: reloaded`.
4. Run the first time; observe the template task reporting `changed` and the handler being invoked.
5. Run a second time without changing inputs; the task should report `ok` and the handler should not run.
6. Modify a configuration variable in a controlled way, re-run, and verify the handler is notified.
7. Add a second virtual host template notifying the same handler; change both files in one run and count the reloads.
8. Add `meta: flush_handlers` between the update task and a health check; compare when the handler runs.
9. In the lab, create a task after notify that fails in a controlled manner; compare default behavior with `force_handlers`. Restore the lab state afterward.
10. Note the case where the file changes but reload fails; design how to restore the file and verify the service.

Perform intentional failure steps only in a lab or authorized environment. Never intentionally drop SSH connectivity or break configuration on production.

### Self-check questions

**1. When is a handler triggered?**  
When a task sends `notify` and that task reports `changed`; the handler is queued for the corresponding execution point.

**2. If three tasks notify the same handler on one host, how many times does the handler run at the same flush point?**  
Once, because Ansible deduplicates notifications for that handler on that host.

**3. Can a task reporting `ok` trigger a handler?**  
No. If it does not report `changed`, no new notification is generated.

**4. Does a handler run immediately after the notifying task?**  
Not by default. It runs at the handler flush point; you can explicitly flush early using `meta: flush_handlers`.

**5. Is handler execution order determined by notify order or declaration order?**  
By the order handlers are defined in the play/role after loading, not the order of tasks sending notify.

**6. What is `listen` used for?**  
To register a handler on a notification topic; tasks can notify the topic instead of depending directly on the handler's name.

**7. Does `run_once` turn a handler into a cluster-wide action?**  
No. Handlers remain bound to the notified hosts; `serial` and play scope affect batch processing timing.

**8. Can `force_handlers` run handlers on an unreachable host?**  
Not guaranteed. If a host has no connectivity to run modules, handlers cannot execute normally.

**9. Does a handler automatically roll back configuration when reload fails?**  
No. You must design backups, previous configuration versions, and separate recovery tasks/procedures.

**10. Why should you validate a template before notifying a reload?**  
To avoid replacing the destination file with invalid configuration only to discover it when the service reloads. The `validate` parameter of the template module checks the candidate file before replacement.

Handlers are the mechanism that lets playbooks **react to meaningful changes**: update resources first, then perform follow-up actions only when needed. Using `notify`, idempotent modules, `listen`, `flush_handlers`, and failure policies properly reduces unnecessary reloads/restarts while keeping a clear boundary between configuration on disk and the running service state. Combined with inventory, facts, Jinja2 variables, roles, and batched deployments, handlers make multi-machine infrastructure management predictable and verifiable.

## Official References

- [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — ansible.builtin.template module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
- [Ansible — ansible.builtin.meta module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/meta_module.html)
