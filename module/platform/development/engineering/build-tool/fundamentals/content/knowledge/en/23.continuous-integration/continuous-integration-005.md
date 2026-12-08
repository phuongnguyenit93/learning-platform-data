# Designing Cache Keys by Tool, Environment, and Dependency Set

Caching in CI reduces time spent downloading dependencies, configuring builds, compiling, and packaging artifacts. However, a cache is only safe when restored data matches the exact tool, environment, and inputs that created it. A cache key that is too broad can feed incompatible or stale data into a build; a key that is too narrow creates many nearly identical cache entries and lowers the cache hit rate.

Designing cache keys must start with the question of **what type of data is being cached**. Dependency download caches, Gradle task outputs, Maven local repositories, configuration caches, and Docker layers follow different validity rules. Never use a single key for all cache types.

A key typically needs to combine the following groups of information:

- The tool and tool version that produced the data.
- Environmental factors affecting contents or dependency resolution.
- The set of manifests, lockfiles, and configurations determining the dependency graph.
- Inputs that actually affect outputs if build results are cached.
- A schema version or namespace to proactively invalidate caches when policies change.

## 1. What Is a Cache Key?

A cache key is an identifier used by CI or a build tool to look up stored data. When a job runs, it constructs the key from selected attributes. If a matching cache entry exists, the job restores the data instead of re-downloading or recomputing it. If no suitable entry exists, the job performs the work normally and may save the new result.

General example:

```text
<purpose>-<tool>-<tool-version>-<platform>-<runtime>-<dependency-fingerprint>
```

A key for a Gradle dependency cache might include the Gradle Wrapper version, operating system, architecture, and hashes of dependency management files. A key for a Maven local repository might include the Maven Wrapper version and hashes of POMs, BOMs, or extensions. A cache for compilation outputs must reflect sources, compiler, classpath, and options that alter bytecode.

A cache key is not merely a folder name. It is a statement of the conditions under which cached data is considered reusable.

## 2. Distinguish Cache Types Before Designing Keys

Caches in a Java CI pipeline serve distinct purposes:

| Cache Type | Stored Data | Validity Mechanism |
|---|---|---|
| Wrapper/distribution cache | Downloaded Gradle or Maven distribution. | Distribution version and wrapper configuration. |
| Dependency/download cache | Resolved/downloaded JARs, POMs, and module metadata. | Coordinates/versions, repository metadata, lockfiles, and tool resolution policies. |
| Task/build output cache | Class files, generated files, reports, or task outputs. | Input/output fingerprints computed by the build tool. |
| Configuration cache | Build configuration results and eligible task graph state. | Build logic, settings, task requests, and configuration inputs tracked by Gradle. |
| Compiler/tool cache | Intermediate compiler or tool data. | Tool version, compiler options, source, and dependency inputs. |
| Container/layer cache | Layers built from a Dockerfile and build context. | Layer instructions along with copied or referenced files. |

A CI cache action usually only saves and restores directories by key. It does not natively understand dependency graphs, classpaths, or the semantics of files inside. Only the build tool can determine whether dependencies or task outputs remain valid.

### 2.1. Dependency Cache Is Not Build Output Cache

A dependency cache stores artifacts downloaded from repositories, such as JUnit, Jackson, Gradle plugins, or Maven compiler plugins. When a build needs the same artifact, the tool can reuse the local copy instead of downloading it again.

A build output cache stores results produced by tasks, such as compiled class files or generated sources. This data is reusable only when the corresponding task's inputs match.

The two caches have different lifecycles:

- Dependency caches can be reused across many commits as long as the dependency graph stays unchanged.
- Build output caches must account for source code, compiler/toolchain, classpath, and task configuration.
- Source code edits should generally not invalidate the entire dependency download cache.
- Lockfile changes typically require a new dependency cache key or at least a new fingerprint for the dependency set.

Never cache the entire `build/` directory using a key based solely on a lockfile. Source changes can make stale outputs incorrect. Use Gradle's build cache or a task caching system that understands inputs and outputs.

## 3. Components to Consider in a Cache Key

Not every cache needs every component. Add a dimension to the key when it can cause cached data to differ or become incompatible.

### 3.1. Cache Purpose and Namespace

Separate cache names by purpose:

```text
gradle-dependencies-...
gradle-wrapper-...
gradle-build-cache-...
maven-repository-...
```

