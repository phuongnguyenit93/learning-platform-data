# Reading `ok`, `changed`, `skipped`, `failed`, and `unreachable` Statuses

## Learning Objectives

After this lesson, you will be able to:

- Read per-task results and the `PLAY RECAP` section of `ansible-playbook` for each managed host.
- Accurately distinguish `ok`, `changed`, `skipped`, `failed`, and `unreachable`, especially execution failures versus connection failures.
- Explain why `changed=0` is an important signal when checking convergence (*idempotency*), and why `changed=1` alone does not prove everything works correctly.
- Reproduce `ok`, `changed`, `skipped`, and `failed` scenarios safely using a test playbook on `localhost`.
- Diagnose root causes, choose remediation steps, and understand how `when`, `changed_when`, `failed_when`, `ignore_errors`, `ignore_unreachable`, and `block/rescue` affect reported outcomes.

## 1. Why Understanding Playbook Statuses Matters

When Ansible manages multiple machines, a playbook may run the same task on every host yet produce different outcomes. For example, a task creating a configuration directory:

- On `web01`, the directory already exists with the right permissions → `ok`.
- On `web02`, the directory did not exist so the module creates it → `changed`.
- On `db01`, the host does not satisfy the `when` condition → `skipped`.
- On `web03`, the module runs but permission is denied → `failed`.
- On `web04`, the SSH connection cannot be established → `unreachable`.

Key takeaway: **status is determined per task on each host**, and Ansible summarizes results per host at the end of the run. Never see a single successful line and conclude the entire playbook succeeded on every machine.

In this lesson, we assume playbooks manage Linux machines over SSH while using `localhost` for practice without relying on remote hosts. Status principles apply broadly, though connection troubleshooting differs for WinRM, network devices, or other connection plugins.

### Execution Flow and Where Statuses Appear

```text
ansible-playbook -i inventory.yml site.yml
                 |
                 v
          Inventory + host pattern
                 |
                 v
          PLAY [Play name]
                 |
                 v
          TASK [Task name]
            /    |      \
         web01 web02    db01
           |      |       |
          ok   changed  skipped / failed / unreachable
                 |
                 v
          Next TASK (if host remains active)
                 |
                 v
          PLAY RECAP: statistics for EACH host
```

Terminal output can vary in colors, host ordering, and layout depending on Ansible version, callback plugin, execution strategy, and concurrency. Focus on identifying the **task name, host, and result**, rather than relying on color alone.

## 2. Reading Line by Line During a Run

Hypothetical output from a configuration management playbook:

```text
PLAY [Standardize web servers] *****************************************

TASK [Ensure configuration directory exists] ***************************
ok: [web01]
changed: [web02]
skipping: [db01]

TASK [Check configuration file] ****************************************
fatal: [web03]: FAILED! => {"changed": false, "msg": "Permission denied"}
fatal: [web04]: UNREACHABLE! => {"changed": false, "msg": "Connection timed out"}
```

This is **illustrative output of selected tasks**, not a complete log of a full run.

| Log Line Format | Interpretation | What to Watch Out For |
| --- | --- | --- |
| `ok: [web01]` | Module/task completed successfully and reported no change in that execution | Could be a read-only check or a resource already in the desired state |
| `changed: [web02]` | Module/task succeeded and reported a change | Change is **reported by the module**; verify real-world effect |
| `skipping: [db01]` | Task or iteration was skipped | Usually because `when` evaluated false; inspect condition to confirm intent |
| `fatal: [web03]: FAILED!` | Task failed after being processed by Ansible | Inspect `msg`, `rc`, `stderr`, and failure condition |
| `fatal: [web04]: UNREACHABLE!` | Ansible could not connect to the host over the active transport | Check address, port, account, credentials, network, and connection plugin |

The `fatal` label in logs marks a failure outcome on that host; by default Ansible stops further tasks **on the failed host**, while continuing with remaining hosts. Continuation rules can be altered by `ignore_errors`, `ignore_unreachable`, `block/rescue`, or play-abort policies.

