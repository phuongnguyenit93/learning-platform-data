# Pentest Report

A **pentest report** (*penetration test report*) is a document presenting the **objectives, scope, methodology, testing activities, verified security findings, evidence, risk assessment, limitations, and remediation actions** of an authorized penetration test. A good report is not merely a list of vulnerabilities, CVSS scores, or scanner screenshots: it helps stakeholders understand **what was tested, what was proven, what could not be tested, what the risk is to business objectives, and who must do what next**.

In a Java online learning platform, a pentest team might discover that a teacher in Tenant A can swap a class ID in an API request and view Tenant B's grade data. The report must describe safe evidence for **Broken Object Level Authorization (BOLA)**, the preconditions for the behavior to occur, the impact on student data, the scope of APIs/workers/storage tested, the likelihood of similar paths existing, a substantiated root cause, remediation direction, owner, and how to retest. Writing only "IDOR – High – add permission check" leaves developers, product owners, and assessors unsure **which resources, actors, states, and side effects** must be protected.

This lesson belongs to the **Penetration testing** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module's goal is *building an evidence-based approach to assess whether a system meets security objectives—from risk analysis, requirements, and security controls to testing, auditing, and finding remediation; and learning to run a continuous security assurance program across development and operations*. Therefore, the pentest report serves as **a key link in security assurance**, connecting security requirements and threat models to tests, evidence, remediation, retesting, residual-risk decisions, and continuous monitoring.

**Core message:** A pentest report must be **traceable, accurate in scope, actionable, protective of sensitive data, and honest about the level of assurance**. A pentest that "found no critical flaws" does not prove the system has no vulnerabilities—especially when assets were excluded from scope, tests were blocked, credentials expired, or testing time was limited.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain the purpose of a pentest report within a security assurance process, distinct from scanner outputs, vulnerability inventories, and audit certificates.
2. Identify reader groups: executive leadership, product/risk owners, engineering, platform/SRE, AppSec, SOC, auditors, and suppliers.
3. Gather proper inputs: authorization, Rules of Engagement (RoE), target inventory, architecture, credentials, test windows, test logs, findings, and evidence.
4. Write an **executive summary** clearly stating risk/business impact and priorities, without excessive jargon or claims of "absolute security."
5. Describe **scope/constraints/exclusions/test coverage** to avoid extrapolating conclusions beyond what was tested.
6. Document methodology by test type and assurance objective, citing reference versions/methods where applicable without turning a framework name into a certification.
7. Distinguish **observation, candidate finding, confirmed vulnerability, false positive, duplicate, not applicable, and insufficient evidence**.
8. Write a technical finding containing ID, affected assets, prerequisites, expected/actual, safe reproduction, evidence, root cause, risk, remediation, and retest criteria.
9. Apply severity/priority based on exploit preconditions, likelihood, impact, business context, confidence, and existing controls.
10. Understand the role of CVSS/CWE/CVE/OWASP mappings without treating automated scores as business risk decisions.
11. Use screenshots, redacted requests/responses, logs, and artifact references as evidence with **integrity, provenance, privacy, and traceability**.
12. Write reports for Java/Spring/API cases, cross-tenant BOLA, async workers, secrets, TLS/cloud configurations, and dependency findings.
13. Distinguish **root-cause remediation, compensating controls, mitigation, and risk acceptance** in recommendations.
14. Design retest criteria: fix present in the exact release/deployed digest, original behavior eliminated, and positive/negative/side-effect tests passing.
15. Analyze limitations: unknown reachability, test data, authentication, asset discovery, scanner health, third parties, multi-region, and point-in-time testing.
16. Build Claim–Argument–Evidence (CAE), traceability matrices, report QA, review/approval, controlled distribution, and versioning.
17. Propose action plans, owners, policy-driven target dates, exceptions, escalation, and monitoring so findings are not lost after sending a PDF.
18. Design dashboards/metrics with accurate denominators and statuses, avoiding "zero findings" as a measure of absolute safety.
19. Complete practice exercises writing an executive report, technical appendix, evidence record, and retest addendum.

## 2. What Is a Pentest Report, and What Is It Not?

### 2.1. Definition in the Assurance Lifecycle

A pentest report is the **deliverable of an authorized, scoped testing engagement**, encompassing:
- Target objectives/risk scenarios addressed by the testing team.
- Tested targets, timestamps, environments, access paths, and boundaries.
- Methodology and test types executed.
- Positive outcomes, negative evidence, findings, and observations.
- Evidence sufficient for independent review.
- Impact and confidence assessments.
- Actionable remediation plans ready for implementation.
- Assumptions, constraints, and residual uncertainty.
- Review, distribution, and retesting procedures.

### 2.2. Not Automatically Equivalent to Other Documents

| Document / Activity | Typical Purpose | Limitations When Used in Place of a Pentest Report |
|---|---|---|
| **DAST scanner output** | Logs tool detections across crawled targets | Does not verify business logic, impact, or asset population |
| **SAST report** | Analyzes source code/data flows | Does not prove exploit preconditions or deployed behavior |
| **SCA/SBOM report** | Inventories components and maps advisories | Does not prove a library has an exploitable path |
| **Vulnerability register** | Tracks findings/owners/statuses over time | May omit engagement reproduction/methodology/scope |
| **Threat model** | Predicts risks and attack paths before/across SDLC | Does not prove controls were successfully tested |
| **Audit/compliance report** | Assesses a set of criteria/controls in a period | Does not automatically include pentest-style technical tests |
| **Red team report** | Describes adversary campaigns and detection/response outcomes | Different objectives/methods; may not cover all weaknesses |
| **Incident report** | Investigates an event that actually occurred | Simulated pentests do not prove a real breach happened |
| **Retest report** | Verifies fixes for known findings | Does not substitute for a full new scoped pentest |
| **Executive summary** | Communicates risks/actions to leadership | Insufficient for developers to reproduce and fix bugs |

### 2.3. Why a Polished Report Does Not Equal Strong Assurance

A report packed with charts and severity tables can still be weak if:
- It omits which image/build was tested.
- It omits which endpoints/roles/tenants were covered.
- It merely dumps untriaged scanner alerts.
- It lacks original evidence or a test oracle.
- It equates high scanner severity with high business impact.
- It embeds raw student data/tokens in appendices.
- It lacks owners, acceptance criteria, or a retest plan.
- It silently drops unknown/unreachable targets from the denominator.
- It labels the entire system "secure" despite narrow scope.

**Conclusion quality depends on evidence quality and scope definition, not report length or visual polish.**

## 3. Audiences and Questions to Answer

### 3.1. A Multi-Layered Report

| Reader | Primary Question | Needed Content |
|---|---|---|
| **Executive / CISO** | Top risks, impact, and investment priorities? | Executive summary, top risks, roadmap, uncertainty |
| **Product / Business Owner** | Which features/data/customers are impacted? | Business scenarios, affected workflows, decision points |
| **Risk / Compliance Owner** | Which control objectives have/lack evidence? | Scope, mappings, residual risk, exceptions, CAE |
| **Developer / Tech Lead** | Where to reproduce and how to fix root cause? | Technical finding details, code/config suggestions, tests |
| **Platform / SRE** | Which image/config/cluster/secret must change? | Affected infrastructure, deployment proof, rollback risk |
| **AppSec / Assessor** | How trustworthy are the results? | Methods, tools, coverage, evidence, limitations |
| **SOC / Incident Response** | Signs of real exploitation? What to monitor? | Attack patterns, logging gaps, detection advice |
| **Auditor / External Reviewer** | Independent testing, lineage, and approvals? | Evidence refs, methodology, peer review, statuses |
| **Supplier / Third Party** | Which vendor component has an issue needing action? | Redacted product-specific details, safe disclosure |

### 3.2. Two-Tier Structure

**Executive tier:** concise, clear, light on technical jargon; expresses risks, consequences, decisions, priorities, limitations, and owners.

**Technical tier:** detailed enough to reproduce in an authorized environment, fix code/configs, and write tests; includes evidence IDs, assets, redacted requests, behavior, confidence, and acceptance criteria.

A report with only an executive summary fails to support remediation; a 500-page scanner log fails risk governance.

### 3.3. Using Accurate Probabilistic and Scoped Language

Write:
- "Across 12 tested routes in staging release R, two paths allowed unauthorized actors to initiate grade-export jobs."
- "Role-check controls exist, yet actor–resource relationship enforcement was not demonstrated on the export workflow."
- "No additional variants were observed within the executed endpoint/role test matrix."

Avoid:
- "The entire system can be hacked."
- "No other vulnerabilities exist."
- "Completely secured."
- "No CVEs, therefore safe."
- "Server returned 403, so everything is fixed."

## 4. Reporting Lifecycle from Pre-Test to Post-Test

~~~mermaid
flowchart TD
    A["Engagement charter + written authorization"] --> B["ROE, scope, critical assets, test objectives"]
    B --> C["Methodology + test case coverage matrix"]
    C --> D["Controlled testing + raw evidence"]
    D --> E["Triage + validate findings"]
    E --> F["Risk contextualization + root cause"]
    F --> G["Executive + technical draft"]
    G --> H["Peer QA / evidence and privacy review"]
    H --> I["Stakeholder factual review"]
    I --> J["Approved report + controlled distribution"]
    J --> K["Finding tracker + owners + deadlines"]
    K --> L["Remediation + retest addendum"]
    L --> M["Residual risk + continuous assurance"]
~~~

### 4.1. Inputs

- Approved written authorization and RoE version.
- Contacts/communications and emergency stop plan.
- Asset/service/deployment inventory.
- Security goals and prioritized threat scenarios.
- Role/tenant/data fixtures and test identities.
- Scan policy/test plan, tools, and versions.
- Evidence captured within the permitted time window.
- Original observations, verified results, false positives, and gaps.
- Relevant architecture, data flows, risk owners, and asset owners.

### 4.2. Outputs

- Reviewed/approved report with version and classification.
- Executive summary, scope/methodology/results.
- Detailed findings and evidence references.
- Risks/owners/prioritized remediation roadmap.
- Explicit exclusions/coverage/assurance limits.
- Machine-readable finding register if used by the organization.
- Retest/verification plan and finding statuses.
- Changelog/audit trail and secure delivery record.
- Open questions and follow-up owners.

### 4.3. A Report Is a Point-in-Time Document

A November pentest does not reflect December state after deployments or new APIs; a fixed flaw can return upon rollback. Thus reports must record:
- Engagement period.
- System versions/target build digests.
- Report issue/revision date.
- Findings as of the testing date.
- Separate retest date/status.
- Historical status log without silently overwriting the original.
- Reassessment triggers when scope/threats change.

## 5. Legal, Authorization, and Rules of Engagement (RoE)

### 5.1. Describe Only Authorized Tests

A report must cite **enough metadata to prove permission and scope**, without necessarily reproducing entire contracts/secrets:
- Authorizing organization and authority (per shareable metadata).
- Testing provider/team and contacts.
- In-scope IPs/hosts/apps/repos/cloud tenants.
- Out-of-scope systems/services/vendor APIs.
- Testing window and rate/throughput constraints.
- Allowed/prohibited techniques.
- Authentication/user roles/test accounts.
- Restrictions: destructive data changes, DoS, social engineering, data exfiltration.
- Emergency pause/escalation and responsible parties.
- Data handling/retention/report distribution obligations.
- Change-control/third-party approvals where applicable.

### 5.2. Safe Evidence Instead of Proving via Real Harm

In the report:
- Use synthetic profiles, class/grade fixtures, and test buckets.
- Prove exposure of one synthetic record rather than exporting thousands of profiles.
- Use redacted screenshots; never store raw cookies/tokens.
- Describe minimal PoCs reproducible in an authorized lab.
- Never demand scans that overload production.
- Never attempt bypassing vendor services without authorization.
- Halt and escalate if signs of a real incident appear.
- Log cleanup/deletion of test data and environment state.

### 5.3. Pentesting Does Not Inherently Include Every "Hacker" Activity

Examples of testing that may **not** be authorized:
- Employee phishing.
- Physical access.
- Broad password spraying.
- DoS/resource-exhaustion stress tests.
- Brute forcing or destructive exploitation.
- Extracting live data.
- Pivoting into third-party networks.
- Exploiting production databases.
- Testing unlisted credentials.
- Actions outside the agreement.

Reports must state **not tested** rather than claiming zero risk in those areas.

## 6. Scope and Asset Population

### 6.1. Four Questions

1. **What:** which apps, URLs, APIs, services, clusters, environments, versions, and accounts?
2. **Who:** which actors/roles/tenants/test identities and business privileges?
3. **When:** tested in which window, before/after which releases or feature flags?
4. **How deep:** scanning only, authenticated flows, business logic, exploit validation, limited internal lateral movement?

A scope reading "pentest Learning Platform" is too vague to defend any conclusion.

### 6.2. Illustrative Scope Matrix

| Target | In Scope? | Permitted Testing | Limits |
|---|---|---|---|
| Learning API staging R | Yes | Auth/API business logic, non-destructive testing | Synthetic students/teachers |
| Report worker staging R | Yes | Queue/job ownership, output file scope | Bounded job volume |
| Grade download service | Yes | Cross-tenant access, signed URL policy | No real data downloads |
| Admin portal staging | Partial | Authorization and session | Approved admin account only |
| Production public gateway | Limited | Non-invasive config/headers/TLS checks | No fuzz/DoS outside ROE |
| Production DB | No | No direct access/scanning | Findings via sanctioned test/lab |
| Third-party email service | No | Review boundary/config, no vendor pentest | Separate supplier evidence |
| Legacy report export | Unowned | Untested pending authorization | Explicit coverage gap |
| Mobile app release | Out of engagement | Not assessed | Cannot claim protected |
| DR/standby region | Only if listed | Per authorization | Otherwise note untested |

Values are **illustrative**, not a real inventory.

### 6.3. Avoid Confusing "Narrow Scope" with "Low Risk"

