# Releasing Immutable Images and Standardizing Usage Across Workstations, CI, and Controller

An Ansible playbook can succeed on a laptop yet fail in CI or Automation Controller because each environment runs a different version of `ansible-core`, collections, Python libraries, or system binaries. A project might pin `requirements.yml` yet miss a library on the Controller; or all three places run `ansible-ee:latest` while that tag resolves to different images over time.

An **Ansible Execution Environment (EE)** packages the Ansible runtime and dependencies into a container image. For true consistency, DevOps teams should **build once, test, push to a registry, record the digest, and run that exact digest** across personal workstations, CI, and Controller. Sharing a mutable tag or rebuilding independently per environment is not the same as consuming the exact same artifact.

This lesson belongs to the **Execution Environments** chapter of module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. It builds on inventory, connections, playbooks, modules, Jinja2, roles, collections, Ansible Vault, and pre-change validation for consistent, traceable multi-host infrastructure automation.

> **Core rule:** Build an EE in a trusted pipeline, verify its contents, push to a registry, and distribute `registry/repository@sha256:digest` of the **published manifest**. Keep that image immutable; to update dependencies or patch CVEs, create a **new release** rather than mutating the old image.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish what lives inside the EE from what is supplied to the container at runtime.
- Differentiate `container image`, `image tag`, `digest`, `image ID`, `container`, and `release manifest`.
- Author `execution-environment.yml` using **Ansible Builder schema v3**, declaring Ansible, collections, Python, and system packages.
- Build, inspect, and push an EE, then capture the registry-stored image digest.
- Run the exact digest via `ansible-navigator` on laptops, container commands in CI, and Job Templates in Controller/AWX.
- Handle differences caused by CPU architecture, project commits, inventory, runtime mounts, networking, and credentials.
- Diagnose drift, version conflicts, and registry/pull policy errors.
- Design release, promotion, supply-chain security, rollback, and secret-safe operational workflows.

## 2. What an EE contains and does not contain

An EE is a **container image used to run Ansible from the control node**. Typical contents:

| Component | Examples | Why packaged |
|---|---|---|
| Base OS and system libraries | RPM-based base, OpenSSH client, Git | Provides a consistent execution foundation |
| `ansible-core` | Project-tested version | Determines engine, built-in modules, playbook parsing |
| `ansible-runner` | Compatible runner | Supports integration with automation tools and Controller |
| Ansible collections | `ansible.posix`, `community.general` | Modules/plugins needed by playbooks |
| Python packages | `jmespath`, `netaddr`, `pywinrm` when needed | Controller-side Python dependencies for plugins/modules |
| Public CA certificates | Approved internal CAs | Enables TLS verification for internal endpoints |

**Never package into the image:** Vault passwords, SSH private keys, production API tokens, cloud accounts, sensitive inventories, private signing keys, or config files holding credentials. These must be protected by Vault, secret managers, Controller Credentials, or runtime injection and exposed only to authorized jobs.

### Separating the EE from other Ansible inputs

~~~mermaid
flowchart TB
    A["EE image<br/>Ansible, Runner, Collections<br/>Python, OS packages"] --> J["Ansible job"]
    B["Project revision<br/>Playbooks, roles, templates"] --> J
    C["Inventory / extra vars / ansible.cfg"] --> J
    D["Runtime-supplied credentials<br/>SSH, Vault, cloud API"] --> J
    E["Container engine / network<br/>mounts / CPU architecture"] --> J
    J --> F["Managed nodes<br/>Linux, Windows, network devices"]
~~~

An EE standardizes the **runtime** without replacing Git commits, inventories, permissions, networking, Vault, or managed node state. Two jobs running the exact same EE digest can still yield different outcomes if one uses an older project revision, a different inventory, or lacks connection privileges.

## 3. Why a tag does not equal an immutable image

Images are often referenced by tag:

~~~text
registry.example.invalid/infra/ansible-ee:2026.12.01-1
~~~

A tag is a human-readable **pointer** that can in principle be overwritten unless the registry enforces tag immutability. With `:latest`, pulling at two different times is even more likely to fetch different images.

A digest-based reference:

~~~text
registry.example.invalid/infra/ansible-ee@sha256:<64-hex-chars>
~~~

