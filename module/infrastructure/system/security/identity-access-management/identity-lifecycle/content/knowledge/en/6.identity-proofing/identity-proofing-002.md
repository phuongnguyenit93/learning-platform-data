# Attribute Collection in Identity Proofing

A new employee starts work. The Identity and Access Management (IAM) system needs to know who that person is, which organizational unit they belong to, when their account should be activated, and who approves their access rights. If the system only asks for a full name and an email address, administrators have difficulty determining whether the profile is trustworthy; if it collects too much sensitive data, the organization increases the risk of data leakage and policy violations.

**Attribute collection** is an essential stage in **identity proofing**: selecting, receiving, and recording the information necessary to establish or verify an identity, along with the **provenance and evidence** needed to evaluate the trustworthiness of each piece of information. Collecting the right data from the start helps the system reduce duplicate profiles, create accounts accurately, grant appropriate permissions, and handle changes under the **Joiner–Mover–Leaver (JML)** model.

This lesson focuses on **attribute collection** rather than conflating it with login authentication or access authorization. We will examine common attribute groups, how to identify authoritative sources, data quality controls, and the risks of using attributes across IdP, SSO, SCIM, and RBAC/ABAC policies.

## 1. What Is an Identity Attribute?

An **identity attribute** is a characteristic or piece of information attached to a subject, such as an identifier, display name, organizational unit, relationship type with the organization, or contract end date.

An attribute can be:

- Information **self-declared** by the subject, such as a preferred display name.
- Information provided by an **authoritative management source**, such as employment status in an HR system.
- Information **verified from evidence**, such as the result of cross-checking a record under an approved process.
- Information **derived or computed**, such as target permission groups calculated from verified roles and departments.
- Information **dynamic by context**, such as device posture or time of access.

These categories have different levels of trust and lifespans. The fact that an attribute has been recorded in a database **does not by itself prove that it is accurate, current, or eligible to be used for granting permissions**.

### 1.1. Examples of Attributes in an IAM System

| Attribute | Question Answered | Illustrative Example | Notes |
|---|---|---|---|
| `subjectId` | Which identity record? | `person-00457` | Should be stable, not arbitrarily reused. |
| `displayName` | What name to display? | `Nguyễn Minh A` | Can change; unsuitable as a unique primary key. |
| `workEmail` | Where to contact for work? | `user457@example.invalid` | Can change or be reassigned to someone else. |
| `employmentStatus` | Current work status? | `ACTIVE` | Should come from an authoritative source with an effective timestamp. |
| `department` | Which organizational unit? | `support` | Can directly affect RBAC/ABAC. |
| `managerId` | Who approves along the reporting line? | `person-00211` | Requires checking the manager's relationship and lifecycle. |
| `contractEndAt` | When does the relationship end? | `2027-03-31` | Important for contractors/partners; requires appropriate source and timezone. |
| `proofingResult` | Has identity verification completed? | `VERIFIED` | Result status; does not replace evidence or policy. |

Data in the table is only a **design pattern**, not a mandatory structure of a specific IdP product or data standard.

### 1.2. Attributes Are Not Credentials

Three concepts are easily confused:

1. **Attribute**: information about a subject, such as employee ID or department.
2. **Credential**: a factor or secret used to prove control of an account, such as a security key, certificate, or password.
3. **Entitlement**: an access permission, such as being allowed to view customer records in department A.

For example, `department=support` is an attribute; it can be used by a policy to compute permissions. This attribute itself is **not a password**, nor is it **automatically a permission**. An attacker must not be allowed to self-modify `department` to obtain administrative privileges.

## 2. Where Does Attribute Collection Fit in Identity Proofing?

**Identity proofing** is the process of establishing an appropriate level of confidence that a subject represents a claimed identity, according to the purpose and risk level of the service. Steps may include collecting information, matching data or evidence, validating validity, and verifying the link between the participating person and the requested identity.

A useful breakdown:

| Stage | Objective | Example |
|---|---|---|
| **Collection** | Receive required data, source, timestamp, and related evidence. | Receive employee ID, start date, and department from HRIS. |
| **Validation** | Check whether data/evidence has valid format, characteristics, and status. | Verify that the record ID exists in the authoritative source. |
| **Verification** | Confirm that the participating subject is truly linked to that identity and evidence. | Match the candidate with the verified record per the hiring process. |
| **Enrollment / account setup** | Create or link the identity record and access mechanisms. | Create `subjectId`, link IdP account. |
| **Authentication** | Identify who is logging in during a specific session. | Log in with passkey and MFA. |
| **Authorization** | Decide whether to allow an action per policy. | Grant application access to active support staff. |

