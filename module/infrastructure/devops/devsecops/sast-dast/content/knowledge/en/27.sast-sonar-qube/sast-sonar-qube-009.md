# Managing Exceptions and Verifying Capabilities by Version or License

A DevSecOps team may connect **SonarQube** to a pipeline, watch the quality gate turn green after several issues are marked **Accepted** or **False positive**, and conclude the project is safe. That conclusion can fail in two ways: **Accepted** remains an acknowledged yet unfixed flaw; **False positive** applies only when the analysis rule genuinely misjudged the code. Similarly, seeing a button or guide for a feature in SonarQube's UI does not mean your current instance license grants entitlement to use it.

This lesson belongs to the **SAST with SonarQube** chapter of module **DEVSECOPS_SAST_DAST**, covering **"Managing Exceptions and Verifying Capabilities by Version or License"**. The module aims to separate **SAST/DAST**, verify alerts, understand **Semgrep, CodeQL, and ZAP**, and integrate checks into **CI/CD**. Here we focus on how to **decide, record, approve, track, and re-verify exceptions** in SonarQube; and then verify exact **product/edition/version/license/add-on/configuration** before making any feature a mandatory pipeline gate.

Examples and reference paths prioritize **SonarQube Server 2026.1 LTA** alongside **SonarQube Community Build** docs and official feature comparison tables. Features, edition names, UI paths, defaults, and permissions may change in other releases. **Never infer a specific instance's license from this lesson:** operators must inspect with granted permissions and save evidence from the running instance.

**After this lesson, you can:**

- Distinguish **issue**, **Security Hotspot**, **external issue**, and **dependency risk** (if add-on exists) so workflows are never mixed up.
- Explain and accurately use the **Open, Accepted, False positive, Fixed** lifecycle; recognize **In sandbox** on versions with that feature configured.
- Distinguish Security Hotspot **To review, Acknowledged, Fixed, Safe** from security vulnerability issues.
- Design an **exception policy**: technical basis, owner, approver, impact, expiry, compensating controls, and re-testing upon code/rule/version changes.
- Know when to mark an issue vs use **Quality Profile**, **Analysis Scope**, **rule+path exclusions**, or **NOSONAR**, and why overly broad exclusions cause false negatives.
- Determine which capabilities belong to **SonarQube Community Build**, **SonarQube Server Developer/Enterprise/Data Center**, **SonarQube Cloud**, or the **Advanced Security add-on** via version-matched docs and smoke tests.
- Check actual licenses via **Administration → Configuration → License Manager**, including **edition, entitlements, LOC limit, expiry, and additional features**.
- Design CI/CD to distinguish **quality gate PASS**, **scan FAILED/INCOMPLETE**, **approved waivers**, and **unfixed vulnerabilities**.
- Correlate SonarQube with Semgrep/CodeQL and use ZAP/integration tests to verify runtime-facing alerts.

> **Safety boundary:** Inspect only authorized source, scan logs, and instances. Never record license keys, tokens, passwords, secret-bearing source snippets, or customer data in public wikis/tickets. Never forge licenses, inflate LOC quotas, force unlicensed features, or disable security rules to make pipelines green. Commands and configs are examples that must be adapted in a sandbox before real use.

## 1. Why are exceptions part of security, not just a UI action?

SonarQube scans code and detects issues according to **rules, language analyzers, Quality Profiles, and analysis scope**. Not every finding is an exploitable vulnerability, yet not every finding a team calls "noise" is wrong. Deciding **not to fix** an issue may stem from:

- **Technical false positive:** rule misread API/guard/dataflow or code context.
- **Risk acceptance:** valid finding, yet an authorized party permits deferring/not fixing under specific conditions.
- **Security Hotspot review:** code snippet needs evaluation, not necessarily a vulnerability.
- **Out of scope:** generated files, undeployed vendor code, or resources outside audit scope.
- **Compensating controls:** egress deny, gateway validation, feature flags, network isolation, or low privileges mitigate risk.
- **Duplicate:** multiple tools report the same root cause while provenance must be preserved.
- **Scanner/analysis problem:** unparsed files, skipped builds, disabled rules, or unmet licenses; this is **INCOMPLETE**, not an exception.
- **Feature unavailable:** edition/license lacks the workflow; choose compensating checks rather than claiming "tested".

Changing an issue's status can alter **ratings/quality gates** without modifying a single line of code. Therefore exceptions are **governed decisions** requiring authorized approvers, recorded evidence, and lifecycles.

### 1.1. Distinguish three questions

| Question | Required evidence | Example |
|---|---|---|
| **Did SonarQube detect accurately?** | Rule, trace, code/guards, framework semantics | SQL string actually binds via `PreparedStatement` |
| **If accurate, is risk accepted?** | Impact, exposure, owner, compensating controls, approval | Deprecated endpoint temporarily kept, egress blocked |
| **Can the tool verify this case?** | Product/edition/version/license, active rules, coverage | Scan lacked taint rules or PR features |

Answering one question wrongly usually causes the wrong exception decision.

## 2. SonarQube's place in SAST/DAST and CI/CD

~~~mermaid
flowchart LR
    CODE["Source / build / tests"] --> SQ["SonarQube SAST + code quality"]
    SQ --> ISSUE["Issue + Security Hotspot"]
    CODE --> SC["Complementary Semgrep / CodeQL"]
    SC --> ISSUE
    APP["App running in sandbox"] --> ZAP["ZAP DAST + security tests"]
    ZAP --> TRIAGE["Runtime evidence"]
    ISSUE --> REVIEW["Triage + exception governance"]
    TRIAGE --> REVIEW
    REVIEW --> GATE["Quality gate + independent policy"]
    GATE --> PIPE["CI/CD merge/release decision"]
~~~

- **SonarQube:** static code analysis, quality issues, security issues/hotspots, Quality Profiles, and Quality Gates; scope varies by engine/version/license.
- **Semgrep/CodeQL:** complementary SAST via pattern/taint/dataflow queries. Results can feed a unified report without automatically syncing statuses back and forth.
- **ZAP:** DAST sending requests to running apps; requires scope, auth, synthetic data, and side-effect controls.
- **Security integration tests:** verify tenant permissions, state transitions, or business logic difficult for generic SAST/DAST rules to prove.

**A green SonarQube quality gate neither proves ZAP scanned the right APIs nor that all Semgrep/CodeQL alerts were fixed.** Release policies must define all mandatory check layers explicitly.

## 3. Product identification: which SonarQube is being discussed?

The name **SonarQube** in docs, meetings, or screenshots can refer to different products and plans.

| Product | Deployment and licensing | Record before concluding |
|---|---|---|
| **SonarQube Community Build** | Self-hosted/community edition, separate docs | Current release/build; Community Build feature table |
| **SonarQube Server** | Self-managed, commercial editions **Developer, Enterprise, Data Center** | Server version, edition, LOC, activation, add-ons |
| **SonarQube Cloud** | SaaS, plans differ from Server, org-level entitlements | Plan, region, org settings, Cloud docs |
| **SonarQube for IDE** | IDE plugin (formerly SonarLint) | Extension version, connected mode, server sync |

**Never infer Server entitlements from Cloud pricing**, never use SonarQube 9.x posts to conclude on Community Build 2026, and never assume "SonarQube Enterprise" means the org purchased the **Advanced Security add-on**.

### 3.1. Identification record before testing features

~~~yaml
# Illustrative governance record; not a SonarQube API response.
product: SonarQube Server
version: "2026.1 LTA"
edition: "Enterprise"
licenseType: "evaluation"          # Simulated, not real entitlement
licenseExpiry: "YYYY-MM-DD"
licensedLOC: "record-from-admin"
actualLOC: "record-from-admin"
additionalEntitlements:
  advancedSecurity: "CHECK_ACTUAL_LICENSE"
instanceMode: "MQR-or-Standard"
projectKey: "orders-api"
sourceCommit: "record-SHA"
requiredCapability: "PR analysis and approved security rules"
evidenceOwner: "platform-security"
~~~

All sample values are **placeholders**. Never store or share license keys. For SonarQube Cloud, do not assume license pages and editions match Server.

## 4. Issues, Security Hotspots, and dependency risks are not one type

An **Issue** is an analysis finding violating a rule; type names and severities depend on **instance mode**. A **Security Hotspot** is sensitive code needing human review to decide next steps. With the **Advanced Security** add-on, teams may also see **Dependency Risks** from SCA, carrying its own workflow.

| Object | Meaning | Common statuses | Do NOT conclude |
|---|---|---|---|
| **Security issue/vulnerability** | Tool flagged a security problem per rule | Open, Accepted, False positive, Fixed, possibly In sandbox | "High" proves exploitability itself |
| **Bug / reliability issue** | Flaw likely causing wrong behavior | Issue statuses | Automatically a CVE |
| **Code smell / maintainability** | Maintainability issue | Issue statuses | Automatically a vulnerability |
| **Security Hotspot** | Code snippet needing security review | To review, Acknowledged, Fixed, Safe | Not a confirmed vulnerability |
| **External issue** | Result imported into SonarQube from another tool | Handled in SonarQube per support | Status automatically syncs back to origin tool |
| **Dependency risk / SCA** | Package/version/license risk when entitled | Separate workflow | Automatically SAST source-to-sink |

Example: a cookie lacking `Secure` can be a **Security Hotspot** requiring checks of HTTP/HTTPS usage and edge layers. Raw SQL concatenation from untrusted input can create a **Security issue** needing fixes; verify via dataflow reading and integration tests. Library dependency CVEs differ fundamentally from raw SQL in first-party source.

### 4.1. Standard Experience and MQR differ in naming

**Standard Experience** typically shows **Bug / Vulnerability / Code Smell** with severities **Blocker, Critical, Major, Minor, Info**. **Multi-Quality Rule (MQR) mode** shows impacts across **Security, Reliability, Maintainability** on scales like **Blocker, High, Medium, Low, Info**. One rule can impact multiple software qualities.

When capturing evidence or automating API/report filters, record **instance mode and metric keys**. Never compare Standard "Critical" directly against MQR "High" without a policy-approved mapping.

### 4.2. Hotspot review priority differs from vulnerability severity

Security Hotspots carry a **review priority** to order inspection, not asserting confirmed flaw severity. A high-priority hotspot needs prompt review, yet has not proven a high CVSS or exploitability.

## 5. Issue lifecycle: Open, Accepted, False positive, Fixed

Per SonarQube Server 2026.1 LTA docs, core statuses:

| Status | Created/changed by | Technical meaning | Impact on reports/gates |
|---|---|---|---|
| **Open** | Created by scan or reopened by reviewer | Issue still needs handling | Usually counts in metrics/gates per config |
| **Accepted** | Authorized user accepts | Acknowledged issue, deferred/unfixed | Excluded from corresponding ratings/quality reports |
| **False positive** | Authorized user proves analyzer erred | Finding invalid in context | Excluded from corresponding ratings/quality reports |
| **Fixed** | Auto-set by SonarQube after analysis no longer sees issue | Analyzer no longer detects issue | Verify real reason before confirming proper fix |
| **In sandbox** | Auto-set if Sandbox enabled and update issue matches rule | Held for triage to avoid sudden gate flips | Excluded from measures/gates while in sandbox |

**Accepted does not mean Fixed. False positive is not risk acceptance.** An issue auto-marked **Fixed** because the analyzer stopped seeing it is insufficient proof by itself, since code/rules/analysis scope may have changed.

### 5.1. Issue status decision diagram

~~~mermaid
flowchart TD
    NEW["New finding: Open"] --> REVIEW{"Independent technical review"}
    REVIEW -- "Analyzer mistaken" --> FP["False positive + reason"]
    REVIEW -- "Valid, remediation implemented" --> CODE["Fix code + tests"]
    CODE --> SCAN["Rescan exact build"]
    SCAN --> FIX["Fixed if not detected"]
    REVIEW -- "Valid, defer with approval" --> ACC["Accepted + external waiver record"]
    REVIEW -- "Inconclusive" --> OPEN["Remain Open; request evidence"]
    FP --> REOPEN["Reopen if context/rules change"]
    ACC --> REOPEN
    REOPEN --> REVIEW
~~~

### 5.2. Why can Accepted create artificially clean metrics?

SonarQube excludes Accepted issues from certain ratings/quality measures; moving 20 real issues to Accepted can turn a project's quality gate green **without changing a single line of code**. Organizations must govern Accepted externally: review deadlines, approvers, residual risk, affected systems, and re-check schedules.

### 5.3. "False positive" requires refuting evidence

For example, a rule warns of SQLi because `userInput` reaches `executeQuery`, yet real code uses **PreparedStatement** without concatenating values into the SQL template. Verify overload/type, parameter binding, framework semantics, and code paths. Mark False positive only when detection is genuinely mistaken.

### 5.4. Fixed via rescan must be explained

If an issue auto-transitions to Fixed because a file was excluded, a rule was disabled, a dependency analyzer failed to parse, or source code moved, that is not necessarily remediation. Close tickets only after **diff review + scanner health + regression tests** on the right build/source version.

## 6. Dedicated lifecycle of Security Hotspots

Never use **False positive/Accepted** menus from security issues to decide Security Hotspots. SonarQube Server 2026.1 describes statuses:

| Status | Meaning | Action |
|---|---|---|
| **To review** | Not yet thoroughly security-reviewed | Assign reviewer and inspect context/risk |
| **Acknowledged** | Reviewed yet decision or fix still pending | Track owner/deadline; not safe by default |
| **Fixed** | Reviewer applied a fix | Inspect source diff and rerun |
| **Safe** | Reviewed, concluded no code change needed given context/protections | Record evidence of controls and scope |

A hotspot can be **Safe** because stronger protections already hold; it should not be treated as "a misfiring rule". If risk posture changes, re-review.

### 6.1. Hotspot reviewed rating has limits

