# Grouping Tasks Using `block` with `rescue` and `always`

## Learning Objectives

After this lesson, you will be able to:

- Describe the `block`, `rescue`, and `always` structure along with their execution order.
- Group tasks sharing conditions, privilege escalation, environment variables, or tags within a block.
- Use `rescue` to react to a task returning `failed`, read `ansible_failed_task` and `ansible_failed_result`, and recover or report errors.
- Use `always` for finalization tasks such as removing temporary resources and recording results.
- Distinguish task failures, `unreachable` connection errors, and invalid task definition errors.
- Design error-handling mechanisms that do not mask incidents, verify post-rollback state, and fit multi-host deployments.

## 1. Why group tasks?

A deployment workflow typically involves multiple steps: preparing directories, backing up configurations, updating files, validating configuration, and starting services. If an intermediate step fails, operators may need to restore the previous configuration. Regardless of success or failure, certain steps such as removing temporary files or recording status still need to execute.

Ansible provides a block structure with three parts:

- `block`: primary tasks executed sequentially.
- `rescue`: handling tasks executed when a task inside the block returns `failed`.
- `always`: finalization tasks executed after block/rescue while the host remains in the execution flow.

```text
                 block
                   |
            Task A succeeded
                   |
             Task B failed
                   |
                   v
                 rescue
                   |
          +--------+---------+
          |                  |
   Handled cleanly     Handling failed
          |                  |
          +--------+---------+
                   |
                   v
                 always
                   |
            Record / cleanup
                   |
                   v
               Next task
```

The diagram illustrates when a task in `block` returns `failed`. If all tasks in `block` succeed, Ansible skips `rescue` and proceeds directly to `always`.

A block groups tasks by execution flow. It does not loop over data on its own, does not create an atomic transaction, and does not automatically roll back changes that have already occurred.

## 2. Basic syntax

```yaml
tasks:
  - name: Deploy with error handling
    block:
      - name: Main operation
        ansible.builtin.debug:
          msg: "Run the primary operation"

    rescue:
      - name: Recover after a failed task
        ansible.builtin.debug:
          msg: "Run recovery steps"

    always:
      - name: Finalize the operation
        ansible.builtin.debug:
          msg: "Run finalization steps"
```

Each section contains a list of tasks following normal playbook structure.

| Component | When does it run? | Purpose |
| --- | --- | --- |
| `block` | In normal flow, top to bottom | Execute primary steps |
| `rescue` | When a task in `block` returns `failed` | Recover, gather error details, or handle incident |
| `always` | After `block`/`rescue` in execution flow | Cleanup and record final outcome |

Give clear names to the block and each task so logs are readable. Both `rescue` and `always` are optional; if you only need to group tasks and inherit directives, `block` can stand alone.

### 2.1. Using block to inherit directives

```yaml
- name: Configure the application
  block:
    - name: Create application directory
      ansible.builtin.file:
        path: /opt/example-app
        state: directory
        owner: app
        group: app
        mode: "0755"

    - name: Deploy application configuration
      ansible.builtin.template:
        src: app.conf.j2
        dest: /etc/example-app/app.conf
        owner: root
        group: root
        mode: "0644"
  become: true
```

`become: true` at the block level is inherited by the tasks inside. Other appropriate directives can be set at the block level, such as `when`, `environment`, `tags`, or privilege-escalation options. Some directives are evaluated per task rather than once before entering the block.

## 3. Detailed execution flow

Suppose a block has four tasks:

1. Create application directory.
2. Render configuration file.
3. Run configuration check command.
4. Start service.

If the third task returns `failed`:

- Tasks 1 and 2, which already ran, are not automatically undone.
- Ansible stops remaining tasks in the block on that host.
- Tasks in `rescue` execute in sequence.
- After `rescue`, tasks in `always` execute if the host is still able to run.
- After the block, Ansible proceeds according to the outcome and error-handling policy.

```text
block:
  task 1: ok
  task 2: changed
  task 3: failed
  task 4: does not run

rescue:
  task R1: ok
  task R2: ok

always:
  task A1: ok
  task A2: ok
```

If `rescue` succeeds, Ansible considers the original error handled for the run flow and continues as if the failed block task were resolved. However, statistics still reflect rescued failures, typically via the `rescued` field in `PLAY RECAP`. Therefore, a successful rescue does not mean no incident occurred.

