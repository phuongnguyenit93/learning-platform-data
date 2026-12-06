# Controlling Handler Order and Avoiding Name Collisions Across Roles in Ansible

In Ansible, multiple tasks can update configuration files related to the same service. If every task restarts the service immediately after writing a file, the playbook may cause multiple disruptions or restart while related files are not yet fully updated. **Handlers** solve this situation: tasks send a notification when they report `changed`, and handlers execute at the play's handler-processing point.

When a playbook uses multiple roles, handlers are not isolated in separate per-role namespaces. Ansible places them into a **shared play-level handler scope**. Therefore, duplicate handler names can cause one handler to shadow another; role loading order and handler definition order determine which handler gets selected. This lesson focuses on controlling order and naming so that a configuration change triggers the right action, the right number of times, at the right moment.

## Learning Objectives

After this lesson, you will be able to:

- Explain when handlers execute and why multiple notifications typically produce a single execution within the same flush cycle.
- Distinguish **notify** order from **handler definition** order.
- Describe handler loading order across `roles:`, the `handlers:` section, `import_role`, and `include_role`.
- Identify handler name collisions between roles and understand the rule that a later-loaded handler shadows an earlier one.
- Design unique handler names and use `listen` topics to decouple the notifier from concrete actions.
- Use `meta: flush_handlers` when handlers need to run early and understand the impact of task failures.
- Verify the notify/handler flow using a lab playbook on localhost.

## 1. Handlers operate on the notify mechanism

A handler is a special task invoked via notification. A task typically uses the `notify` keyword to signal a handler when the task **actually reports changed**:

```yaml
---
- name: Update web configuration
  hosts: web
  become: true
  tasks:
    - name: Create nginx configuration
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        mode: "0644"
      notify: Restart nginx service

  handlers:
    - name: Restart nginx service
      ansible.builtin.service:
        name: nginx
        state: restarted
```

If the template does not alter the destination content, the task usually reports `ok` and sends no notification. When the file changes, the task reports `changed`, the notification is queued, and the handler runs at the play's handler-processing point. This prevents unnecessary restarts.

```text
Configuration update task
       |
       | changed?
       +---- No --------> Do not notify handler
       |
       +---- Yes -------> Queue handler
                              |
                              v
                   Reach handler flush point
                              |
                              v
                       Handler executes
```

**Handlers do not run immediately after the notifying task.** By default, Ansible executes handlers at flush points within the play. This allows multiple tasks to update different files before restarting the service once.

## 2. Handler execution order

### 2.1. Handlers run in definition order, not notify order

Suppose a task notifies two handlers:

```yaml
tasks:
  - name: Update two config groups
    ansible.builtin.debug:
      msg: "Simulate config change"
    changed_when: true
    notify:
      - Restart database service
      - Reload web service

handlers:
  - name: Reload web service
    ansible.builtin.debug:
      msg: "Handler 1: reload web"

  - name: Restart database service
    ansible.builtin.debug:
      msg: "Handler 2: restart database"
```

When handlers are flushed, the execution order is **Reload web service first, Restart database service second**, because handlers are defined in that order in the `handlers` list. The `notify` list only specifies which handlers/topics are flagged to run; it does not reorder the handler list.

This matters when there are operational dependencies. If one handler must run before another, organize the handler list in the desired order or design an explicit coordinating handler. Do not try to control order by rearranging names in `notify`.

### 2.2. Multiple notifies to the same handler usually run only once

```yaml
tasks:
  - name: Update application config file
    ansible.builtin.debug:
      msg: "Simulate app file change"
    changed_when: true
    notify: Restart app service

  - name: Update proxy config file
    ansible.builtin.debug:
      msg: "Simulate proxy file change"
    changed_when: true
    notify: Restart app service

handlers:
  - name: Restart app service
    ansible.builtin.debug:
      msg: "Restart app once"
```

