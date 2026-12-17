# SPDX, CycloneDX Formats, and Data Interoperability

## Learning Objectives and Context

Within the **Component Inventory** chapter of the `DEVSECOPS_CONTAINER_SECURITY` module, this lesson introduces two widely adopted standard families for generating and exchanging **Software Bill of Materials (SBOM)** data: **SPDX** (*Software Package Data Exchange*) and **CycloneDX**. An SBOM describes the software components that constitute a specific artifact, such as a container image, along with identifiers, versions, dependency relationships, licenses, and creation metadata. The real-world challenge does not stop at exporting a JSON file: recipients must **parse the exact format version, verify the exact image digest, understand the inventory scope, reconstruct dependency relationships, and recognize information lost during conversion**.

This is a key link in the end-to-end journey of **image design and building → component inventory → vulnerability scanning, SBOM, and provenance → registry protection → Linux privilege restriction and secrets → Pod/Kubernetes policies → runtime monitoring and incident response**. A solid SBOM helps answer *"Which version of a library or OS package is present in the running image digest?"* and *"When an advisory arrives, which images/Pods need review?"*. However, it does not on its own prove an image is secure, that a dependency is used at runtime, or that a CVE is exploitable.

After completing this lesson, learners can:

1. Distinguish **SBOM, inventory, vulnerability report, VEX, provenance, and artifact signature**; identify the artifact/subject being described.
2. Read **SPDX 2.3 JSON** and **CycloneDX 1.6 JSON** structures from examples with software components and dependency graphs; recognize newer versions like **SPDX 3.x** and **CycloneDX 1.7** without mixing schemas.
3. Use **SPDXID, `bom-ref`, PURL, CPE, version, checksum, and OCI digest** in their proper roles; understand how internal SBOM element IDs differ from external software/package identifiers.
4. Compare metadata, `DESCRIBES`/`DEPENDS_ON` relationships, licensing, provenance, services/vulnerabilities/compositions, and coverage across both families.
5. Assess **information loss during format conversion**, handle semantic differences, schema versions, and extension fields.
6. Design a workflow for **generating → validating → reconciling → publishing → signing/binding to image digest → ingesting into scanner/SBOM platforms** for Docker/Kubernetes/CI.
7. Complete a hands-on lab inventorying images across architectures, reconciling records, checking dependencies and licenses, and handling components missed by scanners.

> **Key Takeaway:** **Having an `sbom.json` file is not enough for trustworthy data exchange.** You must establish *the format and version*, *the image digest/architecture described*, *who/what generated the data*, *which components and relationships were observed*, *which fields remain unknown*, and *what evidence proves the file belongs with the artifact*. An SBOM is a **declaration at a specific point in time and scope**, not a "zero-vulnerability" certificate.

## 1. The Component Data Exchange Problem in Container Supply Chains

### 1.1. One Image, Many Consumers

Suppose CI builds `registry.example.com/finance/invoice-api` from a Linux base image, adding Python runtime and packages from `requirements.lock`. The following stakeholders need the same underlying data for different purposes:

| Consumer | Primary Question | Useful SBOM Fields |
| --- | --- | --- |
| **Developer/AppSec** | Which direct/transitive libraries are packaged? | Name, version, ecosystem, PURL, dependency graph, scan source |
| **SRE/Platform** | Which workloads/namespaces use an affected artifact? | OCI image digest, architecture, workload deployment reference |
| **Vulnerability management** | Which component/version does a new advisory affect? | PURL/CPE, package origin, qualifiers, checksum, and supplemental analysis status |
| **License/compliance** | Which licenses require review? | Declared/concluded licenses, SPDX license expression, copyright notice |
| **Registry/release** | Does the BOM accompany the exact released image? | Image subject digest, generator, timestamp, signature/attestation link |
| **Incident response** | Need to locate all workloads containing an affected package? | Component identity, asset mapping, SBOM snapshot/version, change history |
| **Partner/SBOM consumer** | Can we parse/import supplier-provided data accurately? | Format/schema version, mapping contract, identifier quality, completeness |

Each stakeholder may use different tools. One tool outputs SPDX, another ingests only CycloneDX, and a third system requires PURLs and graphs. Therefore, **interoperability** means exchanging information **without corrupting or silently dropping essential attributes**, not merely renaming `.spdx.json` to `.cdx.json`.

### 1.2. What an SBOM Actually Describes (*Subject*)

An SBOM can describe a **source repository**, **build artifact**, **container image**, **multi-architecture image index**, **runtime filesystem snapshot**, or **deployed service**. These are not identical:

- An SBOM from `requirements.lock` may capture **intended** dependencies while omitting base/OS packages, vendored files, or manually installed binaries.
- An SBOM from the **final image** may observe packages/files inside image layers, yet not necessarily know why a package is present or which libraries are dynamically loaded at runtime.
- An SBOM collected from a **running Pod** may reflect volumes/binaries added at runtime, but depends on scanner permissions/capabilities and **is not synonymous** with registry image metadata.
- A **multi-architecture image index** points to multiple platform-specific manifests; a `linux/amd64` image may differ from `linux/arm64` in packages, versions, binaries, and native libraries. Clarify whether the SBOM covers the index level, platform image level, or both.

Always record **subject + digest + platform + build context/scope + timestamp** so results are never misapplied to the wrong image. **Tags are mutable labels**; `image:latest` is insufficient evidence to bind an SBOM to running Pods.

### 1.3. Distinguishing Related Artifacts

| Artifact | Contents | Does Not Prove on Its Own |
| --- | --- | --- |
| **SBOM** | Components, identifiers, dependencies, metadata, and certain supplemental attributes | Zero CVEs, authentic publisher signature, non-exploitability |
| **Vulnerability scan report** | Point-in-time findings/threat intelligence mapping CVEs/GHSAs to components | Full inventory or runtime exploitability |
| **VEX** (*Vulnerability Exploitability eXchange*) | Assertion of impact/exploitability status with rationale and scope | Absence of a CVE in an SBOM does not prove non-impact |
| **SLSA/in-toto provenance/attestation** | Build info, builder, inputs, subject, and supply-chain evidence per type | Internal components if no corresponding SBOM exists |
| **Image/SBOM signature** | Integrity/signer-identity evidence per trust policy | Complete/accurate contents or absence of malicious packages |
| **Registry/cluster inventory** | Stored artifacts and running deployments | Full transitive dependency graph inside the image |

An SBOM may carry certain vulnerability/VEX metadata depending on specification and profile, but **does not turn every SBOM into a vulnerability verdict**. When exchanging data, clarify whether the consumer expects a **pure inventory SBOM** or an **SBOM paired with extended security reports**.

```mermaid
flowchart LR
    CODE[Source + lockfiles] --> BUILD[CI builder]
    BASE[Base image digest] --> BUILD
    BUILD --> IMG[Final OCI image digest]
    IMG --> SCAN[SBOM scanner/generator]
    SCAN --> SPDX[SPDX JSON]
    SCAN --> CDX[CycloneDX JSON]
    SPDX --> VALID[Schema + semantic + subject validation]
    CDX --> VALID
    VALID --> SIGN[Attestation/signature + OCI subject binding]
    SIGN --> REG[Registry / artifact repository]
    REG --> VM[Vulnerability + license + dependency consumers]
    REG --> K8S[Pod deployment mapping by digest]
    K8S --> IR[Monitoring / advisory / incident response]
```

A generator may emit both formats directly or via a conversion step. **The two outputs are not equivalent by default**, because generators, schema versions, and mapping logic can differ. Reconciling data must rely on **the same image digest and the same coverage criteria**, rather than comparing JSON line counts.

## 2. Overview of SPDX and CycloneDX: Two Standards, Multiple Versions

### 2.1. What Does SPDX Focus On?

**SPDX** is an open standard for representing package/software information, licenses, copyrights, relationships, provenance, and supply-chain data. In long-established deployments, **SPDX 2.3** is typically exported as **JSON, YAML, Tag/Value, and version-supported serializations**. SPDX **3.x** expands into a model featuring new **profiles and objects/relationships**; SPDX 3.x models/serializations cannot be treated as identical in schema to SPDX 2.3 JSON merely because both files end in `.json`.

For basic container SBOMs, learners should recognize in SPDX 2.3: `spdxVersion`, `dataLicense`, `SPDXID`, `name`, `documentNamespace`, `creationInfo`, `packages`, `files`, `relationships`, `externalRefs`, `licenseDeclared`, and `licenseConcluded`.

### 2.2. What Does CycloneDX Focus On?

**CycloneDX** is a Bill of Materials format family capable of representing **software components, dependency graphs, services, vulnerability/VEX-related data, compositions, metadata**, and various supply-chain data depending on version. A CycloneDX JSON file carries explicit `bomFormat: "CycloneDX"` and `specVersion`. In this document, structural examples are pinned to **CycloneDX 1.6 JSON** for compatibility with widely deployed toolchains; verify behavior explicitly when exporting/importing newer versions such as **CycloneDX 1.7**.

According to the CycloneDX specification site at the time of writing, **1.7** is the current release (published 2025-10-21). Avoid assuming a tool supports every 1.7 field simply because it parses CycloneDX 1.6. Version compatibility must be verified across the exact generator, validator, importer, and downstream systems.

### 2.3. Quick Comparison Table

| Dimension | SPDX 2.3 / SPDX 3.x Family | CycloneDX 1.6 / 1.7 | Meaning During Exchange |
| --- | --- | --- | --- |
| **Format and version** | SPDX 2.3 JSON uses `spdxVersion`; SPDX 3.x has a different data model/serializations | `bomFormat`, `specVersion` in JSON; per-version schemas | Never rename files to change version or format |
| **Internal element IDs** | Document-unique `SPDXID`, paired with document namespace | BOM-unique `bom-ref`, with BOM `serialNumber` when declared | ID mapping must preserve all references |
| **Package/component** | `packages`, `files`, snippets, relationships | `metadata.component`, `components`, `services`, `dependencies` | Identify root object and which packages belong to the image |
| **Graph** | `relationships` such as `DESCRIBES`, `DEPENDS_ON`, `CONTAINS` | `dependencies` using `ref`/`dependsOn` and a distinct compositions model | Never drop direct/transitive edges |
| **Licenses** | `licenseDeclared`, `licenseConcluded`, SPDX license expressions | `licenses` with SPDX IDs/expressions and version-dependent details | Distinguish declared, concluded, and unknown |
| **External identifiers** | `externalRefs` such as PURL/CPE | `purl`, `cpe`, component references/properties | Match ecosystem/namespace/version/qualifiers |
| **Vulnerabilities/VEX** | Depends on version/profiles/accompanying artifacts | Has version-dependent objects/capabilities for vulnerabilities/VEX | Do not assume 1:1 mapping for every security attribute |
| **Common strengths** | Exchanging metadata, licensing, relationships, and provenance in SPDX ecosystems | Focused on BOMs, components/dependencies, security/SaaSBOM, and related data | Choose by consumer requirement, not tool name |

**Do not treat this table as an absolute capability matrix:** SPDX 3.x or CycloneDX 1.7 introduces fields/subsystems absent or modeled differently in older examples. A connector accepting only a subset of fields can drop data even when both formats theoretically support representing it.

### 2.4. Version Support Must Be Locked as a Contract

A producer sending `CycloneDX 1.7 JSON` to an importer supporting only 1.5 may be rejected, or worse: the importer parses the component list while **silently dropping extended fields**. Likewise, an SPDX 2.3 parser cannot read an SPDX 3.x JSON-LD model simply by renaming root keys.

Exchange partners must agree on: **format + schema version + serialization + supported fields/profiles + unknown-field policy + validation method + acceptable loss threshold + error reporting**. If a consumer requires license expressions, component PURLs, dependency graphs, and image digests, a conversion that drops the graph is unacceptable even if the JSON validates syntactically.

## 3. Identifiers: Which Component, From Where, Which Version?

### 3.1. A Package Name Is Not Sufficient Identification

A bare name like `requests`, `openssl`, `libssl`, `node`, `python`, or `log4j` **is insufficient** to identify which package exists. You need **ecosystem, package namespace, version, distribution/repository, architecture, and source** as applicable. Tools matching CVEs solely by name string can produce false positives or miss distribution backport patches.

| Field/Concept | Illustrative Example | Usage | Limitations |
| --- | --- | --- | --- |
| **Name** | `example-core` | Human-readable name | Collides across registries/ecosystems |
| **Version** | `1.2.3` | Narrows version | May lack distro revision/epoch/build metadata |
| **PURL** (*Package URL*) | `pkg:pypi/example-core@1.2.3` | Structured ecosystem/package/version ID | Not proof the package was actually installed; qualifiers may matter |
| **CPE** | CPE 2.3 URI from a trusted source | Aids product/vulnerability lookup via CPE | Mismatches if distro packages are mapped naively to upstream products |
| **Checksum** | SHA-256 of a specific blob | Verifies bytes of the hashed artifact/file | Package archive hash differs from image manifest or layer hash |
| **OCI image digest** | `sha256:<64-hex-digits>` of an OCI manifest | Content-addressed immutable pin for an image artifact | Does not enumerate packages inside without scanning; index digest differs from manifest digest |
| **SBOM element ID** | `SPDXRef-Package-A` or `pkg:pypi/example-core@1.2.3` used as `bom-ref` | Links relationships **within one document** | Internal ID is not a global identifier across all SBOMs |

**Do not swap checksums:** package archive checksum, `/usr/bin/app` file checksum, OCI layer digest, image manifest digest, and the digest of the SBOM itself hash **different byte streams**. An application can install the same package version in different ways; a differing checksum does not automatically imply malware, but you must know which artifact was hashed.

### 3.2. PURL Carries Ecosystem Semantics

General PURL syntax:

```text
pkg:<type>/<namespace>/<name>@<version>?<qualifiers>#<subpath>
```

