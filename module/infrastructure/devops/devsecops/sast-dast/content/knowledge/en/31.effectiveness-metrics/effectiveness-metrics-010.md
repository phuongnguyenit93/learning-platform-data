# Explicitly Stating Measurement Limits and Unverified Risk

A DevSecOps dashboard displays “**0 Critical vulnerabilities**,” “**100% checks completed**,” and “**Quality Gate: PASS**.” Those numbers might reflect a well-controlled security process—or they might be produced when CodeQL omits a Java module, Semgrep fails to load a rule set, ZAP only reaches the login page, or reviewers have not triaged a single alert. Without metadata covering **scope, denominators, test conditions, and evidence**, readers cannot tell those situations apart.

For example, suppose an application exposes 40 critical API operations, yet DAST only reaches 12 operations anonymously. Across those 12 tested operations, the scanner records zero alerts. The accurate statement is: **“no alerts observed for the checks executed across the 12 observed operations under the recorded conditions.”** Saying **“the application has 0 vulnerabilities”** has no foundation—especially when the remaining 28 operations handle payments, tenant authorization, and password changes.

This lesson, **“Explicitly Stating Measurement Limits and Unverified Risk,”** belongs to the **Effectiveness Metrics** chapter of the **DEVSECOPS_SAST_DAST** module. It connects directly to distinguishing **SAST** from **DAST**, verifying vulnerabilities with **Semgrep, CodeQL, and OWASP ZAP**, handling false positives, and using scan results honestly in **CI/CD**.

The goal is not to build a colorful dashboard or force every project onto one rigid KPI. Rather, the goal is to establish **end-to-end traceability from conclusion → metric → denominator → test → evidence → scope and unknowns**, so developers, AppSec, QA, service owners, and release approvers all understand what a report truly says.

**After this lesson, you will be able to:**

1. Distinguish **not detected, not tested, test failed/blocked, insufficient evidence, confirmed safe within narrow scope**, and **accepted risk**.
2. Write a **measurement contract** for any KPI specifying its question, target, denominator, collection method, exclusions, and interpretation rules.
3. Measure SAST coverage by **module/file/language/rule/query/source–sink**, rather than merely counting repositories with a scanner enabled.
4. Measure DAST coverage by **method + route template + actor + object + workflow state**, rather than raw URL counts.
5. Separate **scan health, detection signal, verified finding, and risk outcome**.
6. Compute review, triage, remediation, SLA, and false-positive metrics without invalid denominators.
7. Explain why **real-world precision and recall** cannot be inferred directly from unlabeled findings and unclear test coverage.
8. Maintain an **evidence gap register** to track unverified areas alongside owners, deadlines, and compensating tests.
9. Write reports that clearly state conclusion boundaries, uncertainty, freshness, accepted risks, and residual unknowns.
10. Design CI/CD quality gates that differentiate **PASS_WITHIN_SCOPE, BLOCK_SECURITY, REVIEW_REQUIRED, SCAN_INCOMPLETE, and EVIDENCE_GAP**.
11. Diagnose misleading patterns such as “0 alerts but broken,” “100% reviewed yet unfixed,” and “dashboard improved by changing detectors.”
12. Apply examples, case studies, workshops, and checklists to audit a SAST/DAST effectiveness report.

> **Safety Note:** This lesson uses exclusively **simulated** projects, endpoints, accounts, metrics, and findings. Never send active DAST payloads to unauthorized targets, and never issue state-changing requests or read real user data simply to satisfy a KPI. Security reports must minimize sensitive data exposure; raw HTTP captures, code flows containing secrets, session cookies, and test credentials must stay in properly access-controlled storage.

## 1. Measurement Results Are Not Safety Conclusions

A verification system produces multiple distinct categories of facts:

| Information Category | Example | What It Actually Proves |
|---|---|---|
| **Execution fact** | CodeQL job exited 0; ZAP passive queue drained | A technical step ran under the recorded parameters |
| **Coverage fact** | 18/20 required source modules were analyzed | How much of the intended surface was observed |
| **Detection fact** | 7 alerts across 4 rule IDs | Which signals the detector emitted over what it inspected |
| **Verification fact** | 2 confirmed, 3 false positives, 2 pending | What humans or test oracles actually verified |
| **Risk decision** | 1 confirmed critical fixed, 1 valid accepted risk | How the organization chose to handle identified risk |
| **Unknown statement** | 2 tenant-scoped mutations remain untested | Important areas currently lack evidence |

No stage automatically proves the next. **“Scanner exited cleanly” ≠ “sufficient coverage” ≠ “zero alerts” ≠ “zero vulnerabilities” ≠ “approved for release.”**

### Principle: Express Claims as Verifiable Statements

**Poor:** “Zero SQL injection.”

**Better:** “At commit X, CodeQL suite P analyzed Java modules A, B, and C with zero SQL injection alerts from that suite. Module D failed full extraction, leaving no CodeQL evidence for D.”

**Poor:** “100% DAST secure.”

**Better:** “Against staging digest Y, ZAP Baseline observed 24/30 inventory operations and completed passive rules over captured traffic; 6 operations requiring authenticated workflows were not exercised.”

**Poor:** “Every alert was reviewed, so no risk remains.”

**Better:** “100% of backlog issues have recorded triage decisions; two confirmed findings remain open and one exception is nearing expiration.”

## 2. Six Epistemic States: Do Not Collapse Everything into One Green Box

Before calculating KPIs, agree on **what the state of a test actually means**, **not only the state of a finding**.

| Illustrative Internal State | Exact Meaning | Valid Conclusion |
|---|---|---|
| `NOT_TESTED` | No check executed in this scope | **No evidence**; never label Safe |
| `TEST_BLOCKED` | Check intended, but blocked by missing access, fixtures, auth, or environment | Blocker present; no security conclusion |
| `SCAN_FAILED` | Tool/job errored; output invalid | Do not use empty output as evidence |
| `SCAN_INCOMPLETE` | Tool ran partially, missing required sources, routes, rules, or identities | Conclude only over what was truly observed |
| `INCONCLUSIVE` | Observations gathered, yet insufficient to distinguish competing hypotheses | Needs follow-up tests, source inspection, or context |
| `NO_FINDING_WITHIN_SCOPE` | Check completed cleanly over stated scope with no detector matches | **Not detected**, not proof of absence |
| `CONFIRMED_ISSUE` | Evidence shows invariant violation under test conditions | Track remediation or formal risk handling |
| `SAFE_FOR_TESTED_INVARIANT` | Tests and controls demonstrate the specific invariant held | Bounded to exact route, actor, state, artifact, and test |
| `ACCEPTED_RISK` | Real risk formally approved for a bounded time by authorized owner | Neither Safe nor Fixed |
| `FIXED_VERIFIED` | Code/config fixed and regression verified on updated artifact | Safe to close finding within tested scope |

These codes belong to an **illustrative lesson schema**, not mandatory built-in enums in Semgrep, CodeQL, or ZAP. Map them explicitly to your workflow while retaining native tool statuses.

### Flaws in Reporting “0”

```text
Case A: scanner returns 0 issues, all checks and verified routes ran cleanly
  → NO_FINDING_WITHIN_SCOPE

Case B: scanner returns 0 issues because browser launch failed
  → SCAN_FAILED

Case C: scanner returns 0 issues because authenticated requests all returned 401
  → SCAN_INCOMPLETE / AUTH_FAILURE

Case D: scanner returns 0 issues because SQLi query was disabled
  → RULE_COVERAGE_GAP

Case E: scan emits an XSS alert, source/DOM context not yet checked
  → DETECTED_UNVERIFIED, not auto-CONFIRMED

None of these cases independently proves the entire app has "zero vulnerabilities."
```

## 3. How Does Residual Risk Differ from Unmeasured Risk?

Two concepts are frequently conflated:

- **Residual risk:** risk that remains **after known threats and controls have been evaluated** within a defined threat model and scope.
- **Unmeasured / unknown risk:** surfaces or hypotheses that **have not been adequately observed, tested, or assessed**.

An **accepted residual risk** requires a formal, justified decision by an authorized risk owner; an **unmeasured** area belongs in a testing plan and must never silently be labeled “low risk.”

### Example

An application exposes `POST /api/orders/{id}/approve` strictly for support staff. Staging DAST lacks a support account, so **authorization on this endpoint goes untested**.

- Accurate statement: “The authorization invariant for this operation currently has no test evidence.”
- Invalid claim: “Since zero alerts fired, residual authorization risk is low.”
- Required action: provision synthetic support/tenant identities, test ALLOW/DENY/side effects; if constraints block testing, assign an owner and deadline.

**Absence of risk evidence ≠ evidence of absence of risk.**

### Accepted Risk Does Not Cover Unknowns

A waiver accepting that “`/public/catalog` intentionally uses an open CORS policy” does not waive “untested BOLA on `/api/orders`.” Every waiver must declare its exact **risk scope, affected asset, compensating controls, approver, expiration date, and re-evaluation triggers**.

## 4. Measurement Contract: Define the KPI Before Drawing Charts

A **measurement contract** specifies exactly what a number measures, where its denominator comes from, when it is valid, and what it cannot imply.

### Template

```yaml
# Illustrative internal schema; not a Semgrep/CodeQL/ZAP configuration.
metric_id: DAST_AUTHORIZED_OPERATION_COVERAGE
question: "How many required operations were verified with valid actor/state?"
asset_scope: orders-api
environment: isolated-staging
source_artifact: "approved-deployment-digest"
inventory_ref: "approved-required-operations-v2"
numerator_definition: "operations with authenticated valid test and evidence"
denominator_definition: "approved required operation x actor x state cases"
unit: percent
collection: "API test harness + ZAP traffic/health metadata"
validity_conditions:
  - same_deploy_digest
  - approved_scope
  - valid_test_sessions
  - fixtures_exist
  - no_critical_scan_errors
missing_data_policy: "UNKNOWN, never silently count as tested"
zero_denominator_policy: "N/A with explanation, not 100%"
refresh_cadence: per_release
owner: api-security-test-owner
evidence_retention: restricted
known_limitations:
  - "Only declared roles and workflows"
  - "Does not prove all business authorization invariants"
```

### Minimum Contract Elements