`<64-hex-chars>` is a structural placeholder, **not a valid pullable digest**. Obtain the real value from the registry after pushing. The digest uniquely identifies the OCI image manifest content; whenever the manifest changes, the hash changes.

| Reference type | Purpose | Stability |
|---|---|---|
| `:latest` | Quick lab tests | Low; tag moves over time |
| `:2026.12.01-1` | Human-readable release identifier | Good if registry blocks tag overwrites |
| `@sha256:...` | Executing one exact artifact | Strongest image identification |
| Local image ID | Managing images inside a container engine | Do not substitute for registry manifest digest |

**A digest does not guarantee a registry retains the artifact forever.** If a registry garbage-collects or deletes images/layers, pulls will fail. Long-term rollback and auditing require retention policies, mirrors, or OCI artifact archiving.

### Multi-architecture considerations

An OCI index/manifest list can contain both `linux/amd64` and `linux/arm64` builds. The same **index digest** resolves to different per-architecture manifests. Therefore:

- Document the architecture of laptops, CI runners, and execution nodes.
- Test each supported architecture.
- For maximum parity, standardize on one platform such as `linux/amd64`; on macOS/Windows laptops, containers run inside Linux VMs or WSL.
- When investigating drift, compare the per-architecture manifest digest actually executed by the runtime, not only the index digest.

**Same image digest does not mean identical files, host kernel, mounts, and network.**

## 4. One-image workflow across three environments

~~~mermaid
flowchart TD
    A["EE definition + dependency pins<br/>Git commit"] --> B["Trusted EE build pipeline"]
    B --> C["Build candidate image"]
    C --> D["Verify deps, smoke/integration tests<br/>scan + SBOM"]
    D --> E{"Gates pass?"}
    E -- No --> X["Stop, do not publish"]
    E -- Yes --> F["Push to container registry"]
    F --> G["Capture registry digest"]
    G --> H["Protected release manifest"]
    H --> L["Laptop / ansible-navigator"]
    H --> M["CI / syntax + integration tests"]
    H --> N["Controller / Job Template"]
~~~

The pipeline rebuilds the image only when the EE source or dependencies change. Playbook CI, laptops, and Controller **pull the approved image**; they do not run `pip install` or `ansible-galaxy collection install` for newer versions on every job run.

Record **two identifiers** for every deployment:

1. `ee_image_ref` by digest: the execution runtime.
2. Git commit or `project_revision`: the playbooks/roles/templates executed.

Changing the project commit while keeping the EE digest is a new automation release. Changing the EE while keeping the project commit still requires retesting the pair because the runtime changed.

## 5. Declaring an EE with Ansible Builder v3

Ansible Builder reads `execution-environment.yml`, generates a build context and Dockerfile/Containerfile, and invokes Podman/Docker to build the image. Builder 3.x uses `version: 3`. Builder currently requires an **RPM-based base image** with `dnf` or `microdnf`; do not substitute Ubuntu/Debian/Alpine and expect the same behavior.

Example layout:

~~~text
ansible-project/
├── execution-environment.yml
├── requirements.yml
├── requirements.txt
├── bindep.txt
├── playbooks/
│   ├── verify-ee.yml
│   └── site.yml
├── inventories/
│   ├── lab/hosts.yml
│   └── production/hosts.yml
└── release/
    └── ee-image-ref.txt      # Recorded by the release pipeline
~~~

### 5.1. `execution-environment.yml`

~~~yaml
---
version: 3

images:
  base_image:
    # Learning base image example; this tag can shift over time.
    # Production must pin an approved base using a real @sha256:digest.
    name: quay.io/centos/centos:stream9

dependencies:
  ansible_core:
    package_pip: ansible-core==2.18.8
  ansible_runner:
    package_pip: ansible-runner==2.4.1
  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt

options:
  package_manager_path: /usr/bin/dnf
~~~

`ansible-core==2.18.8` and `ansible-runner==2.4.1` **only illustrate pinning syntax**, not current production recommendations. In real environments, select supported versions compatible with your collections, Builder, Python, Controller, and target OSes.

`quay.io/centos/centos:stream9` itself is a **mutable tag**. For stronger build repeatability, replace the base image with a **verified digest** from a trusted source, constrain package versions, and control build repositories.

### 5.2. `requirements.yml` for Ansible Collections

~~~yaml
---
collections:
  - name: ansible.posix
    version: "==2.0.0"
  - name: community.general
    version: "==10.6.0"
