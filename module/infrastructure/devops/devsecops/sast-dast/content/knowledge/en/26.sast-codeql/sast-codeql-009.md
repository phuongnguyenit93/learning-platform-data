# CI Integration and Exporting SARIF Based on Environment Capabilities

## Objectives, Context, and Conditions of Application

**CodeQL** analyzes source code using a program database and security queries. In CI/CD, the question does not stop at “were any alerts found?”: you must prove **source code was extracted properly**, **queries ran completely**, **SARIF results belong to the right commit**, and **the receiving platform has permissions and capability to process that format**. A green workflow run, or a SARIF file with zero alerts, never proves an application is vulnerability-free.

This lesson belongs to the **SAST with CodeQL** chapter, module **DEVSECOPS_SAST_DAST**. The overall goal of the module is to **distinguish SAST from DAST**, select suitable techniques to detect vulnerabilities in **both source code and running applications**, read/verify results, handle false alerts, and integrate checks into **CI/CD** with tools such as **Semgrep, CodeQL, and ZAP**.

The lesson focuses on **integrating CodeQL into pipelines and exporting SARIF when the environment genuinely supports it**, rather than assuming every CI system, language, CLI version, code scanning service, license, or permission level shares identical capabilities.

After this lesson, learners will be able to:

1. Distinguish **CodeQL database creation/extraction**, **query analysis**, **SARIF generation**, **upload/ingestion**, and **PR/release gates** as stages with independent statuses.
2. Choose between **CodeQL workflows on GitHub** and **CodeQL CLI in custom CI**, accounting for permissions, source access, licensing, and environmental limits.
3. Design extraction/builds for **multi-module Java/Spring** and recognize cases where reports export yet some modules remain unanalyzed.
4. Use explicitly versioned **query suites/packs**; record source commits, database identities, rule revisions, and diagnostics.
5. Read the **SARIF 2.1.0** structure, checking locations, rules, code flows, and metadata before uploading or using as evidence.
6. Distinguish **analysis failures**, **coverage gaps**, **raw findings**, **false positives**, **confirmed vulnerabilities**, and **release decisions**.
7. Practice a PoC, test failure paths, and complement CodeQL with Semgrep/ZAP DAST where SAST cannot cover runtime behavior.

> **Scope and safety:** Assess only authorized sources, CI runners, repositories, and test environments. Files, commits, organizations, reports, and command snippets here are **hypothetical**. Do not run Gradle/CodeQL or download query packs in this lesson. Syntax, build modes, SARIF support, code scanning licensing, permissions, and APIs can change; before deployment, cross-check the **CodeQL CLI/GitHub Actions/consumer versions in use**, test on fixtures, and verify proper CodeQL licensing requirements.

## 1. Where Does CodeQL Sit in a DevSecOps Program?

### 1.1. CodeQL Analyzes Source Code, Not HTTP Traffic

**SAST (Static Application Security Testing)** works on source code, syntax, call graphs, data flow, sinks/sources, or appropriate models. CodeQL builds a **code database** representing the program and runs queries to spot suspicious paths, such as data from a request reaching SQL execution or a path traversal sink.

**DAST (Dynamic Application Security Testing)** observes **an actual running application**: status/body/headers, login, cookies, roles/tenants, state, and routes. **ZAP** is a typical tool for this layer.

| Question | CodeQL (SAST) | ZAP/Integration Tests (DAST) |
| --- | --- | --- |
| Does Java code concatenate untrusted data into a query? | Queries/dataflow can detect | May observe runtime errors, subject to reachability |
| Does an API enforce object ownership between tenants A/B? | Can suggest missing guards when modeled; hard to prove all business policies | Controlled tests using A/B identities/fixtures |
| Are live staging security headers correct? | Inferred only from config/source if modeled | Observes runtime headers |
| Does unexercised code still hold a dangerous sink? | Can analyze if code is extracted | Invisible if route is never reached |
| Does the query database miss a Java module? | This is a **SAST coverage failure** | Cannot be offset by saying ZAP passed |
| Did a WAF block the response before reaching the app? | Does not observe live responses | DAST must distinguish WAF denials from app policy |

**Semgrep** is also SAST, with different strengths in rules/patterns/taint depending on its engine. **Do not compare Semgrep and CodeQL alert counts to declare one tool better** when rulesets, source coverage, models, or runtime scopes differ.

### 1.2. Typical Structure of CodeQL Alerts

A raw finding may reference:

- **Query ID/rule ID**: what condition was detected.
- **Source**: where untrusted data originated.
- **Propagation**: which variables, methods, or intermediate data it passed through.
- **Sink**: potentially dangerous operation.
- **Location**: file/line/column, sometimes including code flows or related locations.
- **Severity/level**: signal from the query/producer, **not synonymous with TP or CVSS**.

CodeQL helps reviewers direct code inspection. However, a **query result is a signal requiring verification**: frameworks may have unmodeled sanitizers, guards at other layers, business input constraints, dead code, or generated code that change the conclusion.

### 1.3. Three Distinct CI Goals

| Goal | Check | What Must Be Retained |
| --- | --- | --- |
| **Developer feedback** | New/relevant findings on commit/PR | Rule/location, evidence links, exact diff and base |
| **Security assessment** | Queries across approved scope | Execution, coverage, rule/query revision, SARIF |
| **Release governance** | Findings exceeding policy or gaps? | TP/FP/unknown, exceptions, gate decision, and owners |

A code scanning dashboard can display alerts yet **does not guarantee the workflow performed complete source extraction**. Conversely, a local CLI analysis that finishes while SARIF upload fails still holds valid **local** findings, though ingestion/feedback failed.

## 2. CodeQL Has Multiple Stages: Do Not Collapse Them into One Status

### 2.1. Path Diagram from Source to Security Decision

~~~mermaid
flowchart TD
    A["PR / merge / scheduled CI"] --> B["Checkout source + capture revision"]
    B --> C["Resolve CodeQL CLI/action + query versions"]
    C --> D["Create CodeQL database + extract language/build"]
    D --> E{"Extracted intended modules?"}
    E -->|No| F["EXTRACTION_FAILED / COVERAGE_PARTIAL"]
    E -->|Yes| G["Run approved query packs/suites"]
    G --> H{"Query analysis completed?"}
    H -->|No| I["ANALYSIS_FAILED / PARTIAL"]
    H -->|Yes| J["Generate and validate SARIF"]
    J --> K["Retain SARIF + diagnostics + coverage sidecar"]
    K --> L{"Consumer/upload supported and permitted?"}
    L -->|Yes| M["Upload / code scanning ingestion"]
    L -->|No| N["Store restricted artifact; mark ingestion unavailable"]
    M --> O["Triage + correlate findings + assess release policy"]
    N --> O
    F --> O
    I --> O
    O --> P["Gate with distinct reasons and evidence"]
~~~

Crucially: **the upload stage cannot cure an extraction failure**. If the CodeQL database misses the payments module, a successful SARIF upload does not make results complete.

### 2.2. Seven Logical Statuses to Track Separately

| Stage | Pass Signal | Common Failure/Gap |
| --- | --- | --- |
| **Environment** | Right CLI/action version, permissions, and dependencies | Tool missing, token/registry unavailable |
| **Database creation** | Database has appropriate language extraction | Build fails, missing source/classpath, module skipped |
| **Query resolution** | Pack/suite identified and version verified | Query pack fails to download, wrong dependency/suite |
| **Analysis** | Queries finish, diagnostics valid | Timeout, OOM, query error |
| **Output** | SARIF generated and passes schema validation | Missing/truncated/invalid file |
| **Ingestion** | Host accepts report tied to exact commit | Permission denied, API timeout, wrong ref |
| **Security decision** | Policy evaluates findings/coverage/exceptions | Gate skipped, un-triaged alerts, expired risks |

A result more detailed than the word `success`:

~~~yaml
# Example normalized schema, NOT native CodeQL output.
codeql_assessment:
  run_id: "codeql-pr142-041"
  source_commit: "abc1234"
  cli_version: "approved-and-pinned"
  language: "java-kotlin"
  query_pack_ref: "approved-suite@revision-Q12"
  database:
    status: "COMPLETED_WITH_GAPS"
    expected_modules: ["api", "domain", "payments"]
    extracted_modules: ["api", "domain"]
  analysis:
    status: "COMPLETED"
    raw_findings: 0
  report:
    format: "SARIF 2.1.0"
    integrity: "VALID"
  ingestion:
    status: "COMPLETED"
  security_conclusion: "NO_FINDINGS_IN_EVALUATED_MODULES_ONLY"
  coverage: "PARTIAL"
  release_gate: "REVIEW_REQUIRED"
~~~

**Zero findings ≠ sufficient source analysis ≠ secure application.** The statuses above are **internal contracts for teaching concepts**, not native CodeQL enums.

### 2.3. A Failure Can Coexist with a Real Finding

Example:

~~~text
CodeQL database: extracted api and domain
Query result: SQL injection candidate in api
Payments module: not extracted
SARIF file: valid and uploaded

Correct assessment:
  Finding in api -> keep and triage.
  payments -> unassessed coverage gap.
  upload -> successful ingestion of partial result.
  release -> independent policy decision.
~~~

Do not discard the finding in `api` just because `payments` went unscanned, nor declare `payments` clean because CodeQL produced results in other modules. **Valid** report syntax and **complete** scope must be checked independently.

## 3. Choosing an Integration Method Based on the Real Environment

### 3.1. CodeQL on GitHub vs. Self-Managed CodeQL CLI

Two common approaches:

| Method | What It Usually Does | What Must Be Verified |
| --- | --- | --- |
| **GitHub CodeQL code-scanning workflow** | Actions setup/extract/analyze/upload per GitHub capabilities | License/eligibility, events, permissions, build mode, query config |
| **CodeQL CLI in custom CI** | Self-manage database create/analyze/SARIF and artifacts | CLI access/license, build, suite versions, host importer |
| **Other CI invoking CodeQL CLI** | GitLab/Jenkins/Azure/other runner executes commands | SARIF consumer compatibility, feedback channel, API permissions |
| **Hybrid** | Local analysis with centralized dashboard/issue tracker | Separate local output and remote ingestion states, data handling |

**Not every environment has a code-scanning UI or SARIF upload permissions.** When only CLI execution and artifact storage are allowed, the same principles apply; explicitly **state limitations** rather than assuming PR annotations exist.

### 3.2. Capabilities to Verify by Version and Plan

- Is **CodeQL CLI available and licensed** under organizational terms?
- Can the **GitHub CodeQL Action** run on that repository event/visibility/plan?
- Which **Java/Kotlin** language identifiers, build modes, and query suites are actually supported?
- Does the runner have the right **JDK/Gradle/Maven**, network access, and permissions?
- Is GitHub **code scanning / SARIF upload** available, and does the token have `security-events: write` where needed?
- Do other hosts accept **SARIF** directly, or do they require converting to a custom schema?
- Are PR workflows from forks permitted to access secrets or privileged publish jobs?
- Is there a requirement to use query packs **offline** or avoid sending source to SaaS?

Any untested criterion must be marked `UNKNOWN/NOT_SUPPORTED_IN_TESTED_MODE`, never passed merely by product name.

### 3.3. Choosing Strategy by Pipeline Type

| Event | Primary Goal | Accompanying Conditions |
| --- | --- | --- |
| **Pull request** | Early CodeQL feedback, keeping new high-risk code out of main | Baseline/diff, exact commit, acceptable build cost |
| **Merge/main branch** | Full in-scope repo/app analysis per policy | Database extraction, query suite, SARIF validity |
| **Scheduled scan** | Broader queries, updated rules/queries, and legacy debt | Drift tracking, avoid misblaming PRs |
| **Release candidate** | Aggregate verified SAST/DAST and exceptions | Exact code artifact/deployment |
| **Staging DAST** | ZAP/API integration against running app | AuthN/AuthZ baseline, fixtures, ROE |

Do not call a diff-only PR scan **full repository security**. Never require active DAST to attack production during a PR simply because SAST provides code scanning feedback.

## 4. Preconditions for Java/Spring: Source, Build, Extraction

### 4.1. Why Does CodeQL Need a Code Database?

Before running queries, CodeQL must **extract source code into a database** for a supported language. For a Java/Spring project, this can require:

- Repository checkout at the exact revision; knowing monorepo source roots.
- Appropriate JDK/toolchain for the project.
- Maven/Gradle or matching build tool, dependencies/classpath, and module graph.
- Generated sources/annotation processors where needed for accurate analysis.
- Compatible query/CLI versions and Java/Kotlin extractor support.
- Access to dependency registries, caches, network, and runner resources.

**A SARIF generated after database creation does not guarantee every Java module was extracted.** CI integration must produce **scope evidence**.

### 4.2. Build Modes and Suitability

Modern CodeQL workflows can offer equivalents of **no-build / autobuild / manual build** per language, yet **names, support levels, and limits vary by version/environment**. Never assume every language/build setup supports every mode.

| Option | When Usually Suitable | Risks to Check |
| --- | --- | --- |
| **No-build / none**, where supported | Reduce setup/cost for suitable languages | Missing build-generated info, language/model limits |
| **Autobuild** | Repo with easily recognized build and standard runner | Picks wrong project/toolchain, skips modules |
| **Manual build** | Multi-module, custom Gradle/Maven, code generation | Build cost, credentials, side effects, partial module coverage |
| **Separate databases** | Multi-component/multi-language monorepo | Mapping targets/suites/artifacts, aggregating results properly |

**Manual build** gives high control yet must prove its **extracted scope**. A successful `gradlew assemble` does not guarantee sub-modules outside the task graph were built; conversely, a compile error does not automatically mean the database is completely empty.

### 4.3. Monorepo and Target Inventory Example

~~~text
commerce-platform/
  api/                  Java/Spring REST handlers
  domain/               Java entities and policies
  billing/              Java multi-module library
  payments/             Java payment processor
  web/                  TypeScript SPA
  build.gradle.kts
  settings.gradle.kts
  security/
    codeql-queries/     Reviewed queries (if team has them)
~~~

A scope manifest for CI:

~~~yaml
# Team-defined, not a native CodeQL config.
planned_codeql_scope:
  commit: "abc1234"
  java:
    source_roots: ["api", "domain", "billing", "payments"]
    expected_modules: 4
    build_target: "approved full Java build task"
  typescript:
    source_roots: ["web"]
    expected_modules: 1
    build_target: "appropriate supported language mode"
  exclusions:
    - path: "generated/external"
      approved_by: "security-architecture"
      reason: "third-party generated sources evaluated elsewhere"
~~~

Numbers are illustrative. Teams must separate **source file inventory, extracted database statistics, and applied query scope** rather than assuming “folder exists means it was scanned.”

