# Defining Failure Conditions with failed_when

Ansible determines whether a task succeeds or fails based on the module result and the task's evaluation rules. With state-management modules like `copy`, `file`, and `service`, the outcome is usually clear. However, when invoking programs with `ansible.builtin.command` or `ansible.builtin.shell`, exit codes, stdout, and stderr may carry domain-specific meaning. A program returning a non-zero exit code sometimes indicates data is not ready yet or an acceptable condition; conversely, a program returning exit code 0 might still print a message that your system treats as an error.

The **`failed_when`** keyword lets you define the condition under which Ansible marks a task as failed after the module returns a result. You can base it on `rc`, `stdout`, `stderr`, a `register` variable, or attributes provided by the module.

This lesson belongs to the **Error Handling** chapter of the Ansible infrastructure configuration automation module. The goal is to write accurate failure conditions, distinguish technical errors from acceptable business states, avoid accidentally hiding errors, and coordinate properly with `changed_when`, `block/rescue`, `ignore_errors`, `until`, and change verification workflows.

## 1. What problem does failed_when solve?

By default, many command-execution modules like `ansible.builtin.command` and `ansible.builtin.shell` treat a non-zero exit code as an error. For example:

```yaml
- name: Check whether a file exists
  ansible.builtin.command:
    argv:
      - /usr/bin/test
      - -f
      - /tmp/app.ready
```

If the file does not exist, `test` returns exit code 1. Under the command module's default rules, the task is marked failed. Yet in a checking workflow, "file not present yet" might be an expected state that the playbook needs to record and handle next.

`failed_when` lets you specify which exit codes are actually failures:

```yaml
- name: Check whether file exists
  ansible.builtin.command:
    argv:
      - /usr/bin/test
      - -f
      - /tmp/app.ready
  register: ready_check
  changed_when: false
  failed_when: ready_check.rc not in [0, 1]
```

The task accepts both `rc=0` (file exists) and `rc=1` (file does not exist). Any other exit code remains an error. The task is always evaluated as not changed because this is a read-only check.

**Key takeaway:** `failed_when` does not alter the program's underlying outcome, turn an OS error into a technical success, or modify resource state. It defines how Ansible classifies the task result according to rules you supply. Therefore, the condition must accurately reflect the program's contract and business requirements.

## 2. Basic syntax of failed_when

### 2.1. Comparing the return code rc

For example, accepting only exit code 0:

```yaml
- name: Run check command
  ansible.builtin.command:
    argv:
      - /usr/local/bin/check-config
  register: config_check
  failed_when: config_check.rc != 0
```

For normal `command` usage, this rule is close to default behavior. Still, writing the condition explicitly is useful when adjusting classification or making accepted exit codes obvious to reviewers.

If a program defines:

- `0`: check passed.
- `2`: unapplied configuration found, safe to proceed.
- Any other value: execution or data error.

You can write:

```yaml
- name: Check application status
  ansible.builtin.command:
    argv:
      - /usr/local/bin/appctl
      - check
  register: app_check
  failed_when: app_check.rc not in [0, 2]
  changed_when: false
```

Only use an exit code list like this when `appctl` documentation explicitly defines those meanings. Do not assume all non-zero codes are acceptable.

### 2.2. Based on stdout or stderr

Some tools return exit code 0 while writing business error messages to stdout/stderr. You can add criteria:

```yaml
- name: Check validation result
  ansible.builtin.command:
    argv:
      - /usr/local/bin/validate-deployment
      - --report
  register: validation
  failed_when: "'VALIDATION_ERROR' in validation.stdout"
  changed_when: false
```

Or inspect stderr:

```yaml
- name: Check critical warnings
  ansible.builtin.command:
    argv:
      - /usr/local/bin/app-health
  register: health_result
  failed_when: "'CRITICAL' in health_result.stderr"
  changed_when: false
```

The strings `VALIDATION_ERROR` and `CRITICAL` are examples. Apply them only if the program has a stable output contract. Some tools write ordinary warnings to stderr; do not assume all stderr output indicates an error.

### 2.3. Using multiple conditions

You can write an inline expression:

```yaml
failed_when: result.rc != 0 or 'FATAL' in result.stderr
```

This condition marks failure when **either** situation occurs: non-zero exit code or stderr containing `FATAL`.

When an expression gets long, use a YAML folded scalar for readability:

```yaml
- name: Check deployment
  ansible.builtin.command:
    argv:
      - /usr/local/bin/deploy-check
  register: deploy_check
  failed_when: >-
    deploy_check.rc not in [0, 2]
    or 'FATAL' in deploy_check.stderr
  changed_when: false
```

This syntax is still **a single Boolean expression**. Ansible evaluates the entire expression to decide whether the task failed.

## 3. A list in failed_when uses AND, not OR

This is very easy to miswrite when translating logic from programming languages into YAML.

When `failed_when` is specified as a **list of conditions**, Ansible joins the conditions with **AND** logic: every condition in the list must be true for the task to be marked failed.

Example:

```yaml
- name: Check two error indicators
  ansible.builtin.command:
    argv:
      - /usr/local/bin/app-check
  register: app_check
  failed_when:
    - app_check.rc != 0
    - "'FATAL' in app_check.stderr"
```

Actual logic:

```text
failed = (rc != 0) AND ('FATAL' is in stderr)
```

This means if the exit code is non-zero but `FATAL` is absent, the task is **not** marked failed by this expression. If your intent is that either indicator suffices to fail, write OR inside **a single expression**:

```yaml
- name: Fail if either indicator is present
  ansible.builtin.command:
    argv:
      - /usr/local/bin/app-check
  register: app_check
  failed_when: >-
    app_check.rc != 0
    or 'FATAL' in app_check.stderr
```

| Syntax | Logic | When does it fail? |
| --- | --- | --- |
| `failed_when: cond_a or cond_b` | OR | Either condition is true |
| `failed_when: [cond_a, cond_b]` | AND | Both conditions are true |
| `failed_when: cond_a and cond_b` | AND | Both conditions are true |

If there are more than two conditions, follow the business logic and add parentheses to clarify precedence:

```yaml
failed_when: >-
  (check.rc not in [0, 2])
  or ('FATAL' in check.stderr)
  or ('CONFIG_INVALID' in check.stdout)
```

Do not use a YAML list merely because an expression is long and assume it means OR. Double-check **AND/OR** before putting the condition into a playbook.

## 4. Using register to read module results

`register` stores the task result in a variable. `failed_when` can reference that variable to decide the task status.

Example:

```yaml
- name: Check internal endpoint
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    return_content: true
  register: health_response
  failed_when: health_response.status != 200
  changed_when: false
```

With `ansible.builtin.uri`, results typically contain fields such as `status`, `content`, `json`, and `url` depending on the response and parameters. The failure condition must reference fields the module actually returns.

### 4.1. Common result fields

| Field | Common meaning | Example modules |
| --- | --- | --- |
| `rc` | Program exit code | `command`, `shell` |
| `stdout` | Standard output content | `command`, `shell` |
| `stderr` | Standard error content | `command`, `shell` |
| `stdout_lines` | stdout split into a list of lines | `command`, `shell` |
| `failed` | Error status flag in task/module result when present | Many modules |
| `changed` | Flag indicating whether task/module reported a change | Many modules |
| `status` | HTTP status code | `uri` |
| `json` | Parsed JSON content when conditions are met | `uri` |
| `stat.exists` | Whether the file exists | `stat` |

Do not assume every module provides `rc`, `stdout`, or `status`. For example, `ansible.builtin.stat` returns data inside the `stat` dictionary; accessing `result.rc` on `stat` output is wrong.

You can inspect results in a lab using:

```yaml
- name: Print check result
  ansible.builtin.debug:
    var: health_response
```

Do not use `debug` to print full results if they might contain tokens, cookies, secret config contents, or personal data. When handling sensitive data, restrict fields and use `no_log: true` on the appropriate task.

### 4.2. Conditions must account for potentially missing fields

A field may be absent if the module fails early, the task is skipped, or the module returns an unexpected structure. Use `default` when a fallback value is well-defined:

```yaml
failed_when: result.rc | default(1) not in [0, 2]
```

In this example, if `rc` is missing, it defaults to 1 and the task is considered failed. Choose a fallback matching requirements. Never default every missing field to success.

For a task with `when` that gets skipped, the registered variable may still exist with a skipped state; do not access fields that only exist when the module actually runs without checking that state first.

## 5. Combining failed_when and changed_when

These two keywords answer two distinct questions:

- **`failed_when`**: Is the result an error?
- **`changed_when`**: Did the task make a state change that Ansible should record?