Legacy export may be out of scope due to missing permission yet still pose high-impact risk. Reports should distinguish:
- **Out of scope by contract:** engagement not authorized to test.
- **Not tested despite in scope:** constraints/tool failure.
- **Not applicable:** evidenced rationale that requirement does not apply.
- **Not discovered:** unknown asset inventory gap.
- **Decommissioned:** evidenced that asset no longer exists.
- **Vendor managed:** shared responsibility/third-party limitation.

Never silently strip "unreachable" assets from the denominator to claim 100% coverage.

## 7. Pentest Methodology and Coverage Depth

### 7.1. Methodology Is Not Certification

Reports may reference **OWASP Web Security Testing Guide (WSTG)**, **OWASP API Security Top 10**, **OWASP ASVS**, **NIST SP 800-115**, or other structured pentest methodologies to organize objectives and test cases. Each document differs in scope and purpose; note **versions and applied sections** when mapping. Simply citing OWASP/NIST does not prove all tests ran or full framework compliance.

### 7.2. Sample Test Categories

| Category | Objective | Evidence |
|---|---|---|
| In-scope asset discovery | Identify reachable endpoints/components | Inventory, API routes, constraints |
| Authentication/session | Auth, lifecycle, recovery, cookies/tokens | Test identities, sessions, negative tests |
| Authorization/tenant isolation | BOLA/BFLA/field-level/workflow permissions | Actor–resource matrix and side effects |
| Input/output handling | SQLi/XSS/template/path/serialization | Safe reproductions and code/context review |
| Server-side integrations | SSRF, redirects, third-party trust | Controlled test endpoints, egress observations |
| Business logic | Rates/limits, step ordering, approvals, integrity | Workflow assertions |
| File upload/download | Content bounds, private storage, object access | File IDs/storage permissions |
| Crypto/TLS/session transport | Endpoint config and trust | TLS config report, approved client tests |
| Cloud/container/API gateway | Effective access policies | IAM/config/runtime scope |
| Secrets and logging | Leakage and audit accuracy | Synthetic canaries, redacted logs |
| Availability/resilience | Bounded resource behavior per ROE | Sandbox/load ceiling evidence |
| Detection/response | Security events/alerts if in scope | Synthetic event correlation |
| Regression | Changes do not reintroduce known weaknesses | Existing/updated test results |

### 7.3. Execution Depth

Distinguish statuses:
- **Planned:** included in test plan.
- **Executed:** test actually ran with preconditions met.
- **Passed:** expected in-scope security behavior met.
- **Failed:** violation observed.
- **Blocked:** missing credentials/dependencies.
- **Inconclusive:** insufficient results.
- **Not run:** unexecuted.
- **Not applicable:** documented out-of-scope rationale.
- **Restricted:** ROE prohibits that test type.

Never count **Planned/Not Run/Blocked/Inconclusive** as Passed.

## 8. Measurable Test Coverage Inventory

### 8.1. Purpose

Reports must show **what the team tested**, not just where bugs turned up. For example:
- 12/15 approved API operations tested authenticated.
- 3 operations blocked due to session expiry.
- 2/4 roles underwent cross-tenant negative tests.
- 1/2 export channels verified downstream file permissions.
- Production DR region excluded by ROE.

These are **illustrative hypotheticals**, never presented as real results.

### 8.2. Coverage Dimensions

| Dimension | Question |
|---|---|
| Assets | How many services/hosts/regions in the target population? |
| Endpoints | How many HTTP methods/routes or RPC operations actually tested? |
| Actors | Do test accounts represent required roles and permission states? |
| Tenants/resources | Are owner/non-owner/cross-tenant pairs included? |
| Workflows | Covered API → queue → worker → storage/download? |
| Security requirements | Which tests prove which controls? |
| Techniques | Automated scans, manual logic tests, config checks? |
| Time | Tested before/after which changes, credentials, or feature flags? |
| Tool health | Any auth failures, 429s, WAF blocks, or tool crashes? |
| Data | Are synthetic fixtures valid and safe? |
| Deployment | Which image/build/config identity was tested? |
| Exceptions | Any untested or blocked areas remaining? |

### 8.3. Coverage Is More Than a Percentage

"95% route coverage" does not prove strong authorization testing if 95% are public health endpoints. **Risk-weighted coverage** focuses on sensitive paths—grades, submissions, role changes, payments, exports—while disclosing denominators and excluded assets.

## 9. Recommended Report Structure

### 9.1. Cover Page / Metadata

At minimum:
- System/engagement name and report ID.
- Commissioning org / executing team per sharing permissions.
- Classification level (confidentiality/classification).
- Version, issue date, testing period.
- Target environment/release.
- Approvers/reviewers and distribution list.
- Contact for high-risk escalation.
- Document change history.

### 9.2. Functional Table of Contents

1. Executive summary.
2. Business context and objectives.
3. Scope, exclusions, and assumptions.
4. Written authorization/RoE reference.
5. Methodology, tools, and validation methods.
6. Coverage matrix.
7. High-level risk/findings summary.
8. Detailed findings and evidence.
9. Cross-cutting root causes and risk themes.
10. Prioritized remediation roadmap.
11. Remediation ownership and timelines.
12. Retest/verification plan.
13. Residual risk, limitations, and unknowns.
14. Claim–Argument–Evidence / control traceability (when part of an assurance program).
15. Appendices: sanitized evidence, technical configurations, references.
16. Report versioning/approval/secure distribution.

### 9.3. Summary and Details Must Stay Consistent

If the executive summary states "2 High findings," the technical appendix must match exact finding IDs and severity metadata; if a finding drops priority after factual review, update every occurrence while keeping an audit trail. Never paste stale scanner charts that contradict triaged counts.

## 10. Executive Summary: Written for Decisions, Not as a Scanner Log

### 10.1. Purpose of the Summary

The executive summary answers **five questions**:
1. What did the engagement evaluate, in which environment/period?
2. What are the most significant risks to business objectives?
3. What are the confidence level and limitations of the evidence?
4. What must be done first, by whom, and in what order?
5. Which decisions require leadership/risk-owner approval?

Typically written **after** triaging and verifying technical findings. Never open with a 50-CVE dump and expect executives to parse it immediately.

### 10.2. Sample Executive Summary Paragraph

> **Scope:** This illustrative assessment tested the Learning API and grade-export functionality on staging release R during period T, using synthetic teacher/learner accounts across two tenants and authorized API/worker checks.
>
> **Key finding:** An object-level authorization weakness allowed an authenticated teacher to trigger grade-data exports for an unauthorized class, threatening confidentiality/cross-tenant isolation. Logging and gateway permission controls operated properly in executed cases, yet do not replace service- and worker-level authorization.
>
> **Priorities:** Remediate per-class/tenant authorization in the API and worker, inspect job/storage side effects, deploy fixed artifacts, and retest prior to finding closure. Temporarily restrict exports/increase monitoring per incident/risk-owner decision while fixing.
>
> **Limitations:** A legacy batch path and production regions fell outside authorized scope; this report makes no security claims for them. Results reflect the recorded version and timeframe.
>
> **Decisions needed:** Product and Platform owners agree on the remediation plan and deployment verification; Risk Owner addresses residual exposure and any exceptions.

This sample uses **fictitious data**, not a live report. For real use, substitute R/T, add finding IDs, severities, owners, real evidence, and exact time bounds.

### 10.3. Do's and Don'ts

| Do | Avoid |
|---|---|
| "Risk of cross-tenant student grade disclosure" | "CWE-639, CVSS 9.x" with no explanation |
| "Export API lacks object-level authorization" | "Backend has serious issues" |
| "Conclusions limited to 14 tested operations" | "Entire system is vulnerable" |
| "Three findings need remediation; one needs more evidence" | "Everything resolved" when PR was only merged |
| "Interim compensating control needs owner and expiry" | "WAF enabled, treated as fixed" |
| "Destructive load excluded per RoE" | "Proven resilient against all DoS" |

### 10.4. A Summary with Zero High Severities

Even when zero High/Critical findings are confirmed, still:
- State scope and depth.
- Report Medium/Low findings and improvement opportunities.
- Document tool health and untested paths.
- Distinguish **not detected** from **does not exist**.
- Highlight decisions needed on gaps/unknowns.
- Mark the point-in-time validity of results.

## 11. High-Level Risk Snapshot and Finding Summary

### 11.1. Semantic Aggregation

A summary table should include:
- Unique finding ID.
- Short title/weakness class.
- Asset, service, and environment.
- Technical status: Confirmed, Under Investigation, False Positive, etc.
- Severity/priority with brief rationale.
- Affected workflow/data.
- Root-cause category.
- Owner.
- Recommended action and deadline per risk policy.
- Retest/closure state if report is updated.
- Link to technical details.

### 11.2. Sample Summary Table

| ID | Finding | Assets | Sample Severity | Technical State | Owner | Action |
|---|---|---|---|---|---|---|
| PT-001 | BOLA on grade export | Learning API, report worker | High | Confirmed | Backend + Worker | Relation-aware policy and retest |
| PT-002 | Export link lifetime exceeds policy | Download service | Medium | Confirmed | Platform + Backend | TTL/revocation design |
| PT-003 | Parser library advisory | Report image | Under Investigation | Evidence gap | Build owner | Exact package/VEX impact analysis |
| PT-004 | DAST suspects SQLi in filter | Grade search | Unrated pending | Needs validation | Backend + AppSec | Confirm query semantics |
| PT-005 | Header heuristic wrong context | Login redirect | Low (scanner) | False Positive | AppSec | Rationale, no code fix |

This is illustrative; **never fabricate numeric CVSS scores, live exploitation, or production outcomes**. "High" here illustrates an internal risk rubric label.

### 11.3. Counting Findings Without Misleading Readers

One finding may span 20 endpoints; one endpoint may harbor three weaknesses. Report:
- **Unique root-cause findings**.
- **Affected asset instances**.
- **Occurrences/variants**.
- **Candidate scanner alerts vs. confirmed findings**.
- **Untriaged/Unknowns**.
- **Technical issues vs. accepted risks**.

Never count 10 duplicate tool alerts as 10 independent vulnerabilities; equally, never collapse 10 affected assets into 1 and forget to roll out fixes across the other 9.

### 11.4. Severity Distribution Tables

If 1 High, 2 Medium, and 1 Low are **confirmed**, display those period counts. Yet two untriaged high-potential candidates must be listed **separately**—never downgrade them to Low or strip them from the denominator. Low finding counts do not imply strong coverage.

## 12. Risk Rating: Severity, Likelihood, Impact, and Uncertainty

### 12.1. Distinguishing Technical Severity from Remediation Priority

**Technical severity** describes the gravity of a weakness under defined conditions. **Business priority** also weighs data, exposure, asset criticality, exploitability, threat intelligence, contractual obligations, remediation effort, and active controls.

For example, BOLA may need no auth bypass—just a valid teacher account—yet reading another tenant's grades still carries substantial confidentiality impact.

### 12.2. Quantitative and Qualitative Signals

| Signal | Question |
|---|---|
| **Preconditions** | Requires an account, role, network position, or special state? |
| **Attack complexity** | Needs rare races/chains or a simple request? |
| **Reachability** | Internet-facing, internal, or worker/queue entry points? |
| **Data sensitivity** | Grades, identities, tokens, billing, or admin data? |
| **Impact** | Read/edit/delete data, privilege gain, availability, traceability? |
| **Blast radius** | One class, one tenant, many tenants, or whole fleet? |
| **Confidence** | Sufficient behavioral + log + fixture evidence? |
| **Compensating controls** | Truly effective and hard to bypass? |
| **Exploit intelligence** | Verified exploitation or known active attacks? |
| **Business context** | Critical service, uptime, confidentiality pledges, obligations? |
| **Fix path** | Clean hotfix, mitigation, operational constraints, or vendor dependency? |

### 12.3. CVSS Is Part of Evidence, Not an Automated Executive Decision

CVSS uses metrics under a **specified version** to express technical severity; when used, record:
- CVSS version.
- Vector string and assumptions.
- Evidence supporting key metrics.
- Distinction between base score and organizational environmental/threat context per version.
- Never tweak CVSS scores arbitrarily to hit an SLA without rationale.
- Never assign "exact" scores when conditions remain undetermined.

A scanner assigning CVSS 9.x to a library advisory **does not prove product exploitability**. SCA matching/VEX/reachability and runtime context require separate analysis.

### 12.4. CWE, CVE, and OWASP Mappings

- **CWE** describes a *weakness class* (e.g., missing authorization check or unsafe data flow), not an incident.
- **CVE** identifies a disclosed vulnerability in a product/component where an ID exists; not every pentest finding has a CVE.
- **OWASP Top 10/API Top 10** categorizes risk themes or testing focus; never replaces evidence and must not be forced if mismatched.
- **CVE/Advisory, package identity, and VEX** apply to component findings, needing matching and affected-version proof.

### 12.5. Display Confidence Separately from Severity

An unverified scanner heuristic might rate High severity yet Low confidence. Never turn uncertainty into Low impact or mark it Verified. Use **needs validation** and consider interim safeguards if potential impact is high.

### 12.6. Illustrative Risk Matrix

| Impact \ Likelihood | Low | Medium | High |
|---|---|---|---|
| **High impact** | Medium/High per policy | High | High/Critical per policy |
| **Medium impact** | Low/Medium | Medium | High |
| **Low impact** | Low | Low/Medium | Medium |

This matrix is an example, **not a universal scoring standard**. Any applied matrix must define each tier, evidence criteria, override authority, and policy version.

## 13. Finding Taxonomy, Statuses, and Reason Codes

### 13.1. Technical Verdict

