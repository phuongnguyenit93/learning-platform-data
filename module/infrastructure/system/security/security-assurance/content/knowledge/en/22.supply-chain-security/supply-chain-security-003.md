# SBOM

An **SBOM (Software Bill of Materials)** is a structured inventory describing the **software components** that make up a product or artifact, along with identifiers, versions, dependency relationships, and related metadata. Think of an SBOM as an "ingredient list" for software: to assess how an application is affected when a vulnerability is disclosed in a library, you first need to know **which libraries are actually present**, where they came from, which release they reside in, and in what scope they are used.

For example, an online learning platform written in Java/Spring has Maven dependencies, transitively pulled libraries, packaged JARs, container base images, a Java Runtime, native libraries, and a report-processing worker. A build file declaring dependencies **may not capture** every component inside the production image; an image scan detecting libraries **may not reflect** every exploitable code path. An SBOM helps establish a **verifiable inventory**, but it must be linked with build, deployment, and other assessment evidence.

In the **Supply chain security** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the objective is not merely knowing what an SBOM is, but **proving with evidence** that the component inventory is trustworthy and sufficient for the declared scope. Guiding mindset:

**Asset/risk → SBOM requirement → generation/validation control → artifact/version binding → vulnerability/exposure analysis → test/evidence → findings/remediation → continuous reassessment.**

A good SBOM is a cornerstone of supply chain risk governance, vulnerability response, license governance, and incident scoping. **An SBOM is not a security certificate, does not replace SCA, does not replace provenance/attestation, and does not prove the absence of malware.**

## 1. Learning outcomes

After this lesson, you will be able to:

1. Explain SBOM, component, dependency, transitive dependency, artifact, supplier, namespace, identifier, and relationship.
2. Distinguish an SBOM from a package manifest, lockfile, SCA report, vulnerability report, VEX, build provenance, and source attestation.
3. Define **scope** for an SBOM of source, build artifact, container, deployed workload, a multi-service product, and a vendor.
4. Understand the roles of fields such as name, version, supplier, identifiers, hashes, licenses, dependencies, creation metadata, and tool provenance.
5. Recognize the two prominent ecosystems—**SPDX** and **CycloneDX**—as well as interoperability needs and schema versions.
6. Read a small SBOM, inspect direct/transitive dependency relationships, and spot records lacking identifiers.
7. Understand how to generate SBOMs from Maven/Gradle, JARs, containers, OS package managers, binary scanners, and build pipelines.
8. Design mechanisms binding SBOMs to the exact source revision, build digest, image digest, deploy environment, and release.
9. Evaluate SBOM completeness, accuracy, freshness, authenticity, integrity, and reproducibility.
10. Combine SBOMs with advisory/SCA/VEX, exploitability, exposure, ownership, and residual risk.
11. Design requirements and test matrices to evaluate both SBOM-producing pipelines and SBOM consumers.
12. Build Claim–Argument–Evidence, distinguishing design, implementation, and operating effectiveness.
13. Manage findings, exceptions, missing components, vendor gaps, and update triggers.
14. Operate continuous SBOM assurance across the SDLC and incident response.

## 2. What is an SBOM and what is it not?

### 2.1. Conceptual structure

A software product may consist of:

- **Component:** a library, package, framework, module, OS package, executable, or sub-software defined under the SBOM model.
- **Identity:** name, supplier/author when known, type, package URL or equivalent identifier, version, and metadata.
- **Relationship:** product **depends on**, **contains**, **generated from**, or other relationships depending on the SBOM format and type.
- **SBOM provenance:** who/which tool generated it, when, from which source data, and with which config/version.
- **Artifact binding:** **which build** the SBOM describes—source tree, resolved build, JAR, container image, firmware, or deployed service.

An SBOM does not necessarily publish source code and is not required to disclose all product secrets. It is a structured representation of **software components within a defined scope**.

### 2.2. Dependency graph illustration

~~~mermaid
flowchart TD
    P["Learning Platform — release R"] --> API["learning-api"]
    P --> WK["report-worker"]
    API --> S["Spring-based service"]
    API --> L1["Logging library"]
    API --> J["JSON parser"]
    WK --> J2["JSON parser"]
    WK --> PDF["Document converter"]
    API --> IM["Container image A"]
    WK --> IM2["Container image B"]
    IM --> RT["Java Runtime"]
    IM --> OS["OS packages"]
    IM2 --> RT2["Java Runtime"]
~~~

The model should reveal:
- **Duplicate component, different versions:** the parser in the API may differ from the parser in the worker.
- **Transitive dependencies:** the API does not declare them directly yet contains packages pulled in by the framework.
- **Runtime layering:** application libraries differ from runtime/base OS packages.
- **Multiple artifacts:** release R may include distinct images and workloads; a single SBOM is insufficient if it only reflects one module.

### 2.3. An SBOM does not answer every question

| Question | Does an SBOM help? | Supplemental evidence |
|---|---|---|
| Does the product contain component X version Y? | Yes, if scope/completeness suffice | Binary inventory, artifact inspection |
| Does component X have an advisory/CVE? | Serves as input for matching | SCA/advisory feeds, version mapping |
| Is vulnerability X exploitable in this environment? | Does not conclude on its own | VEX, reachability, config, runtime, threat model |
| Was the SBOM generated from the exact released build? | Not automatically | Provenance, digest binding, CI/deploy records |
| Is a library installed in the image but unused? | May show presence | Runtime/usage analysis |
| Does the source contain an undisclosed backdoor? | No | Review, testing, provenance, threat intelligence |
| Are there license obligations? | Can supply license metadata | Legal/license analysis, policy |
| Does the vendor truly control its dependency chain? | Not completely | Supplier attestation, contracts, build evidence |
| Is the app protected by runtime controls? | No | Config, IAM, runtime tests, monitoring |

### 2.4. Common confusions

- **Not a lockfile:** a lockfile describes resolution for one package manager/build context; an SBOM can cover runtime, images, and embedded binaries beyond lockfiles.
- **Not an SCA report:** SCA matches inventory against vulnerability/license intelligence and policies; an SBOM is inventory data usable as input.
- **Not a CVE list:** a component without a known CVE can still carry risk.
- **Not a VEX:** VEX states the impact status of a vulnerability for a scoped product, typically paired with an SBOM.
- **Not provenance:** an SBOM states *what is inside*; provenance/attestation helps answer *how it was built, from what source, and by whom/which system*.
- **Not "SBOM file exists = sufficient":** you must still verify coverage, freshness, schema, identifiers, integrity, and exact artifact binding.

## 3. Why are SBOMs important for security assurance?

### 3.1. Incident: a library has a new vulnerability

Suppose an advisory appears for affected versions of a JSON parser. The organization must quickly answer:

1. Which products/services/artifacts contain this parser?
2. What is the exact version? Was it shaded/repackaged/renamed?
3. Is it in deployed runtimes, old images, batch jobs, or plugins?
4. Is the component a direct or transitive dependency?
5. In which environments/tenants are affected images/releases running?
6. Is the affected feature/vulnerable code path or config in use?
7. Who owns the service, and who approves remediation or risk acceptance?
8. Which dependency needs updating and which workflows need retesting?
9. Post-fix, what evidence proves deployment moved to a different artifact?

An SBOM with solid coverage turns "do we use that library?" from manual inspection across every repo into a **traceable inventory query**. Still, impact/priority decisions require analysis outside the SBOM.

### 3.2. Security assurance program using SBOMs

~~~mermaid
flowchart LR
    A["Threats / supply-chain risks"] --> R["SBOM requirements"]
    R --> G["Generation from build/artifact"]
    G --> V["Schema + completeness verification"]
    V --> B["Bind to signed / hashed artifact"]
    B --> I["Inventory & vulnerability intelligence"]
    I --> E["Exposure/VEX assessment"]
    E --> F["Finding / remediation / decision"]
    F --> T["Retest + release evidence"]
    T --> M["Continuous monitoring"]
    M --> R
~~~

In a security claim, an SBOM is **one piece of evidence**, not standalone proof that all controls are effective.

### 3.3. Related security objectives

| Objective | SBOM application | Limitation |
|---|---|---|
| **Confidentiality** | Locate flawed crypto/transport components | Does not prove ACL/authz is correct |
| **Integrity** | Identify packages with tampering/supply-chain risk | Does not replace artifact signature/provenance |
| **Availability** | Identify services using DoS-prone packages | Does not test resilience |
| **Accountability** | Link components to suppliers/owners/releases | Does not prove which actor ran the build |
| **Maintainability** | Assess outdated/EOL components | Does not determine full remediation cost |
| **Compliance/license** | Supply license metadata and inventory | Does not resolve legal license obligations |
| **Incident response** | Query blast radius across releases | Needs deploy/runtime source of truth |

### 3.4. Conditions for an SBOM to have value

A manifest generated today without clear version/source/image digest can foster **false confidence**. Minimum conditions:
- Clear scope, target artifact, and lifecycle stage.
- Sufficiently granular component identifiers.
- Direct/transitive relationships where format/tool supports them.
- Appropriate timestamp, generator/tool version, and provenance.
- Parseable structure, schema version, and validity.
- Measured coverage and documented exclusions.
- Bindable to build/release/deployed assets.
- Process for updates and handling discrepancies.

## 4. Components and dependency relationships

### 4.1. Direct dependency

A component declared directly for use by the project. For instance, a Gradle/Maven project declares a JSON library or HTTP client. It may exist in different **compile**, **test**, or **runtime** scopes.

### 4.2. Transitive dependency

A component pulled in because another dependency requires it. The project does not declare it directly, yet the binary/package can still contain it. Supply-chain vulnerabilities often involve transitive dependencies overlooked by manual manifest-only reviews.

### 4.3. Dependency graph vs. flat list

A flat list:
- learning-api;
- library A v1;
- library B v2;
- library C v3;

does not show whether A pulls in B or C is used directly. A graph answers **introduction paths** and remediation order.

Example:

~~~mermaid
flowchart TD
    A["learning-api"] --> B["framework A"]
    A --> C["HTTP client"]
    B --> D["JSON library vX"]
    C --> D
    D --> E["utility vY"]
~~~

A graph may have a component referenced by multiple parents; avoid counting duplicate components as multiple vulnerability instances if the goal is identifying affected artifacts. However, if **multiple versions** of the same package exist in distinct classloaders/modules, represent all of them accurately.

### 4.4. Dependency scopes and optionality

In Java:
- **Compile:** used during compilation and potentially packaged/runtime depending on build.
- **Runtime:** required at runtime; may not be needed at compile time.
- **Test:** used in tests; typically absent from production artifacts unless mispackaged.
- **Provided:** expected from the runtime environment; may still appear in the runtime container/platform.
- **Optional:** may not be pulled into the default dependency graph.
- **Plugin/build-time:** participates in the build process without entering the output artifact.

Never assume **test-only** is always harmless: build pipelines/test runners have their own threat model. For a **production runtime SBOM**, state whether build-time/test components are in scope or tracked via a separate build inventory/SBOM.

### 4.5. A "component" is not always a package registry entry

In practice there are:
- Shaded/repackaged Java JARs.
- Native shared libraries and JNI/JNA.
- Generated binaries and vendored source.
- OS packages, libc/openssl, Java Runtime.
- Embedded third-party code lacking package metadata.
- JavaScript assets bundled inside the same backend artifact.
- Dynamically loaded plugins or runtime classpaths outside the container.
- Base image layers and sidecar agents.
- SaaS dependencies whose package-level details the vendor does not disclose.
- Proprietary internal libraries.

Therefore, **not appearing in a Maven dependency tree** does not mean a component is absent from the artifact.

## 5. Key metadata and identifiers

### 5.1. Core fields

An SBOM inventory typically requires, depending on format, profile, and requirements:

| Field | Role | Verification question |
|---|---|---|
| Document/BOM ID | Identifies the document | Unique/versioned and linked to artifact? |
| Format/spec version | Which structure parsers expect | Supported by consumers? |
| Component name | Component name | Ambiguous/confusable? |
| Component version | Present version | Declared/resolved/observed version? |
| Supplier/author | Supplier or author when known | Verified or merely guessed? |
| Component type | Library, application, OS package, file, container, ... | Matches reality? |
| Unique identifier | purl, SPDXID, bom-ref, CPE where appropriate | Canonical and ecosystem-compatible? |
| Hash/digest | Binds bytes of artifact/component when present | Algorithm, scope, bytes, and method clear? |
| License data | Declared/concluded/license expression per model | Is "unknown" handled? |
| Dependencies/relationships | Which component depends on/contains which? | Direct, transitive, and completeness? |
| Creation time | When the BOM was generated | Reflects rebuilds/updates? |
| Tool/creator metadata | BOM generator/provenance | Version/config/source known? |
| Scope/lifecycle | Source/build/runtime/deployed artifact | Stages not conflated? |
| External references | Registries, repositories, advisories, websites | Links trustworthy and still valid? |

Not every field is **mandatory in every schema/version**. They are checkpoints when writing acceptance criteria and assurance reviews.

### 5.2. Minimum elements and advanced requirements

SBOM initiatives often cite minimum data elements such as supplier name, component name, version, unique identifiers, dependency relationships, author, and timestamp, alongside sharing practices. However, a practical program must define **the profile/format/version and additional attributes required for its use cases**, rather than treating any minimum list as sufficient for risk management across all systems.

For instance, an organization querying CVEs by container digest will need **build/image identity, component identifiers, and deployed workload mapping** beyond basic identification fields.

### 5.3. Package URL (purl)

**purl** is a structured package identifier useful for ecosystem-aware matching. Illustrative examples:

~~~text
pkg:maven/org.example/learning-core@1.4.2
pkg:maven/org.springframework/spring-core@6.x
pkg:npm/example-ui@2.3.0
pkg:deb/debian/openssl@3.x?arch=amd64
~~~

