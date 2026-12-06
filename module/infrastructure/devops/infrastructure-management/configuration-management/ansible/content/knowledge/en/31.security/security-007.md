# Verifying the Source of Roles, Collections, and Images Before Using Them in Ansible

## 1. Why Is This a Mandatory Security Step?

Ansible automates configuration across many machines based on **inventories**, **playbooks**, **modules**, **roles**, **collections**, and **execution environments (EE)**. This brings consistency, yet also increases the *blast radius* of an untrusted dependency: a malicious module or a swapped container image can execute on the controller, inside the execution environment, or across many managed hosts when playbooks run with elevated privileges.

For example: an engineer installs a role whose name closely resembles a popular role; that role contains a task invoking a shell to download an external script. If an AWX/Automation Controller Job Template holds SSH credentials with `become: true`, running that role accidentally can execute the script across dozens of production machines.

Within the **Security** chapter of the Ansible learning path, this lesson focuses on verifying **provenance**, **integrity**, **publisher authenticity**, and **risk** before admitting an artifact into playbooks/roles, collections, or images.

**After learning, you will be able to:**

- Distinguish the trust layers of roles, collections, container images, and VM images.
- Verify namespace/owner, repository, version, commit/tag, dependencies, and source code behavior before adopting a role.
- Know **when** Ansible Galaxy can verify a collection's GPG signature and when alternative controls are required.
- Pin versions/digests, use approved distribution sources, build review checklists, and implement a pipeline with security gates.
- Verify Ansible Execution Environment images, distinguishing digests, signatures, SBOMs, and vulnerability scans.
- Reject suspicious artifacts without breaking working configurations or disabling TLS/signature checks just to "get through."

> **Principle:** "It downloads," "it runs," "it has many downloads," and "it reports zero CVEs" do not mean "its trusted origin is proven." A trusted artifact needs an **approved source identity**, a **pinned specific version**, **corresponding integrity/authenticity evidence**, and **behavioral testing**.

## 2. Attack Surface in the Ansible Supply Chain

The automation supply chain can be pictured as follows:

```mermaid
flowchart TD
    A["Internal playbook repository"] --> B["requirements.yml: roles + collections"]
    B --> C["Galaxy / Automation Hub / SCM"]
    C --> D["Module / plugin / role code"]
    E["Container registry"] --> F["Execution Environment image"]
    D --> G["Ansible controller or EE"]
    F --> G
    G --> H["Credentials: SSH, WinRM, cloud, Vault"]
    H --> I["Managed hosts / Cloud APIs / Kubernetes"]
    J["AMI / VM template"] --> I
    K["Verify source, version, signature, digest, policy"] -. "Gate" .-> C
    K -. "Gate" .-> F
    K -. "Gate" .-> J
```

Common mistakes:

| Risk | Example | Consequence |
| --- | --- | --- |
| **Typosquatting** | Picking a namespace/role name very similar to an approved one. | Installs code published by another party. |
| **Dependency confusion** | Internal package/collection name resolves to a public registry. | Pulls an externally controlled dependency by mistake. |
| **Mutable tag replacement** | Pinning a Git tag or Docker tag that is later moved to new content. | Two builds using the same tag run different code. |
| **Maintainer account compromise** | Publisher account token for a role/collection is leaked. | New releases can be malicious despite a familiar namespace. |
| **Artifact tampering in transit** | Tarball or image altered inside an untrusted registry/mirror. | Code no longer matches the approved build. |
| **Outdated base image** | EE contains OS/packages with unpatched CVEs. | Vulnerabilities affect job runners and job data. |
| **Transitive dependencies** | A collection pulls other Python packages or collections via metadata. | Unreviewed code gets installed into the EE. |
| **Misjudging signatures** | Valid signature verified with an arbitrary public key fetched beside the artifact. | Signature checks out technically, yet fails to prove a trusted publisher. |
| **Overly broad execution rights** | Running an unreviewed role with `become` and production cloud tokens. | One dependency can impact many resources. |

This is an **input origin** threat, not merely a job-runtime threat. Ansible Vault protects secret variables at rest; it **does not verify** roles, collections, or images and does not stop permitted code from using decrypted data.

## 3. Four Verification Questions Before Accepting Any Artifact

A verification workflow should answer four independent questions:

1. **Who is the source?** Are the namespace, maintainer, publishing organization, repository/registry URL, cloud owner account, and distribution channel approved?
2. **Which exact artifact?** Which role/collection version or Git commit; which image tag/digest; which VM image ID in which region/account?
3. **Do the contents match what was approved?** Does a GPG/Sigstore signature verify against a **pre-established trusted** public key or identity; did checksums come from an independent channel; were manifests/file lists tampered with?
4. **Is the artifact authorized to run in the target environment?** Are dependencies compatible, free of anomalous behavior, within vulnerability thresholds, tested in a restricted environment, and aligned with authorization policies?

| Evidence | What Does It Prove? | What Does It **Not** Prove? |
| --- | --- | --- |
| Exact version | Selects a specific release according to current metadata. | Does not guarantee the release is safe; some tags can be moved. |
| Git commit SHA | Selects a Git object with content fixed by hash. | Does not prove who reviewed it or that the commit is safe. |
| SHA-256 checksum | Data matches the expected digest. | Does not prove the publisher if the digest came from the same compromised source. |
| Valid digital signature | Artifact/manifest was signed by a verified key/identity. | The signer might still publish buggy code or CVEs. |
| SBOM | Lists components/dependencies detected by the tool. | Does not prove every component is safe or complete. |
| Vulnerability scan | Detects known vulnerabilities per current database and policy. | Does not rule out malicious logic, backdoors, or zero-days. |
| Ansible/Molecule tests | Demonstrates measurable behavior in a test environment. | Does not prove provenance or safety in production. |

Do not substitute a single "verified" label for multiple pieces of evidence. Combine origin, integrity, and behavioral checks.

## 4. Distinguishing Roles, Collections, Images, and Execution Locations

**Roles** contain tasks, handlers, templates, files, defaults, and metadata to perform a set of configurations. A role pulled from Galaxy or Git can invoke `shell`/`command`, modify `sudoers`, download binaries, or call cloud APIs.

**Collections** are namespaced packages that can bundle roles **and** plugins such as modules, lookups, filters, connection plugins, inventory plugins, and action plugins. Plugins can execute logic on the controller/EE whenever a playbook uses them, not necessarily only on managed hosts.