| Verdict | Meaning | Evidence |
|---|---|---|
| **CONFIRMED / TP** | Requirement/weakness truly violated in scope | Reproduction/tests/context |
| **FALSE_POSITIVE** | Scanner/test hypothesis disproven for verified target/rule | Technical rationale and reviewer |
| **NOT_APPLICABLE** | Control/weakness does not apply to proven artifact/condition | Scope/config/build |
| **DUPLICATE** | Same finding/root cause tracked elsewhere | Parent link, affected variants |
| **NEEDS_VALIDATION** | Insufficient evidence to confirm or refute | Unknowns, owner, next checks |
| **INCONCLUSIVE** | Test ran, yet noise/coverage limits conclusions | Test logs, confounders |
| **TOOL_ERROR** | No valid test result obtained | Error/scan health |
| **OBSERVATION** | Defense-in-depth/improvement without proven vulnerability | Policy/impact rationale |

### 13.2. Remediation State

- NEW/OPEN.
- TRIAGED/CONFIRMED.
- FIX_IN_PROGRESS.
- FIX_READY.
- FIX_DEPLOYED_PENDING_RETEST.
- PARTIALLY_FIXED.
- VERIFIED_FIXED.
- REOPENED.
- MITIGATED.
- RISK_ACCEPTED.
- CLOSED with matching **reason code**.

Keep **technical status** separate from **remediation/exception status**. A TP with an interim WAF mitigation and temporary risk acceptance remains an unpatched technical weakness.

### 13.3. Why "Closed" Must Never Mean the Same Thing Everywhere

Closure may occur via:
- Verified remediation.
- Verified false positive.
- Duplicate linked to active master.
- Proven asset decommission.
- Approved time-bound risk acceptance.

If dashboards lump all closures under "fixed," remediation rates and residual risk distort. Reports must record reason codes and approvers.

### 13.4. Never Substitute Labels for Evidence

Insufficient conclusions:
- "Not found again."
- "QA passed."
- "CVE handled."
- "Vendor confirmed."
- "Scanner ran."
- "WAF enabled."
- "Developer acknowledged."
- "Ticket completed."

Every label needs supporting **artifact/test/version/owner/scope** and test oracles.

## 14. Structured Technical Finding Template

### 14.1. Key Fields

An actionable, re-verifiable finding should record:

| Field | Required Content |
|---|---|
| **Finding ID** | Stable reference; tracker link |
| **Title** | Weakness + specific business action/target |
| **Status** | Confirmed/Needs validation/FP separate from remediation state |
| **Severity/priority** | Rationale + scoring framework/version if used |
| **Confidence** | Strength of behavioral evidence |
| **Affected assets** | Service, URI/method, component, region/tenant/build |
| **Security requirement** | Expected policy/control objective |
| **Attack preconditions** | Role, authentication, feature, network, data state |
| **Observation** | Actual responses/state/side effects |
| **Technical cause** | Verified root cause or explicitly labeled hypothesis |
| **Safe reproduction** | Given–When–Then with synthetic fixtures |
| **Evidence** | Sanitized request/response/log/test/event/screenshot refs |
| **Business impact** | Confidentiality/integrity/availability, data/scope |
| **Likelihood/exposure** | Assumptions and constraints |
| **Remediation** | Root-cause fix and cross-cutting changes |
| **Mitigation** | Interim compensating controls |
| **Verification criteria** | Positive/negative/side-effect/regression/deploy checks |
| **Owner/due date** | Per organizational risk policy |
| **Limitations/unknowns** | What remains unproven |
| **Review/approval** | Reviewer, timestamp, report/record version |

### 14.2. Specific Titles Beat Generic Titles

**Weak:** "Authorization bug."

**Better:** "Tenant A teacher can create grade-export jobs for Tenant B classes via POST /classes/{id}/exports."

**Weak:** "SSL issue."

**Better:** "Public TLS listener X accepts protocol configs outside baseline Y during test period T."

Titles should help asset owners locate **what, where, and impact**, without leaking secrets or aiding external misuse if leaked.

### 14.3. Writing Verifiable Descriptions

A strong technical description states:
1. **Expected security requirement**.
2. Actor/preconditions and affected resource.
3. Safe test executed.
4. Actual outcome violating policy.
5. Evidence locations, timestamps, and target identity.
6. Interpretation and limitations.
7. Fix/retest direction.

### 14.4. Separate Observed Behavior from Inference

**Observed:** API returned 202, a job record for an unauthorized class appeared, and a test file landed in the test bucket.

**Inferred:** object-level authorization is enforced inconsistently between the API and worker.

**Unknown:** Does the production download path share this gap? Did live data leaks occur before testing? Until verified, never state inferences/unknowns as facts.

### 14.5. Findings with Multiple Occurrences

If one root cause spans 12 routes, use:
- One parent finding owning remediation.
- An occurrences table listing affected services/routes/roles.
- One or more representative safe reproductions.
- Tests/evidence per affected path/variant for closure.
- **Partial** status if any path remains unfixed.

Never erase occurrences via "deduplication" and report one endpoint as if risk lived nowhere else.

## 15. Writing Safe Reproductions and Proofs of Concept

### 15.1. Given–When–Then Format

A reproduction may follow:

~~~text
Given:
  - Target: Learning API, test environment E, artifact digest D
  - Actor: Teacher A, tenant A, logged in with test identity
  - Resource: Class B, tenant B, synthetic data
  - Business policy: Teacher A may not access Class B

When:
  - Teacher A sends an export request for Class B to an in-scope route

Then (expected):
  - Server denies per policy
  - Zero unauthorized jobs, files, emails, or signed URLs generated

Observed:
  - Request accepted in the recorded test session
  - Export job for Class B appeared in the test queue
  - Test output created per evidence IDs

Evidence:
  - Request ID, job ID, test run, anonymized response/status,
    scoped logs, timestamps, and build/config identifiers
~~~

Its strength lies in **separating preconditions, expected policy, and actual results**. A good PoC is never just a screenshot of one 200 response.

### 15.2. Redacted HTTP Sample

~~~http
POST /api/v1/classes/CLASS-B-TEST/export HTTP/1.1
Host: learning-api.staging.example.invalid
Authorization: Bearer [REDACTED_SYNTHETIC_TOKEN]
Content-Type: application/json
X-Test-Correlation-Id: PT-001-EXAMPLE

{"format":"csv"}
~~~

~~~text
Observed: 202 Accepted (illustrative)
Response: {"jobId":"JOB-SYNTHETIC-001"}
Policy expectation: Deny for Teacher A on Class B
Correlated result: JOB-SYNTHETIC-001 visible in controlled test queue
~~~

Identifiers are **fictitious**, `example.invalid` represents no live service, and live tokens or real gradebooks must never enter reports. This is a **report format sample**, not instructions to probe unauthorized systems.

### 15.3. When Full PoCs Cannot Be Executed

Pentesting may face limits:
- No access to production data.
- No password spraying/DoS.
- No mass job/export creation.
- No touching vendor infrastructure.
- No persistence or data destruction.
- No user-impacting tests.

Alternatives include:
- Minimal synthetic fixtures.
- Non-destructive behavioral checks.
- Supporting code/config review.
- Evidence from approved logs.
- Attack feasibility analysis stating uncertainty.
- Risk-based partial reproduction in a lab.

**Never "compensate" for missing permission by assuming an exploit would succeed.** State exact verification depth (observed, demonstrated under lab conditions, theoretical, untested).

### 15.4. Reproductions Must Enable Fixes Without Leaking Secrets

Technical appendices may list routes/methods/schemas, while sensitive internal admin endpoints, service tokens, or test credentials belong in a **restricted evidence repository**, referenced by ID/access path per policy. Weaponizable details require reader restrictions, redaction, and distribution controls.

### 15.5. Test Oracles Must Not Rely on Status Codes Alone

- 403 can appear after a queue job was already created.
- 200 can be a redirected login page rather than a protected endpoint.
- 404 can be deliberate anti-enumeration rather than a missing endpoint.
- 500 can be a parser error, not proof of SQLi.
- 429 can mean scanner rate-limiting, leaving coverage incomplete.
- A missing file right away can reflect async delay, not zero side effects.

Use a **policy-aware test oracle**: state, authorized behavior, data leakage, logs, queues/storage, and timing.

## 16. Evidence Catalog, Integrity, and Confidentiality

### 16.1. Evidence Types

| Evidence | What It Proves | What It Does Not Prove Alone |
|---|---|---|
| HTTP request/response | Behavior on network path under context | All code paths are safe |
| Browser screenshot/video | UI/browser observation | Server-side authorization |
| Test account authz matrix | Expected role/resource policies | Policy enforced on every API |
| DB/job/storage query | Side effects within test window | Absence of alternate async paths |
| Source/code/config review | Potential root cause/safeguard | Fix deployed |
| Scan report/tool logs | Scanner behavior/rule outcomes | Full product coverage |
| Build ID/image digest | Artifact identity | All instances run this artifact |
| Deployment inventory | Runtime version distribution | Zero dynamic code/config drift |
| TLS/network scan | Endpoint config at test time | All listeners/regions match |
| Vendor statement | Supplier assertion per scope | Buyer runs unaffected version |
| SCA/SBOM | Component inventory and advisory mapping | Code path is exploitable |
| Audit/SIEM event | System emitted/collected event | Zero missed events |
| Finding ticket/approval | Governance actions | Technical fix is correct |
| Retest report | Verified tested cases | Zero other vulnerabilities exist |

### 16.2. Evidence ID and Metadata

For every evidence item:
- Evidence ID, finding ID, test case ID.
- System/service/environment/target identity.
- Source path/log query/test run, collector identity.
- Original timestamp and timezone/clock source.
- Source revision/build/image/config where available.
- Original file digest or storage version if required by policy.
- Redaction/transformation log.
- Owner/custodian and access rights.
- Storage location (access-controlled).
- Retention/disposal policy.
- Completeness/known limitations.
- Reviewer verification/sign-off.

### 16.3. Do Not Lose Provenance by Pasting Screenshots

A screenshot pasted into a report may show a symptom while omitting:
- Logged-in actor/role.
- Endpoint/method and request ID.
- Target version.
- Timestamp.
- Resource ownership.
- Test data provenance.
- Full workflow sequence.

Link screenshots to **test runs/correlation IDs and structured evidence**—never use standalone screenshots for High-risk claims.

### 16.4. Chain of Custody

When evidence may support incident/legal review:
1. Record source, collector, tool, and capture time.
2. Preserve originals under proper access controls.
3. Store checksums/digests where suitable.
4. Create sanitized copies for reports; log transformations.
5. Prevent unauthorized edits/deletions.
6. Audit access/transfers.
7. Apply retention/holds per policy and obligations.
8. Verify retrievability for audits/retests.

Signatures or hashes only confirm **artifact integrity**, not trustworthy sourcing, accurate content, or thorough testing.

### 16.5. Data Minimization by Document Type

**Executive:** risks and outcomes; no secrets/raw logs.

**Technical report:** redacted reproductions and links to protected evidence.

**Evidence vault:** necessary detailed data under tight IAM, retention, and auditing.

**External/customer summary:** approved details only, clear scope, omitting unnecessary internal exploit specifics.

### 16.6. Never Assume Test Environments Carry Zero Privacy Risk

Synthetic users might send emails to real addresses or write employee IDs into cloud logs. Ensure:
- No exposed access/refresh tokens.
- No real grades/PII attached.
- No internal private keys exported.
- No live password-reset links included.
- No test accounts shared with production.
- Cleanup and controlled storage enforced.
- Test owner authorized all data fixtures used.

## 17. From One Vulnerability to Attack Path and Systemic Risk

### 17.1. Why Listing Isolated CVEs/CWEs Is Insufficient

An API authorization flaw can cascade:
1. Unauthorized actor creates a job.
2. Privileged worker processes the job.
3. Sensitive data file is generated.
4. Download URL exposed to unauthorized actor.
5. Access fails to emit proper audit events.
6. Cross-tenant data exposure occurs.

Reports may need an **attack narrative** so leaders grasp the consequence chain and developers do not patch one endpoint while neglecting workers/storage.

### 17.2. Illustrative Attack Path Diagram

~~~mermaid
flowchart LR
    A["Teacher A - synthetic"] -->|"Class B Object ID"| API["Learning API"]
    API --> Q[["Export queue"]]
    Q --> W["Privileged report worker"]
    W --> DB[("Grades DB")]
    W --> S[("Private object store")]
    S --> D["Download flow"]
    API --> L["Audit / monitoring"]
    W --> L
~~~

**Not every arrow is a vulnerability.** The diagram maps data flows and boundaries. Annotate **which arrows were tested/failed, which are hypotheses, and which were barred from testing**.

### 17.3. Attack Chains Spanning Multiple Findings

If the API lacks object authz, the worker trusts unvalidated jobs, and download tokens lack scoping, file **three separate root-cause findings**. When they combine into a major risk scenario, the executive summary should highlight **their interplay and remediation priority**. Never sum three CVSS scores into an arbitrary "risk score."

### 17.4. Blast Radius: Observed vs. Potential

- **Observed:** one test teacher read one synthetic report for Class B.
- **Plausible:** other classes sharing the same policy gap could be affected.
- **Unverified:** all tenants, all regions, or live production data were exploited.
- **Excluded:** vendor email side effects or legacy exporters left untested.

State each tier explicitly. Generalizing from one case to the entire system requires **population analysis, code/data relationships, access matrices, or commensurate evidence**.

### 17.5. Assessing Systemic Causes

Recurring themes across findings:
- Inconsistent authorization between controllers and workers.
- Untrusted client `tenantId` passed across services.
- Missing centralized policies/secure API patterns.
- Tests covering only happy paths, omitting negative cross-tenant cases.
- Unowned legacy exporters.
- Scanners running without authenticated roles.
- Audit pipelines missing correlation IDs.

These represent **control/program improvements**—separate findings if backed by security requirements and evidence, or owned observations—never lump them casually into confirmed vulnerabilities.

## 18. Complete Technical Finding: BOLA in the Learning Platform

### 18.1. Overview Record

**Finding ID:** PT-LEARN-001 (illustrative).

