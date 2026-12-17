# Deduplicating Findings While Preserving Paths and Affected Assets

## 1. The Problem: Reducing Noise Without Deleting Evidence

A DevSecOps setup may run **Semgrep**, **CodeQL**, **OWASP ZAP**, integration tests, and configuration checks in parallel. On the same application, a single weakness can trigger multiple alerts:

- Semgrep detects an unsafe function-call pattern in a controller.
- CodeQL traces a data path from the request through a service to a sink.
- ZAP observes an anomalous response from the running API.
- Two scans of the same rule across branches or builds flag the same point again.
- The same code pattern is reused across multiple endpoints, tenants, or services.

If every alert opens an independent ticket, teams **double-count, double-assign, inflate backlogs, and fix one root cause multiple times**. Yet merging alerts solely because they share a **CWE**, rule name, file, or endpoint can **hide distinct exploitation paths, distinct assets, distinct affected roles, and distinct remediation owners**.

This topic in the **Triage and Prioritization** chapter covers **evidence-preserving deduplication**: creating one tracking record (*canonical issue*) for observations sharing a single fixable cause while **retaining every occurrence, source->sink path, endpoint, asset, version, and verification state**. The goal is not minimizing alert counts at any cost; the goal is a **properly scoped remediation plan backed by traceable evidence**.

This lesson sits in the **DEVSECOPS_SAST_DAST** module. The module teaches distinguishing static analysis (**SAST**) from dynamic testing (**DAST**), verifying false alarms, using **Semgrep, CodeQL, and ZAP**, and integrating checks into **CI/CD**. Deduplication directly connects those activities: different tools observe **different pieces of evidence** of one or multiple issues.

### Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **raw alert, observation, occurrence, trace, asset, canonical issue, root cause, and remediation unit**.
2. Design **merge/split criteria** grounded in root cause, path, asset, build, identity, and authorization policy.
3. Use **fingerprints** for technical correlation without treating hashes or rule IDs as absolute truth.
4. Preserve **complete source->propagation->sink paths**, HTTP requests/responses, roles/tenants, and affected assets when merging.
5. Verify **Semgrep/CodeQL/ZAP** outputs with evidence, distinguishing duplicate, true positive, and false positive.
6. Assign **owners, severity, SLAs, fix states, and regression coverage** without falsely lowering risk just because issue counts shrink.
7. Execute controlled **merge, split, reopen, relink, and audit** operations as new evidence emerges.
8. Design **CI/CD pipelines** with versioned fingerprints, raw/unique counts, asset checks, and post-fix path verification.

**Testing boundaries:** all practical examples use **authorized lab/staging environments**, synthetic tokens/tenants, and synthetic data. Do not access out-of-scope assets, run payloads with real-world impact, or place secrets/PII into triage records or docs.

## 2. Data Model: Do Not Confuse Alerts with Issues

| Concept | Definition used in this lesson | Example |
| --- | --- | --- |
| **Raw alert** | One output emitted by a single tool run | ZAP alert on `/api/orders/42` |
| **Observation** | What the tool or tester actually saw | 200 response, trace from input to SQL sink |
| **Occurrence** | A specific location/path/scope where the signal appears | Controller A -> Repository B, build X |
| **Trace/path** | Sequence of data, privilege, or request steps reaching sink/behavior | Query `q` -> helper -> SQL execute |
| **Asset** | Valuable resource and owner requiring protection | Orders API, tenant A orders, admin UI |
| **Canonical issue** | Unified tracking record for one actionable cause/issue | `SEC-LAB-204` |
| **Root cause** | Specific missing control at a design/implementation point | Shared query builder concatenates SQL strings |
| **Remediation unit** | Unit of change/testing with owner and closure criteria | Fix builder + verify all callers |
| **Duplicate link** | Linking an observation/issue into a canonical record | Raw alert A linked to `SEC-LAB-204` |
| **Finding disposition** | Triaged conclusion within a specific scope | Confirmed, False positive, Needs verification |

**A canonical issue does not replace occurrences.** One issue can hold many distinct occurrences; each occurrence retains its own **identity, evidence, status, assets, and regression tests**.

### 2.1. One-Issue-Many-Evidence Graph

~~~mermaid
flowchart TD
    A["Canonical issue SEC-LAB-204"] --> R["Root cause: unsafe shared query builder"]
    A --> O1["Occurrence 1: Orders API /search"]
    A --> O2["Occurrence 2: Reports API /export"]
    A --> O3["Occurrence 3: Admin dashboard filter"]
    O1 --> S1["Semgrep raw alert #A"]
    O1 --> C1["CodeQL path #B"]
    O1 --> Z1["ZAP HTTP evidence #C"]
    O2 --> C2["CodeQL path #D"]
    O3 --> Z2["ZAP evidence #E"]
    O1 --> T1["Asset: orders in tenant A"]
    O2 --> T2["Asset: report export data"]
    O3 --> T3["Asset: admin dashboard"]
~~~

Collapsing **five raw alerts into one canonical issue** does not mean only **one exploit path** or **one asset** exists. If the query builder is patched yet the export endpoint is overlooked, a "fixed" conclusion can be wrong. Issue counts measure **remediation work items**, while occurrence/path/asset counts measure **verification scope**.

### 2.2. Two Counts That Must Coexist

Hypothetical example:

~~~text
Raw alerts            : 12
Distinct observations : 10
Affected occurrences  : 6
Canonical issues      : 2
Unique assets         : 4
Verified vulnerable paths: 3
Paths requiring verification: 3
~~~

All numbers above are **teaching figures**, not metrics from a real repository. Reporting only "2 findings" while omitting **6 occurrences / 4 assets / 3 unverified paths** misleads readers about scope.

## 3. Principles for Determining True Duplicates

### 3.1. Mandatory Questions Before Merging

1. **Same root cause?** One missing validation/authorization/escaping/crypto policy in one component, or two independent flaws?
2. **Same sensible remediation unit?** Does rolling out one shared change resolve all linked paths?
3. **Same version/build and runtime conditions?** An alert on an old release may already be fixed; one on `main` may be a regression.
4. **How do sources, propagation, and sinks relate?** Different sources reaching one sink, or same CWE at different sinks?
5. **Are there different assets/tenants/roles?** Each impact and precondition must be preserved even after merging.
6. **How far is evidence verified?** Never use one confirmed occurrence to auto-confirm all remaining occurrences.
7. **Who owns them?** If two teams and two independent deployments exist, must issues stay split to track fixes/SLAs?
8. **How is the fix accepted?** Is there a regression matrix per route/asset?

Two findings count as **confirmed duplicates** only when substantiated as representing **the same tracked issue**, and merging **drops no accountability, impact paths, or verification criteria**.

### 3.2. Weak Similarities Insufficient for Merging

| Similarity signal | Why insufficient? |
| --- | --- |
| Same **CWE-89** | May be independent SQL statements across different services |
| Same **CWE-79** | May be different templates or DOM sinks |
| Same Semgrep rule ID | Rule can match hundreds of distinct spots |
| Same CodeQL query ID | Query defines a weakness class, not one root cause |
| Same ZAP plugin ID | Plugin detects issues across many hosts/endpoints |
| Same source file | One file can hold multiple sinks, guards, or bugs |
| Same line after formatting | Line numbers shift or collide |
| Same URL path pattern | Method, tenant, role, payload, and flow may differ |
| Same **HTTP 500/403/200** | Status codes have many distinct causes |
| Same CVSS score | Rating does not identify root cause |
| Same message/title text | Tools reuse templated messages for many alerts |
| Same hostname/IP | One host serves multiple virtual hosts and apps |

**Similarity suggests placing items into the same triage queue; it does not grant authority to delete or close alerts.**

### 3.3. When to Merge vs. When to Split

| Situation | Suggested handling | What must be preserved |
| --- | --- | --- |
| Semgrep and CodeQL flag same string concat in shared SQL builder | May **merge** after review | Both traces, query/rule IDs, and all callers |
| ZAP sends multiple probes to same endpoint, parameter, and confirmed bug | **Group observations** under occurrence | Request samples, scope, input variants, roles |
| Two endpoints invoke the same unsafe helper | Potentially **one issue, multiple occurrences** | Both endpoints, assets, and regressions |
| Two modules hold copied code without shared deployment/fix | May **split remediation issues**, link root-cause pattern | Owners, modules, releases, and individual patches |
| Two SQLi alerts at two independent sinks | **Split issues** despite matching CWE | Separate sources/sinks and impacts |
| One finding on user route, one on admin route hitting same sink | May merge if same root cause, **keep roles/assets distinct** | Guards, privileges, access paths |
| One FP alert in test fixture, one TP from same rule in production | **Never merge dispositions** | Per-occurrence FP/TP evidence |
| Same library CVE across multiple services | Can group under CVE campaign, usually **track per service** | Versions, deployments, reachability, owners |

## 4. Three Grouping Tiers: Exact, Related, and Root-Cause

Not every system uses the same kind of "dedup":

| Tier | Goal | Primary criteria | Outcome |
| --- | --- | --- | --- |
| **T1 — Exact repeat** | Collapse repeated alerts from same tool/scans | Same source identity, scope, and stable instance key | One observation with multiple scan appearances |
| **T2 — Related evidence** | Cluster cross-tool or nearby evidence | Same endpoint, component, sink, bug class | One **candidate cluster**, awaiting verification |
| **T3 — Root-cause merge** | Track one flaw with a shared remediation unit | Substantiated root cause and fix | One canonical issue, multiple occurrences |

~~~mermaid
flowchart TD
    A["Raw SAST/DAST alerts"] --> B["T1: exact repeat + history"]
    B --> C["T2: candidate clusters by similarity"]
    C --> D{"Manual/verified root-cause check"}
    D -->|Same root cause and fix unit| E["T3: merge canonical issue"]
    D -->|Different or insufficient| F["Separate / related / pending"]
    E --> G["Preserve occurrences, traces, assets, and test cases"]
    F --> G
