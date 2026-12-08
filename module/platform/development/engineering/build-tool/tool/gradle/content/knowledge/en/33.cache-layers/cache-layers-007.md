# Managing Credentials, Sensitive Data, and Remote Cache Write Permissions in Gradle

## 1. Why is the remote build cache a security boundary?

Gradle Build Cache avoids re-running tasks with identical **declared inputs** by reusing outputs from a previous build. When caching only on a developer's machine, risk stays largely within that account and host. However, a **remote build cache** is shared by many developer machines, CI runners, or pipelines; outputs from one machine become **trusted inputs to another machine**.

For example: CI compiled a JAR and pushed the task output to the remote cache. Another developer or CI job with a matching cache key downloads that JAR and **skips the compilation task**. If an attacker can write forged content into the cache, consuming builds risk using bytes not produced by the corresponding source code. That is **cache poisoning**, which can become an injection vector into artifacts and the software supply chain.

Another risk: a task output might contain generated config files with API keys, passwords, private keys, access tokens, certificates, or customer data. If that output is cached and shared, sensitive data can leave the runner and land on other consumers' machines.

**Three core principles:**

1. **Credentials** to connect to the cache must come from a secure secrets store, never from Git, build scripts, or easily logged command lines.
2. **Only genuinely trusted builds may PUSH** to the remote cache; `isPush` in Gradle is merely a client-side control, **server-side ACLs are the mandatory enforcement boundary**.
3. **Never cache task outputs containing secrets**, even when connections use HTTPS and cache keys are computed from inputs.

### 1.1. Cache flow model

```text
                     TRUSTED CI (main/release)
                             |
                  HTTPS + write credential
                             |
                      GET + PUT
                             |
                             v
               REMOTE BUILD CACHE SERVER
                namespace: trusted-builds
                             ^
                             |
                  HTTPS + read credential
                             |
                +------------+-----------+
                |                        |
                v                        v
           Developer                 CI verify
         can read cache            read-only job
         NO PUT permission        NO PUT permission


       UNTRUSTED PR / FORK / EXTERNAL RUNNER
                             |
               isolated cache / no cache
        (not sharing namespace with trusted cache)
```

This diagram is a **recommended policy**, not a capability automatically enforced by Gradle. The server must enforce read/write permissions and namespaces; Gradle settings must also restrict uploads. For untrusted environments, even **READ** access to a trusted cache may be inappropriate if cached outputs expose proprietary code or sensitive artifacts.

## 2. Distinguishing Gradle's cache layers before discussing secrets

Gradle has multiple cache types serving different purposes:

| Layer | What does it store? | Typical scope | Security concern to remember |
| --- | --- | --- | --- |
| **Local Build Cache** | Eligible task outputs/artifact transforms | Gradle User Home or custom directory | Can retain sensitive output files on disk |
| **Remote Build Cache** | Task outputs shared across builds/machines | Cache server over HTTP(S) | Poisoning, write permissions, read permissions, sensitive contents |
| **Configuration Cache** | State/task graph from configuration phase | `.gradle/configuration-cache` | Can serialize secrets inside task state; encrypted on disk by Gradle yet still needs ACLs |
| **Dependency Cache** | Downloaded JARs, POMs, and metadata | Gradle User Home | Package provenance, dependency verification, and repository trust |
| **Incremental task state / up-to-date** | Snapshots of inputs/outputs verifying prior runs | Build-local state | Not a remote shared artifact cache |
| **Daemon/process memory** | State of running Gradle JVM and plugins | Gradle runtime | Secrets in memory/logs; distinct from cache files |

**Remote Build Cache is not Configuration Cache**: Build Cache holds task outputs, whereas Configuration Cache holds configuration results to avoid reconfiguring the build. Protecting one layer does not automatically protect the other.

### 2.1. `UP-TO-DATE` vs. `FROM-CACHE`

When running:

```bash
./gradlew generateGreeting --build-cache --console=plain
```

Gradle may report:

- `SUCCESS` or just the task name: the task executed its action.
- `UP-TO-DATE`: current workspace outputs and inputs still match per Gradle's checks.
- `FROM-CACHE`: task skipped its action and outputs were restored from Build Cache.
- `NO-SOURCE`, `SKIPPED`, or non-cacheable task: other statuses to interpret per task.

A task reporting `UP-TO-DATE` **does not prove** the remote cache is working. To observe `FROM-CACHE`, a valid entry must exist and local outputs must be absent, usually verified via controlled tests rather than deleting the entire Gradle User Home.

### 2.2. Gradle Build Cache must be enabled

Depending on configuration, caching may not be enabled yet. Use either approach:

```bash
./gradlew build --build-cache
```

or in a secret-free `gradle.properties`:

```properties
org.gradle.caching=true
```

`--no-build-cache` disables Build Cache for that invocation. Having `buildCache { remote<...> { ... } }` configured in settings **does not mean every task is cacheable** or that Build Cache is always enabled.

## 3. How reading and writing the remote HTTP build cache work

With an HTTP remote Build Cache, Gradle uses an endpoint serving cache entries identified by **cache key**. In the default model:

- To look up an entry, the client sends **GET** to a path ending with the cache key.
- To store an entry, the client sends **PUT** with the cache payload.
- The server allows/denies GET/PUT per auth, ACLs, quotas, storage policy, and namespace.
- If the local cache has a matching entry, Gradle normally uses local before trying remote.
- If a valid remote entry is fetched, Gradle can save it into the local cache for faster subsequent access.

### 3.1. Two control axes

| Property | Meaning | Notes |
| --- | --- | --- |
| `enabled` / `isEnabled` | Allows a cache backend to be used | Enabling a backend does not guarantee all tasks are cacheable |
| `push` / `isPush` | Client may upload outputs to the backend | **Does not replace server-side ACLs** |
| `url` | Remote cache HTTP(S) endpoint | Never place credentials in the URL |
| `credentials` | Client authentication to the server | HTTP Basic Authentication in `HttpBuildCache` |
| `isAllowUntrustedServer` | Disables certificate trust verification | **Never enable in production** |
| `isAllowInsecureProtocol` | Allows unencrypted HTTP on supported versions | **Never enable for caches holding real artifacts/secrets** |

