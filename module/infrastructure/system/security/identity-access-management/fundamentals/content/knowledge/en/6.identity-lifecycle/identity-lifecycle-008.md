# Identity deletion: deleting identities and closing the access lifecycle

## 1. What problem does identity deletion solve?

**Identity deletion** is the process of removing an identity or account from a defined operational scope, handling its access bindings, and erasing data according to applicable policy. In real IAM systems, this is typically a multi-step workflow spanning multiple systems, not a single command deleting a user row.

For example, when a contractor finishes work, their IdP account may be deleted while an application login session remains active, a personal access token can still call APIs, and a SaaS account goes unhandled. The user disappearing from the admin UI does not mean all access capabilities have ended.

A deletion workflow must clarify two outcomes:

1. **End access capability within requested scope:** no logins, no continued permission use, and no unauthorized issuance of new credentials.
2. **Manage data lifecycle:** erase what is eligible for deletion, restrict what must be retained, and account for incomplete items.

In an identity and access management (IAM) platform, deletion links account management with MFA, sessions, application provisioning, RBAC/ABAC, OAuth/OIDC, workload identities, privileges, and auditing. Missing a single link can leave orphaned accounts or active credentials as unmanaged access paths.

After this lesson, learners can:

- Distinguish deletion from disablement, suspension, termination, deprovisioning, and data erasure.
- Identify the scope of accounts, permissions, sessions, and credentials requiring handling.
- Design execution order that revokes access without waiting on data erasure.
- Understand limitations of SCIM DELETE, token revocation, and logout.
- Track per-system outcomes, handle partial failures, and prevent identity recreation from stale events.

## 2. Distinguish closely related operations

| Concept | Primary meaning | What is not automatically guaranteed |
| --- | --- | --- |
| Disable | Turn off a capability or account per product mechanism | Data was deleted or all sessions ended |
| Suspension | Temporarily suspend, usually reviewable for restoration | Account relationship ended permanently |
| Termination/account closure | Close account per lifecycle | All data must vanish at that exact instant |
| Deprovisioning | Remove permissions, stop provisioning, or process accounts in target systems | Copies outside target systems were deleted |
| Soft delete | Mark deleted or hide record from normal flows | Authenticators, tokens, and sessions are no longer accepted |
| Hard delete/purge | Delete records or data from a specific store | Other stores, backups, and providers also deleted it |
| Anonymization | Process data so individuals are no longer identifiable under proper assessment | Changing names or hashing one field achieves the goal |
| Unlink | Remove an identity or account binding | Root account and other bindings were also deleted |

Terminology differs across products. Specifications must describe actual effects: which endpoints are blocked, which data disappears, what stays, and what recovery mechanisms exist.

