# Checking Vulnerabilities and Component Information Without Treating Them as Absolute Guarantees

## 1. What Problem Does Software Supply Chain Checking Solve?

A JVM library published to Maven Central does not consist solely of JARs written by the team itself. It also depends on third-party libraries, transitive dependencies, build plugins, packaging tools, dependency download repositories, and the CI environment. One component may contain a published vulnerability; another component may be misidentified because of a similar name or version; and a dependency absent from a report is not necessarily safe either.

Software supply chain checking helps the team answer:

- Which components does the release contain, including direct and transitive dependencies?
- By which Maven coordinates, Package URL (PURL), CPE, or hash is each component identified?
- Are there any advisories/CVEs applicable to the exact component and version being released?
- Can the vulnerability be exploited given how the application uses the dependency?
- Is there a fixed version, mitigation, or evidence showing the component is unaffected?
- From which source, commit, dependencies, and environment was the artifact built?
- Does the report/SBOM accurately describe the final artifact bundle downloaded by consumers?

In the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson focuses on checking vulnerabilities and component information before releasing a JVM library. The goal is to produce reviewable evidence supporting release decisions while clearly understanding the limitations of data, tools, and scan results.

After this lesson, you can:

- Distinguish dependency inventory, SBOM, Software Composition Analysis (SCA), and build provenance.
- Inspect direct dependencies, transitive dependencies, build plugins, and components packaged inside a JAR.
- Understand how GAV, PURL, CPE, and hashes support component identification.
- Generate and inspect an SBOM in CycloneDX or SPDX format.
- Read CVE/advisory findings, severity, affected versions, and fixed versions.
- Evaluate reachability, deployment context, and exploitability before deciding to block a release.
- Manage false positives, false negatives, and time-bound exceptions.
- Combine scanning with dependency locking, checksums, signatures, and provenance in CI/CD.

## 2. Distinguishing Inventory, SBOM, SCA, and Provenance

These concepts are related but do not replace one another:

| Concept | Question answered | Typical output |
| --- | --- | --- |
| **Dependency inventory** | Which modules is the build resolving? | Dependency tree, resolved configuration |
| **SBOM** | Which components make up the product and how do they relate? | CycloneDX or SPDX file |
| **SCA** | Which components match known advisories/vulnerabilities? | CVE/advisory report and policy result |
| **Provenance** | Where, when, and by what process was the artifact created? | Attestation describing source, builder, dependencies, and outputs |
| **Signature** | Do the artifact's bytes match the signature of a publisher key? | OpenPGP `.asc` signature and key fingerprint |
| **Checksum** | Do current bytes match the published/recorded digest? | SHA-256/SHA-512 or sidecar checksum |

A dependency tree is a snapshot of the dependency configuration resolved by the build tool. An SBOM standardizes the inventory so different systems can exchange it. SCA matches the inventory against vulnerability data sources. Provenance records how the artifact was built. Signatures and checksums verify integrity/signing origin. No single output by itself proves every aspect of the supply chain is safe.

### 2.1. SCA Is Not Exploitability Testing

SCA primarily searches for components potentially matching published vulnerabilities. It does not by itself prove that:

- The vulnerable code is called in the application.
- Untrusted data flows can reach that code.
- Runtime configuration permits exploitation.
- There are no unpublished vulnerabilities or vulnerabilities absent from the data source.
- Every component inside the artifact was accurately identified.

Conversely, having zero findings does not prove the application has no vulnerabilities. Tools can miss components, fail to identify names/versions, fail to analyze embedded files, or lack newly published advisories.

## 3. Identifying All Components of a JVM Library

### 3.1. Direct and Transitive Dependencies

For example, library report-core declares json-adapter, and json-adapter depends on parser-engine:

```text
report-core
└── json-adapter
    └── parser-engine
```

json-adapter is a direct dependency; parser-engine is a transitive dependency. Reading only the dependencies section in report-core's POM may hide the full resolved graph from the team. Inspect the dependency tree of every relevant configuration.

