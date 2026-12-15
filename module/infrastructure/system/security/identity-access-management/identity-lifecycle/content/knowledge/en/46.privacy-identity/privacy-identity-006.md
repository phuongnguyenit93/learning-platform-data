# Identity data subject: Data subjects in the IAM identity lifecycle

> **Chapter:** Privacy and identity  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Objective:** Understand who a **data subject** is, how they relate to identity data and accounts, and how an organization receives, verifies, and fulfills personal-data requests across **Joiner–Mover–Leaver (JML)**. This lesson connects IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, reducing residual access, and protecting privacy.

## 1. Who is an identity data subject?

Under personal data protection frameworks, a **data subject** is typically the **individual to whom personal data relates**. Exact definitions and the scope of rights depend on applicable law. In IAM, this may be an employee, candidate, contractor, individual partner, customer, or end user.

Distinguish three entities:

- **Person / data subject:** the real individual to whom the data refers, such as an employee named An.
- **Digital identity:** the set of identifiers and system attributes representing An within a management domain.
- **Account:** a concrete account An uses in an IdP, SaaS application, or internal system.

**One person can have multiple digital identities and multiple accounts.** An account can be locked, renamed, or deleted while the person remains the data subject of historical records still tied to them.

For example: An has `personId=p-1207` in IAM, `iss` + `sub` in the IdP, a SCIM account in the work-management app, and a separate admin account. When An leaves, the accounts must be disabled or have permissions revoked. Yet some audit events recording entitlement grants/revocations may still constitute personal data related to An, requiring management under valid purposes and retention limits.

### 1.1. Data subject, requester, and account owner are not always the same

| Concept | Meaning | Example |
|---|---|---|
| **Data subject** | Individual to whom the data relates | An, a former employee |
| **Requester** | Person submitting a data request | An or an authorized representative |
| **Account principal** | Technical principal in sessions/APIs | `sub` in OIDC, service principal |
| **Identity owner** | Unit operating or managing IAM records | IAM platform or HRIS depending on the field |
| **Data controller / party deciding purposes and means** | Organizational entity deciding why and how processing occurs under applicable frameworks | Company managing HR |
| **Data processor / party processing on instruction** | Party processing data on the controller's behalf under applicable frameworks | SaaS or proofing vendor in the appropriate role |

Legal role names and obligations vary across jurisdictions; never assume every SaaS is a processor for every activity. What matters is having an **accountable owner** to answer requests, accurately identify data recipients, and coordinate fulfillment.

### 1.2. Are non-human identities data subjects?

Service accounts, workload identities, bots, CI pipelines, and servers are **not humans**; under many data protection frameworks, they are not data subjects. Nevertheless, a service identity registry may hold the name or email of a **human owner**; those fields can still be personal data of the owner.

Never apply a person's data rights mechanically to a service account. Equally, never ignore privacy merely because a log carries a workload tag: the log might contain `actorPersonId`, `approvedBy`, or user data processed by the workload.

## 2. A data subject is a subject of data, not just a row key in `users`

An individual may appear across many records:

```mermaid
flowchart LR
    PERSON["Person / data subject"] --> ROOT["Core identity in IAM<br/>personId"]
    ROOT --> HR["HRIS: employment relationship<br/>and org unit"]
    ROOT --> IDP["IdP: issuer + subject<br/>MFA and login"]
    ROOT --> MAP["Account registry<br/>application mappings"]
    MAP --> APP1["SaaS A: SCIM User"]
    MAP --> APP2["App B: local account"]
    ROOT --> ENT["Roles, groups, entitlements"]
    ROOT --> AUD["JML and audit events"]
    IDP --> LOG["Security/login events"]
```

A data subject's access or rectification request can span many systems, including retired systems or accounts currently unable to log in.

### 2.1. Choosing identifier keys to locate the right data

| Identifier | Scope | Warning |
|---|---|---|
| `personId` | Internal key within IAM domain | Keep stable, maintain rehire policy, never reuse |
| `employeeNumber` | ID in HRIS | May change or be reissued under business rules |
| `iss` + `sub` | One subject in an OIDC issuer | Never use `sub` alone across issuers |
| SAML `NameID` | Federation identifier per format and config | Can differ per service provider |
| SCIM `id` | Resource ID issued by one service provider | Do not use as an organization-wide ID |
| SCIM `externalId` | Value assigned by provisioning client | Must be scoped by application and tenant |
| Email, phone number | Contact/login attribute | Can change, be recycled, or belong to multiple people over time |

A request sent from `an@example.invalid` is **insufficient** to conclude every record that ever used that email belongs to An. Combine core identity, effective timeframes, data sources, and verified linking evidence.

### 2.2. Pseudonymous identifiers and name-stripped data

Replacing `personId` with a random code or hash does not automatically turn a record into anonymous data. If the organization retains a mapping table, or can identify An via groups, location, timestamps, and other sources, the record may still be personal data in the applicable context.

With OIDC `pairwise subject identifiers`, relying parties in different sectors can receive distinct `sub` values. IAM still needs a protected mapping mechanism to execute JML and valid data subject requests.

## 3. Data categories related to a data subject

When searching or classifying, do not query only the profile table:

| Group | Examples | Typically found in | What to watch |
|---|---|---|---|
| Core profile | `personId`, employee number, start date, department | HRIS, IAM | Authoritative source, change history |
| Proofing results | `verifiedAt`, assurance level, evidence reference | Proofing service | Raw evidence and outcome status carry different durations |
| IdP profile | `iss`, `sub`, user status, MFA methods | IdP | Never export secrets or recovery material |
| Target accounts | `scimId`, `externalId`, `active`, local ID | SaaS, account registry | Include tenant and deactivated accounts |
| Entitlements | Groups, roles, policies, grants/revocations | IAM, applications | Distinguish current state from history |
| Activity events | Login time, IP, device, failures | IdP, SIEM, logs | May contain other people's data |
| Auditing | Approver, policy version, purpose, outcome | IAM audit/ITSM | Keep sufficient evidence while limiting sensitive copies |
| Service metadata | Bot owner, secret approver | Service registry | Personal data inside non-human records |
| Replicas | Caches, queues, exports, backups, data warehouses | Multiple systems | May not be discovered by profile queries |

