# Dependency inventory

A team developing a Java service uses Spring Boot, a JSON processing library, an HTTP client, a database driver, and a container base image. In the build file, the team only sees a few directly declared dependencies. However, the actual release may contain dozens or hundreds of transitive libraries, native components, and operating system packages from the base image. If a vulnerability advisory appears tomorrow for a library pulled in transitively, the team must answer immediately: **which services, which releases, and which environments are running the affected version?**

Without a reliable dependency inventory, the team might have to search manually across multiple repositories, re-scan every system, or worse, conclude "not affected" simply because the library name does not appear in the build file. This is the problem **dependency inventory** solves.

A **dependency inventory** is a structured catalog of the software components that a product, service, artifact, or build process **depends on**, including identifiers, actual versions, dependency relationships, origins, usage scope, owners, and verification evidence. The inventory must be updated whenever code, builds, artifacts, or deployment environments change.

In the **SECURITY_SECURITY_ASSURANCE** module, dependency inventory is a foundational artifact enabling the organization to prove that software supply chain risks have been identified, tracked, assessed, treated, and verified. The goal is not merely "having a package list," but establishing a traceability path **component → product/artifact → risk → security control → evidence → release and operational decision**.

## 1. What is a dependency inventory and what questions must it answer?

A useful inventory can answer:

- **Which components** does the product use, including those not directly declared?
- Which **exact version** was resolved or packaged in a release?
- Why is a component present: declared directly or pulled in by another library?
- Does it participate in **runtime, build, test, plugins, packaging tools**, or the container?
- Which source provided the package, and what are its checksum/digest or origin evidence?
- Is the component **on the execution path** of a critical feature, or used only in testing?
- Which releases, images, and environments are involved if a new vulnerability emerges?
- Who is responsible for assessing, upgrading, removing, or accepting the risk?
- Which vulnerability scan results, license reviews, provenance, and remediation decisions are tied to the component?
- Does the evidence reflect the **deployed artifact** or merely what was planned in source code?

### 1.1. Distinguishing inventory, dependency graph, and SBOM

| Concept | Focus | Limitations to remember |
| --- | --- | --- |
| **Dependency inventory** | Managed catalog: components, versions, origins, usage scope, owners, related releases, and status | Reliability depends on collection and update methods |
| **Dependency graph** | Relationships showing which component depends on which | Does not by itself prove the artifact was built/deployed exactly per the graph |
| **SBOM (Software Bill of Materials)** | Software component manifest in a structured format, typically used for exchange and automation | An SBOM may be a point-in-time build snapshot; does not by itself prove security |
| **SCA (Software Composition Analysis)** | Component analysis, typically matching against known vulnerabilities, licenses, and policies | Detection depends on coverage, data sources, matching, and exploit context |
| **Artifact provenance** | Evidence of which source, process, tools, and environment produced the artifact | Does not by itself prove all dependencies are vulnerability-free |
| **VEX (Vulnerability Exploitability eXchange)** | Impact assessment information for a product regarding a specific vulnerability | Does not replace investigation, technical data, and impact verification |

Inventory can be built from multiple sources: dependency resolvers, lockfiles, build logs, SBOMs, package manifests, container scanners, artifact inspection, and operational data. **An SBOM is an important representation, not the entire inventory governance process.**

### 1.2. An inventory must have a clear scope

There is no single "universal dependency list" valid for all questions. You must define whether the inventory represents:

- A **repository** at a specific commit?
- A **module** or a specific dependency configuration?
- A built **artifact** (JAR, WAR, image, binary)?
- A **release** comprising multiple services and artifacts?
- A **deployment** running in a specific region/cluster/tenant?
- A **build chain** with compilers, plugins, CI actions, runners, and packaging tools?
- An **external service** the application requires to operate?

For example, the `testRuntimeClasspath` inventory contains JUnit and test libraries, whereas the production image's runtime inventory may exclude them. Both are valuable, but they serve different risk analyses.

## 2. Types of dependencies to identify

### 2.1. Direct and transitive

A **direct dependency** is a component declared directly, such as an HTTP library. A **transitive dependency** is pulled in via another dependency. A vulnerability three layers deep in the graph can still impact the application.

Hypothetical example:

```mermaid
flowchart LR
    A["document-api 2.7.0"] --> B["web-framework"]
    A --> C["file-processing-client"]
    A --> D["database-driver"]
    B --> E["json-library"]
    C --> F["archive-reader"]
    F --> E
    E --> G["buffer-utils"]
```

Here `json-library` is pulled in through two paths. The inventory should report the **single final resolved version**, the dependency paths, and, if a conflict occurred, the version selection rule. Do not list two copies as two independent components solely because it has two parents if the actual artifact only includes one version.

### 2.2. Dependencies by lifecycle stage and purpose

| Scope | Examples | Security concerns |
| --- | --- | --- |
| **Runtime** | Frameworks, parsers, HTTP clients, database drivers | Does untrusted data pass through the component; exposure and impact |
| **Compile / provided** | APIs, annotation processors, compile-time libraries | Is the component actually in the artifact or supplied by the platform? |
| **Test** | Test frameworks, mock servers, testcontainers | Does it run in CI with secrets/credentials; does it affect test quality and trust? |
| **Build tool/plugin** | Gradle/Maven plugins, code generators, bundlers | Capable of running code in pipeline; accesses source, secrets, and artifacts |
| **Container/OS** | Base image, libc, OpenSSL, OS packages | Native vulnerabilities and base image risks |
| **Vendored / copied code** | Source or binaries copied into the repository | Clear inventory/version/origin, or missed by resolvers? |
| **Downloaded at runtime** | Plugins, models, scripts, or packages fetched at runtime | Are source and integrity verified; visible to build inventory? |
| **External service** | Identity provider, OCR API, managed message broker | Data paths, contracts, SLAs, and supplier responsibilities |
| **Infrastructure tool** | Terraform providers, CI actions, Helm charts | Can alter infrastructure or access permissions; needs separate governance |

