# Identifying Which Modules Are Public and Which Are Internal-Only

A multi-module Maven project may contain API libraries, implementations, adapters, BOMs, test fixtures, integration examples, and build-only modules. When publishing to Maven Central, not every module in the reactor should become a public artifact.

For example, the `order-platform` project has the modules `order-api`, `order-client`, `order-spring-adapter`, `internal-test-fixtures`, and `integration-tests`. The first three modules may be libraries that consumers need to declare by GAV. The latter two modules only support internal testing and development. If the pipeline runs `mvn deploy` across the entire reactor without a release boundary, the team might accidentally publish test fixtures, test code, or components without a user support contract.

This lesson belongs to the **Multi-module and BOMs** chapter, focusing on how to classify public/internal modules, determine the dependency set that consumers must be able to access, distinguish an aggregator from a parent POM and a BOM, and then configure the reactor and release pipeline to publish only intentionally supported coordinates.

## 1. Do not equate a module in the reactor with an artifact to publish

A Maven multi-module build typically has a root POM used to aggregate the modules. This POM may declare a `<modules>` list so Maven knows which projects belong to the same reactor:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>order-platform-build</artifactId>
    <version>2.1.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>order-api</module>
        <module>order-client</module>
        <module>order-spring-adapter</module>
        <module>internal-test-fixtures</module>
        <module>integration-tests</module>
    </modules>
</project>
~~~

`<modules>` means that the projects are aggregated into the reactor when building from the root POM. It **does not mean all modules must be published**.

Three relationships in Maven must be distinguished:

| Mechanism | Declaration | Effect | Does it automatically make the module public? |
|---|---|---|---|
| Aggregation | `<modules>` | Groups projects into a single reactor build | No |
| Inheritance | `<parent>` | Inherits properties, dependencyManagement, pluginManagement, and configuration | No, though the parent may need to be published so consumers can resolve the child POM |
| Dependency | `<dependencies>` | Declares required modules/artifacts | Can create a distribution requirement if the dependency is in a consumer-facing POM |

A module may participate in the reactor solely to run integration tests. That module still needs to be built when verifying the whole project, but it does not necessarily have a public GAV.

### 1.1. Aggregator POM and parent POM can be two separate roles

A POM that both has `<modules>` and is used by child modules in `<parent>` is playing both roles: aggregator and parent.

This approach is convenient for internal projects. However, if the published POM of `order-client` still references that parent, consumers must be able to resolve the parent POM when downloading the dependency. If the aggregator/parent is not published, public consumers may fail even though the main JAR already exists on Central.

There are two design directions:

- Publish the parent POM if public modules require consumers to inherit from it.
- Separate the internal build aggregator from the public parent POM, or generate a consumer-facing POM with the internal parent relationship removed using an appropriate mechanism and verify the resulting POM.

You should not simply see a root POM with `pom` packaging and conclude that it is a BOM or does not need to be published. You must check whether public POMs reference it.

## 2. Classify modules by user and support contract

Start by asking what need the module exists to solve, who needs it, and whether consumers need to download that artifact.

| Module group | Example | Common classification | Reason |
|---|---|---|---|
| Public API | `order-api` | Public | Consumers compile and integrate against published types/APIs |
| Public client/library | `order-client` | Public | Consumers declare a dependency to call the service |
| Public adapter | `order-spring-adapter` | Public if supported | Integrates with a specific framework, versioned and documented |
| Implementation module | `order-engine` | Depends on dependency contract | May be public if other modules or consumers need to download it |
| Internal test fixtures | `internal-test-fixtures` | Internal | Only shares helpers, mocks, and fixtures between test modules |
| Integration tests | `integration-tests` | Internal | Runs tests, not a runtime library |
| Example application | `samples` | Usually internal or separate repo | Demonstrates usage, usually does not need a public dependency GAV |
| Build tooling/conventions | Plugin or build-support module | Internal | Only participates in build configuration and execution |
| Aggregator POM | `order-platform-build` | Internal or public parent | Publish only if consumers need to inherit from it |
| BOM | `order-platform-bom` | Public if consumers use it | Manages versions for public artifacts |

The classification above is a starting point, not a rigid rule. A test-fixtures module may be published if the project proactively provides it to other consumer teams, with a clear API and compatibility policy. Conversely, a module named `api` should not necessarily be published if it is used only internally.

