# Correlating SAST and DAST Results Without Assuming Equivalence

## Lesson Objectives

In a DevSecOps workflow, **SAST** may point to a dangerous call in a repository, while **DAST** may record suspicious behavior at a running URL. Two results mentioning **SQL injection**, **XSS**, or the same **CWE** do not mean they describe **the same vulnerability**, the same impact scope, or the same certainty level. Conversely, a single real flaw can surface across multiple SAST alerts, multiple DAST URLs, or only in one of the two tools.

This lesson belongs to the **Triage and Prioritization** chapter of the **DEVSECOPS_SAST_DAST** module. Following the module's goals, you will use outputs from **Semgrep, CodeQL, and OWASP ZAP** to identify, verify, handle false alarms, and integrate checks into CI/CD. This lesson focuses on **correlating related observations** without equating **static code patterns** with **runtime evidence**, without wrongly merging independent root causes, and without using one scanner's silence to refute the other.

After this lesson, you will be able to:

- Clearly explain that SAST and DAST observe **two different subjects and two different types of evidence**.
- Distinguish **same weakness class**, **same functional area**, **potentially same root cause**, **same confirmed vulnerability**, and **true duplicate finding**.
- Reconcile findings by **repository/commit <-> deployment**, **function/sink <-> route/operation**, **principal/role**, **test data**, and **timestamp**.
- Build **one-to-many, many-to-one, and many-to-many** correlation tables or graphs while preserving original findings.
- Analyze cases where Semgrep/CodeQL reports while ZAP does not, and vice versa, without misinterpreting negative results.
- Track **correlation status** independently from **triage status** and **remediation status**.
- Produce auditable evidence, tickets, regression tests, and CI/CD policies.

## 1. Core Concept: Correlation Does Not Equal Equivalence

Suppose a report contains two entries:

~~~text
SAST — CodeQL
File: src/main/java/demo/repo/OrderRepository.java:58
Rule: dynamic SQL query constructed from request input
Severity: high (defined by rule in example)

DAST — ZAP
URL: https://staging.example.test/api/orders/search
Method: GET
Alert: possible SQL injection
Risk: high (defined by rule in example)
~~~

Both mention SQL injection, yet these two lines alone are **insufficient** to claim they are the same bug. Why?

- CodeQL analyzes **code from a commit**; ZAP tests a **deployed build** that may come from a different commit.
- The URL may route through a gateway, a different controller, another microservice, or a feature flag.
- A single service may contain **multiple dynamic queries** within the same endpoint.
- DAST may be influenced by caching, WAF, backend errors, or test data.
- SAST may flag a **static model of a source->sink path** not triggered by that particular request.
- Severities from the two rules use **different scales and detection criteria**.

Only after verifying **the deployed code revision, processing path, parameter, sink, behavior, and cause** can you conclude they support the same security hypothesis.

### Five Levels of Relationship to Distinguish

| Relationship level | Meaning | Permissible action |
| --- | --- | --- |
| **Same classification** | Same CWE/OWASP or bug name | Filter/group only; do not merge vulnerabilities |
| **Same area** | Same service, URL, or business function | Prioritize joint investigation; do not yet treat as same root cause |
| **Potentially related** | Matching route mapping, function/sink, or data hints | Create correlation hypothesis, note gaps |
| **Confirmed same root cause** | Evidence shows observations stem from the same defect in matching code/deployment | May share one remediation plan while retesting multiple flows |
| **Duplicate in tracking system** | Two records describe the same issue unit per defined dedup policy | Merge tickets while **preserving original sources and evidence** |

**Same bug class is not the same bug.** Even the same root cause **does not automatically** share the same scope, risk level, or fixed status across all environments.

## 2. SAST and DAST Observe Different Units

| Attribute | SAST: Semgrep / CodeQL | DAST: OWASP ZAP |
| --- | --- | --- |
| Subject observed | Source code, program models, configs in repository/build | Running application and HTTP/DOM responses |
| Primary location | File, line/column, function, source/sink | Scheme/host, URL, method, parameter, request/response |
| Version context | Commit, branch, ruleset, database/extractor | Deployment, container/image, gateway, build, scan timestamp |
| Evidence | Patterns, dataflow paths, config/API misuse | Headers, HTTP status/body, observed changes, interaction proof |
| Privilege context | Inferred from code and policies | Actual account/token/role used in requests |
| What may be missed | Runtime config, dynamic code, framework models, external services | Unreachable code, uncrawled routes, missing auth/roles, rule limits |
| How to evaluate | Read rule, source->sink, guards/sanitizers, callers | Inspect request, response, side effects, scope, and role |

A **Semgrep pattern match** does not necessarily carry a source–sink trace. A **CodeQL path** is a static path model, not a production request trace. A **ZAP alert** may be a passive observation or active probe result; an HTTP status change alone does not prove a vulnerability. Preserve these boundaries when correlating.

### A Two-Sided Diagram

~~~mermaid
flowchart LR
    subgraph Static["SAST: source code at commit A"]
      S["Source: request parameter"] --> P["Propagation through service"]
      P --> K["Sink: database query"]
    end
    subgraph Runtime["DAST: deployment build B"]
      H["HTTP method + URL + role"] --> G["Gateway/controller"]
      G --> R["Response and side effects"]
    end
    K -. "Verify route, build, and code path" .-> G
    R -. "May support hypothesis; not identical" .-> K
~~~

Dashed arrows represent **relationships requiring proof**, not automatic mapping knowledge between tools.

## 3. Multiple Relationship Shapes Exist in One System

### 3.1. One SAST Finding, Multiple DAST Alerts

