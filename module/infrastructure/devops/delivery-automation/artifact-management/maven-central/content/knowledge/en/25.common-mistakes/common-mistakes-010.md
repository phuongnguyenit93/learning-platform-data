# Verifying with Local Caches and Missing Real-User Errors

A JVM library can build and run successfully on a maintainer's machine yet still fail when real users add the dependency from Maven Central. A common cause is that verification inadvertently used old artifacts in the Maven local repository, Gradle dependency cache, **mavenLocal()**, build cache, or a module in the same workspace. These sources can mask missing files, wrong POMs, missing transitive dependencies, wrong classifiers, incomplete metadata, or artifacts not actually distributed to the public repository.

A successful build in the workspace only proves the current source can be built in that environment. It does not prove an independent consumer can resolve the exact GAV, download all files, pick the right variant, compile, and run an application using the published metadata.

This lesson belongs to the **Common Mistakes** chapter of the Maven Central artifact management module. The module teaches the workflow for consuming and publishing JVM libraries to Maven Central: GAV identification, namespace verification, POM preparation, artifact signing, and release verification, alongside hands-on Maven, Gradle, and CI/CD integration to distribute libraries with clear provenance.

After this lesson, you will be able to:

- Identify types of caches and local artifact sources that can skew test results.
- Distinguish the Maven local repository, **mavenLocal()**, Gradle dependency cache, and Gradle build cache.
- Create a clean consumer environment with Maven and Gradle.
- Inspect the POM, Gradle Module Metadata, dependency graph, classifiers, and variants.
- Verify artifacts directly from Maven Central after a deployment is published.
- Design CI smoke tests that reproduce real consumer usage conditions.

## 1. Why testing on a maintainer's machine can be misleading

Suppose the team just released **com.acme.platform:date-utils-core:1.2.0**. On the maintainer's machine, another project previously built with these coordinates. The old JAR and old POM still sit in the cache. When running a build, Maven or Gradle may use those already-present files without downloading the newly published copy.

The result can be:

- Local builds PASS even though the new bundle lacks a sources JAR or has a broken POM.
- Consumers compile thanks to dependencies already present in cache, even though the new POM fails to declare transitive dependencies.
- Gradle selects cached metadata/variants from a previous publish.
- **mavenLocal()** supplies a JAR installed via **mvn install**, while Central lacks the artifact or has different contents.
- Offline mode makes a build succeed using previously downloaded files even though the public repository is unreachable.
- Build cache reuses old task outputs, causing the team not to actually re-run the artifact packaging step.

A valid test must start from an independent consumer using the exact GAV and downloading artifacts from the repository real users will use. That environment must eliminate local sources that could substitute for public artifacts.

## 2. Distinguishing types of caches and artifact sources

Not all caches store the same type of data. Clearing the wrong cache or clearing only one cache may not solve the problem.

| Component | Typical location | Data | What errors can it hide? |
|---|---|---|---|
Maven local repository | **$HOME/.m2/repository** | Downloaded or installed JARs, POMs, metadata, and plugins/dependencies | Uses old artifacts; misses missing files or broken POMs on Central |
Maven **mavenLocal()** in Gradle | Usually points to Maven local repository | Artifacts installed via **mvn install** or published locally | Gradle resolves from maintainer's machine instead of public repository |
Gradle dependency cache | **GRADLE_USER_HOME/caches** | Artifacts, module metadata, and resolution results | Uses cached metadata/artifacts; skips re-checking remote state in some resolutions |
Gradle build cache | Local or remote build cache | Cached task outputs | Packaging/verification tasks may not re-run if outputs are reused |
Gradle project cache | Project **.gradle** directory | Per-project build state and data | May retain old config/task state; not a substitute for repository metadata |
Maven reactor | Multi-module workspace | Outputs of modules in the same build | Consumer module resolves sibling module without needing published artifacts |
Parent POM via **relativePath** | File in workspace | Local parent POM | Build does not verify parent POM was published and resolves from repository |
Repository manager/proxy | Nexus, Artifactory, or internal proxy | Cached artifacts/metadata from upstream | Company consumers receive cached data on a different schedule or policy than direct Central |

### Maven local repository

Maven defaults to using a local repository at **$HOME/.m2/repository** (unless **settings.xml** changes the location). When running:

```sh
mvn install
```

Maven installs the newly built artifact into the local repository. Another project can resolve that GAV without the artifact existing on Maven Central.

