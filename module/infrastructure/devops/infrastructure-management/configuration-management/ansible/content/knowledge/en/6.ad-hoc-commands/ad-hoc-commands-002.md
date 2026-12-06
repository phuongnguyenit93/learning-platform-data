# Passing Module Arguments and Reading Per-Host Results

In Ansible, an **ad hoc command** lets you select one or more machines from the inventory and invoke a module directly without creating a playbook. It is a fast way to check connectivity, read system information, verify configuration, or make a small controlled change. The two skills that determine whether you can use this tool effectively are **passing module arguments properly** and **reading per-host results accurately**.

This lesson is part of the **Ad Hoc Commands** chapter in the Ansible infrastructure configuration automation module. The knowledge of inventory, SSH, modules, and execution output here carries over directly to writing playbooks, applying roles, managing secrets with Vault, dry-running changes, and operating multiple machines consistently.

**After this lesson, you will be able to:** parse `ansible` syntax, select the right module and argument format; interpret `SUCCESS`, `CHANGED`, `FAILED`, and `UNREACHABLE` statuses; limit execution scope, diagnose failures, and decide when work should move into a playbook.

## 1. How Does an Ad Hoc Command Work?

An ad hoc `ansible` command takes the form:

```bash
ansible -i <inventory> <host-pattern> -m <module> -a '<module-arguments>' [options]
```

Example:

```bash
ansible -i inventory.ini web -m ansible.builtin.command -a 'uname -s'
```

Read the command from left to right:

| Component | Function | Example |
| --- | --- | --- |
| `ansible` | Tool to execute ad hoc tasks on selected hosts | `ansible` |
| `-i`, `--inventory` | Specify the inventory source | `-i inventory.ini` |
| `<host-pattern>` | Select hosts or groups **by inventory name**, not matched against `ansible_host` | `web`, `web01`, `all` |
| `-m`, `--module-name` | Module to execute; prefer FQCN | `-m ansible.builtin.command` |
| `-a`, `--args` | Argument string passed to the **module** | `-a 'uname -s'` |
| Other options | Limit hosts, SSH user, privilege escalation, check mode, verbosity | `--limit web01`, `--check`, `-v` |

In the example, Ansible retrieves hosts belonging to the `web` group from the inventory, connects using the configured plugin and credentials, and executes `ansible.builtin.command` with the argument `uname -s`.

For modules that take no arguments, you can omit `-a` altogether:

```bash
ansible -i inventory.ini web -m ansible.builtin.ping
```

`ansible.builtin.ping` verifies that Ansible can connect and execute a module on a Linux host (typically requiring a compatible Python on the target machine). **It does not send ICMP packets like the OS `ping` utility.**

### 1.1. Comparing Ad Hoc Commands with Playbooks

| Ad Hoc Command | Playbook |
| --- | --- |
| A single module call against selected hosts, suited for quick checks | Structured with multiple plays and tasks, suited for repeatable configuration workflows |
| Arguments are mostly supplied on the command line | Arguments are defined in YAML, easy to read and review |
| Easily lost in shell history if not recorded | Can be stored in Git, peer-reviewed, and reused in CI |
| Suitable for checks and short operational actions | Suitable for multi-step setups, handlers, roles, conditionals, and long-term deployments |

Ad hoc commands **still invoke Ansible modules**, so many modules still support idempotence. However, a long sequence of manual commands is harder to govern and review than a playbook stored in a repository.

## 2. Preparing the Inventory and Lab Environment

In the examples, assume `inventory.ini` contains:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
web02 ansible_host=192.0.2.12 ansible_user=deploy

