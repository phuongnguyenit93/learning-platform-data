# Distinguishing False Positives, Risk Acceptance, and Confirmed Findings

## Lesson Objectives

A **Semgrep** report may point to a `findById(id)` call in a Java controller, a **CodeQL** result may trace data flow from an HTTP parameter to an SQL statement, and **ZAP** may flag a response showing signs of XSS or missing a security header. However, **a tool alert is not automatically a confirmed vulnerability**; conversely, a real vulnerability does not become a **false positive** merely because the development team lacks time to fix it and receives approval to temporarily accept the risk.

This lesson belongs to the **Triage and Prioritization** chapter of the **DEVSECOPS_SAST_DAST** module, where learners distinguish **static application security testing (SAST)** from **dynamic application security testing (DAST)**, choose tools such as **Semgrep, CodeQL, and ZAP**, interpret results, verify false alarms, and integrate appropriate checks into **CI/CD**.

The core of this lesson covers three states that must be kept distinct in every vulnerability management program:

1. **False positive (FP):** a check emits a signal, yet sufficiently reliable evidence shows the vulnerability condition stated by the signal **does not exist** within the evaluated scope and context.
2. **Confirmed finding / true positive (TP):** evidence shows that a condition violating security policy or a specific vulnerability **actually exists** within the defined scope.
3. **Risk acceptance:** a **real risk** that an authorized decision-maker decides to **temporarily or long-term retain** under policy, with defined scope, rationale, compensating controls, expiry, and review triggers. This is a **governance decision**, not a conclusion that the tool was wrong.

After this lesson, you will be able to:

- Distinguish **finding, alert, vulnerability, weakness, exposure, false positive, false negative, unverified, accepted risk, fixed**, and **scan/coverage failure**.
- Build evidence-backed verification criteria for each type of SAST and DAST output without relying solely on severity or HTTP status codes.
- Document **source–sink, guards, runtime reachability, policy, asset owner, and impact** without performing unauthorized testing.
- Execute the workflow from **detection -> verification -> severity/priority -> disposition -> remediation/acceptance -> regression -> closure**.
- Design a risk acceptance record containing **scope, risk owner, expiry, compensating controls, triggers, and approval**.
- Build CI/CD quality gates that distinguish **confirmed bugs, unhandled alerts, time-bounded suppressions, and scans with insufficient coverage**.

> **Practice scope:** Read code, inspect systems, and use accounts/objects **only as authorized by the owner**. All URLs, source code, tokens, accounts, and finding records below are simulated examples; do not run tests with side effects on your own, use someone else's session, or exploit sensitive data to "prove" impact.

## 1. Exact Definitions: Detection Differs from Conclusion

### 1.1. Three Layers of an Alert

When a scanner reports "possible SQL injection", the information contains at least three layers:

| Layer | Question | Example |
| --- | --- | --- |
| **Signal / alert** | What did the rule/tool observe? | Semgrep sees input string concatenation near an SQL query |
| **Security hypothesis** | What flaw could the signal represent? | Client-controlled data enters SQL query structure without parameterization |
| **Verified finding** | Does the flaw condition exist on an in-scope execution path? | Source->sink flow reaches the SQL query with untrusted input and no proper guard |

**An alert is an invitation to investigate, not a verdict.** Signals can be very strong or very weak depending on rule type, analysis model, tool version, and input data quality.

Conversely, evidence of a vulnerability can come from **code review, integration tests, security behavior tests, authorized logs, or deployment controls** that automated scanners did not flag. Never treat "tool found 0" as proof that no vulnerabilities exist.

### 1.2. Status Dictionary

| Label | Meaning | Must not be interpreted as |
| --- | --- | --- |
| **New / Untriaged** | New alert, not yet reviewed | Real bug, FP, or accepted risk |
| **Needs investigation / Unverified** | Insufficient evidence to confirm or refute | FP |
| **Confirmed / TP** | Sufficient evidence of a security issue within defined scope | Guaranteed successful exploitation in every environment |
| **False positive / FP** | Condition claimed by the alert is incorrect per verified ground truth | A real issue temporarily blocked or deferred |
| **False negative / FN** | Real issue within the **expected scope of a check** that was missed | A bug never placed in scope or when the scanner failed to run |
| **Risk accepted** | Real risk accepted by an authorized risk owner | FP or remediated |
| **Mitigated** | Likelihood/impact reduced by compensating controls | Root flaw has disappeared |
| **Fixed / Remediated** | Root cause corrected with verification evidence within scope | Ticket closed without retesting |
| **Duplicate** | Multiple records describing the same root cause or finding | All related routes have been fixed |
| **Out of scope** | Asset/test path outside approved ROE | No risk exists |
| **Scan failed** | Tool did not finish or failed authentication/extraction | True negative |
| **Coverage incomplete** | Part of the target area was not evaluated | FP or "safe" |
| **Not applicable** | Rule does not apply to the asset/context per clear policy | Automatically FP across all scanners |

In some ticketing systems, **severity**, **workflow status**, **triage verdict**, and **risk disposition** are separate fields; elsewhere they are combined into a single dropdown. Regardless of UI, keep **their semantics distinct** so "Accepted" is never confused with "False positive".

### 1.3. Diagram Distinguishing the Three Core Outcomes

~~~mermaid
flowchart TD
    A["Scanner / review emits signal"] --> B["Verify asset, version, preconditions, policy"]
    B --> C{"Sufficient evidence of vulnerability condition?"}
    C -->|Insufficient| D["NEEDS_INVESTIGATION or COVERAGE_GAP"]
    C -->|Does not exist; proven| E["FALSE_POSITIVE with reason and evidence"]
    C -->|Exists| F["CONFIRMED / TRUE_POSITIVE"]
    F --> G["Assess severity, exposure, priority, and owner"]
    G --> H{"Disposition decision"}
    H -->|Fix| I["Remediate + verify + regression"]
    H -->|Temporarily mitigate| J["Mitigation; flaw/risk still tracked"]
    H -->|Accept per authority| K["RISK_ACCEPTED: scope + rationale + expiry"]
    K --> L["Review on expiry/condition change"]
    I --> M["Close after verification"]
    J --> L
~~~

A **confirmed finding** is a judgment about technical and policy truth. **Risk acceptance** is a decision on what to do about that truth. **False positive** is a re-evaluation of the signal's own accuracy. These three dimensions cannot substitute for one another.

### 1.4. Three Examples, Same Rule, Different Conclusions

Suppose SAST flags "SQL query receives input data":

- **Case A — FP:** requests through the API receive values that the framework **binds into a prepared statement**; the rule matched a template SQL string or a misleadingly named helper. Code-path and test evidence prove input cannot alter SQL structure at the flagged sink.
- **Case B — TP requiring fix:** a real handler concatenates an unvalidated query parameter into an SQL statement, and the query can run in an in-scope environment. Code/fixture evidence suffices; testing against a database with real data is unnecessary.
- **Case C — TP with accepted risk:** same flaw as B, but the endpoint runs only in a temporary internal system and an authorized leader approves compensating controls and a remediation deadline. The alert remains **TP**; its disposition is **risk accepted**, not FP.

If it is unclear whether the endpoint is deployed or the code path is reachable, the honest label is **needs investigation**; never infer **FP** merely because "not yet reproduced".

## 2. Confirmed Findings: Conditions, Evidence, and Conclusion Boundaries

### 2.1. "Confirmed" Does Not Always Mean Exploited Successfully

There are multiple ways to confirm a weakness:

1. **Code-level evidence:** untrusted source path -> dangerous sink, lacking appropriate guard, with clear execution context.
2. **Runtime evidence:** in-scope request shows unauthorized data returned, response exposes information that should be private, or test operation produces a policy-violating side effect.
3. **Configuration evidence:** actual deployment carries a baseline-violating configuration, such as an admin endpoint exposed publicly against policy.
4. **Design evidence:** business requirements and authn/authz design show a missing safeguard at a trust boundary, confirmed by the owner.

Do not require "deep exploitation" as the sole condition for confirmation. For delete, payment, secrets, admin privileges, or personal data operations, **code review + integration tests on fixtures** are usually safer and more sufficient than attempting to cause real impact.

### 2.2. Minimum Evidence Bundle for a Confirmed Finding

| Field | Must answer | Synthetic example |
| --- | --- | --- |
| **Asset and version** | Which module/file/URL, commit, build, image digest, environment? | `orders-service@abc1234`, staging |
| **Detector** | Which tool/rule/query/version or reviewer detected it? | `Semgrep org-rule-42` |
| **Security invariant** | Which rule is violated? | B must not read A's orders |
| **Preconditions** | Right role/session/tenant/feature flag, object fixture, policy? | users A and B, orders A101/B202 |
| **Observed** | In what code or behavior does the flaw manifest? | B receives order A101 data |
| **Expected** | How must the system behave? | Deny or return non-exposing response per contract |
| **Evidence** | Code lines/trace/redacted response/assertion? | Testcase `AUTHZ-008`, log correlation ref |
| **Impact and scope** | What can be read/written, which objects/routes proven? | One endpoint reading unauthorized order in test fixture |
| **Limitations** | Which paths were not checked? | Batch/export not tested |
| **Owner/reviewer** | Who confirmed and who fixes? | App owner + AppSec |

Do not record raw bearer tokens, session cookies, API keys, real customer content, or payloads reusable as credentials. Sensitive evidence must be stored in a restricted-access repository, referencing only redacted pointers.

### 2.3. Evidence Confidence Tiers

