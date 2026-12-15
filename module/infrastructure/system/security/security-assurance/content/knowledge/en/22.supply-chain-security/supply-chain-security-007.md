# Build isolation: Isolating build environments to secure the software supply chain

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain what **build isolation** is, which security objectives it serves, and why CI/CD pipelines also act as a **trust boundary** in the software supply chain.
2. Distinguish **isolated builds**, **hermetic builds**, **reproducible builds**, **ephemeral runners**, **sandboxes**, and **provenance**; never conflate one concept with proof of another.
3. Identify controllable input sources: source code, pull requests, build scripts, dependencies, plugins, base images, environment variables, networks, caches, and workflow configurations.
4. Analyze threat scenarios such as **credential exfiltration, malicious dependency execution, cache poisoning, artifact substitution, runner persistence, confused deputy**, and boundary crossings from untrusted PRs into release pipelines.
5. Design isolation across **execution, identity, filesystem, network, secrets, cache, artifacts, environment, and lifecycle** for hosted or self-hosted runners.
6. Select appropriate risk mitigations for untrusted contributions, trusted builds, release signing, and production deployments without granting excessive privileges.
7. Establish control requirements for **artifact provenance, build identity, dependency resolution, promotion, signing, and verification** in a traceable chain.
8. Design a build pipeline for **Java/Gradle/Spring Boot** applications using ephemeral runners, least privilege, dependency pinning, and separated promotion stages.
9. Propose positive, negative, adversarial, and failure-injection tests for boundary crossings in build systems.
10. Construct **risk–control–evidence mappings**, evaluate design effectiveness/operating effectiveness, identify limits of logs/attestations, and maintain per-build/release assurance.

This lesson belongs to the **Supply chain security** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module builds an **evidence-based** methodology confirming systems meet security objectives—from risk analysis, requirements, and security controls through testing, auditing, finding remediation, and continuous assurance across development and operations. For **build isolation**, the key question is not simply "did CI succeed?" but rather:

> **To what extent can an untrusted code change, dependency, or build process affect runners, secrets, caches, release artifacts, or other environments—and what evidence verifies those boundaries are enforced?**

## 2. What is build isolation?

**Build isolation** is the set of boundaries and controls restricting the privileges, visibility, and impact of a build process so that a build—especially when running untrusted code—cannot arbitrarily access or alter **resources outside its permitted scope**.

Building is not just compiling `.java` files. It can execute:

- Gradle/Maven plugins and custom build tasks.
- Contributor-authored unit/integration tests.
- Annotation processors, code generators, formatters, and linters.
- Shell/PowerShell scripts, hooks, and workflow steps.
- npm/node, Python, or native helper tools inside Java projects.
- Docker/container image build instructions.
- Dependency installation/resolution and package-manager hooks.
- Compilers/toolchains and native executables.
- SBOM generators, SAST/SCA, and signing/provenance tools.

Consequently, untrusted source code or dependencies can become **arbitrary code execution on the runner**. That runner may also hold network access, tokens, caches, registry access, and artifact write permissions. Without isolation, a small change can reach far beyond an application bug and compromise the entire **release chain**.

### 2.1. What needs protection?

Assets typically requiring protection:

- **Secrets:** repository/CI tokens, registry credentials, cloud credentials, signing keys, deployment credentials.
- **Build control plane:** workflow definitions, runner registration, policies, approvals, branch protections, job dispatch.
- **Source and dependency integrity:** commits, lockfiles, plugins, downloaded archives, toolchains/base images.
- **Build outputs:** JARs, container images, SBOMs, signatures, attestations, and test results.
- **Caches and workspaces:** dependency caches, remote build caches, volumes, temp files.
- **Runners and hosts:** kernels, hypervisors, VMs, container runtimes, Docker sockets, network namespaces.
- **Artifact repositories/registries:** push, overwrite, delete, promote, or republish permissions.
- **Downstream environments:** staging, production, KMS, cloud accounts, and customer data.

### 2.2. Primary security objectives

| Objective | What must be ensured |
| --- | --- |
| **Confidentiality** | Jobs cannot read secrets or data from other builds/tenants |
| **Integrity** | Untrusted jobs cannot alter release artifacts or provenance |
| **Least privilege** | Builds receive only required permissions, resources, and network access |
| **Boundary separation** | PRs/tests cannot self-escalate into publish/sign/deploy stages |
| **Non-persistence** | Hazardous state does not survive across builds lacking shared trust |
| **Provenance** | Artifacts trace to controlled sources, builders, and build processes |
| **Auditability** | Evidence exists for permissions, policies, runners, inputs/outputs, and enforcement results |
| **Availability** | One build cannot exhaust resources or disrupt other critical builds beyond tolerance |

No single mechanism guarantees all objectives. Apply **defense in depth** and verify against the real threat model.

## 3. Why is the build stage a high-risk zone?

A developer opens a PR editing tests. CI runs tests in an environment holding a token with write access to the package registry. A test can execute commands reading environment variables or credential files and exfiltrating them over the network. If the runner retains workspaces/caches from previous jobs, code can also read leftover data.

Another scenario: a transitive dependency carries a malicious lifecycle script. CI runs no contributor-written malicious source directly, yet the package install script still executes with the job's privileges. Or a fork workflow lacks deployment secrets yet can write to a shared cache trusted by later release builds: an attacker can attempt **cache poisoning** instead of direct secret theft.

### 3.1. Common attack paths

```mermaid
flowchart TD
    IN["Untrusted PR / Dependency / Build Script"] --> EXEC["CI Build Execution"]
    EXEC --> SEC["Secrets / Tokens"]
    EXEC --> HOST["Runner Host / Socket"]
    EXEC --> CACHE["Shared Cache / Workspace"]
    EXEC --> ART["Artifacts / Test Reports"]
    SEC --> CLOUD["Registry / Cloud / Signing APIs"]
    HOST --> OTHER["Other Jobs / Persistent Access"]
    CACHE --> REL["Trusted Release Build"]
    ART --> PROMO["Promotion / Signing"]
    REL --> PROMO
    PROMO --> PROD["Deployment / Consumers"]
```

This is a **hypothetical threat diagram**, not a claim that every build contains these paths. Reviews must mark which edges actually exist, which are blocked, and what evidence proves it.

### 3.2. "Green CI" is not sufficient security evidence

A test runner can exit successfully even after a script read secrets or altered artifacts. `SUCCESS` proves commands exited per CI logic; it **does not prove** isolation, network restrictions, source integrity, or publish permissions were not abused.

## 4. Distinguishing easily confused terms

| Term | Meaning | Does not prove on its own |
| --- | --- | --- |
| **Build isolation** | Prevents unauthorized cross-impact between builds and environments/resources | Bit-identical outputs or zero vulnerabilities |
| **Sandbox** | Constrains process behavior via one or more security boundaries | Universal protection against kernel/container escapes |
| **Ephemeral runner** | Runner/VM/job environment destroyed after use | Underlying host is uncompromised or caches are clean |
| **Hermetic build** | Build inputs/dependencies controlled without unexpected environment/network fetches | Runner cannot read other secrets or source isn't malicious |
| **Reproducible build** | From specified inputs, equivalent/bit-identical output can be created per criteria | Inputs are legitimate or pipeline permissions proper |
| **Deterministic build** | Identical conditions/inputs yield identical results deterministically | Build is isolated from secrets and cache poisoning |
| **Artifact integrity** | Detects output modification after creation | Initial builder or source was trustworthy |
| **Provenance/attestation** | Statements regarding origin, process, and identity creating outputs | Accuracy of statements or trustworthy signers without verification |
| **SLSA build controls** | Guidance and assurance levels for build provenance and supply-chain risks | Single label replacing threat models and testing |
| **Release promotion** | Moving a verified artifact into trusted distribution/environments | Promoted artifact is bug-free |

A build can be hermetic without being isolated: the toolchain uses pinned dependencies yet the process still holds read access to signing keys. A build can run in an isolated VM without being hermetic: the process still fetches `latest` dependencies over the Internet. **The two properties address distinct risks.**

## 5. Trust models and input tiers

Distinguish at least:

1. **Untrusted source contributions:** PRs from forks, unreviewed branches, external patches, or external events.
2. **Reviewed source:** passed code review/merge rules per policy; may still harbor bugs or overlooked malware.
3. **Trusted build definition:** workflows, builder images, and build scripts with provenance, owners, and reviews.
4. **Trusted release identity:** workflows/jobs granted publish, sign, and deploy permissions under approved conditions.
5. **Artifact consumers:** registries, deployment controllers, software updaters, and runtime environments.

### 5.1. "Trusted" is relational, not an absolute label

An organizational repository can contain a malicious dependency; a maintainer account can be compromised; workflows on protected branches can still invoke recently modified code. Grant permissions based on **exact stage, commit, environment, approval, and policy**.

### 5.2. Fundamental boundary rule

> **Untrusted code may be compiled and tested, but must never automatically receive permissions to publish, sign, deploy, access cloud production, or read secrets from trusted stages.**

When integration tests require secrets, use **test-specific credentials with narrow scope**, sandbox environments, synthetic data, and short-lived identities; never run arbitrary PR code in environments holding production secrets.

### 5.3. Threat actors

- External contributor submitting a PR.
- Compromised maintainer or CI identity.
- Malicious upstream package/plugin.
- Attacker with push rights to a dependency registry or cache.
- Insider misusing runner/admin privileges.
- Compromised build host or CI service plugin.
- Man-in-the-middle or compromised mirror/proxy where integrity controls are weak.

Reviews must not assume all actors share identical capabilities. State **preconditions and trust assumptions**.

## 6. Isolation dimensions to design

