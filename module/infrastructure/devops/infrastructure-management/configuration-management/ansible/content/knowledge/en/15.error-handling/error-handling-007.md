# Managing Return Codes, stdout, and stderr When Running Commands

## 1. Why manage command results intentionally?

In Ansible playbooks, sometimes no dedicated module covers the required operation, or operators must invoke an application-provided CLI tool. In these cases, `ansible.builtin.command` or `ansible.builtin.shell` executes the program on the target machine and returns a result object. This object tells Ansible whether the command succeeded or failed, what it printed, and whether the task should be marked as having changed state.

Three commonly used fields:

- **`rc` (return code):** the process exit code. The common convention is `0` for success and non-zero for errors according to the program's contract.
- **`stdout`:** data written by the program to standard output.
- **`stderr`:** data written by the program to standard error, usually used for diagnostics, warnings, or errors.

You cannot conclude a command failed solely because `stderr` has content; a program may write warnings to stderr while returning `rc=0`. Likewise, `"OK"` in stdout does not prove success if `rc` is non-zero or the program follows its own result convention.

After this lesson, learners will be able to:

1. Capture and read `rc`, `stdout`, and `stderr` using `register`.
2. Distinguish process errors from task evaluation rules using `failed_when`.
3. Control the `changed` status using `changed_when` to prevent misfiring handlers.
4. Choose between `command` and `shell`, and handle pipelines and exit codes accurately.
5. Build retries, timeouts, output validation, and safe logging without exposing sensitive data.

## 2. Lifecycle of a command in Ansible

```mermaid
flowchart TD
    A["Task calls command or shell"]
    B["Process runs on managed node"]
    C["Ansible receives rc, stdout, stderr"]
    D["register stores result per host"]
    E["failed_when evaluates task"]
    F["changed_when evaluates changed"]
    G["Task continues or host marked failed"]
    H["Notify handler if task reports changed"]
    A --> B --> C --> D --> E --> F
    F --> G
    F --> H
```

The result object typically resembles:

```yaml
{
  "changed": true,
  "rc": 0,
  "stdout": "service-ready",
  "stderr": "",
  "cmd": "/usr/local/bin/check-service"
}
```

This is a **structural illustration**, not fixed output across all versions/modules. Additional fields such as `start`, `end`, `delta`, `stdout_lines`, `stderr_lines`, or `invocation` may appear depending on the module. Rely on module documentation and actual output instead of assuming every program returns the exact same format.

### 2.1. `rc` reflects the program's contract

Common exit code conventions:

| Value | Common interpretation | Notes |
| --- | --- | --- |
| `0` | Success | Program completed per its contract; does not guarantee the system reached the desired business state |
| `1` | General error or "false/not found" result | Meaning varies by tool; some tools use `1` to indicate "not found" |
| Non-`0` | Usually treated as failure | Read the command's exit-code contract rather than assigning universal meaning to numbers |

Ansible normally marks `command`/`shell` tasks as failed when `rc` is non-zero. If a program uses a custom convention—such as `1` meaning "no updates available"—write evaluation conditions grounded in the program's official documentation.

### 2.2. `stdout` and `stderr` are two separate streams

Suppose a check command writes its result to stdout and a warning to stderr:

```text
stdout: service-ready
stderr: warning: optional plugin is not installed
rc:    0
```

The task can succeed even when stderr is non-empty. If you need to verify a specific message, inspect the right stream and standardized content:

```yaml
- name: Verify service is ready
  ansible.builtin.command: /usr/local/bin/check-service
  register: service_check
  changed_when: false
  failed_when: service_check.rc != 0 or 'service-ready' not in service_check.stdout
```

This task only reads status, so it sets `changed_when: false`. The `failed_when` condition checks both the exit code and required content. If the program may localize messages or change output formats across versions, prefer structured output (JSON/API) over free-text matching.

## 3. Choosing `command` or `shell`?

### 3.1. Prefer `command` when shell features are unnecessary

`ansible.builtin.command` runs the program directly without invoking a shell. Use it for operations with a clear executable and arguments:

```yaml
- name: Read application version
  ansible.builtin.command:
    argv:
      - /usr/local/bin/example-app
      - --version
  register: app_version
  changed_when: false
```

Using `argv` separates the executable from each argument, reducing quoting bugs and shell injection risks. With the string `cmd` form, the module applies its own argument splitting; it does not expand environment variables, pipes, redirects, or wildcards like a full shell.

Cases not requiring a shell:

- Running an executable with known parameters.
- Reading versions, statuses, or lists.
- Invoking a script directly when interpreter/shebang and path are clear.
- Minimizing errors from quoting or special characters.

