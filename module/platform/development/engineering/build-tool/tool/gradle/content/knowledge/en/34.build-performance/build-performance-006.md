# Using --profile and Build Scan with Data-Sharing Considerations

## 1. The Problem: The Gradle Build Is Slow, But Where?

A Java build can spend time in Gradle/JVM startup, settings, `buildSrc`, applying plugins, configuring hundreds of projects, resolving dependency metadata, downloading JARs, compiling, running tests, or packaging. The line `BUILD SUCCESSFUL in ...` tells you only the total time of an invocation, not where the bottleneck lies.

Gradle provides two primary observability tools:

- **`--profile`**: generates a **local HTML report** covering build phases and tasks. It is the right starting point when you only need internal analysis without exposing build metadata.
- **Build Scan** (typically enabled via **`--scan`** or the **Develocity** plugin): captures detailed build data for inspecting performance, timelines, dependencies, cache outcomes, tests, environment, and failures. When published, data is **transmitted to a Build Scan/Develocity server** and authorized viewers can inspect it via a URL.

**Most important rule:** Build Scan is deeper for root-cause investigation, but you should never publish scans from sensitive codebases, CI pipelines, or client projects merely to share a link. Adopt a **local-first** workflow, review what data is about to be shared, verify the destination endpoint and access permissions, and publish only once policy and consent requirements are satisfied.

After this lesson under **Build Tool Gradle → Build Performance**, you will be able to:

1. Generate, open, and accurately interpret `--profile` reports.
2. Distinguish startup, configuration, dependency resolution, and task execution; understand why wall-clock differs from the sum of parallel task durations.
3. Set up fair benchmarks across clean, warm, incremental, and cache-enabled builds.
4. Use Build Scan to pinpoint long-running tasks, the critical path, configuration bottlenecks, cache misses, and test failures.
5. Recognize the fields a Scan can record: project/task/test names, repository URLs, console logs, stack traces, user home, username/host/IP, and Gradle/JDK/OS details.
6. Choose between the public-link service and a private Develocity server; understand why a private-looking URL does not guarantee owner-only access.
7. Apply `--no-scan`, Develocity publishing policies, capture toggles, and obfuscation properly.
8. Follow an approval workflow, restrict recipients, manage retention, and respond if sensitive data is accidentally shared.

Examples use **Gradle Groovy DSL**, **Java 17+**, and the Gradle Wrapper. Any `--scan` commands are **optional and should only be run on non-sensitive or explicitly approved projects**.

## 2. Comparing --profile and Build Scan

| Criterion | Local `--profile` | Build Scan / `--scan` |
| --- | --- | --- |
| Purpose | Overview of build timing and phases. | Deep investigation and collaborative debugging via URL. |
| Command | `./gradlew build --profile` | `./gradlew build --scan` |
| Output | HTML in `build/reports/profile` of the root project. | Metadata/scan published to a service yielding a URL. |
| Auto-uploads? | **No, not from `--profile` alone**. | **Yes**, when scan publication succeeds. |
| Task-level detail | Basic breakdown. | Timeline, dependencies, cache outcomes, tests, and environment depending on plugin/version. |
| Offline viewing | Local HTML opens offline. | Requires access to the server hosting the scan. |
| Sharing scope | Local only until a user/CI uploads or copies HTML. | Public scan link or access controls on a private server. |
| Consent required? | No Build Scan service consent needed for local profiling. | Public service may require accepting Terms of Service. |
| Sensitive data | Project names, tasks/scripts, and timings can still leak if HTML is shared. | Console/test output, failure metadata, host/user/IP, dependencies, and more. |
| Limitations | Not a method-level CPU/heap profiler. | Not a security sandbox; does not optimize builds itself; publication uses network. |
| When to prefer | First step, or projects without approval. | Deep breakdown needed and data/server/access reviewed. |

**Important caveat:** if a project or CI pipeline **already configures Develocity to auto-publish every build**, then even a command running only `--profile` may still publish a scan from that configuration. Always check settings and CI integrations; never claim every invocation without `--scan` is guaranteed not to publish.

## 3. Build Lifecycle and How to Read Timings

Simplified path of a Gradle invocation:

```text
./gradlew <tasks>
    |
    +-- Startup: JVM, daemon, init scripts, wrapper
    |
    +-- Initialization: settings, projects, buildSrc/build logic
    |
    +-- Configuration: plugins, scripts, tasks, task graph
    |
    +-- Execution: resolving classpaths, compile/test/package
    |
    +-- Local HTML profile, or published Build Scan if permitted
```

This is an explanatory diagram, not a rigid sequence: dependency resolution can occur during configuration or execution, and multiple tasks run concurrently.

### 3.1. Wall-clock does not equal the sum of task durations

If `:core:compileJava` runs for 9 seconds, `:app:compileJava` for 8 seconds, and `:api:test` for 14 seconds, you **cannot** conclude the build took 31 seconds. Task executions can overlap, while startup and configuration consume time outside task timings.

A long task is not necessarily on the **critical path** delaying build completion. The Build Scan timeline shows dependency relationships, overlaps, and wait gaps. A local profile helps spot broad regions first.

