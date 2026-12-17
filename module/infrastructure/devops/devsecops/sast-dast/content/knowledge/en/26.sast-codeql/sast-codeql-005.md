# Query Suite Selection and Query Pack Management

## 1. Why Is Choosing the Right Queries Just as Important as Running CodeQL Successfully?

**CodeQL** is a **SAST** tool that analyzes source code using a database extracted from the project and a set of *queries* describing the patterns/flows to find. If the same database is analyzed with two different query sets, the reports can differ significantly: one may focus on high-precision security vulnerabilities, while the other adds extended security and code quality checks. **It is impossible to interpret “CodeQL found nothing” without knowing which queries were run, on which code, and with which version.**

For example: a Java Spring service uses JDBC, OAuth/OIDC, a custom authentication layer, and a SQL concatenation helper. If the selected query suite does not include analysis related to **SQL injection** or the model does not yet recognize the internal helper, CodeQL may miss a critical flow even though the command exits successfully. Conversely, adding too many unvalidated experimental queries can cause **false positives**, slow down PRs, and create a habit of ignoring alerts.

This lesson belongs to the **SAST with CodeQL** chapter of the **DEVSECOPS_SAST_DAST** module. The overall goal is to distinguish SAST from DAST, read and verify findings, handle false positives, and integrate **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. This lesson dives deep into **deciding which query suite to use, how to package/trace query packs, controlling dependencies/versions, and keeping results trustworthy when tools or projects change**.

### 1.1. Learning Outcomes

After this lesson, the reader will be able to:

1. Distinguish **CodeQL query**, **query suite**, **query pack**, and **library pack**.
2. Explain the roles of the **default, security-extended, and security-and-quality** query groups in supported CodeQL code scanning configurations.
3. Select query suites based on **language, architecture, threat model, assets, and desired precision**.
4. Understand query **metadata**: ID, kind, tags, severity, precision, and alert message.
5. Organize an **internal query pack** with metadata, library dependencies, test suites, and owners.
6. Pin **CodeQL CLI version, pack dependencies, lockfiles, and CI configuration** for reproducible results.
7. Test queries against **intentionally vulnerable and safe samples**, verifying TP/FP/coverage before enabling a merge gate.
8. Govern **rule changes, adding/removing queries, publishing packs, rollbacks, and exceptions** without losing track of findings.
9. Handle cases of **scan failure, missing database modules, unresolved packs, or malformed SARIF**, without turning them into false clean reports.

**Safety scope:** Code samples and test scenarios are intended only for authorized repositories/labs; do not attempt to exploit or scan applications outside of scope. Illustrative configurations may require adjustments according to the organization's **CodeQL CLI, language, query pack versions, and CI platform**; do not treat them as verified production configurations.

## 2. Four Layers Constituting a CodeQL Result

~~~mermaid
flowchart LR
    A["Source + build config"] --> B["CodeQL extraction / database"]
    C["CodeQL CLI + packs + versions"] --> D["Query/suite selection"]
    B --> E["Analysis"]
    D --> E
    E --> F["SARIF / findings / diagnostics"]
    F --> G["Triage + CI/CD policy"]
~~~

A result is only trustworthy when **all four layers** are verified:

- **Target:** source commit, modules, languages, and build profile extracted.
- **Analyzer:** valid CLI/extractor and database.
- **Rules:** correct query IDs, suite selection, package versions, and dependency models.
- **Decision:** valid report parsing, triaged findings, and gate evaluated against policy.

If the admin module is missing from the database, adding more security queries will not make that module appear. If the code is fully extracted but a critical query is not included, expanding the build does not replace **query selection**. These two types of coverage must be tracked independently.

### 2.1. CodeQL's Position Compared to Semgrep and ZAP

| Tool | Primary Question | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| **Semgrep** | Which source/rule/taint patterns show dangerous signs? | Runtime behavior across real users and tenants |
| **CodeQL** | Which semantic queries / source→sink paths match the model? | That every custom framework/route is modeled and reachable |
| **OWASP ZAP** | What does the running application return for in-scope requests? | Visibility into all source paths and business policies |
| **API/authorization tests** | Are users A/B permitted to act on objects/tenants per contract? | Automatically discovering every bug for which no test was designed |

The right query pack can improve SAST quality, but **does not replace authenticated DAST**. Nor should a CodeQL result be promoted to a **confirmed exploit** solely because a source→sink trace exists; models, guards, and runtime context must be checked.

## 3. Essential Terminology: Query, Suite, Pack, and Library

| Concept | Content | Role |
| --- | --- | --- |
| **Query** | A QL file containing logic to find points of interest; usually includes metadata | Unit of detection/evaluation |
| **Query suite** | Configuration selecting a set of queries by path, pack, or properties | Decides which queries are run |
| **Query pack** | CodeQL package distributing queries, metadata, and dependencies | Unit of installation/release/reuse |
| **Library pack** | QL library package supporting other queries, not necessarily containing runnable queries | Reusing data/function models |
| **Pack dependency** | Package/library required by a query pack for analysis | Affects compatibility and reproducibility |
| **Query metadata** | ID, name, description, kind, precision, severity, tags, etc. | Displaying findings and classification |
| **CodeQL database** | Extracted code model for a specific language/build | Input against which queries execute |
| **SARIF** | Static findings report format | Code scanning/CI integration, does not self-prove TP |

A **query suite is not identical to a pack**: a suite selects which queries run; a pack packages and versions queries and libraries. A pack can be included in multiple suites; a suite can select queries from multiple packs depending on configuration and tool version.

### 3.1. Responsibility Diagram

~~~text
Company query pack (versioned)
    |-- qlpack metadata and dependencies
    |-- Custom SQL/authorization queries
    |-- Shared QL helper libraries
    |-- Tests and fixture expectations
    '-- Query suite(s) or documented selection policy

CI configuration
    |-- CodeQL CLI/extractor version
    |-- Database build/extraction command
    |-- Selected suite/pack versions
    '-- SARIF + diagnostics + triage gate
~~~

Do not use “query pack installed” as proof that **every query in the pack ran**. **Resolution/selection** must be checked: which queries were included, which were excluded, and what errors occurred during execution.

## 4. Built-in Query Suites: Choosing by Objective and Noise Level

In supported **GitHub CodeQL code scanning** modes, three query group labels are commonly seen:

- **default**: the default set of queries selected for standard analysis; favors curated queries for relevant signal.
- **security-extended**: expands the scope of security checks, which can increase both coverage and the number of alerts requiring triage.
- **security-and-quality**: adds queries related to code quality/correctness alongside the security group in supported configurations.

Exact names and contents of query suites may vary by **language, CodeQL version, and execution mode**. When using the **CLI directly**, suite/query pack paths and selection syntax may differ from short labels in **GitHub Actions/code scanning**. **Do not assume suites are immutable query sets**, and do not assume the severity of every alert increases with the suite name.

### 4.1. Initial Selection Matrix

| Need | Starting Point | What to Verify |
| --- | --- | --- |
| PR needs fast, low-noise signal | Appropriate default set | Query IDs, latency, precision |
| AppSec wants to dig deeper into a sensitive module | Supplement with supported security-extended group | New alerts, FPs, and query runtime |
| Review both code quality and security | security-and-quality group where appropriate | Separate security gate from quality warnings |
| Little-modeled internal frameworks/wrappers | Custom queries and/or model extensions | Tests, source/sink semantics, maintenance |
| System requires strict policy reporting | Approved and version-pinned suite/pack | Audit, review, waivers, coverage |

Do not enable all three groups in an **arbitrary overlapping manner** and then use result counts as vulnerability counts. First inspect **inclusion relationships across selections for the exact CodeQL version**, then report the **final executed query IDs**.

## 5. Start from Project Risk, Not from the Longest Query List

A useful query suite must match the project's **language, frameworks, dependencies, architecture, and trust boundaries**. For example, a team developing a **Java Spring REST API** has the following surfaces:

~~~text
Entry points:
  Request path/query/body, HTTP headers, message consumers
Trust boundaries:
  Unauthenticated / authenticated, role, tenant, partner API
Sensitive operations:
  SQL/NoSQL queries, file access, process invocation, redirects,
  template rendering, outbound HTTP, JWT/session verification
High-value assets:
  Identity records, reports, orders, administration functions
~~~

If the team only selects a query about string comparison because it runs fast while completely omitting input→SQL queries, a “0 alerts” result will not answer the SQL injection objective. Conversely, running every generic query without modeling a custom **AuthorizationService** does not prove **BOLA** has been checked. A **query coverage plan** and **supplementary runtime checks** are needed.

### 5.1. Six Decision Questions

1. **What flaw classes do we want to detect?** Which CWE/OWASP categories, assets, threat models, and sensitive data are affected?
2. **Which languages and frameworks?** Java/Kotlin, JavaScript/TypeScript, Python, C/C++, etc., and corresponding supported versions/plugins?
3. **Are sources and sinks modeled?** Custom controller wrappers, data transfer objects, ORM helpers, sanitizers, validators?
4. **What kind of evidence is needed?** A code spot worth reviewing or a full source→sink path? Is runtime evidence mandatory?
5. **What is the cost of detection?** Query runtime, false positive count, stability on a monorepo, triage cost?
6. **Where are decisions made?** PR feedback, build gate, nightly deep analysis, or specialist review?

### 5.2. From Requirements to Query Testing

| Security Objective | Query Type to Evaluate | Condition for Useful Results |
| --- | --- | --- |
| User input must not be concatenated into SQL | Dataflow/taint from input to SQL execution | Controller/service/repository and parameterization are modeled |
| Do not disable TLS/hostname verification | Pattern/semantic check for client configuration | Correct HTTP library, test-only vs production code |
| Do not use untrusted deserialization | API/sink and type-flow queries | Data source, class restrictions, and reachability known |
| Do not allow arbitrary open redirects | Source→redirect sink with allowlist model | Distinguish route maps from raw targets |
| Do not use weak cryptography | Queries on algorithms/modes/constants | Distinguish legacy/test-only/production |
| No cross-tenant data leakage | Queries/code review on authorization guards | Must add negative A/B API tests due to business semantics |

**Not every requirement has a ready-made query.** A gap must be recorded as a **coverage gap**, rather than forcing unrelated queries to be tagged to “fill the checklist.” For complex authorization bugs, CodeQL can provide leads, while **API integration/DAST** tests actual behavior on A/B fixtures.

### 5.3. Classifying Rules by Maturity

| Group | Signal | Suggested Placement |
| --- | --- | --- |
| **High-signal core** | Verified on real/lab code, low noise, significant impact | PR gate per policy |
| **Extended security** | Broader scope, may need additional triage | PR review or build/nightly |
| **Experimental/custom** | New rule, insufficient data to assess FP/FN | Observe-only, separate report |
| **Quality/maintainability** | Does not necessarily indicate a security vulnerability | Separate quality workflow |
| **Deprecated/disabled** | Replaced or end-of-support with reason | Remove via process and audit |