### 3.2. Use `shell` only when shell features are truly needed

`ansible.builtin.shell` executes commands through a shell on the managed node (defaulting typically to `/bin/sh`). Use it when pipes, redirects, shell variables, compound commands, or shell syntax are required:

```yaml
- name: Count error lines in log
  ansible.builtin.shell: "grep -i 'error' /var/log/example-app/app.log | wc -l"
  register: error_count
  changed_when: false
```

Because a shell is involved, pay attention to quoting and untrusted data. Never concatenate user- or API-supplied input directly into a command string. Whenever possible, pass arguments via `command.argv`; if shell is unavoidable, validate/allowlist inputs and quote appropriately for the target shell.

### 3.3. Pipelines can hide earlier command errors

In many POSIX-style shells, a pipeline's exit code defaults to the exit code of the **last command**. For example:

```bash
grep "critical" /path/that/does/not/exist | wc -l
```

`grep` may fail while `wc` still runs and returns `rc=0`, leading Ansible to think the entire pipeline succeeded. When using Bash, enable `pipefail`:

```yaml
- name: Search for errors while preserving pipeline exit codes
  ansible.builtin.shell: |
    set -o pipefail
    grep -i 'critical' /var/log/example-app/app.log | wc -l
  args:
    executable: /bin/bash
  register: critical_count
  changed_when: false
```

`set -o pipefail` makes the pipeline return a non-zero exit code if any command in the pipeline fails (per Bash rules). Use this only when `/bin/bash` exists on the host and fits the script; `/bin/sh` does not necessarily support `pipefail`. If `grep` returns `1` simply because no match was found, the program may consider that valid; in that case, write `failed_when` to reflect the desired contract.

## 4. Saving results with `register`

### 4.1. Reading basic fields

```yaml
---
- name: Collect information via CLI tool
  hosts: app
  gather_facts: false
  tasks:
    - name: Get application version
      ansible.builtin.command:
        argv:
          - /usr/local/bin/example-app
          - --version
      register: version_result
      changed_when: false

    - name: Display verified result
      ansible.builtin.debug:
        msg:
          - "rc={{ version_result.rc }}"
          - "version={{ version_result.stdout | trim }}"
```

`register` stores the result in a variable scoped to the **current host**. Across multiple hosts, each host gets its own `version_result`. In later plays of the same run, you can access it via `hostvars` if that host ran the task and the variable remains in context.

### 4.2. Line-oriented fields

Besides `stdout` and `stderr` strings, results can provide `stdout_lines` and `stderr_lines` for line-by-line processing:

```yaml
- name: Read list of enabled features
  ansible.builtin.command:
    argv:
      - /usr/local/bin/example-app
      - features
      - --list-enabled
  register: feature_result
  changed_when: false

- name: Verify payments feature is listed
  ansible.builtin.assert:
    that:
      - "'payments' in feature_result.stdout_lines"
```

`stdout_lines` is convenient for checking individual items. However, it merely splits text by lines; it does not turn arbitrary output into a reliable data structure. If the program supports JSON, prefer requesting JSON, parsing it, and validating its schema.

### 4.3. `register` after skipped or failed tasks

A `register` variable does not always hold the fields subsequent tasks expect. If the task was skipped due to `when`, the result may have a `skipped` status; if the command failed and the play did not halt due to special settings, the result may hold `failed`, `rc`, and error output. Before reading `stdout`, check that the variable and state are valid:

```yaml
- name: Use result only when task actually ran
  ansible.builtin.debug:
    msg: "{{ check_result.stdout | default('no output yet') }}"
  when:
    - check_result is defined
    - not (check_result.skipped | default(false))
```

Do not use `ignore_errors` merely to prevent a play from stopping without a plan to handle the state. If continuing after failure is intentional, classify the result and handle errors explicitly in subsequent tasks.

## 5. Controlling success with `failed_when`

### 5.1. Non-zero exit codes that represent valid business results

Some commands use exit codes to represent status rather than errors. For instance, `grep` returns `0` when found, `1` when not found, and typically another code for execution errors. If the question is "does the configuration line already exist?", `rc=1` can be a valid outcome:

```yaml
- name: Check whether feature key exists in file
  ansible.builtin.command:
    argv:
      - grep
      - -F
      - -x
      - feature_enabled=true
      - /etc/example-app/features.conf
  register: feature_line
  changed_when: false
  failed_when: feature_line.rc not in [0, 1]
```

The task is treated as failed if `rc` is neither `0` nor `1`. You can then interpret it:

```yaml
- name: Report feature status
  ansible.builtin.debug:
    msg: "{{ 'enabled' if feature_line.rc == 0 else 'not enabled' }}"
```

