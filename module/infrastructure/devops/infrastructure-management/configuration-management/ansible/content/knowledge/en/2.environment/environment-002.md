# Installing Ansible in an Isolated Python Environment

## Lesson Objectives

When using Ansible to manage the configuration of multiple machines, the environment on the **control node** needs to be stable and reproducible. This lesson walks through installing Ansible with `pip` inside a **Python virtual environment (`venv`)**, verifying the installation with a locally executed playbook, and managing versions so teammates on the same project can work consistently.

After this lesson, you will be able to:

- Distinguish Python and Ansible packages on the control node from Python on managed nodes.
- Create, activate, verify, and exit a `venv` environment; install the right `ansible-core` or `ansible` package.
- Verify Ansible via CLI commands and a playbook, save dependencies, and recognize common installation errors.

## 1. Why Isolate the Ansible Environment?

Ansible is an infrastructure configuration automation tool. Operators run `ansible` or `ansible-playbook` on the **control node**; Ansible connects to target machines via SSH, WinRM, or an appropriate mechanism and executes tasks. The controller uses Python, Python libraries, and project configuration files.

If Ansible is installed directly into system Python, different projects may require different versions of `ansible-core`, Jinja2, PyYAML, or plugins. Updating packages for one project can break another. Some Linux distributions also restrict `pip` from writing into OS-managed Python.

`venv` creates a directory containing Python and a dedicated package installation area per project. For example, `project-a/.venv` can use a different `ansible-core` version from `project-b/.venv`, provided each version is compatible with that environment's Python.

| Component | Where It Lives | Role |
| --- | --- | --- |
| Control node Python | Operating system or Python build chosen by the team | Used to create the virtual environment |
| `.venv/` | Inside the project directory (or a team-defined location) | Contains Python and `pip`-installed packages for the controller |
| Ansible CLI and `ansible-core` | Inside the activated `.venv` | Reads inventory and playbooks; orchestrates tasks |
| Inventory, playbooks, `ansible.cfg` | In the project source code | Describes target hosts, tasks, and runtime configuration |
| Python on target Linux hosts | On the target host itself, when modules require it | Executes most Python-based Ansible modules |

**Limitations to remember:** `venv` isolates Python packages on the control node; it does **not** create a VM or container, and it does not isolate SSH, network connectivity, environment variables, secret files, or automatically install Python on target machines. Ansible collections/roles also have their own installation paths and require separate management if you want full project reproducibility.

## 2. Preparing the Control Node

The hands-on examples below use **Bash on Linux, macOS, or Windows Subsystem for Linux (WSL)**. On Windows, run the Ansible control node in WSL or an appropriate Linux environment; do not assume Bash commands work directly in PowerShell.

Prerequisites:

1. A machine with Python 3, the `venv` module, and the ability to run `pip` inside a virtual environment.
2. A Python version **supported by the Ansible version you plan to install**. Requirements change across `ansible-core` releases, so check the Python support documentation before locking a version for your project.
3. Permission to install Python packages in the project directory and access to an approved package repository.

Check Python:

```bash
python3 --version
python3 -m venv --help
```

If Ubuntu/Debian reports missing `venv` or `ensurepip`, install the virtual environment package using your OS package manager, for example:

```bash
sudo apt-get update
sudo apt-get install -y python3-venv
```

On macOS, use a Python 3 build with `venv` support (such as Python provided by Homebrew). Avoid `sudo pip install` or forcing `pip` to modify the system Python environment.

## 3. Creating a Virtual Environment and Installing Ansible

In a new practice directory, run the following commands:

```bash
mkdir ansible-lab
cd ansible-lab

# Create a dedicated Python environment for the project
python3 -m venv .venv

# Activate in Bash or Zsh
source .venv/bin/activate

# Verify python and pip belong to the newly created environment
command -v python
python -c 'import sys; print(sys.executable)'
python -m pip --version

# Install the Ansible engine and CLI tools
python -m pip install --upgrade pip
python -m pip install ansible-core
```

