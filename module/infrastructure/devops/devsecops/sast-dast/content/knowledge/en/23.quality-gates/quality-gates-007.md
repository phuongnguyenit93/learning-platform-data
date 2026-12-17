# Designing Time-Bound Exceptions with Expiry and Approval

## 1. Why are exceptions needed without turning the quality gate into theater?

A development team is about to ship a new release. **Semgrep** flags string concatenation in an SQL query inside a legacy import module. **CodeQL** warns of an untrusted data flow reaching a sensitive sink. Meanwhile, **OWASP ZAP** receives numerous `401` responses because the test session expired; simultaneously, a header alert is verified to involve only an optional UI theme cookie.

The team lead wants to merge to meet the deadline and adds to the pipeline:

```yaml
# EXAMPLE NOT TO APPLY:
security_scan:
  allow_failure: true
  ignore_all_high: true
```

This turns a situation requiring **responsible risk management** into **complete loss of quality gate function**. It allows new alerts to slip through, hides DAST authentication failures, distorts KPIs, and leaves nobody accountable for fixing issues after release.

A better mechanism is a **time-bound exception**: permitting bypass of **only one explicitly identified quality condition**, with exact scope, rationale, evidence, accountable owner, independent approver, and concrete expiration timestamp. Upon expiration, missing evidence, or changed conditions, the quality gate must re-evaluate.

This lesson belongs to the **Quality Gates** chapter of the **DEVSECOPS_SAST_DAST** module. The module aims to distinguish **SAST** (Semgrep, CodeQL) from **DAST** (OWASP ZAP), understand and verify findings, distinguish false alerts, and integrate checks into CI/CD. Here, the goal is to design a **transparent, short-lived, machine-verifiable, human-decided exception workflow**, not to teach how to disable security to pass a gate.

### Learning outcomes

After this lesson, learners can:

1. Distinguish **false positive**, **risk acceptance**, **temporary waiver**, **triage pending**, **scan error**, and **coverage gap**.
2. Design exceptions bounded by **finding, rule, component, asset, environment, version, and risk scenario**.
3. Define owner, reviewer, risk approver, deadline, and independent evidence.
4. Set expiration policies using UTC timestamps, change triggers, and risk tiers; avoid permanent exceptions.
5. Describe compensating controls and root-cause remediation plans with regression tests.
6. Handle SAST/DAST exceptions separately from scanner authentication loss or inability to scan.
7. Integrate policy into CI/CD following **fail-closed** principles, with auditing, pre-expiry alerts, and controlled renewals.
8. Evaluate an exception record and decide whether to **approve, reject, request evidence, or block release**.

## 2. What is a quality gate and where do exceptions apply?

A **quality gate** is a checkpoint in the software change process; it uses evidence to **permit, pause, or block** actions like merging or deploying. In application security, inputs may include:

- Semgrep/CodeQL findings by source/version/ruleset.
- ZAP passive/active scanning results on the exact running build.
- API contract tests, authentication, and user/tenant/object authorization.
- Scanner execution status, skipped files/operations, and coverage metrics.
- Policies on severity, exploitability, exposure, and remediation requirements.
- Status of approved, unexpired exceptions.

A quality gate should separate **two types of conditions**:

| Type | Example | Meaning |
|---|---|---|
| **Finding gate** | No verified security issue in mandatory blocking tiers. | Decides on detected risks. |
| **Evidence/health gate** | Scanner ran successfully, right scope/auth, and required test coverage met. | Decides whether **sufficient evidence exists to evaluate**. |

If ZAP returns bursts of `401` due to a lost token, the finding gate may see zero High alerts, yet the **health gate must FAIL/INCOMPLETE**. Never use an exception for one specific finding to bypass operational failure of the entire scan.

### 2.1. A quality gate does not mean "zero risk"

PASS means **declared conditions** were satisfied within the pipeline's scope and evidence; it does not prove the software has **0 vulnerabilities**. An approved exception can allow a release carrying **known residual risk accepted conditionally**. Reports must reflect that rather than relabeling the finding as "fixed" or "false positive."

### 2.2. Suggested statuses

```text
PASS_NO_EXCEPTION
PASS_WITH_APPROVED_EXCEPTION
BLOCK_VERIFIED_ISSUE
BLOCK_EXPIRED_EXCEPTION
BLOCK_INVALID_EXCEPTION
BLOCK_UNAPPROVED_EXCEPTION
BLOCK_SCAN_ERROR
BLOCK_REQUIRED_COVERAGE_MISSING
REVIEW_REQUIRED
```

These are **suggested internal labels**, not default enums of GitHub Actions, GitLab, Semgrep, CodeQL, or ZAP.

## 3. Easily confused concepts

| Concept | Definition | Proper handling |
|---|---|---|
| **False positive (FP)** | Rule/scanner concluded wrongly given specific evidence and policy. | Record triage result; narrow/suppress exact rule/instance if appropriate. |
| **True/verified finding** | Security or configuration flaw backed by appropriate evidence. | Fix; if immediate fix is impossible, consider temporary risk acceptance. |
| **Temporary exception / waiver** | Allows a specific gate violation to persist **until an approved deadline or condition**. | Requires scope, TTL, owner, approver, mitigation, audit, and recheck. |
| **Risk acceptance** | Authorized authority accepts residual risk under policy. | Record real risk; **never** delete finding or mark FP. |
| **Triage pending** | Signal exists without enough evidence to confirm or refute. | Investigate within deadline; do not treat as accepted risk. |
| **Scan error** | Scanner/parser/network/proxy/credential fault renders run invalid. | Fix execution environment or rerun; never report security PASS. |
| **Not covered** | Required operation/role/code path/rule was not checked. | Disclose gap and alternative test plan per policy. |
| **Baseline debt** | Pre-existing findings recorded at an agreed snapshot. | Track and burn down; never implicitly permit new findings. |
| **Permanent configuration policy** | Long-term approved product rule (e.g., theme cookie needs JavaScript). | Manage as policy/false-positive model; do not abuse short-term waivers. |

### 3.1. Illustrative distinctions

- **Semgrep flags missing HttpOnly on `theme` cookie**, and policy permits JS to edit theme: likely FP, needing cookie-purpose evidence.
- **CodeQL finds SQL concatenation in production code**, unfixable before release: real risk needing remediation; if exempted, use **time-bound risk acceptance**, never FP.
- **ZAP cannot log into Account A**, failing to test BOLA: this is **AUTH_NOT_READY/NOT_COVERED**, not a verified finding and cannot become "security green" by suppressing alerts.
- **An operation cannot be active-scanned due to side effects**: requires designed tests or a dedicated coverage exception, never relabeled "tested safe."

