# Software Bill of Materials (SBOM) and Dependency Traceability

A Java application rarely consists solely of classes written by the development team. During a build, the application typically combines direct libraries, transitive dependencies, plugins, runtimes, system libraries, and sometimes components packaged from third parties. If a library has a vulnerability, changes its license, or is recalled, the team needs to know which products contain it, where the dependency came from, and which versions were released.

A **Software Bill of Materials (SBOM)** is a structured inventory describing the software components inside a product. An SBOM supports inventory management, vulnerability analysis, license checking, and supply chain traceability. It helps answer "what does this product contain?" but does not by itself prove a product is safe, does not replace security testing, and does not prove how the artifact was built.

For full traceability, combine the SBOM with the dependency graph, lock/verification metadata, artifact digests, build provenance, and signatures or attestations when required by the workflow. Together, these form a link from source revisions and resolved dependencies to the deployed binary.

## 1. What Is an SBOM?

An SBOM is a manifest of the components making up a software product, represented in a machine-readable and exchangeable format. Depending on scope, an SBOM can describe:

- direct libraries and packages;
- transitive dependencies;
- internal modules or components;
- frameworks and runtime components;
- operating system packages inside a container image;
- files or components embedded inside an archive;
- relationships between components;
- supplier, version, license, and checksum metadata when available.

An SBOM can be generated from the build tool's dependency graph, by analyzing the packaged archive, or by scanning a container image. These three approaches can yield different results because they observe different layers of the product.

### 1.1. What Questions Does an SBOM Answer?

For example, when an advisory discloses a vulnerability in a JSON library, the team can use an SBOM to:

1. find which artifacts contain the affected package;
2. identify the version in use;
3. check whether the package is a direct or transitive dependency;
4. trace the dependency path leading to the package;
5. identify which releases and environments are running that artifact;
6. decide whether to upgrade, remove, mitigate, or document why it is not affected.

When license requirements apply, an SBOM lists components and license metadata for legal or compliance review. During a supply chain incident, an SBOM helps rapidly determine the scope of potentially impacted products.

### 1.2. What Is an SBOM Not?

An SBOM does not automatically:

- detect all vulnerabilities;
- prove a component is exploitable in the application;
- prove dependencies were downloaded from trusted sources;
- prove source code or the build process was not tampered with;
- replace tests, code review, SAST, DAST, or container scanning;
- guarantee every file in an artifact was accurately identified;
- prove an artifact was built from the claimed commit.

An SBOM is inventory data. The quality of conclusions depends on completeness, accuracy, generation timing, and the ability to bind it to the right artifact.

## 2. Distinguishing SBOM from Maven BOM

In the Java ecosystem, the term BOM appears with two distinct meanings:

| Term | Meaning | Purpose |
|---|---|---|
| Maven BOM (Bill of Materials) | A POM managing dependency versions via `dependencyManagement` | Helps projects resolve dependencies according to a defined version set |
| SBOM (Software Bill of Materials) | An inventory of a product's actual components | Inventory, security, licensing, and traceability |

A Maven BOM controls dependency versions before and during the build. An SBOM describes the components included in or identified as part of the product after resolution/build.

A Maven BOM is not automatically an SBOM. Conversely, an SBOM can be generated from a dependency graph influenced by one or more Maven BOMs.

Maven BOM example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>platform-dependencies</artifactId>
            <version>4.2.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This configuration manages dependency versions. It does not enumerate every final component packaged into the application, nor does it replace an SBOM.

## 3. Common SBOM Formats

Two widely used formats in the software supply chain are SPDX and CycloneDX.

### 3.1. SPDX

SPDX is an open standard for representing components, packages, files, licenses, relationships, and software metadata. It is used for component inventory and exchanging license/compliance data.

SPDX information can include:

- document metadata;
- package/component names and versions;
- supplier or originator when known;
- download locations or external references;
- declared/concluded licenses;
- checksums;
- file and package relationships;
- creator/tool that produced the document;
- copyright notices and annotations.

SPDX has multiple versions and serializations. When exchanging SBOMs, agree on the specification version and file format supported by consuming tools.

### 3.2. CycloneDX

CycloneDX is an SBOM standard initiated by OWASP supporting components, services, dependency relationships, and supply-chain security data.

A CycloneDX BOM can contain:

- document and creation tool metadata;
- component names, versions, and suppliers;
- package URLs (PURL);
- hashes;
- licenses;
- external references;
- the dependency graph;
- vulnerability data or links to related data, depending on version and workflow.

CycloneDX is commonly exchanged as JSON or XML. Choose a schema version compatible with your generator, validator, and receiving systems.

### 3.3. Choosing SPDX or CycloneDX

| Criterion | SPDX | CycloneDX |
|---|---|---|
| Traditional focus | Component inventory, licensing, and software package metadata | SBOMs and data for application security/supply chain |
| Data model | Document, package, file, relationship, license | Metadata, component, service, dependency, vulnerability |
| Exchange | Multiple serializations per standard version | JSON/XML and other schema-supported formats |
| Ecosystem | Compliance, licensing, and supply chain tooling | Security scanners, dependency analysis, and SBOM tooling |

There is no single format that fits every organization. Choose based on customer, regulator, repository, scanner, and internal workflow requirements. If both are needed, generate or convert formats, ensuring conversion does not drop critical fields.

### 3.4. Schema Version and Validation

