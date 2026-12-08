# Metadata Caching, Changing Modules, Offline Mode, and refresh-dependencies in Gradle

## 1. Objective: Understand Exactly What Gradle “Caches”

A Gradle command like `./gradlew build` can run fast on the second execution because it does not have to re-download dependencies. Yet the difference between two builds does not come solely from JAR files already sitting on disk. Gradle also stores **metadata from the dependency resolution process**: the version selected for a dynamic version, module and transitive dependency info, artifact info, and even the result “module does not exist in this repository.”

When a dependency changes on the server while Gradle still uses an older copy, the four concepts in the title are easily confused:

1. **Metadata cache**: stored records of module/artifact lookup and resolution outcomes, tied to each repository and lookup timestamp.
2. **Changing module**: a module that can be **republished under the same version**, such as Maven `1.0-SNAPSHOT` or a dependency marked `changing = true`.
3. **Offline mode**: the `--offline` flag tells Gradle **not to access the network for dependency resolution**, using cached dependency data instead.
4. **Refresh dependencies**: the `--refresh-dependencies` flag asks Gradle to **recheck resolution data and artifacts against repositories** rather than trusting ordinary cache expiration; it **does not delete the cache and does not force re-downloading every JAR**.

This lesson belongs to Gradle's **Dependency Resolution** section. Examples use **Groovy DSL** (`settings.gradle`, `build.gradle`), Gradle Wrapper, and Java 17. The main hands-on uses a fixed-version library for a runnable Java program; the dynamic/changing experiments are separate variants requiring an appropriate repository and publish permissions if you want to observe a module actually changing.

After this lesson, you can distinguish the metadata cache from the artifact cache and other caches; pick `--offline` vs. `--refresh-dependencies` appropriately; tune the two distinct TTLs; diagnose why an “old” version/JAR keeps appearing; and design CI setups that avoid overloading repositories or making builds non-reproducible.

## 2. When Gradle Resolves Dependencies: Which Steps Can Be Cached?

Suppose the build script declares:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

When a task needs `compileClasspath` or `runtimeClasspath`, Gradle roughly performs:

~~~text
build.gradle: requested group:name:version
                   |
                   v
         Identify configuration and attributes
                   |
                   v
      Query metadata from repositories
            |                |
         cached       needs network check
            |                |
            +--------+-------+
                     |
                     v
       Select component, version, and variant
                     |
                     v
       Locate artifact metadata and JAR
            |                |
         JAR cached     JAR missing/changed
            |                |
            +--------+-------+
                     |
                     v
        Provide files on task classpath
                     |
                     v
          compileJava / test / run / ...
~~~

Gradle can reuse a downloaded file while still **contacting the repository to validate metadata or checksums**, or it may have metadata cached without yet having the actual artifact needed by a task. Thus seeing `commons-lang3-3.17.0.jar` on disk **does not prove every graph, configuration, and repository is ready to run offline**.

### 2.1. Two Main Layers of the Dependency Cache

Inside `$GRADLE_USER_HOME/caches`, Gradle's dependency cache typically has two components:

| Layer | Data | Why Needed |
| --- | --- | --- |
| **File store** | Downloaded binary/JAR files and raw metadata files such as POM, Ivy, Gradle Module Metadata | Avoids re-downloading identical bytes; artifact files are typically stored by checksum |
| **Binary metadata store** | Dynamic version resolution results, module metadata, artifact metadata, paths to downloaded artifacts, not-found results | Reduces repository lookups and keeps resolution decisions consistent within TTL |

Typical directory layout:

~~~text
GRADLE_USER_HOME/
├── caches/
│   ├── modules-2/
│   │   ├── files-2.1/
│   │   │   └── ... artifacts and metadata keyed by checksum ...
│   │   └── metadata-2.xxx/
│   │       └── ... internal metadata indices ...
│   ├── build-cache-1/
│   └── ... other Gradle caches ...
├── wrapper/
│   └── dists/
└── daemon/
    └── ...
~~~

`metadata-2.xxx` is an **illustration of internal format naming**; the trailing number depends on the Gradle version—do not hardcode it into build scripts or delete an individual index file treating it as a stable API. `GRADLE_USER_HOME` defaults to `~/.gradle` on Unix/macOS, though it can differ if a user/CI sets the environment variable or passes `--gradle-user-home`.

**Do not confuse these**:

- `~/.gradle/caches/modules-2`: **dependency cache** (module metadata and downloaded files).
- `~/.gradle/caches/build-cache-1`: local **Build Cache** for **task outputs**.
- `<project>/.gradle/configuration-cache`: **Configuration Cache** for configuration state and task graph.
- `<project>/build`: project build/task outputs.
- `~/.gradle/wrapper/dists`: Gradle distributions downloaded/installed by the Wrapper.

These are distinct mechanisms. `--refresh-dependencies` targets **dependency resolution**; it does not clear the Build Cache, Configuration Cache, `build` directory, or Gradle Wrapper distributions.

### 2.2. Metadata Also Caches “Not Found” Answers

Suppose Gradle searched repository A for `com.example:does-not-exist:1.0` and got a not-found result. The metadata cache can store this **negative lookup** to avoid sending the same futile request repeatedly. If an artifact is subsequently published at those exact coordinates, a normal resolve may still rely on the cached negative result. Checking with `--refresh-dependencies` can force Gradle to re-query **configured repositories**.

Yet refreshing **does not turn wrong coordinates into right ones**, nor fix permission errors or a repository lacking the artifact. Always check:

1. Are group/module/version accurate?
2. Which repository actually hosts the artifact?
3. Does CI have valid credentials/proxy/truststore?
4. Does the module have metadata compatible with the Maven/Ivy repository type?
5. Is Gradle being run with `--offline`?

Do not attach a rigid “24 hours for all not-found results” rule as an absolute law: lifetime and expiration of entries depend on metadata type, resolution strategy, and circumstances. The two default TTLs to remember below are for **dynamic versions** and **changing modules**.

### 2.3. Per-Repository Metadata Caching and “Sticky Repositories”