**Container images** in Ansible are usually **Execution Environment images**, containing `ansible-core`, `ansible-runner` or equivalent runtime components, collections, Python libraries, and system packages. This image executes automation in AWX/Automation Controller or `ansible-navigator`; an untrusted image gives code access to job data and credentials supplied to the job.

**VM images** such as AWS AMIs or internal VM templates provision managed hosts. They can contain users, services, agents, keys, and OS configurations. Verifying VM images differs from verifying EE images, because provenance belongs to a cloud account/publisher or your organization's image pipeline.

A small change at any layer can alter deployment outcomes, so pipelines must record **the exact artifacts executed** rather than only playbook names.

## 5. Verifying Role Provenance Before Installation

### 5.1. Vetting maintainers, repositories, and releases

Before accepting a role from Galaxy or a Git repository:

- Match **namespace and name** against an approved list; watch for lookalike characters, typos, and unapproved forks.
- Inspect the upstream repository URL, owner, commit history, and releaser. Download counts, stars, or badges are only supporting signals, not trust guarantees.
- Check the latest release date, maintenance policy, supported Ansible/OS versions, changelog, license, and open security issues.
- Read `meta/main.yml` to check role dependencies, Galaxy metadata, and OS support; do not look only at `tasks/main.yml`.
- Audit `handlers/`, `tasks/`, `templates/`, `files/`, `defaults/`, `vars/`, and any bundled scripts or binaries.
- Look for commands downloaded from the network, SSH/sudo edits, unverified artifact downloads, credential writes, or outbound calls to external endpoints.
- Determine how to test the role with `--check --diff`, Molecule, or a VM before allowing production credentials.

Filenames inside a role may appear harmless while **the execution logic** carries high impact; source code inspection is part of origin approval.

### 5.2. Pinning versions in `requirements.yml`

Lab directory example (illustrating syntax for referencing a role on Galaxy):

```yaml
---
roles:
  - name: geerlingguy.apache
    version: "3.2.0"
```

Use a version verified per your policy; the version in this example illustrates syntax only, not a recommendation to deploy it directly to production. Install roles into a dedicated lab path:

```bash
ansible-galaxy role install \
  -r requirements.yml \
  --roles-path ./vendor_roles

ansible-galaxy role list --roles-path ./vendor_roles
```

You can reference a Git repository at a specific commit, shown with **fictitious URL/commit**:

```yaml
---
roles:
  - name: organization.approved_role
    src: git+https://git.example.test/ansible/approved-role.git
    scm: git
    version: "0123456789abcdef0123456789abcdef01234567"
```

Commit `012345...` is only a placeholder: if that commit does not exist in the repo, installation will fail; replace it with a commit SHA approved by your admin team. A Git commit pins an object better than a mutable branch like `main`, yet **does not prove the commit was published by a trusted publisher**.

Running `git ls-remote` to grab a hash is not identity verification. If the publisher uses **signed tags** or **signed commits**, verify with Git after fetching the repository in a review environment:

```bash
# Run inside a lab checkout of an approved repository.
git verify-tag v1.2.3
git verify-commit 0123456789abcdef0123456789abcdef01234567
```

These commands succeed only when the object actually carries a valid signature and Git/GPG are properly configured; not every repository signs objects. Always **verify the signer's fingerprint/identity via a trusted channel**, rather than blindly trusting a public key downloaded alongside the release. Do not run the placeholder SHA expecting it to resolve as a real commit.

### 5.3. Do not equate roles with signed collections

Do not instruct teams to "use `ansible-galaxy collection verify` to verify roles installed from Git." `role` and `collection` are different artifact types. Ansible's GPG signature verification options apply specifically to **collections published via distribution servers supporting signing**; they do not automatically provide equivalent verification for roles from Galaxy or Git.

For roles lacking trusted signatures, a safe policy may require direct repository/commit review, independent artifact hashing, a vetted internal mirror, and testing in a restricted environment; if source provenance cannot be established, **never escalate privileges to test on production**.

## 6. Verifying Collections Before Use

Collections can bundle plugins running on the controller as well as code running on hosts or cloud APIs. Evaluate both package metadata and plugin code.

### 6.1. Checking name, version, and dependencies

Example `requirements.yml` isolating collections:

```yaml
---
collections:
  - name: ansible.posix
    version: "==1.6.2"
    source: https://galaxy.ansible.com
```

`1.6.2` is an illustrative version; before installing, confirm the release exists and is compatible with your project's `ansible-core` version. The `==` specifier enforces an exact version instead of picking the latest within a range. When managing both roles and collections, a requirements file can hold both `roles` and `collections` keys; per Ansible documentation, `ansible-galaxy install -r requirements.yml` handles both, though installing into custom paths has caveats, so CI often **separates role and collection install steps** for clarity.

Read-only inspection commands once installed:

```bash
ansible --version
ansible-galaxy collection list
ansible-doc ansible.posix.synchronize
```

`ansible-doc` confirms a plugin/module is present and displays docs; it is **not** cryptographic provenance proof. After downloading, inspect `galaxy.yml` or the manifest metadata, collection dependencies, actual plugin FQCNs, and Python/system package requirements.

### 6.2. Ansible Galaxy GPG signature verification

Per **Ansible Community Documentation – Installing collections**, distribution servers **supporting collection signing** can provide detached ASCII-armored signatures for `MANIFEST.json`. Ansible verifies the manifest signature and then uses the manifest to verify the files inside the collection.

Required workflow:

1. Select an **approved distribution server** supporting collection signing.
2. Obtain the **publisher/server public key** via a trusted channel and compare its fingerprint against organizational policy.
3. Import the key into a GnuPG keyring **dedicated to collection verification**.
4. Install the collection with `--keyring` and a policy requiring valid signatures.
5. Re-run `ansible-galaxy collection verify` against installed artifacts as needed.

Example **to run only when a verified key exists and the collection is served by a signing-capable server**:

```bash
# Public key must be obtained and fingerprint-verified through a trusted channel.
gpg --no-default-keyring \
  --keyring ~/.ansible/pubring.kbx \
  --import /secure/trust/collection-publisher.asc

gpg --no-default-keyring \
  --keyring ~/.ansible/pubring.kbx \
  --fingerprint

# Target an approved internal/trusted server supporting signed collections.
ansible-galaxy collection install example_ns.example_coll \
  --server https://hub.example.test/api/galaxy/content/published/ \
  --keyring ~/.ansible/pubring.kbx \
  --required-valid-signature-count '+1'
```