Statuses **Acknowledged, Fixed, Safe** count as "reviewed" in the Security Hotspots Reviewed metric. Thus **100% reviewed** proves hotspots went through the workflow, **not** that 100% of sensitive code was fixed; **Acknowledged** can still hold pending work.

### 6.2. Review workflow per SonarQube

1. Read **What's the risk?** for the hotspot rule.
2. Check **Assess the risk / Ask Yourself Whether** for applicability conditions.
3. Read **How can I fix it?** and recommended mitigations.
4. Inspect code/config/deployment on the exact commit and environment.
5. If fix needed, create PR and security tests.
6. If contextually safe, document controls/evidence and mark Safe.
7. If work in progress, use Acknowledged with owner and due date.
8. After framework/gateway/ruleset upgrades, re-verify Safe hotspots.

**Hotspot Safe must never be a "bulk security skip button".** Reviewers need authority and evidence.

## 7. Action permissions: separate finder, reviewer, and approver

SonarQube Server defines project permissions such as **Browse Project**, **See Source Code**, **Administer Issues**, **Administer Security Hotspots**, **Execute Analysis**, and **Administer Project**. For private projects, Browse/See Source rights are needed to inspect code details.

| Workflow role | Typical required permissions | Must NOT unilaterally do |
|---|---|---|
| Developer | Browse, view issues, fix code, run scans per policy | Self-accept critical risks without authority |
| AppSec reviewer | Browse, code access, triage delegation | Disable entire quality gates or licenses |
| Administer Issues | Can **Accept**, **False positive**, and reopen issues in UI | Does not equal authority to accept all org risks |
| Administer Security Hotspots | Change hotspot statuses | Does not equal Administer System |
| Project admin | Configure Quality Profiles/Analysis Scope per permissions | Should not bypass reviews just because UI allows it |
| System/license admin | View/manage edition/license and instance settings | Never publish license keys or secrets |
| Risk owner/approver | Decide per approved governance | Need not be the person clicking SonarQube UI |

### 7.1. Separation of duties

For issues impacting customer data or high privileges, recommend:

- Developer explains code and proposed mitigations.
- AppSec confirms true/false positive, risk level, and exposure.
- Authorized risk owner approves exceptions and expiries.
- User with `Administer Issues` updates UI status.
- Peer reviewers or auditors can inspect activity/evidence.

Holding a **UI permission** does not automatically confer **business approval authority** to Accept every vulnerability.

### 7.2. Auditing status changes

SonarQube stores **Activity/comments**, while waiver governance often requires dedicated tickets/risk registers, webhooks/APIs, and edition-specific audit logs. Never assume every status change sits in an immutable audit log; maintain external records with appropriate access controls if org policy requires.

## 8. Exception policy: click UI buttons only after classification decisions

Recommended operational taxonomy independent of UI statuses:

| Internal classification | SonarQube action | Criteria |
|---|---|---|
| **CONFIRMED_NEEDS_FIX** | Keep Open | Substantiated code/security impact |
| **CONFIRMED_FIXED** | Fix code, rescan → Fixed | Regression evidence exists |
| **FALSE_POSITIVE_VERIFIED** | False positive | Analyzer wrong, clear evidence |
| **RISK_ACCEPTED_TEMPORARY** | Accepted + external waiver ticket | Real risk, approval/expiry/controls |
| **RISK_ACCEPTED_PERMANENT_REVIEWABLE** | Accepted + long-term decision with review cadence | Does not mean never re-evaluated |
| **HOTSPOT_SAFE_VERIFIED** | Hotspot Safe | Full contextual review |
| **HOTSPOT_PENDING** | Hotspot Acknowledged/To review | Work remains, owner assigned |
| **OUT_OF_SCOPE_BY_DESIGN** | May adjust scope post-approval | File/artifact genuinely outside scan/deploy |
| **SCANNER_INCOMPLETE** | Never suppress issue; fix scanning | Insufficient evidence |
| **DUPLICATE_CROSS_TOOL** | Record correlation in ticket | Keep source findings/provenance intact |
| **FEATURE_UNAVAILABLE** | Never claim tested; build compensating check | Missing license/version/config |

### 8.1. Dangerous misconceptions

- Calling a vulnerability **false positive** because "hard to exploit" → wrong: low exploitability does not mean the analyzer erred.
- Calling **Accepted** "fixed by compensating control" when untested → wrong: risk remains.
- Marking **Safe hotspot** due to "low priority" → wrong: must review context.
- Marking **Fixed** by stopping scanning the file → not verified remediation.
- Reporting **0 vulnerabilities** when missing language analyzers/rule packs → coverage gap.
- Marking all external-tool alerts in SonarQube FP assuming the origin tool also updated → statuses do not sync automatically.

## 9. Decision tree when reviewing security issues

~~~mermaid
flowchart TD
    A["New SonarQube issue"] --> B{"Scan complete, rules active, source accurate?"}
    B -- "No" --> X["INCOMPLETE: fix scanner"]
    B -- "Yes" --> C["Read code, dataflow, and context"]
    C --> D{"Analyzer misread API/guard/path?"}
    D -- "Proven" --> FP["False positive + evidence"]
    D -- "Unclear" --> U["Keep Open, gather more evidence"]
    D -- "No" --> E{"Can fix root cause now?"}
    E -- "Yes" --> FIX["Code fix, tests, rescan"]
    E -- "Not yet" --> R{"Risk owner approves, controls verified?"}
    R -- "Yes" --> ACC["Accepted + waiver with expiry"]
    R -- "No" --> O["Keep Open, escalate"]
    ACC --> REV["Re-review on expiry, upgrade, code change"]
    FP --> REV
    REV --> C
~~~

Never design workflows around "passing the Quality Gate at all costs". Define **review/reopen conditions** upfront, since today's verdict can turn invalid after code, routing, rule, or network changes.

### 9.1. Five categories of evidence

1. **Technical:** rule key, primary/secondary locations, source-to-sink traces, guards, types/overloads, code paths.
2. **Runtime:** deployed build, routes/feature flags/roles/tenants, reachable resources, ingress and network egress.
3. **Impact:** data, service privileges, exploitability, and confidentiality/integrity/availability consequences.
4. **Compensating controls:** egress deny, gateway validation, identity/tenant guards, sandbox-verified tests.
5. **Governance:** owner, approver, decision, date, expiry, review triggers, and remediation ticket.

Never let issue comments contain JWTs, credentials, raw PII, or production commands. Store raw evidence in ACL-protected repositories with restricted references.

### 9.2. When must False positive never be used?

If a real source→sink dataflow exists yet is blocked by a firewall, WAF, mTLS, or feature flag, the analyzer may be **right about the code**. Network controls reduce exploit likelihood without making the code finding false. Record **Accepted** if policy allows after approval, or keep Open until fixed.

### 9.3. When is an issue not ready for Accepted?

- Lacks an authorized approver.
- Data classification/exposure and residual risk are unknown.
- Compensating controls are claimed yet untested.
- Lacks review/expiry dates or long-term rationale.
- Compliance policy disallows waivers at that risk tier.
- Scan itself was incomplete, or tool lacked language/rule coverage.
- Only trying to turn the gate green without a fix plan.

## 10. Exception records outside SonarQube UI

SonarQube tracks issue statuses, comments, and activity history, yet many organizations need an external **risk register/ticket** to enforce approval expiries and accountability. Simulated record example:

~~~yaml
# Internal waiver document, NOT a SonarQube REST API payload.
exceptionId: "APPSEC-EX-2026-0142"
product: "SonarQube Server"
instanceVersion: "2026.1 LTA"
editionAtDecision: "Developer"
projectKey: "billing-api"
branch: "main"
issueKey: "DEMO-ISSUE"
ruleKey: "java:SXXXX"
classification: "RISK_ACCEPTED_TEMPORARY"
sonarStatus: "Accepted"
sourceCommit: "demo-commit-SHA"
sourceBuild: "demo-build-digest"
risk:
  weakness: "User-controlled outbound HTTP destination"
  impact: "Access unintended destinations if controls fail"
  exposure: "Preview worker, non-public endpoint"
  residualRisk: "Medium, reviewed under company policy"
mitigations:
  - "Outbound proxy allowlist tested with internal stub"
  - "Default-deny egress in dedicated namespace"
  - "Service identity with limited permissions"
approval:
  requestedBy: "billing-team"
  technicalReviewer: "appsec-reviewer"
  approvedBy: "authorized-risk-owner"
  approvedAt: "2026-12-07"
  expiresAt: "2027-01-07"
  reviewTriggers:
    - "Network or redirect policy changes"
    - "New public endpoint or higher privilege"
    - "New analyzer version or rule model"
followUp:
  ticket: "APPSEC-142"
  evidenceRef: "restricted-evidence://APPSEC-142"
  plan: "Replace arbitrary URL with server-owned destination mapping"
~~~

This is a **data fixture**, not a real instance. Never include license keys in records. For **False positive**, records must prove **the analyzer erred**; never reuse the same risk-acceptance template just to swap labels.

### 10.1. Concrete false-positive evidence

~~~text
Issue: [SonarQube key]
Build/SHA: [...]
Rule and engine: [...]
Rule claim: request value influences SQL syntax
Actual code: static SQL template, values only bound by JDBC
Dataflow trace: reviewed all paths to the sink
Validation: JUnit test with legitimate apostrophe-containing value
Decision: False positive for this particular issue context
Scope: issue key only, not all SQL injection alerts
Reviewer/date: [...]
Review on: library upgrade, query builder refactor, new evidence
~~~

Code using **PreparedStatement** is not automatically safe if the SQL template **already concatenated input before `prepare`**. Inspect whether data enters **SQL syntax** or only **parameter values**.

### 10.2. Sample Accepted comment

~~~text
Decision: Accepted — time-boxed exception; NOT a code fix.
Reason: confirmed weakness remains on restricted endpoint.
Compensating controls verified: [restricted evidence link].
Risk approver: [authorized role]; Owner: [team].
Expiry: [YYYY-MM-DD]; Action: [ticket].
Reopen if controls, exposure, code, or analyzer change.
~~~

## 11. Example A: Evidenced False positive on SQL API

A rule flags HTTP input entering raw SQL, while the real app uses a fixed SQL template:

~~~java
String code = request.getParameter("code");
String sql = "SELECT id FROM orders WHERE code = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, code);
    try (ResultSet rs = ps.executeQuery()) {
        // Read results.
    }
}
~~~

If the trace stops at the SQL string without recognizing JDBC parameter binding, it may be a **false positive**. Still verify all call paths, API wrappers, overloads, and template construction.

### 11.1. Positive and negative controls

~~~java
// This is a candidate unsafe use, despite the class name PreparedStatement.
String code = request.getParameter("code");
String sql = "SELECT id FROM orders WHERE code = '" + code + "'";
PreparedStatement ps = connection.prepareStatement(sql);
ps.executeQuery();

// Parameter binding keeps values separate from SQL syntax.
PreparedStatement safePs = connection.prepareStatement(
    "SELECT id FROM orders WHERE code = ?");
safePs.setString(1, code);
safePs.executeQuery();
~~~

Only mark False positive when the issue's **source-to-SQL syntax** claim was genuinely misinferred by the analyzer. Never rely solely on "PreparedStatement appears".

### 11.2. Minimum evidence

- Rule, source/sink path, and code on exact commit.
- SQL string truly static or composed solely of approved literal fragments.
- Values bound at matching indices/types.
- Dynamic identifiers (`ORDER BY`, table names), if any, are allowlisted.
- Integration tests on the matching DB dialect.
- AppSec reviewer confirms context, not merely the developer's explanation.

## 12. Example B: Accepted for mitigated SSRF

A worker receives a user-controllable URL and calls an HTTP client:

~~~java
String url = jobPayload.downloadUrl();
String body = restTemplate.getForObject(url, String.class);
~~~

If SonarQube's finding shows a real source→HTTP client URL flow, never mark False positive merely because an outbound proxy denies egress. When redesign is temporarily blocked, a **temporary Accepted** may be proposed if:

1. Risk and data classification are assessed.
2. Network deny/allowlists were tested against **synthetic internal sinks**, never production metadata.
3. Redirects, DNS, ports, and connect-time behavior were tested.
4. Service permissions and token forwarding are restricted.
5. Risk owner approved per policy.
6. Waiver carries expiry, review triggers, and remediation ticket.
7. External quality gate checks track Accepted counts outside SonarQube.

**Accepted changes quality metrics without fixing code.** The source→sink risk persists even while controls reduce exposure. If controls are removed, reopen/escalate immediately.

### 12.1. Cases ineligible for Accepted

If the workload holds production cloud secrets, unrestricted internet egress, and can reach admin/metadata endpoints, claiming "internal-only" is not a verified control. Halt release or escalate per policy rather than accepting arbitrarily.

## 13. Example C: Security Hotspot reviewed as Safe or Fixed

A hotspot may request inspecting cookie protection. Suppose the app creates a cookie:

~~~java
ResponseCookie cookie = ResponseCookie.from("theme", "light")
    .httpOnly(true)
    .path("/")
    .build();
~~~

Reviewers must know what the cookie **contains**, whether it travels over HTTPS, and whether omitting **Secure** impacts security context. Session/auth cookies differ from non-sensitive UI preference cookies; inspect at the actual **ingress/browser**, not only service localhost.

### 13.1. Evidence needed before marking Safe

- Does the cookie carry identity/session/authorization or only UI preference?
- Can browsers ever send it over plain HTTP? What are HSTS and downgrade protections?
- Does the gateway/CDN add/alter flags? Was the final response measured?
- Do `SameSite`, `HttpOnly`, `Secure`, and `Path`/`Domain` fit the cookie class?
- Which accounts, roles, and environments are affected?
- Confirmed with browser/DAST in an authorized environment?
- When must it be re-reviewed after edge/cookie logic edits?

**Do not mark all missing-cookie-flag hotspots Safe just because production uses HTTPS.** For unprotected session cookies, fixing code/config is usually the right choice.

