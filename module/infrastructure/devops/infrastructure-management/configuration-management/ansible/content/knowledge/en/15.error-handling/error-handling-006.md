# Distinguishing ignore_errors, ignore_unreachable, and Recovery Handling

## Lesson Objectives

In Ansible operations, errors can stem from a misbehaving task, an unready service, insufficient permissions, or a disconnected target host. Each error type requires a different response. After this lesson, you will be able to:

- Distinguish a **failed** task from an **UNREACHABLE** host, and understand the scopes of `ignore_errors` and `ignore_unreachable`.
- Choose the right place for error-ignoring options: at the task or play level, and evaluate effects on subsequent tasks.
- Use `block`, `rescue`, and `always` to organize workflows when a task fails.
- Understand the limits of `rescue` for connection errors and how to bring removed hosts back into a play with `meta: clear_host_errors`.
- Adjust outcomes using `failed_when`, `changed_when`, retries, and `until` conditions.
- Choose between ignoring errors, recovering, stopping the play, halting the entire run, or continuing on remaining hosts.
- Write error-handling workflows testable on localhost before applying them to real infrastructure playbooks.

The Ansible module automates configuration across inventories, connections, playbooks, modules, Jinja2 variables, roles, collections, and Vault. Reliable operations require explicitly specifying **which errors can be ignored, which require remediation, and when deployment must stop**. Uncontrolled error ignoring can cause a playbook to report success even when configuration never reached the desired state.

## 1. Distinguishing task failed and host unreachable

Ansible handles two primary failure situations separately:

| Status | Meaning | Example |
| --- | --- | --- |
| **FAILED** | Ansible executed the task, but the task reported an error or failure condition | Command returns non-zero exit code, module cannot install package, assertion fails |
| **UNREACHABLE** | Ansible could not establish a connection to the host to continue execution | SSH timeout, wrong key, DNS fails to resolve, connection plugin cannot connect |
| **SKIPPED** | Task did not run due to condition, tag, or skip mechanism | `when` evaluates to false |
| **OK** | Task succeeded without reporting changes | Checking state already compliant |
| **CHANGED** | Task succeeded and reported state modifications | Creating a file, updating a package or metadata |

Example of a task failing due to non-zero exit code:

```yaml
- name: Check command that may fail
  ansible.builtin.command:
    argv:
      - /usr/bin/false
```

The command module can run on the host yet receives a non-zero exit code, so Ansible marks the task `FAILED`.

Conversely, if SSH cannot connect, the task never runs on the managed node. Ansible marks the host `UNREACHABLE` and normally removes that host from subsequent tasks in the play.

```text
                    Task scheduled to run
                           |
                           v
                  Did Ansible connect?
                      /          \
                    Yes           No
                    |              |
                    v              v
               Run module      UNREACHABLE
                    |          Host removed from
              Module succeeded?  current play
                /       \
              Yes        No
              |           |
              v           v
             OK         FAILED
```

**Core distinction:** `ignore_errors` handles a task's `failed` result; `ignore_unreachable` handles the host unreachable state. These two options do not substitute for one another.

## 2. ignore_errors: ignoring failed tasks

`ignore_errors: true` instructs Ansible to continue running subsequent tasks on the host when an executed task reports `failed`, within the scope where the option is set.

Example:

```yaml
---
- name: Continue after a failed task
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Try running false command
      ansible.builtin.command:
        argv:
          - /usr/bin/false
      ignore_errors: true

    - name: Subsequent task still runs
      ansible.builtin.debug:
        msg: "Play continues after failed task."
```

Run in a POSIX environment with `/usr/bin/false`:

```bash
ansible-playbook -i localhost, ignore-errors.yml
```

The first task is still recorded as failed/ignored in the results; the next task proceeds. Depending on recap display and version, the host may still show an `ignored` count. **Ignoring an error does not mean the error never happened or that its cause was resolved.**

### 2.1. When is it appropriate?

Consider `ignore_errors` when a task is an optional check, a non-mandatory probe, or a failure already handled by downstream logic. However, if a failure needs to inform decisions, use `register` and evaluate results rather than blindly ignoring errors.

Example checking an optional file:

```yaml
- name: Read optional file info
  ansible.builtin.command:
    argv:
      - /usr/bin/test
      - -f
      - /opt/example/optional.flag
  register: optional_file_check
  changed_when: false
  failed_when: false

- name: Report missing file
  ansible.builtin.debug:
    msg: "Optional flag is absent."
  when: optional_file_check.rc != 0
```

Here, `failed_when: false` prevents the task from being treated as failed for any return code. This fits when non-zero codes are designed as check signals. Yet if the command can fail for another reason (such as lacking execute permission), this approach could hide unexpected errors. In such cases, inspect explicit exit codes and fail on unacceptable errors.

### 2.2. What ignore_errors does not handle

`ignore_errors` is not a catch-all mechanism. It does not protect against:

- Host unreachable errors from SSH/WinRM or connection plugins.
- Playbook/YAML syntax parse errors occurring before tasks execute.
- Task construction failures or undefined errors happening during pre-execution processing outside this option's control.
- Failures that prevent Ansible from continuing the control flow.
- A failing task that leaves data or the system in an unsafe state.

Therefore, never set `ignore_errors: true` globally just "to let the playbook finish." Doing so undermines detection of genuine deployment failures.

## 3. ignore_unreachable: ignoring unreachable hosts

`ignore_unreachable: true` allows the playbook to continue subsequent tasks for a host marked unreachable, subject to its scope and subsequent connection attempts.

Example:

```yaml
---
- name: Ignore unreachable host in an optional step
  hosts: lab
  gather_facts: false

  tasks:
    - name: Attempt to reach host
      ansible.builtin.ping:
      ignore_unreachable: true

    - name: Record host continuing in play
      ansible.builtin.debug:
        msg: "Host remains in the control flow."
```

Here, `ansible.builtin.ping` is the Ansible module testing connectivity over the connection plugin, not ICMP. If the host cannot be reached, the task is marked unreachable, yet the option allows task flow to continue instead of dropping the host by default.

**Do not assume `ignore_unreachable` fixes connectivity.** If SSH still times out or credentials are wrong, subsequent remote tasks will remain unreachable. The option only changes how Ansible handles the failure state within the play.

### 3.1. Task and play scope

Can be placed on a task:

```yaml
- name: Connection step that might not be ready
  ansible.builtin.ping:
  ignore_unreachable: true
```

Or placed at the play level to apply across tasks in the play:

```yaml
- name: Play with ignore unreachable policy
  hosts: lab
  ignore_unreachable: true
  gather_facts: false
  tasks:
    - name: Check host
      ansible.builtin.ping:
```

Use at the task level when only one operation may skip connectivity errors. Use at the play level when a policy for the entire play is explicitly established. Avoid setting it broader than needed, as subsequent management tasks might keep attempting to run against disconnected hosts.

## 4. Comparing the two options

| Criterion | `ignore_errors` | `ignore_unreachable` |
| --- | --- | --- |
| Handles | Failed task | Unreachable host |
| Did the task execute? | Yes, task produced a failed result | Connection failed so module did not run normally |
| Subsequent tasks on host | Continue along play flow | Can continue control flow, though reconnecting may still fail |
| Fixes error root cause? | No | No |
| Example | Command returns `rc=1` | SSH timeout |
| Suitable for | Failure verified to be non-blocking | Temporarily unavailable host where skipping is approved |

Do not treat these two flags as a "safety switch." Record outcomes, classify errors, and enforce clear stop conditions for mandatory operations.

## 5. Reading results with register and inspecting causes

If a step may fail while the playbook still must make decisions, use `register`:

```yaml
- name: Check optional endpoint
  ansible.builtin.command:
    argv:
      - /usr/bin/test
      - -f
      - /etc/example/optional.conf
  register: optional_check
  changed_when: false
  failed_when: false

- name: Record result
  ansible.builtin.debug:
    msg: "rc={{ optional_check.rc }}"
```

For an executed task, `register` typically contains `rc`, `stdout`, `stderr`, and related metadata. From there, separate acceptable outcomes from unacceptable errors.

Example accepting only exit codes 0 or 1:

```yaml
- name: Check file and classify result
  ansible.builtin.command:
    argv:
      - /usr/bin/test
      - -f
      - /etc/example/optional.conf
  register: file_check
  changed_when: false
  failed_when: file_check.rc not in [0, 1]
```

Code 0 means the file exists; code 1 means the file does not exist. Other codes are treated as errors requiring a halt. This is an intentional check, much better than letting all errors pass.

