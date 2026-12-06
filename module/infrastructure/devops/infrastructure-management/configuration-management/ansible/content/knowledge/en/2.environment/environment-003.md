# Checking Python Compatibility on Control Nodes and Managed Nodes

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish Python used to **run Ansible on the control node** from Python used to **run modules on managed nodes**.
- Consult the Python support matrix for your exact `ansible-core` version instead of assuming all Python 3 releases are compatible.
- Inspect actual Python versions and paths using system commands, `ansible --version`, `raw`, `ping`, and `setup`.
- Understand interpreter auto-discovery; configure `ansible_python_interpreter` when target machines have multiple Python installations.
- Resolve common issues before deploying playbooks, roles, collections, and multi-host configuration management tasks.

This lesson belongs to the **Environment** chapter of the Ansible module. An inventory may contain many Linux machines running different distributions and Python versions. When controlling from a control node, Ansible uses a connection (typically SSH), transfers modules to the managed node, and asks Python on that machine to execute them. Therefore, a successful SSH connection **is not enough** to conclude that a playbook will run.

## 1. Where Does Python Run in Ansible?

```text
Control node (machine running Ansible commands)
  ├── Python A: runs ansible-core, plugins, playbook processing
  ├── Inventory, ansible.cfg, playbook, roles, collections
  └── SSH / connection plugin
                |
                v
Linux/Unix Managed node (machine to configure)
  ├── Python B: executes most Ansible modules sent over
  └── Operating system, packages, services, files to manage
```

| Characteristic | Control Node | Linux/Unix Managed Node |
| --- | --- | --- |
| Role | Where `ansible`, `ansible-playbook`, and the `ansible-core` engine run | Where Ansible executes modules to read or change state |
| Must Ansible be installed? | Yes | Normally no |
| Is Python required? | Yes, a version supported by the `ansible-core` in use | Most Python modules require a compatible Python |
| First check | `ansible --version` | `raw` to probe Python even when Python modules cannot run yet |
| Full check | Ansible version, Python, installation environment | `ping`, `setup`, and the Python path Ansible actually uses |

**Important exception:** Many network device operations execute logic on the control node and do not require Python on the device. Windows targets via WinRM/PowerShell also use their own module mechanism; do not apply Linux Python checks verbatim. For Windows, use modules like `ansible.windows.win_ping`; for network devices, consult network-specific modules and connection types.

This distinction prevents a common misconception: **Python on the machine where you type Ansible commands and Python on remote machines are two independent environments.** Upgrading Python on the control node does not upgrade Python on hosts in your inventory.

## 2. Matching Supported Python Versions

Support depends on the **`ansible-core` version**, not just the `ansible` package name. The following matrix example is based on official release documentation, updated as of **December 2026**:

| `ansible-core` | Python on Control Node | Python on Managed Node Using Python Modules |
| --- | --- | --- |
| 2.20 | 3.12–3.14 | 3.9–3.14 |
| 2.21 | 3.12–3.14 | 3.9–3.14 |
| 2.22 | 3.13–3.15 | 3.9–3.15 |

For example, if the control node runs **Python 3.12**, it fits `ansible-core 2.21`, but is **outside the support scope of 2.22**. Conversely, a Linux managed node running Python 3.10 still falls within the target Python range of `ansible-core 2.22`. That does not mean every third-party collection or extra Python library supports Python 3.10: individual modules can impose their own requirements.

The matrix shows **supported version ranges**, not a guarantee that every combination of OS, packages, and modules works. When updating Ansible, always review the support table and changelogs for the target release. Older versions have different matrices; Python 2 is no longer supported by the newer `ansible-core` releases listed above.

Source: [Ansible — Releases and maintenance / support matrix](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html).

## 3. Checking the Control Node

On Linux/macOS or your Ansible execution environment, run:

```bash
ansible --version
python3 --version
command -v python3
python3 -m pip --version
```

`ansible --version` output typically reports:

- The `ansible-core` version.
- The active `ansible.cfg` location.
- Module/collection paths and the Ansible executable path.
- **Python version** and **Python executable** running Ansible itself.

Use the **Python version** in `ansible --version` as the primary reference for checking the control node. `python3 --version` only shows the Python found by the shell under `python3`; those two Pythons can differ if Ansible was installed via a virtual environment, `pipx`, or the OS package manager.

Example hypothetical output:

```text
ansible [core 2.22.x]
  ...
  python version = 3.13.x (...) (/opt/ansible/.venv/bin/python)
```

Cross-check with the matrix: Python 3.13 matches `ansible-core 2.22` on the control node.

### Isolating Python for Ansible

If you need to create an environment for `ansible-core 2.22` and a compatible Python 3.13 is available:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install 'ansible-core==2.22.*'
ansible --version
```

The snippet above is for POSIX shells and is illustrative; choose an `ansible-core` version matching your project's operational policy. A virtual environment keeps Ansible's Python and libraries stable and avoids conflicts with system packages. On Windows, Ansible is not supported to run directly as a standard Windows control node; use an appropriate Linux environment.

**Signal to fix:** If `ansible --version` fails to run or shows a Python outside the supported range, fix the Ansible runtime environment before troubleshooting managed nodes.

## 4. Checking Python on Linux Managed Nodes

Suppose you have the following `inventory.ini` (IPs belong to documentation-reserved ranges):

```ini
[linux]
web01 ansible_host=192.0.2.10 ansible_user=deploy
db01  ansible_host=192.0.2.11 ansible_user=deploy
```

The commands below assume you already have an appropriate account and SSH key. Run against a test group before applying to the entire inventory.

### Step 1 — Probe Python with `raw`

```bash
ansible -i inventory.ini linux \
  -m ansible.builtin.raw \
  -a "command -v python3; python3 --version"

ansible -i inventory.ini linux \
  -m ansible.builtin.raw \
  -a "python3 -c 'import sys; print(sys.executable, sys.version.split()[0])'"
```

`raw` sends commands directly to the remote shell and **does not require Python on the managed node**. It is therefore ideal for inspecting freshly provisioned machines, minimal machines, or machines experiencing Python errors. If `python3` does not exist, the command may report `command not found` or a non-zero exit code; that is diagnostic information, not a reason to assume SSH is broken.

`python3 --version` shows the Python found by the shell. If a machine has multiple Python installations, check each expected path, such as:

```bash
ansible -i inventory.ini db01 \
  -m ansible.builtin.raw \
  -a "/usr/bin/python3 --version; /usr/local/bin/python3 --version"
```

A missing path may produce its own error in the output. Do not hardcode `/usr/bin/python3` for an entire group when machines run different distributions or install Python in different locations.

### Step 2 — Verify Ansible Can Execute Modules

```bash
ansible -i inventory.ini linux -m ansible.builtin.ping
```

Expected output for a healthy host contains:

```json
{
  "changed": false,
  "ping": "pong"
}
```

This module tests connectivity **and Python execution on the managed node**; `pong` is not an ICMP packet. If `raw` succeeds while `ping` fails, Python may be missing, at the wrong path, unsupported by your Ansible release, or hitting a module error on the remote host. A successful `ping` is a baseline check and does not replace testing your project's specific collections and modules.

### Step 3 — Read the Python Ansible Actually Selects

```bash
ansible -i inventory.ini linux \
  -m ansible.builtin.setup \
  -a 'filter=ansible_python*'