~~~

Both versions are illustrative. For production, choose versions matching your playbooks and `requires_ansible` compatibility. A collection may depend on other collections, Python libraries, or OS packages; **pinning direct entries does not strictly lock the entire dependency tree**.

### 5.3. `requirements.txt` for Python

~~~text
jmespath==1.0.1
netaddr==1.3.0
~~~

Avoid `requests>=2` or `latest` in production images. When strict reproducibility is required, use lockfiles/constraints and controlled package sources, inspecting indirect dependencies too.

### 5.4. `bindep.txt` for system packages

~~~text
git [platform:rpm]
openssh-clients [platform:rpm]
~~~

This uses `bindep` syntax for RPM systems. Do not confuse it with `apt` or `pip` requirements files. Include only genuinely needed packages, because every binary/library expands image size and patching scope.

| Config element | Purpose |
|---|---|
| `images.base_image.name` | Base OS and initial libraries |
| `dependencies.ansible_core` | Ansible engine version |
| `dependencies.ansible_runner` | Runner runtime version |
| `dependencies.galaxy` | Collections and roles per requirements |
| `dependencies.python` | Python libraries |
| `dependencies.system` | RPM packages via bindep |
| `options.package_manager_path` | `dnf` or `microdnf` matching the base image |

**Never put Vault passwords, private keys, API tokens, or registry secrets into these build files.** Copying a secret in one layer and deleting it in a subsequent layer **does not remove it from earlier layers**.

## 6. Creating the build context and building the image

The build host needs `ansible-builder`, Podman or Docker, and access to required registries/repositories. Check tooling:

~~~bash
ansible-builder --version
podman --version
~~~

### Generate Containerfile for review

~~~bash
# From the directory containing execution-environment.yml
ansible-builder create
~~~

`create` generates the context and build instructions **without running a build**. Review Python, collection, OS package installation steps, and copied files here. Never let credentials enter the build context or build logs.

### Build the image

~~~bash
IMAGE_TAG="registry.example.invalid/infra/ansible-ee:2026.12.01-1"

ansible-builder build \
  --container-runtime podman \
  --tag "$IMAGE_TAG"
~~~

`registry.example.invalid` is a reserved example domain and will not work until replaced with a real registry. Builder executes `Base`, `Galaxy`, `Builder`, and `Final` stages to assemble dependencies into the image.

**You cannot assume two builds from the same YAML file will yield the same image digest.** Output also depends on base tag/digest, Builder version, RPM/PyPI/Galaxy repository state at build time, architecture, build arguments, and dependency ordering.

### Inspect built image contents

~~~bash
podman run --rm \
  --entrypoint /bin/sh \
  "$IMAGE_TAG" \
  -c 'ansible --version && ansible-runner --version && ansible-galaxy collection list'

podman run --rm \
  --entrypoint /bin/sh \
  "$IMAGE_TAG" \
  -c 'python3 -m pip show jmespath netaddr'
~~~

Capture `ansible --version` and `collection list` **inside the EE** for your build report; running commands outside the container on a laptop proves nothing about the EE contents.

## 7. Testing before release

A successful build alone does not qualify an image for production. Minimum validation should cover:

- **Package validation:** Ansible, Runner, Python, and Collections match expected versions.
- **Plugin validation:** `ansible-doc -t module` or test imports for required plugins/modules.
- **Syntax validation:** `ansible-playbook --syntax-check` on project playbooks with valid lab inputs.
- **Smoke test:** run a `localhost` playbook inside the EE.
- **Integration test:** connect to lab Linux/Windows/network devices using lab credentials, never production secrets.
- **Idempotence/health:** test in staging, verify postconditions and `--check --diff` where supported.
- **Security checks:** scan CVEs, generate SBOM, verify base/collection origins, registry permissions, and policy.
- **Runtime checks:** UID, project path mounts, file permissions, CAs, and network in the target execution runtime.

Example `playbooks/verify-ee.yml`:

~~~yaml
---
- name: Smoke test Ansible runtime inside EE
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Verify Ansible version facts exist
      ansible.builtin.assert:
        that:
          - ansible_version.full is defined
          - ansible_playbook_python is defined
        success_msg: "Ansible runtime inside EE is ready."

    - name: Print non-sensitive metadata for audit
      ansible.builtin.debug:
        msg:
          - "Ansible: {{ ansible_version.full }}"
          - "Python: {{ ansible_playbook_python }}"
