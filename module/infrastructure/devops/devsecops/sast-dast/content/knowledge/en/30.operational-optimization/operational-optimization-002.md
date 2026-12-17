# Optimizing SAST Time Using Appropriate Scope, Caching, and Incremental Analysis

A Java/Spring Boot repository combined with TypeScript has a SAST pipeline taking 23 minutes per pull request (PR). The DevSecOps team wants to cut it down to 7 minutes so review cycles don't drag. Their first attempt scans only changed lines, ignores all generated files, turns on caching, and treats `0 findings` as PASS. A few weeks later, a new HTTP wrapper calls an old SQL function in an unchanged file; the scanner misses cross-file paths, and the pipeline stays green. The team optimized time **by accidentally shrinking observability**, not by legitimately reducing compute cost.

**The right goal:** reduce SAST latency, resource consumption, and cost in CI/CD **while preserving mandatory controls by change type, language, data paths, and release timing**. Fast scans can run during PR review, provided a policy triggers full scans, positive controls remain to prove rules work, coverage gaps are tracked, and caches/branch baselines never disguise old results as new ones.

This lesson belongs to the **Operational Optimization** chapter in module **DEVSECOPS_SAST_DAST**. It connects SAST (static analysis with **Semgrep, CodeQL**, optionally supplemented by **SonarQube**) with DAST (**OWASP ZAP** on a running application), guiding alert reading/verification, false positives, and CI/CD design choices to optimize **SAST time using appropriate scope, caching, and incremental analysis**.

> **Applicability limits:** Numeric examples, service names, commits, metrics, workflows, and benchmarks are **simulated** for decision practice, not executed measurements. CLI/versions, editions/licenses, language support, flags, cache semantics, and incremental/diff-aware modes vary by tool. Never infer that every scanner supports an incremental engine simply from having a PR mode or cache. Check documentation and verify with fixtures on the **actual pinned version** before gating critical code. Never send source code, traces, access tokens, or sensitive artifacts to unapproved caches/services.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **scan latency**, **runner-time cost**, **throughput**, **coverage completeness**, and **detection quality**.
2. Measure the SAST time breakdown: checkout → dependencies/build/extract → parse → query/rules → report/upload → server processing.
3. Distinguish **input-scope optimization**, **ruleset selection**, **changed-file scan**, **diff-aware finding policy**, **engine incremental analysis**, and **result baseline**.
4. Design policies for **fast PR**, **full main/release**, and **scheduled deep scan** without turning PR scans into a whole-repository safety guarantee.
5. Prioritize files/risk paths by **assets, entrypoints, sinks, frameworks, languages, and change impact**, rather than line percentages alone.
6. Understand which caches are relatively safe (dependencies/tools/QL packs), which require tight governance (scanner artifacts/databases), and which **must never be reused as security evidence**.
7. Design cache keys carrying code/tool/rules/build/environment provenance, invalidation rules, and trust boundaries between PRs/untrusted branches.
8. Recognize optimization limits of **Semgrep**, **CodeQL**, and **SonarQube**, avoiding unverified incremental claims.
9. Detect cases of **skipped rules/files, missing query models, wrong baselines, stale caches, or unfinished server jobs**.
10. Run before/after benchmarks with identical corpus, labels, and risks; distinguish real speedups from reduced coverage.
11. Design CI policies with statuses `PASS_WITH_DECLARED_SCOPE`, `FAIL_SECURITY`, `INCONCLUSIVE_COVERAGE`, and `SCAN_FAILED`.
12. Combine fast SAST with **CodeQL deep analysis, Semgrep rules**, SonarQube findings, and **ZAP/API tests** when runtime boundaries change.
13. Establish SLOs, metrics, drift alerts, runbooks, and regression-handling workflows in operations.

## 2. The Optimization Triangle: Time, Coverage, and Trustworthiness

Three quantities must be evaluated independently:

| Quantity | Definition | Illustrative Metric | Risk of Poor Optimization |
|---|---|---|---|
| **Latency** | Time from commit to usable feedback | PR SAST p95 9 min | Scans too slow; users bypass gates |
| **Compute cost** | CPU/RAM/storage/runner-minutes per run | 80 runner-min/day | Rising cost/quota pressure |
| **Security coverage** | Source, rules, languages, risk paths, and modes actually checked | 100% critical files; 12/12 required path tests | Missing dangerous paths |
| **Detection quality** | TP/FP/FN on fixtures and real findings | Unsafe control detected; safe control not alerted | False-green fast scans |
| **Result freshness** | Gap between report's code/ruleset and evaluated commit | Same SHA + pinned rules | Reading stale reports |
| **Operational reliability** | Job success rate and report parseability | 99% runs complete | Scanner crashes yet CI PASSes |

**Do not optimize latency by hiding coverage/failure metrics.** Cutting a pipeline from 20 minutes to 3 minutes by scanning 5% of the source is not success; it may silently alter the testing contract.

### 2.1. Five Questions for Every PR Result

- **What was scanned?** Source roots, files, languages, generated/test code policies.
- **Which checks ran?** Rule IDs, packs, query suites, engine/features, parser errors.
- **What changed?** Base commit, head commit, changed files, dependencies, and affected paths.
- **What was reused?** Tool/dependency caches or databases/reports from prior commits?
- **What remains unverified?** Cross-file flows, legacy findings, runtime authorization/DAST tests, model gaps.

A proper conclusion takes this form:

> "PR SAST fast profile PASS on commit `abc1234`; applied security ruleset `sast-v4` to Java/TS source within declared scope. No new blocking findings in evaluated scope; required source/fixtures PASS. Full-repository CodeQL + Semgrep scan on the main branch is a separate gate/scheduled job and must not be assumed to have run in the PR."

## 3. Distinguishing Types of "Incremental" Before Configuring

The term **incremental scan** is used in multiple senses; failing to separate them causes misconceptions.

| Type | Actual Operation | What Must Not Be Inferred |
|---|---|---|
| **Changed-files-only input** | Feeds only changed files to the scanner | Does not prove cross-file paths are safe |
| **Changed-lines/new-code filtering** | Analyzer may scan broadly, yet UI/gate shows only findings on new code | Does not mean the engine only read diffs |
| **Diff-aware CI behavior** | Tool/platform compares base and head to separate new/existing findings | Not synonymous with incremental engine computation |
| **Incremental engine** | Analyzer reuses valid computation state across revisions when supported | Not present by default in every edition/language |
| **Result baseline** | Uses previous findings to classify new vs old | Does not replace scanning new source |
| **Content cache** | Reuses intermediate results for unchanged content under contract | Not reusable across branches/rules by default |
| **Dependency/tool cache** | Reuses binaries/libraries/plugins | Not a result cache or security verdict |

### 3.1. "Scanning Changed Files" Is an *Input-Reduction* Choice, Not Incremental Analysis

Suppose `OrderController.java` just added:

```java
// OrderController.java - changed in PR
@GetMapping("/search")
List<Order> search(@RequestParam String q) {
    return orderService.find(q);
}
```

Meanwhile `OrderService.java` (unchanged) contains:

```java
// OrderService.java - unchanged, deliberately unsafe lab fixture
List<Order> find(String q) {
    String sql = "SELECT * FROM orders WHERE name = '" + q + "'";
    return jdbc.query(sql, rowMapper);
}
```

If only `OrderController.java` is scanned, the tool cannot see the JDBC sink in the other file. **The PR introduced a new HTTP→SQL path** even though half the path did not change. Some inter-file analyses require the whole source tree/database to compute paths. Thus **changed files** fits some independent local rules, but cannot be the default input for all taint/security rules.

### 3.2. "Reporting Only New Findings" Differs from "Scanning Only New Files"

A PR workflow may scan broad files to find source→sink paths, then gate only **findings introduced by the change**. This preserves context while reducing legacy noise. However:

- The new-code definition/baseline must be valid.
- Legacy vulnerabilities still exist and need owners/SLAs.
- Suppressed/excluded findings are not fixed.
- Rule/engine updates can produce "newly detected" findings without code changes.
- Cross-file models can change when dependencies or environments change.

Never use a list of 2 new alerts to claim only 2 vulnerabilities exist overall.

## 4. Measure Where Time Goes—Don't Optimize by Gut Feel

Suppose a Java CodeQL CI job takes 21 minutes:

```text
Checkout/source restore      0.7 min
Dependency resolution        2.1 min
Build and CodeQL extraction  9.5 min
Query pack resolution        1.0 min
Query evaluation             5.6 min
SARIF generation/upload      1.3 min
Server processing            0.8 min
TOTAL                       21.0 min
```

These numbers are **examples**; actual totals may include overlap. Since build/extraction consumes nearly half the job, optimizing query selection alone cannot proportionally shrink total latency.

### 4.1. Formula Breakdown

```text
T_total =
  T_queue + T_checkout + T_setup
  + T_build_or_extract + T_parse
  + T_rule_or_query + T_report
  + T_server_wait + T_gate + T_cleanup

CPU_cost ≈ Σ(CPU_seconds of actual jobs)
Runner_cost ≈ Σ(billed runner minutes by runner class)
```

**Actual wall time** can involve parallelism, overlap, cache warm-ups, and network waits. Do not sum every job duration in a matrix into PR critical-path latency when jobs run in parallel.

### 4.2. Minimum Metrics

- `scan_wall_seconds` by tool, branch mode, language, repository.
- `queue_seconds`, `setup_seconds`, `build_extract_seconds`, `query_seconds`, `report_seconds`.
- `worker_cpu_seconds`, peak RAM, disk I/O, download bytes.
- `cache_hit_rate` by cache type/key, miss reasons.
- `scanned_required_files`, `critical_skipped_files`, `parse_errors`, `enabled_required_rules`.
- `required_positive_controls_detected`, `false_positive_rate_on_fixtures`.
- `result_revision_matches_target`, `report_complete`.
- `PR SAST p50/p95` and `main/full scan p95`, within comparable repo cohorts.
- `inconclusive_runs_rate`, `false_green_regressions`, and expired exceptions count.

A chart of **falling duration** without charts of **coverage and detection regressions** is insufficient for evaluation.