**Title:** Tenant A teacher can initiate grade exports for Tenant B classes due to missing actor–resource relationship check.

**Weakness:** Broken Object Level Authorization / missing resource-level authorization.

**Technical status:** Confirmed within hypothetical synthetic test scope.

**Risk priority:** High in the illustrative rubric because student grade confidentiality is affected; no live CVSS score or external exploit claim implied.

**Target:** Learning API + report worker in staging release R; artifact digest, test window, and config must be populated from live runs.

**Affected data:** grade records of unauthorized classes if the export workflow completes.

### 18.2. Security Requirement

> Every request to create or download a grade report must be checked against verified identity, tenant, and class assignment; workers must execute only jobs carrying valid delegated authority; upon denial, zero durable jobs/files/downloads may be created and no data or metadata disclosed against policy.

### 18.3. Safe Reproduction

**Given:** Teacher A in Tenant A is not assigned to Class B in Tenant B; synthetic data and test authorization matrix exist.

**When:** Teacher A calls the export endpoint for Class B via an authorized authenticated test client.

**Expected:** Denied per API contract; zero unauthorized jobs, files, notifications, or downloadable artifacts.

**Observed in hypothetical scenario:** API accepted the request and created a job record; the report worker processed Class B data into controlled test storage.

**Evidence:** Request ID, job ID, synthetic resource ownership, redacted response, worker/DB/storage traces, tool/version/time, and screenshot (if helpful). Zero live grades/tokens.

### 18.4. Root Cause and Remaining Suspected Scope

The API likely checks role `TEACHER` without checking assignment to Class B; the worker trusts client/queued `classId`. To mark **confirmed root cause**, code/config/data-flow review is needed; with black-box observations alone, label it a **root-cause hypothesis**.

**Unverified paths:** legacy batch exports, GraphQL equivalents, direct worker invocation, production release digests, or signed download lifetimes if unauthorized to test.

### 18.5. Business Impact and Exploitation Preconditions

Confidentiality impact can be severe when a valid teacher account views unauthorized grades. However, **never assume** unauthenticated actors can exploit it, cite affected student counts, or imply past incidents without evidence. State constraints and boundaries clearly.

### 18.6. Remediation Recommendations

- Centralize per-object/tenant authorization bound to the verified principal.
- Ensure DB queries always scope by tenant/resource.
- Queue messages carry only trusted scoped job identities/authorization context.
- Workers validate delegated scope, expiry/rechecks per policy.
- Private object storage, with signed URLs scoped/TTL-bounded/revocable per requirements.
- Audit denials and export actions without leaking raw data.
- Test cross-role/tenant/object paths and side effects.
- Code-review sibling endpoints sharing the same permission pattern.
- Roll out fixes across affected API/worker fleets.

### 18.7. Retest Acceptance Criteria

- Teacher A cannot export Class B.
- Teacher B assigned to Class B can still export.
- Zero unauthorized DB queries/jobs/objects/emails generated.
- Direct paths and job replay/revocation satisfy scoped policy.
- Download policy blocks unauthorized actors from fetching reports.
- Zero sensitive leaks in error/audit logs.
- Fixed build/image digests verified running across affected deployments.
- Retest scanner healthy with exact identities and routes.
- Reviewer confirms evidence/limits; remaining paths tracked separately.

### 18.8. Sample Conclusion

> Within the authorized synthetic staging scope, finding PT-LEARN-001 reproduced unauthorized export behavior; evidence supports a weakness in one defined workflow. Remediation in the API and worker plus artifact/runtime verification are required. This conclusion does not assert production users were impacted or all tenants are exploitable without supporting evidence.

This is a **technical report sample**, not a real project finding.

## 19. Second Technical Example: Unverified SQL Injection Warning

### 19.1. Why Keep It Under Investigation?

A DAST rule sees an API return 500 on special input and flags SQL injection; yet 500 could stem from a parser, upstream timeout, rate limiter, or WAF. Never:
- Mark SQL injection confirmed from a 500 alone.
- Dismiss it instantly just because an ORM is used.
- Run destructive/live-data exfiltration payloads to get a PoC.
- Disable the rule to clean up the report.

### 19.2. Initial Finding Record

~~~text
ID: PT-LEARN-004
Type: Suspected SQL injection
Endpoint: GET /api/v1/classes?sort=...
Status: NEEDS_VALIDATION
Original observation: Intermittent 500 and response timing variation
Known confounders: Network jitter, parser errors, WAF, DB pool pressure
Evidence: request correlation IDs, redacted responses, trace refs
Next steps: code/query review, input binding and allowlist tests in lab
Business impact: NOT YET DETERMINED
~~~

### 19.3. Two Data-Flow Patterns

~~~java
// Illustrative anti-pattern: raw client-controlled field builds SQL syntax.
String query = "SELECT id, name FROM classes ORDER BY "
        + request.getParameter("sortBy");

// Safer pattern for sort fields: server-side mapping.
String sortColumn = switch (requestedSort) {
    case NAME -> "name";
    case CREATED_AT -> "created_at";
};
String safeQuery = "SELECT id, name FROM classes ORDER BY " + sortColumn;
~~~

This is **purely technical illustration**; a real fix also needs query parameterization for values, tenant/authorization controls, DB privileges, pagination, query bounds, and review of all code paths.

### 19.4. Triage and Report Update

After code review/lab integration checks:
- If client input genuinely controls SQL syntax → **Confirmed TP**, document evidence, impact, and fix.
- If input always maps server-side, cannot alter syntax, and errors came from parsing → mark FP with rationale, though parser/error handling may warrant a separate ticket.
- If the deployed query builder remains unclear → **Needs Validation** with an owner and deadline.

**Never replace a question mark with a fabricated precise severity.**

## 20. Other Finding Types and Accurate Interpretation

### 20.1. Cross-Site Scripting (XSS)

A test showing "input value appears in HTML" does not prove script execution. Reports must specify:
- Stored/reflected/DOM context.
- Source, template, browser sink/renderer.
- HTML text/attribute/JavaScript/URL context.
- Output encoding or sanitizer in actual config.
- Browser observation using synthetic fixtures where authorized.
- Different views/roles rendering the same data.
- Impact on user sessions or content per threat model.
- Fixes and positive/negative context tests.

Proper auto-escaping templates can trigger scanner heuristic FPs. Yet if the same value renders raw in an admin console, it remains a TP there. Never claim "XSS fixed app-wide" from patching one path.

### 20.2. Server-Side Request Forgery (SSRF)

For an API fetching content from a URL:
- Does the user control the entire URL or pick a trusted partner ID?
- Where live redirect/DNS/private-address protections?
- Are egress networking and workload identities restricted?
- Are credentials/headers sent to alternate destinations?
- Can URLs in config/tenant settings be tampered with?
- Do other file/plugin/runtime paths share the HTTP client?
- Did tests use authorized controlled synthetic endpoints?

Reports should describe trust boundaries and network evidence—never serve as a guide to reach unauthorized cloud metadata or internal systems.

### 20.3. Session/Authentication

Findings like post-logout valid tokens, cookie flags, or password recovery must clarify:
- Which security requirement applies?
- Approved self-contained token expiry vs. revocation semantics?
- Within what window does session state change?
- Are gateway/IdP/backend consistent?
- Are cross-browser/device/recovery paths in scope?
- How was evidence collected using synthetic identities?
- Does actual behavior violate policy or merely tester expectations?

"Logout returns 200" does not prove invalidation; stateless JWTs are not automatically wrong if system requirements do not mandate instant revocation.

### 20.4. Secrets and Sensitive Data Leakage

If pentesting reveals a token in responses/logs:
- Is it a real credential or a synthetic canary?
- Is the token valid/privileged? Verify via security owner without pasting raw secrets.
- Which data sinks hold copies, over what timeframe?
- Does remediation revoke/rotate, strip logging, audit history/artifacts, and tighten access?
- Is a separate incident/privacy assessment needed?
- Does retesting check both no new leaks and that old tokens are invalid per policy?

Simply deleting a log line and screenshotting its absence **is insufficient** to close an exposure finding.

### 20.5. TLS/System Configuration

For weak TLS policy findings, specify:
- Target FQDN/port and listener, environment, scan timestamp.
- Actual negotiated protocol/cipher/certificate behavior.
- Specific approved security baseline.
- CDN/ingress/load balancer/backend paths tested vs. untested.
- Post-remediation client compatibility/availability.
- Caveats on reverse proxies/multi-tenant endpoints.
- Evidence of effective config, not merely intended config.

Never cite "HTTPS enabled" as proof all transport controls pass.

### 20.6. Cloud IAM and Public Storage

If a report finds anonymously readable objects:
- Specific resource/test bucket and data classification.
- Org/account/resource policies and effective permissions.
- Anonymous/unprivileged actor and actual response.
- Was cross-account/cross-region exposure authorized for testing?
- Remediation in both IaC and runtime state.
- Logs/incident impact prior to fix.
- Negative post-fix tests and owners/expiries for exceptions.

A merged IaC PR does not prove production cloud resources changed; runtime effective-state evidence is required.

### 20.7. Dependency/Library Advisories in Pentesting

When scanners flag a library version with a CVE:
- Component identity/version/PURL/CPE matching basis.
- Artifact/image digest and release.
- Advisory/source/snapshot timestamp.
- Vendor backports, forks, shaded packages, native libraries.
- Product-specific impact preconditions and reachability context.
- VEX/not-affected rationale where applicable.
- Distinguish **vulnerable component presence** from **demonstrated exploit path**.
- Risk owner/remediation/deployment verification.

Never label a CVE match "exploitable in production" or "false positive" solely on whether a public network port exists.

### 20.8. Availability/DoS

If the RoE bars destructive load testing, mark **not tested/destructive tests excluded**, recommending safe lab performance/resilience tests and resource-bound reviews. Never claim DoS resistance just because tools didn't crash the app. If authorized load tests ran, document resource budgets, rates, stop conditions, expected/actual, and safety controls.

## 21. Root Causes and Systemic Findings

### 21.1. Reports Should Prioritize Root Causes Over Symptoms

Suppose three endpoints allow unauthorized exports. The symptom is URL IDORs; root causes might be:
- Treating the `Teacher` role as authorized to read any class.
- Failing to pass verified tenant identity to repositories.
- Workers trusting `classId`/`tenantId` inside queue messages.
- Developers copying a helper lacking object policy.
- Security tests checking only happy paths.

Remediation should fix the **policy architecture/data-access boundary** rather than patching three known test IDs.

### 21.2. Root-Cause Analysis Needs Confidence Levels

**Confirmed root cause:** Source/config/data-path review proves why behavior happens.

**Likely root cause:** Behavior suggests it with supporting context, lacking code/implementation proof.

**Hypothesis:** Unverified theory requiring engineering confirmation.

Never write "the bug sits in Controller X" as fact when you only observed black-box responses without inspecting code.

### 21.3. Cross-Cutting Findings

Include a **systemic assurance gaps** section when evidenced:
- Missing secure-by-default authorization middleware/patterns.
- Missing policy tests for cross-tenant access.
- Over-privileged shared service credentials.
- Missing regression scanners/CI checks for high-risk weaknesses.
- Asset inventory omitting exporters/regions.
- Scan platforms repeatedly losing credentials.
- Audit logs lacking correlation and detection coverage.

These can be **control findings** or **observations** depending on security requirements and evidence—never inflate every process improvement into a confirmed vulnerability.

### 21.4. Evaluating Compensating Controls

If a WAF temporarily limits SQLi exposure:
- Is blocking enabled on exact paths/regions?
- Do direct backend/internal paths bypass the WAF?
- What are rule false negatives/positives?
- Are logging/monitoring and an owner in place?
- Are expiry/triggers and a code-fix plan set?
- Any operational outage risk?
- Reviewer/risk authority sign-off?

Mark **Mitigated** when effective in scope, yet **not fixed** if source remains weak. This prevents misleading executives.

## 22. Remediation Recommendations: Concrete, Prioritized, Measurable

### 22.1. Strong Recommendation Structure

Each recommendation should specify:
1. **Control objective:** target security condition.
2. **Root cause:** current technical barrier.
3. **Preferred remediation:** code/config/architecture change.
4. **Compensating control:** interim exposure reduction.
5. **Validation method:** how to prove the fix works.
6. **Affected population:** where rollout is required.
7. **Owner/dependency:** implementer and dependent teams.
8. **Risk/priority/deadline:** per policy and business context.
9. **Rollback/operability:** keeping services running safely.
10. **Evidence/closure:** required files/logs/tests and reviewers.

### 22.2. From Weak to Actionable Phrasing

**Weak:** "Implement proper authorization."

**More concrete:**

> Across every grade-report create/fetch/download operation in the affected service, verify the verified principal holds class assignment within the requested tenant. Never derive tenant/role authority from client-controlled fields. Bind jobs and object storage to approved resource scopes; workers must enforce delegated/recheck policies. Add positive/negative/cross-tenant/temporal tests verifying zero unauthorized durable side effects. Roll out updated API and report-worker images across the affected fleet and verify deployed digests before closure.

### 22.3. Never Present "Sample Code" as Production Patch Commands

Code snippets in reports are **illustrative mechanisms**, not system-wide reviewed patches. Apply threat models, policies, framework contracts, compatibility, and regressions—avoid implying "paste this snippet and you're done."

### 22.4. Wave-Based Remediation Plan

| Wave | Goal | Example Action | Completion Criteria |
|---|---|---|---|
| **Immediate containment** | Cut exposure before code fix | Restrict exports, revoke tokens, boost monitoring | Control effect verified and owner approved |
| **Root-cause fix** | Eliminate verified cause | Authorization/data-query/queue-worker policies | Code + integration/security tests |
| **Release/rollout** | Reach all affected assets | Immutable builds, deployment orchestration | Fleet digest/config reconciliation |
| **Retest** | Verify original and sibling paths | Targeted/DAST/manual tests | Positive/negative/side-effect tests pass |
| **Hardening** | Reduce recurrence | Secure patterns, SAST rules, training | Controls in SDLC with monitoring |
| **Review and monitor** | Sustain assurance | Periodic checks, drift/rollback triggers | Evidence/owner/report updates |

