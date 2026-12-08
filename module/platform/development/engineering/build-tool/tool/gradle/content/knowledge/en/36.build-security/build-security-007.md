# Remote Cache Access Control and Preventing Untrusted Build Results in Gradle

## 1. Why Is a Remote Build Cache a Security Boundary?

The Gradle Build Cache speeds up builds by storing outputs of cacheable tasks. When a subsequent task has the **exact same set of declared inputs**, Gradle can retrieve the stored output instead of executing the task action. With a **remote Build Cache**, results can be shared across developer machines and CI agents.

This creates a critical trust boundary: **whoever has write access to the remote cache can decide which bytes other machines receive as task outputs**. If the output is a `.class` file, `.jar`, generated source, or test report, those bytes can influence executed code, tested artifacts, or verification outcomes. An untrusted actor with `PUT` permissions into a shared namespace can cause **cache poisoning**: injecting wrong or malicious outputs where legitimate builds may pull them.

Per the Gradle 9.9 security guide, **the Gradle Build Cache does not sign or verify signatures on cache entries**. Therefore, controlling **who can write** to the cache is essential; you cannot rely on "Gradle has a cache key, so the output must come from a trusted source." A cache key **identifies the input snapshot/implementation** for reuse—it does not prove the producer's identity or that the producer was trusted CI.

This lesson belongs to **Build Security**, directly addressing **"Remote Cache Access Control and Preventing Untrusted Build Results"** in **Build Tool Gradle**.

**Core principle:** only authenticated CI on a trusted branch/workflow may write to caches consumed by other groups; developer and PR builds should have at most read access if permitted; untrusted forks/branches must never receive writer secrets; caches serving developers/tests and pipelines producing **published artifacts** must have separate boundaries.

### What You Will Learn

1. Distinguish local cache, remote cache, up-to-date checks, Configuration Cache, and dependency cache.
2. Understand `GET`/`PUT`, cache keys, `UP-TO-DATE`/`FROM-CACHE` statuses, and their trust limits.
3. Design a **reader / trusted writer / administrator** permission model with namespaces separated by trust domain.
4. Understand why `push = false` is only a **client setting**, not server-side authorization.
5. Configure `HttpBuildCache` with Groovy DSL in `settings.gradle`, HTTPS, HTTP Basic Authentication, and CI secrets.
6. Prevent CI from untrusted pull requests/forks from polluting the shared cache or stealing credentials.
7. Write a Java 17 example with a custom `@CacheableTask` having explicit inputs/outputs, verifying local cache before connecting to a remote.
8. Build a test matrix verifying reader `GET` without `PUT`, trusted writer `PUT`, auditing, and negative tests.
9. Identify cache poisoning, non-reproducible outputs, missing inputs, sensitive data leaks, wrong namespaces, and artifacts lacking provenance.
10. Design publishing/releasing in a clean environment with integrity/provenance checks instead of treating the cache as the source of truth.
11. Handle incidents if cache manipulation is suspected: block writes/reads, retire the namespace, rotate credentials, and run clean rebuilds.

**Implementation scope:** examples use Gradle Groovy DSL, Java 17, Gradle Wrapper, and JUnit Jupiter. Remote configuration is **optional**: the Java build runs with the local cache without deploying a server; testing real remote permissions requires an HTTPS endpoint and ACLs configured by the cache administrator. Usernames/URLs in examples are variable names and sample domains, not live credentials or existing servers.

---

## 2. Build Cache Mechanics: Where Can Outputs Flow?

### 2.1. Lifecycle of a Cacheable Task

~~~text
Developer or CI selects task
         |
         v
Gradle builds task graph
         |
         v
Task inputs + implementation -> cache key
         |
         +--> Local output exists and inputs unchanged?
         |       |
         |       +--> UP-TO-DATE: skip task action
         |
         +--> Entry in Local Build Cache?
         |       |
         |       +--> FROM-CACHE: restore output
         |
         +--> Entry in Remote Build Cache?
         |       |
         |       +--> GET entry -> restore output
         |                         and usually store in local cache
         |
         +--> Cache miss?
                 |
                 v
             Run task action
                 |
                 v
           Produce output files
                 |
                 +--> Write local cache if enabled/push
                 +--> PUT remote cache if enabled/push and server accepts
~~~

Gradle typically checks the **local cache first, remote cache second**; a remote hit can be populated into the local cache. Not every task is cacheable. An `Exec` task with side effects, a publish task, or a custom task with incomplete output declarations cannot be treated as a valid Build Cache artifact merely because `--build-cache` was passed.

### 2.2. Distinguishing Easily Confused "Caches"

| Mechanism | What Does It Reuse? | Key Security Point |
| --- | --- | --- |
| **Remote Build Cache** | Task outputs, artifact transform outputs across machines | **Who can write/read output bytes** |
| Local Build Cache | Task outputs within a Gradle User Home or directory | Protect the machine/CI runner/Gradle User Home |
| Task up-to-date | Existing outputs per local task history | Complete input/output tracking |
| Configuration Cache | Configured task graph and configuration state | Holds state and possibly secrets if misdesigned |
| Dependency cache | Third-party JARs/POMs/metadata fetched from repositories | Repository trust, dependency verification |
| CI job artifact store | Artifacts uploaded per pipeline/job | Job permissions, artifact retention/provenance |
| Maven repository | Published artifacts with group/name/version | Publishing ACLs, checksums/signatures |

`--build-cache` enables the **Build Cache**, not a remote endpoint unless configured. `--configuration-cache` is a different feature; never assume remote cache entries are signed by Gradle like a published JAR.

### 2.3. Enabling, Disabling, and Default Push Permissions

Per the Gradle Build Cache docs:

- `./gradlew build --build-cache` enables the Build Cache for that invocation.
- `org.gradle.caching=true` in `gradle.properties` enables it across invocations.
- `--no-build-cache` disables the Build Cache for that invocation.
- The Local Build Cache is configured by default in Gradle User Home; when the Build Cache is active, the local cache has **push enabled** by default.
- A Remote Build Cache must be declared in `settings.gradle`/init script config and defaults to **`push = false`** unless permitted.

Examples:

~~~bash
./gradlew test --build-cache
./gradlew clean test --build-cache --info
./gradlew clean test --no-build-cache --info
~~~

A `FROM-CACHE` task restored its output rather than running the action; `UP-TO-DATE` accepted existing outputs in the workspace. **Neither status proves the output was created by someone trustworthy.** Trust in a remote cache must come from server authentication, ACLs, and producer controls.

### 2.4. Gradle HTTP Remote Cache Protocol

`HttpBuildCache` operates over an HTTP cache endpoint. With a sample base URL:

~~~text
https://cache.example.org/cache/
~~~

The client issues requests roughly of the form:

~~~text
GET /cache/<cache-key>    -> 200 with entry or 404 on miss
PUT /cache/<cache-key>    -> 2xx if server accepts write
~~~

This describes the protocol, **not a command for crafting a valid cache entry manually**. Real URLs, certificates, users, namespaces, storage, and authorization are provided by the server operator.

Details to understand:

- The server must check authn/authz **on every request**, especially `PUT`.
- `403 Forbidden` when a reader attempts a write is the **correct** security outcome, not an error to fix by loosening permissions.
- `401 Unauthorized` indicates invalid/missing credentials when required by the endpoint.
- `404 Not Found` on `GET` is a normal cache miss.
- `413 Payload Too Large` can occur when the server rejects oversized cache entries.
- Ensure proxies/redirects never leak credentials or forward requests to untrusted hosts. For redirects on `PUT`, Gradle only preserves the `PUT` method on appropriate statuses such as 307/308.

A remote cache is a **byte storage service**, not a Maven repository. Do not confuse `PUT` permissions on a cache key with `publish`ing an official library release.

---

## 3. Threats: Who Can Corrupt Build Results?

### 3.1. Cache Poisoning

An actor with write access to a shared remote cache can cause a valid task input key to return **output bytes different from those of a trusted clean build**. Risk scenarios include:

- Compiled `.class` files that do not match the source under review.
- Altered generated sources that inject extra code when compiled in the next step.
- JAR/ZIP archives holding unexpected bytes.
- Test outputs/reports misleading reviewers about a change's impact.
- Task outputs containing scripts or configs executed/read in a later step.

**Awareness example:** A `compileJava` task hits the cache, so the Java compiler never runs in that invocation; the consumer reuses compiled classes from the cache. If that cache entry is untrusted, "reviewed source code" and "actual class bytes received" no longer match. Code reviewers do not need to see any source change for the output to have been altered.

This lesson does not require crafting malicious payloads; the goal is building boundaries that keep untrusted content out of shared caches.

### 3.2. A Cache Key Is Not a Digital Signature

