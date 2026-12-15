# Avoiding Unfounded Legal Claims

> **Chapter:** Lawful Basis for Processing  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification, data minimization, transparent notices, and exercising data subject rights to sharing governance, retention, deletion, and privacy impact assessment.

## Learning Objectives

After this lesson, learners will be able to:

1. Recognize a **legal claim about personal data processing** and distinguish it from technical descriptions, design intent, test results, and verified compliance decisions.
2. Explain why a **valid lawful basis** must be determined by activity, purpose, data subjects, applicable legal scope, and actual facts—never inferred from system encryption or a consent checkbox.
3. Spot absolute or unsubstantiated statements regarding consent, data subject rights, anonymization, third-party sharing, retention/deletion, and impact assessment duties.
4. Build an **evidence record for a claim**: assertion content, scope, requirement source, implementation evidence, accountable owner, limits, and review timing.
5. Rewrite risky statements into **specific, truthful, verifiable** phrasing, avoiding promising what the system or organization has not yet met.
6. Integrate legal-claim review into product design, Privacy by Design, purpose changes, and release workflows.

## 1. Opening Scenario: The Feature Runs Well, Yet the Pitch May Be Wrong

An online learning platform prepares to launch a lesson-recommendation feature using interaction history. Engineering confirms:

- Data travels over HTTPS.
- Only certain internal accounts may call the analytics API.
- The system includes a toggle to turn recommendations on/off.
- The primary database has a profile deletion job.

From those findings, the product brochure writes:

> "Our system fully complies with all personal data regulations. Data is processed only when the learner consents, is always anonymized, is never shared with third parties, and is permanently deleted immediately upon closing the account."

This is a chain of **unproven claims**. Each clause needs separate checking:

| Claim | What Engineering Knows | What Still Needs Verification |
| --- | --- | --- |
| "Fully complies with all regulations" | HTTPS and API authorization exist | Which regulations apply? Were all relevant duties evaluated and met? |
| "Processed only upon consent" | There is a recommendation toggle | What basis covers login, logging, or delivering lessons? How is consent collected? |
| "Always anonymized" | Reports omit names | Can source data, account IDs, IPs, cookies, or event records link back to an individual? |
| "Never shared with third parties" | Primary API is internal-only | Do hosting, email, analytics, crash-reporting vendors, or subprocessors receive data? |
| "Deleted permanently immediately" | Primary DB has a delete function | How are caches, queues, reports, logs, backups, recipient-held data, and retention exceptions handled? |

**Takeaway:** Promises in products, contracts, internal docs, and privacy policies are also decisions affecting people. An inaccurate statement can mislead users about their choices or data usage scope, even when the app has zero security bugs.

## 2. What Is a Legal Claim?

In this lesson, a **legal claim** is a statement asserting that a processing activity, system, policy, or organization is **permitted**, **mandated**, **compliant**, **exempt**, or **not subject** to a particular legal requirement.

Examples:

- "We have a legal basis to use learning history for advertising."
- "Users must consent to all analytics activities."
- "Deletion requests are always completed within exactly 24 hours."
- "The system does not need a privacy impact assessment."
- "After hashing emails, data is no longer within scope of personal data protection."

These statements cannot be verified simply by running a test suite or reading a snippet of code. They require **identifying the legal framework and factual conditions**, then reconciling against live processing.

### 2.1. Four Statement Types Frequently Conflated

| Statement Type | Example | Appropriate Evidence |
| --- | --- | --- |
| **Technical description** | "The API checks access rights per account." | Config, code, test results, operational logs |
| **Actual operational description** | "The system sends lesson completion events to the analytics service." | Data flow map, SDK config, live requests, vendor contracts |
| **Operational commitment** | "Operations handles deletion requests per published process." | SOPs, ownership, internal SLAs, execution logs, exception handling |
| **Legal conclusion** | "Sending those events has a valid processing basis within applicable scope." | Review of effective rules, concrete activity and purpose, evidence conditions are met, confirmation by authorized authority |

Different types of evidence support one another yet **do not substitute for one another**. Encryption test results cannot make an advertising activity lawful; well-drafted legal memos do not prove an SDK actually behaves as described.

### 2.2. Do Not Turn Design Intent into Present Fact

Compare:

- **Goal:** "Team plans to keep raw events only for the approved period."
- **Requirement:** "System must delete raw events on the defined schedule."
- **Implementation:** "Configured retention on topic A and store B."
- **Verification:** "Check on date X confirmed test data was processed per config in those two places."
- **Overbroad conclusion:** "All data has been permanently deleted everywhere."

The first four statements have clear scope; the final statement **cannot be inferred** from the evidence above.

## 3. What Makes a Ground Solid Enough to Make a Statement?

A privacy assertion typically requires evaluation across **five layers**.

### Layer 1 — Legal Framework and Applicability Scope

Determine:

- Which regulations may apply to the activity, organization, and involved individuals?
- What are the territorial scope, entity type, data subject scope, and effective timeframe?
- Are sector-specific rules, contracts, or other obligations involved?
- Are there legal amendments, guiding instruments, transition rules, or exemptions to examine?

Never conclude "the law where servers are hosted is the only applicable law" or "every organization worldwide follows the same ruleset." **Applicability is an issue to verify**, not inferred from a deployment region config field.

### Layer 2 — Specific Processing Activity and Purpose

An app can process data for many purposes: account creation, saving progress, sending course alerts, detecting anomalous access, analyzing content quality, behavioral profiling, and marketing.

Never use one line—"the app has a lawful basis"—to cover everything. Describe:

- **Who** processes and what are the parties' roles under relevant rules?
- **Which data**, from which source, concerning whom?
- **For what purpose**, and is it necessary and proportionate?
- **Which operations**: collect, store, link, infer, share, retain, or delete?
- **Which recipients**, in which systems and contexts?

### Layer 3 — Lawful Basis and Accompanying Conditions

Some legal systems recognize multiple bases, such as qualifying consent, necessity for contract performance, legal obligations, or other specifically defined bases. Names, scopes, and standards of bases **are not identical across all countries**.

Avoid two inferences:

1. **"Having consent makes all processing lawful."** Consent only carries meaning within applicable scope and conditions; the activity may still face other duties.
2. **"Not requesting consent means the activity is unlawful."** Some activities may rely on another basis when applicable law permits it and corresponding conditions are met.

If data is sensitive or processing carries heightened risk, **additional conditions** may arise. Never assume a basis for ordinary personal data always suffices for sensitive data.

### Layer 4 — Evidence of Design and Live Operations

A legal assessment must rest on what the system **is actually doing**, not merely desired diagrams:

- Forms, notice screens, choices, and change histories.
- Data types and events actually recorded.
- APIs, SDKs, logs, queues, caches, data warehouses, backups, and exports.
- Access permission configs, vendor lists, and contracts.
- Actual retention durations and test outputs of edit/delete workflows.
- Rights execution records and incident workflows as needed.

An accurate compliance table that fails to reflect running pipelines can produce **conclusions built on false premises**.

### Layer 5 — Reviewer, Boundaries, and Validity Period

Technical writers can substantiate technical behavior. Product owners confirm business purposes. Authorized legal/privacy teams must assess legal conclusions within organizational governance.

Statements must specify:

- Applicable system, activity, and version scope.
- Conclusion status: **verified**, **pending verification**, or **cannot yet assert**.
- Review date and conditions invalidating the conclusion.
- Related docs, evidence, and assumptions.

**Never fabricate statute names, legal durations, or exceptions merely to make a sentence sound more authoritative.**

## 4. Matrix for Identifying Unfounded Claims

