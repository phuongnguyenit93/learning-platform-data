# Managing Dependency Versions with Spring Boot and Gradle

## Lesson Objectives

In the **SPRING_DATA_COUCHBASE** module, an application may use document mapping, repositories, `CouchbaseTemplate`, SQL++ queries, TTL, CAS, transactions, and reactive APIs. Those capabilities rely on multiple libraries: Spring Framework, Spring Data Couchbase, Couchbase Java SDK, Reactor, and transitive dependencies. Picking the "latest" version for each library individually can easily produce an inconsistent classpath.

This lesson in the **Environment** chapter focuses on letting **Spring Boot manage the version set** and letting **Gradle resolve dependencies** in a verifiable way. After completing this lesson, you will know how to:

- Distinguish the responsibilities of the Spring Boot Gradle plugin, Spring Boot BOM, Gradle wrapper, and Java toolchain.
- Configure a Spring Data Couchbase application in **Groovy DSL** or **Kotlin DSL** without manually pinning versions for Spring Data and Couchbase Java SDK.
- Choose **exactly one of the two** BOM management mechanisms: the `io.spring.dependency-management` plugin or Gradle `platform(...)`.
- Read the dependency graph and `dependencyInsight` to determine the **actually selected version** and the reason behind that decision.
- Manage overrides, multi-module builds, dependency locking, and upgrades while keeping compatibility risks under control.

> **Distinguish two kinds of Java:** **JDK/Java toolchain** determines how Java code is compiled and run; **Couchbase Java SDK** is the client library `com.couchbase.client:java-client` used to access Couchbase. Upgrading the JDK does not automatically upgrade the SDK, and vice versa.

## 1. Who Manages Which Version?

| Component | Role | Common Misconception |
| --- | --- | --- |
| **Gradle wrapper (`gradlew`/`gradlew.bat`)** | Invokes the exact Gradle distribution specified for the project. | The Gradle version is **not** the Spring Boot version or the JDK version. |
| **Plugin `java`** | Sets up Java compilation configurations and tasks; supports Java toolchains. | It does not automatically import the Spring Boot BOM. |
| **Plugin `org.springframework.boot`** | Integrates Boot with Gradle; configures application tasks and provides the BOM coordinates matching the plugin version. | **Applying the Boot plugin alone** does not mean all dependencies are version-managed. |
| **Plugin `io.spring.dependency-management`** | Imports the Boot version's BOM when used alongside the Boot plugin; supports overriding BOM-provided version properties. | It is an **optional** mechanism, not required when using a native Gradle BOM. |
| **Spring Boot BOM (`spring-boot-dependencies`)** | Defines the coordinated version set for Spring Framework, Spring Data, the SDK, and many other libraries. | The BOM sets version selection rules; the **resolved** version still needs verification because other dependencies/constraints can affect it. |
| **Gradle `platform(...)`** | Imports the BOM as version constraints resolved natively by Gradle. | Does not support changing versions via BOM properties like the dependency-management plugin does. |
| **Couchbase Starter** | Pulls in the Spring Data Couchbase and Java SDK modules needed for synchronous or reactive access. | The starter does not replace verifying permissions, buckets/collections, indexes, or Server features. |

Diagram with the two dependency management branches:

```mermaid
flowchart TD
  W["Gradle wrapper + Java toolchain"] --> G["Gradle build"]
  B["Spring Boot Gradle plugin"] --> G
  G --> M{"Choose BOM import mechanism"}
  M -->|Plugin| P["io.spring.dependency-management"]
  M -->|Native| N["platform(SpringBootPlugin.BOM_COORDINATES)"]
  P --> BOM["spring-boot-dependencies BOM"]
  N --> BOM
  BOM --> STARTER["spring-boot-starter-data-couchbase"]
  STARTER --> DATA["spring-data-couchbase"]
  STARTER --> SDK["java-client, plus transitive dependencies"]
  DATA --> SDK
  SDK --> CB["Couchbase Server / Capella"]
```

