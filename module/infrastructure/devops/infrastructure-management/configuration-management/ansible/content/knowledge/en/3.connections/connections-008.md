# Selecting the Python Interpreter and Handling Machines Without Python in Ansible

## Learning Objectives

After this lesson, you will be able to:

- Explain why many Ansible modules require Python on the **managed node**, and distinguish Python on the control node from Python on the managed node.
- Understand **interpreter discovery** and know when to let Ansible find Python automatically versus when to set `ansible_python_interpreter`.
- Determine the right Python path for each machine group, verify it with Ansible commands, and recognize errors caused by wrong versions, wrong paths, or missing libraries.
- Bootstrap minimal Linux machines lacking Python using `ansible.builtin.raw` before gathering facts and running standard modules.
- Design a repeatable initialization workflow with bounded scope and change verification before applying across fleets in DevOps.

## 1. Where Does Python Fit in the Ansible Connection Model?

Ansible automates infrastructure configuration via inventories, connections, playbooks, modules, and Jinja2 variables. In a typical Linux deployment, the control node runs Ansible and connects to managed nodes over SSH. After connecting, many **Python modules** must be executed using a Python interpreter present on the target machine.

```mermaid
flowchart LR
    A["Control node\nAnsible + Python"] -->|"SSH"| B["Managed node\nPython interpreter"]
    B --> C["Python modules: setup, apt, copy, ..."]
    A -->|"SSH + raw"| D["Minimal managed node\nNo Python yet"]
    D --> E["Shell/apt-get installs Python"]
    E --> B
```

There are **two Python environments to distinguish**:

| Environment | What Is Python Used For? | Where Configured / Checked |
| --- | --- | --- |
| **Control node** | Runs `ansible-core`, plugins, and tools on the control machine | Ansible installation environment, `ansible --version`, `python3 --version` |
| **Linux/Unix managed node** | Executes Ansible modules sent to or run on the target machine | Interpreter auto-discovered or specified via `ansible_python_interpreter` |

For example, the control node may have Python in a virtual environment at `/opt/ansible-venv/bin/python`, while a target Ubuntu host has Python at `/usr/bin/python3`. These two paths can be completely different. Setting the interpreter for a managed node **does not change the Python running the Ansible process on the control node**.

**Not every connection type requires Python on the target.** `ansible.builtin.raw` tasks can send commands directly over the shell connection without needing a Python runtime for the module. Many network device workflows via `network_cli`/`httpapi` or Windows workflows via WinRM/PSRP use different execution mechanisms. This lesson focuses on Linux/Unix machines managed over SSH with standard Python modules.

## 2. What Is Interpreter Discovery?

When starting to run a module that requires Python on a managed node, Ansible can **automatically determine a suitable interpreter** based on OS information and available paths. This mechanism is called **interpreter discovery**. Exact behavior and search paths can vary by `ansible-core` version, so you should not assume all systems always use `/usr/bin/python` or `/usr/bin/python3`.

With automatic discovery (`auto`), the general flow is:

1. Ansible connects to the target machine over the chosen transport.
2. When the first Python module needs to run, Ansible checks available compatible interpreters.
3. Ansible selects a path, uses it to run the module, and may record the discovered path in the session's facts.
4. If no interpreter meets requirements or the interpreter fails to run, the module may fail even though SSH succeeded.

This is a convenient mechanism, though it **does not guarantee** the discovered interpreter is compatible with every `ansible-core` version, satisfies every module's dependencies, or is the interpreter your application expects.

### 2.1. Three Common Setup Patterns

**Approach A — Let Ansible choose automatically:** omit `ansible_python_interpreter` in the inventory when machines run standard environments and discovery works reliably. This is usually the simplest starting point.

**Approach B — Pin the interpreter per host or group:**

```ini
[ubuntu_web]
web01 ansible_host=192.0.2.21 ansible_user=deploy
web02 ansible_host=192.0.2.22 ansible_user=deploy

[ubuntu_web:vars]
ansible_python_interpreter=/usr/bin/python3
```

Here, Ansible uses the declared path for hosts in the group; **it does not fall back to searching alternative paths** for them if that path does not exist. This fits standardized fleets where you know exactly where Python resides.

**Approach C — Set discovery mode in Ansible configuration:**

```ini
# ansible.cfg
[defaults]
interpreter_python = auto
```