By default, remote caches usually have **push disabled**. In a sound security architecture, developers and PR CI remain pull-only even when allowed to read the cache safely, while trusted CI holds a separate write identity.

### 3.2. HTTP statuses and server errors

Relevant statuses:

- `200` / `2xx` on GET: server returned cache bytes.
- `404` on GET: no entry yet; task can execute and optionally store per policy.
- `200` / `201` / `204` on PUT: backend accepted the entry.
- `401`: client failed valid authentication.
- `403`: identity lacks permission, e.g., developer cannot PUSH.
- `413`: entry exceeds server upload limit; Gradle handles oversized entries specially.
- `5xx` or timeout: server/network error; can cause the remote cache to be skipped/disabled for the rest of the build.

Do not treat HTTP `404` as a critical build failure: a normal cache miss occurs whenever no output has been stored for that key yet. Conversely, `403 PUT` on trusted CI signals an ACL or credential issue requiring investigation; never grant broad write permissions just to silence the error.

## 4. Designing READ and WRITE permissions by trust level

A baseline system should have **two credential identities**:

1. **Reader**: allowed to download cache entries via GET; no PUT, DELETE, or admin rights.
2. **Writer**: issued only to reviewed/approved trusted CI jobs, with PUT rights inside a controlled namespace.

Depending on the server, a third **admin/operator** identity may manage users, namespaces, retention, and audit logs; never supply this credential to ordinary Gradle builds.

### 4.1. Reference permission matrix

| Build type | Read trusted cache | Write trusted cache | Reason |
| --- | --- | --- | --- |
| Internal developer on managed workstation | Optional, if outputs are non-sensitive | **No** | Prevents cache pollution from workstations |
| Internal pull-request CI | Only if trust policy permits | **No** | PR code may alter task implementations/inputs |
| Untrusted fork/PR CI | **No**, or isolated cache | **No** | Prevents both poisoning and data exposure |
| Trusted main-branch CI after review | Yes | Yes, with dedicated write token | Trusted source of outputs |
| Approved trusted release CI | Yes | Yes, per policy | Can produce canonical cache entries |
| Monitoring service account | Metadata/metrics only if needed | No | Principle of least privilege |
| Cache server administrator | Per operational duties | Per operational duties | Never pass admin tokens into builds |

**A build does not become trustworthy merely because an environment variable is named `CI=true`.** PR CI also has `CI=true`; an attacker can modify scripts to set env vars or issue HTTP PUTs directly if the server grants access. Therefore:

- Gradle side: `isPush` defaults to `false`, enabled only by trusted pipelines.
- CI side: inject **write credentials** only into protected/verified jobs and refs.
- Server side: enforce permissions **per authenticated identity** and namespace without blindly trusting clients.
- Repository side: protected branches, required reviews, trusted runner images, and restricted third-party workflow permissions.

### 4.2. Avoiding shared namespaces across differing trust levels

If an untrusted PR can write to the same namespace as main/release builds, cache poisoning can trick trusted builds into downloading malicious outputs. Even if PRs only read, a cache holding compiled proprietary code or generated configurations can suffer exfiltration.

Options:

- Do not grant remote cache access to untrusted builds.
- Use a separate namespace/server for untrusted PRs and block pushing into trusted namespaces.
- Separate caches for confidential projects and public projects.
- Enable shared remote caching only after reviewing which task outputs may be shared.

Never use **client-supplied cache key prefixes or branch variables** as the sole security control; the server must authenticate identities and enforce namespace access.

## 5. Secure Kotlin DSL configuration for remote HTTP cache

The remote Build Cache is configured in **`settings.gradle.kts`**. The example below reads the endpoint and credentials from externally supplied environment variables, enforces HTTPS, and enables `isPush` only when the environment is marked as a trusted writer.

**File `settings.gradle.kts`, production-oriented approach:**

```kotlin
import org.gradle.caching.http.HttpBuildCache

rootProject.name = "cache-secure-example"

val cacheUrl = providers.environmentVariable("GRADLE_CACHE_URL")
val cacheUser = providers.environmentVariable("GRADLE_CACHE_USER")
val cachePassword = providers.environmentVariable("GRADLE_CACHE_PASSWORD")

// Only release/main protected CI may be granted this variable.
// Never use this variable as a substitute for cache-server ACLs.
val allowCachePush = providers.environmentVariable("GRADLE_TRUSTED_CACHE_PUSH")
    .map { it == "true" }
    .getOrElse(false)

buildCache {
    local {
        isEnabled = true
        isPush = true
    }

    if (cacheUrl.isPresent) {
        val endpoint = uri(cacheUrl.get())

        require(endpoint.scheme.equals("https", ignoreCase = true)) {
            "Remote cache endpoint must use HTTPS"
        }
        require(endpoint.userInfo == null) {
            "Do not embed credentials in the cache URL"
        }
        require(cacheUser.isPresent && cachePassword.isPresent) {
            "Remote cache credentials must be provided together"
        }

        remote<HttpBuildCache> {
            url = endpoint
            isEnabled = true
            isPush = allowCachePush

            credentials {
                username = cacheUser.get()
                password = cachePassword.get()
            }
        }
    }
}
```

Key points:

- If `GRADLE_CACHE_URL` is absent, the build **does not configure remote**, yet the local cache still works when Build Cache is enabled.
- `require(HTTPS)` prevents accidentally using an HTTP endpoint that sends credentials where they can be sniffed.
- `require(no userInfo)` forbids URLs embedding `user:password@host`.
- Both credentials must be supplied together when remote is active, preventing unauthenticated requests from silently falling back to a public cache.
- `isPush` defaults to `false` when `GRADLE_TRUSTED_CACHE_PUSH` is absent.
- The reader account must have **no PUT permission** on the server, even if someone sets `GRADLE_TRUSTED_CACHE_PUSH=true`.
- The writer account is injected only into protected CI jobs, never handed to developers or PR forks.

