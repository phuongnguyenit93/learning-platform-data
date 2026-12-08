# Aligning Libraries That Must Move Together as a Version Set

A Java application often uses multiple libraries belonging to the same ecosystem. For example, Jackson has modules for JSON, YAML, and Java 8 data types; Spring has many modules for context, web, transactions, and data; Netty is also split into multiple artifacts. These modules are typically released together along a mutually compatible version line.

If each module is declared with its own version in multiple places, a project can inadvertently combine versions that were never designed to work together. The build may still compile, yet at runtime it can hit `NoSuchMethodError`, `NoClassDefFoundError`, `ClassCastException`, or incompatible behavior. When upgrading, the team must also find and edit many configuration lines.

To solve that problem, build tools support mechanisms for managing a **unified version set**. In Gradle, the key mechanisms are *platforms* and *BOMs*. In Maven, the corresponding mechanism is a *Bill of Materials* imported via `dependencyManagement`. These mechanisms allow defining the versions of multiple related libraries in one place so modules across the project share a consistent version set.

## 1. Why do libraries need version alignment?

A large library is often split into smaller artifacts. Each artifact may be packaged and published independently, yet still depend on APIs or implementations of sibling artifacts from the same release line.

For example, an application uses two Jackson modules:

```text
application
   |
   +----> jackson-databind
   |
   +----> jackson-datatype-jsr310
```

`jackson-databind` provides JSON-to-Java object mapping. `jackson-datatype-jsr310` adds support for date/time types such as `LocalDate` and `LocalDateTime`. The two modules may require compatible internal or shared APIs.

If configured as:

```groovy
dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
    implementation 'com.fasterxml.jackson.datatype:jackson-datatype-jsr310:2.15.4'
}
```

then the project is requesting two modules from two different versions. They might still work in some cases, yet the team is taking on compatibility risk and must verify each version pair manually.

When a library publishes a BOM or platform, the vendor has published a set of versions tested or managed together. A project can adopt that set instead of picking individual versions by hand.

### Benefits of version alignment

- **Compatibility:** modules within the same ecosystem use versions designed to work together.
- **Centralized upgrades:** change the version set in one place instead of editing multiple modules.
- **Fewer conflicts:** transitive dependencies are governed by the platform/BOM constraints.
- **Easier review:** readers of the build file see which release train or BOM the project follows.
- **Build reproducibility:** combining an explicit version set with dependency locking ensures builds select the recorded graph.

## 2. What is a BOM?

BOM stands for *Bill of Materials*. In the Maven ecosystem, a BOM is typically an artifact with `pom` packaging whose primary content is a `dependencyManagement` section specifying versions and metadata for related dependencies.

A BOM can manage many artifacts:

```text
jackson-bom:2.17.2
    |
    +---- jackson-databind:2.17.2
    |
    +---- jackson-core:2.17.2
    |
    +---- jackson-annotations:2.17.2
    |
    +---- jackson-datatype-jsr310:2.17.2
```

A BOM centralizes version information. It does not automatically add all artifacts to the application. Modules still declare the libraries their source code actually uses; the BOM tells the build tool which versions to select for BOM-managed artifacts.

This point is critical: **managing versions and adding dependencies are two separate concerns**. Importing a BOM does not mean the application automatically pulls every library in the BOM onto the classpath.

## 3. Using a BOM in Gradle

Gradle supports Maven BOMs via platform dependencies. For Jackson, you can declare:

```groovy
dependencies {
    implementation platform('com.fasterxml.jackson:jackson-bom:2.17.2')

    implementation 'com.fasterxml.jackson.core:jackson-databind'
    implementation 'com.fasterxml.jackson.datatype:jackson-datatype-jsr310'
}
```

`platform(...)` imports dependency constraints from the BOM into the configuration. Afterward, Jackson dependencies can be declared without repeating the version on each line. Gradle uses those constraints to resolve versions for modules managed by the BOM.

If you use only certain Jackson modules, declare only those modules. There is no need to add every artifact in the BOM.

### BOMs and transitive dependencies

