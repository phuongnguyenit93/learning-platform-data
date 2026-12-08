# Fixed Versions, Version Ranges, and Dynamic Version Selectors

When declaring dependencies in Gradle, the version specification determines which library versions are allowed to participate in resolution. You can request a specific version, constrain within a range, or use a dynamic selector so Gradle locates a matching version at resolution time.

These three approaches offer different levels of control and stability. Fixed versions make builds more predictable; version ranges allow updates within a boundary; dynamic selectors automatically pick up newer versions but can cause results to change over time. To choose the right approach, you need to understand both the declaration syntax and the rules Gradle uses to resolve version conflicts across direct dependencies, transitive dependencies, and constraints.

## 1. Where Does a Dependency Version Live?

An external dependency is typically identified by coordinates consisting of group, module, and version:

~~~text
group:module:version
~~~

For example:

~~~text
org.apache.commons:commons-lang3:3.14.0
~~~

Where:

- **group** identifies the group or organization publishing the library.
- **module** is the module or artifact name.
- **version** is the requested version.

In Gradle Groovy DSL, a dependency can be declared as follows:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
~~~

In Gradle Kotlin DSL:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
~~~

Gradle uses this information to locate the module in configured repositories, read its metadata, and determine the dependencies that module requires. The version written in the build script is one input to the resolution request; the final outcome is also influenced by other dependencies, constraints, platforms, and resolution strategy rules.

One distinction to make: declaring a dependency states that the application needs that module; declaring a dependency constraint only places a rule on the version if the module appears in the graph. A constraint does not add a new module to the graph by itself.

## 2. Fixed Versions

A fixed version declares a specific version number, such as **3.14.0**:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
~~~

When reading the build script, developers can see the requested version without inferring it from a range or a dynamic selector.

### Advantages

- More predictable outcomes when rebuilding with the same dependency configuration.
- Easier to investigate bugs arising after a library upgrade.
- Code reviews can clearly spot version changes.
- Reduces the risk that a build today and a build tomorrow automatically select different releases simply because a repository gained a newer version.

### Limitations to Understand

A specific written version is still a **version request**. During conflict resolution, Gradle typically selects the highest version among compatible requests for the same module. Therefore, if a direct dependency requests **1.4.0** while a transitive dependency requests **1.6.0**, the resolved result may be **1.6.0**.

For example:

~~~kotlin
dependencies {
    implementation("com.example:client:1.0.0")
    implementation("com.example:shared-library:1.4.0")
}
~~~

Suppose **client:1.0.0** depends on **shared-library:1.6.0**. Both the direct request **1.4.0** and the transitive request **1.6.0** participate in resolution. Under default rules, Gradle typically selects **1.6.0** to resolve the conflict.

Therefore, do not equate these two concepts:

- **Declaring a fixed version:** the build script requests a specific version.
- **Strictly locking a version:** configuration forces the outcome to adhere strictly to an exact version or boundary.

If a strict boundary is needed, use a rich version constraint with **strictly**, or use dependency locking to record resolved versions.

## 3. Version Ranges

A version range lets Gradle choose a version falling within a boundary. The syntax commonly uses square brackets and parentheses to express inclusive or exclusive bounds.

| Syntax | Meaning |
|---|---|
| **[1.2,2.0)** | Greater than or equal to 1.2, less than 2.0 |
| **[1.2,2.0]** | From 1.2 to 2.0, inclusive on both ends |
| **(1.2,2.0]** | Greater than 1.2 and less than or equal to 2.0 |
| **[1.2,)** | 1.2 or higher, no upper bound |
| **(,2.0)** | Less than 2.0, no lower bound |

Example declaration in Kotlin DSL:

~~~kotlin
dependencies {
    implementation("com.example:library:[1.2,2.0)")
}
~~~

With the range **[1.2,2.0)**, versions such as **1.2**, **1.5.3**, or **1.9.9** fall within range; version **2.0** is excluded because the upper bound is exclusive.

