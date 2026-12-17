# What Is an SBOM and How Does It Support Image Security?

> **Module Context:** This lesson belongs to the **Component Inventory** chapter of **DEVSECOPS_CONTAINER_SECURITY**. The module builds container security thinking from image design and building, vulnerability scanning, SBOMs, and registry protection through Linux privilege restriction, secrets management, Pod/Kubernetes policies, runtime monitoring, and incident response. Within this chain, an SBOM serves as a structured database to answer **which software components and versions an image contains, how they depend on each other, and where to investigate when a risk emerges**.

A container image can include a minimal operating system, runtime, native libraries, language packages, application code, binaries copied from another stage, and vendor-supplied components. Looking solely at a Dockerfile or tag name makes it difficult for security teams to know which packages are actually shipped and which images are affected when a CVE is published. A **Software Bill of Materials (SBOM)** addresses part of that problem by describing components and their relationships within a defined artifact or software scope.

**Key takeaway:** An SBOM is a **structured inventory**, not a certification that an image is secure, not a vulnerability scan result, and not self-sufficient proof of provenance. Its value depends on scope, coverage, accuracy, binding to a digest, generation source, and update processes.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain what an SBOM is and what problems it solves in image governance and supply-chain management.
2. Distinguish an SBOM from a Dockerfile, layer list, vulnerability scan, provenance, signatures, and VEX.
3. Identify component groups inside a container image: OS packages, language libraries, native libraries, binaries, applications, and transitive dependencies.
4. Read key SPDX and CycloneDX fields: supplier, name, version, PURL/CPE, hash, license, dependency graph, metadata, and timestamp.
5. Distinguish SBOMs at the source, build, final image, platform manifest, and runtime levels.
6. Generate an SBOM from an image using an appropriate tool, bind the SBOM to a digest/attestation, and verify integrity.
7. Combine SBOMs with CVE data, VEX, exploitability, dependency reachability, and workload inventory to prioritize remediation.
8. Design CI/CD and registry workflows to issue, store, verify, update, and query SBOMs.
9. Use SBOMs in zero-day scenarios, affected-image lookups, license reviews, and incident response.

## 2. What Is an SBOM?

An **SBOM (Software Bill of Materials)** is a machine-readable inventory of software components belonging to a product or a defined scope. A solid SBOM typically describes:

- **Components:** name, supplier, version, package or file type.
- **Identifiers:** Package URL (PURL), CPE where appropriate, checksums/hashes, and other identifiers.
- **Relationships:** which packages the application contains, which packages depend on other packages, and direct versus transitive dependencies.
- **Origin information:** supplier, author, generating tool, timestamp, and inventory scope.
- **Legal/maintenance information:** licenses, external references, notes, or extended attributes supported by the format.

It can be visualized as:

~~~text
orders-api image
  ├── Application: orders-api 2.4.0
  ├── OS packages
  │    ├── libc
  │    ├── openssl
  │    └── ca-certificates
  ├── Runtime: Node.js
  ├── Direct dependencies
  │    ├── express
  │    └── pg
  └── Transitive dependencies
       ├── body-parser
       ├── accepts
       └── pg-protocol
~~~

This is an illustrative diagram, not an actual scan result. A real dependency graph can be deeper and more complex; the same package name across different ecosystems, versions, distros, or release sources can represent distinct components.

### 2.1. What Questions Does an SBOM Answer?

| Question | How an SBOM Helps |
|---|---|
| Does the image contain the OpenSSL package? | Search components, package identifiers, and versions in the inventory |
| Which images use a library affected by a CVE? | Query component/version, then link to digests and workloads |
| Which dependency brought in a given package? | Trace via the dependency graph and declared relationships |
| Does the image contain packages with licenses needing review? | Inspect license and supplier fields within the SBOM scope |
| When changing the base image, which components changed? | Compare SBOMs between two digests/releases |
| Does the image contain unsupported/EOL packages? | Cross-reference version/lifecycle with advisory sources |
| Which workloads could an incident impact? | Link digest → SBOM → deployment/runtime inventory |

### 2.2. An SBOM Does Not Answer Every Security Question Alone

An SBOM can tell you that a package appears in the inventory, but it usually **does not prove on its own**:

- Whether the package is actually invoked at runtime.
- Whether the vulnerable code path is reachable from the outside.
- Whether container configuration makes the vulnerability exploitable.
- Whether a binary was patched via backport without changing its version string.
- Whether the builder used the exact declared source/revision.
- Whether the image contains secrets, malware, or misconfigurations.

Answering those questions requires combining vulnerability scanning, VEX, provenance, signatures, configuration analysis, runtime telemetry, and threat modeling.

## 3. How Does an SBOM Support Image Security?

~~~mermaid
flowchart TD
    A["Source + lockfiles + base image"] --> B["Build image"]
    B --> C["Final OCI digest / platform manifests"]
    C --> D["Generate SBOM"]
    D --> E["Validate scope, IDs, dependency graph"]
    E --> F["Match CVE / license / advisory data"]
    F --> G["Triage: exploitability, VEX, owner"]
    G --> H["Policy gate / release decision"]
    H --> I["Registry + deployment inventory"]
    I --> J["Find affected digests and workloads"]
    J --> K["Patch, rebuild, rescan, attest"]
~~~

SBOMs help organizations shift from **guessing by image name** to querying by component and identifier. When a new advisory arrives, security teams can:

1. Identify the affected package and version range.
2. Locate SBOMs containing that package.
3. Correlate SBOMs to specific image digests.
4. Identify workloads running the corresponding digests.
5. Determine the owner, exposure level, exploitability, and patch/mitigation actions.
6. Verify that the rebuilt image no longer contains the affected component or has a valid VEX statement.

### 3.1. Example: A Library CVE Discovered After Release

Suppose a new advisory affects `lib-example` across a version range. An organization has hundreds of images with various tags. Relying only on names/tags makes manual lookup slow. When SBOMs are linked to digests:

~~~text
Advisory
  -> package identifier + affected version range
  -> SBOM component matches
  -> image digest(s)
  -> registry/release record
  -> Kubernetes Deployment/Pod imageID
  -> product owner / technical owner
  -> patch, rebuild, rollout, verify
~~~

This provides **impact-query** capability. An SBOM does not decide exploitability on its own; engineering teams must check whether the package is in the final artifact, whether the code path uses it, runtime exposure, and vendor guidance.

### 3.2. Key Benefits in Container Security

- **Vulnerability response:** Find affected images when a new CVE emerges.
- **Base image governance:** Find downstream images using problematic bases/packages.
- **Supply-chain transparency:** Describe components and dependency graphs.
- **License/compliance:** Detect licenses requiring review and track obligations.
- **Release assurance:** Bind inventory to digests, provenance, and approvals.
- **Incident response:** Determine the scope of affected images and workloads.
- **Change analysis:** Compare components before/after a rebuild to catch unexpected changes.

## 4. Distinguishing SBOMs from Related Concepts

| Concept | Purpose | Relationship to SBOM |
|---|---|---|
| **Dockerfile** | Describes how an image is built | Reference input; does not fully reflect final packages |
| **Image layers/manifest** | Stores OCI content and structure | The artifact being inventoried; SBOM describes components inside |
| **Vulnerability scan** | Finds packages potentially matching advisories/CVEs | Often consumes an SBOM or analyzes the image directly |
| **Provenance** | Describes builder, source, materials, and build process | Adds origin evidence; does not replace the component list |
| **Signature** | Verifies the identity that signed an artifact/attestation | Protects integrity and issuer identity of the SBOM if signed properly |
| **VEX** | States a product's impact/exploitability status for a vulnerability | Supplements triage for findings; does not replace inventory |
| **Runtime inventory** | Records which images are running where | Links digests to deployment environments |
| **CIS/container configuration scan** | Analyzes runtime/image configuration | Covers risks not represented in a package inventory |

