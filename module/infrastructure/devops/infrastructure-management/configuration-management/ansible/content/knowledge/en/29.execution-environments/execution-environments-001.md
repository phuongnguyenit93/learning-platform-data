# The Role of Execution Environments in Ansible Reproducibility

> **Chapter:** Execution Environments  
> **Module scope:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — infrastructure configuration automation with Ansible, including inventory, connections, playbooks, modules, Jinja2 variables, roles, collections, secret protection with Vault, change validation, and consistent multi-host operations.

## 1. The problem: same playbook, different results

Imagine a Platform team has a role to configure Linux servers, a playbook that lists EC2 instances via the AWS API, and a CI job running the same repository. On a personal workstation, the playbook works. In CI, Ansible reports a missing collection. On the production controller, the AWS module fails because `boto3` is missing. Someone else uses a newer `ansible-core` version where a module parameter changed behavior.

Systems may use the **same YAML code**, but not the same execution environment:

- Different Python interpreters and `ansible-core` versions.
- Collections such as `ansible.posix`, `amazon.aws`, and `ansible.windows` have different versions or are missing.
- Python libraries such as `boto3`, `pywinrm`, or `jmespath` are missing in the environment running the module.
- Operating system tools such as `ssh`, `git`, and `rsync` are not identical.
- Different environment variables, configuration paths, CA certificates, inventory, and authentication sources.

An Ansible **Execution Environment (EE)** solves much of the **controller-side Ansible runtime environment** problem by packaging tools and dependencies into **a distributable container image**. Instead of requiring every developer, CI runner, and controller to manually install dozens of exact packages, the team builds one tested image and uses that image to run automation.

> **Core thesis:** An EE increases the *reproducibility of the control environment*; it **does not automatically guarantee that all target systems converge identically**. Machine state, cloud APIs, access permissions, inventory data, and runtime secrets must still be governed.

### Learning outcomes

After this lesson, you will be able to:

1. Explain why an EE matters for Ansible on developer workstations, CI/CD, and Automation Controller/AWX.
2. Distinguish an EE from a virtualenv, a collection, an application Docker image, and a managed node.
3. List the dependency layers an EE should package and what must be provided at runtime.
4. Declare an `execution-environment.yml` using the Ansible Builder v3 schema.
5. Build, inspect, and run playbooks using `ansible-builder` and `ansible-navigator`.
6. Design a traceable process for version pinning, image digest management, testing, and releasing an EE.
7. Diagnose environment mismatch errors without abusing root privileges or baking secrets into the image.

## 2. Where does an EE sit in the Ansible architecture?

Ansible consists of a **control node / controller**, which selects the playbook, inventory, and orchestrates tasks, and **managed nodes** or external APIs that receive actions. The EE contains the toolkit needed for the orchestration layer to operate in a consistent environment.

~~~mermaid
flowchart LR
    SOURCE["Repository\nplaybook, inventory, roles"] --> RUN["ansible-navigator / runner / controller"]
    IMAGE["EE image\nPython + ansible-core + collections\nPython SDK + OS packages"] --> RUN
    SECRET["Runtime\ncredential, Vault, CA, network"] --> RUN
    RUN -->|"SSH / WinRM"| HOSTS["Linux and Windows managed nodes"]
    RUN -->|"Cloud API"| CLOUD["AWS / Azure / GCP / Kubernetes"]
    RUN -->|"Logs and status"| RESULTS["Automation results"]
~~~

For example, the same image `registry.example.net/automation/platform-ee:1.0` can be used on a developer workstation, a CI runner, and Automation Controller, provided the container/runtime platform is supported and the required inputs are supplied at execution time.

### 2.1. What does an EE typically package?

| Layer | Examples | Why is it needed in the EE? |
|---|---|---|
| **Base image / OS** | RPM-based Linux, system libraries | Provides the foundation for Python and system packages |
| **Python interpreter** | Python version supporting `ansible-core` | Runs Ansible and controller-side plugins |
| **Ansible runtime** | `ansible-core`, `ansible-runner` | Orchestrates playbooks, executes modules/plugins, and integrates job runners |
| **Collections** | `ansible.posix`, `amazon.aws` | Provides modules, filters, lookups, and inventory/connection plugins |
| **Python dependencies** | `jmespath`, `boto3`, `pywinrm` when needed | Allows modules/plugins to call SDKs or process data |
| **System dependencies** | `openssh-clients`, `git`, `rsync` when needed | Connection and execution tools on the controller side |
| **Organization trust settings/certificates** | Public CA bundle or configuration installed from a trusted source | Enables TLS verification when calling internal APIs |
| **Image metadata** | Version, image digest, build information | Traces which image ran a given job |