### 4.4. Signs of Missing Extraction

| Symptom | Possible Cause | How to Investigate |
| --- | --- | --- |
| Database creation succeeds yet few Java files appear | Build command compiled only `api` module | Compare expected modules/compilation units |
| Generated Java sources missing | Annotation processor didn't run or different output path | Check build/extractor diagnostics |
| Kotlin files not modeled as expected | Incompatible language/build mode or extractor version | Check version-specific support matrix |
| Build dependency/classpath error | Registry/network/credentials/JDK | Fix toolchain and test on fixtures |
| Query finds 0 results | Possibly bug-free, or database lacks scope | Check extraction/queries before interpreting |
| Java sources copied outside repo root | Wrong source root/path mapping | Locate where CodeQL collects files |
| Security module skipped by task graph | Build omits module | Add tasks or separate databases per architecture |
| Query runs unusually fast | Suite has few rules or empty database | Compare query count and extraction |

**Do not choose the lightest build merely to keep the pipeline green** if it fails to build an adequate database for security requirements. If scoping PRs down for speed, explicitly disclose that scope.

### 4.5. Mixed Languages Cannot Use “One Java Command” for Everything

In a Java + TypeScript monorepo, verify:

- How the CodeQL action/CLI supports separate language IDs and databases?
- Do Java/Kotlin and JavaScript/TypeScript use different query packs?
- Are generated JSP/templating, dependency scripts, and framework metadata modeled?
- Does multi-language SARIF upload preserve unique categories/automation IDs to avoid collisions?
- What is the **source of truth for languages that must be checked**?

Never conclude from a Java `0 results` report that the TypeScript SPA passed SAST. If TypeScript is outside this CodeQL setup, record `NOT_EVALUATED_BY_CODEQL` and assess it via the right pipeline.

### 4.6. Permissions, Build Side Effects, and Dependency Safety

A Java build in CI can **execute plugins, scripts, and code generators**. For fork PRs, running that build with high-privilege credentials is inherently unsafe. Require:

1. Isolated runners with restricted filesystem/network access.
2. Read-only scoped registry tokens or secure proxy caches.
3. Never exposing production secrets to untrusted source.
4. Pinning/verifying JDK, build tools, action images, and query dependencies where appropriate.
5. Never pasting source/private credentials into public logs.
6. Time/memory limits; preserving diagnostics when builds fail.

An accurate CodeQL query whose extraction leaked a dependency secret **is still an insecure integration**.

## 5. CodeQL CLI Example: Creating a Database, Analyzing, and Exporting SARIF

### 5.1. No Single Command Works Across All Environments

The following **illustrates sequence only**, not a copy-pasteable production CI command:

~~~bash
# HYPOTHETICAL OPERATIONS on an authorized repo and JDK/Gradle.
# Check CLI options, language identifier, and query reference
# against your pinned CodeQL CLI version and build environment.
codeql database create codeql-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew --no-daemon assemble"

mkdir -p reports
codeql database analyze codeql-db \
  "<APPROVED_QUERY_SUITE_OR_PACK>" \
  --format=sarif-latest \
  --output=reports/codeql-results.sarif
~~~

**Points to adapt before real execution:**

- `java-kotlin` and build mode must match the version's support matrix.
- The build command must actually compile all committed Java modules.
- The query reference is a placeholder, not an actual pack file; select a **supported suite/pack** and pin its release/revision.
- `--format=sarif-latest` is a CLI output request; **verify the exact emitted version is accepted by your consumer**.
- The `reports/` directory must exist beforehand and carry proper artifact permissions.
- CLI availability/licensing/tool version and runners must be verified.

Never use `codeql database analyze` to infer **database extraction scope**: analysis operates only on what is already inside the database.

### 5.2. Illustrative Example for Maven

If the project uses Maven, the build command might be:

~~~bash
# ILLUSTRATIVE EXERCISE; review project/tool options.
codeql database create codeql-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests package"
~~~

Do not assume `-DskipTests` fits every project; sometimes tests/generation produce needed sources, and sometimes build plugins perform unintended side effects. **Select a command balancing extraction completeness and safety** based on the real build system.

### 5.3. Retaining Databases, Logs, and Source Revisions

A record for CI:

~~~json
{
  "assessmentId": "codeql-pr142-run041",
  "sourceRevision": "abc1234",
  "cliVersion": "approved-pinned-version",
  "languageId": "java-kotlin",
  "buildMode": "manual",
  "buildCommandRef": "reviewed-ci-build-command",
  "expectedModules": ["api", "domain", "billing", "payments"],
  "extractedModules": ["api", "domain", "billing"],
  "databaseState": "COMPLETED_WITH_GAPS",
  "querySuiteRef": "approved-suite@Q12",
  "queryAnalysisState": "COMPLETED",
  "sarifRef": "restricted-artifact/run041/codeql-results.sarif"
}
~~~

This is a **team-authored metadata sidecar**, not native CodeQL CLI JSON output. If no API exposes `extractedModules`, design an **evidence-collection method** from extraction diagnostics/build/module inventories; never populate completeness merely because exit code was 0.

### 5.4. What to Preserve When Database Creation Fails?

If creation fails, report:

~~~text
Stage: DATABASE_CREATION
Status: FAILED
Reason: build returned nonzero / extractor error
Source commit: abc1234
Language: java-kotlin
Target modules: api, domain, billing, payments
Known completed extraction: only if verified
SARIF: NOT_AVAILABLE / NOT_TRUSTWORTHY
Security conclusion: NOT_EVALUATED_AS_REQUIRED
Owner: build + security tooling
~~~

**Never emit a substitute empty SARIF just to upload something cleanly.** A proper quality gate catches `DATABASE_CREATION_FAILED` before checking finding counts.

### 5.5. CLI Command Succeeds Yet Security Findings Still Exist

CodeQL is an **analysis and reporting tool**, not a final release approver. Depending on CLI/suite, analysis can finish cleanly and emit a SARIF containing alerts while exiting 0 to signify **execution success**. Conversely, non-zero can signal tool/query errors. Therefore:

- Read **exact exit semantics for the command and version**.
- Never treat `exit 0 ⇒ application secure`.
- Never treat `any non-zero ⇒ confirmed vulnerability`.
- Separate **raw analysis findings** from **policy gates**.
- To block pull requests by severity, enforce policies backed by **triage evidence** or platform-supported governance.

### 5.6. Checking Output Formats

For your chosen CLI, verify:

1. Supported format name/flag.
2. Exact SARIF `version` emitted.
3. File exists, parses cleanly, and contains `runs[]`.
4. `tool.driver.name/version`, `ruleId`, and locations are accurate.
5. Paths relative to source root/URI match consumer expectations.
6. Report matches **CI run / commit / language / query pack**.
7. Accompanying logs/sidecars prove coverage and diagnostics.

**Successful SARIF generation does not prove successful upload.** Report both states separately.

## 6. GitHub Actions: CodeQL Workflows in PRs and Main

### 6.1. Using a Setup Matching Permissions and Repository

GitHub offers platform-provided CodeQL workflows/actions. Terms like **default setup**, **advanced setup**, **init**, **autobuild**, and **analyze** represent different automation levels depending on repository and feature versions.

Before enabling:

- Does the repo have **code scanning/CodeQL access** under its plan/visibility/org policy?
- Are the source language and **build mode** supported by the CodeQL action?
- Do PR/fork events carry appropriate permissions to run or upload?
- Is **manual build** required to extract all Java modules?
- Should query suites use built-in suites or custom query packs?
- Are **security-events**/token permissions configured for uploads and status checks?
- Is sending findings/source snippets to the host permitted?

Do not force a GitLab/Jenkins repository to migrate to GitHub if CodeQL CLI and an existing SARIF consumer already satisfy needs; every environment has its own constraints.

### 6.2. GitHub CodeQL Workflow Diagram

~~~mermaid
flowchart LR
    PR["PR or push"] --> C["Checkout repo and record source ref"]
    C --> I["CodeQL init/setup"]
    I --> B["Autobuild or reviewed manual build"]
    B --> A["Analyze approved query suites"]
    A --> R["SARIF + diagnostics + code-scanning upload"]
    R --> F["Code scanning alerts / PR feedback if enabled"]
    R --> Q["Independent assessment quality gate"]
    F --> D["Triage, exceptions, remediation"]
    Q --> D
~~~

**Do not rely solely on the code scanning UI** to know Java extraction is complete. Add **module inventories/diagnostics** and policies covering unevaluated portions.

### 6.3. Reference YAML Workflow, Not Yet Production-Ready

~~~yaml
# HYPOTHETICAL: replace ACTION_SHA and build config with verified values.
# Check codeql-action version/plan/event permissions before running.
name: CodeQL SAST example
on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read
  security-events: write

jobs:
  codeql:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@ACTION_SHA

      - uses: github/codeql-action/init@ACTION_SHA
        with:
          languages: java-kotlin

      - name: Build the reviewed Java modules
        run: |
          ./gradlew --no-daemon assemble

      - uses: github/codeql-action/analyze@ACTION_SHA
~~~

This is a **skeleton illustrating init → build → analyze**, not a complete secure workflow: it lacks real action SHAs, unverified build mode, unpinned queries, separate error/coverage collection, fork PR handling, and retention. Before deployment, consult **CodeQL action major version** docs and current manual/autobuild configuration rules. Never assume `security-events: write` is universally available or safe for all PRs.

### 6.4. Query Suites and Language Matrix

Workflows can configure `queries` or custom config depending on action version:

~~~yaml
# CONCEPTUAL FRAGMENT, NOT AN ACTUAL SUITE PATH.
with:
  languages: java-kotlin
  queries: "<REVIEWED_QUERY_SUITE_OR_CONFIG>"
~~~

A project may select default, security-extended, or custom packs **where supported**. Document rationale around **precision, runtime, coverage, and disabled/enabled queries**; never guess identifiers blindly. An invalid custom query must never cause a pipeline to report “no alerts.”

### 6.5. Permissions and Pull Requests from Forks

A fork PR typically receives restricted tokens/secrets. For code scanning uploads, **`security-events: write`** is sensitive, and behavior differs across events/repositories. Avoid designing workflows that:

- Check out untrusted PR code and run build scripts with admin/high-write tokens.
- Supply org-wide personal access tokens as secrets to every PR.
- Use privileged events without controlling execution boundaries.
- Expose private source or full SARIF in broadly readable artifacts.

If scanning succeeds yet upload is blocked by permissions, record **local analysis outcome** and **INGESTION_FAILED** separately. If a required scan cannot run on forks, policy should record **NOT_EVALUATED_FOR_EVENT**, never auto-marking PASS.

### 6.6. PR Check, Code Scanning Alert, and Required Gate Are Three Separate Things

| Component | What It Can Do | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| **CodeQL analysis job** | Extract/analyze, generate reports | Security policy pass |
| **Code scanning UI** | Display alerts, files/lines/flows | All modules were extracted |
| **PR status/check** | Show workflow success/failure | TP/FP triage and risk acceptance |
| **Branch protection/required check** | Block merge by configured status | True tool coverage if validator is weak |
| **Custom policy gate** | Aggregate coverage, findings, exceptions | Automatic discovery of all vulnerabilities |

A completed GitHub Actions `analyze` step proves **one tool stage finished**, not that “all queries returned negative” or “release is approved.”

### 6.7. When Workflows Have Multiple Languages or a Matrix

A Java + JS repository may use **matrix jobs** for language databases/analyses. Ensure:

- Clear **language/database/query category** per job.
- Do not treat `java-kotlin` pass as overall pass when the JS job fails if policy requires both.
- Collect SARIF/artifacts from **every matrix job**.
- Enforce unique categories and identities when uploading multiple reports.
- Distinguish **CANCELLED/SKIPPED/FAILED** jobs from `no findings`.
- Never reuse outputs from a prior build run after GitHub reruns jobs on a new commit.

A release gate may emit `SAST_PARTIAL` even when CodeQL Java passes if TypeScript is mandatory yet unevaluated.

## 7. GitLab CI/CD, Jenkins, and Pipelines Without GitHub Code Scanning

### 7.1. Do Not Equate Running CodeQL with Code Scanning Entitlements

An organization might host source on GitLab, run CI on Jenkins, and maintain an internal evidence repository. In that case:

1. **Check CodeQL CLI licensing/availability** for the repository and organization.
2. Prepare runners suited for language extraction/builds.
3. Run `codeql database create` and `codeql database analyze` per reviewed versions/commands.
4. Generate **SARIF** where CLI supports it and normalize execution/coverage metadata.
5. Store SARIF in **restricted CI artifacts** or import into a **supported** consumer.
6. If feeding an issue tracker/AppSec manager, build an adapter with clear schema/owner/dedup rules.
7. Enforce gates through custom policies rather than assuming the host blocks merges automatically.

Running CodeQL **does not** mean every SaaS/CI can ingest CodeQL SARIF natively. Code Scanning is a distinct service with repository, API, role, and plan requirements.

### 7.2. GitLab CI: Skeleton for Collecting SARIF and Evaluating

~~~yaml
# ARCHITECTURAL SKELETON; scripts and image must be implemented/reviewed.
# Not a tested job nor a grant of CodeQL licensing.
stages: [codeql, assess]

codeql_scan:
  stage: codeql
  image: "<REVIEWED_CODEQL_RUNNER_IMAGE>"
  script:
    - scripts/ci/run-codeql-with-metadata.sh
  artifacts:
    when: always
    paths:
      - restricted-reports/codeql/

codeql_quality_gate:
  stage: assess
  script:
    - scripts/ci/validate-codeql-assessment.sh
    - scripts/ci/evaluate-security-policy.sh
~~~

This is **pseudoconfig with placeholders**. A failing upstream job can prevent downstream jobs from running under GitLab `stages/rules/needs/when` semantics. Implementations must guarantee **validators and artifact collectors still run to emit a failure state**, never allowing merges because the gate was skipped.

**GitLab Security Report UI** may require its **own report schema**. Never rename SARIF to `gl-sast-report.json` pretending integration works; verify **CodeQL SARIF importers/converters** and GitLab version/plan requirements. If no importer exists, use **generic artifacts + external triage** and document the limitation.

### 7.3. Jenkins

A Jenkins Pipeline can invoke CodeQL CLI and archive SARIF:

~~~groovy
// SKELETON, not a standalone executable Jenkinsfile.
pipeline {
    agent { label 'reviewed-isolated-agent' }
    stages {
        stage('CodeQL assessment') {
            steps {
                sh 'scripts/ci/run-codeql-with-metadata.sh'
            }
        }
        stage('Security assessment quality') {
            steps {
                sh 'scripts/ci/validate-codeql-assessment.sh'
            }
        }
    }
    post {
        always {
            archiveArtifacts artifacts: 'restricted-reports/codeql/**',
                             allowEmptyArchive: true
        }
    }
}
~~~

