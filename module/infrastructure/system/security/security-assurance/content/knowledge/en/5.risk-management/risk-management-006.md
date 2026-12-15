# Impact in Security Risk Management

## 1. What Question Does Impact Answer?

Suppose an e-commerce service has three findings:

- An administrative endpoint has an authorization flaw that could allow reading profiles of customers from another tenant.
- An order-creation service could go down during peak hours due to database connection pool exhaustion.
- A secondary interface renders an icon incorrectly when users are not logged in.

All three are issues worth examining, yet their consequences if they actually occur differ drastically. Remediation cannot be sensibly prioritized based solely on defect count, scanner severity labels, or the reporter's intuition.

**Impact** is the magnitude of consequences to the organization and stakeholders **if a risk scenario actually occurs**. In security risk management, impact helps answer:

> If the adverse event unfolds within the defined scope, which assets, operations, people, and obligations are affected; how severe are the consequences, how long do they last, and what evidence supports that assessment?

In the **Risk Management** chapter of the **SECURITY_SECURITY_ASSURANCE** module, impact assessment bridges **security objectives** and **prioritization decisions for security controls, testing, audits, and finding remediation**. The module emphasizes evidence-based evaluation that a system meets security requirements; therefore, concluding "high impact" or "low impact" requires **scenarios, assumptions, criteria, and evidence**, not just a standalone number.

**Distinguish upfront:**

- **Impact:** how severe the consequences are *if the event occurs*.
- **Likelihood:** the plausibility or frequency of the event occurring within the evaluated timeframe and conditions.
- **Risk:** the combination of consequences and uncertainty regarding event occurrence, per the organization's risk management methodology.

An event can be **very rare yet carry massive impact**, or occur frequently with minor impact. Never call impact "probability of occurrence," and never conclude risk by looking at impact alone.

## 2. Start from an Incident Scenario, Not a Vulnerability Name

Labels like "SQL injection," "DDoS," "lost backup," or "unauthorized access" are insufficient to assess impact. You must describe the causal and consequential chain in specific context.

A useful scenario should state:

1. **Affected asset or process:** which data, function, service, people, or supply chain?
2. **Harm source and event:** which attacker, operator mistake, infrastructure failure, software change, or disaster?
3. **Exploit/failure conditions:** required privileges, access surface, dependencies, existing controls, and impact scope.
4. **Direct result:** how is data exposed/altered/lost, how does a function stop, or how do transactions fail to complete?
5. **Business consequences:** financial loss, service disruption, customer impact, legal obligations, reputation, and safety.
6. **Timeline and recovery conditions:** how long does it take to detect, contain, recover, and address aftermath?

Example:

**Vague scenario:** "There is an IDOR bug in the Invoice API, severe impact."

**Verifiable scenario:** "In the evaluated deployment, a tenant A user can alter the invoice ID in an API request to read tenant B's invoice if object-level authorization is missing. Reachable API scope, number of records at risk, sensitivity of invoice data, and detection/containment capability must be verified before concluding consequences."

The second phrasing avoids **assuming** all data was exposed while pinpointing missing information. Impact can be estimated per conditional scenario and updated as evidence changes.

### Cause – Event – Consequence Chain

~~~mermaid
flowchart LR
    A["Context and assets to protect"] --> B["Risk event"]
    C["Weaknesses / conditions"] --> B
    B --> D["Direct effect on C / I / A"]
    D --> E["Disruption and business loss"]
    E --> F["Consequences for customers / obligations / reputation"]
    G["Security controls"] -. "Prevent, limit, detect, recover" .-> B
    G -.-> D
    G -.-> E
~~~

**Note:** impacts may span multiple tiers, but avoid **double-counting the same loss** across tiers when quantifying monetarily.

## 3. Impact Dimensions to Evaluate

Not every consequence converts into money. An organization should predefine **impact dimensions** suited to its business, obligations, and risk tolerance.