### 13.2. Comparing hotspot statuses

- **To review:** lacks security assessment.
- **Acknowledged:** reviewed, needs further action; counts as "reviewed" yet is not a fix.
- **Fixed:** fix applied, needs build/runtime verification.
- **Safe:** verified context/protections make code edits unnecessary; document evidence.

Never use Hotspot Safe as a workaround to mark a **confirmed security issue** risk-free.

## 14. Changing issue status in SonarQube Server

Per **SonarQube Server 2026.1 LTA** docs, users with **Administer Issues** can Accept / mark False positive / reopen an issue. UI button names/paths vary by version and experience mode.

### 14.1. Marking individual issues False positive

1. Open the right instance, project, branch, or PR.
2. Open **Issues**, filter rule/status/branch, and verify source SHA.
3. Read message, source/sink path, and analyzer context.
4. Gather evidence proving why the finding is genuinely **false**.
5. On the issue card select **Open → False positive**, enter comment.
6. Save changes (UI docs use the **Resolve** action).
7. Check Activity/history and post-change ratings/gate.
8. Attach evidence links and re-review triggers.

### 14.2. Accepting an issue per risk policy

1. Confirm the issue truly exists in code; understand deployment/impact.
2. Gather evidenced compensating controls; assess residual risk.
3. Obtain risk-owner approval per compliance/risk appetite.
4. On the issue card select **Open → Accept**, add rationale/ticket.
5. Verify Accepted status, owner, and expiry in the risk register.
6. Check gate/metric deltas, reporting that code remains unfixed.
7. Track remediation; never call Accepted "Fixed".

### 14.3. Reopening when context changes

Accepted/False positive issues can return to **Open** when waivers expire, new rules detect dangerous paths, libraries upgrade, code guards are removed, endpoints turn public, or network controls shift. Record rationale and new reviewer.

### 14.4. Bulk changes demand tighter control than single actions

SonarQube allows filtering and updating status/assignee/tags across multiple issues. **Bulk Accept/FP** carries a large blast radius:

- Export issue keys, rule keys, and affected projects beforehand.
- Never mix code smells with security vulnerabilities unreviewed.
- Require reviewer/approver for bulk decisions.
- Record before/after snapshot counts and quality gates.
- Verify positive controls were not accidentally suppressed.
- Ensure ability to reopen and roll back if policy-violating.

## 15. UI permissions do not equal risk-approval authority

| Action | SonarQube permission | Internal requirement |
|---|---|---|
| View private project | Browse Project | Authorized project access |
| View private source | Browse + See Source Code | Code confidentiality |
| Accept issue | Administer Issues | Risk-owner approval if finding is real |
| Mark issue False positive | Administer Issues | Technical review and evidence |
| Reopen issue | Administer Issues in matching context | Audit change conditions |
| Review hotspot Safe/Fixed | Administer Security Hotspots | Security assessment |
| Edit Quality Profile/scope | Administer quality/project per settings | Change management |
| License manager | Administer System | Never leak license keys |
| Risk approval | Per org governance | Never inferred from UI permissions |

Someone able to click **Accept** in SonarQube is not automatically authorized by the company to accept every risk. Separate **technical reviewer**, **risk approver**, **operator**, and **auditor** for high sensitivity.

### 15.1. Signals to monitor

- How many new Accepted/False positive decisions occur weekly?
- Who changed statuses and when?
- Did a quality gate flip Failed → Passed with unchanged source SHA?
- Were unapproved bulk changes performed?
- Were rules/profiles/scope edited while scans kept PASSING?
- Are exceptions missing owners, expiries, or compensating evidence?
- Did Hotspot Safe counts spike with empty Activity rationales?
- Are privileged permissions granted too broadly?

**The goal is not forbidding all exceptions**, but ensuring exceptions have justification and accountability.

## 16. Exception mechanisms have different blast radii

| Mechanism | Scope | Pros | Risks |
|---|---|---|---|
| Issue **False positive** | One finding | Accurate triage | Wrong conclusion after refactoring |
| Issue **Accepted** | One finding | Tracks waivers | Can turn gates green while risk stays |
| Hotspot **Safe** | One review item | Contextual review | Reviewed metric easily misread |
| **NOSONAR** on line | All Sonar issues on that line | Fast | Masks future findings too |
| Rule×path issue exclusion | Specific rule on matching files | Targets specific noise | Can hide other findings of same rule |
| Source exclusion | File/folder | Skips irrelevant generated/vendor code | Drops all analysis on that code |
| Quality Profile rule deactivate | Projects using profile | Drops unsuitable rules | Wide loss of detection |
| Gate condition removal | Projects/instance per permissions | Easy policy tweak | Lowers assurance without fixing |
| Skip scanner | Job/branch | Saves compute | Analysis failures look safe |

**Pick the narrowest mechanism** that still addresses root cause with an owner and review. One FP finding is never sufficient reason to disable a security rule org-wide.

## 17. NOSONAR: convenient suppression lacking context

In many languages, an end-of-line **NOSONAR** comment makes SonarQube ignore **all issues on that line, present and future**.

~~~java
// Illustrative broad suppression; avoid without review.
String result = unsafeMethod(userInput); // NOSONAR
~~~

Even if today's rule only flagged maintainability, a new security rule added post-upgrade can be silently hidden by `NOSONAR` on that same line. That is not equivalent to a time-boxed, evidenced exception.

### 17.1. When might NOSONAR even be considered?

In narrow code generators or legacy cases, only after root-cause fixes, FP issue triage, approved Accepted, or rule×file scope were evaluated. Add a ticket/reviewer and scan for suppressions in code review.

### 17.2. Check suppression-detection rules

SonarQube includes rules detecting **NOSONAR** usage/formats in some languages/versions. Do not assume they are active by default; check **Rules → Quality Profile**. Some rule-key-scoped syntaxes exist in certain languages/versions, yet **never assume universal syntax** everywhere.

### 17.3. Inline comments do not replace waiver records

~~~java
performLegacyAction(input); // NOSONAR - see TICKET-123
~~~

Comments do not carry **expiry, residual risk, approver, or test evidence**, and can mask future rules. If NOSONAR is truly used, govern externally and re-review post-upgrade.

## 18. Rule×file exclusions and analysis scope: verify criteria carefully

SonarQube offers **Analysis Scope** and **Advanced Exclusions** to ignore specific rules on selected files rather than skipping whole scans. Reference path in SonarQube Server: **Project Settings → General Settings → Analysis Scope → Issue Exclusions → Ignore Issues on Multiple Criteria**. Names vary by version and permissions.

### 18.1. Guiding properties example

~~~properties
# DEMO: version and project glob syntax must be verified on target.
sonar.issue.ignore.multicriteria=e1
sonar.issue.ignore.multicriteria.e1.ruleKey=java:SXXXX
sonar.issue.ignore.multicriteria.e1.resourceKey=**/generated/**/*
~~~

Replace **java:SXXXX** with a real rule key and check file path globs. SonarQube recommends managing certain multi-value settings in the **UI** to prevent config syntax errors. Never copy examples verbatim into production source.

### 18.2. Rule exclusions differ from source file exclusions

| Type | What happens | Risk |
|---|---|---|
| Issue ignore by **rule + resource path** | Matching rule/file findings hidden or excluded as configured | Can hide new findings of that rule |
| File dropped from **sonar.sources/sonar.exclusions** | Entire file unanalyzed | Blind to security findings inside file |
| File marked as **test** | Test rules/metrics differ from source | Alters LOC and coverage |
| Rule deactivated in Quality Profile | Rule stops emitting findings across bound projects | Much wider blast radius |

Never drop generated code just to reduce licensed LOC or turn dashboards green if it carries real runtime risk. Fix generators and retain key security rules where needed.

### 18.3. Measure scope before and after

~~~text
Expected suppression:
  java:SXXXX in generated/AutoDto.java -> suppressed per policy

Expected still analyzed:
  same rule in src/main/security/Service.java -> finding remains
  other security rules in generated/AutoDto.java -> still observable

Scanner health:
  files and languages enumerated
  intended rules enabled
  no surprise glob matches
  version and project profile recorded
~~~

An exclusion fails if it accidentally removes **SecurityService.java** or business logic modules from scans.

## 19. Quality Profile: disabling a rule is a wide policy change

A **Quality Profile** is the rule set enabled for a language and project scope. Deactivating a security rule drops checks across every project bound to that profile—vastly different from marking one instance FP.

### 19.1. When might deactivation be justified?

- Verified rule is irrelevant to deployed languages/frameworks.
- Rule creates systemic noise due to a tracked analyzer bug with an upgrade plan.
- Rule policy clashes with approved coding standards and a replacement detector exists.
- Test fixtures and FP stats prove benefit outweighs lost coverage.

### 19.2. When should you not deactivate?

- Over one hard-to-fix finding.
- Because developers want Quality Gate Passed before a deadline without a waiver.
- Before knowing which other projects share the profile.
- When the rule covers critical vulnerabilities with zero compensating tests.
- Without testing whether positive fixtures are still caught by other detectors.
- Without an owner responsible for updating the profile after rulepack upgrades.

### 19.3. Profile change record

~~~text
Rule ID, language, security category and severity
Existing projects bound to the profile
Reason and independent code-review evidence
Before/after detection and quality gate impact
Alternate controls and known residual coverage gaps
Approver, change ticket, test evidence
Rollback instructions
Next review after analyzer/instance upgrade
~~~

A rule **can change default severity, tags, or behavior after upgrades** even if custom profile names stay identical; version upgrades therefore need regression checks.

## 20. Quality Gate, new code, and the effect of Accept/False positive

SonarQube commonly applies **Clean as You Code**: focusing quality conditions on **new code** rather than forcing fixes for all legacy issues in one PR. Gates may check ratings, coverage, duplication, and issue metrics per instance mode.

### 20.1. A green gate may not mean better code

When issues transition from **Open** to **Accepted** or **False positive**, SonarQube stops counting them the same way in ratings/quality reports. For certain Quality Gate conditions, that flips **Failed → Passed** with an **unchanged source commit**.

**Proper governance:** Reporting outside the quality gate must still track Accepted vulnerabilities carrying residual risk, overdue items, missing controls, and FP decisions needing review.

### 20.2. Multi-layer assurance status

~~~mermaid
flowchart TD
    A["CI starts SonarQube analysis"] --> B{"Scanner and server task complete?"}
    B -- "No" --> I["INCOMPLETE; block or investigate"]
    B -- "Yes" --> C{"Quality Gate passed?"}
    C -- "No" --> F["FAIL / remediation"]
    C -- "Yes" --> D{"Waivers valid and independently approved?"}
    D -- "No" --> P["POLICY_BLOCK: expired or unapproved risk"]
    D -- "Yes" --> E{"Other required SAST/DAST/regression checks done?"}
    E -- "No" --> G["COVERAGE_GAP / INCOMPLETE"]
    E -- "Yes" --> S["PASS only for tested scope and policy"]
~~~

**SonarQube PASS** only states SonarQube's gate passed on analyzed rules and code scope; it never means the PR passed authenticated ZAP scans or tenant authorization tests.

### 20.3. Scanner upload complete does not mean Compute Engine finished

CLI scanners upload reports to SonarQube Server, then **Compute Engine** processes asynchronously. Checking exit code 0 right after upload **does not equal Quality Gate Passed**.

When using supported CLI modes, you can configure:

~~~properties
# sonar-project.properties example. Adjust to scanner and product.
sonar.projectKey=billing-api
sonar.sources=src/main
sonar.tests=src/test
sonar.qualitygate.wait=true
sonar.qualitygate.timeout=300
~~~

**sonar.qualitygate.wait=true** forces the scanner to wait for gate status and fail if the quality gate fails, per CI integration docs. On timeouts, token/reachability errors, or Compute Engine failures, classify **INCOMPLETE**, never PASS. Never hard-code Sonar tokens in this file.

### 20.4. Why run extra code/DAST checks?

An SQLi finding may vanish after switching to parameterized queries, yet an endpoint can still let user A read tenant B's data. **BOLA is a security regression requiring A/B fixture tests**, never proven by SAST security ratings.

## 21. Preventing "dashboard cleanup" via invalid exceptions

Projects can accidentally or deliberately inflate metrics by:

- Accepting all critical security issues near deadlines.
- Marking FP without inspecting traces.
- Adding `NOSONAR` to lines calling risky APIs.
- Excluding `src/main` to shrink LOC or issue counts.
- Deactivating taint/security rules in Quality Profiles.
- Removing new-vulnerability conditions from Quality Gates.
- Disabling PR scanning and running only on main.
- Skipping Compute Engine waits and treating upload exit codes as PASS.
- Reusing reports from commits/branches before PR updates.
- Omitting that license/edition lacked mandatory detectors/features.

### 21.1. Create mandatory positive controls

Maintain a **synthetic source fixture** in a governed sandbox repository: a known unsafe SQL pattern the rule must catch. On every rule/profile/scanner version change, verify positive fixtures still trigger alerts. This is a **rule-capability check**, not a suggestion to seed vulnerabilities into production.

### 21.2. Block expired exceptions

Pipelines can run a job outside SonarQube inspecting the **risk register**: if an Accepted waiver on a security issue is past expiry without renewal, emit **POLICY_BLOCK**. SonarQube does not natively enforce every internal expiry/approver rule.

### 21.3. Never mislabel scan states

| Case | Right conclusion |
|---|---|
| SonarQube upload succeeded, quality gate not processed yet | PENDING |
| Quality Gate Failed due to real issue | FAIL |
| Quality Gate Passed yet waiver expired | POLICY_BLOCK |
| Scanner cannot reach Server | INCOMPLETE |
| Server edition lacks mandatory capability | CAPABILITY_GAP |
| Source module dropped by glob | COVERAGE_GAP |
| Finding marked FP after evidenced code review | FALSE_POSITIVE_VERIFIED |
| Finding Accepted with valid approval/expiry | RISK_ACCEPTED, not Fixed |
| Hotspot Acknowledged | REVIEWED_BUT_PENDING |
| Finding vanished after scanner update without code edits | VERIFY_RULE_AND_ANALYSIS_SCOPE |