Two tasks can notify the same handler. Ansible deduplicates notifications in the queue for a flush cycle, so the handler runs only once instead of restarting twice. This is one of the main benefits of handlers.

After the handler has run, if a later task makes further changes and notifies again, the handler can run again at the next flush point. Do not interpret the deduplication rule as "a handler runs at most once per entire play".

### 2.3. Automatic flush points in a play

Ansible processes handlers after the major sections of a play in order:

1. After `pre_tasks`: runs handlers notified in the preparation section.
2. After `roles` and `tasks`: runs handlers notified in roles/tasks.
3. After `post_tasks`: runs handlers notified in the post-processing section.

```text
pre_tasks
   |
   +--> flush notified handlers
   |
roles:
   |
tasks:
   |
   +--> flush notified handlers
   |
post_tasks:
   |
   +--> flush notified handlers
   |
End of play
```

If the `roles:` section in a play notifies a handler, the handler is normally processed at the flush point after `tasks:`, not immediately after each individual role. Rules involving role dependencies, tags, and import/include are handled by Ansible according to the play's role execution order.

### 2.4. Running early with `meta: flush_handlers`

In some workflows, the next task requires the service to have already reloaded/restarted after a configuration update. In that case, use:

```yaml
tasks:
  - name: Update configuration
    ansible.builtin.template:
      src: templates/app.conf.j2
      dest: /etc/example/app.conf
    notify: Reload example app

  - name: Run notified handlers now
    ansible.builtin.meta: flush_handlers

  - name: Check endpoint after reload
    ansible.builtin.uri:
      url: http://127.0.0.1:8080/health
      status_code: 200
      return_content: true
```

`meta: flush_handlers` runs any handlers pending at that moment. After the flush, another task can notify the same handler again and it will run in the next cycle.

Avoid inserting `flush_handlers` after every task. Use it only at clear dependency boundaries, such as needing to reload configuration before checking an endpoint or proceeding with a deployment step.

## 3. Handlers share a common play-wide scope

This is a key point when organizing multiple roles:

**Handler names are not isolated inside each role's own namespace.** Handlers from roles, the play's `handlers:` section, and imported/included roles are all added to the play's handler scope in loading order.

Therefore, two roles both declaring:

```yaml
handlers:
  - name: Restart service
    ansible.builtin.service:
      name: service-a
      state: restarted
```

risk colliding if another role also defines a handler named `Restart service`. When names collide, **the last-loaded handler shadows earlier handlers with the same name**. A task notifying that name may invoke a handler from a different role than the task author intended.

### 3.1. Why duplicate names easily cause bugs

Suppose a play uses two roles:

```yaml
- name: Configure application machine
  hosts: app
  roles:
    - role: vendor.frontend
    - role: company.backend
  tasks:
    - name: Update configuration
      ansible.builtin.debug:
        msg: "File changed"
      changed_when: true
      notify: Restart service
```

`vendor.frontend` defines a `Restart service` handler for Nginx; `company.backend` also defines a `Restart service` handler for a Java application. Because handlers from both roles share play scope, the later-loaded handler can override the earlier one. The task cannot clearly express whether it wants to restart Nginx or Java using an ambiguous generic name.

The dangerous outcome is not necessarily a play error. The play may succeed while **performing the wrong action**. That is why handler names must be unique from the start.

### 3.2. Handler loading order into a play

According to current Ansible documentation, handlers are added to the shared scope in this order:

1. Handlers from roles declared under the play's `roles:`.
2. Handlers in the play's own `handlers:` section.
3. Handlers from roles loaded statically via `import_role` tasks.
4. Handlers from roles loaded dynamically via `include_role` tasks; these are only present at runtime after the include task executes.

With duplicate names, the handler loaded later in the sequence above is the one that can be notified and executed. With `include_role`, pay attention to when the include runs: before that point, the dynamically included role's handlers may not exist in the play yet.

