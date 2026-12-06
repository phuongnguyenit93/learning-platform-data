# Distinguishing Dedicated Modules, `command`, `shell`, and `raw` in Ansible

## 1. One Task, Multiple Ways to Execute

Ansible manages multi-machine configuration using inventories, connections, playbooks, modules, variables, and Jinja2 templates. Beyond playbooks, operators can run **ad hoc commands** for quick checks or small tasks on selected hosts. A critical decision is choosing **which module** to run on the target machine.

For example, suppose you need to ensure Nginx is installed. You could run `apt-get install nginx` via `shell`, yet Ansible already provides `ansible.builtin.apt` to express the desired state of a package. Similarly, checking `uptime` usually only needs `command`; chaining multiple programs with a pipe may need `shell`; and a newly provisioned Linux host without Python may require `raw` during bootstrapping.

Four options to distinguish:

- **Dedicated module:** a module designed for a specific resource type or operation, such as `apt`, `dnf`, `package`, `service`, `file`, `user`, or `copy`.
- **`ansible.builtin.command`:** executes a program with arguments **without going through a shell** on the target machine.
- **`ansible.builtin.shell`:** executes a command string through a shell on the target machine, enabling pipes, redirects, shell operators, and shell expansions.
- **`ansible.builtin.raw`:** sends a command directly through the connection plugin without requiring Python on the managed node to run the task itself; typically used during initial machine provisioning or on systems unable to run Python modules.

Remember that **possible** does not mean **most appropriate**. Your choice directly impacts safe repeatability (*idempotence*), `changed` reporting, dry-run check mode, reusability, and command safety.

## 2. Ad Hoc Syntax and Scope of Impact

An ad hoc command typically looks like:

~~~bash
ansible -i inventory.ini 'web' \
  -m ansible.builtin.command \
  -a 'uptime'
~~~

Meaning:

| Component | Function |
|---|---|
| `ansible` | Runs an ad hoc task on matched hosts |
| `-i inventory.ini` | Selects the inventory containing hosts, groups, and connection variables |
| `'web'` | Host pattern: target machine set selected from the inventory |
| `-m ansible.builtin.command` | Selects the module to execute; use FQCN to avoid module name ambiguity |
| `-a 'uptime'` | Passes parameters or command string to the module |
| `--limit 'web01.example.internal'` | Further restricts the host set within the selected pattern |
| `-b` or `--become` | Requests privilege escalation for the task if needed and permitted |
| `--check` | Requests a simulated change preview; support depends on the module |
| `--diff` | Requests displaying differences if supported by the module |

Before operating on multiple machines, inspect the actual hosts that will be selected:

~~~bash
ansible -i inventory.ini 'web' \
  --limit 'web01.example.internal' \
  --list-hosts
~~~

**`--limit` only filters hosts selected by Ansible**. For modules calling external APIs or commands with external side effects, the real blast radius must still be evaluated separately. When running over SSH, also verify SSH host keys and connection account permissions according to governance procedures.

In the examples below, assume the inventory defines a `web` group, target hosts run Linux, and the control node has valid SSH access configured. Commands that modify system state should only be tested in authorized test environments against verified target hosts.

## 3. Quick Comparison Table

| Criterion | Dedicated Module | `command` | `shell` | `raw` |
|---|---|---|---|---|
| Purpose | Manage resources via semantically meaningful parameters | Run a single program with arguments | Run a command string using shell syntax | Send raw commands over the connection plugin |
| Uses shell on target? | Depends on module implementation; user does not compose shell strings | **No** | **Yes**, defaults to `/bin/sh` on POSIX systems | Typically executes via the SSH connection's shell |
| Pipes, redirects, `&&`, shell globs | Not passed as a single shell command string | Not interpreted by a shell | Interpreted by the shell | May work depending on the active shell/connection |
| Requires Python on Linux managed node? | Most Python modules do; depends on module | Yes, to run the `command` module | Yes, to run the `shell` module | **Not required for `raw` itself** |
| Idempotence | Generally built for state management, depending on module/params | Author must design it; `creates`/`removes` help in some cases | Author must design it; `creates`/`removes` help in some cases | Author must manage conditions manually |
| `changed` flag | Usually reflects whether the resource actually changed | Usually reports changed when run, unless overridden | Usually reports changed when run, unless overridden | Usually reports changed when run; must adjust manually if read-only |
| Check mode | Depends on module; many dedicated modules support it | **Partially supported** with `creates`/`removes` | **Partially supported** with `creates`/`removes` | No check mode support via standard module mechanism |
| Long-term maintainability | Usually the first choice for configuration management | Good for reads, checks, or commands lacking a dedicated module | When shell syntax is strictly required | Bootstrapping and minimal system diagnostics |

