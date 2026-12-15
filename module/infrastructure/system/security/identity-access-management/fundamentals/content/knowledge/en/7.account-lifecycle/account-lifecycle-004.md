# Account attribute changes in the IAM lifecycle

## Lesson objectives

An account attribute change is the updating of data describing an account or identity: display name, email, department, manager, work location, contract type, or labels used for access control. In identity and access management (IAM), a single data change can simultaneously alter sign-in methods, account recovery paths, and resource access permissions.

This lesson belongs to the **Account lifecycle** chapter of the IAM platform. It focuses on the phase where an account exists and its information changes, especially when personnel change roles or units. This is commonly referred to as the **mover** part of the joiner–mover–leaver cycle: joining, changing jobs, and leaving the organization.

After this lesson, you will be able to:

- Classify attributes by their impact on authentication, authorization, and operations.
- Identify authoritative data sources and principals allowed to modify each attribute.
- Design an update flow with permission checks, verification, auditing, and handling of sync failures.
- Explain why editing a profile does not necessarily change permissions currently used in a session or token.
- Handle department transfers without allowing old privileges to accumulate beyond business needs.

## 1. Attributes change, yet the identity must remain stably recognizable

An employee may change their full name, email, or department multiple times. The system must still recognize this as the same identity to preserve audit history, data ownership, and account links.

Example of an IAM-managed identity record:

```json
{
  "identityId": "usr-4821",
  "displayName": "Nguyễn An",
  "primaryEmail": "an.nguyen@example.org",
  "departmentCode": "SALES",
  "managerId": "usr-0107",
  "employmentType": "EMPLOYEE",
  "accountStatus": "ACTIVE",
  "identityRevision": 57
}
```

In this example:

- `identityId` is a stable internal identifier that does not change with name or email and is never reused for another person.
- `departmentCode`, `managerId`, and `employmentType` can change according to business operations.
- `accountStatus` represents lifecycle status. This field requires a dedicated state transition flow; updating a department does not automatically bring a locked account back to active.
- `identityRevision` is the version number of the IAM record, used to detect concurrent updates and distinguish newer states from older ones.

Do not use email as the sole unique identifier across applications. Emails can change, have aliases, or be reassigned after a former employee leaves the organization. If an application links accounts solely by email, the recipient of a recycled address could be mistakenly linked to the previous person's data.

In OIDC identity federation, the issuer and subject pair is typically the basis for linking external identities. An email change is not evidence to automatically transfer that link to another person. If the provider or linking mechanism changes, a controlled relinking process is required.

## 2. Not every attribute carries the same level of risk

A field name alone is insufficient to determine risk level. All systems using that field must be examined. A label originally meant only for display can become a sensitive attribute once incorporated into an authorization policy.

| Attribute group | Examples | Impacts to consider | Controls typically needed |
|---|---|---|---|
| Display profile | Display name, salutation | UI, search, user recognition | Edit permission checks, format and input validation |
| Sign-in and contact | Username, email, phone number | Sign-in, notifications, account recovery | Scoped uniqueness checks, new channel verification, step-up authentication when needed |
| Organization and job | Department, title, manager, contract type | Derived permissions, data scope, approval flows | Authoritative source, policy alignment, effective time |
| Authorization inputs | Business groups, data region labels, trust level | RBAC, ABAC, data access rights | Restricting writers, proper approvals, updating policy enforcement points |
| Status and privileges | Lock status, admin rights, privilege exceptions | Account usability, system administration rights | Specialized workflows, separation-of-duties controls, strict auditing |

Passwords, passkeys, MFA enrollments, and workload credentials are separate security objects. They should not be modified through a general profile update API. For example, changing a contact phone number does not implicitly change an enrolled MFA factor; if the same number serves both purposes, the system must explicitly handle both impacts.

A useful design question is: **If an attacker modifies this field, can they sign in, recover the account, or gain more permissions?** If yes, it is a security input that must be protected accordingly.