### 3.2. Commonly Overlooked Components

| Category | Example | Why it must be checked |
| --- | --- | --- |
| Compile/runtime dependencies | Direct and transitive JARs | May be packaged or loaded alongside the application |
| Provided/test dependencies | Servlet API, JUnit, test frameworks | May affect the build/test environment or be provided by the platform |
| Build plugins | Maven plugins, Gradle plugins | Execute during artifact creation and have CI privileges |
| Annotation processors/code generators | Processors generating code at compile time | Can execute code during the build |
| Shaded/relocated dependencies | Libraries merged into another JAR | No longer appear as separate dependencies in the consumer POM |
| Embedded resources | JARs nested inside resources or native libraries | May not appear in the dependency tree |
| Runtime platform | JDK, container base image, OS packages | Not fully described by the library's POM |
| Toolchain | Maven/Gradle, compiler, signing tools | Can affect artifact contents or integrity |

For a released library, distinguish at least three perspectives:

1. **Build graph:** dependencies and plugins used by CI to produce the artifact.
2. **Published component:** the POM, JAR, classifiers, resources, and actual published contents.
3. **Consumer/runtime graph:** dependencies downloaded and run by an application in a real environment.

The three perspectives overlap but are not identical. A test dependency may never be downloaded by consumers; a shaded dependency may reside inside the JAR even though it is no longer in the POM; the JDK and OS libraries may affect runtime yet sit outside the Maven dependency graph.

### 3.3. Obtaining the Dependency Tree with Maven

In Maven, view the project's dependency tree:

```bash
mvn --batch-mode dependency:tree
```

To see more detail, run:

```bash
mvn --batch-mode dependency:tree -Dverbose
```

dependency:tree reveals direct/transitive relationships, scopes, and selected versions. It does not automatically list all build plugins, shaded JAR contents, or runtime platform components. Supplement it with checks on plugins, packaging, and final artifacts.

### 3.4. Obtaining the Dependency Graph with Gradle

Gradle has multiple configurations such as compileClasspath, runtimeClasspath, testRuntimeClasspath, and plugin configurations. View dependencies of a configuration:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration testRuntimeClasspath
```

To find out why a version was selected:

```bash
./gradlew dependencyInsight \
  --dependency parser-engine \
  --configuration runtimeClasspath