1. **Governance question:** which decision does this metric inform?
2. **Subject and snapshot:** service, commit, artifact, environment, timestamp.
3. **Owned denominator:** approved list of eligible modules, operations, rules, or findings.
4. **Numerator oracle:** exact criteria required to count as verified.
5. **Validity conditions:** healthy scanner, valid auth, no critical modules skipped, parseable evidence.
6. **Unknown / N/A policy:** never coerce empty results into 0 or 100%.
7. **Freshness:** when must measurements be re-run or invalidated?
8. **Confidence and limits:** detectors only catch modeled vulnerability classes.
9. **Evidence lineage:** links to restricted reports, logs, or test references.
10. **Owner and review trigger:** who updates the contract when tools, rules, or architecture change?

**A KPI without a measurement contract is usually just arbitrary counting.**

## 5. Denominators Matter More Than Percentages

Consider three teams all reporting “95% coverage”:

| Group | Numerator | Denominator | Problem |
|---|---|---|---|
| A | 95 files seen by scanner | 100 files in codebase | Says nothing about which rules ran or where security logic lives |
| B | 19 API routes visited | 20 URLs discovered by spider | Hides whether the real inventory has 40 routes |
| C | 19 high-priority test cases passed | 20 test cases approved by business owner | Meaningful for those invariants, yet does not prove app-wide safety |

In Group B, the denominator `20` was generated by **the scanner's own discovery**. If the spider missed 20 routes, the dashboard still boasts 95%, even though true inventory coverage is only 19/40.

### Baseline Coverage Formula

\[
C = \frac{N_{\text{verified}}}{N_{\text{required}}} \times 100\%
\]

Where:

- `N_required` comes from an approved inventory **independent of what the scanner happened to discover**.
- `N_verified` counts only items backed by qualifying test evidence.
- If `N_required = 0`, return **N/A or NO_APPLICABLE_SURFACE with rationale**, never 100%.
- Out-of-inventory items discovered during scans should be reported separately rather than distorting the planned denominator arbitrarily.
- Testing one item 100 times still counts as **one item** in this coverage metric.

### Weighted Scoring Is a Choice, Not Objective Truth

Assigning weights to critical routes is valid if weights and rationale are published. Never use a **97% weighted score** to hide that `POST /password/reset` went untested. A sounder pattern combines **overall thresholds with hard requirements**: every critical case must have evidence regardless of aggregate averages.

## 6. What Are We Measuring: Execution, Coverage, Discovery, or Security Outcomes?

Four distinct KPI families answer four different questions:

| KPI Category | Example | What It Cannot Answer |
|---|---|---|
| **Operational health** | 99% scheduled jobs completed cleanly | Were all vulnerabilities detected? |
| **Coverage** | 30/32 required route-role cases executed | Are those 30 cases actually secure? |
| **Detection/review** | 80% alerts triaged with evidence | Do undetected vulnerabilities still exist? |
| **Security outcome** | 3 confirmed High issues verified fixed | Have unmeasured risks been addressed? |
| **Evidence governance** | 100% waivers have approver and expiry | Does a waiver mean the product is safe? |

### One Dashboard Can Simultaneously Show

```text
Scan jobs healthy:            100% (10/10)
Required SAST modules covered:  90% (9/10)
DAST route-role-state coverage: 75% (30/40)
Reported alerts reviewed:      80% (8/10)
Confirmed high findings open:   2
Risks with no evidence:         6 critical checks
Release decision:              REVIEW_REQUIRED / INCOMPLETE

No contradiction exists: each metric measures a different dimension.
```

Some KPIs can look completely healthy while the overall release decision still reads **insufficient evidence**.

## 7. Evidence Lineage: Every Number Must Trace Back to a Test

Avoid dashboards claiming “verified” when nobody knows where verification occurred.

```mermaid
flowchart TD
    A["Source commit + deployment artifact"] --> B["Approved inventory / threat model"]
    B --> C["Scanner + rule/plan versions"]
    C --> D["Execution health + coverage evidence"]
    D --> E["Raw restricted results"]
    E --> F["Triage, tests and reviewer decisions"]
    F --> G["Canonical finding + gap register"]
    G --> H["Metric contract / aggregation"]
    H --> I["Dashboard + CI/CD decision"]
    I --> J["Owner, action and expiry"]
```

### Practical Traceability Keys

- `service_id`, `repo/ref`, and `commit_sha` or image digest.
- `tool_version`, `ruleset/query_pack_version`, `scan_config_ref`.
- `run_id`, start/end timestamps, source/target environment.
- `inventory_ref`, required cases, and observed cases.
- `health_status`: parser, extraction, auth, crawler, passive queue, report.
- `finding_id` or `gap_id`, reviewer, decision, and evidence refs.
- `exception_id` and expiration if applicable.
- `publication_classification` to prevent exposing raw requests/responses.

**Never use raw URLs containing tokens, cookies, or sensitive code snippets as metric keys.** Normalize route templates, use internal IDs, and keep details inside restricted storage.

## 8. SAST Coverage: Three Independent Layers to Measure

Even for **Semgrep and CodeQL**, “100% of files scanned” does not tell the full story.

### Layer 1 — Source Coverage

- Which repositories, modules, and services are in scope?
- Does the detector support every language and framework used?
- Which files were included or excluded? Do exclusions have documented owners and reasons?
- How are generated source, test code, and libraries handled?
- Did parser errors, missing build artifacts, or size/time limits skip files?
- Were shared authorization or serialization wrappers omitted?

### Layer 2 — Detector Coverage

- Which rules and query suites were enabled?
- Do key CWEs and threat scenarios have corresponding rules?
- Are false negatives occurring because custom sources, sinks, or sanitizers lack models?
- Does a rule perform only syntactic matching, or true taint tracking?
- Did queries complete cleanly or time out?
- Did severity or precision shift after a rule/tool update?

### Layer 3 — Finding Verification

- Does the alert match the target code snapshot?
- Is the input attacker-controlled or trusted configuration?
- Is the sink actually reachable without effective sanitization or authorization?
- Do tests or code review verify the finding?
- Is a closed finding verified fixed, or merely suppressed?
- Are multiple rules/tools emitting duplicates for one root cause?

**File analyzed does not equal security invariant verified.** SAST excels at catching modeled code patterns, not replacing business-logic tests or runtime path verification.

### Example

An application has 6 modules. Semgrep inspects all 6, yet its active ruleset only contains JavaScript patterns while 4 modules are written in Java. `modules_seen = 6/6` still reports 100%, so **mandatory rule/language coverage** and **rule execution health** metrics are needed to expose the blind spot.

## 9. Semgrep: Interpreting “0 Results” Alongside Source and Rule Inventories

Zero Semgrep findings can happen because:

- Source code genuinely contains no matches for the executed rules.
- Rules failed to load or the config path was wrong.
- `.semgrepignore`, path exclusions, or file-size limits skipped critical targets.
- The parser lacked support for specific syntax or file extensions.
- Taint rules lacked models for internal wrapper utilities.
- A diff-aware PR scan inspected only changed lines and skipped the baseline.
- A newer ruleset removed older rules or renamed IDs/scopes.
- Findings were suppressed or ignored under policy settings.

### Measurement Records to Retain

| Field | Example | Underlying Question |
|---|---|---|
| `target_inventory` | 20 expected source roots | Were all required modules included? |
| `selected_targets` | 19 | Where is the missing module? |
| `ruleset_ref` | pinned local rules commit | Did the intended rule revision run? |
| `rules_executed` | approved list | Were SQLi and unsafe-logging rules enabled? |
| `parse_errors` | 0 or exact count | Did parsing finish cleanly? |
| `skipped_targets` | file + reason | Why were files skipped? |
| `alerts` | normalized count | Never equate raw alerts with confirmed TP |
| `report_schema` | exact version | Did our adapter parse everything safely? |

### Illustrative Authorized Lab Command

```bash
# Repository, ruleset, and directories below are illustrative only.
semgrep --version
semgrep scan --config rules/security \
  --json --output restricted-semgrep.json \
  services/orders/src web/src
```

Simply invoking the command is insufficient evidence. Inspect **scanned targets, parse errors, skipped files, and executed rule inventories** in the output and CI logs. If the output fails to parse, record `SCAN_FAILED` or `REPORT_UNVERIFIED`—never zero findings.

## 10. CodeQL: Databases, Build Modes, and Query Suites Introduce Limits

**CodeQL** builds an analysis database from source or build telemetry before executing query suites. Consequently, a pipeline job can exit 0 while missing generated code, unsupported framework features, or modules that failed compilation.

### Factors to Track in Metrics

1. **Languages supported/enabled:** e.g., `java-kotlin` and `javascript-typescript`; never assume CodeQL covers every language in a polyglot repo.
2. **Build mode:** `none`, `autobuild`, or `manual` where supported; extracted source coverage varies significantly across modes.
3. **Module/classpath coverage:** in Java/Spring projects, verify critical modules and dependencies are extracted.
4. **Generated source handling:** build modes and configs can skip generated files.
5. **Query suite:** `default` vs. `security-extended` and others produce different finding sets.
6. **Custom dataflow models:** are internal wrappers modeled as sources, sinks, or sanitizers?
7. **Query execution:** did any queries time out, fail to load, or go missing?
8. **SARIF schema:** do codeflows and result fingerprints parse accurately after upgrades?
9. **Fixed baseline:** changing query packs on the same commit can introduce **new-by-detector** findings.

### A Common Mistake

```text
CodeQL run: exit 0
Generated Java sources: not included in selected build mode
Sensitive DTO/security wrapper: generated
Result: 0 alerts on path through wrapper

Valid conclusion:
  "No alerts observed within the extracted code model."

Invalid conclusion:
  "The wrapper is definitely secure because CodeQL reported nothing."
```

Consult official CodeQL docs on **build modes** and **query suites** for your installed version. The measurement objective is not forcing every project into manual builds, but **documenting the limits of the chosen mode** and adding compensating tests for uncovered code.

## 11. Detector Coverage Is Not Threat Coverage

One SQL injection rule does not prove “all SQLi was tested”; a large CodeQL query pack does not prove every threat scenario in a CWE category is covered.

### Threat-to-Control Mapping Model

| Threat Scenario | SAST Signal | DAST/Runtime Evidence | What Must Be Checked Separately |
|---|---|---|---|
| SQL injection from API input | Semgrep taint/raw SQL rule, CodeQL source-to-sink | Request/response fixture on staging | Parameter binding, dataflow models, reachability |
| Cross-tenant BOLA | Custom authZ patterns, manual code review | User-A/B ALLOW/DENY on same object fixture | Ownership/business invariant |
| Reflected/DOM XSS | Unsafe HTML/DOM sink rules | Browser DOM marker in exact context | Encoding, sanitizer, source |
| Weak reset token | Crypto random/token lifecycle code | API behavior, TTL/one-time tests | Entropy, token storage, rate limits |
| Sensitive logging | Semgrep/CodeQL logger sources | Synthetic canary in restricted logs | Log pipeline access/retention |
| TLS trust bypass | Code/config patterns | Staging client rejects invalid cert | Runtime profile/certificate store |
| SSRF | URL input to HTTP client dataflow | Approved canary/egress test | Redirect/DNS/IP policy |
| Security headers | Reverse proxy/config checks | ZAP passive HTTP observations | Response class/browser context |