~~~

**A cluster queued for triager review is not yet merged.** Especially for high-potential-impact alerts, avoid automatic **T3 merging** based solely on title or URL similarity.

### 4.1. Counterexample Rule: "Similar" Is Not Necessarily Transitive

Suppose:

- A and B share a sink yet have different sources.
- B and C share a CWE yet have different sinks.
- A and C actually have different root causes.

If a merge algorithm applies "A ~ B, B ~ C -> merge A/B/C", a chain of pairwise similarities can swallow **multiple independent vulnerabilities** into one ticket. That is the **false transitivity** problem in threshold-based clustering.

To graduate from a related cluster to a canonical issue, each occurrence must match **the issue's own root-cause definition**, not merely an adjacent member merged earlier.

## 5. Source-to-Sink: Why Paths Must Not Be Deleted After Merging

In **SAST taint analysis**, one finding may contain steps:

~~~text
Source: GET /api/search?q=<input>
  -> SearchController.search(q)
  -> SearchService.normalize(q)
  -> QueryBuilder.whereCategory(q)
  -> JdbcTemplate.execute(sql)
Sink: SQL execution
~~~

Another occurrence:

~~~text
Source: POST /api/reports/export {filter: ...}
  -> ReportsController.export(filter)
  -> ReportService.compose(filter)
  -> QueryBuilder.whereCategory(filter)
  -> JdbcTemplate.execute(sql)
Sink: SQL execution
~~~

Both paths share **QueryBuilder**, yet differ in **callers, privileges, data, and assets**. Merging and keeping only the first path risks forgetting **export** during remediation, or closing the issue once one endpoint passes while the other remains reachable.

### 5.1. Minimum Fields to Store per Path

| Field | Explanation |
| --- | --- |
| **path_id** | Stable identifier inside the issue |
| **source** | HTTP field, message, file input, or entry method |
| **propagation** | Functions/services/serializers data passes through |
| **sink** | API/function/DOM/query/redirect or authorization decision |
| **guard/validator** | Existing checks, bypass paths, and why sufficient/insufficient |
| **code location** | Repository, commit, file, symbol, line range |
| **runtime endpoint** | Host/service, route, method, protocol, version |
| **identity context** | Role, subject, client, test tenant, and scope |
| **affected asset** | Dataset/resource, owner, confidentiality class |
| **evidence/limits** | Tool trace, response, confidence, unverified gaps |
| **test case** | Per-path positive/negative and regression tests |
| **status** | Confirmed, FP, needs verification, fixed verified... for the occurrence |

SAST sometimes **cannot trace across databases/queues or microservices**; in such cases, store **sources and sinks at each boundary** alongside correlation IDs/hypotheses, explicitly noting unproven segments. Never fill gaps with an imagined "complete" trace.

### 5.2. Distinguishing Code Paths from HTTP Paths

A weakness can involve:

- **Code path:** controller -> service -> repository.
- **Runtime route:** HTTP `GET /api/orders/{id}` or GraphQL field.
- **Workflow path:** login -> select tenant -> access object -> export.
- **Deployment path:** gateway -> service A -> message bus -> service B.

**Paths** in this lesson's title mean more than source line sequences. Remediation needs to know **which callers, mechanisms, and assets** crossed trust boundaries.

## 6. Affected Assets: Do Not Merge Away Impact Boundaries

An **asset** can be an application, service, route, tenant, dataset, data class, account, business function, or owned infrastructure. One canonical issue can impact multiple assets with **different conditional severities**.

| Asset ID | Hypothetical asset | Exposure | Owner | Data/actions | Status |
| --- | --- | --- | --- | --- | --- |
| AS-01 | Orders API `/search` | Authenticated user | Orders team | Tenant A order data only | Confirmed path |
| AS-02 | Reports API `/export` | Support operator | Reporting team | Multi-order aggregate file | Needs verification |
| AS-03 | Admin dashboard `/filter` | Lab admin | Internal tools | Sensitive monitoring data | Untested |
| AS-04 | Legacy worker service | Internal queue | Platform team | Batch records | Out of current scope |

Even if **AS-01/AS-02/AS-03** merge into one issue, retain **owners for each remediation/test**, and record **AS-04** as an unauthorized dependency rather than marking it confirmed.

### 6.1. Per-Asset Severity Differs from Aggregate Severity

Suppose an unchecked data-read flaw occurs:

- A public endpoint returns only **already-public metadata**: lower impact.
- A support endpoint returns customer personal data: high impact.
- An admin endpoint exports multi-tenant data: potentially severe, yet rated only once **privileges/paths are verified or credibly modeled**.

Never take an **average severity** to lower issue priority. Better reporting keeps **per-occurrence/asset severity**, then presents **overall triage priority grounded in the most concerning evidence-backed case**, noting assumptions and reviewer. Unverified assets can carry **provisional impact** rather than being marked confirmed.

### 6.2. Owner and SLA Constraints

A shared-library fix may be coded by the **Platform team**, while API consumers are tested and deployed by **Orders/Reporting teams**. The canonical issue needs a **coordinating owner**, yet assets keep their **responsible owners, due dates, deployed versions, and acceptance criteria**.

Merging must never erase individual deadlines or create vague shared accountability while one team hasn't rolled out. Where policy sets environment/asset-specific SLAs, keep **SLA obligations** on occurrences/assets and report overdue items individually.

## 7. Fingerprints: Correlation Keys Are Not Security Verdicts

A **fingerprint** is a key helping recognize an occurrence or issue across scans. Tools may emit fingerprints, stable alert IDs, or properties used to derive keys. Yet even a seemingly "unique" key can suffer **semantic collisions**: two different root causes yielding identical fingerprint inputs, or one issue changing keys after refactoring.

### 7.1. Maintain Multiple Identity Types

| ID | Scope | Purpose |
| --- | --- | --- |
| **raw_alert_id** | One alert from one scan | Trace original output |
| **observation_key** | Same rule/target/variant across scan runs | Deduplicate pure repeats |
| **occurrence_id** | One specific path and asset | Preserve affected route/path |
| **candidate_cluster_id** | Similar alert group awaiting triage | Assist review without auto-closing |
| **canonical_issue_id** | One verified root cause/remediation unit | Primary ticket |
| **asset_id** | One owned inventory asset | Bound impact scope |
| **regression_test_id** | One specific test check | Verify each path/asset post-fix |

Store these IDs as **relations**, rather than collapsing everything into one fingerprint value. A **raw alert** can be reassigned to another canonical issue as evidence evolves; **raw IDs and audit history must stay intact**.

### 7.2. Fingerprint Components for SAST

| Attribute | Include? | Reason |
| --- | --- | --- |
| Repo/project identity | Yes | Matching path in two repos is not one instance |
| Tool + rule/query ID | Yes, to identify observation | Insufficient alone to merge root causes |
| Normalized file path | Useful | Path may change on move/refactor |
| Function/symbol/semantic location | Very useful | Resilient to line shifts |
| Sink type and callsite | Very useful | Separates bugs inside the same file |
| Source/taint flow signature | Useful when present | One sink can receive multiple sources |
| Commit SHA | Store as observation version | Putting it in a stable fingerprint breaks every commit |
| Line number | Metadata, never sole identity | Lines shift on formatting |
| Severity and confidence | **Never use as base identity** | Ratings can change while the issue stays identical |

For **Semgrep**, exact match fields and fingerprints depend on scan type/engine/format. For **CodeQL**, **SARIF fingerprints/partialFingerprints**, query IDs, locations, and code flows aid tracking. Never claim a specific field is universally present or invariant across all versions.

### 7.3. Fingerprint Components for DAST

| Attribute | Purpose | Pitfall |
| --- | --- | --- |
| App/service identity | Assign exact owner | Hostnames can share gateways |
| Environment/deploy version | Separate staging/prod and builds | Never proof of shared root cause |
| Protocol + method + route template | Correlate operations | GET and POST on same URL differ in controls |
| Parameter/field/message type | Separate input sources | Query vs. body have different policies |
| Rule/plugin ID | Identify alert type | Does not identify a single instance |
| Auth role/tenant/client | Separate privileges and assets | Never strip from evidence |
| Asset/resource type | Attach impact | Different path IDs can represent differently owned objects |
| Redacted request/response marker | Store evidence, not durable ID | Random secrets/tokens/IDs change |
| Redirect chain/workflow step | Separate business states | Missing login/MFA misleads conclusions |

**Do not normalize every numeric ID in URLs to `{id}` and treat all requests as one occurrence.** For instance, `/api/orders/101` by user A and `/api/orders/202` in tenant B share a route template yet test **two distinct authorization boundaries**; route normalization helps candidate grouping only, while **asset and authorization context** must be preserved.

## 8. Normalizing Data Without Losing Semantics

### 8.1. Bounded Canonicalization and Normalization

Helpful normalizations:

- Use **repository-relative paths** and standard separators to match files across Windows/Linux.
- For URLs, separate **scheme/host/port/path/query** rather than using substring matching.
- Record **route templates** from the actual router rather than guessing with brittle regexes.
- Record **method, content type, protocol, and auth context** separately.
- For SQL/DOM, capture **sink type** and **symbol** instead of line numbers alone.
- Attach **build/deployment, commit, tool version, and timestamp** as occurrence attributes.

Unsafe **normalization operations**:

| Operation | Why it corrupts meaning |
| --- | --- |
| Stripping all query parameters | The affected parameter may be the vulnerability source |
| Merging all HTTP methods | GET/read and POST/write carry different impacts |
| Removing tenant/role from records | Erases proof of crossing trust boundaries |
| Dropping hosts sharing an IP | Multiple apps/vhosts have different owners |
| Keeping only one of multiple source->sink traces | Loses callers/entrypoints needing fixes |
| Keeping only highest-severity finding, deleting the rest | Destroys evidence and scan history |
| Using code line numbers as sole key | Formatting creates fake "new" alerts or wrong merges |
| Scrubbing credentials "to stabilize URLs" after already logging them | Secrets already hit earlier pipelines; prevent logging at the source |

