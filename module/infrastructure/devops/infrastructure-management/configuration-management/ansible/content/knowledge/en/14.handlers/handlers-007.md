# Distinguishing Reload and Restart Based on Service Capabilities

## 1. Lesson Objectives

When Ansible deploys a configuration file, a running service process may still keep the old configuration in memory. Automation therefore needs to instruct the service to **reload** its configuration or **restart**. Choosing the wrong action can leave changes inactive, drop active connections, or cause unnecessary restarts across many machines.

This lesson belongs to the **Handlers** chapter of module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**. The content connects file/template management tasks, Jinja2 variables, inventory, connections, and rollouts across multiple managed nodes.

After this lesson, you will be able to:

1. Explain how reload and restart differ in purpose, process lifecycle, and disruption level.
2. Determine whether a service supports reloading configuration or requires a restart to apply changes.
3. Use handlers with `notify` to perform actions only after a task reports `changed`.
4. Understand notification deduplication, handler order, `listen`, and `meta: flush_handlers`.
5. Distinguish `state: reloaded`/`restarted` from systemd's `daemon_reload`.
6. Design batched rollouts, configuration checks, and health checks to reduce risk across multiple hosts.

> **Rule:** choose reload or restart based on the actual capability of the application and the type of configuration that changed. A filename or service name alone is not enough to decide.

## 2. What are reload and restart?

**Reload** asks the service to re-read configuration or refresh state using a mechanism provided by the application. Many applications keep the main process running and handle active connections while loading new configuration. However, reload behavior varies by product: some applications reload gracefully, some reload only a subset of settings, and some do not support reload at all.

**Restart** stops and then starts the service again. A new process is typically created, reading configuration from scratch and reinitializing in-memory state. A restart is necessary when a change cannot be applied via reload or when documentation requires a fresh process. It can interrupt active connections, in-flight requests, and introduce startup time.

| Criterion | Reload | Restart |
| --- | --- | --- |
| Purpose | Re-read configuration/state supported by the service | Stop and start the process/service again |
| Process | May keep the main process or use a graceful mechanism | Usually spawns a new process |
| Open connections | May be kept, handed off, or closed depending on application | Risk of interruption when the service stops |
| Impact duration | Usually shorter, depending on application | Can be longer due to shutdown/startup/warm-up |
| Configuration scope | Only settings supported by reload | Usually re-reads all configuration at startup |
| Risk | Assuming all settings applied when reload supports only a subset | Service disruption or simultaneous restart across multiple nodes |

**Reload is not guaranteed to be zero-downtime.** An application might spawn new workers, close old connections, or pause accepting requests briefly. Conversely, a rolling restart behind a load balancer can result in zero user-facing downtime. Verify actual behavior.

```mermaid
flowchart TD
    A["Configuration file changes"] --> B["copy/template task reports changed"]
    B --> C["notify handler"]
    C --> D{"Does service support reloading this change?"}
    D -->|Yes| E["state: reloaded"]
    D -->|No / needs new process| F["state: restarted"]
    E --> G["Health check"]
    F --> G
    G --> H{"Does service pass criteria?"}
    H -->|Yes| I["Continue rollout"]
    H -->|No| J["Stop batch, diagnose or roll back"]
```

## 3. Determine service capabilities before choosing an action

Inspect three layers:

1. **Application documentation:** which configuration types support reload; which are read only at startup; whether reload is graceful; whether syntax validation is needed beforehand.
2. **Service manager/unit:** does the systemd unit define `ExecReload`? Does the init script or supervisor provide a reload command? The service manager may simply forward the signal/command to the application.
3. **Testing in an equivalent environment:** verify logs, PID, sockets, active connections, health endpoints, and whether the configuration actually took effect after the action.

| Type of change | Common handling approach | What to verify |
| --- | --- | --- |
| Nginx virtual host or reload-capable directive | Reload after `nginx -t` succeeds | Version, directive, and graceful reload behavior |
| Binary, runtime, or startup-only plugin | Usually restart | Application docs and upgrade procedure |
| Environment variable in a systemd unit | Usually daemon reload followed by service restart | systemd must re-read the unit; new process must pick up environment |
| Application parameter read only at startup | Restart | Whether an alternative runtime reload API exists |
| Log level with a runtime admin API | Can update via API without service reload | Whether API has proper authentication and auditing |
| TLS certificate | Reload or restart depending on application | Whether new TLS connections serve the new certificate |