A task can succeed and be changed; it can also succeed and be unchanged. A task determined to be failed should not be treated as a successful operation merely because `changed_when` has a matching expression.

Example of a read-only tool with a special exit code that still does not alter the system:

```yaml
- name: Check migration status
  ansible.builtin.command:
    argv:
      - /usr/local/bin/migration-status
      - --check
  register: migration_status
  failed_when: migration_status.rc not in [0, 3]
  changed_when: false
```

Here, suppose `rc=3` means "pending migrations exist" and is an acceptable status. The task succeeds under the defined rule while always reporting unchanged.

Example of a task that performs an update and only reports changed when the tool confirms it:

```yaml
- name: Update application index
  ansible.builtin.command:
    argv:
      - /usr/local/bin/rebuild-index
      - --report
  register: rebuild_result
  failed_when: rebuild_result.rc != 0
  changed_when: "'INDEX_UPDATED' in rebuild_result.stdout"
  notify: Restart search service
```

The string `INDEX_UPDATED` must be a reliable signal defined by the program. If the tool succeeds without updating the index, the task is unchanged and the handler is not notified. If the tool returns a non-zero exit code, the task fails per the condition.

**Note:** Do not set `changed_when: false` on a task that actually needs to trigger a handler when changes occur; doing so prevents notifications from firing. Conversely, do not unconditionally set `changed_when: true` just to force handlers to run.

## 6. failed_when and other error-handling mechanisms

Ansible offers several mechanisms that look similar but serve different purposes. Picking the right one keeps error handling transparent.

| Mechanism | Effect | What happens to the task? |
| --- | --- | --- |
| `failed_when` | Defines criteria for marking a task failed | Can accept specific non-zero results or detect errors from output content |
| `ignore_errors: true` | Ignores certain task errors to continue | Task is still recorded as failed, but play continues under ignore rules |
| `block/rescue/always` | Builds handling flow when a block encounters errors | Runs `rescue` on qualifying failures; `always` for cleanup |
| `until/retries/delay` | Retries task until condition passes or attempts run out | Repeats execution and evaluates the `until` condition |
| `any_errors_fatal` | Stops subsequent hosts/plays on error within defined scope | Orchestrates broader stop rather than only failing the affected host |
| `failed: false` in task result | Status returned by module or adjusted by task logic | Does not replace intentional error-condition design |

### 6.1. failed_when is not the same as ignore_errors

Example accepting exit code 1:

```yaml
- name: Accept state where file does not exist yet
  ansible.builtin.command:
    argv: [/usr/bin/test, -f, /tmp/app.ready]
  register: file_state
  failed_when: file_state.rc not in [0, 1]
  changed_when: false
```

The task will not be marked failed for `rc=1`, because that is defined as a normal check outcome.

By contrast:

```yaml
- name: Try check and ignore any error
  ansible.builtin.command:
    argv: [/usr/local/bin/app-check]
  ignore_errors: true
```

If the program fails, Ansible still records the task failure in the result while continuing to subsequent tasks under conditions where `ignore_errors` applies. It does not turn the error into a cleanly defined business state.

Use `failed_when` when you know **which codes/results are acceptable**. Use `ignore_errors` only when there is a reason to continue after an error and subsequent steps are designed to handle that state.

### 6.2. failed_when and block/rescue

`rescue` handles a block when a task inside it becomes failed:

```yaml
- name: Validate and update application
  block:
    - name: Run validation
      ansible.builtin.command:
        argv: [/usr/local/bin/app-validate]
      register: validation_result
      failed_when: validation_result.rc != 0

    - name: Apply configuration
      ansible.builtin.command:
        argv: [/usr/local/bin/app-apply]

  rescue:
    - name: Log and handle validation/deploy error
      ansible.builtin.debug:
        msg: "Operation block failed, inspect logs and state"

  always:
    - name: Report block completion
      ansible.builtin.debug:
        msg: "Finished check block"
```

If `failed_when` marks the validation task failed, Ansible branches to `rescue` per block rules. If you accidentally make the condition too broad and the task does not fail as expected, rescue will not run. Conversely, if the condition is too strict, rescue may trigger for an acceptable state.

When rescue completes successfully, Ansible can treat the block as recovered and continue; if you need to preserve the deployment failure signal so the pipeline stops, explicitly end with a `fail` task or intentional failure mechanism after recovery steps. Do not treat rescue completion as meaning original changes were automatically rolled back.