Version values containing `x` and example packages **are not** verified real artifacts. In real problems, use the **resolved exact version**, correct namespace, qualifiers, and canonical encoding per the purl specification.

### 5.4. CPE

**CPE (Common Platform Enumeration)** is a product/platform naming scheme commonly used in some vulnerability datasets. A Maven package does not necessarily have an exact corresponding CPE. Purl→CPE mapping should not be treated as absolute proof; it can yield false positives or false negatives due to differing naming/version/edition conventions.

### 5.5. bom-ref and SPDXID

Formats provide document-internal component references like **bom-ref** (CycloneDX) or **SPDXID** (certain SPDX representations). These construct graph relationships **within the BOM scope**; do not treat an internal ID as a global persistent package identity.

### 5.6. Hashes, checksums, and signatures

- **Digest/hash** identifies bytes (per algorithm and scope) and supports matching.
- **Signature** verifies the signer and integrity under a trust model.
- **SBOM artifact digest** confirms the SBOM file has not changed since hashing/signing.
- **Component digest** supports verifying a specific JAR/package.
- **Image digest** binds a deployed container to an immutable image reference.

Using **hashes does not prove a source is trustworthy or code is non-malicious**. Signing an SBOM generated from incomplete data only confirms **that incomplete document** came from the signer; it does not make its contents more complete.

## 6. SPDX and CycloneDX

### 6.1. Two common formats

**SPDX** and **CycloneDX** are machine-readable standards/models for representing SBOMs and related information. Both have multiple versions with differing capabilities; selection should rely on **interoperability, organizational/customer requirements, BOM subject, generator/validator support, and pipeline consumers**.

| Aspect | SPDX | CycloneDX |
|---|---|---|
| Common strengths | Component relationships, package metadata, license/compliance, supply-chain data | Component inventory, dependency graphs, security-oriented extensions, and toolchain integration |
| Serializations | Supported serializations depending on version | JSON/XML and schema-supported forms depending on version |
| Identifiers | SPDX document IDs, package IDs, external refs | bom-ref, purl, CPE/external references |
| Relationships | Version-specific relationship model | Dependency graph alongside component metadata |
| License | License expressions and metadata per model | License identifiers/expressions per version/profile |
| Vulnerability-related | Capabilities depend on version/model | Built-in structures for vulnerability/VEX-related data depending on version |
| Validation | Appropriate schema/spec/profile | Appropriate schema/spec/profile |
| Caution | Do not infer new schemas from old version examples | Do not assume consumers support the latest fields |

Never claim one format is "more secure" than the other solely by name or popularity. **Coverage and integrity of actual data** matter more than file extension.

### 6.2. Format version is part of the contract

A parser supporting CycloneDX 1.4 will not necessarily process every field from newer versions accurately; similarly, SPDX 2.x and 3.x have modeling differences. Requirements must specify:
- Accepted standards/versions.
- Required/optional profile fields.
- Validation tool/version.
- Handling of unknown extensions.
- Backward compatibility/migration.
- Error behavior if consumers cannot parse the schema.

### 6.3. Converting between formats

Converting from CycloneDX to SPDX or vice versa can:
- Lose fields unique to the source format.
- Merge/alter relationship semantics.
- Lack exact mappings for supplier, license, pedigree, or annotations.
- Change internal IDs.
- Degrade vulnerability/asset binding accuracy if metadata is dropped.

**A converted file being parseable does not mean all semantics were preserved.** Interoperability tests must compare scope, component counts/identities, relationships, required fields, and evidence of information loss.

## 7. SBOMs have multiple "points of view"

### 7.1. Source SBOM

Inventory based on source manifests/lockfiles and vendored code. Good for planning, PR review, and early vulnerability detection. Limitations: build resolution can vary by profiles, platform/architecture, dynamic versions, or plugins.

### 7.2. Build SBOM

Inventory from the resolved dependency graph and build process. Can reflect actual dependencies better than source declarations. Still may miss OS/runtime/native components, or differ from the artifact after repackaging.

### 7.3. Artifact SBOM

BOM generated or verified from the packaged JAR/WAR, container image, or binary. Useful for checking **bytes about to be released**. May struggle to identify shaded, statically linked, or metadata-stripped components; declare unknowns.

### 7.4. Deployment/runtime SBOM

BOM describing components present in deployed workloads or observed at runtime. Can capture dynamic plugins, JRE/base image, injected agents, sidecars, and environment differences. Runtime inventory **does not necessarily** detect components that lie dormant/offline.

### 7.5. Product/system SBOM

A platform with multiple services requires **aggregation with boundaries**:
- learning-api image digest A;
- report-worker image digest B;
- frontend static bundle digest C;
- identity service/version D;
- database extensions/runtime E;
- in-scope service mesh and monitoring agents.

Flattening all components into one list while dropping links to artifacts/services makes it hard to tell **where a component lives** and which release is affected.

### 7.6. Build vs. deployed reconciliation

A key principle for assurance:

> Never conclude production uses component X based solely on the main branch dependency manifest; trace **deployed workload → image/artifact digest → build provenance → SBOM revision** and check runtime components outside build scope.

## 8. Threat model of the SBOM generation and distribution process

### 8.1. Trust chain

~~~mermaid
flowchart LR
    S["Source / dependency inputs"] --> B["Build / resolve"]
    B --> A["Artifact / image digest"]
    B --> G["SBOM generator"]
    A --> V["BOM completeness verification"]
    G --> V
    V --> K["Sign / attest + publish"]
    K --> R["SBOM registry / evidence store"]
    R --> C["Consumers: SCA, SOC, customer"]
    A --> D["Deploy"]
    D --> X["Runtime inventory reconciliation"]
    X --> C
~~~

Each step crosses a trust boundary: repo/dependency registry, CI runner, generator, signer, SBOM storage, consumer, deployed platform.

### 8.2. Risk scenarios

| Threat | Example | Controls |
|---|---|---|
| **Tampering** | Attacker edits BOM to remove an affected package | Build-linked digest/signature, protected registry |
| **Incomplete inventory** | Generator omits OS/native dependencies | Artifact scanning, multi-source coverage, reconciliation |
| **Wrong binding** | Image A's SBOM accidentally bound to image B | Digest binding, release metadata, negative tests |
| **Stale BOM** | Deploying new release while reusing old SBOM | CI gate and deployment mapping |
| **Generator compromise** | Tool/plugin drops components or injects false data | Pinned/verified tool, isolated CI, independent spot-checks |
| **Registry substitution** | BOM swapped at distribution store | Immutable refs, signatures/verification, access controls |
| **Identity confusion** | Incorrect purl/CPE mapping or name collision | Canonicalization, reviewed matching, uncertainty flags |
| **SBOM leakage** | Public BOM exposes tech stack/versions/internal paths | Classification, audience-scoped distribution |
| **Dependency confusion** | Package resolves from public instead of private source | Registry priority/policies, provenance, reproducible builds |
| **Opaque vendor gap** | Vendor provides no component inventory | Contract/evidence, risk treatment, explicit exclusions |
| **False assurance** | Dashboard claims 100% SBOMs while scanning only manifests | Coverage definition, artifact tests, limitations |

### 8.3. Absolute tamper-proofing is an overbroad claim

Using signatures, immutable storage, transparency logs, or access separation reduces risk. Yet if the builder or generator inputs are already compromised, the BOM can be wrong at creation time. Assurance must examine **data source reliability** and apply independent verification commensurate with criticality.

## 9. Generating SBOMs for Java projects

### 9.1. Data sources in Maven

A Maven project can leverage:
- **pom.xml:** declared dependencies, plugins, profiles, repositories, and management.
- **Resolved dependency tree:** actual dependencies with scopes, conflict resolution, and transitive graph.
- **Effective POM:** combined result of inherited configs, properties/profiles.
- **Build outputs:** JAR/WAR and bundled libraries.
- **Repository metadata:** group, artifact, version, checksums, license metadata.
- **JDK/JRE:** runtime environment, often outside the application dependency graph.

To generate an assurance-grade SBOM, specify **profiles, settings, repositories, platforms, build options, and artifacts** used for release. If CI builds with a release profile while a developer runs BOM generation with default settings, results may diverge.

### 9.2. Illustrative Maven commands

~~~bash
# Inspect the resolved dependency graph of the current module.
mvn dependency:tree

# Example CycloneDX Maven plugin goal.
# Plugin/version/config and output must be pinned and verified per actual CI.
mvn org.cyclonedx:cyclonedx-maven-plugin:makeAggregateBom

# Do not use example command output as production evidence
# until bound to commit, Maven/JDK/config, and artifact digest.
~~~

These are suggested commands to visualize the workflow, **not executed requirements**, and do not endorse a specific plugin version. Multi-module projects must define **module aggregation, optional dependencies, plugins, excluded scopes**, and deduplication.

### 9.3. Factors causing variance in Maven

- `dependencyManagement` can specify a version without **meaning the package actually appears**.
- Profiles alter the dependency tree by environment/flag.
- Dependency exclusions remove or swap transitive packages.
- Maven BOM imports (dependency version management) **differ from SBOMs**; same acronym, different role.
- Classifiers/packaging can alter bytes and runtime dependencies.
- System-scope local JARs and private repository dependencies may lack origin metadata.
- Shading/relocation can obscure package identity.
- Build plugins/code generators carry supply-chain exposure even if absent from the runtime artifact.
- JDK versions and native libraries vary with the runtime image.

### 9.4. Scope for a Spring project

A Spring-based Learning API may include:
- Spring Web/Security/Data.
- JSON serialization.
- Database driver.
- HTTP client.
- Logging dependencies.
- Validation library.
- Observability/telemetry agent.
- Embedded servlet container.
- JRE, OS packages in the image.
- Internal shared libraries.
- Additional plugins/assets if present.

A Maven-generated BOM may be **accurate** for resolved application dependencies yet **incomplete** for the full container/runtime. State the claim clearly: *Maven build dependency SBOM* vs. *deployed image SBOM*.

## 10. Gradle, lockfiles, and multi-project builds

### 10.1. Gradle dependency resolution

Gradle uses configurations (e.g., `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`) and may employ version catalogs, platforms/BOMs, constraints, variant selection, and dependency locking.

A runtime SBOM should examine:
- Which configuration is resolved.
- Which modules/subprojects belong to the release.
- Composite builds and included builds.
- Resolved versions vs. dynamic/range declarations.
- Platform/architecture and toolchain.
- Whether Gradle plugins/build-time dependencies are inventoried separately.
- Whether file/local/project dependencies in the graph are identified.

### 10.2. Illustrative commands

~~~bash
# Inspect resolved runtime dependencies.
./gradlew dependencies --configuration runtimeClasspath

# Example task of the CycloneDX Gradle plugin when configured.
./gradlew cyclonedxBom
~~~

Task/configuration names and outputs vary by plugin version, Gradle version, and multi-project layout. CI must pin tool versions and inspect actual outputs/metadata; never copy a command and assume BOM completeness.

### 10.3. A lockfile is an input, not a conclusion

Locking aids reproducible resolution, yet:
- Lockfiles may exclude base OS/images.
- Artifacts may include vendored/shaded libraries absent from the lockfile.
- Lockfiles can differ by configuration/platform.
- Runtime may load plugins or code outside the build artifact.
- A locked old dependency can still be vulnerable.
- Lockfiles do not prove artifacts came from the right registry source.

Combine resolved dependencies, artifact inspection, and provenance.

### 10.4. Multi-module graph

Example:
- `learning-api` depends on `learning-domain`;
- `learning-domain` depends on `permission-library`;
- `report-worker` depends on `document-converter`;
- both use `shared-client`.

An aggregate SBOM can help for the whole release, but security response needs to know **which component resides in which artifact/service**. Preserve module → build artifact → image → deployment links instead of producing one flat aggregate file that loses containment boundaries.

## 11. Fat JARs, shading, native libraries, and hidden components

### 11.1. When manifests do not match bytes

Java executable fat JARs/WARs often embed nested JARs or repackaged bytecode. Dependency-graph tools may:
- List packages not actually packaged.
- Miss manually copied JARs.
- Merge components sharing metadata but having different bytes.
- Fail to recognize shaded/relocated classes.
- Fail to identify native binary libraries.
- Miss plugins/runtime agents added post-build.

### 11.2. Shaded JARs

Shading merges multiple dependencies into one artifact and renames packages. When an advisory hits the upstream library, class names inside the JAR may no longer map directly to Maven coordinates. You must:
1. Store the build dependency graph and shading rules.
2. Track source packages and versions.
3. Inspect artifacts when needed with appropriate tools.
4. Record uncertainties when components cannot be mapped.
5. Assess impact by vulnerable code/config, not just filenames.
6. Document provenance of the shaded artifact.
7. Test detection using a fixture containing a representative shaded dependency.

Never rely on the absence of a package name in an archive to conclude its source code is completely absent.

### 11.3. Native binaries and JRE

A Java service may use:
- JNI/JNA libraries.
- OpenSSL or system TLS libraries via tools/sidecars.
- OS packages and libc.
- Database/native drivers.
- JDK/JRE modules.
- Chromium/headless browser or PDF converters for report workers.
- Third-party command-line tools.

For a **runtime image** inventory, also inspect binary/OS package layers and how deployment configures tools outside the JVM.

### 11.4. Testing for completeness

Build a controlled fixture containing:
- One direct dependency.
- One transitive dependency.
- One vendored JAR.
- One shaded library.
- One native library.
- One OS package in the image.
- One runtime-injected agent.

Compare generated SBOMs per source against the expected test inventory. Unidentifiable cases must be **reported as Unknown/Unidentified**, not silently ignored to achieve 100% coverage.

## 12. SBOMs for containers and operating systems

### 12.1. Why image SBOMs complement Java SBOMs

A container image contains:
- Base image layers.
- OS packages.
- Java runtime.
- Application JAR/WAR.
- Native dependencies or tools.
- Config/assets.
- Supplemental agents and binaries.