**Important security scope:** Values must come from a CI secret manager or secure environment. The Provider API avoids hardcoding, yet because `HttpBuildCache.credentials` are configured in settings, values can still materialize during configuration; **do not claim that using `Provider` automatically guarantees secrets never enter memory/caches/logs**. You must still protect file permissions and configuration caches per section 12.

### 5.1. Supplying environment variables per build type

**Developer machine, read-only (describing variable names; do not print values):**

```text
GRADLE_CACHE_URL=https://cache.example.org/gradle/trusted/
GRADLE_CACHE_USER=<reader-account-from-secret-store>
GRADLE_CACHE_PASSWORD=<reader-secret-from-secret-store>
GRADLE_TRUSTED_CACHE_PUSH  [unset]
```

**Trusted protected CI build:**

```text
GRADLE_CACHE_URL=https://cache.example.org/gradle/trusted/
GRADLE_CACHE_USER=<writer-service-account>
GRADLE_CACHE_PASSWORD=<writer-secret-from-ci-secret-store>
GRADLE_TRUSTED_CACHE_PUSH=true
```

Angle brackets describe **the kind of data supplied by a secret store**, not usable sample credentials. `example.org` is an example domain, not a real endpoint. Never commit or paste real passwords into docs or task outputs.

**Never ship both reader and writer secret pairs in the same file to all developers** relying solely on `isPush=false`; once a user or attacker holds the write credential, they can send HTTP PUT requests directly outside Gradle.

### 5.2. Note on `CI` and branch names

A minimal example in Gradle docs may use `System.getenv().containsKey("CI")` to decide `isPush`. That is a **configuration illustration**, not a complete security authorization mechanism: many PR jobs also set `CI`. Use protected pipeline contexts with approvals, trusted runners, secret injection, and server ACLs. If checking branch variables, rely on CI-verified branch/ref sources and policies preventing untrusted code from elevating itself.

## 6. Equivalent Groovy DSL

If the project uses `settings.gradle`:

```groovy
import org.gradle.caching.http.HttpBuildCache

rootProject.name = 'cache-secure-example'

def cacheUrl = providers.environmentVariable('GRADLE_CACHE_URL')
def cacheUser = providers.environmentVariable('GRADLE_CACHE_USER')
def cachePassword = providers.environmentVariable('GRADLE_CACHE_PASSWORD')

def allowCachePush = providers.environmentVariable('GRADLE_TRUSTED_CACHE_PUSH')
    .map { it == 'true' }
    .getOrElse(false)

buildCache {
    local {
        enabled = true
        push = true
    }

    if (cacheUrl.present) {
        def endpoint = uri(cacheUrl.get())

        assert endpoint.scheme.equalsIgnoreCase('https') :
                'Remote cache endpoint must use HTTPS'
        assert endpoint.userInfo == null :
                'Do not embed credentials in the URL'
        assert cacheUser.present && cachePassword.present :
                'Both credentials must be provided'

        remote(HttpBuildCache) {
            url = endpoint
            enabled = true
            push = allowCachePush

            credentials {
                username = cacheUser.get()
                password = cachePassword.get()
            }
        }
    }
}
```

This is an **alternative** to the Kotlin DSL settings, not meant to run side by side. In production, prefer `if (...) throw new GradleException(...)` rather than relying solely on Groovy `assert` if environments might alter assertion behavior. Policies must still be enforced at the cache server.

### 6.1. Storing credentials in Gradle User Home

Gradle allows external properties, such as in **`GRADLE_USER_HOME/gradle.properties`** with restricted access permissions:

```properties
cacheUser=the-reader-identity-from-secret-manager
cachePassword=the-reader-secret-from-secret-manager
```

These placeholder values only describe the content type, not working credentials. Replace them with real secrets from **your user secret manager**, lock down file permissions, and keep the file out of Git.

To read properties instead of env vars:

```kotlin
val cacheUser = providers.gradleProperty("cacheUser")
val cachePassword = providers.gradleProperty("cachePassword")
```

If using the settings snippet in section 5, **replace just those two provider declarations** rather than defining duplicate variables with the same name. Storing credentials in Gradle User Home is recommended by Gradle for many developer scenarios; on ephemeral CI runners, secret environment injection or credential managers are usually more suitable.

### 6.2. Named repository credentials API differs from cache

Some Gradle repository declarations support `credentials(PasswordCredentials::class)` and automatically look up properties prefixed with the repository name. That is a **convenience mechanism for dependency/publishing repositories**, and should **not be assumed** to work identically for every `HttpBuildCache` declaration.

For remote HTTP build caches, use the `HttpBuildCache.credentials { ... }` API per documentation unless a specific cache backend/plugin documents a different credential abstraction.

## 7. HTTPS, certificate trust, and transport protection

`HttpBuildCache` can connect over HTTPS. A secure deployment should:

- Use valid TLS on the endpoint.
- Maintain a valid trust chain to a trusted certificate authority.
- Manage certificate rotation and expiry.
- Never put passwords in URLs or query parameters.
- Never send cache credentials over unencrypted HTTP.
- Restrict proxy logging of `Authorization` headers.
- Restrict endpoint access outside authorized networks where appropriate.
- Ensure the server verifies identities and PUT/GET permissions.

### 7.1. Never enable `isAllowUntrustedServer` to silence certificate errors

Gradle offers an option to waive trusted server certificate requirements. **Never use this option in production**: an attacker on the network path can impersonate the server, return malicious cache bytes, or harvest credentials.

When facing certificate errors:

1. Check the hostname in the cache URL against the certificate's subject/SAN.
2. Check the certificate chain, intermediate CAs, and expiry.
3. Configure the Java runtime truststore or internal CA properly.
4. If behind a corporate TLS-inspection proxy, verify policies and trusted certificates.
5. Test GET using appropriate tools without printing credentials.
6. Reconnect only after trust is properly restored.

Never disable certificate verification as a first step.

### 7.2. HTTPS does not protect contents from server operators

HTTPS protects data **in transit**, not making cached contents confidential from server administrators or authorized cache readers. If an output file holds a secret, even a completely valid HTTPS connection can distribute that secret across many machines.

Therefore, combine **TLS + access controls + restricting cacheable data**.