### 8.2. Example: Same Route Pattern, Different Authorization

~~~text
Request A:
  GET /api/orders/101
  actor=user-a-lab, tenant=A
  order=101, owner=user-a-lab
  expected=ALLOW

Request B:
  GET /api/orders/101
  actor=user-b-lab, tenant=A
  order=101, owner=user-a-lab
  expected=DENY unless shared

Request C:
  GET /api/orders/202
  actor=user-c-lab, tenant=B
  order=202, owner=user-c-lab
  expected=ALLOW
~~~

All three hit **GET /api/orders/{id}**, yet **B** is a BOLA test whereas A/C are distinct positive controls. If dashboards keep only "`GET /api/orders/{id} -> 200`", insufficient facts remain to tell whether authorization worked or failed.

## 9. Defining Merge Criteria with a Root-Cause Contract

Before merging multiple occurrences into one issue, triagers should write a **root-cause contract**:

~~~text
Canonical issue: SEC-LAB-204
Root cause:
  Shared QueryBuilder.whereCategory concatenates caller-controlled
  category values into SQL syntax.

Affected code location:
  module shared-query, function whereCategory, build abc123.

Known callers:
  Orders search, Reports export, Admin filter.

Required fix:
  Refactor builder to use bind parameters for values
  and an explicit allowlist for structural identifiers.

Acceptance:
  All recorded caller paths reject unsafe structure
  and valid searches/exports still work.
~~~

When a new alert arrives, ask: **does it depend on that exact `QueryBuilder.whereCategory`, and will the same fix resolve it?** If unsure, place it in a **candidate cluster** rather than auto-marking duplicate.

### 9.1. When One Remediation Unit Is Insufficient

One flaw may require multiple patches:

- Shared library gets patched.
- Two services bump dependencies and **deploy** the new version.
- One service has a local bypass needing a separate fix.
- One endpoint accepts input at a second sink.

You can maintain a **parent issue/campaign** with **child remediation tasks**, or split into **distinct canonical issues per real root cause** linked together. Choice depends on ownership, release processes, and SLAs; **never close a parent while any required asset remains unverified/unrolled**.

### 9.2. Merging Is Only a Relationship Change, Not Data Deletion

A proper merge must:

1. Record **source issue ID**, **target canonical issue ID**, and approver.
2. Retain all raw alert IDs and scan history.
3. Retain all occurrences, paths, assets, roles, methods, tenants, and tests.
4. Combine comments/evidence by **timestamp** without overwriting original metadata.
5. Never auto-mark **CONFIRMED** on occurrences still **NEEDS_VERIFICATION**.
6. Keep distinct asset owners and due dates when they differ.
7. Update ticket/PR/report links to point to the canonical issue.
8. Support **unmerge/split** with an audit trail.

## 10. Reading Semgrep, CodeQL, and ZAP Findings for Correlation

### 10.1. Semgrep: Matches and Taint Paths Have Distinct Meanings

A raw Semgrep finding might read:

~~~text
tool: Semgrep
rule_id: training.java.raw-query-review
file: src/main/java/lab/QueryBuilder.java
line: 88
message: Request-derived data used in query construction
severity: WARNING
scan_commit: abc123
~~~

**WARNING is rule metadata**, not automatically "Medium business risk". A pattern rule may match just one function, whereas a taint rule may produce source->sink traces depending on engine/configuration. Do not merge every finding from **training.java.raw-query-review**; each callsite/path needs its own occurrence until root cause is proven.

### 10.2. CodeQL: Queries, Locations, and Code Flows

CodeQL may output a path:

~~~text
rule/query: java/example-sql-injection
source: ReportsController.export(filter)
propagation: ReportService.compose(filter)
sink: QueryBuilder.whereCategory(filter)
location: QueryBuilder.java:88
commit: abc123
~~~

If Semgrep flags **line 88** while CodeQL traces **ReportsController -> QueryBuilder**, that is **related evidence**. Yet a path from **OrdersController** may also exist and must be stored separately because roles and assets differ. Query precision/metadata do not replace team verification status.

### 10.3. ZAP: HTTP Evidence Can Verify Callers

ZAP may observe:

~~~text
alert_plugin: training-example-id
request: GET /api/orders/search?q=<lab-input>
response: HTTP 500 with sanitized error marker
context: orders-user-lab, tenant A
environment: staging build abc123
~~~

**HTTP 500 does not automatically prove SQL injection**; it could be another validation exception. A CodeQL path and ZAP response on the same endpoint **are insufficient to merge as a confirmed root cause** without proving the behavior stems from that sink. DAST needs **controls and authorized code/log inspection**, without running real-data exploitation.

### 10.4. SAST and DAST May Target Different Builds

~~~text
Semgrep build commit:  abc123
CodeQL build commit:   abc123
ZAP staging image:     build-previous-xyz
~~~

If code was fixed in **abc123** while staging still runs **xyz**, DAST may still observe the old flaw. Do not count this alert as a regression in new code without checking **image digest/deploy version**. Conversely, never close a runtime issue merely because a patch merged without deploying.

## 11. Correlation Matrix: What Matches, What Remains Missing

| Observation A | Observation B | Likely relationship | Additional evidence needed |
| --- | --- | --- | --- |
| Semgrep matches `QueryBuilder.java:88` | CodeQL traces to `QueryBuilder.java:88` | Potentially same sink/root cause | Open code, check exact expression and build |
| CodeQL traces from Orders API | CodeQL traces from Reports API | Shared helper, different entry/asset | Check helper/version, ownership, both paths |
| ZAP SQLi heuristic on Orders search | CodeQL trace from Orders search | Potentially same issue | Positive/negative fixtures, response/log correlation |
| ZAP 2 alerts same URL/param across two scans | Same plugin/rule and preconditions | Exact repeat candidate | Compare build, identity, request markers, rule version |
| ZAP reports XSS in comment UI | Semgrep reports `innerHTML` in admin UI | Potentially same stored input | Prove data passes storage to that exact renderer |
| ZAP reports 403 on endpoint A | CodeQL flags missing object guard on A | Potentially unrelated | Inspect role, fixture, whether 403 fired before object check |
| Two findings share CWE across two services | No shared component | Related weakness class only | Separate issues/owners to remediate |
| Two alerts rated High severity | No path evidence | Insufficient to merge | Find root cause and assets |

**CWE and severity help filter queues; they are not root-cause identity keys.**

## 12. Proposed Schema: Canonical Issue, Occurrences, and Assets

This YAML example is **strictly a teaching data model**, not an official export format from Semgrep, CodeQL, ZAP, or any internal repository schema:

~~~yaml
canonical_issue:
  id: SEC-LAB-204
  title: Unsafe SQL query construction in shared QueryBuilder
  root_cause:
    component: shared-query
    symbol: QueryBuilder.whereCategory
    confirmed: true
    description: Caller-controlled value enters SQL syntax
  coordination:
    owner: platform-lab
    status: REMEDIATION_IN_PROGRESS
    overall_priority: HIGH_PROVISIONAL
  occurrences:
    - id: OCC-001
      entrypoint: GET /api/orders/search
      service: orders-api-lab
      code_path_id: PATH-ORDERS-01
      asset_ids: [AS-ORDERS-A]
      verification: CONFIRMED
      test_ids: [REG-ORDERS-01, REG-ORDERS-02]
    - id: OCC-002
      entrypoint: POST /api/reports/export
      service: reports-api-lab
      code_path_id: PATH-REPORTS-01
      asset_ids: [AS-REPORTS]
      verification: NEEDS_VERIFICATION
      test_ids: [REG-REPORTS-01]
  raw_observations:
    - id: RAW-SEMGREP-008
      occurrence_id: OCC-001
    - id: RAW-CODEQL-010
      occurrence_id: OCC-001
    - id: RAW-CODEQL-011
      occurrence_id: OCC-002
    - id: RAW-ZAP-003
      occurrence_id: OCC-001
  affected_assets:
    - id: AS-ORDERS-A
      owner: orders-lab
      classification: synthetic-order-data
      risk_assessment: HIGH_IN_TEST_SCOPE
    - id: AS-REPORTS
      owner: reporting-lab
      classification: synthetic-report-export
      risk_assessment: NOT_YET_VERIFIED
  audit:
    merged_by: appsec-lab-reviewer
    merge_reason: Same reviewed builder and patch unit
    merge_time: recorded-by-workflow
~~~

The **confirmed: true** field on `root_cause` reflects evidence from **OCC-001**, and does not mean **OCC-002** is verified; thus occurrence 2 stays **NEEDS_VERIFICATION**. Similarly, **overall_priority** is a sorting cue needing owner review, not a substitute for per-asset risk assessment.

### 12.1. Required Fields to Preserve Lineage

Beyond the summary schema, real systems should store:

| Entity | Key fields |
| --- | --- |
| Raw observation | Tool, rule, scan ID, timestamp, original severity/confidence, raw evidence reference |
| Path | source, propagation, sink, guard, code location, commit, limitations |
| Runtime observation | URL, method, sanitized request/response, auth identity, role, tenant, workflow state |
| Asset | Stable asset ID, service, owner, classification, exposure, environment |
| Occurrence | Root-cause link, path IDs, asset IDs, verification state, test coverage |
| Canonical issue | Root-cause contract, coordinating owner, remediation plan, overall priority |
| Audit | Old/new canonical links, actor, reason, timestamp, evidence and rollback pointers |

**Original evidence may contain secrets**, so store it only in an appropriately access-controlled security store; general dashboards should show **redacted** copies without copying Authorization headers, session cookies, keys, or PII.