[database]
db01 ansible_host=192.0.2.21 ansible_user=deploy
```

These are **documentation-only addresses**, not real servers you can connect to directly. When practicing, replace them with the IP addresses or DNS names of lab VMs you manage. Commands are written using Bash shell syntax on Linux, macOS, or WSL; quoting rules in PowerShell may differ.

Prerequisites before running:

1. The control node has a compatible version of Ansible installed and can read `inventory.ini`.
2. The `deploy` account is permitted to log in to the machines you manage via SSH or the configured authentication mechanism.
3. Target Linux machines have a Python version compatible with standard modules.
4. If a task requires administrative privileges, the account must have appropriate sudo/become permissions.

Verify the inventory **before connecting**:

```bash
ansible --version
ansible-inventory -i inventory.ini --graph
ansible-inventory -i inventory.ini --host web01
```

`--graph` shows which groups and hosts Ansible loaded. `--host web01` displays the inventory variables loaded for that host, including `ansible_host` if declared; it **does not prove SSH is working**.

To minimize risk while learning, start by running read-only modules against the `web` group, then practice small changes on a single dedicated VM.

## 3. Three Ways to Pass Module Arguments

Depending on the module, the string after `-a` can be **free-form** arguments, **`key=value`** pairs, or a **JSON** object. Check the module documentation to see which argument formats are supported and which parameters are required.

### 3.1. Free-Form Arguments

`ansible.builtin.command`, `ansible.builtin.shell`, and `ansible.builtin.raw` support passing a command string directly:

```bash
ansible -i inventory.ini web -m ansible.builtin.command -a 'uname -s'
ansible -i inventory.ini web -m ansible.builtin.command -a 'id -un'
```

Here, `uname -s` and `id -un` are the command strings executed by `command`. The outputs report the operating system name and the executing user on the target machine, respectively.

**`command` does not run through a shell by default.** Shell syntax such as `|`, `>`, `&&`, and globs like `*.log` will not work the way they do when typed into Bash. When shell features are genuinely needed, use `ansible.builtin.shell` carefully:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.shell \
  -a 'printf "host=%s\n" "$(hostname)"'
```

Use `shell` only when the task requires shell processing; avoid interpolating untrusted data directly into the command string. For simple checks like `hostname` or `uname`, `command` is the better choice.

### 3.2. `key=value` Pairs

Many modules accept named parameters such as `path`, `state`, and `mode`. Example of a read-only file check:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.stat \
  -a 'path=/etc/os-release'
```

The `stat` module uses `path` to know which file to inspect and returns an object describing the file's status. It does not need to modify the file.

Example of a configuration-changing task:

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.file \
  -a 'path=/tmp/ansible-demo state=directory mode=0750' \
  --check --diff
```

Here:

- `path=/tmp/ansible-demo`: path on the **target host**, not on the control node.
- `state=directory`: ensures the directory exists.
- `mode=0750`: desired Unix permissions. For file mode values, keep the leading zero as a string representation to avoid numeric type confusion.
- `--check --diff`: requests a dry-run preview before applying; `ansible.builtin.file` supports check mode.

Because `--check` is specified, the task only predicts potential changes according to the module's check-mode support. Omit `--check` to apply the change for real. Limit this to a test VM and verify the output first.

### 3.3. JSON Objects: Explicit Types and Whitespace Support

For modules with multiple parameters, JSON represents parameter names, strings, numbers, booleans, and paths containing spaces more cleanly:

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.file \
  -a '{"path": "/tmp/ansible lab", "state": "directory", "mode": "0750"}' \
  --check --diff
```

Here, JSON is passed as **a single string** by the shell to `-a`; Ansible parses it into module arguments. In Bash, surrounding the JSON with single quotes preserves the double quotes inside. In this example, `"0750"` is intentionally represented as a **string**, and the path with spaces is preserved as a single value.

A read-only JSON example to inspect a file:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.stat \
  -a '{"path": "/etc/os-release", "get_checksum": false}'
```

`false` is a native JSON boolean. The `get_checksum` argument tells `stat` not to compute a file checksum while gathering metadata.

