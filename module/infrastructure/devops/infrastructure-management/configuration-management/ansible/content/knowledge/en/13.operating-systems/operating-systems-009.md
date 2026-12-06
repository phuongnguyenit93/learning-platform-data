# Use `shell` Only When Shell Mechanisms Are Needed and Input Data Is Controlled

In OS automation with Ansible, many tasks can be performed using specialized modules such as `package`, `service`, `file`, `user`, or `copy`. When you need to invoke an existing program on the target host, you can use `ansible.builtin.command`. Only when the task genuinely requires shell features—such as pipes, redirection, shell-syntax environment variables, globbing, or command chaining—should you consider `ansible.builtin.shell`.

This distinction directly affects safety. A shell interprets the command string before executing it; if untrusted input is concatenated into the string, special characters can alter the command and lead to unintended execution. Therefore, the rule is: **prefer specialized modules first, then `command` with an argument list, and use `shell` only when there is a clear reason**.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish `command` from `shell` in how commands are processed on POSIX hosts.
- Choose specialized modules or `command`/`argv` before writing a shell command.
- Recognize shell metacharacters, command-injection risks, and how to quote data with Jinja2's `quote` filter.
- Use `stdin`, `chdir`, `executable`, `creates`, `removes`, `changed_when`, and `failed_when` appropriately.
- Understand idempotency and check mode limitations for arbitrary commands.
- Practice on localhost to observe differences without modifying the system.

## 1. Order of Precedence When Executing on the Operating System

Ansible provides many modules describing desired state. Choose in this priority order:

1. **Specialized modules:** use `ansible.builtin.package` for packages, `service` for services, `file` for files/directories, and `user` for accounts. These modules understand desired state and generally support idempotency better.
2. **`ansible.builtin.command`:** use when calling a specific program without needing shell expression interpretation.
3. **`ansible.builtin.shell`:** use only when the task needs shell syntax or features.

| Need | Appropriate choice | Why |
| --- | --- | --- |
| Ensure package `nginx` is installed | `ansible.builtin.package` | Manages package state declaratively instead of hand-writing distro install commands. |
| Ensure a service is running | `ansible.builtin.service` | Declares desired service state. |
| Create directory and set mode | `ansible.builtin.file` | Manages file attributes directly. |
| Run `id -un` or `uname -s` | `ansible.builtin.command` | Simply runs a program with explicit arguments. |
| Run `printf ... \| grep ...` | `ansible.builtin.shell` | Requires a pipe handled by the shell. |
| Redirect output `>` or use command substitution | Consider a specialized module; otherwise `shell` | These are shell syntax features. |

Example managing a service:

```yaml
- name: Ensure nginx is running
  ansible.builtin.service:
    name: nginx
    state: started
  become: true
```

This play declares the desired service state. There is no need to run `systemctl start nginx` via `shell` for the same goal. The `service` module works with supported init systems and reports changes based on actual state.

## 2. Differences Between `command` and `shell`

### 2.1. `command`: Runs a Program Without Shell Interpretation

`ansible.builtin.command` executes a program on the target machine, passing arguments directly. The module does not invoke a shell to interpret pipes, redirection, command substitution, or globbing.

```yaml
- name: Check kernel on target host
  ansible.builtin.command:
    argv:
      - uname
      - -r
  register: kernel_version
  changed_when: false

- name: Print kernel version
  ansible.builtin.debug:
    msg: "{{ kernel_version.stdout }}"
```

`argv` is a list of arguments. This example passes `-r` as an argument to `uname` without needing a shell to split a string. This is the preferred approach whenever dynamic input is passed to a command.

### 2.2. `shell`: Used When Shell Syntax Interpretation Is Needed

`ansible.builtin.shell` runs a command string through a shell on the target host, defaulting typically to `/bin/sh`. Thus pipes, redirects, variable expansion, command substitution, and glob patterns are interpreted by the shell:

```yaml
- name: Count lines of log files using pipe
  ansible.builtin.shell: "find /var/log -type f -name '*.log' | wc -l"
  register: log_file_count
  changed_when: false
```

The reason for using `shell` here is piping `find` output into `wc`. However, if a specialized module or a binary accepting arguments directly can achieve the same goal, evaluate that option first.

### 2.3. Quick Comparison

| Characteristic | `command` | `shell` |
| --- | --- | --- |
| Shell interpretation | No | Yes |
| Pipe `\|` | Not treated as a pipe | Yes |
| Redirect `>`, `2>` | No | Yes |
| Variable expansion | Not shell-expanded | Yes |
| Command substitution | No | Yes |
| Globbing `*.log` | Not shell-expanded | Yes |
| Argument style | Prefer `argv` or `cmd` | Command string, optionally via `cmd` |
| Command-injection risk from string concatenation | Lower when using `argv` properly | Higher because shell parses the string |
| Idempotency | Not automatic for arbitrary commands | Not automatic for arbitrary shell strings |

