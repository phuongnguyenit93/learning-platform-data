# Base Image Support Lifecycles and Update Strategies

## 1. Introduction: A "Successfully Built" Image Is Not Necessarily Still Safe

A containerized application's source code may go unchanged for months, yet its **base image** still ages. During that time, the Linux distribution may publish cryptographic library patches, the language runtime may move support branches, CA certificates may need updates, or the upstream image may stop receiving fixes. If a pipeline builds only on developer commits, a "stable" workload can keep running on an outdated foundation.

Conversely, automatically replacing every base image with the `latest` tag is not a safe solution. An update can alter ABI, library versions, architecture, CA stores, UID/GID, shells, package managers, TLS policies, or application behavior. Unchecked changes can take a service down. **Security and availability must be engineered as a controlled update lifecycle.**

Within the **Image Design** chapter of **DEVSECOPS_CONTAINER_SECURITY**, this lesson equips learners to make decisions from base image selection, SBOM generation, vulnerability scanning, registry protection, and Linux privilege reduction through rebuilding, testing, and deploying workloads safely on Docker/Kubernetes.

**Core thesis:** digest pinning identifies *the exact artifact in use*, whereas an update strategy ensures that artifact *keeps receiving fixes and is replaced on time*. Both are necessary—never pick one over the other.

### Learning Objectives

After this lesson, you can:

1. Distinguish image age from the support lifecycles of the OS, language runtime, and image publisher.
2. Identify "end of support" (EOL/EOS), "security maintenance only," "extended support," and organizational responsibilities.
3. Read Dockerfile/OCI metadata to inventory base images, builder images, and dependencies.
4. Explain tag mutability, digest content-immutability, multi-architecture image indexes, and their implications for rebuilds.
5. Design strategies for tracking releases, CVEs, SBOMs, automated rebuilds, and compatibility testing.
6. Build processes for patch prioritization, rollout/rollback, and exceptions when upgrades are blocked.
7. Measure update latency, EOL image ratios, and prove changes via provenance, digests, logs, and test results.

## 2. What Is a Base Image and How Many Layers Must Be Managed?

In a Dockerfile, `FROM` selects an image as the foundation for a **build stage**. A base image can be tiny (containing only a program/runtime and minimal files) or a Linux distribution with a package manager, shell, and system libraries.

Example:

~~~dockerfile
# Illustrative only: tags and versions must follow active policy.
FROM alpine:3.x AS build
# ... build dependencies and compile ...

FROM alpine:3.x AS runtime
# ... copy artifact and run application ...
~~~

`alpine:3.x` here is **illustrative notation, not a buildable tag**. In release Dockerfiles, substitute a supported release and verified digest.

### 2.1. Components Inside an Image

| Component | Role | Lifecycle to Track |
|---|---|---|
| OS userland | libc, CA certificates, timezone data, system tools | Distro release branch and security advisories |
| Language runtime | JVM, Node.js, Python, .NET, Go runtime if present | Language support schedule and how the image is packaged |
| OS packages | OpenSSL, zlib, curl, busybox, coreutils, etc. | Distro/vendor patches; may be backported without bumping major version |
| App packages | npm/pip/Maven/NuGet/Ruby gems, etc. | SemVer, CVEs, app team dependency policy |
| Compiler/build tools | gcc, clang, linkers, build plugins | Separate lifecycle of the builder stage |
| OCI metadata | image manifest/index, config, digest, layers | Must verify artifact and provenance at the registry |
| Entrypoint/user | UID/GID, command, filesystem layout | Check behavior changes when changing base |
| CI pipeline | Builder, plugins, toolchain, cache | Also requires updates and supply-chain controls |

An image can combine many layers, yet **seeing only the base image name is not enough to understand all affected software**. Combine the Dockerfile, SBOM, and inspection of the built artifact.

### 2.2. Multi-Stage Has More Than One Base Image

~~~mermaid
flowchart LR
    B["Builder base<br/>compiler + package tools"] --> A["Built artifact"]
    A --> F["Final runtime base<br/>minimal OS/runtime"]
    F --> I["Released OCI image"]
    I --> R["Registry + digest + attestations"]
    R --> K["Kubernetes workloads"]
    O["Support & security advisories"] -.-> B
    O -.-> F
    S["SBOM + scan + tests"] -.-> I
~~~

The builder stage and final stage can have two distinct lifecycles. A CVE in a builder compiler does not mean the released binary contains that package; however, a compromised builder can inject malware into the artifact. Therefore:

- **Final image:** assess attack surface, exploitability, and runtime/package patches.
- **Builder image:** assess source trust, patches, toolchain, CI isolation, secret access, and provenance.
- **Build cache:** never treat as a verified source merely because repeated builds succeed.

### 2.3. What Must a "Supported Base Image" Answer?

Do not merely ask "does this tag still exist in the registry?" You must know:

1. Who publishes/operates the image?
2. Which OS/runtime branch does the image pull from?
3. Will that branch keep receiving security fixes over the expected usage window?
4. Does the publisher provide advisories, release notes, and replacement schedules?
5. How is the image rebuilt/published after upstream patches?
6. Are signatures, provenance, or sufficiently trustworthy origin verification methods available?
7. What are the usage policies, licensing, CPU architectures, and production support terms?

A registry retaining an image for years **does not prove** the publisher still maintains it.

## 3. Support Lifecycles: Distinguishing Milestones and Responsibilities

### 3.1. Common Statuses

| Status | Practical Meaning | Action |
|---|---|---|
| **Active/standard support** | Vendor actively maintains the branch per published policy | Monitor advisories, update regularly |
| **Security maintenance** | May receive only security fixes or limited patches | Check patch scope, plan branch migration |
| **Extended/paid support** | May receive patches under a separate agreement and narrower scope | Verify contract, distribution channel, and package coverage |
| **End of maintenance / EOL / EOS** | No longer committed to regular patches from chosen source | Block new deployments or issue time-bounded exception; upgrade |
| **Unknown/undocumented** | Owner and update policy cannot be identified | Treat as high risk; audit or replace source |

"EOL," "EOS," "end of security maintenance," and "extended support" are not always used identically across projects. **Read the exact publisher's support documentation**; never grab a generic internet date and apply it to every flavor of an image.

### 3.2. Three Support Clocks Running in Parallel

Suppose a runtime image combines:

- Linux distribution `D`.
- Language runtime major version `L`.
- Base image built by vendor `V`.

An image is fit for production only while **all required support commitments remain active**: the distro provides patches, the runtime still receives appropriate updates, the vendor image still publishes, and the pipeline actually pulls new patches into artifacts.

Hypothetical example:

~~~text
OS D:            security support until end of Q4 year N+2
Runtime L:       end of support mid-year N+1
Vendor image V:  stops publishing at start of year N+1

The forced replacement deadline may be start of year N+1,
not end of Q4 year N+2.
~~~