| Impact Dimension | Assessment Questions | Example |
| --- | --- | --- |
| **Data confidentiality** | Which data could be disclosed? How many records, subjects, and partners are affected? | Exposure of customer profiles or trade secrets. |
| **Data/process integrity** | Can information or business outcomes be modified without authorization? Can accurate data be detected and restored? | Altering payment amounts, changing beneficiary accounts. |
| **Availability and continuity** | Which services are disrupted, for how long, and for how many users? | Inability to accept orders or log into the system. |
| **Financial** | Direct losses, impacted revenue/profit, recovery costs, contractual penalties? | Incident response costs, lost orders, claim processing costs. |
| **Customers and partners** | Who is affected; what service, privacy, assets, or opportunities do they lose? | Customers defrauded using leaked data. |
| **Legal, contractual, and compliance** | Are there reporting/remediation duties or penalty risks under applicable rules? | Mandatory investigation and incident notification per applicable obligations. |
| **Reputation and trust** | To what extent are relationships with customers, investors, and partners harmed? | Partners halting integrations; customers terminating contracts. |
| **Safety, health, environment** | Could the digital system cause physical harm to people or the environment? | Compromised integrity of device control data. |
| **Long-term strategy and operations** | Does the incident delay launches, erode competitiveness, or disrupt vital workflows? | Halting product release or losing critical research data. |

Not every scenario involves all dimensions above. Mark **not applicable**, **undetermined**, or **low evidence** where appropriate rather than inventing unsubstantiated consequences.

### 3.1. Direct and Indirect Impacts

**Direct** impacts occur immediately when the event strikes the system: API downtime, altered records, exfiltrated data. **Indirect** impacts arise from response and fallout: investigation costs, recovery, contractual compensation, customer churn, or project delays.

This distinction helps when collecting evidence and defining loss timelines. For example, a 90-minute API outage is a direct unfolding event; abandoned transactions and subsequent support effort are potential ensuing consequences. Organizations must specify which losses **actually occurred**, which are **estimated if the scenario happens**, and which **depend on additional assumptions**.

### 3.2. Immediate and Prolonged Impacts

Restoring service does not necessarily end consequences. Exposed data can be copied and misused long-term; corrupted transactions require reconciliation; missing audit trails can prolong investigations. Impact definitions need an appropriate **time horizon**—such as same-day disruption, quarterly handling costs, and long-term customer relationship impact.

Do not apply the same timeframe by default to every scenario. Document the evaluation window and rationale for choosing it.

## 4. How Organizations Choose an Impact Scale

Qualitative assessments commonly use 3, 4, or 5 levels. Most importantly, **thresholds must be pre-defined and consistent across the organization**, approved by appropriate authority, and aligned with business context.

Example of an **illustrative** 5-level scale:

| Level | Label | Consequence Guidance | Signals to Consider |
| :---: | --- | --- | --- |
| **1** | Negligible | Minor consequence, easily resolved within normal operations. | Very narrow impact, no disruption to key business processes; costs within routine operations. |
| **2** | Low | Localized degradation; adds handling effort with minimal effect on primary objectives. | Small group experiences brief disruption, simple recovery, no major downstream consequences. |
| **3** | Medium | Significant consequence to a service/unit requiring coordinated remediation. | Business disruption or data impact within bounded scope; notable cost and internal reporting. |
| **4** | High | Threatens critical business objectives or multiple stakeholders. | Vital service significantly disrupted, sensitive data exposed at large scale, high recovery cost. |
| **5** | Severe | Consequences exceed normal tolerance, potentially halting essential operations or causing severe harm. | Safety harm, multi-day loss of vital service capability, unrecoverable data loss, or severe obligations. |

The table above is a **methodological template**, not a mandatory standard. A bank, hospital, and internal experimental app will have different thresholds. Organizations may attach approved quantitative anchors to each dimension, such as:

- Financial loss value by monetary threshold and period.
- Downtime duration for each essential function.
- Number and sensitivity of affected records or individuals.
- Degree of impact on safety, obligations, or contractual commitments.
- Data recoverability and duration of residual impact.

### 4.1. Selecting an Overall Level Across Multiple Dimensions

Do not add labels 1–5 together as if they were physical units. Nor should you average them so that a severe consequence gets masked by several low-impact dimensions.

An easily justifiable rule is to **take the highest level among plausibly affected dimensions, if policy selects that rule**, and note which dimension drove the final level. However, if an organization uses another aggregation model (such as weighting), follow the approved model and explain why it fits; weights must never obscure safety consequences or non-compensable obligations.

For example, a data leak scenario has operational impact level 2, financial level 3, and data confidentiality level 4. Under the highest-dimension rule, **overall impact is 4**. This is a conditional judgment over truly relevant dimensions, not the sum 2 + 3 + 4.

### 4.2. Consistency and Calibration

To reduce variance across assessors:

1. Use **pre-approved criteria** when scoring each scenario.
2. Document reference examples for each level and process type.
3. Consult relevant functions such as business owners, finance, operations, privacy, and safety when needed.
4. Calibrate typical cases across multiple teams.
5. Record the rationale for the chosen level and evidence behind key assumptions.

Two teams scoring the same incident type very differently should explain differences in **scope, customers, duration, recoverability, or data involved**, rather than arbitrarily picking the higher rating "to be safe."

## 5. Factors That Change Impact

Even for the same vulnerability, consequences vary with context:

| Factor | Why Does It Matter? | Evidence Question |
| --- | --- | --- |
| **Data sensitivity and value** | Disclosing public info differs from exposing PII or trade secrets. | Data classification, data inventory, approved data owner. |
| **Number and scope of affected targets** | Impacting one tenant differs from cross-access across all tenants. | Access paths, authorization boundaries, record/user counts. |
| **Process criticality** | Losing payment functionality can be far worse than losing a secondary report. | Business Impact Analysis (BIA), SLA/SLO, peak traffic times. |
| **Duration and time to detect** | Longer outages escalate losses; prolonged data tampering hinders recovery. | Telemetry, logs, detection and containment times. |
| **Dependencies and propagation** | Failure in one component can affect multiple products or partners. | Architecture diagrams, dependency maps, data lineage. |
| **Recoverability** | Tested backups differ from copies never restored or lacking isolation. | Restore drills, RTO/RPO, data reconciliation results. |
| **Blast-radius controls** | Network segmentation, tenant isolation, quotas, or transaction limits reduce blast radius. | Live configs, tests, monitoring, and coverage scope. |
| **Obligations and contract terms** | Consequences vary by jurisdiction, data type, and commitments. | Legal/compliance input, applicable contract terms. |
| **Timing context** | 30 minutes of downtime off-peak differs from 30 minutes during high-volume peak sales. | Business calendar, traffic data, transaction history. |

A quality impact assessment lets readers see **why these factors lead to the conclusion**, instead of merely writing "High."

### "Blast Radius" – Propagation Scope

Blast radius is how far an incident can spread across assets, tenants, regions, or organizations. Multi-tenant designs, shared dependencies, shared credentials, or overly broad access policies expand blast radius. A tenant data-isolation control can reduce the **impact of an exploited scenario** if evidence shows scope is bounded, even if it does not necessarily eliminate the likelihood of the initial event.

## 6. Quantitative Assessment When Data Is Sufficient

For certain scenarios, organizations can estimate impact in currency, transactions, downtime hours, records, or percentage of affected customers. Quantification must state explicit **units, timeframes, and data sources**.

### 6.1. A Simple Cost Model

For a disruption incident, an illustrative breakdown:

\[
\text{Estimated loss}
= \text{Lost margin}
+ \text{Response/recovery costs}
+ \text{Other incremental costs}
\]

Here, **lost margin** is the net economic contribution genuinely lost from unrecoverable transactions—not automatically equal to total delayed revenue. If customers re-place orders the next day, do not count all revenue during the outage as a permanent loss.

**Illustrative example:** an ordering system goes down during peak hours. From historical data, the business team estimates **3,000 orders** are at risk of not completing; **1,000** of those are re-placed after recovery. Each unreturned order contributes about **50,000 VND** after defined variable costs.

\[
\text{Lost margin} = (3{,}000 - 1{,}000) \times 50{,}000
= 100{,}000{,}000\text{ VND}
\]

If incremental response/recovery costs are **20 million VND**, incremental customer support costs are **10 million VND**, and items are not double-counted, the illustrative financial impact of this scenario is roughly **130 million VND**.

That figure **excludes** hard-to-quantify impacts such as customer trust erosion, contractual obligations, or spillover to other systems. Unmeasured items must be noted separately rather than implicitly treated as zero.

### 6.2. Distinguishing Conditional Loss from Expected Loss

**Impact** in the example is **the loss if the outage scenario occurs under chosen assumptions**. If the scenario's annual probability is 10%, a simple expected-value calculation would be:

\[
130{,}000{,}000 \times 10\% = 13{,}000{,}000\text{ VND/year}
\]

However, **13 million VND/year is an expected loss in a simplified model**, not the impact of a single occurrence. The calculation makes sense only if probability, event frequency, conditional loss, and timeframe are consistently defined; dependent events and long-tail consequences can render simple models unsuitable.

Never assign an arbitrary 10% probability just to produce a "quantitative-looking" result. When data lacks, a well-reasoned qualitative scale is more reliable than false precision.

