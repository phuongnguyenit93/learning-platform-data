# Gradle Build Review Checklist: Correctness, Maintainability, Performance, and Security

## Objectives and How to Use This Lesson

A pull request modifying `build.gradle`, `settings.gradle`, a version catalog, a custom task, or a CI pipeline can print `BUILD SUCCESSFUL` while still producing the wrong artifact, skipping tests, resolving unexpected dependency versions, drastically slowing build times, or opening the door to untrusted code or credentials. Therefore, **build review** evaluates the **behavior and reproducibility of the build system**, not merely Gradle DSL syntax.

This lesson belongs to the **Comprehensive Practice** group. After studying it, you can conduct an evidence-backed review across four axes:

1. **Correctness:** Builds the right sources, modules, Java toolchain, dependency graph, and task dependencies; runs all tests; produces truly usable artifacts; fails when it must fail.
2. **Maintainability:** Easy-to-understand build logic, single source of truth, reusable conventions, clear plugin boundaries, avoiding global configuration abuse, reviewable and upgradable changes.
3. **Performance:** Fair baselines; separating startup/configuration/execution; cacheable/incremental tasks with proper inputs/outputs; no premature I/O or needless dependency resolution; measuring before/after impact.
4. **Security:** Verified Wrapper/distribution/plugin/dependency sources; protected repositories/credentials and caches; no hardcoded secrets or secret leakage through logs/artifacts; CI separating trusted releases from untrusted PRs.

This lesson includes **severity-ranked checklists**, verification commands, a two-module Java 17 lab with JUnit 5, common anti-patterns, a before–after review workflow, metric collection guidelines, and exercises with answers. Snippets are not always standalone; each is labeled **complete**, **fragment**, or **counterexample**.

**Golden rule:** A checklist item may be marked **PASS** only with supporting evidence. “Saw no bugs in the diff” is not enough to certify a build is correct. If you lack CI access or the required environment, mark **UNVERIFIED** with the reason and next verification steps, rather than assuming PASS.

---

## 1. How Build Review Differs from Java Code Review

Java code review focuses on algorithms, APIs, edge cases, testability, complexity, and readability. Gradle build review additionally evaluates **how source turns into deliverables**, namely:

- Sources of truth for the Gradle Wrapper, plugins, toolchains, and dependency repositories.
- Gradle lifecycle: initialization, configuration, task execution.
- Project graph: root, included builds, multi-project modules.
- Task graph and up-to-date/build cache semantics.
- Source sets, classpaths, variants, and compile/test/runtime separation.
- Actually **selected/resolved** dependencies, not merely versions written in a catalog.
- Outputs/artifact files being uploaded or published.
- Interactions with CI runners, secrets, caches, registries, and release environments.
- Build costs under cold cache, warm cache, single-file edits, build script edits, and branch switches.
- Failure modes that a green build log might conceal.

For example, the following snippet may work on a developer's machine:

~~~groovy
tasks.register('packageManual', Exec) {
    commandLine 'sh', 'scripts/package.sh'
}
~~~

Yet a reviewer must ask: what inputs does the script read, is it cross-platform, does the CI agent have that shell, where is the output file, is the task wired into `assemble`/`check`, does its exit code block the pipeline, and does the script access credentials? Without evidence, `packageManual` fails review even if it “worked once”.

### 1.1. The four criteria are not strictly independent

| Change | Correctness | Maintainability | Performance | Security |
| --- | --- | --- | --- | --- |
| Adding `clean` to every job | Can mask stale output | Needs justification | Breaks incremental work | Not an isolation mechanism |
| Using version `1.+` | Resolution can drift over time | Hard to review upgrades | Extra metadata lookups | Supply-chain drift |
| Hardcoding access tokens | Build may succeed in publishing | Cannot be shared safely | Unrelated | Critical blocker |
| Eagerly creating 1,000 tasks via `tasks.create` | May still produce valid outputs | Complex logic | Slow configuration | Larger plugin surface |
| Dropping JUnit XML on failed tests | No failure evidence | Hard to investigate | Minimal effect | Hides quality failures |
| Configuring Java toolchain 17 | Stabilizes compiler | Single source of truth | Reduces cache drift | Controls environment |

Therefore, reviewers should record findings by **behavior + evidence + risk + recommendation**, rather than vague labels like “ugly Gradle code”.

---

## 2. Five-Step Review Workflow

### Step 1 — Identify changes and trust boundaries

Inspect diffs across:
- `settings.gradle`/`.kts`, `build.gradle`/`.kts` in root/modules.
- `gradle/wrapper/gradle-wrapper.properties`, Wrapper scripts/JAR if modified.
- `gradle/libs.versions.toml`, plugin versions, lockfiles, verification metadata.
- `build-logic` included build, `buildSrc`, `gradle.properties`, CI init scripts if any.
- `.gitlab-ci.yml`, `Jenkinsfile`, GitHub Actions workflows, or equivalents.
- Custom task/plugin code, packaging scripts, test-report/artifact upload rules.

Never read a Gradle snippet isolated from its task graph and environment; a single plugin version change can affect many modules.

### Step 2 — Collect the baseline

Record before testing:
- Before/after commit SHAs.
- Gradle Wrapper version and distribution URL/checksum.
- `java -version` of the Gradle runtime and compile/test Java toolchain.
- OS, CPU, RAM, runner type, cache policy.
- Executed Gradle tasks, test counts, output filenames/hashes when needed.
- Times for `cold build`, `warm build`, and incremental single-source change.
- Warnings and known limitations.

**Never evaluate performance from a single run on two different machines.** If only existing CI logs are available, note lower confidence and open a follow-up for controlled measurement.

### Step 3 — Run functional verification

On a clean checkout / trusted agent:

~~~bash
./gradlew --version
./gradlew projects
./gradlew :lib:check :app:check :app:distZip
~~~

These task paths apply specifically to **the two-module lab in the practice section**. For real projects, use appropriate task paths. Inspect JUnit reports, artifact contents, and a negative test (e.g., an intentionally failing assertion on a test branch) rather than just searching for `BUILD SUCCESSFUL`.

### Step 4 — Review structure, performance, and security

Apply the checklists in the following sections. For defects, assign **severity**, blast radius, and evidence; avoid blindly enforcing one rigid rule on every plugin/monorepo without context.

### Step 5 — Finalize the decision

- **APPROVE:** Mandatory checks PASS; N/A items have justification; zero blockers.
- **REQUEST CHANGES:** P0/P1 findings or missing critical quality gates; specify fixes and retesting.
- **COMMENT/UNVERIFIED:** Missing information; cannot yet conclude PASS or FAIL.
- **FOLLOW-UP:** Low-severity risks not blocking merge, tracked with issue/owner and deadline.

Reviewing is not merely “counting green boxes”: discovering a production signing key in Git must block release even if 100 other items PASS.

---

## 3. Severity Levels and Evidence System

| Level | Meaning | Recommended action |
| --- | --- | --- |
| **P0 — Critical** | Exposed credentials/private keys; uncontrolled build artifact tampering; active supply-chain compromise | Halt publish/merge, coordinate incident response |
| **P1 — High** | Wrong build output, skipped mandatory tests, false-green CI, untrusted code with publish rights | Request changes; must fix before merge |
| **P2 — Medium** | Missing locks/verification where reproducibility is required, undeclared task inputs/outputs, significant performance regression | Require fix plan / evaluate blocking per policy |
| **P3 — Low** | Formatting, unclear task naming, minor duplication with improvement paths | Comment/follow-up; not necessarily blocking |

