# Diagnosing Missing Dependencies, Wrong Versions, or Missing Artifacts in Gradle

## 1. Goal: Find the Real Root Cause Before Editing build.gradle

When running `./gradlew build`, `compileJava`, `test`, or a task using dependencies, Gradle may report:

- `Could not find group:module:version`.
- `Could not resolve all files for configuration ':app:runtimeClasspath'`.
- `Could not find ...jar`, `...zip`, or `Could not download ...`.
- `No matching variant of ... was found`.
- The version in the dependency tree differs from the version you declared.
- A repository was added yet the build still fails to find the module.
- Local build succeeds, while CI reports `No cached version ... available for offline mode` or fails to authenticate to a private repository.

Do not attempt fixes by adding random repositories, bumping to the latest version, wiping machine-wide caches, enabling insecure HTTP, or adding `resolutionStrategy.force` before reading the logs. The same symptom—“cannot download dependency”—has many causes and many different places to fix.

**After this lesson, you will be able to:**

1. Distinguish **graph resolution** (selecting component/version/variant) from **artifact resolution** (locating and downloading JAR/AAR/ZIP).
2. Identify the exact `project` and `configuration` encountering the failure.
3. Use `dependencies`, `dependencyInsight`, `--info`, and `--stacktrace` effectively.
4. Categorize errors: missing module metadata, wrong coordinates/version, mismatched repository, missing artifact, conflicts/rules/constraints, variant mismatch, and network/auth/cache failures.
5. Design a safe reproduction test: a working Java build, then simulate **missing module**, **unexpected version**, and **missing artifact** one by one.
6. Verify fixes with before/after reports and tests without turning a resolution issue into a supply-chain risk.

> Scope: **Gradle Groovy DSL** (`build.gradle`/`settings.gradle`) and Java project dependencies. Kotlin DSL uses different syntax. Examples run using Gradle Wrapper and Java 17+ on a compatible Gradle version; network is required on the first fetch from Maven Central.

## 2. Visualizing the Two Resolution Steps

Suppose a project declares:

```groovy
dependencies {
    implementation 'commons-codec:commons-codec:1.16.0'
}
```

This is a **requested module dependency** with Maven coordinates:

```text
group                 : commons-codec
module/artifact name  : commons-codec
version               : 1.16.0
```

Gradle does not simply take this string and download a JAR by a guessed filename. It executes these phases:

```text
Requested dependency + configuration attributes
                     |
                     v
        1. GRAPH RESOLUTION
        - Select eligible repositories
        - Fetch metadata (.module, .pom, ivy.xml...)
        - Discover transitive dependencies
        - Apply version constraints, BOMs, conflicts, rules
        - Select component/version and matching variant
                     |
                     v
        2. ARTIFACT RESOLUTION
        - Identify artifacts published by the variant
        - Locate/download files from the source repository
        - Check downloads/verification/cache
                     |
                     v
       Classpath of actual files (JAR, ...)
```

A successfully solved graph does not guarantee artifact files download cleanly. For instance, a module's metadata may exist in a repository while the JAR referenced by that metadata is missing, access-denied, or fails checksum verification.

### 2.1. Three Quick Triage Questions

| Question | If the Answer Is No | Where to Focus |
| --- | --- | --- |
| **Can Gradle see the requested module and version?** | `Could not find group:name:version` or `No versions available`. | Coordinates, repositories, metadata, filters, release/snapshot. |
| **Did Gradle pick the right component and variant?** | `requested 1.0 -> selected 2.0`, `No matching variant`, conflict/strict constraint. | `dependencyInsight`, constraints/BOMs, rules, attributes. |
| **Can Gradle retrieve the corresponding file?** | Artifact URL 404, `Could not download`, checksum mismatch, nonexistent `@zip`. | Artifact publication, classifier/extension, authentication, network, cache. |

Distinguish `NoClassDefFoundError` while **running Java** from **Gradle failing to resolve a module**. The former can occur when a runtime dependency is missing from the classpath even though Gradle resolved some libraries cleanly; investigate `runtimeClasspath` and how the code is executed.

## 3. Picking the Exact Project and Configuration

A build has multiple classpaths. With the `java` plugin:

| Symptom | Configuration to Inspect |
| --- | --- |
| `compileJava` lacks a module/API | `compileClasspath` |
| Application fails at runtime with classpath error or `run` fails | `runtimeClasspath` |
| `compileTestJava` cannot find JUnit/Mockito | `testCompileClasspath` |
| Test execution lacks engine/driver | `testRuntimeClasspath` |
| Annotation processor fails to load | `annotationProcessor` (varies by plugin/version) |
| Plugin or buildscript classpath fails | `buildEnvironment` and `pluginManagement`, not just app runtime. |

`implementation`, `runtimeOnly`, and `testImplementation` are normally **declarable buckets**—where you declare dependencies. `compileClasspath` and `runtimeClasspath` are **resolvable** configurations—where you observe results.

Multi-project example with `:app` and `:shared`:

```bash
./gradlew -q :app:dependencies --configuration runtimeClasspath
./gradlew -q :app:dependencyInsight --configuration runtimeClasspath \
  --dependency commons-codec:commons-codec
```

These two commands work only if `:app` actually exists. For a single-project build, omit `:app:`. When unsure which configurations are resolvable, check:

```bash
./gradlew -q resolvableConfigurations
```

Do not look at the root graph and conclude a subproject's issue is resolved; repositories/constraints/configurations can differ per project and plugin.

## 4. Core Diagnostic Commands

### 4.1. Read the Root Error, Not Just the Final Line

Re-run the exact failing task, asking Gradle for context:

```bash
./gradlew compileJava --info --stacktrace --console=plain
```

- `--info` emits additional logs on configuration/resolution and steps Gradle took.
- `--stacktrace` prints the exception chain and nested causes.
- `--console=plain` makes logs easy to save and search.
- `--debug` is even more verbose, potentially generating huge logs; avoid sharing raw logs containing internal URLs, auth details, or sensitive metadata.

**How to read:** start from the top exception such as `Could not resolve all files for configuration ...`, then walk down through `Caused by`, `Could not find ...`, `Searched in the following locations`, or HTTP/TLS errors. The exact URLs Gradle attempted reflect the **actual repository layout**, which is invaluable for spotting wrong addresses or versions.

### 4.2. Viewing the Dependency Tree

```bash
./gradlew -q dependencies --configuration runtimeClasspath
./gradlew -q dependencies --configuration compileClasspath
```

Reading the symbols:

| Symbol | Meaning |
| --- | --- |
| `+---` / `\---` | Component branches in the dependency tree. |
| `1.0 -> 2.0` | Requested 1.0, yet selected component is 2.0 in this configuration. |
| `(*)` | Subtree already appeared elsewhere so the node is abbreviated; does not mean the dependency was dropped. |
| `(c)` | Dependency **constraint**, not an artifact downloaded directly by that line. |
| `(n)` | Dependency or configuration **cannot be resolved** in that report context; do not treat as a selected version. |
| `FAILED` | Branch did not resolve successfully; read exceptions and searched locations. |

When resolution fails severely, report tasks can also fail or omit full trees; in that case **the original error log takes priority**, rather than insisting on getting `dependencyInsight` as “mandatory proof.”

### 4.3. Asking Why a Version Was Selected

```bash
./gradlew -q dependencyInsight \
  --configuration runtimeClasspath \
  --dependency commons-codec:commons-codec
```

The report shows the **selected version**, request paths (*dependency paths*), and **Selection reasons** such as:

- `By conflict resolution`: multiple versions were requested and Gradle resolved the conflict.
- `By constraint`: constraint/BOM participated in selection.
- `Forced`: force or enforced platform imposed a version.
- `Selected by rule`: resolution rule intervened.
- `By ancestor`: rich version `strictly` requirement from an ancestor branch.
- `Was requested`: ordinary request, optionally accompanied by `because`.

The `--single-path` flag retains only one path for brevity; **do not use it to conclude only one requester exists**. `--all-variants` displays extra variant info when metadata supports it. If a module does not exist at all and the graph fails to resolve, `dependencyInsight` may report a failure; inspect messages containing repository URLs first.

### 4.4. Recording a Baseline

Before making edits, save these details in your notes:

```text
Project path:
Failing task:
Configuration:
Requested group:name:version:
Selected group:name:version (if any):
Root error line / cause:
Attempted repository URLs:
Metadata found? Artifact downloaded?
Network/credentials/SSL/offline?
Related constraints/BOM/lockfiles/rules:
Gradle Wrapper version and JDK:
```

Save logs via redirection if helpful:

```bash
./gradlew dependencies --configuration runtimeClasspath \
  > deps-before.txt

./gradlew dependencyInsight --configuration runtimeClasspath \
  --dependency commons-codec:commons-codec \
  > insight-before.txt
```

Log files may contain internal repository names; never publish them raw. On Windows PowerShell, run each command on one line with `.\gradlew.bat`; `>` works, though encoding depends on the PowerShell version.

## 5. Error Category A — Module or Version Not Found

Example message (illustrative; exact paths and wording depend on Gradle version):

```text
Could not find invalid.example:missing-module-demo:0.0.0.
Searched in the following locations:
    https://repo.maven.apache.org/maven2/invalid/example/...
Required by:
    project :
```

Verify each layer in turn:

### 5.1. Coordinates Must Be Exact

Maven format:

```text
group : artifact/module : version
```

Distinguish:

- `group`: publication namespace; does not automatically match Java package names.
- `artifact/module`: module name in the repository, not necessarily matching a user-guessed JAR filename.
- `version`: an **actually published** release string, not a version copied from a framework's latest README.
- `classifier`/`extension`: requests a non-default artifact that might not exist.

A wrong group, hyphen, casing, `SNAPSHOT`, classifier, or unpublished version can all trigger `Could not find`. Check Maven coordinates on Maven Central or the publisher's official repository rather than guessing from Java import packages.