These milestones are an **illustrative exercise**, not support dates for any real product. Update your inventory from official sources at decision time.

### 3.3. A Still-Published Tag Does Not Guarantee Security Patches

Some images are republished when the OS updates, some only when the app/runtime changes, and some tags are frozen for long periods. Even with mutable tags, a provider **may not commit** to rebuilding immediately when a distro package receives a patch.

Check both ends:

1. Did upstream/distro publish a patch?
2. Does the specific image digest in the registry actually contain the patched package/binary?

If upstream fixed it yet the image still carries the old package, query the vendor or switch bases/rebuild per procedure. If the distro backported the patch while keeping an older upstream version string, scanners unaware of distro package metadata may report false positives.

## 4. Building a Support Lifecycle Profile per Base Image

### 4.1. Inventory Is the Starting Point

A team managing dozens of services must know **which service depends on which base image**, including builder stages, init containers, and operational images.

Each inventory record should contain:

| Attribute | Example Content |
|---|---|
| Repository and owner | `payments-api`; Payments team |
| Build file/stage | `Dockerfile` / stage `runtime` |
| Base image reference | `registry.example/approved/runtime:<tag>@sha256:<digest>` |
| OS/runtime family | Distro D / language runtime L |
| Architecture | `linux/amd64`, `linux/arm64` |
| Support source | Official policy/advisory link, date checked |
| Support deadline | Explicit date/threshold, not a guess |
| Build output digest | Digest of the released image |
| SBOM/scan | Artifact location and scan timestamp |
| Environment | Dev/staging/production |
| Last rebuilt/pushed | Build timestamp and CI run ID |
| Next review & owner | Upgrade schedule, accountable owner |

Sample digests in the table are **placeholders**, not valid artifacts. Never infer support status from a tag name without verified sources.

### 4.2. Who Owns Risk at Each Layer?

- **Platform/security:** allowed base image policy, signature checks, registry, scanners, remediation SLA windows.
- **Application team:** compatibility testing, Dockerfile changes, verifying app correctness on the new base.
- **CI/release engineering:** build reproducibility, cache policy, provenance, promotion, and audit trail.
- **SRE/operations:** rollout, telemetry, rollback, ensuring no stale replicas remain after release.
- **Risk owner:** approving time-bounded exceptions when exceeding policy.

Avoid the model where "upstream auto-patches so the team does nothing." A patch helps only when a **new artifact is built, tested, and running in the real environment**.

## 5. Choosing Base Images: Minimal Yet Maintainable

### 5.1. Common Image Groups

| Type | Strengths | Pitfalls to Check |
|---|---|---|
| Full distro | Relatively broad package/diagnostic compatibility | Many packages, larger attack and update surface |
| Slim/minimal distro | Fewer packages, still uses distro ecosystem | May lack CA, timezone, debuggers, needed tools |
| Alpine/musl-based | Small size, own package ecosystem | Not 100% compatible with binaries/libc expecting glibc |
| Distroless | Minimal runtime only, removes shells/package tools | Harder direct debugging; needs separate debug workflow |
| Scratch | No default userland | App must supply its own binaries, CA/tz, or truly needed components |
| Vendor-maintained runtime | Can offer clear maintenance commitments and advisories | Must check support policy, licensing, publish latency, and signatures |
| Internal approved base | Standardizes policy, patches, and provenance | Platform team must truly own update SLAs, not become a bottleneck |

"Smaller" is a useful trait, **not proof of safety**. A small yet unsupported image can be more dangerous than a larger image still receiving patches. Likewise, a minimal image may lack a shell; do not insert privileged tools into production images just because debugging is harder.

### 5.2. Selection Criteria

1. **Support window:** matches expected application lifespan and upgrade schedule.
2. **Source trust:** publisher, signatures/provenance, registry, update policy.
3. **Technical compatibility:** libc, OpenSSL/TLS, timezone, CA, Java/Python/native extensions.
4. **Architecture:** does the manifest cover required runtime platforms?
5. **Patchability:** are package fixes, new images, CVE notices, and SLAs available?
6. **Package scope:** are unneeded tools removed while keeping sufficient runtime?
7. **Privilege limits:** runs non-root, read-only rootfs, no `privileged`/`SYS_ADMIN` needed.
8. **Compliance:** licenses, cryptography policies, and organizational data rules.
9. **Observability:** logs/metrics/healthchecks without a shell inside the image.
10. **Switching cost:** ABI testing, performance, cold starts, storage, and operations.

### 5.3. Don't Judge Solely by Size and CVE Count

Image A having 25 findings and Image B having 12 findings does not suffice to conclude B is safer. Results can differ because:

- The scanner failed to recognize certain packages in image B.
- CVE databases or scan timestamps differed.
- Reported packages sit in the builder rather than the runtime.
- Package exploitability and real execution paths differ.
- Distro patches were backported without changing displayed upstream versions.

Choose images based on **support, patchability, trusted origin, attack surface, and workload policy**, then use scanners as a signal rather than the sole decision-maker.

## 6. Tags, Digests, and Artifact Immutability

### 6.1. Tags Are Usually Mutable

In OCI/Docker registries, a tag like `stable`, `1.x`, or `latest` is typically a **mutable reference** that can be repointed to another manifest/index. A Dockerfile:

~~~dockerfile
FROM example.registry/approved/runtime:stable
~~~

can pull different content at different build times depending on resolution/cache/registry. That is why tags are not release identity locks.

### 6.2. Digests Identify Referenced Content

A digest like `sha256:...` is the content identifier of a manifest or image index. Syntax illustration:

~~~dockerfile
# SAMPLE; replace placeholder digest with a valid digest from a trusted registry:
FROM example.registry/approved/runtime:release@sha256:<DIGEST_64_HEX>
~~~

This snippet uses placeholder `<DIGEST_64_HEX>` and **cannot build until replaced with a real digest**. When a digest is referenced, the digest dictates the fetched object; the tag helps human readers recognize the release. You must verify signatures/provenance/registry policies to know that object is **trustworthy**, as a digest does not prove publisher or security quality.

### 6.3. Digest Pinning Can Create a "Security Freeze"

If you pin a digest without any update-checking job, a Dockerfile can stay stable for years on the **exact same artifact holding stale packages**. Conversely, floating tags with automated builds can cause uncontrolled changes.

**Suitable pattern:** pin digest + bot/CI tracking new digests on an approved branch + PR changing the digest + scan/SBOM/tests + review + promotion.

~~~mermaid
flowchart LR
    R["Publisher announces new release"] --> V["Verify publisher + support policy"]
    V --> D["Resolve new digest"]
    D --> PR["PR updating digest + evidence"]
    PR --> CI["Clean build + scan + tests"]
    CI --> A{"Passes policy?"}
    A -->|"No"| X["Block / create issue"]
    A -->|"Yes"| P["Approve + promote image"]
    P --> K["Controlled rollout"]
    K --> O["Monitor and reconcile SBOM/digest"]