An SBOM must specify its specification version. A newer generator can produce schemas unreadable by older scanners. Before releasing, you should:

1. define the accepted schema version;
2. pin the generator version;
3. validate the file using a compatible tool;
4. record generator name/version metadata;
5. check that component counts and dependency relationships are reasonable.

Do not merely check that a JSON/XML file exists. A syntactically valid file can still be missing necessary components or relationships.

## 4. Key Information Fields in an SBOM

A useful SBOM needs enough metadata to identify components and link them to the artifact.

| Field | Purpose | Example or Note |
|---|---|---|
| Name | Component name | `commons-lang3` |
| Version | Component version | `3.14.0` |
| Supplier | Vendor/supplier if known | Apache Software Foundation |
| Package URL | Ecosystem-specific package identifier | `pkg:maven/org.apache.commons/commons-lang3@3.14.0` |
| Hash | Identifies specific file contents | SHA-256 of the dependency artifact |
| License | Declared or concluded license | `Apache-2.0`, `MIT`, or `NOASSERTION` if unknown |
| External reference | Links to source, advisories, or docs | Repository URL, issue tracker |
| Relationship | Dependency relationship | `application DEPENDS_ON library` |
| Scope/context | Context in which component appears | `runtime`, `test`, `development`, `container` |
| Document metadata | Timestamp, serial/version, and generating tool | Generator name/version |

Not every component has all fields populated. When supplier or license is unknown, represent the unknown state according to format and workflow rules; do not guess.

### 4.1. Package URL (PURL)

PURL is a standardized way to identify packages across ecosystems. A PURL typically expresses type, namespace, name, version, and optional qualifiers.

Maven example:

~~~text
pkg:maven/org.apache.commons/commons-lang3@3.14.0
~~~

In this example:

- type is `maven`;
- namespace corresponds to `groupId`;
- name corresponds to `artifactId`;
- version is the package version.

PURL helps scanners match components across multiple data sources. It does not replace hashes: two files with identical coordinates/version can still have different contents if a repository allows artifact overwrites.

### 4.2. CPE and Other Identifiers

CPE is commonly used in vulnerability management systems to identify products/software by standardized names. Not every Java package has an accurate CPE. For Java libraries, PURL is usually helpful for identifying packages; scanners can map to CPEs or advisory identifiers where available.

Do not force every component into a guessed CPE. Incorrect identifiers can cause false positives or missed advisories.

### 4.3. Component Hashes

Hashes distinguish specific artifact contents. For dependency JARs, record SHA-256 when supported by the generator or workflow.

Name and version state what package was declared; a hash states the exact bytes of the file. When investigating repository artifact substitution, hashes are crucial for comparison.

## 5. Direct and Transitive Dependencies

An application typically declares a set of direct dependencies, which in turn pull in other libraries.

Example:

~~~text
inventory-service
└── catalog-client
    ├── jackson-databind
    │   ├── jackson-core
    │   └── jackson-annotations
    └── http-client
        └── commons-codec
~~~

In this diagram:

- `catalog-client` is a direct dependency of the application;
- `jackson-databind` and `http-client` are transitive dependencies via `catalog-client`;
- `jackson-core`, `jackson-annotations`, and `commons-codec` are deeper transitive dependencies.

A vulnerability can reside in a transitive dependency that the developer never declared directly. Therefore, reading only the POM or build script is not enough to build an inventory.

### 5.1. Dependency Graph Differs from the Declared List

The dependency graph reflects resolution results after the build tool applies:

- version constraints and dependency management;
- conflict resolution;
- exclusions;
- optional dependencies;
- dependency scopes/configurations;
- platforms/BOMs;
- repository metadata;
- variant/capability selection in Gradle.

Two projects declaring the exact same direct dependency can still resolve different dependency graphs due to versions, platforms, exclusions, or metadata.

### 5.2. Dependency Paths

To trace a package, you need to know through which branch it entered. Example:

~~~text
inventory-service
  -> catalog-client:2.3.0
      -> jackson-databind:2.17.2
          -> jackson-core:2.17.2
~~~

The path shows where a version needs upgrading. If `jackson-core` is a transitive dependency, the team can upgrade `catalog-client`, use a dependency constraint/BOM, or exclude and declare a compatible version if overriding is supported.

Do not arbitrarily bump a transitive dependency if the parent library expects a different API. Test compatibility after changing the graph.

## 6. Maven: Inspecting the Dependency Graph for Traceability

Maven Dependency Plugin provides the `dependency:tree` goal to display the graph.

~~~bash
./mvnw dependency:tree
~~~

You can inspect more detail, including nodes omitted due to conflicts:

~~~bash
./mvnw dependency:tree -Dverbose
~~~

To focus on runtime dependencies:

~~~bash
./mvnw dependency:tree -Dscope=runtime
~~~

To filter for a specific artifact:

~~~bash
./mvnw dependency:tree -Dincludes=org.apache.commons:commons-lang3
~~~

Filter parameters depend on the Maven Dependency Plugin version. If a component does not appear, check scope and filter settings before concluding it is absent from the product.

### 6.1. Inspecting the Effective POM

The actual POM may be influenced by a parent POM, profiles, and `dependencyManagement`. Use effective POM to view the merged Maven configuration:

~~~bash
./mvnw help:effective-pom
~~~

The effective POM helps trace inherited versions, plugins, and configurations. It is not an SBOM and does not tell you exactly which files were packaged.