## 22. External issues: status in SonarQube does not alter origin tools

Some teams import results from **external analyzers**, such as security scanners or custom reports in supported formats. Per SonarQube Server 2026.1 docs, managing external issues in the UI **does not push status updates back to origin tools**.

### 22.1. Example involving Semgrep and CodeQL

Suppose an SQLi path is:

- **Semgrep:** flagged by a custom taint rule.
- **CodeQL:** flagged by a source-to-sink query.
- **SonarQube:** flagged by another rule or holding an imported external issue.

If a reviewer marks an imported issue False positive in SonarQube, **Semgrep/CodeQL do not automatically inherit that decision** unless the org built explicit bidirectional integrations and mappings. Handle tuning/suppressions at each origin so CI tools do not contradict one another.

### 22.2. Never auto-sync false positives across matching rule IDs

Two rules may both cite CWE-89 yet:

- Source/sink paths differ.
- Scanner versions differ.
- One finding comes from a PR build, the other from main.
- Each tool models sanitizers differently.
- One alert is a true positive while the other is a false positive due to a wrapper.

Deduplicate only by reviewed **canonical vulnerability instance** (sink, root cause, affected artifact, role/exposure) while keeping origin findings, rather than merging all CWE-89 alerts blindly.

### 22.3. ZAP DAST is not a SonarQube Quality Profile

ZAP scans are runtime operations requiring target hosts, auth, synthetic data, and scope. Suppressing a SonarQube SAST rule **never clears ZAP alerts**; nor does an exception approved for production APIs automatically apply to preview/test targets. Separate decisions and record cross-tool correlation in risk tickets.

## 23. Capability verification must pass through multiple layers

A capability deserves **VERIFIED** only when every corresponding precondition holds:

~~~mermaid
flowchart LR
    PRODUCT["1. Correct product"] --> VERSION["2. Installed version/build"]
    VERSION --> EDITION["3. Edition/plan"]
    EDITION --> LICENSE["4. Active license/entitlement"]
    LICENSE --> CONFIG["5. Instance/project config"]
    CONFIG --> ACCESS["6. User/service permissions"]
    ACCESS --> TEST["7. Controlled smoke test"]
    TEST --> PROOF["8. Evidence + owner + expiry"]
~~~

**Never conclude a capability from a single box.**

- **Product:** Community Build, Server, Cloud, or SonarQube for IDE?
- **Version:** Actual running release/build, not random Google search docs.
- **Edition:** Developer, Enterprise, Data Center on Server; matching Cloud plan, separate Community Build.
- **License:** unexpired, right LOC, add-ons/additional features, activation method.
- **Config:** Rules enabled? Quality Profile bound to project? Feature flags/settings turned on?
- **Permission:** Does test account hold right roles? Does API token have needed access?
- **Proof:** A small analysis ran and displayed matching outcomes.
- **Governance:** Who verified, when, against which docs, when to re-check?

### 23.1. Auditable conclusion levels

| Label | Meaning |
|---|---|
| **DOCUMENTED** | Official docs state feature exists in product/version/plan |
| **LICENSED** | Instance license/contract permits it; configuration unconfirmed |
| **CONFIGURED** | Feature/rule/profile settings applied; untested |
| **VERIFIED** | Executed on fixture cases with matching evidence |
| **PARTIAL** | Supports only a subset (languages, base branches, protocols, LOC) |
| **NOT_ENTITLED** | Edition/license does not grant it |
| **NOT_SUPPORTED_IN_VERSION** | Version lacks the feature or language |
| **INCOMPLETE** | Scanner/build/auth/permission/report failed; insufficient to verify |
| **UNKNOWN** | Exact facts unavailable |

**Never turn UNKNOWN into NO just because a UI button is invisible.** It may stem from permissions, feature flags, plugins, or unconfigured projects.

## 24. Product/version/edition: conditional reference feature table

This table is a **documentation navigation aid**, not a licensing contract or guaranteed list for every version. Before relying on any cell, open the corresponding page for your instance.

| Capability | Community Build | Server Developer | Server Enterprise | Server Data Center | Cloud |
|---|---|---|---|---|---|
| Main-branch static code analysis | Yes per docs | Yes | Yes | Yes | Per plan |
| Additional branch analysis | Limited; check running Community docs | Yes per commercial Server docs | Yes | Yes | Per plan |
| PR analysis/decoration | Version-dependent; Community docs limit target to main | Yes in commercial workflow | Yes | Yes | Per plan |
| Quality Profile / Quality Gate | Yes per config | Yes | Yes | Yes | Yes per plan |
| Issues + Security Hotspots | Yes per rules/languages | Yes | Yes | Yes | Yes |
| Injection/taint security analysis | Rules vary by edition/engine | Adds commercial rules | Adds capabilities | Adds capabilities | Per plan |
| Governance security reports | Check feature table, never assume | Not in Developer by default | Yes per docs | Yes | Per Cloud plan |
| Portfolios / Applications aggregation | Not default | Check edition | Yes per docs | Yes | Per plan |
| Advanced Security add-on (Advanced SAST/SCA) | Not under Server entitlement | Not under Enterprise add-on policy | **Requires add-on, not bundled** | **Requires add-on, not bundled** | Cloud features/plans differ |
| Advanced audit logs | Per docs, not default | Not included | Per edition | Per edition | Per plan |
| LOC limit license | Distinct from commercial Server LOC model | Per license | Per license | Per license | Per plan |
| High availability/clustering | Not Data Center | No | Not DCE | DCE-specific | SaaS provider |

### 24.1. Community Build PR analysis: check docs carefully

Some Community Build descriptions center on the **main branch**; the official **Feature Comparison** table currently states Community Build PR analysis works **only when the target branch is main**. Never infer from outdated articles that all PRs are unconditionally blocked or supported. Proper process:

1. Record exact Community Build version.
2. Check **feature comparison** and **pull request analysis** docs for that version.
3. Open a PR **targeting main** on an authorized fixture and inspect results.
4. Open a PR **targeting develop** (if needed) and verify whether supported or rejected.
5. Never pass `sonar.pullrequest.*` assuming feature presence.
6. Record conclusion as **VERIFIED, PARTIAL, or NOT_SUPPORTED**.

**Server Developer Edition** is a commercial edition distinct from Community Build, carrying commercial Server PR/branch workflows; never conflate the two products.

### 24.2. Enterprise does not automatically include Advanced Security add-on

Per SonarQube Server 2026.1 LTA, **Advanced Security** is a **separately entitled add-on starting at Enterprise edition**, offering capabilities like **SCA/SBOM, dependency risks, and Advanced SAST**. Enterprise includes extra reports and custom security engine settings, yet licenses/add-ons **must be verified directly**.

### 24.3. "Taint analysis" and "Advanced SAST" are not synonymous

SonarQube core security includes **security rules/taint analysis** per language/engine; the add-on's **Advanced SAST** extends deeper analysis across interactions with open-source dependencies, per docs. Neither call all taint analysis an Advanced Security exclusive nor treat an active injection rule as proof Advanced SAST was purchased.

### 24.4. Language and version dependencies

A capability may support Java yet fall short for Python/C++ or that language's plugin. Verify:

- Language analyzer version and supported syntax/frameworks.
- Security rule key exists and is enabled in the profile.
- Whether taint/dataflow paths appear or only syntactic patterns.
- Dependency/SCA coverage for the actual package manager.
- Whether interfile analysis works with the build/bytecode setup.
- Whether the project ran with the right tool version/build.
- Key deltas between your version and current docs/changelogs.

## 25. Checking Server version, edition, license, and add-ons on an instance

For **commercial SonarQube Server**, 2026.1 LTA docs describe:

### 25.1. Version and Server ID

Authorized users open **Administration → System** to check server version and system info. **Server ID** ties to certain license activation methods and can change if databases/instances change; never casually share license/internal infrastructure details.

### 25.2. License Manager

Users with **Administer System** open:

**Administration → Configuration → License Manager**

Per docs, the license page displays:

- **Edition:** Developer / Enterprise / Data Center.
- **License type:** production, test, or evaluation.
- **Start/expiration dates** and commercial support if applicable.
- **Activation method:** online/offline/server ID per license type.
- **LOC usage:** consumed vs licensed quota.
- **Additional features:** entitlements, expiries, availability/enablement, e.g., Advanced Security.

**Never screenshot or publish license keys.** If you are a developer without admin access, request a **sanitized entitlement summary** from your license/system administrator rather than borrowing another user's token.

### 25.3. An installed license key does not guarantee an active feature

Also verify: exact product/version, feature enabled at instance/project level, entitled rules/queries/reports, project data, scanner inputs, and matching real outputs. For example, seeing a Dependencies tab with zero results might mean SCA is disabled or main has not been scanned with dependencies; never infer active licensing from UI tabs alone.

### 25.4. Distinguish activation failures from unsupported detectors

| Symptom | Possible cause |
|---|---|
| License tab inaccessible | Account lacks Administer System |
| Edition shows Developer, wanting Enterprise reports | Feature tier mismatch |
| Advanced Security inactive | Add-on unentitled or disabled |
| LOC usage near/over limit | New analyses may be rejected |
| Scan reports unsupported analyzer/rule | Version/language/profile gap |
| Pull request lacks results | PR feature/config/CI/SCM fetch/permission issue |
| Security Hotspot count is 0 | Possibly no sensitive code or rule inactive |
| Taint trace absent | Rule/engine/language/capability limit, do not assume feature absent |
| Scanner upload finished, gate unchanged | Compute Engine unfinished or failed |
| Add-on in contract, absent in UI | Entitlement sync/config/permissions need checking |

## 26. LOC licensing: project size and analysis rejection conditions

For commercial SonarQube Server, **Lines of Code (LOC)** is a core licensing metric. Per SonarQube Server 2026.1 LTA docs:

- Instance LOC sums across projects using each project's largest branch/PR per rules.
- Test code, excluded files, unsupported languages, blank lines, and comments are excluded in standard LOC examples.
- A project with multiple branches normally does not sum every branch directly against quota: docs describe counting the largest corresponding branch/PR per project.
- Re-analyzing the same codebase does not consume extra quota per run.
- Exceeding LOC thresholds can cause Server to **reject new analyses** above quota.
- **License Manager** displays LOC usage and notification thresholds; metric `ncloc` helps check size per Web API/version.

### 26.1. Hypothetical calculation example

~~~text
License allowed LOC: 1,000,000

Project A:
  main: 240,000
  branch release: 255,000
  PR candidate: 250,000
  counted project LOC ≈ 255,000

Project B:
  main: 120,000
  branch feature: 145,000
  counted project LOC ≈ 145,000

Illustrative total ≈ 400,000 counted LOC
Remaining headroom ≈ 600,000
~~~

**Hypothetical numbers, not the exact quota rules of every edition/contract.** Check 2026.1 docs and real figures in License Manager before deciding. A source exclusion can shrink counted LOC while creating blind spots.

### 26.2. What to do when exceeding LOC?

1. Inspect Server errors and scanner logs: is it genuinely LOC or auth/compute?
2. Identify contributing projects/branches.
3. Verify **generated/test source classifications** are accurate.
4. Never exclude security-critical source just to stay under quota.
5. Request license/LOC expansion via procurement when needed.
6. When scans stop due to quota, report **LICENSE_BLOCKED / INCOMPLETE**, never 0 issues.
7. Record rationale and owner for any scope change.

### 26.3. License expiration is not a false positive

Issues existing before license expiration remain real problems. When entitlements expire or analyses get rejected, that is a **tool capability/availability** failure, not code findings to mark False positive.

## 27. PoC: verifying PR/branch analysis against real version and entitlements

Instead of asking "does this edition support PR analysis?" abstractly, pass a **fixture case** through an authorized pipeline aligned with exact docs/version.

### 27.1. Pre-test conditions

- Recorded instance product, version, edition, license, and LOC status.
- Authorized test repository connected to SonarQube.
- Project created, CI account granted Execute Analysis.
- Scanner version compatible with Server/analyzers/languages.
- Main branch holds a valid baseline analysis.
- PR target branch fetched, SCM metadata intact.
- Least-privilege token stored in secret manager, never printed in logs.
- Never run untrusted PR code with privileged tokens/production secrets.

### 27.2. Feature-by-feature smoke test matrix

| ID | Initial state | Test | Passing evidence |
|---|---|---|---|
| V01 | Server/Community identified | Inspect version/build in system UI | Exact version |
| V02 | Commercial Server | Inspect License Manager as admin | Edition/LOC/expiry/entitlements |
| V03 | Project main | Run scanner on main | Analysis completed, exact SHA |
| V04 | PR targeting main | Scan test PR | PR analysis shown, right gate |
| V05 | PR targeting develop | Scan test PR | Support vs rejection proven |
| V06 | Feature branch without PR | Run branch analysis | Separate branch result if entitled |
| V07 | Source file with harmless rule violation | Run active rule | Finding renders with exact type |
| V08 | Security Hotspot fixture | Scan and open hotspot | `To review` present, reviewer workflow |
| V09 | False positive test issue | Transition status via test reviewer | Activity and metrics update |
| V10 | Accepted test issue | Apply synthetic waiver with external expiry | Gate effect and record observed |
| V11 | Reopen Accepted | Use Reopen/Open | Issue returns to Open |
| V12 | Inactive/expired sandbox license | Per evaluation policy, never break prod | Analysis failure classified |
| V13 | Supported dataflow rule | Harmless source→sink positive code | Trace and rule key appear |
| V14 | Custom profile | Enable/disable rule in lab | Detected/undetected as expected |
| V15 | Rule×file exception | Exclude exact synthetic file | Other findings unaffected |
| V16 | Quality Gate fail test | Introduce safe new-code violation | Gate Failed and CI receives failure |
| V17 | Enterprise extra feature | Check security reports | Not just UI; downloadable/populated report |
| V18 | Advanced Security add-on | Verify license+enablement+scan | SCA/dependency findings with fixtures |
| V19 | Analyzer update | Rerun before/after fixtures | Detects drift and sandbox queue |
| V20 | External issue import | Update status in SonarQube | Origin scanner assumed unchanged |