Cache keys tie to task implementations and declared inputs, which makes result reuse fast. However:

- A key **does not authenticate who created the output**.
- A key does not guarantee the producer was not compromised.
- Gradle **does not sign/verify signatures for cache entries** under current security guidance.
- A key cannot fix a task with **missing inputs**.
- A key does not prove reproducible output if a task reads timestamps, the network, or mutable global state.
- A key does not prove a binary artifact matches an approved source commit if trust boundaries were breached.

To trust a result, ask: **are the task implementation and inputs right, is the producer trustworthy, is the endpoint free from tampering, and which principal is allowed to write into that namespace?**

### 3.3. Non-Malicious Mistakes Also "Poison" a Shared Cache

Not only attackers. A developer running a build in a workspace while editing files, or a script reading a template without declaring it as an input or relying on a different Java locale, can produce non-repeatable outputs. If that machine has remote write access, the wrong entry spreads across the organization.

Per Gradle use cases, developer machines **are not recommended to push** to shared remote caches because workspaces can change mid-task. Trusted CI should use **clean builds** to populate caches until the correctness of incremental output producers is thoroughly verified.

### 3.4. Data Leakage via Cache Read Access

`GET` access also needs evaluation. A cache can contain:

- Generated files holding internal business logic.
- Compiled classes from private repositories.
- Test fixtures or snapshots that accidentally hold sensitive data.
- Filenames/package names and metadata revealing project structure.
- Artifacts that mistakenly captured secrets.

Therefore, "all PRs are pull-only" **does not** mean external forks should receive read access to internal caches. Untrusted forks should generally **not receive private remote cache URLs or credentials**. If a public PR needs its own cache, use a dedicated namespace and credentials scoped strictly to public data.

### 3.5. Credential Theft and CI Compromise

Gradle build scripts, plugin code, and init scripts **are not sandboxed**: they run with the privileges of the user invoking Gradle. An untrusted PR can modify `settings.gradle` or plugin build logic and attempt to use/read the environment if CI injects writer secrets into that job.

Hence separating "reader/writer credentials" must happen in **CI secret delivery**, not only inside an `if (branch == 'main')` check in PR-controlled source. If a pipeline executes untrusted code in a process holding writer credentials, repository code can try to abuse those credentials even if official client config sets `push=false`.

---

## 4. Designing Trust Zones and Access Control: Source Principles

### 4.1. Trust Domains to Separate

Split at least into:

1. **Trusted protected branch CI** — reviewed/merged code, protected jobs, and clean runners.
2. **Developer local builds** — users with internal access; workspaces are not trusted writers.
3. **Internal pull request CI** — unmerged code, runnable on low-privilege runners.
4. **External fork/untrusted PR CI** — untrusted code; never supply private writer secrets.
5. **Release/publish CI** — creates release artifacts; clean, with provenance, never relying on Build Cache as the final source of truth.
6. **Cache service administration** — alters ACLs, rotates credentials, quarantines/retires namespaces.

### 4.2. Recommended Permission Matrix

| Principal / Workflow | Read Shared **Trusted** Cache | Write Shared **Trusted** Cache | Write Isolated Untrusted | Notes |
| --- | --- | --- | --- | --- |
| Protected `main` CI clean build | Yes | **Yes, via writer credential** | Not needed | Primary publisher of shared cache |
| Developer on corporate machine | Yes if data classification permits | **No** | Own local cache | Never grant shared writer token |
| Internal PR CI | Yes if authorized | **No** | May use separate namespace | Never pass credentials to untrusted jobs |
| External fork PR CI | Usually **no** if cache holds private data | **No** | May use separate public/ephemeral cache | Never expose private secrets |
| Release/publish CI | Policy-dependent; **recommended not to use cached outputs for releases** | Usually not needed | No | Fresh ephemeral build and verify provenance |
| Cache admin | Per operational duties | Per admin ACLs | Optional | Audit/rotate/retention/quarantine |

**Authorization is a server-side policy**, not a table in a document that everyone honors voluntarily. Enforce it via authentication, ACLs, network access, and CI credential issuance.

### 4.3. Why `push=false` Is Not Enough Protection

`HttpBuildCache.push = false` instructs **that Gradle client** not to perform `PUT` when tasks finish. However:

- Users can edit local build config and set `push=true`.
- Untrusted code can instantiate its own HTTP client.
- A server allowing anyone to `PUT` is completely unprotected except by client goodwill.
- An exposed write-capable credential breaks isolation regardless of branch checks in source build scripts.
- Any plugin or init script can run code inside the Gradle process.

**Therefore the server must actively reject `PUT` from reader identities.** Separate reader and writer credentials; the server enforces permissions per request/namespace.

### 4.4. Separating Namespaces by Trust Boundary

Logical storage path example:

~~~text
/cache/trusted/main/project-a/
/cache/trusted/main/project-b/
/cache/untrusted/pr-sandbox/
/cache/public-oss/
~~~

This is a **policy partitioning pattern**, not a requirement that remote cache products use this exact URL layout. The real security requirements are:

- Writers for `untrusted` **cannot write** to `trusted`.
- Public/untrusted readers cannot `GET` private data.
- Different branches/projects must not share a writer identity unless their trust models are equivalent.
- Never use `trusted` as a destination for cache entries from unreviewed forks/branches.
- Never place secret-bearing outputs into any shared namespace.

Partitioning can be implemented via endpoint URLs, buckets/prefixes, tenant/namespace metadata, or cache product ACLs. Never rely on naming conventions without authorization enforcement.

### 4.5. Least Privilege, Dedicated Identities, and Short TTLs

Good design:

- `cache-reader`: `GET`/`HEAD` per service protocol, **no `PUT`**.
- `cache-writer`: `GET`/`PUT` scoped to a specific trusted namespace, issued only to protected clean CI.
- `cache-admin`: manages ACLs/retention/quarantine; never injected into build jobs.
- Rotate, revoke, and audit credentials; prefer short-lived tokens/service identities if supported by the backend.
- Never share a single "god mode" password across developers, PR jobs, and protected CI.
- Never use one credential for both build read/write and server administration.

With HTTP Basic Authentication supported by Gradle, the server must still map the identity to concrete permissions. **HTTP Basic does not create a read-only/reader role on its own**; it only carries credentials while the server enforces policy.

---

## 5. Securing HTTP Transport: HTTPS, Auth, and Server Behavior

### 5.1. HTTPS Is Mandatory, Not Cosmetic

A remote cache transports compiled code, generated files, and credentials. Use:

~~~text
https://cache.example.org/cache/
~~~

and **valid TLS certificates**. For internal CAs, configure the Gradle runtime's Java trust store to validate the server. Never treat a LAN/VPN address as sufficient reason to downgrade to HTTP.

Do not enable:

~~~groovy
allowUntrustedServer = true
~~~

to "quickly fix an SSL error." This property disables HTTPS server identity checks, opening the door to man-in-the-middle impersonation. Never enable `allowInsecureProtocol` on production caches. If the certificate chain is wrong, fix the certificate/trust store instead of disabling TLS verification.

### 5.2. `HttpBuildCache` Supports HTTP Basic Credentials

In Gradle Groovy DSL, a basic configuration looks like:

~~~groovy
import org.gradle.caching.http.HttpBuildCache

buildCache {
    remote(HttpBuildCache) {
        url = uri('https://cache.example.org/cache/')
        push = false

        credentials {
            username = 'reader-account'
            password = 'not-a-real-secret'
        }
    }
}
~~~

This is **only an illustration of DSL shape**, not code recommended for committing: hardcoding passwords into `settings.gradle` is **wrong**. Section 6 provides a version using environment variables, reader/writer identities, and fail-closed behavior; **never run with this sample password**.

Gradle sends Basic credentials preemptively or on auth challenges to authenticate to the cache backend. Over valid HTTPS, traffic is protected in transit; Basic Authentication itself provides no read/write distinction unless the server enforces permissions.

### 5.3. HTTP Statuses and Negative Tests

| Case | Expected Server Status / Response |
| --- | --- |
| Reader sends `GET` for existing key | `200` and cache bytes if present |
| Reader sends `GET` for missing key | `404` |
| Reader attempts `PUT` | **`403` or `401`**, storage unchanged |
| Trusted writer sends valid `PUT` | `2xx`, entry stored in namespace |
| Unauthenticated user accesses private cache | `401`/`403` |
| Writer attempts `PUT` to unassigned namespace | **`403`** |
| Cache entry too large | Possibly `413` |
| Untrusted server TLS cert | Client must reject; never disable verification |

**HTTP cache reads can return `404`/`200` depending on key presence**, so testing read permission and testing entry presence are separate checks. When testing permissions, use a **lab test key/fixture** provisioned by an admin; never inject test bytes into production caches.