This is an **example rubric**, not a substitute for your company's security policy. A P2 can become a P1 inside a production release pipeline.

### 3.1. Four checklist statuses

- **PASS:** Verified with linked evidence/commands/outputs.
- **FAIL:** Reproducible defect with severity and concrete fix.
- **UNVERIFIED:** Insufficient evidence; state missing prerequisites.
- **N/A:** Not applicable with clear reason; e.g., Android checks are N/A for a Java-only project.

### 3.2. What makes a good finding?

A practical review comment can follow this template:

~~~text
ID: COR-06
Severity: P1
Finding: CI runs :app:assemble without running :app:check.
Evidence: job logs, empty test report path; build.gradle does not wire check.
Impact: Changing an assertion to fail leaves the package job green.
Change: Run :lib:check :app:check before distZip; upload JUnit XML on failure.
Verify: CI fails on bad assertion; CI passes when reverted; test reports exist.
~~~

Citing **paths, task paths, impact, and re-verification steps** is far more actionable than “please check tests”.

---

## 4. Correctness Checklist: Gradle Wrapper, Environment, and Build Graph

| ID | What to verify | Evidence to collect | On FAIL |
| --- | --- | --- | --- |
| COR-01 | Full Wrapper committed (`gradlew`, `.bat`, JAR, properties) | `git ls-files` and `./gradlew --version` | Inconsistent builds across machines |
| COR-02 | Wrapper URL/version/checksum approved | Properties and Wrapper validation workflow | Might run wrong Gradle distribution |
| COR-03 | JDK running Gradle compatible with Wrapper version | `java -version`, `./gradlew --version` | CI/local runtime mismatch |
| COR-04 | Java compile/test target declared via toolchain | `java.toolchain` + `options.release` if needed | Unexpected bytecode/APIs |
| COR-05 | `settings` declares correct modules/included builds | `./gradlew projects` | Omitted modules or wrong project paths |
| COR-06 | CI runs required verification tasks | Logs of `:module:check` | Green build missing tests/quality gates |
| COR-07 | Task dependencies modeled in Gradle graph | `dependsOn`, project dependencies, task reports | Wrong task order or stale files |
| COR-08 | Build artifacts include exact files/dependencies | JAR/ZIP inventory, smoke test run | Artifact fails to launch or lacks runtime libs |
| COR-09 | Tasks fail properly on compile/test/packaging failure | Negative test on scratch branch | False-green CI |
| COR-10 | Test reports generated and retained on failure | JUnit XML, CI reporting config | No evidence for debugging |
| COR-11 | Test discovery actually executes expected cases | Test counts/IDs and XML | `test NO-SOURCE` mistaken for PASS |
| COR-12 | Source sets/variants configured properly | `tasks --all`, source sets/variant docs | Integration/variant tasks skipped |
| COR-13 | Dependencies categorized accurately (`api`/`implementation`/runtime/test) | `dependencies`/`dependencyInsight` | Leaked API or runtime failures |
| COR-14 | Resolved graph matches expected versions | `dependencyInsight` and locks/constraints | Unintended transitive upgrades |
| COR-15 | Build logic changes have regression tests | Fixtures/JUnit/TestKit/CI | Regressions likely on plugin upgrades |
| COR-16 | No non-portable local file paths | Scripts/Gradle files review | Build only works on author's laptop |
| COR-17 | Artifacts carry release-appropriate version/commit | Publication metadata, checksums/manifest | Release lacks clear provenance |

### 4.1. `BUILD SUCCESSFUL` does not prove tests executed

Gradle can report success with `test NO-SOURCE` when a project has no test sources. A successful `build` can also miss integration tests if they are not wired into `check`. Reviewers should inspect:
- Are `:lib:test` and `:app:test` in the task graph?
- How many tests does JUnit XML record, and with what outcomes?
- Is `useJUnitPlatform()` configured for JUnit 5?
- Is `ignoreFailures` enabled?
- Is `-x test`, `--exclude-task`, or CI `allow_failure` present?
- Does a test filter/tag accidentally omit critical suites?
- Which tasks cover unit/integration/functional tests?

### 4.2. Task dependency vs task ordering

~~~groovy
tasks.named('packageReport') {
    mustRunAfter 'generateReport'
}
~~~

**Counterexample** if the intent is to require report generation before packaging: `mustRunAfter` only enforces order **when both tasks are already in the graph**; it does not add `generateReport` to the graph automatically.

Proper when the report is genuinely needed:

~~~groovy
tasks.named('packageReport') {
    dependsOn 'generateReport'
}
~~~

This is a **configuration fragment** valid only when both task names already exist. When one task consumes another task's output, wiring via a **Provider output property** is better so Gradle infers both dependency and provenance.

### 4.3. Do not treat `--dry-run` as a correctness test

`./gradlew :app:build --dry-run` is useful for inspecting task selection and ordering, yet **does not execute compile/test/Zip actions**, so it never verifies the artifact works.

### 4.4. When to use `--rerun-tasks` and `--no-build-cache`

When suspecting a cache hides a bug:

~~~bash
./gradlew :lib:check :app:check --rerun-tasks --no-build-cache
~~~

It forces selected task actions to re-run where applicable and bypasses Gradle Build Cache restoration; this is a **diagnostic tool**, never a default for every developer/CI run because it forfeits incremental build benefits. `clean` and `--rerun-tasks` are not identical.

### 4.5. Project dependencies beat hardcoded JAR paths

Semantically wrong in a multi-project build:

~~~groovy
dependencies {
    implementation files('../lib/build/libs/lib.jar')
}
~~~

It easily depends on a stale or missing JAR. Instead use:

~~~groovy
dependencies {
    implementation project(':lib')
}
~~~

Gradle ties project dependencies to task/variant/artifact metadata, avoiding assumptions that a physical JAR file already exists beforehand.

---

## 5. Correctness Checklist: Dependency Resolution and Reproducibility

| ID | Criterion | Evidence |
| --- | --- | --- |
| DEP-01 | Repositories declared clearly where policy specifies | Settings/project repository blocks |
| DEP-02 | No unintended dynamic/changing versions | Version catalog and dependency declarations |
| DEP-03 | Version catalog aliases not mistaken for selected versions | `dependencyInsight` |
| DEP-04 | Conflict resolution/platforms/constraints understood | Resolved dependency graph |
| DEP-05 | Lockfiles governed by policy when reproducible graphs are needed | Lock state and CI verification |
| DEP-06 | Dependency verification checksums/signatures follow policy | `gradle/verification-metadata.xml` |
| DEP-07 | Plugin versions and Wrapper compatible | Compatibility matrix/CI |
| DEP-08 | Maven metadata/POM publication consistent | Generated POM and artifact contents |
| DEP-09 | Java toolchain and encoding machine-independent | Toolchain/`options.release`/UTF-8 |
| DEP-10 | `SNAPSHOT`/changing modules used intentionally | Dependency review + registry policy |

### 5.1. A version catalog does not force resolved versions

~~~toml
[versions]
junit = "5.11.4"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
~~~

A catalog standardizes **declared dependency versions**, yet does not compel the transitive dependency graph to keep that exact version in every configuration. Gradle selects versions via resolution rules, constraints, platforms, rich versions, and conflict resolution. Check:

~~~bash
./gradlew :app:dependencies --configuration testRuntimeClasspath

./gradlew :app:dependencyInsight \
    --dependency org.junit.jupiter:junit-jupiter \
    --configuration testRuntimeClasspath
~~~

These dependency/configuration names match **the JUnit lab** in the practice section; adjust selectors for real projects.

### 5.2. Dependency locking is a separate layer