A helper **renderUntrustedHtml(...)** is called on the search page, notification page, and comment page. SAST may report one sink in the helper; ZAP may generate three alerts across three URLs. If all flow through the same unguarded helper, there may be **one root cause** with **multiple attack paths or impacts**. Once the helper is fixed, retest **all three flows** rather than closing all three alerts simply because one route looks clean.

### 3.2. Multiple SAST Findings, One DAST Alert

A search API calls two repositories: customer search and order search. Both build dynamic query strings; SAST flags two sinks. DAST observes one suspicious response on that same search URL. It is not yet clear which query caused the response. Do not collapse both sinks into one bug merely because ZAP flagged one URL.

### 3.3. Many-to-Many

An SPA uses multiple components sharing a rendering library; one component appears across multiple routes and endpoints return shared content. There may be many SAST findings and many DAST alerts linked by a functional area, yet the mapping is **not necessarily 1:1**.

### 3.4. Appearing on Only One Side

- SAST finds risky code on an undeployed branch or a feature DAST never reached.
- DAST sees a cookie missing `Secure` set by a reverse proxy while SAST scans only the app repository.
- DAST catches broken authorization for a **specific role** where SAST lacked sufficient policy information.
- SAST spots a dynamic query unsupported by active DAST rules or lacking suitable test data.

**Having no counterpart** does not invalidate an alert. Continue triaging each finding **independently**.

## 4. Three-Layer Modeling: Observation, Hypothesis, and Verified Issue

To avoid conflation, store data across three layers:

1. **Observation (raw signal):** one record from Semgrep, CodeQL, or ZAP, including rule, location, evidence, and scan-run metadata.
2. **Correlation hypothesis:** a relationship under investigation between observations—such as same service, same sink, expected route mapping, or mutually supporting evidence.
3. **Verified issue:** triager has inspected root cause, impact, scope, and sufficient evidence to conclude per policy, with remediation and acceptance criteria.

~~~mermaid
flowchart TB
    A["Semgrep observation S-01"] --> C["Correlation C-01: relationship hypothesis"]
    B["ZAP observation D-01"] --> C
    E["CodeQL observation S-02"] --> C
    C --> V{"Review code + build/route + runtime evidence"}
    V -->|Sufficient evidence| I["Verified issue I-01"]
    V -->|Insufficient| N["Needs information: do not merge conclusions"]
    V -->|Wrong link| X["Not related: keep findings separate"]
    I --> F["Fix + regression + retest each flow"]
~~~

A correlation record may be created **before issue verification** to organize teamwork, yet must never auto-set **verified=true** simply because correlation was created. Separate:

- **Correlation status:** candidate / under-review / linked-confirmed / not-related.
- **Finding verdict:** true-positive / false-positive / needs-information / not-applicable...
- **Remediation status:** open / in-progress / fixed-pending-retest / verified-fixed / risk-accepted...

These three status fields carry **distinct meanings**; do not use a single "resolved" label for all three.

## 5. Matching Keys That Must Be Collected

### 5.1. Code Revision and Deployment

| Question | Minimum data | Why it matters |
| --- | --- | --- |
| Which commit did SAST analyze? | Repo, commit SHA, branch, build ID | Know exact code scanned |
| Which running build did DAST scan? | Image digest/version, deploy ID, timestamp | Never infer current routes from an old commit |
| What code is inside the deployment? | Build provenance: deploy -> image -> commit | Proves whether a SAST finding can exist in that runtime |
| Are feature flags involved? | Flag states at scan time and role | A path may run only when a flag is enabled |
| Are gateway/WAF configs involved? | Route mappings, auth policies, proxy versions | DAST behavior may originate outside app code |

Two results on the **same scan date** can still belong to different versions. Two scans on the **same `main` branch** can target different commits. Prefer **exact revision/content digests**, not just branch names or release tags.

### 5.2. Mapping Routes and Execution Paths

An HTTP operation may follow:

~~~text
GET /api/orders/search?q=sample
  -> API gateway
  -> OrdersController.search(q)
  -> OrderService.search(q)
  -> OrderRepository.searchByStatus(q)
  -> JDBC driver
~~~

Verify the mapping using routers/controllers, authorized telemetry, source maps, or relevant traces. **Never guess a controller from the URL name**: rewrites, aliases, versioning, API gateways, GraphQL, and dynamic dispatch can make paths differ from assumptions.

For APIs, matching units should include **HTTP method + route template + logical operation + API version**, not merely a raw URL string. For GraphQL, multiple queries/mutations share `POST /graphql`; record the `operationName`, fields, or action tested.

### 5.3. Principal, Tenant, and Data

An unauthenticated DAST check or one using role `USER` proves nothing about an `ADMIN`-only route. Record:

- Test account or principal type (**never store tokens**).
- Actual scopes/roles recognized by the system.
- Synthetic tenant/object used; is read/write permitted?
- Was the session still valid or redirected to login/401?
- Environment, configuration, and timestamp.

Never use a URL returning 403 to an anonymous caller to refute a SAST finding in an admin flow: **those two contexts are not equivalent**.

## 6. Strength of Correlation Signals

| Signal | Matching value | Sufficient to conclude same bug? |
| --- | --- | --- |
| Same CWE or OWASP category | **Weak:** same weakness family | No |
| Similar rule/alert name | **Weak:** depends on rulesets and naming | No |
| Same service/domain | **Weak to medium:** narrows scope | No |
| Similar URL and file/controller name | **Suggestive:** route mapping unproven | No |
| Same endpoint/method, matching deployment | **Medium:** same runtime context | Not yet |
| Real route traverses exact SAST function/sink in deployment | **Strong:** confirms code path | Not certainly same buggy behavior |
| Controlled test yields behavior matching root-cause mechanism | **Strong:** raises certainty | Must still check guards, data, and alternate causes |
| Code review + runtime evidence + fix/retest share root cause | **Very strong:** full lifecycle | Can conclude verified link |