## 3. `ok` Status: Task Succeeded, No Change Reported

A task reports `ok` when Ansible considers execution successful and the result indicates **no change**. Example:

```yaml
---
- name: Check controller information
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Display message
      ansible.builtin.debug:
        msg: "Playbook is running"
```

Typical output:

```text
TASK [Display message] *************************************************
ok: [localhost] => {
    "msg": "Playbook is running"
}
```

`ansible.builtin.debug` only prints information; normally it makes no changes on a host. State-declarative modules such as `file`, `copy`, or `package` also return `ok` when current state **already matches** desired state.

**Do not over-interpret:** `ok` only means the task was deemed successful under Ansible's rules; it does not confirm the entire system is healthy, the application serves requests, or other tasks succeeded.

One detail in the summary counters: in `PLAY RECAP`, `ok=N` counts successful tasks **including those that reported `changed`**. Hence `ok` and `changed` are not mutually exclusive buckets in the summary table: `changed` is normally a subset of the successful task count.

## 4. `changed` Status: Ansible Reports a State Change

Configuration modules work toward a **desired state**. Example:

```yaml
- name: Ensure demonstration directory exists
  ansible.builtin.file:
    path: /tmp/ansible-playbook-status-demo
    state: directory
    mode: "0755"
```

If the directory does not exist, the module creates it and typically reports `changed`. When run again with the same configuration, if the directory exists with matching permissions, the module typically reports `ok`.

```text
First run:
  changed: [localhost]     # Created directory (if absent)

Second run:
  ok: [localhost]          # Directory already in desired state
```

This signals **idempotency**: re-running a task aimed at a fixed state without making unnecessary changes. However, a run with `changed=0` **does not automatically prove** all configuration requirements are met: tasks might not check the full goal, might have been skipped, or might contain logic errors.

### Why Do Read-Only Tasks Sometimes Report `changed`?

With `ansible.builtin.command` or `ansible.builtin.shell`, Ansible treats running the command as a change by default, even when the command only reads data.

Example:

```yaml
- name: Read uptime information
  ansible.builtin.command: uptime
  register: uptime_result
```

Even though `uptime` only reads data, the task may still report `changed`. To accurately reflect "read-only check" intent:

```yaml
- name: Read uptime information without reporting change
  ansible.builtin.command: uptime
  register: uptime_result
  changed_when: false
```

`changed_when` **adjusts how Ansible classifies the task result**; it does not undo or prevent system modifications. Setting `changed_when: false` on a command that actually modifies data **hides** the change signal. Only use it when you understand the exact side effects.

### `changed` Status and Handlers

A task reporting `changed` can trigger a handler declared via `notify`:

```yaml
tasks:
  - name: Update service configuration
    ansible.builtin.copy:
      src: files/app.conf
      dest: /etc/example-app/app.conf
      mode: "0644"
    notify: Restart service

handlers:
  - name: Restart service
    ansible.builtin.service:
      name: example-app
      state: restarted
```

This is a structural example requiring the source file and corresponding service on a real machine. Normally, a handler is notified only when the task reports `changed`, so false change reporting can cause unnecessary service restarts. On Linux, this operation also typically requires privilege escalation.

## 5. `skipped` Status: Task Was Not Executed

`skipped` usually appears when a `when` condition evaluates to false:

```yaml
- name: Display only in production environment
  ansible.builtin.debug:
    msg: "This is production"
  when: environment | default('development') == 'production'
```

If the host lacks an `environment` variable or its value differs from `production`:

```text
TASK [Display only in production environment] **************************
skipping: [localhost]
```

A skipped task **is not automatically an error**. What matters is distinguishing "skipped by design" from "skipped due to wrong variable or wrong condition".

Common cases to verify:

- `when` depends on variables from inventory, `group_vars`, `host_vars`, or facts.
- Task uses OS or environment conditions, such as `ansible_facts['os_family']`.
- A conditional branch targets only certain hosts while others are intentionally skipped.
- A module or action may report skipped in check mode if it does not support simulation.
- Inside a task with `loop`, individual items can be executed or skipped based on conditions, so check the associated `item`.

**Do not equate "missing from logs" with "skipped".** For example, when using `--tags` or `--skip-tags`, tasks outside the selected tags are excluded from execution and do not appear as `skipping` lines. To diagnose, review tags, conditionals, and host patterns.

When conditions grow complex, factor them into clearly named variables, verify values in a test environment, and avoid exposing sensitive data via `debug`.

## 6. `failed` Status: Task Was Processed but Did Not Succeed

`failed` generally means Ansible reached task execution, and either the module or the task's own failure criteria determined the operation failed.

Examples:

- Insufficient permissions to write to a system path.
- Module rejects invalid parameters, resource state, or missing dependencies.
- A `command`/`shell` invocation returns a non-zero exit code treated as an error.
- An `ansible.builtin.fail` task halts execution when a business/validation rule is unmet.
- `failed_when` is defined and evaluates to true.

Example intentionally triggering failure without affecting remote hosts:

```yaml
- name: Intentionally fail to demonstrate error handling
  ansible.builtin.fail:
    msg: "Simulated task failure"
  when: demo_fail | default(false) | bool
```

When `demo_fail=true`, typical output:

```text
TASK [Intentionally fail to demonstrate error handling] ****************
fatal: [localhost]: FAILED! => {
    "changed": false,
    "msg": "Simulated task failure"
}
```

By default, Ansible **halts subsequent tasks on the failed host** while continuing on other hosts. A task failing on one host does not mean all hosts failed.

### Distinguishing `failed` from `changed`

A task can apply changes and then fail partway through, or a module may report both `changed` and `failed` depending on circumstances. Never assume "`failed` means zero changes occurred". When investigating a deployment failure, inspect partial changes, actual host state, and recovery steps before re-running.

### `failed_when`: Defining Explicit Failure Criteria

Sometimes a program returns a specific non-zero exit code that represents an acceptable operational outcome. Example:

```yaml
- name: Check status per program exit convention
  ansible.builtin.command: /usr/local/bin/custom-check
  register: check_result
  changed_when: false
  failed_when: check_result.rc not in [0, 3]
```

This is an illustrative example and **will not run without the program** `/usr/local/bin/custom-check`. It assumes exit codes `0` and `3` are defined as valid outcomes by the tool. `failed_when` controls how failure is reported; it does not make a broken program work.

Prefer dedicated modules and explicit failure criteria; avoid putting `failed_when: false` across tasks to mask real errors.

## 7. `unreachable` Status: Ansible Cannot Contact the Host

`unreachable` is an error in the **connection/transport phase** between the control node and managed node. It typically occurs before a module can execute normally on the target host.

Example log:

```text
TASK [Check host] ******************************************************
fatal: [web04]: UNREACHABLE! => {
    "changed": false,
    "msg": "Failed to connect to the host via ssh: Connection timed out",
    "unreachable": true
}
```

In real systems, causes may include:

| Cause Category | Examples | Checks |
| --- | --- | --- |
| Target address | Wrong `ansible_host`, DNS fails to resolve | `ansible-inventory -i inventory.yml --host web04`; check DNS |
| Network path | Firewall, routing, ACL, or bastion blocking traffic | Test connectivity from **where Ansible runs** to the host |
| Port or protocol | Wrong `ansible_port`; SSH daemon not listening; wrong connection plugin | Check SSH/WinRM/network plugin config and actual port |
| Authentication | Wrong `ansible_user`, unauthorized SSH key, or invalid credential | Check account, host permissions, private key/credentials |
| Target machine | Host powered off, connection service not ready | Check host state via an appropriate management channel |

Here is the core distinction:

- `failed`: the task reached execution/evaluation and failed to meet success criteria.
- `unreachable`: Ansible **could not connect** or establish the required execution transport.