### 4.3. Is the Baseline Comparable?

Before/after runs must be equivalent on:

| Variable | Why Verify |
|---|---|
| Commit/corpus | A 5-line PR differs from a 20,000-line refactor |
| File/line counts and languages | Scanner performance differs across Java, TS, Python |
| Rules/query packs | Deep taint costs more than local patterns |
| Engine/edition/version | Features and performance change |
| Build configuration | Maven incremental/build cache differs from a clean build |
| Runner CPU/RAM/disk | Bigger hardware is not algorithmic optimization |
| Network/cache state | Cold vs warm shows huge variance |
| Scanner scope and exclusions | Dropping security files creates fake speedups |
| Target/identity (DAST if any) | Do not use ZAP coverage as a SAST metric |

Run multiple samples and report p50/p95 rather than advertising a single lucky fastest run.

## 5. SAST Costs That Cannot Be Eliminated by a Single Cache Flag

### 5.1. Semgrep: Discovery, Parsing, Pattern/Taint, Output

For a typical Semgrep workflow, cost is driven by:

- Actual included file count, languages/parsers, file sizes, and minified/generated content.
- Number of active rules and complexity of `pattern-either`/`pattern-inside`/taint.
- Mode/engine and dataflow/interfile capability by edition/language.
- File ignore paths, binary/dependency exclusions, timeouts.
- Report formatting and duplicate finding processing.
- CI/container startup, registry/downloads, rule fetching.

**Do not assume every rule costs the same.** A simple local structural rule differs dramatically from whole-program analysis, yet benchmarks must reflect the actual version in use.

### 5.2. CodeQL: Extraction + Database + Queries

With CodeQL, expensive steps typically include:

- Java/C#/C++ builds and **extraction** across source/dependencies.
- Creating the CodeQL database, disk I/O, and database statistics.
- QL pack resolution/compilation, query evaluation, path generation.
- Dataflow/global taint graphs and custom models.
- SARIF output, upload, and code-scanning processing.

**Caching compilation/builds** can reduce setup, yet **does not automatically allow reusing a database from another commit** as a report for new code.

### 5.3. SonarQube: Analyzer + Server Lifecycle

A SonarQube scan may include:

- SCM/branch analysis context, source discovery, language plugins.
- Java bytecode/classpath/build artifacts needed for semantic rules.
- Scanner-side processing, rule evaluation, uploads.
- Server Compute Engine processing reports and Quality Gates.
- New Code Definition/baseline for issue classification.

**PR mode or New Code Quality Gates do not necessarily mean the scanner analyzes only changed lines.** Verify the actual tool/version and analysis scope.

### 5.4. System Optimization Outside the Scanner

- Docker image pull/cold-start.
- Maven/Gradle/npm install and private artifact registries.
- Build/test pipelines producing artifacts the scanner depends on.
- Network egress, vulnerability rule pack fetching, and TLS proxies.
- Hosted runner queueing/CPU contention.
- Large SARIF payloads and server backlogs.

If the tool itself runs for 4 minutes while the runner waits 10 minutes downloading dependencies, tuning `--threads` is not the top priority.

## 6. Designing Scope Around Assets and Risk Paths

Start from an **inventory** rather than picking `src/**` or `changed/**` arbitrarily.

### 6.1. Source Groups to Know

| Group | SAST Value | Reference Policy |
|---|---|---|
| HTTP/API controllers, GraphQL resolvers | Untrusted entrypoints/auth checks | **Mandatory** in relevant scans |
| Services/repositories/DB query builders | Sources/sinks, business logic | **Mandatory** for dataflow risks |
| Security filters/authorization policies | Authentication, tenant/owner checks | **Mandatory** |
| Browser/SPA JS/TS | DOM sinks, client-side input | **Mandatory** for frontend risks |
| CI/IaC/app config | Security settings/secret handling | Scan exact artifacts and rules |
| Shared libraries | Custom sanitizers, wrappers, API contracts | Deep scan per dependency graph |
| Generated code | Runtime behavior may live here | Decide by provenance/criticality |
| Third-party vendored code | Dependency risks/SCA vs SAST noise | SCA/SBOM and justified exceptions |
| Tests/fixtures | May hold unsafe examples/fake credentials | Classify test scope and expected alerts |
| Docs/assets/minified bundles | Low semantic value or very costly | Exclude with review; do not drop critical runtime JS |
| Build scripts | May run with CI privileges | SAST/policy/source review as appropriate |

### 6.2. Risk-Path Inventory Over File Count

Suppose an API has the path:

```mermaid
flowchart LR
    A["HTTP controller"] --> B["Input validation"]
    B --> C["Service helper"]
    C --> D["Repository JDBC"]
    D --> E["Database"]
    A --> F["AuthZ/tenant policy"]
    G["YAML/config"] --> A
```

If a PR modifies `A` or `B`, scanning only the edited file while omitting `C/D/F` breaks context. A sound optimization strategy can:

1. Run local structural rules on changed files for fast feedback.
2. Run taint/security analysis across sufficient dependency/call-path context (or full source when required by the engine).
3. Gate new findings against a valid baseline.
4. Schedule periodic full scans and run deep checks at release or after security-critical changes.
5. Clearly state which risk paths remain unproven.

### 6.3. Four Scope Dimensions

- **Input scope:** Files/modules fed to the engine.
- **Rule scope:** Languages, CWE/rule IDs, enabled packs.
- **Result scope:** Findings displayed/gated (new vs existing).
- **Evidence scope:** Coverage/assertions, fixture/risk paths, and scan provenance.

A pipeline with broad input scope yet new-code-only result scope **differs** from a pipeline fed only 3 changed files. Never lump both under a single `incremental: true` flag.

## 7. Policy by Change Risk Level

A PR fixing a doc typo need not trigger the exact same immediate deep SAST as a PR editing an authentication filter. However, policy must prevent developers from self-labeling "docs only" when changes actually touch code.

| Change Group Verified from Git Diff | Fast PR Checks | Deep/Required Checks |
|---|---|---|
| Documentation-only, non-executable | Policy/secret scans if needed | Can defer deep SAST if a current full baseline exists |
| Unit tests only | Rules/credential policies for tests | Depends on executable test harness or build scripts |
| Pure frontend UI markup | JS/TS structural + DOM sink rules | Deep/DAST when raw HTML/routes/auth change |
| Java business logic | Semgrep fast + repo-required checks | CodeQL/global taint if risk path is relevant |
| Controllers, auth/authz, tenant logic | Security rules and positive controls | Full/deep SAST + API authZ tests |
| SQL/ORM/command/filesystem/HTTP client wrappers | Sink pattern review | Deep dataflow + integration tests |
| Dependency/lockfile/build toolchain | Manifest policies/SCA and cache invalidation | Full/deep where library semantics change |
| Rule pack, analyzer version, or ignore policies | Rule tests & policy diff | Full comparable scan, no silent exclusions |
| Shared library/API contract | Fast structural on relevant modules | Reverse-dependency impact scan |
| CI/security workflow files | Protected pipeline policy review | Revalidate all required gates |
| Release candidate / public exposure change | Same fast checks | Full source+DAST under approved scope |

**Do not exempt all checks by `.md` suffix alone**: Markdown files can embed executable examples, template code, or policy config; inspect actual diffs and repo conventions.

### 7.1. Unknown Classification Must Not Default to "Low Risk"

If the script determining affected modules fails or the Git base is missing, return **FULL_REQUIRED** or `INCONCLUSIVE_CHANGE_SCOPE` per policy—never take a docs-only fast path automatically.

### 7.2. When Diffs Touch Indirect Security Sources

Edits to `pom.xml`/`package-lock.json` can alter framework parsing, sanitizer behavior, dependency versions, or runtime execution. Edits to `application.yml` can enable a previously unreachable path. These changes must trigger appropriate checks even when no `.java`/`.ts` files changed.

## 8. Semgrep: Cutting Cost via Appropriate Rules and Scope

Semgrep supports **structural search** and **taint rules**; cost, parsers, and interfile capabilities depend on language/engine/edition/version. No universal flag turns every rule into true incremental analysis.

### 8.1. Use Pinned Rulesets with Positive Controls

```text
security/
  semgrep-rules/
    java/sql-sinks.yml
    java/spring-security.yml
    ts/dom-sinks.yml
  rule-tests/
    java-direct/
    java-cross-file/
    ts-dom-safe-unsafe/
```

This is an illustrative layout, not existing files. Maintain a manifest of rule IDs, language applicability, severities, and **expected unsafe/safe fixtures**. Upgrading a rule pack requires passing regression tests before allowing a gate PASS.

### 8.2. Example Semgrep Run with Source Roots

```bash
# Approved pinned Semgrep CLI, checkout correct commit.
semgrep scan \
  --config security/semgrep-rules \
  --json \
  --output artifacts/semgrep-pr.json \
  src/main/java web/src
```

The command specifies **input scope**; it does not guarantee every dataflow path is traced. Check Semgrep version, effective rules, engine/mode, skipped paths, parse errors, and the JSON report before triaging.

### 8.3. Risk-Based Rule Selection

| Check Type | Fast PR | Deep/Full |
|---|---|---|
| Structural unsafe API/secret patterns | Can run fast across appropriate source roots | Continue |
| Local taint on specific sources/sinks | When rules are tested and latency permits | Continue |
| Cross-file flows/complex framework models | Only if engine/mode supports and verified | Run when required risk paths depend on it |
| Experimental/noisy rules | Can run async, non-blocking until calibrated | Scheduled review with owner |
| Security-critical rule families | **Must not be dropped** solely to meet SLO | Mandatory per policy |

Reduce *false positive triage time* through source/sink models, declaring types, and positive/negative fixtures—never by carelessly disabling SQLi/XSS checks.

### 8.4. Changed-Files-Only Does Not Fit Every Taint Rule

Scanning only an edited `OrderController.java` may miss a SQL sink in unchanged `OrderRepository.java`. For local structural rules, changed-only can serve as supplementary feedback, whereas full-context taint needs proper source scope/engine support. If using Semgrep platform diff-aware features, verify **files scanned, findings filtered, baseline SHA, and rule coverage**; never assume `semgrep ci` always reads only diffs or includes interfile flow automatically.

