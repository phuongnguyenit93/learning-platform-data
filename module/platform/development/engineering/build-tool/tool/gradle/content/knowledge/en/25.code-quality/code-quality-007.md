# Scanning Vulnerable Dependencies with Appropriate Tools or Plugins in Gradle

## 1. Problem to solve

A Java application can pass `compileJava`, `test`, and `check` while still pulling libraries with publicly disclosed vulnerabilities into its `runtimeClasspath` or deployment artifacts. The common root cause is that **direct** and **transitive** dependencies have independent lifecycles: a dependency added years ago, a BOM pinning an outdated version, or a third-party module dragging in components the developer never explicitly listed in `build.gradle.kts`.

**Software Composition Analysis (SCA)** is the practice of inventorying external components, determining their resolved versions, and matching them against known vulnerability databases (such as CVE, OSV, and vendor advisories). In a Gradle project, SCA tools can run as a plugin, CLI, SBOM scanner, or centralized tracking service.

This topic belongs to the **Code Quality** group of **Build Tool Gradle**, though SCA addresses **risk from third-party dependencies**, not source formatting rules. This lesson provides a practical workflow for Java 17 and Gradle Kotlin DSL, covering the **OWASP Dependency-Check** plugin, the **OSV-Scanner** alternative, **CycloneDX SBOM** generation, and triage/CI practices.

After completing this lesson, you will know how to:

1. Distinguish dependency vulnerability scanning from unit tests, Checkstyle, Dependency Locking, Dependency Verification, and SBOMs.
2. Inspect the resolved dependency graph with `dependencies` and `dependencyInsight`, avoiding assessing declared versions while ignoring selected versions.
3. Configure the `org.owasp.dependencycheck` plugin and run `dependencyCheckAnalyze` on a Java 17 project.
4. Understand NVD data, CPE/PURL, CVE, CVSS, stale data, false positives, and false negatives.
5. Configure `failBuildOnCVSS`, `failOnError`, configuration scope, report formats, and an NVD API key supplied via CI environment variables.
6. Know when to use `dependencyCheckAggregate` for multi-project builds and how to wire the scan task into `check`.
7. Generate and manage HTML/JSON/SARIF outputs; never infer "zero CVEs" from a missing report.
8. Use OSV-Scanner v2 with Gradle lockfiles or verification metadata and understand the limits of manifest-only scanning.
9. Export a CycloneDX SBOM and re-scan resolved components matching a release boundary.
10. Triage findings, assess impact/reachability, choose fixed versions, verify upgrades, and manage time-bound suppressions.
11. Build a CI quality gate that never leaks tokens/API keys or hides scanner errors.
12. Understand key limitations: finding zero CVEs does not prove a component is safe; a high CVSS score does not always match real-world risk in every system.

**Illustrative versions:** OWASP Dependency-Check Gradle plugin `13.0.0` (published on Gradle Plugin Portal as of Nov 2026), CycloneDX Gradle plugin `3.5.1`, Java 17. In real repositories, pin plugin versions vetted by your organization and verify Gradle Wrapper/JDK requirements. CVE results and counts depend on security data at the **time the scan runs**, so this lesson never promises fixed finding counts.

## 2. Where do vulnerable dependencies appear in Gradle?

Consider this graph:

~~~text
:app
  |
  +-- implementation("com.example:business-client:1.0")
  |       |
  |       +-- transitive "com.vendor:json-core:2.0"
  |       +-- transitive "org.sample:codec:1.5"
  |
  +-- implementation("com.vendor:json-core:2.2")
  |
  +-- runtimeOnly("com.example:driver:3.0")
          |
          +-- transitive "org.sample:codec:1.7"
~~~

Gradle resolves version constraints according to its resolution rules, likely selecting `json-core:2.2` and `codec:1.7` rather than preserving every declared version on each branch.

**A sound scanner must inspect the actually resolved components**, including transitive modules and scopes relevant to the shipped artifact. Merely grepping `build.gradle.kts` for versions misses transitive dependencies, substitutions, BOM constraints, and versions upgraded via conflict resolution.

In a Java project:

- `compileClasspath`: modules used during compilation.
- `runtimeClasspath`: modules needed at runtime; especially critical for applications.
- `testCompileClasspath` and `testRuntimeClasspath`: libraries used for testing.
- `annotationProcessor`: annotation processors executing during compilation.
- Build plugins/buildscript classpath: execute with the build tool's privileges, carrying distinct risk.
- `provided`/`compileOnly`/container-provided libraries: may not ship inside the final artifact yet still require assessment in the target deployment environment.

For published `java-library` modules, examine dependencies exposed on API/runtime variants. For Spring Boot fat JARs or Shadow JARs, verify the **actual packaged components**; Gradle's dependency graph and the packaged artifact do not always match identically.

## 3. Distinguishing SCA, SBOM, vulnerability feeds, and remediation

| Concept | Question Answered | Does Not Automatically Guarantee |
| --- | --- | --- |
| SCA vulnerability scan | Does this component/version have any known advisories? | That every security flaw is detected |
| Dependency graph | Which modules actually resolved and via which paths? | That a module is secure |
| SBOM | Which components and relationships exist in the declared scope? | That there are zero CVEs |
| CVE/advisory database | Which public vulnerabilities map to which packages/versions? | Zero false positives or false negatives |
| CVSS | Severity score under a standardized scoring model | Actual remediation priority for a specific organization |
| EPSS | Estimated probability of exploitation per data model at query time | Whether a flaw will definitely be exploited or not |
| CISA KEV | CVEs with documented active exploitation per official catalog | That remediation applies cleanly to your app |
| Dependency locking | Did selected module versions change? | Byte-level integrity or JAR safety |
| Dependency verification | Do artifact bytes match trusted checksums/signatures? | Absence of logic flaws or vulnerabilities |
| Java tests | Do asserted behaviors work as expected? | Absence of vulnerabilities in untested dependencies |
| Security code review | Are there flaws in business logic or data flows? | Replacement for up-to-date CVE feeds |

**A "0 vulnerabilities" result only means the tool detected no vulnerabilities within the scan's scope, data freshness, versions, and matching logic.** It does not prove the product is secure.

### 3.1. CVE, GHSA, OSV, and identifiers

- **CVE**: publicly disclosed vulnerability identifier, e.g., `CVE-2021-44228`.
- **GHSA**: advisory ID in the GitHub Security Advisory Database.
- **OSV**: unified schema/API and database for open-source advisories.
- **NVD**: NIST's vulnerability database providing metadata, CVSS, and CPEs.
- **PURL**: Package URL representing ecosystem + package coordinates, e.g., Maven `pkg:maven/org.apache.commons/commons-lang3@3.14.0`.
- **CPE**: Common Platform Enumeration describing products/versions; useful for NVD matching but sometimes prone to false matches on Java JARs.
- **CWE**: software weakness category; not a concrete vulnerability instance in a specific JAR.

A single vulnerability can appear under **multiple source IDs**. During triage, check aliases and affected version ranges instead of counting the same issue multiple times.

### 3.2. What does a CVSS score of 7.0 mean?

CVSS is a severity scale typically ranging from 0 to 10. A quality gate "fail when CVSS >= 7.0" is a **screening policy**, not a direct measure of attack probability against the deployed application.

For example, a library with a vulnerable function the application never calls still requires reachability investigation; conversely, a medium-CVSS flaw under active exploitation on a public-facing endpoint may warrant urgent priority. Consider EPSS, KEV, attack surface, exposure, exploit prerequisites, and service criticality.

## 4. Which tool fits which goal?

| Tool / Approach | Strengths | Caveats |
| --- | --- | --- |
| **OWASP Dependency-Check Gradle** | Integrated task, detects many artifact types, HTML/JSON/SARIF reports, CVSS gate | NVD data, CPE matching, initial feed update/cache, prone to false positives |
| **OSV-Scanner v2 CLI** | Reads certain Gradle lockfiles/verification metadata, queries OSV DB, easy CI stage | Needs accurate lockfile/scope; does not resolve every Gradle graph from manifests alone |
| **CycloneDX Gradle plugin** | Exports SBOMs from resolved dependency graphs; supports inventory/attestation/downstream scans | Generating an SBOM **does not find CVEs itself** |
| **Dependency-Track** | Ingests SBOMs, tracks inventory/advisories continuously across releases | Requires operating a server, auth, policies, and result retrieval |
| **GitHub Dependabot / Dependency Review** | Convenient for GitHub-hosted code, PR dependency diffs, and alerts | Depends on GitHub indexing; not necessarily Gradle's exact resolved runtime graph |
| **Snyk / Trivy / Grype and commercial SCA** | Can cover repos, images, SBOMs, and broader vulnerability DBs | Scopes and licenses vary; verify real Gradle/scanner support |