```text
Play starts
    |
    v
Handlers from roles:
    |
    v
Play handlers
    |
    v
Handlers from import_role (static)
    |
    v
Did include_role task run?
    |
    +---- Yes ---> Load dynamic role handlers into scope
    |
    v
Tasks notify handlers
    |
    v
Duplicate handler names: later-loaded entry can shadow earlier one
```

Do not rely on this loading order as a role orchestration technique. Avoid duplicate names so the playbook does not depend on a subtle internal loading detail when new roles are added.

### 3.3. Notifying a handler inside a role using a qualified name

If you must call a specific role's handler whose name could collide, Ansible supports the form:

```yaml
- name: Notify frontend role handler
  ansible.builtin.debug:
    msg: "Frontend config changed"
  changed_when: true
  notify: "vendor.frontend : Restart service"
```

The format is `role_name : handler_name`. Replace `vendor.frontend` with the actual role name in the playbook. This is a clearer reference when calling a handler from a role; **defining unique handler names remains the best choice** to reduce cross-role coupling.

## 4. Naming handlers uniquely and clearly

A handler name should describe both the **action** and the **owning component**.

| Collision-prone name | Recommended name |
| --- | --- |
| `Restart service` | `frontend : Restart nginx` |
| `Reload config` | `backend_api : Reload gunicorn` |
| `Restart database` | `postgresql : Restart database` |
| `Reload proxy` | `edge_proxy : Validate and reload haproxy` |

For handler names, follow these guidelines:

- Prefix with the role or component name to ensure play-wide uniqueness.
- Explicitly state `restart`, `reload`, or `validate and reload` instead of generic names like `Update`.
- Avoid relying on runtime variables inside handler names. Ansible templates handler names early; if a variable is not yet available at templating time, the play may fail.
- Put configuration variables in the **handler's parameters**, such as `name: "{{ web_service_name }}"`, rather than inside the handler's `name:`.
- Keep handler names stable so notifying tasks and role documentation remain easy to follow.

Example:

```yaml
handlers:
  - name: company.web : Restart web service
    ansible.builtin.service:
      name: "{{ web_service_name | default('nginx') }}"
      state: restarted
```

The handler name has a role/component prefix; the variable is in the module parameter. If `web_service_name` could be wrong or empty, validate the value with `assert` or provide a sensible role default before the handler is invoked.

## 5. Using `listen` topics to decouple notifications from handler names

`listen` lets one or more handlers subscribe to the same **topic**. Tasks notify the topic; they do not need to know each handler's actual name.

```yaml
tasks:
  - name: Update frontend config
    ansible.builtin.debug:
      msg: "Frontend config changed"
    changed_when: true
    notify: Restart web stack

handlers:
  - name: frontend : Restart nginx
    ansible.builtin.debug:
      msg: "Restart nginx"
    listen: Restart web stack

  - name: backend : Restart application
    ansible.builtin.debug:
      msg: "Restart backend"
    listen: Restart web stack
```

When a task notifies `Restart web stack`, **all handlers listening to that topic** are queued. Handler names can differ and remain unique across the entire play.

### 5.1. Why topics are useful with multiple roles

Suppose a certificate change requires reloading both the proxy and the web service. The task owning the certificate only needs to notify one topic:

```yaml
tasks:
  - name: Update certificate bundle
    ansible.builtin.copy:
      src: files/site-chain.pem
      dest: /etc/example/tls/site-chain.pem
      mode: "0644"
    notify: Reload services using site certificate
```

Related roles can define their own handlers:

```yaml
# Inside role edge_proxy
handlers:
  - name: edge_proxy : Reload proxy
    ansible.builtin.service:
      name: nginx
      state: reloaded
    listen: Reload services using site certificate
```

```yaml
# Inside role application
handlers:
  - name: application : Reload web application
    ansible.builtin.service:
      name: catalog-web
      state: reloaded
    listen: Reload services using site certificate
```

Thus, the task does not depend on each role's internal handler names. When a new component is added that also needs reloading, you can add a listener for the topic without editing every task notifying that topic.

