# SBOMs and Traceability of Packaged Components

In the **Image Security and Software Supply Chain Fundamentals** chapter, the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. To protect images across the deployment lifecycle, operations teams must know precisely which components were packaged: the base OS, system packages, language libraries, binaries, direct dependencies, and transitive dependencies.

A **Software Bill of Materials (SBOM)** is a structured inventory of components inside a piece of software or artifact. For containers, an SBOM describes components detected within an image or within a specific build scope. It supports inventory management, vulnerability detection, license review, incident impact analysis, and tracing from a package to deployed images.

An SBOM is useful only when accurately bound to the artifact it describes. An SBOM file sharing an image's name—without digest, platform, creation timestamp, and tool info—can be mistakenly matched to a different version. Image tags can change; therefore, bind SBOMs to the immutable digest of the image manifest or image index and store enough metadata to reconstruct provenance.

## 1. What Problems Does an SBOM Solve?

A container image can hold numerous components assembled across multiple steps:

- The base image and OS packages such as `libc`, `openssl`, `curl`, or `ca-certificates`.
- Packages installed via `apt`, `apk`, `dnf`, or other package managers.
- Application libraries such as Maven/Gradle dependencies, npm packages, Python wheels, or NuGet packages.
- Compiled binaries or downloaded executables inside the image.
- Runtimes, agents, plugins, monitoring tools, and helper utilities.
- Components copied from build stages into the final stage.
- Components added by image vendors or development teams.

Looking at a Dockerfile alone cannot always reveal everything inside the final image. Base images can change, dependencies can resolve differently at build time, package managers pull transitive dependencies, and binaries may be copied from another build stage. An SBOM supplies the inventory to answer "which components does this artifact contain?".

Scenarios supported by SBOMs:

| Scenario | Question to Answer |
|---|---|
| Newly disclosed vulnerability | Which images contain the affected package and version? |
| Investigating production images | Which components make up the running artifact? |
| Base image upgrade | Which OS packages changed between two versions? |
| License review | Which components carry licenses or distribution obligations requiring review? |
| Dependency assessment | Which packages are direct dependencies and which are transitive? |
| Incident response | Which deployments are running a digest containing a compromised component? |
| Supply chain audit | Can the SBOM be proven bound to the right image and build pipeline? |

SBOMs make inventories machine-readable and automatable. They do not by themselves prove an image is secure, replace security testing, or guarantee every single component was detected.

## 2. What Information Does an SBOM Describe?

A good SBOM generally holds two categories of data: document metadata and per-component information.

### Document Metadata

Metadata identifies the SBOM document and the scope it describes:

- SBOM document name and version.
- Format standard and specification version.
- Creation timestamp.
- Generating tool or organization.
- Root component or described artifact.
- Image repository, reference tag, and digest.
- Platform/architecture for multi-architecture images.
- Build/source revision or provenance reference if available.
- Inventory scope: final image, build environment, source project, or a set of files.

### Component Information

Each component may include:

| Field | Purpose |
|---|---|
| Name | Package or component name |
| Version | Detected version |
| Supplier/Publisher | Vendor or issuing entity if known |
| Package URL (PURL) | Ecosystem-specific package identifier |
| CPE | Product identifier under Common Platform Enumeration if mappable |
| Hash/checksum | Content fingerprint of the package or file |
| License | Declared or detected license |
| External references | Links to project pages, advisories, VCS, or docs |
| Dependency relationships | Dependency graph between components |
| Scope/type | Component type such as application, library, framework, OS package, or file |

Not every scanner populates every field. For example, a static binary may be detected by file and hash without reliable package manager metadata, supplier, or license. SBOMs should clearly surface unknown or undetermined fields rather than guessing uncertain values.

## 3. Package Identification: Name and Version Are Sometimes Insufficient

Package names can collide across ecosystems. For example, `commons-io` in Maven and a similarly named package in another registry are not necessarily the same component. Versioning conventions can also differ between distro packages and upstream projects.