The rows above are investigative hints, not universal rules for every product. A service might reload for file A yet require a restart when file B changes.

## 4. Handlers and notify in Ansible

A **handler** is a special task normally used for actions that should run only after another task reports a change. Tasks send notifications using `notify`; handlers run by default at the end of the play's tasks section.

Example:

```yaml
---
- name: Deploy Nginx configuration
  hosts: web_servers
  become: true

  tasks:
    - name: Deploy Nginx configuration
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: '0644'
        validate: '/usr/sbin/nginx -t -c %s'
      notify: Reload nginx

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

- `template` reports `changed` when destination content or metadata needs updating.
- `notify: Reload nginx` sends a notification to the handler of the same name.
- If the file is already in the desired state and the task reports `ok`, the handler is not invoked.
- `validate` checks the temporary file before the task installs new content at the destination.
- The handler uses `ansible.builtin.service` to ask the service manager to reload.

**Handlers do not run automatically just by being declared.** They must be notified by a changed task. Place handlers in `handlers:` at the same level as `tasks:` in the play.

### Why use handlers?

If three files all require reloading the same service and each task calls restart directly, the service could restart three times. Handlers deduplicate matching notifications and perform the action once per host during that processing cycle.

```yaml
tasks:
  - name: Update main configuration
    ansible.builtin.template:
      src: templates/main.conf.j2
      dest: /etc/myapp/main.conf
    notify: Restart myapp

  - name: Update logging configuration
    ansible.builtin.template:
      src: templates/logging.conf.j2
      dest: /etc/myapp/logging.conf
    notify: Restart myapp

  - name: Update worker configuration
    ansible.builtin.template:
      src: templates/worker.conf.j2
      dest: /etc/myapp/worker.conf
    notify: Restart myapp

handlers:
  - name: Restart myapp
    ansible.builtin.service:
      name: myapp
      state: restarted
```

If all three tasks change, the handler runs once at the end of the cycle. If no task reports `changed`, there is no notification and no restart.

## 5. Choosing `state: reloaded` vs. `state: restarted`

Two common modules are `ansible.builtin.service` (generic) and `ansible.builtin.systemd_service` (systemd).

- **`state: reloaded`** asks the service to reload configuration. Per the module documentation, this action may **start the service if it is stopped**. Do not assume it only reloads an already-running service.
- **`state: restarted`** always performs a restart cycle according to module semantics.
- **`state: started`** and `state: stopped` are idempotent states: the module acts only when the current state does not match.
- A task succeeding at the service manager layer does not guarantee the application applied every setting. Run a health check or functional verification.

### 5.1. Generic service module

```yaml
- name: Reload web service after configuration change
  ansible.builtin.service:
    name: nginx
    state: reloaded
```

`ansible.builtin.service` fits when you want a generic interface and let Ansible detect the service manager. Still, verify the target OS, actual service, and its reload capability.

### 5.2. Dedicated systemd module

```yaml
- name: Reload service running under systemd
  ansible.builtin.systemd_service:
    name: nginx.service
    state: reloaded
```

With systemd, reload behavior depends on the unit and the reload command provided by the application. If the unit does not declare an appropriate reload operation, this request can fail or fail to meet the intended behavior.

### 5.3. `daemon_reload` is not an application reload

```yaml
- name: Request systemd to re-read unit definitions
  ansible.builtin.systemd_service:
    daemon_reload: true

- name: Restart so new process reads unit configuration
  ansible.builtin.systemd_service:
    name: myapp.service
    state: restarted
