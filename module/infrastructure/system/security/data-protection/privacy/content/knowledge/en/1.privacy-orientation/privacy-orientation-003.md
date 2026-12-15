# Core Questions of a Privacy Program

## 1. Learning Objectives and Context

A **privacy program** is a set of decisions, processes, responsibilities, and controls ensuring that personal data is processed purposefully, transparently, and accountably throughout its lifecycle. The program does not end when an organization publishes a privacy policy: it must be present from feature proposals, form design, and vendor onboarding until data reaches the end of its utility and is deleted.

After this lesson, learners will be able to:

- Ask the right questions before collecting or using personal data.
- Identify the information, accountable owner, and evidence required to answer each question.
- Distinguish processing purposes, legal bases, consent, and information security controls.
- Examine the full data lifecycle: collection → use → sharing → retention → deletion.
- Recognize scenarios requiring **Privacy by Design**, privacy impact assessments (Privacy Impact Assessment, PIA; or Data Protection Impact Assessment, DPIA in specific regulatory frameworks), and mechanisms to handle data subject requests.

**Central question:** If an individual asks "Why does the organization keep my information, who can use it, and how can I control it?", can the organization provide an accurate answer consistent with actual systems and substantiate that answer with evidence?

Terms such as "data subject," "party deciding purposes/means of processing," and "party processing on instruction" may be named and defined differently across laws. This lesson provides a general practical framework; response timelines, processing bases, rights exceptions, cross-border transfers, and breach notification duties must be verified against regulations that actually apply to the organization.

## 2. Map of the 12 Core Questions

These questions are interconnected: changing the purpose of use can alter the legal basis, individual notice, choice controls, recipient agreements, and retention period.

| # | Question the organization must be able to answer | Typical output or evidence |
| --- | --- | --- |
| 1 | **Why** is data processed, for what specific benefit and purpose? | Purpose catalog and approval decisions |
| 2 | **What basis** authorizes each processing activity? | Legal basis assessment, choice/consent records where applicable |
| 3 | **Whose data, what type, from where** is being processed? | Data inventory, data dictionary, and data-flow diagrams |
| 4 | **How much collection is enough** to achieve the purpose? | Field-by-field justification, minimal collection defaults |
| 5 | **What do individuals know and control** about processing? | Clear notices, preference UI, and change logs |
| 6 | **Who has access and how is data protected** by design? | Access controls, default restrictions, tests, and logs |
| 7 | **To whom, where, and in what role** is data shared? | Recipient register, contracts, vendor/transfer assessments |
| 8 | **When is data no longer needed and how is it deleted**? | Retention schedule, deletion workflow, and deletion confirmation |
| 9 | **How do data subjects exercise their rights**? | Intake, verification, execution, response, and audit trail workflow |
| 10 | **What are the risks to individuals and are they acceptable**? | PIA/DPIA, mitigations, residual risk approvals |
| 11 | **If an incident occurs, who does what and when**? | Response plan, incident records, notification decisions |
| 12 | **Who is accountable and how do we know the program works**? | Role assignments, change reviews, audits, metrics, accountability records |

Four cross-cutting pillars are **purpose**, **individual rights**, **controls across the data lifecycle**, and **evidence of accountability**. An answer that exists only on paper but is not enforced in product or operational workflows remains a privacy gap.

## 3. Question 1: Why Are We Processing Data?

**Purposes must be specific, predefined, and explainable.** "Improving the experience" is too broad a statement without specifying which activity needs which data. Instead, split into verifiable purposes:

- Create accounts and authenticate learners.
- Save progress so learners can resume an ongoing lesson.
- Recommend next lessons based on learning progress, if that feature is implemented.
- Send transactional or critical account notifications.
- Send marketing content, if supported by an appropriate basis and choice.
- Analyze usage metrics at the necessary level to fix bugs or improve features.

Each purpose must answer **who benefits**, **what data is needed**, **what processing actually occurs**, **what outcome is expected**, and **end conditions**. If two activities use the same data field for different purposes, evaluate them separately. Providing an email to log in does not automatically permit using that email for marketing or selling to partners.

A useful purpose statement template:

> "To allow learners to view progress across devices, the system stores account identifier, lesson ID, and completion status; only the learning service and authorized personnel can use this data; data is kept according to the published retention policy."

**Review triggers:** overly vague purposes, fields untied to a defined need, or plans to "collect first, figure out uses later."

