# Diagnosing Missing Python Interpreters or Module Libraries

## 1. Problem: SSH Connects Yet Ansible Still Fails

Suppose a DevOps team uses Ansible to manage a group of Linux hosts. Manual SSH into a target succeeds, yet the playbook fails with `/usr/bin/python: not found`, `ModuleNotFoundError: No module named 'pymysql'`, or a `SyntaxError` in module code. In another case, a playbook calls a cloud API on `localhost` and reports missing `boto3` even though that library is installed on the managed nodes.

These errors can originate in **different places**: the Ansible control node, the Execution Environment (EE), the Python interpreter on the target machine, how Ansible selects that interpreter, a library required by a specific module, or an incompatibility between Ansible and Python versions. Installing Python "somewhere" rarely fixes the real issue.

This lesson belongs to the **Diagnostics** chapter in module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. The goal is to systematically investigate issues encountered when running inventories, playbooks, roles, collections, and modules consistently across many machines—without exposing Ansible Vault secrets or arbitrarily altering production runtimes.

After this lesson, you will be able to:

1. Distinguish the **controller/EE Python** from the **Python executing modules on the managed node**.
2. Understand **interpreter discovery** and how to scope `ansible_python_interpreter` properly.
3. Read error messages to distinguish missing interpreter, wrong interpreter, missing library, incompatible Python version, and missing collection/module.
4. Use `ansible.builtin.raw` to diagnose or bootstrap a Linux host lacking Python.
5. Check libraries inside the **exact interpreter** via `python -m pip` or read-only import commands.
6. Re-verify using `ansible.builtin.ping`, facts, and a read-only task before running state-changing playbooks.

> **First rule:** Find **where the code is running** and **the actual Python path** before deciding what to install. Never treat every `ModuleNotFoundError` as a reason to run `pip` on the controller.

## 2. Diagram: Where Does Ansible Use Python?

```mermaid
flowchart TD
    A["ansible-playbook on control node / EE"] --> B["ansible-core + action, lookup, inventory, connection plugins"]
    B --> C{"Where does the module execute?"}
    C -->|"Managed Linux/Unix host"| D["SSH/connection → Python interpreter on host"]
    C -->|"localhost / delegate_to: localhost"| E["Python inside controller / EE"]
    C -->|"Network appliance"| F["Plugin/API on controller; depending on module, device may not need Python"]
    D --> G["Module libraries must exist in host Python"]
    E --> H["Libraries/SDKs must exist in module-executing Python on controller/EE"]
    F --> I["Check collection/connection plugin dependencies"]
    G --> J["Check imports, facts, and task results"]
    H --> J
    I --> J
```

Ansible does not require installing full Ansible on every managed node. However, **most modules running on Linux/Unix over standard connections** need a Python interpreter supported by the active `ansible-core` version. Ansible ships the module to the host and invokes that interpreter to run it.

Important exceptions:

- `ansible.builtin.raw` sends commands directly over the remote shell and **does not require Python on the managed host**.
- With `delegate_to: localhost` or `hosts: localhost`, the module executes on the **control node/EE** and requires Python dependencies **there**.
- Network modules using `network_cli`, `httpapi`, or `netconf` generally rely on controller-side plugins/SDKs and do not install Python on routers/switches the way Linux management does.
- Windows modules use a different mechanism (typically PowerShell/WinRM or PSRP); do not apply Linux Python bootstrap fixes to Windows.

### Example: Same Library Concept, Different Install Locations

| Task | Module / Plugin | Where Python Dependency Is Needed | Hint |
| --- | --- | --- | --- |
| Run `ansible.builtin.ping` on Linux | `ansible.builtin.ping` | Python on managed Linux host | Tests module execution, **not ICMP ping** |
| Install packages via APT | `ansible.builtin.apt` | Python and module requirements on Debian/Ubuntu host | Check `python3-apt` and version-specific dependency handling |
| Manage MySQL from an app host | `community.mysql.mysql_user` | Python and matching driver on the host **executing the module** | Could be target host or delegated host |
| Query EC2 from `localhost` | `amazon.aws.ec2_instance_info` | Python/Boto3/Botocore on controller/EE | No need to install Boto3 on every EC2 instance |
| Create Kubernetes resources from `localhost` | `kubernetes.core.k8s` | Kubernetes Python client and dependencies on controller/EE | Kubernetes worker nodes do not run this Python module |
| NETCONF to network device | `ansible.netcommon.netconf` and matching modules | `ncclient` on controller/EE | NETCONF must be enabled on device; do not bootstrap Python on device |

**Key diagnostic question:** "Which host is this task running on, and with which interpreter?" Only once answered can you locate the missing library accurately.

## 3. Identifying Errors Before Applying Fixes