Image scanners find packages absent from `pom.xml`, yet sometimes cannot identify the **exact source and version** of compiled/static/shaded code. Combining **build-generated BOMs and image-scanned BOMs** closes blind spots.

### 12.2. Image digest vs. mutable tag

A **tag** like `learning-api:latest` or `learning-api:prod` can change over time. A **digest** identifies image content in the registry model. For assurance:
- Bind SBOMs to **immutable image digests**, not just tags.
- Record image architecture/platform (`amd64`, `arm64`, etc.) for multi-platform images.
- Track registry/repository/source.
- Separate SBOMs per platform-specific image when bytes/components differ.
- Confirm the deployed runtime image digest matches the scanned digest.
- Do not assume rebuilding the same version/tag produces identical bytes.
- Define handling for images deleted from the registry yet still running.

### 12.3. Illustrative workflow

~~~bash
# Pseudocode workflow — replace with approved tools/versions.
# 1) Build image and obtain immutable digest.
# 2) Generate SBOM from image digest, not just tag.
# 3) Validate schema and required component metadata.
# 4) Bind BOM digest, image digest, commit, and CI build ID.
# 5) Sign/attest and store in a protected artifact registry.
# 6) Deploy only digests with valid policy-compliant attestations.
# 7) Reconcile runtime image digests against release mappings.
~~~

Tools like **Syft** or image scanners help generate filesystem/image inventories; tools like **Trivy** provide inventory/scanning depending on mode and version. Each tool has its own **coverage model and blind spots**; record versions/configs and test in practice. Never treat a generic command as proof that all embedded components are detected.

### 12.4. Container layers, multi-stage builds, and distroless

- Multi-stage builds have tools/dependencies in build stages absent from the final runtime image. Build supply-chain risk and runtime inventory are **two distinct scopes**.
- Distroless/minimal images shrink attack surface but can make OS package identification harder; they do not mean "0 packages."
- Manually copied binaries may lack package manager metadata.
- Multi-architecture manifests can point to distinct images.
- Sidecars/init containers sit outside the application image yet belong to the deployed system.
- Runtime-installed packages or writable-layer edits cause deployed state to diverge from the base image.

### 12.5. Base image inheritance

If an API image uses base image B and B contains a vulnerable library, the product may be affected. Record image ancestry/relationships where appropriate, while avoiding **double-counting** components across layers and final filesystems. Distinguish components present in the final image from packages in discarded build stages.

## 13. A CycloneDX JSON example

This example is **deliberately small with fictional data** for learning how to read a graph; it is not a production SBOM and does not claim conformance with every organizational profile. Values may need updating for actual schema/tool versions in deployment.

~~~json
{
  "bomFormat": "CycloneDX",
  "specVersion": "1.6",
  "serialNumber": "urn:uuid:123e4567-e89b-42d3-a456-426614174000",
  "version": 1,
  "metadata": {
    "timestamp": "2026-11-28T00:00:00Z",
    "tools": {
      "components": [
        {
          "type": "application",
          "name": "example-sbom-generator",
          "version": "1.0.0"
        }
      ]
    },
    "component": {
      "type": "application",
      "bom-ref": "app:learning-api",
      "name": "learning-api",
      "version": "1.4.2"
    }
  },
  "components": [
    {
      "type": "library",
      "bom-ref": "pkg:maven/org.example/json-helper@2.1.0",
      "group": "org.example",
      "name": "json-helper",
      "version": "2.1.0",
      "purl": "pkg:maven/org.example/json-helper@2.1.0"
    },
    {
      "type": "library",
      "bom-ref": "pkg:maven/org.example/core-util@3.0.0",
      "group": "org.example",
      "name": "core-util",
      "version": "3.0.0",
      "purl": "pkg:maven/org.example/core-util@3.0.0"
    }
  ],
  "dependencies": [
    {
      "ref": "app:learning-api",
      "dependsOn": [
        "pkg:maven/org.example/json-helper@2.1.0"
      ]
    },
    {
      "ref": "pkg:maven/org.example/json-helper@2.1.0",
      "dependsOn": [
        "pkg:maven/org.example/core-util@3.0.0"
      ]
    },
    {
      "ref": "pkg:maven/org.example/core-util@3.0.0",
      "dependsOn": []
    }
  ]
}
~~~

**How to read it:**
- BOM metadata describes the product **learning-api 1.4.2**.
- Two libraries are listed in `components`.
- The dependency graph states **learning-api → json-helper → core-util**.
- Here purl is used as `bom-ref`, though **bom-ref only needs to be unique within the BOM per format rules**, not necessarily a purl.
- The timestamp is illustrative; it does not state which release was deployed.
- License, supplier, hashes, dependency scopes, provenance, and actual image digest are absent. These must be added per **profile and assessment goal**; do not treat the file as complete.
- Having no vulnerability entries does not mean packages have no CVEs.

### 13.1. Checks for the example

1. BOM parses under the chosen schema/version.
2. Component name/version have valid types and values.
3. Every relationship `ref` points to a valid `bom-ref` (including root metadata component per spec).
4. `bom-ref` values are unique within the document.
5. Dependency graph does not silently drop expected relationships.
6. purl matches ecosystem and exact version.
7. No credentials/private URLs present.
8. Timestamp/creator metadata exist.
9. Target artifact binding is supplemented in the release package/attestation.
10. If a tool converts formats, graph semantics are preserved.

## 14. An SPDX JSON example

The following **SPDX 2.3** example shows document, package entries, and relationships in abbreviated form. This is fictional data; for real conformance testing, use official generators/validators with an approved schema/profile.

~~~json
{
  "spdxVersion": "SPDX-2.3",
  "dataLicense": "CC0-1.0",
  "SPDXID": "SPDXRef-DOCUMENT",
  "name": "learning-api-example-sbom",
  "documentNamespace": "https://example.invalid/spdx/learning-api/1.4.2/demo",
  "creationInfo": {
    "creators": ["Tool: example-sbom-generator-1.0.0"],
    "created": "2026-11-28T00:00:00Z"
  },
  "packages": [
    {
      "name": "learning-api",
      "SPDXID": "SPDXRef-App",
      "versionInfo": "1.4.2",
      "downloadLocation": "NOASSERTION",
      "filesAnalyzed": false,
      "licenseConcluded": "NOASSERTION",
      "licenseDeclared": "NOASSERTION",
      "copyrightText": "NOASSERTION"
    },
    {
      "name": "json-helper",
      "SPDXID": "SPDXRef-JsonHelper",
      "versionInfo": "2.1.0",
      "downloadLocation": "NOASSERTION",
      "filesAnalyzed": false,
      "licenseConcluded": "NOASSERTION",
      "licenseDeclared": "NOASSERTION",
      "copyrightText": "NOASSERTION"
    }
  ],
  "relationships": [
    {
      "spdxElementId": "SPDXRef-DOCUMENT",
      "relatedSpdxElement": "SPDXRef-App",
      "relationshipType": "DESCRIBES"
    },
    {
      "spdxElementId": "SPDXRef-App",
      "relatedSpdxElement": "SPDXRef-JsonHelper",
      "relationshipType": "DEPENDS_ON"
    }
  ]
}
~~~

**How to read it:** the document describes **learning-api** and its dependency relationship to **json-helper**. `"NOASSERTION"` does not mean "no license"; it indicates **no assertion was made** for that field. If license/legal review requires accurate information, this is a **gap to address**, not a Pass.

### 14.1. Do not conflate SPDX versions

SPDX 2.x and SPDX 3.x differ in modeling/serialization. Never cite SPDX 2.3 JSON field examples as the valid structure for all SPDX 3.x documents. Consumer contracts must state accepted versions and test conversion/migration.

## 15. SBOM requirements: turning inventory into a testable object

### 15.1. Good requirements must be explicit

A vague statement: "Every application must have an SBOM."

A verifiable requirement:

> For every containerized production release of critical services in inventory, CI must generate a machine-readable SBOM in an approved format/version from the resolved build and/or immutable final image; the SBOM must bind accurately to source revision, artifact digest, build ID, and release identity, containing component/dependency identifiers per the required profile. The pipeline must run schema validation and completeness checks, publish the SBOM with integrity/access controls, and fail if the generator/validation does not run. Any exclusions or unknown components are explicitly recorded and handled per risk policy.

The requirement defines:
- **Population:** production releases of critical services.
- **Trigger:** build/release.
- **Source:** resolved build/final image.
- **Format:** accepted machine-readable schema/version.
- **Identity/binding:** revision/digest/build.
- **Fields/coverage:** component metadata/graph.
- **Failure behavior:** reject/quarantine/exception.
- **Evidence:** CI reports, artifacts, signatures, comparisons.
- **Owner:** Build/Platform/Product Security.
- **Risk:** dependency transparency and response.

### 15.2. Functional vs. nonfunctional requirements

| Category | Example | Verification |
|---|---|---|
| **Generation** | Generate BOM on every production release | CI run and output |
| **Inventory depth** | Direct/transitive/native/OS coverage per scope | Seeded fixtures, artifact comparison |
| **Identity quality** | Exact versions, purl/hash where available | Field validation, resolution tests |
| **Relationships** | Dependency graph sufficient for profile | Referential integrity, known graph tests |
| **Freshness** | Each release bound to current BOM | Commit/build/image digest match |
| **Integrity/authenticity** | BOM signed/attested and stored under access control | Signature/auth policy tests |
| **Availability** | SOC/SCA can fetch BOM by exact digest | Registry/query/API tests |
| **Timeliness** | Query impacted assets within response window | Drill with hypothetical advisory |
| **Privacy/access** | External consumers receive only approved BOMs | ACL, classification, redaction tests |
| **Lifecycle** | BOMs retained/retired per retention and release policy | Archive/deletion/restore tests |
| **Exception handling** | Missing/failed generation never becomes Pass | CI gate negative tests |

### 15.3. Defining "complete" by scope

Layers measurable include:
- Application declared/resolved packages.
- Transitive dependencies.
- Vendored/bundled libraries.
- Native binaries.
- OS packages.
- Runtime (JDK/JRE).
- Container image and sidecars.
- Runtime-loaded plugins.
- SaaS/vendor-managed components.

An SBOM generation control can pass completely **within the scope of Maven resolved dependencies**, yet **fail to cover the full deployed system**. Reports must state the tested scope and uncovered portions.

## 16. Binding SBOMs to artifacts and build provenance

### 16.1. Chain of evidence

~~~mermaid
flowchart TD
    C["Source revision C"] --> B["Build run B"]
    B --> D["Artifact/image digest D"]
    B --> S["SBOM digest S"]
    D --> A["Attestation: subject=D, SBOM=S"]
    S --> A
    A --> R["Protected registry + verification"]
    R --> DEP["Deployment references D"]
    DEP --> V["Runtime reconciliation"]
    V --> Q["Assurance / vulnerability impact"]
~~~

**The artifact digest is the primary reconciliation key** because tags/version labels can collide or mutate. Build provenance reveals source, builder, dependencies, process, and subject per chosen model. SBOMs can be packaged alongside artifacts or published as **related artifacts/referrers/attestations** depending on registry/toolchain.

### 16.2. Do not confuse generator identity with component supplier

- "SBOM generated by CI scanner" only states **who generated the catalog**.
- "Package supplied by organization X" is component metadata.
- "Artifact built by CI builder Y" belongs to provenance.
- "Signed by key Z" states who/which key signed.
- "Deployed by platform P" describes deployment.

These are **distinct trust statements**, requiring separate evidence and policies.

### 16.3. In-toto/SLSA and SBOMs

The concept of **attestation** binds statements about builds/artifacts to evidence and signatures. SLSA addresses supply-chain/build provenance practices and assurance levels; in-toto provides a model for linking/signing statements across artifact creation steps. An SBOM is an inventory and **is not equivalent** to a provenance statement or a SLSA level.

Never claim "has SBOM = SLSA achieved" or "valid provenance = zero vulnerabilities." Combine them to improve traceability and verification.

### 16.4. Verify pre-release and post-deployment

1. Validate SBOM schema/profile.
2. Check dependency graph and required fields.
3. Compare SBOM target with immutable artifact digest.
4. Verify signer/attestation per trust policy (not just cryptographic signature pass).
5. Link source commit, build run, and artifact digest.
6. Confirm release tag/channel points to the exact digest.
7. Verify workloads are running the matching digest.
8. Inspect runtime-added components/sidecars per scope.
9. Store evidence with timestamp, config, tool versions, and reviewer.
10. Reassess after rebuilds, base image patches, rollbacks, or plugin updates.

A release whose version string stays unchanged yet is rebuilt with a new base image **requires evaluating a new BOM** because bytes/components changed.

## 17. SBOM and Software Composition Analysis (SCA)

### 17.1. From component inventory to vulnerability intelligence

An SCA workflow typically includes:
1. Retrieve SBOM or inventory directly from source/build/image.
2. Normalize package identity/version.
3. Cross-reference against advisory databases, vendor bulletins, and policy.
4. Determine affected version ranges and mappings.
5. Verify the package/artifact actually exists in deployed scope.
6. Analyze exploitability/exposure/reachability where grounded.
7. Prioritize by impact, exploit likelihood, context, and controls.
8. Fix/mitigate/risk-accept per process.
9. Rebuild, regenerate SBOM, scan, deploy, and retest.
10. Monitor new advisories even when the BOM remains unchanged.

**An SBOM does not hold static current vulnerability status.** A BOM generated last week may remain an accurate inventory for that release, but advisories and risk assessments must update as new intelligence arrives.

### 17.2. Matching is not always exact

Package names, namespaces, vendors, versions, and CPE mappings can be ambiguous, especially for:
- Forks and repackaged packages.
- Shaded JARs lacking upstream manifests.
- Proprietary backports: version looks old yet includes patches.
- OS vendor version suffixes/revisions.
- Runtimes containing multiple versions of the same library.
- Colliding CPE product names across distinct products.
- Packages built with optional flags omitting a feature.
- Source tarballs vs. binary packages with differing patches.

