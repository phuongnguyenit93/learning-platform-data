# In-Person Verification in Identity Proofing

## Learning Objectives

After this lesson, learners will be able to:

- Explain what **in-person identity proofing** is and how it differs from login, account checks, and remote verification.
- Distinguish the three activities—**identity resolution**, **evidence validation**, and **identity verification**—during an in-person intake session.
- Design a workflow to inspect people and identity evidence at a verification location, then link outcomes to HR records and digital identities in IAM.
- Handle mismatches, suspected impersonation, missing documents, accessibility requests, and policy exceptions without arbitrarily granting permissions.
- Explain the relationships between identity proofing, **Joiner–Mover–Leaver (JML)**, **IdP, SSO, SCIM, RBAC/ABAC**, privileged accounts, auditing, and revoking residual access.

## 1. What Is In-Person Verification?

**In-person verification** is a form of **identity proofing** in which the person proving their identity **appears physically at a verification location** and interacts face-to-face with personnel or processes authorized by the organization. The goal is to establish appropriate confidence that **the person present is indeed the subject linked to the inspected record or identity evidence**.

Example: a new employee arrives at the office to start work. Assigned staff inspect the hiring record, verify identity evidence per policy, match the person present against verifiable details and evidence, handle discrepancies, and record the outcome. Afterward, IAM has grounds to activate the identity and bind authentication factors to the right person.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, in-person verification serves as an **entry control** for the identity lifecycle. If verification fails at Joiner, the system could create an IdP account, sync via SCIM, and grant RBAC/ABAC access to an unauthorized person. Good verification lowers risks of **mislinked accounts, activation hijacking, and misgranted permissions**; yet Mover and Leaver controls remain necessary to prevent privilege accumulation or residual access.

**Key takeaway:** someone physically standing at the counter is not automatically a valid identity. Face-to-face interaction only enables collecting and comparing evidence; outcome quality still depends on workflow, evidence reliability, verifier skill, and linking to the right record.

### 1.1. Distinguishing Concepts

| Concept | Question Addressed | Example |
| --- | --- | --- |
| **Identity resolution** | Which subject does the record refer to; are there duplicates or mix-ups? | Linking a candidate to an approved employee ID |
| **Evidence validation** | Is the presented evidence suitable, trustworthy, and valid? | Inspecting evidence per policy requirements |
| **Identity verification** | Is the person present really the subject tied to the evidence/record? | Matching the presenter against verifiable information |
| **Identity proofing** | Entire process of establishing confidence in an identity | Resolving, validating, verifying, handling discrepancies, recording results |
| **Authentication** | Does the person logging in later prove possession of registered factors? | Using passkey/MFA to enter the IdP |
| **Authorization** | What is the authenticated identity allowed to do? | Accessing systems per role and policy |
| **Provisioning** | Where are accounts/permissions created and synced? | Provisioning accounts via SCIM/API |

A person may be **accurately proofed** yet **not permitted to log in** because their contract is not yet effective or their account is locked. Conversely, someone may currently hold a valid login session yet still require re-checking due to a discovered **identity-linking error** in the record.

### 1.2. In-Person vs. Other Channels

- **In-person at a location:** the subject and an authorized verifier are physically co-located; physical evidence can be inspected, workflow checks executed, and authenticator enrollment assisted.
- **Supervised real-time remote:** live interaction via video or supervised channel; requires dedicated controls over images, sessions, and evidence. This is not an in-person counter session.
- **Remote self-service:** users submit information and evidence via an app; verification relies on automated or hybrid mechanisms.

No channel inherently guarantees higher reliability in all circumstances. Selecting channels, evidence types, matching methods, and assurance levels must be based on **risk, policy, and applicable requirements**.

## 2. Role of In-Person Verification in the IAM Lifecycle

IAM governs **who is allowed what access, for what reason, and until when**. In-person verification focuses on **how reliably the subject's identity has been established**. Its outcome can act as one signal to decide account creation/activation, without replacing business approvals.

