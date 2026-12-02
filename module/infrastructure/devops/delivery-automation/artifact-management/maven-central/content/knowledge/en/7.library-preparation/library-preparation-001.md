# Determining Which Artifacts Are Suitable for Public Distribution

A JVM project can produce many files after building: JARs containing APIs, JARs containing implementations, BOMs, parent POMs, plugins, executable applications, test fixtures, documentation, and deployment packages. **Not every file produced by a build should become a public artifact on Maven Central.** Before publishing, you must determine which components have independent value for consumers, can be legally distributed, have stable identifiers, and carry sufficient metadata for build tools to use.

This lesson belongs to the **Library Preparation** chapter of the workflow for distributing JVM libraries via Maven Central. Choosing the right artifacts directly affects GAV coordinates, module boundaries, APIs, dependencies, POMs, versioning, signatures, and how users integrate the library with Maven or Gradle.

After this lesson, learners can:

- Distinguish library artifacts, BOMs, parent POMs, plugins, executable applications, and internal build files.
- Determine the appropriate unit of distribution in a multi-module project.
- Evaluate reusability, APIs, dependencies, distribution rights, security, metadata, and maintainability before publishing.
- Decide whether to release to Maven Central, use a private repository, or keep a component internal.
- Compile a list of artifacts to build and verify before executing a release.

## 1. A public artifact is a commitment to consumers

In Maven, an **artifact** is a file identified by coordinates in a repository. The most common form is GAV:

```text
groupId:artifactId:version
com.acme.platform:json-codec:1.2.0
```

An artifact is not merely a renamed JAR. Its coordinates and metadata tell build tools which component is being used, which version, and which dependencies are needed. An artifact released to Maven Central can be declared directly by many independent projects or pulled in via transitive dependencies.

Therefore, publishing publicly implies several commitments:

- People outside the organization can download the files and read the release metadata.
- Consumers can rely on the GAV to build applications without needing access to internal source repositories.
- Artifact names, public APIs, and compatibility rules must be maintained across versions.
- The contents of a published release must be treated as immutable; when fixes are needed, release a new version.
- The publisher must have the right to distribute the content, metadata, and accompanying components.

**Public distribution does not mean unrestricted usage rights.** Maven Central is a public repository for downloading components; rights to copy, modify, redistribute, and use commercially still depend on the licenses, contracts, and intellectual property rights applying to that artifact.

## 2. Identifying users and how they will integrate

Before choosing files to release, describe the expected consumers:

| Consumer | Need | Typically suitable artifact |
| --- | --- | --- |
| Another Java/Kotlin application | Call APIs and use library classes | Library JAR with a complete POM |
| Multiple applications in the same organization | Share a common set of dependency versions | POM-based BOM |
| Multiple subprojects following shared build conventions | Inherit shared Maven configuration | Parent POM |
| Projects needing to extend the build process | Add goals or build behaviors | Maven plugin; or Gradle plugin via an appropriate distribution channel |
| Operators running a tool | Execute a program via CLI or installation package | Application package, distribution ZIP, or container; publish as a Maven artifact only if there is a clear consumption case |
| Internal modules of the same application | Split code to organize source/build | Can stay internal; not necessary to publish every module |
| Testing teams or examples | Reuse fixtures, samples, test data | Usually kept in source/test or an internal repository |

Answer three questions before selecting artifacts:

1. **Who will depend on it?** An independent application, multiple teams in the organization, or only other modules in the same repository?
2. **How will they use it?** Import APIs, import a BOM, inherit a parent POM, run a plugin, or install an application?
3. **Can they use it without internal resources?** If it requires access to private source, internal config files, company servers, or secret credentials, the artifact is not ready for public distribution.

If there are no external consumers yet and no need to integrate via GAV, publishing every module can increase maintenance overhead without delivering value.

## 3. Distinguishing common artifact types

