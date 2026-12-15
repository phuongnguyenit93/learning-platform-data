# Classifying Requests by Right

## 1. Learning Objectives

After this lesson, you can:

1. **Identify the right or choice** an individual seeks to exercise, even without exact legal terminology.
2. Distinguish common categories: **to be informed, access, rectification, erasure, restriction of processing, objection, consent withdrawal, data portability, and review of automated decisions** under applicable legal conditions.
3. Handle **multi-intent** requests: a single message may implicate multiple rights, datasets, purposes, and processing deadlines.
4. Design the workflow **intake → preliminary triage → verification → eligibility assessment → routing → execution → reconciliation → response**, never equating “classified” with “right granted.”
5. Define status models, request-type taxonomies, and audit trails aligning product, support, engineering, privacy/legal, and partners.
6. Apply **Privacy by Design** during triage: proportionate verification, avoiding excessive document collection, controlling access, not overlooking copies/derived data, and protecting data subjects.

> **Core Message:** A user saying “stop using my data” is not necessarily only asking for deletion. They may want to **withdraw consent for one purpose**, **object to a processing activity**, **restrict processing during a dispute**, **close their account**, or exercise several rights simultaneously. Accurate classification by **intent, data, purpose, and applicable law** is the first step toward responding properly without unintended side effects.

**Legal Scope:** Data subject rights, conditions, exceptions, response deadlines, permitted fees if any, appeal/complaint mechanisms, and processor duties **are not identical across jurisdictions**. This lesson uses familiar privacy governance terms and some GDPR examples for illustration. When deploying in Vietnam or other regions, you must identify **currently effective legislation, territorial scope, organizational role, data categories, and sector-specific rules actually applicable**. This is a process-design method, not a legal conclusion for a specific case.

## 2. What Does “Classifying Requests by Right” Entail?

**Rights request triage/classification** is the process of understanding an individual’s message, identifying inquiries potentially falling under data rights or user choices, and **applying appropriate handling tags for evaluation and routing**.

Requests may arrive from:

- An in-account privacy portal.
- Emails to support, customer care, or privacy teams.
- Phone calls, messages, or paper forms.
- Valid representatives or guardians under appropriate conditions.
- Requests forwarded by a partner organization or data processor.
- Complaints regarding automated decisions, advertising, inaccurate data, closed accounts, or data sharing.

Requesters **have no obligation to know internal technical terms** to describe real needs. For instance:

> “Why does the app know my location history and who was it sent to?”

This may combine a request **to be informed** about processing and **access** to data/recipient details, potentially alongside a complaint regarding collection purpose or grounds. Never reply only “see our privacy policy” while ignoring specific questions needing triage.

### 2.1. Classification Is Not Adjudication

Separate three decision layers:

1. **Intent:** What is the user asking for?
2. **Rights and conditions:** Does this fall under a statutory right or merely a service/setting change? Are limits or exceptions present?
3. **Execution measures:** Which systems must act, which data, what verification, and what response?

Automation can **suggest labels** to assist staff. It must never silently decide a right does not exist, reject a request, or disclose sensitive data before conditions are verified.

### 2.2. “Case” and “Sub-Request”

One message can open **one intake case** containing **multiple component sub-requests**. Example:

> “Tell me what the company stores, fix my phone number, and stop sending ads.”

Log at least three branches: **access/information**, **rectification**, and **stop marketing** (further triaged as consent withdrawal, objection, or product preference depending on legal basis). Each branch may carry distinct systems, conditions, and outcomes. Never close the whole case just because the phone number was updated.

## 3. Taxonomy of Common Rights Categories

The following table is a **triage taxonomy**, not a uniform statutory list valid everywhere.

| Request Group | Typical Intent | Example User Statement | Key Points to Check |
| --- | --- | --- | --- |
| **To be informed / transparency** | Wants to know how the organization processes data | “Why do you collect location?” | Purposes, data, recipients, retention, sources, and mandatory disclosures |
| **Access / copy** | Wants to know existing data or obtain an eligible copy | “Send me the data in my profile” | Scope, identity verification, third-party data, secure format/channel |
| **Rectification / completion** | Wants inaccurate or incomplete data corrected | “My birth date is wrong” | Authoritative source, needed evidence, copies and derived data |
| **Erasure** | Wants data removed under right conditions | “Delete my profile” | Retention purposes/grounds, exceptions, copies, recipients, scope confirmation |
| **Restriction of processing** | Wants operations temporarily limited when conditions apply | “Don’t use this score while checking” | Grounds, purposes, restricted actions, duration and lifting conditions |
| **Objection to processing** | Objects to a processing activity within scope of the right | “I object to marketing profiling” | Current legal basis, purpose, duty to stop/evaluate under law |
| **Consent withdrawal** | Revokes prior consent for consent-based processing | “I withdraw consent for analytics” | Consent scope, effective timestamp, downstream stop, prior collected data |
| **Data portability** | Wants to receive or transmit data in a usable format where eligible | “I want to move my history to another service” | Eligibility conditions, data scope, format, destination verification |
| **Automated decision / review** | Wants explanation, input, or human review of automated outputs | “Why did the AI reject me?” | Decision type, impact level, right conditions, meaningful human review |
| **Complaint / remediation** | Reports misconduct or asks for investigation | “My data was shared improperly” | Accompanying rights branches, investigation workflow, escalation channel |
| **Preference or setting change** | Wants to toggle features or contact channels | “Turn off in-app notifications” | Statutory right vs. product setting? Any affected purposes? |
| **Unclear / needs clarification** | Intent insufficient for accurate processing | “Do something with my data” | Ask simply without obstructing or breaching deadlines |

Use this taxonomy alongside an approved **legal rights mapping**. Request codes are governance metadata; they neither create nor extinguish statutory rights.

## 4. Phrases That Commonly Cause Confusion

### 4.1. “I Want to Delete My Account”

There are at least three possibilities:

1. The user just wants to **stop signing in and using the service**.
2. The user wants **personal data erased** within eligible rights scope.
3. The user wants **all marketing/analytics stopped**, assuming account closure does that automatically.

A “Close Account” button might trigger partial deletion, yet it **must not promise deleting every record** if valid retention conditions persist. Conversely, do not merely disable login while continuing to process data for old purposes without review.

### 4.2. “Stop Contacting Me”

This could mean:

- Opting out of **marketing emails**.
- Withdrawing **consent for SMS** for a given purpose.
- Objecting to **direct-marketing processing** where an objection right applies.
- Changing **transactional notification channels**.
- Asking support agents to stop following up on an existing ticket.

You cannot tag this solely from the word “contact.” Inspect purpose, channel, legal basis, and context.

### 4.3. “Stop Using This Data”

This phrasing could indicate:

- **Restricting** use of a disputed field.
- **Withdrawing consent** for a specific activity.
- **Objecting** to a purpose.
- **Requesting erasure** of data.
- **Complaining** about out-of-purpose use.

Staff should ask plainly: “Would you like us to stop using this information for a specific activity, or request that it be deleted?” When context is already clear, avoid re-asking what the user already explained.

### 4.4. “Give Me My Data to Move Elsewhere”

**Data access** and **data portability** can overlap, yet not every accessible document falls under portability, nor does all inferred data share the same scope. Triage both possibilities and evaluate specific conditions.

## 5. Distinguishing Right to Be Informed vs. Access

### 5.1. To Be Informed

Someone asks:

> “What is my location data used for? Which companies can receive it?”

Focus lies on **purposes, processing methods, data sources, recipients, retention periods, and related rights**. Parts may reside in privacy notices, yet replies must reflect **what systems actually do**, not outdated generic templates.

### 5.2. Access

Someone asks:

> “Send me the location history stored in my account.”

Focus lies on **data relating to the individual** plus accompanying metadata required by applicable rules. Verify recipient, protect others’ data, identify sources, and deliver within rights scope.

### 5.3. Combined Requests

“Send me all my data and tell me who received it” should split into:

- Access / data copy.
- Information / disclosure regarding **recipients and sharing**, per applicable conditions.

Never answer the second branch with a raw data dump lacking recipient explanations, or send only a generic policy link while ignoring the copy branch.

## 6. Distinguishing Rectification, Restriction, and Erasure

### 6.1. Rectifying Inaccurate Data

When someone says “my lesson score is wrong, please fix it,” that is **rectification/accuracy verification**. If they add “while checking, don’t use the score for scholarship eligibility,” an additional **restriction of processing** branch must be evaluated under applicable law.

### 6.2. Erasing Data

When someone says “no need to keep my old records anymore,” assess whether they want **erasure** or simply hiding an item in UI. If erasure applies, copies across logs, warehouses, recipients, and backups must be evaluated under obligations and exceptions.

### 6.3. Retaining as Evidence Without Active Use

Sometimes users need records preserved for a dispute—not deleted—while wanting the organization to **stop using them for certain purposes**. Treat this as potentially implicating **restriction of processing** or another suitable safeguard under rules, rather than auto-converting it into a deletion ticket.

### 6.4. Correction Does Not Fix All Downstream Effects

A field corrected in a source database may already have fed **predictive scores, reports, or decisions**. Assess whether dependent outputs also need updating, halting, or handling under corresponding rights. Accurate triage maps work across **source and derived data**, not just input forms.

## 7. Distinguishing Objection and Consent Withdrawal

### 7.1. Withdrawing Consent

For activities genuinely **grounded in consent**, users may revoke prior approval. Identify which purpose was consented to, notice version/content, effective timestamp, activities to halt, and downstream coordination per rules.

Do not treat withdrawing consent for optional analytics as a command to shut down core functions needed to run the account where those activities rely on their own valid grounds.

### 7.2. Objecting to Processing

The right to **object** varies in scope and conditions across legal regimes, often tied to specific bases or purposes. For instance, under GDPR, direct-marketing objections follow specific rules in Article 21; do not assume every “I dislike activity X” request everywhere automatically yields the same legal outcome.

### 7.3. One Sentence Can Trigger Both Triage Paths

> “I don’t want personalized ads anymore and I withdraw all past ad consents.”

Where an activity relies on consent, log **consent withdrawal**. Simultaneously, if applicable law provides a right to **object to marketing**, evaluate the objection branch as well. Even if both branches stop the same pipeline, **classify and log both accurately** because legal grounds, evidence, and reply content may differ.

### 7.4. Never “Switch Legal Basis” to Bypass Rights

Never swap a processing label to another basis simply because a user objected or withdrew consent while the actual activity and conditions remain unchanged. If another legal basis genuinely warrants review, authorized reviewers must evaluate and document the decision properly.

## 8. Portability and Data Copy Requests

**Data portability** involves different questions than “dump the whole database.” Determine:

- Is the individual asking to **receive data for personal use** or **transmit to another organization**?
- Which data falls within portability scope under applicable law?
- Are structured, commonly used, machine-readable formats required?
- What conditions govern direct organization-to-organization transfer?
- Is there third-party data, inferred data, or trade-secret content to evaluate?
- How is the destination address or receiving organization account verified?
- Is the transmission channel secure and verifiable?

**GDPR Illustration:** Article 20 carries specific conditions regarding data categories, legal basis, and processing means; it cannot be cited to demand every derived record or internal document in every context. Elsewhere, identify equivalent rights under currently effective local law instead of assuming export features carry GDPR rules.

## 9. Complaints About Automated Decisions

A user says:

> “The AI ruled me ineligible for the program. Tell me why, fix my wrong data, and have a responsible person review it.”

At least three preliminary branches arise:

1. **Transparency/explanation of the decision and how data was used**.
2. **Rectification** if input data is inaccurate.
3. **Request for response, contestation, or human review** under applicable mechanisms and rights.

If the user asks not to use disputed data pending resolution, **restriction of processing** may also arise.

Do not assume every AI model produces fully automated decisions or that every AI output triggers identical explanation duties. Determine **what the final decision is, how meaningfully humans participate, impact on the individual, and concrete legal conditions**.

## 10. Triage Table for Everyday Phrasing

| User Message | Provisional Tags | What Needs Confirmation? |
| --- | --- | --- |
| “What info does the company collect about me?” | ACCESS, INFORMATION | Wants specific records, processing description, or both? |
| “Who was sent my phone number?” | INFORMATION, ACCESS | Scope and conditions of recipient disclosures |
| “My birth date is wrong, fix it.” | RECTIFICATION | Correct value, proportionate verification, dependent copies |
| “Don’t use the wrong score for scholarships.” | RECTIFICATION, RESTRICTION | Is data disputed and do statutory restriction conditions apply? |
| “Delete my account and everything about me.” | ERASURE, ACCOUNT_CLOSURE | Data scope, valid retention needs, ceased purposes |
| “I withdraw consent for promotional messages.” | CONSENT_WITHDRAWAL | Which purposes/channels, where consent is stored? |
| “I object to using study history for ad targeting.” | OBJECTION, POSSIBLE_WITHDRAWAL | Legal basis, recipients, right conditions |
| “Export my learning history.” | ACCESS, POSSIBLE_PORTABILITY | Data types, format, destination |
| “What does my AI score mean?” | AUTOMATED_DECISION_REVIEW, INFORMATION | Does model make decisions? Impact and info scope |
| “Keep my records as evidence, just stop using them.” | RESTRICTION, RETENTION_REVIEW | Is there a dispute or relevant retention/restriction condition? |
| “Stop sending SMS reminders.” | PREFERENCE_CHANGE, POSSIBLE_WITHDRAWAL | Service reminders or consent-based optional SMS? |
| “I suspect my data leaked.” | COMPLAINT, INCIDENT_TRIAGE, POSSIBLE_ACCESS | Security incident requiring escalation to InfoSec? |
| “Don’t store anything about my child.” | ERASURE, CHILD_REPRESENTATIVE_REVIEW | Requester capacity, whose data, legal conditions |
| “I want to appeal/demand explanation for application rejection.” | COMPLAINT, AUTOMATED_DECISION_REVIEW | Decision process, inaccurate data, relevant review rights |