## 3. Identifying authoritative sources for each attribute

No single system should be treated as the authoritative source for all data. The HR system may manage department membership, but it typically does not determine whether a user has verified a recovery email address. Each attribute needs a clear business owner and update path.

| Attribute | Authoritative source in example | Party able to initiate change | Recording condition |
|---|---|---|---|
| Optional display name | User profile portal | Account owner | Policy allows self-editing |
| Department, manager | HR system | HR or approved transfer flow | Valid event, correct effective time |
| Company-issued login email | Directory or identity governance system | Organization-defined address provisioning workflow | No conflict and valid basis for address ownership |
| Personal recovery email | Account recovery service | Account owner after appropriate authentication | New address verified, anti-takeover policy applied |
| Authorization labels | Data owner or IAM team per policy | Controlled workflow | Proper authority, with approval when needed |
| Admin privilege exceptions | Privileged access management system | Authorized requester and approver | Valid reason, scope, and expiration |

This is an illustrative assignment. Each organization must publish its own data contract: who owns which field, who may submit requests, who approves, and which system enforces.

### 3.1. Distinguish data submission permission from data decision authority

A connector authorized to sync profile data does not mean it is authorized to modify every field. If the HR connector is allowed to send `displayName` and `departmentCode`, the IAM service must still reject an out-of-scope field such as `isAdmin`.

APIs must enforce an allowlist of permitted fields per actor type. Never bind the entire raw input JSON directly onto the account object. Uncontrolled mass assignment can allow users to inject fields such as:

```json
{
  "displayName": "Nguyễn An",
  "departmentCode": "SECURITY_ADMIN",
  "isAdmin": true,
  "accountStatus": "ACTIVE"
}
```

If an endpoint only permits self-editing the display name, a request containing administrative fields must be rejected per the API contract. Hiding fields in the UI is not an access control; the server must check both the target account and every requested attribute.

### 3.2. Distinguish verified data from pending verification data

For sensitive emails or phone numbers, represent a pending-verification state. Example:

```text
primaryEmail = an.nguyen@example.org
pendingEmail = an.new@example.org
pendingEmailState = AWAITING_VERIFICATION
```

While pending, the new address must not be used as a trusted recovery channel. Only when verification completes and required checks pass does the system promote the official value. Verification codes or links must be time-limited, single-use, and bound to the exact change request, account, and new address.

For organization-managed addresses, proof may come from an administrative process or trusted directory rather than a mailbox self-verification flow. Clearly choose the mechanism; never treat entering an email string as sufficient proof of ownership.

## 4. Controlled attribute update flow

A complete flow typically comprises the following steps:

1. **Receive request:** Identify the actor, target account, fields to change, reason, and effective time. Use a stable identifier to select the target account.
2. **Check authority:** Confirm the actor may modify that account, within the right organization or tenant, and only the submitted fields.
3. **Validate data:** Normalize per contract, validate format, department or manager references, uniqueness, and current version.
4. **Assess impact:** Determine whether the change affects sign-in, MFA, recovery, derived permissions, data scope, sessions, tokens, and dependent applications.
5. **Verify or approve:** Perform re-authentication, MFA, contact channel verification, or business approval commensurate with risk. Do not force every minor change through the same heavy workflow.
6. **Commit valid change:** Save the record with a new version and audit information. If events must be emitted, ensure changes are not lost from the processing queue.
7. **Apply effects:** Sync target applications, recompute derived permissions, revoke no-longer-valid permissions, and handle sessions or tokens per policy.
8. **Track outcomes:** Distinguish data recorded from target systems having successfully applied it. Notify the account owner or operators appropriately.