### 2.1. Criteria for deciding whether a module should be public

A module should be considered for publication if it has these characteristics:

- Has an identified group of consumers and an independent usage need.
- Has a stable GAV, versioning, and compatibility contract.
- Has appropriate POM, license, SCM, and metadata.
- Its runtime/compile dependencies can be resolved by consumers.
- Has commensurate tests, documentation, and support processes.
- The team is ready to maintain the module across subsequent releases.

A module should generally stay internal if it only serves builds, tests, fixtures, internal migrations, demos, or implementation details without a support commitment. Do not publish simply because the module produces a JAR after running package.

### 2.2. Record decisions in the release design

For each module, you should record at minimum:

| Attribute | Question to answer |
|---|---|
| GAV | By which coordinates is the module identified? |
| Audience | Who will declare this dependency? |
| Public API | Which APIs are committed to be supported? |
| Runtime dependencies | Which artifacts do consumers need to download? |
| Parent/BOM | Which parent or BOM does the POM depend on? |
| Release cadence | Same version as the platform or independent? |
| Publication owner | Which team reviews and is responsible for publishing? |
| Status | Public, internal, deprecated, or not ready? |

This table can be used as the team's release manifest. The goal is for publication decisions to be reviewable, verifiable, and reproducible.

## 3. Determine the dependency closure of the public module set

A public module does not stand alone if its POM declares dependencies on other artifacts. When a consumer downloads that module, Maven must resolve the required dependencies according to their scopes and metadata.

Example:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>order-api</artifactId>
        <version>2.1.0</version>
    </dependency>
    <dependency>
        <groupId>com.example.internal</groupId>
        <artifactId>order-runtime-core</artifactId>
        <version>2.1.0</version>
    </dependency>
</dependencies>
~~~

If `order-client` is public but its consumer-facing POM references `com.example.internal:order-runtime-core:2.1.0`, consumers need to resolve that artifact. If this runtime module is not published to Central and is not in a repository that consumers have access to, dependency resolution will fail.

Therefore, you must examine the **dependency closure**: the set of artifacts that consumers need in order to compile, test, or run the public module under the published contract.

### 3.1. Dependency scope does not automatically make an internal artifact public-safe

Different scopes have different meanings:

| Scope | Meaning for consumers | What to check |
|---|---|---|
| `compile` | Typically on the compile classpath and propagated transitively along the dependency graph | The artifact must be resolvable from repositories used by consumers |
| `runtime` | Required when running the application | Runtime dependencies must be downloadable |
| `provided` | Provided by the environment or application | Documentation must clearly state the providing environment and the API must not cause compile errors |
| `test` | Only serves tests of the current project | Should not appear as a runtime dependency of consumers |
| `optional` | Restricts transitive propagation of the dependency to downstream consumers | Does not mean the artifact can disappear if users of that feature need it |
| `system` | References a local file by path | Not suitable for reproducible public libraries |

Do not use `optional` or `provided` merely to hide an unpublished internal dependency. Determine who provides the classes at runtime and whether the public API exposes types from that module.

### 3.2. When an internal module is needed only at build time

If an internal module only provides a plugin, code generator, test fixture, or build-time tool, it may not need to appear in the consumer-facing POM. Check whether it is declared in:

- `<build><plugins>` or plugin dependencies;
- `<annotationProcessorPaths>`;
- test scope;
- tasks/goals run only in the pipeline;
- internal build configuration.

These are different relationships from a library's runtime dependencies. However, plugins or extensions required for consumers to build the project must also be reviewed separately if the public POM requires them.

### 3.3. When an internal implementation is packaged into a public artifact

Some teams choose to shade/relocate implementation dependencies into the public JAR so consumers do not need to resolve an internal GAV. This approach can be appropriate when the implementation is truly a private detail, but it requires handling:

- licenses and distribution obligations of the dependency;
- package relocation and class conflicts;
- service loaders, reflection, resources, and native libraries;
- whether the final POM still references internal dependencies;
- artifact size and security update risks.

With the Maven Shade Plugin, inspect the shaded JAR and the dependency-reduced POM. Do not rely solely on plugin configuration; inspect the actual artifact and POM being published.

## 4. Public parent POM, internal aggregator, and BOM are three different things

A project may have three POMs with distinct purposes:

1. **Internal aggregator:** coordinates modules in the reactor build.
2. **Public parent POM:** provides configuration/properties that public POMs inherit from and that consumers need to resolve.
3. **Public BOM:** manages versions of dependencies for consumers to import.

Do not merge their roles if doing so forces consumers to download internal build configuration or accidentally publishes unnecessary modules.

### 4.1. Parent POM

A parent POM typically contains properties, dependencyManagement, pluginManagement, license, SCM, and common information. If a published public POM contains:

~~~xml
<parent>
    <groupId>com.example.build</groupId>
    <artifactId>order-platform-parent</artifactId>
    <version>2.1.0</version>
</parent>
~~~

then the consumer's Maven must be able to resolve the parent POM at those coordinates. If the parent only resides in an internal repository, public consumers may encounter a missing parent error.

You can publish the parent POM with the release if it is part of the public configuration contract. If you do not want to make the parent public, you need to produce a consumer-facing POM that does not depend on a private parent, such as by using flattening properly and verifying the output.

### 4.2. BOM

A BOM (Bill of Materials) is a POM with `pom` packaging, usually containing `dependencyManagement` to manage aligned versions for a group of libraries.

Example of a public BOM:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>order-platform-bom</artifactId>
    <version>2.1.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example</groupId>
                <artifactId>order-api</artifactId>
                <version>2.1.0</version>
            </dependency>
            <dependency>
                <groupId>com.example</groupId>
                <artifactId>order-client</artifactId>
                <version>2.1.0</version>
            </dependency>
            <dependency>
                <groupId>com.example</groupId>
                <artifactId>order-spring-adapter</artifactId>
                <version>2.1.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

A BOM does not contain the JARs of the modules and does not automatically add dependencies to the classpath. It only supplies versions when consumers declare the corresponding dependencies.

Consumer importing the BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>order-platform-bom</artifactId>
            <version>2.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>order-client</artifactId>
    </dependency>
</dependencies>
~~~

Consumers still have to declare the dependencies they need to use. Importing a BOM does not automatically download all modules listed in `dependencyManagement`.

### 4.3. A BOM should only manage coordinates that consumers can use

Do not include test fixture, integration test, or private implementation modules in a public BOM if consumers are not permitted or do not need to use them. If a BOM manages the version of an artifact that is not published, consumers declaring it will fail.

A BOM can manage versions for another team's artifacts if that is an intentional compatibility choice. However, a platform BOM should have a clear list and must not mix in internal coordinates just because they appear in the same reactor.

## 5. Example structure of a multi-module Maven project

A structure with clear release boundaries might look like this:

~~~text
order-platform/
  pom.xml                       # internal build aggregator

  order-platform-parent/
    pom.xml                     # public parent POM, if consumers need it

  order-platform-bom/
    pom.xml                     # public BOM

  order-api/
    pom.xml                     # public library

  order-client/
    pom.xml                     # public library

  order-spring-adapter/
    pom.xml                     # public adapter

  internal-test-fixtures/
    pom.xml                     # internal test helper

  integration-tests/
    pom.xml                     # internal integration tests

  samples/
    pom.xml                     # example application, not published by default
~~~

The root POM only coordinates the build:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example.build</groupId>
    <artifactId>order-platform-build</artifactId>
    <version>2.1.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>order-platform-parent</module>
        <module>order-platform-bom</module>
        <module>order-api</module>
        <module>order-client</module>
        <module>order-spring-adapter</module>
        <module>internal-test-fixtures</module>
        <module>integration-tests</module>
        <module>samples</module>
    </modules>
</project>
~~~

This example only illustrates the structure. If public modules inherit from `order-platform-parent`, the parent POM needs to be published and resolvable. The root aggregator does not need to be published just because it contains `<modules>`, provided that no consumer-facing POM references it as its parent.

### 5.1. The list of public modules is part of the release design

With the example above, the release manifest might specify:

~~~text
Public:
  order-platform-parent
  order-platform-bom
  order-api
  order-client
  order-spring-adapter

Internal:
  order-platform-build
  internal-test-fixtures
  integration-tests
  samples
~~~

This is an illustrative choice. If samples are distributed as standalone sample projects or test fixtures are supported for consumers, the team can change the classification after determining the GAV, metadata, dependencies, and maintenance responsibilities.

## 6. Selecting modules in the Maven reactor

Maven supports selecting projects in the reactor using `-pl` (projects list). You can select by module path or `groupId:artifactId` coordinates.