Namespace, version, qualifiers, and subpath may be **optional or required depending on type**. Below are **hypothetical identifiers**; they do not assert real or scanned packages:

```text
pkg:pypi/example-core@1.2.3
pkg:npm/%40example/utils@4.5.6
pkg:maven/org.example/demo-core@2.0.0
pkg:deb/debian/example-package@1.2.3-1?arch=amd64&distro=debian-12
```

`%40` is percent-encoding for `@` in npm namespaces. Debian/Alpine/RPM packages may require **qualifiers** like distro, arch, or epoch to avoid mis-matching advisories; **do not invent ad-hoc OS PURL patterns**—use PURL libraries/specs and generators that understand the package ecosystem. Version/qualifier/namespace normalization must follow type-specific rules; never compare two PURLs simply by lowercasing the whole string or stripping qualifiers.

### 3.3. CPE Is Useful When Mappings Are Verified

**CPE** typically identifies **product/platform names** for vulnerability intelligence, whereas PURL identifies **packages within an ecosystem**. An upstream OpenSSL or Nginx CPE may not directly substitute for a distro-backported `openssl` package. When scanners use CPE to query CVEs, inspect **source, version normalization, and distro advisories**; do not blindly assign `affected=true` just because the upstream version appears lower than a public patched version.

If a generator **does not know the CPE**, leave it empty/unknown per schema rather than fabricating one. A fabricated wrong CPE can be worse than a missing CPE because it causes consumers to match wrong vulnerabilities. For custom internal apps, `pkg:generic/...` PURLs may assist identification where appropriate, but **subject digest/provenance and release identity** remain essential.

### 3.4. `SPDXID` and `bom-ref` Are Relationship Keys

- **SPDX 2.3:** every element has a document-scoped `SPDXID`, e.g., `SPDXRef-DOCUMENT`, `SPDXRef-Package-App`, `SPDXRef-Package-ExampleCore`. `documentNamespace` distinguishes documents; relationships use `spdxElementId` and `relatedSpdxElement` for references.
- **CycloneDX:** every component/service can have a BOM-unique `bom-ref`. `dependencies[].ref` and `dependsOn[]` reference these IDs. You may **use a PURL as `bom-ref`**, though it is optional and a single PURL does not always distinguish two instances of the same package; use distinct refs when needed.

During conversion, **maintain a 1:1 ID mapping table per graph occurrence**. Two components sharing `name/version` but differing in distro/qualifiers or belonging to two subprojects **should not be merged** if doing so loses information. Duplicate, dangling, or misdirected refs render a schema-valid file **semantically wrong**.

### 3.5. Root Component and Dependency Closure

A container SBOM must clearly identify **the root artifact being described**:

- SPDX 2.3 can use a `DESCRIBES` relationship from the document to the package/application subject and `DEPENDS_ON`/`CONTAINS` for component relations.
- CycloneDX typically declares `metadata.component` as the root component (when applicable) and `dependencies` keyed by the root and component `bom-ref`s.

However, **presence does not equal reachable dependency**: a package inside an image might be an admin tool never invoked by the app, or a library dynamically loaded by a plugin. The dependency graph also depends on the generator's evidence depth. Use `CONTAINS` for containment/membership and `DEPENDS_ON` when dependency evidence exists; do not turn **co-installation in the same image** into *direct application invocation* without verification.

## 4. Reading a Minimal SPDX 2.3 JSON SBOM

### 4.1. Example Context and What Not to Infer

Suppose the `invoice-api` team exports an inventory for application package `invoice-api 1.4.2` and a hypothetical dependency `example-core 1.2.3`. The data below is **not from a real image** and **contains no verified digests or licenses**. The goal is to learn the **SPDX 2.3 shape** and edges, not to use this sample as a release SBOM.

```json
{
  "spdxVersion": "SPDX-2.3",
  "dataLicense": "CC0-1.0",
  "SPDXID": "SPDXRef-DOCUMENT",
  "name": "invoice-api-demo-sbom",
  "documentNamespace": "https://example.com/spdxdocs/invoice-api-demo-1-4-2-0001",
  "creationInfo": {
    "creators": ["Tool: demo-sbom-generator-1.0"],
    "created": "2026-12-14T04:00:00Z"
  },
  "packages": [
    {
      "SPDXID": "SPDXRef-Package-InvoiceAPI",
      "name": "invoice-api",
      "versionInfo": "1.4.2",
      "downloadLocation": "NOASSERTION",
      "filesAnalyzed": false,
      "licenseDeclared": "NOASSERTION",
      "licenseConcluded": "NOASSERTION",
      "copyrightText": "NOASSERTION"
    },
    {
      "SPDXID": "SPDXRef-Package-ExampleCore",
      "name": "example-core",
      "versionInfo": "1.2.3",
      "downloadLocation": "NOASSERTION",
      "filesAnalyzed": false,
      "licenseDeclared": "NOASSERTION",
      "licenseConcluded": "NOASSERTION",
      "copyrightText": "NOASSERTION",
      "externalRefs": [
        {
          "referenceCategory": "PACKAGE-MANAGER",
          "referenceType": "purl",
          "referenceLocator": "pkg:pypi/example-core@1.2.3"
        }
      ]
    }
  ],
  "relationships": [
    {
      "spdxElementId": "SPDXRef-DOCUMENT",
      "relatedSpdxElement": "SPDXRef-Package-InvoiceAPI",
      "relationshipType": "DESCRIBES"
    },
    {
      "spdxElementId": "SPDXRef-Package-InvoiceAPI",
      "relatedSpdxElement": "SPDXRef-Package-ExampleCore",
      "relationshipType": "DEPENDS_ON"
    }
  ]
}
```

**Explanation of key fields:**

| Field | Meaning in Example | What Must Be Clarified in Real Builds |
| --- | --- | --- |
| `spdxVersion` | Distinguishes SPDX 2.3 schema | Do not ingest with an SPDX 3.x parser as identical structure |
| `dataLicense` | License of the **SPDX document data**, e.g. `CC0-1.0` | **Not** the license of the app or all packages |
| Document `SPDXID` | Internal ID of the document | Unique per document and used in relationships |
| `documentNamespace` | Namespace URI identifying the document | Unique and stable per release policy; avoid placeholder URLs in releases |
| `creationInfo` | Creating tool/timestamp | Tool version, scan source, timestamp tied to build |
| `packages[]` | Inventoried components | Complete name/version, origin, supplier, checksums, licenses where known |
| `filesAnalyzed: false` | Does not assert file-level inventory inside the package | Do not infer every file/layer was scanned |
| `externalRefs[].purl` | PURL identifying the package | Must match actual ecosystem/package and version |
| `relationships` | Document **describes** app; app **depends on** package | Verify type/direction and absence of dangling refs |

### 4.2. `NOASSERTION`, `NONE`, and Missing Data

SPDX defines **`NOASSERTION`** when the creator makes no assertion, and **`NONE`** when confirming no value/entity exists under that field's semantics. Do not equate them:

- `licenseDeclared: "NOASSERTION"` **does not mean** the package is closed-source, unlicensed, or "approved for use".
- `licenseDeclared: "NONE"` must follow the field's exact definition and evidence; do not write `NONE` simply because a generator failed to locate a `LICENSE` file.
- Missing `versionInfo` due to detection failure **differs** from version `0` or `latest`.

**Trustworthy data exchange relies on accurately representing uncertainty**, not filling in fabricated values to satisfy dashboards. If a generator cannot determine a license, store provenance/evidence and triage rather than defaulting every dependency to `MIT`.

### 4.3. File Inventory and Checksums Have Specific Conditions

The example uses `filesAnalyzed: false` and therefore **omits package file entries and verification codes**. When a package is genuinely analyzed at the file level and `filesAnalyzed: true`, SPDX rules for file entries, package verification codes/checksums, and relationships apply. Adding a `packageVerificationCode` without proper file analysis is **semantically invalid** even if a JSON parser checks only data types.

For OCI images, when setting a checksum on an image/package, clarify **which object is hashed**: OCI manifest bytes, tar archive, exported image file, or a package blob. Do not copy a registry manifest digest into `PackageChecksum` without verifying the represented package is that exact blob. A syntactically valid 64-hex-character checksum **does not prove** it hashes the right object.

### 4.4. SPDX 2.3 Is Not SPDX 3.0

In SPDX 3.x, the data model consists of **objects/relationships and profiles** under the new specification structure, with serializations such as JSON-LD. You cannot take `packages[]` from SPDX 2.3 and merely change `spdxVersion` to `SPDX-3.0` to produce an SBOM 3.0. Real conversion requires a **converter understanding both data models** and a validator for **the exact target version**, reporting any dropped or unmapped fields/relationships.

## 5. Reading a CycloneDX 1.6 JSON SBOM with the Same Example

### 5.1. Representing Application, Component, and Graph

The example below represents the same assumption—**`invoice-api 1.4.2` depends on `example-core 1.2.3`**—in CycloneDX **1.6 JSON**. This is **synthetic data for learning syntax**, not a real image scan result, and carries no verified checksums or licenses.

```json
{
  "bomFormat": "CycloneDX",
  "specVersion": "1.6",
  "serialNumber": "urn:uuid:3e671687-395b-41f5-a30f-a58921a69b79",
  "version": 1,
  "metadata": {
    "timestamp": "2026-12-14T04:00:00Z",
    "component": {
      "type": "application",
      "bom-ref": "app:invoice-api@1.4.2",
      "name": "invoice-api",
      "version": "1.4.2"
    }
  },
  "components": [
    {
      "type": "library",
      "bom-ref": "pkg:pypi/example-core@1.2.3",
      "name": "example-core",
      "version": "1.2.3",
      "purl": "pkg:pypi/example-core@1.2.3"
    }
  ],
  "dependencies": [
    {
      "ref": "app:invoice-api@1.4.2",
      "dependsOn": ["pkg:pypi/example-core@1.2.3"]
    }
  ]
}
```

| Field | Purpose | What to Verify in Real Use |
| --- | --- | --- |
| `bomFormat` | Identifies CycloneDX | Must equal `CycloneDX`; a `.json` extension alone is insufficient |
| `specVersion` | Pins 1.6 model/schema | Generator/importer use compatible schema versions |
| `serialNumber` | URN UUID BOM identity when present | Each emitted BOM should have an ID per policy; distinct from component digests |
| BOM-level `version` | **Revision of the BOM** | **Not** the software version of `invoice-api` |
| `metadata.timestamp` | Creation time | Compare against build, scan, and publish timestamps |
| `metadata.component` | Root product/application described | Must map to the exact subject/container artifact, not an unpinned tag |
| `components[]` | List of components | Type/name/version, PURL/CPE/hashes/licenses backed by evidence |
| `bom-ref` | Internal component reference key | Unique within the BOM, non-dangling, preserved across conversions |
| `dependencies[].ref` | Subject of a dependency edge | Ref must point to a valid root/component/service |
| `dependencies[].dependsOn` | List of recorded direct dependencies | Is completeness guaranteed or only the subset detected by the generator? |

**Note:** `app:invoice-api@1.4.2` is solely an **internal `bom-ref`**, not a PURL since it does not begin with `pkg:`. Using a PURL as a `bom-ref` is permitted, but verify **per-occurrence uniqueness**. If two package instances share a PURL yet belong to distinct variants that the graph must separate, assign distinct `bom-ref` values while keeping the accurate external PURL.

### 5.2. Common Extended CycloneDX Fields

| Field or Structure | Common Meaning | Usage Condition |
| --- | --- | --- |
| `component.type` | `application`, `library`, `framework`, `container`, `operating-system`, `file`, etc. per schema version | Do not label every OS package as `library` |
| `licenses` | License identifiers, expressions, and details per schema | Distinguish evidence from scanner inference; never fabricate licenses |
| `hashes` | Checksums of a specific artifact | Declare exact algorithm and exact bytes/subject |
| `purl` and `cpe` | External package/product identifiers | Normalize to match vulnerability intelligence in the right ecosystem |
| `externalReferences` | Related URLs/metadata | Never attach URLs containing tokens, query keys, or uncontrolled private endpoints |
| `services` | Describes services and related BOM capabilities | Do not equate external services with packages inside the image |
| `compositions` | Records inventory and relationship completeness/aggregates per model | Presence of this field does not alone prove completeness |
| `vulnerabilities` | Vulnerability/VEX-style assertions per version and schema | Presence of `vulnerabilities[]` does not mean every component in the BOM is vulnerable |
| `properties` | Name/value extension fields | Consumers may ignore them if unfamiliar with the taxonomy/schema |
| `metadata.tools` | Generator(s), versions, and BOM creation metadata | Toolchain/versions and scanner capability driving coverage |

In actual exports, **which fields are supported depends strictly on `specVersion`**. In particular, CycloneDX 1.7 adds/changes metadata capabilities relative to 1.6; to include new fields, target **schema 1.7** rather than adding arbitrary keys to a 1.6 file hoping parsers ignore them.

### 5.3. Dependency Graphs in CycloneDX Are More Than a `components` Array

Suppose an image contains two packages `A` and `B`. Appearing together in `components[]` **does not mean** `A` depends on `B`; asserting `A DEPENDS_ON B` requires the proper edge in `dependencies[]`. If a generator knows only installed packages and cannot build a graph, **do not fabricate edges** from package ordering, Docker layers, or co-location.

```mermaid
flowchart LR
    APP[invoice-api root] --> A[example-core]
    APP --> DB[database-client]
    A --> U[utility-lib]
    DB --> TLS[tls-library]
```

In this graph, `APP → A` is a direct dependency; `APP → U` is a **transitive path** through A. If a CycloneDX file omits edge `A → U` while still listing component `U`, consumers **cannot reliably infer** that U is used by A. If U is missing altogether, the scanner may have missed a component or the package was unbundled; inspect source and container scan scope.

