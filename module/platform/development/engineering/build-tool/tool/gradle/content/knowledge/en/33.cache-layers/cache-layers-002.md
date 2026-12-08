# Configuring Local and Remote Gradle Build Cache: Principles, Java 17 Example, and CI Operations

## 1. Goal and scope

A Java build can spend time compiling, testing, and generating artifacts that were already built **identically** in a previous run, on another Git branch, or even on another CI machine. **Gradle Build Cache** solves this problem by storing **the outputs of cacheable tasks** under a **cache key computed from inputs**, and then reusing those outputs when a subsequent build has equivalent inputs.

The topic of this lesson is **configuring the Build Cache locally and on a remote server**, not downloading dependencies from Maven Central. Two practical goals:

1. A developer re-running a build or `clean` can still retrieve task outputs from the **local cache** when input fingerprints match.
2. A trusted CI build can **push outputs** to a remote cache; developers and other CI jobs **read them back** to save time without running the task action.

A diagram:

```text
       Gradle task: inputs + implementation + output property names
                              |
                              v
                     Calculate cache key
                              |
                +-------------+-------------+
                |                           |
          local cache hit?                  no
                |                           |
             restore                        v
                |                   remote cache hit?
                |                      /         \
                |                    yes          no
                |                     |            |
                |                  restore      execute task
                |                     |            |
                |                populate local   store outputs
                |                     |            |
                +---------------------+------------+
                                      |
                                      v
                              output verified by build
```

This is a conceptual model. Before cache lookup, Gradle may determine that a task is **UP-TO-DATE** and needs no restoration. Only tasks eligible for caching use the cache, not every task named in the task graph.

### What you will learn

- Distinguish **UP-TO-DATE**, **FROM-CACHE**, `SUCCESS`, and other cache types.
- Enable or disable Build Cache with `--build-cache`, `--no-build-cache`, and `org.gradle.caching=true`.
- Configure `local { ... }` in `settings.gradle.kts` and `settings.gradle`.
- Configure `remote<HttpBuildCache> { ... }` and `remote(HttpBuildCache) { ... }`, HTTPS/credentials/read vs. push.
- Write a **Java 17 custom task** using `@CacheableTask`, `@Input Property<String>`, and `@OutputFile RegularFileProperty` for hands-on testing.
- Reproduce a local hit after `clean` and design a remote cache test across two build environments.
- Manage the remote cache securely: trusted CI push, pull-only PR/developer, cache namespaces, ACL/TLS.
- Diagnose misses, non-cacheable tasks, HTTP errors, cache poisoning, dependency/toolchain drift, and operational pitfalls.

## 2. Distinguishing Build Cache from easily confused mechanisms

| Mechanism | What does it store/reuse? | Observable sign |
| --- | --- | --- |
| **Task UP-TO-DATE** | Reuses the outputs still residing in the current project when inputs/outputs are unchanged. | `UP-TO-DATE`; no need to load a cache entry. |
| **Local Build Cache** | Stores cacheable task outputs in a cache directory on the **current machine**. | `FROM-CACHE` if outputs are missing but the cache key hits. |
| **Remote Build Cache** | Stores cacheable task outputs on a shared server, usually over HTTPS. | `FROM-CACHE` if the entry came from remote; check logs/metrics to identify the source. |
| **Configuration Cache** | Stores build configuration/task graph to skip the configuration phase when configuration inputs are unchanged. | `Configuration cache entry reused` or equivalent. |
| **Dependency Cache** | Stores JAR/POM/module metadata downloaded from repositories. | Dependency resolution can use previously downloaded artifacts. |
| **Incremental Compilation** | Compiles affected sources instead of compiling everything. | Compiler/task logs and incremental analysis. |
| **Gradle Daemon** | Keeps a Gradle JVM alive to avoid startup overhead. | Daemon reused in logs. |

**Build Cache is not Configuration Cache.** Build Cache optimizes **execution** by reusing task outputs. Configuration Cache optimizes **configuration** by reusing the task graph/configured state. Both mechanisms can be enabled together, but their cache keys, stored data, and miss causes differ.

**Build Cache is not the dependency cache.** Local Build Cache is not a Maven repository. `--offline` only tells Gradle not to look up missing dependencies/distributions over the network via their respective mechanisms; it does not "create" cached task outputs for an input key that has never been built. Remote Build Cache does not replace Maven Central/Artifactory either.

### 2.1. Reading task outcomes correctly

| Gradle task outcome | Interpretation |
| --- | --- |
| `SUCCESS` | Task executed successfully, possibly after a cache miss. |
| `UP-TO-DATE` | Gradle sees existing outputs match inputs, so it does not run the task. |
| `FROM-CACHE` | Gradle restores outputs from a build cache entry; the task action does not run. |
| `NO-SOURCE` | Task requires sources but has no matching sources. |
| `SKIPPED` | Task skipped by rule, e.g., `onlyIf { false }`. |
| `FAILED` | Task executed but failed. |

The `clean` task is a distinct task and does not represent cached compilation. When a command runs multiple tasks, inspect the outcome of the **task you intend to measure**, such as `:writeGreeting` or `:compileJava`, rather than reading only `BUILD SUCCESSFUL`.

## 3. How is a build cache key formed?

Gradle does not store entries solely by `task.name`. A cacheable task is identified by a **cache key** derived from components such as:

- **Task implementation** and task action implementations, including their classpath.
- **Names of declared output properties**.
- **Names and values of input properties**.
- **Input files/content fingerprints**, together with path sensitivity/classpath normalization when declared.
- Factors in build logic/plugins/Gradle version that affect how the task executes.

Two tasks with the same name but different source files, Java compiler versions, or plugin implementations **do not share a key by default**. Conversely, identical task input/implementation fingerprints can reuse outputs across different project directories if the task is modeled as **relocatable**.

```text
key = HASH(taskImplementation,
           taskActions,
           inputPropertyNamesAndValues,
           inputFileFingerprints,
           outputPropertyNames,
           relevantClasspathAndTooling)
```

This formula is for understanding only, **not Gradle's exact internal SHA/key serialization algorithm**. Do not compute a SHA of a source file yourself and assume you have reproduced the Gradle build cache key.

### 3.1. Does a cache hit mean the task action runs?

No. On `FROM-CACHE`, Gradle restores outputs without re-running the task action. That is the core benefit, but it requires the task to be **deterministic**, declare **all inputs/outputs**, and not rely on uncached side effects such as sending email, calling a mutating API, or updating a database.

A task that writes a file while also calling an external API **should not simply be annotated with `@CacheableTask`** if the external side effect must happen every time. When the task is restored from cache, the external call will not occur.

## 4. Enabling Gradle Build Cache

**According to Gradle documentation, Build Cache is not enabled by default for ordinary build invocations.** There are three main controls:

Enable for a single run only:

```bash
./gradlew --build-cache :compileJava
```

Enable by default per repository via **`gradle.properties`**:

```properties
org.gradle.caching=true
```

Explicitly disable even when the property is enabled:

```bash
./gradlew --no-build-cache :compileJava
```

The CLI flag applies to that specific invocation; `gradle.properties` sets the default policy so developers and CI do not have to pass `--build-cache` every time. Configuring `buildCache { ... }` in **Settings** determines the local/remote **cache backends**, but declaring a backend by itself **does not replace enabling Build Cache**.