## 8. Harm of cache poisoning and why untrusted PUSH must be blocked

The remote cache is designed to reuse bytes produced from task inputs. If someone with write permission to the cache server injects a wrong payload under an entry's key, other builds can consume those bytes while skipping task execution.

Risk example:

```text
Untrusted PR modifies task/build logic
        |
        v
Pushes crafted bytes into shared cache namespace
        |
        v
Trusted CI looks up matching cache key
        |
        v
Downloads output without executing compiler task
        |
        v
Package/release may include malicious bytes
```

This is a **threat model**, not an attack guide. Defensive policies:

1. Keep writer tokens exclusively on trusted main/release CI.
2. Have the server reject PUTs from reader credentials.
3. Never share a trusted cache namespace with untrusted jobs.
4. Never give fork PRs read access to secret caches or write access to trusted caches.
5. Even trusted CI must verify dependencies, Wrapper, plugins, and runner images.
6. Monitor audit logs, metrics, PUT rates, unexpected identities, and cache key distributions.
7. Maintain the ability to disable/quarantine namespaces if poisoning is suspected.

**Critical note from the Gradle security guide:** Build Cache does not currently sign/verify each cache entry cryptographically end-to-end. Trust in cached outputs relies heavily on **server-side write access controls**. Never equate transport/technical integrity checksums with cryptographic verification of who generated the bytes.

### 8.1. Why is `isPush=false` insufficient?

A developer with `isPush=false` will not trigger Gradle client uploads normally, yet:

- If they already possess a **write credential** on their machine, they can use another HTTP client.
- If an untrusted PR has a write secret, PR code can execute arbitrary commands and use the token.
- If the server accepts unauthenticated PUTs, the client-side Gradle flag cannot stop outsiders from uploading.
- If a cache namespace allows multiple untrusted groups to write, one group's outputs can be consumed by another.

Thus both **client settings and server enforcement** are needed; protecting write credentials is foundational.

## 9. Which task outputs must never enter a shared cache?

Do not cache outputs containing or risking exposure of sensitive data, unless covered by an explicitly approved data-protection design.

Outputs requiring special caution:

- `.env` files with access tokens, passwords, or authenticated service endpoints.
- Generated configuration files containing private credentials.
- JWTs, OAuth refresh/access tokens.
- Private signing keys, keystores, passphrases.
- Production database connection files or API access tokens.
- Customer data, PII, or confidential business data.
- Reports containing log lines/headers with `Authorization` values.
- Packaged binaries with embedded secrets or restricted proprietary content.
- Test snapshots generated from confidential data.
- Other outputs from which sensitive data can be inferred.

### 9.1. Rules for deciding if a task can be cached

A task is a good candidate only if:

1. Outputs depend solely on **complete declared inputs**.
2. Outputs are deterministic/reproducible for the same inputs.
3. Outputs can be safely reused in another environment when cache keys match.
4. Inputs/outputs are free of time, machine-specific state, or undeclared hidden environment dependencies.
5. Outputs contain no secrets or non-shareable data.
6. The task type is properly marked cacheable by Gradle/plugin APIs; custom tasks are not cacheable automatically.
7. Task version/implementation is properly included in the cache key by Gradle.
8. Tests observe `FROM-CACHE` and verify the restored contents.

**Having `@CacheableTask` does not guarantee safety.** The annotation is merely opt-in; the author remains responsible for inputs, outputs, and content security.

### 9.2. Do not treat hashing a secret as comprehensive protection

Passing a secret directly into `@Input` or a custom task input so the cache key varies causes Gradle to hash/fingerprint it. That **does not solve the problem** if the output itself still contains the secret and gets uploaded to a remote cache.

Additionally, debug logging such as `org.gradle.caching.debug=true` can expose metadata about input names/hashes/cache keys and should be restricted in environments handling secrets. Never print raw secrets in `println`, stacktraces, or build scans.

When a secret influences output bytes, the default solution is **not caching that task** or redesigning it to split secret-using steps from cacheable outputs—never merely hashing the secret and enabling shared caching.

### 9.3. Separating public tasks from secret-requiring tasks

Good pattern:

```text
Compile/generate deterministic public artifact
         |
         v
Cacheable task (outputs safe to share)
         |
         v
Sign/publish/upload/deploy using secret
         |
         v
Non-cacheable sensitive task, protected CI only
```

Never let signing keys or deployment tokens flow into JARs/resources or cached files. If a signing task produces signed outputs with special release provenance requirements, govern it under dedicated pipeline/company rules rather than shared-caching it like compile outputs.

## 10. Safe hands-on lab: testing local Build Cache before configuring remote

This lab requires **no server, no credentials, and sends no files over the network**. It demonstrates a clean cacheable task before moving on to remote policies.

Prerequisites: JDK 17+, compatible Gradle Wrapper; if no Wrapper exists yet, install a compatible Gradle to generate `gradle wrapper` once.

### 10.1. Directory structure

```text
cache-security-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── src/main/java/demo/ReadGreeting.java
├── local-task-cache/      (created by Gradle when running; do not commit)
└── build/                 (created by Gradle when running)
```

### 10.2. Local-only settings

**File `settings.gradle.kts`:**

```kotlin
rootProject.name = "cache-security-lab"

buildCache {
    local {
        // Keep cache separate from build/ so clean does not delete it.
        directory = File(rootDir, "local-task-cache")
        isEnabled = true
        isPush = true
    }
}
```

With no `remote` block, only the local cache exists. `directory` sits outside `build/` so `clean` deletes outputs while preserving cache entries.

Use `--build-cache` to enable caching per run. In other projects you can enable `org.gradle.caching=true`, though the lab uses the CLI flag for clearer observation.

### 10.3. A custom task with proper inputs/outputs and cacheability

**File `build.gradle.kts`:**

```kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

plugins {
    base
}

@CacheableTask
abstract class GenerateGreeting : DefaultTask() {
    @get:Input
    abstract val message: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val file = outputFile.get().asFile
        file.parentFile.mkdirs()
        file.writeText(message.get() + "\n", Charsets.UTF_8)
        logger.lifecycle("Generated greeting file")
    }
}

tasks.register<GenerateGreeting>("generateGreeting") {
    message.set("Hello, Gradle cache!")
    outputFile.set(layout.buildDirectory.file("generated/greeting.txt"))
}
```

