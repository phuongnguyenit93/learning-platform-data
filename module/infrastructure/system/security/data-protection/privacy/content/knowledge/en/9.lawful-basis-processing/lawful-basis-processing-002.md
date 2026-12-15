# Distinguishing Lawful Basis from Consent

**Chapter:** Lawful Basis for Processing  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle: purpose specification, data minimization, transparent notice, data subject rights, Privacy by Design, sharing governance, retention, deletion, and privacy impact assessment.

An online learning platform uses email addresses to create accounts, send security alerts, issue invoices, and send newsletters introducing new courses. A user may want to stop receiving advertisements while continuing to use their account and needing transaction details retained under applicable obligations. If the system only has a single `consent = true/false` flag for all activities, withdrawing consent might unnecessarily disrupt the service or, conversely, fail to stop marketing activities.

The root issue lies in a foundational confusion: **lawful/legal basis for processing** is the **legal reason permitting a personal data processing activity** under the relevant legal regime; **consent** is merely **one possible mechanism/basis**, carrying its own validity requirements. These two terms should not be used as synonyms.

> **Important note on legal scope:** Lawful bases, conditions, and exceptions differ across jurisdictions, sectors, points in time, and data categories. This lesson uses the **European Union's GDPR as a clearly identified example** when introducing the well-known six bases, without asserting that the list applies verbatim in Vietnam or every legal system. In real projects, one must verify currently effective texts, processing locations, involved data subjects, roles of the parties, and specific requirements before selecting a basis. This is educational material, not legal advice for a specific activity.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain **lawful basis**, **consent**, and the relationship between them.
2. Distinguish lawful basis from **purpose**, **transparency notice**, **terms of service**, **technical access permissions**, and **contractual authorization**.
3. Recognize the categories of bases within a specific legal framework such as GDPR, while avoiding imposing them onto other laws.
4. Assess when a consent mechanism is appropriate and which conditions must be checked for consent to be valid.
5. Model bases **per activity/purpose**, handle consent withdrawal, and tie controls to data collection, sharing, retention, and deletion.
6. Practice evaluating a learning platform scenario involving multiple purposes and multiple processing parties.

## 2. Three Different Questions: Doing What, Based on What, Explaining How?

When designing a feature involving personal data, separate three questions:

| Question | Concept | Example |
|---|---|---|
| **What is the data used for?** | **Processing purpose** | Using email to send a password reset link when requested by the learner. |
| **Why is that activity permitted under applicable law?** | **Lawful basis** | A basis identified and documented after analyzing necessity, service relationship, and legal regime. |
| **What is the individual informed of, and what rights/choices do they have?** | **Transparency, notice, and rights** | Explaining how email is processed, recipients, retention period, request channels, and related choices. |

**Consent**, if selected as the basis for an activity, belongs squarely in the second question and must have its corresponding validity conditions verified. The statement "the user read the policy" only describes an interaction with a notice; **it does not prove valid consent was obtained**. The statement "the company needs data to grow the business" describes a business motive; **it is not yet a lawful basis**.

### Distinguishing from Terms of Service and Access Control

- **Terms of Service:** governs the service usage relationship. Accepting terms does not automatically turn every data processing operation in the system into a consent-based activity.
- **Privacy notice:** aims to explain processing activities; a notice does not create a lawful basis on its own or replace the requirement to obtain consent when mandated by law.
- **Technical access permissions:** an employee having read access to a database table does not mean the organization has a valid basis to use that data for any arbitrary purpose.
- **Vendor contracts:** help delineate processing scope and obligations; they do not automatically establish a complete lawful basis for every processing activity involving an individual's data.

An organization may describe purposes very clearly and secure data very well, yet still need to determine **which lawful basis covers the processing activity** under applicable regulations. Conversely, an appropriate basis does not exempt an organization from data minimization, transparency, security, and timely retention requirements.

## 3. Lawful Basis Is a Broader Concept Than Consent

A **lawful basis** is the legal ground required for **a specific processing activity**. It should not be chosen intuitively, by table name, or because a product "always uses consent." One must examine:

1. **Which legal system applies** to the activity, organization, group of individuals, and data?
2. What is the **actual purpose** and specific processing operation?
3. Do the **data subject group and data categories** carry any additional requirements?
4. Are the **conditions of each basis** met in practice?
5. **Who determines the purposes, who processes on instructions**, and who is accountable for substantiating the decision?

In legal regimes that permit multiple bases, **consent is not always mandatory or the most appropriate choice**. For instance, one should not by default require an "I agree" button to execute every transaction requested by the user or to fulfill a genuine legal obligation—but that only holds when the applicable legal regime permits another basis and that basis's conditions are satisfied.

### Why Does Choosing the Wrong Basis Create Risk?