`interpreter_python` is a configuration-level setting; `ansible_python_interpreter` is a variable for managed nodes. Setting the explicit path variable on hosts/groups is a common way to control the interpreter for exception machines. When investigating an error, check both the active config and applied variable sources; Ansible follows precedence rules across config, inventory vars, play vars, and other sources.

### 2.2. When to Auto-Discover vs. When to Pin?

| Context | Recommendation | Reason |
| --- | --- | --- |
| Standard Ubuntu/Debian/RHEL groups with Python present | Start with discovery | Reduces repetitive config and adapts across minor OS differences |
| Environments with Python installed at a custom location | Pin interpreter per group/host | Ensures modules use the exact tested runtime |
| Minimal newly created machines without Python | Bootstrap with `raw` first | Python modules cannot run yet to install Python themselves |
| Multiple Python versions side by side | Explicitly select an interpreter compatible with `ansible-core` | Avoids accidentally using an outdated Python or one missing libraries |
| Windows or network devices using specialized connections | Rely on connection/module documentation | Do not mechanically apply Linux/SSH Python requirements |

A useful rule: **choose the Python intended for running Ansible modules**, not automatically an interpreter simply because the host's application uses it. For example, an application may use its own virtualenv; `ansible.builtin.apt` generally works better with the system Python and OS package-manager bindings.

## 3. Diagnosing Before Changing the Interpreter

First separate **SSH connection errors**, **Python interpreter errors**, and **permission or module dependency errors**. These occur at different stages.

Example test inventory `inventory.ini`:

```ini
[linux]
node01 ansible_host=192.0.2.31 ansible_user=deploy
```

The address `192.0.2.31` belongs to the documentation range and must be replaced with an actual host address. The account must have valid SSH configured, ideally using SSH keys and verified host keys. When tasks require `sudo`, prepare escalation rights separately.

From the control node:

```bash
# Check Ansible version and the Python running Ansible on the control node
ansible --version

# Verify the inventory selects the right machines
ansible-inventory -i inventory.ini --graph

# Check Python via a remote shell command;
# raw does not depend on Python on the managed node
ansible -i inventory.ini linux \
  -m ansible.builtin.raw \
  -a 'command -v python3 || echo PYTHON3_NOT_FOUND'

# Test whether Python modules actually execute
ansible -i inventory.ini linux -m ansible.builtin.ping
```

`ansible.builtin.ping` is not an ICMP ping. For Linux managed nodes, it tests connectivity and Python-based Ansible module execution. Thus a `pong` result means something different from an OS responding to a network `ping`. Conversely, `raw` succeeding only proves SSH and the shell work for that command; **it does not prove Python modules are ready**.

To inspect the exact runtime path a module is using, run a small playbook `inspect-python.yml` against machines **that already support Python modules**:

```yaml
---
- name: Inspect Python runtime on managed nodes
  hosts: linux
  gather_facts: true
  tasks:
    - name: Display Python path from facts
      ansible.builtin.debug:
        msg: "Python on {{ inventory_hostname }}: {{ ansible_facts['python']['executable'] }}"
```

```bash
ansible-playbook -i inventory.ini inspect-python.yml
```

If Ansible uses discovery, you may also see `discovered_interpreter_python` in some outputs. When the path is pinned with `ansible_python_interpreter`, the discovery fact may not appear; use `ansible_facts['python']['executable']` or check the process/module to verify the actual running interpreter. Do not rely on the discovery fact as a mandatory condition in portable playbooks.

## 4. The Problem of Bootstrapping Machines Without Python

Fresh Linux machines built from minimal images may not have Python installed. A normal playbook with `gather_facts: true` tries to invoke the `setup` module at the very start. Without an interpreter, it fails **before** reaching any task that installs Python.

Example of wrong ordering on a machine without Python:

```yaml
---
- name: Attempt to install Python on a minimal machine
  hosts: new_nodes
  gather_facts: true  # setup may fail right at this step
  tasks:
    - name: Install Python via apt
      ansible.builtin.apt:
        name: python3
        state: present
```

The `apt` task is itself a module requiring Python. Simply setting `gather_facts: false` is insufficient if the first task still uses a Python module. You need a **bootstrap** step that the target can run using its shell and existing package manager.

Proper sequence:

```mermaid
flowchart TD
    A["SSH to minimal machine"] --> B["gather_facts: false"]
    B --> C["raw: check /usr/bin/python3"]
    C --> D{"Is Python present?"}
    D -->|"No"| E["raw: install python3 via apt-get"]
    D -->|"Yes"| F["Do not reinstall"]
    E --> G["Run setup after bootstrap"]
    F --> G
    G --> H["Run apt/copy/service and other roles"]
```

### 4.1. Example Assumptions

The following example targets **Ubuntu/Debian** machines meeting these conditions:

- SSH is accessible and provides a POSIX-compatible shell.
- The machine has `apt-get`, access to appropriate package repositories, and can install the `python3` package.
- The connection account has elevated privileges (`sudo`) or uses an administrative account with an appropriate become configuration.
- The Python version in the repository meets the minimum supported by your `ansible-core` version.

All assumptions must be confirmed against your real image and operating system. If the machine lacks `sudo`, you cannot simply set `become: true` and expect `raw` commands to gain root privileges. Choose an appropriate account and escalation method within authorized provisioning environments.

### 4.2. Inventory for New Machines

Create `bootstrap.ini`:

```ini
[new_nodes]
node-new-01 ansible_host=192.0.2.41 ansible_user=deploy
node-new-02 ansible_host=192.0.2.42 ansible_user=deploy

[new_nodes:vars]
ansible_python_interpreter=/usr/bin/python3
```

The path is pinned so modules running after bootstrap use the prepared system Python. Specifying this path **does not make `raw` depend on Python**; `raw` still works when `/usr/bin/python3` does not exist yet. If you prefer not to pin the interpreter, omit that variable line and let discovery run after bootstrapping.

### 4.3. Bootstrap Playbook Before Gathering Facts

Create `bootstrap-python.yml`:

```yaml
---
- name: Prepare Python on new Ubuntu/Debian machines
  hosts: new_nodes
  gather_facts: false
  become: true
  serial: 1

  tasks:
    - name: Install Python 3 if standard path does not exist yet
      ansible.builtin.raw: |
        if test -x /usr/bin/python3; then
          echo PYTHON_ALREADY_PRESENT
        else
          apt-get update &&
          DEBIAN_FRONTEND=noninteractive apt-get install -y python3 &&
          echo PYTHON_BOOTSTRAPPED
        fi
      register: python_bootstrap
      changed_when: "'PYTHON_BOOTSTRAPPED' in python_bootstrap.stdout"

    - name: Gather facts after Python is ready
      ansible.builtin.setup:

    - name: Confirm Python in use
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} uses {{ ansible_facts['python']['executable'] }}"

    - name: Verify Python module execution
      ansible.builtin.ping:
```

Key points of this execution order:

1. `gather_facts: false` prevents Ansible from invoking `setup` at the start of the play, when Python may not yet be installed.
2. `ansible.builtin.raw` sends a shell snippet to run directly on the host; executing this shell command does not require Python on the managed node for the module.
3. `test -x /usr/bin/python3` guards against re-running installation when the interpreter path already exists. This check only verifies the file is executable; **it does not check version or compatibility**.
4. `echo PYTHON_BOOTSTRAPPED` runs only after the installation chain succeeds; `changed_when` ensures the first run reports `changed` and subsequent runs typically report `ok`. If `apt-get update`/`install` fails, the `raw` task returns a nonzero exit code and the play should be treated as failed.
5. Only after bootstrapping are `setup` and `ping` called. These are real Python modules verifying the environment is ready.
6. `serial: 1` processes one host at a time, making it easier to observe failures and limit blast radius across fleets. Adjust batch size after validating the workflow.

**Note on idempotency:** the `raw` step only estimates change status from the `PYTHON_BOOTSTRAPPED` marker; it does not make Ansible aware of every side effect of `apt-get`. In real projects, include dedicated Python version and repository checks, especially when images are non-uniform.

### 4.4. Running and Verifying Results

From the directory containing the two files:

```bash
# Confirm the right machine group before making changes
ansible-inventory -i bootstrap.ini --graph

# Syntax check without connecting to hosts
ansible-playbook -i bootstrap.ini bootstrap-python.yml --syntax-check

# Inspect exact hosts that will be targeted
ansible-playbook -i bootstrap.ini bootstrap-python.yml --list-hosts

# Run for real on one new host first
ansible-playbook -i bootstrap.ini bootstrap-python.yml --limit node-new-01

# After verifying, run again to observe unchanged status
ansible-playbook -i bootstrap.ini bootstrap-python.yml --limit node-new-01
```