### 3.2. Outcomes show whether real work occurred

| Task outcome | Meaning |
| --- | --- |
| `SUCCESS` | Task executed successfully. |
| `UP-TO-DATE` | Local outputs exist and input/output snapshots remain valid; not a build-cache restoration. |
| `FROM-CACHE` | Output restored from local or remote build cache. |
| `NO-SOURCE` | Source-processing task found no input sources. |
| `SKIPPED` | Skipped via condition, `enabled=false`, or exclusion. |
| `FAILED` | Task did not complete successfully. |

Running `build` the first time with many `SUCCESS` tasks does not perform the same effective work as a second run with many `UP-TO-DATE` tasks. Always record cache modes and task outcomes before comparing timings.

## 4. Generating a Local HTML Profile Report

### 4.1. Standard commands

Linux/macOS:

```bash
./gradlew help --profile --console=plain
./gradlew build --profile --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat help --profile --console=plain
.\gradlew.bat build --profile --console=plain
```

`help` typically involves minimal task execution and helps expose startup/configuration costs. `build` executes tasks according to the project's plugins. The two commands **do not measure the same workload**; never compare them as a before/after benchmark.

Default location:

```text
<root-project>/
└── build/
    └── reports/
        └── profile/
            ├── profile-<timestamp>.html
            └── ...
```

`profile-<timestamp>.html` is a **timestamped naming pattern**, not a literal filename. Each invocation can write a new report. Make sure you don't open a stale report and mistake it for proof an optimization worked.

### 4.2. Finding the newest generated report

Linux/macOS:

```bash
ls -lt build/reports/profile/
```

Windows PowerShell:

```powershell
Get-ChildItem .\build\reports\profile -Filter '*.html' |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 5 Name, LastWriteTime
```

These commands **read local files** and upload nothing to the cloud. You can open the HTML in a local browser. However, if CI automatically uploads all of `build/reports/**` to build artifacts or a public issue, even local reports become shared data.

### 4.3. Sections commonly shown in the report

| Section | What to look for | Where to investigate |
| --- | --- | --- |
| **Startup** | JVM startup, Gradle Daemon, init scripts, Wrapper bootstrap. | Cold daemon, JDK, init scripts, network distribution download. |
| **Settings and buildSrc** | Settings evaluation and `buildSrc` build logic. | Script I/O, `buildSrc` recompilation, plugin classpath. |
| **Loading Projects** | Constructing the project hierarchy. | Too many unnecessary modules? |
| **Configuring Projects** | Evaluating build scripts/plugins, configuring tasks. | Eager task realization, cross-project configuration, callbacks. |
| **Dependency Resolution** | Metadata/artifact resolution steps (varies by version/report). | Network/proxy/repos, dynamic versions, credentials, mirrors. |
| **Task Execution** | Executed tasks and timings. | Heavy compile/test/codegen, not up-to-date, cache misses. |

Exact layout varies across Gradle versions. Do not expect the local HTML profile to provide the granular tabs of Build Scan.

### 4.4. High startup or configuration time

If `./gradlew help --profile` is already slow without compiling any code:

1. Check `./gradlew --version` and whether the Daemon JVM is restarting every run.
2. Check if `settings.gradle`, `buildSrc`, or an included `build-logic` build performs I/O, network calls, or recompilation.
3. Prefer lazy task APIs (`tasks.register`, `tasks.named`, `configureEach`) over eager `create` or `tasks.all`.
4. Audit which plugins are applied across too many subprojects.
5. Test Configuration Cache if build logic is compatible, inspecting Gradle's compatibility reports instead of forcing it blindly.
6. For CPU profiling inside plugin code, use Gradle Profiler/JFR/async-profiler rather than guessing from total phase durations.

### 4.5. High Task Execution time

If `:app:test` takes most of the duration:

- Did the task actually run or was it `UP-TO-DATE`/`FROM-CACHE`?
- Do integration tests wait on network calls or external services?
- Are JVM forks/`maxParallelForks` sized appropriately for CPU and RAM?
- Are annotation processors, compiler flags, JDK version, or GC pauses contributing?
- Is an upstream task chained before tests lengthening the critical path?
- Is raising `org.gradle.workers.max` causing contention instead of speedups?

Do not optimize Java application code when the bottleneck is repository DNS or Gradle plugin configuration.

## 5. Runnable Java 17+ Lab Without Build Scan

To practice `--profile` safely, create a Java project with no external Maven dependencies.

### 5.1. Directory layout

```text
profile-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── src/main/java/example/ProfileDemo.java
```

Requires JDK 17+ and a compatible Gradle Wrapper. Wrapper files are created via `gradle wrapper` or `gradle init` using an installed Gradle; creating `build.gradle` alone does not generate the Wrapper.

### 5.2. settings.gradle

```groovy
rootProject.name = 'profile-lab'
```

### 5.3. Complete build.gradle

```groovy
plugins {
    id 'application'
}

group = 'example'
version = '1.0.0'

application {
    mainClass = 'example.ProfileDemo'
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
```