**Threat coverage is satisfied only when a valid test exists for each invariant**, not merely when a tool name appears in a table row. Tools may emit different alert types or lack detectors in your ruleset/version; mark `NOT_COVERED_BY_TOOL` wherever applicable.

## 12. DAST Coverage: URL Counts Are Not API Operation Counts

ZAP observes only the HTTP requests and responses it touches. Modern REST, SPA, and GraphQL apps expose an attack surface far larger than a spider's discovered URL list.

### Separating Coverage Dimensions

| Dimension | Why It Matters |
|---|---|
| **Host/origin** | Stay within authorized targets; do not follow third-party redirects |
| **Method + route template** | `GET /orders/{id}` behaves differently from `PATCH /orders/{id}` |
| **Actor/role** | Anonymous differs from buyer, support, and admin |
| **Tenant/object ownership** | Own-object access differs from cross-tenant object access |
| **Workflow state** | Draft, submitted, and approved states alter authorization rules |
| **Input parameter/context** | Query strings, JSON, headers, files, and GraphQL variables hit different sinks |
| **Browser state** | Modals, error toasts, and lazy routes only appear after interaction |
| **Security invariant** | AuthZ, CORS, CSRF, HTML output, and caching pose separate questions |
| **Execution mode** | Passive scanning differs from active scanning and API business tests |

### Meaningful Denominator Example

```text
GET /api/orders/{id}
  buyer-A + own order + draft        → ALLOW expected
  buyer-A + own order + submitted    → ALLOW expected
  buyer-B + order owned by A         → DENY expected
  support-S + order in tenant T1     → policy-specific ALLOW/DENY

One route template spans at least 4 distinct test cases.
Counting "route seen" = 1 does not prove those 4 cases were tested.
```

### Why Even Inventory-Based Coverage Has Limits

An approved inventory might **omit hidden routes, newly deployed endpoints, or GraphQL fields**. Track **inventory-based required coverage** separately from **discovery gap investigations**. If DAST uncovers unlisted routes, do not expand active scanning automatically; notify the owner to update the inventory and authorization scope first.

## 13. ZAP Baseline/Passive vs. Full/Active Evidence Value

According to ZAP documentation, **Baseline Scan** runs time-boxed spidering followed by passive scanning. Passive rules inspect observed traffic only; they are **not equivalent** to active vulnerability probing. **Full/API scanning** can include active testing capable of triggering mutating requests, requiring explicit approval and safe staging isolation.

### Accurate Interpretation

| Mode | What It Helps Measure | What It Cannot Prove Alone |
|---|---|---|
| ZAP Baseline/Passive | HTTP headers, cookies, certain info disclosures and reflections on observed traffic | Absence of SQLi/BOLA/XSS across routes |
| Traditional Spider | Discoverable HTML links, forms, and URLs | All SPA/JS paths and authenticated states |
| AJAX/Client Spider | Certain browser-driven navigation flows | Complete workflows or safe state mutations |
| OpenAPI import | API operation/spec coverage per setup | Auth roles/objects, valid fixtures, implementation parity |
| Authorized Active Scan | Specific active-check behaviors on tested inputs | Business invariants or out-of-scope flaws |
| API regression tests | ALLOW/DENY and state transitions with explicit oracles | All vulnerability classes scanners probe |

### Safety Constraint to Document Clearly

Even though Baseline avoids active attack rules in standard packaged profiles, **the spider still sends real HTTP requests**. On apps with side-effecting GETs or logout/delete links, even discovery requires impact review, network controls, and strict scoping. **Never convert a measurement program into destructive probing just to raise coverage percentages.**

## 14. DAST Scan Health: Waiting for the Queue Does Not Prove Sufficient Testing

A run can finish passive queue processing with zero errors while having seen only the login page or 1% of target routes.

### Required Controls

- Target deployment digest and environment match the intended release.
- Scope/context include and exclude rules match authorized hosts and paths.
- User sessions and authentication remain valid throughout execution.
- Positive ALLOW baseline tests succeed on protected routes.
- Required API operations, roles, and states receive valid requests.
- Crawler did not merely loop over login, error, `404`, `429`, or `503` responses.
- Passive scan finished draining required messages (or timeouts are explicitly reported).
- Active scans (if enabled) were authorized, completed, and stayed within request budgets.
- Zero unauthorized outbound requests or external redirects occurred.
- Report artifacts parse cleanly, without job failures masked by `continue-on-error`.
- Provenance covers ZAP image, add-ons, browser/driver, and scan policy.
- Raw HTTP evidence stays out of public build artifacts.

### Scan Health Decision Matrix

| Observation | Scan Assessment |
|---|---|
| `passiveScan-wait` complete | Passive queue processing finished for captured traffic |
| API tests return all 401s | `AUTH_FAILURE`; protected coverage failed |
| Browser failed to launch | `SCAN_FAILED` or `DISCOVERY_GAP` |
| Missing ZAP rule pack | `DETECTOR_COVERAGE_GAP` |
| API spec mismatches deployed version | `TARGET_CONTRACT_MISMATCH` |
| 3 critical operations unreached | `CRITICAL_COVERAGE_GAP` |
| Report JSON failed to parse | `REPORT_UNVERIFIED` |
| Request sent outside scope | `SCOPE_VIOLATION`; halt and investigate |
| Zero alerts and all health/coverage passed | `NO_FINDING_WITHIN_SCOPE`—not absolute safety |

A scanner status of `COMPLETE` often signals only **technical completion**, not **test plan fulfilled**.

## 15. Positive, Negative, and Failure Controls: Anchoring Measurement Validity

To verify a detector actually measures what you expect, maintain three **fixture** sets with known outcomes.

### Positive Fixture

An intentional lab path containing modeled unsafe SQL concatenation for Semgrep/CodeQL must emit a finding under the matching rule. For DAST, an intentionally missing response header fixture must trigger the passive rule **once that exact URL is observed**.

### Negative Fixture

A Java query binding parameters via `PreparedStatement` should **not** be confirmed as raw SQL injection by that profile's rule when source and sink match equivalent controls.

### Failure Fixture

Simulate omitting a required Java module from CodeQL extraction, or running authenticated DAST tests with expired tokens yielding `401`. The pipeline must flag **incomplete/fail**, never 0 issues.

### Control Matrix

| Fixture | Expected Detection | Expected Gate |
|---|---|---|
| `POS-SQL-01` unsafe concatenation | Matching rule triggers | Detector health PASS if hit |
| `NEG-SQL-01` prepared binding | No confirmed SQLi per oracle | Precision check PASS |
| `POS-DOM-01` raw HTML in text-only sink | Unsafe behavior flagged by controlled test | Route to finding triage |
| `NEG-DOM-01` escaped text | DOM marker creates no active element | Context check PASS |
| `FAIL-SOURCE-01` required module skipped | Incomplete scan inventory | `SCAN_INCOMPLETE` |
| `FAIL-AUTH-01` expired user token | All-401 responses | `AUTH_FAILURE` |
| `FAIL-REPORT-01` unknown schema | Parser rejects output | `REPORT_UNVERIFIED` |

These fixtures are design patterns, **not previously executed test results**. Never inject harmful payloads into live production systems just to satisfy a positive control.

## 16. Confusion Matrix: Detector Signals vs. Verified Ground Truth

Detector evaluation distinguishes four classic outcomes. The hardest requirement is establishing independent, trustworthy **ground truth labels**.

| | Vulnerability Actually Present in Labeled Fixture | Vulnerability Absent in Fixture |
|---|---|---|
| **Detector flags positive** | True positive (TP) | False positive (FP) |
| **Detector stays silent** | False negative (FN) | True negative (TN) |

**TP/FP/FN/TN apply to a specific problem and labeled sample.** In production repositories, silent paths are usually **unverified rather than proven TN**. Discovering FN and TN requires independent testing or labeled benchmark suites.

### Labeled Lab Corpus Example

Consider a fixed test corpus of 40 fixture cases independently labeled by reviewers:

| Category | Count |
|---|---:|
| TP | 14 |
| FP | 4 |
| FN | 6 |
| TN | 16 |
| **Total** | **40** |

Because fixture ground truth is known, we can compute:

\[
\text{Precision}=\frac{TP}{TP+FP}=\frac{14}{18}\approx77.8\%
\]

\[
\text{Recall}=\frac{TP}{TP+FN}=\frac{14}{20}=70\%
\]

\[
\text{False Positive Rate}=\frac{FP}{FP+TN}=\frac{4}{20}=20\%
\]

\[
\text{Specificity}=\frac{TN}{TN+FP}=\frac{16}{20}=80\%
\]

These numbers describe only this **hypothetical test corpus**; they do not claim Semgrep, CodeQL, or ZAP achieve these exact rates on real production code.

### Zero-Denominator Rules

- If `TP + FP = 0`, precision is **undefined** (`N/A`), never 100%.
- If `TP + FN = 0`, recall is **undefined**, never 100%.
- If `FP + TN = 0`, false positive rate is **undefined**.
- If fixture labels are flawed, every metric fails despite correct arithmetic.

## 17. “False Positive Rate” Is the Most Misused Phrase

In informal reporting, people often state:

> “20% of the alerts we reviewed were false positives.”

That percentage actually measures:

\[
\text{False Discovery Proportion on reviewed alerts}
=\frac{FP}{TP+FP}
\]

This is **different** from the statistical false positive rate (FPR):

\[
FPR=\frac{FP}{FP+TN}
\]

**Why the difference?** Both share FP in the numerator, yet the first denominator is **alerts emitted by the detector** (within reviewed items), while the second denominator is **every truly negative case** across a labeled dataset.

### Worked Example

Suppose 20 alerts were reviewed: 14 TP, 4 FP, 2 inconclusive.