### 5.2. Right Repository and Right Scope?

```groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'commons-codec:commons-codec:1.16.0'
}
```

This is a Groovy DSL **project dependencies** configuration. Do not confuse it with:

- `pluginManagement { repositories { ... } }` in `settings.gradle`: serves **plugin resolution** for `plugins { }`.
- `buildscript { repositories { ... } }`: serves **buildscript classpath** dependencies.
- `dependencyResolutionManagement { repositories { ... } }` in `settings.gradle`: centralized configuration for **project dependencies**.
- `publishing { repositories { ... } }`: **upload/publish** destination, not a download source when compiling.

Projects centralizing repositories in `settings.gradle` can use:

```groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        mavenCentral()
    }
}
```

This is an **alternative model** to `repositories` inside `build.gradle`; do not keep both if `FAIL_ON_PROJECT_REPOS` is enabled. With `FAIL_ON_PROJECT_REPOS`, any project-level repository declaration (even added by a plugin) can fail the build; fix it centrally in settings instead of adding more repositories to projects.

**Do not assume adding `mavenCentral()` fixes everything**: private libraries require internal repositories, snapshots may require snapshot repositories, plugin IDs need plugin repositories, and content filters can block a group even when the repository URL is completely valid.

### 5.3. Repository Filters and Ordering

Gradle supports `content { includeGroup ...; excludeGroup ... }` and `exclusiveContent`. Example of a private group scoped internally:

```groovy
dependencyResolutionManagement {
    repositories {
        maven {
            url = uri('https://repo.example.invalid/releases')
            content {
                includeGroup 'com.mycompany'
            }
        }
        mavenCentral()
    }
}
```

**This is a configuration diagram**; `repo.example.invalid` is intentionally non-existent, not a runnable command. A filter `includeGroup 'com.mycompany'` on that repository stops Gradle from looking up `commons-codec` there. With `exclusiveContent`, specified groups can even be **forbidden** from resolving in other repositories. Inspect rules and exact groups before adding repositories.

**Repository order matters**: Gradle searches metadata across repositories in order; once metadata is found in a repository, artifacts are fetched from the **repository associated with that metadata**, not mixed with JARs from later repositories. With a private cache/mirror or `mavenLocal()` containing a POM without a JAR, a project can hit “missing artifact” even though Maven Central has the file; never assume shuffling repository order randomly is safe—fix the publication or route repositories deliberately.

### 5.4. Releases, Snapshots, Dynamic Versions

A `1.2.3-SNAPSHOT` version may exist only in a snapshot repository. A repository can declare:

```groovy
repositories {
    maven {
        url = uri('https://repo.example.invalid/snapshots')
        mavenContent {
            snapshotsOnly()
        }
    }
}
```

The URL above is **illustrative**; replace it with your organization's valid HTTPS snapshot repo. `snapshotsOnly()` excludes releases from that repo, while `releasesOnly()` does the reverse. Never delete the `-SNAPSHOT` suffix to “fix” it if no corresponding release exists.

Dynamic versions such as `1.+` or `latest.release` depend on repository metadata and cache policies; most projects prefer fixed versions, testing, and dependency locking for reproducible builds.

## 6. Error Category B — Wrong Version Selected or Forced Version

Example:

```groovy
dependencies {
    implementation 'commons-codec:commons-codec:1.15'
    implementation 'commons-codec:commons-codec:1.16.0'
}
```

Two requests for the same `group:name` with differing versions. Absent constraints/forces/rules, Gradle typically selects `1.16.0` within the same configuration.

Illustrative report:

```text
runtimeClasspath
+--- commons-codec:commons-codec:1.15 -> 1.16.0
\--- commons-codec:commons-codec:1.16.0
```

The arrow `1.15 -> 1.16.0` **does not** mean both JARs are loaded side by side; it expresses **requested → selected**. When suspecting a wrong version, run:

```bash
./gradlew -q dependencyInsight --configuration runtimeClasspath \
  --dependency commons-codec:commons-codec
```

Read **Selection reasons** and every path to the module accurately. Mechanisms that can determine the selected version:

| Mechanism | Where to Look | Caution |
| --- | --- | --- |
| Conflict resolution | Direct and transitive requests in the dependency tree. | Selecting a higher version does not guarantee API/ABI compatibility. |
| Dependency constraint | `constraints { }`, platform/BOM. | Constraints do not add modules by themselves; they affect selection when present. |
| Version catalog | `gradle/libs.versions.toml`. | Catalog defines requested versions, **not guaranteed selected versions**. |
| `strictly`/`reject` | Rich version constraints. | Can fail resolution when no common valid version remains. |
| `resolutionStrategy.force` | Build logic / convention plugin. | Masks root cause; risk of picking an incompatible version. |
| Dependency substitution | Settings / build logic / composite build. | Module may have been replaced by another project. |
| Dependency locking | Per-configuration lockfiles. | Can hold locked versions or fail on incompatible requests. |