**Multiple tags on one row are not an error.** Triage may spawn **multiple tasks with distinct owners**, while maintaining one coordinator synthesizing replies so the user is never bounced between teams.

## 11. Eight-Step Classification Workflow

### Step 1 — Intake and Case Creation

Capture the request on an appropriate channel. Issue a **case ID**, receipt time, channel, and minimal contact details. Keep original text in a protected area; avoid copying verbatim messages across external tools or classifiers without assessment.

### Step 2 — Analyze Intent in User Language

Extract requested actions, **data objects**, purposes, and desired outcomes. “Delete old scores, fix my birthday, and stop ads” contains at least three intents.

Never classify by keywords alone. “Delete notifications” may simply mean clearing an inbox, quite different from personal-data erasure.

### Step 3 — Assign Provisional Tags and Clarity

Apply one or more right codes, marking **confidence and clarification questions** if any. When unclear, use `NEEDS_CLARIFICATION` rather than guessing and executing irreversible actions.

### Step 4 — Screen for Urgency or Special Risk

Prioritize routing when requests involve **potential data breaches, minors, high-impact decisions, safety threats, health data, fraud risks, or ongoing harm**. Prioritization speeds handling without altering legal rights scope.

### Step 5 — Verify the Requester

Authenticate proportionately to **the data to be disclosed or action to be executed**. Someone requesting copies of sensitive files may require stronger verification than someone asking about public policies.

### Step 6 — Map Applicable Law and Scope

Evaluate governing law, rights, conditions, exceptions, organizational authority, and additional rules. **Provisional tags never replace this evaluation.** Determine which parts can execute immediately and which need separate handling.

### Step 7 — Route and Execute

Create sub-requests for responsible teams: account, data platform, privacy/legal, security, partners, business ops, or decision-reviewers. Track **actual execution state**, not merely ticket handoffs.

### Step 8 — Reconcile and Respond

Aggregate branch outcomes; verify copies, recipients, and exceptions; reply **accurately for executed scope**, including pending items and next appeal/follow-up channels under applicable rules.

## 12. Multi-Right Routing Flowchart

```mermaid
flowchart TD
    A["Request from individual / representative"] --> B["Store minimal content & create case"]
    B --> C["Separate intents, data, purposes, impact"]
    C --> D{"Clear enough to classify?"}
    D -- "No" --> E["Ask concise, non-obstructive clarification"]
    E --> C
    D -- "Yes" --> F["Assign one or more provisional right codes"]
    F --> G["Screen risks, proportionate verification & governing law"]
    G --> H{"Multiple branches?"}
    H -- "Yes" --> I["Create sub-requests with dedicated owners"]
    H -- "No" --> J["Create appropriate execution task"]
    I --> K["Assess conditions, exceptions & execute"]
    J --> K
    K --> L["Reconcile systems / recipients / derived data"]
    L --> M["Synthesize outcomes per right"]
    M --> N["Respond securely, transparently & save audit trail"]
```

This diagram is an operational reference framework. Simple requests can be resolved cleanly without sprawling ticket trees; complex cases must avoid different departments sending contradictory messages.

## 13. Separating Right Type, Purpose, and Execution Action

Three dimensions must never collapse into one code:

| Dimension | Example | Why Separate? |
| --- | --- | --- |
| **Right type** | `ERASURE` | One right can impact multiple purposes |
| **Processing purpose** | `MARKETING_MESSAGES` | The same data may serve both login and marketing |
| **System action** | `STOP_EXPORT`, `DELETE_RECORD`, `UPDATE_VALUE` | One right can require multiple steps across stores |

For instance, “withdraw analytics consent” yields `CONSENT_WITHDRAWAL` for `OPTIONAL_ANALYTICS`, triggering **halting SDK collection**, **stopping pipelines**, **updating state**, **coordinating recipients**, and **assessing already-collected data** per applicable conditions.

Never replace all of this with a single `privacy_off=true` flag. Broad flags break core functions while missing standalone services that ignore the flag.

## 14. Classification by Regulation and Organizational Role

### 14.1. Why Identical Questions Trigger Different Workflows

Rights scope depends on:

- Where the data subject is located, their relationship to the organization, and which activities fall under governing law.
- Whether the organization acts as **controller**, **processor on instructions**, or another role for that specific activity.
- Whether data and purposes fall under sector rules like education, health, employment, or finance.
- Specific conditions or exceptions for retention duties, others’ rights, or legal claims.
- Requester authority and child/representative context.

**Having the same `ACCESS` code does not mean conditions, deadlines, or disclosable data types are identical** across every system.

### 14.2. Versioned “Legal Mapping” Registry

Organizations can maintain governance metadata such as:

| Attribute | Function |
| --- | --- |
| `jurisdiction_scope` | Potentially applicable regulatory scope |
| `right_code` | Standardized internal right code |
| `legal_reference` | Vetted statutory/regulatory source |
| `eligibility_conditions` | Review criteria per right |
| `exceptions` | Valid statutory exceptions if any |
| `response_requirements` | Mandatory response content and procedures |
| `deadline_rule` | Calculation rules per regime |
| `owner` | Accountable legal/business team |
| `version` | Traces which rule applied at evaluation time |

This is a **governance configuration table**, never editable by users or auto-classifiers. Review whenever regulations, service scope, or processing activities change.

### 14.3. GDPR Scope Example—Not Universal

GDPR defines rights and duties around information/access (e.g., Articles 12–15), rectification (Article 16), erasure (Article 17), restriction (Article 18), portability (Article 20), objection (Article 21), and certain automated decisions (Article 22), alongside specific conditions and exceptions.

Brief summaries of right groups **never replace reading full provisions and context**. Do not assume identical day counts, data scope, or rights apply in Vietnam; organizations must map concrete applicable legislation.

## 15. Identity Verification and Abuse Prevention

### 15.1. Risk-Proportionate Verification

An impostor might ask to “send all personal data” to steal another person’s information. Therefore, verify appropriate authority before **disclosing data, changing critical identity details, deleting, or porting data**.

However, demanding **full ID document scans for every ticket** creates unnecessary sensitive repositories. Consider:

- Verification via protected account sessions.
- Proportionate step-up authentication for sensitive requests.
- Proof of contact-channel control where appropriate.
- Checking representative capacity under rules, not merely shared surnames.
- Controlled manual workflows when users lose account access.

### 15.2. Triage First, Disclose After Verification

You can provisionally tag `ACCESS` upon reading an email, yet **never release data** until delivery conditions are verified. Similarly, staff should not confirm whether an email or phone number exists in the system solely to verify identity when doing so creates risk.

### 15.3. Children and Representatives

Requests involving children may require determining **the child’s own decision rights by age, processing type, representative authority, and the child’s best interests**. No single age threshold or representation rule holds across all countries or services.

If a guardian requests records containing classmates’ details or sensitive child notes, weigh others’ rights and statutory scope rather than handing over raw dossiers.

## 16. Requests Involving Multiple Subjects or Third-Party Data

A single record may touch more than one individual:

- Chat transcripts between customer and agent.
- Classroom photos showing multiple learners.
- Multi-party shared transactions.
- Complaint files naming third parties.
- Aggregate results allowing inference about small-group members.

At intake, bind **which subject exercises which right over which data**, considering how disclosure, erasure, or correction affects others. Never mechanically apply “A asked, so export or delete the whole document containing B.”

Hence the case model should separate **subject ID, source record, related third parties, and execution action**.

## 17. Priority, Deadlines, and Processing “Clocks”

### 17.1. Never Hardcode One Legal SLA for Every Right

Deadlines, start triggers, extensions, supplemental-info requests, and notice duties vary by applicable law. **Never take a familiar GDPR timeframe and apply it across the entire organization and every country.**

Case management should reference the vetted regime’s `deadline_rule`, separating receipt, verification, and statutory completion dates. User communications must accurately reflect determined progress and timelines.

### 17.2. Risk-Based Prioritization Without Dropping Low-Profile Rights

Provide fast-track escalation where immediate harm is possible:

- Automated decision about to impose adverse impact from disputed data.
- Sensitive data suspected leaked or misdisclosed.
- Marketing opt-out requests still triggering active sends.
- Children’s data shared unexpectedly.
- Recipients or export jobs about to transmit improper profiles.

Still, **“technically less urgent” never excuses missing statutory response deadlines**. Track every case, including pure information requests.

### 17.3. Milestones to Track

| Milestone | Purpose |
| --- | --- |
| `received_at` | When the organization received the request |
| `classification_at` | When preliminary triage completed |
| `verification_at` | When requester verification completed |
| `legal_assessment_at` | When rights conditions and exceptions were decided |
| `execution_started_at` | When fulfillment actions started |
| `downstream_verified_at` | When relevant destinations were reconciled |
| `response_sent_at` | When response was delivered via appropriate channel |
| `closed_at` | When required branches were fulfilled/recorded |

Timestamps are operational metadata. Recording every timestamp never proves work succeeded correctly; **evidence and actual outcomes** are required.

## 18. State Models for Cases and Sub-Requests

### 18.1. Case Statuses

| Status | Meaning |
| --- | --- |
| `received` | Received |
| `classifying` | Determining right/data/purpose |
| `awaiting_clarification` | Essential detail requires clarification |
| `verifying_requester` | Checking authority to receive/modify data |
| `assessing_rights` | Evaluating statutory conditions and exceptions |
| `in_execution` | Executing one or more branches |
| `verifying_execution` | Verifying systems and recipients |
| `ready_to_respond` | Findings compiled for communication |
| `responded` | Replied via appropriate channel |
| `closed` | Concluded per workflow with required evidence |

Never use `closed` to hide an unfinished sub-request. If part is denied or unfulfilled due to a valid exception, **record the rationale and respond per applicable rules**.

### 18.2. Per-Sub-Request Statuses

A sub-request may be:

- `pending_assessment`: no rights conclusion yet.
- `approved_for_execution`: direction and scope defined.
- `rejected_with_reason`: ineligible or blocked by approved exception.
- `executing`: running on systems.
- `partially_completed`: partly done; destinations/exceptions still pending.
- `completed_and_verified`: reconciled within scope.
- `awaiting_external_dependency`: awaiting recipient or external system output.
- `superseded`: replaced by a linked newer request without erasing history.

One completed sub-request can close individually while the parent case stays open for remaining branches. Give users **clear progress updates**, avoiding vague “done” messages while tasks remain active.

## 19. Case Data Model and Rights Catalog

### 19.1. JSON Example with Multiple Sub-Requests

```json
{
  "case_id": "DSR-20261130-0042",
  "subject_ref": "LEARNER-1042",
  "requester_type": "data_subject",
  "source_channel": "account_privacy_portal",
  "received_at": "2026-11-30T03:20:00Z",
  "classification_status": "provisional",
  "jurisdiction_review_status": "pending",
  "sub_requests": [
    {
      "id": "DSR-0042-A",
      "right_code": "ACCESS",
      "scope": "learning_progress",
      "status": "pending_assessment"
    },
    {
      "id": "DSR-0042-B",
      "right_code": "RECTIFICATION",
      "scope": "incorrect_course_score",
      "status": "pending_assessment"
    },
    {
      "id": "DSR-0042-C",
      "right_code": "POSSIBLE_RESTRICTION",
      "scope": "score_in_scholarship_decision",
      "status": "pending_assessment"
    }
  ],
  "case_owner_role": "privacy_request_team",
  "next_action": "verify_requester_and_applicable_rights"
}
```

This is **mock metadata**. `POSSIBLE_RESTRICTION` marks a branch needing evaluation, not a concluded enforceable right. Minimize fields, protect identifiers, and avoid broadcasting unneeded private text inside cross-system events.

### 19.2. Right-Code Catalog

Stable codes can be maintained:

```yaml
right_types:
  - INFORMATION
  - ACCESS
  - RECTIFICATION
  - ERASURE
  - RESTRICTION
  - OBJECTION
  - CONSENT_WITHDRAWAL
  - PORTABILITY
  - AUTOMATED_DECISION_REVIEW
  - COMPLAINT
  - PREFERENCE_CHANGE
  - ACCOUNT_CLOSURE
  - NEEDS_CLARIFICATION
legal_mapping_reference: approved_jurisdiction_rights_matrix
classification_policy_version: rights-triage-v2
```

**Not every code in the catalog is a “statutory right” everywhere.** Some represent product settings, complaints, or internal states. Codes aid routing, while the **legal mapping table** determines rights conditions and duties in concrete cases.

### 19.3. Store Conclusions Separately from Predicted Tags

A person or AI tool might suggest `ERASURE`, while assessment concludes the request is **UI hiding** or **account closure**. Keep two fields or events:

- `provisional_rights`: initial triage labels.
- `assessed_rights` or `resolution_plan`: owner-approved conclusion with grounds.