**This does not mean `command` is automatically safe for all inputs.** If arguments are assembled poorly, the target program can still receive unexpected paths or flags. Still, bypassing shell interpretation eliminates an important class of injection risks.

## 3. Prefer `argv` to Separate Program and Arguments

When using `command`, `argv` is clearer and avoids string-splitting quirks:

```yaml
- name: Inspect file by path
  ansible.builtin.command:
    argv:
      - stat
      - --format=%s
      - "{{ target_file }}"
  register: file_size
  changed_when: false
```

Here `target_file` is passed as **one distinct argument**, even if the path contains spaces. No manual shell quoting is needed.

With the string form `cmd`, the module has splitting rules and options such as `expand_argument_vars` in current versions. When passing complex data or guaranteeing exact argument boundaries, `argv` makes intent clearer. Check the documentation for your installed `ansible-core` version, as module parameters can vary across versions.

### 3.1. When Input Data Contains Spaces

Suppose `target_file` is `/var/tmp/report final.txt`:

```yaml
- name: Read metadata of file with spaces
  ansible.builtin.command:
    argv:
      - stat
      - "{{ target_file }}"
  changed_when: false
```

With `argv`, the path remains a single argument. Concatenating `stat {{ target_file }}` inside a shell string would split on whitespace, and shell metacharacters could alter command meaning.

### 3.2. Do Not Pass Unchecked Options from Untrusted Data

Even with `argv`, consider whether the target program treats a value beginning with `-` as an option flag. When passing paths that might start with `-`, include the program's end-of-options marker `--` where supported:

```yaml
- name: Pass path strictly as an argument
  ansible.builtin.command:
    argv:
      - rm
      - -f
      - --
      - "{{ target_file }}"
```

This example **can delete files** and solely illustrates preventing a filename from being parsed as an option; do not run it in a lab or live environment without strict scope checks. Prefer `file: state=absent` for declarative file deletion, and validate paths against an allowlist.

## 4. Shell Injection Risks and Input Validation

A shell takes a command string and parses special syntax characters such as:

| Character / construct | Meaning in shell |
| --- | --- |
| `;` | Command separator. |
| `&&`, `||` | Conditional command chaining by exit code. |
| `\|` | Pipes output to another program. |
| `>`, `>>`, `2>` | Redirects output or error streams. |
| `$VAR` | Expands environment variables. |
| `$(...)` | Executes subcommand and substitutes output. |
| `*`, `?`, `[...]` | Filename expansion patterns (globbing). |
| `'`, `"`, `\\` | Controls shell string quoting and escaping. |

If input data is a package name, username, or path coming from an API, inventory, extra vars, or external form, **never concatenate it directly into a shell string**:

```yaml
# DO NOT DO THIS: data can alter shell command structure.
- name: Search file by user-supplied text
  ansible.builtin.shell: "grep {{ search_text }} /var/log/app.log"
```

If `search_text` contains quotes, semicolons, or command substitution, the shell can execute unintended commands. This is an injection vulnerability even when the original goal is a read-only search.

### 4.1. Preferred Solution: Drop the Shell

If the binary accepts arguments directly, use `command.argv`:

```yaml
- name: Search text in log file without shell
  ansible.builtin.command:
    argv:
      - grep
      - -F
      - --
      - "{{ search_text }}"
      - /var/log/app.log
  register: grep_result
  changed_when: false
  failed_when: grep_result.rc not in [0, 1]
```

`grep -F` searches a literal string rather than a regular expression; `--` ends option parsing so a search term starting with a hyphen is not treated as an option. Exit code `0` means found, `1` means not found, and codes above `1` indicate errors. The `failed_when` condition illustrates accepting both valid business outcomes; check the target program's exact contract.

### 4.2. When `shell` Is Unavoidable, Use the `quote` Filter

Where no module or `command` equivalent exists, apply Jinja2's `quote` filter to **each individual data value placed in a shell word position**:

```yaml
- name: Search text with quoted input data
  ansible.builtin.shell: "grep -F -- {{ search_text | quote }} /var/log/app.log"
  register: grep_result
  changed_when: false
  failed_when: grep_result.rc not in [0, 1]
```

`quote` applies shell-style quoting so the value is passed as a single shell word rather than interpreted as syntax. Apply the filter to **data values**, never to quote an entire command string or construct arbitrary shell expressions.

