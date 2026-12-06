# Distinguishing Python Virtual Environments and Container-Based Execution Environments

During infrastructure automation with Ansible, a playbook may succeed on the author's laptop yet fail when moved to a CI/CD runner or Automation Controller: one environment lacks a collection, another runs an incompatible Python version, or a module needs an OS library that is not installed. Two common approaches for managing the Ansible runtime environment are a **Python virtual environment (venv)** and a **container-based Ansible execution environment (EE)**.

Both reduce drift across development environments, but their isolation scopes are fundamentally different:

- **Python venv:** primarily isolates **Python packages** installed via `pip` for a single interpreter on the control host. The operating system, system libraries, and many CLI tools are still supplied by the host.
- **Container-based EE:** uses a **container image** containing Ansible, collections, Python packages, and execution-side OS dependencies, paired with Podman/Docker and tools like `ansible-navigator` or `ansible-runner`.

This lesson belongs to the **Execution Environments** chapter and guides the design and hands-on practice of both approaches when using inventories, playbooks, roles, collections, and Ansible Vault to configure multiple hosts consistently. **An EE does not replace managing Python and software on target machines**: that is a crucial boundary to understand before deployment.

## 1. Understanding where Ansible and modules execute

In any run, there are at least two sides:

1. **Control node / execution side:** where `ansible-playbook` runs, reads inventory, loads roles/collections, evaluates templates and lookup/filter/controller-side plugins, and initiates connections.
2. **Managed node / target:** Linux, Windows, or network devices being managed. Depending on the module and connection plugin, parts of the code execute on the target, on the controller, or through a device API/CLI.

```mermaid
flowchart LR
    A["Git: playbook, inventory,<br/>roles, requirements"] --> B["Ansible runtime environment"]
    B --> C["Plugins + module action<br/>+ SSH / WinRM / API"]
    C --> D["Linux managed node"]
    C --> E["Windows managed node"]
    C --> F["Network device"]
    subgraph CONTROL["Control node"]
      B
    end
```

For example, `ansible.builtin.template` renders Jinja2 on the controller side and transfers the result to the target. A Python module running over SSH usually needs compatible Python **on the target machine**; if the EE includes `requests` but a module needs `python3-apt` on a target Ubuntu host, the library in the container **does not automatically appear** on that Ubuntu host.

### Two isolation layers and their relationship

```text
Developer / CI machine
│
├─ Option A: Python virtual environment
│   ├─ Python interpreter selected on host
│   └─ isolated site-packages: ansible-core, ansible-lint, pywinrm...
│      (OS libraries and executables mostly come from the host)
│
└─ Option B: container execution environment
    └─ Image with its own OS user-space
        ├─ Python + ansible-core / ansible-runner
        ├─ Appropriately packaged Ansible collections + roles
        ├─ Python libraries
        └─ System libraries, OpenSSH, required programs
        (kernel, container runtime, network, and permissions still involve the host)
                |
                v
          SSH / WinRM / HTTP API to targets
```

Make the distinction clear: when running Ansible inside an EE, the **Ansible control process runs inside the container**; managed devices sit outside the container unless you intentionally target localhost/container testing. The container is not a replica of every target.

## 2. Comparison table: venv vs. EE

| Criterion | Python virtual environment | Container-based execution environment |
| --- | --- | --- |
| Primary isolation target | Python libraries and Python commands installed in the venv. | User-space of the Ansible runtime: Python, collections, system libraries, CLI tools, files in the image. |
| Required tools | Python with `venv`, `pip`; `ansible-core` installed in the venv. | Container runtime (Podman/Docker), container image; typically `ansible-builder` to build and `ansible-navigator` or `ansible-runner` to run. |
| OS included? | No; uses the host OS. | Has user-space/filesystem from the base image, while sharing the host/container infrastructure kernel. |
| OS packages | Installed outside the venv on the host (e.g., `ssh`, native libraries, compilers). | Can be built into the image via its package manager during build. |
| Python dependencies | `requirements.txt` and `pip install`. | Declared in `execution-environment.yml` or a Python requirements file, then built into the image. |
| Collections/roles | Installed separately with `ansible-galaxy`; typically **not captured by `pip freeze`**. | Declared via Galaxy requirements; builder installs collections and matching dependencies into the image. |
| Portability across hosts | Must recreate the venv on a host with compatible Python/OS. | Distribute image to a compatible runtime; use digest to pin the exact image. |
| Sharing between developers and CI | Recreate venv per machine; OS libraries may differ. | Same image digest runs across developer/CI/controller, reducing user-space differences. |
| Operational overhead | Lightweight; suited for local development and validation steps. | Requires builds, registry, security scanning, image lifecycle management, and a container engine. |
| Secret protection | Depends on host permissions, secret manager, Vault, and logs. | Still depends on host permissions, volume mounts, credential injection, Vault, and logs; an image **does not grant permissions or hide secrets automatically**. |
| Managed nodes | Still must verify dependencies on targets. | Still must verify dependencies on targets. |