If using an account that requires a `sudo` password, interactive runs may need `--ask-become-pass` depending on how permissions are granted. In CI/CD, design proper permissions and secret delivery rather than manual password input.

Once bootstrapping succeeds, regular configuration playbooks (installing packages, managing files, starting services) can run on these hosts. In the example, system Python is the prerequisite for using modules such as `ansible.builtin.apt`, `ansible.builtin.copy`, and `ansible.builtin.service`.

### 4.5. Check Mode Limitations When Machines Lack Python

`ansible.builtin.raw` does not support full simulation in check mode and is usually skipped when running with `--check`. Consequently, running `bootstrap-python.yml --check` on a machine *truly missing Python* may skip the installation step, causing the subsequent `setup` task to fail because Python is still absent.

This does not mean the bootstrap playbook is wrong; it reflects a prerequisite that cannot be simulated in dry-run mode. To operate safely, check syntax, verify target hosts, run on an authorized test host, verify results, and then expand scope. **Do not treat `--check` as a trial Python install with rollback.**

## 5. How Do Ubuntu, RHEL, and Alpine Differ?

There is no universal Python installation command across all Linux distributions. Before bootstrapping, know the exact image type, package manager, and escalation method. Reference options:

| Target OS | Typical Shell Command to Install Python 3 | Items to Verify |
| --- | --- | --- |
| Ubuntu/Debian | `apt-get update && apt-get install -y python3` | APT repositories, DNS/network, root privileges, Python version in repo |
| RHEL/Fedora or DNF-based equivalents | `dnf install -y python3` | `dnf` exists; installed Python meets Ansible requirements; Python libraries for package-management modules |
| Alpine Linux | `apk add --no-cache python3` | `apk` available, compatible libc and dependencies, actual Python path |

Commands in this table are examples *once the environment is known*; do not dump all three into a single playbook and guess the package manager from facts on a machine without Python. To handle multiple distributions cleanly at first, organize the inventory into groups by image or create separate bootstrap plays per OS family. Once Python is ready, Ansible can gather facts and branch logic using `ansible_facts['os_family']` in standard tasks.

**Especially on some older RHEL systems**, `/usr/libexec/platform-python` or multiple Python installations may exist simultaneously. Do not pick a path purely from the OS name: verify the interpreter, version, module execution capability, and requirements of your `ansible-core` release. Being able to install a `python3` package does not guarantee it is recent enough for your project's Ansible version.

## 6. Managing Interpreters When Systems Have Multiple Pythons

In practice, a single machine may contain:

```text
/usr/bin/python3                   # System Python
/usr/local/bin/python3             # Custom-installed Python
/opt/apps/service/.venv/bin/python # Application virtualenv
```

**Do not confuse the interpreter running Ansible modules with the interpreter running an application.** If modules integrate with the OS package manager, system Python usually produces fewer surprises; an application virtualenv may lack OS bindings. Conversely, specialized modules may require dependencies installed in the module execution interpreter, so always check module documentation and specific runtime requirements.

### 6.1. Configuring by Inventory Group

YAML inventory example:

```yaml
---
all:
  children:
    ubuntu:
      vars:
        ansible_python_interpreter: /usr/bin/python3
      hosts:
        ubuntu-01:
          ansible_host: 192.0.2.51
    custom_python:
      vars:
        ansible_python_interpreter: /opt/ansible-runtime/bin/python
      hosts:
        worker-01:
          ansible_host: 192.0.2.52
```

Configure `/opt/ansible-runtime/bin/python` only when that interpreter genuinely exists, is compatible with Ansible, and includes dependencies for the modules you will run. Standard groups can rely on discovery while pinning paths only for exception groups.

### 6.2. Per-Host Variables and Value Sources

When one machine has a different path from most machines in its group, declare it in `host_vars/<inventory_hostname>.yml`:

```yaml
---
ansible_python_interpreter: /usr/local/bin/python3
```

In multi-environment projects, interpreter selection typically aligns with **hosts or groups based on image/OS**, rather than application role. Avoid conflicting interpreter declarations for the same host across inventory, play vars, and extra vars. When troubleshooting, inspect effective variable sources and verify the path using `raw`, `setup`, or a small test playbook.