## 4. Question 2: What Basis Permits the Processing Activity?

A useful purpose alone is insufficient to conclude processing is permitted. Accountable owners must identify the **legal basis appropriate to each activity and applicable law**, accompanying conditions, and evidence meeting those conditions.

Depending on the legal framework, bases may relate to valid consent, contract performance, legal obligation, legitimate interest, or other grounds. **No single list of bases automatically applies identically across all jurisdictions**; nor should "consent" be defaulted to for every activity.

If consent is the required condition, verify:

1. Individuals receive sufficiently clear information to make a choice.
2. The choice is voluntary, specific per purpose, and demonstrable.
3. The system records the choice (purpose, timestamp, notice version, collection method).
4. Changing or withdrawing consent is enforced across relevant systems as legally required.
5. Data is no longer used for the consent-dependent purpose once that basis ends.

For example, evaluate separately: minimal data for login; data for lesson recommendations; data for sending ads. A user declining personalized recommendations does not mean the organization must disable login, which relies on a different purpose and processing basis.

**Verification question:** If asked why processing each data category is permitted, can the organization state the exact activity, basis, and supporting record?

## 5. Question 3: What Data, Whose, From Where, and Where Does It Go?

You cannot protect data the organization does not know it holds. The first step is building a **map of processing activities** and a **data inventory**, covering replicas, export files, analytics warehouses, logs, and vendors.

Personal data is not only full names or phone numbers. A learner ID, IP address, device identifier, activity history, or combined attribute set can also identify an individual directly or indirectly depending on context. **Pseudonymization** reduces linkability when well controlled, yet does not automatically render data anonymous. **Anonymization** requires assessing practical re-identification likelihood.

For each dataset, record at minimum:

| Inventory field | Accompanying question | Online learning platform example |
| --- | --- | --- |
| Data subjects | Who does the data relate to? | Learners with accounts |
| Data categories | Identifiers, contact, behavioral, or sensitive? | Email, account ID, progress |
| Data source | Provided directly or inferred/received from third parties? | Registration form, lesson completion events |
| Purpose/basis | Why does it exist and on what basis is it processed? | Maintain account, display progress |
| Storage systems | Where do primary copies and backups live? | Product database, backup copies |
| Recipients/accessors | Who accesses or receives it? | Application service, leased infrastructure |
| Processing region | In which country is data stored/received? | Per actual storage configuration |
| Retention period | When is deletion reviewed and how? | Per approved retention schedule |
| Accountable owner | Who updates info when changes occur? | Product owner with privacy contact |

A minimal data-flow diagram:

~~~mermaid
flowchart LR
    A[Learner] -->|Register and use| B[Learning app]
    B --> C[(Account store)]
    B --> D[(Progress store)]
    B -->|Necessary events| E[Product analytics]
    C --> F[Rights fulfillment workflow]
    D --> F
    E --> F
    C --> G[Retention and deletion workflow]
    D --> G
    E --> G
~~~

The diagram must be expanded per real deployment: external APIs, email services, caches, log stores, backups, reports, and cross-border transfer flows if any. An overlooked system is often why deletion or access-restriction requests fail to execute completely.

## 6. Question 4: How Much Do We Actually Need to Collect?

**Data minimization** requires that all data collected, used, and retained is relevant and proportionate to the purpose. The question is not just "is it used?", but also "can the same outcome be achieved with less data?"

Example for a learning progress tracking feature:

| Proposed data | Needed to track learning progress? | Illustrative decision |
| --- | --- | --- |
| Account ID | Needed to link progress to learner | Use |
| Lesson ID and completion status | Needed to restore learning state | Use |
| Full date of birth | Does not directly serve this feature | Do not collect for this purpose |
| Continuous GPS location | Does not directly serve this feature | Do not collect |
| All keystroke events | Not needed to know a lesson was completed | Do not collect |

Common minimization techniques include: collecting just-in-time when needed; using age bands instead of full date of birth when only grouping is required; aggregating metrics instead of storing identifier-linked events; limiting log fields; truncating data; setting Time-To-Live (TTL) on temporary data; and designing features with minimal default data scope.

**Counterfactual test:** If a data field is removed, which feature genuinely stops working? Justify with concrete business requirements rather than speculation.

## 7. Question 5: How Are Individuals Informed and Given Choices?

