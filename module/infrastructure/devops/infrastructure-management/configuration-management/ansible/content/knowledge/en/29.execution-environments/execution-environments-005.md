# Building Images, Pinning Dependency Sources, and Inspecting Ansible Execution Environment Contents

## 1. The problem to solve

An Ansible playbook can run fine on a laptop yet fail in CI or Automation Controller due to a different `ansible-core` version, missing collection, wrong Python SDK, missing system package, or using a different dependency download source. An **Execution Environment (EE)** solves most of that by packaging the Ansible runtime into a **container image** containing the chosen tools and libraries.

However, merely building an image is not enough. If the base image uses the `latest` tag, Python packages specify `>=`, and collections are installed without versions, two builds from the exact same commit can still produce two images with **different contents**. For consistent multi-host configuration deployment, you must combine:

1. **Describing** what the image should contain.
2. **Pinning** versions, distribution sources, and where necessary digests/hashes.
3. **Building** the image in a controlled environment.
4. **Inspecting the actual contents** of the built image, rather than just reading the declaration files.
5. **Releasing and consuming** the image by digest or approved reference in CI/Controller.

This lesson belongs to the **Execution Environments** chapter, building upon inventory, connections, playbooks, modules, collections, roles, Jinja2, Vault, and pre-change validation in the Ansible infrastructure configuration management track.

After this lesson, you will be able to explain EE dependency layers, write an `execution-environment.yml` definition for Ansible Builder 3.x, build images, verify collections/Python packages, apply supply-chain controls, and troubleshoot environment mismatch errors.

> **Scope:** Commands and versions illustrate design patterns. Before a real build, replace placeholder registry addresses and example versions with ones approved for your organization's platform. This lesson does not assume you already have registry login credentials or Podman/Docker installed on your workstation.

## 2. What does an Execution Environment contain, and where does it run?

```mermaid
flowchart TD
    S[Source: EE definition + requirements + source policy] --> B[ansible-builder]
    B --> I[OCI image: ansible-core + runner + collections + SDK + RPM]
    I --> R[CI runner or Automation Controller]
    R --> A[ansible-playbook]
    A --> H[Managed hosts via SSH / WinRM / API]
```

| Component | Role | What to verify |
|---|---|---|
| **Base image** | Provides OS, Python, and foundational tools | Publisher, registry source, CPU architecture, digest, vulnerabilities |
| **`ansible-core`** | Executes playbooks, inventory, modules, and connection plugins | Version and Python interpreter |
| **`ansible-runner`** | Supports executing Ansible from orchestration tools | Version compatible with the control platform |
| **Collections** | Modules, roles, and plugins by namespace | Name, version, source, dependencies, signatures if applicable |
| **Python packages** | SDKs for cloud, Kubernetes, HTTP, crypto, and plugins | Version, dependency resolution, interpreter, and index |
| **System packages** | OS tools or libraries such as Git, SSH, `rsync` | RPM repository, actual installed package/version |
| **Runtime config** | CA certificates, plugin paths, locale, required settings | No static secrets; works on runner/Controller |

**An EE is not a managed node.** The EE container normally runs where the job is orchestrated, connecting out to managed hosts or APIs. Python packages inside an EE **do not automatically appear on managed hosts**. For instance, a module running remotely on Linux may need libraries on the target host, whereas a cloud module using `delegate_to: localhost` usually needs its SDK inside the EE itself.

**An EE is also not the Docker image of your deployed application.** An EE image might hold `ansible-core`, `kubernetes.core`, and `kubectl`/SDKs to orchestrate infrastructure; an application image holds the software serving end users. The two image types have separate lifecycles and access controls.

### When is an EE especially valuable?

- Team members run Ansible from different operating systems or laptops.
- CI/CD runners need the exact `ansible-core`, collections, and SDKs used in production.
- Automation Controller/AWX runs jobs using managed, approved images.
- Roles combine SSH plugins, Ansible Vault, AWS, Kubernetes, or network APIs.
- The organization requires vulnerability scanning, dependency provenance tracking, release archiving, and rollback capability.

## 3. Build tooling: Ansible Builder and container runtimes

**Ansible Builder** takes a YAML definition file, generates a build context and `Containerfile`/`Dockerfile`, and invokes **Podman** or **Docker** to build the image. With Ansible Builder **3.x**, the definition file uses `version: 3`; this schema differs from older Builder v1 patterns.

| Tool/command | Purpose |
|---|---|
| `ansible-builder create` | Generates build context and build instructions, **does not build the image** |
| `ansible-builder build` | Generates build context and builds the image with the container runtime |
| `podman images` / `docker images` | Lists local images |
| `podman run` / `docker run` | Executes commands inside the image to verify contents |
| `ansible-galaxy collection list` | Lists collections actually present in the current runtime |
| `ansible-doc` | Looks up module/plugin documentation by FQCN in the runtime |
| `python -m pip list` | Lists Python packages in the current interpreter |

Check tools on the build host:

```bash
ansible-builder --version
podman --version
# If using Docker instead of Podman:
docker --version
```