This prevents accidentally restoring a directory created for a different purpose. You can add a schema version such as `v2` when changing cache layout, paths, filtering policies, or compatibility rules.

### 3.2. Build Tool and Version

Gradle and Maven have distinct cache layouts, metadata, and resolution behaviors. Do not share a cache namespace between the two tools.

For Gradle, derive the version from `gradle/wrapper/gradle-wrapper.properties` rather than hardcoding a separate version in the key. For Maven Wrapper, derive the distribution version from `.mvn/wrapper/maven-wrapper.properties`.

Tool versions can affect:

- Internal cache formats or locations.
- How variants and metadata are resolved.
- Downloaded plugin or extension versions.
- How compiler/test tasks produce outputs.
- Compatibility of configuration/build cache entries.

Therefore, dependency or tool-state caches should be namespaced by tool version when isolation is needed. For task output caches, prefer cache keys computed by the build tool rather than manually inferring all internal components.

### 3.3. Operating System and Architecture

Pure Java artifacts are generally cross-platform, yet dependency graphs can include native libraries, platform classifiers, or OS-dependent tools. Compiler plugins, JNI, browser drivers, `protoc` binaries, or native image tools can produce platform-specific data.

If a cache stores environment-dependent data, the key should include:

- Operating system, such as Linux, Windows, or macOS.
- CPU architecture, such as x64 or arm64.
- ABI/libc when native artifacts depend on it, such as glibc vs. musl.
- Runtime or toolchain version if it affects artifacts.

Do not omit OS/architecture solely because most dependencies are pure JARs. Verify whether the cached path contains native or platform-specific artifacts. If no platform-dependent data exists, a shared key can improve hit rates; if it does, split caches by platform to prevent bad restores.

### 3.4. JDK and Toolchain

Java versions can affect selected dependency variants, compiler behavior, bytecode targets, annotation processors, and plugins. If a cache stores compiled outputs, the JDK/compiler version is usually an essential dimension.

For dependency download caches, the JDK only needs to be in the key when dependency resolution or cache contents depend on it—for instance, when builds use JVM version attributes, JDK-based profiles, or download runtime-specific tool artifacts. Not every library JAR differs between JDK 17 and JDK 21.

For task output caches, do not assume Gradle knows every environment variable or external binary invoked by a task action. If results depend on JDK/tool versions, tasks must declare appropriate inputs or use toolchain APIs so the build engine recognizes the toolchain.

### 3.5. Manifests, Lockfiles, and Dependency Configuration

This is typically the most important component of a dependency cache key. Hashing files that describe the dependency graph generates a new key whenever libraries or plugins change.

For Gradle, consider:

- `settings.gradle` or `settings.gradle.kts`.
- Root and subproject `build.gradle`/`build.gradle.kts`.
- `gradle/wrapper/gradle-wrapper.properties`.
- `gradle/libs.versions.toml` if using a version catalog.
- `gradle.lockfile` or per-configuration lockfiles.
- `gradle/verification-metadata.xml` if using dependency verification.
- `build-logic/**` or `buildSrc/**` if they affect plugin/dependency resolution.
- Related repository/plugin management configuration files.

For Maven, consider:

- All `pom.xml` files in the reactor.
- Declared or imported parent POMs/BOMs.
- Plugin versions and plugin management.
- `.mvn/wrapper/maven-wrapper.properties`.
- `.mvn/extensions.xml`.
- `.mvn/maven.config` if it contains profiles or flags altering the dependency graph.
- Non-secret mirror/profile configurations used by the workflow.

It is unnecessary to hash every file in the repository. Select files that can actually alter the dependency graph or cache contents.

### 3.6. Environment Variables and Build Profiles

Some builds alter dependencies based on profiles, properties, or environment variables. For instance, a build might enable a Linux native driver, select an integration test profile, or download a JDK-specific implementation.

If a variable affects cache contents, include its non-sensitive value or a stable identifier in the key. Never put tokens, passwords, signing keys, or secrets directly into cache keys. Keys are typically logged and visible to anyone with permission to read workflow/cache metadata.

Prefer turning critical build options into explicit, versioned properties controllable in CI rather than having tasks read implicit environment state.

## 4. Key Structure: Specific Enough Without Being Overly Granular

A good key balances two risks:

- **False hit:** two incompatible states share a key, potentially restoring wrong data.
- **False miss:** two compatible states get different keys, missing the cache and increasing download/compute costs.