This example assumes the file exists, read permissions are sufficient, and `grep` runs on a Linux machine. If the file does not exist, `grep` typically returns an error code other than `1` (usually `2`), causing the task to fail as defined. This classification must rely on the program's exit-code contract.

### 5.2. Using a condition list vs a single expression

The following two examples behave differently:

```yaml
# List: conditions are normally combined with AND
failed_when:
  - result.rc != 0
  - "'fatal' in result.stderr"

# Single expression: explicitly uses OR
failed_when: result.rc != 0 or 'fatal' in result.stderr
```

With a list, Ansible requires **all conditions** in the list to be true to mark the task failed (AND). If you want failure when *either* condition is met, write a single expression with `or` as in the second example. This is a common misconfiguration: splitting an `A or B` expression into a two-line list silently changes its logic to `A and B`.

### 5.3. Do not ignore real errors

Avoid writing:

```yaml
- name: Run migration
  ansible.builtin.command: /usr/local/bin/app-migrate
  failed_when: false
```

The task will always be treated as non-failed by your custom condition, even if the migration returned an error code. If you need to accept one specific code, permit only that case:

```yaml
- name: Run migration check
  ansible.builtin.command: /usr/local/bin/app-migrate --check
  register: migration_check
  changed_when: false
  failed_when: migration_check.rc not in [0, 3]
```

In this example, `3` is permitted only if the program documentation explicitly defines it as "migration needed" or a valid state. Never pick an arbitrary code to ignore errors; document the meaning of special codes via comments or docs.

## 6. Controlling changed with `changed_when`

### 6.1. Why do read-only commands need `changed_when: false`?

Ansible generally cannot know whether an arbitrary command modified the system. `command`/`shell` modules typically report `changed` by default when executed (aside from `creates`/`removes` exceptions), even if the command only reads state. This skews the recap and is especially critical if the task notifies handlers.

Example checking status:

```yaml
- name: Read service status
  ansible.builtin.command:
    argv:
      - systemctl
      - is-active
      - example-app
  register: service_state
  changed_when: false
  failed_when: service_state.rc != 0
```

This task only reads status; it does not reload or restart the service. Setting `changed_when: false` prevents false changed reports and stops accidental handler notifications.

### 6.2. Marking changed based on business outcome

If a command genuinely modifies state and no dedicated Ansible module exists, define a condition grounded in verified output:

```yaml
- name: Sync configuration via application tool
  ansible.builtin.command:
    argv:
      - /usr/local/bin/example-app
      - sync-config
  register: sync_result
  changed_when: "'configuration updated' in sync_result.stdout"
  failed_when: sync_result.rc != 0
  notify: Restart example app
```

This example assumes the CLI returns the exact message `configuration updated` when applying changes and omits it when already in sync. The output contract must be stable; if newer versions change wording or format, update the condition. If the tool provides no reliable output to indicate changes, do not guess; use a dedicated module or check state before and after.

### 6.3. `creates` and `removes`

`command` can skip execution when a path exists or does not exist:

```yaml
- name: Run installer script only if marker does not exist yet
  ansible.builtin.command:
    argv:
      - /usr/local/bin/install-example
    creates: /var/lib/example-app/installed.marker
```

`creates` causes Ansible to skip the command if the file exists; `removes` does the opposite, running only when the specified file exists. This helps for one-time setup commands, yet it is purely a **file check**, not full application state verification. A marker file might exist even if installation broke or versions changed. For package/service management, prefer idempotent modules like `package`, `service`, or application-specific modules.

## 7. Retry, until, delay, and timeout

### 7.1. Waiting for a service to become ready

A check command might not succeed immediately after a service restart. Use `retries`, `delay`, and `until` to retry:

```yaml
- name: Wait for application health check response
  ansible.builtin.command:
    argv:
      - /usr/local/bin/check-example-app
      - --ready
  register: readiness
  changed_when: false
  failed_when: readiness.rc != 0
  retries: 10
  delay: 3
  until: readiness.rc == 0 and 'ready' in readiness.stdout
```

Ansible retries the task until the `until` condition evaluates to true or attempts are exhausted. `retries: 10` with `delay: 3` configures maximum retry attempts and the wait interval between them; actual duration also depends on command runtime, connection overhead, and how Ansible counts attempts. Choose a total wait budget aligned with the application's startup SLA.

`until` is the retry stop condition; `failed_when` is the rule marking a task failed. If `until` never becomes true, the task fails once retries are exhausted. Never configure retries on unsafe or non-idempotent operations such as charging payments, creating users uncontrollably, or non-repeatable migrations.