A dependency not packaged into the application can still be a **supply chain risk**. A build plugin can run with broad privileges on the CI runner; a malicious CI action can steal deployment tokens even though it never appears in the runtime SBOM.

### 2.3. "Hard-to-see" dependencies

An inventory relying solely on `pom.xml` or `build.gradle` can miss:

- JARs copied manually into a `libs/` folder;
- dependencies fetched from URLs, Git branches, or private registries;
- code or native libraries embedded inside JARs/shaded/fat JARs;
- libraries loaded via reflection, `ServiceLoader`, or plugin mechanisms;
- executables or tools downloaded via shell commands in a Dockerfile;
- components in container base images and multi-stage images;
- packages installed after application startup;
- server/application container packages outside the artifact;
- CI/CD scripts, actions, and plugins;
- transitive components transformed or stripped of metadata inside the artifact.

Therefore, combine **source analysis, build resolution, artifact inspection, container inspection, and runtime observation** rather than relying on a single tool.

## 3. Data fields an inventory should include

A minimum component record must identify **what it is, where it is present, where it came from, who owns it, and what evidence supports it**.

| Field | Purpose | Illustrative example |
| --- | --- | --- |
| `component_id` | Stable internal identifier | `CMP-017` |
| `name` | Component name | `example-json-parser` |
| `version` | Actual resolved/packaged version | `4.2.1` |
| `ecosystem` | Package management mechanism | Maven, npm, PyPI, OCI, OS package |
| `purl` / identifier | Standardized identifier when possible | `pkg:maven/com.example/example-json-parser@4.2.1` |
| `supplier/source` | Supplier/registry/repository | Verified registry or source |
| `checksum/digest` | Content-specific identifier | `sha256:<digest>` |
| `direct_or_transitive` | How the component appeared | Transitive via `file-processing-client` |
| `dependency_scope` | Compile, runtime, test, build, container… | Runtime |
| `introduced_by` | Parent/dependency path or copy source | `file-processing-client → archive-reader` |
| `artifact_ref` | Release/artifact containing the component | `document-api:2.7.0` and image digest |
| `environment` | Where the component is used | Production, specific cluster/region |
| `license` | License info needing review | Per metadata and verified when needed |
| `owner` | Responsible person or team | Document Platform Team |
| `discovered_by` | How and when inventory was generated | Build resolver + container scanner |
| `evidence_ref` | Link to report, SBOM, or artifact | Build ID, SBOM ID |
| `assessment` | Findings, impact level, and decisions | Ticket, risk record, VEX if available |
| `last_verified` | Most recent reconciliation with actual state | Timestamp |

**Package URL (purl)** supports ecosystem-aware package identification. For components lacking a suitable purl, use another identifier while specifying the namespace and collision avoidance. **CPE** helps link to vulnerability data, though package ↔ CPE mapping is not always one-to-one and risks misidentifying products.

### 3.1. Declared version differs from resolved version

A build file may declare a version range or rely on version management via a BOM/plugin. Thus:

- `declared_version`: what the developer or config requested;
- `resolved_version`: the version actually selected by the dependency resolver;
- `packaged_version`: the actual version inside the artifact or image;
- `deployed_version`: the artifact running in a specific environment.

All four values can differ. When assessing vulnerabilities, looking only at the *declared* version can lead to wrong conclusions. An assurance inventory should prioritize versions **actually participating in the build and release**, while recording selection provenance.

### 3.2. An illustrative record

```yaml
component:
  id: "CMP-017"
  ecosystem: "maven"
  name: "com.example:example-json-parser"
  purl: "pkg:maven/com.example/example-json-parser@4.2.1"
  declared_version: "<managed-by-bom-or-dependency-rule>"
  resolved_version: "4.2.1"
  scope: "runtime"
  direct: false
  parents:
    - "com.example:file-processing-client@3.0.0"
  source_registry: "<trusted-repository>"
  artifact_checksum: "sha256:<package-digest>"
  artifact_context:
    service: "document-api"
    release: "<release-id>"
    image_digest: "sha256:<image-digest>"
    environment: "production"
  owner: "document-platform-team"
  inventory_evidence:
    - "<dependency-graph-report>"
    - "<sbom-ref>"
    - "<artifact-inspection-report>"
  findings: []
  assessed_at: "<timestamp>"
```

The package name and version above are **hypothetical for learning purposes** and do not assert that such a package exists or contains vulnerabilities. Real inventories must rely on actual resolver outputs, artifacts, and trustworthy data sources.

## 4. Building an inventory through a repeatable process

A good process must answer "where did the data come from?" and "how do we know the inventory still matches what is running?".

### Step 1: Define the inventory subject and boundaries

Specify service, module, repository, branch/commit, build configuration, platform, OS/architecture, artifact, and target environment. Determine whether the inventory covers runtime only or also build/test/CI, containers, infrastructure, and external services.

For example, the subject could be: `document-api` release `2.7.0`, Linux/amd64 and Linux/arm64 images, running on production clusters A and B. If images for the two architectures have different native components, distinguish the inventory by platform rather than merging without explanation.