**Skeleton limitations:** does not handle running the validator when the scan stage fails, pinning tool images/licenses, secrets, job permissions, or report uploads. `allowEmptyArchive: true` only stops archiving itself from failing on missing files; if a **mandatory report is missing**, the quality gate must **detect and fail**. Never let Jenkins `UNSTABLE/catchError` silently turn into a security PASS.

### 7.4. CI Without SARIF Visualization Can Still Use CodeQL

If the environment only allows:

~~~text
CodeQL CLI
→ SARIF file + run diagnostics
→ restricted artifact store
→ internal normalizer
→ tracker/API notification
→ release gate with evidence
~~~

you can still build a trustworthy SAST program. However, **PR inline annotations/code-scanning view** must be reported `NOT_AVAILABLE` or `NOT_TESTED` if unsupported by the host. **Never describe “SARIF exported” as “PR feedback integrated”** when ingestion/presentation steps are missing.

### 7.5. Conditions a SARIF Adapter Must Check

- Consumer parses **SARIF 2.1.0** within field/file size limits.
- Repository paths, source roots, and commit/branch mappings resolve.
- Multiple `runs` in one SARIF are never ignored.
- Query/rule IDs, messages, locations, code flows, and confidence/severity are preserved where possible.
- Finding dedup/reopen does not rely solely on line numbers.
- Raw CodeQL SARIF is preserved for audit; any lossy conversion is disclosed.
- Upload/parse failures are distinct from CodeQL analyze failures.
- Partial/paginated or errored imports never become “zero findings.”
- Stored artifacts enforce access control, retention, and redaction.

## 8. Query Suites and Packs: Defining Exactly What Is Being Checked

### 8.1. Query Packs Differ from Database Builds

A database can hold many source files while a query suite runs only a few query types. Conversely, a query pack full of rules cannot analyze an **unextracted module**.

~~~text
Code database: What code facts are available?
Query suite: Which properties/vulnerabilities will be checked?
SARIF: Which results were emitted by those queries?
Policy: Which results/gaps require remediation or release hold?
~~~

These are **four questions**, not a single “did CodeQL run?”.

### 8.2. From Built-In Queries to Custom Queries

| Option | When Suitable | Risk |
| --- | --- | --- |
| Built-in/default security suite | Starting baseline checks | Misses business-specific models |
| Security-extended/quality suites where supported | Expand coverage/finding types per policy | Longer runtime, more FPs/triage |
| Custom CodeQL queries | Specialized frameworks/helpers/protocols | Query logic bugs or dependency drift |
| Custom dataflow models | Unrecognized sources/sinks/sanitizers/guards | Wrong models cause FPs/FNs |
| Mixed approved suites | Tailored to threat model | Duplicate rule IDs, reporting overlap |

Never claim “security-extended is always best” or “one suite has zero FPs.” Choose based on **threat models, positive/negative tests, and CI budget**.

### 8.3. Why Must Query Pack Revisions Be Pinned?

Two scans of identical source using different query versions can return different alert counts:

~~~text
Run R1:
  source: abc1234
  query suite: Q12
  CodeQL findings: 8

Run R2:
  source: abc1234
  query suite: Q13
  CodeQL findings: 3

Invalid inference:
  "Five vulnerabilities were fixed."
~~~

Queries may have changed logic, improved sanitizer models, dropped rules, changed scope, or updated parsers/versions. To conclude **fixed**, you need **code changes + retesting with comparable, trustworthy checks**.

### 8.4. Testing Queries/Models with Positive and Negative Fixtures

Java/Spring examples:

| Fixture | Ground Truth / Rationale | Expected Outcome |
| --- | --- | --- |
| `SQL-P01` | Request parameter concatenated into JDBC SQL | Candidate taint path detected |
| `SQL-N01` | JDBC `PreparedStatement` parameter binding | Silent per rule expectation |
| `PATH-P01` | Untrusted path reaching unsafe filesystem sink | Candidate path traversal |
| `PATH-N01` | Normalized path + validated root constraints | Silent if model accurate |
| `AUTH-P01` | Endpoint returns cross-owner object without auth check | CodeQL may flag if query/model supports; integration test verifies |
| `AUTH-N01` | Verified principal + object policy guard | Silent or triaged as FP |
| `SSRF-P01` | Input controls outbound URL to HTTP client | Candidate SSRF |
| `SSRF-N01` | Host allowlist + safe resolver/URL policy | Silent when appropriately modeled |

**Not every built-in CodeQL query is designed to pass all fixtures above.** This is an evaluation exercise for suites/custom models, not a promise that the built-in engine detects every flaw class.

### 8.5. Business Authorization Flaws Require Multiple Checks

CodeQL might observe:

~~~java
@GetMapping("/api/orders/{id}")
public OrderDto getOrder(@PathVariable String id) {
    Order order = repository.findById(id).orElseThrow();
    return mapper.toDto(order);
}
~~~

Yet confirming BOLA requires knowing:

- Which principal did the framework authenticate?
- Does the repository method filter by tenant/owner?
- Do service/policy aspects or row-level security enforce valid guards?
- Is the endpoint routed in deployment?
- Does business sharing policy allow user B to read user A's order?

Thus **a CodeQL query result is a candidate**, while **authorization integration tests or ZAP DAST on test fixtures** provide behavioral evidence. Never assume `findById` is automatically a vulnerability or `no CodeQL finding` means no BOLA exists.

### 8.6. Query Pack Dependencies and Integrity

When fetching external query packs:

- Authenticate sources/registries and permissions.
- Pin/review versions or digests where supported.
- Never let untrusted PRs alter suites to skip detection.
- Record dependency resolution failures.
- Inspect rule ID/sanitizer model changes after upgrades.
- Run fixtures whenever upgrading CLI/query packs.

A query suite that fails to download while an aggregator emits an empty SARIF is a **tool/config failure**, not a clean SAST result.

## 9. SARIF 2.1.0: Reading Map for CodeQL Results

### 9.1. SARIF Is an Interchange Standard for Static Results

**SARIF (Static Analysis Results Interchange Format)** is a standard JSON format representing **static analysis results**. With CodeQL, SARIF carries query findings to code scanning UIs or security finding management systems where supported. One file can contain multiple `runs`, `results`, and scanner metadata.

Distinctions to keep clear:

- **Syntactically valid JSON** is not necessarily **valid SARIF**.
- **Valid SARIF** is not necessarily **accepted by the consumer**.
- **Consumer accepted** does not guarantee **all modules/queries ran**.
- **Zero results** does not guarantee **no vulnerabilities**.

### 9.2. Fields to Understand

| SARIF Field | Practical Meaning | Limitations |
| --- | --- | --- |
| `version` | SARIF format version | Consumer may accept only specific versions |
| `$schema` | Schema URI if emitted by producer | Does not mean already validated |
| `runs[]` | One or more analysis runs | Never ignore the second run |
| `tool.driver` | Tool name/version, rule metadata | Lacks full database scope details |
| `tool.driver.rules[]` | Rule IDs, descriptions, properties | Does not prove all queries executed |
| `results[]` | Emitted findings | Empty can stem from wrong coverage/config |
| `result.ruleId` | Associated query/rule | Rule names can change across versions |
| `result.level` | Producer-assigned result level | Not a TP verdict or CVSS |
| `message.text` | Finding message | Untrusted content; must be escaped |
| `locations[]` | Source paths, lines/regions | Must map to exact commit/root |
| `codeFlows` | Related paths where available | Not every query/result emits them |
| `relatedLocations` | Additional related locations if present | Consumers may render differently |
| `partialFingerprints` | Producer hints for matching across scans | Not an absolute identity |
| `invocations` | Run/diagnostics info if present | Does not guarantee complete extraction evidence |
| `automationDetails` | Producer run/category labels | Avoid collisions across multiple analyses |

A field may be **optional** in SARIF or omitted by a producer. **Inspect actual schemas and outputs**, rather than assuming every key is always present.

### 9.3. Illustrative Simplified SARIF-Shaped Result

~~~json
{
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "CodeQL",
          "version": "example-pinned-version",
          "rules": [
            {
              "id": "example/sql-query",
              "shortDescription": {
                "text": "Potential SQL injection path"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "example/sql-query",
          "level": "warning",
          "message": {
            "text": "Review data reaching dynamic SQL construction."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "api/src/main/java/example/OrderRepository.java"
                },
                "region": {
                  "startLine": 42
                }
              }
            }
          ],
          "codeFlows": [
            {
              "threadFlows": [
                {
                  "locations": [
                    {"location": {"message": {"text": "Input arrives"}}},
                    {"location": {"message": {"text": "Reaches SQL sink"}}}
                  ]
                }
              ]
            }
          ]
        }
      ]
    }
  ]
}
~~~

This is an **illustrative SARIF-shaped sample for reading structure**, not actual CodeQL output; paths, rule IDs, and `codeFlow` locations are abbreviated. Real **consumers/schema validators** may enforce stricter details or constraints. In practice, use **SARIF generated by a tested CLI**, validate against the SARIF schema, and view results in the consumer.

### 9.4. Mapping Source Paths and Commits

A file in the database might appear with paths like:

~~~text
Runner source root:
  /opt/runner/work/commerce-platform/api/src/.../OrderRepository.java

Repository source path:
  api/src/.../OrderRepository.java

PR head:
  abc1234
~~~

If SARIF embeds absolute runner paths or base URIs the consumer misunderstands, annotations miss the code. Ensure you:

1. Verify **repository root/source-root** during scanning.
2. Account for `uri`, `uriBaseId`/`originalUriBaseIds` where emitted.
3. Verify **lines/columns** match the real source revision.
4. Distinguish renamed/generated/submodule/symlinked files.
5. Verify **SARIF belongs to the exact head/merge commit**, avoiding stale reports.
6. For findings outside the PR diff, accept **code-scanning alerts/summaries** instead of forcing inline review comments.

### 9.5. Code Flows Aid Triage Without Self-Proving Exploits

CodeQL can represent `source → propagation → sink` in SARIF. When evaluating:

- Is the source truly controlled by untrusted input?
- Is the call path executable in the deployed configuration?
- Is there an **unmodeled** sanitizer/validator/framework guard?
- Does the sink execute dangerous actions on the tainted value?
- Do data types or business constraints alter exploitability?
- Does the code revision match the report?

Never treat a code flow path as proof of a **remote exploit** before understanding framework/runtime context. For endpoint behavior, pair with dynamic testing in authorized environments.

### 9.6. SARIF Does Not Automatically Carry All Execution/Coverage Metadata

A sidecar should contain:

~~~yaml
# Example internal metadata, not part of native SARIF contract.
codeql_sarif_sidecar:
  assessment_id: "codeql-run-041"
  source_commit: "abc1234"
  database_ref: "restricted/codeql-db-041"
  language: "java-kotlin"
  expected_modules: 4
  extracted_modules: 3
  query_suite_ref: "Q12"
  cli_version: "pinned"
  database_creation: "PARTIAL"
  analysis_execution: "COMPLETED"
  sarif_status: "VALID"
  upload_status: "SUCCEEDED"
  coverage: "PARTIAL"
  conclusion: "DO_NOT_DECLARE_FULL_SOURCE_CLEAN"
~~~

**SARIF `results: []` + `coverage: PARTIAL` cannot declare 4/4 modules secure.** A validly uploaded result can still receive **ASSESSMENT_INCOMPLETE** at the release gate.

## 10. Exporting, Validating, and Uploading SARIF Under Environment Conditions

### 10.1. “CodeQL Exports SARIF” and “Platform Ingests SARIF” Are Two Requirements

| Step | PASS Evidence | What Must Not Be Inferred |
| --- | --- | --- |
| CLI generate | File exists, parses/validates against schema | Findings are visible on PR |
| Upload request | Consumer accepts request/file via API | Commit/line mapping is accurate |
| Ingestion | API/host confirms report processed | Source extraction was complete |
| Code-scanning display | Accurate rule, source/line, code flows if present | Findings are triaged TP/FP |
| Required gate | Security policy evaluates run/gaps properly | App has zero vulnerabilities |

**A real upload test** should include a **positive finding fixture** with known source file/line, not solely an empty SARIF file.

### 10.2. Pre-Upload Verification Chain

~~~text
Read SARIF artifact
  -> exists, nonempty, size within policy
  -> strict JSON parse + SARIF 2.1.0 schema checks
  -> expected runs/tool/rules/source path
  -> source revision and run manifest match
  -> database extraction + query execution statuses acceptable
  -> redact sensitive messages if needed without losing evidence
  -> upload only with authorized credentials
  -> verify host ingestion and location presentation
~~~

**Never upload an empty “placeholder” file when database creation fails.** If inputs are missing, report state is `MISSING` and the assessment is invalid.

### 10.3. GitHub SARIF Upload (When Permitted)

When a pipeline has valid CLI-generated SARIF without using the analyze action's auto-upload, GitHub **may** provide a SARIF upload action/API per code scanning features. Conceptual example:

~~~yaml
# GUIDANCE FRAGMENT: must pin real SHA and verify permissions/event.
permissions:
  contents: read
  security-events: write

steps:
  - uses: github/codeql-action/upload-sarif@PINNED_ACTION_SHA
    with:
      sarif_file: reports/codeql-results.sarif
~~~

**Important caveats:**

- `reports/codeql-results.sarif` must exist, be valid, and match the exact commit/run.
- `security-events: write` is not universally available on all fork PRs/plans.
- Never place privileged tokens in jobs running untrusted PR code without proper trust separation.
- If the **CodeQL analyze action** already uploaded the same report, avoid re-uploading without categories to prevent duplicated analyses.
- If the host lacks code scanning, this is **not** a valid upload route; store restricted artifacts or use another supported consumer.

### 10.4. GitLab and Other Consumers

A product might support a **SARIF viewer** plugin yet require a **proprietary SAST report schema** for merge request security report integration. Hence:

- Never rename `results.sarif` to `gl-sast-report.json` without schema conversion.
- Verify whether an official converter/importer or tested adapter exists.
- Retain the original `.sarif` for review and re-analysis.
- Disclose fields lost during conversion: `codeFlows`, `partialFingerprints`, `relatedLocations`, rule metadata.
- Never treat generic artifact uploads as security report ingestion.

If **MR inline security feedback** is a MUST requirement, a CLI outputting SARIF on a host lacking native importer/permissions needs **an adapter and maintenance budget**, or else must be flagged as a gap.

### 10.5. An Upload Failure Does Not Erase Findings

Example:

~~~yaml
codeql_run:
  source_commit: "abc1234"
  extraction: "COMPLETE"
  queries: "COMPLETED"
  sarif: "VALID"
  raw_findings: 2
  upload:
    status: "FAILED"
    reason: "HTTP_403_NO_PERMISSION"
  assessment_quality: "VALID_LOCALLY"
  feedback_delivery: "INCOMPLETE"
  security_triage: "REVIEW_REQUIRED"
~~~

This is an example record. **Never log “CodeQL found 0”** simply because the GitHub/GitLab UI failed to show alerts. Retain findings and artifacts under strict access controls, fix **API permissions** or approved consumer routes, and retry ingestion within bounded limits.

### 10.6. Minimum Recommended Artifact Store Structure

~~~text
codeql-assessment-041/
  result.sarif           raw analysis report
  execution.json        runner/process exit, time, CLI version
  extraction.json       expected and observed module/build scope
  query-config.json     approved query suite/revisions
  upload-status.json    consumer/attempt status, no secrets
  policy-decision.json  review/allow/block/waiver with reasons
  log-redacted.txt      diagnostics with sensitive data removed
~~~

Filenames represent a **logical model**, not files required to be created in this lesson. In practice, enforce **immutable artifact references, hashes, retention, ACLs, and auditing**, preventing PRs from altering prior scan outputs.

### 10.7. Even an Empty SARIF Needs Positive Controls

When results show zero findings:

1. Query suite revision is accurate.
2. Positive fixtures (in separate rule test suites) **are still detected by the queries**.
3. Build/extraction covered all required modules and source files.
4. SARIF has valid `runs[]` and analysis execution status.
5. Host upload matches the exact commit.
6. No rules were disabled/broken or reports truncated.
7. State a scoped claim: **“No findings within the used query suite across the evaluated scope.”**

Never spin a failing positive control into “improved security” just because the scanner stayed quieter.

## 11. Validity Checks: SARIF, Extraction, and Provenance Are Inseparable

### 11.1. A Hypothetical Problem

A repository has four modules:

~~~text
api
domain
billing
payments
~~~

CI builds a CodeQL database, runs analysis, and gets a valid SARIF with `results: []`. Build logs reveal only `api`, `domain`, and `billing` were extracted. **The accurate statement** is:

> “CodeQL analysis completed across the three confirmed modules with no findings in the applied query suite; `payments` was not evaluated, so the overall system cannot be declared clean.”

**Never** say “0 CodeQL alerts ⇒ release safe” or “CodeQL scanned 100%” from exit codes/SARIF alone.

### 11.2. Scope and Evidence Rules

A validator should compare:

| Planned | Observed | Result |
| --- | --- | --- |
| 4 Java modules expected | 4 extracted, query suite complete | `COMPLETE` for scoped assessment |
| 4 Java modules expected | 3 extracted | `PARTIAL` |
| 4 modules expected | Extraction metadata unreadable | `UNKNOWN`; never assume COMPLETE |
| 4 modules expected | Database creation failed | `FAILED/NOT_EVALUATED` |
| Java + TypeScript repo | Only Java configured | `TS_NOT_EVALUATED` if TS is MUST |
| Full scan required | Only diff scanned | `SCOPE_MISMATCH` |
| Commit B expected | SARIF from commit A | `PROVENANCE_MISMATCH` |

**A rule/DB can succeed technically yet fail the promised scope.** Choose **measurable** coverage criteria rather than estimating from scan duration.

### 11.3. Checking Report Integrity and Schema (Illustrative)

~~~python
# Educational pseudocode. Not a production parser/validator,
# nor a replacement for the official SARIF JSON Schema.
import json
from pathlib import Path

def inspect_sarif(path: str) -> dict:
    p = Path(path)
    if not p.is_file() or p.stat().st_size == 0:
        raise ValueError("SARIF_MISSING_OR_EMPTY")

    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (ValueError, UnicodeError) as exc:
        raise ValueError("SARIF_JSON_INVALID") from exc

    if data.get("version") != "2.1.0":
        raise ValueError("SARIF_UNEXPECTED_VERSION")
    runs = data.get("runs")
    if not isinstance(runs, list) or not runs:
        raise ValueError("SARIF_RUNS_MISSING")
    for run in runs:
        if not isinstance(run.get("tool"), dict):
            raise ValueError("SARIF_TOOL_METADATA_MISSING")
        if not isinstance(run.get("results", []), list):
            raise ValueError("SARIF_RESULTS_NOT_ARRAY")
    return data
~~~

This sample checks only **a few basic fields**, without guarding against oversized files, dangerous nesting, full SARIF schema violations, commit mismatches, or broken source mappings. Real pipelines should use **JSON Schema validation, size bounds, provenance checks, and fixtures**. Never grant release PASS based solely on `inspect_sarif`.

### 11.4. A Validator for Sidecars and Statuses

~~~python
# Fail-closed policy pseudocode on normalized records.
def assessment_quality(assessment: dict) -> list[str]:
    issues = []
    if assessment.get("source_commit") != assessment.get("expected_commit"):
        issues.append("PROVENANCE_MISMATCH")

    if assessment.get("database_creation") != "COMPLETED":
        issues.append("DATABASE_NOT_COMPLETED")

    if assessment.get("query_analysis") != "COMPLETED":
        issues.append("QUERY_ANALYSIS_NOT_COMPLETED")

    if assessment.get("sarif_integrity") != "VALID":
        issues.append("SARIF_INVALID_OR_MISSING")

    if assessment.get("coverage") != "COMPLETE":
        issues.append("SOURCE_COVERAGE_INCOMPLETE")

    return issues
~~~

This illustrates a **strict policy**, not handling cases like “partial with valid findings,” waivers, intentionally skipped items, or multi-language runs. Real implementations must preserve **quality issues** and **security findings** simultaneously rather than returning early on one error and losing others.

### 11.5. The Trap of `results: []`

An anti-pattern:

~~~python
# ANTI-PATTERN — never use to issue a security verdict.
try:
    sarif = json.loads(open("result.sarif").read())
except Exception:
    sarif = {"runs": [{"results": []}]}

if not sarif["runs"][0]["results"]:
    print("Security passed")
~~~

It masks:

- Missing files or invalid JSON.
- Multiple runs (reading only the first run).
- Databases never created/extracted properly.
- Broken query packs or analysis timeouts.
- Source commit mismatches.
- Missing code scanning ingestion.

Proper design **reports explicit errors with causes** and **never defaults results to an empty array**.

### 11.6. SHA, Build Artifact, and Deployment Identity

A PR has `HEAD abc1234`, yet CI may analyze another **synthetic merge commit**. When teams correlate with DAST on staging:

~~~text
PR head: abc1234
Analyzed source: merge-commit-m123 (recorded)
Build image digest: sha256:<recorded-value>
Staging deployment digest: sha256:<observed-value>
ZAP run: DAST-042 on staging revision R8
~~~

Identifiers are placeholders. **Never combine a ZAP staging report from build A with a CodeQL report from build B** to claim release C passed SAST/DAST. Trace the exact source–artifact–runtime chain; if missing, record `PROVENANCE_UNKNOWN`.

## 12. CI Quality Gate and Security Gate Are Two Separate Layers

### 12.1. Defining Valid Evaluation Gates

**Quality gate A — Assessment validity**:

- CLI/query pack versions, permissions, and modes verified.
- Code database extracted required languages/sources/modules.
- Query analysis experienced no unintended timeouts/crashes/skips.
- SARIF file is valid and matches the exact source commit/run.
- Required reports/diagnostics are present.
- Upload/feedback policies satisfied, or recorded separately.

**Quality gate B — Security risk**:

- Any **CONFIRMED** findings exceeding permitted thresholds?
- Do high-confidence **untriaged** alerts require holding/review?
- Do FPs carry evidence/reviewers/expiries?
- Do risk acceptances specify owners/scope/controls/approvals/expiries?
- Are fixes verified by **scans/tests on the exact artifact**?

Never cite a **CodeQL extraction error** as proof “the app has SQL injection”; equally, never use a smoothly running scanner to dismiss a confirmed SQL injection.

### 12.2. Illustrative Decision Table

| Assessment Quality | Findings in Analyzed Scope | Exception | Example Decision |
| --- | --- | --- | --- |
| Complete | No policy-violating findings | Not needed | `ALLOW_IN_EVALUATED_SCOPE` |
| Complete | Open confirmed High/critical | None | `BLOCK_SECURITY` |
| Complete | One urgent unverified alert | None yet | `REVIEW_REQUIRED` |
| Complete | Confirmed finding validly accepted | Yes | `ALLOW_WITH_RISK` if policy permits |
| Partial | No alerts | None | `BLOCK_QUALITY` or `REVIEW` |
| Partial | Confirmed vulnerability | None | `BLOCK_SECURITY_AND_QUALITY` |
| Failed | No usable SARIF | None | `BLOCK_ASSESSMENT` |
| Complete | SARIF from wrong source commit | None | `BLOCK_PROVENANCE` |
| Not scheduled | No report | Unneeded at PR stage | `NOT_EVALUATED_FOR_THIS_EVENT` |
| Failed | Unknown vulnerability status | Approved outage waiver | `WAIVER_APPROVED_WITH_GAP`, never call PASS |

Labels are **examples of a fail-closed policy**, not built-in CodeQL features. Organizations must define thresholds, priorities, exceptions, and approvers.

### 12.3. Why Not Use the CLI Exit Code as the Whole Gate?

A `database analyze` command can return execution success even when SARIF contains findings. Conversely, a query pack resolution failure returns non-zero yet proves nothing about insecure code.

~~~text
Process exit:
  technical command outcome

Database/query quality:
  was the promised analysis performed?

Findings:
  what signals were emitted?

Triage:
  which signals are TP/FP/unknown?

Release:
  what does approved policy require?
~~~

If a gate is merely `if exit == 0: merge`, it **ignores security risk**; if it is merely `if SARIF results.length == 0: merge`, it **ignores scanner failures**.

### 12.4. Multi-Reason Decision Flow

~~~mermaid
flowchart TD
    A["CodeQL assessment received"] --> B{"Correct source and SARIF integrity?"}
    B -->|No| C["QUALITY: invalid provenance/report"]
    B -->|Yes| D{"Database, queries, coverage valid?"}
    D -->|No| E["QUALITY: partial/failed/unknown"]
    D -->|Yes| F["Quality PASS for reviewed scope"]
    C --> G["Aggregate all quality + security reasons"]
    E --> G
    F --> H{"Confirmed findings above threshold?"}
    H -->|Yes| I["SECURITY: block or approved risk acceptance"]
    H -->|No| J{"Urgent unreviewed signals?"}
    J -->|Yes| K["REVIEW_REQUIRED"]
    J -->|No| L["ALLOW_IN_SCOPE"]
    I --> G
    K --> G
    L --> G
    G --> M["Release decision + audit record"]
~~~

If one module is missing while another holds a confirmed finding, both quality and security reasons **must appear together**. Avoid early returns that accidentally hide remediation details.

### 12.5. A Policy Engine Record

~~~yaml
release_assessment:
  build_ref: "build-041"
  source_commit: "abc1234"
  codeql:
    execution: "COMPLETED"
    database_extraction: "PARTIAL"
    query_analysis: "COMPLETED"
    sarif: "VALID"
    upload: "COMPLETED"
    alerts:
      raw: 3
      confirmed_high: 1
      false_positive_reviewed: 1
      needs_investigation: 1
  quality_reasons:
    - "PAYMENTS_MODULE_NOT_EXTRACTED"
  security_reasons:
    - "CONFIRMED_SQL_INJECTION_OPEN"
  decision: "BLOCK"
  owners:
    - "Java build owner"
    - "application remediation owner"
~~~

Key point: `upload: COMPLETED` does **not** override `database_extraction: PARTIAL`. Never write “0 findings” just because the dashboard has not synced.

### 12.6. Risk Acceptance and Scanner Waivers Mean Different Things

**Risk acceptance** applies to a **confirmed vulnerability** accepted by a risk owner with scope/controls/expiry. The technical verdict stays `CONFIRMED`, while remediation is temporarily deferred.

**Scanner coverage waiver** applies when a **mandatory check cannot execute** and the organization allows release under an exception with **unknown** risk, requiring scan restoration and a deadline. It **never** waives an SQL injection confirmed by another scanner.

A sound exception includes **approver, expiry, target artifact, affected scope, compensating controls, and re-review triggers**. An `ignore: true` flag in CI YAML is not an approval.

### 12.7. Closing Findings After Fixes Requires Evidence

A CodeQL finding can vanish because:

- Valid fix; queries re-ran completely.
- Query pack changed/deleted.
- Database missed a module.
- Scanner timed out.
- Suppression/sanitizer model changed.
- SARIF upload failed or an old report was used.

Therefore, `FIXED_VERIFIED` should require:

1. Exact fix commit.
2. Rerun on exact revision/artifact.
3. Complete query suite comparable to prior run, or documented drift.
4. Target source module extracted.
5. Original finding gone under valid analysis due to the code fix, not rule/exclusion changes.
6. Positive vulnerable fixtures still detected.
7. Where runtime behavior applies, appropriate integration/DAST verification.

## 13. Pull Request Feedback: Code Scanning, Annotations, Checks, and Triage

### 13.1. Multiple Channels for Receiving PR Results

| Channel | Benefit | What Must Not Be Assumed |
| --- | --- | --- |
| **CodeQL analysis job** | CI log/process status and diagnostics | Inline security review comments |
| **Code scanning alerts** | Rules/locations/flows, source links, filtering | Every finding is already TP |
| **PR code scanning annotation** | Feedback on code changes when supported | Findings outside diff always show inline |
| **CI check summary** | Overall status, coverage, and action items | All source paths were analyzed |
| **Tracker/AppSec issue** | Owners, triage, SLAs, and fix verification | Ticket closed means app is fixed |

If CodeQL CLI runs on Jenkins and writes SARIF to restricted artifacts, **that is not yet PR code-scanning feedback**. You need a consumer/adapter ingesting reports, mapping commits/lines, and posting checks/comments where permitted.

### 13.2. Why Don't Findings Appear Properly on PRs?

Common causes:

1. SARIF contains **absolute runner paths** failing to map to repo root.
2. Scan used the **base branch** or a synthetic merge commit different from the reviewed commit.
3. Finding lies in a file/line **outside the diff**.
4. Consumer displayed alerts on the default branch without annotating the PR as expected.
5. SARIF upload hit 403/429/schema errors.
6. Query reports filtered out by category/branch or mismatched automation ID.
7. Fork PR lacked execution/upload permissions.
8. Report from an earlier CI attempt was re-ingested.

**No annotation does not mean no finding.** Check raw SARIF, upload logs, the actual code-scanning UI, and source revisions.

### 13.3. A Helpful Check Summary for Developers

