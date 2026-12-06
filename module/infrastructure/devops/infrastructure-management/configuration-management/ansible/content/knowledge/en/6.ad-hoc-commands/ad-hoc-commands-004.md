# Performing System Inspection with Read-Only Tasks

## Lesson Objectives

After completing this lesson in the Ansible **Ad Hoc Commands** chapter, you will be able to:

- Select the right host or host group from an inventory to inspect information without running configuration-changing playbooks.
- Use `ansible.builtin.ping`, `ansible.builtin.setup`, `ansible.builtin.command`, `ansible.builtin.stat`, `ansible.builtin.service_facts`, and `ansible.builtin.package_facts` for appropriate checks.
- Distinguish successful connectivity, fact gathering, read-only command execution, and metadata inspection.
- Interpret `SUCCESS`, `UNREACHABLE`, `FAILED`, and `changed` results; understand why `changed: true` does not prove a system was modified.
- Limit query scope, protect sensitive data, and explain the caveats of *read-only* operations in Ansible.
- Build a quick discovery workflow before deploying playbooks, roles, collections, Jinja2 templates, or running `--check` across multiple machines.

Scenario: A DevOps team wants to know the OS, memory, disk usage, service statuses, and presence of configuration files across a group of servers. They need to **gather evidence of current state** to inform configuration decisions, without installing packages, editing files, or restarting services yet. Ad hoc commands fit well because one module can run across many machines without writing a separate playbook for every query.

## 1. What Is a Read-Only Check?

In this lesson, a *read-only task* is an operation whose **purpose is observation**, without requesting changes to the system's desired state—for example, checking the kernel version, disk space, or whether a file exists.

```text
Control node
  |
  | ansible -i inventory.ini ... -m <module> [-a <arguments>]
  v
Inventory -> select hosts -> connection (usually SSH)
                             |
                             v
                     Linux Managed Node
                             |
               ping / setup / stat / command
                             |
                             v
                  Results and current state info
```

This **does not mean an absolute guarantee of "zero writes anywhere."** Establishing an SSH session, running a module, or OS logging can create temporary files, audit records, caches, or update filesystem metadata. Moreover, `command` can still modify a machine if you pass a mutating command. Therefore, "read-only" behavior depends on the **module, arguments, and actual behavior of the command**.

| Task Category | Observation Examples | Suitable for This Lesson? |
| --- | --- | --- |
| Ansible connectivity check | `ansible.builtin.ping` | Yes |
| Fact gathering | `ansible.builtin.setup` | Yes, watch out for custom fact scripts |
| Inspecting via system programs | `uname -sr`, `uptime`, `df -h /` | Yes, when the command is read-only |
| Reading file metadata | `ansible.builtin.stat` | Yes |
| Listing services and packages | `service_facts`, `package_facts` | Yes, depending on environment |
| State management | `apt state=present`, `file state=absent`, `service state=restarted` | No: can modify the machine |
| Arbitrary shell execution | `ansible.builtin.shell` | Only after inspecting content carefully; shell enables pipes and write redirects |

Prefer dedicated modules with clear observational behavior when structured data is needed. Only fall back to OS commands when modules cannot answer a specific question.

## 2. Preparing the Inventory and Limiting Hosts

Suppose you have three test Linux hosts declared in `inventory.ini`:

```ini
[lab_linux]
lab01 ansible_host=192.0.2.10 ansible_user=deploy
lab02 ansible_host=192.0.2.11 ansible_user=deploy

[staging_linux]
stage01 ansible_host=198.51.100.10 ansible_user=deploy
```

These IP addresses belong to documentation ranges; replace them with valid managed nodes you are authorized to administer. The following examples assume Ansible is installed on the control node, targets are compatible Linux/Unix hosts, and SSH plus remote Python interpreters are properly configured.

Before running any module, verify the exact machine set:

```bash
# View hosts in the test group
ansible -i inventory.ini lab_linux --list-hosts

# Limit to one machine
ansible -i inventory.ini lab_linux --limit lab01 --list-hosts

# View group/host hierarchy
ansible-inventory -i inventory.ini --graph
```

