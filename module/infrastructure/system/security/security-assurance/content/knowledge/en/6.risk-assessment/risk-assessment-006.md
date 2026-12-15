# Residual Risk in Security Risk Assessment

## 1. Why does risk remain even after controls are deployed?

A development team enabled MFA for admin accounts, implemented tenant-based authorization, encrypted data, added CI/CD security checks, and configured regular backups. Can the team conclude the system is completely secure?

**No.** Those measures can reduce incident likelihood, limit impact scope, or speed up recovery. Yet sessions can still be hijacked, authorization bugs can appear in new endpoints, encryption keys can leak, and backups might fail to restore. Some causes or conditions still sit outside control boundaries.

**Residual risk** is the **level of risk remaining after accounting for effective treatments and security controls within the assessment scope**. It provides the basis to answer:

- Did controls reduce **likelihood**, **consequence severity**, or both?
- Which scenarios, assets, users, or dependencies still hold unmitigated risk?
- Is there **verification evidence** that controls operate properly across sufficient scope?
- Does the residual risk align with **risk appetite** and approved acceptance criteria?
- If not, who must add safeguards, track findings, or decide treatment?

In the **Risk Assessment** chapter of the **SECURITY_SECURITY_ASSURANCE** module, residual risk connects risk analysis with **security requirements, security controls, testing, auditing, finding remediation, and continuous reassessment**. A claim that "risk has been reduced" must be backed by reasoning and evidence rather than merely purchasing a tool, closing a ticket, or passing a single test run.

> Residual risk **does not equal accepted risk**. An organization must assess remaining risk first, then decide treatment or acceptance through proper authority.

## 2. Distinguishing easily confused concepts

Governance frameworks may name risk states differently. When establishing an assessment program, specify which definitions apply.

| Concept | Meaning in this lesson | Example |
| --- | --- | --- |
| **Inherent risk** | Scenario risk level under the assumption of **excluding selected controls**, per the organization's model. | Cross-tenant access risk if no object-level authorization existed. |
| **Current residual risk** | Risk level **at the time of assessment**, after accounting for controls actually deployed and verified in scope. | Centralized authorization exists, though the export endpoint remains untested. |
| **Target residual risk** | Projected level after completing planned measures; an **estimate/goal**, not the current result. | Expected to drop after adding permission checks and testing export. |
| **Risk appetite** | Type and amount of risk the organization is willing to pursue or retain to achieve objectives. | Zero appetite for broad sensitive data exposure beyond policy limits. |
| **Risk tolerance / acceptance criteria** | Practical boundary used to evaluate permitted risk levels for a specific activity, service, or timeframe. | High risks must escalate to a committee or delegated leadership. |
| **Accepted residual risk** | Risk **actively approved** by an authorized party under defined scope, conditions, and timeframe. | Temporary acceptance of an exception with compensating controls and expiry date. |
| **Realized loss / incident impact** | Actual consequences of a confirmed incident; distinct from pre-incident expected risk. | Service was down for 18 minutes and 250 transactions failed. |

Some organizations define **residual risk** as risk after **all planned treatments complete**, using **current risk** for the state before further action. In that case, state the timeframe, included controls, and assessment type clearly. This lesson uses **current residual risk** to denote the **existing, verified state**, avoiding confusion with target residual risk.

### Risk does not drop to zero just because a security control exists

Every control has **operating conditions, scope, dependencies, and limits**:

- MFA protects normal logins yet may not cover a legacy authentication path.
- Rate limiting curbs abuse yet may block legitimate users or fail against traffic exceeding design capacity.
- Backups support recovery yet may share a failure domain or remain restore-untested.
- A WAF detects certain attacks yet cannot reliably catch all business logic flaws.
- Quarterly access reviews may miss privilege changes occurring between cycles.

These limitations form part of **residual risk** and must be openly stated in assurance conclusions.

## 3. Residual risk always ties to a concrete scenario

Avoid writing "the system has level 3 remaining risk" without a scenario. To assess properly, define:

1. **Assets and objectives:** services, data, business operations, or people needing protection.
2. **Adverse event:** actor or cause, weakness, preconditions, and path to consequences.
3. **Scope and timeframe:** version, environment, user groups, tenants, regions, and assessment period.
4. **Impact:** effects on confidentiality, integrity, availability, and related business impacts if it occurs.
5. **Likelihood:** probability/frequency over the defined period, plus uncertainty.
6. **Active controls:** how controls prevent, detect, contain, or recover; ownership and coverage.
7. **Evidence:** tests, reviews, configurations, logs, audits, or drills proving each control's efficacy and limits.

**Example scenario:** "In the running release of a multi-tenant invoicing service, an authenticated user can request an invoice ID belonging to another tenant; if the API skips object-level authorization, another tenant's business data can be read."

With this scenario, residual risk cannot be assessed simply by knowing "JWT works." You must prove every relevant access path enforces **object- and tenant-level authorization**, not merely initial identity authentication.

~~~mermaid
flowchart LR
    A["Asset + risk scenario"] --> B["Assumed inherent risk"]
    B --> C["Existing controls and applied scope"]
    C --> D["Design + operational evidence"]
    D --> E["Current residual risk"]
    E --> F{"Meets acceptance criteria?"}
    F -- "Not yet" --> G["Additional treatment + re-verification"]
    F -- "Potentially" --> H["Decision by authorized risk owner"]
    G --> E
    H --> I["Monitoring and reassessment"]
    I --> C
~~~

The diagram illustrates the decision loop; **meeting a threshold** does not auto-generate approval, and **missing a threshold** does not permit waiving mandatory obligations.

## 4. Which part of risk do controls actually reduce?

Risk may be expressed qualitatively as **likelihood × impact**, or quantitatively using models with suitable data. Before lowering a rating, explain the control's **mechanism of action**.

### 4.1. Controls that reduce likelihood

Strong authentication, access checks, patching, network segmentation, and input validation make attack scenarios harder to occur or succeed. Effectiveness depends on **coverage, configuration, and bypass resistance**.

**Example:** properly enabling MFA on interactive admin accounts lowers account takeover likelihood via stolen passwords. If an attacker **still compromises** an account permitted to wipe all data, the consequences of that event may remain unreduced. Never automatically cut impact just because MFA was enabled.

### 4.2. Controls that reduce impact

Tenant data partitioning, object-scoped permissions, export rate caps, isolated backups, and rehearsed recovery limit **affected record counts**, **outage duration**, or **data-loss severity** when an event occurs.

**Example:** backups tested against appropriate RPO/RTO reduce outage and data-loss harm in the described ransomware scenario. However, they do not reduce data-exfiltration risk prior to encryption, nor guarantee recovery across every disaster.

### 4.3. Controls focused primarily on detection or response

SIEM, alerting, on-call rotation, playbooks, and isolation mechanisms speed up detection and shorten impact duration. **An unhandled alert** hardly counts as evidence of impact-reducing control. Assessment must cover detection, routing to the right responder, response execution, and outcome.

| Illustrative control | Risk component affected | Useful minimum evidence | Limitations to watch |
| --- | --- | --- | --- |
| Admin MFA | Reduces likelihood of certain account-takeover scenarios. | In-scope account list, target-environment policy, login/exception path tests. | Session hijacking, machine accounts, and bypass paths may need separate controls. |
| Object-level authorization | Reduces unauthorized access likelihood; may limit data scope during other failures. | Role and tenant tests on live endpoints/version; inventory cross-check. | Export endpoints and batch flows may remain uncovered. |
| Network segmentation | Can reduce lateral movement and blast radius. | Connectivity rules, segmentation tests, and dependency paths. | Shared credentials or control planes can cross boundaries. |
| Rate limits and quotas | Reduces resource exhaustion risk; caps single-source impact. | Stress tests, real parameters, false-block rates, and monitoring. | Distributed DDoS, high baseline load, or deeper dependency overload. |
| Fault-isolated backups | Can reduce data-loss/outage impact post-incident. | Restore drills, measured RTO/RPO, integrity checks, restore permissions. | Backups may capture logic corruption, miss recent data, or get deleted together. |
| Logs, alerts, and on-call | Enables early detection and helps shorten impact duration. | Alert tests, incident timelines, response drill results. | High alert noise without responders yields low practical efficacy. |

