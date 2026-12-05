# Release Trains, the Spring Data BOM, and Spring Boot Dependency Management

In a Spring Data application, `spring-data-commons` typically appears alongside a datastore-specific module such as Spring Data JPA or Spring Data MongoDB. These modules in turn work with Spring Framework, drivers, persistence libraries, and build tools. Picking the latest version independently for each artifact can produce a classpath where every dependency downloads successfully yet fails to work together.

This lesson belongs to the **Dependencies and Versions** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`). The goal is to understand the three layers that determine versions: **the release train coordinates a set of Spring Data modules; the Spring Data BOM represents that version set for build tools; and Spring Boot manages a broader set of dependencies for the application**. This is the foundation for reliably using abstractions such as repositories, CRUD, derived queries, pagination, projections, and auditing.

The configurations below use placeholders such as `CONFIRMED_BOOT_VERSION` and `CONFIRMED_TRAIN_VERSION`. They are not real artifact versions. Before use, they must be replaced with the versions selected for the project. This lesson does not prescribe a single "latest" version set because the choice depends on the Boot release line, Java version, storage module, and application requirements.

## 1. The Problem to Solve: One Feature, Many Related Dependencies

Suppose an application uses a repository for orders on JPA. Part of the dependency graph can be viewed as follows:

```mermaid
flowchart TD
    APP[Application] --> STARTER[spring-boot-starter-data-jpa]
    STARTER --> JPA[spring-data-jpa]
    JPA --> COMMONS[spring-data-commons]
    STARTER --> ORM[JPA provider and related libraries]
    APP --> DRIVER[Database driver]
    JPA --> FRAMEWORK[Spring Framework modules]
    COMMONS --> FRAMEWORK
```

The diagram only depicts part of the relationships to explain the version-management problem. In the full graph, there are additional dependencies and dependency paths.

Commons provides many shared APIs and infrastructure for repositories, queries, mapping metadata, and auditing. The JPA module uses the appropriate parts of Commons to provide JPA integration. Therefore, the two modules should not be chosen as two completely independent libraries.

A common failure scenario:

```text
The JPA module was compiled and released with a specific set of Commons APIs.
The application manually pins Commons to a different version.
The build tool resolves the pinned version.
At runtime, a required class or method no longer matches.
```

The consequence may be a `NoSuchMethodError`, `NoClassDefFoundError`, or a repository initialization failure. These errors also have many other causes, but a version conflict is an important line of investigation. A valid derived query name or correct entity mapping cannot fix an incompatible classpath.

## 2. Release Train: Coordinating Releases Across Multiple Modules

### 2.1. What Is a Release Train?

A Spring Data **release train** coordinates the release of a set of Spring Data projects or modules. Rather than requiring users to test every combination of Commons, JPA, MongoDB, and related modules themselves, the train provides a coordinated set of versions intended to work together.

You can picture it as:

```text
A release train version
├── spring-data-commons -> a specific module version
├── spring-data-jpa     -> a specific module version
├── spring-data-mongodb -> a specific module version
└── other Spring Data modules included in the train
```

The train is a release-coordination unit; an application does not need to install every module in the train. An application that uses only MongoDB can still benefit from the managed version set without pulling JPA onto the classpath.

### 2.2. Train Version and Module Version Are Two Different Coordinates

Do not take the train version string and assign it directly to `spring-data-commons` or `spring-data-jpa`. The BOM version and each individual module's version serve separate roles, even though they may look similar in certain release lines.

| Coordinate | What does the version represent? |
| --- | --- |
| `org.springframework.data:spring-data-bom` | The BOM version used to select the set of modules in the train. |
| `org.springframework.data:spring-data-commons` | The version of the specific Commons artifact. |
| `org.springframework.data:spring-data-jpa` | The version of the specific JPA artifact. |
| `org.springframework.data:spring-data-mongodb` | The version of the specific MongoDB artifact. |

Train naming and numbering conventions have changed across Spring Data's history. What remains constant to remember is to **look up the managed version set**, rather than assuming every module uses the same version string or that a module's version equals the train's version.

### 2.3. Scope of a Train's Guarantees

A release train helps coordinate compatibility among participating modules. It does not mean:

- Every train runs on every version of Spring Boot or Spring Framework.
- Every module has identical repository, query, transaction, and reactive capabilities.
- Every driver, persistence provider, or external library is sufficiently managed by the Spring Data BOM for the application.
- Upgrading a train will not introduce behavioral changes that require testing.

For example, Commons provides the `Pageable` abstraction, yet how paginated queries execute still depends on the datastore module. Version alignment resolves library interoperability; it does not erase functional differences across stores.

## 3. Spring Data BOM: Turning a Version Set into Build Metadata

### 3.1. What Is a BOM?

A **BOM**, short for *Bill of Materials*, is a POM that centrally declares managed versions. The BOM coordinates for Spring Data are:

```text
groupId:    org.springframework.data
artifactId: spring-data-bom
packaging:  pom
```

In Maven, an application typically imports the BOM into `dependencyManagement` with `type` set to `pom` and `scope` set to `import`.

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>${spring-data.train.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

The `spring-data.train.version` property in the snippet is a project-defined property and must be defined. This property name is not a mandatory Spring Data requirement.

### 3.2. Managing Versions Differs from Adding Dependencies

An imported BOM does not automatically bring all managed libraries into the application.

```text
BOM: states that if artifact X is needed, which version to use according to the management policy.
Dependency: states that the application actually needs artifact X on a specific classpath.
```

The following example adds only Commons:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-commons</artifactId>
    </dependency>
</dependencies>
```