Not every field in a table containing `personId` belongs to a single individual. For example, `approvedBy` is data about the **approver**, whereas `subjectId` relates to the **grantee**. A single audit record can involve multiple data subjects, so responses must consider the rights and information of **third parties**.

## 4. Rights and requests an organization may need to handle

Specific rights, response deadlines, exceptions, and processing bases depend on jurisdiction, data types, organizational role, and circumstances. The table below maps **common categories of rights**, without asserting everyone holds every right in every situation.

| Request type | What the requester wants | IAM-linked example |
|---|---|---|
| **Right to be informed / transparency** | Know what data is processed, purposes, recipients, retention | Why does the IdP keep login events and SCIM send emails to SaaS? |
| **Access and copy** | Know or obtain information about data relating to them | View identity attributes, accounts, and entitlement history within permitted scope |
| **Rectification** | Fix inaccurate data, complete missing info | Wrong `orgUnitId` or name affecting app permissions |
| **Erasure** | Request deletion when applicable legal conditions are met | Delete proofing evidence past purpose, data in SaaS |
| **Restriction of processing** | Temporarily restrict how data is used in appropriate situations | Stop using a disputed attribute for decisions outside allowed scope |
| **Objection** | Object to processing under legal conditions and grounds | Using login events for behavioral analytics beyond initial purpose |
| **Withdraw consent** | Withdraw consent for consent-based processing if applicable | Stop sharing attributes for an optional feature |
| **Data portability** | Receive or transmit certain data in a suitable format per legal conditions | Export permitted account info, not internal IAM topology |
| **Automated decisions / contestation** | Obtain info or exercise rights over automated decisions per law | Request review of policy-based account rejection where protected |
| **Requests via representative** | Authorized representative or legal agent acting on behalf | Representative submitting a request for a departed employee |

Do not equate **deleting an account**, **deleting all personal data**, and **revoking login rights** as a single action. They have different scopes and may be requested on separate grounds.

## 5. Accountable parties in a data subject request workflow

An IAM-related request typically involves multiple data owners:

| Party | Typical responsibilities |
|---|---|
| **Privacy/DSR owner** | Intake, determine legal scope, deadlines, approve response |
| **IAM lifecycle team** | Map subject to accounts, JML state, and entitlements |
| **HRIS owner** | Confirm employment details and authoritative attribute source |
| **IdP/security team** | Manage verification factors, logins, sessions, and security events |
| **Application owner** | Locate data in apps; execute rectification/erasure/restriction |
| **Legal/compliance** | Assess exceptions, retention duties, disputes, statutory requirements |
| **Data processor/vendor** | Execute per role, contract, and agreed procedures |
| **Audit operator** | Retain minimal evidence and monitor process integrity |

Separate **permission to view data** from **authority to decide request validity**. Support staff may track ticket status without viewing document images, credentials, or sensitive audit contents.

### 5.1. A data subject request can yield multiple outcomes

An erasure request may result in:

- Deleting some copies no longer needed.
- Correcting inaccurate data at the authoritative source and pushing updates to targets.
- Restricting processing of records retained for valid obligations.
- Denying or partially limiting a request where valid grounds apply.
- Providing reasons and response/appeal procedures per legal requirements.

Do not design systems as if only two states exist—`deleted=true` or `request_denied=true`—for all data about a person.

## 6. Lifecycle of handling a data subject request

An overall workflow:

```mermaid
flowchart TD
    A["Receive request / case ID"] --> B["Classify right, scope, law, and deadline"]
    B --> C["Verify requester and representative authority"]
    C --> D{"Sufficient trust and authority?"}
    D -- "No" --> E["Request proportionate additional verification"]
    E --> C
    D -- "Yes" --> F["Match subject to scoped identity/accounts"]
    F --> G["Discover data across sources, IdP, apps, logs, copies"]
    G --> H["Evaluate purpose, others' rights, legal holds, exceptions"]
    H --> I["Plan actions per dataset and consumer"]
    I --> J["Rectify / provide / restrict / delete per applicable right"]
    J --> K["Reconcile outcomes, errors, unconfirmed targets"]
    K --> L["Approve response and deliver via secure channel"]
    L --> M["Save minimal audit, close or track exceptions"]
```

A request should not be marked "completed" merely because a command was sent to a SaaS. Track **what the recipient confirmed**, whether any target failed, and which portions were legitimately restricted or retained.

### 6.1. Manageable fields for a DSR case

```yaml
caseId: dsr-case-2081
requestType: access
receivedAt: "2026-11-23T08:00:00Z"
requesterType: data-subject
subjectRef: person-1207
verification:
  status: verified
  methodRef: proofing-workflow-37
scope:
  - iam-identity
  - idp-account
  - application-accounts
  - authorized-audit-evidence
decision:
  status: in-review
  policyVersion: dsr-policy-v2
destinations:
  - hris
  - identity-provider
  - scim-targets
retentionPolicyRef: dsr-case-retention
```

This illustrative structure is an **internal workflow contract**, not a statutory legal form. In production, manage legal basis, deadlines, intake channels, scope, authorizations, per-system results, and exception handling. Avoid storing document scans or authentication secrets inside tickets when a reference ID to the verification step suffices.

## 7. Verifying the requester without excessive extra data collection

Responding to the wrong person can cause **a new data breach**. Yet demanding everyone re-upload identity documents in every case also increases data collection and risk.

Apply verification **proportionate to the risk and the data to be disclosed**:

1. Check whether an active secure login session, MFA, and authenticated account relationship can be used.
2. If the data subject no longer has an account or cannot use that method, offer an appropriate alternative verification channel.
3. Verify **authority to represent**, legal relationship, and delegation scope when the sender is not the subject.
4. Restrict evidence strictly to DSR verification; never propagate it to target applications.
5. Record **workflow ID, verification result, and timestamp** instead of scans or secrets whenever sufficient.
6. Design defenses against social engineering and account takeover for sensitive data downloads.

Never trust a sender's email or phone number alone as absolute proof. Emails can be recycled; mailboxes can be compromised; phone numbers can change owners or face SIM-swap attacks.

### 7.1. Leavers without SSO retain rights when applicable law provides them