**Rule of thumb:** distinguish a control being **designed**, **implemented**, **operating**, and **evidenced as effective**. These four states are not equivalent.

## 5. Evidence-based process to assess current residual risk

A workflow applicable to each row in the risk register:

### Step 1 — Define scenario and evaluation criteria

State the event, CIA/business consequences, scope, period, and conditions. Select the organization-approved method—e.g., 1–5 likelihood/impact scales with per-tier criteria.

Without shared criteria, two teams can rate the exact same situation "High" and "Low" with no way to reconcile.

### Step 2 — Estimate inherent risk with explicit assumptions

Determine consequences if the event occurs and its likelihood **in a model excluding selected controls**. Inherent risk clarifies initial protection needs and exposure, yet it is an **analytical assumption**, not a directly observable empirical state.

You do not need to strip controls off a live system to measure inherent risk. Use threat models, BIA, incident history, architecture diagrams, and experts under explicitly stated assumptions.

### Step 3 — List and inspect existing controls

For each control, record:

- **Control ID, owner, operator, scope**, and target scenario addressed.
- **Design effectiveness:** if operated as designed, does it actually address the cause/consequence?
- **Operating effectiveness:** did it operate properly on the assessed version/environment and timeframe?
- **Open findings, exceptions, tool failures, and actual coverage**.
- **Valid evidence** and unverified assumptions.

A control marked "purchased," "being configured," or "planned" must never count as operating effectively.

### Step 4 — Estimate remaining likelihood and impact

Using real mechanisms and evidence, examine how plausible the scenario remains and how tightly consequences are bounded if it occurs. Document the **rationale for every rating** that changed or stayed the same.

Where evidence lacks, supply a range, provisional conclusion, or conservative rating per policy. **Never treat absence of observed incidents as proof of zero risk.**

### Step 5 — Compare against criteria and decide treatment

Compare residual risk against risk appetite, tolerance, and applicable obligations. If exceeding thresholds, define extra treatments, owners, due dates, and verification methods. If within thresholds, authorized decision-makers can accept or continue monitoring per policy.

### Step 6 — Record conclusions and reassessment schedule

Records must specify **which timestamp, version, evidence, unverified gaps, decision authority, and reassessment triggers** apply. Major shifts in assets, vulnerabilities, data, controls, or actual incidents can invalidate prior conclusions.

## 6. Qualitative scoring example before and after controls

Suppose the organization uses defined **Likelihood (L) 1–5** and **Impact (I) 1–5** scales alongside an approved risk rating matrix. The example below **illustrates recording rationale only**; final risk labels must follow the organization's exact matrix.

| State | Likelihood | Impact | Rationale | Illustrative rating |
| --- | :---: | :---: | --- | --- |
| **Inherent** | 4 | 5 | Without object-level authorization, users can read other tenants' data; severe broad sensitive exposure. | Very High |
| **Current residual** | 2 | 5 | Centralized authorization implemented and multi-role tested on main API; export path untested, so likelihood drops yet broad exposure harm is not proven lower. | High |
| **Target residual** | 1 (target) | 4 (conditional target) | Plans to inspect all export routes, cap bulk exports, and prove data scope is bounded; not yet counted as achieved. | Target Medium |

L/I scores and labels in the table are **hypothetical teaching values**, not measurements from a real system. Never convert "4 × 5 = 20" into 20% probability or 20 currency units of loss. Ordinal scores carry meaning only **within the approved scoring method and thresholds**; multiplying two ordinal labels does not turn them into quantitative metrics.

### When Impact should not be lowered

Adding **MFA** for admins while a signed-in admin can still delete all data lowers account-takeover likelihood; consequences *if takeover still happens* may remain level 5. Lower Impact only when new controls **are proven to bound consequences**, e.g., separating delete privileges, requiring independent approval, and proving recoverability in that scenario.