After activation, `command -v python` normally points to `ansible-lab/.venv/bin/python`. Using `python -m pip` ensures the install command targets the active Python, avoiding accidental use of a `pip` outside the virtual environment.

### Choosing `ansible-core` vs. `ansible`

| Package Installed via `pip` | Includes | When to Use |
| --- | --- | --- |
| `ansible-core` | Engine, CLI, and core plugins/modules such as `ansible.builtin` | When you want explicit management of extra collections, suitable for many infrastructure automation projects |
| `ansible` | `ansible-core` plus a curated bundle of Ansible community collections per release | When you want many popular collections available out of the box for learning or experimentation |

If your project requires the full community package, in a fresh environment use:

```bash
python -m pip install ansible
```

In this lab, **`ansible-core` is sufficient** for the verification playbook. There is no need to run both install commands above just to complete the lesson: the `ansible` package already includes `ansible-core` as a dependency. When moving to a real project, the team should agree on the package and version to use.

### Verifying Ansible Is Installed in the Right Environment

```bash
ansible --version
ansible-playbook --version
command -v ansible
python -m pip show ansible-core
python -m pip check
```

Inspect the executable path, Ansible version, and Python path in the `ansible --version` output. They should match your current `.venv`. The `python -m pip check` command verifies whether any installed Python dependencies have conflicting version requirements.

If `ansible` still points to a system-wide installation, verify that you activated the right environment and check your `PATH` order. In Bash, you can run `type -a ansible` to see all discovered executables.

## 4. Running a Local Test Playbook

Create `smoke.yml` directly inside `ansible-lab` with the following contents:

```yaml
---
- name: Verify Ansible environment on the control node
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Display Python running ansible-playbook
      ansible.builtin.debug:
        var: ansible_playbook_python

    - name: Test Python module execution on localhost
      ansible.builtin.ping:
```

Execute:

```bash
ansible-playbook --syntax-check smoke.yml
ansible-playbook smoke.yml
```

Expected results:

- Syntax check completes with no errors.
- `ansible_playbook_python` points to the Python inside `.venv` used to run the controller.
- The `ansible.builtin.ping` task returns `pong`, and the play recap reports zero failed tasks.

`ansible.builtin.ping` **is not an ICMP ping** like the OS `ping` command. It is a module that tests Ansible's ability to execute and use Python in the target environment. Because the playbook uses `hosts: localhost` with `connection: local`, this test requires no remote servers or SSH keys.

> If the playbook succeeds on the control node but connecting to another Linux machine fails, separate your diagnosis: network/SSH errors, login permissions, or Python on the target machine do not mean the `venv` installation on the control node is broken.

## 5. Pinning Versions and Reproducing the Environment

So teammates or CI pipelines use consistent dependency versions, save the package list from a tested environment:

```bash
python -m pip freeze > requirements-controller.txt
python -m pip check
```

`requirements-controller.txt` contains currently installed Python packages and versions, including transitive dependencies. After checking out the source code on another machine with a compatible Python version, create a new `venv` and reinstall:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-controller.txt

ansible --version
python -m pip check
```

Commit `requirements-controller.txt` to version control. **Do not commit the `.venv/` directory**: it contains machine-specific paths and binaries. Add `.venv/` to your project's `.gitignore`.

Understand the limits of reproducibility: `pip freeze` captures the current Python package state; on another OS, architecture, or Python version, some packages may fail to install or behave differently. For production environments, teams should verify compatibility, test upgrades, and maintain appropriate dependency-locking mechanisms.

### Collections and Roles Require Separate Management

Modules in `ansible.builtin` ship with `ansible-core`. However, many infrastructure tasks need additional collections—for example, to configure networking, cloud providers, or management platforms. Collections installed with `ansible-galaxy` **do not automatically live inside `.venv`**; they have their own search paths and versioning mechanisms.

For real projects, declare collections and their tested versions in an Ansible Galaxy requirements file, then install them into a project path. For example, if the project has a valid `requirements-collections.yml` file:

```bash
ansible-galaxy collection install -r requirements-collections.yml -p ./collections
export ANSIBLE_COLLECTIONS_PATH="$PWD/collections"
ansible-galaxy collection list -p ./collections
```

The `ANSIBLE_COLLECTIONS_PATH` variable in this example applies only to the current shell session; in CI, set it via pipeline configuration or an appropriate `ansible.cfg`. Roles also have their own installation mechanisms and paths. Therefore, the `pip` package list is only part of Ansible environment reproducibility, not all of it.

## 6. Using the Virtual Environment in Daily Work

Each time you open a new terminal to work on the project:

```bash
cd ansible-lab
source .venv/bin/activate

