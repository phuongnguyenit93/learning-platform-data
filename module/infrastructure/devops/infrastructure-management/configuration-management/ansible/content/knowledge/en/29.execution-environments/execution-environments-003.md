# Declaring execution-environment.yml for ansible-builder

When developing Ansible playbooks on a personal workstation, operators often install their own local versions of **ansible-core**, **collections**, **Python packages**, and system utilities. When moving those playbooks to a CI/CD runner, Automation Controller, or a colleague's machine, a module can fail because of a missing SDK, mismatched collection version, or missing OS binary.

An **Ansible Execution Environment (EE)** solves this by packaging the components required for **running automation** into a container image. The **execution-environment.yml** file describes how **ansible-builder** constructs that image, including the base image, Ansible, collections, Python libraries, system packages, and additional build steps.

This lesson belongs to the **Execution Environments** chapter of the Ansible infrastructure configuration automation module (**DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**). It connects EE declarations with inventories, SSH/WinRM, playbooks, modules, Jinja2, roles, collections, Vault, and pre-change validation before running across multiple hosts.

After this lesson, you will be able to:

1. Explain why an EE is needed and distinguish the **execution environment** from **managed hosts**.
2. Declare a valid **version: 3** **execution-environment.yml** structure for ansible-builder.
3. Distinguish dependencies from **Galaxy**, **pip**, **system/bindep**, and components that must exist on managed nodes.
4. Generate a build context, build an EE image, and inspect its packaged components.
5. Control versions, credentials, reproducibility, and common errors when moving an EE to CI/CD or Automation Controller.

## 1. What is an Execution Environment?

An **Execution Environment** is a container image containing the toolchain Ansible needs to execute automation. It typically includes:

| Component | Role | Examples |
| --- | --- | --- |
| Base image | Underlying OS, Python, package manager, or preinstalled tools | An approved base image |
| ansible-core | Engine processing inventories, playbooks, plugins, and built-in modules | **ansible-playbook**, **ansible-inventory** |
| ansible-runner | Component supporting automation organization and execution in orchestration platforms | **ansible-runner** |
| Collections | Modules, plugins, roles, and resources distributed by namespace | **ansible.posix**, **community.general**, **kubernetes.core** |
| Python packages | SDKs or libraries imported by modules/plugins | **jmespath**, **boto3**, **kubernetes** |
| System packages | OS executables or libraries required by a plugin/module | **git**, SSH client, Kerberos libraries |
| Build customization | Necessary, reviewed extra build commands | Dependency checks, CA certificate installation |

An EE lets team members and CI runners share the same **published toolchain**, rather than depending on the incidental state of individual laptops.

### An EE is not the environment of every target machine

Distinguish where code runs:

~~~text
Control node / CI runner
  └── Container image: Ansible EE
        ├── ansible-core + collections
        ├── Python SDK / OS tools
        ├── inventory + playbooks supplied at runtime
        └── SSH, WinRM, network_cli, API...
               │
               ├── Linux / Windows servers
               ├── Network devices
               └── Cloud API / Kubernetes API
~~~

- A module like **ansible.builtin.template** normally uses Ansible on the control node to render Jinja2, then applies the result to the target host over the appropriate connection.
- Python-based modules on a **managed Linux node** may still require Python and corresponding libraries **on that target machine itself**; an EE does not install SDKs onto remote hosts.
- For cloud/Kubernetes API modules executed with **hosts: localhost**, the SDK usually needs to live inside the **EE** because the module calls the API from the execution environment.
- For network devices using **network_cli**, the collection and transport/plugins must exist inside the EE, even when the device has no Python.

**Conclusion:** determine **where a module runs** before adding dependencies. Installing a library in the EE only fixes EE-side execution, not missing dependencies on target hosts.

## 2. Purpose and structure of execution-environment.yml

**execution-environment.yml** is an **image build recipe**, not a playbook and not an inventory. In schema **version 3**, the key top-level sections include:

| Key | Meaning | When to use |
| --- | --- | --- |
| **version** | Version of the **EE definition schema** | For this lesson's examples, **3** |
| **images.base_image.name** | Base image used to build the EE | Must choose an image with required base components from a trusted source |
| **dependencies.ansible_core** | How ansible-core is supplied, usually via pip | When controlling the engine version |
| **dependencies.ansible_runner** | How ansible-runner is supplied | When required by runner/controller |
| **dependencies.galaxy** | File listing collections/roles from Galaxy | When playbooks use modules/roles outside core |
| **dependencies.python** | Python package requirements file | SDKs, plugin dependencies |
| **dependencies.system** | **bindep** file listing OS packages | System tools or libraries |
| **additional_build_steps** | Extra commands at specific build stages | CA certificates, dependency checks, custom setup |
| **options** | Advanced build options | Set only when the base image/build needs them |