### 6.2. Understanding Maven Scopes

| Scope | General Meaning | Typically in Runtime App? |
|---|---|---|
| `compile` | Dependency used at compile time and generally present on runtime classpath | Yes |
| `runtime` | Needed at runtime, not necessarily needed to compile | Yes |
| `provided` | Provided by the environment/container | Usually not packaged |
| `test` | Used solely for compiling/running tests | No |
| `system` | Taken from a declared local path | Depends on packaging; avoid ad-hoc use |
| `import` | Imports dependency management from a POM/BOM in `dependencyManagement` | Not a runtime component merely by being imported |

Scope affects resolution and classpaths. A runtime product SBOM should focus on dependencies distributed with or required by the runtime environment, while separate SBOMs can be created for test/development if needed.

### 6.3. Optional Dependencies and Exclusions

Optional dependencies in Maven are not pulled in transitively by consumers as required dependencies normally are. Exclusions remove a transitive dependency branch from the project's graph.

When generating an SBOM, understand whether the generator includes optional, test, or excluded dependencies in the manifest. Do not lump every dependency declared in the POM into a single runtime list.

## 7. Gradle: Inspecting the Dependency Graph for Traceability

Gradle uses configurations to model different classpaths. For a Java application, inspect the runtime classpath:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Compile classpath:

~~~bash
./gradlew dependencies --configuration compileClasspath
~~~

Test runtime:

~~~bash
./gradlew dependencies --configuration testRuntimeClasspath
~~~

### 7.1. `dependencyInsight`

When you need to know where a package came from or why a version was chosen:

~~~bash
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
~~~

This command shows:

- dependency paths;
- requested vs. selected versions;
- conflict resolution or constraint reasons;
- which dependency brought the component into the configuration.

This is a key tool when remediating vulnerabilities in transitive dependencies.

### 7.2. Understanding Gradle Configurations

| Configuration | Common Meaning | Typically in Runtime Application? |
|---|---|---|
| `api` | Dependency exposed through the library's public API | May be resolved by consumers |
| `implementation` | Dependency used internally by implementation | In runtime of app/library per graph |
| `compileOnly` | Needed at compile time but supplied by another environment | Usually no |
| `runtimeOnly` | Needed only at runtime | Yes |
| `testImplementation` | Dependency for test compilation/runtime | No |
| `testRuntimeOnly` | Used only when running tests | No |

Exact semantics depend on plugins and project types. When generating an SBOM, choose the configuration matching the product being described, such as `runtimeClasspath` for a JVM application, rather than indiscriminately including every configuration.

### 7.3. Platforms and Version Constraints

Gradle platforms/BOMs and constraints affect selected versions. When a package resolves to an unexpected version, inspect `dependencyInsight` and imported platforms.

Dependency locking keeps resolution stable across builds. However, a lockfile does not verify that downloaded JAR contents are authentic; dependency verification or hashes/provenance provide content evidence.

## 8. The Dependency Graph Is Not Necessarily the Final Artifact Inventory

An important distinction in SBOMs is separating resolved dependencies from components actually present in the distributed product.

Examples:

- test dependencies exist in `testRuntimeClasspath` but are not packaged in the application;
- the Servlet API has `provided` scope and is supplied by the container;
- an executable JAR may embed dependencies in a custom layout;
- an uber JAR may unpack and merge classes from multiple JARs;
- a container image adds a JRE, OS packages, shell utilities, and native libraries;
- a script distribution may place multiple JARs in a `lib` directory.

An SBOM generated from the dependency graph describes components resolved for that configuration. An SBOM generated by scanning the archive/image sees components actually packaged. Depending on the product, one or both views may be needed.

### 8.1. Thin JAR

A thin JAR typically holds only the project's classes/resources. Dependencies are resolved separately via Maven/Gradle metadata or runtime classpath. For libraries, the SBOM can describe the artifact itself and its published dependency graph.

### 8.2. Fat JAR and Uber JAR

A fat JAR can nest dependencies in a custom layout; an uber JAR can merge classes/resources from dependencies. Reading only the project's POM may cause scanners to miss embedded contents if metadata is absent or the packaging layout is unsupported.

Check whether your SBOM generator recognizes nested JARs or shaded components. If necessary, scan the final artifact with an archive analysis tool.

### 8.3. WAR

A WAR can contain application classes/resources and dependencies under `WEB-INF/lib`. APIs supplied by the application server may not be packaged. The SBOM should clarify the artifact scope and runtime components assumed from the environment.

### 8.4. Container Image

A JAR's SBOM does not fully describe a container image. An image can contain:

- JRE or JDK;
- OS packages;
- native libraries;
- shells and system utilities;
- application JARs and dependencies;
- agents or sidecar binaries copied into the image.

If the product is released as an image, maintain an inventory bound to the image digest. You can generate one SBOM for the JAR and another for the image, or a combined inventory if tooling supports it.

## 9. Generating an SBOM in Maven

A common approach is using the CycloneDX Maven Plugin to generate a BOM from the project dependency model.

You can invoke the `makeBom` goal with a plugin version pinned per project policy:

~~~bash
./mvnw org.cyclonedx:cyclonedx-maven-plugin:VERSION:makeBom
~~~

Replace `VERSION` with a specific plugin version that has been vetted and locked in release configuration. Do not use floating versions in reproducible release pipelines.