| Message or Symptom | Primary Suspect | Verification Step |
| --- | --- | --- |
| `/usr/bin/python: not found`, `No such file or directory` | Inventory pinned wrong path, or host lacks that interpreter | Use `raw` to check actual Python paths |
| `Failed to find a Python interpreter for host` | Interpreter discovery found no suitable Python | Check OS, `PATH`, and Python locations via `raw` |
| `ModuleNotFoundError: No module named 'pymysql'` | Library missing in the interpreter **running the module** | Identify interpreter, then run `<python> -c 'import pymysql'` |
| `No module named 'boto3'` with `delegate_to: localhost` | EE/controller lacks SDK | Check Ansible's Python on controller/EE, not on EC2 |
| `ModuleNotFoundError: No module named 'apt'` | `python3-apt` missing or installed in another Python | Check `ansible.builtin.apt` docs and actual Debian/Ubuntu interpreter |
| `SyntaxError` inside `AnsiballZ_*.py` or `module_utils` | Python on managed host is too old for module/core version | Check Python requirements for exact `ansible-core` version |
| `couldn't resolve module/action 'vendor.collection.module'` | Collection missing/unfound on controller | Check `ansible-galaxy collection list` and `ansible-doc` |
| `UNREACHABLE`, SSH timeout, `Permission denied (publickey)` | Connection or authentication error, before Python | Check SSH, inventory, network, and login permissions |
| `ImportError` on one host only | Python environment, `PATH`, or library versions inconsistent | Compare `sys.executable` and imports between healthy and failing hosts |
| Task fails under `sudo/become` yet succeeds normally | Execution user's privileges, paths, or environment differ | Check `become` context, interpreter, file permissions, and dependencies |

Do not jump to conclusions just because `Python` appears in a stack trace. Distinguish **no Python**, **Python present but unsupported version**, **right Python missing a library**, and **module missing from collection**—because the remediation for each is different.

## 4. Branching Diagnostic Workflow

```mermaid
flowchart TD
    A["Ansible task failed"] --> B{"What type of error message?"}
    B -->|"SSH / UNREACHABLE"| C["Check network + auth first"]
    B -->|"Module/action not found"| D["Check collection and FQCN on controller/EE"]
    B -->|"Interpreter / SyntaxError / import"| E["Identify where module runs"]
    E -->|"Managed Linux"| F["Use raw to check Python path/version on host"]
    E -->|"localhost or delegate"| G["Check Python and SDK inside controller/EE"]
    F --> H{"Python valid and compatible?"}
    H -- No --> I["Bootstrap/select matching interpreter"]
    H -- Yes --> J["Test dependency import with exact interpreter"]
    G --> J
    J --> K{"Dependency present and right version?"}
    K -- No --> L["Install package in right place + right Python per policy"]
    K -- Yes --> M["Inspect traceback, permissions, versions, module logic"]
    I --> N["Ping/facts + read-only task"]
    L --> N
    M --> N
    N --> O{"Checks pass?"}
    O -- Yes --> P["Allow infrastructure changes"]
    O -- No --> A
```

When a playbook has many tasks, record **task name, host, action/module, delegation target, original error message, and runtime versions**. Avoid editing `group_vars/all.yml` when only a single host is broken: broad changes can impact healthy hosts.

## 5. Checking Controller and Versions First

Before logging into a host, identify the exact Ansible runtime executing:

```bash
ansible --version
ansible-config dump --only-changed
ansible-galaxy collection list

# Look up modules from the exact installed collections.
ansible-doc -t module ansible.builtin.ping
ansible-doc -t module ansible.builtin.apt
ansible-doc -t module community.mysql.mysql_user
```

`ansible --version` prints `ansible-core`, the Python running Ansible, the active config file, and collection search paths. Inside an EE container, this output reflects **the container**, not necessarily the Python or collections installed on the outer host.

`ansible-config dump --only-changed` reveals non-default settings, especially `INTERPRETER_PYTHON`, `DEFAULT_FORKS`, or connection options. Config is also affected by environment variables and CLI flags, so record the exact command run.

### Missing Module vs Missing Python Library

```text
ERROR! couldn't resolve module/action 'community.mysql.mysql_user'
```

This usually means the controller/EE cannot find collection `community.mysql`, the FQCN is misspelled, or the collection is outside loaded paths. Installing `PyMySQL` on the remote host **will not fix module name resolution**. Check `ansible-galaxy collection list` and `ansible-doc` first, then install/pin the proper collection in the approved runtime.

By contrast:

```text
ModuleNotFoundError: No module named 'pymysql'
```

The module was found and began executing, yet the interpreter running the module failed to import its driver. This relates to **Python packages and execution environment**, not necessarily a missing collection.

## 6. Interpreter Discovery and `ansible_python_interpreter`

### 6.1. Auto-Discovery Mechanism

For Linux/Unix managed nodes, Ansible attempts by default to discover an appropriate Python interpreter the first time a Python module runs on a host. Modern documentation highlights two primary modes:

- `auto`: discovers the interpreter and may warn when the fallback path could change if a newer Python is installed later.
- `auto_silent`: same discovery behavior without printing the warning.

Older `ansible-core` releases also had `auto_legacy`/`auto_legacy_silent`; **those modes were removed in `ansible-core` 2.21**. Before copying settings from older blog posts, check against your running version.

Example default in `ansible.cfg`:

```ini
[defaults]
interpreter_python = auto
```

Or specify an interpreter for a host group in inventory:

```yaml
# inventories/staging/group_vars/debian_servers.yml
---
ansible_python_interpreter: /usr/bin/python3
```

When an explicit path like `/usr/bin/python3` is set, Ansible **stops auto-discovering other paths for that host**. If that binary does not exist or its Python version is incompatible, an error occurs even if another Python exists elsewhere on the system.

**Do not pin an interpreter across all machines** in mixed-OS/version groups without a clear operational reason and verification. Set `ansible_python_interpreter` on specific groups or `host_vars` for individual exceptions.

### 6.2. Two Settings Commonly Confused

| Variable / Config | Affects | Example |
| --- | --- | --- |
| `ansible_python_interpreter` in inventory/vars | Python executing modules **on that host** | `/usr/bin/python3` or `/opt/app-venv/bin/python` |
| `interpreter_python` in `ansible.cfg` | Default discovery setting for hosts | `auto` |
| `ANSIBLE_PYTHON_INTERPRETER` | Environment setting affecting default interpreter | Use only when understanding precedence and CI environment |
| `ansible_playbook_python` | Python path running `ansible-playbook` on controller/EE | Use when invoking Python in the same control-node environment |
| `ansible_facts.python.executable` | Python path observed by remote facts | Available only after relevant facts are gathered |

`ansible_playbook_python` is **not** a substitute for `ansible_python_interpreter` on managed Linux hosts. For instance, if the controller runs `/opt/ee/bin/python` while the target only has `/usr/bin/python3`, setting the host's interpreter to the controller path makes no sense.

### 6.3. Why Discovered Python Warnings Are Not Always Errors

A warning may state that Ansible picked `/usr/bin/python3` and installing another Python later could alter discovery. When tasks succeed, this is usually informational regarding **environment stability**, not proof you must install another Python.

To lock down predictable results, standardize OS Python or pin a validated path per host group, re-testing after OS/image upgrades. Never switch to `auto_silent` simply to hide an uninvestigated runtime error.

## 7. Diagnosing Hosts Without Python Using `ansible.builtin.raw`

`ansible.builtin.raw` runs commands directly through the remote shell and needs no Python on managed Linux. It is the right tool when `ping`, `setup`, `command`, and standard modules fail due to missing Python.

### 7.1. Checking a Single Host with a Read-Only Command

Suppose the lab inventory contains `stage-app-01`:

```bash
# Confirm the exact host selected.
ansible-inventory -i inventories/staging/hosts.yml --graph

# raw requires no Python on the target host.
ansible -i inventories/staging/hosts.yml stage-app-01 \
  -m ansible.builtin.raw \
  -a 'command -v python3 || true; test -x /usr/bin/python3 && /usr/bin/python3 --version || true'
```

Shell syntax using `;`, `||`, and `&&` assumes a Linux target with a POSIX shell. This is **not** verbatim syntax for Windows/PowerShell or network routers.

To check a specific virtual environment as well:

```bash
ansible -i inventories/staging/hosts.yml stage-app-01 \
  -m ansible.builtin.raw \
  -a 'ls -l /usr/bin/python3 /opt/automation/venv/bin/python 2>/dev/null || true'
```

Use `--limit` or target a single host; avoid blasting diagnostic commands across production inventories.

### 7.2. Distinguishing `raw` Outcomes

| `raw` Result | Initial Interpretation | Action |
| --- | --- | --- |
| `/usr/bin/python3` exists and runs | Host has Python at that path | Check version and test `ping` |
| Python at `/opt/automation/venv/bin/python` but no `/usr/bin/python3` | Host has Python at a non-default path | Pin interpreter to that path if supported |
| No valid Python path found | Minimal host/container image may lack Python | Bootstrap per OS policy in lab |
| `raw` also reports `UNREACHABLE` | Likely SSH/network/auth issue | Fix connectivity first; do not conclude missing Python |
| `raw` succeeds yet `ping` fails | Interpreter/discovery/version or module payload issue | Read `ping` error message and chosen interpreter |

`raw` has **unsupported check mode and diff mode** compared to standard modules. When using it to install packages, do not assume `--check` safely simulates shell commands; the task may simply be skipped in check mode.

## 8. Bootstrapping Python on Minimal Linux Hosts