Only **mvn deploy** sends artifacts to the remote deployment repository per distribution management/plugin configuration. Therefore, a successful **mvn install** does not prove remote deploy or Central publishing succeeded.

### mavenLocal() in Gradle

**mavenLocal()** is a Gradle repository used to read artifacts from the Maven local repository. If declared before Maven Central:

```kotlin
repositories {
    mavenLocal()
    mavenCentral()
}
```

Gradle can resolve modules from the local Maven repository. When verifying public releases, do not include **mavenLocal()** in the consumer test's repository list.

### Gradle dependency cache and build cache

Gradle dependency cache stores resolved artifacts/module metadata. Gradle build cache stores reusable task outputs. The two caches serve different purposes:

- **--refresh-dependencies** tells Gradle to re-verify declared dependencies with repositories; it does not mean wiping all caches or re-downloading every byte regardless of checksums.
- **--offline** only permits using cached data; it does not verify that repositories can serve new artifacts.
- **--no-build-cache** disables using the build cache for that run.
- **--rerun-tasks** forces tasks to re-run instead of using up-to-date state.

A clean consumer test should use a fresh **GRADLE_USER_HOME** and an independent project directory. When packaging tasks need verification, combine **--no-build-cache** and **--rerun-tasks**.

## 3. Errors masked by caches

| Actual error | Why local test still PASSES | How to detect |
|---|---|---|
POM missing dependency | Dependency already exists in **$HOME/.m2** or Gradle cache | Resolve in a fresh local repository/cache and check dependency tree |
Published JAR missing class/resource | Local consumer is using an old previously installed JAR | Download artifact directly, compare SHA-256, and inspect JAR contents |
Sources/Javadoc JAR not uploaded | IDE still has sources/Javadoc from a previous version or cache | Use a clean cache and check classifier URLs directly |
Wrong groupId/artifactId/version | Workspace reactor or **mavenLocal()** supplies different coordinates | Create a separate consumer project declaring only the published GAV |
POM has wrong dependency scope | Old local dependency graph remains cached | Inspect POM downloaded from Central and dependency tree |
Wrong Gradle Module Metadata | Gradle cache holds old metadata | Use a fresh **GRADLE_USER_HOME**, inspect **.module** file and outgoing variants |
Artifact not yet synced by Central | Maintainer's machine still has local artifact | Bounded polling of public repository and test from an independent environment |
Repository only works via internal mirror | Maintainer has mirror/cache while external consumers do not | Test with public Central config and with customer repository manager |
Build output not regenerated | Gradle build cache or up-to-date tasks | Disable build cache, rerun tasks, and inspect new bundle |
Stale SNAPSHOT metadata | Maven/Gradle cache holds timestamped snapshot mapping | Refresh metadata or use a new environment; inspect remote snapshot metadata |

## 4. Designing a clean consumer test

The consumer test should live outside the library's repository/modules. It only knows the dependency by Maven coordinates, without referencing **target/**, **build/**, project dependencies, **mavenLocal()**, or manually copied JAR files.

A good consumer test has these characteristics:

1. Independent project directory, outside the library's multi-module reactor.
2. Declares only the GAV of the published release.
3. Repositories configured like real users.
4. Freshly created Maven local repository or Gradle user home.
5. Does not run offline.
6. Contains code that actually calls the library's public API.
7. Tests both compile-time and runtime.
8. Has at least one transitive dependency that must be resolved.
9. Repeatable in CI or a clean container.

Example coordinates:

```text
com.acme.platform:date-utils-core:1.2.0
```

These are illustrative coordinates. Replace with the project's published GAV.

## 5. Verifying with Maven using a fresh local repository

### Creating a separate consumer project

Example structure:

```text
consumer-maven-check/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── Consumer.java
```

The POM declares only the published dependency:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo.consumer</groupId>
    <artifactId>consumer-maven-check</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>date-utils-core</artifactId>
            <version>1.2.0</version>
        </dependency>
    </dependencies>
</project>
```

Consumer code calling a real public API:

```java
package demo;

import com.acme.date.DateRange;

public class Consumer {
    public static void main(String[] args) {
        DateRange range = DateRange.lastDays(7);
        System.out.println(range.start());
    }
}
```

**DateRange** and the methods above are examples; replace them with the library's actual API. A test that merely declares a dependency without importing/calling classes can miss missing-class or API-incompatibility errors.

### Specifying a separate Maven local repository

On Bash:

```sh
mkdir -p .verification
mvn --batch-mode \
  -U \
  -Dmaven.repo.local="$PWD/.verification/m2" \
  clean verify