A low-precision query is not useless: it can be very helpful in **on-demand security reviews**, though it may not yet be suitable for automatically blocking every PR.

## 6. Understanding the Metadata of a CodeQL Query

CodeQL queries use metadata so readers and platforms understand **what the query does, how results are displayed, and expected precision**. Key fields:

| Metadata | Purpose | Common Pitfalls |
| --- | --- | --- |
| **@name** | Descriptive name of the alert/query | Should not be changed arbitrarily, breaking display continuity |
| **@description** | Explains the property being checked | Avoid claiming exploitation if it is only an indicator |
| **@id** | Stable identifier for tracking results | Duplicate IDs hinder triage/correlation |
| **@kind** | Query type, e.g., problem or path-problem | Output/select format must match |
| **@problem.severity** | Diagnostic level for a problem | Not synonymous with CVSS or business impact |
| **@precision** | Expected accuracy level of query logic | Not the TP probability for a specific alert |
| **@tags** | Security/CWE/quality groups or taxonomy | Tags do not replace evidence |
| **@security-severity** | Metadata used for security severity scoring where applicable | Must not be treated as verified runtime impact |

Not every field is mandatory for every query type. Supported metadata may vary by version and query kind; when releasing a pack, **validate metadata using the corresponding CLI**.

### 6.1. Example Callsite Inventory Query for Learning Metadata

~~~ql
/**
 * @name Review calls to SQL execution methods
 * @description Inventory calls named executeQuery for authorized code review.
 * @kind problem
 * @problem.severity recommendation
 * @precision low
 * @id training/java/review-execute-query
 * @tags security
 */
import java

from MethodAccess call
where call.getMethod().getName() = "executeQuery"
select call, "Review SQL construction and parameter binding here."
~~~

This is an **inventory-oriented practice query**, not a high-precision SQL injection detection query. An application safely using **PreparedStatement** can still call `executeQuery`; matching the method name only indicates a spot worth reviewing. The QL API and metadata must be cross-checked against the **CodeQL Java library version** used in actual execution.

### 6.2. When to Use path-problem?

For taint analysis tasks, triagers usually need:

~~~text
Source: SearchController.category
  -> Service.search(category)
  -> QueryHelper.appendSql(category)
  -> Statement.executeQuery(sql)
Sink: SQL execution
~~~

A **path-problem** query can report a path with source, sink, and propagation steps according to the model. It **does not automatically prove the path is reachable at runtime** or that every wrapper has accurate semantics. Creating a `path-problem` query requires configuring the corresponding flow/path graph, **not just changing @kind** on a `problem` query while keeping the same `select`.

### 6.3. IDs and Severity Require Governance Policy

For example, the ID **training/java/review-execute-query** is a **governance key**. When making minor logic changes that still test the same hypothesis, you can keep the ID and bump the pack version. Changing completely from “inventory calls” to “confirmed SQLi” is a **major semantic change**: ID, metadata, finding migration, and deduplication must be reviewed to avoid merging incompatible historical reports.

## 7. Query Suites: Rules for Selection, Filtering, and Exclusion

A **query suite** typically describes **the set of selected queries** using paths, pack/query selectors, and metadata filters within the capabilities of the CodeQL version. The goal is to create a **reproducible selection**, rather than creating a directory and assuming the CLI will pick everything by default.

### 7.1. Three Usage Models

- **Default/built-in suite:** uses the query group provided with CodeQL code scanning.
- **Project suite:** adds/removes queries with justification based on assessed languages and risks.
- **Focused suite:** a set of SQL/dataflow, TLS, crypto, or auth review queries run when a PR touches sensitive areas.

Model example:

~~~yaml
# Selection model, not verified .qls syntax for all CLI versions.
selection_policy:
  name: java-security-pr
  baseline: reviewed-built-in-security-queries
  include_custom_pack:
    pack: team/java-security
    version: pinned-release
  require_query_ids:
    - training/java/review-execute-query
  exclude_with_review:
    - id: experimental-high-noise-query
      reason: pending calibration
      expires: defined-by-policy
~~~

This is **illustrative policy data**, not an executable `.qls` file. When creating an actual `.qls` file, you must use the exact **selector grammar** of the deployed CodeQL CLI and verify the resolved query list.

### 7.2. Risks of Overly Simple Filtering by Severity or Tags

Some queries carry the **security** tag, some queries belong to multiple categories, and metadata can change between versions. If CI only filters by the string `"High"` without matching the schema, it may drop critical queries entirely. Do not turn **query metadata** into the sole condition for considering code vulnerable without review:

- Query selection is based on **risk and capability**, not just “select all security tags.”
- Severity/precision help **organize triage and gates**, not prove TP by themselves.
- When adding a new query pack, run a **dry-run resolution/list selected queries** using the supported CLI.
- If a query is excluded to reduce noise, record **ID, reason, approver, review date, and coverage impact**.

## 8. Query Pack: Minimum Structure and Responsibility of Each File

An internal query pack allows a team to distribute query sets across multiple repositories without copying individual QL files into every project. In modern CodeQL workflows, the **qlpack.yml** file declares the package name, version, and pack dependencies; the CodeQL CLI provides commands for **installing, testing, analyzing, and publishing**. You must distinguish **a directory containing query files** from **a pack with metadata/dependencies and controlled releases**.

### 8.1. Suggested Directory Structure

~~~text
java-security-pack/
  qlpack.yml
  codeql-pack.lock.yml          # when generated by the CLI version in use
  queries/
    ReviewSqlExecution.ql
    ReviewRedirectTarget.ql
  lib/
    CompanySources.qll
    CompanySinks.qll
    CompanySanitizers.qll
  suites/
    pr-reviewed.qls
    extended-review.qls
  tests/
    review-sql-execution/
      Test.java
      ReviewSqlExecution.expected
  docs/
    CHANGELOG.md
    RULES.md
    REVIEW_POLICY.md
~~~

This is a **reference layout**, not a pack created on disk in this exercise. Naming/formatting of **test expectations, QL test directories, and config files** must match the conventions of the installed CodeQL CLI and test framework. Not every pack is required to have every directory shown here.

### 8.2. Simple qlpack.yml Example

~~~yaml
# qlpack.yml in a Java learning pack.
name: training/java-security
version: 0.1.0
dependencies:
  codeql/java-all: "*"
~~~

**Version note:** the `*` wildcard here is only convenient for **initializing a learning sample**, not a good choice for reproducible builds. In real projects, choose a **reviewed compatible version range**, install dependencies, record the **CLI-supported lockfile**, pin the compiler/CodeQL CLI, and retest when upgrading dependencies. Do not substitute an arbitrary guessed version number without checking compatibility.

The name **training/java-security** is a fictional lab name. Actual released packages need an **organization-owned namespace/scope**, because package names and registry origins directly affect supply chain security.

### 8.3. How Does a Library Pack Differ from a Query Pack?

For example, **CompanySources.qll** defines how to identify input sources from an internal HTTP wrapper. It **does not generate an alert merely by being imported**. A query uses that library and decides:

- Which sources are untrusted.
- Which steps data can propagate through.
- Which sinks represent sensitive operations.
- Which sanitizers/barriers eliminate a path.
- How the final result is presented.

When updating a library model, **multiple dependent queries can change results simultaneously**, even if the query files themselves did not change. Therefore, query pack governance must track both **QL library dependencies and model extensions**, not just `.ql` files.

### 8.4. Who Owns the Pack?

| Role | Responsibility |
| --- | --- |
| **AppSec/query maintainer** | QL logic, metadata, query tests, security classification |
| **Language/framework owner** | Verify Java/Spring/custom wrappers are accurately modeled |
| **CI/platform owner** | Runners, version pins, registry, artifacts/SARIF, and scan health |
| **Application owner** | Assess relevance, affected assets, FP/TP, and remediation |
| **Risk/release approver** | Blocking rules, risk acceptance, and time-bound exceptions |

Do not grant permission to **disable a mandatory query and self-approve** on the same PR from an untrusted source. Changes affecting gates require **segregated review**, audit trails, and linkage to policy versions.

## 9. Lifecycle of Creating, Testing, Installing, and Publishing a Pack

~~~mermaid
flowchart LR
    A["Propose rule / threat model"] --> B["Create query and metadata"]
    B --> C["QL compile + tests"]
    C --> D["Run vulnerable/fixed sample suite"]
    D --> E["Review FP/FN and coverage"]
    E --> F["Approve version + dependency lock"]
    F --> G["Publish trusted registry"]
    G --> H["Consume pinned version in CI"]
    H --> I["Monitor alerts, drift, rollback"]
    I --> A
~~~

### 9.1. Incremental Operational Workflow

1. Create a **pack manifest** in an authorized lab directory.
2. Add the first query with **ID, metadata, and a testable objective**.
3. Install **compatible dependencies** using the CodeQL CLI.
4. Check **query compilation and test fixtures** using the CLI's framework.
5. Use a **database of the right language and complete source** to run analysis.
6. Compare results against prepared **vulnerable, fixed, and benign cases**.
7. Review **changes to the selected query set**, metadata, and messages.
8. Lock/version dependencies and write a changelog.
9. Publish via an **authorized registry**, using least-privilege write permissions.
10. Have projects consume the **approved version**, with a rollback mechanism.

### 9.2. Commonly Used CLI Commands

~~~bash
# Run in the lab directory containing qlpack.yml.
codeql version
codeql pack install

# Check/help for the specific version before adopting an official workflow.
codeql pack --help
codeql database analyze --help
codeql test run --help
~~~

These commands are **examples for an environment with CodeQL CLI installed**, not run in the current repository during STEP 4. `codeql pack install` resolves dependencies based on pack metadata/lockfile and current CLI config. Verify **registry access, network policy, CLI version, and lock state** rather than taking exit code 0 alone as proof every query executed.

### 9.3. Do Not Publish a New Pack from an Unapproved PR

The publishing pipeline should run only on **trusted jobs on protected branches/tags** with a publish token, and verify:

- Build/tests and result comparisons PASSED.
- Changelog, ID/metadata changes, and migration notes are clear.
- Namespace, source commit, and package version cannot be silently substituted.
- Registry access permissions are restricted, preventing dependency substitution.
- Reviewers approved changes to **logic, sanitizers, and scope**.
- Consumers have a way to **pin versions and roll back**.

Do not expose tokens with publish permissions in jobs directly running PR code from forks.

## 10. Selecting Queries by Language and Extracted Database

