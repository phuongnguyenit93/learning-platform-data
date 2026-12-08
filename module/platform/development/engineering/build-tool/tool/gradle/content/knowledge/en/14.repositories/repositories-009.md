# Risks of `flatDir`, Local Repositories, and Metadata-Free Dependencies in Gradle

## 1. Goal and Context

Gradle supports multiple ways to consume libraries: modules from Maven/Ivy repositories, project dependencies, local files, flat directory repositories, and the Maven local cache. These mechanisms are **not equivalent** in terms of metadata, transitive dependencies, reproducibility, and supply-chain security.

In a legacy project, someone might copy `legacy-1.0.jar` into `libs/`, use `flatDir` so Gradle picks up the JAR, or run `mvn install`/`publishToMavenLocal` so the library appears in `~/.m2/repository`. That may let compilation pass on a personal laptop, while leaving CI missing JARs, runtime missing classes, or two developers having the same `group:name:version` with different binaries.

After this lesson, you will:

- Distinguish `flatDir`, `files(...)`/`fileTree(...)`, `mavenLocal()`, local Maven/Ivy repositories, and managed HTTPS repositories.
- Understand **module metadata** and the roles of POM, Ivy XML, and Gradle Module Metadata.
- Explain why `flatDir` cannot replace modules with real metadata and cannot discover transitive dependencies automatically.
- Understand why `mavenLocal()` **can hold metadata** yet still lacks the reliability and reproducibility required for CI/releases.
- Recognize the risks of `metadataSources { artifact() }` and `@jar` notation when bypassing metadata.
- Run a Gradle + Java 17 demo proving **compilation succeeding does not guarantee the runtime classpath is complete**.
- Choose proper migrations: project/composite dependencies, Maven/Ivy publishing, internal repositories, content filtering, dependency locking, and verification.

**Principle:** manage **modules with controlled coordinates, metadata, and repository sources**, rather than treating a bare JAR as a complete dependency model.

## 2. Modules Differ from Artifacts; Metadata Differs from Filenames

Example module dependency:

```text
group:name:version
com.example:api:1.0
```

In a Java project:

```kotlin
repositories { mavenCentral() }

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

Gradle needs information beyond the `commons-lang3-3.14.0.jar` file:

| Data | Meaning for Dependency Resolution |
| --- | --- |
| Maven POM (`.pom`) | Group/name/version, Maven dependency scopes, and published dependencies |
| Ivy descriptor (`ivy.xml`) | Ivy configurations, artifacts, and dependencies |
| Gradle Module Metadata (`.module`) | Variants, attributes, capabilities, dependencies, constraints, and artifacts |
| Artifact (`.jar`, `.aar`, `.zip`) | Downloaded bytecode/resources; does not self-describe external dependencies |
| Repository | Artifact source, trust policy, access method, immutability, and auditing |

Suppose `com.example:api:1.0` calls a class from `com.example:helper:1.0`. With POM/Gradle metadata properly declaring the dependency, consumers of `api` automatically receive `helper` at runtime. With only `api-1.0.jar`, Gradle **cannot infer** `helper` from the filename.

A **direct dependency** is what the app declares. A **transitive dependency** is what that dependency's metadata declares. A JAR might embed `META-INF/MANIFEST.MF` or a POM inside the archive, yet `flatDir` **does not use those internal files in place of repository metadata** under the Maven/Ivy/Gradle model.

## 3. Comparison Table of Dependency/Repository Approaches

| Approach | How Declared | Real Metadata? | Primary Risk |
| --- | --- | --- | --- |
| HTTPS Maven/Ivy repository | `mavenCentral()` or `maven { url = uri("https://...") }` | Yes, if provided by publisher | Requires source policy, credentials, versions, verification |
| Maven local | `mavenLocal()` | **May have** POM/`.module` | Mutable personal cache, missing modules, diverges from CI |
| Local Maven/Ivy repository | `maven { url = uri("fixture-repo") }` | Yes, if proper layout and POM/Ivy metadata exist | Path contents can be modified; non-reproducible on other runners |
| Flat directory repo | `flatDir { dirs("libs") }` | Does not read POM/Ivy; Gradle synthesizes ad-hoc metadata | Lacks true transitive graph/variants |
| File dependency | `files("libs/a.jar")`, `fileTree(...)` | No | Lacks GAV, transitives, publication metadata; brittle paths |

**Important distinction:** `mavenLocal()` is not the same as `flatDir`. A Maven local artifact **can** have a POM and dependencies, yet it remains a **mutable local cache** without the immutability contract of a managed release repository. Gradle's dependency cache under `GRADLE_USER_HOME` is also not the same as Maven local under `~/.m2/repository`.

## 4. What Is `flatDir` and Why Does Gradle Recommend Avoiding It?

Kotlin DSL example in `build.gradle.kts`:

```kotlin
plugins {
    java
}