### Step 2: Collect declared dependencies

Read metadata from build tools and package manifests, such as `pom.xml`, Gradle configs, package manifests from other ecosystems, version catalogs/BOMs, and lockfiles if present.

Do not overlook plugins, buildscript dependencies, dependencies pulled in via templates, or auxiliary config files. Metadata in source describes **build intent**, not yet the final artifact.

### Step 3: Resolve the full graph for the used configuration

Perform dependency resolution matching the module, scope, and build environment. Capture final versions, dependency paths, conflict resolution reasons, and source repositories.

Dependencies used in `runtimeClasspath` may differ from `testRuntimeClasspath`. On the JVM, also distinguish compile paths, runtime paths, and libraries packaged per plugin/packaging model.

### Step 4: Inspect the post-build artifact

Build the artifact via the approved pipeline and reconcile packaged libraries, embedded JARs, shaded classes, native binaries, downloaded resources, and externally sourced dependencies.

If the artifact is built using multi-stage builds, distinguish dependencies present only in the builder image from components present in the final image. Both carry risk, but not the same exposure.

### Step 5: Supplement container and OS layers

When running via OCI/container images, collect the base image digest, OS packages, runtime libraries, auxiliary binaries, and image configuration. Never rely on `latest` or mutable tags to identify content.

When an application runs on a managed platform, define boundaries: team-owned components, platform-provided components, and how security advisories are tracked for components outside direct control.

### Step 6: Record components outside package managers

Include vendored code, dynamically loaded plugins, scripts, executables, manually copied binaries, models, or externally fetched components. These may require manual declaration with an owner and evidence, or supplemental inventory methods.

### Step 7: Normalize, reconcile, and identify gaps

Normalize identifiers (purl, package coordinates, digests), classify scopes, deduplicate reasonably, and record parent paths. Reconcile resolver outputs with artifact/container scans.

If the resolver reports a library that the artifact scanner does not see, do not assume one source is definitely wrong. Analyze: is the library build-only? Stripped by optimization? Shaded so metadata vanished? Did the scanner skip the format? Document the cause and uncertainty level.

### Step 8: Link owners, risks, and decisions

Each component or component group needs an owner and an update management plan. Link findings to the right component/release; upon fixing, record the new version, retest evidence, and rationale if an older dependency remains in another release.

### Step 9: Update continuously and retain history

Regenerate inventory when dependencies, build plugins, base images, artifacts, or environments change. When a new vulnerability advisory appears, the inventory does not change, but **the component's risk assessment may change**. Thus, you need both release snapshots and the ability to reconcile current status.

```mermaid
flowchart TD
    A["Service / release / environment scope"] --> B["Manifest, BOM, lockfile, plugin"]
    B --> C["Resolve dependency graph"]
    C --> D["Build identified artifact"]
    D --> E["Inspect artifact, image, and OS packages"]
    E --> F["Reconcile runtime, vendored, and extra sources"]
    F --> G["Normalize inventory / SBOM"]
    G --> H["SCA + risk assessment + owner"]
    H --> I["Evidence and release decision"]
    I --> J["Track CVEs, changes, deployments"]
    J --> G
```

## 5. Java example: inventory of a document management service

Suppose `document-api` uses Spring Boot, a document processing library, a database driver, and a build tool. In an illustrative Gradle config:

```groovy
// Illustrative example of the concept, not a complete runnable configuration.
plugins {
    id 'java'
    id 'org.springframework.boot' version '<approved-plugin-version>'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'com.example:document-parser:3.0.0'
    runtimeOnly 'org.postgresql:postgresql'
    testImplementation 'org.junit.jupiter:junit-jupiter'
}
```

This list **does not** show all resolved versions. Some versions may be managed by BOMs/plugins; `document-parser` may pull in ZIP, XML, and cryptography libraries. When analyzing an advisory, trace the exact actual version.

### 5.1. Commands used to investigate dependencies

The commands below are only reference examples when working in an appropriate Java project; task names, plugins, configurations, and outputs may differ. They **were not executed** to create this lesson.

**Gradle:**

```bash
# List the runtime graph for an existing configuration in a Java project.
./gradlew dependencies --configuration runtimeClasspath

# Inspect why a dependency appears and which version was selected.
./gradlew dependencyInsight \
  --configuration runtimeClasspath \
  --dependency example-json-parser
```

**Maven:**

```bash
# Dependency tree of a Maven project with the corresponding plugin.
mvn dependency:tree

# Filter to a specific artifact group to investigate (illustrative example).
mvn dependency:tree -Dincludes=com.example:example-json-parser
```

A dependency tree reveals the resolution graph, but may not reflect every component in the final container or dynamically loaded libraries. Inspect the artifact and image; never use a single command as proof of complete inventory.

### 5.2. Example direct and transitive components

| Hypothetical component | Source of appearance | Scope | Review points |
| --- | --- | --- | --- |
| `spring-boot-starter-web` | Directly declared | Runtime | Framework and build-managed version |
| `document-parser` | Directly declared | Runtime | Processes untrusted files |
| `example-json-parser` | Transitive via `document-parser` | Runtime | Resolved version, data parsing surface |
| `postgresql driver` | Directly declared | Runtime | Credential scope and driver version |
| `junit-jupiter` | Directly declared | Test | Do not assume it is present in the production image |
| `Gradle plugin` | Build config | Build | Runs code in CI; can access artifacts and credentials |
| `base-image OS library` | Container image | Runtime native | OS vulnerabilities, architecture, and digest |
| `CI action` | Pipeline configuration | Build / supply chain | Token permissions, version pinning, trusted source |