After Leaver, the IdP may have disabled the account. **Never require logging in with the very disabled account** as the sole condition for exercising data rights. Design an off-SSO intake and verification channel with fraud controls and data protection.

Equally, letting a former employee submit a request **does not mean reopening internal accounts** or granting access to HRIS, IdP, or audit stores.

### 7.2. Representatives, guardians, and stakeholders

Depending on the applicable framework, requests may come from representatives, guardians, or competent authorities. Never assume a direct manager, relative, or former account holder is automatically permitted to receive the subject's data. Verify supporting authorization documents and scope, and restrict data copies supplied to representatives.

## 8. Finding data on the right subject across multiple systems

A major challenge in DSR is **identity resolution**: locating the exact records of an individual without conflating people with similar names or emails.

### 8.1. Subject-to-account graph

A minimal mapping table design:

```text
PersonIdentity(personId, lifecycleState, sourceRef)
IdpLink(personId, issuer, subject, tenantId, validFrom, validTo)
AppAccount(personId, applicationId, tenantId, accountId, externalId, active)
EntitlementHistory(personId, resourceId, entitlementId, validFrom, validTo)
RequestCase(caseId, subjectId, requestType, verificationRef, state)
RequestTarget(caseId, targetSystemId, status, evidenceRef)
```

Control points:

- `personId` is never reused within the defined management domain.
- `sub` is unique only within `iss`; app IDs must bind `applicationId` and `tenantId`.
- Mappings preserve **effective timeframes** to distinguish previous and current holders of an email/username.
- One person can hold multiple accounts, including privileged ones; use a verified linking policy.
- A service identity may have a human owner, yet never automatically merge service data with the owner's personal data.
- Never use "same email" as sole proof to join data across distinct tenants.

### 8.2. Handling uncertain identity matches

If two records appear to belong to the same person without sufficient proof, flag a **matching exception** for authorized verification. Never auto-merge records and send another person's copy to the requester.

Sensitive scenario examples:

| Scenario | How to handle |
|---|---|
| An email previously belonged to A, now belongs to B | Use time-bounded account ownership and core identity |
| A rehire receives a new HRIS ID | Follow rehire policy; verify before linking histories |
| An employee has a separate admin account | Check privileged account mapping to `personId` |
| A user exists in two SaaS tenants | Scope mappings by tenant; avoid blindly using one shared ID |
| Logs contain only shared IPs | Never assume an IP is solely one individual's data |
| Truly anonymized data | Assess whether identifiability remains before processing by subject |

### 8.3. Covering data beyond account tables

Search logs, caches, queues, data warehouses, CSV exports, and vendor-held data within the organization's scope of responsibility and legitimate retrieval capability. However, do not ingest unrelated data out of purpose merely to build an all-knowing DSR warehouse; use **federated search** and on-demand queries.

## 9. Right of access: generating a safe response package

When fulfilling a valid access request, do not simply run `SELECT * FROM users WHERE email = ...`. Determine scope, entitlements per record type, and applicable exceptions.

### 9.1. Information that may need evaluation for disclosure

- Identity attributes processed by the organization, plus details on purposes, recipients, data categories, and retention.
- Linked account/application lists if within scope and not exposing security secrets needing protection.
- Information about events or decisions directly relating to the data subject within applicable legal scope.
- Data sources, rectification procedures, and contact points where appropriate.
- Information regarding automated decision-making when within the scope of rights.

### 9.2. Data requiring protection or restriction review

- Password hashes, recovery codes, TOTP seeds, private keys, access/refresh tokens.
- Workload secrets or shared credentials.
- Other individuals' personal data in shared tickets, logs, or approval records.
- Security investigation details, fraud-detection rules, or trade secrets covered by valid statutory restrictions.
- Data contents unrelated to the requester.

You cannot exclude all security logs from requests by default, nor can you auto-export the entire SIEM. Applying exceptions must follow law, scope, risk level, and explainable decisions.

### 9.3. Field-controlled responses

Internal record example:

```json
{
  "subjectId": "p-1207",
  "applicationId": "repository-hosting",
  "accountId": "usr-881",
  "entitlements": ["repo-read"],
  "approvalActorId": "p-3001",
  "securityNotes": "internal-detection-rule",
  "tokenReference": "secret-vault-ref-88"
}
```

An appropriate response may state the linked account, in-scope permissions, timestamps, and processing information. `approvalActorId` involves another person, and `securityNotes`/`tokenReference` require review, masking, or exclusion under valid decisions. No single redaction rule fits all cases.

### 9.4. Delivery channel and format

Exports must go through an appropriate secure channel accessible only to verified individuals; apply download expiration, step-up authentication, and download auditing. Avoid sending full sensitive datasets over plain email when sensitivity is high or the channel is unsuitable.

For CSV/JSON files, defend against **CSV formula injection**, verify encoding, sanitize user-supplied strings, and minimize unneeded metadata. Every exported file is itself a replica requiring retention and deletion per policy.

## 10. Rectification: fix at the authoritative source and propagate changes

A data subject may spot an incorrect name, wrong department, start date, or account state. Rectification must respect **data ownership**, rather than patching individual apps ad hoc.

Example:

```mermaid
sequenceDiagram
    participant S as Data subject
    participant D as DSR workflow
    participant H as HRIS
    participant I as IAM
    participant P as IdP/SCIM targets
    S->>D: Request to fix orgUnitId
    D->>H: Verify with authoritative source
    H-->>D: Decision / verified value
    D->>I: Update desired identity state
    I->>P: Update required targets
    P-->>I: Per-target outcome
    I-->>D: Reconciliation / errors
    D-->>S: Appropriate fulfillment result
```

Never let a DSR form allow self-declaring `department=finance` and pushing straight into the policy engine, because that attribute governs access permissions. Confirmation from HRIS or the authoritative source is required.

### 10.1. Correcting data while preserving history

If an attribute was previously erroneous, keeping **evidence of the correction** may be needed to explain past IAM decisions. That differs from continuing to use the wrong value for authorization.

Systems should distinguish:

- **Current authoritative value:** used for new decisions.
- **Correction event:** who fixed it, timestamp, basis, or request ID.
- **Historical decision evidence:** values or references sufficient to explain past decisions under control.
- **Downstream state:** confirmation that IdP, SCIM, and SaaS updated or still show errors.