repositories {
    flatDir {
        dirs("libs")
    }
}

dependencies {
    implementation("com.example:legacy-util:1.2")
}
```

If `libs/legacy-util-1.2.jar` exists, Gradle may pick that file. However:

1. `group=com.example` is an identity asserted by the consumer, **unverified against a Maven tree with a POM**.
2. `flatDir` finds files by artifact filename conventions and synthesizes **ad hoc** metadata from file existence.
3. It does not read Maven POMs/Ivy XML to discover transitive dependencies.
4. It lacks full publication variants/attributes/capabilities provided by Gradle Module Metadata.
5. It has no publisher provenance or trustworthy release checksums from the filename alone.
6. Large SDKs may need multiple JARs, yet a primary JAR file does not advertise that information to Gradle.

Groovy DSL equivalent (**alternative file choice**):

```groovy
plugins {
    id 'java'
}
repositories {
    flatDir { dirs 'libs' }
}
dependencies {
    implementation 'com.example:legacy-util:1.2'
}
```

### 4.1. `flatDir` Cannot Override Real Metadata

This is a particularly important rule in Gradle: **a module with real metadata** in a Maven/Ivy repository takes precedence over synthetic metadata from `flatDir`. Example:

```text
flatDir:   libs/legacy-util-1.2.jar
Maven:     com/example/legacy-util/1.2/legacy-util-1.2.pom
           com/example/legacy-util/1.2/legacy-util-1.2.jar
```

Gradle prefers the module with real metadata, even if `flatDir` is declared first. Do not use `flatDir` to replace or patch a module with the same GAV already present in a Maven repository; intentionally publish updated artifacts/metadata or use a proper resolution/substitution mechanism.

### 4.2. When Is Temporary Use Acceptable?

It can be tolerated very sparingly when a vendor supplies only an offline JAR or while retaining legacy binaries during a transition. Document provenance, checksum, license, owner, artifact bytes, required dependencies, runtime tests, and a replacement plan. This is a **governed exception**, never a default pattern for new projects.

## 5. `files(...)` and `fileTree(...)` Have No Module Metadata

```kotlin
plugins { java }

