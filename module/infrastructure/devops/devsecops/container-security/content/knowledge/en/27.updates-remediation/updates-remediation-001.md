# Rebuilding Images to Deliver Patches into the Runtime Environment

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Container security across image design, build, distribution, vulnerability scanning, SBOM, registry, Linux privilege restriction, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Updates and Remediation.  
> **Main topic:** Turning a **patch from a dependency or base image source** into a **newly verified image**, delivering that exact image to traffic-serving Pods, and preserving sufficient evidence to confirm successful remediation.  
> **Illustrative environment:** CI/CD pipeline with simulated registry `registry.example.invalid`, application `orders-api`, namespaces `patch-lab`, `staging`, and `production`, and Kubernetes Linux node pools. All digests like `sha256:<valid-digest>` and `example.invalid` addresses are placeholders, **not real artifacts**. Only run mutating commands in an authorized sandbox. Do not delete images, restart nodes, modify production Pods, push registry changes, or grant elevated privileges without change approval.

## 1. Opening scenario: image fixed, yet Pods still carry the CVE

The security team reports a critical CVE in the OpenSSL package of the `orders-api:1.8` image. A developer updates the Dockerfile to use a base image containing the patched package version, CI builds successfully, and pushes `orders-api:1.8-fixed`. The scanner dashboard turns green.

Three days later, inspecting workloads serving live traffic shows several Pods are still running the old image. Why?

- The production Deployment still references `orders-api:1.8`, not the new image.
- Other workloads such as CronJobs and StatefulSets still use the old image in their Pod templates.
- Tag `1.8` in the registry was overwritten, but running Pods do not automatically swap images when a tag changes.
- A node cached the old digest; Pods that have not been recreated retain the old process.
- Canary was deployed using the new digest, but the subsequent Deployment rollout stalled due to readiness failures and no one received the alert.
- The cluster has arm64 nodes; the new multi-architecture image index only patched the amd64 variant.
- The scanner report only analyzed the new artifact in the registry and did not verify `status.containerStatuses[*].imageID` of actual Pods.

**Core lesson:** Editing a Dockerfile, rebuilding an image, or changing a tag does not automatically put a patch into a running process. Closing remediation requires verifying the chain **root cause → source/dependency change → artifact build → verification → deployment → actual Pods → healthy behavior → evidence**.

### 1.1. Guiding questions

1. Which image layer, library, OS, and package contains the vulnerability?
2. Does the new base image actually contain the patched version?
3. Does rebuilding from old source automatically pull in the patch?
4. Can you pin an old digest in a Dockerfile and still "apt upgrade"?
5. What different questions do Trivy/Grype/SBOM/VEX/provenance answer?
6. Why does pushing a new tag not update running Pods?
7. How do you know the image running on each node/architecture is the exact artifact that was scanned/signed?
8. If the patch causes the application to crash, does a rollback restore the CVE? How should that be handled?
9. What must be done with CronJobs, old ReplicaSets, init/sidecar containers, and the image cache?
10. What conditions are sufficient to close a remediation ticket, and when must a time-bound exception be opened?

## 2. Learning objectives

After this lesson, learners can:

- Distinguish patch types across OS user-space, application libraries, language runtimes, base images, and host components.
- Design an inventory from CVE/package/distro to image digests, workload owners, and actual Pods.
- Interpret scanner results considering fixed versions, distro advisories, architecture, severity, exploitability, and false positives.
- Explain mutable tags, immutable digests, and the difference between an OCI index and a platform manifest.
- Write multi-stage Dockerfiles with approved base digests, non-root users, and controlled dependency installation.
- Design rebuild pipelines using source revisions, dependency locks, trusted bases, and protected builders.
- Generate SBOMs, scan final images, verify signatures/provenance, review exceptions/VEX, and store evidence.
- Understand build cache, lockfiles, mirrors, timestamps, and conditions affecting reproducibility.
- Deploy Kubernetes Deployments/Jobs/CronJobs/StatefulSets using new image digests via canary or rolling updates.
- Explain `imagePullPolicy`, Pod template hash, ReplicaSet rollouts, readiness, startup/liveness probes, and PDBs.
- Verify with read-only commands that all Pods/containers (including init/sidecars where applicable) run the right digest.
- Plan rollouts, monitor error budgets, perform safe rollbacks, and revoke faulty artifacts.
- Distinguish patching application images from patching node kernels, CRI, kubelet, CNI, GPU drivers, or firmware.
- Estimate exposure window, MTTR, toil, capacity, and rebuild/rollout costs.
- Execute safe labs, policy/test matrices, incident drills, and ticket closure records.

## 3. What does "the patch is in the runtime environment" mean?

There are five distinct states:

| State | What is proven | What is **not** yet proven |
|---|---|---|
| Source/lockfile updated | A reviewed change exists | Whether the artifact has been rebuilt |
| New image built | Registry/builder has a new artifact | Whether the artifact contains the patch or passes signing/scanning |
| New image verified | Digest is accepted by scan/SBOM/policy | Whether production workloads use that digest |
| New Deployment template | Kubernetes controller desires new Pods | Whether all Pods are ready and running the new digest |
| Runtime verified | Actual Pods/containers run the approved artifact and workload is healthy | Whether other images/node hosts are clean |

**Closing remediation** requires final evidence across the defined scope, not just a CI green check.

### 3.1. Lifecycle diagram

```mermaid
flowchart LR
    Report["CVE/advisory + impacted package"]
    Assess["Triage exploitability & scope"]
    Fix["Approved base/dependency patch"]
    Build["Protected rebuild & immutable digest"]
    Verify["SBOM, scan, sign, provenance"]
    Stage["Stage tests + safe deployment"]
    Roll["Gradual production rollout"]
    Runtime["Observe actual Pod imageID + health"]
    Close["Evidence + close or timed exception"]
    Report --> Assess --> Fix --> Build --> Verify --> Stage --> Roll --> Runtime --> Close
    Runtime -->|Failure| Assess
```

### 3.2. A "clean image" is not an absolute state

Scanners may lack a new advisory, miss a vendored package, or evaluate fixed versions inaccurately for a distro. Use scoped policies, scan timestamps, scanner DB versions, SBOM coverage, exceptions, and risk acceptance; avoid declaring an image permanently vulnerability-free.

## 4. Patch classification: fixing the right layer

| Where the flaw lives | Primary remediation path | Is an image rebuild enough? |
|---|---|---|
| OS user-space package in image | Update base digest or package version in build | Usually yes, if runtime Pods actually run the new image |
| Application dependency | Update manifest/lockfile, rebuild | Yes, with proper artifact/rollout |
| Language runtime in image | Select patched runtime base/package | Usually yes |
| Package vendored into static binary | Recompile with patched dependency | Changing base image alone may **not suffice** |
| Binary copied from old build stage | Rebuild stage containing binary and update copy | Patching final stage alone may **not suffice** |
| Host kernel or container runtime | Patch node OS/kernel/CRI, reboot/rotate as needed | **No** |
| Kubelet, CNI, CSI, GPU driver/firmware | Separate platform upgrade with node rollout | **No** |
| Exposed registry auth/credentials | Rotate/revoke credentials, investigate | Rebuild does not revoke tokens |
| Misconfiguration: privileged/hostPath | Fix PodSpec/admission/policy, redeploy | Not via image alone |
| Malicious data/model artifact loaded at runtime | Revoke/replace artifact, check permissions, restart if needed | Depends on app; usually requires data-plane action |
| Kubernetes control-plane vulnerability | Control plane patch by platform/provider | No |

### 4.1. The kernel is shared with the host

A Linux container typically shares the node's kernel rather than carrying an independent kernel inside the image. Updating Alpine/Debian packages in an image **does not patch the node kernel**; you must plan node image/OS patches, conditional live patching, or node rotation/reboots while verifying workload continuity.

### 4.2. Static binaries are not "patched" by changing the base

A Go/Rust/C/C++ binary may embed dependencies into the binary itself. If a CVE lives in a statically linked dependency, merely changing the runtime base will not change the binary's bytes. You must rebuild the code with the patched dependency and verify link/import metadata/SBOM and functional tests.

### 4.3. Multi-stage Dockerfiles have multiple CVE sources

A final image may contain binaries produced by a builder, libraries from the runtime stage, artifacts fetched from the internet, and copied files. You must know **which stage produces the running artifact**. Scanning only the builder stage or only OS packages in the final image is insufficient to evaluate all source dependencies.

## 5. From a CVE to blast radius: creating a standard record

Before patching, you need at least:

```yaml
# Illustrative record, not a Kubernetes resource.
finding_id: VULN-LAB-001
advisory: CVE-20XX-XXXX
package:
  name: libexample
  installed_version: "2.0.1"
  fixed_version: "2.0.2"
  ecosystem: debian
  source: vendor_advisory
image:
  repository: registry.example.invalid/orders/api
  digest: sha256:<old-digest>
  os: debian
  architecture: amd64
workloads:
  - kind: Deployment
    namespace: production
    name: orders-api
severity: high
exposure: internet_facing
owner: orders-platform
ticket: SEC-LAB-001
```

The CVE, package, and digest values are **synthetic** and cannot serve as real CVE evidence. A real finding must include an advisory link and affected/fixed versions matching the appropriate vendor/distro, rather than guessing from CVSS alone.

### 5.1. When should priority be high?

Consider known exploitation, reachable code paths, network exposure, privileges, data sensitivity, exploit preconditions, compensating controls, patch availability, and service criticality. A "critical" CVE in an unused package may carry a different risk than a "high" CVE in a library serving internet requests.

### 5.2. Do not ignore "no patch available"

If the vendor has not released a fixed version, **rebuilding as-is does not remediate it**. Apply mitigations such as disabling features, restricting egress/ingress, reducing privileges, isolating nodes, appropriate WAF/rules, switching dependencies, or time-bound risk acceptance while tracking advisories.

### 5.3. Distinguish vulnerability from exposure

An image containing an affected package does not necessarily mean the workload is exposed with the same exploitability; that requires separate assessment. However, "reachability not yet proven" does not equal "safe." Record coverage gaps and verify.

## 6. Image inventory: repository, tag, digest, architecture, workload

### 6.1. Use digests as the traceability key

A tag like `orders-api:1.8` can be overwritten. A content-addressed OCI digest identifies the exact manifest/index bytes. A Kubernetes PodSpec `image` may contain a tag or digest; Pod status includes `imageID` reflecting the image used by the runtime, though `imageID` formats differ by runtime/registry and require normalization/correlation.

### 6.2. One tag can point to a multi-platform OCI index

A multi-architecture OCI image index can point to separate manifests for `linux/amd64` and `linux/arm64`. Patching amd64 while forgetting arm64 can leave arm64 Pods vulnerable. The registry digest of the index and the platform manifest digest differ; evidence must record **index + per-platform child manifests** or identify the exact runtime artifact.

### 6.3. Building a scope table

| Workload | Namespace | Container | Desired image | Actual platform | Status |
|---|---|---|---|---|---|
| Deployment/orders-api | production | app | `orders/api@sha256:<old>` | linux/amd64 | Impacted |
| CronJob/orders-cleanup | production | batch | `orders/cleanup@sha256:<old>` | linux/arm64 | Verify |
| StatefulSet/orders-cache | production | exporter sidecar | `exporter@sha256:<old>` | linux/amd64 | In scope |
| DaemonSet/log-agent | platform | agent | `log-agent@sha256:<...>` | linux/amd64 | Different owner |

Searching only the `production` namespace and ignoring `initContainers`, sidecars, CronJobs, or jobs already created from old templates leaves scope incomplete. System namespaces and node images need separate owners.

### 6.4. Registry access and app runtime are two distinct inventories

Having 100 old images in a registry does not mean all 100 are running; conversely, a Pod may still run an old image after a registry tag has moved. Use **registry inventory + workload desired state + Pod actual state** to assign risk accurately.

## 7. Base images: updating from trusted sources

A base image is a supply-chain dependency link. When a vendor releases an OS package patch, a new base digest may become available. Writing `FROM debian:stable` alone does not prove the build picked up the fixed version.

### 7.1. Tags and digests

```dockerfile
# Illustrative fragment: replace with an actual approved manifest digest.
FROM registry.example.invalid/base/python@sha256:<approved-base-digest>
```

Digest pinning identifies input artifacts, but **to receive patches you must actively bump the digest**. Rebuilding with an old digest and old lockfile can produce an image with the same CVE. If mutable tags are used, you must resolve and record exact input digests/provenance.

### 7.2. Read advisories for the exact distro

Debian/Ubuntu/Alpine/RHEL-like distributions follow patch backporting policies; fixed package versions and CVE status do not always match upstream semantic versions. Do not conclude a package is vulnerable solely because its version number is lower than upstream if the distro vendor backported the fix. Verify scanner distro matching and upstream/vendor advisories.

### 7.3. Minimal base images involve trade-offs

Distroless/scratch can reduce packages and attack surface, but does not automatically eliminate CVEs in binaries, copied libraries, or static dependencies. Debugging is harder; prepare a controlled ephemeral debug workflow instead of baking a shell or apt manager into the runtime image just for convenience.

### 7.4. Do not use `latest` as a patch policy

An image tagged `latest` may still be un-rebuilt, lack compatibility testing, and leave deployed bytes ambiguous. Use release versions/digests, provenance, scans, integration tests, and approved promotion.

## 8. Updating OS packages: right distro, right build stage

### 8.1. Debian/Ubuntu-like example

```dockerfile
# ILLUSTRATIVE ONLY: replace base with an actual team-approved digest.
FROM registry.example.invalid/base/debian@sha256:<approved-digest>
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates \
 && rm -rf /var/lib/apt/lists/*
```