```

On PowerShell:

```powershell
New-Item -ItemType Directory -Force .verification | Out-Null
$m2 = Join-Path $PWD ".verification/m2"
mvn --batch-mode -U "-Dmaven.repo.local=$m2" clean verify
```

The **.verification/m2** directory is a fresh local repository dedicated to the test. Maven will download required plugins and dependencies from configured repositories; the first run may be slower because the cache is empty.

**-U** forces Maven to check for missing releases and updated snapshots per Maven semantics. The key point is that a fresh **maven.repo.local** prevents resolution from using old artifacts in **$HOME/.m2/repository**.

### Inspecting the dependency tree and resolved POM

```sh
mvn --batch-mode \
  -Dmaven.repo.local="$PWD/.verification/m2" \
  dependency:tree
```

Check:

- Main dependency has the right GAV/version.
- Transitive dependencies appear.
- No unexpected dependencies exist.
- `compile`/`runtime` scopes match the library's API.
- No version conflicts or exclusions drop required dependencies.

You can inspect the actual POM downloaded into the fresh local repository. That is the POM received by consumers from the repository, not the source POM in the publisher's workspace.

### Checking settings and mirrors

Maven can use **settings.xml** to configure mirrors, proxies, servers, and local repositories. Enterprise consumers may be forced through Nexus/Artifactory; mirrors should not be arbitrarily removed from production environments.

To distinguish artifact errors from mirror errors:

1. Check effective settings in a protected environment without sharing credentials.
2. Record mirror URLs and repository policies.
3. Test in a clean environment with default public Central config if network policy allows.
4. Retest through the repository manager real consumers use.
5. Compare POM/JAR and checksums from both paths.

If direct Central succeeds while the internal mirror fails, the issue may lie in the repository manager's cache, routing, or policy. If both receive the same artifact yet consumer compilation fails, inspect the API and metadata.

## 6. Verifying with Gradle using a fresh GRADLE_USER_HOME

### Creating an independent consumer

Example **build.gradle.kts**:

```kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.acme.platform:date-utils-core:1.2.0")
}

application {
    mainClass.set("demo.Consumer")
}
```

Example **settings.gradle.kts**:

```kotlin
rootProject.name = "consumer-gradle-check"
```

Place consumer code in **src/main/java/demo/Consumer.java** and call the library's real public API. Do not add **mavenLocal()** or project dependencies to this test.

### Using a fresh Gradle user home

On Bash:

```sh
mkdir -p .verification/gradle-home
GRADLE_USER_HOME="$PWD/.verification/gradle-home" \
  ./gradlew --no-daemon \
  --refresh-dependencies \
  --no-build-cache \
  --rerun-tasks \
  clean run
```

On PowerShell:

```powershell
$env:GRADLE_USER_HOME = Join-Path $PWD ".verification/gradle-home"
.\gradlew --no-daemon --refresh-dependencies --no-build-cache --rerun-tasks clean run
```

The Gradle Wrapper may need to download the distribution on the first run. A fresh **GRADLE_USER_HOME** isolates the dependency cache and Gradle user state from the maintainer's environment. **--no-build-cache** and **--rerun-tasks** ensure this run actually executes the tasks under test.

### Inspecting dependencies and variants

```sh
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --dependency date-utils-core \
  --configuration runtimeClasspath
```

For the library publisher project, you can use:

```sh
./gradlew outgoingVariants
```

Check:

- Gradle resolves the exact version and repository.
- Runtime dependencies are complete.
- API dependencies are properly exported.
- Attributes/variants fit the consumer (e.g., JVM version, usage, category).
- No dependency substitution or resolution rules in the test environment replace public coordinates with another project/module.

## 7. POM and Gradle Module Metadata can yield different results

Maven consumers primarily read the POM. Gradle can read Gradle Module Metadata (**.module**) if the repository provides it and the POM links to that metadata. The two files can describe dependencies, variants, and capabilities at different levels of detail.

Therefore:

- A passing Maven consumer does not guarantee Gradle picks the right variant.
- A passing Gradle consumer does not guarantee the Maven POM has complete dependencies/scopes.
- An old Gradle cache may retain previously resolved module metadata.
- A wrong or missing **.module** file can cause errors that only appear in Gradle.
- The POM may be right while Gradle metadata generated from the publication/component is wrong.

### Inspecting published files

For GAV **com.acme.platform:date-utils-core:1.2.0**, the corresponding repository path is:

```text
https://repo.maven.apache.org/maven2/com/acme/platform/date-utils-core/1.2.0/
    date-utils-core-1.2.0.pom
    date-utils-core-1.2.0.jar
    date-utils-core-1.2.0.module
    date-utils-core-1.2.0-sources.jar
    date-utils-core-1.2.0-javadoc.jar