```

- `daemon_reload: true` tells the **systemd manager** to perform the equivalent of `systemctl daemon-reload` to re-read unit files and dependency definitions.
- `state: reloaded` tells the **service** to reload configuration according to the application's capability.
- `state: restarted` stops and starts the service to spawn a new process.

When modifying a unit file in `/etc/systemd/system/`, systemd needs to re-read the unit definition. If the change involves the process's environment or command line, a restart is usually required so the new process picks up the values. Running `daemon_reload` alone neither restarts the service nor equates to reloading application configuration.

## 6. Separating reload and restart handlers by change type

A play may manage both application configuration files and systemd units. Since the two types of changes require different actions, separate their handlers:

```yaml
---
- name: Configure MyApp
  hosts: app_servers
  become: true

  tasks:
    - name: Deploy application configuration
      ansible.builtin.template:
        src: templates/myapp.yml.j2
        dest: /etc/myapp/config.yml
        owner: root
        group: root
        mode: '0640'
        validate: '/usr/local/bin/myapp --check-config %s'
      notify: Reload myapp

    - name: Update systemd unit
      ansible.builtin.template:
        src: templates/myapp.service.j2
        dest: /etc/systemd/system/myapp.service
        owner: root
        group: root
        mode: '0644'
      notify:
        - Reload systemd manager
        - Restart myapp

  handlers:
    - name: Reload myapp
      ansible.builtin.systemd_service:
        name: myapp.service
        state: reloaded

    - name: Reload systemd manager
      ansible.builtin.systemd_service:
        daemon_reload: true

    - name: Restart myapp
      ansible.builtin.systemd_service:
        name: myapp.service
        state: restarted
```

When the unit file changes, the two handlers run in **declaration order inside `handlers`**, not the order of names in `notify`. Thus the systemd manager re-reads the unit first, and then the service restarts. When only the application configuration file changes, the reload handler runs without needing a daemon reload.

In real environments, test the unit and validator before deploying. The template validator runs on the managed node against a temporary file; ensure the binary exists and the command does not modify files.

## 7. Handlers run only when a task reports changed

| Task result | Handler invoked? | Meaning |
| --- | --- | --- |
| `changed` | Yes | Module reported content/metadata needs changing |
| `ok` | No | State is already correct |
| `skipped` | No | Condition prevented task from running |
| `failed` | Normally no successful completed notification | Failure must be handled separately |
| Changing task with `changed_when: false` | No | Status forced to unchanged, potentially hiding real changes |

Do not set `changed_when: false` on a real configuration task if a handler needs to run. Conversely, for read-only status commands, `changed_when: false` prevents unnecessary notifications.

### Notifications are deduplicated per host

If multiple tasks notify `Reload nginx`, Ansible deduplicates notifications and runs the handler once in that cycle **per host**. If `web01` changes a file while `web02` does not, the handler runs on `web01` and does not automatically run on `web02`.

```mermaid
flowchart TD
    A["Task A: template file 1"] --> D["notify: Reload app"]
    B["Task B: template file 2"] --> D
    C["Task C: template file 3"] --> D
    D --> E["Single pending notification on host"]
    E --> F["End of tasks section or flush_handlers"]
    F --> G["Handler runs once"]
```

If a handler already ran after a flush and is then notified again by a later task, it can run again in the next processing pass.

## 8. Handler order and `listen` topics

Handlers run in the **order they appear in `handlers`**, not the order tasks sent `notify`. One task can notify multiple handlers:

```yaml
tasks:
  - name: Update configuration
    ansible.builtin.template:
      src: templates/app.conf.j2
      dest: /etc/myapp/app.conf
    notify:
      - Validate app config
      - Reload app

handlers:
  - name: Validate app config
    ansible.builtin.command:
      argv:
        - /usr/local/bin/myapp
        - --check-config
        - /etc/myapp/app.conf
    changed_when: false

  - name: Reload app
    ansible.builtin.service:
      name: myapp
      state: reloaded
```

Ansible still runs handlers in definition order. However, if the goal is to prevent a broken file from being installed at the destination, use `validate` directly on the `template` task; the validator handler here runs **after the file has already been replaced**, so it does not protect the initial replacement step.

### Using `listen` topics

`listen` allows handlers to subscribe to a topic rather than only being called by name:

```yaml
tasks:
  - name: Update application configuration
    ansible.builtin.template:
      src: templates/combined.conf.j2
      dest: /etc/myapp/combined.conf
    notify: Refresh myapp

handlers:
  - name: Reload API workers
    ansible.builtin.service:
      name: myapp-api
      state: reloaded
    listen: Refresh myapp

  - name: Reload background workers
    ansible.builtin.service:
      name: myapp-worker
      state: reloaded
    listen: Refresh myapp