~~~text
CodeQL SAST — Pull request #142
Source revision: abc1234 (analyzed commit)
CodeQL CLI/action: approved pinned version
Language: java-kotlin
Database extraction: 4/4 planned Java modules
Query suite: approved-security-Q12
Query execution: COMPLETED
SARIF: VALID, 3 raw findings
Consumer upload: SUCCEEDED
Triage: 1 needs review, 1 confirmed, 1 false positive reviewed
Security gate: BLOCK (one confirmed high finding)
Scope note: SPA TypeScript is assessed in another required job
Evidence: restricted codeql-run-041
~~~

This is a **custom-designed summary**, not default CodeQL Action output. It tells reviewers **what to do next** instead of a bare “scan failed.”

### 13.4. Avoiding Spam and Duplicate Issues

A PR can be updated/rebased repeatedly. A CodeQL finding usually ties to **query ID, location, and code flow**, yet line numbers shift when adding comments or renaming. Opening a new ticket on every scan leads to:

- Multiple tickets for the same root cause.
- Trouble tracking verified fixes/reopens.
- Blaming PR authors for alerts newly revealed by rule updates.

When feeding CodeQL SARIF into a tracker:

~~~text
raw observation = assessment ID + result identity
canonical finding = query ID + asset + semantic location/flow
ticket = remediation task linked to canonical finding(s)
~~~

This is an **identity model**, not a universal hash algorithm. When using producer-supplied `partialFingerprints`, still test **line shifts, renames, duplicate sinks, rule version changes, and reverts**, avoiding merging two distinct vulnerabilities.

### 13.5. New, Existing, and Newly Detected

Example:

~~~text
Run A: main branch, query suite Q12, 5 results
Run B: PR branch, query suite Q12, 6 results
Run C: PR branch, query suite Q13, 9 results
~~~

You cannot claim the PR author introduced all 4 new findings in Run C. Possible reasons:

- Source changed and created new paths.
- Q13 added queries or changed sanitizer models.
- Baseline/main branch was scanned on a different version.
- A new module appeared.
- Fingerprint matching/path mapping changed.

For fair PR feedback, compare **identical query suites/tool versions**, record baseline/source revisions, and separate **newly detected due to rule updates** from mechanical author blame.

### 13.6. When PRs Have No Code Scanning UI

If the environment only has Jenkins or CodeQL CLI, you can:

- Store SARIF + sidecars in an artifact store.
- Generate a summary with **validated counts**.
- Have a bot post **one summary check/status or overview comment**, without copying full source snippets.
- Link to a restricted evidence portal.
- Create review issues when new findings exceed policy.

**Never advertise “GitHub code scanning integration”** when pipelines do not upload to GitHub or lack permissions. Reports must distinguish **scanned**, **SARIF exported**, and **PR feedback delivered**.

## 14. Reading CodeQL Findings from Source to Sink and Classifying TP/FP

### 14.1. What Does a Dataflow Query Describe?

A taint-flow finding typically indicates data can travel from an **untrusted source** to a **dangerous sink** under the current model. It supports review yet does not automatically prove the data is controllable and exploitable at runtime.

Java example:

~~~java
// VULNERABLE FIXTURE: input customerId is a client-sent HTTP value.
String sql = "SELECT * FROM orders WHERE customer_id = '" +
    customerId + "'";
ResultSet rs = statement.executeQuery(sql);
~~~

Queries can detect **untrusted input → SQL concatenation → execution** if framework/sources/sinks are modeled.

### 14.2. An Appropriate Fix

~~~java
String sql = "SELECT * FROM orders WHERE customer_id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, customerId);
    try (ResultSet rs = ps.executeQuery()) {
        // Process result only after authorization checks.
    }
}
~~~

**Prepared statements** mitigate SQL injection here, yet do not check whether the user is allowed to access that order. If the endpoint has BOLA, fix it with **server-side AuthZ** and matching runtime tests.

### 14.3. Missing Source–Sink–Sanitizer Models

| Case | CodeQL Signal | What Reviewer Must Check |
| --- | --- | --- |
| HTTP parameter concatenated into SQL | Candidate SQL injection | Input path to sink, actual query API |
| Framework parameterizes via custom helper | May FP if model missing | Helper source code, negative fixture |
| Input used in filesystem path | Candidate path traversal | Canonicalization, allowlist, root sandbox |
| Input used in outbound HTTP client | Candidate SSRF | Host validation, redirects, DNS/metadata risks |
| Value encoded before DOM sink | May FP or FN by context | Output context, safe encoding |
| Method runs only in disabled profile | Candidate likely unreachable | Deployment/build profile, threat model |
| Authorization guard in another service | BOLA unclear statically | Object/tenant policy tests and data-access guards |

Never mark FP because “we have a WAF” or “nobody exploited it yet.” Guards must protect **the specific vulnerability class**, and evidence must tie to real source/runtime context.

### 14.4. Five Steps to Triage a Result

1. **Identify:** query ID, query pack version, source commit, location, and code flow.
2. **Verify source:** who controls input? What preconditions exist?
3. **Verify sink:** does the dangerous call actually receive unsafe data?
4. **Check mitigations:** are sanitizers/validators/authorization guards in the right order and context?
5. **Verdict and disposition:** `CONFIRMED`, `FALSE_POSITIVE`, `NEEDS_INVESTIGATION`; then decide `REMEDIATE` or `ACCEPTED_RISK` via authorized owners.

Never take `result.level: error` as `CONFIRMED_CRITICAL` without reviewing query semantics and business impact. High-severity rules can still produce FPs.

### 14.5. Technical Verdict Differs from Ticket State

| Technical Verdict | Remediation State | Interpretation |
| --- | --- | --- |
| `CONFIRMED` | `OPEN` | Real bug unfixed |
| `CONFIRMED` | `IN_PROGRESS` | Fix underway |
| `CONFIRMED` | `ACCEPTED_RISK` | Real bug time-bound accepted |
| `FALSE_POSITIVE` | `CLOSED_FP` | Rule match does not represent a bug on that path |
| `NEEDS_INVESTIGATION` | `TRIAGE_PENDING` | Insufficient evidence |
| `CONFIRMED` | `FIX_PENDING_VERIFY` | Fix committed, not yet validly tested |
| `CONFIRMED` | `FIXED_VERIFIED` | Verified on exact artifact/coverage |

A tracker with only `Open/Closed` cannot capture all states; use custom fields or an **AppSec case registry** holding verdicts, risk acceptances, and verification evidence.

### 14.6. Example FP Caused by Parameterization Wrapper

~~~java
// Assume safeQuery() is a wrapper proven to bind parameters.
return safeQuery("SELECT * FROM orders WHERE id = ?", id);
~~~

If the query model does not understand `safeQuery()`, CodeQL may alert on an actually parameterized path. Action plan:

- Read the wrapper's implementation.
- Build a corresponding negative fixture.
- Update CodeQL data extensions/custom models/queries where appropriate.
- Record FP triage with reviewer and scope.
- **Never disable the entire SQL injection query suite** because of one wrapper.

Conversely, a helper named `safeQuery()` that executes string concatenation **is unsafe**. Never conclude FP by method name alone.

### 14.7. Do Not Close Vulnerabilities When Code-Scanning Alerts Vanish

A result may disappear due to a source fix or because a query was disabled, a build skipped, or SARIF upload failed. Close as `FIXED_VERIFIED` only when **valid database extraction and query execution ran on the commit containing the fix**, plus behavioral verification tests when needed.

## 15. Query Packs, Baselines, Fingerprints, and Finding History

### 15.1. Four Change Types to Distinguish

| Change | Observable Effect | How to Record |
| --- | --- | --- |
| **Code fix** | Finding disappears | Verify with identical query scope/valid scan |
| **Query pack update** | Finding counts shift despite unchanged code | Rule/query drift; never auto-mark fixed |
| **Database coverage change** | Findings rise/drop | Coverage delta |
| **Matching logic/fingerprint change** | Issues split or merge | Dedup migration/review |

A dashboard bragging “fixed 50 findings” is wrong if 50 alerts vanished simply because CodeQL stopped extracting a module after a build refactor.

### 15.2. Baselines Across PRs and Full Scans

A system may scan:

- Default branch on schedule.
- PR head/merge commit.
- Release candidate.
- Staging deployment.

CodeQL evaluates only the source in each run. **Baselines** must track:

1. Source versions and parent/merge bases.
2. Query suite + CLI versions.
3. Database extraction scope.
4. Rule exclusions/disables/variants.
5. Finding identity/fingerprint policies.
6. Why an alert is classified “new,” “existing,” “resolved,” or “uncomparable.”

If a new query is enabled on a PR before entering the default baseline, classify it as `NEWLY_DETECTED_BY_QUERY_CHANGE`. Avoid blaming the PR author solely because it surfaced in the PR.

### 15.3. Idempotency When Sending Findings to Issue Trackers

One case can accumulate multiple observations:

~~~yaml
canonical_case:
  id: "SEC-ORDERS-042"
  technical_verdict: "CONFIRMED"
  observations:
    - "CODEQL-RUN-041-RESULT-07"
    - "CODEQL-RUN-043-RESULT-07"
  source:
    repository: "orders-service"
    query_id: "example/sql-injection"
    semantic_sink: "OrderQuery.execute"
  tracker:
    project: "APPSEC"
    issue_key: "APPSEC-1042"
  remediation:
    owner: "orders-team"
    state: "IN_PROGRESS"
~~~

This is an illustrative internal schema. The **same issue** should not open a fresh ticket on every PR rerun, nor should two distinct SQL sinks merge just because they share a query ID.

### 15.4. Handling Renames, Line Shifts, and Reverts

Scenarios to test in a PoC:

- Adding comments above a dangerous block, shifting lines 42 → 49.
- Renaming source files or moving packages.
- Refactoring a wrapper while keeping the root cause.
- Two tainted sinks in the same file.
- Valid fix later reverted, reintroducing the bug.
- Query ID/pack changes altering SARIF fingerprints.
- Missing module temporarily hiding a finding.

**Never use `path + line` as the sole key.** Vendor fingerprints help yet do not guarantee perfect tracking across all renames/flows. Use reconciliation and human review when uncertain.

### 15.5. CodeQL and Semgrep Alerts Sharing a Root Cause

If both Semgrep and CodeQL flag the same SQL concatenation path:

- Retain **raw findings** from both tools.
- Compare sinks, input paths, source commits, and vulnerability semantics.
- After root-cause review, link both to **one canonical case**.
- Never count “two independent vulnerabilities” merely because two scanners fired.
- Nor merge two distinct bugs merely because both carry the title “SQL injection.”

For a confirmed runtime issue from ZAP, retain **DAST evidence** separately; they may link to a shared remediation ticket without deleting runtime proof.

## 16. CI Security: Runners, Source, Reports, and Token Boundaries

### 16.1. A SAST Scanner Needs Sensitive Access

CodeQL reads **source code and compilation artifacts**, potentially seeing secrets inside sources/logs; custom queries and build scripts execute on runners. Permissions to govern:

- Read repository/source.
- Access dependency registries/build tooling.
- Write SARIF uploads/code scanning (if needed).
- Read/write artifact storage.
- Issue tracker or AppSec platform integration.
- CI secrets/configs (when strictly required).

**Never grant every permission to one job for convenience.** Separate scanners, uploaders/normalizers, and gates as needed to protect trust boundaries.

### 16.2. Pull Requests from Forks

A fork PR can alter:

- Java/Gradle build scripts.
- CI YAML workflows or query configs.
- Build plugins/dependencies.
- CodeQL database/build command paths.

If CI builds untrusted code with privileged tokens, attackers may exfiltrate secrets. Enforce:

1. Runner isolation and least-privilege token scopes.
2. Prevent PRs from editing unreviewed policy gates/rulesets and becoming authoritative.
3. Restrict `security-events: write` or equivalent scopes on jobs executing untrusted source.
4. Verify artifact integrity before a privileged publisher consumes it.
5. If assessments cannot run due to event permissions, report `NOT_EVALUATED_FOR_THIS_EVENT`; never escalate tokens just to turn checks green.
6. Treat privileged workflow events/checkout triggers carefully; review trust boundaries for your CI host.

### 16.3. Sensitive Data in SARIF

A SARIF message or code flow can expose:

- Organizational IP via code snippets.
- Hardcoded tokens/private keys detected by queries.
- Sensitive internal names/paths.
- Generated source contents.
- Query error diagnostics exposing environment details.

Before uploading/publishing:

- Redact credentials/PII while keeping **restricted evidence** accessible to authorized reviewers.
- Check whether code-scanning UIs/issue trackers comply with **data residency/retention**.
- Never attach full SARIF to public PR artifacts when policy requires restriction.
- Escape untrusted strings when rendering SARIF messages as HTML/Markdown.
- Apply encryption, access controls, auditing, and retention per policy.
- Test with **dummy secret fixtures**, never real secrets.

### 16.4. Build Dependencies and Query Pack Supply Chain

Untrusted query packs or build plugins altering generated artifacts can skew results. Therefore:

- Pin/review CodeQL CLI/action/query dependencies per policy.
- Audit build plugin sources/permissions and network egress.
- Separate approved query packs from PR changes when threat models require.
- Record query pack revisions in reports.
- Maintain positive fixtures for critical security rules.
- When builds/toolchains change, verify **comparability/reproducibility** before interpreting finding counts.

### 16.5. Never Confuse CI Issues with Application Vulnerabilities

| Issue | Correct Category | Typical Owner |
| --- | --- | --- |
| CodeQL extractor missing classpath | Operational/coverage | Build/tooling |
| SARIF upload 403 | Ingestion/permissions | CI security platform |
| SARIF results invalid JSON | Report integrity | CI/scanner tooling |
| Query pack fails to download | Configuration | Query maintainer |
| Verified SQL taint path | Application vulnerability | App team |
| BOLA on staging fixture | Runtime security defect | API/AppSec |
| Unredacted credential in report | Pipeline security incident | CI/platform/security |

An operational failure can critically impact release assurance, yet **must never be labeled “CodeQL found SQL injection”** if the scanner emitted no such finding.

### 16.6. Principles When a Scanner Is Unavailable

**Fail safely** in pipelines:

- Preserve original filtered logs/exits/diagnostics.
- Retry transient network/access failures finitely per policy.
- Never loop retries endlessly on syntax/build-model errors.
- Never substitute an empty file for missing SARIF.
- Mark quality gates `INCOMPLETE/FAILED` and escalate to owners.
- If release is mandatory, issue a separate **approved, expiring, risk-disclosing waiver**; never claim “CodeQL PASS.”

## 17. Performance and Operations: Balancing Time Against Scope

### 17.1. CodeQL Cost Is More Than Query Duration