`application` applies the Java plugin and creates `compileJava`, `run`, `jar`, and `build`. `application.mainClass` sets the entry point for `run`; do not assume the plain JAR carries a `Main-Class` manifest attribute. `options.release=17` targets Java 17 bytecode/APIs, though it **does not download a JDK**. No `repositories` block is needed because the source uses only the Java standard library.

### 5.4. src/main/java/example/ProfileDemo.java

```java
package example;

public final class ProfileDemo {
    private ProfileDemo() {
    }

    public static void main(String[] args) {
        int end = args.length == 0
                ? 100
                : Integer.parseInt(args[0]);

        if (end < 1) {
            throw new IllegalArgumentException(
                    "end must be positive");
        }

        long sum = 0;
        for (int i = 1; i <= end; i++) {
            sum += i;
        }
        System.out.println("sum(1.." + end + ")=" + sum);
    }
}
```

Valid Java 17+ code. `sum = 100 * 101 / 2 = 5050` when `end=100`.

### 5.5. Build, run, and inspect stdout

Linux/macOS:

```bash
./gradlew clean run --args="100" --profile --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat clean run --args="100" --profile --console=plain
```

**Stdout from the Java main method alone:**

```text
sum(1..100)=5050
```

This is not the full Gradle console transcript: Gradle also prints task logs and the profile report path. Do not invent a fixed `BUILD SUCCESSFUL in Ns` timing message.

Without arguments:

```bash
./gradlew -q run
```

Java stdout:

```text
sum(1..100)=5050
```

Passing `end=10`:

```bash
./gradlew -q run --args="10"
```

Java stdout:

```text
sum(1..10)=55
```

### 5.6. Comparing cold/warm tasks

```bash
./gradlew clean build --profile --console=plain
./gradlew build --profile --console=plain
./gradlew build --profile --console=plain
```

The first command cleans project outputs before building; the next two can use up-to-date checks and caches. These represent **different output states**, not proof that edited code builds faster. On a machine with a warm build cache, even a clean build may report `FROM-CACHE` instead of executing, depending on tasks.

To inspect startup/configuration more closely:

```bash
./gradlew help --profile --console=plain
./gradlew help --profile --console=plain
```

The first invocation can be slower due to cold daemon/JVM/caches. Hold the Wrapper, JDK, and environment identical before interpreting differences.

### 5.7. Editing source to observe compilation

Make a deliberate edit to `ProfileDemo.java`, then run:

```bash
./gradlew build --profile --console=plain
```

The `compileJava` task re-runs because its source input changed, while configuration and unrelated task timings remain similar. Never compare a run where `compileJava` reported `SUCCESS` against one where it was `UP-TO-DATE` and claim a compiler optimization.

## 6. Benchmark Properly Before Optimizing

A single profile is **one sample**, not a scientific benchmark. Record at least:

| Field | What to record |
| --- | --- |
| Workload | Exact task request: `:app:test`, `build`, `help`. |
| Source | Git commit/branch and relevant build scripts. |
| Tools | Gradle Wrapper version, JDK vendor/version, OS. |
| Hardware | CPU/RAM class, SSD/HDD, CI runner type. |
| Daemon/cache | Cold/warm daemon, dependency cache, build cache, configuration cache. |
| Parallelism | `org.gradle.parallel`, worker count, test forks. |
| Network | Repository mirror/proxy/offline state. |
| Measurements | Wall-clock, phase durations, task outcomes, N runs, median/spread. |
| Data handling | Local HTML vs. published scan, approved server/access. |

### 6.1. Practical method

1. Pin Wrapper, JDK, and commit.
2. Define the benchmark scenario: **clean**, **warm**, or **incremental after source change**.
3. Warm up the Gradle Daemon/caches if measuring a warm build; otherwise record cold state explicitly.
4. Run multiple samples, discard warm-ups as appropriate, and compare the median rather than the fastest single run.
5. Check `SUCCESS`/`UP-TO-DATE`/`FROM-CACHE` task outcomes; do not compare different execution states as identical workloads.
6. Change **one variable** (plugin config, test suite, repository, JVM args) and re-measure.
7. Verify correctness: tests and build outputs still PASS.
8. For automated scenarios and multi-iteration sampling, use **Gradle Profiler**.

**Common pitfalls:** comparing a build that just downloaded the Gradle Wrapper/dependencies against a warmed build, comparing a `clean` run against a non-clean run, or sampling on a CPU-saturated CI runner. Do not blame every variance on Gradle.

## 7. Build Scan: Fine-Grained Observability

A Build Scan is a build record hosted on a Gradle/Develocity service. Once published and accessed by authorized viewers:

- **Performance:** breakdown of startup/configuration/dependency resolution/task execution.
- **Task timeline:** parallel tasks, bottlenecks, critical path, waiting intervals.
- **Task details:** task outcomes, cache operations/keys, and task dependency relationships.
- **Dependencies:** modules/versions, origin repositories, downloads, resolution errors.
- **Tests:** test class/method names, durations, failures, and console/test outputs per capture policy.
- **Environment:** Gradle version, Java/JVM, OS, daemon, hardware/resources depending on plugin.
- **Console:** build logs, warnings, failures, and stack traces.
- **Configuration:** plugin/script application costs, configuration cache diagnostics (version/plugin-dependent).