**CodeQL queries must match the corresponding database language and model.** A Java pack cannot automatically be used like a Python pack on a Python database simply because both check for SQL injection. For multi-language repositories, a **separate query selection strategy per database/language** is required.

### 10.1. Monorepo Example

~~~text
monorepo/
  gateway-ts/          TypeScript HTTP gateway
  orders-java/         Java Spring service
  reports-python/      Python worker
  shared-policy/       Configuration and security policy
~~~

Allocation:

| Component | Database/Query Scope | Checks Outside CodeQL |
| --- | --- | --- |
| Gateway TypeScript | Appropriate JavaScript/TypeScript query packs | Route mapping, auth middleware tests |
| Orders Java | Java/Kotlin pack and Java dataflow queries | Object-level authorization A/B |
| Reports Python | Python query pack and supported models | File/input validation tests |
| Shared policy | Config/policy checks in appropriate formats | Deployment policy validation |

Do not conclude **“CodeQL scanned the full monorepo”** if only a database for **orders-java** was created. Each language must record **source inventory, extraction status, selected queries, and report**.

### 10.2. Java Specifics and Internal Frameworks

In a Java Spring service, data sources can come from:

- `@RequestParam`, `@PathVariable`, `@RequestBody`, or HTTP headers.
- GraphQL resolvers, message consumers, or RPC handlers.
- Custom wrappers like `RequestContext.getUntrustedValue()`.

Sinks can pass through:

- JDBC/ORM/SQL builders, subprocesses, file handling.
- HTTP redirects, template renderers, unsafe HTML contexts.
- Custom internal utility functions.

If default queries do not model a custom wrapper, the team may need **custom dataflow models, library additions, model packs**, or appropriate integration tests. Do not treat every custom validator as a sanitizer merely because its name contains **validate**; understand **which transformations actually render input safe at a specific sink**.

### 10.3. Extraction and Query Selection Have Different Denominators

~~~text
Expected Java modules: 4
Extracted Java modules: 3
Expected high-priority query IDs: 18
Resolved/executed queries: 18

Conclusion:
  Query selection coverage may be 18/18.
  Source/module coverage is only 3/4.
  Overall required SAST completeness is NOT PASS.
~~~

Conversely, 4/4 module coverage while executing only 10/18 mandatory queries also **fails**. Both dimensions must be reported separately so one gap is not masked by zero alerts.

## 11. Managing Query Pack Dependencies and Versions

A query pack depends on CodeQL libraries, language models, and internal helper packs. Changing versions can cause:

- Queries to stop compiling due to QL library API changes.
- Source/sink/sanitizer models to change, altering the number of taint paths.
- A query to receive updated metadata, precision, severity, or message.
- New queries to be added or old queries to stop being selected.
- Analysis to run slower/faster even when application code is unchanged.

Therefore, “CodeQL CLI version pinned” is **not enough** if dependency packs can update silently, or if CI uses an alias pointing to a different package between runs.

### 11.1. Four Versions That Must Be Recorded

| Artifact | Illustrative Example | What It Is Used For |
| --- | --- | --- |
| CodeQL CLI/extractor | CLI version pinned by CI | Extraction and engine behavior |
| Built-in query pack | Name + resolved version | Official executed query set |
| Custom query pack | `training/java-security` version `0.1.0` | Internal rules |
| Library/model dependencies | Resolved package versions/lockfile | Source/sink/dataflow semantics |

Additionally, record **source commit, database build config, and query selection policy version**. If an alert disappears after upgrading a query pack, it must not be marked **FIXED** while the code or deployment has not been patched.

### 11.2. Pinning with Lockfiles and Trusted Sources

A reproducible workflow should:

1. Declare dependencies with **compatible version constraints**, not unconditional `latest`.
2. Resolve and record the lockfile generated by the CodeQL CLI in use, if supported by the workflow.
3. Commit the lockfile to version control per organizational convention.
4. Pin the CodeQL CLI/extractor and runtime for each job.
5. Use approved registries/namespaces; restrict publish rights and dependency substitution.
6. Verify actual resolved pack versions in logs/artifacts.
7. Update dependencies only via PRs with query tests and review.

**A lockfile does not guarantee everything is immutable** if runners, compilers, source, build flags, or code scanning policies change. It is part of the **provenance chain**, not a replacement for full CI controls.

### 11.3. Changelogs Must Not Simply Say “Upgraded CodeQL”

~~~text
Pack: team/java-security
Old version: 1.3.1
New version: 1.4.0
Changed query IDs:
  + team/java/sql-custom-wrapper
  ~ team/java/unsafe-redirect-target
Model change:
  CompanyRequestContext.getInput now considered untrusted
Observed benchmark delta:
  New paths in Orders and Reports services
Compatibility:
  Validated with pinned CodeQL CLI and Java library
Gate policy:
  New query observe-only for one reviewed evaluation cycle
Rollback:
  Reinstall approved pack version 1.3.1
~~~

This is an **internal changelog template**. Numbers and IDs do not assert that such a pack exists. If a source model is expanded, report **new findings due to enhanced detection capability**, rather than hastily calling all of them code regressions.

## 12. CLI Practice: Analyzing the Right Database with the Right Query Selection

A good way to learn CodeQL is to separate four steps: **create database → resolve queries/packs → analyze → verify report and coverage**. Do not combine them into one command and ignore logs when the report is empty.

### 12.1. Java Maven Lab Example

~~~bash
# Example for a Java lab repository buildable with Maven.
codeql version
codeql database create codeql-db --language=java --command="mvn -B -DskipTests package"

# Analyze using an approved query/suite.
# Replace <approved-query-spec> with a compatible suite path or pack spec.
codeql database analyze codeql-db <approved-query-spec> \
  --format=sarif-latest --output=codeql-results.sarif
~~~

These are **illustrative commands**, not run standalone because there is no lab repository or actual query selection. Flags, build modes, and pack specs may vary by CodeQL CLI/version; consult the **help/documentation of the version in use** before putting them into CI. Some languages extract differently from Java; do not assume every project runs Maven.

### 12.2. How Query Selection Differs Between CLI and Code Scanning

- With the **CLI directly**, the operator can specify query files, suites, directories, or pack specs per CLI capabilities; **actual query resolution** must be verified.
- With **GitHub CodeQL code scanning**, default, extended, or custom query packs can be selected through the workflow/code scanning configuration mechanism.
- Do not assume a short label like **security-extended** is a valid `.qls` path for every CLI command.
- Use a **run manifest of query IDs** as the final source of evidence, rather than relying on a pack/suite name in a ticket.

Verification commands to know how to use before automating:

~~~bash
codeql resolve queries --help
codeql pack --help
codeql database analyze --help
codeql test run --help
~~~

**Do not copy a help command's output as query coverage.** After choosing a suite/pack, execute resolution with the current syntax, save the list of **selected IDs/paths**, and handle no-queries, missing-dependencies, or query-compilation errors.

### 12.3. Analysis When Multiple Query Sets Are Needed

~~~text
PR fast scan:
  reviewed core security selection
  selected custom rules marked production-ready

Build/full scan:
  core + approved extended queries
  custom dataflow rules for internal framework

Nightly/security investigation:
  deeper/experimental rules where justified
  findings delivered to review instead of automatic blocking
~~~

This is an **allocation strategy**, not a mandate that every team have three query sets. If the same query runs repeatedly across stages, results must be **deduplicated by source commit, query ID, path, and asset** to avoid creating duplicate tickets.

### 12.4. SARIF Reports Must Be Tied to Provenance

~~~text
run_id: codeql-java-lab-008
source_commit: abc123-lab
database_language: java
extraction_status: complete-for-required-modules
codeql_cli_version: pinned-version
query_selection: approved-pr-suite-v2
resolved_query_ids: recorded-list
pack_versions: recorded
queries_failed_to_compile: 0
sarif_parse_status: PASS
scanner_exit_status: 0
~~~

Store reports and diagnostics with **appropriate ACLs**: SARIF may contain code snippets, dataflow paths, file locations, and internal system details. Do not publish unredacted artifacts from private repositories.

## 13. CodeQL Code Scanning Configuration Example

In GitHub CodeQL code scanning, a custom configuration can select an extended query set or custom pack via platform-supported mechanisms. The following example only **illustrates intent**, not a complete GitHub Actions workflow:

~~~yaml
# CodeQL config example; check schema and pack availability before applying.
name: "Reviewed CodeQL configuration"
queries:
  - uses: security-extended
packs:
  java:
    - training/java-security@0.1.0
~~~

In actual use, check:

- Pack **training/java-security@0.1.0** actually exists on the registry and the runner has read access.
- Language name **java** matches the supported CodeQL analysis job.
- Extended query sets and custom queries have the **right inheritance/selection relationship** for the version.
- CodeQL Action/workflow is pinned per policy and has **least-privilege permissions**.
- **Custom config does not automatically configure builds, database extraction, or private registry access.**
- Mechanisms exist to detect **query selection failure** and prevent reporting PASS on misconfiguration.

### 13.1. When to Use Per-Repository Config vs Centralized Packs?

| Organization Model | Pros | Risks |
| --- | --- | --- |
| Per-repository config | Easy to tune per app/language | Drift, copy-paste, and unreviewed query disabling |
| Central pack + light repo config | Reusable rule logic, clear versions | Requires publish/compatibility process and registry management |
| Shared queries without version pins | Fast initial rollout | Silent result changes, hard to roll back |
| Domain-specific packs (auth/SQL/crypto) | Optimized selection per asset/risk | More dependencies, need to manage overlap |

A balanced model: **core suites owned at the organizational level**, repositories declare **languages and approved add-on packs**, and CI records **resolved queries** after execution. Do not allow a config file inside a PR to disable mandatory policies without a trusted evaluator.

### 13.2. Do Not Use a Config File as Proof a Scan Ran

A repository may contain a config file with `security-extended`, yet the actual workflow uses a different config, the run was skipped, or the package failed to download. Verify the **effective configuration**, engine logs, and final output. A declared query pack version that fails to resolve must be **DEPENDENCY_FAILURE**, never interpreted as “no findings.”

## 14. Verifying Pack Installed Does Not Guarantee Queries Executed

For example, a repository declares pack **team/java-security**, yet the final suite selects only default queries and drops all internal queries. The pack install command may succeed and SARIF still shows 0 findings, yet **the required custom SQL wrapper check was never performed**.

### 14.1. Three Lists Are Needed

~~~text
Required queries (policy):       24 IDs
Resolved selected queries:       24 IDs
Successfully executed queries:   23 IDs
Failed/unsupported query:         1 ID

Result:
  Selection coverage = 24/24
  Execution coverage = 23/24
  Required query gate = PARTIAL, not PASS
~~~

A query can resolve yet **fail to compile or execute**. Distinguish at least:

- **NOT_SELECTED:** required by policy but omitted by suite.
- **DEPENDENCY_FAIL:** missing pack or incompatible version.
- **COMPILE_FAIL:** QL/library code error.
- **EXECUTION_FAIL:** runtime/resource/timeout error.
- **EXECUTED_NO_RESULT:** ran validly, reported no findings.
- **EXECUTED_WITH_RESULTS:** ran validly, emitted observations needing triage.

Do not collapse error or unexecuted states into “zero vulnerabilities.” Only **EXECUTED_NO_RESULT** means “no detections within executed queries”; even then, full source/module coverage is still required.

### 14.2. Do Not Count SARIF Lines to Count Queries

A query can run and produce **0 results**, so it may not appear in the alerts list the way some parsers interpret it. Keep the **query execution manifest, tool diagnostics, and selection report**; do not infer how many queries ran from the SARIF result count.

### 14.3. When a Query Runs Multiple Times

| Case | What to Record |
| --- | --- |
| Same query run in PR and build | Commit/database/query version to deduplicate observations |
| Same ID appears from two packs | Check namespace conflicts and source of truth |
| Old query replaced, ID changed | Migration mapping and ticket status |
| Query runs only on Java DB, not Python DB | Language applicability; do not mark missing coverage if inapplicable |
| Query temporarily disabled | Owner, rationale, expiry, and alternative checks |

If policy mandates a specific query, swapping to an equivalent query requires **equivalent evidence and approval**, not just a similar description name.

## 15. Testing Custom Queries Before Promoting to a Quality Gate

An internal query pack without **unit tests/query tests** will struggle to catch regressions when upgrading CodeQL libraries. The testing process should include **intentionally vulnerable and safe code sets**, each case specifying why it should or should not alert.

### 15.1. Intentional Controls

| Case | Sample Code | Expectation |
| --- | --- | --- |
| SQL-01 | HTTP input concatenated directly into SQL syntax and executed | Taint query should report path |
| SQL-02 | Uses `PreparedStatement` value binding | Must not report the same SQL injection hypothesis |
| SQL-03 | Constant SQL literal, no user input | Must not report injection solely due to `Statement.executeQuery` |
| SQL-04 | Input flows through internal wrapper to SQL | Detect if wrapper is modeled |
| REDIR-01 | Untrusted URL into redirect sink | Report if policy mandates local-only routes |
| REDIR-02 | Input is only a key into a static route map | Must not report open redirect under same hypothesis |
| TLS-01 | Production client disables certificate validation | Review/report per rule |
| TLS-02 | Valid CA/trust store with test certificate | Must not report disabled verification |
| AUTH-01 | BOLA due to missing ownership guard | May require negative API tests; do not force static query to self-prove |

**SQL-03** distinguishes a **callsite inventory query** from a **taint-based security query**. For an inventory query, reporting SQL-03 may be right per query contract; for a query claiming to detect SQL injection, it would be a **false positive**. Evaluation must follow the **query specification**, rather than applying an immutable ground truth across all query types.

### 15.2. Why Are Both Positive and Negative Tests Needed?

A query tested only on unsafe samples is easily tuned to match all calls, falsely flagging valid ones too. A query tested only on “clean” samples can be silenced without detecting anything. A good test suite has:

- A simple **positive case** to prove the rule still fires.
- A **cross-function positive case** to verify dataflow across services/helpers.
- A **negative safe coding case** to verify sanitizers/parameterization.
- A **benign look-alike case** superficially similar without violating policy.
- A **framework-specific case** for actual libraries in use.
- A **regression case** from a previously triaged false positive/false negative.

### 15.3. Managing Expected Test Output

CodeQL query testing typically compares **actual results against expected output** of test fixtures via CLI mechanisms. Files like `.expected` should be updated intentionally after a reviewer confirms the logic is correct, **never regenerated and committed wholesale** just to turn tests green.

~~~bash
# Run in the prepared query pack/test fixtures workspace.
codeql test run
~~~

This is a general command pattern; select the right directories/test paths and options for the CLI version. Record **total test cases, passed/failed/skipped, query compilation errors, and runtime**, not just a single aggregate exit code.

### 15.4. Diagnosing Test Failures

| Symptom | Likely Cause | Action |
| --- | --- | --- |
| Query does not compile | Library API/QL syntax changed | Fix query/library compatibility |
| Positive does not report | Missing source/sink model or overly narrow filter | Inspect flow, query selection, and test DB |
| Negative is reported | Unmodeled sanitizer/barrier or overly broad query | Adjust model, review false positive |
| Query passes but test fixture fails to build | Test harness missing dependency/sources | Fix setup; do not count as TP/TN |
| Test expected changes after pack upgrade | Data/query semantics changed | Review every delta before accepting |

## 16. Modeling Sources, Sinks, Barriers, and Custom Frameworks

The strength of dataflow analysis is showing **which steps untrusted data takes to reach sensitive behavior**. However, accuracy depends on **data models and function semantics**.

### 16.1. Java Spring Example with Intermediate Helper

~~~java
// VULNERABLE LAB EXAMPLE: synthetic database only, do not deploy to production.
@GetMapping("/lab/search")
List<Doc> search(@RequestParam String category) {
    return searchService.find(category);
}

List<Doc> find(String category) {
    return queryHelper.searchByCategory(category);
}

List<Doc> searchByCategory(String category) {
    String sql = "SELECT id FROM lab_docs WHERE category = '" + category + "'";
    return labJdbcClient.queryRaw(sql);
}
~~~

The source is **category from the request**; the sink is **labJdbcClient.queryRaw** if that method executes raw SQL per the assumed contract. If the CodeQL model only recognizes JDBC `Statement.executeQuery` and **has no model for queryRaw**, the path may be missed. That is why **helper implementation, QL models, and test fixtures** must be inspected.

### 16.2. Fixed Version

~~~java
// Fix idea at the repository layer; signatures are illustrative.
List<Doc> searchByCategory(String category) {
    return labJdbcClient.queryBound(
        "SELECT id FROM lab_docs WHERE category = ?",
        List.of(category)
    );
}
~~~

The difference is **binding category as a data value**, not concatenating it into SQL syntax. A helper named `queryBound` can only be considered safe when **its implementation actually uses prepared binding**; do not mark it a sanitizer solely by name. For table/column identifiers, value parameterization does not always apply; allowlists/mapping of structural identifiers are needed.

### 16.3. Pitfall of Modeling Sanitizers Too Broadly

~~~text
Custom sanitizer model:
  Treat every call to sanitizeInput(x) as fully safe

Reality:
  sanitizeInput removes HTML tags
  but does not protect SQL syntax or shell commands

Result:
  SQL/command taint paths may disappear incorrectly.
~~~

**Sanitizers depend on sink context.** HTML encoding does not make input safe for SQL, path traversal, or shell. A library model change can make dozens of alerts vanish **without changing a single line of application code**. That is a **query/model regression** to inspect, not a remediation achievement.

### 16.4. Negative Controls for Each Barrier

| Code Variant | Actual Protection | SQL Taint Query Expectation |
| --- | --- | --- |
| Removing single quotes via `replace` only | Not a reliable general SQL defense | Do not treat as fully sanitized |
| `PreparedStatement` binding values properly | Protects SQL value context | Eliminates that SQL injection flow if model is accurate |
| Input length check | Limits size only, does not block SQL syntax | Do not treat as a complete SQLi barrier |
| Input selects route ID from server-side map | Protects open redirect per policy | May eliminate unsafe redirect path |
| Function named `safeSql` | No guarantee if executing raw | Do not trust function names |

## 17. Model Packs and Query Packs: Related but Not the Same

**Model packs/data extensions** are a way some CodeQL workflows add information about **external frameworks/libraries or custom APIs** without rewriting entire queries. Mechanisms, schemas, and support vary by CodeQL/language/version. Distinguish:

- **Query pack:** contains query logic and metadata leading to results.
- **Library pack:** provides QL predicates/classes used by queries.
- **Model pack/extension:** adds or modifies models such as sources/sinks/summaries per framework capabilities, potentially affecting existing queries.

For example, a model adding **CompanyRequestContext.getUntrustedValue** as a source, or **CompanyJdbcClient.queryRaw** as a sink, can cause existing SQL queries to find additional taint paths. **Increased coverage does not mean the source code itself changed.**

### 17.1. Model Management Checklist

1. Define clear **API signatures, versions, and semantics**; do not model every method named “get” as untrusted.
2. Create **vulnerable/fixed tests** verifying the model takes effect without causing FPs.
3. Ensure models apply only to compatible **languages/libraries/frameworks**.
4. Record **model pack versions and dependency versions** in the scan report.
5. Review **new alerts and disappeared alerts** when models change.
6. Allow rolling back to an approved model if errors occur.
7. Do not grant permission to edit models/policies from untrusted PRs into trusted builds.

A model pack does not validate **runtime object authorization, tenant isolation, or session behavior**; those properties still require integration/DAST tests with proper actor-object fixtures.

## 18. Reading CodeQL Results Properly: A Query Match Is Not Yet a Verified Vulnerability

A result typically carries **query ID, file/line, message, and level/precision metadata**; dataflow queries may also include **code flows**. The triage process should ask:

1. Did the query run on the **right source commit and modules**?
2. Is the query actually **inventorying callsites or detecting a dangerous flow**?
3. If taint-based, is the **source truly untrusted** and the sink truly dangerous?
4. Are there **guards, validations, barriers, or parameterization** modeled inaccurately or missing?
5. In which **build/deployment** is this path reachable?
6. Do asset value, role, tenant, and exposure alter priority?
7. Is there an **authorized DAST/integration test** to verify runtime behavior?
8. Is this a **new finding** or the same root cause/path reported in a prior scan?

### 18.1. SQL Taint Result Triage Example

~~~text
Tool: CodeQL
Query ID: example/java/sql-dataflow
Kind: path-problem
Source: SearchController.category
Sink: CompanyJdbcClient.queryRaw
Intermediate: SearchService.find → QueryHelper.build
Code location: QueryHelper.java
Commit: abc123-lab
Scanner status: PASS
Query/model versions: recorded
Verification: NEEDS_VERIFICATION
~~~

The reviewer must read **CompanyJdbcClient.queryRaw**: does the method directly execute literal SQL or actually parameterize it? A wrapper named `queryRaw` can behave differently across versions; the method name and flow path alone are **not enough**.

If the code actually concatenates input into SQL syntax and executes it, there is a basis to classify it as a vulnerability via **source evidence**. However, to determine exploitability, affected assets, or regressions, testing on a **synthetic DB and authorized lab/staging application** may be required, never using real user data.

### 18.2. Four Frequently Confused Statuses

