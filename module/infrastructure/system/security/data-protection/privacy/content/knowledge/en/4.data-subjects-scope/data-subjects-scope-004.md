# Representatives and Authorized Persons

In the **Data Subjects and Scope** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, identifying “whose data is this?” is only the first step. When another person contacts the organization on behalf of a data subject, the problem becomes: **who is that person, do they have grounds for legal representation or valid authorization, what actions may they perform, for how long, and under what conditions?**

A parent asking about a child's learning data, a guardian assisting a ward in exercising rights, or an adult learner authorizing a helper to obtain a record copy are all real scenarios. Refusing all representation cases can obstruct a data subject's ability to exercise rights. Accepting every claim of “I'm family” can cause unauthorized disclosure or deletion of data.

This lesson places **representatives** and **authorized persons** within the personal data protection lifecycle: purpose specification, collection limitation, transparent notices, handling data subject rights requests, sharing management, retention and deletion, and privacy impact assessment following **Privacy by Design** principles.

> **Core principle:** Kinship, job titles, or system access privileges do not automatically confer full representation authority. Every request must verify **identity — basis of authority — scope of action — validity at the time of processing**.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **data subjects**, **legal representatives**, **authorized representatives**, **support helpers**, and **users granted business access**.
2. Identify when a person can act on another's behalf and why family relationships or work roles do not suffice to prove authority.
3. Build a verification workflow for a request to view, correct, delete, or share data submitted through a representative/authorized person.
4. Design access permissions and audit logs following least-privilege, time-bound, and revocable principles.
5. Resolve sensitive scenarios involving children, people needing assistance, representation disputes, and multiple data subjects within the same record.
6. Connect representation/authorization with **Privacy by Design**, transparency, data subject rights, retention schedules, sharing management, and privacy impact assessment.

## 2. Concepts to distinguish

### 2.1. Data subjects and people acting on their behalf

**A data subject** is the individual to whom personal data relates, when identified or identifiable under applicable law. Another person filling out a form, paying a fee, or signing a contract does not automatically make that person the subject of all data in the record.

In the learning platform example:

- Learning history, test scores, and privacy choices of learner A are data relating to A.
- Name, phone number, and authorization evidence of person B authorized by A may simultaneously be personal data of B.
- A record containing information of both A and B requires examining **each person's** rights, rather than simply assuming the “account owner” owns all data.

**A representative** is someone with grounds to perform one or more actions on behalf of the data subject. Those grounds may arise under applicable law/effective legal decisions or through valid authorization by the data subject, depending on the legal system and circumstances.

**An authorized person** is someone entrusted to perform specific actions within the scope of valid authorization. There is no universal rule that an authorized person can always consent to any processing purpose, access all data, or delete all records.

### 2.2. Role comparison table

| Role | Typical basis | What can they do? | What must be checked? |
|---|---|---|---|
| **Data subject** | Data relates to that individual themselves. | Directly exercise rights applicable to them. | Verify the right person, right type, and corresponding legal conditions. |
| **Legal representative** | Relationship, legal status, or effective decision recognized by law. | Act within the scope permitted by law. | Basis of representation, validity, authority limits, interests and rights of the represented person. |
| **Authorized representative / authorized person** | Valid authorization from someone with authority to delegate. | Perform actions within the authorized scope, purpose, period, and conditions. | Identity of delegator/delegatee, validity, specificity, active status. |
| **Support helper** | Request for help, technical or communication assistance; may lack representation authority. | Assist in preparing requests, explaining, or operating in permitted ways. | Does assistance include the right to receive data or make decisions? |
| **Authorized employee** | Business permissions granted by the organization to an account. | Access to perform approved duties. | Internal role is not grounds to act on behalf of the data subject to decide new purposes. |
| **Contractual data processor** | Processing role and instructions defined by relationship with the organization. | Process data within assigned duties and valid instructions. | Do not equate a data processor with an individual's representative. |

**Distinguishing example:** A support center employee has permission to read course status to troubleshoot an issue. That operational privilege **does not mean** they can consent on a learner's behalf to receive ads, revoke privacy choices, or request account deletion. Those are actions with **different roles and bases**.