~~~

This smoke test checks only basic runtime readiness, **not** every collection or production connectivity. With `hosts: localhost` inside the EE, "localhost" means **the container** per runtime design, not the physical laptop.

Run with Navigator against the locally built image:

~~~bash
ansible-navigator run playbooks/verify-ee.yml \
  -i 'localhost,' \
  --execution-environment-image "$IMAGE_TAG" \
  --mode stdout \
  --pull-policy never
~~~

`--pull-policy never` ensures no implicit pull occurs; the command fails if the image is absent from the active container engine's local store. This is appropriate when verifying the exact local build artifact.

## 8. Pushing the image and capturing the published manifest digest

Only an authorized release pipeline should have push access to the official EE repository. Supply registry credentials via pipeline secret stores or secure interactive login; never embed passwords in `Containerfile`, `requirements.yml`, or command history.

~~~bash
# Illustrative login. Replace registry.example.invalid with a real registry.
podman login registry.example.invalid
~~~

With Podman, `--digestfile` records the manifest digest **after pushing**:

~~~bash
IMAGE_TAG="registry.example.invalid/infra/ansible-ee:2026.12.01-1"
DIGEST_FILE="./published-digest.txt"

podman push --digestfile "$DIGEST_FILE" "$IMAGE_TAG"

# In this example, IMAGE_TAG is repository:tag without a custom port.
REPOSITORY="${IMAGE_TAG%:*}"
DIGEST="$(cat "$DIGEST_FILE")"
EE_REF="${REPOSITORY}@${DIGEST}"

printf '%s\n' "$EE_REF"
~~~

The shell expansion `${IMAGE_TAG%:*}` illustrates stripping the tag from the repository name. If a registry hostname includes a port (e.g., `host:5000`), use proper OCI reference parsing rather than naive string trimming. For multi-architecture builds, distinguish the image index digest from per-platform manifest digests.

**Why capture the digest after pushing?** Container engines can reformat media types or compression during upload. The local image ID does not necessarily match the registry manifest digest consumers will pull. The true release identifier is **`repository@digest` of the artifact stored by the registry**.

### Release manifest

Example release record structure:

~~~yaml
# Template structure; replace <...> values with real build outputs
release: "2026.12.01-1"
image: "registry.example.invalid/infra/ansible-ee@sha256:<actual-digest>"
ee_definition_commit: "<approved-git-commit>"
ansible_core: "2.18.8"
ansible_runner: "2.4.1"
platform: "linux/amd64"
security_gate: "approved"
~~~

`release/ee-image-ref.txt` or an equivalent release artifact should be written by the pipeline from **verified values**, never hand-typed guesses. When mirroring to another registry or region, if manifest conversion changes the digest, verify the destination artifact and record the new reference per policy.

### Tags, digests, and immutability

| Identifier | Readable? | Can change target under same name? | When to use |
|---|---|---|---|
| `:latest` | Yes | Yes | Ad-hoc tests not requiring reproducibility |
| `:2026.12.01-1` | Yes | Yes, if registry permits overwrites | Release labels and human communication |
| `@sha256:...` | Less | Cannot point to another manifest with same digest | **CI, laptops, Controller, rollback** |

If a registry deletes the artifact, the digest still identifies the exact content yet cannot be pulled. Retention, mirroring, and backups are therefore essential parts of an immutable release strategy.

## 9. Using the exact image on a developer workstation

Developers run Linux/macOS/Windows with a compatible Linux container runtime and `ansible-navigator`. First obtain the digest reference from the approved release manifest.

~~~bash
EE_REF="$(cat release/ee-image-ref.txt)"

# Pull image by digest
podman pull "$EE_REF"

# Inspect engine/runtime inside the EE
ansible-navigator exec \
  --execution-environment-image "$EE_REF" \
  --pull-policy never \
  -- ansible --version

# Check playbook with that exact runtime image
ansible-navigator run playbooks/site.yml \
  -i inventories/lab/hosts.yml \
  --execution-environment-image "$EE_REF" \
  --mode stdout \
  --pull-policy never \
  --syntax-check

# Preview changes in lab environment
ansible-navigator run playbooks/site.yml \
  -i inventories/lab/hosts.yml \
  --execution-environment-image "$EE_REF" \
  --mode stdout \
  --pull-policy never \
  --check --diff
