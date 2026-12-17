# Finding Dossiers, Exceptions, and Closure Decisions

## 1. Context: Disappearing Alerts Do Not Mean Vulnerabilities Are Closed

During a security testing cycle, **Semgrep** finds a string-concatenated SQL query in a Java controller, **CodeQL** shows a dataflow path from the request to the SQL query, and **OWASP ZAP** reports a suspicious response from an endpoint in the staging environment. Engineers create three tickets: one person marks it *false positive*, another fixes one line of code, and another requests an exception due to an upcoming release. Two days later, the dashboard displays **0 open security findings**.

Does that truly mean every vulnerability has been resolved? Not necessarily. All three tools might be reporting **a single root cause**, the ZAP request might have been unauthenticated, the fix might not have been deployed to the tested build, and a time-bound **risk acceptance** must not be recorded as *fixed*. Without a shared dossier, the team easily loses evidence, closes the wrong issue, or merges a PR simply because a status was changed manually.

This hands-on exercise belongs to the **Hands-on Exercises** chapter of the **DEVSECOPS_SAST_DAST** module. The module guides learners on distinguishing SAST and DAST, verifying vulnerabilities with Semgrep, CodeQL, and OWASP ZAP, and integrating checks into CI/CD. This lesson focuses on the **finding dossier** and three distinct decisions: **verifying an alert**, **granting a controlled exception**, and **closing an issue based on remediation and re-verification evidence**.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Link outputs from SAST, DAST, source code, builds, and tests into **an auditable dossier**.
2. Distinguish **observation, hypothesis, confirmed finding, risk exception, remediation, and closure**.
3. Design required fields: **asset, owner, source/sink, endpoint, environment, commit, rule ID, evidence, impact, priority, and SLA**.
4. Classify **true positive, false positive, duplicate, not applicable, needs verification, and scan/setup failure** using clear criteria.
5. Determine **who has authority** to verify, fix, approve risk, adjust gates, and make closure decisions.
6. Write an **exception request** with scope, rationale, compensating controls, approver, expiration date, and reopen conditions.
7. Verify fixes using **source diffs, tests, same-scope re-scans, deployment of the correct revision, and negative controls**.
8. Create a **closure record** without losing history, original reports, or accepted-risk decisions.
9. Apply fail-safe rules for CI/CD: **scanner errors, missing coverage, or stale evidence must never become PASS**.
10. Practice one **confirmed SQL risk** case, one **invalid DAST** case, one **evidenced FP** case, and one **expired exception** case.

### 1.2. Session Deliverables

| Deliverable | What Does It Prove? |
| --- | --- |
| **Observation inventory** | Knows which result came from which tool and when |
| **Finding dossier** | Contains root cause, affected assets, impact, and evidence |
| **Triage table** | Every alert has a status, reasoning, and reviewer |
| **Exception request** | Exceptions are not confused with vulnerability fixes |
| **Remediation + verification record** | Fixes the right code/asset and re-verifies with controls |
| **Closure decision** | Has a decision maker, criteria, date, and audit trail |
| **CI gate proposal** | Can enforce rules on PRs/releases without failing open |

All IDs, token placeholders, timestamps, and lab metrics in this lesson are **simulated data**. Do not present illustrative results as if a scanner had actually been run.

## 2. Concepts to Distinguish Before Practicing

An **alert** is usually raw output from a tool. A **finding** is an issue identified by the team after correlating multiple pieces of evidence. An **exception** is a governance decision allowing deviation from normal process under specific conditions; **it does not make the issue disappear**. **Closure** is a conclusion on the handling status of a finding backed by corresponding evidence criteria.

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Observation** | What did the tool/test observe? | Semgrep matched SQL concatenation on line 42 |
| **Hypothesis** | Why might the observation be security-relevant? | HTTP input might reach SQL syntax |
| **Finding** | What underlying issue needs tracking? | JDBC call builds an unparameterized query |
| **Verification** | What is confirmed, and how? | Source→sink path carries untrusted input |
| **Severity** | If the issue is real, how does it affect the asset? | Order data disclosure or modification |
| **Priority** | What must be done, and within what timeframe? | Block PR and fix before merge |
| **Exception** | Why is a conditional deviation allowed? | Temporary deferral in legacy lab with compensating controls |
| **Remediation** | What is fixed at the root cause? | Use SQL parameter binding |
| **Regression proof** | Does the fix preserve functionality and protect the security property? | Valid category test and binding check pass |
| **Closure decision** | Are policy criteria met to close the issue? | Fixed on exact commit, healthy re-scan, reviewer approved |
| **Audit trail** | Who decided, on what data, and when? | Decision record and linked evidence digest |

### 2.1. Four Things Never to Equate

- **No remaining alert** does not automatically mean **fixed**: the rule might be disabled, the module not scanned, or the baseline changed.
- **Not reproducible in staging** does not automatically mean **false positive**: authentication sessions, data, or deployments may be wrong.
- **Accepted risk** does not automatically mean **closed as fixed**: the vulnerability may still exist and the exception must expire.
- **Security hotspot reviewed** does not automatically mean **vulnerability remediated**: reviewing and fixing are two different activities.

### 2.2. Flow from Evidence to Decision

~~~mermaid
flowchart TD
  A["SAST/DAST observation"] --> B["Check provenance + scan health"]
  B --> C{"Is evidence valid?"}
  C -->|No| X["INVALID / SETUP FAILURE; fix the check"]
  C -->|Yes| D["Create hypothesis and finding candidate"]
  D --> E["Read code, policy, and runtime controls"]
  E --> F{"Triage outcome"}
  F -->|Confirmed| G["Fix or properly authorized exception"]
  F -->|Disproved| H["FP with reasoning/reviewer"]
  F -->|Duplicate| I["Link canonical finding"]
  F -->|Uncertain| J["Needs verification + owner"]
  G --> K["Check regression + revision provenance"]
  K --> L{"Eligible for closure?"}
  L -->|No| M["Remain OPEN / HOLD"]
  L -->|Yes| N["Closure record + audit"]
~~~

## 3. Lab Scope and Safety

The entire exercise is designed for an **isolated repository and runtime environment** using **synthetic data**. Learners do not need to send exploit payloads to real systems; most evidence can be evaluated from source code, simulated reports, and API tests authorized by the lab owner.

### 3.1. Testing Contract

| Component | Lab Rules |
| --- | --- |
| Repository | Only the `orders-security-lab` repo assigned by the lab owner |
| Source code | Contains intentionally vulnerable examples; do not deploy publicly |
| DAST target | Only owner-approved isolated staging |
| Accounts | `user-a-lab`, `user-b-lab`; tokens issued by test IdP |
| Database | Synthetic orders A1/B1, containing no real user data |
| Methods | Read-only by default; POST/PATCH require separate approval |
| Request budget | Defined by lab owner; no fuzzing/bruteforcing |
| Stored data | Redacted, access-controlled, with defined retention |
| Stop condition | Wrong host, real data, unexpected 429/5xx, side effects |
| Cleanup | Revoke test sessions and verify synthetic fixture state |

Do not assume **staging** is inherently safe: staging may use a real IdP, email service, or message bus. Without an approved environment, use only the **offline evidence cards** in this lesson; never scan unauthorized services.

### 3.2. Impact-Limiting Procedure

1. Confirm **host, source revision, tenant, role, and operation** before acting.
2. Use synthetic data, short-lived tokens, and a **read-only baseline** whenever possible.
3. Store **trace IDs and metadata**; do not copy raw Authorization/Cookie headers into dossiers.
4. If unexpected results contain non-fixture data, **stop and notify the owner**—do not keep reading.
5. Never use automated DAST results to grant exceptions or close issues without a reviewer.
6. Never allow vulnerable lab code snippets to be deployed to production.

## 4. Lesson Inputs: Three Finding Types and One Inconclusive Case

Assume the team manages the **orders-api-lab** Java Spring application, with source code at revision **R1** and staging image **IMG-R1**. The table below is a **learning fixture provided by the author**, not actual output from Semgrep/CodeQL/ZAP.

| ID | Source | Simulated Evidence Card | Decision Required |
| --- | --- | --- | --- |
| **OBS-S01** | Semgrep | Matches raw SQL concatenation in `OrdersController` | Is this a real source-level issue? |
| **OBS-S02** | CodeQL | Dataflow HTTP `category` → JDBC `query` | Duplicate of OBS-S01 or different root cause? |
| **OBS-D01** | ZAP | `GET /lab/orders/A1` as user B returns `200` | BOLA or wrong test identity? |
| **OBS-S03** | Lab Semgrep rule | Concatenation of two constant strings in SQL fixture | False positive or code risk? |
| **OBS-S04** | Semgrep | Old match in legacy export helper | Can a time-bound risk acceptance be requested? |

### 4.1. Lab Ground Truth

So learners can draw conclusions **without guessing**, the lab owner confirms:

- `R1` has raw SQL value concatenation on the search endpoint.
- `R2` fixes it using a prepared query with parameter binding.
- `A1` belongs to `user-a-lab`, `B1` belongs to `user-b-lab`; there is no shared access permission.
- The initial DAST capture OBS-D01 was collected **after test session B had expired**, so it is insufficient to judge authorization.
- OBS-S03 only concatenates **literal constants** and receives no external input.
- OBS-S04 exists in a legacy module the team plans to replace; it **must not automatically be marked fixed** even if a risk acceptance decision exists.

### 4.2. Simulated Environment Diagram

~~~text
Repository orders-security-lab (R1 -> R2)
  src/main/java/lab/orders/OrdersController.java
  src/main/java/lab/orders/LegacyExportService.java
  src/main/java/lab/orders/OrderRepository.java
  src/test/java/lab/orders/...
         |
         +-- Semgrep JSON/SARIF
         +-- CodeQL SARIF (Java query/database healthy)
         |
Staging (IMG-R1 -> IMG-R2)
  App API /lab/orders/{id} and /lab/orders/search
  Synthetic database (A1 owned by A; B1 owned by B)
  Test IdP subjects user-a-lab / user-b-lab
         |
         +-- ZAP reports and approved API assertions
         |
Evidence store / Case tracker (restricted)
  Observations -> canonical findings -> decisions -> closure
~~~

The goal is **dossier creation and decision-making**, without creating extra vulnerabilities or using out-of-scope attack techniques.

## 5. Building the Finding Dossier Lifecycle

A finding should not be managed with only **Open/Closed** states. The workflow must distinguish **insufficient evidence**, **verified**, **in remediation**, **awaiting fix verification**, **valid exception**, and **closed with rationale**.

### 5.1. Illustrative Internal State Model