### 5.4. `serialNumber` and `version` Do Not Replace OCI Digests

When a BOM is updated, CycloneDX tracks BOM identity/revision via `serialNumber` and `version`, but these **do not prove** the BOM describes the exact image pulled or deployed. Store the **subject OCI digest and platform** via metadata/attestations/release records or mechanisms supported by the standard/tooling. An SBOM whose scan timestamp changes while the image digest remains identical represents a **re-analysis of the same artifact**, not a new image; an image with a different digest whose app version stays `1.4.2` is a separate artifact requiring separate tracking.

### 5.5. CycloneDX Vulnerability Data Does Not Eliminate VEX's Role

CycloneDX can represent vulnerability-related findings and impact statuses depending on schema/version, yet assertions like **affected, not affected, fixed, or under investigation** require producer/evidence, advisory timestamp, and explicit product scope. A CycloneDX file containing only `components`/`dependencies` **does not conclude zero CVEs**; a plugin lacking `vulnerabilities` support might drop that section entirely on conversion. Preserve both **original SBOMs and VEX/vulnerability reports** when downstream consumers need them.

## 6. SPDX 2.3, SPDX 3.x, and CycloneDX 1.7: Do Not Mix Schemas

### 6.1. Versions Are Not Just Metadata Numbers

| Scenario | Common Mistake | Correct Outcome |
| --- | --- | --- |
| Change `"spdxVersion":"SPDX-2.3"` to `SPDX-3.0` | Keeping SPDX 2.3 `packages[]` and `relationships[]` | Invalid against 3.x model; requires an SPDX 3.x converter and validator |
| Change CycloneDX `specVersion` from `1.6` to `1.7` | Keeping old/new keys without schema checks | Validate JSON against target schema and importer contract |
| Only rename `.spdx.json` to `.cdx.json` | Ignoring `SPDXID` vs `bom-ref`, root, and graph semantics | Parse source → map objects/relationships → serialize target per schema |
| Importer returns "success" after conversion | Assuming 0% information loss | Compare critical fields/edges; emit warning/loss manifest |
| Put CycloneDX vulnerabilities into SPDX 2.3 | Injecting non-model keys to preserve data | Choose appropriate capabilities/profiles/sidecar artifacts without breaking schema |

### 6.2. SPDX 3.x Uses a Different Model and Profiles

SPDX 3.x features an RDF-based data model with **profiles** and serializations such as JSON-LD; software entities, licensing, security, and relationships are modeled under the new specification rules. When exchanging SPDX 3.x, producers and consumers must agree on supported **versions, serializations, and profiles**, rather than assuming an SPDX 2.3 parser suffices.

**Lesson scope:** code examples are intentionally pinned to **SPDX 2.3 JSON** and **CycloneDX 1.6 JSON**. Consult official specs/versions before implementing 3.x/1.7; never reuse samples across schemas without validation. Selecting 2.3/1.6 for examples **is not a recommendation to ignore newer releases**; it establishes a readable, verifiable, and testable baseline.

### 6.3. Check the Compatibility Matrix Before Upgrading Formats

Build a matrix reflecting your organization's actual toolchain:

| Stage | Tool and Version | Input Format/Version | Output Format/Version | Fields to Preserve | Test Result |
| --- | --- | --- | --- | --- | --- |
| Container scanner | `SBOM_GENERATOR@PINNED` | OCI image digest | SPDX 2.3 JSON | OS + application packages, PURL, license, refs | `NOT_TESTED` |
| Converter | `CONVERTER@PINNED` | SPDX 2.3 JSON | CycloneDX 1.6 JSON | package identity, relationships, metadata | `NOT_TESTED` |
| Schema validator | `VALIDATOR@PINNED` | CycloneDX 1.6 JSON | Validation report | syntax, schema, refs | `NOT_TESTED` |
| Vulnerability platform | `CONSUMER@PINNED` | CycloneDX 1.6 | Findings | PURL/CPE version, packages, relationship | `NOT_TESTED` |
| Registry/attestation | `PUBLISHER@PINNED` | BOM + OCI digest | Attached artifact | subject binding, signature, traceability | `NOT_TESTED` |

Never mark `PASS` simply because a tool accepts a file and returns HTTP 200. Test using a **known fixture** containing at least one OS package, one application library, one dependency edge, one license expression, and one unknown field; verify structured results.

## 7. SPDX ↔ CycloneDX Mapping Table for SBOM Conversion

### 7.1. Basic Mapping and Semantic Loss Risks

| Desired Information | SPDX 2.3 JSON | CycloneDX 1.6 JSON | Mapping Issues to Verify |
| --- | --- | --- | --- |
| Format/schema | `spdxVersion` | `bomFormat` + `specVersion` | Different models; must parse per source schema |
| Document/BOM identity | `documentNamespace`, document `SPDXID` | `serialNumber`, BOM `version` | No default 1:1 number/URI conversion |
| Generator/timestamp | `creationInfo.creators/created` | `metadata.tools/timestamp` | Tool form/version differs; retain provenance of both converter and original |
| Root component | Document relationship `DESCRIBES` | `metadata.component` or profile root refs | Do not confuse root with an arbitrary dependency |
| Package | `packages[]` | `components[]` | Type/application/library/OS cannot be inferred from name alone |
| Name/version | `name` / `versionInfo` | `name` / `version` | Normalize per ecosystem; preserve distro revisions |
| PURL | `externalRefs[].referenceType = purl` | `purl` | PURL is not always present; packages may have multiple refs |
| CPE | External reference CPE by category/type | `cpe` | Never fabricate a CPE from name/version |
| Element ID | `SPDXID` | `bom-ref` | Preserve mapping and uniqueness within each BOM |
| Dependency | `relationshipType: DEPENDS_ON` | `dependencies[].dependsOn` | **Edge direction**, direct/transitive, and valid refs |
| Contains | `relationshipType: CONTAINS` | Component/assembly/relationship model | Do not treat `CONTAINS` as always equal to `DEPENDS_ON` |
| License | `licenseDeclared`, `licenseConcluded`, SPDX expression | `licenses` and version-dependent metadata | May lose **declared vs. concluded**; report loss |
| File-level evidence | `files`, file checksums, relationships | Component/file refs, hashes, extensions as appropriate | 1:1 file tree mapping is not guaranteed |
| Package checksum | `checksums[].algorithm/checksumValue` | `hashes[].alg/content` | Must identify the **same blob** and map algorithm names accurately |
| Unknown/none | `NOASSERTION`, `NONE` per field | Field absence/unknown/properties per model | Never turn unknown into false, empty, or permission granted |
| VEX/vulnerability extension | Depends on SPDX version/profiles and sidecar artifacts | `vulnerabilities`/related fields per schema | Conversion may not preserve status/justification |
| Completeness | Assertions/metadata and producer rules per use case | `compositions` and related fields when declared | Missing field **does not equal complete** |

This mapping is **conceptual** for designing converters, not an exhaustive list of every valid case. When a source property **has no equivalent destination field**, the safe choice is to keep the **original BOM**, emit a mapping/loss report, and store governed sidecar metadata/attestations rather than silently dropping data and claiming equivalence.

### 7.2. ID and Graph Mapping Must Preserve Structure

In the two-standard example:

```text
SPDX 2.3:
  SPDXRef-DOCUMENT DESCRIBES SPDXRef-Package-InvoiceAPI
  SPDXRef-Package-InvoiceAPI DEPENDS_ON SPDXRef-Package-ExampleCore

CycloneDX 1.6:
  metadata.component.bom-ref = app:invoice-api@1.4.2
  dependencies[ref=app:invoice-api@1.4.2].dependsOn
       = [pkg:pypi/example-core@1.2.3]

Local ID mapping:
  SPDXRef-Package-InvoiceAPI  <-> app:invoice-api@1.4.2
  SPDXRef-Package-ExampleCore <-> pkg:pypi/example-core@1.2.3
```

When converting from SPDX 2.3 to CycloneDX, a converter must build an **auditable mapping table**. `SPDXRef-DOCUMENT` usually does not become a library component; it describes the document. The root `DESCRIBES` and graph must be preserved **semantically**. Converting in reverse requires transforming `metadata.component` into an appropriate root package/object with a `DESCRIBES` relationship, rather than merely appending it to `packages[]` and dropping the root relationship.

### 7.3. `DEPENDS_ON`, `CONTAINS`, and `GENERATED_FROM` Are Not Synonymous

| Relationship | Example | Distinction |
| --- | --- | --- |
| **DEPENDS_ON** | `invoice-api` requires `example-core` to build/run per evidence | Describes dependency, direct or transitive per edge |
| **CONTAINS** | Image package contains files/packages | Describes membership/containment; insufficient to prove runtime execution |
| **GENERATED_FROM** | Binary was produced from source/build inputs | Provenance/build relationship, not a runtime dependency |
| **DESCRIBES** | Document describes the root artifact | Identifies the subject, not just a dependency edge |

If a converter turns every SPDX relationship into CycloneDX `dependencies`, consumers may conclude a runtime app "depends on" a compiler merely because the compiler appeared in the build context or source chain. **This semantic error can distort vulnerability impact assessments and license obligations**.

### 7.4. Do Not Blindly Merge Packages by `(name, version)`

Two OS packages can share the same upstream name/version while differing in **distro revision, architecture, or origin repository**. During conversion:

1. Match using **ecosystem + full package coordinates** (PURL/qualifiers/CPE where present), not just `(name,version)`.
2. Preserve **occurrence identity** of each element when the graph must distinguish them.
3. If version/origin is missing, preserve `UNKNOWN/NOASSERTION` per model with low confidence; **do not** borrow a version from a similarly named package in another lockfile.
4. Never merge two components using a hash of an unclear blob.
5. Inspect the **direct dependency graph** and node/edge counts, not only total unique names.

For instance, a Debian `libcrypto` package may contain backported patches invisible in the upstream version. Incorrectly merging it with a generic upstream package can cause false positives or mask distribution-specific advisories. Thus **origin/cpe/purl metadata is security-sensitive data for matching decisions**.

### 7.5. License Mapping Is Most Easily Lost Across Formats

SPDX 2.3 records both `licenseDeclared` (from upstream) and `licenseConcluded` (from analyst evaluation), plus `licenseInfoFromFiles` when files are analyzed; CycloneDX `licenses` uses a different representation. A converter cannot preserve **separate evidence levels and conclusion sources** if the output collapses into a single generic license field. Choose to:

- Record the **verified license expression** in the appropriate target field where semantics match and evidence stays intact.
- Store **declared/concluded/evidence source** separately via a mechanism supported by the standard/consumer or sidecar attestation.
- Report **`LOSS: licenseDeclared_vs_licenseConcluded`** when no exact mapping exists.
- When uncertain, keep unknown and request review; **never fabricate a valid license** to make output look clean.

Do not convert `NOASSERTION` into `NONE`, and do not fill in `Apache-2.0` just because an upstream library's README mentions a license that was never verified against the built artifact. License metadata impacts compliance and release decisions; keep declared data distinct from scanner inference.

### 7.6. Conversions Should Emit a "Loss Report"

```yaml
# Illustrative report, NOT an SPDX/CycloneDX schema.
conversion_id: DEMO-CONVERT-001
source:
  format: SPDX
  version: '2.3'
  subject_image_digest: REPLACE_WITH_REAL_OCI_DIGEST
target:
  format: CycloneDX
  version: '1.6'
  subject_image_digest: REPLACE_WITH_SAME_OCI_DIGEST
metrics:
  source_package_count: NOT_MEASURED
  target_component_count: NOT_MEASURED
  mapped_node_count: NOT_MEASURED
  source_dependency_edges: NOT_MEASURED
  target_dependency_edges: NOT_MEASURED
loss_or_uncertainty:
  - field: declared_vs_concluded_license
    outcome: REQUIRES_REVIEW
  - field: document_namespace_vs_serial_number
    outcome: NOT_ONE_TO_ONE
  - field: file_relationships
    outcome: REQUIRES_REVIEW
validation: NOT_RUN
decision: INCONCLUSIVE
```

When a tool cannot express a field in the target format, **do not treat its omission as a schema error**: it may be **semantic loss** that must be detected and governed. An `SPDX → CycloneDX → SPDX` round trip can produce schema-valid JSON twice while still failing to restore the original `documentNamespace`, relationships, or license evidence.

## 8. Completeness and Data Sources in Container SBOMs

### 8.1. Why Do Two BOMs for the Same Image Differ?

Different generators use **package manager databases, language lockfiles, filesystem heuristics, binary inspection, build metadata, or layer analysis**. Two SBOMs for the same digest may diverge because:

- One tool reads the OS package DB while missing **vendored libraries**.
- One tool inspects source lockfiles and records **dev/test-scope** dependencies not packaged in the final image.
- One tool detects packages via file hashes or embedded manifests while another sees only **dpkg/apk/rpm-registered packages**.
- Multi-stage builds strip build dependencies, making build-stage SBOMs differ from final-stage SBOMs.
- An app loads plugins/models/dynamic assets **after container startup**, keeping them out of the final image SBOM.
- Output PURL/CPE formatting or package version normalization varies across detector versions.

Never conclude a tool reporting more packages is automatically better. Excess entries may reflect duplicates, false positives, or packages absent from the target artifact. Define a concrete **coverage contract** matching the image's tech stack.

### 8.2. Defining Coverage Consumers Can Understand

| Scope | Expected Components | Limitations to Disclose |
| --- | --- | --- |
| **Application dependencies** | Libraries per lockfiles and packaged code | May miss native/dynamic deps and optional plugins |
| **OS packages** | Packages from distro DB and filesystem | Distroless/scratch lack package DBs; detection varies |
| **Vendored code** | Directly copied code/binaries | Scanners may fail to resolve name/version/license |
| **Build-only dependencies** | Compilers/tooling used during build | Must not be labeled runtime contents of final image if absent |
| **Runtime-downloaded components** | Plugins, models, binaries fetched over network/volumes | Requires runtime inventory/egress policies and supplemental SBOMs |
| **Platform variants** | amd64/arm64 and distro/base variants | One tag/index digest maps to multiple platform manifests |
| **Files/relationship-level** | File-level hashes and dependency graphs | Some generators produce only flat inventories |