- Accurately report: **14 TP, 4 FP, 2 INCONCLUSIVE out of 20 alerts**.
- Among the **18 alerts classified as TP/FP**, the observed FP share is `4/18 ≈ 22.2%`.
- Never call `4/18` “the app-wide FPR” because TN is unknown.
- Never coerce the 2 inconclusive alerts into FP or TP to tidy up a dashboard.
- If those 18 alerts were sampled prioritizing High/Internet-facing findings, that sample is **not representative** of all alerts.

### Recommended Metric Contract Names

Use unambiguous metric names:

- `verified_alert_false_discovery_share`.
- `alert_review_pending_share`.
- `false_positive_rate_on_labeled_fixture_set`.
- `manual_review_disagreement_rate`.

Never reuse one vague `FP Rate` label across conflicting formulas in the same report.

## 18. Why Production Alert Counts Cannot Measure Recall

**Recall** requires knowing both **TP and FN**. Scanners only report **detected positives**; they cannot enumerate the vulnerabilities they **failed to see**.

### Three Supplementary Evidence Sources

1. **Positive/negative fixture corpus:** effective for catching rule/model regressions on known CWEs and test cases.
2. **Independent manual review / targeted testing:** evaluate a planned sample of code/routes specifically to hunt missed flaws.
3. **Cross-tool/incident comparison:** catalog flaws caught by CodeQL, Semgrep, ZAP, pentests, or incidents that another tool missed.

Even then, limits apply:

- Fixture sets rarely match the diversity of real applications and threats.
- Manual reviews can miss bugs and do not constitute absolute ground truth.
- Two tools may share the exact same blind spot in custom models or auth/coverage gaps.
- Incident history is biased toward flaws that happened to be exploited or discovered.
- Coverage shifts continuously with **ruleset/version, source code, app artifact, and environment**.

Therefore, without a properly labeled dataset and sound sampling design, **never claim an app-wide recall metric like 99.8%**. You may report “17/20 recall on defined fixture suite X” alongside its explicit limitations.

### Avoid Capture-Recapture Estimates from Two Scanners

If Semgrep flags 10 findings and CodeQL flags 8 with 4 overlapping, you cannot apply simple capture-recapture algebra to estimate total hidden bugs. Scanners are **not statistically independent** and differ in scope, CWE focus, and models; estimating hidden counts from tool overlap relies on strong assumptions rarely satisfied in real pipelines.

## 19. Sampling Alerts for Review: Always Disclose Selection Bias

Teams often triage High alerts first. Consequently, the **false-positive share inside High alerts** does not represent all severities.

### Sampling Approaches

| Method | Best For | Limitation |
|---|---|---|
| Full review of Critical/High | Immediate risk decisions | Unrepresentative of Low/Info |
| Stratified random sample per severity/rule | Estimating precision across strata | Requires formal sampling logs and adequate size |
| Risk-based review | Prioritizing high exposure/assets | Not an unbiased sample |
| Recent PR sample | Evaluating new-code workflows | Misses legacy backlog |
| Regression fixture suite | Tracking detector drift | Represents fixtures only |
| Incident-driven sample | Finding high-impact root causes | Strongly biased selection |

### An Accurate Summary Statement

> “Across 30 High alerts from two detectors on three exposure-selected services, 21 were confirmed, 5 were FP, and 4 remain pending. This sample is not representative of the entire program and cannot be used to estimate recall.”

Statements like this are far more valuable than claiming “70% company-wide precision” from a non-random sample.

### Small Samples Require Uncertainty Warnings

If 5 out of 5 checked alerts are true positives, **100% observed precision** does not mean true precision is 100%. When reporting estimates, use confidence intervals appropriate to your sampling design and document assumptions. Crucially, if the sample is biased or unrepresentative, **computing a confidence interval never removes selection bias**.

## 20. Evidence Levels: Strength of Proof, Not Decorative Badges

A review schema may classify **evidence strength**, while never letting a higher level excuse testing the wrong security invariant.

| Illustrative Level | Contents | Valid Conclusion |
|---|---|---|
| **E0 – None** | No test or source evidence | Unknown |
| **E1 – Signal** | Raw Semgrep/CodeQL/ZAP alert, untriaged | Detected-unverified |
| **E2 – Context** | Source/sink, route, actor, data class, rules, and scan health checked | Ready for prioritized triage |
| **E3 – Verified behavior** | Positive/negative/failure controls or sufficient source proof in scope | Confirmed / FP / safe-for-invariant |
| **E4 – Fix verification** | Patch + regression test on updated artifact + healthy scan | Fixed verified |
| **E5 – Monitoring/independent assurance** | Periodic re-evaluation or secondary surface checks | Higher assurance, still non-absolute |

**E4 is not universally “stronger” than E3 across every question.** E4 proves **remediation**; E3 suffices to establish an FP or an existing risk. What matters is that evidence **supports the exact claim on the exact version and timestamp**.

### Common Examples of Weak Evidence

- “CI is green,” with no scan manifest.
- “0 alerts,” with mandatory rules disabled.
- “HTTP 403,” caused by an expired session rather than authorization logic.
- “Fixed,” while staging still runs an older image.
- “CodeQL found nothing,” while a module failed database extraction.
- “Protected by WAF,” without verifying whether backend routes bypass it.
- “Marked Safe” in a tool UI with zero rationale or control checks.
- “Accepted risk,” missing approver, expiration, or exact scope.

### Using Levels in Workflows

Policies might require E2 before prioritization, E3 before confirming an issue or FP, and E4 before closing as Fixed. Set these thresholds inside your **risk policy**, rather than treating E0–E5 as a universal industry standard.

## 21. Maintain an Evidence Gap Register Separate from the Vulnerability Backlog

A confirmed vulnerability and an unexecuted test are **two distinct types of work**.

The **vulnerability backlog** tracks known defects: root cause, impact, fix, owner, and due date.

The **evidence gap register** tracks unanswered questions: untested endpoints, missing test accounts, unmodeled frameworks, failed scans, unverified reports, or stale evidence.

### Sample Gap Record

```yaml
# Completely synthetic data; fields defined by the organization.
gap_id: GAP-ORDERS-042
service: orders-api
artifact_ref: "staging-image-approved-digest"
security_invariant: "Buyer B cannot read Buyer A order"
scope:
  operation: "GET /api/orders/{id}"
  actor: buyer-B
  object_class: order-owned-by-A
  workflow_state: submitted
gap_type: AUTHZ_TEST_NOT_EXECUTED
reason: "Buyer-B test identity expired during scan"
known_observations:
  - "ZAP saw HTTP 401 on the protected operation"
  - "Buyer-A own-object ALLOW control passed"
unknowns:
  - "Whether server-side object authorization denies buyer-B"
priority_basis:
  exposure: authenticated-internet
  data_class: customer-order
  business_criticality: high
assigned_owner: api-security-qa
target_date: "YYYY-MM-DD"
planned_evidence:
  - "Re-seed buyer-A and buyer-B synthetic identities"
  - "Verify both own-object ALLOW controls"
  - "Verify cross-owner DENY and no side effects"
status: OPEN
evidence_ref: restricted
```

**Never record `risk = LOW` simply because no exploit proof exists yet.** You can assign a high **gap-closure priority** based on exposure and asset criticality while keeping vulnerability severity unknown.

### Gap Types to Track

| Gap Type | Example | Action |
|---|---|---|
| `SOURCE_NOT_ANALYZED` | Java module skipped during DB extraction | Fix CodeQL build/coverage |
| `RULE_NOT_EXECUTED` | SQLi rule disabled | Review rule/profile and retest |
| `ROUTE_NOT_REACHED` | API operation absent from ZAP traffic | Import spec or add guided journey |
| `AUTH_FAILURE` | All-401 or login loop | Repair session fixtures |
| `INVARIANT_NOT_TESTED` | Cross-owner BOLA lacks a test oracle | Build API ALLOW/DENY tests |
| `FINDING_UNVERIFIED` | High alert still awaiting triage | Assign reviewer/evidence gathering |
| `EVIDENCE_STALE` | Scan ran against an old artifact | Rerun on the current release |
| `REPORT_INTEGRITY` | SARIF schema adapter failed | Fix parser and reprocess |
| `RISK_APPROVAL_MISSING` | Waiver lacks authorized approver | Escalate per policy |
| `UNSUPPORTED_SURFACE` | GraphQL resolver lacks test harness | Run manual/protocol-specific test |

### When Should a Gap Close?

Close a gap only when **direct evidence** answers the underlying question, or when the business owner formally updates scope with documented approval and rationale. An item **disappearing from a dashboard** after excluding a route is never valid closure.

## 22. Prioritize Unknowns Without Fabricating CVSS Scores

Do not assign an exact CVSS score to an **unverified** flaw simply because a test never ran. Yet you still must prioritize which gaps to close first.

### Illustrative Gap Priority Matrix

| Exposure | Asset | Surface Lacking Evidence | Verification Priority |
|---|---|---|---|
| Public Internet | Authentication/reset token | Token lifecycle untested | Very high |
| Public Internet | Multi-tenant order data | Cross-owner BOLA untested | Very high |
| Authenticated internal | Export reports | Download authorization untested | High depending on data |
| Private dev-only | Demo banner | UI PRNG unreviewed | Lower, still owned |
| Legacy critical service | CodeQL extractor skipped module | Blind spot in codebase | High |
| Public static assets | Cache headers unreviewed | Context-dependent | Context-based |

**“Very high” here denotes verification priority**, not confirmed vulnerability severity. Keep those two concepts visibly separate in UIs and trackers.

### Factors in a Qualitative Prioritization Heuristic

Consider:

- Internet reachability and authentication prerequisites.
- Data classification and blast radius.
- Business criticality and role/tenant boundaries.
- How often the check has failed or regressed.
- How long the gap has stayed open and upcoming release dates.
- Whether verified compensating controls exist.
- Ease of closing the gap with a fast, safe test.
- Related incidents or anomalous signals.

If creating an internal priority score, document its **weights, owner, version, and limitations**; never present it as calibrated exploit probability.

## 23. Time-to-Triage, Time-to-Fix, and Time-to-Verify: Three Distinct Clocks

Common latency metrics:

- **TTT – Time to Triage:** from finding creation until a supported review decision is recorded.
- **TTF – Time to Fix:** from confirmation/assignment until a patch is merged or deployed (specify exact contract).
- **TTV – Time to Verify:** from patch/deploy availability until fix verification completes on the matching artifact.
- **Time to Remediate/Resolve:** start and end milestones must be named explicitly to avoid ambiguity.
- **Age of Open Findings:** elapsed time from observation to snapshot `as_of`, distinct from closed-issue fix duration.

### Example Timeline