Per official Ansible Builder 3.x documentation, **the base image must be an RPM-based system with a supported dnf or microdnf package manager**. Do not pick `python:3.12-slim` (Debian), Ubuntu, or Alpine directly as the base and assume Builder works identically to a hand-written Dockerfile. For custom base images, first verify the package manager, architecture, Python, and distribution policy.

Builder runs multi-stage builds such as **Base → Galaxy → Builder → Final**: setting up the Ansible base, downloading collections, resolving dependencies, and assembling required artifacts into the final image. Not everything downloaded during build stages remains in the final image; **inspecting the final image** tells you what the runtime actually holds.

## 4. Project file layout for reproducible builds

Suppose a project needs `ansible.posix` and `community.general`, the Python library `jmespath` for JSON querying, and the system tool `rsync`:

```text
ee-project/
├── execution-environment.yml
├── requirements.yml
├── requirements.txt
├── bindep.txt
├── inventory/
│   └── ci.yml
├── playbooks/
│   └── smoke.yml
└── .github/
    └── workflows/
        └── ee-build.yml
```

These files illustrate the **structure you would create in a hands-on project**; this lesson itself does not create them in the repository. If your enterprise already provides a standard EE image, you can extend it and add only the dependencies actually needed.

### Dependency layer control table

| Source | Initial pin | Extra controls for strict reproducibility |
|---|---|---|
| Base image | `registry/repo:tag` | Pin OCI digest `@sha256:...`, verify publisher/signature |
| Ansible core/runner | `==` version | Verify versions and resolved Python dependencies |
| Galaxy collections | `namespace.name` + `version` | Audit transitive collection deps and registry signatures/sources |
| Pip packages | `package==version` | Control index, hashes/lockfiles, and transitive packages |
| System/RPM | Packages in `bindep.txt` | Repo snapshots, module streams, RPM NEVRA, GPG, and patch state |
| Built image | `repo:release-tag` | Record **image digest**, scan, manifest/SBOM, and approval |

**Distinguishing `pin` and `lock`:** Writing `ansible-core==2.17.9` pins the **direct version**, without necessarily locking every indirect dependency. Writing `community.general==10.4.0` pins that direct collection, yet collections it depends on via version ranges can still shift. An **image digest** locks the final published image contents, whereas **byte-for-byte rebuildability** also requires controlling package sources, timestamps, and build tooling.

## 5. Writing `execution-environment.yml` for Builder 3.x schema

The definition below shows valid Ansible Builder 3.x structure. Version numbers are **lab examples only**, not a claim that this dependency set is tested across every platform. The base image line uses a simple tag to illustrate building; Section 7 covers switching to a digest-pinned image reference.

```yaml
# execution-environment.yml
---
version: 3

images:
  base_image:
    name: docker.io/redhat/ubi9:latest

dependencies:
  ansible_core:
    package_pip: ansible-core==2.17.9
  ansible_runner:
    package_pip: ansible-runner==2.4.0
  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt
```

Key explanations:

- `version: 3`: selects the Ansible Builder 3.x EE definition schema.
- `images.base_image.name`: RPM base image source. `latest` is intentionally **not safe for reproducibility**; switch to an approved digest before building production images.
- `dependencies.ansible_core.package_pip`: specifies the Ansible version running inside the container.
- `dependencies.ansible_runner.package_pip`: specifies the runner version for orchestration systems.
- `dependencies.galaxy`: path to the collection requirements file.
- `dependencies.python`: pip requirements file installed into the final image.
- `dependencies.system`: system packages file in **bindep** syntax.

This is a minimal template; Builder v3 also supports `additional_build_files`, `additional_build_steps`, `build_arg_defaults`, and `options`. Add them only with clear justification, and never run uncontrolled `RUN curl ... | bash` commands to pull tools from unapproved sources.

### 5.1. Pinning collections with `requirements.yml`

```yaml
# requirements.yml
---
collections:
  - name: ansible.posix
    version: '2.0.0'
  - name: community.general
    version: '10.4.0'
```

Verify these releases exist in your **approved Galaxy/Automation Hub** and are compatible with the chosen `ansible-core` and Python versions. If a collection depends on others, dependency resolution may pull additional versions outside the direct list; after building, list all installed collections and compare against your expected list.

In real projects, avoid wide version ranges in `requirements.yml` when strong reproducibility is required. Never pin to mutable Git branches if you need exact build tracking; when Git installs are unavoidable, pin a commit SHA and control the source.

### 5.2. Pinning pip dependencies with `requirements.txt`

```text
# requirements.txt
jmespath==1.0.1
requests==2.32.3
```

Do not list `ansible-core` and `ansible-runner` again here since they have dedicated keys. For cloud SDKs (`boto3`/`botocore`), Kubernetes SDKs, or network plugins, select versions matching collection documentation and the Python runtime; avoid `latest` or untested wide ranges.

**Direct pins do not lock transitive dependencies.** `requests==2.32.3` depends on other packages that pip may resolve differently over time. For strict control, use constraints/lockfiles generated by approved tools, verify hashes on install, and build from a controlled index or wheelhouse. When using pip `--require-hashes`, transitively resolved packages must also be locked/hashed per pip rules; design the workflow to stay compatible with how Builder installs collection-declared requirements.

