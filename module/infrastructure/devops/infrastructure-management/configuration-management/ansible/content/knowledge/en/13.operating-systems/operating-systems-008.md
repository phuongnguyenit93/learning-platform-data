# Using `command` with `argv`, `creates`, and `removes` in Ansible

## Learning Objectives

After this lesson, you will be able to:

- Explain how `ansible.builtin.command` executes programs on a managed node and how it differs from `ansible.builtin.shell`.
- Use `argv` to pass a program and individual arguments separately, handling paths with spaces without manually assembling shell strings.
- Use `creates` and `removes` to condition execution on path existence on the target host.
- Combine `chdir`, `stdin`, `register`, `changed_when`, and `failed_when` to manage outputs and exit codes.
- Understand check mode limitations, verify paths, and test commands on appropriate operating systems.
- Know when to replace `command` with dedicated modules for repeatable, maintainable configuration.

## 1. Why Is `command` Needed in Ansible?

Ansible provides dedicated modules to manage packages, files, users, groups, and services. Yet in OS operations, you sometimes need to invoke an existing tool on the target host: checking the kernel, validating configuration via an application's CLI, running an administrative utility, or calling an internal binary.

`ansible.builtin.command` executes a program on the **managed node** with specified arguments. Example:

```yaml
- name: Read kernel version
  ansible.builtin.command:
    argv:
      - /usr/bin/uname
      - -r
  changed_when: false
```

The command runs on the target host, not the control node. When a play targets multiple hosts, Ansible executes the task across hosts according to the active strategy and concurrency settings.

Crucially, `command` **does not run through a shell**. It invokes the program and passes arguments directly to it. Consequently, the module does not interpret pipelines `cmd1 | cmd2`, redirections `> file`, command chaining `cmd1 && cmd2`, shell variable expansion `$HOME`, or command substitution `$(...)`. Shell globs such as `*.log` are not expanded automatically either.

If you need shell syntax, consider `ansible.builtin.shell`. If your goal is managing packages, files, or services, prefer the corresponding dedicated module because it understands desired state far better than an arbitrary command.

## 2. Basic Syntax and `argv`

The module can accept a command string via `cmd`:

```yaml
- name: Check kernel release
  ansible.builtin.command:
    cmd: uname -r
  changed_when: false
```

Or a list of program and arguments via `argv`:

```yaml
- name: Check kernel release using argv
  ansible.builtin.command:
    argv:
      - uname
      - -r
  changed_when: false
```

With `argv`, the first element is the program; the remaining elements are arguments in order. Each element is passed separately rather than splitting a single string on whitespace.

### 2.1. Commonly Used Parameters

| Parameter | Meaning | Notes |
| --- | --- | --- |
| `cmd` | Command string to execute | Can also be used free-form; requires careful quoting |
| `argv` | List of program and arguments | Clearer when arguments contain spaces or come from variables |
| `chdir` | Change working directory before running | Path on the managed node |
| `creates` | Run only if path/glob does not exist | Skips task if a match exists |
| `removes` | Run only if path/glob exists | Skips task if no match exists |
| `stdin` | Content sent to standard input | Avoid passing secrets if logs/outputs might expose them |
| `stdin_add_newline` | Append a newline to `stdin` | Defaults to `true` |
| `strip_empty_ends` | Strip trailing blank lines from stdout/stderr | Defaults to `true` in supported versions |
| `expand_argument_vars` | Expand certain environment variables via Python in each argument | Available since `ansible-core` 2.16; not full shell expansion |

Do not combine `cmd` and `argv` in the same task. When using newer parameters such as `expand_argument_vars`, confirm your control node's `ansible-core` version supports them.

### 2.2. Paths Containing Spaces

Suppose you need to read `/var/lib/my app/state.json`.

With a command string, you must manage quoting yourself:

```yaml
- name: Read file with spaces
  ansible.builtin.command:
    cmd: "cat '/var/lib/my app/state.json'"
  changed_when: false
```

With `argv`, the path is a single list element:

```yaml
- name: Read file with spaces using argv
  ansible.builtin.command:
    argv:
      - /usr/bin/cat
      - /var/lib/my app/state.json
  changed_when: false
```

Whitespace inside an element is not split into separate arguments. This form is also easier to review when values come from inventory or Jinja2 variables.

Still, `argv` **does not validate input data**. If a path variable comes from user input, verify type, allowed directories, and scope with `assert` before passing it to any program.

### 2.3. Arguments Starting with a Hyphen