Do not assume dedicated modules are 100% risk-free, or that every `command`/`shell` invocation changes system state. Actual behavior depends on the selected task, arguments, and how the author defines change conditions.

## 4. Prefer Dedicated Modules When Desired State Can Be Expressed

### 4.1. Installing Packages

On Ubuntu/Debian hosts, use the `apt` module:

~~~bash
ansible -i inventory.ini 'web' \
  -m ansible.builtin.apt \
  -a 'name=nginx state=present' \
  --become
~~~

Here, `state=present` expresses the goal **Nginx must be installed**. When re-run on a system that already satisfies this, the module normally skips reinstalling the package and can return `changed=false`. This example assumes the control account can escalate to root and the target host has a working package manager.

Compare that with:

~~~bash
ansible -i inventory.ini 'web' \
  -m ansible.builtin.shell \
  -a 'apt-get install -y nginx' \
  --become
~~~

`apt-get` itself may avoid reinstalling the package, but **the `shell` module has no concept of the goal "package is present"**; it typically reports the task as changed whenever the command succeeds. Dedicated modules provide clearer state checks and meaningful result reporting.

For multi-distribution environments, consider `ansible.builtin.package` for generic package management, or pick `dnf`/`apt` when package-manager-specific features are needed. No single package installation command works across all operating systems.

### 4.2. Ensuring a Service Is Running

~~~bash
ansible -i inventory.ini 'web' \
  -m ansible.builtin.service \
  -a 'name=nginx state=started enabled=yes' \
  --become
~~~

`state=started` declares that the service should be running, while `enabled=yes` ensures it starts on boot if supported by the service manager. This declaration is clearer than invoking `systemctl start nginx` through a shell everywhere, and avoids tying directly to a single init command.

### 4.3. Managing Files and Permissions

~~~bash
ansible -i inventory.ini 'web' \
  -m ansible.builtin.file \
  -a 'path=/opt/myapp state=directory owner=root group=root mode=0755' \
  --become
~~~

The `file` module ensures the directory exists with the right ownership and permissions. For configuration file contents, using `copy` or `template` in a playbook is much better than appending lines with `echo ... >> file`. Appending commands can create duplicate entries when re-run, whereas dedicated modules compare state and update only when needed.

**Selection principle:** If the requirement is "ensure package/file/user/service is in state X," look for a module that describes that state first. Modules generally offer better verification, change reporting, and reusability than hand-crafted shell commands.

## 5. `ansible.builtin.command`: Running Programs Without a Shell

`command` executes a program directly with its arguments. It fits commands like `uptime`, `id`, `uname`, or administrative CLIs with clear flags that do not need shell syntax.

~~~bash
ansible -i inventory.ini 'web' \
  -m ansible.builtin.command \
  -a 'uname -r'
~~~

Another example:

~~~bash
ansible -i inventory.ini 'web' \
  -m ansible.builtin.command \
  -a 'id -un' \
  --limit web01.example.internal
~~~

### 5.1. Syntax That Does Not Work Like Typing into Bash

Because it bypasses the shell, `command` **does not process shell operators**:

| String Passed to `command` | Common Author Misconception | Reality |
|---|---|---|
| `cat /var/log/app.log \| tail -n 10` | Pipes between two programs | `\|` and trailing tokens do not form a shell pipeline |
| `echo hello > /tmp/out.txt` | Output gets redirected to a file | `>` is not used by a shell to write a file |
| `touch /tmp/a && touch /tmp/b` | Both commands run sequentially | `&&` is not interpreted as a shell operator |
| `ls /var/log/*.log` | Wildcard expands via shell | Shell globbing does not occur this way |

