# Security Finding Intake, Assignment, and Verification

A DevSecOps pipeline can generate hundreds of alerts from **Semgrep, CodeQL, OWASP ZAP**, dependency scanners, manual testing, and operational systems. However, **an alert does not equal a confirmed vulnerability**. If three tools point to the same unsafe SQL path, that may be one root cause with three pieces of evidence, not necessarily three separate fixes. Conversely, if a scanner detects three uses of the same dangerous function where each has different exploitation conditions and owning teams, merging all three into a single ticket can obscure the risk.

The topic **"Security Finding Intake, Assignment, and Verification"** bridges technical signals with accountable action: **ingesting from the right source and version, normalizing, deduplicating, verifying evidence, assigning an owner, classifying risk, fixing, retesting, and closing the record**. Missing any step easily leads an organization into an unowned backlog, false alarms that overload development teams, or real vulnerabilities being closed because a scanner stopped reporting after a failed run.

This lesson belongs to the **Triage and Prioritization** chapter of the **DEVSECOPS_SAST_DAST** module. The module helps learners distinguish **SAST** (static application security testing) from **DAST** (dynamic testing of a running application), choose methods to find vulnerabilities in both source code and runtime, read and verify results, handle false positives, and integrate checks into CI/CD using **Semgrep, CodeQL, and ZAP**. This lesson focuses on the entire **finding triage workflow**, not just severity scoring.

**Learning objectives:** After completing this lesson, you will be able to design an intake channel for findings from multiple scanners; record traceable metadata and evidence; identify instances and shared root causes; assign a single accountable owner and escalation path; inspect source/sink/guard paths and runtime evidence; distinguish **confirmed, false positive, duplicate, inconclusive, and accepted risk**; evaluate CVSS/CWE/CVE/EPSS/KEV within their proper scope; and manage remediation, deployment, retesting, and quality gates in CI/CD.

> **Safety principle:** Verify only against authorized repositories, builds, endpoints, tenants, accounts, and synthetic data. Do not probe real customer resources, exploit production on your own, expand ZAP's scope, or send payloads to unauthorized hosts just to polish a report. If real data compromise or an active attack is suspected, trigger **incident response**; do not treat it merely as a backlog ticket.

## 1. Distinguishing Alert, Finding, Vulnerability, and Ticket

| Concept | Role in the workflow | Example | Must not be inferred |
|---|---|---|---|
| **Raw alert** | Unverified output from a tool | Semgrep flags concatenated SQL | SQL injection is confirmed |
| **Finding candidate** | Ingested alert with metadata | SEC-TRI-001, code location | Impact has been verified |
| **Confirmed vulnerability** | Weakness with sufficient evidence per policy | Untrusted input reaches a raw SQL sink without a valid guard | Someone has actually attacked it |
| **Observation** | Directly observed behavior | ZAP observes HTTP 500 | 500 by itself is a vulnerability |
| **Issue/ticket** | Tracking unit for assignee, work, and deadline | APPSEC-128 | Fixed or verification completed |
| **False positive** | Tool/inference is wrong about a vulnerability in the evaluated context | Rule flags XSS, but output encoding matches the context | Every other route is safe |
| **Duplicate** | Another record already reflects the same vulnerability instance | CodeQL and Semgrep point to the same SQL sink | Source evidence may be deleted |
| **Incident** | Sign or event of compromise requiring response | Access logs show unauthorized access to real data | Can wait until next sprint |

Tools may refer to outputs as **alerts**, **issues**, or **findings** in their own ways. In this workflow, a **raw alert** is only a signal; a **validated finding** must have a verdict and supporting grounds.

### 1.1. Separating Three Types of Assessment

1. **Validity/confidence:** Is the described issue real, and how strong is the evidence?
2. **Severity/impact:** If it occurs, what security properties and assets are affected?
3. **Remediation priority:** What needs to be done first, under what deadline and resources, given organizational context?

**Confidence is not severity; severity is not identical to priority.** A scanner High finding may be a false positive; an unverified potential multi-tenant data exposure may need early verification even if confidence is low.

### 1.2. Zero Alerts Does Not Equal Safety

Before accepting a scan run, you must know whether it scanned **the right commit/build, right rule set, all languages, all source paths, all roles/endpoints, without timeouts, without skips, and with parseable results**. A pipeline returning exit code 0 when the scanner did not run must be treated as **scan incomplete**, not "0 vulnerabilities".

## 2. Intake, Assignment, and Verification Lifecycle

~~~mermaid
flowchart TD
    A["Alert sources: SAST / DAST / manual"] --> B["Intake: source, version, evidence"]
    B --> C{"Valid scan and sufficient metadata?"}
    C -- "No" --> I["NEEDS_INFO or SCAN_INCOMPLETE"]
    C -- "Yes" --> D["Normalize, correlate, deduplicate"]
    D --> E["Assign owner and security triager"]
    E --> F["Verify code + runtime within scope"]
    F --> G{"Triage verdict?"}
    G -- "Duplicate" --> U["Link canonical ticket"]
    G -- "False positive" --> H["Document reason, bounded suppression"]
    G -- "Confirmed" --> R["Assess impact, remediation plan"]
    G -- "Inconclusive" --> I
    R --> M["Mitigation / code fix / deploy"]
    M --> T["Independent retest + regression"]
    T -- "Fail" --> R
    T -- "Pass" --> Z["Close + evidence"]
~~~

**Two separate status dimensions should be tracked:**

- **Verification verdict:** UNREVIEWED, INVESTIGATING, CONFIRMED, FALSE_POSITIVE, DUPLICATE, INCONCLUSIVE, NOT_APPLICABLE.
- **Remediation state:** UNASSIGNED, PLANNED, IN_PROGRESS, TEMPORARILY_MITIGATED, FIX_DEPLOYED, RETEST_PENDING, CLOSED_VERIFIED, REOPENED, or RISK_ACCEPTED_WITH_EXPIRY.

For example, **CONFIRMED + RISK_ACCEPTED_WITH_EXPIRY** is a temporarily approved risk, not a false positive. **FIX_DEPLOYED** does not yet mean retesting succeeded.

### 2.1. Timestamps That Must Be Kept Separate

~~~text
firstSeenAt         = first time observed
lastSeenAt          = most recent observation
intakeAt            = time ingested into the system
ownerAssignedAt     = time an accountable owner was assigned
verificationAt      = time validity was decided
priorityDecidedAt   = time priority was approved
fixMergedAt         = time code was merged
fixDeployedAt       = time fix reached the target environment
retestAt            = time retest was executed
closedAt            = time record closed with evidence
dueAt               = policy-defined deadline
~~~

Do not overwrite **firstSeenAt** on every rescan. If the same finding recurs, you need **reopenedAt** and the duration the flaw existed.

## 3. Signal Sources That Must Be Managed

| Source | Available evidence | Questions the triager must still ask |
|---|---|---|
| **Semgrep** | Rule ID, severity, file/line, message, metadata | Is the pattern reachable, is the code deployed, is the guard real? |
| **CodeQL** | Query ID, source/sink, and path for some queries | Reachable branch, sanitization, business authorization? |
| **ZAP** | Alert ID, URL, method, risk/confidence, evidence/HTTP | Right session/tenant, private data, expected vs. observed? |
| **SCA** | Dependency version, CVE/advisory, dependency path | Is the package in the running build, do vulnerability conditions apply? |
| **IaC/container** | Misconfiguration/package/image | Actual deployment, policy, and compensating controls? |
| **Security test** | Assertions, fixture, build ID | Does it measure the right side effect with sufficient coverage? |
| **Manual/pentest/VDP** | Steps, impact hypothesis, screenshots/logs | Authorized to test, right scope/version, sensitive data redacted? |
| **Runtime telemetry** | Network/app logs, events, alerts | Is it a vulnerability or an indicator of a security incident? |

**A new finding must not blindly copy the submitter's severity description as truth.** Tool output and user-supplied reports are untrusted data that may contain URLs, shell commands, prompt injection, or credentials. Do not execute attached payloads/code, open out-of-scope URLs, or paste secrets into unapproved AI services.

### 3.1. Specifics of Semgrep, CodeQL, and ZAP

- Semgrep can alert on syntax, dataflow, or custom rules depending on configuration; the same rule ID does not guarantee the same root cause in every case.
- CodeQL models data paths very well, but does not by default understand all **authorization, RLS, runtime gateways, or feature flags**.
- ZAP alerts based on HTTP; even when returning 200, the scanner may not know which tenant owns the data. **ZAP Risk and Confidence are two separate attributes**; confidence **Confirmed** in the UI can be set by a user/filter and is not itself audit evidence.

## 4. Minimum Intake Record and Protecting Evidence

An ingested finding should contain:

| Group | Metadata | Sample |
|---|---|---|
| Source | tool/version/ruleId/scanRunId | CodeQL, java/sql-injection, ci-001 |
| Asset | repo, service, environment | orders-api, staging |
| Version | commit, branch, build, deploy ID | abc123-test, build-42 |
| Location | path/line/symbol or URL/method/parameter | OrderService.java:82 |
| Classification | weakness candidate/CWE, status | CWE-89 candidate, INVESTIGATING |
| Evidence | redacted code path or HTTP request/response | trace SAN-001 |
| Context | user role, tenant, feature flag, config | test-user-A, tenant-A |
| Impact | data class, reachability, business operation | invoice search |
| Ownership | service owner candidate, triager | orders-team, AppSec |
| Audit | firstSeen, decision, reviewer, links | SEC-TRI-001 |

Illustrative structure sample:

~~~yaml
id: SEC-TRI-001
title: "Potential SQL injection in order search"
source:
  tool: CodeQL
  queryId: java/sql-injection
  scanRunId: scan-demo-001
  commit: "abc123-test"
scope:
  service: orders-api
  environment: staging
  asset: OrderSearchService
evidence:
  restrictedRef: "evidence://SEC-TRI-001/redacted"
classification:
  cweCandidate: CWE-89
  verification: INVESTIGATING
  priority: UNDECIDED
ownership:
  coordinatingOwner: orders-team
  securityTriager: appsec-reviewer
~~~

This is **not a mandatory CodeQL schema**; it only describes the minimum data of a tracking system. Keep sensitive HTTP bodies/stack traces in an access-restricted evidence store; general tickets should only contain **controlled links** and synthetic markers.

### 4.1. Source Version Does Not Equal Runtime Version

SAST on commit **A** and ZAP on staging build **B** may contradict each other because they **run against different code**. Production may run build **C**, while gateway/config may not live in the same repository. Every verification decision must record the exact **tested version**; do not combine evidence across versions without explaining how they relate.

## 5. Check Scanner Health Before Triaging Individual Findings

Before triaging, the intake reviewer must ask:

1. Did the tool finish successfully, and are the artifacts parseable?
2. Were any directories, rules, languages, or modules skipped?
3. Did Semgrep rulesets/query packs and CodeQL extraction match the right build?
4. Did ZAP have verified authentication, exact scope, and the right role?
5. Did passive or active scan actually run? Was corresponding approval granted?
6. Was the tool skipped in CI via `continue-on-error` or a conditional?
7. Does the scan report include timestamp, commit/build, tool version, and config hash?
8. Did a finding's severity change due to a rule update or an actual code change?
9. Is there a time gap where scanner health cannot be traced?
10. Do the artifacts contain secrets, PII, or user input that must be redacted?

**If the scan did not run, do not mark the security gate as PASS.** Put it into **SCAN_INCOMPLETE**, notify the operational owner, and retry within defined limits.

### 5.1. Handling Indicators of a Real Incident

If there are signs of active exploitation, live secret exposure, unauthorized access to real data, or host compromise: trigger **incident response** and evidence preservation procedures. Vulnerability triage is still needed to find the root cause, but it does not replace containment, threat hunting, and policy-mandated notification.

## 6. Deduplication: Merge Findings Without Deleting Evidence

Multiple alerts can represent the same flaw across multiple runs or scanners. However, **the same CWE or the same line of code is not enough to auto-merge**.

| Alert pair | Preliminary decision |
|---|---|
| Semgrep and CodeQL both point to the exact same raw SQL sink X | Link under the same canonical finding once root cause is confirmed |
| ZAP sees an SQL error on route Y, CodeQL path reaches sink X | Link evidence; verify they are from the same build |
| Two different SQL sinks with the same CWE-89 | Keep two instances; may group under an epic |
| One reflected XSS and one stored XSS on the same route | May have different data paths and fixes |
| Multiple scan runs on the same build/sink | Keep occurrence history, one active issue |
| One package CVE repeated across 5 services | Potentially one remediation campaign, but 5 deployment owners |
| 5 endpoints expose the same stack trace from shared middleware | Group by root cause with an affected-route list |

### 6.1. Three Levels of Identity

- **Occurrence:** one alert from one specific scan.
- **Vulnerability instance:** a weakness at a specific asset/sink/resource.
- **Root-cause group:** a set of instances sharing a cause in a shared component that can be fixed together.

A reference fingerprint combines **rule family, service/repo, stable symbol, source/sink, route/resource, config, and version**. Line numbers shift during refactoring; do not use **path:line** as the sole key.

~~~text
onRawAlert(alert):
  normalized = normalizeAndRedact(alert)
  candidates = findSameServiceSinkAndRuleFamily(normalized)
  if noCandidate:
    createFindingCandidate(normalized)
  else:
    requireReviewOfRootCauseAndAffectedVersions()
    if sameVulnerabilityInstanceVerified:
      linkOccurrenceToCanonicalIssue()
    else:
      createDistinctIssueOrRelatedIssue()
  preserveSourceScanIdAndEvidence()
~~~

**Automation should only suggest merges** when uncertain; high-severity findings or findings with different owners require manual review to avoid masking a second bug.

## 7. Assigning Ownership and Accountability

**The owner is not necessarily the person who committed the last line of code.** Distinguish:

- **Coordinating owner:** a single team/entity accountable for the ticket and ensuring progress.
- **Service/runtime owner:** the group responsible for deployment, operational security, and remediation.
- **Code maintainer:** the group that fixes code, reviews, and adds tests.
- **Platform owner:** handles network, gateway, containers, secret stores, and policies.
- **Security/AppSec triager:** verifies validity, impact, and guides retesting.
- **Business/data owner:** clarifies classification and role/tenant policies.
- **Risk owner:** authorized to approve exceptions/risk acceptance.
- **Incident/SOC:** takes over when there are signs of actual intrusion.

**Every finding must have one clear coordinating owner**, even when multiple teams must collaborate.

### 7.1. Reference RACI

| Task | AppSec | Service owner | Developer | Platform | Risk owner |
|---|---|---|---|---|---|
| Intake, normalization, scanner health | **R** | C | I | C | I |
| Identify correct asset and owner | C | **A/R** | C | C | I |
| Code-path review | **R** | A | **R** | C | I |
| Authorized runtime reproduction | **R** | **A** | C | C | I |
| Define remediation plan | C | **A** | **R** | R if infra | I |
| Fix, test, deploy | C | **A** | **R** | R as needed | I |
| Independent retest | **R** | A | C | C | I |
| Risk acceptance | C | C | I | C | **A/R** |

R = Responsible, A = Accountable, C = Consulted, I = Informed. This table is an **illustrative model**, not a rigid mandate; organizations may assign roles differently and need clear escalation paths.

### 7.2. Assigning Owner by Finding Type

| Finding | Suggested initial owner | Collaborators |
|---|---|---|
| SQLi in controller/service | API service team | AppSec, data team |
| BOLA/tenant authorization | Business service team | IAM/AppSec |
| Gateway-added CORS | Platform/gateway team | API/frontend team |
| Debug stack trace from CDN error page | CDN/platform team | API team |
| SSRF in async worker | Worker owner | Network/egress team |
| Vulnerable base image | Platform/container owner | Service owners |
| Secret in Git | Repo owner + Security | Secret management/SOC |
| Shared helper misused across services | Shared library owner | Each consuming service |

**Code ownership is a signal, not final proof of ownership.** A repository may have changed teams, or the production service may be operated by another group.

## 8. When No Owner Is Found: Do Not Let the Issue Be Abandoned

1. Look up the **authorized** service catalog/asset inventory, mapping the repo to the runtime artifact.
2. Check the API path, deployment, and responsible on-call team.
3. Use CODEOWNERS/last maintainer only as a hint; **do not auto-assign the last committer**.
4. Escalate to the engineering manager/platform triage per policy.
5. When multiple teams fix together, pick one coordinating owner and linked subtasks.
6. Record the orphan reason, routing attempts, deadline, and recipient.
7. Keep counting it in the **unowned findings backlog**; do not hide it because it is unassigned.

**Having no owner does not make the risk smaller.** High-impact findings must escalate through a safety process, not sit waiting for an indefinite sprint.

## 9. Separating Verification Verdict and Remediation State

| Verification verdict | Meaning | Evidence to store |
|---|---|---|
| **UNREVIEWED** | Not yet checked | Source/run/commit |
| **INVESTIGATING** | Currently cross-checking | Triager, open questions |
| **CONFIRMED** | Real weakness per policy | Expected/observed, scope, and cause |
| **FALSE_POSITIVE** | Tool inferred wrongly about the vulnerability instance | Guard, code/test evidence, reviewer |
| **DUPLICATE** | Same instance as a canonical finding | Canonical issue ID |
| **NOT_APPLICABLE** | Asset/code not present or does not apply within version scope | Deployment/package evidence |
| **INCONCLUSIVE** | Attempted, but insufficient basis to conclude | Reason, next step, deadline |
| **OUT_OF_SCOPE** | No authorization to test | Routing/approval record |

A **CONFIRMED + TEMPORARILY_MITIGATED** case still requires remediation or a risk decision. **FIX_DEPLOYED + RETEST_PENDING** is not CLOSED. **FALSE_POSITIVE** does not include real vulnerabilities blocked by a compensating control; those must be clearly marked **mitigated** with residual risk assessed.