~~~

`--pull-policy missing` can also pull the exact digest automatically if absent locally; `never` enforces explicit pre-pulling. Depending on configuration, Navigator uses Podman or Docker. Because each container engine maintains its own image store, `podman pull` does not make the image visible to Docker; select the matching engine via Navigator settings or `--container-engine`.

**Never treat `--check --diff` as complete proof of safety.** Many modules simulate incompletely, and `--diff` can expose secrets when modifying sensitive files. Use lab inventories and access-controlled logs, backed by real integration tests before production.

### Laptop differences that can still cause failures

- Different workspace bind mounts, file modes, and working directories.
- SSH agents, `~/.ssh`, Vault files, or internal CAs are not automatically inside the image.
- Laptop VPNs, DNS, and proxies differ from Controller execution nodes.
- macOS/Windows run containers in a Linux VM or WSL with distinct kernels, networking, and architectures.
- Setting extra local `ANSIBLE_COLLECTIONS_PATH` or mounting external plugins overrides runtime dependencies even when the digest matches.

## 10. Using the EE in CI without rebuilding

A CI job should **receive the approved image digest** and execute playbooks/tests inside that image, rather than fetching fresh collections or rebuilding the EE on every run.

Example GitHub Actions workflow for syntax validation, assuming `APPROVED_EE_REF` is managed in a protected configuration and Docker is available:

~~~yaml
name: Validate Ansible with approved EE

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  syntax:
    runs-on: ubuntu-latest
    timeout-minutes: 20

    steps:
      - name: Checkout PR for isolated testing
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Select trusted EE
        shell: bash
        env:
          # Example: repository/org variable managed outside PRs.
          EE_REF: ${{ vars.APPROVED_EE_REF }}
        run: |
          set -euo pipefail
          test -n "$EE_REF"
          case "$EE_REF" in
            registry.example.invalid/infra/ansible-ee@sha256:*) ;;
            *) echo "Unapproved image reference" >&2; exit 1 ;;
          esac
          printf 'EE_REF=%s\n' "$EE_REF" >> "$GITHUB_ENV"

      - name: Pull approved EE by digest
        run: docker pull "$EE_REF"

      - name: Syntax-check inside EE
        shell: bash
        run: |
          docker run --rm \
            -v "$PWD:/work:ro" \
            -w /work \
            --entrypoint ansible-playbook \
            "$EE_REF" \
            -i inventories/lab/hosts.yml \
            playbooks/site.yml --syntax-check
~~~

This is an **architectural template**, not a drop-in runnable workflow: `registry.example.invalid`, paths, and `APPROVED_EE_REF` require real configuration. For production third-party actions, pin a **verified full commit SHA** rather than only `@v4`.

**Security boundary:** CI for untrusted PRs can execute PR-supplied code or plugins. Therefore **never grant production secrets, production network reachability, or image push permissions** to PR jobs; run on isolated runners. `APPROVED_EE_REF` must come from protected configuration **outside PR control**, since a PR author can edit repository files. Even a syntactically valid digest does not guarantee trustworthiness if an attacker can pick an arbitrary registry or image.

Building EEs and validating PRs are distinct jobs:

| Job | Responsibility | Granted credentials |
|---|---|---|
| EE candidate build | Build a new image when dependencies change | Read access to approved dependency sources |
| EE verification | Scan, test, generate SBOM/provenance | Lab/test credentials only, never production |
| EE publish | Push gate-passed image, record digest | **Registry push credential**, trusted pipeline only |
| Playbook PR CI | Lint/syntax/integration inside approved EE | Read-only token and lab data |
| Production deployment | Run approved EE digest with merged project revision | Production credentials, protected runners and networks |

## 11. Selecting the same EE in Automation Controller/AWX

**Automation Controller** orchestrates Job Templates, Projects, Inventories, Credentials, and execution nodes. The EE is the runtime image assigned to a Job Template.

General steps (menu labels vary by Controller/AAP/AWX version):

