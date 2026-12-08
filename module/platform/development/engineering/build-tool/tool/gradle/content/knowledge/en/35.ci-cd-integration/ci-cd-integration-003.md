# Caching Gradle User Home with Proper Keys, Scope, and Permissions in CI/CD

## 1. Goal and Context

This lesson belongs to the **CI/CD Integration** group of the **Gradle Build Tool** topic. On a fresh CI runner for every job, Gradle may have to re-download the Gradle distribution, Maven dependencies, plugin JARs, Kotlin DSL scripts, and artifact transforms. Re-downloading everything on every workflow run slows down builds, wastes bandwidth, and puts pressure on repositories. Therefore, **Gradle User Home caching** is an important measure to speed up CI/CD.

However, `~/.gradle` does not only contain harmless cache files: it can contain `gradle.properties` with passwords, `init.d` with executed scripts, downloaded plugin code, and private Maven artifact contents. A cache "hit" written from untrusted code can cause **cache poisoning** or data leaks when a privileged release job restores it. Consequently, a sound strategy must simultaneously address **cache key**, **cache scope**, **read/write permissions**, **cached files**, **reproducibility**, and **security**.

By the end of this lesson, you will be able to:

1. Identify `GRADLE_USER_HOME` and directories worth caching, distinguishing them from `GRADLE_HOME` and project `.gradle`.
2. Design cache keys based on OS, CPU architecture, JDK, Gradle Wrapper, dependency lockfiles, and policy schema.
3. Distinguish keys from CI branch/repository scope and read/write authorization.
4. Use `gradle/actions/setup-gradle@v6` and `cache-provider: basic` properly on GitHub Actions.
5. Separate fork/read-only PRs from trusted default-branch cache writers.
6. Compare the manual `actions/cache/restore@v4` / `save@v4` approach and avoid double caching.
7. Design policies for GitLab CI, Jenkins, and containerized runners.
8. Understand `GRADLE_RO_DEP_CACHE`, locking, and how to share caches safely across containers.
9. Distinguish dependency cache, local/remote Build Cache, Configuration Cache, and task up-to-date checks.
10. Run a Java 17/JUnit lab, inspect stdout, cache restore/save logs, network downloads, and Gradle task outcomes.
11. Prevent credentials leakage, untrusted cache injection, checksum bypass, and shared runner contamination.
12. Diagnose false cache misses/hits, repository identity, retention, cleanup, quota, key rotation, and caching on ephemeral CI.

**Principle:** Cache is **a copy for acceleration**, not the source of truth for the dependency graph, artifact integrity, or access permissions.

## 2. What Is Gradle User Home?

Default:

~~~text
Linux/macOS:  ~/.gradle
Windows:      C:\Users\<user>\.gradle
~~~

It can be changed via an environment variable:

~~~bash
export GRADLE_USER_HOME="$HOME/.gradle"
~~~

or set specifically for CI:

~~~bash
export GRADLE_USER_HOME="$PWD/.gradle-ci"
./gradlew test --console=plain
~~~

On Windows PowerShell:

~~~powershell
$env:GRADLE_USER_HOME = Join-Path (Get-Location) ".gradle-ci"
.\gradlew.bat test --console=plain
~~~

The Gradle CLI also supports:

~~~bash
./gradlew --gradle-user-home /path/to/isolated-home test
~~~

Distinguish clearly:

| Path/Concept | Contents | Is It Gradle User Home? |
| --- | --- | --- |
| `GRADLE_USER_HOME` | Global caches, downloaded distributions, possibly credentials/init scripts | Yes |
| `GRADLE_HOME` | Installation directory of a Gradle distribution | No |
| `<root>/.gradle` | Project-local history and Configuration Cache | No |
| `<root>/build` | Compiled classes, test reports, JARs, and generated outputs | No |
| `~/.m2/repository` | Maven local repository | No |
| `GRADLE_RO_DEP_CACHE` | Shared read-only dependency cache snapshot | No; it is a separately configured secondary source |

If the cache action caches `$HOME/.gradle` while the Gradle process uses `GRADLE_USER_HOME=/tmp/work/.gradle`, you might see cache restore succeed in logs while Gradle still re-downloads dependencies. **Match the restored path and the path Gradle reads exactly**.

## 3. Directories Inside User Home

Reference structure:

~~~text
GRADLE_USER_HOME/
├── caches/
│   ├── modules-2/          Downloaded modules/JAR/POM and metadata
│   ├── build-cache-1/      Local task-output Build Cache
│   ├── <gradle-version>/   Kotlin DSL/scripts/generated Gradle JARs
│   ├── transforms-N/       Artifact transforms (N is format)
│   └── jars-N/             Instrumented JARs (N is format)
├── wrapper/
│   └── dists/              Gradle Wrapper distributions
├── daemon/                 Daemon logs and runtime state
├── jdks/                   Provisioned Java toolchains if any
├── notifications/
├── gradle.properties       May contain secret values
└── init.d/                 Initialization scripts
~~~

Cache format directory names change across Gradle versions. Do not write pipelines that rigidly depend on a specific number in `transforms-N` or `jars-N` without checking the Gradle Wrapper.

### 3.1. What Should Be Cached

- `caches/modules-2`: dependency artifact and metadata cache; typically has the clearest impact on network downloads.
- `wrapper/dists`: avoids re-downloading the Gradle distribution via the Wrapper.
- Certain version-specific Kotlin DSL/script caches and artifact transforms: can benefit heavy builds, but size and portability must be measured.
- `notifications` and selected Gradle state that dedicated actions know how to handle, per the current version/provider.

### 3.2. What Should NOT Be Put into Shared Cache

- `gradle.properties` when it contains usernames/passwords/private repository tokens.
- `init.d` containing init scripts that can execute code when Gradle starts.
- Signing keys, keystores, SSH keys, or environment files containing secrets.
- `daemon` logs, worker state, transient files, Gradle lock files.
- All project `build/` directories as an uncontrolled part of the User Home cache.
- The entire project `.gradle/configuration-cache` without an encryption/trust policy.
- Arbitrary files under home created by plugins with unclear provenance.

**Do not use "cache all of `~/.gradle`" as the default**. Prefer `gradle/actions/setup-gradle` or selective directories via an appropriate cache action.

## 4. Cache Layers in a Gradle CI Job

