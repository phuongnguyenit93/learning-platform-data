# Configuring Source Scope, Branches, and New Code According to Supported Capabilities

## Learning objectives

After this lesson, you can:

- Distinguish three easily confused concepts in **SonarQube**: **source analysis scope**, **the branch or pull request to which results are attached**, and **new code** used in reports/quality gates.
- Determine the actual product version, edition/plan, and **branch analysis / pull request analysis / new-code definition** capabilities before configuring pipelines.
- Explain the impact of properties such as **sonar.sources**, **sonar.tests**, **sonar.inclusions**, **sonar.exclusions**, **sonar.test.inclusions**, **sonar.test.exclusions**, **sonar.coverage.exclusions**, and **sonar.cpd.exclusions**.
- Design analysis boundaries for single- or multi-module Java/Spring projects, avoiding accidental exclusion of controllers, security filters, services, configs, and security-critical code.
- Distinguish main branch, feature branch, PR, reference branch, previous version, reference date, and new-code criteria depending on supported capabilities.
- Configure sample scanner runs via CLI or Maven/CI, protect tokens, and read results against the right **commit, branch, build, and scope**.
- Understand why a **quality gate on new code** helps prevent new debt yet **does not erase legacy debt**, nor does it turn a coverage-lacking scan into a valid security result.
- Triage **vulnerabilities / security hotspots / bugs / code smells**, combining Semgrep, CodeQL, and DAST/OWASP ZAP when runtime behavior verification is needed.
- Practice identifying misconfigurations, choosing strategies when the edition lacks branch/PR support, and analyzing CI/CD scenarios.

## 1. Where does SonarQube stand in the DevSecOps workflow?

In the **DEVSECOPS_SAST_DAST** module, learners need to distinguish static code analysis (SAST) from dynamic testing (DAST), choose appropriate techniques, inspect findings, and integrate security signals into CI/CD. **SonarQube** helps analyze code and track many aspects of quality/issue detection, including security-related rules. It is not a tool exclusively dedicated to security bugs.

SonarQube has different deployment/product offerings, such as self-managed **SonarQube Server** and **SonarQube Cloud**. Edition/plan names, license terms, UI, and capabilities may vary across versions. In this lesson, **"SonarQube"** is used for general principles; wherever branch analysis, PR analysis, or new-code criteria are mentioned, understand **they apply only when supported by the system in use**.

### 1.1. Distinguishing SonarQube from related tools

| Check source | What is commonly seen? | Limitations to remember |
|---|---|---|
| SonarQube | Quality issues, bugs, vulnerabilities, security hotspots, coverage/duplication, and configured quality gates | Rules do not understand all app policies; coverage depends on actually analyzed files |
| Semgrep | Syntactic rules, security patterns, dataflow where rule/engine supports | Pattern match alone does not prove exploitability |
| CodeQL | Code database analysis via queries, many cases with source-to-sink flow | Results depend on extract/build capability and query models |
| OWASP ZAP | Observes HTTP/API of running application within authorized scope | Does not read all code paths; does not automatically know every authorization rule |
| Integration/security test | Fixture-based behavior (actor, action, object, tenant, outcome) | Only checks the designed assertions and scenarios |

**Do not infer** from "SonarQube quality gate PASS" that the application has no SQL injection or broken access control. The quality gate only evaluates **configured conditions on data the tool received**, not proving all security bugs have been eliminated.

### 1.2. SonarQube analysis model

~~~mermaid
flowchart TD
    A[Source code and project configuration] --> B[Build/test/coverage via build tool]
    A --> C[SonarScanner / build integration]
    B --> C
    D[Analysis parameters: scope, project, branch/PR] --> C
    C --> E[SonarQube Server/Cloud]
    E --> F[Analyze and store results per project/context]
    F --> G[Issues, hotspots, measures]
    F --> H[New code and quality gate per configuration]
    G --> I[Code review, triage, and remediation]
    H --> J[CI merge/release decision if integrated]
~~~

A SonarQube workflow typically requires a **scanner** running on a build machine/runner and sending data to the SonarQube host. For **Java**, scan configuration must match compiled code/build model; running a standalone scanner without supplying required bytecode/build information can make analysis fail or lose accuracy.

### 1.3. Three distinct axes, not interchangeable

| Axis | Question | Typical configuration/data |
|---|---|---|
| **Source scope** | Which files are analyzed? Which are test/generated/excluded? | sonar.sources, sonar.tests, inclusions, exclusions, module paths |
| **Branch/PR context** | Which branch or PR do results belong to, from which commit? | CI integration, branch/PR parameters when supported, checkout revision |
| **New-code baseline** | Within results, which code/issues count as new against a reference? | New-code definition by reference branch, version, time/other baseline per version |

For example, **analyzing only** `src/main/java` **does not mean** "look only at new code"; running on a feature branch **does not automatically define** a reference branch; and setting a new-code baseline **does not replace** the list of files actually read by the scanner.

### 1.4. Result lifecycle from a PR

~~~text
PR commit
  -> checkout + build/test + scanner
  -> files analyzed per analysis scope
  -> results attached to project and branch/PR context (if supported)
  -> new-code calculation per baseline/appropriate definition
  -> quality gate reports conditions met or not
  -> developer reviews findings and fixes/retests
  -> release verifies actual deployed artifact
~~~

An issue absent from the **new code** view can still exist in **overall code**. If a scanner does not analyze a module, zero issues on that module means **uninspected**, not **safe**.

## 2. Start by confirming the capabilities of the system in use

### 2.1. Do not assume every SonarQube supports branches and PRs

Before deploying configuration, check:

1. Are you using **SonarQube Server** or **SonarQube Cloud**?
2. What is the exact version and edition/service plan?
3. How are **multi-branch analysis**, **pull request analysis**, and **new-code definition** supported by that edition/plan according to the vendor?
4. Is CI/VCS integration configured with required permissions?
5. Which branch is treated as the project's default **main branch**, and does its name match Git?
6. Are the scanner and build integration compatible with SonarQube server/cloud and the runtime JDK?
7. At which level (organization/global/project/branch) are default quality gate/new-code policies defined, and who has permission to edit them?

Do not conclude that a single fixed edition applies across all versions. Feature entitlements **can vary by product, version, and licensing**. What matters is **checking actual capabilities** before passing branch/PR parameters or promising PR decoration.

### 2.2. Capability check table, do not guess from menu names

| Needed feature | Required evidence | If unsupported |
|---|---|---|
| Separate branch analysis | System accepts branch results and stores them separately under right project | Scan via supported workflow, store separate reports; do not overwrite main |
| PR analysis | CI analyzes exact PR head/merge context, UI receives PR ID/base/head | Use scan pipeline + report via other mechanism, do not pretend PR-native |
| PR decoration/check | Valid VCS integration permissions, project binding, token/permissions | Display check-run/report link via suitable method |
| Choose new-code baseline | UI/API allows appropriate definition at required level | Use supported definition; do not invent nonexistent parameters |
| Quality gate for new code | Gate rules and metrics supported on current edition | Track findings/baselines outside SonarQube if required |
| Java analysis | Compatible scanner, sufficient build/bytecode | Fix pipeline/build; do not treat missing-module scan as PASS |

**Do not fake branch support by scanning every feature branch into the same main project key.** Overwriting main's snapshot corrupts dashboards, issue history, quality gates, and metrics. If required functionality is missing, choose an alternative architecture with clear boundaries or upgrade capabilities through organizational approval.

### 2.3. Record a context manifest before running

~~~yaml
# ACADEMIC manifest, not a SonarQube configuration schema.
service: reports-api
sonarqube_product: server
server_version: "<VERSION_ACTUALLY_INSTALLED>"
edition_or_plan: "<ACTUAL_ENTITLEMENT>"
branch_analysis_supported: "<VERIFIED_TRUE_OR_FALSE>"
pull_request_analysis_supported: "<VERIFIED_TRUE_OR_FALSE>"
repository: example/reports-api
main_branch: main
source_revision: "<GIT_SHA>"
analysis_scope:
  production_sources: [src/main/java]
  tests: [src/test/java]
  excluded_generated: []
new_code_definition: "<ACTUAL_SUPPORTED_DEFINITION>"
owner: team-reports
~~~

All names, projects, and bracketed values above are **fixtures**, not real system data of learners. This manifest helps audit **what was analyzed and by which capability**, especially when comparing before/after scanner upgrades or edition changes.

## 3. Understanding source, test, and default scanner scope

### 3.1. Sample repository

Suppose a **Java/Spring Boot** project has structure:

~~~text
reports-api/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/example/api/ReportController.java
│   │   ├── java/example/security/AccessPolicy.java
│   │   ├── java/example/service/ReportService.java
│   │   ├── java/example/repository/ReportRepository.java
│   │   └── java/example/generated/GeneratedDto.java
│   │   └── resources/application.yml
│   └── test/
│       └── java/example/ReportAccessTest.java
├── target/
│   └── classes/...
└── sonar-project.properties       # only used if choosing appropriate scanner type
~~~

