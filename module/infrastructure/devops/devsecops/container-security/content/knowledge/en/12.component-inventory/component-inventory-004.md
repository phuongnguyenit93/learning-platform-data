# Generating SBOMs from Images During the Build Stage

## 1. Why Must an SBOM Accompany the Built Artifact?

A DevOps team builds an image for the payments service on Monday, scans it for vulnerabilities, and deploys to staging. On Wednesday, another pipeline rebuilds the image under the same tag; the base image and libraries update, yet the SBOM report remains Monday's output. By Friday, Kubernetes pulls the updated tag. The team holds a syntactically valid SBOM, yet **has no proof that the SBOM describes the exact bytes the workload is running**.

This is why you must **generate a Software Bill of Materials (SBOM) from the image directly inside the build chain**, bind the result to **the specific artifact's digest**, and retain evidence alongside the release. The objective goes beyond emitting a JSON file; it guarantees traceable linkage:

~~~text
Git commit + Dockerfile + base digest
    → controlled build configuration
    → actual image/index digest
    → SBOM generated for exact image/platform
    → quality and vulnerability checks
    → store/attest/promote by digest
    → Kubernetes runs the exact approved digest
~~~

Within the **Component Inventory** chapter of **DEVSECOPS_CONTAINER_SECURITY**, this lesson covers two approaches to pairing SBOMs with builds: **BuildKit/Buildx SBOM attestation during build** and **scanning the newly built image in the same pipeline** using tools such as Syft. The content connects minimal image design, base image governance, secrets, CVE scanning, registry trust, Pod/Kubernetes policy, runtime monitoring, and incident response.

> **Core Principle:** An SBOM must accurately answer *"which components reside in the artifact with digest D, for platform P, produced by pipeline B at time T?"* A source-code library list or a scan report against a mutable tag does not prove that on its own.

### Learning Outcomes

Upon completion, you can:

1. Explain SBOMs, components, dependency relationships, document metadata, and detection limits.
2. Distinguish **source SBOM**, **final image SBOM**, **builder/toolchain SBOM**, and SBOMs of deployed images.
3. Generate SBOMs directly in the build flow using Buildx/BuildKit or post-build image scanners.
4. Export SPDX JSON / CycloneDX JSON, preserve exact format versions, and validate outputs.
5. Bind SBOMs to OCI manifest/index digests, handle multi-platform builds, and avoid mistaking tags for artifacts.
6. Explain SBOM attestations, provenance, signatures, and registry access controls without conflating them.
7. Build CI/CD policies: build, generate SBOM, check completeness, scan CVEs, approve, and deploy by digest.
8. Practice safely on lab images without sensitive data, retain evidence, and draft runbooks for missing/invalid SBOMs.

## 2. What Is an SBOM, and What Is It Not?

A **Software Bill of Materials** is an inventory of software components and related relationships in a software product. For container images, SBOMs typically capture OS packages, language libraries, certain binaries, and metadata detected from the artifact.

Condensed mental model:

| Component | Source | Desired Information | Why Useful? |
|---|---|---|---|
| Base OS package | Alpine/Debian/Ubuntu/UBI/... | Name, version/revision, package type, distro release | Match distro security advisories |
| Runtime | Node/Python/Java/.NET/Go runtime... | Name, version, provenance | Identify end-of-life branches |
| Language dependency | npm/PyPI/Maven/NuGet... | Name/version/PURL, dependency relations | Identify vulnerable app libraries |
| Native/shared library | libc, OpenSSL, zlib... | Binary/package identity, version | Investigate CVE/ABI impact |
| Application artifact | Binary, JAR, wheel... | Identity/hash/version when detectable | Link build output to inventory |
| Relationships | "depends on", "contains", "describes" | References/IDs across components | Dependency-path analysis |

An SBOM is **not**:

- **A vulnerability scan:** an SBOM lists components; a separate step maps components against advisories/CVEs.
- **An image signature:** a package list does not authenticate the publisher or builder.
- **Proof that all files are safe:** malicious payloads, secrets, or backdoors can still reside inside the image.
- **An absolute completeness guarantee:** static binaries, vendored code, bundled/minified assets, native extensions, or custom-built packages may be under-detected.
- **A replacement for source provenance:** identical package versions can originate from different sources or build processes.

For container governance, an SBOM is **foundational evidence for assessment and traceability**, not a final verdict of safety.

## 3. At Least Four Inventory Types Surround a Container

### 3.1. Source SBOM

A source SBOM is generated from manifests/lockfiles/repositories such as `package-lock.json`, `poetry.lock`, `pom.xml`, or `go.mod`. It captures declared dependencies, including development/test components never installed in the final image.

Strength: can be generated very early in pull requests to enforce dependency policies.

Limitation: does not reliably describe **OS packages, binaries, base layers, and dependencies actually shipped inside the built image**.

### 3.2. Final Image SBOM

An SBOM from the **final OCI image** analyzes the build output directly during build or immediately post-build against the exact artifact. It reflects many OS and language packages present in the final image, depending on the scanner.

This is the focus of this lesson: **the SBOM accompanying the image through build/release, bound by digest**.

### 3.3. Builder/Toolchain SBOM

Multi-stage builds may include `builder` stages holding compilers, package managers, and tools omitted from the final image. The final image SBOM will not necessarily include them.

A builder/toolchain SBOM matters for:

- Vulnerabilities in CI/build dependencies.
- Auditing toolchains, compilers, and linkers.
- Investigating supply-chain compromises.
- Demonstrating reproducible/controlled build environments.

**Do not mix builder packages into the final runtime SBOM and report them as running in production**, yet do not overlook builder supply-chain risk either.

### 3.4. Runtime/Deployment Inventory

A Kubernetes Pod can run multiple containers (application, sidecar, init), each using a distinct image digest. An application image SBOM **does not represent the whole Pod**, mounted volumes, or host/kernel software.

Runtime inventory answers: *which digests are currently running in production?* Join those digests with stored SBOMs and deployment records.

### 3.5. Comparison Table

| Scope | Inputs | When Used? | Does Not Replace |
|---|---|---|---|
| Source SBOM | Code, manifests, lockfiles | PR/dependency review | Image OS package inventory |
| Builder/toolchain SBOM | Builder stage/image, build tools | CI security, reproducibility | Final runtime inventory |
| **Final image SBOM** | Output image matching digest/platform | Build/publish/CVE policy | Runtime Pod inventory |
| Runtime inventory | PodSpec, `imageID`, runtime metadata | Deployment audit and incidents | Generating a new SBOM from source |

## 4. Why Generate SBOMs "During the Build Stage"?

### 4.1. Timing and Target Skew

A tag like `example/app:stable` can be updated to point to a new digest. If a pipeline executes:

~~~text
09:00  Build artifact A, push tag stable
09:05  Scan registry tag stable → SBOM A
10:00  Another pipeline pushes artifact B to the same tag
10:05  Deploy tag stable → B
~~~

then SBOM A does not describe B. Both scanner and deployment may succeed, yet **the evidence binding is broken**.

Therefore, avoid relying on mutable tags after building. Prefer:

1. Capture the **output digest** returned by the builder/registry.
2. Generate or verify the SBOM pointing to that **exact digest**.
3. Store evidence and gate results alongside digest/commit/CI run.
4. Promote/deploy that **exact digest**, without silently rebuilding after approval.

### 4.2. Two Valid Implementation Models

~~~mermaid
flowchart TB
  S["Git commit + verified Dockerfile/base"] --> B["Build"]
  B --> X{"How to generate SBOM?"}
  X -->|"BuildKit attestation"| BA["Generate SBOM during build"]
  X -->|"Scan newly built image"| SC["Take output image/digest → scanner"]
  BA --> E["SBOM evidence bound to artifact"]
  SC --> E
  E --> Q["Validate + CVE policy + provenance"]
  Q --> P["Sign/promote exact image digest"]
  P --> K["Kubernetes runs approved digest"]
~~~

**Model A — build-time attestation:** the builder generates an SBOM attestation while building the image. Export via an output mode supporting attestations and verify the attestation is actually published/stored.

