# Packaging ansible-core, Collections, Python Libraries, and System Packages

An Ansible playbook can run cleanly on a laptop yet fail when moved to CI/CD or another control machine: a collection is missing, `ansible-core` is a different version, a Python library is absent, or a system binary such as an SSH client is missing. Even when two machines check out the exact same Git repository, **different execution environments can produce different outcomes**. That is why Ansible uses **Execution Environments (EEs)**: container images packaging everything needed to **run Ansible content from the control side**.

This lesson belongs to the **Execution Environments** chapter of the Ansible infrastructure configuration management track. It connects inventory, connection plugins, playbooks, modules, Jinja2 variables, roles, collections, Ansible Vault, pre-change verification, and consistent multi-host operations. The focus is **correctly packaging four dependency layers: ansible-core, collections, Python libraries, and system packages**, then creating, verifying, using, and versioning EEs in practice.

> **Principle:** An EE packages the **Ansible controller/runtime environment**; it does not turn every managed node into the same OS, install Python onto target hosts, provide built-in safe credential storage, or guarantee playbook idempotency.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain what an EE is and why it reduces "works on my machine" issues.
- Distinguish the **image build environment**, the **EE container runtime**, and the **managed node** configured by Ansible.
- Use `ansible-builder` with `execution-environment.yml` under **schema version 3**.
- Declare `ansible_core`, `ansible_runner`, `galaxy`, `python`, and `system` properly.
- Write and explain Galaxy `requirements.yml`, pip `requirements.txt`, and OS `bindep.txt`.
- Verify collection-declared dependencies and resolve version conflicts or missing packages.
- Build images with Podman or Docker, inspect packaged components inside them, and run playbooks via `ansible-navigator`.
- Integrate EEs into Git/CI/CD with controls for reproducibility, secrets, registries, and security update lifecycles.

## 2. What is an Execution Environment?

An **Ansible Execution Environment** is a container image containing the runtime needed to execute Ansible automation, typically including Python, `ansible-core`, `ansible-runner`, collections, and related dependencies.

In an EE-based workflow:

```mermaid
flowchart LR
    A["Git / CI / Operator"] --> B["Runtime: Podman or Docker"]
    B --> C["EE container<br/>Python + ansible-core<br/>ansible-runner + collections<br/>Python libs + system tools"]
    C -->|"SSH / WinRM / API"| D["Linux managed node"]
    C -->|"WinRM / PSRP"| E["Windows managed node"]
    C -->|"API / network_cli / netconf"| F["Cloud or network device"]
```

The EE container **takes on the control-node logic** when automation runs. Tools like `ansible-navigator` or an automation controller launch the container, pass inventory/project/credentials per configuration, invoke Ansible inside, and collect the results.

Important distinction: an **image** is an immutable artifact identified by digest, while a **container** is a running instance of that image. Many EE containers can run from the same image across different jobs. When jobs genuinely run **the same image digest**, they share a far more uniform dependency baseline than manually configured hosts.

### What problems does an EE solve?

| Without a controlled EE | With a properly managed EE |
| --- | --- |
| Laptop A runs a different `ansible-core` than Laptop B | Same runtime version packaged in the image |
| CI lacks `community.general` or a vendor collection | Collections declared and baked into the image |
| A filter plugin needs `jmespath` missing on the runner | Python dependency packaged in the image |
| A connection plugin needs an SSH client or Kerberos tools | Required OS packages included in the image |
| Untracked dependency upgrades | Image version and build definition reviewed via Git/PR |
| Bugs occur only on a specific controller | Reproducible using the matching image/container runtime |

An EE **reduces environment differences**; it does not eliminate differences in networking, DNS, inventories, credentials, OS permissions, target machine configuration, or external API versions.

## 3. Three places commonly confused: build host, EE runtime, managed node

### Build host

The machine or CI runner executing `ansible-builder`. It needs a Python version compatible with Builder plus **Podman or Docker** to construct the image. It does not have to be the machine that later executes playbooks.

### EE runtime host

The machine or orchestration platform with a container engine running the **built EE image**. With `ansible-navigator`, project/inventory files are typically mounted into the container while Ansible runs inside. The runtime host can be a developer workstation, CI runner, or automation controller.

### Managed node

The machine or service **receiving Ansible actions**: Linux host, Windows Server, router, switch, cloud API, Kubernetes cluster, etc. These targets do not automatically receive Python or collections just because the EE contains them.