**Do not confuse where arguments go:** `-a` passes arguments to the module, whereas `-e`/`--extra-vars` injects high-precedence Ansible variables into the execution context. For example, `-e 'environment_name=dev'` does not replace `-a 'path=/etc/os-release'` for the `stat` module.

### 3.4. Quoting Rules and Common Mistakes

| Input | What Happens | Better Approach |
| --- | --- | --- |
| `-a path=/etc/os-release` | The shell splits it into one argument; a single token may work, but breaks easily when adding pairs | Use `-a 'path=/etc/os-release'` |
| `-a path=/tmp/app config state=directory` | Spaces split the string into multiple shell arguments, breaking the invocation | Quote everything after `-a`, ideally JSON for paths with spaces |
| `-a 'path=/tmp/app state=directory'` | Two `key=value` pairs inside one string, valid for many modules | Suitable for simple values |
| `-a '{"path": "/tmp/app", "state": "directory"}'` | One JSON object as module parameters | Easy to control complex values |
| `-m ansible.builtin.ping -a 'path=/tmp'` | Passes an irrelevant parameter to `ping` | Check the module's actual parameters; omit `-a` when unneeded |

With ad hoc commands, **two parsing layers occur**: the control node shell processes quotes first, and then Ansible/the module parses the resulting argument string. Consequently, quoting mistakes sometimes surface as missing parameter errors, JSON errors, or broken commands on the target host.

Never put passwords or API tokens directly on the command line: arguments can appear in shell history, process lists, or logs. Use Vault, a secret manager, and playbooks with log-masking controls when tasks handle secrets.

## 4. Reading Results: Inspect Each Host, Not Just the Last Line

When targeting a group such as `web`, Ansible runs the module across multiple hosts (potentially in parallel), so **each host produces its own result**. Do not assume the entire group succeeded just because one host printed `SUCCESS`.

**Illustrative** example output when running `ansible.builtin.ping`:

```text
web01 | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
web02 | UNREACHABLE! => {
    "unreachable": true,
    "msg": "Failed to connect to the host via ssh: ..."
}
```

Exact output formatting may differ depending on the Ansible version and stdout callback plugin. What matters is reading the **host name** at the top of each result block, that host's **status**, and the **data fields** returned by the module.

| Common Status | Meaning | Next Step |
| --- | --- | --- |
| `SUCCESS` or success with `changed: false` | Module ran successfully; no change reported | Inspect detailed data, e.g., `ping: pong`, `stat.exists` |
| `CHANGED` or `changed: true` | Module reported a change or executed a command | Verify actual change; do not infer solely from the label |
| `FAILED`, `FAILED!`, or `failed: true` | Task failed on the host due to parameters, permissions, program, or data | Read `msg`, `rc`, `stderr`, and retry on a single host |
| `UNREACHABLE`, `UNREACHABLE!`, or `unreachable: true` | Ansible could not connect to/reach the host at the connection stage | Check endpoint, network, SSH, user, key, and host key |
| `SKIPPED` or `skipped: true` (when shown) | Task was not executed, e.g., module does not support check mode | Check `skip_reason` or `msg` |

A **`FAILED`** host usually differs from **`UNREACHABLE`**: in the former, Ansible reached the task execution stage and failed; in the latter, connectivity must be verified first. However, permission or Python issues can also trigger related statuses depending on where execution fails, so always read the full message.

### 4.1. Key Fields to Know When Reading Output

Not every module returns the same set of fields. Common fields include:

| Field | Meaning |
| --- | --- |
| `changed` | Boolean reported by the module indicating whether it believes state changed |
| `failed` | Boolean indicating the task failed, if included in the result |
| `unreachable` | Connection could not be established, if included in the result |
| `msg` | Message from the module or connection plugin, usually the starting point for diagnosis |
| `rc` | Command exit code; common in `command` and `shell` |
| `stdout` | Content printed by the program to standard output |
| `stderr` | Content printed by the program to standard error |
| `stdout_lines` | `stdout` split into a list of lines, if returned by the module |
| `stat` | File information object from `ansible.builtin.stat` |
| `ping` | Value `pong` when `ansible.builtin.ping` succeeds |

