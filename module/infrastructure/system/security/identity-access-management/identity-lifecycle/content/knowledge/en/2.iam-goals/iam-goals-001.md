# Right Person: Ensuring Identities Are Verified and Bound to Valid Subjects in IAM

In Identity and Access Management (**IAM**), the very first question before granting any permission is: **"Who is the system granting access to, and is there sufficient basis to trust that this identity is accurate?"** This is the **right person** goal. Even a tightly configured authorization system can still be compromised if an account is created in error, assigned to the wrong person, hijacked by someone else, or left active after the subject leaves the organization.

Within the scope of **Identity Lifecycle Management**, "right person" is not a one-time document check during hiring. It is a chain of controls spanning **subject verification → digital identity creation → account correlation → authentication at use → updates upon change → deactivation when no longer valid**. This chain is typically organized into the **Joiner–Mover–Leaver (JML)** model, combining the HR source system, Identity Provider (IdP), Single Sign-On (SSO), account provisioning via SCIM, RBAC/ABAC policies, and auditing.

## 1. What Should You Understand After This Lesson?

- Explain what "right person" means and how it differs from "right access" and "right time".
- Distinguish **identity proofing**, **identification**, **authentication**, and **authorization** within an access flow.
- Design how to bind a real subject to a stable digital identity, even when email, full name, or role changes.
- Recognize the points in JML where identity validity must be re-verified.
- Assess the risks of orphaned accounts, shared accounts, privileged accounts, and non-human identities.
- Identify audit evidence and metrics to determine whether the organization is truly granting access to the right subjects.

## 2. What Does "Right Person" Actually Mean?

Suppose a company operates a financial management system. A successful login request using the account `lan.nguyen@example.org` does not prove that the person operating it is Lan. It only indicates that the person or device sending the request passed the authentication mechanism for that account. To affirm **right person**, IAM must connect the following links:

1. **The subject exists and has a valid basis**: Lan is an employee, contractor, or partner confirmed by the organization.
2. **The digital identity belongs to the right subject**: Lan's internal record is uniquely linked to a stable identifier in the IdP.
3. **Accounts and authentication methods are issued to the right person**: accounts, MFA devices, or recovery methods are not mistakenly assigned to someone else.
4. **The relationship is still active**: Lan has not resigned, reached contract end, or been suspended requiring access lock.
5. **Actions are traceable**: knowing which subject, which account, and which login session performed the action.

Three IAM goals often go together but check different questions:

| Goal | Control Question | Failure Example |
| --- | --- | --- |
| **Right person** | Is this the valid subject who owns this digital identity? | Creating an account for the wrong employee or keeping an account for someone who left. |
| **Right access** | Which actions on which resources is that subject allowed to perform? | A support staff member having permission to approve payments. |
| **Right time** | Are the permissions and account still valid at the time of access? | A contractor still accessing systems after the contract end date. |

These goals are closely connected: **right person** controls provide a trustworthy `subject` for RBAC/ABAC to enforce **right access**, while status and validity-period data help maintain **right time**. A successful login cannot replace these controls on its own.

## 3. Four Frequently Confused Concepts

| Concept | Question Answered | Typical Mechanism |
| --- | --- | --- |
| **Identity proofing – subject verification** | Is the person claiming the identity genuinely the subject recognized by the organization? | Cross-checking hiring workflows, sponsor confirmation, risk-based document verification. |
| **Identification** | By what identifier does the system name and distinguish that subject? | Non-reusable `personId`, `workforceId`, `subjectId`. |
| **Authentication** | Does the party requesting access control the authentication factor bound to the account? | Passkey, security key, MFA, federated authentication via IdP. |
| **Authorization** | What is an authenticated identity permitted to do? | Roles in RBAC, attribute policies in ABAC, privilege approvals. |

Example: a staff member was properly verified but lost their MFA device. Another person logging into their account is an **authentication control failure**. Conversely, an account protected by strong MFA that was created from a fabricated hiring record is an **identity proofing failure**. These two failures require different mitigations.

> **Design Principle:** Do not treat an email address, display name, or active SSO session as sufficient proof of identity. Emails can change, aliases can collide, accounts can be reused, and login sessions can be hijacked.

## 4. Authoritative Data Sources and Binding a Person to an Account

