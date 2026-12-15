# Base image

## Lesson objectives

After this lesson, you will be able to evaluate the trustworthiness of base images used to build containers; verify publishers, registries, digests, signatures, and provenance; select images suited to the runtime and level of minimality; manage OS packages, foundational libraries, and support lifecycles; and establish traceable update, vulnerability scanning, and promotion processes. You will also learn how to handle multi-architecture images, registry mirrors, SBOMs, security exceptions, and test base image usage within an approved scope.

## 1. What is a base image?

A **base image** is the foundational image that a stage in a container build uses as its starting point. It typically provides the root filesystem, operating system or minimal userland, system libraries, certificate store, shell, runtime, or tools required to build and run an application.

In a Dockerfile, a `FROM` instruction selects the base image for a build stage. An image can use multiple base images in a multi-stage build: the initial stage contains compilers and build tools; the final stage uses a smaller runtime image to run the application.

Base images can originate from:

- Official images published by a project/language or vendor.
- Images provided by cloud providers or container platforms.
- Linux distribution images such as Debian, Ubuntu, Alpine, or Red Hat UBI.
- Runtime images such as Node.js, Python, Java, .NET, or Go.
- Minimal images such as distroless or `scratch`.
- Internal images built and maintained by the organization.
- Specialized images preloaded with agents, certificates, runtimes, or business libraries.

A base image is a direct component of the software supply chain. If a foundational image is substituted, contains malicious packages, or no longer receives patches, every downstream image inheriting from it can carry the same risk. A popular base image used by hundreds of services can create a large blast radius when a vulnerability or supply-chain incident occurs.

## 2. Why do base images belong to the attack surface?

A base image affects the code and components running inside a container. It can contain package managers, shells, libc, OpenSSL, CA certificates, runtimes, users/groups, cron, SSH clients, debug tools, and native libraries. These components can expand the exploit surface even when the application does not directly use them.

Common risks:

- **Untrusted source:** images pulled from namespaces or registries impersonating a publisher.
- **Mutable tags:** the same tag can point to different contents at different times.
- **Outdated images:** OS packages or runtimes are end-of-life and no longer receive patches.
- **Excess packages:** images contain shells, compilers, package managers, or services unnecessary at runtime.
- **Supply-chain compromise:** publisher accounts, build pipelines, or registries are compromised.
- **Dependency confusion/typosquatting:** images with names closely resembling official sources but controlled by others.
- **Platform mismatch:** multi-architecture manifests point to different images per CPU/OS without inspection.
- **Unclear provenance:** unknown which source, builder, and process produced the image.
- **Unverified signatures:** images pulled and deployed solely based on name/tag.
- **Uncontrolled updates:** upgrading a base image alters runtime behavior or compatibility without testing.

A base image may be trustworthy at build time yet become unsafe when a new CVE is disclosed, its support lifecycle ends, or the publisher revokes the artifact. Therefore, trust must be maintained throughout the image lifecycle, not checked only once when added to a Dockerfile.

## 3. Base images in the container supply chain

A typical flow:

```mermaid
flowchart TD
    S[Approved publisher / source] --> R[Trusted registry or mirror]
    R --> V[Verify digest, signature and provenance]
    V --> B[Build stage uses pinned base image]
    B --> I[Application image]
    I --> Q[Scan and generate SBOM]
    Q --> A[Sign and attest final image]
    A --> P[Promote same digest]
    P --> D[Deployment verifies policy]
```

Trust boundaries to identify:

- Publisher and upstream image build system.
- Public registries, private registries, and internal mirrors.
- DNS, TLS, and authentication when accessing registries.
- Manifest lists and image manifests per platform.
- Digests, signatures, provenance, and SBOMs.
- Build runners, builders, and caches.
- Dockerfiles or build definitions referencing the base image.
- Registries storing the final application image.
- Policy gates, promotion, and deployment runtime.

Do not assume that an image residing in a private registry has already been verified. An internal mirror may simply copy images without verifying publishers, signatures, or digests. Input sources must be controlled before images are permitted into the build pipeline.

## 4. Base image inventory

Organizations must know which base images are referenced, which images have actually been built, and which workloads are running images derived from them.