The table above illustrates sample relationships only, not actual dependency resolution outputs from Spring Boot or Gradle. In real implementations, record versions, checksums, and sources from the project's build outputs.

### 5.3. Scenario missed by checking only direct dependencies

Suppose `document-parser 3.0.0` depends on `archive-reader 2.5.0`, and `archive-reader` pulls in `example-json-parser 4.2.1`. A new advisory affects this parser version.

If the team only searches for `example-json-parser` in `build.gradle`, they may not find it. An inventory with a dependency graph traces:

`document-api → document-parser → archive-reader → example-json-parser`.

Next, verify the packaged version, actual code paths, data sources entering the parser, and controls. If an update is needed, upgrade the parent dependency or use a supported version-selection mechanism, verifying compatibility and re-running security/regression tests. Do not force a new version just to "clear the alert" without understanding compatibility or root cause.

## 6. SBOM: structured manifest for products and artifacts

A **Software Bill of Materials (SBOM)** describes components and certain relationships between them, supporting inventory data exchange, vulnerability analysis, and supply chain traceability.

Common formats include **CycloneDX** and **SPDX**. Selection should be based on tool compatibility, customer requirements, and collectable data completeness. An SBOM generated in CI at build time binds to a specific release; an image SBOM provides visibility into OS packages and artifact contents.

### 6.1. Distinguishing SBOM generation sources

| Source | Strengths | Typical limitations |
| --- | --- | --- |
| **Manifest / lockfile** | Has declared info, versions, and resolver relationships | Does not fully see vendored binaries or OS packages |
| **Build dependency resolution** | Sees graph and selected versions per config | May not reflect final packaging |
| **JAR/WAR/binary scan** | Closer to actually packaged components | Shaded/minified libraries may lose metadata |
| **OCI/container image scan** | Sees OS packages and many runtime components | Cannot automatically know components loaded dynamically after start |
| **Runtime observation** | Can see libraries/versions actually loaded | Only observes executed behavior and observation window; may miss rare paths |
| **Supplier information** | Supplements black-box or third-party-managed components | Granularity and verifiability vary |

Often **multiple SBOMs at different layers** are needed, e.g., application SBOM, image SBOM, and build dependency data. Clearly indicate which components belong to runtime, build, or external services to avoid confusion.

### 6.2. Simplified SBOM data sample

The JSON example below **illustrates conceptual structure only; it is not a complete or schema-valid CycloneDX/SPDX file**:

```json
{
  "subject": {
    "service": "document-api",
    "release": "<release-id>",
    "artifactDigest": "sha256:<image-digest>"
  },
  "generatedAt": "<timestamp>",
  "components": [
    {
      "name": "com.example:document-parser",
      "version": "3.0.0",
      "purl": "pkg:maven/com.example/document-parser@3.0.0",
      "scope": "runtime"
    },
    {
      "name": "com.example:example-json-parser",
      "version": "4.2.1",
      "purl": "pkg:maven/com.example/example-json-parser@4.2.1",
      "scope": "runtime"
    }
  ],
  "relationships": [
    {
      "from": "com.example:document-parser@3.0.0",
      "to": "com.example:example-json-parser@4.2.1",
      "type": "depends_on"
    }
  ]
}
```

In real systems, follow the exact schema and reference mechanism of the chosen format; store ID, generator tool info, timestamp, digest, and artifact linkage. Do not treat a JSON file labeled "SBOM" as proof of standard conformance.

### 6.3. An SBOM does not by itself prove security

An SBOM can be **complete yet contain exploitable dependencies**. Conversely, a scanner-generated SBOM may miss hard-to-identify components and underreport. An SBOM is only evidence of composition; assurance requires provenance checks, risk assessment, verification, configuration checks, exploitability analysis, and remediation results.

Do not claim "clean SBOM" simply because CVE database matching returns empty. Undisclosed bugs, mismatched identifiers, components without data, or application logic flaws may still exist.

## 7. Linking dependencies to deployed artifacts

One of the hardest inventory questions is: "Are these the dependencies of **what is actually running**?"

### 7.1. Four traceability steps

1. **Source baseline:** commit and build configuration used.
2. **Build evidence:** build ID, resolution graph, SBOM, test results, and artifact digest.
3. **Release metadata:** which artifact was approved, which policy applied, and whose decision authorized it.
4. **Deployment record:** environment, cluster, image digest/binary checksum, and deployment timestamp.

```mermaid
flowchart LR
    C["Source commit + build inputs"] --> B["Build run"]
    B --> S["Resolved graph / SBOM"]
    B --> A["Artifact digest"]
    S --> R["Security assessment"]
    R --> D["Release decision"]
    A --> D
    D --> P["Deploy by digest"]
    P --> V["Runtime inventory / drift check"]
    V --> R
```

If the pipeline scanned image `sha256:A` while production runs `sha256:B`, scan evidence for A **does not automatically apply** to B. Differences must be reconciled or re-verified. Similarly, tag `v2.7` can be overwritten in an uncontrolled registry; digest is the appropriate content identifier for verification.

### 7.2. Image variants and platforms

An OCI manifest may point to multiple images by OS/architecture. When native vulnerability analysis is needed, the inventory must know the actual platform and image digest in use, not just the top-level manifest tag.

### 7.3. Drift and post-deployment changes

