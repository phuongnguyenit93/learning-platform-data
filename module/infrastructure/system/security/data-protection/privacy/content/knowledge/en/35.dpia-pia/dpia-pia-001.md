# What Is a DPIA/PIA? Data Protection and Privacy Impact Assessment

## 1. Why Is a DPIA/PIA Needed?

A company deploys a mobile application to serve customers. The engineering team plans to collect device location, transaction history, and interaction events to improve the product. The analytics team proposes retaining detailed data for many years, while an advertising partner wants to receive identifiers to measure campaigns.

Although each requirement has a business rationale, when combined, the system can enable behavioral tracking, location inference, user profiling, or data sharing beyond initial expectations. A conventional security audit can tell whether servers use encryption and access control, but it does not fully answer: **is the processing necessary, proportionate, transparent, and acceptable for human privacy?**

**DPIA (Data Protection Impact Assessment)** and **PIA (Privacy Impact Assessment)** are structured approaches to describe processing activities, identify impacts on individuals, assess necessity and risks, select mitigation measures, make accountable decisions, and monitor residual risks.

In the `SECURITY_DATA_PROTECTION_PRIVACY` module, DPIA/PIA connects the entire personal data lifecycle: purpose specification, data minimization, transparent notice, Privacy by Design, sharing controls, retention, deletion, and data subject rights.

**Key takeaway:** A DPIA/PIA is not merely a checklist verifying whether encryption is present. It is a decision-making tool on **whether to carry out this processing activity, and if so, with what scope and safeguards**.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain DPIA and PIA, including commonalities and differences by application context.
2. Determine when to conduct screening or a full assessment, and why it should be done prior to deployment.
3. Describe data processing activities, sharing flows, purposes, processing bases, stakeholders, and the data lifecycle.
4. Analyze impacts on data subjects' rights and interests, and assess likelihood and severity.
5. Propose mitigation measures, assess residual risks, and record decisions and monitoring responsibilities.
6. Apply DPIA/PIA thinking to a real-world scenario involving analytics, location tracking, or multi-microservice systems.

## 2. What Do DPIA and PIA Mean?

### 2.1. DPIA: Data Protection Impact Assessment

**DPIA** is commonly understood as a **Data Protection Impact Assessment**, particularly in legal frameworks that use this term. The focus is on describing and assessing personal data processing activities, necessity and proportionality, risks to the rights and freedoms of individuals, and the measures put in place to mitigate risks.

A quality DPIA must be tied to a **specific processing activity**, not merely a general statement that the organization has cybersecurity controls. For example: "Assessing the activity of using continuous location of delivery personnel to optimize routes" is more specific and useful than "Assessing the mobile application."

### 2.2. PIA: Privacy Impact Assessment

**PIA** is commonly translated as a **Privacy Impact Assessment**, used by many organizations and authorities to evaluate the impact of a product, system, process, or policy on private life and data processing.

A PIA may examine questions broader than data protection obligations under a specific framework, such as the feeling of being surveilled, user control, the impact of inferring sensitive information, or the risk of discrimination. However, **the label PIA does not guarantee a scope that is always broader or lighter than a DPIA**; actual content depends on laws, industry regulations, and each organization's methodology.

### 2.3. Similarities and Differences

| Criterion | DPIA | PIA |
| --- | --- | --- |
| English term | Data Protection Impact Assessment | Privacy Impact Assessment |
| Common focus | Personal data processing and risks to rights and freedoms under data protection requirements | Privacy impact of an activity, system, or policy |
| Context | May be a legal obligation under specific conditions | May be a legal requirement, organizational policy, or governance methodology |
| Timing | Should be performed prior to high-risk processing activities within scope | Should be performed from the design stage while alternatives can still be changed |
| Outputs | Processing description, necessity assessment, risks, safeguards, decision | Similar outputs, depending on the methodology framework |
| Relationship | Can be integrated into a general PIA process | A sufficiently comprehensive PIA process may incorporate a DPIA component |

One should not conclude "we did a PIA so we definitely satisfy all DPIA obligations" based solely on the form name. It is necessary to check **content, trigger criteria, approval responsibilities, and requirements of applicable law**.

### 2.4. Does Every Project Need a Full DPIA?

Not every data processing activity automatically falls under a mandatory **DPIA under a given legal framework**. However, an organization should have a consistent **screening** step to decide whether a full assessment or a lighter assessment is needed, and record the rationale.

An activity might not trigger a mandatory DPIA under one legal threshold yet still warrant a PIA based on actual risk or internal policy. Conversely, a "low risk" conclusion in an internal template must not be used to bypass specialized assessment obligations imposed by law.

## 3. Distinguishing DPIA/PIA from Related Activities

| Activity | Core Question | Relationship to DPIA/PIA |
| --- | --- | --- |
| Security risk assessment | How can the system be attacked, abused, or disrupted? | Provides evidence and security controls, but is not sufficient to assess privacy as a whole |
| Threat modeling | What threat actors, attack paths, and weaknesses may arise? | Useful for identifying risks of unauthorized access, disclosure, modification, and data loss |
| Privacy review | Does a specific design or change meet privacy principles and policies? | Can serve as a screening step or input to a PIA/DPIA |
| Data inventory/ROPA | What data is processed, by whom, where, and for what purpose? | Serves as a primary information source to describe processing activities |
| Data flow mapping | Where does data originate, through which systems does it flow, and who receives it? | Shows sharing boundaries, copies, retention, and risk points |
| Vendor assessment | How does a third party protect data and fulfill obligations? | Provides evidence regarding data recipients/processors |
| Transfer impact assessment | What impacts or requirements apply to transferring data across countries/locations? | May need to be conducted separately or supplemented into a DPIA depending on the framework |
| Incident response | When an incident occurs, how is it detected, remediated, and notified? | Lessons from incidents help update a DPIA/PIA; does not replace pre-processing assessment |