## 13. Correlation Algorithm: Auto-Suggest, Verify Before Merging

A pipeline can cut manual repetition, yet should separate **exact technical dedup** from **root-cause equivalence decisions**.

### 13.1. Proposed Steps

~~~mermaid
flowchart TD
    A["Ingest raw alerts and scan metadata"] --> B["Validate schema, scan health, scope"]
    B --> C["Store immutable raw observation and redacted evidence"]
    C --> D["Compute observation key and detect exact repeats"]
    D --> E["Generate candidate clusters: code sink / endpoint / component"]
    E --> F["Triage: root cause, guards, assets, deployment, owner"]
    F --> G{"Same root cause and remediation?"}
    G -->|Evidenced| H["Merge link into canonical issue"]
    G -->|No| I["Separate issue or related-link"]
    G -->|Insufficient| J["Pending relation, keep occurrences"]
    H --> K["Update paths/assets/tests/owner/priority"]
    I --> K
    J --> K
    K --> L["Audit, reports, and CI/CD gates"]
~~~

**Principle:** a raw alert never disappears because of correlation. Only **relations pointing to a canonical issue** and dashboard grouping views change.

### 13.2. Two-Tier Separation Pseudocode

~~~python
# WORKFLOW PSEUDOCODE, not a runnable repository script.

def ingest(alert, scan_context):
    validate_scan_context(scan_context)
    raw_id = store_immutable_raw_observation(
        redact(alert), scan_context
    )
    key = compute_observation_key(alert, scan_context)
    occurrence = get_or_create_occurrence(key, alert, scan_context)
    link_raw_to_occurrence(raw_id, occurrence.id)

    candidates = find_related_canonical_issues(
        component=alert.component,
        sink=alert.sink,
        route=alert.route,
        weakness_category=alert.category,
    )

    # Candidates are for reviewer inspection only; never auto-merge by CWE/rule.
    queue_review(occurrence.id, candidates)
    return occurrence.id

def approve_merge(occurrence_id, canonical_id, reviewer, evidence):
    issue = load_canonical_issue(canonical_id)
    occ = load_occurrence(occurrence_id)

    assert reviewer_is_authorized(reviewer)
    assert evidence.supports_same_root_cause(occ, issue)
    assert evidence.supports_shared_remediation_unit(occ, issue)
    assert paths_and_assets_are_preserved(occ, issue)

    record_audit_before_change(occ, issue, reviewer, evidence)
    link_occurrence_to_canonical(occ, issue)
    recalculate_coverage_and_owner_obligations(issue)
~~~

**Do not treat this as executable code**: functions express responsibilities without defining databases or authorization. Even if a tool uses **machine learning or similarity scores**, outputs remain **candidates**; merging security findings requires rules and auditing, especially when SLAs and ownership shift.

### 13.3. Exact Repeats Should Be Stable Without "Erasing History"

Suppose a Semgrep rule flags the same callsite across three PRs:

~~~text
PR-1: RAW-001 -> OCC-001
PR-2: RAW-013 -> OCC-001
PR-3: RAW-027 -> OCC-001
~~~

If risk-relevant code did not change, they can be **the same occurrence repeating over time**, yet keep **first seen, last seen, scan run, rule version, build**. If PR-3 refactors logic safely yet the scanner still fires, the occurrence can shift to **FP in the new build** or require comparison; never inherit an old build's confirmed state blindly across all future commits.

### 13.4. Fingerprints "Changing" After Refactoring

Refactoring **QueryBuilder.java:88** to **QueryService.java:130** may cause a tool to emit a new fingerprint while the root cause stays. To handle this:

- Compare **symbol identity**, callsite/taint path, and commit history where authorized.
- Inspect actual code changes and behavior, not just file lines.
- If root cause matches, add an **alias/lineage** to the occurrence/canonical issue.
- If refactoring fixed the old root cause yet introduced another bug, **create a distinct issue** instead of linking merely over a similar helper name.
- Never delete old issue history to fake "0 new findings" metrics.

## 14. Limits of Hash and Similarity Matching

### 14.1. A Strong Hash Can Still Represent the Wrong Key

Example:

~~~text
hash(rule_id + file_path + line_number)
~~~

That hash stays stable only while **rule/path/line never move**. Inserting one line above shifts the key; a file with **two input sources reaching the same sink** collapses into one key due to sharing a line; identical file paths across two repos collide without a project ID. Hash collision resistance **cannot fix a poorly chosen key design**.

### 14.2. Practical Fingerprint Design Rules

1. Version the **fingerprint algorithm** and keep raw inputs for recomputation.
2. Include **asset/project/service identity** before narrowing context.
3. Keep **observation keys** distinct from **root-cause identity**.
4. Use **semantic code locations** when available; fall back to path/line with lower confidence.
5. For DAST, never drop **method, parameter, protocol, or tenant context**.
6. Never let **severity/risk confidence** mutate identity.
7. When collisions or key shifts occur, provide **relink/split** workflows.
8. Test the algorithm against **positive/negative** fixtures and refactoring regressions.

### 14.3. When High Similarity Scores Must Still Split

Two endpoints both involve **CWE-79** and one frontend framework:

~~~text
Occurrence A:
  user profile -> React component dangerouslySetInnerHTML

Occurrence B:
  admin report template -> server-side raw HTML renderer
~~~

CWE names, XSS descriptions, and even UI components may look alike; yet if they need **two fixes and two owners**, they should be **two canonical issues** or two child issues separating accountability, never auto-merged. You may link them as "same vulnerability class" for campaigns or rule tuning.

## 15. Per-Occurrence Triage Status

One canonical issue may contain:

| Occurrence | Source/sink/asset | Verification | Remediation |
| --- | --- | --- | --- |
| OCC-001 | Orders search, query builder, orders data | **CONFIRMED** | Fix staged |
| OCC-002 | Reports export, query builder, report dataset | **NEEDS_VERIFICATION** | Pending reviewer |
| OCC-003 | Admin filter, query builder, admin UI | **BLOCKED** (missing test account) | Pending access |
| OCC-004 | Old test fixture, undeployed | **FALSE_POSITIVE** for production hypothesis | No product fix |

Do not mark every occurrence **CONFIRMED** merely because OCC-001 was verified. If OCC-004 is FP, it may be **pattern-related** yet is not a real affected asset. Display it as:

~~~text
Canonical issue SEC-LAB-204:
  Root cause: confirmed in shared library
  Affected paths confirmed: 1
  Related paths requiring verification: 1
  Blocked paths: 1
  Not affected / FP observations: 1
  Overall remediation status: IN_PROGRESS
~~~

### 15.1. Duplicate Is Not a Verification Status Replacing TP/FP

A raw alert might read:

~~~text
Relation: DUPLICATE_OF SEC-LAB-204
Original finding hypothesis: Possible SQL injection
Verification of OCC-002: NEEDS_VERIFICATION
Remediation: Pending deployment
~~~

**DUPLICATE_OF** expresses a tracking relation, not whether the hypothesis is true or false. If an issue tracker has a single status field, design **separate labels/associations** so verification status isn't lost upon marking duplicate.

### 15.2. Risks of Merging an FP Finding into a TP Issue

If a rule flags SQLi in a **test helper safely using query binding**, while CodeQL flags real SQLi in a **shared builder**, merging both without per-occurrence distinction can mislead readers into:

- Thinking the test helper is also vulnerable.
- Overcounting affected assets.
- Expecting the patch to modify unrelated test code.
- Missing the chance to **tune the rule** for false alarms.

Better: store the **FP observation with rationale** and link it as a **related finding** (or an occurrence with explicit status if schema supports it); exclude FPs from confirmed affected-asset lists.

## 16. State Transitions, Merges, and Splits Must Be Audited

### 16.1. Lifecycle of an Issue with Linked Occurrences

~~~mermaid
flowchart LR
    A["NEW observations"] --> B["Candidate correlation"]
    B --> C["Reviewer approves root-cause merge"]
    C --> D["Canonical issue + linked occurrences"]
    D --> E["Per-asset remediation and regression"]
    E --> F{"All required paths verified?"}
    F -->|Not yet| G["Keep open / partial rollout"]
    F -->|Yes| H["FIX_VERIFIED / close per policy"]
    D --> I["New evidence invalidates merge"]
    I --> J["SPLIT / RELINK + audit"]
    J --> B
~~~

### 16.2. When Splitting Is Required

Triggers include:

- Discovering an **independent sink** untouched by the shared patch.
- One occurrence turns out **FP** unlike confirmed paths.
- Ownership/deployment splits into **asynchronous service releases**.
- Code edits give two branches **different root causes**.
- Auth/tenant differences reveal **two independent controls**.
- One path passes verification while another remains exploitable via another mechanism.

**Splitting must not erase merge history.** Retain **old canonical -> new canonicals** mappings, reviewer decisions, and transferred test/asset states.

### 16.3. Audit Event Sample

~~~json
{
  "eventType": "FINDING_RELATION_CHANGED",
  "when": "2026-12-07T10:00:00Z",
  "actor": "appsec-lab-reviewer",
  "observationIds": ["RAW-008", "RAW-011"],
  "oldCanonicalIssue": "SEC-LAB-204",
  "newCanonicalIssue": "SEC-LAB-219",
  "reason": "Different sink and independent remediation",
  "pathIds": ["PATH-REPORTS-02"],
  "assetIds": ["AS-REPORTS"],
  "reviewEvidence": "redacted-internal-evidence-reference"
}
~~~

This is an **illustrative record**, not a standard event schema or real historical event. Timestamps and actors are examples. Real systems need **merge/split** authorization controls, immutable audit trails per policy, and protections against merge races during concurrent triage.

## 17. Operational Workflow: From Alert Intake to Closure

### 17.1. A Practical Workflow