| Tier | Evidence | Cautious interpretation |
| --- | --- | --- |
| **L0 — Signal only** | Alert with rule description, path/policy not yet reviewed | Candidate needing triage |
| **L1 — Context corroborated** | Verified file, build, tool, sink, basic preconditions | Basis to investigate, not yet certainly TP |
| **L2 — Condition verified** | Active code/config or test fixture proves the weak condition | Can conclude confirmed within that scope |
| **L3 — Behavior verified** | Authorized runtime verifies specific impact, with baseline and logs | Stronger impact evidence, but do not extrapolate beyond scope |

This scale is a **learning model**, not a mandatory international standard. Do not force every finding to L3 if testing impact is dangerous or unauthorized. An L2 conclusion can be enough to require a fix, especially when path and guards are clearly proven.

### 2.4. Boundaries of "Confirmed"

Concluding "BOLA confirmed on `GET /api/orders/{id}` in staging commit X" **does not automatically prove**:

- The same bug exists in production build Y.
- All endpoints suffer from BOLA.
- Any order, tenant, or data can be accessed.
- Delete or privilege escalation is possible if only read was tested.
- The flaw is exploitable through a different WAF/CDN without checking.

Conversely, concluding "not reproduced in production" **does not erase** confirmed evidence in staging if code/deployments have not been reconciled. You must link **artifact + effective configuration + test path**.

## 3. False Positives: Proving the Alert Condition Does Not Exist

### 3.1. False Positive Differs from "Haven't Found an Exploit Yet"

An alert should be marked **FP** only with a specific, verifiable technical reason, such as:

- **Semantic rule mismatch:** an API with the same name is called in a non-dangerous context.
- **Irrelevant code path:** method resides only in a test fixture not built/deployed into the evaluated application.
- **Genuinely protected:** validated guard, scoped repository query, prepared statement, framework encoding, or policy enforced before the sink.
- **Environment/asset mismatch:** scanner attaches finding to an image tag not matching the target digest, or misidentifies a library/version.
- **DAST response misattribution:** "SQL error" text comes from static documentation, a WAF page, or a login page, not an application handler SQL error.

However, **failure to reproduce** may be caused by missing scanner login, WAF blocking payloads, nonexistent objects, expired sessions, rate limits, or a code path requiring a specific business state. Those cases must be recorded as **unverified/scan incomplete**, not closed as FP.

### 3.2. Questions Before Marking FP

1. What **specific condition** is the alert asserting, beyond its generic title?
2. Which **language version and API/framework** does the rule/query apply to?
3. Which data is considered an **untrusted source**, and which sink is considered dangerous?
4. Is the guard, sanitizer, authorization, encoding, or query parameterization **real and enforced on all relevant branches**?
5. Is the code on an **invocable runtime path**, profile, or generated artifact?
6. For DAST, did the request reach the right handler with valid **session, CSRF, object fixture, role**, and state?
7. What evidence proves absence of the bug: code review, call graph, positive/negative tests, effective config?
8. If policy/version changes, will the FP closure condition **still hold**?

"Developer says it can't happen", "I tried one payload and saw nothing", "this is an internal service", "there's a WAF", or "severity is low" **are not sufficiently strong independent evidence to conclude FP**.

### 3.3. An FP May Apply Only to One Finding, Not All Variants

One route safely using `PreparedStatement` does not prove other routes parameterize properly. A DTO encoded for HTML on page A does not prove page B is safe in **JavaScript, URL, attribute, or template contexts**.

When marking FP, scope it as:

~~~text
Finding: SQLI-JAVA-014
Source path: src/main/java/.../OrderQuery.java
Rule version: approved SAST ruleset revision R7
Reviewed sink: JDBC PreparedStatement.executeQuery
Reason: untrusted input is bound as data parameter,
        never concatenated into the query structure
Evidence: code review + parameterized query integration test
Scope: this exact call path at commit abc1234
Reopen trigger: SQL construction or query helper changes
~~~

This is a **simulated example**, not an investigated finding. What matters is a **re-verifiable** reason, not a bare "FP" label without explanation.

## 4. Risk Acceptance: A Controlled Decision for a Real Issue

### 4.1. Risk Acceptance Is Not a Way to "Clean Up Reports"

In an organization, a development team may know an issue is real yet be unable to fix it immediately because:

- A major framework upgrade with full regression testing is required.
- A vendor patch for a library is still pending.
- A legacy system is scheduled for replacement on an approved timeline.
- An immediate fix could cause severe disruption while **compensating controls** are judged temporarily sufficient.
- Costs and risks of remediation options were weighed at the proper decision level.

In these cases, **the issue still exists**. The decision to retain the risk must belong to an **authorized risk owner**, not simply the finder or a developer marking FP.

| Attribute | False positive | Confirmed but accepted risk |
| --- | --- | --- |
| Does the vulnerability/policy violation exist? | No, per evidence of the finding and scope | Yes |
| Who must decide? | Qualified triager, per review workflow | Authorized risk owner, consulting AppSec/stakeholders |
| Must a reason be recorded? | Why the rule/assertion is incorrect | Why **retaining the risk** is an approved decision |
| Can it be removed from vulnerability reporting? | Can transition to FP/suppressed with traceability | **Must not pretend it never existed**; track as exception |
| Is a review deadline required? | Reopen when code/rule/context changes | **Mandatory per policy**, usually with an expiration date |
| How to verify? | Prove the alert condition does not exist | Prove scope, controls, owner, expiry, review, and approval |
| After expiration? | Irrelevant if FP rationale still holds | Authorized reassess/renew or return to remediation queue |

### 4.2. Minimum Fields of a Risk Acceptance Record

1. **Finding ID and confirmed bug description:** issue type, impact, evidence, severity.
2. **Asset/scope:** exact service, route, image digest, dependency, deployment/tenant, or environment. Do not broadly "accept all CVEs".
3. **Risk owner:** name of role/unit authorized to approve under organizational policy.
4. **Business rationale:** why immediate remediation isn't feasible, alternatives considered, operational impact.
5. **Likelihood/impact/residual risk:** risk assessment before and after mitigation, stating assumptions and confidence.
6. **Compensating controls:** WAF rules, network restrictions, least privilege, logging/alerting, feature disablement... must have **evidence of operation**, not just plans.
7. **Start date, expiration date, review schedule:** no indefinite exceptions by default.
8. **Re-review triggers:** public exposure changes, code modified, patch released, WAF disabled, incident or new advisory.
9. **Remediation plan/owner:** who will fix or decide next, milestones, closure criteria.
10. **Approval and audit trail:** proposer, reviewer, approver, and change log.

Without a **risk owner** or policy-compliant expiry/re-evaluation conditions, **do not transition status to accepted**. A chat message saying "temporarily accepted" is insufficient when governance requires formal approval.

### 4.3. Example Risk Acceptance Record (Simulated)

~~~yaml
# Learning governance template. Not Jira/DefectDojo/ZAP syntax.
risk_exception:
  exception_id: "RA-2026-014"
  finding_id: "APP-HEADER-021"
  verified_status: "CONFIRMED"
  disposition: "RISK_ACCEPTED"
  asset_scope:
    service: "legacy-reporting"
    environment: "staging-with-restricted-access"
    route_pattern: "GET /reports/preview"
    commit_or_deployment: "abc1234"
  vulnerability: "response lacks a required policy header"
  inherent_risk: "MEDIUM_by_internal_methodology"
  residual_risk: "LOW_by_internal_methodology"
  assumptions:
    - "endpoint remains restricted to approved test identities"
    - "documented gateway controls remain enabled"
  compensating_controls:
    - "gateway allowlist validated in security review"
    - "access audit and alerting enabled"
  remediation_owner: "reporting-team"
  remediation_target: "2027-01-15"
  approved_by_role: "authorized-business-risk-owner"
  reviewed_by: "AppSec"
  approved_on: "2026-12-07"
  expires_on: "2027-01-31"
  review_triggers:
    - "endpoint becomes externally accessible"
    - "gateway rule changes"
    - "application version changes"
    - "incident or new vulnerability intelligence"
  supporting_evidence: "REDACTED-REVIEW-014"
  decision_history: "tracked in approved risk register"
~~~

This is **not a real approval**. Dates, service names, and risk ratings are illustrative; acceptance thresholds and approval authority are defined by **organizational policy**. Never copy a mock `approved_by_role` status as proof of authorization.

### 4.4. Acceptance, Mitigation, and Remediation Are Three Different Actions

| Treatment | What changes | Outcomes to track |
| --- | --- | --- |
| **Remediation** | Eliminates the flaw condition at its root cause | Retest, verify bug gone, regression |
| **Mitigation** | Reduces likelihood/impact of a still-existing flaw | Verify control effectiveness, limits, and lag |
| **Risk acceptance** | Decision to retain residual risk within term/scope | Approval, rationale, expiry, review |
| **Risk transfer/sharing** | Transfers or shares part of consequences via valid mechanism | Remaining accountability and contracts; does not delete bug |
| **Risk avoidance** | Removes the feature/asset/exposure path causing risk | Confirm exposure gone and operational impact |

An organization may **mitigate** and **accept residual risk** simultaneously; yet that never turns a TP label into FP. If a compensating control fails or exposure expands, **reassess immediately** without waiting for the expiration date.

### 4.5. Keep Exception Scope as Narrow as Possible

For instance, a tool flags `CVE-XXXX` in a fixed image. Approval for **digest A, service X, internal environment Y** does not automatically apply to **digest B, service Z, public production**. An exception keyed solely by rule ID because "there are too many findings" can inadvertently accept unreviewed cases.

When pipelines use allowlists/exceptions, match **finding identifier + resource/scope + environment + expiry + approver**, retain an audit trail, and fail if the exception has expired.

## 5. What Is NOT a False Positive?

### 5.1. Failed Reproduction Due to Broken Test Setup