| Component | Needed where? | Notes |
| --- | --- | --- |
| `ansible-builder` | **Build host** | Generates build context and drives engine build |
| Podman/Docker for building | **Build host** | Does not imply managed nodes must run Docker |
| `ansible-core` | **EE image/runtime** | Executes playbooks and plugins during jobs |
| `ansible-runner` | **EE image/runtime** | Standard component in many EE workflows |
| Collections | **EE image/runtime** | Modules/plugins for Ansible FQCN resolution |
| Controller-side Python libraries | **EE image/runtime** | E.g., `jmespath`, `pywinrm`, `boto3` when used by content |
| Controller-side system tools | **EE image/runtime** | E.g., `ssh`, `git`, Kerberos libraries |
| Python on managed Linux host | **Managed node** if module requires it | Not installed when building the EE |
| PowerShell/WinRM on Windows | **Windows managed node** | EE holds only the client/controller libraries |
| Target Docker daemon access | **Managed node or API endpoint** | EE does not grant external runtime privileges |

A special case is a `delegate_to: localhost` task or cloud/API module running on the controller. In that case, **localhost can mean inside the EE container**, not the physical machine invoking the CLI. That is why API libraries and Python packages used by such tasks must exist in the EE. Conversely, a Python module executing over SSH on a managed Linux host still needs a Python interpreter and dependencies **on that target machine**.

## 4. Four dependency layers and the role of ansible-runner

### Layer 1 — `ansible-core`

The Ansible engine: processes inventories, tasks, playbooks, variables, Jinja2, connection/action plugins, and built-in modules. Choosing an `ansible-core` version depends on the EE's Python version, collections used, and supported managed platforms.

### Layer 2 — Collections

For example `ansible.posix`, `community.general`, `community.docker`, `ansible.windows`, or network vendor collections. A collection ships modules/plugins and metadata, **not a separate `ansible-core` distribution**.

When a playbook calls `community.general.json_query`, Ansible must locate the collection; when that filter evaluates, Python also needs `jmespath`. **Having the collection does not guarantee external dependencies are present.**

### Layer 3 — Python libraries

Python packages required by modules, filters, connection plugins, or API clients: `jmespath` for `json_query`, `pywinrm` for WinRM connections, `boto3`/`botocore` for AWS tasks, `ncclient` for NETCONF, etc. Install into the exact **Python interpreter Ansible actually uses inside the EE**, not merely pip on the build host.

### Layer 4 — System packages

Executables and libraries provided by the OS package manager: `openssh-clients`, `git-core`, Kerberos libraries, compiler/header packages when building Python wheels, etc. In Ansible Builder, these dependencies are declared via **bindep**.

### Additional role of `ansible-runner`

Standard EEs typically include **`ansible-runner`** for integration with automation execution systems. It neither replaces `ansible-core` nor acts as a collection. In Builder v3 definitions, `ansible_core` and `ansible_runner` have dedicated keys.

| Layer | Management tool | Example file/key |
| --- | --- | --- |
| Ansible engine | pip orchestrated by Builder | `dependencies.ansible_core.package_pip` |
| Runner | pip orchestrated by Builder | `dependencies.ansible_runner.package_pip` |
| Collections | `ansible-galaxy` | `dependencies.galaxy: requirements.yml` |
| Python packages | pip | `dependencies.python: requirements.txt` |
| System packages | dnf/microdnf and bindep | `dependencies.system: bindep.txt` |
| OS/Python base | Base image + Builder | `images.base_image`, `dependencies.python_interpreter` |

## 5. Ansible Builder and schema `version: 3`

**`ansible-builder`** takes an EE definition file and generates a build context and `Containerfile`/`Dockerfile`. `ansible-builder create` generates only the context; `ansible-builder build` performs both **context generation and image build**.

With Ansible Builder **3.x**, `execution-environment.yml` must specify `version: 3` to use schema v3. Omitting `version: 3` can make Builder interpret the file using an older schema; do not copy a v1/v2 snippet assuming the keys match v3.

Schema v3 defines top-level keys: `version`, `images`, `dependencies`, `options`, `additional_build_files`, `additional_build_steps`, and `build_arg_defaults`. Not every project needs all seven.

**Compatibility note at time of writing:** current Builder documentation requires **RPM-based base images with dnf/microdnf**, such as compatible UBI/Rocky/Fedora images. Debian, Ubuntu, or Alpine are not directly supported as base images by current Builder. This applies to **building the EE image**, not which OSes Ansible inside the EE can manage as managed nodes.

## 6. Complete example: structuring an EE project

Let us build a lab EE containing:

- `ansible-core` and `ansible-runner`.
- Collections `community.general` and `ansible.posix`.
- Python `jmespath` to test the `community.general.json_query` filter, plus `pywinrm` as an example preparing for Windows connections.
- System packages `openssh-clients` and `git-core` on an RPM-based image.

Suggested layout:

```text
ansible-ee-lab/
├── execution-environment.yml
├── requirements.yml
├── requirements.txt
├── bindep.txt
└── playbooks/
    └── smoke-ee.yml
```

Filenames are illustrative examples. During hands-on practice, create these exact files inside **a dedicated lab working directory**. Simply installing `ansible-builder` on the build host does not create files or an image; you must declare them and run the build.

## 7. Primary file: `execution-environment.yml`

Illustrative contents under **schema v3**:

```yaml
---
version: 3

images:
  base_image:
    name: docker.io/redhat/ubi9:latest

dependencies:
  python_interpreter:
    package_system: python3.11
    python_path: /usr/bin/python3.11

  ansible_core:
    package_pip: "ansible-core>=2.17,<2.20"

  ansible_runner:
    package_pip: ansible-runner

  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt
```

### Key explanations

| Key | Meaning |
| --- | --- |
| `version: 3` | Selects Ansible Builder 3 definition schema |
| `images.base_image.name` | Selects the RPM-based base image for building the EE |
| `python_interpreter.package_system` | Requests the Python OS package from the base image |
| `python_interpreter.python_path` | Interpreter path used for Python inside the EE |
| `ansible_core.package_pip` | Version constraint for the Ansible engine |
| `ansible_runner.package_pip` | Declares the runner package |
| `galaxy` | Collection requirements file |
| `python` | Python library requirements file |
| `system` | OS package requirements file in bindep format |

**Two important notes:**

1. This example uses **version range constraints**, not single-version/digest pins for `ansible-core`, `ansible-runner`, collections, and base image. It is intended for lab practice, **not a fully reproducible production specification**.
2. Package `python3.11` installs only if the base image and its repositories provide it. With a different base image or internal Python policy, select a compatible combination of **Python + ansible-core + dependencies**. Recent Builder releases also impose Python requirements on the **build host** itself; verify those against your installed `ansible-builder` version.

Do not place `ansible-core` and collection names inside `requirements.txt` expecting Builder to infer their roles: schema v3 provides dedicated keys to manage each layer transparently.

## 8. Packaging collections with `requirements.yml`

`requirements.yml`:

```yaml
---
collections:
  - name: community.general
  - name: ansible.posix
```

Each entry is a **collection**, installed into the EE by Ansible Galaxy. Here `community.general` provides the `community.general.json_query` filter, while `ansible.posix` illustrates an independent collection used by other project roles/playbooks.

Before releasing an image to CI/production, **select and pin verified versions**:

```yaml
---
# Sample illustrating pinning syntax; replace placeholders with real releases.
collections:
  - name: community.general
    version: "==X.Y.Z"
  - name: ansible.posix
    version: "==A.B.C"
```

`X.Y.Z` and `A.B.C` are placeholders, **not valid installable versions**. Replace them with real versions compatible with `ansible-core` and tested against the modules in use. When one collection depends on another, Builder/Galaxy can resolve dependencies, so always verify the final resolved version set and rebuildability.

Do not use `galaxy: requirements.yml` to install Python libraries like `jmespath`. That belongs in `requirements.txt` or collection Python metadata.

## 9. Packaging Python packages with `requirements.txt`

`requirements.txt`:

```text
jmespath==1.0.1
pywinrm==0.5.0
```

These are **Python dependencies for the controller environment inside the EE**:

- `jmespath` powers the `community.general.json_query` filter in the smoke test.
- `pywinrm` is the WinRM client library for managing Windows hosts with the matching connection plugin. This lesson's localhost smoke test **requires no Windows host** and does not invoke `pywinrm`; it illustrates another runtime dependency.

For AWS automation you may need `boto3` and `botocore`; for NETCONF, `ncclient`; for other Python plugins, consult the exact module/connection plugin **Requirements**. Do not install every SDK simply because a project touches cloud or networking.

**Do not confuse Python packages in the EE with Python on managed nodes.** Controller-side filters/API plugins generally need libraries in the EE; modules executing **directly on remote Linux nodes** require libraries on the remote node if specified by the module. When a task uses `delegate_to: localhost`, localhost during EE execution is usually the **EE container itself**.

### Why care about the Python interpreter?

An image may contain multiple Python interpreters. If `jmespath` is installed into Python 3.11 while Ansible runs under a different Python, the filter still fails with `No module named jmespath`.

Therefore, when inspecting the image, check:

```bash
ansible --version
python3.11 -c "import jmespath; print(jmespath.__version__)"
```

Run both commands **inside the EE**, not only on the build host.

## 10. Packaging system packages with `bindep.txt`

`bindep.txt`:

```text
openssh-clients [platform:rpm]
git-core [platform:rpm]
```

**Bindep** expresses system requirements with optional platform and build-stage selectors. In this example:

- `openssh-clients` provides client tools like `ssh` and `scp` for relevant Ansible connections.
- `git-core` supports workflows that genuinely need `git` at runtime or build time.
- `[platform:rpm]` matches the RPM platform family of packages.

System package names **depend on the base image and repositories**. You cannot reuse an Ubuntu `apt` package list on UBI9 `dnf` without verifying names. If a project does not need `git` or other utilities in the EE, omit unnecessary packages to minimize image size and attack surface.

A dependency requiring **compilation of Python extensions** may need compilers or headers at build time. Bindep supports the `[compile]` profile to separate build-time requirements from runtime requirements. Syntax example, **add only if actually needed and provided by the base image**:

```text
gcc [compile platform:rpm]
python3.11-devel [compile platform:rpm]
```

`compile` packages are not necessarily needed in the final EE. Builder can use them while building Python dependencies and omit unneeded items from the final image. When compatible Python wheels already exist, a compiler may not be required at all.

**Never hardcode registry passwords, SSH private keys, or tokens into `bindep.txt`, `requirements.txt`, or `execution-environment.yml`.** These files live in the repository and build context and can be exposed via CI logs or artifacts.

## 11. Collections can self-declare dependencies

A collection can include EE dependency metadata, such as `meta/execution-environment.yml` pointing to **the collection's own** Python/system requirements files. Ansible Builder uses **introspection** to collect those dependencies during build.

Example metadata **inside a collection you develop**:

```yaml
---
dependencies:
  python: meta/ee-requirements.txt
  system: meta/ee-bindep.txt
```

If a collection lacks that metadata file, Builder can look for `requirements.txt` and `bindep.txt` at the collection root by convention. Those metadata/dependency files must **be packaged inside the installed collection artifact**; files sitting in Git that are excluded when building the collection tarball will not be seen by Builder.

Distinguish clearly:

- **EE project** `requirements.yml`: which collections to install.
- **EE project** `requirements.txt`: Python packages explicitly requested by the builder.
- `requirements.txt` or metadata **inside a collection**: dependencies declared by the collection author.
- Collection `meta/runtime.yml` (if present): may declare Ansible compatibility requirements, **not pip/system package lists**.

Builder merges direct project dependencies with introspected collection dependencies, but **does not guarantee freedom from version conflicts**. If a package is requested with incompatible constraints, treat the build failure as a dependency design issue—do not mask conflicts afterward with `pip install --force-reinstall`.

## 12. What stages does Builder use to create an image?

Conceptually, `ansible-builder` runs through stages:

```mermaid
flowchart LR
    D["execution-environment.yml<br/>+ requirements files"] --> C["Builder generates<br/>build context"]
    C --> B["Base<br/>Python, ansible-core, runner"]
    C --> G["Galaxy<br/>download collections"]
    C --> P["Builder<br/>prepare Python/system deps"]
    B --> F["Final<br/>assemble dependencies into image"]
    G --> F
    P --> F
    F --> I["EE image<br/>tagged / digested"]
```

| Stage | Primary purpose |
| --- | --- |
| **Base** | Starts from the base image, sets up Python and core Ansible components |
| **Galaxy** | Collects declared collections |
| **Builder** | Collects/builds required Python and system dependencies |
| **Final** | Assembles components into the runnable automation image |

Builder generates a `Containerfile` for Podman or a `Dockerfile` for Docker alongside the build context (usually under `context/`). Staging helps control how dependencies are installed and assembled into the final image.

When special build actions are needed, schema v3 supports `additional_build_steps` and `additional_build_files`. Syntax-only example:

```yaml
additional_build_steps:
  append_final:
    - RUN echo "EE build complete"
```

This section is unnecessary for the main example. Never put `RUN echo $TOKEN` or `COPY private-key` into image steps: secrets can leak into image layers, build cache, metadata, or logs. For proxies or private Galaxy/registries, use ephemeral build-time credential mechanisms supported by your build tooling.

## 13. Building the EE image with Podman or Docker

### Prepare the build host

You need an environment with a container engine plus compatible Python/`ansible-builder`:

```bash
python3 --version
ansible-builder --version
podman --version
```

If `ansible-builder` is not installed yet, install it via `pip` in an appropriate Python environment; newer Builder versions may require newer Python than older versions. For example, current Builder releases require **Python 3.11 or newer on the build host**. Check the installation guide for **your installed version**, rather than inferring from Python inside the EE.

### Step 1 — Generate the build context first to inspect

From `ansible-ee-lab/`:

```bash
ansible-builder create -f execution-environment.yml \
  --container-runtime podman
```

This creates the build context/`Containerfile` **without building the EE image**. Inspect the generated file to verify the stages installing `ansible-core`, collections, and Python/system dependencies.

