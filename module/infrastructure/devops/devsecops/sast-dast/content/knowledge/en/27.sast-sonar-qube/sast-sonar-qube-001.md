# Project and Scanner Setup for Java Code and Build Systems

## 1. The problem: bringing SonarQube into the Java build process reliably

**SonarQube** provides a source code quality and security analysis platform with **quality profiles, issues, security hotspots, quality gates**, and per-project reporting. For **Java/Spring** applications, effective SonarQube deployment does not stop at creating a project in the UI and running a scan command. The scanner must analyze **the right commit, the right build configuration, the right Java modules, with appropriate bytecode and dependency context**, while results must be properly understood and governed.

For example, a repository has `orders-api` and `billing-api` running Maven. CI only compiles `orders-api` but the scanner is configured to scan both modules; or the scanner runs on Java source without `target/classes`. The dashboard may still emit some findings, but **one cannot infer that every module and security flow has been fully analyzed**. Conversely, a successful build does not prove SonarQube uploaded the report to the right project or that the quality gate passed.

Within the **SAST with SonarQube** chapter of the **DEVSECOPS_SAST_DAST** module, this lesson guides **project, scanner, and build-system setup for Java**; while also distinguishing SonarQube's static analysis capabilities from tools such as **Semgrep, CodeQL**, and dynamic testing **OWASP ZAP**. Labs use repositories and synthetic data; production accounts or unauthorized scanning of out-of-scope systems are not required.

**Definition of success:** the right version of source is built/tested, the scanner runs successfully with a reliable classpath, the server processes the analysis, the quality gate returns a substantiated result, findings are triaged, and CI retains sufficient evidence to verify or fix defects.

## 2. Learning objectives

After this lesson, learners can:

1. Distinguish **SonarQube Server**, scanner, Java analyzer, build tool, analysis database, and quality gate.
2. Create or bind a Java project, use a stable **project key**, and configure permissions and tokens according to least privilege.
3. Select and configure **SonarScanner for Maven**, **SonarScanner for Gradle**, or **SonarScanner CLI** appropriately.
4. Explain why the Java analyzer needs **compiled bytecode and a suitable classpath**, especially with multiple source files.
5. Generate and import **JUnit test execution** and **JaCoCo XML coverage** reports by distinguishing tests, coverage, and SAST findings.
6. Manage **multi-module**, generated code, exclusions, quality profiles, and new-code gates.
7. Integrate the scanner into CI/CD safely, distinguishing **scanner success**, **server analysis completion**, and **quality gate status**.
8. Troubleshoot common errors: authentication, TLS, Java/JDK mismatch, wrong project key, missing binaries, 0% coverage, red gate, and stale report.
9. Triage **vulnerabilities** and **security hotspots** without treating every issue as a proven exploitable vulnerability.
10. Know when to supplement with Semgrep/CodeQL and ZAP/API tests to verify risk paths SonarQube has not confirmed.

## 3. Where does SonarQube sit in the DevSecOps chain?

SonarQube does not replace the Java compiler, Maven/Gradle, or runtime DAST. Each component performs one job:

| Component | Input | Output/function | Does not prove by itself |
|---|---|---|---|
| **Git/SCM** | Repository and commit | Deterministic source tree | That source built/deployed safely |
| **Maven/Gradle** | Source, dependencies, build config | Class files, test artifacts, JAR, reports | Presence or absence of vulnerabilities |
| **SonarScanner** | Code/build metadata, token, server URL | Packages analysis data and sends to server | That quality gate PASSED right as the job ran |
| **SonarQube Java analyzer** | Java source, bytecode, classpath/model | Code-quality/security findings per rules | That every data flow has been modeled |
| **SonarQube Server** | Analysis report, profiles/gates | Issues, measures, dashboard, gate status | That new code is properly deployed at runtime |
| **CI/CD policy** | Build/analysis/gate/evidence | Blocks or allows stage | Security if scan was skipped or lacked scope |
| **OWASP ZAP/API tests** | Running staging application | HTTP/browser/authorization behavior | Coverage of all Java code or all roles |

### 3.1. Server and scanner are two different roles

**Server** stores settings, permissions, quality profiles, history, and processed results. **Scanner** typically runs on a CI runner or developer machine, reads project configuration, and prepares and sends analysis results to the server. Installing the server **does not automatically scan** every repository; the scanner must be triggered on each source revision or appropriate integration.

### 3.2. Distinguish products and versions

Content focuses on **SonarQube Server / self-managed installations**, without assuming every operation matches **SonarQube Cloud**. Branch/PR analysis capabilities, build integration, authentication, JDK requirements, and default rules may vary by **version, edition, licensing, and organizational configuration**. Examples below use stable concepts; before deployment, check the **documentation for the exact server/scanner version** in use.

## 4. Architecture diagram of a Java analysis run

```mermaid
flowchart TD
    A["Git commit + build lockfiles"] --> B["Maven / Gradle build"]
    B --> C["Java source + compiled classes + dependencies"]
    B --> D["JUnit tests + JaCoCo XML report"]
    C --> E["SonarScanner in CI"]
    D --> E
    F["Project key / token / scanner config"] --> E
    G["SonarQube Server: quality profile, quality gate"] --> H["Compute Engine processes report"]
    E -->|Upload analysis report| H
    H --> I["Issues, measures, security hotspots"]
    I --> J["Quality gate decision"]
    J --> K{"Meets CI/CD conditions?"}
    K -- "Yes" --> L["Build/deploy candidate per policy"]
    K -- "No/no evidence" --> M["FAIL / BLOCKED / REVIEW"]
```

**The server may process the report asynchronously** after the scanner uploads. Therefore **scanner exit code 0 only confirms one step completed**, not by default that the quality gate PASSED. The pipeline needs a substantiated way to retrieve the gate status for **the exact analysis/project/commit**.

## 5. Three verification layers before running the scanner command

| Layer | Mandatory question | If missing |
|---|---|---|
| **Identity** | Which source commit, project key, branch/PR context, and server URL? | May upload to the wrong project or wrong commit |
| **Build coverage** | Are Java files compiled and classpaths generated for all required modules? | Analysis lacks semantics, misses vulnerabilities, or produces noise |
| **Security operations** | Does the token have proper permissions, is TLS secure, and which quality gate is active? | Scanner fails or uploads to server without enabling release decisions |

Do not fix issues by disabling a verification layer. For example, when the scanner reports Java binaries cannot be found, the right fix is to **build the module and declare the right binaries**; do not exclude all Java source from the scan to make the pipeline green.

## 6. Requirements and safe lab environment

An illustrative learning environment:

| Component | What to prepare |
|---|---|
| **SonarQube Server** | A valid team-managed instance; HTTPS URL and access permissions |
| **Project key** | `lab:orders-api` or a key matching instance conventions |
| **Scan credentials** | Token authorized to execute analysis on the project, provisioned via secret store |
| **Java/JDK** | JDK compatible with the **application build** and requirements of that scanner/server version |
| **Build** | Reviewed Maven Wrapper or Gradle Wrapper, complete lock/config |
| **Test** | JUnit 5 or active framework, synthetic data/test doubles |
| **Coverage** | JaCoCo or equivalent plugin outputting **XML** when needed |
| **Runner** | CPU/RAM capacity, network reachability to server, no token exposure in logs |
| **SCM** | Full commit SHA and accurate checkout/branch policy |

**Do not store admin passwords, SONAR_TOKEN, or private certificate keys in the repository**. If the instance sits behind a reverse proxy, check DNS, certificate chain, trusted CA, and proxy config per policy; do not disable TLS verification as a quick workaround.

### 6.1. Separate lab data from real information

SQL Injection or BOLA examples in this lesson only use **illustrative code** and synthetic markers. Do not deploy intentionally insecure endpoints onto public networks, and do not use customer data to measure coverage or reproduce vulnerabilities.

## 7. Java repository structure used throughout

Suppose a Maven or Gradle repo contains:

```text
orders-api/
  src/
    main/
      java/com/example/orders/
        OrderController.java
        OrderService.java
        OrderRepository.java
    test/
      java/com/example/orders/
        OrderServiceTest.java
  pom.xml                  # if using Maven
  # build.gradle.kts        # if using Gradle, do not use simultaneously as two primary builds
  # settings.gradle.kts
  .gitignore

CI environment:
  SONAR_HOST_URL=https://sonarqube.example.test
  SONAR_TOKEN=<secret from CI vault>
  SOURCE_SHA=<full git commit SHA>
```

**This is a diagram, not files created by the lesson.** To avoid confusion, choose **one primary build system** for practical examples. Maven and Gradle have their own integrated scanners; there is no need to maintain three scanning methods on one project without reason.

### 7.1. Why start with a small repository?

A Java/Spring sample with controller, service, repository, and tests suffices to observe source/bytecode/coverage. Once stable, expand to multi-module monorepos, mixed Java/TypeScript stacks, policy gates, and PR analysis. This approach helps separate **scanner configuration errors** from **dependency/build errors**.

## 8. Setting up a project on SonarQube Server

General steps, **menu names may vary by edition/version**:

1. Log in to SonarQube Server with an account granted project creation permissions or ask the admin/platform team to provision a project.
2. Go to the Projects area and select **create project** / import from ALM (GitHub/GitLab/Azure DevOps...) if the organization has integration.
3. Assign a **stable project key** and readable display name, e.g., `lab:orders-api` and `Orders API — Lab`.
4. Choose visibility/public-private matching data classification; do not unintentionally make a project with sensitive source snippets public.
5. Verify the Java **Quality Profile** and **Quality Gate** being applied, owner, and new-code policy.
6. Grant **Execute Analysis** permission to the appropriate scanner identity/CI group.
7. Create or use an analysis-scoped token with least privilege, stored in the CI secret manager.
8. Record the project key, server URL, and required scanner version for runner setup.

### 8.1. Project key differs from display name

| Field | Example | Used to |
|---|---|---|
| `sonar.projectKey` | `lab:orders-api` | Identify the project in analysis |
| `sonar.projectName` | `Orders API — Lab` | Display label, depending on scanner input method |
| `sonar.host.url` | `https://sonarqube.example.test` | Target server to send report |
| `sonar.token` | Secret, **do not record value** | Authenticate scanner |
| Branch/PR metadata | Per edition/integration capability | Analyze separate changes when supported |

**Do not change the project key per PR or build ID**: it creates separate projects, loses historical context, or makes results difficult to compare. When splitting services, design key rules around actual ownership and scope.

## 9. Tokens: grant only necessary permissions and do not leak

A design approach:

- Use a **project-analysis token** or service account token with appropriate permissions; avoid admin tokens unless needed.
- Manage tokens in **CI secrets** with restricted view/edit/rotate permissions.
- Avoid putting tokens into `pom.xml`, `build.gradle`, `sonar-project.properties`, or code.
- Never `echo`, dump environment, print full curl URL/query containing tokens, or save into build artifacts.
- Verify permissions with a **controlled** test job; do not widen global permissions on encountering 403.
- Have a revoke/rotate procedure and runner updates; logs must redact secrets.
- For pull requests from untrusted sources, restrict secret injection and do not run attacker-controlled code with production credentials.

### 9.1. Distinguishing error codes

| Symptom | Possible cause | Check |
|---|---|---|
| `401 Unauthorized` | Wrong/expired/unsent token | Secret scope and how scanner receives token |
| `403 Forbidden` | Account/token lacks analysis permission | Execute Analysis/project permission |
| `404/project not found` | Wrong server/project key or lacks browse permission | Host URL, project key, provisioning |
| TLS handshake error | CA/truststore, proxy, certificate | Runner machine trust chain, do not disable TLS |
| Network timeout | DNS, proxy, firewall, server load | Connectivity to exact endpoint from runner |

Do not expose tokens to debug. When detailed logs are needed, inspect for sensitive information before saving/sharing.

## 10. Choosing a scanner: Maven, Gradle, or CLI?

| Option | Best suited for | Benefits | Configuration risks |
|---|---|---|---|
| **SonarScanner for Maven** | Maven `pom.xml` projects | Leverages Maven's modules/dependencies/build paths model | Not building beforehand, analyzing wrong reactor/profile |
| **SonarScanner for Gradle** | Gradle Groovy/Kotlin DSL projects | Leverages source sets, Java/Kotlin metadata, and Gradle tasks | Mistaken task dependencies, build/tests not run |
| **SonarScanner CLI** | Workflows without direct integration or custom layouts | Independent configuration, usable across many stacks | Must manually declare `sonar.sources`, Java binaries/libs, tests, and coverage paths |

**Prefer the Maven scanner for Maven, Gradle scanner for Gradle.** Use CLI when genuinely required or to learn how the scanner maps binaries/source. Do not run Maven scanner and CLI back-to-back to upload two analysis reports for the same project/commit without intent — the later report can confuse the dashboard.

### 10.1. Scanner selection diagram by build system

```mermaid
flowchart TD
    A["Java repo needs SonarQube analysis"] --> B{"Actual build system?"}
    B -- "Maven reactor" --> C["SonarScanner for Maven"]
    B -- "Gradle multi-project" --> D["SonarScanner for Gradle"]
    B -- "Custom or no build integration" --> E["SonarScanner CLI"]
    C --> F["Run Maven build/test/JaCoCo first"]
    D --> G["Run Gradle compile/test/JaCoCo first"]
    E --> H["Declare Java source/binaries/libs/tests/XML accurately"]
    F --> I["Pin version + scan identity + quality gate"]
    G --> I
    H --> I
    I --> J["Verify server processes right project/commit"]
```

The CLI path carries the highest manual declaration responsibility. Regardless of branch chosen, **Java bytecode and coverage must come from the right source/build**; the server also needs to recognize the exact project key and quality gate.

### 10.2. Pin versions instead of using unbounded "latest"

SonarScanner, Maven/Gradle plugins, SonarQube Server, and the Java analyzer have their own compatibility requirements. Use an **organization-verified version**, pin the release/plugin version, record a manifest, and upgrade on schedule. Commands below use placeholder `<PINNED_VERSION>` — **replace with an approved version** per server documentation before running.

## 11. Maven: the right build lifecycle before analysis

With Maven, the typical workflow:

```text
Git checkout exact SHA
  → resolve dependencies / compile
  → run tests (Surefire/Failsafe if configured)
  → JaCoCo XML report (if applying coverage)
  → SonarScanner for Maven
  → server processing
  → quality gate evaluation
```

If `test` or `verify` is skipped, **test execution and coverage may not exist**. If `target/classes` is missing or stale, Java semantic analysis may also be insufficient. For Spring applications using annotation processing or generated sources, the build lifecycle is even more critical.

### 11.1. POM: primary project and Java configuration

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.lab</groupId>
  <artifactId>orders-api</artifactId>
  <version>1.0.0-SNAPSHOT</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <sonar.projectKey>lab:orders-api</sonar.projectKey>
  </properties>
</project>
```

This is a **structurally illustrative POM**, lacking dependencies required for a real Spring application/build; do not copy over an existing POM. `maven.compiler.release=17` is only an **example Java target selection**, not a default requirement for every SonarQube Server or project.

## 12. Maven: running the scanner with a pinned plugin version

One practical way to separate build and scan, given a Maven Wrapper/project and server:

```bash
# 1. Build and run tests using the reviewed wrapper.
./mvnw -B clean verify

# 2. Run the Maven scanner plugin with an appropriate pinned version.
# Replace <PINNED_VERSION> before running.
./mvnw -B \
  org.sonarsource.scanner.maven:sonar-maven-plugin:<PINNED_VERSION>:sonar \
  -Dsonar.host.url="$SONAR_HOST_URL" \
  -Dsonar.projectKey="lab:orders-api"
```

For CI runners using Windows PowerShell, environment variable syntax differs (`$env:SONAR_HOST_URL`), and the Maven Wrapper may be `mvnw.cmd`. Bash-style commands above apply to **runners with a Bash-compatible shell**.

**Do not embed literal tokens in commands/CI configs.** For scanner versions supporting `SONAR_TOKEN`, inject this variable securely from secrets into the process environment. If the version in use requires another passing mechanism, use the **officially supported secret-handling of the scanner/CI**, do not copy tokens into source. Do not assume every CLI/Maven/Gradle version receives tokens the same way; test the exact pinned version.

### 12.1. Why use the full goal?

The goal `sonar:sonar` can often be invoked via plugin prefix when Maven resolves the right plugin, but across repositories/CI configs with varying setups, specifying full plugin coordinates with a **pinned version** reduces plugin version drift risk. Sample commands must be adapted to the actual Maven Wrapper and toolchain.

## 13. Maven multi-module: reactor and build scope

Suppose a repository:

```text
backend/
  pom.xml                    # parent / aggregator
  orders-api/
    pom.xml
    src/main/java/...
  billing-api/
    pom.xml
    src/main/java/...
  shared-domain/
    pom.xml
    src/main/java/...
```

Parent POM has:

```xml
<project>
  <!-- Other standard POM fields omitted for illustration. -->
  <modules>
    <module>shared-domain</module>
    <module>orders-api</module>
    <module>billing-api</module>
  </modules>
</project>
```

**Note:** The XML above is a fragment, not a standalone runnable POM.

### 13.1. Analyzing at the aggregator root

When scanning the entire reactor, typically run the build and Maven scanner **at the parent root** in a supported configuration so the scanner receives module information. Do not run only inside `orders-api` and claim all of `backend` was analyzed. With `-pl`/`-am` or Maven profiles, modules may be included/excluded; report coverage according to the actual reactor build.

```bash
# Reactor example requires Maven Wrapper and full build dependencies.
cd backend
./mvnw -B clean verify
./mvnw -B \
  org.sonarsource.scanner.maven:sonar-maven-plugin:<PINNED_VERSION>:sonar \
  -Dsonar.host.url="$SONAR_HOST_URL"