### 2.3. Legal representation and authorized representation

Both forms can result in “one person submitting a request for another”, but verification differs:

- For **legal representation**, determine when law recognizes representative status; appropriate evidence of relationship, legal decision, or status may be requested if needed.
- For **authorized representation**, determine **who granted authority, what authority was granted, any conditions, and whether it remains valid**.
- A person may have a relationship with the data subject yet **lack authority for the specific request**; conversely, someone without family ties may be validly authorized within a defined scope.

Ages, capacity to exercise rights independently, conditions for establishing authorization, forms, and valid evidence **depend on current law and each situation**. This lesson describes a privacy governance and operational framework; it does not replace determining specific regulations at the place of processing.

## 3. Four checks before accepting a request

Imagine a request: “I represent learner A. Please send A's entire activity history to my email.” The system must answer **four groups of questions**, not merely require the sender to log in.

### 3.1. Identity: Who is the requester?

Verify via account authentication, contacting an established channel, or identification documents proportionate to risk. If using documents, limit to strictly necessary fields and protect them during transit, retention, and deletion.

Do not demand full document scans for every minor request when an equivalent, less intrusive verification method exists. Conversely, requesting export of all sensitive data or account deletion usually requires higher assurance than changing UI preferences.

### 3.2. Basis of authority: Why can they act?

A self-introduction like “I'm the mother”, “I manage the class”, “I pay the bill”, or “I'm holding the phone” is not enough. Depending on the case, the organization needs valid grounds for legal representation or an authorization record established by an entitled person.

Also check **whether the delegator had sufficient authority to grant that power**. Someone authorized solely to receive notifications does not automatically have the right to sub-delegate to a third party.

### 3.3. Scope: Which actions are permitted?

Do not bundle all actions into “manage on behalf of”. An authorization might only allow:

- Receiving notifications about learning progress.
- Submitting a request to correct a misrecorded result.
- Receiving a copy of a defined group of records.
- Submitting a deletion request for a specific data category, **if the authorization scope and processing conditions permit**.

Even for legal representatives, authority over each data type or action still needs review against regulations and the represented person's interests.

### 3.4. Validity and context: Does the authority still hold right now?

Check start date, expiration date, revocation or termination status, execution conditions, credible dispute reports, and changes in the data subject's capacity to exercise rights directly.

A once-valid authorization **is not guaranteed to stay valid forever**. Ongoing or repeated actions must re-check validity right before execution, especially when new requests, scope changes, or sensitive data arise.

Remember this via an operational formula:

~~~text
Permit acting on behalf =
    Verified sender identity
  + Valid basis of representation / authorization
  + Action and data type within scope
  + Authority still valid at processing time
  + Legal / privacy conditions of the request satisfied
~~~

The plus signs indicate conditions to check together, **not an automatic legal formula**. If evidence is missing, escalate for supplemental verification or handle via an appropriate channel instead of disclosing data immediately.

## 4. Do not confuse authorization with consent to process data

In privacy, **representation authorization** and **consent for a data processing activity** are two distinct issues:

- **Authorization** determines whether someone may perform a given action on another person's behalf.
- **Consent to process data**, when used as a legal basis under applicable law, concerns **purpose, data types, processing party, execution method, choice, and validity conditions** of the processing activity.
- Someone authorized to **submit an access request** does not automatically gain authority to consent to **sharing data with a marketing partner**.
- Organizations must not assume every personal data processing activity must rely on consent; legal bases and related rights depend on each activity and applicable law.
- If a representative is permitted by law and authority scope to give or withdraw privacy choices, the system must accurately verify **the representative, purpose, and specific action**.

An action performed by a valid representative also does not erase the organization's duties regarding **transparency, data minimization, security, purpose limitation, and request resolution**.

**Example:** A authorizes B to pick up a certificate copy. B does not thereby gain the right to enroll A in promotional campaigns. Sending the certificate copy to B remains a data disclosure requiring proper scope, secure channels, and appropriate processing records.