**Model B — scan image in the same job:** the builder creates the image, and the job scans **that exact output image** before promotion/further pushing or immediately after pushing by digest. Pin the object reference and store the SBOM under the same digest, avoiding scanning a mutable tag.

Both models are compatible. An organization can use BuildKit SBOM attestations for builder-generated inventory and run an independent scanner to verify coverage and vulnerabilities.

### 4.3. "Same Stage" Does Not Mean One Single Command

For CD pipelines, the core requirement is **consistency between artifact and evidence**, not running everything inside a single OS process:

- SBOM generation must belong to the **same release transaction** as the build.
- Inputs must be deterministic (commit, base digest, non-sensitive build args, target platform).
- Output digests must be immutable and free of tag races.
- Results must be ready before policy gates/promotion.
- If the build or SBOM step fails, never release the artifact as "verified".

## 5. OCI Structure and Exact Image Identification

### 5.1. Manifest, Config, Layers, and Index

An OCI image has a manifest pointing to an image configuration and filesystem layers. A multi-architecture image typically uses an **image index** pointing to multiple platform manifests:

~~~mermaid
flowchart LR
  R["registry.example/app:v1"] --> I["Image index digest I"]
  I --> A["linux/amd64 manifest digest A"]
  I --> B["linux/arm64 manifest digest B"]
  A --> AL["amd64 layers/packages"]
  B --> BL["arm64 layers/packages"]
  AL --> SA["SBOM A"]
  BL --> SB["SBOM B"]
  I -.-> E["Release evidence/index reference"]
~~~

**Never assume** an SBOM for `linux/amd64` fully describes `linux/arm64`. Packages/binaries can differ due to libc, architecture, compiler flags, or base image resolution.

### 5.2. Commonly Confused Digest Types

| Value | Description | When Reconciling SBOMs |
|---|---|---|
| Registry tag | Mutable reference name | Never use as unique primary key |
| OCI index digest | Hash of multi-platform index | Use as release identifier for multi-platform releases |
| Platform manifest digest | Hash of a single-platform manifest | Bind to the per-platform SBOM |
| Image config digest / Docker image ID | Hash of the config object | May differ from repo digest and manifest digest |
| Layer blob digest | Hash of distributed layer blob bytes | Useful for layer analysis, not the whole image |
| `rootfs.diff_ids` | Hash of uncompressed filesystem diffs | Does not match compressed layer blob digest by default |

An SBOM should carry clear metadata: **original reference, digest type, platform, timestamp, generator/version, build identity, source commit**, and relation to the image index if applicable.

### 5.3. Digests Do Not Authenticate the Publisher

Digests verify we are referencing identical bytes. They do not prove:

- Upstream sources were uncompromised.
- The build pipeline is trustworthy.
- The SBOM covers every component.
- The image lacks CVEs or secrets.

Combine signatures/provenance verified against an identity policy with separate SBOM validation.

## 6. Using Docker Buildx/BuildKit for Build-Time SBOM Attestations

### 6.1. Concept and Prerequisites

Docker Buildx/BuildKit can generate an **SBOM attestation** alongside an image build. When enabled, the builder/generator inspects components within its supported scope and attaches metadata to the output artifact.

Prerequisites to verify:

- Docker/Buildx/BuildKit versions support SBOM generation flags.
- The builder is configured for an output type capable of storing attestations.
- The target registry supports the OCI objects/attestations emitted by the builder.
- The CI identity holds push permissions for the target repository.
- Data is actually persisted/retrievable post-build, not merely logged as "requested".

### 6.2. Basic Build-Time SBOM Command

~~~bash
# TEMPLATE — DO NOT run verbatim without an approved registry, image policy, and permissions.
# Replace IMAGE_REF with an organization-owned repository authorized for pushing.
docker buildx build \
  --platform linux/amd64 \
  --sbom=true \
  --provenance=true \
  --tag IMAGE_REF \
  --push \
  .
~~~

`--sbom=true` requests SBOM attestation generation per builder capability; `--provenance=true` requests provenance attestation; `--push` pushes artifacts to the registry. **SBOM and provenance are two distinct types of evidence.**

Other versions/configs may express this via `--attest type=sbom` or equivalent options. Do not rely on this syntax if runners use outdated builders; read version-specific help/docs in the CI environment.

### 6.3. Why Is `--load` Not the Same as `--push`?

Running a command such as:

~~~bash
docker buildx build --sbom=true --load -t local/demo:dev .
~~~

builds the image into the local image store, yet **does not guarantee the SBOM attestation is preserved or exposed** in current local image store/output types. Drivers and image store versions vary in attestation support.

**Never conclude an attestation exists solely because the build exited 0.** Fetch the evidence back from the chosen output target and verify:

1. Does an actual OCI artifact/attestation exist?
2. Which digest is the attestation's subject?
3. Does the payload include a sufficient package inventory and metadata?
4. Do verifiers have appropriate read permissions and policies?

For labs without a registry, you can **build locally → generate an SBOM file with Syft**. While not the Buildx push-attestation model, it still tests binding SBOMs to build outputs.

### 6.4. Attestation Publishing Formats Can Vary

BuildKit/registry systems may represent attestations using OCI indexes/manifests or version-dependent storage/referrers mechanisms. Never hardcode that an attestation always uses a specific tag or appears automatically in every registry's UI artifact list.

Verify **the relationship between the attestation and the subject image digest**, integrity, publisher/builder identity per trust policy, and retrievability from the registry.

### 6.5. One Flag Does Not Guarantee Full Package Detection

SBOM quality depends on scanner/generator, filesystem/build-stage access, package ecosystems, scan scope, and platform. If an image contains a static binary without a package database, output may show very few packages even if the binary embeds many vendored libraries.

Buildx `--sbom=true` is an **evidence-generation step**, not a "100% complete" guarantee.

## 7. Generating SBOMs from the Newly Built Image Using Syft

### 7.1. Why Use This Model?

Not every pipeline has a registry or complete BuildKit attestation output support. An alternative is:

1. Build the image locally within the same job.
2. Point the SBOM scanner at **that exact local image artifact**, without re-resolving tags externally.
3. Export SPDX JSON or CycloneDX JSON.
4. Record the image ID/digest and metadata linking the SBOM to the output.
5. After pushing, verify the registry digest and update evidence/attestations for **that exact artifact**, or re-scan by registry digest for extra assurance.

Syft is one example SBOM tool; substitute any organization-approved tool supporting equivalent image formats/sources.

### 7.2. Example Commands

~~~bash
# Run only in lab/CI with Docker and Syft installed from trusted sources.
docker build --pull \
  --tag local/sbom-training:lab \
  .

# Read local image from Docker daemon/image store per Syft version capabilities:
syft docker:local/sbom-training:lab \
  --output spdx-json=sbom.spdx.json

# CycloneDX JSON can also be generated from the same artifact:
syft docker:local/sbom-training:lab \
  --output cyclonedx-json=sbom.cdx.json
~~~

Both formats differ in fields and representations; exporting both **does not guarantee identical contents and dependency relations**. Pin generator versions and verify key schemas/fields.

**Note:** `docker:...` source syntax, `-o/--output`, and image store access depend on Syft version. If the environment lacks a Docker daemon, pick a source such as a local OCI archive or registry digest matching installed tool docs; never guess flags.

### 7.3. Scanning via Registry After Push: Always Use Digest

In an authorized publish workflow:

~~~text
Build → push → capture digest D
     → scan registry/repo@D (never a mutable tag)
     → verify SBOM.subject == D
     → policy gate
     → deploy repo@D
~~~

Scanning via the registry can run in the **same pipeline post-push** if the registry supports a quarantine stage and deployment gates block unapproved images. Generating the SBOM pre-push is not mandatory at all costs; what matters is that artifacts are never promoted/deployed before controls complete.

### 7.4. Key Differences from BuildKit SBOM

| Criterion | BuildKit/Buildx SBOM Attestation | Post-Build Same-Job Scanner |
|---|---|---|
| Timing | Integrated during build | Immediately post-build, pre-promotion |
| Input | Image/build state per builder and generator | Built local image/archive/registry image |
| Result | Attestation attached to output via build mechanism | SPDX/CycloneDX file or pipeline-attached artifact |
| Storage | Requires output/registry attestation support | Pipeline stores/attaches/attests and versions evidence |
| Digest binding assurance | Verify actual subject | Ensure scanner reads exact output digest |
| Risks | Attestation dropped by output mode; incomplete scan coverage | Tag race, scanning stale local cache, unbound evidence |