**Note:** `listen` topics also share play-wide scope and do not support templating in the topic name. Choose stable, clear topic names; avoid overly generic strings like `restart` that could unintentionally trigger unrelated components.

### 5.2. Notifying multiple handlers by name and by topic

A task can notify a list of handlers:

```yaml
notify:
  - edge_proxy : Validate proxy config
  - Reload services using site certificate
```

This can notify a named handler and a topic at the same time. Use a consistent pattern and avoid accidentally invoking the same handler via both name and topic unnecessarily. Ansible manages pending notifications; the cleanest design is choosing one notification point aligned with the meaning of the change.

## 6. Order when multiple handlers are notified together

When multiple handlers are notified in a play, Ansible runs them in **handler definition order**, including handlers triggered via `listen` topics. The order of topics in `notify` does not control execution order.

Example wanting to validate proxy syntax before reloading:

```yaml
handlers:
  - name: edge_proxy : Validate nginx configuration
    ansible.builtin.command:
      argv:
        - nginx
        - -t
    changed_when: false
    listen: Refresh edge proxy

  - name: edge_proxy : Reload nginx
    ansible.builtin.service:
      name: nginx
      state: reloaded
    listen: Refresh edge proxy
```

The validate handler is defined first, so it executes before the reload handler. If validation fails, the subsequent reload handler should not be treated as safe to continue. In real systems, perform validation before replacing the destination file using the `validate` parameter on supporting modules such as `template` or `copy`. When supported, this prevents invalid configuration from overwriting an active file.

## 7. Handlers and loops

If a task with a loop notifies a handler, any loop iteration reporting `changed` triggers the notification. Even if multiple items change, the same handler normally runs only once at the next flush:

```yaml
tasks:
  - name: Update configuration files
    ansible.builtin.template:
      src: "{{ item.src }}"
      dest: "{{ item.dest }}"
      mode: "0644"
    loop:
      - {src: app.conf.j2, dest: /etc/example/app.conf}
      - {src: proxy.conf.j2, dest: /etc/example/proxy.conf}
    notify: example : Reload service

handlers:
  - name: example : Reload service
    ansible.builtin.service:
      name: example
      state: reloaded
```

If at least one template reports `changed`, the handler is notified. If no items change, no new notification occurs. Loop task results are stored in `register.results` if registered; notifying a handler does not alter that structure.

When different services need different handlers, split the tasks or use clear topics/logic instead of assigning one generic handler that does not fit every item.

## 8. Handlers when a task fails

By default, if a host notifies a handler and a later task on that host fails, pending handlers may **not run on that host**. This avoids continuing to apply changes when the play has encountered an error, though it can leave the service with updated configuration on disk that has not yet been reloaded.

You can set `force_handlers: true` at the play level:

```yaml
- name: Update service with force handlers
  hosts: web
  force_handlers: true
  tasks:
    - name: Update file
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/example/app.conf
      notify: example : Reload app

    - name: Check step that may fail
      ansible.builtin.command:
        argv: ["/usr/local/bin/check-app-state"]

  handlers:
    - name: example : Reload app
      ansible.builtin.service:
        name: example
        state: reloaded
```

`force_handlers` causes notified handlers to still execute even when a task fails on the host. However, **unreachable hosts** or hosts without connectivity still cannot run handlers. Nor should `force_handlers` be enabled habitually: if a task failed due to an invalid configuration file, forcing a reload can take the service down. Use it only after carefully evaluating validation order, configuration safety, and rollback procedures.

## 9. Avoiding dynamic handler names and common traps

### 9.1. Do not put runtime variables in handler names

Avoid:

```yaml
handlers:
  - name: Restart "{{ service_name }}"
    ansible.builtin.service:
      name: "{{ service_name }}"
      state: restarted
```

Handler names are templated early. If `service_name` does not yet exist when Ansible loads handlers, the play can fail before the task setting the variable even runs. Furthermore, changing a variable mid-play does not create a new handler with a new name.

