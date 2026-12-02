# Recognizing the impact of caching and offline mode on verification results

## 1. Problem: does a passing build prove Maven Central is serving the artifact?

Suppose a JVM application uses Gradle to download a library from Maven Central:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
~~~

This is a `build.gradle.kts` (Kotlin DSL) example for a Java project. The library's GAV coordinates are `org.slf4j:slf4j-api:2.0.16`. When Gradle resolves the dependency the first time, it can query the repository, fetch metadata, and download artifacts. Subsequent runs may use data in the **local cache**.

Therefore, the exact same successful build command can reflect very different situations:

- The artifact was just downloaded from the repository over the network.
- The artifact was already saved in the **dependency cache** from a prior run.
- Test tasks did not re-run because Gradle evaluated them as `UP-TO-DATE` or restored outputs from the **build cache**.
- Gradle is running with `--offline` and therefore uses only locally available information and files.

These situations **do not provide the same evidence**. A build passing offline proves the current environment has enough local data to finish the job; it does not by itself prove the artifact is still on Maven Central or that another machine can download it.

In the **Consuming with Gradle** chapter, this lesson focuses on accurately reading verification results when downloading JVM libraries. This capability is essential when a team verifies GAVs, prepares POMs and signatures, publishes to Maven Central, and verifies from CI/CD that a release can be consumed by an independent environment.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish Gradle's dependency cache, build cache, task up-to-date checks, and configuration cache.
2. Explain how `--offline`, `--refresh-dependencies`, `--no-build-cache`, and `--rerun-tasks` affect verification results.
3. Recognize the impact of dynamic versions, changing modules, and SNAPSHOTs on reproducibility.
4. Design Maven Central release verification tests that both avoid misleading conclusions from cache and record artifact provenance and build results.
5. Troubleshoot cases where a developer machine succeeds while CI or another machine fails to resolve dependencies.

## 2. Cache types: similar names, different data and effects

| Mechanism | Reused data | Impact on verification claims |
| --- | --- | --- |
| **Dependency cache** | Resolved dependency metadata and files downloaded from repositories | Can complete resolution without re-downloading POM/JAR over the network |
| **Build cache** | Cacheable task outputs based on matching inputs | Tasks can report `FROM-CACHE` without re-executing computation |
| **Task up-to-date checks** | Input/output state from a previous task execution | Tasks can report `UP-TO-DATE` without executing actions |
| **Configuration cache** | Build model configuration result from a previous run | Reduces configuration time; does not prove dependencies were just downloaded from Central |
| **Gradle Wrapper/distribution cache** | Gradle version downloaded by the Wrapper or cached distributions | The Wrapper can start without network; this is a separate layer from dependencies |

The **dependency cache** typically resides under `~/.gradle/caches/modules-2` in Gradle User Home, though the actual path can differ if Gradle User Home is reconfigured. Gradle maintains metadata about repositories and resolved versions while storing downloaded artifacts. Do not rely on internal cache layout to build production workflows, as the layout can change across Gradle versions.

The **build cache** stores task outputs; disabling it does not clear the dependency cache. Likewise, the **configuration cache** focuses on the configuration phase, not on the storage of JARs downloaded from Maven Central.

Example log when running a build:

~~~text
> Task :compileJava UP-TO-DATE
> Task :test FROM-CACHE
BUILD SUCCESSFUL
~~~

This is a hypothetical log. Even with `BUILD SUCCESSFUL`, you cannot conclude that during that run Gradle recompiled, actually executed tests, or verified downloading fresh artifacts from Central. Choose commands and inspect data matching **the exact question being verified**.

## 3. Dependency resolution mechanism and the role of cache

When Gradle needs coordinates such as `org.slf4j:slf4j-api:2.0.16`, it determines the matching repository set, finds required metadata and artifacts, and stores data for reuse. Subsequent runs may reuse cache depending on metadata state, version kind, and flags used.

~~~mermaid
flowchart TD
    A["build.gradle.kts declares GAV and repository"] --> B["Gradle dependency resolution"]
    B --> C{"Matching metadata/artifact in cache?"}
    C -->|Yes and eligible for use| D["Use cached data"]
    C -->|Missing or needs update check| E{"Running --offline?"}
    E -->|Yes| F["Use cached data if sufficient; fail if missing"]
    E -->|No| G["Query configured repositories"]
    G --> H["Read metadata, download artifact if needed"]
    H --> I["Store in cache and resolve dependency"]
    D --> J["Provide dependency to build tasks"]
    F --> J
    I --> J