**Example:** `filesAnalyzed:false` on one SPDX package reflects package-level metadata without file inventory, yet **does not imply the rest of the SBOM omits other components**. Similarly, a CycloneDX graph missing edges should not be called "fully complete" simply because `dependencies[]` is non-empty.

### 8.3. Field-by-Field Quality and Confidence

A component's name/version may come from a **package manager database** with high confidence, while its CPE is inferred by a tool from a name string with low confidence. When aggregating SBOMs across sources, do not assign **equal confidence** to both fields. Record evidence/source via custom metadata or sidecar records where supported by the standard/consumer, without stuffing arbitrary text into standard fields.

Suggested evaluation table:

| Field | Strong Evidence | Weak Evidence or Needs Verification |
| --- | --- | --- |
| `name/version` | OS package manager, lockfile verified against final artifact | Regex scanning of binary strings |
| `purl` | Detector understanding ecosystem and distro qualifiers | Concatenating package name without type/namespace |
| `cpe` | Trusted mapping with product/version/advisory | Picking the closest-looking CPE name |
| `hash/digest` | Hash computed from bytes of a defined object | Value copied from docs/tag without matching blob |
| `license` | Package metadata + license files + review | Default license from repo/GitHub label |
| `dependency edge` | Lockfile/build metadata/manifest proving relationship | Two packages merely co-existing in an image |
| `subject` | OCI manifest digest + platform from registry/CI | Unpinned tag or unverified user-entered name |

### 8.4. Merging SBOMs Is Not Just Concatenating Package Arrays

A multi-stage application may need both a **final image SBOM** and separate **build provenance**. Mechanically merging a build-stage SBOM into a runtime SBOM misleads scanners into treating compilers/test utilities as production packages. If **build dependencies** must be represented, keep separate artifacts/profiles or explicitly typed relationships without blurring subject boundaries.

For microservices, `invoice-api`, `payment-worker`, and `gateway` may share one base image yet remain **three distinct image digests** and three separate SBOMs despite high package overlap. Platforms can build application/system-level inventories by linking SBOMs through deployment records; never erase which **Pod/image digest** each package belongs to.

## 9. Generating SPDX and CycloneDX from Final Container Images

### 9.1. Choosing Timing and Inventoried Artifact

For released images, a verifiable workflow is:

1. Build the image in a pipeline with **build provenance**, pinned base images/digests, and pinned dependencies where feasible.
2. Push or store the final image; capture the **immutable digest** for the exact manifest/platform.
3. Scan the **final image digest**, not a tag that can move mid-run, unless resolved and verified against the real digest.
4. Generate the BOM with a **pinned tool/version/policy** and explicitly record scope across OS packages, application libraries, and file/binary inspection.
5. Validate **SPDX/CycloneDX schemas and semantic invariants**; reconcile packages/IDs/graphs and known fixtures.
6. Bind the SBOM to the **subject OCI digest and platform**, producing signatures/attestations per trust policy.
7. Publish the SBOM via mechanisms supported by the registry/artifact store; retain provenance, scan timestamp, and validator report.
8. On deployment, link **Pod `imageID` and image resolution evidence** back to the approved digest/SBOM.

```mermaid
sequenceDiagram
    participant CI as Trusted CI
    participant R as OCI Registry
    participant G as SBOM Generator
    participant V as Validator/Policy Gate
    participant A as Attestation/Signer
    participant C as Consumer/Kubernetes Inventory
    CI->>R: Push final image
    R-->>CI: Immutable digest + platform manifests
    CI->>G: Scan image@sha256... (pinned tool)
    G-->>CI: SPDX/CycloneDX + tool metadata
    CI->>V: Validate schema, references, coverage
    V-->>CI: PASS / FAIL / WARN + loss report
    CI->>A: Bind accepted BOM to OCI subject
    A->>R: Publish SBOM/attestation
    C->>R: Fetch by digest; verify trust and version
    C->>C: Map components to advisories/workloads
```

Distinguish between **registries storing images** and **registries supporting referrers/attestations**: not every registry/client surfaces or retains SBOM attachments identically. Verify implementation, retention, and separate attach/pull permissions explicitly.

### 9.2. Syft Example: Exporting Two Formats from the Same Image

In an **authorized sandbox/lab with image access** and an approved Syft version installed, you can use CLIs as follows (image names, digests, and paths are **placeholders**; never run against production without authorization):

```bash
# DIGEST must be a real SHA-256 OCI manifest digest, not a literal <...>.
# Shell example: variable provided by trusted pipeline, never hardcoded zeros.
IMAGE_REF="registry.example.com/security-lab/invoice-api@sha256:${IMAGE_DIGEST}"

# Pin Syft version in CI/toolchain image; check flags with `syft --help`.
# Generate SPDX JSON and CycloneDX JSON from the SAME image ref.
syft scan "$IMAGE_REF" -o spdx-json=invoice-api.spdx.json
syft scan "$IMAGE_REF" -o cyclonedx-json=invoice-api.cdx.json
```

**Conditions for interpreting output:**

- `${IMAGE_DIGEST}` must come from a **verified CI/registry digest**, never an arbitrary tag. If the registry returns an image index digest, the tool may resolve a platform matching the host; pin/specify `linux/amd64` or `linux/arm64` as supported by the tool.
- `syft scan` and output format names depend on CLI version; Syft docs support `spdx-json` and `cyclonedx-json`, so pin the version and verify `--help` in the actual pipeline.
- **Two separate scans** using the same detector and image can still differ due to serialization mappings. Using an **intermediate inventory model** or emitting formats simultaneously from one scan (when supported) reduces drift; still perform comparisons.
- Never certify "completeness" simply because exit code is 0; test package coverage, graphs, PURLs, and file-level capabilities.
- For private images, the CLI needs registry credentials. Protect credential helpers/CI identities; **never place passwords in URLs or scanner CLI arguments** for convenience.

### 9.3. Trivy Example: SBOM Generation vs. Vulnerability Scanning

Trivy also supports exporting SBOMs in formats like SPDX JSON and CycloneDX JSON depending on version:

```bash
# Run only in authorized CI/LAB using an approved image digest.
trivy image --format spdx-json \
  --output invoice-api.trivy.spdx.json "$IMAGE_REF"

trivy image --format cyclonedx \
  --output invoice-api.trivy.cdx.json "$IMAGE_REF"

# SEPARATE command to scan vulnerabilities from an SBOM per Trivy capabilities.
trivy sbom invoice-api.trivy.cdx.json
```

**Do not equate SBOM output with a vulnerability scan report:** Per Trivy documentation, exporting CycloneDX by default may omit vulnerability findings unless corresponding scanners are enabled; exact behavior depends on version/flags. `trivy sbom` is an operation that **ingests a BOM to match advisories**, potentially relying on custom metadata produced by Trivy itself. When ingesting BOMs from other tools, **vulnerability matching accuracy may change** even when the file is schema-valid.

### 9.4. Source SBOM, Image SBOM, and Runtime SBOM: Comparative Testing

Suppose a Python image has `requests` in `requirements.lock`, yet the final stage copies only a packaged executable containing a subset of libs; a source scanner may report every lockfile dependency, whereas a final-image scanner reports only what is actually present. Neither is necessarily wrong: they answer **two different questions**. Label artifacts `source`, `build`, `post-build`, or `runtime` via metadata/workflows supported by the schema/organization, and use **separate subject identities** when needed.

Helpful lab steps:

1. Generate an SBOM from source/lockfiles in the lab repo using the exact tool and scope.
2. Generate an SBOM from the final image digest for the same commit and tool version.
3. Classify differences: **build-only**, `devDependencies`, OS packages from base, generated binaries, optional runtime components.
4. Never edit BOMs to force parity just to pass CI; record **the reason for differences and expected scope**.
5. Determine whether consumers need the **released artifact's SBOM** or the **source SBOM**, avoiding mixing both in an unlabeled inventory.

### 9.5. `Buildx --sbom` and Provenance in Build Systems

Some Docker Buildx/BuildKit versions support **SBOM attestations** via build flags bound to the image subject. Behavior and exporter output depend on builder, driver, registry, and version; docs commonly use `--sbom` and `--provenance`. Do not assume BuildKit SBOMs automatically match the graph or PURL/license completeness of a full filesystem scan; **retrieve and inspect the attestation artifact** and confirm the registry actually retains and serves it.

A pipeline may run both a **Buildx-generated SBOM** and an **independent scanner SBOM** to spot coverage gaps, provided reconciliation rules are defined; never take an arbitrary union and claim every package exists in the final image.

## 10. Validating SBOMs: Valid JSON Is Not Enough

### 10.1. Four Validation Layers

| Layer | Question | Example Errors Caught | Does Not Replace |
| --- | --- | --- | --- |
| **1. Serialization** | Can the file parse as JSON/XML/JSON-LD per type? | Broken braces, string escaping, invalid UTF-8 | Schema, subject binding, completeness |
| **2. Schema/version** | Do fields, enums, and types match the SPDX/CycloneDX version? | Missing required fields, unknown keys, wrong `specVersion` | Semantic mapping, vulnerabilities, license evidence |
| **3. Semantic/internal references** | Are root, IDs, relationships, PURLs, and hashes consistent? | Duplicate `bom-ref`, dangling refs, inverted graph edges, unclear hash target | Scan accuracy and runtime coverage |
| **4. Artifact/trust/coverage** | Does the BOM match the exact digest/platform, have expected coverage, and a trusted signer? | Stale tag BOM, missing base layer, wrong signed subject, dropped unsupported fields | Runtime exploitation assessment |

**Never run only `jq . file.json` and mark `SBOM_VALIDATED=PASS`.** That checks serialization only, not whether `licenseDeclared` is accurate, whether PURLs exist in the image, or whether the registry signature matches the subject. Likewise, a schema validator cannot prove a converter preserved `DEPENDS_ON` edges.

### 10.2. Quick Format/Version Checks with `jq`

The commands below are for **non-sensitive SBOM files authorized for lab reading** and **check only surface structure**:

```bash
# SPDX 2.3 JSON: check a few identifying fields.
jq -e '
  .spdxVersion == "SPDX-2.3" and
  .SPDXID == "SPDXRef-DOCUMENT" and
  (.packages | type == "array")
' invoice-api.spdx.json

# CycloneDX 1.6 JSON: check format and version.
jq -e '
  .bomFormat == "CycloneDX" and
  .specVersion == "1.6" and
  (.components | type == "array")
' invoice-api.cdx.json
```

A schema-valid CycloneDX BOM is **not required** to contain `components` in every use case; checking `components` is **this lab's specific contract** requiring a library inventory. Similarly, an SPDX BOM can describe many artifact types; `packages[]` is a use-case requirement here, not the entirety of the schema.

### 10.3. Version-Exact CycloneDX Validator

Depending on `cyclonedx-cli` version, you can run:

```bash
# `v1_6` is an example cyclonedx-cli option value, DIFFERENT from JSON string "1.6".
cyclonedx validate \
  --input-file invoice-api.cdx.json \
  --input-format json \
  --input-version v1_6 \
  --fail-on-errors
```

Verify `cyclonedx --help` and `cyclonedx validate --help` before applying to a real tool/version. Never run a `v1_7` validator to claim a file declaring `specVersion=1.6` complies with full 1.6 semantics if the tool performs conversion/coercion. For SPDX, use an **SPDX validator supporting exact 2.3** rather than a 3.x schema/validator; commands vary across libraries/CLIs so never assume an unverified command.

### 10.4. Validating Refs and Dependency Graphs

A minimum semantic test should verify:

1. `SPDXID`/`bom-ref` sets contain no duplicates within the document.
2. Every relationship/dependency ref points to an **existing element** or model-permitted external ref.
3. The root subject exists, and the document/metadata root does not nonsensically collide with another dependency package.
4. Edge types and directions are accurate: `A DEPENDS_ON B`, not inverted to B depending on A.
5. Total node/edge counts and normalized PURL sets match the fixture; discrepancies are reported.
6. No synthetic cycles are introduced without generator evidence; if a real cycle exists due to dependency semantics, explain it rather than deleting it.

**Count checks are only step one:** `source nodes=150` and `target nodes=150` can still be wrong if one library was swapped for another. Compare **sets of stable identities, duplicate classifications, edges, and critical metadata**, and analyze any fields lacking 1:1 mapping.

### 10.5. Licenses, Hashes, and Timestamps Also Require Semantic Validation

- **License:** check valid SPDX expressions per version; never convert `NOASSERTION` into a concrete license; preserve declared vs. concluded where needed.
- **Hash:** verify algorithm, casing normalization, and which bytes were hashed; a syntactically valid hash from the wrong blob is invalid.
- **Timestamp:** `creationInfo.created`/`metadata.timestamp` must be valid and reflect generator execution time; do not label it "image release time" if inaccurate.
- **Tool identity:** record generator, converter, validator versions, and config flags; never accept `Tool: scanner` without a version as reproducible evidence.
- **Scope/completeness:** clarify OS vs. language vs. source vs. image scan and architecture; never interpret an empty array as "no dependencies".

### 10.6. Round-Trip Testing

In a toolchain environment that supports it, use a **well-populated fixture** to execute:

```text
SPDX 2.3 fixture
  -> converter A -> CycloneDX 1.6
  -> converter B -> SPDX 2.3
  -> semantic diff against original SPDX fixture

Expected:
  * Root identity: retained or explicitly re-mapped
  * Stable package coordinates: retained
  * Dependency edge directions: retained
  * License declared vs concluded: retained or reported as LOSS
  * File and provenance metadata: retained or reported as LOSS
  * Unknown fields: retained by supported extension or reported
```