Total assessment time can be expressed as:

\[
T_{\text{assessment}}
=T_{\text{setup}}+T_{\text{build/extraction}}
+T_{\text{query-analysis}}+T_{\text{report/ingestion}}
+T_{\text{queue}}.
\]

This is a **time decomposition formula**, not a fixed minute estimate. In Java monorepos, **build/database creation** can dominate; with broad dataflow queries, **analysis memory/time** also demands attention.

Never compare a **full-repo CodeQL security suite** against a **changed-files Semgrep rule subset** and claim CodeQL is slower for identical detection quality. Scope, rules, and runners differ between those measurements.

### 17.2. Metrics to Collect

| Metric | Unit | Purpose |
| --- | --- | --- |
| Database creation duration | Seconds/minutes | Extraction/build cost |
| Query analysis duration | Seconds/minutes | Suite execution cost |
| SARIF generation/upload time | Seconds/minutes | Feedback latency |
| CI queue latency | Seconds/minutes | Runner capacity |
| Peak CPU/RAM/disk | Resources per job | Prevent OOM/disk exhaustion |
| Planned/extracted modules | Ratio against module inventory | Catch coverage drift |
| Query pack resolution success | Successful runs / requested runs | Scanner reliability |
| Valid SARIF ratio | Valid reports / planned reports | Output quality |
| PR feedback delivery | Properly displayed reports / valid reports | Integration health |
| Ingestion lag | Time from analyze to consumer visibility | Developer feedback speed |
| Sampled FP rate | FP / (TP+FP) | Query/model precision in sample |
| Time to verified fix | Confirmed to valid retest | Remediation effectiveness |

**A strong SAST program measures both tool health and detection quality.** A scanner generating valid SARIF 100% of the time can still miss the payments module.

### 17.3. Calculating Ratios with Transparent Denominators

In a month with **hypothetical** data:

- 40 CodeQL analyses requested on PR/main.
- 37 runs completed query analysis technically.
- 34 runs met query execution + database coverage + valid report commitments.
- 32 runs delivered visible PR/code scanning feedback per policy.

\[
\text{Execution success}=\frac{37}{40}\times100\%=92{.}5\%.
\]

\[
\text{Valid assessment rate}=\frac{34}{40}\times100\%=85\%.
\]

\[
\text{Feedback delivery rate}=\frac{32}{40}\times100\%=80\%.
\]

Never report these percentages as **“vulnerability-free rates.”** They measure **scan program reliability**, not absolute source security.

### 17.4. Setting Budgets for PR vs. Full Scans

| Run Type | Goal | Limitations to Disclose |
| --- | --- | --- |
| PR | Early feedback, required checks where suitable | May omit very expensive query suites |
| Main merge | Expanded coverage across primary source | Higher latency and compute cost |
| Scheduled | Query pack reviews, full analysis, security debt inventory | Results not automatically tied to every PR |
| Release | Required results per approved release policy | Must carry exact build provenance |

Never trim query packs or skip modules just to hit a PR SLA while still reporting “full SAST complete.” When using workflow-supported **incremental/cached analysis**, validate **cache keys/versions/scopes/invalidations** before trusting results.

### 17.5. Caching, Report Freshness, and Runner Reuse

Caching cuts dependency download times yet introduces risks:

- Reusing a database from a prior commit.
- Using a query pack at the wrong revision.
- Stale SARIF lingering in the workspace from an earlier attempt.
- Build caching preventing a module from recompiling as expected.
- Reused runners holding tokens/artifacts from prior privileged jobs.

Security results require **immutable run identities, source revisions, database/query cache keys, and integrity checks**. Never fall back to `latest-successful-results.sarif` as evidence when the current scanner fails.

### 17.6. Retries and Timeouts by Stage

| Stage/Error | Retryable? | What Not to Do |
| --- | --- | --- |
| Network timeout downloading CodeQL CLI/query pack | Yes, bounded, version-pinned | Switch to an arbitrary query pack |
| Dependency registry transient 503 | Yes within policy | Grant new production secrets to forks |
| Java build missing classpath | Must fix build, not just retry | Treat incomplete database as complete |
| Invalid query pack syntax | Must fix query | Rerun endlessly |
| Analysis OOM | Tune resources/scope with review | Silently skip expensive queries |
| SARIF upload 429/503 | Yes, bounded backoff/idempotency | Rerun entire scan just to re-upload |
| Invalid SARIF schema | Must fix producer/adapter | Rename JSON to SARIF |
| GitHub feedback lacks 403 permission | Must fix permissions/event architecture | Escalate permissions unconditionally |

**Retries do not erase failed attempt history.** Keep per-attempt statuses and never mix source revisions or rule versions across attempts.

### 17.7. Operational SLAs and Security SLAs Differ

**Scanner reliability incident:** CodeQL fails to extract a Java module after a JDK upgrade. Owned by build/tooling; SLA depends on release impact.

**Application vulnerability:** CodeQL finds a confirmed SQL injection. Owned by the app team; prioritized by severity/business exposure.

Both issues can coexist. Fixing the scanner **does not** fix the vulnerability, and patching the vulnerability **does not** close a coverage gap.

## 18. Runbook: Diagnosing a Failed or Confusing CodeQL CI Job

### Step 1 — Determine Whether the Job Was Scheduled

Check:

- Did the PR/main/scheduled event require CodeQL?
- Why was the workflow skipped/cancelled?
- Did the job check out the exact source commit?
- Is this a **scan not scheduled by policy** or a **required scan that failed to run**?

If CodeQL runs only post-merge rather than on PRs by policy, record `NOT_SCHEDULED_FOR_PR`, not `CODEQL_PASS`. At release time, release policy must verify required results on the exact revision.

### Step 2 — Isolate the Failure Stage

~~~text
ENVIRONMENT_SETUP
  CLI/action missing, permission, download/license

DATABASE_CREATION
  JDK/toolchain, build/extractor/classpath/module

QUERY_RESOLUTION
  Pack/suite dependency, version, configuration

QUERY_ANALYSIS
  Timeout, OOM, query engine/compilation

SARIF_GENERATION
  Write errors, invalid/truncated file

INGESTION
  Host/API/permissions/schema/ref mismatch

POLICY_GATE
  Triage, coverage, exception, branch protection
~~~

Route to the right owner instead of opening a generic `CodeQL Critical Vulnerability` ticket whenever the pipeline turns red.

### Step 3 — Preserve Diagnostics and Source Provenance

An incident record:

~~~yaml
incident:
  assessment_id: "codeql-run-041"
  ci_event: "pull_request"
  source_commit: "abc1234"
  head_base_relation: "recorded-from-ci"
  tool_version: "approved-and-pinned"
  language: "java-kotlin"
  expected_modules: ["api", "domain", "billing", "payments"]
  query_suite: "Q12"
  failed_phase: "DATABASE_CREATION"
  execution_reason: "Build failed while compiling payments"
  raw_artifact_ref: "restricted/ci-run-041"
  secrets_redacted: true
  owner: "java-build-platform"
  security_conclusion: "NOT_EVALUATED_AS_REQUIRED"
~~~

Never copy credentials/HTTP tokens/private keys into incident records. This record is an example, not a real incident.

### Step 4 — Inspect Extraction Before Looking at `results[]`

Ask:

1. Does the database exist and complete cleanly?
2. Are Java/Kotlin language modes supported on the running version?
3. Which tasks did the build command execute?
4. Were all files/modules/security packages extracted?
5. Were generated sources, classpaths, annotation processors, and dependency registries available?
6. Do CLI diagnostics reveal scope-impacting errors/warnings?

Only after answering these should you examine **query results**. An empty SARIF answers none of them.

### Step 5 — Check Which Query Suite Actually Ran

- Did the resolver locate packs/suites at exact revisions?
- Were any queries disabled, skipped, timed out, or OOM'd?
- Did custom queries fail compilation or use outdated models?
- Are there unmodeled framework modules needing supplemental tests?
- Are the query suites in Run A and Run B comparable?

Never mix `query suite Q13` results with a `Q12` baseline and claim issues were fixed.

### Step 6 — Check SARIF and Upload

| Evidence | Appropriate Conclusion |
| --- | --- |
| Missing SARIF file | `REPORT_MISSING` |
| Non-empty file yet invalid JSON/schema | `REPORT_INVALID` |
| Valid SARIF yet wrong commit | `PROVENANCE_MISMATCH` |
| Valid SARIF, zero findings, partial coverage | `NO_FINDINGS_IN_PARTIAL_SCOPE` |
| Valid SARIF, findings >0, upload API 403 | `ANALYSIS_RESULT_PRESERVED / INGESTION_FAILED` |
| Upload 2xx yet alerts mis-map files/lines | `LOCATION_MAPPING_FAILED` |
| All stages completed and right scope | Assessment valid; proceed to triage/policy |

**Do not rerun an entire CodeQL analysis if only the API upload failed** when you already have valid immutable SARIF; retrying the upload is more appropriate. Ensure the report still matches the **current source revision**.

### Step 7 — Triage Findings and Preserve Coverage Gaps

If a candidate SQL injection appears in `api` while `payments` failed extraction:

- Process the `api` finding through TP/FP review.
- Open a **coverage gap issue** for `payments`.
- Never close the `api` vulnerability because the scan was partial.
- Never declare `payments` clean.
- Report both independent reasons to the release gate.

### Step 8 — Fix the Exact Fault Class

- Build failure → fix JDK/Gradle/Maven tasks/credentials/runners.
- Query pack failure → pin/resolve/fix queries.
- Invalid SARIF → fix emitter/adapter or select the right output format.
- Permission denied → fix IAM/plan/event workflow within trust boundaries.
- Tool timeout → measure CPU/RAM/rate/cost and tune with review.
- Security TP → patch app, add regressions, rerun on exact revision.

Never cure extraction failures by suppressing findings; never cure timeouts by disabling security queries without impact assessment.

### Step 9 — Rerun with Comparison

1. Record the original failed run/attempt.
2. Rerun with identical source/query scope, or explicitly document version changes.
3. Verify modules/query pack/report completeness.
4. Diff result IDs/locations; review newly detected vs fixed.
5. For code fixes, run regressions and retest the exact build.
6. Confirm SARIF uploaded to the exact consumer/repository/ref.
7. Update trackers and gates with new evidence rather than rewriting old run history.

### Step 10 — Prevent Recurrence

Evaluate adding:

- Positive/negative fixtures for query packs.
- Module inventory checks for Java monorepos.
- Action/CLI version pins and upgrade tests.
- SARIF schema + path/commit validation.
- Failure-path tests for missing/corrupt artifacts.
- Token rotation and RBAC.
- Runner capacity/queue monitoring.
- Alerts when a module goes unextracted across consecutive runs.

**The ultimate goal is a trustworthy assessment**, not temporarily flipping a red job green.

## 19. CodeQL CI and SARIF Integration PoC: 10 Acceptable Steps

A useful PoC must prove **CodeQL analyzes the right scope, result locations match, consumers accept reports where supported, and all failures are classified**. Never run a tool once and screenshot a dashboard.

### Step 1 — Lock Down Requirements and Authorized Scenarios

~~~yaml
# Manifest describing the PoC, not an executable workflow.
codeql_poc:
  module: "DEVSECOPS_SAST_DAST"
  chapter: "SAST with CodeQL"
  purpose: "CI integration and SARIF export"
  source: "synthetic authorized Java/Spring fixture"
  languages_required: ["java-kotlin"]
  ci_environment: "approved runner"
  host_consumer: "code-scanning UI if available; otherwise restricted SARIF store"
  query_suite: "reviewed pin required"
  run_identity: "commit + CI run ID + query suite revision"
  out_of_scope:
    - "production active scanning"
    - "real customer data and credentials"
  expected_results:
    - "valid database extraction"
    - "valid query execution"
    - "SARIF validated and mapped to source"
    - "execution, coverage and findings classified independently"
~~~

A test environment lacking code-scanning features can achieve **CLI/SARIF export** while reporting `consumer visualization: NOT_AVAILABLE`. That is an **environment limit**, not a scanner finding.

### Step 2 — Prepare Ground-Truth Fixtures

| Fixture | Simulated Code/Behavior | Expected |
| --- | --- | --- |
| `SQL-P01` | Untrusted HTTP parameter concatenated into JDBC SQL | Positive candidate if query supports |
| `SQL-N01` | Parameterized `PreparedStatement` | Negative test if model fits |
| `PATH-P01` | Request path to unsafe file access | Candidate path traversal |
| `PATH-N01` | Validated path constrained to approved base | Negative/reference |
| `SSRF-P01` | User input forms outbound URL | Candidate SSRF if query fits |
| `AUTH-P01` | Endpoint fetches object without guard | Source review + business test; do not assume CodeQL catches |
| `AUTH-N01` | Verified principal with scoped object access | Negative/reference per policy |
| `EXTRACT-P01` | One mandatory Java module fails compilation | Coverage failure expected |
| `SUITE-P01` | Wrong/missing query pack ref | Query resolution failure expected |
| `REPORT-P01` | Truncated SARIF | Invalid report expected |

**Never treat results from a built-in CodeQL suite as absolute ground truth.** Labeled fixtures validate the **actual suite in use**, without claiming CodeQL catches all bug classes.

### Step 3 — Pin Tools and Scope

Record:

~~~text
Repository fixture:
HEAD/base SHA:
CodeQL CLI/action version:
Language ID/build mode:
Java modules and source roots:
JDK/Maven/Gradle versions:
Query packs/suites + revisions:
CI runner image/digest:
Output format/version and path:
SARIF consumer and permissions:
Test accounts/secrets: synthetic only
~~~

If any key version is missing, mark `UNKNOWN`. Never compare runs across different query suites without noting the difference.

### Step 4 — Create Database and Inspect Extraction

~~~bash
# Illustrative command; verify syntax and environment before running.
# Only on authorized fixture repositories.
codeql database create codeql-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew --no-daemon assemble"
~~~

Verify:

- Tool/JDK/build command executed validly.
- Planned modules extracted completely?
- Generated code/annotation processors worked as required?
- Any warnings/partial executions in logs?
- Source revision recorded?

If only 3/4 modules appear, PoC **coverage FAILS/PARTIAL**, even on exit code 0. Never fabricate a `COMPLETE` status just to advance to analysis.

### Step 5 — Run Approved Queries and Export SARIF

~~~bash
# Replace placeholder with a valid, pinned, reviewed pack/suite.
# Create reports/ beforehand and restrict artifact permissions in CI.
mkdir -p reports
codeql database analyze codeql-db \
  "<APPROVED_QUERY_SUITE_OR_PACK>" \
  --format=sarif-latest \
  --output=reports/codeql-results.sarif
~~~

