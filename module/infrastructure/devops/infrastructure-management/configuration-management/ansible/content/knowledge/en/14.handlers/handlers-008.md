# Evaluating force_handlers and Impact When a Play Encounters Failures

## Lesson Objectives

In Ansible, handlers are commonly used to reload or restart services after a task updates configuration. This avoids restarting a service when files have not changed. However, handlers normally execute only at an appropriate flush point (usually the end of the play), and a host that has entered a failed state may skip pending handlers. This creates a situation where the configuration file has changed on disk, yet the service keeps running with the old configuration.

The **`force_handlers`** option changes how Ansible processes the handler queue when a task on a host fails. When enabled, Ansible attempts to run notified handlers even if the host has been marked failed due to another task. This is helpful when a reload/restart must complete after a successful change; at the same time, it can cause the system to continue performing actions even though the play just encountered a failure.

After this lesson, you will be able to:

- Describe the handler lifecycle: notify, queue, single execution per host, and flush timing.
- Distinguish default behavior from `force_handlers: true`, default configuration settings, and CLI flags.
- Identify cases where handlers still cannot run, especially when a host is unreachable or the handler itself fails.
- Analyze the effects of `ignore_errors`, `rescue`, `any_errors_fatal`, `max_fail_percentage`, `serial`, and `meta: flush_handlers`.
- Design playbooks with validation, handlers, health checks, and recovery plans.

## 1. How do handlers work?

A handler is a special task triggered via the `notify` keyword. It does not run simply because it appears in the handlers section; it is queued when a task reports **changed** and notifies the corresponding handler name.

Example:

```yaml
---
- name: Update application configuration
  hosts: app
  become: true

  tasks:
    - name: Deploy new configuration to host
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/example/app.conf
        owner: root
        group: root
        mode: "0640"
      notify: Reload example app

  handlers:
    - name: Reload example app
      ansible.builtin.service:
        name: example-app
        state: reloaded
```

Execution flow:

```text
Template task runs on host
        |
        | Did file actually change?
        +----------------------+
        | Yes                  | No
        v                     v
notify handler          do not notify
        |
        v
handler queued per host
        |
        | reach flush point
        v
Ansible runs notified handler
```

Rules to remember:

- A handler is notified only when the task reports **changed**. If the template matches the destination file and the module returns `ok`, it is not notified from that run.
- Handlers are grouped per host. Notifying the same handler multiple times in a play normally runs it once during the corresponding flush.
- Handlers execute in declaration order inside the handlers section, not in the order tasks notified them.
- Handlers typically run at the end of the play; the current queue can be triggered early with `ansible.builtin.meta: flush_handlers`.
- With `listen`, multiple handlers can subscribe to one topic; they still follow the queue mechanism and handler ordering.

Handlers avoid redundant reloads, but introduce a window between when a file is replaced and when the service loads the new configuration. If another task fails during this window, you must understand both default behavior and `force_handlers`.

## 2. Default behavior when a host encounters a failure

By default, if a task fails and the error is unhandled, the host transitions to a failed state. Pending handlers on that host are usually skipped. Other hosts may continue depending on the strategy and error-stop policy.

Example:

```yaml
---
- name: Observe handler skipped when host fails
  hosts: app
  gather_facts: false

  tasks:
    - name: Modify simulated configuration file
      ansible.builtin.copy:
        content: "mode=updated\n"
        dest: /tmp/handler-lab.conf
        mode: "0600"
      notify: Restart lab service

    - name: Simulate failure after notification
      ansible.builtin.command: /usr/bin/false

  handlers:
    - name: Restart lab service
      ansible.builtin.debug:
        msg: "Handler called to simulate reload"
```

Explanation:

1. If `copy` actually creates or modifies the file, the handler is notified.
2. The `command: /usr/bin/false` task returns a non-zero exit code, marking the host failed if the error is unhandled.
3. When handler execution time arrives, pending handlers on the failed host are skipped under default behavior.
4. In practice, the file may already have changed while the service has not reloaded, leaving file state and runtime inconsistent.

Do not run this intentional-failure example on production hosts. You can switch the play to localhost with a local connection and a lab file to observe safely.

## 3. Enabling force_handlers

There are three common configuration methods.

### Play level