**Do not pass a pipeline to `command` and conclude that SSH or Ansible is broken**. If your goal is to read a file, run a specialized tool, or declare state, choose an approach without pipelines whenever possible. If shell syntax is genuinely required, switch to `shell` and sanitize inputs.

### 5.2. Using `argv` in Playbooks for Unambiguous Arguments

When arguments contain spaces or special characters, `argv` avoids the ambiguity of free-form strings:

~~~yaml
---
- name: Inspect file with command
  hosts: web
  gather_facts: false
  tasks:
    - name: Read config file info
      ansible.builtin.command:
        argv:
          - /usr/bin/stat
          - --format=%n (%s bytes)
          - /etc/nginx/nginx.conf
      register: file_stat
      changed_when: false

    - name: Display output
      ansible.builtin.debug:
        var: file_stat.stdout
~~~

In this example, `--format=%n (%s bytes)` is preserved as **a single argument**. `changed_when: false` is appropriate because `stat` only reads information; if the binary fails, the task still errors unless the author explicitly overrides failure conditions.

### 5.3. Idempotence with `command` Is Not Automatic

If you run an initialization tool with side effects multiple times, each run may repeat the operation. In playbooks, two parameters are often helpful:

- `creates`: skips the command if a path (or matching glob) **already exists**.
- `removes`: runs the command only if a path (or matching glob) **currently exists**.

Example:

~~~yaml
- name: Initialize application once
  ansible.builtin.command:
    argv:
      - /usr/local/bin/app-init
      - --output
      - /var/lib/myapp/initialized
    creates: /var/lib/myapp/initialized
~~~

This example assumes `app-init` exists and **actually creates** `/var/lib/myapp/initialized` upon success. If the tool does not create this file, `creates` cannot prevent re-execution. The command and path are illustrative only, not built-in Ansible tools.

## 6. `ansible.builtin.shell`: When Shell Syntax Is Truly Needed

The `shell` module runs a command string inside the managed node's shell (typically `/bin/sh` on POSIX systems). It fits pipelines, redirects, environment variables, or shell features that a single program cannot handle alone.

Example checking recent Nginx log lines:

~~~bash
ansible -i inventory.ini 'web' \
  -m ansible.builtin.shell \
  -a 'journalctl -u nginx --no-pager -n 100 | tail -n 20' \
  --limit web01.example.internal
~~~

Here `|` genuinely creates a pipeline. The example assumes the target machine uses systemd/journald and the SSH account has permission to read those logs. If you only need the latest 20 lines, `journalctl -n 20` can be run directly via `command` without needing a shell.

### 6.1. Two Common Risks

**Risk 1 — Re-running and reporting changed:** `shell` cannot distinguish read-only commands from state-changing ones on its own. Playbook definitions should reflect the true intent:

~~~yaml
- name: Read disk usage info
  ansible.builtin.shell: "df -h / | tail -n 1"
  register: disk_usage
  changed_when: false
~~~

`changed_when: false` **only adjusts Ansible's reporting**; it does not stop a command from modifying data. Use it only when you are certain the task is read-only.

**Risk 2 — Shell injection:** If you construct a shell string from variables holding untrusted data, characters like quotes or shell operators can be interpreted as unintended commands. When variables must be interpolated into shell commands, apply the `quote` filter matching the target shell:

~~~yaml
- name: Search for fixed text string in log
  ansible.builtin.shell: >-
    grep -F -- {{ search_text | quote }} {{ log_file | quote }}
  register: grep_result
  changed_when: false
~~~

This example only applies when `search_text` and `log_file` are validated and the environment uses a POSIX shell. `grep` exits with code 1 when no match is found, which Ansible treats as a failure by default; configure `failed_when` based on business rules if "no matches" is acceptable. Quoting reduces shell syntax injection risk, but does not replace access control and input validation.

If shell syntax is unnecessary, `command` with `argv` provides cleaner argument control.

### 6.2. When Pipelines Mask Failures in Earlier Commands

In many POSIX shells, a pipeline's exit code defaults to the status of the last command. For example:

~~~bash
false | cat
~~~

can return success because `cat` succeeds, even though `false` failed first. When you need to catch failures in any stage, a shell supporting `pipefail` like Bash can be chosen explicitly in a playbook:

~~~yaml
- name: Run pipeline check with Bash
  ansible.builtin.shell: |
    set -o pipefail
    journalctl -u nginx --no-pager -n 100 | tail -n 20
  args:
    executable: /bin/bash
  changed_when: false
~~~

This requires `/bin/bash` to exist on the target machine; never assume `/bin/sh` supports `pipefail`. When a single program suffices, prefer running it directly with `command` to minimize shell dependencies.

## 7. `ansible.builtin.raw`: Bootstrapping Machines Without Python

Many Ansible modules require Python on the managed node to unpack and execute module code. `raw` is one way to run commands **without requiring Python on the target machine** for that task. It is useful when preparing fresh systems or minimal environments.

Example checking for Python over SSH:

~~~bash
ansible -i inventory.ini 'bootstrap' \
  -m ansible.builtin.raw \
  -a 'command -v python3 || echo python3_missing'
~~~

This command relies on the shell and utilities available on the managed node. `raw` **is not inherently safer than `shell`**: it can still execute dangerous operations, depends on the shell/connection, and requires verifying permissions, command sources, and target hosts.

Assuming an Ubuntu/Debian machine where the administrator is authorized to install Python, an illustrative bootstrap command is:

~~~bash
ansible -i inventory.ini 'bootstrap' \
  --limit 'bootstrap01.example.internal' \
  -b \
  -m ansible.builtin.raw \
  -a 'apt-get update && apt-get install -y python3'
~~~

The command above **modifies the system**; it is not a read-only probe. Run it only after confirming the host, OS version, package manager, privilege escalation rights, and deployment plan. Non-APT distributions require different installation methods.

Once Python is ready, verify module execution:

~~~bash
ansible -i inventory.ini 'bootstrap' \
  --limit 'bootstrap01.example.internal' \
  -m ansible.builtin.ping
~~~

`ansible.builtin.ping` tests Ansible module execution, **not ICMP ping**. If connection works but `ping` fails, the cause may be Python, the interpreter setting, or the execution environment—not necessarily the network.

Key characteristics to remember:

- `raw` does not need Python to execute the command itself, but the operator still needs working connectivity and a compatible shell/command processor on the target.
- `raw` lacks rich state parameters like package/file management modules.
- `raw` does not provide reliable `--check` previews like dedicated modules that support check mode.
- For read-only tasks in playbooks, you can set `changed_when: false` to reflect true behavior; **do not** use this to hide a task that actually modifies state.
- Once bootstrapping is done, switch back to dedicated modules or `command`/`shell` where justified.

## 8. The Four Approaches Through the Lens of Idempotence and Check Mode

**Idempotence** means re-applying the same goal produces no further unnecessary changes once the system is already in the desired state. Distinguish between the properties of an **OS command** and Ansible's ability to **detect/report changes**.

Examples:

| Requirement | Appropriate Choice | Why |
|---|---|---|
| Ensure Nginx is installed | `apt` or `package` | Describes package state |
| Ensure Nginx is running | `service` / `systemd_service` | Describes service state |
| Read kernel version | `command: uname -r` | Single program, no shell needed |
| Process a log pipeline | `shell` when no simpler tool exists | Needs pipeline operator |
| Install Python on a host unable to run Python modules | `raw` | Minimal environment bootstrap |
| Create a directory with proper permissions | `file` | Existence, owner, group, and mode state |

### 8.1. `--check` Does Not Mean Every Module Can Simulate Changes

Example before changing a package:

~~~bash
ansible -i inventory.ini 'web' \
  -m ansible.builtin.apt \
  -a 'name=nginx state=present' \
  -b --check
~~~

Many dedicated modules, including `apt` under suitable environment conditions, support check mode to estimate changes. However, check output does not guarantee the environment remains identical during a real run, and certain tasks or options have limitations.

For `command` and `shell`, Ansible can **partially predict** outcomes via `creates`/`removes`. Without those conditions, tasks are normally skipped in check mode. `raw` has no check mode mechanism to simulate commands like a state module; do not mistake its silence in a dry run for proof that a bootstrap command is safe.

### 8.2. Adjusting Change Reporting in Playbooks