Example of an overly broad key:

```text
java-build-cache
```

This key does not distinguish Gradle/Maven, JDK, OS, dependencies, or configuration. It is only safe if the cache service and internal build tool manage complete keys per entry; it is unsafe if CI uses it to directly restore a shared build output directory.

Example of an overly narrow key for a dependency cache:

```text
gradle-deps-linux-jdk21-commit-<full-git-sha>
```

Every commit creates a new key even if dependencies did not change. The cache accumulates identical copies, lowering reuse rates and bloating storage.

A more reasonable dependency cache key:

```text
gradle-deps-v2-linux-x64-gradle8.10-jdk21-<hash-dependency-inputs>
```

This key distinguishes purpose, schema, relevant platform/toolchain, Gradle version, and dependency management files. Regular source code does not need to be inside the dependency hash.

## 5. Designing Cache Keys for the Gradle Dependency Cache

Gradle stores dependency metadata and artifacts in Gradle User Home, typically under `~/.gradle/caches`. Gradle Wrapper distributions typically reside under `~/.gradle/wrapper/dists`.

When CI wants to preserve the dependency download cache across jobs, appropriate directories inside Gradle User Home can be cached. However, do not blindly cache all of Gradle User Home, as it may contain daemon state, native state, init scripts, or unnecessary data.

### 5.1. Files to Hash

Example for a multi-project build using a version catalog and lockfiles:

```text
settings.gradle(.kts)
build.gradle(.kts)
**/build.gradle(.kts)
gradle/wrapper/gradle-wrapper.properties
gradle/libs.versions.toml
gradle.lockfile
**/gradle.lockfile
gradle/verification-metadata.xml
build-logic/**
buildSrc/**
```

These files can change plugin versions, repositories, dependency declarations, version constraints, lock states, or build logic. For large repositories, adjust globs so unrelated source code or generated files are excluded from the hash.

When using dependency locking, lockfiles are key signals for changing the key whenever resolved versions update. Without lockfiles, hash all build/configuration files capable of changing the dependency graph, accepting that dynamic versions or changing modules still require separate refresh mechanisms.

### 5.2. Example Key for GitHub Actions

Illustrative example using `actions/cache` for the Gradle dependency cache:

```yaml
- name: Cache Gradle dependencies
  uses: actions/cache@v4
  with:
    path: |
      ~/.gradle/caches/modules-2
    key: gradle-deps-v2-${{ runner.os }}-${{ runner.arch }}-gradle-${{ hashFiles('gradle/wrapper/gradle-wrapper.properties') }}-jdk-${{ matrix.java }}-${{ hashFiles('settings.gradle*', 'build.gradle*', '**/build.gradle*', 'gradle/libs.versions.toml', 'gradle.lockfile', '**/gradle.lockfile', 'gradle/verification-metadata.xml', 'build-logic/**', 'buildSrc/**') }}
    restore-keys: |
      gradle-deps-v2-${{ runner.os }}-${{ runner.arch }}-gradle-${{ hashFiles('gradle/wrapper/gradle-wrapper.properties') }}-jdk-${{ matrix.java }}-
```

To cache the Gradle Wrapper distribution, split it into a separate cache so lockfile edits do not re-save the entire Gradle distribution:

```yaml
- name: Cache Gradle distribution
  uses: actions/cache@v4
  with:
    path: ~/.gradle/wrapper/dists
    key: gradle-wrapper-v1-${{ runner.os }}-${{ hashFiles('gradle/wrapper/gradle-wrapper.properties') }}
```

This configuration is illustrative; replace `matrix.java` with the workflow's actual matrix variable name. If there is no matrix, use the fixed JDK version configured in the job. Verify that globs match the repository's actual build files.

Meaning:

- `gradle-deps-v2` isolates the cache purpose and schema.
- `runner.os` and `runner.arch` isolate caches when environments may contain native/platform-specific artifacts.
- Hashing wrapper properties distinguishes Gradle distribution versions.
- The JDK dimension isolates environments when dependency resolution/profiles vary by JDK; it can be omitted if confirmed not to affect cache contents.
- Hashing build/settings/version catalog/lockfile/build logic changes when the dependency graph or plugin resolution changes.
- `restore-keys` only falls back within the same platform, Gradle wrapper, and JDK namespace, letting Gradle re-resolve/verify dependencies and download missing pieces.

