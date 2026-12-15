# Sensitive identity data: Identifying and protecting sensitive identity data in IAM

> **Chapter:** Privacy and identity  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Context:** Identity lifecycle management under the **Joiner–Mover–Leaver (JML)** model, spanning identity proofing, account creation, access provisioning, role changes, deactivation, and access revocation. This lesson connects with **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing residual access.

## 1. What is sensitive identity data?

**Sensitive identity data** is identity-related information whose unauthorized access, use, sharing, alteration, or loss of control could cause significant harm to individuals, the organization, or systems. In IAM, this encompasses not only sensitive personal information, but also **authentication credentials, technical secrets, account recovery data, identity proofing records, and access-right relationships**.

Examples include government ID numbers, portraits used for proofing, biometric data, session tokens, private keys, recovery codes, login history, privileged administrative roles, and information indicating that someone belongs to a security incident response team.

Sensitivity **depends on purpose and context**. A work email is typically not classified as special-category personal data under many taxonomies, yet it can become highly sensitive when paired with patient names, healthcare system access logs, or the location of personnel performing protective duties. Even a random subject identifier can identify an individual if the system maintains a mapping table.

Three questions must be distinguished:

1. **Is this personal data?** Can it directly or indirectly identify a human being?
2. **What is the privacy sensitivity and impact level?** If leaked, corrupted, or misused, what harm could affected parties suffer?
3. **Is this a security secret?** If exposed, could the information directly enable impersonation, login, account recovery, or control bypass?

These three questions can yield different answers. A password is an **authentication secret** requiring specialized technical controls; an identity document is personal data carrying impersonation risk; an access list is system metadata that can reveal attack surfaces. Do not lump everything under one generic label and apply the same handling.

### 1.1. Sensitive data does not mean only "PII"

| Data category | Examples | Prominent risks |
|---|---|---|
| **Direct identifiers** | Document numbers, national IDs, portraits, contact addresses | Impersonation, fraud, privacy intrusion |
| **Contextually sensitive personal attributes** | Health data, biometrics, information tied to private life | Discrimination, personal harm, loss of privacy |
| **Identity proofing data** | Document images, liveness videos, match results, assurance levels | Impersonation and exposure of hard-to-replace evidence |
| **Authentication secrets** | Passwords, TOTP seeds, recovery codes, private keys | Account takeover or unauthorized session creation |
| **Tokens and sessions** | Access tokens, refresh tokens, session cookies | Access on behalf of the user while the token remains valid |
| **IAM metadata** | Privileged groups, admin permissions, app mappings, revocation history | Exposure of privilege structure, aiding privilege escalation |
| **Activity data** | IP, device, login location, timestamps, app usage history | Habit tracking, re-identification, behavioral inference |
| **Non-human data** | API keys, machine keys, service account credentials, certificate private keys | System intrusion, lateral movement, service data exposure |

**Legal classification** varies by jurisdiction and applicable regulation. Internal classification frameworks must incorporate corresponding legal obligations; never assume every email or every log falls under the same statutory category of "sensitive personal data."

## 2. Why does IAM data carry high impact when exposed?

IAM connects HR sources, IdPs, SaaS applications, internal servers, administrative tools, authorization systems, and audit stores. Consequently, compromising a single store or connector can expose **relationships among people, accounts, and privileges** across many systems.

Consequences to analyze:

- **Confidentiality:** disclosure of personal data, proofing evidence, privileged group structures, credentials, or activity history.
- **Integrity:** tampering with `orgUnitId`, `managerId`, `employmentStatus`, or `role` to grant invalid access; altering account mappings to revoke the wrong person.
- **Availability:** deleting or encrypting identity records, disrupting login and Joiner–Mover–Leaver workflows.
- **Authentication risk:** stealing tokens, secrets, or recovery mechanisms for account takeover.
- **Authorization risk:** using tampered or stale attributes to bypass RBAC/ABAC.
- **Privacy risk:** linking data across applications to infer identity, location, activities, or personal traits not consented to for that purpose.
- **Residual access risk:** due to faulty or missed JML data, a departed person's account remains usable.

Not every data loss incident is an unauthorized read. A mover event assigned the wrong department can trigger **erroneous authorization decisions**, even if zero records were exfiltrated.

## 3. Classifying identity data by risk level

An internal policy can stratify levels by **impact**. Below is an example for designing controls, not a mandatory legal taxonomy:

| Illustrative level | Example data | Typical controls needed |
|---|---|---|
| **Internal** | Internal directory display name, company-wide public unit code | Standard RBAC, recipient restrictions, retention |
| **Restricted** | Work email, employee number, group membership history, IP address | Least privilege, access logging, secure transport, copy limits |
| **Sensitive** | Proofing evidence, private-life details, harm-prone attributes, detailed activity history | Strict access control, encryption, environment isolation, purpose approval, access audit |
| **Highly restricted secret** | Refresh tokens, private keys, recovery codes, TOTP seeds, workload secrets | Secret manager/HSM where appropriate, never logged, minimal access, rotation/revocation, monitoring |