**Pick the minimal fix** after finding the cause: remove redundant duplicate declarations, upgrade parent dependencies, adjust constraints/BOMs with rationale, or update lockfiles **through a controlled workflow**. Never add `force` just to make logs look clean.

### 6.1. A Nonexistent Version Differs from a Conflict

A fixed request `commons-codec:commons-codec:9999.0` might simply be an **unpublished version**. Do not call it a conflict when the report fails to select any component. Verify repository and version first, then examine constraints.

If a version exists yet Gradle refuses to select it due to attributes/capabilities or strict constraints, read the real error. Never assume “not found” always means the version was never released.

## 7. Error Category C — Metadata Found but Artifact Missing

### 7.1. Component vs. File Are Different

A Maven module can contain a `.pom` and one or more `.jar`s, or have `pom` packaging for a BOM with **no default JAR**. Gradle Module Metadata `.module` can expose variants with dedicated artifacts. When a file is missing, Gradle may have selected the **right component** yet failed to retrieve the selected variant's artifact.

Common cases:

1. Repository contains a POM or `.module` describing `module:version`, yet the referenced JAR was never uploaded.
2. Consumer requests a classifier like `sources` or `tests` that the publisher never published.
3. Consumer requests `@zip` extension while the repository only hosts `.jar`.
4. First repository has metadata but lacks the artifact; Gradle does not mix metadata from repo A with a JAR from repo B.
5. Metadata publishes artifacts for a **different variant** than what the consumer needs.
6. HTTP 401/403, proxy/SSL, timeouts, or verification failures prevent downloading/accepting a file that **does exist**.

**Do not change versions when the log clearly states a missing classifier or extension.** Inspect metadata/POM and the exact URL Gradle accessed first.

### 7.2. Intentional Artifact-Only Notation

Example **for analysis only**, not a recommended general practice:

```groovy
dependencies {
    implementation 'commons-codec:commons-codec:1.16.0@zip'
}
```

The `@zip` syntax requests the corresponding ZIP file, **bypassing metadata-based dependency resolution** for this dependency. Maven Central normally publishes Commons Codec 1.16.0 as a JAR, not a ZIP at those coordinates, so compilation using this dependency is expected to fail at artifact lookup.

**Important:** `@jar`, `@zip`, and `@extension` forms lose the transitive dependency graph, variant-aware resolution, and capabilities normally provided by metadata. **Do not** tack on `@jar` as a “fix” for modules lacking metadata; it is only for controlled work with special repositories/formats.

When an artifact with a classifier is needed, `group:name:version:classifier@extension` exists for valid cases. Specifying a classifier without checking the publication causes more missing-file errors.

### 7.3. Metadata Sources: Do Not Enable artifact() Indiscriminately

Gradle provides `metadataSources` on Maven/Ivy repositories; options include `gradleMetadata()`, `mavenPom()`, `ivyDescriptor()`, and `artifact()` on supported repositories.

The example below **only illustrates an internal repository lacking metadata**:

```groovy
repositories {
    maven {
        url = uri('https://repo.example.invalid/artifacts-only')
        metadataSources {
            mavenPom()
            artifact()
        }
    }
}
```

The `artifact()` option lets Gradle recognize a module solely by the file existing, even without POM/Module Metadata; this can omit transitive dependencies, variants, and metadata verification. **Do not enable it broadly on public/untrusted repositories** just to bypass 404 errors: fix POM/metadata publishing properly, or scope it to trusted internal repos with clear policies. The `example.invalid` URL is intentionally unreachable.

### 7.4. Distinguish a BOM from a Missing JAR

Example:

```groovy
dependencies {
    implementation platform('org.junit:junit-bom:5.11.4')
}
```

A BOM is normally published as a POM containing constraints, not a library of classes with a JAR. Not seeing a `junit-bom` JAR is **normal**, not an error, because `platform(...)` requests platform metadata. Conversely, declaring a BOM like an ordinary implementation library and expecting Java classes is misconfigured. Match dependency notation to publication type.

## 8. Error Category D — Variant Mismatch

When Gradle reports:

```text
No matching variant of project :library was found.
The consumer was configured to find ...
```

the module/version may still exist; the issue is that the **consumer's attributes** do not match the variants offered by the producer.

Common attributes:

- `org.gradle.usage`: `java-api` vs. `java-runtime`.
- `org.gradle.jvm.version`: required Java compatibility level.
- `org.gradle.libraryelements`: `jar`, `classes`, or other element types.
- `org.gradle.category`: library, platform, documentation...
- Capabilities, native targets, Android flavors, or plugin-added attributes.

Commands for more details:

```bash
./gradlew -q resolvableConfigurations
./gradlew -q dependencyInsight --configuration runtimeClasspath \
  --dependency commons-codec:commons-codec --all-variants
```

In a multi-project build with `:library`, you can run:

```bash
./gradlew -q :library:outgoingVariants
```