```

A single task notifying the `Refresh myapp` topic triggers both listening handlers. Group them together only when both services support reload; if one requires a restart, split topics/handlers by individual capability. Use stable, readable topic names; do not rely on Jinja2 variables to generate dynamic topics.

## 9. `meta: flush_handlers`: running handlers early

By default, handlers run at the end of the play's tasks section. When you need to verify a service mid-play, use `ansible.builtin.meta: flush_handlers`:

```yaml
---
- name: Deploy and verify service
  hosts: app_servers
  become: true

  tasks:
    - name: Write configuration
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/myapp/app.conf
        validate: '/usr/local/bin/myapp --check-config %s'
      notify: Reload myapp

    - name: Run notified handlers
      ansible.builtin.meta: flush_handlers

    - name: Check endpoint
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        status_code: 200

  handlers:
    - name: Reload myapp
      ansible.builtin.service:
        name: myapp
        state: reloaded
```

Flow: task modifies file → notify → flush runs pending handler → health check. If the handler fails, the host normally fails and does not proceed as a successful deployment.

Do not flush mechanically after every task. Multiple tasks notifying the same handler can be coalesced into a single execution if left until the end of `tasks`. Flushing early and then modifying more files can cause the handler to run again.

## 10. Handlers after failures and `force_handlers`

By default, if a host encounters a failed task after a handler was notified but before the handler ran, the handler may be skipped. This avoids taking further action on a host left in an unclear error state.

`force_handlers` can instruct notified handlers to still run even if a subsequent task fails. However, this is not a trick to make jobs stay green: a handler might reload/restart a service while a dependency or part of the configuration is broken.

```yaml
- name: Controlled configuration update
  hosts: app_servers
  force_handlers: false

  tasks:
    - name: Write configuration file
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/myapp/app.conf
      notify: Reload myapp

    - name: Check dependency
      ansible.builtin.command:
        argv:
          - /usr/local/bin/check-dependency
      changed_when: false

  handlers:
    - name: Reload myapp
      ansible.builtin.service:
        name: myapp
        state: reloaded
```

Consider `force_handlers: true` only when the handler action is safe even after an error; you also need health checks, rollback, or recovery procedures. `UNREACHABLE` and inventory/connection errors must be handled separately.

## 11. Localhost lab: observing notify running only once

This lab creates two simulated configuration files in `/tmp` and uses a `debug` handler instead of reloading a real service. It **does not stop or start any OS service**.

Create `handlers-lab.yml`:

```yaml
---
- name: Practice notify and handlers on localhost
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Place simulated application configuration
      ansible.builtin.copy:
        dest: /tmp/ansible-handlers-lab.conf
        content: |
          app_name=demo
          log_level=info
        mode: '0600'
      notify: Simulate reload app

    - name: Place simulated logging configuration
      ansible.builtin.copy:
        dest: /tmp/ansible-handlers-lab-logging.conf
        content: |
          log_format=json
          log_destination=stdout
        mode: '0600'
      notify: Simulate reload app

  handlers:
    - name: Simulate reload app
      ansible.builtin.debug:
        msg: >-
          Handler invoked because at least one configuration task reported changed.
          In a real environment, replace with the appropriate service module.
```

Pre-flight checks:

```bash
ansible --version
ansible-playbook -i 'localhost,' handlers-lab.yml --syntax-check
ansible-playbook -i 'localhost,' handlers-lab.yml --list-hosts
ansible-playbook -i 'localhost,' handlers-lab.yml --list-tasks
```

First run:

```bash
ansible-playbook -i 'localhost,' handlers-lab.yml
```

If neither file exists yet, both `copy` tasks report `changed` and notify the same handler. The `debug` handler appears **only once** at the end of the play on localhost.

Run again:

```bash
ansible-playbook -i 'localhost,' handlers-lab.yml
```

Once content and mode already match, both tasks report `ok`, generating no new notifications, so the handler does not appear. Change `log_level=info` to `log_level=debug` and re-run to observe the handler being called once.

This lab only simulates notifications and does not verify whether a real service reloads successfully. When replacing `debug` with a service module, use an existing service with verified reload support.

## 12. Real-world deployment examples

### 12.1. Reload Nginx after template change

```yaml
---
- name: Apply Nginx configuration
  hosts: web_servers
  become: true

  tasks:
    - name: Validate and deploy nginx.conf
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: '0644'
        validate: '/usr/sbin/nginx -t -c %s'
      notify: Reload nginx

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