If an organization advertises that data is used only when the user consents, while the service continues processing regardless of refusal, the choice mechanism risks being **deceptive or meaningless in practice**.

If a system defaults to another basis to conduct advertising unnecessary for the service, the organization may bypass specific requirements for consent or choices under applicable law.

If HR records are processed under "consent" in a context where employees cannot genuinely refuse without suffering detriment, voluntariness may be questioned in legal regimes requiring freely given consent.

Therefore, basis decisions must be recorded **per activity**, stating the rationale and conditions—not attached as a static label to an entire user or organization.

## 4. Example of Six Bases Under GDPR — Not a Global List

**GDPR, Article 6(1)** is an example of a regime prescribing multiple bases for processing ordinary personal data. The following table aims to **distinguish the nature of bases within GDPR**; do not use it as a ready-made checklist for Vietnamese law or other regimes.

| Basis in GDPR | Core Idea | Illustrative Scenario | Common Mistake |
|---|---|---|---|
| **Consent** | The data subject freely, specifically, informedly, and unambiguously expresses wishes for a defined purpose and meets applicable conditions. | Subscribing to an optional marketing newsletter, where consent is appropriate and validly implemented. | Bundling all purposes into one checkbox; making withdrawal difficult. |
| **Contract — necessary to perform a contract or pre-contractual steps at request** | Processing is **genuinely necessary** for a contract with the data subject or pre-contractual measures at their request. | Using necessary info to provision a course purchased by the buyer. | Assuming that writing an activity into Terms of Service makes it necessary for the contract. |
| **Legal obligation** | Processing is necessary to comply with a **genuine legal obligation** applying to the controller. | Retaining certain transaction records under relevant statutory obligations. | Calling internal policy or management preference a "legal obligation." |
| **Vital interests** | Processing is necessary to protect a person's life/vital interests under GDPR's strict conditions. | A life-threatening emergency requiring use of appropriate information. | Using it for normal operations or business optimization. |
| **Public task / official authority** | Processing is necessary to perform a task in the public interest or exercise official authority vested under law. | An authority assigned a processing task under a corresponding legal basis. | A private business declaring its own activity "beneficial to society" as sufficient. |
| **Legitimate interests** | There is a legitimate interest, processing is necessary, and it must be balanced against the individual's rights and interests under GDPR conditions. | Certain anti-fraud or security protection activities after factual assessment. | Failing to perform interest, necessity, and balancing tests; treating this as a default basis for all tracking. |

**Key limitations of the GDPR example:**

- Article 6 is not the **entire** story. Certain special data categories and specific activities may have **additional conditions**, such as GDPR Article 9 on special categories of personal data; an Article 6 basis alone is not enough to conclude processing is permitted.
- For "legitimate interests," one cannot merely write "company interest": one must analyze the **interest**, **necessity**, and **balancing of rights/interests**; this basis also has specific restrictions for public authorities performing their tasks.
- For "contract," not all analytics, advertising, or extra profiling become "necessary" simply because the organization writes them into a contract.
- Requirements regarding **cookies, electronic communications, children, employment, and international data transfers** may stem from supplementary rules. Do not infer that picking an Article 6 basis satisfies all other obligations.
- In some jurisdictions, the list and lawful conditions can **differ substantially**. One must map applicable law rather than copying all six rows verbatim.

## 5. What Is Consent and Why Is It Not Just a Checkbox?

In regimes with strict consent standards like GDPR, valid consent must satisfy core elements: **freely given**, **specific**, **informed**, and **unambiguous indication of wishes**; at the same time, the organization must be able to **demonstrate** it and provide a **withdrawal** mechanism as required by the applicable regime.

| Component | Verification Question | Problematic Manifestation |
|---|---|---|
| **Freely given** | Does the individual have a real choice without being forced to trade unrelated rights or suffer inappropriate detriment? | Requiring consent to non-essential ads in order to use basic features, when legal conditions do not permit it. |
| **Specific** | Does the individual know which purposes and activities they are consenting to? | A single tick for marketing, detailed analytics, sharing with all partners, and future purposes. |
| **Informed** | Is there a clear explanation of the processor/controller, data, purposes, and other necessary info? | Consent button does not disclose that data will be used to build behavioral profiles. |
| **Unambiguous** | Is there an appropriate affirmative action demonstrating intent? | Silence, pre-ticked boxes, or assuming continued site browsing equals consent where an explicit action is required. |
| **Demonstrable** | Is there evidence of the choice, notice content, and relevant timestamp? | Storing only `true` without knowing which notice version the user saw. |
| **Withdrawable** | Is there a withdrawal channel meeting legal conditions and enforced by systems? | Allowing opt-in with one click while requiring multiple phone calls to withdraw, or lacking sync mechanisms. |