An EE should **contain only the dependencies required** for the workload it serves. It is not necessary to put every cloud provider SDK, every collection, and every CLI into one giant image.

### 2.2. What an EE is not

| Concept | Key difference |
|---|---|
| **Python virtualenv** | Isolates Python packages; does not bundle full OS packages, an image runtime, or a distribution workflow like an EE |
| **Collection** | Packages Ansible content with FQCNs; a collection alone does not provide the full Python/OS environment |
| **Application container** | Where production applications run; an EE is the environment that **runs Ansible** to manage systems |
| **Managed node** | The configured Linux/Windows host; an EE image is not automatically "installed" onto every target machine |
| **Inventory** | Source for selecting hosts and variables; usually supplied from the project/runtime rather than hardcoded into the image |
| **Ansible Vault** | Encrypts secrets at rest; does not replace an image and should not be used to embed long-lived credentials in an image |
| **Cloud/SSH authentication mechanisms** | Determine the job's effective permissions; the right identity and secrets must be provided at runtime |

For example, `ansible.builtin.package` manages packages on a target Linux host; packages installed by that task **do not become packages inside the EE**. Conversely, `amazon.aws.ec2_instance_info` typically runs from the controller and needs the AWS SDK in the Python interpreter of the environment executing the task (usually the EE).

## 3. What does "reproducibility" mean, and where are its limits?

A helpful mental model:

~~~text
Automation run =
  playbook/role/collection code
+ controller runtime (EE)
+ inventory/variables
+ credentials/permissions
+ target state and external API state
+ network and runtime settings
~~~

An EE locks down one key component in that formula: the **controller runtime**. However, if the inventory points to different hosts, an IAM role changes permissions, target data changes, or a cloud API returns different responses, the output can still differ.

### 3.1. Four levels of reproducibility to distinguish

1. **Tooling reproducibility:** identical `ansible-core`, collections, Python, SDK libraries, and executables.
2. **Artifact reproducibility:** identical image by **digest**, not just by tag name.
3. **Run configuration reproducibility:** identical repository revision, playbook, inventory logic, input variables, and Ansible configuration.
4. **Managed outcome reproducibility:** sufficiently idempotent modules, appropriate target preconditions, and stable external systems.

A team can achieve the first three levels and still need to validate the fourth with Molecule, `--check`, canary runs, and post-deployment verification.

### 3.2. Why `requirements.yml` alone is not enough

Suppose a repository declares:

~~~yaml
---
collections:
  - name: ansible.posix
    version: "2.2.2"
~~~

This pins **one collection**, but does not pin Python, `ansible-core`, the `jmespath` library, or Linux packages on the controller. If a developer uses Python 3.12, CI uses Python 3.13, and another job uses a collection pre-installed outside the project, differences remain.

An EE lets you bundle these layers into a single managed artifact, then use **the exact same tested image** instead of ad-hoc reinstallation in every job.

### 3.3. Why version pinning does not guarantee byte-for-byte builds

Declaring `ansible-core==2.19.15` and `ansible.posix==2.2.2` stabilizes direct selections, but:

- Base images like `:latest` or even `:42` may be updated by the publisher.
- Package managers may pull newer RPM releases from repositories.
- Transitive Python dependencies may be resolved differently if not locked.
- Docker/Podman, CPU architecture, and registry mirrors may differ.
- Removed packages or changed metadata can cause a fresh rebuild to fail.

Therefore, distinguish between **rebuilding from the same declaration** and **re-running the exact released image digest**. The latter is far more stable for a release's execution environment.

## 4. Standard workflow for designing an EE

A team managing Ansible typically follows this flow:

~~~mermaid
flowchart TD
    A["Analyze playbooks, roles, FQCNs"] --> B["List dependencies: Python / collection / OS"]
    B --> C["Declare execution-environment.yml"]
    C --> D["Build EE with ansible-builder"]
    D --> E["Smoke test module + inventory + connectivity"]
    E --> F{"All tests pass?"}
    F -->|No| C
    F -->|Yes| G["Scan / sign / release image by digest"]
    G --> H["Use same digest in CI, AWX, canary"]
    H --> I["Monitor, upgrade versions, and rebuild under control"]