Do not mistake a Build Scan for an HTML file sitting inside the root project. **When published**, scan data leaves the build runner and goes to a server; a URL only exists after publication succeeds.

### 7.1. When does Build Scan supply the missing answer?

If `--profile` shows high task execution time without showing which task blocks others, Build Scan's timeline and critical path reveal overlaps and dependencies. If configuration is slow, the scan breaks down individual plugins and scripts. If CI is slower than local, compare Gradle/JDK, resource usage, dependency downloads, test durations, and cache outcomes.

Build Scan **does not fix performance automatically**, does not replace a method-level CPU profiler, and does not verify build correctness. For flame graphs, use JFR/async-profiler/Gradle Profiler with appropriate permissions.

## 8. Using --scan: Publication Is Sharing Data

Run only on a **public demo or explicitly approved build**:

```bash
./gradlew build --scan
```

Windows:

```powershell
.\gradlew.bat build --scan
```

Gradle may prompt you to accept the service's Terms of Service. After **publication succeeds**, the console prints a URL such as:

```text
Publishing Build Scan...
https://gradle.com/s/<scan-id>
```

This is merely an **illustrative URL pattern**, not a real scan. Do not accept terms or publish internal data on someone else's behalf without authorization. Gradle 9.x may auto-apply the Develocity plugin when `--scan` is passed if the build doesn't already apply it; exact behavior depends on the Gradle distribution and configuration.

### 8.1. Safety rules

- **Never** publish code/CI scans containing customer names, incident details, private repositories, or secrets.
- **Never** assume a scan is safe just because the URL looks hard to guess.
- **Never** post scan links on public GitHub issues, PR comments, or external Slack channels unless authorized.
- **Never** assume capture toggles or obfuscation redact every piece of sensitive data.
- **Never** rely on `--quiet` as a substitute for leak-free log design.

When unsure, **do not pass `--scan`**; use `--profile` and request approval before deeper sharing.

### 8.2. Getting only a local profile when a build auto-publishes

Some projects/CI setups apply the Develocity plugin configured to publish all builds. Per Develocity docs, `--no-scan` suppresses publication for that invocation:

```bash
./gradlew build --no-scan --profile --console=plain
```

This still creates the local profile. However, external CI wrappers or automation around Gradle may enforce separate rules, so verify your pipeline. `--no-scan` **does not retract previously published scans**, nor does it make a local report harmless if someone uploads it elsewhere.

## 9. What Data Can a Build Scan Collect?

According to **Develocity Gradle Plugin 4.5 User Manual, Appendix B: Captured Information**, typical categories include:

| Category | Possible data captured | Risk if shared |
| --- | --- | --- |
| Build identifiers | Project names, paths, requested tasks, CLI options. | Internal codenames, customer names, architecture. |
| Gradle plugins | Plugin IDs, versions, implementation classes/origins. | Internal tooling or known dependency vulnerabilities. |
| Dependencies | Group/name/version, origin repositories, artifact sizes, resolution errors, download URLs. | Private repo domains, dependency graph. |
| Task metadata | Task paths, outcomes, dependencies, build cache keys, names of input/output properties. | Build workflow and artifact names; property **values** are not all captured by default. |
| Tests | Test class/method names, durations, failures, output. | Names or exception payloads may leak sensitive data. |
| Console | Build output, compiler diagnostics, deprecations, stack traces. | Source snippets, accidentally printed tokens/secrets. |
| Environment | User home path, username, hostnames, local IPs, OS, JDK/JVM, CPU/RAM. | Machine/user identity, internal network details. |
| Resources | CPU/memory/disk/network usage, external process names (version/config-dependent). | Reveals runner workloads or installed tools. |
| Custom enrichment | Tags, custom values, links to CI/VCS/deploys. | Build authors might explicitly attach secrets to the scan. |

The documentation states it **does not capture all actual source files and output artifacts by default** like uploading the whole repository. However, **compiler errors, stack traces, and test failures can still expose source snippets or sensitive data**. Never say “it doesn't upload source” as if that meant “code contents cannot leak”.

Likewise, capturing **task input/output property names** does not mean every property **value** is automatically captured. Still, if a value gets printed in logs, exceptions, CLI arguments, or custom scan values, it can leak.

### 9.1. Anti-pattern: printing secrets to logs

```groovy
// ANTI-PATTERN - never use in a real build.
tasks.register('debugApiToken') {
    doLast {
        println System.getenv('API_TOKEN')
    }
}
```

If this task runs, its output can appear in console logs and Build Scans. `--quiet` is not a redaction guarantee; error logs and test failures can still be captured.

Proper practice: use CI secret managers and Gradle credential providers, and never print tokens or pass plaintext secrets via CLI flags like `-Ppassword=...` or `-Dtoken=...`. When diagnosing config, log only **present/missing** status, never secret values or hashes that could be correlated against secrets.

### 9.2. Test failures can leak data even without uploading source

**Simulated** example:

```text
Expected customer endpoint: private.api.example.internal
Actual customer endpoint:   staging.api.example.internal
```