**Decision point:** use exactly one BOM import method as the default for an application module to avoid unintended overlapping configuration. Gradle and BOM mechanisms address **client-side versions**; executing SQL++, TTL, CAS, durable writes, or transactions also depends on Couchbase Server and cluster configuration.

## 2. Choose Boot, Gradle, and JDK Versions First

The numbers in the table are **fixed examples cross-referenced against Spring Boot documentation on November 25, 2026**, not a rule for guessing Spring Data or SDK major numbers:

| Reference Set | Spring Boot | Boot-Managed Spring Data Couchbase | Boot-Managed Couchbase Java SDK | Sample JDK | Supported Gradle |
| --- | --- | --- | --- | --- | --- |
| Maintained branch | `3.5.16` | `5.5.13` | `3.8.3` | Java 21 | Gradle **7.6.4+ in 7.x** or **8.4+ in 8.x** |
| Primary illustration branch | `4.2.0` | `6.2.0` | `3.13.1` | Java 21 | Gradle **8.14+ in 8.x** or **9.x** |

Both Spring Boot 3.5.16 and 4.2.0 have a minimum JDK requirement of **Java 17**; Java 21 is a convenient shared choice. **Spring Boot 3.5.16 is the final OSS release of the 3.5 line** per the June 25, 2026 announcement, so new projects should consider a currently supported branch instead of copying version numbers from older projects.

Cross-check in official documentation:

- [Spring Boot 4.2 — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html) and [Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html).
- [Spring Boot 3.5 — System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html) and [Managed Dependency Coordinates](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html).
- [Spring Boot 3.5.16: End of OSS Support](https://spring.io/blog/2026/06/25/spring-boot-3-5-16-available-now/).

If your project also uses Spring Cloud, Spring Security, internal libraries, or a separately pinned Spring Framework version, cross-check the compatibility of those components as well. **Boot's managed dependencies table is a starting point**, not proof that every external library is compatible.

### 2.1. Checking the Wrapper and JDK

On Linux/macOS:

```bash
./gradlew --version
java -version
```

On Windows, use `gradlew.bat --version` and `java -version`. Record:

1. Gradle wrapper version (independent of any globally installed Gradle).
2. The JVM running the Gradle daemon.
3. The Java toolchain selected for compiling sources (which can differ from the JVM running Gradle).
4. The runtime JDK in CI/containers/deployment.

**The Java toolchain does not automatically change the JVM in production.** For instance, compiling to Java 21 bytecode and shipping the jar to a Java 17 runtime can cause `UnsupportedClassVersionError`. When upgrading Spring Boot, first check whether the wrapper falls within the Boot plugin's supported range.

## 3. Approach A — Spring Boot Gradle Plugin + dependency-management Plugin

This is the familiar approach for Boot applications that want Maven-style BOM usage. Example `build.gradle` in **Groovy DSL** for Spring Boot 4.2.0:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
}

// The Spring Boot plugin makes the dependency-management plugin
// available on the build script classpath.
apply plugin: 'io.spring.dependency-management'

group = 'com.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
}
```

What happens when Gradle resolves dependencies?

1. The `org.springframework.boot` plugin is pinned at **4.2.0** and detects the dependency-management plugin.
2. The `io.spring.dependency-management` plugin automatically imports **`org.springframework.boot:spring-boot-dependencies:4.2.0`** via its integration with the Boot plugin.
3. The `spring-boot-starter-data-couchbase` dependency **omits a version** because the BOM manages it.
4. Per the Boot 4.2.0 BOM, the expected version of `spring-data-couchbase` is **6.2.0** and `java-client` is **3.13.1**; verify the resolved versions using the Gradle commands in Section 6.

For new projects using this approach, you can also declare `id 'io.spring.dependency-management' version '1.1.7'` in the `plugins` block. The example above uses `apply plugin` per the official documentation, avoiding an extra plugin version when Boot already puts it on the classpath.

**Custom override capability:** this mechanism understands BOM properties such as `couchbase-client.version`. However, overriding the SDK solely to use a newer version is a change that requires evaluating Spring Data/Netty/Reactor compatibility and running integration tests.

### 3.1. Choosing the Starter Matching Your API Style

For **synchronous repositories or `CouchbaseTemplate`**, use:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
}
```