~~~

Do not start by installing every package from your laptop into the EE. Trace dependencies back from **actual tasks**:

- If only running `ansible.builtin.copy` over SSH: you need Ansible core, appropriate SSH/transport tools, and a base image.
- If using `ansible.posix.synchronize`: you need the `ansible.posix` collection and the `rsync` tool on the relevant connection endpoints.
- If calling `amazon.aws.ec2_instance_info` on localhost: you need `amazon.aws`, `boto3`/`botocore` in the Python environment executing the module, and an AWS credential source supplied at runtime.
- If managing Windows over WinRM: you need the Windows collection, `pywinrm` on the controller, and WinRM/PowerShell configured on the target machine.
- If rendering Jinja2 with a filter that has its own dependency: the supporting Python package must exist where the plugin/filter runs.

**The most important question is "where does this code run?"** Put SDKs in the EE when the module runs on the controller. If a task executes Python on a managed node, adding the SDK only to the EE will not fix missing dependencies on the target host.

## 5. Complete example: defining an EE with Ansible Builder v3

This example is for a **lab environment** with a simple POSIX playbook and Jinja2 filters. We intentionally keep dependencies small to illustrate how to define, build, and inspect the image.

### 5.1. Project structure

~~~text
ansible-platform/
├── execution-environment.yml
├── requirements.yml
├── inventory/
│   └── hosts.yml
└── playbooks/
    ├── smoke.yml
    └── configure.yml
~~~

`execution-environment.yml` is the manifest for building the image. `requirements.yml` is the list of Ansible collections. `inventory/` and `playbooks/` are **automation content run by the image**, not packaged into the image by default.

### 5.2. Image definition

~~~yaml
# execution-environment.yml
---
version: 3

images:
  base_image:
    name: registry.fedoraproject.org/fedora:42

dependencies:
  python_interpreter:
    package_system: python3

  ansible_core:
    package_pip: "ansible-core==2.19.15"

  ansible_runner:
    package_pip: "ansible-runner==2.4.3"

  galaxy: requirements.yml

  python:
    - "jmespath==1.0.1"

  system:
    - openssh-clients
    - git
~~~

This schema is for **Ansible Builder 3.x**; the `version: 3` key is the definition file schema version, **not the Ansible version**. Meaning of each field:

| Field | Role |
|---|---|
| `images.base_image.name` | Selects the base Linux image containing the OS/package manager; this example uses Fedora 42 |
| `dependencies.python_interpreter` | Specifies Python installed via the image's package manager |
| `dependencies.ansible_core` | Pins the Ansible execution engine |
| `dependencies.ansible_runner` | Pins the runner for EE execution and integration |
| `dependencies.galaxy` | References the list of collections to install into the image |
| `dependencies.python` | Installs Python packages needed for plugins, filters, or SDKs |
| `dependencies.system` | Installs executables and OS packages via the image's package manager |

**Version note:** `2.19.15`, `2.4.3`, and `2.2.2` below are concrete versions used to illustrate *pinning*. Before production use, verify they meet your organization's security, compatibility, and release lifecycle requirements. Their appearance here does not imply organizations must use this exact set.

**Base image note:** `registry.fedoraproject.org/fedora:42` suits learning examples per Ansible documentation, but a tag is not an immutable digest and Fedora releases have their own support lifecycle. For real releases, choose a supported base image receiving security updates, test it with your team, and record the digest used.

Current Ansible Builder supports RPM-based base images with `dnf`/`microdnf`; do not swap in Alpine or Ubuntu and expect the same v3 build definition to work automatically. If you want to change the base image, verify the actual package manager, package names, and Python version.

### 5.3. Collection list

~~~yaml
# requirements.yml
---
collections:
  - name: ansible.posix
    version: "2.2.2"
~~~

A specific version is selected rather than `*` or latest. Example task using a module from the collection:

~~~yaml
- name: Example with explicit FQCN
  ansible.posix.sysctl:
    name: net.ipv4.ip_forward
    value: "0"
    state: present
~~~

The `sysctl` task **modifies kernel settings** if executed on a host, so it only illustrates FQCN and dependency usage. The main lab exercise will not apply it to a real machine. For production use, determine permissions, OS, configuration intent, and test thoroughly.

### 5.4. Three dependency layers and placing them correctly