If `spring-data-bom` has been imported and manages that artifact, Maven can take the version from dependency management. However, having Commons alone still does not create a working JPA repository or MongoDB repository. The application needs the store module, configuration, and related dependencies.

Likewise, a BOM does not automatically:

- Install a database or establish a connection.
- Generate entities, mappings, or repository interfaces.
- Enable auditing and provide current-user information.
- Configure application packaging plugins.

These are responsibilities separate from version selection.

### 3.3. A BOM Promotes Consistency but Can Still Be Overridden

A project can import the right BOM yet still declare an explicit version for Commons afterward. When that happens, the final graph may no longer use the full version set from the train as intended.

```xml
<!-- Example to reconsider: explicitly pinning a single module. -->
<dependency>
    <groupId>org.springframework.data</groupId>
    <artifactId>spring-data-commons</artifactId>
    <version>PINNED_COMMONS_VERSION</version>
</dependency>
```

What must be evaluated is **the final resolved version and the source determining that version**, not merely whether the text `spring-data-bom` appears in the build.

## 4. Spring Boot Manages a Broader Set of Dependencies

### 4.1. Three Easily Confused Artifacts

| Component | Role |
| --- | --- |
| `spring-boot-starter-data-jpa` or corresponding starter | A convenient set of dependencies for a group of features. |
| `spring-boot-dependencies` | A BOM managing many dependencies across the Boot ecosystem, including the Spring Data set matching that Boot release line. |
| `spring-boot-starter-parent` | A Maven parent providing dependency management along with build defaults and plugin management. |

Starters help select the libraries needed. BOMs help select versions. The parent also participates in inherited build configuration. These three roles are related but not interchangeable.

### 4.2. The Decision Chain When Following Boot

In an application following Boot's default dependency set, the versioning policy can be read as follows:

```mermaid
flowchart TD
    BV[Selected Spring Boot version] --> BB[spring-boot-dependencies]
    BB --> SD[Managed Spring Data version set]
    SD --> C[spring-data-commons]
    SD --> J[spring-data-jpa]
    SD --> M[spring-data-mongodb]
    BB --> SF[Managed Spring Framework]
    BB --> OTHER[Many other infrastructure libraries]
```

The diagram describes version-management relationships. It does not mean every artifact at the bottom of the diagram will be downloaded into the application.

For a typical Boot application, a sensible starting point is to use the Boot-managed dependency set and avoid pinning explicit versions for Spring Data modules that are already managed. When an update is needed, first check whether an appropriate Boot release provides the desired library set.

### 4.3. Do Not Use the Boot Version for Spring Data Artifacts

A common configuration mistake is using `${spring-boot.version}` as the version for `spring-data-commons`. The Boot version identifies Boot artifacts, not a universal version shared by every library in the ecosystem.

```text
Boot version     -> selects the managed dependency set
Spring Data BOM  -> determines Spring Data module versions
Module version   -> selects a specific artifact
```