1. Open **Execution Environments** in Controller.
2. Create an EE entry named e.g. `infra-ee-2026.12.01-1`.
3. Set **Image** to `registry/repository@sha256:<actual-digest>` **if your Controller/runtime version supports digest references**.
4. If the UI/version supports only tags, use a **registry-protected immutable tag** and verify the actual image digest on execution nodes.
5. Attach a **Registry Credential** for private registries, kept separate from Machine/SSH/WinRM/Vault credentials.
6. Set an appropriate pull policy and scope Organization/RBAC permissions.
7. Assign this EE to the project's **Job Template** and verify inventory, project revision, secrets, and allowed extra vars.
8. Run a staging/canary job, confirm health and active runtime versions, then expand rollout.

### What do pull policies do?

| Pull policy | Behavior | Risk with mutable tags |
|---|---|---|
| **Always pull** | Attempts to pull before every job | Tag can shift to a new image without editing the Job Template |
| **Only pull if not present** | Reuses local image if cached | Different execution nodes can retain different stale versions |
| **Never pull** | Runs only pre-cached local images | Missing image causes job failure; requires pre-staging |

With `repository@digest`, every valid pull resolves to the exact identified manifest; pull policy only governs caching and offline behavior. With ordinary tags, **pull policy is no substitute for digest pinning**.

### Why Controller can still differ from a laptop despite identical images

| Dimension | Laptop | CI | Controller |
|---|---|---|---|
| EE digest | Release manifest | Trusted CI variable | EE object / Job Template |
| Project source | Working tree may have uncommitted edits | PR SHA / merge commit | Project sync revision |
| Inventory | Dev/lab | Lab/test | Controller Inventory |
| Secrets | Lab/user credential | Test account | Controller Credential |
| Runtime mounts | Personal workspace | CI workspace | Runner mounts |
| Network | Personal VPN/proxy | Runner network | Execution node / mesh |
| Platform | Possibly ARM64 | Usually x86_64 | Depends on execution node |
| Logging | Terminal | CI artifacts/logs | Job events, RBAC, retention |

**An identical image digest is necessary for toolchain consistency, not sufficient by itself.** Always record project commit, inventory, runtime settings, credential scope, and postconditions in audit trails.

## 12. Promotion: dev → staging → production

Do not build three "similar" images for three environments if your goal is running the exact tested runtime. Instead:

~~~text
EE Candidate (digest A)
     |
     +----> Toolchain tests / security scan
     |
     +----> Staging: project commit X, digest A
     |
     +----> Approval + save release manifest
     |
     +----> Production: project commit X, digest A
~~~

**Valid differences** between staging and production are inventories, runtime-supplied credentials, and controlled configuration variables. **Never** allow production jobs to dynamically install extra collections or use an image rebuilt separately after staging passed.

If copying images across registry mirrors or regions, verify the destination artifact; compression or manifest index changes can alter the digest at the target registry. Never claim two manifests are identical without verification.

### What should a release record contain?

~~~yaml
# Illustrative release manifest
ee_image_ref: "registry.example.invalid/infra/ansible-ee@sha256:<actual-digest>"
ee_definition_commit: "<source-git-sha>"
automation_project_commit: "<playbook-git-sha>"
platform: "linux/amd64"
inventory_release: "production-2026.12"
approval: "change-record-1234"
~~~

`<...>` values are placeholders. **Never** write Vault passwords, tokens, or SSH keys into manifests, job logs, or image labels. Attach SBOMs, signatures, scan summaries, and provenance for audits.

## 13. EE rollback and its boundaries

If a newer EE upgrades a collection and breaks automation, revert to the **previous EE digest** paired with the **project commit tested against that EE**. Never mutate old images or overwrite `latest`.

~~~text
Release A: EE digest A + Project commit X -> PASS
Release B: EE digest B + Project commit Y -> FAIL

Controlled rollback:
  EE digest A + Project commit X
  verify canary -> continue rollout if healthy
~~~

**Rolling back an EE does not revert managed node state.** A playbook may already have modified databases, packages, firewalls, routes, or config files. Perform infrastructure/data rollback separately rather than merely reselecting an old image in Controller.

A rollback is viable only when:

- The registry still retains the older digest artifact.
- The older runtime/dependencies remain compatible with the target project revision.
- Inventory and secret configurations are verified.
- Managed nodes remain reachable and post-recovery checks exist.
- Irreversible operations were identified beforehand.

## 14. Common types of drift