Gradle does not store metadata in one global table ignoring origin. The metadata cache is organized **per repository**, where repositories are identified by properties such as **URL, type, and layout**. Once a module has been resolved from a specific repository, Gradle preserves that source association (**repository stickiness**) to reduce the risk of identical coordinates unexpectedly swapping contents from another repository.

Suppose a project uses:

~~~groovy
repositories {
    maven {
        url = uri('https://repo.example.org/releases')
    }
    mavenCentral()
}
~~~

This is an **illustrative configuration snippet**; the URL `repo.example.org` is not a live repository to test against. If a module previously came from the internal repository, Gradle will not arbitrarily switch it to Maven Central when the internal repo lacks an artifact or temporarily fails. Changing URLs, reordering repos, changing CI environments, or changing credentials can alter resolution; `--refresh-dependencies` does not substitute for identifying the right artifact source.

**The file store can deduplicate identical bytes** if checksums match, yet **metadata and provenance associations** still respect per-repository boundaries. That is one reason “I see the file in the cache” does not equate to “Gradle will use it for every configuration/repository.”

## 3. Three Version Types: Fixed, Dynamic, and Changing

Do not equate a **dynamic version** with a **changing module**. They describe **two different kinds of mutability**.

| Type | Example | What Can Change | What Does Gradle Cache? |
| --- | --- | --- | --- |
| **Fixed, non-changing** | `3.17.0` | By proper release convention, contents of the same version **should not change** | Module metadata/artifacts; not periodically rechecked as a fresh publish of the same version |
| **Dynamic version** | `3.+`, `latest.release` | The **specific version selected** can change when a new release appears | Mapping of dynamic request → concrete version |
| **Changing module** | `1.0-SNAPSHOT`, or `1.0` marked `changing = true` | **Contents/metadata of that exact version** can be republished | Module metadata and artifacts of the selected version |

Illustrative example:

~~~groovy
dependencies {
    // Fixed release: concrete dependency that should be immutable.
    implementation 'org.apache.commons:commons-lang3:3.17.0'

    // Dynamic selector: Gradle picks a matching 3.x version.
    // Use only when actively accepting results that change over time.
    // implementation 'org.apache.commons:commons-lang3:3.+'

    // Maven SNAPSHOT: Gradle recognizes this coordinate as changing.
    // Requires a real artifact in the corresponding repository.
    // implementation 'com.example:internal-lib:1.0-SNAPSHOT'
}
~~~

The two commented lines are **alternative options**, not three same-named dependencies to enable simultaneously. `3.+` can pick a different release in future resolutions; yet **a selected release does not become changing** merely because its selector was dynamic. Conversely, `1.0-SNAPSHOT` is a fixed version name whose **contents can change**.

### 3.1. A Fixed Version Does Not Guarantee Fully Reproducible Builds

Pinning `3.17.0` is better than dynamic versions for reproducibility, yet a build can still drift if:

- An artifact in a repository is **unconventionally republished** under the same version.
- Repositories/metadata or variant selection differ between dev machines and CI.
- A transitive dependency uses a dynamic selector or changing module.
- Plugin/build script dependencies use dynamic versions.
- Tasks consume external environment or service inputs.

For production releases, pair fixed versions with **dependency locking** (recording selected versions), **dependency verification** (appropriate checksum/signature/trust rules), repository policies, and CI tests. Locking versions does not replace byte verification, and verification does not automatically lock selected versions.

### 3.2. A Dynamic Version Is a Selection Result, Not a “3.+” JAR File

When you write:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.+'
}
~~~

Gradle must inspect acceptable versions in repositories and **select a concrete version**, such as a release in the 3.x line. The selection outcome is **cached for 24 hours by default**. While the cache remains valid, a brand-new release appearing on the server may not trigger an immediate reselection.

The 24-hour mark here applies to the **dynamic selector resolution result**. It **does not mean** every fixed JAR is re-downloaded every 24 hours.

### 3.3. A Changing Module Keeps Its Coordinate While Its Artifacts Can Change

In an internal repository, a team might publish multiple times:

~~~text
com.example:payment-client:2.0-SNAPSHOT
Publish 1  -> JAR contains implementation A
Publish 2  -> JAR contains implementation B
(Requested Gradle coordinate remains payment-client:2.0-SNAPSHOT)
~~~

Gradle must check whether the **metadata and artifacts of a module marked changing** have changed. By default, this info is **cached for 24 hours**; within the TTL, builds may keep using the cached copy even if the server received a republish.

**Snapshots are meant for development/sharing unstable builds**, not long-term release management. For Maven repositories, versions ending in `-SNAPSHOT` are treated by Gradle as changing. However, if a publisher republishes a normal version like `2.0`, Gradle **does not automatically know it is changing**; consumers may have to mark `changing = true` or—better—fix publishing so every release has an immutable version.

## 4. Declaring a Changing Dependency in Groovy DSL

For a properly published Maven SNAPSHOT:

~~~groovy
repositories {
    maven {
        url = uri('https://repo.company.example/snapshots')
        // Example internal URL; replace with an actual repository.
    }
}

dependencies {
    implementation 'com.example:payment-client:2.0-SNAPSHOT'
}
~~~

Gradle automatically treats `-SNAPSHOT` versions as changing per standard Maven resolution conventions. This is a **snippet depending on a real internal repository**, not a publicly runnable demo. It will not run against Maven Central alone unless the artifact is published there.

If a module **lacks the SNAPSHOT suffix** yet is actually republished under the same version, mark it:

~~~groovy
dependencies {
    implementation('com.example:payment-client:2.0') {
        changing = true
    }
}
~~~

`changing = true` is a property on the **dependency declaration**. It tells Gradle to treat this module's contents as mutable over time, without turning the requested coordinate `2.0` into a dynamic selector.

**Do not use `changing = true` as a cure-all for every error.** It increases remote metadata/artifact rechecks, reduces cache effectiveness, and still cannot fix a repository missing the module, wrong group/name/version, or expired credentials. For properly released artifacts, keeping versions immutable and publishing new versions is best.

### 4.1. When Metadata Changes While the JAR Stays the Same

With a changing module, two independent kinds of changes can occur:

- POM/Gradle Module Metadata adds/removes **transitive dependencies** or changes variants/attributes.
- The JAR artifact changes bytes while keeping the same coordinates.

Gradle must inspect both module info and the artifacts actually needed by the configuration. Therefore, **checking only one JAR's timestamp** is insufficient to confirm the dependency graph is up to date. After refreshing, check `dependencies`/`dependencyInsight` and actual classpath/task outputs.

### 4.2. Snapshots and Timestamped Maven Snapshots

A Maven snapshot repository can publish timestamped snapshot artifacts alongside `maven-metadata.xml` to identify the latest snapshot. On the consumer side, Gradle can still request `2.0-SNAPSHOT`; repository metadata locates the corresponding build. How the server stores/prunes older snapshots, access permissions, and retention policies belong to the repository manager.

If a repository manages snapshot metadata incorrectly, shortening TTLs or clearing caches will not fix source data. Inspect via repository tools or ask maintainers to verify the publication and metadata before editing the build.

## 5. Two Distinct TTLs: `cacheDynamicVersionsFor` and `cacheChangingModulesFor`

Gradle provides two methods on `ResolutionStrategy`:

| API | What Expires | Default | Example Usage |
| --- | --- | --- | --- |
| `cacheDynamicVersionsFor` | Mapping dynamic selector → selected version, e.g., `3.+` → `3.17.0` | **24 hours** | Check for new releases every 10 minutes |
| `cacheChangingModulesFor` | Cached metadata/artifacts of **changing modules**, e.g., `2.0-SNAPSHOT` | **24 hours** | Check for snapshot updates every 5 minutes |

Complete Groovy DSL example you can add to a Java project's `build.gradle`:

~~~groovy
configurations.configureEach {
    resolutionStrategy {
        cacheDynamicVersionsFor 10, 'minutes'
        cacheChangingModulesFor 5, 'minutes'
    }
}
~~~

Explanation:

- `configurations.configureEach` configures the project's configurations lazily when needed, without forcing immediate resolution.
- `resolutionStrategy` holds the resolution policy per configuration.
- `cacheDynamicVersionsFor 10, 'minutes'` controls how long dynamic version selection results are reused.
- `cacheChangingModulesFor 5, 'minutes'` controls how long changing-module metadata/artifacts are reused.
- Both apply to the **configured project configurations**; do not assume they automatically change TTLs for plugin/buildscript dependencies or included builds.

**Do not swap the two APIs.** For `1.0-SNAPSHOT`, wanting to recheck **the contents of a single version** calls for `cacheChangingModulesFor`. For `3.+`, checking whether a new release exists calls for `cacheDynamicVersionsFor`.

### 5.1. What Does a TTL of 0 Mean?

You can write:

~~~groovy
configurations.configureEach {
    resolutionStrategy {
        cacheDynamicVersionsFor 0, 'seconds'
        cacheChangingModulesFor 0, 'seconds'
    }
}
~~~

A TTL of 0 causes entries of that kind to **expire immediately and typically revalidate on every resolution**, convenient in specialized snapshot development setups. It **is not a command to delete the whole cache**, nor does it force every fixed-version JAR to re-download. Revalidation may simply issue a metadata/checksum check against the server and reuse already-cached bytes.

Do not set TTL 0 across all modules in CI just “to be safe”: it increases network traffic and latency, and makes builds fragile against repository outages. Usually scope policies to relevant configurations, or switch to snapshot/release publications with explicit versions/commits.

### 5.2. TTL Does Not Mean “Gradle Definitely Downloads After N Minutes”

When an entry expires:

1. Gradle **can contact the repository** to verify whether the entry is unchanged or a newer one exists.
2. If metadata/artifacts are unchanged, Gradle can keep the cached data/JARs.
3. If the repo is unreachable, resolution may fail depending on metadata/cache state and mode.
4. If no task needs to resolve the configuration, Gradle does not contact the server even after the TTL elapses.

TTLs control **when to recheck** during a resolution run, not a background timer downloading dependencies while Gradle isn't running.

## 6. Offline Mode: What Does `--offline` Actually Do?

Commands:

~~~bash
./gradlew --offline build
./gradlew --offline dependencies --configuration runtimeClasspath
~~~

enable **offline dependency resolution**: Gradle uses cached modules/metadata/artifacts and **does not access the network for dependency resolution**. If the cache lacks sufficient metadata or needed artifacts, the build normally **fails** instead of downloading missing pieces.

It does not mean:

- “It works even if dependencies were never downloaded.”
- “Gradle will pick any random JAR with a matching name on disk.”
- “All tasks and plugins are blocked from network access”: custom tasks, `Exec` commands, tests, and external tools can **still make network calls**, because `--offline` is not an OS firewall.
- “The Wrapper won't need a Gradle distribution”: the Wrapper must already have the distribution prepared; `--offline` does not conjure `wrapper/dists`.
- “Gradle toolchain auto-provisioning is guaranteed offline”: if a new JDK must be downloaded, prepare it beforehand.

**Prerequisites for offline success:** Gradle distribution, JDK/toolchain, plugin artifacts, and all needed dependency graphs/tasks must be appropriately prepared/cached. Having run `help` online does not prove `compileJava` or `test` already has all required JARs.

### 6.1. Warming the Cache Before Working Offline

On an online machine, inside the Section 8 demo project:

~~~bash
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath
./gradlew build
~~~

After needed artifacts have downloaded successfully, test:

~~~bash
./gradlew --offline build
./gradlew --offline dependencies --configuration runtimeClasspath
~~~

If they succeed, that proves only that **that specific graph and those executed tasks** have enough data in the current cache. Adding a plugin, adding a test dependency, switching Java toolchain, or changing Gradle version may require network access again.

### 6.2. Do Not Use Offline Mode to “Work Around” Repository Errors Permanently

If an old dependency cache has a module copy, `--offline` can help you work temporarily during a repository outage. However, results can be **stale** for dynamic/changing dependencies and unverified against the latest server state.