A finding should record **matching basis, confidence, and uncertainty**, never assuming an exact match solely on name similarity.

### 17.3. SCA outputs differ from SBOMs

| SBOM | SCA / vulnerability analysis |
|---|---|
| Components/versions/relationships in scope | Links advisories and affected ranges |
| Typically tied to artifact or release | Can change as new threat intelligence arrives |
| Holds identity and license metadata | Holds severity, fix availability, status/rationale |
| Helps locate owners/affected systems | Helps drive remediation decisions and tracking |
| Needs accuracy, completeness, and binding | Needs matching quality, exposure, and risk prioritization |

For auditing, retain **both the SBOM snapshot and the intelligence/analysis version/timestamp**. Re-running a scanner today can differ from release-day scans even when the binary is identical.

## 18. VEX: SBOM tells what is inside, VEX tells how it is affected

### 18.1. What is VEX?

**Vulnerability Exploitability eXchange (VEX)** communicates **the impact status of a vulnerability for a specific product/version**, typically with justification/rationale. VEX complements SBOMs when a component carries an advisory yet the product is unaffected under evaluated conditions.

Statuses in common VEX models include **affected, not_affected, fixed, under_investigation**, depending on standard/version/profile. Never assume all tools/formats share identical field names and semantics.

### 18.2. Example of justified "not affected"

A library is affected only in a parser option unused by `learning-api`. The organization can conclude **not affected** *for release R and configuration X* given evidence that:
- The vulnerable function/code path is not packaged or is unreachable under the verified model.
- Or configuration disables the vulnerable behavior.
- Or the platform/architecture is unaffected.
- Or the vulnerable code portion is absent from the binary.
- Or a verified vendor patch/backport is present.

A "not affected" statement requires **product scope, advisory ID, status, reason, evidence, and reassessment triggers**. Unit tests not crashing is insufficient.

### 18.3. VEX status does not replace remediation

| Illustrative status | Practical meaning | Assurance questions |
|---|---|---|
| **affected** | Product assessed as impacted | Interim controls and fix plan? |
| **not_affected** | Justified evidence of non-impact in scope | Evidence, assumptions, config/release binding? |
| **fixed** | Fix present for stated product/version | Build/deploy digest, retest, remaining deployments? |
| **under_investigation** | Insufficient evidence to conclude | Owner, deadline, protective measures, monitoring? |

A vendor VEX statement is a useful reference yet must still be checked against **exact product/version/config/usage scope**. Rebuilding, enabling features, or changing JVM/dependencies requires reassessing the status.

### 18.4. Example VEX-like record (non-standard schema)

~~~yaml
assessment_id: "VEX-EXAMPLE-01"
product:
  name: "learning-api"
  artifact_digest: "replace-with-real-sha256"
vulnerability: "CVE-EXAMPLE-XXXX"
component:
  purl: "pkg:maven/org.example/json-helper@2.1.0"
status: "under_investigation"
rationale: "Pending reachability and configuration assessment"
evidence:
  - "Link to SBOM and component match report"
  - "Link to vulnerability advisory"
  - "Link to code/config/runtime review"
owner: "Learning Backend / AppSec"
reassessment_triggers:
  - "New advisory details"
  - "Code or configuration changes"
  - "New deployed artifact digest"
~~~

This example illustrates **impact information governance** only; do not submit this YAML as a CycloneDX/SPDX/OpenVEX conformant document. For VEX interoperability, use the schema/version and validator of the chosen format.

## 19. Reachability, exploitability, and severity

### 19.1. Presence does not mean exploitable

A library in an SBOM may be:
- Used directly on an Internet-facing endpoint.
- Present only in a build tool.
- Present in the binary with the vulnerable function never invoked.
- Running inside a non-exposed internal service.
- Dependent on specific configs/platforms.
- Patched via backport not reflected in upstream version numbers.
- Sandboxed/isolated yet retaining residual risk.

Conversely, **not finding a call graph path** does not prove unexploitability: reflection, dynamic loading, native code, serialization, runtime configs, and indirect calls can render static reachability incomplete.

### 19.2. Priority depends on more than CVSS

Useful signals include:
- Advisory severity/impact (e.g., CVSS in scope).
- Exploit likelihood/active exploitation (appropriate threat intelligence).
- Asset criticality and data sensitivity.
- Exposure: Internet-facing, internal, authenticated-only, privileged.
- Reachability and code/config preconditions.
- Privilege requirements, compensating controls, and blast radius.
- Patch availability, workarounds, operational risk.
- Confidence/uncertainty and response window.

A low-rated library vulnerability sitting on a trust boundary processing sensitive data still demands risk scrutiny. A critically rated advisory absent from runtime can be triaged with evidence rather than blind patching.

### 19.3. Evidence required for triage

- SBOM component ID and artifact digest.
- Advisory source/ID, affected ranges, and query date.
- Matching logic/metadata or vendor patch confirmation.
- Runtime deployment mapping.
- Code path/config/feature usage.
- Attack surface/threat model.
- Safe, authorized negative tests/PoCs where appropriate.
- Control mitigations, compensating controls.
- Risk owner decision, review window, and retest.

## 20. SBOMs for zero-day and incident response

### 20.1. Response time goals

During a critical advisory, much time is lost if component locations are unknown. With SBOM inventories bound to deployed assets, SOC/PSIRT/AppSec can:
1. Look up component identity and version ranges.
2. Trace affected artifacts, images, and builds.
3. Identify active deployments.
4. Locate service/asset owners and data criticality.
5. Gather VEX/exposure analysis.
6. Execute emergency containment/mitigation where needed.
7. Schedule fixes and prepare regression tests.
8. Verify new builds and deploy.
9. Track remaining vulnerable deployments.
10. Report outcomes with evidence and limitations.

### 20.2. Illustrative impact query

~~~text
Advisory: CVE-EXAMPLE
Affected identity: pkg:maven/org.example/json-helper, versions < 2.2.0

Query SBOM registry by package identity and version range
  -> learning-api image digest D1
  -> report-worker image digest D2
  -> old staging image digest D3

Join with runtime inventory
  -> prod region A runs D1
  -> prod region B runs D2
  -> staging runs D3

Join with ownership/threat model
  -> learning-api: exposed JSON endpoint
  -> report-worker: internal batch parser
  -> staging: synthetic data

Create triage/remediation decisions per deployed artifact.
~~~

This uses fictional data and makes no claims about real advisories or libraries. **Never assume every matching component suffers equal impact**; apply context and VEX.

### 20.3. Avoiding opposite failures

- **Underreaction:** searching only source manifests while ignoring images/native/sidecars; assuming non-use without checking.
- **Overreaction:** marking every package with the same name critical without checking exact version, fork/backport, platform, and runtime exposure; paralyzing engineering teams.

A good workflow **prioritizes containment when impact is severe/uncertain**, while continuously refining evidence to adjust decisions.

### 20.4. Initial information gaps

When vendor SBOMs are missing, component IDs are wrong, or artifacts were deleted:
- Flag **Unknown/Insufficient evidence**.
- Declare the uncovered population.
- Use alternate sources: runtime scanning, deployment manifests, repository evidence, vendor inquiries.
- Never report "not affected" from a zero-row query if registry coverage is unproven.

## 21. SBOM and license governance

### 21.1. Why licenses appear in SBOMs

An SBOM can provide:
- Component declared licenses.
- License expressions or multiple licenses.
- Supplier/attribution information.
- Source/download references.
- Package-specific notices when supplied.
- Provenance of license metadata.

For open-source governance, this helps legal/product owners determine obligations based on **usage, distribution, linking, modification, and license terms**.

### 21.2. Declared vs. concluded

A package manifest may declare one license while the actual artifact includes files under other licenses. SBOM metadata can distinguish **declared** and **concluded** licenses depending on format/version. Do not equate `"NOASSERTION"`, `"unknown"`, and `"unlicensed"`.

### 21.3. Do not infer legal obligations automatically

A parser reporting a "GPL" license does not automatically mean the entire application must open-source its code. Examine license text, code usage, linking/distribution, exceptions, dual licensing, jurisdiction/contracts, and legal review. SBOMs aid **inventory**, not legal analysis.

### 21.4. License drift across releases

If a dependency swaps a transitive package, license obligations can shift without application code changing. A release gate may require:
- License metadata for critical/distributed components.
- Flagging incompatible/unknown licenses.
- Legal/open-source program office approval when needed.
- Storing notices/attribution evidence.
- Re-checking when supplier/version/shading changes.

## 22. SBOMs from and for vendors (third parties)

### 22.1. Supplier SBOMs differ from internal SBOMs

A vendor may supply an SBOM for a product/version, while the buyer must reconcile it with:
- The exact release/edition/build in use.
- Contractual support periods.
- Distribution channels and update cadence.
- Fix/VEX advisory processes.
- Vulnerability disclosure handling.
- Access/sharing terms, confidentiality, and licenses.
- Subcomponents the supplier does not directly control.

**A vendor compliance report does not prove the SBOM fits the exact build you run.**

### 22.2. A well-structured SBOM request

Requests can specify:
1. Product/version/edition and update cycle.
2. Accepted SPDX/CycloneDX formats/versions.
3. Minimum identifiers, dependency relationships, and license metadata.
4. How the SBOM binds to the artifact/release.
5. Signatures/attestations and trust verification when needed.
6. Explicit list of known omissions/exclusions.
7. VEX/impact notifications on new advisories.
8. Delivery mechanism, permissions, and notifications.
9. BOM data handling, classification, and retention.
10. Contacts/owners, incident handling, and review cadence.

### 22.3. Not every SaaS provides package-level SBOMs

With SaaS, buyers lack the binary and vendors may withhold full component lists due to scope, contracts, or security. Apply risk-based alternatives:
- Supplier assurance/questionnaires and properly scoped independent reports.
- Vulnerability/patch management attestations.
- Incident and disclosure commitments.
- Architecture/data-flow controls and API security.
- Contractual commitments and right-to-audit where appropriate.
- Resilience/exit plans.
- Document **evidence limitations** and residual risk.

Never fabricate a vendor SBOM or mark "SBOM complete" from a marketing summary.

### 22.4. Distributing SBOMs to customers

SBOMs can reveal version lists and architectural components. For sharing:
- Define classification, contractual obligations, and authorized recipients.
- Use authenticated/authorized distribution channels.
- Verify integrity, signatures, and artifact version.
- Strip secrets, repository credentials, and private CI paths.
- Disclose exclusions, updates, and contacts.
- Provide separate VEX documents for impact analysis.
- Track who received which version to support update responses.

Security-through-obscurity does not replace patching, yet **data minimization and scoping** of shared SBOMs remain necessary.

## 23. Assessing SBOM quality: coverage, accuracy, freshness

### 23.1. Completeness

Question: within a **defined population**, how many components or artifacts are accurately represented?

Possible metrics:
- % of critical services having an SBOM for the deployed digest.
- % of product release artifacts with linked SBOMs.
- % of known reference components detected by the generator.
- % of dependencies with unique identifiers and versions.
- % of valid relationships per dependency graph.
- % of included native/OS/sidecar components per scope.

**Without a reliable denominator, coverage % can be misleading.**

### 23.2. Accuracy

An SBOM may parse cleanly yet contain:
- Wrong versions from reading declared instead of resolved dependencies.
- Wrong OS package version mappings.
- Forks labeled with upstream identifiers.
- Miscounted duplicate packages.
- Libraries stripped from the final image still listed.
- Unrecognized shaded code.
- Unverified supplier metadata.

Use seeded fixtures, independent artifact scans, dependency tree comparisons, and risk-based spot checks. Log discrepancies as **findings or known limitations**.

### 23.3. Freshness

Every rebuild/redeploy can alter the component set:
- Base image rebuilt.
- Dependency version shifted by dynamic resolver.
- CI toolchain or plugin updated.
- JRE/OS patched.
- Artifact repackaged.
- Feature-specific plugin dynamically loaded.

Thus, **a fresh SBOM timestamp does not prove the right release** if the target digest mismatches. Track SBOMs **per immutable artifact** and version BOM documents separately from application versions.

### 23.4. Authenticity and integrity

- Was the SBOM produced by an approved generator/build context?
- Does the signature verify under signer trust policy?
- Does the BOM hash match the published version?
- Is the BOM bound to the exact artifact digest?
- Who can overwrite/delete BOMs in the registry?
- Is there an audit trail for publish/replace/revoke?
- Are missing or forged BOMs detected?

### 23.5. Reproducibility

BOMs generated from identical source/build configs may differ in timestamp, serialNumber, or ordering despite equivalent dependency graphs. When testing reproducibility, distinguish:
- **Byte-for-byte equal SBOM** (hard with timestamps/random IDs).
- **Semantically equivalent inventory/graph**.
- **Reproducible build artifact**.
- **Identical dependency resolution**.

Do not collapse these into a single hash check without controlling inputs/normalization.

### 23.6. Maturity across stages

| Illustrative level | Characteristics | Remaining risks |
|---|---|---|
| **Ad hoc** | Generated manually for audits | Stale/missing, no ownership |
| **Build integrated** | Created in CI with schema validation | May omit runtime components |
| **Artifact bound** | Linked to digest, source, build, signed/attested | Registry and runtime may diverge |
| **Deployment reconciled** | Reconciled with production digests/images | Dynamic components/hidden native libs may be missed |
| **Response integrated** | Automated SBOM→SCA/VEX/owners/findings with review | Matching/reachability/quality limits |
| **Continuous assurance** | Coverage, health, drills, exceptions/retests | Does not guarantee zero vulnerabilities |

These levels are not "certification standards"; they help organizations evaluate capability using evidence.