Certain activities or data types may require a **more explicit form of consent, representative consent, or special conditions** under applicable law. Do not label an ordinary button "explicit consent" without verifying the conditions and means of proof.

### Two Interactions That Look Similar but Mean Different Things

**A — Acknowledging a notice:** "I have read the privacy notice." This is not automatically consent for every purpose.

**B — Opting into optional processing:** "I want to receive emails introducing new courses as described." This can be an affirmative action expressing intent for a clear purpose, provided all consent conditions under applicable law are met.

Do not use a button saying "I agree to terms, policies, and all data activities" as a substitute for separating purposes and lawful bases.

## 6. When Might Consent Be Inappropriate?

Simply because a checkbox is easy to build in the UI does not mean an organization should pick consent for every purpose.

### Relationships with Imbalance of Power

In an employment relationship, an employee may find it difficult to refuse an employer's data processing request without fearing consequences. If choosing consent under a regime requiring voluntariness, one must verify whether the employee has a **genuine choice** and can refuse/withdraw without inappropriate detriment.

**Example:** logging administrative accounts to detect security incidents may need evaluation under a basis related to system protection under applicable law; one should not assume employees consented merely because they were issued a company laptop. Using those logs to evaluate productivity is a **different purpose** requiring separate review.

### Activities That Must Continue Even If the Individual Withdraws Consent

If an organization must retain transaction data under a genuine legal obligation, saying "we only keep invoices if you consent" can create false expectations. Before requesting consent, determine **whether the activity truly depends on that choice**.

If data is processed to perform a feature requested by the individual and the law permits another appropriate basis, the organization should accurately state the processing basis and individual rights rather than creating a purely symbolic consent button.

### Reducing the Issue to "Did They Bother Clicking a Button?"

An individual consenting does not independently prove that:

- The purpose is specifically defined and lawful.
- Every data field is necessary.
- Every recipient is permitted to reuse the data for its own purposes.
- Data can be retained indefinitely.
- An erasure or objection request will automatically be handled without assessing conditions.

Consent is a necessary condition for certain activities, **not an exemption from other data protection principles**.

## 7. Evaluating Lawful Basis per Activity, Not per Database Table

An application uses `users.email` for four activities:

| Activity | Purpose | What Must Be Determined About Basis | Operational Separation |
|---|---|---|---|
| **Login and password reset** | Authenticate and help learners access accounts. | Basis suited to service delivery and current legal conditions. | Independent of newsletter preference unless there is a valid reason. |
| **Sending invoices / receipts** | Complete transactions or related obligations. | Examine contractual relationship, actual legal obligation, and applicable conditions. | Retained under transaction rules, not marketing flags. |
| **Critical security alerts** | Protect accounts and notify essential security events. | Assess necessity and appropriate basis under law. | Distinct from promotional or marketing emails. |
| **New course newsletter** | Send optional marketing content. | Assess consent requirement or other lawful mechanism under applicable rules, including e-marketing rules. | Has choice and properly scoped stop mechanism. |

**A single data column does not have a single basis across all purposes.** Conversely, one purpose may use multiple fields with differing protection requirements. Basis selection belongs in the **record of processing activities** and links to the data inventory, storage locations, and consuming systems.

### B2B Implications

A company purchasing learning accounts for its employees does not mean the platform can automatically use their individual progress for targeted ads or productivity scoring. One must separate:

- Delivering courses under the enterprise program.
- Generating progress reports within the defined scope.
- Marketing activities independently decided by the platform.
- HR activities where the enterprise uses learning outcomes for workforce management.

Each activity may have a different **decision-maker, basis, and accountability**. A B2B contract does not automatically answer every question regarding learners' data rights.

## 8. Practical Workflow for Selecting a Lawful Basis

### Step 1 — Identify the Applicable Legal System

Clarify where the organization operates, the groups of individuals, processing activities, data categories, and territorial/material scope of regulations. Do not start from a "pick 1 of 6" table before confirming the legal system actually recognizes those bases.

### Step 2 — Write a Truly Specific Purpose

Replace "for business purposes" with something like: "Use the email address provided by the learner at registration to send a password reset link upon their request." The clearer the purpose, the more meaningful the necessity and basis assessment becomes.

### Step 3 — Identify Operations, Data, and Data Subjects

Specify collection, use, transfer, storage, inference, or deletion; which data types; about whom; and in what relationship (B2C, B2B, employees, partners). Check special conditions for children, special categories of data, or high-impact activities.

### Step 4 — Evaluate Conditions of Potentially Applicable Bases

If the law provides multiple bases, check specific conditions, necessity, and boundaries of each. If using consent, verify genuine choice, full information, expression mechanism, and withdrawal. If using another basis, establish justification and supporting records—not just renaming a label.