### 5.3. System dependencies with `bindep.txt`

```text
# bindep.txt
rsync [platform:rpm]
git [platform:rpm]
```

These lines request the respective packages during RPM-based builds. **Do not treat bindep syntax as an RPM lockfile**: the package manager still picks versions from configured repositories. For reproducibility and auditing, use controlled repository snapshots or mirrors, and extract the actual list of installed RPMs after building.

When collections declare Python/system requirements, Ansible Builder can **introspect collection metadata** and add those dependencies automatically. However, packages may be excluded, shift across versions, or require dedicated repositories. Never read only your project's `requirements.txt` and assume it represents everything inside the final image.

## 6. Image build workflow with Ansible Builder

Before building, confirm `execution-environment.yml` and the three requirements files are in place, and the build host has Ansible Builder 3.x and Podman/Docker installed. Examples below use **Podman**.

### 6.1. Inspect the build context before executing

```bash
cd ee-project

# Generate context and Containerfile without building the image yet.
ansible-builder create \
  --file execution-environment.yml \
  --context context
```

`create` generates the build files so you can inspect the base image source, collection installation stages, Python/system packages, and custom steps. `context/` is generated build output rather than a reviewed source input; normally exclude it from source control unless required, though you can archive the **release build context** as an audit artifact in protected storage.

### 6.2. Build the image locally

```bash
ansible-builder build \
  --file execution-environment.yml \
  --tag localhost/ansible-ee-demo:0.1.0 \
  --container-runtime podman

# List the newly built image.
podman images
```

In Docker environments, pass `--container-runtime docker` and run `docker images`. `localhost/ansible-ee-demo:0.1.0` is only a **local testing tag**. A tag does not prove an image has never been overwritten; when releasing, record the registry digest.

Build success also depends on network access and package sources. If `galaxy`, pip indexes, or RPM repositories require authentication, the CI/build runner needs **ephemeral credentials** and valid registry settings; never embed passwords/tokens in committed files or `ARG`s stored in build history.

### 6.3. Distinguishing build failures from playbook failures

| Stage | Example failure | Where to check |
|---|---|---|
| Base | Cannot pull UBI9; wrong registry/architecture | Pull permissions, network, digest, architecture match |
| Galaxy | Collection/version missing in Hub or auth required | `requirements.yml`, allowed registry, token, signature |
| Python dependency | Pip cannot resolve versions or no wheel exists | Python version, index, pip resolution, system build tools |
| RPM dependency | Package missing in repo | `bindep.txt`, repository snapshot, package manager |
| Final | Copy/install fails, package conflict | Build logs, stage contents, and Builder config |
| Runtime | `ansible-doc` cannot find module; SDK missing | **Run commands inside the final image**, not only on the build host |

A successful Builder run does not guarantee playbooks will work against real hosts; proceed with content inspection and smoke tests in the following sections.

## 7. Pinning dependency sources: from versions to digests

### 7.1. Base image: do not rely solely on tags

Tags like `latest`, `9`, or `stable` can be updated by publishers to point to newer images. When your system needs exact reproducibility of an approved base, obtain the **OCI image digest** from a trusted registry and reference it as:

```yaml
# Reference example only; MUST replace <approved-digest> with a real SHA-256.
images:
  base_image:
    name: docker.io/redhat/ubi9:latest@sha256:<approved-digest>
```

**This line intentionally uses a placeholder and cannot be built verbatim.** In real projects, the digest is a 64-character SHA-256 string matching a verified manifest—never invent one by hashing a tag name. For multi-architecture images, distinguish the **manifest list/index digest** from the **per-architecture image digest**, and confirm the image matches your build host and EE execution architecture. When pulling via internal mirrors, verify mappings and signatures against approved origins.

One way to inspect pulled digests/images on a host with Podman:

```bash
podman pull docker.io/redhat/ubi9:latest
podman images --digests
podman image inspect docker.io/redhat/ubi9:latest
```

Cross-check the digest with the official registry/publisher, record it in the release manifest, and review before replacing `images.base_image.name`. `podman image inspect` formats vary across engine versions; **never copy a local image ID and mistake it for a registry digest**.

### 7.2. Galaxy and Automation Hub: pin sources, not just names

Two different registries can host different contents under the same `namespace.collection` name or enforce different certification rules. Select an organization-approved distribution source:

- Public Galaxy for learning or vetted community content.
- Automation Hub or private Automation Hub with access control, verified publishers, and support/certification policies.
- Internal mirrors/registries synced from verified upstreams for air-gapped environments.

Beyond `requirements.yml`, configure the **Galaxy server list, permissions, and CA certificates** on the builder. Example `ansible.cfg` containing only the URL (replace with your real Hub URL):

```ini
# ansible.cfg - endpoint only, NO tokens.
[galaxy]
server_list = company_hub

[galaxy_server.company_hub]
url = https://hub.example.test/api/galaxy/content/published/
```

In Builder v3, you can pass the config file into the build context via `additional_build_files` and copy it before the Galaxy stage with `additional_build_steps`:

```yaml
# Add to execution-environment.yml if an internal Hub is required.
additional_build_files:
  - src: files/ansible.cfg
    dest: configs

additional_build_steps:
  prepend_galaxy:
    - COPY _build/configs/ansible.cfg /etc/ansible/ansible.cfg
```

This snippet **assumes the file is located at `files/ansible.cfg`**, not `ansible.cfg` at the root directory. Keep paths and filenames consistent when adapting the template. Because the config file contains **no token**, it can enter the build context; Hub download credentials must be injected securely at build time via runner/container engine mechanisms. Never put tokens into `additional_build_files`, `additional_build_steps`, `build_args`, `ENV`, or layer history.

### 7.3. Verifying collection signatures when supported by the source

When the distribution server provides collection signatures and your organization maintains an approved public key/keyring, Ansible Builder supports passing the keyring during build:

```bash
# Keyring path is illustrative; must come from a trusted source.
ansible-builder build \
  --file execution-environment.yml \
  --tag localhost/ansible-ee-demo:0.1.0 \
  --galaxy-keyring /secure/path/approved-collections.kbx
```

The keyring must hold **independently verified public keys**; never trust a new key merely because a registry returned it over the same untrusted channel. Galaxy signatures apply only to supported registries/install types; installs from Git, local source directories, or URL tarballs do not automatically undergo the same Galaxy signature checks. If you require at least one valid signature, explicitly configure the signature policy and test missing/invalid-signature cases.

Per CLI documentation, if `--galaxy-keyring` is omitted, Builder **does not enable collection signature verification automatically**. Moreover, verifying collection signatures does not verify Python wheels, RPMs, or the base image; those require separate control layers.

### 7.4. Python and RPM: versions alone do not establish a trusted source

`==` stops pip from upgrading a direct package, yet an untrusted or mutable index can still serve unexpected contents for that version. Stronger controls include:

1. Selecting authorized pip indexes with proper CA/TLS verification.
2. Using dependency lockfiles and hashes for wheels/sdists where compatible with your pipeline.
3. Preventing dependency confusion when both private and public indexes exist.
4. Using RPM repository snapshots, GPG verification, and post-build system package audits.
5. Recording actual resolution outputs and running software composition / security scans.

Never embed registry secrets in `https://user:password@...` URLs committed to Git or printed in logs. Use CI/container-engine credential injection or secret mounts, verifying no secret enters image layers, history, or build context.

## 8. Inspecting contents **inside the final image**

The definition file expresses the builder's **intent**; the final image is the **reality** runners execute. Always run checks inside the built image rather than trusting exit code 0 from `ansible-builder build`.

### 8.1. Checking Ansible, Runner, and Python

```bash
podman run --rm \
  --entrypoint /bin/sh \
  localhost/ansible-ee-demo:0.1.0 \
  -c 'ansible --version && python -m pip --version && python -m pip list'
```

If the base image does not map `python` to the configured Python interpreter, use `python3` or the specific interpreter path. Inspect **the exact interpreter Ansible uses**, rather than inferring from `pip list` in another environment.

You can compare `ansible --version` against your EE definition and inspect `ansible-runner` metadata:

```bash
podman run --rm \
  --entrypoint /bin/sh \
  localhost/ansible-ee-demo:0.1.0 \
  -c 'python -m pip show ansible-runner ansible-core jmespath requests'
```

If output lacks a declared package, inspect build logs, interpreter paths, dependency resolution steps, and the final stage. **Never mark an image as passing solely because a package appears in `requirements.txt`.**

### 8.2. Checking all collections and FQCNs

```bash
podman run --rm \
  --entrypoint /bin/sh \
  localhost/ansible-ee-demo:0.1.0 \
  -c 'ansible-galaxy collection list && ansible-doc -t module ansible.posix.synchronize'
```

Beyond directly declared collections, inspect **every** collection in the output; extras may be pulled as transitive dependencies or preinstalled in the base image. Verify the exact FQCNs your playbooks call—for example, `ansible.posix.synchronize` also requires `rsync` on the relevant execution endpoints. For `community.general`, check the actual modules your project uses with `ansible-doc -t module <FQCN>`.

### 8.3. Checking system packages

If the base image is RPM-based with RPM utilities present:

```bash
podman run --rm \
  --entrypoint /bin/sh \
  localhost/ansible-ee-demo:0.1.0 \
  -c 'rpm -q rsync git && rpm -qa'
```

`rpm -q` verifies `rsync`/`git` are present; `rpm -qa` prints installed package versions. Minimal images may omit query tools; in that case verify via executables (`command -v`), SBOMs, or organizational image inspection tools. Listing packages does not prove they are vulnerability-free; run dedicated CVE/policy scans.

### 8.4. Verifying runtime behavior inside the container, not just package lists

```bash
podman run --rm \
  --entrypoint /bin/sh \
  localhost/ansible-ee-demo:0.1.0 \
  -c 'ansible-doc -t module ansible.builtin.uri >/dev/null && command -v rsync && python -c "import jmespath, requests; print(jmespath.__version__, requests.__version__)"'
```

This catches broken Python imports, binaries missing from `PATH`, or unreadable modules at runtime. Even so, **this smoke check still does not prove production connectivity**: credentials, CAs, WinRM/SSH, and target cloud APIs must be tested separately.

