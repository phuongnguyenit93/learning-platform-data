# Defining Changes with changed_when Without Masking Real State

## Learning Objectives

After this lesson, you will be able to:

- Explain Ansible's `changed` status and distinguish actual changes from how a task reports changes.
- Use `changed_when` to classify module results, especially for `command` and `shell`.
- Choose between `changed_when: false`, `changed_when: true`, and expressions based on `rc`, `stdout`, or `register` data.
- Understand the impact of `changed` on the recap, handler `notify`, and idempotence evaluation.
- Distinguish `changed_when` from `failed_when`, `creates`, `removes`, and check mode.
- Design stable output contracts, test multiple states, and maintain honest deployment evidence.

## 1. Meaning of the changed status

When a task runs, Ansible typically classifies the result as `ok`, `changed`, `failed`, `skipped`, or `unreachable`. These statuses are summarized in the recap per host and help operators see which tasks made modifications, which needed no changes, and where errors occurred.

State-management modules such as `ansible.builtin.file`, `copy`, `template`, `apt`, or `service` generally compare current state with desired state on their own. For example, the `file` module creating a missing directory normally reports `changed`; when the directory already exists with the right attributes, the next run normally reports `ok`.

With `ansible.builtin.command`, Ansible merely invokes a program and receives the result. It does not automatically understand all side effects of the program. A command might modify files or update a database without the module knowing whether state actually changed, unless a condition or guard supplies additional information.

**`changed_when` defines when Ansible classifies a task as changed.** It affects task reporting and notified handlers; it does not make a program change less, undo side effects, or verify on its own that the system reached the desired state.

| Layer | Question | Example |
| --- | --- | --- |
| Actual behavior | What did the program do on the host? | Created files, migrated database, updated configuration |
| Ansible reporting | Is the task counted as changed or ok? | Based on module result or `changed_when` condition |

A task can genuinely modify a system while reporting `ok` if forced with `changed_when: false`. Conversely, a read-only command can repeatedly report `changed` if forced with `changed_when: true`. Both distort operational evidence.

## 2. Syntax and evaluation of changed_when

Declare `changed_when` directly on the task:

```yaml
- name: Sync application configuration
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - sync-config
  register: sync_result
  changed_when: sync_result.rc == 0 and 'updated' in sync_result.stdout
```

The example expression requires both conditions: the program succeeded and stdout contains the string `updated`. Use this logic only if the program guarantees meaningful, stable output.

### 2.1. Single condition

```yaml
changed_when: result.rc == 0
```

The task is marked changed when the exit code is 0. This is only reasonable if the program's contract specifies that **every `rc=0` means a change was applied**. For a validation command that also returns 0 on success without modifying data, this condition would misclassify the task.

### 2.2. Multiple conditions

```yaml
changed_when:
  - result.rc == 0
  - "'updated' in result.stdout"
```

A list of expressions in `changed_when` is combined with **AND**. If you want OR, write it explicitly in a single expression:

```yaml
changed_when: result.rc == 0 and ('created' in result.stdout or 'updated' in result.stdout)
```

Do not assume OR just because conditions are placed on separate lines.

### 2.3. String or regex matching

You can use the `in` operator:

```yaml
changed_when: "'configuration updated' in result.stdout"
```

Or a regex test:

```yaml
changed_when: result.stdout is search('updated [0-9]+ records')
```

Use string/regex checks only when output reflects genuine changes. A log line containing `updated` might appear even when the program only checked or re-reported old status. If output varies across versions, locales, or flags, the expression may evaluate inaccurately.

## 3. When to use changed_when: false?

Tasks that only read state should usually declare `changed_when: false`:

```yaml
- name: Read kernel version
  ansible.builtin.command:
    argv:
      - /usr/bin/uname
      - -r
  register: kernel_result
  changed_when: false

- name: Display managed node kernel
  ansible.builtin.debug:
    msg: "{{ inventory_hostname }} is running {{ kernel_result.stdout }}"
```

`uname -r` only reads information and does not alter the system. `changed_when: false` ensures the recap reflects the read-only nature of the task.

Other suitable scenarios:

- Reading program or kernel versions.
- Read-only configuration syntax validation.
- Checking service status via a query command.
- Reading diagnostic info such as routes or disk usage.
- Calling a health endpoint with a read-only, side-effect-free contract.

### 3.1. Do not use false to hide side-effecting operations

Inappropriate example:

```yaml
- name: Run database migration
  ansible.builtin.command:
    argv:
      - /usr/local/bin/db-admin
      - migrate
  changed_when: false
```

If the command adds tables, updates schemas, or mutates data, the task can still report `ok` even though the system changed. This misleads the recap and audit records.