Maven can manage many types of artifacts. Choose the type based on how consumers need to use it, not on what files the build currently happens to output.

| Type | Contents and consumption | When suitable |
| --- | --- | --- |
| **Library JAR** | Bytecode, resources, and APIs that other applications place on compile/runtime classpath | Has reusable functionality and a sufficiently clear public interface |
| **API JAR** | Public types and contracts that implementations fulfill | When separating API contracts from implementations or when multiple implementations exist |
| **Implementation JAR** | Code implementing a specific API or capability | When users need to choose an implementation or the module has standalone value |
| **BOM** (`packaging=pom`) | Manages versions of a group of dependencies via `dependencyManagement` | When multiple projects need to align library versions |
| **Parent POM** (`packaging=pom`) | Provides build configuration and conventions for child POMs to inherit | When consuming projects genuinely use Maven inheritance |
| **Maven plugin** | Plugin providing goals/mojos for Maven lifecycle or workflows | When users need to integrate functionality into Maven builds |
| **Gradle plugin** | Plugin extending Gradle configuration or tasks | When there is a Gradle plugin use case; clearly define the distribution channel and plugin metadata |
| **Executable JAR / application package** | Program with an entry point to run | Usually needs an application distribution channel; use GAV only when consumers truly need to pull it as a dependency |
| **Sources JAR / Javadoc JAR** | Source code and API docs accompanying the main artifact | Supplementary components for reading code, IDE navigation, and API lookup |

### Library JAR

This is the natural choice when a project provides classes that other applications will call. For example, a JSON conversion library may publish:

```text
com.acme.platform:json-codec:1.2.0
```

Consumers declare the dependency and import the API:

```kotlin
dependencies {
    implementation("com.acme.platform:json-codec:1.2.0")
}
```

The artifact must contain the classes and resources needed for use; the POM must accurately describe dependencies so applications receive the required runtime components.

### BOM and parent POM

A BOM is not a library containing bytecode to import. It is a POM-packaged artifact, typically imported into `dependencyManagement` to manage versions:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>1.2.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Consuming projects can then declare dependencies managed by the BOM without repeating versions on each line. Only publish a BOM when the group of artifacts shares version relationships and has a genuine need for unified management.

A parent POM solves a different problem: inheriting Maven configuration such as properties, plugin management, and dependency management. Do not use a BOM in place of a parent POM or vice versa when actual needs differ.

### Plugins and executable applications

A Maven plugin is a build-time component, usually with `maven-plugin` packaging and corresponding metadata. Gradle plugins have their own plugin resolution mechanism and marker artifacts; choose the distribution channel users will configure to apply the plugin.

Executable applications are usually distributed via containers, installers, archives, or application release systems. Packaging one into a JAR and pushing it to Maven Central does not automatically make it a library suited for other applications to add to `implementation`. It should only be published as a Maven artifact if there is a clear need, such as a tool invoked as a dependency, an embedded API, or a package used in build pipelines.

## 4. Choosing artifact boundaries in a multi-module project

A repository may contain many modules, which does not mean every module needs a public GAV. Consider which modules are units that consumers can understand, download, upgrade, and support independently.

Example hypothetical project:

```text
json-platform/
├── json-api/
├── json-core/
├── json-jackson/
├── json-test-fixtures/
├── json-bom/
├── json-samples/
└── integration-tests/
```

These can be categorized as follows:

| Module | Initial decision | Reason |
| --- | --- | --- |
| `json-api` | Can publish | Stable API, valuable to implementers or alternative implementations |
| `json-core` | Publish if an independent consumption unit | Contains core logic and can declare public dependencies |
| `json-jackson` | Publish if users need a separate adapter | Jackson integration is an optional feature that can be upgraded independently |
| `json-test-fixtures` | Usually not published publicly | Contains fixtures for testing, not a general runtime API |
| `json-bom` | Publish if managing versions for released modules | Allows consumers to synchronize versions across the ecosystem |
| `json-samples` | Usually not published as a library | Examples for learning, demos, and manual testing |
| `integration-tests` | Do not publish | Contains test scenarios, environments, and test data |