## 9. Creating an Ansible smoke test inside the EE

After verifying versions and modules, test that Ansible actually parses and executes a playbook inside the final image. Create a simple **localhost-only** play needing no production credentials, using assertions to validate filtered output rather than merely checking for no errors:

```yaml
# playbooks/smoke.yml
---
- name: Verify EE runtime and JMESPath filter
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"
    records:
      - name: app01
        ready: true
      - name: app02
        ready: false
  tasks:
    - name: Query JSON-like structure with community.general
      ansible.builtin.set_fact:
        ready_names: "{{ records | community.general.json_query('[?ready==`true`].name') }}"

    - name: Assert filter returned expected data
      ansible.builtin.assert:
        that:
          - ready_names == ['app01']
```

**Code note:** In JMESPath, backticks enclose the literal `true`. Because the expression sits inside a YAML string, preserve quoting carefully when adapting into real roles. A `skipped` task proves nothing about filter/module functionality; here `set_fact` invokes the filter and `assert` validates its output.

With a container engine mounting the project directory:

```bash
# Run from ee-project; source directory is mounted read-only.
podman run --rm \
  --mount type=bind,src="$PWD",dst=/runner/project,ro \
  --workdir /runner/project \
  --entrypoint /bin/sh \
  localhost/ansible-ee-demo:0.1.0 \
  -c 'ansible-playbook -i localhost, playbooks/smoke.yml'
```

Here `-i localhost,` is Ansible's single-host inline inventory syntax (the trailing comma is required). The play sets `connection: local` and executes entirely inside the EE. A read-only bind mount prevents the container from modifying source files, though it **does not by itself block network access or elevated runtime privileges** if configured. Do not mount `~/.aws`, the Docker socket, or Vault secrets during smoke tests unnecessarily.

### Promoting smoke tests to integration testing

An image passing local smoke tests still requires validation against a **staging inventory** covering SSH/WinRM connectivity, Ansible Vault, cloud SDKs, and real APIs. Separate the pipeline stages: build config check → build → introspection → smoke test → staging integration → approval/publish → production use. Never treat `--check` as proof that all APIs or modules executed full operations.

## 10. Recording actual software contents: manifests, SBOMs, and security checks

After building, generate a **manifest** from the built image:

```bash
# Capture pip package list for comparison.
podman run --rm --entrypoint /bin/sh localhost/ansible-ee-demo:0.1.0 \
  -c 'python -m pip freeze'

# Capture Galaxy collections and RPM list.
podman run --rm --entrypoint /bin/sh localhost/ansible-ee-demo:0.1.0 \
  -c 'ansible-galaxy collection list && rpm -qa'
```

These outputs help diff builds over time, yet they **are not a complete SBOM**: they omit origin metadata, non-pip/non-RPM files in the base image, and full licensing details. When your organization runs CycloneDX/SPDX SBOM tooling such as Syft, scan the **final image** and archive the SBOM alongside the artifact/image digest.

### Minimum verification baseline

| Check | Collected evidence | Reason |
|---|---|---|
| Image ID and digest | Registry reference, repo digest, architecture, image metadata | Identifies the **exact** image being executed |
| `ansible --version` | Ansible core, Python interpreter, module paths | Detects runtime mismatches |
| `ansible-galaxy collection list` | Namespace, version, path | Shows both direct and transitive collections |
| `ansible-doc` | Specific module FQCN | Confirms collection provides features required by playbooks |
| `pip freeze` | Python packages and versions | Verifies actual resolution |
| `rpm -qa` | System packages and versions | Audits OS/runtime dependencies |
| SBOM | Components, versions, identifiers, dependency metadata | Supply-chain analysis and auditing |
| Vulnerability scan | Policy findings, package/OS CVEs | Surfaces known security exposures |
| Signature/attestation | Build source and publisher proof | Evaluates authenticity and provenance |

**Not every CVE carries identical risk.** Evaluate OS release context, vendor backports/fixes, reachability, and organizational policy. Conversely, never ignore scan findings simply because a playbook runs without error.

### Capturing post-build evidence

Every image release should have a release record:

```text
EE release: registry.example.test/automation/ansible-ee:1.0.0
Image digest: sha256:<verified-image-digest>
Build source: <Git commit / build job ID>
Base image digest: sha256:<approved-base-digest>
ansible-core: <actual-version>
ansible-runner: <actual-version>
Collections: <actual-name-version-list>
Python/RPM: <collected-manifest>
Smoke test: PASS / FAIL
Vulnerability policy: PASS / FAIL
Signer/provenance: <verified-source>
```

This is a **report template**, not output from a build run in this lesson. Never fill placeholders with guessed values. Reports and SBOMs must bind to the exact image digest, not just an overwritable tag.

## 11. Pushing images to a registry and consuming by digest

Assume the image built cleanly and passed all checks. An operator or pipeline authorized for the internal registry can tag and push it:

```bash
# Registry hostname is illustrative, not a provisioned endpoint.
podman tag localhost/ansible-ee-demo:0.1.0 \
  registry.example.test/automation/ansible-ee:1.0.0

# Authenticate via an authorized credential mechanism before pushing.
podman push registry.example.test/automation/ansible-ee:1.0.0
```

