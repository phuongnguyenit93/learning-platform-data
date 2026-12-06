# Using Privilege Escalation and Limiting Concurrent Connections

## Lesson Objectives

**Ansible ad hoc** commands allow running a single module quickly across one or more machines without writing a playbook. When checking services, editing configurations, or installing packages across many Linux servers, two critical decisions are **execution privileges** and **parallelism**. Ansible provides privilege escalation via `become` (commonly through `sudo`) and `--forks`/`-f` to control how many workers run concurrently.

In this Ansible infrastructure configuration automation module, the goal is controlled change execution: identifying the right machines from the inventory, connecting with an appropriate account, escalating privileges only when a task requires it, and bounding load on target hosts, bastions, and network infrastructure.

After this lesson, you will be able to:

- Distinguish the SSH login user, the escalated execution user, and the `-u`, `-b`, `--become-user`, and `-K` options.
- Run privilege-verification commands safely before executing state-changing modules.
- Limit concurrent workers with `-f` and distinguish it from `--limit`.
- Configure `ansible_become` per host/group, inspect effective values, and troubleshoot `sudo` errors.
- Choose sensible parallelism when operating across multiple machines, combining `--check` and `--diff` where supported by the module.

## 1. Context: Same Command, Different Privileges and Load

Suppose a DevOps team has 12 Linux web servers managed over SSH with the `deploy` account. This user can log in, yet operations like installing packages or managing services require administrative privileges. Running a state-changing command simultaneously across the entire group as root with high concurrency means an inventory or config mistake can impact many servers at once.

Execution flow of an ad hoc command:

```text
Control node: ansible -i inventory.ini web ...
       |
       | Select hosts via pattern and --limit
       v
  Target host list
       |
       | Distribute work across workers: --forks / -f
       +-----------------+------------------+
       |                 |                  |
     worker 1          worker 2          ... worker N
       |                 |
       | SSH              | SSH
       v                 v
     web01              web02           ...
       |                 |
       | become (sudo)    | become (sudo) if enabled
       v                 v
     module runs with permitted privileges on each host
```

Distinguish three layers:

| Decision | Ansible Mechanism | Question Answered |
| --- | --- | --- |
| **Which machines?** | Host pattern, inventory, and `--limit`/`-l` | Which hosts are targeted? |
| **Which privileges?** | SSH user, `become`, `become_user`, and sudoers policy | Under what identity does the module execute? |
| **How many at once?** | `--forks`/`-f` | At most how many workers execute work concurrently in Ansible? |

`--forks` controls **parallel workers**, not a hard cap on total TCP sockets: a single worker can open or reuse connections depending on plugins and tasks. Nor does it limit separate Ansible runs executing independently.

## 2. Preparing Inventory and Verifying Scope

These examples use Linux machines in a test network reachable over SSH from an Ansible control node. The `192.0.2.0/24` range is solely for documentation illustration: when practicing, replace it with addresses of machines you are authorized to manage.

`inventory.ini`:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
web02 ansible_host=192.0.2.12 ansible_user=deploy
web03 ansible_host=192.0.2.13 ansible_user=deploy

[database]
db01 ansible_host=192.0.2.21 ansible_user=deploy
```

The `deploy` account needs SSH authentication configured and appropriate permissions on the target machines. Root privileges are not needed merely to test connectivity.

Verify the host list **before executing any module**:

```bash
ansible-inventory -i inventory.ini --graph
ansible -i inventory.ini web --list-hosts
ansible -i inventory.ini web -l web01 --list-hosts
```

The last command displays hosts in the intersection of the `web` group and the `web01` limit. If the output does not match your expected machines, fix the inventory source or host selection before running state-changing commands.

Check connectivity and Python module execution capability over SSH:

```bash
ansible -i inventory.ini web -m ansible.builtin.ping -f 2
```

`ansible.builtin.ping` tests Ansible connectivity and Python execution on target machines, not ICMP ping. This command does not require `become` if `deploy` already has sufficient permissions to run the check.

## 3. Privilege Escalation with `become`

By default, Ansible logs into a Linux machine as the inventory user (or `-u`) and executes modules as that user. For tasks requiring administrative privileges, `become` invokes an escalation plugin—most commonly `sudo`—to run the task under another identity.

| Flag | Meaning | Example |
| --- | --- | --- |
| `-u USER` / `--user USER` | User used to **connect** to the target machine | `-u deploy` |
| `-b` / `--become` | **Enable** privilege/identity escalation for the task | `-b` |
| `--become-user USER` | Target identity after escalation; commonly `root` | `--become-user root` |
| `--become-method METHOD` | Escalation method; Linux commonly uses `sudo` | `--become-method sudo` |
| `-K` / `--ask-become-pass` | Prompt for the `become` password if required | `-K` |
| `-k` / `--ask-pass` | Prompt for the **SSH connection password**, distinct from `sudo` | `-k` |

**Important:** `--become-user root` only specifies the target user; that flag alone **does not enable** privilege escalation. You must also pass `-b`, or set the equivalent `ansible_become=true`. The connection account must also be permitted to escalate on the target machine; Ansible does not grant administrative rights on its own.

### Comparing Regular Commands and Commands with `become`

Test on **a single authorized machine** using a read-only operation:

```bash
# Module runs as the connection user (deploy)
ansible -i inventory.ini web -l web01 -m ansible.builtin.command -a "id -un"