## 24. Inventory storage, distribution, and access control

### 24.1. SBOM registry/data model

An SBOM storage system should support:
- Lookups by artifact digest, product/version, package identity/version.
- Managing multiple BOMs per artifact (source/build/image/runtime) with explicit scopes.
- Graph queries over dependencies.
- Tracing SBOM generator/format/version/timestamp.
- Storing provenance/signatures and validation results.
- Linking vulnerabilities/advisories, VEX assessments, findings/owners.
- Historical lookup for incidents and older releases.
- Access control/retention per classification.
- Machine-readable APIs or exports.
- Auditing changes and exception approvals.

### 24.2. Multiple SBOMs can be valid for one product

An application may have:
- Source BOM at PR time.
- Build BOM in CI.
- Image BOM from scanner.
- Runtime bill of materials in deployed environment.
- Vendor-supplied component BOM for a binary/SDK.

When BOMs differ, do not blindly pick one as true. Perform **reconciliation**:
- Which scopes differ?
- Did OS/runtime add components?
- Was a declared dependency excluded from packaging?
- Are there unrecognized hidden/shaded/native packages?
- Did platform/architecture configs differ?
- Did scan tools/versions differ?
- Is there a risk gap needing investigation?

### 24.3. SBOM access and confidentiality

Though usually secret-free, BOMs can expose:
- Internal package names and repository paths.
- Tech stack and version fingerprints.
- Topology via module names.
- Proprietary suppliers and product roadmap clues.
- File paths/URLs containing credentials if generators lack sanitization.

Enforce classification, least-privilege read access, external sharing reviews, retention, access logging, and secret scrubbing per policy. Never expose developer machine paths or tokens in customer-facing files.

### 24.4. Retention and historical response

When a library vulnerability is announced months later, you may need to know **what a prior release used** even if current builds are patched. Retention should align with:
- Software support lifecycles.
- Applicable regulatory/contractual obligations.
- Incident investigation needs.
- Release/archive policies.
- Storage costs and privacy/security exposure.
- Legal hold/exception workflows.

Avoid a single arbitrary day count for every product; document owners, classes, retention, and disposal evidence.

## 25. CI/CD pipeline: generating, checking, publishing, and using SBOMs

### 25.1. Suggested flow

~~~mermaid
flowchart TD
    PR["Source + dependency change"] --> B["Reproducible / controlled build"]
    B --> A["Immutable artifact D"]
    B --> SB["Generate application BOM"]
    A --> IM["Scan final image / artifact"]
    SB --> M["Merge or link inventories with scope"]
    IM --> M
    M --> V{"Schema / accuracy / policy gates"}
    V -->|"Fail / unknown requiring review"| F["Finding + owner + exception process"]
    V -->|"Pass"| AT["Attest / sign: BOM ↔ digest D"]
    AT --> REG["Protected registry"]
    REG --> DP["Deploy digest D"]
    DP --> REC["Reconcile runtime with D and BOM"]
    REC --> SCA["SCA / advisory / VEX"]
    SCA --> R["Risk triage + remediation + monitoring"]
    F --> B
    R --> PR
~~~

### 25.2. Build-time controls

- Pin generator/plugin versions and control sources.
- Use approved registries; verify dependency download rules where applicable.
- Generate SBOMs in a build environment with an identifiable builder identity.
- Record source revision, build ID, toolchain/JDK/OS/platform.
- Validate schema and required fields.
- Compare resolved dependency graphs against expected samples/fixtures.
- Detect BOM generation failures, empty/invalid outputs, or missing files.
- Verify BOMs contain no secrets/private URLs.
- Store artifact and BOM digests; signer identity/attestation.
- Publish to protected registries via immutable references.

### 25.3. Release/deploy controls

- Verify artifact digest has a linked SBOM per policy.
- Verify provenance/signatures if required by scope.
- Check applicable vulnerability/critical findings (per policy and exceptions).
- Block mutable tags from substituting scanned artifacts.
- Reconcile image digests post-deployment.
- Handle rollbacks: rolling back to an old image means using **the old image's SBOM**, not the latest BOM.
- Track multi-arch images and associated workloads.
- Maintain audit logs of release approvals/exceptions.

### 25.4. Fail behavior

If the SBOM generator times out or the schema validator crashes, the policy gate must never report **"0 components, 0 vulnerabilities, Pass."** Transition to:
- **Failed gate**, or
- **Insufficient evidence/exception pending review**, depending on authority and risk.

Distinguish **no findings** (tool ran; none found in scope) from **tool unavailable** (no basis to conclude).

### 25.5. Illustrative CI policy YAML

~~~yaml
sbom_gate:
  policy_version: "supply-chain-example-2026"
  covered_artifact_classes:
    - "production-container"
    - "release-jar"
  accepted_formats:
    - "CycloneDX-JSON-approved-version"
    - "SPDX-JSON-approved-version"
  require:
    - "artifact_digest_binding"
    - "resolved_component_versions"
    - "dependency_relationships_when_supported"
    - "generator_and_creation_metadata"
    - "schema_validation_pass"
    - "declared_scope_and_exclusions"
  failure_behavior:
    missing_sbom: "block-or-approved-exception"
    invalid_schema: "block"
    generator_failure: "block-or-approved-exception"
    missing_artifact_binding: "block"
  exceptions:
    approval: "authorized-risk-owner"
    fields:
      - "finding_id"
      - "affected_artifacts"
      - "risk_and_compensating_controls"
      - "expiry"
      - "retest_plan"
  evidence:
    - "commit"
    - "build_id"
    - "artifact_digest"
    - "sbom_digest"
    - "tool_version"
    - "validation_report"
    - "release_approval"
~~~

This is **sample policy data**, not YAML directly loadable into a CI server or proof that a pipeline enforces this gate. In production, replace placeholders with exact versions/profiles/criteria and test failure modes.

## 26. Verifiable SBOM requirements catalog

Codes **SBOM-REQ-001...SBOM-REQ-030** are internal lesson examples, not control IDs from SPDX, CycloneDX, or legal standards. Organizations must define real **scopes, thresholds, owners, and risk decisions**.

| ID | Requirement | Acceptance criteria/evidence |
|---|---|---|
| **SBOM-REQ-001** | Every release artifact in population has an SBOM | Release inventory and BOM registry reconciled by digest |
| **SBOM-REQ-002** | Target type/lifecycle/scope clearly stated | Source/build/image/runtime not conflated |
| **SBOM-REQ-003** | Format/schema version approved | Validator enforces explicit version/profile |
| **SBOM-REQ-004** | BOM has unique document identity and creation metadata | ID, timestamp, creator/tool/version have provenance |
| **SBOM-REQ-005** | Components have appropriate name/version/type | Exact resolved versions or explicit unknown |
| **SBOM-REQ-006** | Components have identifiers sufficient for matching | purl/CPE/other refs normalized per ecosystem |
| **SBOM-REQ-007** | Direct/transitive relationships meet scope coverage | Referential integrity and fixture graph tests |
| **SBOM-REQ-008** | Maven/Gradle scopes and multi-modules handled | Build graph vs. BOM comparisons |
| **SBOM-REQ-009** | Vendored/shaded/native components considered | Binary inspection and known exclusions |
| **SBOM-REQ-010** | Runtime OS/JRE packages covered per profile | Final image scanner & independent spot-checks |
| **SBOM-REQ-011** | Distinct platforms/architectures have matching BOMs | Per-platform image digest/scan evidence |
| **SBOM-REQ-012** | Generator/toolchain pinned/traceable | Tool version/config and build logs |
| **SBOM-REQ-013** | BOM bound to immutable artifact digest | Digest binding verified; mismatches rejected |
| **SBOM-REQ-014** | Source/build/artifact/deploy mapping evidenced | Commit→build→BOM→image→runtime reconciliation |
| **SBOM-REQ-015** | BOM authenticity/integrity verified per policy | Signature/attestation/access control tests |
| **SBOM-REQ-016** | BOM registry protects read/write/delete per risk | Unauthorized publish/replace/read tests |
| **SBOM-REQ-017** | No secrets embedded in BOM | Synthetic secret/URL/path scans |
| **SBOM-REQ-018** | Unknown/missing metadata explicitly surfaced | Missing never auto-converted to verified "safe" |
| **SBOM-REQ-019** | SBOM generation failure never becomes Pass | Forced tool failure -> failed/exception state |
| **SBOM-REQ-020** | Vulnerability matching includes source/version and confidence | SCA reports, advisory snapshots, mapping rationale |
| **SBOM-REQ-021** | Affected/not-affected decisions have VEX/risk evidence | Product/version/config/reason/reviewer |
| **SBOM-REQ-022** | Impact queries link deployed assets to owners | Advisory response exercise, lookup results |
| **SBOM-REQ-023** | Critical dependencies have remediation/mitigation workflows | Findings, risk-based SLAs, retest/deploy evidence |
| **SBOM-REQ-024** | License metadata/gaps governed per policy | Legal/license reviews and exceptions |
| **SBOM-REQ-025** | Vendor SBOMs/evidence have scope and update cadence | Product/version binding, contracts, sample validation |
| **SBOM-REQ-026** | SBOM sharing enforces authorization/classification | Reader/recipient access tests |
| **SBOM-REQ-027** | Historical SBOMs retained across release lifecycles | Retention/restore/incident lookup evidence |
| **SBOM-REQ-028** | Coverage/quality metrics state denominators and data sources | Inventory reconciliation and drill results |
| **SBOM-REQ-029** | Pipeline changes trigger SBOM reassessment | Triggers, review records, affected artifacts |
| **SBOM-REQ-030** | Assurance reports state scope, exclusions, and findings | Claim–Argument–Evidence, signed/approved review |

### 26.1. Tiering requirements by criticality

Possible tiers:
- **Tier A:** Internet-facing services handling sensitive learner data: SBOM per deploy digest, image/native coverage, high-quality linkage, vulnerability response, negative gate tests.
- **Tier B:** Internal business services: similar with proportional review cadence/monitoring.
- **Tier C:** Non-distributed internal tooling: build-time/dependency inventories and proportional risk controls rather than all signing/publishing mechanisms.

Tiers are an **illustrative internal model**, not mandatory regulatory labels; risk assessment drives specifics.

### 26.2. Complete requirement examples

**SBOM-REQ-013 — Release artifact binding**

- **Risk:** Stale/mismatched SBOM causes the organization to miss vulnerable deployments.
- **Population:** All production image digests belonging to inventoried services.
- **Trigger:** Release, rebuild, rollback, and image promotion.
- **Statement:** Only an SBOM whose target digest matches the deployed image/artifact per the chosen attestation definition may be accepted.
- **Failure behavior:** Mismatch/missing binding fails the release gate or enters a bounded, approved exception.
- **Acceptance:** Positive test with matching digest passes; swapped/tampered A/B SBOM rejected; runtime reconciliation detects differing image digests.
- **Evidence:** Registry refs, signed statement, image digest, BOM digest, validation logs, release IDs, and reviewer.
- **Owner:** Platform/Release Engineering, with Product Security assurance review.

**SBOM-REQ-019 — Generator failure visibility**

- **Risk:** Scanner fails returning empty results, causing dashboard to show "0 components/0 vulnerabilities."
- **Acceptance:** Injected timeout, invalid file, or missing permissions must report Unhealthy/Failed/Unknown; never mark Pass; assign owner/action.
- **Evidence:** Simulated failure logs, CI gate decisions, exception records, and source heartbeats.

## 27. SBOM assurance test matrix

Each test specifies its fixture, owner, tool/version, environment, and expected/actual outcome. This is a **reference catalog**; no tests have been executed on a learner system.

| Test ID | Topic | Scenario | Expected |
|---|---|---|---|
| **SBOM-T01** | Format | Valid BOM per accepted schema/version | Parser/validator passes |
| **SBOM-T02** | Format | Wrong schema version, malformed JSON | Reject/quarantine; never publish as Pass |
| **SBOM-T03** | Identity | Missing or ambiguous name/version | Flag missing/unknown per policy |
| **SBOM-T04** | Identifier | Invalid purl type/namespace/encoding | Parser/quality gate detects |
| **SBOM-T05** | Graph | Dependency ref points to nonexistent component | Validation/quality gate flags |
| **SBOM-T06** | Graph | Direct and transitive fixture with known edges | Inventory matches fixture |
| **SBOM-T07** | Maven | BOM from wrong profile/config | Diff detects disparity |
| **SBOM-T08** | Gradle | Dynamic version resolves differently from lock | Resolved version accurately recorded |
| **SBOM-T09** | Multi-module | Omitted module/edge | Aggregate/per-module mapping checks fail |
| **SBOM-T10** | Shading | Shaded/repackaged component | Evidence captures it or flags explicit unknown |
| **SBOM-T11** | Vendored | Manually copied JAR | Binary/artifact scan detects or logs coverage gap |
| **SBOM-T12** | Native | Runtime OS/JRE/native package fixture | Present within image scope |
| **SBOM-T13** | Multi-arch | amd64 and arm64 contain differing packages | BOM bound accurately per image digest |
| **SBOM-T14** | Build binding | BOM matches source/build/image | Signed/digest linkage passes |
| **SBOM-T15** | Wrong binding | Image A's SBOM attached to image B | Reject |
| **SBOM-T16** | Tamper | Alter one component/version inside signed SBOM | Integrity verification fails |
| **SBOM-T17** | Generator identity | Unapproved tool/plugin | Policy gate rejects/requires review |
| **SBOM-T18** | Failure | SBOM generation timeout or empty file | Fail/Unknown, never false 0 findings |
| **SBOM-T19** | Secrets | Synthetic token/private URL in metadata | Absent from distributed BOM sinks |
| **SBOM-T20** | Access | Unauthorized actor reads/downloads | Deny per sharing policy |
| **SBOM-T21** | Registry | Unauthorized actor replaces/deletes | Deny, audit |
| **SBOM-T22** | Retention | Historical BOM/attestation retrieval | Exact artifact within policy window |
| **SBOM-T23** | Vulnerability | Advisory package/version fixture | Affected images/deployments listed |
| **SBOM-T24** | Mapping | purl/CPE fork/backport ambiguity | Flag uncertainty; do not auto-assert affected |
| **SBOM-T25** | VEX | Vendor not-affected claim for wrong product/config | Never misapplied to other releases |
| **SBOM-T26** | Remediation | Rebuild updated dependency and redeploy | New BOM/digest, vulnerability status reassessed |
| **SBOM-T27** | Rollback | Roll back to older image | Historical BOM restored/linked accurately |
| **SBOM-T28** | Runtime | Deployed image differs from scanned image | Drift/reconciliation alert |
| **SBOM-T29** | Vendor | Supplier BOM misses required metadata | Gap/risk follow-up |
| **SBOM-T30** | License | Unknown/conflicting license fixture | Triggers legal/license review |
| **SBOM-T31** | Format conversion | SPDX→CycloneDX (or reverse) | Critical fields/relationships preserved or loss documented |
| **SBOM-T32** | Performance | Large SBOM with thousands of graph nodes | Bounded processing; timeout/error visibility |
| **SBOM-T33** | Registry outage | Consumer cannot retrieve SBOM | Unhealthy/exception, cached historical behavior per policy |
| **SBOM-T34** | SCA outage | Advisory data source fails | Clear Unknown/Last-updated, never false "No CVE" |
| **SBOM-T35** | Evidence | Test report lacks target digest | Assessment marks missing provenance |
| **SBOM-T36** | Unknown scope | Binary version unidentifiable | Record unresolved component/limitation |
| **SBOM-T37** | CI bypass | Release skips required gate | Block or emergency approval/audit per policy |
| **SBOM-T38** | Change event | Base image patched without app code changes | New image BOM and impact reassessment |
| **SBOM-T39** | Incident drill | Simulated advisory for transitive dependency | Locate owners/deployed assets within response window |
| **SBOM-T40** | Missing asset | Running image has no SBOM | Coverage report detects; no false 100% |