A test failure like this reveals internal environments right inside the error message. If a real failure message contains an access token, merely disabling `testLogging` **may not strip all failure metadata**.

## 10. Who Can View a Scan After Publication?

### 10.1. Public-link Build Scan

Develocity docs note that scans on the public service are **viewable by anyone with its URL**. The URL is unique/unguessable and not listed in a public directory, yet **anyone holding the link can view it**. That is not equivalent to authenticated owner-only RBAC.

If the URL gets pasted into a public bug tracker, CI job logs, PR comments, or external chat, readers there gain access to the scan data.

### 10.2. Self-hosted Develocity server

An organization can run an internal Develocity endpoint with SSO, access controls, and retention policies. However, self-hosted **does not automatically mean** owner-only visibility; access depends on server configuration. Docs specify scans on a Develocity installation can be viewed by anyone able to access the server unless stricter restrictions are configured.

Before publishing, verify the endpoint against domain allowlists, HTTPS/certificates, login/SSO/RBAC, anonymous access settings, audit logs, retention, backups, data residency, and recipient permissions. Never fall back from a broken private server to the public service as an unapproved workaround.

## 11. Publishing to an Approved Develocity Server

### 11.1. CLI for Gradle 9.5+

Gradle 9.5.0+ documentation supports targeting a specific server via CLI option:

```bash
./gradlew build --develocity-url=https://develocity.example.com
```

The domain **develocity.example.com is illustrative only**, not your actual server. This command can **publish a scan** and must not be run without approval.

When using Gradle's auto-applied Develocity plugin, you can specify a compatible version:

```bash
./gradlew build \
  --develocity-url=https://develocity.example.com \
  --develocity-plugin-version=4.5.1
```

Per Gradle docs, auto-application with a URL requires plugin version **4.4.0** or newer. CLI version flags do not always override a plugin explicitly applied in build settings. The server may also require authentication even when the URL is provided.

Single-line Windows PowerShell:

```powershell
.\gradlew.bat build --develocity-url=https://develocity.example.com --develocity-plugin-version=4.5.1
```

This section is a **reference for environments approved to publish**, not a mandatory lab step.

### 11.2. Explicit Groovy DSL settings.gradle

A project with an approved server can declare:

```groovy
plugins {
    id 'com.gradle.develocity' version '4.5.1'
}

develocity {
    server = 'https://develocity.example.com'
    buildScan {
        publishing.onlyIf { false }
    }
}

rootProject.name = 'approved-profile-project'
```

This is a **standalone alternative `settings.gradle`** for an appropriate project; do not overwrite `profile-lab` without approval. `publishing.onlyIf { false }` configures **on-demand publishing** per Develocity docs: users intentionally add `--scan` when authorized rather than auto-publishing every build.

**Warning:** a setting inside a build script is not an airtight security boundary if users can override it via CLI, CI injection, or another server policy. If an organization must prohibit uploads, enforce it with credentials, network egress rules, endpoint controls, and governance.

### 11.3. Partially disabling log capture

With the Develocity 4.5.x plugin applied in settings:

```groovy
develocity {
    buildScan {
        capture {
            buildLogging = false
            testLogging = false
        }
    }
}
```

This is an **additive fragment** for an existing Develocity block; do not paste two competing blocks expecting them to merge automatically. Per docs, disabling test output capture **does not suppress all test failures**: failure exceptions are still captured. Build metadata, task/dependency names, and environment values may also remain.

System properties can also be passed for an invocation (note the command **still publishes a scan**):

```bash
./gradlew build --scan \
  -Dscan.capture-build-logging=false \
  -Dscan.capture-test-logging=false
```

Windows PowerShell:

```powershell
.\gradlew.bat build --scan -Dscan.capture-build-logging=false -Dscan.capture-test-logging=false
```

This is **not a complete sanitization recipe**. Without approval, do not publish; use local `--profile`.

### 11.4. Obfuscating select identifying fields

Develocity supports callbacks for username, hostnames, IPs, and external process names:

```groovy
develocity {
    buildScan {
        obfuscation {
            username { name -> 'redacted-user' }
            hostname { host -> 'redacted-host' }
            ipAddresses { addresses ->
                addresses == null
                    ? []
                    : addresses.collect { address -> '0.0.0.0' }
            }
            externalProcessName { process ->
                'redacted-process'
            }
        }
    }
}
```

This is an **illustrative fragment** for plugins supporting those callbacks. It **does not sanitize** console logs, stack traces, repository URLs, custom values, user home paths, test names, or project names. If a build already printed a hostname or secret to stdout, these callbacks do not erase that log line.

### 11.5. Conditional publishing

Example **fragment** when a team wants publishing enabled only in controlled CI:

```groovy
develocity {
    buildScan {
        publishing.onlyIf {
            System.getenv('APPROVED_SCAN') == 'true'
        }
    }
}
```

`APPROVED_SCAN` is a **team-defined environment variable**, not an authorization proof. Developers can set the variable locally or pass `--scan` depending on plugin rules. Access controls, egress policies, credentials, and reviews provide actual security.

### 11.6. Never commit Terms of Service acceptance on behalf of others