This is a **state-changing step**. Perform it only after confirming the OS, package repositories, `become` rights, and host list in an authorized environment. Never install packages onto network appliances, read-only containers, or production hosts outside an approved change window.

### 8.1. Example for Verified Debian/Ubuntu Lab Hosts

`playbooks/bootstrap-python-debian.yml`:

```yaml
---
- name: Install Python on Debian/Ubuntu lab hosts
  hosts: debian_bootstrap_lab
  gather_facts: false
  become: true
  serial: 1
  tasks:
    - name: Check system Python path without needing Python
      ansible.builtin.raw: test -x /usr/bin/python3
      register: python_check
      changed_when: false
      failed_when: false

    - name: Install only when system Python is absent
      ansible.builtin.raw: >-
        apt-get update -qq &&
        DEBIAN_FRONTEND=noninteractive apt-get install -y python3 python3-apt
      when: python_check.rc != 0
      register: python_install
      changed_when: python_install.rc == 0

    - name: Verify Ansible can run a Python module
      ansible.builtin.ping:
```

The `debian_bootstrap_lab` inventory group must **contain only verified Debian/Ubuntu hosts**, and if needed set `ansible_python_interpreter: /usr/bin/python3` for that group. The preceding `raw` steps have no Python dependency; once Python is installed, `ansible.builtin.ping` validates Python module execution.

`apt-get` is invoked directly because `ansible.builtin.apt` cannot be relied upon before Python exists. `python3-apt` is helpful for subsequent `apt` tasks. Newer `ansible-core` releases include additional dependency handling in `ansible.builtin.apt` for certain cases; do not skip verifying the interpreter based on that behavior, as it varies by version.

**Important caveat:** `failed_when: false` on the path check only captures "file does not exist" as data; it **does not turn connection errors into success**. Bootstrapping requires network/package repository access and root rights; if installation fails, the playbook must stop. Do not use `--check` as a realistic validation for `raw`.

### 8.2. RHEL-Family and `platform-python`

Some RHEL-family distributions place system Python at specialized paths like `/usr/libexec/platform-python`. Exact paths depend on distro and version; never assume all RHEL hosts share one interpreter or create ad-hoc `/usr/bin/python` symlinks.

Recommended steps:

1. Use `raw` to check `python3`, `/usr/bin/python3`, `/usr/libexec/platform-python`, and versions.
2. Check Python requirements for your **exact `ansible-core` version**; an existing Python that is too old still cannot execute modules.
3. If supported by the OS, use the distro package manager to install supported Python within a change window (e.g., `dnf install -y python3 python3-libdnf` on matching systems).
4. Set `ansible_python_interpreter` only after confirming the real interpreter, avoiding forcing a Python lacking OS management bindings.

### 8.3. When Not to Bootstrap

If the target is an immutable container, router/switch, embedded appliance, software-restricted host, or Windows machine, adding Python solely to "make Ansible stop complaining" may be architecturally wrong. Choose **platform-appropriate modules/connection plugins**, or execute API tasks from the controller rather than forcing Python modules onto the device.

## 9. Verifying the Python Ansible Actually Uses

Once connectivity works, test:

```bash
# Not ICMP; runs a Python module on the target host.
ansible -i inventories/staging/hosts.yml stage-app-01 \
  -m ansible.builtin.ping

# Facts can only be gathered once a working interpreter is active.
ansible -i inventories/staging/hosts.yml stage-app-01 \
  -m ansible.builtin.setup -a 'gather_subset=min'
```

`"ping": "pong"` proves Ansible executed the probe module; it **does not prove** the host has `pymysql`, `psycopg`, or optional collection libraries.

### Using Facts to Inspect the Interpreter

A read-only playbook:

```yaml
---
- name: Inspect managed host Python
  hosts: linux_lab
  gather_facts: false
  tasks:
    - name: Gather minimal facts
      ansible.builtin.setup:
        gather_subset:
          - min

    - name: Display Python executable from facts
      ansible.builtin.debug:
        msg: >-
          host={{ inventory_hostname }}
          python={{ ansible_facts.python.executable | default('missing-fact') }}
```

`ansible_facts.python.executable` reflects the Python seen by the facts module. Depending on environment/version, discovery results may be stored in internal facts or host variables; cross-check with `-vvv` or an interpreter probe task when needed rather than guessing from an SSH user's `which python3`.

**Do not dump all facts into CI logs** if inventory/hosts hold sensitive data. Print only the fields needed for diagnostics and restrict access to production logs.

## 10. Missing Python Libraries: Check the Exact Interpreter

Suppose `community.mysql.mysql_user` reports:

```text
The PyMySQL (Python 2.7 and Python 3.X) or MySQLdb (Python 2.X) module
is required for this Ansible module
```

This is an **example dependency message**; exact wording varies by collection. Running `pip3 install pymysql` on the controller **will not** fix it if the module actually runs on `db-01` under `/usr/bin/python3` or `/opt/automation/venv/bin/python`.