### 27.1. Testing generation differs from testing security response

If a fixture package appears accurately in an SBOM, that **does not prove** SCA queries advisories accurately, nor that the incident response team knows which owner or artifact is running. Maintain **separate test oracles** for:
1. Inventory generation.
2. Schema/identity/relationship quality.
3. Artifact binding/provenance.
4. Storage/distribution.
5. SCA/advisory matching.
6. Impact/risk decisions.
7. Remediation/retesting.
8. Historical lookup/continuous monitoring.

### 27.2. Do not merely count components

Suppose BOM A has 1,000 entries and BOM B has 700 entries. You cannot conclude BOM A is "more complete" if:
- A double-counts packages/layers.
- B uses a minimal image.
- A includes test/build components while B covers runtime only.
- A counts files instead of packages.
- B removed legacy code.
- A contains many unknown/false identity matches.

Evaluate quality against **scope, known expected population, and correctness**, not entry count.

### 27.3. Negative tests must verify gate behavior

A release gate might validate JSON schema yet fail to reject **an SBOM with a mismatched image digest**. Always test:
- Valid SBOM for the right image.
- Valid SBOM for the wrong image.
- Valid file lacking dependency data.
- Duplicate `bom-ref` and dangling relationship references.
- BOM signed by wrong/untrusted signer.
- Scanner silently skipped.
- SCA feed broken yet dashboard reports zero findings.
- Critical unknown component handled per exception policy.

## 28. Assurance evidence: quality and preservation requirements

### 28.1. Evidence for an SBOM claim

| Evidence | What it proves | What it does not prove |
|---|---|---|
| Source commit | Source code revision | Deployed binary uses that code |
| Dependency manifest/lockfile | Intended/resolved declarations | Final image lacks hidden packages |
| Build log/toolchain | Build context/generator execution | Generated inventory is complete |
| SBOM file | Recorded component list | List matches runtime accurately |
| Schema validation report | Conformance per validator/spec | Product/component mapping is accurate |
| Image/JAR scan | What the tool saw in the artifact | Tool has zero false negatives |
| Known fixture comparison | Coverage against test cases | Coverage for all real packages |
| Artifact/SBOM digest | Evidence of exact referenced bytes | Good signer/origin and accurate contents |
| Signed attestation | Trust policy verified signer/statement | No tampering prior to signing |
| Deployment inventory | Which digest workloads run | Runtime plugins remained unchanged |
| SCA/advisory report | Matches per source/time/rules | Vulnerability is exploitable |
| VEX/impact analysis | Rationale for product status | Rationale stays valid after changes |
| Finding/remediation/retest | Risk addressed and fix verified | No other risks exist out of scope |
| Supplier evidence | Vendor assertions for scope/period | Assertions apply to customer configuration |

### 28.2. Evidence metadata

An artifact/review record should capture:
- **Claim/control/requirement IDs**, test IDs, and risk links.
- **System, service, environment, asset criticality**, supplier.
- **Source revision, build ID, builder identity**, toolchain, and config.
- **SBOM format/version, generator/version, output digest**.
- **Target artifact/image digest and platform/architecture**.
- **Timestamp/period**, time source, vulnerability intelligence version.
- **Scope, exclusions, and known limitations**.
- **Test method, fixtures, expected/actual, logs**.
- **Signature/provenance verification** and trust-policy outcome.
- **Assessor/reviewer and access restrictions**.
- **Findings, exceptions, owners, remediation/retests**.
- **Storage/retention/classification**.

### 28.3. Evidence integrity and confidentiality

- Never put secrets, credentials, or private registry tokens inside BOM metadata.
- Store scan reports/attestations in repositories with IAM and retention.
- Do not allow SBOM generators to delete historical evidence if policy requires independence.
- For external sharing, use approved releases; optionally separate internal BOMs from shareable BOMs with scope explanations.
- If evidence contains proprietary names/versions, evaluate data classification and contracts.
- Verify digests/signatures on read, not just on upload.
- Reconcile object versions if storage supports mutable URLs/tags.

## 29. Claim–Argument–Evidence for SBOMs

### 29.1. Scoped claim

> Within the defined assessment period, production release images of critical Learning Platform services have machine-readable SBOMs conforming to an accepted schema and required component profile, generated/verified from built artifacts, bound to immutable image digests, and stored under access control. Profile/negative binding tests and deployment reconciliations were executed for images in the population, with gaps documented separately.

This is a **template for writing claims**; without run results, it is not accepted as production evidence.

### 29.2. Argument

1. Inventory exists for production services, release artifacts, images, and platform variants.
2. SBOM requirements are defined by risk tier and scope.
3. CI uses approved generators from resolved builds and final artifacts/images, recording tool/version/config.
4. Schema/profile/relationship and completeness tests are executed.
5. SBOM–artifact binding and signer trust verification are tested.
6. Deployment inventories are reconciled with image/artifact digests.
7. SCA/VEX and impacted asset lookups use accurate inventories.
8. Unknown/unmapped components, vendor gaps, and scanner failures never count as Pass.
9. Findings are tracked, fixed, retested, and limitations reported.
10. Operating controls monitor changes, advisory updates, and historical releases.

### 29.3. Evidence

- Asset/service/release/deployment inventory.
- SBOM policies and requirements.
- CI configs/build history/source revisions.
- SBOM files matching target digests.
- Generator/validator versions and outputs.
- Artifact/image digests and attestation/signature verifications.
- Independent fixture and artifact scan checks.
- Registry access/retention evidence.
- SCA/advisory matching and VEX decisions.
- Incident drills/impact queries.
- Findings, exceptions, approvals, remediation/retests.
- Assessor report with scope/period/population/exclusions.

### 29.4. Design, implementation, and operating effectiveness

| Layer | Question | Appropriate evidence | Does not by itself prove |
|---|---|---|---|
| **Design effectiveness** | Do policy, coverage, and data model address supply-chain risks? | Threat model, requirements, workflow design | Pipeline actually ran properly |
| **Implementation effectiveness** | Do CI/generator/validator/registry/binding enforce requirements? | Build/validation results, tests, ACLs, signatures | No drift/incidents occurred across the period |
| **Operating effectiveness** | Is every release/advisory/change processed and monitored? | Release trends, inventory reconciliation, drills, findings | Out-of-scope components are safe |

A schema-valid SBOM **does not prove implementation effectiveness**, and a single inspected release cannot represent the whole period if multiple artifact changes occurred.

## 30. Sample SBOM assurance YAML record

All values are **illustrative placeholders** and must be replaced with real evidence before concluding.

~~~yaml
evidence_id: "EVD-SBOM-LEARNING-2026-EXAMPLE"
claim_id: "CLAIM-SBOM-DEPLOYMENT-COVERAGE"
module: "SECURITY_SECURITY_ASSURANCE"
scope:
  system: "Learning Platform"
  environment: "production-equivalent-test"
  services:
    - "learning-api"
    - "report-worker"
  platforms:
    - "linux-amd64"
  exclusions:
    - "Legacy standalone PDF processor pending inventory"
artifact:
  service: "learning-api"
  source_commit: "populate-real-commit"
  build_id: "populate-real-build-id"
  image_digest: "populate-real-sha256-digest"
  artifact_platform: "linux-amd64"
sbom:
  spec: "CycloneDX"
  spec_version: "1.6"
  generator: "populate-approved-generator-name-and-version"
  sbom_digest: "populate-real-sha256"
  creation_time: "populate-real-time"
  registry_reference: "populate-access-controlled-artifact-reference"
  validation_status: "PENDING_TEST"
provenance:
  builder_id: "populate-builder-identity"
  attestation_reference: "populate-attestation-location"
  signer_trust_validation: "PENDING_TEST"
controls:
  - "SBOM-REQ-003"
  - "SBOM-REQ-007"
  - "SBOM-REQ-010"
  - "SBOM-REQ-013"
  - "SBOM-REQ-019"
tests:
  - test_id: "SBOM-T06"
    expected: "Known dependency graph detected"
    actual: "PENDING_TEST"
  - test_id: "SBOM-T15"
    expected: "Wrong SBOM/image pairing rejected"
    actual: "PENDING_TEST"
  - test_id: "SBOM-T28"
    expected: "Runtime image digest reconciled"
    actual: "PENDING_TEST"
  - test_id: "SBOM-T34"
    expected: "Advisory source outage reported Unknown"
    actual: "PENDING_TEST"
review:
  assessor: "assign-reviewer"
  assessment_period: "populate-period"
  status: "INSUFFICIENT_EVIDENCE"
  limitations:
    - "Examples are not executed against production"
  next_review_triggers:
    - "Dependency/base image update"
    - "New service, plugin or supplier"
    - "Advisory, incident or SCA finding"
    - "Changes to generator, validator or deployment"
~~~

Note that **SBOM-REQ** and **SBOM-T** codes are created by this lesson to practice traceability; they are not API keys or registered codes in any real system.

## 31. Case study: SBOM for a Java online learning platform

### 31.1. Context

The platform deploys three artifacts:
- **learning-api:** Spring-based Java API, PostgreSQL driver, JSON/logging libraries.
- **report-worker:** Java worker, PDF processing/format conversion, queue client, object storage SDK.
- **learning-web:** frontend bundle served from CDN.

Each service has its own image and runtime scope. Additionally:
- Managed database and cloud IAM/logging.
- Base OS/JRE images.
- Sidecar telemetry agent.
- CI builder and artifact registry.
- Vendor email/analytics APIs.

Business risk: learner grade leaks, unauthorized submission tampering, availability loss from dependency vulnerabilities, dependency confusion, or build artifact manipulation.

### 31.2. Initial inventory and observed gaps

| Component | Existing source | SBOM gap to inspect |
|---|---|---|
| learning-api | `pom.xml` and resolved Maven tree | Runtime/JRE, shaded/optional packages |
| report-worker | Maven dependencies | Native PDF converter and container OS packages |
| learning-web | package manifest/lockfile | Transitive npm, bundled assets, CDN artifact |
| Base image | Registry image digest | OS packages, architecture, current rebuilds |
| Telemetry sidecar | Kubernetes deploy | Sidecar image SBOM and version mapping |
| Cloud DB | Managed service version | Shared responsibility/vendor evidence |
| SaaS vendor | API contract | Opaque supplier inventory, incident notifications |
| CI builder | Pipeline YAML | Build-time plugins, runner image, and provenance |

### 31.3. Proposed release pipeline

1. Commit source/lockfiles in a protected repository.
2. Build each service in an approved CI context; pin toolchains and dependencies per policy.
3. Generate application/dependency BOM from the resolved build.
4. Build an immutable image and generate/image-scan its BOM.
5. Reconcile declared vs. observed; flag unknown native/shaded components.
6. Validate accepted CycloneDX/SPDX schema/profile.
7. Bind BOM digest and image digest inside a trusted attestation.
8. Publish BOM/reports to a protected registry.
9. Enforce SCA/advisory/license policy gates with approved exceptions.
10. Deploy only approved image digests.
11. Reconcile runtime images, sidecars, and platform variants.
12. Query impacted assets; maintain supplier/VEX/finding lifecycles.
13. Archive historical BOMs per release support/retention policy.

### 31.4. Threat scenario A — Missed shaded parser

A vulnerability advisory affects a parser library inside `report-worker`, but it was shaded/relocated. A `pom.xml` dependency scanner fails to identify the upstream package accurately.

**Risks:** Tool returns "not found," ops concludes the worker is unaffected while vulnerable code resides in the binary.

**Controls:**
- Preserve dependency graph/build metadata pre-shading.
- Scan final artifact/container and inspect shaded contents per risk.
- Store source-to-shaded mapping/provenance.
- Allow unknown component records and manual triage.
- Test seeded shaded dependency fixtures.
- Document binary scanner limitations.

