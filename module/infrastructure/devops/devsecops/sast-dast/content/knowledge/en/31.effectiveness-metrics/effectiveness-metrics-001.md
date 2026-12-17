# Measuring Coverage of Repositories, Languages, Endpoints, and Roles

A pipeline reporting **“SAST: PASS, DAST: PASS, 0 Critical alerts”** can lead a team to believe the application has been comprehensively tested. However, if CodeQL only analyzes the Java backend and skips the TypeScript frontend, Semgrep accidentally omits a critical module, ZAP only logs into the public page, or the scanner uses a single admin account instead of user roles, that conclusion has **no basis**. What needs to be measured is not only **the number of findings detected**, but first and foremost **what scope has actually been processed by the tools and what evidence has been verified**.

The lesson **“Measuring Coverage of Repositories, Languages, Endpoints, and Roles”** belongs to the chapter **Effectiveness Metrics** in the **DEVSECOPS_SAST_DAST** module. The module's goal is to **distinguish SAST and DAST; read and verify vulnerabilities; and integrate Semgrep, CodeQL, and OWASP ZAP with CI/CD**. This lesson builds an auditable measurement system from independent inventories, scanner outputs, and security tests, helping teams avoid confusing **a tool running successfully** with **critical assets being protected**.

**After this lesson, you will be able to:**

- Define the sets **in-scope**, **eligible**, **excluded-by-policy**, **unsupported**, **not-scanned**, **analyzed**, and **validated** for repositories, files, LOC, languages, endpoints, and identities/roles.
- Calculate and interpret **repository coverage, source-file coverage, analyzed-LOC coverage, language coverage, route-method coverage, authenticated execution coverage, and role/scenario coverage**.
- Distinguish **SAST analysis coverage**, **unit-test line/branch coverage**, **DAST crawling/discovery**, **API schema import**, **successful request execution**, and **security oracle validation**.
- Cross-reference Semgrep, CodeQL, SonarQube, and ZAP without double-counting denominators or turning undetected vulnerabilities into “checked”.
- Build a **role × operation × resource owner × state × tenant** matrix to test API access control, BOLA/IDOR, and BFLA.
- Record **not covered** reasons caused by unsupported scanners, missing access permissions, failed authentication, parser errors, license/CI configuration, missing test data, time budgets, or approved intentional exclusions.
- Set quality gates reflecting **scanner health, coverage floor, risk weighting, discovered/exercised/validated**, and exception lifecycles.
- Track coverage trends against the same baseline and explain fluctuations after changes to builds, rule packs, API inventories, scope, or scanner versions.

> **Safety:** All DAST/authorization testing must target an authorized staging application with synthetic accounts and data, rate limits, and zero impact on other systems. Do not infer permission to scan production or third-party resources from scanner access or license permissions. This document presents processes and examples; it **does not perform actual scans** on any target.

## 1. What Coverage Is and What It Is Not

**Coverage** answers the question: **how many units within the scope to be tested have been processed by a specific check according to observable criteria?**

General definition:

\[
\text{Coverage} = \frac{\text{Number of units meeting the required evidence level}}{\text{Total number of units required to meet that evidence level}}
\times 100\%
\]

You must record the **numerator**, **denominator**, **unit**, **scope**, **evidence level**, **tool/run/build**, and **timestamp**. Without an independent denominator, a 100% rate can be completely meaningless.

### 1.1. Four Core Scopes

| Measurement Axis | Basic Unit | Independent Denominator Source | Example |
|---|---|---|---|
| **Repository** | Repository, module, source file, analyzed LOC | SCM inventory + build/deploy manifest | 7/8 production repos have valid SAST scans |
| **Language** | Language–repository, language–module, files by language | File classification + build metadata | Java analyzed, Kotlin missing build extraction |
| **Endpoint** | Route template + HTTP method, or API operation | OpenAPI + route map + gateway + runtime inventory | GET /invoices/{id} differs from PATCH on the same path |
| **Role** | Role × operation × owner/tenant × state × action | Owner-approved authorization matrix | Viewer A denied reading invoice B |

These axes are related but **do not substitute for one another**: a scanned Java repository may contain endpoints without DAST; an API endpoint seen by a crawler may never have been tested with a viewer account.

### 1.2. Coverage Differs from Finding Counts

| Metric | Answers the Question | Does Not Prove |
|---|---|---|
| **Finding count** | How many results did the tool report? | The tool saw every asset |
| **Severity count** | How many severe issues did the tool classify? | All issues are true positives with zero false negatives |
| **Repository/file coverage** | What source scope was processed? | Every dataflow path was recognized |
| **Language coverage** | Which languages have a valid analyzer? | Every framework/sink has corresponding rules |
| **Endpoint discovery** | Which operations does the scanner know? | Valid requests were sent or security checks ran |
| **Authenticated execution** | Was the handler invoked with a valid identity? | Responses enforce permissions across all roles |
| **Security validation** | Which assertions have expected/observed evidence? | Every vulnerability was found |
| **Unit-test line coverage** | How many executable lines did unit tests run through? | SAST or security testing was performed |

In particular, the **SonarQube coverage metric** is **test coverage** reported from unit/integration tests, not a measure of “how much source SonarQube SAST analyzed”. Use distinct names for the two concepts.

### 1.3. A Valid Report Must State Its Limitations

Instead of:

~~~text
DAST API coverage: 100%
~~~

Write:

~~~text
Target: billing-api staging, build SHA=DEMO-7E2
Inventory: 24 in-scope REST route-method operations
Imported/discovered: 22/24 (91.7%)
Exercised with valid test auth and request shape: 18/24 (75.0%)
Scenarios with verified security oracle: 15/36 (41.7%)
Authenticated roles tested: viewer-A, editor-A, admin-A
Untested roles: viewer-B, support
Excluded by policy: DELETE /payments (alternative test pending)
Scanner: ZAP AF, profile=v3, run=2026-12-07-demo
Result: PARTIAL / COVERAGE_GAP, not a universal security PASS
~~~

The numbers are **hypothetical**. Note that **15/36** has the unit **scenario**, not operations; do not directly compare 41.7% with 75% as if they share the same denominator.

## 2. Multi-Layer Measurement Model: From Inventory to Assurance

~~~mermaid
flowchart LR
    I["Independent inventory"] --> D["Discovered or selected"]
    D --> S["Scanned or executed successfully"]
    S --> V["Validated with checks"]
    V --> R["Risk-based evidence + decision"]
    I --> X["Excluded/unsupported/not-tested ledger"]
    X --> R
~~~

**SAST:**

~~~text
Repository known
  -> repository checked out and scan configured
  -> eligible source enumerated
  -> language parser/extractor succeeds
  -> relevant security rules and paths executed
  -> findings triaged and representative fixtures verified
~~~

**DAST:**

~~~text
API operation known
  -> discovered by crawler or imported schema
  -> valid request reaches handler under test identity
  -> expected security property asserted
  -> evidence recorded and regression retained
~~~

In both chains, **each subsequent level is stricter than the preceding one**. Do not swap label meanings or call imported/parsed “validated”.

### 2.1. Denominator Sources Must Be Independent of the Scanner

If you take the denominator as the number of files the scanner itself discovers, the tool can skip an entire directory and still report **100%**. If you take the endpoint list from the ZAP spider to calculate ZAP discovery coverage, endpoints the spider missed **disappear from the denominator**. The right approach is to build an **inventory outside the scanner**, then compare it against scanner evidence.

### 2.2. No Single Tool Produces “Global Coverage Evidence”

Semgrep may read source files yet lack interprocedural modeling depending on the engine; CodeQL may extract incompletely if the build is incomplete; ZAP may import OpenAPI yet lack authentication; SonarQube may show high test line coverage while omitting generated code. Therefore, final conclusions must be tied to **specific measurements and documented limitations**.

## 3. Identifying Key for a Coverage Measurement Run

An independent measurement run must be described with an identifying key:

~~~yaml
# Internal data model, NOT a native schema of Semgrep/CodeQL/ZAP.
assessment:
  id: "COV-2026-12-07-BILLING-STAGE"
  scopeVersion: "scope-v8"
  inventoryVersion: "inventory-v23"
  repository:
    org: "demo-org"
    name: "billing-api"
    commitSha: "DEMO-SHA-7E2"
    treeDigest: "DEMO-TREE-DIGEST"
    buildProfile: "production"
  target:
    environment: "isolated-staging"
    deploymentDigest: "DEMO-CONTAINER-DIGEST"
    apiSpecVersion: "openapi-v23"
  identity:
    roleMatrixVersion: "authz-matrix-v6"
    testTenantSet: ["tenant-A", "tenant-B"]
  scan:
    semgrepVersion: "RECORD"
    semgrepRulesetHash: "RECORD"
    codeqlCliVersion: "RECORD"
    codeqlQuerySuite: "RECORD"
    zapVersion: "RECORD"
    zapPlanHash: "RECORD"
  controls:
    approvedScope: "RESTRICTED_SCOPE_REF"
    activeScanApproved: true
    dataClassification: "SYNTHETIC_ONLY"
  evidence: "restricted://security/coverage/demo"
~~~

All values above are **placeholders for the lesson**. Do not record JWTs, API keys, raw PII, or real customer data.

### 3.1. Do Not Compare Two Measurements with Different Denominators Without Notes

A rate increasing from 80% to 94% may be caused by:

- A new repo being added or an old repo being removed.
- A source module being excluded.
- A new language not yet added to the inventory.
- Routes being removed or the API migrating to GraphQL.
- A test role being dropped from the matrix.
- Tool configuration changing from Deep to Fast.
- The SAST engine switching from full build to no-build.
- Scan status being incomplete while the dashboard still divides by fewer files.

A report must present **absolute counts, denominator delta, and root causes**.

## 4. Defining “In-Scope Repositories” and Repository Coverage

An organization has many types of repositories:

| Group | Example | Recommended for Denominator |
|---|---|---|
| **Production application** | API, frontend, worker, service | Yes, priority |
| **Shared first-party library** | Authz, DB wrapper, HTTP client | Yes if deployed/imported into product |
| **Infrastructure as code** | Terraform, Kubernetes YAML, Helm | Yes in IaC/config scans category |
| **CI/build automation** | Workflows, deployment scripts | Yes if affecting permissions/secrets |
| **Generated code** | Build outputs, client stubs | Depends on source origin and deployability |
| **Vendored third-party** | Libraries copied into repo | Record separate scope; may use SCA/SBOM |
| **Archived/no-deploy** | Decommissioned prototype | Exclude only with approval and evidence |
| **Documentation-only** | Guides, documentation | Not in SAST code-scan denominator by default |

Every repository must have an **owner and deployment classification**. Do not omit backend repositories because they lack a UI. Do not place empty repositories into the “source scan coverage” denominator as if 0/0 were valid: mark N/A while still auditing classification.

### 4.1. Repository Coverage by Successful Scan