Dynamic versions like `1.+` can resolve differently in the future. Gradle dependency locking records resolved modules/versions per configuration when enabled, catching graph shifts. Do not mistake a catalog for a lockfile; dependency locking also does not guarantee changing module bytes have identical checksums.

When reviewing lock state:
- Which files are tracked and which configurations are locked?
- Do lockfile diffs explain the intended upgrade?
- Avoid running `--write-locks` indiscriminately inside CI verification jobs.
- When upgrading, were tests and transitive changes reviewed?
- Never use `lock` just to freeze conflicts without understanding root causes.

### 5.3. Dependency verification is another layer

Gradle dependency verification validates checksums/signatures of downloaded artifacts against metadata. **It does not validate JARs generated by the project itself**. Generating verification metadata from a current repository is **trust on first use**, so generated metadata must be reviewed rather than blindly accepting every new checksum.

In a repository configured with verification metadata, CI can run in strict mode per policy. Do not pass a strict flag thinking Gradle magically possesses trusted checksums if the metadata file has not been generated and reviewed.

### 5.4. Multiple levels of reproducibility

Distinguish:
- **Functional reproducibility:** Same source/compiler/deps produce the right behavior.
- **Dependency reproducibility:** Same configuration resolves identical module versions/artifact bytes.
- **Byte-for-byte reproducibility:** Exact same JAR/ZIP bytes under tightly controlled timestamps, file order, OS/permissions, encoding, and toolchains.

A differing ZIP hash **is not enough** to conclude code is broken; conversely, never assume “same source” implies identical bytes when dynamic versions or timestamps vary. If a release demands bit-reproducibility, establish its own policy and hash verification.

---

## 6. Maintainability Checklist: Organizing Build Scripts and Plugins

| ID | Criterion | Good sign |
| --- | --- | --- |
| MNT-01 | Settings describes only build layout, plugin/dependency management | No hidden module inclusions elsewhere |
| MNT-02 | Each module applies only needed plugins | `java-library`/`application` matches module role |
| MNT-03 | Minimal repetition of toolchain/test/plugin conventions | Uses `build-logic` convention plugins when scale warrants |
| MNT-04 | Version declarations centralized and meaningful | Version catalog / approved platform |
| MNT-05 | Clear task/config names with group/description | Readable `tasks --all` output |
| MNT-06 | Uses `tasks.register`/`tasks.named`/`configureEach` | Avoids unnecessary eager task creation |
| MNT-07 | No unjustified `afterEvaluate`/`allprojects` | Plugin callbacks and per-project configuration |
| MNT-08 | No hardcoded absolute paths/versions/OS assumptions | Providers + project layout |
| MNT-09 | Custom task inputs/outputs have explicit contracts | Typed task properties |
| MNT-10 | Build logic cleanly separated from application source | Convention plugins / included builds |
| MNT-11 | Plugin upgrades follow a compatibility strategy | Wrapper/JDK/plugin matrix |
| MNT-12 | Docs specify one entry point for build/test/release | README and CI invoke the same Gradle tasks |
| MNT-13 | No duplicate CI logic outside Gradle | CI handles orchestration only |
| MNT-14 | TestKit/functional tests for reusable plugins | Fixtures cover positive/negative cases |

### 6.1. `allprojects`/`subprojects` can create hard-to-maintain coupling

~~~groovy
// Counterexample for a large monorepo:
allprojects {
    apply plugin: 'java'
}
~~~

It forces both the root aggregator and non-Java projects to apply the Java plugin. In builds mixing Android/Kotlin Multiplatform/Java platform projects, this easily corrupts the model. **Applying convention plugins in modules that need them** is usually clearer. For tiny projects, small duplication can be acceptable until a plugin is justified.

### 6.2. `build-logic` vs `buildSrc`

Both can hold reusable build logic. An included build named `build-logic` is recommended by modern Gradle docs for modularized large builds, though not a mandatory rule for every project. When reviewing:
- Which conventions actually need reuse?
- Do plugins expose clean type-safe extensions?
- Are unit/functional TestKit tests needed?
- Are cycles or plugin version drift being introduced?
- Does editing build logic invalidate only the relevant projects?

### 6.3. Choosing meaningful task names

Names like `buildThing` or `doStuff` lack intent. Names like `generateApiMetadata`, `verifyLicenseHeaders`, or `assembleDistribution` with clear groups/descriptions help developers understand what each task does. Never reuse core plugin task names (`test`, `jar`) without understanding model conflicts.

### 6.4. Reducing script side-effects during configuration

Counterexample:

~~~groovy
// Counterexample: expensive I/O occurs during configuration.
def response = new URL('https://example.invalid/config').text
tasks.register('showConfig') {
    doLast {
        println response
    }
}
~~~

Every Gradle command evaluating the build script would hit the network even before a user asks for that task. This slows builds, breaks offline mode, fails under restricted CI networks, and breaks Configuration Cache. Use the Provider API / typed task inputs and perform I/O inside task actions when needed, backed by validation and security policies.

---

## 7. Performance Checklist: Review from Baselines, Not Gut Feeling

| ID | Criterion | How to check |
| --- | --- | --- |
| PERF-01 | Baselines share commit/hardware/JDK/cache state | Record environment and repetitions |
| PERF-02 | Job overhead separated from Gradle execution | CI timeline vs Gradle task/profile |
| PERF-03 | Configuration avoids unnecessary dependency resolution | Build Scan / profile |
| PERF-04 | Tasks use configuration avoidance | `register`, `named`, `configureEach` |
| PERF-05 | Custom tasks declare inputs/outputs | Task code / validation |
| PERF-06 | Up-to-date and Build Cache actually work | Task outcomes and cache logs |
| PERF-07 | Configuration Cache tested on compatible builds/plugins | Two invocations with identical task graph |
| PERF-08 | Java compilation avoids unneeded rebuilds | Edit one source file and inspect tasks |
| PERF-09 | Tests avoid duplicate runs / resource exhaustion | Test plan and durations |
| PERF-10 | `clean` not invoked blindly on every job | CI scripts and cache rationale |
| PERF-11 | Gradle Daemon tuned to trust/CI lifetime | Daemon strategy + profiler |
| PERF-12 | Remote cache I/O does not outweigh savings | Cache hit/miss and transfer time |
| PERF-13 | CPU/RAM/parallelism measured | Worker count, memory, runner specs |
| PERF-14 | Plugin/Wrapper upgrades cause no major regressions | Before/after summary |

### 7.1. Distinguishing startup, configuration, and execution

A CI job's total wall-clock time includes:
- Image pull, queue wait, checkout, cache restore.
- JDK/Wrapper startup.
- Gradle initialization/configuration.
- Task execution.
- Test report uploads, artifact archiving.

Thus CI job wall-clock time differs from **Gradle task execution time**. When a job looks slow, Java compilation may not be the culprit. Locate the bottleneck first.

### 7.2. Gradle `--profile`

~~~bash
./gradlew :lib:check :app:check --profile
~~~

Gradle writes an HTML report by convention under `build/reports/profile/` of the build. It breaks down phase and task timings; it does not replace Build Scans/profilers for deep analysis, and the first run may include JVM/download warm-up.

### 7.3. Build Cache vs Configuration Cache

- **Build Cache:** reuses task outputs keyed by fingerprinted inputs/action implementations.
- **Configuration Cache:** reuses the configured task graph, skipping the configuration phase when configuration inputs have not changed.
- **Dependency Cache:** downloaded modules/metadata; not Build Cache.
- **CI cache:** runner file storage; can hold wrappers/dependencies/caches per policy.