Explanation:

- `@CacheableTask` marks the task type as a candidate for output caching.
- `@get:Input` declares the value affecting the file contents.
- `@get:OutputFile` declares the output file.
- `@TaskAction` writes the file with deterministic bytes for the same inputs.
- `message` contains no secrets; the output is just a public phrase.
- `plugins { base }` provides the `clean` task to delete `build/`.
- The code creates no credentials, contacts no servers, and writes no personal data.

`file.writeText(..., Charsets.UTF_8)` produces a line ending with a newline; identical inputs yield deterministic outputs. For complex tasks with file inputs, apply `@PathSensitive(PathSensitivity.RELATIVE)` or proper normalization so the cache can be reused across workspaces.

### 10.4. Java 17 checking output content

**File `src/main/java/demo/ReadGreeting.java`:**

```java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ReadGreeting {
    private ReadGreeting() {
    }

    public static void main(String[] args) throws IOException {
        Path path = Path.of("build", "generated", "greeting.txt");
        String content = Files.readString(path, StandardCharsets.UTF_8);
        System.out.print(content);
    }
}
```

This is a standalone Java 17 program run via `javac`/`java` to read the Gradle task's output. It is **not the Java code for the custom Gradle task**: Kotlin DSL already defined the task in the build script.

### 10.5. Running the local cache test

Linux/macOS from the `cache-security-lab` directory:

```bash
./gradlew generateGreeting --build-cache --console=plain
./gradlew clean generateGreeting --build-cache --console=plain
mkdir -p build/demo-classes
javac -d build/demo-classes src/main/java/demo/ReadGreeting.java
java -cp build/demo-classes demo.ReadGreeting
```

Windows PowerShell:

```powershell
.\gradlew.bat generateGreeting --build-cache --console=plain
.\gradlew.bat clean generateGreeting --build-cache --console=plain
New-Item -ItemType Directory -Force build\demo-classes | Out-Null
javac -d build/demo-classes src\main\java\demo\ReadGreeting.java
java -cp build\demo-classes demo.ReadGreeting
```

On the first run, the task action prints:

```text
Generated greeting file
```

Once the entry is saved in `local-task-cache` and the second run executes with identical task inputs after `clean`, `generateGreeting` can display:

```text
> Task :generateGreeting FROM-CACHE
```

This is the **expected status line under a cache hit**; Gradle logs may vary slightly in detail depending on Gradle version or how the task implementation is resolved. If `FROM-CACHE` does not appear, run with `--info` to inspect why the task missed rather than assuming Gradle failed.

**Exact stdout of the Java program:**

```text
Hello, Gradle cache!
```

Do not put secrets into `message` to test caching. This is a local-only lab; when moving to remote, secure the backend and audit cacheable task outputs first.

### 10.6. Why does the second run need `clean`?

If you run `generateGreeting` twice in a row while the output file still exists and inputs are unchanged, Gradle reports `UP-TO-DATE`. `clean` removes `build/` so the output is absent from the workspace; if the cache entry exists, Gradle can restore the output and report `FROM-CACHE`.

The lab places the local cache **outside `build/`** so `clean` does not wipe the cache entry. Never run `rm -rf ~/.gradle` or delete all caches to test caching; that destroys the very entries you need to test.

## 11. Moving from local lab to remote: mandatory checklist

**This is a separate infrastructure phase**. You cannot simply add a remote URL to the lab and call everything secure.

Before enabling remote:

1. Have a cache server over HTTPS with a trusted certificate.
2. Manage separate read-only accounts and write-only/allowed-write identities.
3. Have the server enforce GET/PUT permissions rather than trusting client-side `isPush`.
4. Authenticate trusted main/release CI per policy.
5. Block fork PRs/untrusted builds from accessing trusted namespaces.
6. Ensure no cacheable tasks generate secrets/private outputs.
7. Manage output retention, audit logging, and incident response across repo/CI.
8. Test performance and failure modes on staging.
9. Have a kill switch to disable remote/caching if poisoning is suspected.
10. Never upload credentials or secrets as debug artifacts.

When the backend is not ready, keeping the local lab from section 10 is the right choice; never spin up an unauthenticated public HTTP server just to see `FROM-CACHE`.

### 11.1. Use local cache to validate cacheability first

If the local Build Cache cannot produce `FROM-CACHE` for a properly declared task, a remote cache will not fix the root cause. Check:

- Is the task actually cacheable?
- Are all inputs declared?
- Are task outputs tracked by Gradle?
- Are there volatile inputs such as timestamps, absolute paths, or environment variables?
- Did task implementation/plugin classpath change?
- Is caching disabled for the task or are results non-deterministic?

Only after local cache tests pass should you test remote **in a staging namespace**, with explicit read/write permissions and data classification.

## 12. Configuration Cache also involves secrets, yet is not a remote Build Cache

Configuration Cache stores the **task graph and related state** after the configuration phase in:

```text
.gradle/configuration-cache/
```

Gradle **encrypts entries on disk**, using a key stored under Gradle User Home (or configured via `GRADLE_ENCRYPTION_KEY`). Even so:

- Task state can hold credentials/tokens if plugins or tasks retain them in fields.
- Anyone able to read both cache entries and the encryption key cannot be stopped by disk encryption alone.
- Restrict permissions on `.gradle/configuration-cache` and `GRADLE_USER_HOME`.
- Never upload `.gradle/configuration-cache` as CI artifacts or share it casually.
- Avoid storing secrets directly inside task instance state.
- Prefer Gradle credential APIs and lazy Providers where appropriate.

**Build Cache and Configuration Cache are independent**: blocking remote Build Cache uploads does not mean on-disk `configuration-cache` files contain no sensitive data requiring protection.

### 12.1. Why is `Provider` not a "magic secret eraser"?