~~~

### 6.4. Multi-Platform Image Indexes

A reference can point to an **OCI image index** (or manifest list) containing child manifests for `linux/amd64`, `linux/arm64`, and other platforms. Therefore:

- The index digest identifies the multi-platform list.
- A child manifest digest identifies a platform-specific image.
- The same tag can resolve to different binaries per platform.
- An index change does not necessarily mean every platform child changed; inspect details.

In multi-architecture pipelines, **scan and test all platforms actually released**, not just a single `amd64` builder machine. When reading an "image digest" log, confirm whether it is an index digest or a platform manifest digest.

## 7. Update Cadence: Scheduled, Event-Driven, and Lifecycle-Driven

No single frequency is optimal for every image. A useful strategy has **three update channels**:

| Channel | Trigger Signal | Goal |
|---|---|---|
| **Scheduled** | Weekly/biweekly/monthly per policy | Keep up with security/bug fixes and reduce image age |
| **Event-driven** | Critical CVE, credential leak, upstream fix, revoked image | Respond promptly to concrete risks |
| **Lifecycle-driven** | OS/runtime entering security-only phase or nearing EOL | Migrate to a supported branch ahead of deadline |

### 7.1. Distinguishing Three Types of Changes

1. **Same release-line rebuild:** bump digest to a patched release on the same OS/runtime branch; typically lower compatibility risk, yet still requires testing.
2. **Minor feature update:** minor runtime or distro release with behavioral changes; requires explicit regression and compatibility review.
3. **Major migration:** switching distro, libc, major runtime, architecture, or user/CA model; requires a dedicated upgrade plan, canary, and rollback.

Do not force a "jump to major immediately on every release" policy on every service. Equally, do not postpone major migrations until EOL day before evaluating.

### 7.2. Treating Support Deadlines as a Constraint

For a workload expected to run over the next 18 months, its base image should have a support horizon covering that span **or** a feasible periodic upgrade plan. Conceptually:

~~~text
next_change_deadline =
  min(OS support deadline,
      runtime support deadline,
      vendor image support deadline,
      organization policy deadline)
~~~

This is a conceptual formula. Some expiration dates may be unclear; in such cases demand vendor evidence or pick an image with transparent policies.

### 7.3. Prioritizing by Risk Instead of Just Counting Days

An internet-facing application using a TLS library under active exploitation usually needs faster updates than an isolated offline job. However, never deprioritize a CVE as "no exploit seen" without analyzing the actual package and behavior.

Evaluation framework:

- Severity and evidence of active exploitation.
- Whether the package exists in the runtime image and is reachable.
- Whether the workload has public endpoints, egress, or sensitive secrets.
- Whether a fix is already available in the distro/vendor image.
- Whether short-term mitigations exist if unable to upgrade immediately.
- Rollout impact and complexity, and downtime constraints.

All patching SLAs must be **organization-approved policies**, not arbitrary universal numbers.

## 8. Rebuilds Do Not Happen Automatically When Upstream Images Update

### 8.1. When Is a Rebuild Needed?

If upstream changes a base image tag/digest, previously built and pushed images **do not swap layers automatically**. Running Kubernetes Pods also do not receive patched OS packages just because a registry published a new image.

The chain required is:

~~~text
Vendor fixes → new base digest → application image rebuild
→ scans + tests → approved artifact digest
→ registry promotion → new Pod rollout → verify all replicas
~~~

**A released image is a content snapshot.** Editing a tag in a Dockerfile without running the pipeline, or building without deploying, does not change the risk of old Pods.

### 8.2. Caching and `--pull`

Docker BuildKit uses multiple cache layers. Depending on the builder and workflow, a cached base tag might not update as expected. With Docker build CLI:

~~~bash
# Example in CI/lab environment; uses existing Dockerfile:
docker build --pull -t local/rebuild-check:dev .
~~~

`--pull` requests checking/pulling a newer base image during build where supported by the tool; **it does not replace digest pinning**, publisher verification, provenance, or policy. If the Dockerfile pins an old digest, `--pull` will not pick a different digest.

Do not treat `--no-cache` as an absolute security guarantee: disabling cache helps re-verify dependency resolution, yet you must still lock package sources and versions. Safe caching requires managing sources, scope, read/write permissions, and invalidation on security events.

### 8.3. Base Refresh vs. Dependency Refresh

Dockerfile example installing packages from an OS repository:

~~~dockerfile
FROM example.registry/approved/os:release@sha256:<VERIFIED_DIGEST>
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates
~~~

This is a **template with a placeholder**; do not use directly. Two sources can change:

- The base digest (snapshot of OS packages already in the layers).
- The package repository at the moment `apt-get` executes.

Because package repositories change, **pinning the base digest does not by default yield bit-for-bit identical builds** if extra unpinned/un-snapshotted packages are installed. Reproducible build strategies must manage repository snapshots, package versions, and toolchains as needed.

## 9. Multi-Stage Design for Controlled Updates

### 9.1. Separating Builder and Runtime

An application may need compilers, package managers, and build dependencies, while runtime needs only the binary/entrypoint and select libraries.

Example for a Go app without CGO, using **version/digest placeholders**:

~~~dockerfile
# TEMPLATE - not runnable as-is; needs valid release/digest.
FROM golang:<SUPPORTED_GO_VERSION>@sha256:<BUILDER_DIGEST> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -o /out/server ./cmd/server

# Static binary must be verified not to require dynamic libs.
FROM scratch AS runtime
COPY --from=build /out/server /server
USER 10001:10001
ENTRYPOINT ["/server"]
~~~

This is an architectural pattern, **not a buildable Dockerfile**, because it uses placeholders and assumes `./cmd/server` exists. Furthermore, static binaries may still require CA certificates, timezone data, or other runtime assets depending on functionality. Choosing `scratch` does not by itself make an app secure or universally compatible.

### 9.2. Four Checkpoints When Changing Bases

| Point | Example Risk | How to Verify |
|---|---|---|
| **ABI/libc** | Binary/native module expects glibc while image uses musl | Integration tests and dynamic dependency inspection |
| **Trust store/TLS** | CA bundle changes, certificate verification fails | Test connections to staging endpoints and check CA policy |
| **User/file permissions** | Base changes UID/GID or default directories | Test non-root, mounted volumes, read-only rootfs |
| **Entrypoint/signals** | Process ignores SIGTERM, different shell, missing init | Shutdown/readiness/liveness and graceful termination tests |

Other checks: DNS, locale/timezone, crypto policy, FIPS if required, IPv6, native libraries, package compatibility, and performance.

### 9.3. Builder Images Remain in the Supply Chain