If a module fails to resolve, `dependencyInsight` may not output a full variant report; **read the error detailing requested vs. provided attributes** first. The proper fix is configuring Java toolchain/usage/capabilities/variant publication accurately—not randomly bumping or downgrading versions. Never switch `java-runtime` to `java-api` just to mask a real compatibility constraint.

## 9. Error Category E — Network, Credentials, SSL, Proxy, and Unavailable Repositories

A single HTTP URL in logs is not enough to declare a module “nonexistent”:

| Log Clue | Cause to Check | Resolution |
| --- | --- | --- |
| `404 Not Found` | Wrong URL/group/version/artifact, or private server intentionally returns 404 when unauthenticated. | Inspect URL layout, verify publication and access rules. |
| `401 Unauthorized` | Missing credentials or mismatched auth scheme. | Check credentials/secret store; never log passwords. |
| `403 Forbidden` | Account lacks read permissions for repository/artifact. | Request permissions or use the right identity. |
| `407 Proxy Authentication Required` | Proxy requires authentication. | Configure proxy per organization policy. |
| `Connection timed out`/`UnknownHostException` | DNS, VPN, firewall, proxy, or repository outage. | Test network from the **build environment** (CI/runner/container). |
| `SSLHandshakeException`/certificate path | TLS trust chain, corporate CA, TLS-intercepting proxy. | Configure trust store/trusted CAs; never disable TLS verification. |
| `checksum mismatch`/verification failure | Altered artifact, wrong verification metadata, or supply-chain risk. | Stop and compare checksums/PGP from the official publisher; do not bypass verification to silence errors. |
| `429 Too Many Requests` | Repository rate limit. | Reduce load, use approved mirror/cache, handle retries per policy. |
| `5xx` | Server or mirror unavailable. | Check service and repository status; retry with control. |

### 9.1. Credentials for Internal Repositories

Illustrative private repository configuration:

```groovy
repositories {
    maven {
        name = 'internal'
        url = uri('https://repo.example.invalid/maven')
        credentials(PasswordCredentials)
    }
}
```

When using `PasswordCredentials` on a repository named `internal`, Gradle can read `internalUsername` and `internalPassword` from supported Gradle property sources. Use private user-home `gradle.properties` or CI secret providers; never commit passwords to the repository. Some servers respond 404 before issuing an authentication challenge, so diagnosing 404 on private repos must include checking authentication setup.

**Do not use plain HTTP URLs just to “download easily.”** Gradle rejects insecure HTTP by default; setting `allowInsecureProtocol = true` downgrades security and is not a standard fix. Require HTTPS or a trusted TLS proxy.

### 9.2. CI Differs from Local Machine

If local builds succeed while CI fails:

1. Ensure matching Gradle Wrapper/JDK.
2. Compare `settings.gradle`, repository modes, init scripts, mirror rules, and runner credentials.
3. Check VPN, proxy, firewall, DNS, and CA trust stores in the CI environment.
4. Check whether CI runs `--offline` or uses a different cache.
5. Verify the artifact exists in authorized repositories, not only on your local machine.
6. Do not copy all of `~/.gradle/caches` from one machine to another as a default “fix”; caches and metadata are tied to repositories and Gradle behavior.

Gradle caches metadata per repository (URL, type, layout), including negative caching when modules/artifacts do not exist. Once metadata is chosen from one repository, artifacts remain bound to that source (**repository stickiness**). That is why adding a new repository does not always resolve a missing-JAR error from an earlier repository.

## 10. Properly Understanding --offline, --refresh-dependencies, and Caching

| Flag | Effect | What It Cannot Do |
| --- | --- | --- |
| `--offline` | No network access; uses only cached metadata/artifacts. | Cannot download uncached dependencies; does not prove an artifact is unpublished. |
| `--refresh-dependencies` | Forces Gradle to recheck dependency metadata/artifacts with repositories per cache rules. | Cannot fix wrong coordinates, override constraints/locks, or guarantee byte-for-byte JAR re-downloads. |
| `--info` | Emits detailed resolution/execution info. | Does not fix errors by itself. |
| `--stacktrace` | Prints full exception chain. | Not proof that a version exists in a repository. |
| `--debug` | Extremely verbose logs; may expose sensitive data. | Should not be shared raw publicly. |

Controlled retry if stale cache/metadata is suspected:

```bash
./gradlew compileJava --refresh-dependencies --info --console=plain
```

If after refreshing it still fails with `Could not find ...` at the same URL, check publication and coordinates. If `--offline` reports “No cached version”, run online (if permitted) to fetch; do not wipe the entire cache as your first step.

**Do not confuse dependency cache with build cache**: the dependency cache stores metadata/artifacts downloaded from repositories; the build cache stores outputs of cacheable tasks. Deleting `build/` or running `clean` does not fix dependency coordinates. Wiping the entire Gradle cache increases traffic, breaks offline readiness, and hides the original root cause.

## 11. Hands-On Lab: One Java Project and Three Failure Modes