1. **Ingest:** collect raw outputs and verify tools finished cleanly on the right build/scope.
2. **Normalize:** extract tool IDs, fingerprints, code locations/HTTP context, assets, and redacted evidence.
3. **Group exact repeats:** link repeated observations while keeping scan runs.
4. **Generate candidate clusters:** by component, sink, endpoint, rule class; do not auto-merge.
5. **Triage root cause:** review sources/guards/deployments and run controlled lab tests.
6. **Approve merge:** write root-cause contract and remediation unit, authorized reviewer, audit log.
7. **Preserve occurrences:** retain source->sink, assets, roles, tenants, endpoints/builds, and per-occurrence status.
8. **Prioritize:** weigh per-asset severity, exposure, confidence, business owner, and SLA policy.
9. **Assign owners:** one coordinating owner plus responsible owners for each deployable asset.
10. **Remediate:** code/config changes, dependency updates, planned per-service deployments.
11. **Regression:** verify every occurrence and path in authorized environments.
12. **Close/reopen:** close only when all criteria pass; reopen/split if new evidence emerges.

### 17.2. Closure Acceptance Criteria

| Criterion | Meaning |
| --- | --- |
| Root cause fixed | Code/config altered at exact flaw point |
| Build deployed | Fixed version actually runs on affected assets |
| All **confirmed occurrences** pass regression | No endpoint/role/tenant forgotten |
| **Needs verification** occurrences handled per policy | Not silently marked fixed |
| In-scope remediation assets verified | Owners confirm affected data/paths covered |
| Valid suppression/risk acceptance | Rationale, owner, expiry exist for remaining risks |
| New alerts checked against existing root cause | No missed regressions or new bugs |
| DAST data cleanup verified | No impactful test payloads left in lab environment |
| Complete audit and reporting | Traceable from issue down to raw findings and paths |

**"Shared library fix merged" does not equal "all consumers fixed."** If service B has not upgraded the dependency or deployed yet, keep the issue open or retain outstanding child tasks/obligations.

## 18. Case Study A — One SQLi Root Cause, Three Entrypoints, Three Assets

### 18.1. Lab Context

A hypothetical repository contains a **shared SQL query builder** and three callers:

~~~text
Service orders-api-lab:
  GET /lab/orders/search?q=...
  Actor: user-a-lab
  Asset: synthetic orders of tenant A

Service reporting-api-lab:
  POST /lab/reports/export
  Actor: support-operator-lab
  Asset: synthetic report archive

Service admin-api-lab:
  GET /lab/admin/filter?q=...
  Actor: admin-lab
  Asset: synthetic moderation/report metadata

Shared code:
  QueryBuilder.whereCategory(input)
~~~

**Safety bounds:** all three endpoints exist solely in the lab model; never touch real data, generate reports sent to real recipients, or query unauthorized DBs.

### 18.2. Received Alerts

| Raw ID | Tool | Observation | Status at intake |
| --- | --- | --- | --- |
| RAW-001 | Semgrep | SQL string concat in `QueryBuilder.java:88` | New |
| RAW-002 | CodeQL | `OrdersController` -> `QueryBuilder.java:88` | New |
| RAW-003 | CodeQL | `ReportingController` -> `QueryBuilder.java:88` | New |
| RAW-004 | CodeQL | `AdminController` -> `QueryBuilder.java:88` | New |
| RAW-005 | ZAP | Search route returned SQL heuristic error | New |
| RAW-006 | ZAP | Reports export returned HTTP 500 | New |

**RAW-005/006 do not yet prove SQL injection**, as validation or other business errors could trigger them. **RAW-002/003/004** show three call paths reaching the same sink per analysis models. **RAW-001** matches only the sink/source pattern without explaining all contexts.

### 18.3. Creating a Canonical Issue Without Losing Paths

After code review, the team confirms **QueryBuilder.whereCategory** lacks bind parameters for input values in the lab build. Plan:

~~~text
SEC-LAB-SQL-01 (canonical issue)
Root cause:
  Shared QueryBuilder concatenates untrusted value into SQL syntax.

Occurrences:
  OCC-ORDERS:
    path: OrdersController -> SearchService -> QueryBuilder
    asset: AS-ORDERS
    status: CONFIRMED after controlled lab test

  OCC-REPORTS:
    path: ReportsController -> ExportService -> QueryBuilder
    asset: AS-REPORTS
    status: NEEDS_VERIFICATION

  OCC-ADMIN:
    path: AdminController -> FilterService -> QueryBuilder
    asset: AS-ADMIN
    status: UNTESTED (admin lab account pending)
~~~

The issue may be **prioritized High** based on OCC-ORDERS's verified risk context, yet **must not claim** Reports/Admin were exploited. Teams must still prepare **per-caller regressions**.

### 18.4. Remediation and Retesting

~~~java
// Safer example for data values inside an SQL query:
String sql = "SELECT id FROM orders WHERE category = ?";
try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setString(1, category);
    return stmt.executeQuery();
}
~~~

Verify **binding inside the actual shared helper**, rather than patching a single test query in a controller. If one caller passes user-controlled **ORDER BY columns**, enforce a separate **identifier allowlist**; that may represent a **distinct root cause** despite sharing `QueryBuilder`.

| Path | Positive regression | Negative/security regression | Accountability |
| --- | --- | --- | --- |
| Orders search | Valid category returns right fixture data | Input cannot alter SQL structure | Orders team |
| Reports export | Authorized test export returns permitted data | Filter cannot inject syntax; no external file egress | Reporting team |
| Admin filter | Lab admin filters by role/tenant properly | Bypasses unsafe query execution; other roles denied | Admin tools |

**Never close SEC-LAB-SQL-01** if only the Orders service deployed the patch while Reports still runs the old library. Record **partial remediation** and separate child tasks.

## 19. Case Study B — Same ZAP Rule, Different Flaws and Assets

### 19.1. Two Routes Sharing One Plugin ID

~~~text
ZAP alert #1:
  plugin_id: example-open-redirect
  URL: /login?next=...
  role: anonymous -> user-lab
  destination: lab receiver outside app allowlist
  policy: internal routes only after login

ZAP alert #2:
  plugin_id: example-open-redirect
  URL: /partner?partnerId=docs
  role: authenticated
  destination: registered partner docs
  policy: approved partner
~~~

Both alerts may share plugin ID, hostname, and risk level, yet:

- **#1** can be a **confirmed open redirect** if input alters the host against policy with lab browser evidence.
- **#2** may **not be a bug** because redirecting to a registered partner is intended behavior.

Merging by **plugin ID + hostname** could cause dashboards to:

1. Mark both **CONFIRMED**, exaggerating bug counts.
2. Mark both **FP**, masking post-login open redirect.
3. Send a bogus fix request to the partner team.

**Right approach:** place in a "redirect behavior" candidate cluster, then post-triage retain a **canonical issue for login redirect**; close the partner alert as FP/intended behavior with separate policy evidence. Both findings retain raw IDs and redacted requests/responses.

### 19.2. Separating Route from Asset

One URL can serve multiple tenants:

~~~text
GET /lab/continue?page=help
  tenant A: internal routes only, host app-A
  tenant B: registered approved host help-B
~~~

If tenant policies differ, "matching route" is insufficient to merge remediation. Record **tenant config, host allowlists, roles, builds, and expected destinations**; do not force one verdict across all tenants.

## 20. Case Study C — BOLA on the Same Endpoint, Multiple Objects and Roles

### 20.1. Authorization Test Matrix

Suppose:

~~~text
User A, tenant A -> order A1
User B, tenant A -> order B1
User C, tenant B -> order C1
Admin D, tenant A -> bounded admin rights
API: GET /lab/orders/{id}
~~~

Probes:

| Test | Actor | Object | Expected | Indicator if wrong |
| --- | --- | --- | --- | --- |
| T1 | User A | A1 | Allow | Positive control |
| T2 | User B | A1 | Deny unless shared | Same-tenant BOLA |
| T3 | User C | A1 | Deny | Cross-tenant BOLA |
| T4 | Admin D | A1 | Per defined admin rights | Not necessarily a bug if policy permits |
| T5 | User B | B1 | Allow | Another positive control |

If both T2 and T3 return A1's private data against policy, they may share the root cause **loadById lacks owner/tenant scoping**. Still keep **cross-user** and **cross-tenant** as two occurrences/test cases; severity, impact, and owners can still differ.

### 20.2. Do Not Merge Mechanically by Status Code

Two requests both returning **200** might be:

- One body returning **real order A1** without permission.
- One body returning an **error object** wrapped in 200 per contract.
- One body returning a **public summary** viewable by anyone.
- One response served from **cache** or a **mock**.

Only merge into confirmed BOLA with **data/side-effect evidence** and matching **actor/object policies**. If user B holds sharing permission on order A1, T2 is not a violation; never use T3 to "prove" T2.

### 20.3. One Patch, Multiple Assertions

Example service-layer fix:

~~~java
public OrderView getOrder(String id, Principal principal) {
    Order order = repository.findById(id)
        .orElseThrow(() -> new NotFoundException("order"));
    authorizationPolicy.assertCanRead(principal, order);
    return mapper.toView(order);
}
~~~

This is **illustrative code**, not automatically sufficient for every system; verify `assertCanRead` covers user/tenant/share/role, no alternate routes bypass the guard, and avoid TOCTOU when operations mutate state. Post-fix, run **T1–T5**, not just one GET returning 403.

## 21. Case Study D — One Library CVE Across Multiple Services

A published CVE in a library appears across multiple images:

~~~text
service-a image v1: dependency vulnerable version X
service-b image v2: dependency vulnerable version X
service-c image v1: dependency patched version Y
~~~

Findings share the **CVE**, yet:

- **service-a** exposes an internet-facing API.
- **service-b** is an internal worker reading queue inputs.
- **service-c** may be a **false positive** if the scanner read an old manifest while the deployed image is already patched.