A version range does not guarantee that every version inside it is compatible with your application. Gradle can only resolve based on metadata and version ordering rules; it cannot prove that the APIs, behavior, or data formats of those releases are compatible with your source code.

### When Should You Use a Version Range?

Version ranges can be useful when:

- A library publishes compatibility guarantees across a range of versions.
- An internal module permits versions within a controlled boundary.
- Developers want to accept patches or minor updates while avoiding a new API generation.

For example, a team might set the range **[2.4,3.0)** if the library's compatibility policy supports 2.x versions. However, tests are still required to confirm each new release does not break the application.

### Risks of Version Ranges

Resolution outcomes can change when the repository gains additional matching versions. For example, the first time Gradle resolves **[1.2,2.0)** it might select **1.5.0**; later the repository publishes **1.8.0**, and subsequent resolutions may pick the newer release.

This allows the same build script to receive different dependencies at different times. If reproducible builds are required, combine a version range policy with dependency locking or an appropriate version control mechanism.

## 4. Dynamic Version Selectors

A dynamic version selector allows Gradle to find a matching version by pattern or release status instead of specifying one concrete build.

Common forms:

| Selector | General Meaning |
|---|---|
| **1.+** | Selects the newest version matching prefix 1 |
| **latest.release** | Selects the newest release-status version |
| **latest.integration** | Selects the newest version in the integration stream, potentially including non-releases |
| **[1.0,2.0)** | Selects the newest version within the specified range |

For example:

~~~kotlin
dependencies {
    implementation("com.example:library:1.+")
}
~~~

With selector **1.+**, Gradle searches for versions with the matching prefix and picks the newest compatible one according to version comparison rules. If the repository currently has **1.4.0**, and **1.5.0** appears later, the result may switch from **1.4.0** to **1.5.0** once dynamic version metadata is refreshed.

Another example:

~~~kotlin
dependencies {
    implementation("com.example:library:latest.release")
}
~~~

The **latest.release** selector is appropriate when wanting the newest release published in repository metadata. **latest.integration** is broader and can select newer in-development or integration builds depending on metadata and release status.

Do not use **latest.integration** for an application requiring stable builds unless the team has strict testing and update-control processes.

### Dynamic Selectors Do Not Always Download the Latest Version on Every Run

Gradle caches dynamic version information to avoid continuously querying repositories. By default, dynamic version selector results are cached for a period (typically 24 hours). Therefore, a repository gaining a new version does not mean the very next build immediately selects it.

You can adjust the dynamic version cache duration:

~~~kotlin
configurations.configureEach {
    resolutionStrategy {
        cacheDynamicVersionsFor(10, "minutes")
    }
}
~~~

In Groovy DSL:

~~~groovy
configurations.configureEach {
    resolutionStrategy {
        cacheDynamicVersionsFor 10, 'minutes'
    }
}
~~~

Reducing the cache duration makes Gradle check version information more frequently, though it can increase repository queries and cause build outcomes to change sooner.

## 5. Comparing the Three Approaches

| Criterion | Fixed Version | Version Range | Dynamic Selector |
|---|---|---|---|
| Example | **1.4.0** | **[1.2,2.0)** | **1.+**, **latest.release** |
| Accepted scope | One requested version | Versions within bounds | Depends on pattern or release status |
| Picks up new releases automatically | Lower | Yes, when new versions fall in range | Yes, when selector re-resolves |
| Predictability | Higher, though still subject to conflict resolution | Lower | Lower |
| Suitable for | Applications needing version control | Libraries with clear compatibility policies | Experiments or controlled automated update flows |

No single approach fits every project. The choice depends on your goal: prioritizing stable builds, accepting updates within bounds, or proactively receiving new releases.

## 6. How Does Gradle Resolve Version Conflicts?

A dependency can be requested along multiple branches in the graph. For example:

~~~text
Application
├── library-a:1.0
│   └── shared:1.4
└── library-b:2.0
    └── shared:1.6
~~~

Two libraries both request module **shared**, but one requests **1.4** and the other requests **1.6**.