| Status | Meaning | Action |
| --- | --- | --- |
| **TP / confirmed** | Evidence proves the violation hypothesis | Fix/mitigate, regression test, and assign owner |
| **FP / disproved** | Evidence disproves the hypothesis in context | Record rationale, tune query/model if needed |
| **Needs verification** | Signal exists but evidence is insufficient | Assign reviewer and due date |
| **Scan/setup failure** | Cannot evaluate because CLI/build/query failed | Fix tooling; do not turn into FP |

“Could not reproduce” may occur because **staging runs a different version**, the route is unreachable, the account lacks permissions, or the bug was already fixed. It is not automatically an FP. A finding may be a **duplicate**, yet **affected paths/assets** must still be retained to sign off on the fix.

### 18.3. False Positives Caused by Source/Sink or Barrier Models

| Cause | Symptom | Remediation |
| --- | --- | --- |
| Overbroad source model | Internal constant input marked untrusted | Review source signatures and fixtures |
| Overbroad sink model | Helper only logs/parameterizes yet treated as exec | Review implementation and sink semantics |
| Over-narrow sanitizer model | Parameter binding still tainted into SQL syntax | Add proper barrier in value context |
| Overbroad sanitizer model | HTML escaping hides SQL findings | Narrow barrier to sink context |
| Test-only code in pack artifact? | Result in undeployed fixture | Verify build source set, not just file name |
| Unmodeled framework wrapper | Source→sink path broken | Update model and regression tests |

Do not fix all FPs with a **global exclude** on the query ID. Depending on the cause, adjust predicates/models, metadata, per-location suppressions, or ruleset selection. Check **diff coverage** before and after fixing.

## 19. Severity, Precision, and CI Blocking Policies

CodeQL may display **severity** or **precision** per query metadata. They help prioritize review, but **do not replace vulnerability verification and asset impact assessment**.

### 19.1. Three Dimensions That Should Not Be Merged

~~~text
Finding A:
  query_severity: warning
  query_precision: high
  verification: NEEDS_VERIFICATION
  asset: internal admin endpoint

Finding B:
  query_severity: recommendation
  query_precision: low
  verification: CONFIRMED in lab
  asset: sensitive data export
~~~

Do not assume **A is more severe than B** solely from metadata. Applications must also assess **privileges required, exposure, blast radius, tenant boundary, confidentiality/integrity/availability**, and business policy.

### 19.2. Illustrative Merge/Release Policy

| Signal | Suggested Action |
| --- | --- |
| New confirmed issue exceeds policy threshold | **Block** per asset/risk |
| New unverified high-impact alert | **Needs triage**, hold if policy requires |
| Query lacks sufficient precision for auto-gate | Report/observe-only and measure FP |
| Query pack fails to resolve | **SCAN_FAILURE**, do not allow PASS |
| Database missing critical module | **PARTIAL_COVERAGE**, do not allow full SAST PASS |
| FP finding with evidence/reviewer | Suppress narrowly, record rationale and review date |
| Accepted risk with valid owner approval | Keep as risk accepted, do not change to fixed/FP |
| Fix merged but build/deployment unverified | **FIX_PENDING_VERIFY** |

A good gate separates a **scan-health gate** from a **findings gate**. CodeQL exiting 0 with 0 findings is still insufficient if packs were unselected or source extraction was incomplete.

### 19.3. Should Every Alert from security-extended Block?

A single automatic rule should not be forced across all organizations. When an extended set produces additional findings **with varying precision**, you should:

1. Run on **lab cases and historical code** to measure signal.
2. Triage alerts by query ID.
3. Identify **high-signal** rules for blocking.
4. Keep the rest in **observe/review** with owners and SLAs.
5. Monitor **FP rate, time to triage, and coverage** after every pack upgrade.

This is not “hiding alerts”; reports must retain all findings and statuses, while **merge gate thresholds** are configured differently per risk policy.

## 20. Managing Query Pack Changes Like Security Code Changes

A query pack update can **reduce or increase detection capability across the entire CI**, much like modifying a firewall policy or authorization test. It requires change management rather than being treated as a minor config tweak.

### 20.1. Types of Changes and Impact Levels

| Change | Example | Mandatory Check |
| --- | --- | --- |
| **Add query** | Add SQL helper dataflow | TP/FP and performance on fixtures |
| **Remove query** | Drop redirect rule | Coverage gap and approval |
| **Change query logic** | Narrow source predicate | Diff findings and regression tests |
| **Change sanitizer model** | Add `CompanySanitizers.qll` | Negative + positive model tests |
| **Change metadata/ID** | Rename `@id` | Ticket migration, dedup, audit |
| **Upgrade library** | Change `codeql/java-all` version | Compile/test, query result deltas |
| **Change suite** | Drop a `security-extended` group | Required query set validation |
| **Change runner/CLI** | Upgrade CodeQL version | Extraction, runtime, schema, and compatibility |

### 20.2. Approval Workflow

~~~mermaid
flowchart TD
    A["Change request for pack"] --> B["Review policy and affected query IDs"]
    B --> C["Compile and run query tests"]
    C --> D["Analyze vulnerable/fixed benchmark"]
    D --> E["Diff old vs new findings on sample projects"]
    E --> F{"Signals and coverage acceptable?"}
    F -->|No| G["Revise model or keep experimental"]
    F -->|Yes| H["AppSec + language owner approval"]
    H --> I["Release immutable pack version"]
    I --> J["Canary consumers / observe delta"]
    J --> K["Rollout + monitor + rollback readiness"]
~~~

**Canarying** catches regressions on real code that small query tests miss. Do not allow untrusted PR code to hold **pack publish permissions**, and do not auto-approve pack changes solely because all alerts vanished.

### 20.3. What Data Should a Changelog Contain?

~~~text
Query pack: team/java-security
Release: 1.5.0
Owners: AppSec + Java platform team
Added: team/java/query-unsafe-sql-wrapper
Changed: team/java/redirect-review (new allowlist recognition)
Removed: none
Dependency changes: codeql/java-all within reviewed compatibility range
Test summary: positives, negatives, fixture matrix
Analysis delta: new and disappearing findings by query ID
Supported CodeQL versions: documented by test evidence
Decision: approved, two-week canary before mandatory gate
Rollback package: previous approved version retained
~~~

This changelog is an **example**, not information about an existing package.

### 20.4. When to Bump Versions?

A governance convention may use internal **SemVer**:

- **Patch** for minor bug/metadata fixes if the contract stays compatible.
- **Minor** for adding queries or expanding models with expected coverage changes.
- **Major** when changing IDs/semantics or breaking result contract compatibility.

This is an **organizational convention**, not a claim that all CodeQL pack releases share identical SemVer semantics. Whether bumping patch or minor, **any change causing an important finding to disappear** must be reviewed.

## 21. Integrating Query Packs into CI/CD Without Losing Control

Selecting a CodeQL suite/pack must tie to the **execution point in CI/CD**, not just code properties. Reference workflow:

| Stage | Query Selection | Why? |
| --- | --- | --- |
| Pre-commit | Typically fast Semgrep/linters; local CodeQL optional | Avoid forcing full extraction on developer laptops |
| Pull request | Core queries and high-signal custom pack | Early feedback, block regressions per policy |
| Build/release candidate | Full CodeQL analysis + approved extensions | Full build extraction and artifact provenance |
| Nightly/scheduled | Deep/experimental queries, canary versions | Measure FP/FN/coverage with appropriate quota |
| Post-staging deploy | ZAP and API security tests on identified build | Check runtime/authorization; does not replace CodeQL |

CodeQL can run in **PRs** if CI supports adequate database extraction; there is no rule forcing every CodeQL job to wait until after merge. Some pipelines run CodeQL faster using caches/runners, but they must use **accurate source and query versions**, never reusing reports from old commits.

### 21.1. A Pipeline with Two Gates

~~~mermaid
flowchart TD
    A["PR commit"] --> B["Build/extract required languages"]
    A --> C["Load approved query policy"]
    B --> D["CodeQL database"]
    C --> E["Resolve packs and selected queries"]
    D --> F["Analyze + SARIF + diagnostics"]
    E --> F
    F --> G{"Scan health and required coverage?"}
    G -->|No| X["SCAN_FAILURE / PARTIAL_COVERAGE"]
    G -->|Yes| H["Triage findings and apply risk policy"]
    H --> I{"Unaccepted blocker?"}
    I -->|Yes| Y["SECURITY_FAIL / NEEDS_TRIAGE"]
    I -->|No| J["PASS within documented scope"]
~~~

The **scan-health gate** must be independent of the **findings gate**. If the CodeQL query pack hits a dependency error or fewer queries execute than required, “0 High alerts” must not count as PASS.

### 21.2. Tool-Neutral Gate Specification YAML

~~~yaml
# Governance PSEUDOCODE: not executable GitHub Actions/GitLab CI.
codeql_policy:
  input:
    source_commit: exact_ci_revision
    required_languages: [java]
    required_modules: [orders-api, shared-auth, admin-api]
  queries:
    built_in_selection: approved-security-baseline
    custom_pack: team/java-security
    custom_pack_version: approved-pinned-release
    required_query_manifest: reviewed-list
    disallow_unreviewed_exclusions: true
  evidence:
    require_successful_extraction: true
    require_query_resolution: true
    require_successful_execution: true
    require_parseable_sarif: true
    record_cli_and_dependency_versions: true
  decision:
    reject_missing_required_queries: true
    reject_missing_required_modules: true
    evaluate_confirmed_findings: true
    hold_high_impact_alerts_per_policy: true
    require_owned_risk_exceptions: true
~~~

Values like **approved-security-baseline** and **reviewed-list** must be supplied by the organization. Do not use this sample config as a valid CodeQL file without translating it into the corresponding CLI/CI schema.

### 21.3. Cases That Must Fail Closed

| Symptom | Response |
| --- | --- |
| CodeQL CLI fails during database creation | `SCAN_FAILURE` |
| Build succeeds but source extraction misses sensitive module | `PARTIAL_COVERAGE` |
| Pack version fails to download | `DEPENDENCY_FAIL` |
| Query compilation broken | `QUERY_COMPILE_FAIL` |
| Suite resolves to unexpected empty set | `QUERY_SELECTION_FAIL` |
| SARIF corrupted/unparseable | `INVALID_REPORT` |
| Report uses different commit than PR | `PROVENANCE_MISMATCH` |
| Query completes successfully with confirmed High | `SECURITY_FAIL` per policy |

**Do not use `continue-on-error` to legitimize results:** a job may continue in order to upload diagnostics, but the **aggregate gate must recognize the failure** and must not record a clean status. If a CodeQL upgrade breaks queries, retain the approved version for mandatory gates and handle the upgrade via canarying rather than silently disabling the gate.