The example assumes the binary and config path match the system. Adjust for the actual distro/container and layout. After reloading, check HTTP/TLS health and error logs; a passing validator proves syntax validity, not that all requests work.

### 12.2. Restart when environment variables are read only at startup

```yaml
---
- name: Update application runtime settings
  hosts: app_servers
  become: true

  tasks:
    - name: Replace environment file read at startup
      ansible.builtin.template:
        src: templates/myapp.env.j2
        dest: /etc/myapp/myapp.env
        owner: root
        group: root
        mode: '0640'
      notify: Restart myapp

  handlers:
    - name: Restart myapp
      ansible.builtin.systemd_service:
        name: myapp.service
        state: restarted
```

This example assumes the application reads its environment only at startup. If the service offers a runtime reload API, consult its documentation. Restarts can interrupt requests unless traffic draining or a cluster strategy is used.

### 12.3. Editing a systemd unit: daemon reload then restart

```yaml
- name: Update application systemd unit
  ansible.builtin.template:
    src: templates/myapp.service.j2
    dest: /etc/systemd/system/myapp.service
    owner: root
    group: root
    mode: '0644'
  notify:
    - Reload systemd manager
    - Restart myapp

handlers:
  - name: Reload systemd manager
    ansible.builtin.systemd_service:
      daemon_reload: true

  - name: Restart myapp
    ansible.builtin.systemd_service:
      name: myapp.service
      state: restarted
```

The snippet shows task and handlers placed inside the corresponding play. Daemon reload is defined before restart so systemd re-reads the unit before a new process is spawned. If only an application config file is edited and the unit did not change, daemon reload is not needed.

## 13. Controlled multi-host rollout

For a web/application cluster, simultaneous restarts can reduce capacity or break quorum. You can combine `serial` with handlers and health checks:

```yaml
---
- name: Roll out configuration node by node
  hosts: app_servers
  serial: 1
  become: true

  tasks:
    - name: Deploy and validate configuration
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/myapp/app.conf
        owner: root
        group: root
        mode: '0640'
        validate: '/usr/local/bin/myapp --check-config %s'
      notify: Restart myapp

    - name: Run handler before health check
      ansible.builtin.meta: flush_handlers

    - name: Verify service after restart
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        status_code: 200
        timeout: 3
      register: health
      retries: 5
      delay: 2
      until: (health.status | default(0) | int) == 200

  handlers:
    - name: Restart myapp
      ansible.builtin.service:
        name: myapp
        state: restarted
```

`serial: 1` processes one host per batch. Handlers are flushed before the health check; the play continues only when the check passes. This is a structural pattern: verify the actual inventory, service, endpoint, stop conditions, and suitable rollback mechanisms.

Before rolling out:

- Confirm the host pattern with `--list-hosts`.
- Choose batch size based on capacity, quorum, and acceptable failure thresholds.
- Validate configuration before replacing files; health checks must reflect real readiness, not merely HTTP 200 if the application has other states.
- Stop the rollout when a host fails; do not restart subsequent nodes while the current node is not yet ready.
- Record the host, executed handlers, and health check results; avoid exposing credentials in logs.

## 14. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| File changed but handler did not run | Wrong notify name, handler not loaded, or task forced `changed_when: false` | Compare name/topic, task result, and play structure |
| Handler runs even when content did not change | Metadata such as owner/mode differed or task inaccurately reported `changed` | Inspect module output and metadata |
| Reload succeeds yet app still uses old config | Application does not reload that setting type or process retains old state | Read service docs; verify effective config; restart if needed |
| `state: reloaded` starts a stopped service | Module can start the service when it is not running | Check service state and policy before choosing action |
| Restart drops requests | No draining/rolling strategy or non-graceful shutdown | Use `serial`, load balancer draining, and readiness checks |
| systemd does not recognize new unit | Missing `daemon_reload: true` | Add daemon reload before restart |
| Daemon reloaded yet app keeps old environment | Old process was not recreated | Restart the service as required |
| Handler skipped after a task failure | Host failed before handler execution point | Fix error or design `rescue`; force only when safe |
| One topic restarts the wrong service | Topic mixes actions with mismatched capabilities | Split topics/handlers by capability |
| Reload not supported | Unit/service lacks a suitable reload action | Use an action supported by the application, possibly restart |