The value **version: 3** is the **schema version**, not the version of **ansible-core** or **ansible-builder**. To use this schema, your installed builder tool must support v3 definitions.

### Common misconceptions

- **execution-environment.yml** does not need to contain inventory paths, SSH private keys, or Vault passwords.
- This file describes **build-time image contents**; target access rights, mounts, secrets, and run parameters are supplied at **runtime**.
- **dependencies.galaxy** points to a Galaxy requirements file; that file itself must follow **ansible-galaxy collection install -r** syntax.
- **dependencies.python** uses Python/pip requirements syntax, not Galaxy syntax.
- **dependencies.system** uses a **bindep** file for OS packages, not an arbitrary list of shell commands.
- If the base image already contains ansible-core, ansible-runner, or other libraries, verify which components will be installed or overridden during build to avoid version conflicts.

## 3. Sample project structure

A project layout for practice:

~~~text
ansible-ee-demo/
├── execution-environment.yml
├── requirements.yml
├── requirements.txt
├── bindep.txt
├── playbooks/
│   └── verify-ee.yml
└── inventories/
    └── local.ini
~~~

Role of each file:

| File | Contents |
| --- | --- |
| **execution-environment.yml** | EE definition read by ansible-builder |
| **requirements.yml** | Collections installed from Ansible Galaxy or an approved source |
| **requirements.txt** | Python libraries required by modules/plugins |
| **bindep.txt** | OS packages required by the EE, per package manager platform |
| **playbooks/verify-ee.yml** | Test playbook to confirm collections/modules run |
| **inventories/local.ini** | Test inventory that does not connect to production |

Teams should keep dependency files in Git and review them like code. Versions of **ansible-builder**, Python, and the container runtime are managed outside the image content (for instance in toolchain documentation or CI builder images).

## 4. Example execution-environment.yml using schema v3

This is a **learning-oriented definition**. Users need pull access to the base image and corresponding package/collection sources. The **latest** tag illustrates syntax only and **is not suitable for guaranteeing reproducible production builds**.

~~~yaml
# execution-environment.yml
---
version: 3

images:
  base_image:
    name: quay.io/ansible/creator-ee:latest

dependencies:
  ansible_core:
    package_pip: ansible-core
  ansible_runner:
    package_pip: ansible-runner
  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt
~~~

Explanation of each field:

- **version: 3:** selects the ansible-builder schema version.
- **images.base_image.name:** identifies the base image; the registry may require authentication or the tag may change over time.
- **dependencies.ansible_core.package_pip:** installs the Ansible engine as a Python package.
- **dependencies.ansible_runner.package_pip:** installs ansible-runner, commonly needed in EEs used with orchestration platforms.
- **dependencies.galaxy:** path to the Ansible collections requirements file.
- **dependencies.python:** additional Python packages such as jmespath or cloud SDKs.
- **dependencies.system:** OS utilities needed inside the image.

**Do not treat this example as production-pinned:** the **latest** base image, **ansible-core**, and **ansible-runner** are all unpinned. In real deployments, use an approved base image referenced by **immutable digest** and pin versions that passed your compatibility matrix.

### Why are core, runner, and collections all needed?

**ansible-core** includes built-in modules, not all external integrations. **Collections** distribute newer or specialized plugins/modules for Kubernetes, cloud, or network devices; **ansible-runner** provides the execution/logging interface expected by orchestration platforms. Each has its own lifecycle and compatibility constraints, so you cannot assume installing any Ansible release covers every playbook.

## 5. Declaring collections in requirements.yml

**requirements.yml** can declare one or more collections. Example:

~~~yaml
# requirements.yml
---
collections:
  - name: ansible.posix
    version: "1.5.4"
~~~

Version **1.5.4** only demonstrates **version pinning**, not a recommendation for new projects. Before deploying, select a collection version approved by your organization and verify compatibility with your chosen ansible-core version.

For multi-ecosystem modules, add only collections **actually used by your playbooks**, such as:

| Task domain | Related collection | Additional checks required |
| --- | --- | --- |
| Linux systems | **ansible.posix** | Specific modules and helper executables |
| AWS Cloud | **amazon.aws** | boto3/botocore, API endpoints, IAM permissions |
| Kubernetes | **kubernetes.core** | Python Kubernetes SDK, kubeconfig, RBAC |
| Docker containers | **community.docker** | Docker API, socket/endpoint, module dependencies |
| Cisco IOS devices | **cisco.ios**, **ansible.netcommon** | network_cli, OS variant, device privileges |

Do not install every collection "just in case". Each collection pulls in dependencies, increasing image size and security/bug surface area.

### Collections can self-describe dependencies

During build, **ansible-builder** can introspect collection metadata/dependencies to gather additional Python and system requirements. However:

- Not every operational dependency is fully declared by a collection.
- Some requirements are **optional** for specific modules/plugins rather than required for the entire collection.
- Different versions may declare or resolve dependencies differently.
- Packages required on a **managed node** cannot be solved by placing them inside the EE image.

Therefore, explicitly declaring requirements in **requirements.txt** or **bindep.txt** remains necessary when playbooks or roles rely on external libraries.

## 6. Declaring Python packages in requirements.txt

**requirements.txt** uses pip syntax:

~~~text
# requirements.txt
jmespath==1.0.1
~~~

This is a minimal example for **jmespath**, commonly used when querying JSON with relevant plugins. You can add cloud API packages, but check the **Requirements** of the modules in the actual collection version you are using.

Examples of task-based dependencies:

| Task | Common SDK | Where does the SDK live? |
| --- | --- | --- |
| AWS EC2 via local API module | **boto3**, **botocore** | EE / Python interpreter executing the local module |
| Kubernetes API via local module | **kubernetes** | EE / selected Python interpreter |
| Module needing JMESPath | **jmespath** | Interpreter executing the plugin/filter/module |
| Python module on a managed Linux node | Package required by module | Usually must exist on the **managed node** |

**Version pinning** reduces unexpected changes, but you still need a resolver and testing to ensure compatibility with Python, ansible-core, collections, and the base OS. Do not arbitrarily pin two ecosystem libraries to incompatible versions and only check whether pip finishes installing.

### The interpreter boundary matters

Suppose an SDK is installed under **/usr/local/bin/python3** in the EE while a module uses **/usr/bin/python3** in another environment. You will still hit **ModuleNotFoundError**, even though **pip list** in one interpreter shows the package installed.

When verifying, inspect the actual Python binary in use:

~~~bash
ansible-playbook --version
python3 --version
python3 -m pip show jmespath
python3 -c "import sys; print(sys.executable)"
~~~

If a playbook calls local APIs, you can point the interpreter to the one running Ansible:

~~~yaml
---
- name: Invoke module from the execution environment itself
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"

  tasks:
    - name: Show Ansible Python interpreter path
      ansible.builtin.debug:
        var: ansible_playbook_python
~~~

This is a safe localhost example requiring no SSH to production hosts.

## 7. Declaring system packages with bindep.txt

Some plugins/modules need OS executables or libraries, such as an SSH client, Git tools, LDAP/Kerberos libraries, or build-time compilers. **bindep** provides syntax to express those packages by platform so ansible-builder can match the base image.

Example **bindep.txt**:

~~~text
# bindep.txt
openssh-clients [platform:rpm]
openssh-client [platform:dpkg]
~~~

These two lines specify the SSH client package for RPM-based or Debian/dpkg-based systems respectively. With an actual base image, confirm exact package names and repository availability.

Distinguish clearly:

- **Python packages** are managed via pip, typically in **requirements.txt**.
- **System packages** are managed by the base image's package manager, declared in **bindep.txt**.
- **Collections** are installed via Ansible Galaxy, declared in **requirements.yml**.
- **Build-only binaries or libraries** can use bindep build profiles rather than leaving compilers in the runtime image unnecessarily.

Do not put commands like **apt install ...** or **dnf install ...** directly into **bindep.txt**; that is invalid bindep syntax. If custom installation steps are necessary, use **additional_build_steps**, while preferring standard dependency mechanisms for maintainability and auditability.

## 8. Additional build steps: when to use them?

Schema v3 lets you inject instructions at specific image build stages. Example checking Python dependencies after installation:

~~~yaml
---
version: 3

images:
  base_image:
    name: quay.io/ansible/creator-ee:latest