Here `apt-get update` only refreshes the package index in the **build image**; it does not upgrade all existing packages. If the vendor fixed version is in an already-installed package, you need a new base digest or an explicit upgrade/installation step per OS policy. Do not claim the Dockerfile above patched OpenSSL.

### 8.2. Alpine-like example

```dockerfile
# ILLUSTRATIVE: base/digest are placeholders.
FROM registry.example.invalid/base/alpine@sha256:<approved-digest>
RUN apk add --no-cache ca-certificates
```

Similarly, `apk add` only installs declared packages; updating existing packages requires a base image update strategy or controlled `apk upgrade` where appropriate. The package DB and package versions in the final image must be re-scanned.

### 8.3. Why can "apt upgrade everything" be risky?

Upgrading packages without version control can pull different dependency versions over time, reducing reproducibility and introducing regressions. Many organizations prefer **rebuilding from a newly tested base** rather than patching running containers. Where upgrades inside a Dockerfile are necessary, record versions, changelogs, tests, and provenance.

### 8.4. Do not install patches into a running container

Running `apt upgrade` via `kubectl exec` loses changes when the Pod restarts and creates drift from the signed image, especially when the root filesystem is read-only. The proper approach: update source/Dockerfile/lockfile, build a new image, sign/scan, and redeploy.

## 9. Dependency patches and lockfiles

CVEs in Python/Node/Java/Go/JavaScript dependencies must be fixed in manifests/lockfiles or source pinning, not just by updating the OS base.

### 9.1. Python

- Use `requirements.txt` with hashes/lockfile or an equivalent locking tool.
- Identify direct/transitive dependencies and verify whether the patched version is code-compatible.
- Build wheels/venvs from reviewed pinned sources.
- Avoid downloading new packages automatically in the runtime entrypoint.
- Check packages containing native extensions and their related OS libraries.

### 9.2. Node.js

- Update `package.json`/lockfile using controlled package manager tooling.
- Use `npm ci` or equivalent frozen install mechanisms; do not delete lockfiles to "grab the latest."
- Scan transitive dependencies and native modules.
- Verify the production subset after pruning dev dependencies if the build strategy supports it.

### 9.3. Java

- Update dependency management/BOM and Maven/Gradle locks where available.
- Check both the JDK/JRE base image and the application JAR/WAR/uber-JAR.
- Scan SBOMs including nested JARs/archives; CVEs can reside inside shaded libraries.
- Test JVM compatibility, memory limits, TLS/certificates, and startup.

### 9.4. Go/Rust/C++

- Bump modules/crates/libraries, rebuild binaries, and review link modes.
- Static binaries carry dependency code; changing the final image does not update them automatically.
- Record toolchain/compiler versions and build provenance.
- Test on the target architecture and libc/musl/glibc where applicable.

### 9.5. Lockfiles enable repeatability

An old lockfile can pair a new fixed base with an old vulnerable app package. Conversely, an updated lockfile paired with a Dockerfile final stage copying an old cached binary still contains the CVE. Verify final artifact bytes via scan/SBOM/binary evidence.

## 10. Multi-stage builds: patch the stage with a path to runtime

```mermaid
flowchart LR
    Src["Reviewed source + lock"]
    Builder["Builder stage: compiler + deps"]
    Binary["Compiled/package artifact"]
    Base["Runtime base digest + OS libs"]
    Final["Final runtime image digest"]
    SBOM["SBOM + image scanner"]
    Src --> Builder --> Binary --> Final
    Base --> Final --> SBOM
```

### 10.1. Valid build-path example

```dockerfile
# Structural example. All base digests are placeholders.
FROM registry.example.invalid/build/go@sha256:<approved-builder-digest> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/orders-api ./cmd/server

FROM registry.example.invalid/runtime/minimal@sha256:<approved-runtime-digest>
COPY --from=build /out/orders-api /app/orders-api
USER 10001:10001
ENTRYPOINT ["/app/orders-api"]
```

- If the CVE is in a Go module linked into `orders-api`, update `go.mod`/`go.sum` and rebuild the binary.
- If the CVE is in a runtime image OS library present in the final image, update the runtime base digest.
- If the CVE is in a builder-only package absent from the final image, assess build compromise risk and artifact provenance separately; neither assume runtime is exposed nor neglect protecting the build environment.
- If `CGO_ENABLED=0` does not suit the application, use the project's proper build configuration; this example must not be treated as a production deployment command.

### 10.2. Cache can produce misleading results

Layer caching saves time but can reuse old dependencies/binaries if inputs appear unchanged. Do not disable caching indiscriminately for every job; prefer dependency locks, content hashes, properly designed cache keys, and controlled clean rebuilds when suspecting a patch did not land in the artifact.

### 10.3. "Updated the Dockerfile" is not enough

You must prove the final digest differs from the affected digest when a patch actually alters content, that the SBOM shows the fixed version/commit, that the scanner reports no remaining findings per policy, and that runtime received that artifact. An image ID change caused only by metadata timestamps does not prove a package was patched.
## 11. Deterministic rebuild, reproducible build, and "freshness" are three distinct concepts

### 11.1. Deterministic rebuild

Given the same source, dependency versions, base bytes, toolchain, and build settings, the artifact behaves consistently within environment constraints. The goal is reducing surprises and making diffing and investigation easier. Many build systems still embed timestamps, paths, or varying metadata into artifacts, so a different digest is not proof of a patch.

### 11.2. Reproducible build

Two independent builders producing bit-for-bit identical bytes under defined conditions is a good target, though not the default state for all application images. You can start with **reproducible inputs and provenance**, gradually verifying build output equivalence for critical workloads.

### 11.3. A "fresh" rebuild does not mean up to date

A CI job run today may still use a pinned base digest and lockfile from last month and remain vulnerable. Conversely, rebuilding with mutable tags without recording input digests makes it hard to know what actually changed. Measure **patch freshness** by input dependency/OS versions and advisory state, not simply by build timestamp.

### 11.4. Minimum requirements

- Git commit and reviewed patch PR.
- Approved base image digest, builder image digest, and toolchain version.
- Dependency lockfile/hashes and package repository/mirror policy.
- Input image digests per architecture.
- SBOM of the final output and scan report with DB/advisory timestamp.
- Build provenance attestation and signed final digest.
- Integration/release test results and deployment manifest revision.
- Actual runtime image digest evidence.

## 12. Triggering a rebuild: from advisory to change request

A remediation pipeline may start from a CVE alert, base-image advisory, dependency bot PR, scanner delta, SBOM match, or security incident.

### 12.1. Initiation workflow

1. Receive advisory and identify package/ecosystem/affected ranges.
2. Map to running image digests and owners.
3. Triage severity, exploitability, business impact, and deadline.
4. Select fixed upstream/distro package or mitigation if no fix exists.
5. Create a change request tied to the advisory, service, workload, and target platforms.
6. Update base digest/dependencies/lockfiles in a protected repository.
7. Review source + build config + supply-chain permissions.
8. Trigger **protected** CI from the exact commit, preventing untrusted PRs from self-publishing.
9. Build, scan, generate SBOM, attest/sign, test, and promote the digest.
10. Deploy and verify actual Pods switched, closing the ticket with evidence.

### 12.2. Who is authorized to decide?

Developers fix code; the platform team manages base/runner/registry policies; security reviews exceptions, scanner policies, and signatures; SRE owns rollout capacity/SLO; the service owner confirms functional behavior. Do not let a single person hold unchecked authority to edit, sign, and deploy to production.

### 12.3. Automation has limits

Dependabot/Renovate and base-image update bots can open PRs, but do not automatically prove version compatibility or that runtime Pods were replaced. CI must enforce release gates; auto-deploying critical patches can be acceptable under policy if rollback and risk controls are prepared, rather than defaulting every patch straight to production.

## 13. A CI pipeline that protects permissions and evidence

```mermaid
flowchart TD
    PR["Reviewed patch PR / locked inputs"]
    CI["Isolated CI builder + least privilege"]
    Image["OCI image per platform + manifest digest"]
    SBOM["SBOM + vuln scan + policy"]
    Test["Unit/integration/security smoke tests"]
    Sign["Trusted signing/attestation"]
    Stage["Stage by exact digest"]
    Canary["Canary in production"]
    Verify["Actual Pod image IDs + SLO"]
    Close["Remediation evidence / close"]
    PR --> CI --> Image --> SBOM --> Test --> Sign --> Stage --> Canary --> Verify --> Close
    SBOM -->|Fail| PR
    Test -->|Fail| PR
    Verify -->|Fail| PR
```

### 13.1. CI pseudocode example

```yaml
# PSEUDOCODE, NOT a GitHub/GitLab/Jenkins CI schema.
pipeline:
  source: reviewed_protected_commit
  builder:
    isolation: ephemeral_runner
    identity: short_lived_federated_identity
    network: approved_registry_and_dependencies
  steps:
    - resolve_approved_base_digest
    - verify_lockfiles_and_source
    - build_linux_amd64_and_arm64
    - generate_sbom_for_each_result
    - scan_final_oci_images
    - run_unit_integration_and_security_tests
    - sign_and_attest_output_digests
    - publish_to_quarantine_registry
    - promote_exact_verified_digest
    - update_deployment_manifest_by_digest
    - rollout_canary_and_verify_runtime
  failure_policy: do_not_promote
```

Do not apply this structure directly to real CI; translate it into valid platform syntax and audit workflow permissions.

### 13.2. Key authorization boundaries

- PRs from forks/untrusted sources must not receive production registry write/signing keys.
- Builders hold credentials to read dependencies and push to staging repositories only, not delete the entire registry.
- Signing identity must prove the protected workflow/source and be subject to denial policies.
- Deploy identity updates only assigned workloads/namespaces, not `cluster-admin`.
- Human approvals/JIT for exceptions or emergency hotfixes require auditing.
- CI logs and artifacts must not expose image pull tokens, private keys, or customer data.

### 13.3. Self-hosted runners are also assets needing patches

An outdated or multi-tenant runner can be compromised via untrusted build scripts. Protected, ephemeral builders reduce contamination. An image signed by a compromised pipeline can still be malicious; provenance must be evaluated alongside builder security.

## 14. Before-and-after SBOM: proving which packages changed

An SBOM (Software Bill of Materials) is a list of detected or declared components, formatted per SPDX/CycloneDX and accompanying metadata. An SBOM does not guarantee visibility into all code, firmware, or vendored components.

### 14.1. Proper delta comparison

| Component | Old image | New image | Required check |
|---|---|---|---|
| Affected OS package | Version V | Fixed package V' | Advisory for the exact distro |
| Application library | Vulnerable version | Patched version | Lockfile + build output |
| Language runtime | Runtime A | Runtime B | Vendor release/support |
| Base image | Old digest | New digest | Signed/approved digest |
| Binary with linked deps | Old hash | New hash | Link metadata, source rebuild |
| Image architecture | Old amd64/arm64 | New amd64/arm64 | Scan each variant |
| Unexpected new component | None | Package X | Review supply-chain risk |

### 14.2. Do not use "CVE count dropped" as sole evidence

If a scanner fails to recognize the OS distro or an SBOM loses package metadata, findings can drop to 0 due to **reduced coverage**, not a successful patch. Check total package count, package identity quality, scan scope, scanner DB age, and policy.

### 14.3. Finding remaining vulnerable components

Vulnerabilities may hide in static binaries, nested JARs, vendored Python wheels, OS image layers, or separate init/sidecar images. A single final-image SBOM does not replace an inventory of every runtime container in a Pod.

### 14.4. Store SBOMs bound to immutable identity

SBOMs should be attached to the **output image digest** and corresponding platform variant; avoid an ambiguous `sbom-latest.json` file with no known image binding. If an SBOM is generated before the final build or before push and the artifact changes, the evidence is no longer accurate.

## 15. Vulnerability scanning after rebuild: understanding PASS and false positives

Common scanners include Trivy or Grype; results depend on the tool/DB, version, configuration, and OS metadata.

### 15.1. Scan the exact artifact

Scan the **final pushed image by digest** or ensure the local build's digest matches the promoted artifact—do not only scan a Dockerfile/source repo or a mutable image tag that could shift.

### 15.2. Information to retain

- Image index/manifest digest and target architecture.
- Scanner name/version and vulnerability DB timestamp.
- Package name/version, ecosystem/distro, and source advisory.
- Fixed version (if any) and severity per approved source.
- Detection method/package inventory fidelity.
- Excluded findings and VEX/exception references.
- Signed report/SBOM artifact references and CI run ID.

### 15.3. No fixed version available

A scanner may report a CVE with an empty `FixedVersion`. This does not mean it is harmless, nor can `apt-get upgrade` force a patch that the vendor has not provided. Review mitigations and time-bound exceptions while keeping alerts active.

### 15.4. False positives and VEX

VEX can state why a product is not affected by a vulnerability in a specific context—for example, the code is absent or unreachable. Do not use VEX as an "ignore all" flag without evidence; it requires an issuer, scope, affected digest, justification, expiry/review, and appropriate approval.

### 15.5. Do not evaluate severity alone

A low finding with an active exploit path may warrant higher priority than an unreachable high finding; however, document supporting data rather than manually lowering severity to pass a gate. Also check for new CVEs introduced by upgraded packages.

## 16. Image signatures, provenance, and attestations

### 16.1. What question does a signature answer?

A cryptographic signature bound to an artifact digest verifies the identity of the person/CI that signed it and artifact integrity per trust policy. It **does not prove the code has no CVEs**.

### 16.2. What question does provenance answer?

Provenance (e.g., per SLSA/in-toto) describes where an artifact was built, from which source revision, and with which builder identity/parameters/inputs. It verifies the source chain; it does not replace application testing or scanning.