| Dependency type | Which file? | Examples |
|---|---|---|
| Ansible collection | `requirements.yml` → `dependencies.galaxy` | `ansible.posix` |
| Python library running in the EE | `dependencies.python` or referenced Python requirements file | `jmespath` |
| OS package in the image | `dependencies.system` or referenced bindep file | `openssh-clients`, `git` |

A collection may ship metadata requesting Python/system dependencies for Builder to collect, but **do not assume every collection provides complete requirements** for all plugins and OSes. Read the FQCN/module documentation and explicitly add missing dependencies when needed.

## 6. Build, inspect metadata, and release the image

### 6.1. Prepare the build host

The build host needs:

- An `ansible-builder` version supporting schema v3.
- Podman or Docker, and permission to access the container runtime.
- Connectivity to registries hosting base images, package sources, and Ansible Galaxy/Automation Hub.
- Appropriate TLS trust policies and proxy/registry settings.
- Permission to build local images; **do not put SSH passwords or production API tokens into the image**.

Check tool versions on the build host:

~~~bash
ansible-builder --version
podman --version
~~~

Do not dump all Python packages from the host into the image by blindly "copying a virtualenv". Builder generates a build context and Dockerfile/Containerfile from the declaration so you can inspect what gets installed.

### 6.2. Build the image

From the `ansible-platform/` directory:

~~~bash
ansible-builder build \
  --file execution-environment.yml \
  --tag localhost/platform-ee:1.0 \
  --container-runtime podman
~~~

The `build` command generates the build context, build instructions, and image. To **inspect the build structure without building the image yet**, run:

~~~bash
ansible-builder create --file execution-environment.yml
~~~

By default Builder creates a `context/` directory containing the data and corresponding `Containerfile`/`Dockerfile`. Do not edit generated files and forget to update the definition; on rebuild, the source of truth should be `execution-environment.yml` and its dependency files.

**Important:** commands here are learner examples, not outputs that were executed. If network/registries are unreachable or a base/collection version is unavailable, the build can fail even with valid YAML syntax.

### 6.3. Inspect the built image

~~~bash
podman images

# Inspect local image metadata and digest if registry metadata is present
podman image inspect localhost/platform-ee:1.0
~~~

A tag like `localhost/platform-ee:1.0` is only a **reference name that can be reassigned to another image**. For multi-user environments, publish to an approved registry, record the image digest (`sha256:...`) from the registry, and require CI/controllers to use that exact tested digest.

Do not use fake digest strings from documentation as real values. The digest must be obtained from the built/pushed artifact and verified against the target registry and CPU architecture.

### 6.4. Verify dependencies inside the container

Example direct verification command:

~~~bash
podman run --rm \
  --entrypoint /bin/sh \
  localhost/platform-ee:1.0 \
  -c 'ansible --version && ansible-galaxy collection list && python3 -c "import jmespath; print(jmespath.__version__)"'
~~~

The goal is to verify:

- The Python invoked by Ansible is the expected Python.
- `ansible-core` matches the pinned version.
- Collection `ansible.posix` is present in a path the loader can find.
- The Python package `jmespath` imports successfully.

Some EE images have different default entrypoints or user permissions; `--entrypoint /bin/sh` here invokes a verification command inside the image. If the image lacks that shell or runtime policy disallows it, use an organization-supported verification command such as `ansible-navigator exec` with that image.

## 7. Run playbooks with the same EE on a developer workstation

### 7.1. Smoke test without touching managed nodes

Create a small playbook:

~~~yaml
# playbooks/smoke.yml
---
- name: Verify EE can execute Ansible and collections
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Verify ping module runs on localhost inside EE
      ansible.builtin.ping:

    - name: Check Python dependency version
      ansible.builtin.command:
        argv:
          - python3
          - -c
          - "import jmespath; print(jmespath.__version__)"
      register: jmespath_version
      changed_when: false

    - name: Display results
      ansible.builtin.debug:
        msg:
          - "jmespath: {{ jmespath_version.stdout }}"
          - "Environment is executing playbook from the EE image"
~~~

Run inside the EE using `ansible-navigator`:

~~~bash
ansible-navigator run playbooks/smoke.yml \
  --execution-environment true \
  --execution-environment-image localhost/platform-ee:1.0 \
  --mode stdout \
  --pull-policy missing
~~~