| State | Entry Condition | Who Is Responsible? | Exit Condition |
| --- | --- | --- | --- |
| **NEW** | Tool or tester creates observation | Triage coordinator | Attach asset, owner, scan provenance |
| **NEEDS_TRIAGE** | Accuracy/scope not yet verified | Developer + AppSec | Has evidence and preliminary disposition |
| **NEEDS_VERIFICATION** | Signal exists but lacks policy/identity/path | Assigned reviewer | Add controls or close with scoped conclusion |
| **CONFIRMED** | Security property violated as described | AppSec reviewer | Create remediation or exception |
| **FIX_IN_PROGRESS** | Has owner and remediation plan | Developer | Fix submitted for review |
| **AWAITING_VERIFICATION** | Fix commit/deploy exists but not re-verified | Independent reviewer | Re-scan/tests on right build or return for fixes |
| **RISK_ACCEPTED** | Properly authorized, unexpired exception | Risk owner | Expires, exposure changes, or fixed |
| **CLOSED_FIXED** | Root cause resolved and adequately verified | Reviewer with closure authority | Has evidence provenance and closure audit |
| **CLOSED_FP** | Hypothesis disproved with evidence | Reviewer | Reopenable if code/rule/context changes |
| **CLOSED_DUPLICATE** | Clear canonical issue still tracked | Triage coordinator | Canonical issue is source of truth |
| **NOT_APPLICABLE** | Grounded basis that component does not apply | Reviewer/owner | Reopen if scope changes |

These labels are a **learning taxonomy**, not mandatory statuses in Jira, GitHub, GitLab, or scanner APIs. In practice, teams can combine **status + resolution + custom fields** to preserve all semantics.

### 5.2. State Transition Rules

~~~mermaid
flowchart TD
    A["NEW"] --> B["NEEDS_TRIAGE"]
    B --> C{"Analysis result?"}
    C -->|Insufficient evidence| D["NEEDS_VERIFICATION"]
    D --> B
    C -->|Confirmed| E["CONFIRMED"]
    C -->|False hypothesis| F["CLOSED_FP"]
    C -->|Same root cause| G["CLOSED_DUPLICATE + canonical link"]
    E --> H{"Handling action"}
    H -->|Fix| I["FIX_IN_PROGRESS"]
    I --> J["AWAITING_VERIFICATION"]
    J -->|Regression passes| K["CLOSED_FIXED"]
    J -->|Evidence insufficient| I
    H -->|Approved exception| L["RISK_ACCEPTED (time-bound)"]
    L -->|Expired / exposure changed| E
    L -->|Fixed and verified| K
~~~

**RISK_ACCEPTED must never be published under the label “fixed”.** If an issue tracker forces accepted risks into a Closed status, it needs **a separate resolution, exception ID, expiration, and reopen automation** to avoid losing accountability.

### 5.3. Minimum Invariants

~~~text
Invariant 1: An unverified finding must never be treated as a false positive by default.
Invariant 2: A rule/exclusion change alone is not root-cause remediation.
Invariant 3: An exception must have owner, approver, scope, and expiry; otherwise it is invalid.
Invariant 4: CLOSED_FIXED requires fix evidence + independent verification.
Invariant 5: Scanner errors/missing scope must not produce a PASS result.
Invariant 6: Never delete observation history when merging or closing a finding.
~~~

## 6. Identification, Linking, and Deduplication

Tools use different IDs. Semgrep provides a **rule/check ID**, CodeQL has a **rule/query ID**, and ZAP has an **alert/plugin ID**, none of which serve as a global vulnerability identifier. Create a dedicated **canonical finding ID**, such as `SEC-ORDERS-017`, and link observations to it.

### 6.1. Linking Diagram

~~~text
SEC-ORDERS-017 (canonical finding)
  |-- OBS-S01: Semgrep at OrdersController.java
  |-- OBS-S02: CodeQL flow into JDBC query
  |-- Lab code review: source -> concatenation -> sink
  |-- Fix PR: R1 -> R2
  |-- Verification: source review + regression + SAST re-scan
  '-- Closure event: independent AppSec approval

SEC-ORDERS-018 (separate finding)
  |-- OBS-D01: preliminary ZAP response
  '-- Setup status: AUTH_EXPIRED; verification pending
~~~

**OBS-S01 and OBS-S02 are merged only** when they share the same root cause, source revision, sink, and affected code region. If CodeQL reveals **a second path through another helper**, evaluate whether that path requires its own fix rather than deduplicating by rule name.

### 6.2. What Should a Correlation Key Contain?

| Component | Role |
| --- | --- |
| Repository/project key | Prevents merging issues across two different codebases |
| Exact source commit | Distinguishes code before and after remediation |
| Canonical code location | Identifies where the root cause is fixed |
| Source/sink or operation | Distinguishes multiple flows within the same file |
| Affected asset/environment | Binds impact and blast radius |
| Rule/query/alert IDs | Preserves traceability back to reporting tools |
| Reviewer correlation rationale | Explains why two observations were linked |

Do not rely solely on **line number**: adding one import line shifts line numbers without changing the root cause. Do not rely solely on **file hash**: a single file can contain multiple independent issues.

## 7. Evidence and Provenance: Proving What Is Claimed

A finding dossier must allow another reviewer to answer: **which code is affected, by which check, with sufficient scope, and does the observation match the business contract?** A red warning screenshot is not enough.

### 7.1. SAST Provenance

~~~yaml
# Simulated evidence manifest, not a Semgrep/CodeQL API schema.
sast_observation:
  observation_id: OBS-S01
  tool: semgrep
  tool_version: record_actual_version
  rule_id: lab.java.jdbc-direct-concat
  ruleset_digest: sha256-of-approved-ruleset
  repository: orders-security-lab
  source_commit: R1-lab-placeholder
  analyzed_paths: [src/main/java]
  required_modules: [orders-api, shared-auth]
  scan_health: HEALTHY_only_after_verified
  file: src/main/java/lab/orders/OrdersController.java
  line: record_actual_line_from_report
  report_reference: restricted-artifact-id
~~~

This is a **template to be populated from an actual run**. If no run occurred, do not fabricate `HEALTHY` or a specific version. In multi-module Java repos, **selecting a target directory** does not prove modules were parsed and analyzed by rules successfully; inspect diagnostics, skipped files, and rule inventory.

### 7.2. DAST Provenance

~~~yaml
dast_observation:
  observation_id: OBS-D01
  tool: zap
  tool_version: record_actual_version
  environment: isolated-orders-staging
  deployed_image: IMG-R1-lab-placeholder
  test_actor: user-b-lab
  account_state: must_be_validated
  operation: GET /lab/orders/A1
  authorized_scope: approved_lab_only
  fixture: A1-owned-by-user-a-lab
  positive_control: GET /lab/orders/B1
  response: store_redacted_status_and_business_fields
  auth_setup: AUTH_EXPIRED_in_initial_sample
  report_reference: restricted-artifact-id
~~~

A ZAP alert on `GET /lab/orders/A1` does not prove a BOLA test was valid. You need to know **the token's subject/tenant, authentication timing, object ownership, sharing policy, response body, and API controls**. Status 200 may be an HTML login or cached page; status 403 may come from CSRF/WAF rather than an ownership guard.

### 7.3. Three Distinct Levels of Evidence

| Level | Example | Permitted Conclusion |
| --- | --- | --- |
| **Tool observation** | Semgrep matches `$A + $B` | Code matches a rule pattern |
| **Reviewed source proof** | Untrusted HTTP input reaches raw SQL execution | Verified design defect along source path |
| **Controlled runtime proof** | API call with valid identity/fixture violates policy | Incorrect security property behavior in tested environment |

Do not write “DB exploited” if you only have source proof. Do not claim DAST proved safety for all tenants if only one identity and one fixture were tested.

## 8. Protecting the Dossier: What Data May Be Retained?

A dossier can contain **source paths, query snippets, raw HTTP, Cookies, Authorization headers, tenant IDs, customer data, or credentials**. Collecting security evidence must not create new risk.

### 8.1. Three Data Tiers

- **Public/approved summary:** vulnerability class, component, severity, general fix, without exposing source/secrets.
- **Internal case record:** source paths, review notes, redacted requests/responses, commit links, and reviewer decisions.
- **Restricted raw evidence:** only when strictly needed, with approved access, TTL, and deletion plan; never paste raw tokens into tickets.

### 8.2. Redacted Request Example

~~~http
GET /lab/orders/A1 HTTP/1.1
Host: app.lab.example.test
Authorization: Bearer [REDACTED_TEST_TOKEN_B]
Cookie: [REDACTED]
Accept: application/json
X-Lab-Trace: LAB-017

~~~

These values are only a **redacted example**. The dossier verifies the subject via **test identity, `/lab/me`, or authorized logs**, rather than raw tokens inside ticket text. If non-fixture PII appears, stop, classify, and notify the owner.

### 8.3. Store the Minimum Needed for Reproducibility

| Component | Must Keep | Should Not Retain Broadly |
| --- | --- | --- |
| SAST | Rule/query ID, file/path, commit, source→sink, scan health | Whole private repository dump |
| DAST | Actor/tenant, operation, fixture, status, relevant business fields | Live Authorization/Cookie/refresh tokens |
| CI | Pipeline run ID, image digest, exit/status, result digest | Secret environment variables |
| Decision | Reviewer, date, reason, exception/closure reference | Unrelated raw customer records |

A report may **retain metadata longer than raw HAR files**, subject to retention schedules and applicable policy. Closing an issue does not permit deleting evidence under an **incident/legal hold**; conversely, do not retain raw credentials indefinitely just because a ticket is tagged “security”.

## 9. Reading a Semgrep Alert in a Finding Dossier

Semgrep typically provides **rule ID, location, message, severity, and additional details depending on engine/ruleset**. A pattern rule for string concatenation may have **lower precision than a taint rule**; looking at WARNING/ERROR severity alone is insufficient to declare an issue verified.

### 9.1. Vulnerable Java Fixture

~~~java
// VULNERABLE EXAMPLE. Only for use in an isolated training repository.
@GetMapping("/lab/orders/search")
List<OrderRow> search(@RequestParam String category) {
    String sql = "SELECT id, owner FROM lab_orders WHERE category = '" + category + "'";
    return jdbcTemplate.query(sql, orderRowMapper);
}
~~~

SAST evaluation must examine the **source** `@RequestParam category` (controlled by the HTTP caller), the **SQL syntax construction point**, and the **sink** `jdbcTemplate.query`. This is a **source-level unsafe SQL composition**; no exploit payload is needed to see why parameter binding is required.

### 9.2. Triage Question Set

| Question | Evidence Needed |
| --- | --- |
| Is the input truly user-controlled? | Controller/request binding path |
| Does mapping/allowlisting turn it into a safe constant? | Validation implementation |
| Where is input inserted into SQL syntax? | Line constructing `sql` |
| Which statement does the sink execute? | JDBC API signature/overload |
| Is the code deployed in the target build? | Build/commit/module inventory |
| Are there other paths via helpers? | References/callers in scope |
| Did the tool scan all required modules? | Semgrep diagnostics, skip list |

Sample conclusion: **Confirmed source-level unsafe SQL query construction, needs remediation**. Do not state “SQLi successfully exploited” without corresponding runtime evidence.

### 9.3. A Narrow Local Rule Example

~~~yaml
# Pattern rule example; does NOT automatically infer taint paths.
rules:
  - id: lab.jdbc-concat-direct
    languages: [java]
    severity: WARNING
    message: Direct SQL string concatenation; review source and sink.
    pattern: $DB.query($LEFT + $RIGHT, ...)