| Mechanism | Function | Signal |
| --- | --- | --- |
| Dependency Cache | Downloaded dependencies, metadata, artifact transforms | Fewer Maven/JAR downloads |
| Gradle distribution cache | Downloaded Wrapper distribution | No Gradle ZIP download on every run |
| Up-to-date checks | Valid local task inputs/outputs | `UP-TO-DATE` |
| Build Cache | Restores task outputs by fingerprint/cache key | `FROM-CACHE` |
| Configuration Cache | Reuses configured task graph/state | `Configuration cache entry reused` |

Distinction:

~~~text
Gradle User Home caching:
  -> avoids re-downloading dependencies/distribution

Build Cache:
  -> avoids recompiling or regenerating task outputs

Configuration Cache:
  -> avoids recomputing the configuration task graph

Up-to-date:
  -> avoids executing task actions when existing outputs remain valid
~~~

A new CI job may have yesterday's User Home cache yet **no** `build/classes/java/main`, so `compileJava` can still run. Conversely, a remote Build Cache may restore class outputs while a private Maven dependency still needs downloading because the dependency cache is missing. Do not lump all numbers into a single "cache hit".

## 5. Cache Key, Cache Scope, and Permissions

Three independent concepts:

**Cache key**: identifier string for an archive/entry, constructed by the workflow/action.

~~~text
gradle-v2-linux-x64-jdk17-wrapperhash-lockhash
~~~

**Cache scope**: repository, branch, PR merge ref, namespace, workflow, or protected environment controlled by the CI platform. A job with the exact key can still be denied a restore if it is in a disallowed scope.

**Permissions**: rights to read or create/write/evict cache entries based on actor, event type, and provider rules. Do not assume `contents: read` on a GitHub token is enough to govern the entire Cache API, because the cache service has its own policies and tokens.

~~~text
           Key match?
             |
             v
       Scope allows restore?
             |
             v
         Read allowed?
             |
             v
        Restore archive

          Trusted writer?
             |
             v
        Save allowed?
             |
             v
         Save archive
~~~

A key prefix `main-` **is not a permission boundary**. Writers must be constrained via workflow/event, protected branches, secret access rules, and cache provider permissions.

## 6. Designing Purposeful Cache Keys

For manual caching, factors that commonly matter:

1. **OS**: Linux, Windows, macOS have path/native artifact differences.
2. **Architecture**: x64, arm64, especially for native dependencies/transform artifacts.
3. **JDK vendor/major**: Temurin 17, Java 21, or toolchain variants.
4. **Gradle Wrapper**: `gradle/wrapper/gradle-wrapper.properties` file.
5. **Dependency locks**: root/subproject `gradle.lockfile` when present.
6. **Version catalog**: `gradle/libs.versions.toml` if used.
7. **Dependency verification metadata**: if changes affect policy/graph.
8. **Cache schema prefix**: `gradle-v1`, `gradle-v2` for intentional rotation.
9. **Trust tier**: separating trusted base builds and untrusted feature/PR entries when isolation is required.

Conceptual example:

~~~text
gradle-v3-Linux-X64-temurin17-wrapperA-lockB
gradle-v3-Windows-X64-temurin17-wrapperA-lockB
gradle-v3-Linux-ARM64-temurin21-wrapperA-lockB
~~~

**Overly tight keys** containing a commit SHA on every run typically cause constant misses. **Overly broad keys** shared across OS/JDK/trust tiers risk restoring incompatible or unsafe caches.

### 6.1. Restore-Key Prefixes as a Fallback Strategy

Example:

~~~text
Exact:
  gradle-v3-Linux-X64-temurin17-abc123

Fallback:
  gradle-v3-Linux-X64-temurin17-
~~~

When the exact key does not exist yet, the action can look for an entry matching the prefix within the **CI-allowed scope**. Gradle will still resolve missing dependencies. Do not set a fallback as broad as `gradle-` if it bridges different OS/trust tiers.

### 6.2. Should Every `build.gradle.kts` Be Hashed?

Not necessarily. A minor change to a task description should not wipe out the entire downloaded JAR cache. Dedicated cache actions implement eviction/Gradle internal metadata logic; manual keys should generally hash dependency/Wrapper-related files. When the dependency graph changes, Gradle can download missing artifacts into the home restored from a fallback.

### 6.3. Combining Architecture/Version Intentionally

`wrapper/dists` may be identical between JDK 17/21, but if a manual cache key separates JDKs, you accept the trade-off between simplicity/size and hit rate. With a Gradle-specific action, it is better to use the caching mechanism it implements rather than crafting one complex key covering the entire home.

## 7. Trust Matrix for Branches and CI Events

| Job Type | Cache Restore | Cache Save | Secrets |
| --- | --- | --- | --- |
| Protected default branch `push` | Yes, from trusted namespace | **Allowed** per policy | Least privilege |
| Trusted release | Only trusted cache | Can be read-only or separate scope | Controlled release credentials |
| Feature branch | Read default-branch cache if scope allows | Usually read-only | No release secrets |
| Pull request from fork | Restore only from allowed scopes, consider read-only | **Must not write trusted cache** | No production secrets |
| `pull_request_target` with untrusted checkout | Should isolate/bypass cache | Do not touch trusted namespace | Do not run PR code with privileged secrets |
| Self-hosted multi-tenant runners | Per tenant/job | Only trusted writers | Do not share credentials/home |
| Cache warming job | Read/write in trusted scope | Yes | Minimal permissions needed for dependency sources |

**Do not run untrusted Gradle code in a privileged workflow just because caching is needed.** A PR can modify build scripts, plugin versions, or the Wrapper URL: those contents are executable code, not just harmless Java source.

### 7.1. Why Are Fork PRs Dangerous?

An untrusted PR can:

1. Modify a build script to download a malicious plugin.
2. Inject files into a shared Gradle cache if the writer scope is too broad.
3. Wait for a trusted release job to restore the archive.
4. When Gradle loads plugins/init scripts, malicious code gains an opportunity to read secrets or tamper with artifacts.

This is **cache poisoning**. Restricting write permissions and not sharing caches across trust boundaries is the first line of defense.

### 7.2. GitHub Actions Branch Scopes

GitHub Actions Cache also enforces scoping by branch/default branch/PR merge ref. `pull_request` caches have separate restrictions and cannot automatically overwrite default-branch entries. Some low-trust triggers have write restrictions relative to the default-branch scope. However, policies can vary by event/organization settings.

It is still best to configure `cache-read-only` explicitly in workflows and inspect events like `workflow_run`, `issue_comment`, and `pull_request_target` before allowing privileged secrets.

## 8. GitHub Actions: Using `setup-gradle` as the Cache Owner

On GitHub, the straightforward implementation is usually:

1. `actions/checkout` checks out source.
2. `actions/setup-java` selects the JDK without enabling its own Gradle cache.
3. `gradle/actions/setup-gradle` manages User Home caching and Gradle diagnostics.
4. Run Gradle Wrapper: `./gradlew test`.

Current `setup-gradle@v6` documentation provides `cache-provider`:

- `basic`: open-source cache provider backed by GitHub Actions Cache.
- `enhanced`: optimized provider with its own availability/cost model.
- `external`: informs the action not to restore/save User Home because an external cache system already handles it.

The example uses `basic` to avoid depending on commercial caching providers.

### 8.1. Complete Workflow: `.github/workflows/gradle-ci.yml`

~~~yaml
name: Gradle Java CI

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout sources
        uses: actions/checkout@v6

      - name: Configure JDK 17
        uses: actions/setup-java@v5
        with:
          distribution: temurin
          java-version: '17'

      - name: Configure Gradle caching
        uses: gradle/actions/setup-gradle@v6
        with:
          cache-provider: basic
          cache-read-only: ${{ github.event_name != 'push' || github.ref != 'refs/heads/main' }}

      - name: Check Wrapper version
        run: ./gradlew --version

      - name: Run tests
        run: ./gradlew test --no-daemon --console=plain
~~~

**Prerequisites:** Repository contains the Wrapper JAR, Wrapper properties, and an executable `gradlew`; Gradle version supports the selected JDK. Replace `main` if the actual default/protected branch has a different name.

Security implications:

- Trusted `push` to `main` can **write cache**; PRs or feature branches are **read-only** within access scope.
- `permissions: contents: read` reduces repo token permissions, but **does not automatically replace** CI cache write restrictions.
- The job is not granted signing/Maven publish secrets.
- Gradle Wrapper pins the Gradle version required by the project instead of picking an arbitrary Gradle on the runner.
- `--no-daemon` can be suitable for short jobs, but **is not a condition for a cache hit**.

### 8.2. Avoid Creating Double Caching

Do not add to the same job:

~~~yaml
- uses: actions/setup-java@v5
  with:
    distribution: temurin
    java-version: '17'
    cache: gradle
~~~

when `gradle/actions/setup-gradle` is already used. Likewise, do not use another `actions/cache@v4` to restore/save `$HOME/.gradle` in the same workflow job.

If an organization-managed external caching mechanism already exists, use `cache-provider: external` (or disable per docs) to avoid two cache owners competing over the same files.

### 8.3. `setup-gradle` Detects Pre-Existing User Home

If a runner already has `$GRADLE_USER_HOME/caches` before `setup-gradle` restores, the action may avoid overwriting and log that caching is disabled because the home is non-empty. Do not mechanically enable `cache-overwrite-existing: true` on self-hosted runners: you must know who owns the cache and what credentials/init scripts might already be there.

**Better approach:** use an ephemeral/private Gradle User Home per job, avoid overlapping cache restores, and pick one clear owner.

### 8.4. Pin Action Versions

Major tags `@v6`/`@v5` in the lesson improve readability. Under strict security policies, pin full reviewed commit SHAs, monitor Dependabot updates, and check supply-chain provenance. Do not invent an unverified SHA.

## 9. Configuration Cache in GitHub Actions and Encryption Keys

Configuration Cache is **project-local** by default:

~~~text
<project>/.gradle/configuration-cache/
~~~

Not `$GRADLE_USER_HOME/caches/modules-2`. `setup-gradle` documentation states that saving/restoring Configuration Cache via the action requires supplying `cache-encryption-key`.

In the same `setup-gradle` step, you can add:

~~~yaml
- name: Configure Gradle caching
  uses: gradle/actions/setup-gradle@v6
  with:
    cache-provider: basic
    cache-read-only: ${{ github.event_name != 'push' || github.ref != 'refs/heads/main' }}
    cache-encryption-key: ${{ secrets.GRADLE_ENCRYPTION_KEY }}
~~~

**This is a replacement step**, not a second step added to the workflow creating double caching.

To generate a key once on a trusted admin machine:

~~~bash
openssl rand -base64 16
~~~

Store the output as the GitHub Actions secret `GRADLE_ENCRYPTION_KEY`, and **do not print the key in CI logs**. If a fork PR is not granted the secret, the action cannot save/restore the encrypted Configuration Cache like the trusted `main` job; that is normal. **Do not grant privileged secrets to PRs just to improve cache hit rate.**

### 9.1. Encryption Does Not Replace Permissions

An actor holding both the cache bytes and the encryption key can decrypt it. Access controls must protect the cache storage, the key, and the CI environment. Do not upload project `.gradle/configuration-cache` to a public artifact store.

### 9.2. Configuration Cache Is Not Build Cache

`Configuration cache entry reused` means Gradle skipped reconfiguring the corresponding task graph; `:compileJava FROM-CACHE` means the task output was restored from the Build Cache. These mechanisms can appear together but do not determine one another.

## 10. Alternative: Manual `actions/cache` with Explicit Keys

When custom keys/prefixes/restore policies are needed, you can use `actions/cache/restore@v4` and `actions/cache/save@v4`. **This approach replaces `setup-gradle` User Home caching; do not use both concurrently.**

### 10.1. Complete Manual Cache Workflow

~~~yaml
name: Gradle Manual Cache

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest

    env:
      GRADLE_USER_HOME: ${{ github.workspace }}/.gradle-ci

    steps:
      - uses: actions/checkout@v6

      - uses: actions/setup-java@v5
        with:
          distribution: temurin
          java-version: '17'

      - name: Restore selected Gradle caches
        uses: actions/cache/restore@v4
        with:
          path: |
            .gradle-ci/caches/modules-2
            .gradle-ci/wrapper/dists
          key: gradle-v2-${{ runner.os }}-${{ runner.arch }}-jdk17-${{ hashFiles('gradle/wrapper/gradle-wrapper.properties', 'gradle/libs.versions.toml', 'gradle.lockfile') }}
          restore-keys: |
            gradle-v2-${{ runner.os }}-${{ runner.arch }}-jdk17-

      - name: Build and test
        run: ./gradlew test --no-daemon --console=plain

      - name: Save only from trusted default branch
        if: github.event_name == 'push' && github.ref == 'refs/heads/main'
        uses: actions/cache/save@v4
        with:
          path: |
            .gradle-ci/caches/modules-2
            .gradle-ci/wrapper/dists
          key: gradle-v2-${{ runner.os }}-${{ runner.arch }}-jdk17-${{ hashFiles('gradle/wrapper/gradle-wrapper.properties', 'gradle/libs.versions.toml', 'gradle.lockfile') }}
~~~

Technical points:

- `GRADLE_USER_HOME` is placed inside the workspace, matching the cache paths.
- Only dependency `modules-2` and Gradle distributions are cached—not secrets, `init.d`, daemon, or full project outputs.
- The key separates OS, architecture, and JDK 17, while the hash covers the Gradle Wrapper and relevant dependency configuration files.
- `restore-keys` falls back only within the same OS/arch/JDK prefix.
- PRs only restore. The save step is invoked only on trusted `push main`.
- GitHub Cache API still enforces its branch/repository scope rules.
- Do not use `setup-java` `cache: gradle`, `setup-gradle` caching, or a second cache owner in the job.

### 10.2. When a Repo Has Multiple Lockfiles

The example above reads root `gradle.lockfile` if present. A multi-project build may have multiple lockfiles/independent builds, so expand the hash pattern to match actual files. If a listed file does not exist, `hashFiles` omits it from the hash. Do not hash all Java sources as the dependency cache key.

### 10.3. Why Separate Restore and Save?

Separating the steps ensures read-only jobs have no save action at all. In a workflow using unified `actions/cache@v4`, note that auto-save might not express policy as clearly as separate restore/save steps. When the exact key already exists, caches can be immutable and save skips creating a new entry; do not treat "cache key already exists" as a build failure.

### 10.4. Fallback Restore Does Not Guarantee Offline Builds

A fallback entry may lack a JUnit plugin, a new Maven module, or the right repository metadata. Gradle still has to resolve dependencies and download what is missing. Do not use `--offline` as a default workaround when restoring a partial cache.

## 11. Gradle Dependency Cache and Repository Identity

The Dependency Cache is not just JAR files; it contains:

1. A content-addressed downloaded artifact store.
2. A binary metadata store including module descriptors, resolved versions, and repository origins.

Key points to remember:

- Gradle records repository identity (URL/type/layout). The same Maven coordinates from different repositories are not automatically treated as the same data source.
- Artifacts can be stored by checksum, not merely by filename.
- Dynamic versions and changing/SNAPSHOT dependencies have metadata TTLs.
- `--refresh-dependencies` makes Gradle recheck metadata, potentially using checksums/HEAD requests to avoid re-downloading identical files.
- `--offline` only uses existing cached artifacts; missing modules will fail.
- Cache metadata formats change across Gradle releases, requiring Wrapper compatibility.
- If copying the dependency cache manually, do not copy `*.lock` or `gc.properties`.
- Dependency locks and verification metadata—not the existence of a cache key—are what matter for reproducible builds.

### 11.1. `--refresh-dependencies` Does Not Mean Deleting Every JAR

~~~bash
./gradlew test --refresh-dependencies --console=plain
~~~

Gradle revalidates resolution state, but does not force re-downloading every artifact if checksums/metadata show the file is unchanged. Do not add this flag unconditionally to every CI build, as it increases unnecessary network requests.

### 11.2. `--offline` Is a Separate Policy

~~~bash
./gradlew test --offline --console=plain
~~~

Suitable when an air-gapped build or prefetch coverage verification is needed. A CI archive cache hit **is not enough** to prove all dependencies are available to run offline.

### 11.3. Private Repositories

A cache can contain **private library JARs** even without caching tokens. For fork PRs or public CI artifact storage, internal JAR contents themselves can be sensitive. Consider isolation: low-trust jobs should not have read access to caches containing proprietary modules unless approved.

## 12. Sharing Caches Across Container Builds and File Locking

Gradle's dependency cache uses file-based locking. Concurrent access to a writable metadata cache by multiple Gradle processes is only properly supported when they can communicate with each other, which is generally not guaranteed across independent containers or network filesystems.

**Do not mount the same writable `~/.gradle/caches/modules-2` into multiple concurrent containers and rely solely on locks.**

### 12.1. Per-Job Writable Home

~~~text
Container A: GRADLE_USER_HOME=/work/A/gradle-home (writable)
Container B: GRADLE_USER_HOME=/work/B/gradle-home (writable)
Container C: GRADLE_USER_HOME=/work/C/gradle-home (writable)
~~~

Each job has its own state and permissions.

### 12.2. Trusted Read-Only Dependency Cache

Gradle supports `GRADLE_RO_DEP_CACHE` pointing to a read-only directory containing `modules-2`:

~~~text
/opt/trusted-gradle-deps/
  modules-2/
    files-2.1/
    metadata-.../

Container A:
  GRADLE_RO_DEP_CACHE=/opt/trusted-gradle-deps
  GRADLE_USER_HOME=/work/A/gradle-home

Container B:
  GRADLE_RO_DEP_CACHE=/opt/trusted-gradle-deps
  GRADLE_USER_HOME=/work/B/gradle-home
~~~

Containers can read the shared immutable snapshot; missing dependencies are downloaded into the writable per-job home. This is not a way to write into a shared writable cache.

**Conditions:** seed via a trusted job, copy `modules-2` as a snapshot that is not modified by a writer while readers use it, exclude `*.lock`/`gc.properties`, and verify Gradle version compatibility. This feature is described as incubating in current Gradle docs, so check your Wrapper version.

## 13. Filesystem Permissions of Gradle User Home

On POSIX, Gradle Security docs recommend making User Home owner-only and `gradle.properties` private:

~~~bash
chmod 700 "$GRADLE_USER_HOME"
chmod 600 "$GRADLE_USER_HOME/gradle.properties"
~~~

Run `chmod 600` only if the file exists. On Windows, use NTFS ACLs instead of POSIX `chmod`.

Security checklist:

- Do not share a writable User Home between two CI users/tenants with different trust levels.
- Do not cache `gradle.properties`, `init.d`, or signing keys.
- Do not let PR code execute on a self-hosted runner holding tokens from a previous job.
- Restrict permissions on S3/GCS/blob containers used for caching.
- Do not allow low-trust actors to delete/write trusted cache entries.
- Isolate environment variables and repository credentials per job.
- On reused runners, enforce cleanup and ephemeral workspaces.
- Audit cache provenance, who wrote it, scope, and last update time.

### 13.1. `init.d` Is Especially Dangerous

Gradle initialization scripts can load and execute before project tasks. If an untrusted job writes a script into a shared home that a release job later restores, code risks executing with privileged credentials. This is why **cache poisoning cannot be solved by cache keys alone**.

### 13.2. Read-Only Caches Also Require Trust Verification

A read-only PR does not guarantee downloaded executable artifacts are safe if the cache it reads was already poisoned by another actor. Combine trusted writers, dependency verification, and plugin/Wrapper integrity checks.