```

If using `-pl orders-api -am`, explicitly record the **built project graph** and which projects were analyzed. Do not self-report `billing-api=assessed` if that module did not appear in the run.

### 13.2. Module keys and visibility

With the Maven scanner, some properties may be inferred from Maven coordinates; depending on configuration, the top-level project key and module structure are determined by the plugin. To identify `lab:backend`, set it in the appropriate place on the parent project or pass it from CI. **Avoid assigning independent identical project keys to each module and scanning the same root** if policy wants one SonarQube project for the whole reactor.

## 14. Gradle: configuring the scanner as a build plugin

With Gradle, the SonarScanner for Gradle plugin can be used. The **Kotlin DSL** sample below is a fragment:

```kotlin
plugins {
    java
    jacoco
    id("org.sonarqube") version "<PINNED_GRADLE_SCANNER_VERSION>"
}

sonar {
    properties {
        property("sonar.projectKey", "lab:orders-api")
        property("sonar.host.url", providers.environmentVariable("SONAR_HOST_URL").orNull
            ?: "https://sonarqube.example.test")
    }
}
```

This is a **configuration example** to explain the keys; replace the version placeholder, check the **DSL/API of the pinned plugin**, and integrate into existing build scripts. Reading environment variables does not replace CI permission controls. **Do not write `sonar.token` as a literal token** into the script.

### 14.1. Conceptually equivalent Groovy DSL

```groovy
plugins {
    id 'java'
    id 'jacoco'
    id 'org.sonarqube' version '<PINNED_GRADLE_SCANNER_VERSION>'
}

sonar {
    properties {
        property 'sonar.projectKey', 'lab:orders-api'
        property 'sonar.host.url',
                 System.getenv('SONAR_HOST_URL') ?: 'https://sonarqube.example.test'
    }
}
```

These two fragments **must not be placed simultaneously** in one project. Choose the matching DSL for `build.gradle` or `build.gradle.kts` and ensure plugin compatibility with the Gradle/JDK in use.

## 15. Gradle: running compile, test, report, scan in the right order

Illustrative command for Linux/macOS runners:

```bash
# Use Gradle Wrapper and appropriate JDK.
./gradlew --no-daemon clean test jacocoTestReport sonar
```

**Important:** in some versions of SonarScanner for Gradle, the `sonar` task **does not automatically force compile/test/report tasks to run**. Do not assume calling `./gradlew sonar` alone compiled Java and produced JaCoCo XML. When building pipelines, run build/test/report explicitly or declare **task dependencies** verified via `dry-run` and real builds.

### 15.1. Task ordering and task dependencies are not the same

| Approach | Meaning |
|---|---|
| `./gradlew test sonar` | Requests both test and sonar in one invocation; plugin/task constraints still need verification |
| `./gradlew clean test jacocoTestReport sonar` | Provides a specific build/test/coverage path, but actual outputs must be checked |
| `sonar.mustRunAfter(test)` | Enforces order only when both tasks are present, **does not force test to run** |
| `sonar.dependsOn(test)` | Binds task dependency, though other report/compile tasks may still be required |

Depending on plugin version and build logic, the dependency graph may change. To verify, inspect task execution logs and actually check `build/classes`, test XML, and JaCoCo XML **before scan**; do not treat an `UP-TO-DATE` task as wrong if outputs are valid and match source.

## 16. Gradle multi-project: settings and source sets

Example:

```text
backend/
  settings.gradle.kts
  build.gradle.kts
  orders-api/build.gradle.kts
  billing-api/build.gradle.kts
  shared-domain/build.gradle.kts
```

```kotlin
// settings.gradle.kts fragment
rootProject.name = "backend"
include(":shared-domain", ":orders-api", ":billing-api")
```

The Gradle scanner is configured where appropriate for the **root/subproject hierarchy**; allprojects/subprojects config, task wiring, and keys may depend on plugin version. A root project without source whose subprojects contain Java needs the scanner to actually collect **module sources/binaries/coverage**; do not manually set `sonar.sources=src` at root and hide child modules.

### 16.1. Questions to answer after scanning

1. Does the root project point to the right SonarQube key?
2. Do `orders-api`, `billing-api`, and `shared-domain` all have source/bytecode picked up?
3. Did unit/integration tests run in each module?
4. Is each module's coverage XML generated at the right path?
5. Was any module excluded, skipped, failed, or Java-version incompatible?

If only one service was assessed, record **limited assessment coverage**; do not assume the result represents the entire monorepo.

## 17. SonarScanner CLI: when manual layout declaration is needed

In special cases where Maven/Gradle plugins are not used, **SonarScanner CLI** and `sonar-project.properties` can be used. In return, you must understand how paths/classpath map.

```properties
# Example for a simple Maven Java module after building.
sonar.projectKey=lab:orders-api
sonar.projectName=Orders API - Lab
sonar.sources=src/main/java
sonar.tests=src/test/java
sonar.java.binaries=target/classes
sonar.java.test.binaries=target/test-classes
sonar.sourceEncoding=UTF-8
sonar.host.url=https://sonarqube.example.test
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
```

**Do not put tokens into the properties file.** The `target/...` paths are **Maven defaults in the example layout**, not accurate for every reactor or Gradle. If the application uses dependencies from external JARs or custom source sets, appropriate **classpath/library metadata** may be needed; Maven/Gradle integration usually requires less manual configuration.

### 17.1. Illustrative CLI workflow

```bash
# Build first to produce target/classes and test/coverage reports.
./mvnw -B clean verify

# Requires SonarScanner CLI installed and version pinned.
# SONAR_TOKEN provided securely by CI if version supports it.
sonar-scanner \
  -Dsonar.host.url="$SONAR_HOST_URL" \
  -Dsonar.projectKey="lab:orders-api"