To practice without breaking a real project, create a **dedicated lab directory** with a working Gradle Wrapper and JDK. The failure scenarios below are **independent edits to one lab setup**, not applied simultaneously.

### 11.1. Baseline Project: Valid Dependency

Structure:

```text
dependency-diagnosis-lab/
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── settings.gradle
├── build.gradle
└── src/main/java/example/HexDemo.java
```

**File `settings.gradle`:**

```groovy
rootProject.name = 'dependency-diagnosis-lab'
```

**File `build.gradle`:**

```groovy
plugins {
    id 'application'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'commons-codec:commons-codec:1.16.0'
}

application {
    mainClass = 'example.HexDemo'
}
```

The `application` plugin includes Java capabilities, creating `compileJava` and `run`. Commons Codec 1.16.0 is a fixed release used for the lab, not a claim about the newest release.

**File `src/main/java/example/HexDemo.java`:**

```java
package example;

import org.apache.commons.codec.binary.Hex;

public final class HexDemo {
    private HexDemo() {
    }

    public static void main(String[] args) {
        byte[] data = {0x61, 0x62};
        System.out.println(Hex.encodeHexString(data));
    }
}
```

Java 17+ compiles this class once the classpath includes Commons Codec. Run on Linux/macOS:

```bash
./gradlew -q run --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat -q run --console=plain
```

**Application stdout** (when Gradle produces no error messages):

```text
6162
```

Bytes `0x61` and `0x62` are ASCII `a` and `b`; `Hex.encodeHexString` returns `6162`. The `run` task downloads the dependency (if uncached), compiles sources, and runs the program. `-q` merely quiets Gradle logs without silencing application stdout.

Verify baseline:

```bash
./gradlew -q dependencies --configuration runtimeClasspath
./gradlew -q dependencyInsight \
  --configuration runtimeClasspath \
  --dependency commons-codec:commons-codec
```

In the reports, you should locate `commons-codec:commons-codec:1.16.0`. If the baseline itself fails, **do not proceed to simulating failures**: resolve Java/Wrapper, network, repository, or Maven Central access per the actual error first.

### 11.2. Scenario A — Module Not Found

**Replace the `implementation` line in the lab** with intentionally nonexistent coordinates:

```groovy
dependencies {
    implementation 'invalid.example:missing-module-demo:0.0.0'
}
```

This is an **intentional failure input**. Run:

```bash
./gradlew compileJava --console=plain
```

Expect `compileJava` to **FAIL**, because compilation needs `compileClasspath` resolution yet the fake module is absent from Maven Central. The message typically contains:

```text
Could not resolve all files for configuration ':compileClasspath'.
Could not find invalid.example:missing-module-demo:0.0.0.
Required by:
    root project :
```

This is an **illustrative excerpt**, not full stderr. Depending on Gradle version, repository URLs appear under `Searched in the following locations` or extended diagnostics.

**Analysis exercise:** verify group/artifact/version first; check whether Maven Central actually hosts those coordinates. Never point `repository` to an arbitrary URL to make a fake module “exist.” After the experiment, **restore** `commons-codec:commons-codec:1.16.0`.

### 11.3. Scenario B — Unexpected Version Selected

**Only in the restored lab**, replace the `dependencies` block with:

```groovy
dependencies {
    implementation 'commons-codec:commons-codec:1.15'
    implementation 'commons-codec:commons-codec:1.16.0'
}
```

Run:

```bash
./gradlew -q dependencies --configuration runtimeClasspath
./gradlew -q dependencyInsight \
  --configuration runtimeClasspath \
  --dependency commons-codec:commons-codec
```

With these two fixed requests and no other constraints, Gradle normally selects `1.16.0`; illustrative tree:

```text
runtimeClasspath
+--- commons-codec:commons-codec:1.15 -> 1.16.0
\--- commons-codec:commons-codec:1.16.0
```

`dependencyInsight` shows conflict selection and request paths. **Do not equate a declared version with the version on the classpath.** If both declarations existed by mistake, removing the stale line is a reviewable fix. Afterward, inspect the resolved graph again rather than merely checking that `build.gradle` was edited.

### 11.4. Scenario C — Requesting an Unpublished Artifact

**Restore a single dependency first**, then change it to:

```groovy
dependencies {
    // Intentionally broken example only: Commons Codec publishes JARs, not this ZIP.
    implementation 'commons-codec:commons-codec:1.16.0@zip'
}
```

Run:

```bash
./gradlew compileJava --console=plain
```

Expect **FAIL due to missing ZIP artifact**, not necessarily because the Maven module/version “does not exist.” Look in the log for the URL ending in `commons-codec-1.16.0.zip` or an equivalent artifact-lookup failure.

**Key takeaway:** the `@zip` suffix changes what artifact is requested and bypasses module metadata resolution. **Fix by returning to standard coordinates**:

```groovy
dependencies {
    implementation 'commons-codec:commons-codec:1.16.0'
}
```

There is no need to enable `metadataSources { artifact() }` or `--refresh-dependencies` just because you deliberately requested the wrong extension.