```text
Day 01  Issue detected by scanner
Day 03  Reviewer confirms finding
Day 06  Developer merges patch
Day 08  Deployed to staging
Day 10  QA verifies fix on staging
Day 12  Production rollout completed

TTT (01→03)                  = 2 days
Time confirmed→patch (03→06) = 3 days
TTV (08→10)                  = 2 days
Production completion        = Day 12
```

This timeline is illustrative. Organizations must define timezones, calendar vs. business days, holidays, reopened clocks, and partial remediations.

### Avoiding Reporting Bias

Measuring **only closed issues** omits severe bugs left open for months (right censoring). If 9 trivial issues close in a day while 1 Critical bug sits open for 180 days, closed-issue median TTF looks terrific while concealing severe risk.

Always publish together: **median/p90 on the closed cohort**, **age distribution of open issues**, SLA breach counts, and unknown/gap counts. Never mix old and new cohorts silently.

## 24. SLA Compliance and Aging: Denominators Must Include Overdue Items

### Metric Example

\[
\text{Open items past SLA ratio} =
\frac{\text{open items with due date passed}}
{\text{all open items subject to SLA}}
\]

Establish clear policy rules for recently closed and reopened items when classifying `SLA met` vs. `SLA breached`:

- Does the clock start at detection or confirmation?
- Are deadlines measured in business days or calendar days?
- Does an approved `Accepted Risk` pause the SLA clock?
- Does reopening an issue resume the previous timer?
- Is “Critical” determined by raw tool severity, verified risk, or business impact?
- Are false positives excluded from remediation SLAs while tracked in triage backlog metrics?
- Do evidence gaps carry their own closure SLAs?

### Pitfalls to Avoid

- Counting only confirmed items while ignoring high-priority `NEEDS_VERIFICATION` alerts.
- Auto-labeling items `Accepted Risk` without an approver to freeze SLA timers.
- Extending SLAs on unknown critical surfaces simply to turn dashboards green.
- Hiding overdue open criticals behind “MTTR of fixed issues.”
- Omitting expiration dates on accepted risks.
- Treating raw Semgrep/CodeQL/ZAP severity as final SLA priority without verifying impact.

**Maintain two distinct deadline tracks**: deadlines for fixing confirmed risks and deadlines for **gathering missing evidence on critical unknowns**.

## 25. Review Completion Is Not Remediation Rate

Suppose 10 issues exist in scope:

| Review State | Count |
|---|---:|
| Confirmed, fixed verified | 2 |
| Confirmed, still open | 2 |
| False positive with evidence | 3 |
| Accepted risk (bounded) | 1 |
| Needs verification | 2 |
| **Total** | **10** |

Valid metrics from this table:

- **Triage completion:** `8/10 = 80%`, treating the first four rows as reviewed decisions and the 2 pending items as unreviewed.
- **Confirmed issues count:** 4 (2 fixed + 2 open), keeping `accepted risk` distinct unless your policy explicitly folds it into confirmed items.
- **Fixed verified among confirmed:** `2/4 = 50%` under that non-overlapping definition.
- **Remaining unresolved risk:** at least 2 confirmed open + 1 accepted risk; check finding types and overlaps to avoid double-counting.
- **Unverified:** 2 pending; never treat as “0 risk.”

### What If Accepted Risk Is Also a Confirmed Issue?

When `accepted risk` is a treatment outcome for a confirmed finding, track two orthogonal dimensions:

```text
Verification:  CONFIRMED | FALSE_POSITIVE | UNVERIFIED
Treatment:     OPEN | FIXED_VERIFIED | ACCEPTED_RISK | MITIGATED
```

Then the confirmed denominator explicitly includes accepted risks. **Never build summary tables that double-count** items holding both verification and treatment labels.

### Recommended Chart Set

- Review coverage (decided / eligible issues).
- Remediation status across confirmed findings.
- Open risks by severity, owner, and age.
- Evidence gaps by criticality.
- Expiring waivers.
- Scan integrity, coverage, and freshness.

Presenting these together prevents the false reassurance of a lone “All Reviewed” badge.

## 26. Baseline, New Code, and Detector Drift

Programs often enforce **zero new vulnerabilities in PRs** while managing legacy debt separately. That is operationally pragmatic **as long as legacy debt and unknowns are not erased**.

### Sources of Finding Changes

| Delta Type | Meaning |
|---|---|
| `NEW_BY_CODE` | Code changed and may have introduced a new flaw |
| `NEW_BY_DETECTOR` | New rule or query engine surfaced a pre-existing bug |
| `NEW_BY_COVERAGE` | Scanner reached a module or route previously missed |
| `CHANGED_CLASSIFICATION` | Rule ID, severity, or confidence changed |
| `NOT_REOBSERVED` | Prior alert disappeared in the latest run; root cause unconfirmed |
| `FIXED_VERIFIED` | Root cause patched and regression verified |

### Example

Semgrep ruleset R0 lacked a rule for internal logger sinks. Ruleset R1 adds that model and flags 3 sensitive-token logging paths on an unchanged commit.

- Do not blame “PR X” for introducing those 3 issues.
- Yet **do not** ignore them just because they are legacy code.
- Triage the rule/model and prioritize remediation by actual exposure.
- Tag them **`NEW_BY_DETECTOR`** alongside scan provenance.
- Annotate trend charts so readers do not compare before/after as if detector coverage stayed constant.

### When Metrics Appear to “Improve”

Disabling a noisy rule group or switching CodeQL from `security-extended` to `default` reduces alert counts. While that may cut noise, it also **shrinks detector scope**. Publish release notes and impact analyses rather than celebrating “40% less security risk” from raw alert deltas.

## 27. Comparing SAST and DAST: Never Sum Coverage Percentages

A report might claim:

```text
SAST coverage: 90%
DAST coverage: 80%
Total security coverage: 170%
```

This arithmetic is **meaningless** because the two denominators measure completely different spaces:

- SAST file/module/rule coverage measures **source code and static detector logic**.
- DAST route/actor/state coverage measures **running application behavior and HTTP requests**.
- They verify **different security invariants**.
- Both can probe the same CWE, yet their checks are rarely independent.
- A static code path may be unreachable at runtime, while a runtime flaw may sit inside a gateway or third-party library outside SAST scope.

### How to Report Both Together

Use a **threat/invariant matrix**:

| Security Invariant | SAST Evidence | DAST Evidence | Conclusion |
|---|---|---|---|
| Query values are parameter-bound | CodeQL/Semgrep + source review | Synthetic API test | Verified in tested path |
| Buyer B cannot read Buyer A's order | Partial code review | No Buyer-B fixture yet | **Evidence gap** |
| Browser avoids parsing plain text as HTML | Semgrep DOM sink rule | Browser marker test | Verified in tested UI state |
| TLS client validates hostname | Source/config review | No negative cert test yet | Partial evidence |
| Sensitive tokens excluded from logs | Logger dataflow checked | Synthetic canary log test | Verified in lab profile |
| CSRF protection on mutations | Framework config review | No cookie/session test yet | **Evidence gap** |

Even a “Verified” row means the invariant held **within the exact tested scope**, not against every possible exploit variant in that CWE.

## 28. Communicating Unknowns Honestly to Stakeholders

Decision-makers need concise summaries, yet over-summarization often erases critical uncertainty.

### Essential Summary Elements

1. **What was tested:** commit/deploy, services, roles, APIs, rulesets, and tools.
2. **What was observed:** alerts, confirmed findings, regressions, verified fixes.
3. **Where measurement is credible:** areas meeting coverage and health contracts.
4. **What remains unknown:** modules, routes, states, or CWE classes lacking evidence.
5. **Known residual risks:** confirmed open items, valid accepted risks, and active controls.
6. **Confidence/limitations:** scanner modes, FP sampling bias, stale evidence, exclusions.
7. **Actions, owners, and deadlines:** plans to close gaps and fix confirmed bugs.
8. **Decision:** `PASS_WITHIN_SCOPE`, `REVIEW_REQUIRED`, `BLOCK`, or `INCOMPLETE`.
9. **Freshness:** scan timestamps, artifact alignment, and retest triggers.
10. **Data handling:** confirmation that reports are sanitized and raw evidence is restricted.

### Effective Executive Phrasing

> “For release candidate R1, we verified 18/20 required Java modules and 26/34 API role-state cases against the exact staging digest. Three confirmed Medium issues remain open, and two critical evidence gaps persist: CodeQL omitted `shared-security` and ZAP lacked a support-role session. Therefore, **evidence is insufficient for policy approval**, even though tool Critical alert counts are 0. Owners and due dates are assigned.”

### Phrases to Avoid

- “Zero vulnerabilities” after partial scans.
- “100% SAST/DAST coverage” when denominators are unknown.
- “No high-risk issues” while High alerts sit untriaged.
- “Low risk” simply because a scanner failed to run.
- “All green” when wrappers hide failures via `continue-on-error`.
- “Waiver approved” without approver and expiry.
- “Fixed” because alerts vanished after disabling rules.
- “99% precision” extrapolated from a handful of curated fixtures.

## 29. Expressing Confidence Without False Precision

Confidence labels must have concrete, operational meanings.

### Two Distinct Kinds of Confidence

- **Tool confidence:** the detector's internal heuristic rating according to ZAP, CodeQL, or Semgrep semantics.
- **Evidence confidence:** a reviewer's assessment of proof backing a conclusion—such as source-to-sink reachability, browser execution, or authorization controls.

Never translate `High tool confidence` into `99% exploit probability`. Scanner confidence tiers are generally **not statistically calibrated probabilities**.

### Simple Confidence Rubric

| Evidence Confidence | Criteria Met | What Cannot Be Claimed |
|---|---|---|
| Low | Single signal, minimal context | Confirmed |
| Medium | Code context/call path known, runtime/oracle incomplete | Exploitability fully established |
| High within scope | Valid controls, positive/negative/failure checks, matching artifact | Zero bugs everywhere |
| Unknown | Tool/scan unavailable or untested | Low risk |

**“High confidence within tested scope” is not “100% safe.”** Always record scope, versions, and timestamps to preserve the boundary.

## 30. Freshness: Valid Yesterday Can Be Stale Today

Strong evidence on Build X does not guarantee Build Y is safe once code, deployments, routing, or roles change.

### Triggers That Make Evidence Stale