When network returns, resume normal resolution or use `--refresh-dependencies` when checking updates. If builds must reliably run disconnected, **pin versions, use locking/verification, and pre-populate offline caches** rather than toggling offline ad hoc.

### 6.3. Offline When Switching Repositories

If you switch from repository A to B, metadata tied to A does not automatically become valid metadata for B. A Maven artifact file already in the file store can be reused by Gradle when checksums/info match, yet **offline resolution can still fail** because B has no cached metadata entry. This is repository isolation/stickiness behavior, not Gradle “failing to see the JAR file.”

## 7. `--refresh-dependencies`: Revalidating, Not Deleting the Cache

Commands:

~~~bash
./gradlew --refresh-dependencies build
./gradlew --refresh-dependencies dependencies --configuration runtimeClasspath
~~~

tell Gradle that on this invocation, **do not simply trust cached dependency resolution results**; recheck repository sources for dependencies being resolved. Useful when:

- A changing/SNAPSHOT module was republished and you want updates before the TTL expires.
- A dynamic selector might match a newer release.
- Metadata cache recorded “artifact not found” while the artifact was just published.
- A repository proxy or metadata was fixed and you want to verify.

**Very important point:** `--refresh-dependencies` **does not force re-downloading every JAR**. Gradle can use HTTP HEAD requests, checksums, or equivalent checks to confirm a cached file is **unchanged** and reuse it. Seeing multiple HTTP requests does not mean transferring full JAR bytes repeatedly.

This flag also **does not delete** `$GRADLE_USER_HOME/caches`, change `repositories` config, fix wrong versions, make nonexistent plugin artifacts appear, or guarantee offline readiness.

### 7.1. Refresh Is Per-Invocation; TTL Is Ongoing Policy

| Need | Choice |
| --- | --- |
| Check if a just-published SNAPSHOT updated | Run once with `--refresh-dependencies` |
| Daily CI checks dynamic selectors every few hours | Configure an appropriate TTL or use locking/fixed versions |
| User needs to work disconnected | `--offline` with a pre-warmed cache |
| Release version was explicitly bumped in build.gradle | Run normal build; refresh only if stale metadata/cache suspected |
| Re-run all tasks even if outputs are up-to-date | `--rerun-tasks`, **distinct from refresh dependencies** |
| Delete task outputs under `build/` | `clean` task or controlled output removal, **distinct from refresh dependencies** |

Do not combine `--offline` and `--refresh-dependencies` as a “magic trick”: they target **opposite goals** (avoiding repository access vs. forcing repository revalidation). Pick one per your goal instead of combining them and expecting both updates and zero network use.

### 7.2. Does Refresh Help with Wrong Dependency Coordinates?

No. If a project requests:

~~~groovy
dependencies {
    implementation 'example.nonexistent:wrong-name:999.0'
}
~~~

and no repository publishes those coordinates, `--refresh-dependencies` still fails. It only forces a recheck; it cannot guess the right module name or fix credentials. On resolution errors, inspect **repositories searched**, HTTP status, missing metadata/variants, and coordinates first.

### 7.3. Refresh vs. the Changing Flag Have Different Roles

If a module was republished multiple times under the same `1.0` release version while Gradle treats it as fixed, a single `--refresh-dependencies` can pick up the change. Still, relying on manual refreshes across every machine is poor release hygiene. Instead:

- **Prefer publishing immutable versions**, such as `1.0.1` or commit-tagged versions.
- If overwriting contents under the same version is unavoidable, mark the dependency `changing` and set an appropriate development TTL.
- In production, fix versions/artifacts with locking and verification; avoid uncontrolled moving targets.

## 8. Complete Java 17 Demo: Observing Caching with Fixed Dependencies

The following demo **is runnable** with a compatible Gradle Wrapper, a discovered JDK 17 (or configured toolchain resolver), and network access to Maven Central on initial download. It does not require publishing libraries yourself. Its goal is practicing both CLI flags **without dependencies drifting over time**.

### 8.1. Project Structure

~~~text
dependency-cache-demo/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    └── main/
        └── java/
            └── demo/
                └── CacheDemo.java
~~~

This is the layout of a project **that already has a valid Gradle Wrapper**. `gradle-wrapper.jar` and `gradle-wrapper.properties` must be generated properly; do not replace them with empty files.

### 8.2. `settings.gradle`

~~~groovy
rootProject.name = 'dependency-cache-demo'
~~~

### 8.3. `build.gradle`

~~~groovy
plugins {
    id 'application'
}

repositories {
    mavenCentral()
}

dependencies {
    // Fixed release: intentionally not using SNAPSHOT or dynamic versions.
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.CacheDemo'
}
~~~

Explanation:

- The application plugin provides `run`, `installDist`, `distZip`, and related Java tasks; core plugins take no version.
- `mavenCentral()` is the repository for project dependencies (distinct from external plugin resolution).
- `implementation` puts Commons Lang3 on the Java compile/runtime classpaths.
- `3.17.0` is a fixed version so demo output does not change when newer releases ship.
- `java.toolchain` selects JDK 17 for supported Java tasks; it does not automatically alter the JVM running the Gradle Daemon.

### 8.4. `src/main/java/demo/CacheDemo.java`

~~~java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class CacheDemo {
    private CacheDemo() {
    }

    public static void main(String[] args) {
        String input = args.length == 0 ? "Gradle" : args[0];
        System.out.println("reverse=" + StringUtils.reverse(input));
    }
}
~~~

This is a complete Java 17 program. Public class `CacheDemo` lives in `CacheDemo.java` and package `demo`. `StringUtils` requires the Commons Lang JAR on the classpath. If compiling standalone with `javac`, pass that JAR via `-cp`; Gradle handles this automatically via `implementation`.

### 8.5. First Dependency Download and App Run

On Linux/macOS, at the project root:

~~~bash
./gradlew -q run
./gradlew -q run --args='Hello'
~~~

Java main stdout for the two runs respectively:

~~~text
reverse=eldarG
~~~

and:

~~~text
reverse=olleH
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat -q run
.\gradlew.bat -q run --args="Hello"
~~~