A dependency can pull in other modules via metadata. For example, `jackson-databind` can pull in `jackson-core` and `jackson-annotations`. When a platform/BOM provides constraints for those artifacts, Gradle can apply the constraints during dependency graph resolution, even when an artifact is pulled in transitively.

This is more effective than merely placing the same version on a few direct dependency lines. If another module introduces a different version into the graph, the platform's constraints still participate in version resolution.

### `platform` and `enforcedPlatform`

Gradle has two common ways to import a platform:

```groovy
dependencies {
    implementation platform('com.fasterxml.jackson:jackson-bom:2.17.2')
}
```

`platform(...)` adds constraints using standard platform semantics. It participates in version resolution alongside other dependencies and constraints in the graph.

```groovy
dependencies {
    implementation enforcedPlatform('com.fasterxml.jackson:jackson-bom:2.17.2')
}
```

`enforcedPlatform(...)` imposes the platform's versions more forcefully, even if other dependencies request different versions. Enforced constraints can affect consumers when propagated through published modules. Therefore, do not use `enforcedPlatform` as the default for shared libraries if you do not intend to impose versions onto consuming applications.

For final applications or build environments controlled by a single team, `enforcedPlatform` can be helpful when policy mandates a fixed version set. For libraries published to multiple consumers, a standard platform is usually more flexible.

## 4. Creating an internal platform in Gradle

Projects do not always have an external BOM that fits every need. An organization may need to align internal libraries or combine multiple external libraries into a tested set. Gradle supports creating a custom platform with the `java-platform` plugin.

Example build layout:

```text
commerce/
├── settings.gradle
├── dependency-platform/
│   └── build.gradle
├── app/
│   └── build.gradle
└── services/
    └── build.gradle
```

`settings.gradle`:

```groovy
rootProject.name = 'commerce'
include 'dependency-platform', 'app', 'services'
```

`dependency-platform/build.gradle`:

```groovy
plugins {
    id 'java-platform'
}

dependencies {
    constraints {
        api 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
        api 'com.fasterxml.jackson.core:jackson-core:2.17.2'
        api 'com.fasterxml.jackson.core:jackson-annotations:2.17.2'
        api 'com.fasterxml.jackson.datatype:jackson-datatype-jsr310:2.17.2'
    }
}
```

The `dependency-platform` project does not need to contain application source code. It describes constraints that other projects in the build can share.

In `app/build.gradle`:

```groovy
dependencies {
    implementation platform(project(':dependency-platform'))

    implementation 'com.fasterxml.jackson.core:jackson-databind'
    implementation 'com.fasterxml.jackson.datatype:jackson-datatype-jsr310'
}
```

In `services/build.gradle`:

```groovy
dependencies {
    implementation platform(project(':dependency-platform'))

    implementation 'com.fasterxml.jackson.core:jackson-databind'
}
```

Both modules share the same constraint set. When Jackson needs to be upgraded, the team updates the version in `dependency-platform` and verifies consuming modules.

### Constraints do not add libraries by themselves

In `java-platform`, the `constraints` block describes module versions. It does not cause every consuming module to automatically receive those artifacts onto its classpath. `app` still must declare `jackson-databind` if its source code uses it.

This separation allows the platform to specify version policy while each module declares the dependencies it actually needs.

## 5. Managing constraints and version policies in Gradle

A platform can use dependency constraints to prescribe versions. In large build logic, distinguish between several ways of specifying versions:

- **Required version:** the version declared in a dependency or constraint that participates in conflict resolution.
- **Preferred version:** a version preferred when possible, though another version may be chosen if the graph requires it.
- **Strict version:** permits only a specified version or set of versions; if unsatisfiable, resolution fails.
- **Rejected version:** a version not permitted to be selected.

Example of a strict constraint:

```groovy
dependencies {
    constraints {
        implementation('com.example:critical-library') {
            version {
                strictly '4.2.1'
            }
            because 'Application modules must use the same tested release'
        }
    }
}
```

