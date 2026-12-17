# Responsibilities of Development, Security, and Operations Teams for Scan Results

## Lesson Objectives

In DevSecOps, an alert from a scanning tool is valuable only when the organization knows **who verifies, who decides risk levels, who fixes, and who retests**. This lesson focuses on dividing responsibilities across Development (Dev), Security (Security/AppSec), and Operations/Platform (Ops/Platform) when using **SAST** (Static Application Security Testing) and **DAST** (Dynamic Application Security Testing).

After this lesson, you can:

- Distinguish the roles of Dev, Security, and Ops across the lifecycle of a security finding.
- Read essential details from a scan result, verify exploitability, and handle *false positives*.
- Identify who owns fixing code, configuration, infrastructure, or deployment workflows.
- Design triage, remediation tracking, retesting, and risk control processes in CI/CD.
- Recognize when a finding must be escalated to incident response.

## 1. Scan Results Are Inputs to a Decision, Not the Final Conclusion

**SAST** inspects source code or program representations without running the application. Tools like **Semgrep** can detect dangerous code patterns, while **CodeQL** can trace data flows from untrusted sources to sensitive processing points. Results typically attach to files, lines of code, detection rules, and data paths.

**DAST** tests the **running** application via interfaces such as HTTP. **OWASP ZAP** can uncover insecure response configurations, abnormal input handling, or externally visible vulnerability indicators. Results typically attach to URLs, request methods, responses, and the scanned environment.

| Aspect | SAST (Semgrep, CodeQL) | DAST (ZAP) |
| --- | --- | --- |
| Inspected target | Source code and processing flows | Application running in an environment |
| Initial evidence | Code location, rule, data flow | Endpoint, request/response, session conditions |
| Question to verify | Is the code path reachable and is input data genuinely unsafe? | Is the observed behavior reproducible and risky in the application context? |
| Team typically involved first | Dev with AppSec | AppSec with Ops and Dev |
| Key limitation | May flag unreachable code or already protected flows | Scan coverage depends on paths, login privileges, config, and test data |

A **High** SAST finding does not automatically prove the application is being exploited. Likewise, ZAP reporting no bugs does not prove the application is safe: ZAP evaluates only the features and states it can reach. Therefore, teams must record **confidence, impact, and verification evidence**, rather than merely forwarding alert lists.

### Minimum Data to Read from a Scan Result

| Field | How it is used |
| --- | --- |
| Tool, rule, and check type | Identify Semgrep, CodeQL, or ZAP; know what suspected behavior is flagged |
| Application ID, version, and environment | Know which repository, commit/build, and staging/production it belongs to |
| Code location or endpoint | Find the technical owner and path to reproduce |
| Severity, confidence | Use as an initial hint; re-verify in context |
| Sanitized evidence | Enough for the fixer and retester to understand the phenomenon |
| Status, assignee, and due date | Ensure results do not get lost after the scan |

Never attach passwords, access tokens, session cookies, real personal data, or full responses containing secrets into tickets and CI logs.

## 2. Which Responsibilities Does Each Team Own?

### Development Team (Dev)

Development **owns the behavior and security quality of application code**:

1. Receive alerts belonging to the repository, service, or component they maintain; identify relevant branch, commit, feature, and call flows.
2. Inspect reachability of the code snippet, untrusted data sources, authentication/authorization conditions, and existing controls.
3. Fix the root cause in code: use parameterized queries, enforce server-side access checks, context-encode outputs, handle inputs safely, or replace vulnerable libraries.
4. Add appropriate regression tests; send the fix through code review, re-run SAST, and coordinate DAST retesting when needed.
5. Document clear rationale when proposing a false positive; never delete scan rules or ignore alerts merely to turn the pipeline green.

The direct owner is typically the **service/code owner**, while the engineering lead ensures execution, review, and timely completion.

### Security Team (Security/AppSec)

Security **owns the risk assessment methodology and detection process quality**:

1. Select, review, and tune SAST/DAST rulesets according to tech stack, asset scope, and threat model.
2. Verify high-impact or disputed findings; cross-check code flows, live runtime behavior, and mitigations.
3. Prioritize by exploitability, exposure, affected data, and business impact; help Dev/Ops determine remediation options.
4. Confirm *false positive* conclusions with evidence; govern exceptions with rationale, approvers, and expiration dates.
5. Define pipeline blocking criteria, remediation SLAs, escalation paths, and tracking of remaining risk.
6. Re-verify critical vulnerabilities and improve rules when missed flaws (*false negatives*) are discovered.

Security **does not replace code or infrastructure owners** in implementing fixes; it provides specialized guidance and ensures risk decisions rest on evidence.

### Operations/Platform Team (Ops/Platform)

Operations **owns execution conditions, deployment configuration, and tool reliability in the pipeline**:

1. Configure scan jobs in CI/CD; manage access permissions, tool versions, compute resources, schedules, and result storage.
2. Provision authorized DAST test environments: URLs, certificates, test accounts with appropriate permissions, test data, and endpoint scope.
3. Protect scanner secrets; manage report viewing permissions; enforce retention limits and strip sensitive data from logs.
4. Fix issues in ingress, reverse proxies, TLS, header configurations, containers, IaC, runtimes, or observability systems.
5. Monitor job health and report quality; notify when scanners fail to run, lose permissions, fail login, or scan only part of the system.
6. Deploy patched versions, coordinate rollbacks when needed, and provide live configuration evidence for retesting.

Do not run active DAST that can mutate data or impose heavy load on production without appropriate scope and safeguards. Dedicated staging is usually the proper venue for intrusive tests.

### Risk Owner and Product Owner

The three technical teams can analyze and recommend, yet **the decision to accept a confirmed vulnerability** must rest with the person authorized to own risk for the system or product under organizational policy. That owner must understand the impact, temporary mitigations, remediation deadline, and residual risk. Risk acceptance is not equivalent to a false positive conclusion.

### Example RACI Matrix

RACI: **R** = executes (*Responsible*), **A** = final decision owner (*Accountable*), **C** = consulted, **I** = informed. This is an illustrative model; organizations must tailor it to actual ownership.

| Activity | R | A | C | I |
| --- | --- | --- | --- | --- |
| Triage a SAST alert in application code | Dev | Dev Lead | AppSec | Ops |
| Evaluate and confirm high-risk severity | AppSec | Security Lead | Dev, Ops | Product Owner |
| Fix and regression-test in code | Dev | Dev Lead | AppSec | Ops |
| Fix runtime, ingress, IaC configuration | Ops | Ops Lead | Dev, AppSec | Product Owner |
| Maintain scan jobs, permissions, reports in CI/CD | Ops/Platform | Platform Lead | AppSec, Dev | Service teams |
| Approve time-bound risk acceptance | Risk Owner | Risk Owner | AppSec, Dev, Ops | Stakeholders |
| Confirm fix eliminated the finding | Fix Owner | Owning Team Lead | AppSec | Product Owner |

For critical or disputed findings, AppSec should participate in re-verification before closure. One person may wear multiple hats in small teams, yet **accountability and approval authority must still be explicitly documented**.

## 3. Finding Handling Lifecycle

~~~mermaid
flowchart TD
    A["Scanner produces results"] --> B["Aggregate, tag assets, and deduplicate"]
    B --> C["Dev / Security / Ops verify evidence"]
    C --> D{"Conclusion?"}
    D -->|False positive| E["Record rationale, evidence, exclusion scope"]
    D -->|Duplicate| F["Link to original finding"]
    D -->|Confirmed vulnerability| G["Assess risk, assign owner"]
    D -->|Insufficient data| H["Gather more data and rescan"]
    H --> C
    G --> I{"Fixable within SLA?"}
    I -->|Yes| J["Fix code / config and test"]
    I -->|Not yet| K["Propose mitigation or time-bound exception"]
    K --> L["Risk owner approves"]
    L --> J
    J --> M["Rescan and verify results"]
    M -->|Still vulnerable| J
    M -->|Resolved| N["Close ticket, archive evidence"]
    E --> O["Close as false positive"]
    F --> P["Track via original ticket"]
~~~

**Step 1 — Collect and normalize.** The pipeline exports reports or sends results to a finding management system. Each item must link to its asset, version, tool, and owner. Deduplicate repeat reports of the same flaw by rule, location/path, and context; never merge two distinct bugs solely because they share a CWE label.