**A DPIA/PIA must also consider risks arising when the system operates as designed.** For example, a location tracking tool that stores and analyzes data accurately without being hacked can still intrude on private life if it collects continuously beyond the necessary purpose.

## 4. Who Does a DPIA/PIA Serve and What Decisions Does It Support?

Report readers may include product owners, engineering teams, privacy leads, legal, security, approving leadership, and audit teams. Outputs must be clear enough for stakeholders to make decisions:

- Can unnecessary processing activities be **eliminated**?
- Can the purpose be retained while **reducing data, retention duration, or tracked subjects**?
- Must vendor contracts, sharing flows, or transparency and choice mechanisms be changed?
- Which data subject rights may be affected, and how are they fulfilled in practice?
- What is the residual risk after controls, and who has authority to accept it?
- Is it necessary to delay deployment, run a limited pilot, or consult a competent authority under applicable obligations?
- What needs to be measured/checked periodically after deployment?

The outcome does not necessarily have to be an immediate "go" or "no-go." A good assessment can lead to **changing architecture, reducing scope, adding control steps, or halting an option** when risks and obligations have not been adequately addressed.

## 5. When Should Screening or an Assessment Be Conducted?

### 5.1. Indicators Requiring DPIA/PIA Consideration

Depending on the legal framework, the following factors typically suggest a need for a thorough assessment:

1. Processing sensitive data, children's data, or data of vulnerable groups.
2. Systematic monitoring of behavior, location, or activities.
3. Collecting or linking data at large scale, across multiple sources, multiple purposes, or multiple recipients.
4. Profiling, scoring, or using automated models to make decisions affecting individuals.
5. Using new technologies or purposes whose impacts are difficult to predict.
6. Processing information in a workplace environment with power asymmetry, such as employee monitoring.
7. Using biometric data, identity documents, or user identification means in a high-risk manner.
8. Broadly sharing data with multiple vendors, partners, or across legal boundaries.
9. Combining data in ways individuals would not expect in order to infer sensitive states, behaviors, or attributes.
10. Using data in ways where errors or misuse could cause significant financial, safety, reputational, or service-access harm.

These are **screening signals**, not an exhaustive checklist or exact legal criteria for all jurisdictions. Laws, mandatory activity lists, regulatory guidance, and industry policies must be checked at the time of deployment.

### 5.2. Screening Questions

| Question | Example Answers Increasing Assessment Need |
| --- | --- |
| Is personal data processed? | Persistent device identifiers linkable to an individual |
| Is new data collected? | Adding precise, continuous location |
| Is there a change in purpose? | Anti-fraud data will also be used for advertising |
| Are there new recipients? | Measurement partner receives user events |
| Is there a change in scale or duration? | Increasing retention from a few days to multiple years |
| Is there automated profiling/individual evaluation? | Scoring that affects customer benefits or eligibility |
| Is it likely to surprise data subjects? | Tracking outside active service usage |
| Can data subject rights be fulfilled? | Unable to locate/delete data already shared |
| Is there a change in technology or architecture? | Replacing internal analytics with fingerprinting |
| Is there sensitive data or vulnerable subjects? | Medical records, children, dependents in employment relationships |

If no significant risk factors are found, the **screening conclusion**, decision maker, evidence, and conditions triggering re-screening may be recorded. If high-risk factors, material changes, or mandatory obligations exist, a detailed assessment is performed before starting the processing activity in scope.

### 5.3. Assessing Before Deployment

Assessing after all architecture is fixed easily turns into a rubber-stamp sign-off. The effective time is when the product team can still choose between "collect continuous location" and "only capture location during an active task," or between "retain granular data" and "only retain aggregated reports."

Supplemental assessment may be needed once the system is live, especially when new risks or purposes emerge. An assessment is not completed by printing a report and filing it away in a folder.

## 6. End-to-End DPIA/PIA Process

One practical way to organize it is:

```mermaid
flowchart TD
    A[Idea / data processing change] --> B[Screening: scope and risk indicators]
    B --> C{Detailed assessment needed?}
    C -->|Not yet needed| D[Record conclusion, rationale, and re-assessment triggers]
    C -->|Yes| E[Describe purposes, data, parties, flows, and lifecycle]
    E --> F[Assess necessity, proportionality, and processing basis]
    F --> G[Identify impacts on individuals]
    G --> H[Assess likelihood, severity, initial risk]
    H --> I[Select mitigation measures and owners]
    I --> J[Assess residual risk]
    J --> K{Risks and deployment conditions adequately addressed?}
    K -->|No| L[Change design, reduce scope, pause, or consult per obligation]
    L --> F
    K -->|Sufficiently justified| M[Conditional approval and deploy controls]
    M --> N[Verify in practice, monitor, re-assess on change]
    D --> N
```