Do not set `false` simply to make the recap cleaner, suppress handlers, mask repeated executions, or make pipelines easier to pass review. If a program has side effects, determine how changes are detected; if changes cannot be reliably identified, improve the tool or use a dedicated module.

## 4. When to use changed_when: true?

`changed_when: true` marks a task as changed every time it executes successfully along the task flow, regardless of output:

```yaml
- name: Publish a new deployment event
  ansible.builtin.command:
    argv:
      - /usr/local/bin/auditctl
      - publish-deployment-event
  changed_when: true
```

This example makes sense only if each invocation genuinely creates a new event and that action is considered a change by design. Do not use `true` for read commands, validation, or tasks that should report `ok` when state is already compliant.

For commands with side effects that do not report status, `true` may be more honest than `false`, though it still does not solve repeatability. Consider marker files, status APIs, or dedicated modules.

| Task type | Usually appropriate policy |
| --- | --- |
| Reading info without modifying state | `false` |
| Read-only configuration validation | `false` |
| CLI confirming created/updated via stable contract | Condition based on output and rc |
| Each run creates a new event by design | `true` or equivalent expression |
| Unclear whether the program makes changes | Define the contract; do not guess |

## 5. Designing a stable output contract

If the engineering team owns the CLI, design output for automation rather than forcing Ansible to guess from free-form logs.

Example contract:

- Exit code `0`: command succeeded.
- Exit code non-`0`: command did not complete.
- stdout includes `changed=true` when an update occurred.
- stdout includes `changed=false` when state already matched.
- stderr is used only for diagnostics and contains no secrets.

Corresponding task:

```yaml
- name: Reconcile configuration
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - reconcile
      - --format
      - key-value
  register: reconcile_result
  changed_when: reconcile_result.rc == 0 and 'changed=true' in reconcile_result.stdout
```

If the CLI supports JSON, the contract could be:

```json
{
  "ok": true,
  "changed": false,
  "revision": "a1b2c3"
}
```

A task can parse JSON when stdout contains only a valid JSON object:

```yaml
- name: Reconcile with JSON output
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - reconcile
      - --json
  register: reconcile_result
  changed_when: (reconcile_result.stdout | from_json).changed | bool
```

The command task fails by default when the program returns a non-zero exit code, so it will usually stop before evaluating output as JSON. Still, validate schema in case keys are missing or JSON is malformed; never assume all stdout is parseable. Never print secrets to stdout/stderr.

**Do not treat an incidental log string as an API.** Output used by automation must remain stable across versions, locales, and environments.

## 6. register, rc, and task status

`register` stores the result object. For `command`, common fields include:

| Field | Meaning |
| --- | --- |
| `rc` | Program exit code; common convention is `0` for success |
| `stdout` | Standard output data |
| `stderr` | Standard error data |
| `cmd` | Command/arguments recorded by Ansible |
| `start`/`end`/`delta` | Timing information when provided |
| `changed` | Changed status classified by Ansible |
| `failed`/`skipped` | Failed/skipped status |

Validation example:

```yaml
- name: Check application configuration
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - validate
      - --config
      - /etc/myapp/config.yml
  register: validation_result
  changed_when: false
```

`changed_when: false` only states that the validation command produces no changes. If the program returns a non-zero exit code, the command will still be marked failed by default rules. This is crucial: **`changed_when` does not replace `failed_when`**.

### 6.1. Deliberately handling special exit codes

Some programs use non-zero exit codes for "not found", not necessarily a system error. For example, `pgrep` on Linux normally returns `0` if a process is found, `1` if not found, and other codes for errors:

```yaml
- name: Check myapp process
  ansible.builtin.command:
    argv:
      - /usr/bin/pgrep
      - -x
      - myapp
  register: process_probe
  changed_when: false
  failed_when: process_probe.rc not in [0, 1]

- name: Require process to exist
  ansible.builtin.assert:
    that:
      - process_probe.rc == 0
    fail_msg: "myapp process not found"
```

The first task permits both process-present and process-absent states so the next task can interpret the result. The assert task decides whether a missing process is acceptable. If `rc=2` or another code occurs, the first task fails immediately.

Do not use `failed_when: false` broadly without a branch that handles the result. When disabling failure conditions, include clear assertions/failures or business logic to avoid proceeding on hosts in an indeterminate state.

## 7. changed_when affects handlers

Handlers typically run at the end of a play when notified by a task marked changed:

```yaml
tasks:
  - name: Render Nginx configuration
    ansible.builtin.template:
      src: nginx.conf.j2
      dest: /etc/nginx/nginx.conf
      owner: root
      group: root
      mode: "0644"
    notify: Reload nginx

handlers:
  - name: Reload nginx
    ansible.builtin.service:
      name: nginx
      state: reloaded
```