**Not all tests must run**: pick a subset matching must-haves and permissions. License-expiration cases belong in test/evaluation environments or post-incident analysis, **never intentionally breaking production licenses**.

### 27.3. Conditional PR analysis parameters

With commercial SonarQube Server and compatible scanners, PRs are declared with parameters like:

~~~properties
# Example only; configured by trusted CI or supported auto-detection.
sonar.projectKey=billing-api
sonar.pullrequest.key=381
sonar.pullrequest.branch=feature/invoice-auth
sonar.pullrequest.base=main
~~~

CI-integrated scanners may auto-detect PR metadata; manual properties override. **Add only when product/edition supports it** and CI checks out exact source/target refs. A job passing PR parameters is not proof SonarQube actually created a PR analysis.

### 27.4. Three-way expected outcomes

~~~text
SUPPORTED:
  analysis accepted
  PR appears as distinct analysis in project
  quality gate corresponds to PR new code
  tested source SHA and target branch are recorded

NOT_SUPPORTED_BY_LICENSE_OR_VERSION:
  documented restriction and confirmed capability failure
  no fake Passed status

INCOMPLETE:
  build/SCM/permissions/scanner failed
  cannot conclude feature is absent or present
~~~

Never report "PR unsupported" merely because a token lacked permissions or CI missed target branch history.

## 28. Verifying Security Reports and Advanced Security are genuinely present

SonarQube Server 2026.1 docs state **Security Reports** belong to Enterprise edition and higher; **Advanced Security** is an add-on starting at Enterprise with capabilities like **SCA/SBOM and Advanced SAST**. Beyond licensing, proper configuration and analysis runs are needed.

### 28.1. Security reports

An evidence workflow:

1. Check Server edition/license in License Manager.
2. Confirm browse access on project and analyzed source languages.
3. Open **security reports** per version menu.
4. Check supported standards, e.g., OWASP/CWE/PCI per edition/version.
5. Confirm fresh data computed from the right project/branch and rule profile.
6. Verify whether export/PDF/report features exist in current edition.
7. Save sanitized evidence without copying source/PII.
8. If missing, record **NOT_ENTITLED or NOT_CONFIGURED** per evidence.

**A report with 0 security findings does not prove security rules were enabled.** If the Quality Profile leaves a category's rules disabled, metrics may miss that risk class.

### 28.2. Taint engine and Advanced SAST

Separate **three questions**:

- Which core security/taint rules exist in the current analyzer?
- Does model/dataflow support exist for the exact language/framework and source/sink?
- Is the Advanced SAST add-on entitled/enabled and actually scanning interactions between source and third-party dependency code?

Proof for the third requires **Additional Features license + config + matching positive fixture**. A source-to-sink taint trace inside first-party code **does not prove the Advanced SAST add-on**.

### 28.3. SCA/dependency risks and SBOM

If the project requires SCA:

- Verify Advanced Security entitlement.
- Verify package managers/build inputs and detected dependencies.
- Inspect the dependencies tab/risk list after main branch analysis per version support.
- Separate dependency risk workflows from source-code issues.
- Check license policies and SBOM export/import per edition/version.
- Never conflate dependency CVEs with first-party taint vulnerabilities.
- Never Accept a dependency risk via code-issue workflows if APIs/permissions differ.

### 28.4. Never assume every feature is bundled

An org can buy **Enterprise without Advanced Security**; a **Data Center** instance might not have SCA enabled; Cloud plans entitle differently. Base conclusions on contracts/licenses, feature comparison tables, and verification runs.

## 29. Version upgrades: rules, severities, statuses, and dashboards can shift

Upgrading SonarQube Server or analyzers/plugins can:

- Add new rules or alter how a rule matches.
- Adjust metadata/default severities, tags, or OWASP/CWE mappings.
- Fix false positives, making old findings disappear.
- Add detectors, surfacing new issues on unchanged code.
- Change language support or build requirements.
- Change UX/terminology (MQR vs Standard Experience).
- Change API schemas or automation endpoints, requiring client updates.
- Enable new features gated by license/add-on restrictions.
- Alter/migrate Accepted/False positive synchronization across branches.
- Affect CI Quality Gates without code regressions.

### 29.1. Before upgrading

~~~text
Capture:
  server version and supported upgrade path
  edition, license/LOC, add-ons and validity
  project list, branch/PR settings, quality profiles, gates
  baseline issue counts by status and type
  accepted risks with approval/expiry
  FP decisions with evidence and review triggers
  security hotspot review statuses
  current ruleset/analyzer versions
  scanner CLI/integration versions and supported languages
  positive/negative fixture test results
  all relevant CI jobs and approval controls
~~~

Never dump an entire production database or license key just for a module report. In real operations, backups/upgrades follow dedicated processes under platform admin authority.

### 29.2. After upgrading

- Verify server health, active license, and available additional entitlements.
- Rerun main/branch/PR scans on **a fixed fixture suite**.
- Compare rule counts, severity distributions, and analyzer behavior.
- Verify Accepted/FP kept matching statuses and review rationales.
- Check Hotspots, Quality Profiles, Quality Gates, and PR decoration.
- Check security reports and Advanced Security if entitled.
- Assess new findings; never bulk-Accept automatically.
- Check license LOC so new builds are not rejected.
- Verify scanner updates did not drop generated source/bytecode.
- Monitor **In sandbox** status if enabled on the instance.
- Save before/after diffs, reviewers, owners, and remediation backlogs.

### 29.3. The "same code, new findings" risk

A new rule can surface a vulnerability that existed for years. Never call it a **false positive** just because "the code didn't change", nor call it a "PR regression". Tag **introduced-by-analysis-update**, review technically, and evaluate real impact.

## 30. Sandbox for post-update findings is a triage queue, not a fix

Some **SonarQube Server** versions offer a **Sandbox** feature per instance/project config. Per 2026.1 docs, when enabled, eligible findings introduced by updates can automatically enter **In sandbox** so teams can triage without abruptly flipping Quality Gates.

### 30.1. Behavior to understand

- **In sandbox** issues may be excluded from ratings/measures/gates during triage per feature policy.
- Users with **Administer Issues** can transition them to **Open**, **Accepted**, or **False positive**.
- Sandbox does not prove an issue is FP or accepted risk.
- Sandboxed issue backlogs need owners, deadlines, and priority reviews.
- If the feature is absent/disabled on your instance, **never fabricate that status via API**.

### 30.2. Sandbox handling workflow

~~~mermaid
flowchart TD
    U["SonarQube update introduces findings"] --> S{"Sandbox enabled and criteria match?"}
    S -- "Yes" --> Q["In sandbox: triage queue"]
    S -- "No" --> O["Open issue with normal gate effect"]
    Q --> R["Review code, analyzer and scope"]
    R --> T{"Decision"}
    T -- "Valid, needs fix" --> O
    T -- "Analyzer mistaken" --> FP["False positive + evidence"]
    T -- "Risk approved to defer" --> A["Accepted + waiver expiry"]
    Q --> SLA["SLA monitor: count and review age"]
~~~

**Operational risk:** If 200 new security findings sit untouched in Sandbox, Quality Gates stay green while vulnerability backlogs grow. Pair with an **external triage SLA gate** or backlog dashboard; never treat Sandbox as a "permanent storage bin".

### 30.3. Do not confuse issue Sandbox with DAST sandboxes

In SonarQube, "sandbox" is an **issue triage status**; in DAST, it means an **isolated environment running the app and ZAP**. The two concepts share no protective mechanism.

## 31. Branch/PR synchronization and decided exceptions

SonarQube provides **issue synchronization** between main/reference branches and new branches or upon merge (version/settings-dependent). Accepted/FP statuses may inherit, yet never assume every change on every branch syncs bidirectionally automatically.

### 31.1. Cases to verify

- Issue marked FP on main before branch creation; does scanning the new branch inherit it?
- New PR issue merged to main; do status and comments carry over?
- Reviewer changes status on an old branch after main diverged; does it overwrite backward?
- Reference branch changed after a project already accumulated issues.
- PR rebased, shifting source locations/fingerprints.
- Rule updated, changing issue key for the same root cause.
- PR targeting non-main branch in Community Build.
- DevOps platform decoration showing the latest build SHA accurately?

**Never rely on manual status checkboxes as an "all branches safe" policy.** Test behavior on a sandbox project on the exact version.

### 31.2. Preserve provenance on merge

An exception record should capture:

~~~text
Project and issue key
Source SHA and target branch
Rule/analyzer version
Original status decision and evidence
Merge commit SHA
Current main branch issue state
Risk owner/approver and expiration
Any new path/location requiring re-review
~~~

Once code changes enough that waiver assumptions no longer hold, **reopen and re-evaluate**. Never let an old-code Accepted decision shield new code merely because the issue key persisted.

## 32. License operations, staging, and server migrations: practical notes

License Server operations can involve **server identities/databases**, online/offline activation, LOC, and staging entitlements. Per 2026.1 docs, database/server config changes can **alter the server ID or invalidate licenses**.

### 32.1. Safe maintenance workflow

1. Check license expiry, current edition, additional features, LOC, and activation method.
2. Check exact upgrade/migration docs for your version.
3. If using staging licenses, confirm activation counts and contract scope.
4. Never assume copying production license keys to every preview instance is allowed.
5. Before server ID/database migrations, plan controlled unset/re-activation per docs/contracts.
6. For offline activation, prepare request/response steps per approved procedure.
7. Post-migration, verify license, edition, add-ons, scan + Quality Gate.
8. Record downtime/capability gaps if CI cannot scan.
9. Never expose license keys in shell history, stdout, logs, or tickets.
10. If activation fails, coordinate with license admin/support rather than removing scanners from required checks.

### 32.2. Break-glass and staging licenses

Editions/contracts may offer staging or break-glass licenses per policy. **Never assume this entitlement exists** or treat it as a free extra production license. Check License Manager/license portal and vendor guidance before use.

### 32.3. Availability needs its own conclusion

If Server cannot execute scans due to post-migration license invalidation, mark all affected PR scans **TOOL_UNAVAILABLE/INCOMPLETE**. Never substitute an old SonarQube report or "0 vulnerabilities".

## 33. End-to-end scenario: PR turns quality gate green via Accepted

### 33.1. Context

Hypothetical Java/Spring project **billing-api** has user A/B roles across tenants, an outbound HTTP worker, and multiple JSON endpoints. CI runs SonarQube Server plus complementary Semgrep, CodeQL, and ZAP checks on an isolated staging environment.

A new PR modifies the invoice API. SonarQube reports:

~~~text
PR #381, source SHA: SHA-X, target: main

Issue I1:
  rule: potential SQL injection on dynamic SQL string
  status: Open
  severity: High under current instance mode
  source: invoiceCode request parameter

Issue I2:
  rule: suspicious URL-to-HTTP-client dataflow (SSRF candidate)
  status: Open
  source: jobPayload.url
  mitigation claimed: outbound proxy allowlist

Security Hotspot H1:
  rule: cookie configuration needs review
  status: To review

Other security tests:
  tenant A/B integration: pending
  ZAP passive scan: pending
~~~

**IDs, severities, and rule names here are synthetic data.** On real instances, use actual product/version rule keys and metrics.

### 33.2. Developer proposes three actions

- I1 → False positive because "PreparedStatement is used".
- I2 → Accepted because "WAF already blocks it".
- H1 → Safe because "production uses HTTPS".

**Assessment:** All three explanations fall short. I1 must verify whether **the SQL template concatenated input before `prepare`**. I2 must check real outbound proxy/egress controls rather than equating an inbound WAF with outbound SSRF protection. H1 must classify the cookie and verify **Secure/HTTPS at actual ingress**, not infer from domain names.

### 33.3. Inspecting I1

Prior code:

~~~java
String invoiceCode = request.getParameter("code");
String sql = "SELECT id FROM invoices WHERE code = '" + invoiceCode + "'";
PreparedStatement ps = connection.prepareStatement(sql);
ps.executeQuery();
~~~

**Conclusion:** Query text already concatenated input; using `PreparedStatement` afterward **does not prevent SQLi**. This is not grounds for False positive; fix to a static template with bound values.

Fix:

~~~java
String sql = "SELECT id FROM invoices WHERE code = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, invoiceCode);
    ps.executeQuery();
}
~~~

Test legitimate inputs containing apostrophes, verify tenant isolation, validate the analyzer still scans the path, and verify the issue becomes Fixed in the next analysis **due to actual code changes**.

### 33.4. Inspecting I2

~~~text
Source: jobPayload.downloadUrl (user-influenced)
Sink: HTTP client getForObject
Network control: egress allowlist + redirects reviewed

Evidence needed:
  isolated test sink for approved destination -> reachable
  unapproved lab destination -> rejected
  redirect outside allowlist -> blocked
  outbound credentials not forwarded to arbitrary host
  workload network policy and route config reviewed
~~~

If evidence holds yet the code flow stays, a **conditional Accepted** with expiry and remediation ticket may fit policy. Without tests, keep Open; never Accept solely because a developer claims the firewall is safe.

### 33.5. Inspecting H1

A session cookie carrying an auth token differs from a non-sensitive theme cookie. Reviewers must check:

- Does production/preview ingress enforce TLS and HSTS behavior?
- Which cookies carry proper `Secure`/`HttpOnly`/`SameSite`?
- Are there HTTP fallbacks or plaintext routes?
- Does the hotspot match the exact build/branch tested?
- Did gateway changes invalidate prior controls?