**The process is iterative:** a risk-reduction option may alter data flows, raising new questions about recipients, retention periods, or access rights. Not every iteration requires recreating the entire document, but decisions must have a history and supporting evidence.

### Stages and Outputs

| Stage | Activities | Minimum Outputs |
| --- | --- | --- |
| Screening | Check risk indicators and obligations | Conclusion, rationale, accountable person |
| Scoping | Define project, processing activity, and assessment boundaries | Scope description, assumptions |
| Data mapping | List data, systems, recipients, retention/deletion | Flow diagram and data inventory |
| Necessity & proportionality | Check purpose, minimization, transparency, rights | Option evaluation and selection rationale |
| Risk assessment | Identify risks to individuals | Risk register with likelihood/impact levels |
| Mitigation | Design technical and organizational controls | Action plan, owners |
| Residual risk | Assess risk after controls | Residual level, decision, conditions |
| Sign-off | Approve per authority and legal requirements | Dated decision, approver |
| Monitoring | Verify controls and changes | Test results, re-assessment triggers |

## 7. Scoping the Assessment Properly

An organization has many products and processing flows. If the scope is too broad ("assess the entire platform"), risks are hard to make concrete. If too narrow ("assess one API"), the report may miss data flowing onward to partners.

**The unit of assessment should be a processing activity with a clearly describable purpose, operational mechanics, and data boundaries.**

Examples:

- **Too broad:** "E-commerce system."
- **Too narrow:** "Endpoint `POST /events`."
- **More appropriate:** "Collection and analysis of app usage events to optimize the purchasing experience, covering mobile SDK, backend, analytics store, and measurement processor."

The scope needs to state **what is included** and **what is temporarily out of scope**, along with dependencies. Do not exclude a vendor merely because "they operate independently" if data is actually being sent to them.

### Key Inputs

- Business objectives and features.
- User scale, subject groups, and service regions.
- Data types and sources.
- Processing actions: collect, generate, classify, link, share, export, store, delete.
- Inventory of systems and data flows.
- Roles of parties: decision makers on purposes/means, processors, data-receiving partners.
- Access control, security, retention, backup, and deletion design.
- Legal conditions and notices to individuals.
- Unverified assumptions and open decisions.

An assessment should not be approved based on an outdated system diagram. If data flows are unclear, record the level of uncertainty and require verification before approving significant changes.

## 8. Mapping Data and Stakeholders

Suppose an application analyzes customer usage journeys:

```mermaid
sequenceDiagram
    actor U as User
    participant A as Mobile App
    participant G as API / Event Gateway
    participant S as Internal Analytics
    participant V as Analytics Vendor
    participant R as Operations Dashboard

    U->>A: Uses feature
    A->>A: Checks collection conditions per purpose
    A->>G: Minimal event by design
    G->>G: Validates purpose, allowlist, and permissions
    G->>S: Stores event with TTL
    S->>R: Aggregated reports
    opt Only when third-party sharing is permitted
        G->>V: Approved field set
    end
    Note over G,V: Copies, logs, backups, and deletion mechanisms must be assessed
```

Assessment questions do not stop at whether TLS is enabled:

- Does the app send IP addresses or account IDs when unnecessary?
- Does the SDK automatically collect additional attributes outside the approved schema?
- Does the vendor use data for its own purposes or share it onward?
- If a user withdraws consent where applicable, do both client and server flows stop sending?
- How long will synced data be kept in analytics, logs, backups, and exports?
- Can access/deletion requests relating to the data subject be fulfilled in line with applicable rights and obligations?

### Illustrative Flow Inventory Table

| Processing Point | Necessary Data | Accessible By | Purpose | Planned Duration | Risk Question |
| --- | --- | --- | --- | --- | --- |
| Device | Events and short-lived session ID | Application | Record feature usage | Only in send queue | Are copies left in SDK, cache, or logs? |
| API Gateway | Filtered event schema | Ingestion service | Validate and forward | Per processing need | Is the raw request logged in full? |
| Analytics Store | Detail-reduced events | Authorized analytics staff | Measure usage | Purpose-based TTL | Can individual user journeys be reconstructed? |
| Dashboard | Aggregated metrics | Product team | Improvement decisions | Per reporting period | Can small cohorts expose individuals? |
| Vendor | Signed-off fields | Contracted recipient | Outsourced reporting | Per contract and law | Are there subprocessors or secondary uses? |

The durations in the table are **criteria that must be defined**, not fixed recommendations. A complete process needs specific retention milestones/criteria for each data category and the rationale for selection.

## 9. Assessing Necessity and Proportionality

**Necessity** asks: for this specific purpose, is the data or operation genuinely needed? **Proportionality** asks: is the intrusion on privacy reasonably limited relative to the goal and less intrusive alternatives?

Questions should be asked before selecting algorithms or security controls:

1. Is the purpose clear, specific, and permissible?
2. Is there another way to achieve the goal with less data or lower granularity?
3. Is identifying individuals needed, or is aggregated/suitably anonymized data sufficient?
4. Is continuous collection needed, or only when the user triggers the task?
5. Is retaining individual events long-term needed, or only aggregated results?
6. Is sharing with partners needed, or can it be processed internally?
7. Are data subject rights and choices designed to be enforceable?
8. Could the processing disproportionately disadvantage a group of people?