This is only a starting plan. If `json-core` cannot be used standalone, has no public API, or is purely an implementation detail of `json-api`, it can be packaged with another artifact. If an adapter has its own API and users want to select it independently, splitting artifacts can make sense.

### Four principles for choosing boundaries

1. **Consumption independence:** Users can add the artifact and use it without cloning the repository or building other internal modules.
2. **Versioning independence:** The component has a reason to release or change versions independently; if modules always change together, a single combined artifact may be simpler.
3. **Clear API boundaries:** Distinguish supported APIs from internal packages, test classes, and implementation details.
4. **Complete dependency declarations:** The artifact must accurately describe direct and transitive dependencies; never rely on build order or JARs already sitting on a developer machine.

Module-level decision diagram:

```mermaid
flowchart TD
    A["A module/file is produced"] --> B{"Independent consumers exist?"}
    B -->|No| X["Keep internal or package with another module"]
    B -->|Yes| C{"Is it an API, library, BOM, parent, or plugin with clear purpose?"}
    C -->|No| Y["Choose another distribution channel or redesign"]
    C -->|Yes| D{"Public distribution rights and no confidential data?"}
    D -->|No| Z["Use a private repository or keep internal"]
    D -->|Yes| E{"Metadata, dependencies, build, and support ready?"}
    E -->|No| Q["Complete before releasing"]
    E -->|Yes| R["Add to release artifact list"]
```

## 5. Evaluating APIs and consumer experience

A public library needs an interface that people outside the organization can use without relying on internal details.

Example API:

```java
package com.acme.json;

public interface JsonCodec {
    String encode(Object value);

    <T> T decode(String json, Class<T> type);
}
```

A consumer needs to know:

- Which package names and public classes can be imported?
- How are parameters, return values, exceptions, and nullability specified?
- Is instantiation done via constructors, factories, dependency injection, or builders?
- Does the API depend on a specific framework or runtime version?
- Can implementations be swapped without modifying consumer code?
- Are error handling and data limits documented?

Do not let internal packages or implementation classes accidentally become part of the public contract. In Java, `public`, `protected`, package, and module visibility all contribute to the API surface. When evaluating APIs across versions, use binary/source compatibility checking tools suited to the ecosystem.

**The wider the public API, the higher the maintenance cost.** Before releasing, identify which types belong to the public API, which are merely implementation details, and deprecation rules when changes are needed.

### Testing independent usability

Create a trial consumer project, declare the exact GAV, and use only the intended public repositories. Verify:

1. Does the dependency resolve?
2. Does code import and compile?
3. Do required features run at runtime?
4. Are transitive dependencies fully declared?
5. Do users need any unpublished environment variables, config files, or internal services?

If the consumer only runs when the library project has already been built locally in the same workspace, the artifact may be relying on internal settings or outputs not fully described by the POM.

## 6. Checking dependencies and distributability

A public artifact must not depend on a private JAR file that only exists on the development team's machines. Every dependency must be clearly described in metadata and have an accessible download source for consumers.

Check each dependency:

| Question | Implication for the artifact |
| --- | --- |
| Does the dependency exist in public repositories consumers use? | Consumers can resolve transitive dependencies |
| Does the dependency's license allow distribution as intended? | Avoids placing restricted components into a public package |
| Is the version compatible with the runtime and other dependencies? | Minimizes compile/runtime conflicts |
| Can it be marked `optional` or split into a separate adapter? | Reduces unnecessary dependencies for users |
| Is a separate dependency needed for compile, runtime, or test? | Avoids leaking test frameworks into consumer runtimes |
| Are there internal repositories or non-public URLs in the POM? | Users outside the organization may fail to download dependencies |