Files **application.yml** and **AccessPolicy.java** can directly affect security. When narrowing scope to save time, **never blindly exclude all YAML, filter/security classes, or repository code**.

### 3.2. Sources and tests are two input classes

| Type | Example | Role |
|---|---|---|
| Production source | src/main/java, src/main/resources per config | Primary analysis target |
| Test source | src/test/java | Can be analyzed in test role, supports test/coverage results |
| Build output | target/classes, generated bytecode | May be needed for Java analysis; normally should not be equated with source root |
| External/generated code | Build-generated code | Decide based on risk and owner, do not unconditionally exclude |
| Third-party/vendor source | Third-party supplied code | Per analysis/license and ownership policy; may need separate supply-chain check |

Scanners integrated with Maven/Gradle can often **infer source/test structure from the build**, so manual path configuration is not always needed. Standalone CLI scanners may need more explicit configuration. **Do not mix manual config and build-tool inference without verifying the resulting scope.**

### 3.3. Paths and project base directory

Paths like **src/main/java** are interpreted relative to the **project base directory/working context** used by the scanner; when run from a subdirectory, paths may no longer resolve properly.

~~~text
Repo root: /workspace/reports-api
Expected source: /workspace/reports-api/src/main/java

If scanner runs with wrong base dir:
  /workspace/reports-api/module-b/src/main/java
  -> src/main/java may point into module-b, not root
~~~

When testing, record **project key, scanner base directory, working directory, repo revision, and file count**. Do not merely look at whether the project name appeared on the dashboard.

## 4. Configuring sonar.sources, sonar.tests, and patterns

### 4.1. Example sonar-project.properties for standalone scanner

~~~properties
# ILLUSTRATIVE for a single-module Java project when using SonarScanner CLI.
# Not a configuration to apply verbatim to every Maven/Gradle build.
sonar.projectKey=training-reports-api
sonar.projectName=Training Reports API
sonar.sources=src/main/java,src/main/resources
sonar.tests=src/test/java
sonar.sourceEncoding=UTF-8
sonar.java.binaries=target/classes

# Only exclude generated code after reviewing scope:
sonar.exclusions=**/generated/**

# Configured tests and actual paths must exist on the scanned workspace.
~~~

Key items:

| Property | Primary meaning |
|---|---|
| sonar.projectKey | Project identifier on SonarQube; must remain stable |
| sonar.sources | Directories/files treated as production source |
| sonar.tests | Directories/files treated as test source |
| sonar.sourceEncoding | Source encoding when needed |
| sonar.java.binaries | Path to .class outputs used for Java analysis when required by scanner type |
| sonar.exclusions | Patterns excluding code from analysis within established source scope |

**Important:** This is only a **standalone CLI** example. With **SonarScanner for Maven/Gradle**, prefer build-tool configuration and verify actual analyzer scope; do not manually add paths that cause submodules, resources, or tests to be missed.

### 4.2. Include and exclude serve different roles

| Typical property | Effect | Risk |
|---|---|---|
| sonar.sources | Defines source roots | Forgetting security/config folder, left unanalyzed |
| sonar.tests | Distinguishes test roots | Merging tests into source or vice versa |
| sonar.inclusions | Restricts source files included in analysis by patterns | Overly narrow include may drop all controllers |
| sonar.exclusions | Excludes source files from analysis by patterns | Overly broad exclude hides vulnerable areas |
| sonar.test.inclusions | Restricts test files set | Missing important security tests |
| sonar.test.exclusions | Excludes specified test files | Easily causes missing coverage/test mapping |

Some parameters and pattern-handling behavior may vary by scanner/version; check the UI/documentation of the version in use. **Setting includes does not mean the analyzer automatically finds files outside sonar.sources**; configuring the right roots remains a prerequisite.

### 4.3. Glob patterns must be verified with real data

Some common globs:

~~~properties
# ILLUSTRATIVE: exclude files at any directory depth with path generated.
sonar.exclusions=**/generated/**

# ILLUSTRATIVE: only include Java under src/main/java when source root is repo root.
sonar.inclusions=src/main/java/**/*.java
~~~

