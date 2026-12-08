# Version Constraints, BOMs, and Version Management Platforms

In a Java project, multiple libraries may depend on the same underlying modules. A web library might require Jackson, a logging library might pull in another Jackson module, and the application itself declares Jackson directly. If each component picks a version independently, the dependency graph can end up with multiple conflicting requests for the same module. Gradle must resolve that conflict, and the final version is sometimes not the version the team wants to standardize on.

Gradle provides **dependency constraints**, **platforms**, and the ability to import a **Maven BOM** to manage related versions. These mechanisms help teams set rules for the dependency graph, align a group of libraries, and share version policies across multiple modules. To use them properly, you need to understand how each mechanism influences dependency resolution.

## 1. Why Centralize Version Management?

Suppose an application uses Spring, Jackson, and JUnit. One dependency may request Jackson 2.15, another 2.16, while the application module directly declares 2.17. Without a shared rule, the result depends on requests across the entire graph and Gradle's conflict resolution rules.

Some common issues:

- **Misalignment:** modules belonging to the same library suite are resolved to incompatible versions.
- **Harder upgrades:** updating a library suite requires finding many declarations across multiple projects.
- **Reduced reproducibility:** dynamic versions or changing transitive dependencies can cause builds to yield different results over time.
- **Harder to explain:** when a dependency gets a different version from the initial declaration, the team struggles to find which source requested that version.
- **Security risk:** an indirect dependency may remain on an old vulnerable version if the team lacks an explicit upgrade policy.

Centralized version management lets you state rules once and apply them consistently to the required configurations or projects. In Gradle, you can use dependency constraints per project, create a Gradle platform, or import a Maven BOM published by a library vendor.

## 2. How Does Gradle Resolve Dependency Versions?

When Gradle resolves a configuration, it builds a dependency graph from direct dependencies and transitive dependencies. Multiple nodes in the graph can request the same module while specifying different versions.

For example, the application declares:

```groovy
dependencies {
    implementation 'com.example:reporting-client:1.0.0'
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.1'
}
```

Suppose `reporting-client` also depends on `jackson-databind:2.16.2`. When resolving the graph, Gradle evaluates both requests. By default, Gradle typically selects the higher version among the requested versions, unless constraints, rich versions, rules, or other mechanisms alter the outcome.

This means the version written in a dependency declaration is not always the final version selected. A dependency declaration states a request; the actual outcome is determined when Gradle resolves the entire graph.

You can inspect the dependency graph with:

```bash
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
./gradlew dependencies --configuration runtimeClasspath
```

`dependencyInsight` focuses on a single module and helps view version requests, the reason a version was chosen, and the dependency paths pulling that module in. `dependencies` displays the graph of the specified configuration.

## 3. What Is a Dependency Constraint?

A **dependency constraint** is a rule that sets a version limit or preference for a module when that module appears in the dependency graph. A constraint does not add that module to the graph by itself.

Example:

```groovy
dependencies {
    constraints {
        implementation('com.fasterxml.jackson.core:jackson-databind:2.17.1') {
            because 'Use the approved Jackson version across this application.'
        }
    }
}
```

The configuration above states that if `jackson-databind` appears in the `implementation` configuration, its version should be resolved according to this constraint. If no dependency requests `jackson-databind`, the constraint alone does not cause Gradle to download that module.

This is a critical distinction between a dependency and a constraint:

| Declaration | Adds module to graph? | Role |
|---|---|---|
| `implementation('group:module:version')` | Yes | Requests using the module in the corresponding configuration |
| `constraints { implementation('group:module:version') }` | No | Sets a version rule if the module appears |
| `platform('group:bom:version')` | Adds the platform to the graph; the platform's constraints affect related modules | Imports a set of version rules |

Constraints are useful when you want to control transitive dependencies as well without modifying the declarations of the library that pulled them in.

## 4. Types of Version Rules in Gradle

Gradle supports rich version constraints to express how strict or preferred a version is.

### `require`: Minimum Required Version

A standard version declaration inside a constraint typically means requiring that version or higher during resolution. Example:

```groovy
dependencies {
    constraints {
        implementation('org.apache.commons:commons-text:1.10.0')
    }
}
```