If containers load plugins at runtime or servers install packages outside the pipeline, build-time inventory may no longer reflect reality. Decide which runtime changes are allowed, verify integrity, and detect drift. In immutable deployments, prefer controlled rebuild/redeploy over manual production edits.

## 8. Using inventory to manage dependency vulnerabilities

Dependency inventory enables fast responses to vulnerability advisories, but must be paired with **Software Composition Analysis (SCA)** and exploit context evaluation.

### 8.1. From advisory to blast radius

A handling workflow can be:

1. Intake advisory, CVE, GHSA, OSV, or trusted vendor notice.
2. Normalize component identifier, ecosystem, and affected version range.
3. Cross-reference against inventory and SBOM by **resolved/packaged version**.
4. Locate artifacts, releases, and deployments still using the component.
5. Examine code paths, inputs, privileges, exposure, configuration, and compensating controls to assess actual risk.
6. Prioritize remediation, update, mitigation, or removal.
7. Rebuild, run tests, re-check SBOM and SCA results.
8. Confirm the new artifact is deployed; track remaining old versions.
9. Record findings, evidence, owners, residual risk decisions, and review deadlines.

**A CVE does not mean every product using the same library name is exploitable.** Impact depends on exact version, build mechanism, code path, flaw characteristics, and runtime configuration. However, do not conclude "not affected" merely because exploit proof has not yet been seen.

### 8.2. Severity scores and urgency

CVSS provides technical severity information in an evaluated context; it does not replace asset, exposure, and specific risk analysis. Signals like active exploitation in the wild, advisory reliability, and deployment prevalence help prioritize.

A dependency exposed via an untrusted file-parsing endpoint is prioritized differently from a package running only in an isolated test job. Still, a build dependency with access to deployment tokens can pose very high risk even though it is absent from runtime.

### 8.3. Distinguishing matching outcomes

| Status | Meaning | Action |
| --- | --- | --- |
| **Confirmed affected** | Evidence indicates version/scope is impacted | Remediate or mitigate per policy |
| **Potentially affected** | Matching info or exploit conditions are incomplete | Investigate and maintain provisional assessment |
| **Not affected with justification** | Specific technical basis to conclude non-impact | Store analysis, limits, and review triggers |
| **Fixed** | Version/control updated and verified in artifact | Store retest and deployment evidence |
| **Unknown / insufficient data** | Missing version, source, or evidence | Supplement inventory/verification; do not assume safe |

A **VEX** document can communicate vulnerability impact status for a product, but its value depends on technical rationale, granularity, and source trustworthiness. VEX does not replace product verification or the risk owner's responsibility.

## 9. Example: handling a transitive vulnerability

Suppose an advisory states that hypothetical library `example-json-parser` has an issue parsing untrusted input in certain versions. The organization needs to determine impact on `document-api`.

**Inputs from inventory:**

- `document-api` runs in production with image digest `sha256:A`.
- `document-parser 3.0.0` is a direct dependency.
- `archive-reader 2.5.0` is a transitive dependency.
- `example-json-parser 4.2.1` is a runtime transitive dependency.
- The service accepts untrusted files via an upload API and forwards content to workers.

**Handling steps:**

1. Cross-reference the advisory against version `4.2.1`, verifying package identity and flaw conditions.
2. Identify the parser usage path from the file-handling component; verify whether a code path executes on user input.
3. Identify all production releases containing image digest `sha256:A`, across all clusters/regions.
4. Check existing controls like file type restrictions, size limits, sandboxing, and worker permissions; do not assume they eliminate the risk.
5. Evaluate upgrading `document-parser` or a compatible transitive version, replacing the library, or applying temporary mitigations.
6. Rebuild the artifact; compare pre/post inventories to confirm the affected version is gone from the new artifact.
7. Run regression tests for upload, parsing, tenant permissions, error handling, and performance; run appropriate security tests.
8. Deploy the approved release; verify no deployments remain on the old artifact within remediation scope.
9. Record ticket, evidence, timestamp, and residual risk decisions.

**Crucial point:** if the patch landed in the main branch while some production pods still run the old image, "fixed" in the repository is not "remediated across deployment scope." Inventory must track both **released** and **deployed** states.

## 10. Ensuring dependency provenance and integrity

Inventory shows which components are present, while supply chain security addresses **who supplies the component, whether it can be substituted, and whether the pipeline executes untrusted code**.

### 10.1. Typical threats

- **Dependency confusion:** internal package name fetched from public registry due to misconfiguration or source priority.
- **Typosquatting:** package with a name similar to a popular library introduced by mistake.
- **Maintainer/repository compromise:** attacker seizes publishing rights for a trusted package.
- **Malicious update:** new version adds unwanted behavior without any CVE.
- **Build/plugin compromise:** plugin, action, or script runs in CI with broad permissions.
- **Artifact substitution:** downloaded binary or image tag swapped after inspection.
- **Compromised mirror/registry:** upstream source returns unexpected content.

### 10.2. Applicable controls

1. Use approved repositories/registries with explicit source priority configuration.
2. Restrict permissions to add dependencies or change registries for sensitive code.
3. Review new packages by risk, especially poorly maintained ones or those with unusual maintainer changes.
4. Pin versions appropriately; use locking/verification where ecosystem and tools support it.
5. Verify checksums, digests, signatures, or provenance via trusted mechanisms.
6. Restrict CI runner privileges, credentials, and secrets readable by dependencies/plugins.
7. Separate build permissions from deployment permissions where possible.
8. Store immutable artifacts; verify deployed artifacts match approved artifacts.
9. Monitor abnormal behavior and security advisories from trusted sources.
10. Maintain procedures to revoke or quarantine dependencies identified as malicious.