Compilers can alter outputs, introduce bugs into binaries, or be compromised via distribution/toolchain sources. Therefore:

- Pin builder images and build tooling per policy.
- Restrict CI secrets access and registry push rights.
- Verify images from registries and signatures/identities where supported.
- Capture provenance recording source commit, builder identity, base digests, and build steps.
- Scan builder images commensurate with pipeline risk, even though builder packages do not enter the final image.

Never infer from a "CVE-clean" final image that the builder itself is trustworthy.

## 10. Vulnerability Scanning: Verifying Patches Instead of Counting Findings

### 10.1. Scanning Before and After Changes

For each proposed base image update:

1. Scan the **old artifact by digest** and record timestamp plus scanner version/database.
2. Scan the **candidate base image by digest** and the new final image after rebuild.
3. Compare package inventory, fixed versions, high-priority advisories, and reachability where available.
4. Assign findings to owners and deadlines; never ignore as "monitoring."
5. After rollout, verify the **actual `imageID`/digest in the cluster** matches the scanned build.

### 10.2. CVEs May Be Backported

Many distros patch vulnerabilities via backports in distro package releases without bumping the upstream version as expected. Scanners matching only upstream version strings may falsely flag a package already patched by the distro.

To adjudicate:

- Read the corresponding distro/vendor security advisory.
- Check the full package version including the distro revision, not just name and upstream version.
- If VEX (Vulnerability Exploitability eXchange) exists, verify it comes from a trusted party with adequate evidence.
- Document rationale and review date for findings; never erase original scan records.

Conversely, "patched package installed" must still be **verified inside the image artifact**; an upstream announcement alone is insufficient.

### 10.3. Avoid Installing Packages Inside Running Containers to Patch

Manually editing packages in running containers breaks image reproducibility and vanishes when Pods are replaced. The standard approach is **rebuild image**, push new artifact, verify provenance, and roll out via deployment controllers.

Live in-container hotpatching may occur in exceptional emergencies, yet must be governed as incident response, never routine procedure. Always restore to an approved artifact.

## 11. SBOMs and Provenance to Determine What the Base Actually Contains

### 11.1. An SBOM Is a Component List, Not a Support Schedule

A Software Bill of Materials (SBOM) lists packages, versions, identifiers, and dependency relationships. Common formats include SPDX and CycloneDX. Yet an SBOM **does not by itself prove**:

- The publisher still supports a package.
- Whether a package is exploitable.
- Whether the application actually calls the vulnerable code path.
- 100% completeness, especially for static/stripped binaries or non-standard packaging.

Thus base image inventories must combine SBOMs with support policies/vendor advisories and artifact inspection results.

### 11.2. Binding SBOMs to Artifact Digests

A useful SBOM must reference a **specific image digest**, not merely a mutable tag. When a new artifact is built, generate a new SBOM or have a process confirming the existing SBOM still matches. Never copy an upstream base's SBOM and treat it as the complete final image SBOM, since the application adds packages and binaries.

Example flow:

~~~mermaid
flowchart TD
    S["Git commit + Dockerfile"] --> B["CI build with approved base digest"]
    B --> I["Final OCI image digest"]
    I --> SB["Generate SBOM / vulnerability scan"]
    I --> PV["Generate provenance / attestations"]
    SB --> REG["Store artifact + evidence in registry/trust store"]
    PV --> REG
    REG --> AD["Admission/deployment policy"]
    AD --> RU["Runtime: check image digest + inventory"]
~~~

### 11.3. Provenance Answers Different Questions from SBOMs

**SBOM:** what software components are inside?

**Provenance:** who/where built the artifact, with which source, builder, inputs, and pipeline?

**Signature:** is there evidence a trusted identity endorsed the artifact/attestation under a given trust policy?

All three help curb spoofed base images, swapped images, and abused pipelines, yet do not guarantee zero bugs. Protect CI identities, push permissions, and verification policies at registries/deployments.

## 12. Policy-as-Code Base Image Update Pipeline

### 12.1. Recommended Steps

~~~mermaid
flowchart TD
    A["Track advisories/support + upstream digests"] --> B{"Valid release / trusted source?"}
    B -->|"No"| X["Reject + alert"]
    B -->|"Yes"| C["Open PR showing old→new base digest"]
    C --> D["Check Dockerfile/lint/policy"]
    D --> E["Clean build with provenance"]
    E --> F["SBOM + CVE scan"]
    F --> G["Unit/integration/contract tests"]
    G --> H["Non-root/seccomp/volume/smoke tests"]
    H --> I{"Passes risk & policy gate?"}
    I -->|"No"| J["Issue/exception with owner and deadline"]
    I -->|"Yes"| K["Security/app owner approves per policy"]
    K --> L["Sign/promote approved digest"]
    L --> M["Canary/rolling rollout + runtime verification"]
    M --> N["Record evidence and close change"]
~~~

Do not rely on an automated job holding power to both edit base digests and **auto-approve every risk** without policy limits. For patches within safe upgrade bands that pass full tests, organizations can automate merges/rollouts under approved thresholds; major/EOL migrations warrant deep review.

### 12.2. Hypothetical Policy Configuration Template

~~~yaml
# This is a governance policy model, NOT a Kubernetes resource.
base_image_policy:
  allowed_registries:
    - registry.example.org/approved
  require_digest_pin: true
  require_supported_os: true
  require_supported_language_runtime: true
  require_image_signature: true
  require_sbom: true
  require_provenance: true
  scan:
    os_packages: true
    language_dependencies: true
    architectures:
      - linux/amd64
      - linux/arm64
  upgrade_channels:
    security: event_driven
    patch: scheduled
    major: reviewed_migration
  exception:
    owner_required: true
    expiry_required: true
    compensating_controls_required: true
~~~

These YAML keys are **design-level only**, not the standard schema of any specific CI/admission tool. A real system must map them to testable, enforceable rules across Git, CI, registries, and clusters.

### 12.3. Automated Check Rules

- Disallow released images using `latest` or floating unpinned tags where policy requires pinning.
- Block base images from unapproved publishers/registries.
- Warn or block EOL OS/runtime branches per policy.
- Require scans/SBOMs/provenance linked to the **exact build output digest**.
- Check new packages and any expansion of capabilities, users, ports, or volumes in the image.
- Test deployment security context, readiness, volume permissions, and network behavior.
- Reject stale scans as evidence for a new digest.

Pipelines cannot evaluate support policies accurately without maintained governance data feeds. **Governance data is a dependency of policy as code.**

## 13. Monitoring Releases and Triggering Automated Rebuilds

### 13.1. Trigger Sources