Per NIST SP 800-63A-4, suspending or terminating a subscriber account and deleting personal information after termination are related yet separately specified requirements. Data erasure must follow documented retention and disposal policies; no universal deletion timeline applies to every organization. [Source: NIST SP 800-63A-4, Section 5.4](https://pages.nist.gov/800-63-4/sp800-63a/accounts/#subscriber-account-suspension-or-termination).

## 3. Identify the exact target and deletion scope

### 3.1. One person may relate to multiple identities

An individual may hold an employee account, a separate admin account, guest membership in another tenant, and unrelated consumer accounts. An application account can also link multiple IdPs.

Therefore, a "delete user" request must establish:

- Which internal identity or account is the target?
- Within which tenant, organization, and business relationship?
- Delete the entire account, a single membership, or only one federation binding?
- Which accounts in target systems fall inside management scope?
- Which assets, shared data, and service identities are related yet excluded from direct deletion?

If someone leaves project A yet stays on project B, removing project A permissions must not become deleting the entire identity. Conversely, if they leave the enterprise, removing one group in app A leaves most access untouched.

### 3.2. Bind using stable identifiers

Deletion requests should bind to an internal identifier, tenant, and specific account instance or version. Never use email as the sole criterion to locate and delete across systems.

Emails can change or be reassigned. If a slow deletion task looks up users by email days later, it can accidentally delete a new account assigned to someone else. Binding maps must retain enough details to target only the approved resources.

With federation, subjects must be interpreted within issuer scope. Removing one issuer–subject pair does not by itself justify deleting an RP account if other valid bindings remain.

### 3.3. Request sources must hold authority

Requests may come from HR sources, contractor management systems, user self-closure, or authorized administrators. Each flow needs rules for authentication, authorization, scope, and effective timing.

For self-service, prevent someone holding only a weak session or forging requests from executing unauthorized deletion. For admins, verify permissions for the exact tenant and target account. For webhooks or source events, authenticate the source and prevent acting on stale data.

Re-authentication or extra approvals may match risk, though this lesson imposes no single rule requiring the same number of approvers for every deletion type. Policy must distinguish routine account closure, emergencies, and broad-scope requests.

## 4. Map dependencies before deleting the root record

An identity is the hub of many objects. Deleting that hub too early destroys the ability to identify remaining accounts and credentials requiring revocation.

```mermaid
flowchart TD
    I[Identity or account in deletion scope]
    I --> A[Authenticators and recovery channels]
    I --> S[IdP sessions and app sessions]
    I --> T[Access tokens, refresh tokens, and grants]
    I --> R[Groups, roles, ACLs, and delegations]
    I --> P[Accounts in target applications]
    I --> K[API keys, SSH keys, and other credentials]
    I --> O[Assets and workloads with linked ownership]
    I --> D[Profile data and proofing evidence]
    I --> L[Logs, retention records, and backups]
```

A processing checklist may include:

| Category | Examples to locate |
| --- | --- |
| Login | IdP accounts, local accounts, SSO links |
| Authentication | Passwords, passkey credentials, TOTP secrets, recovery codes, backup credentials |
| Sessions and tokens | Server-side session cookies, refresh tokens, OAuth grants, personal access tokens |
| Permissions | Direct roles, nested groups, resource ACLs, temporary rights, delegations |
| Provisioning | Resource IDs in SaaS, VPN accounts, internal systems |
| Additional credentials | API keys, accepted SSH public keys, certificates, and secret access rights |
| Ownership | Repositories, dashboards, schedules, OAuth apps, workloads, and service accounts |
| Data | Profiles, ID photos, biometrics, exports, caches, logs, backups |

Not every system contains all objects above. What matters is knowing which assets can continue authorizing actions on behalf of that identity and where data resides.

## 5. Structure the workflow into phases with distinct outcomes

### 5.1. Revoke access first, handle data by lifecycle

A reference sequence:

1. Receive and verify request, scope, and effective timestamp.
2. Block new logins, new token issuance, activation, and disallowed recovery.
3. Revoke sessions, credentials, grants, and permissions within requested scope.
4. Handle application accounts and transfer needed assets.
5. Delete or minimize data per retention classification; secure retained parts.
6. Reconcile systems and report results plus remaining exceptions.

Some steps can run in parallel. When immediate blocking is needed, do not delay just because transferring dashboard ownership is unfinished. Handover can be performed by another authorized party after the account is blocked.

### 5.2. Lifecycle state and job progress are two axes

Illustrative internal model:

```text
Account state:
    ACTIVE -> ACCESS_BLOCKED -> CLOSED

Deletion job progress:
    REQUESTED -> VALIDATED -> EXECUTING -> VERIFYING -> COMPLETED
                                |
                                -> PARTIAL_FAILURE -> RETRYING

Data progress:
    PENDING_CLASSIFICATION -> PURGING -> PURGED
                           -> RETAINED_BY_POLICY -> REVIEW_DUE
```

This is an illustrative model, not a mandatory state machine from NIST or SCIM. An account may already be blocked while a provider purge job remains queued. Never use a "pending" job state to let the account keep operating.

Conversely, never report "all data deleted" simply because the account is closed. UIs and APIs should present results matching the actually completed scope.

## 6. Revoking logins, sessions, and tokens

### 6.1. Block creating new access capabilities

Blocking checkpoints must apply wherever new logins, tokens, or credentials can be created. Beyond an IdP suspension flag, handle SSO account-creation flows, pending invitations, password resets, and related recovery links.

A terminated person must not use an old invitation to reactivate. A just-in-time provisioning mechanism must also not recreate an account merely upon receiving an assertion from an IdP still active in another scope.

### 6.2. IdP sessions and RP sessions need separate handling

The IdP manages its sessions, while RP apps may manage local sessions. Deleting an account or logging out in one place does not mean every application received and enforced the decision.

OIDC Back-Channel Logout provides a mechanism for an OP to send a Logout Token to participating RPs to terminate indicated sessions. This is a session management mechanism, not an account data erasure command; support scope must be confirmed in deployment. [Source: OpenID Connect Back-Channel Logout 1.0, Section 2](https://openid.net/specs/openid-connect-backchannel-1_0.html).

For apps lacking support for that mechanism, alternative enforcement is needed: server-side session revocation, account status checks at access points, or appropriate administrative integrations. Where lag exists, understand its bounds and risk.

### 6.3. OAuth tokens have their own lifecycle

Refresh tokens, access tokens, and authorization grants must be inventoried per system capabilities. RFC 7009 describes token revocation; for self-contained access tokens validated independently by resource servers, revocation effectiveness also depends on communication and status-check design. Simply deleting a user record does not alter the contents of an already-issued JWT. [Source: RFC 7009, Sections 2–3](https://datatracker.ietf.org/doc/html/rfc7009).

Designs can use short-lived tokens, introspection, status checks, or suitable revocation lists. Each carries latency and cost; determine when APIs actually stop accepting old tokens, not merely when a revocation request was sent.

Never treat logout as implicitly revoking all offline grants or API credentials. Deletion needs dedicated revocation policies for those remaining access paths.

### 6.4. Authenticators and credentials go beyond passwords

| Type | Handling needed within relevant scope |
| --- | --- |
| Passwords and verifiers | Block authentication, process stored verifiers per policy |
| TOTP and recovery codes | Stop accepting secrets or backup codes of closed accounts |
| WebAuthn/passkey credentials | Remove or invalidate credential bindings at relevant RP/CSP |
| SSH keys or certificates | Remove usage rights, revoke, or update trust per applicable infrastructure |
| API keys and personal access tokens | Revoke at issuing system or validation points |
| Shared credentials previously accessed | Evaluate rotating credentials and updating legitimate consumers |

Removing a passkey credential server-side does not mean the system can wipe the user's entire device or personal passkey vault. Handle only accounts and bindings inside management scope; never delete credentials belonging to unrelated accounts.

## 7. Removing permissions across every grant path

Permissions can stem from many paths: direct roles, nested groups, ABAC attributes, per-resource ACLs, delegations, or active privileged sessions. Deletion must account for these paths, not merely memberships visible on one screen.

For example, a user leaves the "Developers" group yet retains a direct repository admin assignment. Or a group was removed while a temporary privileged session stays valid. Those access paths must be checked within requested scope.

Easily missed items include:

- Indirect membership via nested groups or external source sync.
- Resource policies referencing subject, username, or email.
- Ownership rights allowing policy modification and re-granting permissions.
- Delegations or act-on-behalf-of rights.
- Unrefreshed permission decision caches.
- Auto-regranting flows based on stale source attributes.

When transferring ownership, select an authorized person or group and record scope. Avoid replacing every spot with a single shared admin account, which concentrates privilege and erodes accountability.

## 8. Deprovisioning with SCIM and limits of DELETE

SCIM supports deleting resources via HTTP DELETE. RFC 7644 allows a service provider not to permanently erase internal data, provided deleted resources no longer appear in query results and operations on the old resource return 404. Successful DELETE returns 204. Thus, protocol outcome does not prove all data copies were purged. [Source: RFC 7644, Section 3.6](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.6).

Illustrative request over a protected, properly authenticated connection; not a runnable command:

```http
DELETE /scim/v2/Users/user-demo-008 HTTP/1.1
Host: iam.example.org

HTTP/1.1 204 No Content
```

Confirm application behavior regarding sessions, local logins, credentials, and retained data. Setting `active = false` is an administrative status change, not identical to DELETE.

### 8.1. Reconcile resources accurately

A "not found" result can be useful to confirm a target no longer exists, yet not every 404 can automatically be treated as success. Verify the request reached the right tenant, right application, right endpoint, and previously linked resource.

If a connector calls the wrong ID, it may get 404 while the real account stays active. If identifiers are reassigned or mis-mapped, the connector can even affect the wrong person.

### 8.2. Track each application separately

Do not mark all deprovisioning complete simply because the first call was accepted. Each target system needs request status, response, verification timestamp, errors, and follow-up tracking.

If an app only offers disable or soft delete, record the exact handling level and perform data erasure via mechanisms the app supports. Never substitute a UI label "Delete user" for confirming actual behavior.

## 9. Related assets, service accounts, and workloads

### 9.1. Ownership does not mean deleting the asset

An employee may own repositories, dashboards, schedules, or integration apps. Deleting their account does not mean deleting shared organizational assets.

Before losing lookup links, determine which assets transfer, which terminate, and who holds responsibility. Deletion jobs can hold a "pending handover" state while keeping the user account blocked from access.

### 9.2. Workloads with separate identities still need valid owners

If a workload identity continues serving business needs, transfer ownership and re-evaluate permissions rather than deleting it alongside the creator's account. Conversely, unneeded workloads must have their lifecycle ended, credentials revoked, and corresponding trust removed.

A CI job running on a departed employee's personal access token indicates improper coupling between human and machine identities. Migrate it to a proper workload identity and revoke the old token; never leave a user account active just to avoid fixing the job.

### 9.3. Known secrets cannot be "un-known" by deleting a user

If a user ever read a shared secret, deleting read access in the vault does not erase copies they already hold. Assess rotating secrets and updating valid consumers per secret management workflows.

Replacement scope should reflect at-risk credentials and actual architecture. Do not routinely rotate every system-wide signing key just for deleting a regular account; nor ignore shared secrets merely because a personal account closed.

## 10. Deleting data by classification and retention policy

### 10.1. Account closure and data deletion happen at different times

Account records may hold contact details, validated attributes, proofing evidence, biometrics, and event history. These classes may carry different retention purposes after closure.

NIST SP 800-63A-4 requires deleting personal information from subscriber account records after termination per retention and disposal requirements documented in the practice statement. State this accurately instead of promising instant erasure of all data or claiming logs may be kept forever. [Source: NIST SP 800-63A-4, Section 5.4](https://pages.nist.gov/800-63-4/sp800-63a/accounts/#subscriber-account-suspension-or-termination).

| Data class | Questions to resolve |
| --- | --- |
| Operational profile | Which attributes no longer have a purpose and can be deleted? |
| Proofing evidence | Under what conditions must ID photos, videos, and outcomes still be kept? |
| Biometrics | How are samples, templates, and provider copies handled? |
| Credentials | Where do secrets or bindings still exist after revocation? |
| Business data | Is it personal property or transaction records / shared assets needing separate handling? |
| Audit logs | What minimal info is kept for accountability, and for how long? |
| Backups and exports | When do they expire, who accesses them, and how are restores handled? |

Mandatory retention conditions or authorized deletion holds must be explicitly recorded. This lesson sets no universal timeframe and does not treat a "compliance" label as sufficient reason to retain every field.

### 10.2. Retained data needs purpose and separate permissions

If part of a record is retained for dispute resolution or applicable obligations, restrict who can access it, allowed usage purpose, and review dates. Keep that data out of active user lists or marketing outside defined purposes.

Retaining records after closure also does not mean retaining the person's login ability. Archival stores and operational authorization mechanisms must stay separated.

### 10.3. Deletion must traverse actual copies

Easily missed locations include thumbnails, temporary files, caches, search indices, exports, ticket attachments, dead-letter queues, analytics systems, and vendor stores. A deletion flow knowing only the `users` table will miss these places.

NIST requires documenting retention, protection, and deletion policies for personal, sensitive, and biometric data, including handling when a CSP ceases or transfers operations. This is part of service design, not merely a database cleanup script. [Source: NIST SP 800-63A-4, Sections 3.1 and 3.3](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/).

## 11. Tombstones, historical identifiers, and avoiding misidentification

### 11.1. Never reassign immutable identifiers to others

If an old subject ID is reassigned, ACLs or historical logs could be misinterpreted as referring to the new person. Designs must separate stable resource identifiers from mutable usernames or addresses.

SCIM specifies `id` as a stable identifier never reassigned to another resource. This is a property of `id`, not a guarantee that every username or email is held forever. [Source: RFC 7643, Section 3.1](https://www.rfc-editor.org/rfc/rfc7643.html#section-3.1).

If someone returns, the organization must decide how to create or link identities per current policy. Never automatically restore all old permissions simply because they reuse a prior email address.

### 11.2. A tombstone is a tool, not an excuse to keep the whole profile

A minimal tombstone helps recognize that a resource ended, prevents stale events from recreating it, and reconciles deletion tasks. Depending on design, it may only need internal ID, closing version, and job reference.

Tombstones can still relate to an individual if reversible or linkable. Define their purpose, access control, and lifecycle rather than keeping the entire profile under a "deleted" flag.

### 11.3. Preserve accountability without rewriting history to the new holder

When an account is deleted, applications can represent past authors via a suitable minimal representation. Never rewrite past action authors to whoever took over asset ownership, because the successor did not perform those actions.

Separating current ownership, historical authorship, and retained identifying data meets business needs without collapsing them into a bulk-replaced `owner` column.

## 12. Deletion in distributed systems

### 12.1. No single database transaction spans all SaaS apps

IAM, IdP, applications, and providers can have independent transactions. One system succeeds, another times out, and messages redeliver. Treat deletion as a resumable, reconcilable job rather than assuming everything commits together.

Illustrative logic organization:

```text
Receive verified request:
    identify subject, tenant, scope, and account version
    identify target resources and data handling conditions

In local transaction:
    record closure intent and new lifecycle version
    block new access issuance paths within management scope
    save deletion job and dependency list to track
    write events to outbox
    commit

For each target system:
    verify exact resource and scope
    execute revocation or deletion per integration capability
    record response and reconciliation evidence
    if transient error: bounded retry with appropriate coordination
    if intervention needed: route to authorized handler

For data:
    classify items to purge, hold, and retain per policy
    track both internal stores and vendors

End job only under defined criteria:
    all mandatory steps confirmed
    exceptions documented with accountable owner
    reported outcome accurately reflects remaining items
```

This is design pseudocode, not an executable script. Transactional outbox helps prevent dropping events after commit, though it does not guarantee exactly-once processing across all systems.

### 12.2. Retries must target the exact account instance

Tasks must carry resource ID, tenant, and appropriate version context. Carrying only email and re-querying means a retry days later could hit a new account.

Idempotent handling must cause no new harm. For example, retrying removal of an already-removed permission must not fall back to deleting a different account merely because the old mapping wasn't found.

### 12.3. Prevent resurrection from stale data and events

Sources that can accidentally recreate identities include old HR syncs, queued provisioning jobs, late activation events, JIT flows, or database restores.

Designs need lifecycle ordering or versioning, current desired-state checks, and authoritative source precedence rules. Deleting a record without addressing the source commanding its recreation causes the identity to reappear on the next sync cycle.

### 12.4. Purge failures must not reopen access

Already-executed steps cannot be safely undone by reopening the account. Some revoked credentials or purged data cannot be restored intact.

When a data erasure step fails, keep access inactive and continue handling the rest per workflow. If restoration is needed due to an erroneous request, that is a new decision with verification and clear limits, not an automated reaction to a connector error.

## 13. Backups, restoration, and limits of erasure confirmation

### 13.1. Backups have their own lifecycle

Deleting from operational systems does not remove data from every backup. Policy must define backup lifetimes, access permissions, expiration methods, and conditions when restores are needed.

If restoring a snapshot from before deletion, the system must prevent accounts from becoming active again. Retaining or re-applying closure decisions and deletion requests issued after snapshot creation may be necessary.

### 13.2. Encryption does not equal deletion

Encryption protects data at rest. Key destruction provides deletion semantics by design only when key scope, copies, key backups, and recoverability are properly controlled.

Never claim full deletion simply because one key was invalidated while copies decryptable by another key or exports exist elsewhere. Never destroy a shared key to erase one person if doing so destroys data of unrelated subjects.

### 13.3. Report actual system capabilities accurately

If a vendor only confirms receiving a deletion request, the job must still reflect pending status. If backups expire on schedule, accurately communicate that data was removed from active use while backup copies remain per policy.

Inability to directly inspect every bit on third-party infrastructure must never turn into an unsubstantiated absolute deletion claim. Define collectible completion evidence and responsibilities across parties.

## 14. Verifying outcomes and completion evidence

### 14.1. Distinguish intent from observed state

For each system, record desired state, confirmed state, last check timestamp, and unresolved items. Never store only `deleteRequested = true` and treat it as the final outcome.

Completion criteria can include:

- New login and credential issuance paths in scope are blocked.
- Mandatory sessions, tokens, credentials, and permissions handled per design.
- Target accounts are in matching state and not recreated by sync.
- Shared assets transferred or closed per authoritative decision.
- Eligible data erased; retained parts have clear purpose and lifecycle.
- Remaining errors or limits have an accountable owner and next action date.

These are verification design criteria for IAM systems, not merely searching for a user in the UI. When testing access validity in live environments, use authorized methods without logging secrets or improperly using real credentials.

### 14.2. Example scoped internal report

```json
{
  "operation_ref": "deletion_demo_008",
  "subject_ref": "subject_demo_a",
  "lifecycle_state": "closed",
  "access_status": "revoked_for_confirmed_targets",
  "targets": [
    {"target": "idp", "state": "confirmed"},
    {"target": "saas_a", "state": "confirmed"},
    {"target": "saas_b", "state": "manual_action_required"}
  ],
  "data_purge_state": "partial",
  "retained_record_classes": ["audit_records_under_policy"]
}
```

This is an illustrative schema. In this example, `closed` must not be interpreted as all systems having finished revocation: SaaS B still needs handling and purge is partial. Overall status must surface that gap to operators.

### 14.3. Logs sufficient for accountability and data minimization

Logs should indicate which request, who approved or which service issued it, which scope, when, which steps succeeded, and what evidence supports the outcome. Avoid logging passwords, tokens, private keys, recovery codes, or raw identity evidence.

Subject IDs and job IDs can still relate to individuals. They need appropriate access control and retention. Never treat data as anonymous simply by replacing a person's name with a hash.

## 15. Example: closing a contractor account integrated with multiple systems

An finishes a contract. The enterprise manages an IdP account, repository account, two SaaS apps, and a dashboard owned by An. A CI job still uses An's personal access token.

1. Contract source emits an effective request. IAM identifies the right subject, tenant, and in-scope accounts; never targets solely by email.
2. At effective time, the system blocks logins and new credential issuance, handles pending invitations or recovery, and begins revoking related sessions and tokens.
3. Group, direct, and privileged permissions are removed per access map. Apps with local accounts are handled separately.
4. The dashboard transfers to an accountable team without altering authors of historical actions. Handover does not wait for An to log in after access is blocked.
5. The CI job migrates to an appropriate workload identity. An's personal token is revoked; shared secrets An knew are evaluated for risk-based rotation.
6. One SaaS confirms account deletion; the other hits an integration error. The job logs an error requiring intervention and continues reconciling; never reports full completion just because the IdP closed.
7. Records and evidence are classified per retention policy. Out-of-purpose items erase across relevant stores; retained items get restricted access and scheduled follow-up.
8. Once mandatory steps confirm, reporting explicitly notes revocation scope, data status, and retained items. Subsequent sync cycles cannot recreate the account from stale events.

If An returns later, a new workflow must evaluate subject binding, HR eligibility, authenticators, and current permissions. Reusing an email must never allow inheriting tokens or admin privileges from prior engagement.

## 16. Common misconceptions

| Claim | Accurate understanding |
| --- | --- |
| "Deleting the user at the IdP ends all access." | Applications, tokens, sessions, and other credentials may have separate lifecycles. |
| "Disable is the same as deleting data." | Disable primarily changes operational ability per product. |
| "SCIM DELETE 204 proves all data was purged." | That is protocol resource handling; data and other systems still need verification. |
| "Logout revokes all offline grants." | Session management and grant revocation require separate handling. |
| "Issued JWTs invalidate automatically on user deletion." | Resource servers need state enforcement or suitable lifetime limits. |
| "Retrying by email suffices." | Emails can change or be reassigned; bind exact resource and scope. |
| "Keeping audit means keeping entire profiles forever." | Minimization, purpose limits, and specific retention are required. |
| "Deleting the creator must delete the workload too." | Evaluate workload lifecycle and transfer owner or terminate separately. |
| "If purge fails, reopen account to recover." | Data error handling never justifies restoring access. |
| "Backup restore can ignore prior deletion requests." | Restoration workflows must prevent unpermitted account and data resurrection. |

Identity deletion must be confirmed by actual access and data states within the requested scope. A closed-loop workflow preserves traceability until dependencies are processed, prevents recreating accounts from stale data, and never promises broader erasure than the evidence the system can provide.

## References

- [NIST SP 800-63A-4 — Subscriber Accounts: suspension, termination, and retention-based erasure](https://pages.nist.gov/800-63-4/sp800-63a/accounts/).
- [NIST SP 800-63A-4 — Identity Proofing Requirements: records, privacy, and retention policies](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/).
- [RFC 7644 — SCIM Protocol, Section 3.6: Deleting Resources](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.6).
- [RFC 7643 — SCIM Core Schema, Section 3.1: stable, non-reassigned resource identifiers](https://www.rfc-editor.org/rfc/rfc7643.html#section-3.1).
- [RFC 7009 — OAuth 2.0 Token Revocation](https://datatracker.ietf.org/doc/html/rfc7009).
- [OpenID Connect Back-Channel Logout 1.0: ending sessions at participating RPs](https://openid.net/specs/openid-connect-backchannel-1_0.html).
