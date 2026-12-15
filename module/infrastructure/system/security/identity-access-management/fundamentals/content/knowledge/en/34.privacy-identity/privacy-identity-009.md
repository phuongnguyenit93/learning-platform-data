# Account Deletion

## 1. What Does Account Deletion Mean in IAM?

**Account deletion** is the process of terminating an account within a defined scope, revoking access capabilities, and processing data associated with the account according to applicable policy. In a distributed IAM system, this is typically a multi-step workflow, not a single command deleting one row in a `users` table.

A user may have an identity at the IdP, accounts across multiple applications, memberships across multiple tenants, active sessions, refresh tokens, API keys, MFA credentials, and data synced via provisioning. Deleting a record in one place does not automatically make the remaining components vanish or stop accepting access.

For example, a learning portal deleted a user's profile, yet the API still accepts an unexpired access token. If the SSO flow permits automatic account creation, the next login can even recreate the profile that was just deleted. The UI reports "deleted" while the access and data lifecycles have not truly been handled.

A sound workflow must answer four questions:

1. Which account, membership, or entire identity is being deleted?
2. When and at which points is access blocked?
3. Which data is deleted, which is retained under limits, and for what purpose?
4. What evidence confirms the involved systems executed properly?

## 2. Distinguishing Deletion from Other Lifecycle Operations

| Operation | Primary Goal | What Must Not Be Inferred by Default |
| --- | --- | --- |
| Locking or disabling | Prevent an account from continuing access | Profile data and credentials have been deleted |
| Removing membership | End relationship with a tenant, group, or organization | Global identity must also be deleted |
| Revoking permissions | Remove roles, entitlements, or ability to perform actions | Sessions and all tokens have immediately lost validity |
| Soft delete | Mark account inactive in application data | Data no longer exists or cannot be accessed via another path |
| Hard delete | Remove record from active processing store | Caches, logs, replicas, backups, and other apps were also handled |
| Pseudonymization | Replace identifying data with less direct references | Users can no longer be linked or re-identified |
| Workflow-based account deletion | Coordinate terminating access and processing data within clear scope | All data at every party outside scope has been deleted |

Soft delete can be a useful technical step to prevent race conditions or support a designed grace-recovery period. However, a `deleted=true` flag does not fulfill data removal goals if the application retains the full profile and lets reports, support tools, or admin endpoints query it.

Similarly, replacing an email with a random string while keeping traceable history intact does not automatically render data anonymous. Evaluate linkability and actual processing scope.

## 3. Identifying the Exact Target and Scope

### 3.1. Application Account Differs from IdP Identity

An application usually has authority to manage only its local account. Deleting an account in the learning portal does not authorize the application to delete the user from the corporate IdP or from other applications.

In SSO, an identity can remain at the IdP while access to a specific application is blocked. Conversely, deleting a user at the IdP does not necessarily delete local accounts, application sessions, or previously synced data.

Identify the lifecycle authority: user self-request, authorized administrator, HR workflow, provisioning source, or central identity management service. Each source has distinct permissions and scope.

### 3.2. Global Identity Differs from Tenant Membership

A user may belong to tenant A and tenant B. Tenant A's administrator usually has authority to process only memberships and data within tenant A per granted permissions. Do not extend that authority into deleting the shared identity or data in tenant B.

```text
User identity
  ├─ tenant A membership → A's resources and permissions
  └─ tenant B membership → B's resources and permissions

Removing membership A does not automatically mean deleting the shared identity.
```

Data models and APIs must represent this distinction. A generic endpoint like "delete user" easily causes confusion if behind the scenes it sometimes removes a membership and sometimes deletes an entire subject.

### 3.3. Using Stable, Namespaced Identifiers

Locate the target using an internal account linked to an appropriate identity source, such as a verified issuer/subject pair plus tenant scope if required by the model. Do not rely solely on an email, display name, or phone number submitted by the requester.

Emails can change or be reassigned. If an old deletion request runs slowly after the email already belongs to someone else, looking up the target by email can delete the wrong account. Deletion jobs must retain references to the right account generation and verified mapping.