1. **Vendor/distro advisory:** new patch for a package present in the base.
2. **Registry digest change:** an approved release-line tag points to a new object.
3. **Runtime lifecycle notice:** branch entering maintenance or approaching EOL.
4. **Vulnerability intelligence:** new/actively exploited CVE, VEX update, or risk reassessment.
5. **Periodic refresh:** time since last build exceeds policy threshold.
6. **CI/build toolchain event:** vulnerable compiler/build image needing patches.
7. **Incident/revocation:** upstream/vendor pulls an image or a compromised build is discovered.

### 13.2. Never Conclude "Tag Changed = Deploy Immediately"

A changed tag digest requires:

- Verifying it is the right branch tag and trusted publisher.
- Reading release notes and package diffs.
- Verifying digest, signature, and platform list.
- Rebuilding and running full test coverage; never skip CI because "it's just an OS patch."
- Distinguishing security-critical patches from major upgrades.
- Recording the rationale for adopting or deferring.

### 13.3. Scheduled Triggers Do Not Replace Event-Driven Triggers

A weekly scheduled rebuild may suit routine patches, yet is too slow during active exploitation. Conversely, reacting only to critical CVEs misses non-CVE fixes, CA updates, and other supply-chain issues.

Combine: **scheduled refreshes to bound image age + event-driven jobs for urgent changes + migration planning for EOL**.

## 14. Practice A — Inventorying Base Images and Support Policies

This lab **does not modify host or production files**. Use an authorized Docker CLI or equivalent tooling on a workstation/lab; root container privileges are not required.

### 14.1. Identify Stages in a Dockerfile

In a lab repository the learner is authorized to access:

~~~bash
# Read Dockerfile without running a build:
grep -nE '^[[:space:]]*FROM[[:space:]]+' Dockerfile
~~~

Illustrative command to inspect single-line `FROM`s. A proper Dockerfile parser should be used in CI to handle build arguments, syntax directives, stage names, and complex syntax; simple regexes **are not sufficient** for production policy enforcement.

Classify each `FROM` as builder, runtime, or auxiliary base; record owner, tag, digest, and support source.

### 14.2. Inspect Manifests and Platform List

For an image **authorized for querying**:

~~~bash
# Learner replaces IMAGE_REF with a specific organization-approved image:
docker buildx imagetools inspect IMAGE_REF
~~~

Requirements:

- Record registry and returned tag/digest.
- Record whether it is a multi-arch index or single manifest.
- Check which platforms are actually published.
- Look up official support policies for the corresponding OS/runtime/vendor.

`imagetools inspect` requires suitable Docker Buildx and registry access; output does not by itself prove signature/provenance validity. If the registry requires login, use managed credentials and never put tokens into submissions.

### 14.3. Minimum Inventory Sheet

| Stage | Reference | Digest | OS/Runtime Support | Date Checked | Risk / Action Needed |
|---|---|---|---|---|---|
| Builder | Real image from lab | Real digest | Checked official source | Measurement date | Refresh needed yes/no |
| Final | Real image from lab | Real digest | Checked official source | Measurement date | Upgrade needed yes/no |

Never fill in fake digests and report "verified." If support data is missing, record status **UNKNOWN** for the owner to supply.

## 15. Practice B — Observing Tags and Digests Without Changing Systems

**Objective:** observe the difference between tag references and content digests.

### 15.1. Registry Read Commands

~~~bash
docker buildx imagetools inspect IMAGE_REF
docker manifest inspect IMAGE_REF
~~~

Both commands depend on CLI version and registry permissions; output formats may vary. Choose an image from a trusted source. Do not probe private images holding proprietary data/credentials outside authorized scope.

In the output:

1. Identify the tag (if any).
2. Identify the index/manifest digest.
3. Identify platforms.
4. Compare digests from the same reference at two points in time **if historical data exists**.
5. Check whether a digest change correlates with security fixes, rebuild metadata, or platform changes.

**Lab limitation:** inspecting at one point in time does not prove a tag ever moved. Proving drift requires two actually collected timestamped digest records; never fabricate results.

### 15.2. Statement Evaluation Table

| Statement | True or False? |
|---|---|
| A tag always points to the same digest throughout its lifecycle | False; many registries/tags allow mutation |
| A digest accurately identifies the referenced object | True |
| Pinning a digest guarantees the artifact contains zero CVEs | False |
| Index digest and child image manifest digest are always identical | False |
| A built image auto-updates when an upstream tag changes | False |
| Publisher/signature/provenance must be verified alongside digests | True |

## 16. Practice C — Drafting a Safe Base Update PR

Suppose a service uses approved runtime tag `release-A` and the vendor just published a new digest on that same branch. Learners do not need to modify real systems; draft a **change proposal** using this template:

~~~yaml
# TICKET/PR TEMPLATE; not a Kubernetes API or standard CI schema.
change_type: base_image_refresh
service: sample-api
environment: staging
base_stage: runtime
previous:
  ref: registry.example.org/approved/runtime:release-A
  digest: "sha256:OLD_DIGEST_PLACEHOLDER"
candidate:
  ref: registry.example.org/approved/runtime:release-A
  digest: "sha256:NEW_DIGEST_PLACEHOLDER"
evidence:
  upstream_release_notes: "link-to-verified-advisory"
  os_runtime_support_checked: true
  package_diff: "link-to-sbom-diff"
  scan_before: "link-to-scan-before"
  scan_after: "link-to-scan-after"
  image_signature_verified: true
  provenance_verified: true
tests:
  unit: pending
  integration: pending
  non_root: pending
  read_only_rootfs: pending
  smoke: pending
  multi_platform: pending
deployment:
  rollout: canary
  rollback_digest: "sha256:LAST_GOOD_DIGEST_PLACEHOLDER"
owner: example-platform-team
approval: pending
~~~

All links/digests/owners in the example are **fictitious**. Never include tokens or secrets in PR descriptions. A proper PR clarifies who proposed it, which image changed, why it must change, what the impact is, what test/scan evidence exists, and rollback conditions.

### 16.1. PR Review Checklist

- New digest points to the right publisher, image family, and architectures.
- OS/runtime branch remains supported, backed by publisher evidence.
- SBOM diff explains added packages, removed packages, and version changes.
- CVE scan has no policy-blocking findings, or valid exceptions exist.
- Entrypoint, UID/GID, ports, CA, timezone, libc, and volume permissions did not change unexpectedly.
- CI build uses proper build context and secrets; provenance matches commit and builder.
- Dockerfile/manifest/signature/digest are promoted consistently.
- Tests and canary have accountable owners and clear rollback conditions.

## 17. Rollout and Rollback: Delivering Patched Images to Production

### 17.1. A New Tag Does Not Guarantee New Pods Use the Right Artifact

Kubernetes pulls images per Pod policy and reference content. A workload using a mutable tag can end up with Pods started at different times running different digests depending on `imagePullPolicy`/cache/registry. To avoid ambiguity, **deploy by approved digest** where policy permits.

After rollout, check:

~~~bash
kubectl -n <namespace> rollout status deployment/<deployment>
kubectl -n <namespace> get pods -l app=<app-label> -o wide
kubectl -n <namespace> get pod <pod> -o jsonpath='{.status.containerStatuses[*].imageID}'
~~~

Replace placeholders with real authorized objects. `imageID` shows what the runtime reports, though formatting depends on the runtime and whether it displays an index or manifest digest. To prove compliance, reconcile against the approved artifact per policy and runtime behavior.

### 17.2. Canary or Rolling Rollout

For traffic-serving services:

1. Push the tested image to the registry with an explicit digest.
2. Promote through an audited process—never silently rebuild after approval.
3. Deploy to staging; verify contracts/APIs/data migrations.
4. Canary a subset of workload if the platform supports traffic shaping.
5. Monitor 4xx/5xx errors, latency, CPU/RAM, crashes, TLS handshakes, logs, and security events.
6. Increase rollout percentage per SLO thresholds; halt on regressions.
7. Verify **all replicas** use the new digest and the old version is no longer serving.

Do not assume rolling back an image rolls back database schemas or data. Migrations require two-way compatibility plans or separate recovery procedures.

### 17.3. Safe Rollback Under Security Risk

Rolling back to an old digest can reintroduce CVEs. If the patch addressed an actively exploited vulnerability:

- Prefer fix-forward or rolling back to another **patched, stable** release if one exists.
- If reverting to an unpatched release is necessary to restore service, activate a time-bounded incident exception, network controls, and heightened monitoring.
- Record impact and risk approver—never revert indefinitely to an exploitable release automatically.

This requires coordination among security, application owners, and SRE rather than handing full authority to CD automation.

## 18. Changing Distros or Major Runtimes: Managing Compatibility Risk

Migrating from base family A to B can be a minor or major upgrade project depending on the application:

| Risk | Example | Recommended Testing |
|---|---|---|
| libc/ABI | glibc vs. musl, native modules | Inspect binary dependencies, integration tests |
| TLS/OpenSSL | Cipher policies, CA certificate store | TLS, mTLS, chain validation tests |
| Major runtime | API deprecations, GC or default behavior shifts | Unit/contract/load tests |
| Locale/timezone | Time parsing/formatting discrepancies | Timezone/locale regression tests |
| UID/GID | Default user/dirs change | Non-root, volume ownership, read-only rootfs |
| Shell/toolchain | Shell missing or different syntax | Entrypoint/build scripts, signal handling |
| Package naming | Packages renamed/removed | Build reproducibility, SBOM diff |
| Network/DNS | Resolver implementation changed | DNS, IPv6, service discovery |
| Resource use | Memory/cold start shifts | Load tests and SLOs |
| Architecture | Different CPU instructions/features | Run tests on each platform |

### 18.1. Preparing Ahead of EOL

A resilient strategy starts major migrations **before** support expires:

- Inventory affected applications.
- Test builds on the new branch in staging.
- Triage native dependency and compatibility failures.
- Upgrade application libraries if needed.
- Review image scans/SBOMs/provenance.
- Prepare canaries and feature flags/rollbacks where appropriate.
- Verify no workloads remain on the old branch.

Never assume "LTS" means eternal support; verify support dates and scope periodically.

## 19. When a Base Image Reaches EOL or Upstream Disappears

### 19.1. Prioritized Actions

1. Confirm exactly what reached EOL: distro, language runtime, image publisher, or all three.
2. Inventory all released images and workloads using that branch.
3. Identify a supported branch or vendor with clear patching commitments and valid licensing/usage rights.
4. Assess CVEs, exploitation conditions, exposure, secrets, and workload criticality.
5. Plan branch migration, tests, and rollout.
6. If unable to migrate immediately, apply a **time-bounded risk exception** and compensating controls—never call the image "supported" without evidence.

### 19.2. Does Extended Support Truly Solve It?

Accept extended support only when:

- A contract/policy confirms the exact branch and packages are covered.
- An actual patch delivery channel exists for the base image in use.
- Update/rebuild and artifact verification processes are in place.
- Appropriate SLAs, contract duration, and owners exist.

Host OS support subscriptions **do not necessarily** carry over automatically to third-party vendor container images. Distinguish support forms to avoid false security.

### 19.3. Temporary Risk Mitigation When Unable to Patch Immediately

Depending on the threat model:

- Reduce internet exposure/egress via network segmentation.
- Restrict process privileges: drop capabilities, seccomp, LSM, read-only rootfs.
- Avoid mounting host filesystems, Docker sockets, or overly broad secrets.
- Apply WAF/rate limiting for identified attack paths where applicable.
- Increase runtime monitoring and auditing; tighten Kubernetes RBAC.
- Isolate workloads onto dedicated node pools/sandboxes when needed.

These measures **do not turn an EOL image into a patched image**. They are temporary mitigations during upgrades.

## 20. Exception Records When Deadlines Cannot Be Met

An exception must never be simply "approved to keep using old tag." It must carry scope, evidence, and expiration.

~~~yaml
# Illustrative governance record, not a Kubernetes object.
exception_id: BASE-EX-0042
service: legacy-reporting
owner: reporting-team
environment: production
current_base_ref: "registry.example.org/approved/old-runtime:release@sha256:PLACEHOLDER"
issue: "Runtime branch support deadline exceeded"
evidence:
  vendor_support_policy: "link-to-official-policy"
  image_digest_inventory: "link-to-inventory"
  vulnerability_assessment: "link-to-risk-assessment"
business_justification: "Native dependency upgrade not finished"
compensating_controls:
  - "Restrict ingress and egress"
  - "Run non-root with all capabilities dropped"
  - "Seccomp RuntimeDefault and read-only root filesystem"
  - "No host mounts or service account token where unnecessary"
  - "Enhanced runtime monitoring"
planned_remediation:
  target_base: "Approved supported release"
  owner: "reporting-team"
  due_date: "2027-02-15"
approval:
  risk_owner: "assigned-by-organization"
  status: pending
expiry: "2027-02-15"
~~~

Identifiers and dates are **illustrative**, not a real approval decision. For workloads impacting sensitive data or under active exploitation, not every exception can be granted. Approval authority must reside with organizationally empowered roles.

### 20.1. Don't Turn Exceptions into "Infinite Debt Storage"

Every renewal must provide:

- New justification for delay and evidence of remediation actions already taken.
- Updated risk assessment, not just copying the old ticket.
- Adjusted migration plan and accountable owner.
- Tighter constraints if threat intelligence has worsened.
- Logged decision and next review date.

If patching or blocking the exploit path is impossible, consider shutting down the service, replacing the app, or applying stronger isolation.

## 21. Base Image Incidents or Supply-Chain Compromises

When a publisher revokes an image or an upstream pipeline compromise is discovered, a routine update may not suffice.

### 21.1. Response Steps

