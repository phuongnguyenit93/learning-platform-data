# Choosing Base Image Sources and Trust Criteria

A container image is not created out of thin air: most applications start with a **base image** containing a minimal operating system, a language runtime, system libraries, a certificate bundle, and default configurations. Who publishes the base image, which registry it comes from, what source code it was built from, whether it still receives patches, and whether its origin can be verified affect the **entire software supply chain** and the workload's attack surface.

In the **Image Design** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, learners build container security thinking across the build, distribution, and workload execution lifecycle: image design, vulnerability scanning, SBOM, registry protection, Linux privilege restriction, secrets management, Pod/Kubernetes policies, runtime monitoring, and incident response. This lesson focuses on the first question in that workflow: **Which base image source should you choose, by what trust criteria, and with what evidence do you verify the decision?**

> Core principle: **trust does not come from an image's name, download count, small size, or a single clean scan result**. You must systematically evaluate the **publishing source, artifact verifiability, support lifecycle, components, attack surface, compatibility, and ability to update safely**.

Examples use fictitious repository/registry names. They are illustrative and **are not recommendations that any specific tag or digest has been verified**. Only pull images, connect to registries, and deploy in practice environments authorized by your organization.

## Learning Objectives

After this lesson, learners can:

1. Explain base images, parent images, image layers, OCI image manifests/indexes, tags, digests, and the relationship between build images and runtime images.
2. Create a threat model for base image sources: registry, publisher, CI builder, dependencies, signatures, credentials, and the release process.
3. Compare source types: official/verified publisher images, vendor-managed images, internal images, and unknown-origin images; clearly identify the limits of each trust label.
4. Establish a set of **evidence-backed acceptance criteria**: publisher identity, provenance/attestation, digital signatures, SBOM, CVEs, security support, compatibility, default configuration, licensing, and traceability/rollback capability.
5. Distinguish tag pinning from digest pinning; verify signatures bound to a trusted identity; recognize multi-platform image issues and the impact of mirrors/proxies.
6. Execute an image selection checklist, design a pre-build/pre-deploy verification CI/CD flow, manage patches, and respond when a base image loses trust.

## 1. What Is a Base Image and Where Does It Sit in the Supply Chain?

A **base image** is an image used in a `FROM` instruction to create a subsequent stage in a Dockerfile or Containerfile. An image can start from a distro user-space, a language runtime image, a minimal set of binaries, or `scratch` (a special empty base). During the build, filesystem layers, configuration, and metadata from the base image form part of the resulting image.

Example Dockerfile to understand the relationship—**not digest-pinned and should not be used as-is in production releases**:

~~~dockerfile
# Conceptual example: base runtime referenced by tag.
FROM python:3.12-slim
WORKDIR /app
COPY app.py /app/app.py
USER 10001:10001
CMD ["python", "/app/app.py"]
~~~

This snippet illustrates: libraries/runtime from `python:3.12-slim` and the application file are present in the final image. Running `USER 10001` helps reduce some runtime privileges, but **does not verify the base source**, does not guarantee the image has no CVEs, and does not replace Pod/host controls.

### 1.1. Distinguishing Easily Confused Concepts

| Concept | Meaning | What Must Be Verified |
| --- | --- | --- |
| **Base image** | Image used as the foundation in a build stage | Who published it, digest, layers/components, support |
| **Parent image** | Source image of a step leading to another image | The relationship to the application image may no longer be obvious from final metadata alone |
| **Layer** | A filesystem delta in an image chain | Old files and data can still remain in a layer even if deleted in a later layer |
| **OCI manifest** | Describes the config and layer digests of a single platform artifact | Specific digest, media types, sizes, platform |
| **OCI image index / manifest list** | Points to multiple image manifests by architecture/platform | Platform entries can differ in layers, packages, and scan results |
| **Tag** | A reference name in `repo:tag` form | Can be repointed to a new digest; a tag is not an immutable lock |
| **Digest** | Content-based identifier using a hash, e.g., `sha256:...` | Must know whether the digest applies to an index or a manifest |
| **SBOM** | Inventory of software components/dependencies and metadata | Scope, completeness, generation source, and link to the artifact |
| **Provenance / attestation** | Evidence describing the source and build process declared by an entity | Builder identity, source, parameters, and binding to the digest |
| **Image signature** | Cryptographic evidence binding a subject/artifact to a signer under a signing mechanism | Whether the signer is actually trusted, certificate/key, and verification policy |

**An image digest confirms the referenced content**, not that the content itself is safe. **A signature confirms binding to a signer/identity under the verification mechanism**, not that the signer has a sound build process. **An SBOM shows components within its observation scope**, not a guarantee that all bugs or malware are listed.

### 1.2. Trust Layers from Source to Runtime

~~~mermaid
flowchart TD
    SRC["Source / upstream projects"]
    BUILD["Publisher's builder and pipeline"]
    IMG["OCI base image + digest"]
    REG["Registry / mirror / proxy cache"]
    APP["CI application image build"]
    VERIFY["Policy: provenance, signature, SBOM, scan"]
    DEPLOY["Admission / deployment"]
    POD["Pod/container on node"]
    SRC --> BUILD
    BUILD --> IMG
    IMG --> REG
    REG --> APP
    APP --> VERIFY
    VERIFY --> DEPLOY
    DEPLOY --> POD
    UP["Patch milestones and new releases"] -.-> BUILD
~~~

Every arrow is a **point where integrity and source identity must be maintained**. If you trust the registry but do not verify the publisher, a spoofed namespace/repository can still slip into the build. If you only verify the publisher but pull the image by a mutable tag, reproducing the build later may pull different content.

## 2. Why Is Choosing a Base Image Source a Security Decision?

A base image can carry:

- **System libraries**, package manager metadata, libc, OpenSSL or cryptographic libraries, CA certificates, and timezone data.
- **Language runtimes** (JVM, Python, Node.js, .NET, Go runtime if used) and related dependencies.
- **Tooling binaries** such as shells, package managers, debug utilities, and download clients—useful for operations, yet also able to expand the post-compromise surface if the application is hijacked.
- **Default users/groups and permissions**, entrypoint, environment variables, and working directory.
- **Old layers**, deleted/hidden packages, or unwanted artifacts from earlier build steps.
- **Assumptions about kernel/API/CPU architecture** and drivers, affecting runnability on nodes.

An un-updated base image can carry publicly disclosed vulnerabilities. An image published by an untrusted party may intentionally embed programs, certificates, or unexpected behavior. An overly minimal image can make incident investigation difficult or lack CA/timezone data when the application needs them. The risk **is not merely "how many CVEs there are"**.

### 2.1. Assets, Threat Actors, and Boundaries

| Asset to Protect | Threat Actor or Risk Event | Impact Path |
| --- | --- | --- |
| Source/release pipeline | Compromised publisher account, tampered build job | Base image released does not match expected source code |
| Registry/repository | Spoofed namespace, leaked credentials, overwritten tag | CI pulls the wrong artifact |
| Base image layers | Dependency or package containing bugs/malware | Dangerous code or library is inherited |
| Signatures/certificates | Compromised key, overly broad signer trust policy | Unauthorized artifact can pass verification |
| SBOM/scan report | Incomplete SBOM packages, stale CVE data, or digest mismatch | Decisions made using evidence that does not match the image |
| CI application image | Build pulls `latest`, unmanaged cache, secret leaked in build | Resulting image is non-reproducible or contains secrets |
| Runtime/host | Base runs as root, vulnerable libraries, unnecessary packages | Increases blast radius if the application is compromised |

### 2.2. A Conditional Attack Path

Suppose an uncontrolled image name is placed into a Dockerfile. If an attacker controls the image publishing source or the tag trusted by CI, and CI pulls that image and deploys it into a system with secrets, code inside the image or dependent runtime components can execute with the workload's privileges. Success and impact depend on the **build/deploy path, Pod privilege level, network, secrets, and admission policies**.

Defensive measures must work together: **source allowlisting, publisher identity, digest pinning, signature/provenance policy, scanning/SBOM, CI isolation, Dockerfile review, and runtime hardening**. A single control reduces only part of the risk.

## 3. Types of Base Image Sources and What to Evaluate

### 3.1. "Official Image" Does Not Mean "Bug-Free"

On some registries or image platforms, labels such as **official**, **verified publisher**, or **supported** appear. They may indicate a certain level of identity or operational review by the platform. However, **the scope of each label depends on the registry provider and verification program**, which can change over time. Do not use a label as a substitute for verifying the **exact publisher, exact repository, exact digest, maintenance lifecycle, and build evidence**.

For example, an image from a well-known organization may still contain unpatched CVEs, have unsupported tags, or have defaults unsuitable for the application. Conversely, an internal image with sound signing, rebuild, and monitoring processes can meet organizational policy even without an "official" badge on a public registry.

### 3.2. Classifying Sources by Control Level