Not every target-side error is `unreachable`. For instance, if SSH succeeds but Python is missing so standard modules cannot run, the task may report `failed`. Read the `msg` field rather than guessing solely from the status label.

When a host is marked `UNREACHABLE`, Ansible removes it from the active host list for the remainder of the run by default. Tasks on other hosts can continue.

### Why Doesn't `ignore_errors` Solve `unreachable`?

`ignore_errors: true` is designed for task failures producing `failed`, **not connection errors where the host cannot be reached**. For hosts that may be temporarily offline, Ansible provides `ignore_unreachable`:

```yaml
- name: Check host that may be temporarily offline
  ansible.builtin.ping:
  ignore_unreachable: true
```

This option allows the play to continue attempting subsequent tasks on an unreachable host; it cannot fix DNS, networking, SSH, or credentials. Therefore, **do not enable it broadly just to make the recap look cleaner**. For hosts already removed from the active list, `ansible.builtin.meta: clear_host_errors` can allow Ansible to retry after remediation; understand its impact before using it.

### Can `block/rescue` Catch `unreachable`?

Not in the same way as ordinary task failures: `rescue` triggers when a task inside `block` returns `failed`, not for unreachable hosts or invalid task definitions. Unreachable hosts must be investigated at the inventory, network, connection plugin, and credential layers.

## 8. Reading `PLAY RECAP` to Review the Whole Run

At the end of a playbook, the default callback prints a per-host summary table. Example:

```text
PLAY RECAP ************************************************************
web01 : ok=8 changed=1 unreachable=0 failed=0 skipped=2 rescued=0 ignored=0
web02 : ok=7 changed=0 unreachable=0 failed=0 skipped=3 rescued=0 ignored=0
db01  : ok=2 changed=0 unreachable=1 failed=0 skipped=0 rescued=0 ignored=0
web03 : ok=4 changed=1 unreachable=0 failed=1 skipped=1 rescued=0 ignored=0
```

These are **hypothetical numbers for learning how to read recaps**, not output from the sample playbook below.

| Recap Field | Practical Meaning |
| --- | --- |
| `ok=N` | Number of successful task executions counted for the host; **includes tasks that reported `changed`** |
| `changed=N` | Number of task executions where the module/Ansible reported a change |
| `unreachable=N` | Number of connection failures recorded where the host was unreachable |
| `failed=N` | Number of task errors remaining recorded as final failures |
| `skipped=N` | Number of task executions skipped by Ansible |
| `rescued=N` | Number of task failures successfully handled by a `rescue` branch |
| `ignored=N` | Number of task failures ignored via `ignore_errors` or equivalent handling |

### Reading Each Host in the Example

- **`web01`:** 8 successful tasks, of which 1 reported a change; 2 tasks skipped; no unhandled failures reported. Verify the change matches expectations.
- **`web02`:** 7 successful tasks and none reported changes. Either the host was already in the desired state or only read tasks ran; cross-check against playbook intent.
- **`db01`:** connection error `unreachable=1`. Successful tasks prior to the error do not mean all work finished; resolve connectivity before considering deployment complete.
- **`web03`:** task error `failed=1`. Even though other tasks succeeded or reported changes, this machine requires separate investigation.

### Common Pitfalls When Reading Recap

**Pitfall 1: Adding `ok` and `changed` to compute total successful tasks.**  
Incorrect in standard cases because `changed` is already counted inside `ok`. For example, `ok=8 changed=1` means 8 successful task runs, 1 of which reported a change.

**Pitfall 2: Looking only at the summary line for a host.**  
Locate the specific task logs showing what failed or changed, especially when a playbook contains multiple plays.

**Pitfall 3: Assuming `skipped=0` is always better than `skipped=4`.**  
False. Skipping a branch intended only for another OS can be right by design. Conversely, skipping an important task due to a wrong variable can leave configuration incomplete.