**A CVE does not identify a deployment.** Teams may open a CVE-wide **vulnerability campaign**, while **service occurrences** retain distinct image digests, dependency versions, exposure, reachability, owners, patches/deployments, and priorities.

### 21.1. Separating Campaign from Remediation Issues

~~~mermaid
flowchart TD
    V["Campaign: CVE-EXAMPLE"] --> A["Service A remediation issue"]
    V --> B["Service B remediation issue"]
    V --> C["Service C evidence review"]
    A --> AA["Asset A: external API"]
    B --> BB["Asset B: internal worker"]
    C --> CC["Asset C: patched image verification"]
~~~

This pattern avoids **closing the entire campaign** when only service A upgrades, or **assigning uniform severity** regardless of how each service uses the library. When all services share a base image and single rollout, one canonical parent with child deployment tasks can work while keeping per-service obligations visible.

## 22. Case Study E — Stored XSS and Multi-Service Data Flows

User content may travel:

~~~text
POST /lab/comments
  -> comments-db
  -> outbox event
  -> search index
  -> moderator web dashboard
  -> HTML template / DOM renderer
~~~

Alerts:

| Source | Alert | Observed path |
| --- | --- | --- |
| Semgrep backend | User comment stored in DB | Request -> repository |
| CodeQL frontend | API response flows to `innerHTML` | GET dashboard -> DOM sink |
| ZAP | Browser spots marker on dashboard | HTTP/browser render |
| Test harness | Verifies benign JS signal in lab browser | Stored value -> execution |

Do not stitch all evidence into **one continuous trace** merely because the same marker appeared; confirm **the created record's data actually flows through event/index/API to the DOM sink**, especially when caches or other data sources exist.

### 22.1. Proper Merging Can Span Multiple Render Paths

Suppose the same comment reaches:

- User page using safe `textContent`.
- Moderator page using unguarded `innerHTML`.
- HTML export page using a different server-side renderer.

Same source, **different sinks**. If one shared patch **enforces a verified sanitizer at a shared rendering layer** across views, it can be one remediation unit; if two independent renderers need separate fixes, split canonical issues or manage independent child tasks. Retain **path-specific verification**: a safe user page does not refute the moderator bug.

### 22.2. Cleanup Is a Triage Responsibility

Stored XSS testing can leave data in DBs/indexes/queues/caches. Dedup may collapse 10 alerts into one issue, yet **never forget 10 test records/fixtures** if created separately.

~~~text
Issue: SEC-LAB-XSS-07
Raw alerts: 10
Test records created: 6
Cleaned and verified: 5
Pending index cleanup: 1
Finding verification: CONFIRMED
Test-run cleanup: PARTIAL
~~~

**Never mark "run completed"** while payloads could still render in another lab browser post-scan. Track cleanup IDs separately with an owner, never letting dedup erase test-data manifests.

## 23. Post-Merge Prioritization Table

### 23.1. Data to Place Side by Side

| Canonical issue | Raw count | Occurrence count | Assets | Severity/impact | Verification | Remediation |
| --- | ---: | ---: | --- | --- | --- | --- |
| SEC-LAB-SQL-01 | 6 | 3 | Orders, Reports, Admin | Confirmed High on Orders; rest provisional | 1 confirmed, 1 pending, 1 blocked | Shared patch pending rollout |
| SEC-LAB-REDIR-02 | 3 | 2 | Login, Partner | Medium/high per context | 1 confirmed, 1 FP | Login route mapping needed |
| SEC-LAB-BOLA-03 | 5 | 2 | Orders tenant A/B | High if cross-tenant verified | 2 confirmed | Authz fix in progress |
| SEC-LAB-XSS-07 | 10 | 3 | Comments, Moderator, Export | High on moderator, export pending | 1 confirmed, 2 pending | Renderer fix + cleanup |

Counts are **illustrative**, not real data. An issue with **one raw alert** hitting sensitive data can outrank an issue with **ten low-impact alerts**. **Raw count is neither severity, confidence, nor exploitation probability.**

### 23.2. Never Downgrade Severity by Merging

Mistake:

~~~text
Before merge:
  Finding A: High
  Finding B: Medium
  Finding C: Low
After merge:
  Average severity = Medium -> release allowed
~~~

Better approach:

~~~text
After merge:
  Overall priority: High, based on confirmed path A and related asset.
  Occurrence A: High / Confirmed
  Occurrence B: Medium provisional / Needs verification
  Occurrence C: Low / Confirmed, separate asset
  Notes: Do not average down asset A's risk.
~~~

If one reviewed occurrence turns out FP, exclude it from **confirmed affected assets** and never let its rating raise or lower the issue blindly.

### 23.3. Never Multiply Severity by Occurrence Count

Ten URLs hitting one sink do not magically yield 10x impact. Yet multiple entrypoints can **widen attack surface**, affected users, or likelihood of encountering the bug. Evaluate **actual data and privileges** per asset rather than blindly multiplying **severity x count**.

## 24. Integrating Dedup into CI/CD Without Creating "False Greens"

### 24.1. Pipeline Stages

| Stage | Task | Control criteria |
| --- | --- | --- |
| **Preflight** | Verify repo/commit, image/build, targets, rules, auth, and scope | Never scan wrong target; never hide scanner errors |
| **SAST ingest** | Receive Semgrep/CodeQL JSON/SARIF, ruleset/tool versions | Preserve raw source/sink locations and parse diagnostics |
| **DAST ingest** | Receive ZAP alerts, HTTP evidence, role/tenant, scan health | Redact secrets, log coverage and app build |
| **Observation correlation** | Compute observation keys, collapse exact repeats | Never delete raw history |
| **Candidate clustering** | Group by sink/component/route/weakness | Never auto-mark confirmed duplicate |
| **Triage gate** | Review root cause, assets, and verification | Merging requires evidence/owner |
| **Canonical issue sync** | Create/link issues, retain occurrence relations | Never lose paths/assets/SLAs |
| **Regression** | Run tests per affected path and asset | Never pass while required occurrence stays untested |
| **Cleanup/report** | Clean DAST fixtures, report counts and limits | Never close if cleanup/scan health failed |

### 24.2. Pipeline Diagram

~~~mermaid
flowchart TD
    A["Commit/deploy/scheduled scan"] --> B["Preflight: tool, auth, scope, and build"]
    B --> C{"Scan healthy?"}
    C -->|No| X["SCAN_FAILURE / PARTIAL_COVERAGE"]
    C -->|Yes| D["Semgrep + CodeQL + ZAP raw results"]
    D --> E["Store raw evidence and versioned fingerprints"]
    E --> F["Exact repeats + related candidates"]
    F --> G["Root-cause triage / owner approval"]
    G --> H["Canonical issues and occurrences/assets"]
    H --> I{"Required paths verified post-fix?"}
    I -->|No| J["Keep open / hold per policy"]
    I -->|Yes| K["Verify cleanup + publish complete report"]
~~~

### 24.3. Illustrative Policy YAML (Not Directly Runnable)

~~~yaml
# Internal governance template, NOT GitHub Actions/ZAP config YAML.
security_finding_correlation:
  preflight:
    require_valid_app_build: true
    require_scanner_health: true
    require_dast_auth_context: true
    require_target_inventory_and_coverage: true
  ingest:
    preserve_raw_observation: true
    redact_secret_evidence: true
    store_tool_rule_and_fingerprint_versions: true
    store_code_and_deploy_identity: true
  correlation:
    allow_exact_repeat_grouping: true
    propose_related_clusters: true
    root_cause_merge_requires_review: true
    do_not_merge_on_cwe_or_severity_alone: true
    preserve_source_to_sink_paths: true
    preserve_endpoint_method_role_and_tenant: true
    preserve_affected_assets_and_owners: true
    keep_merge_split_audit: true
  remediation:
    require_owner_for_each_affected_asset: true
    require_regression_for_each_confirmed_path: true
    forbid_automatic_status_propagation_to_untested_paths: true
    require_deployment_verification: true
  gate:
    fail_on_unaccepted_confirmed_policy_violation: true
    hold_unreviewed_high_risk_alerts_when_policy_requires: true
    fail_on_required_scan_or_coverage_failure: true
    fail_on_required_dast_cleanup_failure: true
    do_not_treat_duplicates_as_removed_evidence: true
~~~

**These fields describe control goals only.** Real implementation requires pipeline scripts, issue tracker APIs, secret stores, artifact ACLs, approved asset inventories, and reviewer workflows. Never claim controls are enforced merely because a YAML policy was written.

### 24.4. CI Outcomes to Distinguish

| Outcome | Meaning |
| --- | --- |
| **PASS_WITH_COVERAGE** | Mandatory checks finished; issues/occurrences satisfy gate, cleanup passed |
| **SECURITY_FAIL** | Confirmed policy violation unmitigated and lacking valid exception |
| **NEEDS_TRIAGE / HOLD** | High-potential-risk alert lacks sufficient evidence; awaiting authority |
| **SCAN_FAILURE** | Tool/parser/database/auth errored; output unfit to pass |
| **PARTIAL_COVERAGE** | Required paths/roles/assets not fully scanned |
| **MERGE_REVIEW_REQUIRED** | Candidate cluster lacks proof of single root cause |
| **FIX_PENDING_DEPLOY** | Patch exists in source, yet asset still runs old build |
| **CLEANUP_FAIL** | Test data may still leave side effects post-DAST |

Never convert **SCAN_FAILURE** into "0 new findings", and never treat **shrinking duplicate counts** as "reduced security risk" without actual remediation.

## 25. Testing the Quality of Deduplication Logic

A deduplication system also needs **unit tests and regression fixtures**, just like any security library.

### 25.1. Positive Fixtures