### 11.5. Verifying Results After Restoration

```bash
./gradlew -q run --console=plain
./gradlew -q dependencies --configuration runtimeClasspath
```

The app prints `6162` again; the dependency tree shows only one requested version of Commons Codec in the sample build. In real projects, beyond compile/run, run `test`, integration tests, and verify resolved versions in the corresponding configurations.

## 12. Practical Diagnosis via Decision Tree

```text
Build fails to resolve dependency?
|
+-- Error in plugins { } / buildscript?
|      -> pluginManagement / buildscript.repositories / plugin versions.
|
+-- Error in project compilation/test/runtime?
       |
       +-- Pick exact project + resolvable configuration.
       |
       +-- Could not find group:name:version?
       |      -> Coordinates + published version?
       |      -> Repository URL/scope/order/filter?
       |      -> release/snapshot/private auth/offline?
       |
       +-- Resolved yet unexpected version?
       |      -> dependencies / dependencyInsight.
       |      -> conflict, constraint/BOM, force, strict, rule, lockfile?
       |
       +-- Missing JAR/ZIP/classifier/artifact?
       |      -> Metadata present? Artifact publication exact?
       |      -> @extension/classifier/variant, sticky repository?
       |
       +-- No matching variant?
       |      -> usage, JVM target, attributes, capabilities?
       |
       +-- Network / auth / verification?
              -> HTTP status, proxy, TLS CA, checksum/PGP.
```

### 12.1. Why Shouldn't You “Change Everything at Once”?

If you simultaneously add three repositories, bump four modules, enable artifact metadata fallback, switch Java versions, and force a version, the build might turn green yet you **won't know which change fixed the root cause**, and you may introduce supply-chain risks. An auditable process:

1. Save the original error log and requested coordinates.
2. Identify the exact configuration, task, and attempted repository.
3. Form one specific hypothesis: e.g., “repo A has the POM but lacks the JAR” or “a constraint is forcing the version.”
4. Apply **one small change** at the source.
5. Re-run the exact reproduction command.
6. Compare `dependencies`/`dependencyInsight` before and after.
7. Run appropriate compile/test/integration checks.
8. Review changes for security, reproducibility, and lockfiles before merging to CI.

## 13. Good Fix Patterns vs. Anti-Patterns

| Scenario | Do | Avoid |
| --- | --- | --- |
| Typo in `group:name:version` | Look up official coordinates and fix the declaration. | Inventing a similar-looking version expecting it to resolve. |
| Forgot to declare where dependencies come from | Add `repositories` or `dependencyResolutionManagement.repositories` per build policy. | Adding Maven Central to `publishing.repositories` or `pluginManagement` thinking it fixes app dependencies. |
| Private dependency | Use HTTPS, configure credentials via secret store, and apply accurate content filters. | Hardcoding tokens and enabling insecure HTTP. |
| POM exists yet JAR is missing | Fix the publication/mirror of the metadata-providing repo, or configure deliberate repo routing. | Stitching a JAR manually from another URL while leaving broken metadata unexplained. |
| Version differs from requested | Read selection reasons and all paths; update constraints/BOMs/declarations at the source. | Blind `force`. |
| `No matching variant` | Read consumer/producer attributes, Java toolchain/capabilities. | Randomly changing versions. |
| Fails only in tests | Inspect `testRuntimeClasspath`/`testCompileClasspath`. | Editing production `implementation` unnecessarily. |
| Offline missing cache | Run online when permitted; prefetch CI dependencies per policy. | Deleting caches while still running `--offline`. |
| Artifact checksum mismatch | Verify checksum/PGP and publication source; block suspicious artifacts. | Disabling dependency verification just to pass the build. |
| Dynamic version drifts over time | Pin versions, use dependency locking where suitable, audit updates. | Treating `--refresh-dependencies` as a long-term “fix.” |

### 13.1. Notes on Lockfiles and Dependency Verification

`--write-locks` and `--update-locks` can **alter lock state** when dependency locking is enabled. Do not run them casually just to inspect an error; require pull requests and reviews when changing locked versions.

Dependency verification (SHA-256/PGP) can reject an artifact **even after it downloads**. That is an integrity failure, different from “module not found.” On mismatch, verify the publisher, repository, version, and approved metadata; **never** disable `--dependency-verification` or edit checksums to accept unverified artifacts.

## 14. Practice Exercises

**Exercise 1 — Reading Messages:** Given the log:

```text
Could not find org.demo:engine:9.9.
Searched in the following locations: ...
Required by: project :app
```

List at least four possible causes (coordinates, version, repository scope, filters, snapshots, auth). Which command helps identify the failing configuration? Can you conclude `9.9` was never published from the first line alone?

**Exercise 2 — Conflict:** In the Section 11.3 lab, why does `1.15 -> 1.16.0` not mean two JARs share the classpath? Run `dependencyInsight` and note the selection reason and all paths. If you remove the 1.15 request, does the selected version change?