**Step 2 — Verify (triage).** The assignee inspects evidence and impact scope. For SAST, trace inputs, dangerous sites, sanitizers, and execution reachability. For DAST, confirm endpoint, login permissions, responses, repeatability, and environment. If data is lacking, set status to *Needs information* rather than closing prematurely.

**Step 3 — Prioritize.** Scanner-supplied scores are an input signal. Also weigh real exploitability, authentication requirements, Internet exposure, data sensitivity, achievable privileges, and existing controls. Security and the system owner set final priority per policy.

**Step 4 — Assign.** The ticket must specify owner, due date, remediation direction, and completion criteria. If the root cause is in code, Dev owns it; if in TLS/proxy/IaC, Ops owns it; if unclear, AppSec coordinates to prevent ticket ping-pong.

**Step 5 — Remediate and test.** The fixer updates code/config, adds regression tests, gets review, and deploys to an appropriate test environment. A patch is done only when verifiable evidence exists.

**Step 6 — Retest.** Re-run the exact SAST rule or DAST check on the patched version. For critical cases, verify both the root cause and related behavior to avoid merely silencing the scanner while the bug remains.

**Step 7 — Close and monitor.** Close upon verified resolution, or record exact conclusions: *false positive*, *duplicate*, *accepted risk*. Exceptions and temporary mitigations must carry review dates; reopen assessment upon expiration.

Ticket statuses can follow: **New → Triaging → Confirmed → In progress → Pending retest → Resolved**; side branches include **False positive**, **Duplicate**, **Needs information**, and **Risk accepted (expires on …)**. Status names may vary by issue tracker, but meanings must stay consistent.

### Sample Ticket Fields

~~~yaml
finding_id: SEC-142
source: Semgrep
test_type: SAST
service: checkout-api
reference: "commit abc123, src/orders.py:87"
suspected_issue: "SQL query concatenated from input"
severity_from_scanner: HIGH
validated_risk: "High - path reachable via API"
state: Confirmed
owner: "checkout-api dev team"
due_date: "Per internal SLA"
evidence: "Link to access-restricted report"
fix_plan: "Replace concatenated query with parameterized query"
retest: "Re-run SAST rule and integration tests"
~~~

Data in this example is hypothetical. In real systems, tickets should also link to the fix, retest evidence, and decision history; never copy sensitive report data into public fields.

## 4. Assigning Work Across Three Practical Scenarios

### Scenario A — Semgrep Detects a Concatenated SQL Query

Semgrep flags Python code taking a user-entered `email` and concatenating it directly into SQL. Dev inspects the input entry point, verifies the query is actually invoked from an API, and checks existing controls. AppSec assists in confirming SQL injection risk if input is not safely bound.

Illustrative fix implemented by **Dev**:

~~~python
# Before: external data is concatenated into the SQL statement
query = "SELECT id FROM users WHERE email = '" + email + "'"

# After: pass parameters separately to the database driver
cursor.execute("SELECT id FROM users WHERE email = ?", (email,))
~~~

Placeholders and parameter syntax depend on the database driver; the example uses question-mark style. Dev adds tests confirming special inputs are treated as data rather than interpreted as SQL. AppSec reviews the fix approach and scan results. Ops ensures the patched version is deployed. **Never disable the Semgrep rule simply because the bug was identified.**

If CodeQL also reports the same flow from input to query, the triager links both results to **one root cause** while retaining both pieces of evidence; avoid creating two separate fix tickets.

### Scenario B — ZAP Detects Missing HTTP Strict Transport Security

ZAP scans an HTTPS application on staging and reports some responses missing the **Strict-Transport-Security** header. AppSec verifies the alert applies to the right host, HTTPS flow, and specific responses, avoiding conclusions from unrepresentative observations. Ops determines the header is managed by the ingress or reverse proxy and updates configuration accordingly. Dev participates if the header is emitted at the application layer or HTTP/HTTPS redirects need changes.

Post-deployment, Ops provides the endpoint and config version; AppSec re-runs the ZAP check or verifies live responses. Close the ticket only when the exact host and path return the expected header. Configuring HSTS requires evaluating all subdomains before enabling scope-widening options.