**Byte-for-byte JSON equality is not required:** array ordering, generated IDs, document namespaces, and timestamps may legitimately change. Verify **semantics against the contract**. If converter A/B lacks support for a profile, CI must fail or warn conditionally per policy; never allow "success" with an empty graph and no warning log.

## 11. Binding SBOMs to OCI Image Digests and Running Pods

### 11.1. Image Tag, Image Index, Manifest, and Layer Digests

In OCI, the same image name/tag can point to a **multi-architecture image index/manifest list**, with each platform holding its own manifest, config, and layers. Digests differ because **the object bytes differ**:

```text
registry.example.com/finance/invoice-api:1.4.2
    |
    v
OCI image index digest: sha256:INDEX_DIGEST_EXAMPLE
    |
    +---- linux/amd64 manifest digest: sha256:AMD64_DIGEST_EXAMPLE
    |        +--- config digest
    |        +--- layers digests
    |
    +---- linux/arm64 manifest digest: sha256:ARM64_DIGEST_EXAMPLE
             +--- config digest
             +--- layers digests
```

**Strings like `*_DIGEST_EXAMPLE` are not valid digests**, only illustrative labels. In release pipelines, use the 64-hex-digit digest returned by the registry after push/inspect. If an SBOM scans `linux/amd64` and is attached as the BOM for an entire index including `linux/arm64`, consumers may apply wrong package/native library findings. Record **per-platform digests and their link to the index**, or use a multi-platform BOM model actually understood by consumers.

### 11.2. An SBOM Should Have a "Subject Contract"

| Scenario | Subject to Describe | What Not to Do |
| --- | --- | --- |
| Single-platform image build | `repo@sha256:<manifest>` + `os/arch` | Record only a mutable tag |
| Multi-platform index build | `index digest` and related `platform manifest digests` | Apply an amd64 SBOM to arm64 |
| Source SBOM | Identifiable commit/source artifact | Attach as runtime final-image BOM without correlation |
| Build provenance | Builder+source+input+output digest | Inject into fake runtime package list |
| Running Pod inventory | Actual resolved `imageID`, node/platform, and deployment | Trust `spec.containers[].image` alone when tag is unpinned |
| Registry referrer/attestation | Subject digest and standard artifact type/predicate | Link SBOM to tag name without verifying subject on fetch |

When signing or attaching, **verify the signed subject** (image manifest, index, or SBOM blob), signer identity, validity window, and verification policy. A valid signature for **a different digest** does not protect the running image.

### 11.3. Inspecting Kubernetes Image Info Without Reading Secrets

In an **authorized lab namespace**, learners can inspect image references used by Pods:

```bash
# Replace pod name with a valid pod in the lab namespace.
# Command reads container status metadata only; does not dump env/Secrets.
kubectl -n security-lab get pod <pod-name> \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" imageID="}{.imageID}{"\n"}{end}'

# Read image in PodSpec to compare against deployment intent.
kubectl -n security-lab get pod <pod-name> \
  -o jsonpath='{range .spec.containers[*]}{.name}{" ref="}{.image}{"\n"}{end}'
```

`status.containerStatuses[].imageID` is reported by CRI/runtime and **may carry different prefixes/identifier types**; never assume it always equals the OCI manifest digest in the same format. Normalize and correlate against registry/node runtime and versions. When Pod images are declared by tag, the tag may have moved since deployment; for an **exact** mapping, correlate the resolved image digest with registry evidence.

### 11.4. Inventory Every Container Inside a Pod

A Pod may contain main containers, init containers, native sidecars, and ephemeral debug containers. Scanning only `spec.containers[0].image` can miss a **proxy/log agent/sidecar** carrying an affected package. **SBOM mapping scope must match Pod reality**: track main container images, init containers, sidecars, and platform-injected images as dictated by risk. Ephemeral containers created solely for debugging also require auditing when present.

**Kubernetes ServiceAccounts, ConfigMaps, CSI volumes, and the host kernel** are not inside the image SBOM by default. An SBOM does not replace **Kubernetes configuration inventory, IAM policies, runtime package inventory, or kernel CVE assessment**.

### 11.5. Avoid Confusing Release Version Names with Content Identity

`invoice-api:1.4.2` may be rebuilt with a patched base image while the **app version stays `1.4.2`**, producing a new digest and a different OS package set. If the SBOM records only the app version, vulnerability management may treat old and new artifacts as identical. Record **every build's digest**, build ID/commit, platform, and scan timestamp. You can compute an **SBOM diff by digest** to see which packages changed after a rebuild.

## 12. SBOMs as Input for Vulnerabilities, Licenses, and VEX

### 12.1. Path from Component to Advisory

```mermaid
flowchart LR
    BOM[SBOM: PURL, CPE, distro, version] --> MATCH[Match advisories by ecosystem]
    MATCH --> FIND[Vulnerability candidate]
    FIND --> CONTEXT[Reachability, configuration, affected status]
    CONTEXT --> PRIOR[Risk severity, exploitability, exposure]
    PRIOR --> DECISION[Fix, mitigate, accept, investigate]
    DECISION --> VEX[VEX/exploitability analysis if available]
```

Scanners need **up-to-date threat intelligence** and sufficient metadata. A two-month-old BOM remains useful when a new advisory drops today; you can **re-scan the BOM without rebuilding the image**, while recording the advisory DB version/timestamp and checking whether the old BOM still represents the running image. If the image changed under the same registry tag, findings against the old BOM do not reliably apply to the new build.

### 12.2. Matching by Version Alone Is Insufficient

An OS package with a distro-**backported security fix** may keep its old upstream version while incrementing its distro release suffix or advisory metadata. Use **package origin and distro context**. Conversely, a package embedded as a binary unknown to the package manager can still contain vulnerable code. Record **confidence and evidence**, rather than dropping scope just because "the scanner found no CVEs".

A PURL `pkg:pypi/example-core@1.2.3` matches the package ecosystem, yet is not proof a CVE impacts runtime. If a component is build-time only, it may be absent from the final image; if installed yet unreachable, VEX/reachability analysis may alter the assessment. **Never default to `not affected` without evidence**.

### 12.3. SBOM and VEX Are Two Distinct Types of Evidence

| Question | SBOM | VEX / Vulnerability Analysis |
| --- | --- | --- |
| Is package `A` in the artifact scope? | Can answer if coverage is sufficient | Not its primary purpose |
| Are any advisories linked to `A`? | Usually requires external advisory/scan feeds beyond BOM inventory | Can declare CVE and status/assessment |
| Can `invoice-api` exploit that CVE? | **Cannot conclude on its own** | Can assert affected/not affected/justification per scope and evidence |
| Which images contain `A`? | Uses subject digest + component identity | Uses the same subject mapping to apply verdicts |
| Which Pods have deployed the fix? | Requires registry/K8s deployment mapping | Requires runtime/rollout evidence and advisory status |

**Never apply a generic VEX by package name across all versions/architectures.** A VEX assertion must specify a concrete subject/product version/digest and scope. When converting BOMs between SPDX and CycloneDX, if VEX fields or references are dropped, never keep a `not affected` label without preserving its justification and evidence.

### 12.4. Licensing/Compliance Must Preserve Evidence and Accountability

An SBOM can list licenses and expressions like `MIT`, `Apache-2.0`, `GPL-2.0-only`, `MIT OR Apache-2.0`; **handling obligations** depends on license terms, distribution model, linking/build context, and legal review. SBOMs surface items needing review rather than acting as an automated "compliant=true" oracle. In SPDX, **declared** is not **concluded**; in CycloneDX, license expressions must be interpreted per schema. Conversions that erase declared/concluded distinctions can skew release decisions.

Example:

```text
Producer evidence:
  upstream package metadata: Apache-2.0
  scanner file analysis: license NOT_VERIFIED

Recommended inventory statement:
  licenseDeclared = Apache-2.0 (if verified by producer)
  licenseConcluded = NOASSERTION (not yet concluded)

Wrong conversion:
  CycloneDX licenses = Apache-2.0
  and silently claim licenseConcluded = Apache-2.0 on round-trip.
```

If upstream metadata has not been verified, **both fields may remain `NOASSERTION`**; the example merely illustrates the distinction. Having a license field in an SBOM does not guarantee sufficient evidence for compliance sign-off.

### 12.5. Triaging an Unexpected Package Reported by a Scanner

Suppose a scanner detects `openssl` inside a distroless image where the team did not expect OpenSSL. Reasonable workflow:

1. Verify the actual **image digest/platform**, SBOM generator, and detection method.
2. Inspect the package entry: name, distro source, PURL/CPE, version, and location/file evidence where present.
3. Compare final image filesystem/binary metadata against the package DB or trusted artifacts; never `exec` into production without authorization.
4. Confirm whether the package belongs to the **runtime image or build stage/source scan**.
5. Check advisories by distro/architecture/version patch status.
6. If still unconfirmed, mark `INCONCLUSIVE`/low confidence and assign an owner to investigate; never delete the SBOM entry or force a license/CPE just to turn dashboards green.

## 13. Publishing and Exchanging Trustworthy SBOMs Across Systems

### 13.1. An SBOM Can Be Schema-Valid Yet Swapped or Stale

Threat model for the exchange channel includes:

- **Tampering:** an actor with write access alters the SBOM after scanning, removing a vulnerable package from the document.
- **Mis-binding:** a valid SBOM is attached to the wrong image digest or bound only to a mutable tag.
- **Replay/stale:** a producer sends a BOM from an older build and the consumer fails to notice the image was rebuilt.
- **Truncation:** an API or converter truncates oversized files/fields while logging warnings that go unread.
- **Parser confusion:** an importer misreads SPDX 2.3 as CycloneDX or accepts unknown fields without validation.
- **Metadata leakage:** an SBOM inadvertently exposes private package names, private repository URLs, or internal service topology.

Solutions require combining **content integrity, provenance, subject binding, schema/version validation, loss policies, access control, and retention**.

### 13.2. What Exact Part Do Signatures and Attestations Solve?

A signature or attestation verifies **that the document has not been modified** since signing and **the issuer's identity/trust policy**, provided the verifier checks the chain, key/identity, and subject properly. It **does not** prove the generator found every dependency or that licenses are accurate. If a signer attaches a BOM missing packages to the exact image digest, the signature can still verify cryptographically while the inventory remains incomplete.

A release gate should check:

| Control | Evidence Required | Not Solved Automatically |
| --- | --- | --- |
| **Pin image digest** | Registry returns immutable subject; platform specified | SBOM accuracy |
| **SBOM schema validation** | Version-appropriate validator and result | Subject integrity or package detection completeness |
| **Signature/attestation verification** | Trusted identity, valid signature, matching digest | Quality of self-generated contents |
| **Source/build provenance** | Builder, source revision, materials, output digest | Absence of malicious logic or runtime-safe behavior |
| **Content policy** | Required PURLs/graph/license/completeness | Out-of-scope kernel/runtime vulnerabilities |
| **Runtime deployment mapping** | Pod `imageID`/registry correlation | Whether vulnerable code is reachable |

### 13.3. OCI Registries and Referrers

Some registries support storing SBOMs as **OCI artifacts/referrers** or attestations attached to a subject digest. Other systems store BOMs in a separate **artifact repository** with metadata linking to the image. Both approaches are valid when **retrieval/verification/retention paths** are clear:

```text
Image subject: repo@sha256:<OCI-MANIFEST-DIGEST>
  |
  +--> SBOM SPDX 2.3 JSON (digest + producer + time)
  +--> SBOM CycloneDX 1.6 JSON (digest + producer + time)
  +--> Build provenance attestation (source/build/materials)
  +--> Vulnerability/VEX analysis (subject + advisory time)

Consumer verifies:
  A. Intended OCI subject and architecture
  B. Trusted signature/attestation identity where policy requires
  C. Format/version and schema/semantic validation
  D. Required coverage and conversion loss contract
```

In real releases, replace placeholders with real manifest digests. Do not assume `docker pull image` fetches all SBOM referrers, or that deleting an image tag deletes every SBOM attachment. Registries and clients vary in API support, garbage collection, and artifact retention; verify in an authorized environment.

### 13.4. SBOMs Also Carry Information Sensitivity

A BOM listing private internal packages, outdated versions, file paths, build hostnames, private registry URLs, or service names can help attackers build target lists. Never publish everything to the Internet just because an SBOM "contains no passwords". Define **access tiers** (public/customer/internal/restricted) per contracts and sensitivity; never place bearer tokens, passwords, private signing keys, or internal URLs with embedded credentials in `externalReferences`, comments, or properties.

At the same time, **never distort a BOM** by deleting sensitive components and claiming the document is "complete". If a redacted BOM must be delivered contractually, document **approved scope/completeness/omissions**, retain the full controlled internal copy, and disclose limitations affecting matching.

### 13.5. SBOM Freshness in Patching Workflows

When a new CVE emerges, you can **re-evaluate an existing SBOM** against a fresh vulnerability DB without rebuilding immediately. However, when the **image digest changes** from a rebuild/base patch, a **new SBOM for the new digest** is required; if a BOM stays attached to an old tag or stale scan cache, systems may miscount affected Pods. Key operations include: inventorying registry digests, refreshing advisory DBs, managing SBOM retention, enforcing time-based policies, and tracking real Pod rollouts.

## 14. Threat Model: Incorrect, Incomplete, Leaked, or Misbound SBOMs

### 14.1. Protect Data and Downstream Decisions, Not Just the JSON File