dependencies {
    implementation(files("libs/legacy-util-1.2.jar"))
    runtimeOnly(fileTree("vendor-libs") {
        include("*.jar")
    })
}
```

No `repositories` are needed to pick up these direct files. In return:

- No module GAV or POM exists to resolve transitives automatically.
- Files can be added to or removed from `vendor-libs` without editing the build script.
- Gradle **does not guarantee stable `FileTree` traversal order**, even on the same machine; order-sensitive tasks/caches can experience inconsistencies.
- File dependencies **are not emitted in published dependency descriptors** like external modules. Downstream consumers outside the build will not automatically fetch JARs copied into the producer's `libs`.
- If a file is generated by another task, you must wire producer/consumer via output Providers or `builtBy`; merely pointing to a file path does not ensure the generating task runs.

Non-portable path example:

```groovy
dependencies {
    implementation files('/Users/alice/Downloads/vendor.jar')
}
```

On Windows/CI that path does not exist. Placing the JAR inside the project directory with a relative path solves file location, **yet provides no metadata or guarantees around licensing, integrity, or transitives**.

If file dependencies are unavoidable, an explicit list `files("libs/a.jar", "libs/b.jar")` is more transparent than a wildcard. Still, the long-term solution is module dependencies with metadata.

## 6. `mavenLocal()` Has Metadata but Lacks CI Reliability

`mavenLocal()` typically points to `~/.m2/repository` (actual location can be altered by Maven settings). This **differs** from Gradle's cache in `GRADLE_USER_HOME`.

```groovy
// Only to recognize the risk, not a production template.
repositories {
    mavenLocal()
    mavenCentral()
}
```

Three risk areas highlighted by Gradle documentation:

1. **Maven local is primarily a cache**, not a release repository with a strict contract; modules may lack secondary artifacts, POMs, or complete metadata.
2. **Security and correctness:** files can be overwritten by `mvn install`/`publishToMavenLocal` or other local processes. Two users with the same GAV can receive different JAR bytes.
3. **Performance:** Gradle cannot assume local artifacts are immutable, so it limits/bypasses normal dependency caching for local repositories; probing local before remote also adds lookup overhead.

If a valid POM is present, Maven local **can carry transitive dependencies**. Its weakness is **reliability and reproducibility**, not that every file in Maven local inherently lacks metadata.

Using `mavenLocal()` can make sense when a developer tests a fresh publication or needs a temporary Maven<->Gradle bridge. However, never make it a default source in CI/releases, and never require teammates to run a secret sequence of `mvn install` commands before building.

`publishToMavenLocal` installs publications only into the local Maven repository; it **does not** publish to Nexus/Artifactory/Maven Central. `--offline` also cannot materialize missing dependencies: it only uses data Gradle already can access in offline mode.

## 7. Filesystem Maven/Ivy Repositories Differ from Flat Directories

A local Maven directory has structure:

```text
fixture-repo/
└── com/example/api/1.0/
    ├── api-1.0.jar
    ├── api-1.0.pom
    └── api-1.0.module  (if producer emits Gradle metadata)
```

Kotlin DSL:

```kotlin
repositories {
    maven {
        url = uri(layout.projectDirectory.dir("fixture-repo"))
    }
}
```

Gradle can read the POM/`.module` there to resolve modules. However, **`flatDir { dirs("fixture-repo") }` is not equivalent**: `flatDir` does not parse that layout as Maven modules. Conversely, if `libs` holds only bare JARs, changing it to `maven { url = uri("libs") }` does not magically create Maven layout or metadata.

Local Maven/Ivy repositories suit fixtures, prototyping, and testing publishers inside a sandbox. For production, they remain mutable, pose performance/cache issues, and are hard to keep identical across CI runners.

## 8. `metadataSources { artifact() }` and `@jar` Can Bypass Metadata

When a Maven-style repository lacks POMs, some projects use a fallback:

```kotlin
repositories {
    maven {
        // Placeholder URL, not a live server.
        url = uri("https://repo.example.invalid/legacy")
        metadataSources {
            mavenPom()
            artifact()
        }
    }
}
```

`artifact()` allows Gradle to accept an artifact file and synthesize minimal metadata when no POM is found. It **cannot infer missing transitive dependencies**, making it strictly a compatibility fallback for legacy repositories. If you control the publisher, publish real POM/Gradle metadata instead of enabling broad fallbacks.

Another easily misunderstood notation:

```kotlin
dependencies {
    implementation("com.example:api:1.0@jar")
}
```

`@jar` is **artifact-only notation**. It ignores module metadata and transitive dependency resolution for that module. It is **not equivalent** to `implementation("com.example:api:1.0")` even though both may download the same JAR file. Avoid adding `@jar` thinking "writing the extension explicitly is clearer".

## 9. Runnable Java 17 Demo: Missing Metadata, Missing Runtime Class

This exercise builds two JARs with JDK 17+ **without Maven/Gradle publishing**:

- `api-1.0.jar` exposes `Api.run()`.
- That method calls `Helper.message()` in `helper-1.0.jar`.
- The application declares only the API JAR via `flatDir`. Gradle compiles cleanly, yet runtime fails missing `Helper`.

### 9.1. Directory Tree

```text
flatdir-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── src/
│   ├── main/java/Demo.java
│   └── manual/
│       ├── helper/com/example/Helper.java
│       └── api/com/example/Api.java
├── libs/                   (created later)
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
```

Use an existing Gradle Wrapper; if starting from scratch, use a temporarily installed Gradle once to run `gradle wrapper` and then use the Wrapper. `src/manual` is **not** inside the Java plugin's `main` source set.

`settings.gradle.kts`:

```kotlin
rootProject.name = "flatdir-demo"
```

`src/manual/helper/com/example/Helper.java`:

```java
package com.example;