Test both for a task graph:

~~~bash
./gradlew :lib:check :app:check --build-cache
./gradlew :lib:check :app:check --configuration-cache
~~~

Re-run the same command to observe cache reuse. **Never assume every plugin/task is Configuration Cache compatible**; fix reported problems or document limitations rather than suppressing diagnostics.

### 7.4. `UP-TO-DATE` vs `FROM-CACHE`

- `UP-TO-DATE`: Current task outputs remain valid against tracked inputs/outputs.
- `FROM-CACHE`: Task outputs restored from the Gradle Build Cache.
- `NO-SOURCE`: Task has no matching source/input files to process.
- `SKIPPED`: Task skipped by condition.
- Task executed: action actually ran.

A review must account for every key outcome; `NO-SOURCE` on a test task cannot substitute for unit test evidence.

### 7.5. Measuring cold/warm/incremental fairly

A protocol:
1. Same runner hardware/JDK/Wrapper/commit.
2. Start from a clean checkout, recording Gradle User Home/cache state.
3. Run multiple iterations, discarding warm-up where policy allows.
4. Report median and spread, never cherry-picking a single fastest run.
5. Run a warm no-change build, then modify one Java source file to measure incremental builds.
6. Verify test counts/artifact correctness after optimization, since a “faster” build might just be skipping tests.
7. Record cache enabled/disabled states; never compare two different cache states as the same workload.

**Never pass `clean` on every warm build**; it deliberately deletes outputs and invalidates incremental/up-to-date measurement.

### 7.6. Common pitfall: configuration phase performing premature I/O or resolution

~~~groovy
// Counterexample:
def allJars = configurations.runtimeClasspath.files
tasks.register('showJars') {
    doLast {
        println allJars.size()
    }
}
~~~

This resolves `runtimeClasspath` during configuration whenever the project evaluates. Even `./gradlew help` could hit the network and lag. Move resolution into the task action via proper `@InputFiles`/Providers without capturing `Project`/`Configuration` across execution if Configuration Cache is desired.

---

## 8. Security Checklist: Build Logic Is Executable Code

| ID | Criterion | What to inspect |
| --- | --- | --- |
| SEC-01 | Wrapper scripts/JAR/distribution from trusted source | `gradle-wrapper.properties`, checksum, validation |
| SEC-02 | Plugin repositories governed | `pluginManagement.repositories` and plugin versions |
| SEC-03 | Dependency repositories use HTTPS and content filtering | Settings/dependency resolution policy |
| SEC-04 | Artifact checksums/signatures per policy | Verification metadata, signed artifacts |
| SEC-05 | No hardcoded tokens/passwords/private signing keys | Git diff/history, code scanners |
| SEC-06 | CI secrets scoped to trust boundaries | GitLab protected variables / Jenkins Credentials |
| SEC-07 | PR jobs lack production publish/sign permissions | Runner/job identity audit |
| SEC-08 | Gradle User Home has isolated ACLs | `~/.gradle` permissions, init scripts |
| SEC-09 | No untrusted remote `apply from` | Settings/build scripts review |
| SEC-10 | Caches enforce trusted writers / isolated namespaces | Remote Build Cache config |
| SEC-11 | Logs/reports/artifacts contain no secrets | Artifact content scanning |
| SEC-12 | Maven publish runs only on protected refs | CI rules, approvals, credentials |
| SEC-13 | Signing keys absent from Git/build outputs | Secret store / key management |
| SEC-14 | Dependency changes reviewed including transitive graph | `dependencyInsight`, locks/checksums |
| SEC-15 | Tasks running shell/network have explicit scopes and inputs | `Exec`/`JavaExec`/custom plugin code |
| SEC-16 | No repository credentials embedded in URLs | Credential API / secret manager |

### 8.1. The Gradle Wrapper is the first trust anchor

Before any build script runs, the Wrapper can download and execute a Gradle distribution. Check:
- `gradlew`, `gradlew.bat`, and Wrapper JAR committed from a trusted source.
- Distribution URL uses HTTPS with an approved version.
- `distributionSha256Sum` when policy requires, plus JAR validation.
- Never replace Wrapper scripts/JAR with binaries of unknown origin.

Do not assume `gradle-wrapper.jar` is an ordinary dependency protected by Gradle verification metadata; it executes beforehand.

### 8.2. Secrets do not leak only through Git

Tokens can surface inside `src/main/resources`, JUnit XML, logs, Build Scans, ZIPs, container layers, custom task outputs, or the configuration cache. `.gitignore` does not stop a custom `Copy`/`Zip` task from picking up untracked files. CI log masking mostly filters console text per platform and does not replace artifact scanning.

### 8.3. Gradle User Home and init scripts

`~/.gradle/gradle.properties` may hold plain-text credentials, and `~/.gradle/init.d` holds executable init scripts. An agent running untrusted PRs must not share User Home or daemons with trusted releases. On POSIX systems, protect ownership with `chmod 700 ~/.gradle` and `chmod 600 ~/.gradle/gradle.properties` when owned by the current user.

### 8.4. Never hardcode secrets into Gradle DSL

Counterexample:

~~~groovy
publishing {
    repositories {
        maven {
            url = uri('https://repo.example.invalid/releases')
            credentials {
                password = 'DUMMY_NOT_A_REAL_SECRET'
            }
        }
    }
}
~~~

Use Gradle typed `PasswordCredentials`/project property names or a secret manager. Never pass production tokens on `argv` via `-Ppassword=value` because process listings, shell history, and logs can record them. Never grant secrets to untrusted jobs.

### 8.5. Signing does not replace artifact content scanning

A public signature proves identity/integrity under a trust model; **it does not encrypt the JAR**. If a JAR contains a token, signing it still leaks the token. Scan actual outputs prior to signing/publishing; signing private keys/passphrases must exist only in protected stages and never be archived.

### 8.6. Remote Build Cache and untrusted writers

If an untrusted PR job has write access to a cache read by release pipelines, cache poisoning becomes possible. Enforce ACLs/namespace isolation and never share credential files or Gradle User Homes across runners in different trust zones.

---

## 9. Java 17 Lab: A Project Reviewable End-to-End

We use a small multi-project Gradle build with production code, 4 JUnit tests, Java 17 toolchain, an explicit dependency, an application ZIP, and CI-like verification tasks. The goal is for reviewers to observe the **task graph, test reports, artifacts, and version/config** directly rather than reading theory alone.

### 9.1. Structure

~~~text
gradle-review-lab/
├── settings.gradle
├── build.gradle
├── gradle.properties
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── lib/
│   ├── build.gradle
│   ├── src/main/java/lab/lib/Numbers.java
│   └── src/test/java/lab/lib/NumbersTest.java
└── app/
    ├── build.gradle
    ├── src/main/java/lab/app/ReviewApp.java
    └── src/test/java/lab/app/ReviewAppTest.java
~~~

**Prerequisites:** JDK 17, a JDK 17-compatible Gradle Wrapper, and network or internal Maven mirror access to download JUnit Jupiter 5.11.4 on the first run. Wrapper files must be generated by a valid/verified Gradle and committed completely. There are no secrets in the lab.

### 9.2. `settings.gradle`

~~~groovy
rootProject.name = 'gradle-review-lab'
include 'lib', 'app'
~~~

### 9.3. `gradle.properties`

~~~properties
org.gradle.caching=true
org.gradle.warning.mode=summary
~~~

Build Cache is enabled to observe its behavior, without guaranteeing every task is cacheable. Configuration Cache is left off by default so reviewers can test it intentionally and inspect compatibility.