Only post-assessment choose Safe, Fixed, or Acknowledged; **To review** is the pre-assessment state.

### 33.6. Gates cannot conclude from SonarQube status alone

~~~mermaid
sequenceDiagram
    participant DEV as Developer
    participant SON as SonarQube Server
    participant APP as AppSec reviewer
    participant RISK as Risk owner
    participant CI as CI policy gate
    DEV->>SON: PR analysis for SHA-X
    SON-->>APP: I1, I2, H1
    APP->>DEV: I1 valid; parameterize before marking fixed
    DEV->>SON: New scan for fixed SHA-Y
    SON-->>APP: I1 no longer detected
    APP->>RISK: I2 residual SSRF risk and network evidence
    RISK-->>APP: Approve/deny time-boxed waiver
    APP->>SON: Set I2 Accepted only if approved
    APP->>SON: Review H1 with verified cookie context
    SON-->>CI: SonarQube Quality Gate
    CI->>CI: Verify scan health, waiver expiry, tenant tests, ZAP
    CI-->>DEV: PASS or FAIL/REVIEW/INCOMPLETE for SHA-Y
~~~

### 33.7. Three outcome scenarios

| Scenario | SonarQube Gate | Independent checks | Decision |
|---|---|---|---|
| I1 fixed, I2 Accepted with unexpired approval, H1 Safe with evidence, DAST/integration pass | Passed | All controls valid | PASS within scope |
| I1 wrongly marked FP, I2 Accepted without expiry, H1 Safe unreviewed | May show Passed | Policy violations | BLOCK/REVIEW |
| Code fixed yet analyzer skipped due to LOC license | Untrustworthy | Scanner incomplete | INCOMPLETE |

**A clean report never substitutes for evidence behind each exception decision.**

## 34. Metrics to monitor exceptions and entitlements over time

Project/team dashboards should separate **technical detection** from **risk governance**:

| Metric | Purpose | Misinterpretation to avoid |
|---|---|---|
| **Open security issues on new code** | Work needing fixes/triage | Zero seen does not mean zero flaws |
| **Accepted issues** | Issues still accepted unfixed | Never count as fixed |
| **Accepted high-risk beyond expiry** | Spot policy violations | Never hide under green gates |
| **False positive issues** | Rule accuracy feedback | Rising FPs may signal mismatched rulesets |
| **Security Hotspots To review** | Review backlog | Not a vulnerability count |
| **Security Hotspots Reviewed** | Review activity | Acknowledged also counts as reviewed |
| **Sandboxed issues** | Post-update backlog | Not automatically resolved security findings |
| **Rule/profile exclusions count** | Track detection scope changes | Broad exclusions create blind spots |
| **NOSONAR comments added** | Track in-source suppressions | Zero NOSONAR does not mean zero ignores |
| **Quality Gate pass rate** | Alignment with quality policy | Does not measure full security assurance |
| **Scanner / Compute Engine failure rate** | Scan completeness | 0 issues on failed scans is meaningless |
| **LOC headroom and license expiry** | Prevent entitlement scan halts | LOC drop from excluded source is a warning |
| **Edition/add-on capability gaps** | Plan detectors/harnesses | Never compensate automatically via severities |
| **Retest completion** | Findings verified post-fix | UI Fixed insufficient if scan scope changed |
| **External scanner correlation gaps** | Unreconciled Semgrep/CodeQL/ZAP triage | Imported status never auto-syncs |

### 34.1. Formulas for governance operations

~~~text
ExceptionReviewCompleteness =
  count(accepted security issues with valid approval + expiry + owner)
  ---------------------------------------------------------------
  count(all accepted security issues in the monitored scope)

OverdueWaiverRate =
  count(accepted security issues beyond policy expiry)
  ---------------------------------------------------
  count(accepted security issues with defined expiry)

HotspotReviewCoverage =
  count(hotspots in Acknowledged, Fixed or Safe)
  ---------------------------------------------
  count(all hotspots in monitored build/branch)

FeatureVerificationCoverage =
  count(required capabilities confirmed by smoke tests)
  -----------------------------------------------------
  count(required capabilities in approved test matrix)
~~~

Formulas are **illustrative internal metrics**, not native SonarQube API keys. If a denominator is 0, record **N/A**, never print a false 100%. For `HotspotReviewed`, match exact SonarQube version/instance-mode calculations.

### 34.2. Synthetic numerical example

A project has:

~~~text
Accepted security issues: 12
  - with approval/owner/expiry: 9
  - lacking documented approval or expiry: 3
  - beyond expiry: 2

ExceptionReviewCompleteness = 9/12 = 75%
OverdueWaiverRate (if all 12 have expiry? no)
  = 2 / 9 = 22.2% among 9 with expiry

Required licensed features in test matrix: 8
Verified features: 6
FeatureVerificationCoverage = 6/8 = 75%
~~~

**Denominator note:** Never divide 2/12 and call it "overdue rate" when three records lack expiries; report **UNKNOWN_EXPIRY** records separately as a governance violation. Metrics must never hide missing data in denominators.

### 34.3. Alerts that should trigger action

- High-risk waiver nearing expiry → notify risk owner.
- Waiver expired → policy block/reopen per workflow.
- Bulk FP issue changes → ad-hoc audit review.
- Version update → run fixture detection/triage.
- LOC reaching warning threshold → license capacity planning.
- License expiring soon → escalate to platform/license admin.
- Security rules disabled → change ticket and regression tests.
- Scanner incomplete → block PASS, fix runner/CE/permissions.
- Untested DAST target/auth → coverage gap must not be masked by Sonar ratings.

## 35. CI/CD workflow: separate scan availability, quality gate, and exception policy

Recommended three-part structure runnable within one pipeline:

~~~text
1. Source/SAST analysis:
   scanner executes on expected commit and branch/PR
   server Compute Engine processes analysis
   quality gate result is fetched/verified

2. Security policy:
   fetch tracked accepted security issues and waiver register
   verify owner, approval, expiry and residual risk
   verify no unauthorized rule/profile/analysis scope changes
   compare SonarQube findings and external Semgrep/CodeQL results

3. Runtime verification:
   security integration tests and ZAP on authorized sandbox
   no off-scope target, no real customer data
   check coverage, authentication and scanner health
~~~

### 35.1. Shell example using SonarScanner CLI

~~~bash
# Run only in an authorized CI job with a protected secret store.
# SONAR_HOST_URL and SONAR_TOKEN are injected by CI, not hard-coded.
# The projectKey and sources here are demo names.
sonar-scanner \
  -Dsonar.projectKey=billing-api \
  -Dsonar.sources=src/main \
  -Dsonar.qualitygate.wait=true \
  -Dsonar.qualitygate.timeout=300
~~~

**Prerequisites:** CLI scanner matches build, CI supplies `SONAR_HOST_URL`/`SONAR_TOKEN` securely, and account holds Execute Analysis. The command was not executed while authoring this lesson. For multi-module Java projects, **SonarScanner for Maven/Gradle** may fit better; pick by toolchain and build outputs rather than copying a CLI sample to replace builds.

### 35.2. Gate policy pseudocode

~~~text
function decideRelease(scan, qualityGate, waivers, otherChecks):
    if scan.status != COMPLETE:
        return INCOMPLETE

    if scan.commit != expectedCommit:
        return STALE_RESULT

    if qualityGate.status not in {PASSED, FAILED}:
        return INCOMPLETE

    if qualityGate.status == FAILED:
        return FAIL

    for waiver in waivers.forSecurityIssues():
        if not waiver.owner or not waiver.approver:
            return POLICY_BLOCK
        if not waiver.hasIndependentRiskEvidence:
            return POLICY_BLOCK
        if waiver.expiresAt < today:
            return POLICY_BLOCK
        if waiver.scopeChanged:
            return REVIEW

    if otherChecks.sast == INCOMPLETE:
        return INCOMPLETE

    if otherChecks.dastRequired and not otherChecks.dastCompleted:
        return COVERAGE_GAP

    if otherChecks.securityRegressionsFailed:
        return FAIL

    return PASS_FOR_TESTED_SCOPE
~~~

This is **process pseudocode**, not runnable code or native SonarQube REST API statuses. When implementing, define explicit enums/statuses and handle API errors/timezones. Never run policy decisions inside PR-editable scripts carrying admin secrets if PR authors are untrusted.

### 35.3. When tool statuses disagree

An issue marked Accepted in SonarQube yet confirmed as a raw SQL sink by CodeQL still requires review. An authenticated ZAP scan finding BOLA despite SonarQube showing 0 security issues remains a release blocker if policy dictates. **Never let SonarQube Quality Gate override independent testing requirements.**

## 36. Matrix of 40 exception, version, and licensing test cases

Cases describe **sandbox/test project scenarios or safe data reviews**. Never break production licenses, alter live permissions, or disable rules on running systems just to "test".

| Code | Scenario | Expected outcome |
|---|---|---|
| EX01 | Open issue with real trace/source | Keep Open until remediated or validly decided |
| EX02 | Issue wrong only because analyzer missed PreparedStatement binding | False positive with evidence |
| EX03 | SQL template concatenated input before `prepareStatement` | Not False positive; fix raw SQL |
| EX04 | SSRF source→sink with verified egress allowlist | Risk acceptance with approval/expiry if policy permits |
| EX05 | SSRF without compensating controls, service holds cloud credentials | Never Accept casually; escalate |
| EX06 | Session cookie hotspot lacks Secure | Review/fix per ingress and session policy |
| EX07 | Hotspot reviewed yet fix pending | Acknowledged with owner; never call fixed |
| EX08 | Hotspot marked Safe without reviewing code/ingress | Fails governance |
| EX09 | Prior False positive, library version changed | Reopen/re-evaluate if semantics shifted |
| EX10 | Expired Accepted issue | POLICY_BLOCK/reopen per policy |
| EX11 | Accepted has approver yet lacks residual-risk rationale | Invalid review |
| EX12 | Bulk Accept 200 security findings | Requires governance, never auto-approve |
| EX13 | Line has NOSONAR and new security rule matches | Overly broad suppression alert |
| EX14 | Generated source fully excluded from scan | Must prove no security-critical code dropped |
| EX15 | Rule×file exclusion hits exact generated path only | Other source findings remain |
| EX16 | Quality Profile disables entire security rule | Change approval and detection gap recorded |
| EX17 | Issue marked Fixed because file excluded rather than code fixed | Not verified remediation |
| EX18 | Quality Gate green after many Accepted, code unchanged | Report residual accepted risk separately |
| EX19 | PR analysis upload succeeded, Compute Engine failed | INCOMPLETE |
| EX20 | SonarScanner ran on wrong expected source SHA | STALE_RESULT |
| LIC01 | Product unclear (Community/Server/Cloud) | UNKNOWN, must identify product |
| LIC02 | Developer lacks Administer System | Request sanitized entitlement summary |
| LIC03 | Developer Edition wants Enterprise Security Reports | NOT_ENTITLED or verify contract/tier |
| LIC04 | Enterprise lacks Advanced Security add-on | No automatic SCA/Advanced SAST |
| LIC05 | Data Center holds Advanced Security entitlement yet feature disabled | CONFIGURATION_GAP |
| LIC06 | Community Build PR targeting main on supported version | Test per docs feature table to VERIFY |
| LIC07 | Community Build PR targeting develop | Not supported by default; smoke test |
| LIC08 | Commercial Server PR analysis enabled yet base branch unfetched | INCOMPLETE, do not blame license |
| LIC09 | Additional branch unscanned due to missing CI metadata | INCOMPLETE |
| LIC10 | License LOC exceeded threshold, scan rejected | LICENSE_BLOCKED, not 0 findings |
| LIC11 | 20 projects yet only 19 analyzed due to quota | Coverage gap, never claim full coverage |
| LIC12 | Language scanner lacks syntax support | VERSION_ANALYZER_GAP |
| LIC13 | Security rule exists yet Quality Profile has not activated it | CONFIGURATION_GAP |
| LIC14 | Rule exists in newer docs yet instance is older | NOT_SUPPORTED_IN_VERSION |
| LIC15 | Evaluation license type active | Record evaluation/expiry, never pretend production entitlement |
| LIC16 | Staging instance misuses production license activation | Check contract/license admin; never copy blindly |
| LIC17 | Database move invalidated Server ID/license | TOOL_UNAVAILABLE until restored |
| LIC18 | Advanced Security enabled yet zero dependency data | Check build/scan config, do not assume SCA output exists |
| LIC19 | Security Reports tab visible yet report lacks language mapping | PARTIAL/CONFIGURATION_GAP |
| LIC20 | Update puts issues In sandbox | Triage queue; not automatically accepted/fixed |

### 36.1. Grouping tests by risk

- **EX01–EX12:** finding/hotspot-level decisions and permissions.
- **EX13–EX17:** suppressions, rules/profiles, and analysis coverage.
- **EX18–EX20:** gate integrity, Compute Engine, and provenance.
- **LIC01–LIC05:** product/edition/add-on verification.
- **LIC06–LIC09:** branch/PR features and CI prerequisites.
- **LIC10–LIC15:** LOC, languages, profiles, and license status.
- **LIC16–LIC20:** staging/migration, SCA/reports, and version updates.

One scanner cannot "pass" the entire matrix. Many cases are **governance/platform contract tests**, not SAST vulnerability detectors.

### 36.2. Standard evidence definition for a test case

~~~text
testCaseId: EX02
expected: issue false positive only after valid evidence
product/version/edition: [verified]
project/branch/SHA: [record]
role/permission: [authorized reviewer]
preconditions: [rule active, analyzed source]
action: [review source + set status]
observed: [Activity + metrics impact]
result: PASS / FAIL / INCOMPLETE / NOT_APPLICABLE
evidenceRef: [restricted artifact]
riskOwner: [team]
reviewDate: [date]
~~~