| Field | Content to record |
|---|---|
| Base image ID | Stable internal identifier |
| Repository/name | Registry, namespace, and image name |
| Tag | Tag used in the build, if any |
| Digest | Immutable digest of the manifest or platform image |
| Publisher | Responsible vendor, project, or internal team |
| Source/provenance | Source repository, builder, and attestation reference |
| Signature | Signer identity, key/certificate, and verification result |
| OS/distribution | Distribution, release, variant, and architecture |
| Runtime | Language/runtime and version if applicable |
| Package inventory | OS packages, native libraries, and tools inside the image |
| Support lifecycle | Release date, end-of-life, and patch policy |
| Consumer | Dockerfile, build pipeline, application image, and workload |
| Scan status | CVEs, malware/policy results, and scan timestamp |
| Owner | Team responsible for updates and exceptions |
| Last verified | Timestamp when digest, signature, and support status were verified |

Discovery sources include Dockerfiles, build manifests, lockfiles if present, CI build records, image registries, SBOMs, provenance, Kubernetes workload specs, and runtime inventories. Discover base images used in both build stages and runtime stages; build-stage images can also download dependencies, process source code, and access secrets.

## 5. Selecting trustworthy publishers and image sources

A recognizable image name is insufficient to prove authenticity. Multiple repositories with similar names, spoofed namespaces, or community-maintained images lacking support commitments may exist.

When selecting a source:

- Identify the official publisher and published distribution channel.
- Inspect the organization owning the repository, maintainers, and release process.
- Prefer registries and namespaces approved by the organization.
- Verify image documentation, release cadence, and security policy.
- Check the support lifecycle and how the publisher discloses advisories.
- Verify signatures/provenance if provided by the publisher.
- Avoid images without an owner, release history, or patch mechanism.
- Never pull images from arbitrary URLs or registries specified by untrusted PRs/users.

### 5.1. Official images and verified publishers

Labels such as "official", "verified", or an organization name help identify sources, though exact meanings depend on the registry and platform. Understand what the registry actually verified: publisher identity, build process, signatures, or merely account details. Do not treat a displayed badge as a substitute for digest and provenance checks.

### 5.2. Internal images

Internal images can standardize CAs, timezones, telemetry agents, or runtimes. However, an internal image introduces another product to maintain: Dockerfile, package sources, builder, signing identity, patch cadence, and owner. Simply copying a public base image and failing to update it does not make a private registry safer.

### 5.3. Registry mirrors

Mirrors reduce Internet dependence, improve availability, and control package/image sources. Ensure mirrors preserve exact digests, metadata, signatures, and provenance; enforce synchronization processes, retention, access control, and auditing. Never allow a mirror to silently alter contents under the same tag.

## 6. Tags, digests, and immutability

A tag is a mutable reference name. For example, `runtime:stable` or `ubuntu:24.04` can point to different digests when the publisher updates them. This is convenient for updates but does not guarantee reproducible builds.

A digest uniquely identifies the exact manifest/image contents. When a Dockerfile references a digest, the builder pulls the exact contents matching that digest, provided the registry and transport are verified.

Syntax example:

```dockerfile
FROM registry.example.internal/platform/node-runtime:22-slim@sha256:<APPROVED_DIGEST>
```

`<APPROVED_DIGEST>` is an illustrative placeholder, not a deployable digest. Retrieve the real digest from a verified registry and approval process.

Principles:

- Use digests for builds/releases requiring reproducibility and auditability.
- Record human-readable tags alongside actual digests in build metadata.
- Do not rely solely on mutable tags like `latest`, `stable`, or version tags.
- Enable tag immutability on the registry where supported.
- Track new tags and new digests to perform intentional updates.
- Do not treat digest pinning as a vulnerability patch; old digests can still contain CVEs.

### 6.1. Multi-platform image digests

A single tag can point to a manifest list/index containing multiple images for `linux/amd64`, `linux/arm64`, or other platforms. The index digest identifies the manifest collection; each platform has its own digest. Record which platform the builder selected and scan the corresponding images.

If only one platform is inspected, images deployed on other architectures may contain different packages or binaries. Deployment policies should verify the exact platform manifest in use.