### Scenario C — Alert Appears Only on an Admin Route

CodeQL flags a seemingly dangerous data path in an administrative feature. Dev notes the API is protected by RBAC. You cannot immediately conclude *false positive* just because the URL contains "admin." The team must verify **server-side** permission controls, all caller paths, and bypass possibilities. If risk persists, Dev must fix it; if complete evidence proves the path cannot reach dangerous conditions, AppSec may agree to a tightly scoped false positive. Exclusion scopes/rules must remain narrow enough that future alerts still fire on other code paths.

## 5. Handling False Positives, Accepted Risk, and Duplicates

| Conclusion | Nature | Required action | Who decides? |
| --- | --- | --- | --- |
| **True positive** | Confirmed dangerous behavior or vulnerability condition | Fix, mitigate, and retest | Component owner, consulting AppSec |
| **False positive** | Rule alerts, yet evidence proves risk does not exist in evaluated context | Document analysis, evidence, and scope bounds; consider rule tuning | Dev/Ops supplies evidence, AppSec confirms when needed |
| **Duplicate** | Multiple findings share the same root cause | Link to original ticket; preserve all evidence sources | Triager |
| **Accepted risk** | Real vulnerability approved for deferred remediation per policy | Document impact, compensating controls, approver, expiration date | Authorized Risk Owner |
| **Needs information** | Insufficient verification data or scan lacked permissions/scope | Gather traces, redacted logs, permissions, or rescan | Triager coordinating Dev/Sec/Ops |

When proposing a **false positive**, answer four questions:

1. Which assumption does the rule rely on (untrusted input, missing permission check, reachable path...)?
2. What evidence refutes that assumption **on the exact version and flow under review**?
3. Who reviewed the conclusion, and could future code/config changes invalidate it?
4. Can you tune the rule, update the baseline, or add a suppression **with narrow scope and clear reason** instead of disabling checks project-wide?

For exceptions, record the owner, conditions, and expiration date. For example: approving a two-week delay on a patch because it requires an inter-service protocol change, while applying temporary access restrictions and scheduling a retest. Never use the "false positive" label to mask an unfixed vulnerability.

## 6. Embedding Responsibilities Into CI/CD

In CI/CD, scan results must become part of the development feedback loop while avoiding disruptions from tool misconfigurations or unverified alerts.

| Timing | Appropriate scan | Lead and output |
| --- | --- | --- |
| On PR creation or update | Fast SAST focused on new changes | Dev reviews findings in diff; Platform ensures jobs and reporting work |
| Post-merge or scheduled | Full SAST with Semgrep/CodeQL per project capabilities | AppSec reviews rules/coverage; Dev takes valid findings |
| Post-staging deploy | ZAP with approved URLs, login sessions, and test limits | Ops prepares environment; AppSec runs/guides triage; Dev fixes app bugs |
| Pre-release | Aggregate open findings, time-bound exceptions, retest status | Release and risk owners decide per policy |

Example control flow:

~~~mermaid
flowchart LR
    PR["Pull request"] --> SAST["Semgrep / CodeQL"]
    SAST --> TRIAGE["Triage new alerts"]
    TRIAGE --> GATE{"Meets release policy?"}
    GATE -->|Yes| STAGING["Deploy staging"]
    GATE -->|No| FIX["Dev fixes or submits exception"]
    FIX --> SAST
    STAGING --> ZAP["ZAP within authorized scope"]
    ZAP --> VERIFY["AppSec + Dev/Ops verify"]
    VERIFY --> RELEASE["Pre-release evaluation"]
~~~

Execution principles:

- **Block on agreed criteria:** e.g., block PRs with **new, confirmed** Critical/High findings on critical execution paths. Specific policies may require triaging unverified alerts depending on risk; no single threshold fits every organization.
- **Separate "scan failed" from "scan found issues":** a job failing due to missing permissions, timeout, or unreachable ZAP does not mean zero vulnerabilities. Report coverage status and handle tool failures separately.
- **Maintain a controlled baseline:** older assigned findings with remediation plans can be tracked separately to avoid burying new findings; a baseline is not a permanent exemption from fixing.
- **Protect DAST scan environments:** provision least-privilege test accounts sufficient to cover features, isolate data, configure rate limits, explicitly mark out-of-scope URLs/endpoints, and avoid operations impacting real data.
- **Restrict report access and retention:** reports can leak code structure, internal paths, or session details; use access-controlled artifact stores, redact secrets in logs, and share only authorized links.
- **Tie clear operational accountability:** Platform keeps pipelines running and delivering results; AppSec ensures rules/policies add value; Dev/Ops ensures valid findings are fixed where owned.