| Test | Input | Expected |
| --- | --- | --- |
| D1 | Same Semgrep finding across two scans, same callsite and semantic path | Exact repeat linked to one occurrence; both scan runs kept |
| D2 | Semgrep match and CodeQL path to one sink with reviewed root cause | Candidate -> reviewer-approved canonical link |
| D3 | Two endpoints calling same buggy helper with single patch unit | One canonical issue, two path IDs and assets |
| D4 | Line shifts from formatting while symbol and flow stay identical | Relinked after review, no bogus new issue |
| D5 | Code fixed, yet one consumer hasn't deployed | Canonical retains outstanding asset |

### 25.2. Important Negative Fixtures

| Test | Input | Expected |
| --- | --- | --- |
| N1 | Two SQLi sharing CWE yet different sinks/modules | Do not auto-merge root causes |
| N2 | Two ZAP alerts sharing plugin ID yet different endpoints and policies | Candidate group only |
| N3 | Same route template, different actor and tenant, with BOLA test | Never strip actor/asset context |
| N4 | One occurrence TP, another occurrence FP | Never copy verification status |
| N5 | Identical hash due to key missing repo ID | Reject false cross-project exact dedup |
| N6 | A similar to B, B similar to C, yet A differs from C | Never merge via false transitivity |
| N7 | Old staging build and new source branch | Never mark fix verified from source alone |
| N8 | Reviewed High risk with time-bounded suppression, new asset appears | Never auto-apply old suppression out of scope |
| N9 | Unauthenticated DAST scan returning all 401s | Never treat 0 alerts as PASS |
| N10 | Merge drops an asset/test association | Integrity check fails |

### 25.3. Checking Path/Asset Set Invariants

An invariant to enforce: **every evidenced path and asset before merging must remain reachable after merging**, whether on the canonical issue, child issues, or related links with explicit statuses.

~~~python
# Assertion pseudocode, not a directly runnable script.
before_path_ids = collect_path_ids(source_issues)
before_asset_ids = collect_asset_ids(source_issues)
before_raw_ids = collect_raw_observation_ids(source_issues)

merged = approve_and_merge(source_issues)

assert before_path_ids.issubset(collect_path_ids(merged))
assert before_asset_ids.issubset(collect_asset_ids(merged))
assert before_raw_ids.issubset(collect_raw_observation_ids(merged))
assert all_occurrences_have_verification_state(merged)
assert all_affected_assets_have_owner_or_owner_gap(merged)
assert merge_has_authorized_audit_event(merged)
~~~

**Important:** functions illustrate accountability only. In real systems, links to child issues/related evidence still count toward **retrievable datasets**; do not cram every sensitive document directly into one giant JSON object.

### 25.4. Testing Rollback/Split

Suppose A/B/C merged initially due to sharing a helper. Later, C turns out to use an **independent query builder**, requiring a split:

1. Identify path/asset IDs moving from old canonical to new issue.
2. Preserve raw alerts, scan runs, verification, and owners.
3. Log **merge decision changed** audit event with new evidence.
4. Recompute counts/priority and SLAs.
5. Check **links to PRs, regressions, and accepted risks** so none drop or misapply.
6. Ensure old issue stays open while paths remain unfixed.

A system lacking split/relink easily causes **permanent bad merges**, forcing analysts to create disconnected tickets that lose history.

## 26. Reporting for Engineers, AppSec, and Leadership: Same Data, Different Detail

### 26.1. Technical Report

For fixing engineers, include:

~~~text
Canonical issue: SEC-LAB-SQL-01
Root cause: Shared QueryBuilder concatenates untrusted input.
Remediation owner: platform-lab

Occurrences:
  OCC-ORDERS (Confirmed)
    Source: GET /lab/orders/search?q
    Sink: QueryBuilder.whereCategory
    Asset: AS-ORDERS; Owner: orders-lab
    Regression: REG-ORDERS-01/02

  OCC-REPORTS (Needs verification)
    Source: POST /lab/reports/export body.filter
    Sink: QueryBuilder.whereCategory
    Asset: AS-REPORTS; Owner: reporting-lab
    Regression: REG-REPORTS-01 pending

  OCC-ADMIN (Blocked)
    Source: GET /lab/admin/filter?q
    Sink: QueryBuilder.whereCategory
    Asset: AS-ADMIN; Owner: admin-tools-lab
    Blocker: admin-lab identity not prepared

Raw observations:
  Semgrep RAW-001, CodeQL RAW-002/003/004,
  ZAP RAW-005/006

Decision:
  Fix shared builder; do not close until each required
  service deployment and regression is verified.
~~~

### 26.2. Executive/Management Report

At management level:

| Metric | Meaning to present |
| --- | --- |
| **Raw alerts / deduplicated** | Pipeline noise-reduction effectiveness |
| **Canonical issues** | Tracked root-cause remediation units |
| **Confirmed vulnerable paths** | Verified affected pathways |
| **Pending/blocked paths** | Remaining verification workload |
| **Affected assets by criticality** | Real risk tied to assets |
| **Assets pending deployment** | Places lacking the shipped fix |
| **Time to verify/fix** | Triage and remediation SLAs |
| **Suppression/risk acceptance expiry** | Exceptions needing oversight |
| **Scan health and coverage** | Trustworthiness of reported numbers |

Correct narrative example:

> "12 raw alerts were correlated into 3 canonical issues; 7 occurrences across 4 assets remain tracked. Of these, 3 paths are confirmed, 2 await verification, and 2 are blocked by missing fixtures. Shrinking ticket count does not mean 9 risks were fixed."

Never present "75% of alerts disappeared" as a remediation rate; **dedup changes counting, not runtime security**.

## 27. Practice Lab: Building a Finding Merge Table Without Losing Assets

### 27.1. Context

The **retail-lab** app has three services and test identities:

~~~text
Orders service:
  GET  /lab/orders/search?q=...
  GET  /lab/orders/{id}
  Users A and B, tenants A and B, synthetic orders

Reports service:
  POST /lab/reports/export
  Operator-lab, synthetic dummy reports

Web portal:
  POST /lab/comments
  GET  /lab/moderation/comments
  Moderator-lab, synthetic comment store
~~~

All hosts/paths are **hypothetical team-owned systems**, sending no real emails or payments. Write-capable DAST tests require a **cleanup manifest**, quotas, and an owner. Never prove bugs by accessing real data or running payloads outside the lab.

### 27.2. Raw Findings Set

| Raw | Tool | Brief description | Source/sink | Asset |
| --- | --- | --- | --- | --- |
| A1 | Semgrep | SQL concatenation in `QueryBuilder` | category -> SQL | Orders |
| A2 | CodeQL | Trace `OrdersController` -> `QueryBuilder` | q -> SQL | Orders |
| A3 | CodeQL | Trace `ReportsController` -> `QueryBuilder` | filter -> SQL | Reports |
| A4 | ZAP | Search returns HTTP 500 on malformed input | q -> HTTP response | Orders |
| B1 | ZAP | Token B reads order A with HTTP 200 | actor B -> order A | Order ownership |
| B2 | CodeQL | API loads order by ID lacking service guard | id -> repository | Order ownership |
| C1 | Semgrep | `innerHTML` in moderation component | API body -> DOM | Moderator UI |
| C2 | ZAP | Marker stored in comment gets rendered | stored input -> browser | Comments & Moderator |
| D1 | ZAP | Valid partner redirect flagged suspiciously | partnerId -> Location | Partner docs |
| D2 | ZAP | Login `next` passed straight to `Location` | next -> Location | Login flow |

### 27.3. Tasks

1. **Create inventory:** asset IDs, owners, environments, builds, roles/tenants, and permission rules per operation.
2. **Mark exact repeats** across scan runs if any; never auto-merge all alerts sharing a CWE.
3. **Create candidate clusters** for A1–A4, B1–B2, C1–C2, D1–D2 without locking root cause yet.
4. **Write root-cause contracts** for mergeable groups; list missing evidence.
5. **Draw paths** for Orders search and Reports export, keeping both source->sink paths separate.
6. **Build asset table:** Orders, Reports, Order ownership, Moderator, Login, Partner, with owners and expected impact levels.
7. **Verify A4:** did HTTP 500 actually stem from SQL construction or validation? Use only lab fixtures and logs.
8. **Verify B1:** was token B valid, did A own the order, and did the body leak private data against policy? Do not infer from 200 status.
9. **Verify C2:** stored/rendered marker does not automatically equal XSS execution; clean up comments/index post-test.
10. **Verify D1/D2:** registered partner redirect may be intended functionality while out-of-policy login redirect may be a flaw; never merge merely over shared plugin ID.
11. **Decide merge/split:** map raw alerts -> occurrences -> canonical issues or related/FP.
12. **Define regressions** for each confirmed/pending occurrence, distinguishing executed vs. unexecuted tests.
13. **Design CI gate:** fail on unhealthy scan/coverage; never close while assets remain undeployed.
14. **Present report:** raw count, unique issues, affected assets, confirmed/pending paths, blockers.

### 27.4. Acceptance Table Template

| Canonical ID | Raw IDs | Occurrence ID | Source -> sink | Asset/owner | Verification | Regression/cleanup |
| --- | --- | --- | --- | --- | --- | --- |
| SEC-LAB-? | ... | OCC-? | ... | ... | ... | ... |
| SEC-LAB-? | ... | OCC-? | ... | ... | ... | ... |
| SEC-LAB-? | ... | OCC-? | ... | ... | ... | ... |

**There is no fixed merge answer** before inspecting code and the lab: A4 might be unrelated to A1, C1/C2 might involve different renderers, and D1 might be an independent FP. Strong work states **proof criteria** rather than forcing a preset canonical count.

### 27.5. Grading Rubric