Registry credentials should be supplied via a secret store or secure login flow; avoid `podman login -p <password>` which exposes passwords in shell history or process arguments. Use `--password-stdin` or native CI login mechanisms, and never print tokens in logs.

After pushing, capture the **registry image digest** (from push output or registry API/inspection) and verify the registered artifact:

```text
registry.example.test/automation/ansible-ee@sha256:<verified-image-digest>
```

Where supported, configure this digest reference as the **Execution Environment image** on Job Templates or in CI. If a Controller UI only accepts tags, enforce immutable tags in the registry and verify the pulled image digest on execution nodes. In strict workflows, **pulling/running by digest** prevents tag movement between approval and execution.

**Never confuse the base image digest with the final EE image digest.** The final image layers ansible-core, runner, collections, RPMs, and Python packages on top and therefore has its own digest. The final image digest is determined **after** building/pushing, never derived upfront from `execution-environment.yml`.

## 12. Integrating EEs into CI/CD and Automation Controller/AWX

### 12.1. EE build pipeline

```mermaid
flowchart TD
    A[Commit: definition and dependency files] --> B[Syntax check + approved sources]
    B --> C[ansible-builder create]
    C --> D[ansible-builder build]
    D --> E[Inspect contents inside final image]
    E --> F[Smoke test + integration]
    F --> G[SBOM, vulnerability + signature policy]
    G --> H{All quality gates pass?}
    H -- No --> X[Block publish, fix sources or dependencies]
    H -- Yes --> I[Push image]
    I --> J[Record digest + provenance]
    J --> K[Approve EE for Controller usage]
```

Steps requiring **no production credentials** (definition linting, version inspection, unit smoke tests) can run on pull requests in isolated runners. Building against private Hubs, scanning/publishing, and attaching images to Controller require protected runners, credentials, and approvals. Never expose production registry push tokens to untrusted PR jobs.

Example shell skeleton for a CI job with Podman and Ansible Builder installed:

```bash
set -euo pipefail

ansible-builder create --file execution-environment.yml --context context
ansible-builder build --file execution-environment.yml \
  --tag localhost/ansible-ee-demo:0.1.0 \
  --container-runtime podman

podman run --rm --entrypoint /bin/sh localhost/ansible-ee-demo:0.1.0 \
  -c 'ansible --version && ansible-galaxy collection list && python -m pip list'

podman run --rm --entrypoint /bin/sh localhost/ansible-ee-demo:0.1.0 \
  -c 'ansible-doc -t module ansible.posix.synchronize >/dev/null && command -v rsync'

# Only after tests and policy gates PASS, proceed to a separate sign/publish step.
```

If the pipeline runs a separate image/SBOM scanner, scan the **exact built image ID/digest**, never re-pull `latest` from a registry and scan something else. Protect workflow definitions and tags, and log the Git SHA, Builder version, image architecture, and digest for traceability.

### 12.2. Using with Automation Controller/AWX

In Automation Controller/AWX, administrators register the verified EE image, attach a credential to **pull the image** if the registry is private, and assign the EE to Job Templates or defaults. When a job runs, the EE's modules/collections/Python SDKs come from that registered image—**not** arbitrary libraries on an operator's laptop.

| Controller object | Relationship to EE |
|---|---|
| Execution Environment | Points to the approved registry image |
| Container Registry Credential | Allows Controller/runners to pull the image if needed |
| Project | Supplies playbooks and roles at a specific Git revision |
| Inventory | Defines managed hosts or API targets |
| Machine/Vault/Cloud Credentials | Supplies runtime connection and decryption rights, **never baked into the image** |
| Job Template | Binds EE, project, inventory, and credentials |

**Registry credentials to pull images**, **Ansible Vault passwords to decrypt variables**, **SSH credentials to access managed hosts**, and **API tokens to call cloud APIs** serve four separate purposes. Never mix them in Dockerfiles or build files. Inject each credential only where authorized under RBAC and least privilege.

### 12.3. Updating an EE is not automatically upgrading playbooks

Changing an EE image can upgrade `ansible-core`, collections, or SDKs, altering module behavior even when **playbook code is unchanged**. Review EE updates like software releases:

1. Build a new image release instead of overwriting an older release tag.
2. Run syntax checks, Molecule, and integration tests using the **new EE**.
3. Compare manifests/SBOMs and collection breaking changes.
4. Update Job Templates or CI image references through an approval process.
5. Monitor live jobs and retain the prior digest for rollback if policy permits.

Do not switch every job onto a new EE simultaneously if roles or inventories carry differing risk profiles; roll out via canary jobs or test projects first.

## 13. Troubleshooting common EE build and runtime issues