### 36.3. High-risk tests must use fixtures

Never delete a production Quality Profile to watch CI fail, or borrow someone else's license admin account. Create a **sandbox project** with non-exploitable fixture code, scan the exact source SHA, inspect rules/statuses/permissions, and clean up post-test.

### 36.4. Reading "could not run" states

A case failing due to missing permissions or scanner errors needs **INCOMPLETE** and logged root cause—never merged with **NOT_ENTITLED**. Report missing license only after checking **edition/entitlements and version-matched docs**.

## 37. Scenario exercises with solution guides

### Exercise 1 — Developer proposes False positive for hard-to-fix flaw

**Scenario:** SonarQube flags raw SQL concat from HTTP input. Developer says it's hard to exploit since only employees use the endpoint.

**Solution:** Not FP if dataflow/SQL syntax is accurate. Evaluate employee privileges, controls, and fix parameter binding. If deferral is mandatory, use Accepted with risk approval per policy, not FP.

### Exercise 2 — Issue marked Accepted yet approver left the company

**Scenario:** Issue Accepted for 18 months with unclear owner and expiry.

**Solution:** Insufficient governance record. Route to review queue for the new risk owner to re-evaluate; reopen/policy-block if no valid approval exists.

### Exercise 3 — Quality Gate flips red to green in one minute

**Scenario:** Zero new commits, yet 35 vulnerabilities moved to Accepted.

**Solution:** Inspect Activity/permissions/bulk edits, approvals, and residual risk. Green gate does not prove code fixes; independent policy gates can block.

### Exercise 4 — Developer cannot see the False positive button

**Scenario:** User can view issues yet cannot change status.

**Solution:** Check **Administer Issues** permission, project/branch/status, and UI version. Never borrow someone else's system admin account.

### Exercise 5 — Cookie Hotspot reviewed, unfixed

**Scenario:** Security engineer confirmed session cookie needs Secure flag; fix pending.

**Solution:** Choose Acknowledged/pending per hotspot workflow with owner and due date; never set Safe or Fixed before verification.

### Exercise 6 — Hotspot Safe because cookie is non-sensitive

**Scenario:** Theme cookie carries no identity; browser policy/ingress reviewed.

**Solution:** Safe may fit when evidence confirms no changes are needed per rule/context. Record rationale and review triggers; never generalize safety to all project cookies.

### Exercise 7 — NOSONAR as quick noise fix

**Scenario:** A line has a maintainability issue and the developer adds `NOSONAR`.

**Solution:** `NOSONAR` can silence future issues on that line, including security. Prefer fixing code, evidenced FP, or rule×file scope. If still used, govern it.

### Exercise 8 — Rule triggers FPs in 100 generated files

**Scenario:** Team wants to deactivate the rule org-wide.

**Solution:** Consider narrow rule+path scope, generated sources, and build risks; verify non-generated source files still trigger alerts. Disable globally only with review/compensating controls.

### Exercise 9 — Accepted due to egress deny yet cluster CNI changed

**Scenario:** Network policy was previously verified, yet new infrastructure does not enforce it.

**Solution:** Waiver condition invalidated. Reopen/escalate, test egress in sandbox, and fix SSRF code if needed.

### Exercise 10 — Fixed yet source file unscanned

**Scenario:** An issue vanished because someone added a source exclusion.

**Solution:** Do not close remediation. Restore coverage, rescan, inspect PR diffs, and run regression tests.

### Exercise 11 — Community Build and PR targeting develop

**Scenario:** Team saw PR support docs, yet the feature fails on target `develop`.

**Solution:** Distinguish Community's limited PR-to-main per feature tables, version docs, and commercial Server. Test on fixtures, record PARTIAL/NOT_SUPPORTED, never fake security failures.

### Exercise 12 — Developer Edition wants Enterprise Security Reports

**Scenario:** Reporting feature does not appear.

**Solution:** Check tier and docs; never conclude the app has zero findings. If must-have, consider upgrading entitlements or alternative reporting.

### Exercise 13 — Enterprise purchased yet Dependencies tab absent

**Scenario:** Team expected SCA bundled with Enterprise.

**Solution:** Check **Advanced Security add-on** and enablement, license Additional Features, and build/dependency inputs. Enterprise does not imply add-ons automatically.

### Exercise 14 — License over LOC yet CI stays green via continue-on-error

**Scenario:** Server rejected new scans, yet pipeline stayed green.

**Solution:** Mark LICENSE_BLOCKED/INCOMPLETE; fix CI error handling and expand LOC per policy. Never shrink security-critical scope to dodge quotas.

### Exercise 15 — Older security scanner fails to parse new Java version

**Scenario:** Source uses newer Java syntax; reports show fewer findings than before.

**Solution:** Check server/analyzer/scanner compatibility, parser errors, build outputs, and positive fixtures. Mark INCOMPLETE if language coverage dropped.

### Exercise 16 — Post-upgrade new rule fires on legacy code

**Scenario:** No new commits, yet new security alerts appear.

**Solution:** Triage as potentially real; tag `introduced-by-analyzer-update`, never auto-FP just because code is old. Use Sandbox if configured to review without surprise gate flips.

### Exercise 17 — 200 findings sitting In sandbox

**Scenario:** Quality Gate stays green while backlog goes untouched.

**Solution:** Sandbox is not permanent storage. Set triage SLAs, owners, priorities, and external gates when backlogs grow too large/critical.

### Exercise 18 — PR scan uploaded yet gate missing

**Scenario:** Scanner exited 0, server Compute Engine still processing.

**Solution:** Pending, not PASS. Enable proper `qualitygate.wait` or wait on API/CI integrations; timeouts/errors mean INCOMPLETE.

### Exercise 19 — Imported Semgrep issue marked FP in SonarQube

**Scenario:** Team assumes Semgrep CI will automatically drop the alert.

**Solution:** Does not sync automatically. Document mapping and handle rule tuning/suppressions at the origin per policy, keeping canonical issue evidence.

### Exercise 20 — ZAP finds BOLA while SonarQube PASSES

**Scenario:** Authenticated user A reads tenant B data in sandbox.

**Solution:** SonarQube SAST Gates do not replace authorization integration tests. Confirm runtime finding and block release per severity/policy.

### Exercise 21 — License expiring in two weeks

**Scenario:** Sprint prepping for release, license nearing expiry and LOC near quota.

**Solution:** Escalate to license admin, renew entitlement, verify staging licenses, and rerun scans post-renewal. Never disable gates to save time.

### Exercise 22 — Data Center has multiple nodes yet one project's report is empty

**Scenario:** Team assumed DCE guarantees all security detectors.

**Solution:** DCE is an edition/topology; still requires rules/languages/build inputs/Advanced Security entitlements separately. Never assume all features run from edition alone.

### Exercise 23 — False positive holds only on main branch

**Scenario:** Same location appears in release branch with different guards.

**Solution:** Inspect source SHA/branch-specific code, status sync behavior, and review each context; never carry main's FP verdict where conditions differ.

### Exercise 24 — Scanner reports 0 issues after Quality Profile reset

**Scenario:** App team sees a clean dashboard.

**Solution:** Check activated rules, analyzed source files, and positive fixtures. Record CONFIGURATION_GAP/INCOMPLETE, never treat as safe.

## 38. Self-assessment questions and answers

**Question 1.** How does Accepted differ from False positive?

**Answer:** Accepted acknowledges an issue may be real yet is deferred/unfixed by decision; False positive applies only when the analyzer erred about the code.

**Question 2.** Can an issue moved to Accepted still be a vulnerability in code?

**Answer:** Yes, intact. SonarQube may exclude Accepted from ratings/gates; maintain waivers with owner, approval, expiry, and residual risk.

**Question 3.** When does SonarQube mark an issue Fixed?

**Answer:** Normally after a subsequent analysis no longer detects it; verify disappearance came from real code fixes rather than altered scope/rules/parsers.

**Question 4.** Is a Security Hotspot a vulnerability by default?

**Answer:** No. It marks sensitive code needing security review to conclude Safe, Fixed, or Acknowledged.

**Question 5.** Does an Acknowledged Security Hotspot count as reviewed?

**Answer:** In Security Hotspots Reviewed metrics, Acknowledged counts as reviewed, yet does not mean fixed.

**Question 6.** Who holds permission to Accept or mark an issue False positive?

**Answer:** Users with **Administer Issues** in SonarQube; business risk acceptance still requires organizational policy approval.

**Question 7.** Who changes hotspot statuses?

**Answer:** Users with **Administer Security Hotspots** and matching access on private projects.

**Question 8.** Why avoid widespread NOSONAR usage?

**Answer:** It can suppress all current and future issues on that line, including new security findings.

**Question 9.** How does rule×file exclusion differ from excluding source from analysis?

**Answer:** Rule×file exclusions suppress findings matching that rule/path; source exclusions prevent analyzers from inspecting the entire file.

**Question 10.** What is the impact of deactivating a Quality Profile rule?

**Answer:** Every project/source using that profile stops detecting that rule—a much broader blast radius than issue-level suppressions.

**Question 11.** Why is a green Quality Gate insufficient proof of a safe release?

**Answer:** Gates measure policy over scan scope/rules and may omit Accepted/FP; other SAST/DAST and authorization tests remain necessary.

**Question 12.** Does successful SonarScanner upload mean Quality Gate Passed?

**Answer:** No. Compute Engine processes asynchronously; wait for gate results or use `qualitygate.wait` when supported.

**Question 13.** Are SonarQube Community Build and SonarQube Server Developer identical?

**Answer:** No. They are distinct products/tiers, especially in branch/PR features. Read version-matched docs and smoke-test.

**Question 14.** Can we assume all PRs are supported from the current Community Build table?

**Answer:** No. The table notes PR targeting main limits in described versions; verify version and each target branch.

**Question 15.** Does Enterprise edition automatically include the Advanced Security add-on?

**Answer:** Not automatically. Verify entitlements/additional features, enablement, and matching positive tests.

**Question 16.** Are Advanced SAST and core taint analysis synonymous?

**Answer:** No. Advanced SAST is an add-on capability extending interaction analysis with dependencies; core security/taint carries its own edition/language capabilities.

**Question 17.** Where do you inspect Server edition and LOC?

**Answer:** With Administer System, under **Administration → Configuration → License Manager**, paired with Administration → System for version.

**Question 18.** When LOC hits its limit and Server rejects analyses, what is the conclusion?

**Answer:** LICENSE_BLOCKED/INCOMPLETE, never 0 vulnerabilities. Check capacity and renew per policy.

**Question 19.** Does an expiring license turn old issues into false positives?

**Answer:** No. It is an availability/entitlement failure; source findings still need review and fixes.

**Question 20.** Are post-upgrade Sandboxed issues automatically Fixed?

**Answer:** No. `In sandbox` is a triage queue that may not affect gates; review and transition to Open/Accepted/FP appropriately.

**Question 21.** Why can updating SonarQube generate new findings with unchanged code?

**Answer:** Rules, analyzers, mappings, or default severities may change. Conduct technical reviews instead of auto-marking FP.

**Question 22.** If an imported Semgrep finding is marked FP in SonarQube, does Semgrep CI auto-clear it?

**Answer:** Not by default. SonarQube external issue triage does not sync back to origin tools without custom integrations.

**Question 23.** Why can ZAP find a vulnerability while SonarQube PASSES?

**Answer:** ZAP inspects runtime HTTP/identity/configs while SonarQube is static analysis; each tool has distinct coverage gaps and roles.

**Question 24.** Is an issue Accepted on main always safe on release branches?

**Answer:** No. Status synchronization depends on version/branch conditions, and code/controls may differ; verify each artifact.

**Question 25.** What is needed before altering a rule profile over false positives?

**Answer:** TP/FP evidence, list of affected projects, positive regression fixtures, security approval, alternative controls, and rollback plans.

**Question 26.** Is a feature appearing in docs enough to claim an instance supports it?

**Answer:** No. Verify product/version/edition/license/feature enabled/permissions and smoke-test results.

**Question 27.** Why investigate when source code is unchanged yet accepted ratio rises?

**Answer:** Bulk status changes may be beautifying ratings/gates while vulnerabilities stay unfixed.

**Question 28.** When migrating Server databases invalidates a license, what should be done?

**Answer:** Work with license admin/vendor via unset/re-activate workflows, marking CI scans INCOMPLETE until restored.

**Question 29.** Must you exploit a flaw to mark a Hotspot Safe?

**Answer:** Not necessarily; assess code/configs, guards, and lawful runtime conditions, using safe sandbox tests if helpful.

**Question 30.** What is the ultimate criterion for a sound exception?

**Answer:** **Properly classified, tightly scoped, evidenced, with owner, approver, expiry, review triggers, and never hiding the tool's scanning capability.**

## 39. Operational checklist for exceptions and edition/license verification

### A. Context verification

- [ ] Exact product: Community Build, Server, Cloud, or IDE.
- [ ] Recorded exact release/version/build of instance.
- [ ] Server edition/Cloud plan verified from authoritative source.
- [ ] Production/test/evaluation license type recorded if applicable.
- [ ] License expiry and additional features checked.
- [ ] LOC usage/headroom and capacity warnings inspected.
- [ ] Zero license keys or credentials in public issues/reports.
- [ ] Documentation consulted matches exact version and product.
- [ ] Instance mode recorded: MQR vs Standard Experience.
- [ ] Platform/license owner and security owner assigned.

### B. Issue triage