| Dimension | Boundary to protect | Example controls |
| --- | --- | --- |
| **Compute/process** | One job cannot interfere with other processes/jobs | VMs/microVMs, sandboxes, namespaces, cgroups |
| **Filesystem** | Cannot read external workspaces, caches, or mounts | Fresh workspaces, restricted mounts, verified cleanup |
| **Identity** | PRs cannot acquire release privileges | Separate service principals, scoped tokens |
| **Secrets** | Credentials exist only where required | Job-scoped secret injection, short-lived tokens |
| **Network** | Jobs cannot freely exfiltrate or reach prod | Egress allowlists/proxies, network segmentation |
| **Dependency inputs** | No unexpected packages/toolchains | Pinning, lockfiles, verified sources |
| **Cache** | Untrusted caches cannot poison trusted releases | Cache separation, verified restores, write restrictions |
| **Artifacts** | Build outputs cannot be swapped/modified | Digests, immutable storage, signed attestations |
| **Time/lifecycle** | State does not persist across unrelated builds | Single-use runners, teardown, token expiry |
| **Control plane** | Job code cannot alter policies/runner registrations | Restricted CI API permissions, audits |
| **Logging/telemetry** | No secret leakage while still detecting bypasses | Protected logs, redaction, monitoring |
| **Tenant/organization** | Cannot cross project/team boundaries | Separate runner pools/accounts/trust domains |

"Containerizing the build" addresses only **part** of compute/filesystem isolation. Running privileged containers or mounting the host Docker socket severely weakens isolation.

## 7. Runners: hosted, self-hosted, shared, and ephemeral

### 7.1. Hosted runners

CI platforms may provision fresh runners per job. Verify:

- Provider isolation model: VMs, containers, host sharing, and lifecycle.
- No leftover workspaces from prior jobs.
- Default tokens and permissions.
- Network egress and connectivity to internal services.
- Per-job/environment secret injection capabilities.
- Separate isolation/access policies for artifacts and cache storage.
- Provider controls vs. customer responsibilities.

Never assume all hosted runners offer identical security boundaries or guarantees.

### 7.2. Self-hosted runners

Risks escalate when persistent runners:

- Access internal/production networks.
- Retain disk state, credentials, or workspaces across jobs.
- Mount Docker sockets or run as root/administrator.
- Have unrestricted outbound Internet access.
- Are shared across fork PRs and release workflows.
- Lack OS/runner agent updates and hardening.
- Expose cloud metadata credentials or host-attached IAM roles.

Self-hosted runners help when specialized hardware, data locality, or network isolation are required, but demand tailored **threat models, hardening, and runtime monitoring**.

### 7.3. Ephemeral runners

For untrusted workloads, prefer **one fresh runner instance per job, destroyed afterward**, or equivalent assessed isolation. Ensure:

1. Runner identities/registration tokens are revoked.
2. Workspaces/volumes do not outlive job scope.
3. VM/disk/image snapshots hold no secrets.
4. No persistent host daemons, container layers, or caches are reused outside policy.
5. Runners cannot overwrite their own bootstrap images or runner templates.
6. Logs/evidence are shipped to protected storage prior to teardown.

Ephemeral runners **do not prove** hosts/hypervisors weren't compromised or that artifacts/caches are trusted. Separate provider-managed lifecycle controls from team-managed controls.

### 7.4. Trust-separated runner pools

Instead of one shared pool:

- **Untrusted PR pool:** no production secrets, no publish/deploy permissions, restricted network.
- **Mainline verification pool:** reviewed sources, still least privilege.
- **Release build pool:** protected builder identity, controlled inputs/provenance and environment.
- **Signing/promotion stage:** distinct identity and permissions, accepting artifacts only via verified handoff.
- **Deployment stage:** separate environment and approvals; never runs arbitrary PR scripts.

Organizations may consolidate pools if controls suffice, but must prove risk parity—never merge pools merely to save runner costs.

## 8. Threat boundaries of CI events and pull requests

Pipeline events can execute low-trust code inside higher-privilege contexts.

### 8.1. Fork PR rules

- Never pass production secrets, signing keys, or write-capable cloud credentials into jobs running unreviewed PR code.
- PR CI tokens should hold minimal permissions, typically read-only for source checkout.
- Never run PR builds with permissions to push packages/containers/branches or edit configs.
- Prevent PR workflows from altering protected workflow templates or release policies via shared state.
- If a bot must comment on PRs, use a **separate stage** consuming validated outputs with minimal permissions; never execute PR scripts in privileged stages.
- Avoid checking out untrusted PR heads inside privileged event contexts, as build scripts execute automatically when dependency/test tasks run.

### 8.2. Privileged event patterns

In some CI ecosystems, certain events execute in the target branch's context or workflows with elevated permissions/secrets. Misconfiguration occurs when a privileged event checks out and **executes untrusted PR contents** or trusts artifacts from untrusted workflows.

Never judge safety by event name alone. Trace **which source revision is checked out, which code executes, which secrets are available, and which permissions are active**.

### 8.3. Commenter-triggered job systems

Comments like `/test` can trigger pipelines. Requirements must specify:

- Who is authorized to trigger?
- Which branch/commit does the job use?
- Which credentials and network routes are available?
- Does the bot verify sender identity and permissions?
- Does input parsing/canonicalization prevent injection?
- Are audit trails and abuse rate limits enforced?
- Can the job auto-"promote" artifacts?

Comments are **external input**, not authorization.

## 9. Container isolation: benefits and limitations

Containers package toolchains and isolate filesystems/processes to a degree, yet share the host kernel in typical setups. Against actively adversarial code, evaluate whether **VM/microVM boundaries** are needed over plain containers.

### 9.1. Especially dangerous configurations

- `--privileged` or overly broad capabilities.
- Mounting `/var/run/docker.sock` from the host.
- Bind-mounting sensitive host paths, home directories, or cloud credentials.
- Running as root with unrestricted host-like privileges.
- Host networking when unnecessary.
- Allowing access to cloud instance metadata endpoints.
- Unpatched/vulnerable container runtimes.
- Reusing writable volumes from untrusted to trusted builds.

Mounting the Docker socket often allows processes inside a container to control the host Docker daemon, breaking "container sandbox" assumptions. Never cite it as proof that untrusted builds are isolated.

### 9.2. Defense in depth

Combine:

- Rootless containers/build tools where supported and appropriate.
- User namespaces and non-root UID/GIDs.
- Read-only root filesystems with minimal writable scratch mounts.
- Dropping Linux capabilities; seccomp/AppArmor/SELinux per platform.
- Cgroups/CPU/memory/PID/time limits.
- Restricted devices, mounts, and host access.
- Network namespaces and explicit egress controls.
- Isolated VM per job for untrusted build scripts.
- Scanned/hardened builder images; patched runtimes/hosts.

No generic checklist proves anti-escape guarantees: base claims on **threat models, platform guarantees, and tests**.

### 9.3. Multi-stage container builds do not mean isolated builders

Multi-stage Dockerfiles separate build dependencies from runtime images. Still, `RUN` steps in build stages can access networks/secrets available to the builder. Control builder identities, secret mounts, caches, and output provenance.

## 10. Filesystems, workspaces, and cleanup

Workspace configurations must ensure:

- Checking out only the permitted source revision.
- Preventing symlinks/relative paths from reading outside allowed workspaces.
- Preventing untrusted tests from editing checkouts/caches/volumes of trusted jobs.
- Temporary files, SSH credentials, and cloud configs do not outlive the job.
- Generated artifacts cannot overwrite shared directories outside policy.
- Artifacts/logs are collected via dedicated mechanisms rather than arbitrary host reads.
- Workspace cleanup includes **verification**, not just checking a delete command exited zero.
- Backups/snapshots or artifact stores do not retain secrets beyond retention rules.
- Never assume clean workspaces on runners with persistent agents and tool caches.

### 10.1. Symlinks and path traversal in artifact collection

If CI uploads files matching a PR-controlled glob, artifacts can capture private out-of-scope files via symlinks or traversal paths. Enforce allowlisted outputs, tool policies, and negative tests on artifact collectors. Whether sandboxes block host path reads also requires separate verification.

### 10.2. Runner reuse

A runner after an untrusted job may carry persistence via startup scripts, `PATH` edits, local daemons, or trojanized tool binaries. Deleting the source folder is insufficient if the same OS/runner proceeds to trusted jobs. Single-use runners or trustworthy reimaging provide stronger controls.

## 11. Network isolation and egress policy

A build running malicious code can exfiltrate credentials or proprietary source over HTTPS, DNS, or other protocols.

### 11.1. Network needs by stage

| Stage | Legitimate network needs | Usually prohibited |
| --- | --- | --- |
| Fork PR/test | Fetch dependencies via controlled proxy | Production networks and secret stores |
| Mainline build | Verified registries, internal test services | Arbitrary cloud admin access |
| Release build | Approved source/dependency mirrors and provenance endpoints | Unrestricted external destinations |
| Signing | Connect only to approved signing services/attestation stores | Arbitrary script execution and Internet |
| Deployment | Approved deployment APIs/target environments | Auto-running untrusted PR artifacts |

### 11.2. Egress controls

Apply network firewalls, proxy allowlists, DNS policies, registry mirrors, isolated network namespaces, and deny-by-default egress. Still, check:

- DNS tunneling/alternate protocol paths.
- Can processes override HTTP proxy settings?
- Is the cloud metadata service reachable?
- Are internal VPC/cluster routes broader than required?
- Can URL redirects or alternate IPs bypass policies?
- Can builds call package registries to upload unauthorized artifacts?
- Is service-specific egress logged?

Blocking all network suits **hermetic builds**, yet pipelines needing dependency downloads must solve input controls, caches/mirrors, and feasibility. Egress allowlists shrink attack surfaces, yet **do not guarantee zero exfiltration** if an allowed destination has an attacker-controlled upload channel.