| Misleading Statement | What Is Missing? | More Responsible Phrasing |
| --- | --- | --- |
| "We comply 100% with all data protection laws." | Fails to specify rules, scope, evidence, and review date | "Processing activities are reviewed against identified applicable requirements; scope and review status are governed via internal procedures." Use only when processes and records truly exist. |
| "Users consent by continuing to use the service." | Fails to establish basis, consent expression rules, and meaningful choice | "Activity A relies on an assessed basis and is disclosed at the corresponding processing point." Describe concretely post-review. |
| "Consenting once allows using data forever." | Ignores purpose, scope, and change/withdrawal conditions | "Data is processed for defined purposes and conditions; purpose changes require reassessment." |
| "Only storing account IDs means data is anonymized." | Fails to assess linkability and re-identification | "Direct identifiers were replaced with IDs; identifiability and safeguards remain evaluated in context." |
| "System is encrypted so it fully complies with privacy." | Encryption does not settle purpose, basis, retention, or rights | "Encryption is a security safeguard; processing suitability is assessed separately." |
| "We share data with zero third parties." | Fails to inventory hosting, email, analytics, subcontractors, transfer flows | "Recipient categories and sharing purposes are described per verified processing flows." |
| "Deleting an account means deleting all data immediately." | Ignores caches, logs, backups, partners, retention exceptions | "Deletion requests are handled per applicable conditions; systems and justified continued retention cases are assessed and explained." |
| "We do not need an impact assessment." | Lacks identification of processing type, risk level, thresholds, or duties | "Impact assessment needs and obligations are determined for concrete activities; outcomes require supporting records." |
| "Privacy notice on website means full transparency." | Ignores content, timing, channels, and user comprehension | "Info is provided at points matching processing activities, with detailed descriptions kept up to date." |
| "Data kept by law can be used for anything." | Conflates retention duty with unrelated usage purposes | "Data continues to be retained where justified, within appropriate access scope and usage purpose during retention." |

Entries in the final column are **phrasing methodology examples**, not copy-paste templates for live products. Publish only once operational reality and corresponding legal assessments are confirmed.

## 5. Lawful Basis: Avoid Asserting via One Single Label

### 5.1. Lawful Basis Binds to Each Activity

Consider a learning platform:

| Activity | Business Purpose | What Must Be Assessed Before Claiming a Basis |
| --- | --- | --- |
| Create account | Provide login function | Necessary data fields, service relationship, applicable rules, related conditions |
| Save progress | Learner resumes active lesson | Necessity level, transparency, access controls, retention duration, fitting basis |
| Record security logs | Detect anomalous access | Necessary signals, sensitivity, log retention, permissions, lawful basis |
| Send course alerts | Update on enrolled course activities | Distinguish service notices from promo info; delivery channels and conditions |
| Lesson recommendations | Personalize learning content | Behavioral data, inference level, choices, and basis for this activity |
| Partner ads | Market other products | New purpose, recipients, segmentation data, dedicated conditions needing review |

A product may use **different processing bases or conditions** for different activities under relevant law. Never assume all processing must rely on consent; nor pick another basis arbitrarily just because obtaining consent is inconvenient for the product.

### 5.2. Misusing the "Necessary to Provide the Service" Argument

Mentioning a feature in terms of service does not prove every piece of data used for that feature is **necessary** under the conditions of a specific legal basis.

For instance, to display lessons, an app likely does not need exact GPS location. Claiming "GPS is mandatory to perform the contract" would need a compelling justification of data necessity and applicable conditions—it cannot rest on the GPS field being marked **required** in the UI.

A helpful design question: **Removing this field, can the core purpose still be met in a less intrusive way?**

### 5.3. Consent Must Be Described Within Actual Scope

When an activity relies on consent, the product team must clarify:

- Which **purpose**, data, and recipients were disclosed to users, and when?
- Does the manner of expressing intent meet applicable legal requirements?
- Are choices separated per required purpose?
- How is consent status tied to the notice/purpose version and verified?
- When users modify or withdraw, do queued flows, caches, SDKs, and recipients reflect it?
- Are there exceptions, data requiring continued retention, or other bases for other activities?

**A checked box** only proves an interaction if logged; it does not prove valid consent for every invoked activity.

### 5.4. Other Bases Also Need Dedicated Evidence

If choosing a non-consent basis, verify **specific conditions of that basis under applicable law**. Never use generic lines like:

- "Any processing needed for business falls under legitimate interests."
- "Data used for operations is always exempt from notice duties."
- "We have a contract with users so we can use any data under the contract."
- "Having an obligation to keep a record allows using the record for marketing."

Even when an activity has a valid lawful basis, principles of purpose limitation, minimization, transparency, security, retention, and related rights may still need fulfillment.

## 6. Identifying Evidence: From Legal Diagrams to Live Data

A sound evidence record should link **claim → activity → requirement → implementation → evidence → confirmer**.

### 6.1. Evidence Map

~~~~mermaid
flowchart TD
    A[Planned claim] --> B[Scope: who, data, activity, country, timeframe]
    B --> C[Applicable regulations and conditions]
    C --> D[Assess purpose, basis, and obligations]
    D --> E[Design and data-flow evidence]
    E --> F[Execution, testing, and operational evidence]
    F --> G{Sufficient to substantiate claim?}
    G -->|Not yet| H[Narrow wording, add checks, or hold publishing]
    G -->|Sufficient within scope| I[Accountable authority reviews and approves]
    I --> J[Publish and record effective date]
    J --> K[Monitor changes and reassess]
    K --> B