| JML Phase | Relevant Scenario | Role of In-Person Verification |
| --- | --- | --- |
| **Joiner** | Employee or contractor starts a work relationship | Bind the right person to a valid record before enrolling credentials and granting access |
| **Mover** | Role change, department move, privilege expansion | Usually recomputes access; may require re-verification if risk or evidence issues arise |
| **Leaver** | Contract ends or employee resigns | Linking data from proofing helps find all accounts to revoke; does not require in-person check to start locking |
| **Rehire / recovery** | Former worker returns, sensitive account recovery | May need re-verification to avoid misbinding subjects, reusing old credentials, or restoring old permissions |

In-person verification is **not a mandatory step for every JML event**. A routine department transfer may not need the user to return to a counter; instead, the system uses authoritative HRIS data, approvals, and access reconciliation. Re-verification demands **clear triggers**, such as suspected impersonation, lost critical authenticators, identity disputes, or exceptionally sensitive privileges.

### 2.1. Prerequisites Before Granting Access

A "proofing complete" event should **simultaneously satisfy** the following control groups, scaled by risk:

1. **Valid business source:** hiring record, contract, or access request with a valid sponsor/approver.
2. **Identity checked per policy:** evidence and presenter verified to the applicable standard.
3. **Linked to right subject:** system matched against a stable identifier and resolved duplicates or material discrepancies.
4. **Appropriate effective status/timing:** Joiner event reached its start time or is allowed restricted pre-staging.
5. **Independent permission decisions:** roles and entitlements must stem from job need, RBAC/ABAC, approvers, and least privilege.

**Successful identity verification does not mean the person is granted administrative rights.**

## 3. Who Executes and Owns Accountability?

An in-person workflow typically involves at least three logical roles. In smaller organizations, one individual might hold multiple duties if policy allows, though separation of duties reduces errors and abuse risk.

| Role | Primary Responsibility | Boundaries to Maintain |
| --- | --- | --- |
| **Authoritative record source** (HRIS, contract management) | Confirms existence of work relationship, effective date, unit, sponsor | Do not treat record creation as proof the person present was verified |
| **Authorized verifier** | Conducts in-person checks, evaluates evidence per checklist, logs results and exceptions | Do not grant out-of-policy permissions or act beyond assigned scope |
| **IAM / IGA and system admins** | Links identities, enrolls authenticators, provisions/revokes accounts and access, reconciles | Do not treat a bare "met in person" checkmark as sufficient without checks |

For very high-risk access, policy may require **supplemental checks, independent approvals, or dual-control principles**. A direct manager can confirm job need yet should not be the sole verifier of identity when policy mandates independent evidence.

### 3.1. Preparing Facilities and Tools

Verification locations should ensure:

- Staff who are **authorized and trained**, using current procedures and exception escalation channels.
- Sufficient privacy to avoid exposing ID documents, identity details, or authenticator enrollment actions.
- Managed workstations; verifier accounts hold least privilege and are audited.
- Access to lookup authoritative records or approved requests; never rely solely on screenshots, forwarded emails, or verbal introductions.
- Secure mechanisms to record outcomes and pass them to IAM without copying ID documents into unauthorized messaging channels.
- Contingency procedures for network outages, system failures, or on-site safety incidents; never open sensitive access without adequate evidence.

## 4. End-to-End In-Person Verification Workflow

Exact steps vary by subject type and risk level. The flow below models **employees or contractors arriving on-site**, adapted to organizational policy.

~~~mermaid
flowchart TD
  A["Valid Joiner record / request exists"] --> B["Confirm arrival and record ID"]
  B --> C["Identity resolution and duplicate check"]
  C --> D["Inspect evidence per policy"]
  D --> E{"Evidence suitable and valid?"}
  E -->|"No / unclear"| X["Pause, log exception, escalate"]
  E -->|"Yes"| F["Match person present against evidence"]
  F --> G{"Sufficiently reliable and matches record?"}
  G -->|"No / unclear"| X
  G -->|"Yes"| H["Store minimal proofing result + audit"]
  H --> I{"Business conditions & approval met?"}
  I -->|"Not yet"| Y["Wait for effective date / approval"]
  I -->|"Met"| J["Activate identity and enroll authenticator"]
  J --> K["IdP / SCIM / application provisioning"]
  K --> L["Reconcile actual accounts and permissions"]