### 8.5. Large Files and Generated Code

Minified JS bundles, generated clients, and vendored libraries can eat parse time and create noise. Before ignoring them, check:

- Is the source generator / source of truth being scanned?
- Does generated code execute security-critical logic?
- Do vendored dependencies have SCA/SBOM/risk owners?
- Do exclusions have approval, expiry, and compensating scans?
- Could ignore patterns accidentally drop `src/security/**`, entrypoints, or wrappers?

Never treat alert drops caused by excluded files as remediation.

## 9. CodeQL: Optimizing Extraction, Query Suites, and Resources

CodeQL analyzes a **database** built from source/extractors/builds. For Java/Kotlin, costs can sit in Maven/Gradle builds/extraction, DB creation, or global taint queries.

### 9.1. CodeQL DB Must Match the Revision

```text
DB_A extracted from commit A, query pack P1.

Correct:
  run compatible query suites on DB_A to assess commit A;
  reuse same DB_A within a trusted single-revision analysis.

Wrong:
  use DB_A as SAST result for commit B without
  supported re-extraction/incremental update for B.
```

**Never cache an old CodeQL database and relabel it for a new commit.** If a real version/language supports incremental analysis, test provenance and detection on changed fixtures before deploying.

### 9.2. Reducing Extraction Time

- Cache Maven/Gradle **dependency downloads** keyed by dependency lock/toolchain.
- Use approved prebuilt images/tool binaries and local registry caches.
- Pick `manual`, `autobuild`, or `none` build modes if supported by the CodeQL language/version and suited to requirements.
- Never omit modules holding controllers/repositories just to build faster.
- Review generated sources, annotation processors, Lombok/MapStruct, and Kotlin source sets.
- When separating tests from the build, verify the DB still captures code requiring analysis.
- Run smoke QL queries verifying expected API types/methods/source roots are present.
- Pin QL packs, library models, and exact toolchains.

### 9.3. Illustrative CodeQL Commands

```bash
# Lab; check CLI syntax and license before production use.
codeql version
codeql database create ./artifacts/codeql-db-java \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -DskipTests package"

codeql database analyze ./artifacts/codeql-db-java \
  ./security/queries/java \
  --format=sarif-latest \
  --output=./artifacts/codeql-java.sarif
```

`./security/queries/java` must point to a valid query/suite/pack per CLI rules. `-DskipTests` must not be used if tests/generated sources are part of required coverage. No real CodeQL DB or SARIF is generated by this lesson.

### 9.4. Query Evaluation Costs

- Multi-file/multi-method global taint/dataflow costs more than many local queries.
- New query packs/rulesets alter results and require apples-to-apples benchmarking.
- Incorrect library models/sanitizers can make the engine skip paths while scanning fast.
- `--threads`/`--ram` settings must fit RAM/IO/CPU and CLI documentation.
- Stopping queries due to timeout/OOM ⇒ `INCONCLUSIVE`, not "0 alerts."
- BQRS/SARIF must bind to exact commit/query packs to avoid stale caches.

```bash
# Optional tuning example; verify with pinned CLI help.
codeql database analyze ./artifacts/codeql-db-java \
  ./security/queries/java \
  --threads=2 \
  --ram=4096 \
  --format=sarif-latest \
  --output=./artifacts/codeql-java.sarif
```

Adding `threads` does not guarantee linear speedups; RAM pressure/GC/disk contention can slow jobs down. Measure p50/p95 and peak RAM.

### 9.5. Tiered Query Suites Need Owners

A fast suite may hold high-confidence checks; a deep suite holds custom taint/complex codepath queries. If a mandatory security-policy query family is removed from the fast job, **the deep job must be a real gate** before merge/release per policy—not an optional schedule assumed to cover it.

When updating `qlpack.yml`, source/sink/barrier models, or threat kinds, run `codeql test run`, verify positive/negative fixtures, and reanalyze affected/full scopes. A new barrier model can make findings vanish due to false negatives, not safer code.

## 10. SonarQube: Quality Gates and New Code Are Not an Incremental Engine

SonarQube uses a **Quality Profile** for active rules, a **Quality Gate** for PASS/FAIL criteria, a **New Code Definition** to separate new/old code, and **Analysis Scope** to pick scanned files. Track all four layers separately.

### 10.1. Green PR Does Not Mean Clean Whole Repo

```text
PR Quality Gate = PASSED on New Code

Does not imply:
  no overall legacy vulnerabilities
  every source file analyzed
  every security rule enabled
  scanner only analyzed changed lines
```

### 10.2. Using SonarScanner Caches Properly

The scanner may cache analyzers/plugins to reduce downloads. However:

- Cached plugins are not cached issue analysis results.
- Never reuse old `report-task.txt` or Quality Gate verdicts for new runs.
- Server Compute Engine must process the report for the exact project/commit/PR.
- Quality Profiles/analysis exclusions can change server-side outside Git.
- Scan caches require matching version/server/trust boundaries.

### 10.3. Conditional Quality Gate Waits

```properties
sonar.qualitygate.wait=true
sonar.qualitygate.timeout=300
```

Some scanner workflows support waiting for server Quality Gate computation. Skipping the wait merely **defers latency and allows merging before a verdict**, rather than improving security throughput. On processing timeout, return `INCONCLUSIVE`/`SCAN_FAILED` per evidence. Verify actual version/CI plugin options.

### 10.4. Rule/Ignore Edits Are Always Security Policy Changes

If `sonar.exclusions` changes or a Quality Profile deactivates a rule, falling alert counts may reflect **lost coverage**. Trigger an audit and a comparable/full scan after policy edits; never treat disabling rules as a fix.

## 11. Three-Tier Scan Design: Fast Feedback Without Losing Depth

A pipeline can cut **PR latency** by parallelizing and tiering responsibilities without permanently removing expensive security controls.

| Tier | Goal | Trigger | Mandatory Evidence |
|---|---|---|---|
| **Fast PR** | Rapid feedback on high-confidence regressions | Every code-relevant PR; docs-only per policy | Exact commit, required rules/parse/files, positive controls |
| **Full main** | Check latest source/rules and legacy risks | Merge to main, scheduled, tool/rule upgrades | Full coverage and logical findings inventory |
| **Release/deep** | Finalize risk paths and deployable artifacts | Release, high-risk code changes | Full source or risk-equivalent deep analysis + DAST/API tests |
| **Emergency exception** | Governed urgent release | Risk owner approval | SLA, controls, expiry, deferred gate requirement |

**A post-merge full scan does not replace a blocking pre-merge scan if organizational policy requires preventing flaws before merge.** Gate placement must be explicitly decided by risk policy.

### 11.1. Parallelizing the Critical Path

```mermaid
flowchart TD
    A["PR commit"] --> B["Trusted change classifier"]
    B --> C["Semgrep fast"]
    B --> D["Dependency/secret checks"]
    B --> E["CodeQL required checks"]
    B --> F["JS/TS security rules"]
    C --> G["Coverage/evidence aggregator"]
    D --> G
    E --> G
    F --> G
    G --> H{"All mandatory checks complete?"}
    H -->|"Yes"| I["Merge/release verdict"]
    H -->|"No"| J["FAIL / INCONCLUSIVE"]
```

When 4 jobs run in parallel, **PR wall time** roughly equals the slowest critical path plus orchestration, while **runner-minutes** sum across all jobs and may rise. Track both to avoid cutting latency by tripling compute cost.

### 11.2. Fast Feedback Is Not the Final Gate

Name jobs transparently:

```text
sast/fast-feedback
sast/codeql-required
sast/ruleset-regression
sast/full-main
dast/staging-risk-paths
security/aggregate-gate
```

Branch protection must require the exact mandatory jobs (or a trusted aggregator), never allowing a fast-green status to stand in for pending deep checks.

### 11.3. Docs-Only PRs

Skipping deep analysis is acceptable when a **verified diff touches zero executable sources, security policies, CI scripts, templates, or dependencies**, and formal policy permits it. However, "docs only" must be determined by a **trusted classifier** from the Git diff, never from arbitrary developer tags.

### 11.4. Periodic Full Scans Need Alerting

When running deep scans post-merge or on a schedule, establish:

- Completion/reporting SLAs.
- Owners for both new findings and legacy risk.
- Triggers for **rollback/hotfix/release blocking**.
- Monitoring of stale full-scan age.
- Protected workflows that cannot be silently skipped.
- Reconciliation of full results against PR fast misses.

Do not rely on sparse scheduled full scans to make up for a fast policy that misses highly sensitive paths.

## 12. Git Diff and Base Commit: Inputs Must Be Accurate

Changed-files optimization works only when the **change set** is trustworthy.

### 12.1. Determining Merge-Base

```bash
# Illustration; replace main with actual PR target.
git fetch origin main
BASE="$(git merge-base HEAD origin/main)"
git diff --name-status "$BASE" HEAD
```

Controls:

1. Base must be the **actual PR target branch**, never assuming every PR targets `main`.
2. Shallow clones must fetch enough history for merge-base.
3. Rebase/force-push must refresh the baseline rather than reusing old SHAs.
4. Renamed/copied/deleted paths must be reflected in affected scope.
5. Submodules, symlinks, monorepo path prefixes, and case sensitivity must be handled.
6. If diff commands fail or return suspiciously empty, **fall back to FULL_REQUIRED** or `INCONCLUSIVE_CHANGE_SCOPE`—never turn "0 changed files" into PASS.

### 12.2. Files Hiding Security Semantics

```text
Changed:
  auth/TokenIssuer.java
Not changed:
  services/DocumentService.java
  repositories/DocumentRepository.java

New risk:
  TokenIssuer no longer puts tenantId into token.
  Existing services trust tenantId from claims.
```

Scanning only `TokenIssuer.java` cannot prove authorization still holds. Consider **contract-semantic changes** and reverse dependencies.

### 12.3. Generated Code Is Not Always in Git Diff

If a PR updates an OpenAPI schema/template/annotation processor, generated runtime code can change even though generated files aren't committed. Attach triggers to **code-generation sources** and re-extract/re-scan relevant outputs. Skipping generated code is safe only when the generator source, owner, and compensating controls are reviewed.