### 4.1. Enabling cache does not force all tasks to be cacheable

A custom `DefaultTask` lacking `@CacheableTask` or an appropriate `outputs.cacheIf(...)` will not become cacheable just because you enabled the flag. Gradle has built-in cacheable task types such as `JavaCompile`, `Test`, `Javadoc`, and several others; many tasks like `Copy`/`Exec`/`JavaExec`/`Jar` are generally not defined as cacheable by default due to their cost/benefit or semantics.

Check the actual task. Do not conclude "the entire build is cached" merely because `--build-cache` appeared on the command line.

## 5. Local Build Cache: minimal configuration

By default, Gradle has **`DirectoryBuildCache`** as its local cache backend, located under **Gradle User Home** (usually `~/.gradle/caches/`, though internal subdirectory names should not be hardcoded). When Build Cache is enabled, the default local backend is already configured; you **do not need** to write `buildCache.local` unless you want to change the directory or read/write policy.

### 5.1. Kotlin DSL: settings.gradle.kts

```kotlin
rootProject.name = "gradle-cache-lab"

buildCache {
    local {
        directory = File(rootDir, ".local-build-cache")
    }
}
```

Place the cache directory **outside `build/`** so `clean` does not delete it; `.local-build-cache` at the repository root is convenient to observe in the lab. Add to **`.gitignore`**:

```gitignore
.gradle/
.local-build-cache/
build/
**/build/
```

**Caution:** In production repositories, using the default Gradle User Home or a team-standardized cache directory avoids creating a large cache per checkout; a local folder at the root is mainly for experimentation and must be ignored from Git.

### 5.2. Groovy DSL: settings.gradle

```groovy
rootProject.name = 'gradle-cache-lab'

buildCache {
    local {
        directory = new File(rootDir, '.local-build-cache')
    }
}
```

Kotlin and Groovy configure the same backend. **Choose only one Settings DSL for a project**; do not place both `settings.gradle` and `settings.gradle.kts` side by side assuming Gradle will merge them.

### 5.3. What do local enabled and push mean?

Per the `DirectoryBuildCache` API:

- `enabled`: allows **reading/reusing** from the cache backend.
- `push`: allows **writing/storing** new cache entries into the backend when it is enabled.

By default, **local cache enabled and push are enabled**; remote usually has **push disabled**. To make the local cache **read-only**, you can set `push=false` per the supported DSL/Gradle version. If `enabled=false`, it cannot be used for reads/hits; writing also makes no sense.

Concrete configuration for a read-only local cache (Groovy, alternative configuration fragment):

```groovy
buildCache {
    local {
        directory = new File(rootDir, '.local-build-cache')
        enabled = true
        push = false
    }
}
```

This is a specialized policy, **not the recommended default configuration for all developers**. If you are learning cache hits, keep local push at its default so the first run can store an entry.

### 5.4. Directory and cleanup

The local cache can grow with the number of cacheable task fingerprints. Gradle periodically cleans up entries unused for a period of time to save disk space. In current Gradle releases, **Gradle User Home cleanup** provides a mechanism to configure retention duration via init scripts/`caches` settings; do not insert cleanup lines that do not exist in your version's API into `build.gradle.kts`.

With a custom cache directory, do not delete it arbitrarily while Gradle is running. Manage disk space, retention, backup policies, and CI workspace cleanup. Remote caches have lifecycle/eviction managed by the backend/server, not by local cleanup policies.

## 6. Runnable demo: cacheable Java 17 task + Java application

This lab uses a Gradle project and a small **`buildSrc`** to hold the Java task type. `buildSrc` supplies the build logic classpath and is **not a runtime dependency of the app**. The custom task uses the Gradle API, so it compiles via Gradle; the Java 17 application below can be compiled independently with `javac`.

### 6.1. Project structure

```text
gradle-cache-lab/
├── settings.gradle.kts
├── gradle.properties
├── .gitignore
├── build.gradle.kts
├── buildSrc/
│   ├── build.gradle.kts
│   └── src/main/java/demo/cache/WriteGreetingTask.java
└── src/
    └── main/java/demo/cache/App.java
```

Run the example with a **JDK 17-compatible Gradle Wrapper**, with `gradlew`/`gradlew.bat` and wrapper files generated/committed. If using Java toolchain 17, JDK 17 must be available or configured via Gradle toolchain provisioning. Using a toolchain in the example does not mean the Gradle Wrapper automatically installs a JDK in every environment.

**`gradle.properties`:**

```properties
org.gradle.caching=true
```

**`settings.gradle.kts`:** use the local configuration from section 5.1.

### 6.2. buildSrc/build.gradle.kts

```kotlin
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(gradleApi())
}
```

`gradleApi()` provides classes such as `DefaultTask`, `Property`, `RegularFileProperty`, and task annotations. Maven Central is not needed to resolve an external library for the task in this lab. Gradle manages compiling `buildSrc` before the main build script imports the type.

### 6.3. buildSrc/src/main/java/demo/cache/WriteGreetingTask.java

```java
package demo.cache;

import org.gradle.api.DefaultTask;
import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.CacheableTask;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.OutputFile;
import org.gradle.api.tasks.TaskAction;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

@CacheableTask
public abstract class WriteGreetingTask extends DefaultTask {
    @Input
    public abstract Property<String> getRecipient();

    @OutputFile
    public abstract RegularFileProperty getDestination();

    @TaskAction
    public void writeGreeting() throws IOException {
        String recipient = getRecipient().get().strip();
        if (recipient.isEmpty()) {
            throw new IllegalArgumentException(
                "recipient must not be blank"
            );
        }

        Path output = getDestination().get().getAsFile().toPath();
        Files.createDirectories(output.getParent());
        Files.writeString(
            output,
            "Hello, " + recipient + "!\n",
            StandardCharsets.UTF_8
        );
        getLogger().lifecycle("ACTION_EXECUTED=" + recipient);
    }
}
```

**Why is it cacheable?**

1. `@CacheableTask` **opts in** to task output caching; the annotation is only valid when outputs are genuinely reusable and inputs are completely declared.
2. `@Input Property<String>` includes the `recipient` value in the input fingerprint.
3. `@OutputFile RegularFileProperty` declares the output produced by the task so Gradle can check, store, and restore it.
4. The task writes UTF-8 with a fixed `\n` newline; the output is deterministic given `recipient`.
5. The task action does not read the clock/network/random/hostname, write other files, or need `Project` at execution time.
6. `getLogger().lifecycle("ACTION_EXECUTED=...")` is an **observable marker**: it appears when the action runs and normally does not appear on `UP-TO-DATE` or `FROM-CACHE`.

This is a **Gradle task class**, not a standalone Java standard-library program. You **cannot simply run** `javac WriteGreetingTask.java` without the Gradle API on the classpath. `App.java` below is the standalone Java 17 example with `main`.

### 6.4. Root build.gradle.kts

```kotlin
import demo.cache.WriteGreetingTask

plugins {
    id("java")
    id("application")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.cache.App")
}

tasks.register<WriteGreetingTask>("writeGreeting") {
    group = "build"
    description = "Generate a deterministic text file"

    recipient.set(
        providers.gradleProperty("who").orElse("Gradle")
    )
    destination.set(
        layout.buildDirectory.file("generated/greeting.txt")
    )
}
```