You do not need every tool simultaneously. For a Java Gradle project needing **scans directly in the Gradle task graph**, OWASP Dependency-Check is straightforward to demonstrate. For pipelines already using lockfiles and CLI scanners, OSV-Scanner fits well. For organizations tracking post-release artifact lifecycles, publish SBOMs and monitor continuously.

**Choose based on goals, not plugin names:** local vs. release scanning, PR vs. nightly cadence, dependency graph vs. container image, private Maven repo support, offline mirrors, and remediation SLAs.

## 5. Complete hands-on lab: Gradle Java 17 + OWASP Dependency-Check

### 5.1. Environment requirements

This lab uses:

- A JDK 17 to run the app/toolchain; Gradle can pick a toolchain independently of the Daemon JDK.
- A Gradle Wrapper version compatible with the pinned plugin.
- Gradle Plugin Portal (or an approved plugin mirror) to resolve `org.owasp.dependencycheck`.
- Maven Central (or an approved mirror) to resolve application dependencies.
- Access to update NVD vulnerability data (directly via the NVD API or an approved internal mirror).
- An NVD API key is **strongly recommended** to minimize throttling; never embed keys in source code.

Dependency-Check plugin 13.x has specific environment requirements; plugin documentation lists compatibility tested across Gradle 7.6.4–9.x and requires at least Java 11 for the Gradle JVM. In enterprise environments, always check the compatibility matrix for **your exact version** rather than relying solely on lesson examples.

Running `dependencyCheckAnalyze` does more than invoke `javac`; it must also fetch or read vulnerability feeds. Thus the Java app may run immediately while the first scan fails due to networking or rate limiting. **Those are two distinct failure classes.**

### 5.2. Project structure

~~~text
gradle-sca-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── src/
│   ├── main/
│   │   └── java/
│   │       └── demo/
│   │           └── Main.java
│   └── test/
│       └── java/
│           └── demo/
│               └── MainTest.java
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.properties
        └── gradle-wrapper.jar
~~~

A new project needs an approved Gradle Wrapper generated before running `./gradlew` commands. Never copy a Wrapper JAR or SHA from an untrusted source when testing security tooling.

**`settings.gradle.kts`**

~~~kotlin
rootProject.name = "gradle-sca-demo"
~~~

### 5.3. Complete `build.gradle.kts`

~~~kotlin
plugins {
    application
    id("org.owasp.dependencycheck") version "13.0.0"
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.Main")
}

dependencies {
    implementation(
        "org.apache.commons:commons-lang3:3.14.0"
    )

    testImplementation(
        platform("org.junit:junit-bom:5.10.2")
    )
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}

dependencyCheck {
    // Block build when a vulnerability with CVSS >= 7.0 is found.
    failBuildOnCVSS.set(7.0f)

    // Never treat a scanner error as a successful scan.
    failOnError.set(true)

    // Produce human-readable and machine-readable reports.
    formats.set(listOf("HTML", "JSON"))

    // Receive NVD API key via environment variable, NEVER hardcode.
    nvd.apiKey.set(
        providers.environmentVariable("NVD_API_KEY")
    )
}

// Only wire the security gate into check after defining policy.
// Never assume the scanner is wired into check by default.
tasks.named("check") {
    dependsOn(tasks.named("dependencyCheckAnalyze"))
}
~~~

**Configuration meaning:**

1. `application` provides the Java plugin, source sets, `run`, and `Test` task.
2. Plugin `org.owasp.dependencycheck` is pinned to `13.0.0`; avoid dynamic versions.
3. Production dependency `commons-lang3` provides a concrete JAR with coordinates for SCA inspection. The version here is purely illustrative data, **not certified as vulnerability-free**.
4. JUnit dependencies are test-scoped. Scanners may skip test groups by default; to scan test toolchains as well, inspect scope settings carefully.
5. `failBuildOnCVSS.set(7.0f)` creates a quality gate for vulnerabilities meeting the threshold. This is a **lab policy**, not a universal threshold for every organization.
6. `failOnError.set(true)` prevents scanner/feed-update errors from being mistaken for a clean scan.
7. `formats.set(listOf("HTML", "JSON"))` requests both human-readable and CI-consumable reports.
8. `nvd.apiKey` reads `NVD_API_KEY` from the environment. Never place API keys in build files, Git, or log output.
9. `check.dependsOn(dependencyCheckAnalyze)` **adds the scanner to the quality gate**. Simply applying the plugin without this wiring does not guarantee `check` runs SCA.
10. Besides wiring into `check`, you can still run the scan task directly when focusing purely on security.

`DependencyCheckExtension` in plugin 13.x uses Gradle `Property` for `failBuildOnCVSS`, `formats`, `failOnError`, and the NVD API key; the sample uses `.set(...)` to avoid confusing managed properties with plain task fields. On older plugin versions, consult the matching DSL.

**Note:** `NVD_API_KEY` might not be set in your local environment. The Java app and `test` still run; vulnerability scans without a key may be slow, rate-limited, or fail to complete. CI should supply the key via a secret store.

### 5.4. `src/main/java/demo/Main.java`

~~~java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static String greeting(String name) {
        return "Xin chào, " + StringUtils.capitalize(name) + "!";
    }

    public static void main(String[] args) {
        System.out.println(greeting("gradle"));
    }
}
~~~

This is valid Java 17 that actually **uses an external dependency**. The scanner now has a production module to inventory beyond JUnit test dependencies.

### 5.5. `src/test/java/demo/MainTest.java`

~~~java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MainTest {

    @Test
    void capitalizesTheName() {
        assertEquals(
            "Xin chào, Gradle!",
            Main.greeting("gradle")
        );
    }
}
~~~

The test verifies behavior, **not CVEs**. Passing tests do not prove Commons Lang has no vulnerabilities; conversely, a vulnerability advisory does not automatically cause existing functional tests to fail.

### 5.6. Running the Java app and unit tests

Linux/macOS:

~~~bash
./gradlew --quiet run
./gradlew test --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --quiet run
.\gradlew.bat test --console=plain
~~~

**Exact stdout printed by `demo.Main`:**

~~~text
Xin chào, Gradle!
~~~

The JUnit test suite has **1 test case**, expected to pass when compile/runtime dependencies resolve. Gradle/JUnit logs do not have a fixed line count because versions, caches, OSes, console modes, and build outcomes vary.

You can cross-check plain Java with `javac` after Gradle downloads dependencies, provided you pass the exact Commons Lang JAR on compile/runtime classpaths. Since it is an external dependency outside the JDK, `Main.java` **cannot** compile with just `javac Main.java` without that JAR—highlighting Gradle's dependency management compared to raw `javac`.

### 5.7. Running the security scan

Linux/macOS:

~~~bash
./gradlew dependencyCheckAnalyze --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat dependencyCheckAnalyze --console=plain
~~~

**Results to verify**: the task analyzes configured dependencies, optionally updates the NVD cache, produces HTML/JSON reports, and exits according to `failOnError`/`failBuildOnCVSS`.

Default report paths in plugin 13.x are typically:

~~~text
build/reports/dependency-check/dependency-check-report.html
build/reports/dependency-check/dependency-check-report.json
~~~

The plugin uses Gradle's reporting base directory; if `outputDirectory` is customized, files appear at the configured destination. Before trusting CI status, verify the report file **actually exists, lists scanned packages, and carries a timestamp matching the scan**.

**Do not fabricate stdout claiming "0 vulnerabilities" or "1 CVE"**: NVD data evolves over time, classifiers differ, and a scanner might fail to fetch feeds. In this lab, only the Java source/stdout are fixed; actual vulnerability counts must come from running the scan and reading the report.

### 5.8. Running the quality gate

Because `tasks.named("check") { dependsOn(...) }` is declared:

~~~bash
./gradlew check --console=plain
~~~

The task graph includes Java `test` **and** `dependencyCheckAnalyze`. If a test fails, or the scanner errors (with `failOnError=true`), or a detected vulnerability meets the CVSS threshold, `check` fails.

To inspect the graph without running the scan:

~~~bash
./gradlew check --dry-run --console=plain
~~~

`--dry-run` only confirms task selection; it **does not** download vulnerability data, scan JARs, or prove a clean security report.

## 6. Four tasks of the OWASP Dependency-Check Gradle plugin