Check **query pack resolution**, per-query errors, analysis status, output size, and format. Never glance at `Done` and ignore diagnostics.

### Step 6 — Validate SARIF Schema, Source, and Code Flows

| Test | Expected |
| --- | --- |
| SARIF JSON parses | `PASS` |
| `version` matches consumer | `PASS` per host requirement |
| `runs[].tool.driver` lists tool/rules | `PASS` |
| Known positive finding appears | `PASS` if suite supports and fixture is right |
| Finding file/line points to right commit | `PASS` |
| Code flow present when query/producer supports | Record actual capability |
| Query severity mapping retains original metadata | `PASS` |
| Report hash/run ID matches source | `PASS` |
| Empty `results[]` with incomplete extraction | `GATE DOES NOT PASS` |

Do not demand `codeFlows` from every CodeQL query. What matters is **never dropping data the producer emitted and reviewers need**.

### Step 7 — Upload and Observe Consumer Where Supported

When GitHub code scanning is the consumer:

1. Use the SARIF upload action/API suited for the feature and event.
2. Verify token scopes and fork PR policies.
3. Reconcile repository/ref/commit and file paths.
4. Open the alert from the positive fixture to verify **rule/file/line**.
5. Do not confuse a code-scanning alert with an **inline PR review comment**.
6. Never upload the same result twice via two paths without distinct categories/dedup.

If CI only supports generic SARIF storage, record `SARIF_EXPORT_PASS, CODE_SCANNING_NOT_AVAILABLE` and test adapters/trackers if required. Never mark `CODE_SCANNING_PASS` without ingestion.

### Step 8 — Controlled Fault Injection

| ID | Fault Injection | Expected |
| --- | --- | --- |
| `F01` | CLI action/command unavailable | `TOOL_SETUP_FAILED` |
| `F02` | JDK/Gradle build fails | `DATABASE_CREATION_FAILED` |
| `F03` | One required module unextracted | `COVERAGE_PARTIAL` |
| `F04` | Invalid query pack path | `QUERY_RESOLUTION_FAILED` |
| `F05` | Query timeout/OOM | `ANALYSIS_FAILED_OR_PARTIAL` |
| `F06` | Missing/empty SARIF | `REPORT_MISSING` |
| `F07` | Invalid JSON SARIF | `REPORT_INVALID` |
| `F08` | SARIF from wrong source revision | `PROVENANCE_MISMATCH` |
| `F09` | Upload API returns 403 | `INGESTION_FAILED`, preserve raw SARIF |
| `F10` | Fork PR token unavailable | Restricted feedback; zero secret leaks |
| `F11` | Wrong code scanning path mapping | `LOCATION_MAPPING_FAILED` |
| `F12` | CI job cancelled before report | `ASSESSMENT_INCOMPLETE` |
| `F13` | Rule pack upgrade removes old finding | `QUERY_DRIFT_REQUIRES_REVIEW` |
| `F14` | Identical finding across two reruns | One canonical case, no duplicate storm |

Inject faults only in **fixtures/sandboxes**. Never tamper with production tools/permissions or break dependency registries to “test for real.”

### Step 9 — Closed-Loop Remediation Verification

1. Positive fixture produces candidate finding.
2. Reviewer confirms source/sink preconditions and marks TP/FP.
3. Developer fixes code and adds appropriate tests.
4. Rerun CodeQL on the **commit containing the fix**.
5. Database/query scope is complete; positive rule fixtures still detect.
6. For runtime/business flaws, add integration/DAST verification on the exact artifact.
7. Canonical issue transitions to `FIXED_VERIFIED` only after evidence.
8. Test reverting on a fixture to verify issue **reopening**.

Never mark `fixed` when query suites are disabled or CodeQL missed a source module.

### Step 10 — Conclude with a PoC Report

~~~text
Use case and protected data:
CodeQL version/runner/build mode:
Source commit and planned modules:
Expected vs extracted coverage:
Query suite, rule revisions:
CLI database/extraction status:
Query analysis status:
SARIF export: PASS/FAIL/NOT_SUPPORTED
SARIF consumer: PASS/FAIL/NOT_AVAILABLE/NOT_TESTED
PR feedback: PASS/FAIL/NOT_AVAILABLE
Known positive/negative fixtures:
Failure-path test IDs and results:
Data/privacy/permission review:
P50/P95 time and resource use:
Triage/dedup/fix verification:
Decision: SELECT/CONDITIONAL/REVIEW/REJECT
Owner and unresolved gaps:
~~~

A good PoC may conclude **CONDITIONAL** when CodeQL analysis works well yet the SARIF consumer needs an extra adapter. State **owners, costs, and acceptance criteria** rather than claiming “fully integrated” prematurely.

## 20. Case Study: SARIF Exports Successfully Yet Payments Module Was Unscanned

### 20.1. Hypothetical Context

Application `commerce-platform` uses Java/Spring:

~~~text
commerce-platform/
  api/
  domain/
  billing/
  payments/
  build.gradle.kts
~~~

CI has:

- CodeQL CLI with approved query suite `Q12`.
- GitHub code scanning enabled on an authorized repository.
- An internal validator script (initially lacking scope verification).
- Policy requiring all **4 Java modules** be evaluated before release.
- AppSec tracker managing confirmed findings and exceptions.

### 20.2. First Scan

~~~text
Run ID: CODEQL-041
Source commit: abc1234
Database create exit: 0
Query analyze exit: 0
SARIF: valid with 0 results
SARIF upload: accepted by consumer
GitHub code scanning: no visible alerts
Original PR check: green

Hidden detail:
  api, domain, billing extracted.
  payments missing because Gradle task graph skipped it.
~~~

Reading only the UI, many conclude “CodeQL found no vulnerabilities.” **That conclusion is unfounded.** Planned vs extracted scope must be established.

### 20.3. An Accurate Record After Adding Validation

~~~yaml
assessment:
  run_id: "CODEQL-041"
  source_commit: "abc1234"
  language: "java-kotlin"
  query_suite: "Q12"
  database:
    technical_execution: "COMPLETED"
    planned_modules: ["api", "domain", "billing", "payments"]
    extracted_modules: ["api", "domain", "billing"]
    coverage: "PARTIAL"
  analysis:
    execution: "COMPLETED"
    raw_results: 0
  sarif:
    validity: "VALID"
    upload: "COMPLETED"
  security_conclusion: "NO_FINDINGS_IN_THREE_EVALUATED_MODULES"
  release_gate:
    decision: "BLOCK_ASSESSMENT_QUALITY"
    reason: "payments module not evaluated"
  owner: "Java build/tooling team"
~~~

**Process success, valid SARIF, and successful upload can coexist with a coverage gap.**

### 20.4. Team Fixes Build/Extraction

The build owner inspects the Gradle task graph, module dependencies, JDK, and CodeQL extraction diagnostics; selects an **approved build task** extracting all 4 modules; and reruns on the **same source revision** and `Q12` for fair comparison.

Never fix this by:

- Marking `payments` excluded despite policy requiring it.
- Generating another empty SARIF.
- Simply disabling the quality gate.
- Tweaking code scanning tokens hoping for more alerts.

### 20.5. Second Scan Uncovers a Finding

~~~text
Run ID: CODEQL-042
Source commit: abc1234
Database: 4/4 modules extracted
Query suite: Q12
Analysis: completed
SARIF: valid with 1 candidate in payments
Upload: successful
Quality gate: pass for planned scope
Security triage: candidate needs investigation
~~~

The new finding surfaced because **that module was previously unanalyzed**, not because the code changed or regressed. Record `NEWLY_DETECTED_AFTER_COVERAGE_REPAIR` instead of blaming a specific PR author.

### 20.6. Reviewer Verifies and Remediates

Suppose the query flagged request data entering SQL string concatenation in `payments`. The reviewer checks:

1. Input source (HTTP/client/tenant).
2. Flow to the actual SQL sink.
3. Any parameter binding/sanitizers/guards.
4. Business exposure and preconditions.
5. Exact query pack/source revision.

If SQL injection is confirmed, the technical verdict is `CONFIRMED` and prioritized per policy. Developers fix it with parameterized queries, add regressions, rerun CodeQL with verified source/extraction, and add integration tests where appropriate.

If the query model was wrong because a wrapper safely parameterizes, record FP with **evidence**, create a negative fixture, and update the model rather than suppressing the whole SQL suite.

### 20.7. Third Run Fails SARIF Upload

Suppose CodeQL succeeds on fix commit `bcd2345`, emitting valid SARIF, yet the upload API returns 403 due to token scope.

~~~yaml
run_id: "CODEQL-043"
source_commit: "bcd2345"
database_extraction: "COMPLETE"
query_analysis: "COMPLETED"
sarif_valid: true
sarif_upload: "FAILED_403"
local_result: "NO_FINDINGS_FOR_REVIEWED_SQL_QUERY"
code_scanning_feedback: "NOT_UPDATED"
release_gate: "DEPENDS_ON_POLICY_AND_FOLLOWUP_VERIFICATION"
~~~

This is an **ingestion error**, neither CodeQL alerting SQL injection nor “CodeQL found nothing because UI is empty.” Keep SARIF in restricted storage, fix workflow/permissions per trust model, and retry upload finitely; never substitute `abc1234`'s report for `bcd2345`.

### 20.8. End-to-End Status Table

| Run | Analysis | Coverage | SARIF | Consumer | Conclusion |
| --- | --- | --- | --- | --- | --- |
| 041 | Completed | 3/4 | Valid, empty | Uploaded | Partial assessment |
| 042 | Completed | 4/4 | Valid, candidate | Uploaded | Triage candidate |
| 043 | Completed | 4/4 | Valid, fix checked | Upload 403 | Local result valid; feedback incomplete |

**Never rewrite Run 041's history into a full success** after fixing. Retain **coverage repair**, **query outcomes**, and **ingestion issues** as distinct operational facts.

### 20.9. Lessons Learned

1. CodeQL cannot detect bugs in **unextracted** code.
2. Valid SARIF does not prove coverage.
3. Code scanning API/UI does not replace extraction diagnostics.
4. Findings appearing after coverage repairs can be **newly detected**, not newly introduced.
5. SAST triage, remediation, and fix verification require revision-accurate evidence.
6. Upload failures do not erase validated local results.
7. Quality gates and security gates should carry **separate reasons and owners**.

## 21. CodeQL CI and SARIF Scenario Exercises

All scenarios below are **hypothetical for learning**. Answer three questions: **(1) How valid was CodeQL's evaluation? (2) What do the SARIF/consumer outputs mean? (3) What are the right gate decision and next diagnostic/fix steps?** Hints follow each scenario.

### Scenario A — Database Creation Does Not Run

CI launches CodeQL CLI yet reports missing JDK and unauthorized build scripts; `codeql database create` fails to produce a database.

**Hint:** `DATABASE_CREATION_FAILED`; zero conclusions about vulnerabilities. Verify JDK/build setup, runner, and permissions, then rerun in an authorized environment. Never generate an empty SARIF to upload.

### Scenario B — Database Exists Yet Misses a Java Module

Monorepo has `payments`, `api`, `domain`, and `billing`; extractor captured only the latter three. SARIF shows `results: []`.

**Hint:** `COVERAGE_PARTIAL`; cannot conclude `payments` is safe. Reconcile task graph/source inventory and logs, fix build/extraction, and retest with the same query suite.

### Scenario C — No-Build Enabled Yet Lacks Needed Dataflow

Team sets build mode `none` for fast PRs; a Java/Kotlin use case is not analyzed as expected.

**Hint:** Check the **support matrix for language/CLI/action versions**, query/extraction diagnostics, and baseline fixtures. If it fails required scope, choose appropriate manual/autobuild or disclose the gap, never claiming CodeQL scanned equivalently to a full build.

### Scenario D — Query Pack Fails to Resolve

Database creates cleanly, yet `codeql database analyze` fails to download the approved query pack revision due to network issues or a bad reference.

**Hint:** `QUERY_RESOLUTION_FAILED`, not `NO_FINDINGS`. Separate transient network errors (bounded retry with version pin) from wrong path/config (requires fix).

### Scenario E — Query Times Out After Some Findings

CodeQL emits one candidate SQL injection in `api`, then OOMs before finishing the entire suite.

**Hint:** Retain the **candidate observation with provenance** for investigation; mark overall assessment `PARTIAL/ANALYSIS_FAILED`. Never discard existing findings or declare remaining queries clean.

### Scenario F — CLI Exits 0 and SARIF Has a High Warning

`codeql database analyze` completes and creates a SARIF result with `level: error`. Pipeline marks PASS solely because process exit code was 0.

**Hint:** Exit code reflects **execution success**, not a security release verdict. Triage finding, severity, and policy; if confirmed above threshold, the gate may BLOCK.

### Scenario G — SARIF `results: []` from a Wrong-Source Run

PR head is `bcd2345`, yet the artifact came from a CI run of commit `abc1234`.

**Hint:** `PROVENANCE_MISMATCH/STALE_REPORT`. Do not use as assurance for PR head; verify unique run ID/source revision/size/hash and rescan the exact target.

### Scenario H — Valid JSON File That Is Not SARIF

A custom script emits JSON `{"alerts":[]}` and names it `codeql.sarif`.

**Hint:** JSON syntax does not satisfy SARIF schema. Must include `version`/`runs`/tool/results per SARIF 2.1.0, validated against consumers; never rename files to trick ingestion.

### Scenario I — Valid SARIF Yet GitHub Upload Returns 403

CodeQL analysis completes and SARIF contains two findings. GitHub action upload fails with 403 due to permissions or event type.

**Hint:** `INGESTION_FAILED`; local findings remain valid if execution/coverage were valid. Check eligibility, token scopes, and fork trust boundaries; retry upload safely without escalating privileges arbitrarily.

### Scenario J — Wrong File/Line in Code-Scanning UI

SARIF points to `/tmp/workspace/src/...`, and annotations fail to reach repository files.

**Hint:** `LOCATION_MAPPING_FAILED`. Normalize `artifactLocation.uri`/source root/commit per schema/host contract and test a positive fixture. Reports still hold useful findings, yet PR feedback fails.

### Scenario K — No Inline Comment on PR

CodeQL uploaded SARIF and code scanning shows an alert, yet no review comment appears on the code line.

**Hint:** **Code scanning alerts** and **inline PR review comments** are distinct features. Check host events/diffs/permissions; if inline comments are a business requirement, build an appropriate adapter or report the feature unsupported, never claiming the scanner found nothing.

### Scenario L — GitLab Generic Artifact Treated as Security Report

Jenkins/GitLab CI stores `results.sarif` as a generic artifact. GitLab dashboard displays no SAST vulnerability report.