### 6.3. Range Analysis and Assumptions

A single point estimate hides uncertainty. When needed, construct **plausible low – baseline – high scenarios**:

| Scenario | Typical Assumptions | Usage |
| --- | --- | --- |
| **Low** | Scope contained early, most transactions recover. | Understand consequences when containment controls work well. |
| **Baseline** | Unfolds consistent with historical data or representative conditions. | Support decisions and option comparisons. |
| **Plausible high** | Disruption hits peak hours, shared dependencies affected, harder recovery. | Stress-test resilience and remediation priority. |

"Plausible high" does not mean imagining every worst-case disaster happening simultaneously. State **realistic grounds and conditions required for the scenario to expand**. If a range cannot be determined, record low confidence and the need to gather more evidence.

## 7. Impact Across Confidentiality, Integrity, and Availability

The same asset can carry different impact levels across each attribute of the **CIA** triad.

### 7.1. Confidentiality

Core question: *if data is read or disclosed without authorization, what are the consequences?* Consider sensitivity, linkability with other sources, number of subjects, exposure duration, and revocability. An exfiltrated file may be **impossible to fully recall**, even after access is revoked.

**Example:** An API serves invoice history for a tenant. If a bug affects only one anonymized test record, consequences differ from a bug letting users download PII for many customers. **Impact levels must reflect evidence of scope and data nature**, not just the "IDOR" label.

### 7.2. Integrity

Core question: *if data or processing is altered improperly, what happens before detection and correction?* Consider reconciliation mechanisms, change traceability, irreversible transactions, and propagation to other systems.

**Example:** altering a shipping address may cause misdelivery, whereas altering a beneficiary bank account can cause misdirected transfers with hard-to-reverse consequences. Having backups may not suffice for recovery if it is unknown when data was last valid.

### 7.3. Availability

Core question: *if a function or dataset becomes unusable, which operations stop, for how long, and how recoverable are they?* Tie impact to **BIA**, SLIs/SLOs, RTO/RPO where applicable, and especially **end-to-end business transactions**, rather than solely CPU or server health.

**Example:** losing an order-intake API for 20 minutes overnight may cause minimal loss on an hourly service; yet the same 20 minutes during a limited-stock flash sale can cause substantial impact.

### 7.4. Do Not Miss Combined Effects

A ransomware attack encrypting data can simultaneously cause **loss of availability** and **suspected loss of integrity**. An account compromise can expose data, alter records, and disrupt service at once. During assessment, separate dimensions to understand causes and treatments, then aggregate per agreed rules while avoiding double-counting.

## 8. From Inherent Impact to Residual Impact

Impact assessment can examine two states:

- **Inherent impact:** plausible consequences under the scenario before accounting for selected risk-reducing controls, per the organization's definition of *inherent*. This is a hypothetical model; clearly state which conditions are excluded.
- **Residual impact:** remaining consequences under the scenario after accounting for **implemented controls with evidence of effectiveness** within the evaluated scope.

Not every control reduces impact. Some controls mainly lower **likelihood**, such as measures preventing initial exploitation. Others reduce **consequence scope or duration**, such as tenant segmentation, privilege limits, faster detection, and recovery capabilities.

| Control | What Can It Affect? | What Must Be Verified? |
| --- | --- | --- |
| Strong authentication and blocking invalid logins | Mainly lowers account compromise likelihood in relevant scenarios. | MFA coverage, bypass paths, test results, and exception accounts. |
| Object/tenant-level privilege restriction | Can shrink affected data scope if a privilege is abused; also lowers success rate of privilege escalation. | Cross-tenant access tests, code paths, and live configurations. |
| Network segmentation and blast-radius limits | Reduces lateral movement and consequence scope in some scenarios. | Dependency maps, actual policies, segmentation tests. |
| Rapid detection and response | Can shorten incident duration and ongoing harm if response processes work well. | Drill results, defined MTTD/MTTR, real timelines. |
| Backups and rehearsed recovery | Can reduce data loss and downtime in recovery scenarios. | Restore results, RTO/RPO, post-recovery data usability. |
| Tool only alerts with nobody handling findings | Insufficient basis to assume impact dropped. | Is there an owner, on-call routing, verified actions, and remediation times? |

### Do Not Lower Scores Based Solely on Plans

Statements like "we will enable MFA," "we bought DDoS protection," or "we are adding backups" **do not prove residual impact has decreased**. Distinguish:

1. **Existing control:** deployed with valid evidence of effectiveness.
2. **Planned control:** proposed or in progress; not yet counted as effective.
3. **Assumed control:** assumed in the scenario but unverified; must be flagged and lowers conclusion confidence.

After fixing or modifying controls, re-run relevant checks and **reassess impact or likelihood according to actual mechanism of effect**—never drop both automatically.

## 9. Practical Scenario: Cross-Tenant Invoice Exposure

A SaaS platform manages invoices for multiple businesses. The invoice-read API uses an ID in the URL path. Testing discovers a processing branch that bypasses the principal's tenant check.

### Step 1 — Define Scope and Existing Evidence

The team gathers:

- Data fields in invoices: business name, invoice number, goods/services, transaction value, contact details.
- Number of tenants and invoices reachable via the flawed API branch; presence of pagination, privilege, or rate limits.
- Which endpoints share that code path; what accounts and permissions are preconditions to exploit.
- Which logs show whether unauthorized requests occurred; any exfiltration indicators.
- Contractual or data-processing obligations, seeking legal/privacy input as applicable.

Do not confuse **"readable"** with **"confirmed evidence data was read."** Potential consequences may still be severe, yet records must separate **potential impact** from **confirmed actual loss**.

### Step 2 — Document Impact Dimensions

Example of an **illustrative** 1–5 worksheet with stated assessment conditions, subject to change as evidence arrives:

| Dimension | Judgment and Rationale | Preliminary Level |
| --- | --- | :---: |
| Confidentiality | Invoices contain commercially sensitive data; cross-tenant access possible. Full scope of API branches still undetermined. | **4** |
| Integrity | Current finding is read-only; no evidence of invoice modification path. | **Inconclusive for tampering scenario** |
| Availability | Invoice-read flaw does not directly cause service outage in the evaluated scenario. | **1** |
| Financial and contractual | Could incur investigation and customer-handling costs; insufficient data for precise quantification. | **3, preliminary** |
| Reputation/customers | Business clients could lose trust if transaction details are disclosed. | **3–4, needs calibration** |

If policy takes the **highest grounded level**, preliminary impact is **4** based on confidentiality exposure. This is an **illustrative lesson value**, not a conclusion on a real system. Open tasks to verify scope, inspect sibling endpoints sharing the mechanism, and review legal/contractual effects.

### Step 3 — Link Impact to Actions

During assessment, the team deploys appropriate mitigations such as temporarily restricting risky paths, fixing authorization checks, and adding cross-tenant tests. Security assurance must determine:

1. Are there **allowed and denied** test results across all in-scope endpoints?
2. Is there evidence the fixed version is **actually deployed**?
3. Were secondary paths or data in caches/exports examined?
4. Is there evidence scope is sufficiently bounded to lower the assumed impact level?
5. Do unknowns and residual risk have an accountable owner and authorized decision-maker?

If fixing authorization stops cross-tenant access within test scope, **exploitation likelihood may decrease**; that alone is not grounds to claim **the impact if an exposure still occurred** has dropped. Reconsider impact conditionally only when evidence proves the affected data scope is bounded or real post-event harm reduction is verified.

### Step 4 — Scoped Conclusion

Example of an appropriate assurance conclusion:

> "Potential impact of the cross-tenant invoice read scenario is rated level 4 under the chosen data confidentiality rubric. Rationale rests on invoice sensitivity and confirmed reachability via the API branch in testing. Reachable record volume and indicators of actual access remain under verification; the authorization fix must be retested on the deployed version. Conclusions will update upon new evidence."

This conclusion clearly states **what is known, assumed, unknown, and next actions**.

## 10. Comparison Scenario: Order Intake Service Disruption

Suppose an order service faces a **database connection pool exhaustion** scenario. The event could cause the order-creation API to time out during peak hours.

**Evidence needed:** hourly order statistics, post-outage reorder rate, economic margin per order, SLAs, payment systems and dependencies, load test results, incident history, failover capacity, and restore drill results.

One evaluation approach:

1. **Scope:** only the order-creation API or the entire purchasing flow? Does it affect all regions?
2. **Duration:** 15-minute, 2-hour, or full-day outage? Are recovery plans verified?
3. **Users:** what percentage of transactions fail, and can customers reorder?
4. **Data consequences:** do failed orders write partial state and corrupt inventory/payment records?
5. **Financial consequences:** unrecoverable lost margin, response labor, contractual duties, and other impacts.