```

Returned information typically includes facts about the interpreter path and Python version (such as `ansible_python.executable` and `ansible_python_version` in the module's display structure). In playbooks, prefer accessing `ansible_facts['python']` rather than relying on injected top-level fact variables.

If `raw` finds `/usr/local/bin/python3` version 3.13 while `setup` reports `/usr/bin/python3` version 3.9, that can be completely valid: **Ansible selects the interpreter via discovery or configuration**, and is not required to use the interactive shell's `PATH` `python3`.

Docs: [`ansible.builtin.ping`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ping_module.html), [`ansible.builtin.setup`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html).

## 5. Interpreter Discovery and Path Configuration

By default, Ansible tries to find an appropriate Python the first time a Python module runs for each host. A common configuration mode is `auto`. This mechanism is convenient for heterogeneous inventories, though the selected result can change if another Python version is installed later.

To specify Python for **a single host**, add a variable in the inventory:

```ini
[linux]
web01 ansible_host=192.0.2.10 ansible_user=deploy
db01  ansible_host=192.0.2.11 ansible_user=deploy ansible_python_interpreter=/usr/bin/python3.11
```

Or place it separately in `host_vars/db01.yml`:

```yaml
ansible_python_interpreter: /usr/bin/python3.11
```

These are two **alternative ways** to configure the same variable; in practice, choose one clear place to manage it. Do not specify an unverified path: Ansible will attempt to run that exact file and fail if it does not exist or if Python is incompatible.

You can let Ansible auto-detect at the global configuration level:

```ini
# ansible.cfg
[defaults]
interpreter_python = auto
```

Distinguish:

- `interpreter_python` in `ansible.cfg` sets the default interpreter selection behavior for target machines.
- `ansible_python_interpreter` is an inventory/host/group variable to specify the interpreter for a specific target machine.
- Neither setting **changes** the Python running `ansible-core` on the control node.
- The legacy modes `auto_legacy` and `auto_legacy_silent` were removed in `ansible-core 2.21`; do not add them to new configurations.

When operating many machines, you can use discovery for homogeneous systems and pin the path for special hosts after real-world verification. Always re-run `ping`/`setup` after making changes.

Reference: [Interpreter discovery](https://docs.ansible.com/projects/ansible/latest/reference_appendices/interpreter_discovery.html).

## 6. Automated Verification in a Playbook

Once all hosts have Python capable of running `setup`, you can record the path and assert version constraints before configuration tasks:

```yaml
---
- name: Verify Python on Linux hosts
  hosts: linux
  gather_facts: true

  tasks:
    - name: Display Python used by Ansible on the managed node
      ansible.builtin.debug:
        msg:
          - "Interpreter: {{ ansible_facts['python']['executable'] }}"
          - "Python: {{ ansible_facts['python']['version']['major'] }}.{{ ansible_facts['python']['version']['minor'] }}"

    - name: Require Python within the supported range of ansible-core 2.22
      ansible.builtin.assert:
        that:
          - ansible_facts['python']['version']['major'] == 3
          - ansible_facts['python']['version']['minor'] >= 9
          - ansible_facts['python']['version']['minor'] <= 15
        fail_msg: "Python on managed node is outside the 3.9-3.15 range."
        success_msg: "Python on managed node is within the supported range."
```

Run it:

```bash
ansible-playbook -i inventory.ini check-python.yml
```

In this example, the **3.9–3.15** threshold is tied to `ansible-core 2.22`; if your project uses a different release, adjust the condition accordingly. Checking the numeric range does not prove every collection works: also check Python requirements of collections, libraries, and actual tasks.

**Limitation of `assert`:** `gather_facts: true` runs before tasks. If a managed node lacks suitable Python causing `setup` to fail, the playbook stops **before** reaching `assert`. Therefore, the standard check sequence is `raw` → fix or select Python → `ping`/`setup` → assert conditions and run the playbook.

## 7. Handling Common Cases

| Symptom | Interpretation | Resolution |
| --- | --- | --- |
| `ansible --version` fails; control node Python is out of range | Ansible runtime environment error | Pick a compatible Python, recreate the virtual environment, and install the right `ansible-core` |
| Host returns `UNREACHABLE` | Connection not established; cannot conclude anything about Python yet | Check DNS/IP, port, account, SSH, keys, and `ansible_connection` |
| `raw` works but `ping` says `/usr/bin/python: not found` or similar | Ansible points to a nonexistent interpreter | Probe paths with `raw`, then set `ansible_python_interpreter` to the valid value |
| `raw` finds Python 3.8; using `ansible-core 2.22` | Linux Python is outside the 3.9–3.15 target range | Install a supported Python on the host, check OS impact, select the new path, and re-test |
| `ping` works, but a specialized module fails with `ModuleNotFoundError` | Missing Python library required by the module/collection in the selected interpreter | Read module requirements, install the dependency in the right Python environment, and retry |
| Host has both `/usr/bin/python3` and `/opt/python/bin/python3`; results differ | Discovery picked a different interpreter than the interactive shell | Check the `python.executable` fact, confirm the valid binary, and pin the path if needed |
| `raw` works, but `setup` fails at the start of the playbook | Fact gathering requires a Python module | Bootstrap Python or adjust the interpreter first, then enable fact gathering |

### Minimal Linux Hosts Without Python Installed

For Debian/Ubuntu hosts in a test group, if Python is not yet installed and you have verified `apt-get` and appropriate privileges, you can bootstrap once:

```bash
ansible -i inventory.ini bootstrap_debian -b \
  -m ansible.builtin.raw \
  -a 'test -x /usr/bin/python3 || (apt-get update && apt-get install -y python3)'