**Example:** An SBOM records that the image contains `openssl 3.x`. A scanner finds matching advisories. VEX can explain that a specific vulnerability does not affect the product because the vulnerable code path is absent from the build, or mark the status as under investigation. Provenance verifies which builder/source produced the image. Runtime inventory tells you which cluster runs that digest.

## 5. SBOM Scope: Clearly State "What Is Being Inventoried"

No single SBOM automatically describes everything across the software lifecycle. Before generating one, define the **subject, boundary, and point in time**.

| Scope | Contents | Used For |
|---|---|---|
| **Source SBOM** | Dependencies declared in source/lockfiles | Pre-build review, direct/transitive dependency analysis |
| **Build environment SBOM** | Compilers, builder tools, plugins, packages in build stages | Securing build environments and investigating build compromises |
| **Final image SBOM** | Components detected in the final runtime image | Pre-release image scanning and CVE tracking |
| **Base image SBOM** | Components of a specific base image | Tracking upstream and downstream impact |
| **Platform-specific SBOM** | Components of an architecture-specific manifest | Comparing amd64/arm64 or other platforms |
| **Runtime/deployment inventory** | Image digests and components linked to workloads | Locating where artifacts are actually used |

### 5.1. Source SBOMs and Final Image SBOMs Differ

A lockfile can list dev/test dependencies that are never packaged into the final image. Conversely, the final image can contain OS packages, runtime libraries, or binaries not declared in the application lockfile.

**Do not use a source SBOM in place of a final image SBOM** when the goal is knowing what the distributed image contains. Use source/build information to improve coverage and reconcile against the image inventory.

### 5.2. Multi-Stage Builds Separate Builder from Runtime

Example multi-stage Dockerfile:

~~~dockerfile
FROM golang:1.24 AS build
WORKDIR /src
COPY . .
RUN go build -o /out/orders-api ./cmd/orders-api

FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=build /out/orders-api /orders-api
USER 65532:65532
ENTRYPOINT ["/orders-api"]
~~~

The final runtime image may contain only the binary and runtime/base files; the compiler, Go build tools, and source tree do not necessarily appear in the final filesystem. Therefore:

- **Final image SBOM** answers what is distributed in the runtime artifact within detection capabilities.
- **Builder/build SBOM** inventories compilers, plugins, and the environment that built the artifact.
- **Provenance** links build materials/recipes to the output digest.
- Binary analysis or build metadata may be needed to identify libraries statically linked into the binary.

Do not force the final image to keep every builder toolchain just for scanning; nor should you ignore the builder simply because it is not deployed.

### 5.3. Image Layers and the Final Filesystem Are Not Identical

An OCI image is a stack of layers. A package/file created in an earlier layer and deleted in a later layer may **not appear in the final merged root filesystem**, yet its bytes can still exist in the older layer blob. Depending on the SBOM generator, inventory may focus on the merged root filesystem, package databases, or layer-by-layer inspection.

Therefore:

- A final-rootfs SBOM does not by itself prove layer history is free of sensitive data.
- If an image previously added and removed packages/secrets, inspect layer/history and artifact bytes as appropriate.
- Scanners and SBOM generators may interpret layers differently; record tool/version and scan scope.
- The best practice is **never putting secrets/unnecessary files into a layer in the first place**, rather than relying on deletion in a later layer.

### 5.4. The Host Kernel Is Not Inside the Container Image

Containers typically share the host kernel. An image SBOM is not a complete list of the kernel, kernel modules, container runtime, CNI, CSI, or cluster node agents. Assessing those components requires a separate **host/node inventory** and runtime/platform SBOM.

## 6. Which Components Need to Be Inventoried?

| Group | Examples | Common Detection Methods | Gaps to Watch |
|---|---|---|---|
| OS packages | Debian packages, Alpine packages, RPM | Package databases, distro metadata | Backports, stripped package databases |
| Language dependencies | npm, PyPI, Maven, NuGet, Go modules, Ruby gems | Lockfiles, package metadata | Vendored code, dynamically fetched dependencies |
| Native libraries | OpenSSL, libc, libxml2 | OS DB, binary/file analysis | Static linking, renamed files |
| Runtime | Node.js, Python, JVM, .NET runtime | Binary/package metadata | Custom-built or separately bundled runtimes |
| Application | API binary, JAR, frontend bundle | Build metadata, file/package analysis | Name/version absent from binary |
| Vendor components | Agents, SDKs, proprietary libraries | Vendor SBOMs, package metadata | Missing supplier/version or license |
| Scripts/tools | Shells, CLIs, helper binaries | File inventory, package metadata | Scripts outside package managers |
| Firmware/models/data | In relevant artifacts | Specialized formats | Not recognized by all image tools |

### 6.1. Direct and Transitive Dependencies

- **Direct dependency:** Declared directly by the application, e.g., `orders-api` uses `express`.
- **Transitive dependency:** Pulled in by another dependency, e.g., `express` depends on other packages.

A CVE may reside in a transitive dependency that developers never call directly. A dependency graph helps trace **dependency paths**, though completeness depends on the package manager, lockfile, tooling, and bundling method.

### 6.2. Vendored and Statically Linked Code

An application may copy source libraries into the repo, embed code into a binary, or statically link libraries without retaining standard package metadata. An SBOM generator relying on OS package DBs or lockfiles may miss them or detect them only partially.

For such components:

- Supplement with information from the build system, vendor manifests, or source inventory.
- Use binary analysis when appropriate.
- Explicitly document coverage/unknowns; never fabricate versions to make a report look complete.
- Maintain an owner review and update process when vendors issue advisories.

### 6.3. Components Downloaded at Runtime

If a container downloads plugins, models, rule bundles, or packages over the network after startup, a build-time SBOM may **not include contents fetched later**. Maintain separate inventory/runtime monitoring, control download sources and hashes/signatures of dynamically loaded artifacts, or design workloads not to fetch arbitrary code at runtime.

## 7. SBOM Data Structure

An SBOM is more than a list of names and versions. It needs sufficient information to **accurately identify packages, express relationships, and bind to a subject**.

### 7.1. Recommended Fields

| Field | Meaning | Why It Is Useful |
|---|---|---|
| Format/spec version | SPDX or CycloneDX and version | Parsers know which schema to use |
| BOM ID/serial number | Identifier of the SBOM document | Avoids confusing documents generated at different times |
| Subject/root component | The image/application described | Identifies which artifact the inventory belongs to |
| Supplier/originator | Provider/creating entity | Distinguishes upstream origin |
| Component name/version | Name and version | Package lookup |
| PURL | Ecosystem-based package identifier | Avoids name collisions across ecosystems |
| CPE (when appropriate) | Product identifier per CPE | Helps match vulnerability feeds |
| Hash/checksum | Fingerprint of component contents | Supports integrity verification |
| Dependency relationships | Dependency graph edges | Traces transitive packages |
| License | License declarations/expressions | Supports compliance review |
| External references | Source, homepage, advisory, download URL | Traces upstream information |
| Author/tool/timestamp | Who/what tool created it, and when | Auditing and freshness checks |
| Scope/completeness | What target/parts were analyzed | Clarifies coverage boundaries |