Keep the name fixed and use variables in the parameters:

```yaml
handlers:
  - name: application : Restart service
    ansible.builtin.service:
      name: "{{ service_name | mandatory }}"
      state: restarted
```

### 9.2. Duplicate names are not a way to invoke multiple handlers

Do not declare multiple handlers with the same name hoping that notifying one name will run all of them. A later-loaded handler can shadow an earlier one. If a single notification needs to trigger multiple actions, use unique names combined with a shared `listen` topic.

### 9.3. Calling handlers by role name

When you must invoke a handler inside a specific role, the role-qualified syntax can help:

```yaml
notify: "company.backend : Restart application"
```

The role name must match what Ansible recognizes. This is a special-case tool, not a replacement for clear naming conventions.

### 9.4. Include/import limitations in handlers

Ansible has limitations with `include_tasks` and `import_tasks` when used inside handlers. Notifying a dynamic include can execute tasks inside the include, but you cannot directly notify a handler defined inside a dynamic include. Static imports are processed differently before the play runs. For complex workflows, consult the handlers documentation for your Ansible version and avoid nesting include mechanisms unnecessarily.

## 10. Practice lab: testing handler order and naming on localhost

This lab uses `debug` tasks and `meta: flush_handlers` on localhost. It does not restart services or modify system files, making it suitable for observing the handler queue and ordering. You need `ansible-core` installed in a Linux/macOS or POSIX environment with a compatible Python version.

### Step 1 — Create a playbook to observe order

```bash
mkdir -p ~/ansible-handlers-lab
cd ~/ansible-handlers-lab

cat > handler-order.yml <<'EOF'
---
- name: Observe handler and notify order
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Task A notifies two handlers
      ansible.builtin.debug:
        msg: "Task A changed"
      changed_when: true
      notify:
        - lab : Handler second in notify
        - lab : Handler first in definition

    - name: Task B notifies first handler again
      ansible.builtin.debug:
        msg: "Task B changed"
      changed_when: true
      notify: lab : Handler first in definition

    - name: Flush pending handlers
      ansible.builtin.meta: flush_handlers

  handlers:
    - name: lab : Handler first in definition
      ansible.builtin.debug:
        msg: "EXECUTE first in definition"

    - name: lab : Handler second in notify
      ansible.builtin.debug:
        msg: "EXECUTE second in definition"
EOF
```

### Step 2 — Check and run

```bash
ansible-playbook -i 'localhost,' handler-order.yml --syntax-check
ansible-playbook -i 'localhost,' handler-order.yml
```

Observations:

- Both Task A and Task B report `changed` and notify the first handler.
- The handler defined first executes first, even though Task A listed it second in `notify`.
- The first handler runs only once in this flush, even though it was notified twice.
- The second handler executes afterward according to definition order.

### Step 3 — Test notification via topic

Make a copy of the playbook or edit the handlers section:

```yaml
handlers:
  - name: lab : Action A
    ansible.builtin.debug:
      msg: "Action A"
    listen: Refresh lab components

  - name: lab : Action B
    ansible.builtin.debug:
      msg: "Action B"
    listen: Refresh lab components
```

Change the task's `notify` to `Refresh lab components`. A single task notifying the topic will trigger both listening handlers; execution order remains definition order.

### Step 4 — Observe early flush and end-of-play flush

Place an extra `debug` task after `meta: flush_handlers` and another task notifying the handler again after the flush point. Run the playbook to see the handler run at the first flush point and then run again at the final flush if re-notified.

### Step 5 — Discussing name collisions between roles

In a real roles repository, check whether each role's `handlers/main.yml` uses generic names like `Restart service` or `Reload config`. There is no need to run two colliding roles in production to verify this. Rename handlers with a role prefix, or create stable `listen` topics and unique handler names before combining roles.