```mermaid
flowchart TD
    A[Attribute change request] --> B[Check actor and per-field permissions]
    B --> C[Validate data and version]
    C --> D[Assess security impact]
    D --> E{Verification or approval needed?}
    E -->|Yes| F[Complete additional controls]
    E -->|No| G[Commit change and event in outbox]
    F --> G
    G --> H[Recompute permissions and sync targets]
    H --> I[Apply session and token policy]
    I --> J[Monitor convergence and store audit trail]
```

The diagram shows the happy path. If edit permissions, verification, or approval fail, the request stops before the change takes effect. Pending-approval attributes must never be written where the authorization engine treats them as trusted data.

If the workflow spans time, re-check conditions that may have changed before committing, such as record version, account status, and approver authority. Approval is not a license to write a stale state.

## 5. Department transfer: data updates must accompany permission adjustments

Suppose An is in Sales and transfers to Customer Support. Before the transfer, An has:

- CRM access granted by the Sales group.
- Read access to sales opportunities in an assigned region.
- Access to internal documents for all employees.
- A time-limited exception to assist with revenue reporting.

If IAM only changes `departmentCode` from `SALES` to `SUPPORT` and adds the Support group, the account may retain both old and new permissions. After several role changes, accumulated privileges far exceed actual needs.

### 5.1. Recompute permissions by grant source

With RBAC, job attributes can determine which roles or groups a user belongs to. That does not mean every job title automatically maps to a privileged role.

Derived permissions can be expressed as:

```text
D_old = permissions derived from old attributes per policy
D_new = permissions derived from new attributes per policy

To revoke from this derived source = D_old - D_new
To add from this derived source    = D_new - D_old
```

This comparison applies only to the same grant source being recomputed. The system must track which group, policy, or exception granted each permission. A single permission can be granted from multiple sources simultaneously; removing it from the Sales group may not terminate effective access if another group still grants it.

Therefore, after adjustments, check **effective permissions**. Exceptions and direct grants must be re-reviewed against the new job context. Do not retain them indefinitely simply because they sit outside automated groups.

Administrative or special permissions usually require separate approval. Changing a job title to "manager" should not automatically grant system administration privileges.

### 5.2. Attributes in ABAC are also security data

With ABAC, access decisions can depend directly on attributes:

```text
Allow reading record when:
  account is active
  AND departmentCode = SUPPORT
  AND user's assigned region contains record's region
  AND action is within permitted support scope
```

When one of these attributes changes, authorization outcomes can change immediately on the next evaluation—but only if the evaluation point uses sufficiently fresh data. If the system reads `departmentCode` from a previously issued token, it may still decide using the old value.

Do not let users self-edit attributes trusted by ABAC to grant permissions. Also define how to handle missing critical attributes or stale data sources; never interpret "no department" as "access to all departments."

### 5.3. Sequence revocation and new grants by risk

A change in the IAM database does not create an atomic transaction across all target applications. There can be a window where one application has updated permissions while another has not.

For sensitive permissions or separation-of-duties conflicts, prioritize terminating old permissions before granting new ones that could create conflicts. If a target system has not revoked yet, the workflow may pause new grants or block sensitive access via mechanisms the architecture genuinely supports.

For low-risk changes, the organization may accept a measured sync window. This decision needs clear boundaries: which applications are permitted lag, maximum duration, and who handles exceeded limits.

Do not use "strip all permissions and re-grant" as a default approach. That can wipe valid permissions outside the change scope, erase grant-source audit trails, and cause unexpected outages.

## 6. Email, phone number, and recovery channel changes

An email change may only affect notifications, or it may change a login username or where recovery links are sent. Know the exact purposes that address currently serves.

Example self-service recovery email change flow:

1. The user signs in and performs re-authentication appropriate to the operation's sensitivity.
2. The server verifies account permissions, rate limits, and creates a pending request.
3. The system verifies control of the new address using appropriate proof.
4. Once verified, the server re-checks that the request has not expired, was not canceled, and remains the current request.
5. The system promotes the official address, logs an audit record, and handles prior recovery requests per policy.
6. Change notifications are sent via appropriate trusted channels, potentially including the old channel to help detect account takeover.