For **reactive repositories, templates, or queries** when your application architecture requires `Mono`/`Flux`, replace the dependency with:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase-reactive'
}
```

These are **two alternative options for the example**, not a requirement to add both starters to every application. A project needing both access styles must evaluate the specific configuration, bean duplication, and actual requirements.

Changing the starter does not make Couchbase Server support extra features. For example, derived queries using SQL++ still require Query/Index Services and indexes; using scopes/collections requires Couchbase Server support and an account with access permissions.

## 4. Approach B — Spring Boot Gradle Plugin + Gradle Native BOM

Gradle provides `platform(...)` natively to import a BOM **without applying `io.spring.dependency-management`**. This is a good fit if a project prefers standard Gradle version constraints and often benefits build performance.

Example `build.gradle` with Groovy DSL:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
}

group = 'com.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation platform(
        org.springframework.boot.gradle.plugin.SpringBootPlugin.BOM_COORDINATES
    )

    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
}
```

`SpringBootPlugin.BOM_COORDINATES` is provided by the Spring Boot Gradle plugin and points to the BOM of the **exact plugin version**, avoiding typing `4.2.0` a second time.

Equivalently, if you manage versions from a shared source, you can write `implementation platform('org.springframework.boot:spring-boot-dependencies:4.2.0')` explicitly. When using the explicit form across multiple modules, ensure **no module accidentally uses a different BOM version**.

### 4.1. Kotlin DSL Version

For projects using `build.gradle.kts`, the equivalent configuration is:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "4.2.0"
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(
        platform(org.springframework.boot.gradle.plugin.SpringBootPlugin.BOM_COORDINATES)
    )
    implementation("org.springframework.boot:spring-boot-starter-data-couchbase")
}
```

Do not mix Groovy and Kotlin syntax in the same file. Kotlin DSL requires parentheses for `implementation("...")`, whereas Groovy DSL allows unparenthesized single-string syntax.

### 4.2. How `platform` Differs from `enforcedPlatform`

| Mechanism | Effect on Versions | When to Consider |
| --- | --- | --- |
| `platform(...)` | BOM versions act as **constraints/recommendations**; another version in the graph can win during Gradle conflict resolution. | Default for applications or libraries when flexibility is needed. |
| `enforcedPlatform(...)` | The BOM is applied as a strict constraint that can force dependencies to the exact listed versions. | Only when making an intentional decision to force the entire graph; be careful if publishing artifacts to other projects. |

`enforcedPlatform` can propagate strict version constraints to **consumers** when used in a published library. Do not pick it as a way to "fix all conflicts" without understanding why the graph is selecting a different version.

**Crucial difference:** with `platform(...)`, properties like `ext['couchbase-client.version']` **do not change** the version constraints imported from the BOM. If you need a different version, intentionally use Gradle's constraints/version override mechanisms, inspect the graph, and verify that the entire dependency set is compatible.

## 5. Beyond Spring Data: Inspect the Entire Couchbase Dependency Chain

In the example project, you declare a single starter, yet the runtime classpath may include:

```text
spring-boot-starter-data-couchbase
    -> spring-data-couchbase
         -> spring-data-commons, spring-framework, ...
    -> Couchbase Java SDK
         -> Couchbase core-io, networking, Reactor/Netty, ...