`strictly` fits when no other version is acceptable. If too many strict constraints are used, upgrading or integrating new libraries can become difficult because conflicting version requests will cause resolution failures.

Ordinary constraints are usually sufficient to steer versions within a platform. Use `strictly`, `reject`, or forceful mechanisms only when backed by an explicit compatibility policy and when the team understands the impact across the entire dependency graph.

## 6. How does a version catalog differ from a platform/BOM?

A Gradle version catalog is typically declared in `gradle/libs.versions.toml`. It centralizes aliases, coordinates, and versions for reuse across build scripts.

For example:

```toml
[versions]
jackson = "2.17.2"

[libraries]
jackson-bom = { module = "com.fasterxml.jackson:jackson-bom", version.ref = "jackson" }
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind" }
jackson-jsr310 = { module = "com.fasterxml.jackson.datatype:jackson-datatype-jsr310" }
```

In the build script:

```groovy
dependencies {
    implementation platform(libs.jackson.bom)
    implementation libs.jackson.databind
    implementation libs.jackson.jsr310
}
```

Two distinct roles are at work here:

- The version catalog provides aliases and centralized coordinate/version management.
- The BOM imported via `platform(...)` provides constraints to align modules in the Jackson suite.

A version catalog alone does not guarantee all transitive dependencies in a library family are aligned. Declaring multiple aliases referencing the same version number specifies explicit versions for modules using those aliases, yet modules pulled in via metadata may still need constraints/platforms to be aligned consistently.

A version catalog and a platform can be used together. This is a common pattern to achieve both readable aliases and a version alignment policy.

## 7. Importing a Maven BOM in Maven

Maven supports BOMs through a dependency with `type` set to `pom` and `scope` set to `import`, placed inside `dependencyManagement`.

Example project POM:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>order-service</artifactId>
    <version>1.0.0</version>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.fasterxml.jackson</groupId>
                <artifactId>jackson-bom</artifactId>
                <version>2.17.2</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
        </dependency>
        <dependency>
            <groupId>com.fasterxml.jackson.datatype</groupId>
            <artifactId>jackson-datatype-jsr310</artifactId>
        </dependency>
    </dependencies>
</project>
```

Maven reads the BOM and applies managed versions for the matching dependencies. Actual dependencies are still declared in `<dependencies>` where the project uses them.

### `dependencyManagement` is not the same as `dependencies`

`dependencies` declares libraries the project needs. `dependencyManagement` defines how versions and scopes are managed when dependencies are declared.

For example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.17.2</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This snippet does not add Jackson to the classpath on its own. The child module or current POM must still declare:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
```

When a version is managed, the dependency can omit `<version>` and inherit the version from `dependencyManagement`.

## 8. Placing a BOM in a parent POM for multiple modules to share

In a multi-module Maven project, a BOM or managed versions can be placed in a parent POM. Child modules inherit that policy and declare only the dependencies they actually need.

Example structure:

```text
commerce/
├── pom.xml
├── domain/
│   └── pom.xml
├── infrastructure/
│   └── pom.xml
└── app/
    └── pom.xml
```

Parent POM:

```xml
<packaging>pom</packaging>

<modules>
    <module>domain</module>
    <module>infrastructure</module>
    <module>app</module>
</modules>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.17.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

In `domain/pom.xml`, if Jackson is needed:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
```

In `infrastructure/pom.xml`, if Java Time support is needed:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.datatype</groupId>
        <artifactId>jackson-datatype-jsr310</artifactId>
    </dependency>