This is a **conceptual model for learning**, not implying that every organization must use the exact six steps or identical status names. The core point is: **completing collection does not mean it is verified; completing verification does not mean all permissions are automatically granted**.

### 2.1. Overview Flow

```mermaid
flowchart TD
    A["Authoritative source / subject / evidence"] --> B["Define minimal attribute set"]
    B --> C["Collect and record provenance"]
    C --> D["Normalize and check quality"]
    D --> E{"Sufficient trust for purpose?"}
    E -->|"Not yet"| F["Provide additional evidence / manual verification"]
    F --> D
    E -->|"Sufficient"| G["Create or link identity"]
    G --> H["Compute permissions per IAM policy"]
    H --> I["Provision to IdP / applications"]
    I --> J["Readback, audit, and lifecycle updates"]
```

An exception-handling path is necessary: an incomplete profile can be held in a pending-verification state, while sensitive privilege requests are withheld until policy requirements are met.

## 3. Determining Which Attributes Need to Be Collected

There is no single complete list of attributes applicable to all identity types. The set to collect must derive from the **processing purpose, business requirements, risk, policy, and subject type**.

### 3.1. Attribute Categories

| Category | Examples | Common Purpose |
|---|---|---|
| **Identification and mapping** | `subjectId`, source record ID, internal employee ID | Identify records stably, prevent mislinking. |
| **Descriptive information** | Name, display name, language | UI, communication, support. |
| **Organizational relationship** | User type, department, position, manager, sponsor | Derive target entitlements and accountable owners. |
| **Lifecycle status** | `PENDING`, `ACTIVE`, `SUSPENDED`, start/end dates | Activate or revoke at the right time. |
| **Contact channels** | Work email, phone used for appropriate purposes | Send notifications, complete registration. |
| **Source / evidence metadata** | Event ID, issuer, verification date, confidence level | Traceability and determining attribute usability. |
| **Access control attributes** | Tenant, region, business role, sensitivity tier | RBAC/ABAC when validly verified. |
| **System attributes** | Created/modified timestamps, sync status | Reconciliation, retries, auditing. |

Additional data may be needed to prove identity under a specific workflow, but collect only what is **truly needed** and authorized for processing. Highly sensitive data such as document numbers, biometric data, or identification photos require dedicated purpose, protection, and retention periods; do not bring them into IAM simply because they exist in another system.

### 3.2. Minimal Sets by Scenario

**Regular Employees**

- Linking identifier to a verified HR record.
- Employment status, start date, and current unit/role.
- Manager or owner requesting access provisioning.
- Work contact information if needed for activation and notifications.

**Contractors or Partners**

- Contract/authoritative record ID and relationship type.
- Accountable internal sponsor/owner.
- Project scope, effective date, and end date.
- Contact identity verified according to the risk level of requested permissions.

**Service Identities (Service Accounts / Workloads)**

- Workload or application ID in the service catalog.
- Owner team, technical purpose, and operating environment.
- Evidence of an authorized source to deploy/issue the identity.
- Required resources and actions, authentication method, review/expiry date.

For machines or workloads, "proofing" typically means **verifying provenance, workload identity, creation authority, and ownership**; human document-checking procedures cannot be mechanically applied to a container or CI job.

### 3.3. Data Minimization and Purpose Separation

Suppose the timekeeping system holds date of birth, home address, national ID number, and payroll data, while IAM only needs employee ID, employment status, and department. Copying the entire HR record into the IdP expands the sensitive data surface without improving authorization decisions correspondingly.

Design should start from:

1. **Purpose:** which IAM function does the attribute serve?
2. **Necessity:** can less sensitive data be used instead?
3. **Source:** which system is the canonical source for this attribute?
4. **Freshness:** will permissions still be valid if the attribute updates a few hours or days late?
5. **Retention:** until when does the data need to be kept?
6. **Sharing scope:** does the target application really need the raw attribute, or only the decision outcome?

Collecting less—but collecting the right data—reduces privacy risks, data drift, and operational overhead.

## 4. Attribute Sources: Not All Sources Are Equally Trustworthy

In IAM, an **authoritative source** is a system recognized by the organization as having authority over a specific set of attributes or events. "Authoritative" must be defined **per data field**, not necessarily for the entire profile.

Examples:

| Attribute | Preferred Authoritative Source | Sources That Should Not Decide by Default |
|---|---|---|
| Employment status | Approved HRIS / HR source | User self-selection on a form. |
| Current department | HRIS or delegated org system | `department` field self-submitted from a browser. |
| Project participation rights | Project system and authorized approvers | Unverified email content. |
| Contractor expiration date | Contract / contractor management system | Old date copied from a ticket. |
| Display name | Approved profile source or user-updated per workflow | Unchecked self-claimed data where a legal record is required. |
| Email channel verification | Process verifying control of the address | Simply checking that the string "looks like an email". |
| Workload identity | Deployment platform, registry, trusted issuer | Workload self-declaring `production-admin` and requesting access. |

**An authoritative source does not guarantee the data is always accurate.** The HR system may still lag in recording a department transfer; the contractor system may omit an end date. Therefore, processes must exist to detect and fix errors at the source, avoiding "quick manual edits directly in the IdP" that later get overwritten back to the wrong state on the next sync.

### 4.1. Collection Methods

- **Direct sync from source:** APIs, connectors, or events from HRIS, contract systems, or service catalogs.
- **Controlled forms:** allow self-declaration of appropriate fields and collect documents/evidence when needed.
- **Entry by HR or sponsor:** applied when the subject cannot act directly; must record the actor and authority.
- **Federation integration:** receive claims from a trusted configured issuer/IdP.
- **Management data cross-check:** confirm a code or status against a valid internal source.
- **Manual verification:** for cases with insufficient confidence, anomalies, or inability to automate.

Each channel must be evaluated for **spoofing risk**, **latency**, **accuracy**, **completeness**, and **ability to prove who confirmed the information**.

### 4.2. Claims from an IdP Are Not Enough to Prove Every Attribute

A token from an IdP may carry claims such as `email`, `sub`, `department`, or `groups`. A valid signature proves the message was issued by a valid issuer and has not been altered under the verification mechanism; it **does not automatically guarantee that every value inside the token was verified to the same level**.

For instance, if the IdP lets users edit `department` themselves, an application relying on that claim to unlock financial data could introduce a privilege escalation vulnerability. It is necessary to know **who updates the claim, its provenance, sync rules, freshness, and issuer trust level**.

SSO solves federated login; it does not replace input data evaluation or business-appropriate proofing requirements.

## 5. Step-by-Step Attribute Collection Process

A workflow can be organized into seven steps:

1. **Identify the use case**: employee onboarding, contractor, application user, privileged access, or service principal.
2. **Define the minimal schema**: required/optional, data types, constraints, sensitivity classification, and purpose.
3. **Identify sources and accountable owners**: which fields come from HRIS, managers, IdP, or self-declaration.
4. **Ingest over secure channels**: authenticated APIs, protected forms, or internal onboarding flows.
5. **Validate structure and normalize**: types, formats, value ranges, org codes, date/times, duplicates.
6. **Verify provenance and trust level**: is additional evidence or a verification step required?
7. **Store accepted attributes with metadata**: source, timestamp, verification status, and traceability.

If a request lacks critical data, the system should place the record in a pending-completion state, withhold sensitive permissions, or route to manual handling per policy. **Missing data should never be compensated for with overly broad default permissions.**

### 5.1. Example Joiner Flow

```mermaid
sequenceDiagram
    participant HR as HRIS
    participant IAM as Identity workflow
    participant PROOF as Proofing / Validation
    participant IDP as IdP
    participant APP as Target application
    participant AUD as Audit

    HR->>IAM: Joiner event + employment attributes
    IAM->>IAM: Attach source, event ID, effective time
    IAM->>PROOF: Check required data/evidence
    PROOF-->>IAM: Verification status and exceptions
    IAM->>IAM: Match/create subjectId, compute target entitlements
    IAM->>IDP: Create or link account
    IAM->>APP: Grant approved permissions
    IDP-->>IAM: Account status
    APP-->>IAM: Actual permissions after provisioning
    IAM->>AUD: Store decision, source, outcome
```

The diagram is a design example. Steps may be asynchronous and must support error handling in each system.

## 6. Attribute Normalization and Schema Management

Attributes can be semantically correct yet represented differently:

- `Full Time`, `full-time`, `FT` may refer to the same contract type in a system.
- The date `01/03/2027` can be misinterpreted without a day/month convention.
- A department may be recorded using a Vietnamese display name, an English name, or an organizational code.
- Email can change when an employee changes their name; Unicode in personal names must be handled properly rather than coerced to ASCII without basis.

A clear **data dictionary** and normalization rules should be established.