```

The diagram above only illustrates component groups, **not the exact dependency tree output** for a specific version. Inspect the actual graph to see which artifacts the starter pulls in.

| Coordinate/Group | Why It Matters |
| --- | --- |
| `org.springframework.boot:spring-boot-starter-data-couchbase` | Entry point for synchronous Spring Data Couchbase configuration. |
| `org.springframework.boot:spring-boot-starter-data-couchbase-reactive` | Entry point for reactive Spring Data Couchbase configuration. |
| `org.springframework.data:spring-data-couchbase` | Document mapping, repositories, `CouchbaseTemplate`, query support. |
| `com.couchbase.client:java-client` | Communicates with Couchbase, executing KV, queries, and transactions via the SDK. |
| `org.springframework.data:spring-data-commons` | Core repository, pagination, and metadata APIs; must belong to the same Spring Data generation. |
| Reactor and networking dependencies | Power async/reactive paths, timeouts, and data transport; versions may be governed by multiple BOMs/constraints. |

Do not directly add `spring-data-couchbase` or `java-client` with an arbitrary version if the starter already supplies an appropriate one. For example, bringing Spring Data Couchbase **6.x** into a Boot **3.5.x** project while Spring Framework/Spring Data Commons modules remain on the older branch can easily cause runtime linkage errors.

**Features such as TTL, CAS, and transactions do not mean each feature needs a different dependency set**: first verify that the API you use exists in the current Spring Data + SDK set and that the Server supports the operation. Only consider changing dependencies for a specific API, bug, or security requirement.

## 6. Inspecting Actual Resolved Versions with Gradle

In a project directory that **already has the Gradle wrapper**, run:

```bash
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-data-couchbase --configuration runtimeClasspath
./gradlew dependencyInsight --dependency java-client --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-data-commons --configuration runtimeClasspath
./gradlew classes
```

On Windows, use `gradlew.bat` instead. In a multi-module project, specify the module, for example `./gradlew :order-service:dependencyInsight --dependency java-client --configuration runtimeClasspath`. You need Internet access or a configured repository proxy/mirror for Gradle to download plugins and dependencies on the first run.

| Command | Evidence to Read |
| --- | --- |
| `--version` | Gradle wrapper, JVM running Gradle, operating system. |
| `dependencies --configuration runtimeClasspath` | Dependency graph and versions selected for runtime. |
| `dependencyInsight --dependency ...` | Who pulls the artifact, **requested → selected** version, and why Gradle picked it (constraint, conflict resolution, force, etc.). |
| `classes` | Verifies Java source compilation and compile classpath resolution; **does not test Couchbase connectivity**. |

With **Boot 4.2.0 and no overrides**, the output should reflect these key coordinates:

```text
org.springframework.boot:spring-boot-starter-data-couchbase:4.2.0
org.springframework.data:spring-data-couchbase:6.2.0
com.couchbase.client:java-client:3.13.1
```

These are the **expected versions from the official BOM**, not log output from running on a real project. The plugin may display them across multiple dependency paths in the graph. A notation like `3.12.0 -> 3.13.1` means Gradle **selected** 3.13.1 after resolving requests/constraints, not that both 3.12.0 and 3.13.1 jars are placed into the same configuration.

### 6.1. If Versions Do Not Match the BOM, What to Check?

1. Has the project applied the **dependency-management plugin** or **native `platform(...)`**? The Boot plugin alone does not manage all versions.
2. Are you inspecting the right configuration? `runtimeClasspath`, `compileClasspath`, `testRuntimeClasspath`, and `annotationProcessor` can be subject to different constraints.
3. Is there a direct versioned dependency, version catalog entry, Gradle constraint, dependency lock, resolution strategy, `force`, or third-party plugin influencing resolution?
4. Does the imported BOM **match the Spring Boot Gradle plugin version**, especially in multi-module builds?
5. Is another BOM (e.g., Spring Cloud, internal organizational library) causing another version to win in Gradle resolution?

**Note on reading order:** `dependencies` gives the overall picture; `dependencyInsight` answers precisely "why was this version selected." Looking only at `build.gradle` is not enough to draw conclusions.

### 6.2. Differences Between Dependency Configurations

| Configuration | When Used | BOM to Check |
| --- | --- | --- |
| `implementation` | Dependencies for compiling/running application code. | Managed by Approach A's BOM or `implementation platform(...)`. |
| `runtimeOnly` | Needed only at runtime. | Check constraints in `runtimeClasspath`. |
| `testImplementation`, `testRuntimeOnly` | Dependencies for tests. | Check `testRuntimeClasspath` and related configurations. |
| `annotationProcessor` | Annotation processors, often with their own graph. | With a native BOM, you may need a separate `annotationProcessor platform(...)` if the processor needs BOM versions. |

Per Gradle/Spring Boot documentation, a `platform(...)` only applies constraints to the configuration where it is declared **or configurations that inherit from it**. Therefore, do not assume that importing a BOM into `implementation` covers every plugin-added configuration.

## 7. Managing Versions in Multi-Module Gradle Builds

Suppose a repository has:

```text
shop/
  settings.gradle
  build.gradle
  order-service/     # Spring Boot application
  order-domain/      # Java library