Depending on the `ansible-navigator` version, short flags `--ee true --eei localhost/platform-ee:1.0` may be used. `--mode stdout` fits CI or non-interactive terminals. `--pull-policy missing` prefers a local image if present; to guarantee **the exact released build from a registry**, reference the image by its verified digest.

**Important to understand:** `hosts: localhost` with `connection: local` executes tasks inside the **EE container**, not on the host OS running Podman. Therefore `ansible_facts`, the filesystem, Python interpreter, or `/etc/os-release` read will belong to the container, not necessarily the developer machine. This is why many "localhost" tests produce different output than running Ansible outside an EE.

### 7.2. Example verifying inventory and managed node connectivity

~~~yaml
# inventory/hosts.yml
---
all:
  children:
    demo_linux:
      hosts:
        lab-node-01.example.net:
          ansible_user: automation
~~~

~~~yaml
# playbooks/configure.yml
---
- name: Verify connectivity to Linux managed node
  hosts: demo_linux
  gather_facts: false

  tasks:
    - name: Verify module execution on host
      ansible.builtin.ping:

    - name: Print selected hostname
      ansible.builtin.debug:
        msg: "Host managed by Ansible: {{ inventory_hostname }}"
~~~

Run scope verification first, then connect:

~~~bash
ansible-navigator run playbooks/configure.yml \
  --inventory inventory/hosts.yml \
  --ee true \
  --eei localhost/platform-ee:1.0 \
  --mode stdout \
  -- --list-hosts

# Actual lab run once SSH, user, and network are properly configured
ansible-navigator run playbooks/configure.yml \
  --inventory inventory/hosts.yml \
  --ee true \
  --eei localhost/platform-ee:1.0 \
  --mode stdout
~~~

In the first command, `--list-hosts` is passed through to `ansible-playbook` via `--` per supported navigator syntax; if a specific CLI/version differs, check `ansible-navigator run --help`. In a lab environment, use only hosts with authorized access.

**An EE does not provide SSH keys or sudo privileges.** The controller container must be given network reachability, SSH host key trust, and an appropriate authentication mechanism (SSH agent or authorized secret mount). Never copy real private keys into a `Containerfile`/image. Target Linux hosts still require a compatible Python interpreter to execute standard modules.

### 7.3. Distinguishing where Python runs

| Invocation | Where does it run? | Where is Python/SDK needed? |
|---|---|---|
| Jinja2 filters and most orchestration logic | Controller / EE side | Inside the EE |
| `ansible.builtin.ping` to Linux over SSH | On managed node, orchestrated from EE | Python on the managed node |
| `amazon.aws.ec2_instance_info` with `hosts: localhost` or `delegate_to: localhost` | Inside the EE | `boto3`/`botocore` inside the EE |
| `ansible.windows.win_ping` over WinRM | EE orchestrates, Windows executes module | `pywinrm` in the EE; PowerShell on Windows |
| `ansible.posix.synchronize` | Orchestrates rsync connection | `rsync` on the required connection endpoints |

Do not install `boto3` onto an EC2 host just because an AWS info module running on `localhost` raised an import error. Conversely, do not install a Python SDK only in the EE if the module executes on a remote host lacking that SDK.

## 8. Bringing EEs into CI/CD and Automation Controller/AWX

### 8.1. Common workflow across execution environments

The goal is for the same tested image to be **referenced by digest**:

~~~mermaid
flowchart TD
    DEF["Git: EE definition + requirements"] --> CI["EE build pipeline"]
    CI --> TEST["Smoke test + ansible-lint/Molecule"]
    TEST --> SCAN["Scan, verify package sources, sign if applicable"]
    SCAN --> REG["Registry: image@sha256:digest"]
    REG --> DEV["Developer + ansible-navigator"]
    REG --> RUNNER["CI/CD runner"]
    REG --> AWX["AWX / Automation Controller"]
    AWX --> TARGET["Linux / Windows / cloud APIs"]
~~~

Systems should follow shared conventions:

- **Developers:** pull the exact image and run via navigator; do not install different collection versions on a laptop and accidentally run outside the EE.
- **CI:** run the selected container image, mount the project/inventory, and supply credentials via a secret store; verify versions inside the image.
- **AWX/Automation Controller:** configure an Execution Environment resource pointing to the approved registry image, set pull policy and registry credentials, and attach the EE to the appropriate job templates.
- **Production:** track playbook revision, inventory, credentials, and EE digest for every job for traceability.