### Step 5 — Document the Decision, Without Confusing It with a Notice

Record the **basis, rationale, activity scope, conditions to maintain, decision-maker, policy version, and review owner**. Then build notices and rights/choices UI consistent with the decision.

### Step 6 — Map to Technical Controls

The system collects only needed data, sends only to identified recipients, segregates activities by purpose, restricts access, and applies retention/deletion rules. For consent, manage choice records and propagate withdrawal decisions to linked systems.

### Step 7 — Review Upon Changes

Adding purposes, vendors, data categories, AI features, or sharing mechanisms must trigger reassessment. **Do not switch an activity from "consent-based" to another basis merely to bypass a withdrawal decision**; assess conditions, transparency, fairness, and timing substantively.

~~~mermaid
flowchart TD
    A["A specific processing activity"] --> B["Identify applicable law, data subjects, data types"]
    B --> C["Purpose, necessity, risks"]
    C --> D{"Which bases are legally permitted and fit conditions?"}
    D -->|"No clear basis yet"| E["Do not deploy; reassess or redesign"]
    D -->|"Options exist"| F["Check conditions, choices, transparency, and extra obligations"]
    F --> G{"Conditions met and demonstrable?"}
    G -->|"No"| E
    G -->|"Yes"| H["Record basis per activity and version"]
    H --> I["Enforce data limits, access, sharing, retention/deletion, rights"]
    I --> J["Review when purpose or context changes"]
~~~

The diagram is a **verification workflow**, not a machine that automatically produces legal conclusions. Some activities may require multiple layers of conditions beyond an ordinary processing basis.

## 9. Misconceptions About One Activity Having "Multiple Bases"

Two scenarios must be distinguished:

**Scenario A — One record serves multiple distinct purposes.** Email is used for account management and newsletter delivery. Each activity can be evaluated with its own basis under applicable law; withdrawing newsletter consent does not necessarily eliminate the basis for account management.

**Scenario B — A single purpose is simultaneously tagged with all bases as backups.** For example: a marketing newsletter is declared "based on consent; if consent is withdrawn, automatically switch to legitimate interests." This design risks rendering individual choice meaningless, lacking transparency, and failing to meet actual conditions of the new basis.

Do not "sprinkle" multiple basis labels onto the same activity just to avoid checks. One must identify the **appropriate basis, evaluated and disclosed at the time of processing**, along with transition rules that have genuinely independent grounds. Exceptions and situations permitting another basis must be reviewed under the corresponding law, not via a configuration toggle.

### Basis and Retention Obligations May Differ from the Original Activity Basis

A transaction may be carried out within a service relationship, while certain resulting records must be retained under a separate obligation. When a customer stops using the service, records legitimately required to be retained should not be deleted; at the same time, record retention obligations must not be used as an excuse to retain all unrelated activity history indefinitely.

## 10. Withdrawing Consent: What Must Happen in the System?

**Withdrawal of consent** is an event tied to a **specific consent-based purpose/activity**. Handling depends on conditions and effect under applicable law; in the GDPR example, withdrawal generally does not invalidate the lawfulness of processing carried out on the basis of consent before withdrawal, yet consent-based operations must be evaluated to stop further processing appropriately.

Separate the state layers:

| Layer | Example | Do Not Confuse With |
|---|---|---|
| **Choice state** | `MARKETING_EMAIL = WITHDRAWN`. | Full account lock/deletion flag. |
| **Operational state** | Stop sending newsletters, stop syncing new recipients. | Only changing settings UI without halting backend processing. |
| **Data state** | Determine whether marketing data must be deleted, restricted, or partially retained under a valid basis. | Deleting all transaction data belonging to other purposes. |
| **Workflow state** | Request received, syncing, completed, or partially failed. | Declaring completion before vendors finish processing. |

### A Consent Withdrawal Handling Flow

~~~mermaid
flowchart TD
    A["User withdraws consent for purpose P"] --> B["Record choice, timestamp, and version"]
    B --> C["Block new processing relying on consent P"]
    C --> D["Sync CRM, queues, partners, marketing tools"]
    D --> E{"Have all in-scope endpoints responded?"}
    E -->|"Not yet"| F["Track errors, reconcile, apply safeguards"]
    F --> D
    E -->|"Yes"| G["Assess remaining data and applicable rights"]
    G --> H["Confirm outcome and respond appropriately"]
~~~

A reliable system must handle **emails already queued prior to withdrawal** but not yet sent: there must be a mechanism checking choice status at send time or an equivalent control. Updating a checkbox without addressing downstream pipelines fails to achieve the actual goal.

### Avoid Two Extremes