```

The **.module** file only exists if the publisher publishes Gradle Module Metadata. Actual files depend on publishing configuration; do not conclude a missing **.module** is an error if the project only commits to a Maven POM and the publication does not publish Gradle metadata.

Download the POM and **.module** from Central to inspect actual contents. Compare them with the files generated in build output before publishing. If they differ, check the publishing plugin, metadata rewrites, repository manager, and when artifacts were cached.

## 8. SNAPSHOTs, changing modules, and stale metadata

Fixed releases like **1.2.0** are expected to be immutable. SNAPSHOTs can point to new timestamped artifacts per repository metadata. This is an intentional caching case, yet it easily causes two environments to resolve different contents.

### Maven SNAPSHOT

Maven has update policies for repository metadata and snapshots. **-U** requests update checks; **-o** runs offline and may use stale data. For release consumer verification, prefer a fixed published release version rather than relying on SNAPSHOTs.

### Gradle changing modules

Gradle caches metadata and artifacts of changing modules per cache expiry. Dependencies declared as changing or SNAPSHOT may not be checked remotely on every build. **--refresh-dependencies** requests re-checking; a fresh **GRADLE_USER_HOME** eliminates old cache history.

Do not use SNAPSHOTs as final proof of release quality. Publish a fixed version, then test the exact GAV/version consumers will declare.

## 9. Verifying artifacts directly from Maven Central

After the Central Portal reports the deployment **PUBLISHED**, consumers still need to resolve the artifact from the public repository. Portal status and file download availability via CDN/repository are two separate steps that need separate checks.

Maven Central path for GAV:

```text
https://repo.maven.apache.org/maven2/com/acme/platform/date-utils-core/1.2.0/
```

Replace `groupId`/`artifactId`/`version` with actual coordinates. Check:

- POM and main JAR.
- Sources/Javadoc if the publication commits to providing them.
- Gradle Module Metadata if published.
- Checksums and signatures per the bundle.

Example downloading and verifying SHA-256:

```sh
curl --fail --location --output date-utils-core-1.2.0.jar \
  https://repo.maven.apache.org/maven2/com/acme/platform/date-utils-core/1.2.0/date-utils-core-1.2.0.jar

sha256sum date-utils-core-1.2.0.jar
```

Compare the hash against the manifest/bundle recorded in release evidence. Do not take a hash from the exact same response to self-attest integrity; compare against the digest locked and saved from a trusted build/publish.

### Handling propagation delay

After the Portal transitions to **PUBLISHED**, there may be a brief delay before every distribution path or upstream cache sees the artifact. If a request returns **404** right after publishing:

1. Confirm the deployment is genuinely in the **PUBLISHED** state.
2. Check the URL against the exact `groupId` path and version.
3. Retry with bounded backoff, recording timestamps and responses.
4. Test from an independent network or runner if possible.
5. If it still does not appear after a reasonable time, save the deployment ID and request details to ask Central Support.

Do not run infinite retry loops and do not republish the same GAV to fix propagation delays.

## 10. Configurations that can make tests differ from real users

Even a clean consumer test can be misleading if repositories/configurations differ from the user's environment.

### Repository order and mirrors

- Gradle repository lists may include **mavenLocal()**, internal repositories, or plugin repositories before Central.
- Maven **settings.xml** may use a mirror **mirrorOf=*** redirecting all requests to a repository manager.
- Repository managers may cache negative lookups or stale metadata.
- Proxies/firewalls may block requests to Central or alter the TLS/certificate chain.

Record the final repository URL the tool actually calls. Do not only look at **repositories { mavenCentral() }** in the build script if init scripts or enterprise settings add other repositories.

### Dependency substitution and resolution rules

Gradle init scripts or build logic may substitute module dependencies with project/local modules. Maven may use reactors, profiles, or dependency management differing from consumers. Inspect the effective configuration and dependency graph of the test environment.

### Lockfiles and dependency verification

Gradle dependency locks and verification metadata are part of the consumer build contract. If a release somehow changes content yet a fixed version was cached/locked with an old checksum, the consumer may reject it. This is not a reason to delete verification; verify whether the new release has the right approved version and checksum.

Maven can also be affected by dependency management in the consumer's parent POM or BOM. Test with a minimal consumer first, then test in a realistic enterprise configuration.

### JDK and runtime environment

Consumers may use a different JDK than maintainers. Check:

- Bytecode target (**--release**/toolchain).
- JDK APIs called by the library.
- Runtime dependencies and native resources.
- Operating system/architecture if the artifact contains native components.
- Encoding, timezone, or file path assumptions.

A clean cache does not replace a JDK/OS compatibility matrix. An artifact that resolves can still fail to run in the consumer's environment.

## 11. Building a verification matrix for releases

You do not need to run every combination on every commit. For a release, at minimum include the following dimensions:

| Verification dimension | Minimum case | Purpose |
|---|---|---|
Producer build | Clean Maven or Gradle build | Produces accurate artifacts and metadata |
Maven consumer | Fresh local repo, resolve from Central | Verifies POM and Maven dependency graph |
Gradle consumer | Fresh Gradle user home, no **mavenLocal()** | Verifies Gradle metadata/variants |
JDK | Lowest supported JDK and current JDK | Verifies bytecode/runtime compatibility |
Repository path | Direct Central and repository manager if customers use one | Distinguishes artifact issues from proxy/mirror issues |
Artifact integrity | SHA-256, signatures, file inventory | Ensures downloaded files match the released bundle |
Runtime smoke test | Calls real API from separate project | Catches missing classes/resources or dependencies |

### Example CI release gate

```yaml
jobs:
  producer:
    steps:
      - run: ./mvnw --batch-mode clean verify
      - run: ./ci/create-release-bundle.sh

  consumer-maven:
    steps:
      - run: ./mvnw --batch-mode -Dmaven.repo.local=.verification/m2 clean verify

  consumer-gradle:
    steps:
      - run: ./gradlew --no-daemon --refresh-dependencies --no-build-cache --rerun-tasks clean test
