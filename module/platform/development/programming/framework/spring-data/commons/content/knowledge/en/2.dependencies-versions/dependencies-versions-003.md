# Choosing Compatible Java, Spring Framework, Commons, and Store Modules

A Spring Data application does not run on a single dependency. It runs on a combined set consisting of Java, Spring Framework, Spring Data Commons, datastore integration modules, data-access libraries, and the external database management system. When these components do not jointly satisfy compatibility requirements, the application may compile cleanly yet fail immediately at repository initialization or fail only when executing a specific query.

Within the **Dependencies and Versions** chapter, this lesson presents how to select a dependency set on solid grounds, manage versions centrally, and verify the set actually in use. The scope covers Spring Data Commons along with store modules that use abstractions such as Repository, CRUD, derived queries, pagination, sorting, projections, and auditing.

The configuration examples use version variables to illustrate management mechanisms. When applying them to a project, assign concrete values based on the system requirements documentation, managed dependencies, and release notes of the chosen version set.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify the version layers that must be compatible instead of looking only at `spring-data-commons`.
- Choose an appropriate starting point for an application using Spring Boot or managing Spring Framework independently.
- Explain the role of the release train and BOM in aligning Spring Data Commons with store modules.
- Distinguish between the JDK used to build, the Java target of the application, and the JVM used at runtime.
- Read a dependency graph to spot overrides, transitive dependencies, and differences between compile classpath and runtime classpath.
- Establish an upgrade and verification workflow tailored to the data features actually used.

## 2. The Dependency Picture: You Must Choose an Entire Set

Consider an application storing customers using JPA. The application's repository may use `CrudRepository`, `Pageable`, projections, and auditing fields. Those APIs relate to Commons, while runtime behavior also requires Spring Data JPA, Spring Framework, a JPA provider, a JDBC driver, and the database management system.

A MongoDB application can still use many Commons types, yet the underlying data-access layer is Spring Data MongoDB and the MongoDB driver. Choosing the right Commons while choosing the wrong store module or driver can still prevent the application from starting.

```text
Application code
    |
    +-- Spring Boot, if used
    |       +-- dependency management for the component set
    |
    +-- Spring Framework
    |       +-- container, type conversion, transactions, and related infrastructure
    |
    +-- Spring Data store module
    |       +-- Spring Data Commons
    |       +-- data-access library / provider / driver
    |
    +-- Runtime JVM
            +-- connects to a supported database server version
```

The diagram illustrates the layers to consider; it does not replace a project's actual dependency graph.

| Component | What must be determined? | What does a mismatch usually cause? |
| --- | --- | --- |
| Java | Build JDK, bytecode level, permitted Java APIs, and runtime JVM | Bytecode errors or use of APIs absent at runtime |
| Spring Framework | Version line required by the Spring Data set | Missing classes, missing methods, or infrastructure startup failures |
| Spring Data Commons | Version selected alongside the store module | Module calls a Commons API absent from the loaded JAR |
| Store module | Store type and version within the appropriate release set | Repositories, mappings, or queries malfunction |
| Provider or driver | Version compatible with the module and storage environment | Protocol, mapping, connection, or unsupported-behavior errors |
| Database server | Version, topology, and features to be used | Features offered by the module cannot execute in the real environment |
| Build tool and plugins | Compatibility with the JDK, compiler configuration, packaging, and testing | Build or packaging differs from expected configuration |

Four senses of "compatible" must be separated: source compatibility, binary compatibility, runtime environment compliance, and business-behavior compliance. Successful compilation provides only part of the evidence.

## 3. What Problems Do the Release Train and BOM Solve?

### 3.1. A Release Train Is a Coordinated Release Set

Spring Data modules are released in coordinated sets, commonly called a **release train**. The purpose is to provide a set of module versions with verified compatibility relationships within the scope of that release set.

A release train name or version number is not necessarily the version number of each individual artifact. Therefore, do not take the BOM version and copy it verbatim onto `spring-data-commons`, `spring-data-jpa`, or every store module.

Nor should you infer that two artifacts are compatible just because their major or minor numbers look similar. Compatibility relationships must come from the managed dependency set and module requirements.

### 3.2. A BOM Manages Versions, Not Every Dependency Inclusion