If a task inside `rescue` also fails, remaining tasks in `rescue` stop on that host; `always` still executes if the host remains operational. Afterward, the host may end in a failed state.

## 4. Limitation: rescue does not handle every error

This is the most critical point when designing error handling.

`rescue` is triggered only when a task in the block returns `failed`. Errors caused by unreachable hosts or invalid task definitions do not trigger `rescue`/`always` via the block mechanism.

| Issue group | Example | Triggers rescue/always? | Handling approach |
| --- | --- | --- | --- |
| Task returns `failed` | Command returns non-zero exit code, module rejects config | Can trigger `rescue`; then `always` | Recover or report error |
| Host `unreachable` | SSH timeout, wrong port, DNS fails to resolve | No | Fix connectivity, inventory, credentials |
| Invalid task definition | Wrong module name, malformed task structure | No | Fix playbook, collection, syntax |

Example of a command that runs but returns a non-zero exit code:

```yaml
- name: Check application configuration
  ansible.builtin.command: /usr/sbin/example-check --config /etc/example-app/app.conf
  changed_when: false
```

If the program executes and returns non-zero, the `command` module typically returns `failed` and can trigger `rescue`. Conversely, if Ansible cannot connect to the host, the module cannot run on the target machine. Rescue does not fix networking, DNS, SSH, or credentials.

### 4.1. `failed_when` determines task status

You can define error conditions based on the program's contract:

```yaml
- name: Run a health check with an explicit failure condition
  ansible.builtin.command: /usr/local/bin/app-health-check
  register: health_result
  changed_when: false
  failed_when: health_result.rc not in [0, 2]
```

This example assumes exit codes 0 and 2 are acceptable results. Any other code causes the task to return `failed` and can trigger `rescue`. Setting `failed_when: false` arbitrarily prevents errors from triggering rescue as expected. Conditions must reflect actual business outcomes.

### 4.2. Do not confuse with `ignore_errors`

`ignore_errors: true` allows continuing after a task returns `failed`, without recovering resources. It does not handle unreachable errors, invalid task definitions, or syntax errors. Use `rescue` when intentional recovery actions are required; use ignore only when the error does not affect flow and a clear handling strategy already exists.

## 5. Reading errors with special variables

Inside `rescue`, Ansible provides two special variables:

- `ansible_failed_task`: the task object that returned `failed` and triggered rescue. Read the task name via `ansible_failed_task.name`.
- `ansible_failed_result`: the return result of the failed task, similar to data from a `register` variable.

Example:

```yaml
- name: Run validation with diagnostic handling
  block:
    - name: Validate application configuration
      ansible.builtin.command: /usr/local/bin/app-config-check
      changed_when: false

  rescue:
    - name: Report the failed task
      ansible.builtin.debug:
        msg:
          - "Failed task: {{ ansible_failed_task.name }}"
          - "Failure message: {{ ansible_failed_result.msg | default('No message returned') }}"
```

This example assumes the program exists on the target machine and can return error codes. In production systems, never print passwords, tokens, or sensitive config contents to logs.

### 5.1. Branching by failed task

```yaml
rescue:
  - name: Recover when configuration validation failed
    ansible.builtin.debug:
      msg: "Restore the previous configuration before retrying."
    when: ansible_failed_task.name == 'Validate application configuration'

  - name: Record an unexpected failure
    ansible.builtin.debug:
      msg: "Manual investigation is required."
    when: ansible_failed_task.name != 'Validate application configuration'
```

Task names are used for illustration. In real projects, you can also inspect the module or error payload to choose the right recovery step. Avoid applying the exact same rollback command for every failure cause.

### 5.2. Nested blocks

You can nest a block inside another block to isolate recovery scopes:

```yaml
- name: Deploy with nested error handling
  block:
    - name: Main deployment section
      block:
        - name: Run a validation step
          ansible.builtin.command: /usr/local/bin/app-check
          changed_when: false
      rescue:
        - name: Handle validation-specific failure
          ansible.builtin.debug:
            msg: "The inner block handled its validation error."

  rescue:
    - name: Handle an outer deployment failure
      ansible.builtin.debug:
        msg: "An unhandled failure reached the outer block."
```

If the inner `rescue` handles the error successfully, the outer `rescue` is not triggered by that original error. Starting in `ansible-core 2.14`, `ansible_failed_task` and `ansible_failed_result` propagate from an inner block to an outer block's rescue when the inner block does not handle the failure. If you rely on this behavior, pin the corresponding Ansible version.