Suppose ZAP flags suspected **BOLA**, but the analyst used an expired session for account B. Every request to `/api/orders/A101` receives an HTML login page with HTTP `200`. Concluding "BOLA false positive" is wrong because **the test never reached authorization logic**.

The proper conclusion is:

~~~text
status: TEST_SETUP_FAILED
reason: session expired; request redirected to login page
missing_evidence: valid baseline A->A and B->B;
                  cross-user test did not reach object handler
next_action: restore authorized test sessions and fixtures
security_verdict: NOT_EVALUATED
~~~

Similarly, a WAF blocking before the app, CSRF/nonce errors, missing classpath in CodeQL, rules excluded from a module, scanner lacking repository access, or `429` rate limits **do not automatically produce a negative vulnerability result**.

### 5.2. "Internal Only" Is Not a False Positive

An admin endpoint with a real authorization bug that is reachable only over an internal network may have **lower likelihood** than a public endpoint. That can affect **priority or residual risk**, but does not make the missing authorization condition an FP. Record:

- Confirmed technical flaw.
- Current exposure and trust boundaries.
- Verified compensating controls.
- Owned decision to remediate/mitigate/accept.

When the environment shifts from private to public, priority ratings can change rapidly while the underlying TP verdict stays consistent.

### 5.3. "Behind a WAF" Is Not a False Positive

A WAF often mitigates certain dangerous requests, yet may not block every variant, route, internal path, or authorized client. If code still concatenates SQL unsafely, **the source flaw may still exist**. You may mark **mitigated by validated control**, not auto-close as FP.

Conversely, if a scanner mistakes a **WAF block page** for an application disclosing a stack trace, that specific **alert** can be an FP once the response origin is proven. Distinguish "WAF mitigates real risk" from "WAF generates misleading output causing a scanner misreport".

### 5.4. "No Patch Available" Is Not a False Positive

A CVE genuinely affecting a used package with no fixed version yet is still an issue. It may require:

- Restricting exposure/privileges.
- Tracking vendor advisories.
- Testing compensating controls and alerting.
- Setting an SLA or temporary exception per process.
- Retesting when a patch ships.

Marking FP merely because "there is no fix" corrupts technical data, hides backlog, and drops the trigger when a patch is released.

### 5.5. "Low Severity" Is Not a False Positive

Severity is the **seriousness/impact under an assessment model**, whereas FP is the **factual inaccuracy of the alert condition**. A low-severity missing header can be 100% TP. A scanner-rated critical alert can be FP if proven to be a static documentation string.

### 5.6. "Already Fixed" Is Also Not FP

If commit A had an auth flaw and commit B fixed it with passing regression tests:

- The finding at **commit A** remains a **confirmed historical finding**.
- The current status for **commit B** is **fixed/verified** after retesting.
- Do not rewrite commit A's history as FP.
- If any deployment still runs A, the finding may remain **unremediated in that environment**.

Thus, distinguish the **verdict at detection time** from **remediation status per deployed artifact**.

## 6. False Negatives and Coverage Gaps: Zero Alerts Does Not Mean Zero Bugs

### 6.1. How Do They Differ?

**False negative (FN):** a check expected to detect a bug class within its **defined scope** ran with proper inputs, yet missed a real flaw. For example, a Semgrep rule designed to catch direct SQL concatenation misses an in-scope variant.

**Coverage gap:** a method, file, language, feature, role, branch, route, or environment **was never included in the check or executed validly**. For example, CodeQL failed to extract a Java module, or DAST did not log into the API. A gap should not be counted as an FN of rule performance if the rule never had a chance to evaluate it.

| Situation | Appropriate label | Why |
| --- | --- | --- |
| Positive fixture has SQL concat; Semgrep rule runs properly yet misses it | Rule FN | Bug lies inside rule scope |
| Repo has Kotlin, scan targets only Java, Kotlin module out of scope | Coverage gap | No check ran on Kotlin |
| ZAP tests post-login handlers, misses a flaw in a validly tested endpoint | Potential test strategy FN | Requires verifying ground truth and case coverage |
| ZAP sees only login due to misconfigured auth | DAST setup/coverage gap | Endpoint was never tested |
| Rule raises a false finding on properly guarded code | FP | Proof of correct guard exists |
| Lacking evidence to conclude | Needs investigation | Insufficient basis for TP/FP |

### 6.2. Ground Truth and Quantification Limits

To measure **precision/recall**, you need a reasonably reliable labeled dataset:

| | True bug per ground truth | No bug per ground truth |
| --- | --- | --- |
| **Tool alerts** | TP | FP |
| **Tool silent** | FN | TN |

For clearly labeled samples:

\[
\text{Precision}=\frac{TP}{TP+FP},\qquad
\text{Recall}=\frac{TP}{TP+FN}.
\]

Example fixture set:

| Component | Illustrative count |
| --- | ---: |
| TP | 18 |
| FP | 6 |
| FN | 2 |
| TN | 24 |

Then precision = `18/(18+6)=75%` and recall = `18/(18+2)=90%` **on the labeled sample set**. These numbers are **not** the vulnerability detection rate across the entire application if the sample is unrepresentative, labels are uncertain, or files were skipped.

In practice, FN/TN counts are hard to know because all undiscovered vulnerabilities are unknown. Never set `FN=0` or recall = 100% from "0 alerts after scan".

### 6.3. Errors/Coverage Gaps in SAST

- Java source scanned only partially due to missing monorepo build/extraction modules.
- Generated code or custom framework wrappers lack source/sink models.
- Rules skip files via ignore patterns or misconfigured paths.
- Engine/parser lacks support for the language or syntax version in use.
- Outdated vulnerability databases or rule packs.
- Code paths outside query scope or using reflection/dynamic dispatch.

**SAST outputs must include scanner version, rule/query version, module count, parse/extraction warnings, and excluded paths.**

### 6.4. Errors/Coverage Gaps in DAST

- Missing appropriate account/role/tenant, making BOLA untestable.
- Expired tokens or missing CSRF tokens violating preconditions.
- Scanner fails to crawl SPA/API routes or GraphQL/gRPC/WebSocket variants.
- WAF/rate limit blocks before the handler; HTTP `403/429` does not prove app authorization.
- DAST disallowed from running risky mutations or lacks rollback.
- Wrong URL/deployment scanned, mismatched against commit and feature flags.

**Report coverage by valid test cases and trust boundaries**, not merely by HTTP request counts, crawled URLs, or alert counts.

## 7. SAST Scenario: Triaging a Semgrep Alert

### 7.1. "Find Record by ID" Alert Is Insufficient to Conclude BOLA

A simple Semgrep rule might look for repository lookups by ID in Java:

~~~yaml
# Illustrative heuristic; not tuned for production apps.
rules:
  - id: review-unscoped-entity-lookup
    languages: [java]
    severity: INFO
    message: >-
      Check object-level authorization after fetching entity by ID.
      This finding is a review candidate, not standalone proof of BOLA.
    pattern: $REPO.findById($ID)
~~~

This rule matches both **buggy code and safe code**. Below are two **illustrative Java snippets**; assume principal, repository, policy, and DTO are defined in the project.

**TP candidate — missing object-level guard:**

~~~java
@GetMapping("/api/orders/{id}")
@PreAuthorize("isAuthenticated()")
public OrderDto readOrder(@PathVariable UUID id) {
    Order order = repository.findById(id)
            .orElseThrow(NotFoundException::new);
    return OrderDto.from(order);
}
~~~

`isAuthenticated()` only verifies the caller is logged in; it does not verify the caller **may read the order with that ID**. Without a guard at another service/repository/DB layer, this is a **strong BOLA TP candidate**.

**Heuristic FP candidate — proper authorization guard before response:**

~~~java
@GetMapping("/api/orders/{id}")
public OrderDto readOrder(
        @PathVariable UUID id, Authentication auth) {
    Order order = repository.findById(id)
            .orElseThrow(NotFoundException::new);

    // Assumes accessPolicy uses trusted identity,
    // checks owner/tenant/sharing, and is actually enforced.
    if (!accessPolicy.canRead(auth, order)) {
        throw new ResponseStatusException(HttpStatus.NOT_FOUND);
    }
    return OrderDto.from(order);
}
~~~

Because both snippets contain `findById`, the rule alerts on both. To mark **FP on the safe snippet**, the reviewer must verify that `accessPolicy.canRead()`:

1. Actually executes before any data fields are exposed or side effects occur.
2. Takes `auth` from an authenticated security context, not a client-supplied `userId`.
3. Enforces **owner/tenant/sharing relationships** and permission for the exact operation.
4. Has no branch, exception, or asynchronous callback bypassing the check.
5. Has positive and negative integration tests per policy.

If `accessPolicy.canRead()` always returns `true` or checks only role, the second snippet **can still be a TP**. **The method name `canRead` is not proof of protection.**

### 7.2. Distinguishing Inaccurate Rule from Risk Acceptance

Suppose the guardless snippet was confirmed as BOLA on staging. The dev team says: "Accept it temporarily because the API is only on the internal network; AppSec please mark FP."

**Correct classification:**

~~~text
technical_verdict = CONFIRMED_BOLA
exposure          = INTERNAL_APPROVED_NETWORK (to be verified)
current_control   = NETWORK_RESTRICTION (evidence required)
risk_disposition  = REMEDIATION_PLANNED_OR_ACCEPTED_IF_APPROVED
false_positive    = NO
~~~

If the authorized approver **has not yet approved** the exception, do not mark accepted. Even if network restriction is truly active, it is only an **exposure-reducing control**; internal accounts or a compromised workload could still access the API against policy.

### 7.3. Using Fixtures for Rule Regression