| Task | Function |
| --- | --- |
| `dependencyCheckAnalyze` | Analyzes a project's dependencies and generates reports |
| `dependencyCheckAggregate` | Analyzes at a multi-project/aggregate scope per plugin |
| `dependencyCheckUpdate` | Updates local NVD/cached vulnerability data |
| `dependencyCheckPurge` | Deletes the plugin's local NVD database to rebuild data |

**Do not confuse `dependencyCheckUpdate` with Gradle's `--refresh-dependencies`.** The first updates the scanner's vulnerability database; the second affects Gradle's dependency resolution cache. An accurate scan requires both a properly resolved dependency graph and a fresh vulnerability feed.

### 6.1. When to use Analyze?

Use `dependencyCheckAnalyze` to scan a single Java project; in a multi-project build, apply the plugin per project or select appropriate task paths. Evaluate the actual configuration scope: does it scan `runtimeClasspath`, test groups, annotation processors, custom configurations, or packaged artifacts?

### 6.2. When to use Aggregate?

With multiple subprojects `:core`, `:api`, `:app`, the plugin offers `dependencyCheckAggregate` for a combined report. Apply it at the root or application project according to your architecture, and consult docs for your exact plugin version.

Root example (**separate** pattern, not the single-module file in section 5):

~~~kotlin
plugins {
    id("org.owasp.dependencycheck") version "13.0.0"
}

tasks.named("check") {
    dependsOn(tasks.named("dependencyCheckAggregate"))
}
~~~

This snippet **assumes root has a `check` task** provided by the `base`/Java plugin or build logic; otherwise apply `base` or define an appropriate lifecycle policy. If the root project only applies Dependency-Check, invoke `./gradlew dependencyCheckAggregate` directly without requiring `check` at root.

**Do not accidentally wire both `Analyze` across all subprojects and `Aggregate` redundantly**, as that duplicates scanning and consumes NVD API requests/cache. Design a deliberate strategy: per-module scans for module owners, aggregate scans for release/security gates, or both on distinct cadences.

### 6.3. Update and Purge

~~~bash
./gradlew dependencyCheckUpdate --console=plain
~~~

Use when updating the CVE data cache. In CI, prefer a controlled cache/mirror with a data-age policy rather than forcing every ephemeral runner to download the full database on every PR.

~~~bash
./gradlew dependencyCheckPurge --console=plain
~~~

Use only when recovering from a corrupted cache/database, schema incompatibility, or plugin upgrade procedure. **Purge does not "fix CVEs"**; it wipes scanner data, requiring the next scan to re-download the feed—which can be slow or hit rate limits.

## 7. NVD API key, data feeds, and rate limiting

OWASP Dependency-Check uses the NVD API to update CVE data; initial full downloads can be heavy, and NVD enforces rate limits. Since Dependency-Check 9+, the maintainers strongly recommend using an **NVD API key**. Versions older than 12.1.0 were impacted by NVD API changes in 2026; use a supported plugin version and watch migration notes.

### 7.1. Supplying secrets via environment variables

Locally, configure `NVD_API_KEY` via your OS secret mechanism or a secret manager. Never expose real keys in source files, screenshots, CI logs, or commands saved in shell history.

In Gradle Kotlin DSL as in section 5:

~~~kotlin
dependencyCheck {
    nvd.apiKey.set(
        providers.environmentVariable("NVD_API_KEY")
    )
}
~~~

The CI secret store should inject that variable **only into trusted jobs**. If the secret is absent, workflow policy may prefer failing fast with a missing-key error rather than running an extremely slow unauthenticated scan. Never hard-code keys into committed `gradle.properties` files.

### 7.2. Stale data is also a risk

A cache updated last week may miss newly published advisories. Quality gates should monitor:

- Last successful feed update.
- Age of the NVD database/cache.
- HTTP errors and 429/403 rate limiting.
- Scanner and plugin versions.
- Suppression policies and expiration dates.
- Report timestamps and scan coverage.

`autoUpdate` is enabled by default; do not disable it permanently just to speed up CI. When running offline is unavoidable, maintain a **feed-sync or NVD data mirror** pipeline and track data freshness.

### 7.3. Why many pipelines use an NVD mirror

If 20 concurrent CI jobs all update the full NVD database, they trigger rate limits and waste CI minutes. A cleaner architecture:

~~~text
NVD API / authorized feed
            |
            v
controlled update/mirror job
            |
            v
managed cache/data feed
            |
            +--> PR scanner jobs
            |
            +--> nightly aggregate scan
            |
            +--> release security gate
~~~

Configure mirrors via Dependency-Check's supported mechanisms (`nvd.datafeedUrl`, data/cache options), protecting integrity and credentials. **Do not treat a homegrown mirror as trustworthy merely because scans run fast.** If a cache corrupts, diagnose the root cause before purging.

### 7.4. Fail closed on scanner errors

`failOnError=true` ensures scanner errors fail the build, distinguishing **"unable to check"** from **"checked and found clean"**. For release pipelines, this is usually the safe default. If resilience against NVD outages is needed, isolate scanning into a required security stage with retries, cache/mirroring, and SLAs rather than setting `failOnError=false` and silently skipping scans.

## 8. CVSS gates: defaults are not a safe policy

A crucial detail in OWASP Dependency-Check Gradle docs: `failBuildOnCVSS` defaults to **11**, whereas CVSS scores normally range from 0 to 10. Therefore, **the default will not fail a build just because a CVE is found**. To enforce a gate, set a deliberate threshold.

Example:

~~~kotlin
dependencyCheck {
    failBuildOnCVSS.set(7.0f)
    failOnError.set(true)
}
~~~

This is a **DSL snippet** to add/edit in a project that already applies the plugin, not a standalone build file.

| Option | Meaning |
| --- | --- |
| `failBuildOnCVSS` | CVSS threshold at or above which the scan fails the build |
| `failOnError` | Whether scanner/data-update execution errors fail the build |
| `junitFailOnCVSS` | Separate threshold when emitting JUNIT-format reports |
| `format` / `formats` | Selects report output formats |
| `skipTestGroups` | Skips certain test dependencies per plugin rules |
| `scanConfigurations` | Explicitly specifies configurations to scan |
| `skipConfigurations` | Explicitly specifies configurations to skip |
| `suppressionFile(s)` | Applies reviewed suppressions |
| `failBuildOnUnusedSuppressionRule` | Fails if a suppression rule no longer matches anything |

**`scanConfigurations` and `skipConfigurations` are mutually exclusive**: do not specify conflicting lists for both. `skipTestGroups` defaults to `true` in plugin docs; to audit JUnit/test tooling, inspect scope explicitly and adjust policy accordingly.

### 8.1. Severity is not the only remediation priority

A CVE with CVSS 9.8 may be unreachable in the application yet still needs recording, verification, an approved exception, or an upgrade. A CVSS 6.5 flaw on a public internet-facing endpoint listed in CISA KEV may demand immediate action. Define **triage rules** combining severity, active exploitation, reachability, exposure, and time-to-fix instead of relying solely on "CVSS 7.0".

### 8.2. Do not hide findings with threshold 11

Using `failBuildOnCVSS=11.0` can help while collecting initial baseline reports, but **that is audit mode**, not a security gate. If `check` exits cleanly in audit mode while vulnerabilities exist in the report, CI must surface the audit status with a tracked backlog and owner—never claim the scan passed risk checks.

## 9. Choosing scan scope: runtime, test, annotation processors, plugins

A Java application can define many Gradle configurations. SCA is not merely reading `implementation` lines from source files.

### 9.1. `runtimeClasspath`

For applications, `runtimeClasspath` is usually the primary starting point because it holds the JARs needed at runtime. Inspect:

~~~bash
./gradlew dependencies --configuration runtimeClasspath --console=plain
~~~

When a security report flags a module you did not declare directly, run `dependencyInsight`:

~~~bash
./gradlew dependencyInsight \
  --dependency commons-lang3 \
  --configuration runtimeClasspath \
  --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath --console=plain
~~~

`dependencyInsight` shows the selected version, requested versions, selection reasons, and dependency paths bringing the module into the graph. It **does not fetch CVE data itself**, but reveals where to upgrade or constrain the dependency.

### 9.2. Test dependencies

Test libraries do not necessarily ship in production JARs, yet vulnerabilities in them can still affect CI/test runners or widen the attack surface when tests process untrusted inputs.

In plugin docs, `skipTestGroups` defaults to `true`. If your organization's policy requires scanning test tooling as well:

~~~kotlin
dependencyCheck {
    skipTestGroups.set(false)
}
~~~

This is an **optional add-on**; exact detection of test groups also depends on plugin/configuration naming. Verify the report actually lists test dependencies rather than trusting the flag alone.

### 9.3. Annotation processors and Gradle build plugins

Annotation processors and Gradle plugins run during the build/CI with filesystem access, code execution, and often network access. They carry their own supply-chain risks and should not be ignored merely because they are absent from the runtime JAR.

The OWASP plugin offers `scanBuildEnv` (default `false` per docs) to broaden build-environment coverage. However, plugin DSL resolution, buildscript, and included builds involve many nuances; **do not assume `scanBuildEnv=true` guarantees scanning every binary Gradle downloads**.

For critical systems, add plugin version reviews, restricted plugin repositories, dependency verification, and dedicated build-toolchain scanning. Clearly separate **application dependencies** from **build dependencies** in reports and ownership.

### 9.4. Inspecting custom configurations

If a team uses `providedRuntime`, `developmentOnly`, `integrationTestRuntimeClasspath`, or custom configurations, you may need to select:

~~~kotlin
dependencyCheck {
    scanConfigurations.set(
        listOf("runtimeClasspath", "testRuntimeClasspath")
    )
}
~~~

This DSL snippet **only makes sense** when those exact configurations exist and you intentionally restrict scanning to them. Scanning only two configurations means modules in `annotationProcessor` or custom scopes **will no longer be checked** unless covered by another policy.

Do not set `scanConfigurations` at the root of a multi-project build assuming every module shares identical configuration names.

### 9.5. Fat JARs, container images, and deployment

A Spring Boot executable JAR packages nested JARs. A Docker image adds OS packages, base image libraries, and a JDK runtime. Scanning Gradle dependencies **does not replace** scanning the final artifact or container image.

A complete release pipeline typically includes:

~~~text
Resolved Gradle graph
       |
       +--> Dependency/SBOM scan
       |
       v
Packaged JAR/WAR
       |
       +--> Artifact scan (if required)
       |
       v
Container image
       |
       +--> OS/JDK/application image scan
       |
       v
Deployment policy
~~~

**An SBOM must match the boundary of the artifact it accompanies.** Never attach a monorepo-wide aggregate SBOM to a single service JAR without clearly explaining its scope.

## 10. Reading reports accurately

With OWASP Dependency-Check, the HTML report offers summaries and finding details, while JSON/SARIF suit automation and triage.

A report table typically includes:

| Field | Meaning |
| --- | --- |
| Dependency filename/coordinates | Identified artifact, such as a JAR, POM, or module |
| Evidence / CPE / PURL | Evidence and identifiers used for product matching |
| CVE/advisory ID | Linked public vulnerability |
| Affected version / fixed version | Vulnerable ranges and patched version when available from feeds |
| CVSS / severity | Score/severity per scoring source and version |
| References | NVD/vendor advisories/changelogs |
| Suppressed | Whether an exception suppressed the finding |
| Scan timestamp / database age | When the scan ran and how fresh its data was |

**Never treat a report as immutable.** As NVD or vendors update mappings, affected ranges, or CVSS scores, re-scanning later can yield different results even when the dependency graph has not changed.

### 10.1. Example of interpreting a finding

Suppose the scanner flags a transitive module `org.example:codec:1.7` with an advisory. This is a **hypothetical example**, not claiming such a module or CVE exists in reality.

An investigation workflow:

1. Verify the coordinates and selected version in the report.
2. Cross-check Maven artifact metadata and `dependencyInsight`.
3. Read the original advisory, affected version range, and fixed version.
4. Check whether `codec` is included in production runtime/artifacts.
5. Check whether the vulnerable code/API is reachable, without dismissing prematurely lacking evidence.
6. Upgrade the parent dependency or add an appropriate constraint.
7. Re-run the scanner and tests.
8. Record the decision and owner in the security ticket.

### 10.2. Why does CPE matching produce false positives?

A JAR whose filename resembles another product can be mis-mapped to the wrong CPE. For example, a Java package named `xml-parser` might be matched to an unrelated product from a different publisher. Before escalating severity, compare vendor/package identifiers, coordinates, CPEs, and the original advisory.

Never suppress broadly by JAR name. Identify the exact component and document why it is a false positive.

### 10.3. Why do false negatives happen?

A scanner can miss vulnerabilities due to:

- The module living outside selected `scanConfigurations`.
- Artifacts being shaded/relocated with stripped metadata.
- Undisclosed CVEs or advisories not yet ingested into the database.
- Incomplete CPE/PURL matching.
- An overly stale database cache.
- Private/internal repositories lacking proper metadata.
- Advisories carrying only vendor-specific IDs not yet in feeds.
- Components downloaded via custom CI scripts outside Gradle resolution.

Therefore, **0 findings can never be the sole safety criterion**.

## 11. Remediation options: upgrade, replace, constraint, exclude

When a finding is confirmed and a fix exists, prefer upgrading the module to a tested, patched version. In Gradle's dependency graph, several mechanisms exist depending on structure.

### 11.1. Upgrading a direct dependency

Suppose you have:

~~~kotlin
dependencies {
    implementation("com.vendor:core:1.0")
}
~~~

And the vendor advisory lists `1.2` as the fixed version (**illustrative** coordinates/versions only):

~~~kotlin
dependencies {
    implementation("com.vendor:core:1.2")
}
~~~

Inspect the graph, compile/test, run integration tests, check ABI compatibility, and re-scan. Do not blindly upgrade to `latest.release` or dynamic versions just to clear a finding, as that undermines build reproducibility.

### 11.2. Transitive modules: upgrade parent or use a constraint

Suppose `business-client:1.0` pulls in vulnerable `codec:1.7`, and the vendor tested `codec:1.8`. If a patched parent release exists, **prefer upgrading the parent**.

When temporarily applying a version constraint after checking compatibility:

~~~kotlin
dependencies {
    implementation("com.example:business-client:1.0")

    constraints {
        implementation("org.example:codec:1.8") {
            because(
                "This codec version was evaluated and tested per advisory"
            )
        }
    }
}
~~~

This is an **illustrative snippet** with hypothetical coordinates and versions, not a real CVE remediation recipe. Constraints participate in version selection only when the module appears in the graph; they **do not add the module** if no dependency requests it.

Verify with:

~~~bash
./gradlew dependencyInsight \
  --dependency codec \
  --configuration runtimeClasspath
~~~

### 11.3. Exclusion is not a blanket "delete the CVE" trick

If a transitive module is genuinely unused, it can be explicitly excluded:

~~~kotlin
dependencies {
    implementation("com.example:business-client:1.0") {
        exclude(
            group = "org.example",
            module = "unused-codec"
        )
    }
}
~~~

However, if the library needs `unused-codec` at runtime, excluding it causes `NoClassDefFoundError` or broken behavior. Always run integration tests and inspect the packaged artifact.

**Address the root vulnerability rather than merely making a CVE line vanish from a report.**

### 11.4. BOM/platform and lockfiles

When managing a library family via a Maven BOM or Java Platform, update the BOM/platform so modules stay compatible, then update dependency locks if locking is enabled. Do not force one arbitrary JAR from a family onto a higher version when the vendor expects a synchronized release train.

Keep straight:

- Gradle **Version Catalog**: aliases and declared versions.
- Gradle **Platform/BOM/constraints**: version requirements participating in resolution.
- `gradle.lockfile`: locked selected module versions.
- Dependency verification: whether artifact bytes match trusted hashes/signatures.
- Vulnerability scanner: whether those resolved versions/artifacts carry known advisories.

These layers complement one another; none replaces all the others.

## 12. OSV-Scanner: a CLI option for lockfiles and SBOMs

**OSV-Scanner v2** works differently from OWASP Dependency-Check. It extracts dependencies from supported formats and matches them against the OSV vulnerability database.

Per OSV-Scanner v2's format list, supported Java-related files include:

- `gradle.lockfile` (Gradle dependency locking).
- `buildscript-gradle.lockfile`.
- `gradle/verification-metadata.xml`.
- `pom.xml`.
- Various artifact/binary/SBOM formats depending on subcommand.

For Gradle, **scanning a resolved lockfile is far more reliable than scanning raw `build.gradle.kts` text**, because the lockfile records resolved versions. Never assume OSV-Scanner resolves every dynamic dependency declared in an arbitrary build script.

### 12.1. Creating lock state for a Java project

Add to the Java project's `build.gradle.kts`:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Then resolve the target configuration:

~~~bash
./gradlew dependencies \
  --configuration runtimeClasspath \
  --write-locks \
  --console=plain
~~~

For a single-module project, the file is typically:

~~~text
gradle.lockfile
~~~

In a multi-project build, lockfiles live per project (e.g., `app/gradle.lockfile`), and the relevant configurations of each project must be resolved. Lockfiles are not automatically generated for configurations that were never resolved.

**Review and commit lockfiles** as part of your version policy. Never hand-edit a lockfile to "remove a CVE" without updating the actual dependency graph.

### 12.2. Scanning with OSV-Scanner v2

After installing the **official OSV-Scanner v2 binary** per project instructions, run from the project root:

~~~bash
osv-scanner scan source -r .
~~~

Or target a specific lockfile:

~~~bash
osv-scanner scan source --lockfile=gradle.lockfile
~~~

This is an external CLI outside Gradle, not a task added by the Java plugin. `-r` recursively scans supported lockfiles/manifests/SBOMs; in a monorepo it may pick up many files and take longer.

CVE results vary with time and OSV data. If the scanner rejects options due to v1/v2 differences, run `osv-scanner --help` and consult v2 documentation instead of mixing flags across major versions.

### 12.3. An important limitation

Gradle's `gradle.lockfile` reflects locked versions of **configurations that were resolved with locking enabled**. If the project did not generate a lockfile for runtime or published artifacts omit locked scopes, lockfile scanning can miss components.

When OSV-Scanner reads `verification-metadata.xml`, that file can also include artifacts from other scopes and does not necessarily mirror a single runtime artifact; distinguish **"verified artifacts"** from **"deployed runtime dependencies"**.

### 12.4. Scanning Maven ecosystems separately

OSV-Scanner supports transitive resolution for `pom.xml` within documented limits, yet a `pom.xml` **does not inherently capture every Gradle variant, rule, or resolution substitution**. For Gradle-native builds, prefer resolved-graph/SBOM outputs or project-accurate lockfiles.

### 12.5. Do not stuff a CLI scanner into `check`'s `doLast`

A quick but fragile shortcut is:

~~~kotlin
tasks.named("check") {
    doLast {
        // Invoking a shell command without declared inputs/outputs.
    }
}
~~~

This breaks task caching, configuration cache, and version/result tracking. To integrate OSV CLI into Gradle, build a **dedicated task type or plugin declaring proper inputs/outputs** and depending on SBOM/lockfile generation. In CI, running the CLI in a dedicated stage is often cleaner.

## 13. CycloneDX SBOM: inventory first, scan second

An **SBOM (Software Bill of Materials)** lists a product's components and their relationships. CycloneDX is a widely used format; an SBOM can be scanned by OSV-Scanner, Dependency-Track, or other SCA platforms.

CycloneDX Gradle plugin 3.x distinguishes **Direct SBOMs** per project from an **Aggregate SBOM** for the build.

### 13.1. Generating an SBOM at the root project

In root `build.gradle.kts` (**separate** sample, not the full code from section 5):

~~~kotlin
plugins {
    id("org.cyclonedx.bom") version "3.5.1"
}
~~~

Then:

~~~bash
./gradlew cyclonedxBom --console=plain
~~~

Per plugin 3.x, default aggregate output paths are typically:

~~~text
build/reports/cyclonedx/bom.json
build/reports/cyclonedx/bom.xml
~~~

Subproject Direct SBOMs appear under:

~~~text
<subproject>/build/reports/cyclonedx-direct/bom.json
<subproject>/build/reports/cyclonedx-direct/bom.xml
~~~

Depending on plugin version/configuration, the root project may also emit a direct SBOM. Inspect the actual files before uploading; do not assume `:app:jar` encompasses the entire aggregate inventory of modules not packaged with `:app`.

### 13.2. Direct vs. Aggregate SBOM

| SBOM | Best For | Caveats |
| --- | --- | --- |
| Direct SBOM of `:app` | Attaching to the artifact/JAR released by `:app` | Ensure scope matches packaging |
| Direct SBOM of `:lib` | Standalone library published to Maven | Describes that module, not the whole system |
| Aggregate SBOM at root | Multi-project inventory/review across a build | May include modules not shipped in a specific service |

An SBOM generated from the resolved dependency graph **does not guarantee** inclusion of OS packages in container images, JDK runtimes, or binaries downloaded by custom tasks. Complete deployment inventories require image/artifact scanning too.

### 13.3. Scanning an SBOM with OSV-Scanner

With scanner v2 and a valid CycloneDX file:

~~~bash
osv-scanner scan source -L build/reports/cyclonedx/bom.json
~~~

Per OSV-Scanner docs, `scan source` accepts SBOMs/lockfiles via `-L` and supports CycloneDX filenames matching expected patterns. If a tool requires a specific filename suffix, configure plugin output accordingly or pass the path explicitly as above.

**Rule:** generating an SBOM ≠ finding CVEs. Vulnerability matching and triage are separate steps. If an SBOM goes stale relative to the deployed binary, its scan results no longer represent the new release.

### 13.4. Dependency-Track for continuous monitoring

When an organization manages many services and release versions, a platform like OWASP Dependency-Track ingests SBOMs, tracks project/version identities, stores inventories, and periodically re-evaluates advisories.

Governance essentials:

- SBOM provenance and project identity.
- Binding each release to its exact version/artifact.
- API tokens and upload access controls.
- Retention policies and security tickets.
- Finding ownership and review cadence.
- Never publishing SBOMs containing internal module names outside approved policies.

Do not adopt Dependency-Track merely "to have a dashboard" if findings are never triaged, assigned owners, or resolved.

## 14. False positives: investigate before suppressing

SCA relies on heuristics, database aliases, and matching logic. A finding may **not apply** to an artifact because the scanner matched the wrong CPE, a package was forked under another vendor, or affected version ranges were misrecorded.

When investigating a suspected false positive:

1. Record artifact coordinates (`group:name:version`), SHA-256 if available, PURL, and CPE.
2. Open the original advisory and inspect affected ranges and ecosystem.
3. Cross-check the publisher, source repository, and scanner evidence.
4. Verify the actual JAR, classpath/packaging, and runtime environment.
5. Document the non-applicability rationale, approver, and evidence.
6. If suppression is necessary, suppress **only the exact package/version/ID**, with a review expiration date.
7. Re-scan after adding the suppression to confirm remaining findings still surface.

Suppressing a vulnerability so it disappears from a report **is not proof that the CVE was fixed**. It is solely a reporting/gate exception.

### 14.1. OWASP Dependency-Check suppression XML

The plugin supports `suppressionFile` or `suppressionFiles`. Does it use Checkstyle-style syntax? **No**: OWASP Dependency-Check suppressions use their **own XML schema**, distinct from Checkstyle's `suppressions.xml`.

A suppression can match by package/filename, CPE, CVE, or other fields depending on engine version. Read Dependency-Check's suppression docs and specify narrow matchers; an overly broad regex can silence an entire library.

Because suppressions hide security detections, **this lesson does not provide a real CVE suppression snippet to copy blindly**. For a reviewed false positive, generate the suppression template from your exact scanner version's report/CLI, tighten identifiers, and add justification and an expiry date.

A configuration path (only when the file is added via a reviewed PR):

~~~kotlin
dependencyCheck {
    suppressionFile.set(
        layout.projectDirectory.file("config/security/suppressions.xml")
            .asFile.absolutePath
    )
}
~~~

This is an **optional snippet** for a plugin using `Property<String>` for `suppressionFile`; to use it, supply valid XML matching the OWASP Dependency-Check schema, not a Checkstyle XML. Never add an empty file just to make errors go away.

### 14.2. Expiry and unused suppressions

OWASP Dependency-Check supports expiration dates (`until`) on suppression rules and the setting:

~~~kotlin
dependencyCheck {
    failBuildOnUnusedSuppressionRule.set(true)
}
~~~

Idea: when a suppression no longer matches anything, CI requires removing the stale exception. Before enabling this on a large project, audit existing suppressions and plugin version behavior; do not enable it abruptly with uncleaned legacy rules.

### 14.3. Avoid suppressing just because no fix exists yet

A confirmed CVE that lacks a patched version **is not a false positive**. If temporary risk acceptance is needed, record a formal risk acceptance with an owner, expiration date, and compensating controls—do not disguise it as a technical false-positive suppression to silence the scanner.

## 15. False negatives: do not trust a clean report blindly

A scanner cannot detect undisclosed vulnerabilities and depends heavily on component extraction quality.

To reduce blind spots:

- Scan the real runtime dependency graph and final packaged artifact/binary.
- Audit shaded, relocated, or embedded JARs.
- Add container image scanning when deploying containers.
- Scan build plugins and annotation processors in an appropriate pipeline.
- Verify feed freshness and supported plugin versions.
- Monitor vendor security bulletins if ecosystem packages are poorly covered by OSV/NVD.
- Generate and archive SBOMs for released artifacts to enable future re-scans.
- Never ignore classpath dependencies merely because they are absent from `build.gradle.kts`.
- Detect scanner failures, empty reports, and zero scanned components so "scan didn't run" never masquerades as "0 CVEs".

### 15.1. Classic case: shaded JARs

If library A bundles library B's classes inside A's own JAR, the Gradle graph may lack dependency coordinates for B. Metadata-only scanners may miss B or assign the wrong version. Scanning the final binary and verifying provenance/package contents becomes essential.

### 15.2. Another case: native dependencies

JNI/native `.so`/`.dll` binaries, Alpine/Debian OS packages, and the JDK image are not Maven modules. Java Gradle graph scanners do not cover them automatically. Container releases need image-level SBOM/SCA and base-image checks.

## 16. Controlling change with Version Catalogs, BOMs, and dependency locking

A **Version Catalog** centralizes declared versions:

~~~toml
[versions]
commons-lang = "3.14.0"

[libraries]
commons-lang = {
    module = "org.apache.commons:commons-lang3",
    version.ref = "commons-lang"
}
~~~

This is a **`gradle/libs.versions.toml` snippet**, not a replacement for `build.gradle.kts`. It aids code review of declared versions, yet **does not guarantee** another transitive dependency won't push Gradle to select a higher version.

**Java Platform/BOM** adds constraints into the resolution graph to coordinate library families. Still, a BOM version can carry known vulnerabilities if the vendor hasn't patched it or the app pins an old release train.

**Dependency locking** records resolved versions for configurations:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

A controlled update:

~~~bash
./gradlew dependencies \
  --configuration runtimeClasspath \
  --write-locks \
  --console=plain
~~~

Then review `gradle.lockfile` and re-scan for CVEs.

**Dependency Verification** checks artifact checksums/signatures to protect integrity, without proving a library lacks CVEs. **Wrapper `distributionSha256Sum`** protects the downloaded Gradle distribution ZIP, not application dependencies.

Diagram:

~~~text
Version Catalog/BOM/constraints
           |
           v
Gradle resolves versions
           |
           +--> dependency locking (pin selection)
           |
           +--> dependency verification (artifact bytes)
           |
           v
Runtime graph / packaged artifact
           |
           +--> OWASP Dependency-Check or OSV-Scanner
           +--> CycloneDX SBOM -> downstream scanner
           |
           v
Triage -> Upgrade/Replace/Mitigate -> Test -> Re-scan
~~~

Do not abandon lockfiles or verification metadata when adopting a vulnerability scanner; the layers reinforce one another.

## 17. Designing CI/CD: PR, nightly, and release

A robust SCA pipeline separates **scan execution**, **feed health**, **quality gates**, and **remediation ownership**.

### 17.1. PR pipeline

- Run compilation and unit tests.
- Scan resolved dependency versions or updated SBOMs.
- Fail on scanner errors per policy.
- Fail on CVEs exceeding thresholds without approved exceptions.
- Upload reports as CI artifacts with proper retention.
- Review diffs to dependency declarations, BOMs, lockfiles, and security reports before merging.

### 17.2. Nightly/recurring scans

Even without source changes, NVD/OSV publish new advisories daily. A build passing yesterday **does not guarantee** zero findings today. Nightly scans re-evaluating released projects are valuable:

- Refresh vulnerability feeds/mirrors.
- Scan release SBOMs and active branches.
- Open tickets for newly discovered findings.
- Prioritize by severity, KEV, EPSS, and exploitability.
- Track remediation SLAs and expiring exceptions.
- Avoid rebuilding artifacts solely to re-scan when a trustworthy versioned SBOM already exists.

### 17.3. Release pipeline

At release time, the security gate must reflect the exact deployed artifact, not just source manifests. An illustrative workflow:

~~~bash
set -e

./gradlew clean test --console=plain

./gradlew dependencyCheckAnalyze --console=plain

./gradlew assemble --console=plain
~~~

**This is an illustrative script** for the single-module project in section 5. If `check` already depends on `dependencyCheckAnalyze`, you can simplify to:

~~~bash
set -e
./gradlew clean build --console=plain
~~~

Only do so after verifying `check`'s graph genuinely includes the scanner and the pipeline passes neither `-x dependencyCheckAnalyze` nor `failOnError=false`. Whether scanning runs before or after `assemble` is flexible; output and quality policies govern the order.

### 17.4. Why `BUILD SUCCESSFUL` alone is not enough

If `failBuildOnCVSS` sits at default 11, a report containing critical CVEs can still accompany `BUILD SUCCESSFUL`. If the scanner was skipped or `skip=true` was set, the gate never ran. CI must verify:

1. The scanner task was scheduled and executed cleanly.
2. Reports list the scanned dependencies.
3. Feed timestamps and scanner versions are valid.
4. Quality policy thresholds are properly enabled.
5. No unapproved suppressions exist.
6. The report belongs to the exact project/release build.

### 17.5. Securing stored reports

HTML/JSON/SARIF reports expose dependency names, internal Maven artifact names, and paths. CI should store them in access-controlled artifact storage, never publicly by default. Never log or store NVD API keys or registry credentials inside reports/logs.

### 17.6. Fail vs. monitor modes

| Mode | When Appropriate | Conditions |
| --- | --- | --- |
| Enforced gate | PRs or releases with an established vulnerability policy | Proper `failBuildOnCVSS`, `failOnError=true`, real reports |
| Monitor/audit | Legacy codebase without a clean zero-CVE baseline yet | Clear finding reports, tickets/owners, deadline to enforce |
| Nightly alerting | Catching newly disclosed CVEs post-release | Fresh feeds, alerts, remediation SLAs |
| Emergency exception | Vendor fix unavailable or blocking incompatibility | Time-bound approval, narrow scope, compensating controls |

Monitor mode does not mean "scanned equals safe"; responsible owners must review reports.

## 18. Troubleshooting table

| Symptom | Possible Cause | Investigation Steps |
| --- | --- | --- |
| `dependencyCheckAnalyze` not found | Plugin not applied or wrong project/task path | Check `plugins` block, `tasks --all`, root vs. subproject |
| Task fails before producing report | Plugin/Gradle/JDK error, repository, or NVD API issue | Read stack trace and logs; do not infer CVEs |
| NVD API 403/429 | Rate limit, missing/invalid key, concurrent CI jobs | Use valid secret, cache/mirror, exponential backoff per docs |
| First scan takes very long | Full NVD data download and indexing | Use managed cache/mirror; do not hastily disable `autoUpdate` |
| Scanner reports incompatible H2 database | Plugin/schema upgrade or stale cache | Read migration notes; run intentional purge |
| `BUILD SUCCESSFUL` yet report shows CVEs | Default `failBuildOnCVSS` 11 or audit policy | Set `failBuildOnCVSS`; verify gate wiring |
| `check` skips the scanner | Missing `dependsOn(dependencyCheckAnalyze)` | Wire explicitly; check with `--dry-run` |
| Report omits test dependencies | `skipTestGroups` or scan scope | Review `skipTestGroups`/`scanConfigurations` |
| Transitive JAR missing | Scanned declared deps only; shaded/variant differences | Inspect `runtimeClasspath`/final binary |
| CVE assigned to wrong artifact | CPE false positive | Compare vendor/PURL/advisory; add narrow reviewed suppression |
| Known CVE missed by scanner | Stale DB, uningested CVE, narrow scan scope | Check data source, graph, vendor advisory |
| Local vs. CI mismatch | Cache age, plugin versions, repositories, scan scope | Pin versions; diff reports and graphs |
| OSV misses Gradle deps | Missing lockfile, wrong root directory, unsupported format | Generate lockfile and run `source scan -r` at right root |
| CycloneDX SBOM missing modules | Direct vs. aggregate scope or disabled task | Check source/aggregate boundaries |
| Scanner uses excessive RAM | NVD indexing / JAR analyzers | Tune JVM/cache/runner resources; avoid concurrent full updates |
| Stale report persists after failure | `build/` kept previous artifact | Check timestamps/job artifacts; clean output policy |
| Build passes despite scanner error | `failOnError=false` or scan missing from graph | Require stage and set `failOnError=true` |
| Pinning transitive version breaks runtime | Constraint/exclude broke ABI compatibility | Inspect `dependencyInsight` and run integration tests |
| Suppression expired | Policy deadline reached | Re-evaluate finding/fix; do not renew blindly |
| Secret leaked in logs | API key passed/printed unsafely | Rotate/revoke key; fix pipeline secret handling |
| Image scan finds fewer CVEs than Gradle | Different DBs/scopes/component extractors | Compare SBOMs and coverage; never assume one scanner is complete |