### 7.2. PURL and CPE Are Different

**Package URL (PURL)** identifies a package by ecosystem/type, namespace, name, version, and qualifiers. For example:

~~~text
pkg:npm/express@4.19.2
pkg:pypi/requests@2.32.3
pkg:maven/org.example/library@1.5.0
pkg:deb/debian/openssl@3.0.13-1~deb12u1?distro=debian-12
~~~

These examples illustrate formatting only and do not assert current versions or packages in a real image. PURL distinguishes packages sharing the same name across different ecosystems.

**CPE (Common Platform Enumeration)** identifies products/software under the CPE model. A package may have a clear PURL without a matching CPE, or a scanner may need to map name/version to CPE. **Do not force-generate a CPE without a reliable mapping.**

### 7.3. Hashes and Versions Do Not Replace Each Other

Versions can be missing, unnormalized, or affected by vendor backports. Hashes help identify exact bytes, but hashes are only useful when:

- The algorithm and value are recorded accurately.
- It is clear which package/archive/binary the hash applies to.
- A trusted reference source exists for comparison.
- File hashes are not confused with OCI manifest/index digests.

A container image SBOM should bind to the **image digest** and include component hashes whenever tools or sources provide them.

## 8. Two Common Formats: SPDX and CycloneDX

### 8.1. SPDX

**SPDX (Software Package Data Exchange)** is an open standard widely used for describing packages, files, licenses, and relationships between components. SPDX supports serializations such as JSON, tag-value, and RDF/XML; exact capabilities depend on the spec version and toolchain.

Commonly reviewed items:

- Package/file/snippet information.
- Supplier, originator, version, and external references.
- Checksums and package identifiers.
- Declared/concluded licenses and license expressions.
- Relationships between components and documents.
- Creation info, creator, and creation timestamp.

SPDX is especially useful when combining **component inventory with license/compliance metadata**.

### 8.2. CycloneDX

**CycloneDX** is a BOM standard initiated by OWASP, supporting component inventory, dependency graphs, services, and supply-chain/security data depending on spec version. Common serializations include JSON and XML; some ecosystems support Protobuf.

Common sections:

- `bomFormat` and `specVersion`.
- `metadata` for tools, timestamp, and root component.
- `components` describing packages/libraries.
- `dependencies` describing dependency relationships.
- `externalReferences`, licenses, and hashes.
- Vulnerability/VEX or service structures depending on schema.

### 8.3. Choosing a Format Based on Ecosystem and Goals

| Criterion | SPDX | CycloneDX |
|---|---|---|
| Package inventory | Yes | Yes |
| Dependency graph | Yes | Yes |
| License/compliance | Very strong | Yes |
| Security/VEX ecosystem | Extensible/integrable | Widely used security/VEX structures |
| Tool support | Broad in compliance/build systems | Broad in AppSec/container tooling |
| Selection | Based on partner, compliance, and toolchain needs | Based on AppSec, scanner, and platform needs |

**There is no rule requiring every organization to pick only one format.** Both can be produced when justified, provided you define the authoritative source, schema version, and binding to the same subject digest. Converting back and forth can drop fields or relationships; verify semantic equivalence rather than merely renaming extensions.

## 9. Example: Reading a Compact CycloneDX SBOM

~~~json
{
  "bomFormat": "CycloneDX",
  "specVersion": "1.6",
  "serialNumber": "urn:uuid:00000000-0000-4000-8000-000000000010",
  "version": 1,
  "metadata": {
    "timestamp": "2026-12-14T00:00:00Z",
    "tools": [
      {
        "vendor": "Example",
        "name": "sbom-generator",
        "version": "1.0.0"
      }
    ],
    "component": {
      "type": "container",
      "name": "orders-api",
      "version": "2.4.0",
      "bom-ref": "orders-api-2.4.0"
    }
  },
  "components": [
    {
      "type": "library",
      "name": "express",
      "version": "4.19.2",
      "bom-ref": "pkg:npm/express@4.19.2",
      "purl": "pkg:npm/express@4.19.2",
      "licenses": [
        { "license": { "id": "MIT" } }
      ]
    },
    {
      "type": "library",
      "name": "requests",
      "version": "2.32.3",
      "bom-ref": "pkg:pypi/requests@2.32.3",
      "purl": "pkg:pypi/requests@2.32.3"
    }
  ],
  "dependencies": [
    {
      "ref": "orders-api-2.4.0",
      "dependsOn": [
        "pkg:npm/express@4.19.2",
        "pkg:pypi/requests@2.32.3"
      ]
    }
  ]
}
~~~

**How to read:**

1. `bomFormat`/`specVersion` identify the format and schema.
2. `serialNumber`/`version` identify this specific BOM revision.
3. `metadata.component` is the root component being described.
4. `components` lists packages and identifiers.
5. `dependencies` represents relationships from the root component to dependencies in the example.
6. `timestamp`/`tools` help assess generation time and tooling.

This is a **condensed example for reading comprehension**, not a complete real-image SBOM: it omits subject digests, suppliers, hashes, full relationships, OS packages, and coverage statements. Before using an SBOM as a gate, validate it against the organization-approved CycloneDX schema/version and bind it to the digest via attestation or an integrity-protected inventory record.

## 10. Binding SBOMs to Image Digests: The Most Important Requirement

An SBOM is only useful when readers know **which specific artifact it describes**. A name like `orders-api:prod` is insufficient because tags are mutable. Link the following:

~~~text
Registry:       registry.example.invalid/team/orders-api
Release tag:    2.4.0
OCI index:      sha256:<index-digest>
amd64 manifest: sha256:<amd64-manifest-digest>
arm64 manifest: sha256:<arm64-manifest-digest>
SBOM subject:   verified corresponding digest
SBOM format:    CycloneDX or SPDX + spec version
Generated by:   tool + version + source
Created at:     timestamp
~~~

### 10.1. Index Digests and Platform Manifests

For multi-platform images:

- An OCI index can point to multiple platform manifests.
- Each manifest can contain different packages/versions.
- A scanner may select a platform based on the default host architecture unless specified explicitly.
- An SBOM bound to an index digest must state clearly whether it **aggregates multiple platforms** or whether separate SBOMs exist per manifest.

**Recommendation:** Inventory and scan each published platform manifest, or use tooling that analyzes the index and outputs per-platform results explicitly. Do not merge amd64/arm64 package lists and drop source provenance, because a CVE may affect only one platform.

### 10.2. Tags Change, SBOMs Do Not

If `:prod` initially points to digest A and later moves to B, A's SBOM still describes A. Never edit a tag in a catalog and treat A's old SBOM as B's inventory. Every build/rebuild yielding a new digest requires a **new SBOM or explicit policy-backed proof of unchanged contents**.

### 10.3. Registry Referrers and Artifact Association

SBOMs can be stored:

- As files in an artifact/release system.
- As an OCI artifact/referrer linked to the image subject.
- Inside a signed attestation/predicate.
- In an inventory service, with integrity-verified digest and URI.

OCI referrers and artifact query support depend on registry, version, and tooling. Do not assume every registry supports identical semantics. When storing SBOMs separately, maintain an **immutable binding to the subject digest** and control overwrite/delete permissions.

### 10.4. Signatures/Attestations Protect Integrity

An SBOM can be tampered with after generation. Embedding it in an attestation signed by the builder or release identity lets consumers verify:

- Does the SBOM subject match the exact digest?
- Is the signer/builder identity trusted?
- Has the attestation been modified, revoked, or found out of policy?
- At which build stage, from which inputs, and by which tool/version was the SBOM generated?

**Signing an SBOM does not prove it is complete or 100% accurate.** It proves a specific identity signed specific contents; quality still depends on tooling and processes.

## 11. Generating SBOMs from Container Images

### 11.1. Generate at Build Time or Scan Post-Build?

| Generation Approach | Advantages | Limitations |
|---|---|---|
| Build-time SBOM/attestation | Close to the build process; can bind provenance and digest | Tools may miss packages or artifacts outside builder scope |
| Post-build image scan | Analyzes the actual distributed image | Depends on scanner extraction/detection; must bind to exact digest |
| Source/lockfile SBOM | Strong dependency graph within language ecosystems | May include dev deps absent from image and miss OS/native packages |
| Vendor-provided SBOM | Can provide data on opaque binaries/vendor components | Must verify subject, source, and freshness |
| Runtime inventory | Shows images actually running | Does not replace an SBOM; must link via digest |

**Strong model:** Generate an SBOM during build, analyze the final image post-build, compare both results, validate, and attach attestations to the released digest.

### 11.2. Example: Generating CycloneDX with Syft

In an authorized lab or CI environment:

~~~bash
# Replace image reference with an authorized real digest to inspect.
syft registry.example.invalid/team/orders-api@sha256:<digest-thuc-te> \
  -o cyclonedx-json=orders-api.cdx.json

# Or generate SPDX JSON:
syft registry.example.invalid/team/orders-api@sha256:<digest-thuc-te> \
  -o spdx-json=orders-api.spdx.json
~~~

This command requires Syft installed and **pull/read-only** registry credentials. Output format flags may vary across versions; check `syft version`/`syft help` before embedding in a pipeline. Never run against untrusted images using broad-privilege credentials.

### 11.3. Example: Generating SBOM/Provenance with Docker Buildx

Buildx/BuildKit can generate attestations during the build. Reference example:

~~~bash
docker buildx build \
  --sbom=true \
  --provenance=true \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.invalid/team/orders-api:2.4.0 \
  --push .
~~~

**Conditions and limitations:**

- The builder, Docker Buildx, BuildKit, registry, and exporter must support the corresponding options.
- Verify the actual attestation output, subject digest, platform, and how the registry stores/retrieves it.
- A build-time SBOM does not automatically cover every file or runtime-downloaded dependency.
- Never pass secrets via `--build-arg`; BuildKit secret mounts are the dedicated mechanism for authenticated steps.
- Release pipelines still require scanning, validation, verification, and signing per policy; a successful build command does not mean the image is approved.

### 11.4. Post-Build Scanners and SBOMs

Example using Trivy to export CycloneDX from an image (verify CLI version and output support before adopting):

~~~bash
trivy image \
  --format cyclonedx \
  --output orders-api.trivy.cdx.json \
  registry.example.invalid/team/orders-api@sha256:<digest-thuc-te>
~~~

Do not save only the output. Record tool/version, image digest, platform, timestamp, scanner database version, and flags/scope. When tools default to the host platform, explicitly run and record each target platform.

## 12. Combining SBOMs with Vulnerability Scanners

### 12.1. SBOM Is the Inventory; Scanning Is the Evaluation Step

General workflow:

1. Read component identifiers and versions from the SBOM.
2. Normalize ecosystem/package identities (PURL/CPE or vendor identifiers).
3. Compare against advisory databases, vendor security trackers, and CVE records.
4. Evaluate affected version ranges, patched versions, distro backports, and configuration conditions.
5. Triage severity, exploitability, reachability, exposure, and runtime presence.
6. Record findings, owner, remediation deadline, or evidence-backed VEX/exception.

~~~mermaid
flowchart TD
    S["SBOM: components + versions + IDs"] --> N["Normalize PURL/CPE/vendor package"]
    N --> V["Vulnerability/advisory data"]
    V --> M["Match affected package/version"]
    M --> T["Triage: fix, exploitability, reachability"]
    T --> X{"Impact and risk?"}
    X -->|"Yes / needs patch"| R["Patch, rebuild, rescan"]
    X -->|"Not affected with evidence"| Q["VEX/justification + review"]
    X -->|"Unclear"| I["Under investigation + owner/deadline"]
~~~

### 12.2. Why Does Matching Produce False Positives?

- **Duplicate package names:** same name across different ecosystems or vendors.
- **Version normalization:** suffixes, epochs, revisions, or distro-specific formats.
- **Backported patches:** vendors may patch CVEs without bumping upstream versions as scanners expect.
- **CPE mapping:** product/edition does not match accurately.
- **Binary/static linking:** component is present, but package databases do not fully describe it.
- **Layer vs. merged rootfs:** scanners may extract layer artifacts differently from the package manager DB.
- **Vendor forks:** similar codebase with an independent patch/release cycle.

Never dismiss a finding simply claiming "scanner bug". Check vendor advisories/trackers, package release notes, source commits, or VEX evidence.

### 12.3. Severity Is Not the Whole Decision

When prioritizing, consider:

| Factor | Question |
|---|---|
| CVSS/severity | What is the technical severity description? |
| Exploitability | Is there a known exploit or feasible exploitation condition? |
| Reachability | Is the vulnerable code path actually reachable? |
| Exposure | Does the image run public-facing or on an internal network? |
| Privilege/data | Does the workload hold secrets, cloud permissions, or sensitive data? |
| Runtime presence | Is the digest actually running or only sitting in a registry/CI? |
| Fix availability | Is a patch, vendor mitigation, or compatible upgrade available? |
| Blast radius | How many images, platforms, clusters, and tenants are involved? |

SBOMs accelerate blast-radius discovery; remediation decisions still require threat modeling and owners.

## 13. VEX: Adding Impact Status for Vulnerabilities

**Vulnerability Exploitability eXchange (VEX)** is a structured way to communicate whether a product is affected by a vulnerability and why. It supplies context that a plain SBOM lacks.

Common statuses across VEX ecosystems:

- **affected:** the product is affected.
- **not_affected:** there is justification that the product is not affected.
- **fixed:** a fix/remediated version is present.
- **under_investigation:** under evaluation, not yet concluded.

Exact status names and reason codes depend on the format/schema (e.g., CSAF VEX, OpenVEX, or VEX in CycloneDX). Never invent custom statuses and treat them as standard-compliant.

### 13.1. Example of a `not_affected` Decision

Suppose a scanner flags a CVE on `lib-example`. The engineering team investigates:

- The package is present in the SBOM.
- The vulnerability resides in an optional parser feature.
- The production build disables that feature, and verified evidence confirms the binary omits the affected module.
- The vendor advisory confirms this configuration is unaffected.

The team can issue a VEX `not_affected` statement with **justification, evidence, author, and timestamp** in a supported format. Merely claiming "we don't call that package" without proving code-path/feature exclusion is insufficient to close a finding.

### 13.2. VEX Is Not a Way to Hide Findings

A VEX statement requires:

1. Specific subject/product or artifact, bound to digest/version.
2. Clear vulnerability identifier.
3. Status and justification.
4. Evidence or source reference.
5. Responsible owner/team and review timestamp.
6. Invalidation conditions when image/revision/configuration changes.

A VEX statement for digest A does not automatically apply to digest B if components or configurations differ. Stale VEX statements must be re-evaluated on rebuilds, feature changes, or vendor advisory updates.