### 5.1. failed_when and multi-condition expressions

`failed_when` determines when Ansible treats a task as failed. Example:

```yaml
- name: Run health check
  ansible.builtin.command:
    argv:
      - /usr/local/bin/app-health
  register: health
  changed_when: false
  failed_when: health.rc != 0 or 'unhealthy' in health.stdout
```

The task fails when exit code is non-zero **or** output contains `unhealthy`.

When using a list of conditions:

```yaml
failed_when:
  - result.rc != 0
  - "'fatal' in result.stderr"
```

Items in a `failed_when` list are combined with **AND**: the task is marked failed only when both expressions are true. If OR is intended, put `or` inside a single expression as shown above.

Similarly, `changed_when` controls the changed status; it neither fixes errors nor decides whether a host is retained after becoming unreachable.

## 6. Using block, rescue, and always to recover from failed tasks

`block` groups tasks together. When a task inside `block` fails, Ansible can run tasks in `rescue` to handle it, followed by `always` for steps required whether the block succeeded or failed.

```text
block:
  Task A
  Task B (failed)
       |
       v
    rescue
  Remediate / log
       |
       v
    always
  Collect / cleanup
```

Example:

```yaml
---
- name: Handle errors within a workflow
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Workflow with recovery
      block:
        - name: Preparation step
          ansible.builtin.debug:
            msg: "Prepare operation"

        - name: Step that might fail
          ansible.builtin.command:
            argv:
              - /usr/bin/false

      rescue:
        - name: Log and handle error
          ansible.builtin.debug:
            msg: "Block failed; rescue section is running."

      always:
        - name: Clean up or log completion
          ansible.builtin.debug:
            msg: "Always section runs after block/rescue."
```

In this lab example, the `false` task fails; `rescue` runs; then `always` runs. Because `rescue` handled the error in Ansible's flow, the play can continue past the block. However, that **does not prove business recovery succeeded**; if failure still must halt the play, call `fail` after inspection or let verification conditions decide.

### 6.1. Rescue must genuinely recover

Do not merely log a message and assume the error is resolved. Example:

```yaml
rescue:
  - name: Attempt to recover service
    ansible.builtin.service:
      name: example-web
      state: started
    register: recovery_result

  - name: Verify recovery succeeded
    ansible.builtin.assert:
      that:
        - recovery_result is succeeded
      fail_msg: "Unable to recover service."
```

In real scenarios, a `service` task succeeding does not prove the service handles traffic properly; add an appropriate health check. If a rescue task fails, the block can still fail the host.

### 6.2. Which errors do not trigger rescue?

A critical limitation: **unreachable errors do not trigger rescue the way normal failed tasks do**. When Ansible cannot contact a host, it cannot run recovery tasks on that host. Likewise, syntax errors or certain pre-task control failures are not handled by `block/rescue`.

Therefore:
- Use `block/rescue` for executable task failures with a remediation plan.
- Use `ignore_unreachable` when policy allows temporarily skipping disconnected hosts.
- Use `meta: clear_host_errors` when bringing failed/unreachable hosts back into subsequent plays.
- Restore DNS, network, SSH, credentials, or connection services via appropriate operational workflows; rescue cannot reopen broken connections on its own.

## 7. always: cleanup and recording final results

`always` is typically used for work that must run after the block regardless of whether main tasks succeeded or fell back to `rescue`: logging, cleaning temporary files, collecting metadata, or closing a coordination step.

Example:

```yaml
- name: Ensure workflow completion is recorded
  block:
    - name: Perform work
      ansible.builtin.debug:
        msg: "Work completed."

  rescue:
    - name: Record failure
      ansible.builtin.debug:
        msg: "Work failed."

  always:
    - name: Record completion
      ansible.builtin.debug:
        msg: "End of workflow."
```

Understand the exact scope: `always` is part of the `block/rescue` mechanism and runs along task execution paths Ansible controls. When a host is unreachable, Ansible cannot run remote tasks on that host, so **do not treat `always` as guaranteed cleanup across all connectivity losses**.

If cleanup is required on the control node or external systems, design tasks running on an accessible host (e.g., delegated to `localhost`) and track clearly which data was created prior to failure.

## 8. Bringing failed hosts back with meta: clear_host_errors

An unreachable host is normally dropped from remaining tasks in the current play. If you want to retry in a later play after having a chance to restore connectivity, use:

```yaml
- name: Initial host processing play
  hosts: lab
  gather_facts: false
  tasks:
    - name: Try ping without stopping play solely for unreachable hosts
      ansible.builtin.ping:
      ignore_unreachable: true

- name: Bring failed hosts back and retry
  hosts: lab
  gather_facts: false
  tasks:
    - name: Clear failed and unreachable status
      ansible.builtin.meta: clear_host_errors

    - name: Retry connection
      ansible.builtin.ping:
```

`meta: clear_host_errors` resets failed/unreachable states so hosts are reconsidered in **subsequent plays**. It does not alter networking, fix SSH keys, or guarantee the next ping succeeds.

The proper sequence is usually:

1. Record which hosts were unreachable and why from output/logs.
2. Ensure external conditions have been addressed where possible: DNS, network, firewall, SSH daemon, credentials, bastion.
3. In an appropriate play, use `meta: clear_host_errors` to reset host state.
4. Run a connection-check task again.
5. Proceed with management tasks only once connectivity and preconditions pass.

If no remediation took place, clearing errors simply makes Ansible retry a host that still cannot connect.

## 9. Combining retries, delay, and until for transient errors

Not all errors should be ignored. A service may take several seconds to start, a health endpoint might not respond immediately, or a lock file might temporarily exist. When an error is **likely to resolve within a bounded window**, retry with `until`:

```yaml
- name: Wait for endpoint readiness
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    status_code: 200
  register: health_result
  retries: 10
  delay: 3
  until: health_result.status == 200
```

Ansible retries the task until the `until` condition becomes true or attempts are exhausted. This example executes on the managed node running the task; `localhost` refers to that host's loopback, not the control node by default.

Parameters:

| Parameter | Meaning |
| --- | --- |
| `retries` | Maximum number of retries |
| `delay` | Wait interval between attempts |
| `until` | Condition stopping retries when expression evaluates to true |
| `register` | Stores latest attempt result for condition and subsequent tasks |

If retries run out while the condition remains false, the task fails unless another handling policy applies. Never use `ignore_errors` instead of retry when the failure is genuinely a transient wait state.

### 9.1. Retries do not fix permanent failures

Retries fit when expecting a service to become ready within a finite period. They do not fix:
- Wrong URL or port.
- Permanent firewall blocks.
- Incorrect credentials.
- Uninstalled service.
- Configuration errors preventing the process from starting.

Choose total retry duration deliberately. For example, `10` retries with `3` seconds delay can make the task wait tens of seconds, excluding per-attempt execution time. Depending on Ansible version and semantics, the initial run counts toward attempts; check output and documentation for your version.

### 9.2. force_handlers is a handler policy, not error ignoring

If a task notifies a handler and a later task on the same host fails, handlers normally do not run by default. You can consider `force_handlers: true`:

```yaml
- name: Apply configuration with explicit handler policy
  hosts: web
  force_handlers: true
  tasks:
    - name: Update configuration
      ansible.builtin.copy:
        src: files/app.conf
        dest: /etc/example/app.conf
      notify: Reload application

    - name: A later validation task may fail
      ansible.builtin.command:
        argv:
          - /usr/local/bin/app-validate-state

  handlers:
    - name: Reload application
      ansible.builtin.service:
        name: example
        state: reloaded
```

`force_handlers` determines whether already-notified handlers execute after a failed task; it does **not** ignore task errors, fix broken files, or guarantee execution on unreachable hosts. Enable it only when the handler action is safe even in a failing deployment state. If validation detects a bad configuration file, validate before replacing or use proper rollback; never force-reload an unverified configuration.

## 10. Deciding error scope: continue host, stop play, or stop all

Beyond ignoring errors, Ansible offers deployment scope controls:

| Mechanism | Effect |
| --- | --- |
| `ignore_errors` | Ignores failed task and continues on host |
| `ignore_unreachable` | Continues control flow on unreachable host within set scope |
| `any_errors_fatal: true` | A fatal error can stop the play across hosts per Ansible policy |
| `max_fail_percentage` | Stops the play when failed host ratio exceeds configured threshold |
| `serial` | Splits hosts into batches for sequential/bounded deployment |
| `meta: end_host` | Ends the play for current host without failing the play |
| `meta: end_play` | Ends the current play |
| `meta: clear_host_errors` | Clears failed/unreachable state so hosts can participate in later plays |