### Why not mechanically "subtract points"?

Having 5 controls does not justify subtracting 5 risk points: multiple controls can **share one underlying dependency**, leave coverage gaps, or fail simultaneously. An API gateway and WAF sitting in front of an app may both be bypassed via a direct endpoint; two "PASS" reports may test the same path while missing another.

## 7. A quantitative approach to residual risk when data suffices

For a well-defined scenario, an organization can model **expected loss** from probability/frequency and conditional impact. In an ultra-simple model with **at most one event per year**:

\[
\mathbb{E}[L_{\mathrm{year}}]
=P(\text{event in year})\times\mathbb{E}[\text{loss}\mid\text{event}]
\]

Illustrative example, assuming:

| Component | Before controls | After evidenced controls |
| --- | ---: | ---: |
| Annual event probability (assumed) | 20% | 5% |
| Average loss *if* event occurs (assumed) | 400 million VND | 150 million VND |
| Simple expected annual loss | 80 million VND/year | 7.5 million VND/year |

Under those assumptions, the model indicates an expected reduction of **72.5 million VND/year**. However:

- Probabilities and losses in the example are **fabricated for illustration**, not survey data or guarantees.
- If events can occur **multiple times/year**, modeling requires appropriate event-frequency and loss-severity distributions.
- Rare catastrophic incidents may be poorly reflected by **expected mean loss**.
- Correlated estimates, data-collection biases, and control assumptions must be scrutinized.
- Risk appetite may forbid certain consequences **even when expected loss is low**.

Present **estimated ranges or scenarios**, units, horizon, assumptions, and confidence whenever data is weak. A figure like "7.5 million" computed accurately from guessed inputs never becomes strong evidence of residual risk.

## 8. Evaluating evidence quality to confirm residual risk

Security assurance distinguishes claims, arguments, and evidence:

**Claim:** "For release 2.8 of the Invoice API and evaluated endpoints, cross-tenant invoice disclosure risk remains at level X per organizational criteria."

**Argument:** "Object-level authorization is enforced at the service layer; permissions bind to the principal's tenant from a trusted source; relevant access paths were tested; unresolved findings and limitations are listed."

**Evidence:** API inventory, authorization policies, cross-tenant test results, code reviews, deployment configuration, logs, exception records, and finding retests.

### What makes evidence valid?

| Attribute | Question to ask | Example of insufficient evidence |
| --- | --- | --- |
| **Relevance** | Does the test actually verify the claim/risk condition? | Using a parser unit test to prove authorization. |
| **Coverage** | How many endpoints, accounts, tenants, regions, and data paths were checked? | Testing read APIs while skipping export/batch paths. |
| **Provenance** | Who created it, what tool ran it, where is the raw output? | A "green" screenshot with no underlying test report. |
| **Currency** | Which version, configuration, and timestamp does the evidence match? | Stale tests from before switching IAM libraries. |
| **Reproducibility** | Are inputs, steps, and pass criteria documented? | Subjective statement "tested and looks fine." |
| **Independence** | Is reviewer competence and independence proportionate to risk? | Bug fixer self-approving a high-risk closure without review. |
| **Integrity** | Are artifacts stored securely, protected from tampering, with secrets handled safely? | Log file overwritten, missing timestamps, or leaking sensitive data. |
| **Limitations** | Are untested items, assumptions, and exceptions documented? | Dashboard shows PASS without noting uncovered flows. |

**Design assessment** answers whether a control can address the risk if operated as intended; **operating assessment** answers whether it actually operated over the timeframe and scope needing proof. Both may be required for a credible residual risk conclusion.

### Categorizing evidence gaps

- **Control not yet implemented:** cannot count as active.
- **Implemented but untested:** effectiveness remains uncertain; record an evidence gap.
- **Partially tested:** infer only within tested scope; never generalize broadly.
- **Failing tests or open findings:** feed adverse results into assessment with owners and due dates.
- **Stale evidence after major change:** reassess validity; re-verify if invalidated.