A **BOM**, short for Bill of Materials, describes managed versions for a set of dependencies. In Maven, a BOM is typically imported in `dependencyManagement`. In Gradle, the platform mechanism can be used to feed version constraints into resolution.

Two actions must be distinguished:

- **Version management:** determines which version is selected when a related dependency enters the dependency graph.
- **Dependency declaration:** adds a library required by the project into the corresponding dependency configuration.

Importing a BOM does not mean downloading all Spring Data modules into the application. Nor does it configure database connections, create repositories, select a JDK, or run data migrations.

### 3.3. Choose One Primary Coordinating Source

Two common paths are:

| Context | Starting point | Role of version management |
| --- | --- | --- |
| Application using Spring Boot | A Spring Boot version matching project requirements | Use Boot's dependency management as the default set, including managed Spring and Spring Data versions |
| Application managing Spring Framework directly | A Spring Data set and compatible Spring Framework line per published requirements | Explicitly manage the Spring Data BOM, Spring Framework, and components outside the BOM's scope |

Both paths still require checking Java, drivers, and the database server. The difference lies in where responsibility for coordinating the library set resides.

If an application already uses the Boot-managed set, adding another Spring Data BOM or setting an explicit version on Commons is a change affecting that set. You must know exactly which dependencies will change before treating the new configuration as valid.

## 4. The Spring Boot Path

### 4.1. Start from Application and Environment Requirements

Before choosing a Boot version, answer:

1. Which Java release lines does the deployment environment permit?
2. Which features of Spring Data or the store module does the project need?
3. What support range do the available database server and driver fall under?
4. How does the project's maintenance policy require actively supported release lines?
5. Do other integration libraries impose constraints on Spring Framework or Java?

Cross-check these answers against system requirements and the managed dependency list of the candidate Boot version. Do not simply pick a starter and assume everything else automatically fits existing infrastructure.

### 4.2. Let Dependency Management Choose Commons and the Store Module

The example below is a Maven configuration snippet illustrating how to import the Boot BOM. The `boot.version` property must be defined with the value chosen for the project.

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>
</dependencies>
```

The JPA starter brings in the dependencies needed for JPA integration under the Boot-managed set. The application still needs datasource configuration and a driver matching the database in use.

In this declaration style, do not attach an arbitrary version to the starter, `spring-data-jpa`, or `spring-data-commons`. The store module brings Commons into the dependency graph transitively; dependency management decides the actual version.

If the application intentionally declares Commons because it uses the library's API directly, continue letting the same dependency-management source govern that version. Adding a direct declaration is not a reason to choose an independent Commons version.

### 4.3. Distinguishing the Boot Parent from Importing the BOM

A Maven project can use the Boot parent or import the BOM when another parent must be kept. These two approaches do not provide the exact same configuration scope.

A BOM focuses on dependency management. A parent can additionally supply build configuration and plugins by design. Therefore, when only importing the BOM, explicitly configure the compiler, build plugins, and related values; do not assume they already match a project using the parent.

For instance, setting a property named `java.version` takes effect only when the relevant configuration or plugin actually reads that property. A property name does not automatically control every tool in the build pipeline.

### 4.4. Corresponding Example with Gradle

A Gradle Kotlin DSL snippet can express the BOM choice via a platform:

```kotlin
val bootVersion: String by project

dependencies {
    implementation(
        platform("org.springframework.boot:spring-boot-dependencies:$bootVersion")
    )
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
}
```

This is one part of a build script, with `bootVersion` configured in the project. Plugin configuration, toolchains, and application packaging must be defined separately according to how the build is organized.

The platform mechanism participates in Gradle's version resolution. You still need to inspect resolved versions when other dependencies, constraints, or rules interact. Do not treat seeing the BOM import line as sufficient to conclude every final version matches expectations.

## 5. The Non-Spring Boot Path

### 5.1. Choose the Spring Data Set Before Assembling Dependencies

When managing Spring Framework directly, identify:

- The Spring Data release set containing the needed store module.
- The Spring Framework line compatible with that Spring Data set.
- The minimum Java level and supported runtime range of the components.
- Providers, drivers, and additional libraries outside the current management scope.

`spring-data-bom` can be used to synchronize Spring Data modules. If managing Framework with `spring-framework-bom`, choose a Framework version matching the Spring Data set's requirements rather than pairing two arbitrary BOMs.

The following Maven example shows where version management sits. The input properties must be determined beforehand based on compatibility relationships.

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework</groupId>
            <artifactId>spring-framework-bom</artifactId>
            <version>${framework.bom.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>${data.bom.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-jpa</artifactId>
    </dependency>
</dependencies>
```