**Principle:** assign protection levels based on **value and usage**, not solely column names. A `userId` may be a low-disclosure random code, yet paired with `group=global-admin` and active login metadata, the record reveals a high-privilege target.

### 3.1. Risks from combining multiple fields

A set of seemingly "low-sensitivity" fields can heighten re-identification capability:

```text
orgUnitId = security-response
workLocation = site-3
shift = overnight
eventTimestamp = 2026-11-23T01:14:00Z
```

Combined with shift rosters or network logs, these attributes can pinpoint the specific on-duty individual. Sensitivity assessments must therefore examine the **dataset, authorized recipients, and cross-linking potential**, not merely individual fields in isolation.

### 3.2. Lifecycle-stage risks

| Stage | Points where sensitive data commonly arises | What can go wrong |
|---|---|---|
| **Joiner** | Collecting documents, proofing, MFA enrollment, account creation | Copying document images across many systems; leaking recovery codes |
| **Mover** | Changing department, manager, role, privileged groups | Keeping stale permissions; exposing sensitive units or transfer details |
| **Leaver** | Confirming departure, disabling accounts, transferring ownership | Logging detailed termination reasons; leaving behind tokens/sessions and app permissions |
| **Review/Audit** | Exporting account lists, entitlements, and access timestamps | Report spreadsheets containing overly broad personal data, improperly shared |
| **Service lifecycle** | Creating bots, issuing keys, transferring owners, retiring workloads | API keys left in repos/logs; failing to revoke when unused |

## 4. Sensitive data processing chain: knowing where copies live

Data may traverse multiple components before an access decision executes:

```mermaid
flowchart LR
    H["HRIS / Proofing<br/>sensitive source"] --> M["IAM lifecycle<br/>minimal attributes"]
    H --> V["Proofing evidence store<br/>restricted access"]
    M --> P["IdP<br/>identifiers, MFA, status"]
    M --> E["Policy engine<br/>role, status, attributes"]
    M --> S["SCIM connector<br/>account, active, groups"]
    P --> T["SSO token / assertion<br/>scoped claims"]
    T --> A["Target application"]
    S --> A
    E --> A
    M --> L["Audit / event store<br/>minimal metadata"]
    V -. "Only necessary verification result" .-> M
```

Build a **data inventory** per field and data flow: who creates it, which source is authoritative, which protocol carries it, which apps receive it, how long it is stored, which copies sit in logs/caches/queues, and who has access.

A data-flow inventory table:

| Attribute | Source | Valid recipients | Purpose | Rules |
|---|---|---|---|---|
| `personId` | IAM | Provisioning and reconciliation | Link the right accounts | Never reuse; tenant-scoped |
| `proofingStatus` | Proofing service | IAM/IdP with need | Confirm proofing requirement met | Do not send raw document images |
| `orgUnitId` | HRIS | Policy engine | Compute unit-based permissions | Update on mover |
| `groupIds` | IAM/IdP | Apps requiring groups | Grant access | Avoid exposing out-of-scope groups |
| `sessionId` | IdP/application | Session management component | Session control | Exclude from routine logs |
| `terminationReasonDetail` | Authoritative HRIS | Restricted business handlers | HR record | Exclude from SCIM/IAM logs unless required |
| `servicePrivateKey` | Secret manager / HSM | Authorized workload | Machine authentication | Exclude from identity profiles or tickets |

## 5. Privacy by design: processing only the right data and purpose

### 5.1. Data minimization and purpose limitation

Each component should receive only fields **truly necessary for its task**. For example, a work management app may need an account ID, display name, and active state; it does not need identity document copies or complete employment histories.

Distinguish:

- **Collection:** does the organization have a valid reason and basis to collect the data upfront?
- **Use:** which specific business function needs that field?
- **Sharing:** does the receiving system need the raw value or merely a conclusion?
- **Retention:** after which event is the data no longer needed or due to move to restricted archival?
- **Deletion:** does deletion in operational systems cover caches, logs, replicas, backups, and recipients per policy?

Simply renaming fields in an API is insufficient. Suppose an app must not receive date of birth; it could instead receive `ageRequirementMet=true` issued by a trusted service. Even so, that flag may still constitute personal data if linked to an individual; verify trustworthiness, validity period, and usage rights.

### 5.2. Lower-disclosure representations

| Need | Raw data that may be over-requested | Lower-disclosure option when business permits |
|---|---|---|
| Know user is verified | Passport scan, liveness images | `identityVerified`, assurance level, source, and timestamp |
| Grant report access | Employee number, job title, manager, contract | `report-reader` group or approved role |
| Route approvals | Entire org chart | Specific `approverId` needed for one workflow |
| Age check | Full date of birth | Age eligibility assertion from trusted source |
| Identify emergency-team member | Personal assignment details | Eligibility flag or scoped coordination group |
| SSO linking | Email or cross-system national ID | Opaque subject / pairwise subject where supported |