SBOMs traverse multiple trust boundaries: **CI generator**, **build runner**, **registry**, **converter**, **vulnerability/asset platform**, **Kubernetes controller**, and **dashboard**. An actor may not even need to alter the image to make a dashboard report false safety; tampering with **BOM metadata, mappings, scanner policies, or subject links** suffices. Conversely, an accurate BOM lacking access controls can leak **sensitive package inventories**.

| ID | Actor and Assumed T0 | Attack Path | Conditional Impact | Controls/Evidence |
| --- | --- | --- | --- | --- |
| `T-SBOM-01` | Contributor with CI config edit rights | Skip scan step or swap output with crafted BOM | Release missing packages/vulnerability intelligence | Protected CI, immutable build logs, signed attestation |
| `T-SBOM-02` | Actor with artifact store write rights | Swap image A's SBOM with clean BOM from image B | Consumer mis-assesses digest and CVEs | Signature/subject digest verification, policy gate |
| `T-SBOM-03` | Buggy converter | Drop `DEPENDS_ON` or invert edges; drop PURL qualifiers | Wrong vulnerability/path analysis | Semantic diff, fixtures, loss report, pinned converter |
| `T-SBOM-04` | Malicious package metadata | Self-declared PURL/name/license triggers parser/alert injection | False matches, corrupted data, or log injection per consumer | Schema validation, bounds, escaping, upstream verification |
| `T-SBOM-05` | Data analyst/dashboard owner | Merge packages by name/version dropping distro/arch | False positive/negative matching | Provenance/qualifier preservation, normalization review |
| `T-SBOM-06` | Registry tag publisher | Repoint mutable tag to another digest post-scan | Stale SBOM, wrong Pod mapping | Digest pinning, release locks, registry audit |
| `T-SBOM-07` | External requester with public BOM read access | Harvest private package names and CVE-relevant versions | Aids supply-chain reconnaissance | Access policy, disclosure scope, documented metadata sanitization |
| `T-SBOM-08` | Compromised scanner/plugin | Exfiltrate registry credentials or inject secret into `externalReferences` | Credential leak and forged artifacts | Short-lived read-only registry identity, runner isolation, output scans |
| `T-SBOM-09` | Pipeline owner accidentally using source SBOM | Feed build-only deps into production runtime inventory | Wrong CVE/coverage report; missing OS packages | Artifact phase labels, final-image digest scan, reconciliation |
| `T-SBOM-10` | Incident responder reading converted BOM | Trust `not affected` VEX even though justification was lost | Overlooks exploitable package | Preserve VEX source, required fields, audit trail |

Do not assume every failure is an intentional attack; **tool bugs, config drift, and missing metadata** also elevate risk. Threat models must separate **confirmed evidence** from **possible paths** and never declare host compromise merely because a BOM has gaps.

### 14.2. Inherent Risk, Residual Risk, and Confidence

For each scenario, evaluate:

1. **Assets:** OCI image digest, SBOM, signing identity, registry credentials, package inventory, vulnerability decisions.
2. **Actor/T0:** Source PR, CI operator, artifact reader/writer, plugin maintainer, Kubernetes user, log observer.
3. **Preconditions:** Can CI be edited? Can OCI referrers be overwritten? Do parsers drop unknown fields? Does the BOM lack source metadata?
4. **Threat event:** Modification, deletion, omission, misbinding, disclosure, or misinterpretation of data.
5. **Impact:** C/I/A and compliance, scope of affected images/namespaces/tenants/registries.
6. **Controls:** Pinned generator, schema validation, semantic comparison, subject binding, signatures, IAM/RBAC, and monitoring.
7. **Evidence:** CI run, image digest, scanned package sample, signed artifact, and importer tests.
8. **Residual/confidence:** `HIGH/MEDIUM/LOW` based on risk appetite and evidence **confidence**; never lower risk ratings solely for proposed controls.

A signature mitigates **post-signing tampering**, not **a compromised generator emitting an incomplete BOM before signing**. A schema validator mitigates **parser confusion**, not **missing package-origin proof**. Residual risks must link each control to the specific path it addresses.

### 14.3. Distinguishing Completeness from Correctness

Two quality metrics are often conflated:

- **Completeness/coverage:** Within the defined scope, are all relevant packages/components/files/relationships listed?
- **Correctness/accuracy:** Is every record accurate in name, version, origin, PURL/CPE, license, checksum, dependencies, and subject?

An SBOM capturing 100% of dpkg DB entries may still miss vendored libs or runtime-loaded binaries. A BOM with complete component **counts** but wrong PURL mappings can misclassify CVEs. Separate **coverage tests** from **identity/semantic tests**.

### 14.4. Private Information Areas in SBOMs

`externalReferences` or properties must never hold **private URLs with tokens**, usernames/passwords, internal hosts unnecessary for the consumer, or paths leaking user data. When providing BOMs to partners under contract, a **scoped BOM** may be needed; clearly document omissions and govern how results are used. **Never embed raw secrets in an SBOM to "explain a private dependency"**; use approved package aliases/identities or internal lookup mechanisms.

## 15. SBOM Delivery Contract Between CI, Registry, and Vulnerability Platforms

### 15.1. Policy-Required Fields (Do Not Assume the Entire Schema Is Mandatory)

An organization can define a minimum contract for **runtime container SBOMs**:

| Policy-Required Group | Contents | Release-Blocking Failure |
| --- | --- | --- |
| **Format** | Consumer-supported SPDX 2.3 JSON or CycloneDX 1.6/1.7 JSON | Unknown/wrong version, invalid schema |
| **Subject** | Resolved OCI digest, platform, repository, and build ID per approved storage | Mutable tag only or digest mismatch |
| **Generator** | Tool/version, timestamp, scan mode/source | Unknown tool, output irreproducible per policy |
| **Inventory** | At least expected OS + application ecosystems for the image type | Abnormally low package coverage, empty when fixture has components |
| **Identifiers** | PURL for supported packages, name/version/origin, unique refs | Invalid PURL, duplicate refs, converter loss |
| **Relationships** | Root and graph, or documented limitations | Dangling refs, inverted edges, silently dropped graph |
| **License** | Semantically valid declared/unknown representation and triage | Fabricated licenses or silent evidence loss during conversion |
| **Trust** | SBOM artifact integrity, subject signature/attestation if mandatory | Signature/subject mismatch, invalid artifact provenance |
| **Delivery** | Proper registry linking/routing, retention, access policy, tested import ACK | Consumer imports only a partial subset while returning PASS |

This is an **illustrative policy**, not a universal requirement for every SPDX/CycloneDX file. A source repository SBOM or IoT device SBOM has a different contract. A consumer might not require PURLs for raw files, yet missing PURLs on critical Python packages should be flagged rather than ignored.

### 15.2. Go/No-Go and Error Reporting

| Status | Example | Action |
| --- | --- | --- |
| **GO** | Valid schema, subject digest matches, coverage fixtures pass, zero converter loss on critical fields, consumer import passes | Sign and release per policy |
| **CONDITIONAL_GO** | Non-critical supplemental metadata layer lost, exception has owner/expiry/consumer acknowledgement | Limited release, track remediation |
| **NO_GO** | Image A's BOM bound to digest B; all OS packages missing; critical graph lost; trusted producer unverified when required | Block publication/deployment per rule |
| **INCONCLUSIVE** | Scanner failed to reach registry, file-level coverage unknown, importer untested, or source SBOM confused with image SBOM | Gather more evidence; do not claim valid/full |

A secure pipeline should **fail closed** when **core subject/identity/trust fields** are wrong. For non-critical missing fields, emit warnings with acceptance thresholds and documented exceptions. **Never edit BOM JSON manually to pass a gate** without understanding why the scanner omitted a field; if enrichment is needed, perform provenance-backed enrichment in the producer and test without breaking prior signatures.

### 15.3. Machine-Readable Delivery Report

```yaml
# Internal INSPECTION RECORD, not an SPDX/CycloneDX structure.
delivery_id: SBOM-DELIVERY-DEMO-001
service: invoice-api
source_repository: registry.example.com/security-lab/invoice-api
subject_digest: REPLACE_WITH_VERIFIED_MANIFEST_DIGEST
platform: linux/amd64
source_commit: REPLACE_WITH_APPROVED_COMMIT
generated_with: REPLACE_WITH_PINNED_GENERATOR_VERSION
input_scope: final-oci-image
produced:
  - format: SPDX
    version: '2.3'
    artifact: invoice-api.spdx.json
  - format: CycloneDX
    version: '1.6'
    artifact: invoice-api.cdx.json
checks:
  json_parse: NOT_RUN
  schema_validation: NOT_RUN
  unique_element_refs: NOT_RUN
  dependency_graph_parity: NOT_RUN
  purl_and_license_consistency: NOT_RUN
  subject_digest_and_platform: NOT_RUN
  attestation_verification: NOT_RUN
  consumer_import: NOT_RUN
loss_report: NOT_GENERATED
decision: INCONCLUSIVE
owner: platform-supply-chain
evidence_reference: REPLACE_WITH_RESTRICTED_REPORT
```

`NOT_RUN` values are intentional and must never be changed to `PASS` before execution. Every check needs **expected/observed/timestamp, exact image digest, tool/schema versions, runner identity, evidence reference, and owner**. Never let private registry API tokens leak into `source_repository` or `evidence_reference`.

### 15.4. Connecting SBOMs to Deployment Policies

A Kubernetes admission policy may require signed images/provenance and SBOM attestations bound to **the exact digest**, depending on organizational ecosystem. **Do not treat admission as a parser inspecting every SPDX/CycloneDX field**; some systems verify only attestations while others fetch risk scores from a backend. If policy checks only "SBOM exists", an empty or schema-invalid BOM could slip through unless CI/consumer gates validate it beforehand.

When evaluating deploy risk, account for **kernel/runtime capabilities, privileged/hostPath, secrets, workload identity, network, and runtime monitoring**; SBOMs do not inspect Linux/Kubernetes permissions. An image with a pristine BOM running as a privileged Pod with a mounted rootful Docker socket still poses severe risk.

### 15.5. Updating and Monitoring for New Advisories

When a new advisory is published, backends can re-evaluate published SBOMs. Maintain **historical image digests and deployment intervals** to know on which dates and Pods an affected component ran. Events like **new image digest, new source commit, new scanner version, new CycloneDX schema, converter changes, or new CVE advisories/OS vendor patches** should trigger appropriate reviews/re-scans.

Track metrics:

- Percentage of active image digests with an SBOM verified against the exact subject.
- Percentage of BOMs passing both schema validation **and** semantic reference validation.
- Percentage of package entries with accurate ecosystem PURL/CPE, separating unsupported coverage.
- Count of unapproved critical conversion losses.
- Latency from build to BOM publication, and from new advisory to impact triage.
- Percentage of Pods whose resolved digest maps to a signed BOM.
- Percentage of release/registry import jobs returning `SUCCESS` while downstream systems miss graph/license fields.

Never game KPIs by **filtering out unrecognized packages** to achieve 100% PURL coverage; that degrades real visibility. Retaining `unknown` entries and prompting owners to fix them is far more transparent.

## 16. Comprehensive Lab: Generating and Exchanging SBOMs for `invoice-api`

### 16.1. Hypothetical Context

A SaaS team releases `invoice-api` 1.4.2 on Kubernetes via CI/CD. The image contains:

- The Python `invoice-api` application packaged from source/lockfiles.
- A **Linux base image** with several OS packages.
- Two hypothetical application libraries `example-core` and `example-utils` plus related transitive dependencies.
- A converter binary copied manually into the final stage, unregistered in any package manager.
- Multi-platform release **`linux/amd64` and `linux/arm64`**, potentially with differing native libraries.

The team produces two formats: **SPDX 2.3 JSON** for compliance partners and **CycloneDX 1.6 JSON** for vulnerability management. A new version of the converter was recently deployed. All initial statements are **unverified assumptions** requiring evidence before marking PASS:

| Code | Observation | Unconfirmed Detail |
| --- | --- | --- |
| `F1` | CI image tag is `invoice-api:1.4.2` | Are there separate digests for amd64/arm64 and an index mapping? |
| `F2` | SPDX lists `example-core` and `example-utils` | Are they in the final image or only in lockfiles/build stage? |
| `F3` | CycloneDX has components but fewer graph edges than SPDX | Did the converter drop `DEPENDS_ON`, did the scanner miss the graph, or was the source graph wrong? |
| `F4` | One OS package PURL lacks a distro qualifier | Could upstream/OS advisories be mis-matched? |
| `F5` | SPDX has differing declared and concluded licenses | Does CycloneDX preserve both evidence levels? If not, is there a loss report? |
| `F6` | One package uses `NOASSERTION` in SPDX | Did the importer erroneously turn it into "license none"? |
| `F7` | Scanner did not detect the converter binary | Is file/binary analysis or approved supplemental evidence needed? |
| `F8` | Kubernetes Pod specifies only `spec.containers[].image: tag` | Which digest did the Pod resolve? Does it match the platform SBOM? |
| `F9` | Registry has an SBOM attachment, but signature is unverified | Does the BOM truly match the running image and a trusted signer? |
| `F10` | Security dashboard reports "No vulnerabilities found" | Are advisory DB/version/coverage/VEX sufficient to support that claim? |

**Safety boundaries:** Use only **test images or public images authorized for scanning**; never craft/exploit CVEs, dump Kubernetes Secrets, or escalate Docker/cluster admin privileges out of scope. If no private registry access is available, analyze the **two illustrative JSON fixtures** in Sections 4–5 and the mock data tables, without marking runtime scanning `PASS`.

### 16.2. Task 1 — Identify Inventoried Subjects

Learners must complete the table:

| Subject | Expected Identity | Evidence/Source | Potential Pitfalls |
| --- | --- | --- | --- |
| Image index | Index digest + resolved tag | Registry/CI build record | Tag repointed |
| `linux/amd64` image | Manifest digest + platform | Registry inspect, image pull logs | Wrong platform scanned |
| `linux/arm64` image | Manifest digest + platform | Registry inspect, image pull logs | Different native packages missed |
| Application package | Name/version/commit/source path | Build provenance, package metadata | App version unchanged after rebuild |
| OS package | Distro/origin/version/revision/arch | OS package DB and final-image scan | Wrong generic CPE assigned |
| Python package | PURL/version/lockfile/installed evidence | Language package DB/lock | Dev dependencies leaked into runtime inventory |
| Copied binary | File path/checksum/source/build evidence | Artifact manifest/file scan | Missing from package manager entries |

**Requirement:** Explain why `tag` is a **mutable locator**, `image digest` is a **content identity for a specific object**, `SPDXID`/`bom-ref` are **local graph IDs**, and PURL/CPE are **external package/product coordinates**. Never use them interchangeably.

### 16.3. Task 2 — Generate Two BOMs from the Same Digest

In a **CI lab** with Syft/Trivy installed, pin scanner versions, base images, and image digests. Pick one platform first; for multi-platform images, repeat for remaining platforms as supported. Sample commands:

```bash
# IMAGE_REF must be replaced by CI with an actual manifest digest.
# Do not run without registry permissions or clear image/platform scope.
syft scan "$IMAGE_REF" \
  -o spdx-json=invoice-api.spdx.json

syft scan "$IMAGE_REF" \
  -o cyclonedx-json=invoice-api.cdx.json

# Cross-check with another tool in lab to investigate coverage drift.
trivy image --format spdx-json \
  --output invoice-api.trivy.spdx.json "$IMAGE_REF"
```

Actual outputs are generated in **the learner's lab**, not pre-run while authoring this lesson. Record **tool/version, image digest, platform, timestamp, scan mode, and errors/timeouts**. Never push registry images or modify production deployments just to obtain a BOM.

### 16.4. Task 3 — Validate Syntax and Content

Run on lab files:

```bash
# Basic JSON and format check.
jq -e '.spdxVersion == "SPDX-2.3"' invoice-api.spdx.json
jq -e '.bomFormat == "CycloneDX" and .specVersion == "1.6"' invoice-api.cdx.json

# CycloneDX 1.6 validator per supported CLI version.
cyclonedx validate --input-file invoice-api.cdx.json \
  --input-format json --input-version v1_6 --fail-on-errors
```

If `syft` emits a CycloneDX version **other than 1.6** in your installed version, **never edit `specVersion` manually**. Choose a supported generator output version or update validation/consumer contracts after checking compatibility. For SPDX, use a version-exact validator and graph checks. Passing JSON/schema validation alone **must not be marked semantic parity pass**.

### 16.5. Task 4 — Controlled Graph/Metadata Comparison

Suppose the source SPDX declares:

```text
Document DESCRIBES InvoiceAPI
InvoiceAPI DEPENDS_ON ExampleCore
ExampleCore DEPENDS_ON ExampleUtils
```

The target CycloneDX is schema-valid yet contains:

```text
metadata.component = InvoiceAPI
components = [ExampleCore, ExampleUtils]
dependencies:
  InvoiceAPI -> ExampleCore
```

**Question:** Can both BOMs be called equivalent? **No**, because edge `ExampleCore → ExampleUtils` was lost, leaving the transitive dependency graph incomplete relative to source evidence. Verify whether the source graph is accurate, then require the converter to preserve the edge or emit **`LOSS: dependency_edge`**. If the consumer requires the full graph, mark **NO_GO** for that conversion even though JSON schema passed.

Record the following checks in your report:

| Check | What to Compare | Expected Example | Initial Observed |
| --- | --- | --- | --- |
| `LAB-FMT-01` | Format/schema | Accepted SPDX 2.3 and CycloneDX versions | `NOT_RUN` |
| `LAB-ID-01` | PURL/name/version/origin | `example-core` and `example-utils` have stable identities | `NOT_RUN` |
| `LAB-REL-01` | Root and `DESCRIBES` mapping | Correct InvoiceAPI root | `NOT_RUN` |
| `LAB-REL-02` | Direct dependency edges | `InvoiceAPI→Core`, `Core→Utils` preserved | `NOT_RUN` |
| `LAB-LIC-01` | Declared/concluded licenses | Evidence levels not silently dropped | `NOT_RUN` |
| `LAB-UNK-01` | NOASSERTION/unknown | Not turned into NONE/verified | `NOT_RUN` |
| `LAB-OCI-01` | Subject digest and architecture | Matches actual scanned image | `NOT_RUN` |
| `LAB-TOOL-01` | Generator/version/scan source | Reproducible metadata present | `NOT_RUN` |
| `LAB-SEC-01` | Secrets/internal metadata | No tokens, private URLs, or signing keys | `NOT_RUN` |
| `LAB-IMP-01` | Consumer import | Critical components and edges ingested completely | `NOT_RUN` |

### 16.6. Task 5 — Analyze OS Package and Copied Binary Discrepancies

If an OS package has PURL `pkg:deb/...` lacking a distro qualifier, confirm package manager/distro/revision and generator support; **never fabricate qualifiers**. If the copied converter binary lacks a package entry, check whether file/hash/binary scans resolve name/version/vendor. When unknown, retain an inventory entry with **origin/evidence and low confidence** if the model supports it; **never craft a fake valid PURL** just to make dashboards accept the package.

For multi-platform releases, repeat OS/native library checks on amd64 and arm64; never apply one platform's SPDX/CycloneDX output to the entire index unless using a data model and evidence understood by consumers. Components differing by **architecture** can share a version while having different hashes; do not use bytewise checksums as the sole package version check.

### 16.7. Task 6 — Link to Kubernetes and Operations

In the lab cluster, inspect Pod status `imageID` and reconcile release records; never dump env/Secrets into reports. Fill out the table:

| Workload | Container Role | Resolved Digest | Platform | SBOM Artifact | Trust/Validation Status |
| --- | --- | --- | --- | --- | --- |
| `invoice-api` | main app | `NOT_VERIFIED` | `NOT_VERIFIED` | `NOT_VERIFIED` | `INCONCLUSIVE` |
| `invoice-api` | log sidecar if any | `NOT_VERIFIED` | `NOT_VERIFIED` | `NOT_VERIFIED` | `INCONCLUSIVE` |
| `invoice-api` | init container if any | `NOT_VERIFIED` | `NOT_VERIFIED` | `NOT_VERIFIED` | `INCONCLUSIVE` |

Verify scan/attestation passes before feeding downstream vulnerability platforms. Without Pod/registry access, never guess `imageID` from a Dockerfile or Helm chart; document the gap and who can supply valid evidence.

### 16.8. Task 7 — Risk Analysis and Decisions

Write a **risk register** covering at least five scenarios: wrong platform scanned, graph edge lost on conversion, OS PURL missing qualifier, wrong license inference, SBOM digest mismatch, copied binary omitted, or unverified registry referrer. For each, record **actor/T0 or root cause, preconditions, C/I/A impact, controls, tests/evidence, residual risk, owner, and decision**.

Example conditional decision matrix:

| Finding | Illustrative Decision | Rationale |
| --- | --- | --- |
| SPDX schema passes, CycloneDX drops critical edge | **NO_GO for using CycloneDX to assess transitive dependencies** | Consumer lacks needed graph; fix or report loss |
| Two BOMs differ in package counts due to clear source vs. final image scope | **INCONCLUSIVE** for parity; explain and reconcile scope | Neither generator is necessarily broken |
| BOM signed, but subject digest differs from running image | **NO_GO** for attestation trust | Does not prove inventory belongs to exact artifact |
| Package origin unknown, yet is a copied binary with other evidence | **CONDITIONAL_GO** only if scope/risk owner approves with remediation | Must document uncertainty; never fabricate PURL |
| Schema/graph/subject/consumer import pass and coverage measured | Eligible for **GO** per policy | Evidence sufficient within approved scope; does not prove zero CVEs |

### 16.9. Grading Rubric Sample

| Criterion | Passing Standard |
| --- | --- |
| **SPDX and CycloneDX** | Distinguishes versions, structures, roots, IDs, and dependency semantics |
| **Identity** | Distinguishes SPDXID/bom-ref/PURL/CPE/OCI digest with platform awareness |
| **Coverage** | Identifies OS vs. app vs. vendored/build/runtime packages and evidence sources |
| **Mapping** | Preserves root, graph direction, version qualifiers, and declared/concluded licenses or reports loss |
| **Validation** | Parse, schema, internal refs, subject, integrity, and consumer import tested individually |
| **Security** | No leaked secrets; verifies signer/subject; does not equate signed with complete/accurate |
| **Vulnerability** | Does not treat SBOM as VEX; does not conclude zero CVEs from empty inventory |
| **Operations** | Maps Pods/registry digests with owners, incident/rebuild/advisory triggers |

### 16.10. Gherkin Acceptance Test Specifications

```gherkin
Feature: Interoperable and trustworthy container SBOM exchange

Scenario: Producer creates two BOM formats from the same OCI image
  Given a trusted CI build with an immutable image manifest digest
  And the build platform and generator versions are recorded
  When the final image is scanned into SPDX and CycloneDX outputs
  Then both outputs declare supported format/schema versions
  And the subject metadata binds both BOMs to the same approved image
  And the expected application and OS package classes are represented

Scenario: Conversion preserves graph meaning
  Given an SPDX fixture where InvoiceAPI depends on ExampleCore
  And ExampleCore depends on ExampleUtils
  When the converter produces a CycloneDX BOM
  Then both dependency edges are represented with valid refs
  And critical license and identity information is retained or reported lost
  And the consumer does not claim complete graph if edges are missing

Scenario: A signed but mismatched BOM cannot justify deployment
  Given an approved image with digest A
  And an authentic SBOM attestation whose subject is digest B
  When the deployment policy evaluates the SBOM for digest A
  Then subject verification fails
  And the release is blocked for that association

Scenario: Runtime inventory covers all required Pod container roles
  Given a Kubernetes Pod with main and sidecar images
  When the inventory service resolves their actual image IDs
  Then each image is correlated to its own SBOM by digest and platform
  And a missing sidecar SBOM is reported as incomplete coverage
```

These scenarios are **expected specifications**. Never mark `PASS` if the test harness has not executed, image access is unauthorized, or tool versions are incompatible.

## 17. Common Pitfalls When Exchanging SPDX/CycloneDX

| Misconception | Why It Is Wrong / Incomplete | Proper Handling |
| --- | --- | --- |
| "SPDX and CycloneDX are two JSON filename extensions." | They have different **data models/schemas** | Parse per format/version and map structures/relationships |
| "Changing `spdxVersion` upgrades SPDX 2.3 to 3.x." | SPDX 3.x has a different model/profiles/serialization | Use version-specific converters and validators |
| "CycloneDX 1.6 is recent so all consumers understand 1.7." | Tools may support only one version or field subset | Pin compatibility matrix; validate outputs/consumer imports |
| "CycloneDX 1.7 can pass a 1.6 validator if unknown fields are stripped." | Stripping fields can lose meaning or violate schema | Target the real schema; convert with a loss report if needed |
| "SPDXID and PURL are the same kind of identifier." | SPDXID is a **local element reference**; PURL describes ecosystem packages | Keep both element IDs and external package coordinates |
| "CycloneDX `bom-ref` must be a PURL." | `bom-ref` is an internal key and may differ from PURL | Ensure unique refs and set `purl` in its own field when known |
| "Tag `app:1.0` suffices to bind a BOM to an image." | Tags can be repointed or rebuilt with the same version | Use resolved OCI digest/platform and trust binding |
| "Image index digest equals amd64 image digest." | Index and platform manifests are **different objects** | Store parent index and leaf manifest digests for multi-arch |
| "One AMD64 SBOM also describes ARM64." | Native libraries/OS packages can differ | Scan each platform or use an explicitly scoped aggregate model |
| "Presence in a BOM means the app actually calls it." | Inventory presence does not prove reachability | Use dependency graphs, runtime analysis/VEX as needed |
| "Two packages in the same image means A depends on B." | `CONTAINS`/co-location differs from `DEPENDS_ON` | Add edges only with evidence and accurate direction |
| "Two BOMs having 150 graph nodes means equivalence." | Packages/edges/IDs can differ while counts match | Compare identities, direct edges, root, licenses, and scope |
| "Converter exit 0 means no metadata was lost." | Converters may drop unsupported fields without failing | Require loss reports, semantic fixture diffs, and import tests |
| "License `NOASSERTION` means the source has no license." | It denotes **no assertion made** | Preserve uncertainty, triage evidence, and consult legal review |
| "Declared license equals concluded license." | Upstream declaration differs from analysis verdict | Preserve evidence levels or report loss on conversion |
| "PURL alone suffices to scan every distro package CVE accurately." | Distro release/arch/qualifiers/advisory sources matter | Verify origin/qualifiers and tool intelligence |
| "CPEs can be auto-generated from any package name." | Risks mis-matching upstream products vs. distros | Use trusted mappings; leave unknown when unverified |
| "Having a checksum guarantees the right image." | Package/file hashes differ from OCI manifests and may be placeholders | Verify **bytes of the hashed object** and digest binding |
| "SPDX `filesAnalyzed: false` means nothing was scanned." | It applies only to file-level analysis of that package | Verify package/file scope and scan methodology |
| "An SBOM with no CVEs means zero vulnerabilities." | An SBOM is inventory; DB time and reachability sit outside | Re-evaluate advisories, run scans, and apply VEX per scope |
| "Trivy ingesting another tool's BOM yields identical findings." | Custom metadata/detection context affects matching | Test tool compatibility and compare against direct scans |
| "A signed SBOM is guaranteed complete and accurate." | Signatures prove integrity/identity per trust policy, not coverage | Run separate schema/semantic/coverage/subject checks |
| "OCI referrers always travel with `docker pull`." | Registry/client support and fetch behavior vary | Test discover/fetch/verify/retention explicitly |
| "Dockerfile `COPY` covers all runtime dependencies." | Base OS, package managers, dynamically loaded components, and volumes can be missed | Scan the final artifact and supplement with runtime inventory |
| "A tool finding more packages is always better." | Extra entries may be false positives or build-only packages | Compare evidence, duplicates, and subject/scope |
| "If scanning fails, emit an empty BOM to keep CI green." | Empty inventories mask dangerous gaps | Fail/`INCONCLUSIVE`, log scanner errors, and retry validly |
| "Schema-valid file completes validation." | Graph IDs, subject, hashes, and licenses can still be wrong | Add semantic tests, trust, and coverage gates |
| "SBOMs can be published publicly because they lack passwords." | They can expose private packages, versions, and topology | Enforce disclosure access tiers and state completeness accurately |