### 5.4. Network Failures Must Not Become False Integrity Signals

When a remote cache becomes unreachable, Gradle can retry or disable the remote cache for that invocation; the build can still run tasks itself unless policy mandates the cache service. Never treat a "cache miss" as an automatic vulnerability, nor treat a "hit" as an integrity check.

For security-critical builds, policy may prefer a fresh environment with caching disabled over trusting outputs of unclear origin. **Availability** and **integrity** are distinct goals.

---

## 6. Default-Safe `settings.gradle` Groovy DSL Template

This file applies to a Gradle project using a remote HTTP Build Cache **when endpoint/credentials are supplied**; if no endpoint is set, the build uses only the local Build Cache. This configuration runs the Section 8 Java 17 demo without needing a mock cache server.

### 6.1. Complete `settings.gradle`

~~~groovy
import org.gradle.api.GradleException
import org.gradle.caching.http.HttpBuildCache

rootProject.name = 'secure-cache-lab'

// This is a CI policy signal, NOT the final authorization mechanism.
// Only trusted CI receives writer credentials via a secret store.
def remoteCacheUrl =
    providers.environmentVariable('GRADLE_REMOTE_CACHE_URL').orNull

def writeRequested =
    providers.environmentVariable('CACHE_ALLOW_WRITE')
        .orElse('false')
        .get()
        .equalsIgnoreCase('true')

if (writeRequested && (remoteCacheUrl == null || remoteCacheUrl.isBlank())) {
    throw new GradleException(
        'CACHE_ALLOW_WRITE requires GRADLE_REMOTE_CACHE_URL'
    )
}

if (remoteCacheUrl != null && !remoteCacheUrl.isBlank()) {
    // Production URL must be HTTPS. The demo does not weaken security.
    if (!remoteCacheUrl.startsWith('https://')) {
        throw new GradleException(
            'Remote Build Cache URL must use HTTPS'
        )
    }

    // CI supplies two distinct identities. Untrusted builds
    // must never receive writer credentials.
    def readerUser =
        providers.environmentVariable('CACHE_READ_USER').orNull
    def readerPassword =
        providers.environmentVariable('CACHE_READ_PASSWORD').orNull

    def writerUser =
        providers.environmentVariable('CACHE_WRITE_USER').orNull
    def writerPassword =
        providers.environmentVariable('CACHE_WRITE_PASSWORD').orNull

    def cacheLoginName =
        writeRequested ? writerUser : readerUser
    def cacheLoginSecret =
        writeRequested ? writerPassword : readerPassword

    if (!cacheLoginName || !cacheLoginSecret) {
        throw new GradleException(
            'Missing remote cache credentials for requested role'
        )
    }

    buildCache {
        local {
            enabled = true
        }

        remote(HttpBuildCache) {
            url = uri(remoteCacheUrl)
            enabled = true

            // Client-side switch: the server MUST still enforce ACLs.
            push = writeRequested

            credentials {
                username = cacheLoginName
                password = cacheLoginSecret
            }
        }
    }
}
~~~

**Run conditions of this configuration:**

- If `GRADLE_REMOTE_CACHE_URL` is unset and writes are not requested, the project configures no remote cache. `--build-cache` still uses the local cache.
- If an HTTPS endpoint is given, reader credentials are required in reader mode or writer credentials in writer mode; missing values **fail closed**.
- If `CACHE_ALLOW_WRITE=true` without an endpoint, it fails immediately.
- In reader mode, `push=false`; even if a developer edits the file to `true`, **the server must reject writes** if the credential is read-only.
- In writer mode, `push=true` and credentials must come from **protected trusted CI**, never from `CI=true` or an untrusted-controlled branch name.
- Environment variable names are an **example contract**; organizations can use Vault/OIDC/service accounts with different names. The backend still governs `GET`/`PUT` permissions.
- No `allowUntrustedServer=true` or `allowInsecureProtocol=true`.
- The build script **contains no password literals or tokens**.

### 6.2. Why Code Still Needs Server-Side ACLs

Anyone able to edit `settings.gradle` can modify `writeRequested` or invoke a custom HTTP client. **Source code checks are not a security boundary.** What stops untrusted actors from writing to the cache is:

1. Never issuing writer credentials to untrusted code.
2. Endpoint identity authentication.
3. Server-side `PUT` authorization per namespace.
4. Trusted cache namespaces accepting only the protected CI writer identity.
5. Network/secret-store/audit controls restricting credential use outside authorized jobs.

If a PR can modify build scripts while writer credentials are still injected into the runner, the CI design is already broken regardless of `push=false`.

### 6.3. Why Not Use `System.getenv('CI')` as Proof of Trust?

Gradle docs show `push = System.getenv().containsKey('CI')` to illustrate the **CI producer pattern**, which is a simple operational example, **not security authorization**. Untrusted PR CI also sets `CI=true`, and developers can set it in a shell.

A secure system issues a writer identity only after CI verifies the event/branch/repository/approval and enters a protected environment. `CACHE_ALLOW_WRITE` is a configuration signal **from an already-trusted pipeline**, whereas server credentials/ACLs are the actual enforcement boundary.

### 6.4. Secret Configuration and the Configuration Cache

Secrets read during settings/build configuration can be stored in configuration state. Gradle docs note that the Configuration Cache is encrypted at rest, yet do not treat that as a reason to put secrets in code or share cache directories.

Principles:

- Secrets come from a **CI secret store** or private user credential store, never committed to `settings.gradle`/`gradle.properties`.
- Protect `GRADLE_USER_HOME` and `.gradle/configuration-cache` by principal; never share them across jobs of different trust levels.
- Avoid printing credentials via `println`, `--debug`, or error messages; the code above prints only a missing-credential message, **never values**.
- For custom tasks using credentials, prefer Gradle typed credentials APIs and lazy providers where possible; never store secrets as task outputs/inputs.
- Remote cache authentication credentials used by Gradle during configuration are distinct from secrets passed to a task `@Input`. Keep them separate.
- For CI fork PRs, runners must **not receive** private reader/writer credentials if forks are not permitted to read cache data.

### 6.5. Do Not Treat a Sample Config as the Entire System

`settings.gradle` cannot by itself:

- Create users/ACLs on the cache server.
- Protect GitHub/GitLab/Jenkins secrets.
- Verify that a protected branch was reviewed.
- Issue TLS certificates.
- Rotate exposed credentials.
- Partition cache backend namespaces.
- Prove a cache entry came from a trusted producer.

Those belong to **cache service + CI/platform security**, requiring separate tests and audits. Gradle code is only client policy within the boundaries built by the organization.

---

## 7. Designing Trusted CI: Who Gets Secret Injection?

### 7.1. Protected Main-Branch CI Writer

A trusted writer job should:

1. Run on a **protected branch**/controlled workflow, never running PR-mutable code/runners while credentials are present.
2. Use an **ephemeral runner** or fully reset host; never reuse a Gradle User Home holding data from an untrusted job.
3. Verify the Gradle Wrapper/distribution, dependencies/plugins, and reviewed build logic.
4. Use a secret store providing a dedicated writer identity scoped to the appropriate cache namespace.
5. Run a **clean build** to populate the cache until incremental producers are proven sound.
6. Have `CACHE_ALLOW_WRITE=true` set by CI alongside writer credentials—only on the trusted path.
7. Run tests/checks and quality gates before or within the same trusted pipeline before downstream consumers rely on outputs per policy.
8. Log audit metadata: job ID, commit SHA, branch/ref, cache namespace, and artifact hashes where appropriate.
9. Restrict the service account via least privilege with rotation/expiry.

**Note:** A cache may store task outputs immediately as each task finishes, before the full job test suite passes. Thus "trusted CI writer" **does not automatically prove the whole build passed**. When policy requires serving only results from fully verified commits, implement **server/pipeline gating or promotion**, not just `push=true` during the same `test` build.

### 7.2. Read-Only PR CI

Internal PR CI may receive reader credentials if cache data is permitted within that boundary:

- `CACHE_ALLOW_WRITE=false` or unset.
- Never inject `CACHE_WRITE_USER/PASSWORD`.
- Reader credential cannot `PUT` on the server side.
- Job runs with constrained identity and network policy.
- Cannot upload cache entries into the trusted namespace.
- Never use `pull_request_target`/privileged workflow contexts to check out and run untrusted PR code with secrets.

If the same runner host is reused, protect `~/.gradle/init.d`, distribution/plugin caches, and daemons; separate `GRADLE_USER_HOME` by trust domain.

### 7.3. External Fork PRs

If the cache contains private bytecode or file metadata, fork PRs **must not have `GET` access** to the internal cache. Options:

- Run without remote cache, using an ephemeral local cache.
- Use a separate public cache if artifacts are non-sensitive and backend ACLs guarantee isolation.
- Never pass private cache URLs/passwords into fork jobs.
- Never reuse a shared runner/daemon carrying writer credentials from trusted jobs into fork jobs.

Never trade trusted cache security to shave a few minutes off untrusted fork CI.

### 7.4. Release/Publish Pipeline

Gradle security best practices recommend building **published artifacts** in a **fresh, isolated, trusted environment**, rather than using local/incremental/remote cache outputs as a shortcut for releases. Test jobs may leverage prior caches, yet **artifacts to be signed/released** should be built under a clean release policy with provenance and source verification.

Conceptual example for a **fresh** release worker reusing no PR workspaces/caches:

~~~bash
./gradlew clean assemble --no-build-cache
~~~

This single command does not guarantee the entire machine is clean: the runner must also be ephemeral, the Gradle Wrapper verified, dependency resolution trusted, no unsafe init scripts present, and secrets protected. If the release job uses Maven Publish/Signing, run it **after** the clean trusted artifact build and quality gates.

### 7.5. Decision Table for Secret Issuance

| CI Scenario | Reader Secret | Writer Secret | Remote Namespace |
| --- | --- | --- | --- |
| CI-managed protected branch job | Yes | Yes if job is designated to populate cache | Repo/branch trusted |
| Internal feature branch | Yes if data permitted | No | Trusted read-only |
| Internal PR | Yes if permitted | No | Read-only or PR sandbox |
| External fork PR | No private secret by default | No | Off or public/untrusted |
| Deploy/release job | Not necessarily | Not used to produce published artifacts | Cache disabled per release policy |
| Job running unapproved PR-modified workflow | No private secret | Absolutely not | Unprivileged sandbox |

CI implementations vary in how secrets are issued to PRs and workflow events. Never assume "GitHub/GitLab is safe by default"; review actual CI permissions, token scopes, fork settings, and branch protection.

---

## 8. Complete Java 17 Example: Cacheable Task with Deterministic Output

This section builds a Gradle project **runnable using only the local cache**. You can later enable remote HTTPS once an organizational cache service/ACL is ready.

This example **does not arbitrarily write cache entries to a remote server**; it shows that a well-designed task bases its output on explicit inputs. That is a **necessary prerequisite** so a trusted CI push does not cause correctness errors.

### 8.1. Project Structure

~~~text
secure-cache-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    ├── message/
    │   └── name.txt
    ├── main/java/demo/
    │   └── GreetingReader.java
    └── test/java/demo/
        └── GreetingReaderTest.java
~~~

**Gradle Wrapper** must be a valid Gradle-generated and verified set of Wrapper files, not empty files. If the project has no Wrapper yet, bootstrap from a verified Gradle distribution. Never run an unfamiliar Wrapper from an untrusted repository expecting `--build-cache` to protect the system.

### 8.2. `settings.gradle`

Use the exact complete `settings.gradle` from Section 6.1. Without `GRADLE_REMOTE_CACHE_URL`, no remote endpoint is configured and the lab uses only the local cache. Root name is `secure-cache-lab`, matching the structure above.

### 8.3. Complete `build.gradle`

~~~groovy
import java.nio.charset.StandardCharsets
import java.nio.file.Files

import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

@CacheableTask
abstract class GenerateGreeting extends DefaultTask {
    @InputFile
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract RegularFileProperty getNameFile()

    @Input
    abstract Property<String> getSalutation()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        def source = nameFile.get().asFile.toPath()
        def destination = outputFile.get().asFile.toPath()

        String name = Files.readString(
            source,
            StandardCharsets.UTF_8
        ).strip()

        if (name.isEmpty()) {
            name = 'bạn'
        }

        String value = salutation.get() + ', ' + name + '!\n'

        Files.createDirectories(destination.parent)
        Files.writeString(
            destination,
            value,
            StandardCharsets.UTF_8
        )
    }
}

tasks.register('generateGreeting', GenerateGreeting) {
    nameFile.set(
        layout.projectDirectory.file('src/message/name.txt')
    )

    salutation.convention('Xin chào')

    outputFile.set(
        layout.buildDirectory.file('generated/greeting.txt')
    )
}
~~~

**Why is this task safe for testing cache correctness?**

- `@CacheableTask` allows Gradle to store/restore outputs when Build Cache is enabled.
- `@InputFile` declares the source file; `@PathSensitive(RELATIVE)` fits because relative path/content matters without depending on absolute workspace paths.
- `@Input Property<String>` is the salutation; it does not read environment variables or hidden secrets.
- `@OutputFile` is a single output file owned by the task.
- `@TaskAction` reads only declared inputs and writes only the declared output; it does not call `project.file` or access mutable `Project` state at execution time.
- UTF-8 and fixed `\n` keep output bytes consistent across OSes for this content.
- Uses no `Random`, time, network, or static mutable state.
- Does not cache a task with upload/deploy side effects.

### 8.4. `src/message/name.txt`

~~~text
Linh
~~~

### 8.5. `src/main/java/demo/GreetingReader.java`

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class GreetingReader {
    private GreetingReader() {
    }

    public static String read(Path path) throws IOException {
        return Files.readString(path, StandardCharsets.UTF_8)
            .stripTrailing();
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Expected path to greeting file"
            );
        }

        System.out.println(read(Path.of(args[0])));
    }
}
~~~

Java 17 supports `Files.readString`, `Path.of`, and `String.stripTrailing`. `GreetingReader` does not depend on Gradle APIs and knows nothing about remote caches; it simply reads an artifact file on the filesystem.

### 8.6. `src/test/java/demo/GreetingReaderTest.java`

~~~java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class GreetingReaderTest {
    @TempDir
    Path temporaryDirectory;

    @Test
    void readsUtf8File() throws IOException {
        Path file = temporaryDirectory.resolve("greeting.txt");
        Files.writeString(
            file,
            "Xin chào, Linh!\n",
            StandardCharsets.UTF_8
        );

        assertEquals(
            "Xin chào, Linh!",
            GreetingReader.read(file)
        );
    }

    @Test
    void keepsInternalCharacters() throws IOException {
        Path file = temporaryDirectory.resolve("greeting2.txt");
        Files.writeString(
            file,
            "Xin chào, Mai!\n",
            StandardCharsets.UTF_8
        );

        assertEquals(
            "Xin chào, Mai!",
            GreetingReader.read(file)
        );
    }
}
~~~

These two JUnit Jupiter tests verify the Java reader; they **do not** prove remote server ACLs. Never treat a passing `test` as proof that a production cache is trustworthy; Section 10 covers separate tests for `GET`/`PUT` permissions and namespaces.

### 8.7. Running Local Cache Without a Server

From root:

~~~bash
./gradlew clean test generateGreeting --build-cache --info
~~~

Expected generated artifact:

~~~text
build/generated/greeting.txt
~~~

File content (with trailing LF):

~~~text
Xin chào, Linh!
~~~

`test` has two passing methods once JUnit dependencies resolve. On Windows PowerShell:

~~~powershell
.\gradlew.bat clean test generateGreeting --build-cache --info
Get-Content build/generated/greeting.txt
~~~

**Do not set remote URL/credentials:** when `GRADLE_REMOTE_CACHE_URL` is absent, `settings.gradle` uses only the local cache.

### 8.8. Reading the Artifact with Java 17

After running `classes`/`test` to compile main sources:

~~~bash
java -cp build/classes/java/main \
    demo.GreetingReader build/generated/greeting.txt
~~~

Exact stdout of the Java program:

~~~text
Xin chào, Linh!
~~~

To check Java sources independently of Gradle `JavaCompile`:

~~~bash
mkdir -p manual-classes

javac -encoding UTF-8 \
    -d manual-classes \
    src/main/java/demo/GreetingReader.java

java -cp manual-classes \
    demo.GreetingReader build/generated/greeting.txt
~~~

Result remains:

~~~text
Xin chào, Linh!
~~~

`javac` and `java` **do not run `generateGreeting` and perform no cache lookups**. `build/generated/greeting.txt` must already be generated via Gradle. This verifies Java source and output bytes, not server authorization.

### 8.9. When Do You See `UP-TO-DATE` vs. `FROM-CACHE`?

First run:

~~~bash
./gradlew generateGreeting --build-cache --info
~~~

You can observe the task executing and the output cache entry being stored.

Run again with the same inputs:

~~~bash
./gradlew generateGreeting --build-cache --info
~~~

Typically reports `UP-TO-DATE` because local task history/outputs have not changed.

Run:

~~~bash
./gradlew clean generateGreeting --build-cache --info
~~~