For example, a core library might not need to pull a web framework into every application. If web integration is optional, splitting the adapter into a separate artifact or designing an optional dependency reduces burden on consumers.

Avoid declaring private repositories in a library's POM when the goal is public distribution. Sonatype recommends publishing required components to Central rather than requiring consumers to configure extra repositories for an artifact's dependencies. If a dependency cannot be distributed publicly due to licensing or policy, consider keeping the dependent artifact on a private channel and clearly documenting the limitation; do not assume consumers have access.

## 7. Distribution rights, licenses, and intellectual property

This is a mandatory gate before publishing. Having source code in the organization's repository does not automatically mean the organization has the right to make all contents public.

Verify:

- **Project license:** does the license permit publishing and redistributing source/binaries as intended?
- **Authorship and contributions:** do code portions contributed by employees, contractors, partners, or the community have appropriate licensing grants?
- **Third-party code:** do copied, forked, shaded, or bundled libraries have compatible distribution terms?
- **Brand assets:** are third-party product names, logos, organization names, or trademarks used in the artifact and docs?
- **Patents and additional terms:** are there license or contract exceptions, attribution notices, or restrictions to address?
- **Contents in sources JAR:** do packaged source files contain code not authorized for publication?

Declaring a license in the POM is metadata for consumers, not a substitute for verifying distribution rights. You can reference the standard SPDX license list to record licenses consistently, but never assign an SPDX ID without confirming the exact applicable license and exceptions.

If distribution rights are unclear, do not publish the artifact yet. Ask the authorized legal/review team to verify rights, and choose a private repository when a component is authorized for internal use only.

## 8. Security and data: what must never enter a public artifact

JARs, POMs, source archives, Javadocs, ZIPs, and attached files can all be downloaded and archived long-term. Before publishing, inspect main contents as well as metadata and supplementary files.

Do not package:

- Tokens, API keys, passwords, private keys, private certificates, or CI/CD credentials.
- Config files containing internal endpoints, hostnames, service accounts, or production environment details.
- Customer data, personal data, logs, database dumps, or test data taken from live systems.
- Source code, docs, schemas, or binaries belonging to other projects not yet cleared for publication.
- Temporary build files, debug dumps, crash reports, personal IDE configs, and data unnecessary for consumers.

Some leaks may not appear in the main JAR yet still exist in `-sources.jar`, `-javadoc.jar`, distribution ZIPs, or the POM. Inspect all files slated for upload, not only `.jar` files.

You can run secret scanning, SCA, license checks, and vulnerability scans in the pipeline. Tool outputs are supporting evidence; you still need to define scan scope, handle false positives, and follow a remediation workflow for findings.

## 9. Choosing appropriate GAV, packaging, and version

Once you have confirmed the artifact has value and is authorized for release, assign stable identifiers:

```text
groupId    = com.acme.platform
artifactId = json-codec
version    = 1.2.0
packaging  = jar
```

- `groupId` belongs to a namespace the publisher is authorized to use.
- `artifactId` describes the specific component rather than relying on temporary build directory names.
- `version` represents the release and follows the project's versioning policy.
- `packaging` describes the primary artifact type; Maven defaults to `jar` if packaging is omitted.

Other cases:

```xml
<!-- BOM -->
<packaging>pom</packaging>

<!-- Maven plugin -->
<packaging>maven-plugin</packaging>
```

BOMs and parent POMs use `pom` packaging because their main content is metadata/configuration. They do not need a bytecode JAR like a regular library. Other packaging types must fit consumers and Maven's lifecycle.

### Version is part of the contract

A release on Central is treated as immutable. Do not reuse the same GAV to replace files after publishing. When bug fixes or API additions are needed, release a new version.

Semantic Versioning (`MAJOR.MINOR.PATCH`) is a helpful convention when a project has a public API:

- **MAJOR:** incompatible changes under the project's versioning contract.
- **MINOR:** backward-compatible feature additions.
- **PATCH:** backward-compatible bug fixes.