| Fixture | Description | Business label | Initial heuristic expectation |
| --- | --- | --- | --- |
| P-01 | `findById(id)` then return DTO, no guard | TP if no other control | Fires alert |
| N-01 | `findById(id)` then trusted `canRead` | No BOLA on that path | May still alert -> rule FP |
| N-02 | `findByIdAndOwnerId(id, verifiedPrincipal)` | No BOLA per owner policy | Does not match simple rule |
| P-02 | `getByExternalKey(id)` skips owner | TP per policy | May miss -> FN |
| E-01 | Repository query subject to database RLS | Depends on runtime config | Cannot conclude yet |
| E-02 | Test-only route not deployed | Does not apply to target deployment | Review scope and profile |

**Do not delete N-01 from the negative set just to make precision look good**; doing so loses regression test coverage. Instead, refine the rule using call-site context or keep it as "needs review" with triage rather than turning a heuristic into an ungrounded critical finding.

### 7.4. Triage Record for Semgrep

A minimal record:

~~~yaml
semgrep_triage:
  finding_id: "SG-BOLA-042"
  rule_id: "review-unscoped-entity-lookup"
  rule_revision: "R7"
  source_commit: "abc1234"
  location: "OrdersController.readOrder"
  signal: "repository.findById receives request-controlled ID"
  security_property: "caller must be authorized for target order"
  guard_evidence: "accessPolicy.canRead reviewed before response"
  runtime_context: "staging integration fixture A/B"
  verdict: "FALSE_POSITIVE_OF_THIS_HEURISTIC"
  limitations: "other routes not evaluated"
  reviewer: "application-owner + AppSec"
  reopen_if: "policy, repository or request flow changes"
  suppression: "none until approved"
~~~

The conclusion above holds only if **guard_evidence was genuinely reviewed and tested**; this is an illustrative record. A rule setting `severity: INFO` does not dictate BOLA risk ratings if a real bug exists.

## 8. SAST Scenario: CodeQL Flags Data Flow to SQL

### 8.1. Data Flow and Control Flow Must Be Read Together

CodeQL can provide a data-flow path from an untrusted **source** (e.g., `@RequestParam`) through helpers to a **sink** like `Statement.executeQuery()`. Reading the source–sink path shows **how data travels**, yet the reviewer must also check:

- Does the data ultimately enter **SQL structure** or a **bound value** in a prepared statement?
- Is there a sanitizer/allowlist or query builder that actually constrains SQL structure?
- Are there conditional branches or different variables where guards fail to cover the flagged path?
- Was this module properly extracted by CodeQL, and is the code path in the target artifact?
- Did the query use default models, custom models, or unsupported wrappers/frameworks?

**Taint propagation** alone does not prove a vulnerability without knowing sink semantics and safe transformations. Conversely, a broken data-flow path due to missing models can cause an **FN**.

### 8.2. Dangerous Code Example and Fixed Variant

**TP candidate — direct string concatenation into SQL:**

~~~java
public List<Map<String, Object>> searchByEmail(String email) {
    String sql = "SELECT id, email FROM customers WHERE email = '"
            + email + "'";
    return jdbcTemplate.queryForList(sql);
}
~~~

If `email` originates from untrusted input and this statement executes as shown, this is an SQL injection pattern requiring remediation. Do not test payloads that alter or delete data to prove it; evidence from source–sink, query construction, and test fixtures is typically sufficient.

**Safe variant within specific scope:**

~~~java
public List<Map<String, Object>> searchByEmail(String email) {
    String sql = "SELECT id, email FROM customers WHERE email = ?";
    return jdbcTemplate.queryForList(sql, email);
}
~~~

In the second example, `email` is bound as a **data value** via the `JdbcTemplate.queryForList(String, Object...)` overload. However, if **table/column names or ORDER BY** are concatenated from input elsewhere, binding values does not protect that SQL structure; an allowlist or proper query API is required.

### 8.3. When Is It FP, Confirmed, or Unverified?

| Observation | Classification | Required evidence |
| --- | --- | --- |
| SQL concat of untrusted input into `Statement` and path executes | Strong TP candidate; confirmed after full review | Source–sink, sink semantics, preconditions |
| Rule flags an overload properly binding data via prepared statement | Potential FP for this specific alert | API overload, parameter binding, tests |
| Query calls internal helper `safeQuery()` with unknown implementation | **Needs investigation** | Read helper, sink, and call path |
| CodeQL failed to extract module containing `safeQuery()` | **Coverage gap** | Build/extractor diagnostics |
| Risk owner approves keeping concat in a restricted system | **Confirmed + risk accepted if valid** | Approval record, compensating controls, expiry |
| Flaw fixed in commit B; commit A finding remains in historical report | **Fixed at B**, not FP at A | Diff, tests, artifact/deployment trace |

### 8.4. CodeQL Database/Model Gap Is an Independent Situation

A CodeQL job finishes cleanly as a workflow step, yet a key Java module was not extracted or a custom framework was mis-modeled. If zero findings appear in that module, the proper state is **COVERAGE_INCOMPLETE**, not **false positive**, **true negative**, or **risk accepted**.

CI must retain **database creation/build logs, extractor warnings, version, query pack, and module lists**, not just the SARIF findings table.

## 9. DAST Scenario: ZAP and Misleading Conclusions

### 9.1. A ZAP Alert Is an HTTP Observation, Not Ground Truth

ZAP can:

- Detect **missing security headers** via passive scanning on observed responses.
- Flag **suspected injection/reflection** based on active-scan requests/responses within authorized scope.
- Provide URL, parameter, evidence, confidence, risk rating, and rule metadata.

Yet it **does not inherently know** business authorization policies, object ownership, or whether an HTML 200 is actually a login page. During triage, examine:

1. Which **request**, under which session/role, and against which application version?
2. Did the **actual response** come from the app, WAF, CDN, ingress, login redirect, or cache?
3. Were the right **preconditions** met to test the hypothesis?
4. Does the evidence indicate a real flaw or merely a string reflected in a safe context?
5. Do positive/negative controls and server-side evidence support the conclusion?
6. Was the test blocked by rate limits, CSRF, 401, or 502 before reaching target logic?

Do not run active scans on production or use someone else's credentials just to turn an alert into TP.

### 9.2. Example A — Missing Header: TP Is Not Automatically Critical

Suppose ZAP passive scan observes an in-scope HTTPS response **lacking `Content-Security-Policy`**. Organizational policy requires CSP on HTML pages containing sensitive data.

Checks needed:

- Is the response a browser-rendered HTML document or JSON/image/API where CSP does not apply the same way?
- Does internal policy require CSP on this route?
- Is the header present on normal responses yet missing on **error/redirect pages**?
- Is the header injected by the app, web server, CDN, or ingress?
- Is a **report-only** CSP present while an enforced policy is required?

If an in-scope HTML page lacks a policy-required CSP, it may be a **confirmed configuration gap**. Still, **do not automatically rate it critical or claim XSS is exploitable**. An approved risk acceptance may apply if policy permits, yet do not turn a missing header into FP simply because no XSS was found.

### 9.3. Example B — Suspected XSS Where Text Is Properly Encoded

Suppose the scanner sends an authorized **benign marker** in a search parameter and sees the marker in HTML. Reflection alone does not prove XSS. Reviewers must check:

- Is the marker inside a **text node, HTML attribute, JavaScript string, URL, or CSS**?
- Is output encoding applied **for the exact context**?
- Are relevant template escaping, sanitizers, or CSP proven active?
- Does any DOM path pass untrusted data into `innerHTML` or dangerous sinks?
- Did the scanner misread a WAF/cache response or static documentation page?

If input is proven properly encoded and never enters an execution context on the flagged path, the alert can be **FP**. If a single probe marker simply produced no effect without context analysis, the verdict is **insufficient evidence**, not automatically safe across all contexts.

### 9.4. Example C — BOLA and HTTP 200 Status

An API `GET /api/orders/A101` receives HTTP 200 using test account B. Inspect the body:

| Observation | Interpretation |
| --- | --- |
| HTTP 200, yet body is HTML login page | **AUTH_SETUP_FAILED**, does not prove BOLA |
| HTTP 200 and business error JSON, no data leaked | Does not prove unauthorized object access |
| HTTP 200 with full A101 data owned by A, policy forbids B | **Candidate/confirmed BOLA** once session/object and response origin are verified |
| HTTP 403 from WAF blocking before handler | **TEST_BLOCKED_BY_WAF**, object authz not evaluated |
| HTTP 404 and A can no longer access A101 | Fixture may have been deleted; broken setup |
| HTTP 404 for B, A still reads A101, AppSec confirms policy | Potentially proper denial in evaluated testcase |

Do not infer "403 = safe" or "200 = BOLA" without response semantics, policy, and valid baselines.

### 9.5. Example D — Scanning the Wrong Build

A ZAP finding on staging came from build `abc1234`; the dev team deployed build `def5678`, tested manually, and saw no bug. That does not make the original finding FP:

- Record **confirmed at abc1234** if evidence exists.
- Verify **fixed/retired at def5678** using the matching fixture request and regression tests.
- Check whether production runs either build or another build.
- Preserve finding history; do not alter old verdicts to make reports look cleaner.

### 9.6. Role of DAST in Risk Acceptance

DAST can help verify **compensating controls**: e.g., a WAF lets only test accounts from approved networks call a route, or an endpoint is blocked at ingress. Yet testing one path **does not prove no other path exists**. If the underlying flaw remains in code, the risk register must record **residual risk**, control limits, and re-review conditions.

## 10. Classification Differs from Prioritization: Severity, Confidence, Risk, and Priority

### 10.1. Do Not Let One "High" Column Represent Everything

