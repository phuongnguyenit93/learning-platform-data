# Distinguishing Collection Dependencies from Python Libraries and System Packages

When building Ansible playbooks to configure multiple hosts, a very common error is **installing a collection and still having tasks fail**. The cause may be a missing Python library, a missing operating system command or service, or having the right package installed in the **wrong execution location**. These three dependency layers have distinct roles, distinct installation methods, and must be managed separately.

Within the **Collections** chapter, this lesson helps you determine exactly what an Ansible component requires, where it must be installed, and how to declare dependencies so playbooks, roles, inventory, Vault, modules, and Jinja2 plugins operate consistently from developer machines to production environments.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **Ansible collections**, **Python libraries**, and **system packages** by their function and management tools.
- Determine whether a dependency belongs on the **control node**, inside the **Execution Environment (EE)**, or on the **managed node**.
- Read error messages to pinpoint the missing dependency layer, avoiding misguided installs with `ansible-galaxy`, `pip`, or `apt/dnf`.
- Organize `requirements.yml` for collections, `requirements.txt` for Python, and `bindep.txt` for EE system packages.
- Write verifiable infrastructure preparation workflows that reduce drift across hosts and deployments.

## 2. Three Dependency Types: Where Do They Differ?

| Dependency Type | What Does It Provide? | Examples | Common Tools |
| --- | --- | --- | --- |
| **Ansible collection** | Modules, roles, lookup plugins, filter plugins, inventory plugins, docs, etc. for Ansible | `ansible.posix`, `community.general`, `kubernetes.core` | `ansible-galaxy collection install` |
| **Python library** | Python code imported by modules/plugins to call APIs, process data, or talk to services | `kubernetes`, `hvac`, `requests`, `boto3` | `python -m pip install`, OS Python package managers, EE |
| **System package** | Executables, native libraries, daemons, services, admin tools, and distro-packaged components | `firewalld`, `git`, `openssh-client`, distro-packaged Python bindings | `apt`, `dnf`, `yum`, `ansible.builtin.package`, EE |

**A collection is not a Python package.** Installing `kubernetes.core` via `ansible-galaxy` lets Ansible locate the collection's modules, but does not mean the Python environment has the `kubernetes` library. Conversely, `pip install kubernetes` does not provide the Ansible modules inside `kubernetes.core`.

**A Python library is not a system package.** A system package may contain Python bindings (such as `python3-firewall`), but those are managed by the distro and installed into a specific Python environment. A Python package installed via `pip` does not create or start system services like `firewalld`.

> Quick diagnostic rule: "**Can Ansible find the plugin?**" is a question about collections; "**Can the plugin import the library?**" is a question about Python; "**Does the host have the required command, native library, or service?**" is a question about the operating system.

## 3. Most Important: Dependencies Must Exist in the Right Execution Location

Distinguish the **control node** and the **managed node**:

~~~text
                  CONTROL NODE
        +-------------------------------+
        | ansible-playbook / EE          |
        | - ansible-core                 |
        | - collections (module/plugin)  |
        | - controller Python            |
        | - lookup/filter/action plugins |
        +---------------+---------------+
                        |
          SSH/WinRM/connection plugin
                        |
          +-------------v-------------+
          |        MANAGED NODE       |
          | - target interpreter      |
          | - Python used by modules  |
          | - packages, binaries, daemons |
          +---------------------------+
~~~

An Ansible task does not necessarily run entirely on a single machine:

1. **Ansible parses the playbook and locates modules/plugins** from collections in the control environment.
2. **Lookup, filter, and many action plugins** execute on the controller side; the Python libraries they import generally need to exist in the controller's Python or inside the EE running Ansible.
3. **Most Python modules managing Linux over SSH** are transferred to the managed node to execute; the Python libraries those modules import generally must exist in the Python environment on the **managed node**.
4. **OS commands and services** must be present on the host actually invoking them. A task using `become: true` still runs on the managed node—it only changes execution privileges.
5. With `delegate_to: localhost`, the task is delegated to localhost; when running inside an EE, "localhost" is usually the Ansible execution container, not necessarily the physical host outside the container.