In an enterprise, the Human Resource Information System (HRIS) is typically the **authoritative source** for employee status, department, manager, and start/end dates. For external partners, the authoritative source may be a contractor management system, contract records, or an authorized sponsor. The **IdP** is where identities and technical authentication are managed; the IdP does not independently prove that upstream HRIS information was accurate.

An identity correlation record can be modeled as follows:

```yaml
personId: P-10482              # Stable, non-reusable subject identifier
relationshipType: EMPLOYEE
authoritativeSource: HRIS
sourceRecordId: HR-00871
employmentStatus: ACTIVE
idpSubjectId: 7d6b9c21-3a10-48f5-a8f1-f4a2c9e61234
primaryEmail: lan.nguyen@example.org # Mutable attribute
managerPersonId: P-10310
identityVerified: true
```

This is an **illustrative model**; field names and verification workflows depend on the actual system. Core constraints include:

- **Stable subject identifier:** use a dedicated identifier key (`personId`, `subjectId`), and avoid using email or name as the primary key. Never reassign an identifier to a new person after the previous holder leaves the organization.
- **Controlled correlation:** the HRIS/partner record must map to the right IdP subject. Detect and resolve cases where one person has multiple records or multiple people point to a single account.
- **Authoritative status:** know which system has authority to update `ACTIVE`, `SUSPENDED`, `TERMINATED`; avoid letting multiple applications independently set conflicting statuses.
- **Time-bounded attributes with accountable owners:** organization unit, position, contract, sponsor, and expiration date must be updated when changes occur.
- **Data minimization:** pass only the attributes an application genuinely needs; sensitive verification data must be protected and retained per policy rather than pushing copies of identity documents into every service.

### Enterprise Identity Correlation Diagram

```mermaid
flowchart LR
    A[HRIS or contractor source] -->|Verified status and attributes| B[JML workflow]
    B --> C[IdP: stable identifier]
    C -->|SSO: login assertion| D[Application A]
    C -->|SCIM or API: provisioning and deprovisioning| D
    C -->|SSO and provisioning| E[Application B]
    B --> F[Logging and auditing]
    C --> F
    D --> F
    E --> F
```

**SSO** enables an application to trust the login at the IdP; **SCIM** (or an equivalent provisioning API) creates accounts, syncs attributes, and disables accounts in target applications. They complement each other. Configuring SSO does not guarantee that local accounts have been deleted, old sessions have expired, or application-specific API keys have been revoked.

## 5. Keeping the Right Subject Across Joiner–Mover–Leaver

### 5.1. Joiner: Newcomer Joining the Organization

A secure Joiner workflow starts from a **confirmed event**: the new hire has completed required verification steps, or the contractor has been approved by a sponsor. Only then does IAM create the identity and provision accounts.

Reference flow:

1. HRIS or the authoritative source emits a work-relationship creation event, including subject ID, relationship type, and start date.
2. The identity confirmation workflow checks approval status, detects duplicate records, and confirms department/manager.
3. IAM creates or links an immutable `subjectId` in the IdP with an explicit status prior to the start date.
4. The user receives activation instructions via a **verified channel** and enrolls a passkey/MFA according to risk level. Recovery channels must also be verified.
5. The system provisions application accounts and baseline roles per policy, recording the provisioning source, approver if required, and timestamp.
6. Verify the target account, owner metadata, and activation result; resolve sync errors before allowing access to sensitive functions.

**Scenario:** a candidate has a personal email identical to a former worker's record. If the system matches solely on email, it may wrongly link to the old identity. Use a verification workflow, vetted record IDs, and duplicate checks before linking or reactivating an account. Reactivate only when the relationship with the **same subject** has been confirmed; historical permissions must still be re-evaluated.

### 5.2. Mover: Changing Role, Department, or Reporting Unit

A person changing job titles may still log in with the same account and MFA. Therefore, strictly from the **right person** perspective, creating a new identity is unnecessary; the system should **preserve the subject binding** while updating authoritative relationships and attributes.