**Package URL (PURL)** offers a structured identifier comprising ecosystem type, namespace, name, version, and optional qualifiers/subpaths.

Illustrative examples:

~~~text
pkg:maven/org.apache.commons/commons-io@2.16.1
pkg:npm/%40example/parser@4.2.0
pkg:pypi/requests@2.32.3
pkg:deb/debian/openssl@3.0.14-1~deb12u1
pkg:apk/alpine/openssl@3.3.2-r0
~~~

PURLs help package tools disambiguate components by ecosystem. When tracing, match using both package type and version rather than searching a bare name string.

CPEs are often used in vulnerability databases and asset managers. Mapping packages to CPEs can be imprecise or unavailable, especially for distro packages with backported patches. Store PURLs and other identifiers where available, and review official distributor advisories.

### Distro Versions Can Differ from Upstream Versions

Linux distributions can backport security fixes without altering upstream version prefixes the way users expect. For instance, Debian package versions append custom revisions or suffixes. Scanners comparing raw upstream strings may misreport impact status.

When evaluating a CVE, examine:

- Package ecosystem and distribution.
- Full version including release/revision.
- Distributor advisories.
- Patch status and changelogs.
- Affected configurations or modules.
- VEX statements if published by the organization.

An SBOM provides identity and version to start an investigation; it does not determine on its own whether a package is exploitable in a specific workload.

## 4. Two Common Formats: SPDX and CycloneDX

SPDX and CycloneDX are two widely adopted SBOM standards. Both represent components, metadata, and relationships, though they differ in structure, terminology, and tool ecosystems.

| Criterion | SPDX | CycloneDX |
|---|---|---|
| Focus | Standard describing components, packages, files, and licenses; widely used in compliance and supply chain | BOM standard for software/hardware/services and supply chain security workflows |
| Metadata | Document creation info, namespace, creators | BOM metadata, timestamp, tools, authors, root component |
| Components | Packages, files, snippets, and external references | Components, services, hashes, licenses, properties |
| Relationships | SPDX relationships across packages/files/documents | Dependency graph and `bom-ref` |
| Licenses | Structured license identifiers and expressions | License objects and expressions |
| Interchange formats | Tag-value, JSON, YAML, RDF/XML depending on version/tool | JSON and XML depending on version/tool |
| Use cases | Inventory, license compliance, provenance, and package/file traceability | Inventory, dependency graphs, security analysis, VEX, and supply-chain workflows |

Neither format automatically guarantees a complete SBOM. Quality depends on source data, scanner detection capabilities, build configuration, scan scope, and how the pipeline links the document to the artifact.

### Choosing a Format Based on Your System

- Choose SPDX when your organization already has license compliance workflows or systems requiring SPDX.
- Choose CycloneDX when pipelines and security tools already support CycloneDX component/dependency graphs, vulnerability analysis, or VEX.
- If multiple formats are needed, generate them from a single controlled inventory and retain metadata for cross-checking.
- Never manually edit an SBOM and keep treating it as raw scanner output; any transformations should be documented.

## 5. SBOMs for Source Projects, Builds, and Final Images

Distinguish source project SBOMs from final image SBOMs.

| Scope | Components Potentially Included | Purpose |
|---|---|---|
| Source SBOM | Dependencies declared in manifests, lockfiles, source packages | Source-level dependency and license review |
| Build SBOM | Build tools, compilers, plugins, build-time dependencies, and toolchains | Traceability of the build environment |
| Final image SBOM | Packages and files actually inside the distributed image | Inventory of the deployable artifact |
| Runtime inventory | Components loaded or added dynamically while running | Complements static view when apps load plugins/dynamic modules |

Multi-stage Dockerfile example:

~~~dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /src
COPY pom.xml .
COPY src ./src
RUN mvn -B -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /src/target/orders.jar /app/orders.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/orders.jar"]
~~~

The final image does not necessarily contain Maven, compilers, or all build dependencies. An SBOM generated from the source project may list many dependencies absent from the final image; conversely, the final image may contain OS packages or binaries absent from the application's lockfile.