Similarly, the version of a driver, Hibernate, or a Maven plugin must not be inferred by copying the Spring Data version.

## 5. Maven with Spring Boot: Two Common Setups

### 5.1. Inheriting from `spring-boot-starter-parent`

If the project is not constrained by another parent, the configuration can start as follows:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>CONFIRMED_BOOT_VERSION</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>orders</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-data-jpa</artifactId>
        </dependency>
    </dependencies>
</project>
```

This is a skeleton illustrating dependency management, not the complete configuration of a runnable application. You need to choose an appropriate Java version, add a driver, and configure data access for the environment; if packaging a Boot application is required, configure the appropriate plugin.

The key point is that the starter has no `<version>` of its own. The version set comes from the parent. There is no need to declare `spring-data-commons` directly just because the application has repositories: the store module usually already pulls Commons in transitively.

Using Commons directly in a library is a different case. When a library intentionally exposes or uses the Commons API, declaring a direct dependency can make the build contract explicit, though the version should still come from the chosen management source.

### 5.2. Keeping an Enterprise Parent and Importing the Boot BOM

Maven allows only one direct parent. If a project needs to inherit from an enterprise parent, you can keep that parent and import `spring-boot-dependencies`.

```xml
<properties>
    <spring-boot.version>CONFIRMED_BOOT_VERSION</spring-boot.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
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

This snippet is placed into an existing POM rather than replacing the entire POM. Importing the BOM brings dependency management into Maven's effective model, but does not inherit the full build configuration and plugin management of `spring-boot-starter-parent`.

Therefore, review what the enterprise parent already manages and configure missing parts separately—such as the compiler or the Boot plugin if the project needs them. Do not assume that importing the BOM automatically configures `spring-boot-maven-plugin`.

### 5.3. Properties When Inheriting a Parent vs. Importing a BOM

When inheriting a parent, certain properties published by the parent can be used to customize versions via Maven's inheritance mechanism. Property names must be verified against the exact Boot release line in use.

When only importing a BOM, do not assume that declaring a property with the same name in the application POM will replace every value interpolated inside that BOM. Importing dependency management is not equivalent to inheriting the full property structure of a parent.

This is why an override guide written for `spring-boot-starter-parent` may not work as-is in a project that only imports `spring-boot-dependencies`. Inspect the effective POM to see what actually takes effect.

## 6. Gradle: Identifying Which Mechanism Manages Dependencies

### 6.1. Do Not Equate the Boot Plugin with Dependency Management

In Gradle, the Boot plugin serves Boot application build capabilities. Applying the Boot plugin should not be interpreted to mean that all dependencies are automatically managed across every build configuration.

Two common ways to use Boot's version set are:

| Approach | Core mechanism |
| --- | --- |
| The `io.spring.dependency-management` plugin combined with the Boot plugin | The dependency-management plugin enforces dependency management; when integrated in a supported configuration, Boot's BOM set is applied. |
| Gradle's native BOM support | Declaring the Boot BOM with `platform(...)` in the appropriate configuration. |

There is no need to put both into a single basic example. If a project already combines multiple mechanisms, read their actual rules rather than relying on the order visible in the build file.

### 6.2. Groovy DSL Example Using a Native BOM

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

def bootVersion = providers.gradleProperty('springBootVersion').get()