| Change | Action Required to Maintain Right Person |
| --- | --- |
| Email or full name change | Update display attributes; keep `subjectId` stable, check aliases and linked accounts. |
| Department transfer | Consume event from HRIS, update unit/manager, re-evaluate legacy access against the new role. |
| Conversion from contractor to employee | Verify the new relationship, confirm it is the same subject, reconcile legacy accounts before linking. |
| Leave of absence, suspension, or contract change | Evaluate temporary suspension policy, expiration, and reactivation conditions. |

A common pitfall is a target application still storing the old email as its correlation key and creating a **second account** when the email changes. The old account becomes orphaned and may retain residual access. Systems should therefore prefer correlation via immutable subject/account identifiers, sync changes using supported protocols, and reconcile results in target applications.

### 5.3. Leaver: Relationship Termination

When an employee leaves or a contractor's agreement expires, the "right person" basis for the access relationship **is no longer valid**. The Leaver workflow must cover all access paths, including those not directly tied to a fresh SSO login.

1. The authoritative source provides the termination event, effective timestamp, and any emergency lock requirement.
2. The IdP disables login per policy and revokes or blocks sessions, refresh tokens, and authentication factors where supported by the platform.
3. SCIM/API deprovisioning updates account status in each application; if an application lacks support, execute a manual workflow with an accountable owner and SLA deadline.
4. Revoke privileged access, application tokens, personal API keys, VPN access, local accounts, and other federated links.
5. Transfer assets, data, and valid ownership per retention policy; do not leave old accounts active simply to "preserve data".
6. Reconcile results, retain evidence, and raise alerts for systems that have not confirmed revocation.

**Technical note:** setting `active: false` via SCIM may lock the account in the target application, but it does not automatically terminate all existing sessions immediately. Session, token, or API key revocation depends on each application's capabilities. Maintain an inventory of access channels and verify actual state after issuing commands.

## 6. Controls That Deliver the "Right Person" Goal

### 6.1. Risk-Based Identity Proofing

Not every account requires the same verification method. Public system users, internal staff, production administrators, and partners accessing sensitive data carry different risk profiles. Policy must specify **who verifies**, **based on what evidence**, **when re-verification is required**, and **how exceptions are handled**.

For example, when an employee requests an MFA device change due to a lost phone, the support workflow must re-verify the subject via an established independent channel. Checking only easily guessed information or accepting an email sent from a potentially compromised account allows an attacker to take over the digital identity even if initial onboarding was sound.

### 6.2. Strong Authentication and Session Binding

The IdP can enforce MFA, passkeys, security keys, and risk-based conditional access policies. Applications must validate the token's issuer/audience, validity period, signature, and subject identifier (`sub` or an equivalent stable claim) before creating an application session. In multi-tenant environments, also bind the tenant and the subject's membership in the target tenant.

A **logic illustration**, not specific library code:

```text
onIncomingRequest(token, targetTenant):
    claims = verifySignatureIssuerAudienceExpiry(token)
    subject = identityDirectory.lookup(claims.issuer, claims.subject)

    if subject == null or subject.status != ACTIVE:
        deny("Unknown or inactive identity")

    if not subject.isMemberOf(targetTenant):
        deny("Identity not bound to target tenant")

    enforceAuthenticationAssuranceAndSessionPolicy(claims)
    return authorize(subject.id, targetTenant, requestedAction)
```

The key point is that **the application identifies the right subject before evaluating permissions**. `claims.subject` must be interpreted within the appropriate issuer scope; an identical `sub` string from two different IdPs does not automatically denote the same person. Never use a self-asserted email address in the request to replace the authenticated identity.

### 6.3. Consistent Account Provisioning and Synchronization

SCIM provides a common model for managing users and groups in SaaS applications. Once correlation is established, workflows can create accounts, update attributes, and disable accounts over a controlled channel. However, additional safeguards are needed:

- **Idempotency:** re-delivering the same HRIS event must not create duplicate accounts.
- **Event ordering:** a delayed department-transfer event must not overwrite a newer termination status.
- **Reconciliation:** periodically compare the authoritative source, IdP, and each target application to detect state drift.
- **Error handling:** record request successes/failures, perform bounded retries, and escalate when synchronization fails.

For example, a SCIM `active: false` update is a lifecycle state signal; **only after the target application confirms and post-conditions are verified** is there a basis to treat a revocation step as complete.

### 6.4. RBAC and ABAC Cannot Fix Identity Errors