| Source | Potential Advantage | Risks / What Must Be Verified |
| --- | --- | --- |
| Official image maintained by the runtime/distro ecosystem | Clear documentation, community, and update source | Who the actual maintainer is, release cadence, tag support, vulnerabilities |
| Vendor-verified and supported image | SLA or release process, patches, and enterprise docs may be clear | Support terms, package sources, signing/provenance, platforms |
| Minimal/distroless image from a trusted publisher | Fewer tools/runtime dependencies, can reduce surface | Debuggability, CA/timezone, libc, user privileges, SBOM, and patch cadence |
| Internally built image from approved upstream | Proactive hardening, version control, mirrors, and rebuild schedule | Organization must manage signing, updates, CVE triage, and OS support itself |
| Third-party community image | Can satisfy specialized needs | Unclear publisher, mutable tags, abandoned maintainer, missing provenance |
| Image copied/mirrored via an intermediate registry | Reduces public registry dependency, controls availability | Must check source identity, digest, replication policy, updates, and mirror permissions |

**Do not automatically classify as "public bad, private good."** A private registry only restricts who can push/pull by policy; if an internal image is built from an untrusted upstream or lacks scanning, the risk remains.

### 3.3. Verifying the Exact Repository and Publisher

Similar names can cause **typosquatting** or namespace confusion. For an image, identity is determined by:

1. Exact registry host.
2. Repository namespace and name (e.g., publisher/team and image name).
3. Principals authorized to push/tag.
4. Official documentation pointing to the repository.
5. Actual artifact digest and provenance/signature evidence.

Looking only at the trailing repository name such as `nginx`, `node`, or `python` is insufficient to determine the source. When vendor docs point to a registry/repository, record the **full path**; store canonical sources in an allowlist/CI policy and avoid manual entry on every build.

### 3.4. Signs of an Untrustworthy Source

Not every sign proves an image is malicious, but investigation is required when:

- It is unclear who owns the repository or who is responsible for CVE response.
- The image uses `latest` or ambiguous tags in production releases without storing digests.
- There is no documentation on versions, OS base, upstream, and update policy.
- The publisher changes abruptly, repository ownership transfers, or the build pipeline is unclear.
- Required SBOM/provenance/signatures per organizational policy are missing, or evidence does not match the artifact.
- The image unexpectedly contains shells/toolchains/secrets or runs as root without explanation.
- Many packages are outdated with no patch/mitigation plan; tags are already EOL.
- A mirror registry has unclear replication, artifact retention, and admin account protection.

This list provides **signals for verification**, not a final verdict. An image with few packages might lack a package manager or complete OS metadata, causing scanners to miss components; low finding counts can reflect **lack of visibility**.

## 4. Trust Criteria: From Identity to Operational Readiness

An organization should define **mandatory gates** and **risk-based evaluation criteria** before selecting an image. Mandatory conditions may include allowed sources, digests, signer/provenance evidence, no unresolved vulnerabilities exceeding policy thresholds, and an active support lifecycle.

| Criteria Group | Verification Question | Acceptable Evidence |
| --- | --- | --- |
| **Source identity** | Who published it? Do the registry/repository match the approved identity? | Upstream docs, publisher identity, registry namespace ownership |
| **Integrity** | Can the specific artifact be pinned by digest and re-verified? | Index/manifest digest, registry pull, and referenced content |
| **Signature** | Which signer is trusted, and are key/identity policies appropriate? | Verification result against trust policy, digest binding |
| **Provenance** | Which builder, from which source/commit, and can it be linked to the artifact? | Attestation with subject digest, builder identity, and source/materials |
| **SBOM** | What components are in the image, does the SBOM match the artifact, and is completeness sufficient? | SPDX/CycloneDX artifact, timestamp/tool scope |
| **Vulnerability response** | Are severe CVEs patched/triaged according to policy? | Digest-based scan, VEX/triage, CVE advisories, remediation deadlines |
| **Support and EOL** | Does the distro/runtime still receive security updates? | OS/runtime/tag support schedule and release notes |
| **Minimality** | Are there unnecessary runtimes/tools/packages? | Package list, shell/tooling inventory, image configuration |
| **Runtime security** | What are the default user, entrypoint, permissions, and sensitive files? | Image config, Dockerfile, non-root/read-only tests |
| **Compatibility** | Are CPU architecture, libc, CA, timezone, FIPS/crypto, or kernel APIs compatible? | Platform/node testing and dependency matrix |
| **Licensing/compliance** | Are there copyright, origin, export, or data restrictions? | License metadata/SBOM and organizational review |
| **Distributability** | Does the registry have SLAs, rate limits, retention, rollback, and mirrors? | Registry policy, replication schedule, artifact retention |
| **Remediation speed** | When a CVE is disclosed, who rebuilds and how are downstream images updated? | Cadence, rebuild schedule, owner, SLO/SLA, and notification process |

### 4.1. Mandatory Gates Differ from Preference Criteria

A very small base image may score well on attack surface yet be **unacceptable** if the source is unverified or the runtime is EOL. Conversely, a slightly larger image may be preferred when the vendor provides regular patches, SBOMs, and better build evidence.

**Example mandatory gates** (the organization sets its own thresholds):

- Registry + repository are on the allowlist.
- Publisher and publishing source are verified, with an incident response owner.
- Every production image is pinned by digest and verified against signer/provenance policies where applicable.
- OS/runtime is still supported with a patch delivery mechanism.
- Vulnerability findings are triaged per policy before release; exceptions have an approver, expiration, and compensating controls.
- Software runs under an unprivileged UID and within the expected Pod security policy, barring verified exceptions.

Specific thresholds must match workload sensitivity and pipeline capability; do not treat a single CVE cutoff as universal dogma for every image.

### 4.2. How to Record Auditable Evidence

Each decision should record: **evaluation date, responsible owner, full repository, tag used for discovery, selected digest, platform, signer/identity policy, SBOM/provenance source, scan results, and exceptions**. When an image is re-released with a new digest, the old decision does not automatically apply to the new artifact.

## 5. Tags, Digests, Reproducibility, and the "Latest Image" Story

### 5.1. A Tag Is a Name Pointing to an Artifact, Not the Artifact Itself

A commonly used reference looks like:

~~~text
registry.example.test/platform/python-runtime:3.12
~~~

`3.12` is a tag. A registry can allow repository owners to update a tag to a different digest; tags such as `3.12`, `stable`, or `latest` are not inherently immutable. Two builds at two different times can pull **different content**, even if the Dockerfile has not changed.

This cuts two ways:

- **Good for patching:** a relatively API-stable tag moves to a new patched image.
- **Risky for reproducibility and approval:** the pipeline does not know which actual artifact was scanned/signed if it only records the tag.

Therefore, release environments should use **tags to discover updates** but **digests to identify approved artifacts**.

### 5.2. Digests Fix the Referenced Content

A digest reference looks like:

~~~text
registry.example.test/platform/python-runtime@sha256:<64-verified-hex-characters>
~~~

The string in angle brackets is an explanatory placeholder, **not a valid digest**. During implementation, replace it with the actual digest received from the registry and verified. A digest is a content hash of the manifest/index according to the corresponding algorithm; if content changes, the valid digest of that artifact changes.

**Key point:** digest pinning identifies "which artifact," but **does not by itself answer "who built that artifact and is it trustworthy."** It must be combined with signatures, provenance, SBOMs, and publisher policy.

### 5.3. Tag + Digest in a Dockerfile

A Dockerfile can write a reference with both tag and digest:

~~~dockerfile
# SAMPLE: replace <DIGEST_DA_XAC_MINH> with the actual SHA-256.
# Do not run this example directly as the digest is still a placeholder.
FROM registry.example.test/approved/python-runtime:3.12@sha256:<DIGEST_DA_XAC_MINH>
WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py
USER 10001:10001
CMD ["python", "/app/app.py"]
~~~

When a digest is provided, the digest determines the pulled image content per tool semantics; the tag helps human readers see the version stream, not authorize selecting an arbitrary different artifact. You must verify the digest **matches the exact approved artifact and platform**. In policies, do not rely on a tag to prove an artifact is signed.

### 5.4. Risk of Pinning Without Updating

A digest pinned unchanged for two years makes builds reproducible, but can retain vulnerabilities disclosed and patched in newer releases. Therefore:

1. Track upstream advisories and updates on supported tags/branches.
2. Automatically propose a new digest when the publisher releases a qualifying update.
3. Re-scan and re-verify the new artifact, and run application tests.
4. Review OS/runtime/library changes, signatures, and provenance before promoting.
5. Retain old digests for controlled rollback under the retention policy.

**The goal is pinning + controlled updates**, not freezing an old image forever or pulling `latest` without evidence.

### 5.5. Multi-Platform: Index Digest Differs from Manifest Digest

A tag can point to an **OCI image index/manifest list** containing manifests for `linux/amd64`, `linux/arm64`, or other platforms. When pulling, the runtime selects the child manifest matching the node platform. Distinguish:

| Object | Identifier | Impact |
| --- | --- | --- |
| **Index digest** | Hash of the object listing multiple platforms | Fixes the set of platforms/pointers, not a single platform's filesystem |
| **Platform manifest digest** | Hash of the platform-specific manifest | Determines the config and layers used on that platform |
| **Layer digest** | Hash of the referenced filesystem layer | Preserves individual layer content |

When building and deploying across multiple architectures, never assume CVE scan results, libraries, default users, and performance are identical merely because of the **same tag or same index digest**. Pipelines should verify which platforms are supported, select the right artifacts, and scan/verify across the platforms being deployed.

### 5.6. What Can Caches and Mirrors Change?

A registry mirror can store objects by digest and serve layers to avoid pulling directly from upstream. If the mirror preserves the OCI artifact unchanged, digests can be cross-checked; if a system rebuilds/converts/modifies the image, the digest may change and a new provenance chain is required.

Operational risks include:

- Mirror caching a stale tag while upstream has already patched.
- Incomplete synchronization of platform manifests, signatures, or attestations.
- Overly broad push permissions to mirror repositories.
- CI trusting the mirror domain alone without checking the upstream source/publisher.
- Overly short artifact retention causing digest-based rollbacks to fail to pull.

Therefore, a mirror **does not make an image trustworthy** simply by moving it to an internal domain. A **verify → approve → replicate → retain → monitor** workflow is needed.

## 6. Digital Signatures and Provenance: Verifying "Who Published It, From Where"

### 6.1. What Can a Signature Guarantee?

Artifact signatures use cryptography to prove that a signer/identity signed a subject under a specific mechanism. With OCI image signing, the subject is typically bound to a digest. A verification result is meaningful only when **the verifier trusts that key or identity under the configured policy**.

Concepts to separate:

| Concept | Question |
| --- | --- |
| Signature cryptographic validity | Does the signature match the subject/data and key/certificate? |
| Trusted identity | Does the signer belong to the exact publisher/team/builder the organization trusts? |
| Artifact binding | Does the signature point to the exact digest being pulled/deployed? |
| Provenance builder/source | Is there evidence the artifact was created from the expected source/commit and builder? |
| Security policy | Does the image meet CVE, EOL, runtime privilege, and release requirements? |

**An attacker's valid signature does not establish trust.** If a policy trusts "any signer from a major OIDC issuer" without binding specific repository/workflow identities, an attacker can have a valid signature for their own image yet still not be an approved publisher.

### 6.2. Key-Based vs. Keyless Signers

- **Key-based signing:** the publisher holds a private key and issues signatures; verifiers trust a public key or certificate chain per policy. Requires key protection, rotation/revocation, and preventing accidental signing of wrong artifacts.
- **Keyless signing:** some ecosystems use workload/OIDC identities and short-lived certificates to bind a signer to an identity, optionally paired with a transparency log. Verifiers must constrain **certificate identity, OIDC issuer, and provenance conditions**.
- **Transparency log:** supports detectability/auditability of recorded signing events under the ecosystem's model; does not by itself replace policy, provenance, or key/CI security.

Example tools include cosign/Sigstore and other OCI signing mechanisms. **Do not assume all publishers sign with the same system**, or that every registry supports attaching/copying referrers/attestations the same way.

### 6.3. Identity-Based Signature Verification Example — Illustrative Syntax

Suppose an organization has a policy trusting only images signed by a designated publisher's release workflow. The command below is a **template**; replace the image digest, certificate identity, and issuer with evidence-backed values. It cannot be run as-is:

~~~sh
cosign verify \
  --certificate-identity="https://example.test/approved-repo/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer="https://token.actions.githubusercontent.com" \
  "registry.example.test/approved/runtime@sha256:<DIGEST_DA_XAC_MINH>"
~~~

This is not a promise that publishers use GitHub Actions or the signer identity above. You must verify the **exact real issuer and identity** from the official release process and interpret the verification output according to the tool version. Do not merely check "exit code 0" on a command with an overly permissive policy. Some signatures require a public key or separate trust root instead of keyless flags.

### 6.4. What Do Provenance and Attestations Tell You?

**Build provenance** can record: artifact subject, git/repository/commit source, builder identity, workflow, materials/dependencies, and build metadata per a schema (such as SLSA/in-toto). An attestation is a way of packaging signed statements about an artifact and its build process.

To be useful, you must verify:

1. The attestation's subject digest matches the artifact in use.
2. The builder identity and workflow are on the allowlist.
3. The source repository/commit or materials match the release.
4. The attestation is signed/verified against the proper trust root and policy.
5. Claims that the attestation **does not prove** are still addressed through testing, scanning, and review.

Do not assume having an attestation means the build is **reproducible** or the source is **free of malware**. An attestation can be a truthful statement from a builder about a process that still contained bugs or untrusted dependencies.

### 6.5. When a Signer or Pipeline Loses Trust

If a signing key is leaked, a pipeline is compromised, or a publisher account is taken over:

- Stop promoting artifacts relying solely on that signer/identity.
- Identify affected digests, versions, and running workloads.
- Revoke/rotate keys, certificate policies, and CI permissions per procedure.
- Inspect transparency/provenance logs, scans, source/commits, and registry events.
- Select a verified artifact from another trusted source or rebuild in a restored builder.
- Record evidence and time-bounded exceptions; do not merely swap tags and assume the incident is over.

## 7. SBOMs, Vulnerabilities, and Impact-Based Triage

### 7.1. Why Are SBOMs Needed for Both Base and Final Images?

A base image may contain OS packages, libraries, and runtimes; the application image adds language libraries, binaries, and other files. **The base SBOM** helps clarify the foundation; **the final image SBOM** reflects the post-build component set within the tool's scope, including everything actually packaged.

A suitable SBOM should include:

- Clear linkage to the artifact reference and **digest**.
- List of packages/dependencies with name, version, ecosystem, supplier, and identifiers where available.
- Dependency relationships or layer/provenance links as supported by the format.
- SBOM generator tool/version, timestamp, and scan scope.
- Machine-processable format such as SPDX or CycloneDX.

**An SBOM is not a deployment permit.** A package unrecognized by a scanner may be absent from an SBOM; a stale SBOM may not match a new digest. Completeness and generation source must be tracked.

### 7.2. CVE Count Is Not a Standalone Trust Score

Comparing two images with 50 CVEs vs. 3 CVEs by raw count can be misleading if:

- The second image lacks package metadata, causing the scanner to miss components.
- A CVE is reported for an installed package whose code path is never invoked.
- A CVE has a distro-backported patch not obvious from the upstream version string.
- CVE severity differs by source, exploit conditions, and reachability.
- The first image has responsive maintainers patching quickly, while the second is abandoned.

Examine **CVE severity, exploitability, exposure, fix availability, package ownership, remediation deadlines, VEX, and code-path reachability evidence**. VEX (Vulnerability Exploitability eXchange) can describe a CVE's status for a product/artifact, but **you must evaluate the trustworthiness of the statement and evidence**; VEX does not make CVEs disappear by itself.

### 7.3. Prioritizing Triage by Workload Context

| Question | Example |
| --- | --- |
| Which package does the CVE affect, and is it actually in the artifact? | Cryptographic library or debug tool inside the base |
| Does the version include a fix, including distro backports? | Vendor advisory confirms patch even if upstream version looks old |
| Can an attack path reach the component? | App accepts network input entering a parsing library |
| Is there active in-the-wild exploitation or a viable exploit technique? | Consult vulnerability intelligence sources per policy |
| Is a new fix or alternative base image available that preserves functionality? | Select a supported patched release |
| Do Pod privileges, network, volumes, or secrets increase impact? | Workload has permissions to read broad cloud tokens |
| Are owner, deadline, and compensating controls in place if no fix exists yet? | NetworkPolicy, feature restriction, monitoring |

### 7.4. Scanning and SBOM Generation Workflow — Illustrative Example

Common tools can aid visibility, though not every lab has them preinstalled. The commands below are **templates for learners to run in authorized environments**; the image ref is a placeholder and needs a real digest:

~~~sh
# Inspect artifact components by digest, if syft is available.
syft "registry.example.test/approved/runtime@sha256:<DIGEST_DA_XAC_MINH>" \
  -o cyclonedx-json

# Scan for vulnerabilities, if trivy and an updated advisory DB are available.
trivy image "registry.example.test/approved/runtime@sha256:<DIGEST_DA_XAC_MINH>"
~~~

SBOM output can be long and contain internal information; do not place secrets into logs. Scanners may contact registries or advisory databases over the network; comply with egress/credential policies. Results must record the vulnerability database timestamp and scanner version because **the same digest can yield different CVE results over time**.

### 7.5. Scanning Before and After Build

A sound pipeline can:

1. Scan/triage the base image **before** use.
2. Verify origin/signature/provenance.
3. Build the application from the approved digest.
4. Generate an SBOM and scan the **final image** to see added dependencies.
5. Sign/attest the final image and bind verification results to the final digest.
6. Re-scan running images when the CVE database changes.

