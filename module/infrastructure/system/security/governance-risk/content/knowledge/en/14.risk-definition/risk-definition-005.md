# Risk Scenario

## 1. What Is a Risk Scenario?

In information security risk governance, a **risk scenario** describes a situation that could occur in the future, in which one or more causes lead to an event that affects the organization's objectives. A scenario indicates what could happen, to which asset or activity, along which pathway, and with what consequences.

A good scenario helps assessors move from generic statements like “the system is at risk of attack” to a situation concrete enough to analyze likelihood, impact severity, and treatment options. It also helps managers understand why a risk deserves priority and what evidence supports that decision.

For example, “customer data is at risk” is not a complete scenario. It can be expressed more specifically:

> An attacker compromises a support agent's account via a phishing email. Because the account lacks multi-factor authentication and holds broad access privileges, the attacker logs into the customer care system, downloads customer records, and exposes personal information. The incident may lead to complaints, handling costs, notification obligations, and loss of trust.

The scenario above identifies the risk source, attack path, enabling conditions, affected assets, and consequences for business objectives.

In the **SECURITY_GOVERNANCE_RISK** module, the risk scenario serves as the bridge between asset identification, risk assessment, treatment selection, and residual risk monitoring. Describing scenarios clearly helps the organization identify who is accountable, what needs to be controlled, and what evidence must be retained to justify decisions.

## 2. Components of a Risk Scenario

An information security scenario can usually be analyzed along the **cause – event – consequence** chain. Depending on the situation, each part may contain multiple elements.

| Component | Question to Answer | Examples |
|---|---|---|
| Objectives and assets | What needs to be protected? What activity must be maintained? | Customer records and customer care service |
| Source or actor | Who or what could initiate the situation? | External attacker, employee making an error, vendor suffering an outage |
| Action or cause | What does the actor do, or what condition creates the situation? | Sending phishing emails, misconfiguring access rights, damaging equipment |
| Weakness or enabling condition | Why could the action succeed or the incident arise? | Missing multi-factor authentication, overly broad permissions, delayed patching |
| Risk event | What actually happens to the asset or activity? | Unauthorized access and exfiltration of data |
| Consequence | Which objectives are affected and how? | Data exposure, breached commitments, incurred costs, and loss of trust |
| Existing controls | What measures are preventing, detecting, or mitigating the situation? | MFA, login monitoring, download limits, response procedures |

Not every scenario requires a malicious actor. Risk can stem from operational errors, hardware failures, power outages, software bugs, vendor service disruptions, or changes in the operating environment. In such cases, the “risk source” may be a technical condition or external event rather than an individual or attack group.

### 2.1. Cause, Event, and Consequence

These three concepts must be distinguished:

- **Cause** explains what creates the conditions for the situation. Example: an account uses a leaked password, lacks MFA, and access rights are not reviewed.
- **Risk event** is what occurs directly. Example: an unauthorized person logs in and views customer data.
- **Consequence** is the impact following the event. Example: personal information is disclosed, and the organization must investigate, notify, and remediate.

One cause can lead to multiple events; one event can also produce multiple consequences. If consequences differ substantially in severity or treatment, they should be recorded as separate scenarios so assessment and accountability assignment remain clear.

### 2.2. Actor, Threat, and Vulnerability

An **actor** is an entity or source capable of initiating an action, such as an attacker, employee, partner, or vendor. A **threat** is a capability or situation that could cause adverse impact, such as phishing, malware, sabotage, operational mistakes, or power disruption. A **vulnerability** is a flaw that can be exploited or worsens consequences, such as unpatched software, misconfiguration, missing verification steps in a workflow, or overly broad access privileges.

The existence of a vulnerability should not be treated as a full scenario. Saying “unpatched server” states only a condition. One must clarify who or what could exploit that vulnerability, what event could occur, and which objectives would be affected.

## 3. Sentence Structure for Describing a Scenario

The following template can be used to get started:

> Due to **[source/actor]** performing or causing **[action/cause]**, exploiting **[weakness/condition]** on **[asset/process]**, **[risk event]** may occur, leading to **[consequence]** for **[objective]** within **[context/timeframe]**.

This is a thinking framework, not a rigid mandatory sentence template. If the actor cannot be identified, known sources or conditions can be described instead. If a detail lacks evidence, explicitly mark it as an assumption or uncertainty rather than presenting it as fact.