### 16.3. What questions do SBOM and scans answer?

- SBOM: which components were detected/declared.
- Scanner: according to current DB/advisories, which components have findings.
- Attestation: who generated/asserted the information and which digest it binds to.
- Admission policy: whether the workload image/digest complies with release rules.
- Runtime evidence: whether the Pod actually ran the corresponding artifact.

### 16.4. Keyless/short-lived identity

Workload identity or keyless signing can be used in protected CI, verifying issuer/subject/audience and transparency logs per policy. Never embed private keys in Dockerfiles, repos, or environment logs. Every signing scheme needs trust roots, expiration, and a revocation/runbook.

### 16.5. Preventing time-of-check/time-of-use (TOCTOU)

If you scan `orders-api:fixed` and the tag changes before deploy, the running artifact may differ from what was scanned. **Scan, sign, attest, and deploy using the exact same immutable digest**, with registry permissions blocking unauthorized mutation/deletion by design.

## 17. Multi-platform OCI images and patching across all architectures

### 17.1. OCI index vs. child manifest

An OCI image index/multi-arch manifest list points to one or more platform manifests. The Kubernetes runtime selects the manifest matching the node's OS/architecture. The index digest is a good release reference, but evidence should confirm **each child image** was scanned, patched, and compatible.

### 17.2. Required test matrix

| Platform | Base digest fixed | App build | Scan | Integration | Runtime verify |
|---|---|---|---|---|---|
| linux/amd64 | PASS | PASS | PASS | PASS | PASS |
| linux/arm64 | PASS | PASS | PASS | PASS | PASS |
| linux/arm/v7 (if supported) | PASS/HOLD | PASS/HOLD | PASS/HOLD | PASS/HOLD | PASS/HOLD |
| Windows nodes (if any) | Separate image/OS | Separate | Separate | Separate | Separate |

Do not mark N/A if production has Pods on that architecture where the image is missing or unpatched; resolve capacity/placement or hold the release.

### 17.3. Cross-building does not replace runtime testing

QEMU/emulation or buildx can build multi-arch images, but does not prove the binary runs on physical arm64 hardware with the right CPU feature flags or linked dynamic libraries. At least run smoke tests on a representative node pool before production.

### 17.4. Do not confuse index digest with runtime imageID

`imageID` may report a child digest or a runtime-specific name format rather than the literal index digest; normalize and resolve the OCI index→child manifest mapping. Comparing two strings literally and finding a mismatch can falsely report "Pod unpatched" even when running the right variant.

## 18. Registry promotion and release immutability

### 18.1. Promoting without accidental rebuilds

Ideally, promote **the exact tested/signed artifact digest** across staging and production registries/repositories, or verify the destination digest matches after copying. Rebuilding per environment can produce different bytes and break evidence continuity.

### 18.2. Least-privilege registry access

- Builders push to quarantine/staging repos and cannot overwrite production digests.
- Release promotion occurs only after security/functional gates pass.
- Runtime nodes only receive pull permissions scoped as needed.
- Signature/SBOM/provenance objects travel with the digest/subject during replication.
- Audit manifest uploads, tag mutations, deletions, and retention.
- Separate permissions for publisher, signer, promoter, deployer, and cleanup service.
- Configure lifecycle policies not to delete images currently running or legitimately needed for rollback.

### 18.3. Use tags as release labels, not identity

Tag `1.8.4` is convenient for observation, but the digest is the release identity. Because tags can be mutable under registry policy, controller manifests should pin digests and CI should verify tag→digest mappings if the organization still uses tags.

### 18.4. Image retention and rollback

Do not delete old artifacts immediately if Pods still depend on them or forensic/rollback access is needed. However, rolling back to an image with a critical CVE may be unacceptable; plan a forward fix or rollback to a **known-good non-vulnerable image** retained in the registry.

## 19. Testing in the right order before deployment

### 19.1. Static and supply-chain gates

- Dockerfile/policy linting, non-root by default, no Secrets copied.
- Base image and dependency provenance.
- SBOM generation/coverage validation.
- Vulnerability scan, fixed-version checks, and accepted exceptions.
- Signature and attestation verification.
- IaC/Helm/Kustomize manifest policy checks.
- Appropriate Kubernetes Pod Security Restricted/Baseline and least-privilege SA.

### 19.2. Functional regression tests

- Unit/API contract/integration tests.
- TLS certificates/CA bundle, DNS, and file permissions.
- Non-root container startup and writable directories.
- Database migrations and backward/forward compatibility.
- Health endpoints/startup/readiness/liveness.
- Network egress allowlist and Kubernetes Secret projection.
- Resource requests/limits and startup/cold image pull.
- Cross-architecture smoke tests if production runs multiple platforms.

### 19.3. Security regression tests

- App still does not use `privileged: true`, hostPath/CRI sockets, or unnecessary root.
- Fixed TLS/crypto library version is actually linked/used.
- No unsigned code/model/artifact downloaded after startup.
- Admission still accepts only signed images/digests.
- ServiceAccount IAM did not expand due to image changes.
- Runtime detection canaries still observe process/file/network events per policy.

### 19.4. "Scanner PASS" but app fails to run

If the new base changes libc, cert bundle, OpenSSL APIs, UID, or start command, the image may be incompatible. Do not skip functional gates to "patch the CVE in time" if doing so breaks the service; evaluate time-bound mitigations and prioritize a compatible patch.

## 20. Deployment manifest: pinning digest for verifiable rollout

### 20.1. Illustrative Deployment configuration

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: patch-lab
spec:
  replicas: 3
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app: orders-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: orders-api
        release: patch-2026-12
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/orders/api@sha256:<approved-image-digest>
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          startupProbe:
            httpGet: {path: /health/startup, port: 8080}
            failureThreshold: 30
            periodSeconds: 2
          readinessProbe:
            httpGet: {path: /health/ready, port: 8080}
            periodSeconds: 5
          livenessProbe:
            httpGet: {path: /health/live, port: 8080}
            periodSeconds: 10
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
```

This manifest is **illustrative only**: the placeholder image digest must be replaced with a valid OCI digest, and endpoints/SA/quotas must fit the lab environment. Do not apply verbatim to production.

### 20.2. Why does a rollout happen?

A Deployment creates a new ReplicaSet when `spec.template` changes. Updating the image digest in the Pod template triggers a controller rollout. Merely pushing a new tag to the registry **does not update `spec.template`**, so it does not create a new ReplicaSet.

### 20.3. Readiness differs from liveness

- Startup probes accommodate apps with slow initialization; repeated failures up to the threshold can restart the container.
- Readiness failures remove the Pod from ready service endpoints depending on routing.
- Liveness probe failures can restart the container; misconfiguration easily causes restart loops under high load.

### 20.4. Why doesn't `maxUnavailable: 0` guarantee zero downtime?

If capacity, quotas, PodDisruptionBudgets, backend dependencies, single-replica constraints, or non-readiness-aware routing are lacking, rollouts still carry risk. Test SLOs, capacity, and rollback rather than treating a single YAML field as an SLA.
## 21. ImagePullPolicy, tags, and cache: understanding what actually changes

### 21.1. `IfNotPresent` does not fetch patches automatically

If an image is already in the node cache, kubelet/runtime may reuse that cached image. With digest pinning, caching the same digest is valid because it is content-addressed; with **mutable tags**, nodes can run different digests. Do not overwrite a tag and expect all running Pods to pull the new build.

### 21.2. `Always` does not refresh running containers

`imagePullPolicy: Always` instructs kubelet to resolve the reference when starting a container; identical digest bytes may still hit cache. It neither updates an already-running app when a tag moves nor replaces security gates/rollouts. To patch, update the Pod template to the verified digest and run a controlled rollout.

### 21.3. Defaulting depends on object creation time

Default `imagePullPolicy` values can depend on the image reference at object creation time and do not automatically update when the reference changes. Inspect the effective PodSpec rather than guessing from tag/digest.

### 21.4. Actual `imageID` is the evidence

Whether image B is cached matters less than whether the actual Pod runs B. When a PodSpec references digest B but the registry lacks the matching architecture or pull credentials expired, Pods may enter Pending/ImagePullBackOff; remediation is incomplete.

### 21.5. Why isn't `rollout restart` a patch?

`kubectl rollout restart` creates a revision/restarts Pods, but if the template still pins digest A, it keeps running A. It does not fix CVEs, update lockfiles, or replace registry artifacts.

## 22. Canary, rolling updates, and blue-green

### 22.1. Measured canary

Deliver digest B to a small subset of replicas/traffic and compare crash loops, error rate, p95 latency, TLS, dependencies, resource usage, and security alerts against baseline. Scale up only when gates pass; do not equate a running canary with fleet-wide remediation.

### 22.2. RollingUpdate

The controller updates the Pod template incrementally using `maxSurge` and `maxUnavailable`. Monitor old/new ReplicaSets, desired/ready/available counts, actual `imageID`, and traffic health. While old Pods continue serving traffic, exposure remains.

### 22.3. Blue-green

Maintain blue and green revisions and switch traffic to green after verification. If blue still serves traffic or a CronJob still uses digest A, concluding "the entire system is patched" is wrong. Account for DB schema/contract compatibility and capacity.

### 22.4. Rollback is not automatically safe

If rolling back to vulnerable image A because B crashes the app, reopen remediation, record a security exception, and reduce exposure. Prepare a patched fallback image and tests beforehand.

### 22.5. Golden signals

Track latency, traffic, errors, saturation, readiness, restarts, Pod pending states, image pull/registry errors, and business metrics during rollout. Define pause/rollback criteria prior to release.
## 23. GitOps/Helm/Kustomize changes: preventing drift back to old images

### 23.1. Source-of-truth governs long-term state

When using Argo CD, Flux, or similar automation, manually editing a live Deployment via `kubectl set image` may be reverted by reconciliation. For durable patches, update the immutable digest in version-controlled config, open a PR, review, merge to the official branch/environment, and verify sync state.

### 23.2. Execution sequence

1. CI builds digest B—scanned, signed, and tested.
2. Release PR updates the image digest across the target workloads/namespaces/clusters.
3. Render Helm/Kustomize and locate **every** `image:` field, including init/sidecar/subcharts.
4. CI verifies signatures/attestations, policies, and digest consistency.
5. Merge via protected approval.
6. GitOps syncs; monitor Deployments/Jobs/CronJobs/StatefulSets in scope.
7. Verify actual Pods received B with no remaining drift to A.
8. Record commit SHA, deployment revision, and node/Pod runtime evidence.

### 23.3. Commonly missed gaps

Helm values may leave tags in subcharts while the parent chart switched to a digest. Different Kustomize overlays may still pin A in prod even though staging uses B. Resources with images in `initContainers` or Jobs are not automatically updated when only the main container is modified.

### 23.4. Rollback via GitOps

Reverting to a previous commit can restore the CVE. Review a signed fallback image, business compatibility, and risk acceptance; do not silently roll back and close the ticket.

## 24. Patching per workload type: old Pods do not self-update

### 24.1. CronJob

Update `spec.jobTemplate.spec.template.spec.containers[*].image` (and `initContainers` if present) for **future Jobs**. Previously created Jobs do not change templates automatically; running Pods do not mutate images.

### 24.2. Job

Many Job/Pod template fields are immutable after creation. Plan controlled completion/recreation/resumption, idempotence, and checkpoints. Do not delete an active data-processing Job just to test a patch.

### 24.3. StatefulSet

Depending on `updateStrategy`, `partition`, and ordered rollout, some replicas may remain on revision A. Check database quorum, PVC topology, migrations, replication, and PDBs; verify every ordinal.

### 24.4. DaemonSet

System agents with elevated host privileges such as CNI/CSI/runtime monitoring require the platform owner, canary nodes, and driver compatibility checks. Do not let application deployers patch privileged DaemonSets directly.

### 24.5. Init/sidecar/ephemeral containers

Main app B is insufficient if a sidecar, init container, or ephemeral debug image still runs A. Inventory all image references by container type; ephemeral containers are not an application patching mechanism.

## 25. Kubernetes image inventory via read-only commands

> Use only `patch-lab` or an approved namespace/cluster. Do not read Secrets or run mutating commands.

```bash
kubectl config current-context
kubectl -n patch-lab get deploy,sts,ds,job,cronjob
kubectl -n patch-lab get pods -o wide
kubectl -n patch-lab get pods \
  -o custom-columns=NAME:.metadata.name,NODE:.spec.nodeName,IMAGES:.spec.containers[*].image
```

### 25.1. Inspecting both Pod desired and actual state

```bash
# Pod name is an example; replace with an actual lab Pod.
kubectl -n patch-lab get pod orders-api-lab-0 \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.containers[*].image}{"\n"}{.status.containerStatuses[*].imageID}{"\n"}'
```

Inspect `status.initContainerStatuses` and `status.ephemeralContainerStatuses` where needed; do not assume arrays match `spec.containers` order. `imageID` format varies across CRI/registries, and some return a child manifest digest instead of an index digest.

### 25.2. Do not mistake a tag for the artifact

A `grep orders:fixed` in PodSpec only shows the desired reference; it does not prove runtime received the patched digest. Record Pod UID, Node, container name, spec image, and runtime `imageID`, and reconcile OCI manifest index/child digests against registry evidence.

### 25.3. When read permissions are lacking

Document the limitation and request sanitized Kubernetes inventory from the owner; do not use `kubectl exec` or Secret reads just to query image versions.
## 26. Rollout commands: distinguishing observation from mutation

### 26.1. Read-only observations

```bash
kubectl -n patch-lab rollout status deployment/orders-api \
  --timeout=180s