Transparency means individuals understand essential factors **before or at the appropriate time of collection/processing**, rather than only in a long policy buried in the footer.

A privacy notice may need to present, depending on legal context:

- The organization or responsible party; purposes and categories of processed data.
- Corresponding processing bases or conditions.
- Categories of recipients, sharing, or transfers where applicable.
- Retention period or criteria used to determine duration.
- Exercisable rights, how to submit requests, and contact points.
- Practical consequences of not providing optional information.
- How to change preferences, object, or withdraw consent where applicable.

Apply contextual notices (*just-in-time notice*): when a user turns on personalized learning recommendations, the screen explains specifically which progress data is used and how to turn it off. For an optional field, label it clearly as "optional" and explain the effect of skipping it. Avoid misleading UI designs or making refusal unreasonably harder than acceptance.

**Example copy improvement:**

- Vague: "We collect information to improve service quality."
- Specific: "When you turn on learning recommendations, we use your completed lessons and selected topics to suggest the next lesson. You can turn recommendations off anytime in settings."

Explanations are only credible when corresponding settings genuinely alter data processing flows on the backend.

## 8. Question 6: Are Privacy by Design and Privacy by Default Built In?

**Privacy by Design** embeds privacy requirements into needs definition, architecture, implementation, testing, release, and operations. **Privacy by Default** means initial configurations process only data necessary for permitted purposes, aligned with applicable rules and disclosed expectations.

Each stage has concrete questions:

| Stage | Design question | Suggested implementation |
| --- | --- | --- |
| Ideation | Does the feature need personal data? | Explore non-identifying or aggregated solutions |
| Specification | Which purposes and minimal field set? | Write data requirements alongside product requirements |
| Design | Can identifiers be separated from processing content? | Table separation, controlled pseudonymization |
| Development | Where are access rights and retention enforced? | Role/purpose-based authorization, TTL, and deletion flows |
| Testing | If the user toggles off a choice, does processing stop? | Test consent and revocation flows |
| Operations | Who sees anomalies, who updates when purposes change? | Audit logs, monitoring, and change review workflows |

Related technical controls include appropriate encryption in transit/at rest, least-privilege access, strong admin authentication, separating dev environments from production data, curbing sensitive info in logs, key management, access monitoring, and backup policies. These reduce risk, yet **strong security does not replace valid purpose, transparency, or individual rights**.

Example: a system encrypting all location data still has a privacy problem if it tracks location continuously when the learning app does not need location.

## 9. Question 7: Who Do We Share Data With and Do We Control It?

Before integrating a partner, SDK, or cloud service, determine:

1. **Roles:** do the organization and recipient independently decide purposes, or does the recipient process strictly on instruction? Actual classification depends on real processing activities, not just labels in a contract.
2. **Scope:** which fields does the recipient need, for what purpose, and for how long?
3. **Processing channels:** from which locations is data transmitted, stored, and accessed? Are sub-processors involved?
4. **Commitments and controls:** contracts, purpose limits, security, access control, data deletion/return, rights and incident support, sub-processor vetting.
5. **Cross-border transfers:** do notification, assessment, safeguard, or special procedural duties arise under applicable law?

For example, integrating an event analytics tool may automatically send user IDs, IP addresses, device metadata, and click histories outside the app. Therefore, inspect **actual payloads**, SDK configurations, retention windows, vendor purposes, and user choices. Do not rely solely on field names in vendor marketing brochures.

A vendor assessment record should link to the **active contract**, **data-flow list**, **sub-processors**, **safeguards**, and **monitoring owner**. Upon offboarding, track data return/deletion and justified retention exceptions.

## 10. Question 8: How Long Do We Keep Data, How Do We Delete It, and How Do We Prove It?

A privacy program needs a **retention schedule by data category and purpose**. "Keep indefinitely in case needed" is not a valid justification. Conversely, not every deletion request equates to immediately erasing every record: verify mandatory retention duties, legal disputes, or other statutory exceptions and communicate outcomes transparently.

A retention/deletion workflow can include:

1. Define the retention start trigger: record creation, transaction completion, account closure, or other event.
2. Specify duration or decision criteria per reviewed purposes and legal obligations.
3. Map storage locations: primary database, replicas, caches, search indexes, logs, reports, partners, and backups.
4. Apply deletion, assessed anonymization, or restricted processing where appropriate.
5. Record execution timestamps, processed systems, exceptions, and result verification.
6. Audit periodically to detect "orphan" stores or out-of-policy copies.