## 5. Situations needing care by subject group

### 5.1. Children and minors

Children hold privacy rights regarding data relating to them. Parents, guardians, or other representatives may have roles in performing certain actions under law, yet **scope and conditions depend on age, maturity, data type, circumstances, and applicable law**.

For example, a caregiver wants to check a child's lesson completion status to support learning. The purpose may be reasonable, yet does not mean they may view all of the child's private conversations, psychological support content, classmates' info, or unnecessary data.

Questions to ask:

1. Who is legally recognized as having authority in this situation?
2. Are there limits or disputes regarding representation or data access rights?
3. Does disclosure align with **the child's best interests and rights**?
4. Can a progress summary be provided instead of the entire detailed history?
5. Does the child have the right to know, express views, or directly exercise rights in this circumstance?

Do not configure a single age threshold across every country or data type without verifying applicable law. When uncertain, escalate to a specialized review workflow and restrict disclosed data pending conclusion.

### 5.2. People needing assistance to exercise rights

Older adults, persons with disabilities, people facing language barriers, or people needing communication support **do not automatically lose self-determination capacity**. Organizations should facilitate accessibility: usable UIs, suitable forms, support channels, direct execution options, and valid authorization mechanisms.

**A communication helper** may assist in reading or filling out a request without needing to receive detailed data or decide on someone's behalf. Only with valid grounds does it expand into representation authority for the corresponding action.

If law establishes representation or guardianship mechanisms in special circumstances, verify authority limits and protect the represented person's interests. Do not infer representative status solely from health conditions, mobility, or family ties.

### 5.3. Relatives, spouses, or co-payers

Being a spouse, sibling, partner, co-resident, or service payer **does not automatically confer access to all personal data** of the other person.

For example: B pays tuition for A and wants to view A's grades. The system must determine whether a suitable legal basis or authorization exists. A **payment receipt for B** may be issued without disclosing A's academic results, depending on each person's information and role.

### 5.4. Records involving multiple people

A support email may contain info of the learner, instructor, and classmates; family data may also relate to multiple individuals at once. A representative for A does not by default receive all data of B and C.

Examine each data field, redact or separate others' info, check potential impact on their privacy rights, and apply valid exceptions.

### 5.5. Organizational representatives and individual representatives

Someone signing a contract on a company's behalf may be permitted to manage the corporate account, yet **that does not mean they represent the personal privacy rights of every employee or customer** in the system.

Corporate account admin privileges, HR duties, and exercising data subject requests must be modeled separately. An admin account should not automatically include an export button for everyone's sensitive files unless duties require it.

### 5.6. Deceased or unreachable data subjects

Rights and procedures regarding data of deceased persons, missing persons, or unreachable situations **vary across legal systems and data types**. Do not mechanically apply living persons' rights or assume any relative holds authority. Escalate cases to a workflow that reviews appropriate legal bases and scope.

## 6. Designing the request intake workflow through representatives

### 6.1. Recommended workflow

~~~mermaid
flowchart TD
    A["Receive representative / authorized request"] --> B["Log action type and data scope"]
    B --> C["Verify sender identity"]
    C --> D{"Verification meets required level?"}
    D -- "Not yet" --> V["Request supplement via secure channel"]
    V --> C
    D -- "Passed" --> E["Determine basis and evidence of authority"]
    E --> F{"Basis valid and still effective?"}
    F -- "Unclear" --> G["Escalate for review / request suitable evidence"]
    F -- "No" --> H["Deny with appropriate explanation, no data disclosed"]
    G --> F
    F -- "Yes" --> I{"Action within scope?"}
    I -- "No" --> H
    I -- "Yes" --> J["Check rights conditions and others' data"]
    J --> K{"Eligible for fulfillment?"}
    K -- "No or exception applies" --> L["Process with limits / respond per workflow"]
    K -- "Yes" --> M["Fulfill within minimal scope"]
    M --> N["Log and deliver outcome securely"]
    N --> O["Update status, notify appropriately, apply retention / deletion"]