## 18. Responding When an SBOM Is Wrong, Incomplete, or Misbound

### 18.1. Distinguishing Data Errors from Tampering Signs

**Scenario:** A vulnerability platform reports "no affected images" for a new advisory; SRE confirms a Pod uses the suspect package via runtime/image evidence. Possible causes:

- SBOM scanned the wrong **image digest/platform**, or the tag moved.
- Package PURL/CPE lacked distro version or sat inside a binary undetected by the scanner.
- A converter dropped components/dependency edges without reporting loss.
- The backend lacked support for a newer format/version and **silently ignored fields**.
- The advisory DB was stale or lacked the distro advisory.
- An actor modified the artifact, altered the referrer subject, changed CI config, or compromised the scanner.

**Do not conclude an attacker breached the system** before gathering evidence, yet do not close the issue solely because a scanner reports 0 findings. Triagers should preserve **digests, scanner/validator versions, artifacts, logs, and registry/cluster audits** in an appropriately restricted environment.

### 18.2. Phased Playbook

| Phase | Action | Required Output |
| --- | --- | --- |
| **1. Confirm** | Identify image digest/index+platform, suspect package, generator/tool version, source BOM, and conversion version | Exact timeline and actor/artifact, not just tag |
| **2. Preserve evidence** | Securely archive source BOM, converted BOM, signatures, validator/loss reports, CI run, and registry audit | Snapshot sufficient to reproduce and check for tampering |
| **3. Contain** | If policy requires, pause promotion/rollout relying on bad BOM; do not blindly force-delete production Pods | Containment decision balanced by risk/availability |
| **4. Root-cause** | Compare PURLs, qualifiers, package sources, graph, licenses, hashes, and subject binding | Classify as parser/metadata/coverage/trust issue |
| **5. Remediate** | Re-scan exact digest; fix/pin converter; augment detection policy/metadata per evidence | Verified new BOM or loss report |
| **6. Check integrity** | Verify signer/subject, audit CI/registry mutations and actor permissions | Distinguish bug vs. suspicious tampering; escalate IR if needed |
| **7. Sync consumers** | Resubmit version-correct BOM, invalidate stale inventory, rerun advisory matching | Backend import passes, findings updated, zero silent loss |
| **8. Review workloads** | Reconcile running image digests and actual remediation/rollouts | Know which Pods remain affected or inconclusive |
| **9. Postmortem** | Update CI gates, regression fixtures, access controls, alerting, and owners | Prevention plan, review triggers, and deadlines |

### 18.3. Signs of Artifact Tampering

When checksums/signatures/attestation subjects mismatch or registry audits show unexpected pushes/attaches from anomalous identities, treat as a **possible supply-chain integrity incident**: restrict publish rights, preserve logs, scope affected image/SBOM digests, investigate signer/CI/service credentials, rotate/revoke compromised credentials, and rebuild/release from a trusted pipeline as needed. Never simply edit a JSON field to "match the digest" if tampering is plausible.

An image can still run normally when its SBOM is swapped; green service health checks **do not rule out** supply-chain metadata compromise. Conversely, a package mapping bug does not automatically prove malware inside the image: obtain separate artifact integrity evidence.

### 18.4. Internal Information Exposed via BOM

SBOMs can reveal private package versions, internal registry URLs, or topology. If published publicly against policy, assess **which copies were downloaded/viewed**, restrict access, check references/comments/properties for secrets/credentials, rotate any real exposed secrets, standardize scoped BOM generation, and tighten disclosure controls. **Never include raw credentials in incident reports**; reference artifact IDs/digests and restricted case management.

### 18.5. Illustrative Incident Report

```yaml
# Illustrative internal report, not part of SPDX/CycloneDX format.
incident_id: SBOM-MISMATCH-DEMO-01
subject_image_digest: REPLACE_WITH_VERIFIED_DIGEST
platform: linux/amd64
producer_format: SPDX-2.3-JSON
consumer_format: CycloneDX-1.6-JSON
detected_symptom: missing_dependency_edge_in_consumer
confirmed_exposure: NONE_CONFIRMED_YET
inherent_risk: NOT_SCORED
evidence:
  original_bom_digest: REPLACE_WITH_BOM_DIGEST
  converted_bom_digest: REPLACE_WITH_BOM_DIGEST
  converter_version: REPLACE_WITH_VERSION
  registry_audit_reference: REPLACE_WITH_RESTRICTED_REFERENCE
checks:
  source_subject_match: NOT_RUN
  target_subject_match: NOT_RUN
  graph_parity: NOT_RUN
  signer_verification: NOT_RUN
  consumer_reimport: NOT_RUN
decision: INCONCLUSIVE
owner: supply-chain-security
remediation_due: REPLACE_WITH_APPROVED_DATE
```

Never flip `NOT_RUN` to PASS because of a clean dashboard screenshot. Every finding/incident must link **the exact image digest, tool version, timestamp, and evidence**; never attach SBOMs containing private details in public channels.

## 19. Implementation and Audit Checklist for SBOM Exchange

### 19.1. Subject, Scope, and Data Sources

- [ ] Know whether the BOM describes **source, build, post-build final image, image index/platform, runtime workload**, or another artifact type.
- [ ] Have a verified **immutable OCI image digest**, repository, and platform; never record only a mutable tag or app version.
- [ ] For multi-platform images, clarify whether the BOM applies to the index digest or per-platform manifests; never apply amd64 to arm64 without evidence.
- [ ] Define coverage scope: **OS packages, application libraries, vendored code, copied binaries, dynamic/runtime components, build-only**.
- [ ] Pin and record generator, scan flags/version; link source-of-truth commit/build ID where applicable.
- [ ] Record uninventoried scopes as **unknown/incomplete** with owners rather than silently omitting them.
- [ ] Never place multi-stage build-only packages into runtime BOMs as if present in the final image.

### 19.2. Schema Selection and Identifiers

- [ ] SPDX documents declare exact `spdxVersion`; SPDX 2.3 JSON is not read as SPDX 3.x JSON-LD.
- [ ] CycloneDX documents declare exact `bomFormat`/`specVersion` and use matching 1.6/1.7 validators per consumer contract.
- [ ] `documentNamespace`/`SPDXID` or `serialNumber`/`bom-ref` have valid semantics, unique refs, and zero dangling refs.
- [ ] Root component/subject is properly modeled; document/metadata is not mistaken for a runtime library.
- [ ] PURLs use accurate ecosystem/namespace/version/qualifiers; distro revisions and architectures are preserved.
- [ ] CPEs are populated only with valid mapping evidence; never fabricated from package name strings.
- [ ] Checksums declare exact algorithms and **bytes of the intended object**; distinguish image manifest, index, layer, package, and SBOM digests.
- [ ] Unknown licenses/versions/origins are never populated with fabricated values to pass dashboard validation.

### 19.3. Graph, Licenses, and Format Conversion

- [ ] `DESCRIBES`, `DEPENDS_ON`, `CONTAINS`, and other relationships preserve **exact direction and meaning**.
- [ ] CycloneDX `dependencies` have valid refs; root and direct/transitive graphs are tested with known fixtures.
- [ ] `SPDXID↔bom-ref` mapping is documented; component deduplication preserves occurrence/distro/arch context.
- [ ] SPDX declared/concluded licenses and supporting evidence are preserved or reported lost; `NOASSERTION` is never converted to `NONE`.
- [ ] Services, vulnerabilities/VEX, files, hashes, external references, and annotations/properties have a **loss policy** when unsupported.
- [ ] Converters are version-pinned, emit loss reports, and pass regression tests; never rely solely on exit code 0.
- [ ] Round-trip checks verify semantic graphs/identities/critical metadata rather than enforcing byte-for-byte JSON equality.
- [ ] Importers are tested end-to-end: reading PURLs, edges, licenses, and subject mappings rather than just HTTP 200/"import successful".

### 19.4. CI/Registry Trust and Kubernetes

- [ ] Final images are inventoried by digest in **trusted CI**; untrusted PRs lack production signing/push credentials.
- [ ] Scan inputs, generator outputs, and artifacts stay in access-controlled pipelines without leaking registry credentials in logs/URLs.
- [ ] Schema validation, semantic ref validation, subject verification, and coverage gates run prior to publication.
- [ ] SBOMs/attestations are signed/verified per release policy, confirming exact **subject digest and publisher identity**.
- [ ] Registries/artifact stores enforce fetch/retention/access policies and support referrers/attachments per actual toolchain.
- [ ] Kubernetes inventory joins `imageID`/manifest digests across **main/init/sidecar containers** to matching BOMs, not just `spec.image` tags.
- [ ] VEX/vulnerability advisories update independently of SBOMs; zero CVEs in an SBOM is never claimed as zero vulnerabilities.
- [ ] Runtime hardening, seccomp/LSM, non-root/rootless, secrets, IAM/RBAC, network, and monitoring are assessed **outside SBOMs**.

### 19.5. Validation, Quality, and Incident Handling

- [ ] Positive tests prove **generate/validate/convert/import** work against a fixture covering OS/app/graph/license.
- [ ] Negative tests prove invalid schemas, duplicate/dangling refs, dropped critical edges, wrong OCI subjects, and unsupported versions are blocked or clearly reported.
- [ ] Package identity sets/edges are compared rather than just component counts or file sizes.
- [ ] Mismatches between amd64/arm64 and mutable-tag rebuilds sharing the same app version are tested.
- [ ] Container registry scan permissions are tested, ensuring no tokens, private URLs, or secrets appear in generated metadata.
- [ ] Reports record `expected`, `observed`, tool version, image digest/platform, scope, timestamp, and owner; `NOT_RUN` never turns into PASS.
- [ ] Incident playbooks address missing/false packages, graph loss, SBOM tampering, misbinding, and credential/metadata disclosure.
- [ ] Re-evaluation triggers cover **new image digests, scanner/converter/schema changes, new advisories, new runtime deployments, and base image patches**.
- [ ] Approvers govern residual risk/exceptions with scope/expiry/remediation and consumer/partner notification procedures if an SBOM is wrong.

## Technical References

The resources below guide structure and **version-specific compatibility verification**. When implementing, check your exact toolchain and schema instead of copying outputs across versions:

1. [SPDX Specification 2.3.1 — SPDX 2.3 Model](https://spdx.github.io/spdx-spec/v2.3/).
2. [SPDX 2.3.1 — Package Information, Files Analyzed, Checksums](https://spdx.github.io/spdx-spec/v2.3.1/package-information/).
3. [SPDX 3.0.1 — Model and Serializations](https://spdx.github.io/spdx-spec/v3.0.1/serializations/).
4. [CycloneDX — Specification Overview, Versions, and Media Types](https://cyclonedx.org/specification/overview/).
5. [CycloneDX v1.6 JSON Schema (Official Repository)](https://github.com/CycloneDX/specification/blob/master/schema/bom-1.6.schema.json).
6. [CycloneDX v1.7 JSON Reference](https://cyclonedx.org/docs/1.7/json/).
7. [CycloneDX CLI — Validation and Conversion Operations](https://github.com/CycloneDX/cyclonedx-cli).
8. [Syft — Output Formats and SBOM Generation](https://oss.anchore.com/docs/guides/sbom/formats/).
9. [Syft — Command Line Reference and Conversion Cautions](https://oss.anchore.com/docs/reference/syft/cli/).
10. [Trivy — SBOM Generation](https://trivy.dev/docs/latest/supply-chain/sbom/).
11. [Trivy — SBOM Scanning and Custom Metadata Notes](https://trivy.dev/docs/dev/docs/target/sbom/).
12. [Package URL Specification (PURL)](https://github.com/package-url/purl-spec).
13. [OCI Image Specification](https://github.com/opencontainers/image-spec).
14. [Kubernetes — Images Concept and Image References](https://kubernetes.io/docs/concepts/containers/images/).

## Conclusion

**SPDX and CycloneDX both serve software component data exchange, yet they are not two names for the same JSON structure.** SPDX 2.3 organizes documents, packages/files, and relationships; CycloneDX 1.6 organizes BOM metadata, components, services, and dependency graphs. Newer releases like SPDX 3.x or CycloneDX 1.7 introduce models, features, and serializations that must be **agreed upon, version-pinned, and validated**. During conversion, the critical elements are **subject digests, package identities, roots, dependency relationships, licenses/evidence, coverage, and unmapped data**.

In `DEVSECOPS_CONTAINER_SECURITY`, a trustworthy SBOM pipeline does more than emit `sbom.json`: it **scans the exact final image/platform → binds the exact OCI subject digest → produces version-valid SPDX/CycloneDX → validates schema and semantics → reports conversion loss → protects integrity/provenance → publishes and ingests cleanly → links to actual Pods and updates against new advisories**. When evidence is missing, declare scope and `INCONCLUSIVE` openly—never fabricate a dependency, PURL, CPE, or license to turn dashboards green. Preserving **data interoperability without losing semantics or misbinding artifacts** is what makes SBOMs effective for vulnerability scanning, compliance, registry protection, Kubernetes operations, and incident response.