- **"Withdrawing consent means deleting everything immediately"**: inaccurate for all data types; must classify purposes, bases, valid retention obligations, and scope of rights.
- **"Withdrawing consent is just hiding the newsletter button"**: also insufficient if the system continues profiling or sharing data for the very purpose withdrawn.

Consent should be withdrawable **by purpose and within a meaningful scope**, with clear information on practical consequences.

## 11. Recording and Demonstrating Consent Without Over-Collecting

When consent is the chosen basis and the law requires demonstrability, the organization must retain **appropriate evidence**, without creating an unbounded tracking warehouse of every click.

| Potentially Needed Info | Purpose | Limits to Consider |
|---|---|---|
| Subject / account reference ID | Tie the choice to the right person. | IDs can still be personal data; protect mapping tables. |
| Purpose ID and description version | Know what the individual chose. | Do not use one flag for multiple different purposes. |
| Choice status | Distinguish granted, declined, withdrawn, or not yet chosen. | Never treat `UNKNOWN` as `GRANTED`. |
| Timestamp and channel | Determine when and how the event occurred. | No need to automatically collect GPS location or device fingerprint just to record a choice. |
| Notice / form reference | Prove which content the user saw. | Store text version or reference; do not duplicate raw personal data. |
| Sync result | Verify services/partners enforced the status. | Limit user logging; enforce retention and access controls. |

An example **choice event** can be represented as:

~~~json
{
  "event_id": "choice_evt_81c",
  "subject_ref": "learner_ref_2401",
  "purpose_id": "MARKETING_EMAIL",
  "decision": "WITHDRAWN",
  "notice_version": "notice_4",
  "interface_version": "preferences_2",
  "channel": "account_settings",
  "occurred_at_utc": "2026-11-30T03:00:00Z",
  "correlation_id": "consent_sync_31f"
}
~~~

Values are hypothetical. Records must have access control, time limits, and not become a new source for behavioral exploitation. **Consent evidence** must be proportionate to the activity and rules, not implicitly requiring collection of extra sensitive information.

### Do Not Use a Single Boolean Flag

States like `NOT_ASKED`, `DECLINED`, `GRANTED`, and `WITHDRAWN` carry different meanings. The system must also account for **validity by purpose, version, timestamp, and consent conditions**. A contextless `true` flag cannot answer what the user consented to or whether they withdrew consent.

## 12. From Basis Records to Technical Controls

The goal of Privacy by Design is not storing a pretty document, but creating enforceable bindings among **purpose**, **basis**, **data**, **access rights**, **recipients**, and **lifecycle**.

### Metadata Template for a Processing Activity

~~~yaml
processing_activity_id: PR-EMAIL-04
purpose_id: MARKETING_EMAIL
description: Send course newsletters to newsletter subscribers
subject_group: registered_learners
data_categories:
  - email_address
  - email_preference
source: account_preferences
legal_regime: verify_applicable_law_before_implementation
legal_basis:
  candidate: consent
  review_status: requires_contextual_legal_review
  decision_owner: privacy_legal
consent_controls:
  purpose_specific: true
  default_without_grant: do_not_send
  withdrawal_channel: account_preferences
recipients:
  - contracted_email_service_if_approved
access_scope: approved_marketing_and_delivery_services
retention_rule_ref: to_be_approved
privacy_notice_ref: to_be_approved
rights_workflow: privacy_request_process
reassessment_triggers:
  - new_purpose
  - new_data_category
  - new_recipient
  - material_change_in_legal_conditions
~~~

This is a **governance structure template**, not a self-proving compliance configuration; values like `requires_contextual_legal_review` and `to_be_approved` represent unfinished work. The `candidate: consent` field must not be interpreted as an effective decision before verification under applicable law and context.

### Pseudocode Check Before Sending a Newsletter

~~~text
function maySendMarketingEmail(subjectRef, purposeId, message):
    spec = loadCurrentApprovedProcessingActivity(purposeId)
    assert spec.purpose == "MARKETING_EMAIL"
    assert spec.isAuthorizedForThisOperation

    if spec.legalBasisRequiresConsent:
        choice = getEffectiveConsentDecision(subjectRef, purposeId)
        if choice != "GRANTED":
            return DENY

    if isSuppressedOrUnsubscribed(subjectRef, purposeId):
        return DENY

    if message.dataFields exceed spec.allowedFields:
        return DENY

    if not authorizedRecipientAndDeliveryChannel(spec):
        return DENY

    return ALLOW
~~~

This is merely illustrative pseudocode. In a real system, one must handle consistency across services, caches, queues, duplicate events, latest withdrawal states, exceptions, and anti-resend protections. **Do not infer a lawful basis solely from a config variable**: the legal determination is an input for engineering enforcement, not the default outcome of a code branch.