### 21.4. Linking Query Versions to Remediation Workflows

A ticket should record:

~~~text
Issue ID: SEC-LAB-204
Affected source commit: abc123-lab
CodeQL query ID: team/java/sql-wrapper
Query pack: team/java-security@1.4.0
QL library dependency: resolved version
Finding status: CONFIRMED
Affected paths: Orders and Reports
Fix commit: def456-lab
Build image: digest recorded
Verification: CodeQL regression + integration API tests
~~~

If the query pack is upgraded to 1.5.0 and the finding no longer appears, do not automatically close the issue before verifying **the code fix is deployed and critical paths are still evaluated by the new query**.

## 22. Supply Chain Security of Query Packs

Query packs are **executable inputs in security builds**: although not production application code, they directly affect **which alerts are detected, what information is read, and whether quality gates PASS**. An untrusted pack source can disable checks or fabricate misleading report data.

### 22.1. Risks to Identify

- **Dependency confusion:** CI pulls a same-named package from an external registry instead of a managed source.
- **Version drift:** unpinned tags/aliases cause different queries to run today versus tomorrow.
- **Unreviewed rule removal:** PR drops a mandatory query to suppress alerts.
- **Overbroad sanitizer model:** a new pack treats dangerous data as “sanitized,” hiding source→sink paths.
- **Publish token exposure:** an untrusted runner holds write permissions for new packages.
- **Report leak:** SARIF inadvertently stores code snippets, internal paths, or secrets.
- **Workflow injection:** a config inside a PR alters trusted policies.

### 22.2. Recommended Controls

1. Use **trusted namespaces/registries**, verifying package ownership and provenance.
2. **Pin versions and dependencies**, never pulling `latest` automatically for required gates.
3. Allow only **trusted release jobs** to publish new packs, with owner approvals.
4. Separate **read-only scan jobs** from jobs with publish/merge/deploy rights.
5. Review model/ruleset/suite changes as **security policy changes**.
6. Store **scan/run/build manifests** to detect silent pack changes.
7. Use **least-privilege CI tokens**, never providing production secrets to fork PRs.
8. Restrict **SARIF/artifact ACLs, redaction, and retention** per policy.
9. Maintain a **rollback package version** and retest upon restoration.
10. Track **external query pack vulnerabilities/maintenance status** when depending on third parties.

A package with high download counts or a name similar to an official pack is not automatically trustworthy. Organizations need clear **sources, owners, versions, and review trails**.

## 23. Case Study: Java Pack Misses SQL Helper Due to Missing Model

### 23.1. Context

Suppose a Java Spring system in a lab has:

~~~text
orders-api/
  OrdersController
  SearchService
  CompanyRequestContext
  CompanyJdbcClient

reports-api/
  ReportsController
  SearchService
  CompanyJdbcClient

CodeQL:
  Required Java modules: orders-api, reports-api, shared-lib
  Built-in security selection: approved
  Custom pack: team/java-security@1.4.0
~~~

In the lab source, input flows from **CompanyRequestContext.getUntrustedValue** through **SearchService** to **CompanyJdbcClient.queryRaw**. This is a **hypothetical model** for learning, not a real repository or an authorized external system.

### 23.2. First Run

~~~text
CodeQL CLI: PASS
Java database extraction: 3/3 required modules
Required query IDs resolved: 18/18
Required query executions: 18/18
Alerts for custom SQL path: 0

Ground-truth fixture:
  HTTP request category flows into SQL syntax through queryRaw
  Query in pack has no source/sink model for custom wrappers
~~~

**Zero alerts** here is a signal to investigate a **query/model blind spot**. If ground truth was verified by a reviewer and the query aims to detect this path, record a **candidate false negative** in detection capability, rather than a missing module/extraction error. Still, verify the query ran on the right build with the right sources.

### 23.3. Improving the Model and Tests

1. Read the implementations of **getUntrustedValue** and **queryRaw**, not just their names.
2. Identify source, sink, and context-accurate propagation.
3. Add **positive fixtures** for Orders and Reports, and a **negative fixture** using parameter binding.
4. Add version-compatible model/library extensions or custom QL logic.
5. Run **query tests** to ensure no false positives on safe variants.
6. In lab CI, using the same commit/database, swap the **pack version** as planned.
7. Diff **new paths and disappeared paths**, run review, and decide on pack deployment.
8. Release the new version, canary on two services, and measure false positives and query runtime.

### 23.4. Example Results After Improvement

~~~text
Pack version: team/java-security@1.5.0
OrdersController -> SearchService -> queryRaw: REPORTED
ReportsController -> SearchService -> queryRaw: REPORTED
SafeSearchRepository -> queryBound: NOT_REPORTED
Module extraction: still 3/3
Query execution: 18/18
Verification: reviewer confirms SQL syntax concatenation in lab
~~~

This is an **illustrative hypothetical result**, not an actual CodeQL benchmark. Both paths may trace back to **one root cause in the shared helper**, yet **two affected services and separate regression tests** must be maintained. If Orders is patched while Reports still uses the old helper, the overall issue must not be marked resolved.

### 23.5. If Many New Alerts Appear After Upgrading a Pack

Do not conclude “the code just introduced dozens of bugs” if only the query model changed. You should:

- Record the **query/pack version delta**.
- Compare source/build commits.
- Separate **newly detected existing risks** from **newly introduced code risks**.
- Triage by **asset, exposure, severity, confidence, and verification**.
- Never bulk-suppress alerts just to make the dashboard look stable.

## 24. Measuring Query Pack Quality Over Time

A good pack does not necessarily have the most queries. It must provide useful, explainable, stable detections that fit within the triage budget.

### 24.1. Quantitative Metrics

| Metric | Denominator or Condition | Notes |
| --- | --- | --- |
| **Query selection coverage** | Required query IDs vs resolved IDs | Must follow current policy version |
| **Execution coverage** | Required selected IDs executed successfully | Failed queries do not count as “no findings” |
| **Source coverage** | Extracted modules/files vs expected | Distinct from query coverage |
| **True positives / false positives** | Triaged findings/cases | Calculated only on sets with ground truth |
| **Recall on benchmark** | Eligible seeded vulnerable cases | Do not extrapolate recall to the whole product |
| **Time to triage** | Alert to disposition | Can be reduced via better messages/codeflows |
| **Query runtime** | Scan wall-clock and per-query logs where available | Note cold/warm caches and runners |
| **Regression stability** | Pack updates causing mismatches/invalid results | Requires both positive and negative tests |
| **New issue coverage** | New risks with matching queries/tests | No single metric suffices |

### 24.2. Illustrative Precision/Recall

On a **reviewed 20-case benchmark** with 12 vulnerable cases and 8 safe ones, a custom pack reports:

~~~text
TP = 9    FN = 3
FP = 2    TN = 6
Precision = 9/(9+2) = 81.8%
Recall = 9/(9+3) = 75%
~~~

These are **illustrative figures**. If 4 cases were missing from the database or queries failed to run, they belong to **NOT_TESTED/PARTIAL_COVERAGE**, never defaulted to TN or FN. Before calculating, define whether the **unit is root cause or source→sink path** and handle duplicates.

### 24.3. Avoiding Counterproductive KPIs

- Reducing alerts by **disabling queries** does not mean better quality.
- Increasing queries without **coverage evidence** does not mean stronger security.
- Reducing runtime by **skipping source modules** can fabricate clean scans.
- The count of **TPs among triaged alerts** is not recall without ground truth on missed bugs.
- Keeping a high-FP query can be reasonable for **manual review**, but not for blocking every PR.

Track **coverage, precision, triage cost, time, and unverified issues** together, then tune suites/packs around the team's specific goals.

## 25. Runbook for Handling Query Pack and Scan Errors

### 25.1. Common Errors

| Symptom | Diagnostic Direction | Do Not Conclude |
| --- | --- | --- |
| Pack fails to download | Registry, scope, token, package name/version, network policy | “CodeQL found no findings” |
| Dependency version conflict | `qlpack.yml`, lockfile, CLI/package compatibility | Blindly switch to wildcard and pass |
| Query compilation error | QL syntax, library API, language/model version | Silently drop query from suite |
| Suite resolves 0 queries | Suite selector, pack path, language, applied config | 0 alerts means safe |
| CodeQL database missing source | Build/extraction command, monorepo module set | All queries inspected the code |
| Query execution timeout | Runtime, resource budget, query complexity | Everything else is clean |
| SARIF schema or upload error | Report validity, artifact permissions, upload process | “CI green” means complete analysis |
| Alert count jumps after upgrade | Query/model delta, code commit, selection changes | All are code regressions |
| Alert count drops after upgrade | Dropped query, barrier model, scope, suppressions | All are fixed |
| Findings duplicated | Same query/path across jobs/packs | One issue became many vulnerabilities |

### 25.2. 10-Step Runbook

1. **Freeze data:** save scan ID, source commit, CLI version, pack version, dependency lock, and selected query manifest.
2. **Check build/extraction:** does the database have the right languages and mandatory modules?
3. **Check pack resolution:** do package names, suites, and query IDs resolve?
4. **Check query execution:** which queries failed compilation/execution, and which completed with no results?
5. **Check report:** does SARIF/JSON parse validly and match the right revision?
6. **Classify the incident:** missing query, library incompatibility, source gap, or finding regression?
7. **Use control benchmarks:** do vulnerable/fixed fixtures still produce expected results?
8. **Controlled reproduction:** on identical source and tool versions, change one variable at a time.
9. **Fix or roll back:** require reviewer and changelog; never silently disable security gates.
10. **Update reports:** store tool errors, coverage, and findings separately, with owners and due dates.

### 25.3. When Queries Are Too Resource-Intensive

A custom query running very slowly can stem from **overbroad predicates, joins/cross-products, recursion, or inefficient dataflow modeling**. You can:

- Narrow targets by **language/module/entry point** if policy permits.
- Optimize predicates/QL libraries by reviewing query evaluation diagnostics.
- Use **small test databases and control cases** to verify logic first.
- Evaluate whether queries can split into **high-signal PR** and **deep nightly**.
- Set timeouts, ensuring **timeouts produce EXECUTION_FAIL/PARTIAL**, never pass.

Never fix slow queries by quietly dropping a critical module from extraction. Every scope change requires an **impact/coverage review**.

### 25.4. When a Verified False Negative Is Discovered

Suppose a lab API has a reviewer-confirmed unsafe source→sink flow, yet the query does not report it:

~~~text
Confirm ground truth on synthetic lab fixture.
Check query is selected and actually executed.
Check extracted source includes every relevant module.
Inspect source/sink/progression and barrier models.
Create regression test for the missing path.
Update query/model with reviewer approval.
Re-run vulnerable and fixed fixtures.
Compare deltas and publish versioned pack.
~~~