Example limiting rollout by batch:

```yaml
- name: Roll out in small batches
  hosts: web
  serial: 2
  max_fail_percentage: 25
  tasks:
    - name: Check service
      ansible.builtin.debug:
        msg: "Check host before rollout."
```

`max_fail_percentage` is computed per active batch when combined with `serial`; understand the calculation so you do not accidentally permit too many failing hosts. In critical environments, combine small batches, health checks, threshold stops, and rollback workflows.

Example deliberately ending a host:

```yaml
- name: Skip host outside deployment scope
  ansible.builtin.meta: end_host
```

Use `end_host` when a host does not qualify and skipping is an explicit decision; if a host has invalid mandatory config, fail with `assert` instead of ending silently.

## 11. Self-contained lab: testing ignore_errors and block/rescue/always

The following example runs on localhost, needs no SSH, and modifies no services. It uses `/usr/bin/false` on POSIX environments to create a controlled task failure.

Create `error-handling-lab.yml`:

```yaml
---
- name: Observe failed and rescue
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Ignore an intentionally failed task
      ansible.builtin.command:
        argv:
          - /usr/bin/false
      ignore_errors: true
      register: ignored_result

    - name: Confirm next task runs
      ansible.builtin.debug:
        msg: "Ignore errors allowed the play to continue."

    - name: Test block rescue
      block:
        - name: Create failed task inside block
          ansible.builtin.command:
            argv:
              - /usr/bin/false

      rescue:
        - name: Log rescue execution
          ansible.builtin.debug:
            msg: "Rescue section was executed."

      always:
        - name: Log always execution
          ansible.builtin.debug:
            msg: "Always section was executed."

    - name: End lab
      ansible.builtin.debug:
        msg: "Lab completed."
```

Run:

```bash
ansible-playbook -i localhost, error-handling-lab.yml
```

Results to observe:
- First task fails yet is ignored; next task runs.
- Failed task inside block causes Ansible to execute `rescue`.
- After `rescue`, `always` executes.
- Play continues to the final task because `rescue` handled the failure flow per Ansible semantics.

`/usr/bin/false` is a POSIX command; if your environment lacks that path, substitute an appropriate command returning non-zero. Do not use this lab as a production error-handling template without replacing simulations with real recovery actions and validation.

## 12. Simulating unreachable and a safe approach

Unreachable errors require a connection that actually fails; they cannot be accurately simulated with a local module alone. In a lab environment with an SSH inventory, use a permitted test host with a non-working address or port:

```ini
[unreachable_lab]
offline01 ansible_host=192.0.2.250 ansible_user=labuser ansible_port=2222
```

This address is reserved for documentation and does not point to a real machine. Never run examples against production systems. Example play:

```yaml
---
- name: Observe ignore_unreachable
  hosts: unreachable_lab
  gather_facts: false

  tasks:
    - name: Attempt connection
      ansible.builtin.ping:
      ignore_unreachable: true

    - name: Record continuing flow
      ansible.builtin.debug:
        msg: "Ansible continued task flow after unreachable."
```

Expected outcome: `ping` reports unreachable; `debug` may still be evaluated in the play flow thanks to the ignore option. Yet subsequent remote tasks still cannot succeed until the host is connectable.

To test recovery after connectivity is fixed in the lab, structure a subsequent play with `meta: clear_host_errors` and ping again as shown in section 8. The key takeaway is that **resetting Ansible state and restoring network/SSH are two independent tasks**.