For multi-module Maven builds, the plugin provides an aggregate goal to build a combined BOM for the reactor:

~~~bash
./mvnw org.cyclonedx:cyclonedx-maven-plugin:VERSION:makeAggregateBom
~~~

Goal names and output configuration depend on the plugin version. Check documentation for the pinned version, verify the output path, schema version, and scopes/configurations included in the BOM.

### 9.1. Binding the Plugin to the Lifecycle

You can configure the plugin in the POM to generate an SBOM during a phase such as `verify` or `package`, depending on pipeline needs. Ensure:

- the plugin version is pinned;
- output is written to an easily collected path;
- module aggregation matches project structure;
- dependency scopes are appropriate;
- the SBOM is generated after the dependency model is finalized;
- reports are uploaded even if a later scan step fails.

Do not merely add the plugin and assume the BOM covers everything inside a fat JAR, WAR, or container image.

### 9.2. Multi-Module Maven

A reactor might look like:

~~~text
platform-parent
├── common-library
├── catalog-client
└── inventory-service
~~~

An aggregate SBOM provides a view of all modules in a build. However, distinguish between:

- per-module BOMs;
- the reactor's aggregate BOM;
- the SBOM of the final service artifact;
- the SBOM of a distribution or container image.

An aggregate BOM can include components from modules not included in a specific deployable product. Choose the BOM matching the inventory target.

## 10. Generating an SBOM in Gradle

You can use the CycloneDX plugin for Gradle to generate a BOM from the dependency model.

Example plugin declaration with a pinned version:

~~~kotlin
plugins {
    java
    id("org.cyclonedx.bom") version "PINNED_VERSION"
}
~~~

Run the task provided by the plugin, commonly named `cyclonedxBom`:

~~~bash
./gradlew cyclonedxBom
~~~

Task names, configurations, output paths, and options depend on the plugin version. Consult documentation for the exact version used, select configurations matching runtime/deployment, and inspect the schema/output after generation.

### 10.1. Choosing the Right Configuration

A Java application may have `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`, and custom configurations. If the goal is an SBOM for the runtime application, select the runtime graph or equivalent configuration.

If an inventory for test tooling is needed, generate a separate SBOM for the test scope. Never merge all configurations into one file and treat every component as deployed.

### 10.2. Multi-Project Gradle

For multi-project builds, define whether the SBOM describes:

- a subproject;
- the entire build;
- an application distribution;
- a specific image.

A build-wide BOM is useful for dependency governance, but can include components absent from an individual final application. A per-artifact SBOM lets operations teams identify the exact running binary.

## 11. Condensed SBOM Structure Example

The example below illustrates basic CycloneDX JSON fields. This is simplified data for explanation, not a complete production-ready file:

~~~json
{
  "bomFormat": "CycloneDX",
  "specVersion": "1.x",
  "version": 1,
  "metadata": {
    "component": {
      "type": "application",
      "name": "inventory-service",
      "version": "1.4.0"
    }
  },
  "components": [
    {
      "type": "library",
      "name": "commons-lang3",
      "version": "3.14.0",
      "purl": "pkg:maven/org.apache.commons/commons-lang3@3.14.0",
      "licenses": [
        {
          "license": {
            "id": "Apache-2.0"
          }
        }
      ]
    }
  ],
  "dependencies": [
    {
      "ref": "application-ref",
      "dependsOn": ["commons-lang3-ref"]
    }
  ]
}
~~~

References in this example are illustrative; a real BOM requires valid refs, serial/version, complete metadata, and compliance with the chosen spec version's schema.

### 11.1. Dependency Relationships

The component list states which packages appear. Dependency relationships state which package depends on which. These relationships trace how a component entered the product.

If a generator omits the dependency graph or generates an incomplete one, the SBOM can still serve as an inventory, but path traceability is limited.

### 11.2. Component Metadata and Unknown Data

If a license is unknown, represent the unknown state per the chosen format rather than guessing based on the library name. If an internal component has no public PURL, use an internal identifier or appropriate external reference.

## 12. Binding the SBOM to the Exact Artifact

A file named `bom.json` is not enough to prove which artifact it describes. The SBOM must be bound to the specific product by name/version and ideally the artifact's digest.

Release example:

~~~text
inventory-service-1.4.0.jar
SHA-256: 9a...e2

inventory-service-1.4.0.cdx.json
Subject: inventory-service-1.4.0.jar
Subject digest: 9a...e2
~~~

The digest here is illustrative. In a real workflow, compute the digest from the exact published or deployed file.

### 12.1. Source-Revision SBOM vs. Binary SBOM

An SBOM can be generated from the source/dependency model before packaging or by analyzing the binary after packaging. These answer different questions:

- source/build SBOM: dependency graph resolved by the build tool;
- artifact SBOM: components identified inside the distributed file;
- image SBOM: components in a container image, including OS/runtime layers.

Document the scope and subject clearly. Never call a source project SBOM a complete SBOM for a container image.

### 12.2. When the Artifact Changes, the SBOM Must Be Updated Too

If an artifact changes due to a dependency upgrade, rebuild with different inputs, or packaging change, regenerate the SBOM and bind it to the new digest. Never reuse an old SBOM simply because the product name/version stayed the same.

Release versions should be immutable. If the same version is overwritten with new content, matching SBOMs to binaries becomes unreliable.