For production image governance, generate SBOMs from the **final image artifact**. You can supplement with source/build SBOMs for full end-to-end traceability, provided the scope of each document is clearly labeled.

## 6. How Layers and Filesystems Affect SBOMs

An OCI image consists of a manifest/config and filesystem layers. When a container runs, the runtime presents a merged filesystem. SBOM scanners usually inspect the final merged filesystem and readable metadata/package databases.

Key caveats:

- A package installed in an earlier layer and removed in a later layer may disappear from the merged filesystem, yet bytes from the old layer still reside in image blobs.
- Package manager databases may not reflect manually copied binaries or statically linked libraries.
- A file can be overwritten without changing package metadata.
- Multi-stage builds may copy only the final binary; scanners must analyze that binary to detect embedded libraries.
- Layer caches and build contexts do not equal final image contents.
- Distroless or `scratch` images may lack package databases, requiring scanners capable of file/binary analysis and build-source inspection.

Know whether your scanner reports an inventory of the merged filesystem, package databases, file-level components, or a combination. Never assume an SBOM lists every byte in every layer or every statically linked library.

For sensitive images, record both manifest/index digests and platform info. When layer-level traceability is needed, also store layer digests from the image manifest/config and corresponding analysis outputs.

## 7. Binding an SBOM to an Image via Digest

A tag like `orders-api:1.4` is a reference name that can be updated to point to different content. A digest is a content identifier derived from the hash of the manifest or image index.

Immutable reference example:

~~~text
registry.example.com/team/orders-api@sha256:0123456789abcdef...
~~~

When generating an SBOM, record at minimum:

- Registry/repository.
- Image manifest digest or image index digest.
- Corresponding platform/architecture.
- Tag at build time as reference metadata.
- Image config/layer digests if pipeline policy requires deep traceability.
- Source revision and build identifier.
- Scan timestamp and scanner version.

Do not name files simply `orders-api-1.4.sbom.json`. If tag `1.4` is re-pushed, that file may no longer describe the current artifact. Use digests in filenames or metadata to prevent mismatching.

### Multi-Architecture Images

A tag can point to an OCI image index containing multiple child manifests, such as `linux/amd64` and `linux/arm64`. Platforms can differ in packages, binaries, dependencies, or versions due to separate builds.

Therefore:

1. Record the index digest.
2. Record each platform's manifest digest.
3. Generate or store a corresponding SBOM per platform.
4. Link platform SBOMs to the top-level index/attestation.
5. At deployment, identify the actual platform running.

An SBOM for `linux/amd64` does not automatically represent `linux/arm64` completely.

## 8. Generating an Image SBOM with Syft

Syft detects packages and components from images, filesystems, or source directories and outputs multiple SBOM formats.

Example generating a CycloneDX SBOM from an image:

~~~bash
syft registry.example.com/team/orders-api:1.4 \
  -o cyclonedx-json \
  > orders-api-1.4.cdx.json
~~~

Example outputting SPDX JSON:

~~~bash
syft registry.example.com/team/orders-api:1.4 \
  -o spdx-json \
  > orders-api-1.4.spdx.json
~~~

For pushed images, scan by digest:

~~~bash
syft registry.example.com/team/orders-api@sha256:IMAGE_DIGEST \
  -o cyclonedx-json \
  > orders-api-IMAGE_DIGEST.cdx.json
~~~

`IMAGE_DIGEST` strings are placeholders and must be replaced with real digests. Syft can read images from registries or the Docker daemon depending on the target syntax and authentication config.

Quickly verify the output file:

~~~bash
test -s orders-api-IMAGE_DIGEST.cdx.json
head -n 20 orders-api-IMAGE_DIGEST.cdx.json
~~~

In pipelines, pin the Syft version, capture logs, and check exit codes. Avoid pulling whatever latest scanner version exists on every build if reproducible results are required.

## 9. Generating SBOMs Directly in the Build Process

BuildKit and Docker Buildx can produce SBOM attestations during builds. Example:

~~~bash
docker buildx build \
  --sbom=true \
  --provenance=true \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/orders-api:1.4 \
  --push \
  .
~~~

Depending on Buildx/BuildKit version, registry, and builder setup, how attestations are generated, stored, and fetched can vary. Confirm the registry retains attestation manifests/referrers and deployment tools can read them.

Build-time SBOMs tie directly into image creation and can ship alongside provenance. Still verify scanner coverage and per-platform outputs, particularly for copied binaries, script-installed packages, or statically linked dependencies.

A pipeline can combine:

1. Build the image from a defined source revision.
2. Generate an SBOM for the final image.
3. Generate provenance/attestations recording the builder and build inputs.
4. Scan the image and SBOM.
5. Enforce vulnerability/license policies.
6. Sign the image and/or attestations.
7. Push artifacts along with metadata.
8. Deploy by approved digest.

SBOMs, provenance, and signatures serve distinct roles: an SBOM describes components; provenance describes how the artifact was created; signatures verify publisher identity and integrity of the signed object.

## 10. Example CI Pipeline Generating and Storing SBOMs

A simple pipeline can build, scan, and save artifacts:

~~~bash
set -euo pipefail

IMAGE="registry.example.com/team/orders-api:$GIT_COMMIT"
docker buildx build \
  --tag "$IMAGE" \
  --push \
  .

DIGEST_REF="registry.example.com/team/orders-api@$IMAGE_DIGEST"

syft "$DIGEST_REF" \
  -o cyclonedx-json \
  > sbom.cdx.json

test -s sbom.cdx.json

grype "$DIGEST_REF" \
  --fail-on high

sha256sum sbom.cdx.json > sbom.cdx.json.sha256
~~~

This is an illustrative skeleton. Production pipelines must obtain `IMAGE_DIGEST` from Buildx push metadata or the registry, never constructing unverified values. If scanning a tag before resolving the digest, confirm the tag still points to the newly built artifact.

Store alongside the build record:

~~~text
image=registry.example.com/team/orders-api
tag=commit-abc123
image_digest=sha256:<digest>
platform=linux/amd64
source_revision=abc123
builder=buildkit
sbom_format=CycloneDX JSON
sbom_tool=Syft <version>
sbom_sha256=<checksum>
scan_time=<timestamp>
~~~

Fields in this example are illustrative metadata. Release systems must capture real values from pipelines, registries, and scanners.

## 11. SBOM Attestations and Signatures

An SBOM stored as a loose file can become separated from the image or tampered with. To increase trust, publish the SBOM as an attestation bound to the image digest and sign the attestation.

An attestation should let consumers verify:

- Subject digest: which artifact is described.
- Predicate type: which SBOM standard the attestation payload uses.
- Generator/tool identity.
- Creation timestamp and build context.
- Signature and issuer/workload identity.
- Links to source revision and provenance if present.

With the Sigstore/cosign ecosystem, organizations can sign artifacts or publish attestations per policy. Exact syntax and predicate types depend on tools, versions, and standards supported by downstream consumers. Critically, verifiers must check the subject digest and authorized issuer identity.

Do not treat a valid signature as proof that the SBOM is 100% accurate. A signature proves attestation data has not changed since signing and came from a verified signer; inventory quality still relies on the SBOM generation process.

## 12. Reading and Using SBOMs in Vulnerability Investigations

When a new CVE is disclosed, tracing can start from the affected package:

1. Determine exact package name, ecosystem, version, and advisory.
2. Identify the matching PURL/CPE or package identifier.
3. Query SBOMs in the artifact repository.
4. Identify image digests and platforms containing the component.
5. Query deployment inventories to find which hosts/clusters run those digests.
6. Cross-check versions against vendor advisories and VEX.
7. Decide whether to rebuild, upgrade, mitigate, or grant a time-bound risk exception.
8. Verify the new digest is deployed and old digests are replaced.

Logical query example:

~~~sql
SELECT image_digest, repository, platform, environment
FROM deployed_images
JOIN sbom_components USING (image_digest)
WHERE purl = 'pkg:deb/debian/openssl@3.0.14-1~deb12u1';
~~~

This is illustrative SQL for an organization-built inventory store. Actual schemas differ; maintain mappings from digests to components and deployments.

An SBOM alone does not tell you where an image is running. Combine it with inventories from registries, orchestrators, deployment controllers, or asset management systems.

## 13. SBOMs and Vulnerability Scanning Are Related Yet Distinct

An SBOM is an inventory. Vulnerability scanners match components/versions against advisories and vulnerability databases to uncover potential exposure.

| Activity | Inputs | Outputs |
|---|---|---|
| SBOM generation | Image/source/filesystem | Component list and relationships |
| Vulnerability scan | SBOM or image + vulnerability database | Potentially affected findings |
| VEX assessment | Findings, configurations, product state | Conclusions: affected/not affected/fixed/under investigation |
| Policy evaluation | Findings, severity, exploitability, exceptions | Pass/fail gates or remediation requirements |
| Deployment inventory | Image digests and runtime/orchestrator data | Where artifacts are actively running |

A component having a CVE does not mean the application can definitely be exploited. The package may never be invoked, the feature may be disabled, the distro may have backported a patch, or conditions may not apply. Conversely, scanners can miss binaries lacking package metadata.

Check vendor advisories, actual versions, component usage, exploitability, and VEX before making decisions.

## 14. VEX Adds Context to SBOMs

Vulnerability Exploitability eXchange (VEX) communicates a product's impact status regarding a specific vulnerability. VEX explains why a detected CVE does not affect an artifact under evaluated conditions.

Common VEX statuses include:

- **affected:** the product is affected.
- **not_affected:** the product is not affected for the stated reason.
- **fixed:** a fix is present in the identified version or artifact.
- **under_investigation:** insufficient data to conclude yet.

A VEX statement must tie cleanly to a product/component and vulnerability, carrying a justification, evidence source, and timestamp. Never use `not_affected` merely to tidy up dashboards; technical justification and an approving owner are mandatory.

SBOMs answer "which components exist?"; VEX adds "is this component/product affected by this vulnerability within the evaluated scope?". Both must be versioned and linked to the exact digest.

## 15. License Compliance and Distribution Rights

SBOMs also support license reviews. Components can carry declared licenses, license expressions, or unknown license info. Organizations must evaluate distribution obligations, notices, source offers, or compatibility terms under their legal policies.

Never infer licenses purely from package names. Watch for:

- Multiple licenses applying to one component.
- Source licenses differing from distributed binary licenses.
- Vendored files carrying separate licenses.
- Transitive dependencies imposing obligations distinct from direct dependencies.
- Missing metadata or incomplete license expressions.

SBOMs surface components needing review; legal conclusions require compliance workflows and qualified specialists.

## 16. Evaluating SBOM Completeness and Limitations

No scanner detects 100% of components across all image types. Evaluate SBOMs within their stated scope and generation method.

### What Can Be Missed

- Statically compiled binaries lacking recognizable metadata.
- Manually copied libraries absent from package databases.
- Dependencies downloaded at runtime after container startup.
- Plugins or modules installed by users into volumes.
- Package manager databases deleted during image minimization.
- Renamed components or vendored source code.
- Files produced by build scripts unrecognized by scanners.
- Components living in init containers, sidecars, or auxiliary images.

### What Can Be Misidentified

- Distro packages with versions differing from upstream.
- Leftover metadata files after a package is replaced.
- Components detected on disk that the application never uses.
- Overly broad or inaccurate CPE mappings.
- Dependency trees inferred from lockfiles that do not reflect the final binary.
- Libraries copied multiple times or existing in multiple versions on the filesystem.

### Ways to Improve Reliability