Do not use "anonymous" to describe pseudonymized IDs if they can still be reverse-mapped through the IdP or IAM system.

## 6. Protecting identity proofing data during Joiner

During the **Joiner** stage, an organization may verify a user's identity before creating accounts and granting access. Proofing data sometimes includes documents, portraits, video, or anti-spoofing signals. This is the point where strong protections must be designed in from the start.

### 6.1. Separating evidence sources from verification conclusions

Conceptual workflow:

1. The proofing service collects the exact evidence type required for the assurance level.
2. Raw data is processed solely within authorized environments and timeframes under dedicated access controls.
3. The result returned to IAM is status, assurance level, attesting source, timestamp, and an appropriate reference ID.
4. IAM grants or denies account creation per policy; the IdP does not necessarily need copies of source documents.
5. The system retains audit evidence of the proofing process as needed, restricting who can trace back.

Example condensed outcome:

```json
{
  "personId": "p-61e4",
  "proofing": {
    "status": "verified",
    "assuranceProfile": "policy-level-2",
    "verifiedAt": "2026-11-23T02:00:00Z",
    "providerReference": "proof-8031"
  }
}
```

`assuranceProfile` in the example is an internal code and does not by default represent a specific NIST standard level. A verification conclusion must have a trusted source and a policy defining an assurance level commensurate with risk.

### 6.2. Handling document scans and images

Controls typically needed:

- Secure upload and transport channels; never place documents in URLs or query strings.
- Segregated storage, explicit retention periods, encryption keys, and task-based access control.
- Avoid displaying full document numbers or images to support staff who only need processing status.
- Mask or omit identifying data from logs/tracing, error messages, and analytics tools.
- Control operator capabilities for bulk export, search, download, and sharing.
- Deletion workflows, backup handling, and confirmation with proofing providers.

**Do not retain scans** merely to assist password resets when safer, lower-risk ways to prove account control already exist.

### 6.3. Biometrics as a special case

Biometric data involves physical or behavioral traits that can be difficult to change if compromised. Distinguish:

- **Biometric sample:** image, audio, or signal captured during verification.
- **Biometric template:** feature representation used for matching, which still carries privacy risk.
- **Proofing result:** conclusion of the check, sometimes sufficient for IAM workflows.

In methods such as **passkey/WebAuthn**, the application typically verifies cryptographic signatures using a public key; if the device uses fingerprint or face recognition to unlock a local authenticator, the application does not by default receive raw biometric data. Do not require uploading fingerprint images just to deploy passkeys.

## 7. Passwords, MFA, and recovery data: secrets must stay separate from identity profiles

Profile attributes may be selectively replicated; **authentication secrets** require a dedicated management regime.

| Type | Proper direction | Avoid |
|---|---|---|
| User password | Salted hash with a dedicated password hashing function, e.g., Argon2id with appropriate parameters | Plaintext storage, reversible symmetric encryption, fast simple hashes |
| TOTP seed | Encrypted secret store, narrow read access, reset and lifecycle management | Storing in user profile / CSV exports or logs |
| Recovery codes | Generated with sufficient entropy, single-use/limited-use; store secure verifiers if checking is all that is needed | Re-displaying all codes to support agents |
| Access token / refresh token | Protect as bearer credentials; control audience, lifetime, scope, and revocation | Writing to logs, local debug output, URLs, tickets |
| Session cookie | `Secure`, `HttpOnly`, and appropriate `SameSite` settings; session management | Sharing across applications lacking a trust boundary |
| Private key / API key | Secret manager, HSM, or appropriate key management mechanism | Hardcoding in source code, docs, or logged environment variables |

Never treat a personal phone number or personal email as the sole strong proof for re-granting administrative privileges; recovery flows are vulnerable to social engineering, SIM swap, or mailbox compromise. Recovery design must reflect the threat model and account assurance level.

### 7.1. Why hashing an email differs from hashing a password

Hashing an email with SHA-256 **does not automatically create anonymity**: email addresses have a guessable search space and can be probed via dictionary attacks. Conversely, storing passwords requires a dedicated password-hashing scheme, unique per-user salts, brute-force rate limiting, and appropriate authentication policies. The two problems differ in purpose and guessability.

### 7.2. Do not log recovery data during support handling

A support ticket can record:

```json
{
  "requestId": "support-1844",
  "subjectId": "p-61e4",
  "action": "authenticator-reset-request",
  "verificationWorkflowId": "recovery-flow-23",
  "outcome": "approved"
}
```

Tickets do not need to store OTP codes, old passwords, hardware key secrets, or full security question answers. When fraud inspection is needed, use a reference ID pointing to evidence in a specialized, access-controlled store.