dependencies:
  ansible_core:
    package_pip: ansible-core
  ansible_runner:
    package_pip: ansible-runner
  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt

additional_build_steps:
  append_final:
    - RUN python3 -m pip check
~~~

**append_final** adds build instructions at the final stage, helping catch certain Python dependency constraint mismatches. It **does not prove** Ansible modules are compatible with external APIs or that playbooks fulfill business logic.

Valid cases for additional build steps include:

- Installing internal organization-trusted CA certificates via an approved process.
- Configuring a package that relies on specific OS paths.
- Running validation checks that do not expose secrets.
- Adding verified build metadata.

**Never use build steps to copy SSH keys, Vault passwords, cloud credentials, or Git tokens into the image.** They can remain in image layers, build cache, or logs even if a later step deletes the file. If private Galaxy or registry access is needed during build, use platform-supported ephemeral build credentials and verify no secrets persist in the image or artifacts.

### Avoiding excessive customization

An EE definition full of **RUN curl | sh**, unpinned third-party downloads, or ad-hoc OS modifications becomes hard to reproduce and prone to security issues. Add non-standard steps only with clear justification, peer review, and testing.

## 9. Generating the build context and building the image with ansible-builder

To run the example, you need:

- **ansible-builder** supporting schema v3 installed on the build host.
- A compatible container engine such as **Podman** or **Docker**.
- Network connectivity to the base image source, PyPI/Python registry, collection registry, and OS repositories.
- **execution-environment.yml**, **requirements.yml**, **requirements.txt**, and **bindep.txt** present in the project directory.

Check toolchain versions:

~~~bash
ansible-builder --version
podman --version
~~~

If using Docker, substitute your actual container engine for **podman** and pass the corresponding flag to builder.

### 9.1. Generate the build context first

~~~bash
ansible-builder create -f execution-environment.yml
~~~

**create** generates the build context and files needed for a container build without immediately building the image. This is useful for verifying:

- Requirements files are found in the expected locations.
- The EE definition and build steps translate cleanly into the context.
- Nothing sensitive—credentials or private files—was inadvertently included in what will be installed.
- Generated RUN commands align with the base image and system policies.

**Do not treat a successful create as proof the image will build.** Package download failures, package manager issues, network blocks, and SDK conflicts usually surface during the actual build step.

### 9.2. Build the image

~~~bash
ansible-builder build \
  -f execution-environment.yml \
  -t localhost/ansible-ee-demo:lab \
  --container-runtime podman
~~~

**localhost/ansible-ee-demo:lab** is a local tag for lab practice, not a published registry image. If using Docker, change **--container-runtime** to **docker** and verify the Docker daemon is ready.

For production, you should:

1. Build from a **reviewed commit**.
2. Use a base image with an **immutable digest**.
3. Pin ansible-core, runner, collections, and SDKs per a tested matrix.
4. Record logs, toolchain versions, build timestamp, and vulnerability scan results.
5. Push to an approved registry and deploy using an immutable digest or protected tag.
6. Retain source metadata and enable image integrity verification on pull.

**Do not claim a build succeeded without running it in your actual environment.** This lesson provides patterns and verification steps, not execution logs from an already-built image.

## 10. Verifying image contents after build

After building, verify **what is actually inside the EE** instead of blindly trusting the declaration files.

Example verification with Podman:

~~~bash
# Check whether the local image exists
podman images localhost/ansible-ee-demo

# Verify binaries, Ansible version, and collections inside the image
podman run --rm --entrypoint /bin/sh \
  localhost/ansible-ee-demo:lab -c \
  "ansible-playbook --version && ansible-galaxy collection list"

# Verify a Python dependency
podman run --rm --entrypoint /bin/sh \
  localhost/ansible-ee-demo:lab -c \
  "python3 -c 'import jmespath; print(jmespath.__version__)'"
~~~

These commands assume **/bin/sh** and **python3** exist per your chosen base image layout. If a specialized base image lacks that shell or path, use an appropriate entrypoint/command. Also verify the checked binary belongs to the exact Python environment Ansible uses.

### Smoke test playbook

**inventories/local.ini**:

~~~ini
[local]
localhost ansible_connection=local
~~~

**playbooks/verify-ee.yml**:

~~~yaml
---
- name: Smoke test execution environment
  hosts: local
  gather_facts: false

  tasks:
    - name: Verify built-in module works
      ansible.builtin.assert:
        that:
          - inventory_hostname == 'localhost'

    - name: Display Ansible Python executable
      ansible.builtin.debug:
        msg: "Python: {{ ansible_playbook_python }}"
~~~

This playbook checks built-in tasks on localhost. To truly test **ansible.posix**, run **ansible-doc** as shown below, and better yet write a test invoking the specific module on a suitable test host. **Do not count a skipped task as proof a module works.**

A more reliable quick smoke check:

~~~bash
podman run --rm --entrypoint /bin/sh \
  localhost/ansible-ee-demo:lab -c \
  "ansible-doc -t module ansible.posix.sysctl >/dev/null && echo COLLECTION_OK"
~~~

Here the module is only checked to verify **module resolution**, without changing sysctl settings on any host.

### Verifying in Ansible Navigator or a controller

In EE-aware tooling, specify the image when running a playbook. For example, with **ansible-navigator** installed and configured:

~~~bash
ansible-navigator run playbooks/verify-ee.yml \
  -i inventories/local.ini \
  --mode stdout \
  --execution-environment true \
  --execution-environment-image localhost/ansible-ee-demo:lab
~~~

Depending on the **ansible-navigator** version, option syntax or defaults may vary; check `--help` for your version. In Automation Controller, the EE image must reside in a registry accessible to execution nodes, and the Job Template must reference the right image, credentials, and inventory. Specifying an EE alone does not grant network access or provide SSH keys.

## 11. Preserving reproducibility and version control

An EE built from **latest** can change after a few weeks even if the YAML files are untouched. Build **reproducibility** in from the definition phase.

| Item | Risk if unpinned | Control |
| --- | --- | --- |
| Base image | OS/Python/system packages shift | Pin an approved image digest |
| ansible-core | Module/connection behavior changes | Pin version, test upgrades |
| ansible-runner | Runner/controller interface mismatch | Pin version compatible with platform |
| Collections | Module options, plugin behavior change | Pin versions in requirements.yml |
| Python SDKs | API/typing/dependency shifts | Pin/lock, use resolver and pip check |
| System packages | Package repository publishes newer builds | Use controlled base OS/repository snapshots |
| Build tools | ansible-builder/container engine changes | Record versions and CI builder image |
| Runtime inputs | Inventory, vars, Vault, credentials change | Track revisions/secret sources, validate before run |

Production-style pattern (using intentional placeholders, **cannot build until replaced**):

~~~yaml
---
version: 3

images:
  base_image:
    name: "registry.example.invalid/approved/ee-base@sha256:REPLACE_WITH_DIGEST"

dependencies:
  ansible_core:
    package_pip: "ansible-core==REPLACE_WITH_APPROVED_VERSION"
  ansible_runner:
    package_pip: "ansible-runner==REPLACE_WITH_APPROVED_VERSION"
  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt
~~~

A **digest** uniquely identifies immutable image content in a registry, unlike a mutable tag. If your project uses multi-architecture images, verify manifests/digests match your runner architecture.

### Difference between "valid YAML" and "working image"

A pipeline that only runs YAML lint on **execution-environment.yml** can miss:

- Non-existent base image or missing registry credentials.
- Python package incompatible with the interpreter.
- OS package unavailable in the base image's repositories.
- Collection requiring a newer ansible-core than the pinned version.
- Plugin needing a system executable omitted from bindep.
- Cloud API module lacking runner network reachability or IAM permissions.
- Target devices needing a specific interpreter or SDK.

Therefore, EE validation must cover **parse → create → build → inspect → smoke test → integration test** on test infrastructure before production release.

## 12. Integrating EEs into CI/CD and secret management

A reference pipeline:

~~~mermaid
flowchart TD
    A[Change EE YAML or dependencies] --> B[PR: lint + review]
    B --> C[ansible-builder create]
    C --> D[Build image with pinned sources]
    D --> E[Verify packages, collections, Python SDK]
    E --> F[Smoke test + integration test]
    F --> G{All PASS?}
    G -- No --> H[Block release]
    G -- Yes --> I[Scan image, record metadata, publish digest]
    I --> J[Staging uses exact EE image]
    J --> K[Verify playbook + inventory]
    K --> L[Production approval]
    L --> M[Deploy with approved image digest]
~~~

A pipeline can record a report:

~~~yaml
---
ee_build:
  git_commit: "REPLACE_WITH_CONFIG_REPO_COMMIT"
  ansible_builder_version: "REPLACE_WITH_ACTUAL_VERSION"
  base_image_digest: "REPLACE_WITH_DIGEST"
  ee_image_digest: "REPLACE_WITH_BUILT_IMAGE_DIGEST"
  test_result: "passed"
~~~

This is only a metadata template; never record **passed** unless builds and tests actually ran and succeeded.

### Should secrets be put into the image?

**No.** An Execution Environment should contain **code and non-sensitive dependencies**, not operational credentials:

- Never put **ansible_password**, **ansible_become_password**, SSH private keys, or Vault passwords in **execution-environment.yml**.
- Never COPY **~/.ssh/** or **vault-password.txt** into the image during build steps.
- Never bake cloud access keys into image layers or default ENV variables.
- For private Galaxy/registries needing build-time auth, use ephemeral build secrets provided by the build platform and verify nothing leaks into layers, cache, or logs.
- At runtime, inject credentials via secret managers, CI secret stores, or controller credentials with least privilege and short lifetimes.
- Use **no_log: true** on sensitive tasks and prevent output/diff from exposing tokens or passwords.

Ensure production runners only execute tested EE images and never pull an uncontrolled **latest** tag to run alongside production secrets.

### Build-time vs. runtime differences

| Phase | What belongs here? | Do not confuse with |
| --- | --- | --- |
| Build-time | Base image, Galaxy/Python/system packages, custom steps | Production inventories/credentials at execution time |
| Runtime | EE image + mounted/supplied playbooks/inventory + environment-specific credentials | Dynamically installing new SDKs into the image |
| Managed node | Target host Python, package manager, services, and files | Libraries residing only inside the EE container |

If an environment's inventory or secrets change, you generally do not need to rebuild the EE; conversely, adding a Python SDK or module to the EE requires building, publishing, and testing a new image version. Separating these layers clarifies CI/CD and reduces secret exposure risk.

## 13. Troubleshooting common issues

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| ansible-builder rejects **version: 3** | Builder version is too old | Check version and upgrade per support matrix |
| **requirements.yml** not found | Path relative to definition/build context mismatches | Check project layout, declared filenames, and context |
| Cannot pull base image | Wrong tag, registry blocked, missing credentials, or TLS | Check registry, digest, certificates, and pull permissions |
| Module FQCN not found | Missing collection or version lacks that module | Check **ansible-galaxy collection list** and **ansible-doc** |
| **ModuleNotFoundError: boto3** | SDK not installed in the interpreter executing the module | Identify if module runs local/remote and check the right Python |
| Python package conflicts | Incompatible pinned versions | Check pip resolver, **pip check**, lockfiles, and CI |
| SSH/rsync executable missing | Missing system package | Update **bindep.txt** and rebuild |
| Package not found during build | Package name mismatches base OS | Check package manager and **platform:rpm/dpkg** selectors |
| Build succeeds, playbook fails Authentication | Runtime credentials missing or incorrect | Check inventory, credential source, and permissions; do not put secrets in image |
| Playbook passes outside EE, fails inside EE | Different SDK/collection/runtime | Run smoke tests using **the EE image itself** |
| Container cannot see playbook files | Wrong workdir/mount/project path | Check runner/controller mounting and working directory |
| Image is huge | Compilers, extra packages, or unneeded collections installed | Audit dependencies and remove unused items |
| Same definition produces different builds | Moving latest tag, floating packages, or upstream repo changes | Pin digests/versions and preserve dependency locks and metadata |
| Cloud module works locally, fails for another host | Different interpreter or SDK needed on managed host | Identify execution locality and fix dependency placement |

### Layered diagnostic workflow

1. **Schema:** can builder parse the definition?
2. **Build context:** are requirements and build steps resolving the right paths?
3. **Image:** does the container have the right Ansible, collections, SDKs, and executables?
4. **Runtime:** can the runner/container access project files, inventory, secrets, and network?
5. **Managed host/API:** are connectivity, permissions, interpreter, and target services ready?
6. **Post-check:** did the task actually bring infrastructure to the desired state?

Following this order avoids a classic mistake: **adding an SDK to the image to fix an AccessDenied error** when the root cause is IAM/RBAC or the wrong identity.

## 14. Review checklist for execution-environment.yml

Before merging an EE change, use this checklist:

- [ ] **version: 3** is supported by CI's ansible-builder version.
- [ ] **Base image** is from a trusted source, matches target architecture, and is digest-pinned for production.
- [ ] **ansible-core**, **ansible-runner**, collections, and Python package versions are verified compatible.
- [ ] Locally executed SDKs reside in the EE; managed-node dependencies are handled separately.
- [ ] **requirements.yml**, **requirements.txt**, and **bindep.txt** exist and follow valid formats.
- [ ] Build steps copy no secrets and fetch no unverified arbitrary scripts.
- [ ] **ansible-builder create** and **ansible-builder build** succeed on the test runner.
- [ ] **ansible-doc** and Python import checks confirm required modules/SDKs exist inside the image.
- [ ] Smoke and integration tests run **using the exact EE image** intended for deployment.
- [ ] Image is scanned, tagged with version metadata, and published by digest or immutable tag.
- [ ] Registry push/pull and runner/controller permissions follow least privilege.
- [ ] Credentials, inventory, and Vault passwords are injected **at runtime** only, never baked into the image.
- [ ] Rollback procedure exists to revert to a previously known-good EE image.

A checklist does not replace technical testing, but turns hidden dependencies into explicit review criteria in pull requests and CI/CD.

## 15. Hands-on exercises

**Exercise 1 – Locating where dependencies belong.** A playbook runs **kubernetes.core.k8s_info** on **localhost** inside an EE and reports a missing Python Kubernetes SDK. Identify where the SDK must be installed and explain why installing it on Kubernetes worker nodes is insufficient.

**Exercise 2 – Designing a definition.** Write a schema v3 **execution-environment.yml** containing **images.base_image**, **ansible_core**, **ansible_runner**, **galaxy**, **python**, and **system**. Describe each referenced file's path and purpose.

**Exercise 3 – Categorizing dependencies.** A role uses **ansible.posix**, a filter needs jmespath, and a task needs an SSH client. Assign each dependency to **requirements.yml**, **requirements.txt**, or **bindep.txt**. Must anything also be checked on managed nodes?

**Exercise 4 – Diagnosing ModuleNotFoundError.** An SDK is already in the EE, yet a task running on a managed host still fails Python import. Outline the steps to check **ansible_python_interpreter** and where the module executes before modifying the image.

**Exercise 5 – Reproducibility.** A team uses the **latest** base image with unpinned ansible-core and collections. Two weeks later, identical source code behaves differently. Propose how to pin base digest, packages, collections, and record build metadata for investigation.

**Exercise 6 – Secure CI.** A developer suggests using **additional_build_steps** to COPY an SSH private key into the image to fix connection errors. Explain the risks across image layers, cache, and registry, and design a safer runtime credential mechanism.

**Exercise 7 – Investigating build failure.** **ansible-builder create** succeeds, but **build** fails because **openssh-clients** does not exist on a Debian base image. Propose how to fix **bindep.txt** using platform selectors and verify package names.

**Exercise 8 – Release gating.** Design a PR pipeline checking schema/versions, building, smoke testing, scanning, publishing the image, and deploying to staging before production. Define PASS/FAIL criteria for each gate.

**Exercise 9 – Selecting audit evidence.** When building a new EE, what metadata should be saved to answer: "Which commit, collection versions, and image digest ran Ansible, and which tests PASSED?" Design a secret-free manifest.

## 16. Key takeaways

- **execution-environment.yml is an image build definition**, not a deployment playbook or secret store.
- With ansible-builder schema **version: 3**, key sections are **images**, **dependencies** (core, runner, Galaxy, Python, system), and when needed **additional_build_steps**.
- **Collections**, **Python SDKs**, and **OS executables** are distinct dependency classes; place each in the right file and environment.
- **An EE does not replace managed-node dependencies.** Determine whether a module runs on the control node, container runner, or target host before troubleshooting.
- **Valid YAML is not enough:** generate the context, build the image, verify versions, and run smoke and integration tests.
- **Pin versions/digests** for production; carefully verify base images, package repositories, and version matrices.
- **Never embed Vault passwords, SSH keys, or cloud tokens in an image.** Supply least-privilege credentials at runtime and protect logs/artifacts.
- **Use the same EE image** from CI through staging to production to reduce toolchain drift and improve traceability.

When properly declared and verified, Execution Environments make Ansible operations far more reliable across machines and environments: playbooks, collections, SDKs, and tools travel in a versioned image, while access rights and configuration data are supplied at deployment time.