</dependencies>
```

Both modules receive the same version policy from the parent POM. When upgrading the BOM, the team has a single central policy point to review.

## 9. Framework BOM or organization-managed platform?

Many frameworks provide official BOMs. For instance, Spring Boot provides a BOM managing dependencies that the Spring Boot ecosystem tests together. A project can adopt a framework BOM as its version baseline, then add constraints for internal libraries or libraries outside the BOM's scope.

An organization can also create its own BOM/platform to:

- Align internal libraries published to a private repository.
- Curate a set of versions tested together.
- Combine version policies across multiple frameworks.
- Block versions known to have bugs or incompatibilities.
- Establish a shared convention across multiple projects.

Do not create a custom BOM merely to copy the version list from an official BOM without adding policy value. When a framework already provides an appropriate release train, using the official BOM avoids maintaining a duplicate version policy.

When combining multiple BOMs, determine which BOM owns the version of each artifact. If two BOMs manage the same library with different versions, the outcome can depend on the build tool's precedence rules and specific configuration. Inspect the effective model or resolved dependency graph rather than assuming BOMs stack harmlessly.

## 10. Version alignment does not mean every library shares the same version number

A unified version set does not mean every library in the application must carry the exact same version number. Jackson might use `2.17.2`, Spring Framework `6.1.x`, JUnit `5.11.x`, and the PostgreSQL driver `42.7.x`.

What needs alignment are **artifacts whose versions are coupled** according to a release train or vendor compatibility policy. A BOM captures that relationship by managing the version for each coordinate.

For example:

```text
Application platform
    |
    +---- Jackson family: 2.17.2
    |
    +---- Spring family: 6.1.14
    |
    +---- JUnit family: 5.11.3
    |
    +---- PostgreSQL driver: 42.7.4
```

Each family can have its own version. A platform/BOM does not force unrelated families onto one common number; it supplies the curated set of versions for each module.

## 11. Gradle platforms and Maven BOMs: similarities and differences

| Aspect | Gradle platform | Maven BOM |
|---|---|---|
| Common representation | `platform(...)` dependency or project using `java-platform` | POM with `dependencyManagement` |
| Purpose | Supplies dependency constraints and version policy | Manages versions/scopes for dependencies |
| Adding libraries to classpath | Does not automatically add every module in the platform | Does not automatically add every managed dependency in the BOM |
| Consuming from repositories | Can import Maven BOMs or Gradle platform metadata | Imports BOMs from repositories |
| Internal version set | Create a project with the `java-platform` plugin | Create a custom BOM POM |
| Inspecting results | `dependencies`, `dependencyInsight` | `dependency:tree`, effective POM |

Both systems share similar concepts, yet you should not assume every resolution detail behaves identically. When migrating build tools or publishing libraries for consumers using another tool, verify the published metadata and how consumers interpret the platform/BOM.

## 12. How do version catalogs, BOMs, and dependency locking work together?

These three mechanisms solve related yet distinct problems:

| Mechanism | Question it answers |
|---|---|
| Version catalog | How do we name and declare coordinates/versions centrally in Gradle? |
| Platform/BOM | How do we manage and align versions across a group of related artifacts? |
| Dependency locking | How do we record actual resolved versions so future builds reuse them? |

For example, a version catalog can declare aliases for a BOM and libraries. A platform imports the BOM to feed constraints into the graph. Dependency locking records the selected versions in each locked configuration.

None of these mechanisms completely replaces the others. A catalog does not automatically ensure transitive dependencies are aligned; a BOM does not necessarily lock the entire graph to an immutable result; locking does not replace the compatibility policy provided by a BOM.

## 13. Locking resolved versions in Gradle

Once a platform/BOM helps select the desired version set, a project can enable dependency locking to record resolution results.

In `build.gradle`:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

Then run a task that resolves configurations while instructing Gradle to write lock state:

```bash
./gradlew build --write-locks
```

Gradle creates or updates lock state for locked configurations that were resolved. By modern defaults, lock state is stored in `gradle.lockfile` at the project root; older builds may use per-configuration lockfiles under `gradle/dependency-locks/`.

When lock state is committed to the repository, subsequent builds can reuse the locked versions, reducing unexpected shifts in transitive dependencies. When upgrading a BOM or dependency, the team should intentionally update lock state and inspect the diff.

Dependency locking is especially helpful when using flexible version selectors, platforms with many transitive dependencies, or when reproducing results across developer workstations and CI. It does not replace a sound version policy.

## 14. Inspecting the actual selected versions

Do not look solely at a BOM declaration line and assume the entire graph is right. Inspect the dependency resolution outcome.

### Gradle: viewing the dependency tree

```bash
./gradlew :app:dependencies --configuration runtimeClasspath
```

This command prints the dependency graph of `runtimeClasspath`. Locate modules belonging to the same library family and verify they are at the expected versions.

### Gradle: finding why a version was selected

```bash
./gradlew :app:dependencyInsight \
  --dependency jackson-databind \
  --configuration runtimeClasspath