For `command` or `shell`, `rc=0` generally indicates the program exited successfully by Unix exit-code convention; a non-zero `rc` usually causes the module to fail. A program can still write to `stderr` while returning `rc=0`, so read **both the exit code and the text** in context.

### 4.2. `changed: true` Does Not Always Mean Configuration Changed

The following read-only command does not actually alter configuration:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.command \
  -a 'uname -s'
```

Nevertheless, `ansible.builtin.command` normally reports `changed: true` every time the command executes successfully, because the module cannot know on its own whether an arbitrary command modified state.

In contrast, state-management modules like `ansible.builtin.file`, `ansible.builtin.package`, or `ansible.builtin.service` compare desired state against actual state. If the resource already matches, re-running normally returns `changed: false`.

**Practical takeaway:** For read-only checks, prefer dedicated modules like `stat` when appropriate; if using `command`, interpret `changed` according to module semantics rather than treating it as proof that files or services actually changed.

### 4.3. Reading Per-Host Output Across Multiple Lines

Illustrative output for two hosts from the `command` module:

```text
web01 | CHANGED | rc=0 >>
Linux

web02 | FAILED | rc=1 >>
some command-specific error
```

Determine each fact step by step:

1. The `web01` block reports `rc=0` and prints `Linux`; that is the result for **web01**.
2. The `web02` block reports `rc=1`; the task failed on **web02** even though `web01` succeeded.
3. Because hosts can run in parallel, the order of output blocks **does not necessarily** match the inventory order.
4. There is no basis to conclude `db01` was checked, because the current host pattern is `web`.

Ad hoc commands typically display output **per host** and do not print a full `PLAY RECAP` like a playbook run. To assess an entire group, review every targeted host and its individual result.

## 5. Hands-On Practice Across Three Module Categories

### 5.1. Connectivity Check: `ansible.builtin.ping`

```bash
ansible -i inventory.ini web -m ansible.builtin.ping
```

Expected output: for each reachable host, `ping: pong` and typically `changed: false`. If `web02` is unreachable, `web01` can still succeed; inspect each host individually.

This command does not prove the account has sudo privileges or that applications are healthy; it is strictly a basic check of the module execution path.

### 5.2. Reading Data: `ansible.builtin.command` and `ansible.builtin.stat`

Read the operating system name:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.command \
  -a 'uname -s'
```

Read file status:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.stat \
  -a 'path=/etc/os-release'
```

With `stat`, look at fields such as `stat.exists`, `stat.isreg`, `stat.mode`, and `stat.size` if present. Output can be verbose because the module collects many attributes; extract only the relevant fields when documenting results.

**Note:** `stat` inspects files on each **target machine**, not on the control node. If the file does not exist, a successful result with `stat.exists: false` normally means **the module ran properly**, but your operational condition ("file must exist") is not met. `SUCCESS` does not automatically mean the inspected state satisfies your requirements.

### 5.3. Declaring State: `ansible.builtin.file`

Create the lab directory `/tmp/ansible-demo` on a single host:

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.file \
  -a 'path=/tmp/ansible-demo state=directory mode=0750' \
  --check --diff
```

After reviewing the preview and confirming you have permission to modify this host, execute for real:

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.file \
  -a 'path=/tmp/ansible-demo state=directory mode=0750'
```

If the directory did not exist, the module typically reports `changed: true`. Running the exact same command again once the directory is in the desired state typically reports `changed: false`.

With `state=directory`, `mode` specifies the desired permissions; omitting `--check` makes a real system change. Only practice on lab hosts and permitted paths.

## 6. Limiting Hosts, Selecting Privileges, and Controlling Parallelism

### 6.1. Selecting a Group and Narrowing with `--limit`

The following command selects both hosts in the `web` group:

```bash
ansible -i inventory.ini web -m ansible.builtin.ping
```

You can narrow it down to a single inventory host:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.ping \
  --limit web01
```