Never overwrite history in ways that hide why staff routed initially or why the conclusion changed.

## 20. Code Example: Preliminary Classifier

### 20.1. Why Treat This Strictly as a Suggester?

Keywords assist intake staff yet **miss negation, sarcasm, context, and compound intents**. The snippet below uses intentionally simple rules to show returning **multiple provisional labels**, not automated rights adjudication.

```javascript
const indicativeRules = [
  {
    tag: "ACCESS",
    phrases: ["view my data", "send me my data", "i want a copy"]
  },
  {
    tag: "RECTIFICATION",
    phrases: ["information is wrong", "fix birth date", "correct information"]
  },
  {
    tag: "ERASURE",
    phrases: ["delete my data", "delete my profile"]
  },
  {
    tag: "CONSENT_WITHDRAWAL",
    phrases: ["withdraw consent", "revoke consent"]
  },
  {
    tag: "OBJECTION",
    phrases: ["i object", "don't want ad targeting"]
  },
  {
    tag: "POSSIBLE_RESTRICTION",
    phrases: ["pause using", "don't use while checking"]
  }
];

function suggestTags(rawMessage) {
  const message = rawMessage.toLocaleLowerCase("en");
  const tags = indicativeRules
    .filter((rule) =>
      rule.phrases.some((phrase) => message.includes(phrase))
    )
    .map((rule) => rule.tag);

  return {
    provisionalTags: [...new Set(tags)],
    requiresHumanReview: true,
    classificationIsLegalDecision: false
  };
}

suggestTags(
  "The information is wrong. Don't use while checking and send me my data."
);
// Suggestions: RECTIFICATION, POSSIBLE_RESTRICTION, ACCESS
```

### 20.2. Mandatory Limitations to Understand

- Personal data in messages can be sensitive; **never send raw messages to external model services** without assessing purpose, grounds, recipients, and safeguards.
- Never grant or deny rights solely on keyword presence/absence.
- Test negation (“I **do not want** to delete data”), quoted text, dialects, typos, and multi-intent phrasing.
- Outputs are always **suggestions**, requiring controlled human or governed evaluation under law.
- Do not persist inferred tags as facts about the user; tag only the **case** for routing.
- Defend against duplicate requests, ticket flooding, and enforce role-based access control.

### 20.3. Using AI/LLM to Assist Triage

Tools extracting **intent, data, purpose, and ambiguities** can be evaluated. Still:

1. Supply minimum needed data, preferring approved environments.
2. Never treat LLM outputs as legal determinations.
3. Store original text securely, recording labels and triage rationale properly.
4. Defend against **prompt injection** inside user messages or attachments; never let request text alter access controls or policies.
5. Let staff edit tags, split/merge sub-requests, and log reasons.
6. Measure missed-rights errors, especially on complex phrasing or vulnerable groups.
7. Maintain manual intake fallback when models fail.

**The objective is never missing an individual’s intent**, not automating denials.

## 21. Routing by Responsibility and System

| Branch | Teams Typically Involved | Technical / Operational Action |
| --- | --- | --- |
| INFORMATION | Privacy, product owners, data governance | Describe processing flows, purposes, recipients, retention |
| ACCESS | Business data, security, support | Scoped retrieval, verification, third-party redaction, secure delivery |
| RECTIFICATION | Data owners, business ops, engineering | Check authoritative source, update, sync copies/derived outputs |
| ERASURE | Privacy, system owners, data | Assess valid retention, delete/de-identify, verify across scope |
| RESTRICTION | Privacy/legal, data engineering, product | Define restriction rules, block pipelines, track/lift holds |
| OBJECTION | Privacy/legal, purpose owners, marketing as needed | Evaluate grounds, stop or adjust processing per conclusion |
| CONSENT_WITHDRAWAL | Consent service, product, data/marketing | Log event, update state, halt relevant processing, sync recipients |
| PORTABILITY | Data engineering, security, privacy | Extract in-scope data, format, verify destination, transfer securely |
| AUTOMATED_DECISION_REVIEW | Decision process owners, ML, authorized reviewers | Trace decision, inspect data, review and revise when appropriate |
| COMPLAINT/INCIDENT | Privacy, security, specialized teams | Investigate, contain impact, identify accompanying rights |
| PREFERENCE_CHANGE | Feature owners, support | Update settings without silently altering legal bases or rights |

**One branch may involve several teams.** A **case owner** must remain accountable for aggregating replies so individuals are never bounced between silos.

## 22. Rights in Distributed Systems: Triage Alone Is Not Enough

### 22.1. One Right Can Touch Many Copies

A deletion or correction request can affect:

- Primary account tables and read replicas.
- Caches and search indexes.
- Support systems, CMS, and attachments.
- Analytics warehouses and exported files.
- Logs, queues, backups, and snapshots.
- Derived data such as scores, inferred profiles, or embeddings.
- Partners that received data under the relevant activity.

Know the **purpose and rights scope** before acting, because one data item may remain validly retained in one place while prohibited for another purpose elsewhere.

### 22.2. Never Run One Action and Declare Global Completion

Suppose staff click “Delete user” in the main app. That **does not prove** data was erased/de-identified across all in-scope stores, nor that retained records under valid obligations are handled strictly for permitted purposes.

Maintain a target list, execution statuses, approved exceptions, deadlines, and reconciliation evidence.

### 22.3. Derived Data

For labels, predictive scores, embeddings, or personal reports, determine:

- Does the output still relate to the data subject?
- From which sources was it generated?
- Does a source edit/deletion/restriction require updating or reviewing the output?
- Which decisions consume the output?
- Which parties received the data or inferences?

Neither “all models must be deleted” nor “models are never in scope” holds universally; assess data nature, law, and actual architecture.

## 23. Controlling Actions with Irreversible Impact

### 23.1. Misclassification Can Directly Cause Harm

- **Wrongful deletion** instead of restriction destroys evidence needed for a dispute.
- **Disclosing copies to the wrong person** instead of general info leaks private data.
- **Wrongful account closure** instead of halting ads disrupts service access.
- **Lifting restriction flags early** instead of fixing source records reinstates adverse decisions.
- **Exporting to unverified destinations** in portability causes leakage.
- **Wrongful denial** when classifiers drop a right harms timely rights exercise.

Irreversible or high-impact actions require **risk-proportionate verification of authority, data, and resolution conclusions**.

### 23.2. Pre-Execution Confirmation Pattern

An execution job should reference:

1. `case_id` and `sub_request_id`.
2. Assessed right/request type.
3. Verified subject and requester authority.
4. In-scope datasets, purposes, and systems.
5. Approved conditions/exceptions.
6. Planned action, expected outcome, and error handling.
7. Responsible owner/team and completion evidence.