If the query was never tasked with detecting that bug class, do not call it a query FN. It may be a **coverage requirement lacking a suitable query**; consider **another custom query, Semgrep, security integration tests, or DAST**.

## 26. Multi-Repository Rollout: Syncing Packs While Preserving App Accountability

In multi-repo organizations, a central pack reduces **rule drift**, yet per-language/framework compatibility testing remains mandatory.

### 26.1. Sample Compatibility Matrix

| Service | Language | Framework | Pack | Required Verification |
| --- | --- | --- | --- | --- |
| Orders | Java | Spring REST, JDBC | Pinned `java-security` version | SQL helper flow, role tests |
| Reports | Java | Spring + custom SQL wrapper | Same pack with custom model | Query model recognizes wrapper |
| Gateway | TypeScript | Node gateway | Separate JS/TS pack | Redirect/input validation |
| Data worker | Python | Async job, no HTTP | Separate Python pack | File/deserialization/TLS rules |
| Admin UI | React | Browser | Appropriate JS/TS suite | DOM rendering and runtime browser tests |

The **same query ID** does not represent the same dataflow across languages. Each language has its own packs and model libraries requiring separate scope governance. Teams can use **org-level policies** for minimum query coverage, while each service reports **inapplicable queries or missing models**.

### 26.2. Canary Rollout by Application Group

~~~text
Phase 1 — Query pack lab tests:
  compatible CodeQL CLI + approved ground-truth fixtures

Phase 2 — Canary:
  Orders and Reports on isolated CI with findings in observe-only mode

Phase 3 — Review:
  new findings, disappeared findings, FP rate, runtime, module coverage

Phase 4 — Expand:
  rollout version pin to services matching compatibility matrix

Phase 5 — Gate:
  promote selected queries only after precision/coverage policy passes
~~~

If a service hits a query compilation failure due to framework/version differences, **do not fix it by forcing every service onto an untested pack**. Keep the previously approved version for that service, create a compatibility work item, and explicitly report the **exception/rollout limit**.

### 26.3. Reporting Rules Across Multiple Services

A shared SQL helper may appear in both Orders and Reports. After patching, Orders deploys a new build while Reports remains on the old version. Triage should preserve:

- **Root cause** in the shared helper.
- **Occurrences/paths** in each service.
- **Source commit and pack version** of each observation.
- **Deployed image versions** if runtime verification is needed.
- Separate **regression tests** per asset.

Do not close all issues simply because the new pack stopped alerting in one repository. **Remediation status** and **query detection status** are two separate dimensions.

### 26.4. Identifying Framework API/Model Change Risks

When a service upgrades Spring, an ORM, or the Java runtime, QL dataflow semantics can shift. After framework upgrades:

1. Re-run **query compilation and tests**.
2. Create/evaluate **database extraction** on the new build.
3. Re-test sensitive **source/sink wrappers**.
4. Compare the same ground-truth fixtures before and after the upgrade.
5. Record findings deltas and classify **coverage change vs code regression**.
6. Assess whether an updated **custom model pack** is needed.

## 27. Practical Lab: Designing, Testing, and Selecting a CodeQL Query Pack

### 27.1. Lab Scenario

A team manages a hypothetical **Java Spring REST API** in an isolated training environment with three modules:

~~~text
orders-api/
  OrdersController.java
  OrdersService.java

shared-jdbc/
  CompanyJdbcClient.java
  SqlQueryHelper.java

shared-auth/
  AuthorizationService.java
  RequestContext.java

fixtures/
  synthetic_orders
  user-a-lab / user-b-lab test tokens
~~~

All files created by learners must live in an **owner-authorized lab repository**, never in this learning module repository. **Do not build/exploit vulnerable APIs in production.** DB test runs use only synthetic data and test credentials, with zero external side effects.

### 27.2. Requirement A — Compile the Mandatory Query List

Assumed threat model:

- Search endpoint takes input from HTTP query parameters.
- Custom JDBC helper has an API accepting raw SQL.
- Some endpoints enforce **user/tenant** permissions.
- The app has an outbound HTTP client requiring TLS validation.
- The team wants fast PR feedback and a full scan before release.

Fill in:

| Risk | Which Query Needed | Source/Sink/Guard | Where API/DAST Tests Needed |
| --- | --- | --- | --- |
| SQL injection | ... | ... | ... |
| Open redirect | ... | ... | ... |
| Disabled TLS validation | ... | ... | ... |
| Object authorization | ... | ... | ... |
| Unsafe file access | ... | ... | ... |

For each requirement, identify whether an **existing built-in query, extended query, or custom query/model** applies; if no rule exists, mark **NOT_COVERED** rather than arbitrarily attaching an unrelated query.

### 27.3. Requirement B — Select Three Suite/Pack Tiers

Design:

~~~text
PR suite:
  Reviewed built-in security selection
  Custom queries accurate enough for gating
  Runtime limits and FP owners defined

Build suite:
  Approved full security selection
  Java custom dataflow models and security tests
  Required module/query execution coverage

Nightly suite:
  Extended/experimental queries
  Observe and triage; do not auto-block without sufficient evidence
~~~

Explain why a low-precision query useful for security reviews belongs in **nightly/observe-only** rather than auto-blocking every PR. If CI has capacity to run full queries earlier on PRs, it can be rearranged while maintaining **scan health and minimum coverage**.

### 27.4. Requirement C — Create a Sample Pack

In a separate lab repo, learners can design:

~~~text
team-java-security/
  qlpack.yml
  queries/
    ReviewSqlExecution.ql
    SqlCustomWrapperFlow.ql
  lib/
    LabSourceSinkModels.qll
  tests/
    sql-vulnerable/
    sql-parameterized/
    sql-constant-query/
  docs/
    RULES.md
    CHANGELOG.md
~~~

Submit a manifest with **pack name, version, compatible library dependency, and owners**. The first rule can be the **executeQuery call inventory** query from Section 6; do not label it “confirmed SQLi.” The second dataflow query must have its source/sink model verified before enabling a gate.

### 27.5. Requirement D — Test Vulnerable and Safe Code Pairs

~~~java
// VULNERABLE fixture: lab app and synthetic DB.
String sql = "SELECT id FROM lab_orders WHERE owner = '" + ownerInput + "'";
labJdbcClient.queryRaw(sql);

// FIXED fixture: illustrative API binding values.
labJdbcClient.queryBound(
    "SELECT id FROM lab_orders WHERE owner = ?",
    List.of(ownerInput)
);
~~~

Requirements:

1. Verify **QL/query pack resolved**.
2. Verify **Java modules were fully extracted**.
3. Run the query on both versions with identical tool/dependency versions.
4. Record **query ID, codeflow, message, and location** for the vulnerable version.
5. Verify the **fixed version** no longer triggers under the same injection hypothesis.
6. Add a constant SQL literal **negative case**; do not call it SQLi without a user-controlled source.
7. If the query misses the vulnerable version, inspect **source/sink wrapper modeling** before concluding.

### 27.6. Requirement E — Check the Impact of a Pack Upgrade

Given:

~~~text
Pack version 1.4.0:
  Required queries: 18
  Selected queries: 18
  Executed queries: 18
  Custom SQL wrapper path detected: NO

Pack version 1.5.0:
  Required queries: 18
  Selected queries: 18
  Executed queries: 18
  Custom SQL wrapper path detected: YES
  Safe parameterization false alerts: 0
~~~

Determine:

- Is the change a **model improvement** or a code regression?
- How should findings appearing after the upgrade be triaged?
- Can 18/18 execution coverage be counted as **100% vulnerability coverage**?
- How should the changelog, owner/reviewer, and rollout plan be recorded?
- If the new model creates a false positive in another service, how do you roll back or tune?

**Expected answer:** the hypothetical result shows an additional path detected due to improved analysis capability; it is not automatically a new code vulnerability. 18/18 execution only proves the queries ran, **not that every flaw class was detected**.

### 27.7. Requirement F — Design a Gate and Audit Report

A compliant report:

~~~yaml
# Hypothetical submission data; not an automated schema.
lab_gate:
  source_commit: recorded
  codeql_cli_version: recorded
  java_modules_expected: 3
  java_modules_extracted: 3
  required_query_ids: reviewed-manifest
  selected_query_ids: recorded
  execution_results: recorded-per-query
  custom_pack: pinned-version
  dependencies: lockfile-or-resolved-versions
  sarif: validated-and-restricted
  query_test_status: PASS
  findings:
    confirmed: separate-count
    needs_verification: separate-count
    false_positive: with-review-evidence
  gate:
    scan_health: PASS
    findings_policy: applied-with-owner
~~~

If one of the three modules is missing or a required query fails compilation, learners must change **scan_health to PARTIAL/FAIL**, even if all finding counts are 0.

### 27.8. Evaluation Rubric

| Criterion | Passing Standard |
| --- | --- |
| Query/suite/pack distinction | Clearly defined and used in the right roles |
| Threat-model-driven selection | Justified by Java Spring/assets |
| Pack structure | Has `qlpack.yml`, dependencies, and owners |
| Metadata | Appropriate query ID/description/kind/precision |
| Test fixtures | Vulnerable/fixed/benign and custom wrappers |
| Dataflow | States source, propagation, sink, and barrier |
| Source extraction | Sufficient modules and valid build |
| Query execution | Required IDs selected + executed |
| Version control | CLI/pack/library/lock recorded and reviewed |
| FP/FN | Evidence-backed, not conflating model gap with scan failure |
| CI gate | Does not PASS on pack/report/extraction failure |
| Safety | Authorized lab only; no real secrets/side effects |
| Conclusion | Query suite/rollout choice justified, not based on alert count |

## 28. Self-Assessment Questions

**Question 1.** Why is a CodeQL run with 0 findings not enough to claim an application is secure?

**Question 2.** How do a query, query suite, query pack, and library pack differ?

**Question 3.** What purposes are the default, security-extended, and security-and-quality query groups typically used for?

**Question 4.** Is the name `security-extended` a `.qls` path usable directly across every CLI version?

**Question 5.** What query groups should a Java repository using JDBC and a custom query builder consider checking?

**Question 6.** Why can't queries be selected solely based on alert counts or severity labels?

**Question 7.** What role does the `@id` field play? When should you be cautious about changing it?

**Question 8.** How do `@precision` and `@security-severity` differ from confirmed exploit status?

**Question 9.** How do `@kind problem` and `path-problem` queries differ in output type and implementation?

**Question 10.** Why must a query inventorying `executeQuery` calls not be called a high-precision SQL injection query?

**Question 11.** What roles do `qlpack.yml` and `codeql-pack.lock.yml` serve?