`--limit` (short `-l`) applies an additional filter on top of the selected host set. Using `--limit web01` is helpful when debugging or testing a change before rolling it out to the whole group.

Remember that `web01` is the **inventory hostname**. If the inventory defines `web01 ansible_host=192.0.2.11`, the pattern `web01` selects the host while the IP is used for the connection.

### 6.2. SSH User, Key, and Privilege Escalation

When you need to specify connection details explicitly:

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.ping \
  -u deploy \
  --private-key ~/.ssh/id_ed25519_ansible
```

When a module **genuinely requires administrative privileges**, use `--become` (or `-b`):

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.stat \
  -a 'path=/etc/shadow' \
  --become
```

The final example only illustrates access permissions for a protected file; you do not need to run it on a real system to complete the lab. `--become` does not grant sudo by itself: the account must already be authorized to escalate privileges. If policy requires a sudo password, the tool supports `--ask-become-pass` (`-K`). Never put passwords directly in `-a` or `-e`.

### 6.3. Adjusting Parallel Worker Processes

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.ping \
  --forks 2
```

`--forks` (`-f`) controls how many host tasks Ansible can process concurrently. Increasing forks can shorten runtime across many hosts, but also increases connection and system load. For state-changing operations, start with fewer hosts and scale up according to deployment policy.

### 6.4. Single-Line Output and Verbose Logging

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.command \
  -a 'uname -s' \
  --one-line
```

`--one-line` (`-o`) condenses certain output formats. It is handy for quick scanning but can make multi-line data harder to read; when troubleshooting errors, normal output is usually better.

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.ping \
  -vvv
```

Verbosity levels `-v`, `-vv`, and `-vvv` reveal extra detail, especially when inspecting SSH connections, plugins, and execution parameters. Avoid sharing raw debug logs when they contain internal data or secrets.

## 7. Previewing Changes Before Applying Them

A sound workflow for modules that can modify systems:

```text
Identify inventory and target group/host
                |
                v
Verify module parameters and required privileges
                |
                v
Dry-run on a single host with --check --diff (if supported)
                |
                v
Read per-host results, confirm expected behavior
                |
                v
Execute for real on the test host
                |
                v
Re-verify state; only then expand scope
```

Two important options:

- `--check` asks Ansible to predict changes when the module supports **check mode**, without applying real state for modules that implement it.
- `--diff` asks to display differences when the module supports **diff mode**; many modules do not return a detailed diff.

Example:

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.file \
  -a 'path=/tmp/ansible-demo state=directory mode=0750' \
  --check --diff
```

**Limitations:** `--check` does not guarantee every type of task can be fully simulated. For example, `ansible.builtin.command` does not execute arbitrary commands in check mode unless appropriate conditions like `creates`/`removes` are provided; the task may simply be skipped. Therefore, a `SKIPPED` result in check mode does not prove a command will succeed when run for real.

`--diff` can also expose file contents when modifying configurations. Do not use diff to print secrets; for sensitive workflows, move to playbooks with log controls and manage secrets with Vault or a secret manager.

## 8. Diagnostic Workflow When Some Hosts Succeed and Others Fail

Across multiple machines, troubleshoot in order from **inventory** to **connectivity**, and only then to the **module**.