**Distinguish three actions:**

- *Stop using:* data may still exist; one processing purpose is turned off.
- *Hide from UI:* the user no longer sees it, yet data may remain in the system.
- *Delete data:* remove from active processing systems via a defined workflow; must address replica and backup handling.

For immutable backups or fixed-cycle expiration, define restore limits, automatic purge timing, and mechanisms preventing deleted data from being inadvertently reintroduced into active processing upon restore. Never promise "deleted from all copies immediately" unless architecture proves it possible.

## 11. Question 9: How Does an Individual Exercise Their Rights?

Depending on applicable law and processing context, individuals may have rights to be informed, access, receive copies, rectify, erase, restrict processing, object, withdraw consent, or other rights. Rights **are not always absolute or subject to identical resolution timelines**.

A rights execution workflow typically follows these steps:

~~~mermaid
flowchart TD
    A[Receive request] --> B[Classify right and scope]
    B --> C[Proportionate identity verification]
    C --> D[Look up relevant systems and recipients]
    D --> E{Exceptions or conflicting obligations?}
    E -->|No| F[Execute request]
    E -->|Yes| G[Assess and document basis]
    G --> H[Execute permitted portion or explain limits]
    F --> I[Respond and log evidence]
    H --> I
~~~

**Proportionate verification** means requesting only enough information to prevent disclosing data to unauthorized persons; do not demand ID card photos by default for every case. Requests may arrive through multiple channels; maintain a centralized tracker for status, owner, and legally applicable deadlines.

For example, when a learner requests account deletion, the handling team must check: account data, progress, identifying logs, email services, analytics platforms, statutory retention duties, and notification mechanisms to relevant recipients. Deleting only the row in the accounts table while ignoring analytics copies fails to cover the lifecycle.

Each request should leave a minimal audit trail recording **date received, scope, verification steps, systems processed, exceptions, response, and completion timestamp**, while avoiding storing excessive sensitive content in support tickets.

## 12. Question 10: What Are the Risks to Individuals and When Is an Impact Assessment Needed?

Privacy assessments must view risk from the **impact on the data subject**, alongside organizational loss. Risks include exposure of personal status, discrimination, excessive surveillance, erroneous data-driven decisions, loss of control, reputational harm, or difficulty exercising rights.

An impact assessment (PIA/DPIA) typically examines:

- Planned processing activities, purposes, bases, data, technologies, and data flows.
- Necessity and proportionality between data and purpose.
- Affected individuals, especially children or vulnerable groups.
- Risks, likelihood, impact severity, and existing controls.
- Additional mitigations, accountable owners, residual risk, and go-live approval.

Example risk register for a lesson recommendation feature:

| Scenario | Impact on individual | Illustrative mitigation |
| --- | --- | --- |
| Collecting excessive interaction events | Learners tracked beyond understood purpose | Reduce event fields, limit retention duration |
| Staff viewing progress outside job duties | Exposure of learning outcomes | Role-based access controls, access logs |
| Recommendations inferring sensitive traits | Wrong assumptions or exposure of personal info | Restrict input variables, impact testing, opt-out toggle |
| SDK sharing data unexpectedly | Loss of control over data and recipients | Inspect payloads, restrict SDK, review contracts |

Internal scales can score **impact severity** and **likelihood** to prioritize risks, yet a number cannot replace describing real-world impact. Thresholds requiring a PIA/DPIA and approval gates depend on regulations and organizational policy. Activities such as systematic monitoring, large-scale processing, sensitive data, profiling, or automated decisions with significant impact signal the need for early review.

**Operational principle:** Assess before deployment or major change; do not wait for an incident to document. If residual risk remains unaddressed or unapproved under applicable procedures, escalate to authorized leadership rather than ignoring it.

## 13. Question 11: What Happens When Data Is Mishandled or an Incident Occurs?

A privacy program must coordinate with information security, legal, operations, customer support, and system owners. Incidents are not just external hacks: emailing wrong recipients, misconfiguring public sharing, keeping data past commitments, misusing purposes, or continuing tracking after opt-out can all create privacy issues.

Typical incident handling flow:

1. **Detect and contain:** immediately halt unauthorized access, sharing, or misuse; preserve necessary evidence.
2. **Scope:** which data, which individuals, which systems and vendors, and since when.
3. **Assess impact:** sensitivity, likelihood of misuse, risk to individuals, and remediability.
4. **Notification decision:** determine duties to notify authorities, individuals, or relevant parties; **timelines must be verified against applicable law**, never applying a generic one-size number.
5. **Recover and prevent recurrence:** fix configs/workflows, check side effects, monitor effectiveness.
6. **Document:** timeline, decisions, approvers, actions, evidence, and improvement lessons.

For instance, if a report listing learner emails is accidentally left at a public URL, disabling the link is necessary but insufficient. You must determine who may have accessed it, exposure duration, whether data was downloaded, impact severity, and required obligations.

## 14. Question 12: Who Is Accountable, How Is It Measured, and What Evidence Proves It?

Privacy cannot be delegated solely to one person "approving policies." Accountability is needed where decisions are made and where they are executed:

| Role | Typical responsibility |
| --- | --- |
| Product/business owner | Define purpose, rationale for data need, and change requirements |
| Engineering/architecture | Implement controls, permissions, deletion flows, and verifiability |
| Privacy/legal | Advise on applicable obligations, impact assessments, rights mechanisms, and notices |
| Information security | Ensure security controls and coordinate incident response |
| Vendor/procurement management | Track contracts, recipients, and processing conditions |
| Support/operations | Receive requests, route processing, and respond per workflow |
| Data steward | Maintain inventory, retention, and data metadata quality |

An operational program needs **decision owners**, **escalation criteria**, and **evidence**. For example, "completed training" does not replace evidence of who holds access; "having a deletion policy" does not replace logs showing deletion jobs succeeded.

Useful metrics to track:

| Metric | Proper interpretation |
| --- | --- |
| % of processing activities with documented owner, purpose, and basis | Inventory coverage; must verify currency |
| % of high-risk changes reviewed pre-release | Extent to which privacy is embedded in delivery workflows |
| % of data subject requests resolved within applicable deadlines | Rights execution effectiveness; requires response quality checks |
| % of scheduled deletion jobs succeeding | Effectiveness of retention and deletion controls |
| Number of unauthorized access findings remediated | Detection and remediation capability |
| % of vendors reviewed according to risk tier | Coverage of data-sharing controls |

Contextualize metrics: increased incident reports may reflect better detection channels; fewer rights requests do not automatically mean users are better protected. Combine metrics with record sampling and practical testing.

## 15. End-to-End Example: Implementing a "Recommend Next Lesson" Feature

**Hypothetical scenario:** An online learning platform wants to suggest content based on each learner's progress. The product team plans to store account ID, completed lessons, study timestamps, and interaction history; a third-party analytics library may receive events.

Walk through the 12 questions before writing code:

| Question | Answer to substantiate in the project |
| --- | --- |
| 1. Purpose | Recommend next lessons; do not silently expand to advertising |
| 2. Processing basis | Determine appropriate basis for personalization under applicable law; prepare choice controls if needed |
| 3. Data and flows | List events, identifiers, sources, stores, and SDKs receiving data |
| 4. Minimization | Prioritize completed lessons and topics; omit location and date of birth if unneeded |
| 5. Transparency | Explain upon enabling the feature what data is used and how to adjust |
| 6. Protective design | Appropriate defaults, access restrictions, event stream control, and testing opt-out |
| 7. Recipients | Check whether SDK receives user ID/IP and forwards to fourth parties |
| 8. Retention | Set duration for raw events and recommendation profiles; establish deletion schedule |
| 9. Rights execution | Export, update/delete data across product store, analytics, and relevant recipients |
| 10. Risks | Assess over-tracking, sensitive inferences, and progress exposure |
| 11. Incidents | Designate owner if events are misrouted or improperly shared |
| 12. Accountability | Record approvers, decisions, tests, contracts, and operational metrics |

Examples of design decisions before and after asking privacy questions:

| Initial approach | After privacy review |
| --- | --- |
| Log all behavior to "analyze later" | Collect only events serving the defined algorithm |
| Auto-send all events to SDK | Filter payload, configure permissions, and audit recipients |
| No log retention limit | Define retention by purpose and automate deletion |
| Turning off recommendations only hides UI | Halt underlying processing tied to that choice where law and basis require |
| Unclear who answers deletion requests | Assign owner, discovery path, and logged execution outcome |