`example_ns.example_coll` and `hub.example.test` are placeholders illustrating the protocol; do not assume this server exists or supports signing. Run only against real approved collections and distribution servers. `+1` is critical: **if no valid signature exists, installation must fail** rather than silently treating an unsigned artifact as verified.

After installation, you can re-verify:

```bash
ansible-galaxy collection verify example_ns.example_coll \
  --server https://hub.example.test/api/galaxy/content/published/ \
  --keyring ~/.ansible/pubring.kbx \
  --required-valid-signature-count '+1'
```

Verification may need network access to the distribution server to compare manifests; depending on version and offline mode, verification scope varies. **Never** treat "verify exited without error" as proof of trusted provenance unless trusted keys and enforcement policies are properly configured.

### 6.3. Critical limitations of collection signatures

The GPG mechanism above **does not apply to every collection install source**. Per Ansible documentation, user-supplied signatures **are not used** to verify collections installed directly from Git repositories, source directories, URLs, or local tarballs. Server-side signing support is also absent from many distribution servers.

Therefore:

- Collections from a **signed Galaxy/Automation Hub server**: use a keyring and require valid signatures per policy.
- Collections from **Git**: verify repository owner, commit or signed tag, review source code, and build artifacts via an approved pipeline; do not assume Galaxy's `--signature` verifies Git sources.
- Collections as **tar.gz**: verify checksums from an independent channel, signed releases, or an internal artifact repository; `ansible-galaxy collection verify` has specific limitations for tarballs and is not equivalent to direct tarball signature verification.
- Never bypass errors using `--disable-gpg-verify`, `--ignore-certs`, or ignoring GPG status codes like `BADSIG`. Investigate key, artifact, or distribution server issues first.

Your process must record accurately **what was actually verified**. An unsigned install may still be accepted via a stricter compensating workflow, yet must never be logged as "GPG verified" without that evidence.

## 7. Reading Collection Metadata and Source Code

Inspect a collection's actual contents rather than relying solely on name and version:

| Area | What to Inspect? | Example Risks |
| --- | --- | --- |
| `galaxy.yml` / `MANIFEST.json` | Namespace, version, authors, dependencies, metadata. | Spoofed releases, altered dependencies. |
| `plugins/modules/` | Modules running on managed hosts, network/cloud actions. | Out-of-scope writes/deletes, calls to unexpected endpoints. |
| `plugins/action/` | Code running on the controller when tasks fire. | Access to local files/credentials. |
| `plugins/lookup/` and `plugins/filter/` | Logic executed during variable/template rendering. | Network calls, reading environment variables, handling sensitive data. |
| `plugins/inventory/` | Connects to dynamic host sources, parses data. | Targeting production unexpectedly, making unwanted API calls. |
| `plugins/connection/` | How sessions open to targets. | Disabling TLS/host-key checks, logging secrets. |
| `roles/` | Included tasks, handlers, templates, scripts. | Modifying SSH/sudo files or fetching unverified URLs. |
| Python/system requirements | Packages installed into the EE. | Vulnerable versions, native extensions from unknown origins. |

Red flags requiring careful review: `curl | bash`, `wget` pulling files into executable paths, `shell`/`command` with unconstrained inputs, broad `become: true`, `no_log` hiding actions without clear justification, disabling host key checking, editing `/etc/sudoers`, or sending tokens to unapproved domains.

Not every use of `shell` or `no_log` is malicious. Evaluate intent, input handling, required privileges, and tests. Crucially, review logic at **the exact version/commit being installed**, not merely the current `main` branch.

## 8. Execution Environment Container Images: What Must Be Verified?

An Ansible Execution Environment (EE) is a container image used to run jobs, typically bundling:

- `ansible-core` and `ansible-runner` or equivalent execution components.
- Collections and roles packaged for or used by the job.
- Python packages, OS libraries, binaries, certificate bundles, and extra plugins.
- A base image with its own OS and package manager.

If an image is swapped, unreviewed code can run in an environment able to use the job's credentials. Therefore, treat an EE image as **a privileged execution artifact within the job's trust context**, not merely a convenient packaging format.

### 8.1. Tags, digests, and signatures are three distinct mechanisms

| Component | Example | Meaning |
| --- | --- | --- |
| Image tag | `registry.example.test/automation/ee:1.4.0` | Human-readable name that a registry/publisher can reassign to a different digest. |
| Image digest | `registry.example.test/automation/ee@sha256:<digest>` | Identifies an exact OCI manifest content by cryptographic hash. |
| Image signature | Cosign/Sigstore or Podman simple signing per policy. | Authenticates that the corresponding artifact was signed by a trusted identity/key when policy is enforced. |
| SBOM | SPDX or CycloneDX describing packages. | Aids dependency, license, CVE, and component auditing. |
| Provenance attestation | Metadata on build source, workflow, and builder. | Traces how the image was built; trustworthy only when identity/provenance is verified. |

**Pinning a digest does not replace source verification.** A digest stops a moved tag from pulling a different manifest, yet if you start with the digest of a malicious image, pinning the digest simply reproduces that malicious image reliably. Tie every digest to an approved publisher or build pipeline.

For multi-architecture images, a single tag can point to an **OCI index** referencing multiple architecture manifests (amd64/arm64). During audits, record both the pull digest reference and the runtime architecture; never assume two architectures receive identical layer bytes merely because they share a tag.

### 8.2. Inspecting image metadata before adopting an EE

On a verification machine with Podman and access to an approved registry:

```bash
# Reference example: substitute an approved registry and artifact.
podman pull registry.example.test/automation/ee-base:1.4.0

# Inspect metadata of the pulled image.
podman image inspect registry.example.test/automation/ee-base:1.4.0

# Observe recorded images and digests after pulling.
podman images --digests
```

These commands **do not** prove the image was signed by a trusted publisher. If using Podman signature policies, configure trusted keys and `policy.json` so pulls **enforce signature verification**. Never treat a successful `podman pull` as origin verification when the machine's policy allows unsigned images.

Items to vet:

1. Is the registry hostname allowlisted, with TLS and certificates verified?
2. Do the repo and namespace match the publishing team without typosquatting?
3. Was the version/digest approved alongside release notes or a build pipeline?
4. Is the base image maintained by the organization and actively patched?
5. Which user does the image run as; are there unusual entrypoints/scripts, embedded secrets, or Docker socket mounts?
6. Which Ansible/collection/Python/system package versions are inside; are there CVEs or unapproved packages?
7. Do scanning, signing, attestation, and release evidence bind directly to the exact digest?
8. Will the controller/runner **actually enforce** image verification policies at pull time?

## 9. Image Signatures: Do Not Confuse Cosign with Ansible Galaxy GPG

Multiple image-signing ecosystems exist. Two common approaches are:

- **Cosign/Sigstore** with OCI signatures and optional attestations. Clients use public keys or validate certificate identities/OIDC issuers per policy to verify the publisher.
- **Podman/container image signature policies** (such as GPG simple signing supported by registries/Automation Hub), enforced via `policy.json` and trusted keys.

This is **not** the GPG mechanism used for an *Ansible collection*'s `MANIFEST.json`. Each signature type requires its own tooling, policy, and trust root.

### 9.1. Example Cosign verification with a verified public key

If your organization signs images with Cosign and distributes the public key via a trusted channel, **digest-based** verification looks like:

```bash
# Replace <APPROVED_DIGEST> with the actual approved 64-hex-character digest.
cosign verify \
  --key /secure/trust/ee-publisher.pub \
  registry.example.test/automation/ee@sha256:<APPROVED_DIGEST>
```

This command is illustrative only and cannot run as-is with placeholders. Verify the **public key and fingerprint** from an authoritative policy or release owner—never pull an unverified key from the same untrusted location as the image. If the publisher uses **keyless signing**, pass the appropriate certificate identity and OIDC issuer verification flags instead of `--key` per current Sigstore policy.

Signature verification proves only the link between the artifact and a trusted key/identity; you still need vulnerability scanning, dependency checks, and behavioral testing.

### 9.2. Podman policies and Ansible Builder

Ansible Builder supports image verification when using **Podman**. Per Ansible Builder documentation, `--container-policy` accepts:

| Value | Meaning | When to Use |
| --- | --- | --- |
| `ignore_all` | Generates a policy without signature verification. | Only in evaluated, non-sensitive test scenarios; never as production policy. |
| `system` | Uses the system's standard `policy.json` as preconfigured. | Build machines already managed with trusted policies. |
| `signature_required` | Builder generates a policy from image settings requiring signatures during build. | When enforcing signatures for images/publishers supported by Builder. |

In AAP 2.6, Private Automation Hub can sign Execution Environment images; Podman clients can configure policies and public keys to pull only authorized signed images. Seeing "Signed" in the Hub UI indicates signing status on the Hub, **not that every execution node actually enforces verification on pull**. Check the client/runner/policy directly.

Example EE build command using the build host's configured policy:

```bash
ansible-builder build \
  --container-runtime podman \
  --container-policy system \
  --tag registry.example.test/automation/ee-web:1.4.0
```

**Prerequisites:** the system `policy.json` must be configured to verify base images against approved keys/trust policies, registry access must be authorized, and `execution-environment.yml` must be valid. Passing `--container-policy system` when the host lacks a configured system policy creates no security enforcement.

When mirroring a signed image to another registry, the identity embedded in the signature may still reflect **the original registry name**; Builder documents the `signature_original_name` field for that case. Never disable signature verification to bypass mismatches—configure the proper identity and approved mirror instead.

## 10. Pinning Base Images and Dependencies When Building Execution Environments

An EE is more than its base image; builds can install **collections**, **Python dependencies**, and **system packages**. Pinning a collection version while leaving Python packages unpinned still allows two builds to pull different contents.

Illustrative project layout:

```text
ee-build/
├── execution-environment.yml
├── requirements.yml
├── requirements.txt
└── bindep.txt
```

`execution-environment.yml` using **Ansible Builder definition version 3**:

```yaml
---
version: 3
images:
  base_image:
    # Value below is an illustrative placeholder, not a real digest.
    name: "registry.example.test/approved/ee-base:1.4.0@sha256:<APPROVED_DIGEST>"

dependencies:
  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt
```

Example `requirements.yml` used in the build:

```yaml
---
collections:
  - name: ansible.posix
    version: "==1.6.2"
  - name: community.general
    version: "==9.5.0"
```

These versions illustrate pinning syntax; before building, confirm the releases exist, match your `ansible-core` version, and have verified provenance. Never assume every collection on public Galaxy carries a server-provided GPG signature.

`requirements.txt` and `bindep.txt` are also supply-chain inputs:

```text
# requirements.txt (illustrative - review and select real versions)
requests==2.32.3
```

```text
# bindep.txt (illustrative for RPM-based EE; packages must exist on base image)
git
```

For Python, hash-verified lockfiles (`pip --require-hashes`) can be integrated in suitable workflows. However, Ansible Builder and collection dependency resolution must be configured to support strict control; never assume pinning one package pins its entire dependency tree. Every build adding dependencies requires reviewing **transitive dependencies**.

Once a compliant image passes tests, push it to an approved registry, record the **post-push digest**, store scan reports, and sign the artifact per policy. In Controller/AWX, assign the approved EE image to the Job Template or Organization; wherever possible, reference it by digest or immutable version and enforce pull policies. Never use the `latest` tag as proof of what ran.

## 11. VM Images: Verifying AMI or Server Image Provenance

"Images" can also mean **VM images/AMIs**, not only EE containers. When Ansible provisions cloud machines, a malicious or stale AMI can hold backdoor accounts, hardcoded SSH keys, unknown agents, or extra packages.

Questions to verify:

1. **Owner/publisher:** Which AWS account ID owns the AMI? Is it an official vendor account or your internal image pipeline?
2. **Region and ID:** Has the AMI ID been verified in that specific region? Never copy an ID from a blog post assuming it is trusted across accounts or regions.
3. **Creation date and state:** Is the image available, still maintained, deprecated, or superseded by a security update?
4. **Build origin:** Is there a Packer/EC2 Image Builder pipeline or auditable build process with logs, signed provenance, and an SBOM?
5. **Contents:** OS version, package patch level, accounts/`authorized_keys`, `cloud-init`, monitoring agents, trust store certificates, SSH config, and audit policies.
6. **Access permissions:** Was the image made public unintentionally, or do backing snapshots contain leftover data/secrets?
7. **Testing:** Has a lab VM been launched from that exact image to verify boot, SSH, packages, vulnerabilities, and cleanup?