## 4. Receiving Requests and Verifying Authority

### 4.1. Authenticating the Requester Is Insufficient

Successful login only identifies the requesting subject. The system must also verify whether that actor has permission to delete the specific target within the specific scope.

A self-deletion flow requires confirming the account owner's intent and an appropriate level of confidence for a high-impact operation. Re-authentication or step-up may be required per policy. An existing session is not always sufficient evidence if the session is old or exhibits risk signals.

Administrative flows must check deletion permissions, tenant boundaries, target limits, and approvals if applicable. Do not allow staff with support profile-view permissions to automatically perform account deletion or delete audit evidence.

### 4.2. Protecting State-Changing Operations

Deletion requests must not be triggered by a GET link with side effects. For cookie-based UIs, protect with anti-CSRF design and explicit intent confirmation. For APIs, verify credentials, permissions, target, and scope server-side.

Do not take a `user_id` from the client and delete directly without verifying its relationship to the requester. Do not treat expired recovery links or confirmation emails as indefinite deletion authority.

### 4.3. Stating Consequences and Scope Before Starting

Confirmation details should distinguish immediate access blocking, deleting active data, processing related systems, and limited-retention data. If there is a cancellation window before irreversible deletion, clearly define cancellation conditions and authentication requirements.

Do not promise "immediate deletion of all data everywhere" if the system actually processes asynchronously or retains data per policy. Completion scope must be verifiable via technical state and information provided to the requester.

## 5. Inventorying Everything Bound to the Account

A deletion plan should identify at least the following categories:

| Category | Examples | Handling Approach to Define |
| --- | --- | --- |
| Access state | Account status, memberships, roles, entitlements | Block access and prevent unintended re-granting |
| Sessions and grants | Local sessions, refresh tokens, granted delegations | Terminate or revoke within managed scope |
| Personal credentials | Password hashes, registered passkey public keys, MFA seeds, recovery codes, API keys | Delete or invalidate usability per design |
| Profile | Name, email, phone, photo, org attributes | Delete or minimize for remaining valid purposes |
| Integration mappings | Subject links, provisioning IDs, downstream accounts | Process exact target and prevent accidental recreation |
| Owned resources | Groups, content, automations, org resources | Transfer ownership or handle per business rules |
| Operational data | Caches, search indexes, queues, exports, tickets | Remove or restrict copies per scope and lifecycle |
| Audits and archives | Security events, backups, records with retention needs | Retain under limits, access controls, and clear schedule |

Resource ownership does not mean the resource belongs purely to the individual. Deleting an administrator must not automatically cascade-delete an entire organization's groups, service accounts, or shared keys without separate decisions on those objects.

For user-created workloads, identify a new owner, credential lifecycle, and business dependencies. Do not let deleting a user break management of a still-running workload, yet do not keep personal credentials active just to avoid handling handover.

## 6. Blocking Access Before Cleaning Up Data

### 6.1. Setting Effective Lifecycle State at Enforcement Points

Once request and scope are verified, the system must block sign-ins, new session creation, token issuance, and re-granting permissions for the target per design. Merely hiding the account from admin lists creates no security enforcement.

Access paths must check lifecycle state or receive corresponding revocation mechanisms. If only one application sees the `deleting` state, other applications may continue operating on stale copies.

### 6.2. Sessions, Tokens, and Credentials Have Different Mechanisms

| Component | Action Needed | Limits to Know |
| --- | --- | --- |
| Server-side sessions | Invalidate sessions or increment state version so old sessions are rejected | Deleting a cookie in one browser does not block other sessions |
| Refresh tokens | Revoke token/grant or family per design | Account for clients and devices with separate grants |
| Self-contained access tokens | Apply state checks, supported revocation, or designed lifetimes | Deleting the account does not automatically invalidate token signatures |
| Personal API keys | Disable keys and handle verification caches | Client copies of keys do not vanish, but must stop working |
| Registered passkeys/MFA | Remove credentials or disable links at the verifier | Server-side removal does not erase private keys from user devices |
| Sessions at IdP and other apps | Coordinate per protocol and actual admin authority | Logging out of one RP does not guarantee ending all other SSO sessions |