### 6.3. Tasks Running on the Control Node Itself

When using `connection: local` or `delegate_to: localhost`, a task can run using Python in the control node environment. To ensure localhost tasks use the exact Python running `ansible-playbook`, declare:

```yaml
---
- name: Example running local module
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"
  tasks:
    - name: Check module on control node
      ansible.builtin.ping:
```

`ansible_playbook_python` is the Python executable path running the `ansible-playbook` process. This prevents accidentally picking a different Python on `localhost`, especially when Ansible is installed inside a virtual environment. Do not apply this localhost setting broadly to remote machines: the control node's Python path may not exist on target hosts.

## 7. Why Do Modules Still Fail Even When Python Exists?

**Having a Python executable is necessary for many modules, but not sufficient.** A machine with `/usr/bin/python3` can still encounter these issues:

1. **Unsupported Python version.** Newer `ansible-core` releases may require a higher minimum Python version than older images ship. Check the *managed node Python* support matrix for your exact Ansible version; do not assume control node Python requirements apply identically to managed nodes.
2. **Missing module-required libraries.** For instance, package-management modules may require Python bindings matching the package manager. If the interpreter points to a virtualenv lacking those bindings, the module can fail even when `ping` succeeds.
3. **Architecture/runtime mismatch or execution permissions.** The interpreter exists but cannot run due to permissions, system libraries, or an incompatible binary.
4. **Path changed after an image rebuild.** The inventory pins `/usr/bin/python3`, while new machines use another path.
5. **Application Python installed with custom tools.** A virtualenv or `pyenv` may only load in interactive login shells, not in the non-interactive shell Ansible uses.

Check in order: SSH works → `raw` inspects Python path → Python runs and meets version requirements → `ping`/`setup` succeed → module-specific dependencies. Randomly changing `ansible_python_interpreter` by trial and error often shifts failures from one module to another.

## 8. Connection and Interpreter Troubleshooting Table

| Symptom | Common Causes | Isolation and Resolution |
| --- | --- | --- |
| `UNREACHABLE`, `Permission denied (publickey)`, or SSH timeout | DNS, network, firewall, account, or SSH key | Verify host in inventory, SSH connectivity, host key, and permissions before looking at Python |
| `No python interpreters found for host` or interpreter lookup error | Python not installed or Ansible cannot find a valid path | Use `ansible.builtin.raw` to inspect and bootstrap if supported by the image |
| `ansible_python_interpreter` is set but reports `No such file or directory` | Pinned path does not exist on the host | Verify path with `raw`; fix group/host variable or standardize images |
| `SyntaxError` running a Python module | Interpreter version incompatible with Ansible module code | Check Python requirements for your `ansible-core` version and install a compatible interpreter |
| `ModuleNotFoundError` or missing package-manager bindings | Wrong Python environment selected or missing dependency | Inspect module and real interpreter; install dependencies in the right environment or use system Python |
| `sudo: not found`, `become` error, or escalation password issue | Machine lacks sudo, user lacks rights, or wrong become config | Prepare bootstrap privileges, connect with an authorized account, and verify escalation settings |
| `apt-get update` or `dnf install` fails during bootstrap | Repo/mirror unreachable, bad DNS, package keys, or proxy | Check network, repositories, and package manager via shell; do not mark host bootstrapped |
| `--check` skips installing Python and `setup` fails | `raw` does not install Python in check mode | Run bootstrap for real on a test host; use check mode for subsequent configuration |
| `ping` succeeds but another module fails | That module has extra library, permission, or input requirements | Check dependencies, review module docs, and inspect stderr/task output |

### Illustrative Scenario: Play Runs on 10 Machines, Only 2 Fail

Suppose `web01`–`web08` pass `ansible.builtin.ping`, while `web09` and `web10` report no Python found. Do not rush to rewrite the entire inventory to pin one interpreter. First compare the image of the two failing hosts against the rest, run `raw` on just those two hosts, and verify whether they are unbootstrapped or use a different path. If they are new machines missing Python, bootstrap them within a limited scope:

```bash
ansible-playbook -i inventory.ini bootstrap-python.yml \
  --limit 'web09,web10'
```