## 8. Recommended Hybrid Pipeline Model

A secure pipeline can use BuildKit to emit an SBOM attestation and an independent tool to **verify the artifact** and surface significant inventory discrepancies.

~~~mermaid
flowchart TD
  C["Reviewed commit + Dockerfile"] --> V["Verify base digest, .dockerignore, secret policy"]
  V --> B["Buildx creates image + SBOM/provenance"]
  B --> D["Capture output digest"]
  D --> F["Verify attestation subject and schema"]
  D --> S["Independent scanner on output digest"]
  F --> Q{"SBOM/scan/policy pass?"}
  S --> Q
  Q -->|"No"| X["Quarantine + issue"]
  Q -->|"Yes"| P["Sign/promote by digest"]
  P --> K["Deploy staging → production"]
  K --> R["Reconcile runtime imageID to digest"]
~~~

**Do not expect two generators to match byte-for-byte.** They may use different rules and data sources. Analyze discrepancies: missed packages, dependency scope, platform, distro metadata, bundled code, or format differences.

### 8.1. Pipelines Must Avoid Uncontrolled Double Builds

A subtle bug:

~~~text
Job A: docker build -t app:ci .  → SBOM of image A
Job B: docker build -t app:ci .  → push image B
~~~

Two builds can diverge due to upstream tags, package repositories, timestamps, or toolchains. Unless proven reproducible and byte-identical, **SBOM A does not describe B**.

Prefer **one build output**, passing that exact output through every gate.

### 8.2. Rebuilding After Failure

If the pipeline rebuilds after a failed scan, the digest changes, so the **SBOM must be regenerated and re-verified**. Never copy an old SBOM to a new digest simply because the source commit matches.

## 9. SPDX and CycloneDX: Choosing Formats Intentionally

### 9.1. Two Common Ecosystems

- **SPDX**: a standard describing package info, documentation, licenses, and relationships, widely used for compliance and supply-chain metadata.
- **CycloneDX**: an SBOM model with components, dependencies, and security/supply-chain metadata depending on version/features.

Both support multiple versions and serializations. Examples in this module use **SPDX JSON** and **CycloneDX JSON** for machine readability.

### 9.2. Fields Required by Organizational Policy

| Need | Data to Verify |
|---|---|
| SBOM identity | Document ID/serial number, format, schema version |
| Generator | Tool name/version, creation timestamp |
| Subject | Image repository + **verified digest**, platform |
| Component identity | Name, version/release, package type, PURL or appropriate identifier |
| Package origin | OS distro/repository or package ecosystem when detected |
| Dependencies | Relationships matching schema and scanner scope |
| Integrity | Hashes/checksums where available, artifact binding |
| Related provenance | Commit, builder identity, attestation reference |
| Limitations | Unidentified components, warnings, scan scope |

Not every field appears identically across SBOM formats or scanners. Policy owners must define **mandatory fields** and verify them with proper parsers rather than text-grepping JSON.

### 9.3. Conceptual JSON Example

The example below illustrates inventory concepts and is **not valid SPDX/CycloneDX input for tools**:

~~~json
{
  "imageSubject": {
    "reference": "registry.example.org/team/app",
    "digest": "sha256:<VERIFIED_DIGEST>",
    "platform": "linux/amd64"
  },
  "generator": {
    "name": "approved-sbom-tool",
    "version": "<TOOL_VERSION>"
  },
  "components": [
    {"name": "example-os-package", "version": "1.2.3-r0"},
    {"name": "example-language-library", "version": "4.5.6"}
  ]
}
~~~

For real artifacts, emit spec-compliant tool output and validate against schema; never hand-craft JSON like this and call it a standard SBOM.

### 9.4. Package URL (PURL) Helps but Is Not Always Enough

PURL identifies packages via type/namespace/name/version/qualifiers. However:

- Some binaries lack a clear PURL.
- Distro package revisions differ from upstream versions.
- Applications may bundle libraries without package manager metadata.
- Two packages built from the same source with different flags/patches can have different security properties.

Retain **detection source**, package metadata, and distro/vendor advisories; never assume a PURL implies full scanner recognition.

## 10. SBOM Completeness: Verify Coverage, Not Just File Presence

### 10.1. Common Blind Spots

| Scenario | Why Scanners May Miss Items | Action |
|---|---|---|
| `scratch` image with static Go binary | No OS package DB; dependencies linked into binary | Use source SBOM, Go module info/binary analyzer, and reconcile artifact |
| Java fat JAR | Multiple dependencies nested inside archive | Enable/configure archive catalogers; inspect nested JARs |
| Bundled/minified Node JS | Source packages merged/metadata stripped | Combine lockfile SBOM and artifact analysis |
| Custom-wheel Python app | Missing package metadata or vendored code | Check installed `dist-info` and source inventory |
| C/C++ native binary | No simple dependency manifest | Use binary/linker analysis and build provenance |
| Distroless/minimal image | Fewer tools and different metadata/package DB | Use scanners supporting that distro/runtime family |
| Alpine musl vs. Debian glibc | Different package namespaces and advisories | Use exact distro identifiers/fixed releases |
| Multi-platform index | Only default platform scanned | Scan every published platform |
| Builder stage | Excluded from final image | Maintain separate builder inventory |
| Vendored source | Lives in binary/repo without package entry | Review build inputs and upstream origin |

### 10.2. Detection Count Does Not Guarantee "100%"

If an image SBOM reports 12 packages while a source SBOM reports 120 dependencies, the difference may stem from scope or packaging (dev dependencies absent at runtime; scanner missing bundled code). Never add the two lists together and claim 132 packages exist in the final image.

Analyze:

1. Which **subject and point in time** do the two SBOMs describe?
2. Are there build/test-only packages?
3. Does the tool understand the present archives/binaries?
4. Are there duplicate package IDs or differing transitive relationships?
5. Were there warnings, scan failures, or skipped directories?

### 10.3. Quality Also Depends on Input Data

If an image contains unmanaged packages, an SBOM may still report filenames without version, origin, or hash. Reports must declare **confidence/coverage gaps**; never "make up" a version to pass policy.

## 11. Integrating CVE Scanning into the SBOM Pipeline

### 11.1. Proper Relationship

~~~text
Image digest D
    ↓
SBOM(D)
    ↓ match against
Vulnerability intelligence / distro advisories
    ↓
Triaged findings with owner and deadline
    ↓
Policy gate → release decision
~~~

SBOMs describe components; CVE scanners ingest inventories and match vulnerability data. Because intelligence evolves, **stored SBOMs can be re-evaluated** when new CVEs appear without immediately rebuilding images. However, when patching produces a new image digest, the SBOM must also be regenerated/re-verified.

### 11.2. Do Not Rely Only on Severity

Suppose a scanner flags a package as High:

- Is the package actually in the final runtime image?
- Is it an OS package with a distro-backported fix despite an older upstream version?
- Is the package used by the app or reachable?
- Is there a known exploited vulnerability and public exposure?
- Is a vendor patch and updated base image available?
- Are compensating controls available if patching is delayed?

Triage must join **package ID/version/distro**, exact advisories, and runtime exposure. Never downgrade risk claiming "no public exploit" without evidence.

### 11.3. VEX Supplements Rather Than Replaces SBOMs

VEX (Vulnerability Exploitability eXchange) communicates a vulnerability's impact/exploitability status for a product in an appropriate format/producer model. When relying on VEX to mark a finding `not_affected`, verify:

- Who issued the assertion and are they trusted?
- Which **digest/version** does the assertion cover?
- Are technical rationale and evidence supplied?
- When image/digest/configuration changes, must the assertion be re-evaluated?

Never use VEX as a tool to "bulk-hide CVEs" without owners, expiry, or review.

## 12. Storing, Signing, and Verifying SBOMs: Three Distinct Operations

### 12.1. Storing the SBOM File

A pipeline can store `sbom.spdx.json` in an internal artifact store alongside metadata:

~~~text
SBOM artifact:
  format: SPDX JSON
  generator: tool name + version
  created: timestamp
  source commit: commit SHA
  build ID: CI run ID
  target: linux/amd64
  subject image: repo@sha256:...
  hash of SBOM file: sha256:...
  storage location: permission-controlled artifact store
~~~

A separately stored file **has no inherent cryptographic link** to the image. Bindings must be recorded and checked, or wrapped in an attestation with a verified subject digest.

### 12.2. Attaching SBOMs as Attestations

An SBOM attestation lets verifiers confirm **a subject (image digest)** is described by a statement carrying the inventory, where attestation/registry mechanisms support it. Verify:

- Subject digest matches the exact image/index/platform.
- Predicate or payload matches the declared SBOM type.
- Builder/publisher or signer identity matches the trust root.
- Attestation was not altered after verification.
- Scope and expiration/revocation policies are appropriate.

**Existence of an attestation does not mean it has been verified.**

### 12.3. Provenance Differs from SBOM

| Evidence | Primary Question |
|---|---|
| **SBOM** | Which software components make up the artifact? |
| **Provenance** | Which source, builder, inputs, and pipeline built the artifact? |
| **Signature/verification** | Which identity signed the artifact/evidence, and is it trusted by policy? |
| **Vulnerability result** | What findings apply to the SBOM/image components at evaluation time? |
| **Deployment inventory** | Which digest is each workload actually running? |

These artifacts complement one another. A signed SBOM can still miss packages, and an image from a trusted builder can still contain a vulnerable dependency.

### 12.4. Do Not Assume All Registries Support Attestations Identically

Compatibility varies across Buildx outputs, OCI image stores, registries, and verifiers. When implementing, run an end-to-end verification test:

~~~text
Build/push → readback image digest
           → readback SBOM attestation
           → verify subject + signer/builder policy
           → parse SBOM
           → verify selected packages
           → gate deployment
~~~

If the attestation cannot be read back, the pipeline must report **evidence missing**, never passing solely because `--sbom=true` was passed.

## 13. Protecting Sensitive Information in SBOMs

SBOMs do not inherently contain secrets, yet they can disclose:

- Internal app names, private packages, versions, and dependency structures.
- Private package index/repository URLs, workspace paths, or hostnames if captured by generators.
- Build tool versions and organizational tech stacks.
- Outdated or vulnerable components.

Therefore:

1. Classify SBOMs by product and content sensitivity.
2. Publish externally only what policy permits; full SBOMs may require internal artifact storage.
3. Scan SBOM and provenance outputs for secrets before public release.
4. Keep CI tokens, environment dumps, and credentialed private URLs out of metadata.
5. Enforce read/write permissions, retention, and auditing on SBOM artifacts as supply-chain evidence.
6. Beware "prettifying" internal SBOMs by deleting sensitive packages—that breaks risk management; if a redacted public version is required, **preserve the full internal copy and document redaction scope**.

SBOMs must aid defense without becoming a new secret-leakage channel.

## 14. Lab A — Build a Mock Image and Generate an SBOM in the Same Pipeline

### 14.1. Objective and Safety

This lab validates **build once → scan that exact output → save evidence**. Use only mock images/training markers without credentials or production data; never push to public registries.

Prerequisites:

- Docker Engine/Buildx and Syft installed from organization-approved sources.
- Permission to use Docker in the lab environment; do not escalate to rootful daemon/`sudo` without authorization.
- Network permission to pull demo image `alpine:3.20`; production must pin approved base digests instead of illustrative tags.
- A Bash-compatible shell and an isolated temporary directory.

If Docker/Syft are unavailable, perform static analysis and simulate outputs; **never pretend commands were executed**.

### 14.2. Create a Small Build Context

~~~bash
SBOM_LAB="$(mktemp -d)"
chmod 700 "$SBOM_LAB"

cat > "$SBOM_LAB/Dockerfile" <<'DOCKERFILE'
FROM alpine:3.20
WORKDIR /app
RUN printf 'SBOM_LAB_ONLY\n' > /app/marker.txt
USER 10001:10001
CMD ["sh", "-c", "cat /app/marker.txt"]
DOCKERFILE

cat > "$SBOM_LAB/.dockerignore" <<'IGNORE'
.git
*.pem
*.key
.env
**/.env
**/.env.*
sbom*.json
IGNORE
~~~

The Dockerfile writes only a marker file and sends no source/secrets. `alpine:3.20` is **illustrative** and does not assert ongoing support at all future times. Real pipelines must pin base digests and track distro lifecycles.

### 14.3. Build Exactly One Image

~~~bash
docker build --pull --progress=plain \
  --tag local/sbom-lab-004:dev \
  "$SBOM_LAB"

# Verify local output; .Id is usually the image config ID,
# NOT to be assumed equal to a registry manifest digest.
docker image inspect local/sbom-lab-004:dev \
  --format 'Image ID={{.Id}}'
~~~

Record build timestamp, Docker version, mock Git commit (if any), Dockerfile, and image ID. Never log credentials.

### 14.4. Generate SPDX JSON Directly from the Built Image

~~~bash
syft docker:local/sbom-lab-004:dev \
  --output "spdx-json=$SBOM_LAB/sbom.spdx.json"
~~~

In this workflow, Syft reads **the local image just built by the preceding command**, rather than pulling a potentially mutable tag from a registry. If source or output syntax differs in your installed Syft version, check version-specific help/docs; never treat command success on another machine as proof the lab passed.

### 14.5. Inspect Content, Not Just File Existence

~~~bash
# Basic structure check with jq if installed.
jq -e '.spdxVersion and .creationInfo and (.packages | type == "array")' \
  "$SBOM_LAB/sbom.spdx.json"

# View package names only; avoid dumping full metadata in environments with real data.
jq -r '.packages[]? | [.name, .versionInfo] | @tsv' \
  "$SBOM_LAB/sbom.spdx.json" | head -n 25

sha256sum "$SBOM_LAB/sbom.spdx.json"
~~~

This is only a **basic field presence check**, not a full validator for every SPDX version. A proper report requires an organization-approved parser/schema validator, checking identifiers/relationships and subject binding.

### 14.6. Export CycloneDX for Comparison

~~~bash
syft docker:local/sbom-lab-004:dev \
  --output "cyclonedx-json=$SBOM_LAB/sbom.cdx.json"

jq -e '.bomFormat == "CycloneDX" and (.components | type == "array")' \
  "$SBOM_LAB/sbom.cdx.json"

jq -r '.components[]? | [.name, .version] | @tsv' \
  "$SBOM_LAB/sbom.cdx.json" | head -n 25
~~~

The two formats may differ in element counts due to model and cataloger differences. Learners must distinguish **format/model** differences from **image source** differences.

### 14.7. Result Record

| Field | Recorded Value |
|---|---|
| Docker/BuildKit version | Value from lab environment |
| Syft version | Value from tool |
| Image reference | `local/sbom-lab-004:dev` |
| Local image ID | Result of `docker inspect` |
| Registry manifest digest | **N/A** since lab did not push |
| SBOM formats | SPDX JSON and CycloneDX JSON |
| Package counts | Actual counts per format |
| SBOM file hashes | Actual SHA-256 values |
| Verification result | PASS/FAIL and rationale |

**Never enter a fake digest into the registry manifest digest field.** A local lab does not establish the post-push index/manifest digest.

### 14.8. Controlled Lab Cleanup

~~~bash
docker image rm local/sbom-lab-004:dev

printf 'SBOM_LAB=%s\n' "$SBOM_LAB"
ls -la "$SBOM_LAB"
# Only after verifying this is the dedicated temp directory containing no other data:
rm -f -- "$SBOM_LAB/Dockerfile" "$SBOM_LAB/.dockerignore"
rm -f -- "$SBOM_LAB/sbom.spdx.json" "$SBOM_LAB/sbom.cdx.json"
rmdir -- "$SBOM_LAB"
~~~

Never run `docker image prune -a`, `docker system prune`, or delete directories from unchecked variables. Cleanup deletes only the lab image/tag and mock files created here. Other caches have independent lifecycles and should not be wiped system-wide.

## 15. Lab B — Generating SBOM Attestations with Buildx When a Lab Registry Is Available