### 9.1. Suggested Execution States

~~~text
NEW -> ASSIGNED -> FIX_PLANNED -> FIX_IN_PROGRESS
                      -> TEMPORARILY_MITIGATED
                      -> FIX_MERGED -> FIX_DEPLOYED
                      -> RETEST_PENDING -> CLOSED_VERIFIED
                      -> REOPENED (if retest fails or recurs)

Alternative for confirmed risk:
  RISK_ACCEPTANCE_PENDING -> RISK_ACCEPTED_WITH_EXPIRY
~~~

## 10. SAST Confirmation: Inspecting Source, Sink, Guard, and Execution Path

**Semgrep** and **CodeQL** help locate dangerous points in source code, but do not by default know runtime context or the full business policy.

### 10.1. Seven SAST Verification Questions

1. Does the query/rule detect a **syntax pattern** or **taint/data flow**?
2. Is the untrusted data **source** HTTP input, DB, message, file, or external API?
3. What is the actually risky **sink**—SQL, command, HTML, HTTP client, path, or deserializer?
4. Does the flow pass through a reachable code path, feature flag, and branch?
5. Do guards/parameterization/encoding/authorization protect **the exact value and exact sink** on every branch?
6. Is the code in the deployed artifact of the target version, or only in tests/examples?
7. What role/tenant does the caller have, and what are the resource and impact?

Do not treat function names like **validate()**, **sanitize()**, or **authorize()** as automatic proof: you must read the implementation and see whether the guard protects the case under review.

### 10.2. SQLi Path Triage Example

~~~java
String search(String input) {
    String sql =
        "SELECT id FROM orders WHERE code = '" + input + "'";
    return jdbcTemplate.queryForObject(sql, String.class);
}
~~~

If untrusted input is concatenated into SQL and the code path can execute, this requires a fix. One way to use bind parameters:

~~~java
String search(String input) {
    String sql = "SELECT id FROM orders WHERE code = ?";
    return jdbcTemplate.queryForObject(sql, String.class, input);
}
~~~

**Triage evidence:** request parameter reaching `input`, invoked service path, actual query reaching SQL execution, presence/absence of parameter binding, build version. Do not use payloads that destroy real data just to "reach confirmed".

### 10.3. CodeQL Path and Semgrep Taint Rule

~~~text
HTTP request.code
  -> Controller.search(code)
  -> OrderService.lookup(code)
  -> SQL string concatenation
  -> JdbcTemplate query execution
~~~

This trace is a **path hypothesis** until implementation and guards are inspected. In Semgrep taint mode, a rule can define sources, propagators, sinks, and sanitizers. A **mis-modeled sanitizer** can cause the tool to miss bugs (false negative). Do not treat a function named `validateTenant` or `escapeSql` as proof that it protects properly.

### 10.4. False Positives and False Negatives in SAST

False positives can occur if a query uses **bind parameters** where the rule does not model them, the resource is genuinely public, or the code is not in the build. False negatives can occur if the parser does not understand wrappers, dynamic calls, custom APIs, or ignored paths. **Failure to reproduce via DAST** is also insufficient to close SAST if session, route, or feature flags were not properly set up.

## 11. DAST Confirmation: Authenticated Session, Response, and Side Effects

DAST observes runtime; **ZAP** can record URL, method, parameter, request/response, evidence, risk, and confidence. However, the scanner does not inherently know whether a user is authorized for an invoice or whether an origin is trusted.

### 11.1. Workflow for Reading a ZAP Alert

1. Identify the alert ID, rule version, passive/active mode, and scan policy.
2. Verify the URL/route/method falls within the authorized scope.
3. Check build/config, test accounts, session, tenant, role, and preconditions.
4. Read the actual evidence in headers/body/redirects/responses/callbacks.
5. Compare against the **expected business security policy**, not just scanner patterns.
6. Check body, status, and **side effects** (DB/queue/events) for writes.
7. Reproduce with fixtures and minimal requests; record status if insufficient.
8. If impact differs from what the scanner claimed, adjust classification and severity with rationale.

ZAP distinguishes **Risk** and **Confidence**. Confidence **Confirmed** can be set manually or via filters; a newly generated alert must not be assumed to have been verified by security personnel.

### 11.2. Example: Testing BOLA with Two Synthetic Tenants

~~~text
Fixture:
  user-A1, tenant-A, invoice-A1
  user-B1, tenant-B, invoice-B1

Baseline:
  A1 GET invoice-A1 -> expected allowed
  B1 GET invoice-B1 -> expected allowed

Cross-tenant:
  A1 GET invoice-B1 -> expected denied
  B1 GET invoice-A1 -> expected denied
~~~

Only conclude **cross-tenant exposure** when confirming session A is real, resource B exists, A has no sharing grant, and the response/side effect exposes or modifies B's data against policy. A 404 from a nonexistent ID does not prove isolation.

### 11.3. Do Not Look Only at Status Codes

- **403 after PATCH, yet DB committed:** possible unauthorized modification.
- **500 with stack trace:** possible information disclosure.
- **200 with public data:** does not automatically constitute BOLA.
- **ZAP 0 alerts:** may be due to missing authentication/coverage.
- **OAST sees only a DNS query:** does not yet prove HTTP, secret reading, or network exploitation.
- **A 401 response:** may be due to an expired token; re-establish baseline.

Every active test must use markers/test accounts, rate limits, and explicit authorization; avoid scanning production, destructive payloads, real credentials, or SSRF targets outside the test network.

## 12. Confirmation Thresholds: What Evidence Is Needed Before a Verdict?

Depending on vulnerability class, a finding is confirmed via **code review, unit/integration tests, runtime responses, control-flow evidence**, or a combination of these. There is no mandatory requirement to exploit production; what matters is **evidence sufficient to support the conclusion and independently verifiable**.

### 12.1. Evidence Matrix by Issue Type

| Bug class | Static evidence | Appropriate dynamic evidence | Common misconception |
|---|---|---|---|
| SQL injection | Untrusted input reaches raw SQL sink, unbound | Controlled fixture read/write query, SQL log/test | SQL error 500 alone proves exploitation |
| XSS | Untrusted value enters HTML/JS/DOM sink in wrong context | Browser test with benign marker, right origin/role | Seeing a string in JSON is already XSS |
| BOLA/IDOR | `findById` lacks object/tenant guard on reachable path | Session A queries existing resource B without grant | 404 on nonexistent ID proves safety |
| SSRF | User-supplied URL reaches HTTP client without policy | HTTP stub/egress log in sandbox, out-of-policy connect | DNS-only callback proves exfiltration |
| XXE | XML parser allows external resolution on code path | Safe XML fixture + internal HTTP stub | DTD enabled in one place means every XML input is attackable |
| CSRF | Cookie-authenticated mutation lacks CSRF defense | Browser test on synthetic state, inspect side effects | CORS error means server did not run mutation |
| Secret exposure | Real secret in code/config/build | Verify secret validity via owner/rotation records | Key-like string is always a real secret |
| Vulnerable dependency | Matching component/version/advisory | Build/SBOM/runtime and vulnerability conditions | CVE in transitive dependency is always exploitable |
| Misconfiguration | Wrong config in code/IaC/gateway | Header/network behavior on right deployment | Test-only config = production issue |
| Rate limit/DoS | Missing quota/resource bound in code | Small bounded load test in lab | Must crash production to confirm |

### 12.2. Explaining "Cannot Reproduce" Signals

If DAST does not reproduce a SAST finding:

- Has the endpoint changed, or is the code path not deployed?
- Are the token/role/tenant incorrect?
- Did the CSRF/nonce/session expire?
- Has the async worker not run, or is the queue paused?
- Does a WAF/egress proxy block the input before the sink?
- Is the parameter canonicalized/bound in another library?
- Did the test fixture fail to meet the trigger conditions?
- Was the original scan run on an older build?

**Not reproducible** can mean **fixed, mitigated, false positive, out-of-scope, or inconclusive**. Select a label only after obtaining corresponding evidence.

### 12.3. Verifying Negatives and Positives

A negative test requires a **valid positive baseline**. For example:

~~~text
B1 GET invoice-B1 -> 200 (valid baseline)
A1 GET invoice-A1 -> 200 (valid baseline)
A1 GET invoice-B1 -> 404/403 (denial test)

Without baseline:
  all three requests return 401 due to expired token -> TEST_INCOMPLETE
~~~

Even when the response is properly denied, writes must be checked for **no side effects**. Check data, event queues, files, exports, and caches depending on the surface.

## 13. Evidence Standards and Writing Reproduction Steps

A retestable reproduction should include:

1. **Exact asset and build:** service, commit, deployment, feature flags.
2. **Preconditions:** test account, role, tenant, resource owner, network/URL scope.
3. **Expected result:** behavior required by policy.
4. **Observed result:** behavior actually seen, not inferred from scanner name.
5. **Steps:** change one variable per step when possible, clearly ordered.
6. **Evidence:** sanitized code path/HTTP trace/log/side effect, timestamp.
7. **Impact statement:** data type, affected actions, scope, verification limits.
8. **Uncertainty/assumptions:** missing conditions; do not overstate certainty.
9. **Safety:** fixtures and authorized endpoints only, rollback.
10. **Regression case:** test that FAILS before fix and PASSES after fix where appropriate.

### 13.1. Short Reproduction Template

~~~text
Finding SEC-TRI-014
Build: orders-api staging build-42 (commit abc123-test)
Caller: user-A1, tenant-A, viewer
Resource: invoice-B1, tenant-B, exists in B fixture
Action: GET /api/v1/invoices/invoice-B1

Expected:
  Reject per cross-tenant policy; no B data in response

Observed:
  [from actual sanitized test]

Evidence:
  req-test-014, response-test-014
  fixture ownership attestation; audit trace
  no real PII/token stored in ticket

Security conclusion:
  [confirmed / inconclusive / false positive]
~~~

**Do not fill Observed with assumed results.** If not yet executed, write **NOT_EXECUTED/NEEDS_INFO** instead of fabricating a response.

### 13.2. Evidence Sensitivity and Chain-of-Custody

- Raw HTTP may contain **Authorization, Cookie, JWT, API keys, session IDs, account numbers**. Redact on export.
- Code snippets may contain **secrets, internal hostnames, or customer data**. Place in an access-restricted store.
- Screenshots may contain PII or other tenants' data. Crop/mask before sharing.
- Use **immutable artifact IDs, hashes, timestamps, and provenance** when workflows require auditing.
- Record who may view the evidence and its retention period; avoid sharing into public tickets.
- Do not edit source evidence to show a desired result; create a separate **sanitized copy** linked to the protected original.
- When a real incident is suspected, follow incident response evidence standards; do not arbitrarily copy data yourself.

## 14. Using CWE, CVE, CVSS, EPSS, and KEV Within Proper Scope

These terms frequently appear in scanner reports, yet they answer **different questions**.

| Signal | What does it answer? | What does it NOT answer? |
|---|---|---|
| **CWE** | Type of weakness, e.g. CWE-89 SQL injection | Whether a specific instance is definitely exploitable |
| **CVE** | Identifier for a disclosed vulnerability in a specific product/component | Whether impact is present in your own deployment |
| **CVSS v4.0** | Technical severity characteristics via vector/score | Sole business priority |
| **EPSS** | Predicted probability a CVE will be exploited in the wild in the **next 30 days** | Organization-specific impact/loss; applies to non-CVE app findings |
| **CISA KEV** | CVE is in the catalog of vulnerabilities **known to be exploited** | Every dangerous vulnerability is in KEV |
| **Asset criticality** | How critical is the asset/data/service | Whether the vulnerability is true/false |
| **Exposure/reachability** | Is there an access path to the code/component | Impact magnitude if exploited |
| **Compensating control** | Defense layer present/verified | Whether the root cause is fixed |

**Do not assign a CVE yourself to an in-house bug** without an official identifier. **CWE is a weakness category**, not a unique vulnerability ID.

### 14.1. CVSS 4.0 Consists of Four Metric Groups

Per FIRST CVSS v4.0:

- **Base:** intrinsic characteristics regarding exploitability and impact (0–10).
- **Threat:** time-varying information, such as exploit maturity.
- **Environmental:** specific system context, including requirements/mitigations.
- **Supplemental:** additional attributes that do not change the final score.

When reporting a CVSS score, record the **version, vector string, and metric groups used** such as CVSS-B, CVSS-BT, CVSS-BE, or CVSS-BTE. Do not write **CVSS 9.8** simply because a scanner displays High; compute it accurately from the vector using the calculator/specification.

**Notably:** CVSS does not automatically capture all business cost factors or an organization's remediation deadlines. A core app containing PII may require different prioritization than a public demo service even with the same Base vector.

### 14.2. EPSS Is Not Severity and Does Not Apply to Every Finding

FIRST EPSS estimates the **probability that a CVE will be exploited in the wild in the next 30 days**, published as a 0–1 value and percentile, updated daily. It is a **likelihood** signal, not severity, impact, or a triage outcome.

- EPSS 0.20 means roughly **20% predicted 30-day probability** per the model, not "20 CVSS points" or "20% of users affected".
- Low EPSS **does not prove safety**, especially for business-logic app flaws without a CVE.
- Do not infer EPSS by assigning a generic score to **CWE-89**.
- Record the **observation date** when using EPSS in decisions, as scores can change.

### 14.3. CISA KEV: Known Exploitation Signal

CISA's **Known Exploited Vulnerabilities** catalog lists CVEs with evidence of active exploitation and is an important input for prioritizing applicability checks and remediation. However:

- Increase priority only when the **CVE actually applies to a running asset/version**.
- Do not treat absence from KEV as proof that a bug is not being exploited.
- Deadlines mandated for **US federal agencies** do not automatically serve as every company's SLA; each organization must apply appropriate policies and laws.
- If there are signs of exploitation in your own infrastructure, invoke the incident process immediately rather than just changing priority.

## 15. Prioritization: Multi-Factor Decision Making

A model can include:

~~~text
PriorityDecision =
    severity_and_impact
  + exposure_and_reachability
  + exploit_activity_and_threat_signals
  + asset_and_data_criticality
  + affected_users_and_tenants
  + effective_controls_and_detection
  + uncertainty_and_response_urgency
  + business_and_regulatory_constraints
~~~

This is a **decision framework**, not a formal mathematical sum. If an organization has its own scoring model, document weights/thresholds and approvers rather than inventing an ad hoc formula.

### 15.1. Simulated Scenario Matrix

| Finding | Primary signals | Suggested action decision |
|---|---|---|
| Confirmed BOLA exposing B's data via Internet API | Data exposure and multiple tenants | Urgent handling; consider containment/incident |
| SQLi candidate from SAST, reachability unknown and admin endpoint | Unconfirmed; high impact if true | Prioritize verifying source/guard, do not auto-close |
| KEV-listed CVE in internet-facing deployed component | Known exploited + applicability | Prioritize containment/remediation per policy |
| High CVSS in test-only dependency, not packaged | Has CVE but not in runtime | Mark NOT_APPLICABLE if proven |
| ZAP Info misconfiguration on public asset | No private data | Log low/accepted per policy review |
| False positive with sufficient guard tests | Rule misinference | Tune rule/suppression with evidence |
| Real secret in public artifact | Exposure and credential impact | Urgent action, rotation/incident assessment |

**Urgency does not require exploiting to prove.** For severe risks, the security team may require temporary mitigation while verification continues.

### 15.2. Difference Between Triage Priority and Remediation Order

An **unconfirmed finding with potentially large impact** can have **verification priority = P1**; once verified as a false positive, **remediation priority** disappears. Conversely, a **confirmed** vulnerability requiring architectural changes can be mitigated immediately, then permanently fixed on a roadmap with an owner and risk sign-off.

Do not replace **verification confidence** with priority to avoid the circular trap "P1 = definitely a bug".

## 16. SLAs, Escalation, and Assignment Acknowledgment

**SLAs must be set by the organization**, depending on severity/assets and obligations. The following table is only an **illustrative internal convention**, not a requirement from OWASP/NIST/CISA:

| Handling tier | Example acknowledgment | Example verification start | Planning decision |
|---|---|---|---|
| **P0 – urgent** | Within current on-call window | Immediately, coupled with incident response if needed | Immediate containment and owner |
| **P1 – high** | Within 1 business day | Within 2 business days | Clear plan, frequent tracking |
| **P2 – medium** | Within 3 business days | Per sprint/security queue | Policy-defined due date |
| **P3 – low** | Within periodic triage cycle | Per approved schedule | Backlog tracking |
| **NEEDS_INFO** | Within ticket intake cycle | Request exact missing data | Remind/escalate when overdue |

**This is not a default production SLA.** Final remediation deadlines must be approved based on severity, risk, and organizational rules. Do not blindly apply the example SLA to learners' systems.

### 16.1. Assignment Does Not End at Clicking Assign

A quality assignment must include:

- A clear **coordinating owner** with team/responsibility named (not just a follower).
- Owner confirmation of receipt and understanding of the expected action.
- Assigned verifier or security reviewer.
- **Due date** and priority rationale.
- Escalation path if the owner is absent or scope changes.
- Safe evidence links and reproduction steps.
- Completion criteria: fix deployed + retest + no regression.
- Related dependencies/tickets.

If the owner does not respond or changes teams, the ticket remains **unowned/escalated**, not counted as "completely assigned".

### 16.2. Escalation by Situation Type