### Dependency Placement Table

| Component in Use | Where Should Dependencies Live? | Why? |
| --- | --- | --- |
| `ansible.posix.firewalld` (module) | Collection present in controller/EE Ansible environment | Ansible must resolve the module via its FQCN |
| Python bindings for `firewalld` | Python on the managed node where the module executes | The module interacts with `firewalld` on the target host |
| `firewalld` package and service | Managed node | The firewall is configured on the target host |
| `community.hashi_vault.hashi_vault` (lookup plugin) | Collection and required Python library on controller/EE | Lookups process data on the control side |
| `kubernetes.core.k8s` with `delegate_to: localhost` | Collection on controller/EE; Python Kubernetes client in the localhost Python executing the module | The module calls the Kubernetes API from the delegated host |
| A module running `git` on the managed node | `git` binary on the managed node, if required by module/task | The command executes on the target host |

**Exception to keep in mind:** modules executing on managed nodes is the common pattern for Linux over SSH, not a universal rule for every plugin or connection type. Always check the **Requirements** section of the specific module/plugin and check whether the task uses `delegate_to`, `connection: local`, or runs in an EE.

## 4. Collection Dependencies: What `ansible-galaxy` Manages

A collection is an Ansible content distribution unit named `namespace.collection`. Modules should be called by their Fully Qualified Collection Name (FQCN):

~~~yaml
- name: Open port 8080 in firewalld
  ansible.posix.firewalld:
    port: 8080/tcp
    permanent: true
    immediate: true
    state: enabled
~~~

Here:

- `ansible` is the namespace, `posix` is the collection, and `firewalld` is the module.
- `ansible.builtin.package` is built into `ansible-core`, requiring no external collection download just to use that module.
- Collections included in the community `ansible` package are not automatically present if you install only `ansible-core`. Declare and verify the collections your project actually needs.

Create `requirements.yml` for collections:

~~~yaml
---
collections:
  - name: ansible.posix
    version: ">=1.0.0"
  - name: community.hashi_vault
  - name: kubernetes.core
~~~

Install collections into the Ansible environment:

~~~bash
ansible-galaxy collection install -r requirements.yml

# View collections discovered by Ansible
ansible-galaxy collection list

# View documentation for a specific module/plugin
ansible-doc -t module ansible.posix.firewalld
ansible-doc -t lookup community.hashi_vault.hashi_vault
~~~

Version bounds such as `>=1.0.0` only illustrate syntax; real projects should select compatibility ranges and pin exact versions per release policy. If Ansible runs inside a container/EE, ensure the collections are also included inside that environment or its configured collection paths.

### 4.1. Dependencies Between Collections

A collection can declare **other collections** in its release metadata (such as the `dependencies` key in `galaxy.yml`). When installing via tools that resolve dependencies, Ansible Galaxy can install those related collections automatically.

However, this **does not** mean `ansible-galaxy` runs `pip install` for Python SDKs or `dnf install` for OS daemons. The three ecosystems use separate dependency resolvers.

### 4.2. When to Suspect a Missing Collection

Common symptoms:

- Errors like "couldn't resolve module/action" when Ansible parses a task.
- `ansible-doc -t module namespace.collection.module` cannot find the module.
- A playbook works on a developer workstation but reports missing plugins in CI.

Resolution: verify the **FQCN**, collection version, `collections_paths` / Ansible environment settings, and then install the collection in the controller/EE. Never try to fix a "module not found" error by installing a similarly named Python package.

## 5. Python Library Dependencies: Considering Plugins and Interpreters

Python libraries are code imported by a module or plugin at runtime. Where they need to exist depends on **where the Python code executes**.

### 5.1. Plugins Running on the Controller

For example, the HashiCorp Vault lookup plugin in `community.hashi_vault` may require the Python library `hvac` in the **controller/EE Python**:

~~~bash
# Two separate dependency layers
ansible-galaxy collection install community.hashi_vault
python -m pip install hvac

# Check the Python environment used by this command
python -m pip show hvac

# View specific requirements of the lookup plugin
ansible-doc -t lookup community.hashi_vault.hashi_vault
~~~