## 19. Example of systematic security triage

Assume the app report contains:

~~~text
Module: org.example:codec:1.7
Path:   app -> business-client:1.0 -> codec:1.7
Finding: security advisory
Status: action required
~~~

These coordinates and findings solely illustrate the workflow and **are not a confirmed real-world CVE**.

### Step 1: Identify exact package and version

~~~bash
./gradlew dependencyInsight \
  --dependency codec \
  --configuration runtimeClasspath
~~~

Check direct vs. transitive status, selected variant, requested versions, and conflict-resolution reasons.

### Step 2: Open the official advisory

Inspect affected/fixed versions, CVE aliases, attack vector, prerequisites, mitigations, vendor statements, and package caveats. Never rely solely on a summary CVSS number.

### Step 3: Assess impact

- Is the module packaged into the deployed artifact?
- Is the vulnerable class/method reachable from untrusted input?
- Are public endpoints or deserialization/templating/network parsers involved?
- Do WAFs, rate limits, sandboxes, or feature flags reduce exposure?
- Does the vendor offer a compatible fixed version or backported patch?
- Does the flaw reside in CI/build tooling or production runtime?

### Step 4: Propose remediation

Prefer upgrading the parent module or BOM/platform per the vendor's compatibility matrix. If a direct constraint is necessary, write tests and document its temporary nature. If no fix exists, reduce attack surface or disable features under an approved risk acceptance.

### Step 5: Verify

Run unit/integration/regression tests, inspect the updated dependency graph, re-scan with refreshed feeds, and compare old vs. new reports. Do not just look at `BUILD SUCCESSFUL` while ignoring the report.

### Step 6: Close the security ticket

Document the fix version, task/commit, scanner evidence, owner, and completion date; if unpatched, record the exception expiry and monitoring plan.

## 20. Security risks of the scanner and build pipeline itself

An SCA plugin is itself **third-party code executing inside the Gradle build**, with access to dependencies, local caches, and the network. Therefore:

- Pin plugin versions from trusted sources.
- Restrict plugin repositories.
- Use the official Gradle Wrapper and verify distributions/JARs per policy.
- Enable dependency verification for artifact checksums/signatures.
- Never expose `NVD_API_KEY` or private registry credentials to untrusted fork PR jobs.
- Never log environment variables or secrets.
- Secure cache paths with proper permissions; never share writable caches across security trust boundaries.
- For external CLI scanners, use approved binaries/OCI images pinned by version/digest.
- Audit outbound network calls and uploaded data before sending internal SBOMs/reports to SaaS tools.

### 20.1. Handle dynamic vulnerability data carefully

SCA reports are not purely deterministic like unit test outputs: advisory feeds evolve. To reproduce a past security decision, record the scanner/plugin version, feed timestamps, artifact version, lockfile/SBOM hash, and report ID. That lets the team distinguish a "new dependency" from a "new advisory".

### 20.2. Never download and execute a malicious library to test a scanner

To learn SCA configuration, **there is no need** to introduce a critically vulnerable dependency into a production project or run exploit PoCs. This lab uses standard Commons Lang and notes that CVE counts can change over time. If your organization must test CVE failure policies, use an **isolated fixture or mocked report file** controlled by the security team—never mix it into application artifacts.

## 21. Long-term operational workflow

Scanning once at project creation is insufficient because new CVEs emerge continuously. A practical SCA program includes:

1. **Inventory:** know every service, artifact, runtime, and build-tooling dependency.
2. **Baseline:** scan active versions and establish a prioritized backlog.
3. **Gate:** enforce severity/risk thresholds on PRs and releases.
4. **Refresh:** update vulnerability feeds or mirrors on schedule.
5. **Triage:** separate true/false positives, reachability, and exploitability.
6. **Remediate:** upgrade, replace, or mitigate per SLAs.
7. **Verify:** test, re-scan, check resolved graphs, emit fresh SBOMs.
8. **Exception:** time-bound approvals with clear ownership.
9. **Monitor:** re-scan released SBOMs even when sources haven't changed.
10. **Audit:** retain decision records and policy metrics.

Governance metrics might track median remediation time, overdue findings, scan coverage across services, feed freshness, and soon-to-expire exceptions. Never game "0 findings" by shrinking scan scope or adding blanket suppressions.

## 22. Extended practice: multi-module Gradle build

Suppose:

~~~text
root/
├── settings.gradle.kts
├── build.gradle.kts
├── core/build.gradle.kts
├── api/build.gradle.kts
└── app/build.gradle.kts
~~~

**`settings.gradle.kts`**:

~~~kotlin
rootProject.name = "secure-multi-project"
include(":core", ":api", ":app")
~~~

Each Java subproject declares its own dependencies. To generate an aggregate release report:

- Apply OWASP Dependency-Check at the root or appropriate application project.
- Use `dependencyCheckAggregate`.
- Verify which modules the plugin covers.
- Wire into root's quality gate if root has a `check` task; otherwise invoke the task directly in CI.
- When creating a CycloneDX Aggregate SBOM, remember it inventories the entire build, not proving every module ships inside a single deployable unit.

Illustrative root script **dedicated to aggregation**:

~~~kotlin
plugins {
    base
    id("org.owasp.dependencycheck") version "13.0.0"
}

dependencyCheck {
    failBuildOnCVSS.set(7.0f)
    failOnError.set(true)
    formats.set(listOf("HTML", "JSON"))
    nvd.apiKey.set(
        providers.environmentVariable("NVD_API_KEY")
    )
}

tasks.named("check") {
    dependsOn(tasks.named("dependencyCheckAggregate"))
}
~~~

This is not a complete script for `:core`, `:api`, and `:app`; those still need Java plugins, dependencies, and repositories per module. On plugin 13.x, test root aggregation on a real repo to confirm `scanProjects`/`skipProjects` and the Gradle project graph behave as intended.

A CI command:

~~~bash
./gradlew dependencyCheckAggregate --console=plain
~~~

**Only use an aggregate report as a release gate when you know exactly which projects it scans.** To protect an independent service, a Direct SBOM or per-project report aligned with the exact release boundary can be more accurate.

## 23. Misconceptions to avoid

### 23.1. "Gradle build passed, so dependencies are safe"

False. Default `test`/`check` do not run SCA. Even with a scanner wired in, `failBuildOnCVSS=11` can generate reports with vulnerabilities without failing the build.

### 23.2. "We have `gradle.lockfile`, so there are no CVEs"

False. Lockfiles pin module versions; those pinned versions can still contain vulnerabilities. Locking can even retain a vulnerable version longer if not periodically updated.

### 23.3. "We verify JAR SHA-256 checksums, so the JAR is safe"

False. Checksums verify bytes match a baseline; a genuine artifact distributed by its publisher can still carry CVEs or logic flaws.

### 23.4. "An SBOM is a vulnerability scan result"

False. An SBOM is an inventory. A scanner/analyzer is still required to match packages/versions against advisories. Stale SBOMs also misrepresent deployed artifacts.

### 23.5. "Suppress all false positives until the report shows 0 findings"

False. Overbroad or undated/unowned suppressions mask real issues. Verify advisories and component identities first, suppressing only reviewed cases.

### 23.6. "Low CVSS isn't worth caring about"

False. Exposure and active exploitation shift risk priority; a medium-CVSS flaw with a live exploit on a public endpoint may require urgent remediation.

### 23.7. "If SCA reports a finding, it's definitely exploitable"

False. SCA typically matches package/version metadata without deep reachability analysis. Check the vulnerable function, deployment context, and vendor advisory—while never dismissing something as "unreachable" without evidence.

### 23.8. "Without an API key, the scanner command will always pass"

False. The NVD API enforces rate limits and may fail or crawl. Monitor scanner health and credential handling.

### 23.9. "Scanning `runtimeClasspath` fully protects CI"

Insufficient. Annotation processors, build plugins, toolchain downloads, custom scripts, and CI actions execute at build time and require their own supply-chain controls.

### 23.10. "One PR scan guarantees the release stays safe forever"