The `writeGreeting` task is a separate task whose output sits under `build/generated/`, so Gradle `clean` can delete the output **without deleting `.local-build-cache/`**. The `gradleProperty("who")` provider lets you change the input via `-Pwho=...`, making it easy to verify that the cache key changes when the input changes.

### 6.5. src/main/java/demo/cache/App.java

```java
package demo.cache;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Hello, Cache!");
    }
}
```

This is Java 17-compatible standard-library source, verifiable with `javac/java` without Gradle:

```bash
mkdir -p manual-out
javac --release 17 -d manual-out src/main/java/demo/cache/App.java
java -cp manual-out demo.cache.App
```

**Exact stdout:**

```text
Hello, Cache!
```

With Gradle:

```bash
./gradlew -q run
```

The application output is still:

```text
Hello, Cache!
```

`run` is a `JavaExec` task and should not be assumed by default to report `FROM-CACHE`. To practice local caching, observe **`writeGreeting`** (annotated with `@CacheableTask`) or the built-in `compileJava` task.

## 7. Verifying the local Build Cache across three runs

From a fresh project where no cache entry exists yet for the task:

### Run A — task action executes

```bash
./gradlew --build-cache writeGreeting --info
```

In a clean environment, task `:writeGreeting` has outcome `SUCCESS` and logs the marker:

```text
ACTION_EXECUTED=Gradle
```

Read the file (Linux/macOS):

```bash
cat build/generated/greeting.txt
```

Exact file stdout:

```text
Hello, Gradle!
```

PowerShell equivalent:

```powershell
Get-Content -LiteralPath build/generated/greeting.txt
```

If the same task key was previously cached, Run A may already be `FROM-CACHE`; to test a cold start, use a **new cache directory** or an isolated environment per policy rather than deleting a developer's global cache.

### Run B — outputs still present, so UP-TO-DATE

```bash
./gradlew --build-cache writeGreeting --info
```

When task inputs/implementation/output file are unchanged, the expected outcome is:

```text
> Task :writeGreeting UP-TO-DATE
```

The task action does not need to run, but this **does not yet prove a cache entry was restored**. This is Gradle's up-to-date check against outputs **still present** on the filesystem.

### Run C — delete outputs with clean, restore from local cache

```bash
./gradlew --build-cache clean writeGreeting --info
```

If an entry was previously written to `.local-build-cache` and inputs have not changed, the expected outcome is:

```text
> Task :writeGreeting FROM-CACHE
```

`clean` deletes the `build/` directory; it does not delete the local cache at `.local-build-cache/` in the lab root. Gradle looks up the cache key and restores `build/generated/greeting.txt` without calling `WriteGreetingTask.writeGreeting()`.

Verify again:

```bash
cat build/generated/greeting.txt
```

File stdout:

```text
Hello, Gradle!
```

**This is a conditional result**, not a guarantee that every machine prints the exact same Gradle task log. If task implementation or Gradle version/inputs change, the entry is evicted, the backend is disabled, or `--no-build-cache` is active, the task can report `SUCCESS` instead of `FROM-CACHE`. The file content written by the Java task must still be right when the build succeeds.

### 7.1. Run D — changing an input forces a new key

```bash
./gradlew --build-cache writeGreeting -Pwho=Team --info
```

On the first run with `who=Team`, the task usually runs with `SUCCESS` because `@Input` changed. The file will contain:

```text
Hello, Team!
```

Then:

```bash
./gradlew --build-cache writeGreeting -Pwho=Team --info
```

If the output still exists, the outcome is `UP-TO-DATE`. If you run `clean` and then `writeGreeting -Pwho=Team`, it can hit `FROM-CACHE` from the entry for the Team input. This is how you test that the **cache key depends on the input**, not merely whether caching exists.

### 7.2. Disabling Build Cache to distinguish behavior

```bash
./gradlew --no-build-cache clean writeGreeting --info
```

Because outputs were deleted and caching is disabled, the action must run again (`SUCCESS`) in the lab instead of restoring a cached output. `--no-build-cache` does not disable up-to-date checks, so if you omit `clean` and outputs still exist, the task can still be `UP-TO-DATE`.

### 7.3. Why not use --rerun-tasks to measure cache hits?

`--rerun-tasks` forces tasks to re-execute instead of relying on normal work avoidance checks. It is suitable for debugging or verifying that a task can run again, **not for measuring cache hits**. To test `FROM-CACHE`, keep the cache backend active and use `clean` or controlled output deletion without combining `--rerun-tasks`.

## 8. Complete Groovy DSL for the same demo

Keep the two Java sources (`WriteGreetingTask.java`, `App.java`) unchanged. Use **`settings.gradle`** instead of `settings.gradle.kts`:

```groovy
rootProject.name = 'gradle-cache-lab'

buildCache {
    local {
        directory = new File(rootDir, '.local-build-cache')
    }
}
```

**`buildSrc/build.gradle`:**

```groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation gradleApi()
}
```

**`build.gradle`:**

```groovy
import demo.cache.WriteGreetingTask

plugins {
    id 'java'
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.cache.App'
}

tasks.register('writeGreeting', WriteGreetingTask) {
    group = 'build'
    description = 'Generate a deterministic text file'
    recipient.set(providers.gradleProperty('who').orElse('Gradle'))
    destination.set(layout.buildDirectory.file('generated/greeting.txt'))
}
```

**`gradle.properties`** and `.gitignore` remain unchanged. The commands `./gradlew --build-cache writeGreeting`, `./gradlew --build-cache clean writeGreeting`, and `./gradlew -q run` have the same semantics. Do not keep both Kotlin and Groovy build scripts in the same Gradle root expecting Gradle to pick the "right" one.

## 9. How does Remote Build Cache differ from local?

**Local cache** works well for reuse on a single developer machine or a CI runner that preserves Gradle User Home. **Remote cache** allows **multiple machines/runners** to look up the same task outputs, yielding major benefits when CI workers are ephemeral or teams have multiple developers.

Model:

```text
            Trusted CI (write/read)
                       |
                       | PUT cache entry if allowed
                       v
           HTTPS Build Cache Server
             /                    \
        GET hit                  GET hit
          /                         \
 Developer A (read-only)       PR CI (read-only)
  local L1 cache                local L1 cache
```

Gradle checks the local cache first; if local misses and remote is enabled, it calls remote. On a remote hit, Gradle stores the retrieved output in the local cache; subsequent builds can hit local without calling remote again. The console task outcome can be `FROM-CACHE` in both cases, so `--info`/Build Scan/server metrics are needed to identify the cache source.

### 9.1. Local/remote lookup order

When Build Cache is enabled and both backends are enabled:

1. Gradle computes the key for a cacheable task.
2. If task outputs are `UP-TO-DATE`, cache lookup can be skipped.
3. If outputs need to be reused, Gradle checks the **local cache** first.
4. On a local miss, it checks the **remote cache**.
5. If remote has an entry, Gradle restores the output and **populates the entry into the local cache**.
6. If no entry exists, the task executes, and eligible outputs are stored in caches with `push=true`.