### Step 2 — Build the image with Podman

```bash
ansible-builder build \
  -f execution-environment.yml \
  --tag localhost/ansible-ee-lab:0.1 \
  --container-runtime podman
```

If the build host uses Docker:

```bash
ansible-builder build \
  -f execution-environment.yml \
  --tag ansible-ee-lab:0.1 \
  --container-runtime docker
```

`ansible-builder build` both generates the context and invokes the engine to build the image. The build **succeeds only** when the base image, repositories, Python packages, collections, and tools are all reachable and dependency resolution succeeds. These commands are hands-on instructions, **not proof that an actual build was run in this text**.

### Step 3 — Verify image listing

```bash
podman images

# Or with Docker:
docker images
```

Seeing an image name in the list is **not proof it contains the exact versions and modules you need**. Verify the contents in the next step.

## 14. Verifying the four dependency layers inside the image

Run read-only checks **inside the newly built EE image**:

```bash
podman run --rm --entrypoint /bin/sh \
  localhost/ansible-ee-lab:0.1 \
  -c 'ansible --version && ansible-galaxy collection list'
```

Verify Python dependencies inside the same image:

```bash
podman run --rm --entrypoint /bin/sh \
  localhost/ansible-ee-lab:0.1 \
  -c 'python3.11 -c "import jmespath; print(jmespath.__version__)"'
```

Verify OS tools:

```bash
podman run --rm --entrypoint /bin/sh \
  localhost/ansible-ee-lab:0.1 \
  -c 'command -v ssh && command -v git'
```

Verify runner:

```bash
podman run --rm --entrypoint /bin/sh \
  localhost/ansible-ee-lab:0.1 \
  -c 'python3.11 -m pip show ansible-runner'
```

If `python3.11 -m pip` is unavailable in a specific base image, inspect via the configured interpreter or `python3.11 -c "import ansible_runner"`. The goal is confirming the **package exists in the interpreter used at runtime**, rather than relying on one fixed `pip` invocation.

**A build is only acceptable after confirming:** `ansible-core` runs, collections appear at expected versions, Python imports succeed, required system binaries are found, and playbook modules/filters execute properly.

## 15. Smoke test proving collections and Python packages work

To test without connecting to real hosts, create `playbooks/smoke-ee.yml`:

```yaml
---
- name: Smoke test Ansible Execution Environment
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    servers:
      - name: web-a
        environment: staging
      - name: web-b
        environment: production

  tasks:
    - name: Use a filter from community.general and jmespath
      ansible.builtin.set_fact:
        server_names: "{{ servers | community.general.json_query('[].name') }}"

    - name: Assert the expected filter result
      ansible.builtin.assert:
        that:
          - server_names == ['web-a', 'web-b']
        fail_msg: "Collection/filter or jmespath dependency is incorrect"

    - name: Summarize the EE smoke test
      ansible.builtin.debug:
        msg: "Execution Environment ran the filter and assertion successfully"
```

What the smoke test checks:

- `community.general.json_query` confirms the collection loads.
- `jmespath` must import cleanly in the runtime for the filter to work.
- `ansible.builtin.assert` verifies logical output rather than merely printing a message.
- `localhost`/`connection: local` ensures no production inventory, SSH credentials, or target hosts are needed.

This smoke test **does not verify** WinRM, Docker daemons, network devices, Vault, SSH to remote hosts, or compatibility with real roles. It is strictly a **minimal EE component test**.

## 16. Using the EE with `ansible-navigator`

`ansible-navigator` runs playbooks inside an EE image. Navigator and a compatible container runtime must be installed on the **machine executing navigator**.

From the project root:

```bash
ansible-navigator run playbooks/smoke-ee.yml \
  --execution-environment-image localhost/ansible-ee-lab:0.1 \
  --mode stdout \
  --pull-policy never
```

`--pull-policy never` prevents navigator from attempting to pull the locally built image from an external registry. If using Docker instead of Podman, set the corresponding container engine in navigator settings. Depending on the engine and tagging, local images may be addressed by full name or `localhost/...`.

**When running inside an EE, `localhost` is the Ansible environment inside the container.** If a playbook runs `ansible.builtin.command: hostname` against `hosts: localhost`, you observe the EE container's hostname, not necessarily the build host's hostname.

### Running against real managed nodes

Once valid inventory and credentials exist:

```bash
ansible-navigator run playbooks/site.yml \
  -i inventories/staging/hosts.yml \
  --execution-environment-image localhost/ansible-ee-lab:0.1 \
  --mode stdout \
  --pull-policy never
```

The illustrative command above succeeds only if `playbooks/site.yml` and `inventories/staging/hosts.yml` exist and are valid, the EE has connection dependencies, and network connectivity and credentials are properly configured. **Do not use a production inventory** for EE lab exercises without deployment authorization and approval.