~~~

This is a **reference flow**, not a legal decision algorithm. Verification steps, exercisable rights, response deadlines, and exceptions must align with applicable regulations and organizational policies.

### 6.2. How much information is enough to collect?

A request via a representative may need:

| Information | Purpose | How to minimize collection |
|---|---|---|
| Reference identifier to data subject | Locate right record, avoid acting on wrong person. | Use record or account ID; avoid repeatedly demanding sensitive ID numbers. |
| Requester identifier and contact channel | Authenticate and return outcome. | Use verified channel; do not store multiple contact methods needlessly. |
| Representation basis type | Select appropriate verification method. | Collect only documents relevant to the specific case. |
| Evidence of authority | Check relationship/basis, scope, and validity. | Record verification result; allow redacting unneeded info or avoid keeping originals without valid reason. |
| Requested action and data categories | Limit processing scope. | Select specific “view info X”, “rectify Y” instead of “all data”. |
| Validity period and revocation status | Prevent use of expired authority. | Keep needed status and timestamps; auto-block upon expiry. |
| Processing outcome | Traceability and resolving inquiries. | Logs record only info needed to prove fulfillment; protect the logs themselves. |

**Do not over-collect documents merely to “feel safer”.** Sending document scans over ordinary email, keeping them indefinitely, or letting many staff download them can create greater privacy risk than the verification value gained.

### 6.3. Risk classification by action

Not every request needs the same level of scrutiny. For example:

| Request type | Typical risk | Control points |
|---|---|---|
| Asking about procedures and how to submit a request | Low if no personal data is disclosed. | Can provide public guidance without verifying authority. |
| Receiving limited progress notices | May expose learning results. | Verify right to receive that exact info group; use secure channel. |
| Receiving a copy of personal data | Large-scale leak or sensitive info exposure. | Stricter authority verification, check scope per data type, limit exports. |
| Rectifying data | Alters records, may affect entitlements. | Verify request authority, evidence of inaccuracy, audit trail. |
| Deletion or stopping processing | May cause loss of access, affect retention obligations. | Verify authority scope, legal conditions, exceptions, and impact before acting. |
| Consenting to new purpose, third-party sharing | Increases data recipients or processing scope. | Assess processing basis, representation scope, valid choice, and new notice. |

When evidence falls short, **do not default to permanent rejection** if appropriate supplemental verification is possible. Conversely, never send data first and check authority later.

## 7. Modeling representation rights in the system

A practical implementation separates the **actor** from the **data subject**, and separates the **representation relationship** from **per-resource access permissions**.

### 7.1. Entities to model

- **Actor:** the account performing the request, e.g., B.
- **Subject:** the person to whom the data relates, e.g., A.
- **Authority:** legal or authorized representation basis, with type, scope, validity, and verification result.
- **Action:** specific action such as `view_progress`, `request_correction`, or `export_certificate`.
- **Resource:** specific data or data group; do not use an `all_personal_data` flag by default.
- **Decision:** check result at execution time.
- **Audit:** minimal necessary trail of who did what, for whom, on what basis, and when.

Relationship diagram:

~~~mermaid
flowchart LR
    B["Actor: B"] --> A["Representation / authorization basis"]
    A --> S["Subject: A"]
    A --> P["Scope, period, status"]
    B --> R["Action request on resource"]
    R --> C["Permission and condition checker"]
    P --> C
    S --> C
    C --> D["Allow within scope / require more / deny"]
    C --> L["Protected decision log"]
~~~

### 7.2. Illustrative permission specification

The example below is an **illustrative data structure**, not legal proof, not a contract template, and cannot be used directly to conclude valid authority:

~~~yaml
delegation_id: del_8f2c
actor_id: person_B
subject_id: person_A
authority_type: granted_authorization
verification:
  status: verified
  evidence_ref: protected_evidence_42
  verified_at: 2026-11-15T08:00:00Z
permissions:
  - action: view
    resource: course_completion_summary
  - action: request_correction
    resource: course_completion_record