~~~

This rule may **fail to match** if SQL is concatenated into a `sql` variable first and then passed to `query(sql, ...)`. That illustrates why **0 matches from a pattern rule do not prove absence of risk**. When using taint-tracking rules, confirm that the Semgrep version, ruleset, and framework models actually support the dataflow path under review.

## 10. Reading CodeQL Paths and Confirming Shared Root Cause

CodeQL can output **SARIF with result locations and code flows** when supported by the corresponding query. However, results depend on **CodeQL database extraction, language/version, query suite, source/sink models, and query pack**; complete dataflow is not guaranteed by default.

### 10.1. Simulated Path

~~~text
CodeQL OBS-S02 (illustrative)
  source: OrdersController.search(@RequestParam category)
      |
      v
  concatenation: "SELECT ..." + category
      |
      v
  sink: JdbcTemplate.query(sql, mapper)
  file: OrdersController.java
  revision: R1
~~~

If Semgrep's OBS-S01 and OBS-S02 describe this same source, sink, location, and root cause, they can be **linked into one canonical finding `SEC-ORDERS-017`**. Keep both observations to show **how two detectors observed the issue**, without creating two independent remediation tickets.

### 10.2. Three Conditions Before Trusting a CodeQL Path

1. **Valid database:** did Java extraction actually process the controller, dependencies, and required generated sources?
2. **Valid query:** which query/security suite ran, what pack version was used, and were there errors or partial results?
3. **Valid path:** did the reviewer open the source at the exact revision and understand steps through wrappers and sanitizers?

A `CodeQL 0 results` outcome caused by a database missing a module **must not be used to refute** a source-level risk already verified by Semgrep or a human reviewer.

### 10.3. When Not to Merge?

Suppose CodeQL finds an additional path from **message queue input** to a different repository method. Although both are SQLi, the two flows may require fixes in two different methods. The dossier must record **affected paths**; merge only if one remediation removes the shared root cause and the reviewer confirms no coverage is lost.

## 11. Reading a ZAP Alert: 200, 403, or 500 Is Not Yet a Conclusion

In the lab, ZAP produces OBS-D01: `GET /lab/orders/A1` has a recorded `200` response. Beginners might immediately call it **Broken Object Level Authorization (BOLA)** because actor B is not expected to read object A. However, the evidence card notes **session B had expired** when the request was sent, so there is no proof actor B was authenticated and the business handler returned A1.

### 11.1. Control Matrix for API Authorization

| Case | Actor | Object | What Must Be Observed | Role |
| --- | --- | --- | --- | --- |
| P1 | user-a-lab | A1 | Success and body is A1 | Owner positive control |
| P2 | user-b-lab | B1 | Success and body is B1 | Positive proof of B session |
| N1 | user-b-lab | A1 | No private fields of A1 disclosed | Negative authorization test |
| P3 | user-b-lab | /lab/me | Subject/tenant B is right and session valid | Authentication control |

Only when **P2/P3 are valid close in time to N1**, N1 hits the right endpoint, object A1 has verified ownership ground truth, and the response contains forbidden data is there grounds to verify a violation. Status **200 HTML login** is a setup problem, while **403 from CSRF/WAF** does not prove the object guard works.

### 11.2. Conclusion for OBS-D01

~~~text
Observation: 200 reported for /lab/orders/A1.
Missing proof:
  - valid user-b-lab identity at request time
  - business JSON of A1 rather than login/index response
  - owner/tenant policy and cache behavior
Disposition:
  INVALID_AUTH_SETUP / NEEDS_VERIFICATION
  NOT CONFIRMED BOLA
Next action:
  Re-establish approved test session and controls in isolated lab.
~~~

Do not assign `FALSE_POSITIVE` right away; a **setup failure** does not disprove the hypothesis. Do not rotate tokens on your own, switch IPs, or throttle up requests to bypass rate limits. Without an approved environment/identity, record **NOT_TESTED**.

### 11.3. DAST and Root-Cause Evidence

Even when B truly reads A1 in a test environment, the root cause could be a **missing authorization guard**, **shared cache leakage**, **session mixing**, or a sharing policy. Record evidence of the **response body, actual principal, Cache-Control/Vary headers, trace ID, and deployment image** before concluding the root cause and choosing the proper fix.

## 12. Evidence and Verification Status Matrix

Before allowing a finding to move from **NEEDS_TRIAGE** to **CONFIRMED**, the reviewer must evaluate both **measurement reliability** and **hypothesis confidence**.

| Case | Valid Scan/Test? | Hypothesis Evidence | Appropriate Classification |
| --- | --- | --- | --- |
| Semgrep flags raw SQL concat; code review shows HTTP source and JDBC sink | Yes if required files/rules were scanned | Clear source-level path | Confirmed source issue |
| Semgrep flags concat of constants only | Yes | No untrusted source | FP if rule claims injection |
| CodeQL 0 results but extraction missed `OrdersController` | Insufficient | No path due to missing input | SCAN_COVERAGE_FAILURE |
| ZAP 200 HTML login | Insufficient business authentication | Did not reach order handler | AUTH_SETUP_FAIL |
| ZAP valid B session, B reads A1 private data against policy | Yes when controls suffice | Runtime violation | Confirmed candidate, owner review |
| ZAP 500 on unusual input | May have hit the right route | Root cause unclear | Needs verification |
| Two rules, same root cause, same asset | Yes | Duplicate remediation path | Duplicate observation |
| Finding involves method not deployed in target build | Possibly | Needs deployment proof | Not applicable or legacy risk review |
| Issue exists, authorized person approves exception | Evidence retained | Issue unfixed | RISK_ACCEPTED, not CLOSED_FIXED |

### 12.1. Precise Terminology to Record

- **Confirmed in source**: dangerous code structure verified at a specific location.
- **Confirmed in authorized staging**: incorrect behavior directly observed using approved test identities/fixtures.
- **Suspected/needs verification**: missing data path, policy, or controls.
- **Not reproducible**: retry did not succeed; not enough to refute the hypothesis.
- **False positive**: specific evidence disproving the rule's hypothesis within that scope.
- **Fixed/verified**: remediation applied and appropriate re-checks run.

### 12.2. Preventing “Leaps in Logic”

~~~text
Observation: HTTP 500
Bad inference: "Confirmed SQL injection exploited."
Valid inference: "Server error observed; root cause unverified."

Observation: scanner returns 0 findings
Bad inference: "No vulnerabilities exist."
Valid inference: "No results under this valid scope/ruleset, if health confirmed."

Observation: warning dismissed
Bad inference: "Risk resolved."
Valid inference: "A workflow state changed; reviewer evidence still required."
~~~

## 13. False Positive Dossiers: Disproving the Hypothesis, Not Just Clicking Dismiss

A tool may report a finding falsely because a **rule is too broad**, a framework wrapper is inaccurately modeled, untrusted data is already handled by an appropriate mechanism, or the code only contains constants. When closing as **False Positive**, the reviewer must record **the exact logic that disproves the hypothesis**.

### 13.1. Two-Constant Case

~~~java
// Data does not come from user input.
String sql = "SELECT id FROM lab_orders WHERE active = " + "1";
jdbcTemplate.query(sql, rowMapper);
~~~

If a pattern rule labels this snippet as SQL injection, the reviewer can establish that **all concatenated parts are fixed literals**, with no source from HTTP or external data. That is an **FP candidate for the untrusted-input hypothesis**, provided the reviewer checked the **exact source version** and no other steps overwrite the variable.

### 13.2. Sample FP Record

~~~yaml
false_positive_decision:
  canonical_finding: SEC-ORDERS-019
  related_observation: OBS-S03
  rule_id: lab.jdbc-concat-direct
  scope: OrdersController.staticQueryFixture
  source_commit: R1-lab-placeholder
  hypothesis: untrusted_input_controls_sql_syntax
  disproving_evidence:
    - both_concatenated_parts_are_compiled_constants
    - no_untrusted_source_in_the_reviewed_path
  reviewer: assigned-appsec-reviewer
  status: CLOSED_FP
  revisit_if:
    - source_expression_changes
    - caller_or_dataflow_changes
    - rule_model_changes
~~~

This is an **illustrative** dossier, not an importable Semgrep schema. Do not reuse templates just because a message looks noisy; verify the **exact occurrence** reported by the tool.

### 13.3. Why Not Suppress the Entire Rule?

If you disable the SQL concat rule repo-wide because of one constant match, a subsequent PR concatenating HTTP input directly into SQL will go undetected by that rule. Valid solutions include **tuning the rule, adding a scoped suppression with rationale, or using a taint-aware rule**. Whenever changing rules, always test both **vulnerable positive** and **safe negative fixtures**, and record version/approver.

## 14. Duplicate, Not Applicable, and “Not Reproducible” Require Different Closures

### 14.1. Duplicate

Suppose `SEC-ORDERS-017` holds both OBS-S01 and OBS-S02. If an observation remains tracked in a separate system, it can be marked `CLOSED_DUPLICATE` with a **canonical link**, while the **canonical finding stays open** until the root cause is resolved.

A duplicate dossier requires:

- An existing canonical issue ID with an owner.
- Rationale explaining why both reports reflect the same root cause.
- No loss of affected paths or environments.
- No deletion of the original observation from the audit trail.
- Re-running all required tool paths per policy once the canonical issue is fixed.

### 14.2. Not Applicable

A rule may fire on code belonging to an **undeployed test fixture or generated sample**. Mark `NOT_APPLICABLE` only with **build/package/entry-point evidence**, not mechanically from filenames containing “test” or “legacy”. Legacy code can still lie on a runtime path.

### 14.3. Not Reproducible

When a DAST alert cannot be reproduced because a token expired, the staging image changed, or fixtures were reset, the proper status is **NOT_REPRODUCIBLE / NEEDS_VERIFICATION**, not automatically FP. Record the attempts within quota, auth/fixture status, target version, and retry conditions.

### 14.4. Comparing the Decisions

| Decision | Must Prove | Must Not Do |
| --- | --- | --- |
| **FP** | Specific hypothesis is false in defined scope | Ignore other paths just because one sample is safe |
| **Duplicate** | Same root cause and canonical finding still tracked | Delete a real issue or conflate two assets |
| **Not Applicable** | Component carries no risk within proven scope | Exclude production code just because it lives in a legacy folder |
| **Not Reproducible** | Not reproduced under documented conditions | Treat that as proof no vulnerability exists |

## 15. Assessing Severity and Business Impact

Rule severity and **impact on the asset** are not the same thing. Assessment should examine **exploitability/reachability, prerequisites, data classification, privileges, tenant isolation, security impact, and existing controls**. Do not invent a CVSS number without sufficient information or unless organizational policy specifies that methodology.

### 15.1. Dimensions to Examine