~~~~

### 6.2. Evidence Checklist per Claim

| Claim to Verify | Potentially Needed Evidence | Limits to Recognize |
| --- | --- | --- |
| Basis of purpose A established | Purpose catalog, legal review, data flows, rights & conditions docs | Assessment may become stale when activities or laws change |
| Consent recorded and enforced | Notice screens, choice logs, content versions, status sync tests | Logging one click does not prove all consent conditions |
| Transparency provided on data | Policies, just-in-time notices, SDK/recipient list, UX checks | Policies may fail to reflect live operational flows |
| Data shared strictly per purpose | Data flow maps, integration configs, contracts, live/test payloads, recipient list | Vendors may use subprocessors or SDKs may auto-send extra fields |
| Data deleted per procedure | Retention schedules, deletion jobs, cache/queue/log/backup checks, rights outcomes | Testing primary DB delete does not prove all copies are gone |
| Data anonymized for reports | Processing method, contextual re-identification review, small-group checks | Dropping name column or hashing IDs is rarely enough |
| Formal PIA/DPIA unnecessary in case A | Obligation review by scope and risk type, reviewer, review date | Conclusion can flip when adding data sources or purposes |
| Individual rights fulfilled | Workflows, intake channels, test outputs, exception and recipient handling | "Having a button" does not guarantee fulfilling rights under applicable law |

For evidence containing personal data, keep only **needed identifiers and details**; never copy real profiles into evidence stores or widely accessible tickets.

## 7. Data Subject Rights: Avoid Absolute Promises

Individual data rights may include knowing, accessing, rectifying, erasing, restricting or objecting to processing, withdrawing consent, and others. **Scope, conditions, timelines, and exceptions depend on applicable law and request type.**

Claims requiring caution:

**"Every request is fulfilled immediately."**  
May require verifying the requester, locating data, assessing conditions/exceptions, coordinating with recipients, and executing across multiple systems. Avoid stating public timelines before verifying statutory deadlines and operational capability.

**"Users can always delete all data, with zero exceptions."**  
Some info may require continued retention under applicable bases or obligations. One must define retention scope, purpose, access limits, and appropriate explanations.

**"Withdrawing consent deletes all records in the system."**  
Withdrawing for one consent-based activity does not dictate the fate of other activities processed under distinct valid bases. Separate each purpose.

**"Once data is corrected in the profile, every copy is accurate too."**  
Logs, caches, exported reports, partner systems, or inferred outputs may still hold stale values. Design scoped sync and verification workflows.

### 7.1. Example Wording on Deletion Requests

**Misleading:** "Click Delete Account to immediately wipe all data from all servers."

**Better phrasing for review:** "When you submit a deletion request, we verify and process data within request scope per applicable regulations. Certain information may need continued retention under an appropriate basis; we will inform you of the outcome and relevant exceptions per our workflow."

Use the second phrasing only when the organization **genuinely operates that workflow**. If unimplemented, accurately describe current state rather than turning future goals into commitments.

## 8. Claims About Data Sharing and Transfers

The statement "we do not share data with any third parties" is typically inaccurate if the system uses providers for:

- Hosting infrastructure, servers, backups, or monitoring.
- Email, notification, payment, or customer support services.
- Analytics, crash reporting, or performance optimization SDKs.
- BI tools, AI platforms, or operational subcontractors.

What is needed is not blindly asserting every partner is a "third party" under one legal label. One must **determine each party's role under the applicable framework**, purpose, usage rights, data received, processing locations, and transfer conditions where relevant.

### 8.1. Statements Not to Publish Automatically

- "We share with nobody" while live flows still send to vendors.
- "Recipients process strictly on our instructions" before inspecting contracts and operations.
- "Data never leaves country X" while CDNs, telemetry, backups, or subprocessors may process elsewhere.
- "Using a certified cloud makes all data transfers valid."

### 8.2. Info to Include in Assessments