Levels "weak/medium/strong" are **triage guidance language**, not formal probability metrics. Never insert a **homemade 0–100 correlation score** into a table and treat some numeric threshold as automatic proof of equivalence.

**Preserve uncertainty first:** when build, route, or side-effect mappings are missing, mark **needs information** instead of compensating with similar bug names.

## 7. Example A — SAST Flags SQL Injection, DAST Sees Suspicious Behavior

Suppose an internal invoice-search API runs in **staging with synthetic data**. Abbreviated Java/Spring code:

~~~java
// Example: INTENTIONALLY UNSAFE code for reading dataflow.
@GetMapping("/api/invoices/search")
List<InvoiceDto> search(@RequestParam String code) {
    return invoiceService.searchByCode(code);
}
~~~

~~~java
List<InvoiceDto> searchByCode(String code) {
    String sql = "SELECT id, code FROM invoices WHERE code = '" + code + "'";
    return jdbcTemplate.query(sql, invoiceRowMapper);
}
~~~

This is an **untrusted data concatenated into SQL syntax** pattern. A matching CodeQL path query or Semgrep rule can point to the controller source and JDBC call sink. Meanwhile, ZAP may raise an alert on **GET /api/invoices/search** after sending approved test input.

### Table of Two Observations Before Merging

| Attribute | S-101 — SAST | D-201 — DAST |
| --- | --- | --- |
| Tool | CodeQL (illustrative) | ZAP (illustrative) |
| Location | `InvoiceRepository.java`, SQL concat and query lines | `GET /api/invoices/search`, `code` parameter |
| Version | Commit `example-c1` | Staging deploy `example-d1` |
| Evidence | Code path request -> query text -> JDBC | Response differs anomalously on test request |
| **Unknowns** | Does this route run on deploy `d1`? | Why did the response differ? DB error, validation, proxy, or query? |
| Initial conclusion | Suspicious code needing fix | Behavior requiring verification, not assumed exploit |

**Do not craft exploit payloads just to "score a match".** In this learning example, verify the design via **code review + integration tests** for query parameterization, and use benign business requests on staging data to cross-check routes/responses.

### Grounded Correlation Steps

1. Confirm deploy **example-d1 was built from commit example-c1** or identify exact differences.
2. Confirm the gateway route and controller actually handle **GET /api/invoices/search**.
3. Follow the CodeQL path to **searchByCode** and the JDBC call invoked by this request.
4. Check schemas/validation and other controls: does input enter **SQL text** or a **bound parameter**?
5. Inspect ZAP responses and safe staging logs: which request caused different behavior, and did the query cause it?
6. Assess data/permissions: is the principal allowed to search these invoices; is data leakage or tampering impact substantiated?
7. Only with sufficient evidence link **S-101 <-> D-201** as the same root cause. If DAST merely hit a gateway error, mark **not-related** while still fixing/triaging SAST independently.

### Fix and Retest

~~~java
List<InvoiceDto> searchByCode(String code) {
    String sql = "SELECT id, code FROM invoices WHERE code = ?";
    return jdbcTemplate.query(sql, invoiceRowMapper, code);
}
~~~

**Parameter binding** keeps `code` as a data value rather than SQL syntax. Test SQL template/arguments, check tenant permissions if applicable, then retest **the exact endpoint, role, and fixed deployment**. A clean ZAP rescan is meaningful only if the test actually ran within an equivalent scope.

**Correct conclusion:** the two observations may support the same injection hypothesis. Do not call them **equivalent** until code path, behavior, and root cause are verified.

## 8. Example B — Semgrep/CodeQL Flags DOM XSS, ZAP Sees Only Reflected Marker

A JavaScript component:

~~~javascript
const text = new URLSearchParams(window.location.search)
  .get("notice") || "";

const banner = document.querySelector("#notice");
banner.innerHTML = text; // HTML parsing sink.
~~~

Semgrep may match **banner.innerHTML = text**, while CodeQL models **location.search -> text -> innerHTML**. ZAP or a browser test on staging observes a benign marker reflected:

~~~text
<em>qa-marker-001</em> & "quoted"
~~~

### Distinct Cases to Separate

| Runtime observation | Valid inference | What remains unproven |
| --- | --- | --- |
| Marker appears in JSON response | Data returned by API | Whether data enters a DOM HTML sink |
| Marker appears in **escaped** HTML | Response reflects input rendered as text | XSS does not arise from this reflection |
| Marker creates an `em` node in DOM | Data was parsed as HTML at render point | Does not prove unintended script executed |
| Browser test hits exact component and `innerHTML` receives URL data | Runtime corroborates SAST source->sink path | Impact level and remaining defenses still need assessment |
| ZAP shows zero XSS alerts | No alert within executed rules/scope | Does not prove the component is safe |

**Fix when only plain text is intended:** use **banner.textContent = text**, then test that the marker renders literally without creating HTML nodes. Never use "ZAP stayed silent" to ignore a sink with a clear dataflow.

### SAST May Have Two Independent Alerts

If another component also uses `innerHTML` with a separate source, **sharing CWE-79** does not justify merging. Even within the same frontend library, verify each source/sink and fix point; adopting a shared sanitizer does not automatically make every context safe.

## 9. Example C — DAST Finds Broken Authorization, SAST Is Silent

A report-generation API is restricted to role **ADMIN**; DAST uses a **test USER** account and confirms on sandbox data that the request **created a job** even though policy requires denial.

~~~text
DAST observation D-301 (illustrative)
Principal : user-test, authorities=[profile:read]
Operation : POST /api/admin/reports/jobs
Expected  : rejected, 0 jobs created
Observed  : accepted, 1 synthetic job created
Evidence  : redacted HTTP pair + sandbox queue audit ID
~~~