| Dimension | Question | orders-api Example |
| --- | --- | --- |
| **Asset criticality** | What data does the service hold or affect? | Orders and per-tenant access rights |
| **Exposure** | Internal, partner, or public API? | Search endpoint via public gateway |
| **Reachability** | Can it be called by an authenticated request? | Controller accepts HTTP `category` |
| **Privilege required** | Regular user, admin, or unauthenticated? | Regular user can call search |
| **Data sensitivity** | Private info or critical assets involved? | Synthetic order data in lab; real data could be sensitive |
| **Impact** | Confidentiality, integrity, availability? | Potential unauthorized read/modification of data |
| **Compensating controls** | Gateway, WAF, DB permissions, feature flag? | May reduce exposure but does not fix the code |
| **Evidence confidence** | Are source path and runtime both proven? | Confirmed source, runtime not tested |

### 15.2. Avoid Automatic Scoring from Alert Counts

Two reports for the same root cause do not double the severity. Conversely, a tool's low-severity issue might involve **cross-tenant exposure** and require escalation after checking business policy. Store **raw tool severity** and **assessed risk** separately so reviews can be revisited when the threat model changes.

### 15.3. Bounded Risk Conclusion Example

~~~text
Finding: SEC-ORDERS-017
Verification: confirmed source-level unsafe SQL composition
Asset exposure: API reachable by authenticated lab users
Potential impact: query manipulation depending on DB privileges
Runtime exploitation: not tested
Priority: remediation before merge under sample lab policy
Confidence: high for unsafe composition; not quantified for exploit impact
~~~

High **potential risk** does not justify claiming “successfully exploited” without evidence. Conclusions must preserve the distinction between a **confirmed root-cause pattern** and **full runtime exploitability**.

## 16. From Severity to SLA and Prioritization Decisions

A **remediation SLA** is an operational commitment of the organization that should align with severity/priority, asset lifecycle, release cadence, and contractual obligations. No single fixed day count fits every team.

### 16.1. Internal Matrix Example

| Illustrative Priority | PR Decision | Action |
| --- | --- | --- |
| **P0: confirmed blocking issue** | BLOCK/HOLD | Owner fixes or authorized risk escalation |
| **P1: high-impact suspected** | HOLD pending verification | AppSec verifies within review window |
| **P2: medium with control** | Per project policy | Create remediation item and deadline |
| **P3: low/legacy debt** | Do not auto-block every PR | Backlog with owner, review, and remediation schedule |
| **SCAN_FAILURE** | HOLD independent of P0–P3 | Platform/CI owner resolves scan |

This is a **learning policy**, not the default schedule of any organization. For actively exploited vulnerabilities or incident indicators, invoke **incident response/escalation** instead of standard SLAs.

### 16.2. Milestones to Record in the Dossier

~~~yaml
triage_sla_record:
  finding_id: SEC-ORDERS-017
  discovered_at: recorded_in_utc
  assigned_at: recorded_in_utc
  verification_due: from_approved_sla
  remediation_due: from_approved_sla
  owner: application_developer
  reviewer: appsec_reviewer
  escalation_if_missed: project_security_owner
  current_state: FIX_IN_PROGRESS
~~~

Do not set `due` from scanner ticket open time while ignoring how long the issue has existed if policy starts the clock at **first detected** or **confirmed**; choose the right anchor event and document it explicitly.

## 17. Roles, Separation of Duties, and Independent Approval

One person can write code, run scans, and file tickets; that does not mean they should **self-approve risk exceptions and self-close issues**. Separating responsibilities keeps decisions auditable.

### 17.1. RACI Matrix

R = Responsible; A = Accountable; C = Consulted; I = Informed.

| Activity | Developer | AppSec | App/Risk Owner | CI/Platform |
| --- | --- | --- | --- | --- |
| Ingest and link observations | R | A | I | C |
| Verify code/source path | R | A | C | I |
| Test runtime with test identities | R/C | A | C | C |
| Assess business impact | C | R | A | I |
| Fix root cause and regression tests | R/A | C | I | C |
| Approve evidenced false positive | C | A/R | I | I |
| Approve risk acceptance | I | C/R | A per policy | I |
| Adjust quality gate/ruleset | C | A/C | C | R |
| Verify fix and closure | R prepares | A verifies | I/C | C |
| Handle scanner/setup failure | C | C | I | A/R |

This assignment is **illustrative** and must be adapted to the organization. If one person wears multiple hats, require an **independent reviewer** or equivalent approval mechanism for high-risk decisions.

### 17.2. System Permissions to Separate

- **Create finding** does not automatically grant **resolve as FP**.
- **Update code** does not grant **approve fix verification**.
- **Request exception** does not grant **approve exception**.
- **Manage rule/profile** must not silently let one's own PR pass the gate.
- **Delete artifact** does not grant **delete audit history**.

Permissions across the issue tracker, scanner, CI status checks, and storage must align; merely typing an approver's name in YAML creates no control if anyone can edit that file.

## 18. Standardized Finding Dossier Template

A dossier should hold **identification, evidence, impact, remediation, and decision history** in one logical schema. It can live in an issue tracker, evidence platform, or permissioned file; the YAML example below is **reference documentation**, not an official Semgrep/CodeQL/ZAP API.

~~~yaml
finding_dossier:
  id: SEC-ORDERS-017
  title: Untrusted category used in raw SQL construction
  category: injection
  project: orders-security-lab
  assets: [orders-api]
  environment: approved-training-repository
  canonical_root_cause:
    source: OrdersController.search_request_category
    sink: JdbcTemplate.query
    description: HTTP_value_concatenated_into_SQL_syntax
  observations:
    - id: OBS-S01
      tool: semgrep
      evidence_ref: restricted-semgrep-report-id
    - id: OBS-S02
      tool: codeql
      evidence_ref: restricted-codeql-report-id
  provenance:
    source_revision: R1-lab-placeholder
    ruleset_version: verified-at-run
    required_modules_covered: verify-from-diagnostics
    scan_health: HEALTHY_only_after_verified
  risk:
    tool_severity: preserve_each_observation
    assessed_priority: P0_sample_policy
    impact_rationale: potential_data_access_beyond_intended_query
    runtime_exploit_verified: false
  triage:
    status: CONFIRMED_SOURCE_LEVEL
    reviewer: assigned_appsec
    verified_at: recorded_datetime
    rationale: HTTP_source_to_raw_SQL_syntax
  remediation:
    owner: orders_developer
    target_fix: parameter_binding
    due_at: approved_policy_due
    fix_commit: null
  exception:
    active_id: null
  closure:
    state: OPEN
    closure_reason: null
    verified_revision: null
    verified_by: null
  evidence_handling:
    classification: confidential
    storage: approved_restricted_evidence_store
    retention: approved_policy
~~~

### 18.1. Mandatory Fields by Group

| Group | Non-Omittable Fields |
| --- | --- |
| Identity | Canonical finding ID, project, asset, title, category |
| Observation links | Tool IDs, report references, time/revision |
| Reproduction/context | Source path or endpoint, actor, environment, fixture |
| Verification | Evidence, reasoning, reviewer, outcome, and limitations |
| Risk | Tool severity, assessed impact, priority, due date |
| Ownership | Developer, AppSec reviewer, risk approver when needed |
| Remediation | Plan, code/build revision, tests, and owner |
| Exception | ID, status, approver, expiry, and compensating controls |
| Closure | Resolution, verifier, date, evidence digests |
| Audit/data | Classification, access/retention, and history |

Do not invent fake values just to “fill every field”. If a detail is unknown, use **UNKNOWN/NEEDS_VERIFICATION with an owner**; never enter **false**, **0**, or **PASS** when actual data has not been verified.

## 19. Remediation Record: Fix the Root Cause, Not Dashboard Colors

Once a finding is verified, the ticket must describe **where the flaw is, how it is fixed, and what checks prove the fix works**. “Suppress warning” or “lower severity to INFO” is not root-cause remediation.

### 19.1. SQL Value Injection Fix Example

Unsafe R1 code:

~~~java
String sql = "SELECT id FROM lab_orders WHERE category = '" + category + "'";
return jdbcTemplate.query(sql, rowMapper);
~~~

R2 code using a **bound SQL value**:

~~~java
String sql = "SELECT id FROM lab_orders WHERE category = ?";
return jdbcTemplate.query(sql, rowMapper, category);
~~~

This snippet only illustrates API usage; production code requires proper exception handling, authorization, paging, and other requirements. **Prepared binding handles values**, not dynamic table/column identifiers; identifiers require **allowlisting/mapping**.

### 19.2. Developer Checklist Before Requesting Review

- Fix targets the appropriate **root cause or sink/shared helper**, not just one path showing on the dashboard.
- Checked **callers, alternate routes, overloads**, and other modules using the helper.
- Business tests for valid categories still pass; do not fix by unjustifiably disabling the endpoint.
- Includes a **regression test verifying the SQL value is bound**, not just HTTP 200.
- Does not add a self-named “safe” sanitizer that fails to guarantee syntax separation.
- Build, commit, and PR have clear provenance; verify CI status belongs to the **exact revision**.
- Do not modify rulesets/source exclusions to make the issue vanish without separate review.

### 19.3. Sample Remediation Record

~~~yaml
remediation:
  finding_id: SEC-ORDERS-017
  owner: orders-developer
  root_cause: HTTP_category_joined_to_SQL_syntax
  chosen_fix: JDBC_parameter_binding_for_value
  affected_paths_reviewed:
    - OrdersController.search
    - OrderRepository.searchByCategory
  fix_commit: R2-lab-placeholder
  pull_request: training-pr-id
  regression_assertions:
    - valid_category_returns_expected_fixture
    - no_user_value_inserted_into_SQL_syntax
  rollout_target: isolated-lab-staging
  verification_status: AWAITING_VERIFICATION
~~~

Do not populate **`fix_commit`** with a branch name or ticket title. The reviewer must verify the **actual commit SHA** in the authorized project and the artifact name proving the fix.

## 20. Verification After Fix: Code and Runtime Closure Conditions

A finding can disappear after re-scanning because **files were excluded, the scanner failed, the rule ID changed, or the baseline was reset**. Therefore, verify along two axes: **remediation evidence** and **detection/verification coverage**.

### 20.1. R1 → R2 Verification Set

| Step | R1 (Before Fix) | R2 (After Fix) |
| --- | --- | --- |
| Source revision | Has SQL value concat | Has parameter binding |
| Rule/query set | Semgrep/CodeQL per manifest | Same/equivalent verified config |
| Scan health | Required Java paths analyzed | Required Java paths still analyzed |
| Finding at root cause | Observation present | Old pattern/path no longer present |
| Source code review | Input enters SQL syntax | Input passed as parameter |
| Unit/integration test | Controlled failure/ground truth if lab provides | Valid input and binding tests pass |
| Runtime staging | IMG-R1 if tested | IMG-R2 at exact source revision if tested |
| Closure | OPEN | Closed only after sufficient reviewer verification |

### 20.2. Verification Order