`providers.environmentVariable(...)` and `providers.gradleProperty(...)` help pass configuration lazily. Yet if a plugin resolves a `Provider` into a `String` during configuration or stores it in task state, sensitive data can still end up in state/caches or memory.

What to do:

- Avoid keeping raw secrets in task fields whenever possible.
- Use Gradle credentials handling/Providers appropriately.
- Resolve secrets only when strictly needed, never printing them to logs.
- Protect Gradle User Home and CI runners.
- Be cautious with third-party plugins that retain tokens in configuration state.

### 12.2. Do not use Configuration Cache to share secrets across machines

Encryption keys are normally tied to a machine/Gradle User Home. `GRADLE_ENCRYPTION_KEY` exists for shared or self-managed key environments, **not as advice to enable sharing everywhere** or put keys in source control.

Never commit the key, print it in untrusted CI logs, or share a developer's encryption key publicly. Encryption does not replace access controls and secret rotation.

## 13. Diagnostics without leaking sensitive data

Use:

```bash
./gradlew generateGreeting --build-cache --info
```

to see why a task executed, was `UP-TO-DATE`, or came `FROM-CACHE`. When debugging remote caching:

- Keep logs minimal; never log `Authorization` headers.
- Keep HTTP URLs free of passwords.
- Never print `System.getenv("GRADLE_CACHE_PASSWORD")`.
- Never paste raw `gradle.properties` into public tickets.
- Never attach cache payloads unless verified free of secrets.
- Never share stacktraces containing tokens or secret query parameters without redaction.
- Never enable caching debug on production builds with sensitive inputs just to inspect a cache key.

### 13.1. `org.gradle.caching.debug=true` requires strict control

Gradle offers a caching debug option to inspect input hashes/cache keys:

```properties
org.gradle.caching.debug=true
```

It helps compare two environments to find cache misses, yet should not be enabled by default in public CI logs. It can print input property names/hashes and build structure details. When sensitive inputs exist, it is best to **redesign the task not to cache secret-based outputs** rather than relying on hashing to keep secrets hidden.

### 13.2. Verifying status without viewing secret values

To verify cache credentials supplied to Gradle:

- Test server auth/ACL with a controlled access check.
- Confirm tasks/builds resolve when read permission is valid.
- For trusted writers, verify real PUTs in a staging namespace with redacted logging.
- Never print tokens directly.
- Log identities **by role**, never by secret.

Maintain a server-side dashboard: GET hits/misses, PUT attempts/successes/403s, auth principals, namespaces, payload sizes, and retention metrics, logging only approved fields.

## 14. CI model: trusted writer, read-only consumers

Recommended pipeline:

```text
Pull Request check
  |
  +-- receives no remote write token
  +-- reads cache only when data may be shared
  +-- isPush=false
  +-- builds/tests, publishes no remote cache entries
  |
  v
Required tests + code review
  |
  v
Protected main branch CI
  |
  +-- trusted runner
  +-- dedicated read/write credential
  +-- GRADLE_TRUSTED_CACHE_PUSH=true
  +-- server ACL permits PUT to trusted namespace
  +-- builds/tests and pushes safe cacheable outputs
  |
  v
Other developers / read-only CI
  |
  +-- GET from trusted namespace
  +-- no PUT permission
```

If multiple protected pipelines have write access, a policy must govern all writers as one trust group. A compromised runner can poison the cache; the remote cache must be treated as an auditable supply-chain component.

### 14.1. "Main branch" is not the sole security check

A snippet checking `GIT_BRANCH=main` in a build script is untrustworthy if an attacker can override that variable or edit the build script to remove the check. To authorize writes:

- The CI system must verify the ref/approval context.
- Secrets must be injected only into protected jobs.
- The server must authenticate the write service account.
- Runner images/workflows should be reviewed/pinned.
- If a build is triggered from a fork, never supply write credentials.

Never treat `isPush=true` as proof that source code was reviewed.

### 14.2. What if untrusted CI only reads the trusted cache?

Classify contents carefully:

- For public/open-source projects with non-sensitive cache entries, read-only access can be considered.
- For proprietary code or data extractable from cache entries, **do not grant GET access to the trusted cache** for fork PRs, external runners, or untrusted workloads.
- Use a completely separate cache for untrusted runs, or disable caching at the trust boundary.

The goal is preventing not only injection but also **data exfiltration**.

## 15. Remote cache server policies and operations

A remote cache backend should provide:

1. **HTTPS** with valid certificates/hostnames.
2. **Authentication** for GET/PUT as required.
3. **Authorization** separating read/write permissions and namespaces.
4. **No anonymous PUT**.
5. **Audit logs** containing no raw secrets.
6. **Storage encryption at rest** if required by data/compliance rules, managed by the backend.
7. **Retention/eviction** to avoid unbounded artifact growth.
8. **Quotas and payload limits** to prevent abuse and runaway costs.
9. **Backup/incident response** tailored for regenerable caches.
10. **Metrics/alerting** for PUTs from unexpected identities, spikes, and error rates.
11. **Network segmentation** for confidential projects.
12. **Credential rotation** and immediate writer revocation capability.

Gradle provides the HTTP cache client, yet does not automatically create server-side ACLs or backend policies. An unauthenticated server accepting writes can nullify most Gradle client-side guardrails.

### 15.1. How to respond to suspected cache poisoning

When suspected:

- Revoke writer access immediately at the server.
- Temporarily disable shared caching on critical builds (e.g., `--no-build-cache`).
- Quarantine the suspected namespace; stop production builds from reading it during investigation.
- Collect access logs/metrics per incident response procedures, scrubbing secrets.
- Audit source commits, CI runner images, dependencies, and build inputs.
- Rebuild critical artifacts from trusted environments with caching disabled.
- Rotate writer credentials and purge affected cache entries.
- Re-enable only after confirming root cause, policies, and tests.

Never just flip a Gradle property from `isPush=true` to `false` and assume the risk is gone, since poisoned entries may still exist and server ACLs may still be exposed.