Expected: `lab_linux` selects `lab01` and `lab02`, while `--limit lab01` leaves only `lab01`. `--list-hosts` does not execute modules on managed nodes; it only shows which hosts are targeted.

General structure of an ad hoc command:

```bash
ansible -i <inventory> <host-pattern> \
  -m <module-name> \
  -a '<module-arguments>'
```

Where:

- `-i` specifies the inventory source; multiple `-i` flags can be supplied to merge sources.
- `<host-pattern>` selects groups/hosts, such as `lab_linux` or `lab01`.
- `-m` selects the module to execute.
- `-a` passes module arguments; can be omitted if the module requires none.
- `--limit` narrows hosts after the pattern is evaluated.
- `-o` condenses each host's output onto a single line without changing the collected data.

In the examples, `<...>` placeholders indicate values to substitute—**do not type the angle brackets literally** into the terminal.

## 3. First Step: Verify Connectivity and Remote Python

Basic command:

```bash
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.ping
```

A successful host returns output like:

```text
lab01 | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
```

The `ansible.builtin.ping` module **does not send ICMP packets** like the OS `ping` utility. It tests whether Ansible can connect and execute a basic Python module on the managed node. On Linux, SSH may connect while `ansible.builtin.ping` still fails if the Python interpreter is missing or incompatible.

Quick distinctions:

| Output | Common Meaning | Next Check |
| --- | --- | --- |
| `SUCCESS` and `pong` | Connectivity and basic Python module execution work | Run `setup` or observation modules |
| `UNREACHABLE` | Cannot connect or authenticate to host | Check DNS/IP, SSH, user, port, keys, network |
| `FAILED` | Reached execution stage, but module errored | Inspect message, Python, permissions, module arguments |
| `SKIPPED` | Module skipped due to condition/run mode | Check `--check` and module support |
| `changed: false` | Module reported no changes | Expected for `ping`, but not the sole proof of read-only behavior |

If a Linux machine is minimal and lacks Python to run modules, `ansible.builtin.raw` can execute a read-only system command without Python on the target:

```bash
ansible -i inventory.ini lab01 \
  -m ansible.builtin.raw \
  -a 'uname -sr'
```

`raw` relies on the remote shell/connection and is very useful for environment diagnostics. However, **`raw` does not guarantee read-only execution**: the command you send can still modify data. Once Python is fixed, return to `ping` and `setup` for structured output.

## 4. Gathering System Information with `setup`

`ansible.builtin.setup` collects **Ansible facts** about the system, which is usually the cleanest way to learn environment details without relying on varying Linux command output formats.

```bash
# Gather default facts (can return a lot of data)
ansible -i inventory.ini lab01 \
  -m ansible.builtin.setup

# Display only Linux distribution fact
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.setup \
  -a 'filter=ansible_distribution'

# OS version
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.setup \
  -a 'filter=ansible_distribution_version'

# Total memory (MB)
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.setup \
  -a 'filter=ansible_memtotal_mb'
```

Example truncated output for one host:

```json
{
  "ansible_facts": {
    "ansible_distribution": "Ubuntu"
  },
  "changed": false
}
```

This is illustrative data: the actual distribution depends on the managed node. Facts commonly used for conditionals in playbooks:

| Needed Information | Common Fact | Purpose |
| --- | --- | --- |
| Operating system | `ansible_distribution` | Distinguish Ubuntu, Debian, RHEL, etc. |
| OS version | `ansible_distribution_version` | Apply version-specific configuration |
| Architecture | `ansible_architecture` | Select matching packages/binaries |
| Kernel | `ansible_kernel` | Check kernel compatibility |
| Memory | `ansible_memtotal_mb` | Assess resource capacity |
| Python path used by Ansible | `ansible_python.executable` | Troubleshoot interpreter issues |
| Mount points | `ansible_mounts` | Inspect filesystems, space, and mounts |
| Default IPv4 | `ansible_default_ipv4` | Reference network details if populated |

**Note:** Fact names and structures in `setup` ad hoc output differ from how they are accessed inside playbooks. In modern playbooks, variables like `ansible_facts['distribution']` or `ansible_facts['python']['executable']` are typically used. Do not blindly strip or swap the `ansible_` prefix in expressions without checking the actual fact structure.