**Pitfall 4: Assuming `failed=0` means zero errors occurred during the run.**  
With `ignore_errors` or `rescue`, errors occurred in logs yet are tallied under `ignored` or `rescued` instead of final `failed`. Check the secondary columns too.

**Pitfall 5: Assuming `changed=0` guarantees zero side effects.**  
If a module or `changed_when` condition reports inaccurately, system changes can still occur. Also, under `--check`, `changed` may represent only **predicted** module changes rather than applied ones.

## 9. Hands-On Lab: Observing Four Statuses on `localhost`

This lab runs on Linux/macOS with Python and a compatible `ansible-core`. No VMs or remote SSH setup are required.

### 9.1. Create the Test Playbook

Save the following as `status-demo.yml`:

```yaml
---
- name: Illustrate Ansible task statuses
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Step 1 - Display info
      ansible.builtin.debug:
        msg: "Starting checks"

    - name: Step 2 - Ensure demonstration directory exists
      ansible.builtin.file:
        path: /tmp/ansible-playbook-status-demo
        state: directory
        mode: "0755"

    - name: Step 3 - Re-verify the same state
      ansible.builtin.file:
        path: /tmp/ansible-playbook-status-demo
        state: directory
        mode: "0755"

    - name: Step 4 - Illustrate a skipped task
      ansible.builtin.debug:
        msg: "This line will not appear"
      when: false

    - name: Step 5 - Fail only when requested
      ansible.builtin.fail:
        msg: "This is a simulated error"
      when: demo_fail | default(false) | bool
```

Here:

- Step 1 typically returns `ok`.
- Step 2 typically returns `changed` on the first run **if the directory does not yet exist**.
- Step 3 typically returns `ok` because the directory was just created in the desired state.
- Step 4 returns `skipped` due to `when: false`.
- Step 5 defaults to `skipped`. Passing `demo_fail=true` uses `ansible.builtin.fail` to trigger a controlled `failed` status.

The only intentional system effect in the baseline run is creating or adjusting permissions on `/tmp/ansible-playbook-status-demo`. Use a test environment and ensure that path holds no data you need to keep.

### 9.2. Check Before Running

```bash
ansible-playbook -i 'localhost,' status-demo.yml --syntax-check
ansible-playbook -i 'localhost,' status-demo.yml --list-hosts
```

The comma in `-i 'localhost,'` specifies an inline inventory containing only `localhost`. In the playbook, `connection: local` selects local execution, so SSH is not needed.

### 9.3. Run the First Time and Inspect Recap

```bash
ansible-playbook -i 'localhost,' status-demo.yml
```

If the directory did not exist, typical output:

```text
TASK [Step 1 - Display info] *******************************************
ok: [localhost] => {
    "msg": "Starting checks"
}

TASK [Step 2 - Ensure demonstration directory exists] ******************
changed: [localhost]

TASK [Step 3 - Re-verify the same state] *******************************
ok: [localhost]

TASK [Step 4 - Illustrate a skipped task] ******************************
skipping: [localhost]

TASK [Step 5 - Fail only when requested] *******************************
skipping: [localhost]

PLAY RECAP ************************************************************
localhost : ok=3 changed=1 unreachable=0 failed=0 skipped=2 rescued=0 ignored=0
```

Explanation: the three successful tasks are steps 1, 2, and 3; step 2 reported a change. The two skipped tasks are steps 4 and 5. If the directory already existed with matching permissions, `changed` in step 2 may also be 0.

### 9.4. Re-Run to Observe Convergence

```bash
ansible-playbook -i 'localhost,' status-demo.yml
```

On the second run, assuming nothing modified the directory between runs:

```text
PLAY RECAP ************************************************************
localhost : ok=3 changed=0 unreachable=0 failed=0 skipped=2 rescued=0 ignored=0
```

`changed=0` indicates that the directory management tasks found the desired state already satisfied. This is a basic verification of repeatability for the `file` module.