Not every project can apply SemVer mechanically; clearly define the guaranteed API surface and how changes are handled. For Maven Central, release versions do not end with `-SNAPSHOT`; snapshots belong in appropriate development repositories.

## 10. POM and accompanying files: preparing what is needed

The POM is crucial metadata for Maven and compatible tools to understand an artifact. At minimum, a published POM needs GAV and the project description fields required by Central. Illustrative example:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>json-codec</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <name>Acme JSON Codec</name>
    <description>JSON encoding and decoding library for the JVM.</description>
    <url>https://example.org/json-codec</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0</url>
        </license>
    </licenses>

    <developers>
        <developer>
            <name>Acme Platform Team</name>
            <organization>Acme</organization>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://example.org/acme/json-codec.git</connection>
        <url>https://example.org/acme/json-codec</url>
    </scm>
</project>
```

`example.org` details are placeholder data. Replace them with real project information and check that metadata does not reveal internal URLs or non-public details. If SCM is private, Sonatype documentation allows declaring non-publicly-accessible SCM information; that does not mean source code must be made open to the public.

For artifacts with non-`pom` packaging, current Central requirements include JARs containing sources and Javadoc corresponding to the main artifact. Under Sonatype's Requirements documentation, each deployed file requires `.md5` and `.sha1` checksums; `.sha256` and `.sha512` are additionally supported. Each deployed file also requires a corresponding GPG/PGP `.asc` signature. Signature files and checksum files do not need extra signatures/checksums under this same rule. Build configurations must generate the right files, sign the right files, and verify the bundle before upload. Review Sonatype's Requirements documentation at release time because requirements may be updated.

**Do not generate extra artifacts merely to inflate file counts.** Every classifier or archive must serve a purpose: sources for reading code, Javadoc for looking up APIs, test fixtures for supporting a defined consumption case. Review the entire bundle and remove duplicate or unnecessary files.

## 11. Evaluating maturity and maintainability

An artifact may compile yet still not be ready for external users. Evaluate these aspects:

| Aspect | Evaluation question | Signs of unreadiness |
| --- | --- | --- |
| Functional quality | Do tests cover critical behaviors and edge-case errors? | Build merely succeeds without reliable tests |
| API | Are names, types, exceptions, thread-safety, and behavior documented? | API changes arbitrarily, depends on internal classes |
| Compatibility | Are binary/source compatibility and supported runtimes checked? | Unknown whether upgrades will break consumers |
| Dependencies | Does the POM accurately declare compile/runtime dependencies and versions? | Works only with a local repository or implicit classpath |
| Documentation | Are installation guides, examples, and release notes available? | Users do not know how to initialize or handle errors |
| Maintenance | Is someone responsible for issues, CVEs, and releases? | No owner or support plan |
| Build | Is it reproducible from source/tag and a defined toolchain? | Relies on local files or undocumented manual steps |
| Provenance | Can the artifact be traced back to the corresponding source revision and release? | Unknown which commit built the JAR |

No single coverage percentage or user count guarantees a library is mature enough. Decisions should reflect risk tolerance and support commitments appropriate for the target audience.

If a library is still experimental, has a constantly changing API, or lacks maintainers, it can be kept in an internal repository or released through a controlled preview channel. Do not advertise an artifact as stable before the project defines what that means.

## 12. When to choose a private repository over Maven Central

Maven Central fits components an organization wants to distribute publicly to the community or customers under clear terms. Private repositories fit artifacts intended only for employees, partners, or access-controlled environments.

| Condition | More suitable channel |
| --- | --- |
| Library with shared value and clear public distribution rights | Maven Central |
| Commercial SDK issued only to contracted or credentialed customers | Private Maven repository or controlled distribution channel |
| Module containing proprietary algorithms, data, or confidential configs | Internal repository; audit before extracting any publicizable parts |
| Build plugin used inside internal systems | Private plugin repository or internal channel |
| Experimental artifacts, snapshots, unapproved builds | Private snapshot/CI repository |
| Third-party JAR whose license prohibits redistribution | Do not upload to Central; handle per license and legal policy |

An artifact can have both public and private editions if they are genuinely distinct products/variants with clear identifiers and distribution rights. Do not use the same GAV for different contents per environment; that breaks reproducibility and leaves consumers unsure which binary they are downloading.

## 13. Decision example for a hypothetical project

A payment platform team has a repository:

```text
payment-platform/
├── payment-api/
├── payment-core/
├── payment-spring-boot/
├── payment-admin-app/
├── payment-internal-config/
├── payment-test-fixtures/
└── payment-bom/
```

Initial assessment:

| Module | Decision | Conditions to verify |
| --- | --- | --- |
| `payment-api` | Public candidate | Stable API, does not expose internal data models, and publication rights approved |
| `payment-core` | Public candidate if independent | Complete transitive dependencies, contains no private keys or endpoints |
| `payment-spring-boot` | Public candidate | Compatible with supported Spring Boot versions, sensible optional dependencies |
| `payment-admin-app` | Do not publish as a default library | Distribute the application via container/installer and control operational configs |
| `payment-internal-config` | Keep private | May contain environment info, endpoints, and internal deployment rules |
| `payment-test-fixtures` | Keep in tests or private repository | Publish only if external integration testing needs exist and data is completely safe |
| `payment-bom` | Public candidate | Manage only actually released modules and versions tested together |

After deciding, the team can establish GAVs for the public artifacts, prepare POMs and supplementary files, run license/secret checks, and execute consumer tests before submitting the release to Central. Private modules continue to be distributed via the internal repository.

This is a design example, not advice that every payment project should open-source its code. Distribution rights and security must be verified against the organization's actual contents.

## 14. Decision checklist before including an artifact in a release

Check each item once evidence is available:

- [ ] Identified consumers and how they will integrate the artifact.
- [ ] The artifact is a purposeful unit: library, BOM, parent POM, plugin, or application package.
- [ ] Module boundaries do not unintentionally expose implementation/test/internal modules.
- [ ] GAV belongs to an authorized namespace and does not conflict with existing project artifacts.
- [ ] Version is a concrete release, not a snapshot; compatibility policy is defined.
- [ ] Public API and runtime behavior have documentation, tests, and support rules.
- [ ] POM accurately describes metadata and dependencies; consumers do not need unexpected private repositories.
- [ ] Licenses and intellectual property rights permit distributing every file in the bundle.
- [ ] JAR, sources, Javadoc, and auxiliary files contain no secrets, personal data, or unauthorized assets.
- [ ] Dependencies are vetted for origin, version, license, and security risks.
- [ ] An owner is assigned to maintain, handle issues, and release subsequent versions.
- [ ] Bundle is reviewed before upload; signatures/checksums and current Central requirements are met.
- [ ] An independent consumer project can download the exact GAV, compile, and run tests following instructions.

**Stop rule:** if distribution rights are unconfirmed, secrets/sensitive data are detected, or the artifact only works when relying on internal resources that cannot be made public, do not include that artifact in a public release yet.

## Official references

- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM metadata, coordinates, licenses, developers, SCM, sources/Javadoc, checksums, and signatures.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): bundle preparation and Maven release workflow integration.
- [Sonatype Central — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/): reviewing generated artifacts and removing unnecessary release files.
- [Apache Maven — Maven Artifacts](https://maven.apache.org/repositories/artifacts.html): artifact definitions and coordinates.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): packaging, dependencies, and POM structure.
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): basic POM metadata and structure.
- [SPDX — License List](https://spdx.org/licenses/): standard license identifiers and license expressions.
- [Sonatype Help — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): metadata, immutability, and security of components in Central.