## 8. IdP, SSO, OIDC, and SAML: claims are also sensitive data

The IdP may know many attributes to manage authentication, yet **relying parties are not automatically entitled to receive every directory attribute**.

### 8.1. Minimal claim release

In **OIDC**, `iss` and `sub` identify the subject within the issuer's scope; `aud` identifies the intended token recipient alongside other mandatory protocol claims. Additional claims such as `email`, `name`, `phone_number`, and `address` must be evaluated against the application's actual need.

Example with different clients:

| Client | Need | Potentially appropriate claims |
|---|---|---|
| Internal portal | Login and UI rendering | Standard ID token, display name if needed |
| Reporting system | Authorization by approved groups | Subject + entitlements or PDP integration, no address needed |
| Notification app | Send notifications via work email | Work email if genuinely required |
| Document intake app | Specialized verification business process | Purpose-scoped evidence set, stored in a dedicated zone |

OIDC supports **pairwise subject identifiers** per sector identifier when implemented by the provider, reducing cross-linking across relying parties in different sectors. Pairwise subjects do not remove IAM's need to hold an internal mapping for lifecycle operations; that mapping must likewise be protected.

### 8.2. Tokens are data-carrying authorization artifacts

A **JWT** has a base64url payload that is readable unless separately encrypted; a JWT signature protects integrity, **it does not make the payload confidential**. Therefore, never place document numbers, health info, TOTP seeds, or sensitive internal data in a JWT merely because the token is signed.

Fundamental rules:

- Exact **audience** and scope; a token meant for app A must not be accepted at app B.
- Reasonable lifetime and risk-aligned revocation/session management.
- Sufficient claims for decisions; avoid stuffing full group memberships unnecessarily.
- Never write tokens into URLs, access logs, telemetry, or analytics tools.
- If transmitting data that must remain confidential is unavoidable, evaluate appropriate cryptographic protections (including encryption where needed), limit recipients, and restrict lifetime.

In **SAML**, assertions can carry attribute statements and identifying data; digital signatures protect integrity and source authenticity, whereas content confidentiality requires separate evaluation. Do not equate a "signed assertion" with "all attributes are hidden."

### 8.3. SSO does not automatically revoke every session

When a Leaver is disabled in the IdP, an application with an active local session may continue granting access until that session expires or is revoked. Stopping new token issuance **does not guarantee** that already-issued access tokens become invalid immediately. Data on sessions, token families, and app mappings may need controlled retention to perform revocation.

## 9. SCIM: provisioning accounts without scattering sensitive profiles

**SCIM 2.0** supports creating, updating, and deactivating Users and Groups. SCIM payloads can carry user attributes without mirroring the HRIS profile.

Minimal account creation example:

```http
POST /scim/v2/Users HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <redacted>

{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "externalId": "p-61e4",
  "userName": "user-p61e4",
  "active": true
}
```

In SCIM, `userName` is a required User attribute; `id` is issued by the provider; `externalId` is a linking attribute that the provisioning client may supply. Alias-style usernames work only if supported by the application; some services require work email, which should be documented in the data contract.

Do not send document numbers, birth dates, proofing photos, or termination reasons in ad-hoc SCIM extensions unless the application has a valid purpose. The SCIM connector must store account mappings to handle **Mover/Leaver**, under separate access control and tenant scoping.

### 9.1. Mover: update privileges, limit data

When `orgUnitId` changes:

1. IAM verifies the event from the authoritative source and effective date.
2. The policy engine recomputes groups and entitlements.
3. SCIM syncs only the target fields and group memberships needed.
4. Verify the app removed old privileges; handle permissions granted manually outside IAM.
5. Audit records the event ID and outcome without copying the entire changed profile.

### 9.2. Leaver: status is enough to deprovision

```http
PATCH /scim/v2/Users/app-user-917 HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <redacted>

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "replace", "path": "active", "value": false}
  ]
}
```

This command does not need to include detailed departure reasons. Afterward, verify that the application actually deactivated the account and check for lingering sessions or alternate access paths. A successful API response does not prove all credentials were revoked.

## 10. RBAC/ABAC: sensitive data influencing access decisions

**RBAC** uses roles as authorization inputs. **ABAC** uses attributes of subject, resource, action, and environment. Sensitive data can appear in both **attributes evaluated for access** and **information inferred through the decision outcome**.

Example:

```text
permit(subject, action, resource, environment) if:
    subject.lifecycleState == "active"
    AND subject.entitlements contains "case-reviewer"
    AND resource.assignedOrgUnitId == subject.orgUnitId
    AND environment.deviceCompliant == true
```

A case-review app only needs to know whether the subject has the proper role, belongs to the matching unit, and uses a compliant device; it does not need to know the employee's medical file or date of birth.

### 10.1. Pitfalls to avoid