## 7. Using failed_when with retries and until

When waiting for a service to become ready, you often use `until`, `retries`, and `delay`. The `until` condition determines when to stop retrying; `failed_when` determines whether the task result is classified as an error.

Example using `uri` to wait for an endpoint:

```yaml
- name: Wait for health endpoint readiness
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    status_code: [200, 503]
  register: health_check
  until: health_check.status == 200
  retries: 10
  delay: 3
  failed_when: health_check.status not in [200, 503]
  changed_when: false
```

In this example:

- The module accepts HTTP statuses 200 and 503 via `status_code`, so 503 is not immediately marked a module failure before task conditions evaluate.
- `until` keeps retrying until status is 200 or attempts are exhausted.
- `failed_when` marks failure if the status falls outside the accepted set, such as 404 or 500.
- `changed_when: false` indicates this is a read-only check.

This is an example policy. Choose HTTP codes meaningful for your application. If 503 is a transient startup state to wait through, permit it during retries; if 503 must fail immediately, adjust the condition and module handling.

Do not use `failed_when: false` just so `until` keeps retrying. Explicitly define acceptable states, retryable states, and final failure states. Also verify that the task executes the intended number of attempts in your Ansible version.

## 8. Practical scenario: program returning exit codes with custom meaning

Suppose an internal command `deployment-check` has the contract:

| Exit code | Meaning |
| ---: | --- |
| 0 | Configuration matches |
| 2 | Drift detected, remediation step required |
| 10 or higher | Argument, permission, or environment error |

You want the check task to accept 0 and 2, and only run the remediation task when drift exists.

```yaml
- name: Check drift
  ansible.builtin.command:
    argv:
      - /usr/local/bin/deployment-check
  register: drift_check
  failed_when: drift_check.rc not in [0, 2]
  changed_when: false

- name: Apply remediation if drift exists
  ansible.builtin.command:
    argv:
      - /usr/local/bin/deployment-fix
  when: drift_check.rc == 2
  register: drift_fix
  changed_when: drift_fix.rc == 0
  failed_when: drift_fix.rc != 0
```

This illustrates an exit code contract for a custom tool; it will not run unless that tool exists. When applying this pattern, verify:

1. Does the program truly define `rc=2` as drift?
2. Is the check command read-only? If so, `changed_when: false` is appropriate.
3. Is the remediation command idempotent? If not, prefer a state-management module over command.
4. If the remediation command succeeds without making any change, does `changed_when` reflect the output accurately?
5. If the remediation task modifies state, are required handlers notified based on an accurate changed status?

In infrastructure playbooks, prefer idempotent modules like `template`, `copy`, `package`, `user`, and `service` whenever they meet the requirement. `failed_when` helps evaluate failure; it does not replace desired-state management mechanisms.

## 9. Common mistakes when writing failed_when

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Task does not fail even though rc is non-zero | Condition uses a list so clauses are joined with AND | Write a single expression with `or` if one indicator suffices to fail |
| Task fails even on an acceptable state | Condition omits permitted exit codes | Check the exit code contract and use `not in [..]` |
| `'dict object' has no attribute 'rc'` | Module does not return `rc` or register structure differs | Inspect module output and use proper fields like `stat.exists` or `uri.status` |
| Undefined variable error in `failed_when` | Task was skipped or field was not populated | Review `when`, register, and use an intentional fallback |
| Stderr containing WARNING fails the task | All stderr treated as error | Distinguish warnings from critical errors using specific strings/codes |
| Command returns `rc=0` but business check failed | Program reports error in stdout/JSON or app state | Inspect business fields/content and add conditions |
| Rescue does not run | Task not marked failed because `failed_when` was too broad or ignored | Check task state and actual condition |
| Handler is not notified | `changed_when: false` or task was not changed | Fix the changed condition; do not force changed arbitrarily |
| Retries stop at the wrong time | Confusing `failed_when` with `until` | Define retry states, success condition, and failure condition separately |
| Pipeline continues after rescue | Successful rescue marks block as recovered | If final failure must be reported, explicitly fail after controlled recovery |

### 9.1. Investigation workflow