The target program may interpret a value beginning with `-` as an option flag. `argv` preserves argument boundaries, not the target program's option parsing rules. If the utility supports an end-of-options marker `--`, use it per the tool's syntax; or use explicit flags such as `grep -e` to mark the next value as a pattern. Always consult the program's manual and validate inputs.

## 3. Distinguishing `command` from `shell`

| Need | Usually appropriate choice | Explanation |
| --- | --- | --- |
| Run `uname -r` or `python3 --version` | `command` | Single program, explicit arguments |
| Run pipeline `journalctl ... \| grep ...` | `shell` or dedicated module | Requires shell to wire the pipe |
| Redirect `program > output.txt` | `copy`/`template` or `shell` | `command` does not handle redirection |
| Manage packages | `apt`/`dnf`/`package` | Aware of package state and structured output |
| Manage services | `service`/`systemd_service` | Aware of `started`/`stopped`/`enabled` states |
| Create or edit files | `file`/`copy`/`template` | Declares metadata and target state |

The following example does **not** create a file as a shell would:

```yaml
- name: Example that does not perform redirection
  ansible.builtin.command:
    cmd: echo hello > /tmp/hello.txt
```

The module passes `>` literally as an argument to `echo`; no shell creates the file. Use `copy` for static content, `template` when variables are needed, or `shell` if redirection is genuinely required.

`command` is a safer default than `shell` for simple invocations because it avoids unnecessary shell interpretation. When `shell` is required, never concatenate untrusted strings directly; prefer modules with structured parameters.

## 4. Using `argv` with Variables and Paths

Example checking whether a config file exists based on an inventory variable:

```yaml
- name: Check whether configuration file exists
  ansible.builtin.command:
    argv:
      - /usr/bin/test
      - -f
      - "{{ app_config_path }}"
  register: config_file_test
  changed_when: false
  failed_when: false

- name: Confirm configuration file exists
  ansible.builtin.assert:
    that:
      - config_file_test.rc == 0
    fail_msg: "Valid configuration file not found"
```

`test -f` returns `rc=0` if the path is a regular file; non-zero indicates the condition is false or could not be checked. `failed_when: false` preserves the result for the subsequent `assert` task to evaluate. Avoid setting `failed_when: false` unless a follow-up check handles errors explicitly.

If the assertion only needs to verify file existence, `ansible.builtin.stat` is usually preferable to `command`:

```yaml
- name: Read configuration file metadata
  ansible.builtin.stat:
    path: "{{ app_config_path }}"
  register: config_stat

- name: Require configuration file to exist
  ansible.builtin.assert:
    that:
      - config_stat.stat.exists
      - config_stat.stat.isreg
```

This illustrates preferring a specialized state module over invoking an OS binary.

## 5. `creates` and `removes`

An arbitrary command may not be inherently idempotent. Re-running an install or extraction command might overwrite files or trigger unwanted work. `creates` and `removes` guard execution based on path existence on the **managed node**.

### 5.1. `creates` — Run Only When the Path Does Not Exist

`creates` tells Ansible: execute the command when the file/path or glob has no match; if it already exists, skip the task.

```yaml
- name: Build application index if absent
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - build-index
      - --output
      - /var/lib/myapp/index.db
    creates: /var/lib/myapp/index.db
```

On the first run, if `index.db` does not exist, the command runs. Once the file exists, the command is skipped. However, if the file exists yet is empty or corrupted, `creates` still treats the condition as satisfied. It does not inspect content, checksums, or versions.

Another pattern uses a marker file:

```yaml
- name: Install release when completion marker is absent
  ansible.builtin.command:
    argv:
      - /usr/local/sbin/install-myapp-release
      - --archive
      - /tmp/myapp-release.tar
      - --destination
      - /opt/myapp
    creates: /opt/myapp/.release-installed
```

The script must create the marker **only after** installation and verification succeed. If the marker is created early and the script later fails, subsequent runs will skip the task even though the system is incomplete. Simple commands like `tar` do not create such markers automatically; never specify a marker that is never created, or the command will re-run every time.

### 5.2. `removes` — Run Only When the Path Exists

`removes` specifies that the command should run only when the path/glob matches:

```yaml
- name: Clean temporary build directory while it exists
  ansible.builtin.command:
    argv:
      - /usr/local/sbin/remove-build-temporary
      - --directory
      - /var/tmp/myapp-build
    removes: /var/tmp/myapp-build
```

If `/var/tmp/myapp-build` does not exist, the task is skipped. If it exists, the script runs. The program must restrict deletion scope and validate paths; never pass unvalidated user-controlled paths.

### 5.3. Combining `creates` and `removes`

Both conditions can be combined:

```yaml
- name: Run migration when old marker exists and new marker is absent
  ansible.builtin.command:
    argv:
      - /usr/local/bin/migrate-state
      - --target
      - /var/lib/myapp
    creates: /var/lib/myapp/migration-v2.done
    removes: /var/lib/myapp/migration-v1.pending
```

Semantically, the task runs only when the new marker does not yet exist and the old marker is still present. If `creates` matches, the task is skipped; `removes` adds the requirement that the old path be present. Keep both conditions consistent and do not treat them as a complete application state check.

### 5.4. Glob Patterns

`creates` and `removes` support glob patterns. Example:

```yaml
- name: Clean cache when old builds remain
  ansible.builtin.command:
    argv:
      - /usr/local/bin/cleanup-old-builds
    removes: /var/cache/myapp/build-*
```

Scope globs to expected directories and filenames. Overly broad patterns like `/var/*` or `/tmp/*` can trigger the task due to unrelated files.

## 6. `chdir` and `stdin`

### 6.1. Choosing a Working Directory

`chdir` changes the working directory before execution:

```yaml
- name: Validate configuration inside application directory
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - validate
      - --config
      - config.yml
    chdir: /opt/myapp
  changed_when: false
```

`chdir` is a path on the managed node, not the playbook directory on the control node. If the directory does not exist or the user lacks traverse permissions, the task fails. Create and verify the directory beforehand.

### 6.2. Passing Data via `stdin`

Some programs read data from standard input. You can specify:

```yaml
- name: Send non-sensitive test input to tool
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - validate-input
    stdin: "mode=staging"
    stdin_add_newline: true
  changed_when: false
```

`stdin` works well for small, non-sensitive inputs with a well-defined contract. Do not assume passing passwords/tokens via `stdin` is inherently safe: a program might log its input, echo it to output, or write it to disk. Prefer dedicated secret mechanisms and restrict logs.

## 7. `register`, `rc`, and `changed` Status

Command results typically include:

| Field | Meaning |
| --- | --- |
| `rc` | Program exit code; by convention `0` indicates success |
| `stdout` | Standard output content |
| `stderr` | Standard error content |
| `cmd` | Command/arguments recorded by Ansible |
| `start`, `end`, `delta` | Timing fields when provided |
| `changed` | Whether Ansible marks the task as changed |
| `failed`, `skipped` | Failed or skipped status |

### 7.1. Read-Only Commands: `changed_when: false`

```yaml
- name: Read kernel version
  ansible.builtin.command:
    argv:
      - /usr/bin/uname
      - -r
  register: kernel_result
  changed_when: false

- name: Display host kernel
  ansible.builtin.debug:
    msg: "{{ inventory_hostname }} is running kernel {{ kernel_result.stdout }}"
```

Read-only commands do not modify the system, so `changed_when: false` prevents output from reporting changes merely for querying a binary. This declares task semantics rather than altering the program.

### 7.2. Commands That Change State: `changed_when` from Output

```yaml
- name: Sync application index
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - refresh-index
  register: refresh_result
  changed_when: refresh_result.rc == 0 and 'updated' in refresh_result.stdout
```

This condition assumes the tool emits `updated` as a stable output contract. If output varies across versions or locales, the check may misjudge. Test thoroughly and rely on meaningful signals; never put `changed_when: true` on every command just to colorize output.

### 7.3. Non-Zero Exit Codes Are Not Always Business Errors

For example, checking a process with `pgrep` on Linux:

```yaml
- name: Check demo process
  ansible.builtin.command:
    argv:
      - /usr/bin/pgrep
      - -x
      - myapp
  register: process_probe
  changed_when: false
  failed_when: false

- name: Interpret result
  ansible.builtin.debug:
    msg: >-
      {% if process_probe.rc == 0 %}
      Process myapp is running
      {% elif process_probe.rc == 1 %}
      Process myapp not found
      {% else %}
      Unable to check process, rc={{ process_probe.rc }}
      {% endif %}
```

On Linux, `pgrep` typically returns `rc=0` when matched, `rc=1` when not found, and other codes on errors. Check the target OS manual. `failed_when: false` keeps the result for inspection; it does not turn every exit code into operational success. If the process is required, add `assert` or `fail` to halt rollout.

## 8. Repeatability and Limitations of `creates`/`removes`

`creates` and `removes` provide idempotence strictly at the level of **path existence**. They do not prove a file has valid contents, the right version, or that the application is ready.

For example, `creates: /var/lib/myapp/index.db` skips the command if the file exists, even if the database file is corrupt. For stronger guarantees, verify checksums, versions, schemas, or application health after running the command. Whenever a specialized module manages that state, use the module instead.