A dashboard typically has multiple dimensions:

| Dimension | What does it ask? | Example |
| --- | --- | --- |
| **Technical verdict** | Is the flaw real per evidence? | TP / FP / needs investigation |
| **Detector confidence** | How confident is the scanner in its match? | High confidence pattern vs. low confidence heuristic |
| **Severity** | If the flaw exists, what are the impact and conditions per scoring method? | CVSS score/qualitative high |
| **Exposure/reachability** | Where and with what privileges can the component be reached? | Public API, internal admin, unreachable code |
| **Likelihood/threat context** | Are there exploitation signs or conditions making risk materialize? | Threat intelligence or actual usage |
| **Business impact** | Which data, services, or processes are affected? | Personal data, transactions, availability |
| **Remediation priority** | What must be handled first with current resources? | P0/P1/P2 per internal policy |
| **Disposition** | Remediate, mitigate, accept, or investigate? | Remediate / mitigate / accept |
| **Workflow state** | What step is the ticket in? | Open / under review / fixed pending verify |

**High confidence != high severity**: a low-severity header flaw can be detected with high certainty. **High severity != confirmed**: a high-severity rule can still be FP. **Risk accepted != low severity**: a risk owner may approve a special exception per policy, but must not downgrade severity to justify it.

### 10.2. CVSS Is Useful, Yet Not the Sole Priority Decision

**CVSS (Common Vulnerability Scoring System)** describes vulnerability severity across factors such as attack vector, privileges required, user interaction, and impact. When used, specify the **CVSS version and vector/assumptions**. CVSS neither proves a vulnerability is real nor sets business priority by itself.

Examples:

- A CVE in an unused library may have a **high CVSS base**, yet deployment context differs.
- A BOLA requiring only a customer account that reads another tenant's financial data may warrant high priority despite having no CVE ID.
- A confirmed vulnerability on an undeployed test endpoint has different **deployment relevance** from a public runtime bug.
- A highly privileged internal service can have major impact if a workload is compromised, even without public Internet exposure.

Do not **invent a CVSS vector** from a few lines of code lacking facts. When information is missing, mark **provisional** and list assumptions needing verification.

### 10.3. A Simple Prioritization Method (Illustrative)

To communicate with teams, a qualitative **impact x likelihood** matrix can help. This is not a mandatory standard:

| Impact \ Likelihood | Low | Medium | High |
| --- | --- | --- | --- |
| **Low** | Low | Low | Medium |
| **Medium** | Low | Medium | High |
| **High** | Medium | High | Critical |

Before applying the matrix, reviewers must record **why** likelihood is low/medium/high: required identity, internet exposure, exploit maturity, guards, logging, threat intel, and value of accessed data. **Never use failed test attempts** as the sole proof of low likelihood.

Some teams also add:

- **CISA KEV** if the CVE appears in the known exploited catalog, checked periodically against authoritative sources.
- **EPSS** for reference estimates of a CVE's exploitation likelihood over a time window; this is a **probability signal**, not confirmation that your system is under attack.
- Threat modeling, internet reachability, privileged paths, business data, and compliance constraints.
- Fix availability, release dependencies, deployment lead time, and rollback capability.

These signals **supplement technical facts**; they must never flip an FP to TP or vice versa.

### 10.4. Scanner Severity vs. Post-Triage Priority

| Simulated finding | Scanner rating | Technical verdict | Verified context | Suggested priority for owner review |
| --- | --- | --- | --- | --- |
| SQL injection in public search API | High | Confirmed | Source->sink, unauthenticated exposure, sensitive data | Very high |
| Semgrep `findById` rule with full guard | High per misconfigured rule | FP | Proper policy check before output | No bug fix needed; tune rule/triage |
| Missing header on non-sensitive page | Medium | Confirmed config gap | No proven XSS exploit path | Per baseline/SLA |
| High CVE in image without fix yet | High | Confirmed package/advisory match; impact under review | Owner-verified compensating controls | Evaluate risk acceptance or temporary mitigation |
| ZAP reports 0 alerts, unauthenticated | None | Scan incomplete | Never reached protected API | Prioritize fixing setup/coverage |
| BOLA on internal tenant API | High | Confirmed | Internal customer access, cross-tenant data | Potentially very high even if non-public |

**Priorities are illustrative only** and do not replace corporate policy or decision authority. An FP status on one rule does not imply zero risk on other code paths.

### 10.5. SLAs, Deadlines, and Exceptions

Remediation SLAs typically depend on severity, exposure, ownership, and legal/contractual obligations. There is no single mandatory SLA across all organizations. If an internal program uses an example like:

~~~text
Critical confirmed: owner assigned immediately, emergency review
High confirmed: tracked in near-term remediation plan
Medium confirmed: scheduled in agreed sprint/release
Low confirmed: backlog with owner and review
Accepted risk: explicit approval + scope + expiry + monitoring
Unverified urgent signal: timeboxed investigation, not buried
~~~

this is **only a thinking framework**, not an automatic time commitment. An "unverified critical" still needs **urgent triage** despite lacking full evidence, yet should not be displayed as a confirmed TP.

## 11. Repeatable Triage Process from Alert to Decision

### 11.1. Step 1 — Preserve Alert and Provenance

Immediately upon receiving a finding:

- Record **detector name, rule/query/plugin ID, version, timestamp**.
- Record **source commit, module/path/line**, image digest, or URL/deployment.
- Keep controlled original reports and **redacted** extracts.
- Save job state: did the scan finish, fail, exclude modules, or crawl unauthenticated?
- Identify the **asset owner** and prioritize investigation if potential impact is severe.

Do not delete alerts from dashboards before triaging just because they look noisy.

### 11.2. Step 2 — Write a Testable Security Hypothesis

A ticket saying "Potential vulnerability, please fix" is insufficient. Translate it into:

> "On commit X, input controlled by user B can reach the order-lookup repository by ID; no owner/tenant check is observed before returning the DTO. If true, user B can read A's orders against policy. Verify service/DB guards and test using authorized fixtures A/B."

A clear hypothesis exposes **the exact condition to prove or refute**, avoiding vague debates.

### 11.3. Step 3 — Check Preconditions and Scope

~~~mermaid
flowchart TD
    A["Finding enters triage"] --> B["Asset + build + rule + target scope"]
    B --> C{"Scanner and preconditions valid?"}
    C -->|No| D["SCAN_FAILED / COVERAGE_GAP; fix setup"]
    C -->|Yes| E["Identify policy, source/sink or runtime behavior"]
    E --> F{"Evidence of the issue?"}
    F -->|Insufficient| G["NEEDS_INVESTIGATION + owner + next evidence"]
    F -->|Proven absent| H["FP + reason + review scope"]
    F -->|Present| I["CONFIRMED + severity/priority"]
    I --> J{"Authorized disposition"}
    J -->|Remediate| K["Fix + regression + deploy verify"]
    J -->|Mitigate| L["Control proof + residual risk"]
    J -->|Accept| M["Risk owner approval + expiry + monitoring"]
    M --> N["Re-review on expiry or condition change"]
    L --> N
~~~

Preconditions may include:

- **SAST:** code in scope, module parsed/extracted, framework properly modeled.
- **DAST:** valid credentials/CSRF/role/fixture, request reaches app handler, not masked by WAF/rate limits.
- **Image/CVE:** package and version accurately identified, image digest matches deployment.
- **IaC/config:** file is rendered/deployed rather than a template/test fixture; what is the effective state.

If preconditions are missing, do not force a TP/FP verdict. Document what is missing and who can provide the evidence.

### 11.4. Step 4 — Safe Verification by Method

| Method | Verification practice | Do not do |
| --- | --- | --- |
| Semgrep | Inspect match, context, guards, positive/negative fixtures | Do not mark TP solely from pattern match |
| CodeQL | Trace source–sink, query assumptions, framework models | Do not treat a data-flow path as always exploitable |
| ZAP | Baseline with fixture accounts, response body, app traces | Do not probe real IDs/secrets or active scan outside ROE |
| SCA/image | Package/advisory version, digest, fix availability, deployment | Do not infer ZAP silence = CVE FP |
| IaC/config | Render/profile, cloud effective state, policy | Do not treat raw templates as deployed proof |

Any check with side effects requires an owner, isolated environment, limits, and rollback. For dangerous operations, **unit/integration tests or code review** can supply evidence without runtime exploitation.

### 11.5. Step 5 — Separate Verdict and Disposition

Design tickets with at least these independent fields:

~~~yaml
technical_verdict: "CONFIRMED"  # or FP / UNVERIFIED
workflow_state: "IN_REMEDIATION"
risk_disposition: "REMEDIATE"  # or MITIGATE / ACCEPT
severity: "HIGH"
priority: "P1_BY_INTERNAL_POLICY"
retest_state: "NOT_YET_RETESTED"
~~~

This is a **mock schema**, not a standard tool format. For instance, a confirmed bug temporarily accepted can carry `technical_verdict: CONFIRMED` and `risk_disposition: ACCEPT`, while remaining in the active backlog inventory.

### 11.6. Step 6 — Assign Owner and Next Action

- **Confirmed:** owner fixes, assesses impact/prioritization, builds regression tests.
- **FP:** rule owner tunes/suppresses within exact scope, stores reason/evidence.
- **Needs investigation:** investigator assigned with missing-evidence checklist and deadline.
- **Coverage gap:** scanner/CI owner fixes auth, extractor, scope, or environment.
- **Risk accepted:** risk owner reviews/approves, AppSec logs it, monitors expiry and controls.
- **Duplicate:** link to canonical finding and retain affected-path scope.