public final class Helper {
    private Helper() {}

    public static String message() {
        return "hello from helper";
    }
}
```

`src/manual/api/com/example/Api.java`:

```java
package com.example;

public final class Api {
    private Api() {}

    public static String run() {
        return Helper.message();
    }
}
```

`src/main/java/Demo.java`:

```java
import com.example.Api;

public final class Demo {
    public static void main(String[] args) {
        System.out.println(Api.run());
    }
}
```

### 9.2. Creating the JARs on Linux/macOS

```bash
mkdir -p libs build/manual/helper build/manual/api
javac -d build/manual/helper src/manual/helper/com/example/Helper.java
jar --create --file libs/helper-1.0.jar -C build/manual/helper .
javac -cp libs/helper-1.0.jar -d build/manual/api src/manual/api/com/example/Api.java
jar --create --file libs/api-1.0.jar -C build/manual/api .
```

Windows PowerShell (without line continuation characters):

```powershell
New-Item -ItemType Directory -Force libs, build/manual/helper, build/manual/api | Out-Null
javac -d build/manual/helper src/manual/helper/com/example/Helper.java
jar --create --file libs/helper-1.0.jar -C build/manual/helper .
javac -cp libs/helper-1.0.jar -d build/manual/api src/manual/api/com/example/Api.java
jar --create --file libs/api-1.0.jar -C build/manual/api .
```

You can inspect with `jar --list --file libs/api-1.0.jar`. `api` does not contain `Helper.class`. A JAR file is not a POM, and there is no repository metadata telling Gradle that `api` needs `Helper`.

### 9.3. `build.gradle.kts` Running with `flatDir`

```kotlin
plugins {
    application
}

repositories {
    flatDir {
        dirs("libs")
    }
}

dependencies {
    implementation("com.example:api:1.0")
}

application {
    mainClass.set("Demo")
}
```

Run:

```bash
./gradlew -q compileJava
./gradlew -q run
```

`compileJava` succeeds: `Demo.java` only calls `Api.run()`, whose return signature is `String`. At runtime, however, the JVM executes the body of `Api.run()` and needs `Helper.class`, so `run` is **expected to FAIL**. The root cause lines usually look like:

```text
java.lang.NoClassDefFoundError: com/example/Helper
Caused by: java.lang.ClassNotFoundException: com.example.Helper
```

This is a **typical stack trace excerpt**, not the entire Gradle/JDK stdout.

### 9.4. Temporary Workaround by Declaring `helper` Directly

Replace the `dependencies` block with:

```kotlin
dependencies {
    implementation("com.example:api:1.0")
    runtimeOnly("com.example:helper:1.0")
}
```

Run:

```bash
./gradlew -q run
```

Application stdout:

```text
hello from helper
```

`runtimeOnly` suffices because `Demo` does not reference `Helper` directly at compile time. Still, this is a **manual patch**: if the API JAR had dozens of dependencies or changed versions, every consumer would have to manually update its classpath. The publisher should declare dependencies in POM/Gradle metadata instead.

### 9.5. Inspecting the Graph

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Before adding `helper`, the graph lists only `com.example:api:1.0`. After adding `runtimeOnly`, `helper` appears as a **direct dependency**, not a transitive dependency inferred from `api` metadata. On Windows, use `.\gradlew.bat` instead of `./gradlew`.

## 10. The Standard Approach: Maven/Ivy Publication with Metadata

A properly published Maven repository can have the structure:

```text
repo/com/example/api/1.0/api-1.0.jar
repo/com/example/api/1.0/api-1.0.pom
repo/com/example/api/1.0/api-1.0.module
repo/com/example/helper/1.0/helper-1.0.jar
repo/com/example/helper/1.0/helper-1.0.pom
```

The API's POM describes `helper`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>api</artifactId>
  <version>1.0</version>
  <dependencies>
    <dependency>
      <groupId>com.example</groupId>
      <artifactId>helper</artifactId>
      <version>1.0</version>
      <scope>runtime</scope>
    </dependency>
  </dependencies>
</project>
```