A command may modify multiple resources while relying on a single marker. That marker must accurately represent completion; otherwise subsequent runs could skip an incomplete state. Write the marker only after the program confirms installation or migration succeeded.

## 9. Check Mode and Simulation Limitations

`ansible-playbook --check` asks Ansible to simulate changes. `command` supports check mode only partially via `creates` and `removes`:

- Without these conditions, `command` is usually skipped in check mode because Ansible cannot know side effects without running the binary.
- With these conditions, Ansible can predict whether the task would run or skip based on the filesystem.
- Check mode **does not run the real program** to verify `rc`, `stdout`, created data, or side effects.

Example:

```bash
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/prepare.yml --check --diff
```

If a task reading `uname -r` has no guard, it may be skipped in check mode. If a task uses `creates`, Ansible evaluates whether the marker exists, without executing the install command. Consequently, downstream tasks referencing the command's output may lack the values produced during a real run.

Do not treat check mode as a sandbox. Before critical changes, combine `--syntax-check`, `--list-hosts`, check mode where supported, staging runs, and post-execution verification.

## 10. Practice: Preparing an Application Directory on Two Linux Hosts

### 10.1. Project Layout

```text
ansible-command-demo/
├── inventories/
│   └── dev/
│       └── hosts.yml
└── playbooks/
    └── prepare.yml
```

File `inventories/dev/hosts.yml`:

```yaml
---
all:
  children:
    app:
      hosts:
        app-dev-01:
          ansible_host: 192.0.2.81
          ansible_user: deploy
        app-dev-02:
          ansible_host: 192.0.2.82
          ansible_user: deploy
```

These IPs are from the documentation range; replace them with test Linux hosts that have SSH, valid accounts, and compatible Python.

### 10.2. Playbook

Create `playbooks/prepare.yml`:

```yaml
---
- name: Check tools and prepare demo application
  hosts: app
  gather_facts: true
  become: true

  vars:
    app_dir: /opt/command-demo
    app_marker: /opt/command-demo/.prepared

  tasks:
    - name: Read kernel version
      ansible.builtin.command:
        argv:
          - /usr/bin/uname
          - -r
      register: kernel_result
      changed_when: false

    - name: Display active kernel
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }}: {{ kernel_result.stdout }}"

    - name: Create application directory
      ansible.builtin.file:
        path: "{{ app_dir }}"
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Create initial preparation marker
      ansible.builtin.command:
        argv:
          - /usr/bin/touch
          - "{{ app_marker }}"
        creates: "{{ app_marker }}"

    - name: Check that marker exists
      ansible.builtin.stat:
        path: "{{ app_marker }}"
      register: marker_stat

    - name: Confirm marker was created
      ansible.builtin.assert:
        that:
          - marker_stat.stat.exists
          - marker_stat.stat.isreg
```

The `touch` task runs only when the marker is absent. Using `ansible.builtin.file` with `state: touch` is a more specialized option if the sole goal is ensuring an empty file exists. Here `command` is used to illustrate `argv`/`creates`.

### 10.3. Verification and Execution

From the project root:

```bash
# View groups and target hosts.
ansible-inventory -i inventories/dev/hosts.yml --graph

# Syntax check.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/prepare.yml --syntax-check

# Preview targeted hosts.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/prepare.yml --list-hosts

# Simulate on one machine.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/prepare.yml --limit app-dev-01 --check --diff

# Execute on test host.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/prepare.yml --limit app-dev-01

# Re-run to observe command skipped once marker exists.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/prepare.yml --limit app-dev-01
```

On the first run, `touch` reports `changed` and the marker appears. On the second run, `creates` sees the marker exists and skips the command. `file` manages the directory declaratively; `stat`/`assert` confirm the marker. If someone deletes the marker while the directory remains, the command runs again. That reflects the marker's contract, not confirmation that the whole application is ready.

### 10.4. Controlled Expansion

After verifying the first host:

```bash
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/prepare.yml --limit app
```

For production, use a separate production inventory, inspect `--list-hosts`, restrict to a canary or small group, and verify postconditions. A marker never replaces health checks or functional verification.

## 11. Operating System Compatibility and Security

Executables such as `/usr/bin/uname`, `/usr/bin/test`, `/usr/bin/stat`, or `/usr/bin/touch` may live at different paths depending on the distribution or image. GNU `stat` options on Linux differ from BSD/macOS. Verify paths and flags on the real OS, or prefer more portable Ansible modules.

Do not assume Linux commands work on Windows. For Windows, consider `ansible.windows.win_command`, `win_shell`, or dedicated Windows modules; connection and runtime mechanics differ from the SSH/Linux examples here.