For instance, under the same database outage scenario, a system with a **tested fallback order-intake mode** has different consequences from one holding untested backups. To argue lower residual impact, prove the fallback mode handles essential flows and keeps data consistent per business criteria.

Never infer level 5 impact directly from high CPU, HTTP 500 counts, or expected downtime without **linking to business consequences**.

## 11. Auditable and Traceable Impact Records

Impact is a critical input for control selection and verification priorities. Good assessments should be stored alongside **risk scenarios** and related decisions. The YAML template below **illustrates only how analysis records can be structured**, not lesson metadata or a mandatory organizational schema:

~~~yaml
risk_id: RISK-INVOICE-ACCESS-014
asset: "Invoice records across customer tenants"
scenario: "Authenticated user accesses another tenant's invoice"
scope:
  service: "invoice-api"
  release: "2.8"
  endpoints: ["GET /invoices/{id}"]
impact_method: "Qualitative 1-5; approved business rubric"
impact_time_horizon: "Incident and reasonable follow-up period"
impact_dimensions:
  confidentiality:
    level: 4
    rationale: "Commercially sensitive invoice content"
  integrity:
    level: null
    rationale: "Write paths are assessed separately"
  availability:
    level: 1
    rationale: "Read-only access flaw has no identified outage effect"
overall_impact:
  level: 4
  aggregation_rule: "Highest credible applicable dimension"
assumptions:
  - "A cross-tenant read path is reachable"
  - "The exposure scope is not yet fully bounded"
uncertainties:
  - "Maximum number of affected records"
  - "Evidence of actual unauthorized access"
evidence:
  - "authz-test/invoice-api-2.8"
  - "data-catalog/invoice-fields"
assessment_owner: "Invoice risk assessment lead"
business_reviewer: "Invoice data owner"
risk_decision_owner: "Authorized business risk owner"
review_triggers:
  - "Authorization fix is deployed and retested"
  - "New evidence changes affected scope"
  - "New API or sensitive invoice fields are added"
assessment_status: "Preliminary; evidence gaps open"
~~~

In practice, include **assessment date, rubric version, approver, links to real artifacts, verification status, and change history**. A path or report name alone does not prove an artifact exists or results are valid.

### Linking Impact into Claim – Argument – Evidence

In security assurance, you can state:

- **Claim:** "The maximum grounded impact of a cross-tenant invoice read incident within the analyzed scope is level 4 per organizational data confidentiality criteria."
- **Argument:** "Invoices hold commercially sensitive data; cross-tenant reachability and endpoint scope produce corresponding consequences; unproven limits remain explicitly documented."
- **Evidence:** data catalog, tenant/record count data, access-path test results, architecture diagrams, logs, classification policy, and Data Owner consultation notes.

For a claim to be credible, assessors must verify **whether evidence supports the argument**, matches the exact version/environment, what is *assumed*, and which evidence gaps could alter the conclusion.

### Evidence Table: What Is Proven vs. Not Proven

| Evidence | What Conclusion Does It Support? | What Does It Not Prove on Its Own? |
| --- | --- | --- |
| Approved data catalog and classification | Sensitivity, data types, and protection needs within catalog scope. | That all data copies or access paths have been listed. |
| Sufficiently reliable access logs | Specific requests recorded within the retention window. | Absence of unauthorized access outside log scope or before logging started. |
| Cross-tenant integration tests | Endpoint behavior in tested version, environment, and cases. | That all other endpoints or production under different configs are secure. |
| BIA and transaction statistics | Business criticality, typical load, grounded outage consequences. | That loss will always match the estimate in every future incident. |
| Restore/failover drill results | Recoverability in tested scenario, version, and configuration. | Recoverability across every disaster type or at every point in time. |
| Legal/compliance analysis | Relevant legal obligations and risks within review scope. | That a specific fine will definitely occur in the future. |

## 12. Who Participates in Assessing and Approving Impact?

Impact spans both technical and business factors. Leaving it solely to a vulnerability scanner or a single engineer easily misjudges consequences.

| Role | Contribution to Impact |
| --- | --- |
| **Business/process owner** | Identifies critical functions, customer impact, sensitive periods, and tolerable disruption. |
| **Data owner** | Confirms data types, sensitivity, purpose, and potentially affected data volume/groups. |
| **System/service owner** | Supplies architecture, dependencies, versions, logs, isolation, and recovery capabilities. |
| **Security/control owner** | Explains scenarios, exploit conditions, controls, protection limits, and detection. |
| **Finance, legal/privacy/compliance** | Assists quantifying consequences or obligations where appropriate and authorized. |
| **Risk owner** | Accountable for managing risk and deciding treatment/acceptance within delegated authority. |
| **Security assurance/assessor** | Inspects rubric application, evidence quality, consistency, and reasoning gaps. |