# Request escalation to root; -K prompts for sudo password if needed
ansible -i inventory.ini web -l web01 -m ansible.builtin.command -a "id -un" -b --become-user root -K
```

If sudo permits it, the second command returns `root` from the target machine. If the account is configured for passwordless sudo by policy, `-K` can be omitted; if a password is required, Ansible prompts interactively in the terminal. `-K` cannot bypass a denial rule in `sudoers`.

A clearer example distinguishing login user from execution user:

```bash
ansible -i inventory.ini web -l web01 -u deploy -m ansible.builtin.command -a "id -u" -b --become-method sudo --become-user root -K
```

On a standard Linux machine, `id -u` returning `0` means the task executed with root's UID. `id` is read-only, yet `ansible.builtin.command` may still report `CHANGED` per module reporting behavior; **do not infer from CHANGED that users or system state were modified**.

### Distinguishing SSH Passwords and Privilege Escalation Passwords

Three typical scenarios:

- SSH key authentication and passwordless sudo per policy: usually only `-b` is needed.
- SSH key authentication but sudo requires a password: use `-b -K` and enter the password at the interactive prompt.
- SSH password authentication and sudo also requires a password: use `-k -b -K`; these are **two separate prompts**.

`-K` typically asks for a single password reused across the run. When hosts have different `become` passwords, one interactive prompt cannot satisfy every host; in managed environments, per-host or per-group credentials can be supplied using an approved secret mechanism such as Ansible Vault or a secret manager. **Never store sudo passwords in plaintext in inventories, CLI commands, or source code.**

## 4. Privilege Escalation with State-Changing Modules

Privilege escalation should only be enabled for tasks that genuinely require it. For example, installing a package on Debian/Ubuntu hosts:

```bash
# Preview on 1 test machine
ansible -i inventory.ini web -l web01 -m ansible.builtin.apt -a "name=jq state=present" -b -K --check --diff -f 1
```

`--check` asks the module to simulate changes if check mode is supported; `--diff` shows differences where supported. `ansible.builtin.apt` applies to Debian, Ubuntu, and APT-based systems; on other OSes, choose the matching package module or `ansible.builtin.package` when appropriate. Running in check mode does not mean every piece of software can be simulated completely.

After confirming the right host, privileges, and expected changes, deploy to the test scope:

```bash
ansible -i inventory.ini web -l web01 -m ansible.builtin.apt -a "name=jq state=present" -b -K -f 1
```

When ready to expand, review the test machine's outcome first, then widen scope to the `web` group and pick an appropriate fork count. Using an idempotent module like `apt` with `state=present` lets you repeat commands without reinstalling already-present packages; it does not eliminate the need to verify inventory and package versions.

### Why Not Use `shell` for Everything?

This example could also be written as `ansible.builtin.shell -a "apt-get install ..."`, but shell commands are harder to keep idempotent, harder to preview, and prone to quoting bugs. For configuration changes, prefer dedicated modules like `apt`, `package`, `service`, and `file`; use `command` or `shell` only when genuinely required and with errors/side effects controlled.

Avoid running destructive raw commands across an entire group just because `-a` accepts arbitrary strings. An ad hoc command broadcast across many hosts lacks built-in approvals, batching, or rollback controls found in full team-designed deployment workflows.

## 5. Limiting Concurrent Workers with `-f` / `--forks`

Every Ansible run uses worker processes to execute work across hosts. `-f N` or `--forks N` caps the number of workers active concurrently for that run. The default in standard Ansible configuration is typically **5**, though it can be overridden in `ansible.cfg`, environment variables, or CLI flags.

Example checking 3 hosts:

```bash
# At most 1 worker: sequential execution at the worker level
ansible -i inventory.ini web -m ansible.builtin.ping -f 1

# Up to 2 workers processing hosts simultaneously
ansible -i inventory.ini web -m ansible.builtin.ping -f 2