Under default conflict resolution rules, Gradle typically selects the higher version, which in this example is **shared:1.6**. The result can appear in dependency reports as:

~~~text
com.example:shared:1.4 -> 1.6
~~~

The **->** symbol indicates that the version requested or appearing in the graph was replaced by the version selected after resolution.

### Direct Dependencies Do Not Always Beat Transitive Dependencies

A common misconception is that a dependency declared directly in the build script always takes priority over one pulled in by another library. Under standard conflict resolution, Gradle does not by default prioritize a direct dependency merely because it is declared in the current project.

To understand which version is being used and why, inspect the dependency report rather than reading a single line in the build script.

### Using `dependencyInsight` to Find the Cause

The **dependencyInsight** command reveals which configurations pull in a module, which version was chosen, and which requests participated in resolution.

For example:

~~~bash
./gradlew dependencyInsight --dependency shared --configuration runtimeClasspath
~~~

In a multi-module project:

~~~bash
./gradlew :app:dependencyInsight --dependency shared --configuration runtimeClasspath
~~~

You can inspect the full dependency tree of a configuration:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

When reading the output, pay attention to:

- The final selected version.
- The version requested by each dependency.
- The path from root dependencies to the inspected module.
- Selection reasons or rules influencing the outcome.

This is the practical way to explain why a specific version appears on the runtime classpath even when the application module's build script declares another version.

## 7. Using Rich Version Constraints to Control Selection

Gradle supports rich version declarations to describe requirements in greater detail than a single version string.

Common attributes:

- **require:** the required version or range; still participates in normal conflict resolution.
- **strictly:** a strict constraint; the selected version must satisfy this bound. If no matching version exists, resolution may fail.
- **prefer:** the preferred version when no stronger requirement forces another version.
- **reject:** lists unacceptable versions.
- **rejectAll:** rejects all versions in a rich version declaration.

### Strictly Locking a Version

Kotlin DSL example:

~~~kotlin
dependencies {
    implementation("com.example:shared") {
        version {
            strictly("1.4.0")
        }
    }
}
~~~

This declaration requires exactly version **1.4.0**. If another dependency requests a version incompatible with this strict constraint, Gradle may report a resolution failure instead of silently choosing a different version.

### Constraining Within a Range and Preferring One Build

~~~kotlin
dependencies {
    implementation("com.example:shared") {
        version {
            strictly("[1.4,2.0)")
            prefer("1.6.2")
            reject("1.5.0")
        }
    }
}
~~~

Meaning:

- Accept only versions greater than or equal to **1.4** and less than **2.0**.
- Prefer **1.6.2** if no stronger reason requires selecting another version.
- Reject **1.5.0**.

If no version satisfies all rules, Gradle will fail to resolve the dependency. This is useful when a team wants to surface conflicts early rather than silently accepting an incompatible version.

### Declaring Separate Constraints

Constraints can be declared in a **constraints** block:

~~~kotlin
dependencies {
    implementation("com.example:client:2.0.0")

    constraints {
        implementation("com.example:shared") {
            version {
                strictly("1.6.2")
            }
            because("Application modules must use the same shared version")
        }
    }
}
~~~

This constraint affects how Gradle resolves **shared** if that module is brought into the graph. It does not add **shared** to the dependency graph if no dependency requests it.

Using **because** to document the reason for a constraint helps maintainers understand why the version restriction was added.

## 8. Using Version Catalogs for Centralized Version Management

In multi-module projects, repeating the same version string across many build scripts easily leads to drift. Gradle version catalogs let you declare versions and dependency aliases in a centralized file, typically **gradle/libs.versions.toml**.

For example:

~~~toml
[versions]
commonsLang = "3.14.0"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commonsLang" }
~~~

Then use the alias in Kotlin DSL:

~~~kotlin
dependencies {
    implementation(libs.commons.lang3)
}
~~~

Version catalogs help:

- Centralize dependency names and versions.
- Reuse the same aliases across modules.
- Reduce typos in group, module, or version.
- Make version changes easy to spot in code reviews.