A scenario can be represented with a diagram:

```mermaid
flowchart LR
    A[Cause or actor] --> B[Weakness or enabling condition]
    B --> C[Risk event]
    C --> D[Impact on asset or activity]
    D --> E[Consequence for objectives]
    F[Existing controls] -. prevent, detect, or reduce impact .-> B
    F -.-> C
    F -.-> D
```

Controls can act at multiple points. For example, phishing awareness training reduces the likelihood of users performing risky actions; MFA reduces the likelihood of unauthorized login; monitoring and alerting enable earlier detection; backups and recovery plans reduce downtime duration.

## 4. How to Build a Risk Scenario

Scenarios should be built around objectives, assets, and actual operating context. The workflow below can be applied to a system, a business process, or an outsourced service.

### Step 1. Define Objectives and Scope

First, determine which activity must be protected and which outcomes the organization needs to sustain. Objectives may relate to confidentiality, integrity, availability, privacy, compliance, revenue, safety, or service delivery capability.

Scope must be clear enough to show which system, unit, location, process, and timeframe the scenario covers. For instance, “online ordering service during peak season” is clearer than “IT systems”. Too broad a scope makes assessment difficult; too narrow a scope may miss critical dependency chains.

### Step 2. Select Affected Assets or Activities

Identify relevant data, applications, infrastructure, devices, personnel, vendors, or processes. Distinguish between the asset directly experiencing the event and the business activity ultimately impacted.

For example, a database server may be the asset directly accessed without authorization; customer support is the affected activity; customers and the organization are the parties bearing the consequences. Identifying these links accurately yields a more complete impact assessment.

### Step 3. Identify Risk Sources and Plausible Situations

Consider sources relevant to the context: intentional actions, human errors, technical failures, environmental events, third-party dependencies, or operational changes. There is no need to list every imaginable threat; prioritize situations with a plausible pathway to the assets and objectives under review.

Information sources may include incident history, security alerts, test results, audit findings, architecture changes, vendor disclosures, user feedback, and operations team experience. Record the source and collection timestamp so others can verify.

### Step 4. Describe Weaknesses and Occurrence Pathways

Explain the conditions allowing the situation to progress. A pathway may involve multiple steps, for example: phishing email reaches user → user enters credentials → attacker logs in → permissions allow data export → data leaves the controlled environment.

Include only steps meaningful for assessment. There is no need to write a detailed technical exploit guide. The goal is to clarify the risk mechanism so the organization knows where to prevent, detect, or reduce consequences.

### Step 5. Determine the Event and Consequences

Write the core event clearly, then analyze impacts on objectives. In information security, consider at least:

- **Confidentiality:** data viewed, copied, or disclosed without authorization.
- **Integrity:** data or configurations altered, deleted, or corrupted.
- **Availability:** systems or data unusable when needed.
- **Privacy and obligations:** personal information mishandled, or failure to meet contractual, legal, or internal policy duties.
- **Operations and finances:** processes disrupted, costs incurred, lost revenue, or recovery resources required.
- **Reputation and trust:** reduced confidence among customers, partners, or regulators.

Do not assume every scenario affects every dimension. Record only impacts with a logical connection to the event and objectives.

### Step 6. Document Existing Controls and Assumptions

List measures genuinely operating, their coverage scope, and evidence demonstrating operation. A published policy that has not been implemented cannot be counted as a fully operating control. Likewise, purchasing a tool does not prove that configuration, monitoring, and usage procedures are effective.

Explicitly record assumptions such as log retention periods, number of privileged users, vendor dependency levels, or expected recovery times. If an assumption significantly affects results, specify how to verify it and who is accountable.

### Step 7. Assess, Assign, and Monitor

After describing the scenario, assess likelihood and impact using the organization's agreed methodology. Assign a risk owner, identify control owners, and record the treatment decision. Scenarios should be reviewed whenever significant changes occur in assets, threats, weaknesses, controls, or business objectives.

## 5. Assessing Likelihood and Impact

The scenario forms the basis for risk assessment. Two factors typically examined are **likelihood** and **impact**.

Likelihood reflects the plausibility or expected frequency of the scenario within a defined timeframe and scope. Assessment may consider exposure level, actor capability and opportunity, prevalence of attack techniques, incident history, operating conditions, and control effectiveness. For non-attack risks, consider error frequency, equipment reliability, environmental conditions, and dependency levels.