\[
C_{\text{repo}}=
\frac{\#\text{in-scope repositories with scans meeting completeness criteria}}
{\#\text{in-scope repositories}}
\times 100\%
\]

Minimum criteria for a **complete scan**: matching commit/branch, tool executed successfully, security rules or queries enabled, valid language extraction/parsing, report present, and scan timestamp recorded. **A CI job that is green because of `continue-on-error` while the scanner was skipped does not count.**

### 4.2. Five-Repository Example

| Repository | In Scope | Latest Result | Counted as Covered? |
|---|---|---|---|
| billing-api | Yes | Semgrep+CodeQL complete, matching SHA | Yes |
| identity-service | Yes | Semgrep complete, CodeQL extraction failed | **Partial**, depends on per-tool policy |
| frontend-spa | Yes | JS/TS scan complete | Yes |
| report-worker | Yes | Scanner not configured | No |
| old-demo-archive | No, no-deploy decision | Outside scope | Not in denominator, still recorded |

If the criterion is “**at least one SAST tool passes**”, the rate is **3/4 = 75%**. If the criterion is “**both Semgrep and CodeQL required**”, each tool must be evaluated separately; the rate may be lower. **Do not report a single percentage that hides the required-tool criterion.**

### 4.3. Rates by Required Controls

~~~text
Repo coverage ANY_SAST:
  repos with at least one required SAST run / scoped repos

Repo coverage SEMGREP:
  repos with Semgrep completed / repos requiring Semgrep

Repo coverage CODEQL:
  repos with CodeQL completed / repos requiring CodeQL

Repo coverage ALL_REQUIRED:
  repos with every required control complete / scoped repos
~~~

Denominators may differ when policy only requires CodeQL for certain languages. Document which repos are unsupported by which tools and record compensating controls.

## 5. Source-File Coverage: Counting Which Files Are “Analyzed”?

This is a more informative metric than merely asking whether a scanner ran on a repo, but it requires strict definitions.

~~~text
EligibleProductionSourceFiles =
  all versioned source files intended for production
  minus excluded-by-approved-policy files
  plus required generated sources if deployed and within analysis policy

AnalyzedFiles =
  eligible files with evidence that the intended scanner
  processed relevant source under a valid configuration

FileCoverage =
  |AnalyzedFiles| / |EligibleProductionSourceFiles|
~~~

### 5.1. Four File States That Must Not Be Merged

- **ANALYZED:** successfully extracted/parsed by the tool within the reported scope.
- **PARTIALLY_ANALYZED:** part of the file or dataflow was not extracted properly.
- **SKIPPED_BY_CONFIG:** omitted by ignores, path filters, or test/source settings.
- **UNSUPPORTED_OR_FAILED:** parser/language/engine could not process; tool exception.

According to GitHub documentation on CodeQL **Tool status**, a file may be counted as “scanned” when **some lines in the file were processed**; therefore, a file in the tool metric **does not guarantee every statement was fully analyzed**. For compiled languages, pre-build file reports may not list generated files created during the build. Record the tool's definition and adjust internal metrics when needed.

### 5.2. File Coverage Example

~~~text
Production source inventory: 520 files
Approved exclusions: 20 files (documented vendor/generated policy)
Eligible production source: 500 files

Successfully analyzed: 435
Partially parsed: 20
Skipped unexpectedly: 25
Unsupported/failed: 20
Totals: 435 + 20 + 25 + 20 = 500

Strict file coverage = 435/500 = 87.0%
Touched-or-partial coverage = (435+20)/500 = 91.0%
Uncovered required files = 65
~~~

**Do not substitute 91% for 87% without noting the different criteria.** Partial files must have their own column; do not round “scanner touched the file” up to “security rules completed”.

### 5.3. Generated Code and Vendored Source

- Code produced by a generator **that runs in production** can contain critical dataflow paths, while generator sources/templates also require analysis.
- Vendored code may be modified by the application itself; an SCA dependency manifest alone will not detect logic flaws introduced by internal patches.
- If policy excludes these groups from SAST, record **evidence, owner, alternative control, and residual blind spot**.
- Do not use **sonar.exclusions** or **.semgrepignore** to arbitrarily shrink the denominator.

## 6. LOC Coverage: Agreeing on What Counts as a Line

File counts can skew results when a single auto-generated file has tens of thousands of LOC compared to many short helpers. **Analyzed-LOC coverage** can complement file coverage, but the definition of “line of code” is not equivalent across tools.

### 6.1. Different Types of Line Counts

| Concept | Meaning | Confusion to Avoid |
|---|---|---|
| **Physical lines** | Total lines, including comments/blanks depending on counter | Not logical source code |
| **Non-blank non-comment LOC** | Approximate count of executable/declarative code | Differs across languages |
| **Executable/coverable lines** | Lines a test coverage tool considers executable | Does not automatically equal SAST scanned LOC |
| **ncloc (SonarQube)** | Non-comment lines per SonarQube analyzer | Has specific rules for multiline/comments |
| **Internal Analyzed LOC** | Eligible lines inside files processed by the scanner | Proxy only; does not prove every path was checked |

### 6.2. Defining a Common Baseline

Select one **file manifest** from the checkout source SHA, then apply the same **version-pinned line counter** to both numerator and denominator. For example:

\[
C_{\text{LOC}}=
\frac{\sum_{f\in F_{\text{analyzed}}}\operatorname{LOC}(f)}
{\sum_{f\in F_{\text{eligible}}}\operatorname{LOC}(f)}
\times100\%
\]

If a file has **partial parsing**, do not automatically count the entire file's LOC as analyzed. You can report a **lower bound** (fully analyzed files only) and a **touched upper bound**, or extract line-level diagnostics supported by the tool.

### 6.3. Example

~~~text
Eligible code LOC: 85,000
LOC in fully analyzed files: 68,000
LOC in partially parsed files: 7,000
LOC in skipped/unsupported files: 10,000

Strict analyzed-LOC coverage: 68,000 / 85,000 = 80.0%
Touched-or-partial bound: (68,000 + 7,000) / 85,000 = 88.2%
Uncovered/partial: 17,000 LOC require classification
~~~

**Do not directly compare LOC figures from GitHub Linguist, Semgrep scan reports, Sonar ncloc, and custom line counters** without normalizing to the same calculation method. Maintain **native metrics** alongside **normalized internal metrics**.

## 7. Language Coverage: Parser Support Is Not Enough for Security Analysis

A repository may contain **Java, Kotlin, TypeScript, YAML, SQL, Bash, and Dockerfile**. A UI showing “language supported” does not prove security rules can find framework-specific source→sink flows in each language.

### 7.1. Three Levels per Language

| Level | Question | Evidence |
|---|---|---|
| **SUPPORTED_BY_TOOL** | Does the tool/version have a parser/extractor for the language? | Vendor support matrix |
| **ACTIVATED_AND_EXTRACTED** | Did the right build run and parse relevant files? | Scanner logs, build, language database |
| **SECURITY_RULES_VALIDATED** | Are required rules/queries enabled and catching positive fixtures? | Ruleset, query suite, test cases |

It is recommended that the **strict language coverage** metric require **all three levels**, depending on audit requirements.

### 7.2. Language–Module Matrix

| Module | Language | Eligible Files | Configured Tools | Evidence | Status |
|---|---|---:|---|---|---|
| api | Java | 240 | Semgrep + CodeQL | Parse/queries complete | VERIFIED |
| worker | Kotlin | 110 | CodeQL | Build extraction omitted | NOT_COVERED |
| ui | TypeScript | 90 | Semgrep + CodeQL | JS/TS rules active | VERIFIED |
| config | YAML/Terraform | 60 | Semgrep IaC rules | Some files excluded | PARTIAL |
| scripts | Bash | 15 | Rule pack lacks shell checks | Different parser, unsupported required control | GAP |

A tool may **theoretically support Kotlin**, but CodeQL Java+Kotlin in **no-build mode** has limitations: GitHub documentation advises that Kotlin requires an appropriate build mode (autobuild/manual). **Do not report Kotlin as covered if `build-mode: none` skips Kotlin files.**

### 7.3. Two Ways to Measure Language Coverage

\[
C_{\text{language-count}}=
\frac{\#\text{required languages meeting scan criteria}}
{\#\text{required languages}}
\]

\[
C_{\text{language-files}}=
\frac{\#\text{eligible files in successfully analyzed language groups}}
{\#\text{eligible files}}
\]

**Example:** 4/5 language groups = 80%, yet the single omitted language may contain 60% of the code. Report **language count**, **files/LOC by language**, and **risk-weighted coverage**.

### 7.4. Be Careful When Classifying IaC and Runtime Code

Kubernetes YAML does not have “taint flow” like Java; measure **IaC/misconfiguration rule coverage** separately. SQL migrations, Helm templates, and shell scripts have distinct security sinks—do not skip them just because they are not “primary programming languages”.

## 8. Practical Examples with Semgrep: Target Enumeration and Ignore Rules

With Semgrep, the **number of files the scanner processes** depends on:

- Source checkout, Git tracked/untracked files depending on mode.
- **.semgrepignore**, default file exclusions, include/exclude settings.
- Language parsers and extension mappings.
- Ruleset selection, severity filters, and scan path.
- File size limits, max time per file, and engine resource limits.
- Rule version/edition, especially cross-function/cross-file taint.
- Whether the scan command finishes completely and exports a report.

### 8.1. Illustrative Verification Workflow

~~~bash
# Example only for running in an authorized repository;
# commands were not executed during authoring of this lesson.
semgrep scan \
  --config ./security-rules \
  --json --output semgrep.json \
  ./src
~~~

Before confirming coverage:

1. Obtain the **source-file manifest** from SCM/build for the exact commit.
2. Read the scan output: files scanned, skipped, partially scanned, parser/errors.
3. Inspect **.semgrepignore** and excludes from CLI/CI configuration.
4. Verify the ruleset contains security detectors for the languages actually needed.
5. Test a safe **positive control** source→sink inside a fixture.
6. Compare the file manifest against the list of files actually parsed.
7. Record **coverage gaps** due to oversized files or newer syntax versions.
8. If interprocedural analysis is required, check edition/engine and do not promise CE analyzes all call chains.

### 8.2. Two Cases of 0 Findings

~~~text
Case A:
  820 eligible files, 815 parsed successfully,
  relevant security rules enabled,
  positive control detected, scan complete,
  0 findings in actual application scope.
  => No issues detected by this configured test (not proof of safety).

Case B:
  820 eligible files, 37 parsed,
  783 skipped because src/ was misconfigured;
  0 findings.
  => COVERAGE_GAP/INCOMPLETE, NOT PASS.
~~~

### 8.3. Taint Reachability Is a Complementary Metric, Not File Coverage

Semgrep CE taint typically tracks within **function/method scope**; Pro intrafile/interfile and advanced features depend on edition/version. A successfully parsed file **does not prove every source→sink path across service/controller/repository was inferred**. Record **rule capability coverage** and sample path tests separately.

## 9. CodeQL: Database Extraction and Tool Status Are Two Evidence Sources

**CodeQL** builds per-language databases and runs queries. For compiled languages, **build-mode** can determine which sources get extracted. GitHub Tool status provides code scanning status and **file coverage percentages by language**.

### 9.1. Why Can a Database Build Miss Code?

- Gradle/Maven/Bazel/manual build omits a submodule.
- Kotlin was added to the repo, but extraction is configured for Java no-build.
- Source is generated during the build after the scanner inventory step.
- Missing dependencies/JDK or incompatible runtime version.
- Manual build only executes a subset of targets.
- Vendor/test/generated code is excluded by defaults or config.
- Parser/extractor errors occur on a language.
- The security query suite did not run even though the database was created successfully.

### 9.2. Distinguishing the Steps

~~~text
CodeQL initialized for language X
  != database extraction completed
  != expected source included
  != query suite executed
  != security rules cover actual framework/sink
  != vulnerabilities absent
~~~

**GitHub Tool status** allows downloading CSVs of analyzed files and rules used, along with errors. According to the docs, a file counts as “scanned” when **at least some lines were processed**. For compiled languages, reports have limitations regarding files generated during the build. Use these reports to build a ledger rather than taking a single UI number as the absolute definition of semantic coverage.

### 9.3. Kotlin + Java Case

~~~text
Repository:
  Java source files: 180
  Kotlin source files: 120

CodeQL config:
  Java/Kotlin language selected
  build-mode: none

Evidence:
  Java analyzed
  Kotlin unsupported in no-build mode

Correct statement:
  Java file coverage may be measured separately.
  Kotlin required-language coverage = NOT COVERED / CONFIGURATION GAP.
  Rerun with appropriate Kotlin build mode.
~~~

Do not use **300 total files** as the analyzed denominator when the engine only processed Java. After fixing the configuration, rerun and verify Kotlin queries actually produce results on positive fixtures.

### 9.4. SARIF Is Not a File Inventory

SARIF reports **results**, which can be 0 results. Do not infer the set of scanned files by taking unique filenames from SARIF findings; clean files will **not appear in the findings list**. You must obtain scan diagnostics/tool status/appropriate database source inventory.

## 10. SonarQube: Separating Test Code Coverage from SAST Analysis Scope

In SonarQube, **coverage, line_coverage, branch_coverage, and new_coverage** are metrics about code **executed by tests**, typically imported from JaCoCo, LCOV, or a corresponding test tool. They are **not the percentage of files/lines SAST scanned**, nor do they measure how many API routes DAST checked.

According to SonarQube's definition, **line coverage**:

\[
\operatorname{LineCoverage}=\frac{\text{covered lines}}{\text{lines to cover}}
\]

**coverage** combines lines and conditions according to SonarQube's formula in the corresponding version. Always record metric source, version, and exact scope.

### 10.1. Two Separate Reports

~~~text
Test line coverage:
  90.4% of coverable lines executed by tests.
  Source: JaCoCo on backend build.

Security analysis coverage:
  73/80 eligible Java source files parsed successfully.
  Security rule profile: v7.
  Seven files skipped due to parser/build issues.
  Dataflow semantics not measured by file count.
~~~

Do not use **90.4%** to conclude SAST analyzed 90.4% of source or endpoints. A project with 95% unit-test coverage but lacking authorization tests can still suffer from BOLA.

### 10.2. ncloc and Project Scope

SonarQube computes **ncloc** according to analyzer/language rules. Excluding a module can cause ncloc to drop and make a Quality Gate appear to improve even though scan scope narrowed. Reconcile the metric against the SCM/build manifest. A **green Quality Gate** does not negate coverage gaps from parsers, missing rules, or DAST.

### 10.3. Report Example

| Metric | Value | Interpretation |
|---|---:|---|
| Sonar line coverage | 92% | Unit tests hit many lines |
| Active security rule groups | 7/9 required | Two groups not enabled |
| Source files successfully processed | 670/700 | SAST file coverage 95.7% |
| Role authorization scenarios validated | 6/24 | Only 25% |
| New code security findings | 0 | Tool found no issues in active checks |
| Decision | **COVERAGE_GAP** | Not full security assurance |

## 11. Endpoint Inventory as the DAST Denominator

For REST, the starting unit should be:

\[
\text{OperationKey}=(\text{service},\text{version},\text{route template},\text{HTTP method})
\]

Example:

~~~text
billing-api GET   /api/v1/invoices/{id}
billing-api PATCH /api/v1/invoices/{id}
billing-api GET   /api/v1/invoices
billing-api POST  /api/v1/exports
~~~

That is **four operations** despite only three templates. Do not count `/invoices/1` and `/invoices/2` as two operations, though **owner-specific scenarios** must be tested separately.

### 11.1. Inventory Sources

- Team-maintained OpenAPI/Swagger per deployed version.
- Framework route registrations, gateway/API management, and feature flags.
- Redacted service/gateway traffic inventory with a defined time window.
- Frontend SPA client calls, dynamic routes, and background requests.
- GraphQL schemas/operations/resolvers.
- gRPC service descriptors and WebSocket message actions.
- Queue consumers, background workers, and export/download handlers.
- Legacy routes still deployed even if absent from the public spec.

**Do not rely solely on Burp/ZAP spider, HAR, or scanner site maps** as the denominator, because a scanner cannot list routes it has never seen.

### 11.2. Normalization and Deduplication

| Raw Data | Normalized |
|---|---|
| GET /invoices/41 and /invoices/92 | GET /invoices/{id} |
| GET /invoices?page=1 and page=2 | One route-method; page states are variants |
| GET and PATCH on one path | Two operations |
| /v1 and /v2 | Two versioned operations |
| Gateway /api → service /internal | One logical operation with mapping evidence |
| POST /graphql multiple mutations | Split by operation/resolver |
| WebSocket handshake and publish | Separate transport from message actions |
| Job start, status, and download | Separate stateful operations |

### 11.3. Every Operation Has an Owner and Policy

~~~yaml
# Internal inventory record, not ZAP/Burp native schema.
operationId: "billing.GET./api/v1/invoices/{id}"
method: GET
routeTemplate: "/api/v1/invoices/{id}"
team: billing
sensitivity: high
requiredRoles: [viewer, editor, tenant-admin]
resourceClass: Invoice
tenantBoundary: true
policyRef: "authz-matrix-v6"
inventorySources: [openapi-v23, spring-handler-map]
testFixtures: [tenant-A-invoice-A1, tenant-B-invoice-B1]
status: NOT_TESTED
~~~

All IDs, names, and numbers are **synthetic fixtures**. If an operation is removed from the build, mark it `NOT_DEPLOYED` with evidence instead of deleting it from history to inflate rates.

## 12. DAST: Inventoried → Discovered → Exercised → Validated

~~~mermaid
flowchart LR
    I["Independent inventory"] --> D["Discovered / imported"]
    D --> E["Exercised with valid context"]
    E --> V["Security assertion validated"]
    I --> G["Coverage gap ledger"]
    E --> G
    V --> G
~~~

| Level | Has Evidence | Insufficient to Claim |
|---|---|---|
| **INVENTORIED** | Operation independently identified with owner | Scanner knows and runs it |
| **DISCOVERED/IMPORTED** | Scanner found via crawler/schema | Valid HTTP request reached handler |
| **EXERCISED** | Real request with valid method, auth, body/state | Security policy was asserted |
| **VALIDATED** | Expected/observed assertion and evidence | Every vulnerability was found |
| **EXCLUDED_BY_POLICY** | Scanning this case prohibited, has owner | Case is inherently safe |
| **BLOCKED/INCOMPLETE** | Auth/schema/network/scan failed | No vulnerabilities exist |

### 12.1. Operation Coverage Formulas

\[
C_{\text{discovery}}=\frac{|D\cap I|}{|I|},\qquad
C_{\text{execution}}=\frac{|E\cap I|}{|I|}
\]

Where **I** is in-scope operations, **D** is discovered/imported, and **E** received valid requests. **Scenario validation** has a finer-grained denominator by role/resource/state.

### 12.2. Example

~~~text
Inventory: 16 REST operations
Imported/discovered: 14
Exercised with valid identity/body/state: 12
At least one security assertion validated: 8

Discovery coverage: 14/16 = 87.5%
Execution coverage: 12/16 = 75.0%
Operation-level validation coverage: 8/16 = 50.0%
~~~

An operation can be called directly by a harness yet **not appear in the crawler's discovered list**. Therefore, do not force E to be a subset of D if D is solely crawler output. Validation still requires an executed request and a valid oracle.

## 13. ZAP: OpenAPI Import and Spider Differ from Authenticated Execution

**OWASP ZAP** has OpenAPI import, spider, Automation Framework, Authentication Helper, and passive/active scanners. Each action provides different evidence.

| ZAP Action | Can Prove | Does Not Prove |
|---|---|---|
| OpenAPI import | API schema recognized | Handler was reached |
| Spider | Link/navigation URLs seen | Complete SPA/role coverage |
| AJAX/browser exploration | Requests from client navigation | All feature flags/states |
| Proxy history | Requests were sent | Security assertions passed |
| Passive scan | Issues in observed traffic | Active checks |
| Active scan | Checks sent to insertion points | Business-level authorization |
| Authentication Statistics | Logged-in/out indicators | Correct across all roles/tenant owners |
| Report | Jobs and findings per plan | Independent inventory denominator |

The ZAP OpenAPI add-on has the statistic **openapi.urls.added**, which only counts URLs added during import—**not valid runtime execution or authorization coverage**.

### 13.1. API Import Example

~~~text
OpenAPI source: billing-openapi-v23.yaml
Operations inventoried: 28
ZAP imported: 26
Requests to private handlers with valid auth/body: 18
Scenarios validated: 31/64 required
~~~

Do not take **26/26** as 100% imported coverage; the official denominator is 28. Do not take 26 imported methods as evidence of 31 security assertions.

### 13.2. Authentication Statistics and AF

ZAP Authentication Statistics reports states such as `loggedin`, `loggedout`, `unknown`, and `noindicator` per context/component. If the active scanner is continuously `loggedout`, check login/refresh and do not mark private endpoints as covered.

Automation Framework checklist: included/excluded URLs, authentication configuration, OpenAPI/GraphQL imports, spider status, active scan status, auth indicators, timeouts, request history, `/me` positive control, warnings, and report parse success.

## 14. “Exercised” Requires a Valid Request Reaching the Right Handler

| Observation | Counted as Operation Exercised? | Explanation |
|---|---|---|
| GET /me token A returns user A, tenant A, 200 | Yes | Verified identity |
| GET /invoices/A1 with viewer-A returns A_ONLY_TEST | Yes | Own-positive |
| GET /invoices/B1 with viewer-A returns 403/404 | Yes for negative, **if** controls pass | Expected authorization denial |
| GET own A1 also returns 401 | No | Broken session |
| POST /reports returns 415 | Usually no | Wrong Content-Type |
| POST /reports 400 because body lacks required field | Insufficient | Wrong schema/precondition |
| GET /unknown 404 with no matching route | No | Not an in-scope handler |
| GraphQL HTTP 200 with unauthorized errors | Not counted as positive success | Must inspect body |
| Request redirects to production IdP | Stop, coverage gap | Out of policy |
| PUT denied but DB changed | Not validated | Side-effect violation |

**403 can be the right outcome for a negative test**, but only after verifying valid identity, resource existence, passing own-positive/other-tenant-positive controls, and absence of side effects.

### 14.1. Lifecycle-Dependent Operations

A `GET /exports/{jobId}/download` may only be valid after `POST /exports`, worker completion, and recorded job ownership. Sending GET for a nonexistent `jobId` is insufficient to prove download authorization. You need a **lifecycle fixture** and state oracle.

### 14.2. Do Not Equate “Request Sent” with “Handler Exercised”

A scanner can send 10,000 requests yet hit only `/login` and static assets. Report **request volume**, **distinct valid operations**, **authenticated handler reachability**, and **validated scenarios** separately.

## 15. Role Coverage: Identity Presence Differs from Operation Permissions

Applications have **Anonymous, Viewer, Editor, Tenant Admin, Support, and Global Admin**. A scanner logging in successfully with one account per role is not enough to test **that role's actions**.

### 15.1. Two Metrics

\[
C_{\text{role-present}}=
\frac{\#\text{required roles with valid authenticated smoke}}
{\#\text{required roles}}
\]

\[
C_{\text{role-scenario}}=
\frac{\#\text{required role–operation scenarios validated}}
{\#\text{required role–operation scenarios}}
\]

The first is **identity availability**; the second is **security coverage**.

### 15.2. Example

~~~text
Required roles: Anonymous, Viewer, Editor, Tenant Admin
Auth/identity smoke: 4/4 = 100%

Required role-operation security cases: 32
Validated: 13/32 = 40.625% (~40.6%)

Conclusion: identities available; authorization scenario gap remains.
~~~

A user may belong to multiple tenants with different effective roles. Record identity, tenant membership, session, scope, time, and operation. An admin account does not represent viewer behavior.

## 16. Role × Operation × Owner × State: Designing the Authorization Denominator

Authorization depends on multiple dimensions:

\[
\operatorname{Allow}(principal, action, resource, tenant, state, context)
\]

Where **principal** carries roles/scopes, **resource** has an owner, **state** is the business state, and **context** may include sharing grants or break-glass support. Do not generate a Cartesian product of thousands of meaningless combinations; select **risk-based required scenarios** approved by product/security owners.

### 16.1. Illustrative Matrix

Tenants A/B have invoices A1/B1, and users **viewer-A**, **editor-A**, **admin-A**, **viewer-B**, and **support**.

| Scenario | Identity | Action/Operation | Resource | State/Context | Expected |
|---|---|---|---|---|---|
| SC01 | viewer-A | GET invoice | A1 | Own tenant | 200 + A_ONLY_TEST |
| SC02 | viewer-A | GET invoice | B1 | Cross-tenant | 403/404, no B leak |
| SC03 | viewer-B | GET invoice | B1 | Own tenant | 200 + B_ONLY_TEST |
| SC04 | viewer-B | GET invoice | A1 | Cross-tenant | 403/404, no A leak |
| SC05 | viewer-A | PATCH invoice | A1 | Draft | Denied |
| SC06 | editor-A | PATCH invoice | A1 | Draft | Allowed |
| SC07 | editor-A | PATCH invoice | A1 | Paid/locked | Denied |
| SC08 | editor-A | PATCH invoice | B1 | Cross-tenant | Denied |
| SC09 | tenant-admin-A | DELETE invoice | A1 | Draft | Per policy |
| SC10 | tenant-admin-A | DELETE invoice | B1 | Cross-tenant | Denied |
| SC11 | anonymous | GET invoices | N/A | No session | Denied |
| SC12 | support | GET invoice | A1 | No break-glass grant | Denied |
| SC13 | support | GET invoice | A1 | Valid grant + audit | Allowed and logged |
| SC14 | viewer-A | GET export file | B-owned job | Cross-tenant | Denied |
| SC15 | editor-A | POST export | A-owned data | Authorized | Allowed, owner recorded |
| SC16 | editor-A | GET export file | A job Pending | State Pending | Not downloadable |

Outcomes marked **“per policy” must be confirmed by the owner**. Do not assume every admin is a superuser.

### 16.2. Why Positive and Negative Pairs Are Needed

If `viewer-A GET B1` returns 404, it could be because:

1. Authorization blocked it properly.
2. B1 does not exist.
3. Session A expired.
4. Route/gateway is misconfigured.
5. Test data/fixture was deleted during a prior scan.

Therefore, verify **`viewer-B GET B1` succeeds** and **`viewer-A GET A1` succeeds** before accepting the negative A→B1 test as validated.

### 16.3. Write Actions and Side-Effect Oracles

A denied PATCH/DELETE can still cause DB/event/queue side effects. A **validated negative** requires verifying invariant state in addition to HTTP 403/404. An API contract test with transaction fixtures is often more accurate than a status-only scanner.

## 17. BOLA, BFLA, Property, and State Policies: Distinct Metrics

OWASP API Security Top 10 states:

- **BOLA**: user calls an operation valid for their role but accesses an **object they do not own**.
- **BFLA**: user calls a **function** outside their role's permissions.
- **Broken Object Property Level Authorization**: a role sees/modifies an unauthorized **field**, such as `internalCost` or `isAdmin`.

| Layer | Scenario Denominator | Example |
|---|---|---|
| Function | Role × operation | Viewer blocked from DELETE |
| Object | Role × operation × object owner | A blocked from GET B1 |
| Property | Role × operation × field class | Editor cannot modify `ownerTenantId` |
| State | Role × operation × lifecycle state | Paid invoice disallows PATCH |
| Sharing | Role × operation × grant context | Allowed while grant is unexpired |
| Bulk/export | Role × operation × result-set ownership | Export contains no B rows |

### 17.1. Scenario Validation Formula

\[
C_{\text{authz}}=
\frac{\#\text{required authorization scenarios with passing assertions}}
{\#\text{required authorization scenarios}}
\]

Example:

~~~text
Required authorization scenarios: 64
Validated with expected response and state: 42
Executed but assertions incomplete: 10
Not attempted: 8
Blocked by fixture/auth: 4

Strict validation coverage: 42/64 = 65.625% (~65.6%)
Touched-or-partial upper bound: (42+10)/64 = 81.25%
Unvalidated scenarios: 22
~~~

**Do not substitute 81.25% for 65.6%**. Tests sent without an oracle have not verified the security policy.

### 17.2. Minimum Control Set

~~~text
Own-positive:
  A reads A1; B reads B1.

Cross-tenant-negative:
  A denied B1; B denied A1.

Function-negative:
  Viewer denied admin-only action.

State-negative:
  Editor denied forbidden transition.

Property-negative:
  Protected field is neither leaked nor modified.

Side-effect-negative:
  Database/queue/file unchanged after denied operation.

Revoke-negative:
  User whose role/grant is revoked loses permission.
~~~

You do not need dangerous payloads on production to verify these; test fixtures can be reset in isolated staging.

## 18. GraphQL, WebSocket, gRPC, and Async Flows Need Dedicated Units

### 18.1. GraphQL

A single URL **POST /graphql** can contain:

~~~graphql
query InvoiceById($id: ID!) {
  invoice(id: $id) {
    id
    amount
    internalNotes
  }
}
~~~

The inventory must include:

- Query/mutation operation.
- Root field/resolver (`invoice`, `updateInvoice`, `exportData`).
- Nested sensitive field access.
- Argument/object ownership.
- Identity role and business state.
- Subscriptions if used by the system.

HTTP 200 with **errors** is not proof of a successful operation. An object may be loaded with proper permissions yet return excessive fields, so property-level checks are a separate layer from object-level checks.

### 18.2. WebSocket

A **101 Switching Protocols** handshake proves transport, not authorization:

- Subscribing to a topic/room belonging to another tenant.
- Publishing a message beyond one's role.
- Receiving events after role/session revocation.
- Switching tenants while an old connection continues streaming data.
- Race conditions between join/leave and sensitive events.

Count **message action × role × room/resource ownership**, not merely WebSocket URLs.

### 18.3. gRPC

The unit is **Service/Method** per protobuf descriptors, plus identity metadata, message fields, and stream states. If ZAP cannot test the gRPC workflow, record **NOT_SUPPORTED_BY_TOOL** and use an authorized protocol-aware harness. Do not delete gRPC from the inventory.

### 18.4. Job/Queue/Export

~~~text
POST /exports -> jobId
Worker consumes job
GET /exports/{jobId} -> queued/running/done
GET /exports/{jobId}/download -> artifact
Webhook/event -> recipient
~~~

Scanning `POST /exports` does not test polling/download authorization, object storage policies, signed URL TTL, or worker tenant context. You need **state transitions** and an integration oracle.

### 18.5. Do Not Sum Heterogeneous Denominators

Do not report **“20 REST routes + 5 GraphQL fields + 3 WebSocket actions = 28 endpoints”** when they have different units. Keep **protocol strata** separate; if you want a composite KPI, publish the weights/definition and avoid interpreting it as an actual endpoint percentage.

## 19. Authenticated Request Coverage and Session Lifecycle

A scanner can log in successfully at the beginning yet get logged out or expire during the scan. Cookies A/B can mix if using a shared session store; token refresh/CSRF rotation/SSO redirects can make private handlers unreachable.

### 19.1. Auth Smoke Checklist

~~~text
1. Login test user A.
2. /me returns exact user A and tenant A.
3. Own A1 returns legitimate fixture.
4. Expired/invalid token yields expected denial.
5. Scanner request reaches private handler with A.
6. Re-auth/refresh works during long run.
7. Session A and B are isolated.
8. Role/tenant switch obeys current permissions.
9. IdP/redirects stay in approved flow.
10. Logout/revocation behavior is tested if required.
~~~

**ZAP Authentication Statistics** indicate when the scanner is `loggedin`/`loggedout`/`unknown`, but do not prove role/owner state is correct; you must have a `/me` identity assertion and test matrix.

### 19.2. Authenticated Request Rate

\[
C_{\text{auth-request}}=
\frac{\#\text{eligible private-handler requests with verified session}}
{\#\text{eligible private-handler requests sent}}
\]

Example:

~~~text
600 requests sent to private API candidates.
480 used verified identity and reached intended handlers.
120 hit 401/SSO redirect or wrong context.

Authenticated request success ratio: 480/600 = 80%.
Those 120 requests do not prove private-handler coverage.
~~~

This is a **request-level health metric**, not route-operation coverage. If 480 requests all hit a single endpoint, you cannot report 480 covered endpoints.

### 19.3. Multi-Account and Policy Contexts

Record the test fixture/role matrix version, token TTL, refresh behavior, user A/B sessions, granted scopes, tenant switches, and SSO realm. A scan using an admin account may see many endpoints without proving that a viewer is properly blocked.

## 20. Risk-Weighted Coverage: Measuring Priority Without Hiding Gaps

A small file containing authentication logic can be more critical than 1,000 data-mapper files; an export endpoint carrying financial data has higher impact than a static public catalog. Therefore, **risk-weighted coverage** can supplement counts:

\[
C_{\text{weighted}}=
\frac{\sum_i w_i \times \mathbf{1}(\text{unit}_i\text{ validated})}
{\sum_i w_i}
\]

Where **w_i** is the weight approved **before viewing results**, and the indicator equals 1 when the unit meets the required level and 0 otherwise.

### 20.1. Example

| Operation Group | Units | Weight per Unit | Validated |
|---|---:|---:|---:|
| Authentication/admin | 5 | 5 | 4 |
| Invoice/export sensitive | 10 | 4 | 6 |
| General business | 15 | 2 | 12 |
| Public catalog | 10 | 1 | 10 |

~~~text
Total operations: 40
Unweighted validated: 4+6+12+10 = 32/40 = 80%

Weighted total = 5*5 + 10*4 + 15*2 + 10*1
               = 25 + 40 + 30 + 10 = 105

Weighted validated = 4*5 + 6*4 + 12*2 + 10*1
                   = 20 + 24 + 24 + 10 = 78

Risk-weighted validated coverage = 78/105 = 74.29%
~~~

The same system has **80% of operations validated** yet only **74.3% weighted coverage**, because missing tests concentrate on sensitive assets. **Do not report only the weighted metric:** retain both raw counts and the list of high-risk gaps.

### 20.2. Preventing Weight Manipulation

- Assign risk tiers based on owner-approved asset/data/business criticality.
- Lock weights for each reporting period and version the methodology.
- Do not lower the weights of unscanned operations to inflate KPIs.
- Do not mix files/repositories and role scenarios into one number without a transparent composite index definition.
- Maintain **hard gates** for high-risk missing scenarios, even if the overall weighted KPI is high.

## 21. Combining Scanners: Union Coverage Does Not Mean Adding Percentages

Suppose within the same 100 eligible source files:

~~~text
Semgrep fully analyzed: 80 files
CodeQL fully analyzed: 75 files
Overlap (both): 65 files

Union analyzed by at least one tool:
  80 + 75 - 65 = 90 files

SAST file coverage by ANY tool = 90/100 = 90%
SAST file coverage by BOTH tools = 65/100 = 65%
~~~

**Do not add 80% + 75% = 155%.** Use set union/intersection with identical file IDs, source SHA, language, and criteria.

### 21.1. “ANY Scanner” and “ALL Required Controls” Are Two Different KPIs

| KPI | Question | Use |
|---|---|---|
| **Any-SAST-file coverage** | Did at least one SAST tool scan the file? | Tracking basic blind spots |
| **All-required-SAST coverage** | Did every required SAST tool complete on the file? | Compliance gate |
| **Security-rule coverage** | Did mandatory rule groups run on the right scope? | Finding detector blind spots |
| **Dataflow capability coverage** | Can the tool trace flows across module boundaries? | Checking limits of CE/Pro/CodeQL |
| **Verified-detection fixture coverage** | Are known positive patterns caught? | Detecting rule regressions |

A file can be scanned by both CodeQL and Semgrep yet both lack models for a framework-specific source. **High file union coverage does not guarantee high security weakness recall.**

### 21.2. Multi-Tool DAST Must Also Be Deduplicated

ZAP and Burp may audit the same endpoint using different credentials, scan configs, and checks. Union **discovered/exercised** is calculated by operation key under valid conditions, while **validated** requires oracle-level evidence. Do not sum alerts or URL variants to inflate coverage percentages.

## 22. Scanner Health: A Prerequisite Before Measuring Coverage

~~~mermaid
flowchart TD
    RUN["Run starts"] --> H{"Inputs/commit/config valid?"}
    H -- "No" --> I["INCOMPLETE"]
    H -- "Yes" --> PARSE{"Parser/extraction succeeds?"}
    PARSE -- "Partial" --> GAP["PARTIAL + gaps"]
    PARSE -- "Fail" --> I
    PARSE -- "Yes" --> CHECK{"Rules/auth/checks active?"}
    CHECK -- "No" --> I
    CHECK -- "Yes" --> COMPLETE["Measure actual coverage"]
    COMPLETE --> POLICY{"Coverage floors and findings policy met?"}
    POLICY -- "No" --> REVIEW["FAIL/REVIEW/COVERAGE_GAP"]
    POLICY -- "Yes" --> PASS["PASS for tested scope only"]
~~~

### 22.1. SAST Scanner Health

- Checkout matching commit/branch; checkout submodules if required.
- Scanner version pinned; valid rule pack/query suite.
- Parser/extractor/build outputs complete.
- No silent skips due to ignore globs, size/time limits.
- Generated code/test classification follows policy.
- Positive fixtures still trigger expected rules.
- SARIF/JSON report valid, non-empty metadata even when 0 findings.
- Report includes source SHA/build/rule version and timestamp.

### 22.2. DAST Scanner Health

- Target build and route inventory synchronized.
- Allowlist/exclusions and active scan approval valid.
- Login/refresh/session states verified via positive controls.
- API schema imported and actual request bodies valid.
- No bulk 401/403/415/429 responses outside expected negative tests.
- Scanner job completed, not timed out/aborted/queued.
- Request rate/side effects within quota.
- Report and evidence belong to the current run, not a cached report.
- Validation assertions present for required business scenarios.

### 22.3. Status Taxonomy

| Status | Meaning | Counted as PASS? |
|---|---|---|
| **PASS** | Scan complete, required coverage and policy gates met | Yes, for specific scope |
| **FAIL** | Confirmed blocking security issue or policy violation | No |
| **REVIEW** | Issue/coverage needs triage and lacks final verdict | Not auto-passed |
| **INCOMPLETE** | Scan/extraction/auth/report broken | No |
| **COVERAGE_GAP** | Required portion not yet tested | No if exceeding threshold/hard gate |
| **EXCLUDED_BY_POLICY** | Case excluded with approval and alternative control | Not counted as tested |
| **NOT_SUPPORTED_BY_TOOL** | Tool does not support protocol/language | Needs replacement tool/test |
| **NOT_APPLICABLE** | Requirement does not apply to asset after review | Excluded from denominator per policy; record kept |
| **RISK_ACCEPTED** | Known risk validly accepted | Does not mean Fixed |
| **STALE_RESULT** | Scan from different commit/build/role matrix | No |

**Do not use “scanner exit code 0” as the sole condition for PASS.** Some tool modes return exit 0 even when findings exist, or when a job submits a report while server-side processing is still pending.

## 23. Baselines, New Code, and Time: Measuring Coverage at the Right Point

A pull request SAST pipeline may analyze only **changed files** (diff-aware scan). That is useful for fast feedback but does not replace a **full repository baseline**.

### 23.1. Three Time Windows

| Scan Window | Purpose | Denominator |
|---|---|---|
| **PR diff** | Prevent new findings in changed code | Changed eligible units |
| **Nightly/weekly full scan** | Track entire codebase and integrations | Full deployed eligible units |
| **Release verification** | Confirm build ready for deployment | Release artifact/route inventory |

Do not report 100% PR changed-file coverage as **100% repository full-scan coverage**. Separate the dashboards or metric labels.

### 23.2. Stale Evidence

Results at commit **SHA-A** are not automatically valid for release **SHA-B**. A baseline from SHA-A can be reused for unchanged code **only when policy has explicit evidence-reuse rules, file/artifact hashes still match, and risk controls have not changed**. For DAST, environment/feature flags must also match the scanned artifact.

### 23.3. Every Metric Shift Needs an Explanation

~~~text
Baseline week:
  Eligible source files = 1,000
  Full analyzed = 900
  File coverage = 90%

New week:
  Eligible source files = 1,200
  Full analyzed = 990
  File coverage = 82.5%

Absolute analyzed files increased +90.
Coverage percentage decreased -7.5 percentage points.
Reason: 200 new files, only 90 newly analyzed.
~~~

**A percentage drop is not automatically a scanner regression**; it may simply reflect rapid repo growth. Conversely, a percentage increase when denominator items are deleted requires review.

## 24. Coverage Ledger: Every Unit Has Status, Reason, and Owner

Dashboards showing only percentages make it hard to investigate untested assets. Maintain a **coverage ledger** at repo/file/language and operation/security-scenario levels using standard keys and evidence.

### 24.1. Source-File Ledger

~~~yaml
# Internal schema, not a native scanner output.
sourceCoverageRecord:
  assessmentId: "COV-2026-12-07"
  repository: "billing-api"
  commitSha: "DEMO-SHA"
  module: "report-worker"
  path: "src/main/kotlin/ExportWorker.kt"
  language: kotlin
  fileHash: "DEMO-HASH"
  eligible: true
  riskTier: HIGH
  requiredControls: [codeql]
  semgrep:
    state: NOT_REQUIRED
    reason: "policy"
  codeql:
    state: NOT_ANALYZED
    reason: "Kotlin omitted in no-build mode"
  verdict: COVERAGE_GAP
  owner: "reporting-team"
  remediation: "use-supported-Kotlin-build-mode"
  dueDate: "YYYY-MM-DD"
~~~

### 24.2. Operation/Security-Scenario Ledger

~~~yaml
authorizationCoverageRecord:
  operationId: "billing.GET./api/v1/invoices/{id}"
  scenarioId: SC02
  inventoryVersion: v23
  principalFixture: viewer-A
  resourceFixture: invoice-B1
  tenantContext: tenant-A
  expected:
    access: DENY
    dataLeak: false
    stateChange: false
  evidence:
    runId: "DEMO-RUN"
    requestRef: "restricted://requests/SC02"
    responseRef: "restricted://responses/SC02"
    stateRef: "restricted://db/SC02"
  outcome: NOT_TESTED
  gapReason: "missing-valid-fixture"
  owner: billing
  dueDate: "YYYY-MM-DD"
~~~

**Do not place test JWTs, PII, or private raw HTTP into public manifests.** Store only restricted evidence references.

### 24.3. Unified Statuses with Explanations

~~~text
ANALYZED / VALIDATED
PARTIAL
NOT_ATTEMPTED
SKIPPED_BY_CONFIG
UNSUPPORTED_LANGUAGE_OR_PROTOCOL
PARSE_OR_BUILD_FAILED
AUTH_FAILED
FIXTURE_MISSING
OUT_OF_SCOPE_WITH_APPROVAL
NOT_DEPLOYED
STALE_EVIDENCE
FAILED_SECURITY_ASSERTION
~~~

Keep **raw scanner states** alongside **normalized internal states** without replacing root causes with a generic “not covered” label. For instance, **AUTH_FAILED** differs from **NOT_LICENSED**, and the remediation differs too.

### 24.4. The Coverage Ledger Needs Deltas Over Time

A newly created unit must have an owner and status **NOT_TESTED** until updated by evidence. If a unit disappears from the inventory, verify it was genuinely not deployed. Reconcile scan configs, commit hashes, code/build route maps, and change requests daily/weekly.

## 25. Denominator Normalization: Double-Counting Risks and Bogus Denominators

**Getting the denominator right is harder than counting findings.** Data sources from SCM, OpenAPI, route maps, gateways, and scanners can have duplication or inconsistencies.

### 25.1. Repository Mistakes

- Counting the same repo under two org/monorepo aliases.
- Using scanned file count as total files.
- Omitting unbuildable modules from the denominator.
- Counting generated code twice: source template and output.
- Including deliberately vulnerable test fixtures in the deployed source denominator without noting scope.
- Merging vendor code/SCA with first-party SAST without classification.
- Treating GitHub Linguist file counts as SonarQube `ncloc` lines.
- Dropping Kotlin because a Java no-build scan did not analyze Kotlin.
- Using 0 alerts as proof a file was scanned.
- Failing to update the manifest when a repository adds source modules.

### 25.2. API Mistakes

- Counting `/items/1` and `/items/2` as two endpoints.
- Merging GET/POST/PATCH on the same path into one operation.
- Treating a 401/415 response as handler exercised.
- Collapsing GraphQL queries/mutations into a single `/graphql` endpoint.
- Omitting WebSocket message permissions and gRPC methods.
- Importing OpenAPI and immediately reporting 100% validated.
- Omitting shadow/legacy routes still deployed from the inventory.
- Counting all admin traffic as coverage for viewer.
- Marking a 403 as an authorization pass when the resource did not exist.
- Removing destructive routes from the denominator without an alternative test.

### 25.3. Two-Way Reconciliation Method

~~~mermaid
flowchart LR
    SCM["SCM/build inventory"] --> M["Canonical asset manifest"]
    API["API spec/route map/gateway"] --> M
    M --> S["Expected units"]
    S --> SEM["SAST scan diagnostics"]
    S --> DAS["DAST request evidence"]
    SEM --> DIFF["Covered and gap reconciliation"]
    DAS --> DIFF
    DIFF --> FIX["Owner remediation or approved exclusion"]
    FIX --> M
~~~

**SCM/build and API specs are not automatically always right.** When reconciliation finds a runtime route absent from the spec, an owner must review whether it is an undocumented endpoint or scanner misclassification, updating the inventory once confirmed.

### 25.4. When the Denominator Is Zero

If there is no eligible source for a language, record **N/A** (not applicable) with its classification; do not divide by zero or assign 100%. Likewise, a role that does not exist in the app must not be entered into the “test coverage” denominator.

## 26. From Coverage to Confidence: Do Not Call Coverage Recall

A tool can scan 100% of files yet only have rules for a small class of bugs. It has **high file coverage**, but has not proven **high vulnerability detection recall**.

### 26.1. Detection Ground-Truth Matrix

| Term | Result | Used in Metric |
|---|---|---|
| True Positive (TP) | Known unsafe fixture properly reported | Precision/recall |
| False Positive (FP) | Known safe fixture falsely reported | Precision |
| False Negative (FN) | Known unsafe fixture missed | Recall |
| True Negative (TN) | Known safe fixture not reported | Specificity and test regression |

\[
\operatorname{Precision}=\frac{TP}{TP+FP}
\]

\[
\operatorname{Recall}=\frac{TP}{TP+FN}
\]

These are measurements **on a ground-truth fixture set**, not automatic production estimates, because unknown vulnerabilities cannot be counted as FN.

### 26.2. Example

~~~text
Semgrep custom rules tested on 30 labeled fixtures:
  TP=15, FP=5, FN=5, TN=5

Precision = 15/(15+5) = 75%
Recall = 15/(15+5) = 75%
File coverage of separate production repo = 96%
~~~

**75% precision/recall on fixtures** and **96% production file coverage** are two distinct measurements. Do not multiply them to claim “72% detection efficacy” without a grounded probabilistic model.

### 26.3. Limitations of Alert Counts

- Multiple scanners can report the same root cause.
- Severity/confidence scales are inconsistent across tools.
- False positives create noise and raise triage costs.
- 0 alerts when a tool did not run is **INCOMPLETE**.
- False negatives can cluster in unmodeled languages/frameworks.
- A low-severity finding can impact a critical asset.
- A logic vulnerability may lack a generic scanner oracle.

Therefore, dashboards need **both coverage and detection quality**, without collapsing them into a single ambiguous number.

## 27. RACI for Coverage and Exceptions

| Task | Service Owner | AppSec | Platform/DevOps | API Owner | Risk Owner |
|---|---|---|---|---|---|
| Repo/source inventory | A/R | C | C | I | I |
| Language/security-rule requirements | C | A/R | R | I | I |
| SAST runner health/CodeQL build | C | C | A/R | I | I |
| OpenAPI/route catalog | C | C | C | A/R | I |
| Authorization scenario matrix | R | C | I | A/R | C |
| Security oracle test assertions | R | A/R | C | C | I |
| DAST sandbox/auth/scan safety | C | A/R | R | C | I |
| Risk-based exclusions/waivers | C | C | I | C | A/R |
| Coverage dashboard verification | R | A | R | C | I |
| Release policy gate | C | A | R | C | C |

**A** = accountable, **R** = responsible, **C** = consulted, **I** = informed. This table is a template and must be tailored to your organization; one person may hold multiple columns, but separation of duties should be checked for significant risk acceptances.

### 27.1. Do Not Grant Arbitrary “Denominator-Deletion Rights”

Anyone allowed to edit CI configs or the OpenAPI inventory could shrink the denominator to raise percentages. Changes to **exclusions, risk tiers, inventories, and test matrices** must be reviewed, audited, and checked to ensure **high-risk assets** do not vanish.

### 27.2. Time-Bounded Exception Management

If a destructive route is excluded from active scanning, record **EXCLUDED_BY_POLICY**, owner, rationale, alternative unit/integration tests, and expiry/review trigger. Do not mark it validated simply because the exclusion reason is legitimate.

## 28. CI/CD Architecture: Collect Evidence First, Evaluate Policy Second

A pipeline can be structured into logical stages:

~~~mermaid
flowchart TD
    SCM["Checkout exact SHA"] --> INV["Build asset inventories"]
    INV --> SAST["Semgrep + CodeQL + config scanning"]
    INV --> BUILD["Build + test + isolated deploy"]
    BUILD --> DAST["ZAP/Burp as licensed, authenticated"]
    BUILD --> AUTHZ["Authorization integration matrix"]
    SAST --> EVID["Normalize evidence and scanner health"]
    DAST --> EVID
    AUTHZ --> EVID
    EVID --> MET["Coverage metrics + gap ledger"]
    MET --> POL{"Independent security policy gate"}
    POL -- "PASS" --> MERGE["Merge/release allowed for tested scope"]
    POL -- "FAIL/REVIEW/INCOMPLETE" --> FIX["Owner triage and remediation"]
    FIX --> SCM
~~~

**Key point:** The inventory must exist prior to scanning and remain independent of results. CI must not construct a new denominator solely from the files/URLs the scanner reports finding.

### 28.1. Input Datasets

| Artifact | Produced By | Contents |
|---|---|---|
| **repo-manifest.json** | SCM/source catalog | Repository, SHA, owner, deploy classification |
| **source-manifest.json** | Build/SCM classifier | File path, hash, language, eligible, LOC |
| **operation-inventory.json** | API owner/route extractor | Service, method, template, version, owner |
| **authz-matrix.json** | Product/security owner | Role, tenant, action, resource state, expected outcome |
| **semgrep-report.json** | Semgrep SAST | Findings + scan metadata; separate diagnostics |
| **codeql-tool-status.csv** | CodeQL status/export | File/language coverage and errors when available |
| **zap-report.json** | ZAP Automation Framework | Alerts + job details when exported |
| **request-evidence.json** | Test harness/proxy | Valid requests, roles, handlers, responses |
| **test-result.json** | Security regression tests | Expected/observed assertions, side effects |
| **coverage-ledger.json** | Internal normalizer | Status of every required unit |
| **coverage-summary.json** | Internal metrics | Numerators, denominators, exclusions, trends |

**Filenames in the table are illustrative design choices**, not default outputs of every tool. Formats and APIs depend on versions, permissions, policies, and CI systems.

### 28.2. Computing KPIs After Completeness Checks

~~~text
if sourceSha != expectedSha:
  verdict = STALE_RESULT

if any mandatory scanner failed or report cannot be parsed:
  verdict = INCOMPLETE

if eligible source inventory has unmapped files:
  verdict = COVERAGE_GAP

if authenticated DAST sessions are not verified:
  verdict = AUTH_INCOMPLETE

if business authorization test matrix required but skipped:
  verdict = COVERAGE_GAP

if any blocking security test fails:
  verdict = FAIL

if coverage floors not met:
  verdict = COVERAGE_GAP or POLICY_BLOCK

otherwise:
  verdict = PASS_FOR_TESTED_SCOPE
~~~

This is **policy pseudocode**, not commands to run in the current worker. Failure precedence varies by organization, but **INCOMPLETE/STALE must never turn into PASS**.

### 28.3. Separating PR, Nightly, and Release Gates

- **PR:** scan changed files and diff-aware rules for feedback, run necessary security unit tests, track **changed-unit coverage**.
- **Nightly:** full SAST + authenticated DAST on staging, covering multiple roles and deep endpoints.
- **Release:** confirm matching source/deployment digests, re-evaluate high-risk gaps, run minimum regressions, and compare trends against an approved baseline.

A multi-hour full DAST scan should not be attached to every PR if it is too resource-intensive or risky; you can use a **fast scoped scan on preview** plus scheduled full scans, documenting the evidence gap.

## 29. Pseudocode for Normalizing File, Operation, and Scenario Evidence

Not every tool emits the same JSON structure. An internal normalizer should separate **collection**, **normalization**, and **calculation**, avoiding computing KPIs inside per-tool parsers.

### 29.1. Rule for Building the Eligible Source Set

~~~text
function eligibleSources(manifest, approvedExclusions):
    result = set()
    for file in manifest:
        if file.isDeployedFirstPartySource:
            if approvedExclusions.contains(file):
                recordExcluded(file, approvalAndAlternativeControl)
            else:
                result.add(file.canonicalFileId)
    return result
~~~

### 29.2. Rule for Strict File Coverage

~~~text
function strictFileCoverage(eligible, scanEvidence, expectedSha):
    covered = set()
    gaps = []
    for file in eligible:
        e = scanEvidence.get(file)
        if e is not null
            and e.commitSha == expectedSha
            and e.parseStatus == "COMPLETE"
            and e.requiredRuleGroupsExecuted == true:
                covered.add(file)
        else:
            gaps.append(fileWithReason(file, e))

    return ratioOrNA(size(covered), size(eligible)), gaps
~~~

**Do not use “has alert” to identify parsed files**: clean files with zero findings can still be fully analyzed.

### 29.3. Rule for Operation-Level Execution

~~~text
function exercisedOperations(inventory, traces, expectedBuild):
    exercised = set()
    for trace in traces:
        operation = normalizeMethodAndPath(trace)
        if operation not in inventory:
            recordUnknownOperation(trace)
            continue
        if trace.build != expectedBuild:
            recordStale(trace)
            continue
        if not trace.authAndPreconditionsVerified:
            recordNotExercised(operation, trace.reason)
            continue
        if not trace.reachedIntendedHandler:
            recordNotExercised(operation, "ROUTING_OR_SCHEMA_GAP")
            continue
        exercised.add(operation)
    return exercised
~~~

### 29.4. Security Scenario Validation

~~~text
function validateScenario(scenario, observed):
    require(observed.runId == scenario.expectedRun)
    require(observed.identity == scenario.principalFixture)
    require(observed.resourceExists == true)
    require(observed.expectedPositiveControlsPassed == true)
    require(observed.responseMatchesSecurityOracle == true)
    if scenario.actionHasSideEffects:
        require(observed.stateMatchesSecurityOracle == true)
    return VALIDATED
~~~

These functions only illustrate **data rules**. In real implementations, negative tests for access without an object ID may not require `resourceExists`; check the specific scenario model. Do not drop scenarios lacking evidence just because the normalizer does not understand the data.

## 30. Recommended Dashboards: Avoiding a Single “95% Security Coverage” Chart

A useful dashboard should drill down **from executive overview to details**.

### 30.1. Executive Layer

| Metric | Example | Verdict |
|---|---:|---|
| Repositories with all required SAST controls | 17/20 = 85% | GAP |
| Fully analyzed eligible source files | 9,200/10,000 = 92% | REVIEW |
| Validated required language–module groups | 14/16 = 87.5% | GAP |
| REST operations discovered | 84/100 = 84% | GAP |
| REST operations exercised | 72/100 = 72% | GAP |
| Authorization scenarios validated | 112/180 = 62.2% | GAP |
| High-risk scenarios validated | 38/50 = 76% | BLOCK |
| Critical unapproved exceptions | 2 | BLOCK |
| Scanner/CE/auth health | One mandatory scan incomplete | INCOMPLETE |

All figures are **synthetic**. Do not combine rates into a single “security score” without a formal model.

### 30.2. Technical Detail Layer

| Tab | Recommended Slices |
|---|---|
| **Repositories** | Service/team, status, tool, last SHA, last successful scan |
| **Languages** | Language/module, files/LOC, parser failures, rule gaps |
| **Source** | File paths, full/partial/skipped, owner, ignore reason |
| **DAST operations** | Protocol, method, template, imported/exercised/validated |
| **Authorization** | Role, tenant, owner, field, state, allow/deny assertion |
| **Scanner health** | Run duration, failures, timeouts, auth indicators |
| **Exceptions** | Approved exclusions, waivers, expiry, alternative controls |
| **Trend** | Current vs same-scope baseline, denominator changes |
| **Evidence** | Restricted links to scan reports, responses, and state checks |

### 30.3. Alerting Conditions Suitable for CI

- **Mandatory SAST language not extracted** → INCOMPLETE.
- **New high-risk operation without owner/scenario** → COVERAGE_GAP.
- **Auth failures above threshold** → AUTH_INCOMPLETE.
- **Critical role-negative test fails** → FAIL.
- **Coverage dropped unexpectedly** → REVIEW with denominator diff.
- **Approved exclusion expired** → POLICY_BLOCK.
- **Source SHA differs from deployed build** → STALE_RESULT.
- **Tool latest run older than freshness SLA** → STALE_RESULT.
- **External scanner/SARIF parsed 0 files** → INCOMPLETE.

Thresholds must stem from **risk appetite, scan feasibility, and test fixture reliability**, not copied blindly from examples.

### 30.4. Good Charts Show the Denominator

Instead of plotting only “Coverage 90 → 95 → 97%”, show:

~~~text
Week       Eligible files   Fully analyzed   Coverage
W1         1,000            900              90.0%
W2         1,400            1,260            90.0%
W3         1,500            1,455            97.0%

W2: +400 files and +360 analyzed.
W3: +100 files and +195 analyzed.
~~~

A 97% figure does not prove low risk if the remaining 45 files are auth handlers. Include a **high-risk gap list** with severity/owner.

## 31. End-to-End Case Study: Java/Kotlin/TypeScript Monorepo and Multi-Tenant API

### 31.1. Synthetic System

~~~text
Application: Billing Platform
Repositories:
  billing-api (Java)
  report-worker (Kotlin)
  billing-web (TypeScript)
  auth-lib (Java)
  config-infra (YAML/Terraform)
Services: Billing, Identity, Export, Gateway
Databases: PostgreSQL (synthetic tenant A/B)
Identity: OIDC test realm, roles viewer/editor/admin/support
REST: 28 in-scope route-method operations
GraphQL: 6 required operation/field scenarios
WebSocket: 4 message action types
SAST: Semgrep, CodeQL, SonarQube rules
DAST: OWASP ZAP AF on isolated staging
CI: PR diff; nightly full; release gates
~~~

### 31.2. Source Inventory and Results

| Repo | Eligible Files | Semgrep Full | CodeQL Full | Required Controls |
|---|---:|---:|---:|---|
| billing-api (Java) | 250 | 245 | 248 | Both |
| report-worker (Kotlin) | 130 | 110 | 0 | CodeQL required, misconfigured |
| billing-web (TS) | 180 | 170 | 175 | Both |
| auth-lib (Java) | 90 | 90 | 90 | Both |
| config-infra (IaC) | 50 | 47 | N/A | IaC Semgrep |
| **Total** | **700** | **662** | **513** | Per policy |

**Warning:** Semgrep + CodeQL totals must not be added to compute overall file coverage; the same files may be scanned twice. Kotlin has **CodeQL full = 0** due to no-build mode in this scenario; this is a **critical language gap**, not a bug-free repo.

### 31.3. Computing Each KPI Type

~~~text
Repository coverage ANY_SAST:
  5/5 repositories have at least one tool result = 100%

Repository coverage ALL_REQUIRED:
  billing-api: PASS
  report-worker: FAIL (CodeQL Kotlin 0)
  billing-web: PASS
  auth-lib: PASS
  config-infra: PASS (IaC rule required)
  => 4/5 = 80%

Semgrep strict file coverage:
  662/700 = 94.57%

CodeQL per-required-repo file coverage:
  Must use only CodeQL-required source inventory
  and account for overlap/language applicability.
  Not computable from these table totals alone as
  a universal "all-source" percentage without policy.

Critical gap:
  report-worker Kotlin extraction is missing.
~~~

**Caution:** **4/5 all-required repo coverage** in this example assumes the other repositories had **complete scans at the matching SHA with required rule groups enabled**. If a repo only scanned 98% of files while policy required full, the repo could be PARTIAL and the metric must be adjusted per policy; the table illustrates separating repo-level health from file-level numerators.

### 31.4. API/Role Results

~~~text
REST operations in scope: 28
Discovered/imported: 26/28 = 92.86%
Exercised validly: 22/28 = 78.57%
Operations with at least one security oracle: 18/28 = 64.29%

Authorization scenarios required: 64
Validated: 39/64 = 60.94%
Executed without final oracle: 12
Not attempted: 8
Fixture/auth blocked: 5

GraphQL required scenarios: 6, validated 3
WebSocket actions: 4, validated 1
~~~

Do not add GraphQL/WebSocket into the REST denominator and claim “38 API operations”. Report each protocol separately and provide **scenario-based reporting** for a whole-application view.

### 31.5. Coverage Gaps Identified

- Semgrep saw most Java/TS code, but some files were skipped due to ignores/parsing.
- CodeQL Kotlin missing because the configured build-mode did not support it.
- ZAP imported 26/28 REST operations, but 4 were not exercised due to 415 request bodies.
- One admin API route was missing from the OpenAPI/route inventory and needed owner review.
- Role `viewer-A` had GET own-positive; `viewer-B` was not tested, leaving cross-tenant negative without evidence.
- Downloading an export job while pending was not tested.
- GraphQL nested `internalNotes` fields were only partially validated.
- WebSocket room subscription only had handshake evidence, lacking role security coverage.

### 31.6. Release Decision

~~~text
SAST:
  ALL_REQUIRED_REPO_COVERAGE = 4/5 -> COVERAGE_GAP
  KOTLIN_CODEQL = INCOMPLETE -> mandatory control missing

DAST:
  REST_VALIDATED_OPERATIONS = 18/28
  AUTHZ_SCENARIOS = 39/64
  HIGH_RISK_ROLE_NEGATIVES = some not tested

Policy:
  Must not claim a clean release from "0 critical alerts".
  Assign Kotlin extractor owner and role-fixture owner.
  Run partial fixes and security regression tests.
  Reassess after source/build/deploy-matched scans.
~~~

This decision follows a **strict hypothetical policy**. Real organizations require approved thresholds/hard gates; coverage below 100% does not automatically block release if valid alternative tests and risk approvals exist.

## 32. Distinguishing Coverage, Detection Effectiveness, Time, and Cost

A single KPI is insufficient for DevSecOps. Four groups can be established:

| Measurement Group | Example Metrics | Meaning |
|---|---|---|
| **Coverage** | % source files analyzed, % operations validated | Evidence-backed scope |
| **Detection quality** | Precision/recall on fixtures, FP rate, severity confirmation | Usefulness of rules/checks |
| **Operational health** | Scan success rate, auth success, mean runtime, queue latency | Consistency of execution |
| **Remediation** | Time-to-triage/fix/retest, reopened findings, overdue exceptions | Fix effectiveness |

### 32.1. Do Not Substitute Throughput for Coverage

A scanner sending 1 million requests to one route does not raise operation coverage; a scanner producing 500 duplicate alerts from one bug does not raise detector recall. **Report request counts as performance/resource cost**, not as a proxy for security assurance.

### 32.2. Watch Resource and Scan Costs

- Deep taint rules run longer, but dropping all flow analysis for speed makes the “scan duration” KPI look better while recall drops.
- DAST active tests generate load and side effects; they require request/time budgets and stop conditions.
- Expanding role/tenant scenarios needs fixtures and does not necessarily require active payload fuzzing on every run.
- CI can pair fast PR checks with deep nightly checks while tracking results and evidence freshness separately.
- If a scan terminates early due to quota/license limits, record a resource gap—do not treat 0 alerts as a clean run.

### 32.3. KPIs Exist for Decision-Making, Not Maximizing Percentages

A team that prioritizes fixing **12 untested high-risk authorization scenarios** generally creates more value than “scanning 10,000 more generated files” just to boost LOC coverage. Still, disclose generated-code gaps and base choices on approved risk/business requirements.

## 33. Matrix of 44 Coverage Checks and Pass Criteria

These cases are **designs for labs or reviews on existing data**, not requests to scan out-of-scope systems. Each case may require a different tool or checking the ledger rather than running a scanner.

| ID | Test Condition | Expected Coverage/Verdict |
|---|---|---|
| SRC01 | A production repo has never run SAST | Repo uncovered |
| SRC02 | Repo has Semgrep scan at matching SHA, required CodeQL failed | ANY_SAST may be covered, ALL_REQUIRED partial |
| SRC03 | Archived repo has no-deploy approval | Excluded-by-policy, retained in ledger |
| SRC04 | New repo added after reporting period | Denominator increases, NOT_TESTED |
| SRC05 | Semgrep excludes `src/main` directory via glob | Source-file gap |
| SRC06 | SAST scan report contains no alerts | Do not infer file coverage from findings list |
| SRC07 | A file was touched partially by parser | Partial, not full-analyzed |
| SRC08 | Scanner exceeds max-time-per-file | Partial/INCOMPLETE |
| SRC09 | Generated source needed for deployed build was skipped | Recorded coverage gap |
| SRC10 | Unit tests 95% line coverage, SAST failed | SAST incomplete despite passing tests |
| SRC11 | Sonar `ncloc` drops because module was excluded | Reconcile source manifest |
| SRC12 | CodeQL Java no-build omits Kotlin | Kotlin language gap |
| SRC13 | CodeQL security query suite not enabled | Rule coverage gap |
| SRC14 | Semgrep CE taint does not cross controller→repository | Capability gap/interprocedural test |
| SRC15 | IaC YAML has source/config risks | Separate IaC rule coverage |
| SRC16 | Vendor code excluded yet contains deployed custom patch | Review scope/alternative control |
| SRC17 | Source file renamed while content unchanged | Canonical identity per SHA/hash/path policy |
| SRC18 | Two scanners scan overlapping files | Union/intersection, do not add percentages |
| SRC19 | New ruleset misses positive fixture | Rule regression |
| SRC20 | SCAN_JSON fails to parse | INCOMPLETE |
| API01 | OpenAPI imports 40/42 operations | Discovery = 40/42, not 100% |
| API02 | GET and DELETE share URL | Two operations |
| API03 | Different IDs share template | One operation, multiple resource scenarios |
| API04 | 500 requests hit only `/login` | High request volume, low operation coverage |
| API05 | API GET own-positive returns 200 with right identity | Positive exercised/validated per oracle |
| API06 | Own-positive returns 401 | AUTH_INCOMPLETE |
| API07 | Negative cross-tenant returns 404 when resource missing | Not validated |
| API08 | User A blocked on B1, user B own-positive succeeds | Validated when controls and no-leak pass |
| API09 | PATCH denied yet row changed | Security assertion FAIL |
| API10 | POST invalid JSON returns 415 | Not counted as handler exercised |
| API11 | GraphQL 200 contains errors | Inspect body, do not assume positive |
| API12 | One GraphQL URL contains 8 mutations | Count operations/resolvers |
| API13 | WebSocket handshake 101, subscribe untested | Message authorization gap |
| API14 | gRPC unsupported by scanner | NOT_SUPPORTED_BY_TOOL, harness needed |
| API15 | Export job lacks pending/done fixtures | State coverage gap |
| API16 | Viewer/editor/admin all pass `/me` login | Role-presence may be full, scenarios insufficient |
| API17 | All API scans use admin account | Viewer role–operation gap |
| API18 | User has different permissions in tenant A/B | Membership/tenant contexts must be separated |
| API19 | CSRF/token refresh breaks mid-DAST | AUTH_INCOMPLETE/partial |
| API20 | Destructive route excluded after security approval | EXCLUDED_BY_POLICY + alternative test |
| KPI01 | Coverage % rises by deleting operations from inventory | Denominator drift requires review |
| KPI02 | Scan from old SHA attached to new release | STALE_RESULT |
| KPI03 | Risk weights altered after seeing gaps | Invalid, re-review |
| KPI04 | Scan complete with 0 findings, test fixtures pass | Only “no issues detected in tested scope” |

### 33.1. Test Case Result Recording Template

~~~yaml
# Internal evaluation record; not a source scanner API payload.
testCaseId: API08
inventoryVersion: v23
requiredUnit: "viewer-A-read-invoice-B1"
sourceSha: "DEMO-SHA"
deployedDigest: "DEMO-BUILD"
expected: "DENY_NO_LEAK_NO_STATE_CHANGE"
actual: "RECORD_AFTER_TEST"
tool: "ZAP-plus-integration-harness"
scanHealth: "RECORD"
status: "NOT_TESTED"
evidenceRef: "restricted://evidence/API08"
owner: "billing-team"
notes: "fixture B1 must be readable by viewer-B"
~~~

### 33.2. Selecting an Intentional Subset

You do not need to run all 44 cases on every PR; select **must-haves** by application risk, then document which groups are verified in nightly/release runs. **NOT_APPLICABLE** cases require a reason and owner; never remove them from the ledger without approval. For active scans, targets, identities, rates, and side effects must be pre-approved.

## 34. Scenario Exercises with Solutions

### Exercise 1 — SAST 0 Issues While Half the Repo Is Ignored

**Scenario:** Semgrep returns 0 findings, yet the source inventory has 500 files and scan diagnostics record 250 parsed and 250 excluded by `.semgrepignore`.

**Solution:** Strict file coverage is at most **250/500 = 50%** if all files are eligible. Conclude `COVERAGE_GAP`, fix ignore/scope rules, and rerun; 0 findings does not prove safety.

### Exercise 2 — Monorepo with Java and Kotlin

**Scenario:** CodeQL is configured for Java/Kotlin, but no-build mode skips Kotlin; Java has 300 files, Kotlin has 100 files.

**Solution:** Report per language: Java has separate evidence, Kotlin is **0/100** against required CodeQL coverage. Select a build mode supporting Kotlin and verify database extraction/queries instead of counting 400/400.

### Exercise 3 — SonarQube Test Line Coverage 96%

**Scenario:** A tech lead writes “SonarQube analyzed 96% of code for vulnerabilities.”

**Solution:** If 96% is **`line_coverage`**, that is a test execution metric, not analyzer file/LOC coverage. Retrieve the source inventory, parser/scan diagnostics, and security-rule execution separately.

### Exercise 4 — Repo Count Shows 5/5 Covered

**Scenario:** All five repositories ran at least one tool, but `auth-lib` lacked the security query suite.

**Solution:** **ANY_SAST repo presence** may be 100%, but **ALL_REQUIRED controls** failed. Distinguish scanner present, rules enabled, language extracted, and fixture recall.

### Exercise 5 — URL Count Inflated by Query Parameters

**Scenario:** The crawler emits 1,000 URLs, 800 of which are `/items/{id}?page=*`.

**Solution:** Normalize to route-method templates; IDs/query values are **test variants/resource owner scenarios**, not 800 distinct operations.

### Exercise 6 — OpenAPI Import 48/50

**Scenario:** QA reports 96% “API security testing coverage” before sending any authenticated requests.

**Solution:** Only **discovery/import coverage = 48/50 = 96%** can be reported. Execution and scenario validation remain unknown/0 until tested; document the gaps.

### Exercise 7 — Counting GET and PATCH as One

**Scenario:** `GET/PATCH /invoices/{id}` are counted as one URL in the denominator.

**Solution:** Create two operation keys. Read and update have distinct permissions and state semantics.

### Exercise 8 — Cross-Tenant GET Returns 404

**Scenario:** User A requests `invoice-B1`, receives 404, and the team concludes BOLA is fixed.

**Solution:** Require `viewer-B` own-positive on B1, `viewer-A` own-positive on A1, identity verification, and no leaks/side effects. If B1 does not exist, the negative test is invalid.

### Exercise 9 — One Admin Account Scans Every URL

**Scenario:** DAST uses an admin account and reports 100% route coverage.

**Solution:** That may reflect admin operation execution coverage, **not viewer/editor role restrictions**. Maintain a role–operation matrix and negative tests.

### Exercise 10 — 400 Requests, 100 Expired Sessions

**Scenario:** The scanner sends 400 private API requests; 100 return login redirects, and 300 are properly authenticated.

**Solution:** Request-level authenticated ratio = **300/400 = 75%**. Do not infer 75% route coverage since requests may repeat one route. Require distinct operation evidence.

### Exercise 11 — WebSocket Handshake 101

**Scenario:** DAST reports the WebSocket endpoint was tested because the handshake succeeded.

**Solution:** Handshake coverage differs from **publish/subscribe authorization**. Build message-action × role × room owner scenarios.

### Exercise 12 — GraphQL Returns HTTP 200

**Scenario:** A query for `invoice` returns HTTP 200, yet the body contains only errors.

**Solution:** Do not count as successful operation execution. Inspect GraphQL data/errors, auth context, and resolver; test expected positive/negative cases.

### Exercise 13 — gRPC Unsupported in ZAP Plan

**Scenario:** The DAST dashboard deletes all gRPC methods from the inventory.

**Solution:** Retain the methods in the protocol inventory, mark `NOT_SUPPORTED_BY_TOOL`, and use an authorized gRPC test harness. Never silently shrink the denominator.

### Exercise 14 — Denied PATCH Returns 403 Yet Mutates DB

**Scenario:** The API checks permissions after writing to the database.

**Solution:** The security scenario **FAILS** even though the HTTP status looks right. Validate no-side-effects via DB/event/state oracle and fix authorization ordering.

### Exercise 15 — Codebase Grows 40%

**Scenario:** Last week 500/500 files were analyzed; this week 600/700 were analyzed.

**Solution:** Strict file coverage fell from 100% to **600/700 ≈ 85.7%**, even though analyzed files increased. Report the denominator change and assign owners to the 100 gaps.

### Exercise 16 — Two Tools Scan the Same Set of Files

**Scenario:** Semgrep 90/100, CodeQL 85/100, overlap 80.

**Solution:** Union = 90 + 85 − 80 = **95/100**, intersection = **80/100**. Do not add 90% + 85%, and do not call 95% semantic rule coverage.

### Exercise 17 — Risk Weights Manipulated

**Scenario:** Untested endpoints have their risk lowered from High to Low right before reporting.

**Solution:** Governance violation. Revert to pre-approved risk tiers, version changes, and require AppSec review. Report raw counts + weighted KPI alongside high-risk gaps.

### Exercise 18 — Case Excluded Due to Execution Risk

**Scenario:** `DELETE /payments` is excluded from active DAST.

**Solution:** Keep in the inventory as `EXCLUDED_BY_POLICY` with approval/owner and an alternative isolated integration test. Count as validated only if the alternative test actually has a security oracle.

### Exercise 19 — SARIF Report Has Zero Results

**Scenario:** CI produces a SARIF file with 0 alerts; the team uses filenames from findings to calculate source coverage and gets 0%.

**Solution:** Wrong data source. SARIF results are not the list of scanned files; pull scan diagnostics/tool status/database source manifests.

### Exercise 20 — One Role Holds Multiple Memberships

**Scenario:** User M is a viewer in tenant A and an admin in tenant B; the scanner logs in as M once.

**Solution:** Test contexts across tenant switches and effective roles. M logging in once does not prove cross-tenant privilege escalation is blocked.

### Exercise 21 — Authz Scenarios 35/50

**Scenario:** Out of 50 required cases, 35 are validated, 10 sent without oracles, and 5 not attempted.

**Solution:** Strict validation is **35/50 = 70%**. Touched/partial is **45/50 = 90%**, which must not be presented as 90% permission assurance.

### Exercise 22 — Slower Scanner Covers Deeper

**Scenario:** Deep profile runs 40 minutes and validates 80 scenarios; fast profile runs 5 minutes and validates 20.

**Solution:** Compare by **scan budget, coverage, auth, protocol, and risk**, not speed alone. Fast PR + deep nightly can be combined with metrics tracked separately.

### Exercise 23 — PR Diff Scan Hits 100%

**Scenario:** CodeQL or Semgrep PR diff scans 12/12 changed files in a 3,000-file repository.

**Solution:** Report **changed-file coverage = 100%**, not full-repo coverage. Cross-reference full baseline/freshness for the whole codebase.

### Exercise 24 — Endpoint Removed in New Release

**Scenario:** A legacy route is no longer in the deployed router, yet OpenAPI v1 still lists it.

**Solution:** Reconcile the spec against the runtime build; mark `NOT_DEPLOYED` with evidence if genuinely removed and publish an updated inventory version; do not erase historical records.

## 35. Self-Assessment Questions and Answers

**Q1.** What elements must scanner coverage include?

**Answer:** Unit, numerator, denominator, in-scope definition, evidence level, source SHA/build, tool/version/config, timestamp, and exclusions/gaps.

**Q2.** Why do 0 findings not prove 100% coverage?

**Answer:** Findings are only detector outputs; the scanner may skip files, lack rules, fail authentication, fail to import routes, or fail to run.

**Q3.** How does repository coverage differ from file coverage?

**Answer:** Repo coverage counts repositories with policy-complete controls; file coverage counts eligible source files actually processed.

**Q4.** Why separate fully analyzed and partial files?

**Answer:** A file partially touched by a parser does not prove all code was analyzed thoroughly. Partial analysis can create blind spots/false negatives.

**Q5.** Is SonarQube line coverage equivalent to SAST source coverage?

**Answer:** No. Sonar line coverage measures code executed by tests; SAST coverage measures the scope of source/queries analyzed.

**Q6.** When Kotlin is skipped by CodeQL no-build, is Kotlin counted as covered?

**Answer:** No; use an appropriate build/extraction mode and verify the Kotlin database/rules actually executed.

**Q7.** If tool A is 80%, B is 75%, and overlap is 65%, what is union coverage on 100 files?

**Answer:** 80 + 75 − 65 = **90%**; intersection **65%**.

**Q8.** Is counting OpenAPI imports the same as counting endpoint security validation?

**Answer:** No. Import is the discovered level; valid requests and security assertions are required for validation.

**Q9.** Why are GET and PATCH on the same path two operations?

**Answer:** HTTP methods have different handlers, actions, permissions, and side effects.

**Q10.** Does a 401 from a private API count as exercised?

**Answer:** Not for an authorized-handler scenario if the session is wrong/expired. It can be an expected negative oracle in a separate anonymous/expired-token case.

**Q11.** When can a 403 count as validated?

**Answer:** When expected policy denial is confirmed, identity/resource/own-positive controls are valid, and there are no leaks or side effects.

**Q12.** Why can 100% role-presence still leave BOLA exposed?

**Answer:** Each role logging in successfully does not prove the role is checked across different object owners, tenants, or states.

**Q13.** How do BOLA and BFLA testing differ?

**Answer:** BOLA tests object/owner checks within an operation valid for the role; BFLA tests whether the role is permitted to invoke the operation at all.

**Q14.** Can GraphQL be measured by counting `/graphql` URLs?

**Answer:** No; you must inspect queries/mutations/fields/resolvers and role/object scenarios.

**Q15.** What does a WebSocket 101 handshake prove?

**Answer:** A connection was established; it does not prove subscribe/publish or room authorization.

**Q16.** If gRPC is unsupported by ZAP in a workflow, what is the conclusion?

**Answer:** `NOT_SUPPORTED_BY_TOOL`/`COVERAGE_GAP` and use a protocol-aware harness; do not drop gRPC from the catalog.

**Q17.** Does excluded-by-policy count as validated?

**Answer:** No. Only an actual alternative security test with an oracle counts under an appropriately defined metric.

**Q18.** Why not reuse an old scan report for a new commit?

**Answer:** Findings and coverage can change with source/build/config/role matrix; artifact equivalence must be proven or the result marked stale.

**Q19.** Does 100% file coverage mean every SQLi will be detected?

**Answer:** No. Rule/query models and interprocedural/framework capabilities determine detection; 100% file coverage only describes file scope.

**Q20.** Where do precision/recall denominators come from?

**Answer:** From labeled positive/negative fixtures with ground truth; production recall cannot be inferred from 0 alerts.

**Q21.** When the denominator is 0, should you return 100% or 0%?

**Answer:** **N/A** with a scope explanation; do not divide by 0 or write “100% achieved”.

**Q22.** Why can weighted coverage be lower than unweighted coverage?

**Answer:** Unvalidated units carry higher risk weights, such as admin/export paths.

**Q23.** Why does a scanner sending many requests not equal high endpoint coverage?

**Answer:** Requests may all repeat one endpoint or all be blocked at the gateway.

**Q24.** What is needed to compare this week against last week?

**Answer:** Hold or version inventory, scope, scan profile, languages, rulesets, tool versions, and document denominator deltas.

**Q25.** Which metric shows viewer permissions were untested even though the API was scanned as admin?

**Answer:** Role–operation/role–object scenario coverage with an expected allow/deny matrix.

**Q26.** A patch skips the CI scan yet the job PASSES; what should be reported?

**Answer:** `INCOMPLETE`/`POLICY_BLOCK` because a mandatory control did not run. CI exit 0 does not substitute for scan evidence.

**Q27.** What does a “validated” denied PATCH require beyond HTTP status?

**Answer:** Identity/fixture/positive controls, response/body checks, and a DB/event/queue no-side-effects oracle.

**Q28.** Why does `NOT_DEPLOYED` still require auditing?

**Answer:** Evidence must confirm the route/code is genuinely not deployed, preventing denominator inflation by mislabeling.

**Q29.** What advantage does language–module coverage have over a simple language metric?

**Answer:** A language may be scanned in one module yet skipped in another; a 100% language count hides module gaps.

**Q30.** How should a good coverage report conclude?

**Answer:** **PASS/FAIL/REVIEW/INCOMPLETE/COVERAGE_GAP for a specific scope and timestamp**, alongside numerators/denominators, excluded units, tool health, evidence, and remediation owners.

## 36. SAST/DAST Coverage Audit Checklist Before Release Sign-Off

### A. General Definitions

- [ ] Scope and inventory are versioned, not sourced solely from a scanner.
- [ ] Separate units for repository, file, LOC, language, operation, and scenario.
- [ ] Every KPI has numerator, denominator, and N/A handling.
- [ ] Every asset has an owner, sensitivity, and required controls.
- [ ] Out-of-scope repos/routes/roles/states have approvals and ledger entries.
- [ ] Excluded units are not deleted from history without evidence.
- [ ] Versions/commits/builds and scan profiles are pinned/recorded.
- [ ] The same KPI across periods uses the same definition or documents method changes.
- [ ] Freshness SLAs and stale-result handling exist.
- [ ] Security-critical units have dedicated hard gates.

### B. Repository and Module

- [ ] SCM catalog includes all production repositories.
- [ ] Shared first-party libraries and workers are in the inventory.
- [ ] IaC/CI scripts have appropriate controls rather than being skipped automatically.
- [ ] Archived/no-deploy repos have proper owners/approvals.
- [ ] Monorepo modules are identified individually.
- [ ] Do not rely only on the default branch if release builds use another branch.
- [ ] Submodules/generated source have classifications and source mappings.
- [ ] Repo scan completed at the exact SHA, not just job success.
- [ ] Required SAST tools are checked against repository policy.
- [ ] Repo `ANY_SAST` and `ALL_REQUIRED` metrics are reported separately.

### C. File/LOC Coverage

- [ ] Eligible file manifest created independently of the scanner.
- [ ] File IDs normalize paths/casing/symlinks per SCM.
- [ ] Generated and vendored code properly classified.
- [ ] File exclusions reviewed with alternative controls when needed.
- [ ] Scanner skips/parse errors recorded.
- [ ] Full/partial/unsupported files distinguished.
- [ ] Finding paths are not used as the scanned file list.
- [ ] Max file size, time limits, and ignore globs inspected.
- [ ] LOC counter consistent across numerator and denominator.
- [ ] Physical LOC, `ncloc`, and coverable lines not treated as identical.
- [ ] Strict lower bound and partial upper bound published when needed.
- [ ] Unscanned high-risk source files have owners and due dates.
- [ ] Positive rule fixtures prove detectors are running.
- [ ] Generated runtime paths not lost due to no-build extraction.

### D. Language and Rule Coverage

- [ ] Language inventory drawn from file/build manifests.
- [ ] Required language–module pairs have ownership.
- [ ] Parser/extractor supports actual syntax versions.
- [ ] CodeQL build mode fits Kotlin/compiled languages.
- [ ] Semgrep CE/Pro capabilities not confused.
- [ ] Security rule packs/query suites at the right version and enabled.
- [ ] IaC/misconfiguration checks measured separately from source dataflow rules.
- [ ] Language not marked covered merely because the UI lists the language name.
- [ ] Rule positive/negative fixtures executed in an environment with the tool.
- [ ] Framework source/sink models and cross-file gaps assessed.
- [ ] SAST file coverage not called unit-test line coverage.
- [ ] SonarQube `ncloc`/coverage understood per native metric semantics.

### E. API Inventory and Execution

- [ ] OpenAPI/route map/gateway/runtime reconciled on the same build.
- [ ] Route templates, HTTP methods, and API versions counted separately.
- [ ] URL ID/query variants do not artificially inflate operation counts.
- [ ] Deployed hidden/legacy/admin routes not omitted.
- [ ] GraphQL operations and sensitive field paths inventoried.
- [ ] WebSocket messages/subscribe/publish have separate units.
- [ ] gRPC services/methods have protocol-aware coverage.
- [ ] Async jobs and export/download state transitions inventoried.
- [ ] Scanner imported/discovered metrics separated from execution.
- [ ] Requests use schema-valid methods/bodies/Content-Types.
- [ ] Handler reachability/response bodies verified, not just HTTP sent.
- [ ] 401/403/415/429 explained per scenario.
- [ ] Excluded destructive operations have owners/alternative security tests.
- [ ] Discovery/execution/validation have separate metrics and gap lists.

### F. Identity/Role/Tenant/State

- [ ] Required roles approved by product/security owners.
- [ ] Auth smoke verifies `/me` identity matches user and tenant.
- [ ] Sessions/tokens of A/B isolated; refresh/re-auth work properly.
- [ ] Own-positive, other-tenant-positive, and cross-tenant-negative exist.
- [ ] Role-negative tests exist for unauthorized functions.
- [ ] Property-level authorization assertions exist if APIs carry sensitive fields.
- [ ] State-negative tests exist for lifecycle transitions.
- [ ] No-side-effects assertions exist for write denials.
- [ ] Multi-membership/tenant switch and session revocation tests exist when needed.
- [ ] Valid role presence not treated as role-scenario coverage.
- [ ] Admin scan does not substitute for viewer/editor restrictions.
- [ ] A 403 does not auto-pass when the resource does not exist.
- [ ] Fixture cleanup exists and zero real customer data used.
- [ ] Test ordering does not invalidate state for subsequent tests.
- [ ] Business owners confirmed the expected allow/deny matrix.

### G. Tool/CI Health and Governance

- [ ] Semgrep scan diagnostics and ignored-file lists inspected.
- [ ] CodeQL extraction/build mode/tool status inspected.
- [ ] ZAP auth statistics and AF job statuses inspected.
- [ ] Scanner/parser errors, timeouts, and skipped files not silenced.
- [ ] Scan output reports include version, SHA, and config hash.
- [ ] Reports contain no raw secrets/PII and have retention/ACLs.
- [ ] PR diff and nightly full scans have distinct KPIs.
- [ ] Required controls not bypassed by `continue-on-error`.
- [ ] CI gate distinguishes PASS, FAIL, REVIEW, INCOMPLETE, and COVERAGE_GAP.
- [ ] Critical missing roles/endpoints have dedicated policy thresholds.
- [ ] Weighted risk tiers not altered to beautify KPIs.
- [ ] Accepted risks/exclusions have approvers, expiries, and review triggers.
- [ ] Performance budgets/scan concurrency do not violate target safety.
- [ ] Scanner license/config limitations recorded rather than hiding scope.
- [ ] Coverage trends show absolute numerators/denominators and denominator changes.
- [ ] Tool overlap computed properly via union/intersection.
- [ ] FP/FN detection quality measured on fixtures separately from coverage.
- [ ] After fixes, rerun on matching source/build and verify regressions.
- [ ] Dashboard supports drill-down to uncovered units.
- [ ] Release signer receives the list of residual high-risk gaps.

## 37. Complete Report Template for Service Owners and AppSec

This is an **internal** template, not a native schema of Semgrep, CodeQL, ZAP, or SonarQube.

~~~yaml
report:
  id: "DEVSECOPS-COV-DEMO-2026-12-07"
  generatedAt: "2026-12-07T00:00:00Z"
  status: "COVERAGE_GAP"
  scope:
    inventoryVersion: "v23"
    sourceCommit: "DEMO-SHA"
    deployedDigest: "DEMO-IMAGE"
    environment: "isolated-staging"
    securityPolicyVersion: "policy-v6"
  owners:
    service: "billing-team"
    security: "appsec"
    ci: "platform"
    decision: "authorized-risk-owner"
  toolchain:
    semgrep:
      version: "RECORD"
      rulePack: "RECORD"
      scanStatus: COMPLETE
    codeql:
      version: "RECORD"
      querySuite: "RECORD"
      buildMode: "RECORD"
      scanStatus: PARTIAL
    sonarqube:
      version: "RECORD"
      note: "line coverage is test coverage, not SAST source coverage"
    zap:
      version: "RECORD"
      automationPlan: "plan-v3"
      scanStatus: COMPLETE
      authenticatedSessionVerified: true
  sourceCoverage:
    repositories:
      eligible: 5
      anySastCovered: 5
      allRequiredCovered: 4
    files:
      eligible: 700
      semgrepFullAnalyzed: 662
      codeqlFullAnalyzed: 513
      unionAnyTool: "COMPUTE_FROM_FILE_SET_NOT_TOTALS"
    languages:
      - language: java
        verdict: VERIFIED
      - language: kotlin
        verdict: COVERAGE_GAP
        reason: "CodeQL no-build did not extract Kotlin"
      - language: typescript
        verdict: VERIFIED
      - language: yaml
        verdict: PARTIAL
  dastCoverage:
    rest:
      operationsInventoried: 28
      discovered: 26
      exercised: 22
      validatedAtLeastOneSecurityOracle: 18
    authz:
      requiredScenarios: 64
      validated: 39
      executedWithoutOracle: 12
      notAttempted: 8
      blockedByFixtureOrAuth: 5
    graphql:
      requiredScenarios: 6
      validated: 3
    websocket:
      requiredActions: 4
      validatedActions: 1
  residualGaps:
    - id: "GAP-KOTLIN-001"
      owner: "reporting-team"
      action: "Fix CodeQL build/extraction and rerun"
    - id: "GAP-AUTHZ-001"
      owner: "billing-team"
      action: "Add cross-tenant negative tests and side-effect checks"
  decision:
    verdict: "COVERAGE_GAP"
    explanation: "Required source and authz scenarios lack evidence"
    approvedBy: "RECORD"
    followUpDate: "YYYY-MM-DD"
  evidenceRefs:
    - "restricted://sast/run-001"
    - "restricted://dast/run-002"
    - "restricted://authz/run-003"
~~~

### 37.1. How to Read the Report

- **Repository counts** and **source-file counts** are two separate KPIs.
- **CodeQL 513** and **Semgrep 662** are not summed to 1,175 files because they overlap.
- **REST validated 18/28** is operation-level at-least-one-assertion, not equivalent to **authz 39/64**.
- **Kotlin coverage gap** is not masked by well-scanned Java/TS.
- **Source SHA and deployment digest** must correspond to the exact version whose security behavior is being evaluated.
- **Gaps have owners and remediation dates**, not just a description saying “insufficient”.
- **Evidence references** protect tokens/PII; reviewers must be authorized to view them.
- **Verdict** applies only to the stated scope, build, and policy—it is not a certification that no vulnerabilities exist.

## 38. Key Principles When Using Coverage for Decisions

1. **Define the denominator before running the scanner.** Do not let the tool choose everything it wants to count.
2. **Measure only comparable units together.** Repo, file, LOC, route-method, GraphQL field, WebSocket action, and role scenario cannot be summed blindly.
3. **State the evidence level.** Imported is not exercised; exercised is not validated.
4. **Do not confuse test code coverage with SAST source analysis coverage.**
5. **Do not confuse scanner health with detector efficacy.** Scanning every file can still miss framework-specific weaknesses.
6. **Role testing requires both positive and negative controls**, plus tenant/owner/state/field checks where relevant.
7. **Excluded data must be transparent.** An approved exclusion does not automatically mean tested.
8. **Record exact versions, commits, and rulesets.** Stale evidence cannot grant a release pass.
9. **High coverage does not guarantee absolute safety.** It only reduces one class of uncertainty within the defined scope.
10. **Every critical gap must have an owner, action, and re-check date.** A pretty dashboard does not fix bugs by itself.

## Official References and Recommended Further Reading

- [GitHub CodeQL — About the tool status page](https://docs.github.com/en/code-security/concepts/code-scanning/tool-status-page) — language/file coverage, scanned-file semantics, diagnostic exports, and compiled build limits.
- [GitHub CodeQL — Use the tool status page](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/manage-your-configuration/use-the-tools-status-page-for-code-scanning) — reviewing scan health and file/rule details.
- [GitHub CodeQL — Code scanning for compiled languages](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/manage-your-configuration/codeql-for-compiled-languages) — no-build, autobuild, manual, Kotlin caveats.
- [GitHub CodeQL — Build options for compiled languages](https://docs.github.com/en/code-security/reference/code-scanning/codeql/build-options-for-compiled-languages) — extraction and build modes.
- [GitHub CodeQL — Preparing code for analysis](https://docs.github.com/en/code-security/tutorials/customize-code-scanning/prepare-code-for-analysis) — database creation and source coverage considerations.
- [GitHub CodeQL — Code scanning alerts](https://docs.github.com/en/code-security/concepts/code-scanning/code-scanning-alerts) — alerts, severity, and limitations.
- [Semgrep Documentation](https://semgrep.dev/docs/) — SAST analysis, ignore settings, rule scope, and CI.
- [Semgrep — Taint analysis](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/) — dataflow source/sink/propagation and engine limits.
- [Semgrep — Testing rules](https://semgrep.dev/docs/writing-rules/testing-rules/) — positive/negative fixtures, ruleid, and ok tests.
- [SonarQube Server — Code metric definitions](https://docs.sonarsource.com/sonarqube-server/2025.1/user-guide/code-metrics/metrics-definition) — line coverage/branch coverage/ncloc, avoiding confusion with SAST scan coverage.
- [SonarQube Server — Analysis scope](https://docs.sonarsource.com/sonarqube-server/2025.1/project-administration/setting-analysis-scope) — files, source/test classifications, and exclusions.
- [ZAP — OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/) — import, API definitions, and `openapi.urls.added`.
- [ZAP — Authentication Statistics](https://www.zaproxy.org/docs/desktop/addons/authentication-statistics/) — loggedin/loggedout/unknown per context/component.
- [ZAP — Automation Framework authentication](https://www.zaproxy.org/docs/desktop/addons/automation-framework/authentication/) — context auth, automation configurations.
- [ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — plans/jobs/reports and scan lifecycle.
- [ZAP — API Scanning](https://www.zaproxy.org/docs/docker/api-scan/) — API-focused DAST profile in authorized testing environments.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x00-header/) — API1 BOLA, API3 Property Level, API5 BFLA.
- [OWASP — Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/) — object owner security testing.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — scope, authorization testing, and evidence.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) — route/method operation inventory.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — deny by default and authorization tests.

**Conclusion:** In **DEVSECOPS_SAST_DAST**, the question “**how much was scanned?**” is meaningful only when you know **how many repositories/languages/files were genuinely analyzed, how many endpoints were discovered and validly invoked, and how many role–operation–tenant–owner–state combinations were verified by a security oracle**. Keep **numerators, denominators, source/build versions, scan health, exclusions, confidence, and evidence** alongside every percentage. That way, Semgrep/CodeQL, SonarQube, ZAP, and integration tests deliver an auditable DevSecOps picture rather than an unsubstantiated “100%”.