Security results must never be beautified by **omitting adverse evidence** from assessment records.

## 9. Practice scenario: multi-tenant authorization

A SaaS service manages invoices for hundreds of businesses. The API has view, edit, and export report flows. The threat is a tenant A user reading tenant B's invoices due to missing object authorization checks.

### Step 1 — Define pre-treatment risk

**Asset:** invoices containing commercial transactions and contact details.

**Event:** an authenticated user submits an invoice ID outside their tenant and receives another business's data.

**Initial assumption:** lacking reliable object-level authorization in the service, harm can span many objects. Score inherent risk per organizational criteria with explicitly noted boundaries and uncertainty.

### Step 2 — Verify existing controls

The team implemented:

1. User authentication via the identity system.
2. Tenant- and object-level authorization at the business-logic layer.
3. Integration tests for authorized and cross-tenant reads/edits.
4. Logging and anomaly detection for unusual access patterns; rate limiting per policy.

**Evidence:** code review, commit-linked integration test results, production configuration, and API inventory cross-check. However, a newly added report export API has not been tested with cross-tenant data. Thus, current posture has a **coverage gap**; the team cannot claim risk across *all* invoice read paths dropped equally.

### Step 3 — Assess current residual risk

Using Section 6's example scale, the combined scenario may have **lower likelihood than inherent** thanks to verified controls on main APIs. Impact remains **High** if a broad read path is exploited. If the untested export route has wide exposure, residual risk may still breach organizational thresholds.

Never assume the export API enforces proper authorization just because the view API passed tests. Equally, never conclude a real data breach occurred solely because a test gap exists; assessing potential risk and investigating actual incidents are distinct tasks.

### Step 4 — Propose and verify further treatment

Engineering routes the export flow through the same trusted authorization check; adds negative tests across roles and tenants, tests bulk downloads, enforces record limits, and updates the inventory. Assurance inspects test reports alongside deployment configuration. When flaws are fixed, **retest** and archive results.

Once evidenced, the risk assessor can **re-evaluate likelihood**, lowering impact only if proven that data scope or consequences are bounded. The risk owner reviews residual risk against new results. A merged PR or a ticket moved to "Done" does not automatically alter verified residual risk.

### Step 5 — Record limitations and reassessment triggers

Example limits: internal batch jobs are evaluated under a separate scenario; new APIs must enter inventory and regression tests; changing tenancy models or identity mechanisms triggers reassessment.

## 10. Second scenario: ransomware and data recovery

Suppose an organization stores vital business records on servers and object storage. The scenario involves malware gaining admin privileges, encrypting active data, and deleting reachable backups.

| Component | Before improvements | After verified controls |
| --- | --- | --- |
| **Intrusion/lateral spread likelihood** | Broad admin rights, flat network. | Least privilege, appropriate MFA, segmentation, lateral-path checks. |
| **Backup destruction exposure** | Copies share credentials with primary systems. | Copies isolated by fault domain, restricted delete permissions, immutability where appropriate. |
| **Outage duration** | No runbooks or drills. | Runbooks and end-to-end recovery drills with measured RTO. |
| **Data loss extent** | Actual recovery point unknown. | Restore drills proving RPO in tested scenarios. |
| **Evidence** | Only a "backup enabled" config screenshot. | Backup logs, restore tests, data reconciliation, execution timings, remaining findings. |

When controls work, **likelihood of certain attack paths drops**, and **impact of data loss/outage drops**. Yet **data exfiltration prior to encryption** may still retain High impact. Hence split or update **multiple scenarios** rather than letting one residual score mask distinct consequences.

**RTO (Recovery Time Objective)** is the target time to restore processes in a defined scenario; **RPO (Recovery Point Objective)** is acceptable data loss / recovery point rollback. Successful backup jobs do not prove these targets are met; evidence from tested restores and post-restore data validation is required.

## 11. Deciding treatment or acceptance of residual risk

After reaching conclusions, the risk owner or delegated authority selects actions per policy. Common options:

| Option | When to apply? | Assurance notes |
| --- | --- | --- |
| **Mitigate** | Add/fix controls to lower likelihood or impact. | Requires deployment evidence and retest before confirming lower residual risk. |
| **Avoid** | Halt or alter an activity creating unacceptable risk. | Verify the risky path is genuinely eliminated within defined scope. |
| **Share/transfer partially** | Use contracts, insurance, or shared obligations per policy. | Does not automatically remove accountability, non-financial harm, or technical risk. |
| **Accept** | Residual risk falls within criteria and authorized approval, or under an approved policy exception. | Document rationale, scope, risk level, monitoring conditions, and reassessment date. |

**Not every risk can be accepted on paper.** Legal mandates, contracts, human-safety requirements, or compulsory policies may forbid exceptions. Acceptance workflows must verify applicable constraints and approver authority.

### A responsible risk acceptance record

At minimum include:

- **Risk ID, scenario, asset, scope, version, and timestamp** of assessment.
- **Current residual risk** and relevant criteria/limits; why it cannot be fully eliminated yet.
- **Active controls**, evidence, findings, and unverified limitations.
- **Decision rationale** and alternatives considered, including stakeholder impact.
- **Interim mitigations**, assignees, follow-up actions, and deadlines where relevant.
- **Authorized approver**, decision date, validity period, reassessment conditions.
- **Reassessment triggers:** new exploits, incidents, fresh data, system changes, or failing controls.

Never treat a casual "okay to ship" email or overdue ticket as residual-risk acceptance approval unless that artifact genuinely meets organizationally defined governance rules and authority.

### Distinguishing Risk owner and Control owner

The **Control owner** ensures a safeguard is designed, operated, evidenced, and remediated properly in scope. The **Risk owner** owns risk management and decisions within authority, including whether to accept residual risk or require more treatment. The **Risk assessor/security assurance** supplies assessments and evidence checks; they do not automatically hold risk-acceptance authority.

## 12. Recording residual risk in the risk register

A risk register must enable tracing conclusions back to verified conditions rather than just a "Risk = Medium" cell. Example YAML **illustrating record structure**:

~~~yaml
risk_id: RISK-INVOICE-TENANT-014
title: "Cross-tenant invoice disclosure"
assessment_date: "2026-11-28"
scope:
  service: "invoice-api"
  release: "2.8"
  paths:
    - "GET /invoices/{id}"
    - "PATCH /invoices/{id}"
    - "POST /invoices/export"
scenario: "Authenticated principal reads another tenant's invoice"
assessment_method: "Approved 1-5 likelihood-impact rubric"
inherent_risk:
  likelihood: 4
  impact: 5
  rating: "Very High (illustrative)"
current_residual_risk:
  likelihood: 2
  impact: 5
  rating: "High (illustrative)"
  rationale: "Core API controls tested; export path has coverage gap"
control_assessment:
  - id: "AUTHZ-INVOICE-01"
    owner_role: "Invoice Service Owner"
    operating_evidence: "authz-tests/invoice-api-2.8"
    coverage: "Core read and update paths"
    limitation: "Export path pending negative tests"
evidence_gaps:
  - "Object-level authorization for export not independently verified"
planned_treatments:
  - action: "Enforce export authorization and regression tests"
    treatment_owner_role: "Invoice Engineering Lead"
    due: "To be agreed"
target_residual_risk:
  rating: "Pending test and reassessment"
decision:
  status: "Pending authorized risk owner decision"
  risk_owner_role: "Customer Data Risk Owner"
reassessment_triggers:
  - "Export authorization fix released and retested"
  - "New tenant data access path"
  - "New evidence or security incident"
~~~

IDs, paths, versions, dates, and numbers in the example are **hypothetical for learning**, not a real audit report. In deployment, substitute real artifacts, named role holders, and exact assessment dates. If records contain vulnerability details, protect access appropriately.

### Visible traceability path