Both strings are the **exact** result of `StringUtils.reverse` on ASCII inputs `Gradle` and `Hello`. Gradle or the JDK may emit extra environment warnings/metadata; this only describes stdout produced by `CacheDemo.main`.

### 8.6. Inspecting the Dependency Graph, Then Trying Offline

~~~bash
./gradlew -q dependencies --configuration runtimeClasspath
./gradlew -q dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath

./gradlew --offline -q run
./gradlew --offline -q dependencies --configuration runtimeClasspath
~~~

If `run` and resolution succeeded earlier and **the Wrapper distribution/JDK/needed plugin dependencies are present**, the offline commands will typically pass. This verifies cache completeness for **this exact graph**. Never run `clean` expecting it to test metadata caching: `clean` removes project outputs, not the Gradle User Home dependency cache.

### 8.7. Refreshing and Observing Network Behavior

~~~bash
./gradlew --refresh-dependencies --info dependencies --configuration runtimeClasspath
./gradlew --refresh-dependencies -q run
~~~

Read `--info` to see whether Gradle checks metadata/repositories or reuses artifacts. Exact logs depend on Gradle version, server, proxy, and cache state; **there is no fixed HTTP stdout** guaranteed beforehand. Because Commons Lang `3.17.0` in the demo is a fixed release, if the repository is unchanged, refreshing usually **changes neither the version nor Java output**.

Reasonable expectations:

| Run | Expected Resolution Behavior | Expected Program Output |
| --- | --- | --- |
| First online run, cold cache | May need to download metadata and JAR | `reverse=eldarG` |
| Subsequent online run, valid cache | Reuses metadata/files, less network traffic | `reverse=eldarG` |
| Offline after warming cache | No network access for dependency resolution | `reverse=eldarG` |
| Refresh after warming cache | Revalidates source; may not re-download JAR | `reverse=eldarG` |

Do not use download byte count or request count as the sole criterion: a caching proxy/repository can respond differently while the selected dependency remains identical.

### 8.8. Comparing with Standalone Java Execution

If you already have the Commons Lang JAR locally (for example, fetched from a repository), you can try:

~~~bash
# Linux/macOS: LANG_JAR is the path to commons-lang3-3.17.0.jar.
javac -cp "$LANG_JAR" -d out src/main/java/demo/CacheDemo.java
java -cp "out:$LANG_JAR" demo.CacheDemo Hi
~~~

Output:

~~~text
reverse=iH
~~~

On Windows, the classpath separator is `;` instead of `:`. This is an **optional experiment**; if `LANG_JAR` does not point to a valid JAR, `javac` cannot find `StringUtils`. Using the Wrapper is recommended because it manages classpaths and transitive dependencies automatically.

## 9. Separate Experiment: Dynamic Version and Version Selection TTL

To observe **cacheDynamicVersionsFor**, replace the Commons Lang dependency **in a copy of the demo**:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.+'
}
~~~

And add (outside `dependencies`):

~~~groovy
configurations.configureEach {
    resolutionStrategy {
        cacheDynamicVersionsFor 10, 'minutes'
    }
}
~~~

This is an **alternative experimental configuration**, not something to paste over the main `build.gradle` without removing the old dependency line.

Run:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew --refresh-dependencies dependencies --configuration runtimeClasspath
~~~

In the report, look for an arrow like:

~~~text
org.apache.commons:commons-lang3:3.+ -> 3.x.y
~~~

`3.x.y` here is a **placeholder for the version selected at runtime**, not literal output. Do not hardcode a specific version because Maven Central may publish new releases after this article was written.

Key points to explain:

1. `3.+` requests a matching version in line 3, without pinning a single number.
2. Gradle caches the **selected version** for the dynamic selector during the TTL, defaulting to 24 hours if not overridden.
3. When the TTL expires or `--refresh-dependencies` is passed, Gradle can check the repository for newer releases.
4. If no new release exists, the selected version stays the same. **“Refresh” does not guarantee choosing a different version.**
5. For reproducible builds, switch back to fixed versions/locking once the needed version is determined.

This experiment observes dynamic versions. It **does not directly demonstrate a SNAPSHOT JAR changing contents under the same version**.

## 10. Separate Experiment: Changing Modules in an Internal Repository

No public Maven SNAPSHOT can **guarantee hourly content changes** to yield fixed stdout. Thus the following is a **verification procedure** for teams with a test Maven/Ivy repository and publish rights.

### 10.1. Setting Up the Scenario

Suppose a team has a module:

~~~text
Repository: https://repo.company.example/snapshots
Module:     com.example:demo-util:1.0-SNAPSHOT
Publish A:  describe() returns "A"
Publish B:  describe() returns "B"
~~~

The domain/repository above is illustrative only; do not treat it as an available endpoint.

In the consumer's `build.gradle`:

~~~groovy
plugins {
    id 'java'
}

repositories {
    maven {
        url = uri('https://repo.company.example/snapshots')
        // Provide credentials via CI/secret provider if required by repo.
    }
}

dependencies {
    implementation 'com.example:demo-util:1.0-SNAPSHOT'
}

configurations.configureEach {
    resolutionStrategy {
        cacheChangingModulesFor 5, 'minutes'
    }
}
~~~

This snippet is **complete enough to illustrate the configuration**, yet **not standalone runnable** without an actual test module/repository; that is an explicit boundary of publishing experiments.

### 10.2. Verification Sequence

1. Publish build A under `1.0-SNAPSHOT`, verifying server metadata/artifacts for this build.
2. Run the consumer online to download/resolve A, recording the selected module and checksum/file if repository tools allow.
3. Publish build B under the **same SNAPSHOT coordinate**, verifying server metadata updated.
4. Re-run the consumer within the TTL. While the metadata cache remains valid, Gradle may still use A.
5. Run the consumer with `--refresh-dependencies`, comparing output and resolved files after revalidation.
6. Try `--offline` once A or B is cached; confirm it uses the cached copy **without fetching updates from the server**.
7. Return the repository/demo to a clean state; never republish fixed production releases for testing.

In real cases, Gradle can use timestamped snapshots and metadata provided by the repository manager. If a server blocks HEAD requests, sits behind a caching proxy/CDN, or has an incomplete publish, verify on the server rather than guessing from Gradle flags.