If `hvac` is installed in a different virtual environment from the one running Ansible, the plugin will still report a missing library. Avoid forcing direct installs into OS-managed system Python; prefer virtual environments, EEs, or distro-supported packages.

**Security note:** this example only illustrates dependency layers. Never hardcode Vault access tokens in source code, `requirements.yml`, or shell commands saved in history; use Ansible Vault or a proper secrets provider and protect logs.

### 5.2. Modules Running on Managed Nodes

A module may import Python libraries on the **managed node**. In that case, `pip install` on the controller does not help. Even when the target host has the library, Ansible still fails if it invokes a **different interpreter**.

For example:

~~~yaml
# inventory.yml
all:
  children:
    app_servers:
      hosts:
        app01.example.internal:
          ansible_python_interpreter: /usr/bin/python3
~~~

If the module executes with `/usr/bin/python3`, required libraries must be importable from that interpreter. A package installed only inside `/opt/app/.venv/bin/python` is not automatically available to `/usr/bin/python3`.

Verify on the managed node using the exact selected interpreter:

~~~bash
/usr/bin/python3 -m pip show <package-name>
/usr/bin/python3 -c "import <module_name>; print(<module_name>.__file__)"
~~~

Replace the placeholders above with the actual distribution package and import module names. `pip show` uses the distribution package name; the Python `import` name sometimes differs from the package name. If the system Python is locked against pip modifications by the distro (such as an *externally managed environment*), use OS packages or configure a dedicated interpreter/virtual environment rather than forcing `pip` to overwrite system files.

### 5.3. `ansible.builtin.pip` Must Also Run on the Right Host

Example showing installing a Python package on managed nodes:

~~~yaml
- name: Install Python library needed by modules on target hosts
  hosts: app_servers
  become: true
  tasks:
    - name: Install Python dependency inside a prepared virtual environment
      ansible.builtin.pip:
        name: requests
        virtualenv: /opt/automation/venv
        state: present
~~~

Prerequisite: the virtual environment and tools required to create/manage it must be available for that OS environment. A package inside `/opt/automation/venv` supports only modules using that corresponding interpreter; **it does not automatically change** `ansible_python_interpreter`. When designing real deployments, verify compatibility among the interpreter, package, and module before choosing the installation method.

## 6. System Package Dependencies: Tools, Bindings, and Services

OS-layer dependencies can include:

- **Programs:** `git`, `rsync`, `tar`, or a CLI called by a task.
- **Daemons/services:** `firewalld`, `nginx`, `postgresql`, etc.
- **Native libraries or distro-provided Python bindings:** such as `python3-firewall` on some RHEL-family operating systems.
- **Infrastructure components:** CA certificates, network utilities, D-Bus services, or system libraries tied to a module.

In playbooks, prefer distro-agnostic package modules when possible:

~~~yaml
- name: Install OS packages on managed Linux hosts
  hosts: linux_servers
  become: true
  tasks:
    - name: Ensure git is present on managed nodes
      ansible.builtin.package:
        name: git
        state: present
~~~

`ansible.builtin.package` invokes the appropriate package manager on the target host. Package names can vary across Debian, Ubuntu, RHEL, Fedora, and OS versions; some packages require extra repositories. In those cases, use OS-family variables or dedicated package manager modules rather than assuming one package name list works everywhere.

**You cannot substitute** an OS daemon by installing a similarly named Python SDK. For instance, having Python bindings to control a firewall does not ensure the `firewalld` service is installed and running on the managed node.

## 7. End-to-End Example: Opening a Port with `ansible.posix.firewalld`

Suppose an operations team configures several **Rocky Linux / RHEL-compatible** hosts whose repositories contain `firewalld` and its Python bindings. The task requires **two dependency layers on two sides**:

1. Controller/EE needs the `ansible.posix` collection so Ansible can resolve the `ansible.posix.firewalld` module.
2. Managed nodes need the `firewalld` service active and the Python bindings used by the module (typically distro-packaged as `python3-firewall`).

### 7.1. Declare and Install the Collection on the Controller