Scanning only the base misses bugs in application dependencies; scanning only the final image can lack base origin context if provenance/relationships are not recorded.

## 8. Choosing a Base Image Family: Full Distro, Slim, Alpine, Distroless, or Scratch?

This is one of the design decisions most easily oversimplified to "smaller is more secure." **Size is only one indicator**, not a comprehensive measure of trustworthiness. A small image may be unmaintained, lack telemetry, or run a vulnerable binary. A larger image may be vendor-supported with timely patches and proper verification artifacts.

### 8.1. Option Groups

| Base Image Family | Characteristics | Potential Advantages | Risks / What to Test |
| --- | --- | --- | --- |
| Relatively full distro/runtime | Many runtime support packages, debug tools, package management | Easy compatibility and operations | More components to manage/update |
| `slim` distro/runtime | Keeps essential components, strips extra packages | Balances operations and size | Still includes libc/crypto/packages; lacks some debug tools |
| Alpine-based | Typically small, uses musl libc and minimal tools | Small size in many use cases | musl/glibc differences, native extensions, DNS/locale, compiled libs |
| Distroless/minimal runtime | Includes only needed runtime/dependencies, often no shell/package manager | Reduces tools unrelated to runtime | Harder in-place debugging; requires verifying CA, user, timezone, package evidence |
| `scratch` | Special empty base, no default userland | Contains only files copied by the build | Binary must satisfy runtime/deps itself; often lacks CA, timezone, passwd, loader |
| Vendor/internal hardened image | Built to organizational policy, updated, and signed | Fits processes and controls | Depends on maintaining team, update/provisioning cost, auditability |

**No option wins every scenario.** You need to know whether the software relies on glibc, native modules, DNS, timezone, CA roots, NSS, locales, GPU/drivers, FIPS mode, or file capabilities.

### 8.2. Alpine and Libc Compatibility

Alpine typically uses `musl libc`; many Go static binaries are compatible, but some binaries or native extensions built against `glibc` will not run as-is. Compatibility also depends on language, build method, libraries, and architecture. Simply changing `FROM` from Debian-based to Alpine does not guarantee the runtime will work.

When comparing:

- Test the application and all real execution paths, not just `--version`.
- Test native extension installation (Python wheels, Node.js addons, Java native libraries, etc.).
- Test TLS/CA, DNS resolution, locales, timezones, and encoding handling.
- Check package update mechanisms, advisories, and CVE metrics in the right ecosystem.
- Check the support lifecycle of the chosen Alpine version.

**Do not choose Alpine merely because a scan report shows fewer CVEs** when the scanner may lack metadata or overlook application libraries.

### 8.3. Distroless and Scratch Do Not Mean "Unexploitable"

Having no shell in the runtime image can reduce convenient tooling for an attacker and make the image smaller. However, the application still makes syscalls and uses the network, libraries, and secrets as designed. If the process can read tokens and call APIs, lacking a shell **does not automatically block data exfiltration**.

For distroless or scratch, verify:

1. Is the binary dynamically linked; are the dynamic loader and shared libraries provided?
2. Which CA certificates does TLS need; do time and timezone affect application logic?
3. Does the image have a valid user/GID and file permissions; can it run non-root?
4. Is observability available via health endpoints, metrics, stdout/stderr logging, and kernel/runtime telemetry?
5. During an incident, is there a runbook to debug via staging, an authorized sidecar/debug image, or out-of-container telemetry?
6. How does the publisher maintain patches for the runtime and libraries inside the image?

**Adding shells/debug tools into production images solely for convenience is discouraged** if the organization has other safe observability workflows. Conversely, if a lack of diagnostic and recovery capability prolongs outages, that is an operational factor to weigh.

### 8.4. Decision Patterns by Application

| Workload | Options to Evaluate | What Must Be Verified First |
| --- | --- | --- |
| Python API using native wheels | Supported Debian/Ubuntu slim Python runtime or other compatible base | glibc/native extensions, CA, patch cadence, UID |
| Go static HTTP service | Distroless/static or scratch where appropriate | Genuine static build, DNS/TLS/CA, time, health |
| JVM service | Minimal/vendored JRE runtime on a supported version | JDK/JRE security fixes, timezone, CA, memory, architecture |
| GPU ML inference | Image from a trusted vendor/driver stack, may be large | CUDA/driver ABI, node compatibility, device plugin, CVEs, privileges |
| CI builder | Separate builder image with build tools | Do not leak build tools/secrets into runtime stage; isolate CI |
| Privileged node agent | Controlled-source image with privileges matching function | Kernel API, capabilities, host mounts, LSM/seccomp, and exception owner |

Separate base image selection from runtime hardening: running non-root, dropping capabilities, seccomp, AppArmor/SELinux, NetworkPolicy, and secret scoping are still required even with a minimal base.

## 9. Support Lifecycles, Updates, and Patching Responsibilities

### 9.1. "New Version" May Not Be Supported as Needed

A seemingly recent tag might be the final release of an unsupported branch. An image still downloadable from a registry does not mean the vendor still provides security patches. Conversely, a distro can **backport patches** into a package whose version string looks older than upstream. Decisions must rely on **official distro/vendor advisories and support schedules**, not merely comparing version strings.

Distinguish:

- **OS EOL:** the distro release no longer receives security updates on the selected support channel.
- **Runtime EOL:** the Java/Python/Node/.NET or framework version is no longer security-maintained.
- **Image tag support:** the publisher may stop updating a tag before or after the runtime EOL date.
- **Vendor extended support:** extended support may exist, but only via a specific channel/package set; verify terms and patch coverage.
- **CVE fix availability:** a patch may not exist yet even on a supported release; triage and compensating controls are required.

### 9.2. Who Is Responsible for Updating Which Part?

| Component | Entity to Identify | Common Scenario |
| --- | --- | --- |
| Upstream source/package | Upstream maintainer | Discovers and fixes bugs in a library |
| Distro packages | Distro/vendor security team | Backports patches, publishes advisories |
| Base image artifact | Publisher/build team | Rebuilds/publishes image carrying patched packages |
| Application dependencies | Application team | Upgrades language libraries, patches code |
| Final image | CI/release owner | Rebuilds, scans, tests, signs, and pushes |
| Registry/mirror | Platform team | Syncs, retains digests, manages push/pull permissions, retention |
| Runtime deployment | SRE/cluster owner | Updates Pods by digest, rolls out, and rolls back |

**A base image patched upstream does not automatically patch running Pods.** A pipeline must build a new final image, verify it, deploy it, and confirm workloads use the new digest. This step is easily overlooked when measuring "CVE remediation time."

### 9.3. Update Policy Balancing Stability and Speed

A sound process:

1. Define supported version branches (e.g., major/minor per compatibility policy).
2. Track releases and advisories from approved sources, not just polling `latest`.
3. When a new digest arrives, check origin/signature/provenance, SBOM, and CVEs.
4. Identify OS/runtime/library changes, breaking changes, default user, or entrypoint changes.
5. Build the final image with the new digest and run unit/integration/security/load smoke tests.
6. Roll out to canary/staging first, with alerts and a rollback plan.
7. Promote the approved digest to production; confirm runtime `imageID`/digest.
8. Record the decision, timestamp, and any remaining open exceptions.

For high-impact vulnerabilities, expedite per organizational policy; however, **never skip artifact verification** just because an urgent patch is needed. Test windows can be tightened using appropriate emergency controls and clear evidence.

### 9.4. Avoiding "latest Is the Safest Patch"

The `latest` tag can jump to a new major version with breaking changes or fail to reflect true security cadence. Specific version tags may still be mutable. A pinned old digest does not update itself. A better approach is **tracking a supported branch + resolving the tag to a verified digest + opening a pull request to update the digest + testing and promoting**.

## 10. Base Image Default Configuration and Runtime Impact

Not only packages, but **image config** is also part of the decision:

| Attribute | What to Check | Risk if Missed |
| --- | --- | --- |
| `USER` | Default UID/GID, user namespace mapping | App runs as root in container or cannot access volumes |
| `ENTRYPOINT` / `CMD` | Executed binary, shell wrapper, signals/exit codes | Runs unknown script, mishandles shutdown |
| `ENV` | Default env free of secrets, runtime settings | Secrets or sensitive config baked into image |
| `WORKDIR` | Working directory, mode/owner | Writes to unauthorized paths or overwrites data |
| `EXPOSE` | Port metadata, not a firewall rule | Mistaking an "unexposed" image for network blocking |
| `HEALTHCHECK` | Health mechanism supported by engine/runtime | Uses missing shell/binary, result does not reflect actual service health |
| Rootfs contents | OS tools, package databases, CA, licenses | Unneeded components, missing CA, or unclear origin |
| File permissions | Binaries, configs, scripts, certs | Root/non-root mismatch, unexpectedly writable files |
| Architecture | `linux/amd64`, `linux/arm64`, variant | Deployment failure or running a different unscanned platform artifact |

### 10.1. Default User Is Not Always the Production User