- **Exposing sensitive roles:** every app learning who belongs to `global-admin`, `fraud-investigation`, or `incident-response` even when unrelated to its purpose.
- **Attribute poisoning:** clients self-asserting `isAdmin=true` or sending unauthenticated `orgUnitId`, causing the PDP to trust unsourced data.
- **Stale attributes:** a mover changed units yet a cache retains the old department, causing erroneous authorization decisions.
- **Over-broad policies:** overly broad groups letting many members view unnecessary data.
- **Side-channels:** APIs returning different errors for sensitive resources, revealing "this person belongs to a special group" even when the payload omits the attribute.

### 10.2. Protecting attribute sources

Every field used for authorization decisions needs:

- An authoritative source and integrity verification mechanism.
- Validity window, freshness, or TTL aligned with risk level.
- A list of consuming systems and read permissions.
- Change workflow, controlled rollback, and reconciliation.
- Decision auditing sufficient to explain *why access was granted or denied*, avoiding unnecessary logging of sensitive values.

Example for work eligibility status:

```text
subject.trainingValid = true
subject.trainingAssertionSource = "training-service"
subject.trainingValidUntil = 2027-02-01
```

For an authorization decision, the `trainingValid` conclusion can suffice; the application does not need full exam questionnaires, per-item scores, or detailed evaluation notes.

## 11. Service accounts and workload identities also carry sensitive data

Risk is not limited to human identities. A **service identity** can hold vast API privileges and contain credentials used automatically.

Information requiring governance:

| Group | Examples | Protection |
|---|---|---|
| Workload identity | `serviceIdentityId`, environment, workload type | Managed registry, duplicate-free, assigned owner |
| Ownership | `ownerTeamId`, approver, review schedule | Appropriate read permissions, transfer when owner departs |
| Policy and scope | Accessible resources, read/write rights, expiration | Least privilege, reviews, and SoD |
| Access secrets | Private keys, API tokens, client secrets | Secret manager; exclude from profiles and logs |
| Operational evidence | Last used timestamp, rotation lifecycle, policy changes | Scoped audit, detect inactivity or anomalies |

Prefer **workload identity federation**, managed identities, or short-lived credentials whenever the platform supports them. If using long-lived secrets, assign an owner, expiration, rotation, secure storage, and revocation workflow.

An **owner's departure** is an event requiring ownership and secret review; do not automatically delete a production workload merely because its creator resigned. However, personal credentials embedded in a service must be replaced and revoked.

### 11.1. Secret-free record example

```json
{
  "serviceIdentityId": "svc-billing-reports-prod",
  "ownerTeamId": "platform-ops",
  "purposeCode": "scheduled-reconciliation",
  "environment": "production",
  "credentialProvider": "managed-workload-identity",
  "allowedResources": ["report-store"],
  "reviewDueAt": "2027-01-31T00:00:00Z"
}
```

The registry contains no private keys, client secrets, or tokens; such material must flow through the corresponding secrets management system.

## 12. Technical controls for storage, transit, and access

### 12.1. Data at rest

- Encrypt sensitive data at rest commensurate with risk, with key lifecycle management and decryption-access revocation.
- Segregate proofing stores and credential stores from standard user directories.
- Enforce table-, field-, or resource-level permissions as needed; mask UI displays by role.
- Monitor access and bulk exports; leave no backups, snapshots, or test exports uncontrolled.
- Avoid putting real sensitive data into development, staging, or test environments; use synthetic or suitably processed data.

**Encryption at rest** protects if a backup or storage medium is exposed; it does not by itself stop a service holding decryption rights from issuing unauthorized queries. Combine it with IAM, auditing, key management, and monitoring.

### 12.2. Data in transit

- Use TLS and appropriate endpoint authentication configurations across HRIS → IAM → IdP/SCIM flows.
- Never pass tokens in URLs or analytics systems.
- Restrict contents of message queues, webhooks, and dead-letter payloads; do not push full profiles onto an event bus merely for convenience.
- Protect backup transfers, partner integrations, and operational tools ingesting data.

### 12.3. Least privilege and separation of duties

Privileges to read proofing data, manage MFA, assign roles, and view audit logs are distinct capabilities. Based on risk, separate them:

- Helpdesk staff can **initiate** a recovery workflow without viewing recovery secrets.
- IAM operators can manage account mappings without viewing document images.
- Privileged-access approvers cannot unilaterally self-approve when SoD policy forbids it.
- Audit operators have scoped log-query rights without rights to alter or delete evidence.
- Applications can fetch only needed attributes, even when the identity directory holds many more fields.

### 12.4. Controlling data egress points

An explicit schema **allowlist** is safer than "serialize the entire object then strip a few sensitive fields." When a data model gains new columns, an allowlist prevents those fields from automatically leaking out.

```python
ALLOWED_SCIM_FIELDS = {"schemas", "externalId", "userName", "active"}

def to_scim_payload(source):
    candidate = {
        "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
        "externalId": source.person_id,
        "userName": source.app_username,
        "active": source.lifecycle_state == "active",
    }
    unexpected = set(candidate) - ALLOWED_SCIM_FIELDS
    if unexpected:
        raise ValueError("Unexpected SCIM fields")
    return candidate
```