SAST might **report nothing** because:

- The ruleset lacks Broken Function Level Authorization checks.
- Permissions are configured in a gateway or policy engine unmodeled by the scanner.
- The controller carries an annotation, yet another call path bypasses protection.
- Authorization depends on runtime data or tenant/feature flags.
- The build or module containing the code was excluded from analysis.

This is **not a contradiction**. If DAST evidence verifies the exact principal, policy, request, and side effects, a **real authorization bug** may exist even if Semgrep/CodeQL stayed silent. The triager must trace controller -> service -> worker/policy to locate the root cause.

**Do not equate authorization with HTTP status:** 200/202 proves nothing without side effects; 403 proves no safety if the job was created before returning the error. Access preconditions must be verified at the actual business boundary.

## 10. Example D — ZAP Flags a Cookie, SAST Sees No Trace in Code

ZAP observes a header on staging:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
Set-Cookie: session=REDACTED_TEST_VALUE; Path=/; HttpOnly; SameSite=Lax
~~~

Suppose the finding says the session cookie was issued **without `Secure`** at ZAP's observation point. You cannot automatically merge this with a SAST finding on **a different cookie** or a `setCookie(...)` call in a controller simply because they share the bug class.

Checks needed:

1. Is this cookie genuinely a **sensitive session cookie**?
2. Was it issued by the application, gateway, IdP, or reverse proxy?
3. Do final browser headers differ from what the scanner observed at an intermediate proxy/hop?
4. What HTTPS/TLS setup and cookie policies apply in this environment?
5. Were the relevant commit and infrastructure configs scanned by SAST?

If the app repository does not emit that cookie, a "zero findings" SAST result **does not refute the runtime observation**. Conversely, seeing a different cookie flag in code on a different cookie does not make the two findings the same bug.

## 11. Four Result Combinations and How to Interpret Them

| SAST | DAST | Safe interpretation | Next step |
| --- | --- | --- | --- |
| Finding present | Matching alert present | **Correlation candidate**, not assumed same cause | Align revision, route, source/sink, runtime evidence |
| Finding present | No alert | SAST may be right; DAST missed code or rule didn't fit | Check scope, role, test data, and executed paths |
| No finding | Alert present | DAST may catch runtime/config/logic missed by SAST | Verify behavior, find code/config owner and SAST coverage |
| No finding | No alert | **Not found within tested scope**, not a safety certificate | Check coverage, ruleset, auth, build, and test plan |

Across all four cases, check further:

- **Was scanning complete?** Did the SAST build succeed? Did ZAP stay logged in? Did passive queues/active rules finish?
- **Do code revision and deployment match?**
- **Do testing units match?** Role, operation, parameter, tenant, data, feature flag?
- **Do both rules actually check the same condition?**

### Why You Should Not "Average Severities"

Semgrep severities may be **ERROR/WARNING/INFO**; CodeQL query metadata carries levels/precision; ZAP has rule-specific **risk/confidence**. These labels do not share a single scale. Never compute "High + Low = Medium" or auto-inflate severity simply because two tools flagged it.

**Real-world impact** must reflect exposure, data sensitivity, privileges, reachability, side effects, active controls, and organizational policy. **Correlation confidence** is also not **vulnerability severity**.

## 12. Recording Correlation as an Auditable Hypothesis

An internal normalized record should preserve **two separate observations** and a linking entity:

~~~yaml
correlation_case:
  id: "CORR-DEMO-001"
  status: "candidate"
  hypothesis: >-
    SAST dynamic-SQL finding and DAST search response may
    both relate to OrderRepository.searchByCode.

  observations:
    - observation_id: "S-101"
      tool: "CodeQL"
      evidence_type: "static-dataflow"
      source_rule_id: "example/java/dynamic-sql"
      repository: "demo-orders"
      commit: "example-c1"
      primary_file: "src/main/java/demo/repo/OrderRepository.java"
      primary_line: 58
      evidence_ref: "secure-evidence://S-101"
    - observation_id: "D-201"
      tool: "ZAP"
      evidence_type: "http-observation"
      alert_id: "example-alert"
      environment: "isolated-staging"
      deployment: "example-d1"
      operation: "GET /api/orders/search"
      test_role: "customer-test"
      evidence_ref: "secure-evidence://D-201"

  links_under_review:
    - "deployment example-d1 contains commit example-c1?"
    - "GET search operation reaches OrderRepository.searchByCode?"
    - "DAST response is caused by that dynamic SQL construction?"

  evidence:
    same_cwe: true
    source_to_route_mapping_verified: false
    build_provenance_verified: false
    runtime_behavior_attributed_to_sink: false

  triage:
    verdict: "needs-information"
    root_cause_confirmed: false
    owner: "orders-security-review"
    next_action: "Verify deployment provenance and route-to-sink path"

  remediation:
    fix_plan: "Parameterize SQL after code-path verification"
    retest_required_for:
      - "GET /api/orders/search, customer-test"
    status: "not-started"
~~~

**This is illustrative internal governance YAML, not a config natively understood by Semgrep, CodeQL, or ZAP.** Boolean `false` fields represent **unproven claims**, not proof the link is false. Never set `true` without explicit evidence.

### Do Not Turn Inferred Values into Tool Facts

Fields emitted by the original tool (**raw fields**) and fields added by analysts (**derived fields**) should stay separate. For example:

- Raw: rule ID, file line, HTTP method/URL, tool severity, HTTP request ID.
- Derived: controller mapping, suspected root cause, business impact, triaged severity, reviewer verdict.

Each key derived field should carry **proof source, confirmer, and timestamp**. Never copy a guessed URL into a SAST finding's `observed_url` field so dashboards mistakenly think the scanner tested runtime.