Project/inventory files are mounted into the container per navigator/runtime configuration; when referencing paths outside the project, sockets, or special credential files, explicit volume mounts may be required. Never assume the EE sees the full host filesystem or inherits the SSH agent, proxy, or secret environment automatically.

## 17. Reading errors accurately: missing collection, Python, or system package?

When a playbook fails, identify the dependency category first:

| Symptom | Common cause | Where to fix |
| --- | --- | --- |
| `couldn't resolve module/action 'community.general....'` | Missing collection, wrong collection path, incompatible version | `requirements.yml` and EE build |
| `No module named 'jmespath'` | Missing Python dependency or installed into wrong interpreter | `requirements.txt`, `python_interpreter` |
| `No module named 'winrm'` | Missing `pywinrm` in client environment | `requirements.txt` and Python environment |
| `ssh: command not found` | Missing SSH client executable in EE | `bindep.txt`/system package |
| `Package openssh-clients not found` | Package absent from base image/repo or wrong package name | Base image, repo, `bindep.txt` |
| Builder fails to resolve dependencies | Conflicting version constraints, blocked repo, or missing build tools | Requirements files and build configuration |
| Image built, yet Ansible runs wrong version | Wrong image/tag, cache, or different interpreter | Inspect image digest and `ansible --version` inside the EE |
| Filter works, yet remote Linux module fails missing Python | Target machine lacks interpreter/libraries | Prepare the **managed node**, not just the EE |
| Job cannot connect via SSH/WinRM/cloud | Network, credentials, proxy, CA, or plugin issue | Runtime, secrets, inventory, and managed endpoint |
| Works locally, fails in CI | Different image digest, runtime permissions/volumes | Pin image and standardize runner configuration |

### Example of diagnosing in the right direction

A task uses:

```yaml
- name: Read an API with a controller-side Python library
  ansible.builtin.debug:
    msg: "{{ data | community.general.json_query('[].name') }}"
```

If a missing `jmespath` error occurs when this task/filter evaluates inside the EE, fix the **EE's** Python dependencies, rebuild the image, and retest. Installing `jmespath` on the remote Linux host or outside the container on a laptop **will not fix** the interpreter inside the EE.

Conversely, a remote task using `ansible.builtin.apt` or a Python module needing an interpreter on the managed host is not fixed by adding Python packages to the EE. You must prepare the target OS and interpreter on the managed node.

## 18. Managing reproducibility and versioning

To use an EE consistently across laptops, CI, and automation controllers, controls beyond saving `execution-environment.yml` are needed:

1. **Base image:** avoid moving `latest` tags in production; prefer approved registries and image digests.
2. **`ansible-core` and `ansible-runner`:** pin versions compatible with Python, collections, and orchestration platforms.
3. **Collections:** pin versions and track transitive dependencies; read release notes on upgrades.
4. **Python packages:** pin versions; for strict reproducibility, use lockfiles, hashes, and approved artifact registries where tooling supports them.
5. **System packages:** use controlled base images/repositories; identical package names can resolve to different versions across builds if upstream repos change.
6. **Image artifacts:** publish images with clear version tags and record the **digest** in release/deployment records.
7. **Compatibility policy:** test playbooks/roles/collections against new images before replacing production images.

**Version pinning alone does not guarantee byte-for-byte identical images.** If base tags, package repositories, image registries, or transitive dependencies change, two builds from the same definition can differ. Control build inputs, distribution sources, and published image digests.

Example of two references with different purposes:

```text
registry.example.test/automation/ansible-ee:1.4.0
registry.example.test/automation/ansible-ee@sha256:<actual-digest>
```

`<actual-digest>` is a placeholder; in deployment, obtain the real digest from the registry after pushing. Tags help human readability, while digests identify the exact image.

## 19. Security: an EE is not a secret store

An EE may be distributed broadly to developers, runners, and registries. Therefore:

- **Never bake secrets into the image.** Keep Vault passwords, SSH private keys, API tokens, cloud credentials, and registry passwords out of `COPY`, `RUN`, `ENV`, and all layers.
- **Do not pass secrets as regular build arguments** if they can appear in image history, cache, or logs. Use approved build-platform secret mounts or injection mechanisms.
- **Do not embed sensitive production inventories** simply because the image needs modules; separate runtime project data from dependency images.
- **Minimize surface area:** omit compilers, debug tools, and unused SDKs from the final image; choose well-maintained base images.
- **Scan vulnerabilities and verify provenance:** regularly scan images, audit Python/system/collection libraries, and check signatures/provenance per policy.
- **Control runtime user and privileges:** avoid privileged containers, mounting the entire host filesystem, or binding the Docker socket unnecessarily. An EE's runtime privileges can affect the control host.
- **Vault and credentials:** inject at job runtime from a secret manager, Ansible Vault password client, or platform credential system. Enforce `no_log: true` and restrict artifact logs.