Example building the entire reactor:

~~~bash
mvn clean verify
~~~

Build a subset of public modules and the modules needed to verify dependencies:

~~~bash
mvn -pl :order-api,:order-client,:order-spring-adapter -am clean verify
~~~

`-am` (also-make) instructs Maven to add the projects in the reactor that the selected projects depend on. This is useful for verification because upstream modules need to be built alongside them.

### 6.1. Do not mechanically add `-am` to the deploy command

When using `deploy`, the selected projects in the reactor go through the deploy lifecycle. If you add `-am`, Maven may also include upstream modules in the list of executed projects. If an upstream module is internal, it may be deployed unintentionally depending on the publisher/plugin in use.

An illustrative command explicitly selecting public modules:

~~~bash
mvn -pl :order-platform-parent,:order-platform-bom,:order-api,:order-client,:order-spring-adapter deploy
~~~

This command is only a module selection pattern. Required public dependencies must be in the list or already resolved from a repository/local repository appropriately. Do not use this command as a guarantee that every multi-module project can be deployed independently without checking reactor dependencies.

If a public module depends on another module in the same release, both public modules are usually selected in a single reactor invocation so Maven handles the ordering. If that dependency is not selected, Maven needs to find the matching artifact from configured repositories.

### 6.2. Separate verification and publication

A clear strategy is:

1. Run the entire reactor up to `verify`, optionally using `-am` to build dependency modules.
2. Inspect the release manifest, consumer-facing POMs, and dependency closure.
3. Run publish with the reviewed list of public modules.
4. Confirm that the bundle contains only the intended GAVs.
5. Verify with a consumer after Portal publication.

Example of two commands:

~~~bash
# Verification: build public modules and required upstream modules in the reactor
mvn -pl :order-api,:order-client,:order-spring-adapter -am clean verify

# Publication: select only the approved module list
mvn -pl :order-platform-parent,:order-platform-bom,:order-api,:order-client,:order-spring-adapter deploy
~~~

If the Central Publishing Plugin integrates with the deploy lifecycle, verify exactly which projects the plugin will process in that invocation. If using the plugin's skip mechanism, check the documentation for the exact version; do not assume a skip property of the Maven Deploy Plugin also applies to the Central Publishing Plugin.

### 6.3. Be careful with `maven.deploy.skip`

The Maven Deploy Plugin supports configuring deployment skipping for a project in some versions. However, projects using the Central Publishing Plugin may have different integration mechanisms and parameters. Do not apply a generic skip property to all publishers without verifying that the plugin actually reads that property.

The safe approach is to test the task on a staging/test namespace or an environment without production publish permissions, and inspect the logs and actual bundle. Ensure internal modules do not appear in the deployment before running a real release.

## 7. Public dependencies must not depend on inaccessible private GAVs

This is the most important check when classifying public/internal modules.

Suppose `order-client` has a compile/runtime dependency on `internal-test-fixtures`. If the published POM retains this dependency, consumers may try to download the fixture module. If the fixture is not published, consumers encounter a resolution failure. Naming the fixture internal does not make Maven ignore it.

Handle this according to the nature of the dependency:

| Situation | Appropriate handling |
|---|---|
| Dependency used only in tests | Set scope to `test`, verify the public POM does not propagate it as a runtime dependency |
| Tool used only at build time | Declare in plugin/build configuration instead of a library runtime dependency |
| Implementation required at runtime | Publish that module or package the implementation into the public artifact according to appropriate policy |
| Dependency only serves an optional API | Design the API and optional dependency clearly; document that users of that feature must declare the dependency |
| Module is private but consumers must download it | Cannot keep it private while expecting consumers to resolve it; architecture or distribution must change |
| Dependency comes from an internal repository | Remove from the public POM or switch to an accessible public dependency |

### 7.1. Does the public API expose types from an internal module?

Even when the implementation is packaged, inspect the API signatures. For example:

~~~java
public interface OrderClient {
    InternalRequest submit(InternalCommand command);
}
~~~

If `InternalRequest` and `InternalCommand` are not in the public artifact or a dependency that consumers can resolve, consumers cannot compile or use the API normally.

Check whether public methods, constructors, generic types, annotations, and exceptions reference internal packages. If those types are part of the contract, the module containing them must be published or the API must be redesigned.

### 7.2. Inspect the flattened/consumer-facing POM