### 12.4. Diffing New Findings vs Result Baselines

When comparing PR findings against a baseline, verify:

- Does the base SHA match the target branch?
- Was the baseline report built with equivalent ruleset/engine/scopes?
- Did a rule upgrade create "newly detected" findings without code edits?
- Does finding identity survive file renames/moves?
- Does the tool fail closed when the baseline is missing/corrupt?
- Do legacy issues still have risk owners/tickets?

**A baseline separates new from old; it does not replace scanning source at the current revision.**

## 13. Triggers Requiring Deep/Full Analysis Regardless of Diff Size

| Trigger | Why Fast-Only Falls Short | Mandatory Check |
|---|---|---|
| New API controller/route | New entry point connecting to old sinks | Deep taint + route/API tests |
| Authn/authz/tenant logic edit | Trust/owner boundary shifts | Security code review + A/B tests |
| Sanitizer/source/sink model edit | Repo-wide taint graph changes | Rule fixtures + full relevant scans |
| Shared library/middleware edit | Multiple callers affected | Reverse dependencies / full |
| ORM/SQL/HTTP/file/command wrapper edit | Sink semantics change | Deep analysis + integration tests |
| Major dependency/lockfile update | Build/runtime/parsers differ | Dependency invalidation + deep |
| CI workflow/security policy edit | Required gates could be bypassed | Protected review + whole-pipeline validation |
| Ignore/include/exclusion update | Critical source could be skipped | Coverage audit + full |
| Code generator/annotation processor edit | Runtime source changes | Regenerate/extract and scan |
| New language/module added | Rule/parser coverage unclear | Language onboarding + positive controls |
| Missing/untrusted Git base | Changed-files list untrustworthy | Full-required fallback |
| Release candidate / new public exposure | Larger blast radius than typical PRs | Full SAST + scoped DAST |
| Scanner warning/error/timeout | No trustworthy result | `SCAN_FAILED` or `INCONCLUSIVE` |
| Cache corruption/stale provenance | Intermediates no longer valid | Invalidate + clean run |

### 13.1. When Is Changed-File Scanning Appropriate?

- Local structural patterns needing no dependency/call graph.
- Rules verified to match single-file independently of surrounding contexts.
- Policy-checked docs-only diffs.
- Supported incremental engines proven via positive controls.

It is **not the default** for global SQLi/SSRF/XSS taint when engines need sources and sinks across separate files.

### 13.2. Scope Classification Failures Must Fail Closed

If the classifier cannot interpret binary edits, renamed paths, submodules, or new tool syntax, return **ESCALATE_TO_FULL** or `REVIEW_REQUIRED`. Never default to `SKIP_SAST` on unknown input changes.

### 13.3. Changing Rules Changes Risk Assumptions

A PR editing only `semgrep-rules.yml` is not "no application code changes." It can disable SQLi sinks, alter severities, or break dataflow detection. Run fixture regressions and full relevant scans under protected review.

## 14. Cache Taxonomy: What to Cache and What Not to Cache

**Caching means reusing intermediate data under a valid contract**, never reusing old security conclusions.

| Cache Type | Examples | Relative Safety | How to Key/Invalidate |
|---|---|---|---|
| Tool binaries/images | Semgrep CLI image, CodeQL CLI, SonarScanner | High if verified immutable/versioned | Image digest/tool version |
| Dependency downloads | Maven/Gradle/npm | High when provenance/lockfile matches | OS/toolchain/lock hash |
| QL packs/rules | CodeQL query pack downloads; Semgrep rules | Conditional | Pack version/digest/rule config |
| Build outputs | Maven `target`, Gradle cache | Conditional, especially CodeQL extraction | Source/deps/toolchain/build flags |
| Scanner analyzer plugins | SonarScanner user home | Conditional on server/plugin version | Scanner/server version, checksums |
| Parser/query compilation intermediates | Tool-specific | Only when officially supported | Tool/library + source scope |
| CodeQL extracted database | DB for commit SHA | **Very strict** | SHA, build, language, extraction config |
| Raw scan output/SARIF | Findings/locations/paths | Never reuse as verdict for new commit | Exact scan run/commit/ruleset |
| New-code baseline | Findings of base ref | Comparison only | Base SHA, ruleset, scope, engine |
| SonarQube Quality Gate status | Server verdict of one analysis | **Never cache as a new CI verdict** | Always fetch exact analysis task/status |
| Security exception approvals | Risk owner decisions | Expiry/scope bound; not a technical cache | Finding root cause, owner, TTL |

### 14.1. Dependency Cache ≠ SAST Result Cache

```text
Good:
  Reuse Maven jar downloads matched by dependency manifest.

Unsafe:
  Reuse security scanner SARIF from commit A
  while reporting SAST PASS for commit B.
```

Even when cached dependencies stay identical, modified source must still be analyzed at the target revision.

### 14.2. Build Caches Require Extra Care Around Extraction

CodeQL extraction can hook into compiler invocations/build outputs. If a build cache skips **running the compiler/extractor** where needed, the DB may miss new classes. Using build caches may be supported in some workflows, yet must verify:

- Did the extractor observe the source requiring analysis?
- Are critical files present in the database?
- Did the tool report missed compilation/extraction?
- Does a newly added positive fixture produce a finding?
- Does a cache-disabled clean run yield identical coverage?

If they diverge, do not treat "cache hit" as success; fix the build/extraction integration.

### 14.3. Stale Server-Side Configuration

SonarQube Quality Profiles, plugins/rules, and New Code Definitions can change server-side **without changing the Git SHA**. Cache keys built solely from commits are insufficient for every analysis. Track server/profile provenance or force the engine to apply fresh config.

## 15. Designing Cache Keys, Restoration, and Invalidation

An appropriate key represents the **meaning of the data being reused**:

```text
dependency-cache:
  OS + architecture
  build tool version + JDK/Node version
  dependency lockfiles / pom/Gradle state
  trusted registry provenance

scanner-tool-cache:
  tool binary/image digest
  OS + architecture
  required plugin versions

query-pack-cache:
  CodeQL CLI/library version
  query pack digest + models
  platform/trust context

scan-result-identity:
  repository and target commit SHA
  language/source roots
  rule/query pack digest
  engine/version/edition
  build/extraction config
  baseline SHA (for new-vs-existing only)
```

**The last block is result identity, not a cache key for output reuse.** It proves a result matches its source; never feed old outputs directly to a new commit.

### 15.1. Restore Keys Can Enable Cache Poisoning

Many CI caches allow prefix fallbacks. For example, a dependency cache for a new lockfile might restore from an older key before updating packages. Using fallback caches for scanner results or compiled modules without integrity checks can leave stale data behind.

Recommended policy:

1. Restore caches only from authorized trust domains.
2. Revalidate package locks/manifests and checksums after restore.
3. Prevent untrusted PRs from writing/poisoning protected branch caches.
4. Keep secrets and raw scanner DBs/reports out of globally shared caches.
5. Cache misses must make builds/scans **slower**, never skip security gates.
6. Version/rule/dataflow/config edits ⇒ invalidate or verify supported reuse.

### 15.2. Cache Keys Must Never Contain Tokens

```yaml
cacheKeyDesign:
  tool: codeql
  os: linux
  arch: amd64
  cliVersion: pinned
  queryPackDigest: reviewed
  sourceSha: recorded-if-db-cache
  buildConfigDigest: reviewed
  secret: NEVER_STORE_IN_KEY
```

A token inside cache keys, logs, or artifact metadata can leak. Use a dedicated secret manager and short-lived credentials.

### 15.3. Cache Hit Rate Is Not the Only Metric

A pipeline with a 99% cache hit rate that parses only 70% of critical Java sources is failing. Monitor **cache hits alongside extracted/scanned critical files, parse errors, and positive fixtures**.

## 16. Cache Security: Untrusted PRs, Secrets, and Provenance

Speeding things up can introduce **supply-chain risk** if caches cross trust domains.

### 16.1. Trust Boundaries in CI

```text
Trusted protected branch:
  approved security rules, workflows, pinned binaries

Untrusted PR from fork:
  may edit source/build scripts, attempt to poison cache,
  must not receive production secrets or write protected cache

Scanner artifacts:
  source snippets, analysis DB, SARIF paths and issue traces
  may reveal proprietary code or credentials
```

### 16.2. What Never to Do

- Restore compiled/extracted DBs from an untrusted PR to evaluate trusted `main` without integrity verification.
- Put GitHub tokens, private registry credentials, or DAST test user secrets into cached directories.
- Use public/shared caches for raw CodeQL DBs, SARIF with private source, or Sonar issue evidence.
- Use `pull_request_target` checking out untrusted PR code to run builds with secrets without explicit trust controls.
- Pin scanners via floating tags without recording digests; when tools shift, caches become incomparable.
- Add `continue-on-error` to mandatory checks just because a cache miss caused a timeout.

### 16.3. Safer Path: Optimize Download Caching

Most gains come fairly safely from trimming cold-start overhead:

1. Cache dependencies by lockfiles + toolchain + OS.
2. Restore only from protected/trusted scopes when privileged artifacts are involved.
3. Have package managers verify checksums/integrity.
4. Pin scanner image digests or reviewed SHAs/versions.
5. Recreate actual scan outputs on the target source commit.
6. Reject caches on metadata mismatches.
7. Treat cache misses as **performance events**, not security PASS/FAIL.

### 16.4. Threat Model for Caches

| Attacker Capability | Scenario | Control |
|---|---|---|
| Edits PR branch | Poisons build output/cache key | Separate trusted cache write permissions |
| Alters build scripts | Exfiltrates data during scan | Sandboxed runners, least privilege, egress policy |
| Edits ruleset in PR | Disables blocking checks | Protected policies and security reviewers |
| Replays stale artifact | Supplies old SARIF for fake PASS | Revision/version/manifest attestation |
| Injects malicious dependency | Build cache fetches fake package | Lockfile integrity + trusted registries |
| Reads cache artifacts | Extracts source/secret traces | Restricted retention/ACL, redaction |