~~~

### Step 1 – Intake a Valid Request

Before meeting the presenter, the system must hold a source record or inspection request:

- Identity to verify and stable record ID.
- Relationship type: employee, contractor, intern, sponsored visitor.
- Start date, unit, manager/sponsor, and intended access scope.
- Approved verification channel and risk-matched check level.

Never create an official HR record merely because someone walks up to a counter claiming they are about to join the organization.

### Step 2 – Identify the Right Record and Check Duplicates

The verifier looks up the case using a **reference ID delivered through a trusted channel**, then cross-checks against the source record. Check:

- Are there multiple similar profiles or a returning individual?
- Does the visitor have a legal name, preferred name, or transliteration differing from the system?
- Has the email already been recycled from someone else?
- Was the profile created for a different legal entity, contractor firm, or unit?

**Never use name or email as the sole key for granting permissions.** Unresolved duplicate findings must route to exception handling before linking existing accounts.

### Step 3 – Request Appropriate Evidence

The verifier follows the evidence list permitted by policy and applicable regulations. This may include recognized identity documents, proof of work relationship, or other methods suited to risk.

Distinguish:

- **Evidence of the person/subject:** identifies the claimed individual.
- **Evidence of work relationship:** shows the organization has a business basis to grant an identity/role.
- **Access approval:** decides whether the individual needs rights on specific resources.

A previously issued corporate badge **is not necessarily sufficient** to prove current employment; an approved contract **does not by itself prove** the person at the counter is the person named in the contract.

### Step 4 – Validate Evidence

Within training scope and valid tooling, verification staff assess:

1. Does the evidence belong to an **accepted category**, remain currently valid, and fit the required check level?
2. Are key fields **consistent** with authoritative data sources or valid verification outcomes?
3. Are there integrity anomalies or quality defects making it **inconclusive**?
4. If validation against an issuing body/source is needed, does the organization have lawful authorization and permitted channels?
5. When details mismatch, is there a supplemental verification workflow and accountable decision-maker?

**Visual inspection alone cannot guarantee a document is genuine.** Do not ask verifiers to make definitive determinations beyond their tools and training. Suspect cases must escalate through workflow rather than manually tweaking records to force a match.

### Step 5 – Verify the Presenter Is the Right Subject

The verifier matches the person present against the evidence and record using permitted methods. What must be established is not just "holds a document" but **grounds linking that document/record to the individual present**.

In some settings, facial photo comparison or approved biometric tools may be used. This requires lawful basis, strict data access limits, error-rate controls, and alternative options when users cannot use that method.

**Never treat biometrics as infallible.** Automated results require thresholds, false-match/false-non-match handling, and alternative checks per policy. When users cannot meet standard conditions, verifiers must provide accessible support rather than automatically excluding valid users.

### Step 6 – Conclude, Record, and Handle Exceptions

A verification session should produce one of three logical outcomes:

- **VERIFIED:** sufficient evidence and conditions met for the required check level.
- **PENDING / NEEDS_REVIEW:** missing data, inconclusive, requiring supplementation or review.
- **REJECTED:** grounds for non-acceptance per procedure and applicable authority.

Do not equate **PENDING = fraud**; missing documents, name variations, or connectivity failures can have legitimate causes. Results should store minimal details to **trace who checked, under which policy, when, and with what outcome**, while minimizing personal data.

### Step 7 – Bind Results to Identity and Authenticators

Only after establishing identity and required business conditions does the system allow **binding** authentication methods to the right identity or account.

Example: the user registers a **passkey/FIDO2** on their own device following secure guidance; the system confirms registration completed for the right account. Support staff never need to see or store the user's password, private key, or recovery codes.