A base image may default to `USER root` to allow package installation during builds; the final image may switch to `USER 10001:10001`. Kubernetes can set a separate `runAsUser` and change the runtime identity. You must check **the privileges used in both build stages and runtime**, not just look at a field in the base manifest.

Running non-root reduces risk, but does not replace protecting:

- Docker/CRI sockets and hostPath mounts.
- Capabilities/privileged mode and user namespaces.
- Seccomp, SELinux/AppArmor.
- Kubernetes ServiceAccounts/RBAC and secrets.
- NetworkPolicy/egress and API logic.

### 10.2. Runtime Configuration Is Separate from Base Selection

A good image does not automatically ensure a good Pod. At deployment time, review `readOnlyRootFilesystem`, `allowPrivilegeEscalation`, dropped capabilities, `seccompProfile`, LSM profiles, resource limits, network, volumes, service accounts, and node policies. Controls must be configured **in the runtime environment**, with evidence of node/runtime support, even when the base image was carefully selected.

## 11. Multi-Stage Builds: Putting Only Necessary Components into the Runtime Image

A common useful pattern is a **builder stage** containing compilers/build tools and a **runtime stage** carrying only the binary/application artifacts needed. This reduces bringing toolchains/source/build credentials into production images, though it does not by itself make the builder source trustworthy or remove all risk.

### 11.1. Go Application Example — Illustrating Mandatory Digest Replacement

The following Dockerfile illustrates two base images from allowed sources. `<BUILD_DIGEST>` and `<RUNTIME_DIGEST>` are placeholders and must be replaced with valid verified SHA-256 digests before building:

~~~dockerfile
# SAMPLE NOT RUNNABLE AS-IS: replace digests from a verified registry.
FROM registry.example.test/approved/go-builder:1.24@sha256:<BUILD_DIGEST> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -o /out/server ./cmd/server

FROM registry.example.test/approved/static-runtime:1@sha256:<RUNTIME_DIGEST>
WORKDIR /app
COPY --from=build --chown=10001:10001 /out/server /app/server
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/app/server"]
~~~

**What must be verified:**

1. Both builder and runtime bases have publisher identity, digests, signatures/provenance/SBOMs, and support schedules; **the builder can affect the final binary even though it does not appear in runtime layers**.
2. Go dependencies are locked/controlled per ecosystem norms, download sources are permitted, and tamper protections exist; do not let builds pull arbitrarily from uncontrolled sources.
3. `CGO_ENABLED=0` avoids some libc dependencies where suitable, but **does not guarantee every Go app works properly** with DNS/user lookups/native dependencies when CGO is disabled. Test it.
4. The static runtime needs sufficient CA certificates, timezone, or other runtime files per the app; the binary must support the target platform.
5. `USER 10001` and `--chown` are set intentionally; still verify Kubernetes SecurityContext, volume permissions, and syscalls.
6. Do not copy entire source trees/build caches, compilers, package managers, or private keys from builder to runtime.

### 11.2. Why Must You Still Trust the Builder Base?

Even if the runtime image has no gcc, shell, or package manager, a malicious or compromised builder can alter compiled artifacts. Thus, the builder image is an **input with authority to influence the final product** and must be included in the provenance chain. Verifying only the runtime base is insufficient when CI uses compilers or build tools from external sources.

### 11.3. Never Package Secrets into Image Layers

Avoid `COPY`ing `.env` files, private keys, registry tokens, SSH keys, or cloud credentials into images. Deleting a secret in a later `RUN` step may only **hide the file in a new layer**, not remove content from earlier layers. `ARG` and `ENV` are also not safe places to store build secrets because values can appear in history/metadata/logs depending on context.

Measures:

- Design `.dockerignore` to exclude secrets and unnecessary data from the build context.
- Use permitted build-tool secret mounts when secrets are genuinely required, without writing secrets into layers/outputs.
- Scope CI token permissions tightly and rotate upon exposure.
- Scan images/layers and inspect logs before release; do not emit sensitive data into SBOMs or artifacts.

### 11.4. Distroless Does Not Eliminate the Need for Observability

For runtime images without a shell, design external observability: stdout/stderr, health endpoints, metrics, structured logs, runtime telemetry, and authorized debug procedures. Do not force privileged mode or mount the Docker socket into a Pod just to get a shell because an image is minimal. Reproduce failures in staging with an approved separate debug image.

## 12. Decision Process: Filter Out Non-Compliant Candidates Before Scoring

A practical approach is **two rounds**. Round one checks minimum non-negotiable conditions; round two compares remaining valid candidates according to workload priorities. Do not award points for "very small image" to compensate for "unknown publisher."

### 12.1. Round 1 — Mandatory Gates

| Gate | PASS When | FAIL / Block or Exception Required When |
| --- | --- | --- |
| **Source** | Registry/repository/publisher is on allowlist and has an owner | Unknown publisher or unapproved source |
| **Artifact identity** | Specific digest pinned, platforms listed and verified | Mutable tag only, inspected artifact not recorded |
| **Trust evidence** | Signatures/provenance meet policy if required | Wrong signer, evidence mismatches digest, no trust root |
| **Security support** | OS/runtime/tag still has an appropriate update channel | EOL or vendor disclaims patching responsibility |
| **Vulnerability policy** | CVEs above threshold fixed/triaged with owner and deadline | Material findings unaddressed per policy |
| **Mandatory compatibility** | Runs on expected platforms and runtime/security policies | Incompatible libc/architecture/LSM/UID with no mitigation |
| **Compliance** | License/origin meets organizational policy | Violates usage terms or mandatory requirements |
| **Incident capability** | Has owner, advisory feed, and replacement/rollback path | Artifact unretained or no update path when flawed |

If a gate lacks sufficient evidence, its status is **UNVERIFIED**, not automatically PASS. Exceptions must document reason, scope, approver, compensating controls, and expiration; do not silently add images to the allowlist.

### 12.2. Round 2 — Candidate Evaluation Matrix

After passing gates, a qualitative **0 to 3** scale can be used across relative criteria:

- **0:** does not meet or no evidence.
- **1:** weak fit, significant limitations, or high operational cost.
- **2:** good fit with some planned mitigations.
- **3:** strong fit, backed by evidence and suitable operational processes.

For example, for an API handling sensitive data requiring TLS and frequent updates, a team may weight **patch cadence and provenance** higher than a few dozen megabytes of size:

| Criteria | Illustrative Weight | Candidate A: slim runtime | Candidate B: minimal vendor | Candidate C: community |
| --- | ---: | ---: | ---: | ---: |
| Identity, signing, provenance | 3 | 3 | 3 | 1 |
| Patch cadence and support | 3 | 3 | 2 | 1 |
| Application compatibility | 3 | 3 | 2 | 2 |
| Package/runtime surface | 2 | 2 | 3 | 2 |
| Observability/operations | 2 | 3 | 2 | 1 |
| Distribution, retention, and rollback | 1 | 3 | 2 | 1 |
| Weighted total score | — | **40** | **33** | **19** |

Scores in the table are **fictitious to illustrate evaluation methodology**, not actual quality ratings of any specific publisher or product. Totals are calculated as score multiplied by weight (A: 9 + 9 + 9 + 4 + 6 + 3 = 40; B: 9 + 6 + 6 + 6 + 4 + 2 = 33; C: 3 + 3 + 6 + 4 + 2 + 1 = 19). In real use, **record exact calculations and evidence per score**, rather than copying placeholder numbers. If source C fails the publisher gate, **it must not be selected regardless of score**.

### 12.3. Takeaways from the Matrix

Weights express organizational priorities; they **do not turn impressions into objective truth**. Scoring requires evidence and justification. Teams with different workloads may choose different bases:

- Production APIs handling personal data prioritize publisher/patch provenance while requiring CAs and non-root execution.
- Network-isolated batch workers may prioritize small runtimes and startup performance.
- GPU agents need driver ABI/node support, even with large images.
- Build stages can accept larger toolchains, but must stay isolated from runtime.

The best choice is **gate-compliant, workload-appropriate, updatable, and provable**.

## 13. Lab Exercise A — Inventorying Three Base Image Candidates

### 13.1. Scenario

The team is deploying `inventory-api`, a Python 3.12 application using a native extension, TLS to PostgreSQL, and an HTTP health endpoint. The environment runs Kubernetes `linux/amd64`, must run non-root with a read-only rootfs except `/tmp`, and uses the default runtime seccomp profile. The organization permits images only from approved registries/repositories.

Three **hypothetical** candidates:

| Candidate | Description | Questions to Clarify |
| --- | --- | --- |
| A | Slim Python runtime from a publisher with verified identity | Digest/platform, patch support, packages & CA, native wheels |
| B | Minimal Python runtime from another vendor, with signatures/provenance | Extension compatibility, lack of shell, version support, and observability |
| C | Community image published by an individual account | Owner, build source, EOL, signature/SBOM, and patching responsibility |

**Do not choose based on registry page badges/appearance or assumed CVE counts.** Populate the table with real results from an authorized environment; if lacking network/registry access, present only a **verification plan** and mark items unverified.