**A cache hit is valuable only when data validity is proven.**

## 17. GitHub Actions Pattern: Cache Dependencies, Not SAST Verdicts

The pattern below illustrates **stage separation** using placeholder tool versions/rulesets. It is **not production-ready YAML**: pin actions by commit SHA, select scanner image digests, verify CLI versions, and add a structured result validator per policy. The goal is illustrating **caching dependencies while always scanning fresh checkouts**.

### 17.1. Workflow Skeleton

```yaml
name: sast-optimized-lab

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  semgrep-fast:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4

      - name: Restore Python tool dependencies
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip

      - name: Install approved Semgrep version
        shell: bash
        run: |
          python -m pip install "semgrep==<PINNED_VERSION>"

      - name: Run required rules on target checkout
        shell: bash
        run: |
          set -euo pipefail
          mkdir -p artifacts
          semgrep version
          semgrep scan \
            --config security/semgrep-rules \
            --json --output artifacts/semgrep.json \
            src/main/java web/src

      - name: Evaluate mandatory scan coverage
        shell: bash
        run: |
          set -euo pipefail
          test -s artifacts/semgrep.json
          # Replace with trusted implementation validating:
          # commit SHA, rules/engine, critical files, skipped/parse errors,
          # fixture capabilities, blocking findings and accepted exceptions.
          echo "Lab syntax only: production coverage gate not implemented."
```

Here `semgrep==<PINNED_VERSION>` is a **placeholder** requiring replacement with an actual version; do not run literally. `actions/setup-python`'s pip cache expects matching requirements/lockfiles for reproducible cache keys; installing directly from CLI without a lockfile does not guarantee effective caching. Do not treat the workflow above as a complete security gate until the validator is implemented.

### 17.2. Proper Design with CodeQL

Use GitHub's supported CodeQL workflow/action or CodeQL CLI. Essentials:

- Checkout the exact SHA.
- Install pinned CodeQL CLI/actions versions.
- Use safe dependency caching for Maven/Gradle.
- Create/extract CodeQL DB for the exact revision and build.
- Run mandatory query suites and security models.
- Ensure QL tests pass when rules/models change.
- Store SARIF per run/version, never reusing cached SARIF.
- Have branch protection wait for the final CodeQL status / aggregate gate.

If the CodeQL action offers **official automatic dependency caching/incremental capabilities** in the active version, consult docs and test on fixtures rather than overriding action internals.

### 17.3. Prevent "Fast Subsequent Tool Downloads" from Becoming Drift

Record actual tool versions from `semgrep version`/`codeql version` or trusted installer metadata, comparing against expected digests. If the environment loads an unexpected tool from cache due to PATH collisions, fail policy rather than silently running old rules.

## 18. Monorepos: Split Workstreams While Preserving Cross-Module Context

A monorepo may hold Java service A, TypeScript UI B, shared Java library C, Go service D, and config E. Scanning everything in one monolithic job inflates latency; splitting jobs enables parallelism.

### 18.1. Language/Service Matrix

```text
Job java-sast:
  source: services/orders + libraries/common-security
  rules: Java security + CodeQL Java where required

Job frontend-sast:
  source: apps/web + shared TS packages
  rules: TS/JS DOM & Node APIs

Job go-sast:
  source: services/gateway + shared Go packages
  rules: Go security models

Job config-sast:
  source: IaC, deployment and CI files
  rules: config/policy scans

Aggregate:
  verify every required module is covered by >=1 job,
  reconcile cross-module risk paths.
```

### 18.2. Don't Lose Cross-Module Flows When Splitting

Example:

```text
gateway → shared auth library → orders service
Controller in service A → shared repository B
Frontend raw HTML component in shared UI package
```

If the pipeline scans only the changed module without including shared dependencies, or the engine lacks cross-module graph support, ensure equivalent coverage via **full/deep scans** or targeted integration security tests.

### 18.3. Module Dependency Graph

A sound policy can calculate:

- Changed module set.
- Reverse dependency closure (modules calling a changed shared module).
- Security-sensitive change triggers.
- Global policy/rule/model changes.
- Cross-language/service boundary flags.
- Scanner capability per language/module.

For a shared auth library used by 20 services, "scan only the library" may fall short. If the reverse-dependency graph cannot be resolved, fall back to full/scheduled deep scans and log the gap explicitly.

### 18.4. Cross-Service Dataflows Are Not Solved by One Scanner Alone

Semgrep/CodeQL per repo do not automatically stitch HTTP/message-broker hops between services into one taint path. For schema/trust contract changes, use contract tests, integration DAST/API tests, and security architecture reviews. A monorepo matrix does not turn static analysis into interservice analysis.

### 18.5. Matrix vs Cost

Suppose sequential Java 14m + TS 5m + IaC 1m = 20m; running in parallel yields ~14m wall time plus overhead. Yet total runner-minutes stay ~20m or higher, excluding cold starts. Size concurrency within runner CPU/RAM/cache limits.

## 19. CPU, RAM, I/O, Timeouts: Optimize the System Instead of Dropping Checks

### 19.1. Bottleneck Classification

| Symptom | Likely Bottleneck | Appropriate Action |
|---|---|---|
| CPU 100%, spare RAM | Parsing/query compute | Profile rules/queries, parallelism |
| RAM near limit/OOM | Global analysis pressure | Increase RAM, reduce concurrency, tune engine |
| Low CPU, slow disk | CodeQL DB I/O/build | SSDs, workspace locality |
| Heavy network waits | Dependency/plugin downloads | Cache downloads / registry mirrors |
| Long CI queues | Runner capacity | Autoscaling/scheduling |
| Sonar CE server backlog | Server processing | Size server / monitor queue; do not skip gate wait |
| Very slow report upload | SARIF/JSON size | Review duplicate results, compress/redact as allowed |
| One massive file | Generated/minified parsing | Inventory and controlled exclude/scan source of truth |
| Many false positives | Triage load, not CPU | Refine models/rules with fixtures |
| Slow interfile scan | Dataflow graph scope | Risk-aware query selection, engine support |

### 19.2. Concurrency Is Not Free

Two heavy CodeQL jobs sharing an 8 GiB RAM host can thrash, causing page faults/OOMs. Cap concurrent security jobs and allocate dedicated runners for heavy queries. When benchmarking, log peak RAM, CPU-seconds, disk bytes, and scanner timeouts.

### 19.3. Classify Timeouts Accurately

```text
Scan took longer than 15m and was killed
  != no findings
  = SCAN_TIMEOUT / INCONCLUSIVE
```

On job timeout, perform bounded retries or allocate adequate runner resources; never emit `0 findings` when reporting is incomplete. Within CI quotas, consider separating fast feedback from deep required jobs with distinct timeouts.

### 19.4. Early Feedback and Speculative Work

Fast Semgrep can start right after checkout while CodeQL builds/extracts in parallel, reporting progress independently. Yet **early green** is not the aggregate final verdict; runner UIs must distinguish `FAST_PASS` from `SECURITY_PASS`.

## 20. Risks of Optimizing Solely by Alert Counts

A pipeline dropping from 50 findings down to 5 after:

- Changing the Quality Profile.
- Adding `.semgrepignore`.
- Omitting the `auth/` folder.
- Skipping Java annotation-processed source builds.
- Changing a CodeQL threat model or barrier.
- Checking only New Code while ignoring overall.
- Ignoring parse errors/timeouts.
- Reusing SARIF from an old commit.

**That may be a coverage regression, not remediation.**

### 20.1. Two Simulated Scenarios

```text
Before:
  scan wall time: 16m
  required rules: 120
  critical files: 100/100
  unsafe positive fixtures: 12/12
  findings: 8

After optimization A:
  scan wall time: 6m
  required rules: 40
  critical files: 55/100
  unsafe positive fixtures: 4/12
  findings: 1
  Verdict: COVERAGE_REGRESSION

After optimization B:
  scan wall time: 9m
  required rules: 120
  critical files: 100/100
  unsafe positive fixtures: 12/12
  findings: 8
  Verdict: PERFORMANCE_IMPROVED_WITH_SCOPE_PRESERVED
```

Numbers are **illustrative**, not real measurements. Outcome B delivers genuine operational value over A, even though A runs faster.

### 20.2. Pick Tamper-Resistant Metrics

Never tie bonuses/OKRs solely to `scan_duration_seconds`, or teams may shrink scope. SLOs need pairings:

- PR SAST p95 latency ≤ threshold.
- Required critical source/rules/positive controls coverage = threshold.
- Scanner errors/parse errors ≤ policy.
- Deep/full scan freshness ≤ SLA.
- Unreviewed blocking findings and accepted exception expiries have owners.

If any coverage threshold fails, hitting latency targets must still prevent a gate PASS.

## 21. Policy-as-Code: Separate Optimization Mechanics from Safety Invariants

Rather than hardcoding flags in pipeline YAML, define a **coverage contract** managed by security owners.

### 21.1. Illustrative Policy (Not a Semgrep/CodeQL Schema)

```yaml
sastOptimizationPolicy:
  service: lab-orders-api
  protectedPolicyVersion: sast-policy-v4

  requiredLanguages: [java, typescript, yaml]
  criticalPaths:
    - src/main/java/com/lab/security
    - src/main/java/com/lab/controller
    - src/main/java/com/lab/repository
    - web/src/security
  requiredRuleFamilies:
    - sql-injection
    - command-injection
    - dom-xss
    - auth-config
  requiredCapabilityFixtures:
    - java-direct-sqli
    - java-cross-file-sqli
    - ts-dom-unsafe
    - ts-text-content-safe

  fastPr:
    allowedForDocsOnly: true
    requireTrustedDiff: true
    requirePositiveControls: true
    onUnknownChange: FULL_REQUIRED

  fullScanTriggers:
    - auth-change
    - source-or-sink-model-change
    - dependency-major-update
    - ignore-or-ruleset-change
    - release-candidate

  cache:
    shareRawScannerReportsAcrossBranches: false
    allowDependencyCacheRestore: "trusted-with-integrity"
    reuseDatabaseAcrossCommits: false

  verdict:
    failOnCriticalSkippedFile: true
    failOnMissingRequiredRule: true
    failOnInvalidBaseline: true
    failOnScannerError: true
```