## 13. Defining Issue Identity When Merging or Linking

A Semgrep/CodeQL **fingerprint** or ZAP alert ID helps track an **observation**, yet is not necessarily the ID of a **verified issue**. Fingerprints can shift after refactoring; conversely, findings with the same rule/file can involve two independent source–sinks.

### Entities Requiring Separate IDs

| ID | What it identifies | When it changes |
| --- | --- | --- |
| **Observation ID** | One raw output from one tool/run | Rerunning tools may generate new records |
| **Correlation ID** | A hypothesis/cluster under review | Members may be added/removed during review |
| **Verified issue ID** | One policy-verified root cause/security case | Persists across tools/runs if same issue |
| **Fix/retest ID** | One fix and verification proof | New for each relevant commit/build/retest |
| **Exception ID** | Authorized risk acceptance decision | Has owner, scope, conditions, and expiry date |

When merging tickets, **never delete source evidence**. The issue ticket must link every contributing observation and every endpoint needing retesting. If later evidence shows one observation stems from a different cause, **split** it while preserving history.

### Cases That Should NOT Be Merged

- Two matching CWEs at two sinks in independent repositories.
- One endpoint with two parameters leading to two distinct dynamic queries.
- ZAP sees a cookie missing `Secure` in a proxy; Semgrep flags an unrelated cookie builder.
- SAST flags SQL injection on an admin branch; DAST sees an error response on a guest route not hitting that branch.
- Two results on different commits without verifying changes between them.

### Cases Eligible to Merge After Verification

- CodeQL and Semgrep point to the exact same sink and source in the matching commit; identical root cause/fix.
- Three distinct DAST routes confirmed to invoke the same unsafe HTML rendering helper.
- SAST flags a serializer returning raw entities; DAST/API tests confirm that **exact** endpoint leaks forbidden fields from that serializer.

**Merging for management does not mean skipping test scope:** one issue may carry a long list of callers, roles, tenants, and URLs requiring retesting.

## 14. Two-Way Triage Workflow

~~~mermaid
flowchart TD
    A["Receive SAST/DAST observations"] --> B["Store immutable source data, redact secrets"]
    B --> C["Verify scan coverage and exact revision/deploy"]
    C --> D["Normalize rules, locations, routes, and principal"]
    D --> E["Propose correlation candidates"]
    E --> F{"Source->route->sink mapping and evidence?"}
    F -->|Not yet| G["Needs information: test/build/route mapping"]
    F -->|No| H["Not related: handle independently"]
    F -->|Yes| I["Review root cause + runtime behavior"]
    I --> J{"Same verified root cause?"}
    J -->|Not yet| G
    J -->|No| H
    J -->|Yes| K["Linked-confirmed; issue and scope"]
    K --> L["Prioritize, owner, fix, tests, retest"]
~~~

### Step 1 — Preserve Original Evidence

Store SAST records with **tool/version/rule/commit/file/line/trace** and DAST records with **tool/version/URL/method/role/deploy/request/response**. Mask Authorization, Cookie, API keys, sessions, and real personal data before entering tracking systems. Store a **reference to access-controlled artifacts** instead of pasting sensitive raw requests into public tickets.

### Step 2 — Assess Each Finding's Quality Independently

For SAST: is the rule pattern or taint? Is the source->sink path genuinely plausible? Are there unmodeled sanitizers/authorizations? For DAST: what was the response, were there real side effects, did the scanner hold the right privileges and data? If one observation is a verified false positive, never force-link it to another finding merely for "consensus".

### Step 3 — Reconcile Code Revision and Runtime

Verify build/deploy provenance, routes, functions, and feature flags. If unverified, mark **candidate + needs information**. Never treat scan timestamps or service names alone as sufficient proof.

### Step 4 — Check Alternate Explanations

An unusual ZAP response could stem from:

- Validation returning an error before reaching the repository.
- Proxy/gateway altering responses or cookie headers.
- WAF/quotas/rate limiting.
- Expired session, login redirect, or unsuitable fixture data.
- Caching or async workers.
- A second sink within the same endpoint.

If a hypothesis cannot explain the evidence, **do not force a merge**. Separate mere symptoms from genuine code defects.

### Step 5 — Set Separate Verdicts for Findings and Relationships

| Attribute | Example values | Must not be confused with |
| --- | --- | --- |
| SAST verdict | true-positive / false-positive / needs-information | DAST verdict |
| DAST verdict | verified-behavior / inconclusive / false-positive | SAST verdict |
| Correlation status | candidate / linked-confirmed / not-related | Remediation status |
| Issue risk | triaged impact level | Tool severity |
| Fix status | open / fixed-pending-retest / verified-fixed | "Alert no longer shown" |

### Step 6 — Prove the Right Root Cause Was Fixed

For linked issues, identify the **shared fix location** or multiple fix points as needed; test:

- Unit/integration tests for the SAST-flagged condition.
- DAST/API/browser regression tests for observed operations and roles.
- Other routes/callers sharing the root cause.
- Exact fixed commit/build/deployment.
- Zero incomplete scans and zero out-of-scope actions.

## 15. Prioritization: Do Not Add Alert Counts into Severity

Two scanners flagging together can raise **triage certainty** when the two pieces of evidence are independent and compatible. Yet scanner count is not a risk calculation. An issue with **one** DAST observation proving cross-tenant access may warrant higher priority than **ten** unverified pattern matches.

### Practical Impact Prioritization Factors