- New commits modifying authentication, input parsing, or logging.
- Upgraded frameworks, base container images, proxies, or security headers.
- New routes, operations, or API versions.
- Changed feature flags, tiers, or tenant business workflows.
- Updated scanner rules/query packs altering coverage or rule presence.
- Changes to WAF, CDN, session handling, or cookie settings.
- Expired test identities or updated fixture schemas.
- New security incidents exposing gaps in the original threat model.
- Expired exceptions or removed compensating controls.

### Two Freshness Dimensions

1. **Time freshness:** `as_of_date - last_healthy_scan_date`, when policy enforces time intervals.
2. **Artifact relevance:** does the last healthy scan match the current commit, digest, config, and trust boundaries?

**Artifact relevance usually outweighs raw calendar age.** Yesterday's scan on an obsolete image proves less than last week's scan on an unchanged artifact, though cadence policies still apply.

### Never Overwrite Last Healthy Scan When Latest Run Fails

```yaml
# Fictional reporting schema.
service: orders-api
last_healthy_scan:
  completed_at: "2026-11-30T03:00:00Z"
  artifact_ref: approved-digest-X
latest_attempt:
  completed_at: "2026-12-07T03:00:00Z"
  artifact_ref: candidate-digest-Y
  outcome: SCAN_INCOMPLETE
  reason: AUTH_FAILURE
freshness_for_candidate_Y: NOT_ESTABLISHED
```

Synthetic example. Never promote `latest_attempt` to `last_healthy_scan` merely because it ran more recently.

## 31. Dashboard Design: Display Unknowns Right Next to Knowns

Reliable dashboards avoid implying that everything without a red icon is “safe.” Group signals explicitly:

```mermaid
flowchart LR
    A["Scanner health"] --> E["Release evidence summary"]
    B["Source + route/state coverage"] --> E
    C["Confirmed findings + remediation"] --> E
    D["Unknowns + evidence gaps"] --> E
    E --> F{"Enough evidence for policy?"}
    F -->|Yes| G["PASS_WITHIN_SCOPE"]
    F -->|Security violation| H["BLOCK_SECURITY"]
    F -->|Incomplete/unknown| I["REVIEW_REQUIRED / SCAN_INCOMPLETE"]
```

### Sample Governance Table

| Category | Metric | Mock Value | Accurate Interpretation |
|---|---|---|---|
| SAST health | Required languages analyzed | 2/2 | Language config satisfied within scope |
| SAST coverage | Required modules fully covered | 9/10 | 1 module still lacks evidence |
| SAST detections | Confirmed vulnerabilities open | 3 | Verified issues awaiting remediation |
| DAST health | Healthy runs | 7/8 | One run failed; investigation required |
| DAST coverage | Required actor-state cases | 31/40 | 9 cases remain untested |
| Findings triage | Classified alerts | 16/20 | 4 alerts still pending |
| Remediation | Fixed verified among confirmed | 6/9 | 3 not yet verified per definition |
| Evidence gaps | Critical missing cases | 2 | Insufficient evidence on critical flows |
| Risk treatment | Valid accepted risks | 1 | One time-bounded accepted risk |
| Freshness | Last healthy scan for release | Old digest | Invalid as current release evidence |

**Synthetic numbers.** Seeing `9/10` or `31/40` alone masks severity; just 2 critical gaps can block release approval even when overall percentages look high.

### Three Design Principles

1. Always show **numerator/denominator** alongside percentages, scope names, and timestamps.
2. Keep **confirmed findings**, **unverified alerts**, and **unknown surface** visibly separate.
3. Never treat a green `pipeline job success` indicator as **sufficient evidence for security policy**.

### When Data Is Missing

If denominators are unbuilt or run statuses are absent, render **UNKNOWN / N/A with reason**. Never show a dash `-` that readers might misread as zero.

## 32. CI/CD Quality Gates: Block “Wrong Because Unmeasured” Too

A mature quality gate asks more than “are there any High alerts?” It asks **whether the measurements themselves are credible enough to support the release decision**.

### Tier 0 — Scope and Data Safety

- Are scans authorized for the target, actors, and operations?
- Did all requests stay in scope without unauthorized active scans or contract-violating side effects?
- Are secrets, raw reports, and artifacts stored under safe access controls and retention?
- If not, **halt and classify as `SCOPE_VIOLATION` or `PUBLICATION_BLOCKED`**—never allow PASS.

### Tier 1 — Measurement Integrity

- Are tool binary, rule, and query versions pinned and recorded?
- Did Semgrep/CodeQL analyze all required languages, modules, and mandatory rules?
- Did ZAP target resolution, auth, discovery, passive queue draining, and reporting finish cleanly?
- Were critical actor-state cases reached with passing positive baseline controls?
- Are there any detector, scope, or report schema incompatibilities?
- Does evidence match the exact artifact, commit, and time window?
- On failure, mark **`SCAN_FAILED`, `SCAN_INCOMPLETE`, or `REPORT_UNVERIFIED`**.

### Tier 2 — Finding and Risk Policy

- Are there confirmed new Critical/High issues violating policy?
- Are any confirmed issues past SLA or reopened?
- Are High alerts pending triage where policy mandates review?
- Do all waivers specify valid scope, approver, and unexpired dates?
- Are any critical evidence gaps unresolved?
- Does any accepted residual risk need re-evaluation on the new artifact?
- When rationale is lacking, return **`REVIEW_REQUIRED`** rather than passing silently.

### Status Precedence Rules

When multiple conditions occur simultaneously, do not keep **only the final job's status**. Retain the full set of reasons alongside **primary priority and required actions**:

| Condition | Primary Decision | Retained Context |
|---|---|---|
| Out-of-scope active request | `SCOPE_VIOLATION` | Still preserve valid findings separately |
| Report leaks bearer token | `PUBLICATION_BLOCKED` | Block raw publication even if scan succeeded |
| Required CodeQL module missing | `SCAN_INCOMPLETE` | Never claim 0 issues |
| ZAP all-401 | `SCAN_INCOMPLETE` | Protected DAST coverage unknown |
| Confirmed critical issue | `BLOCK_SECURITY` | Needs remediation or formal risk decision |
| High alert pending | `REVIEW_REQUIRED` | Assign reviewer and deadline |
| Critical evidence gap | `REVIEW_REQUIRED` or `BLOCK` per policy | Never infer low risk |
| All required criteria met | `PASS_WITHIN_SCOPE` | Known limitations still documented |

**Note:** if a scan is *both* incomplete and reveals a confirmed critical finding, preserve both reasons. One headline status must never erase other active blockers.

## 33. Pseudocode for an Evidence-Aware Gate

This example illustrates **fail-closed** gating rather than prescribing specific Semgrep, CodeQL, or ZAP APIs.

```javascript
// Educational pseudocode, not a production-ready policy engine.
// Every field must come from a trusted, schema-validated scan manifest.
function evaluateReleaseEvidence(input) {
  if (input === null || typeof input !== "object") {
    return { decision: "NOT_APPROVED", reasons: ["INVALID_METRICS_SCHEMA"] };
  }
  const reasons = [];

  // Unknown counts must never be interpreted as zero violations.
  const requiredCounts = [
    "confirmedPolicyViolations",
    "criticalEvidenceGaps",
    "highAlertsPendingReview",
    "expiredExceptions"
  ];
  for (const key of requiredCounts) {
    if (!Number.isInteger(input[key]) || input[key] < 0) {
      reasons.push("INVALID_OR_MISSING_METRIC:" + key);
    }
  }

  if (input.scopeViolation !== false) {
    reasons.push("SCOPE_VIOLATION_OR_UNKNOWN");
  }
  if (input.reportSanitized !== true) {
    reasons.push("PUBLICATION_BLOCKED");
  }
  if (input.scannerHealth !== "PASS" ||
      input.sastRequiredCoverage !== "PASS" ||
      input.dastRequiredCoverage !== "PASS") {
    reasons.push("SCAN_INCOMPLETE");
  }
  if (input.artifactMatchesRelease !== true) {
    reasons.push("EVIDENCE_STALE_OR_MISMATCHED");
  }
  if (input.confirmedPolicyViolations > 0) {
    reasons.push("BLOCK_SECURITY");
  }
  if (input.criticalEvidenceGaps > 0 ||
      input.highAlertsPendingReview > 0 ||
      input.expiredExceptions > 0) {
    reasons.push("REVIEW_REQUIRED");
  }

  if (reasons.length === 0) {
    return { decision: "PASS_WITHIN_SCOPE", reasons: [] };
  }
  return { decision: "NOT_APPROVED", reasons };
}
```

### Intentional Limitations of This Example

- `input` must originate from a **CI-trusted source**; never let PR authors self-assert `scannerHealth = PASS`.
- Apply strict schema validation so `undefined` is never silently coerced to zero.
- Severity and risk cannot rely on raw untriaged alert counts alone.
- `sastRequiredCoverage` and `dastRequiredCoverage` must be computed against an independent inventory rather than filled manually.
- Exceptions, scopes, and expirations must be validated upstream.
- Projects lacking a DAST-applicable surface require a **reviewed N/A policy**, never an arbitrary PASS.
- Define explicit states for network outages, partial uploads, and parser errors.
- **Never deploy this sample verbatim as a compliance gate**; it exists solely to illustrate fail-closed reason accumulation.

### Preserve Diagnostics in CI

If a scanner fails yet partial logs are needed for debugging, the orchestrator may still collect **access-restricted diagnostic logs**. However, the final required check must report `SCAN_INCOMPLETE`—never use `|| true` or `continue-on-error` to turn a broken job green.

## 34. Release Report Template with Mandatory “Unknowns”

```yaml
# Illustrative internal schema, NOT default output from any scanner.
report_id: SEC-EFFECTIVENESS-RELEASE-010
service: orders-platform
release_ref: release-candidate-R1
source_commit: approved-commit-X
deploy_digest: approved-staging-digest-Y
as_of: "YYYY-MM-DDTHH:MM:SSZ"
scanners:
  semgrep:
    version_ref: pinned-version
    rules_ref: approved-rules-revision
    scan_health: PASS
    required_modules: 10
    verified_modules: 9
    rule_coverage_health: PASS
  codeql:
    version_ref: pinned-version
    query_suite_ref: approved-suite-revision
    database_build_health: PARTIAL
    missing_modules:
      - shared-security
  zap:
    image_ref: pinned-image-digest
    scan_mode: baseline-passive
    environment: isolated-staging
    scan_health: PASS
    auth_health: PARTIAL
    required_actor_state_cases: 40
    verified_cases: 31
    active_scan: NOT_AUTHORIZED
findings:
  detected_alerts: 20
  confirmed_open: 3
  fixed_verified: 6
  false_positive_verified: 7
  needs_verification: 4
evidence_gaps:
  - id: GAP-001
    title: "CodeQL shared-security module not fully extracted"
    owner: backend-security
    deadline: "YYYY-MM-DD"
  - id: GAP-002
    title: "Buyer-B cross-owner order tests not executed"
    owner: api-security-qa
    deadline: "YYYY-MM-DD"
risk_register:
  accepted_risks_valid: 1
  expired_exceptions: 0
publication:
  raw_evidence: restricted
  sanitized_summary: READY
release_decision:
  state: NOT_APPROVED
  reasons:
    - SCAN_INCOMPLETE
    - CRITICAL_EVIDENCE_GAPS
```