This configuration snippet is not a complete JPA application. Components and configuration such as a provider, datasource, transaction manager, and appropriate repository activation are still required. Dependencies outside the BOM-managed scope must have clear version-management sources.

### 5.2. Libraries Using Commons Differ from Applications Using a Store

A utility library that only exposes APIs based on `Page`, `Sort`, or shared abstractions may need a direct dependency on `spring-data-commons` without selecting a store module.

Conversely, an application wanting data-persistence repositories needs the corresponding integration module. Adding Commons alone does not create an implementation for a specific datastore.

| Need | Dependency to consider |
| --- | --- |
| Library using Spring Data shared types | Commons, with dependency scope matching how the library exposes its API |
| Application accessing a database via JPA | JPA module or starter, provider, driver, and required infrastructure |
| Application working with MongoDB | MongoDB module or starter and matching driver |
| Application using multiple stores | Corresponding modules from a compatible version set, plus explicit repository configuration |

For reusable libraries, also pay attention to how dependencies are exposed to consuming applications. If a public API returns a Commons type, consuming applications must have a compatible version to compile and run that API. A version used during library development does not guarantee every consuming application resolves the same version.

## 6. Choosing Java: Multiple Versions Must Be Controlled

One machine can have multiple JDKs installed. The IDE, terminal, build daemon, CI, and container may use different releases. Hence, the question "which Java does the project use?" must be answered in multiple places.

| Concept | Meaning | What to verify |
| --- | --- | --- |
| JDK running the build tool | Java executing Maven, Gradle, and plugins | Can the tools and plugins run on this JDK? |
| Compiler or toolchain | Compiler used to produce application classes | Is it the expected JDK and configured consistently in CI? |
| Java target level | Bytecode and Java APIs permitted for application code | Does the generated bytecode match the target runtime? |
| Runtime JVM | Java actually running the packaged application | Does it meet requirements of the application and all dependencies? |

### 6.1. The Minimum Level Must Satisfy All Dependencies

If a dependency requires a JVM newer than the deployment runtime, lowering the application code's Java target will not make that dependency run on the older JVM. Library JARs already contain precompiled bytecode.

Similarly, compiler configuration controls only the code it compiles. It does not convert classes inside Spring Framework, Commons, store modules, or drivers down to a lower bytecode level.

### 6.2. `--release` Does Not Replace a Support Matrix

When using a Java compiler that supports the `--release` option, this option helps control the target language level, bytecode, and Java APIs for compiled code. However, it does not verify that every dependency is compatible with the chosen runtime.

Separately check the Java requirements of the Spring set and third-party libraries. Also distinguish "meets the minimum Java level" from "officially supported by that component on a specific Java version."

### 6.3. Record Choices Explicitly Across Build and Deployment Environments

A Java decision can be documented in the form:

```text
Build-tool JDK: project-specific value
Compilation toolchain: project-specific value
Application code Java release: project-specific value
Deployment image or host JVM: project-specific value
Support basis: requirements of the Spring set and related dependencies
```

This record helps catch situations where the IDE compiles cleanly while a container runs a different JVM. Depending on the project, toolchains, wrappers, and image builds are appropriate places to make the choice reproducible.

## 7. Choosing the Store Module Together with Provider, Driver, and Server

### 7.1. Commons Does Not Replace Integration Modules

Commons supplies shared abstractions. Store modules interpret repositories, mappings, and queries for a specific technology.

Therefore, when choosing a store module, also verify the capabilities the application actually needs:

- Derived queries and the operators in use.
- `Page`, `Slice`, `Pageable`, and `Sort` on relevant methods.
- Projections, DTOs, and result mapping behavior.
- Query by Example, if used.
- Auditing and principal/auditor sources.
- Transactions, optimistic locking, or store-specific update operations.