**Selection takeaway:** a venv is usually sufficient when the goal is isolating `ansible-core` and a few Python packages for quick development/testing on a standardized host. An EE is suitable when you need to package non-Python dependencies as well, publish the Ansible runtime to a registry, and reuse it consistently across CI, automation platforms, and multiple operations teams.

## 3. Practice A — Creating a Python virtual environment for Ansible

Assume the control node is Linux, macOS, or WSL with a Python version compatible with the Ansible version you intend to run. For example, using Python 3.13 with `ansible-core` 2.22.0; before applying in real environments, check the [Ansible Python support matrix](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html) and organizational version policies.

### 3.1. Create and activate the venv

```bash
python3.13 -m venv .venv
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install 'ansible-core==2.22.0'
ansible --version
python -m pip show ansible-core
```

If using PowerShell for general Python work, venv activation is usually `.venv\Scripts\Activate.ps1`. **An Ansible control node is not supported running natively on Windows** like a Linux environment; use WSL/a Linux container or an appropriate Linux controller when operating Ansible.

When the venv is active, `ansible-playbook` points to the Ansible installed inside the venv. However, `ssh`, host-provided OpenSSL libraries, host CA certificates, native drivers, and many other utilities **are not packaged by `venv`**.

### 3.2. Install isolated collections and verify

Suppose the project needs `ansible.posix`:

**`requirements.yml`**:

```yaml
---
collections:
  - name: ansible.posix
    version: "2.1.0"
```

**`ansible.cfg`** at project root:

```ini
[defaults]
collections_path = ./.ansible/collections
```

Installation commands:

```bash
mkdir -p .ansible/collections
ansible-galaxy collection install -r requirements.yml \
  -p ./.ansible/collections

ansible-galaxy collection list -p ./.ansible/collections
ansible-doc ansible.posix.sysctl
```

The collection version in the example must be verified for compatibility with `ansible-core` and your Galaxy source. Ansible installs into `.ansible/collections/ansible_collections/<namespace>/<collection>`; `collections_path` must point to the **parent directory of `ansible_collections`**.

Easy-to-miss detail: `python -m pip freeze` **does not record collections** and does not record OS packages outside `pip`. To recreate a venv environment, you must manage at least two sets: `requirements.txt` (Python) and `requirements.yml` (Galaxy), alongside documentation of Python, OS, and system dependencies.

### 3.3. Freeze versions and recreate

```bash
python -m pip freeze > requirements-python.lock.txt

# On a second machine with a compatible Python:
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-python.lock.txt
ansible-galaxy collection install -r requirements.yml \
  -p ./.ansible/collections
```

This illustrates saving the package list from a working environment. **Do not copy the entire `.venv` folder across different OSes or paths and expect it to work**, because executables and environment metadata may point to the old machine's Python or paths. Recreate from approved dependencies instead.

Even with identical `pip freeze` and `requirements.yml`, two machines with different OSes, CPU architectures, certificates, SSH clients, or system libraries can still behave differently. A venv is a Python isolation layer, **not a full snapshot of the Ansible environment**.

## 4. Practice B — Creating a container-based execution environment

**Ansible Builder** builds a container image for an EE from an `execution-environment.yml` definition file. Per **Builder 3.x** documentation, the file uses `version: 3` and can declare the base image, `ansible-core`, `ansible-runner`, collections, Python requirements, and system requirements.

### 4.1. Prepare the tooling

On a Linux control node, you need:

- Podman or Docker installed with permission to build/run containers;
- An `ansible-builder` version supporting schema 3 (e.g., 3.x branch);
- `ansible-navigator` to run playbooks with an EE;
- Connectivity to container image registries and Galaxy (or configured internal sources).

Example creating a host environment **just to run builder/navigator**:

```bash
python3.13 -m venv .tools-venv
source .tools-venv/bin/activate
python -m pip install 'ansible-builder>=3,<4' ansible-navigator

ansible-builder --version
ansible-navigator --version
podman --version
```