kubectl -n patch-lab describe deployment orders-api
kubectl -n patch-lab get rs -l app=orders-api
kubectl -n patch-lab get pods -l app=orders-api -o wide
```

`rollout status` checks the controller; it does not verify CVEs/SBOMs/`imageID` across all workloads. `describe` may contain internal metadata; redact before sharing.

### 26.2. Example image update in an **authorized lab**

```bash
# Sandbox only: placeholder digest must be replaced with an actual approved digest.
kubectl -n patch-lab set image deployment/orders-api \
  app=registry.example.invalid/orders/api@sha256:<approved-image-digest>

kubectl -n patch-lab rollout status deployment/orders-api \
  --timeout=180s
```

When using GitOps, prefer committing to the source-of-truth and syncing. Do not run mutations against production or unauthorized target workloads.

### 26.3. Restarts do not create patches

`kubectl rollout restart` restarts Pods from the existing reference; if it still pins digest A, A continues running. It does not change source/lockfile/base or registry artifacts.

### 26.4. Stop conditions

Pause rollouts on registry pull errors, signature admission denials, new Pods failing Ready, degraded SLOs, or Pods carrying unexpected `imageID`s. Do not resolve these by arbitrarily relaxing Pod Security or registry privileges.

## 27. Runtime verification: confirming what actually runs

| Evidence | Source | Meaning |
|---|---|---|
| Approved digest/index + child images | CI/registry | Image bytes were scanned, signed, and tested |
| Desired `spec.template` image | GitOps/Kubernetes controller | Artifact the workload intends to run |
| Actual `imageID` + Pod UID + Node | Kubelet/CRI/Kubernetes status | Artifact the container actually runs |
| Service SLO and ready replicas | Metrics/health/controllers | Whether the release serves stably |
| Patch advisory fixed package | SBOM/scanner/vendor | Whether the finding is remediated per policy |

### 27.1. Ten-step workflow

1. Record approved digest B (index + child platform digests).
2. Inventory workloads running image A and active Pod UIDs.
3. Confirm PodSpec/revision points to B.
4. Collect `containerStatuses.imageID` and init statuses.
5. Correlate status by **container name**, not array index.
6. Normalize actual digests and map OCI index→child manifests per node architecture.
7. Check whether old replicas/Jobs/StatefulSet ordinals/sidecars still run A.
8. Verify Pod Ready, traffic health, SLOs, and release audit.
9. Record exceptions/NOT VERIFIED with owner and deadline.
10. Store evidence linking CI run, Git commit, signer, Pod UID, and timestamp.

### 27.2. States that must not close a ticket

Pod Pending/ImagePullBackOff; staging green while production blue still serves; prod CronJob template still on A; arm64 child unpatched; rollout rolled back to A; scanner report belongs to a tag without digest; app B healthy while sidecar runs A.

### 27.3. Prefer metadata over touching secrets

You do not need `kubectl exec` to inspect binary versions when reliable SBOMs/scans and immutable artifact identities exist. Verify via API/registry to minimize privileges and avoid mutating state.

## 28. Cold pull, registry, and architecture failures

### 28.1. Failure tree

- `ImagePullBackOff`/`ErrImagePull`: registry TLS, DNS, IAM, token, digest, or missing image.
- `no matching manifest`: missing platform such as arm64.
- Admission deny: signer/provenance/schema failed checks.
- Registry mirror has not replicated digest; retention cleanup purged artifact prematurely.
- Node disk pressure, slow cold pulls, or oversized image layers.
- Init container pull failure blocking main app startup.

### 28.2. Evidence

Record Node/architecture, image reference, redacted Pod events, registry audit/access status, and release digest. Test cold pulls on fresh staging nodes, not only nodes with warm caches.

### 28.3. Do not lower security to bypass pull errors

Do not switch to mutable tags/anonymous registries or disable signature policies. Fix CA trust, IAM scopes, registry replication, platform manifests, and capacity properly.

## 29. Rollback and security risk acceptance

| Option | Benefit | Risk |
|---|---|---|
| Revert to vulnerable image A | May restore service quickly | Reopens CVE and exposure |
| Roll back to patched image C | Preserves security and availability | Must be prepared in advance |
| Forward-fix B' | Fixes regression while keeping patch | Requires fast testing and compatibility assurance |
| Temporarily disable exposed feature | Reduces attack surface | May degrade functionality |
| Blue-green with patched green | Controlled traffic switch | Capacity/schema/consistency concerns |

Before release, define target SLOs, database/schema backward compatibility, protected fallback digests, and approving owners. After rollback, **verify actual `imageID`** and reopen remediation if vulnerable A was restored; exceptions require time bounds and mitigations.

## 30. Reasons "image patched" is still not DONE

1. **Wrong patch layer:** kernel/CRI/kubelet requires node upgrades, not an app image rebuild.
2. **Wrong package/version:** fixed version is not actually in the final artifact.
3. **Tag-only change:** new tag points to old image bytes or Pods were not recreated.
4. **Build cache:** binary copied from old builder/stale lockfile.
5. **Wrong architecture:** arm64 manifest un-scanned or still vulnerable.
6. **Incomplete workload scope:** CronJobs, old Jobs, sidecars, StatefulSet partitions still run A.
7. **Mismatched CI evidence:** scan, SBOM, and signature are not bound to the deployed digest.
8. **Incomplete rollout:** old replicas still serve while new replicas remain Pending.
9. **Registry unavailable:** cold pull fails, mirror lags, or image was deleted.
10. **No safe rollback:** B causes outage, reverting to A lacks security review.
11. **Unbounded exception:** VEX/ignore list lacks justification/expiry.
12. **No runtime observation:** only registry success exists, with no Pod `imageID` or SLO checks.

A ticket holding only "CI scan PASS" is **BUILD VERIFIED**, not **RUNTIME REMEDIATED**.
## 31. Prioritizing patches by risk and remediation deadlines

### 31.1. Do not queue solely by CVSS

When hundreds of findings arrive simultaneously, combine severity, real-world exploitation, public exposure, privileges, customer data, code reachability, fix availability, system criticality, and dependency ownership.

| Factor | Example question | Impact |
|---|---|---|
| Exploitability | Is there credible exploit code or a real exploit path? | Triage and rollout priority |
| Exposure | Does the Pod have a public endpoint or secret-read permissions? | Blast radius |
| Fixed version | Has the vendor released a patch for the exact distro/arch? | Remediation feasibility |
| Workload type | 24/7 service, batch job, or privileged agent? | Rollout plan |
| Business impact | Does an app crash during upgrade cause lost transactions? | Canary and fallback |
| Compensating controls | Is network/feature isolation proven? | Limits exposure while awaiting patch |

### 31.2. Remediation SLAs are organizational policy

An organization might choose 24–72 hours for critical internet-facing fixes when a patch exists, 7–14 days for high, and maintenance windows for medium. **These are process examples only**, not universal SLAs. Set deadlines by context, obtain security owner approval, and store evidence of discovery/patch-available/deploy-complete dates.

### 31.3. Tracking exposure window

`exposure_window` should track the period during which vulnerable workloads actually run (or remain reachable) until no affected instance remains—not just PR open-to-merge duration. Rebuild duration and canary time are only segments of the full cycle.

### 31.4. Patch exists but remains undeployed

If a new image sits in the registry for 10 days while production CronJobs/Deployments still run A, the ticket misses SLA. Report by **runtime coverage** and workload owner, not just CI artifact freshness.

## 32. When no vendor patch exists: mitigations and time-bound exceptions

### 32.1. Risk reduction avenues

- Restrict ingress/egress to the affected service.
- Disable the vulnerable feature or endpoint where supported by evidence.
- Run non-root, seccomp, drop capabilities, PSS, and immutable filesystems.
- Reduce ServiceAccount IAM, Secret mounts, and network permissions.
- Isolate the workload into an appropriate node/namespace/cluster tier.
- Reject untrusted input or enforce application-layer validation.
- Monitor runtime events and heighten abuse-signal detection.
- Replace the component/provider if no fix exists and business allows.

### 32.2. Exception records must be specific

```yaml
# ILLUSTRATIVE: not a Kubernetes resource.
exception_id: SEC-EXAMPLE-001
advisory: CVE-20XX-XXXX
affected_image_digest: sha256:<affected-digest>
environment: production
service_owner: orders-platform
security_approver: sec-review
reason: no_vendor_fix_available
temporary_controls:
  - restricted_ingress
  - limited_workload_identity
expiry: "2027-01-31"
reevaluate_on:
  - vendor_fix
  - new_exploit
  - architecture_change
```

Disallow wildcard exceptions spanning all images or all CVEs. Require expiry, owner, evidence, next check, and re-evaluation triggers when new advisories or active exploits emerge.

### 32.3. Do not use VEX as a substitute for risk acceptance

VEX states affected status by reason and subject; if affected with no fix available, it must reflect that accurately. Never mark `not_affected` merely to pass a scanner gate.

## 33. Protecting emergency patches from supply-chain shortcuts

A severe CVE creates pressure to deploy quickly—precisely when attackers may exploit runners, dependency mirrors, or signers.

### 33.1. Least privilege even during emergencies

- Protected branches/workflows, reviewed under emergency approval.
- Ephemeral builders or isolated runners.
- Short-lived registry tokens with minimal push/read scope.
- Never copy signing keys into builder containers.
- Base image digests from approved registries/vendors.
- Scan + SBOM + signature per policy; any exception must be timeboxed and audited.
- Never execute unsigned shell scripts from the internet.
- Never disable admission just to push a hotfix.

### 33.2. "Emergency" does not allow deploying ambiguous tags

Moving fast still allows immutable digests, provenance, basic functional tests, and limited canaries. Missing critical checks must be accepted by the risk owner and followed up post-emergency.

### 33.3. Distinguish rollback from key compromise

If a signing identity or CI runner is suspected of compromise, merely rolling back an image does not make old signatures trustworthy. Invalidate/revoke compromised credentials, review artifacts signed during the affected window, and restore a trusted build pipeline before releasing.

## 34. Patch management for images with privileged components

Not all images in a cluster share the same rollout profile.

### 34.1. Standard applications

RollingUpdate is usually sufficient if stateless, backed by readiness/replicas and backward compatibility. Still verify service data/secret permissions and runtime digests.

### 34.2. CNI/CSI/runtime monitoring DaemonSets

System component images hold host mounts, capabilities, `privileged`, or broad Kubernetes API access. Patching requires the platform owner, canary node pools, fallback manifests, and assessment of network/storage/telemetry outages. Do not let application teams edit these.

### 34.3. Control-plane/managed components

Some managed Kubernetes components are controlled by the cloud provider; owners cannot rebuild those images themselves. Use supported upgrade paths/vendor SLAs, provider advisories, posture inventories, and acceptance evidence rather than faking image patch status.

### 34.4. GPU drivers/kernel and device plugins

Rebuilding a device plugin container can patch user-space plugin code but does not patch kernel GPU drivers/firmware. Host changes require a node lifecycle/maintenance plan and hardware compatibility testing.

### 34.5. Node pools still holding vulnerable images after app patching

Vulnerabilities in the host OS, runtime, or daemons require a separate inventory. Do not close platform remediation because the application image scanner turned green.

## 35. Operational impact: capacity, startup, network, and data

### 35.1. Larger images slow rollouts

Changing base images can trigger fleet-wide cache misses, pulling large layers from the registry and consuming network egress and disk. Measure cold pulls on fresh nodes, registry throughput, allocatable node disk, and mirror behavior.

### 35.2. RollingUpdate needs headroom

`maxSurge: 1` requires sufficient CPU/RAM quota and scheduler capacity for the extra Pod. If a node pool is full, rollouts can stall despite an urgent CVE. Maintain buffers/autoscalers and trusted node labels/taints rather than lowering isolation to move faster.

### 35.3. Stateful workloads with data constraints

Database schema migrations or PVC data formats may not be backward-compatible with image A. Define separate app/schema deployment phases, checkpoints/backups, quiescing, and rollback constraints before release.

### 35.4. Pre-pulling reduces time but does not replace verification

Pre-pulling approved images via platform workflows can help cold starts; it does not update Pods, replace `imageID` checks, bypass signature policies, or justify turning into an arbitrary privileged DaemonSet.

### 35.5. Weighing cost against downtime/risk

The cost of rebuilds, tests, and extra replicas can be smaller than the expected impact of exposure or an outage. Track lead time, rollout error rates, engineering toil, bandwidth, and security exception duration to improve the pipeline.
## 36. Patch policy as code: requirements that must be machine-checked

A policy should distinguish **cannot deploy** from **pending review** rather than relying solely on scanner exit 0/1.

### 36.1. Illustrative policy intent

```yaml
# PSEUDOCODE, not an executable admission engine configuration.
image_remediation_gate:
  require:
    - protected_source_revision
    - approved_base_digest
    - immutable_release_digest
    - sbom_for_output_digest
    - current_vulnerability_scan
    - trusted_signer_and_provenance
    - functional_test_pass
    - no_unreviewed_critical_findings
  platform_support:
    - linux/amd64
    - linux/arm64
  deny:
    - latest_tag_without_digest
    - unsigned_image
    - unapproved_image_registry
    - missing_scanner_inventory
    - wildcard_cve_exception
  exception:
    required_fields: [id, finding, subject_digest, owner, reason, expiry]
  deployment:
    require_actual_runtime_digest_evidence: true