An API appearing in Commons does not prove that an arbitrary module and version implements all of that API's capabilities. Choosing the right version is a necessary condition; verifying store-level support remains a separate step.

### 7.2. Do Not Stop at the Commons–Store Module Relationship

For JPA, also examine the provider, JDBC driver, and database. For MongoDB, examine the driver and server. Other stores have corresponding component chains.

Beyond version numbers, topology can also affect feature availability. For example, transaction requirements or read-after-write behavior may require suitable deployment configuration. A compatible set of JARs does not configure these operational characteristics on its own.

If choosing reactive repositories, you need a module and driver with matching reactive support. Adding reactive types to method signatures does not turn a synchronous driver into a non-blocking driver.

### 7.3. Multiple Stores Require Both Version Alignment and Configuration

An application using multiple modules should keep Spring Data modules within an appropriately managed set. At the same time, define which repository belongs to which module, along with scan scopes and corresponding mappings.

When multiple repository factories are on the classpath, an interface relying solely on shared abstractions may need extra information to bind to the right module. If an error involves repository detection, inspect both configuration and metadata; do not immediately assume Commons has the wrong version.

## 8. Declared Dependencies Differ from Resolved Dependencies

### 8.1. Transitive Dependencies Create Multiple Paths

A direct dependency can pull in other dependencies. The same artifact can be requested along multiple branches with different versions.

```text
Application
    +-- managed store module --------> Commons from chosen set
    |
    +-- legacy integration library --> requests Commons from another set
```

The build tool applies resolution rules, dependency management, and relevant constraints to select the actual dependency. Specific mechanisms differ between Maven and Gradle; inspect the resolved result rather than inferring solely from where declarations appear.

### 8.2. Sources That Can Skew a Dependency Set

| Source of impact | Example | Resolution approach |
| --- | --- | --- |
| Direct version | Setting a separate version on Commons alongside a Boot-managed starter | Identify the override reason and cross-check the compatibility set |
| Other dependency management | Another parent or BOM manages the same artifact | Inspect the effective configuration and version-deciding source |
| Transitive dependency | An older library requests a different Spring line | Locate the introducing branch, upgrade, or replace with a compatible integration |
| Build tool rules | Constraints, resolution rules, or force select a different version | Read the rules and resolution output for the relevant configuration |
| Exclusion | Removes a dependency needed at runtime | Check the removal reason and any replacement dependency |
| Packaging environment | Some libraries exist at compile time yet are absent from the runtime package | Inspect scopes, configurations, and the deployment artifact |

Do not use exclusions just to make the dependency tree look tidier. An exclusion can strip out a library that a module still needs at execution time.

### 8.3. Compile Classpath and Runtime Classpath Must Be Inspected Separately

An application can compile against a method present in one Commons version, then run with a different Commons JAR lacking that method. In that case the error may be `NoSuchMethodError`, even though the IDE reports no source errors.

Similarly, a dependency present only in test scope does not prove the packaged application will include that dependency. Inspect the configuration or scope matching actual execution and packaging.

## 9. Reading the Dependency Graph with a Concrete Goal

With the Maven Wrapper on Windows, the following illustrative commands can be used when inspecting a Maven project:

```powershell
.\mvnw.cmd dependency:tree "-Dincludes=org.springframework.data:*"
.\mvnw.cmd dependency:tree "-Dincludes=org.springframework:*"
.\mvnw.cmd help:effective-pom
```

The first two commands focus on the Spring Data and Spring Framework branches. Effective POM shows the configuration after merging parents, properties, and dependency management. Depending on the issue, also inspect detailed resolution output, runtime dependencies, and related providers or drivers.

With Gradle, dependency reports and dependency insight for the appropriate configuration answer similar questions: which artifact was selected, why it was selected, and which branch requested it.

When reading a report, answer in order:

1. Which group, artifact, and version does Commons actually resolve to?
2. Which release set do the store modules in use belong to?
3. Is Spring Framework unexpectedly mixing multiple versions?
4. Does the selected version come from a BOM, a direct declaration, or another rule?
5. Which versions are the runtime provider and driver?
6. Does the deployment artifact contain the expected set of dependencies?