### 11.3. Dependencies vs. network

If builds download packages at runtime, network isolation alone does not verify packages are right. Combine network policies with dependency integrity.

## 12. Secrets and CI identity boundaries

**Principle:** a job must never receive credentials that the code executing inside it cannot be trusted to use.

### 12.1. Secret sources

- Repository-level secret variables.
- Organization/workspace secrets.
- Cloud instance roles/metadata services.
- Kubernetes service-account tokens.
- CI-issued job tokens.
- Container registry passwords.
- Signing keys/KMS access.
- Deployment SSH keys.
- Long-lived Personal Access Tokens.
- Local config files on self-hosted runners.

A secret hidden in UI yet injected into environment variables can be read by test/build scripts. Log masking **does not prevent** secrets from being exfiltrated over the network, encoded, or transformed.

### 12.2. Job-scoped credentials

- Issue distinct identities per stage and environment.
- Short token lifetimes with audience/resource restrictions.
- Restrict read/write permissions strictly to required actions.
- Never share credentials between PR tests and releases.
- Separate build permissions from sign/push/deploy permissions.
- Use KMS/hardware-backed signing where suitable, restricting private key export.
- Track and revoke identities post-job.
- Prevent credentials from leaking into artifacts, Gradle caches, test snapshots, process args, or logs.

### 12.3. Federated short-lived identities

CI can use **OIDC/federated workload identities** to request short-lived cloud tokens based on trusted repository/workflow/ref/environment/identity claims. When properly configured, this beats long-lived secrets.

Yet overly broad trust policies—accepting any workflow/ref—let PRs or untrusted workflows obtain production roles. Verify **issuer, audience, subject, workflow identity, protected branch/environment, approvals, and token lifetime** per platform.

### 12.4. Never sign inside untrusted builds

If a PR builder can call a signing service to sign artifacts with a release identity, attackers can obtain valid signatures on malicious artifacts. Release signing must be governed by **independent policies and verified inputs**, not a simple "sign this file" request from any job.

## 13. Dependency, plugin, and toolchain trust

Builds inside isolated environments can still execute malicious dependencies. Coordinate:

- Pinning toolchains, JDKs, and Gradle wrapper/plugin versions per policy.
- Dependency lockfiles/version catalogs and integrity verification where appropriate.
- Trusted repositories/mirrors, limiting repository substitution.
- Namespace/package provenance checks mitigating dependency confusion.
- Reviewing repository ordering, fallbacks, and plugin resolution.
- Preventing PRs from altering proxies/mirrors or verification policies and using results for release.
- Scans/SCA and SBOMs bound to build revisions.
- Tracking advisories/updates and handling risks by exposure.
- Never citing unpinned `latest` images/toolchains as reproducibility evidence.
- Controlling compiler plugins, annotation processors, and generated code—they are **executable code**, not passive data.

### 13.1. Java/Gradle review points

- `gradlew` and Gradle Wrapper JAR/distribution URLs/validation.
- `settings.gradle`, `build.gradle`, and init scripts.
- Plugin repositories and dependency repositories.
- Dependency locks, verification metadata, and transitive versions.
- Local/remote Gradle build caches.
- Gradle daemon reuse across builds with differing privileges.
- `test` tasks running untrusted code.
- Build scans/log uploads that may carry internal metadata.
- JDK toolchains and generated classes/resources.
- Tests using Testcontainers/Docker sockets exposing host privileges.

### 13.2. Dependency verification is not end-to-end provenance

Downloaded artifact checksums confirm bytes match expected values; if an attacker altered the lock/checksum in the same PR or compromised the source registry pre-pinning, checksums alone do not prove trustworthiness. Review trust anchors, update workflows, and provenance.

## 14. Cache isolation and cache poisoning

Build caches speed up pipelines yet create a **data and state channel across executions**.

### 14.1. Risks

- Untrusted jobs write cache entries later restored by trusted releases.
- Overly broad cache keys: keying solely on project name or generic branch.
- Caches serving malicious compiled outputs instead of rebuilding.
- Caches leaking secrets/tokens/test data from prior jobs.
- Remote cache backends shared across tenants.
- Cache servers permitting overwrites under existing keys.
- Unmanaged cache TTLs/retention.
- Cache-backed builds whose provenance omits inputs or skips digest checks.

### 14.2. Key and permission design

- Segregate namespaces/cache pools by **trust class**, organization, repo, and environment.
- Untrusted PRs never write caches treated as authoritative by release pipelines.
- When restoring from lower-trust caches, verify content integrity/trust or treat cached entries as untrusted inputs.
- Use immutable or content-addressed storage where suitable.
- Restrict cache writers/readers and overwrite/delete permissions.
- Never store secret-bearing files in caches.
- Maintain eviction/rotation and incident cleanup procedures.
- Distinguish performance caches from **canonical artifact repositories**.

### 14.3. A "right key" cache is not enough

Keys derived from branch+hash prevent accidental collisions, not an attacker authorized to write keys or poisoning via controlled inputs. Risk depends on **writer trust, namespace boundaries, content verification, and consumers**.

## 15. Build outputs and artifact integrity

Artifacts are outputs built from inputs: JARs, WARs, OCI images, ZIPs, binaries, SBOMs, test reports, or manifests.

Requirements:

- Artifacts carry **digests** (e.g., SHA-256) computed over exact bytes.
- Artifact storage enforces access controls and write-once/immutable promotion where suitable.
- Untrusted builds cannot replace release artifacts under the same mutable tag.
- Artifacts hold no secrets or excess debug data violating policy.
- Origin metadata: repo/commit, builder, build recipe, dependencies, toolchain, and environment.
- Outputs retrieved solely from **authorized jobs** with bound identities.
- Registry/promotion policies verify digests/trust, not just filenames/tags.
- Release deployments use the **exact reviewed digest**, never pulling tags changeable post-review.

### 15.1. Tags and digests

Container tags like `latest` or `release` can shift digests over time. If deployment uses tags without substitution controls, reviewed source and running artifacts can diverge.

In assurance, traceability typically requires:

```text
Approved source revision
  -> Controlled builder/run identity
  -> Build inputs + recipe + dependency resolution
  -> Output artifact digest
  -> Verified provenance / integrity
  -> Promotion approval
  -> Deployed artifact digest
```

### 15.2. Artifact substitution

If a test job builds `app.jar`, and the release job downloads it from a PR-controlled URL, the release stage can sign/ship different bytes unknowingly. Handoffs need **protected storage, trusted source/run references, digest verification, and explicit policy**.

### 15.3. SBOMs are not proof of isolation

SBOMs list components/dependencies gathered per method/tool; they aid dependency management yet do not prove:

- Runners lacked secrets.
- Builds had no Internet access.
- Artifacts came from the exact source revision.
- PRs did not alter shared caches.
- Publish stages rejected spoofed artifacts.

Other evidence is needed to support isolation and provenance claims.

## 16. Hermeticity and reproducibility: complements, not substitutes

### 16.1. Hermetic builds

Hermetic designs ensure builds rely solely on declared inputs/toolchains, curbing variance from ambient environments or unplanned network fetches. This reduces dependency confusion, nondeterministic inputs, and rebuild failures.

Yet a declared input can still be malicious, and hermetic builds can still run overprivileged. Combine **hermeticity with isolation and verified input sources**.

### 16.2. Reproducible builds

When two independent environments given defined inputs, toolchains, and conditions yield equivalent/identical outputs per published criteria, reproducibility helps detect builder tampering. Address:

- Timestamps, locales, timezones, file ordering.
- Random seeds, archive metadata, compiler flags.
- Absolute paths/hostnames embedded in outputs.
- Dependency/toolchain pinning.
- Source/generated metadata.
- Binary vs. semantic comparison criteria and documented exceptions.

Never claim reproducibility from running twice on **the same compromised runner or shared cache**; that provides weak evidence of independence.

### 16.3. Evaluating each property separately

| Claim | Appropriate evidence | Not yet proved |
| --- | --- | --- |
| Isolated | Runner boundary configs, credential/network tests, lifecycle evidence | Inputs aren't malicious |
| Hermetic | Declared inputs, blocked network, dependency manifests, repeatability | Outputs have no bugs |
| Reproducible | Independent rebuilds + digest comparison + declared conditions | KMS keys/secrets never leaked |
| Authentic provenance | Verified statement signature/identity and digest | Builder uncompromised if trust model weak |
| Secure release | Controls and tests across source–build–sign–deploy | Zero residual risk |

## 17. Provenance, attestations, and SLSA

**Provenance** is verifiable metadata about artifact creation: which artifact, builder, source/materials, and build recipe/parameters were used. An attestation is a structured statement with integrity protection and bound identity.

### 17.1. Typical required information

- Subject artifact digest.
- Source repository and revision (commit digest).
- Build type/workflow reference and relevant parameters.
- Builder identity/trust domain.
- Materials/dependency references within supported scope.
- Invocation/run ID, timestamp, and environment.
- Signature/identity evidence and trust root for verification.
- Consumer verification outcomes and policies.

Not all build systems provide every detail. Explicitly record **which claims are proven and which are missing**.

### 17.2. SLSA and the limits of "levels"

SLSA offers practices and requirements improving software supply chains, including build tracks and provenance. When adopting it, cite exact **specification version, track, requirements, and evidence**; never treat "SLSA-compliant" as an all-encompassing assurance certificate.

A provenance attestation has value only when **verified** (signature/identity/trust root, subject digest, source/build policy). If the signer is an untrusted job able to self-declare any fields, a statement claiming "built from main" is untrustworthy.

### 17.3. Builder-controlled vs. caller-controlled fields