validity:
  starts_at: 2026-11-15T00:00:00Z
  ends_at: 2027-01-15T00:00:00Z
  revoked_at: null
allowed_channels:
  - authenticated_portal
status: active
~~~

In real design, the basis must be verified via an approved process, timezones/validity handled accurately, unauthorized permission edits prevented, and `evidence_ref` protected. The `status: active` field in the example is **not sufficient** to allow a request if expiration info or other legal conditions apply.

### 7.3. Checking at action time

Pseudocode illustrates *the types of conditions to check*, not replacing legal policy checks:

~~~text
function evaluateRepresentativeRequest(actor, subject, action, resource, now):
    if not verifyActorIdentity(actor):
        return REQUIRE_VERIFICATION

    authority = findVerifiedAuthority(actor, subject)

    if authority is missing:
        return REQUIRE_AUTHORITY_EVIDENCE

    if authority.revoked or not authority.isEffectiveAt(now):
        return DENY

    if not authority.allows(action, resource):
        return DENY

    if not processingPurposeAndRightsConditionsAllow(action, resource):
        return REVIEW

    if containsOtherSubjectsData(resource):
        resource = minimizeOrRedactForOtherSubjects(resource)

    return AUTHORIZE_SCOPED_ACTION(resource)
~~~

Checking **purpose, rights, and processing conditions** is independent of proving representation. A representative having authority to submit a request does not mean every request must automatically be approved.

### 7.4. Technical controls to combine

- **Role-based access control** (RBAC) defines functional groups; **attribute-based access control** (ABAC) evaluates time, action, resource; **relationship-based access control** (ReBAC) supports B representing A within a defined scope.
- Permissions must be checked **server-side** for every action and every record; hiding UI buttons is insufficient.
- Each session should clearly show “Acting on behalf of A” to avoid subject mix-ups.
- Never put sensitive data or authorization documents into URLs, routine application logs, unrelated analytics tools, or error messages.
- For high-risk actions, apply re-authentication, supplemental verification, separation of approvers, and suitable notification channels.
- Upon expiry or revocation, invalidate lingering access, sharing links, long-lived tokens, and pending jobs where feasible/required.
- Periodically review active permissions and detect out-of-scope actions.

**Technical note:** “logged-in user” and “person described by the data” are two distinct fields. Bugs that only check `isLoggedIn == true` or compare a single `account_id` can let a representative access the wrong person, or let user A access B's data by swapping a reference ID.

## 8. Revocation, expiration, and changes in representative status

Representation authority can end per authorization terms, time limits, changes in legal grounds, or other events recognized by applicable law. Manage **current state**, not merely storing a once-approved document.

An illustrative lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Submit proposal
    Pending --> Active: Verified valid
    Pending --> Rejected: Insufficient basis
    Active --> Expired: Period ended
    Active --> Revoked: Valid revocation / termination
    Active --> Suspended: Needs re-verification / dispute
    Suspended --> Active: Re-verification passed
    Suspended --> Revoked: Confirmed termination
    Rejected --> [*]
    Expired --> [*]
    Revoked --> [*]
~~~

Operational principles:

1. **Registration and approval:** record scope, validity, verification method, contact info, and execution channels.
2. **Scope changes:** new permission requests need a new basis or re-verification; never auto-expand from a prior approval.
3. **Revocation / termination:** propagate to user portals, APIs, tokens, scheduled exports, and relevant internal recipients.
4. **Disputes:** have a pending-verification state; restrict potentially harmful actions while safeguarding valid rights of parties.
5. **Audit trail:** keep decision outcomes and needed evidence for an appropriate period; restrict access to expired records.
6. **Reviewing past actions:** revocation does not automatically make prior actions unlawful; evaluate by timestamp, basis, and specific request. New actions must obey the new state.

When the data subject directly submits a request conflicting with a representative's request, do not resolve it via “whoever submitted first” or “whoever has the password”. Determine autonomy rights, representation basis, legal limits, and risk to the individual; if needed, escalate to the appropriate owner.

## 9. Protecting privacy across the entire representation data lifecycle