~~~yaml
# requirements.yml
collections:
  - name: ansible.posix
~~~

~~~bash
ansible-galaxy collection install -r requirements.yml
~~~

### 7.2. Prepare Packages and Service on the Managed Node

~~~yaml
# firewall.yml - Example for distros providing these two packages
- name: Prepare and configure firewall on compatible Linux hosts
  hosts: firewalls
  become: true
  gather_facts: true

  tasks:
    - name: Install firewalld and Python bindings for firewalld
      ansible.builtin.package:
        name:
          - firewalld
          - python3-firewall
        state: present

    - name: Enable and start firewalld
      ansible.builtin.service:
        name: firewalld
        enabled: true
        state: started

    - name: Allow TCP 8080
      ansible.posix.firewalld:
        port: 8080/tcp
        permanent: true
        immediate: true
        state: enabled
~~~

Test commands once a valid inventory connection is configured:

~~~bash
ansible-playbook -i inventory.yml firewall.yml --syntax-check
ansible-playbook -i inventory.yml firewall.yml --check --diff
~~~

**Task-by-task explanation:**

- `ansible-galaxy` prepares the **collection** before Ansible parses the playbook.
- `ansible.builtin.package` installs **OS packages** on each target host.
- `ansible.builtin.service` ensures the **OS service** is running.
- `ansible.posix.firewalld` uses the collection's Ansible code and the target host's firewalld capabilities to update firewall configuration.

This illustrates compatible distros; actual binding package names, interpreter paths, and service names must be checked against your target OS. Do not conclude from a passing `--check` run that all package installs and service starts will succeed when applied live: check mode has module-specific limits, and later tasks may depend on state that check mode did not alter.

## 8. Reverse Case: Kubernetes Module Running on the Controller

When managing Kubernetes from the control node, you can execute `kubernetes.core.k8s` on localhost and call the Kubernetes API from there:

~~~yaml
- name: Check Kubernetes access from the control environment
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Read default namespace info
      kubernetes.core.k8s_info:
        api_version: v1
        kind: Namespace
        name: default
      register: namespace_result

    - name: Display number of namespaces returned
      ansible.builtin.debug:
        msg: "{{ namespace_result.resources | length }}"
~~~

With this execution pattern, distinguish:

- **Collection:** `kubernetes.core` present in the active Ansible environment.
- **Python SDK:** the Python `kubernetes` package and any other Python libraries required by **that exact module version** must exist in the **Python running the module on localhost/EE**.
- **External infrastructure:** reachable Kubernetes API endpoint with valid credentials and permissions. Do not assume having the SDK grants cluster access.

Inspecting the layers:

~~~bash
ansible-galaxy collection list
ansible-doc -t module kubernetes.core.k8s_info
python -m pip show kubernetes
ansible-playbook -i localhost, kubernetes-info.yml --check
~~~

If you move the task to execute directly on a remote host, the Python SDK location must move to **wherever the module actually runs**. The same FQCN does not guarantee Python dependencies always belong on the controller or always on the managed node.

## 9. Managing All Three Dependency Layers Reproducibly

An Ansible project can use a clean layout like this:

~~~text
ansible-project/
├── inventory.yml
├── site.yml
├── requirements.yml          # Ansible collections/roles
├── requirements.txt          # Controller/EE Python packages
├── bindep.txt                # Controller/EE OS packages
└── execution-environment.yml # EE build definition (if used)
~~~

### 9.1. `requirements.yml` for Ansible Content

~~~yaml
---
collections:
  - name: ansible.posix
  - name: kubernetes.core
  - name: community.hashi_vault
~~~

If the project also consumes standalone roles from Ansible Galaxy, this file can include a `roles` section. Declaring roles/collections here does not replace Python or OS dependency declarations.

### 9.2. `requirements.txt` for Controller/EE Python

~~~text
# Example: include only packages actually needed by plugins/modules in the EE
hvac
kubernetes
~~~

Package names and versions must follow the documentation of the **exact collection/module version in use**. In production projects, use version pinning/constraints and a compatibility update process rather than letting all packages float to latest automatically.