## 13. How Does Lawful Basis Relate to Retention, Sharing, and Individual Rights?

Choosing the right basis is not the final step. Each activity must be managed until the data no longer serves a valid purpose or retention basis.

| Aspect | What Must Be Designed | Example |
|---|---|---|
| **Data minimization** | Collect only fields genuinely required for the purpose. | A newsletter only needs the recipient address and relevant preference, without automatically pulling detailed learning history. |
| **Transparency** | Accurately disclose purposes, basis, recipients, rights, and other required information. | Separate invoice delivery notices from optional advertising choices. |
| **Sharing** | Define recipient roles and conditions; block unassessed independent purposes. | An email provider cannot independently use the list for its own ads without an appropriate basis and conditions. |
| **Retention** | Set duration/criteria and deletion mechanisms per purpose, accounting for valid retention obligations. | Marketing status must stop; transaction data may follow a separate retention schedule. |
| **Data subject rights** | Provide processes for access, rectification, deletion, restriction, objection, consent withdrawal, or corresponding rights under law. | A person withdrawing marketing consent can still request access to data kept for other purposes. |
| **Impact assessment** | Review risks, less intrusive options, and need for PIA/DPIA where appropriate. | Analyzing learning behavior to score employees has a different impact from sending course announcements. |

### Data Subject Rights Are Not Only for "Consent-Based" Data

Users may hold certain rights over data processed on **other bases**, under the conditions of applicable law. Systems should not be built to allow viewing, editing, or deleting only tables flagged with consent. Conversely, the scope and exceptions of a specific right may **depend on the basis, purpose, or data category**, so the system must support evaluation rather than blindly deleting everything.

In GDPR, for instance, withdrawing consent and the right to object are **distinct mechanisms** with separate conditions; they should not be collapsed into a single "delete consent" operation across all activities.

## 14. Data Categories and Relationships Requiring Special Attention

### Potentially Sensitive Data

For health data, biometrics for identification, intimate personal life information, or data categories under special protection regimes, **additional conditions** beyond an ordinary basis may be required. In the GDPR example, satisfying Article 6 does not replace applicable Article 9 conditions. Do not infer that "having consent" automatically allows processing every type of sensitive information.

### Children and Represented Persons

Age thresholds, representation conditions, and forms of consent can differ by service type and regulation. A checkbox ticked by a user does not automatically prove they have legal capacity to consent in all cases.

### Employees

Ability to refuse, withdraw consent, and power balance must be carefully assessed. An HR department should not obtain a signature for "consent to all current and future data activities" as a blanket basis for attendance, payroll, monitoring, and marketing.

### Third-Party and Partner Data

A support ticket submitted by a learner may contain names, photos, or emails of other people. **The ticket submitter** does not automatically have authority to consent on behalf of everyone whose data appears inside. Scope must be restricted, accountability assessed, and data handled appropriately per data type.

## 15. End-to-End Scenario: A Learning Platform with Five Activities

**Context:** LearnHub serves retail buyers, enterprise-provisioned B2B accounts, and support staff. The Product team is preparing changes to the learner experience. The table below is a **preliminary assessment for review**, not an approved list of bases.

| Activity | Purpose | Basis Assessment Direction | Control Signals Needed |
|---|---|---|---|
| **A. Create learning account** | Provide login access, store purchased courses. | Check service-aligned basis under applicable law; in GDPR example, contractual necessity may require analysis. | Do not bundle advertising as a mandatory condition when inappropriate. |
| **B. Send invoices and retain records** | Complete transactions, fulfill related obligations. | Determine contract, actual legal obligation, and corresponding conditions. | Do not accidentally delete required records when user withdraws marketing consent. |
| **C. Send course newsletter** | Promote courses to defined recipients. | Assess consent or other appropriate mechanism under data and e-communications rules. | Separate choice, no pre-ticked boxes where disallowed, easy withdrawal, provider sync. |
| **D. Detect anomalous logins** | Protect accounts and systems. | Assess appropriate security basis; if considering legitimate interests under GDPR, analyze conditions and balancing. | Minimal logs, restricted access and retention, never covertly use for employee scoring. |
| **E. Predict dropout risk for enterprise managers** | Infer individual status to support or manage learning. | Assess new purpose, LearnHub/enterprise roles, appropriate basis, data conditions, and impact. | High risk of surveillance, misinference, out-of-expectation use; check PIA/DPIA need. |

### Product Request: "One Checkbox Is Enough"

The UI team proposes that upon account creation, learners tick:

> "I agree to the Terms of Service, Privacy Policy, receiving notifications, promotional emails, behavioral analytics, sharing data with partners, and all related purposes."