Do not turn this check into collecting extra ID scans or signatures; its goal is **preventing mis-execution and recording approvals**, not gathering new personal data.

## 24. Notifications and Branch-by-Branch Replies

### 24.1. Users Need One Coherent Answer

For a three-branch case, the reply should clearly state:

- **Access branch:** which data was provided and via which secure channel.
- **Rectification branch:** which details were checked/updated and what still needs clarification.
- **Stop-marketing branch:** which activities stopped, and which purposes/channels remain validly active if explanation is needed.
- **Items not fully fulfilled:** reasons and appeal/follow-up rights/channels per rules.

Never write “processed per your request” without distinguishing outcomes, and never expose personal data inside unprotected reply emails.

### 24.2. Partial Fulfillment

If a user requests “delete all data” while certain records carry valid retention duties, explain:

- Which data categories were erased or stopped and within what scope.
- Which data remains retained, for what purpose, and usage limits under valid conditions.
- Retention period/criteria where required by regulation.
- Rights or mechanisms to request further review.

Never reply vaguely “cannot delete due to law” without specifying the actual obligation and data scope when rules require richer explanation.

### 24.3. Avoid Answering Rights with a Single FAQ Page

FAQs explaining rights and contact channels are helpful. Yet for individualized requests like “send my data” or “delete my location history,” pasting an FAQ link rarely fulfills **the substance of the request**.

## 25. Protecting Evidence and Classification Audit Trails

### 25.1. Two Distinct Trails

**Classification decision trail** records when the request was received/read, who or which tool suggested labels, what final label was approved, and why changes occurred if any.

**Execution trail** records which data was supplied, edited, deleted, restricted, or ported; which systems/recipients confirmed; and which exceptions applied.

A case tagged `ERASURE` never proves erasure occurred.

### 25.2. Minimal Audit Event Example

```json
{
  "event_id": "evt-dsr-20261130-0009",
  "case_id": "DSR-20261130-0042",
  "sub_request_id": "DSR-0042-B",
  "event_type": "classification_confirmed",
  "right_code": "RECTIFICATION",
  "classification_policy_version": "rights-triage-v2",
  "actor_role": "authorized_privacy_reviewer",
  "recorded_at": "2026-11-30T04:12:00Z",
  "case_reference": "protected-case-record"
}
```

IDs are completely fictional. Events need not repeat emails, birth dates, health details, or full complaint text; use role-restricted references to protected case records when investigation is needed.

### 25.3. Proper Retention Periods

Rights request records may need retention to **demonstrate how the organization handled requests**, resolve disputes, or meet specific obligations. However, **never retain all support transcripts and verification documents forever by default**. Define retention by evidence type, purpose, statutory requirement, and risk.

Auxiliary classifier logs (including AI prompts, inputs, and outputs) must also be audited against over-retaining personal data. Never mirror transcripts casually into general monitoring tools.

## 26. Practice Scenario 1: Learner Email Containing Four Requests

### 26.1. Content

> “My Lesson 5 score is wrong. Send me the data used to grade it, fix the score, and stop using this score for scholarship selection until review finishes. Also tell me which teachers received that result.”

### 26.2. Classification

| Content Segment | Provisional Tag | Assessment Tasks |
| --- | --- | --- |
| “Send me the data used to grade it” | ACCESS | Verify rights and provide eligible data, masking others’ data |
| “Fix the score” | RECTIFICATION | Reconcile submission source, update score and copies |
| “Don’t use score during check” | POSSIBLE_RESTRICTION | Assess statutory conditions, scholarship decision scope, pipelines to block |
| “Know which teachers received it” | INFORMATION, ACCESS | Determine recipient disclosures/scope under applicable rules |

### 26.3. Routing

- Academic team verifies submission logs and grading criteria.
- Privacy team assesses rights scope and mandatory disclosures.
- Data team checks gradebook tables, feature stores, and scholarship rosters.
- Scholarship decision owners exclude disputed data from out-of-scope use while safeguards apply.
- Intake coordinator aggregates outcomes into one coherent reply.

**Common pitfall:** Editing the grade on a profile screen and closing the case while the old score stays in scholarship tables and the access branch goes unanswered.

### 26.4. Clarities Required in Reply

Distinguish **provided data**, **reviewed/corrected grade**, **restriction scope (if applied)**, and **recipient disclosures within rights scope**. Never promise “every trace deleted” when the learner did not ask for deletion and may need records preserved as evidence.

## 27. Practice Scenario 2: Customer Stopping Marketing and Closing Account

### 27.1. Content

> “Stop sending promo SMS. I don’t use the app anymore—delete my account. But I still need invoices for warranty claims.”

### 27.2. Separating Intents

1. **Stop marketing SMS:** evaluate consent withdrawal, objection, or preference under applicable legal basis.
2. **Close account:** product workflow.
3. **Erase personal data:** determine which data the user wants erased, right conditions, and retention duties.
4. **Keep invoices for warranty:** assess retention purpose/conditions; avoid deleting records needed for the customer’s valid entitlements.

### 27.3. Handling Matrix

| Data / Flow | Possible Action | What Not to Assume |
| --- | --- | --- |
| Marketing SMS status | Halt flow per right/choice and sync vendors | Clicking one UI toggle suffices |
| Login credentials | Close/disable per workflow | Closing login means all data is erased |
| Ad profile | Assess erasure/cessation by purpose, conditions, and rights | Keepable just because invoices exist |
| Transaction / invoice records | Assess retention duties/needs for warranty and rules | All shopping data kept forever |
| Data recipients | Coordinate updates/deletion/restriction within scope | Sending one partner command equals done |

### 27.4. Lesson

**Stopping marketing, closing an account, erasure, and keeping invoices are distinct operations.** Proper triage honors cessation of unwanted processing without destroying records the user relies on for warranty rights.

## 28. Practice Scenario 3: Parent Requesting Child’s Data

### 28.1. Content

> “I am learner C’s parent. Send all chat history, delete the class photo showing my child, and tell me what info was shared with partners.”

Provisional branches:

- **ACCESS:** chat history.
- **ERASURE:** class photo or linked personal data.
- **INFORMATION:** sharing/recipients.
- **REPRESENTATIVE_VERIFICATION:** standing to act on the child’s behalf.

### 28.2. Issues to Evaluate

1. In what capacity and scope does the requester hold representative authority?
2. Do the child’s own rights, age, and circumstances affect disclosable scope?
3. Does chat history include data of teachers or other learners?
4. The class photo contains multiple children; what deletion/cropping/masking options honor the right while respecting others?
5. Which platforms and recipients received the photo or details?
6. What retention obligations or processing limits apply under law/policy?

**Never assume** parental status grants access to all private child records in every context, nor that deleting the entire group photo is the only valid option.