| Attribute | Question |
| --- | --- |
| Recipient | Which legal entity actually receives/processes? |
| Role | What are the recipient's relationship and duties under applicable rules? |
| Purpose | Strictly performing the service or reusing for own purposes? |
| Data | Which fields, IDs, metadata, or auto-captured SDK data travel through? |
| Location | Where is data actually processed/stored/transferred? |
| Safeguards | How are access control, security, contracts, subprocessors, and incidents handled? |
| Lifecycle | How are retention, return/deletion, copies, backups, and individual rights handled? |

## 9. Claims About Anonymization, Pseudonymization, and Security

### 9.1. Anonymization Is a Contextual Conclusion

Removing full names or replacing emails with IDs does not guarantee a person cannot be identified. Device IDs, IPs, timestamps, and interaction histories can combine to link records back to an individual.

Distinguish:

| Scenario | Appropriate Description |
| --- | --- |
| Replacing email with ID while keeping lookup table | "Data is pseudonymized; access to the mapping table is restricted." |
| Group report with very small counts | "Aggregate report; re-identification risk still requires review." |
| A process evaluated to meet anonymization criteria in context | Can describe outcome by scope, method, and review result; avoid claiming the whole system is anonymous |
| Data encrypted at rest / in transit | "Encryption safeguards are applied"; do not infer anonymity or lawfulness of all operations |

### 9.2. Certifications and Audits Do Not Cover All Claims

Certifications, audit reports, or tests substantiate a **specific control scope at a point in time**, not automatically that every processing activity is lawful or every product promise holds true.

When citing an audit report, specify version, audit period, system scope, standard, exceptions, and material changes post-audit. Never equate "holds an info-sec certification" with "solved all privacy obligations."

## 10. Embedding Claim Review into Product Development

**Privacy by Design** requires examining privacy right when designing purposes, data, architecture, UX, and lifecycle. Likewise, reviewing legal language should be part of product changes—not merely a final copy-editing step.

### 10.1. Suggested Workflow

1. **State purpose:** product owner describes need, user value, required data, and affected persons.
2. **Map data:** engineering identifies APIs, SDKs, events, caches, logs, backups, vendors, and deletion paths.
3. **Legal review:** authorized contact determines applicable rules, lawful basis, conditions, rights, and duties to meet.
4. **Draft planned statements:** classify into factual descriptions, operational commitments, or legal conclusions.
5. **Link evidence:** each statement gets scope, owner, verification status, record location, and re-review conditions.
6. **Test in reality:** verify UI, requests, access controls, sharing flows, and retention/deletion match descriptions.
7. **Release approval:** include only statements backed by sufficient evidence in UI, privacy notices, contracts, FAQs, marketing, or internal docs.
8. **Change management:** adding SDKs, changing purposes, partners, data, or retention triggers review of linked statements.

### 10.2. Roles and Responsibilities

| Role | Responsibility |
| --- | --- |
| **Product owner** | Confirm purpose, feature scope, user scenarios, and product promises |
| **Engineering / Architecture** | Provide configs, code, live data flows, safeguards, and test outputs |
| **Security** | Assess security controls and limits of security evidence |
| **Data / Analytics** | Confirm inputs, derived data, joins, sharing, and re-identification risk |
| **Privacy / Legal** | Assess regulatory scope, basis, conditions, exceptions, and legal claims within authority |
| **UX / Content / Marketing** | Write clearly, timely, without stretching assertions beyond verified scope |
| **Operations / Support** | Confirm rights workflows, retention, deletion, incident handling, and live ops |

### 10.3. "Claim Register" Template — Tracking Claims

Every statement carrying legal risk or data-processing commitments should get a tracking ID. Sample structure:

~~~~yaml
claim_id: PRIVACY-CLAIM-010
claim_text: "Progress data is used to recommend lessons."
claim_type: operational_description
scope:
  feature: lesson_recommendations
  data_categories:
    - lesson_completion
  product_version: "release-example"
purpose_id: RECOMMEND_LESSONS
jurisdiction_review: required
legal_review: pending
technical_evidence:
  - data_flow_review
  - event_schema_review
  - sdk_payload_check
actual_behavior_verified: false
status: draft_not_approved
owner: product_and_privacy
review_trigger:
  - new_data_source
  - new_vendor
  - new_purpose
  - legal_change
~~~~