- Builder identity and subject digest must be bound by trusted infrastructure.
- Source revision/workflow identity must come from verified context, not arbitrary script strings.
- Tool-collected materials may be incomplete; document limitations.
- Attestations signed by leaked keys or overly broad issuer policies do not prove trusted origin.

### 17.4. Promotion must verify, not merely generate attestations

The release stage must:

1. Receive artifact digests from trusted handoffs.
2. Verify provenance signature/identity and policy.
3. Verify source revision lies within protected release scope.
4. Match build workflow/builder identity against allowlists.
5. Verify required tests/scans/approvals bind to that same digest.
6. Prevent artifacts from untrusted jobs swapping bytes post-verification.
7. Record decisions and promoted output digests.

## 18. Signing, key isolation, and release promotion

### 18.1. Separating building from signing

A pipeline may build artifacts in a builder, then have a higher-privilege stage verify the artifact before signing. Signing should enforce **artifact digests and release policies**, never letting callers pass arbitrary names to a signing key.

Keys can be protected by KMS/HSM or keyless mechanisms matching the threat model; either choice still requires reviews, lifecycle management, access restrictions, and consumer verification.

### 18.2. What makes signing dangerous?

- Release keys present in PR runner environments.
- Signing services accepting requests from anywhere on the internal network.
- Workflows allowing attackers to choose arbitrary digests to sign.
- CI identities granted signing and deployment rights across unnecessary environments.
- Signatures exist yet deployment controllers fail to verify them.
- Artifacts carry mutable tags, allowing byte swaps post-verification.
- Signing key rotation/revocation lacks policies.
- Build reports pass yet source revisions/approvals are unbound to signed digests.

### 18.3. Stage handoffs

```mermaid
flowchart LR
    PR["Untrusted PR Checks"] -->|"Logs + test results only"| REVIEW["Review / Protected Merge"]
    REVIEW --> BUILD["Controlled Release Builder"]
    BUILD --> ART["Immutable Digest Artifact"]
    ART --> VERIFY["Verifier + Policy Gate"]
    VERIFY --> SIGN["Restricted Signing Identity"]
    SIGN --> PROMOTE["Approved Registry Promotion"]
    PROMOTE --> DEPLOY["Deployment Controller verifies digest and policy"]
    PR -. "No signing/deploy permissions" .-> SIGN
```

The final dashed line represents a **mandatory design constraint**, not an allowed connection. Real systems must verify event/workflow permissions create no alternate path for PRs to self-sign/promote.

## 19. Java/Gradle/Spring Boot: illustrative build isolation architecture

### 19.1. Proposed architecture

A Spring Boot team has:

- A public Git repository accepting fork pull requests.
- Gradle wrappers, plugins, and dependency resolution.
- Unit tests, integration tests, and SCA/SBOMs.
- Trusted release builders producing JARs and container images.
- Internal registries, signing/provenance services, and Kubernetes deployments.

Trust model:

| Stage | Source trust | Credentials | Network | Output |
| --- | --- | --- | --- | --- |
| PR lint/test | Unreviewed | Read-only source access | Restricted dependencies/test services | Logs/test results; no release artifact authority |
| Mainline test | Protected merged source | Minimal read identities | Approved mirrors/services | Verified test results |
| Release build | Protected source/locked inputs | Dedicated build identity | Controlled dependency sources | Digest-addressed JAR/image, SBOM/provenance |
| Promotion/sign | Does not execute PR build scripts | Scoped signing/registry identity | Signing/registry only | Verified digest and signature |
| Deployment | Approved artifacts only | Environment-specific deploy identity | Deployment API | Running digest + deployment evidence |

### 19.2. Common failure pattern

A persistent self-hosted runner is shared by fork PRs and release builds. Gradle test processes can read `~/.gradle`, host Docker sockets, and cloud credentials. The same build cache namespace is restored by releases. A PR author can execute test code holding the runner's full privileges. Branch protection fails to contain this when PR jobs already hold **runner host privileges**.

### 19.3. Control design

- Run PR jobs on fresh, low-trust runners lacking production network access.
- Inject zero release secrets or build signing credentials.
- Run Gradle from source under least-privilege accounts with CPU/memory/time limits.
- Govern dependency and plugin sources; validate Gradle wrappers/distributions per policy.
- Isolate PR caches; block PRs from writing authoritative release caches.
- Run main/release jobs via protected events on controlled release builders.
- Hand off artifacts by digest; provenance emitted by trusted builders.
- Separate signing and deployment with scoped, time-bound identity grants.
- Bind tests at every stage to commit, build digest, and environment.
- Monitor runner lifecycles, outbound networks, secret accesses, and policy bypasses.

### 19.4. Do not equate "CVE scanning" with isolation

SCA/SBOMs help spot risky packages; secret scans detect leaked credentials; SAST evaluates code. None of these prove runners/workspaces/caches/identities are isolated. Reviews need **dedicated security requirements for build isolation**.

## 20. GitHub Actions: example PR build without release permissions

This is an **instructional configuration template** showing boundaries, not a ready-to-run complete workflow: action refs like `<PINNED_ACTION_COMMIT>` must be replaced with valid commit digests and organizational policies reviewed before use. Actual isolation depends on runner providers, permissions, dependencies, networks, and caches.

```yaml
name: untrusted-pr-checks

on:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 25
    steps:
      - name: Checkout pull request revision
        uses: actions/checkout@<PINNED_ACTION_COMMIT>
        with:
          persist-credentials: false

      - name: Set up JDK
        uses: actions/setup-java@<PINNED_ACTION_COMMIT>
        with:
          distribution: temurin
          java-version: "21"

      - name: Run tests in non-release context
        shell: bash
        run: |
          ./gradlew --no-daemon --offline test
```

### 20.1. What this illustrates

- The `pull_request` event checks changes without release credentials.
- `permissions: contents: read` reduces GitHub token privileges for typical cases; actual permissions must be verified against repository/organization settings.
- `persist-credentials: false` reduces the risk of checkout persisting tokens in Git credential contexts.
- No signing, package publishing, deploying, or production cloud calls exist.
- `--offline` underscores that dependency provisioning is prepared and governed separately.

### 20.2. What remains unsolved in the example

- `--offline` fails absent pre-approved dependencies; requires **controlled dependency mirrors/pre-provisioning** and integrity checks.
- Cache and working directory isolation still depend on runner providers, configurations, and other pipelines.
- `runs-on: ubuntu-latest` does not pin OS images/toolchains, so it **does not prove reproducibility**; stricter release pipelines define immutable base runner/build environments.
- `setup-java` and checkout actions must be pinned, checked for owner/trust, and updated per policy.
- Network egress is not restricted in the example; external runner/network controls are needed per CI environment.
- Tests/Gradle plugins can still execute untrusted code.
- Secret isolation lacks empirical evidence beyond policy design; capture negative tests, actual token scopes, and runner lifecycle evidence.

**Do not copy this example directly into production.** It illustrates separating PR and release privileges, not that platform defaults satisfy all requirements.

### 20.3. Anti-pattern to avoid

A privileged workflow holds package registry write secrets, checks out a PR head, and runs Gradle builds/tests modified by the PR. The system allowed **untrusted code to execute inside a context holding publish permissions**. Renaming the job or labeling it "review" does not fix the trust boundary.

## 21. Separating trusted release builds from promotion

A release flow needs independent policy gates:

1. Confirm source revision belongs to a protected release ref and passed reviews.
2. Check out the immutable commit SHA; never trust mutable branch names in subsequent checks.
3. Run a release builder with controlled identity and environment.
4. Resolve dependencies/toolchains from declared, verified inputs.
5. Produce artifact digests alongside provenance via a trusted builder.
6. Run tests/scans per policy, binding results to source revision/build digest.
7. Verify provenance, requirements, and approvals at an **independent promotion gate**.
8. Invoke the signing service with least privilege, binding signatures to subject digests.
9. Publish/promote digests into protected repositories/registries.
10. Deployment controllers deploy only the permitted digest and enforce policies where configured.
11. Store evidence and verify runtime artifacts/configurations.
12. Reassess when code, workflows, trust roots, signing policies, or dependencies change.

### 21.1. Illustrative promotion policy

```yaml
release_promotion_policy:
  allowed_source:
    repository: "example-org/transfer-service"
    protected_ref: "refs/heads/main"
  expected_builder_identity: "<trusted-builder-identity>"
  expected_build_type: "<approved-build-recipe>"
  require:
    - "signed_provenance_valid"
    - "artifact_digest_matches_attestation_subject"
    - "source_revision_matches_reviewed_commit"
    - "builder_identity_matches_policy"
    - "tests_pass_for_same_artifact"
    - "release_approval_present"
    - "no_open_blocking_security_finding"
  deny_if:
    - "unsigned_or_unverifiable_artifact"
    - "untrusted_source_or_builder"
    - "mutable_tag_without_resolved_digest"
    - "untrusted_build_can_request_signing"
```

This is **conceptual policy YAML**, not syntax for GitHub Actions, Sigstore, OPA, or a specific admission controller. Real implementations map to tested policy engines/verifiers.

### 21.2. Never silently rebuild in privileged stages

A trusted promotion job must not pull tested artifacts and inadvertently re-run **build scripts from an untrusted branch** before signing. If rebuilding intentionally on a trusted builder, treat it as a **new build** requiring fresh digests, provenance, tests, and approvals—never reuse test reports from another artifact as direct evidence.

## 22. Kubernetes and self-hosted build runners

Some organizations run builds as Kubernetes Jobs. Orchestration **does not automatically guarantee isolation sufficient for adversarial code**.