```

A practical design principle:

- **`order-service`**: apply `org.springframework.boot` to package/run the application; import the BOM using Approach A or B.
- **`order-domain`**: apply only `java-library` if it is not a Boot entry-point application; it can import the same BOM via `platform('org.springframework.boot:spring-boot-dependencies:4.2.0')` in the required configurations.
- **Root build/convention plugin/version catalog**: centralize plugin versions and BOM coordinates in one place; each module must still receive the necessary constraints. Declaring something at the root does not automatically give every subproject the BOM.

Minimal example for a library using Spring Data APIs directly, in `order-domain/build.gradle`:

```groovy
plugins {
    id 'java-library'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:4.2.0')
    implementation 'org.springframework.data:spring-data-couchbase'
}
```

This example illustrates **importing a BOM for a library module** and does not include publishing configuration. If the library's public API exposes types from Spring Data and needs to propagate constraints to consumers, design `api`/`implementation` and version constraints properly according to Gradle guidance; do not use `enforcedPlatform` mechanically.

**A version catalog does not replace a BOM.** A `gradle/libs.versions.toml` file can standardize the Spring Boot plugin version and starter aliases across modules, but Gradle still needs a BOM import or dependency management mechanism to resolve unversioned transitive/managed artifacts.

## 8. When to Override Versions Managed by Spring Boot?

Only override when you have a verifiable reason: a patched CVE, an SDK bug affecting the application, a mandatory new feature, or a change documented in an upgrade guide. With the dependency-management plugin, the BOM exposes the `couchbase-client.version` property, and you can set an approved value:

```groovy
// Only applies to projects using io.spring.dependency-management.
// Pass -PapprovedCouchbaseSdkVersion=<verified-version>
// from the pipeline or gradle.properties when an override is required.
def approvedSdk = findProperty('approvedCouchbaseSdkVersion')
if (approvedSdk) {
    ext['couchbase-client.version'] = approvedSdk.toString()
}
```

**Place this snippet in `build.gradle` alongside Approach A.** If you use Approach B with `platform(...)`, the `couchbase-client.version` property will **not** alter imported constraints. In that case, deliberately use Gradle dependency constraints, version declarations, or resolution rules, then verify with `dependencyInsight`.

Every override should have a record:

| Field | Example to Record |
| --- | --- |
| Reason | Specific SDK bug issue or CVE; required feature. |
| Before/after combination | Boot version, Spring Data version, Java SDK, Java/Gradle, Couchbase Server version. |
| Change point | Property override, explicit dependency, or constraint on which configuration. |
| Risk analysis | API/ABI compatibility, Reactor/Netty dependencies, serialization, queries, durability, transactions. |
| Evidence | Dependency insight + integration tests for KV, SQL++, repositories, TTL/CAS, and transactions if used by the system. |
| Removal condition | Newer Boot patch/minor release that already manages the fixed dependency set. |

**Do not** declare both simultaneously:

```groovy
// Anti-pattern: mixing version numbers from two incompatible generations.
implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
implementation 'org.springframework.data:spring-data-couchbase:5.5.13'
```

...in a Boot **4.2.0** project just because 5.5.13 previously ran on Boot 3.5.16. Boot 4.2.0 manages Spring Data Couchbase **6.2.0**; if a major downgrade were truly ever contemplated, you would have to evaluate runtime compatibility and framework structure rather than treating it as a harmless edit.

### 8.1. Recommended Upgrade Order

1. Record the currently running versions (`./gradlew --version`, dependency tree, corresponding Server/SDK).
2. Choose the target Spring Boot version and read the migration guide, system requirements, and release notes.
3. Update the Gradle wrapper/JDK if needed; bump the Boot plugin version and let the BOM update everything consistently.
4. Run `dependencyInsight` for Spring Data, Java SDK, and changed transitive libraries; inspect the version selection reasons.
5. Update code for API changes, then run compile/unit tests and integration tests against real Couchbase or a comparably configured test environment.
6. Only deploy after cross-checking Couchbase Server/Capella, SQL++/index queries, TTL/CAS, durable writes, transactions, and reactive flows in use.

## 9. Dependency Locking and Build Reproducibility

A BOM provides **default alignment**. If your organization requires CI to reproduce the exact same set of transitive versions, you can use **Gradle dependency locking**:

```groovy
// build.gradle
dependencyLocking {
    lockAllConfigurations()
}
```

The first time (after reviewing the dependency graph):

```bash
./gradlew dependencies --write-locks
```

Gradle writes the resolved state into `gradle.lockfile` or corresponding lockfiles depending on configuration; commit these alongside source code. Later, when the BOM or explicit dependencies change, the lockfile can reject a different graph until you intentionally update the locks. In multi-module projects, remember to run the required tasks on **each module/configuration to lock** rather than assuming running `dependencies` at the root is enough.

Limitations to understand:

- A lockfile records **selected versions**; it does not verify that they are compatible with Couchbase Server.
- Locking does not replace a BOM; one supplies constraints, and the other persists resolution results.
- Do not expect locking to solve `-SNAPSHOT` artifacts whose contents change under the same version string.
- When updating, inspect lockfile diffs to spot unintended changes (especially Netty/Reactor/Spring Framework).
- The Gradle wrapper, plugin versions, repositories, and Java toolchain must also be pinned or recorded to reproduce builds.

Sources: [Gradle — Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html) and [Gradle — Working with Platforms](https://docs.gradle.org/current/userguide/platforms.html).

## 10. Common Dependency Management Errors

| Symptom | Likely Cause | How to Fix |
| --- | --- | --- |
| `Could not find ... :` because a dependency has no version | The project only applies the Boot plugin without importing the BOM via Approach A/B, or the configuration does not inherit constraints. | Check `plugins`, `platform(...)`, configurations, and repositories. |
| Gradle reports Boot plugin does not support the Gradle version | Wrapper is too old for the new Boot branch. | Check system requirements; upgrade the Gradle wrapper to a supported version. |
| `NoSuchMethodError`/`NoClassDefFoundError` after upgrading Spring Data | Dependency graph mixes Spring Framework/Spring Data/SDK components from different generations. | Inspect `dependencyInsight`, remove unwarranted overrides, align via the BOM. |
| Actual SDK is higher/lower than the BOM despite an unversioned starter | An explicit dependency, another BOM, constraint, lock, or resolution rule changed selection. | Verify the **selected version** and selection reason. |
| Annotation processor complains about missing version | `annotationProcessor` does not inherit a native BOM from `implementation`. | Import `annotationProcessor platform(...)` when needed. |
| Build succeeds but repository query fails with index error | Dependencies resolved properly, yet Server lacks an index/service/permission. | Check Query/Index Services, scope/collection, `EXPLAIN`, and RBAC. |
| Reactive flow times out while single synchronous KV succeeds | May be configuration/query/index, backpressure, load, or network. | Test the reactive flow and infrastructure; do not swap the SDK on guesswork. |
| Compiled with Java 21 but runtime reports unsupported bytecode | Actual JVM is older than the compiled bytecode level. | Align Java toolchain, Gradle JVM, and container/runtime. |

**Categorize errors by phase**: plugin resolution → dependency resolution → compilation → application startup → Couchbase connection/query → runtime operations. Each phase requires different evidence. Avoid treating every SQL++ or timeout error as a dependency conflict.

## 11. Self-Check Exercises

**Scenario A.** A project has:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
}
repositories { mavenCentral() }
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
}
```