~~~mermaid
flowchart TD
    A["Risk scenario + Risk owner"] --> B["Impact / Likelihood per criteria"]
    B --> C["Security requirements and Controls"]
    C --> D["Control owner + Operator"]
    D --> E["Test / Audit / Evidence + limits"]
    E --> F["Reasoned current residual risk"]
    F --> G["Decision: mitigate / avoid / share / accept"]
    G --> H["Findings, actions, retest, monitoring"]
    H --> F
~~~

This is the core link making **SECURITY_SECURITY_ASSURANCE** accountable across development, operations, and auditing.

## 13. Continuous assurance: when to reassess residual risk?

Residual risk is a **point-in-time, bounded-scope judgment**. After changes, stale figures may no longer reflect the system.

| Change or signal | Why review again? | Evidence/action |
| --- | --- | --- |
| **New endpoint or data-sharing flow** | May introduce bypass paths, new assets, or wider blast radius. | Update inventory, threat model, and integration/security tests. |
| **New sensitive data type or tenant** | Potential impact and obligations may shift. | Data classification, scope analysis, new Impact assessment. |
| **IAM/library release or config change** | Past control effectiveness may change. | Change review, regression tests, production verification. |
| **New vulnerability/exploit discovered** | Likelihood and attack assumptions may shift. | Relevant threat intelligence, exposure and control checks. |
| **Real incident or failed drill** | Shows prior controls/assumptions were wrong or insufficient. | Incident timeline, root-cause analysis, retest, and re-rating. |
| **Vendor, architecture, or region change** | Introduces new single points of failure, duties, and dependencies. | Updated diagrams, shared-responsibility review, failover tests. |
| **Expired exception or overdue finding** | Exposure rises or interim measures lose validity. | Escalation, new risk decision, remediation demand. |
| **Expired or compromised evidence** | No solid basis left for prior residual risk rating. | Recollect evidence, adjust assessment status. |

### Integrating into development and operations

At design time, identify risk scenarios and treatment goals. During development, tie security requirements to controls and regression tests. Pre-release, assess risk-impacting changes and record decisions. In production, use telemetry, alerts, config checks, and incidents to verify controls stay effective. Post-audit or post-finding, update the risk register alongside retests and risk decisions.

Not every commit demands re-evaluating the entire risk catalog. What matters is having a **mechanism to scope affected areas**, owners, and re-verify changed claims.

### Tracking risk levels instead of merely counting controls

Useful metrics include:

- Share of critical risk scenarios with **an owner, current evaluation, and valid evidence**.
- Count of above-threshold residual risks, their severity, and backlog age.
- Share of **planned treatments** verified with updated residual risk post-retest.
- Count of expired **risk acceptances**, unapproved exceptions, or missing monitoring conditions.
- Count of controls with failing operational evidence, coverage gaps, or configuration drift.
- Count of high-impact changes lacking updated risk assessments.

Avoid optimizing "100% risks accepted" or "100% controls green" as ends in themselves. The goal is **identifying and treating risk grounded in real evidence**.

## 14. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "We have controls, so residual risk is 0." | Controls reduce specific risk paths only within evidenced scope and conditions. |
| "Residual risk means accepted risk." | You must **assess first**, then authorized parties decide whether to accept or treat. |
| "Buying a scanner/backup/WAF lowers risk scores." | Effectiveness counts only once deployed, operating, and appropriately evidenced. |
| "An implementation plan lowers current residual risk." | Plans support **target residual risk** only; not the current state. |
| "MFA is enabled, so both likelihood and impact drop." | MFA mainly affects certain likelihood scenarios; impact needs separate justification. |
| "More controls always mean safer." | Controls can overlap, share single points of failure, or miss scope. |
| "No incidents in logs means no remaining risk." | Logs have observability, retention, and detection limits. |
| "CVSS or scanner scores equal enterprise residual risk." | Must combine real exposure, assets, impact, controls, and business criteria. |
| "Anyone can approve Medium risks." | Approval authority follows organizational governance, obligations, and risk appetite. |
| "Closing a bug ticket means risk dropped." | Must verify the fix, retest, and update grounded assessment. |
| "A risk register only needs one number." | Must include scenario, timestamp, evidence, assumptions, owner, and decision. |
| "Once accepted, never reassess." | Acceptance has scope, conditions, expiry, and review triggers per policy. |