## 14. SBOMs in CI/CD: Generating, Verifying, and Gating

### 14.1. Reference Pipeline

~~~mermaid
flowchart TD
    A["Source review + lockfiles"] --> B["Build with trusted builder"]
    B --> C["Image index/manifest digest"]
    C --> D["Generate SBOM for final image"]
    D --> E["Validate schema + coverage + subject"]
    E --> F["Vulnerability/license scan"]
    F --> G["Triage findings / VEX"]
    G --> H{"Release policy met?"}
    H -->|"No"| Q["Block / fix / time-bound exception"]
    H -->|"Yes"| I["Sign image + SBOM/provenance attestation"]
    I --> J["Publish/promote to registry"]
    J --> K["Admission verify + deploy digest"]
    K --> L["Runtime inventory + continuous re-evaluation"]
~~~

### 14.2. Recommended Gates

| Gate | Check | Outcome on Failure |
|---|---|---|
| SBOM presence | SBOM exists for required digest/platform | Do not publish/promote |
| Schema validation | Valid JSON/XML and schema version | Reject or fix generator |
| Subject binding | SBOM bound to exact image digest | Reject attestation |
| Completeness/coverage | OS + app packages + binary scope appropriate | Review coverage gap |
| Freshness | Timestamp/tool/database version within policy limits | Regenerate/rescan |
| Vulnerability | Findings exceed policy threshold | Fix, mitigate, or exception |
| License | License incompatible with policy | Legal/security review |
| Signature/provenance | Signer/builder/source/subject trusted | Block/quarantine |
| Runtime linkage | Deployed digest has an SBOM record | Alert/deny per scope |

### 14.3. Avoid One Rigid CVE Threshold for Every Image

For example, policy may block high-exploitability critical CVEs in public-facing runtime images; an internal non-deployed builder might have a different profile while still requiring strict controls because builders affect the supply chain. Exceptions require **owner, justification, digest scope, remediation deadline, and expiry**.

Do not enforce a rule like "block every image with any CVE" if the organization lacks capacity to patch dependencies; overly broad rules breed widespread bypasses and exceptions. Policies must align with risk, environment, and remediation capability.

### 14.4. Evidence to Retain

- SBOM file and the digest/hash of the SBOM itself.
- Image index/manifest digest as subject.
- Generator/scanner/tool versions, configuration, and timestamp.
- Analyzed platform/scope.
- Provenance/build run and builder identity.
- Vulnerability report/database version.
- VEX/exceptions/approvals, if any.
- Policy version and gate decision.

## 15. Protecting SBOMs as Supply-Chain Artifacts

While SBOMs typically do not contain passwords, they can disclose:

- Internal package names, unreleased products, or private repositories.
- Application versions and dependency structures.
- Runtime/OS versions that help attackers select targets.
- Filenames, paths, or build details if tools embed them in output.
- License/supplier information and third-party components.

Therefore:

1. Do not automatically publish full SBOMs to public registries just because an image is public.
2. Classify SBOMs by sensitivity, audience, and disclosure obligations.
3. Protect read/modify/delete permissions, retention, and audit logs.
4. Sign/attest to detect unauthorized modification.
5. Keep secrets out of SBOM metadata and tool arguments.
6. Share appropriately scoped versions with partners/customers per requirements.

### 15.1. Do Not Confuse SBOMs with Provenance

An SBOM states **the declared/detected components**. Provenance states **which builder, inputs, and process produced the artifact**. They complement one another:

~~~text
SBOM:        "This image contains express 4.19.2 and openssl ..."
Provenance:  "This digest was built from commit X by workflow Y,
              builder Z with base image digest ..."
Signature:   "Identity S signed this artifact/attestation."
VEX:         "Vulnerability V has impact status ... with justification ..."
~~~

## 16. Querying SBOMs to Find Affected Images and Workloads

### 16.1. Data Model

An inventory service or registry catalog should link:

| Entity | Linking Key |
|---|---|
| Source repository/revision | Repo + commit |
| Build run | CI workflow + run ID |
| Image release | Registry + index/manifest digest |
| SBOM | SBOM ID/hash + subject digest + platform |
| Vulnerability finding | Advisory/CVE + package PURL/version + subject |
| VEX/exception | Vulnerability + product/digest + justification |
| Deployment | Cluster + namespace + workload + observed digest |
| Owner | Service catalog/team + on-call |

### 16.2. Example Impact Query

When a CVE affects a package PURL:

~~~text
1. Query SBOM index: component.purl = pkg:npm/example-lib@<affected-version>
2. Collect subject image digests and platform manifests.
3. Query registry/release catalog for owners and lifecycle state.
4. Query Kubernetes/runtime inventory for those digests.
5. Group by cluster, namespace, workload, environment and owner.
6. Attach fix availability, VEX status, severity and due date.
~~~

This is pseudocode, not a specific product command. Normalize PURLs/version ranges and check aliases/duplicate packages before aggregating results.

### 16.3. Base Image Change Analysis

If a base image digest is hit by a CVE:

1. Use build provenance/materials to find downstream images that used that base digest.
2. Use SBOMs to verify package/version presence in final runtime images.
3. Locate workloads by digest, including init containers and sidecars.
4. Identify owners, environments, exposure, and deadlines.
5. Rebuild from the patched base and generate new SBOM/provenance/signatures.
6. Verify actual rollouts no longer run the old digest.

**An SBOM alone does not always prove base image lineage** if the build process does not preserve metadata; provenance and dependency/material records are required.

## 17. SBOMs for Kubernetes and Runtime Image Inventory

### 17.1. Image Manifests Are Not SBOMs

In a Pod spec:

~~~yaml
containers:
  - name: app
    image: registry.example.invalid/team/orders-api@sha256:<digest-da-duyet>
initContainers:
  - name: migrate
    image: registry.example.invalid/team/orders-migrate@sha256:<digest-da-duyet>
~~~

This YAML snippet only illustrates **digest pinning**. Kubernetes does not automatically ensure a complete SBOM is bound to an image just because an `image` field exists. Inventory/registry integration or an admission/verification controller is needed to link digests to SBOMs and policies.

### 17.2. Inventory Every Container Image in a Workload

Inventory must account for:

- Main containers.
- `initContainers`.
- Sidecars and service mesh proxies.
- Ephemeral containers added during debugging.
- Jobs, CronJobs, DaemonSets, and older unremoved workloads.
- Node agents, CSI/CNI, or system workloads within governance scope.

Do not scan only image names from Deployments while overlooking pre-existing Pods or actual runtime digests.

### 17.3. Runtime `imageID` May Differ from Spec References

`spec.containers[].image` may use a tag or digest; `status.containerStatuses[].imageID` reported by the runtime follows CRI-dependent formatting. For multi-platform images, index digests and manifest digests differ. When joining with SBOMs, normalize **digest type and platform** rather than performing naive string matching.

### 17.4. Admission Policies Can Require SBOMs

A policy can require:

- Digest-pinned images.
- Valid SBOM attestation matching the subject.
- SBOM issued by an approved builder/tool identity.
- Passing CVE/license policy or valid VEX/exception.
- Confirmed release owner and intended use.

**Admission is only a gate at workload creation/update time** per configuration; it does not automatically rescan running images when new advisories are published. Continuous monitoring and runtime inventory are still required.

## 18. Comparing SBOMs Across Releases

### 18.1. Why Diff SBOMs?