This example is pseudocode illustrating field control; production implementations still require schema validation, connector authentication, idempotency, retries, logging, and rate limiting. If an application requires an additional field, update the data contract and sharing authorization before adding it.

## 13. Logs, audit trails, and secret copies

An IAM system needs strong auditing to answer who granted access, why, when, and execution outcomes at each target. However, logs should not become a full replica of the HRIS or secret vault.

Example of a selective audit event:

```json
{
  "eventId": "evt-9012",
  "correlationId": "jml-flow-415",
  "occurredAt": "2026-11-23T05:20:00Z",
  "actorId": "iam-lifecycle-service",
  "subjectId": "p-61e4",
  "action": "account.deactivated",
  "targetApplicationId": "docs-app",
  "sourceEventId": "hr-event-771",
  "policyVersion": "jml-policy-4",
  "outcome": "confirmed"
}
```

This log suffices to look up and correlate operational steps given a protected mapping system. It does not need personal email, documents, detailed departure reasons, bearer tokens, or full payloads.

### 13.1. Commonly overlooked locations

| Location | Data likely to appear accidentally | Risk mitigation |
|---|---|---|
| HTTP access logs | Authorization headers, token-bearing query params | Prohibit logging secrets, configure gateway redaction |
| Application traces | SCIM request/response bodies, user details | Observability field allowlist, disable body logging by default |
| Dead-letter queues | HRIS events carrying full profiles | Restrict payloads, TTL, ACLs, reference IDs |
| Error reporting | Exception messages containing headers or tokens | Sanitize errors, restrict recipients |
| Analytics / BI | Employee rosters and individual activity | Clear purpose, aggregation, and access control |
| Support tickets | Document screenshots, OTPs | Secure evidence submission workflow without secrets |
| Backups / exports | Directory or proofing copies | Encryption, ACLs, retention, and controlled restores |

Security logs can still constitute **personal data** even when containing only opaque subject IDs. If reverse lookups exist or timestamps, behaviors, and IPs can be combined, enforce access controls and appropriate retention periods.

### 13.2. Sufficient evidence without over-disclosure

An access revocation event should link:

```text
sourceEventId
  -> identityId
  -> policyDecisionId
  -> targetAccountId
  -> deprovisionCommandId
  -> targetConfirmationId
  -> reconciliationResult
```

Merely logging "request sent successfully" does not prove the application disabled access. Conversely, saving full requests/responses containing tokens and PII is unnecessary in most cases. Audit design must achieve **explainability** and **minimal disclosure** simultaneously.

## 14. Retention, deletion, and privacy after Leaver

When an employee leaves the organization, operational account needs change, yet that does not mean all data must be erased immediately. Evidence may still be required for auditing, disputes, retention rules, or authorized investigations.

Examine each category individually:

| Data | Post-Leaver handling to evaluate |
|---|---|
| Accounts and entitlements | Deactivate, revoke, reconcile across applications |
| Sessions/tokens/credentials | Revoke or expire according to actual mechanisms |
| Proofing evidence | Delete/restrict once purpose and retention obligations expire |
| Core identity record | Keep minimally to prevent duplicates/reuse and reconcile during required window |
| Account mappings | Keep long enough to execute deprovisioning and verify no access remains |
| Audit logs | Retain per security purpose, timeframe, and appropriate access controls |
| Exports, caches, backups | Appropriate copy-handling and restore policies so stale data does not return |

Upon receiving an access, rectification, or erasure request from a data subject, the organization must appropriately verify the requester and check legal obligations, retention policies, contracts, and permitted exceptions. Specific rights and procedures **depend on jurisdiction and context**; no single immediate-deletion rule applies across all systems.

### 14.1. Deleting data does not mean erasing all evidence

For example, SaaS access may need to be revoked immediately upon Leaver, while retaining an audit event recording the revocation timestamp and confirming systems to prove access is gone. That evidence must be limited in purpose and retention, without holding the entire personal profile.

### 14.2. Preventing restoration of stale data

When restoring a backup, the system can accidentally revive users or secrets previously revoked. A workflow is needed to **replay the latest lifecycle state, revoke invalid credentials, and reconcile against targets** after restoration. Backup/restore design is part of privacy and IAM resilience.

## 15. Threat model for sensitive identity data

Selected scenarios and countermeasures:

| Scenario | Attack vector or failure | Impact | Key controls |
|---|---|---|---|
| Refresh token exposure | Token appears in logs or compromised device | Persistent unauthorized sessions | Never log, protect tokens, rotate/revoke, monitor |
| Document image exposure | Over-broad storage read permissions or uncontrolled exports | Impersonation, privacy harm | Segregated store, ACLs, encryption, auditing, retention |
| HRIS attribute tampering | Compromised connector or admin account | Wrongful access granted to subject | Source authentication, change approval, reconciliation |
| Reusing old email | Identity linking relies solely on email | New hire inherits old rights/accounts | Immutable subject, scoped mapping, rehire policy |
| Privileged group name leakage | Every client receives all groups in tokens | Exposes high-value admin targets | Client-specific claims, group filtering |
| Leaver retains local account | Only SSO disabled; app not checked | Residual access | Multi-target deprovisioning, check sessions/keys, access reviews |
| Workload secret in CI logs | Environment variables printed during debug | Workload compromise | Secret masking, ephemeral identity, rotation |
| Helpdesk self-resets MFA | Relies only on lookup-able facts | Account takeover | Recovery policy, step-up, risk-based approval/SoD |
| Bulk audit extraction | Employee holds overly broad read scope | Individual tracking, metadata leak | Scoped access, monitoring, export controls |

Control design must consider **external attackers**, **compromised internal accounts**, **operator mistakes**, and **integrated services receiving excessive data**.

## 16. Detecting and responding when sensitive data is exposed

An identity data incident requires coordinated security response and data protection. Conceptual response sequence:

1. **Determine scope:** affected data types, subjects, tenants, systems, timeline, and exfiltration path.
2. **Contain ongoing risk:** restrict read access, lock exposed credentials, halt insecure sharing flows.
3. **Revoke or rotate credentials:** tokens, secrets, sessions, certificates, and keys must follow actual revocation capabilities.
4. **Preserve evidence securely:** protect logs, maintain chain of custody, avoid spreading more sensitive data via emails/tickets.
5. **Assess impact:** potential impersonation, account takeover, personal data disclosure, authorization corruption, and residual access.
6. **Handle notification obligations:** per organizational procedures, applicable laws, and contracts; notifying affected individuals, regulators, or partners may be required when thresholds are met.
7. **Remediate root causes:** tighten field release, ACLs, secret management, retention, monitoring, and training.
8. **Post-incident reconciliation:** verify identities, account mappings, access groups, sessions, and JML states match expected state.

Never use a channel containing the very compromised secret to distribute revocation instructions. If biometrics or identity proofing evidence are exposed, never assume "changing the password" resolves the full impact; evaluate fraud-mitigation measures and corresponding privacy obligations.

## 17. Reference design: partitioned IAM profile

Instead of one `User` object carrying every field, you can design logically partitioned structures:

```text
CoreIdentity
  personId
  lifecycleState
  identityType

OrganizationalAttributes
  personId
  orgUnitId
  roleCode
  effectiveAt

IdpAccountMapping
  personId
  issuer
  subject
  tenantId

ApplicationAccountMapping
  personId
  applicationId
  tenantId
  targetAccountId
  active

ProofingReference
  personId
  proofingReferenceId
  proofingStatus
  assuranceProfile
  verifiedAt

Entitlement
  personId
  resourceId
  roleId
  grantSource
  approvedUntil

AuditEvent
  eventId
  subjectId
  action
  policyVersion
  targetId
  outcome
```

**Authentication secrets** do not reside in these profile tables; they belong to the authentication system or dedicated secret vault. **Raw proofing evidence** is likewise partitioned and referenced only via an ID in IAM when sufficient.

### 17.1. Illustrative purpose-based read policy

```yaml
attributePolicy:
  field: proofingStatus
  source: proofing-service
  classification: sensitive
  allowedPurposes:
    - account-activation
    - step-up-eligibility
  allowedConsumers:
    - iam-lifecycle
    - identity-provider
  release:
    mode: derived-claim
    exposeRawEvidence: false
  audit:
    logValue: false
    logDecisionId: true
  retention:
    policyRef: proofing-evidence-policy
```

This YAML illustrates an internal policy, not a standard SCIM/OIDC format. Enforcement must be integrated across APIs, the authorization layer, and data management systems.

### 17.2. Safe mover event

Suppose an employee transfers from Support to Security. The event should carry only changed attributes and references:

```json
{
  "eventId": "hr-evt-503",
  "subjectId": "p-61e4",
  "eventType": "role_changed",
  "effectiveAt": "2026-12-01T00:00:00Z",
  "changes": {
    "orgUnitId": "security",
    "roleCode": "security-analyst"
  },
  "sourceVersion": 19
}
```

The event does not need document photos, bank accounts, medical history, or transfer rationale. IAM recomputes RBAC/ABAC access, revokes expired Support groups, grants approved Security access, and reconciles application state.

If the Security role allows access to sensitive data, step-up authentication, extra approvals, and access reviews may be required. This **creates no reason to sync all sensitive employee attributes into Security applications**.

## 18. Testing sensitive scenarios in the IAM lifecycle