| Factor group | Questions |
| --- | --- |
| Assets/data | Are tokens, financial data, private info, or other tenants' data involved? |
| Privileges and surface | Anonymous/ordinary user/admin? Internet, intranet, or isolated staging? |
| Impact | Read, modify, delete, privilege escalation, session hijack, service disruption? |
| Reachability | Is route/feature enabled, does input reach sink, are guards active? |
| Scope | One endpoint or a shared helper across services/tenants? |
| Compensating controls | Are WAF, CSP, DB permissions, rate limits real and applicable? |
| Evidence quality | Code reviewed, runtime tested, side effects checked, matching revision verified? |
| Deadlines | Internal policies, product commitments, upcoming releases? |

**Severity differs from confidence.** Severity speaks to impact; confidence speaks to certainty of evaluation; correlation status speaks to how two observations relate. Never auto-inflate severity on matching CWEs, and never downgrade severity because DAST stayed silent.

### Prioritize Before Finalizing Correlation

If DAST confirmed a sensitive data leak before the source file is located, **still open and prioritize the issue** by impact rather than waiting to attach a SAST ID. If SAST clearly shows dynamic SQL before DAST reaches the endpoint, you can still **fix the code design** immediately; correlation supports triage rather than gating every remediation.

## 16. SAST and DAST Coverage and "Negative Evidence" Are Asymmetric

### 16.1. When SAST Reports Zero Findings

To interpret accurately, check:

- Were the relevant languages and modules scanned?
- Did the CodeQL database build/extract all sources?
- Did the Semgrep ruleset include appropriate source/sink/framework models?
- Were files excluded, generated code, dependencies, or wrappers untracked?
- Did parse errors, timeouts, or disabled rules occur?

**Zero findings** means only **the conditions sought by the rules were not observed within the analyzed scope**. It does not prove the application has zero vulnerabilities.

### 16.2. When DAST Reports Zero Alerts

Check:

- Did the scanner reach the exact URL + method + operation + role?
- Did login succeed and stay valid?
- Did fixture data enter the dangerous processing path?
- Did DAST rules suit JSON/GraphQL/SPA input formats?
- Did WAFs, caches, CSRF, rate limits, or redirects alter requests?
- Did active scans/passive queues complete within limits?

DAST reporting zero alerts **is not proof an endpoint is safe**, especially when probes never hit the sink or lacked expected authorization rules.

### 16.3. When Results Disagree

Maintain a **coverage matrix** rather than picking a winner:

| Operation | SAST code path | DAST role | DAST reached? | Relevant rule ran? | Coverage gap |
| --- | --- | --- | --- | --- | --- |
| `GET /api/invoices/search` | Has controller -> JDBC path | `customer-test` | Yes | Unclear | Must verify active rule and fixtures |
| `POST /api/admin/reports/jobs` | Authz in service/worker unmodeled | `user-test` | Yes | API contract test ran | Inspect side effects |
| `GET /api/internal/debug` | Code exists, yet feature flag off in staging | `admin-test` | No | No | DAST cannot evaluate this path yet |
| `GET /account` | Cookie set by proxy outside app repo | `customer-test` | Yes | ZAP passive observed | SAST does not cover proxy config |

Values above are **illustrative scenarios**, not real scan results.

## 17. Correlation Reports for Developers, Security, and Operations

A correlation ticket must clarify more than "both tools reported SQLi":

~~~text
Issue               : Possible dynamic SQL in invoice search
Correlation         : CORR-DEMO-001 — candidate, NOT verified equivalent
SAST observation    : CodeQL S-101, commit example-c1
DAST observation    : ZAP D-201, deploy example-d1

SAST evidence       : HTTP parameter may flow to constructed SQL query
DAST evidence       : HTTP response differs on an approved test request
Known difference    : Deploy-to-commit mapping not verified
Other explanations  : Validation, gateway, alternate query path possible

Next verification   : Map deploy to commit; trace route to JDBC query
Current verdict     : needs-information
Proposed remediation: Use SQL parameter binding if construction confirmed
Acceptance criteria : Bound parameter verified in tests and endpoint retested
Owner               : invoice-platform
Evidence storage    : restricted references, no secrets in ticket
~~~

This is an **investigation ticket template**, not a proven finding. Once verified, update each observation, correlation status, and issue conclusion separately. Never treat "proposed remediation" as root-cause confirmation if mappings remain incomplete.

### Collaborative Roles

- **Developer:** verifies route/call graph/dataflow, fixes root cause, writes unit/integration tests.
- **Security:** verifies rules/evidence, classifies impact, guards against over-inference, aligns policy gates.
- **Operations/Platform:** verifies images/deployments/gateways/feature flags and runtime behavior, supports staging observability.
- **Product/Data owner:** confirms permissions, data sensitivity, and business consequences.

An owner can be an individual or lead group; still record **who owns the next action and review deadline**.

## 18. Designing CI/CD to Correlate Rather Than "Count Pairs"

~~~mermaid
flowchart LR
    A["PR / commit"] --> S["Semgrep + CodeQL (SAST)"]
    S --> B["Build + image provenance"]
    B --> D["Deploy staging"]
    D --> Z["ZAP + API/browser tests (DAST)"]
    S --> N["Normalize static observations"]
    Z --> M["Normalize dynamic observations"]
    N --> C["Conditional correlation candidates"]
    M --> C
    B --> C
    C --> T["Triage: code path, runtime, role, root cause"]
    T --> G{"Policy gate and coverage check"}
    G -->|Fail| F["Fix + retest"]
    F --> A
    G -->|Pass| R["Store evidence and release"]
~~~

### 18.1. What the Pipeline Should Store