### Example: Age Verification

If the goal is merely to know whether a user meets an age threshold, consider solutions that return only an "eligible/ineligible" result where appropriate instead of passing the full date of birth to every service. However, a Boolean result can still reveal a personal attribute in some contexts; the recipients and purposes receiving the result must be protected.

### Example: Delivery Personnel Location

The purpose "display employee location while executing a delivery order" does not automatically require storing detailed location 24 hours a day. Collection can be restricted to active work shifts, precision can be rounded/reduced, history retained only as needed, and viewers restricted. The assessment must consider workplace surveillance impacts, not just logistics objectives.

## 10. Legal Basis, Transparency, and Data Subject Rights

A DPIA/PIA must identify a **valid processing basis under applicable law**, but the assessment itself **does not create a processing basis**. Nor is there a blanket rule that "once consent is obtained, all processing is appropriate."

Points to assess:

| Topic | Questions |
| --- | --- |
| Processing basis | Does the activity have an appropriate basis, accurately identified for the data type and purpose? |
| Transparency | What have individuals been or will they be clearly informed about regarding data, purposes, recipients, and retention? |
| Purpose limitation | Is data reused for profiling, advertising, or monitoring beyond the original purpose? |
| Consent/choice | Where consent is required, is the choice genuine, specific, changeable, and withdrawable per law? |
| Right of access | Can relevant data be located and provided to the right person within the right scope? |
| Right to rectification | How is inaccurate data corrected at the source and synchronized destinations? |
| Right to erasure/restriction | How are copies, backups, partners, and legitimate retention exceptions handled? |
| Complaints/objections | Is there an appropriate contact point, resolution channel, and request documentation? |
| Automated decisions | If the system produces conclusions affecting individuals, are explanation, review, intervention, or appeal provided per obligations? |

For multi-country operations, the same processing flow may be subject to different obligations. The DPIA/PIA must state the **legal scope, currently effective requirement sources, and confirming party**, rather than applying a generic template without verification.

In Vietnam, organizations need to verify current regulations on personal data processing impact assessments and related obligations at the time of deployment. Do not infer that a DPIA template from another legal system automatically satisfies all requirements in Vietnam.

## 11. How Are Privacy Risks Identified?

To assess accurately, distinguish four layers:

1. **Processing activity:** what does the organization do with the data?
2. **Threat source or condition:** overly broad permissions, overly granular data, inference models, partners, authorization bugs, indefinite retention...
3. **Impact scenario:** specific unauthorized behavior, access, disclosure, inference, or processing beyond purpose that could occur.
4. **Consequences for individuals:** fraud, loss of control, discrimination, being tracked, exposure of private life, loss of service, financial harm...

Weak phrasing example: "There is a risk of data breach due to poor security."

Clearer example:

> When a multi-tenant API only authenticates the session without checking record ownership, a tenant A user can read tenant B delivery addresses by changing the ID in the URL, leading to exposure of recipients' locations and contact details, creating harassment or fraud risks.

A clear statement helps tie together **specific safeguards, testing methods, and accountable owners**. Do not merely fill in "risk: high; solution: encryption" without stating which scenario encryption prevents.

### Common Impact Categories

- Loss of confidentiality: exposure of email, identifiers, account numbers, location, or sensitive data.
- Loss of integrity: inaccurate information leading to adverse decisions, erroneous deletion, or unauthorized updates.
- Loss of availability: necessary data becomes unusable, affecting care, services, or entitlements.
- Surveillance and tracking: linking activities, locations, or behaviors long-term beyond expectations.
- Re-identification and inference: combining multiple fields or sources to deduce individuals/sensitive attributes.
- Unfair decisions: classification, scoring, or service denial causing adverse impact without appropriate explanation.
- Loss of control: inability to change choices, withdraw consent, access, correct, or delete data per rights.
- Secondary harm: impersonation, fraud, lost opportunities, danger to personal safety, reputational damage.

**Not all harms come from hackers.** A system functioning exactly as designed yet collecting continuously and sharing broadly can still pose severe privacy risks.

## 12. Assessing Risk: Likelihood, Impact, and Uncertainty

Many organizations use a **likelihood × impact severity** matrix to prioritize treatment. Qualitative scales may be used:

| Likelihood | Reference Interpretation |
| --- | --- |
| Low | Occurs only under rare conditions with reliable controls in place |
| Medium | Realistic path to occurrence exists; controls or detection remain limited |
| High | Likely to occur frequently, large exposure surface, or real-world signals already exist |

| Impact Severity | Reference Interpretation |
| --- | --- |
| Low | Limited, short-term impact, easily remediated, not involving highly sensitive data |
| Medium | May cause individuals to lose control over information, experience nuisance, service impact, or notable disadvantage |
| High | Likely to lead to financial loss, discrimination, personal safety loss, long-term or hard-to-remediate impact |

A simple prioritization table:

| Likelihood \ Impact | Low | Medium | High |
| --- | --- | --- | --- |
| Low | Low | Low/Medium | Medium/High |
| Medium | Low/Medium | Medium | High |
| High | Medium | High | High |

This table only supports **internal governance**. Levels and treatment thresholds must be agreed upon by the organization and mapped against appropriate legal criteria. A risk with very severe consequences should not be downplayed merely because no similar incident occurred in the past.