Do not overwrite the active address immediately when the user enters a new address before verification starts. Also do not mark an email verified merely because the requesting account has an active login session.

Verifying the new address proves control over that channel at verification time. It does not prove the actor is the legitimate account owner; therefore session controls, re-authentication, and edit permissions are still required.

If a user loses access to their old channel, use a dedicated recovery flow. Do not allow support agents to bypass verification based solely on name, title, or an email requesting a change. For accounts with MFA, changing an MFA factor or phone number used for MFA must go through the corresponding authentication factor management workflow.

## 7. Sessions, tokens, and SSO may continue carrying stale data

Suppose at 08:00 a user receives an access token with department `SALES`. At 09:00, IAM updates it to `SUPPORT`. The issued token still contains the old value until it expires or is rejected by the resource system via a supported mechanism.

A system that only verifies JWT signature and expiration may keep accepting that token. Editing a profile at the Identity Provider (IdP) does not automatically alter already-signed JWT contents.

| Component | Possible impact after change | Handling to design |
|---|---|---|
| IdP session | Still exists despite changed attributes | Evaluate whether re-authentication or session termination is needed |
| Per-app SSO sessions | May cache separate info and permissions | Mechanism to refresh or terminate sessions in that specific app |
| Issued access tokens | Contain stale claims or remain accepted | Appropriate lifetime; check current permissions, version, or revoke if architecture supports |
| Refresh tokens | Can continue obtaining new access tokens | Apply revocation policy or re-evaluate when issuing new tokens |
| Authorization caches | May hold stale permissions or attributes | Invalidate, version, or bound staleness per requirements |

When a new access token is issued, the token service must fetch data per the designed refresh contract. Do not assume refresh always reloads every attribute from the authoritative source.

Introspection is likewise only useful if the authorization server and resource server genuinely coordinate updates and required state checks. The mere existence of an introspection endpoint does not guarantee permissions or claims always reflect the latest data.

OIDC ID tokens provide authentication information to the client application. Do not use them as a live permission record for every API request. Resource servers need an authentication and authorization model suited to access tokens and their policy data.

For a display name change, updating on the next profile load may suffice. For a change removing sensitive data access, the requirement may be to prevent old permissions from taking effect within a very short window. Achieving that requires controlling actual enforcement points; logging out one session on the IAM portal does not implicitly terminate every SSO session or invalidate every access token.

## 8. Syncing changes in distributed systems

An IAM system typically connects HR, directories, IdPs, SaaS, and internal apps. Events may arrive late, duplicated, or out of order. Update designs must tolerate these situations.

### 8.1. Record changes and event emission intent together

If a record is saved first and the process crashes before emitting an event, target systems may not learn of the change. If an event is emitted first and the save transaction fails, target systems may apply a state that was never committed.

One solution is the **transactional outbox**: within the same transaction in the IAM store, save the valid change and a pending outbox event record. A separate process forwards events to receiving systems and can retry. This prevents losing event emission intent, though it does not create an atomic transaction across all applications.

Example event emitted by the central identity store after commit:

```json
{
  "eventId": "evt-0058-usr-4821",
  "type": "IdentityAttributesChanged",
  "identityId": "usr-4821",
  "identityRevision": 58,
  "changedAttributes": ["departmentCode", "managerId"],
  "effectiveAt": "2026-11-26T02:00:00Z",
  "correlationId": "change-request-7420"
}
```

The example event merely signals a change. Consumers fetch current state from the authoritative store over a protected channel and update the portion of data they are responsible for. There is no need to broadcast full profiles, recovery emails, or unrelated personal data to every consumer.

In this example, `identityRevision` is assigned by the central IAM store for a single identity version stream. Do not directly compare version numbers from two independent source systems if they do not share an ordering convention.

### 8.2. Preventing duplicate application and data rollback