The authorization verification process itself creates **new personal data** for both the representative and the represented person: identity, relationship, legal evidence, request history, and verification outcomes. Thus, one cannot protect only the subject's data while neglecting representation records.

| Stage | Privacy question | Measures |
|---|---|---|
| **Purpose specification** | For which action is verification evidence collected? | Limit purpose to verifying and fulfilling requests; do not use authorization files for marketing or behavioral analytics without an appropriate basis. |
| **Collection** | Is the full original document needed, or only the part proving validity? | Collect minimally, allow redacting unrelated fields when suitable, use secure channels. |
| **Notice** | Who needs to know about collected data and its use? | Provide clear notices to the data subject and representative per applicable scope; explain rights workflows. |
| **Verification** | How to prevent impersonation without over-collecting? | Apply risk-based verification; separate proof info from everyday operational permissions. |
| **Use** | Is data processed strictly for authorized actions? | Check scope/status at usage time; limit returned data. |
| **Sharing** | To whom are outcomes sent? | Verify right recipient and channel, redact others' data, do not auto-forward receipt rights to third parties. |
| **Retention** | How long are evidence and logs still needed? | Have separate retention schedules for requests, evidence, exports, and logs; control access permissions. |
| **Revocation / deletion** | When authority ends, what access paths or copies remain? | Invalidate permissions and links; dispose of documents/copies once retention grounds expire, subject to valid exceptions. |
| **Assessment** | Does the workflow pose risks to children or vulnerable people? | Conduct appropriate impact assessments, periodic checks, and fix weaknesses. |

Do not use “keeping history for audit” as an excuse to store **full ID document scans indefinitely**. Decision logs may be necessary, but original documents, sensitive data, and attachments require separate necessity and retention reviews.

## 10. End-to-end example: parent requesting to view a child's learning data

An educational platform stores progress, quiz scores, TA conversations, and learning feedback forms. A contact introduces themselves as learner M's parent and wants to download the “entire file” to their device.

### 10.1. Request analysis

First, the system must distinguish:

- **Purpose:** supporting M's learning, obtaining academic results, or resolving a specific error?
- **Sender identity:** how has the sender been verified?
- **Representation basis:** is the parent/guardian role recognized and still valid for this action under applicable law?
- **Data scope:** only progress and scores, or also private conversations, sensitive info, and classmates' data?
- **M's interests and rights:** are there limits by age, circumstances, safety, privacy, or mechanisms for M to know/participate?
- **Delivery channel:** can limited info be provided inside an authenticated portal instead of emailing uncontrolled files?

### 10.2. Handling options

| Specific request | Option to consider |
|---|---|
| “Please send instructions on getting the learning summary.” | Provide public guidance; no need to disclose M's data. |
| “Please let me view M's completed lessons.” | Verify status and scope; if eligible, provide only relevant fields over a secure channel. |
| “Please let me view all of M's private chats with TAs.” | Separately assess M's rights, sensitivity, others' data, and legal limits; do not auto-bundle into progress-viewing rights. |
| “Please let me consent on M's behalf to send data to an ad company.” | Verify authority for the **new processing purpose**, basis, transparency, and M's rights; do not infer power from parental status. |
| “Please delete all of M's information immediately.” | Review request eligibility, retention exceptions, representation authority, and data impact; do not promise unconditional deletion. |

### 10.3. Minimal returned data

If grounds and need exist solely to view a **progress summary**, an illustrative response payload might be:

~~~json
{
  "learner_display_name": "M",
  "report_period": "2026-11",
  "completed_lessons": 8,
  "total_lessons": 10,
  "certificate_status": "not_yet_eligible"
}
~~~

There is no need to automatically attach all access logs, chat messages, location, or other learners' records. Choosing returned fields must still follow verified scope and legal conditions, rather than assuming a summary is always disclosable.

### 10.4. What if representative status changes?

Suppose after approval, the organization receives grounded notice that representation authority changed or is disputed. The system needs a way to **pause risky actions**, verify current status, update scope, invalidate stale sharing links, and log the outcome.