### 28.3. Lesson

Triage must record **multiple rights plus a representation verification step**. Workflows must prevent exposing classmates’ data while handling a seemingly simple request.

## 29. Practice Scenario 4: Automated Decision Complaint

### 29.1. Content

> “The system automatically rejected my application, even though my birth date and address are wrong. I want to know why and have a human review it.”

### 29.2. Branches

- **RECTIFICATION:** inaccurate data.
- **INFORMATION/ACCESS:** decision mechanics and related data within rights scope.
- **AUTOMATED_DECISION_REVIEW:** assess impact, rights, and authorized human-review workflow under applicable law.
- **POSSIBLE_RESTRICTION:** add only if requested or conditions apply; do not guess the user wants every activity halted.

### 29.3. Actions Before Replying

Determine **whether the final decision was solely automated or algorithm-assisted**, data sources, rule/model versions, authorized reviewer, and impact. Avoid two extremes: unconditionally exposing trade secrets or others’ data, and refusing every explanation simply because AI was involved.

**Lesson:** AI complaints frequently embed rectification or access rights. Siloed routing without coordination bounces the user around.

## 30. Testing Classification Accuracy

### 30.1. Minimum Test Cases

| Sample Request | Expected Recognition | Error to Avoid |
| --- | --- | --- |
| “I don’t want to delete my profile; just fix my birthday.” | RECTIFICATION | Tagging ERASURE on seeing “delete” |
| “Fix the score and don’t use it during checking.” | RECTIFICATION + POSSIBLE_RESTRICTION | Capturing only rectification |
| “Send me my data and say who it was shared with.” | ACCESS + INFORMATION | Exporting file only |
| “I withdraw ad consent, but still need order alerts.” | CONSENT_WITHDRAWAL + purpose scope | Blocking all notifications |
| “Delete account but keep warranty invoices.” | ACCOUNT_CLOSURE + ERASURE + RETENTION_REVIEW | Blindly deleting invoices |
| “Stop calling me.” | NEEDS_CLARIFICATION / purpose-based contact | Guessing erasure right away |
| “Explain why AI marked me ineligible.” | AUTOMATED_DECISION_REVIEW, INFORMATION | Sending generic FAQ |
| “I want my data to move to app B.” | PORTABILITY + ACCESS | Sending sensitive data unverified |
| “I’m student D’s mother.” | REPRESENTATIVE_VERIFICATION | Auto-granting full profile access |
| “I see data was leaked.” | INCIDENT_TRIAGE + COMPLAINT | Dropping into ordinary request queue |

### 30.2. Quality Metrics

Do not measure only single-label “accuracy.” Track:

- **Rights recall:** Are key branches missed in multi-intent messages?
- **Precision:** Are wrong rights or actions assigned, risking improper deletion/sharing?
- **Scope clarity:** Are relevant data, purposes, and subjects identified?
- **Verification safety:** Is any data disclosed prior to sufficient authority?
- **Editability:** Can staff adjust tags and log rationale?
- **Execution outcome:** Were rights actually fulfilled within scope rather than merely ticketing?
- **User-group impact:** Are requests from plain-language users, disabled users, children, or non-technical users missed?

### 30.3. Testing System Failures

Test classifier outages, duplicate submissions, emails with many attachments, expired login sessions, unresponsive vendors, stalled sub-requests, and follow-up messages changing scope. Systems must preserve **stable case IDs, never lose requests**, and offer manual fallback paths.

## 31. Security, Transparency, and Privacy by Design

### 31.1. Minimize Collection at Intake

Privacy forms should ask only what is needed to route, never forcing age, occupation, address, or ID uploads upfront before necessity is proven. Allow selecting topics or writing naturally, **without turning a rights dropdown into a barrier** requiring legal vocabulary.

### 31.2. Case Access Control

Cases may contain health, financial, dispute, child, or misconduct details. Not every marketing, engineering, or support employee needs full-text access. Share **scoped tasks**, using reference IDs to prevent spreading sensitive content.

### 31.3. Controlling Delivery Channels

Deliver data copies via protected channels; verify recipients, set link expiry where appropriate, and keep sensitive data out of email subjects, web logs, and URLs. For portability transfers, check destination authenticity and statutory transfer conditions.

### 31.4. Connecting to the Data Lifecycle

Erasure triage links to retention, archives, backups, exports, model outputs, and partners. Rectification triage links to data quality and authoritative sources. Restriction triage links to policy enforcement and distributed system state.

**Rights workflows are only as trustworthy as the data architecture supporting the tags applied.**

## 32. Privacy Impact Assessment for Request Handling Systems

Rights-management platforms themselves **process personal data**. Evaluate risks:

1. Automated tools reading sensitive complaints and sending text to external third parties.
2. Staff viewing or bulk-exporting rights cases.
3. Impostors obtaining data from an access request.
4. Classifiers misreading “do not delete” as an erasure order.
5. Processing restrictions missed by pipelines.
6. A child’s request processed like an adult’s.
7. Decision logs or verification documents retained too long.
8. Recipients failing to apply changes while the case gets closed.
9. Auto-responders claiming completion before confirmation arrives.
10. Status alerts leaking personal data over the wrong channel.

**PIA/DPIA or equivalent assessments** may be advisable or mandatory under specific conditions in applicable law. These supplement **legal-basis determination**, never granting permission to disclose data when conditions remain unmet.

## 33. Operational Data-Driven Improvement

Useful metrics include:

- Rate of **multi-branch** requests recognized accurately on first pass.
- Cases bounced between teams for lacking an owner.
- Tag corrections made during legal review.
- Verification-missing rate and root causes.
- Sub-requests fully reconciled against systems and partners.
- Out-of-scope handling or inconsistent response counts.
- Stage durations compared against **vetted deadline rules**.
- Missed requests coming from natural language, representatives, or multiple channels.

Favor **aggregate metrics** for improvement rather than building detailed behavioral profiles from request contents. Analyzing complaint text for secondary purposes also requires separate assessment of purpose and processing conditions.

## 34. Pre-Closure Checklist for Rights Cases