**Local defaults to push=true; remote defaults to push=false.** This is a sound default: developers do not accidentally push outputs from personal machines to the shared store simply because a cache URL is present.

## 10. Configuring remote HttpBuildCache in Kotlin DSL

This configuration **replaces the local-only `settings.gradle.kts`** from section 5, rather than being a second file. It uses:
- A project-local cache directory for the lab.
- An optional remote URL from the `remoteCacheUrl` Gradle property.
- Username/password from **environment secrets**.
- Remote push only when the `CACHE_PUSH_ALLOWED` environment variable has the exact value `true`.
- HTTPS and the default Gradle trust store; no disabling TLS verification.

**`settings.gradle.kts`:**

```kotlin
import org.gradle.caching.http.HttpBuildCache

rootProject.name = "gradle-cache-lab"

val remoteUrl = providers.gradleProperty("remoteCacheUrl").orNull
val remoteUser = providers.environmentVariable("REMOTE_CACHE_USER").orNull
val remotePassword =
    providers.environmentVariable("REMOTE_CACHE_PASSWORD").orNull

// This variable is only provided in a trusted CI job.
val allowRemotePush =
    providers.environmentVariable("CACHE_PUSH_ALLOWED").orNull == "true"

buildCache {
    local {
        directory = File(rootDir, ".local-build-cache")
    }

    if (!remoteUrl.isNullOrBlank()) {
        remote<HttpBuildCache> {
            url = uri(remoteUrl)
            isPush = allowRemotePush

            if (!remoteUser.isNullOrBlank()
                    && !remotePassword.isNullOrBlank()) {
                credentials {
                    username = remoteUser
                    password = remotePassword
                }
            }
        }
    }
}
```

**Runnability of the example:** When `remoteCacheUrl` is not set, only the local cache is used and no network calls are made to remote. When a URL is provided, it must point to **a real remote Gradle Build Cache HTTP backend**, not a blank web directory. If the server requires Basic Auth, both environment credentials must be supplied.

**Do not treat `CACHE_PUSH_ALLOWED=true` as proof of a trusted job.** It is merely a **signal** read by the Settings script. In real CI, you must use protected branches/tags, job permissions, approvals, and **server-side write ACLs**, rather than letting an untrusted PR set an env var and have the server accept PUTs.

### 10.1. Developer pull-only invocation example

Once a backend URL is available and access is granted:

```bash
./gradlew -PremoteCacheUrl=https://cache.example.org/cache/ \
  --build-cache clean writeGreeting
```

`cache.example.org` is only an **illustrative HTTPS address placeholder**, not a pre-existing server. To run the lab offline/locally, **omit `-PremoteCacheUrl=...`**; without the URL, remote is not configured.

Credentials should be passed via environment/secret manager, such as CI variables named `REMOTE_CACHE_USER` and `REMOTE_CACHE_PASSWORD`. **Do not write passwords directly into committed `settings.gradle.kts`, `gradle.properties`, or command-line output.**

### 10.2. Trusted CI remote push

In trusted CI with upload privileges, the environment is granted **`CACHE_PUSH_ALLOWED=true`** and write credentials; run the same `./gradlew --build-cache ...`. If only reads are needed, leave this variable unset or different from `true`.

With server-side ACLs in place:
- **Trusted main/release CI**: allowed GET + PUT.
- **Developers and untrusted PR CI**: GET only, no PUT.
- **Unknown external jobs**: no credentials or restricted namespace.
- **Secrets**: supplied by CI secret manager, never entering pull request code/logs.

### 10.3. Concise Kotlin configuration for an internal backend without Basic Auth

If a test environment has a backend already protected at the network layer and does not use Basic Auth, the minimal configuration only needs:

```kotlin
import org.gradle.caching.http.HttpBuildCache

buildCache {
    remote<HttpBuildCache> {
        url = uri("https://cache.example.org/cache/")
        isPush = false
    }
}
```

This is a **snippet to add to an appropriate Settings file**, not advice to allow public anonymous GET/PUT. In production, server-side authentication + authorization are still recommended. It can be protected with mTLS/reverse proxy/compatible ACLs if infrastructure uses another mechanism.

## 11. Configuring remote cache in Groovy DSL

Use the following content instead of the local-only `settings.gradle`:

```groovy
import org.gradle.caching.http.HttpBuildCache

rootProject.name = 'gradle-cache-lab'

def remoteUrl = providers.gradleProperty('remoteCacheUrl').orNull
def remoteUser = providers.environmentVariable('REMOTE_CACHE_USER').orNull
def remotePassword =
    providers.environmentVariable('REMOTE_CACHE_PASSWORD').orNull

def allowRemotePush =
    providers.environmentVariable('CACHE_PUSH_ALLOWED').orNull == 'true'

buildCache {
    local {
        directory = new File(rootDir, '.local-build-cache')
    }

    if (remoteUrl) {
        remote(HttpBuildCache) {
            url = uri(remoteUrl)
            push = allowRemotePush

            if (remoteUser && remotePassword) {
                credentials {
                    username = remoteUser
                    password = remotePassword
                }
            }
        }
    }
}
```

Comparison:
- Kotlin: `remote<HttpBuildCache> { ... }` and `isPush = allowRemotePush`.
- Groovy: `remote(HttpBuildCache) { ... }` and `push = allowRemotePush`.
- Both: `url` is the remote cache URL; `credentials` uses username/password when the backend requires authentication.
- Both preserve default local cache push; remote push is controlled by a trusted environment variable.

### 11.1. Where does configuration belong?

**Build Cache backend configuration belongs in Settings**, not `repositories { ... }` of `build.gradle.kts`. Different DSL blocks serve distinct purposes:

```kotlin
repositories {
    mavenCentral() // Where dependencies are resolved.
}
```

```kotlin
buildCache {
    local { ... }           // Where Gradle reads/stores task outputs.
    remote<HttpBuildCache> { ... }
}
```

Do not set `remoteCacheUrl` to a Maven repository URL or randomly add Maven `credentials` to the build cache block. The HTTP Build Cache API expects **GET/PUT entries by cache keys**, not a Maven GAV/POM layout.

## 12. What must the remote HTTP backend support?

Gradle `HttpBuildCache` operates via this protocol:
- **GET `<base-url>/<cache-key>`**: when an entry exists, returns HTTP `2xx` with the cache entry body.
- **GET 404**: means cache miss, not a task failure.
- **PUT `<base-url>/<cache-key>`**: sends the entry when push is enabled and the backend permits it; HTTP `2xx` indicates successful store.
- **PUT 413 Payload Too Large**: the server may reject entries that are too large; Gradle does not necessarily treat this as a build failure, but the entry will **not be available to subsequent consumers**.
- **401/403**: usually indicates authentication/authorization issues or lack of job permissions.
- **5xx, timeout, reset**: backend/network failure; Gradle has retry/disable-remote-for-invocation logic depending on the error type.

You cannot use a static Nginx file server supporting only GET as a remote Build Cache without a compatible PUT/storage mechanism. You need a proper cache node/backend implementing the API (such as Gradle Build Cache Node/Develocity or a compatible solution).

### 12.1. Redirects and proxies