## 4. Invariant principles of temporary exceptions

A trustworthy exception system must uphold:

1. **Specificity:** Applies only to the stated rule/finding or coverage obligation.
2. **Ownership:** An assigned owner responsible for remediation/re-evaluation.
3. **Independent approval:** Requesters cannot self-approve under the same identity/authority.
4. **Time bounds:** Exact expiry—no "until further notice."
5. **Rationale and evidence:** Describes impact, reachability, prerequisites, and current conditions.
6. **Compensating controls:** For significant risks, mitigations must be enforced and tested.
7. **Remediation plan:** Ticket, milestone, regression acceptance criteria, and assignee.
8. **Traceability:** Requests, edits, approvals, revocations, expiries, and gate decisions are audited.
9. **Non-denial of risk:** The finding stays visible in reports with exception status rather than disappearing.
10. **Re-evaluation on change:** Changes to builds, routes, assets, roles, deployments, or severity can invalidate the exception.

### 4.1. Fail-closed design

If the exception registry errors, fails schema validation, cannot verify approval, expires, or cannot safely match a finding, **do not bypass the gate automatically**. Policy must specify registry outage handling (block or route to controlled manual break-glass), never defaulting all scanner findings to ignored.

## 5. Defining exception scope: as narrow as possible

An exception should never mean "ignore all Highs in the Orders module." Scope must be explicit:

| Field | Example | Why important? |
|---|---|---|
| Tool/rule family | Semgrep rule `java.lang.security.audit.sql-injection` | Prevents applying one rule's waiver to all flaw types. |
| Finding ID/fingerprint | `fpr:orders-query-17` | Prevents ignoring new instances. |
| Repository/project | `org/orders-api` | Prevents leaking into other services. |
| Component/path | `src/main/java/.../LegacyImport.java` | Restricts covered code region. |
| Environment | `staging` or `production` evaluated separately | Never let staging mitigations cover production automatically. |
| Affected build/version | `orders-demo-17`, grounded commit/digest | Avoids retaining waivers across unreviewed code changes. |
| Entrypoint/operation | `POST /api/v1/imports` | Separates admin, internal, and public routes. |
| Identity/role | Partner-test, non-admin, tenant fixture | Do not extrapolate Admin privileges to normal users. |
| Data/asset | Test dataset or affected data class | Needed to evaluate harm level. |
| Control conditions | WAF rule ID, feature flag off, egress policy | If controls change, the exception must be re-evaluated. |

**Not every field should be a brittle match requirement.** A commit SHA changing from a README edit need not invalidate a finding, whereas **altering the affected function or call path** must force re-evaluation. Model links between **stable fingerprints** and **current deployment evidence**.

### 5.1. Avoid overly broad wildcards

```yaml
# DO NOT DO THIS:
exceptions:
  - rule: "*"
    path: "**/*"
    severity: ">= high"
    expires: never
    reason: "Release deadline"
```

This effectively turns off the quality gate. Urgent releases need **independent break-glass**, very short TTLs, proper approvals, and mandatory post-checks—never permanent wildcards.

## 6. Choosing fingerprints without widening exceptions

Scanners generate identifiers from rule IDs, paths, line numbers, or other attributes. **Line numbers** shift when lines are added; paths move during refactors; a single rule can emit hundreds of instances.

### 6.1. Two opposite pitfalls

- **Too brittle:** Storing `file.java:112` invalidates an active exception when adding an unrelated line above it, even though the old issue remains unchanged.
- **Too broad:** Storing only `rule: sql-injection` lets every brand-new SQLi bypass the gate.

Safe approach:

1. Use **engine-provided finding IDs/fingerprints** when semantically meaningful and suitably stable.
2. Bind **repository, component, rule, sink/operation, and owner**.
3. Use source snippets/traces or semantic identity as **supporting evidence**, keeping raw secrets out of fingerprints.
4. When rule versions/taint models change, verify the exception still matches the original problem.
5. For merged findings, confirm no **new instance** accidentally falls inside scope.
6. If matching is ambiguous, route to **REVIEW_REQUIRED** instead of auto-applying the exception.

### 6.2. Example of two findings on the same rule

```text
SAST F-101: SQLi / LegacyImport.search / src/.../LegacyImport.java
SAST F-102: SQLi / NewOrders.search / src/.../OrdersController.java

Exception E-17: applies only to F-101 per fingerprint, component,
                entrypoint, and approved mitigation.

F-102: still BLOCKS; does not inherit E-17.
```

This prevents **exception creep**: an old waiver never becomes a license for similar flaws in new code.

## 7. Quantifying risk before approval

**Scanner severity** must never be the sole input. At minimum assess:

- **Exposure:** Public Internet, partner/VPN, internal worker, or offline artifact?
- **Reachability:** Can an actor reach the handler/sink in the deployed build?
- **Prerequisites:** Requires login, role, object, state, file, user interaction, or specific timing?
- **Impact:** Confidentiality, integrity, availability, blast radius.
- **Exploit evidence:** Observed policy-violating behavior in lab, advisory, or SAST signal?
- **Control effectiveness:** Are WAF/egress/authz/feature flags proven in the exact environment?
- **Uncertainty:** What remains unknown; could severe risk exist despite lacking tests?
- **Fix complexity/time:** Root cause, remediation timeline, rollback safety, and regression testing.
- **Business context:** Which release, customer data, and legal/policy mandates apply?
- **Risk owner:** Who holds authority to accept residual risk on that asset?

### 7.1. Distinguishing "unexploited in test" from "not applicable"

If ZAP was blocked by a WAF before reaching the backend, that proves **the WAF blocked one request**, not that the SQL sink is safe. If CodeQL shows vulnerable code in the production build while the scanner lacked valid tokens, retain uncertainty and test/fix plans. An exception may be considered with verified mitigations, but **evidence bounds must be stated**.

### 7.2. Do not fabricate CVSS/EPSS

If using CVSS or EPSS, state **version, source, date, and applicability scope**. A CVE score alone does not prove deployment reachability or dictate approval. When facts are missing, record **UNKNOWN/NEEDS_REVIEW** rather than inventing numbers to fill forms.

## 8. Role assignment and preventing self-approval

A minimum workflow can segregate duties as follows:

| Role | Responsibility | Should not do alone |
|---|---|---|
| **Requester** | Describe finding, release impact, mitigation, fix plan. | Self-approve their own exception. |
| **Technical owner** | Confirm code path, environment, fix ETA, and regressions. | Unilaterally accept risk beyond authority. |
| **Security reviewer** | Verify evidence, severity, coverage, mitigations, and scope. | Approve on behalf of risk owner if policy forbids. |
| **Risk/business owner** | Accept residual risk and release conditions per delegation tier. | Sign off purely on "scanner false positive" without evidence. |
| **CI/platform owner** | Configure policy engine, permissions, auditing, and expiry enforcement. | Delete audit logs or permit off-process overrides. |
| **Independent approver (if needed)** | Four-eyes control for sensitive/emergency exceptions. | Sign changes lacking separation of duties. |

### 8.1. Approval tiers by impact

An **illustrative** policy, not mandatory thresholds:

| Situation | Suggested minimum approvers | Decision |
|---|---|---|
| Clear evidenced FP, zero security impact | Technical reviewer/security team per rules. | Tune rule/triage; no need to borrow a risk waiver if policy is clear. |
| Medium risk with mitigation, fix in sprint | Security reviewer and owner per delegated tier. | May approve short TTL. |
| High impact, public exposure, or sensitive data | Security lead and duly authorized risk owner. | Consider blocking, strong mitigations, and escalation. |
| Verified critical actively exploited or urgent threat | Senior incident/risk governance process. | Normally no routine exceptions; prioritize exposure reduction/rollback. |
| Scanner/coverage failed to run | Pipeline/security assurance owner. | Fix job or approve alternative test workflow; never turn "no evidence" into "safe." |

**Approval in a YAML field is not a trusted signature.** Approver identity must be verified via PR review platform/workflow approvals/risk registry or an organization-trusted identity system.

## 9. Lifecycle of an exception

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> UnderReview: Complete record
    Requested --> Rejected: Ineligible
    UnderReview --> Approved: Risk owner + reviewer approve
    UnderReview --> Rejected: Risk unacceptable
    Approved --> Active: Policy/engine verifies
    Active --> Expired: Deadline reached
    Active --> Revoked: Controls invalidated
    Active --> Resolved: Fix deployed + regression PASS
    Active --> ReReview: Scope/impact/owner changed
    ReReview --> Approved: Re-approved
    ReReview --> Revoked: Renewal denied
    Expired --> Requested: Submit new request
    Resolved --> [*]
    Rejected --> [*]
    Revoked --> [*]
```

### 9.1. States and transitions

- **REQUESTED:** New record; not yet allowed to bypass the gate.
- **UNDER_REVIEW:** Sufficient details provided, awaiting final approval.
- **APPROVED:** Valid approval decision stored in a trusted system; may await effective timestamp.
- **ACTIVE:** Within scope, within effective window, and current conditions still hold.
- **EXPIRED:** Past `expires_at`; gate must process the finding under baseline policy.
- **REVOKED:** Cancelled early when conditions change or new risk emerges.
- **RESOLVED:** Fixed and regression-tested; exception must close and cease applying.
- **REJECTED:** Request denied; creates no bypass.

Never use a bare `enabled: true` flag lacking lifecycle and audit.

## 10. Deadlines: absolute, timezone-aware, and policy-bound

An exception lasting "until end of month" creates ambiguity: which timezone, which date, which exact cutoff time?

Use explicit offset timestamps, ideally UTC:

```yaml
requested_at: "2026-12-07T09:00:00Z"
approved_at: "2026-12-07T11:00:00Z"
effective_at: "2026-12-07T11:00:00Z"
expires_at: "2026-12-14T11:00:00Z"
```

These dates are **exercise data**. For example, if policy defines the active interval `[effective_at, expires_at)`, the exception **ceases to be valid at exactly 11:00 UTC on December 14, 2026**.

### 10.1. Three deadlines to distinguish

| Milestone | Purpose |
|---|---|
| **expires_at** | When the exception loses gate bypass authority. |
| **remediation_due_at** | When the owner must deploy the fix. |
| **review_at** | Checkpoint reviewing progress/mitigations before expiry. |

An exception may expire **before** the remediation due date if policy demands periodic re-evaluation; never use a remediation due date to extend an exception silently.

### 10.2. Technical rules for expiry

1. Parser accepts ISO 8601 with timezone offsets; normalize to UTC.
2. Compare against **trusted CI/service system time**, never timestamps sent by the PR.
3. Define clear boundaries: valid only while `now < expires_at`.
4. Enforce **max TTL** per risk tier and asset; block someone submitting a 10-year waiver if policy caps at 7 days.
5. Send pre-expiry reminders, but reminders never auto-renew.
6. If registry/trusted clock is unavailable, fail closed or require manual escalation; never extend dates by silently editing YAML.
7. Even before expiry, changes in exposure/role/build/mitigation can **revoke** validity.
8. Once a fix is verified, close the exception early without waiting for the deadline.

## 11. Renewals must never become permanent exceptions

An exception surviving repeated consecutive renewals signals unaddressed debt. Policy should require:

- Renewals are **new requests** linked to the prior exception, never just editing `expires_at`.
- Owner explains why it remains unfixed, real progress, impact changes, and updated mitigations.
- Approvers re-inspect source, build, asset, operation, and fresh evidence.
- Each renewal round has **time and count caps** per risk policy.
- Severe or repeatedly renewed flaws escalate to higher leadership.
- Concrete fix milestones and regression criteria are defined, not merely "next sprint."
- Reporting surfaces renewal counts, cumulative accepted-risk days, and owners.

### 11.1. Anti-pattern example

```text
E-014 v1: approved 7 days.
E-014 v2: edited expires_at +30 days, no review.
E-014 v3: changed dates again while keeping old reviewer text.
E-014 v4: broadened rule from 1 file to entire repository.