# Up to 10 workers allowed, though the web group only has 3 hosts
ansible -i inventory.ini web -m ansible.builtin.ping --forks 10
```

Suppose all 12 web servers are targeted:

| `-f` Value | Max Parallel Workers | Notes |
| --- | --- | --- |
| `-f 1` | 1 | Easy to read results one by one, though total runtime may be longer |
| `-f 2` | 2 | Good starting point for testing within a small group |
| `-f 5` | 5 | Common default, not necessarily optimal for every infrastructure |
| `-f 20` | 20 | With 12 hosts, no more than 12 hosts run at once; still check downstream connection/software limits |

This table describes **worker concurrency capability**, not fixed timing or execution order guarantees. Actual concurrent execution also depends on host state, connection plugins, SSH timeouts, connection reuse, and module behavior. `-f 1` does not create a global lock: another operator or pipeline can still target the same hosts concurrently.

**Forks are not a host limit.** If you target a 12-host `web` group with `-f 2`, Ansible will still process **all 12 machines** in turn. To target fewer machines, use `-l` or a narrower host pattern:

```bash
# Target exactly 2 machines; at most 1 worker at a time
ansible -i inventory.ini web -l 'web01,web02' -m ansible.builtin.ping -f 1

# Still targets every host in web, with at most 2 workers
ansible -i inventory.ini web -m ansible.builtin.ping -f 2
```

When testing before production, use **both**: `--limit` protects blast radius, and `-f` protects capacity.

### When Should You Lower Forks?

| Scenario | Approach |
| --- | --- |
| Multiple hosts share a bastion or VPN | Start with `-f 1` or `-f 2`, monitor connections, and scale up after verification |
| Targets have low CPU/RAM/I/O | Cap concurrent interactive tasks and observe load |
| API or management plane has rate limits | Check API/plugin limits and reduce concurrency; consider additional throttling |
| Installing packages or restarting cluster services | Target a small subset and assess impact; for controlled rolling updates, write a playbook with `serial` |
| Simply reading status on a few lab VMs | Higher forks may be used if infrastructure and policy allow |

When operating many real machines, measure performance rather than assuming higher `-f` is always faster. Concurrent SSH traffic can hit limits on bastions, DNS, firewalls, SSH daemons, or authentication backends.

## 6. Combining `become`, Forks, and Host Limits

Three-layer safety workflow example:

**Step 1: Confirm target hosts without running tasks**

```bash
ansible -i inventory.ini web --list-hosts
ansible -i inventory.ini web -l web01 --list-hosts
```

**Step 2: Verify connectivity and privileges on one machine**

```bash
ansible -i inventory.ini web -l web01 -m ansible.builtin.ping -f 1

ansible -i inventory.ini web -l web01 -m ansible.builtin.command -a "id -un" -b -K -f 1
```

**Step 3: Expand privilege checks across the group with low concurrency**

```bash
ansible -i inventory.ini web -m ansible.builtin.command -a "id -un" -b -K -f 2
```

If the `web` group has inconsistent connection users, Python versions, sudoers rules, or host key policies, results may differ per machine. Identify failing hosts and root causes before running mutating modules.

Actual command after operation and scope are approved:

```bash
ansible -i inventory.ini web -m ansible.builtin.apt -a "name=jq state=present" -b -K -f 2
```

This command is only appropriate when **every host in the `web` group uses APT**, has package-management privileges granted, and installing `jq` is approved across the group. In production, use a controlled playbook if procedures require batching, health checks, error handling, or rollback.

## 7. Configuring Privilege Escalation in Inventory and Playbooks

If a group of hosts consistently requires administrative privileges for a class of tasks, escalation settings can be declared in group vars:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
web02 ansible_host=192.0.2.12 ansible_user=deploy

[web:vars]
ansible_become=true
ansible_become_method=sudo
ansible_become_user=root
```

Commands targeting the `web` group will then apply the inventory's `become` settings even without `-b` on the CLI. This works for specialized host groups, but be cautious: **even tasks that do not need elevated privileges may run with root privileges**. Consider setting `become` per play or task instead of globally on an entire group.

Common variables:

| Inventory / Play Variable | Purpose |
| --- | --- |
| `ansible_user` | User connecting to the machine |
| `ansible_become` | Enable/disable privilege escalation |
| `ansible_become_user` | Target user to switch to |
| `ansible_become_method` | Method such as `sudo`, `su`, or `runas` depending on platform |
| `ansible_become_password` | Password for `become` if required; must be protected by a secret mechanism |

**Precedence:** Ansible variables such as `ansible_become` in the inventory can override keyword/CLI defaults. Therefore, if `--become-user` or `-b` does not behave as expected, inspect effective variable sources rather than reading only the command line. Never place plaintext password variables in version-controlled files.

Inspect merged host variables:

```bash
ansible-inventory -i inventory.ini --host web01
```

In a playbook, escalation becomes explicit per task:

```yaml
---
- name: Inspect and manage packages on webservers
  hosts: web
  gather_facts: false

  tasks:
    - name: Check login identity
      ansible.builtin.command: id -un
      register: login_name
      changed_when: false

    - name: Install jq with admin privileges
      ansible.builtin.apt:
        name: jq
        state: present
      become: true
```

For batched rollouts, playbooks support `serial` (by host count or percentage) and `throttle` (to cap concurrency on a single task). These mechanisms differ from `-f` in the ad hoc CLI. **Ad hoc commands have no `serial` keyword like playbooks**; if you need guaranteed batch-by-batch execution with health checks between waves, design a playbook.

## 8. Troubleshooting Privilege Escalation and Multi-Host Runs

| Symptom | Possible Cause | Diagnostic Steps |
| --- | --- | --- |
| `Missing sudo password` | Target requires a sudo password that was not supplied | Test interactively with `-b -K`, or configure secure secrets for automation |
| `sudo: a password is required` | Account lacks passwordless sudo or policy requires a password | Confirm sudo privileges with admins; supply password via an approved method |
| `deploy is not in the sudoers file` | SSH user is not authorized for sudo | Request proper sudoers entry; `-K` does not grant rights |
| `id -un` still returns `deploy` | `become` is disabled or overridden by another variable | Check `-b`, `ansible_become`, `--become-user`, and hostvars |
| SSH works, but `become` fails | Wrong sudo policy, target user, or escalation method | Test ad hoc without `become`; then enable `become` on one host with `-vvv` |
| Timeouts or `UNREACHABLE` when increasing `-f` | Bastion, SSH daemon, network, or API overloaded/rate-limited | Lower forks; check network path, logs, and concurrency policies on hosts/bastion |
| Some hosts finish first; output is out of order | Response times vary across parallel workers | Evaluate output by hostname and status, not line order |
| Ran `-f 2` yet all machines changed | `-f` does not limit the target host set | Use `-l`/accurate host pattern and `--list-hosts` before running |
| `--check` does not predict changes accurately | Module lacks full check mode support or depends on runtime environment | Read module docs, test in staging, and evaluate real impact |
| `--become-method su` fails interactively | Method has distinct auth requirements and policies | Verify become plugin, method, and target user permissions |

Troubleshooting sequence when multiple hosts fail:

```bash
# 1. Confirm exact hosts
ansible -i inventory.ini web --list-hosts

# 2. Test unprivileged connection on exactly 1 host
ansible -i inventory.ini web -l web01 -m ansible.builtin.ping -f 1

# 3. Test privilege escalation with a read-only task
ansible -i inventory.ini web -l web01 -m ansible.builtin.command -a "id -u" -b -K -f 1 -vvv
```

Share `-vvv` logs only within authorized channels, as they can expose hostnames, usernames, paths, and environment parameters. If SSH connectivity itself fails, adding sudo flags will not fix network errors; resolve the lower layer first.

## 9. Practice: Choosing Appropriate Privileges and Concurrency

Suppose the `web` group has 12 machines: 2 staging hosts and 10 live servers. You are tasked with verifying sudo capability and then installing an approved package.

1. Create a minimal sample inventory for three hosts as in Section 2, using real IPs and users from an authorized lab environment.
2. Run `ansible -i inventory.ini web --list-hosts`, then use `-l web01` to keep test scope to a single host.
3. Run `ansible.builtin.command -a "id -un"` without `-b`; record the user. Re-run with `-b -K -f 1`; explain the difference between the SSH user and the execution user.
4. Run `ansible.builtin.ping` on the `web` group with `-f 1` and `-f 2`. Observe how hosts are processed and distinguish fork limits from host limits.
5. On an authorized APT-based group, run the `apt` example with `--check --diff -l web01 -f 1 -b -K`. Execute for real only once privileges, targets, and previewed results are approved.
6. Explain why you should not use `-f 20` just hoping for speed when all machines connect through a single bastion; propose a rolling-update playbook workflow if service changes are needed.

**Completion criteria:** You accurately explain how `-u` differs from `-b`, `-k` differs from `-K`, and `-l` differs from `-f`; demonstrate that the privilege-check command executes under the desired user; and select concurrency limits suited to the infrastructure.

## References

- [Ansible — Ad hoc commands](https://docs.ansible.com/ansible/latest/command_guide/intro_adhoc.html): using the `ansible` command and ad hoc modules.
- [Ansible — Ansible CLI](https://docs.ansible.com/ansible/latest/cli/ansible.html): `--become`, `--become-user`, `--ask-become-pass`, `--forks`, and `--limit`.
- [Ansible — Understanding privilege escalation: become](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_privilege_escalation.html): privilege escalation mechanics and configuration variables.
- [Ansible — Controlling playbook execution: strategies](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html): `forks`, `serial`, and `throttle`.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_checkmode.html): limitations and how to preview changes before running.