1. **Lock source:** inspect R1 → R2 diff and confirm PR was merged per process.
2. **Check build:** R2 compiles/tests cleanly; do not use a run from an earlier commit.
3. **Check scope:** all required modules and Semgrep/CodeQL rules ran.
4. **Re-scan:** evidence includes job ID, tool/rule version, healthy diagnostics, and valid report.
5. **Check regression:** tests verify the protected guard/property, not just general functionality.
6. **Check deployment when required:** staging image actually runs R2; do not test IMG-R1 and close for R2.
7. **Independent review:** reviewer compares evidence and documents what was proven and any limits.
8. **Audited closure:** `CLOSED_FIXED` status tied to fix revision, review, and date.

### 20.3. What If Runtime Cannot Be Re-Tested?

Sometimes a source-level finding is fixed, but staging cannot reproduce the runtime scenario. In that case, separate **“source-level remediation verified”** from **“runtime behavior not tested”**. Project policy may allow source-level closure or require HOLD awaiting DAST; never claim **“vulnerability eliminated in production”** without relevant deployment/proof.

### 20.4. Fix Closure Candidate Form

~~~yaml
closure_candidate:
  finding_id: SEC-ORDERS-017
  requested_resolution: CLOSED_FIXED
  source_before: R1-lab-placeholder
  source_after: R2-lab-placeholder
  fix_pr: training-pr-id
  source_review: parameter_binding_verified
  tests:
    business_regression: PASS
    binding_security_regression: PASS
  rescans:
    semgrep: HEALTHY_and_path_no_longer_reported
    codeql: CHECK_REQUIRED_QUERY_AND_SCOPE
  runtime_if_required:
    deployed_image: IMG-R2-lab-placeholder
    control_results: record_actual_outcome
  independent_reviewer: assigned-appsec
  closure_decision: PENDING_APPROVAL
~~~

Do not set `CLOSED_FIXED` before policy-required fields are truly verified; **PASS** values in this example represent expectations upon completing the lab, not results run in this conversation.

## 21. What Is an Exception, and When Should One Be Requested?

An **exception (exception/waiver)** is a conditional decision allowing non-compliance with a standard requirement for a limited scope. Two distinct types are often conflated:

- **Process exception:** a check cannot temporarily run due to infrastructure or tool capability, requiring compensating verification and a restoration deadline.
- **Risk acceptance:** a real finding that the risk owner accepts within a defined scope with rationale and compensating controls; it does not mean the vulnerability is fixed.

Never use **false positive** to bypass risk acceptance. If the issue is real, a reviewer cannot turn it into an FP by commenting “hard to fix before release”.

### 21.1. When Should an Exception NOT Be Granted?

- Unclear owner/approver, or the requester **self-approves**.
- Sensitivity, exposure, or legal/contractual obligations have not been checked.
- Signs of **active exploitation/incident** requiring urgent escalation.
- Missing scanner evidence because a **module was skipped** with no credible compensating check.
- Request for “permanent acceptance” with no review or expiration date.
- Compensating controls are merely promises with no enforcement or monitoring evidence.
- Exception scope is overly broad, e.g., disabling all SQLi rules repo-wide.
- Risk exceeds the approval authority defined by organizational policy.

### 21.2. Pre-Exception Review Questions

| Question | Evidence Needed |
| --- | --- |
| Is the issue real? | Finding and verification status |
| Why can it not be fixed yet? | Technical blocker/dependency and plan |
| What scope bears the risk? | Service, endpoints, tenants, environment, release |
| What compensating measures exist? | Guard, policy, rollout restriction, monitoring, isolation |
| What would increase the risk? | Changes to exposure, data, configuration, or assets |
| Who is accountable? | Risk owner and remediation owner |
| Who may approve? | Independent approver with appropriate authority |
| When does the exception expire? | Date, review cadence, automatic escalation |
| Are there external obligations? | Legal/compliance/contract consultation if needed |

### 21.3. Principle of Narrowing Exception Scope

An exception should apply only to a **specific finding/asset/revision/release window**. Expanding to a new endpoint, tenant, or version requires re-evaluation. Never carry a risk acceptance decision from **lab staging** into **production** automatically.

## 22. Auditable Exception Request Template

Suppose OBS-S04 is a **verified** finding in the lab's legacy export path. The team cannot finish replacing it before a training release milestone, but has blocked the feature for anyone outside an internal lab group. The exception request must accurately describe the **residual risk**, without calling it fixed.

~~~yaml
# Internal governance example, NOT an importable CI/issue-tracker API payload.
exception_request:
  id: EXC-LAB-006
  canonical_finding: SEC-ORDERS-020
  exception_type: risk_acceptance
  status: REQUESTED
  requested_by: orders-api-owner
  risk_owner: designated-application-risk-owner
  approver: independent-authorized-approver
  reason: legacy_export_replacement_not_ready_in_training_release
  evidence:
    triage: restricted-finding-reference
    source_revision: R1-lab-placeholder
    scanner_health: recorded
    threat_model: reviewed
  scope:
    service: orders-api-lab
    component: LegacyExportService
    environment: isolated-training-only
    affected_function: lab_legacy_export
    production_exposure: not_approved
  compensating_controls:
    - feature_not_exposed_outside_authorized_lab_group
    - lab_identity_role_allowlist
    - monitoring_and_audit_review
  validation:
    control_evidence: restricted-control-check-id
    reviewer: assigned-appsec
  milestones:
    fix_owner: assigned-developer
    remediation_due: approved-policy-date
    exception_expires: approved-expiry-date
    next_review: approved-review-date
  invalidate_on:
    - environment_or_exposure_change
    - control_failure
    - new_affected_endpoint
    - evidence_of_active_exploitation
  decision:
    approved_by: null
    approved_at: null
    decision: PENDING
~~~

Do not flip `status: REQUESTED` to `APPROVED` merely because all YAML fields are populated. A **real approval workflow**, an authorized approver, and evidence of active compensating controls are required.

### 22.1. Distinguishing Exceptions from Remediation Windows

A ticket whose `remediation_due` is two weeks away does not automatically allow a PR to merge if policy mandates **fix before merge**. An exception decision must exist **before bypassing a gate**, documenting its scope; do not grant retroactive approvals after an out-of-process release.

### 22.2. Tracking Compensating Controls

- Feature flags must be verified in the **exact environment and build**, not just in source code.
- Access restrictions must be tested using **positive/negative lab actors**.
- Monitoring requires real alerting/correlation, not just writing “logging exists”.
- Do not allow an exception to remain valid if a security control is altered or disabled.
- When a risk owner accepts partial risk, state the **residual risk** explicitly.

## 23. Expired Exceptions and Reopen Conditions

An active exception is a **temporary state**, not closed forever. Governance tooling should track expiry, owner, and controls, alerting ahead of expiration; once expired without valid renewal or fix, gates must not continue applying the old exception.

### 23.1. Control Cycle

~~~mermaid
flowchart TD
    A["Exception REQUESTED"] --> B{"Authorized approval?"}
    B -->|No| C["REJECTED; finding remains actionable"]
    B -->|Yes| D["APPROVED with scope + expiry"]
    D --> E["Periodic control/owner review"]
    E --> F{"Control failed or exposure changed?"}
    F -->|Yes| G["REOPEN / ESCALATE"]
    F -->|No| H{"Expired?"}
    H -->|No| E
    H -->|Yes| I{"Fixed or approved renewal?"}
    I -->|Fixed and verified| J["CLOSED_FIXED"]
    I -->|New approved exception| D
    I -->|Neither| G
~~~

### 23.2. Triggers to Encode in Automation

| Trigger | Impact |
| --- | --- |
| Expiration date approaching | Notify owner to prepare fix/review |
| Exception expired | Return to OPEN/HOLD per policy |
| Service moves staging → production | Require re-evaluation of exposure and authority |
| Shared helper called by new endpoint | Update affected paths and impact |
| Compensating control fails | Invalidate exception per policy and escalate |
| Risk owner changes or leaves project | Assign new owner/approval |
| Vulnerability fixed and verified | End exception and close issue with fix evidence |

### 23.3. Expired Exception Record

~~~text
Exception: EXC-LAB-006
Finding: SEC-ORDERS-020
Status: EXPIRED
Effective control: no longer authorizes bypass
Code status: issue still present until remediation verified
Required decision: block/hold or obtain a new approved exception
Prohibited action: silently extend expiration in the PR
~~~

Never treat `accepted risk` as a variant of `fixed`. If a tracker only has a Closed state, it must enforce **resolution and expiry monitoring** so closing the UI item does not erase remediation obligations.

## 24. Closure Decision Matrix: Minimum Evidence per Conclusion

**Closing an issue** is a conditional governance action. Reviewers need to know **under what resolution it is closed**, what evidence satisfies that resolution, and what conditions will reopen it.

### 24.1. Decision Matrix

| Decision | Required Conditions | Confirming Role | Reopen Conditions |
| --- | --- | --- | --- |
| **CLOSED_FIXED** | Fix commit, tests, healthy re-scan; staging verification if policy requires | Independent reviewer | Fix reverted, new path, regression |
| **CLOSED_FP** | Evidence disproving hypothesis in specific scope | AppSec/authorized reviewer | Dataflow, source, rule, or context changes |
| **CLOSED_DUPLICATE** | Link to active canonical issue with same root cause | Triage coordinator | Canonical closed wrongly or different paths emerge |
| **NOT_APPLICABLE** | Evidence component does not apply to target asset | Owner + reviewer | Deployment/scope/reachability changes |
| **RISK_ACCEPTED** | Authorized approval, TTL, scope, compensating controls | Risk owner/approver | Expiry/control failure/increased exposure |
| **NEEDS_VERIFICATION** | Insufficient evidence | Assigned reviewer | Additional evidence; not considered Closed |
| **SCAN/SETUP_FAILURE** | Invalid scan data or authentication | Scanner/CI owner | Healthy rerun in proper scope |

Do not mark `OBS-D01` as **CLOSED_FIXED** simply because BOLA did not reproduce with an expired test session. Either collect **positive auth proof + negative object control** or record that testing did not succeed. Do not close `SEC-ORDERS-017` if the Semgrep rule was disabled and the CodeQL database missed a module.

### 24.2. “AND” Rule for Fix Verification

~~~text
FIX_CLOSURE_ELIGIBLE =
    root_cause_remediated
    AND fix_revision_identified
    AND required_tests_pass
    AND required_sast_health_valid
    AND no_unresolved_affected_path
    AND reviewer_approval
    AND (runtime_verification_pass OR runtime_not_required_by_approved_policy)
~~~

This is **descriptive logic**, not an executable script. An `UNKNOWN` condition must never silently evaluate to `true`.

### 24.3. Fix Closure Decision Record

~~~yaml
closure_decision:
  finding_id: SEC-ORDERS-017
  resolution: CLOSED_FIXED
  decision_at: recorded_timestamp
  decided_by: independent_appsec_reviewer
  policy_revision: SEC-CLOSURE-V2
  verified_fix:
    source_commit: R2-lab-placeholder
    build_image: IMG-R2-if-runtime_required
    code_review: approved
    security_regression: pass_from_real_lab_run
    semgrep_rescan: healthy_from_real_lab_run
    codeql_rescan: required_per_policy
    affected_paths_reviewed: true_after_verification
  linked_evidence:
    - source-diff-artifact
    - test-run-artifact
    - scan-report-artifact
  decision_reason: SQL_value_is_bound_not_concatenated
  reopen_on:
    - regression
    - new_affected_path
    - fix_revert
