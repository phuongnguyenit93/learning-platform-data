# Caching the Local Maven Repository with Proper Keys and Stale-Data Controls in IDE and CI

## 1. Why Caching Speeds Up Builds Yet Causes Hard-to-Debug Errors

When Maven runs, the build downloads numerous artifacts: direct dependencies, transitive dependencies, parent POMs, version-managing BOMs, Maven plugins, and plugin dependencies. A fresh CI runner would re-download all those files on every job without caching. Conversely, when IDE and CI rely on mismatched local repository data, symptoms are notoriously hard to trace:

- Same `pom.xml`, yet the IDE uses an older `SNAPSHOT` while CI pulls a newer one.
- Upgrading the JDK or Maven Wrapper while the pipeline still restores a download cache built in another environment.
- Cache restore succeeds, yet Maven fails to resolve an artifact due to cached metadata or a prior failed download marker.
- An internal module ran `mvn install` of a development build into the local repository; a later job accidentally picks up that local build instead of an artifact from a trusted source.
- A proxy/repository mirror changed, yet the cache was not partitioned by source configuration.
- A PR from an untrusted source modifies cache contents later read by a job with publish privileges.
- CI only checks for a "cache hit" and assumes the build is valid even if unit tests or dependency integrity checks never ran.

**The right goal:** caching **accelerates re-downloading** valid artifacts; it **does not replace** controlled dependency sources, Maven versioning, tests, checksums, CI permissions, or refresh workflows.

This lesson sits in the **IDE and CI** topic. It focuses on **local Maven repository caching with well-designed cache keys**, cache hit/miss conditions, distinguishing valid older data from corrupt stale data, targeted refreshes, and connecting IDEs with CI without breaking shared repositories.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish the Maven local repository, CI cache, `target` build output, and IDE indexes.
2. Understand how Maven stores JARs/POMs/plugins/metadata, and how `.lastUpdated` and `maven-metadata*.xml` affect behavior.
3. Design cache keys incorporating OS, architecture, dependency descriptors, Maven Wrapper, extensions, repository config, and JDK when needed.
4. Understand how restore-key/prefix fallbacks boost hit rates while increasing stale-data risk.
5. Use `actions/setup-java@v6` for Maven caching in GitHub Actions.
6. Configure GitLab CI caching with `cache:key:files`, `cache:paths`, and `cache:policy`.
7. Avoid caching secrets, credentialed `settings.xml`, temporary build outputs, or unverified release artifacts.
8. Distinguish fixed releases, mutable `SNAPSHOT`s, version ranges, parent BOMs, and plugin resolution.
9. Run `mvn -U`, isolated clean local repositories, or `dependency:purge-local-repository` appropriately.
10. Diagnose IntelliJ IDEA reimports/cache indexes without wiping all of `~/.m2/repository`.
11. Build a Java 17/JUnit 5 project with a real dependency to test caching, building, and exact stdout.
12. Measure cache quality via duration, cache size, source consistency, and test reliability—not hit rate alone.
13. Understand cache poisoning boundaries and read-only caches for low-trust flows.
14. Design refresh policies, isolation, and reproducibility audits fitting CI matrices.

Examples use Maven **3.9.x**, Java **17+**, Maven Compiler Plugin **3.14.1**, Surefire **3.5.4**, JAR Plugin **3.4.2**, Exec Plugin **3.6.4**, Dependency Plugin **3.10.0**, Commons Lang **3.17.0**, and JUnit Jupiter **5.11.4**. Versions are pinned for the demo; production environments must follow vetted patches and policies.

---

## 2. Distinguishing Four Storage Layers

| Layer | Typical location | Purpose | Include in dependency cache? |
| --- | --- | --- | --- |
| Maven local repository | `~/.m2/repository` | Resolved JARs/POMs/dependencies/plugins/metadata | **Yes**, with proper key and trust policy |
| Maven Wrapper distribution | `~/.m2/wrapper/dists` | Maven distributions downloaded by Wrapper | Can be cached **separately**, keyed on wrapper properties |
| Build output | `<project>/target` | Classes, test reports, temporary JARs, generated files | **Never mix** with dependency download cache |
| IDE caches/indexes | IDE data directories | Indexing, symbol completion, UI metadata | Not the Maven local repo; never wipe together |

### 2.1. Maven Local Repository

Maven stores artifacts resolved from external repositories, multi-module builds, and `mvn install` in the local repository.

By default, it lives at:

~~~text
~/.m2/repository
~~~

Example path for one dependency:

~~~text
~/.m2/repository/org/apache/commons/commons-lang3/3.17.0/
    commons-lang3-3.17.0.jar
    commons-lang3-3.17.0.pom
    _remote.repositories
~~~

Filenames here illustrate the typical layout; actual metadata/checksums/markers can vary by Maven Resolver version, repository policy, and download history.

**Do not confuse `~/.m2` with `~/.m2/repository`.** `~/.m2` can also contain `settings.xml` (credentials), `toolchains.xml`, or `wrapper/dists`. Caching all of `~/.m2` bundles files outside the dependency store into the CI archive and can leak secrets.

### 2.2. CI Cache

GitHub/GitLab CI archives a specified directory under a **cache key** and restores it in subsequent jobs when keys or restore prefixes match.

~~~text
Maven Central / private mirror
          |
          v
CI job A: download libraries into local repo
          |
          v
CI cache service: save repo snapshot under key
          |
          v
CI job B: restore cache snapshot
          |
          v
Maven reuses cache, still checks remote when needed
~~~

A CI cache is a **performance optimization snapshot**, not a provenance-verified release artifact or transactional database.

### 2.3. `target` Differs from Dependency Cache

`target/classes`, `target/*.jar`, and `target/surefire-reports` are outputs of one specific build. Mixing them into the dependency cache can preserve outputs from an earlier commit, JDK, or profile and accidentally yield a false green build.

Use **CI artifacts** to pass binaries/test reports between jobs when needed, with distinct identity and retention policies. Use **cache** to accelerate dependency downloads. Both GitHub and GitLab keep these two concepts separate.

### 2.4. IDE Caches Are Not Maven Caches

IDEs maintain indexes for auto-completion and import resolution. When IntelliJ IDEA shows "Cannot resolve symbol," causes may include:

- POM import hasn't been reloaded yet.
- The Maven local repository lacks or mismatches the artifact.
- The IDE Maven runner points to a different `settings.xml`/local repo than the terminal.
- The IDE is in offline mode.
- IDE indexes are stale.

**Invalidating IDE caches** does not delete the Maven local repository; likewise, deleting the Maven repository does not necessarily fix IDE indexing errors.

---

## 3. Cache Keys: Correctness Matters More Than Hit Rate

A well-designed cache key encodes **the conditions that can change what the local repository needs**.

Conceptual example:

~~~text
maven-deps-v3
  / linux
  / amd64
  / jdk17              (when per-JDK isolation is needed)
  / maven-wrapper-hash
  / pom-files-hash
  / extensions-hash
  / repository-config-revision