**Evidence:** build shading config, resolved dependency graph, artifact digest, manual/binary inspection, matching rationale, VEX/impact decision, and retest.

**Assurance conclusion:** Never mark `not_affected` merely because searching the SBOM yields no original library name if coverage of shaded packages is unverified.

### 31.5. Threat scenario B — Base image changed, old SBOM reused

`learning-api:prod` is rebuilt with JRE/OS patches; the tag stays unchanged, and CI inadvertently reuses the old image's SBOM.

**Risks:** Incorrect component version records; impact queries miss deployed images.

**Controls:**
- Generate SBOM per immutable digest.
- Gate verifies target digest match.
- Store attestations signed per approved signer policy.
- Verify runtime image digests post-deployment.
- Test A/B SBOM swap negative case.
- Log release/rollback mappings.

**Evidence:** image A/B digests, SBOM A/B digests, verification logs, deployment manifest/runtime inventory, and review.

### 31.6. Threat scenario C — Advisory on a transitive dependency

A (hypothetical) advisory discloses an affected library. `learning-api` uses transitive version `2.1.0`; `report-worker` uses `2.3.0`. Only service A sits in the vulnerable range, yet actual artifacts must be verified.

**Response:**
1. Query BOM registry by purl/version.
2. Join with deployed images and owners.
3. Confirm match/version/fork/backport.
4. Check exposed code paths/configs; create VEX/risk assessment.
5. Contain/mitigate if risk warrants.
6. Update dependency; rebuild a new image digest.
7. Regenerate SBOM and run SCA/negative tests.
8. Deploy/reconcile across all active instances.
9. Close finding only after retest and searching for remaining old images.
10. Report unverified legacy/export paths as separate gaps.

### 31.7. Threat scenario D — Vendor does not supply an SBOM

The email service provides no package-level BOM. This does not automatically make the vendor "unsafe," yet creates a **supply-chain evidence gap**.

Possible responses:
- Document vendor functionality/data flows.
- Review supplier security/patch/incident processes.
- Negotiate SBOM/VEX/notification scope where feasible.
- Verify API authentication/data minimization, exit/resilience.
- Approve residual risk with proper authority and time limits.
- Reassess on vendor releases/incidents/contract changes.

Never invent a BOM with guessed packages just to "hit a 100% target."

### 31.8. Bounded conclusion with evidence

**Illustrative claim:**

> Within the scope of the two inventoried Java services and frontend release, inspected immutable production artifacts have linked SBOMs in an accepted format; resolved dependencies and final image inventories were reconciled against defined test cases, and deployment mappings were verified to exact image digests.

**Illustrative limitations:**

> The native PDF converter contains opaque binary dependencies, one legacy job lacks coverage, and managed SaaS components lack package-level data. These are recorded as unknowns/gaps outside the coverage claim.

**Next steps:** define vendor/legacy scope, add fixture tests, verify production deployments/rebuilds, and measure response drills for new advisories.

This is a **conclusion-writing template**, not an assessment of a real product.

## 32. Findings and root-cause remediation

### 32.1. Classification

| Type | Observation | Action |
|---|---|---|
| **Control failure** | Build artifact has dependency omitted by official BOM | Fix generator/coverage, regenerate, retest |
| **Binding failure** | Image digest D1 attached to D2's SBOM | Block release, fix attestation/pipeline |
| **Integrity failure** | BOM replaced against policy | Contain, check history/access, incident review |
| **Evidence gap** | Missing runtime/native verification | Investigate, narrow claim, risk treatment |
| **Identifier gap** | Unknown component version or bad purl | Enrichment/manual review and quality gate |
| **Stale data** | New release uses old BOM | Regenerate per artifact digest, verify deploy |
| **SCA matching failure** | Incorrect fork/backport mapping | Triage, improve matching, retest |
| **Vendor gap** | Supplier BOM lacks sufficient scope | Contract/evidence/risk review |
| **License gap** | Package license unknown/conflicting | Legal review/exception, never auto-Pass |
| **Operating failure** | Tool timeout yields 0 CVEs on dashboard | Monitor scan health, fix gate/reporting |

### 32.2. Sample finding: omitted dependency

**Finding:** `report-worker` image contains a native binary PDF parser library, yet the production SBOM lists only resolved Maven dependencies without documenting exclusions.

**Risk:** Advisory/incident queries miss potentially affected runtimes, delaying response.

**Evidence:** image digest, binary inventory, package inspection, BOM, generator config/version, release mapping, and source trace.

**Root cause:** The design scope "all production components" was not translated into multi-source scanning; CI invoked only the Maven plugin.

**Remediation:** Define per-source/image SBOM profiles, image scanning, native binary identification/unknown handling, convergence quality gate, documentation, owners, and exception policy.

**Retest:** Seeded native package fixture detected, BOM bound to new image, advisory query locates correct owner, deployment mapping verified.

### 32.3. Sample finding: SCA tool fails open

**Finding:** Scanner failed to fetch vulnerability feed; pipeline turned JSON findings into an empty list and reported PASS.

**Impact:** Lost ability to confirm release risk posture; no basis to assert "0 vulnerable dependencies."

**Remediation:** Distinguish `SUCCESS_NO_FINDINGS` from `TOOL_ERROR/UNKNOWN`; enforce fail/exception policy, feed health monitoring, and retry/recovery.

**Retest:** Simulated advisory source outage, malformed responses, and stale databases; gates/alerts trigger accurately; reviewers receive failure evidence.

### 32.4. Root cause over local patches

Hand-editing one line in an SBOM treats a symptom without ensuring the next build is right. Address:
- Pipeline generator source and version.
- Coverage model and inventory reconciliation.
- Test fixtures.
- Artifact digest binding.
- CI gates.
- Deployment/runtime verification.
- Suppliers/exceptions.
- Monitoring and owners.
- Release and historical evidence.

Close a finding only after **fix + correctly scoped retest + deployed artifact mapping + reviewer confirmation**, never just after manually editing a BOM file.

## 33. Continuous SBOM assurance and changes over time

### 33.1. An SBOM is per-artifact data, not a permanent repo snapshot

Even without source commit changes, a new SBOM may be needed when:
- Base container images update.
- Build environments/JDKs/OS differ.
- Dependency resolvers pick different versions.
- Build plugins/codegen change.
- Target architectures differ.
- Image layers/artifacts are copied from new sources.
- Runtime sidecars/agents change.
- Dynamically loaded plugins update.
- Releases rebuild for patches/security advisories.
- Vendor software upgrades.

Manage BOM data as separate artifact-linked evidence for each **immutable artifact digest**. Never keep just `latest-sbom.json` leaving older releases/consumers unable to tell which version it matches.

### 33.2. Triggers for regeneration or reassessment

- Dependency manifest or lockfile changes.
- Maven/Gradle plugin, JDK, build profile, or repository config changes.
- Container base image, build stage, OS package, or native library changes.
- Adding microservices, workers, frontends, plugins, or sidecars.
- Changing registries or BOM format/schema/version.
- Changing signers/attestations/CI builder identities.
- New advisories/CVEs, supplier notices, or discovered exploits.
- VEX statements shifting due to code/config/exposure changes.
- Audit findings, SBOM completeness gaps, mapping errors, or incidents.
- Rebuilds/rollbacks/deploys of different digests.
- Updated license/supplier metadata or distribution terms.
- Loss of access to SBOM registry or data feeds.
- Moving products across regions/architectures/tenants changing scope.

### 33.3. SDLC schedule

| Stage | Activity | Evidence |
|---|---|---|
| **Architecture/threat model** | Classify products, dependency boundaries, and criticality | Asset inventory, risk scenarios |
| **Development/PR** | Review new dependencies, pin/resolution policies | Manifest diffs, owner reviews |
| **Build** | Generate BOM from resolved graph/artifacts | Tool version, build ID, BOM |
| **Test/CI** | Validate schema, fixtures, required fields, risk gates | Validation, negative tests |
| **Release** | Bind BOM↔artifact digest and verify signer | Attestations/digests |
| **Deployment** | Reconcile actual image/workload inventories | Runtime scans, deployment digests |
| **Operations** | Re-evaluate advisories, SCA/VEX, supplier changes | Scan history, impact queries |
| **Incident response** | Query blast radius, verify affected builds | Impact records, containment |
| **Periodic assessment** | Review coverage, exceptions, metrics, provenance | Assurance reports |
| **Retirement** | Revoke distribution access/retire releases per policy | Archive and retention evidence |

### 33.4. Continuous monitoring does not mean infinite scanning

Options include:
- Per-build SBOM generation.
- Per-deploy digest reconciliation.
- Scheduled/advisory-triggered SCA.
- Supplier feed updates.
- Runtime inventory drift checks.
- Periodic manual sampling.
- Incident-driven deep binary inspection.
- Quarterly/periodic control reviews per risk.

Organizations decide cadence based on **criticality, change rate, threat landscape, and resources**, never mistaking high scan frequency for complete evidence if sources/coverage are flawed.

### 33.5. Monitoring must monitor monitoring itself

If the SBOM generator, registry, or advisory feed fails:
- Dashboards must display **Unhealthy/Unknown**, not 0 findings.
- Track heartbeats/liveness/last-successful-scan timestamps.
- Assign owners and escalation routes.
- Detect missing releases/images via registry/deployment reconciliation.
- Quarantine/triage parse/validation errors.
- Maintain backlogs and SLAs for unmapped/unknown packages.
- Bind scan outputs to exact artifacts/sources; avoid stale wrong-build caches.
- Retest upon recovery and tool/version changes.

## 34. RACI and SBOM program accountability

### 34.1. Roles requiring coordination

| Activity | Product/Asset Owner | Development | Platform/DevOps | AppSec/Assurance | Risk/Vendor/Legal |
|---|---|---|---|---|---|
| Inventory scope & criticality | A/R | C | C | C | I |
| Dependency choices & updates | C | A/R | C | C | I |
| SBOM generation in build | C | R | A/R | C | I |
| Artifact/image scanning & runtime reconciliation | C | R | A/R | R/C | I |
| Format/profile/quality gate policy | C | R | R | A/R | C |
| SBOM signing/attestation & registry rights | I | C | A/R | C | I |
| SCA vulnerability matching/triage | C | R | C | A/R | I |
| Product impact/VEX decisions | A/R for product | R technical | C | R security review | C |
| Supplier BOM/VEX requests | C | C | I | C | A/R Vendor Owner |
| Open source license review | C | R input | I | C | A/R Legal/OSPO |
| Finding remediation and retest | A for roadmap | R | R | A/R verification | C |
| Residual risk acceptance | C | C | C | C | A/R Risk Owner |
| Incident response and scoping | A/R product | R technical | R infrastructure | R security | C |
| Periodic assurance and reporting | C | R evidence | R evidence | A/R | C |

This is an **illustrative RACI** and does not replace real delegation decisions. Name one accountable person per control/scope; those being audited should not act as the sole independent reviewer where separation of duties is required.

### 34.2. Product Security Incident Response Team

Multi-product programs may use a **PSIRT or vulnerability response team** to:
- Intake disclosures/advisories.
- Query affected products/artifacts.
- Coordinate owners, vendor contacts, and fixes.
- Issue VEX/product notices when appropriate.
- Track mitigations, deadlines, and release availability.
- Handle customer feedback.
- Ensure evidence and post-incident reviews.

SBOMs help PSIRT locate components faster; they **do not replace communication, patch QA, or risk decisions**.

### 34.3. Who owns unknown components?

When a binary has an unknown version/origin:
- App/Platform Owner owns the asset/artifact where the binary appears.
- Security/Vulnerability Team assists identification and exposure analysis.
- Supplier/Vendor Owner contacts the vendor if applicable.
- Risk Owner decides residual risk and exceptions.
- Release owner ensures gates are not bypassed.

"No owner" is itself a governance finding, not a reason to ignore the component.

## 35. Governance metrics and dashboards

### 35.1. Actionable metrics

| Metric | Purpose | Limitations |
|---|---|---|
| **% production artifacts with linked SBOM** | Release coverage | Requires accurate population/digests |
| **% deployed image digests matching approved BOM** | Build-to-runtime assurance | Misses dynamic plugins unless scanned |
| **% required components with exact version/identifier** | Identity quality | "Unknown" version is not 0 |
| **% known seeded fixtures detected** | Generator effectiveness | Fixtures do not cover every code type |
| **Count of unknown/unmapped components** | Technical debt/uncertainty | Low counts could mean scanner failed to run |
| **% BOMs passing schema/profile validation** | Format conformance | Does not prove inventory completeness |
| **% BOMs with verified provenance/signatures** | Integrity/authenticity controls | Does not prove inputs were accurate |
| **% critical releases with image+build BOM reconciliation** | Cross-source coverage | Needs exception/known gap logs |
| **% high-risk advisories impact-queried** | Response readiness | Querying ≠ risk triage completed |
| **Median time to identify affected deployments** | Incident scoping speed | Must test against real/populated inventories |
| **Median time from advisory to affected decision** | Vulnerability triage | Depends on risk/data availability |
| **% VEX decisions with supporting evidence** | Status confidence | Rationale can go stale after code changes |
| **Count of unfixed high-risk vulnerable deployments** | Residual exposure | SCA matching/versions carry uncertainty |
| **% vendor products with usable BOM/evidence** | Third-party assurance | SaaS disclosure abilities vary |
| **% SBOM pipeline runs Healthy/valid** | Tooling health | Parser pass ≠ complete |
| **% overdue exceptions** | Risk governance | Exceptions do not turn failures into Passes |
| **% remediations closed after retest & digest verification** | Closure quality | Ticket "Done" is insufficient |
| **% retired releases with retrievable historic SBOMs** | Incident/history support | Retention access must obey policy |

### 35.2. Dashboards must distinguish statuses