A read-only task:

~~~yaml
- name: Check connection user
  ansible.builtin.command: id -un
  register: user_output
  changed_when: false
~~~

A task that marks changes based on tool output:

~~~yaml
- name: Run tool with specific output
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - reconcile
  register: reconcile_result
  changed_when: "'updated' in reconcile_result.stdout"
~~~

This example assumes `myappctl reconcile` exists and prints `updated` **only when it genuinely modifies a resource**. If the output criterion is unreliable, do not use it to mask real state. Whenever a command can cause changes, evaluate the safe repeatability of the **program itself**, not just `changed_when`.

## 9. From Ad Hoc to Playbooks, Roles, and Collections

Ad hoc commands are handy for quick checks, but when a sequence of commands must be applied repeatedly across hosts, moving it into a playbook improves ordering, error handling, variables, and state control.

Example combining dedicated modules and `command`:

~~~yaml
---
- name: Ensure Nginx is running and check version
  hosts: web
  become: true
  tasks:
    - name: Install Nginx
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Start Nginx service
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

    - name: Check Nginx version
      ansible.builtin.command:
        argv:
          - nginx
          - -v
      register: nginx_version
      changed_when: false

    - name: Display version message
      ansible.builtin.debug:
        var: nginx_version.stderr
~~~

`nginx -v` typically writes version info to stderr, so the example prints `nginx_version.stderr`. The playbook assumes targets support the relevant package/service managers, have compatible Python, and allow privilege escalation. If checking the version does not require elevated privileges, you can set `become: false` on that specific task to enforce least privilege.

As playbooks grow, they can be structured into **roles**; **collections** package reusable modules, plugins, and roles. Variables and Jinja2 templates customize configs per host/group. Secrets must be protected with Ansible Vault or an appropriate secret manager; never embed passwords directly in `shell` strings or ad hoc commands where they leak into shell history or logs.

### Choosing a Module Based on State Control

A practical decision flow:

~~~mermaid
flowchart TD
    A["Need to execute a task on managed node"] --> B{"Is there a dedicated module<br/>that describes the exact goal?"}
    B -->|"Yes"| C["Prefer dedicated module"]
    B -->|"No"| D{"Is target ready<br/>to run Python modules?"}
    D -->|"No"| E["Use raw for bootstrapping<br/>and checking prerequisites"]
    D -->|"Yes"| F{"Need pipes, redirects,<br/>or shell syntax?"}
    F -->|"No"| G["Use command<br/>prefer argv when appropriate"]
    F -->|"Yes"| H["Use shell<br/>quote input data"]
    C --> I["Verify scope, privileges,<br/>changed, and check mode"]
    E --> I
    G --> I
    H --> I
~~~

This flowchart is a general rule of thumb, not a substitute for reviewing module documentation and platform specifics.

## 10. Safety When Running Ad Hoc Commands Across Multiple Machines

Because ad hoc commands are fast to type, it is also easy to target the wrong hosts or privileges. Before applying broad changes:

1. **Inspect the target list:** run `--list-hosts` with the exact inventory and pattern planned.
2. **Limit scope:** test on a staging/canary host with `--limit` before expanding.
3. **Check connectivity:** use `ansible.builtin.ping` when Python is present, or `raw` purposefully to diagnose minimal environments.
4. **Prefer state modules:** when a dedicated module exists for the job, pick it for cleaner change evaluation.
5. **Preview when supported:** use `--check`, `--diff` and read the meaning of the results; do not assume every task was simulated.
6. **Apply least privilege:** only pass `--become`/`become: true` to tasks that need it.
7. **Protect sensitive data:** keep secrets out of CLI arguments, output, and terminal history; consider `no_log` and secret management in playbooks.
8. **Track per-host results:** distinguish `ok`, `changed`, `failed`, and `unreachable`, and investigate failures before proceeding.

**Two-step verification example** before ensuring a package is installed:

~~~bash
ansible -i inventory.ini 'web' \
  --limit 'web01.example.internal' --list-hosts

ansible -i inventory.ini 'web' \
  --limit 'web01.example.internal' \
  -m ansible.builtin.apt \
  -a 'name=nginx state=present' \
  -b --check
~~~