```

This represents **policy intent**; do not apply directly to Kubernetes/Gatekeeper/Kyverno/CEL or CI. Admission checks artifact/Pod requests, while verifying runtime rollouts requires an independent verification system; do not assume admission can wait for an entire Deployment to become ready and new Pods to run.

### 36.2. Positive/negative tests

- Approved image B with SBOM/scan/signature and digest → PASS.
- Unsigned image or mutable tag containing only `latest` → DENY.
- Unfixed critical CVE with an approved, unexpired exception → HOLD/ALLOW per audited policy.
- Empty scanner output due to parser error → FAIL, never counted as "0 vulnerabilities."
- Multi-arch index with an un-scanned child → HOLD.
- CI report signed for digest B while PodSpec points to A → DENY/FAIL.

### 36.3. Exceptions must be narrower than release scope

Scope exceptions strictly by image digest + CVE/Package + environment + expiry. For a new release digest C, an exception for B must not automatically carry over without re-evaluation. Avoid rules like "ignore all CVEs for repository X."

## 37. Vulnerability intelligence and post-release re-scanning

### 37.1. Two independent types of change

1. **Artifact changes:** base/dependency updated and rebuilt, yielding a new digest.
2. **Knowledge about the artifact changes:** new vulnerability DB/advisories appear even though the image digest did not change.

Thus an image scanned PASS at release can generate new findings next week without any build occurring. This **does not mean the image bytes changed**, rather that new risk intelligence requires triage/rebuild when a fix exists.

### 37.2. Re-scanning immutable digests

A registry scanner or scheduled pipeline can re-scan **the exact running digest**, map findings to owners/Pod UIDs, compare advisories/fixed versions, and open patch PRs. No tag change is needed for new findings to appear.

### 37.3. Why scanning a local image tag is insufficient

A local tag may differ from the registry release digest or be built for a different platform. Store scanner source, digest, architecture, and DB timestamp. Do not rely on cached dashboard scans of unknown age.

### 37.4. SBOM matching does not replace deployment inventory

Matching SBOMs against CVEs helps find affected artifacts; you still need the link from registry digest→workload desired state→actual runtime Pods to establish exposure and remediation ownership.

## 38. End-to-end evidence and chain-of-custody

An independent reviewer should be able to reconstruct the decision from stored records rather than trusting chat messages or isolated screenshots.

### 38.1. Evidence pack

| Item | Example fields |
|---|---|
| Finding | Advisory ID, package, fixed version, distro/arch |
| Source patch | PR link, commit SHA, reviewer |
| Build | CI run ID, builder identity, base/lock input digests |
| Artifact | OCI index digest + per-platform child digests |
| Security | SBOM subject, scanner DB timestamp, findings, VEX/exceptions |
| Integrity | Signature verification, signer/issuer/provenance |
| Tests | Functional, security, multi-arch test IDs |
| Deployment | GitOps commit, rendered manifest, rollout revision |
| Runtime | Pod UID, namespace, container name, node, `imageID` |
| Health | Readiness, SLO metrics, business KPIs |
| Closure | Scope, exceptions, remaining exposure, security owner signoff |

### 38.2. Record timestamps in UTC

Build timestamps, scanner DB updates, merges, staging rollouts, production cutovers, Pod terminations, and ticket closures should use UTC and trusted clocks. Exposure windows can be measured up to when **the last vulnerable Pod stops running**, not PR merge time.

### 38.3. Do not store secrets in evidence

Avoid `kubectl get secrets -o yaml`, raw auth headers, private keys, or tokens in build logs or environment snapshots. Use sanitized audit trails and an evidence store with access control, retention, and checksums.

### 38.4. Signatures do not replace all QA

Signed artifacts can still contain regressions or CVEs if the signer trusts a compromised source/builder. Verify signer trust policy, provenance, scanner findings, and runtime health together in the release evidence.

## 39. Safe failure-injection testing

### 39.1. Do not use real exploits

To test a patch pipeline, create a **synthetic finding** for `libexample` and versions `2.0.1→2.0.2` in a fixture. Mark expected fail/pass by version in a synthetic SBOM. There is no need to pull malware-laden vulnerable images or send exploit payloads against services.

### 39.2. Negative release gates

- Inject a fixture scanner result with an unapproved critical finding → pipeline HOLD.
- Simulate signature verifier returning invalid → promotion DENY.
- Bind scan to digest B while manifest references digest C → mismatch FAIL.
- Omit arm64 SBOM → platform coverage FAIL.
- Simulate rollout leaving an old Pod behind → runtime verification FAIL.
- Unknown actual `imageID` → NOT VERIFIED, never auto-PASS.
- Roll back to vulnerable A → reopen ticket and trigger security review.

### 39.3. Health failure simulation

In staging, use an app fixture returning readiness failure; the controller must not promote the rollout just because the build succeeded. Never intentionally break production availability or weaken PodDisruptionBudgets to test.

### 39.4. Test evidence

Store test ID, action/fixture, expected outcome, observed output, CI policy version, timestamps, artifact digest, reviewer, and issue link. Never use a "green" screenshot lacking metrics and identity.

## 40. Troubleshooting: build, scan, registry, or runtime fault?

| Symptom | Layer to inspect | Remediation path |
|---|---|---|
| Scanner still reports CVE after rebuild | Fixed version/base/lock | Check final image SBOM and vendor advisory |
| New digest but old package | Build cache/lockfile | Rebuild the right stage, check package DB/binary |
| Scanner reports 0 packages | Coverage/tool error | Fail gate, fix scanner config |
| Only amd64 clean, arm64 vulnerable | Multi-platform | Rebuild child, test per-arch |
| Signature verify fails | Identity/subject/registry copy | Check signer, attestations, artifact subject |
| Registry push succeeds, staging pull fails | IAM/TLS/manifest | Check namespace pull identity/CA |
| New Deployment Pod Pending | Capacity/taints/quota | Scheduler events and approved node pool |
| New Pod ImagePullBackOff | Registry/reference | Image digest existence, mirror, token scope |
| New Pod CrashLoopBackOff | Runtime compat | Entrypoint, app logs, libraries, non-root |
| New Pod Running, NotReady | App health/dependency | Probes, service dependencies, configuration |
| Rollout status PASS but scanner still finds CVE | Actual variant/scope | `imageID`, SBOM, all containers |
| GitOps reverts patch | Source-of-truth drift | Protected commit and reconciliation |
| CronJob new jobs still vulnerable | Job template not updated | Update CronJob and inspect new Jobs |
| Old StatefulSet ordinal still A | Partition/strategy | Controlled stateful rollout |
| Rollback restores CVE | Release risk | Reopen finding, apply mitigation/forward fix |
| Node kernel CVE unchanged | Wrong patch layer | Platform node OS/kernel rotation |
| App performance degraded | Functional regression | Canary metrics, profiling, safe fallback |
| Registry tag looks fixed but digest is A | Mutable tag/image policy | Pin and verify digest |
| Missing `imageID` in Pod status | Container not yet created/CRI gap | Wait/check phase, do not infer PASS |

### 40.1. Diagnostic order

1. Does the finding have a real patch and fixed version for the exact distro?
2. Were source/base/lockfiles updated in the right build stage?
3. Which digest and multi-arch children did CI build?
4. Are SBOM/scan/signature/provenance bound to the same digest?
5. Did registry promotion preserve the exact artifact?
6. Did GitOps/rendered manifests update the desired image?
7. Did the controller create new Pods and are they ready?
8. Does actual `imageID` belong to the approved image/index/child digest?
9. Do CronJobs, StatefulSets, sidecars, and other clusters still run A?
10. Have SLOs/incidents/exceptions been handled and evidence stored?

### 40.2. Avoid fixing the wrong layer

`ImagePullBackOff` is not a reason to enable `privileged`. Kernel CVEs are not patched by changing a Docker base. An empty scanner response is not 0 CVEs. An old Pod still running A does not prove CI build B failed; fix the Pod template and rollout properly.
## 41. Case study 1 — `latest` tag changed, yet workloads stay vulnerable

**Context:** A team builds image B with a fixed package and pushes `orders-api:latest`. They assume all Pods using `latest` will pick up the new version. Two nodes remain on image A; no rollout occurred.

### 41.1. Why?

An image tag is a mutable reference in the registry, not an instruction to update running containers. Because the Deployment template did not change, no new ReplicaSet was created. Existing Pods keep running the bytes they started with; new Pods may resolve tags or caches differently depending on pull policy.

### 41.2. Consequences

- A single Deployment can run multiple runtime digests at different times.
- Registry tag scanners report B clean while a Pod still runs A.
- Investigations struggle to identify exact running images if tags were overwritten.
- Tag-based rollbacks are hard to reproduce and may lose evidence.

### 41.3. Remediation

1. Resolve, scan, sign, and pin immutable digest B.
2. Open a change in the source-of-truth Deployment Pod template.
3. Roll out with canary/health gates; do not just push a tag.
4. Verify actual `imageID` across all Pods, linking back to OCI index/children.
5. Check Job/CronJob/sidecar images as well.
6. Record old A retirement time and store immutable evidence.

**Lesson:** Changing a registry tag does not prove a patch reached runtime.

## 42. Case study 2 — Base updated, yet Go binary remains vulnerable

**Context:** A Go app builds a static binary from an old version of module `example.org/libfoo`. The team updates the runtime base digest; OS package scans show zero findings, yet the application SBOM still lists the vulnerable module.

### 42.1. Root cause

The module containing the code was linked into the binary during the **builder stage**. Changing the final base does not recompile with the fixed module. Build caching can also restore an artifact from a stage whose inputs did not change.

### 42.2. Investigation

- Determine whether the package comes from a Go module, OS package, or embedded source.
- Compare `go.mod/go.sum`, source revision, and binary artifact hash.
- Inspect builder stage/toolchain/CGO/static vs. dynamic link mode.
- Use a scanner/SBOM supporting application dependency inventory.
- Identify the actual runtime digest and platform variant.
- Check scanner DB/advisories and any false positives/backports.

### 42.3. Remediation

Upgrade the module to the fixed version, run unit/integration tests, rebuild both the binary and final image, generate the SBOM, scan output, sign/promote the digest, deploy, and verify all Pod `imageID`s. Do not treat a newer base as proof the Go module was patched.

**Lesson:** The patch must reach the bytes of the vulnerable component itself.

## 43. Case study 3 — AMD64 patched, arm64 still carries the CVE

**Context:** CI cross-builds a multi-arch OCI index. The `linux/amd64` child uses the new base digest, but the arm64 job was not re-run and keeps the old dependency. The scanner only inspected one platform and reported PASS.

### 43.1. What went wrong

An OCI index can reference multiple child manifests. While the index carries one digest, actual patch status must be verified **for each child platform**. ARM nodes pull the still-vulnerable child when starting Pods.

### 43.2. Remediation

1. Inventory architectures across Nodes and target workloads.
2. Resolve index→child manifest digests.
3. Rebuild/test/scan/SBOM on every supported platform.
4. Verify signers/provenance for the index and child artifacts per policy.
5. Canary on real arm64 nodes or equivalent staging.
6. Verify runtime `imageID`/Node architecture correlation.
7. Hold release if a critical platform remains unverified.

**Lesson:** Multi-arch patch completeness cannot be inferred from a single amd64 scan.

## 44. Case study 4 — Security hotfix rolled back to the old CVE

**Context:** Image B patches a TLS CVE but breaks DB connections due to dependency compatibility. Rollout sees elevated 5xx rates and triggers `rollout undo` back to image A. The system still closes the ticket based on the CI report.

### 44.1. Conflict

Functional rollback may be necessary to protect availability, but reverting to vulnerable digest A **reintroduces security exposure**. Closing the ticket without risk acceptance and compensating controls is wrong.

### 44.2. Options

- Prepare a safe, patched, tested fallback C.
- If C is unavailable, apply temporary risk mitigations (feature/ingress restrictions) with owner/expiry.
- Forward-fix B' to restore app compatibility.
- Analyze missing root-cause tests, e.g., TLS handshakes, CA bundles, DB drivers.
- Verify actual Pod `imageID` after rollback, not just controller revision.
- Reopen the remediation ticket and report the new exposure window.
- Check whether database migrations are backward-compatible.

**Lesson:** Rollbacks must be evaluated for both SLO impact and security state.

## 45. Case study 5 — Image scanner clean, yet node kernel remains vulnerable

**Context:** The platform has a CVE affecting the container runtime/kernel. The app team updates the Debian base, builds a new image, and concludes the service is patched. Node OS, kubelet/containerd, and the kernel remain on the affected version.

### 45.1. Layer confusion

An application container image holds user-space packages and app binaries; the Linux kernel and container runtime reside primarily on the **host/node**. Changing a Docker base does not patch the kernel/CRI.

### 45.2. Right actions

1. Identify affected components and preconditions from the advisory.
2. Inventory Node OS/kernel/containerd/kubelet/architecture.
3. Assign the platform owner to roll out approved node OS/CRI patches/upgrades.
4. Cordon/drain/rotate nodes per availability and PDB runbooks.
5. Verify kernel/container runtime versions after reboot/rotation.
6. Verify network/storage agents, eBPF/PodSecurity, and workload readiness.
7. Reconcile node patch evidence alongside app image patch evidence.
8. Never close a node-level ticket based on an image scanner.

**Lesson:** Fix the right layer; image rebuilds address image vulnerabilities but do not replace node hardening.
## 46. Lab A — Mapping a synthetic CVE to images and runtime workloads

> **Type:** offline inventory; no production registry access, no pulling vulnerable images or running exploits.

### 46.1. Synthetic data

An advisory `CVE-20XX-XXXX` states package `libexample` version `2.0.1` is affected and `2.0.2` is patched in distro `distro-x`. Inventory:

| Artifact | Image digest | Package | Where used |
|---|---|---|---|
| orders-api | A1 | 2.0.1 | Deployment/orders-api (3 Pods) |
| orders-worker | A2 | 2.0.1 | CronJob/orders-cleanup |
| event-proxy | A3 | 2.0.2 | Sidecar Deployment/events |
| orders-api-arm64 | A4 | 2.0.1 | Deployment/orders-api (arm64 pool) |
| kubelet node | Node binary | n/a | Platform component |

### 46.2. Exercises

1. Identify the artifacts requiring rebuild.
2. Separate image package vulnerabilities from node-level patches.
3. Identify owners for the Deployment and CronJob.
4. Set expected fixed versions for the **exact distro**.
5. Explain why scanning image A1 does not represent A4.
6. Design evidence fields proving the last affected Pod left runtime.
7. Identify what cannot be asserted from registry inventory alone.

### 46.3. Answers

A1, A2, and A4 require patching per the finding; A3 is unaffected based on the assumed version. The kubelet node binary is not an in-image package under this scenario; track separately if an advisory applies. Requires source changes, CI rebuilt digests B1/B2/B4, SBOM/scans, and actual Pod/template mapping. Do not conclude A2 is clean if the CronJob template has not been updated.

### 46.4. PASS criteria

Table includes artifact digest, architecture, package identity, workload/Pod owner, patch plan, and VERIFIED/NOT VERIFIED status; never treat one tag as the entire scope.

## 47. Lab B — Dockerfile patch review and guarding against cache assumptions

> **Type:** static review; Docker daemon access not required.

### 47.1. Faulty Dockerfile

```dockerfile
# DIGESTS ARE PLACEHOLDERS, DO NOT USE FOR REAL BUILDS.
FROM registry.example.invalid/build/go@sha256:<old-builder-digest> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN go build -o /out/orders-api ./cmd/server