**RBAC** maps roles such as `EMPLOYEE` or `FINANCE_REVIEWER` to permission sets; **ABAC** evaluates attributes such as department, tenant, relationship type, and contract status. Both are trustworthy only when attributes and identity records have clear provenance and timely updates.

For instance, a policy `department == 'Finance'` is meaningless if the `department` field comes from a user-editable profile. That value must be synced from an authorized source. Upon department transfer, RBAC/ABAC must re-evaluate previously granted entitlements to eliminate residual access.

## 7. Identity Categories Commonly Overlooked

| Category | "Right Person" Risk | Recommended Control |
| --- | --- | --- |
| **Contractors, partners** | No HRIS record; contracts expire while accounts remain active. | Dedicated management source, accountable sponsor, mandatory end date, periodic reviews. |
| **Privileged admin accounts** | Difficult to tie admin actions back to an individual and approval. | Link admin accounts to personal identities, strong MFA, time-bound elevation, and auditing. |
| **Shared accounts** | Impossible to determine exactly who performed an action. | Prefer personal accounts; if an unavoidable exception exists, use a secrets vault and checkout/session tracking. |
| **Emergency (break-glass) accounts** | Used outside emergencies without an accountable subject. | Restrict custodians, controlled emergency access workflow, alerting, and post-incident audit. |
| **Service accounts, workload identities** | Not tied to a specific human; secrets remain active after team changes. | Per-workload identity, accountable owner and system, short-lived credentials where appropriate, clear lifecycle. |

For **non-human identities**, the equivalent question is not "which human is logging in?" but **"which workload or service is permitted to operate, who owns it, and is it still needed?"** For instance, a sync job running under a service account must be bound to an application, deployment environment, and active owner. When the system is decommissioned or changes owners, IAM must review or revoke that identity.

## 8. End-to-End Example: An Employee Transfers Departments and Then Leaves

Suppose Minh joins the company as a support engineer, transfers to the operations team, and later resigns. Systems involved include HRIS, IdP, VPN gateway, Git, and a work-management SaaS application.

| Event | Evidence Identifying the Right Subject | IAM Action | Verification Point |
| --- | --- | --- | --- |
| **Day 1 – Joiner** | HRIS confirms record `P-2107`, start date, and manager. | Create `subjectId` in IdP; enroll MFA; provision VPN, Git, SaaS per policy. | No duplicate records; target accounts linked back to `P-2107`. |
| **Month 4 – Mover** | HRIS updates department and manager for the same `P-2107`. | Retain IdP identity; update groups/roles; review legacy entitlements. | No duplicate account created; old support role removed. |
| **Month 10 – Leaver** | HRIS confirms relationship termination timestamp. | Disable IdP; terminate sessions where supported; deprovision apps; revoke related tokens/keys. | No new sessions possible; all apps confirm deactivation; residual accounts/keys handled. |

A notable failure: SaaS access was disabled via SCIM, yet Minh still holds a **personal access token** issued directly in Git. Checking only the IdP account status can create the false conclusion that offboarding is complete. Enforcing "right person" requires reconciling every access path and assigning ownership to remediate leftovers.

### Sample Event and Processing Conditions

```json
{
  "eventId": "hr-event-7921",
  "eventType": "WORK_RELATIONSHIP_TERMINATED",
  "personId": "P-2107",
  "source": "HRIS",
  "effectiveAt": "2026-10-31T17:00:00Z",
  "sourceVersion": 24
}
```

A JML orchestrator should verify the **authoritative event source**, whether the transition is valid from the current state, whether `sourceVersion` is newer than processed data, and whether `eventId` has already been applied. After execution, it records per-target status (`SUCCEEDED`, `FAILED`, `PENDING_MANUAL`) along with evidence. These fields merely illustrate an event contract, not a mandatory HRIS or SCIM standard.

## 9. How to Verify the System Ensures "Right Person"?

Quality cannot be measured solely by SSO login success rate. A mature IAM program requires regular verification across source data, IdP, and target systems.

### 9.1. Audit Questions