if the local cache holds the entry and the cache key matches, it can report `FROM-CACHE`. If the entry is missing, evicted, or the key changed, the task re-executes.

**Never guarantee `FROM-CACHE` unconditionally:** it is an expected possibility depending on cache state. Producing the right output is what matters.

### 8.10. Changing Input and Verifying Stale Output Is Not Used

Edit `src/message/name.txt` to:

~~~text
Mai
~~~

Run:

~~~bash
./gradlew generateGreeting --build-cache --info
~~~

Expected content:

~~~text
Xin chào, Mai!
~~~

Because the input file content changed, the cache key/input snapshot changed. If a cached output for `Mai` exists, Gradle can restore it; otherwise the task action runs. In either case, the output **must no longer say "Linh."**

Similarly, changing `salutation.convention('Xin chào')` to `'Chào'` (on a learning branch) updates the output to:

~~~text
Chào, Mai!
~~~

That is a declared `@Input` scalar, so the output changes legitimately.

### 8.11. Connecting Practice to Security Policy

A task with complete inputs and deterministic output is a **necessary condition** for a shared cache to behave correctly, yet **insufficient** against an actor with write permissions:

- Task correctness: Gradle computes the right key.
- Producer correctness: trusted builds produce expected bytes.
- Storage integrity: backend cannot be tampered with.
- Authorization: readers cannot `PUT`; trusted writers can `PUT` with auditing.
- Distribution: untrusted builds cannot pollute the trusted namespace.

Even a simple task like `GenerateGreeting` in the lab must sit behind server-side ACLs when using a shared remote cache.

---

## 9. Connecting a Remote Cache Once Server and ACLs Are Prepared

### 9.1. Developer Read-Only Mode

Conceptual environment setup:

~~~text
GRADLE_REMOTE_CACHE_URL=https://cache.example.org/cache/trusted/
CACHE_READ_USER=<reader-identity>
CACHE_READ_PASSWORD=<injected-secret>
CACHE_ALLOW_WRITE=false
~~~

The two lines with `<...>` are **values supplied by a credential store**, not literal passwords to commit. Neither `CACHE_WRITE_USER` nor `CACHE_WRITE_PASSWORD` exists on developer machines. The server must reject any `PUT` from the reader identity.

Once the environment is configured securely by CI/developer tooling:

~~~bash
./gradlew clean generateGreeting --build-cache --info
~~~

If the remote holds a matching key entry, Gradle can `GET` the output and report `FROM-CACHE`. If absent, the task runs and **does not `PUT`** to the remote because `push=false`. The Local Build Cache may still store the entry.

### 9.2. Trusted CI Writer Mode

In a protected CI job **authorized to populate the remote cache**, the secret store injects:

~~~text
GRADLE_REMOTE_CACHE_URL=https://cache.example.org/cache/trusted/
CACHE_ALLOW_WRITE=true
CACHE_WRITE_USER=<writer-identity>
CACHE_WRITE_PASSWORD=<injected-secret>
~~~

The writer identity only has write access to the designated trusted namespace, not server-wide admin rights. The pipeline should use a clean workspace and run only code from trusted commits/workflows. The job command may be:

~~~bash
./gradlew clean test generateGreeting --build-cache --info
~~~

`GenerateGreeting` or cacheable Java compilation/test tasks may `PUT` outputs if they executed, `push=true`, and the backend accepts them. **Do not assume `PUT` succeeded merely because the job passed**: inspect cache service logs and build diagnostic records, distinguishing cache hits/misses, cacheable status, and backend responses.

### 9.3. Why There Is No "Shortcut" for a PR Writer

Never use:

~~~groovy
push = System.getenv('CI') == 'true'
~~~

as the sole security policy. This is an **anti-pattern**, because untrusted PR CI typically also sets `CI=true`. If PR code can reach writer credentials, it can modify behavior to write to the cache or exfiltrate credentials.

Use **protected branch/workflow jobs, credential scoping, and server ACLs**. The client flag merely expresses the role within an already-authorized job.

### 9.4. Partitioning Namespaces on the Server, Not Only in URL Strings

You can configure:

~~~text
https://cache.example.org/cache/trusted/
https://cache.example.org/cache/untrusted/
~~~

yet the server must enforce that readers/writers of namespace A cannot access namespace B. If a proxy strips prefixes before the backend checks ACLs or both URLs map to the same unguarded storage bucket, separation is purely cosmetic.

Add tests verifying **cross-namespace `PUT`** is rejected and **cross-namespace `GET`** does not leak private data.

---

## 10. Testing Real Remote Cache Permissions: A Matrix Without Polluting Production

Never test security on a production namespace using arbitrary entries. Use an **isolated test namespace** provisioned by the cache admin with TTL and permissions matching production. The goal is to confirm server enforcement.

### 10.1. Four Test Groups

**Group A — Reader authn/authz:**

- Valid reader credential can `GET` an allowed entry.
- Reader cannot `PUT`, even if a client sends a direct HTTP request.
- Reader cannot delete/overwrite an existing entry.
- Reader cannot read another restricted private namespace when ACLs forbid it.

**Group B — Writer authn/authz:**

- Protected CI writer can `GET` and `PUT` only in its assigned namespace.
- Writer lacks admin privileges, cannot alter ACLs, and cannot access other namespaces.
- Revoking the writer token causes new requests to be denied.
- Audits capture identity, timestamp, namespace, and request outcome.

**Group C — Isolation:**

- PR runner lacks writer secrets.
- Fork runner lacks private reader secrets.
- Untrusted jobs share neither `GRADLE_USER_HOME`, daemon, nor init scripts with trusted writers.
- Untrusted namespaces cannot populate the trusted cache.
- Cache URLs/credentials never appear in job logs.

**Group D — Correctness:**

- Trusted clean build produces accurate output bytes.
- Read-only developer build reuses that exact output when inputs match.
- Changing source inputs changes the cache key; stale outputs are never returned.
- Clean rebuild without cache on the same source/toolchain produces an equivalent artifact.
- Release job does not use remote cache outputs as release artifacts per security policy.

### 10.2. Test Cases and Oracle Table

| Test | Identity | Request | Expected Server Result |
| --- | --- | --- | --- |
| A1 | Reader | `GET` existing lab key | `200`, valid lab content |
| A2 | Reader | `PUT` lab key | **`403`/`401`**, object unchanged |
| A3 | Reader | `GET` restricted other namespace | **`403`/`401`** |
| B1 | Trusted writer | `PUT` lab key | `2xx` |
| B2 | Trusted writer | `GET` same lab key | `200` |
| B3 | Trusted writer | `PUT` outside assigned namespace | **`403`** |
| C1 | No auth | `GET` private lab key | **`401`/`403`** |
| C2 | Revoked writer | `PUT` lab key | **`401`/`403`** |
| D1 | Developer Gradle reader | `--build-cache` task with matching key | May `FROM-CACHE`, output correct |
| D2 | Developer Gradle reader | Task input changed | Output changes accurately |
| D3 | Fresh release runner | `--no-build-cache` | Fresh artifact built from trusted inputs |

Server API tests can use the platform team's HTTP testing tools, yet **never send an arbitrary cache entry to the trusted production namespace** just to test `PUT`. Use a dedicated test namespace/canary object, and never replace Gradle-computed task cache keys with arbitrary data in production.

### 10.3. What Can Be Verified via the Gradle CLI Alone?

~~~bash
./gradlew clean generateGreeting --build-cache --info
~~~

reports task execution/cache hits/misses at the Gradle level and can log backend errors. However, when `push=false`, the client **never sends a `PUT`**, so that command **does not prove** the server rejects writes from the reader.

To prove a reader cannot write, you need a **server-side negative authorization test** or security test harness sending a controlled `PUT` to the lab namespace and confirming **`403`** with storage unchanged. This is the major difference between a **client policy test** and an **ACL enforcement test**.

### 10.4. Measuring Performance Without Sacrificing Integrity

A healthy shared cache should measure:

- Remote hit rate for compile/test/cacheable custom tasks.
- Download duration vs. re-running the task action.
- Bytes transferred and storage eviction.
- Cache misses caused by OS/JDK/encoding/paths.
- Count of cached entries from trusted CI and frequency of clean builds.
- Rate of auth failures/denied `PUT`s, without treating `403` as a performance defect.
- Output hash differences between clean rebuilds and cache restorations.
- Incidents/quarantines and credential revocation time.

Never incentivize "highest possible hit rate" KPIs if it forces granting write permissions to every developer. **Integrity and provenance** come first; speedup comes second.

---

## 11. Only Correct Tasks Produce Safely Reusable Cache Entries

### 11.1. Missing Declared Inputs: Poisoned Outputs Without an Attacker

A custom task:

~~~groovy
tasks.register('badReport') {
    outputs.file(layout.buildDirectory.file('report.txt'))

    doLast {
        // Input affects output yet is not declared to Gradle.
        def region = System.getenv('DEPLOY_REGION') ?: 'local'
        def out = layout.buildDirectory.file('report.txt').get().asFile
        out.parentFile.mkdirs()
        out.text = region
    }
}
~~~

This is an **anti-pattern**:

- `DEPLOY_REGION` is not declared as an input.
- The closure captures project layout into execution, causing Configuration Cache issues.
- Output can change when env changes without Gradle knowing.
- If the task is made cacheable via another plugin, wrong results can be shared.

When output depends on environment, wire `providers.environmentVariable('DEPLOY_REGION')` into an `@Input Property<String>`; the task action only reads the property. Or if the task has deploy side effects, **it must not be cacheable** even with `region` declared as an input.

### 11.2. Reproducibility Must Be Demonstrated

Identical inputs/toolchains should produce **identical output bytes**. Sources of non-determinism include:

- Java compiler vendor/minor version or annotation processors emitting timestamps.
- Default OS line endings and encodings.
- Absolute workspace paths embedded into outputs.
- Locale/timezone/system clock.
- Non-deterministic file traversal order.
- Unpinned network responses.
- Dynamic/SNAPSHOT dependencies.
- Shared mutable state or concurrency races.
- Overlapping outputs between two tasks.
- Secrets or host-specific files embedded into generated artifacts.

Measure SHA-256 across two clean, independent workspaces and compare results. **Matching hashes** confirm byte equality for an artifact, but do not prove producer trustworthiness on their own: connect them to source/toolchain/workflow provenance.

### 11.3. Dependency Locking and Dependency Verification

Gradle provides **dependency locking** and **dependency verification** to curb version drift and verify third-party artifacts. They help ensure trusted CI producers use the right plugins/libraries.

However:

- Dependency verification applies to dependencies per metadata/checksums/signatures.
- Build Cache outputs are results of individual tasks.
- Dependency verification **does not sign cache entries produced by trusted CI**.
- Secure dependencies do not replace remote cache ACLs.
- A malicious plugin running inside the Gradle process can still alter build logic or leak secrets if granted permissions.

Combine trusted sources/toolchains, dependency integrity, CI isolation, and cache ACLs.

### 11.4. Cache Only Pure Tasks with Declared Outputs

Do not annotate `@CacheableTask` on:

- Deploy/upload/publish/signing operations with side effects.
- Database migrations/remote mutations.
- Sending emails or creating tickets.
- Tasks executing external commands with unmodeled inputs/outputs.
- Tasks fetching live network data not snapshotted as inputs.
- Tasks generating outputs with random tokens/timestamps meant to differ per invocation.
- Tasks that only print logs with no restorable artifact.

If a task action must execute every time for an essential side effect, skipping it via a Build Cache hit is **wrong behavior**. Use caching only on tasks proven deterministic with declared outputs.

### 11.5. Secrets Must Never Appear in Cached Outputs

Never write API tokens, private keys, credentials, secret-bearing environments, internal personal data, or signed artifacts carrying sensitive material into cacheable outputs. A remote cache is **shared storage**; read permissions of another developer or CI job may suffice to retrieve that content.

For release signing, tasks using private keys must run in a trusted environment without embedding keys into generated classes/logs/cache artifacts. Classify generated outputs by sensitivity before enabling remote caching.

---

## 12. Protecting the Gradle Wrapper, Build Logic, and Local State

Restricting remote cache `PUT` is insufficient if the **trusted CI producer itself is compromised**.

### 12.1. Gradle Wrapper and Distribution

The Gradle Wrapper runs **before** build script security checks:

- Verify `gradle/wrapper/gradle-wrapper.jar` via checksum/signature from a trusted Gradle source.
- Pin the Gradle distribution version and `distributionSha256Sum` in Wrapper properties where appropriate.
- Download only over HTTPS or a trusted mirror.
- Review every PR modifying `gradlew`, `gradlew.bat`, `gradle-wrapper.jar`, or `gradle-wrapper.properties`.
- Never run a Wrapper from an untrusted repository on a machine holding writer credentials.

These are prerequisites for a trusted cache writer: if the tool is swapped before the build runs, the server can still receive untrusted outputs even under a protected CI identity.

### 12.2. Build Logic Can Execute Arbitrary Code

Early execution surfaces:

- `settings.gradle`/`build.gradle` or Kotlin DSL counterparts.
- `buildSrc` and included builds `build-logic`.
- `init.gradle`/`~/.gradle/init.d`, CLI `--init-script`.
- Precompiled/binary Gradle plugins downloaded from repositories.
- Remote `apply from:` scripts.
- CI workflow files and custom action scripts.

Never run untrusted build logic with writer secrets. A protected branch is not enough if the server/CI lets an unreviewed workflow add a job into the trusted environment.

### 12.3. `GRADLE_USER_HOME` and Daemon

Gradle User Home contains plugin/dependency caches, potentially credentials, and init scripts. For CI:

- Create a **separate private Gradle User Home per trust domain/job** when needed.
- Never share daemons between untrusted forks and protected writer jobs.
- Never mount `~/.gradle/init.d` created by an untrusted job into a trusted job.
- Never share `.gradle/configuration-cache` directories across untrusted runners.
- Clean ephemeral workspaces before trusted writer/release runs.
- Verify permissions on `~/.gradle` and files holding credentials.

On POSIX, a hardening pattern can be:

~~~bash
chmod 700 "$HOME/.gradle"
chmod 600 "$HOME/.gradle/gradle.properties"
~~~

Run these only on directories genuinely owned by the managed user; omit the second command if `gradle.properties` does not exist. On Windows, use NTFS ACLs instead of `chmod`.

### 12.4. Configuration Cache Is a Separate Secrets Concern

`.gradle/configuration-cache` stores the configured task graph and can retain sensitive values/metadata if credentials are resolved/captured during configuration. Gradle encrypts cache state with a machine key inside Gradle User Home, yet if an attacker can read both the cache and the key, encryption is no longer a boundary.

Therefore:

- Never commit `.gradle/configuration-cache`.
- Never share it with untrusted workspaces.
- Never log task inputs containing secrets.
- Use credential providers where Gradle APIs support them.
- Avoid passing long-lived writer tokens into properties of cacheable tasks.

**Remote Build Cache ≠ Configuration Cache.** Both relate to supply-chain security, yet their concrete controls differ.

---

## 13. Release Artifacts: Why They Should Not Come from Remote Cache

A release plays a different role from a developer/test build:

- Users download the artifact trusting it came from an **approved source commit**.
- Teams may sign artifacts and generate provenance/SBOMs.
- Build/cache reuse can obscure actual binary origins if a cache or local state is compromised.
- Artifacts require reproducibility and a clean environment.

Gradle security best practices recommend building published artifacts in a **trusted pristine environment**, without relying on local/remote caches or incremental artifacts as a shortcut when publishing. This provides an extra layer of assurance beyond cache ACLs.

### 13.1. Distinguishing Fast Quality Pipelines from Trusted Release Pipelines

| Pipeline | Role | Build Cache Policy |
| --- | --- | --- |
| Developer local tests | Fast feedback | Local + remote reader if permitted |
| Internal PR CI tests | Check unmerged changes | Read-only or isolated cache |
| Trusted main CI checks | Post-merge checks and cache population | Trusted writer, clean producer |
| Release artifact generation | Produce binaries to sign and publish | **Fresh ephemeral**, `--no-build-cache` for artifact generation |
| Release validation | Hash/provenance/signature verification | Never trust a cache hit in place of attestation |

If your organization uses signed artifacts/provenance, apply it to **published artifacts**; never confuse "cache URL uses HTTPS" with a signed artifact.

### 13.2. Byte Equality and Provenance

A useful check across two clean trusted builds:

~~~bash
./gradlew clean assemble --no-build-cache
~~~

and then compute the artifact's SHA-256. Repeat in an **independent clean environment** with the same pinned source, Gradle/JDK/plugins/dependencies. Matching hashes demonstrate reproducibility under this test.

However, matching hashes alone **are not enough** to prove the producer was not compromised. Provenance must record commit, builder identity, workflow, dependency/toolchain versions, and approvals per release policy.

### 13.3. Never Cache Publish/Sign Tasks as Pure Transforms

Publish tasks have side effects pushing artifacts to remote registries; sign tasks use private keys to create integrity data. Never indiscriminately slap `@CacheableTask` on them to skip them via output caching. Even if a specialized system models signing outputs as deterministic local transforms, you must still evaluate key/signed-file security policy and never place them in a shared remote cache by default.

---

## 14. When Remote Cache Compromise Is Suspected: Incident Response