**This is a simulated organizational policy**, not something Semgrep/CodeQL executes directly. Implement a dedicated validator with trusted inputs, schema versioning, and tests. Do not let PR authors edit `requiredRuleFamilies` or `reuseDatabaseAcrossCommits` to bypass gates.

### 21.2. Three-Layer PASS Conditions

```text
Execution:
  scanner completed, output valid, revision correct

Coverage:
  required file/rule/language/mode/positive fixtures preserved

Risk:
  blocking findings resolved or governed exceptions valid

PASS:
  only when all required dimensions satisfy protected policy
```

A fast PR job may return `PASS_WITH_DECLARED_SCOPE`, while the release aggregator still enforces deep/full/DAST controls per policy.

## 22. Quality Gates Must Separate Execution, Coverage, and Findings

A scanner exiting 0 does not prove every critical path was analyzed. Organizations need **a composite verdict** beyond process status.

### 22.1. Decision Matrix

| Scan Execution | Coverage | Blocking Findings | Verdict |
|---|---|---|---|
| PASS | COMPLETE | None | `PASS_WITH_DECLARED_SCOPE` |
| PASS | COMPLETE | Confirmed blocking | `FAIL_SECURITY` |
| PASS | COMPLETE | Unreviewed high impact | `REVIEW_REQUIRED` per policy |
| PASS | INCOMPLETE | 0 or more | `INCONCLUSIVE_COVERAGE` |
| FAIL/TIMEOUT | UNKNOWN | Unknown | `SCAN_FAILED` |
| PASS | COMPLETE | Accepted risk with approval/expiry | `PASS_WITH_APPROVED_EXCEPTIONS` |
| PASS | NOT_APPLICABLE | No target for that check | `NOT_APPLICABLE` for that specific check only |
| PASS | STALE_RESULT | Untrustworthy | `INVALID_RESULT_PROVENANCE` |

### 22.2. Illustrative Policy Evaluator

```javascript
function evaluateSastOptimizationGate(run) {
  if (!run.sourceRevisionMatchesExpected) {
    return "INVALID_RESULT_PROVENANCE";
  }

  if (!run.scannersCompleted || !run.resultsParsed ||
      run.fatalScannerErrors > 0) {
    return "SCAN_FAILED";
  }

  if (!run.changeClassificationTrusted ||
      !run.requiredFilesCovered ||
      !run.requiredRulesEnabled ||
      !run.requiredCapabilityFixturesPassed ||
      run.criticalParseErrors > 0 ||
      run.criticalSkips > 0 ||
      !run.incrementalBaselineValid) {
    return "INCONCLUSIVE_COVERAGE";
  }

  if (run.confirmedBlockingFindings > 0) {
    return "FAIL_SECURITY";
  }

  if (run.unreviewedBlockingFindings > 0) {
    return "REVIEW_REQUIRED";
  }

  if (run.acceptedRisks > 0) {
    return run.allExceptionsApprovedAndUnexpired
      ? "PASS_WITH_APPROVED_EXCEPTIONS"
      : "FAIL_POLICY";
  }

  return "PASS_WITH_DECLARED_SCOPE";
}
```

**This pseudocode is not a Semgrep, CodeQL, or SonarQube API.** For genuinely N/A docs-only PRs on a given analyzer, `incrementalBaselineValid` can follow a dedicated policy branch; never default it to false for all full scans. Input flags must come from trusted logs/manifests/tool outputs, never blindly read from PR files.

### 22.3. "Fast Skip" Is a Reasoned State

If policy permits skipping a deep job for docs-only PRs:

```json
{
  "exampleOnly": true,
  "check": "codeql-deep-on-pr",
  "status": "NOT_APPLICABLE",
  "reason": "Trusted diff classified documentation-only",
  "policy": "sast-policy-v4",
  "requiredFollowup": "Full main scan remains scheduled"
}
```

This is not native tool output. If the classifier fails, status must be `INCONCLUSIVE_CHANGE_SCOPE` or full fallback, never falsely `NOT_APPLICABLE`.

## 23. Designing a Meaningful Before/After Benchmark

### 23.1. Set Goals Covering Both Performance and Security

```text
Performance target (illustrative):
  PR SAST p95 wall time: <= 10 minutes
  Daily runner-minutes: reduction >= 20%

Security guardrails:
  Critical source file coverage: 100%
  Critical parser errors: 0
  Required rule IDs enabled: 100%
  Required unsafe fixtures detected: 100%
  Required safe fixtures falsely alerted: <= policy threshold
  Stale scanner results reused as new: 0
  Security gate invalid/inconclusive: never silently PASS
```

All thresholds are illustrative, needing approval and calibration to repo size/risk. Cutting compute by 20% while losing cross-file source→sink detection is a **failure**.

### 23.2. Pick a Representative Corpus

Never benchmark on a README-only PR and extrapolate to a multi-language repo. Include at least:

- **S1:** Java controller edits with an unchanged SQL sink in another file.
- **S2:** TypeScript raw DOM sink in a shared component.
- **S3:** Dependency/lockfile edit altering sanitizer/SDK behavior.
- **S4:** Security rule/ignore file edit.
- **S5:** Java generated code / annotation processor edit.
- **S6:** Monorepo shared auth library impacting multiple services.
- **S7:** Genuine N/A docs-only diff.
- **S8:** Invalid/stale baseline, parse failure, or scanner timeout.

Each scenario needs source SHA, expected files, required rule IDs, and positive/negative fixtures. S8 is critical: the pipeline must **never** turn green when technical prerequisites fail.

### 23.3. Cold vs Warm Caches

Run multiple samples across two groups:

| Experiment | Cache | Question |
|---|---|---|
| E1 Baseline cold | Disabled/empty | Worst-case setup cost? |
| E2 Baseline warm | Same trusted cache | Current normal PR latency? |
| E3 Optimized cold | New workflow, no hits | Are cache misses still valid? |
| E4 Optimized warm | Trusted cache populated | Real steady-state benefit? |
| E5 Ruleset upgrade | Cache invalidated appropriately | Catches regressions? |
| E6 Untrusted branch | Protected cache policy | Any cache poisoning risk? |

Never compare `E1 cold` against `E4 warm` and claim the whole delta as algorithmic optimization.

### 23.4. Measuring Speedup

Suppose on the same corpus, p95 before = 21 minutes and p95 after = 12 minutes:

\[
\text{Speedup} = \frac{21}{12} = 1.75\times
\]

\[
\text{Time reduction} = \frac{21 - 12}{21} \times 100\% \approx 42.9\%
\]

**However**, this conclusion holds only while coverage/TP/FP guardrails pass. If a critical code path was dropped, never write `42.9% optimization successful`.

### 23.5. Tail Latency and Human Feedback

Good p50 with poor p95 may stem from cache misses, long Java builds, or waiting on a SonarQube server. Optimizing p95 keeps developer reviews moving. Also measure:

- Time to **first actionable finding**.
- Time to **final mergeable security verdict**.
- False-positive triage time.
- Full/deep scan age and SLA.
- Retry rate due to infrastructure failures.

Never shrink time-to-first-feedback while hiding a much longer final verdict delay.

## 24. Runbooks When SAST Suddenly Slows Down or Loses Findings

### 24.1. Scenario A — Semgrep Jumps from 4 to 13 Minutes

**Possible causes:** new rule pack enables expensive taint, new parser/language version, generated bundle accidentally included, slow network fetches, or lower runner CPU.

**Runbook:** compare versions/rule IDs/source roots/time breakdown, inspect file sizes/skips/errors, run the benchmark corpus, verify positive fixtures. If one rule is genuinely expensive, profile that rule and rewrite patterns with tests; never disable an entire security family.

### 24.2. Scenario B — CodeQL DB Creation Jumps from 6 to 18 Minutes

**Possible causes:** dependency cache miss, Maven profile shift, more build modules, different compiler toolchain, poor CI runner disk/IO, or DB extraction errors/retries.

**Runbook:** separate setup/download/build/extract timings, inspect cache keys, javac invocations, extracted source coverage, and RAM/IO. Never switch to reusing an old commit's DB to hit latency targets.

### 24.3. Scenario C — SonarQube Scanner Uploads Yet Gate Takes 10+ Minutes

**Possible causes:** server Compute Engine queue/backlog, timeout, task failure, or wrong project/branch.

**Runbook:** check task status/CE queue, verify analysis ID and capacity; tune server/queue and timeouts per policy. Never drop gate waits to report PASS early.

### 24.4. Scenario D — Alerts Drop from 30 to 2 After Optimization

**Possible causes:** ignored files, lost query pack, altered baseline, disabled rules, scanner parser failure, stale cached report, or actual code fixes.

**Runbook:** compare source SHA, rulesets, scopes, errors, positive controls, and code diffs. If no code fix occurred yet critical detection vanished, return `COVERAGE_REGRESSION`.

### 24.5. Scenario E — 100% Cache Hit Rate Yet Jobs Fail

**Possible causes:** corrupt cache, wrong architecture/toolchain, poisoned artifact, stale binary, or permissions.

**Runbook:** invalidate cache, clean-reinstall from trusted registries, verify checksums/versions; never skip the scanner because setup failed.

### 24.6. Scenario F — PR Changed Files Suspiciously Empty

**Possible causes:** shallow checkout, wrong base branch, force push, path parsing bug, or non-zero Git exit swallowed by the shell.

**Runbook:** verify merge-base SHA, fetch history, inspect git diff output/errors and protected classifier. Until fixed, run the full required scope.

### 24.7. Scenario G — Deep Scan Exceeds 30 Minutes and Auto-Cancels

If a mandatory deep job gets canceled due to concurrency/quotas, the PR must not receive a security PASS. Tune runner scheduling/concurrency, resource budgets, proper job timeouts, and authorized policy exceptions only when truly justified.

### 24.8. Scenario H — New Code Reports "0 New" Despite Legacy SQLi

A valid baseline may show the flaw predated the PR. Still, **the risk is not eliminated**. Track the legacy issue with an owner/SLA, and check whether the PR makes that path easier to reach. Never use "pre-existing" to dismiss risk.