## 6. Using `always` for cleanup and finalization

`always` suits actions that must run after the main flow, as long as the host remains capable of execution:

- Deleting temporary files or per-run staging directories.
- Recording final outcomes and timestamps.
- Releasing locks or stopping test processes.
- Collecting non-secret diagnostic details.
- Releasing temporary resources created for the task.

Example:

```yaml
- name: Run a temporary operation
  block:
    - name: Create a temporary marker
      ansible.builtin.copy:
        dest: /tmp/example-deploy.marker
        content: "deployment started"
        mode: "0600"

    - name: Validate application
      ansible.builtin.command: /usr/local/bin/app-check
      changed_when: false

  always:
    - name: Remove the temporary marker
      ansible.builtin.file:
        path: /tmp/example-deploy.marker
        state: absent
```

A fixed path in the example could collide with another run. In production, use a unique temporary directory per run, restrict permissions, and delete only resources created by the play itself.

**`always` is not an absolute guarantee.** Invalid task definitions and unreachable hosts do not trigger the block's `always` branch. If cleanup is required even when a host loses connectivity, design mechanisms outside the playbook such as self-expiring leases, controller-side cleanup, or independent recovery procedures.

Cleanup tasks themselves can also fail due to permissions, read-only filesystems, or missing resources. Do not automatically ignore all cleanup errors; log when resources fail to release.

## 7. Block-level directives

Certain directives placed at the block level are inherited by tasks inside, such as:

- `become`, `become_user`, and privilege-escalation options.
- `when` to evaluate conditions for tasks inside the block.
- `environment` to set environment variables.
- `tags` to group tasks by purpose.
- Other directives supported by Ansible at the task/block level.

Example:

```yaml
- name: Maintain the application service
  block:
    - name: Install application
      ansible.builtin.package:
        name: example-app
        state: present

    - name: Deploy service configuration
      ansible.builtin.template:
        src: app.conf.j2
        dest: /etc/example-app/app.conf
        mode: "0644"

    - name: Ensure the service is running
      ansible.builtin.service:
        name: example-app
        state: started

  become: true
  when: ansible_facts['os_family'] in ['Debian', 'RedHat']
  tags:
    - application
```

A block-level `when` condition is evaluated for each individual task; it is not evaluated only once before entering the block. If variables change mid-execution, be aware of when each task evaluates its condition.

A block groups a unit of tasks; it does not replace roles or plays. When workflows grow large, extract roles or task files with clear boundaries, and use blocks where shared error handling is needed.

## 8. Controlled recovery and rollback

`rescue` does not roll back automatically. Authors must supply recovery tasks tailored to the application and data. A typical flow includes:

1. Save the current configuration or release version.
2. Attempt to deploy the new configuration.
3. Run syntax validation and health checks.
4. If an error occurs, restore the previous version.
5. Verify state after restoration.
6. Regardless of success or failure, release temporary resources.

Illustrative structural pattern:

```yaml
- name: Deploy configuration with recovery
  block:
    - name: Save the current configuration
      ansible.builtin.copy:
        src: /etc/example-app/app.conf
        dest: /var/backups/example-app/app.conf.previous
        remote_src: true
        mode: preserve
      become: true

    - name: Deploy the new configuration
      ansible.builtin.template:
        src: app.conf.j2
        dest: /etc/example-app/app.conf
        owner: root
        group: root
        mode: "0644"
      become: true

    - name: Validate the new configuration
      ansible.builtin.command: /usr/local/bin/example-app --check-config
      changed_when: false

    - name: Restart the application
      ansible.builtin.service:
        name: example-app
        state: restarted
      become: true

  rescue:
    - name: Restore the previous configuration
      ansible.builtin.copy:
        src: /var/backups/example-app/app.conf.previous
        dest: /etc/example-app/app.conf
        remote_src: true
        owner: root
        group: root
        mode: "0644"
      become: true

    - name: Recheck restored configuration
      ansible.builtin.command: /usr/local/bin/example-app --check-config
      changed_when: false

    - name: Restart with restored configuration
      ansible.builtin.service:
        name: example-app
        state: restarted
      become: true

  always:
    - name: Record finalization
      ansible.builtin.debug:
        msg: "Deployment block reached finalization."
```