A new image might:

- Introduce an unexpected package.
- Upgrade a dependency to patch a CVE.
- Change the base image or OS release.
- Switch runtime/native library versions.
- Remove unnecessary packages from the final image.
- Pull in a rogue package via dependency confusion or a modified build script.

### 18.2. What Should a Diff Compare?

| Change Type | Example | How to Evaluate |
|---|---|---|
| Added component | New package appears | Is it in lockfile/release notes? |
| Removed component | Package disappears | Does removal break a runtime dependency? |
| Version changed | OpenSSL upgraded | Does it align with a patch/advisory? |
| Supplier changed | Same-name package from another source | Is the publisher/source trusted? |
| Identifier changed | PURL/CPE changed | Real change or normalization difference? |
| Dependency relationship changed | New package pulls many transitive deps | Did attack surface scope change? |
| License changed | Different license expression | Does compliance need to review? |
| Platform-specific difference | arm64 has different packages from amd64 | Evaluate per platform |

Do not assume every change is malicious; correlate with commits, lockfile diffs, provenance, and release tickets. Conversely, **an empty diff does not prove two binaries are identical** if the SBOM tool could not detect the change.

## 19. SBOM Quality: Measuring Coverage and Confidence

### 19.1. Quality Dimensions

| Dimension | Verification Question |
|---|---|
| Completeness | Are OS packages, language deps, native libs, and critical binaries detected? |
| Accuracy | Do versions/identities match actual packages? |
| Specificity | Are PURLs/hashes/suppliers present instead of vague names? |
| Dependency relationships | Is the direct/transitive graph sufficient and reasonable? |
| Freshness | Was the SBOM created for the exact digest/release and timestamp? |
| Provenance | Who/which tool created it, and from which source/materials? |
| Reproducibility | Can outputs be regenerated/reconciled under the same process? |
| Platform scope | Does the SBOM cover index, amd64, arm64, or another platform? |
| Transparency | Are undetectable elements explicitly documented? |

### 19.2. Minimum Component Information

Industry guidance such as NTIA Minimum Elements and SBOM standards emphasize data groups including:

- Supplier (when known).
- Component name.
- Version.
- Other unique identifiers (PURL/CPE or appropriate identifier).
- Dependency relationships.
- Author/creator of the SBOM.
- Creation timestamp.

For container images, add **hashes, package ecosystem, distro release, platform, subject digest, tool/version, and scope** whenever possible.

### 19.3. Coverage Is Not a Single Absolute Number

For example, a dashboard reporting "99% of packages identified" must answer:

- 99% of package manager records, files, bytes, or dependency graph nodes?
- Are static libraries and vendored binaries included in the denominator?
- Are build stages separated from final stages?
- Was every platform analyzed?
- Does the tool support the package format/vendor?

Never report a completeness percentage without defining the measurement method. Clearly record **known unknowns** and who owns verification.

## 20. Handling Incomplete or Untrusted SBOMs

### 20.1. Stripped Package Databases

Some minimal/distroless/scratch images strip package manager databases. This causes DB-reliant scanners to identify fewer packages. Inspect files/binaries, vendor manifests, and build records, and use SBOM generation methods designed for those image types.

### 20.2. Static Binaries and Vendored Dependencies

If a binary is statically built, the final image may have no package manager record for embedded libraries. Use source/build SBOMs, compiler/linker metadata, or binary analysis; never assume "no package record" means "no dependencies".

### 20.3. Dynamically Downloaded Dependencies

Runtime downloads can render a build-time inventory stale the moment a container starts. Controls:

- Download only from allowlisted sources.
- Verify signatures/checksums/digests.
- Record artifact identity and version.
- Inventory components loaded at runtime.
- Restrict uncontrolled dynamic code/plugin fetching and execution.

### 20.4. Vendor-Provided SBOMs

Vendor SBOMs are valuable, particularly for proprietary binaries/components, but verify:

1. Does the subject match the exact image digest/version in use?
2. Are platform and component scopes explicit?
3. Are creation date, format/tool/version, supplier, and contact present?
4. Is there a signature/attestation or trusted distribution channel?
5. Is there an update policy when the vendor rebuilds or discloses CVEs?

If a vendor only supplies a generic product SBOM without binding to a specific digest, document the limitation and perform supplemental assessment.

## 21. Licensing and Compliance via SBOMs

SBOMs can capture declared/concluded licenses, license identifiers/expressions, suppliers, and external references. This supports:

- Finding dependencies whose licenses conflict with distribution policy.
- Identifying packages missing license declarations for review.
- Comparing license changes across dependency upgrades.
- Linking suppliers and upstream references.

**Do not draw legal conclusions solely from a license string in an SBOM.** License detection can be incomplete or inaccurate; policies and qualified reviewers must evaluate terms, exceptions, attribution, and obligations.

### 21.1. Unrecognized Licenses

If an SBOM reports `NOASSERTION`, `NOASSERTION` does not mean the package has no license. It usually indicates the tool or document made no assertion. Flag it for review, check upstream license files and owners, and never replace it with `MIT` or another common license just to pass a gate.

## 22. Governing SBOMs in Registries and Organizations

### 22.1. Where Should SBOMs Be Stored?

| Storage Location | Advantages | Risks/Governance |
|---|---|---|
| OCI artifact/referrer | Stored alongside the image digest, easy registry lookup | Requires registry/tool support and retention policies |
| Release artifact store | Versioned/audited, easy CI integration | Must maintain binding to the digest |
| SBOM inventory service | Fast package→image→owner/workload queries | Requires data synchronization and access control |
| Source repository | Easy to review alongside code | May not reflect final image; SBOM can go stale |
| Public download | Supports customers/partners | May expose internal package structure |

### 22.2. Storage Policies

- Store SBOMs bound to individual release digests; never overwrite a shared `latest.json` and lose history.
- Retain format/spec version, generator version, timestamp, and platform.
- Retain SBOMs/provenance/signatures long enough for investigations and compliance.
- Control who can read, replace, delete, and publish.
- When retiring an image, decide separately on retaining SBOM/evidence.
- If registry garbage collection removes referrers, ensure the inventory archive remains retrievable and integrity-verifiable.

### 22.3. SBOM Ownership

| Role | Responsibilities |
|---|---|
| Developer/application team | Declare dependencies, maintain lockfiles, remediate package findings |
| CI/platform | Generate SBOMs, secure builders, and publish artifacts |
| Product/service owner | Own business-driven remediation prioritization |
| AppSec/DevSecOps | Define policy, triage, and verify quality/coverage |
| Registry/platform security | Protect storage, permissions, and integrity |
| SRE/runtime operator | Maintain inventory of running digests, rollouts/rollbacks |

Do not treat SBOMs as "the scanner team's job". When a CVE arrives, the package fixer is typically the application or base image owner; security assists with triage and coordination.

## 23. Incident Response with SBOMs

### 23.1. Scenario: Zero-Day Advisory

Suppose a new advisory affects a package used in several distro releases. The organization must:

1. Identify exact package identity: PURL/CPE/vendor package and affected range.
2. Query SBOMs by component/version and gather subject digests.
3. Verify SBOMs belong to the exact digests/platforms and remain trustworthy.
4. Use provenance/base lineage to find potentially affected downstream images.
5. Use runtime inventory to locate Pods, Jobs, DaemonSets, namespaces, and clusters.
6. Contact owners; assess exposure/reachability/exploitability and mitigations.
7. Issue VEX if justified as not affected; otherwise mark under investigation with a deadline.
8. Rebuild/patch new images and generate new SBOM/provenance/signatures.
9. Roll out new digests, verify observed `imageID`, and retire old digests per policy.