| Drift | Symptom | Remediation |
|---|---|---|
| Tag drift | `:latest` points to a new image after a build | Pin manifest digests and enforce immutable tags |
| Base drift | Rebuilding from mutable `stream9` produces new results | Pin the base image digest |
| Galaxy drift | Collections/roles auto-upgrade | Pin direct deps, audit transitive deps |
| Python drift | Plugins raise different import or signature errors | Lock/constrain Python packages, test dependency tree |
| System drift | RPM repository changes upstream | Use package mirrors/snapshots, control base |
| Runner drift | UID, working directory, or mounts differ | Standardize runtime config and test on Controller |
| Project drift | Laptop executes uncommitted code | Record Git revisions and test on official commits |
| Image-store drift | Pulled in Podman, missing in Docker | Use the same container engine or pull into the active engine |
| Architecture drift | Passes on AMD64, fails on ARM64 | Test target platforms, image indexes, and native libraries |
| Credential drift | Controller lacks SSH key or Vault ID | Supply secrets at runtime, never bake into image |
| Network drift | Laptop on VPN works, Controller lacks route | Test from real execution nodes |
| Registry drift | One node holds stale cache | Pin digests, audit pull policy and node caches |

**Never fix missing dependencies by SSHing into an execution node to manually run `pip install` or `ansible-galaxy install`.** New containers discard such changes and other nodes stay out of sync. Fix the EE definition, build a new release, test it, and promote the new digest.

## 15. Supply-chain security for EEs

An EE runs Python plugins/collections capable of connecting to critical infrastructure. It is an executable code artifact, not a harmless configuration file.

### Never embed secrets in layers

~~~yaml
# INSECURE PATTERN - do not use
additional_build_steps:
  append_final:
    - RUN echo 'VAULT_PASSWORD=secret' > /etc/ansible/vault-password
~~~

Deleting a file in a later build step/layer does not remove it from earlier layers or history. Instead, supply private-source build credentials through secure build-pipeline mechanisms, and supply playbook credentials **at execution time**.

### Recommended controls

- Dedicated trusted build pipeline: untrusted PRs cannot push production images.
- Pinned base images and dependencies from controlled sources.
- Registries with trusted TLS, RBAC, immutable tags, and retention.
- CVE/license scanning, SBOM and provenance generation, and image signing/verification where supported.
- Strict access controls on who can edit EE definitions, scripts, requirements, and release pipelines.
- Never mount privileged Docker sockets or production credentials into PR test runners.
- Audit image digests across execution nodes, job logs, and artifacts.
- To patch CVEs, build a **new digest**, pass gates, and promote through change control; "immutable" does not mean an old image stays safe forever.

## 16. Pre-production checklist

| Item to verify | Required evidence |
|---|---|
| EE definition matches Builder v3 schema? | Version and build logs |
| Base image approved? | Registry name and base digest |
| Ansible/Runner/Collections at expected versions? | Output executed **inside the EE** |
| Python/system packages complete and controlled? | Locks/requirements, scans, and smoke test |
| Image thoroughly tested? | Syntax/integration/idempotence results in lab |
| Digest captured from manifest after push? | OCI ref, push report |
| Release manifest from a trusted source? | Signed/approved manifest or protected config |
| Laptop, CI, Controller use identical digest? | Navigator / CI variables / Controller EE object |
| Platform and runtime compatible? | OS/arch/mounts/connectivity validation |
| PRs blocked from production credentials? | **No access**; audit runner and workflow permissions |
| Controller has right registry credentials? | Successful pull from execution nodes |
| Project revision/inventory recorded? | Job record, commit SHA, inventory |
| Rollback plan prepared? | Prior EE digest, compatible project commit, backups |
| Postconditions/health checks defined? | Verified results in canary and staging |

## 17. Hands-on exercises

### Exercise 1 — Classify components

Select which items belong inside an EE: `ansible-core`, `ansible.posix`, `jmespath`, `ansible-runner`, `vault password`, `SSH private key`, `production inventory`, `playbook Git commit`. Explain why the remaining items must come from the project or runtime.

### Exercise 2 — Build and inspect a Builder v3 EE

Create the sample files from Section 5 in a lab repository. Run `ansible-builder create` to inspect the Containerfile, then build the image with a lab tag. Run `ansible --version` and `ansible-galaxy collection list` inside the container. Why are two builds from the same `version: 3` definition not guaranteed to share the same digest?

### Exercise 3 — Release by digest