```yaml
---
- name: Force execution of notified handlers in this play
  hosts: app
  force_handlers: true
  gather_facts: false

  tasks:
    - name: Modify configuration file
      ansible.builtin.copy:
        content: "mode=updated\n"
        dest: /tmp/handler-lab.conf
        mode: "0600"
      notify: Restart lab service

    - name: Simulate failure after notification
      ansible.builtin.command: /usr/bin/false

  handlers:
    - name: Restart lab service
      ansible.builtin.debug:
        msg: "Handler executed even though host failed"
```

`force_handlers: true` applies to this play. When Ansible reaches the flush point, it attempts to run notified handlers even if the host failed due to another task.

### Default setting in ansible.cfg

```ini
[defaults]
force_handlers = True
```

This setting has a broader scope: plays using that configuration file will be affected. Enable it globally only if the team understands the consequences and wants a uniform policy.

### Command-line option

It can be enabled for a single run:

```bash
ansible-playbook -i inventory.ini site.yml --force-handlers
```

The CLI flag is useful when testing a playbook without editing configuration files. In operations, document whether `force_handlers` is enabled via play, config file, or CLI; do not rely on a personal workstation config that your CI pipeline lacks.

### Behavior comparison

| Scenario | Default | With `force_handlers` enabled |
| --- | --- | --- |
| Task notified, no task failed | Handler runs at flush point | Similar behavior |
| Task notified, later task on same host fails | Handler may be skipped | Ansible attempts to run notified handler |
| Task did not notify because unchanged | No handler in queue | Still no handler to force |
| Host unreachable | Cannot run handler | Still cannot run handler on unreachable host |
| Handler itself fails | Handler reports error | Still an error; force does not make a failing handler succeed |
| Configuration task failed before writing | No successful notification | No handler to force |

**Force does not mean ignoring all errors.** It affects whether notified handlers are skipped due to a failed host. It does not fix connectivity errors, create notifications that never occurred, or turn a failing handler into a success.

## 4. Important exceptions

### Unreachable hosts

When the connection plugin cannot reach a host, Ansible has no path to execute tasks on that host. `force_handlers` cannot turn a disconnected host into one capable of running commands. Even if a handler was notified earlier, Ansible cannot execute the handler while the host remains unreachable.

For example, a file was updated and immediately afterward SSH dropped. The restart handler cannot run from the controller. You must restore connectivity, verify machine state, and design an appropriate re-run/recovery step. Never claim that forcing guaranteed a reload.

### Handler failure

If a handler runs and the reload/restart command returns an error, the host remains in a failed state and Ansible reports the handler task as failed. `force_handlers` does not ignore errors within the handler itself.

```yaml
handlers:
  - name: Reload service
    ansible.builtin.service:
      name: example-app
      state: reloaded
```

If the service does not exist, configuration is invalid, or privilege escalation is insufficient, the handler fails like a regular task. Diagnose the root cause and follow recovery procedures. Do not add `ignore_errors: true` to a handler just to make the play recap look green.

## 5. Localhost practice: comparing default and force_handlers

This lab uses a file inside the project directory and a `debug` handler; no SSH or real service restarts are needed. Create `handler-default.yml`:

```yaml
---
- name: Simulate default handler behavior on host failure
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false
  force_handlers: false

  tasks:
    - name: Create or update lab file
      ansible.builtin.copy:
        content: "version=2\n"
        dest: "{{ playbook_dir }}/handler-lab.conf"
        mode: "0600"
      notify: Report handler execution

    - name: Simulate failure after notification
      ansible.builtin.command: /usr/bin/false

  handlers:
    - name: Report handler execution
      ansible.builtin.debug:
        msg: "Handler executed"
```

Create `handler-force.yml` with the same content but set `force_handlers: true`:

```yaml
---
- name: Simulate handler behavior when force_handlers is enabled
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false
  force_handlers: true

  tasks:
    - name: Create or update lab file
      ansible.builtin.copy:
        content: "version=2\n"
        dest: "{{ playbook_dir }}/handler-lab.conf"
        mode: "0600"
      notify: Report handler execution

    - name: Simulate failure after notification
      ansible.builtin.command: /usr/bin/false

  handlers:
    - name: Report handler execution
      ansible.builtin.debug:
        msg: "Handler executed thanks to force_handlers"
```

Run each file on Linux/macOS/WSL with `/usr/bin/false`:

```bash
ansible-playbook handler-default.yml --syntax-check
ansible-playbook handler-default.yml

ansible-playbook handler-force.yml --syntax-check
ansible-playbook handler-force.yml
```

Expected results when the lab file is actually created/updated:

- With `handler-default.yml`, the `copy` task reports `changed` and notifies the handler; the `false` task fails the host; the handler is skipped.
- With `handler-force.yml`, the `copy` task reports `changed` and notifies the handler; the `false` task still fails the host, but the `debug` handler is called when flushing the queue.
- Both runs still end as failed due to the simulated failure task. Running the handler does not erase the prior failure or turn the play into a success.

**Note on re-running:** if the file already contains `version=2`, `copy` may return `ok` instead of `changed`, thereby not notifying the handler. Delete the lab file before a new test run or change the version to ensure a notification occurs.

If the OS lacks `/usr/bin/false`, replace it with a suitable command returning a non-zero exit code. Use lab data only; never replace the simulation command with destructive or error-inducing operations on real hosts.

## 6. Effects of ignore_errors, rescue, and failed state

Not every failing task leads to a failed host state in the same way. Error handling determines whether Ansible continues and how handlers execute.

### ignore_errors

With `ignore_errors: true`, a failed task is ignored; the host is not dropped from execution solely because of that error. Notified handlers can still run according to normal behavior.

```yaml
- name: Intentionally ignored error in lab
  ansible.builtin.command: /usr/bin/false
  ignore_errors: true
```

This is not an appropriate way to handle critical deployment failures. Use it only when an error is expected and followed by checks. Ignoring validation or reload errors can leave the system in an inconsistent state.

### block/rescue

If a task inside `block` fails and the `rescue` section succeeds, Ansible treats the error as handled so play execution continues. This differs from forcing handlers to run on a host that remains failed.

```yaml
- name: Configuration change with error-handling branch
  block:
    - name: Validate configuration first
      ansible.builtin.command: /usr/local/bin/check-app-config
      changed_when: false

    - name: Subsequent work
      ansible.builtin.debug:
        msg: "Candidate passed validation"
  rescue:
    - name: Record error for investigation
      ansible.builtin.debug:
        msg: "Check failed, need to stop and restore"
```

This example only illustrates structure; a `debug` task does not restore files. In real deployments, `rescue` needs concrete, tested actions and must not mask dangerous states.

If a handler was notified before a block and `rescue` restores the old configuration, evaluate whether the old configuration should be reloaded. Pending handlers might load unintended new configuration if not redesigned. `force_handlers` is no substitute for a rollback sequence.

## 7. Handler execution timing and meta: flush_handlers

Handlers typically run at the end of the play. If you need a service reloaded right after a group of tasks, call:

```yaml
- name: Run notified handlers immediately
  ansible.builtin.meta: flush_handlers
```

Example:

```yaml
tasks:
  - name: Deploy configuration file to host
    ansible.builtin.template:
      src: templates/app.conf.j2
      dest: /etc/example/app.conf
    notify: Reload example app

  - name: Flush pending handlers
    ansible.builtin.meta: flush_handlers

  - name: Check service after reload
    ansible.builtin.service_facts:
```

When `flush_handlers` is called, handlers pending at that moment execute. Handlers notified after the flush wait until the next flush or the end of the play.

`flush_handlers` does not automatically enable `force_handlers`. If a host already failed before the flush, default handler rules still apply. If forcing is needed, configure it on the play or run appropriately.

Order is part of the design. If a post-reload task could fail the play, flushing before that task ensures the configuration is applied earlier. However, if a post-reload health check fails, the play still reports an error; the handler does not undo the reload.

## 8. Interaction with serial, any_errors_fatal, and max_fail_percentage

In multi-host plays, `force_handlers` applies to notified handlers on the respective hosts. Failure orchestration strategies determine how far the play continues.

### serial

`serial` splits the host list into batches. For example, `serial: 2` on a 10-host cluster processes groups of 2 hosts at a time. Handlers are processed at the end of each batch in play execution order before moving to the next batch.