FROM registry.example.invalid/runtime/base@sha256:<old-runtime-digest>
COPY --from=build /out/orders-api /app/orders-api
ENTRYPOINT ["/app/orders-api"]
```

A CVE exists in a Go module linked into the binary; the app also uses a runtime base containing another vulnerable OS package.

### 47.2. Tasks

- Identify the two independent patch locations.
- Select an updated Go module version/lockfile and an approved runtime base digest.
- Explain why changing only the second `FROM` is insufficient.
- Propose CI checks ensuring the build stage does not copy stale artifacts.
- Add a numeric non-root user, base image approval, and provenance.
- Specify input hashes/versions to record in the build record.
- If the binary requires dynamic libc, what should be tested on the new runtime base?

### 47.3. Answers

Bump dependencies in `go.mod/go.sum` and rebuild the binary with a trusted builder; update the final base digest to one with the fixed package; scan both the final image and app components. Verify compile/link mode, CA certificates, UID/permissions, startup, and integration. Use build caching only if keys cover all inputs; when in doubt, perform a controlled clean rebuild and check the binary hash.

### 47.4. PASS criteria

Reviewer can point to the exact byte source of each vulnerability, prove the fixed version in the final artifact, and tie the output digest to CI/provenance. Never rely on "new digest" as sole evidence.

## 48. Lab C — Negative scanner gate and approved exceptions

> **Type:** offline JSON/YAML fixture processing; no internet scanner or real CVE image pulls required.

### 48.1. Fixture

```yaml
# Simulated scan result — not a Trivy/Grype schema.
artifact: sha256:<candidate-digest>
scanner:
  name: synthetic-scanner
  db_timestamp: "2026-12-14T00:00:00Z"
findings:
  - id: CVE-20XX-XXXX
    package: libexample
    installed_version: "2.0.1"
    fixed_version: "2.0.2"
    severity: CRITICAL
    exception_id: null
policy:
  block_unreviewed_critical: true
```

### 48.2. Tasks

1. Predict the promotion gate verdict for this artifact.
2. Test changing `installed_version` to `2.0.2` and verify the policy passes *if* the scanner detects the fix for the right distro.
3. Test what happens when the scanner returns an empty file/error: PASS or FAIL?
4. Test an exception lacking expiry/owner.
5. Test an exception scoped to a different digest.
6. Verify scanner DB timestamp and source advisory.
7. Explain why a CVE with an empty `FixedVersion` still requires triage.

### 48.3. Answers

A critical finding without an exception → HOLD/DENY. A verified fixed installed version → finding may clear within scope. Scanner error/empty inventory → FAIL or UNKNOWN, never PASS. Exception missing owner/expiry/subject scope → DENY. No fixed version → time-bound mitigation/risk decision, do not assume a rebuild fixed it.

### 48.4. Evidence

Store policy version, input fixture hash, expected vs. observed status, exact digest, reviewer, and denial reason. This test is **policy validation**, not proof that a real scanner scanned an image.
## 49. Lab D — Comparing before and after SBOMs around a rebuild

> **Type:** synthetic data analysis. Do not download malware or real vulnerable packages.

### 49.1. Synthetic SBOM

```json
{
  "old": {
    "image": "sha256:old-example",
    "platform": "linux/amd64",
    "components": [
      {"name": "libexample", "version": "2.0.1", "type": "os-package"},
      {"name": "crypto-helper", "version": "1.3.0", "type": "app-dependency"}
    ]
  },
  "new": {
    "image": "sha256:new-example",
    "platform": "linux/amd64",
    "components": [
      {"name": "libexample", "version": "2.0.2", "type": "os-package"},
      {"name": "crypto-helper", "version": "1.3.1", "type": "app-dependency"}
    ]
  }
}
```

This is a teaching data structure, not an SPDX or CycloneDX standard. Digest strings like `sha256:old-example` are not valid real image references.

### 49.2. Tasks

- Compare version deltas and verify fixed versions against relevant advisories.
- Record the SBOM subject digest for the target platform.
- Check total component count and unexpected packages.
- Show how losing components from an SBOM due to scanner/parser errors can create false cleans.
- If the app has a statically linked binary while the SBOM only lists OS packages, what must be checked?
- If the scanner DB updates after rebuild, how should findings be compared fairly?

### 49.3. Answers

The patch candidate shows new OS and app library versions in the fixture; this is only **inventory evidence**, not proof of actual bytes, tests, or Pod runtime. Require signed SBOM/output digests, source advisories, final artifact scans, multi-arch checks, and runtime verification.

## 50. Lab E — Finding missed deployment paths in manifest reviews

> **Type:** offline manifest inspection or Helm/Kustomize rendering on an authorized lab repo. Do not modify production.

### 50.1. Fixture

```yaml
# Illustrative manifest snippets.
deployment:
  name: orders-api
  container_image: registry.example.invalid/orders/api@sha256:<patched-B>
  init_image: registry.example.invalid/util/init@sha256:<old-A>
cronjob:
  name: orders-cleanup
  image: registry.example.invalid/orders/cleanup@sha256:<old-A>
statefulset:
  name: orders-db-proxy
  container_image: registry.example.invalid/db/proxy@sha256:<patched-B>
  sidecar_image: registry.example.invalid/util/agent@sha256:<old-A>
```

### 50.2. Tasks

1. List all containers still running A.
2. Identify controller templates needing separate PRs.
3. Explain why pushing B or rolling out the Deployment does not change already-created CronJob Jobs.
4. Note which resources must be tested as init/sidecar resources with different security owners.
5. Design a rule finding images without pinned digests in rendered output.
6. Check staging/prod overlays and secondary clusters.
7. If old A is a different image that does not contain the CVE, identify affected components before forcing an upgrade.

### 50.3. Answers

The init image, CronJob image, and sidecar image still reference A per the fixture; verify whether each artifact carries the affected finding, then patch the appropriate source/template. **Do not assume every "old" image shares the same CVE.** Source-of-truth and runtime workload mappings are separate evidence.

## 51. Lab F — Kubernetes API dry-run to safely validate Pod templates

> **Environment:** platform-authorized `patch-lab` namespace; run server-side dry-run or offline schema/policy validation only. Do not create real Pods in this lab.

### 51.1. Preparation

From section 20, save the Deployment manifest to `orders-patch-lab.yaml`, replacing the placeholder image digest with an actual approved test image if required by admission. Ensure namespace, ServiceAccount, labels, and resources match the environment.

### 51.2. Commands

```bash
kubectl config current-context
kubectl auth can-i create deployments -n patch-lab
kubectl apply --dry-run=server -f orders-patch-lab.yaml
```

### 51.3. Tasks

- Check schema/Pod Security/registry admission for the submitted manifest.
- Inspect `spec.template`: image digest, serviceAccount, securityContext, probes, resources.
- Check whether init/sidecar containers already pin digests.
- Explain why dry-run creates no ReplicaSet, pulls no images, and modifies no Pods.
- If admission denies an unsigned image, choose the right trust-source fix.
- Set expected results and save sanitized output for review.

### 51.4. Answers

Server-side dry-run only proves API request/validation and admission checks that apply during dry-run. It does not prove runtime digest, rollout health, or package fixes. Acceptance requires creating a deployment **in an authorized lab** and observing actual Pod status alongside scanner evidence.

### 51.5. PASS criteria

Manifest is valid for the target namespace and policy, image digest is pinned, no disallowed `privileged`/`hostPath` fields exist, and server-side dry-run passes. Do not infer from PASS that production remediation is DONE.
## 52. Lab G — Reconciling desired images with runtime `imageID`

> **Type:** read-only in sandbox or using a JSON fixture. Requires no `kubectl exec` or Secret read permissions.

### 52.1. Synthetic data

```json
{
  "approved_image": "registry.example.invalid/orders/api@sha256:B-index",
  "platforms": {
    "linux/amd64": "sha256:B-amd64",
    "linux/arm64": "sha256:B-arm64"
  },
  "pods": [
    {"uid":"pod-001","node_arch":"amd64","spec_image":"sha256:B-index","actual_imageID":"sha256:B-amd64","ready":true},
    {"uid":"pod-002","node_arch":"arm64","spec_image":"sha256:B-index","actual_imageID":"sha256:B-arm64","ready":true},
    {"uid":"pod-003","node_arch":"amd64","spec_image":"sha256:A-old","actual_imageID":"sha256:A-old","ready":true}
  ]
}
```

Digest values are **teaching tokens**, not valid OCI digests. Real systems require actual registry manifest mapping.

### 52.2. Tasks

1. Count Pods running image A vs. B.
2. Distinguish index B from child digests `B-amd64`/`B-arm64`.
3. Why do Pods 001/002 have an `actual_imageID` differing from literal `spec_image` yet still qualify as valid?
4. Can remediation be closed while Pod 003 still runs and serves traffic?
5. What data about Service endpoints, Pod owners, and rollouts is needed to assess exposure?
6. If `imageID` is empty because the container has not started, what is its status?

### 52.3. Answers

Two Pods match approved index B via platform child mapping; Pod 003 still runs A. Do not close the ticket while Pod 003 remains in affected scope/active. A missing `imageID` is NOT VERIFIED; check phase, pull errors, and controller rollout. Comparing literal strings alone can falsely fail Pods 001/002.

### 52.4. Read-only commands if a Pod sandbox is available

```bash
kubectl -n patch-lab get pods -l app=orders-api -o wide
kubectl -n patch-lab get pods -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.uid}{"\t"}{.spec.nodeName}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

This output is compact and requires an enriched join by container name and node architecture in real release verification; do not treat multiple `imageID`s as all belonging to the main container.

## 53. Lab H — Verifying multi-arch patch completeness

> **Type:** OCI index fixture analysis; do not build real images without an authorized build lab.

### 53.1. Evidence table

| Platform | Builder result | Fixed libexample | Scan | Functional smoke |
|---|---|---|---|---|
| linux/amd64 | digest B1 | 2.0.2 | PASS | PASS |
| linux/arm64 | digest B2 | 2.0.1 | FAIL | NOT RUN |
| linux/s390x (not deployed) | None | N/A | N/A | N/A |

### 53.2. Tasks

- Decide whether index B is eligible for promotion to clusters having amd64 and arm64.
- Explain why `linux/s390x` status is N/A if that platform is not served.
- State the difference between an index digest and platform manifest digests.
- Design a plan to fix arm64: approved base, build, scan, tests, and production arm64 node canary.
- Set an admission/release gate for missing platform evidence.
- If only sensitive arm64 nodes exist without a patched image, what should be done?

### 53.3. Answers

**HOLD.** Arm64 remains vulnerable and untested. Build/release the right child and collect evidence on the matching hardware/architecture, then verify the new index B and Pods. If unfixable immediately, apply a time-bound mitigation/exception or pause the workload per risk review rather than letting the scheduler shift onto untrusted pools as a workaround.

### 53.4. PASS

All **supported/in-scope platforms** have fixed versions and are scanned, signed, and tested; actual Pods map to verified child manifests. Do not demand simulating platforms that are never deployed.

## 54. Lab I — Drill: rollout failure and rollback to a vulnerable image

> **Type:** tabletop; do not run `rollout undo` against real workloads.

### 54.1. Scenario

Release A has a CVE affecting its TLS parser. Release B is patched but causes 12% 5xx errors in canary. Release C is an older patched build that passed security and functional tests previously, though database compatibility must be checked. The team has 15 minutes to decide.

### 54.2. Tasks

1. Decide whether to pause the rollout immediately.
2. Investigate the source of 5xx errors and functional rollback feasibility.
3. Compare security across A, B, and C; do not trust C blindly if scan evidence is stale.
4. Assess whether DB/schema migrations are reversible.
5. Set compensating controls if returning to A is forced.
6. Identify who is authorized to grant emergency risk acceptance.
7. Record the ticket/expiry and schedule for forward-fix B'.
8. Verify actual Pod `imageID` after traffic switches.
9. Reopen the finding if C or A remains vulnerable.
10. Issue GO/HOLD/ROLLBACK with supporting evidence.

### 54.3. Suggested answer