- **Covered and verified:** BOM matches artifact, quality checks, and evidence in scope.
- **Covered with limitations:** BOM exists but excludes some native/unknown/OS/runtime items.
- **Missing:** artifact lacks a required SBOM.
- **Invalid:** non-conformant file or broken binding.
- **Unhealthy:** generator/validator/registry/SCA feed error.
- **Not assessed:** uninspected.
- **Exception approved:** approved noncompliance with expiration and compensating controls.
- **Affected / Under investigation / Not affected / Fixed:** separate vulnerability impact statuses, never mixed with SBOM quality.

A "100% SBOM coverage" figure means little if BOMs are generated only for known repos while shadow services/old images still run.

### 35.3. Denominators and source data

Every ratio needs:
- Population source (CMDB, deployment inventory, artifact registry).
- Time window.
- Artifact/release identifiers and platform variants.
- Exclusions/unknowns.
- Actual numerator/denominator.
- Data freshness and last successful collection.
- Reviewer or automation owner.
- Distinction between **artifact coverage** and **component coverage**.

## 36. Common mistakes

**"Having pom.xml means having an SBOM."** Manifests are just one source; resolved, packaged, and runtime components can differ.

**"Maven BOM and SBOM are the same."** Maven BOMs manage dependency versions; SBOMs are structured component catalogs for transparency/assurance.

**"One dependency tree suffices for a container."** It typically omits JRE, OS packages, native tools, and runtime sidecars.

**"An SBOM is a CVE list."** An SBOM is an inventory; advisories/SCA/VEX are supplemental data/analyses.

**"No CVEs in BOM means safe."** Lack of vulnerability entries does not prove zero vulnerabilities.

**"A CVE match definitely means exploitable."** Verify exact versions, forks/backports, exposure, config, and impact analysis.

**"Package absent from scan means nonexistent."** Tools have blind spots for shaded/native/embedded/packed components.

**"More components means a better BOM."** Could reflect duplicates, differing scopes, or false identifications.

**"Latest SBOM describes all deployments."** Rollbacks/other regions/different images need BOMs bound to their exact digests.

**"Image tags are immutable identifiers."** Tags can move; use image digests and release mappings.

**"A signed BOM is complete and accurate."** Signatures protect origin/integrity per trust policy; generator inputs may be wrong or incomplete.

**"Hashes prove absence of malware."** Hashes only compare bytes against a reference, not semantics or provenance.

**"Format validation pass means accurate inventory."** Schema validation checks only structure/constraints.

**"SPDX and CycloneDX convert losslessly."** Fields/relationships may lack exact mappings; test conversions.

**"SPDX 2.x JSON applies identically to SPDX 3.x."** Different versions/schemas; verify explicitly.

**"Saving SBOMs in a folder suffices for response."** Needs searchable identities, artifact binding, owners, and deployment mappings.

**"Scanner 0 findings on tool timeout is still Pass."** No; unavailable scanners are gaps/errors.

**"Vendor VEX not_affected applies to all versions/configs."** Statuses have specific scopes, justifications, and expiration/reassessment terms.

**"CVSS alone dictates priority."** Factor in exposure, impact, threat intelligence, controls, and uncertainty.

**"Having an SBOM means achieving SLSA."** Build provenance/supply-chain practices differ from inventory.

**"SaaS lacks SBOM so guess the package list."** Record an evidence gap and apply risk-based supplier controls; never fabricate.

**"LicenseDeclared = NOASSERTION means no license."** No; no assertion was made, requiring review.

**"Signing an SBOM makes public sharing safe."** BOMs can expose proprietary metadata/internal paths; enforce classification and access policies.

**"PR fixing dependency closes the finding."** Rebuild, regenerate BOM, deploy the new digest, and retest.

**"Risk acceptance turns a missing SBOM into Pass."** No; exceptions are separate decisions and do not alter technical results.

**"SBOMs must be byte-for-byte identical every time."** Timestamps/IDs can vary; semantic inventory testing and artifact reproducibility are separate issues.

## 37. Practice exercises

### Exercise A — Reading a dependency graph

An API has:
- direct library A v1;
- library B v2 pulled in by A;
- library C v3 pulled in by B;
- direct library D v4;
- OS package E in the image.

Draw the graph with direct/transitive/image relationships and state which SBOM/source type detects each component. Design checks to catch omitted component C.

### Exercise B — Maven/Gradle and resolved versions

A Gradle build declares a version range for a JSON library; a developer generates an SBOM locally and CI builds the artifact 2 days later after a new version hits the registry.

Identify causes of BOM divergence, how to pin/resolve/lock versions, which metadata to store, and why source manifests alone are insufficient.

### Exercise C — Shaded JAR

A parser library is shaded into an internal namespace. Final-image SCA misses the upstream purl, whereas the build dependency tree includes it.

Write a plan reconciling source→shading→binary, documenting uncertainty and a test fixture. Never use "not found" as VEX `not_affected` without evidence.

### Exercise D — Image digest mismatch

CI generates an SBOM for image A, while deployment still uses tag `latest` pointing to image B. How should gates catch this? Write positive/negative tests, attestation subject/digest binding, and a runtime reconciliation plan.

### Exercise E — SPDX and CycloneDX

Using both JSON examples in this lesson, build a mapping table for document metadata, component IDs, versions, and relationships. Identify missing fields, test conversion with an approved tool/version, and note lost data. Do not assume all properties share equivalent semantics.

### Exercise F — New advisory

A hypothetical advisory hits a transitive dependency. The product has an API and worker on different versions, plus a rolled-back release still running in another region.

Design the response: package matching, deploy queries, owners, risk/exposure, VEX, mitigation, rebuild/deploy/retest, history, and reporting uncertainty.

### Exercise G — VEX not affected

A vendor claims `not_affected` for an advisory-impacted library because the vulnerable function is disabled. Verify:
- Do product/build/config match scope?
- Can runtime flags or plugins re-enable it?
- Which data processing paths might trigger the behavior?
- Are code/config/test evidence sufficient?
- When must it be reassessed and who approves?

Write a VEX-like assessment record with rationale, limitations, and owner.

### Exercise H — SBOM tool failure

The SBOM generator times out yet the pipeline proceeds; SCA receives an empty file, and the dashboard reports "0 vulnerable packages." Classify risk/control failures, define gates, alerts, and tests ensuring unavailable scanners never count as Pass.

### Exercise I — SaaS supplier

An analytics vendor provides no package-level SBOM while processing learner data. Design a supplier assurance plan: contracts, security practices, VEX/advisory notifications, data minimization, exit/resilience, owners, risk acceptance, and limitations.

### Exercise J — License review

An SBOM lists one dual-licensed package, one unknown-license package, one modified vendored library, and one component from a closed-source SDK.

Build a license review queue, distinguish declared/concluded, check obligations by distribution/usage, and explain why SBOMs do not replace legal analysis.

### Exercise K — Historical incident

Six months post-release, a new advisory emerges. Some image tags were overwritten and the SBOM registry kept only "latest." Analyze why past scope cannot be proven and design retention/immutable digest/archival controls.

### Exercise L — Metrics audit

A report claims "100% of codebases have SBOMs," yet only 40/50 production images are in the asset inventory, 15 images lack native scans, and 6 BOMs lack digest binding. Rewrite metrics by population, noting gaps, confidence, and remediation priorities.

### Exercise M — Supply-chain threat model

Diagram threat boundaries from source, dependency registries, CI runners, SBOM generators, signers, registries, and deployments to SCA/consumers. Use STRIDE or equivalent risk classification to propose controls and test evidence.

### Exercise N — Root-cause finding

A released `report-worker` contains a manually copied JAR outside Maven dependencies; the SBOM scanner missed it. Write a finding with observation/evidence/risk, root cause, containment, remediation, retest, and residual risk decision.

### Exercise O — Designing a 90-day assurance program

Plan:
1. Inventory critical services/artifacts and assign owners.
2. Select accepted SBOM formats/profiles and required fields.
3. Integrate generation with Maven/Gradle/CI.
4. Add image/runtime/native checks per risk.
5. Bind BOMs to artifact digests and provenance.
6. Establish registry access controls and retention.
7. Integrate SCA/advisory/VEX and supplier workflows.
8. Test forced generation failures/mismatched digests.
9. Run a mock zero-day drill by component purl.
10. Output evidence quality/coverage metrics and report limitations.

Include risk prioritization, measurable acceptance criteria, owners, CI/release/runtime mappings, negative tests, and tool-outage plans.

### Exercise P — Capstone case study

Learning Platform has:
- 60 deployed images in the fleet;
- 52 images with SBOMs, yet only 43 have verified digest mapping;
- 8 images missing entirely;
- 7 images containing native binaries of unknown version;
- an SCA rule marking vulnerabilities `not_affected` for all services based solely on package name;
- a SaaS vendor providing no inventory and no incident notification SLA;
- a base image rebuilt without changing the release tag.

Tasks:
1. Classify **coverage, quality, binding, vulnerability assessment, and supplier gaps**.
2. Write a claim with scope/period/limitations—never say "100% secure."
3. Propose remediations and owners per gap.
4. Select the 5 most critical negative tests and expected results.
5. Design a query locating affected deployments when a new advisory arrives.
6. Write a VEX assessment with `under_investigation` where evidence is insufficient.
7. Specify evidence required before closing findings.
8. Propose a dashboard showing Unhealthy/Unknown and retention for historical BOMs.

## 38. SBOM assurance checklist

This checklist helps assess a program; **checking every box does not prove a product has zero vulnerabilities**.

- [ ] Scope, products, releases, criticality, data flows, and supply-chain risks defined.
- [ ] Inventory of services/images/artifacts/deployments and owners exists.
- [ ] Source/build/artifact/image/runtime/product SBOMs distinguished.
- [ ] Accepted SPDX/CycloneDX format/version/profile chosen per consumers.
- [ ] BOM includes document metadata, generator identity/time, and target artifact.
- [ ] Direct/transitive dependencies/relationships match scope.
- [ ] Exact resolved versions and identifiers/purls used wherever possible.
- [ ] BOM clearly handles unknown/ambiguous packages.
- [ ] Maven/Gradle multi-module/profile/lockfile resolutions inspected.
- [ ] Shaded, vendored, native, JDK/JRE, OS/image packages evaluated per scope.
- [ ] Multi-arch images/sidecars and dynamic plugins inventoried or exclusions documented.
- [ ] Seeded fixtures/independent scans validate completeness/accuracy.
- [ ] BOM bound to immutable artifact/image digest.
- [ ] Source commit, build ID, CI builder, and deployment mapping evidenced.
- [ ] Authenticity/signatures/attestations verified per trust policy where applicable.
- [ ] SBOM registry enforces access control, audit, integrity, and retention.
- [ ] No secrets/private URLs/internal paths exposed against policy.
- [ ] BOM schema validation includes tool/version and results.
- [ ] Dependency graph references are unique/valid and schema changes tested.
- [ ] Generators/plugins/toolchains pinned, reviewed, and monitored.
- [ ] Tool timeouts/failures/empty outputs never become "0 components, Pass."
- [ ] Release gate runs positive/negative tests for mismatches and tampering.
- [ ] Runtime deployed digests reconciled against BOM/release registry.
- [ ] Historical BOMs retrievable for incidents/rollbacks per retention policy.
- [ ] SBOM paired with SCA/advisory intelligence having clear timestamps/versions.
- [ ] Matching ambiguity, forks/backports, and purl/CPE differences managed.
- [ ] VEX/product impact statuses include rationale and product/version/config scope.
- [ ] Missing packages in an SBOM are never assumed `not_affected`.
- [ ] Affected assets have owners, remediation/mitigation, retests, and risk-based deadlines.
- [ ] Licenses/obligations and vendor/SaaS evidence governed within scope.
- [ ] External SBOM distribution enforces authorization and integrity checks.
- [ ] Coverage/quality metrics state numerators, denominators, periods, and exclusions.
- [ ] Security assurance Claim–Argument–Evidence exists with clear limitations.
- [ ] Design, implementation, and operating effectiveness distinguished.
- [ ] Findings/control failures distinguished from evidence gaps and exceptions.
- [ ] Risk acceptance does not flip Pass/Fail or drop mandatory requirements.
- [ ] Dependency, builder, artifact, supplier, and advisory changes trigger reassessment.
- [ ] Response drill locating affected deployments from a simulated advisory completed.

## 39. Takeaways

1. **An SBOM is a machine-readable catalog describing software components and dependency relationships within a specific scope**, not a CVE list or security certificate.
2. **Dependency manifests/lockfiles, SCA, VEX, provenance, and SBOMs play distinct roles**; combine them rather than conflating them.
3. BOM quality depends on **identity, scope, graph relationships, completeness, accuracy, freshness, and traceability**.
4. A Java/Spring application also involves shaded JARs, native libraries, JDK/JRE, OS/base images, plugins, and sidecars; scanning only the Maven tree is rarely enough for runtime.
5. **SPDX/CycloneDX are formats enabling interoperability**; select versions/profiles and validate them rather than forcing one schema example onto every version.
6. **Immutable artifact/image digest binding** matters more than tags/version labels; connect source→build→SBOM→release→deployment.
7. **Signatures/attestations protect aspects of integrity/provenance**, without guaranteeing input inventory accuracy or malware absence.
8. **SBOM + SCA/advisories enable querying new vulnerability impact**, yet exploitable/not-affected conclusions require VEX/risk/technical evidence scoped to product/config.
9. **Unavailable scanners, unknown components, or vendor gaps represent uncertainty/gaps**, not "no vulnerabilities."
10. **License metadata in an SBOM does not determine legal obligations on its own**; review usage/distribution and license terms.
11. **Security assurance is an evidence-backed, bounded claim**: requirements → generator/validator → artifact binding → impact queries → findings/remediation/retests → monitoring.
12. **Continuous SBOM assurance** must respond to every change in code, dependencies, builds, images, runtime, suppliers, and threat intelligence throughout development and operations.