```yaml
---
- name: Batched deployment
  hosts: web
  serial: 2
  force_handlers: true
  become: true

  tasks:
    - name: Update configuration
      ansible.builtin.template:
        src: templates/web.conf.j2
        dest: /etc/example/web.conf
        validate: "/usr/local/bin/check-web-config %s"
      notify: Reload web

    - name: Check pre-deployment prerequisites
      ansible.builtin.command: /usr/local/bin/check-deployment-prerequisites
      changed_when: false

  handlers:
    - name: Reload web
      ansible.builtin.service:
        name: example-web
        state: reloaded
```

If a host in a batch fails after notifying, forcing can attempt to run handlers on that host if it remains reachable. Other hosts and later batches are governed by the execution strategy and stop-on-error policy. Do not assume one error always stops the entire inventory immediately: by default, Ansible generally continues on remaining hosts unless configured otherwise.

### any_errors_fatal

`any_errors_fatal: true` causes an unhandled error on one host to stop the play for all active hosts after the failing task finishes within the corresponding batch/strategy.

It controls play-stopping scope, not `force_handlers`. When combining both, understand that Ansible can still run already-notified handlers on reachable hosts under the force policy, while other hosts do not proceed to subsequent tasks.

### max_fail_percentage

`max_fail_percentage` sets a percentage threshold of failed hosts in a batch before Ansible aborts the play. The calculation depends on batch size and execution strategy; test it against real host counts. It does not determine which handlers run.

### Comparison table

| Mechanism | What does it control? | What does it NOT do? |
| --- | --- | --- |
| `force_handlers` | Whether to try running notified handlers when a host fails | Does not recover unreachable hosts; does not ignore handler errors |
| `serial` | Splits hosts into batches | Does not roll back previous batches |
| `any_errors_fatal` | Stops play broadly on unhandled errors | Does not decide which handlers run |
| `max_fail_percentage` | Failure threshold before aborting a batch | Does not limit workers and does not replace health checks |
| `--forks` | Worker parallelism | Does not define rollout batches |
| `throttle` | Limits concurrent hosts for a single task | Does not replace handlers or rollback |

## 9. Using listen and multiple handlers

A task can notify by `listen` topic:

```yaml
tasks:
  - name: Deploy configuration file
    ansible.builtin.template:
      src: templates/app.conf.j2
      dest: /etc/example/app.conf
    notify: Apply application configuration

handlers:
  - name: Reload web service
    ansible.builtin.service:
      name: nginx
      state: reloaded
    listen: Apply application configuration

  - name: Restart worker service
    ansible.builtin.service:
      name: order-worker
      state: restarted
    listen: Apply application configuration
```

A single topic notification can queue both handlers on the host. If the host later fails and forcing is enabled, Ansible attempts to run the notified handlers per handler rules. Multiple reload/restart actions can happen even though another task just failed.

Avoid creating overly broad topics if services have dependencies or differing startup orders. Notify only handlers that are genuinely needed. If one handler fails, subsequent handlers and the play can be affected; do not assume forcing runs every single task regardless of an earlier handler failing.

## 10. Safe playbook design when force_handlers is enabled

Enabling `force_handlers` is useful when reload is required to align runtime with updated files. However, if a play fails due to safety or data checks, forcing a reload can cause the system to load unwanted configuration.

Principles:

- **Validate before replacing:** use `template.validate` or a service check tool to reject invalid files.
- **Notify on true events:** notify only when a task actually changes configuration.
- **Health check after reload:** an active service does not guarantee a healthy application.
- **Back up and roll back:** back up old files, build and test recovery steps; handlers are not rollback.
- **Limit rollout:** use `serial` and canaries before expanding fleet-wide.
- **Classify errors:** telemetry errors differ from validation or safety check errors; evaluate whether to force after each error category.
- **Protect secrets:** never expose tokens/passwords in handler output or logs.

Example skeleton:

```yaml
---
- name: Controlled web configuration deployment
  hosts: web
  serial: 1
  force_handlers: true
  become: true

  tasks:
    - name: Update validated configuration
      ansible.builtin.template:
        src: templates/web.conf.j2
        dest: /etc/example/web.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
        validate: "/usr/local/bin/check-web-config %s"
      notify: Reload web

    - name: Flush handler before health check
      ansible.builtin.meta: flush_handlers

    - name: Check web endpoint
      ansible.builtin.uri:
        url: http://127.0.0.1/health
        status_code: 200
      register: health_result
      retries: 5
      delay: 2
      until: health_result.status == 200

  handlers:
    - name: Reload web
      ansible.builtin.service:
        name: example-web
        state: reloaded
```