**Pinning does not automatically guarantee safety:** a pinned version can still be vulnerable or already malicious. **Hashes do not prove source trustworthiness if fetched from the same compromised source without a trusted channel.** Combine source policies, provenance, and risk-based checks.

## 11. Automating inventory in CI/CD

Inventory should be generated as part of the release build flow rather than entered manually post-deployment.

A conceptual pipeline:

```mermaid
flowchart TD
    A["Pull request changes dependency / build"] --> B["Review source and changes"]
    B --> C["Resolve dependencies"]
    C --> D["Build digest-identified artifact"]
    D --> E["Generate app SBOM + image SBOM"]
    E --> F["Normalize + compare inventory baseline"]
    F --> G["SCA + source/integrity checks"]
    G --> H{"Policy and evidence gate"}
    H -->|Pass| I["Release verified artifact"]
    H -->|Missing / Fail| J["Triage, supplement, or fix"]
    J --> C
    I --> K["Track deployed inventory and new advisories"]
    K --> G
```

### 11.1. Minimum inventory policy

The YAML example below **describes a policy**, not directly executable syntax for a specific CI tool:

```yaml
policy:
  id: "DEPENDENCY-INVENTORY-PRODUCTION"
  version: "1.0"
  scope:
    environment: "production"
    artifacts: ["application", "container-image"]
  required:
    - subject_artifact_digest_present
    - source_commit_and_build_id_present
    - resolved_runtime_dependency_inventory_present
    - container_package_inventory_present
    - inventory_timestamp_and_generator_present
    - critical_components_have_owner
    - known_critical_findings_triaged
  decisions:
    on_missing_inventory: "BLOCK"
    on_mismatched_artifact: "BLOCK"
    on_unassessed_critical_finding: "NEEDS_REVIEW"
    on_inventory_parse_error: "BLOCK"
  exceptions:
    require_authorized_approver: true
    require_expiration: true
    require_scope_and_mitigation: true
```

These fields must be verified from trusted sources, not simply accepted from JSON self-submitted by a PR author. A gate that only displays warnings without blocking deployment is not an effective enforcement mechanism.

### 11.2. Comparing baselines and detecting changes

When a pull request modifies dependencies, the pipeline can report:

- **New** components: newly appearing in the graph/artifact.
- **Removed** components: no longer present.
- **Updated** components: version/source/digest changed.
- **Changed** relationships: parent/scope differs from before.
- **Unresolved** components or those lacking trusted identifiers.
- **Disallowed** components or those needing policy review.

Note: build file changes do not always alter the artifact; conversely, mutable base image tags or dynamic dependencies can alter components without any source code changes. Comparing inventory against the actual artifact detects both scenarios.

### 11.3. Protecting evidence

Inventory reports and SBOMs need timestamps, build ID, generator tool and version, data sources, artifact digest, policy version, and trusted storage. Protect against unauthorized modification/deletion and retain history to trace past releases.

Inventories can reveal architecture and unpatched components. Therefore, classify them, control access, and share only per obligation/purpose; do not publicly expose full production inventories by default.

## 12. Traceability: from dependency to security claim

An assurance record should present **Claim – Argument – Evidence**.

**Illustrative claim:**

> **CLM-SC-02:** Within the assessed release and environment scope, critical runtime dependencies and container packages of `document-api` have been identified, bound to the deployed artifact, checked against known vulnerability intelligence, and findings addressed per risk policy.

This is a scoped claim, **not** an assertion that "the product has no vulnerabilities."

**Argument:**

- Builds use controlled sources and tools.
- Dependency resolution and artifact/container inventories were collected and reconciled.
- Components are identified and linked to releases and environments.
- SCA/advisory reviews are performed on current inventory.
- Findings exceeding thresholds have owners, remediation status, or valid exceptions.
- Deployments are verified to match the assessed artifact.

**Evidence:**

| Sample Evidence ID | Artifact | What it supports | Limitations |
| --- | --- | --- | --- |
| `EV-SC-01` | Dependency tree and resolver metadata | Versions and graph relationships per configuration | May miss vendored/native components |
| `EV-SC-02` | Application SBOM | Application components at build time | Depends on generation method |
| `EV-SC-03` | OCI image SBOM | OS packages and many packaged components | May not see dynamically loaded plugins |
| `EV-SC-04` | Build ID, source commit, image digest | Connects evidence to artifact | Does not prove absence of vulnerabilities |
| `EV-SC-05` | SCA report and risk triage | Advisories reviewed | May miss undisclosed CVEs or have matching errors |
| `EV-SC-06` | Finding/retest/approval | How specific risks were handled | Valid only for recorded scope/decisions |
| `EV-SC-07` | Deployment inventory | Where the assessed artifact is running | Needs updates on rollout/drift |

### 12.1. Requirement – control – evidence traceability matrix

| Requirement | Control | Verification | Evidence | Illustrative status |
| --- | --- | --- | --- | --- |
| `SR-SC-01`: runtime dependencies identified | Resolver + SBOM + artifact scan | Reconcile graph and artifact | `EV-SC-01..03` | Pending vendored JAR check |
| `SR-SC-02`: artifact has provenance and identity | Build provenance, checksum, registry policy | Verify digest and pipeline | `EV-SC-04` | Verified in scope |
| `SR-SC-03`: known vulnerabilities assessed | SCA, triage, patch workflow | Scan and risk review | `EV-SC-05, EV-SC-06` | Open findings under review |
| `SR-SC-04`: release deploys exact verified artifact | Deployment verification | Compare digests | `EV-SC-07` | Pending cluster B confirmation |
| `SR-SC-05`: new dependencies require review | PR ownership, policy-as-code | Inspect PRs and gates | PR/review logs | Active |