All fields above are **simulated**. Do not assume metrics like `rule_coverage_health` or `verified_cases` are exported natively by scanners; they are **governed aggregations backed by explicit contracts and owners**.

### Pre-Publication Consistency Checks

- Findings can carry multiple status axes; ensure counts share consistent definitions without double-counting.
- `confirmed_open`, `fixed_verified`, `false_positive_verified`, and `needs_verification` are structured here as disjoint sets for clarity; real implementations should derive them from canonical records.
- Semgrep `PASS` never turns CodeQL `PARTIAL` into overall PASS.
- DAST `scan_health: PASS` can coexist with `auth_health: PARTIAL`; the release **still lacks sufficient evidence**.
- `active_scan: NOT_AUTHORIZED` is not a failure if a passive-only profile was approved; simply list **which attack classes remain untested because active probing did not run**.
- `NOT_APPROVED` reflects this example policy, not a built-in release state from any scanner.

## 35. Case Study A — “0 Critical Alerts” When a Scan Missed a Module

### Simulated Scenario

A Java/Spring service contains 8 modules. CodeQL runs with an approved query suite and reports zero critical alerts.

**Checking the metadata reveals:**

```text
Required modules: 8
Modules properly extracted: 7
Missing module: shared-security
CodeQL queries executed: yes, on extracted database
Alert count: 0 critical
Source commit: X
Tool job exit: 0
```

### Why Dashboards Mislead Here

- `job exit 0` only proves the CLI exited cleanly, not that the database captured every module.
- Queries can evaluate only the code extracted into the model.
- The `shared-security` module may house authentication, validation, logging, and token helpers.
- Build modes that skip generated sources can similarly blind static analysis paths.
- A missing module does not prove a bug exists—it proves **evidence is lacking**.

### Accurate Conclusion

> “CodeQL reported zero critical alerts across the seven extracted modules under suite P. Because `shared-security` failed clean extraction, no CodeQL evidence exists for flows traversing that module. Opened GAP-001 (owner: backend-security) to repair database extraction and verify regression fixtures before accepting scan results for release.”

### Key Lesson

**Zero alerts and complete scope are two separate dimensions.** Never label an unextracted module a “false positive,” and never guess a CVSS score for an unverified blind spot.

## 36. Case Study B — ZAP Reports 0 Alerts Because It Only Reached the Login Page

### Simulated Context

Staging defines 32 critical role-state test cases. ZAP Baseline completes, drains its passive queue, and outputs zero High alerts.

```text
Target artifact: correct
ZAP process: success
Passive scan queue: drained
Authenticated login: failure
Required role-state cases reached: 2/32
Observed pages: /login, /public/catalog
High alerts: 0
```

### Analysis

A run can look **process-healthy** yet remain **test-incomplete**:

- Was the right target hit? Yes.
- Was HTTP traffic exchanged? Yes.
- Were private endpoints observed under buyer/support roles? No.
- Is there evidence protecting BOLA, CSRF, or session controls? No.
- Can we note a few headers observed on `/public/catalog` within that narrow scope? Yes.
- Can we claim “full-app DAST PASS”? No.

### Required Actions

1. Restore synthetic account/credential fixtures safely without exposing secrets.
2. Verify own-object ALLOW baseline checks to prove sessions work.
3. Execute the actor/object/state matrix with explicit test oracles.
4. Rerun passive scanning on authorized staging without enabling unapproved active attacks.
5. Measure `verified_cases` from valid test assertions, not raw ZAP URL counts.
6. Label the previous run `SCAN_INCOMPLETE + AUTH_FAILURE`, preserving its run ID and logs.
7. Explicitly note active-only vulnerability classes remain **untested** under passive-only profiles.

### Key Lesson

**An empty passive queue only proves no queued messages remain—not that the intended attack surface was ever reached.**

## 37. Case Study C — “100% Reviewed” Yet Two Confirmed Risks Remain Open

### Mock Dataset

A service backlog tracks 12 alerts, all 12 evaluated by reviewers:

| Review Outcome | Count |
|---|---:|
| Verified false positive | 5 |
| Fixed verified | 3 |
| Confirmed open | 2 |
| Valid accepted risk | 2 |
| **Total** | **12** |

### Honest Reporting

- `review coverage = 12/12 = 100%` (assuming all eligible alerts were included).
- `fixed verified = 3/12` is not “25% remediation” over all risk, since 5 alerts were FPs, 2 are accepted risks, and 2 remain confirmed open.
- Both **confirmed open** issues remain unpatched.
- Both **accepted risks** still carry potential impact and require expiry monitoring.
- All ratios describe only the **12 recorded alerts**, saying nothing about unmeasured areas.
- Without showing accepted and open items, a “100% Reviewed” badge easily misleads stakeholders.

### Recommended Display

```text
Alerts eligible for review: 12
Review decisions recorded:  12 / 12 (100%)
Verified false positives:     5
Fixed and independently verified: 3
Confirmed and open:           2
Accepted residual risks:      2
Coverage/evidence gaps:       tracked separately
Release:                      based on risk policy, not review %
```

### Key Lesson

**Review completion measures triage throughput, not risk elimination.**

## 38. Hands-On Exercise: Turn a “100% Green” Dashboard into an Evidence-Backed Report

**Simulated Context:** `orders-platform` comprises a Java Spring backend, React frontend, REST API, and two tenants. Semgrep/CodeQL run in CI, and ZAP Baseline runs against staging. All provided numbers are synthetic, not from any real repository.

### Task 1 — Establish the Inventory

| Scope | Required | Verified |
|---|---:|---:|
| Source modules | 10 | 9 |
| Mandatory SAST rule/query groups | 12 | 11 |
| DAST method-route-actor-state cases | 40 | 31 |
| Protected ALLOW controls | 8 | 6 |
| Report adapters | 3 | 3 |

Document an **owned denominator source** for every row. Never describe 90% source-module coverage as 90% coverage of all vulnerabilities.

### Task 2 — Compute and Interpret Metrics

- Source coverage: `9/10 = 90%`.
- Mandatory detector group execution: `11/12 ≈ 91.7%`.
- DAST required cases: `31/40 = 77.5%`.
- Protected ALLOW controls: `6/8 = 75%`.
- Report adapters: `3/3 = 100%`—which still does not prove reports are sanitized against secret leaks.

Explicitly highlight **what remains incomplete** and why these figures do not prove security.

### Task 3 — Classify Alerts

Suppose Semgrep, CodeQL, and ZAP generated 20 canonical alerts:

| Status | Count |
|---|---:|
| Confirmed | 8 |
| Verified false positive | 7 |
| Inconclusive / needs review | 5 |
| **Total** | **20** |

Answer the following:

1. Can we compute review completion? If `confirmed` and `FP` carry completed review decisions: `(8 + 7) / 20 = 75%`.
2. Can we call `7/20 = 35%` the overall false positive rate? **No**.
3. Among the 15 classified alerts, what is the observed FP share? `7/15 ≈ 46.7%`; document sample size and selection bias.
4. Can we compute recall? **No**, because FN and TN across a complete labeled corpus are unknown.
5. Can the 5 inconclusive alerts be treated as “harmless”? **No**.

### Task 4 — Log Evidence Gaps

Create at least four gap records:

- `shared-security` module omitted from CodeQL extraction.
- Required query group for sensitive logging failed to run.
- ZAP has not tested Buyer-B cross-tenant object access.
- One of two auth ALLOW baseline checks is broken.

For each gap, specify **security invariant, scope, reason, owner, action, deadline, evidence ref, and recheck trigger**.

### Task 5 — Draft the Release Decision

Apply this illustrative decision policy:

- `PASS_WITHIN_SCOPE` only when mandatory sources, rules, routes, and controls pass and no finding violates policy.
- `SCAN_INCOMPLETE` whenever any required module or role-state case lacks evidence.
- `REVIEW_REQUIRED` if critical gaps or pending High alerts remain.
- `BLOCK_SECURITY` if confirmed new risks violate policy.
- Never enable active ZAP scanning solely to inflate coverage without authorization.

Given this dataset, report **`SCAN_INCOMPLETE / REVIEW_REQUIRED`**, never PASS.

### Task 6 — Write a Sanitized Summary Without Secrets

```yaml
exercise_id: EFFECTIVENESS-METRICS-010
state: DESIGN_ONLY
source_artifact: approved-lab-snapshot
health:
  semgrep: TO_VERIFY
  codeql: PARTIAL
  zap: PARTIAL
coverage:
  sast_source_modules:
    verified: 9
    required: 10
  mandatory_rule_groups:
    verified: 11
    required: 12
  dast_actor_state_cases:
    verified: 31
    required: 40
findings:
  confirmed: 8
  verified_false_positive: 7
  inconclusive: 5
known_risks: REQUIRES_OWNER_REVIEW
evidence_gaps:
  - gap-id-to-create-1
  - gap-id-to-create-2
  - gap-id-to-create-3
  - gap-id-to-create-4
release_decision: NOT_APPROVED
raw_evidence: restricted
```

**`DESIGN_ONLY` does not imply tools actually executed.** Your submission must phrase conclusions **strictly within observed scope** alongside an owned gap-closure plan.

## 39. Self-Check Questions