Do not keep granting access merely because this person previously received summaries. Simultaneously, do not unilaterally judge a dispute's validity from a one-sided message; use a review workflow with evidence and an appropriate owner.

## 11. Second example: adult learner authorizing certificate pickup

Adult learner A wants person B to assist in obtaining a certificate copy because A is away.

A least-privilege permission design:

1. A authenticates with the platform using an appropriate method.
2. A creates an authorization request for B to **receive one specific certificate copy**, setting a short validity window and delivery channel.
3. The system verifies B, logs basis and scope, and notifies or provides a check mechanism to A when safe and appropriate.
4. B receives the exact permitted document via a secure portal; B has no right to view detailed scores, delete the account, or consent to data processing for other purposes.
5. Upon expiry or revocation, B's access is disabled; evidence and logs are handled per the retention schedule.

Crucially, **do not share A's password with B**. The system needs a separate delegation mechanism distinguishing the actor's account from the data owner so access can be revoked and traced.

A clear confirmation notice to A could read:

> “You are allowing B to receive a copy of your certificate for Course X via the secure portal, valid until the date shown at confirmation. This authorization does not include viewing other records, changing privacy preferences, or deleting your account. You can view and revoke permissions on the authorizations management page, subject to applicable conditions.”

This is an **illustrative template**, used only when accurately reflecting actual functionality and relevant legal requirements.

## 12. Common security and privacy risks

### 12.1. Impersonation or fraud in representation requests

Attackers may pose as relatives, submit altered documents, or hijack contact channels to obtain data copies.

**Controls:** risk-based verification; independent cross-check channels when appropriate; validating evidence authenticity; step-up authentication before exporting sensitive data; separation of duties for complex cases.

### 12.2. Over-broad permissions or reuse for other purposes

A “view progress” permission gets reused to “view all records”, or document pickup rights get used to accept marketing.

**Controls:** model permissions by **action + data group + purpose + duration**; deny by default when conditions fail; enforce permission checks in APIs and background workers.

### 12.3. Expired authority with still-open sessions

Download links, tokens, partner connections, or export jobs may keep running after revocation.

**Controls:** check authority status at usage time, short expirations and revocable links; handle queued jobs and inspect stored exports.

### 12.4. Handling child-related requests with overly simplistic rules

For example: granting full read access to all messages to anyone selecting “parent” on a form.

**Controls:** classify data types, verify basis by context, consider the child's interests and rights, escalation workflow for conflicts or sensitive info.

### 12.5. Leaks from authority-proof files

Scans of relationship documents may contain ID numbers, addresses, and third-party info.

**Controls:** secure upload portal, restrict file types, redact unneeded sections, dedicated permissions, keep out of routine logs/common email attachments, clear deletion schedule.

### 12.6. Mixing up actor and data subject in logs

If logs only record “A downloaded data” when B actually acted for A, the system cannot prove who received the data or resolve disputes.

**Controls:** logs record **actor, subject, action, resource scope, authority reference, time, decision** at necessary detail; keep logs confidential and define retention periods.

## 13. When is a privacy impact assessment needed?

Even a simple, small-scope delegation feature needs risk management. Especially consider a **privacy impact assessment** (PIA/DPIA under the applicable framework) when the system:

- Lets representatives view or export sensitive data, children's records, or extensive linked data.
- Allows multi-level delegation, sub-delegation, or partner connections.
- Lets representatives execute high-impact actions like account deletion, changing privacy choices, or making entitlement-affecting decisions.
- Verifies via ID documents, biometrics, or personal relationship details.
- Handles requests across multiple systems/jurisdictions, making revocation or deletion status hard to sync.
- Involves conflicts among multiple people claiming representation or risks to individuals needing special protection.

A useful assessment should answer: purpose and necessity; data and people involved; risks of impersonation, exposure, coercion, and scope creep; potential impacts; mitigations; risk owner; monitoring method; and release criteria. Mandatory thresholds, timelines, and formal procedures depend on applicable regulations.