## 7. Manifests, layers, and internal image components

A container image typically consists of a manifest, config, and a set of layers. The base image contributes filesystem layers plus metadata such as environment, entrypoint, user, and history.

When evaluating, examine:

- OS release and package repositories.
- Kernel-facing userland libraries such as libc and network/crypto libraries.
- OpenSSL or equivalent TLS library.
- CA certificate bundle.
- Shell, core utilities, and package managers.
- Runtimes and native extensions.
- Users/groups, file permissions, and default working directory.
- Entrypoint, CMD, environment, and exposed metadata.
- Setuid/setgid binaries or file capabilities if present.
- Packages unused by the application that remain present.

Not every file in an image is exploitable from the application; evaluate reachability and runtime exposure. However, excess packages increase the number of components to monitor, provide additional tools for attackers post-compromise, and can carry unpatched vulnerabilities.

## 8. Minimal, slim, distroless, and scratch images

Smaller images typically reduce unnecessary packages and tools, though choices must fit runtime, debugging, certificates, timezones, locales, and operational needs.

### 8.1. Slim images

`slim` variants typically strip documentation, caches, or auxiliary packages compared to full images. They may still contain shells, package managers, and system libraries. Inspect the actual inventory rather than inferring from the name suffix alone.

### 8.2. Distroless

Distroless images typically contain only the runtime and libraries needed to run the application, removing shells and package managers. The benefit is reducing tools that could be abused after container compromise.

Trade-offs:

- Direct debugging inside the container is harder.
- Requires understanding CA certificates, timezones, users, and runtime dependencies.
- Some applications require a shell, dynamic linker, or native libraries that are absent.
- Requires a separate debugging workflow via ephemeral debug containers or test environments.
- Distroless images still require publisher, digest, signature, CVE, and support lifecycle verification.

Having no shell does not mean a container cannot be exploited. The application can still contain flaws, the runtime can be abused, and the process can still access networks/data according to granted privileges.

### 8.3. Scratch

`scratch` is an empty base, suitable for static binaries or self-contained artifacts. The image must carry required runtime files such as CA bundles or timezone data if needed by the application. A dynamically linked binary can fail when libc or shared libraries are missing.

### 8.4. Choosing by threat model

Select the smallest image that can be operated and patched. If debugging tools are needed, keep them in build/debug stages or separate ephemeral debug images rather than adding them to production runtime images by default.

## 9. OS packages and dependency lifecycles

A base image may contain many packages distributed through the OS package manager. Each package has its own version, maintainer, advisories, and support period.

Controls:

- Identify the OS release and configured repositories.
- Use official repositories or approved mirrors.
- Track package versions and security advisories.
- Update base images periodically and upon emergency patches.
- Remove unnecessary packages if the build process permits.
- Pin package versions or repository snapshots when reproducibility is needed, with a process to update snapshots.
- Avoid unverified repositories or scripts downloading packages from arbitrary URLs.
- Inspect native libraries and indirectly installed packages.

### 9.1. Patching and rebuilding

Container images are typically immutable once built. When an OS package receives a patch, the standard approach is updating the base image or input packages, building a new image, scanning, signing, and deploying the new image. Do not rely on entering production containers and running package managers to patch in place; runtime state then diverges from verified artifacts and becomes hard to reproduce.

### 9.2. Rebuild cadence

Establish a rebuild schedule based on risk, support lifecycle, and advisories. Foundational images with actively exploited critical packages require a faster update process than normal rebuild cadences. Images whose application source has not changed may still require rebuilding solely to pick up OS patches.

### 9.3. End-of-life

When an OS distribution or runtime reaches end-of-support, the image may stop receiving security updates. Plan migrations prior to the EOL date, test compatibility, and remove old images from allowlists. Exceptions require an owner, risk acceptance, compensating controls, and a clear end date.

## 10. Base images for build stages and runtime stages

Build stages and runtime stages have different requirements. A build stage may require compilers, package managers, Git, headers, and toolchains; runtime typically needs only the binary, runtime libraries, and certificates.

Multi-stage builds separate these two groups:

```dockerfile
FROM registry.example.internal/build/go:1.24@sha256:<BUILD_DIGEST> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/service ./cmd/service

FROM registry.example.internal/runtime/distroless-static@sha256:<RUNTIME_DIGEST>
COPY --from=build /out/service /service
USER 65532:65532
ENTRYPOINT ["/service"]
```

Digests in the example are placeholders. Select real approved images, digests, and platforms; the example only illustrates separating build tools from runtime.

Review:

- The build stage does not inadvertently become the final runtime image.
- Only necessary artifacts are copied into the final stage.
- `.git`, test fixtures, secrets, or build logs are not copied to runtime.
- The final stage contains the CA bundle, timezone, or libraries the application truly needs.
- The runtime user is non-root unless justified.
- Base images of both build and runtime stages are inventoried and scanned.

Do not scan only the final image while ignoring the build image. The build stage can contain credentials, source code, dependencies, and toolchains; protect its runner, cache, network, and lifecycle.

## 11. Users, permissions, and default metadata

A base image may default to root or create an unprivileged user. Inspect `USER`, UID/GID, home directories, filesystem ownership, and runtime file permissions.

Principles:

- Choose images supporting non-root execution or create a dedicated user in the final stage.
- Do not assume fixed UIDs across images/variants; verify per publisher.
- Do not grant login shells or home directories containing secrets unless needed.
- Keep binaries and configs writable only where necessary.
- Avoid setuid/setgid files and unnecessary capabilities.
- Consider a read-only root filesystem at runtime.
- Do not put credentials into `ENV`, `LABEL`, history, or default commands.

A base image does not determine all of runtime security. Kubernetes `securityContext`, container runtime, seccomp, AppArmor/SELinux, capabilities, and volume mounts must also be configured. However, the image should support running with least privilege rather than forcing deployments to grant privileges.

## 12. CA certificates, TLS libraries, and trust stores

Base images typically supply the CA bundle and TLS library applications use to verify endpoints. An outdated CA bundle can break legitimate connections; unnecessary or untrusted CAs expand the trust set.

Check:

- Which package provides the CA bundle and how is it updated?
- Does the image contain internal private CAs? Who manages and rotates them?
- Does the application use the OS trust store or its own bundle?
- Has hostname verification or certificate validation been disabled to work around errors?
- Is the TLS library version supported and receiving patches?
- Are private keys/certificates copied into shared base images?

Do not bake private keys, service credentials, or environment-specific certificates into shared base images. If a private CA is required, manage it through a separate configuration layer with an owner, version, and rotation policy; do not turn shared base images into secret stores.

## 13. Multi-architecture and platform variants

Base images can provide manifest lists for multiple architectures such as `amd64` and `arm64`. Platform images can differ in package versions, build flags, native libraries, and filesystem contents.

Controls:

- Specify target platforms in the build pipeline.
- Verify manifest indexes and platform-specific digests.
- Scan every published platform.
- Check native dependencies and binary compatibility.
- Test runtime on each supported architecture.
- Do not assume a single platform digest represents all platforms.
- Verify builders do not silently select a platform different from the deployment target.

For cross-builds, distinguish build platform and target platform. Tools running on the builder host may differ from binaries/runtimes placed into the final image. Inspect build outputs and provenance to avoid confusion.

## 14. Signatures and base image verification

Signatures help verify an artifact was signed by a trusted identity/key and contents have not changed since signing. Provenance provides information about the source, builder, and artifact creation process.

A base image verification policy may require:

- Repository/namespace belongs to an approved publisher.
- Digest matches scanned and inventoried contents.
- Signature is valid against the configured trust root.
- Signer identity matches the publisher/project and is not revoked.
- Provenance comes from an allowed builder and source repository.
- Build parameters, source ref, and dependencies comply with policy.
- SBOM or package inventory is available.
- Image is not on a revoked or prohibited list.

### 14.1. Keys and trust roots

If verifying signatures with keys/certificates, manage trust roots and rotation per publisher. Do not arbitrarily pin embedded public keys without an update plan; do not accept every signer merely because a signature is cryptographically valid.

### 14.2. A valid signature does not mean an image is safe