**Adjust this pattern before real use.** It assumes the old configuration file exists, the backup directory exists, and the validation command is valid. On a fresh install, the backup step would fail and `rescue` would have no file to restore. Production playbooks must handle cases where no prior configuration exists.

For many applications, deploying into versioned release directories and switching a symlink/current release after verification makes rollback easier than overwriting live configurations in place. Either way, verify post-recovery state.

### 8.1. What to verify after rollback

- Was the backup created on the right host and from the right version?
- Does the backup file have appropriate permissions/ownership?
- Is any other job modifying the same file?
- Has the service reloaded the old configuration?
- Did post-restore health checks succeed?
- If the restore task fails, does the playbook clearly report that manual intervention is needed?

Do not report deployment success simply because `rescue` ran; confirm the target state.

## 9. Combining with handlers

Handlers normally run at the end of a play when notified by tasks via `notify`. If a task reports `changed` and a later task fails on the same host, notified handlers may not run on the failed host by default. This can leave a new config file on disk while the running service has not loaded it.

Consider `force_handlers: true` on the play, `--force-handlers` on the CLI, or intentionally flushing handlers in `rescue`:

```yaml
- name: Deploy and flush notified handlers during recovery
  block:
    - name: Update application configuration
      ansible.builtin.template:
        src: app.conf.j2
        dest: /etc/example-app/app.conf
      notify: Restart example app

    - name: Validate deployment
      ansible.builtin.command: /usr/local/bin/example-app --check-config
      changed_when: false

  rescue:
    - name: Run handlers already notified
      ansible.builtin.meta: flush_handlers

  handlers:
    - name: Restart example app
      ansible.builtin.service:
        name: example-app
        state: restarted
      become: true
```

This example only demonstrates executing already-notified handlers using `meta: flush_handlers`. Evaluate configuration state before restarting; a restart will not fix a broken configuration file. Even with force handlers enabled, an unreachable host will still prevent handlers from running.

## 10. Impact on PLAY RECAP and play-stop policies

When `rescue` succeeds, the original error is treated as handled so execution continues, yet statistics still count the rescued failures.

Illustrative recap example:

```text
PLAY RECAP ************************************************************
localhost : ok=5 changed=1 unreachable=0 failed=0 skipped=0 rescued=1 ignored=0
```

Counts depend on play contents and callback plugins. The key point is that `rescued=1` shows a task failed and was handled via rescue. Never look solely at `failed=0` and conclude no incident occurred.

### 10.1. `any_errors_fatal`

If an unhandled error must stop the play across all hosts, you can use:

```yaml
- name: Critical maintenance
  hosts: all
  any_errors_fatal: true

  tasks:
    - name: Check a critical precondition
      block:
        - name: Verify maintenance readiness
          ansible.builtin.command: /usr/local/bin/check-maintenance-ready
          changed_when: false
      rescue:
        - name: Stop when recovery cannot make the host safe
          ansible.builtin.fail:
            msg: "Critical precondition failed; stop the rollout."
```

`any_errors_fatal` applies to unhandled task failures. If `rescue` succeeds, the original error counts as handled so execution continues. If `rescue` calls `fail` or another recovery task fails, the unhandled error can stop the play per policy.

### 10.2. `serial` and `max_fail_percentage`

In rolling deployments, you can limit failed hosts per batch:

```yaml
- name: Rolling deployment with a failure threshold
  hosts: web
  serial: 10
  max_fail_percentage: 20

  tasks:
    - name: Illustrative deployment step
      ansible.builtin.debug:
        msg: "A real deployment task would run here."
```

This example illustrates batch configuration. `max_fail_percentage` applies per batch when combined with `serial`. The threshold must be exceeded—not merely equaled—to trigger a stop. Errors successfully handled by `rescue` do not count as unhandled failures toward the threshold.

## 11. Practice on localhost

This exercise creates an intentional failure with `ansible.builtin.fail`, requiring no SSH or external infrastructure. We will observe the task in `block` stopping, `rescue` running, and `always` executing.

Save `block-rescue-demo.yml`:

```yaml
---
- name: Practice block, rescue and always
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    simulate_failure: true
    practice_dir: /tmp/ansible-block-rescue-demo

  pre_tasks:
    - name: Prepare the practice directory
      ansible.builtin.file:
        path: "{{ practice_dir }}"
        state: directory
        mode: "0700"

  tasks:
    - name: Demonstrate recovery and finalization
      block:
        - name: Create a marker before the operation
          ansible.builtin.copy:
            dest: "{{ practice_dir }}/started.txt"
            content: "The block started."
            mode: "0600"

        - name: Simulate a failed operation
          ansible.builtin.fail:
            msg: "Intentional failure to activate rescue."
          when: simulate_failure | bool

        - name: This task will not run after the failure
          ansible.builtin.debug:
            msg: "This message should not appear."

      rescue:
        - name: Display the failed task name
          ansible.builtin.debug:
            msg: "Failed task: {{ ansible_failed_task.name }}"

        - name: Display the failure reason
          ansible.builtin.debug:
            msg: "{{ ansible_failed_result.msg | default('No message') }}"

        - name: Write a recovery marker
          ansible.builtin.copy:
            dest: "{{ practice_dir }}/rescued.txt"
            content: "The rescue section completed."
            mode: "0600"

      always:
        - name: Announce finalization
          ansible.builtin.debug:
            msg: "The always section has been reached."

        - name: Remove the temporary start marker
          ansible.builtin.file:
            path: "{{ practice_dir }}/started.txt"
            state: absent

    - name: Verify the rescue marker
      ansible.builtin.stat:
        path: "{{ practice_dir }}/rescued.txt"
      register: recovery_marker

    - name: Confirm recovery was recorded
      ansible.builtin.assert:
        that:
          - "recovery_marker.stat.exists"
        fail_msg: "The rescue marker was not created."

  post_tasks:
    - name: Remove the exercise directory
      ansible.builtin.file:
        path: "{{ practice_dir }}"
        state: absent
```

The playbook creates a dedicated directory in `/tmp/ansible-block-rescue-demo`, writes a marker, simulates failure, writes a recovery marker, and removes the directory in `post_tasks`. If that path already contains your data, change `practice_dir` to a separate directory before running; the final task deletes the entire directory.

### 11.1. Checking syntax and host list

```bash
ansible-playbook -i 'localhost,' block-rescue-demo.yml --syntax-check
ansible-playbook -i 'localhost,' block-rescue-demo.yml --list-hosts
```

The comma in `'localhost,'` denotes an inline inventory. `connection: local` requires no SSH.

### 11.2. Running and observing

```bash
ansible-playbook -i 'localhost,' block-rescue-demo.yml
```

Expected output flow:

```text
TASK [Create a marker before the operation] **************************
changed: [localhost]

TASK [Simulate a failed operation] ***********************************
fatal: [localhost]: FAILED! => {"msg": "Intentional failure..."}

TASK [Display the failed task name] **********************************
ok: [localhost] => {
    "msg": "Failed task: Simulate a failed operation"
}

TASK [Display the failure reason] ************************************
ok: [localhost] => {
    "msg": "Intentional failure to activate rescue."
}

TASK [Write a recovery marker] ****************************************
changed: [localhost]

TASK [Announce finalization] ******************************************
ok: [localhost] => {
    "msg": "The always section has been reached."
}

TASK [Remove the temporary start marker] *****************************
changed: [localhost]
```

Subsequent steps after the block check the recovery marker and clean up the directory. Because `rescue` succeeded, the play continues; the recap still contains the `rescued` counter.

### 11.3. Running without triggering an error

Change the variable to:

```yaml
simulate_failure: false
```

The failure-simulation task is skipped due to `false`; the next task inside the block runs normally. `rescue` does not run because no failure occurred; `always` still runs and removes the marker.

### 11.4. Observing rescue failure

You can temporarily edit a task inside `rescue` to call `ansible.builtin.fail`. Subsequent tasks in `rescue` will not run, while `always` still executes if the host remains capable. Restore the original content afterward.

## 12. Common design mistakes

| Misconception | Why it is wrong | Proper approach |
| --- | --- | --- |
| Thinking rescue handles all errors | Rescue only runs when a task returns `failed` | Distinguish failed, unreachable, and definition errors |
| Using `always` for cleanup when SSH drops | Unreachable hosts do not trigger block `always` | Maintain off-host cleanup or self-expiring leases |
| Assuming rescue automatically rolls back | Rescue only runs tasks defined by the author | Save prior state and write verified restore tasks |
| Backing up after overwriting a file | The old version is already lost | Back up first or use versioned releases |
| Broadly ignoring errors | Masks task failures without restoring state | Use `rescue` tailored to the cause |
| Rescue success means no incident occurred | Recap still records `rescued` | Track `rescued` and preserve diagnostic logs |
| Cleanup uses a shared fixed path | May delete another run's data | Use run-scoped unique directories with restricted permissions |
| Cleanup fails but reports completion | Temporary resources may remain behind | Verify cleanup results |
| Handlers do not run after error | Notified handlers may skip on failed hosts by default | Evaluate `force_handlers` or `flush_handlers` carefully |
| A single oversized block | Hard to define rollback boundaries | Split blocks by logical unit of work |