~~~

In this lesson, **PASS/APPROVED** values are only **templates of what must be proven**, not confirmation that they have occurred. For real products, never close an issue before the reviewer holds concrete evidence.

### 24.4. Preserving History

Do not overwrite a `verification` field from *needs verification* to *fixed* while erasing prior reasoning. Keep the **timeline**: alert created, additional evidence, triage, exception (if any), fix PR, re-scan, final decision. When an earlier conclusion is found wrong, create a **reopen event** with a reason; do not delete records to make tables look clean.

## 25. How Do CI/CD Quality Gates Use Dossiers and Exceptions?

CI/CD often receives **tool outputs** before reviewers finish triage. A trustworthy gate must separate:

1. **Scan health** — do the scanner and required rules/source/DAST setup have sufficient evidence?
2. **Finding policy** — are there new blocking, unreviewed, or confirmed issues?
3. **Exception policy** — is any exception actually unexpired, scope-matched, and approved?
4. **Closure provenance** — do fixes and status checks belong to the **exact PR commit/image**?

### 25.1. Illustrative Decision Table

| Condition | Sonar/SAST/DAST Output | Overall Decision |
| --- | --- | --- |
| Required scanner failed | No valid report | **HOLD / SCAN_FAILURE** |
| Required module not analyzed | 0 findings on remaining modules | **HOLD / PARTIAL_COVERAGE** |
| Confirmed blocking new issue | Unfixed TP present | **FAIL** |
| Untriaged high-impact unknown | Alert awaiting review | **HOLD** |
| Active, scope-matched accepted risk | Vulnerability still exists, valid approver | **May PASS per exception policy**, not Fixed |
| Expired accepted risk | Vulnerability still exists | **FAIL/HOLD** |
| Reviewer-verified FP | Evidence disproving hypothesis | Does not block that occurrence per policy |
| Fix on R2 but scan status from R1 | Stale green status | **HOLD / STALE_RESULT** |
| SAST OK but required authenticated DAST setup failed | No DAST business coverage | **HOLD** |
| All required checks pass on exact revision | Findings properly dispositioned | Eligible for merge/release review |

**Gate OK only describes configured and effective checks**; it never asserts that every vulnerability has been found. If a detector was not enabled, its report cannot serve as proof of “no issues”.

### 25.2. Simulated Policy YAML

~~~yaml
# Governance PSEUDOCODE; NOT executable syntax for Semgrep/CodeQL/ZAP.
security_release_gate:
  id: LAB-RELEASE-GATE-V2
  revision_binding:
    require_exact_source_commit: true
    require_matching_deployed_image_for_dast: true
  scan_health:
    required_sources: approved_inventory
    required_rules: approved_rule_inventory
    require_valid_reports: true
    reject_scan_errors_or_partial_extraction: true
    reject_unknown_authentication_coverage: true
  findings:
    block_unapproved_confirmed_critical: true
    hold_unreviewed_high_impact: true
    require_canonical_issue_linkage: true
  exceptions:
    require_authorized_approval: true
    require_scope_match: true
    require_active_expiry: true
    require_compensating_control_evidence: true
    never_relabel_as_fixed: true
  closure:
    require_fix_revision: true
    require_regression_evidence: true
    require_independent_reviewer: true
  on_unknown_or_missing: HOLD
~~~

To implement this, map rules to real **trusted CI checks, issue tracker APIs, evidence stores, and approval controls**. Never let PR authors edit the policy gate, disable jobs, or fabricate an “approved exception” unchecked.

### 25.3. Combined Processing Flow

~~~mermaid
flowchart TD
    A["PR/release exact revision"] --> B["SAST + tests + authorized DAST"]
    B --> C{"Required scan health valid?"}
    C -->|No| X["HOLD: setup, scope, stale"]
    C -->|Yes| D["Correlate canonical findings"]
    D --> E{"Blocking confirmed or high-risk unreviewed?"}
    E -->|No| F["Check remaining required gates"]
    E -->|Yes| G{"Fixed verified OR valid exception?"}
    G -->|No| H["FAIL/HOLD"]
    G -->|Yes| F
    F --> I{"All required checks pass?"}
    I -->|No| H
    I -->|Yes| J["Eligible for controlled merge/release"]
~~~

### 25.4. Preventing Two Forms of “False Green”

**Green by exclusion:** disabling rules, dropping modules, moving code into a generated directory, or shifting the baseline so alerts disappear from new code. Inspect the **ruleset/exclusions/source inventory diff** before and after the fix.

**Green by stale evidence:** reusing commit R1's report after a PR force-pushes R2. Check **source SHA, CI run, artifact ID, image digest, and approval version**; if any mismatch, HOLD.

## 26. Case Study A — One Root Cause, Two Tools, and One Fix

### 26.1. Simulated Context

In R1, Semgrep records `OBS-S01` and CodeQL records `OBS-S02`, both pointing to `OrdersController.search`. AppSec reads the code and verifies the HTTP `category` value is concatenated into SQL syntax.

~~~text
Revision: R1
Semgrep OBS-S01:
  Lab rule identifies SQL concatenation pattern.
CodeQL OBS-S02:
  Query path shows HTTP parameter reaching JDBC SQL execution.
Manual review:
  No parameter binding or safe allowlist in the reviewed path.
Canonical finding:
  SEC-ORDERS-017
Disposition:
  CONFIRMED_SOURCE_LEVEL
Runtime exploitation:
  NOT_TESTED
~~~

Two tools provide **two modes of observation**; do not file two separate “SQLi in OrdersController” tickets for a single root cause. Keep both reports linked and check whether other callers or sinks exist.

### 26.2. Fix at R2

The developer replaces raw concatenation with a `?` placeholder query and binds `category` as a SQL value. Regression tests verify `category` is passed as a **parameter value**, and valid business fixtures still return expected data.

### 26.3. Decisions

| Situation | Conclusion |
| --- | --- |
| R1 has source-level issue | Confirmed; block merge per blocking policy |
| Developer opens PR with R2 without scanning | AWAITING_VERIFICATION |
| Semgrep alert vanishes because rule was disabled | INVALID_VERIFICATION |
| Semgrep and CodeQL run healthy on R2, tests pass | Candidate CLOSED_FIXED |
| Reviewer confirms root cause and affected paths | CLOSED_FIXED per policy |
| Runtime untested, though policy requires DAST | HOLD for release; note source-level scope verified |

Never assign `CLOSED_FIXED` based on **fewer alerts**. Require evidence of the code fix, rule/scan health, exact revision, and reviewer sign-off.

### 26.4. Timeline and Audit

~~~text
Day 1  OBS-S01 and OBS-S02 collected for R1.
Day 1  AppSec correlates into SEC-ORDERS-017.
Day 1  Source-level issue confirmed, developer assigned.
Day 2  Fix PR R2 submitted with parameter binding.
Day 2  Required tests and scans rerun for R2.
Day 2  AppSec verifies evidence and approves CLOSED_FIXED.
Later  Regression reopens if a new path reintroduces SQL concatenation.
~~~

Days in this timeline are an **illustrative sequence**, not real logs.

## 27. Case Study B — Invalid DAST Alert and a Substantiated False Positive

### 27.1. OBS-D01: Response Does Not Prove BOLA

ZAP logs an alert with a `200` response on `GET /lab/orders/A1`, yet the **positive control B → B1 failed** and test session B had expired. The reviewer cannot assert that **actor B accessed A1's private data**. Proper conclusion:

~~~yaml
review:
  observation: OBS-D01
  canonical_issue: SEC-ORDERS-018-candidate
  initial_claim: possible_bola
  verification_status: INVALID_AUTH_SETUP
  confirmed_vulnerability: false
  false_positive_proven: false
  next_steps:
    - obtain_authorized_valid_test_session
    - prove_user_b_can_access_B1
    - retry_negative_B_to_A1_within_quota
    - verify_response_business_fields_and_owner
  owner: api-security-lab-reviewer
~~~

**`confirmed_vulnerability: false` in the record above means “unconfirmed”, not automatically “disproved”.** In real systems, store a tri-state/verification enum rather than an ambiguous boolean.

### 27.2. OBS-S03: False SQLi Hypothesis on Constants

For the rule matching a SQL statement concatenating **two compiled constants**, the reviewer reads the source, proves no untrusted data enters the reported expression/path, and marks that occurrence **CLOSED_FP**. The record contains:

- Exact rule ID, file, and source revision.
- Inspected literals and call paths.
- Evidence that the source accepts no external input here.
- Independent reviewer and decision date.
- Reopen rules when code changes or rule models improve.

Do not merge OBS-S03 into `SEC-ORDERS-017` if it is a **different occurrence**; sharing a rule family does not make them duplicates.

### 27.3. Case B Conclusion Table

| Observation | Sufficient Evidence? | Conclusion |
| --- | --- | --- |
| OBS-D01 | Missing valid authentication and business response | NEEDS_VERIFICATION / SETUP_FAIL |
| OBS-S03 | Code proof of two constants and no untrusted source | FP in reviewed scope |
| New ZAP test B→A1 valid but returns auth error only | No, if B→B1 also fails | Setup failure |
| New ZAP test valid B and response returns A1's private data | Needs policy/cache/identity review | Candidate confirmed runtime issue |

Without access to staging or test identities, mark **NOT_TESTED**—never flip to FP automatically.

## 28. Case Study C — Active Legacy Exception, Expiration, and Release Decision

### 28.1. Context

Suppose `SEC-ORDERS-020` is a reviewer-verified issue in `LegacyExportService`. The team has not completed its replacement yet, but has an approved **feature restriction** in the lab, monitoring, and remediation plan. An authorized risk owner approves exception `EXC-LAB-006` for a specific training release.

### 28.2. Three Decision Milestones

| Point in Time | Evidence/Approval | Conclusion |
| --- | --- | --- |
| While request is pending | No approver yet | Finding still requires action; no bypass |
| While exception is active | Valid approver, scope/controls/expiry | May pass gate **within exception scope** |
| After expiry | No fix or approved renewal | Exception invalid, **HOLD/FAIL** |

### 28.3. If Code Is Fixed While the Exception Is Active

Once `LegacyExportService` is fixed and verified on the appropriate revision, **close the exception** and close the finding as **CLOSED_FIXED**. The dossier must still retain the **prior risk-acceptance history**, never rewriting the timeline as if the flaw never existed.

### 28.4. If the Feature Is Opened to Production

An exception scoped to **isolated-training-only** never authorizes bypassing production release gates. Increasing exposure requires **re-evaluating severity, compensating controls, and approval authority**; the outcome may require fixing before enabling the feature.

### 28.5. Decision Question

> Is a release permitted based on an expired exception?

No. **Expired** means there is no longer valid approval to bypass. You must **block/hold per policy** or obtain a qualifying **new renewal decision**, never silently editing the expiry date in the ticket or pipeline.