An EE image does not make playbooks "safe" or "read-only". A playbook with `hosts: all`, high-privilege accounts, or `delegate_to` tasks still requires impact review, inventory scoping, and separate approval gates.

## 20. Git/PR and CI workflow for EEs

A change adding a collection or upgrading `ansible-core` should go through code review:

```mermaid
flowchart LR
    A["PR modifying EE definition<br/>and requirements"] --> B["Lint / structure checks"]
    B --> C["ansible-builder build"]
    C --> D["Verify versions<br/>and smoke test"]
    D --> E["Test roles/playbooks<br/>in staging"]
    E --> F["Scan / review / approve"]
    F --> G["Push image<br/>record digest"]
    G --> H["Controlled EE image<br/>rollout"]
```

### What should pull-request reviewers check?

| Changed item | Questions reviewers should ask |
| --- | --- |
| Base image or Python | Does it alter the OS, Python runtime, or Builder requirements? |
| `ansible-core` | Are existing collections still compatible? Any breaking deprecations? |
| New/upgraded collection | Do playbook modules/actions/connection plugins still work? |
| Python dependency | Is this package needed in the EE or on managed nodes? Any version conflicts or vulnerabilities? |
| System package | Needed at runtime or build-time only? Does the base image repository provide it? |
| Build steps | Any secrets, untrusted repos, or arbitrary network commands? |
| Job runtime | Which image digest is used? How are SSH/Vault/registry credentials mounted or injected? |
| Testing | Did build, smoke test, role tests, and staging verification pass appropriately? |
| Rollback | Can we revert to the prior EE image and matching playbook/collection versions? |

An ideal pipeline runs YAML linting, builds on a properly scoped runner, verifies dependencies inside the final image, runs smoke tests, tests roles/playbooks against a sandbox inventory, scans the image, and only then publishes to a production registry. **Never enable production credentials in jobs processing untrusted PRs.**

EE source definitions belong in Git, whereas `context/` output and layer caches do not need to be committed. Git manages the **build recipe**; the registry manages the **image artifact**. Store commit SHAs, tags, digests, and test results for incident traceability.

## 21. Guided hands-on exercise

Assume you have a Linux machine with Podman permissions and a Python environment compatible with Ansible Builder. Your task is to build an EE capable of running the `community.general.json_query` filter without installing `jmespath` into the host's Python.

### Tasks

1. Create `ansible-ee-lab/` with the four definition files from Sections 6–10 and the smoke playbook from Section 15.
2. Check Python/Builder/Podman versions on the build host; confirm the base image provides `python3.11` and a compatible RPM package manager.
3. Run `ansible-builder create` to generate and inspect the build context.
4. Run `ansible-builder build` to create an image tagged `localhost/ansible-ee-lab:0.1`.
5. Enter the image with `podman run --rm --entrypoint /bin/sh` and verify `ansible --version`, collection list, `jmespath` import, and `command -v ssh`.
6. Run the smoke test via `ansible-navigator`; confirm the `assert` task passes.
7. Try removing `jmespath` from the requirements file, **build with a different image tag**, check whether the smoke test still passes, then restore the dependency.
8. Draft a mock PR upgrading a collection, detailing version risks, Python/system dependency changes, verification evidence, and image rollback.

**Note on Step 7:** `community.general` may declare its own dependencies in some versions, so Builder introspection **might still install `jmespath` even after you delete the direct line**. If that happens, do not treat the experiment as broken: inspect the collection's dependency metadata and explain that the package came from the collection. Proving a missing-dependency error requires a test environment where all dependency sources are controlled.

### Pass criteria

A hands-on lab passes when:

- The schema v3 EE structure is valid, clearly separating Galaxy/Python/system files.
- The build completes with Podman/Docker in an appropriately authorized environment.
- Dependencies are verified **inside the final image**, not only on the build host.
- The smoke playbook executes cleanly and verifies collection/filter functionality.
- The learner clearly distinguishes EE dependencies from managed-node dependencies.
- No credentials or sensitive infrastructure details appear in the image or build logs.

## 22. Self-check questions

**Q1.** You added `community.general` to `requirements.yml`, but the `json_query` filter reports `jmespath` is missing. What should you check first?

**Answer:** Verify the Python interpreter inside the EE and whether `jmespath` is installed in that exact interpreter; also check whether the collection metadata declares the dependency. Installing the package on a laptop outside the EE does not directly fix errors inside the EE.