A signature proves contents were signed by the corresponding identity; a publisher can still release an image containing vulnerabilities or inappropriate packages. Combine signatures, provenance, SBOMs, vulnerability scans, support status, and runtime policies.

### 14.3. Pre-build and pre-deploy verification

Verify base images before the builder uses them to avoid pulling unapproved images. After creating the application image, sign and verify the final artifact prior to deployment. The two steps protect different boundaries: input sources and released artifacts.

## 15. SBOM and vulnerability scanning

An SBOM (Software Bill of Materials) lists software components in an image. For base images, an SBOM helps identify packages, versions, suppliers, and dependencies for advisory matching.

Recommendations:

- Generate or retrieve SBOMs bound to specific digests.
- Include OS packages, runtimes, native libraries, and application dependencies where possible.
- Store platform/architecture metadata.
- Track CVEs and vendor advisories by package version.
- Scan both input images and final application images.
- Rescan when new advisories are disclosed, even for un-rebuilt images.
- Retain scan history bound to digests and timestamps.

### 15.1. Prioritizing CVEs

Do not rely solely on CVSS. Consider:

- Is there a public exploit or evidence of active exploitation?
- Is the package loaded or reachable at runtime?
- Does the service have public exposure or high privileges?
- Is the flaw in a parser, TLS library, libc, runtime, or an unnecessary tool?
- Has the publisher released a patch or mitigation guidance?
- Across how many workloads and environments is the image used?
- Within what timeframe can patches be rebuilt and deployed?

Do not ignore a CVE merely because a package is assumed unused without verifying reachability and how the runtime loads libraries. Nor should every CVE in a build-only package automatically carry the same risk as a library running in production.

### 15.2. Scanners have limitations

Scanners may lack package databases, fail to identify custom binaries, or report false positives. SBOMs can also be incomplete. Combine scanners with provenance, package manager metadata, image inspection, vendor advisories, and runtime inventory.

## 16. Updating base images and version management

Digest pinning creates stability, yet requires an intentional update process. A solid workflow:

1. Monitor publisher releases, security advisories, and EOL dates.
2. Identify new digests and verify publisher/signature/provenance.
3. Generate a package diff between old and new digests.
4. Scan for CVEs and check changes to runtimes/CAs/TLS libraries.
5. Update base image references in source/IaC.
6. Run builds, unit/integration tests, and compatibility tests.
7. Generate SBOM/provenance for the new image.
8. Review policy gates and remaining exceptions.
9. Sign, store in registry, and promote the new digest.
10. Monitor deployments and retire old images per retention policy.

### 16.1. Emergency security updates

When a critical CVE or actively exploited flaw arises, identify affected images via SBOMs and base-image lineage. Prioritize rebuilding images with vulnerable packages, run risk-appropriate minimal testing, and deploy via emergency procedures. Do not merely update the tag in the Dockerfile and assume running workloads are patched; running images must be rebuilt and redeployed.

### 16.2. Pinning and automated updates

Bots can open PRs to update digests. Bots should generate diffs showing package changes, advisories, and support information. PRs still require appropriate checks and approvals; do not auto-merge all new digests if the image or publisher carries risk.

## 17. Custom base images and golden images

Organizations can create custom/golden base images to standardize runtimes, CAs, timezones, telemetry, or policies. This is useful when many applications share requirements, though it makes the organization responsible for maintaining a foundational artifact.

The management process should include:

- Clear owner and purpose.
- Version-controlled Dockerfile/build definition source.
- Approved package list and justification for necessity.
- Isolated builder and trusted dependency sources.
- Build provenance, SBOM, and signatures.
- Pre-release scans and policy gates.
- Release cadence and security patch SLA.
- Versioning and deprecation policy.
- Compatibility testing with consumers.
- Image revocation and consumer notification procedures.

Do not use custom base images to bundle every convenience tool into a single shared image. Every added package increases patching costs and the exploit surface for all consumers.

### 17.1. Golden image does not mean immutable forever

A standardized golden image must still be updated. If teams pin old digests without alerts upon end-of-support, standardization inadvertently spreads vulnerabilities. Measure which consumers use which digests and enforce migration deadlines.