Example **read-only** AWS CLI query (substitute a real AMI ID and use an authorized AWS profile):

```bash
aws ec2 describe-images \
  --region ap-southeast-1 \
  --image-ids ami-0123456789abcdef0 \
  --query 'Images[].{Id:ImageId,Owner:OwnerId,Name:Name,State:State,Created:CreationDate,Arch:Architecture,Deprecated:DeprecationTime}' \
  --output table
```

This checks owner ID, name, state, and timestamps, yet **does not prove the AMI contents are safe**. Compare the owner account ID against an approved publisher list, accept images per your pipeline process, and then validate boot, Ansible connectivity, and OS posture on a lab VM.

Even for private enterprise images, "created by an internal account" is not sufficient alone: build accounts or pipelines can be compromised, or images altered out-of-band. Maintain provenance and approve specific digests/snapshots/versions.

## 12. SBOMs, CVE Scanning, and Behavioral Testing

After verifying provenance and hashes/signatures, verify components and runtime behavior:

| Step | Example Tools | Evidence to Retain | Limitations |
| --- | --- | --- | --- |
| SBOM | Syft, builder metadata, dependency managers. | Package/library list + versions in SPDX/CycloneDX format. | Not every component is detected completely. |
| Vulnerability scan | Trivy, Grype, or organizational scanner. | Findings, severity, fixed versions, approved exceptions. | CVE databases lag/update over time; false positives/negatives exist. |
| Static analysis | `ansible-lint`, code review, YAML/shell inspection. | Anti-patterns, high-risk behavior, policy violations. | Does not automatically detect all malicious logic. |
| Unit/role tests | Molecule, `ansible-playbook --syntax-check`. | Unit/role results, idempotence, resource scope. | Container tests do not replace real VMs/systemd/networking. |
| Runtime integration | Staging/VM/canary, application tests. | Connectivity, configs, handlers, health checks, rollback. | Does not replace origin and signature validation. |

Example scan of an EE image selected by exact digest:

```bash
# Illustrative command: substitute an approved image name and digest.
trivy image \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  registry.example.test/automation/ee@sha256:<APPROVED_DIGEST>
```

`trivy` must be installed in the test environment; configure severity thresholds and remediation workflows per corporate policy. Scanners catching known CVEs cannot prove a collection is safe against a backdoor that has no CVE.

Exceptions (such as CVE false positives or unaffected components) require a ticket ID, rationale, approver, expiration date, and verification plan—never add `--exit-code 0` pipeline-wide just to force a pass.

## 13. Hashes and Signatures: Practicing Integrity Verification

When transferring artifacts through internal mirrors or offline storage, you can check SHA-256:

```bash
# On Linux, after retrieving the file from an authorized source:
sha256sum approved-collection.tar.gz

# expected.sha256 must come through an independently authenticated channel.
sha256sum -c expected.sha256
```

Example `expected.sha256` format:

```text
<64_HEX_CHARS_FROM_APPROVED_CHANNEL>  approved-collection.tar.gz
```

This describes format only; the placeholder line **is not a valid checksum**. Both a checksum and an artifact fetched from a compromised mirror can be altered together; compare against an approved checksum from another channel or a valid signature tied to a trust anchor.

**Quick comparison:**

- `SHA-256`: hash verifying **integrity** against an expected value; carries no publisher identity.
- `GPG signature`: can verify integrity and signing key, yet proves publisher identity only if fingerprints/trust chains are confirmed.
- `Cosign/OCI signature`: binds a signature to an image digest and identity via specific mechanisms; does not replace policies or vulnerability scans.
- `Git commit hash`: identifies a Git object, yet Git origin, repo authentication, and review state still need verification.

Example scenario: you reviewed Git commit A and received an artifact from CI building commit A. Seeing version "1.4.0" in the filename is insufficient; bind the artifact digest to commit A via **trusted signed provenance/CI records**, otherwise a different file could share the same filename.

## 14. Dependency Approval Workflow Before Project Adoption

A practical process needs **explicit intake and approval states** rather than letting engineers install new versions ad-hoc on laptops.

### 14.1. Evidence checklist by artifact type

| Evidence | Role | Collection | EE/Container Image | VM Image |
| --- | --- | --- | --- | --- |
| Source/ownership scope | Galaxy namespace or Git org/repo. | Galaxy/Automation Hub namespace and publisher. | Registry, repository, and release team. | Cloud account ID, pipeline, and region. |
| Pinned version | Role release/tag or commit. | Collection exact version/manifest. | Approved image digest. | AMI ID/image version, snapshot, and region. |
| Content authenticity | Signed tag/commit or trusted-channel checksum when available. | GPG signature/manifest when server supports it; alternate process for Git/tarballs. | OCI/GPG/Sigstore signature per image policy; digest. | Image pipeline provenance, publisher origin, integrity metadata. |
| Dependency review | Role dependencies, scripts, and tasks. | Galaxy dependencies, Python/system packages, plugin code. | Base image, layers, collections, Python/system packages. | OS packages, agents, startup scripts, accounts/SSH. |
| Isolated testing | Molecule/VM and suitable `--check`. | Plugin tests and playbook smoke tests. | Canary job run with EE in restricted environment. | Launch lab VM and test OS/network/Ansible. |
| Audit record | Name/commit/owner/reviewer. | FQCN/version/signing policy. | Registry@digest, signer, SBOM, CVEs. | Account, AMI ID, version, pipeline, tests. |

**Only after collecting appropriate evidence** should an artifact enter an allowlist or internal mirror. Unsigned artifacts are not necessarily banned in every organization, yet require an **approved exception or compensating verification process** documented at its true assurance level—never claim "signature verified" without signatures.

### 14.2. Decision flow

```mermaid
flowchart TD
    A["Request to add role / collection / image"] --> B{"Publisher/source allowlisted?"}
    B -->|No| C["Stop and request source vetting"]
    B -->|Yes| D{"Version/digest/commit pinned?"}
    D -->|No| E["Pin approved version before build"]
    D -->|Yes| F{"Mandatory verification per policy?"}
    F -->|Yes| G{"Valid signature / trust identity?"}
    G -->|No| H["BLOCK: reject artifact"]
    G -->|Yes| I["Review dependencies + CVEs + behavior"]
    F -->|No| J["Run approved alternate verification"]
    J --> I
    I --> K{"Passes security gates and tests?"}
    K -->|No| L["Quarantine / fix / approved exception"]
    K -->|Yes| M["Mirror/approve + store evidence"]
    M --> N["Configure canary EE / playbook"]
```