## 25. Case Study: Optimizing SAST for a Java/Spring + React Monorepo

### 25.1. Simulated Context

```text
lab-commerce/
  services/orders/src/main/java/
  services/accounts/src/main/java/
  libraries/auth-common/src/main/java/
  apps/web/src/
  infra/
  security/semgrep-rules/
  security/codeql-queries/
```

After one month of observation (**hypothetical numbers**):

| Stage | Before p95 | Issue |
|---|---:|---|
| Runner setup | 2 min | Image/tool downloads every run |
| Maven build/CodeQL extraction | 11 min | Cold Maven cache, repeated builds |
| Semgrep | 6 min | Several minified/generated files |
| CodeQL queries | 8 min | Heavy dataflow suite |
| Reporting/CE | 2 min | Upload/server queue |
| PR critical path | 21 min | Stages partially overlap |

### 25.2. Approved Optimization Changes

1. **Pin tool images/CLIs** and cache downloads with integrity/lockfiles.
2. Run Semgrep fast pattern checks early in parallel with CodeQL extraction.
3. Exclude only verified non-security generated artifacts while still scanning source generators and critical output paths.
4. Use a language-specific matrix so TypeScript never waits for Java builds.
5. Separate CodeQL query tests and custom model validation into protected checks.
6. Build a **fresh CodeQL DB for every required commit**, never copying old DBs.
7. For classifier-verified docs-only PRs, mark deep SAST N/A per policy while keeping full main under SLA.
8. On auth/shared-library/CI/rule edits, trigger full/deep scans and authorization tests.
9. Verify file/rule/mode/positive-fixture coverage in the aggregator.
10. Distinguish fast PR vs deep/release statuses clearly in branch protection.

### 25.3. Illustrative Benchmark Results

| Metric | Before | After | Conclusion |
|---|---:|---:|---|
| PR SAST p95 wall | 21 min | 11 min | ~47.6% reduction |
| Cold dependency download | 2.0 min | 0.6 min (warm) | Report cold and warm separately |
| Critical source files parsed | 100/100 | 100/100 | No scope loss |
| Required rules enabled | 140/140 | 140/140 | No mandatory rules dropped |
| Unsafe fixtures detected | 14/14 | 14/14 | Detection regression controls intact |
| Required cross-file path | PASS | PASS | Deep mode still checks it |
| Full main scan freshness | ≤1 day | ≤1 day | SLA preserved |
| New security findings | 3 | 3 | Did not vanish unexpectedly |
| OOM/timeout runs | 2% | 0.5% | Better reliability |

These numbers **are not real experimental measurements**. Cutting p95 from 21 to 11 while dropping 50 critical files would fail the exercise. Collect real metrics and record provenance before claiming optimization success.

### 25.4. A Concrete PR

A PR edits `libraries/auth-common/TokenClaims.java` (which previously stored `tenantId`, and the new version might drop it). Though only one file changed, the classifier flags **AUTH_POLICY_CHANGE**. Pipeline:

- Semgrep pattern checks run early.
- Required Java CodeQL global taint/auth queries still run with full relevant context.
- Repo policy checks shared-library reverse dependencies.
- API A/B tenant-isolation tests run on ephemeral staging.
- ZAP may passive-scan headers/cookies if configs change, though BOLA business assertions are separate tests.
- The aggregate gate does not turn green just because changed-file patterns found nothing.

### 25.5. Optimizations Must Not Break Release Gates

Post-merge, full main scans / scheduled runs must still complete within SLA. Before release or public exposure changes, full/targeted deep SAST and DAST API tests are governed by the threat model—never substituted with fast-only PR checks.

## 26. Correlating Semgrep, CodeQL, SonarQube, and ZAP After Optimization

Optimized SAST must preserve the ability to **read and verify findings**:

- A Semgrep structural finding may highlight SQL string concatenation.
- A CodeQL dataflow path may trace HTTP controller→service→JDBC sink.
- A SonarQube issue may anchor primary at the sink with secondary locations.
- ZAP DAST can observe runtime behavior given proper staging/auth/routes, yet cannot verify every BOLA policy automatically.

### 26.1. Do Not Inflate Multiple Observations into Multiple Vulnerabilities

One unsafe SQL query may trigger three SAST alerts. Create **one logical finding** capturing the source→sink root cause while retaining refs/versions from each tool. On fix, run comparable scans and regression tests; never auto-close just because one tool stopped reporting after scope optimization.

### 26.2. DAST Does Not Cure SAST Coverage Gaps

If CodeQL cross-file analysis was skipped for latency, running ZAP baseline on the homepage **does not compensate for the gap**. DAST requires matching route/auth/fixture/behavior coverage, while source-only paths require SAST or manual review. Pick compensating controls by **risk path**, not tool name.

### 26.3. Verifying Fixes After Optimization

```text
Before:
  Java HTTP input reaches raw SQL through Service/Repository.

Patch:
  Parameterized query; input bound as a value.

Evidence:
  Same source revision/build verified.
  Semgrep/CodeQL modes and security rules still applicable.
  Positive unsafe fixture still detected.
  Safe integration test demonstrates binding semantics.
  Critical source files still included.
  Targeted DAST/API test reaches required route with valid session.
  Accepted risks/suppressions reviewed.

Decision:
  FIX_VERIFIED within declared risk path.
```

**"The finding disappeared after enabling caching" is never sufficient proof of a fix.**

## 27. Hands-On Exercises and Self-Check Questions

### Exercise 1 — Distinguishing Three Types of "Incremental"

One Semgrep workflow scans only changed files; another scans full scope yet gates only new findings; a third uses an engine supporting computation reuse across revisions.

**Task:** Name each approach accurately, list the evidence needed to claim coverage, and explain why all three must not be called the same mode.

### Exercise 2 — Cross-File False Negative

A PR edits only `OrderController.java`; the SQL sink sits in unchanged `OrderRepository.java`.

**Task:** Draw the source→sink path, state the risk of changed-files-only scanning, and design a deep/fallback scan.

### Exercise 3 — Unfair Benchmark

A team reports a 70% time reduction comparing a cold-cache Java+TS full scan before optimization against a warm-cache docs-only PR after optimization.

**Task:** Choose a corpus, tool versions, runner class, and cold/warm comparisons for a valid measurement.

### Exercise 4 — Shrunk Rule Pack and Vanishing Alerts

Before: 8 minutes, 140 rules, 10 findings. After: 3 minutes, 30 rules, 1 finding.

**Question:** Can this be called a successful optimization? Which file/rule/fixture metrics must be added?

**Guidance:** Insufficient; must verify required rule coverage and detection equivalence.

### Exercise 5 — Caching CodeQL DB Across Commits

A DB extracted at commit A is restored to run CodeQL on commit B despite source edits.

**Task:** Classify `INVALID_RESULT_PROVENANCE` and describe safer dependency/build caching that still re-extracts commit B properly.

### Exercise 6 — Maven Build Cache and Annotation Processors

After enabling caching, the CodeQL database misses a security config class generated by an annotation processor.

**Task:** Distinguish build speedup from extraction gaps, and design smoke queries/positive controls to catch regressions.

### Exercise 7 — SonarQube New Code

The PR Quality Gate is green, yet Overall Code still contains an old vulnerability; the Quality Profile did not change.

**Question:** What is the accurate conclusion about the PR? How should the organization track legacy risk and full scans?

### Exercise 8 — Altered New Code Definition

After a server upgrade / baseline change, new findings drop from 12 to 2 despite unchanged source.

**Task:** Compare baseline SHA, profile, server version, and issue statuses before concluding remediation.

### Exercise 9 — Cache Poisoning in PR Forks

An untrusted fork can write to a cache that protected `main` restores.

**Task:** Design trust boundaries, cache read/write permissions, checksum validation, and separate rules for raw scanner artifacts.

### Exercise 10 — Dependency Change Without Source Change

Only `pom.xml` changes the Spring framework version; Java security code is unchanged.

**Task:** Why shouldn't all SAST be skipped? Cover parser/model compatibility, dependency risks, and integration tests.

### Exercise 11 — Shared Authorization Library Change

`auth-common` is used by 12 services. One file changes; the job scans only that file.

**Task:** Propose reverse-dependency scanning, deep/required CodeQL, API A/B tenant tests, and policy when the dependency graph is incomplete.

### Exercise 12 — High Cache Hit Rate Yet Poor p95

Dependency cache hits 95%, yet CodeQL global taint occasionally OOMs and retries push p95 to 24 minutes.

**Task:** Diagnose RAM/threads/IO, queueing, query suites, and fixture coverage without disabling SQLi rules.

### Exercise 13 — Adding Parallel Jobs

Moving from 1 job at 20 minutes to 4 jobs cuts wall time to 9 minutes, yet total runner-minutes jump from 20 to 38.

**Task:** Distinguish developer latency gains from compute cost; does it satisfy budget SLOs?

### Exercise 14 — Wrong Diff Baseline

A PR targets `release/2.0`, yet the script hardcodes `origin/main`; merge-base does not represent actual changes.

**Task:** Obtain the base from trusted PR metadata, handle shallow clones, and design full fallbacks when unverifiable.

### Exercise 15 — Renames and Generated Code

A PR edits an OpenAPI schema, changing generated server controllers even though generated outputs are not committed.

**Task:** Classify the trigger, pick regeneration/extraction stages, and review paths before scanning.

### Exercise 16 — Semgrep Fast Mode vs Deep Mode

Fast structural API scanning finds 0 matches; CodeQL global taint finds a path through a helper in another file.

**Task:** Explain the limits of both observations, avoid dismissing CodeQL, and design dedicated rule/path coverage.

### Exercise 17 — Empty Report on Timeout

A SAST job is killed after 8 minutes; the parser writes `results: []` before mandatory queries run.

**Task:** Classify `SCAN_FAILED`/`INCONCLUSIVE`, never `PASS`; add result-complete/provenance checks.

### Exercise 18 — Changed Sanitizer Model

A new data extension treats `trim()` as a SQL sanitizer, making alerts disappear.