### 10.2. Concurrent Mover and error corrections

When a user switches departments, source events carry `effectiveAt` and version numbers. A late correction request may dispute a past point-in-time state. Never treat the "last-arriving event" as authoritative without inspecting effective time, source, and version.

## 11. Erasure requests: distinct from account deactivation

An **erasure/deletion request** must be assessed against applicable legal criteria and obligations. Not every record is erased immediately, nor may every record retained on a valid basis continue being used freely.

A tiered processing model:

| Group | Action to evaluate |
|---|---|
| Raw proofing data | Delete once purpose/retention basis expires; confirm replicas |
| Active HRIS | Check ongoing HR management or contractual obligations |
| IdP profile | Disable/delete account where appropriate; manage sessions and authenticators separately |
| SCIM SaaS profile | Inspect deactivate/delete APIs and vendor retention policies |
| Account mapping | May retain minimally to verify deprovisioning and prevent identity mislinking |
| Entitlement history | Revoke current access; retain historical evidence where justified |
| Audit/security events | Consider investigative needs, retention duties, and third-party rights |
| Exports, caches, backups | Handle per replica lifecycle policies and restore capabilities |

### 11.1. Warning against deleting mappings too early

In Leaver, deleting `personId → applicationAccountId` before reconciliation can destroy visibility into still-active accounts. **Block access first**, handle target accounts, and retain controlled mappings until deprovisioning purposes and active obligations conclude.

### 11.2. "Deactivating an account" is not "erasing all data"

In SCIM, setting `active=false` typically deactivates an account; it does not guarantee the provider erased profiles, sessions, data warehouses, or backups. When erasure is approved, the workflow must determine exactly what **deactivate, delete, anonymize, and restrict** mean in each system.

### 11.3. Legal holds and data retention bases

A record may fall under retention for disputes, audits, or other obligations. Manage exceptions/holds with explicit scope, approver, review milestones, read permissions, and rationale. A hold can prevent erasing **specific records**; it never authorizes restoring logins or reusing data for expired purposes.

## 12. Restriction, objection, and withdrawal of consent

These request types are not identical:

- **Restriction:** limits certain processing activities under applicable conditions; records may stay stored under control.
- **Objection:** the subject objects to processing under specified legal grounds and conditions.
- **Withdrawal of consent:** withdraws consent for consent-based processing where applicable under law/policy.

In IAM, distinguish **purposes**:

| Purpose | Example | Design hint |
|---|---|---|
| `account-provisioning` | Create accounts for a valid relationship | Verify specific basis; do not assume consent-based |
| `authentication` | Authenticate sessions and MFA | Minimal data to protect accounts |
| `access-authorization` | Evaluate access groups and attributes | Block when identity is invalid |
| `security-monitoring` | Detect anomalous logins | Dedicated purpose, retention, and access controls |
| `optional-profile-personalization` | Avatar/voluntary preferences | Can stop or withdraw via appropriate mechanism |
| `audit-evidence` | Prove entitlement grants/revocations | Consider retention duties and usage limits |

Withdrawing consent for an optional feature does not mean disabling all security controls on the account. Conversely, never invoke "security" overly broadly to keep using data for a feature lacking an authorized purpose.

### 12.1. Purpose-based enforcement

A policy may include:

```text
allow_read_attribute when:
    consumer is authenticated
    AND requestedPurpose is in approved purposes for consumer
    AND attribute is in the allowlist of that purpose
    AND subject/tenant/resource is within request scope
    AND no processing restriction blocks this action
```

Frontend-supplied `requestedPurpose` values **must never be trusted blindly**. Bind them to client identity, workflow, case ID, and server-verified context.

## 13. Data portability: separating personal data from system secrets

Certain frameworks allow receiving or transmitting certain categories of data in a structured, machine-readable format under defined conditions. **The scope of provided data does not mean exporting the entire IAM database.**

Evaluate:

- Which data was provided by the subject or falls under applicable portability scope?
- Are inferred items like risk scores, admin permissions, or fraud models in scope?
- Is other people's data present in tickets, groups, or audit records?
- Is the recipient verified, the channel secure, and are copies controlled?
- Does the export expose credentials, secrets, internal system topology, or protected security details?

For example, a profile export can include fields the user is entitled to receive; it must **never** contain system private keys, refresh tokens, entire RBAC policies, or coworkers' private info.

Never promise that all IAM data is portable under any framework. Establish concrete scope, exceptions, formats, and bases.

## 14. Automated decisions, ABAC, and explainability where applicable

IAM can make automated decisions:

- Whether a Joiner qualifies for account creation.
- Which baseline access groups an employee receives.
- Whether to allow resource access from a non-compliant device.
- Whether to terminate a session due to high login risk.
- Which entitlements Mover/Leaver must revoke.

Not every automated IAM decision falls under legally significant automated decision-making across all laws. However, decisions substantially affecting an individual should maintain **clear attribute provenance, policy versions, appropriate review/appeal paths, and auditing**.

Policy example:

```text
permit(subject, action, resource, context) when:
    subject.lifecycleState == "active"
    AND "finance-reader" in subject.entitlements
    AND subject.orgUnitId == resource.ownerOrgUnitId
    AND context.deviceCompliant == true
```

If `orgUnitId` is wrong due to an erroneous HRIS update, the user needs a controlled rectification request path. Never unlock access by letting users edit `orgUnitId` on the frontend; fix it at the source and recompute policy.

### 14.1. Decision evidence

```json
{
  "decisionId": "authz-7701",
  "subjectRef": "p-1207",
  "policyVersion": "finance-access-v3",
  "sourceVersions": {
    "orgUnitId": 18,
    "lifecycleState": 9
  },
  "action": "report.read",
  "result": "deny",
  "reasonCode": "unit_mismatch",
  "occurredAt": "2026-11-23T09:00:00Z"
}
```

This record preserves enough metadata to trace a decision without storing full personal profiles inside the policy engine. What is disclosed to the data subject must be evaluated separately from internal audit storage.

## 15. Joiner: data subject rights start before an account is active