**Analysis:** this proposal bundles fundamentally different activities, fails to clarify basis per purpose, and may fail to offer a meaningful choice. Even if a person ticks it, the organization still must check the conditions of each activity. The fix is not adding a longer legal paragraph to the same checkbox, but **building a purpose–basis matrix, separating mandatory and optional interactions, and defining corresponding notices and rights**.

### Operations Request: "Customer Withdrew Consent, So Delete Everything"

A learner unsubscribes from the newsletter but still has active courses and transactions requiring record retention. The **appropriate response** is to identify exactly which activities are affected by the withdrawal, halt operations within that scope, sync recipients, and assess marketing data for further handling; records belonging to other purposes are governed by their own bases, retention periods, and rights.

### Data Request: "We Already Have Logs, Let's Use Them to Score Employees"

Security logs have their own purpose. Using logs to evaluate productivity is a different activity affecting other individuals or employment relationships. One must determine the new purpose, basis, necessity, risks, transparency, and refusal options where applicable; **do not reuse data merely because it already exists**.

## 16. Sample Matrix: Purpose, Basis, and Accountability

A governance record should reflect **each individual activity** rather than a single flag on a user profile.

| Field | Question to Answer | Illustrative Example |
|---|---|---|
| **Activity ID** | Which activity is being evaluated? | `PR-EMAIL-04`. |
| **Purpose** | What is the specific outcome of processing? | Send newsletters for subscribed courses. |
| **Subject group** | Whose data is involved? | Learners subscribed to newsletters. |
| **Data categories** | Which fields are collected/retained? | Email, newsletter preference, appropriate choice evidence. |
| **Law/regime** | Which texts and conditions apply? | Must be verified, including version/effective status. |
| **Lawful basis decision** | Which basis, why, evaluated by whom? | Consent option, pending contextual verification. |
| **Consent controls if relevant** | How do users opt in/withdraw? | Settings page, syncing status to email sender. |
| **Recipients and roles** | Transferred to whom, in what role? | Email delivery service under contractual terms. |
| **Notice and rights** | Which notice and rights channels apply? | Link to notice version, preference management page. |
| **Retention and deletion** | Kept how long, deleted/restricted how? | Per approved policy and purpose end point. |
| **Review and owner** | Who decides, when must it be reviewed? | Privacy/Legal and Product; upon adding marketing channels or partners. |

Some activities may require **dedicated assessment evidence**, such as reviewing the balancing test under GDPR when choosing legitimate interests, or an impact assessment for high-risk processing. Do not leave the "basis" column blank and treat it as met, nor write "consent" without knowing who consented to what.

## 17. Risks When Changing Basis After Deployment

Basis decisions may change when laws, purposes, or business operations evolve. However, one must avoid this pattern:

1. Original purpose relies on consent.
2. User withdraws consent.
3. System automatically switches the same activity to another basis.
4. Processing continues as if nothing happened.

Such a flow can render choice meaningless, lack transparency, or fail to satisfy the actual conditions of the new basis. One must **distinguish a new activity with a genuinely independent basis** from **relabeling to bypass an individual's decision**. Any change requires proper analysis and approval, notice, timing restrictions, and technical enforcement.

Do not "retroactively" rewrite a basis decision by overwriting history. Explicitly record **the basis used at each point in time**, rationale, validity, and legitimate transition steps, so audits are possible when rights requests or incidents arise.

## 18. Common Misconceptions

1. **"Every personal data processing operation requires consent."** Not a globally true rule; many legal systems have other bases/exceptions, though conditions must be properly established.
2. **"If we asked for consent, it is definitely lawful."** No. Validity of consent, purpose, necessity, transparency, and additional conditions must all be verified.
3. **"Reading the privacy policy is consent."** Providing/reading a notice does not prove a valid affirmative consent action.
4. **"Accepting Terms of Service permits all analytics and ads."** Contractual terms do not automatically make every activity necessary for contract performance.
5. **"Lawful basis is the same as purpose."** Purpose answers "doing what"; basis answers "why is it permitted" under law.
6. **"A vendor contract is a basis for all personal data."** One must examine purpose, roles, and processing conditions per activity.
7. **"Withdrawing consent must delete all data."** Further handling depends on purposes, genuinely independent bases, retention obligations, and statutory rights.
8. **"Withdrawing consent just means turning off a UI checkbox."** Related processing must stop and systems/recipients within scope must be synchronized.
9. **"Just use legitimate interests so we don't have to ask users."** This is not a universal basis; under GDPR it has specific conditions and a balancing test and cannot be picked arbitrarily.
10. **"Publicly available data needs no basis."** Public data can still be personal data, subject to requirements and exceptions under applicable law.
11. **"One person's consent allows using other people's data in a file they uploaded."** Authority to represent every individual appearing in the data cannot be assumed.
12. **"One consent boolean suffices for all purposes."** Status must tie to purpose, context, version, timestamp, and enforcement.
13. **"Once a basis is picked, no need for minimization or deletion."** Purpose, minimization, transparency, security, retention, and rights must still be addressed.
14. **"The law where the company hosts its servers is the only law to check."** Applicability can depend on many other factors; must be determined per actual regulations.