1. For any given account, can it be traced back to a **unique subject**, source record, relationship type, and owner?
2. How many IdP identities **lack a valid source record**, or point to an inactive record?
3. Can accounts be created **outside the standard provisioning flow**? If so, who approves them and when are they reconciled?
4. When emails, roles, or contracts change, does the system generate duplicate records or retain old permissions?
5. Upon offboarding, is there confirmation evidence from **every target application**, including sessions, personal tokens, and local accounts?
6. Do exceptions such as shared, break-glass, and service accounts have an owner, purpose, expiration, and review schedule?

### 9.2. Useful Operational Metrics

| Metric | Definition | Purpose |
| --- | --- | --- |
| **Accounts with valid owner rate** | Accounts linked to an active subject or owner / total in-scope accounts. | Detect accounts of unclear origin. |
| **Duplicate/orphaned identity count** | Accounts duplicated per subject or lacking a valid authoritative source. | Assess identity correlation quality. |
| **Leaver lock latency** | Elapsed time from mandatory revocation time to confirmed lock per system. | Detect residual access windows. |
| **Deprovision completion rate** | Target systems confirming revocation / target systems requiring revocation per event. | Measure offboarding coverage and reliability. |
| **Privileged/non-human account review rate** | Accounts attested by owners within period / total in-scope accounts. | Govern identities outside standard workforce flows. |

Set targets aligned with risk appetite and system capability rather than applying a single universal number. Crucially, define the **start timestamp, confirmation timestamp, system scope, and handling of missing data** so metrics do not conceal failures.

### 9.3. What Should Logs Capture?

For identity creation, linking, modification, and revocation events, record at minimum: `eventId`/correlation ID, subject ID, authoritative source, initiating user or service, operation type, timestamp, target application, outcome, reason, and request/approval ID where applicable. Do not store tokens, passwords, secrets, or sensitive identity documents directly in logs. Log retention and access policies must balance audit requirements with personal data protection.

## 10. Common Design Mistakes and Remediations

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Using email as the unique ID | Email changes or address reuse lead to misassigned accounts. | Use an immutable subject ID with verified mapping to email. |
| Provisioning without authoritative verification | Technically valid account belonging to an invalid subject. | Require proofing/approval preconditions before provisioning. |
| Treating successful SSO login as sufficient | Misses mislinked accounts, terminated status, and stale sessions/tokens. | Combine status checks with lifecycle reconciliation in target apps. |
| Ignoring Mover events | Residual permissions or duplicate accounts created. | Sync attributes, review access, and verify bindings after each event. |
| Disabling only in the IdP on Leaver | Local accounts, SaaS sessions, or API keys remain usable. | Maintain system inventory, multi-channel revocation, and post-checks. |
| No owner for service accounts | Unclear who must revoke when a workload shuts down. | Assign owner, purpose, expiration, and ownership-transfer workflow. |

## 11. Self-Check Exercises

**Scenario A.** A former employee still accesses an internal application via an existing session even though the IdP marks their account `DISABLED`. Can we conclude the Leaver workflow achieved the "right person" goal?

**Hint:** No. IdP status verifies only one layer. You must inspect sessions, tokens, accounts in the target application, logout/revocation mechanisms, and actual revocation evidence.

**Scenario B.** A contractor renews their contract and simultaneously changes their work email. The provisioning system creates a new account for the email while leaving the old account active. What root cause should be investigated?

**Hint:** Identity matching may rely on a mutable attribute as the key; there is a lack of stable subject ID mapping, relationship update handling, and duplicate account reconciliation.

**Scenario C.** An automated service uses an API key with read access to production data. The original owner has transferred teams. Who is considered the "right subject" in this case?

**Hint:** The workload/service identity itself is the technical subject; the organization must also track the accountable owner, purpose, scope, and operational status. When ownership changes, credentials and permissions must be handed over and reviewed.

## 12. Key Takeaways

**Right person is the continuity of a trustworthy identity binding.** IAM must know which real human or workload stands behind each account, which source validates that relationship, whether the authentication method is bound to the right subject, and whether the relationship remains active at the time of use.

Across the Joiner–Mover–Leaver lifecycle, **Joiner** establishes the right binding, **Mover** preserves the right binding as attributes and roles evolve, and **Leaver** terminates every access path when the relationship ends. IdP, SSO, SCIM, RBAC/ABAC, auditing, and reconciliation help enforce this goal; each tool solves one piece and must be coordinated against a single authoritative identity source.