`argv` avoids shell metacharacter interpretation, yet does not eliminate risks in the target binary itself. Validate input variables, constrain paths, use `--` end-of-options where supported, and never concatenate untrusted data into command strings.

Never pass tokens or passwords in `argv`: argument lists can be visible via process inspection or logs. Nor is `stdin` automatically safe if the program logs its input. Use Vault/secret managers, minimal `become` rights, restricted output, and protected logs. Environment variables can be set via the task `environment` keyword:

```yaml
- name: Invoke tool with non-sensitive environment variable
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - status
  environment:
    APP_ENV: staging
  changed_when: false
```

This environment variable is set for the process on the managed node. Do not use this mechanism for secrets if the process or tool might leak environment values.

## 12. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Executable not found | Binary not installed or wrong path | Check package, `PATH`, and path on host |
| Argument with spaces split | Command string concatenated/quoted poorly | Switch to `argv`, one list element per argument |
| Pipeline does not run | `command` does not run via shell | Use a dedicated module or `shell` when pipes are required |
| `> file` does not create file | No shell handles redirection | Use `copy`/`template` or intentional `shell` |
| Command runs on every execution | Missing guard, state, or `changed` semantics | Use dedicated module, `creates`/`removes`, or accurate `changed_when` |
| Task skipped unexpectedly | `creates` path exists or `removes` path missing | Inspect path/glob on managed node |
| Marker exists yet state is broken | Guard checks existence only | Add checksums, validators, or application checks |
| Non-zero exit code | Program errored or returned status code | Inspect `rc`/`stdout`/`stderr`, handle per tool documentation |
| Check mode skips task | Missing `creates`/`removes` or insufficient data to predict | Understand simulation limits; run real test in staging |
| `chdir` fails | Directory missing or lacks permissions | Create and verify directory beforehand |
| Runs on Ubuntu but fails on RHEL/BSD | Paths or flags differ | Branch by facts or use portable modules |
| Secrets appear in logs | Secrets passed in `argv`/output | Use secret managers and restrict logging |

## 13. Self-Check Exercises

**Exercise 1 — `command` vs. `shell`.** Why does `command` not execute `echo hello > /tmp/hello.txt` the way a shell does? Rewrite it with `copy` or state a valid reason to use `shell`.

**Exercise 2 — `argv` and whitespace.** Write a task using `argv` to call `/usr/bin/cat` on `/var/lib/my app/state.json`. Explain why the path is a single list element.

**Exercise 3 — `creates`.** A release install command should only run when `/opt/myapp/.release-installed` does not exist. Write a task with `creates` and explain why the marker must only be written after installation succeeds.

**Exercise 4 — `removes`.** A temporary cleanup script should only run when `/var/tmp/myapp-build` exists. Write a task with `removes` and describe the risk if the path comes from unvalidated input.

**Exercise 5 — `register` and `rc`.** A command task has `failed_when: false` and returns `rc=2`. Why might the task still not be marked failed? Write an `assert` to stop subsequent steps on non-zero exit codes.

**Exercise 6 — check mode.** Why might `uname -r` without `creates`/`removes` be skipped during `--check`? What differs if the command has a `creates` marker?

**Exercise 7 — repeatability.** `creates` sees the marker exists and skips the command, yet the output file is corrupt. Propose ways to check checksums, versions, or validators.

**Exercise 8 — portability.** A `/usr/bin/stat --format` command works on Ubuntu but fails on BSD. How would you handle OS differences? Why might Ansible's `stat` module fit better?

**Reference hints:** (1) `command` does not invoke a shell so `>` is just an argument; use `copy` for static content. (2) the entire path with spaces is one `argv` element. (3) `creates` checks that the marker is absent; the script only writes it upon completion. (4) `removes` runs when the path exists; validate paths and constrain deletion scope. (5) `failed_when: false` disables default failure detection; `assert` checks `rc == 0`. (6) check mode skips commands with unknown side effects; a marker enables filesystem-based prediction without executing the binary. (7) verify content/checksums/application state, not existence alone. (8) branch on facts if an OS-specific binary is needed, or use a portable module.

## Summary

`ansible.builtin.command` is ideal when calling an existing binary on a managed node without needing shell string interpretation. `argv` passes the program and arguments as distinct elements; `creates` and `removes` gate execution on path existence; `chdir` sets the working directory; `register` alongside `changed_when`/`failed_when` interprets outcomes. These mechanisms aid repeatability but do not replace specialized modules or verifying content, versions, and application postconditions. Combined with accurate inventories, fact-based branching, pre-run checks, and scoped rollouts, `command` is a valuable supporting tool in multi-OS Ansible configuration management.