`setup` touches many parts of the system, producing large output and taking time. If a machine has **custom local facts** configured as executable scripts, gathering facts can execute those scripts too; run only in trusted environments and do not assume external scripts are harmlessly read-only.

Documentation: [`ansible.builtin.setup`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html).

## 5. Quick Inspection with `command`

When you just need output from an OS binary, `ansible.builtin.command` is the direct choice. It executes the program **without a shell** by default, so symbols like `|`, `>`, `&&`, or shell environment variables are not interpreted as shell syntax.

### 5.1. Common Linux Inspection Commands

```bash
# User executing the module
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.command -a 'id -un'

# Kernel version
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.command -a 'uname -sr'

# System uptime and load averages
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.command -a 'uptime'

# Disk space on the filesystem containing /
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.command -a 'df -h /'

# Memory status on Linux hosts with the free utility
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.command -a 'free -h'
```

`df -h /` only inspects the filesystem containing `/`, rather than listing every device and mountpoint like `df -h`. Values from `df` reflect visible space at the time of measurement, which may not explain why disk is full or catch inode exhaustion.

`id -un` returns the user **executing the module**, which may differ from the SSH login account if inventory or CLI flags enable `become`. To observe unprivileged identity, check `ansible_become`/`become` settings beforehand; ad hoc commands do not escalate privileges by default.

### 5.2. When to Use `shell`?

Some checks require pipes or globs handled by a shell:

```bash
# List listening TCP ports on Linux hosts with the ss utility
ansible -i inventory.ini lab01 \
  -m ansible.builtin.command \
  -a 'ss -ltn'
```

Here **a shell is unnecessary**, since `ss` can run directly. Only consider `ansible.builtin.shell` when a pipeline is genuinely needed:

```bash
# Shell needed to process pipeline; output is solely for observation
ansible -i inventory.ini lab01 \
  -m ansible.builtin.shell \
  -a 'df -h | head -n 5'
```

With `shell`, `>` and `>>` can write files, and `;` or `&&` can chain extra commands. Review the entire command string before running, and never pass untrusted inputs into `shell` carelessly. For critical file or service data, prefer `stat` or `service_facts` over text parsing where appropriate.

### 5.3. Understanding the `changed` Field in `command`

This point is especially important during read-only inspections:

```text
lab01 | CHANGED | rc=0 >>
Linux 6.x.x
```

A `CHANGED` status from `ansible.builtin.command` **does not mean the kernel or system was modified**. The `command` module cannot tell whether an arbitrary binary changes state; for normal runs, it reports `changed: true` even for read-only commands like `uname -sr`.

Conversely, `changed: false` from `setup` or `stat` matches their query-only nature. Distinguish between **module-reported status** and the **actual effect of the executed binary**. In playbooks you can attach `changed_when: false` to a genuinely read-only `command` task; in regular ad hoc runs, do not misinterpret `CHANGED` as a configuration change.

`--check` **is not a guarantee of read-only execution**: `command` only supports check mode partially and is skipped unless `creates`/`removes` are specified. For the queries in this section, verify the command string and run appropriate observation modules within authorized environments.

Documentation: [`ansible.builtin.command`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html) and [`ansible.builtin.shell`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/shell_module.html).

## 6. Inspecting File Metadata with `stat`

Instead of printing configuration file contents that might contain secrets, `ansible.builtin.stat` tells you whether a file **exists, is a regular file or directory, its permissions, owner**, and other attributes.

```bash
# Check metadata without printing sshd_config contents
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.stat \
  -a 'path=/etc/ssh/sshd_config get_checksum=false get_mime=false'
```

The output typically includes a `stat` object with fields like:

```yaml
stat:
  exists: true
  isreg: true
  mode: "0644"
  pw_name: root
  gr_name: root
changed: false
```

The snippet above only illustrates a host where that file exists. On other operating systems, `/etc/ssh/sshd_config` may not exist or may have different permissions. Specifically, **do not assume real permissions from an example value**: inspect each managed node.