**Quoting does not replace business validation.** Still verify paths stay inside allowed directories, enforce length and character constraints where needed, control file access permissions, and run with the lowest required privilege. Whenever possible, accept controlled allowlist choices instead of arbitrary strings.

### 4.3. Keep Untrusted Data Out of Shell Syntax Positions

Never let external data dictate the executable/interpreter name, script path to run, operators/pipes/redirects, or destination paths outside approved directories. If selecting an operation dynamically, map operation names to fixed commands controlled by the playbook; never accept raw shell strings from users or APIs and pass them straight to the module.

## 5. Key Parameters of `command` and `shell`

| Parameter | Module | Meaning |
| --- | --- | --- |
| `cmd` | Both | Command string to execute. |
| `argv` | `command` | Separate list of arguments, bypassing shell. |
| `chdir` | Both | Change to working directory before running. |
| `creates` | Both | Skip command if path already exists. |
| `removes` | Both | Run command only if path exists. |
| `stdin` | Both | Pass data into the command's standard input. |
| `stdin_add_newline` | Both | Whether to append a newline to `stdin`; defaults to `true`. |
| `strip_empty_ends` | Both | Strip trailing newlines from stdout/stderr; defaults to `true`. |
| `executable` | `shell` | Specify shell executable, e.g., `/bin/bash`. |
| `expand_argument_vars` | `command` | Expand environment variables in arguments per current version support; not full shell expansion. |
| `timeout` | Varies by module version | Execution timeout limit for the process. |

### 5.1. Use `chdir` Instead of Prepending `cd`

Avoid writing `cd /opt/app && ./check.sh` when you can declare:

```yaml
- name: Run check script inside application directory
  ansible.builtin.command:
    argv:
      - ./check.sh
    chdir: /opt/app
  register: check_result
  changed_when: false
```

`chdir` applies before execution. This pattern needs no shell just to change directories.

### 5.2. Use `stdin` Instead of Concatenating Data into Commands

If a program reads from standard input, supply it via `stdin`:

```yaml
- name: Send data to parser program
  ansible.builtin.command:
    argv:
      - /usr/local/bin/parse-config
      - --stdin
    stdin: "{{ config_text }}"
    stdin_add_newline: false
  register: parse_result
  changed_when: false
```

This prevents data content from becoming part of shell syntax. However, data may still appear in memory, logs, or output; for sensitive values, protect variables and set `no_log: true` appropriately.

### 5.3. When Another Shell Is Needed

`shell` defaults to `/bin/sh` on POSIX. If syntax genuinely requires Bash, declare it explicitly:

```yaml
- name: Use Bash for Bash-specific shell features
  ansible.builtin.shell:
    cmd: "set -o pipefail; printf '%s\\n' alpha beta | grep beta"
    executable: /bin/bash
  register: bash_result
  changed_when: false
```

Never assume `/bin/sh` is Bash. Features like `[[ ... ]]`, arrays, process substitution, or `pipefail` may fail on other shells. If Bash is required, confirm Bash is installed on the host and specify `executable` explicitly.

## 6. Controlling Idempotency and `changed` Status

Because `command` and `shell` execute arbitrary programs, Ansible **cannot automatically infer** whether a command altered system state. If every run executes a mutating command, the task reports `changed` every time or causes unintended repeated side effects.

### 6.1. Use `creates` and `removes` Where Appropriate

```yaml
- name: Create one-time marker
  ansible.builtin.command:
    argv:
      - touch
      - /var/lib/example/setup.done
    creates: /var/lib/example/setup.done
  become: true
```

If the marker file already exists, Ansible skips the command. This works for certain one-off scripts, though a marker reflects only file existence—not that the overall application state remains valid. Design meaningful markers and recovery workflows.

`removes` does the inverse: executes only when the path exists. Both parameters support guarding changes and improve check mode behavior within their declared scope.

### 6.2. Use `changed_when` for Read-Only Commands

```yaml
- name: Check kernel
  ansible.builtin.command:
    argv:
      - uname
      - -r
  register: kernel_info
  changed_when: false
```

Tasks that strictly read information should set `changed_when: false`. Never set `changed_when: false` on a mutating command just to make output look cleaner; reflect actual state changes accurately.

### 6.3. Use `failed_when` When Multiple Exit Codes Are Valid

Some programs use non-zero exit codes for normal business cases. For instance, `grep`: `0` found, `1` not found, `2` or higher indicates an error. Express this explicitly:

```yaml
- name: Check string in file
  ansible.builtin.command:
    argv:
      - grep
      - -F
      - --
      - READY
      - /var/tmp/status.txt
  register: ready_check
  changed_when: false
  failed_when: ready_check.rc not in [0, 1]
```