Do not rotate a system-wide shared signing key just to handle one account unless design requires it; that operation can affect every user. Revocation mechanisms should match the specific subject and credential scope.

If an API only validates JWTs offline with no other state check, issued tokens may continue being accepted until expiration. Design teams must recognize and handle this window; do not claim "access was revoked immediately" without a mechanism ensuring it.

### 6.3. Controlling In-Flight Operations

An in-flight request, batch job, or consumer may have read permissions before the account was blocked. For sensitive actions, identify points to re-check state or permissions prior to impactful commits. Do not assume destroying a session automatically halts queued work.

Also handle concurrent credential creation, IdP linking, or profile update requests. Lifecycle state and synchronization mechanisms must prevent them from creating new access capabilities once the account enters the blocked stage.

## 7. Orchestrating Deletion as a Stateful Workflow

### 7.1. States Must Have Clear Transition Criteria

An illustrative model:

```text
REQUESTED
  → VERIFIED
  → ACCESS_BLOCKED
  → PROPAGATING
  → ACTIVE_SCOPE_VERIFIED
  → RETENTION_PENDING, if time-limited retained data remains
  → FINALIZED, when all declared completion criteria are met
```

`REQUESTED` only records intent; never delete data before verifying target and authority. `ACCESS_BLOCKED` confirms access is blocked within the committed scope. `ACTIVE_SCOPE_VERIFIED` confirms active systems in the plan have been checked—not that all historical backups have expired.

`FINALIZED` must adhere to a concrete product definition. If the product uses "completed" for active data scope, publish retention status and copy-handling schedules separately. Do not use a single `deleted` label to mask connector errors, pending data, and intentional retention.

Error or review-needed states require an accountable owner, cause, and continuation path. A step failure must not automatically revert the account to `active` or reopen revoked credentials.

### 7.2. One Job, Multiple Target Outcomes

Each target system needs its own state, such as:

```text
PENDING
IN_PROGRESS
DELETED_VERIFIED
RETAINED_BY_POLICY
FAILED_RETRYABLE
REVIEW_REQUIRED
```

`RETAINED_BY_POLICY` should include data category, retention purpose, responsible owner, and review or expiration milestone if applicable. It must not serve as a default label for connectors that do not yet support deletion.

A `FAILED_RETRYABLE` target is still incomplete work. Sending a request successfully, receiving an "accepted" notice, or enqueueing an event does not prove the target system processed the data. Verify final state using reliable integration mechanisms.

### 7.3. Durability and Safe Idempotency

Deletion jobs should carry a stable identifier, target reference, scope, plan version, and verification evidence. Retrying the same job must not create a broader deletion request or shift to a new account simply because current email changed.

Steps must be idempotent: if the exact target account is verified no longer to exist at the destination, the step can be considered as having reached its desired outcome. However, do not treat every `404` as proof of deletion; verify the request pointed to the right system, right namespace, right object, and had sufficient inspection permissions.

If updating local state and emitting an event are two separate operations, a state can occur where the account is blocked yet no downstream event is sent. A pattern such as transactional outbox stores state alongside emission intent in one local transaction, then dispatches with control. Consumers still need duplicate and ordering handling.

## 8. Preventing Unintended Account Recreation

### 8.1. JIT and Provisioning Can Reverse Deletion Results

Just-in-Time provisioning flows can create profiles when a user logs in via IdP. Directory sync or provisioning connectors may treat a missing account as needing recreation. If these flows do not understand deletion state, they will recreate data or permissions after cleanup.

Define anti-recreation rules matching the exact source and scope: a deleted membership in tenant A, or a subject terminated across the entire managed domain. Do not impose a global ban if the request handled only one application.

### 8.2. Tombstones and Deletion Ledgers

A system can retain a minimal trace indicating a target was terminated, to reject stale events and prevent unintended recreation. This trace is often called a **tombstone**; a deletion ledger tracks the work and evidence of the deletion process.