### 8.2. Tags, digests, and rollback

| Reference | Characteristics | Recommendation |
|---|---|---|
| `platform-ee:latest` | Can be updated at any time | Unsuitable for confirming a stable release |
| `platform-ee:1.0` | Human-readable, but can still be reassigned | Use as a release label while also recording the digest |
| `platform-ee@sha256:<digest>` | References the exact released image content | Use for jobs needing high reproducibility, with the real digest from the registry |
| `execution-environment.yml` in Git | Describes **how to build** | Must be combined with version locking and artifact verification |

Rolling back an **EE** means reverting a job to a known-working image digest—it does not necessarily roll back target machine state. If a new playbook altered DB config or upgraded an application version, using an older EE does not automatically undo those changes. Always distinguish rolling back Ansible execution tooling from rolling back infrastructure/applications.

### 8.3. Should there be one EE for every team?

A single shared EE reduces duplication and simplifies management, but more dependencies increase image size, vulnerability surface, and version conflict risk.

A commonly sensible approach:

- **Standard base EE:** ansible-core/runner, essential collections, CA policy, and basic tools.
- **AWS/cloud-specialized EE:** required SDKs and cloud collections.
- **Windows-specialized EE:** `pywinrm`/`pypsrp` with Windows collections.
- **Network-specialized EE:** vendor collections/SDKs tailored to network devices.
- **Testing EE:** Molecule, lint/test utilities when needed; does not have to match the minimal production image.

EEs can be maintained by the Platform team with clear update schedules, testing, and usage inventories.

## 9. What should be supplied at runtime rather than baked into the EE

Images can be downloaded, copied, and reused in many places. Therefore, **do not put secrets or environment-specific data into image layers**.

| Data source | Bake into image? | Proper management approach |
|---|---|---|
| `ansible-core`, collections, SDKs | Yes | Pin versions, build/test, and scan for vulnerabilities |
| Production host inventory | Usually no | Managed project/mounted inventory or inventory plugin |
| SSH private keys, AWS tokens, WinRM passwords | **No** | Credential store, workload identity, SSH agent, secret mount |
| Password to decrypt Ansible Vault | **No** | Password client/credential manager at runtime |
| Approved public/internal CA | Possibly, or mounted | Per PKI lifecycle and image policy |
| `ansible.cfg` | Possibly, depending on context | Separate shared defaults from per-project configuration |
| Internal playbooks and roles | Usually in project | Mount workspace or specific playbook revision artifact |
| Registry login token | No | Podman/registry credential or platform secret store |

**Build-time secrets warning:** even if a secret is deleted with `RUN rm ...` in a later step, it can still persist in an earlier layer or build log/cache. Never pass real secrets via `COPY`, `ARG`, or logged build variables. Use proper secret mount/build credential mechanisms when internal registry access is truly required, and inspect image history.

### 9.1. Difference between protecting source code and protecting the runtime

Ansible Vault encrypts sensitive variables in the repository. An EE packages the toolchain. IAM/RBAC, SSH/WinRM, and least-privilege accounts limit what a job is allowed to do. These are **three separate layers**, not substitutes for one another.

For example, a cloud credential may be encrypted in Vault, but if its IAM policy grants Administrator access, the EE can still execute dangerous actions using that credential. Conversely, a clean image does not protect `--diff` output if a task leaks a secret into CI logs.

### 9.2. Paths and networking

- An EE container has a runtime-scoped filesystem and network namespace. Host project paths must be bind-mounted or passed into the container by navigator/runner.
- Internal certificates must reside in the trust store actually read by **programs inside the EE**, not only the laptop's trust store.
- Job environment DNS/routes/proxies affect SSH, WinRM, and cloud APIs.
- Across CPU architectures (`amd64`/`arm64`), manifest list digests and runnable image digests may involve multiple platform images; verify approved platforms.
- Container user/root behavior affects permissions to read mounted files, and does not automatically grant root privileges on managed nodes.

## 10. Testing reproducibility before release

An EE is only truly useful when the team has a **clear verification workflow**.

### 10.1. Suggested testing matrix