### 12.3. Storing the SBOM Alongside the Artifact

A release package might contain:

~~~text
release/
├── inventory-service-1.4.0.jar
├── inventory-service-1.4.0.cdx.json
├── inventory-service-1.4.0.spdx.json
├── SHA256SUMS
└── provenance.json
~~~

SBOMs can be stored in an artifact repository, registry, or dedicated supply chain system. What matters is that consumers can retrieve the SBOM by version/digest and verify it belongs to the artifact in use.

## 13. Tracing Dependencies from Source to Production

Dependency traceability is the ability to connect these steps:

~~~text
Source commit
   |
   v
Build configuration and dependency constraints
   |
   v
Resolved dependency graph
   |
   v
Packaged artifact
   |
   v
SBOM + artifact digest + build provenance
   |
   v
Artifact repository / container registry
   |
   v
Deployment record
~~~

When an advisory appears, the team can trace back from the component in the SBOM to the artifact, release, deployment, and source revision.

### 13.1. Identifiers to Record

A useful traceability record can include:

- repository and commit SHA;
- project/module and version;
- dependency coordinates;
- resolved version;
- PURL or component identifier;
- direct/transitive relationship;
- source repository;
- dependency hash when available;
- build tool, JDK, and plugin versions;
- artifact digest;
- SBOM serial/version and digest;
- build run ID;
- deployment environment and release ID.

Not every field must be embedded inside the SBOM itself. Some can live in provenance, build metadata, or release records, provided stable links connect them.

### 13.2. From Component to Dependency Path

Suppose a scanner detects an advisory on a version of an XML library. Workflow:

1. Find the PURL or package coordinates in the SBOM.
2. Identify the artifact subject and digest.
3. Inspect the dependency graph to trace the path from the application to the package.
4. Identify the module declaring the direct dependency or pulling in the transitive one.
5. Check which version constraint/BOM/lockfile determined the version.
6. Identify which releases and deployments hold that digest.
7. Choose an upgrade or mitigation.
8. Build a new artifact, generate a new SBOM, and verify the digest.
9. Release/deploy the fix per workflow.

With the dependency path, the team knows whether to upgrade a parent library or apply a controlled transitive override.

## 14. Dependency Locking and Verification Complement SBOMs

An SBOM tells you which components were identified in the product. Dependency locking and verification explain which components the build selected and downloaded.

### 14.1. Gradle Dependency Locking

Gradle dependency locking records resolved versions for locked configurations:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Create or update lock state per project workflow:

~~~bash
./gradlew dependencies --write-locks
~~~

Lockfiles keep subsequent builds on the locked graph within configured scope. When the dependency graph changes intentionally, review the lockfile as part of the source change.

### 14.2. Gradle Dependency Verification

Gradle dependency verification checks checksums or signatures of downloaded artifacts against repository-managed verification metadata.

The two mechanisms complement each other:

- locking controls which version is selected;
- verification checks downloaded artifact contents.

The SBOM then describes the resolved or detected components in the product. These three artifacts answer different questions and do not replace one another.

### 14.3. Maven Dependency Management

Maven manages versions via `dependencyManagement`, parent POMs, and BOMs. Pin dependency/plugin versions and avoid version ranges or mutable snapshots in release builds when reproducibility is a goal.

Maven local repositories and remote repository metadata affect resolution. Release repositories should enforce version immutability and retain retrievable artifacts.

### 14.4. Hashes and Repository Origins

If an SBOM or build record captures dependency hashes, teams can compare downloaded contents against artifacts in the repository. When origin traceability is needed, record the repository/mirror or dependency provenance when provided by the system.

A PURL does not reveal which repository a file came from. Maven coordinates do not by themselves prove a file was not substituted. Hashes and origin metadata fill that gap.

## 15. SBOMs in Vulnerability Scanning Workflows

An SBOM can be fed into a scanner to check against vulnerability databases/advisory feeds.

Typical workflow:

1. generate an SBOM for the artifact;
2. validate schema and subject;
3. submit the SBOM to the scanner;
4. match packages/versions against advisories;
5. evaluate severity and impact conditions;
6. determine dependency paths and deployment scope;
7. create tickets or remediation plans;
8. update dependencies and build a new artifact;
9. generate a new SBOM, re-scan, and save results.

### 15.1. A CVE Does Not Automatically Mean the Application Is Exploitable

A component having a CVE does not guarantee every application containing it is exploitable. Check:

- affected version range;
- whether code paths invoke the buggy functionality;
- whether configuration enables the dangerous condition;
- whether the component is present in the runtime artifact;
- whether patches or mitigations are applied;
- whether the advisory accurately matches the package ecosystem/version in use.

Do not dismiss a CVE just because the dependency is transitive or not called directly by your code. Conversely, do not conclude an application is exploitable solely because a package name appears in the SBOM.

### 15.2. VEX

Vulnerability Exploitability eXchange (VEX) is a format for communicating the impact/exploitability status of a vulnerability for a specific product or component.

VEX can clarify that a vulnerability is:

- affected;
- not affected in the evaluated configuration/product;
- under investigation;
- fixed.

A VEX conclusion requires clear evidence and scope. If a "not affected" claim relies on a code path not being called, preserve that analysis for re-evaluation when the product changes.

### 15.3. Advisory Databases Change Over Time

The artifact stays unchanged, yet scan results can change as vulnerability databases are updated. Therefore:

- scan at build/release time;
- periodically re-scan SBOMs of actively deployed releases;
- record the scan date and scanner database version;
- link findings to the artifact digest;
- never treat an old scan result as a guarantee for the present.

## 16. License Compliance from SBOMs

Dependencies can carry different licenses and distribution obligations. SBOMs support license inventory, though license metadata may be incomplete or require manual verification.

A license workflow can:

1. collect license metadata from packages and sources;
2. normalize SPDX license identifiers/expressions when grounded in evidence;
3. detect components missing licenses;
4. apply allow/deny/review policies;
5. check attribution/notice obligations;
6. bundle required license texts and notices;
7. store review decisions alongside the release.

Do not infer licenses solely from artifact names or publishers. When metadata conflicts, inspect `LICENSE`/`NOTICE` files and the component's official source.

### 16.1. License Expressions

A component can offer multiple license choices or combined conditions. SPDX license expressions represent relationships like `AND`/`OR` when source metadata supports them.

Illustrative example:

~~~text
MIT OR Apache-2.0
~~~

This expression indicates a choice per the package's terms. Actual application should be reviewed by compliance teams; do not treat every `OR` expression as automatically picking the most convenient license without reading the terms.

### 16.2. SBOMs Do Not Replace `NOTICE`/`LICENSE` Files

An SBOM can record license identifiers and references. At distribution time, a project may still need to bundle `LICENSE`, `NOTICE`, attributions, or source offers per component obligations. Keep required distribution documents inside the artifact/distribution.

## 17. Build Provenance, Attestations, and Signatures

An SBOM describes components. Provenance describes the artifact creation process.

### 17.1. Provenance

Build provenance can record:

- source repository and revision;
- builder identity;
- build workflow/run;
- build parameters;
- toolchain and dependency context;
- artifact subject digest;
- build timestamp and environment.

This information answers: from which commit, by which builder, and in which workflow was the binary built?

### 17.2. Attestation

An attestation is a structured statement bound to a subject that can be signed/authenticated. An attestation can carry an SBOM or a provenance predicate.

The critical link is the subject digest: consumers verify the statement applies to the exact file/image they downloaded.

### 17.3. Digital Signatures

Digital signatures verify that a statement or artifact was signed by the corresponding key and has not been altered since signing. Consumers need a way to determine which public keys or identities are trusted.

A signature does not by itself prove the build process was safe. It proves integrity and association with the signer under a trust policy.

### 17.4. SLSA

SLSA is a framework providing guidance to strengthen software supply chain security, in which provenance and build platform trustworthiness are core components.

SLSA provenance helps describe the source, builder, and how an artifact was produced. SBOM and provenance complement each other:

- SBOM: what components are in the product?
- Provenance: where and by what process was the product built?
- Attestation/signature: how is that evidence bound to the artifact and authenticated?

Do not claim a SLSA level merely because a provenance file was generated. Assurance levels also depend on builder isolation, pipeline integrity, and other framework requirements.

## 18. Generating and Storing SBOMs in CI

A Java pipeline can be organized as:

~~~text
Checkout source
      |
      v
Resolve dependencies and build
      |
      v
Run tests
      |
      v
Package artifact
      |
      +----> Generate SBOM
      |          |
      |          v
      |       Validate SBOM
      |          |
      |          v
      |       Scan vulnerabilities/licenses
      |
      v
Calculate artifact digest
      |
      v
Attach SBOM and provenance to digest
      |
      v
Publish immutable artifact and metadata
~~~

Exact ordering depends on the generator. If the SBOM is generated before packaging, document which dependency graph it represents. If generated by scanning the artifact after packaging, bind it to that file's digest.

### 18.1. Keep the SBOM Even When Scans Fail

Even if a scanner or policy gate fails, the pipeline should normally archive the SBOM and test reports for investigation. Report upload conditions should allow running after scan/test failures, while release publishing remains blocked per policy.

### 18.2. Separate Generation, Validation, Scanning, and Publishing

Different steps have distinct responsibilities:

- generate builds the inventory;
- validate checks schema and required fields;
- scan checks vulnerabilities/licenses;
- policy gate decides whether release is permitted;
- publish stores artifacts and metadata;
- sign/attest attaches authentication evidence.

Separating steps helps pinpoint whether failures stem from the generator, schema, scanner, policy, or repository.

### 18.3. Example Commands for Inspecting Dependencies and Generating a BOM

Maven:

~~~bash
./mvnw dependency:tree -Dverbose
./mvnw org.cyclonedx:cyclonedx-maven-plugin:VERSION:makeBom
~~~

Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew cyclonedxBom
~~~

In Maven, replace `VERSION` with the pinned CycloneDX plugin version. In Gradle, the task requires the CycloneDX plugin to be declared and properly configured. Afterward, verify the exact output file, schema version, and dependency scope.

## 19. Policy Gates for SBOMs

An organization can establish policies deciding which artifacts may be released.

Example policies:

| Condition | Possible Action |
|---|---|
| Invalid SBOM or missing subject | Block publish |
| Component missing version/identifier | Require review or enrich metadata |
| Critical vulnerability with confirmed impact | Block release or require approved exception |
| High vulnerability with mitigation | Review per SLA and policy |
| Prohibited license | Block or require replacement |
| Unknown license | Require compliance review |
| Dependency from unpermitted repository | Block or investigate origin |
| SBOM digest does not match artifact | Block publish |