| Symptom | Possible Cause | Check or Resolution |
| --- | --- | --- |
| `Could not match supplied host pattern` or no hosts found | Pattern does not match inventory host/group names | `ansible-inventory --graph`, check `-i` and host/group names |
| `UNREACHABLE!`, `Connection timed out` | Incorrect IP/DNS, route, firewall, VPN, or port | Inspect `ansible_host`, `ansible_port`; test SSH from control node |
| `Permission denied (publickey)` | Wrong SSH user, private key, public key, or `.ssh` file permissions | Check user/key for the specific host and run `ssh -v` |
| `Host key verification failed` | Target host key is unverified or changed | Verify fingerprint against a trusted source; handle per SSH policy |
| Missing Python error on `ping`/`stat` | Python missing on target Linux or incompatible interpreter | SSH into target, inspect Python; configure interpreter if needed |
| `FAILED!` with parameter error | Module missing `path`, wrong parameter name, or bad `-a` format | Compare against module docs; verify quotes/JSON |
| `FAILED!` with `rc != 0` | Executed program returned a non-zero exit code | Check `stdout`, `stderr`, permissions, and host conditions |
| `Missing sudo password` | Escalation required without password/passwordless policy | Check sudo config, `--become`, `-K` per granted access |
| `SUCCESS` but `stat.exists: false` | Inspected file does not exist | Distinguish module execution success from unmet business condition |
| `CHANGED` after `uname` | `command` module marks command execution as changed | Understand module semantics; do not assume system was modified |
| Inconsistent output across hosts | Hosts differ in OS, permissions, packages, or inventory vars | Use `--limit` to inspect each host, compare vars and conditions |

A concrete troubleshooting sequence for host `web02`:

```bash
ansible-inventory -i inventory.ini --host web02
ansible -i inventory.ini web02 -m ansible.builtin.ping -vv
ansible -i inventory.ini web02 -m ansible.builtin.stat \
  -a 'path=/etc/os-release'
```

If `ping` reports `UNREACHABLE`, fix connectivity before trying to tweak `stat` module parameters. If `ping` succeeds but `stat` fails, focus on arguments, file permissions, or module version.

When documenting results, record **the command run, inventory/environment, selected hosts, per-host success/failure, expected changes, and verification steps**. This is far more useful than pasting a single `SUCCESS` line into a report.

## 9. Capstone Practice: Two Web Hosts

The goal of this lab is to demonstrate that you can pass module arguments and inspect individual host status without causing unintended changes.

### Step 1 — Confirm Inventory Scope

```bash
ansible-inventory -i inventory.ini --graph
```

Verify that the `web` group contains `web01` and `web02`. If not, fix your lab inventory file before proceeding.

### Step 2 — Verify Connectivity to Both Hosts

```bash
ansible -i inventory.ini web -m ansible.builtin.ping
```

Read every output block. Record for each host: inventory name, `SUCCESS` vs. `UNREACHABLE`, `ping: pong` (if present), and any error message. Do not attempt state changes on unreachable hosts.

### Step 3 — Pass `key=value` Arguments

```bash
ansible -i inventory.ini web -m ansible.builtin.stat \
  -a 'path=/etc/os-release'
```

For each host, inspect `stat.exists` and `stat.mode` if returned. Answer: "On which hosts did the module execute successfully? Does the file actually exist on those hosts?" Those are two distinct questions.

### Step 4 — Pass JSON Arguments

```bash
ansible -i inventory.ini web01 -m ansible.builtin.stat \
  -a '{"path": "/etc/os-release", "get_checksum": false}'
```

Compare with Step 3: the path is still `/etc/os-release`, but you passed an explicit boolean via JSON. Because `web01` was targeted, no output for `web02` should appear.

### Step 5 — Preview and Apply State on One Lab Host

```bash
ansible -i inventory.ini web01 -m ansible.builtin.file \
  -a 'path=/tmp/ansible-demo state=directory mode=0750' \
  --check --diff
```

Inspect the status and verify the expected change. Then, if the lab VM is cleared for modification, apply it:

```bash
ansible -i inventory.ini web01 -m ansible.builtin.file \
  -a 'path=/tmp/ansible-demo state=directory mode=0750'
```

Re-run the same command and compare `changed`. Once the desired state is reached, an idempotent module typically returns `changed: false`.