There is no single design "right for every situation." The core point is **every choice is anchored to purpose, basis, risk, enforceability, and evidence**.

## 16. Integrating the 12 Questions into Workflows

A privacy program can plug into existing decision gates instead of creating a parallel approval chain disconnected from product delivery:

~~~mermaid
flowchart TD
    A[Idea or data processing change] --> B[Review purpose, basis, inventory]
    B --> C[Minimize data and map flows]
    C --> D{High risk or significant change?}
    D -->|Yes| E[PIA/DPIA and risk treatment]
    D -->|No| F[Design controls and notices]
    E --> F
    F --> G[Test rights, access, sharing, deletion]
    G --> H{Release criteria met?}
    H -->|Not yet| F
    H -->|Met| I[Deploy and archive records]
    I --> J[Monitor, handle rights, retention, incidents]
    J --> K{Purpose, data, or vendor changed?}
    K -->|Yes| B
    K -->|No| J
~~~

For a minor change, screening forms can be brief; for large-scale processing, sensitive data, or high impact, deeper evaluation is required. Regardless of scale, at minimum be able to answer: **what purpose, what data, who receives it, how long kept, who is accountable, and how individual requests are handled**.

### Feature Review Questionnaire

Product, engineering, and privacy teams can jointly complete a short sheet:

~~~text
Feature name and owner:
Data subjects involved:
Processing purposes (separated per purpose):
Reviewed processing basis/conditions:
Data and data sources genuinely needed:
Data that can be omitted or replaced with aggregated stats:
Storage systems, logs, backups, and recipients:
Notices/choices corresponding to each purpose:
Access controls, rights mechanisms, retention, and deletion:
Risks to individuals, mitigations, PIA/DPIA need:
Approver, records, and next review date:
~~~

This sheet is an input to design and rollout verification; it does not replace legal reviews or mandatory impact assessments.

## 17. Common Misunderstandings

| Misunderstanding | Accurate understanding |
| --- | --- |
| "Data is encrypted so privacy is fine." | Encryption reduces breach risk; purposes, bases, and individual rights are still required. |
| "We have a privacy policy so we can collect anything." | Policy must match actual operations; collection must still be necessary and grounded. |
| "User registration means consent to all uses." | Evaluate each purpose and consent requirements separately where applicable. |
| "Replacing names with random codes makes data anonymous." | If linkable back to individuals, data may still be personal data. |
| "Deleting from UI deletes everything." | Account for DBs, logs, caches, reports, backups, and recipients. |
| "Vendor is responsible so we are off the hook." | Accountability depends on roles and law; organizations must govern recipients within their obligations. |
| "PIA/DPIA is paperwork filled out after launch." | Impact assessments are most valuable before design lock-in and upon major changes. |
| "User requests deletion so all data must go instantly." | Scope, timelines, and exceptions must follow law; explain and process appropriately. |

## 18. Knowledge Self-Check

**Scenario A.** A product team adds a "date of birth" field to the registration form just because "we might analyze it later." Answer: what purpose needs date of birth, are there lower-data alternatives, what is the appropriate basis, and what is the retention period? Without answers, do not collect the field yet.

**Scenario B.** A new analytics SDK captures both IP addresses and user IDs even though integration docs only mention "lesson open counts." What should the team do? Inspect actual payloads; update the inventory, assess the recipient, purpose, basis, notice, retention, and controls before rollout.

**Scenario C.** A learner opts out of personalized recommendations. What needs verification? Check whether processing continues in the app, queues, analytics store, or vendor; verify mechanisms and grounds for retaining/deleting generated data; log execution evidence and respond.

**Scenario D.** Operations reports account deletion complete, yet an identifying record remains in a dashboard. What is the key takeaway? Deletion requests must follow the full data-flow map; a "deleted" status is credible only after checking dependent systems and valid exceptions.

Before moving to the next lesson, try writing a short user-facing explanation for a feature you know, stating **why it is collected, what is collected, who it is shared with, how long it is kept, and how to exercise rights**. If you cannot write it clearly yet, that signals a need to clarify the design or processing workflow.

## 19. Key Takeaways

A strong privacy program answers the 12 questions with **concrete decisions, enforceable controls, and auditable evidence**. Asking questions upfront curtails over-collection, prevents purpose misuse, makes individual rights work reliably, and lowers remediation costs in production.