## 18. Registries, mirrors, and access control

Registries distribute base images and application images. Registry controls affect artifact availability, origin, and integrity.

Controls:

- Authentication and TLS for pull/push.
- Separate pull, push, delete, overwrite, and admin permissions.
- Scope repositories by team and purpose.
- Prohibit anonymous pushes to internal registries.
- Protect robot accounts, deploy tokens, and replication credentials.
- Enable auditing for manifest/tag updates, deletions, and replication.
- Use immutable tags if supported; deployments reference digests.
- Restrict mirror sources and synchronization workflows.
- Verify registries do not alter digests or signature metadata.
- Maintain retention/cleanup policies that preserve images needed for rollback and investigations.

If a mirror syncs from multiple upstreams, give each source a dedicated policy. Never allow an arbitrary namespace to overwrite a base image named like an official image.

## 19. Runtime hardening related to base images

Base images are part of runtime security. Images should support deployments with least privilege:

- Default non-root user or explicitly configured UID/GID.
- Exclude SSH daemons, package managers, or debug tools unless required.
- Direct entrypoint, minimizing unnecessary shell wrappers.
- Minimal filesystem permissions and support for a read-only root filesystem.
- No secrets, private keys, or environment-specific configs.
- Maintained CA bundle and TLS library.
- No unnecessary setuid/setgid binaries or capabilities.
- Unnecessary packages and services removed.

The runtime platform still needs `allowPrivilegeEscalation`, capability drops, seccomp, AppArmor/SELinux, network policies, read-only filesystems, and resource limits configured. A non-root base image does not by itself prevent containers from running privileged or mounting the host filesystem.

## 20. Handling revoked or suspected compromised images

If a publisher announces an image is compromised, a signature is revoked, or a registry shows signs of tampering:

1. Identify repository, tag, digest, platform, and pull timestamps.
2. Find all application images inheriting that base image via SBOM/provenance/lineage.
3. Halt pulls, builds, and promotions of affected images per incident procedures.
4. Place the digest on a denylist or controlled policy block.
5. Preserve registry audits, redacted build logs, provenance, and image metadata.
6. Identify builders, mirrors, credentials, or signing identities that may have been compromised.
7. Revoke/rotate related credentials if there are signs of exposure.
8. Select a verified replacement base image or rebuild from trusted source.
9. Scan, generate SBOM/provenance, sign, and release a new digest.
10. Redeploy affected workloads and verify runtime digests.
11. Monitor anomalous behavior of workloads that ran the suspected image.
12. Update allowlists, policies, and notify all consumers.

Do not merely delete the tag from the registry and consider the incident closed. Images may remain cached on nodes, mirrors, or runtimes; running workloads continue using the old filesystem until replaced.

## 21. Controlled base image testing

Testing must define repositories, base images, digests, platforms, builders, registries, application images, and environments. Do not pull real malicious images or execute unsafe payloads on production machines/clusters.

Reference process:

1. **Confirm scope:** list Dockerfiles, stages, repositories, platforms, and owners.
2. **Source inventory:** check registries, namespaces, publishers, and support lifecycles.
3. **Verify digests:** compare declared digests against digests actually used by the builder.
4. **Verify signatures/provenance:** use test policies to inspect signer, source, and builder identities.
5. **Check multi-architecture manifests:** verify platform indexes and each published platform digest.
6. **Check package inventory:** generate SBOMs and reconcile OS/runtime/native packages.
7. **Check CVEs:** verify scanners detect packages, versions, and advisories using test images with known results.
8. **Check support:** reconcile release/EOL dates and update workflows.
9. **Check minimality:** verify whether shells, package managers, compilers, and debug tools are needed at runtime.
10. **Check non-root:** run the image in a test environment with expected user and filesystem policies.
11. **Check CA/TLS:** verify trust store, certificate chains, and hostname behavior.
12. **Check mirrors:** compare digests and metadata before/after synchronization.
13. **Check update flow:** update a test digest, run tests, and generate new SBOM/provenance.
14. **Check deployment policy:** verify runtime rejects unsigned, revoked, or non-allowlisted digests.
15. **Retest:** verify images are built, signed, and deployed using exact approved digests.