During resolution, Gradle cannot find a version for the dependency. **What is missing?**

**Answer:** Neither `io.spring.dependency-management` nor the Spring Boot BOM via `implementation platform(...)` was applied. The Boot plugin alone only provides integration and does not automatically supply dependency versions if both mechanisms are omitted.

**Scenario B.** A team declares `implementation platform(...)` and sets `ext['couchbase-client.version'] = '...'`, but `java-client` does not change versions. **Explain why?**

**Answer:** Property overrides belong to `io.spring.dependency-management`. Gradle's native BOM works with version constraints and does not respond to that Maven BOM property. Use Gradle's version management tools, inspect `dependencyInsight`, and assess override risks.

**Scenario C.** Boot 4.2.0 expects `java-client:3.13.1`, yet `dependencyInsight` shows a higher version due to conflict resolution. Should you conclude both versions are present at runtime?

**Answer:** No. Within a single configuration, Gradle selects one version of a module according to resolution rules. Trace which dependency path brings in the higher version and test compatibility of the **selected** version.

**Scenario D.** A team wants to use Couchbase transactions via Spring Data, upgrades only `java-client`, while the Server does not meet feature requirements. The BOM resolves without errors. **Conclusion?**

**Answer:** A successful build does not prove that a Server feature works. Cross-check Server/SDK versions, cluster services, topology, durability, and permissions, and run transaction integration tests. Dependency management only addresses the Java artifacts.