| Field | Type and Rules | Checks |
|---|---|---|
| `subjectId` | Stable identifier string issued by the identity management system. | Non-empty, unique within the identity domain. |
| `sourceEmployeeId` | Record link key from source; retain source namespace. | Do not reuse arbitrarily; check for collisions. |
| `departmentCode` | Value from a controlled organizational directory. | Valid code at the effective timestamp. |
| `employmentStatus` | Agreed-upon enum. | Reject self-set values from untrusted channels. |
| `effectiveAt` | Timestamp with explicit timezone or clear time convention. | Distinguish effective time from event ingestion time. |
| `sourceUpdatedAt` | Timestamp when the source recorded the modification. | Detect out-of-order stale events arriving late. |
| `assuranceStatus` | Verification status per internal policy. | Only authorized workflows may update. |

### 6.1. Which Fields Are Allowed to Be Null?

Do not make every field "required". For example, a service principal has no human full name or date of birth; a contractor may not have a standard employee department.

Instead:

- Define **required fields by subject type and use case**.
- Distinguish between **not yet collected**, **not applicable**, and **collected but unverified**.
- Do not insert dummy values to pass validation, such as `department=ADMIN` or `managerId=system`, if those values could participate in authorization.
- Attach **deadlines** and exception workflows for missing required fields.

### 6.2. Data Transformations Must Preserve Original Meaning

If the source uses `contractType=TEMPORARY`, IAM may map it to `employmentType=CONTRACTOR` under an approved rule. Maintain a **source value → normalized value → rule version** trail to explain decisions later.

Do not alter source records simply because the IdP permission model does not yet support a certain data type. Normalization is the mapping layer's responsibility, while source accuracy belongs to data governance.

## 7. Preventing Duplicate Identities and Linking Accounts

Attribute collection often leads to the question: does a new record represent a completely new person, or someone who already has an identity in the organization?

### 7.1. Why Should Matching Not Rely Solely on Name or Email?

Two people can share the same full name. One person can change their email after marriage or a company domain migration. An email address can be recycled. If a system automatically merges records based on string similarity, it can:

- Link a former employee's permissions to a new hire.
- Overwrite an existing profile.
- Continue permitting access after an employment relationship has ended.
- Lose the audit history of one of the two identities.

Therefore, **matching** must rely on scoped source keys, verified data, and conflict resolution workflows.

### 7.2. Handling Matching Outcomes

| Outcome | Meaning | Appropriate Action |
|---|---|---|
| **No matching record** | Likely a new subject. | Create identity once proofing is satisfied. |
| **Single reliable match** | Verified link to canonical source exists. | Link account or update status per rules. |
| **Multiple candidate records** | Cannot yet confirm which identity is right. | Pause auto-merge, route to controlled verification. |
| **Conflicting information** | Source keys/attributes are inconsistent. | Investigate source; do not grant access based on guesswork. |

If rehiring occurs, the system needs policies for **identity restoration**, **creating a new employment relationship**, and **linking history**. Previous entitlements must not be implicitly restored simply because the same person returns.

## 8. Storing Provenance, Trust Level, and Effective Timestamps

A single bare value like `"department": "finance"` cannot answer:

- Who asserted this value?
- Has the value been cross-checked or is it merely self-declared?
- From when is it effective?
- When did the system receive the value?
- If the source corrects it, which version is the latest?
- Is this value permitted for granting sensitive access?

A data design can store **per-attribute metadata**, for example (fictitious data and illustrative schema):

```json
{
  "subjectId": "person-0457",
  "attributes": {
    "departmentCode": {
      "value": "FIN-OPS",
      "source": "workforce-records",
      "sourceRecordId": "record-9134",
      "effectiveAt": "2026-12-01T00:00:00+07:00",
      "observedAt": "2026-11-28T08:15:00+07:00",
      "verificationState": "SOURCE_CONFIRMED",
      "mappingVersion": "v3"
    },
    "displayName": {
      "value": "Nguyen A",
      "source": "user-profile",
      "observedAt": "2026-11-28T08:16:00+07:00",
      "verificationState": "SELF_DECLARED"
    }
  }
}
```

Values such as `SOURCE_CONFIRMED`, `SELF_DECLARED`, and `v3` are purely illustrative; a real system must define formal, consistent assurance states and policies.

**Key takeaway:** "arriving later" does not always mean "effective later". An HRIS event received at 10:00 might request an access change effective from 08:00. At the same time, an old event replayed at 11:00 must not erase a Leaver decision effective at 09:00.

### 8.1. Time-Bound Attributes

Some attributes change slowly, like a stable identity ID; some change rapidly, like project roles, contracts, or device posture. Designs must address:

- **Effective dates** of attributes and events.
- **Expiration/review dates** for temporary permissions or relationships.
- **Acceptable latency** between the source, IdP, and applications.
- **Refresh rules** for stale data prior to sensitive decisions.
- **Source outage handling**: should new grants be denied or held in a restricted state?

Do not assume all attributes in a login token are always fresh; an issued token may carry stale claims until it expires.

## 9. Protecting Personal Data Right at Collection

Attribute collection may involve personal information. An IAM system must respect **data protection policies and applicable laws**, not just technical correctness.

Key measures:

1. **Purpose limitation**: use data for the defined proofing/IAM activities; do not implicitly reuse it for unrelated analytics.
2. **Data minimization**: collect the minimum sufficient for the purpose; avoid copying entire ID documents/evidence.
3. **Valid processing basis**: determine legal grounds and appropriate notices for the situation; do not assume consent is always the right mechanism.
4. **Data access control**: only necessary personnel and systems can view or modify each attribute group.
5. **Protection in transit and at rest**: use secure channels, encryption, or equivalent controls suited to sensitivity and architecture.
6. **Separation of data and evidence**: where possible, IAM retains only reference IDs/verification outcomes rather than copies of ID documents.
7. **Retention limits**: define when data/evidence must be deleted, anonymized, or retained to meet valid obligations.
8. **Data access auditing**: log who accessed or changed critical attributes, without logging secrets or full sensitive payloads.

**Example:** if proofing uses a photo ID, a SaaS application receiving access usually only needs to know the account passed the mandatory proofing step. There is no default reason to send the document scan to every SaaS application.

### 9.1. Rules for Logs and Validation Errors

An input validation error should return enough detail for a legitimate user to correct mistakes without exposing another person's record. For example:

- Appropriate: "Insufficient information to complete verification; please check through the support channel."
- Risky: "This identifier belongs to Nguyễn Văn B, phone xxx, department C employee."

Business logs should prioritize `subjectId`, event ID, failing field, and error category. Do not log passwords, tokens, document images, or full profiles as part of default error messages.

## 10. Threats and Controls During Attribute Collection

| Threat / Error | Consequence | Mitigation |
|---|---|---|
| **Self-declaring sensitive role/department** | Attacker requests unauthorized access via ABAC/RBAC. | Source decisions from authoritative systems; restrict user-editable fields. |
| **Impersonating someone else's record** | Takeover of identity or account ownership. | Risk-appropriate proofing, subject binding verification, duplicate checks. |
| **Forged source data** | False Joiner/Mover/Leaver events leading to improper grants/revocations. | Authenticate sources, restrict change permissions, record provenance and audits. |
| **Stale event arriving after a newer event** | Re-activating revoked access. | Versioning, effective timestamps, and reconciling latest source state. |
| **Incorrect identity merge** | Transferring permissions from one person to another. | Canonical-key matching, manual conflict resolution. |
| **Broad synchronization of sensitive data** | Leaking PII to multiple applications. | Data minimization, attribute allowlists, classification, and sharing limits. |
| **Unconfirmed source during data conflicts** | Policy relies on untrusted values. | Per-field source-of-authority rules and exception queues. |
| **Missing contractor end date** | Residual accounts remain after contract ends. | Mandatory expiration/owner and pre-renewal reviews. |
| **Unidentified service identity owner** | Abandoned API keys or technical accounts. | Workload inventory, owner, purpose, and offboarding triggers. |

Consider **integrity**, **availability**, and **confidentiality**: if an identity source goes down, the organization must still have an approved process for emergency Leaver handling, followed by reconciliation once the source recovers.

## 11. Attribute Collection for Joiner–Mover–Leaver

Attributes are not collected only once at onboarding. Across the IAM lifecycle, data must remain updated to reflect current business state.

### 11.1. Joiner: Attributes to Create Identity and Initial Access

Example when a new employee joins:

1. HR source emits a verified event containing record ID, start date, department, and manager.
2. IAM collects and normalizes the required attributes.
3. The proofing workflow checks whether sufficient confidence exists to establish the identity.
4. The system checks for duplicates and assigns a stable `subjectId`.
5. RBAC/ABAC policies compute **initial target entitlements** from trusted attributes and approvals.
6. IdP and applications are provisioned according to the effective date.
7. Provisioning results are read back and logged for audit.

For example, `department=engineering` does not automatically mean "allowed production admin access". Sensitive access requires proof of need and a separate grant workflow.

### 11.2. Mover: Changing One Field Can Change Many Permissions