### 23.2. Evidence to Preserve

| Evidence | Purpose |
|---|---|
| Advisory/CVE snapshot and receipt time | Establishes risk context at response time |
| SBOM files + hash + subject digest | Proves the inventory used for querying |
| Tool/database versions | Explains differences in matching results |
| Provenance/signatures | Verifies artifact origin and integrity |
| Runtime inventory | Identifies where affected digests are running |
| VEX/exceptions/approvals | Records justification behind decisions |
| Patch/rebuild/rollout logs | Proves remediation |

Never edit an old SBOM in place to mark a package "fixed". Preserve the old document as historical evidence; generate a new SBOM for the new digest and link the release/rollout.

## 24. Safe Practice Exercises

Labs use mock images or artifacts authorized for pull/read access. Never push unapproved images to production registries, never use real credentials in commands, and never leak internal SBOMs publicly.

### Lab A — Distinguishing an SBOM from a Vulnerability Scan

A report shows:

~~~text
SBOM:
  pkg:npm/express@4.19.2
  pkg:deb/debian/openssl@3.0.13-1~deb12u1
  pkg:pypi/requests@2.32.3

Scanner:
  CVE-X -> openssl package, severity HIGH
  CVE-Y -> requests package, severity MEDIUM
~~~

**Questions:**

1. Which lines are inventory and which are vulnerability findings?
2. Does the SBOM by itself tell whether CVE-X is exploitable?
3. What information is needed before creating a remediation ticket?

**Answer:** The three PURLs are component inventory; CVE-X/CVE-Y are scanner/advisory matching results. You need affected range, distro/vendor backports, fixed version, exposure, reachability, runtime presence, image digest/platform, owner, and deadline. An SBOM does not determine exploitability on its own.

### Lab B — Reading a PURL

Analyze:

~~~text
pkg:npm/express@4.19.2
pkg:pypi/requests@2.32.3
pkg:deb/debian/openssl@3.0.13-1~deb12u1?distro=debian-12
~~~

**Task:** Identify the package ecosystem, name, version, and qualifier; explain why searching for the bare string `openssl` in an SBOM can cause confusion.

**Hint:** PURL differentiates packages by type/ecosystem, namespace/name/version, and qualifiers. A similarly named package in another distro or ecosystem does not automatically share the same code or patch status.

### Lab C — Source SBOM vs. Final Image SBOM

A project has:

~~~text
package.json:
  express (runtime)
  jest (test)

Final image:
  Node.js runtime
  express
  native OpenSSL library
  CA certificates
~~~

**Question:** Why can a source lockfile SBOM contain `jest` while the final image does not? Why can the final image still contain native packages not listed in the lockfile?

**Answer:** Test dependencies may exist only in the build/test stage; OS/runtime/native packages come from the base image or binary libraries. Separate SBOMs are needed for source and final image scopes; one cannot substitute for the other.

### Lab D — Multi-Stage and Platform Coverage

A release has an OCI index with amd64 and arm64 manifests. The build stage includes a compiler, while the final stage copies only the binary.

**Tasks:**

1. State which SBOMs are needed for the final runtime.
2. When is a separate SBOM needed for the builder?
3. Why does an SBOM generated on amd64 not automatically represent arm64?
4. How should digests, index, manifests, and platforms be stored?

**Answer:** Final image SBOMs for each published platform; a builder SBOM is useful for build environment risks. Packages/ABIs/OS files can vary by architecture. Bind each SBOM to its subject digest/platform; if aggregating at the index level, clearly document coverage.

### Lab E — Generating an SBOM from a Lab Image

With Syft installed and a readable lab image:

~~~bash
syft registry.example.invalid/team/orders-api@sha256:<digest-lab> \
  -o cyclonedx-json=orders-api.cdx.json
syft registry.example.invalid/team/orders-api@sha256:<digest-lab> \
  -o spdx-json=orders-api.spdx.json
~~~

**Tasks:**

1. Record Syft version, timestamp, image digest, and platform.
2. Inspect the root component and at least 5 components if present.
3. Find components missing version/PURL/hash.
4. Determine whether the tool detected OS packages, language dependencies, and native libraries.
5. Document coverage gaps without fabricating versions for unrecognized components.

Never run against images of unknown origin using broad registry credentials.

### Lab F — Scanning an SBOM and Handling False Positives

With Grype or a compatible scanner:

~~~bash
grype sbom:./orders-api.cdx.json
~~~

Check CLI syntax for the supported scanner/format version; some versions or tools require different input naming/formatting.

A finding flags a package version as affected, while the distro vendor states a fix was backported. **Task:** Locate the vendor advisory, verify the package release revision and hashes/materials, and record an evidence-backed conclusion. If evidence is insufficient, keep the status under investigation instead of closing the finding.

### Lab G — Designing a Release Gate

Write a hypothetical policy:

~~~yaml
# Pseudocode, not an applicable admission API.
sbomPolicy:
  required: true
  formats:
    - SPDX
    - CycloneDX
  subjectMustMatchImageDigest: true
  platformCoverageRequired: true
  provenanceRequired: true
  signatureIdentity: approved-release-builder
  blockIf:
    - sbom-missing
    - invalid-schema
    - subject-mismatch
    - unreviewed-critical-finding
    - image-quarantined
~~~

**Questions:** Which conditions require exceptions? Who approves them? When do exceptions expire? Why is checking only `sbomPolicy.required: true` insufficient?

**Answer:** You must verify format/version/schema, subject digest/platform, signer, coverage, vulnerability data freshness, owner, and runtime scope. Exceptions must bind to a digest, rationale, evidence, owner, deadline, and review.

### Lab H — Incident: Finding All Affected Images

A CVE affects package PURL `pkg:npm/example-lib@1.2.3`. Outline the query steps:

1. Find SBOM components matching the package and version range.
2. Collect image index/manifest digests, platforms, and releases.
3. Check SBOM/image signatures and provenance.
4. Find base materials and potentially affected downstream images.
5. Locate Pods/Jobs/DaemonSets/sidecars running those digests.
6. Contact owners and determine exposure.
7. Rebuild, generate new SBOMs, scan, and verify rollout.

**Output:** A table of image/digest/platform/workload/owner/status with data timestamps and known gaps.

### Lab I — SBOM Diff Between Two Releases

Release A:

~~~text
express 4.18.x
openssl 3.0.x
ca-certificates package version A
~~~

Release B:

~~~text
express 4.19.x
openssl 3.0.y
ca-certificates package version B
new-library 1.0.0
~~~

**Task:** Classify added/removed/version-changed components; identify the dependency graph and commits/lockfiles explaining each change. Assess whether the new package is necessary, check licenses and CVEs, and verify the new SBOM binds to the new digest.

### Lab J — Evaluating a Vendor SBOM

A vendor delivers an SBOM file containing a product name, but no image digest, timestamp, tool version, or platform.

**Question:** Can it be used immediately as SBOM evidence for a production image? What additional information must be requested?

**Hint:** You cannot confirm it describes the specific artifact. Request version/digest/subject/platform, component scope, supplier, format/spec version, timestamp, provenance/signature or trusted delivery channel, coverage, and advisory update process.