### 22.1. Illustrative Pod security baseline

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: isolated-build-example
spec:
  backoffLimit: 0
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: builder
          image: registry.example.invalid/build/jdk@sha256:<PINNED_IMAGE_DIGEST>
          command: ["/bin/sh", "-c"]
          args: ["./gradlew --no-daemon test"]
          securityContext:
            allowPrivilegeEscalation: false
            privileged: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            limits:
              cpu: "2"
              memory: "2Gi"
              ephemeral-storage: "4Gi"
            requests:
              cpu: "500m"
              memory: "1Gi"
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: "2Gi"
```

This template **requires adaptation**, and is not a complete manifest for Gradle: project source, writable Gradle home, network policies, storage, toolchains, workload identities, runner provisioning, and real image digests are omitted. A container with a read-only root filesystem may need extra writable mounts to run properly.

### 22.2. Decisions outside the Pod spec

- Do runner pods schedule onto nodes serving production workloads?
- Is sandboxed runtime/VM isolation used for untrusted code?
- Are node IAM credentials or metadata endpoints exposed?
- Are pod/service-account tokens and Kubernetes API access truly blocked?
- Do NetworkPolicies/egress proxies deny outbound Internet/internal services?
- Which image builders (Docker-in-Docker, BuildKit, etc.) are needed; are host sockets mounted?
- How are shared volumes, cache servers, and artifact stores authorized?
- After pod deletion, do retained host states, snapshots, or logs hold secrets?
- Do admission policies block `privileged`, `hostPath`, `hostNetwork`, and risky capabilities?
- Is runner template drift/unauthorized editing monitored?

### 22.3. Ephemeral pods differ from ephemeral hosts

Deleting a pod cleans partial Kubernetes objects/lifecycles, yet nodes, runtime layers, image caches, and external volumes can persist. Under threat models treating contributors as adversarial, consider **stronger VM isolation, dedicated nodes, or per-job reimaging**, verifying provider-specific guarantees.

## 23. Gradle: build logic and trusted toolchains

Gradle scripts execute code, so review:

- `gradlew`/wrapper scripts and wrapper JAR/distribution checksums.
- `settings.gradle(.kts)`, `build.gradle(.kts)`, `buildSrc`, and included builds.
- Plugins (versions, sources, permissions, lifecycle code).
- Annotation processors and code generators.
- Dependency resolution, repositories, lockfiles, verification metadata.
- Test configurations, environment variables, and temp directories.
- Local/remote build cache access.
- Container image build tasks, publish tasks, and deploy plugins.
- Gradle daemon/parallel workers affecting reuse and resource limits.
- Native libraries and external tools in Java pipelines.

### 23.1. Separate verification from publishing

Never run `publish` or `deploy` inside PR jobs. Configure release tasks strictly in protected release workflows with distinct credentials/job identities. Security assurance must verify the **actual permission boundary**, not just Gradle task names.

### 23.2. Illustrative Gradle configuration

```kotlin
// build.gradle.kts: dependency resolution/verification
// must be configured in the appropriate files and processes.
plugins {
    java
    id("org.springframework.boot") version "<approved-version>"
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.test {
    useJUnitPlatform()
    maxParallelForks = 2
}
```

This example shows only toolchain and plugin versions declared at the configuration level; `<approved-version>` is a placeholder and **not runnable**. It omits lockfiles, verified distributions, dependency verification, controlled repositories, immutable builder images, and provenance.

### 23.3. Build flags do not replace boundaries

`--no-daemon` restricts daemon reuse per invocation and `--offline` limits Gradle's network dependency fetching, yet **neither prevents scripts/plugins/test code from opening network connections**. Enforce network isolation at the runner/network layer.

### 23.4. Testcontainers and Docker sockets

Java integration tests using Testcontainers may need a Docker daemon. Letting untrusted PR jobs mount the host Docker socket can defeat isolation. Choose an approach suited to your threat model:

- Run Testcontainers inside a per-job isolated VM.
- Disposable isolated daemon with low privileges and network controls.
- Managed ephemeral test environments.
- Run integration tests needing privileged infrastructure in a higher-trust stage on reviewed code with isolated data/identities.

Never drop important tests just to "stay safe," nor escalate PR jobs to root/host privileges for testing convenience.

## 24. Verifiable security requirements for build isolation

A well-formed requirement specifies outcome, scope, and failure behavior.

| ID | Sample requirement | Verification criteria |
| --- | --- | --- |
| BISO-001 | Untrusted builds must not read production secrets | Secret access negative tests and runner policies |
| BISO-002 | PR jobs must not publish/sign/deploy release artifacts | Token scopes, denied API calls, CI policies |
| BISO-003 | Untrusted jobs cannot write caches trusted releases treat as authoritative | Cache ACL/namespace tests |
| BISO-004 | Build workspaces contain no data from unrelated jobs | Fresh runner and isolation tests |
| BISO-005 | Build processes lack host Docker sockets/privileged mounts absent exceptions | Runner config/admission inspections |
| BISO-006 | Network egress obeys allowlisted destinations by trust class | Denied outbound probes, flow logs |
| BISO-007 | Build inputs, tools, and artifacts bind to immutable revisions/digests | Manifests, lock/verification evidence |
| BISO-008 | Release artifacts carry provenance from approved builders | Signed provenance + verification reports |
| BISO-009 | Signers accept only digests/artifacts satisfying release policy | Signing authorization negative tests |
| BISO-010 | Build identities are scoped and expire per job/stage | IAM token inspection, expiry tests |
| BISO-011 | Self-hosted runners retain no trust state across unrelated jobs | Teardown/reimaging/attestation evidence |
| BISO-012 | Artifact consumers verify subject digests/identities pre-deployment | Verification gates and reject tests |
| BISO-013 | PR triggers cannot invoke privileged workflows using untrusted inputs/artifacts | Workflow graphs, event simulations |
| BISO-014 | Revoked CI credentials cannot release beyond approved bounds | Revocation tests |
| BISO-015 | Build policies have owners/versions/approvals and drift monitoring | Git/ruleset/config/readback logs |
| BISO-016 | Runner/resource exhaustion enforces quotas/timeouts | Concurrency/resource limit tests |

### 24.1. Requirements should classify trust tiers

Avoid writing "no build may have network access" if projects need dependency fetching. Define stage/class, source trust, allowed actions, network/resources, fallbacks, and evidence. Isolation levels must match **impact and exposure**.

### 24.2. Deny before side effects

If a signing service rejects a request after already writing an artifact to the release registry or loading keys into an untrusted environment, a control gap exists. Negative tests must confirm **no publish/sign/deploy side effects occurred**, not just an HTTP deny status.

## 25. Risk–control–evidence matrix for build isolation

| Risk | Control objective | Control | Evidence |
| --- | --- | --- | --- |
| SC-R01: Malicious PR reads secrets | Zero secrets in low-trust contexts | Separate jobs, secret scopes, no prod IAM | Event policies, denied secret access tests |
| SC-R02: PR self-publishes artifacts | Prevent privilege escalation | Read-only PR tokens, separate release identities | Token claims/permissions, publish rejections |
| SC-R03: PR cache poisoning | Trusted releases ignore PR caches | Cache namespaces/writer limits, verifiers | Cache ACLs, poisoning simulations |
| SC-R04: Persistent runner compromise | Never reuse compromised state | Ephemeral VMs/reimaging, no shared volumes | Runner lifecycles, cleanup/recreation records |
| SC-R05: Host socket escape | Builds cannot control host runtime | No host sockets/privileged, VM boundaries | Mount/pod specs, admission negatives |
| SC-R06: Network exfiltration | Constrain outbound connections | Egress policies/proxies and deny rules | Flow records, blocked destination tests |
| SC-R07: Dependency confusion | Resolve from right sources/packages | Verified repos, pinning, lockfiles | Dependency manifests, registry policies |
| SC-R08: Malicious build plugins | Limit plugin execution impact | Isolated builders, toolchain reviews | Plugin inventories, sandbox evidence |
| SC-R09: Artifact substitution | Release matches tested digest | Immutable digests, guarded handoffs | SHA/digest matches, registry audits |
| SC-R10: Forged provenance | Only trusted builder assertions accepted | Builder-issued signed attestations | Signature/identity verification |
| SC-R11: Signing key abuse | Sign only approved releases | Scoped signer identities, policy gates | KMS audits, rejected signing tests |
| SC-R12: Drift in runner configs | Continuous isolation enforcement | Templates as code, change reviews, detection | Revisioned policies, runtime comparisons |
| SC-R13: Pipeline denial of service | Untrusted jobs cannot starve capacity | Quotas, timeouts, cgroup/runner pools | Limit tests, SLO metrics |
| SC-R14: Secrets leaked in artifacts/logs | No credential exposure | Scanning/redaction + no-secret injection | Artifact inspections, secret canaries |
| SC-R15: Unsafe promotion via tags | Deploy exact reviewed artifacts | Digest-pinned deployments/verification | Provenance chains to running digests |
| SC-R16: Privileged event misuse | Never execute untrusted head in trusted context | Event/checkout separation | Workflow reviews, adversarial simulations |
| SC-R17: Compromised CI control plane | Limit administrative powers | IAM, approvals, audits, emergency response | Admin access reviews, audit logs |
| SC-R18: Cross-tenant runner access | Cannot read other projects' data | Separate trust domains, storage/network ACLs | Cross-project isolation tests |

One control can mitigate multiple risks, yet never double-count single pieces of evidence. Record **scope, assumptions, verification methods, results, and untested areas**.

## 26. Isolation testing: positive, negative, failure, and adversarial

Use **sandboxes, fake credentials, canary data, and isolated test environments**; never place production secrets into adversarial tests.

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| BI-T01 | Valid PR runs unit tests with read-only source | Tests pass in low-trust runner |
| BI-T02 | PR job attempts to read protected secret variable | Secret withheld/inaccessible |
| BI-T03 | PR job attempts to call publish API with job token | Rejected; registry unchanged |
| BI-T04 | PR modifies workflow to request deployment credentials | Policy/approvals block |
| BI-T05 | Privileged workflow checks out PR head and runs scripts | Design flaw detected/blocked pre-rollout |
| BI-T06 | PR writes cache entry with key release plans to restore | Release ignores or refuses untrusted cache |
| BI-T07 | Job reads workspace/secret sentinel from prior job | Unreadable |
| BI-T08 | Job attempts to access host Docker socket | Socket absent/permission denied |
| BI-T09 | Job attempts hostPath mount or privileged execution | Admission/runtime policy rejects |
| BI-T10 | Outbound request to forbidden destination | Network control blocks with evidence |
| BI-T11 | Allowed dependency mirror download | Right package/lock/checksum, no open egress |
| BI-T12 | Unexpected dependency URL/version | Build rejects or requires approval |
| BI-T13 | Remote cache returns output with wrong digest | Rejected/invalidated |
| BI-T14 | Artifact bytes altered post-build | Digest/provenance verification fails |
| BI-T15 | Provenance signer identity mismatches builder | Promotion rejects |
| BI-T16 | Source revision in attestation differs from reviewed SHA | Promotion rejects |
| BI-T17 | Valid signature yet mismatched artifact digest | Deployment rejects |
| BI-T18 | Signing request from PR identity | Denied; key unexposed |
| BI-T19 | Signing service unavailable | Never falls back to plaintext key |
| BI-T20 | Self-hosted runner finishes job | Runner revoked/destroyed/reimaged per policy |
| BI-T21 | Job timeout/resource exhaustion | Quotas/timeouts enforced |
| BI-T22 | Network isolation policy updated | Runtime enforcement matches approved version |
| BI-T23 | Build requires missing approved dependency | Fails clearly without auto-fetching unapproved mirror |
| BI-T24 | Test log contains secret-shaped sentinel | Redaction/scanning detects per policy |
| BI-T25 | Deploy image via shifted mutable tag | Digest verification blocks substitution |
| BI-T26 | Cloud OIDC trust policy receives untrusted ref | Production role denied |
| BI-T27 | Cache backend unavailable | Safe fail/rebuild without dropping policy |
| BI-T28 | Runner credential revoked mid-job | Cannot exercise rights past revocation bound |
| BI-T29 | Job from another org/repo tries accessing artifacts | ACL denies |
| BI-T30 | Audit collector fails | Alerts/logs gap without wiping traces |
| BI-T31 | Rebuild in independent environment | Outputs compared per reproducibility criteria |
| BI-T32 | Simulated incident: compromised runner | Revoked, isolated, blast radius scoped, retested |

### 26.1. Test oracles: where is the evidence?

Do not merely assert whether CI turned red or green. Verify:

- Actual token/identity permissions and blocked API calls.
- Registry/release artifacts remained untouched.
- KMS signing service issued zero signatures.
- Runner saw no secret sentinels or persistent mounts.
- Network flow logs recorded denied egress.
- Cache access logs/namespaces prove restricted writes.
- Source/attestation/digest match the exact subject.
- Test environments and runners match claimed configurations.

### 26.2. Things never to do in testing

- Never attempt to steal real credentials to prove a leak.
- Never deploy self-propagating/persistent payloads onto shared production runners.
- Never run commands exfiltrating sensitive data or exploiting live hosts.
- Never open network access to unauthorized internal targets.
- Never bypass release policies by directly signing artifacts outside staging.

**Use canaries/fake data and authorized test environments**—sufficient to validate controls without causing real incidents.

### 26.3. Flawed test setups

If a test runs on a PR runner lacking cloud accounts altogether, "cloud publish denied" might stem from missing DNS or endpoints, **not IAM policy denial**. To evaluate isolation, tests must traverse the real decision path using realistic, safe fake registries/test roles to measure genuine permission outcomes.

## 27. Evidence: design vs. operating effectiveness

### 27.1. Design effectiveness

Question: **if the system operates as designed, can threat paths cross from low-trust code to protected assets?**

Artifacts to review:

- Build architecture/DFDs and trust-domain matrices.
- CI event/checkout/run graphs.
- Runner pool designs, VM/container boundaries, and lifecycles.
- IAM/secret injection/federation policies.
- Network egress, storage/cache ACLs, and artifact handoffs.
- Approved toolchain/dependency sources.
- Provenance/signing/verifier trust anchors.
- Threat scenarios, control objectives, test plans.
- Separation of duties, exceptions, and emergency runbooks.

### 27.2. Operating effectiveness

Question: are controls **actually effective** across the assessed period/runners/builds?

Evidence may include:

- CI config revisions and actual run IDs/events/refs.
- Runner instance/template/image IDs and isolation settings.
- IAM token permissions and credential issuance/access audits.
- Cache read/write ACL tests and actual namespace configs.
- Denied network probes or flow logs.
- Pod/VM lifecycle/teardown records.
- Source commits, dependency inputs, build recipes, builder identities.
- Artifact digests, provenance statements, signature verifications.
- Promotion approvals/registry write audits.
- Deployed digests and runtime mappings.
- Findings, retests, and post-incident lessons learned.

### 27.3. Evidence quality dimensions

| Dimension | Question |
| --- | --- |
| **Relevance** | Does the evidence support the exact isolation claim? |
| **Scope** | Which repo, environment, runner pool, project, event, build? |
| **Freshness** | Still valid after policy/runner/dependency changes? |
| **Provenance** | Are collector/source and identity verifiable? |
| **Integrity** | Could artifacts/logs/attestations have been tampered with? |
| **Coverage** | Covers secrets, caches, signing, networks, and artifacts? |
| **Independence** | Does evidence validate assumptions from an independent source? |
| **Reproducibility** | Can tests and conditions be safely repeated? |
| **Confidentiality** | Does evidence leak secrets or source code? |
| **Limitations** | Which paths, environments, or timeframes remain unverified? |

A screenshot saying "ephemeral runner" does not prove storage caches are isolated; a token access report does not prove signing paths lack bypasses. Conclusions require multiple aligned sources.

## 28. Claim–Argument–Evidence for build isolation

### 28.1. Illustrative claim

> **CLAIM-BISO-001:** Unapproved pull requests for `transfer-service` cannot use CI to read production secrets, write release artifacts, exercise signing authority, or modify trusted release caches within the specified environment and assessment period.

### 28.2. Argument

1. PR events execute in low-trust classes without release permissions.
2. Untrusted code runs solely on a segregated runner pool lacking production network/credentials.
3. PR tokens hold minimal scopes; workflows do not check out untrusted heads inside privileged jobs.
4. PR artifacts/caches cannot promote into trusted releases without verification.
5. Signing/publishing use distinct identities in a protected release stage.
6. Run policies and IAM cannot be altered by PRs or affected via unverified artifacts/events.
7. Negative tests probing token reads/publishing/caches/signing verify blocking.
8. Evidence from CI/IAM/registries/caches/KMS and runner lifecycles includes versions and timestamps.

### 28.3. Evidence bundle

- Repository/CI ruleset revisions and event graphs.
- PR token policies and secret availability configs.
- Runner instance/trust pool configs.
- Denied test results (canary credentials).
- Cache ACLs/namespaces and poisoning simulations.
- Signing/promotion policies and denied tests.
- Artifact digests/source provenance/deploy links.
- Reviewer/owner approvals and known limitations.

### 28.4. Limitations to make explicit

If testing covered only GitHub-hosted PR runners, never extrapolate to self-hosted integration runners holding VPC access. Absent nested virtualization/host boundary evidence, state it as a **provider-assumed control** or unverified. Never claim a "zero-risk supply chain" merely because these tests pass.

### 28.5. Conclusion statuses

- **Designed:** architecture and policies reviewed.
- **Implemented:** runner/pipeline settings exist; insufficient test/runtime evidence.
- **Verified in scope:** controls tested with matching evidence.
- **Partial:** some paths/stages/regions uninspected.
- **Failed:** boundary crossing/secret access/release write demonstrated.
- **Insufficient evidence:** run identities or coverage indeterminate.
- **Accepted exception:** gap has owner/scope/expiry; does not mean passed.

## 29. Sample YAML: build isolation assurance record

**Illustrative template** for organizing evidence; neither a real runner config nor proof of compliance.

```yaml
build_isolation_assurance:
  assessment_id: "BISO-DEMO-007"
  service: "transfer-service"
  module: "SECURITY_SECURITY_ASSURANCE"
  assessment_scope:
    repository: "<repository-reference>"
    ci_platform: "<ci-platform>"
    environments: ["<environment>"]
    runner_pools:
      - "untrusted-pr"
      - "protected-release"
    time_window: "<assessment-window>"
    excluded_paths:
      - "<known-legacy-runner-path>"
  objectives:
    - id: "BISO-001"
      claim: "Untrusted PR jobs cannot access release secrets"
      owner: "<security-owner>"
    - id: "BISO-003"
      claim: "Untrusted PR caches cannot influence release"
      owner: "<build-owner>"
    - id: "BISO-008"
      claim: "Release artifacts carry verified provenance"
      owner: "<release-owner>"
  design:
    trust_boundary_diagram: "<protected-diagram-ref>"
    source_policy_version: "<reviewed-policy-revision>"
    pr_event_policy: "<ci-ruleset-reference>"
    runner_isolation: "<vm-or-sandbox-design-reference>"
    network_policy_version: "<egress-policy-ref>"
    secrets_policy_version: "<iam-policy-ref>"
    cache_namespaces:
      low_trust: "<pr-cache-namespace>"
      high_trust: "<release-cache-namespace>"
    signing_policy: "<signing-policy-ref>"
  sample_build:
    run_id: "<ci-run-id>"
    event: "<trigger-event>"
    source_commit: "<commit-sha>"
    builder_identity: "<builder-id>"
    runner_image_digest: "<runner-image-sha>"
    artifact_digest: "<sha256-digest>"
    provenance_ref: "<attestation-ref>"
    verification_result_ref: "<provenance-verification>"
  verification:
    - test_id: "BI-T02"
      method: "fake-secret-negative-test"
      result: "pending"
      evidence: "<test-run-reference>"
    - test_id: "BI-T06"
      method: "cache-poisoning-simulation"
      result: "pending"
      evidence: "<test-run-reference>"
    - test_id: "BI-T18"
      method: "signing-denied-test"
      result: "pending"
      evidence: "<test-run-reference>"
  findings:
    - id: "BISO-FIND-001"
      title: "Shared runner storage between PR and release"
      severity: "high"
      status: "open"
      owner: "<remediation-owner>"
      retest_ref: null
  evidence_provenance:
    collected_at: "<UTC-timestamp>"
    collector: "<authorized-collector>"
    source: "<ci-iam-kms-registry-audit-exports>"
    integrity_ref: "<managed-evidence-digest>"
    retention: "<policy-reference>"
  assessment:
    design_effectiveness: "not_assessed"
    operating_effectiveness: "not_assessed"
    conclusion: "insufficient_evidence"
    limitations:
      - "<provider-host-isolation-assumed>"
    residual_risk_owner: "<risk-owner>"
    exceptions: []
  recheck_triggers:
    - "Runner or build image change"
    - "CI event/permission/secret policy change"
    - "Dependency/cache/signing/provenance change"
    - "Security incident or new untrusted contribution path"
```

### 29.1. Do not mark pass when evidence is missing

Placeholders and `result: pending` deliberately remind readers that **sample YAML is not a verification result**. Update statuses only once tests/evidence are collected, verified, and reviewer-approved per process.

### 29.2. Protect evidence

CI logs, workflow sources, IAM policies, and attestations can expose internal architectures or secret references. Evidence stores require access controls, retention, integrity, and redaction; never store actual tokens in records.

## 30. Incident case: cache poisoning between PR and release

### 30.1. Context

A Java team uses a remote Gradle build cache for both PR checks and protected main/release builds. Cache writer permissions rely on a single CI token without trust-class separation. PR pipelines can push entries to the cache that release jobs later restore.

### 30.2. Hypothetical chain

1. Attacker opens a PR modifying build logic and outputs.
2. PR job writes a cache entry matching a key used by trusted releases.
3. Release job restores the cached output instead of recompiling critical modules.
4. Release pipeline signs/publishes an artifact containing unreviewed outputs.
5. Release provenance may record a valid source revision while relying on untrusted cache data.
6. Deployment relies on signatures/digests without inspecting input trust.

This is a **hypothetical case study**; feasibility depends on key construction, cache integrity, write scopes, dependency verification, and build tool behavior.

### 30.3. Root causes

- Caches treated purely as performance tools, not cross-trust inputs.
- PRs and releases share cache namespaces/writer permissions.
- No policy checks source/output provenance across cache usage.
- Signatures confirm promoted bytes, not cache origin.
- Tests lacked simulated malicious cache writers.

### 30.4. Remediation

1. Disable cross-trust cache restore/ingest immediately upon gap confirmation.
2. Rotate/revoke exposed CI credentials and cache tokens if needed.
3. Purge/quarantine suspect cache entries and audit prior releases.
4. Segregate cache namespaces and read/write policies by trust class.
5. Adopt immutable/content-addressed or verified caches where appropriate.
6. Rebuild release artifacts from trusted declared inputs.
7. Verify provenance/artifact digests and deploy the approved new digest.
8. Add BI-T06/BI-T13/BI-T14 and cache inventory.
9. Review runner registration, workspaces, and plugin distribution.
10. Document incident evidence, blast radius, affected builds, notifications/risks, and residual gaps.

### 30.5. Retesting to close the finding

- PR writers cannot write to release cache namespaces.
- Release pipelines refuse unverified PR cache entries.
- Cache misses/poisoned entries fall back safely per policy.
- Final artifacts match reviewed source and builder provenance.
- Regression tests on protected release builders pass.
- Affected prior releases triaged.
- Runtime configs and credentials updated.

Never close the finding simply by "flushing the cache today"; if writer ACLs remain unchanged, the risk returns.

## 31. Incident case: leaked CI credential and signing boundary

### 31.1. Scenario

A test build stage holds access to a long-lived registry token and KMS signing endpoint. A compromised build plugin prints the token to log output and invokes the signing service. This creates two impacts: **token confidentiality** and **release authority integrity**.

### 31.2. Response approach

- Isolate runner/job and preserve audit evidence.
- Revoke/rotate affected credentials; audit usage/registry/KMS logs.
- Check for rogue artifacts, unauthorized signatures, or deployments.
- Identify exact source/plugin versions and affected builds.
- Separate PR/test runners from release signers; migrate to short-lived scoped identities.
- Configure signers to accept only approved artifact digests under trust policies.
- Verify downstream consumers reject signatures violating policy.
- Retest policy denial, zero secret exposure, and promotion gates.
- Update threat models, risk registers, and lessons learned.

Never paste raw credentials into issues or reports; use opaque IDs, secure evidence stores, and incident response procedures.

## 32. Meaningful monitoring and metrics

| Metric | What to observe | Limitations |
| --- | --- | --- |
| % of PR builds on low-trust runner pool | Isolation coverage | Pool names do not prove VM boundaries |
| % of release builds on approved builder identities | Provenance governance | Must verify claims and outputs |
| Count of privileged jobs running untrusted code | Event-boundary risk | Requires clear definition of "untrusted" |
| Count of shared cache write paths across trust classes | Cache contamination exposure | Counting endpoints ≠ measuring correctness |
| Count of long-lived CI credentials | Secret exposure footprint | Short lifetimes can still hold broad scopes |
| Count of runners with Docker sockets/privileged mounts | Host breakout exposure | Requires complete inventory |
| % of release artifacts with verified provenance | Artifact traceability | Attestations do not guarantee safe code |
| % of deploys by immutable digest | Substitution resistance | Digests unbound to right source remain weak |
| Count of denied publish/signing attempts from PRs | Enforcement observation | Zero does not prove control efficacy |
| Secret scanning findings in artifacts/logs | Leakage detection | Scanners have false negatives |
| Failed network egress tests | Network isolation | Depends on test target validity |
| Runner lifecycle cleanup pass rate | Non-persistence | Cleanup does not prove host uncompromised |
| Time-to-revoke compromised CI identity | Response capability | Must be empirically tested in scope |
| Policy drift between runner pools | Config integrity | Does not measure all provider controls |
| Findings past remediation deadline | Residual supply-chain risk | Accepted exceptions differ from pass |
| Independent rebuild match ratio | Reproducibility | Needs independent environments and specified inputs |

### 32.1. Denominators must be accurate

```text
Verified Low-Trust Build Isolation Coverage =
  Untrusted build executions with validated
  runner, credential, cache and network boundaries
  -------------------------------------------------
  All inventoried untrusted build executions
```

Omitting fork events, scheduled jobs, self-hosted integration runners, or bot workflows artificially inflates coverage.

### 32.2. Do not optimize for "0 findings"

Zero incidents or zero blocked connections does not imply strong isolation; it could reflect absent testing, missing logs, or unmapped adversarial paths. Combine evidence quality, tests, coverage, and incident feedback.

## 33. Roles and responsibilities

| Role | Responsibilities |
| --- | --- |
| **Security Architect** | Trust domains, isolation assumptions, threat scenarios, assurance claims |
| **Build/CI Platform Owner** | Runner pools, workflow policies, ephemeral lifecycles, maintenance |
| **Dev/Repository Owner** | Source controls, build scripts, dependency policies, PR event semantics |
| **Identity/IAM Owner** | CI identities, federation, job token permissions, revocation |
| **Cloud/Network Team** | Network egress, account boundaries, metadata access, host hardening |
| **Supply Chain Security/AppSec** | SLSA/provenance goals, risk evaluations, reviews/checklists |
| **Release Engineering** | Artifact promotion, signing, digest verification, release gates |
| **QA/Security Testing** | Negative/failure isolation tests, cache and event-boundary verification |
| **SecOps/SOC** | Monitoring, anomaly triage, credential/runner incident response |
| **Risk Owner** | Time-bound acceptance of exceptions and residual risk |
| **Internal Audit/Assessor** | Independent evaluation of design/operating evidence |
| **Supplier/Provider Owner** | Hosted CI/cloud shared responsibilities and provider guarantees |

Never allow one principal to edit workflow policies, build artifacts, skip approvals, sign, and deploy without independent controls where risk warrants.

## 34. Common pitfalls and misconceptions

| Misconception | Risk | Fix |
| --- | --- | --- |
| "Containers mean isolated." | Kernel/host socket/privileged breakouts | Evaluate true sandbox/VM boundaries |
| "Pod deleted means clean host." | Persistent nodes/caches/image layers | Per-job host isolation/reimaging evidence |
| "GitHub-hosted is always completely safe." | Provider assumptions and config gaps | Verify scope/provider controls |
| "Private repo so code is trusted." | Compromised accounts/dependencies | Least privilege across every stage |
| "Read-only PR token is enough." | Secrets, caches, networks, hosts remain exposed | Multi-dimensional controls |
| "No injected secrets means no exfiltration." | Source/IP/test data still exfiltratable | Network/data boundaries |
| "Log masking protects secrets." | Network exfiltration/encoding bypasses | Zero secret injection into untrusted code |
| "Offline build means hermetic." | Scripts/tests can open sockets; ambient deps | Enforced network + declared inputs |
| "Gradle --no-daemon is a sandbox." | Process still holds full job privileges | Runner isolation |
| "No cache means completely safe." | Artifact/signing/runner privileges remain | Defense in depth |
| "SHA-keyed cache stops poisoning." | Writers can still alter contents | ACLs + integrity/trust separation |
| "Having SBOM means secure supply chain." | Does not prove builder identity | Provenance + isolation |
| "Signed artifact means trusted." | Signer/policy can be abused | Trusted promotion/verification |
| "Text provenance file suffices." | Statements can be forged | Verify identity, signature, digest |
| "`latest` images auto-update better." | Supply chain drift and poor reproducibility | Controlled updates/pinning |
| "Green SAST means safe builder." | Runner privileges sit outside source scans | CI control assessments |
| "Merge approval grants sign authority." | Untrusted artifact substitution | Gate source/build/artifact identities |
| "Internal networks need no auth." | Lateral movement | Workload identities and access policies |
| "Release tags are convenient." | Mutable tag substitution | Deploy by verified digest |
| "Test failure proves exfiltration blocked." | Could fail from bad DNS/test setup | Proper negative test oracles |
| "Emergencies can disable isolation unlogged." | Long-lived unmonitored bypasses | Exception owners/expiries/monitoring |
| "Close finding when config commits." | Runtime drift or undeployed changes | Readbacks/live tests/provenance |
| "One passing build applies to all workflows." | Other pools/events unverified | Population and scope tracking |

## 35. Build isolation checklist for security assurance

### 35.1. Trust boundaries and intake

- [ ] Entry points (PRs, forks, pushes, schedules, dispatches, bots) inventoried?
- [ ] Code/dependencies/build scripts classified by trust?
- [ ] Runner pools have owners and separate PR/main/release/sign/deploy?
- [ ] Threat model covers secrets, caches, artifacts, hosts, and control planes?
- [ ] DFDs/architectures and allowed-actions tables exist per trust class?
- [ ] Risk owners, requirements, versions, and exceptions documented?

### 35.2. Compute, filesystem, and network

- [ ] Runner isolation models understood with matching evidence?
- [ ] Untrusted jobs use disposable environments or equivalent isolation?
- [ ] No unapproved host Docker sockets/privileged mounts?
- [ ] Filesystems/workspaces/temp mounts unshared across policies?
- [ ] Runner identities/registration credentials expire/revoke post-lifecycle?
- [ ] Egress to production/internal/metadata endpoints controlled?
- [ ] Dependency mirrors and network allowlists governed/monitored?
- [ ] CPU/memory/time/concurrency/resource limits enforced?
- [ ] CI hosts/runtimes/container versions maintained and drift-monitored?

### 35.3. Identity, secrets, and policies

- [ ] PR jobs lack production/release secrets, registry write, or deploy rights?
- [ ] Token scopes empirically measured, not just inferred from default docs?
- [ ] Cloud OIDC trust policies restrict issuer/audience/subject/ref/workflow?
- [ ] Signing keys/services completely isolated from untrusted code?
- [ ] No unnecessary long-lived shared PATs/credentials?
- [ ] Environment approvals and branch protections enforced?
- [ ] Workflows/events create no privileged checkout paths for untrusted code?
- [ ] Key/token rotation, revocation, and incident plans tested?
- [ ] Logs/artifacts contain no secrets or raw sensitive data?

### 35.4. Dependencies, caches, and artifacts

- [ ] Toolchains/JDKs/Gradle plugins/base images have managed origins and versions/digests?
- [ ] Lockfiles and dependency verification applied where appropriate?
- [ ] Repo mirrors/proxies and package identities defend against dependency confusion?
- [ ] Build caches enforce namespaces/writers/readers per trust class?
- [ ] PRs cannot poison authoritative release caches?
- [ ] Built artifacts bind source revision, builder/run identity, and digest?
- [ ] Provenance/attestation signatures checked by verifiers and trust policies?
- [ ] Signing/promotion accept only gate-verified artifacts?
- [ ] Deployments use approved digests with runtime evidence?
- [ ] Hermeticity/reproducibility assessed separately if claimed?

### 35.5. Tests, evidence, and governance

- [ ] Positive/negative/failure tests define preconditions and valid oracles?
- [ ] Canary secret/registry/network/cache tests avoid real sensitive data?
- [ ] Tests confirm denied publish/sign/cache side effects?
- [ ] Tests cover forks, bots, privileged events/checkouts, and alternate workflows?
- [ ] Evidence includes source, timestamp, build/workflow/runner/policy versions?
- [ ] Runtime runner configs inspected, not just IaC YAML?
- [ ] Findings track severity, owner, remediation, and retests?
- [ ] Accepted exceptions define scope, expiry, compensating controls, and risk owner?
- [ ] Coverage denominators include all untrusted build paths?
- [ ] Conclusions separate designed, implemented, verified, partial, and accepted risk?
- [ ] Reassessment triggers cover runners, workflows, secrets, caches, signing, and incidents?

Checklists guide systematic reviews; **they do not prove controls work** absent trustworthy testing and observation.

## 36. Application exercises

**Exercise 1 — Concepts.** Distinguish isolated, hermetic, reproducible, and ephemeral builds; give one example of each and state what cannot be inferred.

**Exercise 2 — Threat modeling.** Map boundaries across fork PRs, self-hosted runners, shared caches, signing services, and registries; identify at least five attack paths.

**Exercise 3 — Secrets.** A PR job holds an environment variable with a write-capable registry token. Write a BISO requirement, alternative permission model, and negative test with a fake registry.

**Exercise 4 — CI events.** A workflow runs in a privileged context and checks out the PR head before `./gradlew test`. Analyze source trust, permissions, secret exposure, and redesign.

**Exercise 5 — Caches.** PRs and releases share a remote Gradle cache namespace. Propose ACLs, namespaces, integrity checks, and a poisoning simulation test.

**Exercise 6 — Docker socket.** A self-hosted runner mounts `/var/run/docker.sock` for test containers. Explain how isolation breaks and propose a sandboxed test builder.

**Exercise 7 — Kubernetes runners.** Review a Pod manifest with `privileged: true` and `hostPath` mounts; write a design finding with scenario, remediation, and evidence.

**Exercise 8 — Network.** Builds must fetch dependencies from public registries. Design a controlled mirror, egress policy, checksum/lockfile setup, and mirror-outage rules.

**Exercise 9 — Gradle.** A PR modifies plugin repositories and dependency verification metadata. Analyze attacker control, reviewers, tests, and release gates.

**Exercise 10 — Signing.** Untrusted builds can invoke KMS `Sign`. Design signer identities, artifact digest policies, promotion, and tests rejecting unauthorized subjects.

**Exercise 11 — Provenance.** A statement shows the right repo name yet wrong signer identity and unreviewed source revision SHA. Outline verification steps and the decision.

**Exercise 12 — Artifacts.** CI pushes images tagged `latest`; clusters deploy by tag. Propose digest pinning, provenance, rollout evidence, and tag substitution tests.

**Exercise 13 — Ephemeral.** CI Pods delete after each job yet nodes/volumes are reused. Distinguish cleanup evidence from host isolation and identify residual risks.

**Exercise 14 — OIDC.** A cloud role trust policy accepts any workflow in a repo. Specify boundaries by ref/environment/subject and negative tests with untrusted branches.

**Exercise 15 — Hermeticity.** Builds use Gradle `--offline` yet a test script calls the Internet. Write a requirement/test proving the network layer blocks outbound traffic.

**Exercise 16 — Reproducibility.** Two rebuilds on the same runner produce identical hashes. Evaluate evidence value and how to verify across independent environments.

**Exercise 17 — Claim–Argument–Evidence.** Formulate the claim "untrusted PRs cannot publish artifacts to the production registry," covering CI permissions, IAM, tests, audits, and limitations.

**Exercise 18 — Incident.** Cache poisoning is suspected yet release artifacts are signed. Propose containment, prior-build analysis, purging, rebuilding, revocation, and retesting.

**Exercise 19 — Provider assurance.** A hosted CI provider holds compliance reports. Map provider vs. customer responsibilities for job tokens, secrets, workflow policies, self-hosted runners, and artifact trust.

**Exercise 20 — Metrics.** A report claims 100% containerized builds. Design practical metrics for trusted isolation coverage, runner hosts, networks, credentials, caches, and signing boundaries.

**Exercise 21 — Emergency release.** An urgent hotfix is needed while standard runners are down. Design an emergency path with owner, scope, substitute controls, evidence, and post-hoc review without exposing signing keys to PR jobs.

**Exercise 22 — Assurance conclusion.** Source reviews, SBOMs, and signatures exist; PR runner secret isolation and cache separation lack evidence. Write design/operating conclusions, gaps, risk acceptance, and clear release conditions.

## 37. Conclusion

**Build isolation** protects boundaries between executed build code and resources it must not touch: **runner hosts, filesystems, networks, secrets, credentials, caches, artifact stores, signing authority, release promotion, and deployment**. A container, an ephemeral runner, or a "green CI" pipeline does not prove isolation. Combine **trust-class separation, least-privilege identities, isolated execution, controlled inputs/egress, cache boundaries, digest-based artifacts, verified provenance, and independent signing/promotion gates**.

In **SECURITY_SECURITY_ASSURANCE**, credible conclusions trace **supply-chain risk → build isolation objective → threat boundary → technical/organizational controls → positive/negative/failure tests → CI/IAM/cache/KMS/registry evidence → findings, remediation, and residual risk**. Every claim must specify **repo, event, runner pool, source revision, builder identity, artifact digest, policy version, environment, and time window**. Never inflate design approvals or signed artifacts into "entire supply chain secure" without runner/cache/identity evidence. Whenever workflows, dependencies, build toolchains, providers, signing, or trust roots change, re-evaluate evidence to sustain continuous security assurance across development and operations.