Impact reflects the consequences if the scenario occurs. Consider the scale of affected data or services, outage duration, recoverability, triggered obligations, costs, customer impact, and reputation. An unlikely event may still require prioritization if consequences are very severe.

Organizations may use qualitative scales such as Low – Medium – High – Very High, or quantitative scales if data is sufficiently reliable. Define criteria for each level and align on the assessment timeframe. Avoid assigning scores purely by gut feel or creating false precision with unsupported numbers.

A likelihood-and-impact matrix can support priority grouping. However, a matrix does not replace explaining the scenario, considering mandatory obligations, or flagging cases with special consequences. Two scenarios with the same composite score may still need different treatments because asset types, obligations, and recoverability differ.

### 5.1. Risk Before Controls and Residual Risk

When assessing, specify which state is under examination:

- **Inherent risk:** risk level before accounting for the effect of relevant controls.
- **Current risk:** risk level under conditions where existing controls are deployed and operating.
- **Residual risk:** risk level remaining after treatment measures have been implemented or after the organization decides to accept that remaining risk.

Terminology and calculations may vary across methodologies. What matters is that the organization defines terms consistently and states the assessment rationale. Do not automatically deduct a fixed number of points per control; examine how much the control genuinely reduces likelihood, reduces consequences, or improves detection and recovery.

## 6. Practical Examples

### 6.1. Customer Data Exposure via Compromised Account

**Context:** The customer support department uses an application capable of looking up and exporting customer records. Some staff work remotely and regularly receive emails from customers and partners.

**Scenario:** An attacker sends an email impersonating a work notification, tricking an employee into entering credentials on a fake page. The account is compromised. Because the account lacks MFA and holds data-export rights broader than job needs, the attacker logs in from an unrecognized device and downloads customer records. Personal data may be disclosed, leading to investigation, complaint handling, remediation costs, notification duties, and loss of trust.

| Assessment Item | Illustrative Assessment |
|---|---|
| Assets and activities | Customer records, support application, and customer care workflow |
| Risk source | External attacker |
| Weaknesses | Missing MFA, overly broad export rights, insufficient login monitoring |
| Event | Employee account compromised and data downloaded without authorization |
| Consequences | Loss of data confidentiality, handling costs, notification obligations, reputational impact |
| Controls to consider | MFA, least-privilege principle, anomalous login alerts, export limits, anti-phishing training |
| Evidence to collect | MFA configuration, permissions list, login logs, export logs, test results, and training records |

The organization must verify whether MFA applies to all accounts, whether alerts are acted upon, whether export permissions are reviewed, and whether logs are retained long enough. Only with evidence of control coverage and effectiveness does the assessor have a basis to adjust the current risk rating.

### 6.2. Service Disruption Due to Data-Encrypting Malware

**Context:** The order processing system depends on application servers, databases, and an identity service. Some servers have not been patched on schedule; backups are continuously connected to the operating environment.

**Scenario:** Malware enters via an infected endpoint and spreads to servers due to inadequate network segmentation and privileged access controls. Malware encrypts data or disrupts order processing servers. Because backups are also reachable from the compromised environment and lack recent recovery test evidence, the organization may fail to restore service within target timeframes. Orders stall, revenue suffers, and staff must process manually.

This scenario focuses on **availability and recoverability**. Controls worth considering include patching, network segmentation, privileged access management, endpoint protection, isolated backups, recovery testing, and business continuity planning. Simply having backups is only part of the solution; the organization must prove backups can restore accurate data within an acceptable timeframe.

### 6.3. Vendor Error Causing Data Exposure

**Context:** The organization engages a vendor to store and process data for a business workflow. The contract specifies data protection duties, yet the organization has not received recent control reports and has not fully checked data sharing settings.

**Scenario:** Vendor staff modify storage configurations during maintenance and inadvertently enable public access. Internet scanners discover the accessible resource, allowing organizational data to be viewed or copied by unauthorized parties. The organization may have to investigate the exposure scope, require vendor remediation, notify stakeholders, and suffer reputational impact.

This scenario shows that risk can arise outside the technical boundary directly operated by the organization. Review contractual rights and responsibilities, incident notification procedures, configuration evidence, monitoring mechanisms, audit rights, and transition or termination options.

## 7. Choosing the Right Level of Detail