~~~

The diagram is a conceptual model. In practice, Gradle also applies repository precedence rules, metadata handling, changing-module caching, and caching at repository managers or CDNs. **A result served from cache does not by itself confirm the current state of a remote repository.**

### Fixed release libraries versus changing dependencies

For fixed releases such as `org.slf4j:slf4j-api:2.0.16`, release repositories like Maven Central are expected to maintain **content immutability per GAV**. This allows Gradle to reuse already-downloaded artifacts.

For dynamic versions such as `1.+`, Gradle must pick a version from the list supplied by repositories. The selected result can change when a new release arrives and cached metadata expires.

For **changing modules**, such as a SNAPSHOT in a snapshot-enabled repository, the same logical version can correspond to a different build after an update. Gradle manages both **dynamic version caching** and **changing module caching**; they are two distinct policies.

## 4. Dynamic versions, SNAPSHOTs, and cache expiration

The following example illustrates a dependency with a dynamic version and an in-development dependency:

~~~kotlin
repositories {
    mavenCentral()
    maven {
        url = uri("https://repo.example.org/snapshots")
        mavenContent {
            snapshotsOnly()
        }
    }
}

dependencies {
    implementation("com.example:stable-api:1.+")
    implementation("com.example:telemetry-core:1.5.0-SNAPSHOT") {
        isChanging = true
    }
}

configurations.configureEach {
    resolutionStrategy.cacheDynamicVersionsFor(10, "minutes")
    resolutionStrategy.cacheChangingModulesFor(10, "minutes")
}
~~~

`https://repo.example.org/snapshots` is an **illustrative address**, not a verified live repository. The `com.example` coordinates in the example are also solely for explaining the mechanism. This configuration is for **experimentation**, not a recommendation to adopt dynamic versions or SNAPSHOTs in production builds.

The two expiration settings have distinct duties:

- `cacheDynamicVersionsFor`: controls how long Gradle retains the **version selection** result for a dynamic dependency like `1.+`.
- `cacheChangingModulesFor`: controls how long Gradle retains data for a **module whose contents change** even though its logical version stays the same, such as `1.5.0-SNAPSHOT`.

Gradle normally caches these results for about **24 hours by default** unless the policy is changed. The `10 minutes` value in the example shortens the check interval in a test environment. Actual frequency is also affected by repository managers, metadata state, and caches outside Gradle.

### Are SNAPSHOTs hosted on Maven Central?

Maven Central distributes public **releases**. An in-development SNAPSHOT requires a repository that supports snapshots, which may be an internal repository. Therefore, an `--offline` build that succeeded with `1.5.0-SNAPSHOT` **does not prove Maven Central has that SNAPSHOT**: Gradle may be using a cache fetched from another snapshot repository.

When the goal is to verify a build published to Maven Central, use a **specific release GAV**, such as `com.example:telemetry-core:1.5.0` (illustrative only), and test downloading in an independent environment after the Portal finishes publishing.

## 5. Offline mode: what does it confirm?

Running Gradle with `--offline` instructs Gradle **not to access remote repositories to resolve dependencies** during that execution. Gradle attempts to use cached metadata and artifacts. If required data is missing, resolution can fail.

~~~bash
./gradlew --offline dependencies --configuration runtimeClasspath
./gradlew --offline test
~~~

These commands apply to projects with a Gradle Wrapper and appropriate `runtimeClasspath`/`test` configurations. On Windows, `gradlew.bat` can be used. **The Wrapper also needs the Gradle distribution already available** to run without network access; if the Gradle distribution has not been downloaded yet, failure can occur before reaching dependency resolution.

| Precondition before running offline | Possible outcome | Reasonable conclusion |
| --- | --- | --- |
| Cache already has all required metadata, JARs, plugins, and inputs | Build/resolve succeeds | Current environment has sufficient local data to work |
| A required dependency or plugin was never downloaded | Resolve/build fails | Local cache is insufficient; does not prove the artifact is absent from Central |
| Public repository is temporarily unreachable, yet cache is complete | Build still succeeds | Success does not prove the Central endpoint is currently reachable |
| A new artifact was released, but the offline environment lacks it | Cannot use the new version | Offline mode cannot fetch updates from repositories |
| A dynamic dependency already has an older version in cache | May continue using cached data | Cannot assert it is the latest version on remote |