When the template changes content/metadata, the module normally reports changed and notifies the handler. When the file is already accurate, the task reports ok and the handler does not need to run.

If you force `changed_when: false` on a template task, the handler may fail to run even though the file was just updated. If you force `true` every time, the handler may run unnecessarily on every deployment.

For a command calling an internal tool to update configuration:

```yaml
- name: Set log level via CLI
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - set-log-level
      - warning
  register: config_update
  changed_when: config_update.rc == 0 and 'updated' in config_update.stdout
  notify: Reload myapp

handlers:
  - name: Reload myapp
    ansible.builtin.service:
      name: myapp
      state: reloaded
```

Apply this only if the CLI has a stable output contract and `updated` genuinely indicates the configuration changed. Without a reliable signal, improve the CLI interface or use a different module; do not trigger notifications based on incidental logs.

## 8. changed_when does not create idempotence

Idempotence means repeating the same playbook under the same conditions stops making unnecessary changes once the desired state is reached.

`changed_when` only classifies the result; it does not control side effects:

- A command appending a line to a file every time: setting `false` does not stop the file from growing.
- A command running a migration every time: setting `false` does not make the migration run only once.
- A read-only command: setting `true` creates no real change, only a misleading recap.
- A command with `creates`: can skip when a marker exists, but a marker does not verify artifact content or version.

Distinguishing the mechanisms:

| Mechanism | Role |
| --- | --- |
| `file`/`copy`/`template`/`apt`/`service` | Compares and brings the system to the desired state |
| `creates`/`removes` | Guards a command by path existence |
| `changed_when` | Classifies a task as changed or ok |
| `assert`/validator/health check | Verifies required preconditions and postconditions |
| Handler | Reacts when a task reports changed |

An all-`ok` recap achieved by forcing every task to `false` does not prove system stability. It hides modifications and deprives operations teams of auditable evidence.

## 9. Check mode and changed_when

`ansible-playbook --check` asks Ansible to simulate execution. Behavior varies by module:

- Modules supporting check mode can predict changes.
- Commands without `creates`/`removes` are usually skipped because Ansible cannot know side effects without running the command.
- With guards, Ansible can check the path to predict whether the task would run or skip; the program itself still does not execute.
- `changed_when` neither causes commands to run in check mode nor generates simulated output for subsequent tasks.

Example:

```yaml
- name: Build artifact if it does not exist yet
  ansible.builtin.command:
    argv:
      - /usr/local/bin/build-artifact
      - --output
      - /opt/myapp/artifact.tar
    creates: /opt/myapp/artifact.tar
```

In check mode, Ansible can check whether the artifact file exists, but if it does not exist, the actual build program does not run and the artifact is not created. Subsequent tasks depending on the new output will not have the same data as in a real run.

Do not treat check mode as sole proof of changed semantics. Test in staging, read actual output, and verify artifacts.

## 10. Practice: CLI returning JSON with clear changed signals

Suppose an organization has an internal CLI `myappctl` with the contract:

- `myappctl reconcile --json` returns a JSON object.
- `changed: true` when configuration was updated.
- `changed: false` when configuration already matched.
- Exit code `0` means success; any other code is an error.
- stdout contains no secrets or extraneous logs.

Illustrative playbook:

```yaml
---
- name: Reconcile configuration demo
  hosts: app
  gather_facts: false
  become: true

  tasks:
    - name: Run reconcile
      ansible.builtin.command:
        argv:
          - /usr/local/bin/myappctl
          - reconcile
          - --json
      register: reconcile_result
      changed_when: (reconcile_result.stdout | from_json).changed | bool

    - name: Confirm command completed
      ansible.builtin.assert:
        that:
          - reconcile_result.rc == 0

    - name: Record revision
      ansible.builtin.debug:
        msg: "Revision {{ (reconcile_result.stdout | from_json).revision }}"
      changed_when: false
```

This is a **hypothetical CLI**, not an existing program. To use it in practice, implement the contract properly, validate the JSON schema, and ensure stdout contains only JSON. If the JSON is malformed or missing keys, parsing fails; that error must be detected and handled explicitly, never turned into `ok`.

Expected results per contract:

| Application state | JSON/exit code | Task status |
| --- | --- | --- |
| Config drifted and was updated | rc 0, `changed: true` | changed |
| Config already accurate | rc 0, `changed: false` | ok |
| CLI failed | rc non-zero | failed by default |
| Invalid JSON or missing key | Cannot parse/evaluate | task fails, needs diagnosis |