### SLAs and Escalation

Organizations should publish separate **triage** and **remediation** SLAs, differentiated by severity and environment. The table below is **only an example internal policy**, not a default SLA of Semgrep, CodeQL, ZAP, or a mandatory standard:

| Verified priority | Example triage SLA | Example remediation SLA |
| --- | --- | --- |
| Critical | Within 4 business hours | Within 72 hours |
| High | Within 1 business day | Within 14 days |
| Medium | Within 5 business days | Within 30 days |
| Low | Within 10 business days | Per maintenance schedule |

When a finding shows signs of **active exploitation, secret exposure, or production impact**, teams must escalate immediately to the appropriate incident response workflow, preserve evidence, and coordinate with incident commanders. Never wait out routine ticket SLAs.

## 7. Measuring Effectiveness by Remediation Outcomes

Never rely on "total scan alerts" as the sole success metric. A team can lower alert counts by narrowing scan scope or disabling rules while actual risk rises.

Useful metrics include:

- **Triage time:** from finding creation to conclusion and owner assignment.
- **MTTR by risk level:** time from confirmation to passing retest of the fix.
- **Overdue finding rate:** count and age of unresolved confirmed vulnerabilities.
- **Reopen rate after remediation:** recurring findings or failed retests, helping improve fix quality.
- **False positive rate and root causes:** overly broad rules, missing configuration context, or unsuitable scan sessions.
- **Actual coverage:** percentage of repositories scanned with SAST, functional paths/authenticated sessions reached by DAST, and job success rate.
- **Expiring or expired exceptions:** ensures risks are reviewed rather than forgotten.

Metrics should be reviewed periodically to refine rules, train Dev, improve DAST configuration, and prioritize security debt. When analyzing trends, note changes in scope, tools, and scan counts to avoid flawed comparisons.

## 8. Responsibility Assignment Exercise

Suppose the pipeline for an ordering service produces three results:

1. **CodeQL** reports untrusted data flowing to a data query in a reachable API.
2. **ZAP** reports missing security headers on several HTTPS responses in staging, while response headers are managed by ingress.
3. **Semgrep** reports legacy code already removed from the current release's execution path, though execution-flow details were not provided.

Identify the triager, who fixes or provides evidence, how to re-verify, and the appropriate status.

| Finding | Recommended handling |
| --- | --- |
| 1. CodeQL: data-flow risk | Dev traces and fixes code, AppSec confirms risk level; re-run CodeQL and regression tests |
| 2. ZAP: ingress header | AppSec verifies endpoint/impact; Ops fixes config and deploys; check response, re-run ZAP test |
| 3. Semgrep: claimed unreachable code | Dev supplies reachability evidence; AppSec verifies before concluding *false positive*; keep *Needs information* if data is insufficient |

In all three scenarios, **the person receiving the alert is not always the fixer**, yet every finding must have a technical owner, a risk decision-maker, and a defined way to prove final resolution.

## 9. Pre-Closure Checklist for a Finding

- [ ] Asset, version, tool, code location or endpoint, and appropriate evidence are recorded.
- [ ] Actual severity is verified and the remediation owner is explicitly recorded.
- [ ] If a real vulnerability, the root cause is fixed or an approved, time-bound exception exists.
- [ ] If a false positive, rationale, evidence, and scope bounds are documented; not ignored arbitrarily.
- [ ] Appropriate scans/tests were re-run on the fixed version and passing evidence is archived.
- [ ] If results affect CI/CD, baseline, rules, or policies were updated per approved process.
- [ ] No secrets or sensitive data are exposed in shared tickets, logs, and reports.

**Takeaway:** Dev owns fixing application behavior; Security owns guidance and risk verification; Ops owns environment, configuration, and running scans. The loop closes only when results have been assigned, resolved, and verified.