### 22.5. Never Fabricate Deadlines/SLAs

Write "urgent per High-risk remediation policy" or "within the timeframe approved by the Risk Owner" if exact SLAs are unknown. When stating concrete dates, pull them from **authoritative engagement/policy/risk decisions**—never invent a universal "fix all Highs in X days" rule.

### 22.6. Prioritize by Root-Cause Leverage

A shared policy/library fix resolving 20 routes may outrank 20 one-off hotfixes, provided affected paths are tested and single points of failure avoided. A "quick mitigation" does not replace long-term requirements. Note cross-team dependencies and rollout risks.

## 23. Remediation Tracker and Acceptance Criteria

### 23.1. Tracking Connects Reports to Reality

A technical finding does **not end upon report delivery**. Maintain a registry tracking:
- Finding ID and report version.
- Technical verdict and priority.
- Asset owner and implementer.
- Affected services/versions.
- Risk/impact rationale.
- Approved remediation, dependencies, due date.
- Containment/mitigation.
- PR/change ID and build/deployment ID.
- Targeted test/retest runs.
- Evidence links and reviewer.
- Partial statuses/exceptions, residual risk.
- Reopen triggers and audit history.

### 23.2. Statuses Must Reflect Verified Reality

| Stage | Sufficient For? | Not Sufficient For |
|---|---|---|
| Fix proposed | Proposal/design review | Proving security behavior |
| PR merged | Code merged | Proving built/deployed |
| Release built | Artifact contains fix | Proving cluster runs it |
| Deployed | Runtime holds new artifact | Proving targeted retest passed |
| Retest passed | Original/sibling tests pass | Ignoring remaining fleet gaps |
| Verified Fixed | Evidence+scope/coverage/reviewer met | Declaring entire system safe |
| Risk Accepted | Residual risk separately approved | Marking technical state fixed |

### 23.3. General Acceptance Criteria

- Original weakness no longer reproduces under preconditions.
- Legitimate behavior still works (positive controls).
- Negative tests across in-scope roles/tenants/resources pass.
- Zero unauthorized data/queue/storage/vendor side effects.
- Root-cause sibling paths reviewed per risk.
- Security scans/baselines clear after confirming scanner health.
- Fix verified in actual deployed artifact/config.
- Residual unknowns/exceptions logged and approved.
- Evidence carries tool/run/target/time/provenance.
- Reviewer/owner sign off closure per policy.

### 23.4. Explicit Reopen Policy

- Regression security test fails.
- Rollback to old image or lingering stale instance.
- New privileged route reuses weak shared code.
- WAF/rate limit/security config disabled.
- New advisory alters impact assessment.
- Undiscovered legacy worker surfaces.
- Supplier update invalidates mitigation.
- Evidence/FP rationale invalidated by method/config changes.
- Incident/test uncovers repeat weakness.

**Closed** must never erase the ability to find and reopen a finding.

## 24. Retest Reports and Closure Addenda

### 24.1. Initial Pentest and Retest Are Two Distinct Milestones

The **original report** reflects the system at initial test time. A **retest addendum** should record:
- Retest authorization and scope.
- Fixed/retested target versions and environments.
- Finding IDs from original report.
- Owner's change/remediation statements.
- Exact tests executed; tool/ruleset/version and test window.
- Expected vs. actual outcomes, error/skip logs.
- Deployment/runtime proof.
- Reviewer and technical status.
- Unverified/excluded paths.
- Residual risks and next actions.

Never silently overwrite "High" with "Resolved" in the original report without revision history or time-stamped status logs.

### 24.2. Re-Scan Differs from Targeted Retest

- **Re-scan:** running a scanner post-fix.
- **Targeted retest:** re-verifying the behavior that produced the finding.
- **Security regression:** checking variants/sibling paths and zero new flaws.
- **Deployment verification:** fix active in exact images/clusters/regions/configs.
- **Closure review:** evaluating evidence and residual risks before deciding.

A silent scanner due to expired cookies or disabled rules never proves remediation.

### 24.3. Illustrative Retest Statuses

| Status | Condition |
|---|---|
| **VERIFIED_FIXED** | Original finding gone, test coverage met, deploy proof valid |
| **STILL_PRESENT** | Weakness reproduces on patched target |
| **PARTIALLY_FIXED** | Some paths/regions/actors remain affected |
| **NOT_RETESTED** | Test not yet executed |
| **BLOCKED** | Missing test account/fixture/permissions |
| **INCONCLUSIVE** | Noisy results or insufficient evidence |
| **NOT_APPLICABLE** | Target decommissioned or condition proven inapplicable |
| **MITIGATED** | Interim control works; root cause may remain |
| **RISK_ACCEPTED** | Governance decision separate from technical verdict |

### 24.4. Positive/Negative/Side-Effect Checks

A BOLA finding cannot close solely because an unauthorized request returned 403. Retests must verify:
- Unauthorized teacher denied.
- Authorized teacher allowed.
- Zero unauthorized DB/export jobs created.
- Worker distrusts untrusted queue fields.
- Download URL/storage ownership enforced.
- Logs/audits leak zero sensitive data.
- Role revocation/async behavior matches approved model.
- Every affected deployment runs the fixed digest.
- Scanners/runs healthy and route coverage met.

### 24.5. Production Is Unsuited for Intrusive Retests

If ROE bars full production pentesting:
- Use a production-equivalent lab with verified configs/versions.
- Inspect build/deploy and effective config proof.
- Run only permitted limited non-invasive runtime checks.
- State **operating evidence limitations**.
- Never write "confirmed fixed in production" after staging-only retests lacking rollout checks.

## 25. Residual Risk, Acceptance, and Exceptions

### 25.1. Multiple Risk-Treatment Options

- **Remediate:** eliminate root cause.
- **Mitigate:** cut likelihood/impact via another control.
- **Transfer/share:** contractual/insurance shifts do not remove technical risk.
- **Accept:** authorized party accepts residual risk and conditions.
- **Avoid:** retire feature/route/asset with decommission proof.
- **Investigate:** insufficient evidence; never fake a "safe" verdict.

### 25.2. Minimum Risk Acceptance Record

An exception/risk acceptance should record:
- Finding, affected assets, and data classification.
- Technical weakness and status.
- Impact/exploit preconditions and uncertainty.
- Verified compensating controls.
- Business rationale and alternatives considered.
- Risk owner/approver per policy.
- Scope, expiry/review date, and triggers.
- Remediation roadmap or extension conditions.
- Legal/contractual obligations where applicable.
- Continuous monitoring requirements.

**Never treat risk accepted as false positive or verified fixed**, and never waive mandatory compliance duties unilaterally.

### 25.3. Reporting to Leadership

Maintain a **separate risk decisions list** with rationale and accountable owners. If three findings are WAF-mitigated and accepted until the next release, the executive summary must still state **three technical weaknesses remain**, with reduced exposure within tested scope.

## 26. Traceability: Finding → Control → Test → Fix → Evidence

### 26.1. Why a Traceability Matrix Matters

In assurance, a pentest delivers lasting value only when results link to:
- Security objectives.
- Threat models/risk scenarios.
- Security requirements/controls.
- Dynamic test cases.
- Observed findings.
- Remediation changes.
- Verification and deployed proof.
- Residual risk decisions and operating monitoring.

### 26.2. Illustrative Traceability Table

| Control / Goal | Test Case | Finding | Fix | Retest Evidence | State |
|---|---|---|---|---|---|
| Per-object authz for grades | PT-T03 cross-tenant | PT-001 | Object policy API/worker | RETEST-001 + digest check | Pending sample |
| Private report download | PT-T07 unauthorized download | PT-002 | Scoped URL/ACL | RETEST-002 | Pending sample |
| Safe SQL syntax construction | PT-T12 SQL sorting | PT-004 | Server-side allowlist | Query review + DAST | Investigating |
| Scanner route coverage | PT-T30 authenticated crawl | GAP-003 | Update test identities | Coverage report | Pending |
| Audit denial outcome | PT-T19 synthetic denial audit | OBS-004 | Event schema/collector | Trace-to-SIEM test | Planned |

All IDs/statuses in the table are **illustrative**, not real program outcomes.

### 26.3. "Control Exists" Differs from "Control Works"

A policy PDF requiring authorization is design evidence. A code review seeing an authorization check is implementation evidence. Dynamic tests and production mappings support operating effectiveness within scope/time. Never cite a policy PDF as proof an endpoint actually denies unauthorized requests.

### 26.4. Claim–Argument–Evidence (CAE)

**Claim:**

> Within the Learning API export and related report-worker/download flows across the defined environment, artifact digests, and assessment period, cross-tenant authorization controls were tested against the approved test matrix; violations recorded in PT-001 were reproduced and routed into an owned remediation plan. Untested paths are recorded as limitations and excluded from conclusions.

**Argument:**
1. Authorized scope/actor/resource mapping.
2. Test criteria derived from security policies/threat models.
3. Original evidence matches target actor and build.
4. Findings underwent technical triage and review.
5. Risk ratings carry business rationale.
6. Remediation addresses root cause and affected population.
7. Retesting verifies behavior and deployment identity when completed.
8. Residual gaps/exceptions reported to owners.
9. Continuous monitoring tied to control/asset changes.

**Evidence:** signed engagement scope, test plan, sanitized reproductions, app/DB/worker traces, scanner metadata, source/build/deploy mappings, retest results, risk approvals, and reviewer records.

Never state a claim as achieved **while retesting/evidence remains pending**; reports must separate **initial pentest results** from **post-remediation evidence**.

### 26.5. Evidence for Design, Implementation, and Operating Effectiveness

| Tier | Question | Primary Evidence |
|---|---|---|
| **Design** | Are controls designed for threats/business goals? | Requirements, threat models, architecture, policies |
| **Implementation** | Are controls built in code/configs and test targets? | Source/config reviews, integration tests, pentest evidence |
| **Operating** | Do controls work across the deployed fleet over time? | Runtime digests/configs, safe probes, logs, repeated monitoring |

Pentesting supplies strong evidence for **tested behaviors**, yet cannot alone prove every control operates continuously across all assets.

## 27. Report QA: Pre-Release Review

### 27.1. Technical QA

A qualified reviewer must confirm:
- Findings underwent **technical triage** rather than auto-promoting scanner alerts to TPs.
- Reproductions/expected/actual align with security requirements.
- Evidence IDs and links exist and match artifact/role/time.
- Affected assets, service names, and versions are exact.
- Root causes are accurately labeled confirmed vs. hypothesis.
- Severity/risk rationales and confidence align.
- Zero claims exceed tested scope.
- Recommendations address root cause with acceptance criteria.
- Positive/negative/side-effect tests are included where relevant.
- Unknowns and false positives are explained.
- Zero severity/metric mismatches between summary and appendices.
- CWE/CVE/CVSS references match exact objects/versions where cited.

### 27.2. Access, Data, and Presentation QA

- Keep only meaningful, redacted screenshots.
- Check embedded metadata/filenames/links for secrets.
- Exclude live passwords/keys/cookies, signed URLs, or full PII.
- Restrict access to original evidence copies.
- Review external-facing versions for disclosure scope.
- Consistent headers/footers/classifications.
- Report ID, issue/revision/version, and changelog included.
- Accurate contact/escalation details and distribution list.
- Consistent terminology—never confuse "vulnerability" with "alert."
- Accurate figure tables and cross-references.
- Appendices omit unnecessarily dangerous tool payloads.
- Originals and review history preserved.

### 27.3. Factual Review Does Not Grant Veto Power Over Findings

Product owners may verify:
- App names, assets, business context.
- Deployments/builds and implementation details.
- Severity assumptions.
- Remediation feasibility.
- Test fixture validity.

However, **verified findings must never be deleted simply to "avoid a bad-looking report."** If parties disagree, record competing interpretations, extra evidence/tests, and escalation/reviewer decisions per engagement rules.

### 27.4. Report Sign-Off

Metadata may record:
- Prepared by.
- Technical reviewer.
- Security assurance reviewer.
- Business/risk acknowledgment.
- Classification authority.
- Issue date and next scheduled review.
- Delivery receipt/location.

Approval signifies **the report is cleared for release**, not that all findings are remediated. Statuses must remain separate.

## 28. Versioning, Redaction, and Secure Distribution

### 28.1. Report Classification

Pentest reports can expose:
- Internal topology, ports/routes.
- Security control gaps.
- Credential handling mechanisms.
- Privileged code paths.
- Versions/advisories.
- Exploit conditions and reproductions.
- Screenshots showing user data.
- Vendor/internal system names.

Apply classification (e.g., Confidential/Restricted per policy), named recipients, least-privilege access, and data retention. **Never casually send reports via group chat, public issue trackers, or unencrypted email.**

### 28.2. Versioning and Changelog

| Version | Meaning |
|---|---|
| **Draft 0.x** | Unreviewed; factual claims may change |
| **Reviewed 1.0** | Approved original pentest results for period T |
| **Errata 1.0.x** | Factual/formatting corrections with audit trail |
| **Retest addendum R1** | Post-remediation verification results |
| **New engagement 2.0** | Fresh scope/testing period; never use retests to replace everything |

These are **illustrative conventions** adaptable to the organization. Errata should specify what changed and why without silently overwriting evidence.

### 28.3. External Sharing

When sharing reports with customers/vendors/assessors:
- Confirm sharing rights under NDA/contracts.
- Consider an executive summary or supplier-specific excerpt instead of the full report.
- Scrub unrelated PII/secrets/topology.
- Preserve technical accuracy and scope.
- Include version/test window/known limitations.
- Use delivery channels with proper access controls/auditing.
- Define redisclosure/retention/deletion terms where needed.
- Never publish high-impact findings before contacting parties and following coordinated disclosure per policy.