An employee transfers from support to finance. Attributes to watch include new department, title/role, new manager, transfer timestamp, and approved exceptions.

A conceptual model:

```text
New source attributes
    ↓
Normalize + confirm source + effective timestamp
    ↓
Compute target permissions via RBAC/ABAC
    ↓
Compare against actual permissions
    ↓
Grant needed permissions and revoke old ones
    ↓
Read back state, write audit log
```

Do not simply update `department` in the profile and assume applications have removed old access. Direct entitlements, groups, sessions, PAM permissions, and internal application authorizations may require separate action or verification.

### 11.3. Leaver: Status and Timestamp Attributes Must Be Trustworthy

For Leaver, fields such as `employmentStatus`, `contractEndAt`, or `effectiveAt` determine when access is blocked. If the contract end date is wrong, revocation may be delayed.

The process must:

- Receive the event from an authoritative source.
- Determine the exact effective timestamp.
- Block login and privileged access according to urgency.
- Revoke related permissions, sessions, and credentials at target applications.
- Reconcile actual state and remaining exceptions.
- Retain necessary records per retention policy, rather than retaining access.

**Leaver does not mean immediately deleting all identity data**; retaining records for audit or legal obligations must be separated from the ability to log in.

## 12. Connecting Attributes with IdP, SSO, SCIM, and RBAC/ABAC

| Component | Role of Attributes | Points to Verify |
|---|---|---|
| **IdP / Directory** | Stores or references attributes, groups, and status for login. | Source of each field, edit permissions, sync frequency. |
| **SSO / Federation** | Transports claims from the issuer to applications. | Issuer, audience, lifetime, trust, claim provenance and assurance. |
| **SCIM / Provisioning** | Syncs User/Group objects and supported target attributes. | Mapping, applied status, connector errors, out-of-band permissions. |
| **RBAC** | Uses verified attributes to determine appropriate roles. | Do not turn self-declared roles directly into permissions. |
| **ABAC** | Uses subject/resource/context attributes for fine-grained decisions. | Trustworthiness, freshness, source, and fail-safe behavior when data is missing. |
| **IGA / Access Review** | Reviews whether attributes and permissions remain appropriate. | Owner, approver, outcomes, and exception expiration. |
| **Audit / SIEM** | Logs source of change, decisions, and effective status. | Avoid logging PII/secrets; protect log integrity. |

**SCIM does not perform identity proofing on behalf of source systems**. It is an object synchronization mechanism subject to each party's implementation capabilities. **SSO does not turn self-declared data into verified data**. And **RBAC/ABAC** only produce trustworthy decisions if inputs and policies are well-governed.

### 12.1. Only Pass Attributes That Applications Need

For example, a reporting application needs:

```json
{
  "subject": "person-0457",
  "department": "FIN-OPS",
  "employmentStatus": "ACTIVE",
  "entitlements": ["report-read"]
}
```

This payload is also only an **illustrative example**; real tokens require protocol-specific structure and validation. Applications do not inherently need an employee's national ID number, date of birth, or document images.

If an application only needs an **allow/deny** decision, an authorization layer can return the decision rather than distributing all raw attributes.

## 13. Designing Safe Workflows with Multiple Sources

In large systems, attributes can originate from multiple sources and occasionally conflict. A reliable process needs **per-attribute resolution rules**, rather than naively applying "last write wins".

### 13.1. Source Conflict Example

Suppose HRIS updated `department=finance`, while the IdP profile still holds `department=support`. Meanwhile, the user self-entered `department=admin` on a form.

If policy defines HRIS as the authoritative source for department, `finance` must be treated as the target state; the stale IdP value must be resynchronized; and the self-declared value must not be used to elevate privileges.

If HRIS is malfunctioning or other data conflicts, do not infer the department from an email address or group name. The system must flag the state as unverified and route to the owner, especially for sensitive permission requests.

### 13.2. Synchronization Must Reconcile Target State

```mermaid
flowchart LR
    HR["HRIS / Contract / Service catalog"] --> COL["Collection + Provenance"]
    SELF["Self-service / Proofing evidence"] --> COL
    COL --> VAL["Validation / Verification"]
    VAL --> REG["Identity registry + Field authority"]
    REG --> IAM["Policy engine: RBAC / ABAC"]
    IAM --> IDP["IdP / Directory"]
    IAM --> APP["SaaS / API / Cloud"]
    IDP --> RECON["Reconciliation / Audit"]
    APP --> RECON
    RECON --> REG
```