| Situation | Escalation path |
|---|---|
| Cannot identify asset owner | Platform/engineering ownership triage |
| Teams dispute responsibility | Coordinating owner + engineering manager |
| Evidence of active exploitation | SOC/incident response |
| AppSec and team disagree on validity | Independent peer review, gather more evidence |
| SLA nearing breach | Remediation owner and risk owner |
| Risk exception needed | Route to authorized risk acceptance approver |
| Broken scanner causes coverage gap | CI/platform owner, do not fake PASS |
| DAST needs to test out-of-scope endpoint | Request authorization via process; do not expand unilaterally |

## 17. Peer Review for Difficult Decisions

A **FALSE_POSITIVE**, **NOT_APPLICABLE**, **RISK_ACCEPTED**, or major severity downgrade needs a review mechanism commensurate with the risk level. For example:

1. Triager fully documents code path, runtime evidence, and guards.
2. Developer/service owner re-checks conditions and side effects.
3. Another security reviewer inspects the rationale when risk is significant.
4. If they disagree, mark **disputed** and investigate further; do not close unilaterally.
5. Final decision records reviewer, date, and version scope.
6. If assumptions change (route becomes public, guard is removed, CVE enters KEV), reopen the finding.

**AI can assist in summarizing dataflows, spotting duplicates, and suggesting tests**, but must not bulk-close findings as false positives simply because an LLM rated them "safe". Evidence and accountable people are required.

### 17.1. Time-Bounded Suppression Rules

If a rule repeatedly produces false positives:

- Record rule ID, file/symbol, or exact fingerprint.
- Record technical reason, evidence, and reviewer.
- Narrow the suppression **scope**; avoid ignoring the entire repository.
- Assign an owner and re-evaluation deadline when code/ruleset changes.
- Check that suppressions do not hide new findings with the same CWE at a different sink.
- If the tool supports dismissal states, select the proper reason (false positive, test-only, risk accepted, etc.) per tool capabilities.

**Dismissed as false positive is not the same as risk accepted.** Risk acceptance acknowledges a real issue with residual risk.

## 18. Risk Acceptance: A Governance Decision, Not a Ticket-Closing Trick

**Risk acceptance** is valid only when an organization-designated authority reviews:

- Confirmed finding and accurate description of affected assets.
- Severity and priority, potentially affected data and users.
- Reason for not fixing immediately and alternative options.
- Which **compensating controls** are deployed and verified.
- Remaining **residual risk** after mitigation.
- Owner, approver, scope, approval date, and **expiry/review date**.
- Conditions for immediate reopening (new threat signal, architecture change, control failure).
- Compliance with relevant regulations/contracts.

~~~text
Risk Acceptance Record:
  findingId: SEC-TRI-021
  verdict: CONFIRMED
  affectedService: orders-api
  acceptedScope: staging-only legacy endpoint
  riskOwner: [authorized business/security role]
  rationale: [documented, reviewed]
  compensatingControl: [deployed + verified evidence]
  expiry: [approved date]
  reopenTriggers: [conditions]
  reviewEvidence: [restricted location]
~~~

This is an **illustrative template**, not real data. Do not mark **FALSE_POSITIVE** to bypass risk approval workflows. Certain risks may **not be eligible for acceptance** under policy or law; follow the proper authority chain.

## 19. "Fixed" Criteria Must Include Deployment and Retesting

A fix can exist in several states:

~~~text
Code patch proposed
  -> unit tests pass
  -> code review approved
  -> merged to branch
  -> built into artifact
  -> deployed to affected environment
  -> same vulnerable scenario retested
  -> regression / negative cases passed
  -> issue closed with evidence
~~~

**A successful merge does not prove production is fixed.** Scanning a new branch also does not prove every runtime replica/gateway/worker is running the new version.

### 19.1. Closure Criteria by Finding Type

| Type | Must verify after fix |
|---|---|
| SQLi | Query bind parameters, taint rule/test, safe runtime fixture |
| XSS | Context-appropriate encoding/safe DOM API, browser marker does not execute |
| BOLA | A->B denied, B->A denied, own access allowed, no side effects |
| SSRF | URL registration/redirect/DNS/connect-time policy + egress deny |
| XXE | Parser hardening, external fetch blocked, internal fixtures valid |
| Authn/CSRF | Wrong credentials/tokens denied, valid workflow works |
| Secret | Remove exposure, rotate/revoke actual credential, check logs/artifacts |
| Vulnerable dependency | Update right deployed component; SBOM/runtime check |
| CORS | Untrusted origin cannot read private data in actual browser context |
| Error disclosure | No stack/PII/SQL in final response incl. gateway paths |

**Tests must include positive use cases** to avoid "fixing" by disabling valid functionality altogether.

### 19.2. Retesting Does Not Rely Solely on Scanners

If a finding was detected by Semgrep, rerun the rule after the fix, but also inspect the code and regression tests: a silent scanner could mean the rule was disabled. If ZAP reproduced BOLA, retest with **the exact account, role, resource, and build**; a single ZAP run with 0 alerts is not enough.

### 19.3. When to Reopen

Reopen if:

- The old exploitation path still works in the supposedly fixed build.
- Regression tests fail after deployment.
- The finding appears in an un-updated service or replica.
- A code refactor recreates the same vulnerability instance.
- A compensating control loses effectiveness or expires.
- New threat intelligence makes risk acceptance no longer appropriate.
- An old suppression hides another instance requiring action.

Preserve history of **closedAt, reopenedAt, fixVersion, and affectedVersion** instead of creating a disconnected new ticket, unless the root cause is genuinely a different vulnerability.

## 20. Writing Remediation Tickets with Definition of Ready/Done

### 20.1. Definition of Ready for the Receiving Team

- Primary owner and service/runtime version identified.
- Validity classification and priority level or verification plan included.
- Context and protected evidence link included.
- Clear expected/observed, safe steps, and test fixture.
- Scope of behavior needing remediation defined.
- Collaborators (platform/security/business) identified where needed.
- Deadline and escalation path specified.
- Assumptions/unknowns documented if not yet confirmed.

### 20.2. Definition of Done

- Root cause explained and appropriate change implemented.
- Fix reviewed, merged, and deployed to the **affected version/environment**.
- Test reproduces flaw before fix and passes (no longer fails) after fix.
- Positive/negative/security regression tests pass.
- No unauthorized side effects or data leaks across tested paths.
- SAST/DAST jobs succeed without silently disabling rules to "pass".
- Remaining affected paths/deployments verified or logged as coverage gaps.
- Evidence, reviewer, fix commit/deploy, and retest conclusion stored.
- Ticket closed only as **CLOSED_VERIFIED** or an authorized specific closure reason.

### 20.3. When a Comprehensive Fix Cannot Ship Immediately

You can temporarily mitigate via WAF rules, restricted permissions, feature flag off, blocked network egress, or secret rotation, provided you:

- Verify the control is actually effective at runtime.
- Document residual risk and protection scope.
- Assign an owner and mitigation expiry/re-evaluation date.
- Keep root-cause remediation open as a separate incomplete task.
- Do not describe it as "fixed" when only a temporary mitigation is in place.

## 21. Complete Triage Report Template

~~~text
Finding ID: SEC-TRI-001
Title: Possible SQL injection in order search
Service: orders-api
Environment: isolated staging
Build/commit: build-42 / abc123-test
Source alerts:
  Semgrep: rule java.sql.concat-review, scan run S-001
  CodeQL: query java/sql-injection, scan run Q-001
  ZAP: alert ID [if applicable], scan run Z-001

Scope and preconditions:
  Route: GET /api/v1/orders/search
  Test identity: viewer-A
  Fixture: order-A-test
  Security scope: staging authorization approved

Expected:
  Input treated as data; queries parameterized

Observed:
  [actual reviewed code/runtime evidence only]

Trace:
  source -> transformations -> sink -> guards
  [restricted code or sanitized HTTP evidence]

Validation:
  verdict: INVESTIGATING / CONFIRMED / FALSE_POSITIVE
  confidence: [with evidence]
  reviewer: [name/role]

Impact and priority:
  weakness: CWE candidate, not assumed CVE
  affected data and routes: [verified]
  severity rationale: [technical]
  priority rationale: [business/exposure]
  threat signals: [if applicable]

Ownership:
  coordinating owner: orders-team
  security triager: AppSec
  assigned and acknowledged at: [timestamp]

Actions:
  mitigation: [if any]
  remediation: [safe parameterized query]
  due date: [policy-approved]
  fix commit/deployment: [only after release]
  regression ID: [test ID]
  retest: [pass/fail/pending]
  closure approval: [reviewer]
~~~

This is a **template**, not a confirmed finding. If actual observations or exact versions are unavailable, enter a needs-info state rather than fabricating.

## 22. Case Study: Three Tools, One Issue or Multiple Issues?

### 22.1. Simulated Context

The **orders-api** on staging has:

~~~text
GET /api/v1/orders/search?code=TEST-01
User A1, tenant A, viewer
Backend Java/Spring + PostgreSQL
~~~

Signals:

| Source | Finding |
|---|---|
| **Semgrep** | Rule flags SQL string concatenation in `OrderService.search` |
| **CodeQL** | Taint path from request `code` to JDBC query |
| **ZAP** | On one fixture request, 500 response containing partial SQL exception |