**Task:** Write a positive unsafe fixture that must remain detected, and define a model review/rollback process.

### Exercise 19 — Docs-Only Optimization

A PR edits only `docs/howto.md`; the trusted diff classifier passes, and security policy allows skipping deep PR scans.

**Task:** Record `NOT_APPLICABLE` for that check and ensure scheduled/full main scans remain under SLA; when must full be forced?

### Exercise 20 — Verifying Fixes with ZAP

A patch replaces SQL concatenation with parameter binding. Relevant full Semgrep/CodeQL pass; ZAP baseline reports 0 alerts yet failed to log in.

**Task:** State what evidence proves the source fix and what runtime evidence is missing; do not mark end-to-end risk `FIX_VERIFIED` if API tests are mandatory.

### Exercise 21 — Building a Quality Gate

Write pseudocode distinguishing `SCAN_FAILED`, `INCONCLUSIVE_COVERAGE`, `FAIL_SECURITY`, `REVIEW_REQUIRED`, `PASS_WITH_APPROVED_EXCEPTIONS`, `PASS_WITH_DECLARED_SCOPE`, and `NOT_APPLICABLE`.

### Exercise 22 — Metrics Dashboard

Design a panel showing p50/p95 duration, CPU/runner cost, cache hits, required file/rule coverage, parser errors, fixture TP/FP, full scan age, and exceptions. Add an alert when latency drops while critical file coverage drops.

### Exercise 23 — Untrusted CI Runners

A PR Dockerfile has a build script that can execute arbitrary code, while the pipeline mounts the Docker socket and caches using a production registry token.

**Task:** Analyze the threat model, least privilege, ephemeral runners, and separating trusted cache population.

### Exercise 24 — Rule Performance Refactoring

A broad Semgrep regex rule runs slowly on minified JS. The team proposes excluding all of `web/src`.

**Task:** Optimize the rule/target accurately, verify DOM sinks stay covered, and benchmark positive/negative fixtures.

### Exercise 25 — Unowned Slow Full Main Scan

Fast PR scans stay green while scheduled deep scans fail for two straight weeks due to OOM; the branch keeps releasing.

**Task:** Design freshness SLOs, monitoring, owner escalation, and release blocks/risk exceptions per policy.

### Exercise 26 — Complete Optimization Report

Write a `sastOptimizationAssessment` containing: `sourceSha`, `baseSha`, `toolVersions`, `rulesetHash`, `cacheProvenance`, `scanScope`, `positiveFixtures`, `p95Latency`, `runnerMinutes`, `coverageStatus`, `findings`, `exceptions`, `decision`, and `unverifiedPaths`. Never fabricate fake numbers as actual results.

## 28. Checklist for Efficient and Safe SAST Operations

- [ ] Clearly defined whether the optimization goal is latency, compute cost, or reliability.
- [ ] Have p50/p95 baselines on the same corpus, avoiding incomparable PR comparisons.
- [ ] Measure setup, downloads, build/extract, query/rule, and upload/server wait separately.
- [ ] Record CPU, RAM, I/O, cache hit/miss, and runner-minute cost.
- [ ] Distinguish input scope, rule scope, result scope, and evidence scope.
- [ ] Never equate changed-files-only with full-context taint coverage.
- [ ] Never infer New Code Quality Gate means scanning only changed lines.
- [ ] Verify Git diff base SHA / PR target rather than assuming `main`.
- [ ] Handle shallow clones, renames/deletes, and submodule errors.
- [ ] Unknown change classification falls back to full / fail-closed.
- [ ] Maintain an inventory of security-critical entrypoints, services, sinks, and policies.
- [ ] Shared library/contract edits trigger reverse-dependent analysis.
- [ ] Build/dependency/toolchain edits trigger proper invalidation.
- [ ] Generated sources have clear policy and ownership.
- [ ] Any rule/model/ignore edit is treated as a reviewed security policy change.
- [ ] Actual Semgrep modes/rules/languages tested against fixtures.
- [ ] Semgrep scans do not silently drop required cross-file flows.
- [ ] Fresh CodeQL database extracted for target SHA, or supported incremental behavior proven.
- [ ] CodeQL extraction smoke tests confirm critical sources exist in the DB.
- [ ] CodeQL query/model packs carry versions/digests and unit tests.
- [ ] Old SARIF/BQRS/issue verdicts are never reused for new commits.
- [ ] SonarQube Quality Profile / analysis scope recorded accurately.
- [ ] SonarQube server task / Quality Gate corresponds to the completed analysis.
- [ ] Dependency caches are separated from scanner-result caches.
- [ ] Cache keys include appropriate toolchain/OS/lock/rule digests.
- [ ] Cache restores never cross trust boundaries between PRs and protected branches.
- [ ] No credentials, raw source traces, or scanner sessions stored in shared caches.
- [ ] Cache poisoning and integrity verification are threat-modeled.
- [ ] Cache misses never cause mandatory scanners to skip.
- [ ] Fast PR checks have distinct names, never masquerading as full release gates.
- [ ] Full main / scheduled deep scans have SLAs, owners, and freshness monitoring.
- [ ] Security-critical PR triggers map to full/deep/risk-based tests.
- [ ] CPU/RAM/timeout budgets suit heavy global analysis.
- [ ] Scanner timeouts, parse failures, or missing outputs never turn into security PASS.
- [ ] Critical files scanned/parsed and required rules active meet policy.
- [ ] Unsafe positive fixtures remain detected after optimization.
- [ ] Safe negative fixtures do not trigger false rule claims.
- [ ] Interfile dataflow capabilities have evidence per engine/edition/language.
- [ ] New vs existing findings separated via compatible baselines.
- [ ] Findings vanishing after exclusion/cache/model edits are investigated.
- [ ] False positives triaged against rule claims/evidence rather than globally disabling rules.
- [ ] Accepted risks have approvers, owners, expiries, and compensating controls.
- [ ] Dashboards retain tool/version, ruleset, commit, cache, scope, and limitations.
- [ ] Drift is detected when tools/rules change while code stays unchanged.
- [ ] Semgrep/CodeQL/SonarQube duplicate alerts map to logical root causes.
- [ ] ZAP/API DAST compensates for runtime risks only with auth/route/scope evidence.
- [ ] Fixes verified via source edits, comparable scans, and regression tests.
- [ ] Cold/warm benchmarks, p50/p95, and resource costs evaluated before rollout.
- [ ] Every speedup confirms **coverage did not silently shrink**.
- [ ] PASS claims strictly match evaluated scope, and unverified areas are stated explicitly.

## 29. Summary: Optimization Does Not Mean Narrowing Security

**A fast, trustworthy SAST pipeline achieves three things at once:**

1. **Legitimately reduces time:** Leverages dependency/tool caches, cuts duplicate builds, tunes CPU/RAM/IO, splits modules sensibly, and parallelizes independent work.
2. **Preserves detection evidence:** Required sources, rules, queries, taint paths, and positive controls remain analyzed at the **exact commit/ruleset/engine**; changed-only and diff-aware modes are labeled truthfully.
3. **Makes honest decisions:** `PASS_WITH_DECLARED_SCOPE` applies only when execution, coverage, and risk gates pass; stale caches, parse errors, or missing deep analysis yield `INCONCLUSIVE`/`FAIL` as appropriate.

With **Semgrep**, optimize rulesets and separate structural checks from taint/cross-file flows. With **CodeQL**, measure build/extraction separately from global query costs, caching dependencies instead of reusing old DBs on new commits. With **SonarQube**, distinguish New Code Quality Gates from analysis scope and wait for server processing. With **OWASP ZAP**, verify runtime behavior in staging with proper routes/identities—never use a Baseline 0-alerts result to mask source→sink paths unobserved by SAST.

**Final principle:** Reduced runtime is an operational metric; **preserved and proven detection coverage** is what makes it a successful DevSecOps optimization.

## References

- [Semgrep Documentation](https://semgrep.dev/docs/) — CLI, rules, taint, CI workflows, configuration, and modes/editions.
- [Semgrep CLI Reference](https://semgrep.dev/docs/cli-reference) — verify flags, report/exit behavior per actual version.
- [Semgrep Rule Syntax](https://semgrep.dev/docs/writing-rules/rule-syntax) — designing structural rules and safely narrowing patterns.
- [CodeQL Documentation](https://codeql.github.com/docs/) — CodeQL databases, query evaluation, dataflow, and query packs.
- [CodeQL CLI Manual](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual) — database create/analyze, query tests, and performance flags.
- [CodeQL Data Flow Analysis](https://codeql.github.com/docs/writing-codeql-queries/about-data-flow-analysis/) — local/global flow, sources, sinks, and taint tracking.
- [CodeQL Query Testing](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/scan-from-the-command-line/test-custom-queries) — positive/negative fixture-based regression.
- [GitHub Code Scanning](https://docs.github.com/en/code-security/code-scanning) — branch/PR workflows and finding lifecycles.
- [SonarQube Server Documentation](https://docs.sonarsource.com/sonarqube-server/) — analysis scope, Quality Profiles, Quality Gates, and New Code.
- [SonarQube Server Analysis Parameters](https://docs.sonarsource.com/sonarqube-server/analyzing-source-code/analysis-parameters/) — scanner settings and exclusions by version.
- [GitHub Actions Cache Reference](https://docs.github.com/en/actions/reference/dependency-caching-reference) — cache keys, restore keys, and cache scope.
- [GitHub Actions Security Hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions) — trust boundaries, permissions, and untrusted PR code.
- [Docker Build Cache](https://docs.docker.com/build/cache/) — cache reuse, build layers, and cache invalidation.
- [Gradle Build Cache](https://docs.gradle.org/current/userguide/build_cache.html) — task output caching and up-to-date behavior.
- [OWASP DevSecOps Guideline](https://owasp.org/www-project-devsecops-guideline/) — organizing static/dynamic tests in delivery pipelines.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — DAST, authentication, API scanning, and runtime evidence.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — behavior verification and test categorization.
- [NIST Secure Software Development Framework](https://csrc.nist.gov/projects/ssdf) — detection, remediation, and verification controls in the SDLC.