If another dependency requests `commons-text:1.12.0`, Gradle can select the higher version that satisfies the requirement. This is suitable when the team wants to set an approved minimum level.

You can write it explicitly:

```groovy
dependencies {
    constraints {
        implementation('org.apache.commons:commons-text') {
            version {
                require('1.10.0')
            }
        }
    }
}
```

### `strictly`: Restricting Allowed Versions

`strictly` imposes a stricter requirement. If an exact version is used, Gradle must select that exact version; if a range is used, the selected version must fall within the allowed range.

```groovy
dependencies {
    constraints {
        implementation('org.apache.commons:commons-text') {
            version {
                strictly('[1.10.0, 2.0)')
            }
            because 'Avoid versions outside the supported major release line.'
        }
    }
}
```

In this example, the version must be at least `1.10.0` and less than `2.0`. If the graph contains only requests that cannot satisfy the strict constraint, dependency resolution can fail rather than silently picking a disallowed version.

Use `strictly` when the restriction is a mandatory policy, such as needing to avoid an incompatible major version. Do not use strict constraints for every library if the team still wants the dependency graph to upgrade flexibly.

### `prefer`: Preferred Version

`prefer` states which version should be chosen when other requests do not require choosing a different version:

```groovy
dependencies {
    constraints {
        implementation('com.google.guava:guava') {
            version {
                prefer('33.2.1-jre')
            }
        }
    }
}
```

This is a soft preference. A stronger request in the graph can cause Gradle to select a different version. Use `prefer` when you want to set a default while still allowing resolution to consider other requests.

### `reject` and `rejectAll`

You can exclude one or more unacceptable versions:

```groovy
dependencies {
    constraints {
        implementation('com.google.guava:guava') {
            version {
                prefer('33.2.1-jre')
                reject('32.0.0-jre')
                reject('32.0.1-jre')
            }
            because 'These releases are excluded by the dependency policy.'
        }
    }
}
```

`reject` excludes a specific version or a pattern/range using Gradle version syntax. `rejectAll()` rejects all versions within a rich constraint, usually meaningful only when combined with other conditions and must be used carefully.

### Quick Comparison

| Rule | Meaning | Strength |
|---|---|---|
| `require` | Requires version or compatible minimum | Mandatory as a requirement, allows upgrading to higher versions |
| `strictly` | Allows only the specified version or range | Strict constraint |
| `prefer` | Prefers version when possible | Soft, can be overridden by other requests |
| `reject` | Excludes unusable versions | Prohibits the specified versions |
| `because` | Records the reason for the constraint | Explanatory metadata, does not itself change version selection |

## 5. What Is a Maven BOM?

A **BOM (Bill of Materials)** is a Maven artifact, usually with `pom` packaging, containing a list of version-managed dependencies inside its `dependencyManagement` section.

Maintainers of a library ecosystem often publish a BOM so modules within the same ecosystem use versions tested for mutual compatibility. For example, Spring Boot publishes a BOM managing versions of many Spring modules and related libraries.

A BOM conceptually looks like this:

```xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.platform</groupId>
  <artifactId>example-bom</artifactId>
  <version>1.0.0</version>
  <packaging>pom</packaging>

  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.10.2</version>
      </dependency>
      <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.17.1</version>
      </dependency>
    </dependencies>
  </dependencyManagement>
</project>
```

Entries in `dependencyManagement` manage default versions for dependencies when a project declares usage of them. Importing a BOM itself does not mean every library in the BOM is added to the application. The project still must declare the dependencies it actually needs.

This lets a BOM both supply a shared version policy and avoid pulling in unused libraries.

## 6. Importing a Maven BOM in Gradle with `platform()`

Gradle can consume a Maven BOM as a platform using the `platform()` function.

Example using the Spring Boot BOM:

```groovy
dependencies {
    implementation(platform('org.springframework.boot:spring-boot-dependencies:3.3.5'))

    implementation('org.springframework.boot:spring-boot-starter-web')
    implementation('org.springframework.boot:spring-boot-starter-validation')
    testImplementation('org.springframework.boot:spring-boot-starter-test')
}
```

The `spring-boot-dependencies` BOM supplies constraints/version management for dependencies listed in the BOM. The starters are declared separately to bring them into the graph. As a result, Spring modules and libraries managed by the BOM can use compatible versions aligned to the Spring Boot release set.