### Step 6 — Independent Verification

```bash
ansible -i inventory.ini web01 -m ansible.builtin.stat \
  -a 'path=/tmp/ansible-demo'
```

Results showing `stat.exists: true` and `stat.isdir: true` (if those fields are present) confirm the directory exists. There is no need to touch `web02` during the directory creation step.

**Expected deliverable:** a self-recorded log with line-by-line notes for `web01` and `web02`, distinguishing connectivity checks, file checks, and state changes. The lab only uses `/tmp/ansible-demo` on a test host; do not modify critical system paths.

## 10. Self-Assessment Exercises

Given the inventory:

```ini
[app]
app-a ansible_host=192.0.2.31 ansible_user=deploy
app-b ansible_host=192.0.2.32 ansible_user=deploy
```

Consider the following scenarios:

1. `ansible -i inventory.ini app -m ansible.builtin.ping` returns `SUCCESS` for `app-a` and `UNREACHABLE` for `app-b`. Can you say the entire group is reachable?
2. `ansible -i inventory.ini app-a -m ansible.builtin.command -a 'uname -s'` reports `CHANGED`, `rc=0`. Are you sure the system configuration was modified?
3. You need to verify whether `/etc/os-release` exists on `app-a`. Which module and arguments should you use?
4. You want to preview creating `/tmp/ansible-demo` only on `app-a` without applying changes. Which option should you use?
5. In `-a '{"path": "/tmp/app data", "state": "directory"}'`, why is JSON more convenient than unquoted parameters?
6. When `stat` returns `SUCCESS` but `stat.exists: false`, how should you interpret this?
7. When `ansible.builtin.command` runs with `--check` and reports `SKIPPED`, can you conclude the command will succeed when executed for real?

**Answers and Explanations:**

1. **No.** Results must be read independently per host; `app-b` is still unreachable.
2. **No.** `command` normally reports `changed: true` upon execution, even for read-only commands like `uname`.
3. Use `ansible.builtin.stat` with `-a 'path=/etc/os-release'`, then check `stat.exists`.
4. Use `--check`; add `--diff` when supported by the module, while ensuring the host pattern/`--limit` selects only `app-a`.
5. JSON preserves paths with spaces, parameter names, and data types; the shell also needs the entire JSON passed as one string to `-a`.
6. The module ran and checked successfully, but the file **does not exist** on that host.
7. **No.** `command` may skip execution in check mode; you must understand module simulation limits and verify through proper testing.

## 11. Pre-Flight Checklist for Operational Ad Hoc Use

- [ ] Verified inventory and host pattern with `ansible-inventory --graph`; confirmed which hosts the command will target.
- [ ] Selected the right module, reviewed required parameters, and checked supported `-a` formats (free-form, `key=value`, or JSON).
- [ ] Checked quoting rules for the active shell, especially for paths with spaces and JSON strings.
- [ ] Distinguished `-a` (module arguments) from `-e` (Ansible variables).
- [ ] Read statuses **per host**, checking `changed`, `rc`, `stdout`, `stderr`, `msg`, or actual module attributes.
- [ ] Avoided treating `SUCCESS` as proof of a business requirement being met, or `CHANGED` from `command` as proof of system modification.
- [ ] When troubleshooting, separated unreachable hosts from module execution failures; used `--limit` to isolate hosts.
- [ ] For write operations, started on a lab VM, used `--check --diff` where supported, and verified state afterward.
- [ ] Kept secrets out of command-line arguments and logs; moved secret-handling workflows to Vault/secret manager and appropriate playbooks.
- [ ] Moved repeated multi-step or long-term multi-host operations into version-controlled playbooks.

Passing accurate arguments ensures **each host receives the intended operation**, and reading result fields properly tells you **which hosts succeeded, which changed, which failed, and why**. This forms the foundation for scaling from ad hoc commands to playbooks, roles, and safe, consistent infrastructure change workflows.