### 10.1. Import Diagnostic Workflow

1. Read the module docs to see the required library name and where the module runs.
2. Identify `ansible_python_interpreter` or the discovered interpreter.
3. Run `-c 'import ...'` using that exact Python, checking `sys.executable` and version.
4. If import fails, install the package into **that exact Python environment** via the approved package manager/venv.
5. Re-run the import check and a read-only Ansible task before running state changes.

Example check on a Linux host via `raw`:

```bash
ansible -i inventories/staging/hosts.yml db-lab-01 \
  -m ansible.builtin.raw \
  -a "/usr/bin/python3 -c 'import sys; print(sys.executable); import pymysql; print(pymysql.__version__)'"
```

If the module's real Python interpreter is `/opt/automation/venv/bin/python`, **substitute that exact path in the check**. Only once output confirms `sys.executable` is the intended interpreter and `import pymysql` fails should you remediate the dependency.

### 10.2. Avoid Running `pip` into the Wrong Environment

```bash
# For inspecting the environment only on hosts you are authorized to manage.
/usr/bin/python3 --version
/usr/bin/python3 -m pip --version
/usr/bin/python3 -m pip show PyMySQL

# If the module runs in another virtualenv, inspect that exact virtualenv:
/opt/automation/venv/bin/python -m pip show PyMySQL
```

Nothing guarantees that `pip3` in a shell points to the Python Ansible selects. `pip` can point to a user install, another virtualenv, or an interpreter unused during `become`. Moreover, on many modern distributions, system Python is marked **externally managed** (PEP 668): installing via `pip` into system Python may be blocked and is discouraged. Prefer **OS packages** or an organization-managed virtualenv/application environment.

If choosing a virtualenv to supply a module's library:

```yaml
# inventories/staging/host_vars/db-lab-01.yml
---
ansible_python_interpreter: /opt/automation/venv/bin/python
```

The path must exist and its Python version must be compatible with both `ansible-core` and the module's libraries. Do not share an application virtualenv if maintenance/packaging policy forbids it. For OS-management modules like `apt`/`dnf`, switching to a virtualenv can break system bindings even when application libraries are present.

### 10.3. Example Dependency Check Before a State-Changing Module

```yaml
---
- name: Verify PyMySQL only on lab database hosts
  hosts: db_lab
  gather_facts: false
  tasks:
    - name: Run import check using inventory-specified interpreter
      ansible.builtin.command:
        argv:
          - "{{ ansible_python_interpreter }}"
          - -c
          - "import pymysql; print('PyMySQL import OK')"
      changed_when: false
      register: driver_check

    - name: Print non-sensitive check result
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }}: {{ driver_check.stdout }}"
```

This playbook assumes `ansible_python_interpreter` is **explicitly set** in inventory. Under `auto` mode, that variable may be `auto` or unset, in which case it cannot be invoked as an executable path. Confirm the actual path from facts first or use a verified path for read-only checks.

Because `ansible.builtin.command` itself runs as a Python module on the managed host, it **cannot replace `raw`** when Python is completely absent.

## 11. When Modules Run on the Controller or Execution Environment

Suppose you run `amazon.aws.ec2_instance_info` with `hosts: localhost` or `delegate_to: localhost`. The module needs `boto3`/`botocore` inside the **controller/EE** Python, not on the EC2 instances listed by the API. Likewise, `kubernetes.core.k8s` typically runs in the control environment and needs the Kubernetes Python client there.

### 11.1. Inspecting the Control Node Interpreter

```yaml
---
- name: Diagnose controller Python SDK
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Print Python path running Ansible
      ansible.builtin.debug:
        var: ansible_playbook_python

    - name: Check boto3 inside Ansible's exact Python
      ansible.builtin.command:
        argv:
          - "{{ ansible_playbook_python }}"
          - -c
          - "import boto3; print(boto3.__version__)"
      changed_when: false
```

If `import boto3` fails inside an EE, installing Boto3 on the **outer laptop host** will not help. Build/use an EE containing tested Python SDK versions compatible with the module/collection. Similarly, in a CI virtualenv, dependencies must be installed in **the same virtualenv** as Ansible.

### 11.2. With `delegate_to`, Inspect the Delegation Context

```yaml
- name: Query EC2 info from controller rather than on each EC2 host
  amazon.aws.ec2_instance_info:
    region: ap-southeast-1
    filters:
      "tag:Environment": staging
  delegate_to: localhost
  run_once: true
  register: ec2_info
```

This is an illustrative task snippet requiring a playbook with proper AWS inventory/credentials. `delegate_to: localhost` executes the module on the controller. `run_once` applies within the play/batch scope; with `serial` it typically executes **once per batch**, not strictly once across the whole campaign.