### 15.1. Objective

Unlike Lab A which saves local SBOM files, Lab B observes the builder **publishing evidence alongside the image**. This lab is **optional**: run only if authorized to push to a dedicated lab repository, the registry supports attestations, and cleanup procedures exist post-exercise.

Never push to Docker Hub/public registries or production repositories just to test flags.

### 15.2. Dockerfile and Build Command

Reuse the demo `alpine` Dockerfile from Lab A or create a dedicated temp directory with the same contents and no secrets.

~~~bash
# TEMPLATE ONLY; replace placeholders with approved values.
IMAGE_REF="registry.example.org/training/sbom-lab-004:trial"

docker buildx build \
  --platform linux/amd64 \
  --sbom=true \
  --provenance=true \
  --metadata-file "$SBOM_LAB/build-metadata.json" \
  --tag "$IMAGE_REF" \
  --push \
  "$SBOM_LAB"
~~~

`registry.example.org` and the example repository **are not live endpoints provided for pushing**. Do not run verbatim. `SBOM_LAB` must be an existing lab directory containing the Dockerfile. `build-metadata.json` stores build details only; protect read permissions if it contains internal URLs or metadata.

### 15.3. Extracting the Output Digest

In Buildx versions supporting `--metadata-file`, `containerimage.digest` typically holds the output digest:

~~~bash
jq -r '."containerimage.digest"' "$SBOM_LAB/build-metadata.json"
~~~

For multi-platform publishes, the digest may be an **image index**. Do not assume it is a child manifest digest; inspect and follow exact builder metadata. Record the result along with its digest type.

### 15.4. Reading Back the Artifact and Attestation

~~~bash
docker buildx imagetools inspect "$IMAGE_REF"
~~~

This command shows manifest/index/platform details per version capabilities. It **must not be treated as sufficient proof** that the SBOM attestation exists and is valid. Use attestation-retrieval tools/workflows supported by your builder, registry, and verifier, and verify:

1. Can the attestation be retrieved back from the registry?
2. Does the subject image digest match the object just built?
3. Does the payload/predicate hold SBOM contents in a policy-accepted format?
4. Are the generator, builder identity, and signature/provenance verified?
5. Does scan coverage match the exact platform?
6. If caches/mirrors are used, are you reading the right artifact?

Because attestation/referrer CLIs vary by version and registry, no single "universal" verifier command is prescribed; record the command **matching your approved lab toolchain**.

### 15.5. Failures Are Also Lessons

| Scenario | Conclusion |
|---|---|
| Build succeeds, no attestation found | Evidence requirement unmet; inspect output/store/registry |
| Attestation exists, but subject points to wrong digest | Block promotion; investigate tag race/CI mismatch |
| Payload has empty package list | Investigate scope/generator; never assume zero packages |
| Attestation fetched, but signer fails verification | Trust gate unmet; do not auto-accept |
| Registry lacks required artifact support | Use an artifact store with binding or upgrade infrastructure |

### 15.6. Cleanup Under Registry Governance

Deleting images/tags or attestations in a registry **can impact shared referenced objects** and depends on retention/GC policies. Follow only the registry owner's lab procedure; never bulk-delete digests. Never delete evidence required for auditing.

## 16. Lab C — Distinguishing Builder and Final Image SBOMs

### 16.1. Why Does This Lab Matter?

An application may be built by a compiler holding many packages, whereas the final image contains only the binary and runtime assets. Without separating them, security teams will:

- Misreport builder-only packages as running in production.
- Or conversely, inspect only the final image and miss build toolchain risks.

### 16.2. Multi-Stage Pattern

~~~dockerfile
FROM alpine:3.20 AS builder
WORKDIR /src
RUN mkdir -p /out \
 && printf 'BUILDER_ARTIFACT_ONLY\n' > /out/app.txt \
 && printf 'TEMP_BUILD_MARKER_ONLY\n' > /src/intermediate.txt

FROM alpine:3.20 AS runtime
WORKDIR /app
COPY --from=builder /out/app.txt /app/app.txt
USER 10001:10001
CMD ["sh", "-c", "cat /app/app.txt"]
~~~

Both stages share the same Alpine base to keep the lab simple; the difference here is **file output and stage scope**, not an artificial package-count change. Because standard SBOMs are primarily **component** inventories, a single marker file difference is not guaranteed to appear in the package list. That is the exact limitation to grasp: an SBOM is not a complete filesystem file inventory.

### 16.3. Build and Observe Both Targets

~~~bash
# Execute only in the lab directory containing the illustrative Dockerfile.
docker build --target builder \
  -t local/sbom-builder-004:lab .

docker build --target runtime \
  -t local/sbom-runtime-004:lab .

syft docker:local/sbom-builder-004:lab \
  --output spdx-json=builder-sbom.json

syft docker:local/sbom-runtime-004:lab \
  --output spdx-json=runtime-sbom.json
~~~

Comparison:

- `docker run`/inspection of runtime sees `/app/app.txt` copied over, without `/src/intermediate.txt` from the builder stage.
- Both SBOM package inventories **may look very similar**, since they share a base and the marker file is not a package; never fabricate an artificial difference.
- To illustrate package differences, the builder stage could install an approved dev package in the lab; that requires network access, repo updates, and extra variables, so keep it optional.

**Conclusion:** production needs separate policies for **final image SBOMs** and **builder/toolchain evidence**—never merge them, yet never ignore either.

### 16.4. BuildKit Stage SBOMs

Some Dockerfile/BuildKit frontends support options to scan additional build stages or build contexts per configuration. Features and syntax depend on version, so when inventorying builders in build-time attestations, consult docs for your frontend and verify which stages are actually scanned.

Never infer from `--sbom=true` alone that every intermediate stage, remote context, and package cache was covered.

## 17. Lab D — Reconciling SBOMs with Images Actually Running in Kubernetes

### 17.1. Objective

Verify **lineage from image artifact to workload** without creating new resources or reading secrets. Run only in read-authorized namespaces/clusters.

A Deployment might look like:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: example-api
  namespace: training
spec:
  replicas: 2
  selector:
    matchLabels:
      app: example-api
  template:
    metadata:
      labels:
        app: example-api
    spec:
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.org/team/app@sha256:REPLACE_WITH_REAL_DIGEST
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
~~~

This YAML is **illustrative**, omitting app-specific fields like ports, probes, and resources and containing a placeholder digest; do not apply directly. Key point: pin deployments to the digest that was built and has a verified SBOM.

### 17.2. Read-Only Inspection Commands

~~~bash
# Replace namespace/deployment/selector with authorized observable names.
kubectl -n training get deployment example-api -o yaml
kubectl -n training get pods -l app=example-api -o wide
kubectl -n training get pods -l app=example-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
~~~

Runtime-reported `imageID` may differ in format from the digest specified in PodSpec—for example, pointing to a manifest digest or carrying a runtime prefix. Normalize and compare **matching object types**. If Pods have init/sidecar containers, retrieve their metadata too; the sample command reads only `containerStatuses`.

### 17.3. Reconciliation Table

| Object | Attributes That Must Match |
|---|---|
| CI build record | Commit, build ID, output digest |
| SBOM/attestation | Subject digest, format, generator, platform |
| Registry artifact | Digest being tagged/promoted, manifest/index |
| Deployment PodSpec | Requested image reference/digest |
| Running Pod | Actual `imageID` per platform/runtime |
| Scanner findings | Scan target digest and intelligence timestamp |

If a replica still runs an old digest, the deployment is incomplete relative to inventory requirements. If `imageID` differs in digest type (index vs. child manifest), explain the difference rather than immediately calling it drift.

### 17.4. Why Is Runtime `securityContext` Still Required?

An SBOM helps spot weak or EOL software, yet does not stop a process from running as root, mounting the Docker socket, or holding `CAP_SYS_ADMIN`. Container security requires both **inventory** and **runtime hardening**.

## 18. Designing an Auditable CI/CD Gate for SBOMs

### 18.1. Overall Architecture