### 22.2. Do Not Jump to Conclusions

- A 500 SQL error **could** come from other bugs; it does not prove injection.
- Semgrep's pattern might flag undeployed code.
- CodeQL's flow might miss a sanitizer/branch.
- ZAP on staging might be hitting a different build.
- Severity labels across tools may differ and be inconsistent.

### 22.3. Proper Handling Workflow

1. Ingest all three alerts, recording scan IDs and versions.
2. Verify the staging build matches the commit containing the SQL sink.
3. Link occurrences to **SEC-TRI-001** while preserving provenance.
4. Designate `orders-team` as coordinating owner and AppSec as triager.
5. Read source->sink, verify the query actually concatenates input and lacks parameterization.
6. Use a safe fixture request and DB logs/tests to check runtime within scope.
7. If confirmed, record CWE-89, data classification, and role/tenant scope.
8. Rate severity and priority by exposed data/reachability; do not add three alerts into a higher severity.
9. Assign developer to fix with bind parameters and add unit/integration regressions.
10. After merge/deploy, rerun SAST and runtime tests on the exact build.
11. Close only when code, tests, and behavior pass; if another raw query path remains, open another instance or keep unresolved.

### 22.4. When Tickets Must Be Split

If **search** uses one raw SQL query while **export worker** uses similar input in a different query, they may have **different owners, invocation paths, and impacts**. Create two instances or an epic with subtasks; do not merge into one ticket and fix only the search path.

## 23. Reading Scanner Metadata Without Confusing Risk Level with Triage State

### 23.1. Semgrep

A Semgrep finding may include **check_id, path, start/end, extra.message, extra.severity, metadata**, and other fields depending on output format. Use the fields emitted by your exact scanner version rather than assuming an invariant schema across all versions.

Items to preserve when creating a ticket:

- Rule ID and **rule version/config snapshot**.
- Git commit/branch, file path, and stable code symbol.
- Code snippet sanitized so no secrets leak.
- If a taint/dataflow rule, document **source, sink, and guard assumptions**.
- Whether full language/parser coverage ran; any exclusions.
- Whether the rule is **review-only** or an approved PR-blocking check.

A rule severity of **ERROR** does not mean the finding is **CONFIRMED** or must be P0. Rule-assigned severity is an **initial signal** for triage.

### 23.2. CodeQL and SARIF

Many CodeQL workflows export or exchange findings via **SARIF (Static Analysis Results Interchange Format)**. Useful concepts include:

| Concept | Role |
|---|---|
| Tool driver and rule ID | Indicates which query fired |
| Result message | Describes the issue |
| Physical location | File, code region |
| Related locations/code flows | Related code regions and paths if available |
| Fingerprints/partialFingerprints | Helps correlate findings across scans |
| Properties/metadata | Tool-specific info, category/severity/precision |

**SARIF is only an analysis output format**, not independent proof that a flaw is exploitable. Fingerprints aid tracking but do not exempt root-cause deduplication review.

With GitHub code scanning, **dismissals** carry reasons and history; when closing a finding as false positive or "won't fix", pick the proper tool-supported reason and document evidence. **Do not bulk-dismiss a CWE group just because a few cases were explained.**

### 23.3. ZAP

A ZAP alert includes **Risk** (Informational, Low, Medium, High), **Confidence** (False Positive, Low, Medium, High, Confirmed), URL, parameter, attack/evidence, and rule-specific technical details. The triager must verify:

- Whether the alert is **passive** or **active**, and which add-on/rule fired.
- Whether the evidence string came from test input or real configuration.
- Whether the scanner was authorized to use that method/payload and logged in properly.
- ZAP's Confidence is **tool-level confidence**, not an organizationally approved verdict.
- Independent runtime tests confirm impact; do not auto-escalate priority just because a rule reports Risk=High.

### 23.4. DAST and SAST May Disagree

| Case | Action |
|---|---|
| SAST flags, DAST does not see | Check build, reachability, authentication, guards, coverage |
| DAST flags, SAST does not see | Review gateway/runtime config, native dependencies, business logic |
| Both tools flag and evidence overlaps | Link occurrences, check shared root cause |
| SAST path valid, but WAF blocks | Record mitigation and residual risk; do not call fixed |
| ZAP flags public metadata error | Assess data classification before raising impact |
| CI reports 0 alerts due to scanner crash | SCAN_INCOMPLETE, not PASS |

## 24. Designing CI/CD Workflows for Intake and Verification

~~~mermaid
flowchart TD
    PR["Pull request / release candidate"] --> S["SAST Semgrep + CodeQL"]
    PR --> B["Unit + security regression"]
    S --> H["Scanner health + config/commit"]
    B --> H
    H --> N["Normalize + redact + dedup"]
    N --> G{"New findings?"}
    G -- "Yes" --> T["Create/update triage tickets + owners"]
    G -- "No" --> V["Verify coverage and no skipped scans"]
    T --> R["Triager validates + priority + plan"]
    R --> C{"Policy release gate"}
    V --> C
    C -- "FAIL" --> X["Block / mitigate / seek approved exception"]
    C -- "PASS" --> D["Deploy staging approved scope"]
    D --> Z["ZAP bounded DAST + scenario tests"]
    Z --> E["Correlate runtime evidence"]
    E --> F["Retest findings with fixes"]
    F --> Q{"All required checks pass?"}
    Q -- "No" --> X
    Q -- "Yes" --> Y["Release with evidence and ownership"]
~~~

**Do not use a scanner's exit code as the sole conclusion.** The pipeline should separate:

1. Whether the scanner **ran and analyzed the build**.
2. Which rules/queries were enabled, and which areas were unsupported.
3. Which findings are new, old, fixed, or untriaged.
4. Whether any confirmed vulnerability exceeds policy thresholds.
5. Whether any risk exception is approved, unexpired, and properly scoped.
6. Whether DAST has sufficient authentication/endpoint coverage and evidence.
7. Whether fix retesting ran against the right artifact/environment.

### 24.1. Reference Gate Pseudocode

~~~text
gate(run):
    if run.buildFailed:
        return INCOMPLETE("build unavailable")

    if run.semgrepFailed or run.codeqlExtractionFailed:
        return INCOMPLETE("SAST unavailable")

    if requiredDast and (run.zapFailed or not run.authVerified):
        return INCOMPLETE("DAST coverage unavailable")

    if anyConfirmedUnmitigatedBlockingRisk(run.findings):
        return FAIL("security policy violation")

    if anyExpiredRiskAcceptance(run.findings):
        return FAIL_OR_REVIEW("expired exception by policy")

    if anyNewCriticalUnreviewedFinding(run.findings):
        return REVIEW_OR_HOLD("urgent validation required")

    return PASS_FOR_DEFINED_SCOPE
~~~

**This is a pseudo workflow, not a ready-to-use CI script.** Definitions of **blocking thresholds, policy exceptions, mandatory scans, and deployment limits** must be approved by the organization. Notably, do not block the whole system indefinitely due to a transient scanner failure if a valid exception process exists; however, do not mark that check as PASS.

### 24.2. Preventing "Closing Alerts to Make the Pipeline Green"

Reject practices such as:

- Deleting rules or ignoring whole directories without review.
- Marking real bugs as **FALSE_POSITIVE** to lower alert counts.
- Changing severity without documented rationale.
- Skipping failing unit tests instead of fixing.
- Running ZAP unauthenticated and declaring DAST clean.
- Scanning a fix branch while deploying another branch.
- Creating unowned tickets and treating the risk as handled.
- Self-accepting risk on behalf of an authorized approver.
- Setting remediation state to CLOSED right after merge before deploy/retest.

## 25. Triage Queues and Prioritizing Verification Work

A good queue is not strictly FIFO. It can be tiered:

- **Urgent incident/active exploit indicators:** immediately route to on-call/incident.
- **High-impact unverified findings:** verify early because consequences if true are severe.
- **Known exploited applicable CVEs:** prioritize confirming version/deployment and mitigation plan.
- **Fresh high-confidence SAST/DAST findings:** process per owner and SLA.
- **Repeat alerts from confirmed bugs:** link to canonical issue; do not create duplicate backlog.
- **No-owner findings:** escalate in parallel; do not wait indefinitely.
- **Older low-risk findings:** review on schedule; do not hide from dashboards.
- **Scanner health/coverage gaps:** create independent scanner operations tickets.

### 25.1. Triage Backlog Needs Two "Ages"

- **Alert age:** time since first detection.
- **Owner/verification latency:** time unassigned or without a verdict.

A 60-day-old ticket does not automatically become Critical, but **latency from lacking an owner** must be measured and escalated. When a new CVE enters KEV or business data changes, re-evaluate priority immediately rather than waiting for a regular cycle.

### 25.2. Do Not Prioritize Purely by Finding Volume