1. Scan final images by digest.
2. Use scanners tailored to your package ecosystems.
3. Combine package databases, manifests/lockfiles, and file/binary analysis.
4. Generate separate SBOMs per platform.
5. Record tool/version, timestamp, and scan scope.
6. Compare against build pipeline or source SBOMs.
7. Investigate unidentified components.
8. Periodically audit coverage against sample images.
9. Document exceptions and limits in metadata or accompanying docs.
10. Regenerate SBOMs whenever artifacts change; never reuse an old digest's SBOM.

A "complete" SBOM is always understood within its declared scope and method. A report listing zero components does not mean an image contains no software.

## 17. Managing SBOMs Across the Image Lifecycle

SBOMs should live alongside release records rather than being generated once and forgotten.

| Stage | Activity |
|---|---|
| Build | Generate SBOM from final image and record source/build metadata |
| Verify | Check format, digest, platform, and completeness |
| Scan | Evaluate against vulnerability and license policies |
| Sign/attest | Bind SBOM to subject digest and verify signer |
| Publish | Store SBOM/attestation in registry or artifact store |
| Deploy | Deploy approved digest and update deployment inventory |
| Monitor | Track new CVEs and query digests containing affected components |
| Rebuild | Produce new image, new SBOM, and review diff |
| Retire | Mark old image inactive, retain artifacts per retention policy |

If an image is rebuilt from the same source revision after base images or package repositories changed, both digest and SBOM may differ. Each new artifact requires its own SBOM.

## 18. Comparing SBOMs Between Two Image Versions

Diffing SBOMs highlights added, removed, or upgraded packages. Use diffing tools or normalize components by PURL/version.

An illustrative diff table:

| Component | Old Image | New Image | Change |
|---|---|---|---|
| `openssl` | `3.0.13` | `3.0.14` | Upgraded |
| `libcurl` | `8.5.0` | `8.6.0` | Upgraded |
| `zlib` | `1.2.13` | `1.2.13` | Unchanged |
| `package-debug` | `1.0` | — | Removed |
| `ca-certificates` | — | `2024.x` | Added |

This table is illustrative. Normalize package identities, distro releases, and PURLs before concluding two components are the same package. Never compare raw name or version strings alone.

When reviewing diffs:

- Determine which packages are newly added and why.
- Verify versions conform to allowed policies.
- Check licenses of new components.
- Verify removed packages did not strip a runtime dependency.
- Confirm the new image digest matches the new SBOM.
- Store review outcomes in the release record.

## 19. Centralized SBOM Storage and Querying

At multi-service scale, keeping scattered SBOMs on developer laptops makes querying difficult. Maintain a centralized inventory store with clear lookup keys.

Useful fields:

| Group | Suggested Fields |
|---|---|
| Artifact | Repository, tag, manifest digest, index digest |
| Platform | OS, architecture, variant |
| Build | Source revision, builder, pipeline run, build timestamp |
| SBOM | Format, spec version, scanner/version, SBOM checksum |
| Component | PURL, CPE, name, version, supplier, license |
| Deployment | Cluster, namespace, workload, environment, deployed digest |
| Security | CVE/advisory, severity, VEX status, exception owner |
| Lifecycle | Created, scanned, deployed, retired timestamps |

When a new advisory drops, systems can query components and join with deployment inventories to locate targets needing action. Refresh deployment inventories frequently since registries hold stale or inactive images.

SBOMs can reveal internal package names, versions, product architecture, and dependencies. Protect SBOM stores under organizational data policies; restrict access and avoid exposing sensitive metadata unnecessarily.

## 20. Example Workflow: Tracing from CVE to Running Containers

Suppose an advisory announces a vulnerability in `lib-example` across a version range.

Workflow:

1. Obtain exact package identifiers, e.g., PURL and distro package name.
2. Query the SBOM repository for image digests containing the component.
3. Filter by affected versions and platforms.
4. Cross-check upstream/distro advisories and VEX.
5. Query deployment inventories for containers/pods running those digests.
6. Prioritize remediation by severity, exploitability, exposure, and business criticality.
7. Build a patched image or apply vendor-supported mitigations.
8. Generate a new SBOM, rescan, and re-sign/attest.
9. Deploy by the new digest.
10. Verify old deployments are gone and save remediation evidence.