Here **Ansible Builder** and **Navigator** themselves can be installed in a host venv, while the **Ansible content used to execute playbooks** lives inside the container image. The two approaches **can be combined** rather than being mutually exclusive.

Commands are written for a host with Podman. If using Docker, configure `--container-runtime docker` and ensure the daemon and permissions are set up.

### 4.2. Directory structure

```text
ansible-ee-lab/
├── execution-environment.yml
├── requirements.yml
├── requirements.txt
├── bindep.txt
├── inventory.ini
└── lab.yml
```

Input files are tracked in Git. The image is built from them and the selected base image; the finished build can be pushed to a registry and reused across multiple runners.

### 4.3. Define the EE using schema version 3

**`execution-environment.yml`**:

```yaml
---
version: 3

images:
  base_image:
    name: registry.fedoraproject.org/fedora:43

dependencies:
  ansible_core:
    package_pip: "ansible-core==2.22.0"
  ansible_runner:
    package_pip: "ansible-runner"
  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt
```

**`requirements.yml`**:

```yaml
---
collections:
  - name: ansible.posix
    version: "2.1.0"
```

**`requirements.txt`**:

```text
requests==2.32.5
```

**`bindep.txt`**:

```text
openssh-clients [platform:rpm]
```

Explanation:

- `version: 3` is the **Ansible Builder schema** version, not the version of Ansible or the image.
- `images.base_image.name` selects the user-space OS for the EE. Fedora 43 is used in this example because it uses `dnf` and has a recent Python compatible with the illustrated Ansible version. Tagged base images can be updated; production should pin a **digest** and follow image lifecycle policies.
- `ansible_core` specifies the Ansible installed **inside the image**. `ansible_runner` supports orchestration tools running the EE.
- `galaxy` installs collections from `requirements.yml`; `python` installs Python libraries; `system` installs OS packages in **bindep** format.
- `openssh-clients` is an example OS package providing an SSH client inside the image if the base image omits it. Actual required packages depend on connection plugins and playbook content.

This is an **EE build example**, not a pre-built image or verified dependency set. Before real use, verify the Fedora tag exists, core/collection/runner versions are compatible, and Python/system versions meet requirements. You can also pin `ansible-runner` and the image digest for higher reproducibility; `ansible-runner` in this example is unpinned and thus not strictly reproducible.

**Base image note:** per current **Ansible Builder 3.x** requirements, the base image must belong to the **RPM family with `dnf`/`microdnf`**. Do not pick an arbitrary Ubuntu/Debian/Alpine image as the builder base and assume it will succeed. This is a **builder tool requirement**, not a restriction on the OS of **managed nodes** that Ansible inside the EE can manage. An EE built on Fedora can still connect to and manage Ubuntu hosts or network devices remotely.

### 4.4. Build, inspect output, and verify the image

Inside `ansible-ee-lab`:

```bash
# Generate build context only to inspect Dockerfile/Containerfile
ansible-builder create

# Actually build the image with Podman
ansible-builder build \
  --tag localhost/ansible-lab-ee:1.0 \
  --container-runtime podman

# Confirm the image exists locally
podman images localhost/ansible-lab-ee

# Check Ansible version from inside the image
podman run --rm \
  --entrypoint ansible \
  localhost/ansible-lab-ee:1.0 \
  --version
```

`ansible-builder create` generates the build context and `Containerfile` **without building the image**. `ansible-builder build` builds the image from the same definition and dependencies. Actually building requires network or internal registry availability, Podman/Docker permissions, and package installation access. Do not confuse **creating a build context successfully** with having a ready image.

Depending on registry and container runtime settings, `localhost/ansible-lab-ee:1.0` is a local tag. To share with CI or Automation Controller, retag for a registry, push via an authorized pipeline, and use an approved reference/digest. **Do not treat a mutable tag as an immutable lock.**

### 4.5. Run a playbook using the EE

**`inventory.ini`**:

```ini
[lab]
localhost ansible_connection=local
```

**`lab.yml`**:

```yaml
---
- name: Verify Ansible runs inside the execution environment
  hosts: lab
  gather_facts: false

  tasks:
    - name: Confirm core version inside image
      ansible.builtin.assert:
        that:
          - ansible_version.full is version('2.22.0', '>=')
          - ansible_version.full is version('2.23.0', '<')
        success_msg: "Running expected ansible-core 2.22 branch"

    - name: Print active version information
      ansible.builtin.debug:
        var: ansible_version.full
```

Run:

```bash
ansible-navigator run lab.yml \
  -i inventory.ini \
  --mode stdout \
  --execution-environment true \
  --execution-environment-image localhost/ansible-lab-ee:1.0 \
  --container-engine podman
```

`ansible-navigator` orchestrates running Ansible inside the EE. `--mode stdout` suits CI and non-interactive terminals; `--execution-environment-image` specifies the exact image to use. With `localhost` in the inventory, `connection: local` executes **inside the container**; it **does not configure the Linux host outside the container** unless you explicitly configure connections and mounts to do so. The playbook above only reads the version and runs `assert`/`debug` without modifying the system.

To control remote machines, replace the inventory with real hosts and configure SSH/WinRM/network_cli, credentials, certificates, network routes, and `become` as required. When running from an EE, **file paths referenced by the playbook must exist inside the container**: Navigator/Runner typically handle mounting the project directory per their rules, but arbitrary directories, vault password files, SSH keys/agents, external inventories, certificate bundles, or sockets must be **explicitly passed in**. Never assume the entire host filesystem is visible inside the EE.

## 5. What is actually reproducible?

One primary advantage of an EE is controlling the Ansible runtime's user-space. However, reproducibility has multiple tiers:

| Tier | Example | What can still change |
| --- | --- | --- |
| Bare venv | `pip install ansible-core` on each laptop. | Python/OS, non-Python dependencies, unpinned package versions. |
| Pinned venv | `ansible-core==2.22.0` and a Python lockfile. | System packages, SSH, CAs, CPU/OS, collections if installed separately. |
| Tagged EE | `localhost/ansible-lab-ee:1.0`. | Image could be rebuilt or the tag overwritten with different content. |
| Digest-pinned EE | `registry.example.invalid/team/ansible-ee@sha256:...`. | Host kernel/runtime, network, secrets, inventory, and managed nodes still vary. |
| EE + standardized CI pipeline | Fixed digest, dependency review, tests, image scanning, signing. | Live infrastructure state and external data/secret sources. |

**Pinning `requirements.yml` and `requirements.txt` is not enough** if the base image points to a moving tag. To uniquely identify the image used in a deployment, store the built image **digest** and ensure the registry retains the artifact for as long as redeployments or audits are required.

An EE can still be affected by networking, DNS, proxies, certificates, rootless Podman permissions, host architecture, and target systems. Running the same image digest with different user credentials or inventories can yield different results; an EE ensures a consistent control-node runtime, **not that all playbooks are idempotent or functionally correct**.

## 6. Use cases: venv, EE, or both?

### Quick role development on a laptop

If learning a role that only uses `ansible.builtin.copy`, `template`, and connects to lab hosts, a venv is a lightweight choice. You isolate Ansible for the project, add `ansible-lint`, run syntax checks, and debug quickly.

Choose a venv when the development machine's OS and system tools are well-managed; if you hit native dependencies or need to share the environment across multiple teammates, switching to an EE reduces divergence.

### Running CI/CD across multiple projects and runners

An EE shines when pipelines run across multiple repositories with differing collection/Python dependencies. CI pulls a tested image, mounts the project checkout, and executes the playbook via Runner/Navigator. The exact same EE digest can be used in staging and production to keep the controller side consistent.

You still need separate management of inventories, credentials, Vault IDs, access policies, and deployment approvals; **never put production passwords into an image**.

### Using Ansible Automation Platform or automation controller

Many Ansible orchestration platforms run jobs inside execution environment images. Teams package images containing collections, custom plugins, and dependencies; the platform selects the matching image per job template. If a role needs native programs or libraries, declaring them in the EE avoids manually configuring every worker node.

Image selection, mounting, and credential injection capabilities depend on the specific platform/version; follow the documentation for your deployed controller.

### Coexistence of both environments

A developer can use a **venv to run `ansible-builder`/`ansible-lint`** on a laptop while using an **EE to execute playbooks**. This pairing is often practical: host tooling is managed in a venv, while the Ansible runtime is packaged in a container. When debugging, distinguish whether an error occurs in **host tooling**, **image building**, **EE execution**, or the **managed node**.

## 7. Misplaced dependencies are the most common error

Suppose a playbook uses a Python module to call an external API or connect to Windows hosts. You must locate where the code requires the library:

| Dependency | Usually needed where? | Notes |
| --- | --- | --- |
| `ansible-core`, controller-side plugins | Venv or EE | Must match control Python. |
| Collections `cisco.ios`, `ansible.posix` | Controller/EE collection path | Can be packaged in image or installed in venv; check `requires_ansible`. |
| `pywinrm` / `pypsrp` | Controller/EE when using the matching connection | Windows connection libraries are usually needed on the Ansible control node. |
| `openssh-clients` | Control host or inside EE | Used when the connection needs the SSH executable. |
| `python3-apt` | Managed Ubuntu/Debian host for the apt module when needed | Installing in the EE **does not make it available on the target**. |
| Python interpreter for remote Linux | Managed node | Check `ansible_python_interpreter` and interpreter auto-discovery. |
| `systemctl` binary | Managed Linux using systemd | Putting `systemctl` in the EE does not give a non-systemd target systemd. |
| SSH credentials, CA certificates, Vault passwords | Secret source/platform injected at runtime | Never bake permanently into the image or Git. |

Illustrative example: installing `pywinrm` in a venv/EE fixes a controller missing the library needed for Windows connections. However, if a target Ubuntu machine lacks Python or `python3-apt` required by a module, you must fix the **target state**, not blindly add that package to the EE.

Some network modules run most of their logic on the controller side over `network_cli`, `httpapi`, or `netconf` and have controller-side dependencies. Always check the `Requirements` section of the module/connection plugin documentation to confirm whether a requirement belongs on the controller or the device.

## 8. Secret and permission management with EEs

A container is not a secret vault and **is not automatically a sufficient authorization boundary in all cases**. Controls to enforce:

- **During build:** never write Galaxy passwords, registry tokens, or SSH private keys into `execution-environment.yml`, `Dockerfile`/`Containerfile`, image layers, or committed files. Use platform-supported ephemeral build secret mounts and verify no credentials remain in build context/layers.
- **At runtime:** inject credentials and Vault passwords via your automation platform's secret manager or restricted mounts/injection mechanisms; supply only the necessary files, paths, SSH agent sockets, and certificates.
- **For logs:** `--diff`, `debug`, exceptions, or plugins can print Vault-decrypted values; apply `no_log: true` on sensitive tasks and restrict access to artifact logs.
- **For identity:** permission to run an image does not grant permission to retrieve production passwords, execute production jobs, or `become` on hosts. Effective permissions are governed by IAM/secret manager/CI policies and target credentials.
- **For networking:** having OpenSSH in an image does not guarantee container connectivity to devices. Network namespaces, firewalls, DNS, proxies, and egress rules must still be configured.
- **For images:** use trusted registries, scan for vulnerabilities, apply patches, and sign/verify images where required; restrict who can push or retag images.

Ansible Vault encrypts secrets at rest, whereas an EE packages the runtime. Both serve distinct purposes and must operate alongside explicit access policies.

## 9. Verifying an EE before production rollout

After building, validate in sequence to isolate failures accurately:

1. **Build:** builder parses schema v3, pulls base image, and installs collections/Python/system packages without error.
2. **Inspect:** confirm the image actually contains the expected `ansible-core` and collection versions; record the image digest and build metadata.
3. **Syntax:** run `--syntax-check` with project inventory/playbooks inside the EE.
4. **Check mode:** where supported by modules, review `--check --diff` on staging hosts with secrets masked.
5. **Converge:** run for real on an authorized lab host and verify connectivity.
6. **Verify:** observe that target files/packages/services/APIs/network devices actually meet desired state.
7. **Idempotency:** re-run with identical inputs and evaluate unexpected `changed` tasks.
8. **Promotion:** promote the exact image digest through an approved pipeline from staging to production.

A pipeline that only passes `ansible-builder build` has not validated the playbook; a pipeline that only runs syntax checks has not proved the image has valid credentials, target dependencies, or production reachability.

### Test matrix across both approaches

| Test case | Venv | EE | Expectation |
| --- | --- | --- | --- |
| Load playbook using only `ansible.builtin` | Yes | Yes | Both work if Ansible version is sufficient. |
| Module requiring controller-side Python package | Installed via pip in venv | Built into image | No `ModuleNotFoundError` on controller. |
| Module requiring controller-side OS package | Installed on host | Built into image via bindep | Ansible process finds the package/executable in the right place. |
| Module requiring Python on managed Linux | Target must have it | Target must still have it | EE does not mask missing Python on targets. |
| Running on a different runner with same config | System deps may drift | Reduced drift with same image digest | Still need separate tests for connectivity, network, mounts, and secrets. |
| Upgrading plugin/collection version | Reinstall in venv or collections path | Build a new image | Can compare old and new images to catch regressions. |

## 10. Troubleshooting by failure location