### 10.3. Trying a Changing Version Without the SNAPSHOT Suffix

If an organization insists on republishing `1.0` at the same coordinates (not recommended), the consumer must declare:

~~~groovy
dependencies {
    implementation('com.example:demo-util:1.0') {
        changing = true
    }
}
~~~

Then `cacheChangingModulesFor` governs the recheck window. Still, better release management is publishing `1.0.1` to avoid mismatches across dev machines, CI, and production.

## 11. Diagnosing Caching with Commands and Logs

### 11.1. Common Command Set

~~~bash
# Ensure using the right Wrapper/Gradle version:
./gradlew --version

# Inspect app dependency graph:
./gradlew dependencies --configuration runtimeClasspath

# Why a module was selected:
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath

# Test using cache without contacting repositories:
./gradlew --offline dependencies --configuration runtimeClasspath

# Recheck repository/cache metadata:
./gradlew --refresh-dependencies --info dependencies --configuration runtimeClasspath
~~~

Only run configurations that actually exist in the project; `runtimeClasspath` typically comes from Java/Application plugins. For multi-project builds, use:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
~~~

The root project's report **does not substitute** for `:app`'s report. If root only configures subprojects without applying the Java plugin, it may not have `runtimeClasspath`.

### 11.2. `--info` and `--debug`

`--info` reveals additional detail on dependency resolution, repository requests, and cache hits. `--debug` is much more detailed, producing massive logs that **can include sensitive environment data**; enable it only when genuinely needed, control where logs are stored, and scrub secrets before sharing.

Analysis patterns:

| Observation | Possible Interpretation | Do Not Jump to Conclusion |
| --- | --- | --- |
| Log says file served from cache | Artifact bytes may be reused | That all metadata/repositories are fresh |
| HTTP HEAD/metadata request observed | Gradle revalidated a cache entry | That the JAR was definitely re-downloaded |
| Version arrow `1.+ -> 1.4` | Dynamic selector resolved to a concrete version | That version is always 1.4 on every machine/time |
| Cache hit in Configuration Cache | Gradle skipped the configuration phase | That the dependency cache is newest |
| Task `UP-TO-DATE` | Task inputs/outputs didn't require re-running | That no repository lookup occurred |
| Offline fails due to missing artifact/metadata | Cache is incomplete for this graph | That other JARs in cache are corrupt |
| Refresh still selects the old version | Repository has no newer version, selector/constraint holds it, or source metadata isn't updated | That Gradle ignored the refresh flag |

### 11.3. How to View the Selected Version

Example:

~~~bash
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
~~~

With dynamic versions, the report shows the **selected version at resolution time** and dependency paths. With SNAPSHOTs, the report still displays `1.0-SNAPSHOT` and does not prove whether **artifact bytes** are old or new; to verify actual content, compare checksums/artifacts or run deterministic comparison tests.

### 11.4. Corrupt Caches and Manual Deletion

If you suspect a corrupted local cache, first try:

1. Check versions/repositories/credentials.
2. Run once with `--refresh-dependencies`.
3. Inspect the actual error, checksums/verification.
4. Compare in a **controlled clean environment**, such as a temporary `GRADLE_USER_HOME` for testing.

Do not wipe all of `~/.gradle` on a shared development machine or runner: you may erase wrapper distributions, other caches, and settings, forcing every project to re-download. To test with an isolated user home on Unix/macOS:

~~~bash
mkdir -p /tmp/gradle-cache-test
GRADLE_USER_HOME=/tmp/gradle-cache-test ./gradlew --version
GRADLE_USER_HOME=/tmp/gradle-cache-test ./gradlew dependencies --configuration runtimeClasspath
~~~

This is an **isolated experiment**, not a mandatory “fix” command. Because the fresh home lacks the Wrapper/metadata, the first run may download the distribution and dependencies. On Windows PowerShell, set `$env:GRADLE_USER_HOME = 'C:\temp\gradle-cache-test'` in the terminal session before running `.\gradlew.bat ...`; remember to reset the environment afterward as needed.

## 12. Comparison with Build Cache and Configuration Cache

| Mechanism | What It Stores | Common Controls |
| --- | --- | --- |
| **Dependency cache** | Artifact files, module metadata, version selections, negative lookups | `--offline`, `--refresh-dependencies`, `cacheDynamicVersionsFor`, `cacheChangingModulesFor` |
| **Build Cache** | Outputs of cacheable tasks keyed by inputs/task implementation | `--build-cache` / `--no-build-cache`, local/remote build cache |
| **Configuration Cache** | Configuration/task graph state to skip configuration on cache hits | `--configuration-cache` / `--no-configuration-cache` |
| **Up-to-date checking** | History of task inputs/outputs to decide if a task must re-run | `--rerun-tasks` to force re-execution |
| **Wrapper distribution cache** | Gradle distributions downloaded/installed by the Wrapper | Wrapper config, Gradle version, and `GRADLE_USER_HOME` |

For example, a `compileJava` task might stay `UP-TO-DATE` even when a dependency graph has a dynamic selector whose TTL expired. When Gradle actually computes the classpath, it can revalidate dependency metadata to determine whether the task input (resolved classpath) changed. A Configuration Cache hit can change when Gradle evaluates inputs, yet it **does not mean dependency resolution is disabled altogether**.

### 12.1. `clean` Does Not Replace `--refresh-dependencies`

~~~bash
./gradlew clean build
~~~

`clean` deletes build outputs (per the clean task/plugins), forcing related tasks to rebuild outputs. It **does not force rechecking fresh metadata on remote repositories**. To intentionally check for new snapshots, use:

~~~bash
./gradlew --refresh-dependencies build
~~~

Likewise, `--rerun-tasks` forces task execution, whereas `--refresh-dependencies` targets **dependency resolution**. Both flags can be combined for separate needs when appropriate, though never assume stacking every flag solves all cache problems.

## 13. CI and Ephemeral Runners: Caching Safely