~~~mermaid
flowchart TD
    A[Security advisory / CVE] --> B[Identify package: PURL, version, ecosystem]
    B --> C[Query SBOM inventory]
    C --> D[List of affected image digests]
    D --> E[Cross-check VEX and vendor advisories]
    E --> F[Query deployment inventory]
    F --> G[Prioritize remediation]
    G --> H[Rebuild patched image]
    H --> I[Generate SBOM and rescan]
    I --> J[Verify digest, signature, and deploy]
    J --> K[Confirm old images are replaced]
~~~

If a package is found in an image yet an advisory confirms the distro backported a fix, archive the evaluation rationale rather than silently ignoring the finding. If status remains unclear, keep `under_investigation` and continue verifying.

## 21. Pre-Release SBOM Review Checklist

| Item | Question to Confirm |
|---|---|
| Scope | Does the SBOM describe source, build, or final image? |
| Artifact identity | Is the exact manifest/index digest included? |
| Platform | Is there an SBOM for each platform of multi-arch images? |
| Format | Which SPDX or CycloneDX version is used? |
| Components | Are OS packages, language packages, and detected binaries included? |
| Identity | Are PURL, version, supplier, and hashes included where possible? |
| Relationships | Are dependency relationships or file/package links included? |
| Licenses | Are licenses detected and marked unknown when missing? |
| Tooling | Are scanner, version, and creation timestamp recorded? |
| Completeness | Are scanner limits and unidentified components noted? |
| Provenance | Are source revision, builder, and build record available for cross-checking? |
| Integrity | Does the SBOM have checksums/signatures/attestations bound to the exact digest? |
| Vulnerabilities | Have vulnerabilities been scanned and checked against advisories/VEX per policy? |
| Storage | Is the SBOM stored in an artifact repository/inventory? |
| Deployment | Do you know which environments currently run that digest? |
| Lifecycle | On image rebuilds, are old SBOMs archived and new SBOMs created? |

## Common Misconceptions

**"Having an SBOM means the image is safe."** An SBOM is an inventory, not a security certification. Images can still hold vulnerabilities, malware, misconfigurations, or undetected components.

**"The Dockerfile is enough to know what's inside an image."** Base images, transitive dependencies, OS packages, and binaries copied from build stages are not always fully visible in the Dockerfile.

**"The source project's SBOM is the final image's SBOM."** Source/build dependencies and packaged runtime components can differ. Scan the final image if your goal is inventorying the deployable artifact.

**"A tag name is enough to link an SBOM."** Tags can be updated. Bind accurately using digest and platform.

**"One SBOM covers every architecture."** Multi-arch images can differ in manifests and packages. Identify each platform separately.

**"A package missing from the SBOM means the image lacks it."** Scanners can miss static binaries, metadata-less packages, or runtime-loaded components.

**"A higher version number always means patched."** Distros backport patches and use version schemes distinct from upstream. Verify vendor advisories and release metadata.

**"A valid signature proves the SBOM is complete."** Signatures prove publisher identity and document integrity; completeness depends on generation method and scan scope.

**"SBOMs replace vulnerability scans and provenance."** SBOMs describe components; scanners assess flaws; provenance describes how artifacts were built. They complement each other.

## Conclusion

SBOMs establish a structured inventory showing which packages, libraries, binaries, and dependencies reside inside a container image. SPDX and CycloneDX offer standard interchange formats; PURLs, CPEs, versions, and hashes identify components; digests and platforms bind SBOMs to the exact distributed artifact.

For reliable traceability, generate SBOMs from final images, record scan scope and tools, produce per-platform SBOMs, bind to image digests, store alongside provenance/attestations, and ingest into a centralized inventory store. When CVEs or license reviews arise, trace from component to image digest and onto running deployments, cross-check advisories/VEX, and verify remediation. An SBOM is a core piece of release evidence; its value rests on accuracy, artifact binding, and continuous updates throughout the image lifecycle.