Never start by **running a suspicious role** just to see what happens. Inspect metadata, repositories, and artifacts in a low-privilege review environment first; when execution testing is required, use an isolated lab/CI runner with **no** production credentials or access to sensitive internal networks.

## 15. Example Ansible Provenance-Control Pipeline

Suppose a team uses roles from approved Git repos, collections from a signed Automation Hub, and EE images from a private registry. Gates can be ordered as follows:

| Gate | Checks | On Failure |
| --- | --- | --- |
| **1. Source policy** | Match namespaces, Git hosts, registries, and cloud owners against allowlists. | Reject non-compliant sources. |
| **2. Version policy** | Block unapproved `latest`/`main`; require exact version/commit/digest. | Require explicit pinning. |
| **3. Authenticity** | Verify signatures with trusted keys/identities per artifact type, or approved alternates. | Halt; never disable TLS or GPG. |
| **4. Dependencies** | Inspect dependency trees and packages auto-installed by builders. | Block unapproved or unreviewed dependencies. |
| **5. Vulnerability/SBOM** | Generate SBOM, scan images/packages, evaluate risk and exceptions. | Reject or require approved risk sign-off. |
| **6. Behavior tests** | Syntax, lint, Molecule, unit/integration tests in restricted env. | Halt release or require playbook/role fixes. |
| **7. Release & execution** | Build, sign, record digest/provenance, and run canary; watch job events. | Roll back / halt rollout per procedure. |

Illustrative command sequence containing intentional placeholders; real verification must use managed registries, keys, and artifacts:

```bash
set -euo pipefail

# 1. Inspect tools running in the build environment.
ansible --version
ansible-galaxy collection list

# 2. Install approved roles from requirements into a dedicated path.
ansible-galaxy role install \
  -r requirements.yml \
  --roles-path ./vendor_roles

# 3. Install collection from a distribution server supporting signatures.
ansible-galaxy collection install approved_ns.approved_coll \
  --server https://hub.example.test/api/galaxy/content/published/ \
  --keyring /secure/trust/galaxy-pubring.kbx \
  --required-valid-signature-count '+1'

# 4. Re-verify the installed collection.
ansible-galaxy collection verify approved_ns.approved_coll \
  --server https://hub.example.test/api/galaxy/content/published/ \
  --keyring /secure/trust/galaxy-pubring.kbx \
  --required-valid-signature-count '+1'

# 5. Validate playbook syntax/lint and test roles in an appropriate lab.
ansible-playbook -i inventories/lab.ini playbooks/site.yml --syntax-check
ansible-lint
```

These commands **do not form a runnable out-of-the-box CI pipeline**: `approved_ns.approved_coll`, the Automation Hub host, keyring, and project paths are placeholders; `requirements.yml` must list approved roles. The signed collection step will **fail by design** if the server does not support signing or the key does not match. Instead of adding `--disable-gpg-verify` to bypass the gate, investigate the artifact source or seek approval for an alternative process.

When using signed images, add **digest-based image verification** and Podman/runner pull-policy enforcement before builds or jobs. When using Git dependencies, verify commits or signed tags against trusted publishers; never expect Galaxy signature verification to cover Git paths.

### 15.1. Why fail closed?

For sources requiring signatures, treat all of the following as **failures**:

- Missing signature from the distribution source.
- Public key absent from the approved trust store.
- Invalid or expired signature, or revoked key per policy.
- Pulled version/digest differs from the reviewed one.
- Scanner cannot reach its database or scan step was skipped yet pipeline still reported pass.
- Code review finds out-of-scope tasks or dependencies reaching unapproved domains.

A pipeline reporting "pass" when a checker crashes mid-run is not a reliable security gate. Distinguish **scan passed** from **scan skipped/unavailable** and define clear policy for temporary data-feed outages.

## 16. Using Approved Artifacts in AWX / Automation Controller

Moving from CLI to AWX/Automation Controller adds another step: **ensuring jobs execute the exact vetted artifacts**.

### 16.1. Projects and playbook sources

- Projects should point to Git repositories enforcing branch protection, code review, and release controls.
- Before running jobs, verify the exact synced **SCM revision**; mutable branches like `main` can change after review.
- Configure project updates and Job Templates so unapproved commits cannot slip in silently before production runs.
- For roles/collections outside the repo, check whether they are baked into the EE or fetched during project update; sources and versions must match approved builds.

Never treat "Job Template named Deploy Prod" as proof that playbook logic or dependencies have not changed. Inspect job event/source revisions, actual EE images, inventories, credentials, and Execute rights per run.

### 16.2. Execution Environments and registries

- Use approved registries/namespaces and restrict registry credentials under least privilege.
- Select images by digest or immutable release and record the image digest in release logs.
- Ensure images are signed and **runners/controllers/container runtimes** enforce pull policies. Showing "Signed" in the Hub UI does not substitute for client verification.
- Never let users with broad Execute rights pick arbitrary untrusted EE images, swap inventories, or attach unauthorized credentials.
- Run a canary job with each new EE to verify actual Python, collection, and plugin behavior.

**Protecting secrets:** AWX/Controller injects SSH/cloud credentials into jobs; roles, collection plugins, or EE images can access those secrets once permitted to run in the job session. Vault or masked fields do not sandbox code already trusted to execute. Thus **dependency approval is a prerequisite**, not merely an add-on to RBAC.

### 16.3. Recording evidence after each job

A minimal audit record includes: job ID, project SCM revision, inventory ID/host group, job template version, Execution Environment image digest, Ansible/collection versions, verified signer or release origin, approver/approval mechanism, and test results. Never store passwords/secrets in logs or artifacts; set `no_log: true` on tasks handling sensitive data and restrict job output viewers.

## 17. Periodic Updates and Compromised-Source Response

**Pinning versions** stabilizes deployments, yet does not justify keeping dependencies with known CVEs indefinitely. Maintain an update cadence and an incident branch if a publisher appears compromised.

Controlled update workflow:

1. Monitor advisories from Ansible, role/collection publishers, base images, and vulnerability scanners.
2. Identify running versions and affected jobs/EEs.
3. Choose a publisher-approved replacement, fetching metadata/signatures/digests over trusted channels.
4. Review diffs in source code, dependencies, Python/system packages, and privilege requirements.
5. Build the EE/test roles in isolation, run a canary, and verify health checks.
6. Record the new release decision, update pins, and document recovery steps.
7. Retire/remove old artifacts from active paths once replacement finishes; retain required evidence per retention policy.

If **source compromise is suspected**:

- **Halt ingestion** of new releases from the suspect publisher/registry and quarantine unvetted artifacts.
- Pause affected Job Templates/pipelines if malicious code might execute with strong credentials.
- Identify the exact image digests, collection versions, and role commits that actually ran in past jobs—not just tag names.
- Audit egress logs, host modifications, job events, and indicators of credential exposure per incident response procedures.
- **Rotate credentials** potentially reachable by suspicious code; simply rolling back a package or image is not enough.
- Verify clean origins via independent publisher channels before restoring; rebuild EEs from fresh base images and reviewed dependencies if needed.

Rolling back from a newer image tag to an older tag still requires verifying the older build's digest and signature: never assume an older build is safe just because "it worked before."

## 18. Common Mistakes and Misconceptions

| Symptom | Misconception or Cause | Correct Practice |
| --- | --- | --- |
| Role has high downloads so it runs in prod | Popularity proves neither publisher identity nor code review. | Check namespace, repo owner, commit/tag, tasks, dependencies, and tests. |
| Pinning role `main` or image `latest` as reproducible | Branches/tags change over time. | Pin commit SHAs, verified releases, and post-push image digests. |
| `sha256sum -c` passes yet artifact is suspect | Digest was fetched from the same compromised source. | Compare expected checksum from an independent channel, signed metadata, or approved pipeline. |
| GPG "Good signature" without knowing signer | Public key fingerprint/identity was never verified. | Verify trust anchor; evaluate key rotation/revocation. |
| Galaxy collection lacks signature | Distribution server lacks signing or collection is unsigned. | Never record "signed"; switch source or follow approved alternate vetting. |
| Collection from Git not verified by Galaxy GPG | `ansible-galaxy` does not apply user signatures for Git/tarballs like signed servers. | Verify Git signatures/repo/commit and provenance separately. |
| Disabling GPG/TLS to get builds green | Bypassing origin checks. | Fix CA, keyring, server, and policy; grant formal exceptions only with justification. |
| Image pinned by digest yet holds critical CVEs | Digest identifies contents, not security posture. | Apply SBOM/scanning and CVE remediation policies. |
| CVE scan passes yet malicious script exists | CVE scanners do not catch custom malicious logic. | Review code, run behavior tests, and limit privileges. |
| EE image Signed in Hub yet runner pulls unsigned | Client fails to enforce policy or uses another registry. | Check Podman `policy.json`/registry identity in the execution environment. |
| CI shows right collection version yet job runs another | Stale EE, different collection path, or auto project sync. | Record and inspect EE digest/SCM revision/`ansible-galaxy collection list` inside the job environment. |
| AMI named "official" yet owner ID mismatches | Anyone can name an image similarly. | Verify owner account ID and release pipeline. |
| Builder mirrors signed image yet signature name mismatches | Signatures bind original image identity. | Configure trust policy and `signature_original_name` per docs rather than disabling verification. |
| Runner tests fail due to newer package version | Broad dependency ranges or changed transitive deps. | Pin approved dependencies, review diffs, and rebuild under control. |
| Revoked key continues to be accepted | Trust store/cache/policy not updated. | Refresh trusted keys and re-verify signature status per incident plan. |

## 19. Hands-On Exercises Without Production Privileges

### Exercise A — Vetting a role before installation

Select **one publicly reviewable role** approved by an instructor or platform team. Do not install it straight onto production hosts. Fill out a review sheet covering:

1. Namespace, role name, repository URL, publisher, license, and release under review.
2. **Exact** version or Git commit SHA.
3. Purpose of files under `tasks/`, `handlers/`, `templates/`, `files/`, and `meta/`.
4. Any `shell` commands, internet downloads, `become` usage, or system file edits requiring justification.
5. Role dependencies and external packages required.
6. `--syntax-check`, lint, and Molecule/VM test outputs if available.
7. Decision: **Approve / Reject / Needs review** with rationale.

**Question:** If a role has a maintainer-signed tag yet runs a script fetching code from a URL without a checksum, is it safe enough to run with production credentials? Explain why a tag signature does not verify code fetched dynamically at runtime.

### Exercise B — Collection verification and signature limits

Read the documentation for a collection distributed via Galaxy/Automation Hub. Record its FQCN, approved version, dependencies, and distribution server. In a lab with a **signed distribution server and verified public key**, practice:

```bash
ansible-galaxy collection install namespace.collection \
  --keyring /secure/trust/pubring.kbx \
  --required-valid-signature-count '+1'

ansible-galaxy collection verify namespace.collection \
  --keyring /secure/trust/pubring.kbx \
  --required-valid-signature-count '+1'
```

Both commands use a placeholder `namespace.collection`; replace it with a real FQCN and point to a server supporting signed collections (via `--server` or lab Galaxy configuration). If your lab lacks a signed source, **do not fabricate a "verified" result**; explain why signature verification could not run and propose an alternative source/commit/repository check.

**Question:** Can the exact same signature verification command verify a collection installed from a Git commit? Why or why not?

### Exercise C — Inspecting and assessing an image's identity

Pick an EE image from an infrastructure-approved lab registry:

1. Record the proposed registry, namespace, image name, and tag.
2. Retrieve the real image digest using registry/runtime tools.
3. Verify the signature using an **approved trust root** if signed. Note whether Cosign/Sigstore or GPG/Podman is used.
4. Generate or inspect an SBOM and run a CVE scan per policy.
5. Check image labels/entrypoint/user, packages, and Ansible version inside a test environment.
6. Run a test job/`ansible-navigator` against a non-sensitive inventory; confirm the exact image digest used.
7. Record the decision and anything that **could not** be verified.

**Question:** Why does pinning an image digest without knowing who built the image fail provenance requirements?

### Exercise D — Official AMI or just an official-sounding name?

Given two fictional AMI profiles both named `ubuntu-base-secured` with different `OwnerId` values, cross-check the owner account ID against an approved list, region, `CreationDate`, package baseline, and build pipeline. Select an image only when evidence is complete. Do not launch real VMs without budget/authorization.