ansible --version
# Run project Ansible commands here

deactivate
```

`deactivate` only exits the virtual environment in the current terminal; it **does not uninstall packages** and does not delete `.venv`.

When scaling from the local test to real inventories and playbooks, use a verification workflow before modifying infrastructure. For example, **once the project has** `inventory.ini` and `site.yml`:

```bash
ansible-inventory -i inventory.ini --list
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --check --diff
```

`--check` simulates changes when modules support check mode; `--diff` shows differences if modules support it. These two options do not guarantee every task is fully simulated. Review the output and test in an appropriate environment before applying to many machines.

Do not place passwords, private keys, or Vault passwords in source code or `requirements` files. A virtual environment is not a secure secret store; use Ansible Vault or an organization-approved secret management solution.

## 7. Troubleshooting Common Issues

| Symptom | Common Cause | Check and Resolution |
| --- | --- | --- |
| `python3 -m venv .venv` reports missing `ensurepip` | System Python's `venv` component is not installed | Install the corresponding `python3-venv` package and recreate the environment |
| `pip` reports `externally-managed-environment` | Installing into OS-managed Python | Activate `.venv`, verify `python -m pip --version`, then install inside that environment |
| `ansible: command not found` | Environment not activated or package not installed | Run `source .venv/bin/activate`, `python -m pip show ansible-core`, and `command -v ansible` |
| Ansible runs but uses Python outside `.venv` | Wrong `PATH` or wrong terminal session | Check `ansible --version`, `command -v python`, `command -v ansible`; open a new terminal and reactivate |
| `pip install` reports incompatible package/version | Python version is unsupported by the chosen Ansible release, or dependency constraints conflict | Pick a compatible Python–Ansible pair from official docs, create a new `venv`, and reinstall |
| Local playbook works, remote host fails | SSH, permissions, network, or Python on the managed node | Check inventory, connectivity, and Python version **on the target host**; do not only tweak the controller's `venv` |
| Module from external collection not found | Collection not installed or wrong search path | Check `ansible-galaxy collection list`, Galaxy requirements file, and configured collections path |

## 8. Self-Check Practice Exercise

Repeat the lesson in a fresh directory and answer for yourself:

1. When activating `.venv`, how do `command -v python` and the Python section in `ansible --version` change?
2. After running `deactivate`, can the terminal still find `ansible`? Why does the answer depend on installations outside `.venv`?
3. Can a teammate recreate the environment using only `requirements-controller.txt`, or do they also need the Python version, collections, and project configuration?
4. If `smoke.yml` succeeds but `ansible.builtin.ping` against a Linux server fails, which components should you check first?

**Completion criteria:** the `.venv` environment works, `ansible --version` uses the expected Python, `python -m pip check` reports no conflicts, and `ansible-playbook smoke.yml` succeeds. You also know how to save Python dependencies and distinguish control node issues from target node issues.

## References

- [Ansible — Installing Ansible](https://docs.ansible.com/ansible/latest/installation_guide/intro_installation.html): installation methods and platform requirements.
- [Python — `venv`](https://docs.python.org/3/library/venv.html): creating and using virtual environments.
- [Ansible — Using collections](https://docs.ansible.com/ansible/latest/collections_guide/collections_using.html): installing and locating collections.