~~~mermaid
flowchart TD
  G["Reviewed Git commit"] --> P["Pin base digest + check Dockerfile/secrets"]
  P --> B["Build once + generate SBOM/provenance"]
  B --> D["Capture output digest"]
  D --> V1["Readback SBOM: schema + subject + coverage"]
  D --> V2["Scan vulnerabilities + policy"]
  V1 --> DEC{"Gates pass?"}
  V2 --> DEC
  DEC -->|"FAIL"| STOP["Do not promote, create issue"]
  DEC -->|"PASS"| SIGN["Verify/sign + promote digest"]
  SIGN --> ST["Staging + canary"]
  ST --> PROD["Production by digest"]
  PROD --> MON["Inventory/monitoring and CVE re-evaluation"]
~~~

CI pipelines must separate **SBOM generation commands** from **SBOM acceptance rules**. Having `sbom.json` is not enough. Gates must evaluate pass criteria against policy and preserve evidence.

### 18.2. Policy Pseudocode YAML

~~~yaml
# GOVERNANCE MODEL, not an applicable GitHub Actions/Kubernetes schema.
image_sbom_policy:
  inputs:
    require_approved_base_digest: true
    scan_dockerfile_and_context_for_secrets: true
    require_source_commit: true
  build:
    one_release_artifact: true
    record_builder_identity: true
    record_image_manifest_digest: true
    record_target_platforms: true
    require_sbom_generation: true
    require_provenance: true
  sbom:
    allowed_formats:
      - spdx-json
      - cyclonedx-json
    validate_schema: true
    validate_image_subject_digest: true
    validate_generator_identity_and_version: true
    scan_every_published_platform: true
    record_known_coverage_gaps: true
    fail_if_missing_or_unreadable: true
  security:
    vulnerability_gate: policy_driven
    check_secret_leakage: true
    verify_attestations: true
  release:
    deploy_same_approved_digest: true
    block_tag_only_drift: true
    retain_evidence_with_access_controls: true
    exception_requires_owner_and_expiry: true
~~~

Translate rules into enforceable mechanisms in your CI, registry, and admission controllers. Never assume a platform accepts the YAML above as a literal configuration.

### 18.3. Explicit Pass/Fail Criteria

| Gate | PASS When | FAIL When |
|---|---|---|
| Image identity | Output digest recorded, platform clear | Mutable tag only or missing digest |
| SBOM existence | Retrievable, readable document/attestation | Empty file, missing, or 404 |
| SBOM validity | Parser/schema and required fields pass | Invalid JSON, unsupported spec version |
| Subject binding | Points to exact built digest | Points to older image/other digest |
| Coverage | Evidence covers all platforms to publish | Only one platform scanned in multi-platform release |
| Generator trust | Tool/build identity approved | Unverified producer when required by policy |
| Vulnerability | No policy-blocking findings | Risk exceeds threshold or expired exception |
| Security data | No secrets/PII in SBOM logs/artifacts | Evidence leaks sensitive values |
| Promotion | Uses the same verified digest | Rebuild/tag race creates unverified bytes |

### 18.4. Separating Build, Promote, and Deploy

One way to structure stages:

~~~text
CI build job:
  build + capture digest + produce SBOM/provenance

CI verify job:
  parse SBOM + validate subject + CVE/secret policy

Release job:
  approve/sign/promote exactly verified digest

CD job:
  deploy digest + verify runtime imageIDs
~~~

Never let CD rebuild images at deployment time after CI approved a different digest. In air-gapped environments, verify mirrored/transferred artifacts preserve **identical contents and linked evidence**, even if registry references change.

## 19. Integrating SBOMs with Registries, Admission, and Kubernetes

### 19.1. Registries Distribute Both Artifacts and Evidence

A solid design typically includes:

- Versioned and policy-retained image digests/manifests/indexes.
- SBOM artifacts or attestations stored alongside with clear links to the subject.
- Verified provenance/signatures backed by a trusted authority.
- Audit logs for pull/push, approvals, and deletions.
- Quarantine namespaces for artifacts that have not yet passed gates.

**Never store SBOMs solely inside ephemeral runner workspaces**, because once the CI job is deleted, security teams cannot query that inventory for future CVEs.

### 19.2. Admission Policies Use SBOMs Directly or Indirectly

Depending on ecosystem, an admission controller can:

- Verify the image digest is on an approved list.
- Verify signatures/provenance.
- Confirm an SBOM attestation exists with the exact subject.
- Consult signed/stored vulnerability verdicts instead of live-scanning on every Pod admission.

Never assume Kubernetes checks SBOMs out of the box before scheduling Pods. Such mechanisms must be **explicitly configured** with trust policies, fail-open/fail-closed behavior, and HA design.

### 19.3. Workloads with Multiple Images

Suppose a Pod runs:

~~~text
initContainer: db-migrate@digest-A
container app: api@digest-B
container sidecar: proxy@digest-C
~~~

The Pod's inventory needs all three digests and **three corresponding SBOMs** (or documented coverage scope). Even if SBOM B passes policy, if A and C remain unchecked, the Pod lacks complete component inventory.

### 19.4. Connecting to Runtime CVE Monitoring

When a new CVE drops:

~~~text
CVE advisory
  → query SBOM store for component/package IDs
  → identify image digests containing affected packages
  → join with cluster/runtime inventory
  → prioritize running workloads, exposure, and actual privileges
  → rebuild/patch/rollout
  → store new SBOM under new digest
~~~

This is the major payoff of generating SBOMs **at build time and retaining them long-term**: future investigations do not depend on retrieving an overwritten tag.

## 20. Common Errors and Root-Cause Distinction

| Symptom | Possible Cause | Troubleshooting Direction |
|---|---|---|
| `--sbom=true` build passes, no attestation in registry | Output/store unsupported or metadata not pushed | Buildx version, builder driver, registry compatibility, readback |
| Tag's SBOM mismatches running image | Tag race; deployment resolved a different digest | CI output digest, Pod `imageID`, registry manifests |
| SBOM empty or very few packages | Scratch/distroless, unsupported cataloger, absent package DB | Scanner warnings, binary/source SBOM, package ecosystem |
| Image has Node deps, SBOM shows only OS | Scanner skipped `node_modules`/bundles; stripped image | Cataloger scope, lockfile/source vs. final image |
| CVE scanner flags old version already patched by distro | Distro package revision backport | Vendor security advisory, full package version |
| Builder package reported as running in production | Builder SBOM mixed into runtime inventory | Separate image stages and artifact subjects |
| Two SBOMs show different package counts | Different tools/models, platforms, or timestamps | Compare subjects, generator versions, scope warnings |
| Local scan SBOM differs from registry output | Rebuild/mutable tag or manifest conversion | Compare config/manifest/index digests and timestamps |
| Multi-platform build has only amd64 SBOM | Generator scanned default architecture only | Inspect index; scan each platform |
| Cannot read SBOM after push | Registry/referrer/attestation support and IAM | Readback test, registry/version, access rights |
| SBOM leaks private URLs | Metadata/generator output published too broadly | Review/redact output, permissions, secrets policy |
| Deployment blocked despite `sbom.json` existing | Missing binding/attestation or untrusted producer | Verify subject, signer/builder identity, schema |
| Old SBOM remains in registry after rebuild | Evidence lifecycle decoupled from artifact | Retention/subject links, archive policy |

### 20.1. Diagnostic Checklist

1. Lock the **digest/platform** under investigation.
2. Identify the SBOM generator/tool version and scan inputs.
3. Check output format/schema, package count, and warnings.
4. Compare against the actual final image; never use source package count as the sole criterion.
5. Read back attestations/evidence post-publish; verify subject digest and publisher/builder.
6. Check registry, cache, and artifact store access controls.
7. Re-run the gate on the exact artifact if evidence failed; never hand-edit payloads to force compliance.
8. Promote only with valid evidence or time-bound, approved exceptions.

## 21. Threat Model: How Can an SBOM Pipeline Be Attacked?

### 21.1. Assets and Trust Boundaries

Assets requiring protection:

- Reviewed source/commits and Dockerfiles.
- Approved base images and dependencies.
- CI builder identity, secrets, and network.
- OCI image digests, SBOMs/provenance/signatures.
- Vulnerability decisions and release approvals.
- Registries, artifact stores, and Kubernetes admission policies.

