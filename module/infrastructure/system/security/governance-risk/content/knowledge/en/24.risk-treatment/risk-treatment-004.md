# Risk Transfer

In the **Risk Treatment** chapter, *risk transfer* is the option of allocating part of the consequences or financial obligations of a risk to another party through contractual mechanisms, insurance, or risk-sharing agreements. Organizations use this option to reduce the losses they must bear directly when a risk scenario occurs.

In the **SECURITY_GOVERNANCE_RISK** module, risk transfer is a treatment choice after the organization has identified assets, assessed impact, and determined residual risk levels. Transfer must be evaluated alongside risk appetite, the receiving party's capability, scope of contractual liability, and losses that still remain with the organization. An insurance policy or outsourcing agreement may share consequences, yet the organization still needs to govern risk, protect assets, and oversee the service.

## 1. What is Risk Transfer?

**Risk transfer** is the use of an agreement or financial mechanism by an organization to shift part of a risk's consequences to another party. The receiving party may be an insurance company, a service provider, a partner, or a party to a risk-sharing agreement.

In information security, common examples include:

- Purchasing cyber insurance to share certain eligible response, recovery, or covered liability costs.
- Signing contracts with service providers that include commitments on security, availability, incident support, and indemnification within defined scopes.
- Contracting specialized firms to execute a security activity and allocating responsibilities and incident handling obligations by contract.
- Agreeing with partners on how costs, responsibilities, and losses are shared when an integrated service suffers an incident.

Transfer does not mean the risk disappears. It changes how certain consequences or obligations are allocated between parties. The organization may still suffer downtime losses, reputational damage, legal obligations, remediation costs, or liability exceeding contractual and insurance caps.

A risk transfer decision must specify clearly: which risk is shared, what portion is transferred, which party receives it, what conditions must be met, what it costs, and how the remaining risk is managed.

## 2. Distinguishing Risk Transfer from Other Treatment Options

Risk treatment options are typically weighed according to organizational objectives and context.

| Option | Treatment Approach | Information Security Example |
|---|---|---|
| Avoid | Stop or alter the activity creating the risk | Not deploying a data-processing service if mandatory protection requirements cannot be met |
| Mitigate / Modify | Add controls to reduce likelihood or impact | Enabling MFA, network segmentation, data encryption, increased monitoring |
| Transfer / Share | Allocate part of consequences or obligations to another party | Purchasing cyber insurance or signing liability allocation clauses with a vendor |
| Accept / Retain | Continue bearing residual risk within permitted scope and authority | Accepting time-bound low risk with an owner and monitoring |

Options can be combined. An organization may require a vendor to bear responsibility for certain incidents, buy insurance for certain losses, and simultaneously deploy internal controls to reduce likelihood. The portion of risk not transferred must still be treated or accepted per policy.

Risk transfer is often chosen when an organization cannot absorb full consequences on its own, when another party is better positioned to manage or absorb losses, or when contracts and insurance provide an appropriate liability allocation mechanism. However, transfer does not replace the organization's duty to protect data and manage risk.

## 3. What Can and Cannot Be Transferred

It is important to distinguish between transferring financial consequences, allocating contractual responsibilities, and delegating operational activities to a third party.

| Item | To What Extent Can It Be Allocated or Transferred? | Key Considerations |
|---|---|---|
| Incident response costs | Can be reimbursed by insurance or a vendor within agreed scope | Depends on coverage scope, claim conditions, and liability limits |
| Recovery costs | Can be shared per contract or insurance | Must specify systems, data, cost types, and recovery standards |
| Service disruption | May involve service credits or SLA compensation | Compensation is typically capped and may not cover full lost profits |
| Data damage | Handling responsibilities or costs can be allocated per contract | The organization must still fulfill its obligations toward data and stakeholders |
| Legal liability | Certain obligations can be allocated among parties under applicable law and contracts | Not all legal liabilities are transferable; legal review is required |
| Reputation and trust | Very difficult to transfer completely | The organization may still lose customers and suffer brand impact |
| Governance accountability | Cannot be eliminated simply by outsourcing or buying insurance | Leadership and risk owners must still oversee within their scope of responsibility |
| Data protection duties | Do not transfer automatically when using a vendor | Must define each party's roles, obligations, controls, and oversight rights |