```

Do not scan only one configuration and treat it as a complete inventory. Select configurations matching the target: library runtime, tests, plugins/build logic, or consuming applications.

## 4. Component Identification: GAV, PURL, CPE, and Hash

A scanner needs to know precisely which component is being referenced. Different identifiers serve different purposes:

| Identifier | Example | Role |
| --- | --- | --- |
| Maven GAV | com.example:parser-engine:2.3.1 | Group, artifact, and version coordinates in Maven |
| PURL | pkg:maven/com.example/parser-engine@2.3.1 | Package identifier by ecosystem and name/version |
| CPE | cpe:2.3:a:vendor:product:version:*:*:*:*:*:*:* | Product identifier in vulnerability databases such as NVD |
| SHA-256 | Digest of a JAR file | Identifier of specific byte content |

### 4.1. GAV Is Not Always Enough

GAV is useful for resolving artifacts in Maven repositories. However, advisory sources may refer to a component by product name, vendor, CPE, PURL, or another package name. A scanner may need to infer identity from artifact names, manifests, metadata, or JAR contents to link GAV to advisories.

Two artifacts with similar names are not necessarily the same component. Conversely, the same component may be distributed under different coordinates after a fork, relocation, or groupId change. When investigating a finding, verify:

- Resolved groupId, artifactId, and version.
- PURL/package ecosystem if available.
- Vendor/product and CPE inferred by the scanner.
- Hash of the JAR under inspection.
- Advisory source and affected version range.

### 4.2. CPE Matching Can Produce False Positives

OWASP Dependency-Check uses evidence from dependency names, metadata, and contents to determine a CPE and map it to CVEs. When evidence is ambiguous, the scanner can mistakenly assign the CPE of a different product with a similar name. Therefore, cross-check a finding against the actual component, version, vendor, and advisory before drawing conclusions.

PURL identifies a package within an ecosystem; CPE is typically used to identify products in vulnerability databases. Do not treat these two strings as directly interchangeable.

### 4.3. Hashes Identify the Exact File, Not Whether the File Is Safe

SHA-256 can determine whether two downloads share identical content:

```bash
sha256sum report-core-1.4.0.jar
```

If the digest differs from the digest recorded in the manifest or release record, investigate the discrepancy. A hash does not tell whether a component has vulnerabilities; it only confirms byte contents. An OpenPGP signature adds evidence that those bytes were signed by the corresponding key, though the key fingerprint still requires verification.

## 5. SBOM: Software Bill of Materials

An SBOM (Software Bill of Materials) is a structured inventory of components in software and the relationships among them. For a JVM library, an SBOM should describe the released product, direct/transitive dependencies, versions, suppliers if known, package identifiers, and dependency relationships.

### 5.1. Choosing a Format

Two common standards:

| Standard | Characteristics |
| --- | --- |
| **CycloneDX** | OWASP standard, standardized as ECMA-424; supports components, dependency graphs, vulnerabilities, VEX, and multiple BOM types |
| **SPDX** | Standard for exchanging component, package, file, license, copyright, and relationship information |

Choose a format based on the consumer ecosystem, management tooling, and organizational requirements. An organization can generate both formats if needed, while keeping identifiers, versions, and creation timestamps consistent.

### 5.2. Fields to Include

A useful SBOM typically records:

- Metadata of the described product: name, version, publisher/supplier if known.
- Creation timestamp and SBOM generation tool.
- List of components and versions.
- PURL or equivalent identifiers when available.
- Component hashes if collected by the tool.
- Direct/transitive dependency relationships.
- License/copyright metadata if available in source data.
- Completeness level of the inventory and unanalyzed portions.

Do not fill guessed values into an SBOM. If supplier, hash, or dependency relationships are unknown, leave them as unknown/unspecified per the schema instead of fabricating evidence.

### 5.3. An SBOM Does Not Prove Its Own Completeness

An SBOM can be syntactically valid yet miss components because:

- The tool read only the POM without analyzing JAR contents.
- Dependencies were shaded or relocated.
- Plugins/build extensions fell outside the generator's scope.
- Dependencies are loaded dynamically or fetched externally at runtime.
- Native libraries, the JDK, or OS packages sit outside the project graph.
- The build used a different profile/configuration than the SBOM generation run.

Check the generator's completeness declarations, scope, and limitations. Compare the SBOM against the dependency tree and artifact file listing to spot discrepancies.

### 5.4. Generating SBOMs for Maven and Gradle

In Maven, the CycloneDX Maven Plugin can generate an SBOM from the dependency graph. If the plugin version is pinned in the parent POM and an sbom profile binds the makeAggregateBom goal to the verify phase, run:

```bash
mvn --batch-mode -Psbom verify
```

In Gradle, the CycloneDX Gradle Plugin provides the cyclonedxBom task once the plugin is configured:

```bash
./gradlew cyclonedxBom
```

Task names, output paths, and configuration scopes depend on the plugin version and configuration. Pin the generator version, verify the SBOM was generated from the exact release candidate, and store it alongside the release record.

## 6. Checking for Known Vulnerabilities

### 6.1. Data Sources and Tools

SCA scanners typically combine an inventory with one or more advisory sources. Examples include:

| Tool/Source | Role |
| --- | --- |
| OWASP Dependency-Check | Analyzes dependencies, infers CPEs, and matches CVEs/advisories |
| OSV-Scanner | Scans lockfiles, source trees, or SBOMs for advisories in the OSV ecosystem |
| NVD | CVE database and CPE/CVSS data maintained by NIST |
| OSV database | Structured advisories supporting package ecosystem and version range mappings |
| CISA KEV Catalog | List of vulnerabilities with evidence of active exploitation in the wild; serves as a prioritization signal |

Each tool has its own identification method, data sources, update frequency, and analysis scope. One scanner may recognize Maven packages well yet struggle with shaded JARs; another may read SBOMs well yet depend on the completeness of the input SBOM.

### 6.2. Scanning Dependencies with OWASP Dependency-Check

Dependency-Check offers plugins for Maven and Gradle. In a Maven project with the plugin and data sources configured, run:

```bash
mvn --batch-mode verify
```

The check goal binds to the lifecycle per project configuration. The goal can be invoked directly if the plugin is declared/version-pinned in the build.

In a Gradle project with the plugin applied:

```bash
./gradlew dependencyCheckAnalyze
```

Reports usually list recognized dependencies, CPE evidence, CVEs, and severities. Read component details and evidence thoroughly; do not look solely at finding counts or red/green dashboard indicators.

### 6.3. Scanning Lockfiles or SBOMs with OSV-Scanner

OSV-Scanner can inspect SBOMs and lockfiles. Example scanning an SBOM:

```bash
osv-scanner --sbom bom.cdx.json
```

Or scanning supported lockfiles:

```bash
osv-scanner --lockfile=gradle.lockfile
```

Check CLI versions and supported lockfile types in the tool documentation before adding it to CI. Do not assume Gradle or Maven lockfiles are supported identically across every OSV-Scanner version.

## 7. Reading Findings: From CVE to Real-World Risk

A finding is more than a CVE name. Before making a decision, gather these details:

| Data | Question |
| --- | --- |
| Component identity | Which exact GAV/PURL/hash is the finding referring to? |
| Advisory/CVE | What is the authoritative source and when was it updated? |
| Affected range | Does the current version fall within the affected range? |
| Fixed version | Is a fixed version or patch available yet? |
| CVSS/severity | What is the technical severity according to its vector? |
| EPSS/exploitation signal | Are there exploitation signals or estimated exploitation probabilities? |
| Reachability | Can the application invoke the vulnerable code? |
| Exposure/context | Does the component run on a public server, client, test, or build-time only? |
| Mitigation | Is there a verified configuration or mitigating control? |

### 7.1. CVSS Is Not an Absolute Remediation Priority

CVSS describes severity based on assumed vectors and exploitation conditions. It does not automatically know whether the application uses the affected feature, whether the component is exposed to the Internet, or what data passes through that code. Two findings with identical CVSS scores can carry very different operational risks.

EPSS, when available, is a signal estimating the probability that a CVE will be exploited in the wild over a given period. It does not prove the vulnerability is being exploited in your system and does not replace impact assessment.

### 7.2. Reachability and Usage Scope

Ask:

- Is the dependency direct or transitive?
- Is it on the product's runtime classpath?
- Is the vulnerable code present in the packaged JAR?
- Does the application invoke the vulnerable method/class?
- Can untrusted input reach that code?
- Is the affected functionality enabled in deployment configuration?
- Is the dependency used only in tests/builds or executed by consumers at runtime?

Failing to find a call path in a single static scan is not enough to conclude exploitability is impossible. Reflection, service loaders, plugins, dependency injection, or dynamic call paths can leave reachability analysis incomplete.

### 7.3. Prioritization Decisions

A practical triage model:

| Priority | Example condition | Action |
| --- | --- | --- |
| P0/Critical | Active exploitation exists, component is exposed, and impact is severe | Halt release; patch/remove or apply approved emergency mitigation |
| P1/High | Affected runtime component, significant exploitability, or plausible call path | Prioritize upgrade/mitigation before release |
| P2/Medium | Affected yet limited exposure/reachability or existing mitigation | Record, remediate per SLA, and verify evidence |
| P3/Low/Informational | Low risk, non-runtime component, or advisory does not apply | Monitor, document rationale, and re-evaluate when new data arrives |

This is an example internal policy, not a mandatory classification scale. Organizations must define thresholds, SLAs, and exceptions based on exposure, handled data, product type, and compliance obligations.

## 8. False Positives, False Negatives, and Handling Exceptions

### 8.1. False Positives

A false positive occurs when a scanner reports a vulnerability that does not apply to the actual component. Some causes:

- CPE inferred from an overly generic artifact name or wrong vendor.
- Advisory describes a different product with a similar name.
- Version misread from a manifest or filename.
- A fork/relocation shares the same name without containing the affected code.
- The scanner does not understand specific package metadata or layout.

Verification steps:

1. Record the finding ID, CVE/advisory, scanner, and scan timestamp.
2. Determine the GAV, PURL, CPE, and SHA-256 of the actual file.
3. Read the original advisory, vendor advisory, and affected version range.
4. Compare the component's code/metadata against the affected product.
5. Record evidence, reviewer, and conclusion.

Never add a suppression simply because a finding turned the pipeline red. When suppression is necessary, scope it tightly to the exact CVE and component, specifying rationale, approver, and expiration date. Re-run scans after scanner upgrades or advisory updates.

### 8.2. False Negatives

A false negative occurs when a real component or vulnerability exists yet the tool fails to report it. Common causes:

- Component is not inventoried or is hidden inside a shaded/embedded JAR.
- Package identity fails to match advisory sources.
- Database is not updated with new CVEs/advisories.
- Scanner cannot parse the file type or ecosystem.
- Build uses a different profile/configuration than the scanned configuration.
- Advisory is not yet published or the vulnerability is unknown.
- Vulnerability resides in internal code, plugins, or the runtime platform outside scan scope.

Reduce false negative risk by combining multiple sources of evidence: dependency trees, SBOMs, file inventories, JAR inspection, complementary scanners, vendor advisories, lockfiles, and provenance. Do not run multiple scanners of the same kind and treat scanner count as sufficient proof; select tools with complementary coverage.

### 8.3. Suppressions and VEX

A suppression is a rule instructing a scanner to ignore a specific finding. VEX (Vulnerability Exploitability eXchange) is a way to communicate the impact status of a vulnerability for a specific product/version. VEX can record statuses such as:

| VEX Status | General meaning |
| --- | --- |
| Not affected | Product is unaffected; must state rationale and evidence |
| Affected | Product is affected |
| Fixed | Product is fixed in the specified version |
| Under investigation | Insufficient evidence to conclude |

Do not use Not affected merely because the team has not yet found a call path. Describe the component, product version, vulnerability, justification, and evidence. When the product changes, older VEX statements may become invalid; review scope and validity periods.

## 9. Dependency Locking and Integrity Verification

SCA is meaningful only if it scans the exact dependencies that were built. If dependency versions shift between runs, scan results and released artifacts may no longer correspond.

### 9.1. Maven: Explicit Version and Plugin Management

Maven does not provide a built-in dependency lockfile mechanism equivalent to Gradle Dependency Locking in core. To reduce drift:

- Declare explicit versions or import managed BOMs.
- Avoid version ranges and SNAPSHOTs in release builds.
- Declare explicit versions for Maven plugins and build extensions.
- Use the Maven Wrapper and fix Maven/JDK versions.
- Use trusted repository mirrors and HTTPS.
- Archive dependency trees, SBOMs, and checksums of release candidates.
- Use Enforcer/dependency convergence checks if the project needs to detect version conflicts.

Example version management via BOM in a POM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>1.4.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

A BOM helps manage consistent versions, but does not prove dependencies are safe or builds are reproducible. You must still archive the dependency tree and verify the actual resolved versions.

### 9.2. Gradle: Dependency Locking

Gradle Dependency Locking records resolved versions for locked configurations. Example:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

After configuring, resolve the managed configurations and write lock state:

```bash
./gradlew dependencies --write-locks
```

Commit lockfiles alongside source so subsequent builds use recorded versions. This command resolves configurations of the current project; in multi-project builds, run it for every relevant subproject/configuration or create a dedicated task to resolve the exact configurations requiring locks.

Locking does not automatically lock every part of a build. Inspect which configurations were resolved and locked; plugin/buildscript dependencies and external tools still need separate management. Do not use dependency locking to pin SNAPSHOT/changing dependencies: versions can stay constant while contents change.

### 9.3. Gradle: Dependency Verification

Gradle can record verification metadata for dependency checksums and signatures:

```bash
./gradlew --write-verification-metadata sha256,pgp help
```

This command resolves dependencies and creates or updates the verification metadata file. Review each checksum/key before trusting it, then commit the file. If checksums are taken only from an unverified download, the workflow becomes trust-on-first-use: it detects changes in subsequent runs yet does not prove the initial download source was trustworthy. When PGP signatures exist, verify fingerprints through an independent source before adding keys to the trusted keys list.

Obtain expected fingerprints or checksums from an independent trusted source, such as a verified publisher, release record, or controlled internal repository. Dependency verification detects unexpected artifact modifications; it is not a vulnerability scan.

### 9.4. Combining Checksums, Signatures, and Scanners

| Check | What does it detect? | What does it not prove? |
| --- | --- | --- |
| Checksum | Byte contents differing from recorded digest | Who the publisher is or that the component has no CVEs |
| OpenPGP signature | Bytes matching the signature of a public key | That the key belongs to the right publisher unless fingerprint is verified |
| SCA scan | Components matching known advisories/vulnerabilities | Absence of unknown or undetected vulnerabilities |
| SBOM | Component inventory and relationships observed by the tool | Absolute completeness of the inventory |
| Provenance | Source and build process per attestation | That the build process has no bugs or dependencies have no vulnerabilities |

These verification layers complement one another. A trustworthy release requires evidence of identity, content, provenance, and component risk; no single result should substitute for all others.

## 10. Provenance: How Was the Artifact Built?

An SBOM describes components; provenance describes the artifact creation process. Under SLSA Build Provenance, an attestation can link:

- The builder/platform that performed the build.
- The source repository and commit used.
- The build definition and parameters.
- Resolved input dependencies if recorded.
- Output artifacts and their digests.

Useful provenance for a Maven Central release should bind SHA-256 digests of the POM/JAR/SBOM to the commit/tag, workflow run, builder identity, toolchain, and resolved dependency list. Consumers or release reviewers can compare this digest against artifacts downloaded from the repository.

Provenance is valuable when generated by a trusted build platform with verified signatures/attestations. A JSON file written by an untrusted script itself does not become trustworthy provenance evidence.

### 10.1. Distinguishing Provenance From Artifact Signatures

An `.asc` signature typically confirms a specific file was signed by a corresponding key. Provenance links the artifact to source and the build process. A validly signed artifact can still be built from a malicious commit; provenance describing a good build still requires digest verification to ensure the inspected file is the exact output referenced by the attestation.

## 11. Integrating Supply Chain Checks Into CI/CD

A release pipeline can organize steps as follows:

```mermaid
flowchart TD
    A["Checkout protected commit/tag"] --> B["Resolve dependencies"]
    B --> C["Build and test"]
    C --> D["Generate dependency inventory and SBOM"]
    D --> E["SCA scan + policy check"]
    E --> F{"Does finding require blocking?"}
    F -->|"Yes"| G["Stop; patch or approved exception"]
    G --> B
    F -->|"No"| H["Package candidate and compute digest"]
    H --> I["Generate provenance"]
    I --> J["Sign artifacts and SBOM/attestation per policy"]
    J --> K["Inspect final bundle"]
    K --> L["Upload to Central Portal"]
    L --> M["Validation and release approval"]
    M --> N["Publish and verify public digest"]