### 9.3. `bindep.txt` for Controller/EE System Packages

~~~text
# Example tool needed inside the control image
git
~~~

`bindep` describes system packages for the build/EE environment. It **does not automatically install `git` or `firewalld` on managed nodes**. Write host-preparation roles or playbooks when target hosts require those packages.

### 9.4. Combining Controller Dependencies into an Execution Environment

If using an Ansible Builder version supporting configuration format **version 3**, you can declare:

~~~yaml
# execution-environment.yml
version: 3
dependencies:
  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt
~~~

And build the image in an environment with Ansible Builder and a compatible container runtime installed:

~~~bash
ansible-builder build --tag infrastructure-ee:dev
~~~

The resulting image locks down the set of collections, Python libraries, and system tools **inside the control environment**. It does not contain and does not install packages required **inside managed nodes**; target host packages must still be managed by playbooks/roles or machine provisioning tools.

## 10. Dependency Troubleshooting Workflow

When a playbook fails, do not install random packages across categories. First identify the **failing component** and **execution host/interpreter**.

| Symptom | First Suspect | How to Check / Fix |
| --- | --- | --- |
| "couldn't resolve module/action" | Missing or wrong collection/FQCN | Check `ansible-galaxy collection list`, `ansible-doc`, controller/EE collection path |
| "No module named ..." in lookup/filter | Python package on controller/EE | Identify Python running Ansible; test import with that exact interpreter |
| "Failed to import the required Python library ... on ... Python" in remote module | Python package on managed node or wrong interpreter | Check `ansible_python_interpreter` and packages in that exact interpreter |
| "command not found" or missing executable | OS binary | Install OS package on the host running the command; check `PATH` and permissions |
| "service not found", "could not connect to daemon" | Missing or stopped service | Check package, service manager, and service status on target host |
| Works on laptop but fails in CI/EE | Different packaged environments | Compare collections, Python requirements, OS deps, and EE image versions |
| Task with `delegate_to: localhost` reports missing SDK | SDK absent on delegated host | Install SDK in localhost/EE execution environment; check connection/interpreter |
| Failure occurs only on one group of hosts | Different OS family, Python version, or package repository | Group hosts, verify facts, versions, and package sources |

### Practical Diagnostic Steps

**Step 1 – Identify the FQCN and plugin type.** Read the failing task to see whether it is a module, lookup, filter, action, or inventory plugin. Different plugin types execute in different locations.

**Step 2 – Check collections on the Ansible side.**

~~~bash
ansible --version
ansible-galaxy collection list
ansible-doc -t module ansible.posix.firewalld
~~~

`ansible --version` shows version information and several configured paths of the current environment; run it **inside the same EE/venv** as the failing pipeline.

**Step 3 – Read the Requirements section for the exact module/plugin version.** Confirm which Python libraries and OS packages are mandatory, version constraints, and installation locations. Do not guess by matching package names to collection names.

**Step 4 – Determine execution host and interpreter.** Check `hosts`, `connection`, `delegate_to`, and `ansible_python_interpreter`. With execution environments, inspect the actual image used by the pipeline.

**Step 5 – Install the right dependency layer in the right place.** Use `ansible-galaxy` for collections; `pip`, virtual environments, or OS-provided packages for Python; `package` and `service` for managed node components. Update requirements/configuration files so subsequent runs are reproducible.

**Step 6 – Re-run layered checks.** `--syntax-check` catches many playbook/module parsing errors; `--check --diff` simulates changes where supported; run a pilot deployment on a controlled inventory before broad rollout.

## 11. Misconceptions to Avoid

**Misconception 1: "Installing a collection automatically installs everything related."** Collection metadata can resolve **other collection** dependencies, but does not automatically install Python SDKs, CLIs, or daemons. Read the documentation for each module/plugin.

**Misconception 2: "Running `pip install` on my laptop makes it available to all hosts."** Python packages on a laptop do not appear on managed nodes. Furthermore, EE containers and Python virtual environments have isolated filesystems.

**Misconception 3: "Setting `ansible_python_interpreter` installs Python packages into it."** This variable selects the interpreter for relevant modules; it does not install dependencies.