**The person recording an impact assessment is not automatically authorized to accept the risk.** High-impact risks or multi-unit impacts may require escalation to designated authorities per policy. Organizations should define approval rights, consultation duties, review deadlines, and escalation paths before findings emerge.

### When Teams Disagree on Impact Level

For instance, engineering says a database outage is level 2 because it restarts in 30 minutes; business says level 4 because those 30 minutes fall inside an unmovable payment settlement cutoff. Resolution steps:

1. Align on the exact same **scenario, timeframe, and scope**.
2. Cross-check **BIA, real transactions, SLA commitments, and recoverability**.
3. Check whether server-level effects are being confused with business-process consequences.
4. Apply the **approved rubric**; document differing assumptions or analyze multiple scenarios if needed.
5. Escalate to proper authority when factors cannot be resolved with current evidence.

The goal of calibration is an **explainable, re-verifiable assessment**, not forcing teams to agree on an ungrounded number.

## 13. From Impact to Risk Treatment Decisions

Impact informs prioritization, yet **does not single-handedly decide** whether to fix immediately, accept, or transfer risk. Decisions also depend on likelihood, exposure duration, acceptable risk thresholds, mandatory obligations, control efficacy, costs, and treatment alternatives.

A decision workflow should:

1. **Define scenario and consequences** across relevant impact dimensions.
2. **Assess likelihood** per chosen methodology and state uncertainty.
3. **Synthesize risk level** using approved criteria/tolerance, avoiding direct use of scanner severity labels as impact.
4. **Select treatment**: avoid the risky activity, reduce via controls, transfer part of financial consequences if suitable, or accept residual risk within authority.
5. **Produce post-treatment evidence**: testing, observation, design review, deployment confirmation, retest, and scope updates.
6. **Reassess** impact/likelihood/residual risk when changes or new evidence arise.

In certain very high-impact situations, policy may forbid accepting risk even when likelihood is low. This depends on approved **risk appetite, obligations, and mandatory thresholds**—not matrix score multiplication.

### Distinguishing Impact, Risk Rating, and Vulnerability Severity

| Concept | Evaluates | Common Mistake |
| --- | --- | --- |
| **Impact** | Conditional consequences if an event occurs in a defined context. | Assuming all bugs of the same class share identical consequences. |
| **Likelihood** | Plausibility/frequency of the event occurring within the evaluated horizon. | Confusing severe consequences with high probability. |
| **Risk rating** | Risk level from synthesizing consequences and likelihood or uncertainty. | Multiplying 1–5 scores and reading the product as real probability or currency. |
| **Vulnerability severity (e.g., CVSS)** | Technical severity of a flaw under the corresponding scoring system. | Treating technical scores as sole evidence of business impact. |
| **Actual incident impact** | Confirmed consequences when a real incident occurs. | Treating potential impact as if real loss already happened. |

Technical scores can be an **input** to scenarios, yet final impact requires adding assets, data, customers, dependencies, and operational context.

## 14. Maintaining Continuous Impact Assessment

Impact shifts alongside data, products, usage, and environments. An assessment written at design time may no longer hold after onboarding new customers or piping data into analytics.

~~~mermaid
flowchart TD
    A["Identify assets and scenarios"] --> B["Gather consequences, evidence, assumptions"]
    B --> C["Score each impact dimension per rubric"]
    C --> D["Aggregate and review with owner"]
    D --> E["Link with likelihood and risk decision"]
    E --> F["Implement controls / remediation"]
    F --> G["Test, audit, gather evidence"]
    G --> H{"Did evidence or context change?"}
    H -- "Yes" --> B
    H -- "No" --> I["Monitor and reassess on schedule"]
    I --> H
~~~

Events that should trigger a review include:

- Adding sensitive data, changing classification, or increasing target record counts.
- Opening new APIs, tenants, deployment regions, data recipients, or partner integrations.
- Changes in RTO/RPO, critical dependencies, operating models, or transaction volumes.
- New exploits, threats, or incidents altering scenario understanding.
- Security controls disabled, modified, expanded in scope, or redeployed.
- Test, pentest, audit, BIA, or drill results invalidating assumptions.
- Changes to applicable policies, contracts, or obligations.