CI systems often spin up fresh containers/VMs per job; without caching, every job re-downloads the Gradle distribution and hundreds of dependencies. Options include:

1. Key CI caches by OS, Gradle version, JDK, and files affecting dependency declarations/lockfiles.
2. Use a reliable repository proxy/artifact manager to reduce download cost and enforce policy.
3. Pre-populate a Gradle User Home or dependency cache for offline environments, using a **metadata format compatible** with the Gradle version in use.
4. Use Gradle's supported **read-only shared dependency cache** if multiple containers share data; avoid uncoordinated concurrent writes to a binary metadata cache.
5. Use fixed versions, dependency locking, and verification for release pipelines; restrict SNAPSHOT/dynamic versions to acceptable environments.
6. Monitor cache hit/miss rates, metadata revalidations, and repo latency before lowering TTLs.

### 13.1. Precautions When Copying the Dependency Cache

Gradle's dependency cache can be copied across runners, yet when snapshotting a cache for distribution:

- Prefer caching `$GRADLE_USER_HOME/caches/modules-2` with matching metadata and file store, **not just a few stray JARs**.
- Exclude `*.lock` and `gc.properties` files when building a shared cache per Gradle docs.
- Ensure the Gradle versions producing and reading the cache share compatible metadata formats; a different Gradle version may issue extra remote requests to complete metadata.
- Never share a **concurrently writable** cache across multiple containers lacking proper locking/coordination.
- With a read-only dependency cache, follow the official mechanism separating the shared read-only store from each runner's writable cache.
- Do not confuse cache reuse with **checksum/signature verification**. Controlling artifact provenance remains essential.

### 13.2. Snapshot Policies by Environment

| Environment | Practical Recommendation |
| --- | --- |
| Developer machine integrating rapid changes | Changing snapshots with intentionally short TTL; refresh on urgent publishes |
| CI running daily unit tests | Prefer pinned deps; keep stable cache, do not force full refresh unnecessarily |
| Integration pipeline with internal SNAPSHOTs | Tune `cacheChangingModulesFor` for relevant configurations; record artifact/commit IDs |
| Release/production | Avoid mutable coordinates; pin versions, lock dependency graph, verify artifact integrity |
| Air-gapped/offline | Prefetch wrapper, JDK, plugins/dependencies, and exact repo metadata; test `--offline` beforehand |

Setting TTL 0 on every configuration across every job causes excessive requests and network fragility; use it selectively rather than treating it as the “safest default.”

## 14. Common Errors and Root-Cause Lookup

| Symptom | Possible Cause | Diagnostic Step |
| --- | --- | --- |
| Published new SNAPSHOT yet build still uses old code | Changing-module TTL still valid, server metadata stale, or proxy cache | `--refresh-dependencies`, check server metadata/checksum, `dependencyInsight`, real tests |
| Dynamic `3.+` does not select newly released version | Dynamic-version selection cache valid, repo metadata doesn't show release yet, or constraint bounds it | `--refresh-dependencies`, check selected version and constraints |
| `--refresh-dependencies` still cannot find artifact | Wrong repo/coordinate/credentials, unpublished artifact, or marker/variant mismatch | Check repositories searched and server; refresh doesn't fix bad config |
| Refresh makes network requests yet JAR didn't re-download | Server reports file/checksum matches cache | Normal revalidation behavior |
| Offline fails after an online `help` run | `help` didn't resolve all graphs/artifacts | Warm the needed tasks/dependencies/plugins and JDK |
| Offline fails after changing `GRADLE_USER_HOME` | Cache belongs to old home or Wrapper lacks distribution in new home | Prepare the new home properly; don't assume shared cache |
| Offline fails after adding a new dependency | Cache lacks new metadata/artifact | Run online first, then retry offline |
| Build is slow because every run hits the repo | TTL set too short/0, many dynamic/changing deps, too many repos | Increase TTL, pin versions, reduce repo count, measure with `--info` |
| JAR exists in cache yet Gradle won't use it | Different repository metadata, attribute/variant mismatch, different graph | Check project/configuration/repository stickiness; don't copy JARs manually |
| Switching module from repo A to B changes build | Repository-specific metadata and stickiness | Check URL/type/layout, auth, repo order, and cache state |
| Fixed release republished yet Gradle keeps old copy | Gradle assumes releases are immutable by convention | Publish a new version; use refresh/changing temporarily for special workflows |
| `clean` didn't update dependencies | clean deletes build outputs, not forcing resolution revalidation | Use refresh for its intended purpose |
| `--rerun-tasks` didn't download new JARs | Re-running tasks ≠ refreshing dependency cache | Use refresh/appropriate TTL |
| `--no-build-cache` still uses cached JARs | Build Cache differs from Dependency Cache | Expected behavior |
| Checksum error after refresh | Artifact changed on server, verification metadata mismatch, or untrusted source | Check integrity/verification; never disable security just to pass |
| Cache works on dev yet CI fails | Different Gradle metadata format/JDK/Wrapper/repo/credentials | Pin Wrapper/JDK, prepare cache properly, avoid unsafe shared writable caches |
| Repo 401/403 | Missing permissions/credentials, not cache TTL | Fix auth/secrets rather than waiting on TTL |
| Repo 404 right after publish | Publish incomplete, wrong coordinates, negative metadata cached | Check server, use refresh after confirming artifact exists |
| “Configuration cache” warning while debugging dependencies | Different cache with its own config violations | Read Configuration Cache report rather than tweaking dependency TTL |

### 14.1. Effective Diagnostic Sequence

~~~text
1. Is the error or stale version in a Gradle plugin, build script, or app?
                         |
                         v
2. Which project/configuration is resolving? :app:runtimeClasspath?
                         |
                         v
3. Version type: fixed, dynamic (1.+), or changing (SNAPSHOT)?
                         |
                         v
4. Which repository is the dependency resolved from?
                         |
                         v
5. Which cache TTL applies? Is --offline active?
                         |
                         v
6. dependencies + dependencyInsight to view selected version
                         |
                         v
7. If needed, try --refresh-dependencies --info on the right invocation
                         |
                         v
8. Compare server metadata/checksums, repositories, credentials, and tests
                         |
                         v