Critical checks:

- Is the proofing result still sufficiently fresh and applied to the right subject?
- Do `identityId` and `accountId` match the person just verified?
- Is there any risk of enrolling credentials onto another account due to name/email lookups?
- If initial credentials or recovery codes must be handed over, is delivery leak-resistant and verified to the right recipient?
- If a cancellation or expiration event arrives mid-process, does the system block erroneous activation?

### Step 8 – Provision Access and Verify Execution

IAM combines the verified identity with **HRIS status, effective date, workerType, role, approvals**, and policy to create accounts and grant access. Afterward, read back state at the IdP/applications.

Identity verification satisfies **only one input condition**. Permissions must still pass through **RBAC/ABAC, least privilege, SoD (separation of duties)**, and time-bounds where applicable.

## 5. In-Person Verification Does Not Equal Absolute Trust

A face-to-face session can still suffer errors or exploitation. Major risk groups:

| Risk | Mechanism | Controls |
| --- | --- | --- |
| **Forgery or invalid evidence** | Unauthorized person presents fake or low-trust evidence | Accepted evidence lists, training, validation tools, escalation procedures |
| **Right person, wrong record** | Linking visitor to a different worker ID due to name/email collision | Stable `identityId`/`sourceRecordId`, link and duplicate checks |
| **Right person, wrong role** | Verified employee granted excess permissions | Separate proofing from authorization, approvals, and least privilege |
| **Fake verifier impersonation** | Users directed to unauthorized desks/channels | Publish official intake locations, confirm accountability, and audit |
| **Bypassing procedures under time pressure** | Manual approvals lacking evidence, emergency account openings | Authorized exception flows; never grant sensitive rights missing prerequisites |
| **Human error** | Mistyping record IDs, ignoring inconclusive outputs | Checklists, double-checking critical fields, independent review when needed |
| **Personal data exposure** | ID photos sent via chat/email, logging full payloads | Data minimization, protected channels, access control, retention |
| **Wrong credential binding** | Enrolling MFA/passkey on an account for the wrong person | Verify `identityId–accountId`, avoid linking by email alone |
| **Indefinite reuse of old proofing** | Reusing outcomes after fraud signals or status changes | Verification dates, re-verification triggers, risk assessments |
| **Missing audit trail** | Unknown who confirmed identity and on what basis | Verifier permissions, correlation IDs on events, tamper-resistant logs |

**Evidence** reliability does not equate to **permission** validity: even when someone appears in person and matches accurately, they may have resigned, had their contract expire, or lost sponsorship.

### 5.1. Preventing Support Process Attacks

Requests such as "profile is broken, open temporary admin access", "manager approved by phone", or "enroll MFA on this device for me" must be verified via organizationally recognized approval channels. Verifiers must not grant, transfer, or recover access based on unverified verbal assurances.

If impersonation is suspected, staff should **keep people and data safe**, pause processing, record the event as necessary, and escalate to authorized teams. Do not launch unauthorized personal investigations or publicly expose the presenter's personal details.

## 6. Distinguishing Assurance Levels and Evidence

In identity proofing, **assurance level** reflects the degree of confidence a process is designed to achieve based on evidence, verification sources, and execution methods. Guidance frameworks such as digital identity assurance standards distinguish **identity assurance**, **authenticator assurance**, and **federation assurance**.

Even when referencing a framework, **assurance cannot be inferred merely from "verified in person"**:

- An in-person meeting without checking valid evidence yields low confidence.
- A rigorously designed remote workflow can meet appropriate trust for a specific purpose.
- Full human identity verification still requires **multi-factor authentication** and secure federation configuration during system access.

Risk-based assessment examples:

| Scenario | Typical Risk | Design Direction |
| --- | --- | --- |
| Onboarding staff into standard internal systems | Subject mix-up, wrong account binding | Verify per general policy, bind `identityId`, validate account binding |
| Registering privileged accounts accessing sensitive data | Severe impact if misverified | Stricter checks, independent approval, PAM/JIT, and audit logging |
| Recovering authenticator after lost device | Another party hijacking recovery | Risk-matched re-verification, revoke lost authenticator, secure re-enrollment |
| Short-term contractor needing limited app access | Missing owner/end date | Verify subject + sponsor + scope and access duration |