These records can also constitute data linkable to an individual. Retain only identifiers and metadata genuinely needed for anti-recreation, auditing, or orchestration; restrict access permissions and lifecycle. Do not keep full personal profiles inside tombstones and claim data minimization is complete.

If using hashes or references for matching, evaluate guessability, linkability, key management, and identifier changes. Hashing emails does not automatically solve stability or privacy for anti-recreation mechanisms.

### 8.3. Late-Arriving Events and New Accounts

Consumers should check lifecycle state, version, or account generation before applying an old update. An "add to group" event emitted prior to deletion but arriving later must not restore permissions to a blocked subject.

If a product allows users to re-register, start a new lifecycle per policy and avoid re-attaching old account permissions, data, or history merely because emails match. Recovery or re-linking requires an authoritative flow and appropriate evidence, not a side effect of SSO login.

## 9. Handling Retained Data, Logs, and Backups

### 9.1. Retention Must Have Scope and Purpose

Some records may need retention for auditing, incident investigation, or defined archival requirements. This is a decision governed by organizational policy and applicable conditions; there is no single duration valid for all account and data types.

The system must clearly classify deleted data, identifier-reduced data, restricted-use data, and data retained for specific purposes. Do not invoke audit retention to keep full profiles, tokens, and unrelated analytics data.

If part of the data must be temporarily held, separate it from account access rights. The account can still have access terminated while an evidence set is protected separately. Job status should reflect this rather than claiming full deletion or silently reopening access.

### 9.2. Logs Also Belong to the Data Lifecycle

Do not write raw tokens, passwords, MFA secrets, or entire profiles into deletion jobs and logs. Execution evidence can use job ID, target reference, target system, action, outcome, timestamp, and required verification reference codes.

Pseudonymous references and action histories can still link to a person. Audits must be access-controlled and retained for defined periods—not treated as data no longer needing protection.

### 9.3. Backups Do Not Disappear When Active Data Is Deleted

An immutable backup may still contain account data until that copy's lifecycle ends. The deletion plan must know expiration schedules, access permissions, and how stale data is prevented from re-entering use if restoration is required.

```text
Restore snapshot in isolated environment
  → load sufficiently fresh deletion state and ledger from protected source
  → reapply access blocking and processing of deleted targets
  → verify conditions before opening restored service
```

If both account data and the ledger are restored to the same old snapshot, the system may forget deletion requests that occurred after the snapshot. Recovery design must ensure access to sufficiently fresh deletion state rather than relying solely on records sitting inside the restored backup itself.

Do not open user traffic first and try to reapply deletion commands afterward. Even a short access window post-restore can let sessions, tokens, or downstream data be recreated.

### 9.4. Conditional Applicability of Encryption Key Deletion

With a suitable encryption design, destroying a key dedicated to a dataset can render ciphertext undecryptable. However, you must verify key scope, key copies, plaintext copies, caches, and recovery paths have all been addressed.

Do not delete a key shared across many users to handle one account. Nor should crypto-erasure be treated as deleting all metadata, indexes, or exports not encrypted under that specific key. This mechanism is part of storage design, not a substitute for inventory and verification steps.

## 10. Example Event Contract and Work Tracking

An illustrative internal event:

```json
{
  "event_type": "account_deletion_requested",
  "job_id": "delete-job-example-41",
  "target_ref": "subject-internal-42",
  "target_generation": 3,
  "scope": "application_account",
  "application": "learning-portal",
  "plan_version": "deletion-plan-v2",
  "requested_at": "2026-01-15T08:30:00Z"
}
```

This is an illustrative structure, not a standard protocol schema. Having `target_ref` in an event does not prove the sender is authorized to request deletion. Consumers must accept only from trusted sources, verify scope, and handle exact contract versions.

The event omits emails or profiles so arbitrary consumers cannot search targets on their own. Mapping from internal reference to target account must be managed in the proper integration component. Also do not pass user credentials in events for connectors to "log in as user" and delete.

A simple tracking table could look like:

| System | Status | Required Evidence |
| --- | --- | --- |
| Application IAM | `DELETED_VERIFIED` | Account blocked, in-scope credentials no longer usable |
| Session store | `DELETED_VERIFIED` | Account's sessions invalidated or rejected |
| Downstream app | `PENDING` | No final outcome yet; orchestration must continue |
| Search index | `DELETED_VERIFIED` | Target data no longer appears via authorized inspection queries |
| Audit | `RETAINED_BY_POLICY` | Clear purpose, field set, and retention schedule |
| Backups | `RETAINED_BY_POLICY` | Copy lifecycle and re-deletion mechanism on restore |

In this example, do not report active data scope complete while downstream remains `PENDING`. Retained rows must also be outcomes of policy classification, not a cover for unhandled technical errors.

## 11. Illustrative Scenario: Deleting an Account in an SSO Learning Portal

A user requests deletion of their learning portal account, while their corporate IdP identity remains used for other tools. Scope is confirmed as the application account and data belonging to the learning portal—not the IdP identity or the entire organization.

After verification, the learning portal sets the access-blocking state, destroys sessions, and revokes application-managed grants/credentials. APIs verify access validity per design so they do not keep accepting the user merely because an access token still has a valid signature.

The deletion workflow processes the profile, learning portal memberships, in-scope personal data, and copies in indexes/caches. Organization-owned content transfers ownership under defined rules; do not delete entire learning groups or other people's resources.

The notification connector initially hits a transient error. The job stays in orchestrating state, retries with control, and alerts if operational thresholds are exceeded. The user receives a status indicating access has ended while part of data processing is pending, rather than a false notice that all systems finished deleting.

Once downstream confirms, the workflow re-verifies targets. A minimal tombstone prevents SSO/JIT flows from auto-recreating the old account within the learning portal scope. Audits and backups are handled under published retention and restore policies; they are not used for normal active-profile purposes.

If the user is later allowed to register again, the system uses a new lifecycle flow. Do not automatically restore old permissions or re-attach sensitive progress solely because the IdP returns the same email address.

## 12. Verifying Outcomes Layer by Layer

| Scenario to Test | Expected Outcome |
| --- | --- |
| Unauthorized actor submits deletion request | Rejected; target state unchanged |
| Tenant A admin targets account in tenant B | Blocked by administrative boundaries |
| User reuses old session | Cannot continue access within blocked scope |
| Old refresh token or personal API key used | Rejected per designed revocation mechanism |
| Credential creation request runs concurrently with deletion | Creates no new access capability past blocking point |
| Same job submitted repeatedly | Does not delete wrong new object or widen scope |
| Downstream unavailable | Remains incomplete with retry/investigation path |
| Old SSO callback or provisioning event arrives late | Does not recreate account/permissions unintentionally |
| Restoring backup predating deletion | Deletion state reapplied before opening service |
| Deleting an account owning shared resources | Resources handled per plan without impacting others |

Verification must not check only "row not found in users table." Check access capability, credential validity, downstream data, recreation paths, and retained data state. Indeterminate outcomes must be clearly surfaced and continue processing, never defaulted to success.

## 13. Common Mistakes

- Treating account disabling or soft delete as deleting all data.
- Deleting by email without verifying exact account, namespace, and scope.
- Destroying only the cookie in the current browser while ignoring other sessions and refresh tokens.
- Assuming self-contained access tokens lose validity immediately when the account row is deleted.
- Deleting the global identity when the request only removes a membership or application account.
- Cascade-deleting shared resources, service accounts, or organization-wide keys.
- Marking completion immediately upon emitting an event or receiving an accepted response.
- Letting JIT/provisioning recreate accounts from logins or stale events.
- Keeping full profiles in tombstones and calling that deleted data.
- Forgetting caches, search indexes, queues, exports, and backup lifecycles.
- Restoring old snapshots and opening traffic before reapplying deletion state.
- Retaining data indefinitely without specifying purpose, scope, and accountable owner.

Account deletion in IAM is coordinating the access lifecycle with the data lifecycle. Accurate scope, effective access blocking, stateful orchestration, and verified evidence enable systems to terminate accounts without old data or permissions returning unintentionally.