## 13. Common mistakes in error handling

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Used `ignore_errors` yet host still dropped on SSH timeout | Error is unreachable, not a regular failed task | Use `ignore_unreachable` policy if permitted, then fix connectivity |
| Used `ignore_unreachable` yet next task stays unreachable | Option does not fix connection | Restore DNS/network/SSH/credentials, test connection again |
| `rescue` did not run after SSH timeout | Unreachable does not trigger rescue like failed tasks | Handle off-host and use a subsequent play to clear/retry |
| `always` did not clean files on disconnected host | Cannot run remote tasks when host is unreachable | Put cleanup where reachable or handle after recovery |
| Playbook reports success despite failing tasks | `ignore_errors` or `failed_when: false` masked failures | Log outcomes and inspect accepted failures; fail on unexpected errors |
| Handler skipped after notifying task and later task failed | Host failed before handler ran | Evaluate `force_handlers` and reload safety |
| Retries run too long or never finish | Large `retries`, bad delay, wrong `until` condition | Set finite bounds and accurate health checks |
| List `failed_when` behaves as AND instead of OR | List items are joined with AND | Write a single expression with `or` if needed |
| Rescue runs yet deployment remains broken | Rescue only runs declared tasks, does not guarantee business recovery | Check rescue outcomes and add `assert`/health checks |
| Used `clear_host_errors` yet host still fails to connect | Ansible state reset without fixing network/auth | Verify actual connectivity and credentials |
| Single host failure stops rollout unexpectedly | `any_errors_fatal`/`max_fail_percentage`/`serial` or strategy | Review rollout policy and stop scope |
| Used `end_host` to hide mandatory failures | Host skipped without meeting requirements | Use `assert`/`fail` if errors must block deployment |

Ordered diagnostic workflow:
1. Read task status: `failed`, `unreachable`, `skipped`, or `changed`.
2. If `failed`, inspect `rc`/`stdout`/`stderr` and `failed_when` conditions.
3. If `unreachable`, check connection plugin, DNS/IP, port, SSH/WinRM, key, user, and `become`.
4. Ignore only if policy permits continuing; otherwise preserve failure to stop the play.
5. If rescued, verify recovery actions actually succeeded.
6. Before re-running a host, restore connectivity, clear errors if needed, and re-verify.

## 14. Designing error handling for production

A playbook operating on real systems should define policies for each failure category:

- **Mandatory input errors:** Use `assert` to fail early; do not ignore.
- **Optional check errors:** Use `register`, classify exit codes, and accept only anticipated errors.
- **Recoverable task errors:** Use `block/rescue/always`, and verify state after rescue.
- **Connection errors:** Use retry strategies or `ignore_unreachable` only within narrow scope; once network recovers, clear host errors and re-test connectivity.
- **Batch deployment errors:** Use `serial` and failure thresholds to bound blast radius.
- **Service configuration changes:** Notify handlers only on `changed`; validate files before reloading and evaluate `force_handlers`.
- **Secrets and logs:** Never print tokens/passwords in `debug` or error output; use Vault, secret managers, and `no_log` appropriately.

Short pre-run checklist:
1. Identify which tasks are mandatory and which can be skipped.
2. Identify potential failure modes: task failed vs connection unreachable.
3. Choose the matching mechanism; avoid play-wide ignore if only one task is optional.
4. Record outcomes without masking unapproved errors.
5. Test on localhost or lab hosts; verify behavior when multiple hosts fail simultaneously.
6. Run `--syntax-check`, inspect `--list-hosts`, and use `--check --diff` where supported before live changes.
7. Set rollout/rollback thresholds and designate owners for handling disconnected hosts.

## 15. Self-check questions

1. Which two distinct statuses do `ignore_errors` and `ignore_unreachable` handle?
2. Why does ignoring failed tasks not mean Ansible can continue on an SSH-timed-out host?
3. When a task in a block fails, in what order does Ansible run `rescue` and `always`?
4. Why is `unreachable` not rescued like a regular failed task?
5. Does `meta: clear_host_errors` fix SSH or firewalls?
6. Why should you verify rescue outcomes instead of just printing a recovered message?
7. When can a file-check failure be treated as a valid outcome instead of `failed`?
8. Are list items in `failed_when` combined with AND or OR?
9. When is `retries`/`until` better than `ignore_errors`?
10. How do `force_handlers` and `ignore_unreachable` solve different problems?
11. Why can broad error ignoring create an inconsistent deployment across hosts?
12. During batched production rollouts, how do `serial` and `max_fail_percentage` limit risk?

**Completion criteria:** You accurately classify failed tasks vs unreachable hosts, apply ignore options with proper scope, recover from task errors using `block/rescue/always`, know how to re-validate hosts after disconnection, and design controlled stop/continue policies.

## References

- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Blocks and error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html)
- [Ansible — Special variables and meta tasks](https://docs.ansible.com/projects/ansible/latest/reference_appendices/special_variables.html)
- [Ansible — ansible.builtin.meta](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/meta_module.html)
- [Ansible — Retry task until condition](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html#retrying-a-task-until-a-condition-is-met)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