These are hypothetical statuses for illustration. A "verified" cell must have specific evidence for that release. If base image inventory is missing, do not claim full runtime coverage.

### 12.2. Sample assurance record

```yaml
assurance_record:
  claim_id: "CLM-SC-02"
  service: "document-api"
  release_id: "<release-id>"
  source_commit: "<commit-sha>"
  artifact_digest: "sha256:<digest>"
  deployment_scope:
    environments: ["production"]
    platforms: ["linux-amd64", "linux-arm64"]
  inventory:
    application_sbom: "<app-sbom-ref>"
    image_sbom: "<image-sbom-ref>"
    dependency_graph: "<resolver-report-ref>"
    generated_at: "<timestamp>"
    methodology: "<tools-and-configurations>"
    known_exclusions: ["<not-inspected-components>"]
  assessments:
    sca_report: "<sca-report-id>"
    findings: ["<finding-id-if-any>"]
    exceptions: ["<exception-id-if-approved>"]
  evidence:
    build_provenance: "<provenance-ref>"
    deployment_verification: "<deploy-digest-ref>"
  reviewer: "<authorized-reviewer>"
  reviewed_at: "<timestamp>"
  decision: "<accepted|conditional|incomplete|rejected>"
  residual_risk: "<scope-and-risk-description>"
  review_triggers:
    - "dependency-version-change"
    - "base-image-change"
    - "new-relevant-advisory"
    - "runtime-drift"
```

This record is only a **structural template**. Never default to `accepted` without evidence. Decisions must reflect actual findings, limitations, and residual risk.

## 13. Roles and governance for Dependency inventory

| Role | Responsibilities | Typical evidence owned |
| --- | --- | --- |
| **Developer / repository owner** | Select dependencies, justify need, remove unused dependencies | Manifest, PR, review, dependency updates |
| **Build/platform team** | Manage resolvers, registries, runners, images, and SBOM generation | Build config, artifact digest, provenance |
| **Security engineer / champion** | Define policies, review risks, support triage | SCA findings, risk assessments, control reviews |
| **Product/security risk owner** | Set priorities and accept residual risk within authority | Approvals, exceptions, deadlines, compensating controls |
| **SRE/Operations** | Track running artifacts, apply patches, check drift | Deployment state, rollout/rollback evidence |
| **Procurement/vendor management** | Govern suppliers without transparent packaging | Terms, scope reports, supplier changes |
| **Assurance/audit reviewer** | Evaluate traceability, completeness, and evidence | Assurance case, review records, gap findings |

Small organizations may combine roles, but letting someone arbitrarily add dependencies, alter policies, skip checks, and self-approve all risks undermines conclusion credibility. For high-impact supply chains, maintain appropriate independent review.

### 13.1. Dependency update policy

Procedures should define:

1. Who can propose adding a dependency or changing source repositories;
2. Different review levels for runtime, build, test, and CI plugins;
3. How to verify licenses, maintenance, origin, vulnerabilities, and necessity;
4. How to upgrade and run compatibility tests;
5. Deadlines and processes for handling vulnerability advisories;
6. Exception workflows with scope, owner, approver, and expiration;
7. How to maintain SBOMs/inventories for supported releases;
8. How to handle EOL or unmaintained components;
9. How to remove a dependency confirmed malicious from pipelines and production.

## 14. Metrics for evaluating inventory effectiveness

Metrics must be grounded in clear definitions and denominators, not just package counts.

| Metric | Interpretation | Warning when interpreting |
| --- | --- | --- |
| **Inventory coverage** | % of production artifacts/releases with valid inventory | Inventory may exist while missing components |
| **Component identification rate** | % of components with verified identity/version | Denominator depends on detection method |
| **Dependency owner coverage** | % of critical dependencies with an owner | Having an owner does not prove review occurred |
| **SBOM freshness** | Age/version of SBOM relative to running artifact | Stale snapshots may no longer apply |
| **Untriaged vulnerability age** | Duration findings remain without risk assessment | Must classify by impact and scope |
| **Time to identify exposure** | Time from advisory to list of affected releases/deployments | Requires consistent start/end rules |
| **Patch deployment completion** | % of affected deployments running the remediated build | Code merge ≠ production remediation |
| **Unresolved component ratio** | Components missing version/origin/identification method | May reveal tool coverage gaps |
| **Inventory drift incidents** | Detections where artifact/runtime differs from baseline | Distinguish authorized drift from unauthorized changes |

"100% SBOMs generated" only indicates the pipeline outputs a file. It does not indicate completeness, accurate versions, reconciliation with artifacts, or absence of unaddressed findings. Periodically sample transitive paths, shaded code, and container OS layers to verify quality.