**Question 12.** Why should unbounded dependency wildcards not be used in reproducible security builds?

**Question 13.** The CLI successfully installed a pack. Can you conclude all queries in that pack ran?

**Question 14.** Why must source/module extraction and required query execution be measured separately?

**Question 15.** Does a selected query with a compile error count as `EXECUTED_NO_RESULT`?

**Question 16.** Can SARIF result counts be used to infer how many queries ran? Why or why not?

**Question 17.** When updating a model so `CompanyRequestContext` becomes a source, why can finding counts rise even though application code did not change?

**Question 18.** Can HTML escaping be treated as a general SQL injection sanitizer?

**Question 19.** Why must custom queries have vulnerable, fixed, and benign code fixtures?

**Question 20.** When a negative test starts alerting after a library upgrade, what is the right action?

**Question 21.** A query detects the same sink from two controllers. How should alerts/root causes be managed?

**Question 22.** When does a false positive warrant a narrow suppression, and which fields must it include?

**Question 23.** An SQL injection is confirmed at runtime, yet CodeQL misses it because a custom wrapper lacks a model. What is the conclusion?

**Question 24.** Why does an internal query pack need owners, reviewers, a changelog, and a rollback version?

**Question 25.** Why should CodeQL pack publish permissions not be granted to PRs from forks?

**Question 26.** What are the benefits and limits of selecting core CodeQL queries for PRs and extended/experimental queries nightly?

**Question 27.** CodeQL reports 0 findings across 3/4 Java modules while all required queries ran. How must the quality gate respond?

**Question 28.** Why can a finding disappearing after a query pack upgrade not automatically be marked FIXED?

**Question 29.** If a query pack is published for Java, can it be used directly to scan a Python database?

**Question 30.** Can a CodeQL query pack replace ZAP and API tests for BOLA, roles, or tenants?

### Answer Key

1. Because the database may be missing modules, the query suite may lack mandatory rules, queries may fail, or reports may be corrupted; 0 findings applies only to what was analyzed.
2. **Query** holds QL logic; **suite** selects queries; **query pack** packages/releases queries; **library pack** provides QL definitions for other queries.
3. Default for standard selection; security-extended expands security coverage; security-and-quality adds quality checks in supported modes.
4. No. Configuration labels and CLI path/suite specs can differ; check the version and resolved query list.
5. SQLi dataflow/taint, HTTP input sources, JDBC/raw SQL sinks, wrappers, and parameterization models.
6. Alerts can be FPs, duplicates, or reflect only enabled queries; severity metadata is not runtime impact.
7. A stable ID correlates findings. Changing the ID can break ticket/baseline links; requires migration and semantics review.
8. Precision states expected query accuracy; security severity aids triage, but **confirmed** requires case-by-case evidence/review.
9. Problem typically reports a single location/issue; path-problem provides source→sink flow with matching path graph declarations and `select`, not just changing `@kind`.
10. Because `executeQuery` is also used in safe code/constant SQL; matching the API call alone does not prove untrusted input reaches SQL syntax.
11. `qlpack.yml` declares pack metadata/dependencies; lockfiles (when supported) record resolved dependencies for reproducibility.
12. Dependencies can shift silently, changing compilation or detection, making audits and rollbacks difficult.
13. No. Installing a pack, selecting queries, and running queries are three separate steps; verify resolved IDs/diagnostics.
14. Running all queries on an incomplete database misses code; a full database missing required rules also misses issues.
15. No. That is `COMPILE_FAIL`; no valid analysis result exists for that query.
16. No. A query that runs and emits zero results may not appear as a finding; execution manifests/logs are needed.
17. Expanding source models can connect additional paths for existing queries, not necessarily a code regression.
18. No. Sanitizers are sink/context-dependent; HTML escaping does not secure SQL syntax or shells.
19. To verify detection on buggy cases, prevent FPs on safe code, and catch regressions from model/library upgrades.
20. Review query logic and semantics, compare expected fixtures, fix the model if appropriate; do not auto-accept new expected outputs.
21. It may be one root cause with multiple source→sink paths/affected services; keep each occurrence and regression test.
22. When evidence disproves the hypothesis at a specific location; suppressions need rule ID, scope, reason, evidence, reviewer, expiry, and reopen conditions.
23. If extraction and query runs are valid, it is a **model/query coverage gap or candidate FN** for that use case, requiring a regression test/model fix; retain the confirmed runtime evidence.
24. Because pack changes broadly affect findings/gates; review, provenance, compatibility, migration, and fallback are required.
25. Untrusted PR code could tamper with packages/gates or leak tokens; only trusted release jobs with least privilege may publish.
26. Provides early feedback and balances cost; deep queries need time/triage, while maintaining scheduled/full coverage and SLAs.
27. **PARTIAL_SAST_COVERAGE**, not full PASS; the missing required module must be re-extracted/re-run or have an approved exception.
28. It could be due to a dropped query, changed sanitizer model, extraction error, or version change; code/deploy regression verification is needed.
29. No. Query/language/database models must match; choose a dedicated Python package and appropriate tests.
30. No. CodeQL analyzes code, whereas runtime principals, permissions, object ownership, and tenants require API/DAST with valid fixtures and identities.

## 29. Common Misconceptions When Using CodeQL Query Packs

| Misconception | Reality to Remember |
| --- | --- |
| “Once CodeQL is installed, it scans all vulnerabilities.” | Only selected queries/models running on validly extracted source produce results. |
| “A query pack with 100 queries means all 100 ran.” | The pack may only be installed; suites/configs may select a subset or queries may fail compilation. |
| “Query suite and pack are two names for the same thing.” | Suites select; packs package, identify, and version. |
| “Enabling security-extended is always better than default.” | Must weigh FPs, runtime, goals, and query coverage in the version in use. |
| “Security-and-quality alerts are all security bugs.” | Some may be quality/correctness; separate taxonomy and gate policies. |
| “Having a CodeQL database means all code is included.” | Check module inventory, extraction diagnostics, build targets, and profiles. |
| “0 SARIF results means 0 queries ran.” | A query can run validly and find zero results. |
| “Query error but scanner job is green means safe.” | Need a scan-health gate; failed mandatory queries must not pass. |
| “@precision high means every alert is definitely a TP.” | Precision is metadata about query capability, not a substitute for reviewing each finding. |
| “@security-severity itself is the production asset's CVSS.” | Severity metadata lacks exposure, business impact, roles, and tenants. |
| “Changing @kind to path-problem automatically outputs codeflows.” | You must build dataflow/path result queries with proper semantics and APIs. |
| “A function named safeSql proves SQL is parameterized.” | Must read the implementation and test sink context. |
| “HTML sanitization is enough to treat input as SQL-safe.” | Sanitizers are context-dependent: HTML differs from SQL, shell, path, redirect. |
| “Adding more model sources always improves quality.” | Overbroad models generate false positives and increase triage costs. |
| “Adding a sanitizer model to drop alerts fixes the bug.” | Query/model changes do not fix source/runtime; they may hide real vulnerabilities. |
| “One unit test with a positive case is enough.” | Fixed/benign/edge cases are needed to catch FPs and regressions. |
| “If test expected changes, auto-accept to make the build green.” | Reviewers must confirm logic changes and ground truth. |
| “Pinning the pack version makes all dependencies immutable.” | CLI, library lock, build, configuration, registry, and source also matter. |
| “Every repository can pick whatever pack version it wants.” | Causes policy drift; requires compatibility/approval and tracking. |
| “Drop in alert count after upgrade proves improved security.” | Models/rulesets may have lost coverage; compare query IDs and code. |
| “A finding across two services can close once one service is fixed.” | Maintain separate affected paths/assets, builds, and regressions. |
| “CodeQL can replace ZAP.” | SAST and DAST provide different evidence; runtime authorization tests are still needed. |

## 30. Checklist for Selecting and Governing Query Packs

Before approving a **CodeQL suite/query pack** for CI/CD, verify:

| Question | Accept Only When |
| --- | --- |
| **Right problem?** | Queries map clearly to threats, assets, languages, and frameworks |
| **Right database?** | CodeQL extraction covers all mandatory modules/sources |
| **Right suite?** | Selected query set has a manifest/owner, not an ambiguous name |
| **Right query IDs?** | Required IDs resolve and execute successfully |
| **Right metadata?** | Name/description/kind/id/severity/precision match the logic |
| **Right versions?** | CodeQL CLI, pack, QL library, and dependency lock are recorded |
| **Right package source?** | Trusted registry/namespace/permissions, protected publishing |
| **Right tests?** | Vulnerable/fixed/benign and regression fixtures exist |
| **Right false positive process?** | Reviewer/evidence and narrow suppressions with expiry |
| **Right baseline?** | New vs existing vs pack-upgrade findings are distinguished |
| **Right performance?** | Query runtime and CI latency meet targets |
| **Right gates?** | Scan health is independent of findings; missing reports/queries do not PASS |
| **Right multi-repo scope?** | Language/model compatibility and rollouts are tested |
| **Right ownership?** | AppSec, language owner, CI owner, and risk approver are clear |
| **Right lifecycle?** | Changelog, canary, version pin, and rollback plan |
| **Right complements?** | Semgrep and DAST/API tests cover blind spots by asset |

### 30.1. Short Summary Workflow to Remember

~~~text
1. Identify assets/threat model and security properties.
2. Choose baseline CodeQL queries by language/framework.
3. Add extended/custom queries only with a clear objective.
4. Package the query pack with metadata/dependencies/version.
5. Verify compilation and positive/negative query fixtures.
6. Resolve the list of actually selected and executed queries.
7. Run on a complete extracted database, saving SARIF/diagnostics.
8. Triage TP/FP/needs verification and measure precision/coverage.
9. Publish the pack with owners, version lock, canary, and rollback.
10. Integrate PR/build/nightly gates; supplement with DAST/API tests per risk.
~~~

### 30.2. Conclusion

**Query suite selection** is a decision about **detection capability, noise, and analysis scope**. **Query pack management** is an accountability for **versions, dependencies, models, publish permissions, testing, and change traceability**. The right query suite is not simply the one with the most rules: it is a set of queries **selected with justification, tested on vulnerable and safe samples, run on a complete database, and yielding verifiable findings**.

In the **DEVSECOPS_SAST_DAST** module, CodeQL complements Semgrep with **semantic and dataflow analysis in code**, while OWASP ZAP and authenticated API tests provide **observation of running application behavior**. When bringing CodeQL into CI/CD, always require **query selection/execution coverage and source extraction health** before evaluating “no findings”; never swap packs, filter rules, or tune sanitizer models to manufacture a false clean report. Only when **query packs have owners, regression tests, provenance, and triage/rollback mechanisms** do results serve as a trustworthy basis for security decisions within the evaluated scope.