- **SAST:** tool version, ruleset/query pack, commit, scan roots, languages, excludes, errors, SARIF/JSON.
- **Build:** artifact version/image digest, source revision, dependency/config revisions where relevant.
- **DAST:** target, environment, deployed build, tool/scan policy, auth roles, route/method/operation coverage, redacted requests/responses.
- **Correlation:** candidate links, link rationale, verified mappings, unknowns, reviewer.
- **Triage:** per-finding verdict, root cause, impact, owner, priority, time-bounded exceptions.
- **Retest:** fix commit, new deployment, test IDs, results for every related route/role.

### 18.2. Gates Based on Verified Conditions

| Status | Meaning | Handling |
| --- | --- | --- |
| **SAST_COMPLETED** | Rules ran sufficiently across defined SAST scope | Accept inputs for triage; do not certify code safe |
| **DAST_COMPLETED** | DAST ran planned operations/roles sufficiently | Accept runtime evidence; do not certify whole app |
| **INCOMPLETE_COVERAGE** | Missing build/route/role/rule or scan timeout | Report gap, add tests; do not count as pass |
| **CORRELATION_CANDIDATE** | Link indicators exist yet unverified | Investigate; do not auto-close findings |
| **CORRELATION_CONFIRMED** | Mapping and root cause backed by evidence | Can track under one verified issue |
| **CONFIRMED_SECURITY_ISSUE** | Policy violation verified | Handle per triaged severity/priority |
| **FIXED_PENDING_RETEST** | Code/config changed, not yet proven | Rerun relevant SAST/DAST/tests |
| **VERIFIED_FIXED** | Fix and behavior verified | Close issue while preserving audit trail |
| **RISK_ACCEPTED** | Real issue accepted with authority and expiry | Track owner, expiry, and scope |

Never conflate **"correlation confirmed"** with **"issue fixed"**. Confirming two outputs share a root cause does not mean the root cause has been patched.

### 18.3. Special Caution with Auto-Dedup

A dashboard may auto-group by **CWE + endpoint** to cut noise. Treat such groups strictly as **suggested clusters**. If used as an alert-deletion rule, it can **merge two independent sinks** on the same endpoint and mask a vulnerability. Conversely, matching strictly by exact file/line can **fail to merge** alerts on the same helper after line numbers shift.

The practical solution is keeping **immutable raw observations**, **evidence-backed link relations**, auditable **split/merge**, and never deleting per-route/role retest requirements.

## 19. Regression Testing Once Both Sides Are Linked

A proper retest suite should cover **at least two independent objectives**:

1. **Static condition:** does code still allow untrusted data to reach the sink dangerously?
2. **Runtime condition:** with the right endpoint/role/test data, does the prior faulty behavior persist?

### DOM XSS Unit Test Example

~~~javascript
function showNotice(target, value) {
  target.textContent = value;
}

test("untrusted notice is shown as text", () => {
  const target = document.createElement("div");
  const marker = "<em>qa-marker-001</em>";

  showNotice(target, marker);

  expect(target.textContent).toBe(marker);
  expect(target.querySelector("em")).toBeNull();
});
~~~

**This test verifies** one fix for a text-only banner; it does not automatically prove every page or XSS vector is safe.

### Test-Data API Authorization Example

~~~text
Given  : principal user-test lacks report:generate
When   : POST /api/admin/reports/jobs in isolated staging
Then   : denied and created job count equals 0

Given  : principal admin-test holds report:generate
When   : sends valid sandbox request
Then   : allowed, creates exact approved synthetic job
~~~

Do not rely on HTTP 403 as the sole assertion if write side effects can occur **before returning the error**. Inspect queues/database/audit on fixtures.

### Retest Matrix for Linked Issues

| Source | Retest | PASS criteria |
| --- | --- | --- |
| Semgrep finding | Rule/path on fixed commit | Dangerous pattern fixed at root cause; scanner ran fully |
| CodeQL path | Query/source–sink after rebuild | Dangerous path gone due to real safeguard, not disabled rulesets |
| ZAP/API finding | Same role, operation, fixture, new deploy | Behavior no longer violates policy, zero out-of-scope impact |
| Other routes sharing helper | Integration/browser tests | No faulty paths remain and valid features still work |
| Pipeline metadata | Compare coverage/build provenance | No hidden missing roles, modules, scan rules, or build errors |

**A code fix in a new commit while ZAP still scans an old deployment is not a retest of the fix.** Likewise, clean DAST on a new build does not prove a SAST rule ran properly if the scanner skipped a module.

## 20. Case Exercise: Six Observations, Not Six Independent Bugs

Suppose six **hypothetical** results appear in a demo environment:

| ID | Source | Location and evidence |
| --- | --- | --- |
| S1 | Semgrep | `src/ui/banner.js:18` uses `innerHTML` |
| S2 | CodeQL | `location.search` -> `src/ui/banner.js:18` `innerHTML` at commit `c1` |
| D1 | ZAP | `GET /notices` reflects marker in HTML response on deploy `d1` |
| D2 | Browser test | `/notices` renders marker and creates an `em` DOM node on deploy `d1` |
| S3 | CodeQL | `OrderRepository.java:58` builds dynamic SQL at commit `c2` |
| D3 | ZAP | `GET /api/orders/search` returns HTTP 500 on a staging request on deploy `d1` |

### Questions

1. Should **S1 and S2** be merged immediately simply because they share file/line?
2. Does **D1** already prove XSS?
3. What stronger claim does **D2** support compared to D1?
4. Do **S3 and D3** sharing an endpoint/SQL topic guarantee they are the same issue?
5. If deploy `d1` was built from commit `c1`, should S3 at `c2` be auto-linked to D3?
6. Can all reports be closed after fixing `banner.js` and seeing Semgrep stop alerting?

### Reference Answers

**1.** You may form a **candidate cluster** given matching sink/commit, yet still verify whether Semgrep matched structure only while CodeQL shares the exact source and root cause. Once the same cause is confirmed, merge tickets while preserving both pieces of evidence.