You can then use `when: ready_check.rc == 0` to drive subsequent tasks. Never suppress all non-zero exit codes: clearly distinguish "not found" from permission errors, read failures, or execution errors.

## 7. Check Mode Does Not Fully Simulate Arbitrary Commands

Both `ansible.builtin.command` and `ansible.builtin.shell` support check mode **partially**. Ansible can predict state when a task sets `creates` or `removes`; without them, arbitrary commands are usually skipped in check mode because Ansible cannot predict what running them would do.

Example:

```yaml
- name: Run initialization script if marker is absent
  ansible.builtin.command:
    argv:
      - /opt/app/bin/initialize
    creates: /var/lib/example/initialized
```

With `--check`, Ansible predicts whether a change is needed based on the marker. It **does not execute the script to prove** it will succeed or create the marker properly. If a later task depends on `stdout` from a command skipped in check mode, the registered variable will lack real-run output.

To preview impacts, combine:

```bash
ansible-playbook -i inventory/hosts.ini site.yml --syntax-check
ansible-playbook -i inventory/hosts.ini site.yml --list-hosts
ansible-playbook -i inventory/hosts.ini site.yml --check --diff
```

Do not treat check mode as a safety sandbox. For impactful `shell` tasks, test in a dedicated VM/container or staging environment and validate inputs before real execution.

## 8. Commands on Windows and Other Platforms

`ansible.builtin.command` and `ansible.builtin.shell` target POSIX hosts. When managing Windows, use appropriate Windows modules:

| Need on Windows | Common module |
| --- | --- |
| Run program with arguments | `ansible.windows.win_command` |
| Run commands via PowerShell | `ansible.windows.win_shell` |
| Manage Windows services | `ansible.windows.win_service` |
| Copy or manage files | `ansible.windows.win_copy`, `ansible.windows.win_file` |

For network appliances or specialized devices, prefer modules from the vendor's collection rather than forcing Linux shell commands. Always verify module compatibility with the managed node's OS and Python environment.

## 9. Localhost Practice Lab: Observing `command` and `shell`

This lab runs strictly on a **POSIX localhost**, using `printf`, `grep`, `id`, and `uname` to inspect output. It installs no packages, modifies no system files, and needs no root privileges.

### Step 1 — Create Playbook

```bash
mkdir -p ~/ansible-shell-lab
cd ~/ansible-shell-lab

cat > shell-choice.yml <<'EOF'
---
- name: Compare command and shell
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    sample_text: "Ansible automation"
  tasks:
    - name: Run command with argv
      ansible.builtin.command:
        argv:
          - printf
          - "%s"
          - "{{ sample_text }}"
      register: command_result
      changed_when: false

    - name: Run shell with pipe
      ansible.builtin.shell:
        cmd: "printf '%s\\n' alpha beta | grep -F -- beta"
      register: shell_result
      changed_when: false

    - name: Run command with stdin
      ansible.builtin.command:
        argv:
          - grep
          - -F
          - --
          - automation
        stdin: "{{ sample_text }}"
        stdin_add_newline: false
      register: stdin_result
      changed_when: false

    - name: Display results
      ansible.builtin.debug:
        msg:
          - "command stdout={{ command_result.stdout }}"
          - "shell stdout={{ shell_result.stdout }}"
          - "stdin stdout={{ stdin_result.stdout }}"
EOF
```

### Step 2 — Syntax Check and Run

```bash
ansible-playbook -i 'localhost,' shell-choice.yml --syntax-check
ansible-playbook -i 'localhost,' shell-choice.yml
```

Expected output:

- `command_result.stdout` is `Ansible automation`.
- `shell_result.stdout` is `beta`, because the shell connects `printf` output to `grep` via a pipe.
- `stdin_result.stdout` is `Ansible automation`, because data is fed into standard input.
- All three tasks are read-only with `changed_when: false`, so the recap reports zero changes.

### Step 3 — Observe Special Character Risk Without Executing a Payload

Replace `sample_text` with:

```text
alpha; printf INJECTION
```

Re-run the playbook. The `command` task using `argv` passes the entire string as a single argument; the fixed `shell` task in the lab does not interpolate `sample_text` so it never executes it. If someone wrote `shell: "printf '%s' {{ sample_text }}"`, the semicolon would be interpreted by the shell as a command separator. **Do not run that unquoted variant.**

Try updating the shell task to:

```yaml
- name: Pass data into a quoted shell word
  ansible.builtin.shell: "printf '%s' {{ sample_text | quote }}"
  register: safe_shell_result
  changed_when: false
```