9. Fix declarations/publishing/TTL/CI; verify before and after
~~~

Refresh is not always step one. If you are looking at the wrong project/configuration, or at plugin resolution rather than app dependencies, refreshing may generate extra requests without giving you the needed answer.

## 15. Practice Exercises with Suggested Answers

### Exercise A — Distinguishing Dynamic from Changing

Two declarations:

~~~groovy
implementation 'org.apache.commons:commons-lang3:3.+'
implementation 'com.example:toolkit:1.0-SNAPSHOT'
~~~

These are **two illustrative lines placed in `dependencies { }`**, not a self-running demo if `com.example:toolkit` does not exist.

- Line 1: **dynamic selector**; Gradle caches the `3.+` → selected version mapping. TTL via `cacheDynamicVersionsFor`.
- Line 2: **changing module**; the version coordinate stays `1.0-SNAPSHOT` while contents can change. TTL via `cacheChangingModulesFor`.

### Exercise B — Does 24 Hours Mean Re-Downloading All JARs?

Question: “Gradle re-downloads all JARs every 24 hours by default—true or false?” **False.** The two 24-hour default TTLs apply to dynamic selection and changing modules. Fixed non-changing modules are not periodically re-downloaded; when TTLs expire, Gradle may revalidate rather than re-downloading unchanged files.

### Exercise C — Offline with Incomplete Cache

You only ran `./gradlew help` online and then edited the build to add a new library. Is `./gradlew --offline test` guaranteed to pass? **No.** The cache may lack metadata, JARs, plugins, or test dependencies. Warm the cache with appropriate graphs/tasks first.

### Exercise D — Does Refresh Delete the Cache?

`./gradlew --refresh-dependencies build` **is not equivalent to** `rm -rf ~/.gradle/caches`. It forces Gradle to recheck repository info and can reuse files with matching checksums, whereas physically wiping the cache causes massive re-downloads and can break other runner data.

### Exercise E — Negative Cache

A module was just published after failing with 404 earlier in the morning. What should you check? Check coordinates and repository/credentials first; once the valid artifact is confirmed on the server, run `--refresh-dependencies` so Gradle doesn't trust the stale negative lookup. If it still fails, inspect logs and server metadata.

### Exercise F — Changing Module Without a SNAPSHOT Version

An internal module `com.example:lib:1.0` gets republished under the same version every day. By default Gradle does not treat a normal release as changing. To support this temporarily, use:

~~~groovy
dependencies {
    implementation('com.example:lib:1.0') {
        changing = true
    }
}
~~~

Long-term, fix the publishing process to use immutable versions and avoid “must refresh to work.”

### Exercise G — Per-Repository Metadata

A JAR is available from repository A, yet the config switches to B. Is offline guaranteed to succeed? **No.** Metadata for B may not be cached; Gradle does not automatically merge repositories merely because file bytes match.

### Exercise H — Comparing Three Commands

Consider:

~~~bash
./gradlew clean build
./gradlew --rerun-tasks build
./gradlew --refresh-dependencies build
~~~

- `clean build`: removes outputs, then rebuilds tasks per the model.
- `--rerun-tasks`: forces tasks to run instead of skipping as up-to-date.
- `--refresh-dependencies`: forces rechecking **dependency resolution**.
  
All three can show similar symptoms in some situations (e.g., slower builds), yet their technical effects **differ**.

### Exercise I — CI Design

A team has a SNAPSHOT changing every few minutes while CI must remain stable during peak hours. Propose a balanced policy: lower changing TTL only in dedicated integration jobs; keep release pipelines pinned; cache Gradle distributions/JDK/dependency modules by Gradle version; use a repo proxy; never set TTL 0 across all jobs just because one module changes rapidly.

## 16. End-of-Lesson Checklist

1. **Identify dependency type:** fixed release, dynamic selector, or changing module; they are not synonymous.
2. **Remember the two default TTLs:** dynamic version selection **24 hours**, changing-module metadata/artifacts **24 hours**.
3. **Use the right ResolutionStrategy API:** `cacheDynamicVersionsFor` for selector → version mappings; `cacheChangingModulesFor` for modules with mutable content.
4. **Understand the metadata cache:** holds module, artifact, dynamic selection, negative lookup, timestamp, and repository info.
5. **Understand the file cache:** JAR/metadata files are typically keyed by checksum; reusing file bytes does not erase repository boundaries.
6. **Use `--offline` when distributions/JDK/plugins/dependencies are prepared**, not expecting it to block all tasks from networking.
7. **Use `--refresh-dependencies` to revalidate when needed**, without thinking it deletes caches or always re-downloads everything.
8. **Never use `clean` or `--rerun-tasks` as substitutes for refreshing dependency resolution.**
9. **Diagnose the right configuration/project** using `dependencies`, `dependencyInsight`, and `--info` logs.
10. **Avoid republishing releases under the same version**; use snapshots in permitted environments, and fixed/locked/verified dependencies in production.
11. **Be careful with CI shared caches and repository stickiness**; do not copy lock files or write concurrently to an uncoordinated metadata store.
12. **Always record the command, Gradle Wrapper version, repository, and timestamp** when reporting a “stale” dependency issue.

## Official References

- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): two cache layers, per-repository metadata, changing modules, dynamic version TTLs, `--offline`, `--refresh-dependencies`, and CI caching.
- [Gradle — ResolutionStrategy API](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/ResolutionStrategy.html): `cacheDynamicVersionsFor`, `cacheChangingModulesFor`, and rules.
- [Gradle — Gradle-Managed Directories and Caches](https://docs.gradle.org/current/userguide/directory_layout.html): `GRADLE_USER_HOME/caches/modules-2` and distinguishing Build Cache/Configuration Cache.
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`, `dependencyInsight`, and selected versions.
- [Gradle — Best Practices for Performance](https://docs.gradle.org/current/userguide/performance.html): minimizing unnecessary dynamic/snapshot versions and optimizing repository requests.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): saving selected versions for reproducibility.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksums, signatures, and dependency provenance.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): explains task-graph caching versus dependency caching.