For example, an organization may sign a contract requiring a vendor to indemnify certain damages caused by security breaches. Even so, if an incident erodes customer trust or halts the organization's service, those consequences are not necessarily compensated in full. A contract also does not automatically erase the organization's obligations toward customers, regulators, or data subjects.

## 4. Forms of Risk Transfer and Sharing

### 4.1. Cyber Insurance

Cyber insurance is a financial mechanism that helps an organization share certain losses arising from covered incidents. Depending on the policy, coverage may include:

- Incident investigation and response costs.
- System and data recovery costs.
- Fees for forensic specialists, legal counsel, or PR support.
- Customer notification and support costs within covered scope.
- Business interruption losses subject to specified conditions and waiting periods.
- Certain third-party liabilities within policy scope.

One should not assume every cyber incident is insured. Policies may contain exclusions, sublimits, deductibles, waiting periods, minimum security conditions, and notification requirements. Certain losses—such as regulatory fines, intentional acts, or specific event types—may be excluded or restricted under policy terms and applicable law.

### 4.2. Vendor Contract Clauses

Contracts can allocate duties and liabilities between the organization and a vendor. Clauses commonly reviewed include:

- Minimum security requirements and control standards.
- Permitted data scope and processing purposes.
- Incident notification timelines and coordination duties.
- Audit, assessment, or evidence request rights.
- Responsibility for subcontractors and supply chains.
- Service levels, recovery targets, and service credit mechanisms.
- Indemnification, limitation of liability, and exclusions.
- Obligations to support investigation, recovery, and vendor transition.
- Termination rights, data retrieval, and exit support.

A broadly worded clause without measurable criteria, claim procedures, or enforcement mechanisms may offer little practical value when an incident occurs. The vendor's ability to fulfill obligations must be evaluated, not just the text itself.

### 4.3. Outsourcing Security Operations

Organizations may outsource SOC, monitoring, testing, backups, infrastructure management, or incident response services. Outsourcing can shift certain activities and operational duties to a vendor, but introduces third-party dependency risk.

Determine:
- Which activities are performed by the vendor?
- Which decision rights does the organization retain?
- What data is shared and who has access?
- Which subcontractors does the vendor rely on?
- When the vendor suffers an incident, how does the organization receive notifications and evidence?
- Can the service be migrated to another vendor or brought in-house?

Outsourcing does not equal transferring full governance accountability. The organization must maintain oversight, evaluation, and decision-making capability regarding related risks.

### 4.4. Risk-Sharing Agreements with Partners

Some services are operated jointly by multiple parties. Interconnection agreements can allocate costs, responsibilities, notification duties, and remediation actions by role. This is often essential in payment ecosystems, supply chains, digital platforms, and integrated services.

Agreements should clearly define responsibility boundaries, coordination contacts, handling when multiple parties contribute to or suffer impact, and dispute resolution mechanisms.

## 5. When Should Risk Transfer Be Considered?

Risk transfer may be appropriate when:

- Potential losses are large relative to the financial capacity the organization wants to self-retain.
- An insurance market or counterparty is able to absorb a portion of the loss.
- A vendor possesses stronger technical capability, staffing, or scale to perform a specific activity.
- Contracts can allocate liability clearly and include practical enforcement mechanisms.
- Loss sharing helps stabilize budgets and reduce financial volatility.
- Partnership models yield efficiencies difficult for the organization to build internally within the needed timeframe.

Risk transfer may be inappropriate or insufficient when:

- Losses are primarily reputational, trust-related, or strategic impacts hard to quantify.
- Contract liability caps are far lower than potential losses.
- The receiving party lacks sufficient financial, technical, or operational capability.
- Exclusions leave critical scenarios unprotected.
- The organization cannot meet policy conditions or the recipient's control requirements.
- Outsourcing creates concentration dependency or increases supply chain risk.
- Mandatory obligations cannot be transferred under applicable regulations.

Transfer should not be chosen simply to lower a score on a risk register. Assess the actual portion of loss shared, payout timelines, transaction costs, and risks introduced by the receiving party.

## 6. Process for Selecting and Implementing Risk Transfer

A process can be structured in the following steps.

### Step 1: Identify Risk and Scenario

Describe assets, threats, vulnerabilities, events, and consequences. Define scope, timeframe, stakeholders, and potential loss items.

### Step 2: Assess Loss Magnitude and Tolerance

Estimate losses across low, baseline, and high scenarios where data permits. Compare against risk appetite, capacity, and risk limits.

### Step 3: Define the Portion to Transfer

Specify which losses or obligations should be shared: response costs, recovery, disruption, third-party liability, or an operational activity. Avoid vague statements like "transfer cybersecurity risk."

### Step 4: Identify Recipient and Conduct Due Diligence

Assess financial strength, technical and operational capability, incident history, security governance, and ability to meet commitments. For insurance, review product conditions and coverage; for vendors, review controls, subcontractors, and continuity capability.

### Step 5: Analyze Contracts and Conditions

Review scope, limits, deductibles, exclusions, waiting periods, notice timelines, cooperation duties, audit rights, and termination clauses. Involve legal, finance, information security, and relevant business owners.

### Step 6: Calculate Costs and Benefits

Compare insurance premiums or vendor fees against expected shared losses, contract management costs, integration costs, and residual risk. Do not compare a single fee against a single expected loss value alone.

### Step 7: Approve Under Authority

Submit the package to the authorized body. If transfer alters residual risk, creates new dependencies, or affects risk appetite, assess and approve per policy.

### Step 8: Implement and Verify

Execute agreements, satisfy conditions, integrate workflows, and verify obligations are operational. Do not treat contract signing as sufficient proof that risk has been effectively transferred.

### Step 9: Monitor and Review

Track contract validity, service quality, term changes, insurance status, recipient incidents, and residual risk levels. Review prior to renewal or upon significant changes.

Overall flow:

~~~mermaid
flowchart TD
    A["Identify and describe risk"] --> B["Estimate loss and check appetite"]
    B --> C["Define portion to transfer"]
    C --> D["Conduct recipient due diligence"]
    D --> E["Review contracts and conditions"]
    E --> F["Compare costs and residual risk"]
    F --> G{"Meets requirements and authority?"}
    G -->|No| H["Adjust option or choose another treatment"]
    H --> C
    G -->|Yes| I["Approve and execute"]
    I --> J["Implement and verify"]
    J --> K["Monitor recipient and residual risk"]
    K --> L["Review or renew"]
~~~

## 7. Assessing Capability and Reliability of the Recipient

Transfer holds value only when the receiving party can honor commitments. Recipient evaluation must match the mechanism type.

### For Insurance Providers

Examine:
- Financial strength and claims-handling reputation.
- Coverage scope, incident definitions, and protected assets.
- Aggregate limits and sublimits per loss category.
- Deductibles, waiting periods, and coinsurance if applicable.
- Exclusions and minimum security conditions.
- Notification duties, documentation, and investigation cooperation requirements.
- Network of incident response specialists or designated panels.
- Claims process, timelines, and dispute resolution mechanisms.

### For Vendors or Partners

Examine:
- Technical, staffing, and operational capability.
- Information security management program and independent assessment results.
- Incident history, notification responsiveness, and remediation practices.
- Access controls, data segregation, and key management.
- Subcontractor and supply chain protections.
- Service continuity, backup, and recovery capability.
- Financial health, business continuity, and exit options.
- Ability to supply evidence and cooperate during audits or investigations.