In GitHub Actions, saved cache entries are typically immutable. When dependency inputs change, a new exact key is created; restore prefixes can retrieve an older cache to minimize downloads, and the job can then save a new cache under the new exact key if the workflow and action permit. Inspect cache hit/miss logs to confirm actual behavior.

### 5.3. Avoid Caching Unnecessary Data

Do not cache by default:

- `~/.gradle/daemon`: process/daemon state, not dependency artifacts.
- `~/.gradle/notifications`: notifications do not help resolve dependencies.
- All of `~/.gradle`: may contain init scripts, native state, or unsharable data.
- `build/` or project outputs under a key based solely on lockfiles.

To cache the wrapper distribution separately, cache `~/.gradle/wrapper/dists` keyed on wrapper properties and platform if needed. Dependency caches and wrapper distributions have different lifecycles and can be separated for clearer hit rates and invalidation tracking.

## 6. Gradle Task Output Cache: Let Gradle Compute Keys

Gradle Build Cache computes cache keys per cacheable task based on task implementation, actions, input properties, file inputs, and output-related metadata. Gradle applies input normalization by type, such as path sensitivity and classpath normalization.

Therefore, for task outputs, the safe approach is declaring complete inputs/outputs and using Gradle Build Cache. Never craft a CI key by Git commit and cache the entire `build/` directory.

Example enabling the build cache:

```properties
org.gradle.caching=true
```

Or run:

```bash
./gradlew build --build-cache
```

Gradle can retrieve outputs from the local/remote build cache when a task is cacheable and keys match. Task outcome `FROM-CACHE` indicates the output was restored.

### 6.1. Task Inputs Must Reflect Tools and Environment

A custom task invoking external tools, such as `protoc`, an OpenAPI generator, or a native compiler, must declare tool version/executable and options if they influence outputs.

Conceptual example:

```groovy
abstract class GenerateApiTask extends DefaultTask {
    @InputFile
    abstract RegularFileProperty getSchemaFile()

    @Input
    abstract Property<String> getGeneratorVersion()

    @Input
    abstract Property<String> getTargetPlatform()

    @OutputDirectory
    abstract DirectoryProperty getOutputDirectory()
}
```

If outputs vary by generator version or target platform, those values must participate in input fingerprinting. Better yet, use Gradle toolchains or managed tool dependencies if plugins/tool integrations support them so Gradle tracks executables explicitly.

Do not mechanically put all environment variables into task inputs. Declare only values that can affect outputs. Conversely, if a task reads `TARGET_ARCH` without declaring it, the cache may return outputs built for another architecture.

### 6.2. Do Not Put Git Commits Into Every Task Key

If a task's output depends solely on source contents and declared inputs, Gradle can reuse outputs across two commits whose relevant inputs match. Adding the full Git SHA into keys hurts cache reuse even when task inputs did not change.

Include revisions in cache keys only when the revision is genuinely an input to the result, such as generated build metadata intentionally embedding the commit hash into an artifact. In that case, declare the commit or version string as a task input property.

### 6.3. Remote Build Cache in CI

Gradle's remote build cache lets multiple runners share task outputs. CI can read from the cache on all branches while granting push access only to trusted branches, per security policy.

Illustrative configuration in build logic:

```groovy
buildCache {
    local {
        enabled = true
    }

    remote(HttpBuildCache) {
        url = uri('https://cache.example.com/gradle/')
        credentials {
            username = providers.environmentVariable('GRADLE_CACHE_USER').orNull
            password = providers.environmentVariable('GRADLE_CACHE_TOKEN').orNull
        }
        push = System.getenv('CI_TRUSTED_BRANCH') == 'true'
    }
}
```

This is an illustrative configuration example; endpoints, authentication, and push permissions must match the organization's remote cache server. Secrets must come from the CI secret store and never be committed to the repository.

Remote caches do not need a user-defined GitHub Actions key per task. Gradle computes keys individually per task. External CI cache keys should only manage dependency/download cache directories or other data owned by the CI action.

## 7. Designing Cache Keys for Maven

Maven typically uses a local repository, defaulting to `~/.m2/repository`, to store downloaded artifacts and plugins. This is a dependency/download cache, not a general-purpose output cache for arbitrary Maven goals.

### 7.1. Files Affecting the Maven Dependency Graph

In a multi-module Maven build, keys should reflect files that can change dependency/plugin resolution:

- `pom.xml` at the root and every module.
- Declared or imported parent POMs/BOMs.
- Plugin versions and plugin management.
- `.mvn/wrapper/maven-wrapper.properties`.
- `.mvn/extensions.xml`.
- `.mvn/maven.config` if it contains profiles/properties affecting resolution.
- Non-secret mirror/profile configurations used by the workflow.

Maven profiles can activate different dependencies by JDK, OS, property, or environment. If CI runs different profiles, keys or cache namespaces must distinguish them whenever profiles change the required artifact set.

### 7.2. Example Key for Maven Local Repository

GitHub Actions example:

```yaml
- name: Cache Maven repository
  uses: actions/cache@v4
  with:
    path: ~/.m2/repository
    key: maven-repo-v1-${{ runner.os }}-${{ runner.arch }}-maven-${{ hashFiles('.mvn/wrapper/maven-wrapper.properties') }}-jdk-${{ matrix.java }}-${{ hashFiles('**/pom.xml', '.mvn/extensions.xml', '.mvn/maven.config') }}
    restore-keys: |
      maven-repo-v1-${{ runner.os }}-${{ runner.arch }}-maven-${{ hashFiles('.mvn/wrapper/maven-wrapper.properties') }}-jdk-${{ matrix.java }}-
```

Substitute `matrix.java` per your actual workflow. If JDK does not affect dependency resolution, drop that dimension to improve cache reuse. If the Maven build uses profiles selecting artifacts by OS/JDK, retain the corresponding dimensions.

`~/.m2/repository` holds both downloaded dependencies and plugin artifacts. Do not cache `target/` under this key. The `target/` directory holds project outputs and depends on source/compiler/plugin/task state; Maven core does not include a universal output cache equivalent to Gradle Build Cache.

### 7.3. Maven Wrapper Distribution

Maven Wrapper downloads distributions configured in `.mvn/wrapper/maven-wrapper.properties`. You can cache the distribution separately to avoid repeatedly downloading the Maven binary. Keys should be based on the wrapper distribution URL/version and platform if paths/cache contents differ.

Do not use a dependency cache key to cache the Maven distribution or vice versa. When upgrading the Maven Wrapper, distribution caches should be differentiated; when dependencies change while the Maven version stays constant, the local repository cache can still be reused.

### 7.4. SNAPSHOT and Dynamic/Changing Dependencies

An unchanged POM does not mean SNAPSHOT artifacts or remote metadata stay unchanged. `1.0-SNAPSHOT` can point to newer contents over time. A CI cache keyed on POM hashes may restore stale artifacts.

To minimize surprises:

- Prefer immutable release versions for release builds.
- Use dependency management and explicit version pinning.
- Configure appropriate snapshot update policies.
- Use `-U` when intentionally checking for new snapshots/updates, understanding this refreshes metadata and re-downloads artifacts.
- Never treat POM hashes as proof that remote artifacts are immutable.

For reproducible builds, limit SNAPSHOT/dynamic dependencies or use repositories managing immutable artifacts. Dependency verification/checksums can supplement artifact content validation.

## 8. Restore Keys and Fallback Policies

Many CI cache services support exact keys and restore prefixes. Exact keys are searched first; if absent, the service may restore the most recent cache matching a restore prefix.

Example:

```text
Exact key:
gradle-deps-v2-linux-x64-gradle8.10-jdk21-<lock-hash>

Restore prefixes:
gradle-deps-v2-linux-x64-gradle8.10-jdk21-
gradle-deps-v2-linux-x64-gradle8.10-
```

Broader restore prefixes increase hit likelihood, but restored data may be older or less suitable. Therefore:

- Keep tool version and platform in every restore prefix if they affect compatibility.
- Never fall back between Linux and Windows if caches contain native/platform-specific files.
- Never fall back across Gradle/Maven major versions if cache formats/tool states may differ.
- Do not use broad restore prefixes for self-managed task output build caches.
- After restoring an older dependency cache, let the build tool re-resolve and download missing items per current metadata/lockfiles.

Restore keys are a performance optimization strategy, not a correctness verification policy. Correctness must still be enforced by dependency resolution, lockfiles, verification, and the task input model.

## 9. Invalidation: When Must a New Key Be Generated?

A cache key must change whenever a factor renders cached contents incompatible. Examples:

| Change | Dependency Cache | Task Output Cache |
|---|---|---|
| Upgrading Gradle Wrapper | Change namespace/key by tool version. | Gradle manages task cache keys; check compatibility when upgrading tool. |
| Upgrading Maven Wrapper | Change namespace/key for Maven local/tool cache if isolation is needed. | `target/` output should not use dependency cache keys. |
| Editing lockfiles | Update dependency fingerprint. | Task keys change if resolved classpath changes. |
| Editing version catalog/BOM/POM | Update dependency fingerprint. | Task keys change per post-resolution dependency inputs. |
| Editing Java sources | No need to change dependency cache key. | Compile/test task keys must reflect source changes. |
| Changing JDK/toolchain | Change key if dependency resolution or cache data depends on JDK; usually affects task output keys. | Task outputs must recognize compiler/toolchain changes. |
| Changing OS/architecture | Change key if cache contains native/platform-specific artifacts. | Task outputs must reflect target platform if outputs depend on it. |
| Changing repository URL/mirror | Consider changing key or namespace when artifact/metadata sources may differ. | Do not alter task keys manually; ensure dependency inputs/verification are correct. |
| Rotating secret token without changing artifacts | Typically no need to change dependency content key. | Never put secrets in task keys; include only non-sensitive identity/version if it truly affects output. |
| Changing task/plugin code | Dependency cache changes only if plugin dependencies/resolution change. | Task implementation changes must be reflected by the build tool in task cache keys. |

Not every repository/credential change invalidates artifact caches. If only a repository read token is rotated while artifacts and the dependency graph remain unchanged, cached contents remain valid. Conversely, if a mirror points to a repository holding different contents for the same coordinates, control the source and verification rather than relying on stale keys.

## 10. Lockfiles, Verification, and Caching Are Three Complementary Mechanisms

These three mechanisms are frequently confused:

| Mechanism | Question Answered |
|---|---|
| Dependency locking | Which exact versions were resolved and should stay stable? |
| Dependency verification | Do downloaded artifacts match trusted checksums/signatures? |
| CI/dependency cache | Can downloaded artifacts be reused to reduce network/time? |

Caching neither locks versions nor verifies artifact contents. Lockfiles do not guarantee repository artifacts were not mutated. Verification does not make dependency resolution deterministic if version declarations remain dynamic.

With Gradle, consider dependency locking and verification metadata for builds needing reproducibility. With Maven, use dependency management, Enforcer, and repository/tooling checksum/signature policies. Caching is strictly an acceleration layer above dependency policy.

## 11. Cache Security in CI

Caches can store internal JARs, proprietary plugins, generated outputs, or build data. If untrusted jobs have write access to a shared cache, they can inject malicious data that trusted jobs later restore.

Key principles:

- Never cache credentials, tokens, private keys, or files containing secrets.
- Never persist all of Gradle User Home or personal Maven settings if they may hold authentication data.
- Separate caches by trust level: untrusted forks/PRs vs. release branches.
- Allow only trusted branches to write to remote build caches or caches consumed by releases.
- PRs can read caches created by trusted branches, but never allow PRs to overwrite trusted caches.
- Apply least-privilege read/write permissions on repositories and cache services.
- Combine dependency verification with source repository controls.
- Never embed secret values into cache keys or logs.
- Clear/rotate namespaces if cache poisoning or altered artifacts are suspected.

Specifically with Gradle's remote build cache, tasks must declare accurate inputs/outputs and have no hidden side effects. If a cacheable task produces non-deterministic outputs or omits inputs, a wrong cache entry can propagate across multiple CI jobs.

## 12. Cache Keys and Concurrency

Multiple jobs can run concurrently for the same dependency set. Some cache services use immutable cache entries: the first job saving a key creates the entry, and later jobs cannot overwrite the same key. This reduces write races yet also means an old entry cannot be patched in place.

Good designs should:

- Use deterministic keys derived from inputs, without adding random timestamps.
- Use schema versions to create new namespaces when contents need changing.
- Allow jobs sharing a key to read the shared cache.
- Save caches only after dependency installation/builds complete successfully per policy.
- Never let PR jobs write caches usable by trusted release jobs.
- Monitor cache size/retention to avoid creating too many nearly identical keys.

Do not include run IDs or build numbers in dependency cache keys unless intentionally isolating every run. Doing so destroys cross-run reuse.

## 13. Example Gradle and Maven Workflows with Separated Caches