However, a version catalog is only a place to declare dependencies and version requests. It does not lock all transitive versions and does not replace dependency locking. If another dependency requests a higher version, the resolved result can still differ from the version string in the catalog.

## 9. Dependency Locking to Keep Resolution Results Stable

Even when build scripts use version ranges or dynamic selectors, a team may still want regular builds to use the same set of resolved versions. **Dependency locking** records the selected versions for configurations with locking enabled.

In Kotlin DSL:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

In Groovy DSL:

~~~groovy
dependencyLocking {
    lockAllConfigurations()
}
~~~

After enabling locking, run a task that triggers dependency resolution and requests writing the lock state:

~~~bash
./gradlew build --write-locks
~~~

Gradle creates or updates lock files, typically named **gradle.lockfile** in the project. This file records resolved versions so subsequent builds reuse the same results, provided the lock state remains valid and no configuration change requires updating.

When intentionally upgrading specific modules, you can use the **--update-locks** option:

~~~bash
./gradlew build --update-locks com.example:shared
~~~

After upgrading, review changes in the lockfile alongside build script changes and test results. Do not update lockfiles blindly, as they are part of the record defining the exact dependencies the application actually uses.

### How Does Locking Differ from a Version Catalog?

| Mechanism | Role |
|---|---|
| Version catalog | Centralizes and reuses version requests and dependency aliases |
| Rich version constraint | Defines permitted, rejected, or preferred versions |
| Dependency locking | Records resolved versions for configurations |
| Dependency verification | Checks integrity or signatures of downloaded artifacts |

These mechanisms solve different problems and can be combined. Locking controls which versions are selected; verification confirms the corresponding artifacts have not been altered unexpectedly.

## 10. Dynamic Version Caching and Changing Modules

Gradle caches metadata and artifacts to speed up resolution. Two concepts must be distinguished:

- **Dynamic version:** a selector that can resolve to different versions over time, such as **1.+** or **latest.release**.
- **Changing module:** module coordinates stay the same while contents can change, such as a snapshot module or a module marked as changing.

By default, Gradle caches dynamic version results and changing module metadata for a duration (typically 24 hours). Each cache duration can be configured separately:

~~~kotlin
configurations.configureEach {
    resolutionStrategy {
        cacheDynamicVersionsFor(10, "minutes")
        cacheChangingModulesFor(4, "hours")
    }
}
~~~

In Groovy DSL:

~~~groovy
configurations.configureEach {
    resolutionStrategy {
        cacheDynamicVersionsFor 10, 'minutes'
        cacheChangingModulesFor 4, 'hours'
    }
}
~~~

For a specific dependency, you can mark the module as changing:

~~~kotlin
dependencies {
    implementation("com.example:library:1.0-SNAPSHOT") {
        isChanging = true
    }
}
~~~

Modules with a Maven **SNAPSHOT** suffix are generally treated by Gradle as changing. This reflects the reality that the same snapshot coordinates can point to newer artifact contents over time.

Shortening cache durations helps pick up changes sooner, though it increases repository queries. For production builds, prefer immutable release versions and lock states instead of relying on snapshots with changing contents.

### Refreshing Caches When Needed

You can instruct Gradle to refresh dependency information with:

~~~bash
./gradlew build --refresh-dependencies
~~~

This option forces Gradle to recheck dependency status against repositories. It does not mean every artifact will always be re-downloaded in full; Gradle can use metadata or checksums to confirm current contents remain valid.

Use **--refresh-dependencies** when needing to recheck metadata or when suspecting the cache no longer reflects the repository. Avoid adding this option to every regular build as it increases build time and network traffic.

## 11. Workflow for Choosing a Versioning Strategy

You can decide based on project goals:

| Need | Suitable Approach |
|---|---|
| Application build needing predictable outcomes | Declare fixed versions and enable dependency locking |
| Force a module to use an exact approved version | Use **strictly** or strict constraints |
| Allow updates within a verified compatibility boundary | Use bounded version ranges and testing |
| Experiment with the latest releases | Use dynamic selectors in test environments |
| Share the same version across multiple modules | Use version catalogs or platforms |
| Keep resolved versions identical across machines and CI | Use dependency locking |
| Verify artifacts have not been tampered with | Enable dependency verification |