## 14. Protecting Gradle Wrapper and Dependencies

Keep critical files under review:

~~~text
gradle/wrapper/gradle-wrapper.properties
gradle/wrapper/gradle-wrapper.jar
gradle/verification-metadata.xml
gradle.lockfile (or lockfiles in subprojects)
gradle/libs.versions.toml
~~~

Gradle Wrapper must download a trusted distribution. If your organization checks the distribution ZIP hash, use `distributionSha256Sum` with the real checksum, never a dummy value. Dependency Verification checks checksums/signatures against a metadata policy; dependency locking pins dependency versions.

**Note:** Cache keys classify entries; **checksums/signatures** assess binary identity/integrity against a trusted source. A cache hit does not replace dependency verification.

## 15. Java 17 Lab Verifying Correctness After Cache Restore

The purpose is to prove the build produces the right result across a fresh User Home, a warm User Home, and a restored CI cache.

Structure:

~~~text
gradle-cache-ci-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── src/main/java/demo/Greeting.java
├── src/test/java/demo/GreetingTest.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/...
~~~

Requirements: JDK 17, valid Gradle Wrapper, Maven Central or an allowed mirror to download JUnit on a cold run.

### 15.1. `settings.gradle.kts`

~~~kotlin
rootProject.name = "gradle-cache-ci-lab"
~~~

### 15.2. Complete `build.gradle.kts`

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    application
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.10.2"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}

application {
    mainClass.set("demo.Greeting")
}
~~~

`application` creates Java/Application conventions and the Gradle `run` task. The JUnit BOM version is pinned for a reproducible example; it is not claimed to be the latest release.

### 15.3. `src/main/java/demo/Greeting.java`

~~~java
package demo;

public final class Greeting {
    private Greeting() {
    }