Events should carry unique IDs and timestamp/version metadata. For entitlement changes, processing must be **idempotent**: receiving the same event twice must not create two identities or grant duplicate permissions.

### 13.3. Handling Missing Input Data

Branching rules can be applied:

| Situation | Suggested Behavior |
|---|---|
| Missing optional attribute like display name | Allow completion if business needs are met and a safe appropriate default exists. |
| Missing source key needed for deduplication | Block automatic linking, require verification. |
| Missing attribute used to determine production access | Withhold production access until valid data/approval is present. |
| Attribute conflict between two sources | Follow source-of-authority rules; if unresolved, place in review queue. |
| Employment status is TERMINATED but app is unlocked | Prioritize access-blocking task and alert on latency. |
| Stale event arrives after Leaver | Prevent stale data from reactivating identity or entitlements. |

Specific rules must be defined according to risk level and operational requirements, especially for emergencies.

## 14. Complete Example: Attribute Collection for a Contractor

A contractor is hired to support deployment for 90 days. An internal sponsor requests read access to project documentation. This person previously worked as a collaborator two years ago.

**Input Context**

| Attribute | Illustrative Value | Expected Source |
|---|---|---|
| `externalPersonId` | `contractor-731` | Contract system |
| `sponsorId` | `person-021` | Verified sponsor |
| `projectId` | `project-alpha` | Project system |
| `contractStartAt` | `2026-12-05` | Contract |
| `contractEndAt` | `2027-03-05` | Contract |
| `accessPurpose` | Read deployment docs | Approved request |
| `proofingState` | Pending verification | Identity proofing workflow |

**Step 1 — Collection:** IAM ingests record ID, sponsor, term, project, and access need from authorized sources. The subject provides required supplementary information via a controlled channel.

**Step 2 — Verification:** the workflow validates record validity and binds the participating person to the requested identity. Proofing status changes only when policy-compliant results exist.

**Step 3 — Deduplication:** since this person collaborated previously, IAM searches for the prior identity link using reliable keys/evidence. It does not automatically restore old project permissions.

**Step 4 — Granting Access:** the system computes document-read access scoped to the exact project, time-bounded, with an accountable sponsor. Even though the "contractor" status is confirmed, it is insufficient basis for administrative rights.

**Step 5 — Mover:** if the contractor transfers to another project, IAM updates from the source and revokes permissions for the project no longer applicable.

**Step 6 — Leaver:** when the contract expires or terminates early, IAM blocks login, revokes related groups/permissions/sessions, and reconciles outcomes. Necessary records are retained per policy without retaining access.

This scenario shows that **good attribute collection governs all three JML phases**, not just account creation at Joiner.

## 15. Auditing and Measuring Attribute Data Quality

Without knowing data provenance and freshness, an organization struggles to explain why a permission was granted or why a terminated account still has access.

A collection/update event log should show:

- **Who or which system** initiated the change; event/source ID.
- **Which attribute** changed and the affected subject scope.
- **Authoritative source** and mapping/policy version.
- **Source timestamp**, IAM ingestion timestamp, and effective timestamp.
- **Verification status**, approval, or exception handling decision.
- **Which permissions were affected** and IdP/application update results.
- **Readback and audit status** of target systems.

For sensitive attributes, audits can record the **change type**, reference ID, and appropriate hash/technical metadata rather than copying full raw values into logs. Balance traceability with privacy and retention policies.

### 15.1. Metrics to Track

| Metric | Question to Answer |
|---|---|
| **Attribute completeness** | Percentage of profiles with all required fields by identity type. |
| **Verified attribute coverage** | Percentage of critical attributes with appropriate source and verification status. |
| **Source-to-IAM latency** | Time from source change until IAM updates. |
| **Duplicate identity cases** | How many suspected duplicate/mismerged cases require handling. |
| **Stale attribute rate** | How many attributes used in decisions exceed freshness thresholds. |
| **Provisioning divergence** | How many attributes at target applications differ from target state. |
| **Leaver data delay** | How many termination events arrive late or lack effective timestamps. |
| **Attribute correction turnaround** | How long it takes to fix incorrect data at the proper source. |

Metrics help uncover not only initial collection errors but also operational issues arising as systems, people, and responsibilities change.