**There is no universal lookup table** like "in-person = level 3" across every system. Requirements for each level depend on the standard edition or policy adopted by the organization.

## 7. Evidence, Personal Info, and Data Minimization Principles

In-person verification frequently touches **sensitive identifying data**. Collecting more does not mean better verification. Enterprises must define **purpose, legal basis and processing authority**, evidence types, storage locations, viewers, and retention durations.

### 7.1. Separating Raw Evidence From Permitted Stored Data

| Information | Purpose | Handling to Consider |
| --- | --- | --- |
| Evidence presented at the counter | Assess suitability and match | Inspect only without storing copies, depending on policy |
| Verification outcome | Prove proofing was executed | Store status, policy version, timestamp, verifier |
| HRIS record ID / `identityId` | Bind the right person to accounts | Ensure stability, restrict modification rights |
| Document scan | May be needed for specific flows | Collect only when truly allowed and required; encrypt, control access, enforce retention |
| Biometric info | May be used for matching under approved methods | Dedicated controls, alternatives, minimize storage, handle error rates |
| Credentials, private keys, recovery codes | Used for future authentication | Never store in proofing records; never ask verifiers to hold them for users |

A record containing just **evidence category and check outcome** is often sufficient for auditing; avoid scanning and retaining every ID document out of habit without clear necessity.

### 7.2. Operational Data Protection

- Grant read access to pending verification profiles only to assigned personnel; separate viewing evidence from granting privileges.
- Mask or minimize sensitive fields in dashboards, reports, and logs.
- Transmit data over protected channels; control copy/export and counter workstations.
- Define retention, destruction, access rights, and data-subject handling per applicable regulations/policies.
- Protect audit record integrity without leaking secrets or full documents.

## 8. What Should a Proofing Result Payload Look Like?

A dedicated data model for **proofing result** enables IAM to use outcomes conditionally rather than turning `verified=true` into unconditional access.

**Internal illustrative** JSON example:

~~~json
{
  "proofingId": "proof-20261123-00042",
  "identityId": "person-48210",
  "sourceRecordId": "worker-91422",
  "subjectType": "HUMAN",
  "method": "IN_PERSON",
  "policyId": "employee-onboarding",
  "policyVersion": "v3",
  "requestedAssuranceProfile": "standard-workforce",
  "result": "VERIFIED",
  "verifiedAt": "2026-11-23T09:20:00+07:00",
  "verifierActorId": "staff-0031",
  "evidenceChecks": [
    {
      "category": "approved-identity-evidence",
      "result": "PASS"
    }
  ],
  "exceptionIds": [],
  "correlationId": "joiner-event-1872"
}
~~~

This is **not a normative schema** and holds no real documents. Stricter systems may store supplemental evidence references, exception rationales, or independent review records, subject to corresponding data controls.

**Principles for using outcomes:**

1. **Bound to the right identity:** valid only for the reconciled `identityId` and source record.
2. **Traceable verification source:** must know which authorized staff member executed it and which policy version applied.
3. **Time- and context-aware:** stale outcomes may need re-evaluation if fraud signals appear or assurance requirements change.
4. **Outcomes do not grant access alone:** merely one condition in activation/entitlement decisions.
5. **Revocable or invalidatable:** upon discovering wrong records or forged evidence, the system must support revisiting the outcome.

## 9. Connecting In-Person Verification to IdP, SSO, SCIM, and RBAC/ABAC

### 9.1. IdP and Authenticator Enrollment

After proofing, identity governance links the verified person to an account at the **Identity Provider (IdP)** and permits authenticator enrollment per policy. This is high-risk: binding the wrong authenticator lets someone log in **as the right account while being the wrong person**.