This is an illustrative skeleton; substitute your system's validator, service, and endpoint. If the health check fails after the handler, the host still fails even though the reload ran. Stop the rollout, inspect logs/backups, and execute a controlled rollback procedure.

## 11. Troubleshooting common issues

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| File changed but service did not reload | Host failed after notification, force not enabled | Check if template reported `changed`, notifications, and host state |
| Force enabled yet handler did not run | Host unreachable or no notification occurred | Check connectivity and notifying task result |
| Handler ran despite another task failing | Force enabled via play/config/CLI | Check effective config; evaluate whether handler is safe after that error |
| Play still failed even though handler ran | Earlier task failure is still recorded | Read play recap and the first failure |
| Handler reported FAILED | Bad reload/service/permissions/validator command | Diagnose handler specifically, service logs, and configuration |
| Multiple handlers ran for one notification | Multiple handlers subscribe to the same topic | Inspect handler list and declaration order |
| Handler ran early | `meta: flush_handlers` is present | Locate flush points and preceding notifications |
| Unreachable host cannot be forced | No connection to execute commands | Restore network/SSH then re-verify |
| Handler not invoked when file did not change | Module returned `ok` instead of `changed` | Normal idempotence; verify file content |
| Batch continued/stopped unexpectedly | `serial`, `any_errors_fatal`, `max_fail_percentage` | Check host/batch counts and stop policies |
| Rescue succeeded but expected force to run | Error was handled; host state differs from assumption | Inspect `block`/`rescue` flow and notifications |
| Forced reload of config after unrelated failure | Handler was notified before the other failure | Classify errors, validate, consider rollback and flush timing |

Diagnostic sequence:

```text
1. Did the modifying task report changed?
2. Did that task notify the exact handler name/topic?
3. Was the handler queued on that host?
4. Did the host become failed or unreachable before flush time?
5. Is force_handlers enabled in play/config/CLI?
6. Did the handler execute and did it itself fail?
7. Are the service and endpoint healthy after reload?
```

Do not conclude a handler failed to run due to broken forcing before checking notifications and connectivity. If the handler ran yet the application is unhealthy, the fault may lie in runtime configuration or dependencies rather than the handler mechanism.

## 12. Self-check practice exercises

Run in localhost/lab without restarting real services:

1. Run `handler-default.yml` and `handler-force.yml`. Note the `changed` task, the `failed` task, whether the handler ran, and why the play still failed.
2. Delete `handler-lab.conf` before each run so `copy` creates a notification. Then re-run when the file is unchanged and explain why the handler is not notified.
3. Disable `force_handlers: true` and enable `--force-handlers` on the CLI. Compare behavior.
4. Replace the simulated failure task with a task using `ignore_errors: true`; explain the host state and handler queue.
5. Create a play with `block/rescue` after a notifying task. Compare a successfully rescued error against an unhandled error.
6. Place `meta: flush_handlers` immediately after the notifying task, and then place a failing task afterward. Compare with running handlers at the end of the play.
7. Create two handlers listening to the same topic via `listen`, enable force, and add a failing task. List possible actions and risks when a handler fails.
8. Explain why an unreachable host cannot have forced handlers executed and what to do when the host returns.
9. For a 6-machine web cluster, compare `serial: 1` and `serial: 3` when combined with force, `any_errors_fatal`, and health checks; state rollout stop conditions.
10. Design a real-world playbook with template validation, backup, notify reload, flush, health check, and rollback.

**Completion criteria:** You can predict which handlers run after each failure type, explain the limits of `force_handlers`, distinguish task errors from handler/unreachable errors, and design a workflow with configuration validation, rollout limits, and recovery procedures.

## References

- [Ansible — Handlers](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_handlers.html): notifications, handler queue, `listen`, flush, and `force_handlers`.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_error_handling.html): failed/unreachable, `ignore_errors`, `rescue`, and `any_errors_fatal`.
- [Ansible — Strategies and execution](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html): `serial`, `forks`, and `throttle`.
- [Ansible — ansible.builtin.meta](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/meta_module.html): `flush_handlers` and play control.
- [Ansible — ansible-playbook CLI](https://docs.ansible.com/ansible/latest/cli/ansible-playbook.html): `--force-handlers` flag and execution control.