**Joiner** may begin at candidate or contractor intake before an IdP account is issued. Data may be collected for recruiting, proofing, onboarding, contracting, or initial provisioning; each purpose has its own scope and retention.

Good design requires:

1. Defining sources and purposes for each attribute group.
2. Providing appropriate notice to individuals whose data is collected per applicable law.
3. Avoiding replicating document scans and proofing data across multiple applications.
4. Enabling detection and correction of identity errors before granting privileged access.
5. Providing an intake channel for data requests even before an account is created.
6. Handling canceled onboarding: revoking invitations, pre-created accounts, and temporary data.
7. Reconciling SaaS/IdP to avoid unmanaged accounts after failed onboarding.

### 15.1. Proofing and sensitive data

The proofing service may need original documents; IdP/IAM typically need only the outcome, timestamp, source, and appropriate assurance level. If a data subject requests access or erasure of proofing evidence, the workflow must route to the authoritative custodian and evaluate retention windows/obligations.

Never send raw evidence to helpdesk merely so helpdesk knows "verified or not." When verifying a DSR requester, reuse a secure, proportionate method without creating unnecessary extra copies of documents.

## 16. Mover: data subjects may request fixes to errors affecting access

**Mover** changes roles, departments, managers, locations, or relationship types. A stale attribute can keep driving RBAC/ABAC and cause wrongful grants or denials.

Example where An transfers from Support to Finance:

| Item | Before Mover | After Mover | What to verify |
|---|---|---|---|
| `orgUnitId` | `support` | `finance` | HRIS source, `effectiveAt`, and version |
| Default role | `support-reader` | `finance-reader` if eligible | Revoke old rights; grant new rights per policy |
| IdP/SCIM groups | Support group | Needed Finance groups | Update apps and sessions/caches |
| Historical data | Support grant events | Retained under control | Never use as current entitlement |
| DSR rectification | Request to fix role data | Verify from authoritative source | Prevent users from self-editing privileged attributes |

A rectification request may arrive simultaneously with an HRIS mover event. Handle **effective time, source version, and idempotency**; prevent older updates from overwriting newer state.

### 16.1. Residual access and privacy

Retaining Support permissions after moving to Finance not only violates least privilege, it also allows viewing customer data outside the new job's purpose. Mover must address both **permissions** and **attributes/claims shared** with former applications.

## 17. Leaver: stop login while still handling data rights appropriately

On Leaver, IAM must handle **the departing person's access rights** and **rights regarding data relating to that person** as two separate tracks.

### 17.1. JML security flow

- Receive termination event from the authoritative source.
- Disable the IdP account and block new authentication.
- Revoke refresh tokens/sessions or apply practical controls to still-valid tokens.
- Disable/deprovision accounts at applications via SCIM/APIs/runbooks.
- Revoke groups, roles, VPN, SSH keys, secrets, and direct privileges.
- Reconcile all targets to catch active accounts or entitlements.
- Retain revocation evidence minimally per retention schedule.

### 17.2. Post-departure data subject request flow

- Accept requests through a channel independent of the locked account.
- Verify the requester and determine data scope.
- Use historical mappings under restricted permissions to locate deactivated accounts accurately.
- Evaluate access/rectification/erasure requests against data and bases in each system.
- Restrict who can view HRIS files, termination reasons, and audit evidence.
- Never reopen SSO or grant app rights just so a former member can "download their own data."

**Deactivation does not automatically mean data erasure.** Equally, retaining post-departure audits does not authorize reusing data for unrelated analytics.

### 17.3. Rehire

When a former member returns, the organization must verify identity and the new relationship. Historical records can help prevent duplicates yet must never restore all old entitlements. Any data request from a prior employment period must be evaluated under applicable scope and accountability.

## 18. IdP, SSO, OIDC/SAML, and data subject rights

The IdP holds many attributes; relying parties receive needed claims. DSR needs to know **what data was released to whom** and **what copies applications still retain**.

### 18.1. OIDC subjects and claims

In OIDC, `iss` and `sub` identify the subject within the issuer's scope; ID tokens also carry required claims like `aud`, `exp`, and `iat`. Optional claims such as email, name, phone number, or groups require dedicated release purposes.

OIDC-related DSR actions typically include:

- Fixing `name`/`email` at the source and syncing to relying parties that need to know.
- Identifying where claims created local profiles.
- Refreshing caches/sessions when authorization-impacting attributes change.
- Never assuming deleting an IdP account automatically clears every app's local profile.
- Never putting tokens, secrets, or private data of other clients into exports.

### 18.2. SAML

SAML `NameID` and attribute statements must be interpreted within federation configuration. A signed assertion protects integrity; it does not hide contents. When fixing or halting attribute sharing, review the service provider's attribute release policy and data saved by the app.

### 18.3. DSR does not confer authority to self-edit claims

Fields such as `isAdmin`, `groups`, `lifecycleState`, or `clearance` typically drive authorization. A data subject may request review or rectification of inaccurate data under applicable rights, yet **never gains the right to assign admin roles** by submitting a profile-correction request.

## 19. SCIM and target systems: executing requests per application

SCIM 2.0 supports creating, reading, updating, PATCHing, and deleting resources depending on implementation. IAM must distinguish **desired state** from **actual state** at each target.

Example updating an attribute following a verified rectification request:

```http
PATCH /scim/v2/Users/app-user-402 HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <redacted>

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "path": "name.givenName",
      "value": "An"
    }
  ]
}
```

Before calling the API, verify this is the **right application, tenant, and account**, that the field is in schema and supported by the connector, that the change was approved by the authoritative source, and that authorization-controlling attributes are not altered from unverified requests.

### 19.1. SCIM deactivation on Leaver

```http
PATCH /scim/v2/Users/app-user-402 HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <redacted>

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "path": "active",
      "value": false
    }
  ]
}
```

This command deactivates per provider mechanics; **it is not a command to erase all personal data**. When a valid erasure request arrives, follow workflows aligned with vendor APIs/capabilities and retention contracts, with separate confirmation.

### 19.2. Reconciliation after a data request

A system may accept PATCH without syncing permissions or while caching an old profile. You must:

- Confirm update outcome on the target resource.
- Check groups/direct permissions if relevant.
- Handle retries, rate limits, and unsupported-field errors.
- Record proof-of-completion per consumer.
- Clearly note incomplete portions in internal reports and respond per proper procedure.

## 20. RBAC/ABAC, least privilege, and access to DSR dossiers

DSR workflows often require accessing highly sensitive data. A dedicated policy layer is required to stop handlers from over-reading.

| Role | Actions grantable per duty | Restrictions |
|---|---|---|
| Intake agent | Receive cases, view status and deadlines | Cannot view credentials or original ID scans |
| Verification operator | Inspect requester verification outcomes | Only required proofing data |
| Application custodian | Search and execute actions in managed targets | Only accounts/tenants in assigned cases |
| Privacy reviewer | Decide response scope, exceptions, redaction | Does not gain admin rights over every system |
| Security investigator | View security events for authorized cases | Never use outside investigation purposes |
| Audit reviewer | Inspect decisions and action outcomes | Cannot alter logs or reopen accounts |

ABAC can combine `caseId`, `purposeId`, `subjectId`, `tenantId`, record classification, reviewer permissions, assignment validity, and case status.

Pseudocode:

```text
permit(operator, action, record, case) when:
    operator.lifecycleState == "active"
    AND case.status in {"verified", "approved"}
    AND operator.assignedCases contains case.caseId
    AND record.tenantId == case.tenantId
    AND record.subjectId in case.verifiedSubjectScope
    AND action permitted by purpose + classification
```

Never trust `caseId` or `purposeId` from the frontend without verifying relationships and permissions on the backend. Use auditing to detect bulk exports or queries on subjects outside assigned cases.

## 21. Sensitive identity data and third-party information

One person's dossier can contain data belonging to several individuals:

- In tickets, data about customers and support agents.
- In audits, `subjectId` is the grantee and `approvedBy` is the approver.
- In HRIS, `managerId` points to another manager.
- In group chats or security events, coworkers' identities may appear.

Never export raw records when portions contain other people's private data. Perform **field-level review**, redaction, or appropriate summaries per rights and applicable law.

### 21.1. Protecting proofing, credential, and recovery data

The following materials need dedicated controls:

| Data | Recommended handling |
|---|---|
| Document scans | Dedicated store; verify need to issue copies and secure channel |
| Biometrics/liveness | Use only within authorized scope; never copy into tickets |
| TOTP seeds/recovery codes | Exclude from routine data exports |
| Workload private keys | Never disclose, as these are system credentials |
| Access/refresh tokens | Revoke/protect; never write into DSR logs |
| Security investigation notes | Assess disclosure scope and valid exceptions |
| Sensitive roles/groups | Evaluate how to explain rights without exposing operational secrets or others |

Pseudonymized information remains personal data if reverse linking is possible. Encryption likewise does not replace evaluating disclosure rights.

### 21.2. Service owner data

For example, a service registry contains:

```json
{
  "serviceIdentityId": "svc-report-prod",
  "ownerTeamId": "platform-team",
  "ownerPersonId": "p-1207",
  "createdByPersonId": "p-0911",
  "credentialReference": "secret-manager-ref-31"
}
```

`ownerPersonId` and `createdByPersonId` relate to different individuals. If An requests their personal data, the workflow checks which fields tie to An, yet must never return service secrets or other owners' data merely because An's name appears in the record.

When an owner leaves, transfer ownership and review secrets; never auto-delete a production workload still serving business needs. Handle JML impacts on service accounts separately from individual data rights.

## 22. Retention, legal holds, and DSR case replicas

**DSR cases generate new personal data:** requester details, verification evidence, request scope, export packages, response text, and action audits. Establish a dedicated retention schedule.

### 22.1. Records to segregate

| Record | Potentially valid purpose | Risk if over-retained |
|---|---|---|
| DSR case metadata | Track and prove request fulfillment | Exposes request types and contact details |
| Identity verification reference | Prove requester was verified | Exposes IDs if raw evidence is embedded |
| Export package | Deliver data to requester | Highly concentrated replica of PII |
| Decision record | Explain grants/restrictions/partial denials | May hold sensitive or legal details |
| Target confirmations | Verify fixes/deletions per app | Links identity and systems |
| Audit trail | Tamper resistance, accountability | Storing full request/response builds a second vault |

Export packages require access expirations, post-purpose destruction mechanisms, and appropriate download controls. Never use export packages as long-term IAM data sources.

### 22.2. Legal holds do not reopen access

Some records may need retention for valid disputes or investigations. Manage holds with explicit scope, owner, basis, and review. **Holds preserve evidence**—they never restore accounts, reactivate revoked credentials, or authorize reusing data for expired purposes.

### 22.3. Backups, deletion, and restores

If a record is deleted from the database while old backups still hold it, enforce backup policies, restore limits, and processes to replay deletion/revocation decisions. When restoring IAM, pull the latest JML state, revocation ledger, and DSR deletion outcomes so old permissions never return.

**Tombstones** or deletion ledgers help stop stale provisioning events from recreating accounts, yet ledgers also need their own purpose, data scope, and retention; never retain them indefinitely by default.

## 23. Designing DSR orchestration without breaking the IAM lifecycle

A practical architecture may include:

```mermaid
flowchart TD
    PORTAL["DSR intake / secure channel"] --> WF["DSR workflow + deadlines"]
    WF --> PROOF["Verification / delegated authority"]
    PROOF --> GRAPH["Subject-resolution service"]
    GRAPH --> MAP["IAM identity & account mappings"]
    GRAPH --> HR["HRIS"]
    GRAPH --> IDP["IdP / SSO logs"]
    GRAPH --> APP["SCIM + application adapters"]
    GRAPH --> AUD["Audit / security records"]
    WF --> POLICY["Policy, privacy, legal/retention review"]
    POLICY --> TASKS["Scoped target actions"]
    TASKS --> HR
    TASKS --> IDP
    TASKS --> APP
    TASKS --> AUD
    TASKS --> REC["Target confirmations / reconciliation"]
    REC --> WF
    WF --> RESPONSE["Reviewed secure response"]
    WF --> CASEAUD["DSR audit with minimal metadata"]
```

Components should support:

- **Idempotency:** retrying the same action creates no duplicates or hazardous repeated state flips.
- **Source versions and `effectiveAt`:** never overwrite newer mover/leaver state with stale rectification requests.
- **Per-target status:** know exactly which apps succeeded, failed, or lack support.
- **Scoped authorization:** each adapter acts strictly on the right tenant/account.
- **Outbox/retry:** avoid lost updates when databases and external APIs do not share a transaction.
- **Privacy review:** decide field-level releases, outcomes, and restriction rationales as needed.
- **Retention-safe evidence:** record metadata without storing plaintext tokens or excessive proofing evidence.

### 23.1. Pseudocode for handling a rectification request

```java
void processCorrection(DataSubjectRequest request) {
    if (!request.isVerified() || !request.hasValidAuthority()) {
        throw new SecurityException("Requester not verified");
    }

    SubjectIdentity subject = resolver.resolveScopedSubject(request);
    CorrectionDecision decision = privacyPolicy.reviewCorrection(
            request, subject);

    if (!decision.isApproved()) {
        recordRestrictedDecision(request.id(), decision.reasonCode());
        return;
    }

    AuthoritativeSource source =
            sourceRegistry.forAttribute(request.attributeName());

    source.applyVerifiedCorrection(
            subject.id(),
            request.proposedValue(),
            request.requestId());

    outbox.enqueueAttributeChange(
            subject.id(),
            request.attributeName(),
            source.currentVersion(subject.id()));

    auditMinimalDecision(request.id(), subject.id(), decision.id());
}
```

The snippet above is **pseudocode**, not standalone runnable Java. Production implementations require anti-spoofing, source-specific proof checks, concurrency handling, transactional outbox, per-attribute policies, retries, reconciliation, and export access controls.

### 23.2. Never equate "sent" with "completed"

Suppose IAM calls SCIM PATCH and receives HTTP 200. You still must verify:

- Is this the right target user and tenant?
- Did the change reflect on the target resource?
- Are there un-updated local accounts or direct roles?
- Do sessions and caches still hold old values affecting privileges?
- Do copies in analytics, exports, or vendors follow separate workflows?

Evidence must capture **confirmed / pending / failed / exempted-with-basis** at the per-target level, rather than one `completed=true` flag for the entire request.

## 24. End-to-end scenario: An requests data after role changes and departure

Suppose An has `personId=p-1207`, starts in Engineering, moves to Finance, and then departs. Post-departure, An requests **access to identity details and rectification of an erroneous organizational attribute**.

| Stage | Data and state | What DSR must do |
|---|---|---|
| **Joiner** | HRIS creates `personId`; IdP issues `iss`/`sub`; SaaS holds `scimId` | Query An's linked accounts without unnecessarily exposing proofing evidence |
| **Mover** | `orgUnitId` changes to Finance; Engineering role revoked | Separate current state from history; verify disputed value in HRIS |
| **Leaver** | IdP disabled; tokens/sessions, SaaS, VPN handled | Intake DSR via off-SSO channel; never reactivate account |
| **Access request** | An wants a copy of related data | Verify requester; gather scoped data; strip secrets and review third-party info |
| **Correction request** | A historical event recorded the wrong department code | Fix source/evidence per valid decision; never silently mutate immutable events |
| **Retention review** | Audit keeps retention duty; SaaS no longer needs profile | Restrict audit records per policy; execute deletion/restriction on erasable targets |
| **Closure** | One app confirms deletion, another is pending | Record per-target outcomes, track exceptions, respond within accurate scope |

### 24.1. Why not use email to find every record?

Suppose An's old email was reassigned after departure. If the DSR workflow searches solely by email, it may pull the new holder's data. `personId`, `issuer` + `subject`, account mappings, and effective timestamps are the foundation for accurate retrieval.

### 24.2. Why not reopen the account to download data?

Reopening SSO can restore permissions or revive old sessions, violating Leaver controls. A **secure export** tied to a verified case protects data rights without increasing residual access.

## 25. Testing data subject workflows in IAM

| Scenario | Expected outcome |
|---|---|
| Requester knows only a former employee's email | No data exported before full verification |
| Data subject is Leaver and IdP-disabled | Safe verification flow outside SSO exists |
| Representative submits request lacking valid proof | No data supplied; appropriate authority evidence requested |
| An email address was reused | Accounts of two distinct people are not merged |
| Subject has two admin accounts and one regular account | Verified mapping misses nothing and leaks nothing wrongly |
| Audit record holds subject and approver | Third-party rights reviewed and redacted |
| Request to rectify `orgUnitId` | Must be confirmed by authoritative source |
| Mover and correction events arrive out of order | Stale event never overwrites newer state |
| Erasure request arrives while deprovisioning still failing | Do not wipe mapping and lose revocation visibility |
| SaaS supports only `active=false` | Never claim all SaaS data was erased |
| SCIM PATCH times out after target already updated | Retry/idempotency and reconciliation prevent erroneous actions |
| DSR export contains a string starting with `=` | On CSV export, CSV formula injection mitigated |
| Token or private key sits inside planned export | Blocked or replaced with appropriate metadata |
| Service account has `ownerPersonId` matching subject | Workload secrets or others' data not exported |
| Active legal hold | Only scoped records retained; permissions never reopened |
| Pre-Leaver snapshot restored | Reapply revocations/deletions; accounts never resurrected |
| Vendor delays processing confirmation | Tracked per target; exceptions escalated per procedure |
| Case closed and export expired | Export deleted/locked per retention schedule, minimal audit kept |
| Operator opens unassigned case | RBAC/ABAC denies and logs unauthorized access attempt |
| Data subject requests right unavailable under applicable law | Assessed and scope explained per procedure; never guessed |

### 25.1. Operational metrics to monitor

- **Request classification accuracy:** rate of requests accurately scoped by right, jurisdiction, and handlers.
- **Verification failure/mismatch:** cases where requester verification or identity matching lacked confidence.
- **Discovery coverage:** percentage of in-scope systems searched or assessed.
- **Per-target completion:** rate of targets confirming rectification/erasure/restriction.
- **Correction propagation latency:** time from source fix to required target updates.
- **Overdue cases:** requests exceeding policy/statutory timelines.
- **Unauthorized export attempts:** attempts to pull exports or data outside assigned cases.
- **Residual access after Leaver:** accounts/tokens/rights still active past revocation time.
- **Retention exceptions:** dossiers/exports kept past deadlines, with or without valid basis.