Gradle docs note `3xx` redirects, but for PUT, **307/308** are the status codes that preserve the PUT method and body while following redirects. Other redirect types can turn the request into GET, so a cache reverse proxy should avoid redirecting PUT with unsuitable codes.

Proxies may cache GETs, block PUTs, limit body sizes, cut off timeouts, or turn trailing-slash URLs into redirects. When testing an endpoint, test **both GET and PUT** with the corresponding credentials/roles, rather than just opening the homepage in a browser.

### 12.2. HTTP expect-continue

A backend can support `Expect: 100-continue` to indicate in advance whether a large payload should be sent. Gradle `HttpBuildCache` provides `isUseExpectContinue` (Kotlin) or `useExpectContinue` (Groovy). It helps when servers frequently reject large entries or redirects, though some proxies do not handle it reliably.

**Optional** setting once the server has been verified:

```kotlin
remote<HttpBuildCache> {
    url = uri("https://cache.example.org/cache/")
    isPush = false
    isUseExpectContinue = true
}
```

Do not enable it blindly assuming it always improves performance; test against the real backend and measure latency.

### 12.3. TLS: do not enable allowUntrustedServer to fix certificate errors

If an `https://` endpoint uses a certificate not yet trusted by the JVM trust store, standard solutions are:
1. Use a certificate with a valid chain and matching hostname.
2. Update the Java trust store or configure a managed trust store.
3. Check reverse proxy/TLS termination.

Gradle provides `isAllowUntrustedServer` and `isAllowInsecureProtocol`, but enabling them can allow man-in-the-middle attacks or cache server impersonation. **Do not include those flags in production examples.** Authenticating the real server is essential because cache entries can contain executable code/artifacts.

## 13. Why is the remote cache a security boundary?

Gradle security guidance emphasizes that **Build Cache entries are not automatically signed or signature-verified by Gradle**. When a job reads outputs from a remote cache, it **trusts the ACL and integrity of the backend itself**. If an untrusted PR has PUT access to the shared cache, an attacker could craft an entry containing malicious compiled classes/artifacts that a trusted job reuses.

**Policies to enforce:**

- Remote backend uses **HTTPS** with a trusted certificate.
- GET/PUT have authentication/authorization, at minimum role-based.
- Only trusted CI jobs may **push** (via protected branches/tags, approvals, server-side ACLs).
- Developers/untrusted PR CI are **pull-only**, or use an isolated cache namespace if the threat model requires it.
- Do not share a write namespace from forks/untrusted branches with release CI.
- Do not cache tasks with secret-dependent outputs or incomplete input declarations.
- Maintain audit/access logs, metrics, and retention controls on the backend.
- Never expose an unprotected remote cache endpoint on the public Internet.

**Speed optimization is not more important than trustworthiness.** A cache hit on poisoned outputs can be far worse than a slow build.

### 13.1. The isPush flag does not replace server-side permissions

Setting `isPush = false` in Settings on developer machines is one layer of defense, but if write credentials are exposed, another process can still issue an HTTP PUT. Therefore, **the backend must reject PUTs from read-only identities**. Even a CI job carrying `CACHE_PUSH_ALLOWED=true` should not have write permissions to every namespace/repository.

### 13.2. Credentials and log hygiene

- Do not hardcode `REMOTE_CACHE_PASSWORD` into Git.
- Do not print secrets to `--info` logs, script `println`, or debug output.
- Do not put tokens in URL query parameters because proxy/server logs can record URLs.
- Do not pass real values via `-PremoteCachePassword=...` on the CLI if process lists or CI logs record command arguments.
- Use a secret manager/masked environment variables, and short-lived credentials if supported by the backend.
- Do not put private tokens into source files or outputs of cacheable tasks; cached outputs can be distributed to other machines.

## 14. Common CI strategy: CI writes, developers read

A practical pipeline can be split into:
- **PR CI:** `./gradlew --build-cache check`, remote pull-only, no write secrets injected.
- **Main/Release CI:** `./gradlew --build-cache clean check`, granted remote push when trusted.
- **Developer:** remote pull-only, local push by default; avoid uploading outputs from unreviewed working trees.
- **Nightly:** measure cache hit/miss rates, refresh verified inputs, check plugin/toolchain compatibility.

Two-tier cache model:

```text
Trusted CI runner #1
  local L1 miss --> compile task --> push remote L2
                              |
                              v
                     Remote shared cache
                              |
                  +-----------+-----------+
                  |                       |
            Developer L1 miss       CI runner #2 L1 miss
                  |                       |
                  +----- GET remote ------+
                           |
                    restore FROM-CACHE
                           |
                   store entry into L1
```

For the cache to be **valuable across machines**, task inputs must be properly configured and normally **relocatable**. Do not implicitly depend on absolute paths, timestamps, hostnames, timezones, random seeds, or undeclared environment variables.

### 14.1. Sequence to verify remote caching across two workspaces

Assuming a real backend `https://cache.example.org/cache/` and two allowed identities:

1. **Trusted CI A:** check out commit X, use pinned Gradle/JDK/plugin versions, enable remote push, run `clean writeGreeting`. Inspect logs/server metrics for the cache PUT and stored entry.
2. **Developer/CI B:** check out the **same source commit X** into a new workspace with an empty local cache, configure remote GET and `isPush=false`, and run the same task with the same `-Pwho=Gradle`.
3. On B, if cache keys match and remote has the entry, `:writeGreeting FROM-CACHE` appears; the output file contains `Hello, Gradle!`.
4. Re-running on B while the output remains yields `UP-TO-DATE`.
5. If outputs are removed with `clean`, B can restore from **local** because the remote entry was copied to local in step 2.

**A very easy measurement mistake:** If B already has a local cache entry, `FROM-CACHE` **does not prove a remote GET occurred**. To test a remote hit, use a **fresh/isolated local cache directory** and check server logs or a Build Scan. Do not wipe a developer's global Gradle User Home to create this test condition.

### 14.2. Separating cache identities by trust level

A remote cache backend can provide:
- Trusted `main` or `release` namespace: CI can PUT; trusted/untrusted consumers can GET according to policy.
- PR experimental namespace: separate write policy, never used as a source for releases.
- Project/repository-specific namespaces if the organization has multiple teams with different ACLs.

The Gradle DSL only knows URLs/cache servers/credentials; **actual namespace isolation is governed by backend/path/account/ACL**. Do not treat distinct cache URL paths as a security guarantee if both URLs map to the same underlying write permissions.

## 15. Custom tasks need proper annotations to be genuinely cacheable

In the lab:
- `@CacheableTask`: allows task output caching.
- `@Input`: scalar/provider input contributing to the key.
- `@OutputFile`: file produced by the task that Gradle must store/restore.
- `RegularFileProperty` and `Property<String>`: lazy configuration, input tracking, and better Configuration Cache compatibility than accessing `Project` directly in the action.

If a custom task has file inputs, use the appropriate property type and **path sensitivity**:

```java
import org.gradle.api.file.ConfigurableFileCollection;
import org.gradle.api.tasks.InputFiles;
import org.gradle.api.tasks.PathSensitive;
import org.gradle.api.tasks.PathSensitivity;

@InputFiles
@PathSensitive(PathSensitivity.RELATIVE)
public abstract ConfigurableFileCollection getSources();
```