Develocity docs show `termsOfUseUrl` and `termsOfUseAgree` for auto-publishing to the public service; the docs also warn **against committing Terms of Service acceptance into a repository built by other people**. Acceptance must follow organizational legal/security processes and user consent, not merely silence an interactive CI prompt.

## 12. Privacy Review Checklist Before Sharing a Build Scan

| Question | Decision required |
| --- | --- |
| Does source/build belong to a customer or partner? | Classify per contract and company policy. |
| Could console/test output hold secrets or PII? | Fix the leak at the source first; do not rely solely on masking. |
| Do project/task/test names use internal codenames? | Decide whether to publish or restrict to an internal endpoint. |
| Are dependencies/repo URLs internal? | Check private repository domains and artifact names. |
| Should username/hostname/IP/user home be masked? | Apply appropriate obfuscation and audit remaining fields. |
| Are custom tags/links/values sensitive? | Disable or sanitize them. |
| Is the endpoint public or self-hosted? | Verify allowlist, HTTPS, auth, and RBAC. |
| Who can view the URL? | Public-link: anyone with the URL; private: per actual policy. |
| Retention, deletion, and audit? | Confirm owner, retention window, and incident procedure. |
| Is proper approval granted? | If not: do not publish; use local `--profile`. |

**Never paste a raw token into a support question, never post a private scan URL in a public ticket**, and never paste logs with personal data to ask performance questions.

### 12.1. CI may auto-publish or auto-post links

Check `settings.gradle`, init scripts, GitHub Actions/GitLab/Jenkins Gradle integrations, injected Develocity plugins, and PR-comment bots. Even without `--scan` on the CLI, a scan can publish if the plugin is configured to publish everything by default. A link printed in CI logs inherits the visibility of those CI logs; anyone reading the logs can open a public-link scan.

In CI jobs holding production credentials, release signing keys, or customer data, you may need to prohibit scan publication altogether or restrict it to an approved self-hosted server with reduced log/test capture. Never assume disabling two capture flags removes all failure metadata.

### 12.2. If a scan containing a secret is published accidentally

1. Stop distributing the link and remove it from any editable public channels.
2. Notify the security/incident response owner per organizational procedure.
3. If a secret/token leaked, revoke/rotate it immediately per policy; do not wait for the scan to be deleted.
4. Contact the Develocity server admin or publishing service regarding retention/deletion/visibility options.
5. Audit everywhere the URL appeared (CI logs, PR comments, chat) and check access logs if the server provides them.
6. Fix the source of the leak: `println`, exception messages, test assertions, custom scan values, or auth handling.
7. Re-publish only after review.

**Never assume deleting a URL from chat deletes all copies of the data**, or that a published scan can be instantaneously purged everywhere.

## 13. Reading a Build Scan Methodically

Once a scan is published to an **approved endpoint**:

### 13.1. Performance overview

Open Performance: compare startup, project configuration, dependency resolution, and task execution. If configuration dominates, do not tweak `javac` before fixing plugins and build logic.

### 13.2. Timeline and critical path

Inspect overlapping tasks and dependencies. Is the longest task on the critical path? Are tasks serialized by the dependency graph or utilizing parallelism? Is an annotation processor or code generator causing a blockage? Remember the sum of durations does not equal wall-clock time.

### 13.3. Caching

Check `SUCCESS` / `UP-TO-DATE` / `FROM-CACHE`, reasons tasks re-ran, and local/remote cache keys if present. A cache hit does not prove build code itself became faster; cache correctness and accurate input/output modeling matter more than hit percentage alone.

### 13.4. Dependency resolution

If network downloads are heavy: inspect Gradle User Home persistence, repository ordering/content filters, dynamic/changing modules, DNS/proxy/auth, and plugin repositories vs. project repositories. Do not enable the build cache to “fix” a missing dependency artifact.

### 13.5. Tests

Review slow test classes/methods, retries, fork counts, and failure types. If the scan contains customer data inside test output, analyze it strictly within authorized channels and never export the URL externally.

### 13.6. Configuration

Inspect expensive plugins/scripts, prematurely realized tasks, `buildSrc`/included build logic, and readiness for Configuration Cache/convention plugins. Avoid reading network or time-sensitive state during configuration wherever possible.

## 14. --profile and Build Scan Do Not Cover Every Profiler Use Case

### 14.1. Method-level CPU/heap

Local profiles and Build Scans provide phase/task durations and coarse resource metrics; they **are not method-level Java CPU/allocation profilers**. When a custom plugin is slow and you need flame graphs, use **Gradle Profiler**, JFR, or async-profiler under a controlled scenario.

### 14.2. Build Scan uploads can fail

Build Scan uploads depend on server reachability, network, auth, and TLS; plugins may upload in the background after the build finishes. `BUILD SUCCESSFUL` does not guarantee the scan URL published cleanly. Ephemeral CI runners may exit before upload completes; check publication status and plugin docs. Never disable TLS/certificate verification just to make uploads succeed.

### 14.3. Local HTML is not automatically safe to publish

`build/reports/profile/*.html` still contains project, task, and script names. A pipeline uploading all of `build/reports/**` to a broadly accessible artifact store can expose those details. **Local** means `--profile` itself does not upload a scan, not that the generated file is harmless to share anywhere.