| Symptom | Possible cause | Remediation |
|---|---|---|
| Builder rejects schema | Using v1 syntax with Builder 3.x, wrong top-level key, or indentation | Verify `version: 3` against your actual Builder version's schema |
| Unsupported base image | Image uses Alpine/Debian or lacks dnf/microdnf | Pick a compatible RPM-based base or another approved build process |
| Failed to pull base image | Wrong tag/digest, missing registry auth, or untrusted certificate | Check repo, digest, CA, image architecture, and pull credentials |
| Galaxy download failed | Collection/version absent in Hub, missing token, or wrong registry | Check `requirements.yml`, `ansible.cfg`, server list, and permissions |
| Collection installed, module missing | Unexpected version, wrong FQCN, or wrong search path | Run `ansible-galaxy collection list` and `ansible-doc` **inside the final image** |
| Pip resolver conflict | SDKs require incompatible Python versions | Cross-check Ansible core, collection runtime, and Python constraints; select compatible versions |
| Cloud module reports `No module named boto3` | SDK missing in the interpreter running the module | Run `python -m pip list` inside the EE or on the delegated host |
| `rsync`/Git missing | Omitted from `bindep.txt` or unavailable in RPM repo | Inspect build output, `rpm -q`, command paths, and RPM sources |
| Works locally, fails on Controller | Controller pulls a different EE image/tag/digest or architecture | Inspect Job Template and actual image pulled on the execution node |
| TLS error to Galaxy/PyPI/cloud | Missing internal CA, wrong endpoint/proxy | Configure trust store in the **appropriate build/runtime stage**; never blindly disable TLS |
| Rebuilding same Git SHA yields different digest | Moving base tag, shifted package repos/indexes, non-deterministic build | Compare base image digests, transitive pins, RPM repos, and build-tool versions |
| Scan flags CVEs | Base OS or package contains known vulnerability | Check vendor advisories, apply patches, rebuild, and retest |
| Runner cannot pull private EE | Missing registry credential or namespace permission | Grant scoped pull permission; check certificates and image reference |
| Module needing remote host dependency still fails | Dependency placed on wrong side (controller vs. managed host) | Read module docs: verify whether library belongs in EE or on target host |

### Layered troubleshooting mindset

Do not start by upgrading everything to `latest`. Check sequentially:

1. **Sources:** are URLs, repo names, permissions, and versions/digests right?
2. **Build:** did Ansible Builder 3.x and the container runtime build cleanly?
3. **Contents:** what do `ansible --version`, `pip list`, `ansible-galaxy collection list`, and `rpm -qa` report inside the final image?
4. **Execution:** does the task run in the EE, on a delegated host, or on the managed node? Where must dependencies reside?
5. **Security:** are CAs, SSH/Vault/cloud credentials, proxies, and registry pull permissions scoped properly?
6. **Application:** do the playbook and services on target hosts actually reach desired state idempotently?

**Never blame the image solely from a `MODULE FAILURE` message.** A module may be intact inside the EE yet fail due to SSH, `become`, missing libraries on the managed node, or cloud API permissions. Confirm where the module executes before modifying the image.

## 14. Controlled image upgrades and rotation

Over time, base images, Python runtimes, and collections receive patches. An EE should not stay frozen forever just because it once passed tests, nor should upgrades be bundled recklessly with unrelated application changes.

### Safe update workflow

1. Open a dedicated upgrade request with clear scope: base OS CVE, new Ansible core, collection deprecation, or SDK API change.
2. Fetch the new base image from an approved registry and **record its digest**. Never change `latest` blindly.
3. Update `requirements.yml`, Python locks/constraints, and RPM snapshots as appropriate.
4. Run Builder, archive build metadata, diff old vs. new manifests, and scan for vulnerabilities.
5. Run lint/syntax, Molecule, and integration tests using the **new EE** on a representative environment.
6. Publish the image under a new version tag; record its digest and approval evidence.
7. Move a canary Job Template or pipeline onto the new image and monitor results.
8. Migrate remaining jobs under change control while keeping rollback capability to the prior digest as policy allows.

Never edit `execution-environment.yml` directly on a production branch to bypass checks. The EE lifecycle needs an owner, review cadence, signature policy, and a contingency plan if registry access fails or an older image is revoked.

### Do not confuse image rollback with infrastructure rollback

Switching back to an old EE image only reverts the **Ansible tooling used for future jobs**. It **does not undo** changes a newer playbook already applied to managed hosts or clouds. If a deployment altered databases, services, or networking, maintain dedicated configuration and data rollback plans.

## 15. Hands-on exercises and solution hints

### Exercise A — Why do two builds differ?

**Prompt:** The repository did not change, yet Monday's build and Friday's build produced two images with different digests. The EE definition uses `docker.io/redhat/ubi9:latest` and `community.general` without a version. What could have happened?

**Hint:** The base tag or collection was updated between builds; indirect pip/RPM dependencies may also have shifted. Pin the base digest, collection versions, control pip/RPM sources, and save content manifests for diffing.

### Exercise B — Version pinned in file, yet module missing in image

**Prompt:** `requirements.yml` declares `community.general`, yet Controller reports `community.general.ufw` is not found. What should you inspect first?

**Hint:** Identify which image Controller uses, then run `ansible-galaxy collection list` and `ansible-doc -t module community.general.ufw` inside the **actual image**. Next inspect installed versions and collection paths, rather than reading laptop requirements files.

### Exercise C — Python SDK on the wrong machine

**Prompt:** The EE includes `boto3`, yet a `amazon.aws.ec2_instance_info` task with `delegate_to: api_runner` fails with `No module named boto3`. Why?