## 12. Checklist Before Finalizing Gradle Configuration

- [ ] Selected a supported Spring Boot version and compatible Gradle wrapper/JDK versions.
- [ ] Configured an explicit Java toolchain and verified the Java runtime in CI/containers.
- [ ] Selected one BOM import mechanism: `io.spring.dependency-management` **or** Gradle native `platform(...)`.
- [ ] Used the Couchbase starter matching synchronous or reactive access; left Spring Data/SDK unversioned by default.
- [ ] Inspected `runtimeClasspath` and `dependencyInsight` for `spring-data-couchbase`, `java-client`, and `spring-data-commons`.
- [ ] Checked versions in other configurations when using annotation processors, tests, or multi-module builds.
- [ ] Documented every override, its rationale, transitive impact, and integration test results.
- [ ] Decided whether to use a Gradle lockfile and verified diffs during upgrades.
- [ ] Tested against Server/Capella, bucket/scope/collection, SQL++/indexes, TTL/CAS, and transactions/reactive **if used by the application**.

### Official Documentation

1. [Spring Boot Gradle Plugin — Getting Started](https://docs.spring.io/spring-boot/gradle-plugin/getting-started.html).
2. [Spring Boot Gradle Plugin — Managing Dependencies](https://docs.spring.io/spring-boot/gradle-plugin/managing-dependencies.html).
3. [Spring Boot — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html).
4. [Spring Boot — Dependency Version Properties](https://docs.spring.io/spring-boot/appendix/dependency-versions/properties.html).
5. [Gradle — Platforms](https://docs.gradle.org/current/userguide/platforms.html) and [Gradle — Dependency Insight](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html).
6. [Gradle — Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html).
7. [Couchbase Java SDK — Compatibility & Feature Availability](https://docs.couchbase.com/java-sdk/current/project-docs/compatibility.html).
8. [Spring Data Couchbase — Dependencies](https://docs.spring.io/spring-data/couchbase/reference/data-commons/dependencies.html).

**Practical guideline:** pin the Spring Boot Gradle plugin and Gradle wrapper, import exactly one matching BOM, let the starter resolve Spring Data Couchbase + Couchbase Java SDK, inspect the actual dependency tree, and then verify Server and business-feature compatibility before deploying. Whenever you change a default version, be able to explain *why Gradle selected that version* and prove it with tests rather than merely editing a single line in `build.gradle`.