## 15. Combined Safe Measurement and Sharing Workflow

**Phase A — local-first:**

1. Pin task request, Gradle Wrapper, JDK, OS, commit, and runner.
2. Check for auto-publishing plugins and pass `--no-scan` if needed.
3. Run `--profile` on the target workload and keep the report local.
4. Separate startup, configuration, dependency resolution, and task execution.
5. Run warm/cold benchmarks across multiple iterations, recording median and task outcomes.
6. Form an optimization hypothesis (eager plugin, dependency network, slow tests, cache miss).
7. Change one variable, verify build/tests pass, and re-measure.
8. Consider Build Scan only when the local report lacks needed detail.

**Phase B — approved Scan:**

1. Review captured data types, logs, and test outputs.
2. Pick the right public/private endpoint and verify access, retention, and consent.
3. Eliminate secret leaks at the source; configure capture/obfuscation if appropriate.
4. Obtain approval from the data/security owner.
5. Publish only the build requiring analysis and verify the URL/permissions.
6. Inspect task timeline, caches, tests, and environment.
7. Share the link strictly in authorized channels, never publicly.
8. Record actionable bottlenecks and re-measure on the same scenario.

**Phase C — reporting:**

```text
Workload: :app:test
Environment: Gradle Wrapper, JDK, runner class (sanitized)
Scenario: clean or warm; build/configuration cache state
Baseline: median of N comparable runs
Finding: bottleneck phase/task and observed outcomes
Change: one build-logic/dependency/test adjustment
After: median of N comparable runs
Correctness: tests/build PASS
Evidence: local profile or approved restricted scan
Privacy: approved endpoint, allowed audience and retention
```

This is a **report template**, not real metrics. Never fill in guessed numbers or paste real hostnames/tokens just to make the report look detailed.

## 16. Common Troubleshooting

| Symptom | Likely cause | Remediation |
| --- | --- | --- |
| `build/reports/profile` missing | Forgot `--profile`, build failed too early, or custom root/build dir | Run with Wrapper, check Gradle logs / root project |
| Reading a stale profile | Multiple timestamped files | Sort by mtime, record command/timestamp |
| `--profile` prints no URL | Expected; local HTML is not a Build Scan | Open the local HTML report |
| `--scan` prints no URL | Terms, auth, network, or server/plugin/upload issue | Check console/upload logs and endpoint |
| Scan published without `--scan` | Develocity/plugin/CI auto-publish configured | Check settings/init/CI; pass `--no-scan` if supported |
| Outsiders can open scan link | Public-link endpoint; URL leaked in logs/chat | Stop sharing, handle per data sensitivity policy |
| Failures still appear with `testLogging` off | Develocity still captures failure metadata | Do not treat capture toggles as total redaction |
| Username obfuscated yet log leaks it | Obfuscation only transforms specific fields | Fix logging at the source, not only via callbacks |
| `--quiet` still leaks secrets | Errors/test/plugin output can still be captured | Practice secret hygiene and credential providers |
| First startup is slow | Cold JVM/daemon/Wrapper | Measure cold and warm separately |
| Warm build fast due to `UP-TO-DATE` | Local outputs remain valid | Do not claim compiler speedup without matching scenarios |
| Sum of task durations > elapsed | Parallel tasks | Inspect critical path / timeline |
| Configuration very slow | Eager tasks/plugins, settings I/O, `buildSrc` | Use lazy APIs / Configuration Cache as appropriate |
| Large dependency downloads | Cold cache, repo/proxy/network | Check repositories/Gradle User Home, not the compiler |
| Cannot open self-hosted scan URL | Auth/SSO/network ACL | Request proper access; never switch to public scan |
| `--develocity-url` unrecognized | Gradle too old | CLI flag requires Gradle 9.5+; use compatible plugin config |
| Develocity plugin / Gradle incompatible | Version matrix mismatch | Pin supported versions and check compatibility docs |

## 17. Exercises

**Exercise 1:** Run `./gradlew help --profile`. Where is the report? **Root `build/reports/profile`**; this flag alone does not publish a scan.

**Exercise 2:** Run the lab `./gradlew -q run --args="10"`. Stdout? **`sum(1..10)=55`**.

**Exercise 3:** Why are warm `build --profile` and `clean build --profile` not equivalent benchmarks? **Tasks executed and task outcomes differ**.

**Exercise 4:** Task A takes 10s, B 12s, and C 8s: is elapsed time guaranteed to be 30s? **No**, tasks may run in parallel.

**Exercise 5:** A project contains sensitive customer data and lacks approval. Which option should you pick? **Local `--profile`**, without publishing a Build Scan.

**Exercise 6:** Can only the owner view a scan link on the public service? **No**, anyone with the URL can access it.

**Exercise 7:** If Build Scan doesn't upload all source files, can source code still leak? **Yes**, via compiler errors and log snippets.

**Exercise 8:** Name 5 categories that may be captured: **project/task metadata, dependencies, tests/failures, logs, username/host/IP/JDK/OS**.