### 9.4. Root `build.gradle`

~~~groovy
plugins {
    id 'base'
}

tasks.register('reviewAll') {
    group = 'verification'
    description = 'Run checks and create the application distribution'

    dependsOn(
        ':lib:check',
        ':app:check',
        ':app:distZip'
    )
}
~~~

`reviewAll` is an aggregator with no side effects. It asks Gradle to run verifications in both modules and build the distribution. **Limitation:** do not interpret `dependsOn` arguments as guaranteed execution order; Gradle can execute independent tasks in another order. If you want to enforce **packaging only after tests pass**, explicit CI stage gating or stronger task dependencies are needed; here `reviewAll` **fails** if any dependency task fails, though independent tasks may have run before the failure.

### 9.5. `lib/build.gradle`

~~~groovy
plugins {
    id 'java-library'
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
    options.release = 17
    options.encoding = 'UTF-8'
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
    reports {
        junitXml.required = true
        html.required = true
    }
}
~~~

In real projects, repositories should be centralized in settings per policy where appropriate. The lab places `mavenCentral()` in each module for readability; **there are no internal/secret registries**.

### 9.6. `lib/src/main/java/lab/lib/Numbers.java`

~~~java
package lab.lib;

public final class Numbers {
    private Numbers() {
    }

    public static int sum(int... values) {
        int result = 0;
        for (int value : values) {
            result = Math.addExact(result, value);
        }
        return result;
    }
}
~~~

Java 17 code needing no external libraries; `Math.addExact` intentionally fails with `ArithmeticException` on overflow to test a boundary condition.

### 9.7. `lib/src/test/java/lab/lib/NumbersTest.java`

~~~java
package lab.lib;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

public class NumbersTest {
    @Test
    void sumsValues() {
        assertEquals(12, Numbers.sum(3, 4, 5));
    }

    @Test
    void zeroForEmptyInput() {
        assertEquals(0, Numbers.sum());
    }

    @Test
    void throwsOnOverflow() {
        assertThrows(
            ArithmeticException.class,
            () -> Numbers.sum(Integer.MAX_VALUE, 1)
        );
    }
}
~~~

Three tests verify the happy path, empty input, and overflow behavior. These are real unit tests, not an empty `test` task.

### 9.8. `app/build.gradle`

~~~groovy
plugins {
    id 'application'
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
    options.release = 17
    options.encoding = 'UTF-8'
}