=> The exception has become an uncontrolled bypass.
```

Properly, every scope or TTL edit triggers a **fresh review**, audited and bounded by policy caps.

## 12. Compensating controls need evidence, not mere claims

An exception for a real finding usually requires reducing exposure/impact until the root cause is fixed. Simply saying "we have a WAF" is not enough.

| Finding | Temporary mitigation to consider | How to verify |
|---|---|---|
| SQL sink in API | Restrict route/role temporarily, WAF rule, read-only DB role where feasible. | Gateway/WAF events, DB permissions, route inventory, and tests. |
| BOLA on private data | Disable affected action or enforce policy check in trusted layer. | Positive A→A and negative B→A on fixtures, backend trace. |
| SSRF in worker | Egress allowlist, temporarily disable preview, or isolate worker. | Egress test to team-owned collector, configs, and logs. |
| Session cookie missing flag | Fix cookie issuance at proxy/BFF; shorten session TTL if needed. | `Set-Cookie` at public origin plus login/logout tests. |
| Parser dependency with CVE | Disable affected input types, upgrade/sandbox. | Build inspection, feature flags, parser invocation, harmless fixtures. |
| DAST untested mutations | Dedicated sandbox/fixtures and targeted tests instead of broad active scan. | Case IDs, readback state, cleanup, and coverage report. |

**Mitigations do not turn a finding into an FP.** A WAF blocking requests at the edge reduces risk, yet does not prove the backend flaw is gone. If the compensating layer changes or another route bypasses it, the exception must be re-evaluated.

### 12.1. Early revocation triggers

Define explicit triggers:

- WAF rule disabled or no longer deployed.
- Endpoint opened publicly or a new API version added.
- Role/tenant access widens beyond approval assumptions.
- Scans confirm higher impact.
- Evidence of real exploitation or data exposure emerges.
- Build alters the data flow, invalidating the prior risk assessment.
- Owner leaves the team with no successor assigned.

Do not wait for `expires_at` when safety preconditions break.

## 13. What fields must an exception record contain?

At minimum:

| Group | Suggested required fields |
|---|---|
| **Identity** | `exception_id`, type, created date, schema/version. |
| **Scope** | Tool/rule/finding fingerprint, repository, component/route, environment, and asset. |
| **Risk** | Reported severity, triaged priority, exposure, impact, evidence, and unknowns. |
| **Decision** | Exception rationale, approval decision, conditions, and policy reference. |
| **Ownership** | Requester, technical owner, risk owner, verified reviewer/approver. |
| **Time** | Requested, effective, expires, review/remediation due dates. |
| **Mitigation** | Compensating controls, effectiveness verification, and rollback plan. |
| **Remediation** | Ticket, fix plan, assignee, regression acceptance criteria. |
| **Audit** | Request/review IDs, decision, and timestamps recorded by trusted systems. |
| **Gate mapping** | Which check rules may be waived; which gates **cannot** be waived. |

Exceptions can link to redacted risk documents rather than copying full payloads/logs. Never store access tokens, session cookies, real PII, or raw requests inside exception manifests.

## 14. YAML manifest example: complete, yet not self-authorizing

```yaml
# LEARNING DATA MODEL, not native syntax for
# Semgrep, CodeQL, ZAP, GitHub Actions, or a specific waiver tool.
schema_version: "1.0"
exception_id: "SEC-EXC-017"
type: "TEMPORARY_RISK_ACCEPTANCE"
status: "APPROVED"
scope:
  repository: "example/orders-api"
  environment: "staging"
  tool: "Semgrep"
  rule_id: "java.lang.security.audit.sql-injection"
  finding_fingerprint: "fpr:legacy-import-query-017"
  component: "src/main/java/example/LegacyImport.java"
  entrypoint: "POST /api/v1/imports"
  asset: "staging import fixtures"
risk:
  reported_severity: "HIGH"
  triaged_priority: "P1"
  summary: "Legacy import builds SQL using untrusted input"
  exposure: "partner-only route, service behind gateway"
  impact: "potential unauthorized reads if path is exploitable"
  verified: ["affected code present in staging build"]
  unknowns: ["reachability of specific sink under all inputs"]
mitigation:
  - control: "Import feature restricted to test partner role"
    evidence: "staging-gateway-policy-review-017"
  - control: "DB identity has minimum table access"
    evidence: "staging-db-role-review-017"
remediation:
  ticket: "SEC-421"
  plan: "Use parameterized query and regression tests"
  due_at: "2026-12-12T12:00:00Z"
  owner: "team-orders"
decision:
  requester: "engineer-example"
  risk_owner: "service-owner-example"
  approval_record_id: "RISK-APPROVAL-017"
  reviewer_record_id: "SEC-REVIEW-017"
  approved_at: "2026-12-07T12:00:00Z"
  effective_at: "2026-12-07T12:00:00Z"
  expires_at: "2026-12-14T12:00:00Z"
conditions:
  re_review_on:
    - "public route exposure changes"
    - "control disabled"
    - "affected code path changes"
    - "new evidence of greater impact"
  allowed_gate_override: "block-this-specific-finding"
  disallowed_gate_overrides:
    - "scan-error"
    - "coverage-missing"
    - "new-unmatched-findings"