| Criterion | Pass condition |
| --- | --- |
| Raw evidence intact | All A1–D2 trace back to tool/version/build |
| Clear root cause | Component and verified remediation unit identified |
| Candidate/approved separated | Never merged purely by CWE/rule/plugin ID |
| Complete paths | Source, propagation, sink, and guard stored per occurrence |
| Complete assets | Owner, role/tenant, exposure, and status distinct |
| Controlled verification | SQLi/BOLA/XSS/redirect verified under authorized conditions |
| Sensible severity/priority | Never lowered for fewer alerts; impact not exaggerated |
| Proper false positives | FP has rationale; never copied onto confirmed occurrences |
| Proper issue closure | Each asset passes post-deploy regression |
| Honest CI | Scan failures/partial coverage never PASS |
| Safe cleanup | DAST fixtures cleaned and verified |
| Audit | Merge/split records reviewer, rationale, timestamp |

## 28. Common Cognitive Pitfalls in Deduplication

| Misconception | Accurate understanding |
| --- | --- |
| "Same CWE means same bug." | CWE classifies weakness type, not root cause. |
| "Same file and line is one finding." | One sink can receive multiple sources, guards, and privileges. |
| "Same ZAP plugin ID can be merged." | Plugins fire across many endpoints, hosts, and assets. |
| "Two scanners agree so definitely exploitable." | Both can share modeling gaps; verify with controls. |
| "One High alert, five Low alerts; after merging, average to Medium." | Severity follows impact/asset; never average to hide risk. |
| "Collapsing 100 alerts to 10 issues fixed 90 bugs." | Dedup changes counting only, not code/runtime. |
| "Same route template means same authorization." | User/role/tenant/object govern authorization. |
| "One root cause confirmed means every path is confirmed." | Verification belongs to each occurrence. |
| "One FP occurrence means the whole issue is FP." | Root cause may hold on other paths; FP is narrowly scoped. |
| "Once merged, delete raw alerts to save space." | Preserve lineage, evidence, and scan history per policy. |
| "Keeping one representative source->sink path suffices." | Other callers may stay vulnerable post-fix. |
| "Fixed shared library means every service is safe." | Consumers may still run old builds or local bypasses. |
| "High similarity score means auto-merge without review." | Similarity does not prove shared root cause; risks false transitivity. |
| "Identical hash never creates bad merges." | Hashes of **context-poor keys** still merge wrongly without arithmetic collisions. |
| "Each PR has a new commit so it's always a new issue." | Commit is a version; semantic occurrence can be identical. |
| "Severity/Confidence changed so open a new issue." | Those are assessment metadata; root-cause identity stays. |
| "DUPLICATE is a kind of FALSE_POSITIVE." | Duplicate is a tracking relation; original finding keeps its verification verdict. |
| "Zero alerts post-fix means every asset is fixed." | Missing scan/auth/coverage or undeployed consumers could explain silence. |
| "One CVE across multiple images needs just one fixed status." | Each service/image needs version, exposure, rollout, and owner. |
| "Only canonical issue count needs reporting." | Also report raw alerts, paths, affected assets, and unverified states. |

## 29. Self-Assessment Questions

**Question 1.** How do raw alert, occurrence, and canonical issue differ?

**Question 2.** Why is sharing **CWE-89** insufficient to merge two SQL injection alerts?

**Question 3.** Semgrep and CodeQL flag the same sink, yet CodeQL has two sources from two endpoints. Can you drop one path when merging?

**Question 4.** One ZAP plugin flags two URLs on the same hostname. Which factors must be checked before concluding duplicate?

**Question 5.** Why should **commit SHA** live in observation metadata instead of always inside a durable fingerprint?

**Question 6.** In what situations can a **rule ID + file line** fingerprint break?

**Question 7.** How does a "candidate cluster" differ from a "root-cause-approved merge"?

**Question 8.** When A resembles B, B resembles C, yet A differs from C, why is transitive union/merge dangerous?

**Question 9.** A BOLA finding on **GET /orders/{id}** tests users A and B. Why must role/tenant never be stripped when normalizing the route?

**Question 10.** A canonical SQLi issue has **OCC-001 confirmed** and **OCC-002 needs verification**. Should both be marked confirmed?

**Question 11.** Two assets impacted by the same root cause belong to different teams and deployments. What must the system preserve?

**Question 12.** Can the highest severity among occurrences drive overall priority? What caveats apply?

**Question 13.** A merge shrinks 10 raw alerts to 1 canonical issue. Can you claim risk fell 90%?

**Question 14.** What are the drawbacks of using CVE as the sole key for a deployment finding?

**Question 15.** Why is ZAP's HTTP 500 insufficient to prove a CodeQL SQLi path is exploitable?

**Question 16.** A shared-library patch merged, yet the Reports service hasn't bumped versions. Can the canonical issue close?

**Question 17.** One occurrence is reviewed as FP while another is confirmed. How must the system track each status?

**Question 18.** Upon discovering two merged occurrences actually have different root causes, how should you act?

**Question 19.** A CodeQL path comes from source commit X, while ZAP ran against staging commit Y. What do you do before merging?

**Question 20.** Which minimum counts should a dedup report show besides canonical issue count?

**Question 21.** Why doesn't a post-fix test returning HTTP 403 automatically prove BOLA is fully resolved?

**Question 22.** If ZAP scans every protected endpoint with an expired test session, what is 0 alerts worth?

**Question 23.** Why does stored XSS need a cleanup manifest independent of canonical issues?

**Question 24.** Does a suppression on asset A automatically apply to a newly linked asset B?

**Question 25.** A raw alert changes fingerprint after a file move. Should you immediately open a new issue or inspect lineage?

**Question 26.** Which data invariants should unit tests assert during merging?

**Question 27.** Why doesn't "duplicate" replace true-positive/false-positive verification?

**Question 28.** In CI/CD, when is a canonical issue allowed to close after remediation?

### Suggested Answers

1. A raw alert is output from one scan run; an occurrence is a specific path/location; a canonical issue tracks the root cause and remediation unit.
2. CWE names only the weakness class; two independent sinks/code paths may need two separate fixes.
3. No. Every source/entrypoint needs its own path ID, asset, verification, and regression test.
4. Route, method, parameter, identity, role/tenant, asset, policy, build, evidence, and root cause.
5. Commits change per version; embedding them in long-lived keys spawns fake duplicates every scan.
6. Refactors shift lines, two sources hit one sink, identical file/line in two repos, missing version or semantics.
7. A candidate is only a suspect group for review; approved merges require evidence of shared root cause and fix unit.
8. Similarity is not necessarily transitive; chaining merges erases boundaries between independent bugs.
9. Because BOLA depends on actor/object/tenant; the same route holds both positive and negative authorization paths.
10. No. Root cause may be confirmed at OCC-001 while OCC-002 stays needs verification.
11. Each asset's owner, deploy version, path, role/tenant, SLA, remediation task, and regression evidence.
12. You can use the most concerning evidence-backed case to guide priority, without blindly taking max or marking untested paths confirmed.
13. No. Ticket counts dropped due to correlation, with zero proof risk was fixed.
14. CVEs do not establish reachability, version, asset, deployment, or per-service owner.
15. 500 can come from validation, other app bugs, proxies, or inputs; must prove the exact sink and controlled behavior.
16. Do not close completely while a required asset runs the old build; keep parent/child tasks outstanding.
17. Keep distinct statuses and evidence; never apply FP to confirmed paths or vice versa.
18. Split/relink with audit trail, preserve raw/path/asset/history, and reassess priority/ownership.
19. Align builds/commits or explicitly record evidence belongs to different versions; verify root cause still matches.
20. Raw observations, occurrences, affected assets, confirmed/pending/blocked paths, scan coverage, and deployed assets.
21. 403 may stem from expired tokens or missing scopes before the guard; verify controls, valid tokens, roles/tenants/objects, and side effects.
22. It reflects scan auth/setup failure or partial coverage, not API safety.
23. Multiple payloads/records/indexes/queues persist even when alerts merge; clean up per run/record ID.
24. No. Suppressions carry scope, owner, rationale, and expiry; new assets need separate assessment.
25. Check semantic path/symbol, history, and build before deciding to relink or open a new issue.
26. Preserve all raw IDs, source->sink paths, asset IDs, verification states, owners, and audit history.
27. Duplicate is a tracking relation between observations/issues; TP/FP is a conclusion on the security hypothesis under tested conditions.
28. When fixes are deployed on every required asset, positive/negative regressions pass on all related paths, pending paths are handled per policy, scan health/cleanup pass, and owner/reviewer evidence is recorded.

## 30. Quick Checklist When Deciding to Merge

Before clicking **Merge/Duplicate**, triagers should answer:

1. **Same root cause?** Is there sufficient code, config, or behavioral evidence?
2. **Same fix unit?** Will one patch/rollout resolve every path?
3. **All raw IDs preserved?** No deletion of scan history or rule metadata.
4. **All paths listed?** Sources, propagation, sinks, methods, and workflows.
5. **All assets have IDs and owners?** Including roles, tenants, datasets, images/services.
6. **Per-occurrence verification independent?** Confirmed never bleeds onto pending/FP.
7. **Builds/deployments reconciled?** SAST commits and DAST app versions matched.
8. **Priority not wrongly lowered?** Per-asset severity and impact preserved.
9. **Regressions cover every path?** Not testing just one representative endpoint.
10. **Unmerge and audit supported?** Reviewer, reason, timestamp, and old links saved.
11. **Scan health and cleanup passing?** Never using dedup to mask unexecuted tests.
12. **Raw/occurrence/asset/canonical counts reported separately?** Readers grasp true scope.

**Conclusion:** Finding deduplication is a technique for **governing evidence and remediation work**, not deleting alerts. Data preserved across every merge includes **raw alerts -> source/propagation/sink or HTTP workflows -> environment/build/role/tenant -> every affected asset and owner -> verification states -> post-fix regressions**. Use **Semgrep and CodeQL** to link code/sinks, **ZAP** to add controlled runtime behavior, then confirm root cause before creating a canonical issue. When one issue spans multiple paths or assets, consider it resolved only when **every required path and asset is verified on the deployed fix**, not merely when dashboard ticket counts drop.