This table describes expected behavior, not actual output from real infrastructure. If the tool returns `changed: true` without making any effect, fix the CLI contract or add verification.

## 11. Designing changed_when tests

A changed expression should be tested against at least these cases:

1. **Change occurs:** the program genuinely updates state and the task reports changed.
2. **No change:** state is already compliant, task reports ok.
3. **Program error:** non-zero exit code leads to failed or the defined error-handling branch.
4. **Invalid output:** parser/regex fails to match; do not silently default to ok when state is indeterminate.
5. **Re-run:** once state is achieved, the second run produces no unnecessary changed results.
6. **Multiple hosts:** each host has independent data; one host's result does not bleed into another.
7. **Handlers:** handlers run when the task genuinely changes state and do not run when the task is ok.

Use a recoverable staging environment or a mock CLI with controlled output. Avoid testing by directly mutating production. For tasks writing files, also verify content, metadata, and application behavior afterward.

## 12. Common pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| File changed but task reports ok | Improperly forced `changed_when: false` | Remove `false` or define accurate change signal |
| Read-only task always reports changed | Read-only semantics not declared on command | Use `changed_when: false` |
| Handler does not run even though file was written | Task forced to `false` | Let template/copy report naturally or define accurate condition |
| Handler runs every time | Unconditional `changed_when: true` | Base on actual change signal |
| CLI updated but task reports ok | Condition checks wrong field or output changed | Verify contract/rc/output |
| Task reports changed even when CLI made no update | Condition only checks `rc == 0` | Check the changed indicator field |
| Command error masked | Overly broad `failed_when: false` or `ignore_errors` | Accept exact error codes and add assert/fail |
| JSON cannot be parsed | stdout has extra logs or schema changed | Send logs to stderr, validate schema |
| Always reports changed | Repeated side effects or unstable data | Check timestamps, revisions, and idempotence |
| Check mode differs from real run | Command skipped or only predicted via marker | Understand limitations and test in staging |
| Recap does not reflect changes | Forced changed/ok to hit desired colors or counts | Remove masking conditions and keep honest evidence |

## 13. Self-check exercises

**Exercise 1 — Read-only command.** A task runs `uname -r` to obtain the kernel release. Why is `changed_when: false` appropriate? Do you also need `failed_when: false`?

**Exercise 2 — Mutating command.** A CLI returns `rc=0` and stdout is either `No changes required` or `Configuration updated`. Write a condition to report changed only in the second case. State the limitations of string matching.

**Exercise 3 — Distinguishing changed and failed.** A command returns `rc=2`, and the task has `changed_when: false`. Does the task necessarily succeed? Explain.

**Exercise 4 — Handlers.** A `template` task updates Nginx and notifies a reload handler. What happens if the task is forced to `changed_when: false`?

**Exercise 5 — JSON contract.** A CLI returns an object with keys `ok` and `changed`. Write a reasonable changed condition and explain how to handle malformed JSON or missing keys.

**Exercise 6 — Special exit codes.** A command returns `rc=1` when a service is inactive, and `rc=2` on an execution error. Show how to allow reading both states while blocking rollout on `rc=2`.

**Exercise 7 — Check mode.** Why doesn't `changed_when` make a command execute in check mode? What is the role of `creates`/`removes`?

**Exercise 8 — Idempotence.** A command appends a line to a file on every run, yet sets `changed_when: false`. Is the system idempotent? Distinguish actual effects from reporting.

**Reference answers:** (1) Read-only commands should use `false`; command errors still fail by default. (2) Check successful `rc` and the string `"Configuration updated"`; output must be stable. (3) `changed_when` only determines changed status; non-zero `rc` can still fail the command. (4) The handler may not be notified even when the file changed. (5) Parse JSON, validate `rc`/schema/keys; parse failures must be handled explicitly. (6) Allow `rc` 0/1 to read status, assert or fail on `rc=2`. (7) Check mode simulates; guards only provide path existence checks. (8) Not idempotent because the file keeps getting appended to, despite falsely reporting ok.

## Summary

`changed_when` defines **how Ansible reports whether a task made changes**, which is especially useful for `command`/`shell` where the module cannot automatically know side effects. Use `false` for read-only operations, conditions based on reliable output or state for mutating commands, and `true` only when every run genuinely creates a change event by design. Never use `changed_when` to mask errors or conceal modifications; distinguish it from `failed_when`, check mode, and state-assurance mechanisms such as dedicated modules or `creates`/`removes`. By combining stable output contracts, multi-run testing, handlers, and postcondition verification, DevOps teams maintain honest change reporting and operate Ansible playbooks consistently across multiple machines.