This command only works if `bootstrap-python.yml` targets a group containing `web09` and `web10` in the selected inventory and OS conditions match. `--limit` only **narrows** the hosts selected by the playbook; it does not expand a play to hosts outside `hosts:`. After bootstrapping, verify `ping`, `setup`, and configuration progress on both machines before rolling out broadly.

## 9. Organizing the Bootstrap Workflow in DevOps

In systems with many machines and environments, separate the **platform preparation step** from the **application configuration step**:

```mermaid
flowchart LR
    A["Create VM/image\nvia infrastructure tools"] --> B["SSH, users, permissions, network"]
    B --> C["Bootstrap Python via raw if needed"]
    C --> D["Verify setup/ping"]
    D --> E["Service configuration playbooks/roles"]
    E --> F["Testing, logging, and monitoring"]
```

Recommended practices:

- **Standardize images when possible:** if image builds already include a compatible Python, subsequent deployments rarely need `raw` and can gather facts and run modules immediately.
- **Separate inventories and groups requiring bootstrap:** e.g., a `new_nodes` group or stage-specific inventory; avoid running Python installation commands across all of production by default.
- **Keep credentials secure:** use SSH keys or appropriate secret management; never store plaintext passwords in inventories or commit them to Git. Ansible Vault encrypts secret variables at rest, but decryption keys and logs must still be controlled.
- **Verify changes before running:** review `raw` commands, confirm the OS, use `--list-hosts` and `--limit`, and test on a single host. Check mode has specific limitations with bootstrapping.
- **Track with verifiable evidence:** record config commits, Ansible version, affected hosts, Python install task output, and `setup`/`ping` results; never infer readiness solely because SSH connected.
- **Keep runs controlled and repeatable:** installation guards and `changed_when` should accurately reflect achieved state, avoiding unintended system upgrades on every run.

Once Python is available, roles can continue using `inventory`, `group_vars`, `host_vars`, modules, Jinja2 templates, collections, and handlers to maintain consistent configuration. Proper interpreter preparation underpins most Linux automation with Ansible.

## 10. Self-Check Exercises

**Exercise 1 — Two Pythons on one machine.** An application host has `/usr/bin/python3` and `/srv/app/.venv/bin/python`. A playbook needs `ansible.builtin.apt` and `ansible.builtin.copy`. Which interpreter will you start with, and why should you avoid automatically picking the application virtualenv?

**Exercise 2 — Host missing Python.** A minimal Ubuntu machine permits SSH, yet `ansible.builtin.ping` fails because Python is absent. Write out the sequence of steps from verifying SSH, running `raw`, calling `setup`, and validating results.

**Exercise 3 — Incorrect pinned interpreter.** The inventory sets `ansible_python_interpreter=/usr/bin/python3`, while `raw` shows Python is at `/usr/local/bin/python3`. What must you adjust, and what else must you verify before pinning the new path?

**Exercise 4 — Running in CI.** A pipeline configures 50 new machines, but only the first 3 use an image without Python. Propose how to group hosts, limit bootstrap scope, verify results, and transition to regular configuration playbooks.

**Exercise 5 — Check mode.** Why is `ansible-playbook bootstrap-python.yml --check` not a complete test on a machine without Python? Propose a safe testing approach that verifies real state.

**Reference hints:** (1) usually start with system Python if compatible with modules and dependencies; an application virtualenv may lack OS bindings. (2) verify SSH → `gather_facts: false` → `raw` check/install → `setup` → `ping` → configure services. (3) verify the real path, supported version, and dependencies before updating inventory or standardizing images. (4) isolate machines needing bootstrap into a group and run in small batches with `--limit`, re-verifying with Python modules before running roles. (5) `raw` does not execute fully in check mode; run for real on a recoverable test host, then inspect output and verify the runtime.

## Summary

In Ansible managing Linux over SSH, **connectivity** and **Python module execution capability** are two distinct prerequisites. Interpreter discovery helps Ansible pick a suitable Python on many standard systems, while `ansible_python_interpreter` pins the path when environments have special requirements. For minimal machines lacking Python, **disable initial fact gathering, bootstrap with `ansible.builtin.raw`, and only then run `setup` and Python modules**. Organizing workflows this way establishes a reliable foundation for deploying inventories, playbooks, roles, and collections consistently across fleets while controlling scope and change evidence in DevOps pipelines.