Certifications or independent assurance reports can support due diligence, yet scope, timeframe, exceptions, and assessed systems must be checked. One should not infer that an entire service is protected solely from a vendor's general certificate.

## 8. Contract Clauses to Review

Contracts are a primary basis for allocating responsibility. Clauses must be reviewed according to risk and service model.

| Clause Group | Content to Clarify | Governance Questions |
|---|---|---|
| Service scope | Covered services, systems, data, and locations | Do obligations apply to the exact target assets and activities? |
| Security requirements | Minimum controls, encryption, access, monitoring, and vulnerability management | Which controls must the vendor maintain? |
| Incident notification | Reportable events, timelines, channels, and initial details | Does the organization have enough time to meet its own obligations? |
| Response support | Evidence preservation, investigation, recovery, and coordination | Who leads, who provides data, and who bears costs? |
| Liability and indemnity | Covered damages, conditions, caps, and exclusions | What is actually compensated and what is the cap? |
| SLA and recovery | Service levels, RTO/RPO, service credits, and testing | Are commitments measurable and verifiable? |
| Audit and assurance | Inspection rights, independent reports, finding remediation | Can the organization verify obligation fulfillment? |
| Subcontractors | Usage conditions, notice, and supply chain liability | Who is liable when a subcontractor causes an incident? |
| Data | Ownership, processing purpose, location, retention, and deletion | How is data protected and handled upon contract termination? |
| Termination and transition | Data migration support, deletion, handover, and transition period | Can the organization exit the vendor without severe disruption? |

Liability limitation clauses must be compared against potential scenario losses. If indemnity caps are substantially lower than scenario impact, the organization must record the self-retained loss portion and consider supplementary measures.

Legal clauses must be reviewed by legal counsel under applicable laws and contracts. This lesson provides a governance framework to spot issues and does not replace legal review for a specific contract.

## 9. Understanding Insurance Coverage and Protection Gaps

An insurance policy may not cover all costs or every scenario. Prior to deciding, read and record at least:

- **Insured event:** types of covered events and associated definitions.
- **Policy limit:** aggregate payout limit.
- **Sublimit:** sublimits for specific cost categories or scenarios.
- **Deductible / retention:** loss portion the organization absorbs before insurance pays.
- **Waiting period:** waiting time before a benefit, such as business interruption, begins accruing.
- **Exclusions:** excluded circumstances.
- **Conditions:** prerequisites before or after an incident.
- **Notification requirements:** deadlines and methods for notice.
- **Retroactive date / policy period:** applicable timeframes and coverage periods for claims.
- **Claims process:** documentation, evidence, and claims submission workflow.

Watch out for gaps such as:
- Incidents occurring prior to the retroactive date or failing timing conditions.
- Losses exceeding aggregate limits or sublimits.
- Business interruption costs subject to waiting periods.
- Vendor incidents excluded from dependent business interruption coverage.
- Data types or assets missing from declared scope.
- Failure to maintain minimum control conditions.
- Failure to notify on time or preserve required records.

Organizations should maintain a mapping table between critical risk scenarios and insurance coverage. This mapping highlights what is covered, what is capped, and what remains completely uncovered.

## 10. Calculating Remaining Risk After Transfer

After transfer, the organization must calculate or describe the loss portion it still bears. A simple representation:

~~~text
Estimated remaining loss
= Gross scenario loss
  - Realizable reimbursement or recovery
  + Transfer costs and associated expenses
  + Losses outside transfer scope
~~~

The formula above is a governance framework. In actual modeling, avoid double-counting costs and distinguish confirmed recoveries from expected ones.

For example, a scenario has a gross loss of 4.5 billion VND. Of that, 3.2 billion VND qualifies for consideration under the insurance policy. The deductible is 200 million VND and the payout limit is 2 billion VND. Estimated reimbursement per terms:

~~~text
Eligible amount after deductible
= 3.2 billion - 0.2 billion
= 3.0 billion VND

Estimated payout
= min(3.0 billion, 2.0 billion)
= 2.0 billion VND

Loss retained by the organization
= 4.5 billion - 2.0 billion
= 2.5 billion VND
~~~

In this example, 1.3 billion VND of ineligible loss and the 200 million VND deductible fall into the self-retained portion; the payout limit further increases the remaining portion. The 2 billion VND payout remains an estimate and depends on claim approval under policy terms.

Beyond financial exposure, the organization may still face:
- Disruption and lost business opportunities.
- Reputational impact and loss of customer trust.
- Direct obligations to customers or regulators.
- Vendor management, audit, and oversight costs.
- Risk of the vendor losing ability to fulfill obligations.
- Costs to switch or replace the recipient.

Residual risk must be reassessed under the organization's methodology and accepted or treated by the proper authority.

## 11. Comparing Costs and Benefits of Transfer

Decisions should weigh total cost of ownership against the real value of the shared loss portion.

Costs may include:
- Insurance premiums or service fees.
- Consulting, due diligence, and contract negotiation costs.
- Integration, transition, and vendor management costs.
- Costs of maintaining controls to satisfy policy or contract conditions.
- Deductibles, coinsurance, and out-of-scope losses.
- Disruption costs during service transition or vendor incidents.

Benefits may include:
- Reduced cash flow volatility when an incident occurs.
- Sharing part of response and recovery expenses.
- Accessing specialized expertise or infrastructure difficult to build internally.
- Improved cost predictability and resource planning.
- Enhanced partner coordination in certain situations.

Expected loss can aid comparison, yet one should not merely compare an annual premium against one year's expected loss. Rare high-impact risks, coverage limits, correlation across incidents, payout delays, and organizational capacity must also be factored in.

An option may cost more than expected loss yet still be appropriate if it protects solvency or satisfies mandatory requirements. Conversely, a low fee does not mean a good option if major scenarios are excluded.

## 12. Managing Risks Introduced by the Recipient

Risk transfer can generate new risks. When relying on vendors or partners, the organization may encounter:

- Concentration risk if multiple critical services depend on the same vendor.
- Supply chain risk if the vendor uses insufficiently assessed subcontractors.
- Data risk when information moves to different environments or jurisdictions.
- Disruption risk if the vendor loses financial or technical capability.
- Vendor lock-in making switching difficult.
- Opacity risk if the organization lacks adequate logs, evidence, or audit rights.
- Dispute risk when contracts fail to clearly define causation, liability scope, and indemnity mechanisms.

Management measures can include pre-contract due diligence, periodic assessments, SLA monitoring, independent report reviews, exit plan drills, subcontractor change notification requirements, and maintaining fallback options.

For critical services, assess both replaceability and transition time. A contract with a termination clause but no plan for data export, configuration handover, and service migration may be insufficient to mitigate dependency risk.

## 13. Approval and Responsibility Allocation

Risk transfer can impact budgets, data, critical services, and organizational obligations. Thus, an authority matrix is needed.

| Role | Responsibility |
|---|---|
| Risk owner | Proposes option, defines residual risk, and monitors post-transfer |
| Asset owner / service owner | Confirms assets, services, impacts, and protection requirements |
| Information security | Assesses controls, security requirements, and recipient technical capability |
| Finance | Evaluates fees, limits, affordability, budget, and financial impact |
| Legal / Procurement | Reviews terms, obligations, liabilities, exclusions, and enforceability |
| Vendor management | Conducts due diligence, tracks SLAs, changes, subcontractors, and exit plans |
| Control owner | Confirms internal measures remain maintained with evidence |
| Approving authority | Approves contracts, budgets, and residual risk per authority |
| Internal audit | Independently assesses governance mechanisms within audit scope |