**2.** Not yet. A marker appearing in an HTML response might be escaped or never reach a sink.

**3.** D2 shows the data was **parsed into an HTML node** in the DOM along that tested path; it corroborates data reaching an HTML-parsing sink. However, it does not automatically prove script execution or failure of all defense layers.

**4.** No. HTTP 500 can come from validation, database, gateway, or unrelated errors. You need route mapping, request/response, code path, and error origin.

**5.** No. Commit `c2` might not even be inside deploy `d1`. Require **build provenance** and diff checks between `c1`/`c2` before linking.

**6.** No. Retest behavior on `/notices` against the fixed deployment, check CodeQL rule/coverage, and triage S3/D3 separately. A single Semgrep alert vanishing **does not confirm** all related issues are fixed.

### Additional Practice Exercise

Build a correlation table with columns:

~~~text
Correlation ID | Observation IDs | Hypothesis
Evidence verified | Evidence missing | Relationship status
Owner | Next check | Expected retest | Deadline
~~~

A strong solution will never mark **linked-confirmed** for every CWE-matching pair. For S3/D3 lacking build/route/evidence, keep **candidate** or **not-related** after investigation rather than stuffing an observed URL onto the CodeQL finding.

## 21. Common Triage Errors

| Error | Consequence | Correct practice |
| --- | --- | --- |
| Same CWE means same bug | Merges two independent root causes | Link by evidence/call paths and deployment |
| Two tools report High so inflate risk | Double-counts severity | Assess business impact independently |
| No DAST alert -> SAST false positive | Misses untested branches | Check coverage/role/rule/fixtures and code paths |
| No SAST finding -> DAST wrong | Ignores runtime/config or missing rules | Verify HTTP/side effects and SAST scope |
| Match URL to file by name | Wrong service/route mapping | Reconcile router, gateway, build, and authorized telemetry |
| Compare only by branch or date | Non-equivalent code/deployments | Use commit/image digest/deploy provenance |
| Treat 200/500 as injection proof | False positives from unrelated errors | Identify cause, parameter, DB/runtime evidence |
| Treat reflected marker as XSS | Overstates severity | Inspect HTML context, DOM, and defenses |
| Treat HTTP 403 as authorization PASS | Could be CSRF or pre-error side effects | Test principal/permissions and state |
| Merge alerts and delete raw evidence | Breaks audit/retest capability | Keep raw observations and history links |
| Treat correlation confirmed as fixed | Closes tickets prematurely | Correlation status differs from remediation status |
| Retest only one URL of shared helper | Other routes remain buggy | Test every related caller/route/role |
| Run DAST out of scope to prove it | Causes load or mutates data | Authorized staging, synthetic data, RPS/budgets |
| Paste tokens or PII into correlation tickets | Creates a new incident | Redact, RBAC, retention, and evidence refs |
| Use falling finding counts as sole KPI | Looks clean due to skipped scans | Track scan coverage, rulesets, and triage quality |

## 22. SAST–DAST Correlation Handoff Checklist

**Raw observations**

- [ ] Tool/version/rule ID and safe raw outputs captured for both sides.
- [ ] SAST includes repository, commit, file/line, and source–sink where supported.
- [ ] DAST includes scheme/host, method, route, role, deployment, and HTTP evidence.
- [ ] Tokens, cookies, API keys, and personal data masked from public artifacts.
- [ ] Scan/build/parse/auth coverage and tool errors verified.

**Verifying links**

- [ ] Shared CWE or rule name never used as sole proof.
- [ ] Reconciled deploy/image -> source revision; noted any differences.
- [ ] Checked route/controller/service/sink mappings rather than guessing from URL names.
- [ ] Verified role, tenant, fixtures, feature flags, and operation logic.
- [ ] Considered alternate causes of DAST behavior.
- [ ] Distinguished static source–sink from runtime request/response.
- [ ] Accounted for one-to-many, many-to-one, and unpaired findings.

**Triage and remediation**

- [ ] Correlation status kept distinct from finding verdict and fix status.
- [ ] Standalone findings still handled even without a counterpart match.
- [ ] True positive/false positive/needs information carry rationale and evidence.
- [ ] Priority reflects real impact, not summed alert counts/severities.
- [ ] Merged tickets retain all observation IDs, URLs/callers, and evidence sources.
- [ ] Fixes target root cause with unit/integration regression tests.
- [ ] DAST retest runs on the **fixed deployment** with exact role/operation.
- [ ] Owner, deadline, and approved exceptions recorded for accepted risks.

**CI/CD**

- [ ] Pipeline stores ruleset, build provenance, scan scope, and coverage.
- [ ] Silence from SAST or DAST never treated as absolute negative proof.
- [ ] Tool failures, incomplete auth, or incomplete coverage never turn into PASS.
- [ ] Auto-correlation only suggests links when evidence is incomplete.
- [ ] Merge/split history preserved and verdicts updated as new evidence arrives.
- [ ] Dashboards can explain **why** two findings were linked.

## Key Takeaways

**SAST and DAST provide complementary evidence rather than identical copies of the same reality.** Semgrep and CodeQL observe **code, locations, and data paths under static models**; OWASP ZAP observes **requests/responses and behavior on a deployed build under specific roles, data, and scope**. Treat cross-side linking as a **verifiable hypothesis**, reconciling source revisions, routes, sinks, principals, fixtures, and root causes before merging. **Shared CWEs are insufficient to deduplicate, absent alerts cannot refute bugs, and severities must never be summed or averaged.** Keep raw evidence, correlation status, and remediation status separate; prioritize by real impact, then retest both code and all runtime flows after fixing. That makes triage and CI/CD reflect real risk rather than merely producing dashboards with fewer alerts.