### 9.5. Intentionally Trigger `failed` via a Variable

```bash
ansible-playbook -i 'localhost,' status-demo.yml \
  -e demo_fail=true
```

Step 5 now executes and reports the simulated failure. Typical recap if the directory remains in the desired state:

```text
TASK [Step 5 - Fail only when requested] *******************************
fatal: [localhost]: FAILED! => {"changed": false, "msg": "This is a simulated error"}

PLAY RECAP ************************************************************
localhost : ok=3 changed=0 unreachable=0 failed=1 skipped=1 rescued=0 ignored=0
```

This run typically exits with a non-zero exit code because the play has an unhandled failure. This is a safe way to inspect `failed` and its impact on CI/CD pipelines without causing real configuration errors.

### 9.6. Observing `--check --diff`

```bash
ansible-playbook -i 'localhost,' status-demo.yml --check --diff
```

For modules supporting check mode, `changed` indicates **predicted changes**. If the directory does not exist yet, check mode may predict a change without actually creating the directory, causing differences for subsequent dependent tasks. With `ansible.builtin.fail`, passing `demo_fail=true` can still trigger failure in check mode. Change verification therefore requires combining output reading with understanding each module's check-mode support.

## 10. Intentional Error Handling

Sometimes a task fails to reach its normal outcome, yet the playbook has a recovery strategy. Ansible supports the following mechanisms, though operators must distinguish **handling errors** from **hiding errors**.

### 10.1. `ignore_errors` Applies Only to Task Failures

```yaml
- name: Try an optional step
  ansible.builtin.command: /usr/local/bin/optional-check
  ignore_errors: true
```

If the module fails normally, the task error is logged yet the play can continue; the recap may record `ignored=1` instead of a final `failed=1`. The binary path above is illustrative only. **Do not overuse `ignore_errors: true`**: critical configuration failures can be bypassed and leave systems in an inconsistent state.

### 10.2. `block/rescue` for Anticipated Error Handling

```yaml
- name: Try fallback strategy
  block:
    - name: Intentionally raise an error inside block
      ansible.builtin.fail:
        msg: "Simulate error to test rescue"

  rescue:
    - name: Log handling inside rescue
      ansible.builtin.debug:
        msg: "Switched to fallback handling branch"

  always:
    - name: Log example completion
      ansible.builtin.debug:
        msg: "Finished processing block"
```

When a task inside `block` fails, Ansible runs `rescue`. If the rescue branch succeeds, the initial failure is considered handled for continuing the play; statistics still record `rescued=1`. The `always` section runs after the block regardless of success or failure per block semantics.

Limitations: `rescue` does not handle `UNREACHABLE` hosts or malformed task definitions. Simply "having a rescue" does not guarantee the system fully recovered; rescue tasks must actively verify or restore desired state.

### 10.3. Handlers After Task Failure

If an earlier task reported `changed` and sent `notify`, but a later task fails, handlers normally **do not run on the failed host** by default. You can consider `force_handlers: true` or `--force-handlers` under controlled conditions, though an `unreachable` host still cannot execute handlers. When reviewing deployment logs, verify whether notified handlers actually ran and succeeded.

### 10.4. Relationship with `register`, `changed_when`, and `failed_when`

When inspecting command results, you can write:

```yaml
- name: Read info without changing configuration
  ansible.builtin.command: uptime
  register: uptime_result
  changed_when: false

- name: Print exit code and stdout
  ansible.builtin.debug:
    msg:
      - "rc={{ uptime_result.rc }}"
      - "stdout={{ uptime_result.stdout }}"
```

`register` stores the result; common attributes returned by command modules include `rc`, `stdout`, `stderr`, `changed`, and `failed`. Not all modules return the same keys. `changed_when` governs when a change is reported and `failed_when` governs when a task is considered failed; both must reflect **real criteria** rather than cosmetic reporting.

## 11. Workflow for Reading Results Across Multiple Machines

A practical workflow helps avoid missing failures:

1. **Confirm target hosts before running:** use `ansible-inventory --graph`, `ansible-inventory --host`, and `ansible-playbook --list-hosts` to verify inventory, connection variables, and scope.
2. **Inspect every `FAILED!` or `UNREACHABLE!` task in turn:** note the host, task name, error message, and failure class. Never rely on totals alone.
3. **Cross-check `changed` against expected changes:** high `changed` counts may make sense on initial setup; still verify configurations and application outcomes.
4. **Review `skipped` on critical tasks:** inspect `when` conditions or input data that caused tasks to skip.
5. **Read the entire `PLAY RECAP` per host:** prioritize resolving `unreachable>0` and `failed>0`; inspect `rescued`/`ignored` to see which errors were handled or bypassed.
6. **Re-run only after identifying root cause and blast radius:** use `--limit` to scope hosts, and `--check --diff` where supported to preview changes.

Example preflight before running a deployment playbook:

```bash
ansible-inventory -i inventory.yml --graph
ansible-playbook -i inventory.yml site.yml --list-hosts
ansible-playbook -i inventory.yml site.yml --syntax-check
ansible-playbook -i inventory.yml site.yml --check --diff
```

These commands aid inspection and preflight checks, though `--syntax-check` does not verify connectivity and `--check` does not simulate every module perfectly. For real multi-host jobs, logs or orchestration tools such as Automation Controller should record the playbook/collection versions, inventory, timestamp, operator, and outcome.

When deeper failure detail is needed, use `-v` or `-vvv` carefully. Avoid logging or sharing passwords, tokens, and sensitive values; apply Vault, credential stores, and `no_log: true` appropriately. `no_log` reduces exposure in task logs, though it does not replace comprehensive secrets management.

## 12. Self-Check Questions

**1. A host shows `ok=10 changed=2`. Does that mean 12 tasks succeeded?**  
No. In standard statistics, the 2 changed tasks are included within the 10 successful tasks.

**2. A playbook reports `changed=0` across all hosts—does that guarantee the system is in the right state?**  
Not necessarily. Verify whether tasks cover all requirements, whether any were skipped, and whether modules accurately detect changes.

**3. When encountering `UNREACHABLE!`, what should you check before modifying playbook logic?**  
Check inventory, `ansible_host`, `ansible_user`, `ansible_port`, network connectivity, SSH/WinRM, credentials, and the connection plugin.

**4. Why is `ignore_errors: true` the wrong way to handle a powered-off host?**  
Because that is an `unreachable` error at the connection layer; `ignore_errors` only handles task errors returning `failed`.

**5. A `command: uptime` task reports `changed`. Does that prove the machine's configuration changed?**  
No. The `command` module reports `changed` by default simply because it ran a command. Use `changed_when: false` for read-only tasks after confirming side effects.

**6. A task prints `skipping: [web02]`—has the playbook failed?**  
No. Check the `when` condition and related data to confirm whether skipping was intentional.

**7. A host reports `failed=0 rescued=1`—does that mean no error occurred?**  
No. A task error occurred and was handled by a `rescue` branch; inspect logs to understand the cause and recovery effectiveness.

**8. After creating a directory with `file`, you re-run and see `ok`. What is the most reasonable conclusion?**  
At the time of the re-run, the module found the directory and requested attributes already matched the desired state. This indicates idempotent behavior for that task.

## Official Documentation for Further Reading

- [Creating a playbook — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/getting_started/get_started_playbook.html): task result structure, `PLAY RECAP` examples, and execution commands.
- [Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): `ignore_errors`, `ignore_unreachable`, `changed_when`, `failed_when`, and handlers.
- [Blocks — Handling errors with blocks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html): `block`, `rescue`, `always`, and error-handling limits.
- [Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html): relationship between `changed`, `notify`, and handlers.
- [Using check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): interpreting predicted changes before applying them.
- [Ansible playbooks — Desired state and idempotency](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html): desired state and the significance of re-runs.