```

The `sonar-scanner` command may read `sonar-project.properties` from the working directory; if run from elsewhere, relative paths will be wrong. The CLI scanner does not build Java itself. **A completed scan missing Java bytecode does not have equivalent value to build-aware analysis.**

## 18. Java bytecode: why does `sonar.java.binaries` matter?

Many Java rules need **semantic/type information**, not just text source. Compiled `.class` files help the Java analyzer resolve symbols, overloads, inheritance, and modeled behavior. For projects with multiple Java files, the SonarQube Java analyzer typically requires binary classes from the same build.

| Layout | Common main binaries | Common test binaries |
|---|---|---|
| **Maven** | `target/classes` | `target/test-classes` |
| **Gradle Java plugin** | `build/classes/java/main` | `build/classes/java/test` |
| **Multi-module Maven** | `module-a/target/classes`, `module-b/target/classes` | Corresponding per module |
| **Multi-project Gradle** | `module-a/build/classes/java/main`, ... | Corresponding per subproject |

### 18.1. Common binary metadata mistakes

- Running the scanner before `compile`/`testClasses`.
- Pointing `sonar.java.binaries` to a nonexistent directory or stale one from an old commit.
- Using one binaries directory for all modules despite differing classpaths.
- Building with a JDK/target unsupported by the current analyzer version.
- Missing generated classes, annotation processors, or dependencies required for analysis.
- Copying an artifact JAR from another build while using new source.

**Fix:** build the exact source SHA, retain output classes for the scanner, and use a build-aware scanner when possible. Do not apply `sonar.java.binaries=.` as a generic trick to "get past the error" if it causes the analyzer to read wrong or incomplete bytecode.

## 19. Java libraries and classpath affect analysis quality

Java source calls Spring, JDBC, Jackson, validation, logging, ORM, and other libraries. The analyzer needs to know **types and API semantics** at the supported level. With CLI, some setups may need `sonar.java.libraries` to supply JARs; Maven/Gradle plugins usually extract build metadata better.

```properties
# CLI example only applies if classpath fits layout and already exists.
sonar.java.binaries=target/classes
sonar.java.libraries=target/dependency/*.jar
```

**Do not assume** Maven automatically copies all dependency JARs into `target/dependency`; that path only exists if the build has a step creating it. If missing, perform an appropriate dependency copy or prefer the Maven scanner. Adding wrong library versions can produce incorrect semantic results or lower confidence.

### 19.1. Difference between Java source version and scanner runtime JDK

Distinguish:

- **Application target level:** e.g., `--release 17`, affects compiled language level and bytecode.
- **JDK running Maven/Gradle:** must be compatible with wrapper/plugins and app build.
- **SonarScanner's Java runtime:** some versions have JRE provisioning mechanisms; requirements change by release.
- **Java analyzer/server support:** ability to analyze current Java source/bytecode targets.

Do not claim any single JDK "fits every SonarQube version". When upgrading SonarQube Server, scanner plugin, or JDK, test on a branch/test project with full build and analysis scope, and keep migration notes.

## 20. Compilation "succeeded" but analysis data is still wrong: provenance

Suppose:

```text
Commit c1 → build target/classes → scanner
Commit c2 → source files changed → scanner uses old target/classes from c1
```

The scanner may recognize some source at c2, but the semantic context **is not from the same build**. To reduce risk:

1. Checkout the **full commit SHA** specified by CI.
2. Use a clean build or cache keyed to the exact source/build graph.
3. Keep dependency lock/BOM and versioned JDK toolchain.
4. Run tests/coverage on the same build outputs.
5. Have the scanner use that worktree rather than ambiguously downloading artifacts from another run.
6. Record `sourceSha`, `buildRunId`, `scannerVersion`, `analysisId`, `projectKey`.

**Build provenance** is critical evidence to explain SAST findings. A SonarQube dashboard in its current state does not prove that code classes from a previous release were scanned with the right binaries.

## 21. Source code, tests, and generated files

In Java, `src/main/java` and `src/test/java` carry different meanings:

| Type | Analysis goal | Notes |
|---|---|---|
| **Production source** | Primary security/maintainability findings | Include all source modules, do not exclude to reduce noise |
| **Test source** | Test quality and test-specific rules per profile | Do not mix test code into production risk without clear reason |
| **Generated source** | May have lower manual review value but can contain runtime-affecting logic | Specific exclusion policy, inspect generator source |
| **Third-party vendored source** | May not be team-owned source | Separate SCA/dependency process, transparent scope |
| **Config/IaC** | Config rules if profile/analyzer supports them | Do not assume Java scanner scans every format |

For Maven/Gradle, the scanner can infer tests/source paths from the project model. **Do not carelessly override `sonar.sources`/`sonar.tests`** and lose multi-module information. With CLI, specify corresponding paths explicitly.

## 22. Exclusions: optimizing time must not drop critical areas

Example properties:

```properties
# Globs are illustrative; verify matching semantics of server/scanner.
sonar.exclusions=**/generated/**,**/vendor/**
sonar.test.inclusions=**/src/test/**
```

**Caution:**

- `sonar.exclusions` can make some production code disappear from SAST; govern it as a **policy/scope change**.
- Generated code may execute at runtime and handle sensitive data; do not exclude just because files are long.
- Test path classifications must be consistent so coverage/duplication/test metrics are not skewed.
- Do not exclude `src/main/java/**` to avoid issues; the scanner then no longer evaluates the app needing protection.
- With path patterns, inspect the **actual report of files/languages analyzed**, not just the properties file.

If modules depend on generated code, build generated sources/classes before analysis and record what was scanned.

## 23. JUnit integration: test execution reports differ from code coverage

SonarQube can display test and coverage information depending on scanner/format. Two distinct data types:

| Data | Produced by | Question answered |
|---|---|---|
| **Unit/integration test execution** | Maven Surefire/Failsafe, Gradle Test/JUnit | How many tests ran, pass/fail/skip, duration? |
| **Code coverage** | JaCoCo instrumentation + XML report | Which lines/branches were exercised by tests? |
| **SAST findings** | SonarQube rules/analyzers | Which quality/security policy violations does code show? |
| **DAST findings** | ZAP/API/browser tests | Which runtime application behaviors/configs warrant review? |

**95% coverage does not mean 95% secure.** A unit test that calls a method without asserting owner/tenant permissions still increases coverage. And 0% coverage is sometimes merely due to a missing/wrong JaCoCo report path, not untested code.

### 23.1. Set sensible test policies

Unit tests check pure logic; integration tests need stable DB/mock/environments; security regression tests check invariants such as parameter binding, rejecting cross-tenant access, and role/field policies. Do not run active vulnerability testing with side effects on production to obtain coverage.

## 24. JaCoCo XML: coverage data must be generated before scanner

Modern SonarQube Java coverage typically imports the **JaCoCo XML report** via property `sonar.coverage.jacoco.xmlReportPaths`. Do not confuse with binary `jacoco.exec` or HTML `index.html`.

| Build | Common XML if report configured | Differences |
|---|---|---|
| Maven JaCoCo default | `target/site/jacoco/jacoco.xml` | Must run `report` goal in appropriate phase |
| Gradle Java + JaCoCo | `build/reports/jacoco/test/jacocoTestReport.xml` | Need `xml.required` enabled and run `jacocoTestReport` |
| Maven multi-module | Per-module XML or aggregate report | May require explicit paths/aggregation |
| Gradle multi-project | Per-subproject XML | Do not point only to root path if reports live in children |

**The XML report must come from the same source/build revision** that the scanner scans. Do not import coverage XML from a prior commit to make the dashboard greener.

## 25. Maven + JaCoCo: example XML generation configuration

Plugin fragment in `pom.xml` (merge into real `<build><plugins>` section):

```xml
<plugin>
  <groupId>org.jacoco</groupId>
  <artifactId>jacoco-maven-plugin</artifactId>
  <version>REPLACE_WITH_PINNED_JACOCO_VERSION</version>
  <executions>
    <execution>
      <id>attach-jacoco-agent</id>
      <goals><goal>prepare-agent</goal></goals>
    </execution>
    <execution>
      <id>generate-coverage-xml</id>
      <phase>verify</phase>
      <goals><goal>report</goal></goals>
    </execution>
  </executions>
</plugin>
```

**Must replace version placeholder and verify real POM**. When running:

```bash
./mvnw -B clean verify
# Verify target/site/jacoco/jacoco.xml exists and contains data.
# Only then invoke Maven SonarScanner per section 12.
```

For projects with **Failsafe integration tests** or multiple test phases/agents, check **how JaCoCo execution data is merged**. If the build already customizes `argLine` or forking, configuring `prepare-agent` may require careful integration; do not copy the fragment above and assume coverage is accurate.

### 25.1. Aggregate coverage in multi-module

Maven can generate an **aggregate report** via appropriate plugin configuration when module coverage needs aggregation. Control XML paths and module mapping to avoid double-counting or pointing every module to the same report without verifying semantics. A dashboard summary must reflect actual measured source.

## 26. Gradle + JaCoCo: enable XML and run report

In `build.gradle.kts`, typical fragment:

```kotlin
plugins {
    java
    jacoco
}

tasks.test {
    useJUnitPlatform()
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}
```

This is a fragment for Gradle versions with compatible API; if the project lacks JUnit 5 dependencies or uses another test framework, configure tests accordingly. With the `org.sonarqube` Gradle plugin declared in the project, run:

```bash
./gradlew --no-daemon clean test jacocoTestReport sonar
```

**Verify the XML report actually exists and matches classes/source**, rather than trusting task success output alone. `sonar.coverage.jacoco.xmlReportPaths` may be inferred or require explicit setting depending on scanner version/layout; with multi-project, verify each module.

## 27. Why is coverage 0% even though tests ran?

This is the most common issue when first setting up SonarQube for Java:

| Symptom | Likely cause | Check in order |
|---|---|---|
| Tests PASS, 0% coverage | JaCoCo agent/report did not run | Do execution data and XML report exist? |
| XML exists, SonarQube shows 0% | `sonar.coverage.jacoco.xmlReportPaths` wrong | From which working directory is the path resolved? |
| Module A has coverage, B does not | Scanner or report only picks up one module | Where are B's source/compiled classes/test XML? |
| New methods marked uncovered | Tests did not execute that code path | Check assertions and test inventory |
| Coverage dropped after plugin upgrade | Schema/path/build profile changed | Pin version, compare XML files between two runs |
| XML from commit c1 but scanning c2 | Wrong artifact reuse/cache | Reconcile source SHA and build ID |
| Unusually high coverage | Exclusions, only test/generated code counted | Check denominator/coverage exclusions |

### 27.1. Do not fix by fabricating XML or excluding uncovered files

Coverage percentage is a **supporting test-quality measure**, not an independent security metric. When XML is missing, fix the **pipeline/report path**. When coverage is genuinely low, write tests with meaningful assertions. `sonar.coverage.exclusions` can be useful for code that policy says needs no measurement, but this changes the denominator; it must be reviewed and audited, not used to "pass the gate by dropping code".

### 27.2. Distinguish test pass from security regression pass

A unit test verifying `OrderService.search()` returns three records may achieve high coverage yet **not check SQL injection or tenant authorization**. In DevSecOps, tests should include positive/negative assertions on **parameter binding, output encoding, role/field policy, and data state**. Those tests complement SonarQube rather than implying SonarQube generates security certification by itself.

## 28. Quality Profile: the analysis rule set applied to Java

**Quality Profile** determines the set of rules enabled for a language and project per server configuration. In SonarQube, rules can relate to **reliability, maintainability, and security**. Category/type names, priority levels, and UI presentation have changed across versions/editions; inspect how the organization's instance defines quality profiles.

| Question | How to verify |
|---|---|
| Which Java profile is applied to the project? | Project settings or Quality Profiles page on server |
| Does the profile inherit from a standard profile? | Check inheritance/activation relationship and owner |
| Are security rules enabled properly? | Active rules list, tags/CWE where available |
| Are any rules disabled or priority-customized? | Compare policy revision and change history |
| Are there custom rules or analyzer plugins? | Check rule inventory, version, and support |
| When upgrading SonarQube, which rules changed? | Diff profiles/rules, run tests/review on same code |

**A profile with only code smells and lacking security rules the organization needs** yields a clean quality dashboard without answering SAST goals. Conversely, a profile with many security rules does not guarantee sufficient **source-to-sink modeling** for business frameworks.

### 28.1. Do not treat the default profile as final policy

The default profile helps get started quickly, but the organization must assess **Java stack, threat model, data sensitivity, and false-positive rate**. Enabled/disabled rules must have an owner, rationale, tests, and review. Do not disable every rule with alerts just because no one has triaged them yet.

## 29. Quality Gate: rules to allow or block progression

**Quality Gate** is a set of conditions applied to measures/ratings provided by the instance. A gate can use conditions related to **new code**, quality, coverage, duplications, and version-specific security indicators. Default gates, metric names, and customization capabilities **are not fixed across all editions/versions**.

| Component | Meaning |
|---|---|
| **Quality Profile** | **Which rules** the scanner uses to analyze code |
| **Quality Gate** | What the **conditions to accept results** are |
| **Issue severity / classification** | How the scanner rates a finding's level per rule |
| **Security Hotspot review** | Sensitive locations requiring human safety assessment |
| **CI stage policy** | How the pipeline handles gate PASS/FAIL/unknown |
| **Business risk decision** | What impact a vulnerability has, who accepts residual risk |

**Do not confuse:** a high-severity issue is not proven to have been exploited; a passed quality gate does not mean all vulnerabilities have been found. A gate is useful when **applied to the right project/commit/build**, approved rules/configs are used, and no scan area silently failed.

### 29.1. Diagram distinguishing scan errors from real quality gate

```mermaid
flowchart TD
    A["Maven/Gradle Java build + tests"] --> B{"Compiled classes and reports valid?"}
    B -- "No" --> X["BLOCKED: fix build/coverage"]
    B -- "Yes" --> C["SonarScanner analyzes/uploads"]
    C --> D{"Scanner succeeded, right project/SHA?"}
    D -- "No" --> X
    D -- "Yes" --> E["Server Compute Engine processes analysis"]
    E --> F{"Analysis task completed?"}
    F -- "Not yet/timeout" --> Y["BLOCKED / RETRY per policy"]
    F -- "Yes" --> G{"Quality Gate of exact analysis?"}
    G -- "FAIL" --> H["FAIL: review failed conditions"]
    G -- "PASS" --> I["PASS for verified SAST stage"]
    I --> J["Further evaluate release policy / ZAP / API tests"]
```

The diagram shows **three separate completion layers**: build artifacts, scanner/report, and server-side gate outcome. A job merely printing "analysis successful" does not guarantee release security policy is met.

### 29.2. Thresholds must reflect meaningful measurements

A policy may require **no unhandled new high-severity issues**, appropriate Security Hotspot review levels, and new-code coverage per team standards. Do not block every change in a legacy repository simply because total history carries debt, yet do not accept an old Critical vulnerability in production merely because it falls outside "new code".

## 30. Security Hotspot differs from a verified vulnerability

A **Security Hotspot** in SonarQube is a security-sensitive code snippet **requiring contextual review**. It **does not always mean a vulnerability exists**. For example:

- Code handling cryptography or random number generation; purpose and threat model must be determined.
- Configuration handling requests, security headers, or input parsing; guards must be inspected.
- Spawning processes, opening HTTP connections, or files; may be fine if destination/arguments are server-controlled.

| Triage category | How to understand |
|---|---|
| **Hotspot to review** | Insufficient evidence to decide safety |
| **Reviewed as safe** | Proven purpose/guards are appropriate **within specific scope** |
| **Needs remediation** | Review identified risk requiring code/config change |
| **Vulnerability issue** | Analyzer reports a security violation per rule; conditions/impact still need verification |
| **False positive** | False alert per actual code/context, backed by evidence |

Review wording/statuses shown in UI may differ by version. What matters is **storing evidence and owner**, not flipping every hotspot to "safe" just to meet a review rate.

### 30.1. How to ask questions when reviewing a hotspot

1. What business function does this API/feature serve?
2. Which values are controlled by users or external systems?
3. Are **effective** validation, allowlist, or security policies in place?
4. Is the code reachable in production? Which feature flags/configs apply?
5. Are there regression tests for negative cases or security invariants?
6. Is a root fix needed, an added guard, or only documenting why it is safe?

A hotspot on outbound URLs from a service **must not be treated as a verified SSRF** without analyzing the URL source and egress policy. A hotspot marked "reviewed" does not prove the entire repository is free of SSRF.

## 31. Java/Spring example: from SQL Injection finding to root-cause fix

Intentionally insecure lab code:

```java
@RestController
class OrderController {
    private final OrderRepository repository;

    @GetMapping("/api/orders/search")
    List<OrderDto> search(@RequestParam String reference) {
        return repository.findByReference(reference);
    }
}

class OrderRepository {
    private final Connection connection;

    List<OrderDto> findByReference(String reference) throws SQLException {
        String sql =
            "SELECT id, total FROM orders WHERE reference = '" +
            reference + "'";
        try (Statement stmt = connection.createStatement();
             ResultSet rs = stmt.executeQuery(sql)) {
            return mapRows(rs);
        }
    }
}
```

**Do not copy this sample into production.** Depending on Java analyzer version and rule/profile, SonarQube **may report a finding related to unsafe SQL construction** or may not; the lesson does not assume a specific rule will definitely match. If alerted, the reviewer should correlate HTTP source, string concatenation, SQL sink, authentication, route reachability, and DB permissions.

### 31.1. Fix using parameter binding

```java
String sql = "SELECT id, reference FROM orders WHERE reference = ?";
try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setString(1, reference);
    try (ResultSet rs = stmt.executeQuery()) {
        return mapRows(rs);
    }
}
```

The `reference` parameter still reaches the database, but now as a **data value**, not becoming SQL structure. If dynamic column/sort names exist, use a **server-side allowlist for identifiers**; `?` cannot bind column names. Additionally, enforce **owner/tenant authorization**: fixing SQLi does not automatically solve BOLA.

### 31.2. Verify the fix on the right build

1. Record issue ID, rule, and source SHA of the finding before the fix.
2. Replace implementation, add unit/integration tests using synthetic references.
3. Verify positive behavior and negative cases on a safe dataset.
4. Build and Sonar scan the exact fix commit; validate scanner status/ruleset/coverage.
5. If runtime DAST exists, deploy the exact image digest from the fix commit to staging.
6. Only mark fixed when the root cause has changed and required verification conditions PASS.

**An alert disappearing** after code changes is insufficient if the module was excluded, Java binaries were missing, or the profile changed. Inspect issue history alongside evidence.

## 32. Reading findings in SonarQube: from issue to fix ownership

An issue should be reviewed following a workflow:

| Step | What to read | Outcome |
|---:|---|---|
| 1 | Project key, commit/branch context, analysis time | Is this the right code under evaluation? |
| 2 | Rule, issue type/severity, file, and line | Which pattern was flagged, rule version? |
| 3 | Message, explanation, code snippet | Is the action/remediation clear? |
| 4 | Source–sink or call path if analyzer provides it | Which input reaches the sensitive API? |
| 5 | Guards, validation, sanitizer, auth context | Vulnerability or FP candidate? |
| 6 | Asset, actor, tenant, and business impact | Appropriate priority and deadline |
| 7 | Assignee, disposition, remediation PR | Responsible owner and plan |
| 8 | Test/report evidence after fix | Verified on the exact revision? |

Not every SonarQube issue includes a **dataflow trace** like a CodeQL path result. Distinguish **a rule labeling code** from **actual path evidence supplied by the tool**. If an issue requires complex interprocedural analysis, consider **CodeQL** or manual review; if runtime behavior is needed, supplement with ZAP/API tests.

## 33. Triage statuses and decisions: not just "Resolved"

A team should maintain a triage handbook:

| Illustrative internal status | When to use |
|---|---|
| `NEW/UNTRIAGED` | Issue newly detected, source/context not yet checked |
| `NEEDS_REVIEW` | Insufficient evidence on source/sink/guard or risk |
| `CONFIRMED` | Weakness verified against invariant within scope |
| `FALSE_POSITIVE` | Evidence shows rule does not apply to actual path/context |
| `ACCEPTED_RISK` | Real issue, but risk owner approved with scope/expiry |
| `MITIGATED` | Compensating control exists, root cause unfixed |
| `FIXED_CANDIDATE` | Code changed, needs scan/test on exact candidate |
| `FIXED_VERIFIED` | Fix and security regression confirmed |
| `NOT_ASSESSED` | Module/path was not scanned in this run |

**Status names here are an operational learning taxonomy**, not claiming the SonarQube UI has those exact statuses. Mapping to the instance's issue workflow and ticketing system must be defined. Specifically, **FALSE_POSITIVE** differs from **ACCEPTED_RISK**: a false alert under the model differs from accepting a real risk with an expiration date.

### 33.1. Guard against automatic suppression

Do not add `// NOSONAR` or disable a security rule just because CI is red before triaging. A proper suppression must:

- Have a **reason tied to code and threat model**.
- Be reviewed by an authorized person.
- Have a narrow file/issue/condition scope.
- Have an expiration or review trigger when code/config changes.
- Not silently hide new occurrences with the same root cause.

A suppression that silences the scanner **is not a fix**; reports must preserve audit trails and residual risk where applicable.

## 34. New Code: managing technical debt without making PRs falsely green

SonarQube often lets organizations focus evaluation on **new code** to reduce legacy debt drag. However, the **new code definition** configured by server/project and version must be understood:

| Baseline method | Meaning | Risk to manage |
|---|---|---|
| Based on **reference branch** | Compares code/metrics with a reference branch per supported feature | Reference branch or analysis becomes stale |
| Based on **previous version** | Evaluates changes since declared version | Version markers misaligned with lifecycle |
| Based on **time period** | Focuses on changes within a window | Time window may not align with releases |
| Org-approved baseline | Formalizes tracking of known debt | Needs baseline owner and long-term review |

New-code definition options depend on server/edition/version. Do not fabricate that every instance supports all options or PR analysis identically.

### 34.1. New Code does not mean "scan only a few lines"

The scanner may still analyze a broad scope per rules/analyzer; **quality gate conditions** can focus on metrics over new code. Do not interpret a new-code gate as "old files are unscanned" or "old Critical vulnerabilities need no fixing". An old bug can be **made reachable by new code** from a public API; review is needed even if the finding fingerprint does not change.

## 35. Quality Gate in CI: separate three status types

| Step | What is known | What is not yet guaranteed |
|---|---|---|
| Maven/Gradle `verify/test` succeeds | Build/tests under current setup completed | That scanner ran, or test coverage has security meaning |
| SonarScanner exit code 0 | Scanner/upload task completed per version | That server finished analysis and gate PASSED |
| SonarQube gate returns `OK/PASS` | Quality gate conditions applied to that analysis passed | That all vulnerabilities, API/tenant behaviors are safe |

**Must distinguish**:

- `BUILD_FAILED`: code/dependencies/tests or build config failed.
- `SCAN_FAILED/BLOCKED`: scanner failed to run, auth/TLS/report/coverage broken.
- `ANALYSIS_PENDING`: server not finished processing; do not treat "no FAIL yet" as PASS.
- `QUALITY_GATE_FAILED`: server processed and one or more gate conditions failed.
- `QUALITY_GATE_PASSED`: conditions evaluated as passing on **the exact analysis**.

### 35.1. Waiting for the gate option

Some SonarScanner versions support `sonar.qualitygate.wait=true` (and corresponding timeout) so the job waits for server completion and checks the gate. Example when a **pinned plugin supports it**:

```bash
./mvnw -B clean verify
./mvnw -B \
  org.sonarsource.scanner.maven:sonar-maven-plugin:<PINNED_VERSION>:sonar \
  -Dsonar.host.url="$SONAR_HOST_URL" \
  -Dsonar.qualitygate.wait=true
```

**Do not treat this as a magic flag across every edition/scanner version.** CI can use integrations/webhooks/APIs to check gate status by **analysis task ID** instead of manual polling, provided it reconciles the right project/commit/report. On timeout or indeterminate gate, policy must dictate **BLOCKED/REVIEW**, not automatic PASS.

## 36. Pull Request, branch, and main analysis

Project setup is not necessarily identical for:

| Context | Goal | Must verify |
|---|---|---|
| **Main/default branch** | Full codebase status and debt | Registered branch, historical gate, source SHA |
| **Feature branch** | Evaluate changes on branch | Does edition/version support branch analysis? |
| **Pull request** | Feedback on new code and developer workflow | ALM integration, PR metadata, base/head, scanner support |
| **Release candidate** | Gate on exact build artifact, staging behavior | Source/build provenance, quality gate, and runtime tests |

**Branch/PR analysis capabilities differ across SonarQube Server editions/versions.** Do not configure PR parameters such as `sonar.pullrequest.key`, `sonar.pullrequest.branch`, `sonar.pullrequest.base` assuming a community instance definitely supports them. If unavailable, choose an explicit **main-branch/pre-merge** policy or upgrade edition per organizational decision; do not pretend PR analysis ran.

### 36.1. Do not use a different source commit between build and scanner

In a PR pipeline, the scanner needs the exact source SHA **that was built**. If CI checks out a synthetic merge commit instead of PR head, records must make that explicit; **wrong merge-base/branch** can affect new-code comparisons. Do not conclude a new finding came from the PR when ruleset/profile just changed or the reference branch is outdated.

## 37. Sample CI/CD workflow for Maven

Platform-agnostic pseudocode:

```yaml
# Learning workflow contract, NOT immediately runnable CI provider YAML.
workflow: java-maven-sonarqube-security-gate
input:
  repository_revision: exact_full_commit_sha
  project_key: "lab:orders-api"
  scanner_plugin_revision: approved_and_pinned
  quality_profile: approved_server_side
stages:
  - name: checkout
    assert_source_sha: true
  - name: java_build
    command: "./mvnw -B clean verify"
    require_compiled_classes: true
    require_test_reports: true
    require_coverage_xml_if_policy_requires: true
  - name: static_analysis
    tool: SonarScannerForMaven
    require_valid_token_and_tls: true
    require_server_project_key_match: true
    require_all_mandatory_modules: true
    require_analysis_metadata: true
    on_error: BLOCKED
  - name: quality_gate
    require_server_completed_analysis: true
    require_exact_analysis_identity: true
    on_failed_conditions: FAIL
    on_unknown_or_timeout: BLOCKED
  - name: security_review
    inputs: [new_issues, security_hotspots, risk_register]
    outputs: [owner, disposition, evidence, due_date]
  - name: release_candidate
    require_approved_build: true
    output: [source_sha, immutable_image_digest]
  - name: runtime_security
    tools: [OWASP_ZAP, authenticated_api_tests]
    environment: isolated_staging
    require_matching_artifact_digest: true
  - name: audit
    outputs: [scanner_versions, report_refs, gate_decision, coverage]
```

**This is a design contract.** Real jobs, schema validation, secrets injection, policy evaluators, and appropriate permissions must be implemented; writing `on_error: BLOCKED` does not automatically make a CI server enforce it.

## 38. Example Bash job separating build and scanner for Maven

A **reference** snippet for a Bash runner preconfigured with secrets and JDK:

```bash
set -euo pipefail

# Preconditions: trusted project clone, Maven Wrapper, JDK, server TLS.
: "${SONAR_HOST_URL:?Missing SONAR_HOST_URL}"
: "${SONAR_TOKEN:?Missing SONAR_TOKEN from CI secret store}"

SOURCE_SHA="$(git rev-parse HEAD)"
printf 'Analyzing source SHA: %s\n' "$SOURCE_SHA"

./mvnw -B clean verify

# Insert pinned plugin version at the placeholder.
# Scanner receives SONAR_TOKEN from environment when version supports it.
./mvnw -B \
  org.sonarsource.scanner.maven:sonar-maven-plugin:<PINNED_VERSION>:sonar \
  -Dsonar.host.url="$SONAR_HOST_URL" \
  -Dsonar.projectKey="lab:orders-api" \
  -Dsonar.qualitygate.wait=true
```

This snippet **cannot run verbatim** because `<PINNED_VERSION>` must be replaced and repo/server/secrets must be ready. `set -e` stops execution if build/scanner fails, but **does not automatically verify all coverage/analysis metadata**; a real pipeline needs verification steps for scope and policy. Avoid verbose logs that expose tokens, and test how the scanner version handles `SONAR_TOKEN` before production use.

### 38.1. Do not mistake token env vars for "absolute safety"

Secrets can still leak via logs, process environment, crash dumps, or untrusted build scripts. Control runners, CI permissions, masking, keep tokens out of untrusted PRs, manage expiry/revocation, and restrict analysis-creation rights. **Do not use `-Dsonar.token=plaintext` in source or logs for a "quick test".**

## 39. CI for Gradle: build tasks, coverage, and analysis

Outline:

```bash
set -euo pipefail

: "${SONAR_HOST_URL:?Missing SonarQube host}"
: "${SONAR_TOKEN:?Missing scanner token}"

git rev-parse HEAD
./gradlew --no-daemon clean test jacocoTestReport

# When plugin is configured and scanner version supports environment-based auth:
./gradlew --no-daemon sonar \
  -Dsonar.host.url="$SONAR_HOST_URL" \
  -Dsonar.qualitygate.wait=true
```

Adjust commands if the repo uses the Windows Wrapper or other integration tests. **Gradle configuration cache, remote build cache, and `UP-TO-DATE` tasks** are not inherently wrong; what matters is that outputs/binaries/coverage match source and nothing is missing. For multi-project builds, verify the module count picked up by the scanner and subproject report paths.

### 39.1. Choosing gate latency

PR pipelines need fast feedback, but quality gates must not become "fast" by dropping testing or scanning incomplete modules. Fast **Semgrep** can run on PRs, deeper SonarQube/CodeQL pre-merge or on main depending on version and policy, and **ZAP + API tests** on staging before release. Base gate thresholds on risk, not latency alone.

## 40. CI artifacts and reproducibility of a scan

An **internal scan manifest** should record:

```json
{
  "projectKey": "lab:orders-api",
  "serverUrl": "https://sonarqube.example.test",
  "sourceSha": "<FULL_SOURCE_SHA>",
  "buildRunId": "java-build-1042",
  "buildSystem": "maven",
  "jdkToolchain": "<APPROVED_JDK_VERSION>",
  "scannerPluginVersion": "<PINNED_SCANNER_VERSION>",
  "sonarqubeServerRevision": "<SERVER_REVISION>",
  "analysisTaskId": "<SERVER_ANALYSIS_TASK_ID>",
  "modulesAssessed": ["orders-api"],
  "modulesNotAssessed": ["billing-api"],
  "testReports": ["test-results-ref"],
  "coverageXmlRef": "reports/coverage/jacoco.xml",
  "scannerExecution": "completed",
  "serverAnalysis": "completed",
  "qualityGateStatus": "not_claimed_for_unassessed_modules",
  "reportRefs": ["trusted-analysis-evidence"],
  "auditRef": "security-gates/java-build-1042"
}
```

**Illustrative example, not a SonarQube API schema.** A self-reported manifest is untrustworthy if PRs can modify it freely. CI must verify Git SHA, build/task outcome, SonarQube project/analysis ID, and approval stores from authorized sources. **Do not treat `orders-api` scan completion as `billing-api` being clean**, and do not release an entire monorepo when mandatory modules remain unchecked per policy.

## 41. Triaging security findings: how do SonarQube, Semgrep, and CodeQL complement each other?

| Scenario | SonarQube | Semgrep | CodeQL |
|---|---|---|---|
| Java source quality & maintainability | One of the core strengths of its rules/gates system | Has suitable rules per config | Has suitable queries per pack |
| Simple dangerous API pattern | May have rule/hotspot | Fast custom structural pattern | Can use query but often unnecessary |
| Cross-method dataflow | Depends on analyzer/rule/model | Taint mode or custom rules per version | Dataflow/path queries when modeled |
| Source/bytecode build mismatch | Needs accurate compiled classes | Pattern scan does not replace Java build context | Database extraction/build must also be accurate |
| False-positive triage | Issue workflow, reviews/hotspots | Rule tuning and match contexts | Source–sink path and query-model review |
| New-code quality gate | Built-in measures/profiles/gates per edition/version | Separate CI policy on findings | Separate CI/SARIF/code scanning policy |

**Running all three scanners to find everything is not always necessary.** Identify weakness classes, stack, false-positive burden, and budget. A SonarQube issue not flagged by CodeQL **does not prove** it is a false positive, and vice versa. If a SonarQube alert only shows a sink, a CodeQL trace can assist review; if searching for internal patterns, custom Semgrep rules help.

## 42. SonarQube SAST does not replace DAST and authorization tests

**OWASP ZAP** observes the running application; SonarQube analyzes code against rules. The two complement each other:

| Control layer | Example | Appropriate tool/method |
|---|---|---|
| Java input → SQL text | SQL injection candidate | SonarQube/Semgrep/CodeQL + code review |
| Actual HTTP headers/cookies | Cache-Control, SameSite, CSP | ZAP passive scanning + browser review |
| Runtime open redirect | Location from input outside allowlist | ZAP/API tests on owned staging |
| Cross-tenant order read | Alice reads Carol's marker | Authenticated API negative tests, policy review |
| Mass assignment | Client alters `role`/`tenantId` | DTO/static review + DB before/after API tests |
| Runtime feature flags | Is endpoint actually reachable? | Deployment metadata, DAST/API controls |

**Do not infer "SonarQube gate PASS" → "DAST PASS".** A route may properly defend SQL injection yet allow reading another tenant's orders. A passive-spider ZAP Baseline does not automatically test BOLA/business logic flows. Verify actor/tenant/method/response and **artifact digest** on staging.

### 42.1. Synthetic test data

Use Alice in `tenant-blue` and Carol in `tenant-red`, with markers `SYNTHETIC_ORDER_A`/`SYNTHETIC_ORDER_C`. Positive control: Carol can read her own data. Negative control: Alice cannot read Carol's marker. Do not pull real customer data or use production sessions to boost lab "accuracy".

## 43. Troubleshooting: checklist when the scanner fails

| Error/symptom | Possible root cause | How to verify and fix |
|---|---|---|
| `Not authorized` | Invalid token/missing permissions | Check secret scope and Execute Analysis |
| `Project not found` | Wrong key/host, project unprovisioned | Create/reconcile project key and server |
| TLS handshake failed | CA/truststore/proxy | Add trusted CA per procedure, do not disable TLS |
| Java binaries missing | Not compiled or wrong binaries path | Build then scan, check `target/classes` / `build/classes` |
| Java analyzer version error | JDK/bytecode/tool compatibility | Check server/scanner version matrix |
| 0 files analyzed | Wrong working directory, sources/excludes | Check paths and file inventory |
| Multi-module missing modules | Run from submodule, wrong profiles/`-pl` | Use proper root and inspect reactor/project graph |
| 0 tests despite tests passing | Test reports not imported or wrong test path | Check report/test source classification |
| 0% coverage | JaCoCo XML missing/wrong path/stale | Generate XML after tests, check import logs |
| Analysis uploaded but gate missing | Server compute task still processing or failed | Check analysis task/queue, wait for definitive status |
| Red gate due to new-code coverage | New-code definition/coverage unmet | Review metrics and real tests, do not hide files |
| Unreviewed hotspots | Human workflow pending | Triage with guard/context and evidence |
| CI always green despite gate FAIL | Only checking scanner exit status, not server gate | Enable supported gate wait/API integration |
| Red CI on fork PR | Secrets withheld from untrusted PR | Design trust boundary/approval, do not expose public token |
| Report belongs to old source | Cache/worktree/retry artifact mismatch | Reconcile SHA, build ID, and timestamps |
| Excessive memory/time | Large repo, rule scope/profile, low runner RAM | Measure profile, review tuning, do not silently cut coverage |

### 43.1. Debug in order, do not randomly tweak properties

Follow this order: **Git SHA → JDK/build/test → binaries/coverage files → scanner version/config → token/TLS/server → analysis task → quality gate → findings**. Without knowing whether the scanner ran on **the right source/modules**, debating an alert's severity is premature.

## 44. Performance: a fast scanner does not mean a complete scan

When optimizing Java scan time, measure:

- Maven/Gradle **cold vs warm build** and dependency resolution.
- Compiler/test/JaCoCo duration separately from the **scanner task**.
- **Server compute engine** duration from upload to final gate.
- Number of files/modules analyzed; bytecode, profiles, exclusions, and skipped files.
- CPU/RAM and runner queue; timeout/failed scan rate.
- CI **critical path** across parallel jobs, without arbitrarily summing durations.
- Hotspot/issue triage time, not just fast scanner execution.

### 44.1. "Cutting time in half" can lose data

If previously build+test+scan for all of `orders-api` and `billing-api` took 15 minutes, and after optimization runs in 6 minutes but only scans `orders-api`, that is not an equivalent optimization. Reports must include **required module coverage**, source SHA, and scanner/ruleset versions. Do not mark a gate PASS when jobs time out and emit empty reports.

## 45. Governance: changing a Quality Profile/Gate is also a security change

A PR or admin update can affect strictness:

- Disabling a Java security rule or switching quality profile.
- Changing new-code coverage/rating thresholds.
- Adding `sonar.exclusions` that drop sensitive Java services.
- Changing new code / branch comparison definitions.
- Widening scanner token permissions or allowing CI bypass.
- Changing SonarQube server/analyzer/plugin version.
- Bulk-dismissing issues/hotspots as safe without evidence.

These changes require **owner, reason, old/new config, reviewer, effective time, and gate impact**, matching organizational SAST/DAST governance. When a new rule pack detects an issue on unchanged code, distinguish **newly detected** from **newly introduced**; avoid falsely blaming the PR.

### 45.1. Decision record for release audits

A solid release decision references **SonarQube project/analysis ID, source SHA, quality profile/gate revisions, scanner/plugin version, coverage, findings, risk exceptions, and artifact digest**. If policy changes after release, do not rewrite history as PASS under new rules; create a traceable re-evaluation event when needed.

## 46. Capstone lab: setting up and verifying a Maven project

**Context:** Team owns Java/Spring `orders-api`, Maven Wrapper, internal SonarQube Server, and staging CI. Use synthetic source/fixtures only.

### 46.1. Phase A — Server setup

1. Create project `lab:orders-api` with appropriate permissions.
2. Assign approved Java Quality Profile and Quality Gate; record revision/owner.
3. Provision a token with Execute Analysis permission; store in CI secrets.
4. Verify HTTPS server URL, certificate, and connectivity from the runner.

### 46.2. Phase B — Prepare Java build

1. Checkout exact commit `c2` (full SHA in practice).
2. Install exact JDK/Maven Wrapper per repository.
3. Run `./mvnw -B clean verify`.
4. Verify `target/classes`, test reports, and JaCoCo XML if policy requires.
5. Record all modules to scan, exclusions, and coverage.

### 46.3. Phase C — Run analysis

1. Use the pinned Maven plugin version per section 12.
2. Pass host via `SONAR_HOST_URL`, token via secrets using scanner-supported mechanism.
3. Record scanner exit status, project key, source SHA, analysis/task ID.
4. Verify the server **finished processing the analysis** and the quality gate ties to the right run.
5. Read at least one security issue and one security hotspot (if present in actual report), distinguishing review outcomes.

### 46.4. Phase D — Negative tests and error handling

1. Create a **missing binaries** scenario in the lab (do not alter production), observing scan health rather than treating 0 issues as PASS.
2. Give coverage XML a wrong path, observe measures and import logs; fix the XML path.
3. Swap token to an **under-privileged test token**, observe 401/403; do not grant admin to fix it.
4. Check whether profile/gate changes affect decisions.
5. Add regression unit test for parameter binding and API test verifying owner/tenant within scope.
6. If using staging DAST, confirm the image digest links to c2 before running ZAP.

### 46.5. Artifacts to present after the lab

| Evidence | Minimum content |
|---|---|
| Build record | Source SHA, Maven/JDK versions, compile/test outcomes |
| Scanner record | Plugin version, host/project key, status, analysis task ID |
| Coverage proof | XML path/hash, source/test/binary paths, import status |
| Quality gate result | Gate ID/version if available, failed/passed conditions, and analysis identity |
| Security triage | Issue/hotspot, assumptions, owner, decision, evidence |
| CI decision | PASS/FAIL/BLOCKED/NEEDS_REVIEW and next action |

**Do not include tokens, PII, session cookies, or raw secrets in submissions.** Use IDs, hashes, and sanitized screenshots/report snippets when policy permits.

## 47. Case study exercise: green quality gate but missing module

A hypothetical pipeline for `backend`:

```text
Git commit: c2
Reactor modules:
  orders-api       compiled = yes
  billing-api      compiled = no
  shared-domain    compiled = yes

Maven scanner:
  exit code = 0
  SonarQube quality gate for lab:orders-api = PASS
  coverage orders-api = 83%
  coverage billing-api = no measure

Release:
  expected artifacts = orders-api + billing-api
  staging artifact digest for billing-api = unknown
```

**Questions:**

1. Is `lab:orders-api`'s Quality Gate PASS sufficient for the whole release? Why?
2. Which evidence proves `billing-api` was scanned with the right module/build?
3. If coverage measure is absent due to missing XML, can we conclude tests did not run?
4. If the release must be blocked, should the status be **FAIL due to vulnerability** or **BLOCKED due to missing scan evidence**?
5. How to fix the multi-module Maven pipeline without creating duplicate project keys?
6. If CodeQL scanned `billing-api` separately, does that reduce the gap, and what evidence is still missing?
7. If a staging ZAP scan only targets `orders-api`, can it verify `billing-api`?

### 47.1. Solution guide

- Insufficient basis to declare **whole release PASS**; the scanned project's quality gate does not validate missing modules/artifacts.
- Check Maven reactor scope, source/target class files, project settings, and file/module inventory in scanner logs.
- Absent coverage may stem from **report not generated/imported**, which does not prove tests did not run.
- When required SAST scope or target digest is missing, an internal status **BLOCKED/NOT_ASSESSED** for the release gate is more accurate than "no vulnerabilities"; retain all known findings too.
- Fix reactor build/analysis at root or design clear per-service projects, with **separate owner/gate** if needed.
- CodeQL can supplement, but requires **DB/module coverage, source SHA, and query pack**; SonarQube still must not be recorded as having scanned billing if it did not.
- DAST only verifies runtime routes/builds actually evaluated; `billing`'s target identity and API coverage are required.

## 48. Gherkin: acceptance criteria for the SonarQube Java scanner

```gherkin
Feature: Verifiable SonarQube scanner integration for Java builds

  Scenario: Stable project key and token fetched only from CI secrets
    Given SonarQube Server has project lab:orders-api
    And scanner identity has Execute Analysis granted for that project
    And token is supplied by CI via secrets channel
    When Maven scanner runs on a valid source commit
    Then analysis is bound to the exact project key
    And token does not appear in repository or job logs

  Scenario: Scanner must not count as complete when Java bytecode is missing
    Given orders-api has multiple Java source files
    And module was not compiled and lacks matching class files
    When CI prepares to run Java analysis
    Then preflight reports missing required build artifacts
    And quality gate must not automatically count as PASS for that module

  Scenario: Maven build generates coverage XML before analysis
    Given Maven project has JaCoCo plugin configured for XML report
    And unit tests pass successfully
    When mvnw verify completes
    Then matching coverage XML is generated or BLOCKED is reported if required and missing
    And scanner only imports report tied to current source/build

  Scenario: Multi-module coverage must not be inferred from one module
    Given reactor contains orders-api and billing-api
    And SonarQube analysis only receives source/binaries for orders-api
    When release gate evaluates both services
    Then billing-api is recorded as NOT_ASSESSED or BLOCKED
    And whole release is not automatically declared vulnerability-free

  Scenario: Scanner task success does not equal quality gate PASS
    Given Maven SonarScanner uploads analysis report successfully
    And SonarQube Server has not finished processing report
    When CI checks release conditions
    Then pipeline must not pass based solely on scanner exit code 0
    And must verify quality gate of exact analysis or report BLOCKED if indeterminate

  Scenario: Security hotspot requires review rather than becoming an exploit automatically
    Given SonarQube detects a hotspot on an outbound HTTP client call
    When AppSec reads code and destination allowlist conditions
    Then AppSec records scope, guard, evidence, and disposition
    And does not conclude SSRF is exploitable solely because the hotspot exists

  Scenario: DAST verification must target the right build
    Given SQL injection fix is in commit c2
    And staging still runs image from commit c1
    When OWASP ZAP or API test does not observe the old flaw
    Then runtime verification of c2 is BLOCKED
    And issue must not be closed as FIXED_VERIFIED for c2
```

**Gherkin is only acceptance criteria**; executing it requires step definitions, CI runner, SonarQube instance/test project, build/test artifacts, policy evaluator, and staging fixtures. Do not claim these scenarios were executed merely because Gherkin text exists.

## 49. Operational checklist before enabling a real quality gate

- [ ] Selected SonarQube Server/instance, edition/version, and understood branch/PR limits.
- [ ] Stable project key, owner/visibility, and permissions verified.
- [ ] Scanner token has least privilege, stored in CI secrets, not in public source/config.
- [ ] HTTPS server URL, trusted CA, network/proxy, and JDK compatibility verified.
- [ ] Maven/Gradle/CLI scanner compatible with server and **version pinned**.
- [ ] Source SHA matches CI build commit; do not scan new source with old class files.
- [ ] Maven/Gradle source/test/module model accurately picked up by scanner.
- [ ] Compiled Java classes/binaries genuinely exist for every mandatory module.
- [ ] CLI uses exact `sonar.sources`, `sonar.tests`, `sonar.java.binaries`, and libraries if needed.
- [ ] Source encoding and Java source/target version match build/analyzer.
- [ ] Do not run CLI scanner as if it compiles/tests Java itself.
- [ ] Build/test/JaCoCo XML generated before scanner and matching source SHA.
- [ ] Test coverage XML uses right schema/path, not mistaking `jacoco.exec` for XML.
- [ ] Multi-module reports mapped accurately, not just root or first module.
- [ ] 0% coverage debugged from test/report paths, not hidden with exclusions.
- [ ] Generated/vendor code exclusions have policy/owner and do not drop sensitive code.
- [ ] Java Quality Profile includes appropriate security rules; all rule changes reviewed.
- [ ] Quality Gate conditions, new-code definition, and exception ownership verified.
- [ ] Security Hotspots reviewed, not automatically treated as exploited vulnerabilities.
- [ ] High/Critical findings triaged by source/sink/guard/impact, not trusting severity blindly.
- [ ] False positives have evidence; accepted risks have approval/scope/expiry.
- [ ] Do not use `NOSONAR`/bulk suppression to flip the dashboard from red to green.
- [ ] Scanner failures, missing binaries, or missing modules reported as BLOCKED/NOT_ASSESSED.
- [ ] CI distinguishes build success, scanner upload success, server analysis completion, and gate PASS.
- [ ] If quality gate is pending/timed out, pipeline does not auto-release.
- [ ] For PRs, edition/ALM integration and base/head context actually verified.
- [ ] Report/analysis IDs, source SHA, tool version, and policy revision retained.
- [ ] Full run and diff/new-code results not confused when upgrading rulesets/profiles.
- [ ] Security regression tests exist for SQLi, authz, or critical service flaw classes.
- [ ] ZAP/API tests use authorized staging, synthetic accounts/markers, and request bounds.
- [ ] Runtime verification targets exact release candidate artifact digest/config revision.
- [ ] Logs/artifacts redact tokens, session cookies, PII, and source secrets.
- [ ] Triage, fix, rescan, re-evaluate, and release audit processes have assigned owners.
- [ ] Re-evaluation plan exists when upgrading SonarQube/Java/JDK/Maven/Gradle/scanner plugins.

## 50. Summary

**Setting up projects and scanners for Java code and build systems** requires aligning three parts: **project/policy on SonarQube Server**, **Java build artifacts and tests from Maven/Gradle**, and **scanner running on the exact revision with controlled permissions and environment**. With Maven, prefer the Maven scanner and run build/tests first; with Gradle, ensure the task graph produces classes, tests, and JaCoCo XML; with CLI, declare sources, test paths, Java binaries/classpath, and coverage accurately. In every approach, **successful scanner upload does not mean the server finished processing or the quality gate passed**.

In **DEVSECOPS_SAST_DAST**, use SonarQube as an auditable SAST and code quality/security governance layer; **Semgrep** supports flexible rules/patterns, **CodeQL** supports dataflow tracing when models fit, while **OWASP ZAP and API/browser tests** verify runtime behavior. Understand the limits of security hotspots, false positives, Java bytecode/coverage, and server editions; block when scans lack evidence, never turn `0 alerts` into "no vulnerabilities". **A good SonarQube integration does not just create a green dashboard — it ensures the right built code is analyzed, gates are enforced properly, and results can be explained to fix real risk.**