~~~

You do not need to stuff every field into one literal string manually; CI caching actions can construct keys automatically. What matters is **meaning and invalidation accuracy**.

### 3.1. Inputs to Consider

| Key dimension | Why it matters | How to handle |
| --- | --- | --- |
| OS/architecture | Some plugins/native artifacts are platform-specific | Split caches on multi-OS/arch |
| POM files | Dependencies/plugins/parents/BOM versions may change | Hash all relevant POMs |
| Maven Wrapper properties | Selected Maven distribution may change | Hash `.mvn/wrapper/maven-wrapper.properties` |
| Maven core extensions | Resolver/build extensions alter behavior | Hash `.mvn/extensions.xml` if present |
| Java toolchain | Compiler/JDK-specific artifacts installed into repo | Isolate by JDK if that risk exists |
| Mirror/repository config | Resolution source and trust boundary differ | Include non-sensitive config version/fingerprint |
| Cache schema version | Policy or cached file filtering changed | Bump prefix `v2`, `v3` |
| Branch/trust level | Untrusted PRs must not poison release caches | Isolate writes and use read-only restores |
| SNAPSHOT/update cadence | Unchanged key may accumulate stale snapshots | Set refresh TTL or cache rotation policy |

**Note:** pure Java JAR dependencies can generally be shared across JDKs, so splitting caches per JDK is not mandatory in every project. If the local repo stores **artifacts produced by `mvn install`** or toolchain/native dependencies vary, isolating by JDK/OS is safer.

### 3.2. Overly Coarse Cache Key

Example bad key:

~~~text
maven-cache
~~~

It never invalidates when the POM changes, mirrors switch, or repository policies update. Restoring an old cache might still succeed if Maven checks remotes, yet it introduces hard-to-analyze cases and risks reusing unwanted artifacts.

### 3.3. Overly Granular Cache Key

Example key using only the commit SHA:

~~~text
maven-cache-<commit-SHA>
~~~

Changing a single line of source code without changing dependencies rotates the key, causing constant cache misses and excessive re-downloads.

**Optimization:** decouple **dependency identity** from **source revision** where appropriate. Avoid using commit SHA as the sole key variable for dependency caches unless strict security isolation mandates it.

### 3.4. A Cache Key Is Not a Lockfile

Identical `pom.xml` hashes do not prove identical dependency bytes:

- The POM may reference mutable `SNAPSHOT`s.
- An imported BOM or external parent could change content at an untrusted source.
- A misconfigured repository mirror could serve a different artifact under the same GAV.
- Plugins may rely on unstable metadata/resolution.
- A local `mvn install` may have placed an artifact at the same coordinates.

A cache key **selects which cache archive to restore**; it does not cryptographically pin the full dependency graph or verify every artifact's checksum against a trusted authority.

---

## 4. Dependency Graphs and Cache Invalidation

Suppose a project declares:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.17.0</version>
</dependency>
~~~

When `3.17.0` changes to another version, the POM hash changes if the key hashes the POM. The CI cache misses on the new key and downloads the required artifacts.

However, if `pom.xml` stays unchanged while remote snapshot metadata or an external parent POM updates, **the key stays the same**. Maven Resolver's update policies govern when remote metadata is checked.

### 4.1. Multi-Module Maven

~~~text
my-parent/pom.xml
├── core/pom.xml
├── api/pom.xml
└── worker/pom.xml
~~~

If the key only hashes the root `pom.xml`, adding a dependency in `api/pom.xml` leaves the key unchanged. In a multi-module reactor, hash **all POMs participating in the build** or a full verifiable lock/fingerprint.

### 4.2. Imported Maven BOM

A project may import a BOM to manage versions:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>vn.example.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is an **illustrative snippet**, not a real published artifact. A published BOM at a fixed version string should never change bytes; for internal SNAPSHOT BOMs, contents can shift and cause stale caches even when the project POM does not change.

### 4.3. Profiles and Settings

A profile in `settings.xml` can add repositories or enable mirrors. Changing settings without changing the key can make Maven reuse a cache populated from a different source.

Never cache `settings.xml` containing secrets. Instead, **if repository configuration requires cache partitioning**, encode a **non-sensitive** version/fingerprint (such as environment label `"public-central"`/`"trusted-internal"`) into the key, or use separate runner namespaces.

---

## 5. Local Repository Contents Can Be "Stale" in Different Ways

Not every long-lived file is wrong. **Verified immutable releases** can be safely reused long-term. Distinguish these scenarios:

| Data type | Symptom | Delete immediately? |
| --- | --- | --- |
| Valid release JAR/POM, fixed version | Build still resolves cleanly | **No** |
| Newer `SNAPSHOT` not yet fetched | IDE/CI runs old code | Use `-U` or check `updatePolicy` |
| `*.lastUpdated` recording prior download failure | Maven skips retry per policy | Diagnose network/mirror error, targeted refresh |
| Stale `maven-metadata-*.xml` | Version/snapshot metadata out of date | Check repo, `updatePolicy`, refresh |
| Corrupt or truncated artifact | Checksum/unzip/classpath error | Purge **exact coordinates** and re-resolve |
| Old internal artifact from `mvn install` | Local artifact shadows newer build | Use clean repo/isolation and check origin |
| Credentials/mirror failure | 401/403/TLS/proxy | Fix config; **do not** wipe entire repo |
| Stale IDE Maven model | Red editor while CLI build passes | Reload Maven project/index in order |
| Compromised CI cache content | Potential cache poisoning | Isolate/drop cache per incident procedure |

### 5.1. `SNAPSHOT`s Can Change Under the Same Version

Maven's SNAPSHOT convention allows multiple builds to share one logical coordinate like:

~~~text
vn.example:shared-api:1.2.0-SNAPSHOT
~~~

Remote repositories maintain timestamped snapshot metadata. The local repository caches metadata and the artifact fetched at that time. A CI cache has no way to detect a newly published SNAPSHOT solely from a POM hash.

**Therefore:** if a project actively consumes updated SNAPSHOTs, ensure proper update policies/refresh flags or key rotation. For critical releases, prefer immutable versions with managed provenance.

### 5.2. Maven `updatePolicy`

Repository policies can specify:

~~~xml
<repositories>
    <repository>
        <id>trusted-snapshots</id>
        <url>https://repo.example.invalid/snapshots</url>
        <snapshots>
            <enabled>true</enabled>
            <updatePolicy>daily</updatePolicy>
        </snapshots>
        <releases>
            <enabled>false</enabled>
        </releases>
    </repository>
</repositories>
~~~

This is an **illustrative POM fragment**, not a runnable POM, and `example.invalid` serves no real downloads.

Maven supports these `updatePolicy` values:

- `always`: checks for updates every time resolution occurs per policy.
- `daily`: default; may not immediately fetch a newer snapshot published the same day.
- `interval:60`: e.g., waits 60 minutes between checks.
- `never`: never checks for updates after caching locally; risks long-lived stale data.