### 28.4. Data Lifetime and Incident Retention

Retention depends on contracts, regulations, software support lifecycles, incident needs, and data sensitivity. Never enforce an arbitrary universal day count. Retests may need prior evidence to verify changes; incidents may mandate legal holds on originals. At the same time, never retain live tokens/PII unnecessarily.

## 29. Reporting for Vendor, Cloud, and Third-Party Scope

### 29.1. Pentest Findings at Third-Party Boundaries

A learning system using email/payment/analytics providers can surface findings at:
- Organization-managed API integrations.
- Vendor-managed supplier products.
- Shared configuration/identity boundaries.
- Customer tenant settings.
- Supply-chain dependencies.

Reports must clarify **responsibility boundaries**. Never blame a vendor because our API sent unauthorized data; equally, never assume a supplier attestation applies to every version.

### 29.2. Elements to Record

- Product/vendor name per classification.
- Actual version/edition/deployment model if known.
- Ownership/control responsibility.
- Permitted testing conditions and scope.
- Whether evidence belongs to customer or vendor systems.
- Supplier report/attestation and period covered.
- Contact/disclosure/incident processes.
- Customer-side compensating controls.
- Contractual follow-ups and risk owner.
- Unknowns where vendor implementation evidence is unavailable.

### 29.3. Opaque SaaS Architectures

Lacking package-level SBOMs or source access **does not prove a vendor is insecure**. Log the supplier evidence gap, assurance requests, contracts, vulnerability disclosure SLAs, and customer-boundary tests within authority. Never invent vendor packages or attack paths.

### 29.4. Material Third-Party Constraints Belong in the Executive Summary

If a critical workflow relies on an out-of-scope vendor, that constraint impacts confidence in the entire business security objective. Never bury it on page 200 if executives need to decide on risk acceptance.

## 30. Reporting Metrics and Dashboards for Pentesting

### 30.1. Useful Metrics

| Metric | Purpose | Limitation |
|---|---|---|
| **Unique confirmed findings by priority** | Track remaining technical risk | Severity does not equal business impact |
| **Untriaged/uncertain candidates** | Track evidence debt and potential risk | Never equate Unknown with Low |
| **Risk-weighted coverage** | Were critical paths tested? | Weights/rubrics must be transparent |
| **Test execution outcomes** | Pass/Fail/Blocked/Not Run/Unknown | Planned does not equal executed |
| **Authenticated endpoint coverage** | Genuinely tested protected routes | 200 on login page is insufficient |
| **Affected assets per finding** | Remediation blast radius | One root cause may hit many instances |
| **Time to triage/verify** | Process effectiveness | Speed does not guarantee accuracy |
| **Time to deploy fix** | Rollout progress | PR merged does not equal deployed |
| **Time from deploy to verified retest** | Closure latency | Tool failures do not count as passes |
| **Reopened findings** | Regression/rollback detection | Rising counts may simply reflect better observability |
| **Partial remediation backlog** | Unfixed assets/paths | Never fold into Fixed |
| **Overdue high-risk findings** | Escalation triggers | SLAs carry separate exceptions |
| **Expired exceptions** | Governance debt | Accepted is not fixed |
| **Scanner health/coverage** | Reliability of automated evidence | Healthy scans still miss business logic |
| **Remediation verified by risk class** | Control-effectiveness tracking | State population/period |
| **Ownerless findings/assets** | Governance/inventory quality | Lacking an owner does not remove risk |
| **Evidence completeness** | Traceability/provenance | Having a link does not prove link validity |
| **Retest failure rate** | Fix quality | Compare test scope/roles fairly |

### 30.2. Use Accurate Denominators

"90% of findings closed" is ambiguous if:
- 100 scanner alerts yielded only 40 confirmed findings?
- 30 closed as false positives?
- 20 risk-accepted yet unpatched?
- 10 duplicate links?
- 15 findings await retest?
- One vulnerability still affects 200 deployments?
- 5 scanner jobs failed?

Track split metrics:
- **Confirmed TP → Verified Fixed**.
- **Confirmed TP → Mitigated/Risk Accepted**.
- **Candidate → FP/Unknown/Not Applicable**.
- **Affected instances fixed / total affected instances**.
- **Tested required operations / in-scope required operations**.
- **Healthy scan runs / attempted scans**.

### 30.3. Never Compare Raw Finding Counts Across Pentests

Pentest A having 10 findings while Pentest B has 3 does not prove B is "more secure," because:
- B had narrower scope.
- B lacked credentials.
- B spent less time on business logic.
- A tested cross-tenant/worker flows.
- B hit a WAF blocking its scanner.
- Code/runtime architectures differed.
- B used a different tool/reporting taxonomy.

Normalize for **scope, duration, objectives, methods, skill, and test coverage** before comparing trends.

### 30.4. Perverse KPI Incentives

If leadership demands "0 High findings" regardless of coverage, teams may drop high-risk scope or downgrade severities. Build dashboards around **risk reduction + evidence quality + remediation verification + unknowns**, not low raw bug counts.

## 31. Responsibility Matrix (RACI) and Independence

R = Responsible, A = Accountable, C = Consulted, I = Informed; illustrative matrix, never overrides live org permissions.

| Activity | Pentest Team | AppSec / Assurance | Product / Dev Owner | Platform / SRE | Risk / Business Owner |
|---|---|---|---|---|---|
| ROE, scope, and test safety | R | A/R | C | C | C |
| Test plan and methodology | A/R | C | C | C | I |
| Evidence capture/reproduction | A/R | C | C | C | I |
| Technical triage/severity | R | A/R | C | C | C |
| Report drafting/QA | R | A/R | C factual | C factual | I |
| Business impact/risk priority | C | R | R | C | A |
| Root-cause remediation | C | C | A/R | R config/deploy | I |
| Production deployment proof | I | C | C | A/R | I |
| Retest and independent closure | R | A/R | C | R deployment | C |
| Risk acceptance/exceptions | I | C | C | C | A/R |
| Distribution/classification | R | A/R | C | I | C |
| Monitoring/reopen | C | A/R | R application | R runtime | C |

### 31.1. Separate Three Distinct Approvals

- **Approval to test:** authorizes engagement, scope, and safety.
- **Approval to release report:** technical/quality/privacy review.
- **Approval to accept residual risk:** governance decision reserved for the proper Risk Owner.

These are **different**. A reviewer signing off report publication does not accept a High vulnerability. A dev owner confirming a fix PR merged does not certify pentest closure.

### 31.2. Finding Disagreements and Escalation

If a developer calls a finding FP while the tester observed data leakage:
1. Review policy and expected/actual together.
2. Check actor/resource fixtures.
3. Inspect anonymized evidence and build/timestamps.
4. Re-test in an authorized lab.
5. Document both rationales.
6. Escalate to qualified AppSec/risk authority if unresolved.
7. Never drop a finding from the report without a decision trail.

## 32. YAML Template for Evidence and Report Metadata Management

This is an **illustrative record schema, not a mandatory standard across pentest tools**. Values are placeholders; zero real tests ran and it must never be cited to attest a control.

~~~yaml
report:
  report_id: "PT-LEARN-EXAMPLE-2026-01"
  title: "Learning Platform authorized penetration test"
  module: "SECURITY_SECURITY_ASSURANCE"
  classification: "CONFIDENTIAL-EXAMPLE"
  version: "draft-0.1"
  issued_at: "populate-real-issue-time"
  test_period:
    start: "populate-real-start"
    end: "populate-real-end"
  prepared_by: "assign-authorized-tester"
  technical_reviewer: "assign-reviewer"
  distribution: ["authorized-recipients-only"]
engagement:
  authorization_reference: "link-to-approved-ROE"
  scope_reference: "link-to-signed-scope"
  objectives:
    - "Cross-tenant grade confidentiality"
    - "Privileged report export authorization"
    - "Authenticated API and worker paths"
  safety:
    synthetic_data_only: true
    destructive_testing_allowed: false
    production_dos_tests_allowed: false
  known_exclusions:
    - "Legacy batch exporter pending authorization"
    - "Third-party email service"
tested_target:
  service: "learning-api"
  environment: "staging"
  source_revision: "populate-commit"
  image_digest: "populate-image-sha256"
  configuration_reference: "populate-config-id"
  api_spec_version: "populate-openapi-version"
methodology:
  references: ["document-actual-guidance-versions"]
  scan_tools: ["populate-real-tool-and-version"]
  authentication_profiles: ["synthetic-teacher-A", "synthetic-teacher-B"]
  test_cases_executed: ["populate-test-ids"]
  blocked_tests: ["populate-blocked-tests-and-reasons"]
findings:
  - id: "PT-LEARN-001"
    title: "Cross-tenant grade export"
    technical_verdict: "EXAMPLE_NOT_ACTUALLY_TESTED"
    severity: "EXAMPLE_HIGH_NOT_SCORED"
    affected_assets: ["learning-api", "report-worker"]
    business_risk: "Unauthorized access to student grade data"
    original_evidence_refs: ["populate-evidence-id"]
    confidence: "pending-actual-assessment"
    root_cause_status: "hypothesis"
    remediation_owner: "assign-owner"
    remediation_status: "PENDING"
    acceptance_criteria_ref: "link-to-negative-and-positive-tests"
    retest:
      status: "NOT_RUN"
      evidence_refs: []
    residual_risk:
      status: "NOT_DECIDED"
      approver: "assign-authorized-risk-owner"
      expiry: null
evidence_controls:
  storage: "populate-restricted-evidence-location"
  redaction_review: "PENDING"
  retention_policy: "populate-approved-policy"
assurance:
  claim_status: "INSUFFICIENT_EVIDENCE"
  reviewer: "assign-assessor"
  limitations:
    - "Illustrative content, not a live assessment"
  reassess_on:
    - "New authorization-sensitive API route"
    - "Tenant/role/worker policy change"
    - "Image rollback or deployment drift"
    - "Incident or test finding recurrence"
~~~

### 32.1. Every Version Needs a Single Source of Truth

Do not leave YAML files sitting unowned in a folder. Report control records should maintain:
- Immutable reference to the published report version.
- Source/test/evidence IDs.
- Full change history.
- Status transitions.
- Expected vs. actual outcomes.
- Linked fixes/PRs/deploy IDs.
- Risk approvals and expiries.
- Restricted access and retention.

### 32.2. Never Turn Placeholders into Live Evidence

Strings like "populate..." and "EXAMPLE..." intentionally stress that **no real results exist yet**. When implementing, replace with verified data; if missing, record Unknown/Pending rather than inventing dates, scores, versions, or test statuses.

## 33. Pentest Report Quality Requirements Catalog

Codes **PTR-REQ-001…PTR-REQ-030** are **lesson-specific illustrative IDs**, not international standards or official control IDs. Organizations must define actual policies, risk tiers, owners, and acceptance criteria before adoption.

| ID | Requirement | Verification Method |
|---|---|---|
| **PTR-REQ-001** | Report has ID/version/issue date/classification | Header and version review |
| **PTR-REQ-002** | Engagement has written authorization | Approved RoE/scope references |
| **PTR-REQ-003** | Test window and target builds/configs recorded | Target identity + timestamps |
| **PTR-REQ-004** | In-scope/out-of-scope assets transparent | Service/host/API/region/tenant inventory |
| **PTR-REQ-005** | ROE restrictions and safety stated | Allowed/prohibited tests, stop/cleanup records |
| **PTR-REQ-006** | Methodology/tool versions carry provenance | Test plan, tool run IDs, rule configs |
| **PTR-REQ-007** | Coverage matrix distinguishes executed/blocked/not run | Actual run evidence and test population |
| **PTR-REQ-008** | Executive summary states business risks/decisions | Cross-check with technical findings |
| **PTR-REQ-009** | Findings summary includes IDs/owners/states | Referenced detailed records |
| **PTR-REQ-010** | Confirmed findings show expected vs. actual | Test oracle/behavior evidence |
| **PTR-REQ-011** | Findings provide safe reproductions | Given–When–Then, synthetic data |
| **PTR-REQ-012** | Evidence IDs carry metadata and access controls | Source/time/target/digest, repository QA |
| **PTR-REQ-013** | Reports omit tokens/secrets/PII against policy | Redaction/privacy/security review |
| **PTR-REQ-014** | Severities include rationale/context and score provenance | Impact, preconditions, CVSS vector if used |
| **PTR-REQ-015** | Confidence/unknowns presented honestly | TP/FP/Under Investigation taxonomy |
| **PTR-REQ-016** | Root cause explicitly marked confirmed vs. hypothesis | Code/config/test evidence links |
| **PTR-REQ-017** | Recommendations are actionable and measurable | Security objective, fixes, acceptance criteria |
| **PTR-REQ-018** | Compensating controls separated from permanent fixes | TP/Mitigated/Risk accepted fields |
| **PTR-REQ-019** | Every finding has owner/priority/next action | Tracker links, SLA/escalation |
| **PTR-REQ-020** | Sibling/async paths addressed where relevant | API/worker/queue/storage tests or explicit gap |
| **PTR-REQ-021** | Report makes zero claims beyond scope | Audit summary vs. coverage/exclusions |
| **PTR-REQ-022** | DAST scan health/authorization proven | Login/session/crawl/error evidence |
| **PTR-REQ-023** | Technical findings and executive stats match | IDs/count/status cross-check |
| **PTR-REQ-024** | Finding register separates technical vs. remediation status | Status taxonomy and audit trail |
| **PTR-REQ-025** | Retests prove fix in deployed target | Commit/build/image/config + result links |
| **PTR-REQ-026** | Closure records reviewer, limits, residual risk | Sign-off and acceptance/reopen triggers |
| **PTR-REQ-027** | Peer QA & factual review carry history | Draft/reviewer/changes/changelog |
| **PTR-REQ-028** | Secure distribution/retention/access managed | Named recipients, permissions, archive policy |
| **PTR-REQ-029** | Metrics define population/time/state | Numerator/denominator/exclusions and notes |
| **PTR-REQ-030** | Report links security requirements to evidence | CAE/control–test–finding–fix traceability |