An overly generic scenario does not support decisions; an overly detailed scenario is hard to manage and easily turns into a lengthy technical document. The following principles can be applied:

1. **Tied to concrete objectives:** readers must understand what part of the organization could be affected.
2. **Has a plausible pathway:** explain how causes lead to the event, rather than only listing threat or weakness names.
3. **States meaningful consequences:** indicate impacts on data, services, obligations, or operations.
4. **Detailed enough to select controls:** owners can identify where to prevent, detect, respond, or recover.
5. **Do not merge fundamentally different situations:** if two situations have different pathways, impacts, owners, or treatment options, separate them.
6. **Maintainable:** written in clear language with explicit scope and assumptions for review when context changes.

For example, “data loss” can encompass accidental deletion, ransomware encryption, hardware failure, and unauthorized access. These situations have distinct causes, likelihoods, and treatments, so they typically need separate scenarios. Conversely, there is no need to create a new record for every phishing email variant if they lead to the same event, consequences, and control group; they can be grouped into one scenario with variants noted.

## 8. Incorporating Scenarios into Risk Records

A scenario record can use the following fields. Organizations may adjust field names to fit internal workflows, provided required information remains stored and retrievable.

```yaml
scenario_id: RSK-EXAMPLE-01
title: Support account compromise and customer data exposure
objective: Protect customer data and maintain support services
scope: Customer support application and employee accounts
asset_or_process:
  - Customer records
  - Customer care workflow
source: External attacker
cause: Phishing email leading to credential exposure
weaknesses:
  - Account lacks MFA
  - Data export privileges broader than job requirements
event: Account compromised and data downloaded without authorization
consequences:
  - Personal data exposure
  - Investigation and remediation costs
  - Impact on obligations and reputation
existing_controls:
  - Email filtering
  - Login logs
likelihood: Medium
impact: High
risk_owner: Customer support service owner
control_owners:
  - Identity management team
  - Application operations team
assumptions:
  - Login logs are retained and retrievable
evidence:
  - MFA configuration
  - Access review report
  - Login and data export logs
treatment_decision: Mitigation required
review_date: 2026-12-03
```

This is illustrative data to explain the structure, not an assessed or approved record. Likelihood, impact, owners, controls, and review dates must be confirmed against organizational reality.

### 8.1. Who Participates in Building and Approving?

Building scenarios requires participation from people who understand the relevant assets, operations, and controls:

- **Asset or process owners** provide information on value, usage, dependencies, and business consequences.
- **Risk owner** coordinates assessment, reviews risk levels, and proposes or approves treatments within delegated authority.
- **Information security team** helps identify threats, weaknesses, attack paths, and technical controls.
- **Control owners** confirm how controls are deployed, operational scope, and evidence of effectiveness.
- **Leadership or authorized governance bodies** decide on risks exceeding acceptance thresholds, requiring significant resources, or affecting critical objectives.

One person may carry multiple roles in small organizations, yet responsibilities must be clearly documented. Scenario authors should not treat their own assumptions as verified evidence.

### 8.2. Evidence to Retain

The risk record should allow others to understand why the scenario was cataloged and why the organization chose its rating or treatment option. Depending on the case, evidence may include:

- System diagrams, data flows, asset inventories, and vendor dependencies.
- Incident reports, alerts, vulnerability scan results, security tests, or recovery tests.
- Control configurations, permission lists, logs, monitoring reports, and periodic review records.
- Contracts, service-level agreements, legal requirements, or customer commitments.
- Rationale for likelihood and impact assessments, assumptions, and stakeholder input.
- Treatment decisions, risk acceptance approvals, approver identity, and re-evaluation dates.

For each piece of evidence, record source, timestamp, scope, and verifier. Evidence must be protected appropriately because logs, test reports, and customer records may contain sensitive information.

## 9. From Scenario to Response Options

A scenario should support treatment decisions. Depending on risk level, an organization may:

- **Mitigate:** add or improve controls to reduce likelihood or consequences. Examples: enable MFA, restrict permissions, segment networks, monitor, and test recovery.
- **Avoid:** change or stop the activity generating the risk when exposure cannot be accepted. Example: discontinuing an unsupported integration.
- **Share or transfer:** allocate part of the impact via contracts, insurance, or agreements with another party. Transferring does not completely remove the organization's accountability for its data and services.
- **Accept:** retain the risk after an authorized party understands and agrees to the risk level, rationale, and acceptance conditions.