**An impact assessment does not replace per-request verification.** A feature approved at the product level must still verify specific authority when B requests A's data.

## 14. Practice scenarios

### Scenario 1 — A relative requests a data copy

Learner A's sister contacts support, saying A is busy so she needs to download the entire learning history. She knows A's birth date and email but provides no valid representation or authorization basis.

**Question:** Should the data copy be sent?

**Suggested answer:** Insufficient grounds. Knowing A's personal details and having a family relationship do not prove the right to receive data. Guide A to act directly or grant valid authorization, choosing proportionate verification. Do not disclose data before checking.

### Scenario 2 — Authorization to pick up a certificate is expanded

A authorizes B to pick up Course X's certificate. B later asks to delete all of A's learning history and turn off A's privacy notifications.

**Question:** Is the initial authorization enough?

**Suggested answer:** No. The scope “pick up Course X's certificate” does not include authority to request data deletion or change preferences. Assess separate basis and authority for the new action, alongside eligibility conditions of each right.

### Scenario 3 — Formerly valid representation authority has changed

A guardian previously had permission to view academic records. After a change in legal status, this person still logs into the old portal and exports the subject's data.

**Question:** Which control is missing?

**Suggested answer:** The system checked status only at grant time and failed to manage ongoing validity and state changes. Add mechanisms to update, re-verify, block access lacking basis, invalidate tokens/links, and log incidents if any.

### Scenario 4 — Operational assistance differs from representation

Learner C needs person D's help filling out a form due to unfamiliarity with tech. D asks to also receive copies of all records via personal email.

**Question:** Can a right to receive data be inferred from an assistance role?

**Suggested answer:** No. Assistance in operating may proceed within permitted scope, but sending copies to D is a separate data disclosure requiring valid basis and scope. Prioritize sending outcomes directly to C over a secure channel.

### Scenario 5 — Child's representative and third-party data

A parent has valid grounds to receive a child's learning summary, yet demands exporting a group chat containing info of many other students.

**Question:** Can the whole file be returned?

**Suggested answer:** Not by default. Determine the scope of rights over the child's data and related limits; others' info must be evaluated and redacted/separated when appropriate. A summary meeting the purpose may be a less intrusive option.

## 15. Pre-deployment checklist

For a workflow or feature allowing others to act on behalf of a data subject, the development team can use this list:

- [ ] Clearly identified **actor** and **subject**, without conflating with account owner or payer.
- [ ] Distinguished legal representation, authorized representation, and operational-assistance helpers.
- [ ] Provided risk-based verification of identity and authority basis without over-collecting documents.
- [ ] Described permissions by **action, data category, purpose, duration, and conditions**.
- [ ] Ensured accepting representation does not automatically become consent for another processing purpose.
- [ ] Established dedicated flows for children, special-protection cases, authority disputes, and multi-subject records.
- [ ] Enforced server-side checks at action time, supporting expiration, revocation, and re-verification.
- [ ] Built secure result delivery, limited exports, and redaction of others' info.
- [ ] Updated privacy notices explaining collection and use of representation evidence, applicable rights, and contact channels.
- [ ] Set separate retention and deletion schedules for evidence, processing results, logs, exports, and backups.
- [ ] Ensured logs trace actor, represented subject, and processing basis without unnecessary sensitive data.
- [ ] Conducted a proportionate privacy impact assessment and assigned an exception-handling owner.

## 16. Key takeaways

**Legal representatives** act within authority recognized by law; **authorized representatives / authorized persons** perform actions within valid authorization. Relatives, employees with operational permissions, and technical helpers do not automatically hold authority to represent a data subject.

To resolve a request properly, an organization must check **identity — basis — scope — validity**, then examine **legal and privacy conditions** of the specific action. A **Privacy by Design** approach requires limiting provided data, transparency on verification, sharing controls, handling revocation, and retaining/deleting authorization records too.

**Protecting privacy means both enabling data subjects to exercise rights through appropriate representation mechanisms and preventing unauthorized people from abusing those mechanisms to access or alter another person's data.**