| Verification level | Question | How to verify |
|---|---|---|
| Definition | Is schema valid and are dependency paths correct? | `ansible-builder create` and review `context/Containerfile` |
| Build | Can the image be built from approved sources? | `ansible-builder build` on a managed builder |
| Component | Right Python, Ansible, collections, and SDKs? | `ansible --version`, `ansible-galaxy collection list`, import libraries |
| Syntax | Do playbooks/roles use valid FQCNs and structure? | `--syntax-check` on the actual project |
| Smoke | Do modules execute inside the EE? | `smoke.yml` on localhost |
| Integration | Do inventory, SSH/WinRM, and cloud SDKs work with test permissions? | Canary/lab with least-privilege credentials |
| Idempotence | Does re-running the role avoid unintended state changes? | Molecule or repeated convergence on a test host |
| Supply chain | Are image/dependencies from trusted sources without unaddressed critical flaws? | Scanning, provenance, signature/digest verification per policy |
| Production readiness | Do CI/AWX use the right digest, config, credentials, and network? | Test job recorded with full revision and results |

`--syntax-check` does not guarantee an SDK can call real APIs. `--check` only simulates modules that support it. `--diff` can expose sensitive contents; for secret data, restrict logs and use `no_log` appropriately.

### 10.2. Testing for dependency drift

Suppose a developer installs an extra Python library on a laptop and the job succeeds, while CI still uses the older EE. That is **dependency drift**, not proof that the required image is complete.

To detect this:

1. Run smoke and integration tests **inside the EE image**, not relying on global Python on the host.
2. Check `ansible --version` and `ansible-galaxy collection list` **from inside the image**.
3. If a Python SDK is missing, add it to the definition, rebuild, and produce a new image digest.
4. Use that same digest across developer/CI/AWX before concluding the issue is fixed.
5. Never fix it by running `pip install` manually inside a running container; those changes vanish when a new container is created.

### 10.3. Least-privilege testing

At least one job should run with a **lab identity**:

- Read-only cloud API calls must work using a role granted only the required read permissions.
- When SSH is needed, the runtime user and private key must only access selected hosts.
- Jobs needing secret manager access should receive only the right namespace/path.
- Attempting out-of-scope API calls should be denied, if testing policy permits negative checks.

An EE keeps dependencies uniform, but **does not enforce API permissions on its own**. Job permissions must be controlled via IAM/RBAC and credential configuration.

## 11. Common errors and troubleshooting

| Symptom | Layer to inspect | Remediation |
|---|---|---|
| `ansible-builder` reports invalid schema | Definition/schema | Verify `version: 3` and keys supported by your Builder version |
| Build fails with `No package matching ...` | OS image/package manager | Check base image, dnf repositories, and system package names |
| `pip` reports incompatible Python version | Python + ansible-core/SDK | Check base interpreter and version support metadata |
| `ansible-galaxy` fails to download collection | Galaxy/Hub network or credentials | Check URL, proxy, CA, version, and access permissions |
| Playbook fails with `couldn't resolve module/action` | Collection/FQCN/search path | Check collections inside the **job execution image**, not only on the host |
| `ModuleNotFoundError: boto3` | Python dependency where module executes | Determine if task runs on localhost/EE or managed node; install SDK in the right place |
| Local job succeeds, CI fails | Different image/config/inventory/secrets | Compare image digest, repo revision, mounts, Ansible settings, and credentials |
| EE `localhost` returns different facts than laptop | Container namespace | This may be by design; distinguish host OS from container |
| `Permission denied` reading SSH key or project | User/mount and SELinux context | Check file permissions, mounts, container options, and policy |
| SSH timeout despite valid collection | Network/runtime/host | Check routes, DNS, firewall, and SSH authentication |
| WinRM fails to connect | Controller dependency + Windows endpoint | Check `pywinrm`, HTTPS, certificates, account, and PowerShell on Windows |
| Image tag matches but behavior changed | Tag was reassigned | Inspect digest and build metadata, not just the tag |
| Rebuilding same YAML yields different hash | Base/packages/transitive dependencies changed | Pin more strictly, store lock/provenance, or use previously tested artifact |
| `--check` passes but real run fails | Simulation limitations | Run real test on canary and verify state/application |
| Image too large, many CVEs | Too many dependencies installed | Split EEs by purpose, update base image, and remove unused packages |

### 11.1. Workflow for debugging "works on my machine"

~~~text
1. Same playbook/role/collection commit?
2. Same image digest, or only the same tag?
3. Same Python, ansible-core, collections, and SDKs inside the image?
4. Same inventory/variables/ansible.cfg and mount paths?
5. Same IAM/SSH/WinRM permissions, CAs, and network?
6. Same managed nodes, API state, and input data?
7. Same check-mode, verbosity, and host limits?
~~~