You can import another library's BOM the same way:

```kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:2.17.1"))

    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("com.fasterxml.jackson.core:jackson-core")
    implementation("com.fasterxml.jackson.core:jackson-annotations")
}
```

Declared dependencies do not need to repeat versions when the BOM provides matching constraints. When Gradle resolves the graph, the platform contributes version rules to version selection.

### What Does `platform()` Mean?

`platform()` tells Gradle to treat the component as a platform. For a Maven BOM, Gradle reads dependency management and turns the version management entries into dependency constraints.

The platform is added to the configuration as a special dependency, while its constraints apply to matching modules that appear in the graph. It does not automatically add all managed libraries to the graph.

### How Does `enforcedPlatform()` Differ?

Gradle also has `enforcedPlatform()`:

```groovy
dependencies {
    implementation(enforcedPlatform('org.springframework.boot:spring-boot-dependencies:3.3.5'))
}
```

`enforcedPlatform()` enforces versions from the platform more strongly and can override other versions in the dependency graph. These forced rules can propagate to consumers when the component is published, reducing the version control of applications using the library.

Therefore:

- Prefer `platform()` for most standard version management cases.
- Use `enforcedPlatform()` when you genuinely need to force a set of versions and understand the impact on the entire graph.
- For libraries published for many other applications to consume, be cautious about exporting an enforced platform because it can force consumers' dependencies to match the library's choices.

## 7. Creating Your Own Gradle Platform with `java-platform`

If an organization has multiple projects that need to follow an internal version set, you can create a dedicated project for managing dependency constraints using the Java Platform Plugin.

Example structure:

```text
inventory-system/
├── settings.gradle.kts
├── dependency-platform/
│   └── build.gradle.kts
├── inventory-core/
│   └── build.gradle.kts
└── inventory-api/
    └── build.gradle.kts
```

Include the platform project in the build:

```kotlin
// settings.gradle.kts
rootProject.name = "inventory-system"
include(":dependency-platform", ":inventory-core", ":inventory-api")
```

Configure `dependency-platform/build.gradle.kts`:

```kotlin
plugins {
    `java-platform`
}

group = "com.example.platform"
version = "1.0.0"

dependencies {
    constraints {
        api("org.junit.jupiter:junit-jupiter:5.10.2")
        api("com.fasterxml.jackson.core:jackson-databind:2.17.1")
        api("com.fasterxml.jackson.core:jackson-core:2.17.1")
        api("com.fasterxml.jackson.core:jackson-annotations:2.17.1")
    }
}
```

This project is not a regular Java application. It produces a platform component containing constraints. The `api(...)` declarations inside the `constraints` block describe the modules and versions managed by the platform; they do not automatically add those libraries as runtime dependencies of the platform.

A module consuming the platform:

```kotlin
// inventory-api/build.gradle.kts
plugins {
    java
}

dependencies {
    implementation(platform(project(":dependency-platform")))

    implementation("com.fasterxml.jackson.core:jackson-databind")
    testImplementation("org.junit.jupiter:junit-jupiter")
}
```

When dependencies are declared without versions, Gradle takes the matching versions from the platform constraints brought into the configuration. The `inventory-core` module can use the same platform to receive the same policy.

### Importing an External BOM into an Internal Platform

An internal platform can also bundle vendor-published BOMs. When a platform project needs to declare a platform dependency, enable `allowDependencies()`:

```kotlin
plugins {
    `java-platform`
}

javaPlatform {
    allowDependencies()
}

dependencies {
    api(platform("org.springframework.boot:spring-boot-dependencies:3.3.5"))

    constraints {
        api("com.example:internal-client:2.4.0")
    }
}
```

This lets an organization combine version rules from an external ecosystem with internal constraints. Explicitly choose the BOM version and verify compatibility across imported library suites.

## 8. `api` and `implementation` When Applying a Platform

In a Java Library project, the dependency scope determines what information is exposed to the library's consumers.

Example:

```kotlin
plugins {
    `java-library`
}

dependencies {
    implementation(platform(project(":dependency-platform")))
    api("com.fasterxml.jackson.core:jackson-databind")
}
```

A platform declared in `implementation` serves the project's internal configuration. Consumers do not necessarily receive the platform constraints through the library's API dependencies.