**Impact reviews must bind to evidence versions.** When a change invalidates old conclusions, flag the assessment as pending update and assign an owner, rather than letting dashboards keep displaying stale ratings as confirmed.

### From Finding to Evidence of Remediation

A useful assurance cycle:

**Finding → define scenario → evidence-based impact assessment → assign owner → remediate/mitigate → retest → evaluate residual risk → decision and monitoring.**

Closing a ticket because "code was merged" does not prove impact dropped. Check whether changes match the deployed version, whether uncovered paths remain, and whether remaining scenario consequences actually changed.

## 15. Mistakes to Avoid

| Misconception | Proper Handling |
| --- | --- |
| "Impact and likelihood both measure how likely an incident is." | Impact measures conditional consequences; likelihood measures plausibility or frequency. |
| "Critical CVSS means business impact is always Critical." | Analyze specific system data, processes, scope, and controls. |
| "No exploitation evidence means impact is 0." | Separate **potential** impact if the scenario occurs from **confirmed** actual loss. |
| "Use one impact level for the whole application." | Evaluate per scenario and workflow; one service carries varying consequence levels. |
| "Average all dimensions to avoid overly high scores." | Follow approved aggregation rules; never mask severe consequences. |
| "Outage impact equals all revenue flowing through the system." | Separate delayed revenue, truly lost transactions, and incremental costs; avoid double-counting. |
| "Every monetary figure is known exactly." | Use ranges, assumptions, and confidence levels when information is incomplete. |
| "Adding a control means impact drops." | Check whether the control alters likelihood, scope, or consequences; require effectiveness evidence. |
| "Backup succeeded means data loss impact is low." | Run restore tests, verify data integrity, and measure RTO/RPO for relevant scenarios. |
| "Once scored, impact lasts forever." | Reassess when data, customers, dependencies, obligations, or controls change. |
| "The bug reporter decides risk acceptance." | Decision authority lies with the risk owner/authorized governance. |

## 16. Applied Exercises

### Exercise A — Distinguishing Consequences from Probability

A rare flaw can corrupt cash balances across many customers; a frequent bug delays an internal report by 20 seconds. Which event has higher impact?

**Analysis guidance:** impact on financial data integrity and customers can vastly exceed report latency, **even though the first flaw is less likely to occur**. Define data scope, reconciliation consequences, recoverability, and the organizational rubric before assigning levels.

### Exercise B — Quantifying Disruption

A service goes down with 800 expected orders during that window. After recovery, 600 orders are re-placed by customers; each unreturned order contributes 40,000 VND. Incremental response cost is 6 million VND; assume no double-counting and exclude other consequences.

**Calculation guidance:** (800 − 600) × 40,000 + 6,000,000 = **14,000,000 VND**. This is **partial conditional financial impact**, excluding contractual, reputational, or other effects if any, and excluding outage likelihood.

### Exercise C — Should Impact Drop After Enabling MFA?

A risk states "if an admin account is compromised, an attacker can delete many customer records." IAM enables MFA on all admin accounts. Can the impact score automatically drop from 5 to 2?

**Analysis guidance:** MFA can lower account compromise likelihood appropriately, yet **if an account is still compromised**, deletion capability and consequences may remain unchanged. Lower impact only when evidence proves controls bound deletion scope/capability or reduce post-event harm (e.g., least privilege, verified recovery). Document assumptions separately and verify MFA covers all login paths.

### Exercise D — Assessing Under Uncertainty

When a cross-tenant read API flaw is discovered, logs exist for only 24 hours; prior exploitation is unknown. Engineering concludes "low impact because no access logs were found."

**Analysis guidance:** lacking logs beyond 24 hours **does not prove no access occurred**; evaluate potential impact based on reachable data sensitivity and scope, separate it from confirmed loss, record confidence/evidence limits, and recommend investigation or telemetry improvements.

## Conclusion

**Impact** is the magnitude of consequences for a security risk scenario if the event occurs, evaluated across **assets, data, processes, customers, timeframes, and real obligations**. Credible assessments need clearly scoped scenarios, calibrated criteria, per-dimension evidence, documented assumptions and uncertainties, and review by authorized stakeholders. Within **SECURITY_SECURITY_ASSURANCE**, impact does not stand alone: it drives control selection, testing, audits, remediation priorities, residual risk evaluation, and accountable decisions. Whenever systems shift or new evidence emerges, impact must be revisited so security conclusions continuously reflect current reality.