Prioritize metadata, SBOMs, test images, and staging. There is no need to execute unknown-source images on privileged hosts to prove a source is untrusted; block them by policy and verify via manifests/signatures. If runtime behavior testing is needed, use an isolated sandbox without secrets or sensitive network access.

## 22. Recording findings and prioritizing remediation

A base image finding should document repository/tag/digest, platform, publisher, provenance, packages/CVEs, consumer workloads, exposure, owner, and evidence. Do not record only tag names because tags can change.

| Finding | Potential impact | Remediation guidance |
|---|---|---|
| Base image from unverified publisher | Counterfeit or substituted image | Allow only approved sources and signers |
| Dockerfile uses mutable tag | Unreproducible builds, hard to trace | Pin digests and record metadata |
| Image is EOL | No further security patches | Migrate to a supported release |
| Runtime image contains excess compilers/debug tools | Larger post-compromise attack surface | Use minimal runtime images/multi-stage builds |
| OS package has critical CVE | Exploitation of foundational library or tool | Rebuild from patched digest and redeploy |
| Signatures/provenance unverified | Unknown who produced artifact | Pre-build verification gate |
| Mirror alters contents under tag | Artifact substitution | Compare digests, audit, and use immutable references |
| Only amd64 scanned, arm64 deployed | Platform-specific vulnerabilities missed | Scan/test all published platforms |
| Golden image lacks owner | Updates and advisories unhandled | Assign owner, cadence, and deprecation policy |
| Base image contains private keys/secrets | Credential exposure across all consumers | Remove secrets, rotate, and rebuild |
| Runtime runs as root by image default | Amplified impact when app is exploited | Non-root and runtime `securityContext` |

Prioritize by exposure, whether packages are executable, container privileges, number of inheriting workloads, and real-world exploitability. A CVE in a TLS library loaded by all public services may take higher priority than a package existing only in a build stage stripped from runtime, though build-pipeline risk must still be evaluated.

## 23. Example: standardizing base images for a SaaS platform

An organization operates many Node.js and Go services on Kubernetes. Previously each team chose images independently; some used `latest`, and others used full images containing compilers and shells. When a new advisory arrived, the platform team could not tell which services inherited the affected package.

The organization establishes a workflow:

- Create an approved base image catalog by runtime and platform.
- Each image has an owner, support lifecycle, digest, signature, provenance, and SBOM.
- Use an internal registry mirror while preserving upstream digests and metadata.
- Dockerfiles pin digests; a bot opens PRs for releases or security updates.
- Build stages use dedicated toolchain images; runtime stages use appropriate slim/distroless images.
- Runtime images run non-root and contain no secrets or excess debug tools.
- CI verifies publisher/signature before building and scans the final image.
- SBOM/provenance links application images to base digests.
- Policy gates block EOL images, digests outside the allowlist, or invalid signatures.
- Runtime inventory links running digests to the catalog to locate affected workloads when CVEs appear.

During a review, the team discovers a base image tag pointed to a new digest on the mirror while a pipeline still built from a stale cache. They compare upstream, mirror, and build-record digests, then refresh the mirror in a controlled manner, rebuild images, and verify SBOMs. They also add an alert whenever a build uses a digest no longer in the approved catalog.

## 24. Monitoring base image changes

Base images change when publishers release new digests, OS packages are patched, runtimes upgrade versions, support lifecycles change, or registries/namespaces migrate.

Monitor:

- New digests/tags and manifest list changes.
- Publisher, repository, namespace, or registry endpoint changes.
- Signature, signer identity, provenance, or trust root changes.
- OS release, runtime version, and package inventory changes.
- New CVEs/advisories and patched packages.
- Support/EOL dates and deprecation notices.
- CA bundle, TLS library, and native library changes.
- New or discontinued platform/architecture variants.
- Registry mirror, replication, and access policy changes.
- Consumer Dockerfiles pinning stale digests or using non-catalog images.
- Runtime workloads still running revoked or unsupported digests.

Place the base image catalog and allowlist under version control. Use policy-as-code to block `latest`, disallowed registries, unverified digests, EOL images, or missing provenance. Update bots must open PRs with package diffs and advisories for owner review.