In a test registry, push an EE image under a release tag and capture its digest using `podman push --digestfile`. Create a release manifest containing `repository@digest` and pass that value to `ansible-navigator`. Contrast this with mutable tag behavior.

### Exercise 4 — Investigating laptop vs. Controller differences

Two jobs run the exact same EE digest, yet one fails reporting a missing `~/.config/app.yml` file while the other passes. Compare `project revision`, user, home directory, bind mounts, `ansible.cfg`, and runtime working directory. Propose anchoring paths with `playbook_dir` or explicit variables.

### Exercise 5 — Controlled collection upgrade

EE A uses an older collection; EE B upgrades the collection and causes failures in staging. Identify which **EE digest**, **project commit**, and **infrastructure state** must be rolled back. Why is moving the `latest` tag back to the old version not a reliable traceable rollback?

### Exercise 6 — Designing a secure CI/CD workflow

Diagram a pipeline covering EE candidate build, scan/test, digest publish, PR playbook validation, and production deployment. Identify which jobs hold registry push rights, which hold production Vault/SSH secrets, and why PR jobs must never hold those privileges even for syntax checks.

### Review questions

1. Why can a tag point to a different image while keeping the same name?
2. Does a digest identify the image manifest or merely a release label?
3. Why capture the registry digest after pushing instead of using the local image ID?
4. How do `ansible-builder create` and `ansible-builder build` differ?
5. Does an EE contain Vault passwords or SSH private keys?
6. Why can the same EE digest still yield different results when inventory or project commit changes?
7. What does `--pull-policy never` enforce?
8. Why test every CPU architecture when using an OCI multi-arch index?
9. Is a Controller Registry Credential the same as a Machine Credential?
10. Why should Python packages never be installed directly onto execution nodes?
11. Does an old digest-pinned EE patch CVEs automatically?
12. Does rolling back an image restore databases or routes already altered by a playbook?

**Hints:** (1) mutable tags; (2) manifest content; (3) pushing can alter manifest/compression; (4) create generates context, build creates the image; (5) no; (6) those are independent inputs; (7) use local images only; (8) each platform has its own manifest; (9) no; (10) causes out-of-band drift; (11) no, build and promote a new image; (12) no.

## 18. Summary

- An **Execution Environment** packages Ansible, Runner, Collections, and Python/OS dependencies into a runtime container.
- For immutable releases, **build once**, test, push, and record the real `repository@sha256:digest` from the registry.
- Workstations, CI, and Controller must consume the **exact same approved digest**, never rebuilding independently or pulling mutable tags.
- Ansible Builder v3 describes the runtime, while full reproducibility also depends on base digests, transitive dependencies, repositories, and build tooling.
- Identical EEs do not guarantee identical outcomes: project revisions, inventories, secrets, networks, platforms, and volume mounts also matter.
- Never bake production credentials into images. Enforce registry RBAC, provenance checks, scanning, release manifests, and pipeline privilege boundaries.
- Rolling back an EE restores the runtime, **not target machine state**.

## Official documentation

- [Ansible Builder — Execution environment definition v3](https://docs.ansible.com/projects/builder/en/latest/definition/): `version: 3` schema and dependency groups.
- [Ansible Builder — CLI usage](https://docs.ansible.com/projects/builder/en/latest/usage/): `ansible-builder create`, `build`, `--tag`, and Podman/Docker.
- [Ansible Builder — Installation](https://docs.ansible.com/projects/builder/en/latest/installation/): RPM base requirements and build tools.
- [Ansible — Running your execution environment](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/run_execution_environment.html): running playbooks in an EE with Navigator.
- [Ansible Navigator — Settings](https://docs.ansible.com/projects/navigator/settings/): image selection, pull policy, stdout, and container runtimes.
- [Ansible Runner — Execution environments](https://docs.ansible.com/projects/runner/en/latest/execution_environments/): Runner, container isolation, and protected registries.
- [Ansible AWX — Execution Environments](https://docs.ansible.com/projects/awx/en/24.6.1/userguide/execution_environments.html): attaching images, registry credentials, and pull policies to Job Templates.
- [Red Hat Automation Controller — Execution environments](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.5/html/using_automation_execution/assembly-controller-execution-environments): configuring EEs in Controller.
- [Podman — Push](https://docs.podman.io/en/stable/markdown/podman-push.1.html): `--digestfile` for recording the digest after pushing.