### 13.2. Step 1: Record Source Identity

For each candidate, record:

- Full registry host and repository.
- Source documentation linking to that exact registry/repository and publisher.
- Evaluated version tag, most recent release date, and support schedule.
- Who holds push/tag permissions, credential management practices, and incident reporting channels.
- Signature/provenance verification source, trust root, and corresponding policy.

A nice-looking repository name or high internet popularity **is not enough**. For community sources, an unverified publisher is a major gap; do not lower requirements just to keep three candidates.

### 13.3. Step 2: Inspect Manifests and Platforms

If Docker CLI/Buildx is authorized for the registry and approved images, you can use:

~~~sh
# Replace reference with an actual image from the allowlist.
# Queries remote registry: may require network and appropriate auth.
docker buildx imagetools inspect \
  registry.example.test/approved/python-runtime:3.12
~~~

This illustrative command helps identify manifests/indexes, digests, and platforms from tool output. If `buildx imagetools` is unavailable, the platform may provide a registry API/OCI inspector, `skopeo`, or an equivalent approved tool.

Record the **index digest** (if present) and **platform manifest digest** separately. Then check which platform the application is built for and which platform nodes run on. Never assume a single digest in the output equals all filesystem layers across all platforms.

### 13.4. Step 3: Cross-Check Image Config Once Pulled Locally

This is a **metadata read** operation on an image already in the local image store; it does not pull or run containers:

~~~sh
# Meaningful only after the image has been pulled via authorized procedures.
docker image inspect registry.example.test/approved/python-runtime:3.12 \
  --format 'User={{.Config.User}} Workdir={{.Config.WorkingDir}}'

docker image inspect registry.example.test/approved/python-runtime:3.12 \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'

docker image inspect registry.example.test/approved/python-runtime:3.12 \
  --format 'Architecture={{.Architecture}} OS={{.Os}}'
~~~

These fields only reflect **local image config**. If a local tag points to an old digest or the repo was retagged, compare digests. Full `docker image inspect` output may contain environment values and sensitive metadata; extract only needed fields and do not share data outside scope.

**Note:** some inspection tools on Windows/macOS Docker Desktop operate against an image store inside a Linux VM; not all Linux host checks apply directly to the desktop OS.

### 13.5. Step 4: SBOM, Scanning, and Trust Verification

Based on the **selected digest**, run organization-approved tools:

1. Verify signatures against publisher identity and subject digest (if required by policy).
2. Read provenance/attestations and confirm appropriate builder/source/release.
3. Generate an SBOM or retrieve a publisher-signed SBOM; reconcile with the artifact.
4. Scan for CVEs; compare vendor advisories, fix availability, and workload risk.
5. Record scanner/database versions and timestamp.
6. Reject candidates failing mandatory gates unless a valid exception exists.

Do not issue API or network requests to unauthorized registries. Do not store registry tokens, private keys, credentials, or Secret contents in submissions.

### 13.6. Step 5: Compatibility and Hardening Testing

Use only **gate-passing images** in the lab namespace/VM. Test:

| Test Group | Required Result |
| --- | --- |
| Native extension | Real import/functional execution, not just `python --version` |
| TLS | Connects to test endpoint with proper certificate validation |
| DNS/locale/timezone | Behavior matches application requirements |
| UID/GID | Process runs under non-root UID, reads config/writes authorized data cleanly |
| Rootfs | Runs with `readOnlyRootFilesystem` and mounts only `/tmp`/needed volumes |
| Seccomp/LSM | Requires neither Unconfined nor privileged needlessly, with policy evidence |
| Resource limits | Operates within expected CPU/memory/PIDs limits |
| Logging/health | Has logs/health/metrics and debugging workflow needing no host privileges |
| Platform | Runs on target architecture/node and corresponding ABI |

If a minimal candidate fails due to a native extension, base the decision on **remediation cost and technical requirements**. Do not break app functionality just to get the smallest image, nor disable TLS validation to "make the minimal build work."

### 13.7. Submission Sheet

| Field | A | B | C |
| --- | --- | --- | --- |
| Full registry/repository | ... | ... | ... |
| Verified publisher | PASS/FAIL/UNVERIFIED | ... | ... |
| Search tag and selected digest | ... | ... | ... |
| Index vs. platform manifest | ... | ... | ... |
| Signature/provenance policy | ... | ... | ... |
| Digest-based SBOM and scan | ... | ... | ... |
| OS/runtime lifecycle | ... | ... | ... |
| User/entrypoint/CA | ... | ... | ... |
| Compatibility test | ... | ... | ... |
| Gate decision | ... | ... | ... |
| Selection or rejection rationale | ... | ... | ... |

**Minimum deliverables:** one three-candidate table; at least five digest-bound pieces of evidence (or note lack of access); one conditional decision; two supply-chain risks; one update/rollback plan. Never mark "verified" when only a tag or publisher name is known.

## 14. Lab Exercise B — Designing Policy for a Build Pipeline

### 14.1. Standard Flow

A policy following **pre-build admission and post-build verification** can be broken into steps:

~~~mermaid
flowchart TD
    A["Dockerfile / build proposal"]
    B["Resolve base tag -> digest + platform"]
    C["Verify registry/publisher policy"]
    D["Verify signature + provenance + SBOM"]
    E["Scan / triage CVE + EOL + compatibility"]
    F{"All mandatory gates pass?"}
    G["Block release + create issue"]
    H["Pin approved digest and build"]
    I["Generate final SBOM / scan / attest / sign"]
    J["Deploy through admission policy"]
    K["Monitor running digests + upstream updates"]
    A --> B --> C --> D --> E --> F
    F -->|No| G
    F -->|Yes| H --> I --> J --> K
    K -.-> B
~~~

**Distinguish clearly:** verifying the upstream base does not replace signing and checking the **final image**. A final image signed by CI does not prove its base is valid if CI never verified the base source.

### 14.2. Declarative Policy Template (Pseudocode, Not Runnable)

~~~text
INPUT: proposed_base_reference, target_platform, workload_class

resolved = registry.resolve(proposed_base_reference)
require resolved.registry_and_repository in approved_sources
require resolved.platform is compatible with target_platform
require resolved.digest is present

signature = verify_signature(resolved.digest, trusted_identity_policy)
require signature.valid and signature.signer_allowed

provenance = verify_attestation(resolved.digest, trusted_builder_policy)
require provenance.source_allowed and provenance.subject_matches

sbom = get_or_generate_sbom(resolved.digest)
require sbom.artifact_matches and sbom.coverage_acceptable

vulns = scan(resolved.digest, current_advisories)
require vulnerability_policy_passes(vulns, workload_class)
require operating_system_and_runtime_supported
require license_and_compatibility_checks_pass

approve resolved.digest with evidence_id, timestamp, owner
build_final_image from approved digest
scan_and_sign_final_image
deploy only verified final digest
~~~

This is a **mental model**; there is no universal `registry.resolve` or `verify_signature` API across all tools. Real implementations must manage permissions, registry auth, avoiding races between resolve/verify/pull, trust roots, and handling platform artifacts/attestations per tool standards.

### 14.3. Preventing Time-of-Check vs. Time-of-Use Drift

One risk is a pipeline **verifying a tag at time A but pulling the tag at time B**; between those times, the tag may shift to another digest. To prevent inspecting one artifact and building from another:

1. Resolve the tag to a digest once in an audited step.
2. Verify signature/SBOM/provenance **on that digest**.
3. Pass the exact verified digest into `FROM` or a build mechanism guaranteeing the same artifact.
4. Inspect final image build materials/provenance to detect discrepancies.
5. At deploy time, verify the final digest and attestation/policy; do not check only the tag name.

Even when tags are immutable in an internal registry, still pin the artifact and log the digest to aid investigations.

### 14.4. Separating CI, Registry, and Publisher Permissions

Pipelines should separate privileges:

- **Resolve/pull** upstream base: read-only from allowlisted sources.
- **Approve/verify**: policy engine with its own trust roots and rules, never trusting output self-reported by an untrusted job.
- **Build**: runs in an appropriately isolated environment; never grant signing/release credentials to unverified PR code.
- **Publish**: token scoped to push to the exact repository, short-lived, and audited.
- **Sign/attest**: identifies builder and artifact digest; protects keys/OIDC identities.
- **Deploy**: accepts only policy-approved digests and evidence, checked at admission and runtime.

For mirror registries, define who may import and who may promote into production repositories. If every developer can change an `approved/runtime` tag, the name "approved" provides no real control.

## 15. Threat Scenarios When Base Image Sources Are Uncontrolled

The following scenarios serve **conditional risk modeling**; they do not imply any specific publisher, tool, or image has been compromised.

### 15.1. Scenario A — Repository Resembling an Official Publisher Name

**Assumption:** a developer selects an image from search results and overlooks the repository namespace. The image source resembles a popular product name but does not belong to an approved publisher.