```

**Important warning:** `status: APPROVED` and reviewer/risk owner names typed into YAML **are not proof of approval**. The policy engine must cross-check `approval_record_id` against a **trusted identity and decision source**, ensuring right person, exact scope/expiry, and no revocation.

### 14.1. What a manifest cannot guarantee by itself

- The file could be modified by an untrusted PR.
- Self-declared `approved_at` could be forged.
- Fingerprints may stop matching after refactoring.
- Evidence may be stale or from a different build.
- Mitigations might be disabled in production.
- Staging scope may be invalid for production release.

Thus, **the manifest is an input**, while **authoritative approval and current validity** must be verified by an independent check step.

## 15. Sources of truth for approvals and audit

### 15.1. Ways to store approvals

- Risk registry/ticketing systems with approval workflows, identity, timestamps, and audit trails.
- Protected environment deployment approvals.
- Pull request reviews with CODEOWNERS/security approvers and anti-self-approval rules.
- Policy-as-code systems using attestations signed by trusted workflows.
- Combining Git-stored manifests for content review with external approval records.

No model is safe if a requester can **edit the manifest and spoof approver identities** in the same code branch the gate trusts directly.

### 15.2. Verification rules

1. Requester and approver are **two distinct principals** per the identity provider.
2. Approver belongs to an authorized group/role for the asset class and risk tier.
3. Decision is active, unrevoked, and unexpired.
4. Approval record binds **exact exception ID, version/digest, scope, and expiry**.
5. Prevent PRs from swapping fingerprints/expiries while reusing an older approval.
6. Bot or CI tokens must not impersonate risk owners unless explicitly architected with authority.
7. Audit logs cannot be unilaterally altered or deleted by the requester.
8. Any edit to scope, mitigation, or expiry triggers **reapproval**.

### 15.3. Limits of PR review

An "LGTM" PR comment does not prove the reviewer **is authorized to accept customer risk**. Organizations must clarify when code review suffices versus when separate risk owner/security approvals apply.

## 16. Semgrep exceptions: narrower than a repository-wide rule

Semgrep typically alerts on patterns or deeper flows depending on rules/product configuration. Evaluate exceptions by:

- Rule ID and rulepack version.
- Exact file/component, sink/source, and relevant call paths.
- Finding fingerprint or stable matching capability.
- Build and code branch containing the finding.
- Rationale for FP/accepted risk and expiration.
- Impact on newly appearing findings under the same rule.

### 16.1. Why inline source suppressions are sensitive

A suppression comment near a code line may fit **verified false positives** or tightly governed waivers. However, it can linger indefinitely without expiry and bypass reviews if policy does not track it.

```java
// DO NOT USE AS AUTOMATIC RISK ACCEPTANCE:
// nosemgrep: java.lang.security.audit.sql-injection
String sql = "SELECT * FROM orders WHERE id = '" + id + "'";
```

This comment illustrates **the danger of silencing a potentially real alert**; never copy it into production code to clear a gate. For real unfixed findings, store **exceptions in a TTL/approval registry**, keep collecting scan output, and keep the code needing remediation visible.

### 16.2. True FP example

For instance, a rule flags "secret in source" on a synthetic test sentinel with zero access to any real system. Once a reviewer confirms provenance, owner, and policy, an FP decision can be scoped to **that exact instance** with rationale/audit—never suppressing the entire secrets directory or disabling the rule. If a new sentinel pattern appears in another file, it must still be analyzed independently.

## 17. CodeQL exceptions: preserving data-flow traceability

CodeQL findings can include source → propagation → sink paths with rule IDs and locations. Valid exceptions must retain:

- Query ID/rule and query pack version where applicable.
- Untrusted source, sensitive sink, and key data-flow path.
- Relevant artifact/commit.
- Asset/runtime exposure under assessment.
- Stable fingerprint/ID from result processing, resilient to line-number shifts.
- Review by someone who understands the model/query and business policy.

### 17.1. Do not equate non-reproduction with FP

If CodeQL traces data to an SQL sink yet DAST could not reach it because ZAP lost its token, that is **DAST NOT_COVERED**, not grounds to dismiss the SAST finding. If a WAF blocked the request, record an **effective mitigation for that test case** and keep fixing the code—never relabel CodeQL as a false positive solely over HTTP 403.

### 17.2. Query/config updates can alter mappings

Upgrading a query pack can alter fingerprints, split/merge paths, adjust severities, or add sources. Policy engines must never auto-match every new finding by rule name alone. Findings that do not match the exact prior exception **require fresh triage/approval** per policy.

## 18. ZAP/DAST exceptions: distinguishing rule alerts from test evidence

ZAP may report issues on HTTP headers, cookie policies, reflected inputs, and runtime signals. An alert exception needs:

| Field | Example | Meaning |
|---|---|---|
| ZAP plugin/rule | `Cookie Without HttpOnly Flag` | Signal type needing triage. |
| Target environment | `staging` | Never auto-applies to production. |
| URL/method/cookie/param | `GET /preferences`, `theme` | Pinpoints exact instance. |
| HTTP evidence | Redacted `Set-Cookie` | Shows what the tool actually observed. |
| Policy rationale | Cookie stores preference, no session secret | Can justify contextual FP. |
| Owner | Web/gateway/IdP team | Who controls response emission. |
| Time/approval | For risk waivers, expiry/approver | Separates FP triage from real risk acceptance. |

### 18.1. One issue across multiple URLs

A "Missing CSP" alert may appear on login HTML and on a JSON API response. Do not suppress the entire host, since JSON responses differ in context while login HTML may require CSP per policy. Reviews must consider **response Content-Type, header origin, path, and rule instance**.

### 18.2. Uncovered scans cannot be waived via suppression

If ZAP gets `401`/`302` on all protected endpoints, there is no evidence the scanner tested post-auth logic. An exception stating "ZAP has no High alerts" **does not resolve** that coverage gap. Fix auth context, test harness, or use approved alternative test flows; if mandatory checks failed, the gate stays unmet.

## 19. Exceptions for missing coverage: separate workflow, never fake PASS

Sometimes an operation **cannot be safely active-scanned** because it processes payments, sends bulk emails, or deletes data. This is not a "scanner false positive." It requires a dedicated **coverage waiver** workflow:

1. Identify the missing operation/role/state and why it cannot be scanned in the current environment.
2. Describe the **risk of missing evidence** alongside active-scan side-effect risks.
3. Specify alternative tests (unit/integration/contract/API tests in sandbox) and what they cover.
4. Assign an owner, test plan, and deadline to build fixtures/mocks/cleanup.
5. Risk owner and security assurance reviewer approve release scope if policy allows.
6. Publicly report **PARTIAL_COVERAGE_WITH_APPROVED_WAIVER**, never claiming full coverage.
7. Never use a coverage waiver to accept a **verified security issue** without separate risk acceptance.

### 19.1. Example

```text
Operation: POST /api/v1/payments
Problem: active scan risks generating real transactions and webhooks
Current coverage: contract tests + authorization unit tests in sandbox
Uncovered: end-to-end negative cases across payment gateway
Waiver: staging scope, 7 days, owned and approved
Plan: mock gateway, add cleanup ledger, run regression tests
Release report: PARTIAL_COVERAGE, do not claim "tested all"
```

**This is a learning assumption**, not a universal 7-day standard for all systems.

## 20. Policy checker: exception validity must be machine-evaluated

A gate can evaluate exceptions sequentially:

```mermaid
flowchart TD
    A["Receive scanner results + build + coverage"] --> B{"Required scan health/coverage met?"}
    B -- "No" --> C["BLOCK / separate coverage waiver review"]
    B -- "Yes" --> D["Match findings against exception registry"]
    D --> E{"Finding matches exact scope?"}
    E -- "No" --> F["Apply base policy: block/review"]
    E -- "Yes" --> G{"Valid approval, proper authority?"}
    G -- "No" --> H["BLOCK_INVALID_EXCEPTION"]
    G -- "Yes" --> I{"UTC time < expires_at?"}
    I -- "No" --> J["BLOCK_EXPIRED_EXCEPTION"]
    I -- "Yes" --> K{"Mitigations and conditions still hold?"}
    K -- "No" --> L["REVOKE / REVIEW_REQUIRED"]
    K -- "Yes" --> M["PASS_WITH_EXCEPTION + evidence"]