**Pause** the canary and investigate 5xx errors. Select C only if verified against current threat intelligence and DB compatibility; otherwise resolve B via forward-fix/mitigation with business continuity and security owner sign-off. Never silently roll back to A. Record the SLO/traffic/Pod digest timeline.

### 54.4. Lesson

A safe patching plan prepares a security-verified fallback release rather than merely keeping old release A in history.

## 55. Lab J — End-to-end tabletop: from advisory to ticket closure

> **Type:** process drill; do not download exploits or touch production registries.

### 55.1. Scenario

An advisory confirms `libexample` fixed version `2.0.2`. Three production services run image A across Deployment, CronJob, and StatefulSet sidecars on amd64/arm64 nodes. The scanner reports 7 affected digests. One old Pod still serves traffic after deployment.

### 55.2. Team tasks

1. Classify the advisory, affected ranges, and patch owners.
2. Map scanner findings and SBOMs to image digests/platforms.
3. Inventory Pod/Job/controller scope and data sensitivity.
4. Set deadlines by risk and fixed-version availability.
5. Create PRs updating appropriate base/lockfiles.
6. Design protected CI with source commit and builder identity.
7. Build/scan/SBOM/attest/sign per-platform digests.
8. Test functional, security, non-root, and rollout readiness.
9. Promote the exact signed artifact to the target registry.
10. Update GitOps/Helm/Kustomize sources across all workload templates.
11. Stage rollout/canary; monitor old/new Pods, metrics, and image pulls.
12. Resolve the old Pod still serving traffic per owner/rollout plan.
13. Verify Pod UID→Node→`imageID`/index/child digest for all targets.
14. Verify CronJob future jobs, stateful partitions, and sidecars.
15. Record residual risks/exceptions for anything incomplete.
16. Close the ticket only once runtime evidence and business/security sign-offs are complete.

### 55.3. Expected evidence pack

```text
CVE + vendor advisory + fixed version
Affected package/ecosystem/architecture matrix
Old digests A1..A7 and impacted runtime workloads
Source PR/commit, new base/lockfile, builder identity
New OCI index and per-platform child digests
SBOM/scan/signature/provenance for exact artifacts
Test logs and positive/negative policy gate results
GitOps revision + Kubernetes rollout status
Pod UID/Node/container imageID inventory
Last vulnerable active Pod termination timestamp
SLO/health confirmation and residual exception status
Ticket reviewer/approver/closure time
```

### 55.4. PASS/HOLD evaluation

- **PASS:** 7/7 affected digests addressed within scope, zero active vulnerable Pods, all platform artifacts verified, SLOs met, exceptions properly approved.
- **HOLD:** active Pod A remains, arm64 un-scanned, CronJob template on A, signature mismatch, or scanner errored.
- **BLOCK:** unauthorized registry mutation detected, CI signer compromise, or unverifiable runtime identity; trigger incident investigation.

### 55.5. Practical takeaway

The key result is not "we ran 16 steps," but that each step has reproducible tests/evidence and misses no boundary along source→artifact→runtime.
## 56. Operational runbook: patching images end to end

### 56.1. Roles and timing

| Stage | Responsible owner | Decision |
|---|---|---|
| Advisory triage | Security + service owner | Affected? Severity, scope, deadline |
| Base/dependency change | Application + platform engineer | Fixed version/approved source |
| CI rebuild/scan | Build platform + security controls | Does the artifact have sufficient evidence? |
| Release approval | Service owner + security/SRE | Risk/availability GO/HOLD |
| Staging test | QA/platform/SRE | API, database, TLS, non-root, performance |
| Production rollout | SRE/authorized GitOps | Canary, capacity, SLO, and stop conditions |
| Runtime verification | Platform + security automation | Are all affected Pods now patched? |
| Closure | Security owner + service owner | Evidence, residual risk, date |

### 56.2. Illustrative emergency patch timeline

1. T0: Security receives advisory and determines affected/fixed versions.
2. T1: Inventory old image digests, architectures, and workload/Pod owners.
3. T2: Protected PR updates base/lockfiles; reviewers sign off.
4. T3: CI generates image index/child digests, SBOM/scan/signature/provenance.
5. T4: Staging functional/security tests and smoke tests on representative platforms.
6. T5: Release approval; canary rollout governed by SLO/error budget.
7. T6: Promote full rollout; monitor traffic/health and old Pods.
8. T7: Runtime verification across all target workloads/architectures/sidecars.
9. T8: Handle exceptions or flag HOLD if CVEs remain exposed.
10. T9: Close ticket with evidence pack and document lessons learned.

Milestones indicate sequence only, not fixed time commitments. Urgent security patches may use emergency workflows without dropping chosen identity/provenance/rollback requirements.

### 56.3. Stop conditions

- Scanner errors or report not bound to a digest.
- No fixed package exists yet pipeline claims patch complete.
- Missing SBOM/signature/approved signer.
- An architecture/node pool lacks a compatible artifact.
- Prod Pod `imageID` does not belong to the approved release.
- Unexpected privileged Pod/hostPath/security policy changes.
- Degraded canary SLO, incompatible DB schema, or Pods unready.
- GitOps drift or deleted registry digest.
- Rollback restores an active CVE without risk review.

### 56.4. No manual runtime "hot-patching"

Do not allow operators into Pods to run `apt upgrade` and declare them patched. Never disable PSA/admission, grant `cluster-admin` to deployers, or mount node runtime sockets just to deliver a patch. All changes must deploy via source-controlled image/Pod templates.

## 57. Misconceptions when rebuilding images to patch CVEs

| Misconception | What to actually verify |
|---|---|
| "Pushing a new tag updates Pods automatically." | Running Pods retain their startup image; a rollout is required |
| "Setting imagePullPolicy Always refreshes all containers." | Applies at container start/pull resolution, not running processes |
| "If the new tag says fixed, the patch is in." | Requires fixed package evidence and an immutable digest |
| "Rebuilding today automatically patches all dependencies." | Pinned bases/lockfiles may still be old |
| "Changing the base patches static binaries." | Binaries must be rebuilt with the fixed linked dependency |
| "apt-get update upgrades packages." | Only refreshes package indexes; fixed packages must be installed |
| "Image digest changed, so the CVE is gone." | Metadata changes also alter digests; verify SBOM/package versions |
| "Scanner reporting 0 CVEs is always good." | Parser/DB/inventory errors can produce false cleans |
| "A fresh scanner DB doesn't matter." | Findings depend on knowledge/advisories at scan time |
| "CVE has no fixed version, so just rebuild." | Rebuilding as-is creates no patch |
| "VEX is an arbitrary CVE ignore list." | Requires issuer, reason, subject, evidence, and review |
| "A signature proves the app isn't vulnerable." | Signatures prove integrity/identity, not vulnerability testing |
| "Having an SBOM eliminates supply-chain risk." | SBOMs have coverage limits and do not test reachability |
| "Scanning and deploying the same tag is enough." | Tags can change between check and use |
| "Scanning amd64 means arm64 is patched too." | Each child manifest has its own deps and must be verified |
| "Updating Deployment updates CronJobs and StatefulSets." | Controllers/templates are separate |
| "Main Pod is new; old init/sidecar doesn't matter." | Each container has its own image and CVEs |
| "Rollout status PASS proves zero CVEs remain." | Requires actual `imageID` across all workloads |
| "ImageID must equal the literal index digest." | CRI may return a platform child digest/different format |
| "Pod Ready means the scanner verified that artifact." | Readiness does not check vulnerabilities/signatures by default |
| "GitOps merge means the live cluster deployed." | Sync/health/reconciliation and Pod runtime must be checked |
| "Rollbacks don't affect security." | Can restore vulnerable images |
| "Node kernel CVEs are fixed by a new base image." | Requires host OS/kernel upgrades/rotation |
| "App-only vulnerability, so patch system DaemonSets freely." | System components require platform ownership and canaries |
| "If staging is green, all prod platforms will be green." | Production differs in arch/traffic/secrets/backends |
| "Deleting the image from registry stops Pods using it." | Existing processes can continue running cached bytes |
| "Clear container runtime cache to patch." | Update digests/rollouts properly; never purge layers of running Pods |
| "Using latest always gives new fixes." | Loses reproducibility and version control |
| "Skipping admission for emergency patches is normal." | Increases supply-chain risk; exceptions must be scoped/time-bound |
| "A green CI ticket means remediation is complete." | Complete only when runtime/coverage/evidence gates pass |

### 57.1. Three closing questions

**What was fixed?** Which fixed version/package/binary and per which advisory?  
**Which artifact was released?** Exact approved digest/index/children, and which scan/sign/provenance?  
**Where is it running?** Which Pod UIDs/Nodes/`imageID`s, and are any old digests or out-of-scope workloads left?

If any answer is missing, status should be `HOLD` or `NOT VERIFIED`, not `DONE`.
## 58. Checklist from CVE discovery to runtime image verification

### Threat model and inventory

- [ ] CVE advisory/source verified for the exact package/ecosystem/distro.
- [ ] Severity, exploitability, exposure, and business criticality triaged.
- [ ] Affected image repositories, exact digests, and platform architectures inventoried.
- [ ] Image digests linked to Deployments, StatefulSets, CronJobs, Jobs, and DaemonSets.
- [ ] `initContainers`, sidecars, and ephemeral/system containers listed in scope.
- [ ] Inventory covers Pod UID → Node → actual `imageID`.
- [ ] Distinguished image user-space CVEs, static binaries, and node kernel/CRI CVEs.
- [ ] Owner/deadline/SLA or exception approved by security.
- [ ] No unsupported platform/architecture silently marked PASS.

### Source, dependencies, and base images

- [ ] Real fixed version and matching source advisory confirmed.
- [ ] Dockerfile base image bumped to an **approved immutable digest**.
- [ ] Dependency manifests/lockfiles updated in the right stage.
- [ ] Statically linked/vendored dependency binaries rebuilt as needed.
- [ ] Multi-stage build inspects both builder inputs and final runtime dependencies.
- [ ] No startup commands installing packages inside running containers.
- [ ] Builds use no untrusted URLs/scripts or unapproved registry sources.
- [ ] Package repositories/mirrors and lockfiles/hashes recorded.
- [ ] Tests cover CA/TLS, libc, non-root, filesystem, and database compatibility.
- [ ] Build cache governed so it never hides stale binaries or dependencies.

### Pipeline and artifact supply chain

- [ ] Patch PR reviewed, protected commit used, and CI identity authenticated.
- [ ] Builder runners isolated with least-privilege secrets/registry credentials.
- [ ] CI logs/image layers contain no tokens/private keys/secrets.
- [ ] Image digest/index and per-platform child manifests captured.
- [ ] Final output images have SBOMs bound to exact subject digests.
- [ ] Final artifact scanned with recorded scanner version and DB timestamp.
- [ ] Scanner inventory coverage verified; empty scans never treated as 0 CVEs.
- [ ] New/remaining findings triaged; exceptions scoped with expiry.
- [ ] Signatures/provenance verified against approved trust roots.
- [ ] Scanner/SBOM/signature/tests all belong to **the exact same output digest**.
- [ ] Registry promotion does not rebuild a different artifact from the approved one.
- [ ] Image retention/mirrors/registry pull scopes support cold pulls and fallbacks.

### Manifests and Kubernetes rollout

- [ ] GitOps/Helm/Kustomize source-of-truth updated with digest.
- [ ] Environment/overlay rendered and all `image:` references scanned.
- [ ] Admission/PSS/RBAC/SA permissions not relaxed during patching.
- [ ] Canary tracks service SLOs and readiness/startup/liveness probes.
- [ ] RollingUpdate has sufficient CPU/memory quota/headroom.
- [ ] No old ReplicaSet serving traffic outside an intentional exception.
- [ ] CronJob future Job template updated; active Jobs have a plan.
- [ ] StatefulSet partition/quorum/PVC/data compatibility verified.
- [ ] DaemonSets/system agents patched per platform owner/approval.
- [ ] Init/sidecar image references verified for version/digest.
- [ ] Node architectures have platform manifests and pass cold pull tests.
- [ ] Registry `ImagePullBackOff`/admission denials resolved at the right layer.
- [ ] No reliance on `rollout restart` or mutable tags as patch delivery.

### Runtime and operational verification

- [ ] Pod UIDs, nodes, container names, and desired images recorded.
- [ ] Actual `imageID`s mapped to approved index/child digests.
- [ ] All active affected containers in scope moved off the old digest.
- [ ] Missing `imageID`/NotReady/Pending marked NOT VERIFIED rather than PASS.
- [ ] Post-rollout SLO/performance/business metrics meet acceptance criteria.
- [ ] Logs/runtime monitoring report no regressions or unexpected behavior.
- [ ] Vulnerability scanner findings for patched versions resolved per policy.
- [ ] No missed vulnerable sidecars/CronJobs/dormant templates.
- [ ] Registry source retains artifacts for restarts/new nodes during recovery.
- [ ] Exposure window / last vulnerable Pod departure time recorded.
- [ ] Rollback does not silently revert to an active CVE.
- [ ] Forward-fix strategy or safe signed fallback image prepared.

### Evidence, closure, and continuous improvement

- [ ] Links to advisory, source PR, CI run, and base/lockfile changes included.
- [ ] SBOM/scan/signer/provenance and test artifacts stored with checksums.
- [ ] GitOps revision, rollout generation, and Pod runtime evidence tied to release ID.
- [ ] Exceptions include owner/reason/expiry and next review date.
- [ ] Security/service/SRE owners approve GO/HOLD/ROLLBACK.
- [ ] No Secrets, auth headers, or customer data stored in tickets.
- [ ] Post-release monitoring and scheduled immutable digest re-scans active.
- [ ] Recovery procedure exists for registry/signer/CI compromise.
- [ ] Retrospective covers lead time, toil, regressions, and root cause.
- [ ] Ticket closed only when scope is verified or residual risk is approved.