- **Entry point:** image name entered into a Dockerfile or CI template.
- **Conditions:** CI accepts registries/repositories outside the allowlist and checks neither identity nor signature/provenance.
- **Consequences:** untrusted code or packages appear in the build; if the artifact is deployed, impact depends on workload privileges.
- **Evidence:** git diff of Dockerfile, registry/repository URL, publisher identity, digest, build logs, signatures, and CI policy.
- **Controls:** full-name allowlisting, verifying publisher via official docs, verifying subject digest and signer, reviewing base changes.

**Insufficient:** merely renaming the tag to look familiar or scanning a spoofed image and seeing few CVEs.

### 15.2. Scenario B — Tag Moves After Being Scanned

**Assumption:** CI scans `python:3.12-slim` early in the day and stores a tag-keyed report, but by build time the tag points to a new digest.

- **Entry point:** time gap between resolution and pull.
- **Conditions:** scan and build are not bound to the same digest; mutable tag or unsynchronized mirror.
- **Consequences:** final image contains an unapproved base; scan/provenance results do not correspond.
- **Evidence:** digests at scan/build, registry events, build attestation, final image materials.
- **Controls:** resolve once, verify/scan/pin that exact digest, compare build materials against the approval record.

Here no attacker is required. A non-reproducible workflow alone can cause a release to use a different artifact than the one tested.

### 15.3. Scenario C — Problematic Builder Base Despite Minimal Runtime Base

**Assumption:** the final runtime uses signed distroless, but the build stage pulls the compiler from an image with an unknown publisher.

- **Entry point:** builder image, compiler, package manager, or scripts run in CI.
- **Conditions:** build code has permission to alter the output binary, fetch out-of-policy dependencies, or access secrets.
- **Consequences:** final binary is altered or build credentials leak; a trusted runtime base does not prevent this.
- **Evidence:** multi-stage Dockerfile, builder digests, CI logs, build provenance, dependency lockfiles, artifact attestation.
- **Controls:** apply the same source trust criteria to builders, isolate CI, avoid granting unnecessary secrets, verify final artifacts and sources.

### 15.4. Scenario D — Very Old Digest That Remains Valid

**Assumption:** an application is pinned to a validly signed base image from a trusted publisher, yet has gone un-updated for months and holds CVEs with available patches.

- **Conditions:** no automated tracking of upstream/advisories; release process leaves old digest unchanged.
- **Consequences:** workload continues inheriting vulnerable components despite valid origin/integrity.
- **Evidence:** artifact digest, SBOM, distro advisories, current-time scan, deployment records.
- **Controls:** post-deploy CVE monitoring, pull requests updating digests, testing and rollout; risk-based remediation SLAs.

**Lesson:** signatures and digests do not replace update operations.

### 15.5. Scenario E — Internal Mirror Imports Image from Wrong Source

**Assumption:** the mirror system is universally trusted because of its internal domain; an operator imports an image from an unallowlisted public registry and tags it `approved/runtime`.

- **Entry point:** import/promote permissions into internal repositories.
- **Conditions:** no origin/signature/provenance verification prior to mirroring; many users have push/tag access.
- **Consequences:** deployment pipelines trust a wrong-source image, widening potential impact across multiple app teams.
- **Evidence:** registry audit, source reference, pre/post-mirror digests, import policy, signer/provenance, and IAM.
- **Controls:** separate staging/approved repositories, verify before promoting, restrict publisher IAM, record source mappings and audits.

### 15.6. Scenario F — Minimal Base Image Missing TLS Components

**Assumption:** a team switches from slim to scratch to cut size; the app loses CA certificates. Developers want to disable certificate validation to restore connectivity.

- **Technical cause:** runtime image lacks a CA bundle or is incompatible with how the app locates certificates.
- **Risk:** disabling TLS checks weakens endpoint authentication, enabling man-in-the-middle attacks on untrusted networks.
- **Evidence:** TLS errors, CA paths, runtime image contents, standard endpoint tests, network config.
- **Solution:** provide a trusted CA bundle through a controlled mechanism or choose a suitable base; **never disable TLS validation** to compensate for missing files.

Base image selection is a decision about **both security and functional correctness**.

## 16. Monitoring Running Images and Responding When a Base Loses Trust

### 16.1. Tracking from Source to Deployment

At minimum, you must be able to answer:

- Which **final images** were built on top of a specific base digest?
- Which workloads/Pods/clusters are running those final images?
- Which actual digest and platform is the running image using?
- Who are the base publisher, signing identity, registry, and CI builder for that artifact?
- Are there new CVEs/advisories or supply-chain incidents affecting any component?
- Is there a path to swap the base, test, promote, and roll back within the required timeframe?

Recording only a Deployment's tag is insufficient when tags can move. Inventory should link **deployment identity → final digest → build provenance → base digest(s) → SBOM/components**. These relationships speed up blast-radius determination during incidents.

### 16.2. Signals Requiring Investigation

| Signal | May Indicate | Safe Action |
| --- | --- | --- |
| Publisher ownership/repository changes | Trusted source changed or transferred | Freeze new promotions, verify identity with owner |
| Tag shifts digest outside change window | Release or source altered | Compare registry events, digests, and provenance |
| Signature/attestation verification fails | Artifact differs from expected or trust policy mismatch | Block promotion, check signer and subject |
| OS/runtime EOL or patch publishing stops | No longer receiving security updates | Plan version/base upgrade |
| New critical CVE in base package | Workload inherits risk | Triage reachability, fix, and prioritize update |
| Final image materials differ from approved digest | Build did not use approved base | Investigate cache/resolution/CI config |
| OCI index/platforms change | Platforms added or disappeared | Verify/scan all target platforms |
| Mirror missing signatures/SBOMs | Replication process dropped evidence | Fix replication and pause approvals lacking evidence |
| Runtime Pod uses digest absent from release record | Drift or out-of-band rollback | Check admission/registry/audit and owner |

### 16.3. Runbook When a Base Image Is Suspected Compromised

1. **Identify the event:** publisher notice, key leak, registry compromise, suspicious digest, or active CVE exploitation.
2. **Scope the inventory:** list base digest, tags, platforms, final image digests, and all workloads running related artifacts.
3. **Preserve evidence:** registry audits, CI logs, signatures/attestations, SBOMs, build manifests, deployment state, runtime telemetry; do not rush to delete tags/digests needed for investigation.
4. **Block new releases:** temporarily block untrusted images/digests via CI/registry/admission policies; handle rollbacks/exceptions with owners.
5. **Assess impact:** review reachable code, Pod privileges, mounts, secrets, network, users/capabilities, and attacker reachability.
6. **Restore source:** switch to a verified base, rebuild final images on a trusted builder, generate new SBOM/scan/attestation/signature.
7. **Revoke credentials as needed:** registry tokens, signing keys, CI secrets, workload tokens potentially exposed.
8. **Controlled rollout:** canary/rolling update, confirm runtime digests and service health, remove workloads running dangerous images.
9. **Check aftermath:** if runtime shows signs of impact, investigate nodes/volumes/credentials and rebuild from trusted sources.
10. **Lessons learned:** tighten allowlists, signer policies, mirrors, retention, CI permissions, and drift checks.

Do not arbitrarily delete images or edit registry tags to "clean up" before preserving evidence. Nor assume picking a new base is enough to erase consequences from exposed credentials or affected hosts.

### 16.4. Unpatched CVEs

An image may contain a bug with no fix available at triage time. Decisions must weigh:

- Does the workload actually use the affected component/code path?
- Is there another supported version or base without that bug?
- Can the feature be disabled, network exposure reduced, or privileges temporarily restricted?
- Could switching bases break availability or cause data errors?
- Who approves the exception, for how long, and what triggers re-evaluation?

Never dismiss a CVE with an unsubstantiated `not affected` claim. Nor necessarily halt every workload for every context-irrelevant CVE; what matters is **documented triage with rationale, owner, expiration, and monitoring**.

### 16.5. Rollbacks Must Still Respect Trust

Rolling back to an older digest can restore functionality while reintroducing patched vulnerabilities. Rollback policies must therefore balance **functional recovery** and **security posture**; use canaries, feature toggles, or other signed artifacts where possible. Retain old artifacts for investigation and controlled recovery, yet block redeploying banned digests if policy requires.

## 17. Common Mistakes When Choosing Base Images