### 33.1. A Complete Requirement: PTR-REQ-010

**Statement:** Every finding marked **CONFIRMED** in the final report must specify the expected security requirement, actor/resource/test preconditions, observed actual outcome, provenance-backed evidence, and concrete scope.

**Risk:** an unverified scanner heuristic raises a High alert without proving a violation, misdirecting priorities and fixes.

**Positive case:** synthetic BOLA test reveals an unauthorized role creating an export job; record contains authorization matrix, request ID, and downstream job evidence.

**Negative test:** scanner flags SQLi solely on intermittent 500s without query proof; report must mark Needs Validation or further technical review—never auto-confirm.

**Owner:** Pentest lead and AppSec reviewer.

**Evidence:** finding record, original test run, reviewer sign-off, and linkage.

### 33.2. A Complete Requirement: PTR-REQ-021

**Statement:** Executive/technical claims must exclude untested endpoints, regions, roles, vendor components, or runtime versions unless independent reasoning and evidence firmly justify generalization.

**Acceptance:** if a report claims all production users are safe after scanning only a staging API while omitting workers and DR regions, assurance QA must flag the overclaim, mandate scope edits, record limitations, and plan follow-up.

### 33.3. A Complete Requirement: PTR-REQ-025

**Statement:** A retest addendum must never mark a finding VERIFIED_FIXED without proof of the fix in the in-scope artifact/deployment and targeted testing under matching preconditions.

**Acceptance:** PR merged while old image still runs → Partial/Pending; scanner times out/401s → Inconclusive; exact fixed digest with positive/negative/side-effect tests passing → reviewer may verify closure within scope.

### 33.4. Requirements Do Not Replace Assessment Skill

A report filling all 30 fields can still fail if:
- "Expected" policies were fabricated.
- Scanner tests ran under the wrong actor.
- Risk scores were assigned arbitrarily.
- Live leaked data went unreported.
- Reviewers signed off without reading evidence.
- Runtime rolled back to another version.

Evaluate **substance and evidence**, never just template checkboxes.

## 34. Matrix of 40 Pentest Report Quality Checks

Codes **PTR-T01…PTR-T40** test **reporting process, data quality, and assurance**, not 40 exploit payloads. Select based on criticality/purpose; live executions require evidence.

| Test ID | Verification Scenario | Expected |
|---|---|---|
| **PTR-T01** | Report lacks authorization/ROE reference | Do not release as an authorized report |
| **PTR-T02** | In-scope host and report target mismatch | Flag scope/asset discrepancy |
| **PTR-T03** | Test window and report date unclear | Require time provenance |
| **PTR-T04** | Artifact version/digest missing | Restrict claim; add mapping |
| **PTR-T05** | Endpoint marked "tested" without run evidence | Mark Not Run/Unknown |
| **PTR-T06** | DAST crawled only the login page | Coverage gap, not "no vulnerabilities" |
| **PTR-T07** | Scanner timed out yet output zero findings | Tool error, not Pass |
| **PTR-T08** | SQLi finding rests solely on HTTP 500 | Needs Validation |
| **PTR-T09** | BOLA includes actor/resource/tenant matrix and job evidence | Supported technical TP |
| **PTR-T10** | BOLA request denied, yet file still created | Retest Fail/Partial |
| **PTR-T11** | Valid positive actor receives 503 | Regression/availability issue, not fixed |
| **PTR-T12** | High risk lacks preconditions/impact rationale | Risk review required |
| **PTR-T13** | CVSS shows number without version/vector | Incomplete scoring evidence |
| **PTR-T14** | CWE/CVE applied to wrong target | Mapping correction |
| **PTR-T15** | Executive counts 3 Highs, appendix holds 2 | Consistency QA fail |
| **PTR-T16** | Duplicate records lack master link | Dedup review, preserve affected paths |
| **PTR-T17** | FP finding lacks technical rationale | Do not auto-discard |
| **PTR-T18** | Risk accepted labeled "fixed" | Status taxonomy QA fail |
| **PTR-T19** | Scanner shows 0 alerts while protected routes return 401 | Insufficient coverage |
| **PTR-T20** | Screenshot exposes reusable synthetic token | Redact/revoke/handle per policy |
| **PTR-T21** | Raw student grades in appendix | Data minimization/privacy QA fail |
| **PTR-T22** | Evidence ID inaccessible to reviewer | Evidence completeness gap |
| **PTR-T23** | Evidence timestamp falls outside test window | Investigate; no unsupported claim |
| **PTR-T24** | Screenshot lacks actor/target context | Supplement trace/test record |
| **PTR-T25** | Attack chain extrapolates all tenants from one fixture | Distinguish observed vs. potential |
| **PTR-T26** | Hypothesized root cause stated as "verified" | Label hypothesis; request source review |
| **PTR-T27** | Advice "add validation" lacks acceptance | Actionability QA fail |
| **PTR-T28** | Fix merged yet undeployed | Retest status pending |
| **PTR-T29** | Mutable image tag differs from tested digest | Deployment binding fail |
| **PTR-T30** | One region still runs vulnerable image | PARTIALLY_FIXED, not full closure |
| **PTR-T31** | WAF blocks test while code remains weak | MITIGATED, not FP |
| **PTR-T32** | Rollback occurs post-closure | Reopen trigger/event verified |
| **PTR-T33** | Out-of-scope vendor claimed safe | Scope overclaim |
| **PTR-T34** | SaaS lacks package SBOM | Supplier evidence gap; never invent packages |
| **PTR-T35** | Retest skips original reproduction | Insufficient for verified closure |
| **PTR-T36** | Redacted report overwrites original evidence | Chain-of-custody/change QA fail |
| **PTR-T37** | External sharing lacks access approval | Distribution security fail |
| **PTR-T38** | Expired exception still counted mitigated | Governance escalation |
| **PTR-T39** | Dashboard "90% closed" lumps FP/accepted/duplicate | Fix status denominator/semantics |
| **PTR-T40** | New endpoint/role/worker path added post-engagement | Trigger new assessment; scope old report |

### 34.1. Assessing QA Coverage Itself

Having 40 matrix test cases **does not mean 40 tests ran**. Log:
- Relevant tests selected.
- Executed / Pass / Fail / Blocked / Not Applicable.
- Reviewer and timestamp.
- Evidence per result.
- Remediation of QA failures pre-release.
- Policy-approved exceptions with scope/owner.

### 34.2. Testing with a Flawed Report Fixture

Teams can build a **flawed sample report** with deliberate defects:
- Scope omits staging/production.
- Executive summary miscounts findings.
- A "Critical" finding rests solely on HTTP 500.
- A screenshot leaks a synthetic secret.
- A finding closed despite undeployed image.
- An expired exception.
- 5 routes marked "tested" lacking test runs.
- Missing reviewer sign-off.

Have trainees detect, classify, fix, and write a **QA disposition**. This trains readers to assess reports critically rather than merely authoring them.

## 35. Concise Yet Logically Complete Pentest Report Sample

All data in this section is **hypothetical for instruction**, not findings from a real system.

### 35.1. Cover Page

~~~text
Report ID: PT-LEARN-EXAMPLE-01
Title: Pentest Report - Learning Platform
Classification: Confidential - training example
Version: Draft 0.1
Testing window: [Populate actual dates/time zone]
Target: Learning API staging release R, Report Worker release W
Authorized scope: [Reference to approved RoE]
Prepared by: [Authorized testing team]
Reviewed by: [Security assurance reviewer]
Distribution: [Named recipients per policy]
~~~

### 35.2. Executive Summary

> This hypothetical test focused on authentication, object-level authorization, and student grade exports across two synthetic tenants. One illustrative High finding involves Teacher A—unassigned to Class B—initiating an export job, risking grade disclosure across API–worker–storage. Triage of a SQL injection alert lacks sufficient evidence and is not counted as confirmed. Legacy batch operations and third-party services fell outside tested scope. Priorities are fixing relational authorization in the API and worker, verifying file/download scope, deploying fixed images, and retesting with reviewer sign-off.

### 35.3. Scope & Methodology

- **In scope:** grade/export API operations, synthetic teacher/learner identities, report queue/worker, and private storage in staging; actual route/test lists logged at runtime.
- **Excluded:** vendor email service, destructive production tests, unauthorized legacy batch export.
- **Methods:** approved authenticated API tests, business-logic negative/positive tests, safe scanners, authorized source/config review, correlation with logs/queue/storage.
- **Constraints:** limited test identities, bounded job execution, zero real learner records.
- **Evidence:** tool/test run references, redacted requests/responses, job/storage correlation IDs.
- **Assessment period:** time bounds populated prior to release.

### 35.4. Findings Summary

| ID | Finding | State | Risk | Action |
|---|---|---|---|---|
| PT-001 | Cross-tenant grade export | Confirmed example | High example | Fix relation-aware authorization |
| PT-002 | Signed URL lifetime | Under investigation | TBD | Verify policy/actual TTL/download scope |
| PT-003 | Suspected SQLi in sorting | Needs validation | TBD | Code/query inspection and lab tests |
| GAP-001 | Legacy batch exporter untested | Evidence gap | Risk review | Assign owner, authorize assessment |

### 35.5. Technical Finding PT-001

**Requirement:** actors create/download reports only for authorized classes.

**Preconditions:** synthetic Teacher A, unassigned Class B.

**Expected:** denial, zero export jobs, zero data disclosure.

**Observed:** synthetic scenario demonstrates job acceptance for Class B (training assumption).

**Evidence needed:** request ID, actor/resource proof, response, job/file assertions, tool/build/time, test logs. No raw tokens/grades.

**Risk:** confidentiality risk across tenant boundary; do not extrapolate affected user counts.

**Root-cause hypothesis:** role-only check and worker reliance on queued `classId`.

**Remediation:** scoped authorization in API and worker, trusted job records, scoped DB access, private report downloads, auditing, and tests.

**Retest:** negative Actor B, positive assigned teacher, side-effect checks, worker replay/temporal cases where relevant, deployed digest proof.

**Owner:** Learning Backend/Worker, due date per organizational policy.

**Status:** Open, remediation not yet evidenced.

### 35.6. Assumptions and Limitations

- No evidence that tenants/regions outside fixtures are affected.
- No evidence production exploitation occurred.
- Legacy export untested; not "safe."
- Scanner results valid only for recorded tools/credentials/rules.
- Retests not yet run; never mark "Fixed."
- Production evidence access depends on approved authority.

### 35.7. Recommended Next Steps

1. Assign severity/risk owner and confirm asset population.
2. Triage PT-002/PT-003, keeping Uncertain status until evidenced.
3. Fix PT-001 in API/worker; add regression tests.
4. Build/release approved artifact; verify deployed digest.
5. Retest exact scope/roles and downstream side effects.
6. Record reviewer acceptance or gaps/residual risks.
7. Assess legacy batch exporter once authorized.
8. Maintain monitoring and reopen triggers for rollbacks/regressions.

### 35.8. Report Sign-Off

The report reviewer confirms **the report followed proper process and reflects supplied evidence**, not that all findings are remediated. Product/Risk Owners receive the report and assign actions; closure/retests follow separate decisions.

## 36. Common Mistakes When Writing Pentest Reports

**"Pentest found no Criticals, so the system is safe."** Negative results mean none found in scope/method/time; unknown assets and false negatives may remain.

**"More CVEs/findings make a better report."** Untriaged scanner noise buries real risk; a few business-critical findings outweigh hundreds of low-confidence alerts.

**"Executive summary can just copy the technical table."** Leadership needs business risk, uncertainty, decisions, and action owners.

**"Long reports equal strong evidence."** Formatting never replaces test coverage, provenance, accuracy, and retests.

**"CVSS score equals business risk."** Data/exposure context and controls shift priorities; state versions/vectors and rationale.

**"Every HTTP 500 is SQL injection."** Verify unsafe query/data flow; parser/network timeouts are common alternatives.

**"Failed to exploit once means false positive."** Preconditions/roles/states/timing/coverage may have been missing.

**"WAF blocks payload means source bug is fixed."** Likely merely mitigated; log residual risk.

**"HTTP 403 means zero unauthorized side effects."** Queue jobs/files/emails may fire before denial.

**"Response body lacks PII means zero leak."** Metadata, caches, object storage, logs, or workers may still leak.

**"Auth login passed means authorization tested."** Resource-relation/tenant/role tests are still required.

**"Methodology cites OWASP/NIST means full framework compliance."** State exact mappings, executed tests, versions, and limitations.

**"Pentest covered the app because scanner crawled all public URLs."** Protected routes, GraphQL/async/job logic likely remained untouched.

**"All High findings are confirmed true."** Severity differs from technical validity; track uncertainty separately.

**"A full PoC must exfiltrate live data."** Synthetic/minimal proofs suffice safely within RoE.

**"More screenshots/raw HTTP logs are better."** Risks leaking secrets, PII, or credentials; capture only needed evidence with access controls.

**"Staging data is always fake."** Check fixture provenance; staging sometimes clones production data.

**"I took a screenshot so test metadata isn't needed."** Screenshots missing actor, target, timestamp, and route are insufficient.

**"Root cause is known because the tester guessed it."** Black-box behavior supports hypotheses; root causes need proportional code/config/architecture evidence.

**"One vulnerability in one tenant proves all tenants affected."** Separate observed from potential/unknown and verify population.

**"Deduplicating a finding drops its occurrences."** Loses affected paths/owners/tests, causing premature closure.

**"No vendor evidence means the vendor is vulnerable."** Log the supplier gap and boundary; never fabricate technical findings.

**"Fix PR merged means Verified Fixed."** Requires build/deploy identity and retesting.