Consumers must handle the following principles:

- **Safe on redelivery:** Receiving the same event again must not grant duplicate permissions or recreate accounts.
- **No overwriting with stale state:** If the target has already applied revision 58, a revision 57 event must not revert data to an earlier state.
- **Per-identity ordering:** Version checks and result recording require concurrency protection so two workers do not read concurrently and write out of order.
- **Distinguish received from applied:** Do not mark complete upon merely receiving an event when target operations have not succeeded.
- **Recovery paths:** Retry transient errors, route persistent errors to a remediation queue, and run periodic reconciliation between desired state and actual state.

If a consumer fetches a revision newer than the event being processed, it may sync directly to the latest state per system contract. If the read source returns a state older than the event revision, do not treat that read as proof that syncing is done.

Also design for the gap between updating the target system and saving consumer progress. If the process stops in between, retries must recognize or safely reapply the update. Simply storing `eventId` in a table does not make external service operations atomic.

### 8.3. Future-dated changes

A transfer decision may be entered today but start next week. Distinguish:

- When the operator submits the request.
- When the request is approved and recorded.
- When the change is allowed to take effect.
- When each target system actually applies it.

Do not grant the new role's permissions upon receiving the request if the effective time has not arrived. Define timezones, handling for canceled or superseded requests, and reconciliation if the effective-time processor is interrupted.

## 9. Concurrent updates and handling erroneous changes

Two operators may open profile revision 57 simultaneously. The first edits department; the second edits manager from the stale screen. If each request submits the entire profile and the server overwrites unchecked, the first change may be lost.

One approach is optimistic concurrency control: the request includes the read version; the server writes only if the version still matches. On mismatch, return a conflict so the sender reloads and decides changes against current data.

```text
Request: update managerId, expected identityRevision = 57
Current record: identityRevision = 58
Result: reject update based on stale data; require re-read
```

Sending only changed fields reduces accidental overwrites, but does not replace business-relationship validation. Department and manager may need validation as a cohesive change set.

When an erroneous change is discovered, do not blindly restore an entire old snapshot. Suppose after a wrong department transfer, the account was locked due to a security incident. Restoring the whole old record could accidentally revert the account to `ACTIVE`.

The right recovery is usually a controlled **compensating change**: determine attributes to fix based on current state, obtain approval if needed, write a new revision, and adjust permissions accordingly. Old change history remains preserved for investigation.

## 10. Auditing, observability, and data protection

A useful audit record should answer:

- Who requested, who approved, and which component executed the change?
- Which account was affected, and in which organization or tenant scope?
- Which fields changed, and at what detail level should before/after values be stored?
- What reason, business request, or source event justified the change?
- When was the request submitted, when did it take effect, and when did each system apply it?
- Was the outcome successful, rejected, or are some systems still unsynced?

Never log passwords, OTP codes, active recovery links, or verification tokens. Before and after values may contain personal data; store only what is necessary in a protected audit store with appropriate read access and retention. Never copy full sensitive details into general operational logs.

Operational signals worth monitoring include:

| Signal | Meaning |
|---|---|
| Time from effective change to target application | Measures the window where data and permissions may remain stale |
| Number of changes with failing permission revocation | Detects risk of retaining invalid permissions |
| Drift between desired and actual permissions | Detects missed events, manual edits, or mapping bugs |
| Rejected requests to modify sensitive fields | Detects integration bugs or privilege escalation attempts |
| Frequency of email, phone, or verification changes | Helps detect anomalous behavior |

Do not treat `profileUpdated = true` as proof that permission changes completed system-wide. Operational UIs should clearly show recorded changes, pending verification steps, and systems not yet applied—especially when permission revocation is failing.

## 11. End-to-end illustrative scenario

The company transfers An from Sales to Support at 09:00 in the specified timezone. HR is authoritative for department and manager. IAM manages derived permissions; CRM and the support system maintain separate sessions.