### 7.2. Process timeouts

You can bound command runtime using the `timeout` parameter on `command`/`shell` in supported versions. Example:

```yaml
- name: Limit local endpoint check duration
  ansible.builtin.command:
    argv:
      - /usr/local/bin/check-example-app
    timeout: 15
  register: check_result
  changed_when: false
```

Check module documentation for your installed version to confirm parameter availability and child-process handling. Module-level timeout does not replace connection timeouts, API client timeouts, or application timeouts.

## 8. Choosing structured data and reliable output handling

### 8.1. Prefer structured output

If the CLI supports JSON:

```yaml
- name: Fetch status in JSON format
  ansible.builtin.command:
    argv:
      - /usr/local/bin/example-app
      - status
      - --output
      - json
  register: status_result
  changed_when: false
  failed_when: status_result.rc != 0

- name: Parse JSON and verify structure
  ansible.builtin.set_fact:
    app_status: "{{ status_result.stdout | from_json }}"

- name: Check application status
  ansible.builtin.assert:
    that:
      - app_status.state is defined
      - app_status.state == 'ready'
```

`from_json` parses a string into a data structure. If stdout is not valid JSON, parsing fails; use this only when the program guarantees the format. For untrusted data, validate schema, types, sizes, and allowed values before feeding it into infrastructure-modifying tasks.

### 8.2. Do not parse output via brittle text slicing

Avoid depending on column/field positions in human-oriented output, such as `awk '{print $3}'` on a command whose formatting changes with locale or version. Prefer:

- CLIs/APIs offering `--json` or machine-readable output.
- Dedicated Ansible modules returning mappings/lists with clear schemas.
- Validating results with `assert` for keys, types, and value ranges.
- If only plain text is available, use narrow regexes matching a documented contract and handle missing/duplicate matches.

### 8.3. Normalizing lines and whitespace

`stdout` is a string; when comparing single-line values, `trim` is commonly used:

```yaml
- name: Read application mode
  ansible.builtin.command: /usr/local/bin/example-app --mode
  register: mode_result
  changed_when: false

- name: Check mode
  ansible.builtin.assert:
    that:
      - mode_result.stdout | trim == 'production'
```

Use `trim` only when leading/trailing whitespace carries no meaning in the output contract. For multi-line output or formats where whitespace is significant, preserve it and process using appropriate structure.

## 9. Securing stdout, stderr, and logs

`stdout`/`stderr` may expose internal paths, usernames, tokens, full command lines, or user-supplied data. Do not pass entire `register` objects to `debug` or tickets without inspection:

```yaml
# Avoid in real environments if the command might return secrets:
- name: Do not debug entire result
  ansible.builtin.debug:
    var: command_result
```

For tasks handling secrets, use `no_log: true`:

```yaml
- name: Authenticate CLI using securely provided credential
  ansible.builtin.command:
    argv:
      - /usr/local/bin/example-app
      - auth
      - --token
      - "{{ app_api_token }}"
  register: auth_result
  no_log: true
  changed_when: false
  failed_when: auth_result.rc != 0
```

This example demonstrates masking task output, yet passing tokens via command-line arguments can still expose them in OS process lists or audit logs. Prefer restricted-permission credential files, file descriptors, supported environment/credential providers, or dedicated modules/APIs that do not leak secrets in `argv`. `no_log` reduces what Ansible prints; it **does not encrypt data at the source, remove secrets from process lists, or protect all external logging systems**.

If you must troubleshoot a task with `no_log`, never disable log masking in production just to inspect output. Use a lab environment with dummy data, or update the command to emit sanitized output free of secrets.

## 10. Practice playbook: classifying enabled, disabled, and actual errors

Assume a hypothetical program `/usr/local/bin/example-app` provides a `feature-status` subcommand with the contract:

- `rc=0`: feature is enabled.
- `rc=1`: feature is not enabled.
- `rc≥2`: execution or system error.

This is a **hypothetical contract for learning error handling**, not a universal convention of Ansible or all CLIs.

```yaml
---
- name: Check feature and report status
  hosts: app
  gather_facts: false
  become: false
  tasks:
    - name: Read payments feature status
      ansible.builtin.command:
        argv:
          - /usr/local/bin/example-app
          - feature-status
          - payments
      register: feature_status
      changed_when: false
      failed_when: feature_status.rc not in [0, 1]

    - name: Display result per host
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          {{
            'payments enabled'
            if feature_status.rc == 0
            else 'payments not enabled'
          }}

    - name: Enable feature if not yet enabled
      ansible.builtin.command:
        argv:
          - /usr/local/bin/example-app
          - feature-enable
          - payments
      register: enable_result
      when: feature_status.rc == 1
      changed_when: enable_result.rc == 0
      failed_when: enable_result.rc != 0

    - name: Re-verify feature after enabling
      ansible.builtin.command:
        argv:
          - /usr/local/bin/example-app
          - feature-status
          - payments
      register: verify_status
      changed_when: false
      failed_when: verify_status.rc != 0
```