In production environments, inspect dry-run results carefully before running real changes; check mode does not grant change authorization and is not an absolute guarantee of correctness.

## 11. Common Errors and Root-Cause Identification

| Symptom | Common Cause | Resolution |
|---|---|---|
| Using `command` with `\|`, `>`, or `&&` fails to behave as expected | `command` does not run through a shell | Run the program directly, or use `shell` when shell syntax is truly needed |
| Using `shell` produces `Syntax error` | Default shell may be `/bin/sh`, syntax written for Bash | Rewrite in POSIX shell or set `executable: /bin/bash` if Bash is installed |
| `command`/`shell` reports `changed` despite being read-only | Module cannot infer read-only intent | Set `changed_when: false` in a playbook when truly read-only |
| Re-running an initialization command creates duplicate data | Command is not idempotent | Prefer a dedicated module or use guards like `creates` where appropriate |
| Running `command`/`shell` fails with Python error | Python/interpreter on managed node is missing or broken | Check interpreter, bootstrap with `raw` or proper provisioning |
| `--check` skips `command`/`shell` tasks | Missing `creates`/`removes` for prediction | Consider expressing with a state module or designing dedicated checks |
| `raw` works but Ansible `ping` fails | Connection works, but Python or module runtime environment is missing | Install/configure compatible Python and re-test |
| Command with `-b` is rejected | Account lacks sudo rights or requires a password | Check sudo policy; use `--ask-become-pass` if permitted |
| Command exits with unexpected error code | Target binary errored or received bad arguments | Inspect `stdout`/`stderr`/`rc`; if a non-zero code is valid, configure `failed_when` explicitly |
| No hosts processed | Wrong inventory, pattern, or overly narrow `--limit` | Check `ansible-inventory --graph` and `--list-hosts` |

Note: use `-vvv` for diagnostics only when authorized and mindful of log contents. High verbosity can expose connection details or application data; never post outputs containing secrets on public channels.

## 12. Applied Exercises

Suppose an inventory has a `web` group with 10 Linux machines, where several new machines only have SSH and no Python installed yet. Determine the appropriate module:

1. Ensure `/opt/app` exists and is owned by user `deploy`, group `deploy` with mode `0755`. Which module and why?
2. Read the kernel version on a host that already has Python, no pipes needed. Choose `command` or `shell`?
3. View the last 20 lines of output after filtering through multiple programs, with no single-binary equivalent. Which module? State one pipeline risk.
4. A newly created machine accepts SSH, but the `ping` module fails due to missing Python. What is the initial bootstrap approach?
5. A playbook task running `id -un` always reports `changed`. How should you adjust status reporting?
6. Why cannot `--check` be treated as complete proof of safety for arbitrary `raw` or `shell` commands?
7. When the goal is "Nginx must be installed and running," why are `apt`/`service` usually better than shell calls to `apt-get` and `systemctl`?
8. Given a value from a variable, why is `command` with `argv` usually safer to control than string-interpolating into `shell`? If `shell` is unavoidable, what must you watch out for?

**Suggested Answers:**

1. `ansible.builtin.file`, because it directly declares directory state and permissions.
2. `ansible.builtin.command`, because it executes a single program without needing a shell.
3. `ansible.builtin.shell`; pipelines can mask errors in earlier commands if exit codes are unchecked, and unquoted variables risk shell injection.
4. Verify connectivity/privileges, then use `ansible.builtin.raw` purposefully to install Python per OS; afterwards verify with `ansible.builtin.ping`.
5. Set `changed_when: false` if the command is strictly read-only; failure conditions must still be preserved accurately.
6. Check mode depends on the module and does not simulate arbitrary raw commands; you must evaluate actual impact and target controls.
7. Dedicated modules express desired state, verify existing state, and report changes accurately in far more scenarios.
8. `argv` passes arguments directly without shell interpretation; with `shell`, you must quote/validate inputs, restrict privileges, and avoid logging secrets.

**Key takeaway:** Start by asking "What is the desired state of this resource?" If a dedicated module exists to express that state, prefer it. Choose `command` for a single program without shell syntax, `shell` for genuine shell requirements, and `raw` when bootstrapping systems not yet ready to run Python modules.