Controls include explicitly matching `identityId–IdP accountId`, avoiding email as the sole key, protecting activation flows, sending authenticator-change alerts, and logging events.

### 9.2. SSO

**Single Sign-On (SSO)** lets applications rely on the IdP for authentication via trust relationships. Someone proofed in person can still be denied SSO if their account has not reached its effective date, MFA fails requirements, or security policy blocks login.

SSO handles transporting authentication outcomes and selected claims; **it does not replace initial identity proofing**, nor prove target apps enforce permissions correctly.

### 9.3. SCIM and Provisioning

**SCIM** supports creating, updating, and disabling users/groups in integrated applications. Typical flow:

~~~text
Person present at counter
       |
       v
Proofing result = VERIFIED
       |
       v
Identity registry: match HRIS + effective date
       |
       v
IAM/IGA: determine approved permissions
       |
       +--> IdP: account / authenticator
       |
       +--> SCIM/API: app account and groups
       |
       +--> RBAC/ABAC: permissions by role, attributes, policy
       |
       v
Reconciliation: actual account & permission state
~~~

If an app fails to respond or rejects account creation, proofing success must not be treated as provisioning completion. Likewise, Leaver must handle **sessions, tokens, local accounts, and app-specific rights** beyond locking the IdP.

### 9.4. RBAC/ABAC and Least Privilege

**RBAC** assigns roles by job function; **ABAC** enforces policies based on subject, resource, action, and context attributes. An example policy might require:

~~~text
ALLOW_READ_FINANCE_RECORD IF
    identity.proofingStatus == VERIFIED
    AND employment.status == ACTIVE
    AND subject.department == FINANCE
    AND subject.hasApprovedEntitlement("finance-reader")
    AND resource.ownerDepartment == FINANCE
ELSE DENY
~~~

This is **pseudocode**, not a real policy engine. `VERIFIED` is just one condition; permission validity also depends on employment status, approvals, resource types, and attribute freshness. When a Mover changes departments, old access must be **recomputed and revoked**, even though prior proofing remains valid.

## 10. Special Cases and Exception Handling

### 10.1. Name or Profile Discrepancies

Names in HRIS may differ from evidence due to diacritics, transliteration, name changes, or typos. Never assume fraud automatically; also never alter documents or force systems to ignore mismatches. Instead:

- Distinguish which fields are stable keys vs. display attributes.
- Cross-check authoritative sources and supplemental information permitted by policy.
- Log exceptions and require authorized confirmation when discrepancy levels risk subject mix-up.
- Ensure no account linking or entitlement granting occurs until an appropriate resolution is reached.

### 10.2. Lacking Standard Evidence

Someone may not have received documents yet, be renewing them, or face accessibility hurdles. Organizations need **appropriate alternative methods** or review escalations rather than bypassing checks arbitrarily. Options may include requesting other accepted evidence, using approved verification sources, or deferring risky access activation until complete.

**No single document set fits all populations and countries.** Accepted lists must be defined by the organization per applicable requirements.

### 10.3. Users Requiring Accessibility Support

Counter verification must accommodate individuals unable to use standard methods due to mobility, hearing/vision limitations, language differences, or other accessibility needs. Design should include:

- Appropriate communication support and scheduling.
- Accessible entrances and workstations.
- Equivalent evidence or matching options where permitted by policy.
- Ensuring assistants do not gain access to or control over the subject's private credentials.

Accessibility support must uphold the goal of **verifying the right subject** while protecting privacy.

### 10.4. Contractors and Sponsored Personnel

Contractors may lack employee HRIS records. Workflows must reconcile against **contract/sponsor sources**, start and end dates, requested access types, and renewal owners. Never assign internal employee roles merely because a contractor was proofed in person.

### 10.5. Rehires

Returning former employees require explicitly establishing the **new work relationship**, assessing linkage to the old identity, and enrolling credentials under current policy. Never automatically re-enable privileged accounts, old tokens, or all roles held during prior employment.

### 10.6. Recovering Accounts With Lost Authenticators