**Hint:** Storing artifacts ≠ ingesting **GitLab security report schema**. Requires a compatible importer/converter or external AppSec dashboard; check license/feature version. Never rename SARIF to `gl-sast-report.json`.

### Scenario M — Rule Level Mapped Straight to CVSS

CodeQL SARIF `level: warning` is auto-mapped by a bot to CVSS 9.8, filing a Critical ticket before triage.

**Hint:** SARIF `level` is neither CVSS nor TP. Preserve original rule/severity, apply mapping policy with reviewers and business impact, separating provisional priority from confirmed vulnerabilities.

### Scenario N — Custom Query Causes False Positive

A query flags SQL injection where the app uses a reviewed `safeQuery()` wrapper that properly executes `PreparedStatement`.

**Hint:** Likely a query/model `FALSE_POSITIVE`. Inspect the wrapper, build a negative fixture, update sanitizer/taint models, or narrowly suppress with evidence. Never disable all SQL queries.

### Scenario O — CodeQL Misses BOLA

`GET /api/orders/{id}` lets user B read A's data in an authorized integration test. CodeQL query suite reports nothing.

**Hint:** This is a **business authorization vulnerability** with runtime evidence, likely outside model/query scope. Fix server AuthZ, add integration/DAST tests, and add custom SAST models if useful; never claim `0 CodeQL findings` means zero BOLA.

### Scenario P — Findings Disappear After Query Update

Source code is unchanged, yet Q13 returns 3 alerts where Q12 returned 10.

**Hint:** Compare query pack/CLI/model/scope drift. Never mark 7 findings fixed without code changes and valid retesting. Retain original reports and query revisions.

### Scenario Q — PR Build Scripts Can Read Secrets

A fork repo runs `./gradlew assemble` inside a privileged workflow holding registry/admin tokens.

**Hint:** Violates **untrusted code/privileged runner boundaries**. Run builds in isolated runners, minimize token scopes, separate publishers, and never expose broad credentials merely to run CodeQL analysis.

### Scenario R — CodeQL Query Bundle Altered in PR

A developer edits query config to drop `security-extended` queries, making the PR show zero findings.

**Hint:** Missing policy guard. Pin/review query packs and configs via CODEOWNERS/branch protection or trusted configuration. Shrinking query scope must report `QUERY_SCOPE_CHANGED`, not fixed.

### Scenario S — Double SARIF Upload Creates Duplicated Analyses

The pipeline lets CodeQL's analyze action auto-publish while also calling `upload-sarif` on the same report without distinguishing categories.

**Hint:** Check producer/action behavior and upload strategy. Prevent duplicate entries/conflicts; use a single authoritative publisher or unique categories for distinct analyses, retaining run IDs.

### Scenario T — Two Findings, Same Rule, Same File

CodeQL flags two SQL sinks in the same Java file; tracker deduplication keys only on `queryId+file`, merging them into one ticket.

**Hint:** They may be two distinct vulnerabilities. Use semantic sink/source paths/fingerprints and triage root causes; never deduplicate solely by query/file.

### Scenario U — Line Shift Causes Duplicate Tickets

A comment is added at the top of a file; a finding shifts from line 42 to 48, and a bot opens a new ticket.

**Hint:** Finding identity should not rely solely on `path:line`. Use vendor fingerprints where supported and normalized semantic locations; test moves/renames/reverts.

### Scenario V — CodeQL Alert Vanishes Because Java Module Was Skipped

An SQL injection ticket is open. The next scan skips the buggy module, so code scanning omits the alert. A bot auto-closes the ticket.

**Hint:** **Broken finding lifecycle.** Missing coverage is `NOT_EVALUATED`, not fixed. Keep the ticket open and fix extraction. Close only upon verified fix within full source/query scope.

### Scenario W — Expired Risk Acceptance Still Lets PR Merge

A confirmed finding had risk accepted until a past date; the code scanning UI still shows it dismissed/accepted.

**Hint:** Gates must check an **authoritative risk register with scope, approver, expiry, and controls**, never treating UI dismissals as permanent approvals. Reassess upon expiry.

### Scenario X — Combining CodeQL with ZAP from Wrong Build

CodeQL analyzed commit B, while ZAP scanned staging running commit A's image. A dashboard merges both claiming release B passed SAST/DAST.

**Hint:** `DEPLOYMENT_PROVENANCE_MISMATCH`. Link source commit→build/image digest→deployment→DAST run; never assume two checks apply to the same artifact.

### Scenario Y — CodeQL Report Exposes PII/Secrets in Snippets

The pipeline attaches full SARIF to tickets readable by all developers, exposing a dummy secret found by the scanner.

**Hint:** That is a **data handling defect**. Fix redaction/access controls/evidence references, review retention, and revoke/rotate if a real credential leaked. Never dump raw snippets into public PR comments.

### Scenario Z — Required CodeQL Gate Was Skipped

The CodeQL scan stage failed, preventing the downstream quality gate from running due to `needs/when`, while branch protection checked only another passing job.

**Hint:** The required assessment never completed. Design gates/aggregators to handle `FAILED/SKIPPED/CANCELLED`, forcing `BLOCK_ASSESSMENT_QUALITY` or an authorized exception. Never take “no red status” as safety assurance.

## 22. Checklist Before Declaring CodeQL Integrated with CI/SARIF

### 22.1. Scope and Usage Rights

- [ ] Clearly defined repository, languages, Java/Kotlin modules, source roots, and owners.
- [ ] Valid CodeQL CLI/Action for the repository, license/plan, and CI environment.
- [ ] Not assuming GitHub code scanning/annotations exist on every platform.
- [ ] Distinguished CodeQL SAST from ZAP DAST and business authorization integration tests.
- [ ] Locked down which PR/main/scheduled/release scans are **mandatory** per policy.
- [ ] Recorded expected commit/build/branch, rule/query versions, and scan scope.
- [ ] Positive/negative test fixtures exist to evaluate queries/models.
- [ ] No production credentials or real customer data used in PoCs.

### 22.2. Build and Database Extraction

- [ ] Source checked out at the exact commit actually analyzed.
- [ ] Language identifiers/build modes match versions and support matrix.
- [ ] JDK/Maven/Gradle toolchains match the project.
- [ ] Build commands reviewed and never run privileged scripts on untrusted PRs.
- [ ] Required Java modules/tasks compiled/extracted or equivalent evidence collected.
- [ ] Generated sources/annotation processors/classpath checked.
- [ ] Measurable comparison between expected and extracted modules/files.
- [ ] Build/extraction warnings/errors recorded and classified.
- [ ] `database create` exit 0 never called `COVERAGE_COMPLETE` without evidence.
- [ ] Missing modules raise separate coverage gaps; never ignored by security gates.

### 22.3. Query Packs and Analysis

- [ ] Query suite/pack specified and versions/revisions pinned/recorded.
- [ ] Query pack dependencies resolve cleanly or fail explicitly.
- [ ] Queries finish across planned rules/suites without unapproved silent skips.
- [ ] Resource timeouts/OOMs classified properly.
- [ ] Custom source/sink/sanitizer/guard models backed by positive/negative fixtures.
- [ ] Query updates undergo regression tests and report baseline drift.
- [ ] Scanner execution status separated from raw finding counts.
- [ ] CodeQL finding severity never equated directly with TP/CVSS.
- [ ] Partial analysis statuses never discard validly collected findings.

### 22.4. SARIF and Report Integrity

- [ ] Machine-readable SARIF emitted where CLI and environment support it.
- [ ] `version`/`runs[]`/`tool.driver`/`results[]` satisfy consumer contract.
- [ ] Multi-run files do not drop runs after the first.
- [ ] Query/rule IDs, messages/levels, locations, and `codeFlows` (when present) preserved intact.
- [ ] Source paths and lines/columns map cleanly to repository root and commit.
- [ ] Reports from earlier CI attempts/commits never reused.
- [ ] Empty `results: []` interpreted only after extraction/query validity.
- [ ] Missing/truncated/invalid files trigger `REPORT_INVALID/MISSING`, never zero findings.
- [ ] Metadata sidecar recorded: tool, query suite, source, extraction, diagnostics, scope.
- [ ] Original SARIF and filtered logs stored with hashes/ACLs/retention.
- [ ] Secrets/PII in SARIF messages/snippets never leaked to broad audiences.

### 22.5. CI Integration and Consumers

- [ ] GitHub Actions/GitLab/Jenkins configs tested on real runners or equivalents.
- [ ] Action images/versions/query packs pinned/reviewed.
- [ ] CI tokens/`security-events` permissions strictly scoped.
- [ ] Fork or untrusted-branch PRs handled within trust boundaries.
- [ ] Code scanning/SARIF consumer genuinely supports upload under current plan/version.
- [ ] If GitLab requires a proprietary schema, converter tested or generic artifacts used honestly.
- [ ] Upload failures never interpreted as CodeQL finding nothing.
- [ ] Code scanning UI inspected to verify positive fixture file/line.
- [ ] PR status/checks accurately distinguished from code scanning alerts/inline comments.
- [ ] Same report never uploaded twice across producers lacking correlation.
- [ ] Skipped/cancelled upstream jobs never bypass required gates.
- [ ] Bounded retries/backoff for transient API errors and idempotent ingestion.

### 22.6. Triage, Remediation, and Release Gates

- [ ] Assessment quality gate and security risk gate operate independently.
- [ ] Quality gate checks source commit, extraction, queries, SARIF, diagnostics, and scope.
- [ ] Security gate separates raw candidates, `CONFIRMED`, `FALSE_POSITIVE`, and `NEEDS_INVESTIGATION`.
- [ ] Severity/priority mapping follows policy while preserving original query level.
- [ ] FP decisions carry evidence, reviewer, and review triggers.
- [ ] Risk acceptances specify owners, approvals, scope, controls, and expiry.
- [ ] Scanner outage waivers separated from risk acceptances for real bugs.
- [ ] Partial runs with real findings retain both findings and coverage gaps.
- [ ] Finding ID/dedup never relies solely on file and line number.
- [ ] Bots never auto-close tickets due to missing reports or unexecuted queries.
- [ ] Fix verification tied to exact commit/query suite/source scope.
- [ ] Where bugs involve runtime behavior, integration/DAST tests run with suitable fixtures.
- [ ] Release reports state **what was assessed, what was missed, what was found, and why allow/block/review**.

### 22.7. Operations and Maintenance

- [ ] Timings measured for database create, query analyze, SARIF upload, and queues.
- [ ] Scanner execution success tracked separately from valid coverage success.
- [ ] Consecutive skipped modules, query pack drift, and stale results monitored.
- [ ] Raw artifacts, schema/version metadata, and audit history retained by process.
- [ ] Owners and SLAs assigned for tool/build/ingestion outages.
- [ ] Unit/golden tests cover gates on empty, missing, malformed, and wrong-commit reports.
- [ ] Upgrade plan exists for CodeQL CLI/actions/query packs with fixture regressions.
- [ ] Migration/export plan exists when switching code scanning consumers.
- [ ] Secret revocation workflow ready if CI logs/reports accidentally expose credentials.

## 23. Reference Sources and What to Verify per Environment

The documents below are references to **verify syntax and capabilities for your exact version/environment** before production rollout. Commands in this lesson are illustrative examples and **are not guaranteed to have run or succeeded**:

1. [CodeQL documentation](https://codeql.github.com/docs/) — query concepts, code databases, CLI, and query writing.
2. [CodeQL CLI manual (GitHub Docs)](https://docs.github.com/en/code-security/codeql-cli/codeql-cli-manual) — `database create`, `database analyze`, and per-version command syntax.
3. [CodeQL CLI usage (GitHub Docs)](https://docs.github.com/en/code-security/codeql-cli/using-the-codeql-cli) — CLI/database/query analysis workflows.
4. [CodeQL language support (GitHub Docs)](https://docs.github.com/en/code-security/code-scanning/introduction-to-code-scanning/about-code-scanning-with-codeql) — language guidance and code scanning integration; verify current support matrix.
5. [GitHub CodeQL Action](https://github.com/github/codeql-action) — CodeQL workflow init/analyze/upload integration; pin major version/SHA and review release notes.
6. [GitHub code scanning documentation](https://docs.github.com/en/code-security/code-scanning) — access rights, PR feedback, code scanning alerts, and SARIF.
7. [GitHub — Uploading a SARIF file](https://docs.github.com/en/code-security/code-scanning/integrating-with-code-scanning/uploading-a-sarif-file-to-github) — schema, permissions, repository/ref, and upload behavior.
8. [GitHub Actions workflow syntax](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions) — runner jobs, `permissions`, matrices, and event behavior.
9. [OASIS SARIF v2.1.0 Specification](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — schema, runs, results, locations, `codeFlows`, and fingerprints.
10. [GitLab CI/CD documentation](https://docs.gitlab.com/ci/) — pipelines, artifacts, rules, and runners.
11. [GitLab security scanner integration guidance](https://docs.gitlab.com/development/integrations/secure/) — schema/integration constraints to check by version.
12. [Jenkins Pipeline documentation](https://www.jenkins.io/doc/book/pipeline/) — agents, `archiveArtifacts`, status, and script semantics.
13. [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) — verifying source code and root causes after SAST.
14. [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — security control requirements as ground truth.
15. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — supplementing with DAST for auth, sessions, and runtime behavior.
16. [NIST Secure Software Development Framework, SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) — governing development workflows, security verification, and remediation.

**Never assume**: every CodeQL CLI version supports the same language IDs/build modes, GitHub code scanning exists on every plan, GitLab/Jenkins auto-import SARIF as native vulnerability reports, fork PRs possess upload tokens, or CodeQL SARIF always carries complete extraction diagnostics. Every item must be **tested against your organization's environment** and marked `SUPPORTED / NOT_SUPPORTED / NOT_TESTED / CONDITIONALLY_SUPPORTED`.

## Key Takeaways

**Successful CodeQL CI integration must prove both that “CodeQL analyzed the intended source code” and that “results exported/displayed in the right place under environmental constraints.”** CodeQL builds a **database**, runs **approved queries**, and emits **SARIF** when CLI/workflows support it; hosts display code-scanning alerts only with **matching features, permissions, schemas, and source mappings**. Keep **database extraction, query execution, SARIF integrity, upload/feedback, coverage, finding verdicts, and release gates** distinct. **An empty SARIF does not prove source is safe when modules went unextracted; a successful upload does not cure missing coverage; a failed upload does not erase valid detected findings.** CodeQL surfaces signals in source code, yet business authorization, sessions, and runtime behavior may require **complementary Semgrep rules, integration tests, and authorized ZAP DAST**. Confirm remediation only when fixes are retested on the **exact commit/artifact** with valid queries/coverage, protecting sources/secrets and leaving clear evidence for allow, block, or review decisions.