## 11. Common errors and resolutions

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Handler does not run even though task ran | Task reported `ok`, not `changed`; wrong notify name; handler not loaded. | Check task status, name/topic, and role/include load order. |
| Handler runs on wrong service | Two roles declared duplicate names; later-loaded handler shadowed earlier one. | Use unique names, role-qualified names when needed, or `listen` topics. |
| Handlers run in unexpected order | Confusing `notify` list order with execution order. | Arrange handler definitions in the desired sequence. |
| Handler restarts multiple times | Multiple flush points or same handler re-notified after earlier flush. | Review `meta: flush_handlers` placement and subsequent notifying tasks. |
| One topic triggers unexpected handlers | Topic too generic or multiple listeners in play scope. | Name topics with specific component/purpose scope; audit listeners. |
| Handler from `include_role` misses earlier notify | Dynamic role not yet included so handler not present at runtime. | Notify only after including the role, or use appropriate role/import structure. |
| Handler does not run after task failure | By default Ansible may skip pending handlers on failed hosts. | Decide whether `force_handlers` is appropriate; fix root cause or roll back before running. |
| `force_handlers: true` still skips on one host | Host is unreachable or connection unavailable. | Restore connectivity; force cannot make an unreachable host execute tasks. |
| Play errors due to variable in handler name | Handler name templated before variable is ready. | Use a static name and put variables inside handler parameters. |
| Notifying handler inside dynamic include fails | Child handler not loaded or cannot be directly notified. | Design handlers at the appropriate scope and mind include/import limits. |
| Service does not reload despite config change | Wrong handler name, inaccurate changed status, or mismatched notify topic. | Check task `changed`, notify/listen mapping, and handler output. |
| Logs expose sensitive data | Output or parameters contain tokens, passwords, or internal metadata. | Never print secrets in debug, use Vault, `no_log`, and restrict log access. |

## 12. Multi-role handler design checklist

1. Give every handler a play-wide unique name prefixed by its role or component.
2. Tasks notify only when resources actually change; never set `changed_when: true` to force handlers in production playbooks.
3. If a single change requires multiple actions, consider a specifically named `listen` topic.
4. Order handlers in their definition section, not by relying on `notify` list order.
5. Place `meta: flush_handlers` only at genuine dependency boundaries; avoid arbitrary flushes.
6. Never put uninitialized variables into handler names; use variables in module parameters.
7. Audit handlers from roles, `import_role`, `include_role`, and play handlers to detect collisions.
8. Evaluate `force_handlers` carefully; reloading after an error can disrupt a service if the config is invalid.
9. For critical configurations, validate before reloading and prepare rollback.
10. Never print secrets in debug tasks/handlers or logs; use Vault and `no_log` where required.

## 13. Self-check questions

1. Why does a handler not run immediately after the notifying task?
2. If two tasks notify the same handler before a flush point, how many times does the handler normally run?
3. When `notify` lists handler B before handler A, but A is defined first, which handler runs first?
4. Why should two roles not both declare a handler named `Restart service`?
5. What is the loading order of handlers from `roles:`, play `handlers:`, `import_role`, and `include_role`?
6. What problem does `listen` solve when a change needs to trigger multiple roles?
7. Can a `listen` topic use Jinja2 to generate a dynamic name?
8. What does `meta: flush_handlers` do and when should it be used?
9. Can `force_handlers: true` guarantee handler execution on an unreachable host?
10. If you want to invoke a specific handler from a role, what notify format is supported?

**Answer hints:** (1) Handlers are queued and run at flush points; (2) once within the same flush cycle; (3) A; (4) shared handler scope means a later-loaded name can shadow an earlier one; (5) roles, play handlers, `import_role`, then `include_role` when loaded at runtime; (6) decouples the topic from handler names and lets multiple listeners react; (7) no; (8) runs pending handlers early at that point; (9) no, the host must be reachable; (10) `role_name : handler_name`.

## References

- [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible — Reusing roles: roles, import_role and include_role](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html)
- [Ansible — Playbook keywords: force_handlers](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html)
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