Do not collapse every state into "Closed", because pipelines and management then lose visibility into what was **fixed**, what was merely **accepted**, and what was **never evaluated**.

### 11.7. Step 7 — Retest and Close Under Clear Conditions

After fixing:

1. Ensure the **exact commit/build, image digest, and deployment** include the fix.
2. Run **positive** (valid workflow works) and **negative** (unauthorized path blocked) unit/integration regression tests.
3. Rerun appropriate SAST/DAST checks, matching **the same path/fixture/rule** where feasible.
4. Verify no unintended **side effects** or disclosures occurred during tests.
5. Record redacted evidence and any untested areas.
6. Close as `FIXED_VERIFIED` when criteria are met; if only PR-merged without deployment, mark **FIXED_IN_CODE_PENDING_DEPLOYMENT**.

Do not change the earlier finding to FP; keep fix and verification history tied to each build.

### 11.8. Step 8 — Post-Closure or Post-Acceptance Monitoring

A finding may need reopening if:

- The fix is reverted or another API version still has the flaw.
- Sharing/authorization policy changes.
- WAF/ingress controls are disabled or a route becomes public.
- Risk acceptance expires without renewal.
- A new advisory raises risk or active exploitation indicators appear.
- Scanner models uncover a previously uncovered variant.

Hence **traceability** from finding to code, rule, policy, deployment, and owner matters more than achieving high closed-ticket counts.

## 12. Suppressions, Allowlists, and Exceptions: Avoid Misusing Tools

### 12.1. Three "Stop Alerting" Mechanisms Have Different Meanings

| Mechanism | Purpose | Minimum conditions |
| --- | --- | --- |
| **False-positive suppression** | Prevent repeating reviewed false alarms | Exact finding/rule scope, FP evidence, review trigger |
| **Risk acceptance exception** | Allow release despite a **real bug** accepted by risk owner | Risk record with owner, approval, expiry, compensating controls |
| **Temporary waiver for scan failure** | Allow special operations when a scan did not complete | Separate authority, bounded scope/time, plan to restore coverage |

An exception for a **scan that did not run** proves neither presence nor absence of bugs. Surface **coverage gaps** even when a build is cleared for release under an exception process.

### 12.2. Narrower Suppressions Are Easier to Govern

Illustrative exception record:

~~~yaml
# Hypothetical registry; not direct Semgrep/CodeQL configuration.
security_exception:
  id: "EXC-042"
  category: "FALSE_POSITIVE"
  finding_ref: "SG-BOLA-042"
  rule_ref: "review-unscoped-entity-lookup"
  source_revision: "abc1234"
  resource_scope: "OrdersController.readOrder"
  reason: "verified object policy runs before DTO serialization"
  evidence_ref: "REDACTED-REVIEW-042"
  reviewer: "AppSec"
  created_on: "2026-12-07"
  review_on: "2027-01-15"
  triggers:
    - "security policy or repository query changes"
    - "rule definition changes materially"
~~~

For real accepted bugs, use `category: RISK_ACCEPTANCE` and **link the signed/workflow-approved risk-owner record and expiry**. Never copy a `false_positive` rationale into an exception for a real bug.

### 12.3. Inline Ignores/Suppressions Must Not Become Governance Loopholes

In some ecosystems, developers can annotate code to suppress a rule or use ignore lists, baseline files, or SARIF dismissals. This helps reduce noise when reviewed, yet carries risks:

- Overly broad ignores, such as entire directories or all findings of rule `sql-injection`.
- Suppressions lacking a **reason or approver**.
- Comments copied into new code where the context no longer holds.
- New rules/logic hidden because a baseline auto-accepts every finding.
- Missing **expiry or review triggers** for decisions dependent on changing conditions.
- Release policies inspecting only "remaining alerts" without tracking suppression/waiver counts.

Remediation approach:

1. Suppress **specific findings** where tools allow, rather than disabling an entire rule when one spot is FP.
2. Record **reason, evidence, reviewer, owner, scope**.
3. Separate `suppression_reason=FALSE_POSITIVE` from `risk_accepted`.
4. Track new suppressions in PRs and require policy-defined review.
5. Set expiration/re-evaluation conditions for runtime-dependent suppressions.
6. Scan excluded areas and evaluate gaps separately.

If a rule genuinely has very low precision, move the **rule to audit/needs-review mode**, test fixtures, and improve its model instead of accumulating thousands of unchecked ignores.

### 12.4. CVE Exceptions and Advisory Updates

For SCA/image CVEs, exception scope should bind:

- **Advisory/CVE ID** (and known aliases).
- **Package name, version/distro, image digest, or artifact**.
- **Vulnerability DB/scanner timestamp** and fixed-version info.
- **Affectedness assessment**: build, runtime usage, exposure.
- **Risk owner, expiry, patch trigger**.

A CVE may receive a vendor **backported fix** in a package version named differently from upstream. If a scanner fails to recognize the vendor fix status, that can be an FP of **advisory matching** needing proof from reliable package metadata. Yet if the CVE genuinely exists, "no patch yet" is not FP.

### 12.5. Never Suppress a Scan Failure

If CodeQL database creation fails or ZAP login fails, recording a "false positive" suppression for the whole job is a category error. The pipeline must maintain:

~~~text
scan_execution_state = INCOMPLETE
security_verdict      = NOT_EVALUATED_FOR_MISSING_SCOPE
exception_required    = RELEASE_WAIVER_IF_POLICY_ALLOWS
owner                 = scanner_or_pipeline_owner
next_action           = restore tool/config and rerun
~~~

A valid release waiver, if permitted by policy, **does not turn a failed check into a pass**; it documents a **temporary governance decision** over missing certainty.

## 13. CI/CD: Separating Rule Signals, Confirmed Issues, and Risk Decisions

### 13.1. Typical Pipeline

~~~mermaid
flowchart TD
    A["PR / commit / image digest"] --> B["Semgrep/CodeQL and in-scope scans"]
    B --> C{"Scan execution, extraction, auth coverage valid?"}
    C -->|No| D["SCAN_INCOMPLETE; do not treat as clean"]
    C -->|Yes| E["Ingest finding + rule metadata + artifact ID"]
    E --> F["Bounded auto-dedupe + policy triage"]
    F --> G{"How is finding classified?"}
    G -->|Reviewed FP| H["Narrow suppression + reason"]
    G -->|Confirmed| I["Severity + owner + remediation"]
    G -->|Unverified| J["Investigation ticket and timebox"]
    I --> K{"Valid risk acceptance?"}
    K -->|No| L["Apply severity/priority release policy"]
    K -->|Yes| M["Check scope, approver, expiry, and controls"]
    H --> N["Audit + metrics + regression"]
    J --> N
    L --> N
    M --> N
    D --> O["Coverage remediation or separate release waiver"]
~~~

**Do not auto-mark FP merely because the same rule/file was dismissed in an older commit.** An edited line, changed guard, or new context can make the new finding a TP.

### 13.2. Non-Runnable Policy Example

~~~yaml
# Quality gate pseudoconfig; implement with your own CI/tooling.
security_triage_gate:
  require_scan_execution_success: true
  require_scope_and_module_coverage_report: true
  classify_alerts_before_closure: true
  confirmed_findings:
    enforce_severity_and_business_priority_policy: true
    require_assigned_owner: true
    allow_release_only_with_approved_exception_if_policy_allows: true
  false_positives:
    require_evidence_and_review: true
    disallow_blanket_ignores: true
  accepted_risks:
    require_risk_owner_approval: true
    require_scope_and_compensating_controls: true
    require_expiry_or_reapproval: true
  unknowns:
    require_timeboxed_investigation: true
    keep_visible_in_reporting: true
  coverage_gaps:
    require_separate_waiver_if_release_proceeds: true
    never_count_as_pass: true
  reports:
    redact_credentials_and_pii: true
    retain_decision_history: true
~~~

This is a **proposed policy structure**, not a real configuration file for Semgrep, CodeQL, ZAP, or any CI provider. Map it onto schemas/capabilities supported by your organization.

### 13.3. Why "0 Open Critical" Is an Insufficient KPI

A dashboard can show 0 criticals because:

- Every finding was fixed and verified.
- Findings were wrongly marked **FP**.
- All criticals became **accepted risks**.
- The scanner skipped a key module.
- Many findings were ignored via a global baseline.
- New assets are missing from inventory.

All scenarios display "0 open critical", yet **program risk and quality differ completely**. Report separately:

| Metric | Meaning |
| --- | --- |
| Confirmed open by severity/owner/age | Backlog of real bugs |
| Confirmed fixed and verified | Bugs fixed with evidence |
| Accepted risk active / expiring / expired | Retained risks |
| FP by rule, with review reason | Detection noise and rule quality |
| Unverified queue age | Alerts lacking sufficient evidence |
| Scan failed / coverage incomplete | Unevaluated areas |
| Suppressions by rule/scope/owner | Control debt and broad-ignore risk |
| Reopened findings | Fix/triage quality and drift |
| Valid security-case coverage | What was actually tested, not just request counts |

### 13.4. FP Rate and Triage Cost (Example)

Suppose 120 alerts were fully reviewed in a month:

| Reviewed status | Hypothetical count |
| --- | ---: |
| Confirmed TP | 45 |
| FP | 60 |
| Needs investigation | 15 |
| **Total** | **120** |

You can report `60/105 ≈ 57.1%` FP **among the 105 alerts with a TP/FP conclusion**, without calling that the precision of all scans or all 120 alerts. The `15` unclear cases must be reported separately.

Beyond ratios, examine:

- Which rules generate the most FPs and consume the most analyst hours?
- Are any domains/roles/components consistently missed by scanners?
- Are high-severity findings verified faster?
- How many accepted risks are nearing expiry or have lost controls?
- What percentage of confirmed issues are **closed after retesting**?