The source POM in the repository may differ from the published POM when using a parent, properties, or a flatten plugin. Therefore, inspect the final POM file in the staging bundle or local publication.

Look for signs such as:

- dependencies pointing to an internal groupId;
- a non-public parent POM;
- internal repository URLs;
- unresolved properties;
- `SNAPSHOT` or non-existent versions;
- `systemPath` or file paths;
- plugin/build metadata unnecessary for consumers being included in the POM.

Do not inspect only the source POM and conclude that the public POM is clean.

## 8. Versioning and release cadence for public modules

There are two common strategies:

| Strategy | Approach | When appropriate |
|---|---|---|
| Synchronized versioning | Public modules in the same release share one version, e.g. 2.1.0 | Platform released as a suite, managed uniformly by a BOM |
| Independent versioning | Each module increments its version separately per change | Modules have different APIs, consumers, and cadences |

If using a BOM, synchronized versioning makes it easy for consumers to pick a compatible set of modules. However, a shared version does not mean every module must change its contents in every release; the team may re-release the version set according to its published policy.

With independent versioning, the BOM needs to update the specific version of each module. When publishing a new BOM, all coordinates managed by the BOM must exist and be resolvable.

### 8.1. Do not let a BOM reference unpublished versions

A release may fail if BOM `2.2.0` manages `order-client:2.2.0` but the client module has not been published or its deployment is FAILED.

Before publishing a BOM:

1. Confirm the release set and version of each module.
2. Verify that modules managed by the BOM already exist or will be published in the same deployment.
3. Verify the ordering and consistency of the bundle.
4. After publishing, test a consumer importing the BOM and resolving the managed dependencies.

A BOM is only version management metadata; it does not guarantee that the artifacts referenced by the BOM exist.

## 9. Check the public module set before publishing

You can use Maven tools to review the reactor and dependencies:

~~~bash
# List projects/modules in the reactor
mvn help:effective-pom

# Check the dependency graph of a module
mvn -pl :order-client dependency:tree

# Inspect the effective POM of a public module
mvn -pl :order-client help:effective-pom -Doutput=target/order-client-effective-pom.xml

# Build public modules and upstream dependencies
mvn -pl :order-api,:order-client,:order-spring-adapter -am clean verify
~~~

These commands are a starting point. `help:effective-pom` must be run in the right project context to read the right POM. For multi-module builds, you can export the effective POM for each module that needs review; do not use a single root aggregator output in place of every module's consumer-facing POM.

### 9.1. Create an artifact allowlist for the release

Before submitting the bundle, create a list of GAVs permitted for publication. Example:

| GAV | Type | Public? | Included in release bundle? |
|---|---|---:|---:|
| `com.example:order-platform-parent:2.1.0` | Parent POM | Yes | Yes |
| `com.example:order-platform-bom:2.1.0` | BOM | Yes | Yes |
| `com.example:order-api:2.1.0` | JAR | Yes | Yes |
| `com.example:order-client:2.1.0` | JAR | Yes | Yes |
| `com.example:order-spring-adapter:2.1.0` | JAR | Yes | Yes |
| `com.example.internal:internal-test-fixtures:2.1.0` | Test helper | No | No |
| `com.example.internal:integration-tests:2.1.0` | Test module | No | No |
| `com.example.samples:order-samples:2.1.0` | Sample | No | No |

This is illustrative data. Compare the allowlist against the actual deployment bundle. If any GAV is outside the list, halt the release to determine which module was selected by mistake.

### 9.2. Verify with an independent consumer

After the Portal confirms publication:

- Create a consumer project outside the reactor.
- Import the BOM if the project provides a BOM.
- Declare each public dependency to be tested.
- Run dependency tree and compile/test.
- Confirm that no private repository or internal module is required.
- Test on a clean local Maven repository to prevent manually installed artifacts from masking errors.

Consumer verification tests the contract users actually receive, rather than only verifying that the internal build succeeds.

## 10. Common mistakes when classifying modules