The template above is **not a law-applying config or completed evidence**. Values like **pending**, **false**, and **draft_not_approved** matter: they separate statements awaiting evidence from approved ones. Never fill in a statute name or lawful basis code without proper assessment.

### 10.4. Setting Release Gates When Evidence Is Insufficient

A workflow may use these statuses:

| Status | Meaning | Appropriate Action |
| --- | --- | --- |
| **Draft** | Planned statement, not yet verified against live behavior | Do not publish as confirmed fact |
| **Need evidence** | Missing technical, business, or legal verification | Assign owner to add evidence; narrow wording if suitable |
| **Under review** | Evidence exists yet lacks authorized confirmation | Wait for conclusion and document limits |
| **Approved for scope** | Confirmed within specific scope, version, and conditions | Permit publishing strictly within approved scope |
| **Needs revalidation** | Activity or regulations changed | Reassess, update/pause statements risking inaccuracy |
| **Retired** | Claim no longer applies | Remove or replace across relevant publications |

Never grant permanent **Approved** status. A new vendor or retention mechanism can turn an accurate statement false.

## 11. Three Technical Scenarios That Tempt Teams to Over-Claim

### 11.1. Consent Logs Exist Yet Optional Streams Still Run

**Design:** learners have a toggle for "Personalization from learning activity." UI saves the off state to the database. However, the SDK keeps firing events and consumers still run on cached/stale state.

**False claim:** "When turned off, we immediately stop collecting and using all personalization data."

**What must be verified:** which event types the choice covers, whether consumers check fresh state, how queued messages are handled, which vendors still receive events, and what obligations apply.

**How to reduce risk:** fix the pipeline before making the statement; test across collection points, processing, caches, queues, and recipients, then state exact achievable outcomes.

### 11.2. Delete API Succeeds Yet Events Can Be Replayed

**Design:** a delete API removes learner records from the primary DB, yet event history holds old records, DLQs hold failed events, and backups can resurrect profiles.

**False claim:** "Clicking Delete permanently erases across the entire system."

**What must be verified:** rights scope, retention schedules and exceptions, secondary-store deletion procedures, replay and restore handling, and vendor responsibilities.

**How to reduce risk:** design end-of-processing per source, test whether old data resurfaces, monitor status, and articulate real limits accurately.

### 11.3. Reports Omit Names Yet Remain Identifiable

**Design:** analytics joins learning history, login times, and test scores via account IDs. Dashboards hide full names.

**False claim:** "All analytics strictly uses anonymous data."

**What must be verified:** linkability of IDs to individuals, lookup table permissions, small cohorts, cross-filtering, model inputs, and shared data.

**How to reduce risk:** separate raw analytics data from aggregate reports; make claims only about specific evaluated datasets and methods.

## 12. Impact of False Claims on Data Subjects

Inaccurate legal wording does not only create organizational risk. It harms **individuals' choices and understanding**:

- Users may share more info believing data is "completely anonymous."
- They may skip exercising rights thinking the system "does not keep data."
- They may not realize data goes to other recipients or powers new purposes.
- They may trust closing an account stops all processing immediately while jobs and copies persist.
- They may be judged or recommended things from inferred data without knowing how to challenge errors.

Transparency is therefore part of **human-centered design**. Clear, substantiated statements help people foresee how their data is handled and make informed decisions.

## 13. Case Study: Preparing Privacy Claims When Launching Learning Recommendations

### 13.1. Product Requirements

A learning platform wants to analyze:

1. Courses enrolled and user-chosen goals (**provided data**).
2. Completed lessons, view timestamps, and quiz scores (**observed data**).
3. Next lessons suggested by the system (**inferred data**).

The team plans to use an analytics SDK, passing events through a message queue, data warehouse, and cache. Initially, the feature only powers recommendations inside the learner's own account. Later, Business proposes using interest segments to market paid courses.

### 13.2. Draft Statements Needing Review

| Draft Statement | Issue | Work to Complete |
| --- | --- | --- |
| "We only use info learners enter themselves." | System also observes progress and infers | Inventory all data sources; revise notice |
| "Events are processed anonymously." | Messages contain linkable account IDs | Assess identifiability; distinguish pseudonymization/aggregation |
| "All users consented to recommendations." | Unverified collection method and conditions | Determine lawful basis, choice status, and scope |
| "No external party receives data." | SDK may transmit info to vendor | Review payloads, contracts, recipients, and further use |
| "Data deletes immediately on account closure." | Queues, analytics warehouse, caches, backups have own schedules | Design/verify deletion paths and exceptions |
| "Data can be used for marketing since it was used for recommendations." | New purpose, impacts, and distinct conditions | Assess further processing before opening data to marketing |