- [ ] Read the user’s **full intent**, not just picking one right from keywords.
- [ ] Split multi-intent requests into scoped sub-requests with assigned owners.
- [ ] Distinguished statutory rights requests from product settings, account closure, or pure complaints.
- [ ] Identified governing law and applicable right conditions/exceptions per branch.
- [ ] Verified individual/representative **proportionately** before sensitive actions.
- [ ] Recorded relevant data, purposes, systems, recipients, and timestamps.
- [ ] Never inferred erasure when the user only wanted to stop use or preserve evidence.
- [ ] Never turned consent withdrawal into halting unrelated validly grounded activities.
- [ ] Assessed whether source edits affect derived tables, caches, or automated decisions.
- [ ] Handled multi-person records and protected third-party rights.
- [ ] Execution relied on **reasoned approvals/conclusions**, not merely auto-triage tags.
- [ ] Reconciled outcomes across downstream systems, recipients, queues, and in-scope copies.
- [ ] Tracked and accurately communicated incomplete or partial items.
- [ ] Calculated deadlines and reply duties under applicable rules, not one global day count.
- [ ] Responses clearly explained outcomes for **each right** and next steps where relevant.
- [ ] Data copies delivered securely without leaking others’ details.
- [ ] Audit trail captures initial tags, final conclusions, actions, exceptions, and confirmations as needed.
- [ ] Restricted access, retention, and personal data inside the case record itself.
- [ ] Provided appeal/correction paths if triage or execution erred.
- [ ] Never closed cases merely upon dispatching work without confirmed required outcomes.

## 35. Common Misconceptions

**“Users must name the exact statutory right before we handle it.”** Wrong for responsible intake. Recognize true intent and map rights scope.

**“One email corresponds to one right.”** False. A single message can ask for access, rectification, restriction, and stopping marketing.

**“Deleting an account deletes all data.”** Not by default. Evaluate copies, derived data, retention obligations, and request scope.

**“Withdrawing consent means deleting data across all purposes.”** False. Scope depends on purpose, legal basis, and applicable duties.

**“Objection and restriction are the same thing.”** Cannot be assumed. Conditions and effects differ; some frameworks allow restriction while an objection is evaluated.

**“Seeing the user’s name in an email suffices to send their data.”** False. Verify delivery authority proportionately.

**“AI classifiers determine valid rights automatically.”** Never. Predicted tags aid triage, never replacing legal review and verification.

**“Tagging ACCESS means the access right is fulfilled.”** False. Data must be located, securely exported/displayed, and answered within scope.

**“Processors just forward requests without needing workflows.”** Cannot generalize. Duties depend on role, contracts, and law; intake protection and coordination still apply.

**“Sending a delete command to a partner means the partner deleted it.”** False. Distinguish sent, received, executed, and verified per conditions.

**“The system only holds statistics so rights never apply.”** Not necessarily. Evaluate re-identification risk, aggregation level, and source data.

**“We can return the full chat log because the user requested access.”** Not necessarily. Logs may hold third-party data or information protected under law.

**“A case can close when the first branch finishes.”** False while other branches remain open for action and response.

**“Every country sets the same deadline for all rights requests.”** False. Map specific rules and conditions.

**“To improve triage, store full texts of every request forever to train AI.”** Wrong. Request contents can be highly sensitive; any new purpose, retention, and safeguards require separate evaluation.

## 36. Self-Check Questions

1. Why is “stop using my data” insufficient to automatically open a deletion ticket?
2. An email asks to “send data, fix address, stop ads.” Which branches are needed?
3. Distinguish **to be informed** from **data access** using a location-history example.
4. Why might a grade-rectification request include a restriction branch during verification?
5. How are consent withdrawal and objection to processing similar and different?
6. Why should account closure and data erasure not be treated as one identical operation?
7. Someone wants to port data to a new service. What must be checked beyond file format?
8. A chatbot classifies “I do not want to delete” as ERASURE. What error is this and how do you prevent it?
9. In children’s cases, why check both representative capacity and the child’s rights?
10. An access request involves third-party information. What factors must the organization weigh?
11. Why does `classification_status=completed` not prove a right was fulfilled?
12. Which teams must engage when a user requests erasing data sent to a warehouse and partners?
13. Why separate **request receipt timestamp** from **requester verification timestamp**?
14. When a case holds four sub-requests, how do you avoid prematurely closing after one finishes?
15. Can GDPR deadlines be applied universally across all countries? Why or why not?
16. Why should an LLM classifier not send raw complaint text to external services unassessed?
17. If a user asks to fix data used to generate an AI score, which downstream outputs require review?
18. Someone suspects a breach while also wanting a copy of their file. How should it be classified?
19. What minimum details belong in an audit trail to account for triage and execution?
20. What should a multi-right response explain so the user understands the outcome?

**Suggested Answers:**

1. It may mean objection, consent withdrawal, restriction, erasure, or settings; inspect data, purpose, and intent.
2. ACCESS/INFORMATION as needed, RECTIFICATION, and OBJECTION or CONSENT_WITHDRAWAL/PREFERENCE_CHANGE depending on marketing basis.
3. To be informed asks about processing and recipients; access asks for specific location records linked to the person.
4. Wrong scores can keep causing harm during review; restriction rights must be evaluated under law.
5. Both can halt an activity, yet legal conditions and scope differ.
6. Disabling login does not address copies, retention, erasure, or secondary purposes.
7. Applicable right, data types, requester/destination verification, transfer security, and third-party data.
8. Negation error; enforce testing, provisional tags, human review, and edit safeguards before irreversible actions.
9. Age, representative authority, scope, and the child’s privacy interests vary by law and context.
10. Privacy rights, confidentiality, and scope of third parties’ details under applicable conditions.
11. Classification is only triage; assessment, execution, and reconciliation must follow.
12. Data engineering, system owners, privacy/legal, security where needed, and recipients.
13. Timestamps carry distinct operational and statutory duties; deadline calculation cannot be altered arbitrarily.
14. Track per-sub-request statuses and gate parent-case closure on all branches.
15. No; map concrete law, scope, right type, and exceptions.
16. Request text can hold sensitive data; sending externally is a new sharing/processing step needing valid conditions.
17. Derived tables, labels, predictive scores, decisions, and relevant recipients.
18. COMPLAINT/INCIDENT_TRIAGE alongside ACCESS; route appropriately and verify before releasing data.
19. Case/sub-request IDs, provisional and final labels, subject, timestamps, reviewer, scope, actions, exceptions, verification results.
20. Outcome per right, in-scope data/systems, pending or unfulfilled parts, reasons, and appropriate follow-up channels.

## 37. Key Takeaways

- **Rights classification** starts from individual intent and context, **not** blind keyword matching like “delete” or “consent.”
- **One request can contain multiple rights and choices**; split into owned sub-requests while synthesizing one consistent response.
- **Preliminary classification is not a legal conclusion.** Map applicable law, verify the requester, and check conditions/exceptions before executing.
- **Account closure, erasure, restriction, objection, consent withdrawal, and preference changes** may relate yet are never identical.
- **Privacy by Design** demands safety right at intake, case access controls, data minimization, secure reply channels, and reconciliation across copies, recipients, and derived data.
- **Rights are provably handled only when real work executes and is answered within scope**, not merely when a ticket is tagged or reassigned.
- Final question: **“From an everyday-language request, can we identify all relevant rights, accountable owners, data to process, and an outcome we can transparently account for to the individual?”**