Useful parameters:

| Parameter | Meaning | When to Use |
| --- | --- | --- |
| `path` | File or directory path | Required |
| `follow=false` | Do not follow symbolic links at the target path | When checking the symlink itself |
| `get_checksum=false` | Skip content checksum calculation | Save I/O on large files or when only metadata is needed |
| `get_mime=false` | Skip MIME type detection | Avoid invoking identification helpers unnecessarily |
| `get_attributes=false` | Skip extended attributes like `lsattr` | When only basic metadata is needed |

Inspecting a directory:

```bash
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.stat \
  -a 'path=/etc/ssh follow=false get_checksum=false get_mime=false'
```

With insufficient privileges, you may see `Permission denied`; do not enable `--become` blindly for every task. Determine whether root privileges are truly necessary to collect the requested metadata.

Documentation: [`ansible.builtin.stat`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html).

## 7. Listing Existing Services and Packages

### 7.1. Service Facts

`ansible.builtin.service_facts` gathers the status of services reported by the managed node's service manager:

```bash
ansible -i inventory.ini lab01 \
  -m ansible.builtin.service_facts
```

The result contains a dictionary of services under `ansible_facts.services`, with manager-dependent fields such as `state`, `status`, and `source`. For instance, some systemd hosts report `sshd.service`, while others report `ssh.service`. Naming and status detection depend on the distribution and init system.

`service_facts` **does not accept `state=started` or `state=restarted`** and never actively alters service states. That is a major difference from service-management modules like `ansible.builtin.service` or `ansible.builtin.systemd_service` when passed mutating parameters.

Service facts output can be lengthy. If you only want to know whether one service is active on a systemd host, a read-only `systemctl is-active <service>` command is also helpful:

```bash
ansible -i inventory.ini lab01 \
  -m ansible.builtin.command \
  -a 'systemctl is-active ssh'
```

On systems where the service is not named `ssh`, replace it with the actual name after discovery. The command may return a non-zero exit code if the service is inactive; treat that as **state output to record**, not automatically as an Ansible connectivity error.

### 7.2. Package Facts

`ansible.builtin.package_facts` queries installed packages, useful before deciding on software installation or upgrades:

```bash
ansible -i inventory.ini lab01 \
  -m ansible.builtin.package_facts \
  -a 'manager=auto'
```

The module returns package facts, usually under `ansible_facts.packages`; it does not install or upgrade packages. However, some package managers require Python bindings (such as Python bindings for `apt` or RPM libraries). If the query fails, read the error message and check environment prerequisites rather than silently installing dependencies during an inspection workflow.

Do not use `ansible.builtin.package` with `state=latest` just to query a version: `state=latest` can **upgrade packages**. To inventory packages without modifying them, use `package_facts` or OS-specific read-only commands (like `dpkg-query` or `rpm -q`) appropriately.

### 7.3. Finding Files by Criteria

`ansible.builtin.find` lists metadata of files matching criteria without modifying contents:

```bash
ansible -i inventory.ini lab01 \
  -m ansible.builtin.find \
  -a 'paths=/etc/ssh patterns=*.conf file_type=file recurse=false'
```

Restrict search scope, especially on large directories. Never recursively scan the entire filesystem just to answer a small question. If checking **a single** known path, `stat` is simpler and lighter.

Documentation: [`service_facts`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/service_facts_module.html), [`package_facts`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/package_facts_module.html), [`find`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/find_module.html).

## 8. Scope, Privileges, and Output Data

A query considered safe in a lab can cause overload or leak sensitive information if run broadly in production. Operational choices to weigh:

| Option | Example | Effect |
| --- | --- | --- |
| Start with one host | `--limit lab01` | Validate the command before expanding |
| Narrow the pattern | `lab_linux` | Inspect only the selected group |
| Verify host set | `--list-hosts` | Prevent running on unintended groups |
| Limit concurrency | `-f 2` | Reduce simultaneous connections |
| One-line output | `-o` | Easier to scan multiple hosts, though lines can be very long |
| Increase error detail | `-vvv` | Useful for connection debugging; may expose sensitive data |
| Escalate only when needed | `-b`, `-K` | Add only if the requested info requires elevated privileges |