Do not just "run `clean`" and conclude the cache is clean. `clean` wipes workspace outputs, yet Gradle can pull the exact same malicious cache entry on the next run.

### 14.1. Seven Response Steps

1. **Stop writes:** disable/deny `PUT` in the trusted namespace, revoke potentially exposed writer credentials, and disable compromised identities.
2. **Stop consumption:** temporarily disable remote caching in affected builds; use `--no-build-cache` and avoid unverified local caches.
3. **Quarantine data:** quarantine/retire the namespace or purge affected entries via backend admin APIs; do not assume the Gradle CLI has a universal command to "purge all remote caches."
4. **Preserve evidence:** save audit logs, cache keys/namespaces, CI job IDs, commit SHAs, timestamps, hashes, and the incident timeline per retention/security policy.
5. **Assess blast radius:** identify consumers that pulled those entries, affected artifacts/test outputs, and whether compiled classes/generated files entered downstream builds or release pipelines.
6. **Clean rebuild:** from trusted sources/toolchains and ephemeral CI, disable output caches, run security/tests, and compare artifact hashes/provenance against baselines.
7. **Controlled recovery:** rotate reader/writer credentials, fix ACLs/namespaces, verify negative tests, and repopulate a fresh trusted namespace strictly from protected clean CI.

### 14.2. Why Deleting Local `build/` Is Not Enough

~~~bash
./gradlew clean build --build-cache
~~~

can still pull `FROM-CACHE` if the remote holds the entry. When cache contamination is suspected, a clean rebuild check should run:

~~~bash
./gradlew clean build --no-build-cache
~~~

on a **fresh trusted runner** with a private Gradle User Home. This is a far sounder verification; deleting `build/` inside an old workspace does not guarantee init scripts, plugin dependencies, or the remote cache are trustworthy.

### 14.3. Do Not Overwrite to "Fix" the Cache Under the Same Key

Re-putting a cache entry via CI may be rejected by backends disallowing overwrites or hit races across multiple producers. Do not rely on undocumented overwrite behavior. Administrators should **quarantine/retire the namespace** using backend-specific invalidation policies, and then let trusted producers repopulate data.

### 14.4. Write a Thorough Incident Report

A thorough report answers:

- Which cache backend, which namespace, and when?
- Which reader/writer identities had access when the incident occurred?
- Who/which CI job performed the `PUT`?
- Which cache keys/outputs/consumers were affected?
- Did any published artifacts incorporate cached bytes?
- Have credentials been revoked/rotated and denied `PUT`s verified?
- Have artifacts been rebuilt in a trusted pristine environment?
- What changes are needed to pipelines, ACLs, plugin checks, or reproducibility tests?

Never expose secrets or private cache contents in incident reports beyond authorized scopes.

---

## 15. Practical Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Developer has `push=false`, yet server accepts direct `PUT` | Server ACLs too broad | Issue `GET`-only reader identity; test `403` |
| PR job has `CACHE_WRITE_PASSWORD` | Misconfigured CI secret scoping | Revoke/rotate; block secrets for untrusted code |
| Reader receives `401` | Missing/invalid credentials | Check secret delivery; never hardcode |
| Reader receives `403` on `GET` | Lacks read permission for namespace | Check server policy; never auto-loosen permissions |
| Reader `PUT` receives `403` | ACL working as intended | Do not change into writer |
| Trusted CI `PUT` gets `403` | Writer lacks grant on target namespace | Check CI identity/server audit; never enable anonymous write |
| TLS handshake fails | Bad CA/certificate | Fix cert/trust store; never enable `allowUntrustedServer` |
| HTTP URL blocked by Gradle | Insecure transport | Use HTTPS; never enable `allowInsecureProtocol` |
| Frequent cache misses | Differing inputs, Gradle version, JDK, OS | Analyze cache keys/input normalization |
| `FROM-CACHE` yet output differs from expected | Cache poisoning or buggy task input tracking | Disable remote, clean rebuild, investigate producer/key |
| `UP-TO-DATE` despite source changes | Missing input declarations or buggy task implementation | Fix declared inputs/outputs |
| Dev can push despite `push=false` | Client modified/direct HTTP | Server ACL is the security boundary |
| Cache entry contains secrets | Task output leakage | Quarantine cache, rotate secrets, fix task |
| Fork PR reads private cache | Misconfigured namespace/read ACL | Revoke reader access; separate public/private |
| Build ignores remote despite URL set | Settings misconfigured/cache disabled | Check `settings.gradle`, `--build-cache --info` |
| `clean build` still fetches malicious output | Remote cache still holds entry | `--no-build-cache` on fresh runner |
| Published artifact diverges from source hash | Broken build provenance/caching | Rebuild in trusted pristine env; audit chain |
| Gradle logs accidentally print password | Faulty build script/CI logging | Remove logging, rotate secret, mask |
| PR edits workflow to reach privileged job | Wrong workflow events/permissions | Protected environments, no untrusted code with secrets |
| Multiple repos share one namespace writer | Unseparated trust domains | Split namespaces/identities and ACLs |
| TestKit passes yet server ACL is open | Local fixture does not test external server | Server-side negative HTTP auth tests |
| Shared local cache between PR/main runner | Faulty Gradle User Home/daemon isolation | Private ephemeral homes per trust domain |
| Dependency verification enabled yet cache still risky | Two different trust boundaries | Separate cache ACLs, separate provenance |
| Release job uses cached outputs | Publish policy lacks pristine builds | Clean build `--no-build-cache` on trusted runner |
| Backend unavailable yet task still runs | Cache is an optimization, not source of truth | Handle availability separately; never loosen ACLs |

### 15.1. Reading Logs Accurately

~~~bash
./gradlew clean test generateGreeting --build-cache --info
~~~

`--info` helps observe cache decisions, but does not guarantee full server ACL visibility—especially when `push=false` means the client never attempts a `PUT`. To prove `403`/`401` and auditing, inspect **cache service logs** alongside negative auth tests.

### 15.2. Never Fix Things the Wrong Way

- Never give readers the writer password "to avoid 403."
- Never enable anonymous `PUT` to fix cache misses.
- Never add `allowUntrustedServer=true` when certs fail.
- Never keep tokens in Git repositories or Gradle Build Scans.
- Never use `CI=true` as a security role.
- Never place fork PRs into the same trusted namespace with writer access.
- Never merely delete `build/` when cache poisoning is suspected.
- Never assume `FROM-CACHE` equals security-reviewed.
- Never treat dependency verification as a substitute for remote cache signatures.
- Never cache publish/deploy tasks just to make CI faster.

---

## 16. Practical Exercises with Answers

### Exercise 1 — Does the Gradle Remote Cache Sign Entries?

**Answer:** Per Gradle 9.9 security docs, the Build Cache does not sign/verify signatures on cache entries. You must trust writer identities, server ACLs, CI producers, and output data.

### Exercise 2 — A Reader Has `push=false`, So the Server Need Not Block `PUT`?

**Answer:** False. `push=false` is a client setting. Anyone can modify the client or send direct HTTP requests; the server must enforce that readers have no `PUT` permission.

### Exercise 3 — What Risk Arises When Developers Have Write Access to a Shared Remote Cache?

**Answer:** A developer workspace can change mid-task; missing input tracking or untrusted build logic can produce wrong entries shared with CI/teammates. Hence developers should only pull, while trusted clean CI populates.

### Exercise 4 — Should a Fork PR Receive Reader Secrets for an Internal Cache?

**Answer:** By default no, especially when the cache holds private compiled sources/metadata. If a public cache for forks is needed, use a dedicated namespace matching data classification.

### Exercise 5 — Is Protected Branch CI Using `push=true` Enough for Safety?

**Answer:** Not enough. Credentials must be protected, runners clean, build logic/dependencies/Wrapper trustworthy, server ACLs accurate, auditing active, and task outputs deterministic.

### Exercise 6 — Does HTTP Basic Automatically Create Read-Only Permissions?

**Answer:** No. It carries credentials for backend authentication; the server decides whether a reader gets `GET` without `PUT`.

### Exercise 7 — Why Does HTTPS Not Prove an Output Is Trustworthy?

**Answer:** HTTPS protects the connection to an authenticated server, yet if the server is compromised or a writer is malicious, outputs remain untrustworthy. You need ACLs/producer trust and artifact integrity controls.

### Exercise 8 — Does a Gradle Cache Key Equal a Content Signature?

**Answer:** No. The key maps inputs/implementation for reuse; it does not prove origin or signature of the output.

### Exercise 9 — Should `allowUntrustedServer=true` Be Enabled for a Self-Signed Server?

**Answer:** Not in production. Install the internal CA/trust store properly so the Gradle JVM verifies the server. Disabling verification opens MITM risks.