## 25. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Having an SBOM means the image is safe." | An SBOM is an inventory, not a security certification. |
| "An SBOM is a CVE scan." | Scanners match inventory against advisories and assess risk. |
| "A Dockerfile is enough to build an SBOM." | Final images can contain OS/native/runtime components not deducible from a Dockerfile. |
| "A lockfile describes the entire image." | A lockfile typically describes only one ecosystem/dependency scope. |
| "A source SBOM can replace a final image SBOM." | The two have different scopes; final images need their own inventory. |
| "A final image SBOM includes builder-stage compilers." | Multi-stage builds may strip compilers from the final image; builder inventory is a separate scope. |
| "If a package isn't in the SBOM, it doesn't exist." | Tools can miss static/vendored/dynamic components. |
| "One amd64 SBOM covers arm64." | Platform manifests can have different component sets. |
| "Same tag means the SBOM is still valid." | SBOMs require an immutable subject digest. |
| "The SBOM's digest is the image's digest." | The two artifacts have separate digests; the SBOM must reference the image digest as subject. |
| "A signature guarantees the SBOM is complete." | Signatures protect integrity/identity, not coverage. |
| "PURL and CPE are the same." | They are two identifier systems with different purposes and structures. |
| "Every CVE match is exploitable." | Affected range, backports, reachability, exposure, and VEX evidence are needed. |
| "Not using a package means `not_affected`." | Evidence of code-path/feature/build scope is required. |
| "An SBOM can be edited to mark a package patched." | Keep old SBOMs intact; rebuild and generate a new SBOM for the new digest. |
| "A base image SBOM automatically describes downstream images." | Final images may add/remove/modify packages; separate SBOMs and provenance are needed. |
| "No package manager database means no packages." | Static/native/binary dependencies can still be present. |
| "Public SBOMs aren't sensitive." | They can disclose internal packages, versions, and attack surfaces. |
| "Admission already checked the SBOM, so no rescan is needed." | CVEs/advisories evolve post-deploy; continuous monitoring is needed. |
| "One SBOM tool suffices for every image type." | Tool coverage varies; measure and document known gaps. |

## 26. Container Image SBOM Acceptance Checklist

- [ ] The SBOM has an explicit format and spec version (SPDX/CycloneDX per policy).
- [ ] The subject is identified by image index/manifest digest, not just a tag.
- [ ] Platform/architecture scope is recorded; multi-platform images have corresponding coverage.
- [ ] The final runtime image is analyzed separately from source/build/builder scopes.
- [ ] OS packages, language dependencies, native libraries, and critical binaries are inventoried per tool capability.
- [ ] Components include name/version, supplier when known, appropriate PURL/CPE, and hash when available.
- [ ] The dependency graph describes direct/transitive relationships within supported scope.
- [ ] The SBOM includes timestamp, author/tool/version, serial/unique ID, and source references.
- [ ] Schema is validated; downstream parsers read it cleanly without malformed fields.
- [ ] Known gaps such as static linking, vendored/dynamic downloads, and stripped package DBs are explicitly recorded.
- [ ] The SBOM binds to the exact digest via attestation, OCI referrer, or integrity-protected release catalog.
- [ ] Signatures/signer identities are verified against trust policy; SBOMs cannot be altered out-of-band.
- [ ] Vulnerability scanners use appropriate advisory databases, with timestamp/tool version recorded in results.
- [ ] Findings are triaged by affected range, vendor backports, exploitability, reachability, exposure, and runtime presence.
- [ ] VEX/exceptions include subject, vulnerability, status, justification, evidence, owner, and expiry.
- [ ] License findings have a review workflow and responsible owner.
- [ ] CI gates verify SBOM presence, schema, subject digest, platform, coverage, and risk policy.
- [ ] Registry/release storage enforces read/modify/delete permissions and retention.
- [ ] Runtime inventory links image digests to Pods/Jobs/DaemonSets/init/sidecars/clusters.
- [ ] SBOMs are regenerated and signed/attested for every new digest/release.
- [ ] Incident runbooks support package→image→workload→owner queries and remediation verification.
- [ ] SBOMs are sensitivity-classified; internal information is not exposed publicly without authorization.
- [ ] Coverage measurement has a defined methodology rather than an undefined percentage.

## 27. Summary

**An SBOM is a structured software component inventory tied to a specific scope and artifact.** In container security, it tells engineering teams which packages, libraries, and dependencies a final image contains; aids in locating images hit by new CVEs, governing licenses, tracking base images, comparing releases, and scoping incident response.

For an SBOM to deliver real value:

- **Define scope:** source, build environment, final image, platform manifest, or runtime inventory.
- **Identify components accurately:** name/version, PURL/CPE, hashes, and dependency graphs.
- **Bind to exact digests:** index/manifest, platform, release, and timestamp.
- **Combine evidence:** vulnerability scans, VEX, provenance, signatures, and deployment inventory.
- **Verify quality:** coverage, accuracy, freshness, schema, and known gaps.
- **Operate across the lifecycle:** regenerate for new digests, refresh advisories, govern exceptions, and retain evidence.

In **DEVSECOPS_CONTAINER_SECURITY**, SBOMs transform image scanning from a one-off build check into a **component-level querying and risk governance capability across the entire container lifecycle**. Still, an SBOM is only as strong as its binding to the exact artifact, the trustworthiness of its generation process, and its integration with security decisions and running workloads.

## Official References

1. [SPDX Specification](https://spdx.github.io/spdx-spec/): structure of SPDX documents, packages, files, relationships, and license data.
2. [SPDX Project](https://spdx.dev/): SBOM standard and tool ecosystem.
3. [CycloneDX Specification](https://cyclonedx.org/specification/overview/): structure of BOMs, components, dependencies, vulnerabilities, and schema versions.
4. [OWASP CycloneDX](https://cyclonedx.org/): BOM tooling and guidance.
5. [NTIA — The Minimum Elements for a Software Bill of Materials](https://www.ntia.gov/report/2021/minimum-elements-software-bill-materials-sbom): recommended minimum data fields for an SBOM.
6. [Package URL (PURL) Specification](https://github.com/package-url/purl-spec): ecosystem-based package identification.
7. [CPE Specification](https://csrc.nist.gov/projects/security-content-automation-protocol/specifications/cpe): software/product naming.
8. [Syft](https://github.com/anchore/syft): generating SBOMs from container images and filesystems.
9. [Grype](https://github.com/anchore/grype): vulnerability scanner for images and SBOMs.
10. [Trivy](https://trivy.dev/): scanner for container images, filesystems, and SBOMs.
11. [Docker Build attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance attestations in BuildKit.
12. [OCI Image Specification](https://github.com/opencontainers/image-spec): manifests, indexes, image configurations, and digests.
13. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): registry distribution and artifact association.
14. [CISA — Vulnerability Exploitability eXchange (VEX)](https://www.cisa.gov/resources-tools/resources/minimum-requirements-vulnerability-exploitability-exchange-vex): VEX guidance and impact status metadata.
15. [SLSA](https://slsa.dev/): build provenance and supply-chain integrity.
16. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): securing container images, registries, runtimes, and hosts.

> **Application Note:** Schemas/versions for SPDX, CycloneDX, PURL/CPE, SBOM generators, scanner/advisory feeds, BuildKit attestations, and OCI referrers evolve by tool and version. Package/version/digest examples in this lesson are illustrative data. Before enforcing as a release gate, validate schemas, verify per-platform outputs, check subjects/signatures, document coverage gaps, and test queries from SBOMs through to actual workloads.