| Misconception | Accurate Interpretation |
| --- | --- |
| "Official images are always safe." | Official/verified is a source signal; CVEs, EOL, tags, default permissions, and build processes still matter. |
| "Public images are dangerous, private images are safe." | Private registries can still hold unverified images or imports from untrusted sources. |
| "The smallest image is always the most secure." | Publisher, patches, hidden components, observability, libc/CA, and runtime privileges still matter. |
| "Zero CVEs on a scanner means zero risk." | Scanners can miss components, lack advisories, or fail to analyze binaries. |
| "A single scan by tag is enough." | Tags can move and CVE databases evolve; bind scans to digests and re-scan. |
| "A digest proves the publisher is trustworthy." | Digests only identify content; check origin/signature/provenance and policy. |
| "A valid signature is enough to deploy." | Must trust the **right signer** bound to the right artifact; CVEs, support, and compatibility still matter. |
| "Having provenance means the build is fully reproducible." | Provenance describes what the builder claims; assurance depends on source and verification. |
| "An SBOM is an infallible complete list." | SBOMs have limits by tool, timing, package data, and collection scope. |
| "Same tag means identical binaries on amd64 and arm64." | Multi-platform images have different manifests/layers; scan and verify per platform. |
| "Pinning a digest means no updates are needed." | Pinning avoids surprise changes, yet retains old CVEs; needs a process to propose new digests. |
| "Once upstream patches, running Pods are patched automatically." | Must rebuild final images, promote, and roll out to confirm runtime uses the new digest. |
| "Using distroless means secrets cannot leak." | Apps can still read secrets/APIs and transmit data via permitted syscalls/network. |
| "Switching Debian to Alpine only changes size." | musl/glibc, native extensions, DNS, CA, locales, and ABIs can affect behavior. |
| "Scratch has no packages so it needs no provenance." | Binaries and toolchains can be tampered with at the builder; the whole chain must be trusted. |
| "Internal mirrors have already verified upstream." | Must inspect import steps, signatures, digests, IAM, retention, and provenance. |
| "Once runtime base is reviewed, builder base doesn't matter." | Builders/compilers/dependencies can modify the final binary output. |
| "Installing debug tools in the runtime image is the only way to investigate." | Use logs, metrics, separate staging/debug images, and authorized telemetry. |
| "Hardening the Dockerfile alone removes the need for Kubernetes controls." | Runtime identity, capabilities, secrets, hostPath, egress, and admission are separate layers. |

## 18. Self-Check Knowledge Questions and Reasoning Exercises

**Q1. Why is a base image a supply-chain component, not just an "OS for a container"?**  
Because it is an artifact supplied by publishers/builders/registries containing code and components inherited into the final product. Verifying its source, content, support, and distribution directly impacts software integrity.

**Q2. An image has a "verified publisher" label, yet runs as root and is EOL. Should it be chosen solely on the label?**  
No. Source labels do not replace runtime security and support requirements. Unless managed via a formal exception and meeting mandatory gates, reject it or change version/source.

**Q3. What is the fundamental difference between a tag and a digest?**  
A tag is a mutable name pointing to an object; a digest is the content identifier of the corresponding manifest/index or layer. Digest pinning identifies the artifact, but does not prove it is bug-free.

**Q4. Does the same OCI index digest mean files in `linux/amd64` and `linux/arm64` are identical?**  
No. An index can point to different platform manifests, each with its own config/layers and dependencies. Check the actual platforms.

**Q5. Why shouldn't you build using a tag after verifying a digest?**  
Because the tag can change between verification and pull; the build could use a different artifact than the approved one. Always build from the verified digest.

**Q6. Is a cryptographically valid signature from someone outside approved publishers sufficient?**  
No. You must verify signer identity/trust root, subject digest, and policy conditions. A valid signature from an untrusted entity does not establish a trusted source.

**Q7. Can provenance replace an SBOM?**  
No. Provenance describes build source/process; an SBOM describes software components within its generation scope. Both must be combined with vulnerability checks and release policy.

**Q8. An image has fewer CVEs than another, yet lacks an SBOM and has an abandoned maintainer. How should you reason?**  
Do not conclude fewer CVEs means safer. Scanning data may be missing; support lifecycle and remediation capability are decisive criteria.

**Q9. A base image was pinned by digest two years ago and its signature is still valid. Does that satisfy vulnerability management?**  
No. You must update current CVE/advisory data, OS/runtime support status, and artifact upgrade plans. A signature does not prove zero CVEs.

**Q10. Do distroless or scratch replace running non-root, seccomp, and NetworkPolicy?**  
No. User-space minimization differs from kernel privilege, network, and data access restrictions. Defense-in-depth is required.

**Q11. Why must the builder image also be verified if the final runtime image is signed?**  
The builder can influence binaries or dependencies copied into the final image. A final signature confirms the signer signed the artifact, not that the compiler/builder base was untampered.

**Q12. A distro backported a fix, leaving its version string lower than upstream; what should you do?**  
Check distro advisories/vendor package changelogs and fix status before concluding the vulnerability remains; do not rely on naive version string comparisons.

**Q13. Does an internal mirror eliminate the need to verify publisher identity?**  
No. A mirror is only a distribution hop; you must check import sources, digests, signatures/provenance, IAM, and artifact retention.

**Q14. Why must a running image be re-scanned even when its digest has not changed?**  
Because advisory/CVE databases update, and new vulnerabilities may be discovered in older components. Re-scanning keeps risk posture current over time.

**Q15. An image lacks a CA bundle, causing TLS to fail. Should certificate validation be disabled?**  
No. Choose a suitable base or supply a trusted CA bundle via controlled mechanisms, then test full TLS validation.

**Q16. What minimum data must be kept to investigate blast radius when a base digest is revoked?**  
Relationships from base digest → final images/build provenance → deployments and nodes/platforms; plus SBOM, signatures, scans, image config, owners, and update history.

**Q17. How do you compare two candidates if one lacks signer/provenance evidence?**  
Mark it UNVERIFIED; if that is a mandatory gate, block it until evidence or a formal exception is provided. Never use size scores to compensate.

**Q18. A final image comes from a trusted base, yet contains a secret due to a Dockerfile `COPY`. Is it acceptable?**  
No. This is an application build-process defect; remove the secret from context/layers, revoke exposed credentials, rebuild, and re-verify the final image.

### Decision-Making Exercise

Suppose a team has three source-vetted options: **A** (slim, updated regularly, good compatibility), **B** (minimal, fewer packages, but requires modifying an extension), **C** (vendor-specialized runtime, strong support, larger image). Make a decision for two workloads:

- **W1:** A Python API processing customer data, using TLS and a native extension.
- **W2:** A batch worker using a static Go binary with no inbound endpoints.

State at least **two mandatory gates**, **three priority criteria**, and **one runtime test** for each workload. You may not declare A/B/C "definitely safer" without digests, signers, SBOMs, CVEs, and real test results.

**Hint:** W1 should prioritize extension/TLS compatibility, patch support, and diagnostics; W2 can evaluate minimal/scratch/distroless, yet must test CA, timezone, DNS, and runtime observability. Both must still use verified artifacts, pinned digests, and update schedules.

## 19. Base Image Source Acceptance Checklist

Before introducing a base image into a production pipeline:

- **Source:** record full registry/repository, publisher identity, and reference docs; establish allowlist/owner.
- **Version:** understand tag, upstream version, OS/runtime support/EOL, and upgrade branch.
- **Artifact:** resolve exact digest, distinguish OCI index from platform manifest, and verify target architectures.
- **Signature:** verify exact digest, signer/key/certificate/OIDC identity, and trust policy where required.
- **Provenance:** verify subject, builder, source/commit, and materials; do not treat attestations as absolute guarantees.
- **SBOM:** obtain base and final SBOMs at suitable scope, bound to digest, recording tool/version and timestamp.
- **CVE:** scan/triage using current advisories, considering fixes, reachability, VEX, exposure, and exceptions.
- **Lifecycle:** know who rebuilds, patch schedule, release detection method, remediation timeline, and EOL date.
- **Compatibility:** test libc/native dependencies, TLS/CA, timezone, DNS, platform, drivers, and runtime version.
- **Configuration:** review USER/ENTRYPOINT/CMD/ENV/WORKDIR, file permissions, and unnecessary components.
- **Hardening:** test non-root, read-only rootfs, minimal capabilities, seccomp/LSM, and secrets/egress policies.
- **Builder:** builder images/toolchains also have verified origin/digest/provenance and leak no secrets to runtime layers.
- **Distribution:** registry/mirror preserves digests, attestations/signatures, and has IAM/audits, retention, and rollback.
- **CI/CD:** verify by digest before building, build from that exact digest, scan/sign final image, and verify at deploy.
- **Monitoring:** track base → final → runtime inventory, monitor drift/advisories, and re-scan running artifacts.
- **Incident response:** maintain runbooks to block digests, scope blast radius, revoke credentials, and rebuild from trusted sources.
- **Evidence:** every PASS records timestamp, tool, result, and owner; missing items are marked UNVERIFIED.

### Core Takeaway

**Selecting a base image is a decision about verifiable trust, not a contest over size or raw CVE counts.** A worthy image has a verified publishing source and artifact, assessable components and vulnerabilities, an appropriate support lifecycle, application compatibility, and a clear update/recovery process.

In DevSecOps, a sound workflow connects **publisher → digest → signature/provenance → SBOM/CVE → builder → final image → registry → running Pod**. When every link has evidence, policy, and an owner, teams can build lean images while responding rapidly to vulnerabilities and containing supply-chain risks before they reach workloads and hosts.