Do not game KPIs by suppressing detection volume or bulk-marking "FP" to make dashboards look better.

### 13.5. Gate When a Risk Acceptance Expires

For a finding with `risk_disposition=ACCEPT`:

1. Verify acceptance **binds to the exact artifact/deployment**.
2. Verify approver, approval authority, expiry, and non-revoked status.
3. Verify compensating controls remain effective per evidence.
4. On expiration, trigger **reassessment/renewal** per policy; do not auto-extend.
5. If unrenewed and the finding persists, apply remediation/release gates as an unexempted issue.

Changes in exposure, exploit intelligence, vulnerability severity, or controls can also **trigger review ahead of expiration**.

### 13.6. Fix Verification in the Same CI/CD Flow

Suppose a PR fixes SQL injection using parameter binding:

~~~text
Before:
  SAST finding = CONFIRMED
  version = commit-A

PR:
  unsafe SQL concat replaced with bound query parameters
  positive fixture proves intended query still works
  negative fixture proves input cannot alter SQL structure

After build/deploy:
  SAST rule no longer flags the vulnerable path
  integration/DAST tests on authorized fixtures pass
  app artifact/version and deployment are linked
  finding status = FIXED_VERIFIED at commit-B
~~~

If the rule goes silent yet regression tests did not run or a different build was deployed, **evidence is insufficient** to call the runtime vulnerability fixed. Conversely, an outdated heuristic rule continuing to fire FP does not invalidate a proven fix; separate **rule quality** from **security fix evidence**.

## 14. Integrated Case Study: Same System, Four Different Conclusions

### 14.1. Simulated Context

The `invoice-service` development team maintains a Java/Spring backend; CI runs Semgrep and CodeQL, and staging is tested with ZAP. Test accounts `user-A` and `user-B` own separate fixture invoices. The app runs behind a gateway; one legacy API is open only to internal workloads. During an assessment, the team receives four alerts:

| ID | Source | Initial signal |
| --- | --- | --- |
| **F-101** | Semgrep | Repository `findById` takes request ID, suspected BOLA |
| **F-102** | CodeQL | User input flows to JDBC query, suspected SQL injection |
| **F-103** | ZAP | `GET /api/invoices/INV-A101` returned HTTP 200 with session B |
| **F-104** | SCA | Legacy library has a CVE with no available patch |

### 14.2. F-101 — Verified False Positive

The reviewer inspects the call path and verifies the service calls `accessPolicy.canRead(auth, invoice)` immediately after lookup, before serialization; the policy enforces tenant, owner, and confirmed sharing checks. Tests A->A succeed, B->A leaks no data. No other path from the flagged call bypasses the guard.

**Conclusion:**

~~~yaml
finding: F-101
technical_verdict: "FALSE_POSITIVE_OF_HEURISTIC"
evidence: "code guard review + A/B integration tests"
disposition: "REFINE_RULE_OR_NARROW_SUPPRESSION"
reopen_trigger: "guard/policy/repository changes"
~~~

Do not mark all other `findById` calls in the service as FP just because this path is safe.

### 14.3. F-102 — Confirmed Requiring Fix

CodeQL flags a path from client-supplied `email` to an SQL string built via concatenation. The developer verifies the exact `JdbcTemplate.queryForList(sql)` overload does not bind `email` as a parameter. The API is in the staging build and reachable via valid flows.

**Conclusion:**

~~~yaml
finding: F-102
technical_verdict: "CONFIRMED_SQL_INJECTION_WEAKNESS"
evidence: "source-sink path and executed query construction"
disposition: "REMEDIATE"
remediation: "parameterized SQL + regression"
retest: "required on matching build and fixture"
~~~

**There is no need** to send destructive SQL payloads into an environment with real data. A regression test can check query parameter binding and business logic on synthetic data.

### 14.4. F-103 — Incomplete Scan Conditions, Not FP

ZAP logged HTTP 200, yet the body was an HTML login page because session B had expired. All of B's requests redirected; there is no evidence the service processed `INV-A101` under identity B.

**Conclusion:**

~~~yaml
finding: F-103
technical_verdict: "NOT_EVALUATED"
scan_state: "AUTH_SETUP_FAILED"
reason: "response 200 was login HTML, not invoice JSON"
next_action: "restore authorized session and baseline"
disposition: "INVESTIGATE_AFTER_SETUP_FIX"
~~~

Insufficient evidence to assign TP **or** FP for BOLA. Do not treat HTTP 200 here as success.

### 14.5. F-104 — Real Bug Eligible for Temporary Acceptance

SCA confirms the dependency/version matches the advisory in the exact artifact. The team verifies the library loads in an internal environment with no patch available. The risk owner may consider **mitigation + time-bounded risk acceptance**, if policy permits and evidence shows active controls.

**Two-stage conclusion:**

~~~yaml
finding: F-104
technical_verdict: "CONFIRMED_COMPONENT_VULNERABILITY"
initial_disposition: "REMEDIATE_OR_MITIGATE"
risk_disposition_after_approval: "RISK_ACCEPTED_IF_APPROVED"
requirements:
  - "record risk owner and approval"
  - "validate network/permission mitigation"
  - "set expiry and patch-available review trigger"
  - "keep finding visible until fixed/retired"
~~~

If approval **has not been granted**, do not prematurely enter `RISK_ACCEPTED`. Once a patch releases, trigger review per policy; never assume an exception stays valid indefinitely.

### 14.6. Summary of the Same Scan Run

| Finding | Technically | Operationally | Remove from backlog report? |
| --- | --- | --- | --- |
| F-101 | FP on reviewed path | Refine rule / narrow suppress | May close as FP with evidence |
| F-102 | Confirmed TP | Fix + retest | Not until fixed verified |
| F-103 | Unverified due to broken setup | Fix session/DAST coverage | No, record not evaluated |
| F-104 | Confirmed component issue | Remediate or valid risk acceptance | Do not delete risk; move to accepted ledger if approved |

Closing all four as `FALSE_POSITIVE` simply to turn the build "green" would **hide real flaws F-102, F-104, and testing gap F-103**.

## 15. Practical Exercises on Classification and Prioritization

Each scenario below is **hypothetical**. Identify the **technical verdict**, **workflow state**, **risk disposition**, and **required evidence**. Suggested answers illustrate the reasoning, not a ruling for any real system.

### Exercise A — Rule Flags `findById`, Yet Guard Exists

Semgrep finds `repository.findById(id)`. Before returning the DTO, the service enforces an object-level policy tested with A/B fixtures covering owner, tenant, and sharing permissions.

**Suggested answer:** likely **heuristic FP**, if the policy truly covers the flagged path with no bypass branch. Record guard evidence, source commit, test IDs; narrow-suppress or improve the rule. Do not assume the whole service is safe.

### Exercise B — Rule Misses New Wrapper

A custom helper `loadByExternalId()` fetches an object without authorization checks. Fixtures prove user B can read A's document, yet the Semgrep rule looks only for `findById` and misses it.

**Suggested answer:** **confirmed BOLA bug** and **rule false negative within the defined detection goal**. Add a positive fixture, expand pattern/model and regression tests; do not call it FP.

### Exercise C — Real Bug Mitigated by WAF

CodeQL and reviewers confirm SQL concatenation; staging WAF blocks some inputs. The team wants to mark "FP because WAF blocks it".

**Suggested answer:** no. **TP + mitigation** if WAF effectiveness is proven, with residual risk reviewed by the owner. Fix code or follow risk acceptance per process; do not treat WAF as proof the flaw doesn't exist.

### Exercise D — Cannot Reproduce XSS with One Marker

ZAP flags suspected XSS. An analyst tests one benign marker, sees no execution, yet has not analyzed HTML/JS context or DOM paths.

**Suggested answer:** **needs investigation**, insufficient to mark FP. Inspect source/sink, context encoding, in-scope browser behavior, and appropriate safe evidence; do not craft dangerous payloads or expand scope without permission.

### Exercise E — 403 Due to WAF

ZAP probes A's fixture object with session B. HTTP 403 returns, yet gateway logs confirm the WAF blocked it before the application handler.

**Suggested answer:** **TEST_BLOCKED_BY_WAF / object authz NOT_EVALUATED**. Cannot conclude the app properly enforces BOLA protection. Coordinate with the owner to use integration tests or authorized test paths; do not bypass production WAF.

### Exercise F — CVE in Image Patched via Distro Backport

An image scanner flags a CVE by comparing upstream versions. The distro vendor documents a **backported fix** in the deployed package release, with official evidence matching the digest.

**Suggested answer:** potentially **FP of vulnerability mapping** or `NOT_AFFECTED` per tracking system, if backport/advisory evidence confirms the package is no longer affected. Record scanner DB/version and distro fix evidence; do not assume every CVE on the package is FP.

### Exercise G — Vulnerability Without a Patch

SCA confirms a package has a real vulnerability and the vendor has no fixed version yet. The lead developer wants to close as FP "so the pipeline passes".

**Suggested answer:** **confirmed issue**, eligible for **mitigation/authorized risk acceptance** or a bounded waiver if permitted. Lack of a patch does not negate the flaw condition. Set a trigger for when the vendor publishes a fix.

### Exercise H — Unbounded Risk Acceptance

A project manager marks a real risk "Accepted forever" with no owner approval, no compensating controls, and no review schedule.

**Suggested answer:** **not a valid risk acceptance** under this lesson's governance model. Return to approval/investigation pending, obtain risk owner, scope, rationale, controls, and expiry per policy. Do not auto-close.

### Exercise I — Bug Fixed in Code, Not Yet Deployed