```text
Identify module and output contract
            |
            v
Read result: rc / stdout / stderr / status / fields
            |
            v
Table acceptable states and error states
            |
            v
Translate requirements into clear AND/OR expressions
            |
            v
Test failed/success evaluation on sample data
            |
            v
Review changed_when, notify, rescue, and until
            |
            v
Test on localhost or a limited managed host
```

When an error arises, do not read only the final `fatal` line. Inspect the **module result** and compare it against your `failed_when` logic; the module may have returned the expected output while the classification condition was written incorrectly.

## 10. Lab: classifying exit codes without modifying the system

This lab uses `localhost` with `ansible.builtin.command` and `/usr/bin/test` on Linux. The command only checks a file and does not create or modify files.

### 10.1. Inventory

```ini
[lab]
localhost ansible_connection=local
```

### 10.2. Playbook failed-when.yml

```yaml
---
- name: Demonstrate failed_when with exit codes
  hosts: lab
  gather_facts: false

  tasks:
    - name: Check whether lab file exists
      ansible.builtin.command:
        argv:
          - /usr/bin/test
          - -f
          - /tmp/ansible-failed-when-demo
      register: file_check
      failed_when: file_check.rc not in [0, 1]
      changed_when: false

    - name: Report result
      ansible.builtin.debug:
        msg: >-
          {{ 'File exists' if file_check.rc == 0
             else 'File does not exist yet' }}

    - name: Assert mandatory lab condition
      ansible.builtin.assert:
        that:
          - file_check.rc in [0, 1]
        fail_msg: "Exit code outside accepted set"
```

On Linux, `test -f` returns 0 if the file exists and 1 if not. The first task accepts both outcomes; other exit codes are classified as failures. `assert` confirms the exit code lies within the expected set.

Run:

```bash
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini failed-when.yml --syntax-check
ansible-playbook -i inventory.ini failed-when.yml
```

This does not depend on whether the file already exists; both cases are acceptable states. The lab requires no sudo and modifies no files.

### 10.3. Testing an altered condition to observe failure

In a copy of the lab, change:

```yaml
failed_when: file_check.rc not in [0, 1]
```

to:

```yaml
failed_when: file_check.rc == 1
```

If the file does not exist, the task fails. If the file exists, the task does not fail under that condition. This experiment lets you observe how an expression decides task state; revert the condition afterward.

### 10.4. Observing the difference between AND and OR

Suppose the result is:

```yaml
rc: 2
stderr: "permission denied"
```

List condition:

```yaml
failed_when:
  - result.rc != 0
  - "'FATAL' in result.stderr"
```

Outcome: the first condition is true, the second is false, so the combined AND list is **false**; the task does not fail under this condition.

OR condition:

```yaml
failed_when: result.rc != 0 or 'FATAL' in result.stderr
```

Outcome: the first condition is true so the overall OR is **true**; the task fails.

In a real environment, if `permission denied` should be recognized as an error, the expression should check for that string or exit code; this example only demonstrates the logical difference.

## 11. Review checklist for failed_when

- [ ] Identified the exact fields the module actually returns (`rc`, `stdout`, `stderr`, `status`, result dictionary).
- [ ] Read the program's documentation to understand exit codes and output; did not invent conventions.
- [ ] Explicitly listed which states are acceptable and which must fail.
- [ ] `failed_when` expression uses AND/OR accurately; remembered that a list of conditions is joined with AND.
- [ ] No potentially undefined fields accessed without appropriate checks/fallbacks.
- [ ] `changed_when` is independent of `failed_when` and accurately reflects change status.
- [ ] Checked impact on handler `notify`, `block/rescue/always`, `ignore_errors`, and `until/retries`.
- [ ] Not using `ignore_errors` as a substitute for defining acceptable states.
- [ ] Not using `failed_when: false` just to keep the pipeline green or mask unanalyzed errors.
- [ ] Output containing secrets is protected with `no_log` and not printed via debug.
- [ ] Ran `--syntax-check` and tested outcome branches in a lab or on a limited host.
- [ ] After a real run, verified business state and resources on managed nodes rather than relying solely on `ok` task status.

**Remember:** `failed_when` is where you translate a module or program's result contract into Ansible's success–failure rules. A proper condition must clearly express exit codes, response content, and AND/OR logic while staying consistent with `changed_when`, handlers, and error-handling flows. Testing in a lab and verifying per host makes playbooks report failures more accurately and supports controlled infrastructure operations.