After implementing the response, re-assess the same scenario to determine residual risk. If new measures are only planned or lack operating evidence, do not credit full risk reduction as though the measure were already working. Acceptance decisions must state the approver, expiration, conditions, monitoring measures, and re-assessment date.

## 10. Common Mistakes When Writing Scenarios

| Mistake | Why It Causes Difficulty | How to Improve |
|---|---|---|
| Naming only a weakness | Does not show the event and consequences | Describe the pathway from weakness to event and impact |
| Writing only “hacked” | Does not identify asset, method, or objective | Specify source, action, conditions, and concrete consequences |
| Using unsubstantiated consequences | Distorts impact severity | Link consequences to data, services, obligations, and evidence |
| Merging distinct situations | Hard to score, assign, and choose controls | Separate scenarios when pathways or treatments differ fundamentally |
| Treating paper controls as effective | Underestimates current risk | Verify deployment, scope, operation, and evidence |
| Omitting assumptions | Readers do not know what conclusions depend on | Record assumptions, confidence level, and verification method |
| No assigned accountable owner | Scenario is never updated or treated | Assign clear risk owner and control owners |
| No review timing specified | Records quickly become outdated | Set review schedule and triggers for ad-hoc reviews |

## 11. Reviewing and Updating Scenarios

A scenario is not a one-time document. It should be reviewed when any of the following changes occur:

- The organization introduces new systems, data, services, or vendors.
- Architecture, data flows, access permissions, or operating practices change.
- Relevant new vulnerabilities, attack techniques, alerts, or incidents emerge.
- Controls are modified, disabled, or show lower effectiveness than expected.
- Business objectives, contractual/legal duties, or risk acceptance levels change.
- The scenario occurs or new evidence alters the assessment.

When updating, retain version history or change logs, rationale for adjustment, verifier, and impact on risk levels and treatment decisions. If a scenario is no longer applicable, record the reason for closing or replacing it rather than erasing traces of prior decisions.

## 12. Practical Exercise

An enterprise uses a cloud storage service to share reports with partners. Project teams frequently create sharing links to send documents quickly. Some links are set to “anyone with the link can view”; the organization lacks a periodic link review process. Reports may contain pricing information, business plans, and partner contact details.

Write a plausible risk scenario. Then identify:

1. Affected objectives, assets, and activities.
2. Risk source, causes, and weaknesses.
3. Risk event and potential consequences.
4. Two controls that could reduce likelihood or consequences.
5. Evidence to inspect to verify controls are operating.
6. Appropriate candidates for risk owner and control owners.

**Suggested answer:** Unauthorized individuals may obtain leaked or guessed sharing links, then access and download reports. Causes include overly broad sharing settings and missing reviews; consequences may include disclosure of business information, impact on negotiations, breached confidentiality commitments, and loss of partner trust. Controls could include restricting sharing to authenticated identities, setting link expiration dates, alerting on public shares, and periodic permission reviews. Evidence to inspect includes default configurations, active link lists, access logs, review results, and exception handling records. The sharing workflow owner or service-using business unit can act as risk owner; the platform administration team and identity management team can act as control owners depending on organizational structure.

## 13. Scenario Quality Self-Check

Before entering a scenario into the risk register, check the following questions:

- [ ] The scenario is tied to a defined objective and scope.
- [ ] Affected assets or activities are clearly stated.
- [ ] Risk source, causes, and enabling conditions are plausibly described.
- [ ] The risk event is distinguished from causes and consequences.
- [ ] Consequences link to organizational objectives, obligations, or operations.
- [ ] Existing controls are described by actual state and are verifiable.
- [ ] Assumptions and uncertainties are documented.
- [ ] An accountable risk owner and control owners are assigned.
- [ ] The scenario is concrete enough to assess, select treatment options, and monitor residual risk.
- [ ] Evidence sources and an appropriate review date are specified.

If an important question cannot be answered yet, supplement the information or note what requires verification. Gaps should not be masked with a precise-looking score.

## 14. Conclusion

A risk scenario describes how a situation can arise and affect organizational objectives. A scenario is valuable when it clarifies causes, conditions, events, consequences, controls, and related responsibilities. When built consistently and backed by evidence, scenarios help organizations assess risk soundly, select appropriate response measures, determine residual risk, and justify decisions in both governance and audit activities.