Severity alone is only one signal. Policies should weigh exploitability, runtime presence, exposure, mitigations, and remediation timelines.

### 19.1. Exceptions Must Have Time Limits

When temporarily accepting a finding:

- specify the component and version;
- record the advisory/finding ID;
- state the rationale and evidence;
- identify affected artifacts/releases;
- assign an owner;
- set a review expiration date;
- define mitigations or an upgrade plan.

Avoid indefinite suppressions because they blind scanners as the product or threat landscape evolves.

### 19.2. SBOM Policy Does Not Replace Engineering Review

A finding may require developers to inspect dependency paths and regression tests. A license issue may require compliance experts. Policy gates should route findings to the right owners rather than drawing automated legal or technical conclusions from incomplete data.

## 20. Comparing SBOMs Across Releases

SBOM diffs detect added, upgraded, removed, or license/hash-changed components.

Example:

~~~text
Release 1.4.0
  jackson-databind 2.17.1
  commons-lang3 3.13.0

Release 1.4.1
  jackson-databind 2.17.2
  commons-lang3 3.14.0
  snakeyaml 2.2
~~~

The diff shows:

- `jackson-databind` was upgraded;
- `commons-lang3` was upgraded;
- `snakeyaml` was newly added.

The team can check whether these changes were intentional, which dependency brought in the new package, and its license/vulnerability status.

### 20.1. Monitoring Dependency Drift

Dependency drift happens when the graph changes over time due to dynamic versions, snapshots, repository metadata, or BOM updates. Comparing SBOMs across builds detects unexpected drift.

Release builds should use immutable versions and appropriate locking/verification to avoid silent graph shifts.

### 20.2. Tracking Deployed Releases

Do not compare only the latest release. Know which digest runs in each environment. An older release may still be deployed even though the repository has newer versions.

Linking SBOMs to deployment records answers which products currently contain an affected component.

## 21. SBOM Quality and Limitations

An SBOM can be incomplete or inaccurate due to:

- generators reading only the dependency graph without scanning the artifact;
- shaded/relocated dependencies or nested JARs not being recognized;
- internal components lacking standard metadata;
- incomplete license fields;
- runtime dependencies supplied by the server and absent from the package;
- images containing OS packages unknown to the application SBOM;
- outdated generator or schema versions;
- inaccurate package repository metadata;
- binary files lacking identifying package metadata.

### 21.1. Checking Completeness

Verify:

- root project name/version are accurate;
- direct and transitive dependencies are recorded;
- component count aligns reasonably with the dependency graph;
- test scope is not mixed into runtime scope;
- embedded packages are detected;
- internal components have identifiers;
- whether license/hash fields are missing;
- dependency relationships make sense;
- the SBOM is bound to the exact artifact digest.

Do not enforce mechanical component count thresholds across all projects. A small project can have few components; what matters is consistency with the dependency graph and actual product.

### 21.2. False Positives and False Negatives

False positives occur when a scanner maps a package or version to an inapplicable advisory. False negatives occur when components are missed or unidentified.

To reduce discrepancies:

- use clear package identifiers like PURL;
- retain versions and hashes where available;
- inspect source metadata;
- reconcile the dependency graph against the archive;
- keep scanners/advisory databases up to date;
- review critical findings with technical evidence.

### 21.3. SBOMs Do Not Self-Update

An SBOM is a snapshot at creation time. When new advisories emerge, the SBOM file itself does not change. Scanners can re-evaluate the same SBOM against updated data, whereas if the artifact changes, a new SBOM must be generated.

## 22. Protecting Integrity and Access Rights

An SBOM can reveal:

- internal libraries;
- framework versions;
- module structure;
- unreleased dependencies;
- vulnerable components;
- repository or supplier details.

Not every SBOM is confidential, but define its audience and distribution policy.

Measures:

- publish SBOMs only where appropriate per product policy;
- control access to internal SBOMs;
- avoid embedding credentials/tokens or sensitive environment details;
- store files alongside artifacts in a repository with an audit trail;
- sign or attest metadata when source verification is needed;
- use digests to detect modifications;
- retain release/SBOM history for incident response.

SBOMs must not contain secrets. If a generator puts machine paths, usernames, or sensitive build details in metadata, configure or filter them per policy before distribution.

## 23. Example: Tracing a Vulnerability in a Transitive Dependency

Suppose a scanner reports a vulnerability in a version of an HTTP library. Investigation workflow:

**Step 1 — Identify the component.** Retrieve the PURL, version, and hash from the SBOM. Confirm the package ecosystem and version.

**Step 2 — Identify the artifact.** Find the artifact subject and SHA-256 described by the SBOM. Check which releases and deployments use this digest.

**Step 3 — Find the dependency path.** Use Maven `dependency:tree` or Gradle `dependencyInsight` to see which parent library pulls in the package.

**Step 4 — Determine the scope.** Check whether the component is in the runtime artifact, test-only graph, or supplied by the container/runtime.

**Step 5 — Read the advisory.** Check affected version ranges, impact conditions, severity, and patches.

**Step 6 — Choose remediation.** Upgrade the parent dependency, update a BOM/constraint, remove an unnecessary dependency, or apply a controlled mitigation.

**Step 7 — Test.** Run relevant unit/integration tests to verify the change does not break APIs or behavior.

**Step 8 — Build a new artifact.** Build with the new version, generate a new SBOM, and compute a new digest.