### 12.1. Do not turn rescue into a false success

A `rescue` that only prints `"continue"` does not prove the system recovered:

```yaml
rescue:
  - name: Ignore everything
    ansible.builtin.debug:
      msg: "Something failed, but continue."
```

A responsible `rescue` performs a clear action: restore state, switch to a fallback, collect evidence and stop, or bring the system to a safe state. If recovery is impossible, call `ansible.builtin.fail` with an informative message rather than continuing silently.

## 13. Workflow for applying across multiple hosts

Before a real deployment, determine:

1. **Block boundaries:** which tasks form a unit of work requiring joint recovery?
2. **Error categories:** which errors return `failed`, and which are `unreachable` or definition errors?
3. **Pre-change evidence:** are backups, current release IDs, checksums, and recovery info ready?
4. **Rescue plan:** which tasks return the host to a safe state? Is there a post-restore check?
5. **Always tasks:** which temporary resources must be freed? Which hosts can cleanup reach?
6. **Handlers:** if config changed but the service has not restarted, what state is acceptable?
7. **Rollout policy:** use `serial`, `max_fail_percentage`, or `any_errors_fatal` to govern stopping?
8. **Result observation:** inspect task logs, `PLAY RECAP`, `rescued`, and cleanup failures; do not look solely at `failed=0`.

Combine verification commands:

```bash
ansible-inventory -i inventory.yml --graph
ansible-playbook -i inventory.yml site.yml --list-hosts
ansible-playbook -i inventory.yml site.yml --syntax-check
ansible-playbook -i inventory.yml site.yml --check --diff
```

Check mode does not perfectly simulate every module or rescue branch. The `fail` module can still return failed in check mode; cleanup depending on resources not yet created may also behave differently from a live run. Test in staging and review each module's check-mode support.

For sensitive deployments, retain logs by host, playbook/collection version, inventory, operator, and timestamp. Never place secrets in logs; use Vault/credential stores and selective `no_log: true`.

## 14. Self-check questions

**1. What is a block useful for when it has no rescue and always?**  
It still groups tasks and lets tasks inherit block-level directives.

**2. When does rescue run?**  
When a task inside the block returns `failed`.

**3. Does an unreachable host trigger rescue or always?**  
No, not through normal block semantics. Connection issues require separate handling and recovery mechanisms.

**4. Does always guarantee cleanup when a task definition is invalid?**  
No. Invalid task definitions do not trigger the block branches.

**5. What does `ansible_failed_task.name` tell you?**  
The name of the task that returned `failed` and triggered rescue.

**6. What is `ansible_failed_result` used for?**  
Reading the return result of the failed task without explicitly registering that task just for use inside `rescue`.

**7. Is a successful rescue still recorded in the recap?**  
Yes. The `rescued` field displays the number of errors handled through rescue.

**8. Does rescue automatically revert changes made prior to the error?**  
No. You must write explicit backup/restore tasks or a rollback strategy.

**9. Why might a handler not run after a task error?**  
By default, notified handlers may not execute on a failed host; you can evaluate `force_handlers` or `flush_handlers`.

**10. What happens if cleanup inside always fails?**  
A failing cleanup task can also cause the host to fail; investigate instead of ignoring it by default.

**11. Should you use ignore_errors instead of rescue?**  
No. Ignore only skips certain task failures; rescue allows intentional recovery actions.

**12. Does a successful rescue mean the deployment had zero errors?**  
No. Track `rescued`, verify post-recovery state, and decide whether to alert or halt the rollout.

## Official Documentation

- [Blocks — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html): `block/rescue/always` syntax, inherited directives, and error-handling limits.
- [Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): `ignore_errors`, `ignore_unreachable`, handlers, and play-stop policies.
- [Playbook keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): keyword scopes and meanings, including `any_errors_fatal` and `max_fail_percentage`.
- [Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html): `notify`, handlers, and execution timing.
- [Using check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): predicting changes and check mode limits.