## 19. Practical Exercises with Suggested Answers

### Question 1. Do Consent and Basis Mean the Same Thing?

**Scenario:** a technical spec states: "Lawful basis = user checked checkbox."

**Suggested answer:** Insufficient. Consent is only one possible basis when applicable law permits it and validity conditions are met. One must identify the activity/purpose, legal regime, scope of choice, evidence, and withdrawal capability. Other purposes may have different bases assessed separately.

### Question 2. One Checkbox for Login and Newsletter

**Scenario:** the system locks the account if a user unchecks "I receive promotional emails."

**Suggested answer:** One must examine whether sending promotions is genuinely necessary for the service, consent conditions, and applicable rules. If it is an optional activity, tying it to access to unrelated functionality can undermine voluntariness. Separate the choice and the processing flows.

### Question 3. User Withdraws Consent Yet Still Needs Invoices

**Scenario:** a learner withdraws marketing consent and requests a copy of a paid invoice.

**Suggested answer:** Stop marketing operations within the relevant scope; examine invoice data under its genuinely independent purpose and basis. Withdrawing marketing consent does not automatically mean invoice data must be deleted; simultaneously, do not use invoice data for marketing outside permitted conditions.

### Question 4. Using Security Logs to Monitor Productivity

**Scenario:** an organization already has login logs to protect accounts and now wants to rank employees by minutes online.

**Suggested answer:** This may be a new purpose with different risks and employment dynamics. Must determine necessity, appropriate basis, transparency, impact, and data limits; do not automatically reuse merely because logs exist.

### Question 5. Partner Proposes Using Data for Its Own Purpose

**Scenario:** an email service provider wants to use LearnHub's recipient list to improve its own advertising models.

**Suggested answer:** This is a different activity from sending emails under instructions. Must review roles, purpose, basis, transparency, contracts, sharing, and individual rights; cannot rely solely on the basis of the original notification-sending activity.

### Question 6. Automatically Switching Basis Upon Consent Withdrawal

**Scenario:** a system has a rule: "if `consent = false`, set `legal_basis = legitimate_interests`."

**Suggested answer:** Do not automate this. Under GDPR, legitimate interests carry specific conditions and assessments; moreover, switching basis solely to continue the same activity after consent withdrawal may conflict with transparency and fairness. If there is truly an activity with an independent basis, it must be assessed, documented, and disclosed properly.

## 20. Pre-Approval Checklist for a Processing Activity

- [ ] Identified **applicable law and scope**, including supplemental rules for special data, children, marketing, or specific sectors?
- [ ] Described a **specific purpose** and processing operations, instead of a generic label like "operations and improvement"?
- [ ] Distinguished **lawful basis** from notices, terms of service, vendor contracts, and technical access permissions?
- [ ] Was the chosen basis **evaluated for factual conditions and rationale** per activity, rather than copied by default from another feature?
- [ ] If based on consent, verified **freely given, specific, informed, unambiguous expression, demonstrable, and withdrawable** under applicable rules?
- [ ] Are optional purposes separated from essential operations where appropriate, avoiding coercion of unrelated choices?
- [ ] If based on another basis, determined **necessity, limits, conditions, and supporting documentation**, without calling every internal desire a legal obligation?
- [ ] Is there a plan for **purpose-specific consent withdrawal**, synced to APIs, queues, CRM, data stores, and relevant partners?
- [ ] Managed **minimum fields, identification level, access scope, and recipients** per purpose?
- [ ] Defined **retention periods, deletion conditions, justified exceptions, and copy reconciliation**, without relying on a single global flag?
- [ ] Provided channels to exercise **data subject rights** across all relevant activities, not only consent-flagged data?
- [ ] For inference, tracking, or high-risk processing, considered **PIA/DPIA**, compatibility upon further use, and mitigation measures?
- [ ] Does the record include **Owner, version, decision evidence, and review triggers** when purposes, recipients, data types, or laws change?

**Key takeaway:** **Lawful basis** answers *"why is this processing activity permitted under applicable regulations?"*; **consent** is *one basis that may be used when all conditions are satisfied*, not a catch-all substitute name for every basis. Assess **per purpose and activity**, separate genuine individual choice from activities with independent bases, and embed decisions into data minimization, transparency, sharing, retention, deletion, and rights execution across the entire lifecycle.