Sequence: the first task classifies three cases; if the feature is disabled (`rc=1`), the enabling task runs. The final task re-checks status and succeeds only when the program returns `rc=0`. In this example, `changed_when` on the enable command relies on success, which is accurate only if the program guarantees state changed when called. If the command returns `rc=0` even when the feature was already enabled, inspect before/after state or use a dedicated module to report `changed` accurately.

In real deployments, the enabling task runs only if initial state was `1`; if another process alters the feature between checking and enabling, the CLI must handle concurrency safely. Otherwise, use an API with compare-and-set or transactional guarantees.

## 11. Common issues and resolutions

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Task failed even though program printed "not found" | Program uses `rc=1` for not-found status | Read exit-code contract and allow that code in `failed_when` |
| Task succeeded yet operation was wrong | Only checked `rc=0` without verifying business output | Check structured stdout or query post-action state |
| stderr present yet task succeeded | Program wrote warnings to stderr and returned `rc=0` | Classify by rc and documented output; do not treat non-empty stderr as automatic error |
| Pipeline reports success though earlier command failed | Shell returns exit code of last command | Use Bash `set -o pipefail` or avoid pipelines |
| Handler ran after read-only command | `command`/`shell` reports changed by default | Set `changed_when: false` |
| Handler skipped despite operation making changes | Wrong `changed_when` or task missing `notify` | Define changed condition per output contract and check handler name |
| Later task failed with `stdout` undefined | Earlier task skipped or register variable missing | Check `is defined` and skipped/failed status |
| Command hangs indefinitely | No runtime bound or waiting on resource | Set appropriate timeout and check connection/app timeouts |
| Retry created duplicate data | Non-idempotent operation executed repeatedly | Design idempotency keys, pre-check state, or use proper module |
| Logs leaked token | Debug/register or command output exposed sensitive data | Use `no_log: true`, sanitize output, protect logs, avoid secrets in argv |
| Output broke after CLI upgrade | grep/regex depended on human-readable format | Use JSON/API and test contracts per version |

## 12. Self-check exercises

**Question 1.** A command returns `rc=0`, `stdout="ready"`, and `stderr="warning: cache unavailable"`. Can you conclude the task failed? What additional info is needed?

**Question 2.** Why is `command` better than `shell` when running `/usr/bin/example --name app01` with clearly separated parameters?

**Question 3.** In the pipeline `grep error app.log | wc -l`, why does `rc=0` not prove `grep` succeeded? Write how to use Bash `pipefail`.

**Question 4.** A task only reads service status, yet the recap shows `changed`. Which condition is needed and why?

**Question 5.** `failed_when` is a list containing `result.rc != 0` and `'fatal' in result.stderr`. What does this logical condition mean? How should it be written if either condition should trigger failure?

**Question 6.** A program uses `rc=1` to mean "feature not enabled" and `rc=2` for errors. Write `failed_when` so only codes `0` and `1` are accepted.

**Question 7.** Why doesn't `no_log: true` make passing tokens via command-line arguments completely safe?

**Question 8.** A resource-creation command has `retries: 5` without idempotency mechanisms. What can happen if the first request succeeds on the server yet the connection drops before returning?

**Suggested answers:** (1) Insufficient grounds; `rc=0` usually means success, `stderr` may be a warning; check the application contract and business state. (2) `command` executes directly without a shell, reducing quoting/injection risks. (3) `wc` can return 0 even if `grep` fails; use `ansible.builtin.shell` with `executable: /bin/bash` and `set -o pipefail`. (4) `changed_when: false` because the task is read-only, avoiding false changed recaps and unintended handler notifications. (5) A list combines with AND; use a single expression `result.rc != 0 or 'fatal' in result.stderr` for OR. (6) `failed_when: result.rc not in [0, 1]`. (7) Tokens can still appear in process lists/audits or OS logs; `no_log` only masks Ansible task output. (8) Retries can create duplicate resources; use an idempotency key or before/after state checks.

## References

- [Ansible — ansible.builtin.command module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html)
- [Ansible — ansible.builtin.shell module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/shell_module.html)
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html)
- [Ansible — Loops and retries](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html)
- [Ansible — Logging Ansible output](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html)
- [Ansible — Protecting sensitive data with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html)