**Misconception 4: "One `requirements.yml` file covers all dependencies."** The Ansible Galaxy file is neither pip's `requirements.txt` nor an OS package list. Each layer must be managed with its proper tool.

**Misconception 5: "Having the SDK is enough to use the service."** An SDK enables interaction, yet the service/API may be stopped, unreachable, or lack permissions. Check networking, credentials, services, and host state as well.

**Misconception 6: "Passing `--syntax-check` means runtime dependencies are complete."** Syntax checking does not execute every module branch and cannot validate all libraries, binaries, daemons, or external permissions.

## 12. Applying in Multi-Host DevOps Environments

Suppose an operations team shares an Ansible project to configure Linux servers, fetch secrets from Vault, and manage Kubernetes:

1. The team declares `ansible.posix`, `community.hashi_vault`, and `kubernetes.core` in the Galaxy requirements file.
2. The team adds the Python SDKs needed for Vault lookups and controller-side Kubernetes tasks into the EE's Python requirements.
3. The team lists controller OS tools in `bindep.txt` and builds a versioned EE.
4. For hosts needing `firewalld`, the playbook installs the service and compatible Python bindings on **each managed node** before running the `firewalld` module.
5. The pipeline runs linters/syntax checks, tests on staging, and uses `--check --diff` where appropriate before live application. Credentials are managed with Vault/secrets providers rather than baked into images or requirements files.

When a host fails, operators can isolate whether it is an **Ansible content**, **Python environment**, or **operating system** error, fix the configuration at the right source, and reuse the result across all hosts. This is vital for consistent infrastructure configuration rather than manual host-by-host troubleshooting.

## 13. Practice Exercises

1. **Classify:** For `ansible.posix`, `hvac`, `python3-firewall`, `firewalld`, `kubernetes.core`, `kubernetes`, and `git`, label each as a collection, Python, or OS package layer and specify which host requires it in a concrete playbook.
2. **Missing collection:** In a fresh EE, simulate having the Python `kubernetes` package installed without `kubernetes.core`; predict the error when Ansible parses `kubernetes.core.k8s_info`.
3. **Wrong Python environment:** A target host has `requests` inside a virtual environment while Ansible uses `/usr/bin/python3`. Propose two ways to fix this and explain the risks of changing the interpreter.
4. **Create EE configuration:** Write `requirements.yml`, `requirements.txt`, `bindep.txt`, and `execution-environment.yml` for a project running Vault lookups and Kubernetes tasks on the controller. Explain why these files do not handle packages needed on managed nodes.
5. **Investigate a failure:** A playbook calling `ansible.posix.firewalld` is resolved by Ansible, but reports missing Python bindings on some hosts. List how to determine the OS, interpreter, packages, and services to fix the issue reproducibly.

## 14. Self-Check Questions

**Q:** Does `ansible-galaxy collection install kubernetes.core` replace `python -m pip install kubernetes`?

**A:** No. The first command installs Ansible content, while the second installs the Python SDK. The SDK must exist in the Python environment **actually executing** the corresponding module.

**Q:** Does `requirements.txt` in an EE install Python packages onto managed nodes?

**A:** No. It provides libraries for the built control environment. To install on target hosts, manage them on target hosts or via separate host preparation workflows.

**Q:** Why might a module report a missing Python package even after the right package was installed?

**A:** Because the package may be in a different Python environment, on a different host, or at a version incompatible with the module. Identify the exact execution location and interpreter path.

**Q:** How does the `firewalld` package differ from `ansible.posix.firewalld`?

**A:** `firewalld` is the OS service/package managing the firewall; `ansible.posix.firewalld` is the Ansible module inside a collection that sends configuration requests to that service. The two serve different layers and usually both must be present in their proper places.

**Key takeaway:** For every Ansible task, ask in order: **"Which collection provides this module/plugin?"**, **"Where does its code run and which Python libraries does it need?"**, and **"Which system binaries, packages, or services does that host need?"**. Answering all three questions and capturing them in reproducible configurations keeps Ansible automation stable across environments.