Do not merely check whether the artifact "appears." A line omitted due to conflict and a line ultimately selected carry different meanings. Resolution reports must be read according to the notation of the tool in use.

## 10. Workflow for Choosing a Version Set for a Project

### Step 1: Record Constraints Before Selecting Versions

Create a small table for deployment Java, store type, server version, imperative or reactive model, query features, and maintenance policy. If the project already uses a Spring Boot foundation, note that foundation explicitly to avoid accidentally creating a second management source.

### Step 2: Select the Primary Coordinating Source

- With Boot: select a Boot version based on system requirements and the managed dependency set.
- Without Boot: select a Spring Data set, identify the compatible Spring Framework line, and manage related components.

Record the basis for the choice, such as the system-requirements page and release notes of that exact set. A table without exact applied versions can be misread during later upgrades.

### Step 3: Select Java Satisfying the Entire Library Set

Define the build JDK, toolchain, Java target, and deployment JVM. Also check requirements of the build tool, plugins, and non-Spring libraries.

### Step 4: Declare Necessary Modules

Add starters or store modules matching requirements. Let the chosen dependency-management source coordinate versions within its scope. Dependencies outside management scope must have explicit version decisions and clear compatibility justification.

### Step 5: Inspect the Resolved Dependency Set

Confirm Commons, store modules, Framework, providers, and drivers match expectations. Investigate overrides or conflicts before moving to behavioral testing.

### Step 6: Verify the Real Data Execution Path

Start the application context and test the features the application uses against an appropriate store. This result provides evidence of configuration and behavior, rather than merely confirming Java code compiles.

### Step 7: Make the Configuration Reproducible

Pin concrete versions in the chosen management source, and standardize wrappers, toolchains, and deployment environments. Avoid version ranges or time-varying selections if the project requires reproducible builds.

## 11. Upgrading: Controlled Changes Instead of Arbitrary Per-JAR Bumps

### 11.1. Upgrade via the Coordinating Source

For Boot-managed applications, upgrading Boot is usually the starting point to obtain a coordinated set of Spring and Spring Data together. For self-managed projects, update the Spring Data set and then cross-check corresponding Framework and Java requirements.

A Commons-only bug fix can be a real need, yet an override still must be evaluated for support scope and impact on active modules. Do not assume "just a patch bump" is sufficient proof for every combination.

If an override is unavoidable, document the reason, affected artifacts, expected impact, and the condition for removing the override. That prevents subsequent upgrades from carrying over a change that is no longer needed.

### 11.2. Distinguish Version Updates from Platform Generation Transitions

Some upgrades cross major shifts in namespaces, APIs, or Java requirements. For example, when project components move from `javax.persistence` APIs to `jakarta.persistence`, entities, providers, and integration libraries must be aligned to the corresponding release line.

These two namespaces are distinct type names; appearing together on the classpath does not make them equivalent. Changing an import does not prove the underlying provider and module are compatible either.

Changes to interface inheritance hierarchies, deprecated methods, or query behavior must also be read in the upgrade notes for the exact version line.

### 11.3. Test According to Application Risk

| Verification scope | Examples of required evidence |
| --- | --- |
| Infrastructure startup | Context creates required repositories, mappings, and converters |
| CRUD | Creating, reading by ID, updating, and deleting run against the target store |
| Queries | Derived queries and declared queries are created and execute with correct criteria |
| Pagination, sorting | Page content, total counts if needed, and ordering match the API contract |
| Projections, Example | Result mapping and matching rules continue to satisfy features |
| Auditing | Timestamps and principal details are populated on relevant write paths |
| Transactions, concurrency | Rollback or conflicting-update detection behaves as required if used |
| Packaging, deployment | Packaged application runs under the actual JVM and configuration |

You do not need to test every feature across the entire Spring Data ecosystem. Choose the execution paths the application depends on and the changes flagged as relevant in release notes. Unit tests mocking repositories cannot verify mappings, binary compatibility, or driver behavior on a real store.

## 12. Recognizing Errors to Locate the Right Layer

An error message is the starting point of an investigation, not the sole conclusion about root cause.