| Symptom | Possible cause | Resolution |
|---|---|---|
| Central bundle contains test fixtures | Publishing the entire reactor without an allowlist | Select public modules and inspect the bundle |
| Consumers cannot resolve the parent POM | Public POM inherits from an unpublished internal parent | Publish a public parent or generate an appropriate consumer-facing POM |
| Consumers download the JAR but lack dependencies | Public POM references a private module | Publish the dependency, change dependency scope/design, or package the implementation |
| BOM import succeeds but dependencies do not download | BOM only manages versions; consumers have not declared dependencies or artifacts are unpublished | Check the BOM and release set |
| BOM manages internal coordinates | BOM was generated from the entire reactor without filtering | Keep the public BOM managing only supported artifacts |
| `-am deploy` publishes unwanted modules | Maven adds upstream projects to the reactor selection | Use `-am` for verify; publish with a reviewed list |
| Public module is missing dependency versions | DependencyManagement was not included in the consumer-facing POM | Inspect the effective POM and published POM |
| Public API exposes internal classes | API contract depends on non-public packages/modules | Publish the required module or redesign the API |
| Public POM points to an internal repository | Metadata inherited from internal parent/build config | Inspect and clean up the final POM |

## 11. Recommended release workflow

A multi-module release pipeline can follow this sequence:

~~~mermaid
flowchart TD
    A["Classify modules and dependency closure"] --> B["Review public release manifest"]
    B --> C["Build full reactor and run tests"]
    C --> D["Inspect consumer-facing POMs"]
    D --> E["Select public GAVs by allowlist"]
    E --> F["Build bundle and sign artifacts"]
    F --> G["Reconcile bundle against allowlist"]
    G --> H["Publish via Central Portal"]
    H --> I["Independent consumer test"]
    I --> J["Save release record"]
~~~

Before running publish, the reviewer needs to know:

- Which modules are being published and why.
- Which modules are for build/test only.
- Which parent POM and BOM consumers need.
- Whether the dependency closure is complete on public repositories.
- Whether the GAV set in the bundle matches the allowlist.
- Whether an independent consumer can resolve the public modules.

If an internal module becomes public, treat it as a product change: it needs GAV, metadata, license, documentation, versioning, and an owner. Do not simply enable a publish task and push the module to Central.

## 12. Practice exercise

A Maven project has the following modules:

- `public-api`: defines interfaces and DTOs for consumers.
- `public-client`: client implementation, depends on `public-api`.
- `internal-transport`: handles HTTP, currently declared as a compile dependency of `public-client`.
- `test-fixtures`: helpers for unit tests.
- `integration-tests`: runs tests against a staging environment.
- `platform-bom`: manages versions for the API and client.
- `build-parent`: parent POM containing plugins and shared configuration.

The team wants to publish only the API, client, and BOM. Evaluate:

1. Can `internal-transport` be omitted from Central while keeping it as a compile dependency of `public-client`?
2. When does `build-parent` also need to be published?
3. Should `test-fixtures` and `integration-tests` be included in the public BOM?
4. Does the BOM automatically add `public-api` and `public-client` to the consumer's dependency graph?
5. When using `mvn -pl :public-client -am deploy`, which modules might be added to the reactor execution?
6. Which POM must be inspected to see whether consumers depend on internal GAVs?
7. Against which list should the release bundle be compared before uploading?

**Hint:** A compile dependency on `internal-transport` requires consumers to resolve that module if the dependency remains in the public POM. The team must publish it, change the architecture/package the implementation, or redesign the dependency. The parent must be public if consumer-facing POMs inherit from it. Test fixtures and integration tests do not belong in the public BOM if they are not supported products. A BOM only manages versions; consumers still declare dependencies. `-am` may add upstream modules, so use it intentionally and check the bundle against the GAV allowlist.

A good release boundary starts from the contract consumers receive: **public modules must have stable GAVs and all required parents/dependencies must be resolvable; build/test-only modules are kept outside the publication set**. Distinguishing aggregator, parent, and BOM, verifying the dependency closure, and reconciling the deployment bundle against an allowlist helps a multi-module project publish the exact libraries the team commits to support.

## Official references

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-lifecycle.html) — lifecycle and execution phases.
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html) — aggregation, reactor, and multi-module builds.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html) — parent, modules, dependencies, dependencyManagement, and packaging.
- [Apache Maven — Maven Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — dependency scopes, optional, and dependency management.
- [Apache Maven — Maven CLI Reference](https://maven.apache.org/ref/current/maven-embedder/cli.html) — selecting projects in the reactor with -pl, -am, and CLI options.
- [Apache Maven Shade Plugin](https://maven.apache.org/plugins/maven-shade-plugin/) — packaging/relocating dependencies and dependency-reduced POM.