## 15. Residual risk checklist for a change

When a team proposes releasing a security-relevant change, check sequentially:

1. **Risk scenario:** are the adverse event, assets, and version/environment scope clearly stated?
2. **Impact/Likelihood:** which method and criteria apply; are assumptions and uncertainty recorded?
3. **Controls:** which scenario does each safeguard address, who owns it, and how wide is its scope?
4. **Evidence:** were controls tested on the target release and business paths needing proof?
5. **Findings:** are there failing tests, exceptions, uncovered APIs, or expired evidence?
6. **Current residual risk:** how does the current level derive from evidence, distinct from post-plan target?
7. **Decision:** is risk within criteria or requiring more treatment; who holds approval authority?
8. **Tracking:** who owns remediation, due dates, and retest results; which conditions force reassessment?

This checklist helps release reviews or audits move from **claim → evidence → judgment → decision**, rather than stopping at a list of existing controls.

## 16. Exercises and guided solutions

### Exercise A — MFA enabled yet fallback path untested

Cloud administration uses SSO with MFA. An emergency admin account signs in via a separate mechanism with no test evidence. The team asks to lower residual risk for all admin-takeover scenarios to "Low."

**Hint:** Insufficient basis for full scope. Inspect emergency account privileges and protections, verify monitoring and post-use audit policies, and evaluate bypassed login paths. You can conclude separately for SSO if evidenced, while assessing the emergency account scenario independently.

### Exercise B — Backups ran yet restore failed

Data-loss risk is Inherent High. Operations reports daily automated backups succeed and proposes Current Residual Low. During a drill, data cannot restore because decryption keys are missing.

**Hint:** Backup job logs are insufficient; the failed drill is evidence **against** recoverability claims. Re-evaluate remaining impact under current restore capability, log a finding, fix key management/recovery, and re-run the drill before lowering ratings.

### Exercise C — Time-bound fix plan

An export endpoint permits over-privileged access in production. Engineering will ship a fix in 10 days. The product owner wants to mark "residual risk Medium" immediately because a plan exists.

**Hint:** A plan does not reduce **current residual risk**; evaluate current exposure, consider interim mitigations (disable endpoint, restrict access), record assignee and due date. Update ratings only after deployment and verification. Operating above risk criteria requires authorized decisions and checking mandatory obligations.

### Exercise D — Numerical risk scoring

A team assumes 10% annual incident probability and 200 million VND average conditional loss. After improvements, they estimate 5% probability and 120 million VND loss. Compare expected loss in an at-most-one-event-per-year model.

**Hint:** Before: 0.10 × 200M = **20 million VND/year**. After: 0.05 × 120M = **6 million VND/year**. Expected difference is **14 million VND/year** under **stated assumptions**. Real decisions require data sources on probability/consequence, tail-loss assessment, and risk appetite rules; the output does not mean a real incident costs only 6 million.

### Exercise E — Accepted risk when system changes

An exception was approved for internal data in a staging environment. Six months later, staging holds copies of production customer data, yet the old acceptance decision remains in use.

**Hint:** **Scope and impact changed.** Old acceptance does not carry over automatically; update data classification, threat scenarios, controls, and current residual risk, then escalate to authorized leadership before relying on the exception.

## Conclusion

**Residual risk** is the risk remaining **after accounting for evidenced effectiveness of active safeguards within the assessment scope**. Proper assessment requires describing scenarios, separating likelihood and impact, checking control design and operation, disclosing missing or conflicting evidence, comparing against acceptance criteria, and recording decisions by authorized owners. Within **SECURITY_SECURITY_ASSURANCE**, residual risk is an output that must be **proven, monitored, and updated** across builds, tests, audits, remediations, and operational changes. A patch or certificate does not erase risk by itself; only reasoning backed by valid evidence justifies confidence in published risk levels.