| Symptom | Cause category to inspect | Evidence to gather |
| --- | --- | --- |
| `UnsupportedClassVersionError` | A class's bytecode is newer than the runtime JVM supports | Failing class, running JVM, and Java requirement of the artifact containing the class |
| `NoSuchMethodError` | Caller code and runtime library disagree on a method | JAR containing the class, resolved version, and packaged version |
| `AbstractMethodError` | Implementation does not satisfy the active binary contract | Whether API and implementation versions were mixed |
| `ClassNotFoundException` or `NoClassDefFoundError` | Missing runtime class, wrong scope/exclusion, or class-initialization issue | Full cause chain and related runtime dependencies |
| Unable to create repository | Problem with mapping, package scan, derived query, or module config | Deepest root cause during repository and domain-metadata initialization |
| Connection error or unsupported operation | Driver, server, topology, or feature configuration | Client/server versions, connection config, and operation requirements |

For example, seeing a repository creation failure does not mean Commons must be changed right away. If the root cause is a misspelled property name in a derived query, changing the dependency set will not fix the real issue.

Conversely, if a stack trace shows the store module calling a method that does not exist in runtime Commons, investigate the selected JAR set before modifying business logic.

## 13. Practice Scenarios

### Scenario A: Fixing an Error by Pinning Commons Separately

An application uses a Boot data starter. The development team adds a direct Commons dependency with a version copied from another project. The IDE compiles cleanly, yet the application fails with `NoSuchMethodError` when creating repositories.

Analysis steps:

1. Identify the selected Commons version and which branch or declaration determines it.
2. Cross-check the store module against the dependency set Boot manages.
3. Determine whether there is a mandatory reason to keep the override.
4. If no override is needed, restore the dependency to the managed set and test the relevant data paths.
5. If a capability from a newer set is needed, evaluate upgrading the coordinating source or appropriate module set instead of swapping a single JAR.

The key takeaway is that version choices must rest on relationships across the entire set, not on whether another project happened to run with that version.

### Scenario B: Build Succeeds, Yet the Container Fails to Run

CI uses a newer JDK than the JVM inside the deployment image. Application code targets a lower Java level, yet one dependency was compiled for a newer Java than runtime. The application halts with a bytecode error.

Identify the dependency containing the failing class, the Java requirement of the library set, and the actual JVM in the image. Lowering the application code's target does not recompile a dependency's bytecode. Options are using a compatible runtime or choosing a library set supporting the mandatory runtime, after evaluating functional and maintenance requirements.

### Scenario C: Version Set Is Correct, Yet Auditing Does Not Run

Commons and the store module are in the managed set and repositories read and write successfully, yet the modified-by field remains unpopulated.

Inspect the module's auditing configuration, the auditor/principal source, and whether the write path triggers auditing. Dependency compatibility does not substitute for feature configuration. This is why the selection workflow requires both inspecting the dependency graph and testing actual runtime behavior.

## 14. Self-Check Questions

### Question 1: Can the release train version be assigned to every module?

No. The BOM maps the release set to each individual artifact's version. Let dependency management apply that mapping, or cross-check exact values when separate management is required.

### Question 2: Does importing a BOM automatically add store modules and repository configuration?

No. A BOM manages versions. The project still needs to declare needed dependencies and configure the corresponding infrastructure.

### Question 3: Why can a low compiler target still encounter `UnsupportedClassVersionError`?

Because the application code's target does not alter bytecode already inside dependencies. The runtime JVM must satisfy the requirements of all loaded classes.

### Question 4: Should a Boot-based application pick Commons and Framework independently?

By default, use the Boot-managed set. Overrides require compatibility justification and explicit impact verification. If requirements demand a different Spring Data generation, evaluate changing the managed set rather than pinning a few artifacts.

### Question 5: Is a correct dependency graph enough to prove pagination and auditing work?

Not yet. You also need a module supporting those features, appropriate mappings and configuration, plus a store environment meeting requirements. The dependency graph confirms the library set; testing the real execution path additionally confirms configuration and behavior.

### Question 6: What information should be recorded alongside a version decision?

The primary coordinating source, the concrete version of the chosen set, Java choices for build and runtime, related store/provider/driver versions, compatibility justification, and any active overrides. This information helps maintainers reproduce the environment and evaluate the next upgrade.