dependencies {
    implementation platform(
        "org.springframework.boot:spring-boot-dependencies:${bootVersion}"
    )

    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
}
```

The `springBootVersion` property must be supplied via the project's Gradle configuration or a build parameter. The example focuses on dependency management and therefore does not configure the Boot plugin, driver, or application packaging tasks.

With the Java plugin's `implementation`, this configuration's dependencies and constraints participate in corresponding classpaths according to configuration relationships. If custom configurations are used, ensure the BOM takes effect wherever resolution occurs. Having the BOM in one configuration does not mean every custom configuration inherits it automatically.

If the project also uses the Boot plugin, choose the plugin version and BOM according to the same project versioning policy. Do not let the plugin be upgraded in one place while the BOM stays pinned in another without noticing.

### 6.3. `platform` Does Not Mean Forcing Every Version

`platform(...)` introduces version constraints from the BOM into Gradle resolution. The final outcome is still influenced by other dependencies, constraints, rules, and resolution policies.

`enforcedPlatform(...)` has stronger enforcement behavior. It is not a semantically equivalent change; especially for a library published for other projects to consume, forcing versions can affect consumers.

Do not swap `platform` for `enforcedPlatform` just to make a dependency report look uniform. First identify the source of any conflict and decide on the intended versioning policy.

## 7. Without Spring Boot: Importing the Spring Data BOM Directly

A library or application can use Spring Data without using Boot. In that case, the Spring Data BOM is the appropriate tool for managing the Spring Data module set.

Example POM snippets for a library that only needs Commons APIs:

```xml
<properties>
    <spring-data.train.version>CONFIRMED_TRAIN_VERSION</spring-data.train.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>${spring-data.train.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-commons</artifactId>
    </dependency>
</dependencies>
```

If JPA, MongoDB, or another store is needed, declare the corresponding module instead of expecting Commons to supply implementations itself. Dependencies such as drivers, persistence providers, and Spring Framework configuration must be aligned with the chosen module.

In Gradle, the corresponding idea is placing `org.springframework.data:spring-data-bom` into `platform(...)`, then declaring the needed modules without pinning separate versions. The Spring Data BOM focuses on the Spring Data set; it does not replace Boot's broader ecosystem-management role.

For non-Boot projects, choosing the Java baseline, Spring Framework, drivers, and other components is the responsibility of the project's configuration. The build being able to download artifacts does not prove those choices are compatible at runtime.

## 8. When Multiple Sources Determine a Version

### 8.1. Maven: Dependency Management and Dependency Resolution

Two processes must be distinguished:

- **Dependency management** provides or coordinates versions and certain dependency attributes.
- **Dependency resolution** constructs the final dependency graph based on declarations, transitive relationships, and Maven rules.

Some useful rules when reading a Maven build:

| Situation | How to interpret |
| --- | --- |
| Direct dependency declares a version | That direct version no longer simply defaults to the BOM. |
| Current POM declares a specific management entry | A direct management entry can override values from an imported BOM according to Maven rules. |
| Multiple imported BOMs at the same level manage the same artifact, with no higher-priority declaration | Import order can decide; in conflicts among such imports, the first declaration takes precedence. |
| Parent, nested BOMs, and management in child POMs exist | Read the effective POM; do not infer from a single XML snippet alone. |
| Ordinary transitive dependency conflict | Maven applies mediation such as nearest definition; dependency management can still alter the chosen version. |

Do not apply a "last BOM always wins" rule to Maven. Nor should Maven's precedence rules be applied across all Gradle builds.

### 8.2. Gradle: Inspect Both Configurations and Constraints

In Gradle, the final version can be influenced by:

- Directly declared dependencies and transitive dependencies.
- A BOM applied via `platform` or `enforcedPlatform`.
- Constraints, strict versions, forces, or resolution rules.
- The dependency-management plugin if applied.
- Lockfiles or project dependency-locking policies.

A version catalog helps centralize coordinates or aliases, yet does not by itself prove every dependency in the graph is synchronized. For example, if a catalog defines an alias for Commons with a separate version, it can still introduce a version requirement that differs from the BOM.

Therefore, ask: "In which configuration is this artifact resolved, to which version, and by which source was it decided?" Looking only at a version string written in one config file can miss the actual outcome.

### 8.3. A Single Version Line Can Still Be Wrong

Build tools usually select one version of a module for a resolved classpath. Thus, seeing exactly one `spring-data-commons` entry in a report is not enough to conclude the classpath is compatible.

The JPA module might belong to one train while Commons was forced to a different version. Only one version of Commons is selected, yet it may be a version incompatible with the JPA module.

The goal to verify is **an intentional and compatible version set**, not merely "no two lines with the same artifact name."

## 9. Overriding Versions: Choosing the Right Scope of Change

### 9.1. Clarify the Need First

Suppose the project team needs a bug fix in Spring Data. Different remediation paths have different scopes of impact:

| Approach | Scope of impact | What to evaluate |
| --- | --- | --- |
| Upgrade to an appropriate Boot release within project policy | Updates the Boot-managed dependency set. | Changes in Boot and related components, Java baseline, and application testing. |
| Override the Spring Data set by train | Coordinates updates across Spring Data modules. | Compatibility with current Boot, Framework, store, and driver. |
| Override a single module | Replaces part of a managed set. | Whether the module remains compatible with the rest; why can the set not be upgraded together? |

Not every change requires upgrading the entire application. However, a single-module override needs a concrete rationale and evidence of compatibility, because it is more likely to skew the module set.

### 9.2. Understanding Train Overrides Correctly

If you must use a train different from the one Boot manages, clearly identify the build's override mechanism:

- With the Boot Maven parent, check the properties or configuration points supported by that parent release line.
- With Maven using only an imported BOM, organize `dependencyManagement` according to precedence rules and inspect the effective POM.
- With Gradle, select the mechanism matching the dependency-management plugin or native BOM in use.

Do not copy a property name from a guide for another Boot release line and assume the override succeeded. Nor should you add a second BOM just to try your luck with declaration order.

After making changes, verify that the Spring Data modules actually resolve to the desired set. Upgrading the whole train coordinates internal Spring Data compatibility, yet compatibility with the ecosystem outside the train must still be evaluated.

### 9.3. Overrides Do Not Add Capabilities Unsupported by the Store

Suppose the code uses a repository return type that the current module does not support. Upgrading Commons alone does not turn a store module into an implementation of that capability.

Likewise, upgrading a train does not automatically add auditing configuration, convert a SQL query into MongoDB's query language, or change a store's transaction model. Versions, API capabilities, and feature configuration are separate dimensions to examine during diagnosis.

## 10. Inspecting Resolved Dependencies in a Real Project

The commands in this section are examples for learners to inspect their own builds. Choose Maven or Gradle matching the project, use the wrapper if provided by the project, and inspect the exact classpath where the error occurs.

### 10.1. Maven

View Spring Data modules in the dependency tree:

```shell
mvn dependency:tree "-Dincludes=org.springframework.data:*"
```

View the effective POM after Maven combines parents, properties, and dependency management:

```shell
mvn help:effective-pom
```

The two commands answer different questions:

| Output | Primary question |
| --- | --- |
| Dependency tree | Which artifacts participate in the graph and which versions are selected? |
| Effective POM | Which management declarations and configurations are actually in effect? |

Depending on the plugin's verbosity and options used, the tree report may also display dependencies omitted due to conflicts. If information is missing, use the appropriate display mode for that tool version.

### 10.2. Gradle

For a Java project using the wrapper, you can inspect the runtime classpath:

```shell
./gradlew dependencies --configuration runtimeClasspath
```

Then inspect the reason Commons was selected:

```shell
./gradlew dependencyInsight --dependency spring-data-commons --configuration runtimeClasspath
```

On Windows, use the corresponding wrapper such as `gradlew.bat`. In multi-project builds, select the exact project containing the failing application or library. If the failure occurs during compilation or testing, inspect the corresponding configuration such as `compileClasspath` or `testRuntimeClasspath` rather than assuming the main application runtime explains every case.

`dependencyInsight` is useful because it shows the paths and selection reasons for a version. A report can reveal that Commons was introduced via the store module while the final version was bumped or forced by another declaration.

### 10.3. Recording Results Sufficiently for Cross-Checking

A dependency audit checklist can track the following details:

| Component | What to determine |
| --- | --- |
| Spring Boot | Active version or management source. |
| Spring Data BOM | Which train is in effect, if used. |
| Commons and store module | Actual resolved version of each relevant module. |
| Spring Framework and store libraries | Do they belong to a compatible set for the project's choices? |
| Overrides | Which direct declaration, property, other BOM, or rule is taking effect? |
| Classpath | Compile, runtime, test, or which custom configuration is being inspected? |

You do not need to list hundreds of dependencies to understand an initial conflict. Start with the artifacts tied to the error, then expand based on evidence.

## 11. Practice Scenario: Repository Fails After Adding Commons Directly

### 11.1. Sequence of Events

A Boot application has `spring-boot-starter-data-jpa` without an explicit version. Repositories run normally. Later, a developer adds `spring-data-commons` directly with a version copied from another example to use a new API.

After the change, the application throws `NoSuchMethodError` when initializing repositories.

Do not immediately conclude that Spring Data has a bug or that entity mappings are wrong. The recent version change is a testable hypothesis.

### 11.2. Analysis Approach

1. Identify the class and method named in the error to see the caller and callee.
2. Check the actual Commons version on the classpath where the error occurs.
3. Check the actual JPA module and the Spring Data set Boot manages.
4. Verify whether the direct Commons declaration altered the version from the managed set.
5. Determine which version the new API truly requires and whether a compatible solution exists on the current Boot release line.

If the direct dependency is unnecessary, you can remove that declaration to fall back to the managed transitive dependency. If the project needs a direct declaration for build-contract clarity, you can keep the artifact while removing the explicit version to use shared management—provided the required API exists in the selected version.

If the API requires a newer version set, decide whether to upgrade Boot or coordinate an upgrade of Spring Data along with related components. Do not fix it by chaining more pins onto JPA, Framework, and other artifacts until the first error happens to disappear.

### 11.3. Verification After Fixing the Version Policy

Re-inspecting the dependency graph confirms the build uses the intended version set. Afterward, tests should target the features the application actually uses, such as:

- Starting the application context and repositories for the exact store.
- Saving and reading an object through the primary mapping path.
- Running derived queries or declared queries meaningful to the application.
- Checking pagination, projections, or auditing if the upgrade affects them.
- Checking transactions and concurrency handling if the change impacts that behavior.

Successful compilation confirms only partial compatibility. A mapping or query change may surface only when running against the appropriate database.

## 12. Choosing the Management Source by Project Type

| Project | Appropriate starting point | What to avoid |
| --- | --- | --- |
| Boot application using Maven, no other required parent | Boot parent and appropriate starters. | Assigning separate versions to individual Spring Data modules already managed. |
| Boot application using Maven with an enterprise parent | Import the Boot BOM; review build configuration provided by the parent. | Assuming importing the BOM inherits all plugin management from the Boot parent. |
| Boot application using Gradle | Choose an appropriate dependency-management mechanism or use the native Boot BOM. | Assuming merely applying the Boot plugin suffices across all configurations. |
| Spring Data project without Boot | Spring Data BOM for the Spring Data module set, managing related platforms separately. | Expecting the Spring Data BOM to replace all responsibilities of Boot. |
| Library using Commons APIs | Declare needed dependencies; define compatibility scope for library consumers. | Accidentally imposing an enforced version policy that consumers do not expect. |

In multi-module projects, place shared policies in a central management location suited to the build structure. Each module must still declare the dependencies it actually needs; centralized version management does not replace clear dependency boundaries between modules.

## 13. Self-Check Exercises

### Question 1: BOM Imported, Yet Repositories Do Not Work

A project imports only `spring-data-bom` without declaring Commons or a store module. Why does it not yet have data-access capability?

**Hint:** A BOM is version management. Actual dependencies, store implementations, drivers, and runtime configuration must be provided separately.

### Question 2: Modules Do Not Share the Same Version String

A BOM manages modules using version strings that are not completely identical. Do they need to be changed so they all match?

**Hint:** Do not change them just to make version strings match. Determine whether they belong to the exact set managed by the BOM; train version and individual artifact version are not the same concept.

### Question 3: Maven Shows Two BOMs

The POM imports both the Boot BOM and the Spring Data BOM. Can we conclude the desired train is in effect?

**Hint:** Not yet. Check precedence rules, the effective POM, resolved versions, and any other management declarations or direct versions.

### Question 4: Gradle Shows Only One Commons

The runtime report shows only one version of Commons. Is that enough to confirm compatibility with the store module?

**Hint:** Not yet. Cross-check the selected version against the store module and the train or Boot policy, and check why that version was chosen.

### Question 5: Upgrading Commons to Get a Repository Feature

A new Commons API exists in a higher version. Should Commons be pinned separately right away?

**Hint:** First determine whether the store module supports that capability, which version set coordinates with it, and whether the project should upgrade at the Boot, train, or module level. An API existing does not mean the entire execution path is ready.

When reading a build that uses Spring Data, connect three questions: **who selects the version set, what set did the build tool resolve, and is that set suitable for the application's runtime**. The release train, Spring Data BOM, and Boot dependency management each help answer parts of this chain; none of them replaces understanding the datastore module and actual application behavior.