1. **Determine scope:** affected digests/indexes, platforms, build timestamps, services, environments, and registry copies.
2. **Reconcile provenance:** publisher identity, signatures, builder identity, source, and trustworthy upstream notices.
3. **Restrict releases:** temporarily block suspected digests at admission/registry per incident response procedures.
4. **Isolate at-risk workloads:** tighten egress, restrict credentials, assess node/runtime compromise.
5. **Collect evidence:** image manifests, SBOMs, CI logs, registry events, API audits, runtime telemetry.
6. **Select clean source:** switch to a verified digest or rebuild using a trusted toolchain/source.
7. **Rotate secrets as needed:** assess exposure risk for CI, registry, and workload credentials.
8. **Roll out and verify:** check every Pod/container and post-recovery monitoring results.
9. **Post-incident:** update origin-verification policies, registry permissions, and alert triggers.

### 21.2. A Cryptographically Valid Digest Can Still Be Malicious

A content digest only proves the downloaded object matches the referenced bytes. If the publisher or build pipeline was compromised, that object can still carry malware. Combine signed provenance, identity policies, reviews/scans, and revocation capability to manage risk.

### 21.3. Registry Mirroring and Air-Gapped Environments

In internal or air-gapped environments, images are typically mirrored. You must:

- Record mappings from upstream digests to internal references/digests; inspect actual objects.
- Track upstream advisories and patches even without internet access in production.
- Have an approved artifact import process checking signatures/provenance.
- Never let stale images linger indefinitely just because systems cannot auto-pull.
- Separate mirror/push rights from approve and deploy rights.

## 22. Measuring Update Strategy Effectiveness

A mature program needs metrics beyond "number of images built."

| Metric | Suggested Calculation | Pitfall to Avoid |
|---|---|---|
| **Base-image age** | Time from when the base digest/release was published to measurement | Do not equate age with severity |
| **Rebuild latency** | From base fix availability to rebuilt final image | Counting only commit time, ignoring waiting time |
| **Deployment latency** | From approved artifact to all replicas running new digest | Checking only one canary Pod |
| **EOL exposure** | Count of services/digests/workloads on EOL branches | Do not exclude flawed images just because scanners haven't flagged them |
| **Digest pinning coverage** | Ratio of build stages/deployments using explicit digests | Checking only final stage while ignoring builders |
| **Verification coverage** | Ratio of artifacts with verified SBOM/provenance/signatures | Counting existence of artifacts without verifying trust |
| **Multi-arch coverage** | Ratio of platforms actually scanned/tested | Checking only amd64 |
| **Exception debt** | Count of EOL/overdue exceptions, exception age | Auto-renewing indefinitely |
| **Rollback risk** | Rollbacks reverting to images with unresolved findings | Looking only at application stability |

### 22.1. Avoiding Vanity Metrics

"Zero High CVEs" can mean the scanner missed packages, the database is stale, or a platform was omitted. "Fresh nightly build" does not prove the base digest actually changed. "Freshly pulled tag" does not prove running Pods use a patched build.

Report alongside **digests, timestamps, scanner/database versions, policies, support evidence, and deployment verification**. Evidence quality matters more than pretty numbers.

## 23. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Using `latest` means always safest." | Tags can shift uncontrollably, break compatibility, and do not imply support. |
| "Pinning a digest means no updates needed." | Pinning identifies the artifact, yet freezes CVEs unless refreshed automatically. |
| "Once upstream patches, running Pods are automatically safe." | Must rebuild final image, promote, roll out, and verify digests. |
| "The lightest image is always least risky." | Also depends on support, packages, exploitability, source, and configuration. |
| "Multi-stage removes all builder risk." | Builders/toolchains can still cause supply-chain compromises. |
| "Having an SBOM means zero vulnerabilities." | SBOM is an inventory; pair with scans, advisories, provenance, and runtime policies. |
| "High CVSS means definitely exploitable in this service." | Assess environment/reachability, yet never dismiss without evidence. |
| "Zero CVEs means the base is still supported." | EOL is a lifecycle state independent of current finding counts. |
| "Same tag name means identical image across architectures." | Image indexes hold multiple child manifests; platforms can differ. |
| "Build `--pull` fixes everything." | Does not change pinned digests or verify provenance and dependencies. |
| "Installing packages inside running containers is a lasting patch." | Changes vanish when containers are replaced; build a new artifact. |
| "Rollbacks are always safe." | Can restore old CVEs; manage risk and fix-forward when needed. |
| "Distro backports must bump the upstream version." | Package revisions can change while upstream version strings remain fixed. |
| "At EOL, just add an exception annotation and you're done." | Requires risk owner, expiry, compensating controls, and migration plan. |

## 24. Review Questions and Scenarios

### Scenario 1 — `stable` Tag Changes on Its Own

A Dockerfile uses `FROM vendor/runtime:stable`. Builds on Monday and Friday yield different image digests even though the app commit did not change.

**Question:** Is this proof the application was compromised? What should change in the pipeline?

**Hint:** Not sufficient. Tags can be mutable and upstream publishes updates. Compare manifests/digests, release notes, provenance, and SBOMs; use digest pinning and tested update PRs.

### Scenario 2 — Base Patched, Yet Pods Still Report CVEs

Vendor updated the base tag, CI rebuilt and scanned cleanly, yet the cluster still reports old findings.

**Hint:** Check whether the newly built output digest was deployed, deployment revisions, stale replicas, `imageID`s, sidecar/init containers, and scanner scope. Upstream updating a tag does not alter bytes in existing Pods.

### Scenario 3 — Scanner Reports Old OpenSSL Version

In a distro image, the scanner sees an upstream version matching a vulnerable release, yet the distro advisory states a fix was backported into the package revision.

**Hint:** Verify release/package revision and official advisory, scan database, fixed status, and VEX evidence if available; do not dismiss findings without recording rationale.

### Scenario 4 — Switching to Alpine Breaks a Python Extension

A team switched from Debian slim to Alpine for smaller size. A native extension fails.

**Hint:** Account for libc differences (`glibc`/`musl`) and wheel/binary compatibility; prioritize supported, compatible bases rather than trading stability solely for size.

### Scenario 5 — Base Image Approaching EOL

The OS is supported until the end of hypothetical year N+1, yet the major runtime hits EOL in 4 months.

**Hint:** Upgrade deadlines depend on the earliest expiring component. Start migrating now, test the new runtime, and do not wait for OS EOL.

### Scenario 6 — Rebuilding Without Refreshing the Base

Every night the pipeline rebuilds the final image pinned to an old base digest. Dashboards boast low build age.

**Hint:** Rebuild freshness differs from base freshness. Track base digest release dates, advisories, and digest refreshes; inspect actual packages in the SBOM.

### Scenario 7 — CVE in Builder Stage

The final image scans clean, yet the builder stage uses a very old compiler image.