**Step 9 — Scan and publish.** Verify the finding is resolved, store provenance/attestation, and publish the artifact.

**Step 10 — Track deployment.** Confirm environments move to the new digest; never assume publishing a fix means every deployment has updated.

## 24. SBOM Implementation Roadmap for Java Teams

A practical roadmap:

1. **Choose scope:** module, runtime application, distribution, WAR, or container image.
2. **Choose format:** SPDX or CycloneDX based on consuming systems.
3. **Choose generator:** pin version and confirm support for Maven/Gradle configurations.
4. **Define dependency scopes:** runtime, compile, test, or image packages.
5. **Generate dependency graph:** save resolution output for investigation.
6. **Generate SBOM:** produce the file in an accepted schema version.
7. **Validate:** verify structure, metadata, components, and relationships.
8. **Reconcile with artifact:** verify embedded packages and subject digest.
9. **Scan:** vulnerabilities, licenses, and policies.
10. **Triage:** classify findings, dependency paths, and exploitability.
11. **Store metadata:** SBOM, checksums, provenance, build ID, and source revision.
12. **Sign/attest:** attach authentication evidence when required by workflow.
13. **Publish:** store artifact and SBOM with immutable version/digest.
14. **Rescan:** re-evaluate active releases when advisory databases update.
15. **Track deployments:** know which environment runs which digest.

You do not need to deploy every tool at once. Start with the dependency graph and runtime SBOM, then layer on validation, scanning, provenance, signing, and deployment inventory.

## 25. Practice Exercises

### Exercise 1 — Inspect a Maven Dependency Graph

In a Maven project, run:

~~~bash
./mvnw dependency:tree -Dverbose
~~~

Pick a transitive dependency and record the path from the project root to the component. Note which version was selected and whether any version was omitted due to conflicts.

### Exercise 2 — Inspect a Gradle Dependency Graph

Run:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
~~~

Record the dependency path and why the version was selected. Compare `runtimeClasspath` with `testRuntimeClasspath`.

### Exercise 3 — Generate a CycloneDX SBOM

Add the CycloneDX plugin with a pinned version to a Maven or Gradle project. Run the goal/task to create a BOM, identify the output file, schema version, and dependency scope. Validate the file with a compatible tool.

### Exercise 4 — Compare the Dependency Graph Against the Archive

Build a JAR or WAR. List the archive contents and compare them with the dependency graph. Identify which dependencies are packaged and which are test-only or container-provided.

### Exercise 5 — Identify a Component Using PURL

Pick a Maven dependency and write its PURL for the Maven ecosystem. Identify `groupId`, `artifactId`, and `version`. Find the hash of the local JAR file if present and record it alongside the coordinates.

### Exercise 6 — Diff SBOMs Between Two Releases

Generate two SBOMs from two different project versions. Find added, removed, upgraded, or license-metadata-changed components. Explain which changes were intentional.

### Exercise 7 — Build a Release Record

Create a record linking source commit, artifact name/version, SHA-256, SBOM file, generator version, and build run ID. Verify that starting from the digest leads to the exact SBOM and source revision.

### Exercise 8 — Triage an Advisory

Pick a public advisory in a test environment. Locate the package/version in the SBOM, trace the dependency path, identify scope, and document an upgrade plan. After updating the dependency, regenerate the SBOM and compare.

### Exercise 9 — Distinguish SBOM from Provenance

Write two separate records: an SBOM listing components, and a provenance record describing source/builder/build parameters. Bind both to the same artifact digest and explain what each record proves.

### Exercise 10 — Define a Policy Gate

Define policies for invalid SBOMs, critical vulnerabilities, unknown licenses, and components from unpermitted repositories. Specify which cases block release, which require review, and how time-bound exceptions are stored.

## 26. Self-Check Questions

1. What is an SBOM and what questions does it help answer?
2. How does an SBOM differ from a Maven BOM?
3. What goals do the SPDX and CycloneDX formats/standards serve?
4. How does PURL help identify packages?
5. Why are package URL and version insufficient to prove JAR contents?
6. How do direct dependencies differ from transitive dependencies?
7. How do Maven `dependency:tree` and Gradle `dependencyInsight` support traceability?
8. Why is an effective POM not an SBOM?
9. How do compile classpath, runtime classpath, and test classpath differ?
10. Why may a dependency graph not accurately reflect every component in a fat JAR or container image?
11. How does a JAR's SBOM differ in scope from a container image's SBOM?
12. How do you bind an SBOM to the exact artifact using a digest?
13. How do dependency locking and dependency verification complement an SBOM?
14. What distinct roles do an SBOM, vulnerability scan, and VEX play?
15. Why can advisory database updates change scan results even when the artifact has not changed?
16. How does an SBOM support license compliance without replacing `LICENSE`/`NOTICE` files?
17. What question does provenance answer differently from an SBOM?
18. What do attestations and signatures help verify?
19. Why is it necessary to rescan old releases that are still deployed?
20. How do you trace from a finding to the dependency path, artifact digest, and deployment?

An SBOM tells the team which components a product contains; the dependency graph explains through which paths they entered; digests link the inventory to a specific binary; and provenance describes how that binary was created. When this data is consistently generated, verified, and archived alongside releases, teams can investigate vulnerabilities, evaluate licenses, and determine impact scope without guessing from source dependency lists.