**Q2.** A task uses `ansible.builtin.copy` over SSH to a Linux machine, but the remote host lacks a compatible Python. Is adding Python to `execution-environment.yml` enough?

**Answer:** No. Python inside the EE and Python on the managed node are two separate environments. Remote modules may require Python on the target machine; inspect and prepare the managed node according to Ansible and module requirements.

**Q3.** How does `ansible-builder create` differ from `ansible-builder build`?

**Answer:** `create` generates the build context and `Containerfile`/`Dockerfile`; `build` also invokes Podman/Docker to build the image.

**Q4.** Should you write an Ansible Vault password in `additional_build_steps` and delete it in a subsequent step to keep the image "clean"?

**Answer:** No. Secrets can persist in prior image layers, cache, metadata, or logs even if the file is deleted in a later layer. Supply secrets at runtime from a secure source and use proper build-secret mechanisms if build-time authentication is truly required.

**Q5.** Why does pinning versions in `requirements.txt` still not guarantee two builds are byte-for-byte identical?

**Answer:** Because the base image, OS package repositories, transitive dependencies, collection artifacts, and build environment can differ. You must also control and verify image digests, artifact sources, and the build process.

**Q6.** When running `ansible-navigator run` with an EE, where does a `delegate_to: localhost` task execute?

**Answer:** Inside the Ansible context running **within the EE container**. Therefore, libraries and controller tools needed by that task must exist inside the EE; do not assume localhost refers to the build host.

## 23. Checklist before releasing an EE

- [ ] Identified the **automation scope** and genuinely required controller-side dependencies.
- [ ] `execution-environment.yml` uses the correct Builder schema version.
- [ ] Base image is Builder-supported and verified.
- [ ] Python runtime is compatible with `ansible-core`, `ansible-runner`, and collections.
- [ ] Galaxy `requirements.yml` specifies approved collections and versions.
- [ ] Pip `requirements.txt` contains Python libraries for required modules/plugins.
- [ ] `bindep.txt` contains valid system package names for the base image.
- [ ] Audited collection-declared dependencies and checked for transitive conflicts.
- [ ] Build host has compatible Builder/Python/Podman or Docker.
- [ ] Build succeeded and components were verified directly inside the **final image**.
- [ ] Ran smoke tests / role tests and verified idempotency or postconditions as appropriate.
- [ ] Managed nodes still have their own interpreters, connectivity, and permissions prepared.
- [ ] No passwords, SSH keys, tokens, or secrets in the image, layers, or logs.
- [ ] Scanned and verified provenance, tags, digests, registry, and image pull permissions.
- [ ] Reviewed Git/PR, archived build/test evidence, and prepared a rollback plan.

## Key takeaways

- **An EE is a container image serving as the Ansible controller/runtime**, not an OS image for managed nodes.
- **Four core layers:** `ansible-core`, collections, Python libraries, and system packages; `ansible-runner` is a common runtime addition.
- **Builder schema v3** uses `execution-environment.yml` with `dependencies.ansible_core`, `galaxy`, `python`, `system`, and `images.base_image`.
- **Galaxy ≠ pip ≠ system package manager**: use the right file and tool for each dependency type.
- **Build → inspect inside image → smoke test → staging test → controlled publish** is far more reliable than just running `ansible-builder build`.
- **Version pinning and digest management** aid reproducibility, alongside controlling base images, transitive dependencies, and artifact sources.
- **Keep secrets out of EEs**; protect runtime credentials and clearly separate the controller from managed nodes.

### References

- [Ansible Community — Getting started with Execution Environments](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/): overview of EEs and the role of the image.
- [Ansible Community — Building your first EE](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/build_execution_environment.html): definition files, building, and inspecting images.
- [Ansible Community — Running your EE](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/run_execution_environment.html): running playbooks in an EE via `ansible-navigator`.
- [Ansible Builder — Execution environment definition](https://docs.ansible.com/projects/builder/en/latest/definition/): schema v3 and declaring dependencies/images.
- [Ansible Builder — CLI Usage](https://docs.ansible.com/projects/builder/en/latest/usage/): `create`, `build`, `--tag`, `--container-runtime`.
- [Ansible Builder — Installation](https://docs.ansible.com/projects/builder/en/latest/installation/): build host and base image requirements.
- [Ansible Builder — Collection-level dependencies](https://docs.ansible.com/projects/builder/en/latest/collection_metadata/): introspection of Python/system dependencies from collections.
- [Ansible Navigator — Configuration](https://docs.ansible.com/projects/navigator/settings/): selecting EE images, container runtimes, and volume mounts.
- [Ansible — Using collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_using.html): collection FQCNs, versions, and module/plugin usage.