A module with 200 INFO warnings may pose less risk than an API with **one confirmed BOLA** exposing customer data. The goal is not "close the most alerts", but **reduce real risk, improve coverage, and prevent root-cause recurrence**.

## 26. Metrics for Tracking the Finding Triage Process

| Metric | How to read | Pitfall to avoid |
|---|---|---|
| **Time to assign** | From intake to owner acknowledgment | Auto-assigning tickets to an unread inbox |
| **Time to validate** | From intake to evidence-backed verdict | Speeding up via auto false-positives |
| **Confirmed findings open** | Unresolved real risks | Counting risk-accepted items as fixed |
| **False positive rate** | Ratio of genuinely wrong alerts after review | Unrepresentative sample, missing verification |
| **Duplicate ratio** | Alerts merged by substantiated root cause | Auto-merging masking distinct instances |
| **Time to mitigate** | Until compensating control is verified | Mitigation is not a root fix |
| **Time to remediate** | Until fix is deployed/verified | Closing on merge to inflate metrics |
| **Reopen rate** | Ratio of fixes failing retest or recurring | Depends on coverage/retest rigor |
| **Overdue confirmed risks** | Vulnerabilities past policy deadline | Applying identical SLAs to all assets |
| **Scanner health/coverage** | Tool success, supported paths, auth roles | 0 alerts after a failed scan |
| **Evidence completeness** | Tickets with build, steps, expected/observed | Metadata present, impact missing |
| **Owner acknowledgment rate** | Tickets acknowledged by owner on time | Auto-acknowledgment |
| **Accepted-risk expiry rate** | Exceptions still valid/reviewed | Permanent ownerless exceptions |

### 26.1. Formulas Grounded in Exact Denominators

~~~text
AssignmentWithinSLO =
    count(findings acknowledged within approved owner SLO)
    -------------------------------------------------------
    count(findings requiring assignment in that time window)

VerificationCompleteness =
    count(findings with reviewed verdict and evidence)
    -------------------------------------------------
    count(findings requiring verification)

ScannerCoverage =
    count(required scanner/test jobs successfully executed)
    -------------------------------------------------------
    count(required jobs in scoped pipeline)
~~~

**Every denominator must be explained.** Do not misleadingly lump **OUT_OF_SCOPE** or **NOT_APPLICABLE** cases into "verified vulnerabilities"; track them under separate metrics.

### 26.2. Simulated Dashboard Example

~~~text
Period: demo sprint 1
Intake: 30 raw alerts
  8 linked to existing canonical issues
  4 false positives with reviewed evidence
  2 scanner incomplete / missing context
  6 confirmed findings
  10 still investigating

Owner status:
  24 have acknowledged coordinating owner
  6 awaiting assignment/escalation

Remediation:
  2 confirmed fixes deployed and retested
  1 temporarily mitigated, not root-fixed
  3 planned/in progress
~~~

**Do not treat these synthetic numbers as benchmarks.** In practice, dashboards must display **raw occurrences and canonical findings** separately to prevent double counting.

## 27. Controlling Changes to Severity, Owner, and Verdict

Every change can skew reports and release gates, so it requires:

1. **Who** made the change and with what authorization.
2. **From which value to which value**, and timestamp.
3. **Why** new grounds support the change.
4. **Evidence link** or policy exception.
5. **Reviewer/approver** when moving from confirmed to false positive or downgrading risk.
6. **Which scan runs, deployments, and services** are affected.
7. **Escalation/notification** to relevant teams.
8. **Ability to revert/reopen** when evidence changes.

**Status suppressions hidden from the audit log must not be permitted.** A rule-pack change also requires versioning and rule regression tests.

### 27.1. User-Reported Bugs and Team Objections

If the service team claims "not exploitable" while AppSec has not seen proof:

- Request the **specific protective conditions** (authorization, configuration, transactions, egress, parameterization).
- Check **all paths** through the guard, not just the happy path.
- Reproduce using the right fixture/role.
- Use peer review for high-risk findings.
- Do not assume "security is right because the scanner said so" or "the developer is right because they know the code".
- Record the decision with reviewer and remaining unknowns.

## 28. Common Pitfalls in Intake and Verification

| Pitfall | Consequence | Remedy |
|---|---|---|
| Counting every alert as a vulnerability | Bloated backlog, duplicated work | Correlate occurrences/instances |
| Merging all alerts with the same CWE | Masks bugs across multiple sinks | Review root cause and affected asset |
| Relying solely on scanner severity | Skewed prioritization | Severity + exposure + threat + business |
| Auto-downgrading High because DAST didn't reproduce | May lack role/feature/worker | Mark INCONCLUSIVE, check preconditions |
| Treating 403 as PASS for writes | DB may have committed | Assert side effects |
| Dismissing false positive because WAF is enabled | Root vulnerability may still exist | Record mitigated and residual risk |
| Leaving tickets unowned | Nobody fixes or retests | Escalation and coordinating owner |
| Assigning last committer as owner | Wrong deployment accountability | Service catalog/on-call mapping |
| Closing right on PR merge | Runtime not yet updated | Deploy + retest |
| Scanner crashes yet gate stays green | False coverage | SCAN_INCOMPLETE |
| Accepting risk without expiry | Permanent exceptions | Approval, expiry, review |
| Pasting tokens/PII into tickets | Creates a new security incident | Redact + restricted evidence |
| Equating EPSS with CVSS | Misinterprets likelihood/severity | Record definitions and versions |
| Treating CWE as CVE | Wrong catalog classification | Separate weakness class vs. identifier |
| CVE in KEV though package not deployed | Misprioritized work | Check applicability |
| Running active scan out of scope | Unauthorized impact | Scope + approval + test lab |
| Skipping positive baseline | Negative tests 401 falsely pass | Use two identities/fixtures |
| Overly broad rule suppression | Hides new bugs | Narrow scope, owner, review date |
| Auto-closing findings based on AI output | Severe false negatives | Human approval + evidence |

## 29. Scenario Exercises and Solutions

### Scenario A — Three Scanners Flag the Same SQL Sink

**Situation:** Semgrep and CodeQL flag the same SQL-concatenating function, and ZAP sees an SQL error on the corresponding endpoint.

**Answer:** Check that they refer to the same build and flow. They can be merged into **one canonical vulnerability instance** with three occurrences while retaining full provenance; do not treat three alerts as raising the severity higher.

### Scenario B — Finding Without an Owner

**Situation:** The old team disbanded; a code owner still exists, but production is run by another team.

**Answer:** Check the service catalog/deployment and assign the coordinating owner responsible for production, escalating to the engineering manager if unclear. Do not auto-assign the last committer.

### Scenario C — DAST Does Not Reproduce SAST-Reported XSS

**Situation:** ZAP used a guest session, while the XSS only occurs in an admin workflow.

**Answer:** The test lacked preconditions. Mark **INCONCLUSIVE/COVERAGE_GAP**, not false positive; design a test with a synthetic admin account if authorized.

### Scenario D — BOLA Returns 403, Yet B's Data Changed

**Situation:** User A sends PATCH for B; the API returns 403, yet the event queue still receives an update job for B.

**Answer:** **CONFIRMED unauthorized side effect** if policy forbids it and ownership is verified. Prioritize by impact, fix guard ordering, and retest DB/queue.

### Scenario E — Rule Flags a URL Parameter as SSRF

**Situation:** An HTTP client fetches URLs from the DB, while the egress proxy allows only an exact test sink and does not follow redirects.

**Answer:** Assess risk: the code path may be vulnerable-by-design yet have effective compensating controls. Document mitigation evidence; do not auto-mark false positive or claim the source is safe across all deployments.

### Scenario F — High-CVSS CVE in a Test Dependency

**Situation:** The vulnerable library is used only in the test runner and is absent from the production artifact.

**Answer:** Verify SBOM/build/deploy. If genuinely inapplicable to production, mark **NOT_APPLICABLE** for that deployment, while still checking test-infrastructure security where relevant.

### Scenario G — Low EPSS on an In-House BOLA

**Situation:** A team lead asks for the EPSS score of a custom BOLA bug that has no CVE.

**Answer:** EPSS is a model for **CVEs**; there is no automatic EPSS score for a CWE or logic bug without a CVE. Evaluate by impact/reachability/asset and policy.

### Scenario H — Finding Has a Merged Fix

**Situation:** A developer merges a patch and the PR scanner turns green, but staging/prod still run the old build.

**Answer:** Keep as **FIX_MERGED**; do not close. After deploying the exact artifact, independent retesting advances it to CLOSED_VERIFIED.

### Scenario I — Team Accepts Risk via Comment

**Situation:** A developer comments "won't fix" without a risk owner or expiry.

**Answer:** Not a valid risk acceptance. Require authorized approval, scope, residual risk, compensating controls, and a review date.

### Scenario J — ZAP High Confidence

**Situation:** ZAP assigns High confidence to an error disclosure on a demo documentation page.

**Answer:** Tool-level high confidence does not automatically become a confirmed vulnerability. Inspect public content and determine whether it is a literal tutorial or a live error.