- [ ] Scanner task and Compute Engine completed successfully.
- [ ] Project, branch/PR, and source commit match.
- [ ] Analyzer, rule key, language, and Quality Profile recorded.
- [ ] Source/sink/code paths inspected if finding involves dataflow.
- [ ] Guards/sanitizers verified against exact APIs and contexts.
- [ ] Never inferred exploitability solely from severity without evidence.
- [ ] Runtime protections and controls checked within authorized scope.
- [ ] Kept Open, False positive, Accepted, or Fixed with rationale.
- [ ] Tickets/source evidence exist for significant security findings.
- [ ] Any scan lacking scope/parsers marked INCOMPLETE.
- [ ] Never called "hard to exploit" a false positive.
- [ ] Never called "Accepted" fixed code.
- [ ] Never called "Fixed" just because a file was ignored post-scan.

### C. Accepted exceptions

- [ ] Issue and residual risk clearly described.
- [ ] Data classification and affected assets identified.
- [ ] Compensating controls backed by evidence.
- [ ] Authorized risk owner and approver recorded.
- [ ] Start/expiry and review dates recorded.
- [ ] Remediation plan and ticket exist.
- [ ] Reopen triggers set for code/network/license/rule changes.
- [ ] Never bulk-Accept security-critical findings without review.
- [ ] Accepted vulnerabilities tracked outside Quality Gate.
- [ ] Policy blocks enforced when waivers expire.
- [ ] Branch/PR statuses reviewed upon merge/rebase.
- [ ] Exception records avoid raw tokens/PII/source secrets.

### D. False positives

- [ ] Proven analyzer erred on API/flow/guard or build context.
- [ ] Negative fixture/test or independent code evidence supplied.
- [ ] Marked only on the exact finding instance.
- [ ] Never disabled profile-wide rules without separate decision.
- [ ] Reviewer and decision comments preserved.
- [ ] Re-check trigger set for analyzer/framework upgrades.
- [ ] Reopen plan exists if semantics change.
- [ ] FP rate monitored to improve rulesets.
- [ ] Never collapsed duplicate findings from other tools into FP.
- [ ] Never assumed SonarQube FP status synced to external origin tools.

### E. Security Hotspots

- [ ] Distinguished Hotspots from security issues/vulnerabilities.
- [ ] Assigned reviewers familiar with threat models.
- [ ] Read `What's the risk?` and `Assess the risk` of the rule.
- [ ] Actually checked controls across source and runtime contexts.
- [ ] `To review` items carry owners and SLAs.
- [ ] `Acknowledged` never treated as Fixed.
- [ ] `Safe` backed by evidence of risks and controls.
- [ ] `Fixed` checked via source diffs/builds and regressions.
- [ ] Reviewed metric interpreted accurately, never as "all secure".
- [ ] Re-review triggers set for upgrade/gateway/identity changes.

### F. Suppressions and rule management

- [ ] `NOSONAR` reviewed before acceptance.
- [ ] Inline suppressions do not accidentally mask future security issues.
- [ ] Rule×file exclusions preferred over blanket rule disabling when fitting.
- [ ] Excluded source genuinely out of scope or covered by alternative tests.
- [ ] Generated code assessed for deploy/security impact.
- [ ] Quality Profile rule edits have reviewers and expected impacts.
- [ ] Positive fixtures still detected after scope/profile edits.
- [ ] Rules never disabled for deadlines or single unwanted findings.
- [ ] Quality Gate conditions have owners and change logs.
- [ ] Gate shifts lacking code diffs analyzed.

### G. Verify capabilities by version/license

- [ ] Branch/PR features tested on exact product/version.
- [ ] Community Build target-branch limits verified directly.
- [ ] Developer/Enterprise/Data Center entitlements verified.
- [ ] Security Reports availability and language scope tested.
- [ ] Advanced Security verified under dedicated entitlement if applicable.
- [ ] SCA/Dependencies/SBOM backed by positive proof rather than UI tabs alone.
- [ ] Core taint analysis distinguished from Advanced SAST.
- [ ] Rules verified active in project's Quality Profile.
- [ ] License limitations separated from permission/config errors.
- [ ] Server ID/license migrations managed per vendor workflow.
- [ ] Staging/production/evaluation licenses used per contract.
- [ ] LOC limits unbreached or scanner errors marked INCOMPLETE.
- [ ] Untested features recorded DOCUMENTED/CONFIGURED rather than VERIFIED.
- [ ] Version upgrades include before–after scan evidence, analyzer diffs, and backlog reviews.

### H. CI/CD, SAST/DAST, and handoff

- [ ] Exact source SHA, expected branch, and analyzed project.
- [ ] Scanner exit assessed independently of quality gate outcome.
- [ ] Compute Engine finished and actual quality gate retrieved.
- [ ] If `qualitygate.wait` configured, timeouts/failures never ignored.
- [ ] Never used `continue-on-error` lacking a policy gate.
- [ ] Accepted/waiver controls checked independently of ratings.
- [ ] Semgrep/CodeQL findings correlated per instance preserving provenance.
- [ ] ZAP/DAST run on authorized isolated targets with auth/coverage checks.
- [ ] Tenant/role/state security regression tests never replaced by SAST ratings.
- [ ] No-alert scans with disabled rules/profiles never treated as PASS.
- [ ] Reports record exact scanner/tool/server/rule versions.
- [ ] Artifacts and exception comments redacted with ACLs/retention.
- [ ] Risk exceptions reviewed on schedule and post code/infra changes.
- [ ] Assigned owners resolve NOT_ENTITLED/COVERAGE_GAPs.
- [ ] Recovery plan exists to rerun scans after license outages/migrations.
- [ ] Fixes closed only after complete retests on exact builds/sources.

## 40. Handoff report template for exception decisions and tool capabilities

A concise report helps leads/AppSec or subsequent reviewers **separate verified facts from assumptions**.

### 40.1. Internal report schema

~~~yaml
# Reporting template, not a native SonarQube API schema.
assessmentId: "SONAR-EX-CAPABILITY-DEMO"
date: "2026-12-07"
target:
  product: "SonarQube Server"
  serverVersion: "RECORD_ACTUAL_VERSION"
  edition: "RECORD_ACTUAL_EDITION"
  licenseType: "RECORD_LICENSE_TYPE"
  licenseExpiresAt: "RECORD_DATE"
  additionalFeatures: "RECORD_ENABLED_ENTITLEMENTS"
  projectKey: "billing-api"
  sourceCommit: "RECORD_SHA"
  scmContext: "PR #381 to main"
scan:
  status: "COMPLETE_OR_INCOMPLETE"
  computeEngineTask: "RECORD_TASK_STATUS"
  qualityGate: "PASSED_OR_FAILED_OR_UNKNOWN"
  languageCoverage: "RECORD_SUPPORTED_MODULES"
  activatedSecurityRules: "RECORD_PROFILE_AND_VERSION"
exceptions:
  openSecurityIssues: "COUNT"
  acceptedIssues: "COUNT"
  acceptedWithValidApprovalAndExpiry: "COUNT"
  falsePositivesReviewed: "COUNT"
  hotspotsToReview: "COUNT"
  hotspotsSafeOrFixed: "COUNT"
  sandboxedIssues: "COUNT_IF_APPLICABLE"
  excludedRulesAndFiles: "RECORD_APPROVED_SCOPE"
capabilities:
  branchAnalysis: "VERIFIED_OR_PARTIAL_OR_NOT_ENTITLED"
  pullRequestAnalysis: "VERIFIED_OR_PARTIAL_OR_NOT_ENTITLED"
  securityReports: "VERIFIED_OR_NOT_ENTITLED_OR_UNTESTED"
  advancedSecurity: "CHECK_ENTITLEMENT_AND_SCAN"
  qualityGateCI: "VERIFIED_OR_INCOMPLETE"
otherScanners:
  semgrep: "RUN_AND_TRIAGE_STATUS"
  codeql: "RUN_AND_TRIAGE_STATUS"
  zap: "AUTHORIZED_SCOPE_AND_COVERAGE_STATUS"
decision:
  verdict: "PASS_FOR_TESTED_SCOPE_OR_FAIL_OR_REVIEW_OR_INCOMPLETE"
  owner: "ASSIGNED_TEAM"
  approver: "AUTHORIZED_ROLE"
  evidence: "RESTRICTED_ARTIFACT_REFERENCE"
  nextReview: "DATE_OR_TRIGGER"
~~~

### 40.2. Guide to reading the report

- **VERIFIED** requires exact version + entitlement + config + test proof.
- **PARTIAL** must state what is and is not supported.
- **NOT_ENTITLED** rests on edition/license/contract, not merely a permission error.
- **INCOMPLETE** states no conclusion is possible due to scan/build/server/feature-proof failures.
- **Accepted issues** remain in the risk backlog outside the quality gate.
- **False positives** require rationale, never used to sanitize dashboards.
- **Safe/Acknowledged hotspots** do not mean everything is fixed.
- **Scan pass** must bind to source SHA, rulesets, and data/authorization scope.
- **Owners and review dates** sustain validity over time.

### 40.3. Practical conclusion

A healthy SonarQube practice does not ask only **"How many alerts?"**, but **"Which alerts were fixed, which did the analyzer misjudge, which risks were properly accepted under authority, and which licenses/editions and checks actually ran?"**. When all four questions carry evidence, the Quality Gate becomes a valuable DevSecOps signal.

## Official references

Sources below are **vendor/standards documentation**; readers should match the version segment in URLs to their running instance. This lesson uses **SonarQube Server 2026.1 LTA** as reference without claiming it is the sole usable version.

- [SonarQube Server 2026.1 — Editing issues](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/issues/managing) — Accept, False positive, reopen, comments, bulk changes, and NOSONAR.
- [SonarQube Server 2025.6 — Issue management solution](https://docs.sonarsource.com/sonarqube-server/2025.6/user-guide/issues/solution-overview) — issue lifecycle, Accepted/FP/Fixed, and branch synchronization (reconcile with instance's 2026.1).
- [SonarQube Server 2026.1 — Introduction to issues](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/issues/introduction) — types, severities, code locations, and flows.
- [SonarQube Server 2026.1 — Managing Security Hotspots](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/security-hotspots) — To review/Acknowledged/Fixed/Safe and review steps.
- [SonarQube Server 2026.1 — Measures and metrics definitions](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/code-metrics/metrics-definition) — accepted_issues, false_positive_issues, security_hotspots_reviewed.
- [SonarQube Server 2025.6 — Project permissions](https://docs.sonarsource.com/sonarqube-server/2025.6/project-administration/setting-project-permissions) — Administer Issues, Administer Security Hotspots, and project access.
- [SonarQube Server 2025.6 — Advanced exclusions](https://docs.sonarsource.com/sonarqube-server/2025.6/project-administration/adjusting-analysis/setting-analysis-scope/advanced-exclusions) — rule×path issue exclusions.
- [SonarQube Server 2026.1 — Triaging issues in Sandbox](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/issues/triaging-issues-in-sandbox) — sandbox feature and gate exclusion conditions.
- [SonarQube Server 2026.1 — Connected mode](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/connected-mode) — syncing Accepted/FP/Quality Profiles to SonarQube for IDE.
- [SonarQube Community Build — Feature comparison table](https://docs.sonarsource.com/sonarqube-community-build/feature-comparison-table) — differences across Community Build, Cloud, and Server; branch/PR limits.
- [SonarQube Community Build — Analysis overview](https://docs.sonarsource.com/sonarqube-community-build/analyzing-source-code/analysis-overview) — main branch scanning and CI flow.
- [SonarQube Server 2025.1 — PR analysis](https://docs.sonarsource.com/sonarqube-server/2025.1/analyzing-source-code/pull-request-analysis/introduction) — commercial PR workflow (check running version).
- [SonarQube Server 2026.1 — Online license management](https://docs.sonarsource.com/sonarqube-server/2026.1/instance-administration/license-administration/online-license-management) — License Manager, editions, entitlements, activation, and additional features.
- [SonarQube Server 2026.1 — Server ID based license](https://docs.sonarsource.com/sonarqube-server/2026.1/instance-administration/license-administration/server-id-based-license-key) — server ID, license activation/migration.
- [SonarQube Server 2026.1 — Lines of Code](https://docs.sonarsource.com/sonarqube-server/2026.1/server-update-and-maintenance/monitoring/lines-of-code) — LOC quota, largest branch, license threshold.
- [SonarQube Server 2026.1 — Advanced Security Introduction](https://docs.sonarsource.com/sonarqube-server/2026.1/advanced-security/introduction) — Enterprise add-on, Advanced SAST, SCA, and entitlements.
- [SonarQube Server 2026.1 — Viewing dependencies](https://docs.sonarsource.com/sonarqube-server/2026.1/advanced-security/viewing-dependencies) — dependency analysis and SBOM per entitlement.
- [SonarQube Server 2026.1 — Regulatory reports](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/viewing-reports/regulatory-reports) — report availability/contents.
- [SonarQube Server 2026.1 — LTA release notes](https://docs.sonarsource.com/sonarqube-server/2026.1/server-update-and-maintenance/lta-to-lta-release-notes) — rule, analysis, reporting, and add-on changes across versions.
- [SonarQube Server — CI integration overview](https://docs.sonarsource.com/sonarqube-server/2025.3/analyzing-source-code/ci-integration/overview) — `qualitygate.wait` and scanner/Compute Engine behavior (verify matching version).
- [Semgrep Documentation](https://semgrep.dev/docs/) — cross-checking SAST rules and false-positive workflows.
- [CodeQL Documentation](https://codeql.github.com/docs/) — source-to-sink queries and code scanning.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — DAST proxy/scanner, scope, and authentication.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — runtime validation methodology.

**Key takeaway:** **False positive** is reserved for **analysis errors**; **Accepted** is **conditionally accepted unfixed risk/work**, while **Security Hotspot Safe** is a **contextual review conclusion**. A status turning the Quality Gate green does not mean code is safe. SonarQube capabilities count as **VERIFIED** only after confirming **product → version → edition → license/add-on → configuration → permission → test result**. For unfixed risks, preserve **owners, approvers, expiries, evidence, and reopen plans**, and pair Semgrep/CodeQL/ZAP plus scoped regression tests rather than expecting one tool to prove everything.