When users lose MFA devices, organizations may choose in-person verification to assist recovery. Verify identity at an appropriate level, then **disable lost factors if needed, enroll new factors onto the right account, and send change alerts**. A face-to-face meeting is insufficient grounds to waive privileged-account protection rules.

### 10.7. Service Identities Are Not Proofed "In Person"

Service accounts, workloads, and machines lack human bodies to appear at a counter. They require **owner registration, workload/purpose confirmation, creation-source control, secure credential issuance, periodic reviews, and revocation**. If a service owner leaves, transfer ownership and review related rights/secrets; do not assume a workload ceased merely because its original creator resigned.

## 11. Illustrative Scenario: New Employee Visiting the Office

Suppose employee **Minh** is scheduled to join Customer Support on 25/11/2026. HRIS recorded a Joiner event with record ID **worker-2081**, effective date, and manager. The employee visits the office for in-person verification two days before starting.

### 11.1. Intake

Authorized staff check the record ID from recruiting, confirm the **25/11** start date, employment relationship, required fields, and approved proofing request.

### 11.2. Verification

The verifier matches evidence against the presenter per policy, checks for duplicate identities, and records **VERIFIED** in the proofing record without storing full document images unless policy mandates it.

**Important:** a VERIFIED outcome on 23/11 does not mean the account must open fully on that day. IAM may stage the account and enroll authenticators within allowed bounds, yet business system access must obey effective dates and approvals.

### 11.3. Activation

On 25/11, HRIS confirms ACTIVE with no blocks. The IAM orchestrator activates the IdP account, enables MFA, and grants the Support group via RBAC. The CRM app receives provisioning via SCIM; IAM reads back account state and applied access.

### 11.4. Role Transfer and Departure

Three months later, Minh moves to Quality Management. Prior in-person proofing helps IAM know the right subject, yet **Mover must still revoke obsolete CRM Support access**. When Minh departs, linking `identityId` across accounts helps locate every account to disable, lock sessions, and revoke tokens per app capabilities.

**Lesson from the scenario:** proofing builds confidence in the **subject**, while JML and authorization maintain suitability of **access over time**. Both relate but neither replaces the other.

## 12. Auditing and Evaluation Metrics

### 12.1. Minimal Trail for an In-Person Session

It should be possible to answer:

- Which identity and source record were checked?
- **When, where, or through which intake point** did the session occur, and under which workflow/version?
- Which authorized staff member conducted it, and who approved exceptions if any?
- Which evidence category was checked and with what result; were copies stored?
- When was the outcome used to bind accounts/authenticators and activate permissions?
- Were discrepancies discovered later requiring revocation of proofing outcomes or granted access?

Logs must preserve traceability without containing secrets, full document details, or unnecessary biometrics. Systems must protect integrity, read access, and retention limits.

### 12.2. Metrics to Monitor

| Metric | Interpretation | Governance Value |
| --- | --- | --- |
| **Valid proofing completion rate** | VERIFIED sessions / total sessions to process | Capacity to complete within policy bounds |
| **Time from request to decision** | Eligible request arrival to VERIFIED/PENDING/REJECTED | Spot bottlenecks in onboarding |
| **Exception rate** | Sessions needing extra checks / total sessions | Evaluate data quality and execution |
| **Duplicate/wrong-link rate** | Mislinked accounts or duplicate records found / reconciled cases | Measure identity resolution risk |
| **Binding failure rate** | Authenticator/account enrollments mismatching identity or needing fixes | Control account takeover risks |
| **Access opened before effective date** | Accounts/entitlements exceeding limits before Joiner date | Detect premature provisioning |
| **Overdue exceptions** | Exceptions undecided past policy SLA | Control risk backlogs |
| **Valid re-verification rate** | Cases requiring and completing re-proofing per policy | Monitor recovery and change risks |

Metrics should be segmented by **user group, evidence type, location, risk level, and accessibility** to avoid optimizing speed by skipping checks or disadvantaging users needing accommodations.

## 13. In-Person Verification Deployment Checklist