### 13.3. Processing Sequence

**Step 1 — Describe actual behavior.** Engineering diagrams APIs, events, SDKs, stores, processors, recipients, and retention limits. Product specifies exactly for whom the feature runs.

**Step 2 — Define minimum data.** Ask whether exact timestamps are needed or just dates, whether persistent linkable IDs are needed or narrower-scoped recommendations work, and whether content teams need individual-level data.

**Step 3 — Assess basis and processing conditions.** Authorized leads determine which activities are permitted on which basis, transparency duties, choices, individual rights, sensitive data rules if triggered, and partner conditions.

**Step 4 — Review impact.** Assess risks of misinference, out-of-purpose use, hard opt-outs, over-retention, and need for a privacy impact assessment.

**Step 5 — Finalize engineering.** Adjust pipelines, bound event fields, consumer permissions, choice state handling, vendor controls, and scoped deletion/restriction.

**Step 6 — Verify and approve statements.** Cross-check each sentence against live evidence, scope, and timing. Statements lacking proof are rewritten, narrowed, or withheld.

### 13.4. Sample Draft Output Requiring Verification

> "To suggest upcoming lessons, the system may use goal info you select and recorded learning progress. Data types, recipients, retention limits, and relevant choices are presented in the notice applying to this feature. When you submit a data processing request, we assess and fulfill it in accordance with applicable conditions, rights, and exceptions."

This remains an **illustrative draft**. Before use, the organization must confirm words like "may use," "are presented," and "we fulfill" accurately match live systems and workflows, while ensuring mandatory content under relevant rules.

### 13.5. Acceptance Criteria

- Each purpose lists data fields, sources, and receiving systems.
- SDK, queue, cache, log, backup, and third-party flows have been inspected.
- Basis and processing conditions of each activity are determined by authorized contacts.
- Notices updated to reflect provided, observed, and inferred data.
- Choice states and related rights work properly on live pipelines.
- Do not publish "100% compliant," "always anonymous," "never shared," or "immediately deleted everywhere" without sufficient scoped proof.
- Stored evidence, statement versions, and approver records exist.
- New marketing purpose is not enabled merely by reusing permissions or data from the recommendation purpose.

## 14. Practical Exercise

A health app provides activity logging and workout suggestions. Users enter name, email, and goals; the app observes location and sensors per configuration; an analytics model outputs suggestions. The company integrates a crash-monitoring SDK and a notification provider. The proposed description states:

> "All data is encrypted, so the app fully complies with every data protection rule. Upon installing, users consented to our processing all health and location info to upgrade services, advertise, or share with partners. Data is anonymized and vanishes immediately upon uninstalling the app; users do not need to request deletion."

### Questions

1. Identify at least **six distinct claims** in the pitch requiring separate verification.
2. For each claim, list **one technical proof** and **one legal/operational assessment** required.
3. Explain why "user installed the app" does not prove consent satisfies conditions for every purpose.
4. List data sources and recipients to inventory before saying "anonymous" or "not shared."
5. Name components where data may persist after uninstalling the app from the device.
6. Rewrite the description to be scoped, transparent, and avoid assuming unverified bases or rights.
7. Propose how to record a **claim register** entry for "deletes on uninstall": status, owner, evidence, limits, and reassessment triggers.

<details>
<summary>Reference Check Guide</summary>

- Claims to verify include: all data is encrypted, encryption ensures compliance with all laws, app installation constitutes consent, consent covers health/location data, right exists for ads, right exists to share with partners, data is anonymized, uninstalling deletes all data, and no deletion request mechanism is needed.
- Technical evidence can include encryption configs, data flow maps, SDK schemas, storage and retention, choice design, status update logs, deletion outcomes. Legal review must examine applicable rules, purpose scope, sensitive data, lawful basis conditions, individual rights, recipient duties, and end of processing.
- Installing an app does not automatically explain all purposes, data, and conditions to users. Consent collection, if used as a basis, must meet practical standards of applicable law.
- Sources can include user-entered data, sensors, IP, device IDs, history, inferred data, and logs; recipients can include cloud, crash SDKs, notification services, subcontractors, and internal systems.
- Uninstalling usually affects only part of device-local data; server records, reports, backups, and recipients may persist under separate mechanisms.
- The rewrite should separate logging/workout purposes from advertising and sharing; describe what the system truly collects and processes, where users view rights, without making unproven absolute deletion or compliance promises.
- The claim register should mark **draft / need evidence** until grounded and tested; assign technical and legal/privacy owners; review when data flows, SDK platforms, laws, or deletion features change.