Now the string is quoted as a single shell word and passed to `printf` as literal data. Once verified, revert to the original example or conclude the lab.

### Step 4 — Check Mode Differences

```bash
ansible-playbook -i 'localhost,' shell-choice.yml --check
```

`command`/`shell` tasks lacking `creates` or `removes` may be skipped in check mode; subsequent `debug` tasks must not assume registered variables contain `stdout` as in a real run. This demonstrates why check mode does not simulate all arbitrary commands.

## 10. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Pipe does not work in `command` | `command` does not use a shell to interpret `\|`. | Use an appropriate module or `shell` if a pipe is genuinely needed. |
| `*.log` does not expand | `command` does not perform shell globbing. | Pass explicit paths, use a file-finding module, or `shell` with validated inputs. |
| Path with spaces gets split | Concatenated command string instead of passing separate arguments. | Use `command.argv`; if `shell` is truly needed, `quote` each value. |
| Command runs extra unintended code | Unquoted data concatenated into shell command contained metacharacters. | Drop `shell`, use `argv` or the `quote` filter; validate inputs and limit privileges. |
| `changed` always true on read-only tasks | Arbitrary commands do not self-report state changes. | Use dedicated read modules or `changed_when: false` for strictly read-only tasks. |
| Command re-runs and mutates repeatedly | Missing idempotency guard. | Prefer specialized modules, or use `creates`/`removes` with meaningful markers. |
| Check mode skips task | Command cannot predict changes or module supports check mode only partially. | Test in staging; declare `creates`/`removes` if appropriate; never force side-effect tasks in check mode. |
| `/bin/bash: not found` | Bash not installed on managed node or wrong path. | Check executable; use available shell or deploy dependency per procedure. |
| Exit code `1` fails play even when `grep` merely found no match | Business meaning of exit codes not defined. | Use `failed_when` accepting only explicitly defined valid codes, never ignore all errors. |
| Output variable lacks `stdout` in check mode | Prior task skipped so it produced no real-run output. | Check skipped state, structure dependencies properly, or test real run in staging. |
| Command works on Linux but fails on Windows | Wrong module or shell syntax for platform. | Use `win_command`/`win_shell` and appropriate PowerShell. |
| Sensitive data appears in logs | Output or parameters contain tokens, passwords, or internal metadata. | Keep secrets out of commands, use Vault, `no_log`, and restrict log access. |

## 11. Checklist Before Using `shell` on Real Hosts

1. Have you checked whether a specialized module manages this state?
2. Can the command run via `command.argv` without a shell?
3. If a shell is required, what specific feature is needed (pipe, redirect, expansion, shell builtin)?
4. Is every dynamic data value properly `quote`d in position and validated against business rules?
5. Does the program support `--` to terminate options, and are paths constrained to allowed locations?
6. Have you used `chdir`, `stdin`, `creates`, and `removes` instead of concatenating shell syntax where possible?
7. Have you accurately described task semantics with `changed_when` and `failed_when`?
8. Have you verified side effects, execution privileges, and check mode limits in staging?
9. Do commands or outputs contain tokens/passwords requiring `no_log: true` or Ansible Vault?
10. Have you verified the exact inventory and host list before running across multiple hosts?

## 12. Self-Check Questions

1. What is the fundamental difference between `command` and `shell`?
2. Why should you use `argv` when arguments may contain whitespace?
3. If a command requires a pipe, which option fits, and could a specialized module replace it?
4. How does Jinja2's `quote` filter help when dynamic strings must enter a shell command?
5. Why does quoting not replace path validation or least-privilege controls?
6. How do `creates` and `removes` assist with idempotency and check mode?
7. Is `changed_when: false` appropriate for a command that installs packages?
8. Why should subsequent tasks not always assume `register.stdout` exists during check mode?
9. When Bash-specific syntax is required, how should you declare it and what must you verify?
10. When managing Windows, which modules replace POSIX `shell`?

**Answer hints:** (1) `command` does not interpret shell syntax, `shell` does; (2) preserves each argument boundary; (3) use `shell` if no specialized alternative exists; (4) quotes data as a single shell word; (5) quoting only protects string parsing, not permissions or business validity; (6) provides conditions to skip/run the command; (7) no, if the command actually mutates state; (8) `command`/`shell` may be skipped in check mode; (9) specify `executable: /bin/bash` and ensure Bash is installed; (10) `ansible.windows.win_command`/`win_shell`.

## References

- [Ansible — `ansible.builtin.command` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html)
- [Ansible — `ansible.builtin.shell` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/shell_module.html)
- [Ansible — Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — Windows modules](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/index.html)