Never make "fast case closure count" the sole KPI. Closing quickly while sending to the wrong person, deleting incompletely, or missing accounts is a major privacy and security failure.

## 26. Common misconceptions

**"The data subject is the account in the IdP."** The data subject is the individual; one person can have multiple identities/accounts. Deleting an account does not erase the person from logs and audits.

**"Only data the user directly typed relates to them."** Organization-generated records such as entitlements, login events, or policy evaluations can also constitute personal data relating to them, depending on context and law.

**"Whoever holds the email owns all historical data."** Emails change and get recycled. Verify identity and mapping timeframes.

**"Disabled Leavers cannot submit requests."** Provide an appropriate intake path outside the IdP once accounts are disabled.

**"An access request means dumping the entire database, logs, and secrets."** Assess scope, rights, and exceptions, protecting others' data, security secrets, and systems.

**"Profile correction requests let users edit roles and `isAdmin`."** Attributes governing authorization must be confirmed by authoritative sources.

**"Deleting a SCIM User or setting `active=false` deletes all data."** Each target has independent account, profile, session, log, and backup lifecycles.

**"Good privacy means wiping all mappings right after Leaver."** Deleting too early prevents finding and revoking remaining accounts.

**"Audit is exempt from all data rights."** Evidence may require retention on specific grounds, yet still demands scope, purpose, retention limits, and proper rights handling.

**"Service accounts have nothing to do with data subjects."** Workloads are not humans, yet owner/approver metadata and processed data can relate to real individuals.

**"Having a purpose ID on a request proves purpose enforcement."** Purpose must be authenticated alongside client, workflow, resource, and backend rules.

**"Sending a request to a SaaS means the task is done."** Require actual outcomes, error handling, reconciliation, and per-target confirmation.

## 27. Identity data subject workflow design checklist

| Question | Expected evidence |
|---|---|
| Is subject defined as an individual with proper scope? | Identity model distinguishing person, IdP principal, and app account |
| Are intake paths available pre-Joiner and post-Leaver? | Off-active-account DSR intake when needed |
| Is requester verification proportionate? | Verification workflow, outcomes, and limited logs |
| Are valid representatives handled? | Authorization and delegation scope checks |
| Are mappings scoped across IdP/SCIM/SaaS tenants? | `iss`/`sub`, `applicationId`, `tenantId`, effective history |
| Are reused emails and rehires handled? | Identity resolution policy, matching exceptions |
| Are rights classified by law and context? | Case decisions, jurisdiction, legal/privacy review |
| Is there an inventory of sources, targets, and copies? | Data inventory and target owners |
| Is third-party information protected? | Field-level redaction and review |
| Are credentials and raw proofing evidence segregated? | Vaults, restricted proofing stores, export policies |
| Are fixes applied at authoritative sources? | HRIS/IdP/app owner approvals and versions |
| Are late-arriving source events prevented from overwriting? | `effectiveAt`, source versions, idempotency |
| Are deactivation and erasure distinguished? | Target-specific actions and confirmations |
| Are legal holds and retention checked? | Scope, rationale, owner, review/expiry |
| Is Leaver residual access prevented? | IdP/session/SCIM/local-account reconciliation |
| Are case handlers access-controlled? | RBAC/ABAC + purpose/case-based authorization |
| Are safe exports tested? | Secret exclusion, third-party review, secure channel |
| Are SaaS and third parties verified? | DPAs/contracts, deletion capabilities, and confirmations |
| Are replicas, backups, and restores managed? | Retention plan, revocation ledger, and restore checks |
| Is auditing sufficient without over-retaining? | Decision ID, policy version, target outcomes, retention |
| Are incomplete requests tracked? | Per-target status, exception owners, alerts |
| Are workflows reviewed when policies or apps change? | Versioning, approvals, test cases, and owners |

## 28. Takeaways

**A data subject is the person to whom identity data relates**, not merely a `User` in an IdP or a SCIM account. IAM plays a central role because it links source records, logins, applications, access groups, events, and audit evidence to the right subject across many stages.

In **Joiner**, the organization must be transparent about purposes, minimize data, and support requests even before accounts are issued. In **Mover**, inaccurate or stale data must be fixed at the source and propagated to RBAC/ABAC without preserving old access. In **Leaver**, accounts and credentials must be revoked, while the subject may still hold data rights handled through an appropriate verification channel; retained records must have dedicated purposes and durations.

A trustworthy DSR workflow must solve **right person, right data, right rights, right targets, and true actual state** simultaneously. It must protect secrets and third-party data, govern reuse, capture sufficient evidence, and never introduce residual access while fulfilling requests.

### References

- [GDPR, Article 4 — Definitions](https://gdpr-info.eu/art-4-gdpr/) and [Article 12 — Transparent information and communication](https://gdpr-info.eu/art-12-gdpr/): examples of how a legal framework defines subjects and response duties.
- [GDPR, Article 15 — Right of access](https://gdpr-info.eu/art-15-gdpr/), [Article 16 — Rectification](https://gdpr-info.eu/art-16-gdpr/), [Article 17 — Erasure](https://gdpr-info.eu/art-17-gdpr/), [Article 18 — Restriction](https://gdpr-info.eu/art-18-gdpr/), [Article 20 — Portability](https://gdpr-info.eu/art-20-gdpr/), [Article 21 — Objection](https://gdpr-info.eu/art-21-gdpr/), and [Article 22 — Automated decision-making](https://gdpr-info.eu/art-22-gdpr/): reference for categories of rights; applicability and exceptions must be checked under actual law.
- [IETF RFC 7643 — SCIM Core Schema](https://www.rfc-editor.org/rfc/rfc7643) and [RFC 7644 — SCIM Protocol](https://www.rfc-editor.org/rfc/rfc7644): User/Group attributes and provisioning operations.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, `iss`/`sub`, claims, and pairwise subjects.
- [NIST Digital Identity Guidelines](https://pages.nist.gov/800-63-4/): principles for proofing, authentication, and federation.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) and [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): access control and logging controls.