### Impact and Likelihood Must Be Considered in Context

- **Scale:** number of individuals, number of fields, event volume, breadth of sharing.
- **Sensitivity:** medical records, official IDs, location history, or easily inferred data.
- **Duration:** retained for minutes or years, can tracking continue into the future?
- **Affected groups:** children, employees, groups at high risk of harm.
- **Linkability:** can records be joined with accounts, public data, or partner data?
- **Access audience:** who has viewing rights, are there unauthorized groups capable of reaching it?
- **Reversibility:** can data subjects correct/delete data, contest conclusions, or mitigate harm?
- **Evidence and uncertainty:** tested in practice or merely a vendor assumption?

The assessment must state **confidence level**, especially if user counts, recipient behavior, or control effectiveness remain unverified. "No risks found" does not equal "no risk exists" when the data map is incomplete.

## 13. Risk Register: Turning Findings into Action

A risk register prevents an assessment from becoming a long description with no concrete action.

| ID | Scenario and Consequence | Initial Risk | Proposed Measure | Owner | Residual Risk |
| --- | --- | --- | --- | --- | --- |
| R-01 | SDK sends URLs containing customer IDs to partner, enabling behavioral linkage | High | Strip sensitive parameters, minimize data at gateway, inspect network requests | Mobile lead | Medium if session identifiers remain |
| R-02 | Reporting API allows downloading another tenant's orders, exposing addresses | High | Enforce server-side owner/tenant checks, test BOLA/IDOR, control export permissions | API lead | Low after passing tests |
| R-03 | Storing continuous location history outside delivery hours, creating surveillance risk | High | Collect only during active tasks, limit precision and retention | Product owner | Medium |
| R-04 | Unable to delete data shared with vendor following a valid request | High | DPA/deletion workflow, data-rights API support, audit confirmation | Vendor manager | Undetermined until vendor confirms |
| R-05 | Support staff view full logs containing IDs and emails | Medium/High | Redact at source, RBAC/ABAC and JIT, audit | Security owner | Low/Medium depending on effectiveness |

Levels are illustrative only; residual risk cannot be rated "low" if the measure is still in the backlog. Statuses must distinguish **proposed**, **implemented**, and **verified**.

A useful record should also include: trigger conditions, uncertainty level, supporting evidence, decision on residual risk, approving authority, deadline, test results, re-assessment date, and linked work tickets.

## 14. Mitigation Measures: Selecting by Root Cause

No single measure solves every risk. Prioritize changing purposes and data at the source where possible, then apply appropriate technical/organizational controls.

### 14.1. Data and Purpose Minimization

- Drop unnecessary fields; replace personal data with aggregated outputs when sufficient for the purpose.
- Capture location, photos, or behavioral data only when the task genuinely requires it.
- Reduce precision of timestamps, coordinates, and information categories where reasonable.
- Separate product analytics events from data used for advertising or fraud prevention.
- Do not retain data "just in case for the future" without a specific purpose.

### 14.2. Access and Sharing Controls

- Enforce authorization by **record**, **field**, **tenant**, purpose, and context.
- Grant access only to services that genuinely need raw values.
- Use scoped tokenization/pseudonymization where useful, without treating them as absolute anonymization.
- Apply MFA, least privilege, just-in-time access, and auditing for sensitive operations.
- Contracts with processors must define data scope, purpose, retention, subprocessors, and data-rights support requirements.

### 14.3. Technical Protections

- Appropriate encryption in transit/at rest with separated key management.
- Strip sensitive data from logs, traces, crash reports, URLs, and headers.
- Restrict batch jobs, queries, exports, and access to secondary data stores.
- Design TTLs and data deletion across caches, backups, outboxes, devices, and analytics stores.
- Conduct authorization testing, scoped penetration testing, and incident monitoring.

### 14.4. Subject Choice, Explanation, and Control

- Clear, understandable notices on data, purposes, retention, and recipients.
- Where consent is needed, design consent and withdrawal mechanisms that take real technical effect.
- Provide tools to access, rectify, erase/restrict, or object per applicable rights.
- Provide explanation, human review, or appeal mechanisms for automated decisions where required.
- Avoid designs forcing individuals to unnecessarily give up privacy to use a basic function, in contexts where such conditions are inappropriate.

**Measures must address the actual harm pathway.** For example, database encryption does not prevent an authorized partner from using data for purposes beyond the agreement. That issue requires reducing sharing, purpose binding, recipient controls, and governance enforcement.

## 15. Residual Risk and Acceptance Decisions

**Residual risk** is the risk remaining after relevant mitigation measures have been applied and verified. If measures are incomplete, the assessment should record a provisional status and not downgrade the risk as if controls were already effective.

Example:

- Initially, location data was collected continuously, stored for 365 days, and accessible by many teams.
- The new design collects only during delivery trips, uses appropriate coordinate granularity, retains for a defined period, and restricts viewer roles.
- Tracking risk decreases but is not zero if routes can still be linked to identity or administrators can query history.

The report must state clearly **what risks remain, why they cannot be eliminated, and who accepts them on what basis**. Do not use an approval signature to make a non-compliant activity permissible.

### When Risks Remain Unresolved

Several options may be needed:

1. **Revise the design:** drop fields, change algorithms, limit recipients or functionality.
2. **Reduce scope:** pilot with aggregated data, limited volume, or short duration where permitted.
3. **Add controls:** perform testing, re-validate permissions, revoke partner access.
4. **Halt or postpone deployment:** when lacking a processing basis, unable to meet obligations, or risk is unacceptable.
5. **Consult the competent authority prior to processing**, if applicable law requires it in circumstances of unmitigated high risk.

Organizational approval tiers, the role of privacy leads, and external consultation requirements depend on law and governance structure. Do not use an internal risk matrix to override legal obligations.

## 16. Who Is Responsible for Execution and Approval?

| Role | Typical Responsibilities |
| --- | --- |
| Product owner / proposing unit | Describe purpose, needs, scope, alternatives; responsible for implementing design changes |
| Data owner / process owner | Confirm data flows, processing purposes, access rights, retention, and sharing |
| Privacy / DPO or data protection lead | Advise on methodology, identify impacts, check rights and obligations, track recommendations |
| Security / architecture | Threat analysis, security design, control evidence, and testing |
| Engineering / SRE | Describe actual system behavior, implement controls, provide tests and operational docs |
| Legal / compliance | Confirm legal scope, processing basis, notices, contracts, and consultation/reporting duties |
| Vendor management / procurement | Verify processors, subprocessors, data transfers, and partner safeguards |
| Subject or affected group representatives | Provide input on expectations, notice clarity, and real-world impacts where appropriate |
| Approving authority | Review residual risk, open conditions, decide on deployment or postponement |

Having privacy team consultation **does not automatically shift all responsibility away from the party accountable for the processing activity**. Specific assignment models and legal obligations must be determined by law and organizational roles.

### Consulting Data Subjects

Input from users/employees or their representatives can uncover impacts that engineers overlook, such as fear of surveillance, difficulty understanding consent withdrawal, or disadvantage from scoring systems. Consultation must suit the processing type, confidentiality, and legal obligations, and does not mean defaulting to disclosing sensitive internal configurations.

## 17. End-to-End Example: PIA/DPIA for Delivery Location Tracking

### 17.1. Initial Proposal

A business wants to optimize delivery routes and provide ETAs to customers. The product team proposes:

- The app sends precise coordinates every 10 seconds.
- Collect continuously, including outside work shifts.
- Retain 12 months of history for productivity analysis.
- Share full history with a technology partner.
- Allow managers company-wide to search every employee's history.

These parameters are **a hypothetical scenario only**, used to evaluate necessity, proportionality, and privacy.

### 17.2. Screening

Notable indicators: continuous monitoring, precise location, employee data, long-term retention, third-party sharing, and potential inference of personal habits. A detailed assessment should be conducted and obligations checked under applicable law/industry regulations.

### 17.3. Describing Purposes and Flows

Assumed valid purposes are calculating ETAs, route assignment, and investigating delivery discrepancies when needed. Parties: delivery personnel, app, location API, ETA service, operations dashboard, and routing vendor. It is necessary to determine who decides purposes and whether the vendor may use data for its own purposes.

### 17.4. Assessing Necessity and Alternatives

| Component | Initial Proposal | Less Intrusive Alternative |
| --- | --- | --- |
| Collection timing | 24/7 | Only when accepting and executing a delivery trip, with clear status |
| Precision | Highest coordinate precision at all times | Precision suited for ETA/routing needs; coarsened where appropriate |
| Frequency | Every 10 seconds | By event, distance, state change, or verified sufficient interval |
| Data retention | 12 months detailed history | Short detailed retention per purpose, aggregate needed metrics |
| Manager access | All manager tiers view all routes | Role-based by shift, team, task, and inspection reason |
| Vendor sharing | Full history, all employees | Only fields and time window needed for routing, usage-limiting contract |

Alternatives must be tested for business effectiveness; do not pick retention numbers or frequencies from habit without evidence.

### 17.5. Selected Risks

- **Off-hours surveillance risk:** continuous coordinate capture can infer home addresses, social venues, and personal routines.
- **Manager privilege abuse risk:** broad access lets individuals look up personal history unrelated to tasks.
- **Third-party risk:** vendor might retain data long-term or use it for other analytics.
- **Leakage risk:** if on-device database/cache or API is accessed without authorization, location history could endanger individuals.
- **Accuracy risk:** inaccurate positioning could lead to flawed productivity scores or wrongful disciplinary action if used in HR decisions.

### 17.6. Safeguards and Decision

Revised design: collect only when task is active for defined purposes, limit precision and stored data, scope permissions by team/shift, audit access, contract vendor restrictions, maintain transparency with workers, and test off-shift collection cutoff. If data is used for HR evaluation, purpose and fairness must be assessed separately.

A **sample DPIA/PIA outcome** could be "not approved until off-hours cutoff mechanisms and vendor contract terms are implemented and verified." This decision is conditional and reasoned; not simply "high risk but signed off."

## 18. Another Example: Behavioral Analytics with Tracking Pixels and Fingerprinting

An e-commerce website wants to boost conversions and proposes placing third-party pixels across all pages and using fingerprinting to identify users when they block cookies.

From a DPIA/PIA perspective:

1. **Purpose:** measure conversion rates, which does not by default require long-term identity tracking.
2. **Collection:** pixels can send IP, URL, timestamp, device metadata, and linkage IDs. Fingerprinting can infer the same device across sessions.
3. **Impact:** reduced control, behavioral linkage, sensitive data inferred from viewed pages; potential tracking after users opt out of advertising purposes.
4. **Alternatives:** aggregated analytics, low-data attribution, stripping URL/referrer details, avoiding fingerprinting to bypass user choice.
5. **Controls:** apply appropriate legal mechanisms per purpose, block integration prior to permission conditions, inspect client scripts/network/server-side flows, provide consent withdrawal and deletion workflows within applicable scope.
6. **Partners:** identify actual fields sent, partner purposes and subprocessors, retention periods, and secondary usage rights.
7. **Residual risk:** examine whether personal information linkage and exposure of sensitive behaviors remain possible.

Saying "we hashed the email so it is no longer personal data" is insufficient. Hashed emails or stable fingerprints can still enable linking back to users, depending on method, purpose, and auxiliary data.

## 19. Outline Template for a DPIA/PIA Report

A report can be structured as follows:

```yaml
assessment:
  id: PIA-EXAMPLE-001
  title: "Assessment of app usage event analytics activity"
  status: draft
  owner: "Product owner"
  reviewer_roles:
    - privacy
    - security
    - legal
  version: "0.1"
  reviewed_on: null

  processing:
    purposes:
      - "Detect errors in checkout flow"
      - "Report order completion rate statistics"
    subject_groups:
      - "Application customers"
    data_categories:
      - "Interaction events"
      - "Scoped session reference ID"
    recipients:
      - "Authorized analytics team"
    retention_rule: "Unfinalized - to be defined by purpose"
    legal_basis: "Pending legal review"
    sources_and_flows: "Attach flow diagram and data inventory"

  screening:
    identified_triggers:
      - "Events can be linked within a session"
    detailed_assessment_required: true

  necessity:
    alternatives_evaluated:
      - "Aggregated reporting only"
      - "Retain minimal events for short duration"

  risks:
    - id: R-01
      scenario: "Events accidentally contain PII due to logging full URLs"
      initial_level: high
      controls:
        - "Event field allowlist"
        - "Filter sensitive query/referrer parameters"
        - "Network and log testing"
      control_owner: "Engineering lead"
      control_status: planned
      residual_level: undetermined

  decision:
    outcome: "Not yet approved for deployment"
    prerequisites:
      - "Confirm processing basis and retention duration"
      - "Test filtering/retention"
    approver: null
    next_review_trigger: "Adding partner or changing purpose"
```

This is a **conceptual illustrative template**, not an official legal form. Organizations must adapt it to laws, industry, project scope, and governance requirements. Note that `status: planned` on a control **must not be counted as having reduced risk** when deciding whether to allow deployment.

### Documents to Link

- Data flow diagrams and field inventories.
- API/event schema docs, SDK configs, and sharing architecture.
- Party role descriptions, data protection agreements, and subprocessors.
- Privacy notices, choice screens where applicable, and data subject rights procedures.
- Threat models, test reports, access review results.
- Retention, deletion, backup, and recovery policies.
- Risk register, decisions, approvals, and control completion evidence.

## 20. Integrating DPIA/PIA into the Software Development Lifecycle

DPIA/PIA is effective when connected to concrete work in design, development, and operations, rather than sitting outside the workflow.

| Phase | Integration Activity | Inspectable Evidence |
| --- | --- | --- |
| Feature idea | Screening and purpose definition | Screening sheet, owner, decision |
| Discovery | Align on fields, recipients, lifecycle | Data inventory and flow diagram |
| Design | Assess necessity and alternatives | Architectural decisions and data elimination choices |
| Build | Implement allowlists, auth, masking, TTL, choice controls | Pull requests, configs, tests |
| Testing | Prove controls work across all paths | API, mobile, browser, export, partner flow tests |
| Pre-deployment | Review residual risk and approval conditions | Sign-off decision, open items |
| Operations | Monitor, handle subject requests, check partners | Audits, metrics, deletion evidence, incident reviews |
| Change | Re-screening and update DPIA/PIA as needed | Assessment versioning, changelog |

### Tying into PRs or Change Requests

An engineering review checklist can ask:

- Does the PR add personal data fields, SDKs, logs, partners, or new retention?
- Does response visibility expand to any role/tenant?
- Does it add behavioral, location, or new identifier linkage?
- Does deletion/retention cover new copies?
- Has a corresponding screening or re-assessment decision been made?
- If the change increases risk, who owns the measures and release conditions?

Not every minor change requires a brand-new DPIA; however, rules must exist on **when to re-assess**. If a small change adds a recipient or sensitive purpose, it can carry greater impact than many routine technical changes.

## 21. Monitoring and Re-Assessing After Deployment

A DPIA/PIA reflects understanding at the time it was performed. Systems, recipients, and risks evolve. Define re-assessment triggers:

- Adding data types, purposes, sources, or subject groups.
- Adding SDKs, vendors, partners, or recipients.
- Increasing frequency, precision, retention duration, or access scope.
- Transferring data to another country/region or changing legal conditions.
- Adding profiling, scoring, or automated decision-making.
- Discovering incidents, complaints, unexpected behavior, vulnerabilities, or new risk assessments.
- Evidence showing controls fail to operate (e.g., consent withdrawn yet server still emits events).
- Deletion/backup/restore test results differing from assumptions.