In playbooks using delegation, inspect the interpreter of the **delegated** host; interpreter variables are evaluated in the delegation context. Never blindly install an SDK onto the original target host merely because its hostname appears first on the error line.

### 11.3. Packaging Dependencies into an EE

A project can manage dependencies via input files for `ansible-builder`, for example:

```yaml
# execution-environment.yml — illustrative Builder v3 structure
---
version: 3
dependencies:
  galaxy: requirements.yml
  python: requirements.txt
```

```yaml
# requirements.yml — replace version with an organization-approved release
---
collections:
  - name: amazon.aws
    version: "<TESTED_VERSION>"
```

```text
# requirements.txt — example package names; pin actual versions in production
boto3
botocore
```

The files above are for learning structure. `<TESTED_VERSION>` is a placeholder and **cannot be built verbatim**. In real environments, pin `ansible-core`/collections/Python SDKs, choose a trusted base image, and verify SDK paths when running the final image. Installing packages via Dockerfile outside Ansible's actual Python environment can still leave two separate Pythons.

## 12. Specifics of `ansible.builtin.apt` and System Python

On Debian/Ubuntu, `ansible.builtin.apt` depends on `python3-apt` bindings. For example:

```yaml
- name: Ensure curl is present on Debian/Ubuntu
  ansible.builtin.apt:
    name: curl
    state: present
    update_cache: false
```

If the active interpreter is a virtualenv lacking the OS `apt` library, the module may report `python3-apt` missing even though it is installed in system Python. Some Ansible versions can locate a system-owned interpreter or auto-install dependencies under certain module conditions; do not skip verification based on that.

Recommended resolution flow:

1. Confirm the managed node is genuinely Debian/Ubuntu.
2. Read `ansible-doc -t module ansible.builtin.apt` for requirements and behavior in your core version.
3. Verify `/usr/bin/python3` can import `apt`, for example:

   ```bash
   /usr/bin/python3 -c "import apt; print('python3-apt OK')"
   ```

4. If missing, install the OS package `python3-apt` through approved package management.
5. Consider using `/usr/bin/python3` for OS-management tasks rather than an app-specific virtualenv interpreter.
6. Re-run a read-only check or `apt` task in the lab to confirm.

Starting in `ansible-core` 2.19, `ansible.builtin.apt` includes an `auto_install_module_deps` option that can help handle missing libraries under certain conditions. Check your version and operational policy before enabling/disabling it. Never assume every module auto-installs dependencies the same way.

## 13. Python Version Incompatible with `ansible-core`

Having Python installed does not guarantee it is recent enough or compatible. When a newer `ansible-core` manages older Linux hosts, transferred modules may use syntax or standard library features that an older Python cannot parse, leading to `SyntaxError`, `ImportError`, or `module_utils` failures.

**There is no single fixed Python version threshold across all Ansible releases.** Consult the **Control Node Requirements** and **Managed Node Requirements** tables for your **exact `ansible-core` version**.

### Distinguishing Version Mismatch from Missing Packages

- `ModuleNotFoundError: No module named 'pymysql'`: check libraries in the selected interpreter first.
- `SyntaxError` while Python parses module code sent by Ansible: check Python version and `ansible-core`/collection compatibility first.
- `ImportError` of a specific symbol in an installed library: may indicate an **SDK version mismatch** or dependency conflict rather than a completely missing package.
- SSH user's `python3 --version` differs from Ansible's chosen interpreter: never judge compatibility from the default shell Python alone.

If a managed host only has a Python version no longer supported by your current `ansible-core`, options include:

1. Upgrade to an organization-supported Python runtime on the host.
2. Run a **supported** `ansible-core`/EE version for that system under a reviewed transition plan.
3. Use APIs or platform-appropriate management methods if Python modules cannot run.

Never arbitrarily downgrade Ansible organization-wide or point `/usr/bin/python` symlinks at random interpreters just to make errors vanish. Weigh security, supported lifecycle, and impact on other hosts.

## 14. Commonly Confused Real-World Cases

### 14.1. One Host with Two Python Interpreters

Suppose `db-lab-01` has:

```text
/usr/bin/python3                     # Operating system Python
/opt/automation/venv/bin/python      # Automation virtualenv Python
```

PyMySQL is installed only in the virtualenv, yet inventory sets `ansible_python_interpreter: /usr/bin/python3`. The MySQL task reports missing `pymysql`. Two valid fixes exist: install the driver into the selected interpreter per policy, or select the virtualenv interpreter **if compatible with all modules used by the playbook**. Never fix it by running `pip install` inside a third virtualenv.

### 14.2. Execution Environment Differs from Laptop

A laptop has `boto3`, yet Controller/AWX uses an EE image lacking Boto3. Cloud API jobs fail in AWX while succeeding from the laptop. The difference is **image/runtime**; pin the SDK in the EE and verify with a diagnostic job inside that exact EE.