Before fixing, verify: did the source task report `changed`; does `notify` match the handler name/topic; does the application support reload for **that exact type of change**; is the service stopped or running; and is there a post-handler health check confirming the outcome?

## 15. Applied exercises

### Exercise 1. Choosing reload vs. restart

An application supports reloading its log level via SIGHUP, whereas the `JAVA_OPTS` environment variable is read only at startup. How should these two files be handled?

**Answer:** the log-level file can notify a reload handler if documentation confirms SIGHUP applies that setting. The environment file must notify a restart. Do not merge both actions if their disruption levels differ.

### Exercise 2. Multiple tasks notifying together

Three templates notify `Reload nginx` on one host. How many times does the handler run at the end of the play?

**Answer:** normally once in the host's handler cycle. If you flush handlers and a later task modifies another file and notifies again, the handler can run again.

### Exercise 3. Does daemon_reload update process environment?

You edit a systemd unit and run `daemon_reload: true`, yet the application still uses the old environment. Why?

**Answer:** the systemd manager only re-reads the unit definition. The running process does not automatically pick up the new environment; a restart is normally required to spawn a new process.

### Exercise 4. Service is stopped when reload is requested

What can happen when calling `state: reloaded`?

**Answer:** per module semantics, the service may be started if it is stopped. If auto-starting is not permitted, check service state and design explicit conditions/actions.

### Exercise 5. Handler skipped after error

A template task notifies a handler, and then a dependency task fails. Why might the handler not run?

**Answer:** by default, handlers can be skipped on a failed host. `force_handlers` alters that behavior, though it should be used only if running the handler in that state is safe.

### Exercise 6. One topic for two services

A change requires reloading both API and worker. Can they share a `listen` topic?

**Answer:** yes, if both services support reload. Put the same topic on both handlers and notify the topic; if one requires a restart, separate the topics/handlers.

### Exercise 7. Rolling out three nodes, one node at a time

**Answer:** use `serial: 1`, templates with a validator, notify the restart handler, flush handlers after changes, and then run a health check. Move to the next node only when the current node passes; include stop/rollback mechanisms and check quorum/capacity.

### Self-assessment checklist

- [ ] Distinguish reload and restart according to actual service capabilities.
- [ ] Verify the application supports reload for the specific type of change being deployed.
- [ ] Write tasks with `notify` and handlers at the correct YAML level.
- [ ] Understand that notifications are deduplicated and handlers execute in definition order.
- [ ] Know how to use `listen` and `meta: flush_handlers` intentionally.
- [ ] Distinguish `state: reloaded`, `state: restarted`, and `daemon_reload`.
- [ ] Understand handlers can be skipped after failure and evaluate `force_handlers` safely.
- [ ] Use `serial`, health checks, and rollback when rolling out across multiple machines.

## 16. Official References

1. [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html): `notify`, notification deduplication, handler order, `listen`, and `flush_handlers`.
2. [`ansible.builtin.service` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/service_module.html): `started`, `stopped`, `reloaded`, and `restarted`; behavior when service is stopped.
3. [`ansible.builtin.systemd_service` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/systemd_service_module.html): `daemon_reload` and systemd unit states.
4. [Ansible — Playbook Keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): `notify`, `force_handlers`, `serial`, and keywords.
5. [Ansible — Error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): handlers after failures and `force_handlers`.
6. [Ansible — Strategies and rolling updates](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): `serial` and batched rollouts.
7. [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): verifying changes before applying.
8. [Ansible — Blocks and error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html): `block`/`rescue` for recovery workflows.

**Guiding rule:** choose reload when the service supports loading the exact configuration portion that changed; choose restart when a new process is required; for systemd units, separate manager unit re-reading from the service picking up new configuration. Combine change-driven notifications, health checks, and batched rollouts to avoid unnecessary restarts across infrastructure.