## 59. Remediation record template for reproducibility

```text
IMAGE-REMEDIATION-REVIEW-ID:
Service and workload owner:
Security finding ID / advisory / source:
Package name / version / ecosystem / distro:
Affected range / fixed version / vendor status:
Severity / exploitability / data exposure:
Discovery timestamp / patch available timestamp:
Target remediation SLA / priority:
Affected registry/repositories/old digests:
Node OS / architecture / workload inventory:
Source revision and reviewed PR:
Old/new base image digests:
Old/new dependency lockfile hashes:
Builder ID / toolchain / runner trust:
Build run timestamp / CI link:
New OCI index digest:
New per-platform child manifest digests:
Final image SBOM references/checksums:
Vulnerability scanner/version/DB timestamp:
Findings delta / unexpected packages:
VEX/exception ID / justification / expiry:
Signature verification / signer identity:
Provenance attestation / source-to-artifact mapping:
Functional/security/multi-arch test results:
Registry promotion destination / digest:
GitOps commit / rendered manifests:
Canary scope / start / result:
Production rollout revision / strategy:
Old/new ReplicaSets and Pod status:
Pod UID / Node / container / actual imageID inventory:
CronJob/Job/StatefulSet/DaemonSet/sidecar coverage:
Application SLO / business metrics:
Last active vulnerable Pod termination timestamp:
Exposure window / remaining exception:
Rollback or forward-fix plan:
Decision: GO / HOLD / BLOCK / ROLLBACK
Security/service/SRE approvers:
Evidence store access and retention:
Review date / follow-up owner:
```

### 59.1. Records must not contain Secrets

Store only sanitized references and metadata. Never capture screenshots or dumps containing cloud credentials, `imagePullSecrets` tokens, Kubernetes Secret data, database passwords, or production customer records.

### 59.2. Ticket state model

- **OPEN:** affected finding exists, unpatched or unverified.
- **PATCH_CANDIDATE:** source/base/lockfile updated, build incomplete.
- **ARTIFACT_VERIFIED:** new digest scanned/attested/tested, runtime not yet covered.
- **ROLLOUT_IN_PROGRESS:** old Pods/revisions still remain in scope.
- **RUNTIME_VERIFIED:** all active affected Pods run policy-compliant artifacts, health PASS.
- **EXCEPTION_ACCEPTED:** approved risk within scope/timebox; never pretend it is "patched."
- **BLOCKED/INCIDENT:** pipeline/signer/registry compromise or artifact trust unassured.

### 59.3. When can it be closed?

Close as **remediated** only when evidence shows the advisory-compliant fixed version, verified output digest, replaced actual workloads, zero remaining affected instances in scope, and healthy service metrics. Active exceptions must be tracked separately through expiry and re-evaluation triggers.
## 60. Self-assessment questions with answers

**Q1.** The Dockerfile was updated, yet Pods still run the old image. What is the common cause?  
**A:** Building/pushing an image alone does not change the Deployment Pod template or trigger a rollout; check GitOps and actual `imageID`.

**Q2.** Why might updating the base image fail to patch a Go module CVE?  
**A:** The module may be statically linked into the binary; you must bump the module/lockfile and rebuild the binary then final image.

**Q3.** Does `apt-get update` automatically upgrade all installed packages?  
**A:** No; it refreshes package indexes. Patching requires installing the fixed package/version or selecting a new approved base digest.

**Q4.** Why read distro advisories instead of only comparing upstream versions?  
**A:** Distros may backport security fixes into versions numbered lower than upstream; rely on vendor status.

**Q5.** Does rebuilding today from old pinned base/lockfile inputs guarantee CVEs are patched?  
**A:** No. You must update the inputs containing the fixed versions and verify the final output.

**Q6.** If the image digest changed due to a timestamp update, can the CVE be closed?  
**A:** No; require evidence of the fixed package/binary and matching advisory.

**Q7.** How do SBOMs, scanners, and signatures differ?  
**A:** SBOMs describe components; scanners match vulnerability intelligence; signatures verify integrity/issuer; none alone proves runtime is patched.

**Q8.** What is provenance?  
**A:** Evidence of the source revision, builder/inputs/process that produced an artifact; must bind to the output digest and trust policy.

**Q9.** Why can a scanner report of 0 CVEs still be a FAIL?  
**A:** Stale scanner DB, unrecognized OS/package inventory, or scanning the wrong artifact.

**Q10.** How should a CVE with no fixed version be handled?  
**A:** Mark OPEN/HOLD, apply time-bound mitigations/exceptions and track the vendor—do not pretend rebuilding as-is fixes it.

**Q11.** How does an OCI index digest differ from a child manifest digest?  
**A:** The index points to platform manifests; each platform image has its own digest, and runtime `imageID` may reflect the child digest.

**Q12.** Is scanning `linux/amd64` alone sufficient for production running arm64?  
**A:** No; build/scan/test/verify versions for every architecture in scope.

**Q13.** Should the `latest` tag be used as an auditable patch version?  
**A:** No; tags can be mutable. Pin the exact approved digest and store release evidence.

**Q14.** Does `imagePullPolicy: Always` automatically update running containers?  
**A:** No; the policy applies at container start/pull resolution. A rollout of new Pods is required.

**Q15.** Does `rollout restart` guarantee patches reach Pods?  
**A:** Not if the image reference is still the old digest. Update the source-of-truth/Pod template to the patched digest.

**Q16.** Is merging a GitOps PR enough to prove production is patched?  
**A:** No; check sync, rollout, actual runtime `imageID`s, health, and other workloads.

**Q17.** Once a CronJob's `jobTemplate` image is updated, do existing Jobs update automatically?  
**A:** No; previously created Jobs/Pods retain old templates/images and need a lifecycle plan.

**Q18.** A StatefulSet has a `partition` keeping an ordinal on an old revision—is remediation complete?  
**A:** Not while affected Pods remain active; roll out with stateful/availability checks.

**Q19.** Can inspecting only the main container image close a ticket?  
**A:** Not if the finding affects an init container, sidecar, or other controller in scope.

**Q20.** When the scanner scans B while Pod `imageID` is A, what must be done?  
**A:** Do not close; check controller/rollout/cache/GitOps, move Pods to B, and re-verify.

**Q21.** Why does `imageID` sometimes differ from the literal digest pinned in spec?  
**A:** Runtime may report a child/platform manifest or a format differing from the index digest; map properly.

**Q22.** Are kernel CVEs fixed by updating an app's Debian base?  
**A:** No; kernel/node fixes require separate platform host patches/rotations.

**Q23.** If a new image breaks the app, can we roll back to vulnerable A without notifying security?  
**A:** No; risk returns. Require approved fallbacks, mitigations, reopened findings, and sign-off.

**Q24.** Does signing an image prove it is completely safe?  
**A:** No; tests, scans, protected builders, provenance, and runtime controls are still needed.

**Q25.** What are the three minimum evidence groups to close a ticket?  
**A:** Fixed component/approved image artifact; approved deployment desired state; actual Pod/container runtime digests and health, plus scope coverage.

## 61. Key terminology and official references

### 61.1. Terminology

- **CVE/advisory:** vulnerability identifier/information from relevant sources.
- **Fixed version:** package/runtime version containing the patch per vendor advisory.
- **Base image:** foundation image for the final image containing OS user-space packages.
- **Multi-stage Dockerfile:** separates builder and final runtime stages.
- **Lockfile:** records dependency versions/hashes for controlled builds.
- **Vendored/static dependency:** library bundled into source/binary; requires rebuild to change bytes.
- **OCI image manifest:** describes config/layers of a platform-specific image.
- **OCI image index:** object pointing to multiple platform manifests.
- **Digest:** content-addressed identifier of an OCI artifact.
- **Mutable tag:** name whose target digest can change.
- **ImagePullPolicy:** how kubelet decides to resolve/pull an image on container start.
- **Build cache:** mechanism reusing built layers/artifacts; requires input correctness.
- **SBOM:** Software Bill of Materials, an inventory of components.
- **SPDX/CycloneDX:** standard formats for representing SBOMs.
- **VEX:** Vulnerability Exploitability eXchange, asserting affected status by subject/justification.
- **Image scanning:** matching packages/artifacts against advisory databases.
- **Provenance:** verifiable information on source/build process/outputs.
- **Attestation:** authenticated statement bound to a subject such as an image digest.
- **Signature:** integrity/issuer proof under a trust policy.
- **Registry promotion:** advancing an approved artifact to a release environment.
- **GitOps:** deploying from version-controlled declarative sources with reconciliation.
- **Kustomize/Helm:** tools for rendering/configuring Kubernetes manifests.
- **Deployment/ReplicaSet:** controllers managing replicas and Pod template revisions.
- **CronJob/Job:** scheduled/batch workloads with distinct lifecycles.
- **StatefulSet/DaemonSet:** controllers for stateful apps or node-wide agents.
- **RollingUpdate/canary/blue-green:** controlled version/traffic replacement strategies.
- **Readiness/liveness/startup probes:** Pod availability/health/startup signals.
- **PDB:** PodDisruptionBudget, governing certain voluntary evictions.
- **ImageID:** container-runtime-reported image identity in Pod status.
- **Immutable reference:** referencing an image by digest rather than mutable tag.
- **TOCTOU:** time-of-check/time-of-use; an artifact may change between scan and run if referenced only by tag.
- **Exposure window:** duration during which affected workloads remain exposed/active.
- **MTTR:** Mean Time To Remediate or Repair depending on definition; always state units.
- **Rollback/forward fix:** reverting to a prior build or releasing a new build fixing a regression.
- **Risk exception:** temporary risk acceptance with owner, expiry, and compensating controls.
- **Runtime verification:** confirming actual Pods/containers run the approved artifact.
- **Defense in depth:** combining supply-chain, admission, runtime, and node hardening.

### 61.2. References and lookup sources

Links are provided for checking **against real tool versions/OSes/vendors**; code in this lesson is illustrative only, not actual cluster output:

- Kubernetes — Images: https://kubernetes.io/docs/concepts/containers/images/
- Kubernetes — Deployments: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- Kubernetes — Perform Rolling Update: https://kubernetes.io/docs/tutorials/kubernetes-basics/update/update-intro/
- Kubernetes — StatefulSets: https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/
- Kubernetes — Jobs: https://kubernetes.io/docs/concepts/workloads/controllers/job/
- Kubernetes — CronJobs: https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
- Kubernetes — DaemonSet: https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/
- Kubernetes — Pod Lifecycle: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/
- Kubernetes — Probes: https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- OCI — Image Specification: https://github.com/opencontainers/image-spec
- OCI — Distribution Specification: https://github.com/opencontainers/distribution-spec
- Docker — Best practices for Dockerfile: https://docs.docker.com/build/building/best-practices/
- Docker — Build cache: https://docs.docker.com/build/cache/
- SLSA — Supply-chain Levels for Software Artifacts: https://slsa.dev/spec/
- in-toto — Attestations: https://in-toto.io/
- Sigstore — Cosign: https://docs.sigstore.dev/cosign/
- SPDX — SBOM Standard: https://spdx.dev/
- CycloneDX — SBOM Standard: https://cyclonedx.org/
- OpenVEX — VEX specification: https://openvex.dev/
- Trivy — Container image scanning: https://trivy.dev/
- Grype — Vulnerability scanner: https://github.com/anchore/grype
- CISA — Known Exploited Vulnerabilities Catalog: https://www.cisa.gov/known-exploited-vulnerabilities-catalog

**Data limitations:** No real CVE findings or current package versions are asserted in this lesson; `20XX` CVEs, `example.invalid` images, and `sha256:<...>` placeholders are for study only. Real remediation must verify organizational advisories, distro fixed versions, scanner DBs, and registry artifacts.

## 62. Summary: rebuild the right artifact, deploy the right digest, prove runtime

Container image patching has two halves that must connect: **producing the patched artifact** and **replacing the actual running workloads**. Completing only one half leaves the security finding active somewhere.

Ten principles to remember:

1. **Classify flaws by layer:** image OS packages, app libraries/static binaries, and host kernel/CRI/firmware are separate tasks.
2. **Choose patches with evidence:** fixed versions per vendor/distro advisory, not tag bumps or manual CVSS downgrades.
3. **Update build inputs:** base digests and dependency lockfiles must actually change where the vulnerability resides.
4. **Protect builders:** protected commits, ephemeral/least-privilege CI, no leaked credentials, and provenance.
5. **Verify outputs:** scan/SBOM/signature/tests on the same immutable digest across all supported platforms.
6. **Promote without changing bytes:** registry governs permissions, integrity, retention, and rollback artifacts.
7. **Deploy via source-of-truth:** GitOps/Helm/Kustomize updates Pod template image digests—never rely on mutable tags or restarts.
8. **Roll out with SLOs:** canary/rolling updates, readiness, capacity, stateful data compatibility, and stop/rollback criteria.
9. **Verify runtime thoroughly:** Pod UID, node architecture, container name/`imageID`; never overlook init/sidecars/CronJobs/Jobs/StatefulSets and old replicas.
10. **Close only with evidence:** last vulnerable active Pod, scanner/vendor finding state, business health, exceptions, reviewers, and re-scan schedule.

**Core message:** "Rebuilt the image" is merely a technical milestone. "Remediated" is a verifiable conclusion: **the right patch entered the scanned/signed artifact, that artifact deployed via a controlled change source, and every workload in scope actually runs the patched version without weakening security controls or service availability**.