### 14.3. SSH Succeeds Yet `ping` Fails

SSH proves only basic connection and authentication, not that Python modules can run. Use `raw` to inspect paths and versions. If a compatible Python already exists yet inventory pinned `/usr/bin/python` incorrectly, fix the scoped `ansible_python_interpreter` instead of installing a second Python.

### 14.4. Routers/Network Devices Lack Python

For Cisco IOS/Arista EOS/Junos, playbooks typically use `ansible.netcommon.network_cli`, `httpapi`, or `netconf` alongside platform collection modules. Do not use Linux-style `ansible.builtin.ping` as the primary check and never attempt `apt install python3` on a router. If `ncclient` is reported missing, install it in the controller/EE Python running the NETCONF plugin per module requirements.

### 14.5. Ansible Vault Fails—Not a Python Issue

Messages like `Decryption failed`, `Attempting to decrypt but no vault secrets found`, or `ERROR! Attempting to decrypt...` usually involve decryption keys, `vault-id`, or how secrets are supplied to the EE. **Do not change `ansible_python_interpreter`** to troubleshoot Vault errors. Check the Vault password source, `vault-id`, mounts, and container file read permissions without printing secrets to logs.

## 15. Pre-Rollout Checks Before Multi-Host Remediation

A safe operational workflow:

```text
1. Confirm exact inventory + --list-hosts + --limit one failing host
2. Gather ansible-core/EE/Python versions and redacted traceback
3. Use raw on Linux when Python modules cannot run
4. Identify discovered or inventory-selected interpreter
5. Check imports with exact interpreter at actual execution location
6. Fix at narrowest scope: host_vars, group_vars, EE, or package
7. Re-test ping/setup/read-only module on failing host
8. Compare healthy host vs failing host
9. Test in lab/staging, --syntax-check, --check where supported
10. Roll out in small production batches once verified
```

Commands to verify target scope:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/verify-python.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/verify-python.yml --syntax-check

# Run read-only diagnostic playbook on one selected host.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/verify-python.yml --limit stage-app-01
```

`verify-python.yml` is just an example name for a project diagnostic playbook. `--list-hosts` and `--syntax-check` **do not verify the remote interpreter**; only running actual probe tasks reveals the runtime outcome.

### Fields to Record in a Ticket or Report

| Field | Non-Sensitive Example |
| --- | --- |
| Host/group | `stage-app-01` / `app_servers` |
| Task/module | `community.mysql.mysql_user` |
| Connection/delegation | SSH to host or `delegate_to: localhost` |
| Controller runtime | `ansible-core` version and EE image digest |
| Target interpreter | `/usr/bin/python3` |
| Python version | Actual output from `python --version` |
| Missing import | `pymysql`, `boto3`, or `apt` |
| Change applied | Installed package in target Python or fixed inventory path |
| Verification result | `ping` PASS, import PASS, read-only task PASS |

Never copy full `ansible-inventory --host`, `-vvvv` dumps, or tracebacks containing passwords/API tokens into public tickets. Limit verbosity, apply `no_log: true` on tasks handling sensitive data, and store diagnostic logs in access-controlled storage.

## 16. "Quick Fixes" to Avoid

| Risky Practice | Why It Is Wrong | Alternative |
| --- | --- | --- |
| Running `pip3 install ...` on controller for every import error | Module may actually run on managed host | Identify module execution location and exact interpreter |
| Setting `ansible_python_interpreter: /usr/bin/python3` for all hosts | Hosts with other OSes or paths will break | Pin per verified group or use discovery |
| Creating `/usr/bin/python` symlink to a newer Python | Can break OS/app scripts and mask version bugs | Use inventory variable; install distro-supported Python |
| Using `pip --break-system-packages` in production | Can corrupt OS package management | Use OS packages or managed virtualenvs |
| Downgrading `ansible-core` untested for old host Python | Drops security fixes and breaks other module compatibility | Follow an approved interpreter upgrade/support plan |
| Removing `gather_facts` after `setup` fails and ignoring it | Downstream tasks may still need Python | Use `gather_facts: false` only for `raw` bootstrap, then verify |
| Treating `ansible.builtin.ping` as an ICMP check | It requires a Python module on Linux | Separate SSH network checks from module execution |
| Running `-vvvv` and publishing full logs | Can expose inventory/secrets | Extract only needed details and control viewer access |
| Adding Python to immutable network appliances | Wrong platform model | Use network collection modules and controller-side deps |
| Installing SDKs into a live container without rebuilding EE | Changes vanish on next run | Pin dependencies in EE build and release a new image |

## 17. Hands-On Exercises

### Exercise 1 — Classify Errors

Given `/usr/bin/python: not found`, `No module named 'boto3'` in a `delegate_to: localhost` task, `couldn't resolve module/action`, and `SyntaxError` in module code, specify for each:

1. Is the failure likely on the controller or managed host?
2. Which tool/command is the first diagnostic step?
3. What conditions must be met before installing a library or changing Python?

### Exercise 2 — Analyze Two Pythons on One Host

A lab host has `/usr/bin/python3` and `/opt/automation/venv/bin/python`; `pymysql` exists only in the virtualenv, while inventory points to `/usr/bin/python3`. Write two `raw` import-check commands (one per path) and propose where `ansible_python_interpreter` should be pinned if appropriate.

### Exercise 3 — Minimal Debian/Ubuntu Bootstrap

On an authorized lab VM, prepare a `debian_bootstrap_lab` inventory group and use the playbook from Section 8 to install `python3` and `python3-apt` if missing. Compare `raw` output before and `ping` after, noting why `gather_facts: false` is required.

### Exercise 4 — Missing SDK in an EE

In a lab EE lacking Boto3, run a read-only `localhost` playbook importing `boto3`. Explain why installing Boto3 on the outer host or an EC2 instance does not fix it. Describe updating dependency files, rebuilding the image, pinning versions, and verifying inside the new EE.

### Exercise 5 — `apt` Error with a Virtualenv

Suppose a Python venv runs `ping` cleanly yet `ansible.builtin.apt` reports missing `apt`. Identify where `python3-apt` may reside, how to run `/usr/bin/python3 -c 'import apt'`, and how to choose an interpreter for OS-management tasks without breaking other modules.

### Exercise 6 — Scope-Control Workflow

Out of 80 hosts, 3 fail interpreter discovery after an OS upgrade. Propose a diagnostic plan using per-host `--limit`, comparing healthy vs failing hosts, inspecting `ansible-config dump`, and recording results before modifying shared `group_vars`.

### Self-Assessment Questions

1. Why can `ansible.builtin.ping` still fail even when SSH succeeds?
2. How does `ansible_python_interpreter` differ from `ansible_playbook_python`?
3. Why might running `pip3 show pymysql` on a host not reflect the Python Ansible actually uses?
4. How is `ansible.builtin.raw` helpful when Python is missing, and what are its limitations?
5. Why is `gather_facts: false` needed when bootstrapping minimal hosts without Python?
6. If `amazon.aws.ec2_instance_info` lacks `boto3` on `localhost`, where should the library be installed?
7. How does missing `community.mysql` in collections differ from missing `pymysql`?
8. Why should you check `ansible-core`/Python compatibility instead of trying to fix a `SyntaxError` by installing extra SDKs?
9. Why might `ansible.builtin.apt` fail to find `python3-apt` even when the OS package is installed?
10. Which details should be recorded to reproduce a failure without leaking secrets?

## 18. Diagnostic Takeaways

Investigating Python issues in Ansible works best in sequence: **determine where the module runs → identify the active interpreter → check version → test dependency import inside that exact interpreter → apply the narrowest fix → re-run a read-only task**. `raw` helps bootstrap Linux hosts lacking Python, while `ansible_python_interpreter` pins an explicit path when discovery falls short. For modules running on `localhost` or in an EE, install dependencies in the exact Python running Ansible and build reproducible runtimes rather than modifying unrelated managed nodes.

Before broad rollouts, always verify inventory, connections, `ansible-core`/collection versions, Vault permissions, and task scope. The ultimate goal is not "hiding error messages," but **an Ansible configuration that is explainable, verifiable, and stable across many hosts**.

### Official References

- [Ansible — Interpreter Discovery](https://docs.ansible.com/projects/ansible/latest/reference_appendices/interpreter_discovery.html)
- [Ansible — Configuration Settings: INTERPRETER_PYTHON](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
- [Ansible — Installing Ansible: control and managed node requirements](https://docs.ansible.com/projects/ansible/latest/installation_guide/intro_installation.html)
- [Ansible — `ansible.builtin.raw` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/raw_module.html)
- [Ansible — `ansible.builtin.ping` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ping_module.html)
- [Ansible — `ansible.builtin.setup` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html)
- [Ansible — `ansible.builtin.apt` requirements](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/apt_module.html)
- [Ansible — `community.mysql.mysql_user` module](https://docs.ansible.com/projects/ansible/latest/collections/community/mysql/mysql_user_module.html)
- [Ansible — `amazon.aws.ec2_instance_info` module](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/ec2_instance_info_module.html)
- [Ansible — Managing execution environments](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/index.html)
- [Ansible — Controller-side vs managed-node dependencies in Execution Environments](https://docs.ansible.com/projects/ansible/latest/collections/community/general/docsite/guide_ee.html)
- [Ansible — Using Variables and Precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — Debugging Connection Issues](https://docs.ansible.com/projects/ansible/latest/network/user_guide/network_debug_troubleshooting.html)