```

Never apply an exception to an **unmatched new finding** solely over identical rule and severity. Never allow a single finding exception to bypass **scanner execution failures** unless an independent coverage-waiver workflow satisfies policy.

### 20.1. Illustrative algorithm (offline)

```javascript
// Illustrative policy gate pseudocode, not a complete SDK/CI tool.
// isApproved, scopeMatch, and controlsVerified may be true only
// after server-side checks against trusted registries and logs.
function evaluateException(finding, exception, nowMs) {
  if (!exception || exception.status !== "ACTIVE") {
    return "NO_VALID_EXCEPTION";
  }
  if (!exception.isApproved || !exception.approvalAuthorityVerified) {
    return "BLOCK_UNAPPROVED_EXCEPTION";
  }
  if (!exception.scopeMatch || exception.fingerprint !== finding.fingerprint) {
    return "NO_MATCH"; // New findings remain under base gate policy.
  }
  if (exception.revoked || !exception.controlsVerified) {
    return "REVIEW_OR_BLOCK";
  }

  const effective = Date.parse(exception.effective_at);
  const expiry = Date.parse(exception.expires_at);
  if (!Number.isFinite(effective) || !Number.isFinite(expiry)) {
    return "BLOCK_INVALID_TIMESTAMP";
  }
  if (effective >= expiry || nowMs < effective || nowMs >= expiry) {
    return "BLOCK_INACTIVE_OR_EXPIRED";
  }
  return "APPROVED_TIME_BOUND_EXCEPTION";
}

// Scan health and required coverage must be checked BEFORE this function.
// Never rely on Date.parse or booleans read directly from untrusted YAML
// as proof of approval/mitigation in production systems.
```

### 20.2. What a simple function still lacks

- Verifying real approval records with a trusted identity service/risk registry.
- Validating risk tier and TTL caps against policy.
- Checking source/tool/rule/component/environment/build and change triggers.
- Verifying latest mitigation attestations on the exact deployment.
- Preventing edits to exception data from untrusted branches/artifacts.
- Auditing decisions and linking applied exceptions.
- Guarding against time-of-check/time-of-use when release happens after the gate.
- Defining clearly when a fixed finding must auto-close its exception.

Therefore, this is an **explanatory model**, not safe code to paste directly into a production pipeline.

## 21. Integration design for GitHub Actions / GitLab CI

### 21.1. Separate scanning jobs from decision jobs

```mermaid
flowchart LR
    SRC["PR / protected commit"] --> SAST["Semgrep + CodeQL results"]
    DEPLOY["Approved staging build"] --> DAST["ZAP + API tests"]
    SAST --> POLICY["Trusted gate evaluator"]
    DAST --> POLICY
    REG["Exception registry + trusted approvals"] --> POLICY
    POL["Versioned policy + risk thresholds"] --> POLICY
    POLICY --> OUT{"Gate decision"}
    OUT --> PASS["PASS / PASS_WITH_EXCEPTION"]
    OUT --> BLOCK["BLOCK / REVIEW"]
    PASS --> RELEASE["Protected release approval"]
```

**Never allow untrusted PRs to alter the evaluator config, thresholds, or registry used by the privileged security gate job.** If security policies are versioned in Git, enforce protected branches/CODEOWNERS and trusted artifact sources; approval records must still verify independent identities and conditions.

### 21.2. Structural gate job example

```yaml
# Illustrative GitHub Actions fragment, do not copy-run:
# 'policy-evaluator' is a hypothetical organizational tool.
permissions:
  contents: read

jobs:
  security-gate:
    runs-on: ubuntu-latest
    environment: security-gate-protected
    steps:
      - name: Verify inputs and evaluate policies
        run: |
          policy-evaluator \
            --sast-result "$SAST_RESULT" \
            --dast-result "$DAST_RESULT" \
            --coverage "$COVERAGE_RESULT" \
            --exception-registry "$TRUSTED_REGISTRY_REF" \
            --fail-closed \
            --output gate-decision.json
```

This is **not a ready-to-run workflow**: variables, outputs, registries, permissions, and the evaluator must be implemented by the team. The job must rely on artifacts with verified provenance/digests rather than executing arbitrary paths from PR inputs. A `PASS_WITH_EXCEPTION` result must list exception IDs, scopes, owners, and expiries in its output.

### 21.3. Why avoid `continue-on-error: true` across the whole scanner?

Uncontrolled `continue-on-error: true` lets pipelines proceed past scan failures or detections. If **result collection** and **policy evaluation** must be separated, preserve raw exit status, scan health, findings, and coverage reliably and let the **trusted evaluator** decide. Never treat a "green job" achieved by ignoring exit codes as quality assurance.

### 21.4. GitLab and Jenkins follow the same principles

In GitLab CI, Jenkins, or other platforms, use protected variables, approval gates, runner isolation, security policies, and immutable artifacts accordingly. Do not rely on syntax names; the core rule is that **a job reading results cannot self-grant risk acceptance**, and approvals cannot be forged by requester-controlled data.

## 22. How to block exception bypasses via pull requests

Several bypass vectors must be blocked by design:

| Bypass path | Countermeasure |
|---|---|
| PR edits `expires_at` directly | Trusted evaluator binds approval to version/digest; edits require reapproval. |
| PR changes rule ID to wildcard | Validate schema/allowlist; reject overly broad scopes per policy. |
| PR inserts fake approver name | Cross-check identity/approval record from trusted platform. |
| PR edits script to return PASS | Run gate from protected source/artifact independent of PR. |
| PR deletes exception file to hide issue | Scan findings still persist; missing registry never becomes PASS. |
| PR fakes scanner success with empty report | Verify tool completion/coverage/provenance and output schema. |
| PR lowers severity in SARIF/JSON | Never trust unverified artifact severities; use trusted scanner outputs + policy. |
| PR reuses approval for another finding | Bind decision to fingerprint/scope/version. |
| PR injects script into comments/evidence | Treat text/evidence strictly as data; never shell/eval it. |
| DAST job uses report from untrusted artifact | Verify provenance, permissions, and isolate runners/sources. |

A workflow with `permissions: contents: read` can still be subverted if **policy logic fetched from the PR branch** decides pass/fail. Least privilege includes **authority to modify decision rules**.

## 23. Emergency exceptions: break-glass is not the default

Emergencies happen—such as a patch fixing a live user-facing outage while a gate blocks on an unfixed finding. **Break-glass** may be needed; it is a separate high-control workflow, not a "skip security" button.

Governance may require:

1. Incident/change ID and objective justification why release cannot wait.
2. Impact analysis comparing delay harm versus remaining security risk.
3. Exact release scope and specific finding/coverage obligations.
4. Interim measures reducing exposure plus rollback criteria.
5. Dual approval or authorized risk owner per hazard tier.
6. **Very short** TTL per policy, never exceeding limits.
7. Audit trail and notifications to on-call/operations teams.
8. Post-release verification and mandatory post-incident review.
9. Remediation plan with assigned owner and concrete deadline.
10. Automatic revocation of break-glass upon expiry or condition changes.

### 23.1. Cases unsuitable for routine exceptions

- Verified severe vulnerabilities showing signs of exploitation without acceptable mitigations.
- Zero evidence the app was scanned because tools kept crashing/losing auth.
- Finding asset/owner unknown, yet skipping to hit a deadline.
- Expanding scope to production or other tenants using a staging-only approval.
- Forged approvals, unauthorized reviewers, or missing audit trails.

Emergency release decisions must follow organizational **risk policy and incident governance**; pipeline authors do not replace that authority.

## 24. Exceptions and handling new findings after release

Example: E-17 for the SQL sink in `LegacyImport` was approved until Monday. On Saturday, a developer adds another controller triggering the same SQLi rule.

| Situation | Does E-17 apply? | Reason |
|---|---|---|
| Same old finding, scope/build still match, controls hold, unexpired | Possibly yes. | Matches approved policy/conditions. |
| New SQLi finding in another controller | **No.** | Different fingerprint/entrypoint. |
| Same file, but a modified method creates a different sink | Not by default. | Must re-evaluate data flow/fingerprint. |
| Gateway opens route from partner-only to public | **Cannot remain active.** | Exposure rose; old approval lost context. |
| WAF control gets disabled | **Revoke/re-evaluate.** | Mitigation condition no longer holds. |
| Tool upgrades rule pack and merges findings | Review. | Never merge matches by rule name alone. |
| Old finding fixed and regression PASSES | Close E-17. | No reason to keep an active bypass. |
| Exact expiration reached `now >= expires_at` | **No.** | Expired per policy. |

### 24.1. Preventing "reincarnation under a new ID"

Some scanners assign new fingerprints after refactoring. Do not turn a new-ID finding into an **automatic permanent BLOCK** if proven to share the same root cause with an in-scope approval; conversely, do not auto-approve merely on similar names. Workflows should support **audited manual remapping**, confirmed via source/sink, reviewer, and policy.

## 25. Tracking, dashboards, and release reporting

### 25.1. What should a gate report state clearly?

Suggested report:

```text
Build: orders-demo-17
Gate state: PASS_WITH_APPROVED_EXCEPTION