## 29. Hands-On Exercise: From Observations to Closure

### 29.1. Provided Inputs

The lab owner provides **five evidence cards OBS-S01/S02/S03/S04/D01**, source snapshots R1/R2, simulated scan-health manifests, API actor/ownership policies, and exception request EXC-LAB-006. This can be completed entirely **offline**; when a runner is available, execute scanners/tests only against the authorized repository.

~~~text
Inputs (simulated):
  R1: unsafe source in OrdersController
  R2: source fixed with parameter binding
  Semgrep: OBS-S01, OBS-S03, OBS-S04
  CodeQL: OBS-S02
  ZAP: OBS-D01 with expired test session
  API fixtures: A1 owned by A, B1 owned by B
Outputs:
  Canonical dossier for OBS-S01 + OBS-S02
  FP disposition for OBS-S03
  Pending verification for OBS-D01
  Exception request and expiry review for OBS-S04
  Fix closure and release gate decisions
~~~

### 29.2. Task A — Verify Provenance and Scan Health

| Observation | Source | Revision/Image | What to Verify |
| --- | --- | --- | --- |
| OBS-S01 | Semgrep | R1 | Required Java files, ruleset, scan exit |
| OBS-S02 | CodeQL | R1 | Database extraction, selected Java queries |
| OBS-D01 | ZAP | IMG-R1 | Auth session, business response, policy |
| OBS-S03 | Semgrep | R1 | Did rule actually match or is it a control fixture |
| OBS-S04 | Semgrep | R1 | Legacy path, root cause, and risk context |

**Passing criteria:** never treat results from a missing module, failed query, stale commit, login HTML, or expired token as valid PASS evidence. If scanner health is unverified, record **UNKNOWN** and assign an owner to supply it.

### 29.3. Task B — Correlate and Deduplicate

1. Compare OBS-S01/OBS-S02 by **source, sink, revision, and affected controller**.
2. Create canonical **SEC-ORDERS-017**, linking both tool observations.
3. Explain why two separate root-cause tickets are not created.
4. Check whether another source path from the shared module requires its own issue.
5. Record reviewer, timestamp, and correlation rationale in the audit trail.

**Passing criteria:** the canonical issue preserves all affected paths/evidence refs and does not hide other required fixes.

### 29.4. Task C — Verify TP, FP, and Uncertain

- For SEC-ORDERS-017, trace **HTTP category → raw SQL syntax → JDBC sink**. Conclude **source-level verified** only if supported by code review.
- For OBS-S03, prove concatenation involves only literal constants and classify as FP **if the rule actually matched**.
- For a custom wrapper whose implementation is missing, choose **NEEDS_VERIFICATION** and specify which helper must be read.
- Preserve raw tool severity and assess impact/priority separately per policy.

**Passing criteria:** every disposition has evidence and a reviewer; never claim DB exploitation solely from a source pattern.

### 29.5. Task D — Verify Whether OBS-D01 Has Valid Authentication

If the lab owner provides staging and test accounts:

1. A logs in, reads A1, and receives synthetic A1.
2. B logs in via the test flow, reads B1, proving subject/tenant B is valid.
3. B reads A1 within quota; inspect status **and JSON business fields**, cache, and owner/tenant policy.
4. If session/fixture fails, record **AUTH_SETUP_FAIL** or **INCONCLUSIVE**.
5. If B truly reads A1's private data, assign a reviewer to confirm root cause and impact.

Without staging/authorization, use the **offline evidence card** and record **NOT_TESTED**. Never generate out-of-scope traffic just to fill a form field.

### 29.6. Task E — Assess Impact, SLA, and Ownership

Complete the following fields: asset/exposure, required privilege, potential C/I/A impact, verification confidence, raw tool severity, assessed priority, remediation owner, independent reviewer, and due date from the **provided policy**. If risk level is unclear, assign the owner to reassess; do not fabricate CVSS scores or deadlines.

### 29.7. Task F — Draft a Time-Bound Exception

For SEC-ORDERS-020, draft EXC-LAB-006 containing:

- Reason remediation is deferred, root-cause evidence, and residual risk.
- Service, environment, operation, and affected release/tenant scope.
- Compensating controls and verification proof that they operate.
- Risk owner, authorized approver, and remediation owner.
- Expiration date, review date, and invalidation triggers.
- Conditions for replacing it with a fix and regression proof.

Compare the two states: **REQUESTED cannot bypass yet**, while **APPROVED with evidence and within expiry may be considered per policy**. Never self-approve an exception you proposed.

### 29.8. Task G — Build Remediation and Closure Proof

For SEC-ORDERS-017:

1. Compare the R1 → R2 diff and correctness of parameter binding.
2. Run or inspect the regression fixtures provided by the lab owner.
3. Confirm Semgrep/CodeQL scanned the required modules on R2.
4. Explain why the alert disappeared **due to the code fix**, not disabled rules or source exclusions.
5. If policy requires runtime proof, verify exact image IMG-R2 and authorized tests.
6. Reviewer decides **CLOSED_FIXED** or **AWAITING_VERIFICATION**, backed by evidence.

### 29.9. Task H — Simulate an Expired Exception

Simulate moving past EXC-LAB-006's expiration date. Explicitly record:

- The exception no longer authorizes a bypass.
- The finding remains unfixed if remediation is unverified.
- The gate must **FAIL/HOLD**; do not reuse the old approval.
- Renewal requires a fresh authorized decision, not a silent date edit.
- If exposure or compensating controls change, reassess the risk level.

### 29.10. Task I — Composite Release Gate Decision

| Evidence | Simulated State | Consequence |
| --- | --- | --- |
| Semgrep/CodeQL R2 | Healthy scan, fix verified | SAST condition may pass |
| OBS-D01 DAST | Initial auth setup invalid | Cannot treat BOLA as tested |
| EXC-LAB-006 | Expired | No longer authorizes bypass |
| Required API tests | Unverified | HOLD if policy requires them |
| Source revision | PR head R2 | Accept only R2 status/evidence |

**Expected conclusion when required DAST is invalid and exception has expired: HOLD/FAIL.** Fixing one root cause does not permit ignoring another independent blocker.

### 29.11. Task J — Submit Final Dossier Package

Submit a **redacted package** containing: observation inventory, canonical links, provenance/scan health, reviewer evidence, impact/priority, fix and tests, exception approvals/expiry, closure decisions, release gate outcome, audit timeline, retention, and list of limitations.

### 29.12. Reviewer Acceptance Question

An evaluator picks any conclusion and asks: **“Which evidence, at which revision, and approved by whom authorized that conclusion?”** If the learner cannot point to the exact source and rationale, a dossier with every column filled still fails audit requirements.

## 30. Grading Rubric and Self-Check Matrix

### 30.1. 100-Point Rubric

| Criterion | Points | Passing Standard |
| --- | ---: | --- |
| Scope and scan provenance | 10 | Commit/image, rule/query/tool versions, scan health clear |
| Correlate observations | 10 | No duplicated root cause; canonical links present |
| Source-level triage | 15 | TP/FP/needs verification backed by source→sink reasoning |
| DAST verification | 10 | Actor, session, fixture, body, policy, and setup failure distinguished |
| Severity and priority | 10 | Raw tool severity separated from assessed impact/SLA |
| Finding dossier | 10 | Complete asset, evidence, owner, reviewer, due date, and audit |
| Exception governance | 10 | Scope, authority, controls, expiry, and reopen triggers |
| Remediation and closure | 15 | Fix, regression, healthy re-scan, and reviewer decision |
| CI/CD fail-safe | 5 | Missing/partial/stale/expired never becomes PASS |
| Evidence handling | 5 | Redaction, access control, retention, no leaked tokens |
| **Total** | **100** | |

Learners may not award themselves points by marking unexecuted sections as PASS. If blocked by testing permissions, submit an **offline decision analysis** instead of generating out-of-scope traffic.

### 30.2. 24-Case Decision Self-Check Matrix

| ID | Input Data | Expected Outcome |
| --- | --- | --- |
| FD-01 | Complete Semgrep report, code path has source→raw SQL sink | Confirmed source-level finding |
| FD-02 | CodeQL and Semgrep share same root cause | One canonical finding, two observations |
| FD-03 | Second CodeQL path needs fix in another helper | Review separate issue/affected path |
| FD-04 | Semgrep report has parse error | SCAN_FAILURE, not PASS |
| FD-05 | Scan missed `OrdersController` | PARTIAL_COVERAGE, HOLD |
| FD-06 | Scan 0 results but rule disabled | RULE_COVERAGE_GAP |
| FD-07 | DAST 200 HTML login | AUTH_SETUP_FAIL |
| FD-08 | Valid B session, B reads B1 successfully | Positive identity/business control |
| FD-09 | B reads A1, body leaks A1 private data against policy | Candidate BOLA, reviewer verifies |
| FD-10 | ZAP 403 due to expired token | Does not prove ownership guard |
| FD-11 | Semgrep matches concat of two constants | FP when proof disproves hypothesis |
| FD-12 | Code path lacks wrapper implementation | NEEDS_VERIFICATION |
| FD-13 | Issue marked FP without reviewer/evidence | Ineligible for CLOSED_FP |
| FD-14 | Two observations in two different services | Do not merge automatically |
| FD-15 | R2 fix, Semgrep rule disabled | INVALID_FIX_VERIFICATION |
| FD-16 | R2 fix but required test fails | AWAITING_VERIFICATION |
| FD-17 | R2 fix, healthy scans/tests on exact revision, reviewer approves | Eligible CLOSED_FIXED |
| FD-18 | Exception only REQUESTED | Bypass denied |
| FD-19 | Exception approved but wrong environment | Does not apply |
| FD-20 | Exception approved but expired | FAIL/HOLD, reopen/escalate |
| FD-21 | Exception compensating control lost effectiveness | Exception must be re-reviewed |
| FD-22 | Commit R1 report applied to PR head R2 | STALE_RESULT |
| FD-23 | Risk accepted but status set to FIXED | INVALID_DISPOSITION |
| FD-24 | Required DAST auth setup fails despite SAST fix | Overall gate HOLD per policy |

`FD-*` statuses are **expected outputs of the learning model**, not official error codes of scanners or issue trackers.

### 30.3. Three “Must-Never-Be-Green” Tests

~~~text
TEST A: Scanner returns 0 observations but required module missing.
Expected: HOLD, not PASS.

TEST B: Exception approval exists but expiry is in the past.
Expected: REJECT_BYPASS, finding remains actionable.

TEST C: Fix claim exists but re-scan belongs to earlier commit.
Expected: AWAITING_VERIFICATION, not CLOSED_FIXED.
~~~

If a CI evaluator returns PASS in any of these cases, the workflow must be fixed before being used as a required release gate.

### 30.4. Dossier Integrity Safeguards

- Do not overwrite original observations during triage.
- Do not skip unverified fields and default to safe.
- Reviewer IDs and decisions carry audit timestamps/policy revisions.
- Exception approvals must come from a trusted source, not a self-filled string in a PR.
- Closure records must reference **source commit, test run, scanner result, and reviewer**.
- Artifact IDs exist, are stored with proper permissions, and are not deleted before retention obligations end.
- Deletion/policy-change rights do not automatically belong to the finding creator.