**Exercise 3 — Missing Artifact:** Change `@zip` in the lab back to the standard dependency. Why does requesting `@zip` differ from a default JAR artifact? Is adding `metadataSources { artifact() }` to a public repository a good solution?

**Exercise 4 — Repository Scoping:** Distinguish download sources for `plugins { }`, `buildscript { }`, `implementation`, and the `publishing.repositories` destination. If Gradle fails on a plugin ID, where should you look first?

**Exercise 5 — Offline CI:** Local online builds pass, while CI running `--offline` lacks an artifact. Why did CI fail? Outline a compliant prefetch and cache-storage workflow without disabling verification mechanisms.

**Exercise 6 — POM Present, JAR Missing:** Repo A has metadata for `x:y:1.0` yet the artifact was not uploaded; repo B has the artifact. Does Gradle automatically take the POM from A and the JAR from B? Explain a sound way to fix publication/routing.

**Exercise 7 — Runtime-Only:** Code compiles cleanly yet throws `NoClassDefFoundError` at runtime. Why inspect `runtimeClasspath` and launcher/test runner locations before changing compiler options?

**Exercise 8 — Before/After Summary:** Write a review report with these fields:

| Field | Before | After |
| --- | --- | --- |
| Project and task | ... | ... |
| Resolvable configuration | ... | ... |
| Requested coordinate | ... | ... |
| Selected version/variant | ... | ... |
| Repository and attempted URL | ... | ... |
| Graph resolution pass/fail | ... | ... |
| Artifact resolution pass/fail | ... | ... |
| Reason for change | ... | ... |
| Compile/test/runtime checks | ... | ... |

### Quick Questions

1. **Does failing to find a JAR always mean the module was not found?** No. Metadata may exist while the artifact is missing.
2. **Does `--refresh-dependencies` fix wrong coordinates?** No.
3. **Does `--offline` fetch missing artifacts from the network?** No.
4. **What is `dependencyInsight` for?** Viewing selected versions, selection reasons, and dependency paths in one configuration.
5. **Is `(c)` in a dependency tree an independent JAR?** No, it is a constraint.
6. **Repo provided a POM yet lacks the JAR: does Gradle take the JAR from the next repo?** Usually no; metadata/artifact provenance is kept consistent.
7. **Does `@zip` preserve metadata, transitive dependencies, and variant-aware resolution?** No, artifact-only notation bypasses them.
8. **Is `No matching variant` always fixed by upgrading versions?** No, you must analyze attributes/compatibility.
9. **Do 401, 403, or timeouts prove a version does not exist?** No.
10. **Should you disable verification on a checksum mismatch?** No, investigate provenance/integrity first.

## 15. Official Documentation

- **Gradle — Dependency Resolution Basics** (graph resolution and artifact resolution): https://docs.gradle.org/current/userguide/dependency_resolution_basics.html
- **Gradle — Viewing and Debugging Dependencies** (`dependencies`, `dependencyInsight`, reasons): https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html
- **Gradle — Graph Resolution** (repository ordering, metadata, artifact sources): https://docs.gradle.org/current/userguide/graph_resolution.html
- **Gradle — Artifact Resolution / Specific Artifacts** (artifact-only notation, classifiers): https://docs.gradle.org/current/userguide/resolving_specific_artifacts.html
- **Gradle — Supported Metadata Formats** (`.module`, POM, Ivy, metadataSources): https://docs.gradle.org/current/userguide/supported_metadata_formats.html
- **Gradle — Repository Content Filtering** (include/exclude/exclusive, snapshot/release): https://docs.gradle.org/current/userguide/filtering_repository_content.html
- **Gradle — Centralizing Repository Declarations** (settings and repository modes): https://docs.gradle.org/current/userguide/centralizing_repositories.html
- **Gradle — Dependency Caching** (metadata cache, negative caching, repository stickiness): https://docs.gradle.org/current/userguide/dependency_caching.html
- **Gradle — Variant-aware Resolution** (consumer/producer attributes): https://docs.gradle.org/current/userguide/variant_aware_resolution.html
- **Gradle — Repository Protocols and Authentication**: https://docs.gradle.org/current/userguide/supported_repository_protocols.html
- **Gradle — Securing Repositories / Dependencies**: https://docs.gradle.org/current/userguide/securing_repositories.html and https://docs.gradle.org/current/userguide/dependency_verification.html
- **Gradle — Declaring Versions and Ranges / Locking**: https://docs.gradle.org/current/userguide/dependency_versions.html and https://docs.gradle.org/current/userguide/dependency_locking.html
- **Gradle — Command-Line Interface** (offline, refresh, info, stacktrace): https://docs.gradle.org/current/userguide/command_line_interface.html

**Remember:** always trace `project → resolvable configuration → requested coordinates → selected component/variant → repository/metadata → artifact file`. A selected version differing from the requested one is a **graph resolution** question; metadata existing while a JAR/ZIP fails to download is an **artifact resolution** issue. Read the root error, check repositories and provenance, fix only the proven cause, then compare reports and re-run tests.