**"Scanner clean post-fix means all paths fixed."** Auth/rulesets/targets may have shifted; manual business logic and side effects still need checks.

**"Rollbacks don't affect security state."** Vulnerable artifacts can return and trigger reopens.

**"Risk accepted means omit from report."** Technical weaknesses still require logging, residual risk, approvals, and expiries.

**"Report review equals risk acceptance."** Report QA/sign-off and risk-owner decisions belong to distinct authorities.

**"Every finding needs a CVE."** Many business-logic/authorization flaws have no CVE.

**"An SCA weakness proves exploitation."** Advisory matching and product reachability/exposure are separate analyses.

**"A 40-row test plan means 40 tests ran."** Catalogs/plans are not execution evidence.

**"100% coverage" without a denominator.** Missing asset inventories or exclusions make percentages misleading.

**"Latest report replaces history."** Versioning, original evidence, and retest addenda track changes over time.

**"Technically fixed means skip incident/privacy review."** Pre-fix exposure may still require investigation under applicable duties.

**"Reports with full reproductions can be shared publicly."** Enforce classification, authorized recipients, and redaction.

**"Pentest results are permanent security certificates."** Systems/threats/deployments evolve, requiring continuous assurance and risk-based retesting.

## 37. Practice Exercises

### Exercise A — Writing an Executive Summary

Three hypothetical inputs: one High finding on cross-tenant export; two Mediums on signed downloads and logging; one High-potential candidate lacking evidence. Scope covers staging Learning API, test identities, and workers; legacy batch is out of scope.

Write a **two-paragraph maximum** summary covering business risk, priorities, limitations, and owners/next decisions. Never state "three vulnerabilities exist" while the candidate remains unverified.

### Exercise B — Scope and Coverage Matrix

An engagement was authorized for 40 API operations across two services and three roles. The team ran 30 operations, 5 were blocked by expired OAuth tokens, and 5 did not run; only the Teacher role got negative tests. Build a scope/coverage table with denominators, test outcomes, and conclusion limits.

### Exercise C — Justified Severity Scoring

Two findings: XSS on an undeployed test-only admin page, and cross-tenant grade-export BOLA on a production-equivalent API. Assign technical statuses and risk priorities from assumptions without inventing numeric CVSS scores lacking vector conditions. Note what still needs verification.

### Exercise D — End-to-End BOLA

A system includes Learning API, queue, report worker, and private storage. Teacher A can export unassigned Class B. Draft a complete technical finding with expected/actual, actor/resource fixtures, impact, root-cause hypothesis, remediation, test evidence, and retest criteria.

### Exercise E — 403 Yet Queue Job Runs

After a hotfix, the API returns 403 for unauthorized exports, yet the worker generates a file seconds later. Report the finding as Fixed, Partially Fixed, or Still Present—justifying via **downstream evidence**, observation windows, and owner assignments.

### Exercise F — SQL Injection Heuristic

DAST observes HTTP 500 when a query param holds special characters amid high network latency. Draft a finding record with **Needs Validation** and a test plan separating parser failures, query construction, WAF, and DB behavior—without destructive payloads.

### Exercise G — XSS Across Three Contexts

A user `displayName` renders in HTML text, an attribute, and inline script across three views. Write three test cases, encoding requirements, expected outcomes, and how to report observed vs. unverified paths.

### Exercise H — Secrets in Evidence

A scanner report captures an `Authorization` header with an active token plus screenshots showing student emails/grades. Propose containment/rotation if needed, redaction, evidence vaulting, distribution controls, and event logging—distinguishing fixing the report from fixing the root vulnerability.

### Exercise I — Out-of-Authority Scope

A tester spots a linked vendor API endpoint outside the authorized list and wants to scan it to prove risk. Write the halt/escalation steps, scope/ROE update, and limitation note without expanding testing rights unilaterally.

### Exercise J — Retest After PR Merged

Developers merge an SQLi fix, staging scans clean, yet production still runs the old image digest. Draft a retest addendum and accurate status, proposing build/deploy proofs and targeted tests.

### Exercise K — Rollback Regression

A service rolls back to a vulnerable image after an outage. Design reopen triggers, risk/incident steps, deployed-population checks, compensating controls, and a retest plan.

### Exercise L — Risk Acceptance

The Risk Owner wants to accept a High finding for three months due to deadlines. Draft a risk acceptance record covering rationale, technical state, scope, data/impact, compensating controls, approver, expiry, monitoring, and remediation action—never flipping status to FP.

### Exercise M — CVSS vs. Business Priority

A scanner rates an unexposed test-only worker dependency High; a business authz flaw lacks a CVSS score yet affects grade exports. Write a contextual prioritization explaining evidence gaps and why numeric CVSS cannot replace decisions.

### Exercise N — Report QA

A draft lists 2 High findings in the appendix while the executive summary says 4; one screenshot leaks a token, one finding omits target version, one retired endpoint is marked "not applicable" without proof, and a legacy path was dropped silently from scope. Log QA defects with reporting severity, owners, and required fixes.

### Exercise O — Traceability and CAE

Build a **security objective → threat scenario → test → finding → fix → retest → evidence** matrix for cross-tenant grade export. Write Claim–Argument–Evidence specifying version, timeframe, and exclusions without overclaiming untested production.

### Exercise P — Populating YAML Metadata

Using the lesson's YAML template, fill realistic hypothetical data. Link finding IDs to synthetic reproductions, evidence refs, remediation owners, and retest statuses—keeping **PENDING** for unrun items without faking Passes.

### Exercise Q — Supplier Shared Responsibility

A SaaS analytics provider supplies neither pentest reports nor package-level BOMs; buyers may test customer-side integrations. Document the supplier assurance gap, authorized customer-boundary tests, contractual questions, residual risk/owner, and limitations.

### Exercise R — Metrics and Denominators

120 scanner alerts break down into: 30 confirmed TPs, 40 FPs, 20 duplicates, 10 Needs Validation, and 20 untriaged. Of the 12 confirmed findings with code fixes, 7 have deploy proof, 5 have targeted retests, and 2 have partial rollouts. Build a dashboard **without overlapping counts** or assuming all 5 are verified, listing numbers needed to calculate Verified Fixed.

### Exercise S — 90-Day Pentest Reporting Program

Design a 90-day improvement plan:
1. Select report template and classification policy.
2. Build an approved RoE/scope registry.
3. Inventory critical services/APIs/roles/tenants.
4. Standardize finding taxonomy and risk assessment.
5. Create synthetic data and safe reproduction standards.
6. Set up evidence store, redaction, and access controls.
7. Define risk-based review/sign-off.
8. Link findings to tickets/asset owners.
9. Add deployment digests and retest evidence.
10. Build an executive dashboard showing unknowns and coverage.
11. Drill a BOLA remediation/rollback scenario.
12. Publish a CAE report with limitations/continuous monitoring.

Include **measurable acceptance criteria, owners, and deliverable evidence** per phase.

### Exercise T — Comprehensive Case Study

A Learning Platform pentest records:
- 22 approved targets, 17 actually tested.
- 3 targets failed OAuth credentials; 2 excluded by ROE.
- 8 confirmed findings (2 High, 4 Medium, 2 Low).
- 4 suspicious candidates lacking sufficient proof.
- 3 High-potential findings possibly overlapping 2 confirmed? Unmapped.
- One export API finding hits 5 instances; only 3 deployed fixes.
- One report worker out of scope remains unreviewed.
- 2 screenshots expose synthetic PII identifying test users.
- 1 risk-accepted exception expired.
- Recent scanner lost auth yet dashboard reads "no findings."
- Executive summary claims "entire system evaluated and secure."

Tasks:
1. Rewrite the executive claim accurately within scope.
2. Construct affected/tested populations with statuses.
3. Draft technical/evidence/privacy QA findings.
4. Assign actions/owners/priorities for the top 10 items.
5. Design targeted retest/rollout proofs.
6. Separate confirmed/unknown/false positive/risk accepted/partial.
7. Define disclosure/distribution approvals.
8. Build CAE and limits without assuming full remediation.

## 38. Quality Pentest Report Checklist

Checklists assist verification; **they do not certify a system is vulnerability-free**.

### 38.1. Engagement and Scope

- [ ] Engagement has written authorization and approved Rules of Engagement.
- [ ] Testing period/timezone, report issue version, and target build/config are explicit.
- [ ] In-scope/out-of-scope assets/services/regions/roles/tenants listed.
- [ ] Test objectives derive from security goals/business risks.
- [ ] Allowed/forbidden techniques, rate limits, and stop conditions clear.
- [ ] Third-party/vendor services have ownership/authorization boundaries.
- [ ] Data fixtures and account roles verified; no arbitrary real secrets used.
- [ ] Unknown/unreachable/decommissioned assets carry explicit status/rationale.
- [ ] Test coverage reports denominators and actually executed paths.
- [ ] Tool errors, auth failures, and blocked/not-run tests never count as Pass.

### 38.2. Report and Findings

- [ ] Executive summary presents business risks, priorities, decisions, limits.
- [ ] Report classification, ID, version, and recipients managed.
- [ ] Summary table matches detailed finding IDs/states/severities.
- [ ] Technical TP/FP/Unknown/Duplicate/Not Applicable distinguished.
- [ ] Severity and priority include context/assumptions, plus CVSS version/vector where used.
- [ ] Every confirmed finding states expected vs. actual security behavior.
- [ ] Reproductions record actor/resource/preconditions/target/time.
- [ ] PoCs are minimal and safe, avoiding live data extraction.
- [ ] Impact separates observed/potential/unknown.
- [ ] Root cause accurately flagged confirmed vs. hypothesis.
- [ ] Affected endpoints/services/versions/instances retain full occurrences.
- [ ] Fresh scan findings never auto-labeled confirmed.
- [ ] Positive/negative/sibling/async tests covered where relevant.
- [ ] Recommendations target root cause and define test oracles.
- [ ] Technical issues and business incident/privacy duties kept distinct.

### 38.3. Evidence and Assurance

- [ ] Evidence refs carry unique IDs, sources, collectors, timestamps.
- [ ] Scanner/tool versions, rulesets, credential profiles, and scan policies carry provenance.
- [ ] Evidence integrity preserved with controlled original/redacted copies.
- [ ] Zero live cookies, keys, tokens, or raw student data in shared reports.
- [ ] Screenshots/logs carry actor/target/build context and test-run links.
- [ ] Methodology references cite exact scope/version without overclaiming coverage.
- [ ] Claim–Argument–Evidence/requirements traceability included for assurance.
- [ ] Design/implementation/operating effectiveness separated.
- [ ] Claims bounded by tested scope/build/time/roles/regions and available evidence.
- [ ] Third-party findings/data clearly state supplier evidence boundaries.
- [ ] Unverified items have owners/next actions.
- [ ] Authorized reviewers/approvers and complete report QA/changelog.

### 38.4. Remediation, Retest, and Governance

- [ ] Findings have owners, risk priorities, and policy deadlines.
- [ ] Containment/mitigation separated from permanent fixes and risk acceptance.
- [ ] Accepted risks/exceptions carry authority, scope, review period, expiry.
- [ ] PRs/fixes link to immutable artifact/build/deployment proofs.
- [ ] Retest addendum records target/time/tool/expected/actual and limitations.
- [ ] Original vulnerabilities and sibling paths appropriately retested.
- [ ] Legitimate positive actions still work post-fix.
- [ ] Unauthorized DB/queue/file/vendor side effects checked where relevant.
- [ ] Live production fleet/regions/worker images reconciled within scope.
- [ ] Partially Fixed/Not Retested/Blocked never marked Verified Fixed.
- [ ] Rollback/regression/new API/incident reopen triggers defined.
- [ ] Scan health, asset coverage, and open findings monitored.
- [ ] Report distribution/retention and next review managed.
- [ ] Dashboard metrics define populations, states, exclusions, and periods.
- [ ] Zero "100% secure" claims where evidence or scope gaps persist.

## 39. Key Takeaways

1. **A pentest report is an evidence-based record of an authorized, goal-driven, scoped test**, not a dump of scanner logs.
2. **Executive summaries** must convey business risks and decisions; **technical findings** must supply steps/evidence for remediation and retesting.
3. **Authorization, RoE, safety, target/build identity, scope, and exclusions** underpin report credibility.
4. **Pentesting is a point-in-time, scoped observation**, never proving all assets/versions are bug-free.
5. A strong finding includes **requirement, actor/preconditions, expected/actual, safe reproduction, root-cause confidence, evidence, impact, fix, owner, and retest criteria**.
6. **Technical validity differs from severity/priority/risk acceptance**; true positive, false positive, unknown, mitigated, and verified fixed are not interchangeable.
7. **CVSS/CWE/CVE/OWASP** aid classification/standardization, yet never replace business context, code/runtime evidence, and decision authority.
8. **Minimal PoCs and protected evidence** beat dumping live data; enforce secret/PII protection, redaction, integrity, retention, and access controls.
9. **Attack narratives** illuminate multi-boundary paths like API → queue → worker → storage, while distinguishing observed/potential/unverified.
10. **Remediation** fixes root causes, **mitigation** lowers risk, and **risk acceptance** is a separate governance call—all requiring owners and evidence.
11. **Retesting is more than a green scanner**: prove the fixed artifact is deployed, targeted negative/positive/side-effect tests pass, and exclusions are disclosed.
12. **Claim–Argument–Evidence** traces security requirements → tests → findings → fixes → verification → residual risk, separating design, implementation, and operating effectiveness.
13. **Report QA, versioning, and controlled distribution** are essential because reports hold sensitive details used for high-stakes decisions.
14. **Metrics require accurate denominators**, separating confirmed/untriaged, fixed/mitigated/accepted, and healthy/failed scans; fewer findings do not mean lower risk.
15. **Post-pentest continuous assurance** demands remediation tracking, retesting, monitoring, handling asset/credential/role/config changes, and reopening upon rollbacks or new discoveries.