Contract proposers should not self-approve all resulting risks if the initiative carries material impact. Decisions exceeding appetite, thresholds, or affecting enterprise-level obligations must be escalated per policy.

## 14. Example: Transferring Partial Risk to a Cloud Provider

An enterprise plans to migrate its order-processing system and customer data to a cloud platform. Risk scenarios include service disruption, unauthorized access, data loss, and provider incidents.

The enterprise considers two mechanisms:
- Using a service contract with commitments on security, incident notification, investigation support, recovery, and service credits.
- Maintaining cyber insurance for certain response expenses and covered losses.

**Pre-Transfer Assessment**

The service owner defines criticality and recovery objectives. The data owner classifies customer data. The information security team evaluates architecture, encryption, access controls, and logging. Procurement and legal review clauses. Finance compares costs and coverage limits.

**Defining the Shared Portion**

The contract establishes the provider's responsibility for infrastructure controls within service scope, notification mechanisms, and investigation support. Insurance can help cover eligible response costs and business interruption losses. The enterprise remains accountable for configurations it manages, user access permissions, data classification, customer obligations, and out-of-scope losses.

**Approval Conditions**

The decision may require:
1. Completing due diligence on the provider and critical subcontractors.
2. Confirming incident notification clauses meet the enterprise's coordination needs and obligations.
3. Testing backups, recovery, and data export before entering production.
4. Maintaining identity management, encryption, monitoring, and access reviews.
5. Defining liability caps, exclusions, and coverage gaps.
6. Having an exit plan and alternative if the provider fails to meet commitments.
7. Assigning a risk owner and residual risk review schedule.

**Post-Signing Monitoring**

The enterprise tracks SLAs, assurance reports, provider incidents, service changes, and insurance conditions. If the provider alters architecture or adds new subcontractors, risk levels must be reassessed. When an incident occurs, the enterprise activates its response plan and coordinates with the provider per contract.

This example shows transfer can reduce part of the consequences and supply supporting capabilities, yet the enterprise must still govern configurations, data, access permissions, and service resilience.

## 15. Monitoring Transfer Effectiveness Across the Lifecycle

Risk transfer does not end when a contract is signed or a premium is paid. The organization must monitor changes that could erode agreement effectiveness.

Events requiring review:
- Contract renewal, amendment, or termination.
- Changes in service scope, data, or processing location.
- Changes in subcontractors or supply chains.
- Changes in limits, fees, exclusions, or policy conditions.
- Recipient incidents or SLA breaches.
- Changes in risk appetite, operational scale, or asset criticality.
- Actual losses showing insufficient protection.
- Changes in relevant laws or contractual obligations.

Before renewal dates, reassess effectiveness, cost, terms, and residual risk. If transfer is discontinued, a replacement plan or authorized risk acceptance must be in place to prevent protection gaps from appearing.

## 16. Evidence to Retain

Risk transfer records must enable the organization to demonstrate why the option was selected, what portion was transferred, and what portion remains self-retained.

| Activity | Evidence | Content to Verify |
|---|---|---|
| Risk identification | Risk register, scenarios, and asset inventory | Are risks and scope clearly described? |
| Loss estimation | Impact analysis, financial data, and scenarios | Can assumptions and data sources be verified? |
| Recipient evaluation | Due diligence reports, assurance reports, financial reviews | Does the recipient have capacity to honor commitments? |
| Clause review | Contracts, addenda, policy wording, and legal opinions | Are scope, limits, exclusions, and duties clear? |
| Approval | Submissions, decisions, minutes, and delegation matrix | Did the approver hold proper authority? |
| Implementation | Effective contracts, insurance certificates, handover minutes | Are prerequisite conditions complete? |
| Monitoring | SLA reports, periodic reviews, change notices | Is the recipient maintaining obligations? |
| Incident handling | Claims files, coordination logs, and decisions | Did the organization meet conditions and deadlines? |
| Residual risk assessment | Updated risk register and acceptance decisions | Does the non-transferred portion have an owner? |
| Renewal or exit | Effectiveness review, exit plan, and termination records | Are there protection gaps or lingering data? |