A PR fixes SQL injection and unit tests pass, yet production still runs the pre-fix image digest.

**Suggested answer:** `FIXED_IN_CODE_PENDING_DEPLOYMENT` on the new branch/commit; the flaw may remain **open in production**. Verify rollout digest, retest on the deployment, and update the ticket with environment-specific evidence.

### Exercise J — CodeQL Scan Missing a Module

CodeQL yields 0 alerts on the repo, yet build logs show the `payments` module was never extracted.

**Suggested answer:** **SAST_COVERAGE_INCOMPLETE**; do not treat the payments module as true negative. Fix database creation/build setup, rerun, and log the gap; do not add FP suppressions.

### Exercise K — Low Severity Yet Confirmed

ZAP confirms an HTML page lacks a policy-required header; severity is rated low after review.

**Suggested answer:** **confirmed low severity** (per policy). The flaw is real even if priority is low. Until fixed, assign an owner and matching SLA/exception; do not mark FP due to low severity.

### Exercise L — Expired Risk Acceptance, Service Now Public

A BOLA bug in an internal-only system had 30-day risk owner approval. The endpoint is now public and the expiration date has passed.

**Suggested answer:** the old exception is **no longer valid** (both expired and exposure changed). Immediately re-evaluate severity/likelihood and assign remediation/mitigation per policy; do not auto-renew or keep accepted status.

### Exercise M — Token in Logs Flagged as Secret Leak

A secret scanner flags a token-like string in a test fixture that was replaced with an invalid value unused at runtime. Reviewers verify origin, validity, build scope, and no real credential exposure.

**Suggested answer:** can be FP for **real secret exposure**, if evidence shows it is strictly a synthetic fixture. Do not paste sensitive strings into tickets. If the token was ever valid in git history even though now revoked, still handle **historical exposure**; do not dismiss merely because it is now revoked.

### Exercise N — FP Count Rises After Expanding Coverage

During scan expansion, alerts rise from 30 to 150, with 70 reviewed as FP. Management concludes the program worsened solely because FPs rose.

**Suggested answer:** examine **scope, rule versions, module coverage, review sampling, and per-rule precision**. Scanning more modules uncovers both real bugs and noise; do not judge by raw FP count or turn off scanning. Prioritize tuning high-FP rules while preserving coverage.

### Exercise O — One Finding Duplicated Across Routes

A service method lacking an object policy is called by three endpoints. The scanner produces three alerts. The team wants to close two as `DUPLICATE`.

**Suggested answer:** may group under **the same root cause** once verified. Yet keep the list of affected routes, severities, and regression tests for every path. Do not consider another route fixed merely because one handler was patched.

## 16. Pre-Closure Checklist for Alerts

### 16.1. Asset, Provenance, and Scope

- [ ] Record detector, rule/query/plugin, version, and scan timestamp.
- [ ] Identify **exact asset, commit, build, image digest, and environment**.
- [ ] Distinguish code/config files from **runtime-effective state**.
- [ ] Assign asset owner, triage owner, and security reviewer as needed.
- [ ] Read scope/ROE; never test out of scope or against real user data.
- [ ] Ensure scanner results **actually completed**, without hiding parser/extractor/auth errors.

### 16.2. Classifying TP/FP/FN/Unknown

- [ ] Write a concrete security hypothesis, expected, and observed conditions.
- [ ] Distinguish **alert/pattern** from **proven vulnerability/policy violation**.
- [ ] For SAST, check source–sink, guards, framework helpers, and rule models.
- [ ] For DAST, verify session, role, object fixture, response body, and response origin.
- [ ] For BOLA, establish positive/negative baselines and owner-confirmed expected permissions.
- [ ] For XSS/injection, inspect output context, sanitization/binding, and scoped side effects.
- [ ] For image/CVE, check package version, advisory, digest, distro fixes, and usage context.
- [ ] For IaC, check effective/rendered state and trust boundaries.
- [ ] If data is insufficient, choose **NEEDS_INVESTIGATION**; never force FP.
- [ ] If scanner missed an in-scope bug, log **FN and regression fixture**.
- [ ] If scanner lacked capability to test, log **COVERAGE_GAP/SCAN_FAILED** separately.

### 16.3. Before Confirming False Positive

- [ ] Specific technical reason proves the alert condition does not exist.
- [ ] FP evidence applies to the **exact call path, rule, and revision** reported.
- [ ] Verified guards/sanitizers actually run on every relevant in-scope branch.
- [ ] Never use "not reproduced", "low severity", "internal", or "WAF present" as the sole reason.
- [ ] Reviewer and decision trail recorded.
- [ ] Suppressions, if any, are narrowly scoped with re-review triggers.
- [ ] Does not silence unverified similar alerts on other paths.

### 16.4. Before Confirming a True Finding

- [ ] Reliable evidence exists in code, configuration, behavior, or integration tests.
- [ ] Document exact verified scope without exaggerating user/tenant/route counts.
- [ ] Severity/impact and confidence assessed **separately from technical verdict**.
- [ ] Analyzed exposure, privileges, business impact, and compensating control quality.
- [ ] Remediation owner and retest plan assigned.
- [ ] Recorded untested paths and potential side effects.
- [ ] Report/evidence redacted and stored with proper access control.

### 16.5. Before Accepting Risk

- [ ] Underlying finding stays **confirmed**, not rewritten as FP.
- [ ] Truly approved by an **authorized risk owner**.
- [ ] Includes scope by asset/environment/version and business rationale.
- [ ] Includes residual risk assessment and explicit assumptions.
- [ ] Includes concrete **compensating controls**, verified effective where required.
- [ ] Includes start date, expiry/review date, and re-review triggers.
- [ ] Includes remediation plan/owner or policy-compliant disposition.
- [ ] Exception linked to finding with an audit trail.
- [ ] On expiry/exposure change, pipeline/governance does not auto-extend.
- [ ] No blanket allowlist accepting all findings for a rule.

### 16.6. Before Closing as Fixed

- [ ] Fix genuinely removes root cause in the right code/config location.
- [ ] Positive tests preserve valid business workflows.
- [ ] Negative tests prove policy-violating behavior is gone.
- [ ] Rescanned/retested on the **exact fixed artifact/deployment**.
- [ ] Verified rules weren't simply disabled or hidden on dashboards.
- [ ] Evidence, source revision, owner, and test date recorded.
- [ ] If undeployed, record `FIXED_IN_CODE_PENDING_DEPLOYMENT` instead of runtime fixed.
- [ ] Linked affected routes, duplicate findings, and regression tests.

### 16.7. CI/CD Reporting Quality

- [ ] Report **confirmed open, verified fixed, accepted risk, FP, and unknown** counts separately.
- [ ] Report **scan failed, coverage incomplete, and exclusions/suppressions** separately from findings.
- [ ] Never treat "0 alerts" or "green pipeline" as proof the entire app is safe.
- [ ] Precision/recall metrics computed only on ground-truth labeled sets with stated limits.
- [ ] Assigned ownership to review expiring accepted risks or altered controls.
- [ ] Checks executed with authorized test accounts/data and proper cleanup.

## 17. Further Reading and Application

The public resources below provide terminology, testing methods, or risk management workflows. When applying them in real projects, always verify **document versions, product specifics, internal policies, and applicable regulations**:

1. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — behavioral verification scenarios and DAST limits.
2. [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — control requirements serving as security invariants during testing.
3. [OWASP Risk Rating Methodology](https://owasp.org/www-community/OWASP_Risk_Rating_Methodology) — analyzing likelihood and impact without conflating risk rating with TP/FP verdicts.
4. [FIRST CVSS](https://www.first.org/cvss/) — interpreting severity/vectors and limitations in prioritization.
5. [NIST SP 800-30 — Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final) — contextual risk assessment methodology.
6. [NIST SP 800-53 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — examples of control frameworks and risk governance.
7. [CISA Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) — supplemental signal on known exploited CVEs, when relevant.
8. [FIRST EPSS](https://www.first.org/epss/) — estimated exploitation probability aiding prioritization, not replacing vulnerability proof.
9. [Semgrep documentation](https://semgrep.dev/docs/) — rule writing, rule testing, finding triage, and analysis capabilities.
10. [CodeQL documentation](https://codeql.github.com/docs/) — code databases, queries, source–sink/data-flow, and query tests.
11. [ZAP documentation](https://www.zaproxy.org/docs/) — passive/active scanning, authentication, alerts, and reporting.

These links are **further reading**, not evidence that any finding in this lesson was executed or approved. Specifically, KEV/EPSS entries can change over time; if used for prioritization, record the **lookup date and specific advisory/CVE**. Likewise, risk acceptance durations must come from **organizational policy**, not illustrative examples.

## Key Takeaways

**False positive, confirmed finding, and risk acceptance are three distinct concepts.** **False positive** requires proof that the alert condition does not exist in the evaluated scope; **confirmed/true positive** requires proof that the flaw condition actually exists, though not necessarily deep exploitation; **risk acceptance** is an authorized decision to retain a **real** risk with scope, controls, owner, expiry, and re-evaluation mechanisms. **Not reproducible, WAF blocked, no patch available, low severity, undeployed code, or scan not run** are not automatic reasons for marking FP. In **DEVSECOPS_SAST_DAST**, read Semgrep/CodeQL by source–sink, guards, and extraction scope; read ZAP by session, fixture, response, and response origin. When integrating into **CI/CD**, separate **technical verdict, severity, priority, risk disposition, scan quality, and coverage**, preserve history, and close as "fixed" only after verifying on the exact artifact. A trustworthy dashboard is one that **clearly states what is verified, what is accepted, what is false, and what is unknown**, rather than the dashboard with the fewest alerts.