### 30.5. Final Passing Condition

A lab submission can **pass** even if a finding remains **NEEDS_VERIFICATION**, provided the learner recognizes the missing evidence and records the right status, owner, risk, and next steps. Conversely, a complete-looking dossier that pretends everything is fixed **fails** due to lack of audit honesty.

## 31. Self-Assessment Questions and Suggested Answers

**Q1.** Does a Semgrep warning automatically become a confirmed vulnerability?

**Q2.** What is the difference between an observation and a canonical finding?

**Q3.** When can two observations from Semgrep and CodeQL be merged?

**Q4.** Why should file/line alone not be used as the key to merge issues?

**Q5.** Which provenance fields are required for a SAST report?

**Q6.** Does a CodeQL 0-results report refute a Semgrep finding?

**Q7.** Why is ZAP returning HTTP 200 insufficient to conclude BOLA?

**Q8.** What purpose do positive controls A→A1 and B→B1 serve?

**Q9.** If session B had expired when calling A1, how should it be classified?

**Q10.** When is a SAST issue confirmed at the source level?

**Q11.** Does “source-level issue confirmed” equate to successful runtime exploitation?

**Q12.** Does concatenating two literal constants in SQL automatically constitute SQL injection?

**Q13.** How does false positive differ from not reproducible?

**Q14.** What kind of evidence is needed to justify Not Applicable?

**Q15.** Why should you not disable all SQL injection rules because of one FP?

**Q16.** Why does scanner severity differ from assessed business impact?

**Q17.** What must be defined before applying a remediation SLA?

**Q18.** Why should a PR author not self-approve every exception on their PR?

**Q19.** Does an exception request in the REQUESTED state permit bypassing a gate?

**Q20.** Does an exception make a vulnerability count as fixed?

**Q21.** Which groups of information must an exception dossier contain?

**Q22.** When a compensating control stops working, how should the exception be handled?

**Q23.** What happens when an exception expires without a verified fix?

**Q24.** What minimum evidence is required to close as CLOSED_FIXED?

**Q25.** Why is a disappearing alert after re-scan not enough to call it fixed?

**Q26.** Can scan status from commit R1 be used to close an issue on PR head R2?

**Q27.** Should closing a duplicate finding delete the canonical issue?

**Q28.** Why should accepted risk and false positive not share the same resolution?

**Q29.** How should the CI gate behave when SAST is OK but required DAST authentication setup fails?

**Q30.** What three questions must a trustworthy finding dossier enable an evaluator to answer?

### Suggested Answers

1. No. A warning is a tool observation; source/sink/context, scan health, and review must be checked.
2. An observation is evidence from one source; a canonical finding is the correlated and consistently managed root issue.
3. When they share asset, revision, root cause, and affected path, and a reviewer confirms no independent issues are hidden.
4. Line numbers can shift; a single file can hold multiple issues and tools pick different locations.
5. Repo, exact commit, tool version, rule/query pack, target, required modules, scan health, and report reference.
6. No. Queries, source extraction, modules, or language models may be missing; check provenance and code.
7. A 200 may be login HTML, a cached page, or an error body; valid identity, business fields, and ownership policy are needed.
8. They prove actors hold valid sessions and can read their own objects prior to negative testing.
9. `AUTH_SETUP_FAIL/NEEDS_VERIFICATION`, neither confirming an authz guard nor marking false positive automatically.
10. When the code path at the reviewed revision is verified to pass an untrusted source to a dangerous sink without proper controls.
11. No. Runtime exploitability requires separate environment/identity/behavior evidence within authorized scope.
12. No. String concatenation alone does not prove untrusted input; inspect actual dataflow.
13. FP has evidence disproving the hypothesis; not reproducible only means it did not reproduce under attempted conditions.
14. Build/deployment/reachability/component policy and source revision proving the rule does not apply.
15. Disabling the rule reduces detection elsewhere; prefer tuning the rule or narrow reviewer-approved suppression.
16. Severity is a tool/rule classification; assessed impact considers asset, exposure, privileges, data, and context.
17. Priority, formal SLA policy, clock start anchor, owner, and related obligations/escalation.
18. To avoid conflicts of interest; authorized independent review is needed for risk acceptance and policy overrides.
19. No. Valid approval, scope match, active controls, and unexpired timeline are required.
20. No. The issue still exists; an exception only authorizes a conditional decision within specific scope/time.
21. Finding ID, risk, reason, scope, owner, approver, controls and proof, due date, expiry, and triggers.
22. Suspend/review/reopen and escalate; do not keep relying on an approval backed by a broken control.
23. Bypass authority ends; the finding remains actionable, and the gate FAILS/HOLDS or requires a proper renewal request.
24. Fix revision, source review, required regression tests, healthy scans, deployment proof if needed, and reviewer approval.
25. Rules or scope may have changed, scans may have failed, files may have been skipped, or results may come from an old revision.
26. No. CI evidence must bind to the exact PR head commit and deployed image when relevant.
27. No. A duplicate observation links to the canonical issue; the canonical issue continues tracking the root cause.
28. FP disproves the hypothesis; accepted risk is a real unfixed issue with an accountable acceptance decision.
29. HOLD per required-gate policy; a DAST setup failure must not count as a passing authorization check.
30. **What was verified? At which revision is the evidence? Who with proper authority approved which conclusion?**

### Knowledge Check via Hypothetical Decisions

| Statement | True or False? | Brief Rationale |
| --- | --- | --- |
| “A ticket with an approved risk acceptance is already fixed.” | **False** | A decision does not fix the root cause |
| “A DAST 403 from an expired token proves a strong object guard.” | **False** | Authenticated business request was never verified |
| “An evidenced FP can be closed while keeping the audit trail.” | **True** | Closure reason is a disproved hypothesis |
| “A CodeQL path with the same root cause is kept as a secondary observation.” | **True** | Correlation reduces duplicates while preserving evidence |
| “An exception awaiting an approver can bypass CI because of a deadline.” | **False** | Approval and scope are not yet valid |
| “Re-scan results must bind to the corresponding source revision.” | **True** | Prevents stale evidence |
| “Scanner errored but the report has no warnings, so it PASSES.” | **False** | Execution health is independent of finding counts |

## 32. Acceptance Checklist, Common Mistakes, and Summary

### 32.1. Dossier Author Checklist

| Check | Mark Complete Only When |
| --- | --- |
| **Scope** | Repository, module, target, environment, and testing authorization confirmed |
| **Provenance** | Source SHA, image digest, tool/rule/query versions, and timestamp recorded |
| **Scan health** | Required files/rules/identities were validly analyzed |
| **Canonical correlation** | Observations sharing root cause are linked without hiding other paths |
| **Security property** | Clearly states what can be violated and at which trust boundary |
| **SAST source proof** | Identifies source, transformations, sanitizer/guard, and sink |
| **DAST controls** | Positive business/auth controls and negative security assertion are valid |
| **Evidence quality** | Status/body/state/logs match scope; no exploit claims from weak signals |
| **Triage outcome** | TP/FP/duplicate/not applicable/unknown are not conflated |
| **Risk assessment** | Tool severity, business impact, confidence, and priority are separated |
| **Ownership** | Developer, reviewer, risk approver, and escalation are explicit |
| **Remediation** | Root cause and affected paths have a fix plan, tests, and due date |
| **Exception** | Scope, reason, controls, approver, expiry, and invalidation triggers are real |
| **Fix verification** | Exact revision, healthy re-scan, tests, and deployment proof when required |
| **Closure** | Standard resolution, independent reviewer, and audit timeline present |
| **CI/CD** | Missing/failed/stale checks and expired exceptions never PASS |
| **Evidence protection** | Redacted secrets, managed permissions, storage location, and retention |
| **Lab safety** | Synthetic data only, authorized hosts, quota, and cleanup |
| **Conclusion** | Limitations clearly stated, never exceeding available evidence |

### 32.2. Ten Acceptance Errors to Catch

1. **Disappearing alert** described as fixed when source code was actually excluded.
2. **Reviewer clicks Dismiss** without recording code/path or rationale.
3. **Accepted risk** converted to Fixed with no expiration date.
4. **A warning** labeled a confirmed exploit without runtime proof.
5. **CodeQL path and Semgrep match** double-counted for a single root cause.
6. **ZAP login page 200** treated as a successful read of a protected object.
7. **Token B expired** yet 403 recorded as an authorization test PASS.
8. **R2 fix** verified using an R1 scan.
9. **Staging exception** automatically applied to production.
10. **Raw HAR with tokens** pasted into public tickets or CI artifacts.

A dossier can look polished and still receive a **HOLD** if any of the errors above remain unaddressed.

### 32.3. Concise Closure Workflow

~~~text
CAPTURE
  Preserve alert and tool provenance; never delete observations.
VALIDATE
  Verify scope, scanner health, auth, source commit, test fixtures.
CORRELATE
  Create canonical finding, merge shared root causes accurately.
TRIAGE
  Confirmed / FP / Duplicate / Not applicable / Needs verification.
ASSESS
  Impact, urgency, asset owner, SLA, escalation.
REMEDIATE OR EXCEPT
  Fix root cause; or approved, time-bound risk exception.
VERIFY
  Tests + healthy re-scan + deployed revision when policy requires.
DECIDE
  Reviewer decides CLOSED_FIXED/FP/DUPLICATE or keeps OPEN/HOLD.
AUDIT
  Preserve history, evidence references, approvals, and expiry dates.
REOPEN
  When fix reverts, scope changes, exception expires, or control fails.
~~~

### 32.4. Key Reminders About SAST and DAST

**Semgrep** is well suited for catching configured rules/patterns, **CodeQL** supports semantic/dataflow paths given an appropriate database and queries, and **OWASP ZAP** observes HTTP/runtime behavior within authorized scope. Each tool has distinct **coverage and failure modes**: one tool's output cannot automatically close another tool's alerts, and zero alerts do not automatically prove safety.

### 32.5. Conclusion

**Creating a finding dossier is not post-scan paperwork; it is the bridge connecting technical evidence to accountable decisions.** A strong dossier makes clear what the tools saw, what the code or application actually did, who verified it, what the impact is, and which actions are currently authorized.

**Exceptions** are used only with clear rationale, scope, owner, approver, compensating controls, and expiration; they are **not fixes**. **Closure** is valid only when the resolution is backed by matching evidence: the hypothesis was disproved, a duplicate observation was linked, or the root cause was fixed and verified on the exact revision. States involving **insufficient evidence, scanner errors, expired tokens, expired exceptions, or stale reports** must remain tracked rather than painted green.

Within the **DEVSECOPS_SAST_DAST** module, combining **Semgrep, CodeQL, OWASP ZAP, and CI/CD** delivers real value when every alert traces back to evidence, every exception has an accountable owner, and every closure carries **fix proof, regression tests, healthy scans, and independent review**. The final rule: **close on evidence, never on alert counts or pressure to turn a dashboard green**.