</details>

## 15. Checklist Before Publishing a Claim About Personal Data

- [ ] Have **specific purposes and processing activities**; avoid blanket statements across the whole product if reality differs.
- [ ] Identified **applicable legal scope, subjects, locations, and timeframes** or explicitly marked awaiting review.
- [ ] **Lawful basis and conditions** verified per activity, without assuming everything relies on consent.
- [ ] Distinguished user-provided data, observed data, inferred data, and third-party data.
- [ ] Statements reflect **live running data flows**, including SDKs, APIs, queues, caches, logs, analytics warehouses, backups, and recipients.
- [ ] Never infer **full compliance with all obligations** from encryption, access control, or certifications.
- [ ] Phrases like "anonymous," "not shared," "permanently deleted," "immediately," or "100%" hold sufficient scoped proof or have been revised.
- [ ] Transparency notices accurately reflect purposes, data, recipients, choices, and related rights.
- [ ] Retention/deletion timelines and exceptions described according to **actual capability and conditions**.
- [ ] Changes to purposes, vendors, data sources, or affected groups reassessed before reusing old conclusions.
- [ ] Accountable owner and evidence records exist for **requirement sources, legal reviews, implementation, testing, and versions**.
- [ ] Only publish content approved within the exact **verified scope and point in time**.
- [ ] Mechanism exists to revise/remove statements no longer accurate across product, notices, partner docs, and marketing.
- [ ] Considered impact on **individual comprehension and choice**, not just organizational complaint risk.

## 16. Terms to Remember

| Term | Meaning |
| --- | --- |
| **Lawful basis** | Specific legal ground or condition permitting a processing activity within applicable law |
| **Purpose limitation** | Defining and restricting processing to permitted purposes |
| **Legal claim** | Assertion regarding permissibility, obligation, compliance, or legal exemption |
| **Evidence / substantiation** | Proof and reasoning sufficient to support a statement within a specific scope |
| **Scope** | Bounds of systems, activities, affected individuals, laws, versions, and timing |
| **Consent** | Agreement meeting applicable conditions; does not cover all purposes automatically |
| **Data minimization** | Processing only data necessary, relevant, and proportionate to the purpose |
| **Pseudonymization** | Replacing identifiers while remaining linkable back to an individual |
| **Anonymization** | Anonymity meeting criteria under specific standards and context |
| **Retention / deletion** | Keeping and terminating data processing per purpose, rules, durations, and exceptions |
| **PIA / DPIA** | Impact assessment methods and privacy/data protection duties where applicable |
| **Claim register** | Governance catalog tracking claims, evidence, scope, approval status, and reassessment events |
| **Privacy by Design** | Embedding privacy into design, processes, data, defaults, and change reviews from the start |

**Key takeaway:** assertions about privacy must rest on **defined legal scope, concrete processing activities, and live operational evidence**. When facts are insufficient, note unverified parts, narrow the wording, or withhold publication. Never substitute absolute promises for assessing lawful basis, individual rights, and the data lifecycle.

### Guiding References

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — organizational privacy risk and accountability governance.
- [OECD Privacy Guidelines](https://www.oecd.org/en/topics/sub-issues/privacy-and-data-protection.html) — principles on purpose, transparency, accountability, and personal data management.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — example of a legal framework prescribing lawful bases, principles, and rights; applies only when validity conditions and relevant scope are met.
- [European Data Protection Board](https://www.edpb.europa.eu/) — guidance and interpretation within EU data protection scope; check specific documents and effective timing.

> **Application note:** this is training material on avoiding unfounded legal claims, not legal advice for a specific case. Never infer fixed duties or durations across all countries. Before publishing an assertion, an organization must verify current effective laws and guidance, party roles, purposes, actual data, applicable conditions, and corresponding verifiable evidence.