Example checking disk usage across a small group, at most two hosts concurrently:

```bash
ansible -i inventory.ini lab_linux \
  --limit 'lab01:lab02' \
  -f 2 \
  -m ansible.builtin.command \
  -a 'df -h /'
```

`-f` adjusts the number of forks used without changing the command run on each machine. Across hundreds of hosts, fork counts and check frequency should match control node load, network bandwidth, and target capacity.

### When Should `become` Be Used?

Certain details (metadata of root-owned configs, system service states, restricted utilities) may require privilege escalation. On hosts with sudo properly configured:

```bash
ansible -i inventory.ini lab01 \
  -b -K \
  -m ansible.builtin.stat \
  -a 'path=/root get_checksum=false get_mime=false'
```

`-b` enables become, and `-K` prompts for the become password if needed. These flags **do not turn a mutating command into a read-only one**; they only change the execution identity. Do not run as root when an unprivileged account can already read the needed information.

### Protecting Inspection Output

Even tasks that do not modify machines can **read sensitive data**:

- `setup` can reveal hostnames, internal IP addresses, network topology, environment variables, and system metadata.
- `service_facts` and `package_facts` reveal installed services, software products, and versions.
- `cat`, `grep`, `slurp`, or `fetch` can accidentally expose config file contents, tokens, or credentials.
- `-vvv` and pipeline logs can record arguments or output you never intended to publish.

Prefer checking metadata with `stat` instead of dumping raw contents of sensitive files. Never send full inventory/facts output to log aggregators or public channels without access controls and redaction. When transitioning to playbooks using secret variables or Vault, also enforce `no_log` and log scoping.

## 9. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `No hosts matched` | Wrong pattern, group/host missing from inventory | `ansible-inventory --graph`, `ansible ... --list-hosts` |
| `UNREACHABLE` | SSH cannot connect, wrong user/key/port | Check network connectivity and inventory variables |
| `ping` fails while SSH works | Missing Python on managed node, wrong interpreter, or incompatible version | Use `raw` to run `python3 --version`; check `ansible_python_interpreter` |
| `command` returns `CHANGED` for `uname` | Module cannot automatically infer command is read-only | Understand reporting semantics; do not conclude system changed |
| `command` does not process `\|` or `>` | `command` does not run via a shell | Split command, use a dedicated module, or use `shell` when truly needed |
| `Permission denied` when reading info | Connection account lacks read access to path | Check path, permissions, sudo policy; use `become` only when necessary |
| `service_facts` cannot find expected name | Service names vary by distribution/init manager | Inspect the actual service list to determine the true name |
| `package_facts` library error | Missing Python bindings for package manager | Read module docs and check Python env; do not auto-run upgrades |
| `systemctl is-active ssh` reports `FAILED` | Service stopped/missing, or host does not use systemd | Check `rc` and `stderr`; do not confuse with an SSH failure |
| `setup` output too large or slow | Collecting all facts across hosts | Use `filter`, narrow hosts, review gathering scope |
| `--check` skips a `command` | `command` module has check-mode limitations | Run verified read-only queries without relying on check mode |

An effective sequential diagnostic approach:

1. Use `--list-hosts` to confirm the **exact machines**.
2. Use `ping` to verify **connectivity and basic Python**.
3. Use `setup` or `stat` to confirm **observation modules work**.
4. Use `command` with a simple read command to inspect **specific details**.
5. On error, inspect `rc`, `stdout`, `stderr`, and controlled debug logs rather than immediately re-running as root.

## 10. Pre-Change Inspection Workflow

For a group of Linux hosts, you can structure an inspection session like this:

```bash
# 1. Confirm selected hosts
ansible -i inventory.ini lab_linux --list-hosts

# 2. Verify module execution capability
ansible -i inventory.ini lab_linux -m ansible.builtin.ping

# 3. Check Linux distribution
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.setup \
  -a 'filter=ansible_distribution'

# 4. Check root filesystem space
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.command \
  -a 'df -h /'

# 5. Inspect metadata of an important file or directory
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.stat \
  -a 'path=/etc/ssh get_checksum=false get_mime=false'
```