This is only an **illustrative snippet adding a getter to a file-processing task type**, not standalone code runnable with `javac` without the Gradle API. `PathSensitivity.RELATIVE` is used when task outputs do not depend on the absolute checkout path, only on relative file paths/contents. If outputs actually depend on absolute file paths, declaring `RELATIVE` causes **false cache hits**; choose normalization matching real semantics.

### 15.1. Tasks that should not be cached

- Tasks that send emails or call services with significant side effects.
- Tasks that upload artifacts/deploy releases where each run must genuinely update remote state.
- Tasks that generate data depending on time/randomness without controlled seeds/clocks.
- Tasks fetching undeclared/non-cacheable secrets or network state.
- Tasks generating outputs containing absolute machine paths to be consumed on other machines.

`@CacheableTask` does not make a task deterministic. If an output depends on hidden inputs, a cache entry can be reused incorrectly, which is more serious than a cache miss.

### 15.2. Output overlap and paths

Do not let two independent cacheable tasks write to the same output file or the same untracked directory. Ambiguous output ownership makes it hard for Gradle to manage up-to-date checks, caching, and restoration. Each task should declare its own output file/directory, e.g., `build/generated/<taskName>/`.

### 15.3. Adding doLast/doFirst to a task can affect the cache key

Gradle includes task action implementations in the cache key. Adding `doLast { println(...) }` to `JavaCompile` or another cacheable task can change the task implementation fingerprint and increase misses. In large build logic, use task types or convention plugins with stable behavior rather than injecting ad-hoc closures into cacheable tasks per module.

## 16. Dependency versions, Gradle version, JDK, and environment

A remote hit only occurs when critical fingerprints match. Common reasons keys differ:

- JDK/compiler/toolchain vendor/version or plugin version changed.
- `buildSrc` or included build logic changed the implementation classpath.
- Gradle Wrapper version changed, altering task API/implementation.
- Java source changes or generated sources changed.
- Annotation processor dependencies/options changed.
- An environment/file input property was configured differently.
- Absolute paths were passed into task inputs instead of normalized paths.
- Build script added different task actions.
- A dynamic dependency version such as `1.+` resolved differently.

**Version catalogs alone do not guarantee identical resolved dependencies**; dependency locking/verification and repository controls are additional layers useful when reproducible builds are required.

### 16.1. Java toolchain in the demo

Root `build.gradle.kts` sets a Java 17 toolchain; `buildSrc` also sets 17. If `buildSrc` compiled classes target Java 17 while the Gradle Daemon runs on an older JVM, plugin/task classes fail to load. Gradle 9.x requires a minimum Java runtime per its compatibility matrix; always check `./gradlew --version` and `javaToolchains`.

Changing the compiler JDK can change the `JavaCompile` task cache key because the compiler toolchain participates in inputs/task behavior. Do not "force a cache hit" by ignoring the compiler version when actual outputs may differ.

### 16.2. Cross-platform cache relocatability

A cache entry from Linux may not be reusable on Windows if:
- Input file paths are normalized inconsistently (slashes, case-sensitivity).
- Task outputs contain absolute Unix paths.
- Compiler/toolchain, OS-specific resources, or line endings differ.
- Tasks invoke native binaries or use platform-dependent flags.

**Do not demand that every task be cross-OS cacheable.** Ensure correctness first; share caches across OSes/architectures only if tasks have well-defined inputs/outputs and relocatability has been tested in practice.

## 17. Build Cache, buildSrc, and composite builds

Gradle docs have a special rule: **included builds** in a composite build normally inherit build cache configuration from the top-level build, and `buildSrc` is treated similarly to an included build. However, **plugin builds** included via `pluginManagement` have an earlier lifecycle, so build cache configuration precedence has exceptions.

Therefore:
- Do not assume `buildSrc/settings.gradle.kts` can effectively override top-level cache policy across every composite invocation.
- If build logic lives in `build-logic` included under `pluginManagement`, verify the behavior of your exact Gradle version.
- Do not modify `buildSrc`/`build-logic` solely to force a remote cache hit when the cause is a differing implementation fingerprint.
- When measuring cache hits across projects, log build logic versions, included build code, and Gradle Wrapper versions.