Do not flip every repository to `always` just to work around a single failure: it increases network traffic and will not fix credential or mirror issues.

### 5.3. Maven `-U`

~~~bash
mvn -U -B -ntp clean verify
~~~

`-U` / `--update-snapshots` forces Maven to check for **updated snapshots and missing releases** on remote repositories. It does **not**:

- wipe the local repository;
- force overwriting every immutable release artifact;
- prove a cache wasn't poisoned;
- fix 401/403/TLS/proxy errors;
- alter versions in the POM;
- auto-upgrade all plugins to newer versions.

If a fixed-version release dependency is corrupt, inspect the error and use a targeted purge or fresh repo as appropriate.

### 5.4. Negative Caching and `.lastUpdated`

After a failed download, Maven Resolver may leave a marker like:

~~~text
commons-lang3-3.17.0.jar.lastUpdated
~~~

Exact filenames/paths depend on the artifact and Maven Resolver version. The marker records the failed transfer and stops Maven from hammering the remote until the update policy expires.

If the download failed due to a temporary repository outage, once infrastructure recovers:

~~~bash
mvn -U -B -ntp verify
~~~

triggers a retry. If it still fails, inspect the Maven log for the **exact repository URL/id and HTTP/TLS error** rather than retrying blindly or wiping all of `~/.m2`.

---

## 6. The Maven Local Repository Is Not a Simple JAR Folder

Alongside `.jar`/`.pom` files, the repo stores resolution metadata:

~~~text
~/.m2/repository/com/example/internal-lib/1.0.0-SNAPSHOT/
    internal-lib-1.0.0-SNAPSHOT.pom
    internal-lib-1.0.0-SNAPSHOT.jar
    maven-metadata-*.xml
    _remote.repositories
    *.lastUpdated
~~~

This is a composite illustration; not all files coexist for every artifact.

### 6.1. `_remote.repositories`

Maven Resolver stores origin/repository ID metadata here. If you switch repository IDs, mirrors, or policies when an artifact was already downloaded from another origin, resolution may not behave as expected. Do not delete these markers blindly: inspect repository configurations and provenance first.

### 6.2. `maven-metadata-*.xml`

Metadata files record available versions and snapshot timestamps. When a TTL/update policy hasn't expired or a mirror serves stale metadata, IDE/CI may see older versions.

### 6.3. Same Version, Different Bytes via Local `install`

If a developer builds an internal module and runs:

~~~bash
mvn install
~~~

that module's artifact is written into the local repository under the project's GAV/version. If a CI cache preserves this directory and another job consumes that GAV, the build may resolve the artifact **from an earlier build** rather than what the current invocation built.

Watch out for this with `SNAPSHOT`s and split CI jobs. Use a full reactor + `-am` when appropriate, or fresh repositories, or artifact promotion with explicit versions/provenance. Never share a writable `~/.m2/repository` across multiple untrusted runners.

---

## 7. Runnable Java 17 Project Demonstrating Dependency Download and Reuse

Create three files:

~~~text
maven-cache-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/cache/App.java
    └── test/java/vn/example/cache/AppTest.java
~~~

The project uses Commons Lang as a compile dependency and JUnit Jupiter as a test dependency. On the first run, Maven resolves artifacts and plugins; subsequent runs reuse the local repository.

### 7.1. Complete POM