```

This is an illustrative structure. Consumer jobs must run in independent projects, declare the published GAV, and receive repositories/credentials matching the test environment. If consumer tests run before artifacts are public, publish to a compatible staging repository or use a separate release candidate step; do not replace post-release public Central verification.

### Keeping release evidence

Store alongside the release:

- Commit/tag and toolchain versions.
- Published GAV, POM, and Gradle Module Metadata.
- File inventory and SHA-256 of each file.
- Deployment ID and Portal status.
- Maven consumer test and Gradle consumer test results.
- JDK/OS used in testing.
- Signature verification results.

This evidence helps distinguish artifact errors, repository manager errors, and consumer environment errors when post-release reports arrive.

## 12. Common mistakes and fixes

| Mistake | Consequence | Fix |
|---|---|---|
Running only **mvn install** and concluding publishing succeeded | Consumer resolves from **$HOME/.m2** | Use a fresh local repo and GAV from Central |
Keeping **mavenLocal()** in consumer tests | Gradle pulls local artifacts instead of Central | Remove **mavenLocal()** from release verification |
Running Gradle **--offline** to confirm release | Build only proves cache has data | Run online with a fresh **GRADLE_USER_HOME** |
Using only **--refresh-dependencies** while keeping old cache | Some cached data remains and results are not fully isolated | Use a fresh user home for independent testing |
Not disabling build cache when verifying packaging | Old task outputs are reused | **--no-build-cache --rerun-tasks** |
Testing inside a multi-module reactor | Sibling modules resolve from workspace | Create a consumer project outside the reactor |
Testing only Maven | Gradle metadata/variants may be wrong | Add a Gradle consumer |
Testing only Gradle | Maven POM may lack dependencies/scopes | Add a Maven consumer |
Using SNAPSHOTs to verify releases | Mutable metadata and caching skew results | Test a fixed release version |
Not downloading files from Central after **PUBLISHED** | Misses URL, propagation, or missing-file errors | Download directly and compare hashes |
Testing only via internal mirror | External consumers may fail to resolve | Test Central directly when network policy permits |
Deleting all caches on developer's machine | Loses data and slows work without creating an isolated consumer | Use a new cache directory isolated per test |

## 13. Pre-release announcement checklist

### Producer

- [ ] Built from the locked commit/tag.
- [ ] Not using stale outputs from build cache when verifying packages.
- [ ] GAV, POM, and dependency metadata are accurate.
- [ ] Sources/Javadoc and signatures are in the bundle as required.
- [ ] File inventory and digests saved.

### Maven consumer

- [ ] Consumer project is outside the publisher's reactor.
- [ ] Not resolving from previously **mvn install**ed artifacts.
- [ ] Fresh local repository specified via **maven.repo.local**.
- [ ] Not running offline.
- [ ] Compile and runtime smoke tests call real APIs.
- [ ] Dependency tree shows accurate transitive dependencies.

### Gradle consumer

- [ ] **mavenLocal()** not declared.
- [ ] Fresh **GRADLE_USER_HOME** used.
- [ ] Running online with **--refresh-dependencies**.
- [ ] Inspected `runtimeClasspath`, `dependencyInsight`, and variants if needed.
- [ ] Compile/runtime smoke test runs from an independent project.

### Central and post-verification

- [ ] Portal deployment is in **PUBLISHED** state.
- [ ] Downloaded POM/JAR from Maven Central.
- [ ] Verified classifiers, **.module** if present, checksums, and signatures.
- [ ] Downloaded hashes match release evidence.
- [ ] Maven/Gradle consumers resolve from the public repository.
- [ ] Archived logs, deployment ID, and smoke test results.

## 14. Self-check exercises

**Exercise 1.** Does a successful **mvn install** on a maintainer's machine prove the artifact is on Maven Central?

**Answer:** No. **mvn install** installs the artifact into the local repository. You must publish via a remote workflow and verify the GAV from the public repository using a fresh local repository.

**Exercise 2.** A Gradle consumer declares **mavenLocal()** before **mavenCentral()**. Why does the result not prove the public release works?

**Answer:** Gradle can resolve the artifact from the Maven local repository, which holds a manually installed copy or one from an old build. Remove **mavenLocal()** and use a fresh Gradle user home.

**Exercise 3.** Is **--refresh-dependencies** equivalent to clearing the entire Gradle cache?

**Answer:** No. It asks Gradle to re-verify dependencies according to cache and checksum mechanisms; it is not an operation to wipe all caches. Use a fresh **GRADLE_USER_HOME** when an isolated environment is needed.

**Exercise 4.** Maven consumer PASSES yet Gradle consumer FAILS. What should be checked?

**Answer:** Check Gradle Module Metadata, variant attributes, dependency configurations, and the Gradle cache. A valid Maven POM does not guarantee **.module** or Gradle variants are correct.

**Exercise 5.** The Portal already reported **PUBLISHED** yet a new consumer gets **404**. Should the same version be re-uploaded?

**Answer:** No. Check the URL/GAV, confirm Portal status, retry with bounds to handle propagation delay, and contact Support if the issue persists. Fixed release versions must not be overwritten.

**Exercise 6.** Why should a consumer project outside the multi-module reactor be used?

**Answer:** A reactor can supply sibling modules from the workspace without needing to resolve public artifacts. An independent consumer proves the GAV and metadata are genuinely sufficient for users to download and use.

## 15. Recommended operational workflow

1. **Lock the release.** Record commit/tag, GAV, toolchain, and bundle digests.
2. **Publish.** Upload, validate, and publish via Central Portal.
3. **Confirm status.** Wait for **PUBLISHED** deployment; record deployment ID.
4. **Verify public repository.** Download POM, JAR, classifiers, and metadata from Maven Central.
5. **Create a clean Maven consumer.** Use a separate local repository without pre-installed artifacts.
6. **Create a clean Gradle consumer.** Use a fresh **GRADLE_USER_HOME** without **mavenLocal()** or offline mode.
7. **Inspect the dependency graph.** Confirm transitive dependencies, scopes, variants, and APIs.
8. **Run smoke tests.** Compile and run code calling real APIs on supported JDKs.
9. **Compare integrity.** Verify SHA-256/signatures against release evidence.
10. **Archive records.** Save verification results to support consumers and investigate post-release issues.

## References

- [Apache Maven — Local Repository](https://maven.apache.org/guides/mini/guide-configuring-maven.html)
- [Apache Maven — Maven CLI Options (-U, -o)](https://maven.apache.org/ref/current/maven-embedder/cli.html)
- [Apache Maven — Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/)
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html)
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html)
- [Gradle — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories.html)
- [Gradle — Publishing Maven Publications](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Sonatype — Maven Central Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- [Sonatype — Verify a Published Component](https://central.sonatype.org/faq/verify-a-published-component/)

A release is only fully verified when an independent consumer can download the exact GAV from the intended repository, resolve metadata and dependencies, compile the API, run the application, and verify artifact contents. Using fresh caches for this test catches errors that the maintainer's machine may have inadvertently masked.