dependencies {
    implementation project(':lib')
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

application {
    mainClass = 'lab.app.ReviewApp'
}

tasks.named('test', Test) {
    useJUnitPlatform()
    reports {
        junitXml.required = true
        html.required = true
    }
}
~~~

`application` provides `run`, `distZip`, and the Java model; `implementation project(':lib')` informs Gradle of the producer/consumer dependency graph, avoiding hardcoded `lib/build/libs/lib.jar`.

### 9.9. `app/src/main/java/lab/app/ReviewApp.java`

~~~java
package lab.app;

import lab.lib.Numbers;

public final class ReviewApp {
    private ReviewApp() {
    }

    public static String message() {
        return "REVIEW_OK: " + Numbers.sum(3, 4, 5);
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

### 9.10. `app/src/test/java/lab/app/ReviewAppTest.java`

~~~java
package lab.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

public class ReviewAppTest {
    @Test
    void messageIsExpected() {
        assertEquals("REVIEW_OK: 12", ReviewApp.message());
    }
}
~~~

Total **4 test methods**: 3 in `lib`, 1 in `app`. When Gradle compiles and resolves JUnit properly, running the Test tasks results in 4 passed tests.

### 9.11. Running completely on Linux/macOS

~~~bash
chmod +x ./gradlew
java -version
./gradlew --version
./gradlew projects
./gradlew --no-daemon --console=plain :lib:check :app:check
./gradlew --no-daemon --console=plain :app:distZip
./gradlew --no-daemon --console=plain :app:run
~~~

Stdout **of Java main** (not the full Gradle log):

~~~text
REVIEW_OK: 12
~~~

### 9.12. Running on Windows PowerShell

~~~powershell
java -version
.\gradlew.bat --version
.\gradlew.bat projects
.\gradlew.bat --no-daemon --console=plain :lib:check :app:check
.\gradlew.bat --no-daemon --console=plain :app:distZip
.\gradlew.bat --no-daemon --console=plain :app:run
~~~

Java stdout remains `REVIEW_OK: 12`. Shell scripting and path syntax differ, while Gradle tasks are equivalent. Do not run `chmod` on Windows.

### 9.13. Running `reviewAll`

~~~bash
./gradlew --no-daemon reviewAll
~~~

This command invokes the aggregator registered at root. **Do not automatically treat it as a stage-ordered release gate**; CI should separate test/verify stages from package/release stages so nothing is released before tests pass.

### 9.14. Test results and artifacts

Defaults typically produce:
- `lib/build/test-results/test/TEST-lab.lib.NumbersTest.xml`
- `app/build/test-results/test/TEST-lab.app.ReviewAppTest.xml`
- `lib/build/reports/tests/test/index.html`
- `app/build/reports/tests/test/index.html`
- `app/build/distributions/app.zip` or a ZIP matching project name/version conventions.

JUnit XML records test counts/durations/failures; durations are measured live, never hardcoded. Distribution filenames depend on project/version/plugin conventions; use specific globs rather than assuming a single hardcoded filename.

### 9.15. Negative test: forcing the pipeline to fail

On a test branch, change in **NumbersTest.java**:

~~~java
assertEquals(12, Numbers.sum(3, 4, 5));
~~~

to:

~~~java
assertEquals(13, Numbers.sum(3, 4, 5));
~~~

Then run:

~~~bash
./gradlew :lib:test :app:test
~~~

Expect `:lib:test` to fail with a nonzero exit code; depending on task ordering, `:app:test` may not even run. `lib`'s JUnit XML records the failed case. **Revert the change** before merging. If CI remains green, the review must expose bypasses such as `ignoreFailures`, `allow_failure`, shell `|| true`, or ignored `returnStatus`.

### 9.16. Independent Java compilation with `javac` to cross-check

Linux/macOS:

~~~bash
mkdir -p out/lib out/app

javac --release 17 -encoding UTF-8 \
    -d out/lib \
    lib/src/main/java/lab/lib/Numbers.java

javac --release 17 -encoding UTF-8 \
    -cp out/lib \
    -d out/app \
    app/src/main/java/lab/app/ReviewApp.java

java -cp out/app:out/lib lab.app.ReviewApp
~~~

Exact stdout:

~~~text
REVIEW_OK: 12
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out\lib,out\app | Out-Null

javac --release 17 -encoding UTF-8 -d out\lib lib\src\main\java\lab\lib\Numbers.java
javac --release 17 -encoding UTF-8 -cp out\lib -d out\app app\src\main\java\lab\app\ReviewApp.java
java -cp "out\app;out\lib" lab.app.ReviewApp
~~~

`javac` checks production Java source; it **does not run JUnit** and does not prove Gradle tasks or CI setup are right. It serves as a supplementary cross-check.

---

## 10. Practicing Review on a Diff Containing Anti-Patterns

Suppose a PR proposes in a Java project:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.example:client:1.+'
}

tasks.register('createArchive', Exec) {
    commandLine 'sh', './pack.sh'
}
~~~

This is a **counterexample**, not a runnable lab: `org.example:client:1.+` is illustrative, and `pack.sh` is not provided.

A reviewer should notice:
- **Correctness:** The archive has no clear inputs/outputs, the task is unwired from verification/packaging lifecycles, and the script path/shell is non-portable.
- **Maintainability:** Packaging logic lives in a shell script outside Gradle's model, lacking docs and task group/description.
- **Performance:** An `Exec` task without declared inputs/outputs runs every time; hard to cache or run incrementally.
- **Security:** Dynamic dependencies allow graph drift, and executable scripts are a trust boundary requiring secret/artifact behavior review.

### 10.1. How to improve according to the actual goal

If the goal is simply to package a distribution for a Java CLI app, the **Application plugin** already provides `distZip`:

~~~groovy
plugins {
    id 'application'
}

application {
    mainClass = 'org.example.Main'
}
~~~

This is a fragment; `org.example.Main` must exist. Replace custom `Exec` tasks with the Application plugin when it provides the right domain model, avoiding ad-hoc file-copy scripts.

### 10.2. When a custom task is genuinely required

If output is a text file derived from an input version, use a typed task with explicit inputs/outputs. Distinguish **task implementation** from **build file configuration**. Example Java 17 Gradle task type inside a plugin/build-logic file:

~~~java
package lab.build;

import org.gradle.api.DefaultTask;
import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.OutputFile;
import org.gradle.api.tasks.TaskAction;

public abstract class GenerateVersionFile extends DefaultTask {

    @Input
    public abstract Property<String> getReleaseVersion();

    @OutputFile
    public abstract RegularFileProperty getDestination();

    @TaskAction
    public void generate() throws Exception {
        var path = getDestination().get().getAsFile().toPath();
        var parent = path.getParent();
        if (parent != null) {
            java.nio.file.Files.createDirectories(parent);
        }
        var contents = "release=" + getReleaseVersion().get() + "\n";
        java.nio.file.Files.writeString(
            path,
            contents,
            java.nio.charset.StandardCharsets.UTF_8
        );
    }
}
~~~

This is a **fragment belonging to custom Gradle plugin source**, not the lab's Java app `src/main/java`. It requires the Gradle API classpath (e.g., via `java-gradle-plugin` in `build-logic`/`buildSrc`) and task registration. The task declares `@Input` and `@OutputFile`, suited for incremental/up-to-date checks. Adding `@CacheableTask` additionally requires guaranteeing deterministic output, path sensitivity, and Gradle caching rules; never slap the annotation on just hoping for `FROM-CACHE`.

Inside a plugin's `apply` method, registration fragment example:

~~~java
project.getTasks().register(
    "generateVersionFile",
    GenerateVersionFile.class,
    task -> {
        task.getReleaseVersion().set(
            project.provider(() -> project.getVersion().toString())
        );
        task.getDestination().set(
            project.getLayout().getBuildDirectory()
                .file("generated/release.txt")
        );
    }
);
~~~

This fragment **only illustrates API wiring**; for Configuration Cache, avoid provider closures capturing `Project` at execution time and choose configuration-phase-safe `Property`/`Provider` patterns. For instance, you can replace `project.provider` with `task.getReleaseVersion().set(project.getVersion().toString())` during plugin configuration if `version` is public stable config.

### 10.3. How to review generated artifacts

- Does the file live under `build/` rather than mutating the source tree?
- Is the output path a `RegularFileProperty` rather than a hardcoded absolute path?
- Is the input version tracked and invalidated when changed?
- Does the task perform undeclared network I/O?
- Does the output text use the expected encoding/line endings?
- Is this task actually modeled as the producer for downstream consumer tasks?
- Are there smoke tests checking file contents and failure cases?
- Could the output ever contain a secret?

---

## 11. Kotlin DSL Equivalent for the Lab

For projects preferring Kotlin DSL, the semantic equivalent of the Java 17 lab:

### 11.1. `settings.gradle.kts`

~~~kotlin
rootProject.name = "gradle-review-lab"
include("lib", "app")
~~~

### 11.2. Root `build.gradle.kts`

~~~kotlin
plugins {
    base
}

tasks.register("reviewAll") {
    group = "verification"
    description = "Run checks and create the application distribution"

    dependsOn(
        ":lib:check",
        ":app:check",
        ":app:distZip"
    )
}
~~~

### 11.3. `lib/build.gradle.kts`

~~~kotlin
plugins {
    `java-library`
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 17
    options.encoding = "UTF-8"
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.named<Test>("test") {
    useJUnitPlatform()
    reports {
        junitXml.required.set(true)
        html.required.set(true)
    }
}
~~~

### 11.4. `app/build.gradle.kts`

~~~kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 17
    options.encoding = "UTF-8"
}

dependencies {
    implementation(project(":lib"))
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

application {
    mainClass = "lab.app.ReviewApp"
}

tasks.named<Test>("test") {
    useJUnitPlatform()
    reports {
        junitXml.required.set(true)
        html.required.set(true)
    }
}
~~~

Java source/test classes **remain unchanged**. Groovy and Kotlin DSL are two syntaxes describing the same Gradle model; never place both scripts with the same base name and conflicting contents in one project. Using Kotlin DSL does not mean the project has to write Java code in Kotlin.

### 11.5. What to watch for when reviewing Kotlin DSL

- Plugins must be applied to the right project before calling type-safe accessors.
- Kotlin DSL `Property<T>` assignment/`set` differs from Groovy syntax.
- Never call `.get()` eagerly on a `Provider` during the configuration phase.
- Never use `afterEvaluate` just to work around plugin application order.
- Check plugin/version compatibility and IDE sync.

---

## 12. CI Quality Gate: Test Before Packaging, Protected Releases

A simple pipeline has stages:

~~~text
Checkout exact commit + Wrapper/JDK
               |
               v
          Compile/Test/Check
               |
          +----+----+
          |         |
         FAIL      PASS
          |         |
      Stop + XML    v
                  Package
                    |
                    v
              Artifact audit
                    |
                    v
          Protected release (optional)
~~~

### 12.1. GitLab fragment for the lab

~~~yaml
image: eclipse-temurin:17-jdk

stages:
  - verify
  - package

unit_verify:
  stage: verify
  script:
    - chmod +x ./gradlew
    - ./gradlew --no-daemon --console=plain :lib:check :app:check
  artifacts:
    when: always
    reports:
      junit:
        - lib/build/test-results/test/TEST-*.xml
        - app/build/test-results/test/TEST-*.xml

package_zip:
  stage: package
  script:
    - chmod +x ./gradlew
    - ./gradlew --no-daemon --console=plain :app:distZip
  artifacts:
    paths:
      - app/build/distributions/*.zip
~~~

With a GitLab Docker runner supporting the image, this is a **sample pipeline for the lab**. The Wrapper must be in the repo, CI must reach Maven Central/a mirror, and JDK/toolchains must match. The package stage runs only after verify passes under default semantics; never put `allow_failure: true` on the verify job. GitLab jobs normally get separate workspaces; the package job builds outputs cleanly from the same source commit rather than reading a local `.jar` from the verify job.

### 12.2. Jenkins Declarative fragment

~~~groovy
pipeline {
    agent { label 'jdk17-linux' }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Verify') {
            steps {
                sh 'chmod +x ./gradlew'
                sh './gradlew --no-daemon :lib:check :app:check'
            }
        }

        stage('Package') {
            steps {
                sh './gradlew --no-daemon :app:distZip'
            }
        }
    }

    post {
        always {
            junit(
                testResults: 'lib/build/test-results/test/TEST-*.xml,app/build/test-results/test/TEST-*.xml',
                allowEmptyResults: true
            )
        }

        success {
            archiveArtifacts(
                artifacts: 'app/build/distributions/*.zip',
                allowEmptyArchive: false
            )
        }
    }
}
~~~

The agent must have JDK 17, git, shell, Jenkins Pipeline/JUnit plugins, and SCM context. `allowEmptyResults: true` prevents an early compile failure from being obscured by a missing-report error, **yet does not prove tests exist**; when reports are mandatory, add guards or adjust policy. Never expose publishing credentials to PR verification jobs.

### 12.3. Negative CI gate

Introduce a failing assertion on a test branch. CI must:
1. Mark the verify job/stage FAILED.
2. Save JUnit XML if the Test task generated any.
3. Never run the release stage.
4. Never publish the ZIP as a successful release artifact.
5. Pass again once the test is reverted.

If the package job still runs when verify fails, check `allow_failure`, `catchError`, `returnStatus`, `|| true`, `when: always`, the stage graph, and `needs` semantics. Never turn CI green by removing tests.

---

## 13. Creating a Reusable Review Sheet

An effective review sheet requires **evidence**, without turning every minor PR into a multi-day audit.

### 13.1. Manual fill-in template

~~~markdown
# Gradle Build Review — <change/PR>

## Scope
- Commit SHA:
- Modules / build scripts changed:
- Reviewer / date:
- Gradle Wrapper version:
- JDK / OS / CI agent:
- Relevant CI pipeline link:

## Evidence
- Clean verification command and result:
- Number of expected/observed tests:
- Artifact path/hash and smoke test:
- Dependency graph/lockfile impact:
- Build baseline before/after:
- Security scan and secrets/artifact checks:

## Findings
| ID | Status | Severity | Evidence | Recommended fix | Owner |
| --- | --- | --- | --- | --- | --- |
| COR-xx | PASS/FAIL/UNVERIFIED/N/A | P0/P1/P2/P3 | ... | ... | ... |
| MNT-xx | ... | ... | ... | ... | ... |
| PERF-xx | ... | ... | ... | ... | ... |
| SEC-xx | ... | ... | ... | ... | ... |

## Decision
- APPROVE / REQUEST CHANGES / UNVERIFIED
- Blocking issues:
- Accepted N/A reasons:
- Follow-up issue links:
- Retest evidence:
~~~

`<change/PR>` and `...` are **template fields for reviewers to fill in**, not placeholders inside project deliverables. When using it for real, fill in actual facts and avoid pasting raw credentials onto the sheet.

### 13.2. Example of a good conclusion

~~~text
Decision: REQUEST CHANGES
COR-11 (P1): :lib:test ran NO-SOURCE even though the PR modified build/test setup.
Evidence: CI log in verify job, no JUnit XML produced.
Fix: Restore test source set/JUnit Platform and enforce minimum test count.
Retest: JUnit report shows expected test cases and negative test fails the job.
Follow-up PERF-06 (P3): Measure Build Cache impact in a separate issue.
~~~

The key is a finding with an **actionable fix**, not subjective remarks.

### 13.3. When to escalate to a specialist

Escalate to the Gradle build/security owners when:
- Wrapper JAR/distribution sources change unexpectedly.
- Credentials or signing keys may have leaked.
- Dependency verification fails without an obvious cause.
- A Gradle plugin from an untrusted source is added.
- A release artifact shows an unexpected binary hash.
- Configuration Cache reports a violation involving a captured credential.
- A build optimizes speed by dropping validations/tests.
- Trusted/untrusted CI jobs share a writable remote build cache.

Never resolve a security finding by turning off the scanner or verification.

---

## 14. Practice Exercises and Answers

### Exercise 1 — Build reports green yet Test task shows `NO-SOURCE`. Assessment?

**Answer:** Insufficient test evidence. Inspect test source sets, JUnit configuration, test filters, and CI test counts; do not mark PASS.

### Exercise 2 — Only the Gradle Wrapper distribution URL changed without touching source?

**Answer:** Still an important review for correctness and security; verify source, version, checksum, and compatibility.

### Exercise 3 — Is `implementation files('../lib/build/libs/lib.jar')` fine?

**Answer:** Risks stale/missing JARs and lacks project dependency metadata; use `implementation project(':lib')` for multi-project builds.

### Exercise 4 — Does `mustRunAfter` guarantee the producer runs?

**Answer:** No. It only constrains order when both tasks are already scheduled; use `dependsOn`/Provider wiring when a consumer needs outputs.

### Exercise 5 — If `--dry-run` PASSES, do you still need real tests?

**Answer:** Yes. Dry-run executes no task actions and does not verify bytecode, tests, or artifacts.

### Exercise 6 — Does the same catalog version mean the same resolved version?

**Answer:** No. Check `dependencyInsight`, constraints/platforms, and locking.

### Exercise 7 — Is `1.+` appropriate for release reproducibility?

**Answer:** No, unless governed by strict locking/controls; dynamic versions can drift over time.

### Exercise 8 — Does dependency locking protect against a changing artifact at the same coordinate?

**Answer:** Not completely; checksums/verification/repository controls and avoiding mutable versions are needed.

### Exercise 9 — Is scanning Git source enough to guarantee a JAR has no secrets?

**Answer:** No. Generated resources, class constants, test reports, and ZIP outputs can still leak secrets.

### Exercise 10 — Is a `.asc` signature a private signing key?

**Answer:** A signature is not a private key, though the same extension can hold an armored key; inspect contents.

### Exercise 11 — Does a GitLab package job automatically see the JAR from the verify job?

**Answer:** Never assume that. Jobs may run on separate runners; use `artifacts`/`needs` when passing exact bytes is required.

### Exercise 12 — `allow_failure: true` on unit tests in CI?

**Answer:** Never on a required quality gate; it creates a false-green pipeline.

### Exercise 13 — “Build is faster” because `test` was removed from the task graph?

**Answer:** That is a correctness regression, not a performance improvement.

### Exercise 14 — How do Build Cache and Configuration Cache differ?

**Answer:** Build Cache caches task outputs; Configuration Cache caches the configured task graph to skip configuration on hits.

### Exercise 15 — Are `UP-TO-DATE` and `FROM-CACHE` identical?

**Answer:** No; one reuses existing workspace outputs, while the other restores cached outputs.

### Exercise 16 — Can a cold build and warm build be compared directly as two versions?

**Answer:** Not under uncontrolled conditions. Match cache states, hardware, JDK, commit, task graph, and use multiple repetitions.

### Exercise 17 — Why avoid network I/O during configuration phase?

**Answer:** It makes even `help` require network access, slows configuration, and can break Configuration Cache.

### Exercise 18 — What happens when a `@CacheableTask` omits a real input?

**Answer:** Risks broken cache invalidation and returning stale output. The annotation cannot save a broken task model.

### Exercise 19 — Is root `allprojects { apply plugin: 'java' }` good for Android + Java platform repos?

**Answer:** Usually no; it forces inappropriate plugins and increases coupling. Use per-module conventions.

### Exercise 20 — Does Kotlin DSL mean you must apply the Kotlin JVM plugin?

**Answer:** No. Kotlin DSL is for writing build scripts; the Kotlin plugin is build integration for Kotlin source code.

### Exercise 21 — Which settings do the lab's JUnit 5 tests use?

**Answer:** `useJUnitPlatform()`, plus Jupiter dependencies and the platform launcher.

### Exercise 22 — How many tests does the lab have?

**Answer:** 4 methods: 3 in `lib`, 1 in `app`, once test sources and JUnit dependencies resolve properly.

### Exercise 23 — What stdout does the lab's `:app:run` print?

**Answer:** `REVIEW_OK: 12`.

### Exercise 24 — What kind of artifact does `:app:distZip` create?

**Answer:** An application distribution ZIP containing launch scripts and required runtime libs per plugin conventions.

### Exercise 25 — Does `:app:check` always create `distZip`?

**Answer:** No. `check` is the verification lifecycle, while `distZip` is distribution packaging; CI should invoke it explicitly when a ZIP is needed.

### Exercise 26 — Does `reviewAll.dependsOn(check, distZip)` force packaging after tests?

**Answer:** It does not guarantee ordering between independent dependency tasks. Explicit CI stage gates or task graph dependencies must be defined.

### Exercise 27 — When should you mark `UNVERIFIED`?

**Answer:** When evidence is missing (runner, JDK, logs, tests, artifacts). Record what is missing and the next verification step.

### Exercise 28 — Can a PR with one P0 finding and all other items PASS be approved?

**Answer:** No. P0 security/correctness issues must be resolved first.

### Exercise 29 — Are credentials in committed `gradle.properties` acceptable?

**Answer:** No. Move secrets to a secret manager or user home with proper ACLs, and rotate if exposed.

### Exercise 30 — Should a CI remote cache be writable by fork PRs?

**Answer:** No. That risks cache poisoning/contamination; restrict writes to trusted jobs.

### Exercise 31 — Should `--offline` be the default in every CI job?

**Answer:** No. Fresh runners without cached dependencies will fail; use it only when a repository cache is pre-populated per policy.

### Exercise 32 — Does a differing artifact hash between Windows and Linux prove a bug?

**Answer:** Not necessarily; check archive normalization, encoding, timestamps, permissions, JDK/toolchain, and dependency resolution.

### Exercise 33 — Does a task without inputs/outputs that “works” pass performance review?

**Answer:** Depends on workload; for important build-output tasks, declare inputs/outputs for proper incremental/cache behavior and verify side effects.

### Exercise 34 — Does `--profile` report full CI wall-clock time accurately?

**Answer:** No; it focuses on Gradle phases/tasks, whereas CI jobs also incur queue, image, checkout, and upload overhead.

### Exercise 35 — Calling `tasks.named('compileJava')` at root without the Java plugin applied?

**Answer:** Fails because that task is not registered in that Project; check plugin scope and use callbacks when needed.

### Exercise 36 — When a custom plugin uses network/secrets, what must be reviewed?

**Answer:** Source trust, plugin version, inputs/outputs, credential scoping, logging, Configuration Cache, and CI access.

### Exercise 37 — JUnit XML exists yet has zero test cases?

**Answer:** Does not prove expected tests ran; check expected test counts/IDs, framework discovery, and CI guards.

### Exercise 38 — Why separate CI verify and release jobs?

**Answer:** Verify runs untrusted code and must never hold release credentials; release runs only on protected refs and approved artifacts.

### Exercise 39 — Which review comment is better?

**Answer:** A finding citing task path, evidence, severity, impact, fix, and retest steps; never just “code looks messy”.

### Exercise 40 — Huge speed improvement by changing output without verification?

**Answer:** Reject; correctness and security must be verified before performance.

---

## 15. Final Checklist for a Review Session

### Correctness

- [ ] Gradle Wrapper committed, trusted, version/checksum pinned per policy?
- [ ] JDK runtime/toolchain compatible and Java target declared?
- [ ] Settings/includes and project paths accurate?
- [ ] `check` runs all tests and test counts/IDs were inspected?
- [ ] CI does not ignore test failures or release on failure?
- [ ] Actual resolved dependency graph accurate, not just declared versions?
- [ ] Project dependencies used instead of manual JAR paths?
- [ ] Task dependencies, inputs/outputs, and lifecycle wiring clear?
- [ ] Binary artifacts/JAR/ZIP work after clean checkout?
- [ ] Positive/negative regression tests have real results?

### Maintainability

- [ ] Core/external plugins fit each Project?
- [ ] Build logic uses conventions where it genuinely cuts duplication?
- [ ] Does not force every project to apply the same plugin via `allprojects` needlessly?
- [ ] Version catalog/lock/verification files centrally managed?
- [ ] Custom task APIs, names, and group/description clear?
- [ ] No hardcoded absolute paths or OS-specific shells unless needed?
- [ ] Uses `TaskProvider`/Providers and configuration avoidance?
- [ ] Tests exist for reusable plugins/build logic?
- [ ] Docs and CI share a consistent Gradle task contract?

### Performance

- [ ] Before/after baseline and cache state clearly documented?
- [ ] Separated startup/configuration/execution/job overhead?
- [ ] No heavy network/filesystem I/O during configuration?
- [ ] Incremental task inputs/outputs accurate?
- [ ] Build Cache/Configuration Cache tested within proper scope?
- [ ] Not invoking `clean`/`--rerun-tasks` blindly on every job?
- [ ] CPU/RAM, daemon, and parallelism measured before tuning?
- [ ] Optimizations preserve test coverage and artifact correctness?

### Security

- [ ] Wrapper JAR/distribution and plugins from trusted sources?
- [ ] Repositories, versions, locks/checksums follow governance?
- [ ] No production secrets in Git/resources/artifacts/logs?
- [ ] Build scripts and third-party plugins treated as executable code?
- [ ] Gradle User Home/init scripts/daemons not shared across trust domains?
- [ ] Remote Build Cache writers properly restricted?
- [ ] Untrusted PRs have zero publishing/signing credentials?
- [ ] Maven publishing and signing gated by approvals?
- [ ] Actual JAR/ZIP/POM/reports scanned prior to upload?
- [ ] Revoke/rotate and incident response mechanisms exist?

### Finalizing the decision

- [ ] Every PASS has verified evidence?
- [ ] Every FAIL states severity, impact, owner, and fix?
- [ ] Every UNVERIFIED states reason and next verification step?
- [ ] N/A has justification, not hiding blockers?
- [ ] Zero P0/P1 issues remain before merge/release?
- [ ] P2/P3 follow-ups have trackers and deadlines per policy?
- [ ] Reviewer can reproduce using recorded commands/commits/runners?

---

## Official Documentation

- [Gradle — Best Practices for Authoring Builds](https://docs.gradle.org/current/userguide/best_practices.html): index and applicable review principles.
- [Gradle — Best Practices for Performance](https://docs.gradle.org/current/userguide/best_practices_performance.html): configuration avoidance, UTF-8, caches.
- [Gradle — Improve Performance](https://docs.gradle.org/current/userguide/performance.html): baselines, caching, compilation, task execution.
- [Gradle — Best Practices for Dependencies](https://docs.gradle.org/current/userguide/best_practices_dependencies.html): catalogs, repos, conflicts.
- [Gradle — Best Practices for Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html): convention plugins and `build-logic`.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): when task graphs are reused and compatibility requirements.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): task output caching.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): locking resolved versions.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksums/signatures.
- [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html): Wrapper, Gradle User Home, plugin trust/caches.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `register`/`named`/`configureEach`.
- [Gradle — Task Inputs and Outputs](https://docs.gradle.org/current/userguide/incremental_build.html): up-to-date/build cache correctness.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`/`implementation`.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): application distributions.
- [Gradle — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html): `Test` task and reports.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): pinning/verifying distributions.

**Conclusion:** A trustworthy Gradle build must be **correct**, **maintainable**, **measured for performance**, and **secure at every trust boundary**. Reviewing does not stop at neat-looking build scripts or green CI; it requires gathering evidence across the task graph, resolved dependencies, tests, artifacts, cache behavior, and credentials. Use severity and evidence to govern merge/release decisions: **correctness and security come first; performance matters only when the build result remains right**.