### Two conclusions to avoid

**“Passing offline proves the artifact is published on Maven Central.”** Incorrect. The artifact may have been downloaded earlier from an internal repository, a snapshot repository, or a pre-warmed cache; the test does not require Central to respond at verification time.

**“Failing offline proves the release does not exist.”** Also incorrect. Failure can be caused by missing POM/JAR, plugins, metadata in the local cache, or even the Gradle distribution used by the Wrapper.

Offline mode is suitable for testing **the ability to work with pre-populated data** (e.g., building in a network-restricted environment). To verify a release is ready for new users, an **online test with a clean or isolated cache** is required.

## 6. Commonly misunderstood Gradle flags

| Flag | Which behavior does it change? | What cannot be inferred |
| --- | --- | --- |
| `--offline` | Does not use the network to resolve dependencies; tries to use cache | Does not prove Central currently hosts the artifact |
| `--refresh-dependencies` | Requests re-checking dependency/metadata state from repositories when online | Does not force re-downloading every JAR if Gradle confirms contents are unchanged |
| `--no-build-cache` | Disables using the build cache for this run | Does not clear or bypass the dependency cache |
| `--rerun-tasks` | Forces tasks to re-execute instead of relying on normal up-to-date results | Does not clear the dependency cache and does not force Central re-downloads |
| `--no-configuration-cache` | Disables configuration cache for this run | Does not prove dependencies were just downloaded over the network |
| `--info` or `--debug` | Increases log detail to analyze resolution and execution | More logs do not equate to an independent verification result |

Examples:

~~~bash
# Check metadata/dependencies against remote when online
./gradlew --refresh-dependencies --info dependencies --configuration runtimeClasspath

# Re-run tests without restoring task outputs from build cache
./gradlew --no-build-cache --rerun-tasks test

# Test building using only existing local data
./gradlew --offline --info test
~~~

`--refresh-dependencies` re-checks metadata and artifacts when needed, yet Gradle can still use the stored local file if it confirms it **matches the remote**. Thus it is not a “wipe the entire dependency cache and re-download everything” command.

`--no-build-cache --rerun-tasks` verifies that tasks execute again, though dependencies can still come from cache. Conversely, `--refresh-dependencies` does not by itself force test tasks to re-run if task inputs/outputs lead Gradle to consider execution unnecessary.

There is no reason to combine `--offline` and `--refresh-dependencies` to verify Central: the two flags have opposing goals regarding network metadata access. Use them for **two separate tests** with different conclusions.

## 7. Practical workflow: distinguishing cached results from repository results

Perform this on a Gradle project with the Java plugin, `repositories { mavenCentral() }`, and a public release dependency:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
~~~

### Experiment A — Resolve online in the current environment

~~~bash
./gradlew --info dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
~~~

The `dependencies` command shows the dependency structure after resolution; `dependencyInsight` helps explain why Gradle picked a specific module version. They verify the **selected GAV**, but the dependency tree alone does not prove the JAR was just downloaded from the Internet.

### Experiment B — Request an update check

~~~bash
./gradlew --refresh-dependencies --info dependencies --configuration runtimeClasspath
~~~

Observe logs related to repositories, metadata, and cache; cross-check the configured Maven Central or mirror access path. When seeing a cache hit after a remote check, describe the result as **re-verified and reused a valid file**, not mistakenly as all artifacts being re-downloaded.

### Experiment C — Run offline after data is prepared

~~~bash
./gradlew --offline --info dependencies --configuration runtimeClasspath
~~~

If it succeeds, conclude that **Gradle can use cached data** for that configuration. If it fails, read the missing module/plugin message before drawing conclusions about the remote repository's state.

### Experiment D — Test with a separate Gradle User Home

To reduce the chance of results depending on stale cache, you can point to a different Gradle User Home directory for the test. For example, in a Unix shell:

~~~bash
# Illustrative directory; choose an appropriate temporary location on your machine
GRADLE_USER_HOME=/tmp/gradle-central-check ./gradlew --info dependencies --configuration runtimeClasspath
~~~

On Windows PowerShell, for example:

~~~powershell
$env:GRADLE_USER_HOME = "$PWD\.gradle-central-check"
.\gradlew.bat --info dependencies --configuration runtimeClasspath
~~~

If the new directory has no cache yet, Gradle may need to download the **Wrapper distribution**, plugins, and libraries. Therefore, the test must **allow network access** and run in an environment granted repository access. A separate Gradle User Home can still be affected by corporate proxies, CDNs, or server-side caches; a “clean cache” on the client does not mean eliminating every cache layer along the network path.

**Do not modify or delete shared caches of teammates or CI just for testing.** Using a dedicated Gradle User Home isolates test data without disrupting running builds.

### Evidence recording table

| Test | Conditions | Evidence to record | Claim you can make |
| --- | --- | --- | --- |
| A | Online, existing cache | GAV, dependency tree, logs | Dependency resolved in the current environment |
| B | Online, `--refresh-dependencies` | Metadata/repository check logs | Gradle requested a dependency status check |
| C | Offline | Resolution result, present/missing data | Current cache is/is not sufficient to proceed |
| D | Online, separate Gradle User Home | GAV, endpoint/mirror, download logs, build result | A fresh environment can fetch the dependency through the configured repository |

**Test order matters:** running A/B can warm the cache, causing C to pass. To verify a machine that has never downloaded the dependency, use test D instead of inferring from C.

## 8. Impact of caching on Maven Central release verification

In a JVM library release workflow, engineering teams typically:

1. Lock the release version (e.g., `com.example:telemetry-core:1.5.0` — illustrative coordinates).
2. Build the JAR, POM, sources/Javadoc when applicable, and sign required artifacts.
3. Upload the deployment via the Central Publisher Portal, complete validation, and publish.
4. Create an **independent consuming project** using Gradle to download the exact GAV from permitted repositories.
5. Run integration/API tests and record evidence of the version actually resolved.

At step 4, a project that previously installed the artifact locally or downloaded it from another repository can produce a **false positive**: Gradle passes thanks to cache even though the new publication is not yet ready for other users.

To reduce that risk, combine:

- **Concrete release GAV:** avoid `1.+` and `-SNAPSHOT` in final release confirmation tests.
- **Independent consuming environment:** clean/isolated Gradle User Home and no locally built artifacts.
- **Right target repository:** `mavenCentral()` when verifying Central directly; if corporate policy requires a proxy, explicitly state testing through the proxy and verify proxy policies.
- **Online connectivity:** do not use `--offline` for tests meant to prove a release can be downloaded from a remote repository.
- **Download and compatibility checks:** confirm GAV, dependency tree, checksums/signatures per policy, and a test exercising the actual API.

### Distinguishing levels of evidence

| Finding | What it proves | What it does NOT yet prove |
| --- | --- | --- |
| Central Portal shows “Published” | Deployment passed the publish step on the Portal | A clean consumer has resolved it successfully |
| Gradle build passes offline | Local cache is sufficient for that build | Central is currently serving the release |
| Gradle with existing cache, online, and build passes | Build matches current environment state | Every dependency was definitely freshly downloaded |
| Fresh consumer, online, right repository and GAV resolves | Artifact can be fetched over the tested repository path | API is fully compatible or supply chain is completely safe |
| Fresh consumer resolves and API test passes, hash/signature cross-checked | Stronger evidence of usability and verifiable files | Does not replace other quality/security evaluations |

If a release was just published yet Gradle still cannot resolve it, check Portal status, distribution availability at the repository endpoint, permissions/network, and caches/proxies; **do not rush to bump the version** before identifying the cause.

## 9. Repositories, metadata, and provenance of cached entries

Gradle stores information about the **source repository** of a resolved module and applies mechanisms to preserve artifact source consistency. Therefore, if you change the repository list or order, do not assume every cached artifact will immediately be re-fetched from the new repository.

Example of an organization with a repository manager in front of Maven Central:

~~~kotlin
repositories {
    maven {
        url = uri("https://repo.example.org/repository/maven-public/")
    }
}
~~~