Records must be retained per organizational document management and retention policies. Contracts, policies, and incident files can be sensitive; access controls and change history must be maintained.

## 17. Metrics for Evaluating Risk Transfer Effectiveness

Metrics should measure protection coverage, cost, execution capability, and residual risk.

| Metric | Reference Measurement | Meaning |
|---|---|---|
| Rate of critical scenarios assessed for transfer scope | Scenarios mapped to contracts/policies over total critical scenarios | Measures analysis coverage |
| Potential loss coverage ratio | Eligible loss under agreement / total scenario loss | Evaluates actual sharing level |
| Protection gap | Estimated loss not transferred or exceeding caps | Identifies self-retained portion |
| Transfer cost | Premiums, service fees, and related management costs | Tracks cost of ownership |
| Vendor due diligence rate | Assessed critical vendors / total critical vendors | Measures recipient control level |
| On-time contract obligation rate | Obligations met on time / total obligations due | Tracks execution effectiveness |
| Claims processing time | Time from notice to decision or payout | Evaluates mechanism realizability |
| Recipient SLA breaches or incidents | Number of events per period by severity | Tracks recipient-introduced risk |
| Residual risk update rate | Transfer records with residual risk assessment / total transfer records | Measures governance completeness |

Trends and context must be examined. A high insured-loss ratio does not prove all losses will be paid; exclusions, processing times, and solvency still matter. Metrics should be reconciled against incident records and actual outcomes.

## 18. Common Mistakes

- **Assuming buying insurance eliminates risk:** the organization still bears deductibles, limits, exclusions, and non-financial losses.
- **Assuming outsourcing transfers all accountability:** the organization must still govern the service, data, and its own obligations.
- **Failing to read exclusions:** critical scenarios may go unprotected.
- **Looking only at aggregate limits:** overlooking sublimits, waiting periods, and specific conditions.
- **Not comparing liability caps to potential losses:** most of the loss may still fall on the organization.
- **Skipping recipient due diligence:** contracts have no practical value if the recipient cannot perform.
- **Ignoring subcontractors:** supply chain and dependency risks remain.
- **Neglecting internal controls:** assuming the recipient will handle every issue.
- **Failing to update the risk register:** records keep showing old risk levels despite changed transfer mechanisms.
- **Lacking an exit plan:** the organization becomes locked in and struggles to regain control.
- **Not monitoring policy conditions:** breaching conditions can jeopardize claim eligibility.
- **Treating service credits as full compensation:** credits rarely equal total business damages.

## 19. Self-Check Before Approving Risk Transfer

When reviewing a transfer option, check:

1. Are the scenario, assets, and consequences to transfer clearly described?
2. Which portion of loss or obligation is shared, and which remains with the organization?
3. Does the recipient have sufficient financial, technical, and operational capability?
4. Have scope, limits, deductibles, exclusions, and conditions been reviewed?
5. Are notification, coordination, evidence, recovery, and indemnity clauses measurable?
6. Has transfer cost been compared against benefits and alternative options?
7. Have risks from vendors, subcontractors, and concentration dependencies been assessed?
8. Does the residual risk portion have an owner, measures, and an authorized decision?
9. Are mechanisms in place for monitoring, auditing, renewal, termination, and exit?
10. Are assessment records, approvals, contracts, and monitoring results fully retained?

Risk transfer helps organizations allocate part of consequences and obligations to parties capable of sharing or managing them. When transfer scope, recipient capability, terms, costs, and residual risk are clearly assessed, organizations can use insurance and contracts as part of their risk treatment strategy while maintaining governance responsibility over their assets and services.