```

`dependencyInsight` explains where the dependency is requested from, which constraints influenced it, and why a version was selected. Substitute `jackson-databind` with the module you need to inspect.

### Maven: viewing the dependency tree

```bash
mvn dependency:tree
```

To filter for a specific dependency:

```bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-databind
```

### Maven: viewing the effective POM

```bash
mvn help:effective-pom
```

The effective POM shows configuration after Maven merges parent POMs, profiles, and `dependencyManagement`. This is useful for confirming whether a BOM or managed version is applied as intended.

## 15. Handling version conflicts

A dependency graph can contain multiple version requests for the same module:

```text
application
   |
   +---- library-A ----> jackson-core 2.15.4
   |
   +---- library-B ----> jackson-core 2.17.2
   |
   +---- platform -----> jackson-core 2.17.2
```

The build tool must resolve these requests using its mechanisms. Instead of guessing, follow these steps:

1. Identify the conflicting artifact and the configuration being resolved.
2. Inspect which modules request each version.
3. Identify which BOM/platform manages that artifact.
4. Check for active constraints, strict versions, or overriding rules.
5. Select a compatible version set and update the BOM/platform at the policy owner's location.
6. Re-run `dependencyInsight` or `dependency:tree` to verify the outcome.
7. Run appropriate tests and update lock state if the project uses dependency locking.

Do not add an arbitrary version line to a failing module just to get the build passing. That can mask conflicts while making the project's overall version policy harder to understand.

## 16. Risks of decentralized version management

**Repeated version declarations.** Multiple modules write a library's version independently. When upgrading, one location can easily be missed.

**Uncontrolled dynamic versions.** Selectors like `1.+` or `latest.release` can resolve to different versions over time. This harms reproducibility and causes failures without source changes.

**Mixing incompatible release trains.** Modules in the same ecosystem may invoke internal or changed public APIs. Looking at individual version numbers alone is insufficient to know whether they are compatible.

**Overly forceful version imposition.** `enforcedPlatform` or strict constraints can force a transitive dependency onto a version incompatible with another consumer. Use them under a clear policy.

**Confusing catalogs with platforms.** A version catalog improves readability but does not replace a BOM or dependency constraints.

**Importing multiple BOMs without checking overlap.** Two BOMs may manage the same artifact. Identify which source owns the version and inspect resolution results.

## 17. Complete example with a Gradle multi-project build

Suppose a build has three modules—`app`, `domain`, and `integration`—all using several Jackson libraries. Create a `dependency-platform` project to manage the version set.

`settings.gradle`:

```groovy
rootProject.name = 'shop'
include 'dependency-platform', 'app', 'domain', 'integration'
```

`dependency-platform/build.gradle`:

```groovy
plugins {
    id 'java-platform'
}

dependencies {
    api platform('com.fasterxml.jackson:jackson-bom:2.17.2')
}
```

In this example, the internal platform imports the official Jackson BOM and propagates its constraints. If internal libraries also need management, constraints can be declared in the same platform:

```groovy
dependencies {
    api platform('com.fasterxml.jackson:jackson-bom:2.17.2')

    constraints {
        api 'com.example:company-json-adapter:1.8.0'
    }
}
```

Module `domain/build.gradle`:

```groovy
plugins {
    id 'java-library'
}

dependencies {
    api platform(project(':dependency-platform'))
    implementation 'com.fasterxml.jackson.core:jackson-databind'
}
```

Module `integration/build.gradle`:

```groovy
plugins {
    id 'java-library'
}