### Reviewing Control Effectiveness

| Planned Control | Verification Method |
| --- | --- |
| Do not send sensitive data to analytics | Inspect network payloads and server-side events on test data |
| Read only records belonging to the right tenant | Cross-tenant/cross-user testing, backend policy review |
| Consent withdrawal takes effect | Pre/post-withdrawal testing across scripts, SDKs, and forwarding APIs |
| Expired data is deleted | Verify TTLs, cleanup jobs, backups, caches, and partners where applicable |
| Access permissions are restricted | Test role, field, purpose, export, and audit controls |
| Vendor fulfills deletion requests | Run test workflow, obtain confirmation and decision logs |
| Automated outcomes do not cause systemic errors | Evaluate accuracy, error rates by group, appropriate appeal channels |

Re-assessment must have an **owner and risk/change-based triggers**. Do not merely schedule "once a year" and ignore major changes occurring right after a review.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Doing a PIA after deployment is complete | Hard to change architecture, assessment becomes paperwork | Screen from ideation and design phases |
| Checking only encryption, firewalls, and pentests | Misses excessive tracking, choice, and linkability | Assess risks from operating as designed as well |
| Treating consent obtained as sufficient | May still over-collect or share/retain inappropriately | Separately assess necessity, transparency, rights, and processing basis |
| Not mapping data to vendors/SDKs | Misses recipients, logs, and backups | Draw end-to-end flows, verify real payloads |
| Writing overly vague "risk of data loss" | Lacks concrete controls or tests | Describe scenario, cause, and consequence to individuals |
| Marking risk low when controls are only planned | Decisions rely on false assumptions | Separate planned, implemented, verified |
| Claiming tokenization equals anonymization | Linkage/re-identification remains possible | Assess token scope, mapping tables, and auxiliary data |
| Ignoring access/rectification/deletion rights | Produces a system unable to fulfill individual rights | Design data subject rights before deployment |
| Copying old reports without updating flows | Fails to reflect new purposes, tech, and partners | Version assessments, data, and evidence |
| One person writing and approving everything | Lack of challenge and conflict of duties | Assign accountable owner, reviewers, and authorized approver |
| Rating all data low risk because never hacked | Ignores sensitivity, surveillance, cumulative impact | Assess likelihood and consequences in context |
| Treating DPIA as an unconditional launch permit | Ignores residual risks/legal conditions | Record decisions, conditions, verification, and consultation duties if needed |

## 23. Practical Checklist for DPIA/PIA Practitioners

**Scoping and Purpose**

- [ ] Specific processing activity description, owner, and business objective exist.
- [ ] Processing basis, applicable legal conditions, and assessment duties identified.
- [ ] Screening recorded with rationale for needing/not needing detailed assessment.
- [ ] Subject groups, vulnerable groups, and scale identified.
- [ ] Data, systems, recipients, retention periods, and deletion flows clearly documented.

**Assessing Necessity and Impact**

- [ ] Alternatives with less data, fewer identifiers, and less linkage considered.
- [ ] Purpose, proportionality, and transparency checked.
- [ ] Mechanisms to exercise subject rights and choices described where applicable.
- [ ] Both attack risks and risks from operating as designed recorded.
- [ ] Risks described by scenario, consequences to individuals, and uncertainty level.
- [ ] Consistent likelihood/severity assessment method applied.

**Safeguards, Decisions, and Monitoring**

- [ ] Each risk has appropriate safeguards, an owner, and a verification method.
- [ ] Planned/implemented/verified statuses clearly separated.
- [ ] Residual risk assessed based on real-world evidence.
- [ ] Approval obtained per authority; consultation obligations addressed if applicable.
- [ ] Open conditions tied to deployment authorization.
- [ ] Monitoring, incident handling, and re-assessment triggers established.
- [ ] Reports, flow diagrams, decisions, and related docs version-controlled and access-restricted.

### Self-Check Questions

1. What impacts do both DPIA and PIA assess? Why is the title alone insufficient to prove legal compliance?
2. Does a feature capturing location only when a user enables navigation need the same assessment level as a 24/7 location-tracking system? What factors must be examined?
3. Why does passing security testing not prove that a processing activity respects privacy?
4. What differs between initial risk and residual risk? Can risk be lowered when a control is still in the backlog?
5. If a product replaces internal analytics with a third-party event SDK, which parts of the DPIA/PIA need updating?
6. Why can a stable token or fingerprint still constitute personal data?
7. If a user withdraws consent yet server-side events keep firing, what does that indicate about the design and assessment?
8. When a high risk cannot be mitigated, who must participate in the decision and what steps may be required under applicable law?

## 24. Conclusion

**A DPIA/PIA is a structured assessment methodology helping organizations understand how a data processing activity can affect individuals, test necessity and proportionality, choose mitigation measures, and make accountable decisions.** DPIA is typically tied to data protection requirements within specific legal frameworks; PIA is widely used for privacy impact assessments. Actual requirements must be determined from applicable laws and policies, not merely form names.

An assessment is valuable when it leads to better design: **collect less, limit purposes, inform transparently, control sharing and access, retain and delete appropriately, support data subject rights, state residual risks clearly, and verify in operations**. DPIA/PIA should start early, be updated upon change, and connect to real engineering work so Privacy by Design becomes part of the system.