If **sonar.sources=src/main/java**, an include pattern prefixed with **src/main/java/** may still be matched relative to project path depending on analyzer behavior; **do not assume** patterns apply relative to the editor's current folder. Verify files actually indexed/analyzed in the scanner logs.

Do not combine multiple exclude properties assuming they always "merge as desired": properties set in **UI, project config, scanner command line, and build integration** follow product-specific precedence/override rules. Determine the final **effective settings**.

### 4.4. Classifying scope configuration errors

| Scenario | Consequence | Fix |
|---|---|---|
| sonar.sources points only to src/test/java | Production controllers/services not analyzed | Reset roots and verify file count |
| sonar.exclusions=src/main/java/** | Drops all backend code | Remove exclude, check effective scope |
| Exclude entire security directory | Skips filters/authorization | Review with security owner, set proper scope |
| Mistaking generated code for unused runtime code | Vulnerabilities in generated code may be missed | Verify generator source, fix ownership |
| Test roots overlap source roots | Wrong indexing/exclusion; scanner may error | Separate production/test cleanly, use build model |
| Java binaries missing/mismatched | Java scan fails or low analysis quality | Build first, check target/classes |
| Scanner runs inside submodule instead of root | Only part of repo analyzed | Check projectBaseDir, module config, and logs |
| Wrong slash or casing in glob | Pattern does not match as expected | Test on actual runner filesystem |

**Core lesson:** A scan reporting zero vulnerabilities while skipping **ReportController.java** or **AccessPolicy.java** is not a full-coverage security scan.

## 5. Do not confuse analysis exclusions with coverage and duplication exclusions

### 5.1. Three exclusion types carry different meanings

| Goal | Typical property | Meaning |
|---|---|---|
| **Do not analyze file** | sonar.exclusions | Removes matched files from source analysis; normal rule issues on them are not expected to appear |
| **Do not count coverage for file** | sonar.coverage.exclusions | Excludes files from **coverage calculation** per config; does not necessarily remove files from other code analyses |
| **Do not count duplication for file** | sonar.cpd.exclusions | Excludes files from **duplication** checks; does not by default stop security analyzers from inspecting files |

This distinction is critical when building security gates. If a Java file is excluded from coverage calculation, that **must not be read** as "the scanner does not need to check SQL injection or hardcoded secrets in this file".

Example:

~~~properties
# Partial config file ONLY to illustrate separate meanings.
sonar.sources=src/main/java,src/main/resources
sonar.tests=src/test/java

# Generated code is still security-analyzed if not source-excluded:
sonar.coverage.exclusions=**/generated/**
sonar.cpd.exclusions=**/generated/**
~~~

Depending on generated code, policy may decide not to analyze certain parts, but there must be **reason and compensating controls**. Do not turn `sonar.coverage.exclusions` into `sonar.exclusions` just to make metrics look nicer.

### 5.2. Example evaluating coverage changes

Assume a codebase has three areas:

| Area | Testable lines (simulated) | Covered lines |
|---|---:|---:|
| Controller & Security | 100 | 80 |
| Service & Repository | 200 | 130 |
| Generated DTO | 100 | 0 |
| **Total** | **400** | **210** |

If all lines count toward coverage under simulated assumptions, the rate is **210/400 = 52.5%**. If Generated DTO is excluded **only from coverage calculation**, remaining lines are 300 and the rate is **210/300 = 70%**. However:

- **The rate changed due to the denominator**, not because code gained tests.
- Generated DTO may still be analyzed by other rules.
- Numbers above are a **theoretical calculation example**, not output from SonarQube's metric engine; real metrics may have specific line/condition definitions.
- If a quality gate requires new-code coverage, check the actual definitions and exclusions used rather than treating this manual calculation as system ground truth.

### 5.3. Do not use test exclusions to hide production flaws

Policy example:

~~~text
Valid setup:
  Source: src/main/java
  Tests:  src/test/java
  Generated DTO: still tracked as source or excluded per reviewed policy

Wrong setup:
  sonar.tests = src/main/java
  -> mislabeling production code as test to avoid source issues
~~~

Mislabeling file types can cause indexing errors or alter rule application. Verify **main vs test** classification against actual config. Do not intentionally mark a production module as test to reduce alerts.

### 5.4. Must cover non-Java configuration as well

A Spring Boot application may contain:

~~~yaml
# Example for review, NOT a deployment configuration recommendation.
management:
  endpoints:
    web:
      exposure:
        include: "*"
~~~

Such configuration can increase attack surface depending on security controls, environment, and actual endpoints. If source scope drops all of **src/main/resources**, detection of some misconfigurations may decrease (depending on ruleset/language). At the same time, even if the analyzer reads YAML, it **does not prove Actuator endpoints are internet-reachable**; check runtime config, gateway, security chain, and DAST when authorized.

### 5.5. Changing exclusions is changing security coverage

Review workflow when a PR modifies exclusions:

1. Inspect **final paths and globs**, not only text diffs.
2. List files **previously analyzed, now excluded**.
3. Check whether those files contain auth, SQL, deserialization, filesystem, secrets, or CI policies.
4. Record owner, reason, and review expiration for sensitive exclusions.
5. Run a fixture with an expected finding to ensure the scanner still works.
6. Compare metrics with **before/after coverage**; do not call issue reduction from exclusions a fix.
7. If an exclusion drops required scope, **scan health must fail**, even if the quality gate on remaining data looks green.

## 6. Build tools, multi-module, and scanner execution

### 6.1. With Maven, avoid excessive manual configuration

For Java/Maven, a workflow can use **SonarScanner for Maven** at an organization-approved version. Illustrative invocation:

~~~bash
# Run in sample repo with pom.xml and access to SonarQube.
# Sonar token fetched from CI secret store, not written into source.
mvn -B -DskipTests package

# <PINNED_PLUGIN_VERSION> is a placeholder to replace with approved version.
mvn -B org.sonarsource.scanner.maven:sonar-maven-plugin:<PINNED_PLUGIN_VERSION>:sonar \
  -Dsonar.projectKey=training-reports-api \
  -Dsonar.host.url=https://sonar.example.test
~~~

The commands above are **illustrative** and cannot run verbatim without replacing placeholders/configuring real token and project. The Maven scanner can derive module structure, production/test roots, and bytecode from Maven. Verify build lifecycle, required reports, coverage plugins, and scanner-version compatibility of the real system.

If the project requires unit tests and coverage, do not use options skipping tests and expect coverage to magically appear. The **-DskipTests** flag in the example merely shows one way to build compiled artifacts; **it is not a way to evaluate full coverage or a security release gate**.

### 6.2. With standalone SonarScanner CLI

CLI fits when the project or context lets you control parameters:

~~~bash
# Illustrative; requires sonar-project.properties with right source/test roots,
# built target/classes, token via CI secret, and suitable server URL.
sonar-scanner \
  -Dsonar.host.url=https://sonar.example.test \
  -Dsonar.projectKey=training-reports-api
~~~

With Java, missing class files can cause analysis failures; do not point **sonar.java.binaries=** to an empty directory to "bypass" validation. Build the proper module/variant and inspect scanner reports.

### 6.3. Managing secrets and scanner permissions

In CI, tokens should be supplied from a **secret store** via environment variables or scanner-supported integration, with least required privilege. Do not:

- Put tokens in `sonar-project.properties` committed to Git.
- Echo raw tokens in logs or reports.
- Give admin/deploy tokens to build jobs running untrusted fork PR code.
- Create privileged scanner jobs solely to fetch branch info.
- Upload full source code or reports containing secrets to an unapproved external service.

Verify how **SONAR_TOKEN** or equivalent variables are supported by the scanner version in use. If a job needs a token authorized to publish analysis, protect the **trust boundary** between untrusted code and privileged jobs.

### 6.4. Maven multi-module: scope must stay consistent with the reactor

Example:

~~~text
reports-platform/
├── pom.xml (parent)
├── report-api/
│   ├── pom.xml
│   └── src/main/java/.../ReportController.java
├── report-core/
│   ├── pom.xml
│   └── src/main/java/.../AccessPolicy.java
├── report-db/
│   ├── pom.xml
│   └── src/main/java/.../ReportRepository.java
└── report-it/
    ├── pom.xml
    └── src/test/java/.../ReportAuthorizationIT.java
~~~

If the scanner runs in the wrong directory or Maven only builds/scans **report-api**, it may fail to fully analyze **report-core** and **report-db**, which hold guards and SQL sinks. A BOLA/SQLi flaw can depend on cross-module flows.

Checklist:

- Build the reactor at the right root, with expected modules included.
- Verify JDK/version and bytecode outputs for every module requiring analysis.
- Do not exclude security modules to speed up the pipeline.
- Generate and import coverage reports in the right places if a coverage gate exists.
- Test/integration modules differ in status from production modules; do not silently bypass policy.
- Record **expected modules vs scanned modules** to detect partial scans.

### 6.5. Distinguishing build success from analysis success

~~~text
Build PASS
  ≠ SonarQube analysis ran

Scanner exit 0
  ≠ Background analysis quality gate completed and PASSED

SonarQube quality gate PASS
  ≠ Entire repo analyzed across all required controls
~~~

The scanner can upload a report while SonarQube continues processing it; in CI you must know **whether the platform/gate integration received the final result** or merely finished uploading. If release policy requires waiting for the quality gate, CI must wait or poll the final outcome via a supported method, with clear timeout and missing-result handling.

## 7. Configuring branch analysis per supported capabilities

### 7.1. Main branch is the origin of quality history

First identify the SonarQube project's main branch, such as **main** or **master**, per active config. Git branch names and SonarQube's main branch may differ if the project renamed branches or migrated from another system.

On main:

1. Create/bind the project to the right repository and permissions.
2. Run a **full-scope** baseline analysis on a deterministic commit.
3. Verify module/file/rule counts and issue categories.
4. Set quality profile, new-code definition, and quality gate.
5. Save SHA/analysis ID and reconcile against the artifact to deploy.

**Do not overwrite main's history with feature-branch scans** merely because the current edition lacks branch support.

### 7.2. Branch analysis when supported by the product

In environments supporting **branch analysis**, branch config may be inferred from CI integration or passed via parameters:

~~~bash
# Only use when current edition/plan/version supports branch analysis.
# Run on actual checkout of branch feature/authz-review.
sonar-scanner \
  -Dsonar.projectKey=training-reports-api \
  -Dsonar.branch.name=feature/authz-review
~~~

**Do not force** branch parameters if the server/plan does not support them. Check logs and UI to confirm results are stored under the right **branch context**, not accidentally written into main.

If CI integration **auto-detects branches**, avoid supplying conflicting manual parameters. Specifically, confirm whether checkout is on **branch head, commit SHA, merge ref, or detached HEAD** per platform; the branch label attached to a report does not alter the actual code the scanner analyzes.

### 7.3. Branch scan does not equal PR scan

Branch analysis analyzes code within a branch. **PR analysis**, when supported, typically carries **PR key, source branch, and target/base branch** context to evaluate proposed changes and integrate with code review.

| Comparison point | Branch analysis | PR analysis |
|---|---|---|
| Identifier | Branch name in project | PR key/identifier and source/target |
| Goal | Track branch quality over time | Feedback on changes slated to merge |
| New-code calculation | Per new-code definition applied to branch | Per PR relation to target branch/product mechanism |
| Display location | Branch dashboard | PR dashboard/decoration when supported |
| Requirements | Edition/plan entitlement, branch indexing | PR analysis entitlement, VCS integration, metadata, and token |

Do not treat them as equivalent merely because both analyze the same commit. **New code** baselines and new-issue marking mechanisms may differ.

### 7.4. When branch/PR support is unavailable

Options to consider within scope and permissions:

- Run SonarQube scans **on main/release** per supported capabilities; use Semgrep/CodeQL or other tests for PR feedback where suitable.
- Store PR static analysis results from other tools in reports/check-runs with explicit source revision.
- If SonarQube PR-native features are mandatory, evaluate **upgrading edition/plan** or vendor-supported architectures; do not "hack" APIs to record a nonexistent branch.
- In lab environments, separate test projects may be used for study if permitted, but do not report that as equivalent branch analysis; ensure separate project keys and avoid polluting main.

Do not **create per-branch projectKeys for every PR** in production and claim SonarQube provides equivalent branch history; this fragments issue history, quality gates, permissions, project cleanup, and baselines.

### 7.5. Security boundary of PR CI

A workflow analyzing Java in a PR can **execute build plugins, scripts, or dependencies controlled by the PR author**. Especially with fork PRs:

- Do not supply admin/scanner/deploy tokens beyond minimum privilege inside untrusted jobs.
- Run build/scan on isolated runners with controlled network/permissions.
- Do not switch to a high-privilege event/runner and then check out and run fork code just to post PR decoration.
- If separating a trusted uploader/publisher, only accept validated reports, verify provenance, and **never execute code/scripts from PR artifacts**.
- Do not let PRs modify policies or critical exclusions and pass the gate without review.

Convenience of branch decoration must never be traded for letting PR code read secrets.

## 8. Configuring pull request analysis when supported

### 8.1. Three PR parameters to distinguish

If the system supports pull request analysis, manual parameters are typically used when compatible autodetection is unavailable:

~~~bash
# Illustrative: requires server/edition/plan supporting PR analysis.
# Run on exact PR source revision, do not apply verbatim on real machines.
sonar-scanner \
  -Dsonar.projectKey=training-reports-api \
  -Dsonar.pullrequest.key=42 \
  -Dsonar.pullrequest.branch=feature/authz-review \
  -Dsonar.pullrequest.base=main
~~~

| Property | Meaning |
|---|---|
| sonar.pullrequest.key | PR identifier on integrated VCS |
| sonar.pullrequest.branch | Source branch of PR |
| sonar.pullrequest.base | Target branch intended to merge into |

**Do not pass both branch analysis mode and pull request analysis mode in one scan** as if they were two independent tags. When CI auto-detects metadata, prefer the supported integration and avoid conflicting manual parameters.

### 8.2. PR ID is not a Git SHA

A PR may carry ID **42**, while its head commit changes across pushes:

~~~text
PR #42
  head c100 -> head c101 -> head c102
  base main at b210 then b220
~~~

Results must attach to the exact **scan of c100/c101/c102**; a PASS check on c100 does not prove c102 passes. When analyzing PRs:

- Record the actual checked-out Git SHA, not just branch name.
- Compare appropriate base/target branch per SonarQube/VCS integration semantics.
- Verify CI fetched sufficient **Git history and SCM metadata** if new-code/blame calculation needs it.
- Never attach results from an old checkout onto the current PR as verified results.
- If the PR rebases, renames files, or force-pushes, rerun when required by policy.

### 8.3. PR decoration is the output step, not the analysis itself

~~~mermaid
flowchart TD
    A[CI checks out PR at exact SHA] --> B[Build + SonarScanner]
    B --> C[SonarQube analyzes and computes quality gate]
    C --> D{VCS integration, permissions, and PR support valid?}
    D -->|Yes| E[PR decoration / status check if feature supported]
    D -->|No| F[Dashboard/report, do not fake inline annotations]
    E --> G[Reviewers triage issues]
    F --> G
~~~

If SonarQube UI shows issues but the PR shows no comment/check, investigate **integration permissions, target repo, PR key, analysis context, and product entitlement**. Do not claim the scanner found no issues just because decoration failed to render.

### 8.4. Issue file path may not lie on the diff

Example:

~~~text
PR modifies ReportController.java:24 (HTTP input)
Dangerous SQL sink in ReportRepository.java:61 (unchanged file)
~~~

An issue can pertain to the PR even if its primary location lies outside the diff; especially with dataflow rules or when new code makes an existing API reachable. The platform may show the issue in the dashboard rather than inline on a changed line; do not alter paths/lines in reports to force decoration.

### 8.5. PR newness check is not a copy of branch new code

PR analysis typically compares source against target branch per product mechanism, whereas branch analysis may rely on a separately configured **new-code definition**. Therefore:

- An issue **new in PR** might not match **new on main** after merge if the base changes.
- A pre-existing issue in base may show up on refactored lines without being a PR-introduced root cause.
- Adding a controller can make a dangerous flow in an old helper reachable.
- If the target branch advances, PR results may need recalculation on the right revision.

Do not subtract total vulnerability counts between two dashboards with different scopes/branches to conclude "this PR introduced exactly N bugs".

## 9. What is "New code", and what is it not?

### 9.1. New code is an analysis boundary

A **new-code definition** specifies **what counts as new or changed code** in a project/branch's reports and metrics. When defined appropriately, teams can apply **clean as you code**: controlling quality and risk introduced in new changes while handling legacy technical debt through a dedicated backlog.

This concept **does not mean**:

- Only new-code files are scanned; overall code can still be analyzed.
- An issue inside new code was definitely introduced by the latest commit.
- All old issues are fixed because the new-code quality gate PASSED.
- Scan time equals the time the flaw entered code.
- New code always corresponds 1:1 to a Git file diff by the same algorithm in all versions.

### 9.2. Definitions you may encounter

Depending on **SonarQube Server/Cloud, version, edition/plan, and config level**, the system may support options such as:

| Common definition type | Idea | Risk when using |
|---|---|---|
| **Reference branch** | Compares current branch changes against a chosen reference branch | Wrong or improperly analyzed reference branch makes baseline unreliable |
| **Previous version** | Treats code since a prior version milestone per product mechanism | Failing to update version at right time causes new-code window to bloat or shrink unexpectedly |
| **Number of days** | Treats code changed within a sliding time window | Time window can make unfixed code "age out" of new code |
| **Specific analysis / milestone** | References a specific analysis timestamp/result when supported | Picking wrong baseline, missing history, or feature unavailable |
| **PR-specific comparison** | Compares PR changes against target/base as supported by product | Not necessarily identical to branch definition |

**Not every option exists in every installation.** Read the new-code definition documentation and options actually present in the running version's UI/docs, rather than configuring an option exclusive to another edition.

### 9.3. Reference branch example

~~~text
main:        A -- B -- C -- D
                    \
feature:             E -- F

Select reference branch = main
Analysis of feature = code at F, compared against appropriate main baseline
~~~

Points to verify:

1. The reference branch **exists and is analyzed by SonarQube** per product rules.
2. Current branch and reference branch share the same project and compatible scope/ruleset.
3. CI supplies enough SCM history/revisions to analyze relationships.
4. When main advances with commits, assess whether the PR/feature needs rescanning.
5. Switching reference branch from `main` to `release/2.x` **changes the baseline**; new-code/new-issue counts may change while source remains identical.

Do not assume SonarQube's internal formula always equals `git diff main...feature`; new-code/SCM blame detection and metric calculations may carry additional product-specific rules.

### 9.4. Previous version example

Suppose an app manages versions:

~~~text
Version 1.4 deployed to production at commit c140
Continued development c141, c142, c143
Version 1.5 planned for future release
~~~

With **previous version**, the team may want to view new code since the prior release milestone. But if **sonar.projectVersion** is changed arbitrarily on every PR build, the previous-version anchor shifts incorrectly and comparison loses meaning.

Guidelines:

- Define clear product versions/release milestones.
- Only update versions per agreed release strategy.
- Store corresponding versions and commits/releases.
- Do not keep bumping `projectVersion` just to reduce new-code issue counts.

Note: how SonarQube reads versions and determines **previous version** also depends on scanner/build integration and product version. Do not treat this interpretation as an immutable API contract.

### 9.5. Number of days example

Suppose the definition is **30 days**:

~~~text
11/01: an issue appears on recently changed code
11/15: issue remains unfixed
12/10: code has no longer changed within the recent window
~~~

If code ages out of the **new-code window** as time passes, an issue can leave the **new code** report while still existing in **overall code**. Never conclude an issue disappearing from the new-code table was fixed; it may simply be a **time-window** shift.

For high-risk services, maintain a **separate confirmed/overdue backlog**, rather than expecting a new-code quality gate to block unfixed bugs forever.

### 9.6. Why new-code baseline differs from finding discovery date

Three timestamps to separate:

| Milestone | Meaning |
|---|---|
| Code change introduced | Commit/revision containing the change |
| Scanner first reports issue | First observed under tool/ruleset/scope in an analysis |
| New-code baseline starts | Milestone SonarQube uses to compute new code per definition |

For instance, old code contains a dangerous call, and a rule is added this week. SonarQube may report an issue **newly observed**; that **does not prove the code was written this week**. Changing the quality profile can also change new/overall reports without PR code edits.

### 9.7. A branch may have multiple comparison baselines

~~~text
PR #42:
  target: main -> changes relative to main

release/1.x:
  new-code definition: previous version or reference branch (if supported)

main:
  new-code definition: number of days or previous version (per policy)
~~~

Do not use a branch dashboard to directly infer PR results if baseline mechanics differ. When new issues "unexpectedly spike", check **branch context, reference branch, code revision, new-code definition, and quality profile** before blaming code changes.

## 10. Quality Gate: cleaner new code, yet legacy code still needs governance

### 10.1. Two quality layers

A quality gate typically evaluates organization-chosen conditions, which may focus on **new code** or other supported metrics.

| Evaluation area | Benefit | Limitation |
|---|---|---|
| **On new code** | Focuses on protecting new changes, avoids blocking PRs on old technical debt | Old issues are not automatically fixed; new-code baseline must be trustworthy |
| **Overall code** | Shows total debt and long-term trends | Can block every PR due to years-old debt if policy is poorly designed |
| **Dedicated security hotspots** | Enforces review of risk-sensitive points | Unreviewed hotspots do not automatically equal confirmed vulnerabilities |
| **Test/coverage and duplication** | Supports quality and maintainability assessment | High coverage does not prove proper authorization or absence of injection |

One gate configuration does not necessarily fit both demo apps and PII-handling APIs. Select conditions based on **risk level, product lifecycle, and measurement reliability**.

### 10.2. Clean-as-you-code example

~~~text
Overall code:
  30 pre-existing issues
  Have owner + priority + SLA in backlog

PR new code:
  2 findings needing review
  1 confirmed real bug

New-code focused gate:
  focuses on blocking confirmed new bugs per policy
  does not erase the 30 old issues from backlog
~~~

What matters is **identifying exact root cause and confidence**. Do not label an issue HIGH just because the rule name contains "security"; do not drop a truly dangerous legacy bug from release decisions merely because it sits outside new code.

### 10.3. Security hotspot differs from vulnerability

In SonarQube, a **security hotspot** is a piece of code needing review in a security context; it **does not imply a vulnerability by default**. Reviewers may need to evaluate data, guards, inputs, threat model, and outcomes.

| Result | Appropriate question | Action |
|---|---|---|
| Vulnerability reported | Rule/model indicates a security flaw | Verify and fix if real; handle per priority |
| Security hotspot | Code snippet requires security review | Read code, confirm risk or mark reviewed per workflow |
| Bug | Code may behave incorrectly | Assess impact; may affect security depending on context |
| Code smell | Maintainability/design issue | Not automatically a security vulnerability |
| Coverage/duplication measure | Quality indicator per product definition | Does not replace runtime evidence |

Labels, issue workflows, and quality measurement methods can vary by version/product. Understand **your running version's conventions** before turning every hotspot into a security blocker or auto-closing without scan results.

### 10.4. Separate scan safety signals from quality gate

~~~text
Scan HEALTH:
  Right project? Right branch/PR? Right commit?
  All sources/modules/rules included? Java binaries valid?
  Report processed completely? Any warnings/errors?

Quality GATE:
  Under configured metrics/conditions,
  do results within scope meet criteria?
~~~

If the scanner **reads only 10% of modules** and the dashboard still reports quality gate PASS, that is not proof all new code is protected. CI needs an **independent coverage health control** comparing expected vs actual files/modules/rulesets.

### 10.5. Pass does not mean release is automatically permitted

A multi-gate model:

~~~mermaid
flowchart TD
    A[PR/build revision] --> B[Verify scope + scanner health]
    B --> C{Sufficient and trustworthy?}
    C -->|No| D[FAIL_SCAN/HOLD, fix scope or build]
    C -->|Yes| E[SonarQube issues + new code + quality gate]
    E --> F{Quality gate met?}
    F -->|No| G[Triage/fix/exception per policy]
    F -->|Yes| H[Check Semgrep/CodeQL and related tests if required]
    H --> I[DAST/integration on authorized staging]
    I --> J[Release decision per risk and artifact]
~~~

A **quality gate on new code** is one process control, not a certificate that the whole product has zero security issues. When BOLA, session handling, SSRF, or runtime policy need verification, add **targeted tests**.

### 10.6. Scanner upload success is not the final quality gate

In some CI setups, the scanner uploads results to the server and must wait for **background processing/quality gate decision**. A common SonarScanner option is:

~~~bash
# Use when current scanner version and integration support it.
# Does not replace verifying scope/build data.
sonar-scanner -Dsonar.qualitygate.wait=true
~~~

This parameter is one example of **waiting for the gate**, not the only method across CI systems. Some CI platforms receive gate decisions via API/pipeline steps. Verify permissions, timeouts, and behavior when the server returns no status. **Do not equate scanner process exit status with quality gate outcome** without checking the actual execution mode.

## 11. Safe configuration workflow from main to PR and release

### 11.1. Step 1 — Define product capabilities and mandatory scope

Before writing pipelines, the team defines:

~~~text
Product: SonarQube Server/Cloud + verified version and plan
Repository: reports-platform
Main branch: main
Expected production modules: report-api, report-core, report-db
Expected config: src/main/resources and related security configs
Test roots: src/test/java and module integration tests
Required checks: build, scanner scope health, quality gate per policy
Security owner: team-reports + DevSecOps reviewer
~~~

If branch/PR support is unverified, **do not make commands using `sonar.branch.name` or `sonar.pullrequest.*` mandatory**. Start with clean **main analysis** within supported capabilities.

### 11.2. Step 2 — Create a trusted-scope baseline on main

1. Check out the exact revision of main.
2. Build Java across all required modules and tests.
3. Run SonarQube analysis, recording **project key, source paths, modules, rule profile/version, and commit**.
4. Inspect dashboard issues, security hotspots, and measures.
5. Check effective scope; verify **ReportController, AccessPolicy, ReportRepository, and application.yml** were analyzed under relevant languages/rules.
6. Pick a new-code definition supported by the product and aligned with release cadence.
7. Configure/verify the quality gate per policy; do not adopt default conditions as org policy without review.

This establishes a **reliable baseline**, which does not imply all legacy bugs are verified or fixed.

### 11.3. Step 3 — Feature branch analysis when supported

Suppose branch **feature/report-filter** changes controller and repository:

~~~text
main @ c100:
  controller searches fixed criteria, repository uses safe SQL parameters

feature @ c110:
  controller accepts new filter, repository changes SQL construction
~~~

If branch analysis exists, run on exact c110 with compatible branch metadata. Check:

- Branch appears in project under exact name.
- Data does not overwrite main's snapshot.
- Expected modules remain fully scanned.
- New-code baseline matches policy.
- Findings on new code can be triaged by source/risk.

Without branch support, **do not** fake feature history on main. Use other PR tooling or upgrade plans per need and governance.

### 11.4. Step 4 — PR analysis per provided capability

If environment permits PR analysis:

~~~text
PR key: 42
Source: feature/report-filter
Target: main
Head commit: c110
Base/reference context: per product/CI mechanism
~~~

PR analysis does not need all legacy issues reposted as comments. Aim for actionable feedback:

| Related issue | Display/triage approach |
|---|---|
| New SQL concatenation on PR line | New-code alert, verify input and sink |
| Pre-existing repo issue untouched by PR | Track in backlog, do not misattribute to PR author |
| Security hotspot needing review in new code | Require security review, do not assume confirmed vulnerability |
| New rule detects pattern in old code | Record first observed after ruleset change, investigate root cause |
| Flow source starts on new line, sink in old code | Link source/sink and triage; do not fabricate diff lines |

### 11.5. Step 5 — Verify exact artifact before promote/deploy

~~~text
CI analysis:
  branch=main
  commit=c125
  quality gate=PASS

Staging deploy:
  build=b125 from c125
  authz regression tests=PASS

Production:
  currently b120 (not b125)
~~~

Do not use c125 analysis to conclude production b120 is fixed. If the bug still exists in the older production build, the **deployment/release** backlog must stay open. When promoting b125, verify artifact provenance, environment, config, and risk-based tests.

### 11.6. Policy manifest separating the three axes

~~~yaml
# ACADEMIC MODEL, not sonar-project.properties.
project:
  key: training-reports-api
  repository: example/reports-api
  expected_modules: [report-api, report-core, report-db]
analysis:
  branch_or_pr_mode: "<SUPPORTED_MODE>"
  source_revision: "<COMMIT_SHA>"
  sources:
    - src/main/java
    - src/main/resources
  tests:
    - src/test/java
  source_exclusions: []
  coverage_exclusions: ["**/generated/**"]
new_code:
  definition_kind: "<SUPPORTED_DEFINITION>"
  reference: "<APPROVED_BASELINE>"
quality_gate:
  version: "<GATE_VERSION>"
  required_before_main_merge: true
scan_health:
  verify_effective_scope: true
  verify_expected_modules: true
  verify_background_processing: true
  missing_evidence_is_not_pass: true
security:
  no_secrets_in_untrusted_pr_job: true
  keep_original_alert_references: true
~~~

Do not paste this manifest into `sonar-project.properties` expecting the scanner to parse it. Field names here serve to **explicitly record an architectural decision**; real implementation maps into SonarQube UI, scanner properties, and CI runners.

## 12. Troubleshooting common issues

### 12.1. Green quality gate yet known vulnerability is missing

Possibilities:

- File/group containing the bug lies outside **sonar.sources**.
- **sonar.exclusions** or UI exclusions drop an entire directory.
- Wrong branch/PR context; scan ran on a different commit.
- Quality profile lacks a rule detecting that pattern.
- Language analyzer does not process that file type or skipped the file.
- Java bytecode/build missing; partial/failed scan.
- Bug sits in **overall code** while quality gate only checks new code.
- Flaw is business logic requiring integration/DAST, not detectable by SonarQube rules.

Action: compare expected scope against indexed files, check effective settings, build logs, revision, quality profile, and new-code definition. **Do not "fix" by arbitrarily raising severity on unrelated rules.**

### 12.2. Branch analysis errors or does not appear

Check:

1. Does edition/plan/version support **branch analysis**?
2. Did pipeline pass valid branch parameters or did CI autodetection succeed?
3. Are project key and token permissions valid?
4. Is checkout at the intended branch SHA?
5. Is there confusion between **sonar.branch.name** and **sonar.pullrequest.***?
6. Was the branch created/visible in the product or running in an unsupported mode?

Do not "fix" by removing branch parameters and writing feature results into main, as that corrupts main history.

### 12.3. PR lacks decoration despite scanner reporting success

Check:

- Actual PR support and entitlement.
- VCS/CI integration and repository binding.
- Correct PR key, target branch, and source branch.
- Publisher token/permissions and event (especially fork PRs).
- Whether the server finished processing the report to a final state.
- Whether source paths and commit match the current PR.
- Whether issues fall under new-code/PR context per active mechanism.

If one condition fails, an alternative report or check summary with links may be used, but **never claim native PR analysis succeeded**.

### 12.4. New-code metrics change without code edits

Check:

- Did the reference branch change or advance with new commits?
- Did Sonar `projectVersion` change, shifting the previous-version anchor?
- Did a number-of-days window slide over time?
- Did the quality profile or analyzer version add rules?
- Was existing code reclassified due to incomplete SCM metadata?
- Did exclusions, coverage imports, or source scope change?
- Was the system migrated/upgraded between two analyses?

Fluctuations do not prove developers introduced more vulnerabilities. For trustworthy trend comparisons, preserve metadata of **same scope, same new-code calculation, and same revision/branch context**.

### 12.5. Scanner reports success yet Java source is missing

A typical mistake:

~~~text
Build step:
  mvn package executed in module report-api only

Analysis expected:
  report-api + report-core + report-db

Observed:
  report-core and report-db not analyzed
~~~

Right conclusion: **PARTIAL_COVERAGE** or **FAIL_SCAN** if policy requires all three modules. Wrong conclusion: "Scanner ran successfully, no issues in report-db."

Fix build/reactor command, bytecode/module config, inspect effective properties, rescan, and document module coverage. If a module is genuinely irrelevant, record a **reviewed scope decision**, do not auto-exclude on errors.

### 12.6. Coverage drops or jumps suddenly

Some causes:

- Test scope changed.
- Coverage report from JaCoCo or similar tool was not imported.
- Build job skipped tests.
- `sonar.coverage.exclusions` altered denominator.
- Added/generated files and source roots changed.
- New-code baseline changed.
- Tests failed yet scanner still ran.

In each case, separate **real test changes**, **measurement changes**, and **scope changes**. Coverage rising because files were dropped from the denominator is not evidence of added tests.

### 12.7. Security hotspot reviewed yet concerns remain

A hotspot marked reviewed by a user does not prove code is properly protected. If review uncovers risk, create/maintain an issue and remediation action per product and org workflow.

Example: A controller uses an ID from the request. Access-control hotspot/review must check **AccessPolicy, principal, object owner, tenant mapping, and negative test cases**. Do not rely solely on "endpoint requires auth" to assume object permissions are right.

### 12.8. Zero issues when a new rule is enabled

Do not look only at issue counts:

1. Was the right **quality profile** applied to the right language and branch/project?
2. Is the rule still active and supported by the current analyzer version?
3. Does source contain a positive fixture confirming the rule works?
4. Do exclusions drop the fixture file or relevant source?
5. Has the analysis background task completed?
6. Are suppressions/reviews or baselines hiding the issue from current view?

An **expected-finding fixture** is a simple way to verify the pipeline detects the intended flaw without scanning out-of-scope systems.

## 13. Protecting CI when configuring scope, branches, and new code

### 13.1. Who can modify which configurations?

| Target | Risk | Suggested control |
|---|---|---|
| sonar.sources/sonar.exclusions | Drops dangerous code from analysis | Security-owner review when scope narrows |
| New-code definition | Shifts baseline, altering new-issue counts | Change review, retain policy/analysis history |
| Quality profile | Disables critical rules | Permission governance and rule-change review |
| Quality gate | Changes blocking thresholds | Owner/approval, audit, and gate testing |
| Branch/PR parameters | Writes results to wrong project/branch | CI metadata from trusted source |
| Build configuration | Fails to extract source or runs dangerous PR code | Build integrity and runner isolation |
| Scanner tokens | Credential leak or forged scan results | Secret store, least privilege, never pass to untrusted jobs |
| Coverage reports | Inaccurate or missing coverage data | Validate reports match revision/module |

**A fail-closed gate is ineffective if a PR can alter exclusions itself and report zero issues.** Protect config integrity and data provenance.

### 13.2. Separate scan health from quality gate

~~~text
SCAN HEALTH CHECK:
  scanner executed
  correct project + branch/PR + revision
  expected modules/files/config indexed
  required rules/profile available
  Java build/bytecode valid
  analysis processed to completion

SONARQUBE QUALITY GATE:
  measures/issues meet policy conditions

RELEASE SECURITY CHECK:
  risk-based SAST/DAST/integration requirements
  vulnerability triage
  artifact/deployment provenance
  exception/approval if allowed
~~~

When the scanner fails and evidence is insufficient, **do not record PASS_SECURITY**. In dev environments or optional checks, policy may **ALLOW_WITH_WARNING** with a verification deadline; before release with an unmet required gate, **HOLD** unless an authorized exception exists. Do not use a UI checkbox to make exceptions default.

### 13.3. Platform-neutral CI model

~~~yaml
# ILLUSTRATIVE MODEL, NOT a runnable workflow.
event: pull_request
inputs:
  expected_repository: example/reports-api
  expected_commit: "<HEAD_SHA>"
  expected_branch_or_pr_context: "<VERIFIED_SUPPORTED_CONTEXT>"
steps:
  - checkout_source_at_expected_revision
  - build_expected_modules
  - collect_test_and_coverage_reports
  - run_sonar_scanner_with_trusted_config
  - verify_scanner_upload_and_background_processing
  - validate_project_branch_scope_and_profiles
  - read_quality_gate_result
  - correlate_sast_findings_with_other_evidence
  - publish_result_without_leaking_secrets
  - enforce_organization_merge_policy
on_invalid_scan: HOLD_IF_REQUIRED
on_confirmed_security_violation: FOLLOW_RISK_POLICY
~~~

In real CI, step names, syntax, and token permissions must be replaced with supported, verified integrations. No universal YAML schema is automatically understood by SonarQube/GitHub/GitLab from this example.

### 13.4. Do not turn the scanner into a fake gate

A broken pipeline:

~~~text
Build module report-api PASS
Scanner scans only report-api and skips report-core
Quality gate PASS because zero new issues in read portion
CI promotes to production
~~~

A more trustworthy pipeline:

~~~text
Expected modules: report-api, report-core, report-db
Actual indexed modules: report-api only
Scan health: FAIL_COVERAGE
Release decision: HOLD
Next action: fix Maven reactor/scanner context, rerun
~~~

Teams must **test missing-module scenarios**, not just happy-path scanner runs. Do not let an incomplete run produce an "everything is safe" state.

## 14. Integrated practice exercise: scope, branches, and new code

### 14.1. Lab environment and conditions

The exercise uses **simulated data** for a three-module `reports-api` system. If your SonarQube lacks branch/PR analysis, **complete the design and read the simulated reports**, do not force unsupported features.

~~~text
Project: training-reports-api
Main branch: main
Expected modules:
  - report-api
  - report-core
  - report-db
Expected config:
  - report-api/src/main/resources/application.yml
Expected test roots:
  - each module has src/test/java per build model
Code revision:
  main = c100
  feature/report-filter = c110
Security-sensitive files:
  report-api/.../ReportController.java
  report-core/.../AccessPolicy.java
  report-db/.../ReportRepository.java
~~~

Safety rules: **do not commit tokens to Git**, do not run scanners against unauthorized projects, and do not run active DAST on production APIs. Treat a report as PASS only when **scope and analyzer state** are understood.

### 14.2. Task A — Distinguish the three configuration layers

For each requirement, identify whether it belongs to **source scope**, **branch/PR context**, or **new-code definition**:

| Requirement | Configuration axis to identify |
|---|---|
| SonarQube should not read the vendor directory | ? |
| Analyze feature/report-filter without overwriting main | ? |
| Quality gate evaluates only issues in new code per policy | ? |
| Attach report to pull request #42 | ? |
| Compute new code relative to release/1.x instead of main | ? |
| Ensure AccessPolicy.java is analyzed | ? |
| Exclude generated DTOs only from coverage calculation | ? |

After classifying, explain why changing **sonar.exclusions** alone cannot replace PR base/target config, and why switching the reference branch does not make the scanner read previously excluded files.

### 14.3. Task B — Inspect a misconfiguration

Given illustrative config:

~~~properties
sonar.projectKey=training-reports-api
sonar.sources=report-api/src/main/java
sonar.tests=report-api/src/test/java
sonar.exclusions=**/security/**,**/repository/**
sonar.coverage.exclusions=**/generated/**
~~~

The real project needs all three modules plus resource configs analyzed. Answer:

1. Which files/modules may be missed?
2. Which exclusion is most dangerous for security findings?
3. Why does excluding **generated** from coverage differ from excluding from analysis?
4. Propose configuration/build approaches covering all three modules.
5. Which data in scanner logs or server confirms the fix?

Do not merely change one path string; address **build reactor, code index, Java binaries, rule profile, and effective settings**.

### 14.4. Task C — Choose execution method by product capabilities

Given two hypothetical systems:

~~~text
System A:
  Branch analysis = verified supported
  PR analysis = verified supported
  VCS decoration = configured

System B:
  Branch analysis = not available
  PR analysis = not available
  Main analysis = available
~~~

Design workflows for **feature branch, PR, and main** on A and B. On B, can you pass `sonar.pullrequest.key=42` and expect a PR dashboard? Should feature scans be uploaded to the main project key as if they were main? Propose an alternative PR feedback mechanism without corrupting SonarQube history.

### 14.5. Task D — Read two scanner commands

Suppose branch/PR capabilities are supported. Two commands:

~~~bash
# Command 1: branch context.
sonar-scanner -Dsonar.projectKey=training-reports-api \
  -Dsonar.branch.name=feature/report-filter

# Command 2: PR context.
sonar-scanner -Dsonar.projectKey=training-reports-api \
  -Dsonar.pullrequest.key=42 \
  -Dsonar.pullrequest.branch=feature/report-filter \
  -Dsonar.pullrequest.base=main
~~~

Analyze **differences in identity, baseline, and where results appear**. If the scanner runs on a detached HEAD of `main c100` while passing branch name `feature/report-filter`, is the result valid? What must be verified in checkout?

### 14.6. Task E — Distinguish new-code definitions

Given three hypothetical observations:

~~~text
Definition A: Reference branch main.
Definition B: Previous version 1.4.
Definition C: Number of days = 30.

A bug existed in source since c90, never fixed.
Current PR modifies only a documentation file.
Rule/security quality profile was updated today.
~~~

Explain:

1. If the bug appears in the report for the first time after the rule update, did the PR introduce it?
2. If the 30-day window slides past and the bug leaves new code, is it fixed?
3. If switching reference branch to `release/1.x`, why might new issue counts change?
4. If `projectVersion` is incremented on every pipeline run, how is the previous-version model affected?
5. To compare results meaningfully, what must be pinned besides commit?

### 14.7. Task F — Security hotspot and vulnerability

SonarQube flags a security hotspot in a new controller using an ID from the request. The product owner states the endpoint must:

- Allow **MEMBER_A** to read report RPT-A owned by A.
- Deny **MEMBER_B** reading RPT-A unless shared.
- Never return tenant T1's private data to tenant T2.

Write required security review questions, list **positive/negative tests**, and explain:

- Why a security hotspot is not yet confirmed BOLA?
- Why an HTTP 403 from gateway/WAF does not prove the service checks ownership?
- When are Semgrep/CodeQL or integration/DAST needed for extra evidence?
- When must results record BLOCKED_AUTH/INCONCLUSIVE instead of PASS?

### 14.8. Task G — Calculate coverage in a simple model

Consider **hypothetical** numbers:

| Area | Lines counted in example | Covered lines |
|---|---:|---:|
| API + Security | 150 | 120 |
| Core + DB | 250 | 200 |
| Generated DTO | 100 | 0 |

Calculate:

1. Simulated coverage rate if all three areas sit in the denominator.
2. Simulated rate if Generated DTO is excluded **only from coverage**.
3. How many new tests were added between the two calculations?
4. Can we claim better security coverage because the percentage increased?
5. If Generated DTO contains SQL/query logic executed at runtime, is it reasonable to exclude it **from all analysis** just because it is auto-generated?

**Note:** This data only illustrates denominator changes, not replicating SonarQube's actual coverage/condition coverage formula.

### 14.9. Task H — Analyze two scan runs

~~~text
Run R1:
  revision=c110
  target=feature/report-filter
  scope=3 modules + resources
  new-code reference=main
  vulnerabilities on new code=1
  quality gate=FAIL

Run R2:
  revision=c110 (unchanged)
  target=feature/report-filter
  scope=report-api only
  new-code reference=release/1.x
  vulnerabilities on new code=0
  quality gate=PASS
~~~

Answer:

- Does R2 prove a vulnerability was fixed?
- Which two metadata changes make comparing R1/R2 invalid?
- What must be restored for a fair comparison?
- Should scan health gate PASS for R2 under a "3 modules + resources" policy?
- If code/branch stayed unchanged while quality profile changed, what additional field must be saved for audit?

### 14.10. Task I — CI policy and permissions from forks

A fork PR wants to:

1. Modify `pom.xml` and Java code.
2. Run Maven build so the scanner reads bytecode.
3. Publish SonarQube analysis with a privileged token.
4. Post results onto the PR.

Design the boundaries:

- Which job may **execute PR code**?
- Which job may use **secrets** and with what permissions?
- Could scanner tokens be read by PR scripts/plugins?
- If PR integration is unsupported by the plan, what action is reasonable?
- How do we stop PR authors from editing `sonar.exclusions` to shrink coverage and pass the gate?

### 14.11. Task J — Choose troubleshooting steps

Match each symptom to the priority action:

| Symptom | Action to choose |
|---|---|
| S1: Project report has quality gate PASS yet AccessPolicy.java is unindexed | ? |
| S2: PR #42 lacks decoration, analysis succeeded | ? |
| S3: Issues on new code drop from 10 to 0 despite unchanged code | ? |
| S4: Java scanner errors on missing binaries | ? |
| S5: Feature branch alters the entire main dashboard | ? |
| S6: Coverage jumps from 60 to 90% after excluding a large directory | ? |
| S7: Hotspot marked reviewed yet authz fixture fails | ? |
| S8: CI job uploaded report successfully yet server is still processing | ? |

For each row, assign the appropriate status **PASS / FAIL_SCAN / NEEDS_REVIEW / NEEDS_GATE_RESULT**, without relying on UI colors alone.

## 15. Suggested solutions for the practice exercise

### A — Distinguish source scope, branch/PR, and new code

| Requirement | Primary axis |
|---|---|
| Drop vendor code | **Source scope** (excludable after review) |
| Feature branch does not overwrite main | **Branch analysis context** |
| Quality gate on new code | **New-code definition + quality gate conditions** |
| Report for PR #42 | **PR analysis context** |
| Compare new code with release/1.x | **New-code reference**, if supported |
| AccessPolicy.java included in analysis | **Source scope and file index** |
| Generated DTO excluded only from coverage | **Coverage exclusions**, not source exclusions |

Changing **sonar.exclusions** does not set target branch/PR. Changing reference branch only shifts the comparison baseline, without adding previously excluded files back. Verify all three axes independently.

### B — Fix scope

Pointing only to `report-api/src/main/java` may miss **report-core, report-db, and resources**, including AccessPolicy/ReportRepository/application.yml. Excluding **security** and **repository** directly removes files critical for authorization/SQL findings.

Reasonable approach for multi-module Maven: run build and scanner from the right parent reactor, relying on the build model when possible; if using standalone CLI, configure each source/test root and Java binaries accurately for **all three modules**, including resources. No single `sonar.sources` string is guaranteed across all layouts; inspect **actual indexed files**, scanner logs, profiles, and effective settings before calling PASS.

**sonar.coverage.exclusions=** only affects coverage calculation for matched files, not removing them from all other rules.

### C — Two systems with different capabilities

**System A:** Can use branch analysis for features, PR analysis with exact PR key/branch/base, and main analysis on main; branch/PR context must match checkout and VCS integration.

**System B:** Only use proven SonarQube main analysis; use Semgrep/CodeQL, tests, and PR reporting on supported tools for early feedback. **Do not** pass unsupported PR parameters hoping to generate a dashboard; nor run feature checkouts as main, as it corrupts issue history/baseline.

### D — Read two commands

Command 1 attaches results to the **feature branch**. Command 2 attaches **PR #42 targeting main** context. They are not equivalent in identity or new-code comparison. Passing feature name while actual source checkout sits on **main c100** is invalid metadata; verify **Git SHA/checkout, branch/ref, project key, effective scanner parameters, CI autodetection, and logs**.

### E — New-code baselines

1. A rule update can produce a **first-observed issue** on old code; a docs-only PR did not introduce the bug.
2. Aging out of the 30-day window **is not a fix**; the issue may remain in overall code.
3. Changing reference branch alters code differences between current branch and baseline.
4. Incrementing `projectVersion` on every run destroys the meaning of release/previous-version baselines.
5. Retain **scope, tool/analyzer version, quality profile, new-code definition, baseline branch/version, SCM metadata, and project/branch context**.

### F — Security hotspot

A hotspot only calls for review. Inspect **principal, owner/tenant guards in controller/service/filter, sharing policies, call paths, host/build, and fixtures**. Positive case: MEMBER_A reads allowed RPT-A. Negative case: MEMBER_B or tenant T2 user cannot read RPT-A data. A 403 from WAF may block before object-level authorization; know **which defense layer is verified**.

SAST/Semgrep/CodeQL help read guards/flows; fixture-based integration/API tests establish behavior. If test tokens or fixtures are missing, record **BLOCKED_AUTH/INCONCLUSIVE**, do not declare the API safe.

### G — Illustrative coverage calculation

Assumed total lines = 150 + 250 + 100 = **500**. Covered = 120 + 200 + 0 = **320**. Simulated rate = **320/500 = 64%**.

Excluding Generated DTO from denominator only: **320/(150+250) = 320/400 = 80%**. Between these calculations **zero tests were added**. Do not claim better security coverage just because the percentage rose 16 points; inspect real coverage and security logic scope. Runtime-executed generated code may still need security analysis/controls at its generator source.

### H — Two runs with different scope/baseline

R2 **does not prove** the vulnerability was fixed because the commit is unchanged, while **scope** shrank from three modules to one and **reference branch** changed from main to release/1.x. R2 must **FAIL_COVERAGE** under a policy requiring three modules. For a fair comparison, restore equivalent scope/ruleset/quality profile and new-code definition, holding commit, branch, and scanner version constant. If profile also changed, save profile ID/version, rule set, and change timestamp.

### I — Trust boundary in CI

PR code can execute when Maven runs **plugins, scripts, dependency setup, or tests**. That job must have **low privilege and no unnecessary sensitive deploy/analysis tokens**. When publishing SonarQube analysis, design an approved trust boundary, avoiding pairing untrusted PR builds with broad-privilege tokens.

Without PR-native support, do not invoke it as if supported. Policies/exclusions must be protected from trusted sources, reviewed, and paired with an **expected vs actual scope** check. A trusted publisher only handles validated reports, never executing scripts embedded in untrusted artifacts.

### J — Incident diagnosis

| Case | Priority conclusion/action |
|---|---|
| S1 | **FAIL_SCAN/FAIL_COVERAGE:** verify and restore AccessPolicy.java into indexed scope; green gate is insufficient |
| S2 | **NEEDS_REVIEW:** inspect entitlement, VCS integration, PR metadata, permissions, and mapping; issues may still sit on dashboard |
| S3 | **NEEDS_REVIEW:** check new-code definition, baseline, rule profile, SCM, and exclusions; do not conclude fixed |
| S4 | **FAIL_SCAN:** build bytecode for proper modules, fix sonar.java.binaries, and rescan |
| S5 | **NEEDS_REVIEW + metadata corruption risk:** verify branch support/parameters; restore valid main analysis |
| S6 | **NEEDS_REVIEW:** denominator artificially inflated; inspect coverage exclusions, do not assume more tests |
| S7 | **FAIL_SECURITY/NEEDS_REVIEW per policy:** failing fixture shows permissions need fixing, hotspot review status does not override it |
| S8 | **NEEDS_GATE_RESULT:** must wait for background processing/quality gate verdict before merge/release decisions if required |

### Completion criteria

Learners succeed when they:

- Separately identify **source scope**, **branch/PR context**, and **new-code baseline** for each scenario.
- Never claim branch/PR support when product edition/plan/version is unverified.
- Know how to find **effective analysis scope** and detect missed critical files/modules.
- Distinguish `sonar.exclusions` from coverage/duplication exclusions.
- Understand an issue disappearing from **new code** is not necessarily fixed.
- Never treat an unreviewed security hotspot as a confirmed vulnerability.
- Distinguish successful scanner upload from **completed quality gate evaluation**.
- Know how to protect secrets, trusted policies, and PR builds with untrusted code.
- Produce properly scoped SAST/DAST/integration test plans for authorization flaws.

## 16. Environment-specific SonarQube configuration checklist

### Check permissions and product capabilities

- [ ] Recorded SonarQube Server/Cloud, version, edition/plan, and analyzer/scanner version.
- [ ] Confirmed branch analysis and PR analysis **are genuinely supported**.
- [ ] Without PR support, do not force scanner to pass unsupported parameters.
- [ ] Do not scan feature branches as main to "fake" branch analysis.
- [ ] VCS integration, repo binding, and PR decoration permissions verified where needed.

### Check file scope and build

- [ ] Listed source roots, test roots, production modules, and security configs.
- [ ] Verified critical auth/filter/service/repository files are indexed.
- [ ] `sonar.sources`/`sonar.tests` properties match project base and build tool.
- [ ] Exclusion globs reviewed against **actual file sets** before applying.
- [ ] Do not use source exclusions to hide alerts or beautify metrics.
- [ ] Coverage exclusions and duplication exclusions only alter their respective metrics.
- [ ] Java bytecode/binaries built and mapped accurately per module.
- [ ] Scanner logs free of parse/build warnings dropping mandatory coverage.
- [ ] Expected-vs-actual scope check exists for critical modules.

### Check branch and new-code baseline

- [ ] Scanner checks out exact revision, not merely carrying branch name.
- [ ] Branch mode and PR mode are not mixed within the same analysis.
- [ ] SonarQube main branch accurately identified.
- [ ] Reference branch exists and is appropriately analyzed when used.
- [ ] Project/version/date baselines are meaningful per policy and product support.
- [ ] New-code definition changes reviewed and audit-logged.
- [ ] SCM history/blame sufficient for new-code calculation; shallow checkouts accounted for.
- [ ] Never infer a bug is fixed simply because it aged out of the "new code" window.

### Check quality gate and security

- [ ] Separated scan-health gate from SonarQube quality gate.
- [ ] Quality profile/ruleset verified and protected from unauthorized PR edits.
- [ ] Quality gate conditions aligned with risk policy.
- [ ] Security hotspots have assigned security reviewers and an evaluation workflow.
- [ ] Overall-code backlog has owner/priority/SLA, not hidden by clean-as-you-code.
- [ ] CI waits for or retrieves the **final quality gate result** if gate is required.
- [ ] Never report PASS on scanner error, missing modules, or unfinished background task.
- [ ] Never pass scanner tokens/deploy secrets to untrusted PR jobs.
- [ ] Runtime DAST/integration tests run only in authorized scope with synthetic data.
- [ ] Positive/negative fixtures exist to detect misconfigured scanners/rules/branches.

## 17. Quick decision table

| Observed issue | Do not do | Do |
|---|---|---|
| Want to exclude generated code from coverage | Reflexively exclude from source analysis too | Inspect `sonar.coverage.exclusions` and security scope policy |
| PR does not appear in SonarQube | Write feature branch into main | Verify product support/VCS integration |
| New-code issues drop after baseline change | Call it fixed | Re-compare baseline, scope, and revision |
| Branch analysis rejected | Emulate with unsupported parameters | Use supported workflow or alternative PR feedback method |
| Security hotspot appears | Auto-label confirmed vulnerability | Review code, data, guards, and tests |
| Scanner upload reports success | Promote to release immediately | Confirm processing result and quality gate |
| Quality gate PASS yet missing modules | Declare whole system safe | FAIL_COVERAGE and fix scanner/build scope |
| Coverage rises after excluding files | Report more tests added | Analyze numerator/denominator and source exclusions |
| Fork PR wants scanner token | Supply secret to untrusted build job | Separate trust boundary, reduce privilege, and protect publisher |

## Summary

**"Configuring source scope, branches, and new code according to supported capabilities"** is the discipline of keeping **three coordinates of a SonarQube analysis** accurate: *which files/modules are read*, *which branch/PR/revision results belong to*, and *what counts as new code against which baseline*. If any of the three is wrong, falling issue counts or a green quality gate can be false signals.

In practice, **sonar.sources / sonar.tests / inclusions / exclusions** control analysis scope; **sonar.coverage.exclusions** and **sonar.cpd.exclusions** adjust separate metrics without dropping all security analysis. **Branch/PR analysis** and **new-code definition** modes must be verified against **SonarQube Server/Cloud, version, edition/plan, and integration capabilities**. A new reference branch or time window neither replaces full-module scanning nor proves legacy technical debt has been fixed.

For **DEVSECOPS_SAST_DAST**, SonarQube helps produce quality and source signals alongside Semgrep/CodeQL, while **OWASP ZAP** and authorized integration tests add runtime evidence. Retain exact **code revision, source scope, build/analyzer versions, branch/PR context, baseline, quality profile, and gate processing status**; triage security hotspots and vulnerabilities in context; protect CI tokens; and track backlog outside new code. Good configuration is not what yields the fewest dashboard alerts, but what ensures **results are properly scoped, properly branched, accurately baselined, and auditable**.