1. **Does 0 scanner findings prove zero vulnerabilities?** No; it shows only no detections for that detector within the executed scope.
2. **How does job exit 0 differ from passing coverage?** Exit 0 confirms technical completion, whereas coverage verifies an approved denominator of targets/cases.
3. **How does `NO_FINDING_WITHIN_SCOPE` differ from `SAFE_FOR_TESTED_INVARIANT`?** One means no detector alerts fired; the other carries positive/negative proof verifying a specific security invariant.
4. **Does a 401 caused by an expired token prove BOLA protection works?** No; authentication setup failed.
5. **What is residual risk?** Risk remaining after controls are evaluated within a defined threat model and scope.
6. **Can unknown risk automatically be rated Low due to zero alerts?** No.
7. **What must a measurement contract define?** Question, scope, numerator, denominator, collection, validity rules, unknown policy, owner, and freshness.
8. **Is a denominator of spider-discovered URLs always sufficient?** No; spiders regularly miss routes.
9. **When a denominator is 0, should coverage display 100%?** No; report `N/A` or `reviewed not-applicable` with rationale.
10. **How many test cases can one route entail?** Multiple: across methods, actors, tenants, workflow states, and inputs.
11. **If Semgrep scans all files with the wrong language ruleset, is security coverage complete?** No.
12. **What does a missing module during CodeQL extraction mean?** A coverage gap—never proof that the missing module is secure.
13. **Can updating a query suite change alert counts on unchanged code?** Yes.
14. **Does passive-only ZAP Baseline prove zero SQLi or BOLA?** No.
15. **Does a drained passive queue mean the full route inventory was tested?** No.
16. **Do spiders and DAST discovery send live requests?** Yes; scope and safety controls are mandatory.
17. **What is a TP?** Detector flags positive and fixture ground truth confirms the flaw.
18. **Can FN be inferred directly from 0 findings?** No; independent testing or labeled ground truth is required.
19. **How is precision computed on a labeled set?** `TP / (TP + FP)` when the denominator is non-zero.
20. **How is recall computed?** `TP / (TP + FN)` when FN is known.
21. **Does FPR mean the same thing as FP share among alerts?** No; `FP / (FP + TN)` differs from `FP / (TP + FP)`.
22. **Does reviewing only High alerts represent all alerts?** Unlikely; selection bias applies.
23. **Does 5/5 correct detections prove 100% product-wide precision?** No.
24. **Does recall on positive fixtures represent all production risks?** No—only that fixture suite.
25. **If two scanners overlap on 4 findings, can simple arithmetic calculate hidden bugs?** No; statistical independence and equal coverage do not hold.
26. **Are E1/E2/E3 universal industry standards across tools?** No; they are an illustrative internal evidence rubric.
27. **Is an evidence gap the same as a confirmed vulnerability?** No; one is missing measurement, while the other is a verified issue.
28. **Does a high-priority gap equal a confirmed Critical bug?** No.
29. **Does an accepted-risk waiver cover untested authZ areas?** Never outside its explicit scope.
30. **Do TTT, TTF, and TTV share the same start/end clock?** No; they measure different lifecycle milestones.
31. **What is the hazard of measuring TTF solely on closed issues?** It ignores long-lived open issues due to selection/right-censoring bias.
32. **Does 100% reviewed mean 100% fixed?** No; accepted risks and confirmed open bugs can remain.
33. **Is an alert disappearing after turning off a rule “verified fixed”?** No.
34. **Can a `NEW_BY_DETECTOR` finding be a real bug in legacy code?** Yes; it still needs triage and remediation.
35. **Can you add 90% SAST and 80% DAST into 170% coverage?** No; their denominators are incompatible.
36. **Does High tool confidence equal 99% exploit probability?** Not by default.
37. **Is yesterday's scan on an old artifact valid for today's release?** No, unless artifact relevance and policy contracts match.
38. **When raw report parsing fails, should pipelines emit 0 findings?** No; emit `REPORT_UNVERIFIED`.
39. **If a scan is incomplete AND finds a confirmed critical, which reason wins?** Preserve both: missing coverage and critical policy violation.
40. **What must a trustworthy dashboard show besides alerts?** Scan health, coverage, verified findings, accepted risks, gaps, freshness, and provenance.
41. **How should unverified risks be reported?** Specify the invariant, scope, unknown boundary, reason, owner, deadline, and next test.
42. **What is the core objective of this lesson?** Report accurately what was tested, what went untested, and what remains inconclusive so decisions rely on evidence.

## 40. Audit Checklist for SAST/DAST Effectiveness Reports

- [ ] A documented measurement contract backs every KPI influencing release decisions.
- [ ] Each KPI states a clear governance question and decision purpose.
- [ ] Denominators rely on approved, owned inventories independent of scanner discovery.
- [ ] Numerators count only items satisfying valid verification criteria.
- [ ] Zero denominators display `N/A` or `reviewed not-applicable` with explanation, never 100%.
- [ ] Commit, image digest, environment, and time window match the scan run.
- [ ] Tool version, Semgrep ruleset, CodeQL query suite, and ZAP plan/add-ons are logged.
- [ ] Scan health tracks parser, extraction, authentication, discovery, and reporting stages.
- [ ] Critical source modules and languages show proof of analysis.
- [ ] CodeQL build modes and generated-source limits are explicitly documented where applicable.
- [ ] Mandatory detectors, rules, and queries executed cleanly without silent disabling.
- [ ] Any skipped sources, queries, or timeouts are surfaced as coverage gaps.
- [ ] SAST file/module coverage is never equated with vulnerability coverage.
- [ ] DAST inventories across method-route-actor-object-state are maintained by owners.
- [ ] Positive ALLOW controls are verified prior to negative DENY authorization checks.
- [ ] Auth failures / all-401s never pass protected-route security checks.
- [ ] ZAP Baseline/passive results stay distinct from active checks, documenting untested classes.
- [ ] Discovery requests remain within approved scope and rate limits.
- [ ] Passive queue completion is never confused with complete route coverage.
- [ ] Generic scanners are never assumed to catch every SQLi, XSS, or BOLA pattern.
- [ ] Positive, negative, and failure controls validate key detectors and invariants.
- [ ] Test fixtures use synthetic data and prevent out-of-scope side effects.
- [ ] TP/FP/FN/TN classifications appear only when backed by valid labeled ground truth.
- [ ] FP share over reviewed alerts is never mislabeled as statistical FPR.
- [ ] Recall is never published without valid FN counts and ground truth.
- [ ] Sampling methods and selection bias are disclosed explicitly.
- [ ] Tool confidence tiers are never translated into uncalibrated exploit probabilities.
- [ ] `CONFIRMED`, `FP`, `INCONCLUSIVE`, `NOT_TESTED`, and `SCAN_INCOMPLETE` stay distinct.
- [ ] Dashboards separate review completion from remediation progress.
- [ ] Confirmed findings, accepted risks, and unknowns are never double-counted.
- [ ] An evidence gap register operates independently of the vulnerability backlog.
- [ ] Every gap states invariant, scope, reason, owner, deadline, and required evidence.
- [ ] Gap closure priorities are never disguised as verified CVSS scores.
- [ ] Accepted risks specify scope, approver, compensating controls, and expiration dates.
- [ ] SLAs, TTT, TTF, and TTV define clear timestamps and account for open items.
- [ ] Findings are never marked fixed just because scope, query, or rule edits hid them.
- [ ] `NEW_BY_CODE`, `NEW_BY_DETECTOR`, and `NEW_BY_COVERAGE` are separated.
- [ ] SAST and DAST percentages are never summed into meaningless totals.
- [ ] Reports record `as_of` timestamp, scan freshness, and artifact relevance.
- [ ] CI gates separate security violations, pending triage, and incomplete evidence.
- [ ] Multiple concurrent gate reasons remain visible without erasing secondary blockers.
- [ ] Unknown or unsupported report schemas never yield false zero counts.
- [ ] Dashboards show denominators, `N/A`, unknowns, owners, and concrete next actions.
- [ ] Raw SAST/DAST reports containing source/HTTP details are restricted.
- [ ] Sanitized summaries expose only safe allowlisted fields and controlled references.
- [ ] Any accidental secrets or PII in logs/artifacts are handled per incident/redaction policy.
- [ ] Every claim traces back to tool outputs, test cases, and reviewer decisions.
- [ ] Approvers can clearly distinguish “zero alerts” from “no evidence.”
- [ ] Claims remain strictly within tested services, commits, roles, states, and threat models.
- [ ] Re-evaluation triggers exist for route, rule, build, browser, and authorization changes.
- [ ] Domain Content QA (STEP 6) has not been executed here; this lesson does not replace internal AppSec policies.

## 41. References and Scope Limitations

The following official resources provide the authoritative baseline for **verifying the exact behavior of the tools you operate**. Never treat examples in this lesson as guaranteed specs for any specific release version:

- **CodeQL scanning, supported languages, and analysis models:** https://docs.github.com/en/code-security/concepts/code-scanning/codeql/codeql-code-scanning
- **CodeQL query suites (default, security-extended):** https://docs.github.com/en/code-security/concepts/code-scanning/codeql/codeql-query-suites
- **CodeQL build modes for compiled languages:** https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/manage-your-configuration/codeql-for-compiled-languages
- **Semgrep rules, source selection, and CLI:** https://semgrep.dev/docs/
- **Semgrep rule testing:** https://semgrep.dev/docs/writing-rules/testing-rules/
- **OWASP ZAP Baseline Scan, passive mode, and exit codes:** https://www.zaproxy.org/docs/docker/baseline-scan/
- **ZAP automation and packaged scans:** https://www.zaproxy.org/docs/docker/ and https://www.zaproxy.org/docs/automate/automation-framework/
- **OWASP Web Security Testing Guide:** https://owasp.org/www-project-web-security-testing-guide/
- **OWASP Application Security Verification Standard:** https://owasp.org/www-project-application-security-verification-standard/
- **OWASP SAMM (Software Assurance Maturity Model):** https://owaspsamm.org/

Conventions such as `PASS_WITHIN_SCOPE`, `EVIDENCE_GAP`, `E0–E5`, `Measurement Contract`, and the dashboard diagrams in this lesson represent **an organizational practice for structuring measurement**, not standardized enums emitted directly by Semgrep, CodeQL, or ZAP. Always align metrics against your exact tool versions, scope, detector limits, and testing governance before rollout.

**Conclusion:** DevSecOps measurement quality is not measured by achieving **0 alerts** or **100% green badges**, but by the ability to state accurately **what tools checked, how they ran, against which artifact/actor/state, what they found, what humans verified, and what still lacks evidence**. SAST via **Semgrep/CodeQL** illuminates source code and dataflows, while DAST via **ZAP** tests HTTP and runtime behavior. Both only yield trustworthy decisions when anchored by **independent denominators, scan health checks, expected/observed controls, evidence lineage, and clear risk ownership**. A report that transparently presents limits, unknowns, and concrete plans to close gaps is vastly more useful than an unverifiable perfect score—and forms the foundation for honest, accountable, auditable CI/CD release decisions.