## 15. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Listing only direct dependencies | Misses vulnerable transitive libraries | Resolve full graph and parent paths |
| Using declared instead of resolved versions | Misjudges versions actually in build | Read resolver and artifact outputs |
| Scanning only the repository | Misses OS packages, vendored binaries, base images | Combine source/build/artifact/image scans |
| Treating test dependencies as runtime dependencies | Misprioritizes risk or misreports production components | Classify scope and artifact |
| Ignoring build plugins and CI actions | Pipeline compromised despite clean runtime SBOM | Govern build supply chain inventory |
| Using image tags instead of digests | Artifact swapped while evidence stays green | Trace using immutable digests |
| Generating SBOM once and never updating | Stale inventory misses new releases | Integrate with build/deploy and monitor changes |
| Equating "no CVEs" with "safe" | Misses zero-days, mismatches, supply chain compromise | Combine provenance, review, testing, threat modeling |
| Forcing version bumps to silence alerts without testing | Breaks compatibility or degrades other controls | Regression/security tests, verify new artifact |
| Updating main branch without checking production | Deployments keep running old components | Track release and deployed digests |
| Ignoring unidentified components | Coverage blind spots | Record unknowns and investigate |
| Trusting hashes from untrusted sources as absolute proof | May validate forged contents | Establish trusted hash/provenance sources |
| Recording finding status without retaining evidence | Unable to justify risk decisions | Store origin, triage, owner, retest, timestamp |
| Publishing internal inventories uncontrollably | Leaks architecture and unpatched component details | Enforce access control, classification, need-to-know |

## 16. Practical scenarios

### Scenario A: package absent from build file

An advisory affects `example-json-parser`. `build.gradle` does not declare this library. Is that sufficient basis to conclude the system is unaffected?

**No.** It may be a transitive dependency or embedded in another library. Inspect resolution graphs, artifacts/images, and embedded non-resolver sources before concluding.

### Scenario B: SCA passes, but production runs a different artifact

SCA scans image digest `sha256:A` and reports no findings. Deployment runs `sha256:B`. Can A's report confirm B has no risk?

**Not automatically.** Determine what components differ between B and A, and re-scan or provide accepted equivalent evidence. The link between inventory and deployed artifact is broken.

### Scenario C: vulnerability in a test dependency

A critical vulnerability appears in a test framework not packaged into the runtime image. Can it be completely ignored?

**No.** Runtime exposure differs, yet test dependencies may execute in CI, process untrusted inputs, or access source/secrets. Evaluate the test/build environment risk scenario rather than applying one severity label everywhere.

### Scenario D: Java dependencies upgraded, container base image still old

The team upgrades JARs and reports "OpenSSL vulnerability resolved" while the base image remains unpatched. What is missing?

**Wrong control scope.** OpenSSL likely belongs to the image's OS packages or environment outside the JARs. Inventory container/OS layers, verify affected versions, rebuild the image, and verify artifact/deployment.

### Scenario E: new package from an unfamiliar registry

A developer adds a package named similarly to a familiar library and wants to merge quickly because tests are green. What should be checked?

Verify name/namespace, maintainer, download source, version, checksum/digest, release history, whether an approved dependency can substitute, and permissions the package holds during build/runtime. Passing tests do not prove a package lacks malicious behavior.

### Scenario F: complete SBOM, yet open findings remain

A release has an SBOM, owner list, and scan results for the exact image. However, a critical finding remains unassessed. Can the claim "supply chain security achieved" be marked?

**Insufficient basis.** Inventory proves partial component visibility. Claims about risk handling require finding dispositions, impact analysis, remediation/mitigation plans, and corresponding evidence; an SBOM alone does not suffice.

## 17. Dependency inventory implementation checklist

- [ ] Clearly defined service, release, artifact, environment, scope, and platforms to inventory.
- [ ] Inventory distinguishes direct/transitive and runtime/build/test/container dependencies.
- [ ] Considered vendored libraries, dynamically loaded plugins, native binaries, and CI actions per scope.
- [ ] Captured package identifiers, actual versions, sources, and checksums/digests where applicable.
- [ ] Captured dependency graph relationships or parent paths for transitive components.
- [ ] Bound inventory/SBOM to build ID, commit, and artifact digest.
- [ ] Established reconciliation across source, build, artifact, image, and deployment inventories.
- [ ] Explicitly flagged unidentified components rather than dropping them from the denominator.
- [ ] Established owners and review processes for new or risky dependency updates.
- [ ] Conducted SCA/advisory reviews with defined data sources and timestamps.
- [ ] Tracked findings with blast radius, triage, decisions, owners, and retest evidence.
- [ ] Configured base image, plugin, registry, or dependency changes to trigger inventory updates.
- [ ] Implemented verification that deployed artifacts match assessed artifacts.
- [ ] Release gate handles missing inventory, error reports, and mismatched evidence per policy.
- [ ] Exceptions document rationale, compensating controls, approver, expiration, and review triggers.
- [ ] SBOMs/inventories and evidence stored with appropriate access controls and integrity protection.
- [ ] Can quickly answer "which releases/deployments currently contain library X version Y?".
- [ ] Assurance statements disclose scope, methodology, blind spots, and residual risk.

## 18. Conclusion

**Dependency inventory** is the foundation enabling organizations to know what their software truly depends on—directly or transitively—across build, runtime, containers, and deployment environments. A trustworthy inventory identifies actual versions, origins, dependency relationships, artifacts, owners, and verified evidence; it must update with changes and preserve history for supported releases.

In **security assurance**, inventory is the starting point for matching advisories, analyzing impact, prioritizing patches, verifying supply chain controls, and making grounded release decisions. SBOM, SCA, provenance, policy-as-code, testing, and deployment evidence complement one another; none of them alone proves a system is completely free of vulnerabilities.

**The value of a dependency inventory lies not in how many packages are counted, but in accurately identifying what is in use, explaining its risks, and proving protective decisions are applied to the exact artifact, version, and environment.**