If an error appears only in CI, verify these items in order. Do not grant Administrator permissions to CI or switch the image to `latest` just because a build or playbook is failing.

## 12. Hands-on exercise: moving Ansible into a shareable EE

**Scenario:** The team has a Linux configuration role using `ansible.posix` and Jinja2. Developer A runs it successfully, Developer B reports a missing collection, CI reports a Python dependency error, and the production controller has long been configured manually.

### Requirements

1. Describe three reasons the same playbook produces different results without modifying YAML.
2. Create a project following Section 5 with `execution-environment.yml` v3 and `requirements.yml` pinning collections.
3. Explain the roles of `ansible-core`, `ansible-runner`, collections, Python packages, and system packages in the image.
4. Run `ansible-builder create` and inspect the build context. Identify which layer installs `jmespath` and which installs `ansible.posix`.
5. Build the lab image with `ansible-builder build`, inspect metadata, and run `ansible --version`/`ansible-galaxy collection list` from inside the image.
6. Run `smoke.yml` through `ansible-navigator` on localhost and explain why localhost facts inside the EE do not necessarily match the laptop's facts.
7. Use an authorized lab Linux host; check inventory with `--list-hosts` and run `ansible.builtin.ping` through the EE.
8. Try removing `jmespath` from the definition, build a differently tagged test image, and observe the import error in smoke. Then restore the dependency and verify.
9. Use the same tested image in CI and development. Distinguish tag from digest; explain how to prove both environments run the same artifact.
10. Design how to supply an SSH key or cloud token **at runtime** without writing it into image layers or logs.
11. Add a Molecule scenario or repeated role run to measure idempotence; explain why an EE does not guarantee `changed=0` on its own.
12. Plan an EE upgrade when security updates arrive: rebuild, scan, test, release a new digest, run canary, and roll back if needed.

### Check-your-understanding questions

- Why is a `requirements.yml` listing only collections insufficient to reproduce the entire controller?
- Does an EE contain production inventory and passwords by default?
- If `amazon.aws.ec2_instance_info` runs on `localhost`, where must `boto3` be installed?
- If `ansible.builtin.ping` targeting a Linux host fails with a Python error, should you inspect the EE or Python on the managed node?
- Why is image tag `platform-ee:1.0` not absolute proof that two jobs ran the same bytes?
- When updating the image, who is responsible for updating runtime credentials, CAs, and access permissions?
- Why does rolling back an EE image not automatically roll back changes already applied to target systems?

**Pass criteria:** The learner can explain EE boundaries, create a v3 definition with explicit dependencies, inspect the image and modules running inside, use the same artifact across developer/CI/AWX, protect secrets outside the image, and distinguish runtime reproducibility from infrastructure convergence outcomes.

## 13. Summary and references

**An Execution Environment is a "packageable Ansible controller"**: consistent Python, Ansible core, runner, collections, SDKs, and required OS packages. It reduces reliance on laptop/CI host configuration and creates a deployable unit that can be tested, scanned, signed, released, and reused across systems.

**Full reproducibility requires more than a container.** Manage EE versions/digests, playbook revisions, inventories, variables, runtime secrets, least-privilege permissions, and managed node state. Combine EEs with roles, collections, Vault, `--check --diff`, Molecule, and canary deployments to maintain both a consistent execution runtime and verified changes on real infrastructure.

Official documentation to cross-check against your version in use:

- [Ansible Builder — Introduction](https://docs.ansible.com/projects/builder/en/latest/index.html): concepts, scope, and how to build an EE.
- [Ansible Builder — Execution environment definition](https://docs.ansible.com/projects/builder/en/latest/definition/): schema v3, `dependencies`, `images`, and build options.
- [Ansible Builder — CLI usage](https://docs.ansible.com/projects/builder/en/stable/usage/): `build`, `create`, `--tag`, and `--container-runtime`.
- [Ansible Community — Building your first EE](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/build_execution_environment.html): practical examples.
- [Ansible Community — Running your EE](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/run_execution_environment.html): running via `ansible-navigator` on localhost/managed nodes.
- [Ansible Navigator — Settings](https://docs.ansible.com/projects/navigator/settings/): `--ee`, `--eei`, `--mode`, and runtime options.