**Hint:** The Python SDK must exist in the environment **where the module executes**. If the task delegates to a Linux gateway, inspect the interpreter/SDK on that gateway or move the AWS API call back to localhost inside the EE if network policy permits.

### Exercise D — Galaxy token leaked into image history

**Prompt:** Someone put an Automation Hub token in `RUN` and `ENV` inside `additional_build_steps` to fix a `401` error. What is the problem?

**Hint:** The token can persist in source control, build logs, image layers/history, or artifacts. Revoke the exposed token, rebuild from clean sources, and use container-runtime/CI build-time secret injection.

### Exercise E — Pinning vs. signature verification

**Prompt:** An EE pins `community.general:10.4.0` from a mirror without signature verification. Can you claim to have verified the author and collection integrity?

**Hint:** No. A version only specifies the requested release. You must verify the publisher/registry, trusted public keys, and signatures if supported by the distribution server, or another provenance control. Also inspect what collection was **actually installed**.

### Exercise F — Green smoke test, failed deployment

**Prompt:** `ansible --version`, `pip list`, and the `localhost` smoke test all pass. In production, the playbook fails to connect over WinRM. Was the CI build broken?

**Hint:** Not necessarily. Inspect WinRM dependencies (`pywinrm`), connection plugins, network reachability to Windows, TLS CAs, credentials, and the WinRM listener. Local smoke tests do not verify managed host connectivity.

### Exercise G — New tag or new image digest?

**Prompt:** CI reported pushing `registry.example.test/automation/ansible-ee:1.0.0`. Next week someone pushes that same tag with a different image. Could Controller run different contents?

**Hint:** Yes. Tags can move unless the registry blocks overwrites. Record the approved image digest, enforce immutable tags or digest references where supported, and verify pulled images before running production jobs.

### Exercise H — Using `ansible-builder introspect` to declare an image secure?

**Prompt:** A build step runs `ansible-builder introspect` on collections and concludes the final image is fully checked and CVE-free. Is that conclusion valid?

**Hint:** No. `introspect` primarily parses Python/system dependencies declared by collections; it is **not** a full final-image verifier or CVE scanner. Run verification inside the final image, generate an SBOM, and run separate security scans.

## 16. Checklist before approving an EE image

- [ ] Definition uses valid Ansible Builder 3.x schema (`version: 3`) and a supported RPM base.
- [ ] Base image publisher, architecture, tag/digest, and signature policy are verified.
- [ ] Direct `ansible-core`, `ansible-runner`, collection, and Python package versions are pinned.
- [ ] Transitive dependencies, RPM sources, pip index, Galaxy/Hub sources, and certificate state are reviewed.
- [ ] No passwords, tokens, private keys, or real credentials in definitions, Dockerfiles, build args, layers, or logs.
- [ ] `ansible-builder create` produces valid context; `ansible-builder build` succeeds on an authorized runner.
- [ ] Verified `ansible --version`, `pip list`, `rpm -qa`, and `ansible-galaxy collection list` **inside the final image**.
- [ ] Checked FQCNs of actually used modules via `ansible-doc`.
- [ ] Executed smoke tests with assertions and integration tests with appropriate staging inventory/credentials.
- [ ] Generated manifest/SBOM, ran vulnerability scans, and evaluated provenance/signature policies.
- [ ] Recorded Git SHA, build job, base digest, final image digest, and verification evidence.
- [ ] Published image to an authorized registry with tag-overwrite protection and scoped pull permissions.
- [ ] CI/Controller actually reference the **exact approved image**; no implicit `latest`.
- [ ] Assigned an owner, upgrade cadence, periodic checks, and rollback plan to prior images.

## 17. Official references

- [Ansible Builder — Execution environment definition (schema v3)](https://docs.ansible.com/projects/builder/en/latest/definition/): structure of `version: 3`, `images`, `dependencies`, and build steps.
- [Ansible Builder — CLI Usage](https://docs.ansible.com/projects/builder/en/latest/usage/): `create`, `build`, container runtimes, keyrings, and build flags.
- [Ansible Builder — Collection-level dependencies](https://docs.ansible.com/projects/builder/en/latest/collection_metadata/): how Builder introspects collection-declared requirements.
- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): selecting registries and verifying signatures when installing collections.
- [Ansible — Verifying collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_verifying.html): checking consistency and signatures of installed collections.
- [Ansible Navigator — Subcommands](https://docs.ansible.com/projects/navigator/subcommands/): using Navigator to inspect images/collections and run commands inside an EE.

Linked documentation targets current online docs; **when your project uses older Ansible Builder or collection versions, consult documentation matching your running versions**. Sample versions and URLs in this lesson illustrate workflow, not a pre-built or verified production image.

**Conclusion:** Execution Environments unify the Ansible toolkit across CI and orchestration platforms, yet **do not create reproducibility or supply-chain security automatically**. For reliable rollouts, pin base images and dependency sources, control resolution, build in trusted environments, verify **final image contents**, and release and consume images by digest alongside test evidence. This forms the foundation for consistently managing multiple hosts with inventories, roles, collections, and Vault.