File `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>maven-cache-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.cache.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.10.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.6.4</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Why pin these versions?

- Compiler, Surefire, and JAR Plugin defaults vary across Maven/toolchain versions.
- Dependency Plugin will be used for diagnostics and targeted purging.
- Exec Plugin runs `main` on the Maven-managed dependency classpath.
- Commons Lang 3.17.0 exists on Maven Central and works in the example; this is a **learning fixture**, not advice to freeze on this version forever in production.
- The JUnit test dependency illustrates that caches store **both compile/runtime and test artifacts**.

### 7.2. Java Main Class

File `src/main/java/vn/example/cache/App.java`:

~~~java
package vn.example.cache;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static String message(String value) {
        return StringUtils.capitalize(StringUtils.trimToEmpty(value)) + " ready";
    }

    public static void main(String[] args) {
        System.out.println(message(" cache "));
    }
}
~~~

The class genuinely uses Commons Lang rather than declaring an unused dependency.

### 7.3. JUnit 5 Tests

File `src/test/java/vn/example/cache/AppTest.java`:

~~~java
package vn.example.cache;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void formatsCacheMessage() {
        assertEquals("Cache ready", App.message(" cache "));
    }

    @Test
    void formatsAnotherName() {
        assertEquals("Maven ready", App.message(" maven "));
    }
}
~~~

**Two tests** verify string formatting. They do not verify cache integrity, so CI must combine Maven dependency resolution with cache policies.

### 7.4. Building and Running the Application

~~~bash
mvn -version
java -version
mvn -B -ntp clean verify
~~~

When Maven 3.9.x/JDK 17+ and dependency repositories are reachable, expected outcome:

~~~text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

This is an **expected result**, not an actual log executed on the learner's machine.

Run main using Exec Plugin:

~~~bash
mvn -q -Dexec.mainClass=vn.example.cache.App exec:java
~~~

**Exact stdout of `App.main`:**

~~~text
Cache ready
~~~

This JAR is **not a fat JAR**. Running `java -jar target/maven-cache-demo-1.0.0.jar` without supplying Commons Lang on the runtime classpath may throw `NoClassDefFoundError`; use the Exec Plugin or a proper distribution/fat JAR. That is not a Maven cache bug.

---

## 8. Experiment: Same Build with an Isolated Repo vs. a Warm Repo

### 8.1. Using a Separate Repository Outside `target`

In the project root directory:

~~~bash
mvn -B -ntp "-Dmaven.repo.local=.m2-sandbox/repository" clean verify
~~~

Note `.m2-sandbox/repository` sits **outside `target`**, because `clean` deletes build output. Maven creates the necessary directories if write permissions allow.

The first run downloads numerous JARs, POMs, and plugins. On the next run:

~~~bash
mvn -B -ntp "-Dmaven.repo.local=.m2-sandbox/repository" clean verify
~~~

valid dependency artifacts are reused, reducing network transfers. Still, compilation and tests execute because you invoked `clean verify`. **A cache hit never means skipping tests.**

### 8.2. Running with Another Local Repo

~~~bash
mvn -B -ntp "-Dmaven.repo.local=.m2-fresh/repository" clean verify
~~~

Since `.m2-fresh/repository` is empty, Maven must resolve required artifacts into it. Compare download logs and durations between the two runs.

**You do not need to delete `~/.m2/repository`** to test a fresh cache. Create a separate repo inside the demo workspace and add both sandbox folders to `.gitignore` when committing real code.

### 8.3. Checking the Actual Repository Path

If Maven uses alternate settings or `-Dmaven.repo.local`, default `~/.m2/repository` may not be the active path. Diagnose with:

~~~bash
mvn help:effective-settings
mvn -version
~~~

Check `localRepository`, mirrors, and profiles. Never paste logs/settings containing credentials into chat tools or public CI artifacts.

### 8.4. Comparing Timings Without Inventing Numbers

Timings vary by network, disk, runner load, warm/cold state, and artifact count. This article does not claim "caching is always 60% faster." Measure on the same CI provider, machine class, and source/POM, separating cold vs. warm runs and including cache restore/save overhead.

---

## 9. GitHub Actions: `setup-java@v6` Is the Straightforward Path

Per current GitHub Actions documentation, `actions/setup-java@v6` includes `cache: maven` to cache Maven dependencies. The workflow example below runs in **GitHub Actions**, and is not a POM or terminal command:

File `.github/workflows/maven.yml`:

~~~yaml
name: Maven verify with dependency cache

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v7

      - name: Set up JDK and Maven cache
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
          cache-read-only: ${{ github.event_name == 'pull_request' }}

      - name: Print Maven environment
        run: mvn -version

      - name: Build and test
        run: mvn -B -ntp clean verify
~~~

This illustrative workflow assumes `pom.xml` sits at the repository root. On GitHub-hosted runners, `setup-java` installs/selects the JDK and configures caching; the Maven executable must already be present or installed separately. If the repo includes the Maven Wrapper, switch to `./mvnw -B -ntp clean verify` after ensuring the wrapper script has execute permissions.

### 9.1. What Does `setup-java` v6 Actually Cache?

v6 documentation distinguishes three cache layers:

1. **Dependency cache**: e.g., `~/.m2/repository`.
2. **Wrapper cache**: e.g., `~/.m2/wrapper/dists`, separate from the dependency cache.
3. **JDK cache**: downloaded JDK distributions, with their own identity.

With `cache: maven`, `setup-java` manages these according to configuration. Do not describe it as "everything zipped together including `settings.xml`"; that is not how the documented design works.

### 9.2. Default v6 Cache Key

The v6 dependency cache key incorporates **runner OS, architecture, package manager, and hashes of dependency-definition files**. For Maven, it hashes by default:

~~~text
**/pom.xml
**/.mvn/wrapper/maven-wrapper.properties
**/.mvn/extensions.xml
~~~

This triggers invalidation when POMs, the Maven Wrapper, or core extensions change. **The default dependency cache key is not keyed by JDK major version**; the JDK installation cache has its own identity. If you need to isolate `~/.m2/repository` because internal artifacts are built differently per JDK, use an advanced key/path/runner isolation strategy.

### 9.3. PR Read-Only Cache

The option:

~~~yaml
cache-read-only: ${{ github.event_name == 'pull_request' }}
~~~

when true on PRs, restores a cache **without saving modifications back after the job**. This reduces the chance of an arbitrary PR poisoning caches used by more trusted workflows and avoids polluting caches from short-lived branches.

Do not rely on this flag as your sole security control: GitHub cache scoping also depends on branch scopes, event restrictions, and permissions. When untrusted code executes, any restored cache remains **untrusted input**, especially when later jobs hold secrets or publish rights.

### 9.4. On Cache Miss

On the first run or after a key change, Maven downloads dependencies from configured repositories. CI must **build cleanly without a cache**; if a pipeline only passes on cache hit, it lacks reproducibility and must be investigated.

---

## 10. GitHub Actions: Monorepos and Path-Based Keys

If a repository has multiple Maven projects:

~~~text
services/api/pom.xml
services/worker/pom.xml
libraries/common/pom.xml
.mvn/wrapper/maven-wrapper.properties
.mvn/extensions.xml
~~~

You can override the hashed input files via:

~~~yaml
- name: Set up Java with explicit Maven cache inputs
  uses: actions/setup-java@v6
  with:
    distribution: temurin
    java-version: '17'
    cache: maven
    cache-dependency-path: |
      **/pom.xml
      **/.mvn/wrapper/maven-wrapper.properties
      **/.mvn/extensions.xml
~~~

This is a **step snippet**, not a full workflow. What matters is hashing the POMs of every participating module. If you only hash `services/api/pom.xml` while a parent or imported BOM changes, the cache key fails to reflect all inputs.

### 10.1. Changing `localRepository` Path Requires Changing `cache-path`

If Maven runs:

~~~bash
mvn "-Dmaven.repo.local=.m2-ci/repository" clean verify
~~~

while `setup-java` caches default `~/.m2/repository`, you restore to one location while Maven reads another. When using a custom path, synchronize `cache-path`—or better yet, stick to the default Maven local repository on GitHub-hosted runners to avoid mismatches.

Reference snippet:

~~~yaml
- uses: actions/setup-java@v6
  with:
    distribution: temurin
    java-version: '17'
    cache: maven
    cache-path: |
      .m2-ci/repository
      !.m2-ci/repository/**/*.lastUpdated

- run: mvn -B -ntp "-Dmaven.repo.local=.m2-ci/repository" clean verify
~~~

These are **two illustrative steps**, showing `.lastUpdated` exclusion when saving/restoring caches in `setup-java` v6. Since file-filtering behavior can vary across action versions and repo locations, verify against actual logs and v6 docs. Never assume a custom cache path syncs automatically with Maven's local repo.

### 10.2. When Partitioning by JDK Is Needed

In a JDK 17/21 CI matrix: pure downloaded JAR dependencies usually do not change per JDK, yet an internal library installed under the same coordinates by different JDK jobs can have different class bytes.

Options:

- Separate caches by JDK using a custom key when using a custom cache action.
- Forbid saving source-built artifacts into a dependency cache shared across JDKs.
- Use separate repositories per job/trust domain.
- Publish versioned internal release artifacts to a repository manager instead of "borrowing" caches across jobs.

Do not invent an unsupported cache-key property in `setup-java`: `cache-dependency-path` overrides **hashed input files**, not an arbitrary key string. When a fully custom key is required, use a dedicated cache action and manage paths and trust policies properly.

---

## 11. GitLab CI: `cache:key:files` + Project-Local Maven Repository

GitLab CI typically caches paths only within the project workspace. Thus, instead of default `~/.m2/repository`, specify:

~~~text
$CI_PROJECT_DIR/.m2/repository
~~~

Illustrative `.gitlab-ci.yml`:

~~~yaml
image: maven:3.9-eclipse-temurin-17

stages:
  - test

cache:
  key:
    prefix: "maven-jdk17-$CI_COMMIT_REF_SLUG"
    files:
      - pom.xml
  paths:
    - .m2/repository/
  policy: pull-push

verify:
  stage: test
  script:
    - mvn -version
    - mvn -B -ntp "-Dmaven.repo.local=$CI_PROJECT_DIR/.m2/repository" clean verify
~~~

Use an organization-vetted Maven/Java Docker image; for stronger reproducibility, pin the image digest instead of a mutable tag.

### 11.1. Explaining the Key

- `prefix` encodes the policy epoch/JDK and branch scope.
- `files: pom.xml` hashes the input file's contents.
- `paths` restricts caching to the project-local Maven repository.
- `policy: pull-push` enables both restore and upload.

**Demo limitation:** the key hashes only the root POM because this is a single-module project. For multi-module builds, include all POMs affecting the graph or use patterns/lock fingerprints supported by your GitLab CI version. Never treat a root POM hash as sufficient when child modules declare their own dependencies.

### 11.2. Pull-Only for Less-Trusted Jobs

GitLab supports cache policies:

~~~yaml
cache:
  policy: pull
~~~

Applied properly on a job/cache, this only downloads the cache without uploading back. You can use a **trusted seed job** to warm the cache while PR/test matrix jobs run **pull-only**. Never copy a shared writable cache across distinct trust domains.

### 11.3. Cache vs. Artifacts

GitLab distinguishes:

- **Cache:** dependencies/archives reusable across runs.
- **Artifacts:** binaries/test reports produced by the current job to keep or pass downstream.

Do not cache `target` together with `.m2/repository` just to save time; you risk picking up outputs from an earlier commit and obscuring test/release traceability.

---

## 12. Jenkins and Self-Hosted Runners

There is no single cache key syntax across all Jenkins setups. Jenkins supports workspace reuse, persistent volumes, managed dependency mirrors, and caching plugins.

Design principles:

1. Specify an explicit local repo path, preferring isolated workspaces/agents when jobs cross trust domains.
2. Never let concurrent Maven processes write into the same network-shared local repo without proper locking/isolation.
3. Partition keys or namespaces by OS/arch/inputs/runner identity when caching plugins support it.
4. Never cache credentials; CI secrets and Maven settings must be injected cleanly.
5. Separate mutable development `SNAPSHOT`s from immutable release dependencies if contamination is a risk.
6. Use a proxy/mirror repository manager to reduce network traffic across agents rather than a fragile shared writable `~/.m2`.

### 12.1. A Repository Manager Is Not a CI Cache

Nexus/Artifactory/internal mirrors control upstream downloads, permissions, checksums, retention, quarantine, and releases. A CI cache merely stores a local copy from a prior resolution.

Common architecture:

~~~text
Maven Central / internal upstream
          |
          v
Trusted repository manager
          |
          v
Runner Maven local repo
          |
          v
CI cache service (optional)
~~~

Never replace a policy-enforcing repository manager with an unmanaged cache directory when your product requires software supply-chain controls.

---

## 13. IDE: When Dependencies Seem "Stuck" on an Old Version

In IntelliJ IDEA, causes fall into two groups:

**Maven resolution:** local repo/settings/mirrors/SNAPSHOTs are wrong or stale.

**IDE model/index:** the POM changed, yet the IDE hasn't reloaded or indexes are inconsistent.

### 13.1. Lightweight Resolution Order First

1. Check which Maven distribution the IDE selected: bundled Maven, external Maven, or Wrapper.
2. Check Maven runner JDK, Maven settings file, and local repository path.
3. Check whether "Work offline" is enabled.
4. For SNAPSHOTs, check "Always update snapshots" or run Maven explicitly with `-U` when needed.
5. Reload/reimport the Maven project in the IDE.
6. Compare against a terminal running the **exact same Maven executable, settings, JDK, and local repository path**.
7. Only if the terminal build passes while the editor stays red, inspect IDE indexes/repair workflows.
8. Only when evidence shows a corrupt/stale local artifact, perform a targeted purge or test a fresh local repository.

IntelliJ provides `Maven | Repositories` to view/update indexed repositories, along with Maven options for "Work offline," "Always update snapshots," and "Local repository." Updating **IDE repository indexes** assists search/code completion; it does not automatically purge or re-download stale JARs.

### 13.2. Index Issues Differ from Maven Issues

If only symbol highlighting breaks, try reloading Maven Projects or IDE cache recovery per JetBrains documentation. The IDE's "Invalidate Caches" wipes **IDE indexing caches**, and is not a safe way to refresh the Maven dependency repository.

### 13.3. IDEA May Use a Different Repository Than the Terminal

For instance, the terminal may use:

~~~text
Maven CLI: -Dmaven.repo.local=/work/cache/m2
IDE: ~/.m2/repository
~~~

One side has the artifact while the other does not. Do not jump to blaming a broken CI cache. Inspect `help:effective-settings`/IDE Maven settings and compare actual paths.

### 13.4. IDE Does Not Verify All CI Conditions

Successful IDE dependency import does not prove:

- CI's JDK/Maven versions match.
- CI's mirror credentials work.
- The CI cache key covers all inputs.
- Unit tests pass on the CI runner.
- Artifacts weren't shadowed by a local `mvn install`.

CI must run independent builds and periodically verify against clean/fresh repositories.

---

## 14. Handling Stale Caches from Mildest to Strongest

Never start with:

~~~text
Delete all of ~/.m2/repository
~~~

That destroys thousands of valid artifacts, negates caching, wastes bandwidth, and can break concurrent jobs reading a shared local repo. If isolation is needed, point to a new repository instead of deleting a shared one.

### Level 1 — Inspect Input Configuration

~~~bash
mvn -version
mvn help:effective-pom
mvn help:effective-settings
mvn dependency:tree
~~~

Goal: verify Maven/JDK, POM/profiles, dependency versions, mirrors, repositories, and local repo path. Exercise caution before sharing `effective-settings` or debug logs, as they can expose sensitive configurations depending on plugins/options.

### Level 2 — Refresh Remote Metadata/Snapshots

~~~bash
mvn -U -B -ntp clean verify
~~~

Appropriate when a SNAPSHOT or missing release was negatively/positively cached by update policy. Will not fix wrong repository URLs or TLS errors.

### Level 3 — Purge the Specific Dependency

Apache Maven Dependency Plugin provides `purge-local-repository`. For the **demo project**, to remove only Commons Lang from the **current local repo**:

~~~bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.10.0:purge-local-repository \
  -DmanualInclude=org.apache.commons:commons-lang3 \
  -DreResolve=false
~~~

The command above is for Bash/Linux/macOS (using `\` line continuation). Single-line version for PowerShell/CMD:

~~~text
mvn org.apache.maven.plugins:maven-dependency-plugin:3.10.0:purge-local-repository -DmanualInclude=org.apache.commons:commons-lang3 -DreResolve=false
~~~

On the next build, Maven re-resolves the dependency as needed. **Note that purge modifies the local repository**: only run it when authorized after confirming the repo path and target coordinates, especially on shared CI runners. To test safely without touching your main repo, append `"-Dmaven.repo.local=.m2-sandbox/repository"`.

### Level 4 — Use a Clean, Fresh Repository

~~~bash
mvn -B -ntp "-Dmaven.repo.local=.m2-audit/repository" clean verify
~~~

Because the fresh repo lacks the demo's artifacts, Maven must resolve everything from configured sources. This **isolates cache-related bugs** without destroying the main repository.

### Level 5 — Invalidate the CI Key

Bump the key prefix/version or adjust hashed inputs after policy updates:

~~~text
maven-deps-v2-...
       |
       v
maven-deps-v3-...
~~~

Changing the key makes CI select/populate a new cache; it does not fix an upstream artifact published incorrectly. If a cache shows signs of tampering, handle it via CI platform eviction and incident procedures.

---

## 15. Understanding `dependency:purge-local-repository`

Maven Dependency Plugin's `purge-local-repository` is designed to **remove and optionally re-resolve** project artifacts.

Common options:

| Option | Meaning |
| --- | --- |
| `-DmanualInclude=groupId:artifactId` | Manually specifies artifact(s) to purge |
| `-Dinclude=groupId:artifactId` | Restricts to dependencies in the project tree |
| `-DreResolve=false` | Skips immediate re-resolution after purge |
| `-DactTransitively=false` | Limits scope to avoid traversing transitives where appropriate |
| `-DresolutionFuzziness=version` | Deletes at version level (default) |
| `-DresolutionFuzziness=artifactId` | Broader; can delete all versions of an artifact |
| `-DsnapshotsOnly=true` | Targets SNAPSHOTs only where applicable |

**Avoid careless use of `resolutionFuzziness=groupId`**; it can wipe vast numbers of dependencies under the same group. When only one JAR is suspected corrupt, `manualInclude` is much narrower.

### 15.1. Purging Does Not Fix Credentials or Remotes

If a build fails with 403, purging and retrying will still hit 403. If an upstream artifact's bytes changed unexpectedly, purging may download the replacement, yet that does not replace an integrity/provenance investigation.

### 15.2. Never Purge the Project Dependency Tree Mid-Lifecycle Arbitrarily

Maven docs warn that purging dependencies **in the middle of a running build** can break subsequent plugins needing the just-deleted artifacts. Run this goal as a standalone maintenance/diagnostic command rather than binding it into release pipeline phases without understanding the impact.

### 15.3. Plugin Artifacts Can Also Be Corrupt

`purge-local-repository` focuses on the project dependency graph by default. If the issue is a Maven plugin, imported POM, or parent POM, specify the relevant coordinates via `manualInclude` or test with a sandbox local repo; do not assume purging project dependencies resets all Maven plugin resolutions.

---

## 16. When Does Caching Become a Security Risk?

GitHub Docs warn that restored caches are **untrusted input** if lower-trust workflows can write to a cache later restored by a trusted workflow.

### 16.1. Cache Poisoning

A malicious flow can look like:

~~~text
Untrusted PR job
    |
    +-- writes/alters cached dependency file
    |
    v
Trusted release job restores from same cache scope
    |
    +-- Maven runs altered plugin/dependency
    |
    v
Risk of arbitrary code execution or tampered build provenance
~~~

Not every PR automatically gets write access to default-branch caches; CI providers enforce branch/event scopes and trust boundaries. Still, **never rely on key similarities/differences alone** as your entire security model.

### 16.2. Core Rules

- Never cache `settings.xml` or files containing passwords/tokens.
- Fork/untrusted PR triggers should use restore-only caches where possible.
- Never grant cache write access to low-trust workflows merely to boost hit rates.
- Never share writable caches between secret-bearing release jobs and untrusted PR jobs.
- Never use one global cache solely to "save bandwidth."
- Use a repository manager enforcing integrity/checksum policies and trusted artifact sources.
- On compromise, isolate/delete caches per CI incident procedures rather than just bumping keys.
- Never publish from builds whose inputs haven't crossed verified trust boundaries.

### 16.3. `checksumPolicy`

Maven supports `checksumPolicy` in repository settings/POMs with options such as `fail` and `warn`. Prefer strict failure where supported by your repository manager and artifact governance.

**Warning:** verifying checksums on new downloads **does not automatically detect** files tampered with inside a restored CI cache; an attacker able to write to the cache can alter what Maven treats as already locally resolved. Protect the cache channel and verify provenance/SHA digests from trusted sources rather than treating `checksumPolicy` as an access control.

### 16.4. Cache Retention and Eviction

CI systems enforce TTLs, quotas, and eviction policies. "Keep every cache forever" is not optimal. For releases, retain **build artifacts and provenance** per release retention policies; caches can be purged and rebuilt safely whenever remote repositories remain available.

---

## 17. Cache Warming and the Limits of `go-offline`

To warm a cache before a build matrix, Maven Dependency Plugin offers:

~~~bash
mvn dependency:go-offline
~~~

It attempts to resolve project dependencies, plugins, and related components. However, it **does not guarantee** that every artifact dynamically loaded by a custom plugin during integration testing or packaging is pre-fetched. Some plugins resolve additional artifacts based on lifecycle/context.

Therefore:

1. You can use `dependency:go-offline` to cut down repeat downloads.
2. You must still run full `mvn clean verify` in the verification job.
3. Never treat cache warming success as a quality gate.
4. If a job must run offline, test it genuinely with `mvn -o` once all needed dependencies are identified.
5. An offline build passing only proves the local repo held enough for that invocation—**not that dependencies are right, current, or secure**.

### 17.1. Trusted Cache Seeding Job

In GitHub Actions v6, a trusted push job can seed the cache while parallel matrix jobs read it read-only. This prevents dozens of parallel workers from racing to write the same key.

~~~text
Trusted seed:
    fetch + resolve expected dependencies
            |
            v
    save cache (trusted scope)
            |
            v
Consumer jobs:
    restore cache (read-only)
            |
            v
    build + unit tests + policy checks
~~~

If seed and consumer run on different branches/cache scopes, verify the CI platform permits cross-scope restoration; never assume they automatically share an archive.

---

## 18. Caching Strategies for CI Matrices

### 18.1. OS Matrix

When building across Windows, Linux, and macOS, include the OS in the key, as platform-specific dependencies/binaries differ. GitHub `setup-java` v6 automatically includes runner OS/arch in its dependency key.

### 18.2. JDK Matrix

When testing Java 17 and Java 21:

- Pure downloaded artifacts can be shared.
- Locally installed reactor JARs or annotation-processor/native outputs may differ.
- Runtime/test behavior must still be checked on each JDK.
- `setup-java` separates JDK installation caches by distribution/version.
- Dependency caches are **not split by Java major version by default**; split intentionally if needed.
- Never skip matrix verification just because of a cache hit.

### 18.3. Branch Matrix

Giving every PR a hyper-specific key reduces hit rates and duplicates archives. Letting every PR share one writable cache raises contamination/poisoning risks.

Common pattern: use the trusted default-branch cache as a **restore reference**, keep PRs read-only, and follow GitHub/GitLab branch isolation and trust policies. Never loosen CI token permissions just to raise cache hit rates.

### 18.4. Dynamic Inputs

If a project mixes fixed release dependencies with mutable internal `SNAPSHOT`s, consider:

- Disallowing mutable `SNAPSHOT`s in release builds.
- Partitioning cache namespaces by lifecycle/snapshot policy.
- Passing `-U` when pipelines must pick up fresh snapshots.
- Pinning artifact checksums/provenance in release verification.
- Using fresh repositories for release candidates to guarantee independence from developer/runner caches.

---

## 19. Observing Cache Quality Realistically

Evaluate a caching strategy across at least these axes:

| Metric | What to measure |
| --- | --- |
| Cache hit/miss | How often jobs restore the intended cache key |
| Restore/save duration | Does archive transfer take longer than direct downloads? |
| Cache size/quota | Is the archive bloated with redundant metadata or old artifacts? |
| Dependency network traffic | How much load is saved on Maven Central/mirrors? |
| Cold/warm build duration | Does total verify wall-clock time actually improve? |
| Freshness | Are snapshots/metadata updated per policy? |
| Correctness | Do tests, compilation, and quality gates pass on a cache miss? |
| Reproducibility | Does the build pass on a fresh local repository? |
| Security | Free of secrets, low-trust writers, and tampered artifacts? |
| Diagnostics | Can cache issues be distinguished easily from repository outages? |

Never quote numbers like "caching saves 80%" in documentation without measuring on real repos/workloads. CI caching can actually be **slower** when archives grow huge, upload/download takes long, or keys churn constantly.

### 19.1. Periodic Fresh-Build Checks

A warm-cache workflow can mask dependencies that exist only locally from `mvn install`. Scheduling periodic clean builds—or pre-release builds—on a fresh local repo catches hidden reliance on stale caches.

### 19.2. Treating a Cache Miss as Non-Fatal

A missing cache simply causes Maven to re-download dependencies; **theoretically**, the build still succeeds if repositories are reachable and artifacts remain at trusted sources. If a build only passes on cache hit, investigate removed upstream GAVs, broken credentials, unpinned plugins, or local-only artifacts.

---

## 20. Troubleshooting by Symptom

| Symptom | Likely cause | Action |
| --- | --- | --- |
| CI cache hit yet still downloads many deps | Key hit doesn't mean complete cache; new plugin added | Inspect download logs, cache paths, profiles |
| Cache hit yet `.m2` used by Maven is empty | `setup-java` `cache-path` differs from Maven local repo | Sync `-Dmaven.repo.local` with `cache-path` |
| POM changed yet cache key stayed identical | Hashed only root, missing child POMs/Wrapper | Expand dependency input globs |
| Cache miss on every commit | Key includes commit SHA or volatile variable | Hash dependency definition files instead |
| Cache hit from old mirror | Key lacks repository config identity | Partition cache by trusted mirror config |
| Stale `SNAPSHOT` | `updatePolicy`/metadata/long-lived cache | Check `-U`, snapshot policy, and source repo |
| "resolution will not be reattempted" error | Negative cache `.lastUpdated` | Fix remote error, then `-U` |
| 401/403 after cache miss | Private repo lacks credentials | Fix settings / CI secret injection |
| SSL handshake/truststore error | Proxy/TLS/JDK cert config | Fix truststore/network; never wipe entire repo |
| New class exists upstream, IDE doesn't see it | Different IDE model/SNAPSHOT/local repo | Reload Maven, compare settings, `-U` |
| IntelliJ red while CLI `verify` passes | Stale IDE index/model | Repair/reimport IDE; don't purge first |
| Checksum error or corrupt JAR | Corrupt cache/artifact | Targeted purge, fresh repo, integrity review |
| Old code version runs | `mvn install` placed internal SNAPSHOT | Isolate repo; full reactor build |
| `mvn -o` passes yet clean runner fails | Cache masked missing upstream dependency | Test fresh repo and check resolution origin |
| Release build passes only with cache | Relies on non-reproducible artifact | Fix repo/provenance; block release |
| GitHub PR could write trusted cache | Missing trust boundary | `cache-read-only`, permissions/scoping |
| GitLab jobs overwrite each other's cache | Shared `pull-push` key | Seed once, consumers `pull`-only |
| JDK matrix builds divergent classes | Locally installed artifact/JDK mismatch | Separate namespaces, don't cache build outputs |
| GitHub action picks unexpected key | Incomplete `cache-dependency-path` globs | Inspect logs and v6 config |
| Huge cache slows pipeline down | Heavy restore/save overhead | Measure and trim scope/retention |
| Deleting `target` didn't fix dependency | Same local repo holds old JAR | Use `-U` or targeted coordinate purge |
| Wiping IDE indexes still fails | Genuine Maven repo/settings issue | Compare `effective-settings` and `dependency:tree` |

### 20.1. Six-Step Investigation Process

1. Record the exact CI job/Maven command, JDK/Maven versions, and profiles.
2. Check Maven's actual local repo path alongside the restored cache path.
3. Inspect the chosen cache key, hit/miss, restore/save logs, and trust scope.
4. Inspect POM/effective POM, `dependency:tree`, mirrors, `updatePolicy`, and SNAPSHOT metadata.
5. Run `-U` or a targeted purge if evidence points to stale artifacts; for mirror/TLS errors, fix infrastructure.
6. Compare against a fresh-repo build and refine the cache key/policy deliberately; never wipe shared data blindly.

---

## 21. Practice Exercises

### Exercise A — Distinguishing Caches

What does Maven store in `~/.m2/repository`? Why shouldn't you cache all of `~/.m2`? How do IDE indexes differ from the local repository?

### Exercise B — Building the Demo

Create the three files from section 7, run `mvn -B -ntp clean verify` and `mvn -q -Dexec.mainClass=vn.example.cache.App exec:java`. Confirm **2 tests PASS** and `App.main` stdout is exactly `Cache ready`.

### Exercise C — Cold/Warm Repository

Use `.m2-sandbox/repository` for two consecutive builds and compare downloads and duration. Explain why the warm run still compiles and tests when using `clean verify`.

### Exercise D — Fresh Repo

Use `-Dmaven.repo.local=.m2-fresh/repository`. If the fresh repo fails while the warm repo passes, how do you investigate upstream credentials, missing artifacts, and local `mvn install`?

### Exercise E — Designing Keys

A monorepo has 12 child POMs, the Maven Wrapper, and `.mvn/extensions.xml`. If the key hashes only the root POM, will changing a child dependency invalidate it? Design the proper key.

### Exercise F — Java Matrix

Two jobs for Java 17 and Java 21 share a download cache. When is sharing safe, and when must they be separated? Should artifacts installed with `mvn install` at the same version cross between jobs?

### Exercise G — Stale Snapshot

A new `1.2.0-SNAPSHOT` of an internal library was published, yet the IDE doesn't see it. Distinguish IDE offline mode, Maven `updatePolicy`, and CI cache keys. When should you try `-U`?

### Exercise H — Negative Cache

A mirror temporarily returns 503 and Maven writes `*.lastUpdated`. Once the mirror recovers, what is the safe way to verify before deleting data?

### Exercise I — Targeted Purge

Only `org.apache.commons:commons-lang3` is suspected corrupt. Write a `dependency:purge-local-repository` command using `manualInclude` and `reResolve=false`; why not delete the entire user repository?

### Exercise J — GitHub Cache

Analyze `setup-java@v6`: what comprises the key, what does `cache-read-only` do, and how does it differ from `cache-dependency-path`? Why doesn't the latter directly set an arbitrary key?

### Exercise K — GitLab Cache

Explain `cache:key:files`, `cache:paths`, and `cache:policy`. Write a trusted seed job with policy `push` and consumer jobs with policy `pull` tailored to your team's infrastructure.

### Exercise L — Secrets

Someone proposes caching `~/.m2/settings.xml` so Maven keeps credentials upon restore. Why is that dangerous? Describe a safe way to inject secrets.

### Exercise M — GitHub Cache Poisoning

Why must PRs from forks not be allowed to write to a cache restored by a deploy-privileged release workflow? Beyond read-only, what additional policies are needed?

### Exercise N — Red in IDE, Green in CLI

The terminal uses a custom local repo while IDEA points to another. Verify and fix configuration before invalidating IDE indexes.

### Exercise O — Maven Wrapper

You update `.mvn/wrapper/maven-wrapper.properties` without touching `pom.xml`. If the key relies solely on POM hashes, what breaks? How does `setup-java` v6 handle this input by default?

### Exercise P — Cache Overhead

A 2 GB cache archive takes 80 seconds to restore/save while a cold Maven download takes 30 seconds. What should you measure and adjust before keeping that cache?

### Exercise Q — Checksums

A dependency inside a restored cache had its bytes altered. Why might `checksumPolicy=fail` on new remote downloads miss a file already altered in the cache? How should trust boundaries be combined?

### Exercise R — Release Gate

Design a pipeline verifying Maven/JDK, cache restore, `clean verify`, tests, dependency integrity, periodic fresh-repository checks, SBOM/provenance, and release publishing. Clarify why a cache miss **must not** fail quality checks unless the dependency source itself is unavailable.

---

## 22. End-of-Lesson Checklist

- [ ] Know the real Maven local repo path and never confuse it with IDE indexes/`target`.
- [ ] Cache primarily `~/.m2/repository` or the exact custom path Maven uses.
- [ ] Never cache `settings.xml` or credentials.
- [ ] Cache key includes OS/arch/POMs/Wrapper/extensions per policy.
- [ ] Multi-module keys do not omit child POMs.
- [ ] Isolate repo config/mirror trust domains.
- [ ] Separate by JDK when caches can hold source-built artifacts.
- [ ] Avoid commit SHA as the sole dependency cache key unless warranted.
- [ ] Recognize cache hits do not prove artifact integrity.
- [ ] Have policies for SNAPSHOTs, metadata, and `.lastUpdated` negative caches.
- [ ] Use `-U` purposefully; do not mistake it for a full repo clean.
- [ ] Use targeted purges when needed after verifying coordinates/paths.
- [ ] Use a fresh repo instead of wiping shared repositories during diagnosis.
- [ ] GitHub untrusted PR jobs use restore-only caches where appropriate.
- [ ] GitLab consumer jobs use `policy: pull` when they shouldn't write.
- [ ] Run full tests after restore; never skip quality gates.
- [ ] Never cache `target` alongside downloaded dependencies.
- [ ] Control cache rotation/retention and measure real speedup.
- [ ] When IDE and CLI diverge, compare settings/JDK/local repo first.
- [ ] Can rebuild cleanly from source on a cache miss against trusted repositories.
- [ ] Always link release artifacts/provenance back to the commit and build job.

**Conclusion:** good Maven caching is not simply preserving `~/.m2` indefinitely. It requires **keys reflecting dependency resolution inputs, safe sharing boundaries, and policies for refreshing stale data**. In the IDE, separate Maven resolution from index/model caches; in CI, cache `~/.m2/repository` selectively, keep build artifacts separate, forbid caching secrets, and enforce trust isolation across branches and runners. When suspecting stale SNAPSHOTs or negative caches, use `-U`, targeted purges, or isolated fresh local repos. **Building cleanly on a cache miss** is the standard proving a cache is an accelerator rather than a hidden project dependency.

## 23. Official References

- [Apache Maven Settings Reference](https://maven.apache.org/settings.html): `localRepository`, mirrors, repositories, `updatePolicy`, `checksumPolicy`.
- [Apache Maven POM Reference](https://maven.apache.org/pom.html): repository policies, plugin repositories, parent POM, dependencies.
- [Apache Maven CLI — Maven 3.9.x](https://maven.apache.org/ref/3.9.12/maven-embedder/cli.html): Maven flags, including update snapshots.
- [Apache Maven Dependency Plugin — purge-local-repository](https://maven.apache.org/plugins/maven-dependency-plugin/purge-local-repository-mojo.html): `manualInclude`, `reResolve`, `resolutionFuzziness`.
- [Apache Maven Dependency Plugin — Purging Project Dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/examples/purging-local-repository.html): deletion scope and warnings.
- [Apache Maven Dependency Plugin — go-offline](https://maven.apache.org/plugins/maven-dependency-plugin/go-offline-mojo.html): cache warming.
- [GitHub Actions — setup-java v6](https://github.com/actions/setup-java): Maven cache default keys, `cache-dependency-path`, `cache-path`, `cache-read-only`.
- [GitHub Actions — setup-java Advanced Usage](https://github.com/actions/setup-java/blob/main/docs/advanced-usage.md): Maven wrapper cache, plugin dependency caching.
- [GitHub Docs — Dependency Caching](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching): cache scope, cache poisoning, and secrets.
- [GitHub Docs — Caching Concept](https://docs.github.com/en/actions/concepts/workflows-and-actions/dependency-caching): caches versus artifacts.
- [GitLab Docs — Caching in CI/CD](https://docs.gitlab.com/ci/caching/): cache lifecycle and differences from artifacts.
- [GitLab CI/CD YAML — cache:key:files and cache:policy](https://docs.gitlab.com/ci/yaml/): content-hash keys and pull/push.
- [IntelliJ IDEA — Maven Settings](https://www.jetbrains.com/help/idea/maven.html): local repo, offline, update snapshots.
- [IntelliJ IDEA — Maven Repositories](https://www.jetbrains.com/help/idea/maven-repositories.html): repository indexes.
- [IntelliJ IDEA — Repair IDE](https://www.jetbrains.com/help/idea/repair-ide.html): re-sync and index recovery.
- [Maven Central — Commons Lang 3.17.0](https://central.sonatype.com/artifact/org.apache.commons/commons-lang3/3.17.0): artifact for the runnable example.