Adversaries may attempt to **swap artifacts post-scan**, **forge SBOMs**, **poison caches**, **suppress findings**, **compromise CI identities**, or **harvest private package names**.

### 21.2. Specific Scenarios

| Scenario | Condition | Consequence | Control |
|---|---|---|---|
| Tag race | Scan mutable tag; another push happens post-scan | SBOM describes wrong image | Pin/capture output digest; deploy by digest |
| Attestation spoof | Registry accepts payloads without verifying producer | Forged SBOM appears "approved" | Signature/identity/trust policy |
| Build cache poisoning | CI imports caches from untrusted principals | Artifact diverges from intended source | Cache IAM, provenance, isolated builders |
| SBOM omission | Generator misses static/vendored libraries | Exploitable package overlooked | Multiple sources, coverage audits |
| Pipeline bypass | Release job ignores gate status | Unverified image deployed | Policy-as-code, protected promotion |
| Stale SBOM | New digest uses old SBOM | Mis-prioritized CVEs | Subject digest verification |
| Multi-platform gap | Only one platform scanned | Unassessed risk on other platforms | Scan every child manifest |
| Sensitive SBOM leak | Public artifact contains private names/paths | Internal metadata or URLs exposed | SBOM access controls, content review |
| CVE false negative | Stale scanner DB/cataloger or bug | Missed risks | Update intelligence; re-evaluate scans |
| Uncontrolled rollback | Reverting to digest with CVEs/EOL | Reintroduces old risk into production | Release inventory + rollback risk review |

### 21.3. Never Turn an SBOM into an Absolute Certificate

An SBOM can be standard-compliant, signed by trusted CI, and bound to the exact digest, **yet the image can still harbor a backdoor or zero-day package**. Maintain code reviews, dependency updates, image scanning, secrets protection, runtime least privilege, monitoring, and incident response.

## 22. Operations: Updating SBOMs When Dependencies or Intelligence Change

### 22.1. When the Image Digest Changes

If changing base images, adding packages, upgrading runtimes, altering build flags, or rebuilding different bytes:

- Generate a new SBOM bound to the new digest.
- Diff packages between old and new images.
- Inspect added packages, removed packages, and applied patches.
- Re-run vulnerability/policy gates.
- Promote and deploy the new image digest.

Never copy an old SBOM and swap only the digest field; that is **forging artifact bindings** without verifying contents.

### 22.2. When the CVE Database Changes While the Image Stays Unchanged

An image digest D built last month may still be running. A new vulnerability is disclosed today.

`SBOM(D)` can be reused to **evaluate the new CVE**, provided it is sufficiently complete, without rebuilding just to "regenerate the package list". However, if newer scanners detect previously missed components, generate a **supplemental inventory or new SBOM revision for that exact digest** and preserve the audit trail.

### 22.3. SBOMs of EOL Images

A package with zero current CVEs can still belong to an unsupported OS/runtime. SBOM inventories identify package families/versions, while **support status** requires official distro/vendor feeds. Policies must combine **CVEs** with **support lifecycles**.

### 22.4. Data Retention

Organizations must determine retention per evidence type:

| Evidence Type | Retention Should Align With |
|---|---|
| Production image SBOMs | Active image lifespan + audit/legal requirements |
| Failed/PR build SBOMs | CI retention and controlled debugging needs |
| Provenance/signatures | Artifact lifecycle and trust policy |
| Vulnerability reports | Historical deploy-time decisions and re-evaluations |
| Runtime digest inventory | Release events, audits, and incident response |

Never impose a one-size-fits-all retention period without considering industry regulations, customer contracts, data sensitivity, and traceability needs.

## 23. Responding When SBOMs Are Missing, Wrong, or Suspected Forged

### 23.1. Three Incident Types to Distinguish

**A. Missing evidence:** image build/push succeeded, yet the SBOM was never stored or cannot be read back. This is a compliance/visibility issue; do not jump to assuming malware.

**B. Wrong subject or components:** SBOM points to an old digest or misses major packages. This is a data integrity/coverage failure requiring blocked promotion until trustworthy evidence exists.

**C. Signs of pipeline compromise:** altered attestations, invalid signers, unexplained digest drift, or poisoned caches. Trigger supply-chain incident response.

### 23.2. Runbook

1. **Preserve evidence:** build ID, commit, image digest, manifest/index, redacted CI logs, SBOM, provenance, signature verification results.
2. **Scope impact:** potentially affected digests, platforms, registry namespaces, and workloads.
3. **Block promotion:** prevent artifacts lacking valid evidence from reaching production releases per risk and policy.
4. **Verify origin:** producer identity, base image, build toolchain, and cache permissions.
5. **Regenerate evidence on exact digest:** only if the artifact remains trusted and verifiable; never scan another image "with the same tag".
6. **Compare:** before/after package lists, generator warnings, and vulnerability results.
7. **If compromise suspected:** isolate builders/caches, audit and rotate registry/release credentials as needed, and rebuild from clean inputs.
8. **Remediate:** update CI gates, storage/referrer integration, and integration tests.
9. **Reconcile runtime:** verify Kubernetes `imageID`s and deployment state.
10. **Postmortem:** owner, timeline, residual risk, and recurrence-prevention criteria.

### 23.3. Never Forge Evidence to Pass a Gate

Never hand-edit SBOMs to guess versions, delete vulnerable packages without justification, copy a new subject digest onto an old SBOM, or sign with an unauthorized principal. If a scanner fails, report a **coverage gap** and open an issue; only authorized, scoped, time-bound exceptions may permit an exceptional flow to proceed.

## 24. Practice Questions and Scenarios

### Scenario 1 — SBOM Generated from Source, Deployed from Image

A pipeline exports `package-lock.json` as an SBOM and claims the image is fully inventoried.

**Suggested answer:** insufficient. Source SBOMs can include dev dependencies and omit OS packages/base layers or bundled binaries. A final image SBOM for the exact digest is needed, optionally paired with the source SBOM for broader coverage.

### Scenario 2 — Two Builds Sharing a Tag

Job A builds and scans an image; Job B rebuilds the same source later and pushes.

**Answer:** identical bytes are not guaranteed. Capture output digests A and B; if they differ, scan B or pass one single artifact through stages without rebuilding.

### Scenario 3 — `Buildx --sbom=true` Succeeds

The team adds `--sbom=true`, observes exit code 0, yet cannot pull the attestation from the registry.

**Answer:** incomplete. Check output type/store, registry support, permissions, and readback/verification mechanisms. Never treat the flag as proof.

### Scenario 4 — Multi-Platform Image

A build publishes both amd64 and arm64. The SBOM was generated only on an amd64 laptop.

**Answer:** missing evidence for arm64. Inspect the index digest and child manifests, and generate/verify SBOMs for every published platform.

### Scenario 5 — Tiny Final Image

A `scratch` image contains a static Go binary; the SBOM lists very few packages.

**Answer:** do not declare the image harmless. Inspect source modules, build provenance, and binary/bundled dependencies; document scanner coverage gaps.

### Scenario 6 — Builder Dependency Has a CVE

The final SBOM lacks compiler library X, while the builder stage uses X.

**Answer:** separate runtime exposure from build supply-chain risk; builder SBOM/toolchain audits must evaluate X independently.

### Scenario 7 — New CVE on an Old Image

Digest D is still running with a stored SBOM when a new CVE drops today.

**Answer:** query `SBOM(D)` to find affected packages and join with workloads, assess risk, and if patching yields a new digest, generate a new SBOM.

### Scenario 8 — Valid SBOM, Swapped Image

An SBOM carries a valid signature, yet CD deploys a digest differing from the attestation's subject.

**Answer:** block. A signature for an SBOM of another image does not validate the deployed image. Enforce end-to-end binding.

### Scenario 9 — Backported Package Version

A scanner reports a CVE due to an older upstream version, yet the distro advisory lists that revision as fixed.

**Answer:** use full package metadata, vendor advisories, and trusted VEX; never suppress findings arbitrarily.

### Scenario 10 — Private Registry Not Publishing SBOMs

A team saves SBOMs only on ephemeral runners that are destroyed after the pipeline completes.

**Answer:** loses post-release traceability. Store evidence by digest in an appropriate artifact store or registry with IAM and retention.