    public static String message() {
        return "Xin chào từ Gradle CI!";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

### 15.4. `src/test/java/demo/GreetingTest.java`

~~~java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingTest {
    @Test
    void hasExpectedMessage() {
        assertEquals(
            "Xin chào từ Gradle CI!",
            Greeting.message()
        );
    }
}
~~~

### 15.5. Running via Gradle Wrapper

Linux/macOS:

~~~bash
./gradlew test run --console=plain
./gradlew test run --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat test run --console=plain
.\gradlew.bat test run --console=plain
~~~

**Exact line printed by Java `main`:**

~~~text
Xin chào từ Gradle CI!
~~~

JUnit has one test method, expected to pass. Lines like `> Task ...`/`BUILD SUCCESSFUL` vary by Gradle version, caches, and console settings. The `run` task may execute on every invocation because it prints to the console, whereas compile/test tasks may report `UP-TO-DATE`; do not mistake that for a User Home cache miss.

### 15.6. Compiling/Running Pure Java 17

~~~bash
mkdir -p out
javac -encoding UTF-8 --release 17 \
  -d out src/main/java/demo/Greeting.java
java -cp out demo.Greeting
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac -encoding UTF-8 --release 17 -d out src\main\java\demo\Greeting.java
java -cp out demo.Greeting
~~~

**Stdout** remains `Xin chào từ Gradle CI!`. `javac`/`java` commands outside Gradle only verify source/Java output and **do not prove the User Home cache restored properly**.

## 16. Lab: Cold vs Warm Dependency Cache

### 16.1. Using a Separate Test Home to Avoid Touching Personal Data

Linux/macOS:

~~~bash
export GRADLE_USER_HOME="$PWD/.gradle-ci-lab"
./gradlew test --console=plain
~~~

PowerShell:

~~~powershell
$env:GRADLE_USER_HOME = Join-Path (Get-Location) ".gradle-ci-lab"
.\gradlew.bat test --console=plain
~~~

Add `.gradle-ci-lab/` to `.gitignore` if kept long-term. Never commit cache or secret files.

### 16.2. Inspecting the Cache Directory

~~~bash
du -sh "$GRADLE_USER_HOME/caches/modules-2"
du -sh "$GRADLE_USER_HOME/wrapper/dists"
~~~

If the directory does not exist yet, `du` may fail—that is normal with a cold home.

### 16.3. Experiment

1. Run the build with a cold User Home: Gradle downloads distribution/JUnit/plugin artifacts.
2. Cache `modules-2`/`wrapper/dists` per workflow policy.
3. In a fresh runner/job with the same trust tier/OS/JDK, restore the right key.
4. Run the same Wrapper and `./gradlew test run`.
5. Observe action logs: cache hit/exact key/fallback/restored size.
6. Observe Gradle downloads and build duration.
7. Verify JUnit passes and Java stdout is exact.
8. Compare with a similar cold runner to quantify the benefit.

**Benchmarking caution:** Daemon/JIT warmup, Maven Central response times, and a separate Build Cache also affect duration. A 3 GB cache archive that takes longer to download/extract may be less effective than caching only modules.

### 16.4. When Cache Hits Yet Gradle Still Downloads Dependencies

- The archive contains only part of the artifacts.
- The project added a new library/plugin version.
- The metadata TTL of a dynamic/changing dependency expired.
- Repository URL/type/layout changed.
- CI's `GRADLE_USER_HOME` path differs from the restored path.
- JDK/Gradle Wrapper is partially incompatible with the cache format.
- Restored via a fallback key without the exact dependency set.
- Gradle plugin portal cache state differs from Maven Central state.

A successful archive restore **does not** mean Gradle needs zero network access. Use `--info` when needed, while avoiding logging secrets.

## 17. GitLab CI: Access Control via Cache Policy

GitLab CI provides `cache:key`, `cache:paths`, and `cache:policy` alongside cache backend/runner permissions. A read-only example for untrusted branches:

~~~yaml
image: eclipse-temurin:17-jdk

variables:
  GRADLE_USER_HOME: "$CI_PROJECT_DIR/.gradle-ci"

stages:
  - test

gradle-test:
  stage: test
  cache:
    key:
      files:
        - gradle/wrapper/gradle-wrapper.properties
      prefix: "gradle-$CI_COMMIT_REF_SLUG"
    paths:
      - .gradle-ci/caches/modules-2/
      - .gradle-ci/wrapper/dists/
    policy: pull
  script:
    - ./gradlew test --no-daemon --console=plain
~~~

**Meaning:** `policy: pull` only restores without uploading. A `prefix` based on branch slug isolates caches, though it also means feature branches may not receive a common default-branch cache.

A **trusted seed job** on a protected default branch can use a cache block with:

~~~yaml
cache:
  key:
    files:
      - gradle/wrapper/gradle-wrapper.properties
    prefix: gradle-trusted-main
  paths:
    - .gradle-ci/caches/modules-2/
    - .gradle-ci/wrapper/dists/
  policy: pull-push
~~~

This is an alternative fragment for a **job guaranteed by `rules` to run only on a trusted protected branch**. Do not combine both cache blocks in the same job. If PRs should read the seed cache, design GitLab `fallback_keys` and protected/non-protected cache separation intentionally; do not assume every MR has permission to read private/protected caches.

### 17.1. GitLab Runner Backend Is Also a Security Boundary

Even with YAML `policy: pull`, a runner using an object storage bucket with overly broad credentials can still be a risk. Audit the CI runner, object storage, protected branch rules, and cache key collisions. Never expose release secrets to jobs running fork code.

## 18. Jenkins and Self-Hosted Runners

Jenkins caching depends on runner lifecycle, persistent volumes, or an artifact-cache plugin; there is no standard `setup-gradle` action like on GitHub.

A shell step on a Linux agent can use:

~~~bash
export GRADLE_USER_HOME="$WORKSPACE/.gradle-ci"
./gradlew --version
./gradlew test --no-daemon --console=plain
~~~

**This snippet only isolates User Home**; it does not automatically provide cross-build caching. A separate backend/volume must store selected directories from trusted jobs and restore the matching key/scope.

Requirements for Jenkins/self-hosted:

- A dedicated writable Gradle User Home per job/tenant.
- Owner-only file permissions, retaining no credentials from other jobs.
- Never run PRs on a release runner holding signing keys.
- Never mount a shared writable cache across concurrent containers.
- Designate trusted writers / read-only readers.
- Have lifecycle cleanup and cache retention.
- Inject secrets through a credentials store; never save secrets in archives.

### 18.1. `stash/unstash` Does Not Automatically Create a Global Cache

Jenkins `stash` is typically for passing files between stages/nodes within one pipeline, not for persisting a dependency cache across all builds/repos. Do not assume "stashed" means next week's cold runner won't re-download Maven dependencies.

## 19. Remote Build Cache Is a Separate Configuration

To avoid recompiling Java on fresh workers, use Gradle **Build Cache** for task outputs. A trusted remote Build Cache usually has a policy:

~~~text
Trusted main:
  read + push validated task outputs

Feature branch / PR:
  read only, do not push to privileged namespace

Release:
  read trusted cache, or bypass when security policy requires
~~~

This is **a separate permission** from the Gradle User Home dependency cache. User Home cache reduces dependency downloads; Build Cache reduces task work. Do not give untrusted jobs remote Build Cache push credentials, and do not cache task outputs containing secrets.

A `settings.gradle.kts` fragment illustrating only local Build Cache:

~~~kotlin
buildCache {
    local {
        isEnabled = true
    }
}
~~~

It **does not** declare a remote cache. Remote caching requires an `HttpBuildCache` backend, HTTPS URL, credentials, and a real writer policy—never fabricate a dummy endpoint and claim it runnable.

### 19.1. Why Isn't a Cacheable Task Always Safe?

A custom task might read environment/untracked files, produce timestamp-dependent outputs, or call a mutating remote API. If the cache output does not reflect semantic inputs, a Build Cache hit can yield wrong outputs. Task cacheability must be evaluated separately, not inferred from dependency cache hits.

## 20. Configuration Cache on CI Is a Separate Layer

`<root>/.gradle/configuration-cache` stores the configured task graph/state, may contain secret-bearing fields, and must satisfy serialization requirements. User Home action caching is not automatically equivalent to Configuration Cache restore.

When `gradle/actions/setup-gradle` has `cache-encryption-key`, the action can save/restore Configuration Cache via supported mechanisms. Do not manually archive project-local state into a public cache just for speed.

If ephemeral CI does not restore the Configuration Cache, each run may print `Configuration cache entry stored` yet achieve **no cross-job reuse**. That does not mean dependency/User Home caching failed.

## 21. Security: Preventing Cache Poisoning and Credential Leaks

Threat model:

~~~text
Untrusted PR changes build.gradle.kts
       |
       v
Loads malicious Gradle plugin / writes cache data
       |
       v
Wrongly shared cache receives untrusted bytes
       |
       v
Privileged release job restores poisoned cache
       |
       v
Plugin/init logic executes with secrets
       |
       v
Credential leak, artifact tampering, compromised release
~~~

Defense-in-depth:

1. PRs must not write trusted caches.
2. Release workflows must not restore caches lacking provenance.
3. Avoid `pull_request_target` checking out PR code and running Gradle with secrets.
4. Do not share `gradle.properties`, `init.d`, signing keys, or daemon logs.
5. Pin/validate Gradle Wrapper, dependency verification, and locks.
6. Use HTTPS Maven/plugin repositories to reduce repository substitution/dependency confusion.
7. Audit cache writer identities and branch scopes.
8. Keep CI tokens least-privilege, supplying secrets only to trusted jobs.
9. Isolate tenants/homes/containers on self-hosted runners.
10. Do not treat a cached binary as verified merely because the key matched.
11. Assess whether private artifacts in cache could be exposed to fork PRs.
12. On an incident, rotate the cache namespace/key and revoke/rotate related secrets.

**Read-only is necessary, not sufficient**: if the source cache is already poisoned, read access can still bring malicious code into the build.

## 22. Cache Retention, Cleanup, and Quota

Gradle periodically cleans up unused artifacts/version-specific caches; CI cache actions also perform cleanup. In `setup-gradle@v6`, the main modes include:

~~~yaml
with:
  cache-provider: basic
  cache-cleanup: on-success
~~~

This is a **configuration fragment of the `setup-gradle` step**, not a standalone runnable workflow. Values:

- `on-success`: attempts to clean stale entries before saving if Gradle builds in the job succeeded.
- `always`: attempts cleanup even if the build failed.
- `never`: performs no action-driven cleanup.

When action caching is disabled/read-only, cleanup behavior differs from writable cache mode. Check version-specific docs before tuning.

Measure:

- Cache restore/download duration.
- Cache upload duration.
- Archive size (modules vs transforms).
- Gradle distribution/JUnit download counts.
- CI storage quota and eviction frequency.
- Build duration and task outcomes separately.
- Exact key hit, fallback key hit, or miss.
- Cache-writing job/actor/trust tier.

A huge archive is not always faster than downloading a few JARs over a fast Maven mirror. Keep a single cache owner and only directories with clear ROI.

### 22.1. Key Rotation

Increment the prefix from `gradle-v2` to `gradle-v3` when:

- Changing cache schema/contents.
- Major Gradle/JDK upgrades make older caches poorly compatible.
- A corruption/security incident occurs.
- Separating trust tiers or backends.
- Excluding old caches from restore fallback.

Do not bump the version prefix on every commit when reuse is the goal.

## 23. CI Troubleshooting

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Cache restore hits yet Gradle downloads JARs | Partial entry, repo identity/TTL, new dependency | Action logs + Gradle `--info` |
| Cache always misses | Key changed, branch scope, path mismatch | Key/restore logs, `GRADLE_USER_HOME` |
| PR does not see `main` cache | GitHub scopes or event access restrictions | Read CI cache access docs |
| PR has write access to trusted cache | Misconfigured policy | Enable read-only, protected writer jobs |
| Fork PR does not reuse Configuration Cache | Missing encryption secret | Expected; do not leak key |
| Self-hosted `setup-gradle` disables cache | Pre-existing User Home | Single owner only, isolate runner |
| Cache action reports key already exists | Immutable entry | No overwrite needed; rotate intentionally |
| `--offline` fails after restore | Missing dependencies | Prefetch exact modules or resolve online |
| `--refresh-dependencies` still uses old JAR | Matching hash/metadata | Expected; does not force re-download |
| Build still slow on cache hit | Compile/test tasks run in fresh workspace | Separate Build Cache and Dependency Cache |
| Cache archive too large | Unsuitable transforms/outputs cached | Selective caching, cleanup/metrics |
| Gradle file lock errors in Docker | Shared writable dependency cache | Per-job writable home, RO snapshot |
| Different Java/Gradle cache incompatibility | Key does not separate platform/version | Partition by OS/arch/JDK/Wrapper |
| Private artifacts leaked via cache | Overly permissive scope | Tenant/trust isolation, cache content review |
| Secrets inside cache files | Cached entire User Home | Exclude `gradle.properties`/`init.d`/keys |
| Remote Build Cache poisoned | Weak untrusted push permissions | Read-only PRs, trusted writer identities |
| JUnit test fails despite cache restore hit | Separate build correctness issue | Inspect test reports, dependency graph |
| `UP-TO-DATE` yet cache action missed | Project outputs already present in workspace | Task snapshot is not User Home cache |
| Unexpected action provider defaults | `setup-gradle` v6 uses a different provider | Explicitly choose `cache-provider` |
| CI logs lack cache diagnostics | Cache action disabled/scope issue | Inspect action summary/permissions |

### 23.1. Procedure for Handling a Cache Miss

1. Did the action restore a cache? Exact/fallback/miss?
2. Does the job have permission to read that scope?
3. Does Gradle's `GRADLE_USER_HOME` match the restored path?
4. Does the archive contain `modules-2` and required Wrapper artifacts?
5. Did Maven/plugin repository identity change?
6. Was there a JDK/Gradle Wrapper upgrade/metadata TTL/lock update?
7. Are network downloads new artifacts or the same old artifacts?
8. Are Java/JUnit tests and outputs correct?
9. Do restore/upload times actually improve the build?
10. Is there security evidence to trust the cache writer?

**Do not blindly delete `~/.gradle`** on a shared runner upon a simple cache miss; doing so can wipe credentials and disrupt other jobs. Before intervening, identify the home owner and scope.

## 24. CI Verification Flow Across Trust Boundaries

~~~text
Trusted default branch push
         |
         v
Checkout + JDK/Wrapper validation
         |
         v
Restore trusted User Home cache
         |
         v
Gradle verify/dependency resolve/test
         |
         v
JUnit PASS + output integrity?
       /              \
     No               Yes
     |                 |
     v                 v
No cache seeding     Cleanup selected dirs
                       |
                       v
               Save trusted new entry

Untrusted PR/fork
         |
         v
No privileged secrets
         |
         v
Read-only restore where allowed
         |
         v
Run Gradle tests in isolated runner
         |
         v
Never write trusted cache
~~~

A cache service outage **should not** alter build output as long as trusted artifact repositories remain available. A cache miss is primarily a performance issue; always verify both timing and correctness.

### 24.1. Release Jobs May Need to Bypass Cache

If the provenance of cached bytes cannot be confirmed, a release/signing job should use trusted verified dependency sources and avoid restoring untrusted caches. Performance never takes priority over software supply-chain integrity.

## 25. Self-Check Exercises and Answers

**Q1.** Are `GRADLE_USER_HOME` and project `.gradle` the same?

**Answer:** No. User Home holds global caches/state, while project `.gradle` holds local task history and the build's Configuration Cache.

**Q2.** Why should you not cache the entire `~/.gradle`?

**Answer:** It can include credentials, init scripts, logs, locks, and non-portable data.

**Q3.** Does a cache key replace CI access scope?

**Answer:** No. Keys and branch/repository scope are two separate mechanisms; restore/save permissions are enforced by the CI platform.

**Q4.** Should a PR from a fork save a cache that a release job will restore?

**Answer:** No. Separate trust tiers, use read-only where appropriate, and do not grant secrets.

**Q5.** In GitHub Actions `setup-gradle@v6`, how does `cache-provider: basic` differ from `enhanced`?

**Answer:** Basic is an open-source cache provider built on GitHub Actions Cache; enhanced is a different provider with its own capabilities/availability/cost model.

**Q6.** When using `setup-gradle`, should `actions/setup-java cache: gradle` be enabled simultaneously?

**Answer:** No, avoid having two cache owners for the same User Home.

**Q7.** Does `cache-read-only: true` forbid restoring?

**Answer:** No; it forbids saving via that action, while restoring still depends on scope.

**Q8.** Why might a fork PR not cache Configuration Cache?

**Answer:** It is not supplied `GRADLE_ENCRYPTION_KEY`, so the action cannot save/restore encrypted entries like a trusted workflow.

**Q9.** Should the same writable `modules-2` cache be mounted into multiple Docker containers?

**Answer:** No. Use per-job writable homes and a trusted read-only dependency snapshot if needed.

**Q10.** Does `GRADLE_RO_DEP_CACHE` replace `GRADLE_USER_HOME`?

**Answer:** No; it is a secondary read-only dependency source.

**Q11.** Does `--refresh-dependencies` definitely re-download every JAR?

**Answer:** No; Gradle can reuse files if checksums/metadata show they have not changed.

**Q12.** Does a cache restore hit prove CI will run offline?

**Answer:** No; the cache may be missing a dependency or plugin artifact.

**Q13.** Is `compileJava` running again despite a User Home cache hit an error?

**Answer:** No. A fresh workspace may lack outputs and need to compile.

**Q14.** Does a read-only cache completely protect against cache poisoning?

**Answer:** No. It prevents the job from writing; if the source cache already contains malicious bytes, the job can still read them.

**Q15.** What file permissions are appropriate on POSIX?

**Answer:** `chmod 700` for User Home and `chmod 600` for `gradle.properties` if it contains secrets.

**Q16.** What does the Java 17 lab print?

**Answer:** Exactly `Xin chào từ Gradle CI!`.

**Q17.** When does `actions/cache/save@v4` run in the sample workflow?

**Answer:** Only when the event is a trusted `push` to `refs/heads/main`, per the step condition.

**Q18.** Why is GitLab `cache:policy: pull` suitable for PRs?

**Answer:** It only restores the cache and does not upload to the cache store.

**Q19.** If an archive contains private artifacts without tokens, is it safe to share publicly?

**Answer:** No. Artifact contents themselves can be sensitive assets.

**Q20.** Why should CI measure cache archive download time?

**Answer:** An overly large archive can take more time than downloading the needed dependencies.

**Q21.** What does a cache key containing the full commit SHA do to hit rate?

**Answer:** It easily misses on every commit unless a restore prefix fallback exists.

**Q22.** When should the cache schema prefix be rotated?

**Answer:** When upgrading Gradle/JDK, changing cache contents or trust policy, or handling a corruption/security incident.

## 26. Practical Implementation Checklist

1. Pin Gradle Wrapper/JDK and verify JAR/ZIP origins.
2. Identify the actual `GRADLE_USER_HOME` of the CI process.
3. Cache only necessary directories, starting with `modules-2` and Wrapper distributions.
4. Never cache User Home `gradle.properties`, `init.d`, signing keys, or daemon logs.
5. Choose exactly one cache owner per job.
6. On GitHub, prefer `setup-gradle` and pick the provider intentionally.
7. Partition OS/arch/JDK/Wrapper/dependency lock state in manual cache keys.
8. Never use restore fallbacks across platforms/trust tiers.
9. Have one or a few trusted writers; keep PRs read-only.
10. Never grant production secrets to untrusted Gradle builds.
11. Never run untrusted checkouts via privileged `pull_request_target`.
12. Separate private artifacts/secret scopes from public/fork access.
13. Provide an independent writable home per container/tenant.
14. If shared dependencies are needed, seed a trusted read-only snapshot.
15. Do not copy `*.lock` or `gc.properties` when distributing a dependency cache manually.
16. Use dependency locking/verification/HTTPS repositories per policy.
17. Do not cache project Configuration Cache as User Home by default.
18. Supply an encryption key via a secret store when caching Configuration Cache on CI.
19. Manage remote Build Cache read/write separately if used.
20. Inspect action logs and Gradle `--info` when needed.
21. Run Java/JUnit tests to verify correctness independently of cache hits.
22. Benchmark cold/warm under identical JDK/Wrapper/network conditions.
23. Clean up caches/measure quotas and rotate prefixes in a controlled way.
24. Treat caches as supply-chain inputs requiring trusted provenance.
25. Keep an uncached/verified build path for investigations and release audits.

## 27. Summary Diagram

~~~text
                  CI workflow
                      |
             Branch / event / actor
                      |
                Trust policy
                      |
                      v
             Cache key + scope
                      |
                 Read allowed?
                      |
                      v
             Restore trusted cache
                 modules-2
                 wrapper/dists
                      |
                      v
              Per-job writable
              GRADLE_USER_HOME
                      |
                      v
             Gradle Wrapper + JDK
                      |
                 Dependency cache
                      |
                      +----> Build Cache (task outputs, separate)
                      +----> Configuration Cache (task graph, separate)
                      +----> Up-to-date checks (project outputs)
                      |
                      v
             Java17/JUnit build tests
                      |
                      v
                Correct output?
                      |
                  Trusted main?
                   /          \
                 Yes           No
                  |             |
                  v             v
             Save selected     No trusted cache write
             cache safely

Key is not a permission.
Read-only does not replace checksum verification.
Cache hit does not replace test correctness.
~~~

## 28. Official Documentation

1. Gradle — Gradle-managed Directories and Caches: https://docs.gradle.org/current/userguide/directory_layout.html
2. Gradle — Dependency Caching: https://docs.gradle.org/current/userguide/dependency_caching.html
3. Gradle — Securing the Build Tool: https://docs.gradle.org/current/userguide/securing_build_tool.html
4. Gradle — Build Cache: https://docs.gradle.org/current/userguide/build_cache.html
5. Gradle — Build Cache Concepts: https://docs.gradle.org/current/userguide/build_cache_concepts.html
6. Gradle — Configuration Cache: https://docs.gradle.org/current/userguide/configuration_cache.html
7. Gradle — Configuration Cache Adoption and CI: https://docs.gradle.org/current/userguide/configuration_cache_adoption.html
8. Gradle — Gradle Wrapper: https://docs.gradle.org/current/userguide/gradle_wrapper.html
9. Gradle — Dependency Verification: https://docs.gradle.org/current/userguide/dependency_verification.html
10. Gradle — Dependency Locking: https://docs.gradle.org/current/userguide/dependency_locking.html
11. Gradle — Build Environment: https://docs.gradle.org/current/userguide/build_environment.html
12. Gradle GitHub Actions — README: https://github.com/actions/gradle-build-tools-actions
13. Gradle GitHub Actions — setup-gradle reference: https://github.com/actions/gradle-build-tools-actions/blob/main/docs/setup-gradle.md
14. Gradle setup-gradle action definition: https://github.com/gradle/actions/blob/main/setup-gradle/action.yml
15. GitHub Actions — Cache access and scope: https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching
16. GitHub Actions — Security hardening: https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions
17. GitHub Actions — Workflow syntax and permissions: https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax
18. GitLab CI — Caching: https://docs.gitlab.com/ci/caching/

**Versions and Scope:** `/current/` sources reflect current Gradle, not every legacy Gradle Wrapper. For example, the GitHub setup uses `gradle/actions/setup-gradle@v6` with `cache-provider: basic` per recent documentation; CI action versions and GitLab runner permissions may change. In real deployments, verify your active Gradle Wrapper/JDK and action/provider versions, and never copy a cache policy without verifying branch protection and access permissions.

**Conclusion:** A proper Gradle CI cache does more than just download less. It has **a sufficiently stable key, a scope aligned with the trust boundary, write permissions restricted to trusted jobs, a private User Home per worker, artifact verification, selective files, cleanup, and verified test results**. Speed only has value when it does not sacrifice reproducibility or supply-chain security.