Verified findings: 1
  - SEC-F-101 / SQL sink / legacy import
    exception: SEC-EXC-017
    expires: 2026-12-14T12:00:00Z
    owner: team-orders
    mitigation: verified in staging
    remediation ticket: SEC-421

New unwaived findings: 0
Scan errors: 0
Required coverage gaps: 0
Exceptions expiring soon: 1
Scope: staging / documented operations and user roles
```

Data is **illustrative**. For production releases, do not use a staging report as proof of production testing unless policy defines acceptable evidence types and reviews environmental differences.

### 25.2. Useful KPIs

| Metric | What to measure | What to avoid |
|---|---|---|
| Active exceptions | Active exceptions by risk tier/service. | Claiming security improved because totals fell after disabling gates. |
| Expired exceptions | Overdue exceptions still attached to findings. | Auto-renewing to lower expired counts. |
| Average/median exception age | Age since initial approval. | Dropping long-running/repeated waivers from reports. |
| Reapproval count | Number of renewals/scope edits. | Equating each renewal with reduced risk. |
| Risk-weighted debt | Remaining risk by asset/exposure/impact. | Counting raw severities without context. |
| Remediation within promised time | On-time fix rate with regression PASS. | Closing tickets when merely suppressing warnings. |
| Scanner health/coverage | Reliability of evidence guarding the gate. | Treating green jobs from unexecuted scanners as improvement. |
| Mitigation drift | Rate of control changes forcing revocation. | Assuming "WAF enabled" suffices without testing. |

### 25.3. Pre-expiry reminders are useful with concrete actions

Notify owners and approvers prior to expiry with ID, finding, risk, mitigation, fix ETA, and review link. **Notifications never create new approvals**; once expired, the gate must reflect actual status.

## 26. Practice scenario A: cookie FP or real waiver?

A Medium ZAP finding appears on the response:

```http
HTTP/1.1 200 OK
Set-Cookie: preferred-theme=dark; Secure; Path=/; SameSite=Lax
Set-Cookie: __Host-session=<redacted>; Secure; HttpOnly; Path=/; SameSite=Lax
```

The rule flags `preferred-theme` as missing HttpOnly. The owner explains the frontend needs JavaScript to read dark/light values, and the cookie **holds no secrets, authentication, or CSRF tokens**.

### 26.1. Proper triage

1. Check **which cookie triggered the alert**; do not conflate the two `Set-Cookie` headers.
2. Verify the purpose of `preferred-theme` in code/traffic.
3. Confirm the session cookie separately carries proper policy flags.
4. Check whether policy bans all non-HttpOnly cookies or only sensitive ones.
5. If the detector misapplies policy to that **specific instance**, log evidenced FP/accepted configuration per rules.
6. If the cookie carries sensitive data in another flow, review separately.
7. Do not create an **unnecessary High risk acceptance** over an overly broad rule; never suppress the host's session cookie.

### 26.2. Key takeaway

This can be a **controlled FP triage** rather than always needing a temporary waiver. If policy truly mandates HttpOnly on all cookies, the team must debate architecture/policy adjustments and UX impact rather than defaulting to suppression.

## 27. Practice scenario B: real SQLi finding unfixed before release

### 27.1. Situation

CodeQL shows partner import job data can concatenate into SQL. SAST confirms the code exists in staging, while DAST observed only **403 from WAF**, failing to prove whether the SQL branch ran. The team needs to ship an unrelated UI change before fixing the import module.

A reasonable waiver request may state:

- Exact affected component/entrypoint/fingerprint.
- Risk evaluated by reviewer based on source, DB privileges, and exposure.
- Verified partner-only route and restricted DB role.
- Plan to temporarily **disable import** if WAF or route policies change.
- Parameterized query remediation ticket with owner, regression tests, and ETA.
- Short expiry approved by risk owner and security reviewer.
- Gate **does not** waive new findings, scanner errors, or other coverage obligations.

### 27.2. Why not mark FP?

Because a WAF `403` does not prove SQL code is safe. You may choose to **block release** if impact is unacceptable, or grant an approved exception per risk policy—but never alter the fact that **the finding persists/remains unfixed**.

### 27.3. When must the exception be revoked?

- Import route opens to general users.
- DB role privileges are elevated.
- WAF rule is disabled or scans prove higher impact.
- Build changes data flow or a related CVE/incident arises.
- `expires_at` is reached.
- Fix is deployed with passing verification tests.

## 28. Practice scenario C: DAST auth fails ahead of an urgent release

ZAP is configured with users A/B, yet tokens expire after 15 minutes. 70% of subsequent requests return `401`, never entering handlers. The report shows zero High alerts. The team proposes an exception:

```text
reason: "DAST returned no high alerts, approve release."
duration: 30 days
scope: all endpoints
```

This proposal is **invalid** due to missing test evidence for most APIs and overly broad scope.

### 28.1. Proper handling

1. Record `AUTH_NOT_READY` and `REQUIRED_COVERAGE_MISSING`.
2. Fix session/token refresh in the test harness or split scans into validly authenticated sessions.
3. Run smoke tests checking **exact principals**, not just HTTP 200.
4. Rerun missing roles/endpoints.
5. If genuinely impossible, evaluate a separate **coverage waiver** with narrow scope, rationale, alternative tests, approval, and deadline per policy.
6. Never turn "untested" into "zero vulnerabilities."

A pipeline can classify **NO_VERIFIED_FINDINGS_IN_OBSERVED_TRAFFIC** while still enforcing **BLOCK_REQUIRED_COVERAGE_MISSING**; both truths are consistent.

## 29. Practice exercise: designing an approval workflow

### 29.1. Prompt

A team receives four requests:

| ID | Request | Evidence | Issue |
|---|---|---|---|
| E-101 | Suppress Semgrep cookie rule on `theme` | Non-sensitive cookie, JS needs read, separate session cookie. | Possible scoped FP. |
| E-102 | Ignore CodeQL SQLi in import worker for 14 days | Code present, WAF and DB permissions reviewed, fix open. | Temporary risk acceptance. |
| E-103 | Disable entire ZAP gate because token expired | 70% 401 responses. | Scan/coverage error, not finding waiver. |
| E-104 | Pass reproducible BOLA on public API | Customer B receives A's order in fixture. | Verified unauthorized disclosure. |

### 29.2. Tasks

1. Classify each request: FP, valid risk waiver, coverage problem, or priority-fix finding.
2. For E-102, list **at least ten fields** of the exception record.
3. Name two actors forbidden from being the same principal during approval.
4. Design an approval verification rule preventing `expires_at` edits from PRs.
5. Define triggers revoking E-102 prior to expiry.
6. If CodeQL upgrades and fingerprints change, how should the gate react?
7. For E-103, propose a safe alternative test and coverage reporting format.
8. For E-104, when must you block instead of granting a risk waiver?
9. Design a dashboard showing active, expired, expiring-soon exceptions, and new findings.
10. Give one positive control and one negative control to test the policy evaluator.

### 29.3. Reference solutions

| ID | Handling |
|---|---|
| E-101 | Review evidence; record FP scoped to exact rule/instance; never suppress session cookie. |
| E-102 | If policy permits, require clear TTL, independent approval, narrow scope, mitigation, and fix ticket; keep finding visible in report. |
| E-103 | Fix auth/harness or use a controlled separate coverage waiver; never accept "0 alerts" as PASS. |
| E-104 | Verified BOLA on public API is high risk; typically requires urgent fix/exposure reduction rather than routine waivers hiding the flaw. |

**Positive control:** A valid, unexpired exception matching fingerprint, with active mitigations and confirmed registry approval → gate returns `PASS_WITH_APPROVED_EXCEPTION` for **that specific finding**.

**Negative control:** Change the fingerprint or set evaluation time equal to/past `expires_at` → finding **is no longer waived**, gate applies base policy. Another negative test: lacking a real approval record → `BLOCK_UNAPPROVED_EXCEPTION` even if YAML says `status: APPROVED`.

## 30. Pre-exception checklist

| Group | Acceptance question |
|---|---|
| **Classification** | Is this FP, valid finding, risk acceptance, scan error, or coverage gap? |
| **Source** | Are tool/rule/version and HTTP/code source accurate? |
| **Build/environment** | Is the finding in the target release and environment? |
| **Scope** | Are fingerprint, component, route, asset, role, and tenant bound tightly enough? |
| **Severity/impact** | Have exposure, reachability, prerequisites, CIA, and blast radius been reviewed? |
| **Evidence** | Is supporting evidence documented alongside explicit unknowns? |
| **Approval** | Is requester distinct from approver; is authority verified by registry? |
| **Audit** | Are approval ID/version/digest and timestamps traceable? |
| **Effective period** | ISO 8601 with offset/UTC, `now < expires_at`, TTL within policy cap? |
| **Deadlines** | Are expiry, remediation due, and review dates separated? |
| **Mitigation** | Do compensating controls actually operate in the target environment? |
| **Revocation** | Are triggers set for public route exposure, rule change, disabled mitigation, or higher impact? |
| **Fix** | Are ticket owner and concrete regression test criteria specified? |
| **Scan health** | Did parser/auth/proxy/network/ruleset run cleanly? |
| **Coverage** | Did mandatory tests pass; if missing, is there a separate waiver flow? |
| **New findings** | Do new fingerprints/new rules still hit the gate? |
| **PR trust** | Can untrusted PRs edit evaluator, approvals, or workflow bypasses? |
| **Result labeling** | Does the finding remain visible with `PASS_WITH_APPROVED_EXCEPTION` rather than deleted? |
| **Notifications** | Are owners/approvers alerted prior to expiry without auto-renewal? |
| **Artifacts** | Is evidence redacted with restricted access/retention? |
| **Post-release** | Is there a recheck when deploy/config/role/asset changes? |
| **Closure** | After fixing with positive/negative regressions, does the exception close early? |

## 31. Summary

**A temporary exception is a conditional risk management decision, never a way to silence security scanners.** Inside a quality gate, separate **verified findings**, **false positives**, **scanner errors**, and **insufficient coverage** before deciding what can be exempted. For real unfixed findings, exceptions must tightly bound **rule/fingerprint/asset/build/role**, state mitigations, owners, remediation plans, trusted approvals, and timezone-explicit expiration timestamps. Once expired or conditions shift, the gate must re-evaluate rather than passing automatically.

In the **DEVSECOPS_SAST_DAST** module, **Semgrep/CodeQL** supply source-code evidence while **OWASP ZAP and API tests** validate runtime behavior. Exceptions must never erase that evidence, turn a WAF `403` into proof a code flaw vanished, or turn ZAP `401` from expired tokens into "0 vulnerabilities." **Policy engines** must verify independent approval sources, exact scopes, TTLs, mitigations, and scan health—emitting transparent statuses like **PASS_WITH_APPROVED_EXCEPTION** rather than deleting findings.

When exceptions have **short TTLs, proper approval authority, revocation triggers, auditing, and CI/CD regression tests**, engineering teams can manage risks that cannot be fixed instantly without sacrificing the quality gate's core purpose: **enabling releases backed by evidence and accountability rather than an alert-skip button**.