## 16. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `FROM-CACHE` does not appear | Cache disabled, task not cacheable, or key changed | Run `--build-cache --info`, inspect inputs/outputs |
| Task is always `UP-TO-DATE` | Current outputs already exist | Try `clean` with local cache outside `build/` |
| Local cache hits yet remote misses | Cache key differs, entry missing remotely, or auth/network issue | Check key and server GET logs |
| `401 Unauthorized` | Wrong/missing credentials | Check secret injection and roles without printing tokens |
| `403 Forbidden` on PUT from developer | Server blocked unauthorized writer | Intended policy; fix client `isPush=false` |
| `403 Forbidden` on PUT from trusted CI | Missing writer role or expired token | Check ACL, identity, and protected job setup |
| `404 Not Found` on GET | No entry yet or wrong namespace | Normal cache miss; check task execution |
| TLS certificate error | Wrong CA/hostname/truststore | Fix truststore/certificate; never enable untrusted server |
| HTTP URL rejected | Gradle requires secure transport or code policy | Switch to HTTPS |
| Cache holds unexpected JAR version | Untrusted writer/mixed namespace or bad input tracking | Quarantine, rebuild cache-disabled, and investigate |
| Task is `NO-SOURCE` | No matching input sources | Check source paths/task inputs |
| Task not cacheable | No opt-in, broken output tracking, or plugin disables cache | Check task type/annotations and `--info` |
| Cache invalidated by timestamps | Task outputs/inputs vary non-deterministically | Remove timestamps, stabilize generator, or do not cache |
| Hits on one machine yet misses on another | Different absolute paths, toolchain/plugin versions, or OS | Check path sensitivity and environment-dependent inputs |
| Server returns `413` | Payload too large | Adjust task outputs or server quotas per policy |
| Remote backend timeout | Network/backend failure | Investigate server; builds should fall back gracefully |
| Secrets appear in remote cache | Sensitive outputs marked cacheable | Quarantine/purge, rotate secrets, fix task policy |
| Secrets appear in configuration cache | Task state holds tokens | Audit plugin/task state, directory permissions, and keys |
| PR CI can PUSH | Writer token mis-provisioned or overly broad server ACL | Revoke token, fix protected jobs and ACLs |
| Cache URL contains `user:password` | Configuration leaks via logs/processes | Move to credentials API/secret store |
| `isPush=false` yet server still accepts PUT | Server ACL not enforced | Fix server policy; client flags are insufficient |
| Maven dependency cache confused with Build Cache | Two distinct cache mechanisms | Identify which task/cache layer applies |
| Encrypted Configuration Cache still leaks tokens | Weak ACLs on key/cache directory | Protect User Home and serializable task fields |
| Cache enabled yet output file missing | Task/action failed or output undeclared | Check task action/`@OutputFile`/build log |
| Cache pushes production config file | Task output holds sensitive fields | Stop caching that task and run incident response |
| No performance improvement | Few cacheable tasks or high GET/PUT overhead | Measure hit rates, task costs, and server latency |

### 16.1. Ordered diagnosis sequence

1. Identify whether you are dealing with **Build Cache, Configuration Cache, or Dependency Cache**.
2. Confirm `--build-cache` or `org.gradle.caching=true`.
3. Verify the task opted in and declared inputs/outputs properly.
4. Inspect `UP-TO-DATE`, `FROM-CACHE`, and `--info`.
5. Run a local-only lab to separate task cacheability from server errors.
6. Verify remote endpoint HTTPS, certificate, and URL path/namespace.
7. Verify reader/writer identities and server GET/PUT ACLs.
8. Verify CI trust levels, secret injection, and `isPush` policy.
9. Inspect redacted server logs without printing credentials.
10. If poisoning/leaks are suspected, disable/quarantine the cache and follow security procedures.

## 17. Mistakes to avoid

**Mistake 1 — "Gradle uses HTTPS, so any output can be cached."** HTTPS does not change what data sits inside the payload. Secret outputs remain dangerous.

**Mistake 2 — "Setting `isPush=false` makes the server safe."** No; the server must authenticate and block PUTs from reader identities.

**Mistake 3 — "All CI jobs are trustworthy."** No; fork PRs and untrusted code also run in CI.

**Mistake 4 — "Cache keys are hashed, so the cache cannot be poisoned."** No; backend write permissions and payload integrity are the core risks.

**Mistake 5 — "For tasks using tokens, declaring the token as `@Input` is enough."** No; outputs containing tokens can still be cached and shared.

**Mistake 6 — "Configuration Cache and Build Cache are the same."** No; they store different kinds of state.

**Mistake 7 — "Deleting developer caches is step one for debugging."** No; it destroys evidence needed for diagnosis and does not fix ACLs/credentials.

**Mistake 8 — "Using `isAllowUntrustedServer=true` fixes TLS errors."** It weakens security; fix the CA/truststore instead.

**Mistake 9 — "Read-only cache access carries zero risk."** If outputs contain private code or data, read access can cause leaks.

**Mistake 10 — "Naming an account read/write is enough on the server."** ACLs must be actively enforced across HTTP methods and namespaces.

**Mistake 11 — "Gradle cache entries are signed and verified end-to-end."** Do not assume that; Gradle currently relies on trusting remote cache writers.

**Mistake 12 — "Any toolchain/Gradle version produces the same cache key."** Task implementations, plugin classpaths, and other inputs can change keys.

## 18. Pull request review checklist for remote cache changes

Before merging a remote Build Cache configuration, answer:

1. Does the endpoint use HTTPS with valid certificate trust?
2. Is the URL free of credentials in userinfo/query parameters?
3. Do credentials come from a secret store or protected user-level file?
4. Are application/repository sources free of hardcoded tokens or passwords?
5. Does remote cache `isPush` default to `false`?
6. Are writer tokens granted exclusively to protected CI jobs?
7. Does the server reject PUTs from developer/PR identities?
8. Are trusted and untrusted builds separated into distinct namespaces?
9. Are untrusted builds prevented from GETting confidential outputs?
10. Do zero cacheable tasks produce files containing secrets?
11. Are task inputs complete and outputs deterministic?
12. Are custom tasks free of missing `@CacheableTask` or inappropriate caching opt-ins?
13. Have local `FROM-CACHE` tests passed?
14. Were staging remote GET and trusted PUT tested separately?
15. Do server access logs redact auth headers/tokens?
16. Are retention, quotas, incident handling, and revocation plans in place?
17. Could Configuration Cache serialize sensitive task state?
18. Are Gradle User Home/cache directory permissions properly restricted?
19. Is the distinction between developer reader accounts and CI writer accounts documented?
20. Is there a fast kill switch to disable caching during an incident?
21. Have clean trusted rebuilds been tested with remote caching disabled?
22. Has the security team approved sharing these artifact types?