| Symptom | Likely cause to check | Remediation |
| --- | --- | --- |
| `ansible-playbook: command not found` after installing in venv | Venv not activated, different `PATH`, or installed into another Python | Check `which ansible-playbook`, `python -m pip show ansible-core`, activate the right venv. |
| `couldn't resolve module/action` | Missing collection or mismatched collections search path | Check `ansible-galaxy collection list` in the **exact runtime** (venv/EE) and verify FQCN. |
| EE build fails at system package stage | Unsupported base image, missing `dnf`, wrong package name, or repo error | Use a Builder-supported RPM base; check `bindep.txt` and network access. |
| EE build fails during pip install | Base image Python incompatible with core/package or missing native wheel | Check Python and compatibility matrix; add supported build/system deps. |
| Image builds, but Navigator fails to run | Wrong image tag, container runtime not ready, rootless permissions, or mount error | Check `podman images`, `ansible-navigator --version`, and engine; inspect runtime logs. |
| EE cannot find inventory, template, or Vault password file | File outside allowed mounts or path differs between host and container | Configure bind mounts / runner private data directory and verify paths inside the container. |
| SSH fails even though venv previously worked | Agent/socket, key, known_hosts, CA, or route not passed into EE | Inspect how SSH credentials and networking are supplied to the container; do not bake keys into the image. |
| Remote Linux module lacks Python/library | Package exists only in EE, missing on target | Check Python interpreter, packages, and permissions on the managed node. |
| Same image digest yields different job outcomes | Different inventory, `--extra-vars`, secrets, network, or target state | Compare inputs, target hosts, redacted logs, and deployment records. |
| Error appears only after upgrading base image | Packages or CA/OpenSSL/SSH changed | Compare image digests, SBOMs, and package versions; run regression tests before rollout. |

Specifically, **`ModuleNotFoundError` does not state whether the library is missing on the controller or the target**. Read the traceback, module name, and where the task executes (local action, remote Python module, connection plugin) before adding dependencies to a venv, EE, or target host.

## 11. Checklist for choosing and operating execution environments

- [ ] Identified the Ansible control node, managed nodes, and where each module/plugin executes.
- [ ] Understand that a venv isolates Python packages while relying on many host OS dependencies.
- [ ] Understand that an EE is a user-space container for the Ansible runtime and does not auto-install packages on managed nodes.
- [ ] Verified compatibility across Python, `ansible-core`, and collection versions.
- [ ] For venvs, managed Python requirements, Galaxy requirements, and OS dependencies separately.
- [ ] For EEs, used schema `version: 3` appropriate for Ansible Builder 3.x.
- [ ] Base image is on a Builder-supported platform with a trusted source and lifecycle.
- [ ] Pinned key dependencies and recorded image digests for deployment reproducibility.
- [ ] Built the image and verified `ansible --version` and required modules/collections inside it.
- [ ] Playbooks inside the EE can access inventory, templates, SSH/WinRM/HTTP APIs, and secrets per policy.
- [ ] Kept tokens, Vault passwords, and private keys out of Git and image layers.
- [ ] Ran syntax checks, check mode where applicable, converge, and behavior verification in lab.
- [ ] Tested across multiple OS/Python/dependency versions if required by support scope.
- [ ] Established a process for vulnerability scanning, base image updates, testing, and releasing new EEs.

**Key takeaway:** A Python virtual environment lets an Ansible project isolate its Python dependencies at low overhead; a container-based execution environment packages broader dependency layers into a portable, reusable controller runtime. Choosing between them depends on isolation requirements, container operational maturity, and CI/CD reproducibility needs. Either way, infrastructure configuration is only trustworthy when inventories, variables, roles, collections, secrets, connectivity, and **actual state on managed nodes** are verified.

### Official documentation

- [Ansible Builder — Introduction and quickstart](https://docs.ansible.com/projects/builder/en/latest/)
- [Ansible Builder — Execution environment definition (schema version 3)](https://docs.ansible.com/projects/builder/en/latest/definition/)
- [Ansible Builder — CLI usage, create and build](https://docs.ansible.com/projects/builder/en/latest/usage/)
- [Ansible Builder — Installation and base image requirements](https://docs.ansible.com/projects/builder/en/latest/installation/)
- [Ansible Navigator — Configuration, image and container engine](https://docs.ansible.com/projects/navigator/settings/)
- [Ansible Navigator — Installation and execution environments](https://docs.ansible.com/projects/navigator/installation/)
- [Ansible — Release and maintenance / Python compatibility](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html)
- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html)