For applications requiring high stability, a common workflow is:

1. Declare versions clearly in a version catalog or build script.
2. Use constraints or platforms to align related modules.
3. Enable dependency locking to record resolution outcomes.
4. Run tests when intentionally updating dependencies.
5. Review version catalog and lockfile changes together.
6. Use dependency verification if the project needs to check artifact checksums or signatures.

For libraries reused across many applications, broader version range policies may be needed, but compatibility boundaries must be clearly defined and tested across supported versions.

## 12. Practical Example: Observing a Dynamic Selector and Resolution Result

Suppose a project declares:

~~~kotlin
dependencies {
    implementation("com.example:shared:1.+")
}
~~~

The repository contains versions **1.2.0**, **1.3.0**, and **1.4.0**. When Gradle refreshes selector information, it may pick **1.4.0**.

To view the runtime classpath's dependency result:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

To find out why **1.4.0** was selected:

~~~bash
./gradlew :app:dependencyInsight --dependency shared --configuration runtimeClasspath
~~~

Suppose the team decides to switch to a fixed version:

~~~kotlin
dependencies {
    implementation("com.example:shared:1.4.0")
}
~~~

Then enable dependency locking and write the lock state:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

~~~bash
./gradlew :app:build --write-locks
~~~

On the next update, the team can change the version request, run tests, and update the lockfile within the same reviewed change. That way, reviewers clearly see both the reason for upgrading and the exact set of versions the build uses.

If results still differ from expectations, check transitive dependencies, platforms, constraints, resolution strategies, and lock state. Looking only at a single direct dependency declaration is insufficient to determine the final version.

## 13. Common Errors and Misconceptions

| Misconception or Symptom | Explanation | How to Handle |
|---|---|---|
| Writing **1.4.0** means Gradle always uses **1.4.0** | It is a version request; conflict resolution can pick a higher version | Use **strictly** if a strict bound is needed; inspect `dependencyInsight` |
| **1.+** always gets the latest version immediately | Dynamic selectors cache metadata | Check cache policies; use refresh when needing fresh resolution |
| Version ranges guarantee API compatibility | Ranges only bound the version set; they do not prove compatibility | Define compatibility policies and run tests |
| Version catalogs lock all dependencies | Catalogs centralize version requests; they do not lock transitive dependencies | Use dependency locking when needing to record resolution outcomes |
| Dependency constraints add modules to the graph automatically | Constraints only apply when the module is requested elsewhere | Declare a separate dependency if the application actually needs the module |
| **--refresh-dependencies** always re-downloads every JAR | Gradle can validate caches using metadata or checksums | Use this flag to refresh metadata when needed, not as a full cache wipe |
| Snapshot versions are always immutable | Snapshots can change contents under unchanged coordinates | Manage changing module caches and avoid snapshots for reproducible builds |

## 14. Principles to Remember

- Fixed versions clearly express a version request, but do not by themselves guarantee the final result always stays at that version during conflicts.
- Version ranges allow Gradle to choose within bounds; wider ranges increase the chance of resolution results changing when repositories publish new versions.
- Dynamic selectors such as **1.+**, **latest.release**, and **latest.integration** can select different versions depending on resolution timing and caches.
- Gradle typically resolves conflicts by selecting the higher version among compatible requests; use **strictly** when a strict constraint is required.
- Use **dependencyInsight** to trace request sources and why a version was chosen.
- Version catalogs centralize declarations; rich version constraints define rules; dependency locking records outcomes; dependency verification validates artifacts.
- Dynamic version cache and changing module cache are two separate policies with independently configurable durations.
- Only update dependencies with a clear reason, testing, and joint review of version requests and lockfiles.

Understanding how Gradle resolves versions helps teams control which libraries actually enter the classpath, explain why selected versions differ from initial declarations, and balance update flexibility with build stability.