False. Advisories are published after release. Periodically re-scan SBOMs/released artifact inventories and triage new findings.

## 24. Self-check exercises and answers

**Q1.** A project declares `implementation("com.example:client:1.0")`, which pulls a transitive `codec`. Is reading `build.gradle.kts` enough to tell which `codec` version was selected?

**Answer:** No. Inspect `runtimeClasspath` and `dependencyInsight`, because Gradle resolution may pick a version different from a declared request.

**Q2.** In OWASP Dependency-Check, which command scans a project via the plugin?

**Answer:**

~~~bash
./gradlew dependencyCheckAnalyze --console=plain
~~~

**Q3.** Why is `failBuildOnCVSS` default 11 inadequate as a quality gate?

**Answer:** Standard CVSS scores do not exceed 10; a threshold of 11 never fails a build on a CVE, so an intentional threshold must be set.

**Q4.** How do `failBuildOnCVSS` and `failOnError` differ?

**Answer:** `failBuildOnCVSS` governs **vulnerability findings**; `failOnError` governs **scanner execution or data analysis errors**. Never confuse "scan failed to run" with "clean scan".

**Q5.** Does `./gradlew check` automatically run Dependency-Check merely by applying the plugin?

**Answer:** Do not assume so. Wire `check.dependsOn(dependencyCheckAnalyze)` explicitly and verify the task graph.

**Q6.** Can OSV-Scanner v2 read Gradle lockfiles?

**Answer:** Yes, `gradle.lockfile` is among its supported manifests. However, the lockfile must capture all resolved configurations/selected versions; missing files or scopes limit coverage.

**Q7.** Does a CycloneDX SBOM check for CVEs on its own?

**Answer:** No. It documents components and relationships; separate SCA vulnerability matching is required.

**Q8.** Why does the Java `main` app in the lab lack fixed CVE stdout?

**Answer:** Java app output (`Xin chào, Gradle!`) is deterministic from code, whereas scanner reports depend on scan time, vulnerability feeds, scope, matching, and network state.

**Q9.** Should the NVD API key be committed inside `build.gradle.kts`?

**Answer:** No. Supply `NVD_API_KEY` via a secret store/environment variable, keep it out of logs, and never expose it to untrusted PR jobs.

**Q10.** Does a matching artifact checksum prove zero CVEs?

**Answer:** No. Checksums verify byte integrity, not absence of security or logic defects.

**Q11.** If a release build passes `-x dependencyCheckAnalyze`, is the security gate still active?

**Answer:** No—that scan task is excluded from the graph. Verify CI commands and fresh reports.

**Q12.** When a scanner reports a CVE on a transitive dependency, what should you do first?

**Answer:** Verify component identity, version, and advisory; trace the dependency path; and apply tested remediation—never blindly exclude just to hide the finding.

**Q13.** A library has a CVE whose vulnerable function is unreachable in the app; is it immediately a false positive?

**Answer:** No. That is a risk/exploitability triage assessment requiring reachability evidence and policy acceptance; do not confuse it with mismatched CPE/package identification.

**Q14.** Can the OWASP plugin generate JSON reports?

**Answer:** Yes, when `format`/`formats` configures JSON in a supporting plugin version.

**Q15.** What are CISA KEV and EPSS used for?

**Answer:** They provide prioritization signals alongside CVSS, exposure, and dependency impact; they do not confirm code is patched.

**Q16.** Why can test dependencies still matter?

**Answer:** JUnit/testing libraries and processors execute in CI with a distinct attack surface from production; apply an intentional policy rather than ignoring them blindly.

**Q17.** A new CVE is disclosed after a release passed its scan; what is the fix?

**Answer:** Re-scan releases via archived SBOMs/dependency inventories on schedule, raise tickets/alerts, and remediate per SLAs.

**Q18.** What does `dependencyCheckPurge` do?

**Answer:** Deletes the scanner's local NVD data cache; it does not remove vulnerabilities from dependencies. Use only for cache/schema recovery per runbooks.

## 25. CI readiness checklist

1. Verify Gradle Wrapper/JDK compatibility with the scanner plugin version.
2. Pin plugin versions; avoid unreviewed dynamic/`latest` versions.
3. Read the exact project graph and selected scan configurations.
4. Ensure runtime dependencies, transitive modules, and packaged artifacts are covered.
5. Supply the NVD API key via secret store or use an approved mirror.
6. Monitor feed freshness, rate limits, scanner failures, and report timestamps.
7. Enable `failOnError=true` and configure `failBuildOnCVSS` or policy gates intentionally.
8. Wire the scan into `check` when `build` should enforce security; remember `--dry-run` checks only wiring.
9. Verify fresh reports list actual scanned components rather than silently accepting empty outputs.
10. Upload HTML/JSON/SARIF reports to properly permissioned storage.
11. Triage by advisory, affected ranges, selected versions, reachability, exposure, and EPSS/KEV.
12. Update BOM/platform/constraints or parent dependencies rather than merely hiding CVEs.
13. After remediation, run tests, `dependencyInsight`, re-scan, and regenerate SBOMs.
14. Govern suppressions as security exceptions with owner, expiry, approval, and justification.
15. Protect scanner/plugin/CI credentials from untrusted code.
16. Re-scan released inventories after feed updates or on a recurring schedule.
17. In multi-project builds, clarify per-project vs. aggregate boundaries.
18. For container images, add OS/JDK/image scanning.
19. Review scan evidence alongside dependency/lockfile changes in code review.
20. Never combine Checkstyle, passing tests, checksum verification, and CVE scans into a claim of "absolute security".

**Workflow summary:**

~~~text
Gradle resolves selected dependency graph
                    |
                    v
             SCA / SBOM scan
                    |
          +---------+---------+
          |                   |
          v                   v
       Findings           Scan error
          |                   |
          v                   v
   Confirm/triage       Fail or retry by policy
          |
          v
Upgrade / Replace / Mitigate / Approved exception
          |
          v
Test + dependencyInsight + re-scan
          |
          v
Release with recorded SBOM and ongoing monitoring
~~~

## 26. Official documentation and references

1. Gradle — Viewing and Debugging Dependencies: https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html
2. Gradle — Dependency Constraints: https://docs.gradle.org/current/userguide/dependency_constraints.html
3. Gradle — Dependency Locking: https://docs.gradle.org/current/userguide/dependency_locking.html
4. Gradle — Verifying Dependencies: https://docs.gradle.org/current/userguide/dependency_verification.html
5. Gradle Plugin Portal — OWASP Dependency-Check: https://plugins.gradle.org/plugin/org.owasp.dependencycheck
6. OWASP Dependency-Check Gradle Plugin — Usage: https://dependency-check.github.io/DependencyCheck/dependency-check-gradle/
7. OWASP Dependency-Check Gradle Plugin — Configuration: https://dependency-check.github.io/DependencyCheck/dependency-check-gradle/configuration.html
8. OWASP Dependency-Check — Project Overview: https://owasp.org/projects/Dependency-Check/
9. OWASP Dependency-Check Gradle — Source/compatibility: https://github.com/dependency-check/dependency-check-gradle
10. NVD API documentation and API key request: https://nvd.nist.gov/developers/vulnerabilities
11. OSV-Scanner v2 — Documentation: https://google.github.io/osv-scanner/
12. OSV-Scanner — Supported Artifacts and Manifests: https://google.github.io/osv-scanner/supported-languages-and-lockfiles/
13. OSV-Scanner — Source Scanning: https://google.github.io/osv-scanner/scan-source/
14. CycloneDX Gradle plugin — Source and tasks: https://github.com/CycloneDX/cyclonedx-gradle-plugin
15. Gradle Plugin Portal — CycloneDX: https://plugins.gradle.org/plugin/org.cyclonedx.bom
16. OWASP Dependency-Track — Project: https://dependencytrack.org/
17. CISA Known Exploited Vulnerabilities Catalog: https://www.cisa.gov/known-exploited-vulnerabilities-catalog
18. FIRST CVSS: https://www.first.org/cvss/
19. FIRST EPSS: https://www.first.org/epss/
20. Open Source Vulnerabilities schema/API: https://osv.dev/

**Note on time and versions:** Plugin Portal and vulnerability feeds change continuously. Versions cited here keep the lab consistent with documentation as of 2026-11-09 and do not mandate those exact versions for all projects. When running on real repositories, verify the plugin support matrix, Gradle Wrapper version, JDK, report paths, and API/CLI options for your pinned versions; never invent CVE numbers or declare a "clean scan" from static examples in this lesson.