### Exercise 10 — Will the Demo Run If `GRADLE_REMOTE_CACHE_URL` Is Unset?

**Answer:** Yes. `settings.gradle` configures remote caching only when the endpoint is present. With `--build-cache`, the local cache still works.

### Exercise 11 — A Reader Connects to Remote Yet Sees No `FROM-CACHE`—Is That a 403?

**Answer:** Not necessarily. It could be a cache miss, non-cacheable output, caching disabled, or a different key. Inspect logs/backend responses rather than guessing from a missing status.

### Exercise 12 — Is `clean build --build-cache` Truly a Clean Output Producer?

**Answer:** Not guaranteed. `clean` deletes local outputs, yet Gradle can restore outputs from the Build Cache. When investigating integrity or releasing artifacts, use a fresh runner and `--no-build-cache`.

### Exercise 13 — Should a Release Job Pull JARs from Remote Cache?

**Answer:** Gradle security best practices recommend building published artifacts in a trusted pristine environment without relying on cached outputs. Separate fast test pipelines from trusted release builds.

### Exercise 14 — Is It Okay for a Cacheable Task to Read `System.getenv('TOKEN')` and Write It to a Report?

**Answer:** No. The secret leaks into shared cache outputs; even adding `@Input` does not fix that exposure. Redesign so secrets never enter artifacts; publish/deploy operations are generally non-cacheable.

### Exercise 15 — Why Must Negative `PUT` Be Tested on the Server?

**Answer:** A Gradle reader client with `push=false` never sends `PUT`, so a passing build only checks client behavior. Proving the server actually denies `PUT` requires an authorization test in the lab namespace.

### Exercise 16 — Are Distinct URL Prefixes Alone Enough for Cache Namespaces?

**Answer:** No. The backend must enforce ACLs across prefixes/tenants. If all prefixes map to shared unguarded storage, isolation is in name only.

### Exercise 17 — What Is the First Action When Cache Poisoning Is Suspected?

**Answer:** Block writes/reads in the affected trust domain, revoke writer credentials, and quarantine the namespace; then investigate and run a trusted clean rebuild. Never just run `clean` and re-enable caching.

### Exercise 18 — Does the Java Reader Printing "Xin chào, Linh!" Prove the Cache Server Is Secure?

**Answer:** No. It proves the Java code/output file works with demo inputs. Server ACLs must be verified independently via identities, `GET`/`PUT` denials, and audits.

### Exercise 19 — Can Build Cache Be Used for Developer Unit Tests?

**Answer:** Yes, provided task inputs/outputs are accurate, reader trust is appropriate, and the remote cache is securely governed. Do not disable all caching just because the release pipeline needs pristine builds.

### Exercise 20 — What Must Be Logged When Auditing a Trusted Writer?

**Answer:** Service account, protected branch/workflow status, commit SHA, Gradle/Java/plugin versions, cache namespace, key/`PUT` events, job identity, retention, and artifact provenance if used.

### Exercise 21 — What If a Third-Party Gradle Plugin Embeds Timestamps in Generated Files?

**Answer:** Output is non-deterministic; the shared cache can hold varying data for identical declared inputs. Fix/pin the plugin, model inputs, or disable caching for that task until correctness is assured.

### Exercise 22 — Why Must Fork PRs Not Share a Daemon with a Trusted Writer?

**Answer:** The daemon and Gradle User Home can retain state/init scripts/caches/credentials across invocations. Isolate trust domains and use ephemeral agents.

### Exercise 23 — Can a Private Signing Key Be Reused as a Writer Credential?

**Answer:** No. Separate secrets by purpose. Signing keys belong to release signing in trusted jobs; cache writer identities only hold `PUT` rights on a cache namespace, never signing/publishing rights.

### Exercise 24 — Does a Cache Hit Guarantee Tests Actually Re-Ran?

**Answer:** No. `FROM-CACHE` means the task action could be skipped and outputs restored. For security-critical checks, evaluate whether reuse is acceptable or actual test execution in trusted clean release verification is required.

---

## 17. Checklist for Deploying a Secure Remote Cache

1. Have you distinguished remote Build Cache from Configuration Cache, dependency cache, and publishing repositories?
2. Have you verified the Gradle Wrapper/distribution from trusted sources?
3. Do all remote cache URLs use HTTPS with verified TLS certs?
4. Are `allowUntrustedServer`/`allowInsecureProtocol` disabled in production?
5. Does the backend enforce mandatory authentication?
6. Are reader credentials **unable to `PUT`** on the server?
7. Are writer credentials scoped solely to their assigned namespace?
8. Are writer secrets issued only to protected trusted CI jobs?
9. Do developer builds set `push=false` and hold no writer credentials?
10. Do internal PR jobs receive no writer secrets?
11. Do external fork PRs receive no private cache credentials unless authorized to read?
12. Are cache namespaces separated by trust level/repository/data sensitivity?
13. Does the server enforce namespace isolation and pass negative `403`/`401` tests?
14. Does CI use ephemeral runners and separate Gradle User Homes across trust domains?
15. Are daemons/init scripts prevented from leaking from untrusted jobs to trusted writers?
16. Are `GET`/`PUT`/write identities, job IDs, and commit metadata audited?
17. Are TTL/rotation/revocation and entry quarantine procedures defined?
18. Do cached tasks have complete declared inputs/outputs and deterministic results?
19. Are secrets and private keys kept out of cacheable task outputs?
20. Are the trusted writer's build logic/dependencies/Wrapper/plugins reviewed/verified?
21. Is the trusted cache populated from clean CI rather than developer local workspaces?
22. Do you verify outputs still match sources/inputs even on remote cache hits?
23. Are publish/release pipelines prevented from substituting cache artifacts for trusted pristine builds?
24. Do you run negative tests for reader `PUT`, untrusted namespace `PUT`, and unauthenticated private `GET`?
25. Do you compare artifact hashes between clean builds and cached builds in appropriate workflows?
26. Are cache availability issues kept distinct from artifact integrity issues?
27. When poisoning is suspected, can you disable remote/caching, revoke credentials, and clean rebuild?
28. Are server credentials never hardcoded, committed, or printed in logs?
29. Is there a Gradle/JDK/OS/plugin support matrix for sharing the remote cache?
30. Are issued permissions periodically reviewed and updated as personnel/CI workflows change?

## 18. Official References

- [Gradle 9.9 — Securing the Build Tool](https://docs.gradle.org/9.9.0/userguide/securing_build_tool.html): Wrapper/build-logic boundaries, remote cache poisoning, reader/writer ACLs, HTTPS, namespace separation, Gradle User Home, and daemon.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): cache keys, local/remote cache, `HttpBuildCache`, `GET`/`PUT`, `push`, and authentication.
- [Gradle — Use Cases for the Build Cache](https://docs.gradle.org/current/userguide/build_cache_use_cases.html): trusted CI producers, developer pull-only, and clean builds.
- [Gradle — Best Practices for Security](https://docs.gradle.org/current/userguide/best_practices_security.html): trusted clean/ephemeral builds when publishing artifacts, supply-chain security.
- [Gradle — Securing Gradle Builds](https://docs.gradle.org/current/userguide/security.html): repository, dependency, and build-tool layers and poisoned cache risks.
- [Gradle — HttpBuildCache DSL](https://docs.gradle.org/current/dsl/org.gradle.caching.http.HttpBuildCache.html): `url`, `push`, `enabled`, credentials, TLS verification.
- [Gradle — Common Caching Problems](https://docs.gradle.org/current/userguide/common_caching_problems.html): missing inputs, non-repeatable outputs, OS/JDK differences, overlapping outputs.
- [Gradle — Build Cache Concepts](https://docs.gradle.org/current/userguide/build_cache_concepts.html): cache key, relocatability, repeatability, and task output semantics.
- [Gradle — Task Output Caching](https://docs.gradle.org/current/userguide/build_cache.html#sec:task_output_caching): task cacheability and output reuse.
- [Gradle — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): `@CacheableTask`, `@InputFile`, `@Input`, `@OutputFile`.
- [Gradle — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_build.html): up-to-date checks and input/output tracking.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksum/signature verification for dependencies, distinct from cache entries.
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): secrets, serialization, and configuration inputs.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): pinning and verifying distributions.
- [Gradle — Build Services](https://docs.gradle.org/current/userguide/build_services.html): safe shared resources for tasks when needed.

**Conclusion:** A Remote Build Cache can save substantial time, yet it is **not a self-verifying artifact source**. Restricting server-side writes to trusted writers, withholding secrets from untrusted code, enforcing HTTPS/namespace isolation, building deterministic tasks, and maintaining a clean release pipeline are the minimum conditions to gain speed without compromising build result trustworthiness.