| Question | Expected Evidence |
| --- | --- |
| Is there an HRIS/contract source or valid request prior to the meeting? | Record with reference ID, owner, effective date |
| Are risk-based check levels defined? | Policy by identity type and resource |
| Are verifiers authorized? | Staff roster/permissions and training records |
| Are duplicates and mismerged profiles prevented? | Persistent `identityId`, match/merge workflows |
| Is selected evidence appropriate? | Approved evidence list and check results |
| Is the right person matched to the evidence? | Session conclusion per prescribed method |
| Does missing evidence pause and escalate handling? | PENDING/REJECTED states, exception owner |
| Is stored personal data minimized? | Collection, access, and retention policies |
| Are authenticators bound to the right account? | `identityId–accountId` link record, binding logs |
| Does post-verification access require approval/role? | RBAC/ABAC, least privilege, and approval policies |
| Are accounts/access opened at the right time? | Checks on `effectiveAt` and HRIS status |
| Can SCIM/provisioning errors be detected? | Reconciliation and error queue handling |
| Can access be revoked on Mover/Leaver? | Account inventory, reconciliation, deprovision proof |
| Are recovery, rehire, and contractors handled? | Dedicated flows and accountable owners |
| Can proofing outcomes and active rights be proven? | Audit trail connecting proofing, binding, grants, revocation |

## 14. Common Misconceptions

1. **"Met in person means identity is verified."** Suitable evidence, validation, and accurate person matching are still required.
2. **"Verification succeeded so grant all requested access."** Authorization requires separate approvals and least-privilege principles.
3. **"One proofing lasts forever."** When suspicion arises, critical accounts recover, or trust conditions change, re-verification may be needed per policy.
4. **"Matching name and email links the right account."** Names collide and emails change/recycle; stable identifiers and linking rules are required.
5. **"Saving more document photos is safer."** Unnecessary data retention increases breach risks; weigh purpose and applicable mandates.
6. **"Locking the IdP account ends all app sessions."** Check sessions, tokens, credentials, and local permissions at target systems.
7. **"Service accounts also go through in-person verification."** Non-human identities require separate registration and ownership controls.

## 15. Self-Assessment Questions

1. Why are proving the visitor at the counter holds the right identity and proving they may enter the finance system two separate decisions?
2. How do **identity resolution**, **evidence validation**, and **identity verification** differ?
3. If HRIS lists a start date of tomorrow while proofing is VERIFIED today, should IAM open all permissions immediately? Why or why not?
4. An employee shares a name with a former worker whose old email was recently reassigned. What must be checked before linking accounts?
5. What types of information should be saved in a proofing result for auditing without keeping full documents?
6. Someone loses an MFA factor and requests re-enrollment at the counter. What risks arise at the account binding step?
7. A contractor is verified in person yet their contract has no end date. How should the IAM workflow respond?
8. Why does proofing not replace revoking access when an employee transfers departments or leaves?
9. When evidence discrepancies appear without enough basis to conclude impersonation, which status should the verifier record and how should they proceed?
10. An IdP account is locked at Leaver yet a SaaS app retains a refresh token. How does prior proofing help identify which accounts must be revoked?

## 16. Summary

**In-person verification** is an identity proofing method aimed at establishing confidence that the person present is the right subject of the inspected record. A trustworthy workflow requires **valid request provenance, evidence validation, person-to-record matching, exception handling, auditable outcomes, and secure identity/account linking**. Meeting face-to-face does not inherently ensure trust; quality comes from designing and enforcing controls.

In **Joiner–Mover–Leaver** identity lifecycle management, proofing outcomes support creating/activating identities for the right people and securely enrolling authenticators. **IdP/SSO** handles authentication; **SCIM/APIs** sync accounts; **RBAC/ABAC** determine permissions by job and context; **reconciliation and audits** verify grant–modify–revoke execution. When users change roles or leave, ongoing management of permissions, sessions, and tokens remains essential to prevent **residual access**, even when initial identity was verified in person.