## 16. Common Design Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Pulling all HRIS data into the IdP | Expands sensitive data and exposure surface. | Select an allowlist of attributes necessary for the purpose. |
| Trusting user-entered `role` fields to grant access | Allows self-elevation of privileges. | Use authorized sources and enforce policy checks. |
| Conflating collection with verification | Unverified data gets used for high-risk decisions. | Track proofing status and check assurance before granting. |
| Using email/name as unique ID | Mislinking upon name change or email recycling. | Use stable keys, source namespaces, and matching workflows. |
| Syncing with "last write wins" regardless of source | Self-declared data overwrites canonical sources. | Per-attribute source-of-authority, versions/effective time. |
| Missing end date for external identities | Contractors or partners retain access longer than needed. | Owner, expiration date, and renewal workflows. |
| Updating profile only without reviewing permissions | Movers retain old entitlements. | Recalculate, provision/deprovision, readback. |
| Logging sensitive values | Leaks PII/secrets into observability systems. | Log only required metadata, enforce access control and retention. |
| Leaving source errors and hand-editing in the IdP | Next sync overwrites or causes data drift. | Fix at canonical source with controlled exception workflows. |
| Not distinguishing human vs. workload identities | Applying unsuitable policies or neglecting service accounts. | Classify subject types and apply corresponding proofing sources. |

## 17. Scenario Exercises

### Scenario 1 — A Self-Declared Field Determines Permissions

An internal application lets employees choose their `department` in their personal profile. The application's ABAC policy permits reading financial figures if `department=finance`.

**Question:** Where did attribute collection go wrong? How can users continue editing their display name without being able to modify their department?

**Hint:** separate self-declared fields from authoritative fields. Display name may be updated via self-service under rules; `department` used for permissions must come from an approved organizational source and be protected from self-editing.

### Scenario 2 — Rehiring

An employee returns to work after one year. The new hiring record has a different email, while the IdP still holds the disabled old identity.

**Question:** Should a new identity be created immediately? Should old administrative groups be automatically restored?

**Hint:** use source keys/relationships and matching workflows to determine if it is the same person. Decide to link or create anew per policy; compute target permissions from the new role rather than restoring old entitlements by default.

### Scenario 3 — Contractor Missing Expiration Date

A manager requests production system access for a contractor but sends only full name, email, and the note "urgent". There is no contract ID, confirmed owner, or end date.

**Question:** Which attributes and evidence are missing? How should the system handle the sensitive access request?

**Hint:** establish the authoritative relationship, sponsor, task scope, effective/expiration dates, appropriate proofing, and approver. Do not derive production access merely from an email and a text note.

### Scenario 4 — Out-of-Order Events

IAM receives a termination event and locks the account at 09:00. At 09:05, a Mover event created the previous day finally arrives and requests switching groups to finance.

**Question:** Why is immediately applying the Mover event dangerous?

**Hint:** an event arriving later may describe an **older** business state. Compare version/effective time, reconcile against the current source, and ensure access is never reactivated after Leaver.

## 18. Attribute Collection Design Checklist

Before deploying a proofing flow or IAM update, verify:

1. Are **subject type** and **collection purpose** clearly defined?
2. Is the required attribute set truly minimal for the business need?
3. Does every critical attribute have a **source-of-authority** and accountable owner?
4. Are **self-declared**, **verified**, and **computed** values distinguished?
5. Does the schema validate types, allowed values, timestamps, and ID namespaces?
6. Are there workflows for handling missing, conflicting, or suspected duplicate profiles?
7. Are proofing outcomes separated from **authentication** and **authorization** decisions?
8. Are attributes used by RBAC/ABAC protected against unauthorized modification?
9. Are provenance, verification state, effective timestamp, and mapping version stored?
10. Upon role change, does the system recompute **target entitlements** and remove old ones?
11. Upon Leaver, are data and events sufficient to block access on time?
12. Do IdP/SCIM/applications perform readback and discrepancy reconciliation against the source?
13. Are sharing of PII, evidence data, and audit read permissions restricted?
14. Are there retention policies and correction workflows at authoritative sources?
15. Are owners, review dates, and lifecycles defined for contractors and machine identities?

## Conclusion

**Attribute collection** is the data foundation of **identity proofing** and the entire **IAM lifecycle**. A trustworthy record is not just values like name, email, or department; it requires a **clear collection purpose, authoritative source, evidence/verification status, stable identifier, effective timestamp, and auditability**.

In the **Joiner–Mover–Leaver** model, accurate and up-to-date attributes support account creation, access provisioning, adjustments upon role changes, and revocation when relationships end. **IdP and SSO** authenticate and pass claims, **SCIM** syncs data to applications, and **RBAC/ABAC** use attributes to make access decisions. These mechanisms only operate safely when data is collected, verified, usage-scoped, and **reconciled against current state**, thereby reducing **residual access** and preventing unnecessary data exposure.