### Scenario 11 — Pod with Sidecar

Application digest B has a passing SBOM, while sidecar digest C has no inventory.

**Answer:** Pod coverage is incomplete. Inventory and policies must cover every image participating in the workload.

### Scenario 12 — SBOM Leaks Internal Paths

A published public SBOM contains a private package URL.

**Answer:** assess sensitivity, restrict access/fix publication, retain the full internal copy, and check for secrets in evidence; never quietly alter the original.

### Quick Check Questions

1. How does an SBOM differ from a CVE scan? **An SBOM is an inventory; a CVE scan assesses vulnerabilities using that inventory and intelligence.**
2. Why are digests needed? **To identify artifacts by content rather than mutable tags.**
3. Does `--load` guarantee keeping attestations? **No, not across all image stores/output modes.**
4. Is a separate builder SBOM needed? **Yes, if the organization evaluates toolchain risks; never mix it with the final runtime SBOM.**
5. For multi-platform images, is scanning one platform enough? **No.**
6. Is an unsigned SBOM automatically forged? **Not necessarily; evaluate trust policy and evidence origin.**
7. Can last month's SBOM be reused when a new CVE drops? **Yes, provided it matches the digest and appropriate coverage.**
8. Should you copy an old SBOM and edit its digest for a new rebuild? **No.**

## 25. Container Release Pipeline Adoption Checklist

### Image Design and Build Inputs

- [ ] Base image digest-pinned, from a trusted source, with verified support lifecycle.
- [ ] Dockerfile/build context free of secrets; `.dockerignore` and selective `COPY` reviewed.
- [ ] Build scripts do not use `ARG`/`ENV` for credentials; use BuildKit secret mounts/short-lived identities.
- [ ] Multi-stage builds separate builder/final and control copied files.
- [ ] Build caches, network, and CI identities follow least privilege.

### SBOM Generation

- [ ] One built artifact flows through scan, promotion, and deploy without silent rebuilds.
- [ ] SBOM is generated **during** build (attestation) or by scanning **that exact output image** in the same release job.
- [ ] Generator, version, timestamp, source commit, build ID, and target platform are recorded.
- [ ] Output conforms to policy SPDX/CycloneDX version; parser/schema validation passes.
- [ ] SBOM contains valid components; warnings/coverage gaps are reviewed.
- [ ] Source SBOM, builder SBOM, and final image SBOM are never conflated.
- [ ] All published platforms are processed for multi-arch builds.

### Artifact Binding

- [ ] Registry repo, manifest/index digest, and platform manifest digests are clearly recorded.
- [ ] Attestation subject or evidence binding matches exact output digest.
- [ ] Attestations are read back from output store/registry, not assumed from build logs alone.
- [ ] Provenance/signatures are verified against trust identity policies.
- [ ] Mutable tags are never used as the sole deployment key.

### Security Policy

- [ ] CVEs scanned and triaged against distro/OS/runtime package advisories.
- [ ] Secret scanning covers final image, layers/history, and builder evidence as appropriate.
- [ ] Findings carry severity, owner, remediation deadline, or time-bound exceptions.
- [ ] Builders/toolchains are evaluated separately, not overlooked.
- [ ] SBOM/provenance outputs do not expose secrets or restricted internal data beyond policy.

### Registry, Kubernetes, and Operations

- [ ] SBOMs/attestations retained long enough per artifact retention and audit policies.
- [ ] Registry IAM, push/pull rights, provenance access, and garbage collection are governed.
- [ ] CD deploys only gate-approved digests.
- [ ] Kubernetes audits check app, sidecar, and init image digests and platforms.
- [ ] Runtime hardening remains enforced: non-root, capabilities, seccomp/LSM, secrets, network policies.
- [ ] Stored SBOMs can be queried when CVE intelligence changes to locate affected workloads.
- [ ] Runbooks exist for missing attestations, wrong subjects, or suspected build supply-chain compromise.

## 26. Practice Rubric and Passing Evidence

| Criterion | Passing | Not Yet Passing |
|---|---|---|
| Build identity | Records exact image ID/digest type | Calls a mutable tag a digest |
| SBOM creation | Generator emits file/attestation from exact output | Uses another image's SBOM or hand-written file |
| Format | Parseable SPDX/CycloneDX JSON compliant with target spec | Plain text output renamed to `.json` |
| Packages | Inventory present with coverage analysis | File exists but content uninspected |
| Platform | Records architecture; scans all published platforms | Uses amd64 for multi-arch |
| Subject | SBOM binds to exact image digest | Points only to a shifted tag |
| Builder/final | Properly separates scopes | Reports builder packages as runtime components |
| Security | No real tokens; scans and logs handled safely | Leaks secrets into Dockerfile/CI reports |
| Evidence | Captures generator version, timestamps, artifact hash, and warnings | Cannot be re-verified |
| Deployment | Reconciles digests against running workloads | Inspects only image names in YAML |

A strong lab report explains both **what was observed** and **what remains unproven**. For instance, a local image ID does not prove a registry manifest digest, a schema-valid SPDX file does not prove every dependency was detected, and Buildx build success does not prove the registry stored the attestation.

## 27. Version-Specific Reference Documentation

Syntax and feature support vary across versions; consult current environment documentation before production rollout:

1. [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/) — SBOM/provenance attestations, outputs, and storage caveats.
2. [Docker — SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/) — generating SBOMs during Buildx builds and scan scope.
3. [Docker — Buildx build CLI](https://docs.docker.com/reference/cli/docker/buildx/build/) — `--sbom`, `--attest`, `--metadata-file`, `--push`, and `--load`.
4. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — builder/runtime targets.
5. [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifests, indexes, configs, layers, and digests.
6. [Anchore Syft](https://github.com/anchore/syft) — generating SBOMs from images and multiple sources, SPDX/CycloneDX outputs.
7. [Syft documentation](https://oss.anchore.com/docs/guides/sbom/) — syntax, sources, supported formats, and catalogers (verify against installed version).
8. [SPDX Specification](https://spdx.dev/specifications/) — data model/schema, packages, and relationships.
9. [CycloneDX Specification](https://cyclonedx.org/specification/) — components, dependencies, and BOM metadata.
10. [OpenSSF SLSA](https://slsa.dev/) — provenance and integrity requirements in supply chains.
11. [Sigstore Cosign](https://docs.sigstore.dev/cosign/) — signing and verifying artifacts/attestations per identity policy.
12. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image names, digests, image pulls, and policies.
13. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rollouts, replicas, and image updates.
14. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — runtime controls complementing inventory.
15. [CISA — SBOM resources](https://www.cisa.gov/sbom) — principles of SBOM usage and supply-chain governance.

## 28. Summary: SBOMs Must Follow the Exact Image, Not Just the Image Name

Generating SBOMs during the build stage is a critical step to link **inventory data** with **the actual released artifact**. If an SBOM is derived from source code or a mutable tag that diverges from the running digest, conclusions about CVEs, support lifecycles, and deployment audits can fail even when every tool reports "success".

Five principles to maintain:

1. **Build once, track one artifact.** Capture the output digest and use that exact artifact for SBOMs, scans, approvals, promotion, and deployment.
2. **Pick the right generation approach.** Buildx `--sbom=true` emits build-time attestations where outputs support them; tools like Syft scan the newly built image in the same pipeline. Both require readback and validation.
3. **Separate scopes.** Source inventory, builder/toolchain inventory, final image SBOMs, and Kubernetes runtime image inventories serve distinct roles; multi-platform builds require checking every manifest.
4. **SBOMs do not replace security controls.** Pair with vulnerability intelligence, evidence-backed VEX, provenance/signature verification, secrets protection, non-root/LSM, and runtime monitoring.
5. **Keep queryable evidence.** Store SBOMs by digest, enforce subject/trust checks, retention, privacy, and re-evaluation capability when new CVEs or supply-chain incidents arise.

For **DEVSECOPS_CONTAINER_SECURITY**, the goal is not merely having an `sbom.json` file. It is the ability to **prove which image digest produced the SBOM, from which build, on which platform, with what detection limitations, how it is stored and verified, and how it matches the containers actually running in Kubernetes**.