### Scenario K — Scan Produces Zero Alerts

**Situation:** CodeQL database extraction failed, yet the CI job stayed green because of `continue-on-error`.

**Answer:** **SCAN_INCOMPLETE**; fix the pipeline and do not report "CodeQL 0 findings".

### Scenario L — Severe Flaw Lacking Sufficient Evidence

**Situation:** SAST suspects a cross-tenant data leak, but no tenant B fixture exists yet.

**Answer:** Assign **high verification priority**, create an approved fixture, with an owner and deadline. Do not prematurely mark a fake CONFIRMED or FALSE_POSITIVE.

### Scenario M — Security and Dev Disagree

**Situation:** AppSec sees an XSS path; dev claims template auto-escaping already handles it.

**Answer:** Inspect the exact output context, template API, and rendered browser output; use a benign marker, conduct peer review, and store evidence. Do not resolve by voting based on job title.

### Scenario N — Fixing a Shared Helper

**Situation:** A shared SQL helper was fixed, but one service still uses an older library version.

**Answer:** Check every consuming service and deployed artifact; do not close the group until all affected instances pass retest or have approved exceptions.

### Scenario O — Triage Uncovers Signs of Real Data Access

**Situation:** While analyzing a bug report, production logs show an unknown account read unauthorized invoices.

**Answer:** Transition immediately to **incident response** per policy and preserve evidence. Still open a vulnerability root-cause ticket, but do not continue testing/exploiting production.

## 30. Self-Assessment Questions

**Question 1.** How does an alert differ from a confirmed vulnerability?

**Answer:** An alert is a signal; a confirmed vulnerability has sufficient evidence within context and policy.

**Question 2.** Why must severity and priority be separated?

**Answer:** Severity evaluates technical impact; priority weighs reachability, threat, asset, urgency, and resources per policy.

**Question 3.** Can findings be merged solely because they share a CWE?

**Answer:** No; you must verify the same vulnerability instance or root cause.

**Question 4.** When is an assignment considered complete?

**Answer:** When a coordinating owner acknowledges receipt, scope, next action, deadline, and escalation path.

**Question 5.** Does a CodeQL trace by itself prove exploitability?

**Answer:** No; you must check reachable paths, guards, and runtime context.

**Question 6.** Does ZAP Risk=High mean the triage verdict is CONFIRMED?

**Answer:** No. Risk and Confidence are distinct, and verdicts require evidence.

**Question 7.** Why is a positive baseline needed for negative authorization tests?

**Answer:** To prove the right session/resource exists, avoiding false PASS results when all requests fail with 401/404.

**Question 8.** What does EPSS measure?

**Answer:** Forecasted probability that a CVE will be exploited in the wild in the next 30 days under the FIRST model.

**Question 9.** How does CWE differ from CVE?

**Answer:** CWE is a weakness category; CVE is a specific disclosed vulnerability identifier.

**Question 10.** Is a merged fix enough to close a finding?

**Answer:** Not yet; the right version must be deployed and retested within scope.

**Question 11.** Is risk acceptance a false positive?

**Answer:** No; it confirms a real risk and accepts it with authority, rationale, expiry, and residual risk.

**Question 12.** Can a scanner that failed to run in a green pipeline count as 0 findings?

**Answer:** No. That is scan incomplete or a coverage gap.

**Question 13.** When must the incident process take precedence?

**Answer:** When there are indicators of actual exploitation/compromise or live secret exposure, per response policy.

**Question 14.** How must a triage ticket protect evidence?

**Answer:** Redact tokens/PII, use restricted links, record versions and timestamps, and log reviewers.

**Question 15.** After a false-positive dismissal, what should happen if the ruleset or code changes?

**Answer:** Review the suppression, evidence, and assumptions; reopen if they no longer hold.

## 31. Intake, Assignment, and Verification Checklist

- [ ] Identify exact module, service, repository/deploy, build, commit, and environment.
- [ ] Confirm Semgrep/CodeQL/ZAP jobs succeeded; capture scan ID and ruleset.
- [ ] Record tool version, query/rule ID, source location, or URL/method/parameter.
- [ ] Never infer 0 alerts as safe when coverage is missing.
- [ ] Protect raw evidence; never paste secrets/PII into public tickets.
- [ ] Treat raw reports as untrusted data; do not blindly execute payloads.
- [ ] Normalize weakness candidate, severity, confidence, and status separately.
- [ ] Check whether similar symptoms share the same root cause.
- [ ] Link all duplicates to a canonical issue without deleting scan provenance.
- [ ] Assign **one coordinating owner** who genuinely takes accountability.
- [ ] Ownership covers service/runtime owner, code maintainer, and security triager.
- [ ] If unowned, assign an escalation owner and timebox.
- [ ] Document clear reproduction steps, preconditions, expected, and observed.
- [ ] Include positive baselines for negative authorization tests.
- [ ] Verify SAST source->sink->guard on the matching build.
- [ ] Verify DAST request/response/session/role/tenant and side effects.
- [ ] Never use destructive payloads against real data or scan out of scope.
- [ ] False-positive verdicts include evidence, reviewer, and bounded suppression.
- [ ] Inconclusive/needs-info items have an assignee and next step.
- [ ] Use CWE/CVE/CVSS/EPSS/KEV per their exact definitions and applicability.
- [ ] Separate severity, confidence, verification priority, and remediation priority.
- [ ] Apply SLAs/triage deadlines strictly per organizational policy.
- [ ] Risk acceptances include approver, scope, residual risk, expiry, and triggers.
- [ ] Fixes include root-cause correction and regression tests.
- [ ] Verify deployed version matches the affected asset, not merely merged.
- [ ] Independent retest ran on the exact build and scenario.
- [ ] No unauthorized side effects and positive use cases still work.
- [ ] CI/CD gates distinguish FAIL, REVIEW, INCOMPLETE, PASS, and exceptions.
- [ ] Closing a finding includes evidence and history, with reopen support.
- [ ] Track scanner health, time to assign, time to validate, and unresolved risks.
- [ ] If incident indicators appear, use the IR process instead of normal backlog.

## References

- [NIST SP 800-218 — Secure Software Development Framework (SSDF) 1.1](https://csrc.nist.gov/pubs/sp/800/218/final) — **Respond to Vulnerabilities** practices and SDLC-aligned response workflows.
- [NIST NCCoE — Mapping SSDF to DevSecOps](https://pages.nist.gov/nccoe-devsecops/mapping-ssdf.html) — RV.1 identify/confirm, RV.2 assess/prioritize/remediate, RV.3 analyze root cause.
- [OWASP DSOMM — Simple false positive treatment](https://dsomm.owasp.org/activity-description?activityName=Simple+false+positive+treatment&dimension=Test+and+Verification&level=1&subDimension=Consolidation&uuid=c1acc8af-312e-4503-a817-a26220c993a0) — false positive triage and decision documentation.
- [FIRST — CVSS v4.0 Specification](https://www.first.org/cvss/v4.0/specification-document) — Base, Threat, Environmental, Supplemental, and vectors.
- [FIRST — CVSS v4.0 User Guide](https://www.first.org/cvss/v4.0/user-guide.html) — applying metrics in context.
- [FIRST — Exploit Prediction Scoring System (EPSS)](https://www.first.org/epss/) — 30-day CVE exploitation probability forecast.
- [CISA — Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) — CVEs with confirmed active exploitation.
- [MITRE CWE](https://cwe.mitre.org/) — catalog of weakness types.
- [CVE Program](https://www.cve.org/) — disclosed vulnerability identifiers.
- [OWASP ZAP — Alerts](https://www.zaproxy.org/docs/desktop/start/features/alerts/) — Risk/Confidence, evidence, and alert fields.
- [OWASP ZAP — Alert Details](https://www.zaproxy.org/docs/alerts/) — rule IDs, passive/active scope.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/) — defining scope, jobs, and scan state.
- [Semgrep Documentation](https://semgrep.dev/docs/) — SAST/rules/triage results.
- [CodeQL Documentation](https://codeql.github.com/docs/) — data-flow, queries, and findings.
- [GitHub — Resolving code scanning alerts](https://docs.github.com/en/code-security/how-tos/manage-security-alerts/manage-code-scanning-alerts/resolve-alerts) — dismissal reasons and audit trails.
- [SARIF Specification — OASIS](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — static analysis results interchange format.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — security testing planning and evidence.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — deny by default and server-side authorization.

**Key takeaway:** **Intake** ensures alerts carry provenance, version, and evidence; **assignment** establishes an accountable owner, deadline, and escalation path; **verification** cross-checks sources, sinks, guards, runtime behavior, and policy before assigning a verdict. Do not conflate **confidence, severity, and priority**, do not delete evidence during deduplication, do not call temporary mitigations a fix, and do not close immediately after merge. An effective process uses **Semgrep/CodeQL** as code-analysis signals and **ZAP/integration tests** to prove behavior in authorized environments, then tracks fixes, deployments, independent retesting, and CI/CD quality gates with auditable states.