A dependency resolving successfully with the configuration above proves it is available **via the repository manager path**. If the goal is to verify downloading **directly** from Maven Central, organize the test with the exact target repository within your organization's network policies.

Cache layers can include:

~~~text
Gradle dependency cache on machine/runner
    ↓
Organization proxy or repository manager
    ↓
CDN/cache along the distribution path
    ↓
Maven Central
~~~

Not every system has all of these layers. An “online” check can still receive responses from an intermediate proxy/cache. Reports must therefore state accurately **which endpoint was tested**.

### Verifying files, not only version names

Gradle supports **dependency verification** to record and verify checksums and signatures according to project configuration. When used, metadata is typically stored under `gradle/verification-metadata.xml`. This mechanism can help detect downloaded files that differ from expected values.

Command to help bootstrap metadata for a Gradle project, to be reviewed carefully before adding to source control:

~~~bash
./gradlew --write-verification-metadata sha256 dependencies --configuration runtimeClasspath
~~~

This command is an example to learn the mechanism; generating checksums from a single download **does not by itself prove the artifact is trustworthy**. Inspect the source and cross-check accepted values per organizational process before treating the metadata as authoritative. If using signature verification, manage keys and trust policies properly.

Controls such as **dependency locking**, checksum/signature verification, plugin versions, and JDK also support reproducibility, though they do not replace an online test on an independent consumer.

## 10. When do you need to force re-running tests?

Seeing `BUILD SUCCESSFUL` is not enough to conclude tests just executed. Gradle can:

- Skip the task because inputs and outputs did not change (`UP-TO-DATE`).
- Restore outputs from the build cache (`FROM-CACHE`) if the task supports it and caching is enabled.
- Re-run the task due to new inputs, then use an already-cached dependency JAR.

When you need to confirm the code and library in use pass **an actual test execution**, you can use:

~~~bash
./gradlew --no-build-cache --rerun-tasks --info test
~~~

This command aims to re-run tasks and avoid restoring task outputs from the build cache. It **does not force Gradle to re-download dependencies**. If you also need to verify that fresh artifacts can be downloaded from the repository, perform an independent online resolution test with a separate Gradle User Home.

To distinguish outcomes:

| Task log | Typical interpretation | Notes |
| --- | --- | --- |
| `UP-TO-DATE` | Gradle determined the task did not need to re-run | Not a fresh test execution |
| `FROM-CACHE` | Task outputs restored from build cache | Cannot be used as evidence that the task just executed |
| `NO-SOURCE` | Task had no matching sources/inputs | Does not prove application behavior was tested |
| `FAILED` | Task failed | Determine whether caused by dependency resolution, code, tests, or environment |
| `SUCCESS` or no special skip status | Task completed during that run | Also inspect test reports and task config before concluding quality |

Release verification results should record explicitly **which tests ran** and task statuses, rather than saving only the final build line.

## 11. Diagnosing common scenarios

| Symptom | Possible reason | Reasonable verification step |
| --- | --- | --- |
| Offline build passes yet network to Central is failing | Cache already had enough data | Run an online test with a separate Gradle User Home |
| Offline build fails yet release page shows artifact | Cache lacks metadata/JAR/plugin or Wrapper is not downloaded | Try resolving online, read error details before concluding |
| Two CI jobs pick different dynamic versions | Metadata cache expired at different times | Use fixed versions, compare `dependencyInsight` and logs |
| Same `-SNAPSHOT` yet behavior changes | A new snapshot was deployed and cache refreshed | Compare timestamps, checksums, and source commits |
| `--refresh-dependencies` does not re-download JAR | Gradle confirmed artifact still matches remote | Inspect verification logs and contents instead of counting downloads |
| `--no-build-cache` yet JAR still comes from cache | Build cache and dependency cache are separate layers | Use a separate Gradle User Home for the resolution test |
| Tests pass too fast, task reports `UP-TO-DATE` | Gradle skipped execution due to unchanged inputs/outputs | Use `--rerun-tasks` and inspect test reports |
| Artifact is on Central yet corporate build cannot resolve | Internal proxy, credentials, mirror, or policy | Check actual endpoint and access policies |
| Same GAV yet suspected wrong file | Different repository source, cache, or unverified content | Compare checksums/signatures, repositories, and metadata |
| Portal publish succeeded yet consuming build misses release | Sync/propagation, repository config, or cache | Check publish state, GAV, and a fresh online consumer |