**Before effective time:** The request is approved and stored as pending. IAM precomputes impact: remove sales permissions derived from the old department, add support permissions, and require review of the revenue-reporting exception. Do not grant new role permissions yet.

**At effective time:** IAM confirms the request remains valid, applies new attributes with a new revision, and creates an outbox event. The permission adjustment flow revokes old permissions requiring termination, then grants new permissions per separation-of-duties policy.

**During sync:** The support system updates successfully, but CRM temporarily fails to respond. IAM marks CRM revocation incomplete, keeps retrying, and alerts if operational thresholds are exceeded. If CRM has a supported access-blocking mechanism, the workflow may use it for sensitive risk. Never report CRM revocation complete merely because a network request was sent.

**For open sessions:** Old CRM sessions and access tokens are handled per deployed mechanisms. If CRM only validates JWTs until expiration, the window where old permissions persist must be factored into revocation objectives; shortening that window requires adding permission checks or an appropriate token-rejection mechanism.

**After target recovery:** Consumers sync desired state, verify effective permissions, and update results. Reconciliation confirms An has necessary support permissions, no longer has sales permissions beyond valid exceptions, and that exception was re-approved or terminated.

The scenario illustrates that a `departmentCode` change is only the starting point. Completing the change requires data synchronization, permission adjustment, session-state handling, and evidence of results at access enforcement points.

## 12. Applying the same principles to workload identities

Workloads also have mutable attributes: owning service team, deployment environment, linked applications, or permitted data regions. For example, transferring a service to another operations team must update the accountable person and approval workflows, while reviewing the service account's permissions.

The authoritative source may be a deployment platform or service catalog. Do not trust a label sent by the workload itself to self-grant production permissions. Changing an `environment` label from `test` to `production` must rely on deployment proof or a trusted governance workflow.

Changing owners does not safely transfer all credentials. If the former owner held secrets or administrative access, evaluate revoking permissions and rotating credentials through a dedicated workflow. Descriptive attributes and credential lifecycles are related, but cannot substitute for one another.

## 13. Design mistakes to recognize

| Mistake | Consequence | Remediation |
|---|---|---|
| Using email as a long-term account linking key | Email changes or reassignments cause mislinking | Use stable identifiers and controlled link management |
| Allowing self-editing of all profile fields | Users edit attributes to escalate privileges | Enforce server-side per-field permissions |
| Only adding permissions on department change | Old permissions accumulate across role moves | Recompute by grant source and check effective permissions |
| Saving new email as trusted before verification | Can redirect account recovery | Separate pending-verification values from active values |
| Assuming JWTs auto-update when profiles change | APIs keep using stale authorization data | Design freshness for permissions, tokens, and caches |
| Processing events without version protection | Delayed events roll data back to older states | Same-stream versioning, conditional updates, and reconciliation |
| Restoring full snapshots to fix one field | Overwrites valid changes, may reopen locked accounts | Create compensating changes against current state |
| Reporting complete after writing only to IAM | Target systems may still retain old permissions | Track application results and revocation failures separately |

## 14. Self-check questions

1. If a user self-edits their department in the profile portal and ABAC trusts that field, what could happen? Where should controls be placed?
2. Why is removing a user from a group insufficient proof that they lost access to a resource?
3. What must be done when a user changes their recovery email but has not verified the new address yet?
4. What happens if a revision 57 event arrives after revision 58? If two consumers update the same account concurrently, what extra control is needed?
5. Why does terminating an IdP session not necessarily end permissions currently in use within an SSO application?
6. When HR changes a department but CRM has not yet revoked old permissions, what should operational status show?
7. If an account is already locked, which action must be avoided when correcting a wrong attribute?

You have mastered this lesson when you can trace a change from **authoritative data source → verification and approval → versioned recording → permission adjustment → session/token handling → target system confirmation**, while pinpointing where stale data or stale permissions can still persist.