This is an **illustrative POM template**. Both artifacts and metadata must be published according to the proper layout, not by hand-crafting a lone XML file next to a bare JAR.

Producer example using Groovy DSL, `java-library`, and `maven-publish` (requires the `helper` module and a real repository; **not an immediately runnable standalone project**):

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example'
version = '1.0'

dependencies {
    implementation 'com.example:helper:1.0'
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'api'
        }
    }
    repositories {
        maven {
            url = uri('https://repo.company.example/releases')
        }
    }
}
```

The publisher should enforce credential policies from a secret store, publish permissions, and immutable versions. Consumers in other repositories declare only `implementation("com.example:api:1.0")` against a trusted repository, and Gradle uses the metadata to pull `helper` in the right scope.

If both API and helper sources live in **the same multi-project build**, prefer:

```kotlin
dependencies {
    implementation(project(":helper"))
}
```

Provided `settings.gradle.kts` includes `include(":helper")` and the producer exposes appropriate variants. When two source repositories must collaborate, consider composite builds and dependency substitution instead of forcing every developer to install artifacts manually into Maven local.

## 11. Repository Order, Origin, and Dependency Confusion

Gradle typically inspects repositories in declared order; once it finds a module's metadata in a given repository, Gradle attempts to fetch the module's artifacts **from that same repository**, rather than arbitrarily pairing a POM from A with a JAR from B. `flatDir`, specifically, synthesizes ad-hoc metadata and does not take precedence over real metadata.

A local repository placed before a remote repository can **shadow** a module sharing the same GAV. Developer A installs `com.example:api:1.0` into Maven local with modified bytes; CI lacks it and downloads different bytes. That is a reproducibility failure even when local metadata is complete.

**Dependency confusion** occurs when internal coordinates can be queried on a public repository and an attacker publishes a package with matching coordinates. Repository content filtering restricts private namespaces. Example:

```kotlin
repositories {
    exclusiveContent {
        forRepository {
            maven {
                url = uri("https://repo.company.example/maven")
            }
        }
        filter {
            includeGroupByRegex("com\\.example(\\..*)?")
        }
    }
    mavenCentral()
}
```

This is an **illustrative policy** with a placeholder URL and will not run without a real repository and credentials. When a project centralizes repository declarations in settings, apply the policy in the proper scope. Never put tokens directly into build scripts.

## 12. Risk When Publishing a Library That Has a File Dependency

Suppose a producer declares:

```kotlin
dependencies {
    implementation(files("libs/vendor.jar"))
}
```

Inside the current build, the JAR file may be a valid classpath input. However, when publishing `com.example:my-lib:2.0`, the file dependency **is not represented in the published dependency descriptor** like an external module GAV. Consumers outside the producer build will not automatically receive `vendor.jar`; tests inside the monorepo pass while downstream runtimes fail.

Verification method: publish to a **test repository with metadata**, create a **separate consumer project**, declare only the library's GAV, and run compile/test/runtime without copying `libs/`. If the consumer misses classes, fix the publication/dependency modeling rather than telling users to copy files manually.

Bundling binaries into a fat JAR/shadow JAR is not an automatic silver bullet either; you must evaluate licensing, duplicate classes, resource merging, security scanning, and library upgrade paths.

## 13. Migration Paths Away from Local JARs

**Case A — Source in the same build:** replace `flatDir { dirs("../lib/build/libs") }` with `implementation(project(":lib"))` when `:lib` is an included project with appropriate plugins. Gradle wires task/artifact dependencies automatically.

**Case B — Source across multiple repositories:** consider composite builds (`includeBuild`) and dependency substitution, with paths/checkouts explicitly provisioned by CI. Never rely on a `../my-local-lib` folder that only exists on a laptop.

**Case C — Binaries released by an internal team:** publish Maven/Ivy artifacts + POM/`.module` from the producer to an internal repository with permissions, version policy, checksums, and release workflows. Consumers use `group:name:version` rather than reading raw files.

**Case D — Vendor provides only a JAR:** if permitted, create an internal publication with verified metadata and declare transitive dependencies accurately. During transition, record checksums, license, provenance, owner, exception approval, and runtime tests. Never spoof the publisher's coordinates.

**Case E — Currently using `mavenLocal()` for dev loops:** enable only during local diagnostics when needed; never let CI/releases depend on it. Use a staging repository or source dependency instead.

## 14. Verification with the Gradle CLI

Assuming the project applies the Java plugin:

```bash
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration compileClasspath
./gradlew dependencyInsight --dependency api --configuration runtimeClasspath
./gradlew run --stacktrace
./gradlew dependencies --configuration runtimeClasspath --info
```

- `dependencies` displays the graph; it does not prove artifact bytes or provenance.
- `dependencyInsight` reports selection/version for a module with GAV; bare `files(...)` lacks equivalent metadata to inspect.
- `runtimeClasspath` helps catch missing classes that surface only at runtime; `compileClasspath` alone may still compile.
- `--stacktrace` pinpoints the root cause of a failed `run` task.
- `--info` can surface additional resolution logs, though it does not guarantee every artifact origin is shown.
- `--refresh-dependencies` re-checks metadata per policy; **it does not generate missing POMs**.
- `--offline` uses cached data; **it does not prove** a fresh runner can download from repositories.

In PowerShell, replace `./gradlew` with `.\gradlew.bat`. To verify reproducibility, clone the project on a clean runner without manually installing JARs into Maven local. Run compile **and** runtime/integration tests; verify the transitive graph, artifact checksums, repository origins, and publication metadata. Never wipe another user's cache to simulate CI.

## 15. Security and Performance

Additional risks of bare JARs or local repositories:

- **Provenance:** unclear who published the artifact, from where, and under what license; filenames can be spoofed.
- **Integrity:** bytes inside `lib-1.0.jar` in a local/shared folder can be altered silently; checksums/signatures and auditing are needed.
- **Class shadowing:** `fileTree` and multiple JARs with duplicate classes can yield classpath-order-dependent behavior.
- **Transitive vulnerabilities:** missing graphs hide actually invoked or bundled modules from scanners and lockfiles.
- **Security confusion:** private groups queried on public repos when content filters are wrong.
- **Caching:** mutable local artifacts force Gradle to restrict dependency caching; immutable remote repos cache much better.
- **Reproducibility:** one developer has a Maven local JAR that CI lacks; builds pass/fail depending on the machine.
- **Publication:** consumers never receive file dependencies if they are not modeled as module dependencies.

Controls to combine: trusted repositories, `exclusiveContent`/group filters, immutable releases, dependency locking, dependency verification, SBOM/license scanning, runtime tests, and clean CI. **No tool can reliably guess missing dependencies from a metadata-free JAR.**

## 16. Common Errors and Remedies

| Symptom | Possible Cause | Remedy |
| --- | --- | --- |
| `NoClassDefFoundError` running a local JAR | Undeclared transitive dependency | Check vendor docs, declare properly, and publish metadata |
| Compile passes, `run` fails | Runtime needs another helper not needed at compile time | Inspect `runtimeClasspath`, add runtime/integration tests |
| `flatDir` is first, yet remote artifact is picked | Real metadata takes precedence over `flatDir` metadata | Do not override with `flatDir`; fix repository/publisher |
| `Could not find g:n:v` despite file in `libs` | Wrong filename/version or folder | Verify exact artifact name/`dirs` and GAV |
| Local passes, CI missing dependency | JAR exists only in Maven local/laptop | Publish to internal repository or use source dependency |
| Same GAV, different binary | Maven local was overwritten | Use immutable releases and integrity checks |
| `fileTree` pulls in unwanted JARs | Wildcard scans whole folder | Specify explicit files or external GAVs |
| Enabled `artifact()`, yet helper is missing | Fallback does not invent transitive metadata | Fix POM/`.module` or justified metadata rule |
| Used `@jar` and runtime misses libraries | Artifact-only notation skips module metadata | Use normal GAV coordinates |
| `maven { url = uri("libs") }` still fails to find | Flat folder lacks Maven layout | Publish with proper Maven layout + POM |
| Publication missing vendor JAR downstream | File dependencies are not published as GAVs | Publish vendor dependency with metadata; test external consumer |
| Internal dependency resolved from public repo | Missing content filter | Use `exclusiveContent`/group allowlist |
| Build too slow probing Maven local | Mutable local repo limits caching | Disable Maven local by default in CI/releases |
| IDE compiles while CLI fails | IDE has its own classpath | Use the Wrapper and test via clean CLI/CI |
| `No matching variant` | Producer metadata/attributes mismatch | Fix publication/variant configuration |
| Another machine fails to build offline | Cache lacks distribution/dependencies | Standardize repos/network; do not rely on private caches |

## 17. Pre-Commit Checklist

- [ ] Verified artifact origin, owner, license, checksum, GAV, and version policy.
- [ ] Not using `mavenLocal()` as a default source for CI/releases.
- [ ] Not using `flatDir` to override any module with real metadata.
- [ ] Not using uncontrolled `fileTree` wildcards for production classpaths.
- [ ] Not hardcoding any user-specific paths or folders outside the checkout.
- [ ] Transitive dependencies of legacy JARs are known and covered by runtime tests.
- [ ] Not treating `metadataSources { artifact() }` / `@jar` as a metadata-generation fix.
- [ ] Repositories and content filters protect internal groups.
- [ ] Gradle Wrapper, proper remote/staging repositories, immutable releases, and verification are in place.
- [ ] Publications include valid POM/Gradle Module Metadata and can be resolved by a separate consumer.
- [ ] Tested on a clean CI runner without manual JAR copying.
- [ ] Migration plan documented if any local JAR remains temporarily.

## 18. Key Takeaways

- **`flatDir`** finds artifact files, synthesizes ad-hoc metadata, **does not read POM/Ivy**, and cannot discover transitives automatically.
- **`mavenLocal()`** can contain metadata, yet as a local cache can become incomplete/overwritten and is non-reproducible across machines.
- **Local Maven/Ivy repos** can hold real POM/`.module` metadata; they still require proper layout and policies, unlike a flat directory.
- **`files(...)`/`fileTree(...)`** lack module metadata; file dependencies are not published outward like regular GAVs.
- **`artifact()`/`@jar`** do not fix missing metadata or transitives.
- **Real metadata takes precedence over `flatDir`** in Gradle.
- **Standard alternatives:** project/composite dependencies when source is available, or publishing binaries + metadata to a trusted repository when distributing libraries.

## Official Documentation

- [Gradle — Repository Types](https://docs.gradle.org/current/userguide/supported_repository_types.html): `flatDir`, `mavenLocal`, local Maven/Ivy.
- [Gradle — Declaring Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies_basics.html): file dependencies and publishing limitations.
- [Gradle — Supported Metadata Formats](https://docs.gradle.org/current/userguide/supported_metadata_formats.html): POM, Ivy, Gradle Module Metadata, artifact fallback.
- [Gradle — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): repository order, dependency sources.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): content filtering and dependency confusion.
- [Gradle — Resolving Specific Artifacts](https://docs.gradle.org/current/userguide/resolving_specific_artifacts.html): artifact-only notation.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html), [Maven Publish](https://docs.gradle.org/current/userguide/publishing_maven.html): replacing local binaries.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html), [Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): controlling versions and integrity.