### Classic scenario: “works on my machine, fresh CI fails”

A personal machine previously built `com.example:telemetry-core:1.5.0`. Fresh CI cannot resolve the exact same GAV. The personal machine may have the artifact in its dependency cache or fetched from an internal repository, while CI only accesses Central and the version is not yet published or not yet available through that endpoint.

How to handle it:

1. Check GAV, repository URLs, and repository filters across both environments.
2. Compare caches and Gradle versions; run `dependencyInsight` to see the selected version.
3. Check publish status and artifacts in the target repository; distinguish Portal “Published” from successful consumption.
4. On CI or an isolated environment, run online with a separate Gradle User Home.
5. Verify the downloaded dependency with a small API test, then record checksums/signatures and logs.

Deleting the entire cache of a shared machine just to test can break other build pipelines; isolating with a dedicated Gradle User Home is sufficient to evaluate client-side cache impact.

## 12. Exercises and self-check questions

**Question 1.** An application runs `./gradlew --offline test` successfully. Can we assert the dependency was just downloaded from Maven Central?

*Answer:* No. Offline mode uses the cache, so the result only proves currently available data was sufficient for the test in that environment.

**Question 2.** Why can running `--no-build-cache` still allow Gradle to reuse old JARs?

*Answer:* That flag affects the task output cache; dependency JARs have their own separate cache.

**Question 3.** After publishing a new release, which check is more reliable: running offline on a machine that previously used the library, or using a fresh consumer with an isolated Gradle User Home?

*Answer:* A fresh consumer, online, declaring the right GAV and target repository. Combine this with API tests, hashes, and logs.

**Question 4.** Does `--refresh-dependencies` always re-download all JARs?

*Answer:* No. Gradle can check status and reuse cached artifacts if confirmed to match.

**Question 5.** A test task shows `FROM-CACHE`. Does this prove the tests just executed in this run?

*Answer:* No. Task results were restored from the build cache; re-run if the goal requires a fresh execution.

**Question 6.** When both declare `1.+`, why can different machines select different versions?

*Answer:* Dynamic versions are selected based on currently available metadata, cache expiration, repository list, and update check timing.

**Question 7.** Why should `--offline` not be used as the final verification step for a Maven Central release?

*Answer:* Because offline mode does not verify that a new user can reach and download the artifact from the public repository at the current time.

### Comprehensive practice exercise

A team has just published the JVM library `com.example:telemetry-core:1.5.0` (hypothetical coordinates). Design a verification report containing: GAV, `mavenCentral()` configuration, Gradle/JDK versions, Portal status, online resolution logs from an independent Gradle User Home, `dependencyInsight` output, checksums/signatures (if policy requires), a test exercising the library API, and the result of a subsequent offline run. Compare both runs, clearly stating what was verified directly and what was only supported by cache.

## 13. References

- Gradle User Manual — Dependency Caching: https://docs.gradle.org/current/userguide/dependency_caching.html
- Gradle User Manual — Declaring Repositories: https://docs.gradle.org/current/userguide/declaring_repositories.html
- Gradle User Manual — Viewing and Debugging Dependencies: https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html
- Gradle User Manual — Dependency Verification: https://docs.gradle.org/current/userguide/dependency_verification.html
- Gradle User Manual — Dependency Locking: https://docs.gradle.org/current/userguide/dependency_locking.html
- Gradle User Manual — Build Cache: https://docs.gradle.org/current/userguide/build_cache.html
- Gradle User Manual — Configuration Cache: https://docs.gradle.org/current/userguide/configuration_cache.html
- Sonatype Central — Publishing Requirements: https://central.sonatype.org/publish/requirements/
- Sonatype Central — Publisher Portal Guide: https://central.sonatype.org/publish/publish-portal-guide/

**Key takeaway:** A passing Gradle build does not by itself prove Maven Central just served the artifact. `--offline` tests working with cache, `--refresh-dependencies` re-checks dependency data when online, and `--no-build-cache` and `--rerun-tasks` control task behavior. To verify a release can be used by others, use a fixed GAV, an independent consumer, the exact target repository, online connectivity, and evidence verifying both artifacts and APIs.