Useful metrics:

- Percentage of workloads using base images with owners and support status.
- Percentage of builds pinning digests and verifying signatures/provenance.
- Count of digests outside the approved catalog.
- Count of EOL images in active use.
- Count of critical/high CVEs by consumer and age.
- Time from advisory to rebuild and redeploy.
- Percentage of platform images fully scanned.
- Percentage of runtime images running non-root without excess packages.
- Count of mirror digest mismatches or registry policy violations.
- Count of workloads still running revoked digests.

## 25. Common misconceptions

- **"Popular images are definitely trustworthy."** Popular names do not prove publisher, digest, or provenance.
- **"A private registry means images are safe."** Private registries can hold unverified or outdated images.
- **"Pinning a digest is enough."** Digests guarantee fixed content references, not vulnerability-free contents.
- **"Version tags do not change."** Registries may allow tags to point to different digests.
- **"Small images have no vulnerabilities."** Minimal images still contain runtimes and libraries requiring patches.
- **"Distroless cannot be exploited."** Applications and runtimes can still have flaws; lacking a shell only removes part of an attacker's toolkit.
- **"CVEs in unused packages can be ignored."** Verify whether packages are reachable/loaded at runtime and assess exploitability.
- **"Build stages need no protection."** Build stages hold source code, dependencies, credentials, and network access.
- **"Shared golden images need no owner."** Shared foundational images carry a large blast radius and require dedicated lifecycles.
- **"Passing a scan means an image is trustworthy."** Scanners do not prove publisher, provenance, or integrity.
- **"Mirrors can change tags without verification."** Contents must be reconciled against source digests and metadata.
- **"Updating the Dockerfile patches workloads."** New digests must be rebuilt, released, and redeployed.
- **"Non-root in the image prevents all privilege escalation."** Runtime `securityContext` and host/container configurations remain vital.
- **"One digest covers every architecture."** A manifest index can reference distinct platform images.

## 26. Base image review checklist

- [ ] Are base images inventoried across all build stages and runtime stages?
- [ ] Are publishers, namespaces, registries, and sources verified?
- [ ] Do images have owners, release cadences, security policies, and support lifecycles?
- [ ] Do Dockerfiles pin digests for builds requiring reproducibility?
- [ ] Are digests reconciled against actual registry/mirror contents?
- [ ] Are signatures, signer identities, and provenance verified before use?
- [ ] Are multi-platform manifests and individual platform digests inventoried/scanned?
- [ ] Are OS releases, runtimes, CA bundles, TLS libraries, and native packages tracked?
- [ ] Do images contain excess packages, shells, compilers, package managers, or debug tools?
- [ ] Are slim/distroless/scratch images used appropriately while maintaining operations and patching?
- [ ] Do final runtime images run non-root and support minimal filesystem permissions?
- [ ] Are base images free of secrets, private keys, or environment-specific configs?
- [ ] Do package sources, mirrors, and replication enforce authentication, TLS, audits, and digest verification?
- [ ] Are SBOMs bound to digests and inclusive of OS/runtime/native dependencies?
- [ ] Are vulnerability scans run on base images and final application images?
- [ ] Are CVEs prioritized by exploitability, reachability, exposure, and consumer count?
- [ ] Are rebuild schedules, security patch SLAs, and EOL/migration processes in place?
- [ ] Do custom/golden images have owners, build provenance, signatures, and deprecation policies?
- [ ] Do deployments verify digests/signatures and block revoked or non-allowlisted images?
- [ ] Can the runtime inventory locate workloads still running stale or affected digests?
- [ ] Is testing conducted using test images/staging and within approved scope?

## Conclusion

A base image is the software foundation inherited by every downstream image and workload using it. Safe management requires verifying publishers, registries, digests, signatures, and provenance; understanding internal packages/runtimes; choosing minimal yet supported images; updating and rebuilding per advisories; and binding SBOMs, scans, policies, and runtime inventories to specific digests. When an organization manages base images as artifacts with clear owners and lifecycles, risks from counterfeit images, outdated packages, excess dependencies, and supply-source changes can be detected and addressed before spreading to production.