**Question:** If an image was built in an internal account yet lacks build logs, SBOM, and tests—and contains hardcoded secrets—should it be accepted merely because the owner account matches?

### Exercise E — Designing a security gate for Pull Requests

Draft a workflow plan (without needing live CI execution) including gates for: origin check, exact version/digest, signature policy, dependency audit, SBOM/CVE scan, syntax/lint, Molecule/VM tests, and pre-canary review. Specify expected behavior when:

- The publisher's public key is missing from the trusted keyring.
- A collection is unsigned despite policy requiring signatures.
- The scanner cannot download its vulnerability database.
- An image tag changes digest after review.
- Tests pass, yet the role downloads a third-party `latest.sh` script at runtime.
- An emergency patch is released for a pinned dependency.

**Expected outcome:** There is no path that "skips failures and still auto-deploys to production" when mandatory evidence is missing; exceptions require an approver, rationale, expiration, and compensating controls.

## 20. Acceptance Checklist Before Multi-Host Rollout

Use this checklist in Pull Requests, change tickets, or dependency approval forms:

| Item | PASS Criterion | If Not PASS |
| --- | --- | --- |
| **Source identity** | Publisher/namespace/owner/registry is on the allowlist. | Hold artifact pending origin vetting. |
| **Exact artifact** | Version, commit SHA/digest, or AMI ID+owner pinned appropriately. | Never run unpinned code or images. |
| **Trust root** | Public key/certificate identity confirmed via trusted channel. | Do not treat signatures as publisher proof. |
| **Proper signature mechanism** | GPG for signed collections; OCI/Podman/Cosign for images when required by policy. | Investigate; never bypass with disable flags. |
| **Dependency tree** | Role/collection dependencies, Python/system packages, and base image reviewed. | Block builds pulling out-of-scope dependencies. |
| **Source code behavior** | No unexplained/unapproved high-risk operations. | Review/remove or isolate. |
| **Vulnerabilities/SBOM** | Meets threshold; exceptions have ticket, owner, and expiry. | Never mark "scan pass" if scanner did not run. |
| **Testing** | Syntax, lint, role tests, image/VM integration, and canary match risk level. | Hold from production. |
| **Execution permissions** | IAM/RBAC/credentials/inventories scoped strictly to needs. | Reduce rights; fix templates/policies. |
| **Evidence and traceability** | Records exist for signer, version/digest/commit, job source revision, and approver. | Cannot prove executed artifact matches reviewed one. |
| **Recovery** | Rollback/replace/revoke credential plan and compromised-source runbook exist. | Not operationally ready. |

Publish clear decision rules: **Pass** when evidence is complete; **Reject** when evidence fails or poses unacceptable risk; **Quarantine/Needs review** when evidence is incomplete. Where automation can modify many hosts, "unknown origin" must never default to "implicitly trusted."

## 21. Self-Assessment Questions

1. Why can a role downloaded from Galaxy still introduce security risks?
2. What is the difference between *authenticity*, *integrity*, and *vulnerability status*?
3. How do a Git commit SHA and a Git signed tag provide different kinds of evidence?
4. Does `ansible-galaxy collection verify` verify GPG signatures for collections installed directly from Git or tarballs?
5. Under a policy requiring signed collections, why is `--required-valid-signature-count '+1'` important?
6. Why must `BADSIG` or `NO_PUBKEY` statuses never be ignored just to keep a pipeline moving?
7. How does a Docker/OCI tag `1.4.0` differ from an image digest?
8. Can an image signed with a key outside the approved trust store be considered safe?
9. Why can an EE image that passes a CVE scan still contain dangerous code or unsuitable dependencies?
10. How do SBOMs and provenance attestations complement digital signatures?
11. To verify an AMI, what details beyond the AMI ID must be checked?
12. Why does Ansible Vault not replace reviewing roles, collections, and images?
13. What risk does a Job Template with only Execute rights yet production credentials pose if its image is unverified?
14. If a pinned dependency version gets a critical CVE, how should you handle it while preserving trusted-origin controls?
15. Which conditions must cause a security gate to reject a change even when builds and tests succeed?

## 22. References

The links below focus on official documentation and verification guides per mechanism. Whenever Ansible, collections, registries, or AAP are upgraded, consult **the exact version in operation**.

- [Ansible Community Documentation — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): collection sources, version constraints, requirements, GPG signature verification, and distribution server caveats.
- [Ansible Community Documentation — Verifying collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_verifying.html): `ansible-galaxy collection verify` and checking installed collection contents.
- [Ansible Community Documentation — Galaxy User Guide](https://docs.ansible.com/projects/ansible/latest/galaxy/user_guide.html): roles from Galaxy/Git, pinning versions and commits.
- [Ansible Community Documentation — ansible-galaxy CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-galaxy.html): role/collection commands and verification options.
- [Ansible Builder Documentation — Execution environment definition](https://docs.ansible.com/projects/builder/en/stable/definition/): `images` structure, dependencies, and image signing policies with Podman.
- [Ansible Community Documentation — Building an Execution Environment](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/build_execution_environment.html): building EEs and inspecting output images.
- [Red Hat AAP 2.6 — Secure automation with container signing](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/administer-assembly_working_with_signed_containers): signing EE images in Automation Hub, key setup, and client verification policies.
- [Red Hat AAP 2.6 — Define and build execution environments](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/administer-define__create__and_build_execution_environments): base images, dependencies, and build tooling.
- [Sigstore Documentation](https://docs.sigstore.dev/): Cosign, certificate identities, and OCI signature verification.
- [Open Container Initiative — Image Specification](https://github.com/opencontainers/image-spec): image manifests, digests, and multi-platform image indexes.
- [OWASP Software Supply Chain Security Guidance](https://owasp.org/www-project-software-supply-chain-security/): supply chain risk categories and governance controls.
- [NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final): securing release origins, builds, and artifacts across the software lifecycle.

**Key takeaway:** Before using a role, collection, or image in Ansible, establish **who published it**, **which exact artifact it is**, **what authenticity/integrity evidence can be verified**, and **whether its contents are safe for the execution scope**. Roles require checking namespaces, commits, and code; signed collections must be verified against supporting servers and keyrings; EE images need digests, trusted signing origins, dependency pinning, and pull policies; VM images need verified owners and provenance. Never let TLS/signature errors or missing evidence become a pretext for skipping controls when automation can impact many hosts.