| Test scenario | Expected outcome |
|---|---|
| Unverified Joiner with an employee ID | Not automatically granted privileges requiring proofing; raw evidence not logged |
| Adding `nationalId` column to HRIS schema | IdP/SCIM connectors do not automatically release the unapproved field |
| User changes email or is rehired | Identity maintained/linked per policy; accounts not mislinked by email |
| Mover changes unit and role | Old permissions revoked, claims/caches updated, transfer reasons not leaked |
| Leaver disabled in IdP | System checks local sessions, tokens, and SaaS accounts rather than trusting IdP event alone |
| App rejects SCIM PATCH | Retries/alerts triggered, target marked unrevoked and assigned to an owner |
| Helpdesk resets MFA | No recovery secrets in tickets or logs |
| Audit query by subject ID | Accessible only to authorized personnel; output omits excess PII |
| API key exposure incident | Secret revoked, workload permissions and usage logs reviewed |
| Old backup restored | Revoked access and expired credentials are not resurrected |

Privacy testing is not just hunting for leaked fields; it also verifies **grant/revocation flows remain accurate when data is restricted**. For instance, dropping all account mappings reduces field counts yet prevents verifying complete deprovisioning.

## 19. Common misconceptions

**"Sensitive identity data just means ID numbers or biometrics."** Tokens, recovery credentials, administrative privilege info, and activity logs can be equally or more dangerous in many scenarios.

**"Encryption is enough."** Encryption cannot stop a service holding decryption rights from collecting data beyond its purpose. Minimization, access control, auditing, and retention are required.

**"Signed JWTs keep contents secret."** Signatures authenticate integrity and origin, not payload secrecy; sensitive data in a JWT is readable by anyone holding the token.

**"Name-free IDs are anonymous data."** Opaque subjects or pseudonyms can still link back to a person via mapping tables and other metadata.

**"SCIM is a safe internal channel, so sync every field."** Target applications have separate administrators, retention policies, export paths, and readers; transmit only needed attributes.

**"Once SSO is disabled, access is definitely gone."** Live sessions, issued tokens, and local accounts can keep working; deprovisioning, revocation, and reconciliation are required.

**"Storing nothing is the only way to ensure privacy."** IAM still must retain IDs, mappings, state, and sufficient evidence to revoke access, protect systems, and handle valid obligations.

**"Service accounts contain no personal data, so they need no protection."** Workload credentials and privileges can open paths to sensitive data across the entire system.

**"Hiding fields in the UI restricts access."** Backends, APIs, exports, tokens, logs, caches, and storage may still expose data; block access at enforcement points.

## 20. Checklist before introducing an identity attribute

| Question | Passing criteria |
|---|---|
| What purpose does this field serve? | Clear operation and accountable owner defined |
| Is it PII, contextually sensitive data, or a secret? | Classified by impact and applicable legal rules |
| Can it be replaced with a lower-disclosure conclusion? | Derived attribute or opaque ID evaluated |
| Who is the authoritative source? | Clear edit authority and source authentication |
| Which systems must receive it? | Consumer, tenant, and scope allowlist established |
| Will it enter tokens, SCIM, logs, or caches? | Each channel reviewed and unneeded fields excluded |
| What are the retention period and freshness? | TTL, effective time, retention, and stale-data handling defined |
| Who can read, modify, or export it? | Least privilege, auditing, bulk-export controls |
| What happens during Joiner/Mover/Leaver? | Update, revocation, and reconciliation handled |
| What happens if data is exposed? | Revoke/rotation plan, incident response, and notification duties |
| What happens on deletion or backup restore? | Copy handling and revocation-state preservation policy |

## 21. Takeaways

**Sensitive identity data** encompasses sensitive personal data, proofing evidence, authentication credentials, tokens, privilege metadata, and service identity credentials. Risk is not solely disclosure: inaccurate or tampered identity data can cause IAM to **grant erroneous access or fail to revoke residual access**.

A secure IAM design classifies data properly by context; fetches only necessary fields; segregates evidence/secret vaults from identity profiles; limits OIDC/SAML claims and SCIM fields; relies on trusted sources for RBAC/ABAC attributes; protects logs and backups; governs credential lifecycles; and proves **Joiner–Mover–Leaver** steps executed across every target system.

Two questions must be answerable for every field: **"Who genuinely needs to know this information and for what?"** and **"How do we prevent it from continuing to be used, disclosed, or leveraged for access once the purpose or identity relationship has changed?"**

### References

- IETF [RFC 7643 — SCIM Core Schema](https://www.rfc-editor.org/rfc/rfc7643), User/Group attribute structures.
- IETF [RFC 7644 — SCIM Protocol](https://www.rfc-editor.org/rfc/rfc7644), provisioning APIs and PATCH operations.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html), ID tokens, subject identifiers, and claim requests.
- [NIST Digital Identity Guidelines](https://pages.nist.gov/800-63-4/), guidance on proofing, authentication, and federation.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), securing authentication and recovery flows.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), designing useful logs while limiting sensitive data.