The official [Gradle Build Cache](https://docs.gradle.org/current/userguide/build_cache.html) documentation has a **Build cache, composite builds and buildSrc** section to check exact precedence.

## 18. Distinguishing build cache misses from configuration cache misses

Example:

```bash
./gradlew --configuration-cache --build-cache clean writeGreeting
./gradlew --configuration-cache --build-cache clean writeGreeting
```

You can observe both at once:
- **Configuration Cache reused**: Gradle does not reconfigure the entire task graph.
- **`:writeGreeting FROM-CACHE`**: the task output is restored from the Build Cache after `clean`.

However, one cache hit does not guarantee the other:
- If the build script changes, the configuration cache is invalidated, yet task outputs can still hit the Build Cache if implementation/inputs have not changed.
- If the configuration cache is reused, yet Java sources change, `compileJava` must re-run and may not find a Build Cache entry.

**The two caching layers are independent in purpose**; do not lump them together as "Gradle cache" when debugging, or you will not know which layer is causing slowness.

## 19. HTTP error handling and fail-open/fail-closed strategies

A remote cache is a performance optimization and should not be a mandatory dependency for correctness of an ordinary build when source/dependency inputs can still be resolved. Gradle includes retry logic for network failures and can disable the remote backend for the remainder of an invocation when the backend fails.

HTTP situations:

| HTTP/phenomenon | Common meaning | How to handle |
| --- | --- | --- |
| GET `200` | Entry exists. | Verify restored outputs/task outcome and backend trust. |
| GET `404` | Normal cache miss. | Task executes itself; if miss is unexpected, compare cache keys. |
| PUT `2xx` | Store accepted by backend. | Check logs/metrics/retention to ensure entries remain usable. |
| PUT `413` | Entry too large. | Backend limits/entry size; do not treat as a future cache hit. |
| `401` | Invalid/missing credentials. | Check secret injection and authentication scheme. |
| `403` | Role lacks PUT/GET permission. | Adjust ACL per trust policy; do not grant write broadly. |
| `5xx`/timeout | Server/proxy/network error. | Check backend health, retry policy, local fallback. |
| TLS trust error | Untrusted certificate/hostname/CA chain. | Fix certificate/trust store; do not disable TLS validation. |
| GET returns wrong/corrupt bytes | Cache storage/proxy corrupted or compromised. | Reject as valid output; investigate cache namespace/ACL. |

Depending on error type and Gradle version, a build may proceed with task execution or fail. **Do not assume every HTTP failure always fails open.** For release/security-sensitive pipelines, you can set specific requirements for a verified cache backend or even avoid remote caching for mandatory execution steps such as signing/publishing.

## 20. Debugging cache misses with --info and caching.debug

### 20.1. Step 1 — verify the task is UP-TO-DATE first

Per the Gradle debugging guide:
1. Run `clean` and the task to generate outputs.
2. Run again without `clean` and without changing sources.
3. Check whether the task output is `UP-TO-DATE`.

If it is not `UP-TO-DATE`, inputs/outputs are likely missing or there is a hidden variable. Remote caching will not solve this root cause.

```bash
./gradlew clean writeGreeting --info
./gradlew writeGreeting --info
```

### 20.2. Step 2 — verify local cache independently

```bash
./gradlew --build-cache clean writeGreeting --info
./gradlew --build-cache clean writeGreeting --info
```

In a stable environment, the first run stores the cache entry and the next can report `FROM-CACHE`. If not, inspect `@CacheableTask`, build cache enabled state, task outputs, and log reasons such as "Caching disabled for task ...".

### 20.3. Step 3 — inspect cache keys and fingerprints

Gradle provides a detailed debug flag:

```bash
./gradlew --build-cache writeGreeting \
  -Dorg.gradle.caching.debug=true --info
```

Output may include "Build cache key for task ...", input file fingerprints, and input property names/values depending on task/Gradle version. Use this log to compare two builds and locate the first differing input hash. **Do not print or send debug logs containing sensitive paths/secrets to public places**; use only in controlled environments.

### 20.4. Step 4 — compare local and remote

If local cache hits but remote does not:
- Is the remote backend URL formatted properly as `https://host/cache/`?
- Is remote enabled? Is Build Cache enabled?
- Does the trusted producer job have `push=true` and write credentials?
- Did PUT return `2xx`, or `401/403/413`?
- Was the entry evicted on the remote?
- Did a local cache hit prevent Gradle from **needing to call remote**, so the server saw no GET?
- Do task implementation/Gradle/JDK/input fingerprints on B differ from A?

To prove a remote hit, use a new/empty local cache and server logs/metrics. Do not delete a user's entire `~/.gradle` as a debugging trick.

### 20.5. Develocity/Build Scan metrics

Build Scan/Develocity can provide:
- Task execution timeline.
- Cache hits/misses, origins, and task avoidance.
- Input fingerprints/task classloader hashes for build comparisons.
- Build time/caching statistics and cache server performance.

This is a supplementary tool; **Build Cache does not require purchasing Develocity**. You can use the standard local/remote Gradle cache backend and `--info`/diagnostic flags to learn or operate at small scale.

## 21. Cache eviction, storage, and operational cost

A cache without retention/quotas grows over time. Appropriate design:
- Local cache: bound entry retention time and disk size/path via Gradle User Home cleanup policy.
- Remote cache: size limits, object retention/eviction, backup strategy, storage latency, and billing.
- Ephemeral CI runners: local caches may be lost after each job; remote cache delivers high value.
- Developer machines: local cache may already be fast enough; remote adds network overhead if hit rate is low.
- Artifact size: not every task output is worth caching; storing a huge output can cost more time in upload/download than recomputing.

**Do not confuse local Build Cache with other directories in `~/.gradle`.** Deleting the entire Gradle User Home can accidentally remove dependency artifacts, downloaded Gradle distributions, caches, and daemon state; manage only the proper cache backend under control.

### 21.1. Network cost and recovery payoff

Remote cache is effective when:

```text
expected saved time from avoided task execution
  > expected cache lookup + download + decompression time
    + infrastructure/maintenance cost
```

A 500 MB remote entry that takes longer to download than a 2-second compilation task brings negative value. Conversely, compiled/test outputs taking several minutes yet compact and widely shared can yield major savings.

Evaluate with data: cache hit rate is **not the sole KPI**; measure total wall-clock build time, CPU time avoided, network bytes, cache server latency, and reliability.

## 22. Frequently asked questions

### 22.1. Do I need to configure local {} manually to start using the cache?

No. Gradle has a built-in local `DirectoryBuildCache` ready to use, though **Build Cache must be enabled** with `--build-cache` or `org.gradle.caching=true`. Writing `local { directory = ... }` is only for changing the location/policy and making it easy to observe in the lab.

### 22.2. Why does re-running a task report UP-TO-DATE instead of FROM-CACHE?

Because the task's outputs are still present and Gradle verified inputs/outputs have not changed. To demonstrate cached output restoration, run `clean` while keeping the local cache intact, rather than `--rerun-tasks`.

### 22.3. Why does it still report SUCCESS after clean?

Possible reasons include no cache entry yet, task not cacheable, changed key, disabled backend, local cache eviction, or missing remote entry. Check `--info` and `-Dorg.gradle.caching.debug=true`; do not diagnose solely from "BUILD SUCCESSFUL" stdout.

### 22.4. Does remote cache automatically push outputs from developers?

Not by default: **remote push is disabled**, while local push is enabled. Remote `isPush/push` must be explicitly configured and the server must grant write access. Only trusted CI should be allowed to PUT.

### 22.5. Does adding a remote URL make every build faster?

Not necessarily. You need cacheable tasks, compatible inputs/implementations, sufficient cache hits, and low network latency. A failing cache server can add overhead. Measure metrics before and after rollout.

### 22.6. Can S3/GCS be used directly instead of HttpBuildCache?

Core Gradle supports a local directory and remote `HttpBuildCache`. For other backends, you need a plugin/custom Build Cache implementation or an HTTP cache service sitting in front of object storage; do not turn `s3://...` into a URL for `HttpBuildCache`.

### 22.7. Should the remote cache be protected even if it only holds intermediate artifacts?

Yes. Cache outputs can be used by Gradle in place of task execution, so malicious/corrupted entries affect downstream builds. Protect URLs, credentials, writable identities, namespaces, and TLS as part of the supply chain.

### 22.8. Can a task without declared outputs be cached?

Task output caching relies on storable/restorable outputs. A task with no declared outputs generally has nothing to cache. A task with side effects and no output files should not be "rescued" with `@CacheableTask`.

### 22.9. Does Build Cache affect Java unit test results?

The `Test` task is cacheable per Gradle task metadata, but a test suite depending on network/time/random/external DB without declared inputs can make cache reuse unsafe. For integration tests with side effects, define appropriate cache invalidation or task inputs rather than indiscriminately treating every test task as cacheable.

### 22.10. Is manually modifying the cache directory safe?

Do not directly edit files inside a Gradle cache. They are managed by key/metadata and cleanup; modifying an entry can cause cache corruption and compromise integrity. Use Gradle APIs/configuration and backend admin tools. To reset, operate on a separate lab cache directory after ensuring no Gradle process is using it.

## 23. Typical errors and troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `--build-cache` enabled but task still `SUCCESS` | No entry yet / key differs / task not cacheable. | Check `--info`, task annotations, and cache key. |
| Second run is `UP-TO-DATE` instead of `FROM-CACHE` | Output still intact. | Use `clean` with a cache directory outside `build/`. |
| `clean` deletes the test cache too | Placed local cache inside `build/`. | Move directory outside `build/` or back to Gradle User Home. |
| Local hit, remote shows no GET | Local takes precedence. | Test with an empty local cache and server metrics. |
| Remote GET works, PUT returns 403 | User role is read-only or `push` disallowed. | Trusted CI gets server write ACL; do not grant to PRs. |
| PUT returns 413 | Server payload size limit. | Adjust policy/object size, reconsider task caching value. |
| HTTPS certificate error | Wrong CA/trust store/hostname. | Fix certificate/trust store; do not enable `allowUntrustedServer`. |
| Remote backend URL set but Gradle does not call it | Build Cache not enabled, local hit, or remote config skipped. | Check Settings, `--build-cache`, and logs. |
| Same Git SHA yet remote miss | Gradle/JDK/plugin/input fingerprint differs. | Compare build cache keys and toolchain/dependency graphs. |
| Windows/Linux cannot share cache | Absolute paths or OS-specific outputs. | `@PathSensitive(RELATIVE)` when semantically valid; test relocatability. |
| Wrong output despite `FROM-CACHE` | Hidden input / poisoned entry / non-deterministic task. | Stop using entry, fix task inputs, and audit remote trust. |
| CI build pulls output from untrusted branch | Shared write namespace and misconfigured ACL. | Separate trust levels; only trusted jobs can PUT. |
| Cache server timeout slows down builds | Network/proxy/backend health. | Metrics/retry/fallback; reduce overhead or temporarily disable remote. |
| Cache grows too large | Improper retention/quota. | Gradle cleanup policy for local; server eviction for remote. |
| `NoSuchMethodError` after changing Gradle | Plugin/buildSrc implementation mismatch, not default cache corruption. | Check Gradle/Plugin versions and stacktrace before deleting caches. |
| `Configuration cache reused` while task is `SUCCESS` | Two caches serve different purposes. | Inspect the Build Cache key independently. |
| Cacheable task writes files outside `@OutputFile` | Undeclared output side effect. | Declare proper outputs or do not cache the task. |
| `run` does not show `FROM-CACHE` | `JavaExec` is generally not cached by default. | Observe `JavaCompile`/custom cacheable task. |
| Build cache hit rate too low | Trivial task work, or inputs/implementation change constantly. | Measure miss reasons; avoid random/timestamp/unstable code. |

## 24. Production configuration checklist

### Task design

- [ ] Which tasks are cacheable? Do they have `@CacheableTask` or an appropriate cache policy?
- [ ] Are inputs/outputs fully declared with no hidden state?
- [ ] Are task outputs deterministic with no significant external side effects?
- [ ] Is file path sensitivity semantically accurate, supporting relocatability where needed?
- [ ] Have `UP-TO-DATE`, `FROM-CACHE`, and input-change misses been tested?
- [ ] Are Java/JDK/Gradle/plugin/dependency versions pinned?

### Local cache

- [ ] Is `org.gradle.caching=true` or `--build-cache` enabled per policy?
- [ ] Does the local cache directory exist/get managed by Gradle, outside `build/` if using a custom location?
- [ ] Are cache entries excluded from Git?
- [ ] Are cleanup/retention configured properly without accidentally deleting the whole Gradle User Home?
- [ ] Was `FROM-CACHE` after `clean` demonstrated in a lab?

### Remote cache

- [ ] Is there a remote Build Cache backend supporting key-based GET/PUT?
- [ ] Does the URL use HTTPS with a trusted certificate and no insecure/untrusted flags enabled?
- [ ] Are authentication and read/write ACLs enforced server-side?
- [ ] Can only trusted CI push, with developers/PRs pull-only?
- [ ] Are namespaces separated by trust boundary/project as needed?
- [ ] Have server metrics/audit/retention/quotas and proxy/redirect/body-size/timeouts been checked?
- [ ] When remote is unavailable, does the workflow degrade intentionally without producing wrong artifacts?

### Observability and maintenance

- [ ] Do you have baselines for no-cache, local hit, and real remote hit?
- [ ] Are Gradle/JDK/cache key/task outcome logs available for debugging?
- [ ] Are secrets kept out of debug logs and cached task outputs?
- [ ] Is cache hit rate measured alongside wall-clock/network costs rather than optimized blindly?
- [ ] Are Configuration Cache, dependency cache, and Build Cache tracked separately?

## 25. Quick reference cheat sheet

| Problem | Solution |
| --- | --- |
| Enable Build Cache once | `./gradlew --build-cache ...` |
| Enable in project | `org.gradle.caching=true` |
| Disable temporarily | `--no-build-cache` |
| Configure backend | `buildCache { ... }` in `settings.gradle(.kts)` |
| Default local cache | `DirectoryBuildCache` in Gradle User Home |
| Custom local cache directory | `local { directory = File(rootDir, ".local-build-cache") }` |
| Remote cache backend | `remote<HttpBuildCache>` (Kotlin) / `remote(HttpBuildCache)` (Groovy) |
| Remote URL | HTTPS endpoint supporting cache-key GET/PUT |
| Remote push Kotlin | `isPush = allowRemotePush` |
| Remote push Groovy | `push = allowRemotePush` |
| Remote credentials | `credentials { username = ...; password = ... }`, sourced from secrets |
| Local hit vs. remote hit | Local is checked first; remote only on local miss |
| Cacheable custom task | `@CacheableTask`, `@Input`, `@OutputFile` |
| `UP-TO-DATE` | Output still present, inputs/outputs unchanged |
| `FROM-CACHE` | Cache entry hit, output restored, action not executed |
| Cache key debug | `-Dorg.gradle.caching.debug=true` and `--info` |
| Cross-machine reuse | Equivalent input fingerprints/classpath, relocatable task |
| Security policy | Trusted CI push, PR/developer pull-only, server ACL/TLS |
| Do not confuse | Build Cache != Configuration Cache != Dependency Cache |

**Conclusion:** Local Build Cache is the simplest way to avoid repeating task execution when outputs have been deleted yet inputs remain identical; remote Build Cache extends that benefit across multiple machines, teams, and CI runners. Enabling caching **does not turn every task into a cacheable task**: correctness comes from declaring complete task inputs/outputs and deterministic behavior. Local/remote configuration belongs in **Settings**; remote caching requires an HTTP cache backend, credentials, and controlled write permissions. Start with a local `SUCCESS -> UP-TO-DATE -> FROM-CACHE` example, then allow **trusted CI** to push while keeping others pull-only, inspect cache keys/misses with diagnostics, and protect the cache as part of your supply-chain infrastructure.

### Official documentation

- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): enabling, local `DirectoryBuildCache`, remote `HttpBuildCache`, load/store ordering, credentials, composite builds.
- [Gradle — Build Cache Concepts](https://docs.gradle.org/current/userguide/build_cache_concepts.html): cache keys and reproducible/relocatable task outputs.
- [Gradle — Debugging Build Cache Misses](https://docs.gradle.org/current/userguide/build_cache_debugging.html): incremental/up-to-date, caching debug fingerprints, task implementation.
- [Gradle — Task Output Caching](https://docs.gradle.org/current/userguide/build_cache.html#sec:task_output_caching): `@CacheableTask` and task inputs/outputs.
- [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html): remote cache ACLs, TLS, untrusted PR risks, and cache poisoning.
- [Gradle — HttpBuildCache API](https://docs.gradle.org/current/javadoc/org/gradle/caching/http/HttpBuildCache.html): URI, credentials, push, TLS, and expect-continue.
- [Gradle — Gradle-managed Directories and Caches](https://docs.gradle.org/current/userguide/directory_layout.html): Gradle User Home and cleanup/retention.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): distinguishing task output caching from the configuration graph.
- [Gradle — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_build.html): `UP-TO-DATE`, task input/output tracking.
- [Gradle — Build Cache Performance](https://docs.gradle.org/current/userguide/build_cache_performance.html): evaluating impact and cache misses.