## 19. Practice exercises

**Exercise A — Distinguishing caches.** Describe Build Cache, Configuration Cache, and Dependency Cache. Why does Configuration Cache encryption not prove a remote Build Cache is safe?

**Exercise B — Running local cache.** Create `cache-security-lab` from section 10 and run the two Gradle commands in sequence. Observe task execution on the first run and `FROM-CACHE` on the second.

**Exercise C — Verifying output with Java.** Compile and run `demo.ReadGreeting` with Java 17, confirming stdout `Hello, Gradle cache!` after the task output is created/restored.

**Exercise D — Changing inputs.** Change `message` from `Hello, Gradle cache!` to `Hello, local cache!` and run. Why must the cache key change so the wrong output is never reused?

**Exercise E — Distinguishing `UP-TO-DATE`.** Run `generateGreeting` consecutively without `clean`, comparing status with a run using `clean`. Explain the conditions required to see `FROM-CACHE`.

**Exercise F — Secrets boundary.** A task produces `build/generated/production.env` containing a token. Analyze why it should not be a cacheable task; redesign it to produce non-sensitive output or split secret-using tasks from cacheable ones.

**Exercise G — Credential sources.** Compare `GRADLE_CACHE_USER`/`GRADLE_CACHE_PASSWORD` via CI secrets against hardcoded values in settings. State the risks of CLI arguments.

**Exercise H — Read/write separation.** Design two server accounts: a GET-only reader and a PUT-capable trusted writer. Why is `isPush=false` insufficient if the server still accepts PUTs using the reader token?

**Exercise I — Fork PRs.** A PR from an untrusted fork needs to run tests. What remote cache permissions should it get if the cache holds private outputs? Explain.

**Exercise J — TLS.** Suppose an endpoint has an untrusted certificate. How do you fix the truststore/certificate securely instead of enabling `isAllowUntrustedServer`?

**Exercise K — Debugging.** Use `--build-cache --info` to investigate a cache miss in a secret-free lab. Explain why `org.gradle.caching.debug=true` must not be enabled casually in jobs handling credentials.

**Exercise L — Cache poisoning.** Defensively describe the risk chain if an untrusted writer can push forged task outputs. Propose three independent mitigation layers.

**Exercise M — CI policy.** Design a pipeline separating fork PRs, internal PRs, protected main, and releases. Define GET/PUT rights, secret injection, and namespaces for each.

**Exercise N — Incident response.** Upon discovering a token-bearing file in the cache, plan quarantine, cache entry deletion, token rotation, log review, and task remediation.

**Exercise O — Performance trade-off.** If a distant server makes uploads slower than compiling the task, review cache hit rates, payload sizes, and server latency before enabling broad pushing.

**Exercise P — Configuration Cache.** Analyze the impact of a plugin retaining a token in task state. Why must both `.gradle/configuration-cache` and the encryption key be protected?

### Self-check questions

1. What does a remote Build Cache store?
2. Which factors build a cache key?
3. How does `FROM-CACHE` differ from `UP-TO-DATE`?
4. Why must Build Cache be enabled for tasks to actually use caching?
5. What does an HTTP remote cache use GET for?
6. What does an HTTP remote cache use PUT for?
7. Which side's behavior does `isPush` control?
8. Why must server ACLs block PUTs from reader accounts?
9. Should trusted cache namespaces be shared with fork PRs?
10. Why can GET access to a trusted cache pose an information-disclosure risk?
11. Does HTTPS alone stop sensitive data from being cached?
12. Why is `isAllowUntrustedServer` a dangerous choice?
13. Should credentials be placed in URLs or build scripts?
14. What do Gradle Providers help with, and what do they not guarantee regarding secrets?
15. Is a task output containing a private key cacheable?
16. Does hashing a secret inside a task input make an output containing the secret safe?
17. Does `@CacheableTask` guarantee outputs contain no secrets?
18. Why must cacheable tasks be deterministic and declare complete inputs?
19. What data does Configuration Cache store differently from Build Cache?
20. Why must `GRADLE_USER_HOME` be protected?
21. Should `GRADLE_ENCRYPTION_KEY` be committed to a repository?
22. How should a `401`/`403` from a cache server be diagnosed?
23. Why does `CI=true` not prove a job is trustworthy?
24. Why should write credentials not be given to every PR?
25. If poisoning is suspected, what is the first critical containment step?
26. Why does a cache hit not replace tests/security review for releases?
27. Can `--no-build-cache` be used to rebuild a trusted artifact during investigation?
28. Why test local caching before enabling remote?
29. Which logs can leak secrets when debugging caches?
30. How do a client read-only policy and a server write ACL differ?

## 20. Official documentation

- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html)
- [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html)
- [Gradle — Configuration Cache: Security Considerations](https://docs.gradle.org/current/userguide/configuration_cache.html)
- [Gradle — Configuration Cache Requirements: Credentials and Secrets](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html)
- [Gradle — Build Cache: Common Caching Problems](https://docs.gradle.org/current/userguide/common_caching_problems.html)
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html)
- [Gradle — Build Cache Debugging](https://docs.gradle.org/current/userguide/build_cache_debugging.html)
- [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html)

**Key takeaways:** A remote Build Cache is a **shared task-output store** that must be protected as part of your software supply chain. Use HTTPS and external credentials, yet even more importantly enforce **server-side write ACLs, separate trusted CI writers from read-only consumers, isolate untrusted builds**, and **never cache outputs containing secrets**. `isPush=false`, Provider APIs, and Configuration Cache encryption each address only part of the problem; an end-to-end policy is required from task design through CI, cache servers, logs, and incident response.