A workflow can use separate jobs or steps per tool. The examples below illustrate key structure only; action versions and matrices must align with the actual repository.

**Gradle dependency cache:**

```yaml
- name: Set up JDK
  uses: actions/setup-java@v4
  with:
    distribution: temurin
    java-version: '21'

- name: Cache Gradle dependencies
  uses: actions/cache@v4
  with:
    path: |
      ~/.gradle/caches/modules-2
    key: gradle-deps-v2-${{ runner.os }}-${{ runner.arch }}-${{ hashFiles('gradle/wrapper/gradle-wrapper.properties') }}-jdk21-${{ hashFiles('settings.gradle*', 'build.gradle*', '**/build.gradle*', 'gradle/libs.versions.toml', 'gradle.lockfile', '**/gradle.lockfile', 'gradle/verification-metadata.xml', 'build-logic/**', 'buildSrc/**') }}
    restore-keys: |
      gradle-deps-v2-${{ runner.os }}-${{ runner.arch }}-${{ hashFiles('gradle/wrapper/gradle-wrapper.properties') }}-jdk21-

- name: Cache Gradle distribution
  uses: actions/cache@v4
  with:
    path: ~/.gradle/wrapper/dists
    key: gradle-wrapper-v1-${{ runner.os }}-${{ hashFiles('gradle/wrapper/gradle-wrapper.properties') }}

- name: Build
  run: ./gradlew build --build-cache
```

**Maven local repository cache:**

```yaml
- name: Set up JDK
  uses: actions/setup-java@v4
  with:
    distribution: temurin
    java-version: '21'

- name: Cache Maven repository
  uses: actions/cache@v4
  with:
    path: ~/.m2/repository
    key: maven-repo-v1-${{ runner.os }}-${{ runner.arch }}-maven-wrapper-${{ hashFiles('.mvn/wrapper/maven-wrapper.properties') }}-jdk21-${{ hashFiles('**/pom.xml', '.mvn/extensions.xml', '.mvn/maven.config') }}
    restore-keys: |
      maven-repo-v1-${{ runner.os }}-${{ runner.arch }}-maven-wrapper-${{ hashFiles('.mvn/wrapper/maven-wrapper.properties') }}-jdk21-

- name: Verify
  run: ./mvnw -B verify
```

Do not use the same cache key or path for Gradle and Maven. Each tool has its own layout and resolution rules. If using `actions/setup-java` with its built-in Maven/Gradle caching option, inspect the keys/paths created by that action and avoid redundant caching with a separate `actions/cache` step without reason.

The examples above use JDK 21 as an illustrative value. If the workflow uses a multi-JDK matrix, use the actual matrix variable and decide whether to isolate caches by JDK based on dependency resolution/platform attributes.

## 14. Avoiding Common Cache Key Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| One generic key for all tools | May restore wrong layout or version data. | Namespace by purpose and build tool. |
| Keying solely by branch | Dependencies or tools change while stale caches are reused unchecked. | Hash manifests/lockfiles and tool configuration. |
| Keying dependency caches by full commit SHA | Every commit creates a new cache even when dependencies do not change. | Hash dependency/build configuration files. |
| Omitting OS/architecture when caches contain native artifacts | May restore binaries unable to run on the runner. | Differentiate platform/ABI when needed. |
| Hashing all source files for dependency caches | Cache gets invalidated after every code edit. | Hash only dependency management files. |
| Caching `build/` with a lockfile key | Stale classes/outputs may be used with new sources. | Use Gradle Build Cache or an input/output-aware task cache. |
| Using overly broad restore prefixes | May restore incompatible caches. | Keep tool/platform/runtime namespaces in prefixes. |
| Not hashing build logic/plugin declarations | Plugins or resolution rules change while the cache key stays constant. | Include settings, plugin management, and build logic. |
| Not using lockfiles with dynamic versions | The same key can resolve different dependencies over time. | Pin/lock versions and control changing modules. |
| Caching settings/credentials | Risk of exposing secrets or machine-specific configuration. | Cache artifact directories only; inject secrets via CI. |
| Allowing all PRs to write trusted remote caches | Cache poisoning from untrusted code. | Enforce trust boundaries and allow only trusted branches to push. |

## 15. Measuring Cache Effectiveness

Do not merely observe that a cache directory was restored and conclude the pipeline is faster. Measure both hit rates and restore costs.

Useful metrics:

- Exact cache hit/miss rate.
- Restore-key fallback rate.
- Cache archive download time.
- Downloaded/saved cache size.
- Dependency resolution and network download duration.
- Counts of `FROM-CACHE`, `UP-TO-DATE`, and `SUCCESS` tasks in Gradle.
- Cache hit rate by OS/JDK/branch.
- Frequency of cache invalidation by lockfiles/tool versions.
- Total build time before and after enabling caching.

A massive cache can spend more time downloading/extracting than downloading individual dependencies. If hit rates are low or archives grow too large, split caches by purpose or exclude rarely used data.

When comparing before/after, hold source, runner, JDK, tool version, and task requests constant. Inspect task outcomes to ensure builds did not speed up simply because tests/tasks were skipped.

## 16. Process for Designing and Updating Cache Keys

1. **Identify purpose:** dependency downloads, wrapper distribution, task outputs, configuration cache, or container layers.
2. **Select directories:** store only data belonging to that cache; exclude credentials, daemon state, and unmanaged outputs.
3. **List determining inputs:** tool version, platform, JDK, lockfiles, manifests, plugins/build logic, and profiles.
4. **Pick necessary dimensions:** include attributes in keys only if they affect compatibility or cache contents.
5. **Construct exact keys:** include namespace/schema version, tool/environment, and dependency fingerprint.
6. **Design fallbacks:** fall back only within the same compatibility scope; let the build tool resolve and verify contents after restore.
7. **Control trust:** define which jobs read/write caches and isolate untrusted PR caches from release caches.
8. **Verify invalidation:** alter lockfiles, tool versions, JDKs, or platforms individually and confirm keys change when expected.
9. **Measure hit rate/restore cost:** compare timings and sizes before expanding caches.
10. **Document policy:** describe hashed files, cache paths, restore prefixes, retention, and owners.

## 17. Sample Cache Policy for a Java Repository

A Java repository might define its policy as follows:

| Cache | Path | Key Dimensions | Fallback |
|---|---|---|---|
| Gradle wrapper | `~/.gradle/wrapper/dists` | Wrapper distribution version, schema | Same wrapper version. |
| Gradle dependencies | `~/.gradle/caches/modules-2` | Gradle version, platform when needed, JDK when resolution depends on it, settings/build scripts/version catalog/lockfiles | Same Gradle/platform/runtime namespace, optionally dropping dependency hash. |
| Gradle task outputs | Gradle local/remote build cache | Gradle task input fingerprint computed by Gradle | Never manually apply CI restore prefixes to output directories. |
| Maven dependencies/plugins | `~/.m2/repository` | Maven Wrapper version, platform/profile if needed, POMs/BOMs/extensions | Same Maven/platform namespace, optionally dropping POM hash. |
| Maven project outputs | Never cache `target/` wholesale with dependency keys | Use dedicated caching mechanisms if plugins/tools support and understand inputs/outputs | Per the dedicated tool's cache key. |

This policy keeps clear boundaries between caches. If a repository uses both Gradle and Maven, they may share dependency repositories at the server level, yet local caches and CI keys should remain separated by tool.

## 18. Key Principles to Remember

- Cache keys must describe the cached data and the conditions under which it can be reused.
- Separate dependency/download caches from task/build output caches.
- Namespace by tool and version; add OS/architecture/JDK when they affect contents or resolution.
- Hash manifests, lockfiles, version catalogs, settings, plugin declarations, and relevant build logic.
- Do not hash source files for dependency caches if sources do not alter the dependency graph.
- Let Gradle compute keys for task outputs via its input/output model and Build Cache.
- Never use dependency cache keys to restore `build/` or `target/` directories.
- Restore prefixes are strictly performance fallbacks; tools must still validate dependencies and task inputs.
- Lockfiles, verification, and caching solve three different problems.
- Never cache secrets or allow untrusted jobs to write caches used for releases.
- Monitor hit rates, sizes, restore times, and task outcomes to evaluate effectiveness.

Good cache key design means defining exact compatibility boundaries for each type of data. Dependency caches typically need tool version, resolution-affecting environment dimensions, and manifest/lockfile fingerprints; task output caches need complete input fingerprints and should be managed by the build tool. By separating caches by purpose, choosing justified dimensions, using bounded restore prefixes, and controlling write permissions, CI can leverage caching effectively while keeping builds reproducible, secure, and faithful to the running source revision.