```

This is an **example specific to Debian/Ubuntu systems**; Fedora/RHEL, Alpine, and others need their respective package managers and syntax. When installing from OS repositories, verify that the installed Python version **falls within the supported range of your `ansible-core`**. `raw` does not support check mode and does not provide predictable state changes like package modules; after bootstrapping, switch to standard Ansible modules.

If working in a playbook with a `raw` bootstrap step, set `gather_facts: false` initially to avoid calling `setup` before Python is ready; call `ansible.builtin.setup` afterward. Installing an additional Python should not arbitrarily replace the system interpreter relied upon by OS tools.

Doc: [`ansible.builtin.raw`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/raw_module.html).

## 8. Hands-On Exercise and Completion Criteria

Suppose an inventory has three Linux hosts:

| Host | Python Found via `raw` | Requirement with `ansible-core 2.22` | Action |
| --- | --- | --- | --- |
| `web01` | `/usr/bin/python3.13` | Within supported range | Check `ping` and `setup` |
| `db01` | `/usr/bin/python3.11` and `/opt/python3.13/bin/python3` | Both are within supported range | Verify which interpreter Ansible actually picks; pin the path if environment requirements dictate |
| `legacy01` | `/usr/bin/python3.8` | Outside this release's supported range | Plan installation of a supported Python; re-verify before deploying |

To complete the exercise, build a test inventory for machines you are authorized to manage and proceed in order: (1) record `ansible-core` and control node Python; (2) use `raw` to record Python on each host; (3) run `ping` and `setup`; (4) confirm the interpreter selected by Ansible; (5) run the check playbook from Section 6. Save output evidence for future updates or environment troubleshooting.

Self-check:

1. Why is `python3 --version` on the control node insufficient to determine which Python `ansible-core` uses?
2. Under what circumstances does `raw` succeed while `ping` fails?
3. When multiple Pythons exist on a managed node, how do you confirm the exact binary in use?
4. Why can a host with a Python version supported by `ansible-core` still fail with a collection?
5. For Windows managed nodes or network devices, what changes compared to the Linux Python verification workflow?

**Remember:** Compatibility decisions should be based on three facts: **the `ansible-core` version**, **the Python actually running Ansible on the control node**, and **the Python selected to run modules on each Linux managed node**. Once these three are verified, subsequent topics on inventory, connectivity, playbooks, and modules become much easier to troubleshoot.

## References

- [Ansible: Releases and maintenance — Python support matrix](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html)
- [Ansible: Installing Ansible](https://docs.ansible.com/projects/ansible/latest/installation_guide/intro_installation.html)
- [Ansible: Interpreter discovery](https://docs.ansible.com/projects/ansible/latest/reference_appendices/interpreter_discovery.html)
- [Ansible: `ping` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ping_module.html)
- [Ansible: `setup` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html)
- [Ansible: `raw` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/raw_module.html)