If the library wants to expose the platform version policy to consumers, you can consider declaring the platform in `api`:

```kotlin
dependencies {
    api(platform(project(":dependency-platform")))
    api("com.fasterxml.jackson.core:jackson-databind")
}
```

This means consumers of the library also receive the platform constraints via published dependency metadata. Only do this if it is genuinely part of the dependency contract the library intends to share.

If the goal is for the final application to control all dependencies, you can have the application import the platform directly rather than forcing every consumer to receive the platform through an intermediate library.

## 9. Platforms and Version Alignment

A platform can manage versions of multiple related modules. This is especially useful for libraries published as multiple artifacts that need to share the same release train.

For example, Jackson has multiple modules:

- `jackson-core`
- `jackson-databind`
- `jackson-annotations`

A platform can set versions for all three modules to reduce the chance of mixing different versions. Similarly, the Spring Boot BOM manages many components across the Spring ecosystem and integrated libraries.

Version alignment can be understood through this diagram:

```mermaid
flowchart TD
    P[Platform / BOM] --> A[jackson-core]
    P --> B[jackson-databind]
    P --> C[jackson-annotations]
    A --> D[Dependency graph]
    B --> D
    C --> D
```

A platform does not mean all modules are always downloaded. It provides version rules for modules appearing in the graph. When an application uses only `jackson-databind`, Gradle needs only that module and its required transitive dependencies.

When you need to keep modules on the same release train even if some modules are pulled in from different dependency paths, a platform is an appropriate place to express those version relationships.

## 10. How Do Platforms, BOMs, Constraints, and Version Catalogs Differ?

These mechanisms can participate together in dependency management, yet each handles a different piece of the work.

| Mechanism | Primary Purpose | Automatically adds managed libraries? | Typical Scope |
|---|---|---|---|
| Dependency declaration | Requests using a module | Yes | One configuration of a project |
| Dependency constraint | Sets version requirements/limits for a module | No | Configuration or platform |
| Maven BOM | Collection of version management in a POM | No | Multiple projects using the same library ecosystem |
| Gradle platform | Supplies a set of dependency constraints | No, aside from the platform component itself | A project or multiple projects consuming the platform |
| Version catalog | Centralizes aliases and versions for build scripts to reference | Does not add automatically; an alias takes effect only when used in a dependency declaration | A build and builds configured with separate catalogs |
| Dependency locking | Records selected versions so later resolutions are more stable | No | Configurations with locking enabled |
| `resolutionStrategy.force` | Forces a version in resolution strategy | No | Resolution rules of a configuration |

A version catalog is very useful for avoiding repeating versions across multiple build scripts, yet a catalog itself does not replace a platform. If different modules declare different aliases or transitive dependencies pull in other versions, resolution still needs to apply dependency graph rules.

Version catalog example:

```toml
[versions]
jackson = "2.17.1"

[libraries]
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind", version.ref = "jackson" }
```

Used in a build script:

```kotlin
dependencies {
    implementation(libs.jackson.databind)
}
```

This declaration lets the module reference the version via an alias. If multiple modules need the same set of constraints, a platform may still be a more suitable choice to express shared policy, including for transitive dependencies.

## 11. Combining Platforms with Dependency Locking

Platforms and dependency locking complement each other:

- Platforms/constraints express which versions are required, preferred, or allowed.
- Dependency locking records the actual versions selected for configurations with locking enabled.

You can enable dependency locking in a build script:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

Then run a build task so Gradle writes the lock state for resolved configurations according to the locking configuration:

```bash
./gradlew build --write-locks
```

Lock files are created or updated depending on project configuration and resolved configurations. Lockfiles should be kept in version control when the team wants subsequent builds to use the same set of selected versions.

When updating a BOM or platform, selected versions may change. The team needs to inspect the lockfile diff, evaluate dependency changes, and commit the new lock state following the review process.

Locking does not replace constraints. The lockfile stores selected results; constraints continue to express the version policy the build wants to apply. If an old lock state no longer satisfies a new constraint, Gradle may need the lockfile updated or report a resolution error depending on the situation.

## 12. When to Use `resolutionStrategy.force`?

Gradle can force a version using resolution strategy:

```groovy
configurations.configureEach {
    resolutionStrategy.force 'com.fasterxml.jackson.core:jackson-databind:2.17.1'
}
```

`force` is a mechanism that intervenes directly in resolution outcomes. It can be useful as a temporary workaround when you need to force a specific module in a configuration.

However, when the goal is to express a version policy that is explainable, reusable, and publishable, dependency constraints or platforms are usually clearer. They let you state required versions, strict versions, preferred versions, rejected versions, and the reason for the constraint.

Avoid scattering many `force` rules across build scripts. Such rules can be hard to trace, hard to coordinate with platforms, and surprising to other projects. If forced to use one, limit its configuration scope, document the reason clearly, and check dependencyInsight to understand the result.

## 13. How to Check the Actual Selected Version

After declaring constraints or a platform, do not just look at the build script and assume Gradle selected the right version. Inspect the dependency graph.

Example:

```bash
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
```

This command helps answer:

- Which dependencies request the module?
- How many versions are requested?
- Which version was selected?
- Which constraints or platforms influenced the outcome?
- Were any versions rejected or substituted?

You can view the full graph:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

If the project uses multiple configurations, inspect the relevant configuration: `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`, or plugin-specific configurations. Versions can differ across configurations if dependencies and constraints are declared in different scopes.

When investigating compatibility issues, inspect transitive dependencies and the paths pulling the module into the graph as well. A version not appearing directly in `build.gradle` does not mean it does not affect the application.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| A constraint automatically adds a dependency to the project | A constraint takes effect only when the module appears in the graph. |
| Importing a BOM downloads every library in the BOM | A BOM provides version management; the project still declares the libraries it needs. |
| The version written in a dependency declaration is always the final version | Gradle resolves the entire graph and may pick a different version per resolution rules. |
| `platform()` and `enforcedPlatform()` are the same | `enforcedPlatform()` imposes versions more strongly and can affect consumers. |
| A version catalog replaces a platform | A catalog centralizes aliases/versions; a platform groups constraints for the dependency graph. |
| A lockfile replaces a BOM | A lockfile records selected versions; a BOM/platform expresses version policy. |
| `force` is the standard fix for every conflict | `force` is a direct override tool; constraints/platforms usually express policy better. |
| Using a platform automatically puts every module onto the classpath | A platform provides only rules; dependencies must be declared separately if the project needs them. |

## 15. Roadmap for Introducing Centralized Version Management to a Project

An implementation process can follow these steps:

1. **Survey the dependency graph:** use `dependencies` and `dependencyInsight` to find modules with multiple versions or conflicts.
2. **Define the policy:** classify which versions must be aligned, which need only a minimum level, which must be rejected, and which require strict pinning.
3. **Choose the management source:** use a vendor's BOM if the ecosystem already provides a suitable BOM; use an internal Gradle platform if the organization needs extra custom constraints.
4. **Place constraints in the right scope:** decide whether constraints apply only inside the project or need to be exported to consumers.
5. **Combine with a version catalog where appropriate:** use aliases to reference direct dependencies, avoiding repeated versions in build scripts.
6. **Enable dependency locking if reproducibility is needed:** write and review the lockfile after updating platforms or dependencies.
7. **Inspect the graph after changes:** confirm actual versions and dependency paths are managed as intended.
8. **Update by release:** upgrade the BOM/platform intentionally, inspect dependency changes, and run appropriate checks.

Do not put every dependency into a platform right from the start. Begin with libraries that have clear version relationships or frequently cause conflicts, then expand as actual needs arise.

## 16. Principles to Remember

A dependency declaration adds a module to the graph; a dependency constraint guides the version if the module appears; a Maven BOM and a Gradle platform group many version rules into a reusable unit. `platform()` is usually the right choice to import a BOM; `enforcedPlatform()` is used when forcing versions is necessary and the impact on consumers is understood. The `java-platform` plugin lets organizations create their own platforms and publish their own constraint sets.

A version catalog manages aliases and versions referenced in build scripts, while dependency locking records selected version outcomes. These mechanisms complement one another. When diagnosing, use `dependencyInsight` and inspect the right configuration to see which version was actually selected and why. Sound version management keeps dependency graphs consistent, easy to upgrade, and easy to trace in Java projects using Gradle.