**Hint:** Builders affect artifact trustworthiness even if packages leave the runtime. Patch builders, limit CI privileges/secrets, and verify toolchains/provenance.

### Scenario 8 — Multi-Architecture

The image publishes `amd64` and `arm64`. The pipeline scans only `amd64` and deploys to both architectures.

**Hint:** Scan/test each target platform and verify index and child manifests; packages/binaries can differ.

### Scenario 9 — Rollback After a Security Patch

A CVE-patched canary increases latency; automation rolls back to an exploitable digest.

**Hint:** May need fix-forward or an alternate patched build, temporary compensating controls, and authorized risk acceptance; never stay rolled back indefinitely.

### Scenario 10 — SBOM Mismatches Image

The SBOM was stored by tag, and the tag was updated after scan time.

**Hint:** SBOMs must bind to exact artifact digests and platforms. Regenerate/verify evidence for the deployed image; never treat tags as immutable IDs.

### Scenario 11 — Vendor Image Disappears

The upstream registry no longer serves an image the pipeline used; production runs on an unsupported release.

**Hint:** Preserve evidence of running artifacts, locate valid mirrors/sources, verify provenance, and plan migration to a supported base; never pull "lookalike-named" images from strange publishers.

### Scenario 12 — No Shell in Runtime

SRE wants to switch from distroless back to a full image because debugging is difficult.

**Hint:** Use logs, metrics, tracing, and policy-controlled ephemeral debugging rather than bloating production runtimes unnecessarily; if changing bases, evaluate support/compatibility/attack surface.

## 25. DevSecOps Implementation Checklist

### Before Choosing a Base

- [ ] Identify approved publishers/registries and trusted advisory sources.
- [ ] Check separate support lifecycles for OS, language runtime, and image vendor.
- [ ] Select an image meeting compatibility and minimum runtime requirements.
- [ ] Assess package/binary count, CA bundle, libc, timezone, and native dependencies.
- [ ] Select supported platforms and plan tests per architecture.
- [ ] Never treat `latest` tags or small sizes as security evidence.

### When Writing Dockerfiles and Building

- [ ] Inventory every `FROM`, including builder and final stages.
- [ ] Pin digests per policy and include readable release-line names.
- [ ] Avoid ambiguous package installs where reproducible builds are needed; manage repo snapshots/toolchains appropriately.
- [ ] Never embed secrets in Dockerfiles/layers/build args; use CI/build secret mounts where supported.
- [ ] Apply multi-stage builds and remove build tools from runtime.
- [ ] Run non-root, drop capabilities, and limit shell/debug tooling to genuine needs.
- [ ] Scan and generate SBOMs for the final image; review builder supply chain.
- [ ] Capture provenance/signatures and bind to exact output digests.

### When Updating

- [ ] Monitor advisories, support status, and new digests from verifiable sources.
- [ ] Have both scheduled refreshes and event-driven triggers for critical patches.
- [ ] Put digest changes through PRs/version control and require evidence.
- [ ] Compare SBOM/package diffs and before/after findings.
- [ ] Verify libc/runtime, TLS, UID/GID, mounts, entrypoint, and healthchecks.
- [ ] Run unit/integration/security/policy tests on target architectures.
- [ ] Never auto-approve major migrations or bypass policies when tests are missing.

### When Releasing

- [ ] Promote artifacts by tested digest; never silently rebuild after approval.
- [ ] Admission/registry checks source, signature/provenance, and SBOM where configured.
- [ ] Deploy canary/rolling with metrics and rollback/fix-forward plans.
- [ ] Verify `imageID` of all replicas, init containers, and sidecars.
- [ ] Monitor runtime alerts and exposure post-rollout.
- [ ] Never roll back indefinitely to artifacts with actively exploited CVEs.

### Lifecycle Governance

- [ ] Inventory support deadlines and owners for all base images.
- [ ] Start major migrations ahead of EOL with adequate testing buffers.
- [ ] EOL exceptions have risk owner, scope, controls, expiry, and remediation plan.
- [ ] Track image age, patch latency, EOL exposure, pinning coverage, and multi-arch coverage.
- [ ] Maintain runbooks for revoked/compromised images and credential rotation.
- [ ] Retain evidence of digests, release notes, scans, SBOMs, signatures, tests, and deployments.

## 26. Official References

Cross-check the sources below and support policies **for the exact version** at decision time; support schedules and tool capabilities can change.

1. [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM`, multi-stage builds, and build syntax.
2. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): separating builder and final stages.
3. [Docker — Image best practices](https://docs.docker.com/build/building/best-practices/): base images, rebuilds, pinning versions/digests, and updates.
4. [Docker — Building images](https://docs.docker.com/build/concepts/dockerfile/): layers, cache, and organizing Dockerfiles.
5. [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance and SBOMs in Buildx.
6. [OCI — Image specification](https://github.com/opencontainers/image-spec): manifests, indexes, configs, and content-addressable descriptors.
7. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references, digests, and pull policies.
8. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rollouts and replica management.
9. [Debian — Security information](https://www.debian.org/security/): security advisories and distro support mechanisms.
10. [Ubuntu — Releases](https://ubuntu.com/about/release-cycle): release lifecycle model and support scope.
11. [Alpine Linux — Releases](https://alpinelinux.org/releases/): per-version release/support policy.
12. [Node.js — Previous releases](https://nodejs.org/en/about/previous-releases): runtime branch status per published schedule.
13. [Go — Release history](https://go.dev/doc/devel/release): Go lifecycle and release notes.
14. [CycloneDX Specification](https://cyclonedx.org/specification/): SBOM representation standard.
15. [SPDX Specification](https://spdx.dev/specifications/): component and licensing metadata standard.
16. [OpenSSF SLSA](https://slsa.dev/): software supply-chain integrity/provenance concepts.

## 27. Summary

**Base images have lifecycles independent of application source code.** Risk grows with OS/runtime age, vendor patching responsiveness, package surface, and whether the organization actually updates running artifacts.

A sustainable strategy combines:

1. **Choose the right foundation:** supported OS/runtime, trusted publisher, minimal yet compatible base.
2. **Pin and verify:** use digests to identify artifacts while checking signatures/provenance, SBOMs, and support policies.
3. **Never turn digests into a freeze:** monitor upstream, open refresh PRs, rebuild/test on schedule and on security events.
4. **Update end-to-end:** new final images must be scanned, promoted, rolled out, and verified in Kubernetes/container runtimes.
5. **Govern EOL and incidents:** early migration plans, bounded exceptions, risk-assessed rollbacks, and supply-chain response playbooks.

In **DEVSECOPS_CONTAINER_SECURITY**, success is not merely "the Dockerfile uses a small image" or "CI build is green," but the ability to **prove which digest production workloads run, which source that digest came from, whether it remains supported, how it was tested, and when it will be replaced**.