**Exercise 9:** What does `--no-scan --profile` accomplish? **Generates a local report while suppressing publication where supported by the plugin**.

**Exercise 10:** What does `publishing.onlyIf { false }` do? **On-demand publishing**; `--scan` can still explicitly publish per docs.

**Exercise 11:** Does `testLogging = false` strip all test failure messages? **No**.

**Exercise 12:** Does username obfuscation redact a username printed in console logs? **No**.

**Exercise 13:** Does self-hosted Develocity automatically enforce proper RBAC for every team? **No**, it must be configured and verified.

**Exercise 14:** Why shouldn't you rely on `--quiet` to hide secrets? **It is not a redaction guarantee**.

**Exercise 15:** If the configuration phase is high, should you optimize Java application code first? **No**, investigate scripts, plugins, settings, and build logic.

**Exercise 16:** Does `UP-TO-DATE` mean a build-cache hit? **No**, local outputs are still valid.

**Exercise 17:** A commit runs faster on a new CI runner with a warm cache. Does that prove the code improved? **Not yet**; compare equivalent cache conditions across multiple samples.

**Exercise 18:** A public scan URL automatically appears in a CI PR comment. What should you check? **Endpoint, viewer permissions, metadata/log sensitivity, approval, and retention**.

**Exercise 19:** If a scan exposes a token, what steps do you take? **Stop sharing, rotate/revoke immediately, notify incident owner, and contact the server admin**.

**Exercise 20:** What should a good optimization report include? **Workload, Wrapper/JDK/commit, scenario, cache modes, N runs/median, task outcomes, evidence, and access permissions**.

### Quick Self-Check

1. Does `--profile` create a local HTML report? **Yes**.
2. Default path? **`build/reports/profile`**.
3. Does `--profile` automatically publish a Build Scan? **No, not from the flag alone**.
4. Can `--scan` send data to a server? **Yes**.
5. Is a public-link scan owner-only? **No**.
6. Does an internal Develocity server automatically enforce proper viewer limits? **Not guaranteed**.
7. Can project/task/test names appear in a scan? **Yes**.
8. Can compiler/test failures leak data even without uploading source? **Yes**.
9. Is `--quiet` a data security control? **No**.
10. Does disabling log capture remove all failure metadata? **No**.
11. Do obfuscation callbacks mask every kind of data? **No**.
12. Is `UP-TO-DATE` the same as `FROM-CACHE`? **No**.
13. Does the sum of task durations equal wall-clock time? **Not when tasks run in parallel**.
14. Is Build Scan the right tool on its own for method-level allocation profiling? **No**.
15. Does `BUILD SUCCESSFUL` guarantee the scan upload succeeded? **Not necessarily**.
16. From which Gradle version is CLI `--develocity-url` supported? **9.5.0+**.
17. Does `--no-scan` delete old scans? **No**.
18. Can local HTML reports still leak if CI uploads them? **Yes**.
19. How should benchmarks be compared? **Identical workload/environment/cache state, multiple samples**.
20. Default policy? **Measure locally first, audit data and access permissions before publishing**.

## 18. Official Documentation

- **Gradle — Inspecting Builds / Build Scan:** local HTML profile, phase categories, performance overview, Gradle Profiler: https://docs.gradle.org/current/userguide/inspect.html
- **Gradle — Build Scan Basics:** `--scan`, Terms of Service, publishing to a Develocity server: https://docs.gradle.org/current/userguide/build_scans.html
- **Gradle — Troubleshooting Builds:** console/test logs, failures, stack traces, and link-access cautions: https://docs.gradle.org/current/userguide/troubleshooting.html
- **Gradle — Command-Line Interface:** `--profile`, `--scan`, `--no-scan`, `--console`: https://docs.gradle.org/current/userguide/command_line_interface.html
- **Develocity Gradle Plugin 4.5 User Manual:** publishing policies, `capture.buildLogging`, `capture.testLogging`, obfuscation, Appendix B Captured Information, and Access: https://docs.develocity.ai/gradle/4.5/gradle-plugin/
- **Develocity Version Compatibility:** plugin/Gradle/server version requirements: https://docs.gradle.com/develocity/compatibility/
- **Gradle Profiler:** repeatable benchmark scenarios / JFR / async-profiler: https://github.com/gradle/gradle-profiler
- **Gradle — Build Performance:** benchmarking and optimization: https://docs.gradle.org/current/userguide/performance.html
- **Gradle — Build Cache:** cache outcomes and tasks: https://docs.gradle.org/current/userguide/build_cache.html
- **Gradle — Configuration Cache:** configuration/task graph reuse: https://docs.gradle.org/current/userguide/configuration_cache.html

**Conclusion:** **`--profile`** gives you a **local HTML report** to pinpoint whether Gradle startup, configuration, resolution, or task execution is costing time, making it the right first choice when data-sharing authorization is absent. **Build Scan** provides richer timelines, caching, tests, dependencies, and environment metadata, but **publication can send build data to a server**. Anyone with a public-link URL can view it, and obfuscation or disabling console capture does not hide all failure data. Benchmark under equivalent conditions, start locally, audit data/endpoints/access/retention, and share scans strictly with authorized audiences.