If results show mixed distributions, nearly full disks, or missing prerequisite files, document them to adjust your playbook before execution. At this stage you **have not asked Ansible to change state**, cleanly separating evidence collection from remediation.

When an operational workflow needs structured output, audit history, conditionals, or regular reuse, promote the observation steps into a controlled `gather_facts`/`register`/`assert` playbook. Ad hoc commands remain best for rapid discovery or initial troubleshooting.

### Moving to a Read-Only Playbook When Controlling `changed`

The following playbook records kernel version and disk space without any configuration-changing tasks:

```yaml
---
- name: Quick system info check
  hosts: lab_linux
  gather_facts: false

  tasks:
    - name: Read kernel version
      ansible.builtin.command: uname -sr
      register: kernel_info
      changed_when: false

    - name: Read disk usage
      ansible.builtin.command: df -h /
      register: disk_info
      changed_when: false

    - name: Display observed data
      ansible.builtin.debug:
        msg:
          - "Kernel: {{ kernel_info.stdout }}"
          - "Disk: {{ disk_info.stdout_lines }}"
```

`changed_when: false` only **adjusts how `changed` is reported**; it does not magically make a command safe. It is applied here solely because `uname -sr` and `df -h /` are verified read-only checks. If someone accidentally replaces them with a file-writing command, `changed_when: false` would conceal that the host was modified.

## 11. Lab Exercise: Quick Inventory of Two Linux Hosts

**Objective:** Given SSH access to two test machines in the `lab_linux` group, verify hostname, OS, kernel, `/` filesystem usage, and the existence of `/etc/ssh` without installing packages or modifying services.

Follow these steps in order:

1. Use `ansible ... --list-hosts` to confirm only `lab01` and `lab02` are targeted.
2. Run `ansible.builtin.ping` to confirm Python modules work.
3. Run `ansible.builtin.setup` filtering for `ansible_distribution` and `ansible_kernel`.
4. Run `ansible.builtin.command -a 'df -h /'` to observe root filesystem space.
5. Run `ansible.builtin.stat` on `/etc/ssh`; record `exists` and `isdir`.
6. Compare how `command` can report `CHANGED` while `setup`/`stat` normally report `changed: false`, and explain the true meaning of both statuses.
7. If discrepancies are found between the two hosts, document the observations and propose follow-up checks; do not restart services or upgrade packages during this lab.

Sample tracking table:

| Information | lab01 | lab02 |
| --- | --- | --- |
| `ping` | `pong` / error | `pong` / error |
| `ansible_distribution` | Fill from output | Fill from output |
| `ansible_kernel` | Fill from output | Fill from output |
| `df -h /` | Fill capacity/usage | Fill capacity/usage |
| Does `/etc/ssh` exist? | `true` / `false` | `true` / `false` |
| Further investigation needed? | Note reason | Note reason |

### Self-Check Questions

1. Why does a successful `ansible.builtin.ping` differ from an ICMP ping reply?
2. When is `setup` better than running multiple OS commands?
3. How do `command` and `shell` differ in handling symbols like `|` or `>`?
4. Why is seeing `CHANGED` after `uname -sr` insufficient to conclude a machine's config changed?
5. Which module should you choose to check if a file exists without printing its contents?
6. Why cannot `--check` guarantee that every `command` query will execute?
7. What are the appropriate options when you need to inspect a service's status without starting or restarting it?
8. Why must you check the host set with `--list-hosts` and restrict sensitive log output before surveying multiple machines?

## References

- [Ansible — Introduction to ad hoc commands](https://docs.ansible.com/projects/ansible/latest/command_guide/intro_adhoc.html)
- [Ansible — ansible CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible.html)
- [Ansible — ansible.builtin.ping](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ping_module.html)
- [Ansible — ansible.builtin.setup](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html)
- [Ansible — ansible.builtin.command](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html)
- [Ansible — ansible.builtin.stat](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html)
- [Ansible — ansible.builtin.service_facts](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/service_facts_module.html)
- [Ansible — ansible.builtin.package_facts](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/package_facts_module.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