```

### 11.1. When to Scan

Do not scan only once on the main branch:

- **Pull request:** scan changed dependencies and warn early before merge.
- **Nightly/scheduled:** re-scan current lockfiles/SBOMs because new advisories can appear even without source changes.
- **Release candidate:** scan the exact dependencies and artifacts prepared for release.
- **Post-publish:** retain SBOMs/provenance/release records so affected releases can be looked up when new CVEs emerge.

A release may have zero findings at publish time yet be affected by an advisory published later. Therefore, archiving inventories and digests allows identifying which releases contain an affected component without guessing past dependency graphs.

### 11.2. Scanning the Exact Final Artifact

If a pipeline builds a JAR and then shades, relocates, repackages, or adds resources, an SBOM generated too early may misdescribe the final file. Generate the SBOM after final component assembly or reconcile the SBOM against the final artifact. In multi-module builds, generate per-module BOMs and/or an aggregate BOM as appropriate; document scope and completeness.

For Maven Central libraries, verify at least:

- GAV, POM, and transitive dependencies.
- Main JAR and published classifiers.
- Shaded/embedded libraries if present.
- Plugins and toolchain used to create artifacts.
- SBOM and provenance bound to the exact release candidate digest.
- Scan results and data sources at scan time.

## 12. Release Policies, Exceptions, and Evidence

Avoid simplistic policies like "fail on any CVE" or "pass if the scanner reports nothing." A policy can consider:

1. Severity level and advisory source.
2. Whether a known exploit exists.
3. Whether the affected version range matches precisely.
4. Whether the component is inside the runtime artifact.
5. Evidence of reachability and exposure.
6. Availability of a fixed version or mitigation.
7. Whether the finding is a false positive or still under investigation.

When approving an exception, record:

| Field | Information to store |
| --- | --- |
| Finding | CVE/advisory, scanner, component GAV/PURL/hash |
| Decision | Accept risk, not affected, mitigate, or defer |
| Evidence | Affected range, code path, configuration, vendor advisory, tests |
| Owner | Responsible person and approver |
| Due date | Expiration date or re-evaluation date |
| Controls | Upgrade, patch, feature disablement, network control, or monitoring |
| Scope | Specific product version/release covered |

Exceptions must be time-bound and tied to the exact component/version. Do not create blanket suppressions for a CVE across all projects or all versions when evidence applies to only one release.

## 13. Practice Scenarios

### Scenario 1: Scanner Reports a CVE for a Transitive Dependency

A released library report-core:1.4.0 has a transitive dependency parser-engine:2.3.1. The scanner reports a High CVE affecting versions 2.0.0 through 2.3.2; the fixed version is 2.3.3.

Verify:

- Is the actual version really 2.3.1?
- Does the advisory apply to the exact Maven package/PURL?
- Is the component in the runtime graph and final JAR?
- Does report-core's public API invoke the affected code path?
- Can parser-engine be upgraded to 2.3.3 without breaking compatibility?

If the version is affected and a compatible fix exists, prioritize upgrading the dependency, running compatibility tests, and re-scanning. Do not dismiss the finding with the excuse "it is a transitive dependency."

### Scenario 2: CPE Matching Looks Incorrect

The scanner assigns the CPE of another product to com.example:parser-engine:2.3.1. The name is similar, yet the vendor and advisory description do not match.

Verify the POM, supplier, PURL, manifest, hash, and JAR contents. If evidence shows the component is not the product in the advisory, create a scoped suppression for that finding or issue an appropriate VEX statement with reviewer and re-evaluation date. Do not disable the entire CPE analyzer.

### Scenario 3: Zero Findings Yet SBOM Misses a Component

The SBOM contains only dependencies in the POM, whereas the released JAR includes a shaded library.

Scan results are insufficient to declare the artifact clean. Inventory the JAR contents, identify the shaded library, update the SBOM generation workflow, and re-scan. Note that shaded code may carry a different version or have been modified; collect provenance evidence rather than guessing versions from package names.

### Scenario 4: A New Advisory Appears After Publishing

A new CVE affects parser-engine:2.3.1 while report-core:1.4.0 is already on Maven Central.

Look up the release's SBOM/provenance, identify which consumers/releases contain the affected component, assess reachability and exposure, and release a fixed version if needed. Bytes of an already published release cannot be altered; a new version and appropriate advisory notice are required.

## 14. Self-Check Exercises

1. How do an SBOM, an SCA report, and build provenance differ?
2. Why does a dependency tree not always list every component inside the final JAR?
3. How do GAV, PURL, CPE, and SHA-256 each help identify a component?
4. Why can CPE matching produce false positives?
5. Why does a scanner reporting zero findings not prove a product has no vulnerabilities?
6. What two types of information do CVSS and EPSS provide? Why should release decisions not rely on a single metric alone?
7. When can a finding be considered a false positive and what evidence must be retained?
8. How does VEX differ from a scanner suppression?
9. What problems do dependency locking and dependency verification solve? Do they replace SCA?
10. Why must an SBOM be reconciled with the final artifact after shading/repackaging?
11. How do provenance and OpenPGP signatures complement each other?
12. If a CVE is published after a release has shipped, which data should the team use to determine the scope of impact?

**Suggested Answers:** (1) An SBOM is a standardized inventory; an SCA report is the result of matching an inventory against advisories; provenance describes source and build processes. (2) Because dependencies may be shaded, embedded, dynamically loaded, or part of the toolchain/runtime outside the graph. (3) GAV/PURL describe package coordinates; CPE describes products in vulnerability datasets; SHA-256 identifies exact bytes. (4) Because scanners infer product identity from potentially ambiguous evidence. (5) Because inventory gaps, mapping gaps, newly published advisories, or undisclosed vulnerabilities may exist. (6) CVSS describes severity by vector; EPSS estimates exploitation signals/probabilities; reachability and context are still needed. (7) When identity/version does not match the advisory with independent evidence; retain finding, component identity, hash, advisory, rationale, reviewer, and expiration. (8) Suppression tells a scanner to ignore a finding; VEX communicates structured impact status for a product/version. (9) Locking fixes resolved versions; verification checks checksums/signatures; neither detects CVEs. (10) Because an SBOM generated before packaging can miss shaded components. (11) Signatures verify bytes and signing keys; provenance links bytes to source/builder/dependencies. (12) Use SBOM, provenance, digests, versions, and release records to identify affected products/releases.

## 15. Official References

- [OWASP Dependency-Check](https://owasp.org/projects/dependency-check): SCA, dependency identification, CPEs, and CVEs.
- [OWASP Dependency-Check — Suppressing False Positives](https://dependency-check.github.io/DependencyCheck/general/suppression.html): creating scoped suppressions for misidentified findings.
- [CycloneDX Specification](https://cyclonedx.org/specification/overview/): ECMA-424 standard, components, dependency graphs, vulnerabilities, VEX, and completeness.
- [CycloneDX — SBOM Capability](https://cyclonedx.org/capabilities/sbom/): component inventory and dependency relationships.
- [OSV-Scanner Usage](https://google.github.io/osv-scanner-v1/usage/): scanning lockfiles and SBOMs.
- [CISA — Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog): list of CVEs with known evidence of exploitation.
- [NIST — National Vulnerability Database](https://nvd.nist.gov/): CVEs, CPEs, and vulnerability assessment data.
- [SLSA — Build Provenance](https://slsa.dev/spec/v1.2/provenance): attestations covering builder, source, dependencies, and output artifacts.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): locking resolved dependency versions.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): verifying dependency checksums and signatures.
- [Apache Maven — Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/): inspecting dependency trees and dependency information.

Supply chain checks are valuable when inventories, SBOMs, scans, provenance, and integrity evidence all accurately describe the release candidate. Use scanner results to ask questions and prioritize investigations; verify component identity, affected ranges, reachability, and context before deciding. A clean report reflects only what tools could identify at scan time, not an absolute certification that the artifact carries zero risk.