dependencies {
    implementation platform(project(':dependency-platform'))
    implementation 'com.fasterxml.jackson.datatype:jackson-datatype-jsr310'
    implementation 'com.example:company-json-adapter'
}
```

Module `app` can consume the internal modules and platform per project policy:

```groovy
plugins {
    id 'application'
}

dependencies {
    implementation platform(project(':dependency-platform'))
    implementation project(':domain')
    implementation project(':integration')
}
```

Here, `dependency-platform` owns the version set. Modules still declare the dependencies they actually use. When Jackson needs to be upgraded, the team updates the BOM in the platform, inspects the dependency graphs of the modules, and runs integration tests.

## 18. Complete example with a Maven multi-module build

Maven achieves a similar result via BOM import in the parent POM.

Root POM:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>shop-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>domain</module>
        <module>integration</module>
        <module>app</module>
    </modules>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.fasterxml.jackson</groupId>
                <artifactId>jackson-bom</artifactId>
                <version>2.17.2</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

POM for the `domain` module:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
```

POM for the `integration` module:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.datatype</groupId>
        <artifactId>jackson-datatype-jsr310</artifactId>
    </dependency>
</dependencies>
```

Modules inherit the version policy from the parent POM. When running Maven from the root, the reactor builds modules according to their dependency relationships. To confirm actual versions, run `mvn dependency:tree` in each module or `mvn help:effective-pom`.

## 19. Workflow for upgrading a library suite

When upgrading a release train, proceed in a controlled manner:

1. Identify the BOM/platform managing the libraries.
2. Read release notes and minimum Java requirements for the new version.
3. Update the BOM/platform version at the policy owner's location.
4. Re-resolve the dependency graph to detect conflicting constraints or modules pulled to unexpected versions.
5. Check `dependencyInsight` or `dependency:tree` for key artifacts.
6. Run unit tests, integration tests, and related build tasks.
7. Update dependency lock state if the project has locking enabled.
8. Review diffs to ensure version changes are properly scoped and do not expose unintended dependencies.

Do not upgrade a single module out of its version set if the vendor does not support it or the team has not verified compatibility. If an exception version is needed, document the reason clearly and test affected integrations.

## 20. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| Importing a BOM adds every library in the BOM to the application | A BOM manages versions; modules still declare the dependencies they actually need. |
| Every library in a suite must share the same version number | Each artifact can have its own version; a BOM defines a compatible version set. |
| A version catalog automatically aligns all transitive dependencies | A catalog centralizes aliases/versions; platforms/BOMs or constraints provide version alignment. |
| `platform(...)` and `enforcedPlatform(...)` are identical | An enforced platform imposes versions more strongly and can affect consumers. |
| Maven `dependencyManagement` adds dependencies automatically | It manages versions/scopes for dependencies declared elsewhere. |
| Dependency locking replaces a BOM | Locking records resolved versions; a BOM/platform defines version policy. |
| Having a BOM removes the need to check the dependency graph | Actual results must still be verified because other constraints or overlapping BOMs may exist. |
| You only need to fix the version in the failing module | Update the version set manager so modules share a unified policy. |

## 21. Principles to apply

- Use vendor-published BOMs/platforms when libraries belong to the same ecosystem and that BOM fits the project.
- Create an internal platform or BOM when the organization needs a tested, shared set of versions.
- Keep version policy ownership in one place; modules declare the dependencies they actually use.
- Combine Gradle version catalogs with platforms when both centralized aliases and alignment are needed.
- Use `enforcedPlatform` or strict constraints deliberately, as they can restrict consumers or cause resolution failures.
- Inspect the dependency graph after adding or upgrading a BOM.
- Use dependency locking when resolution results must remain fixed across builds.
- Do not treat a successful build as sole proof of runtime compatibility; run appropriate tests.

Aligning libraries under a unified version set lets a project manage compatibility at the ecosystem level rather than wrangling isolated dependencies piecemeal. Gradle platforms/BOMs and Maven BOMs establish a centralized version policy; version catalogs keep declarations readable; dependency locking makes resolved outcomes reproducible. Combining these mechanisms properly makes upgrading and maintaining dependencies far more controllable.
