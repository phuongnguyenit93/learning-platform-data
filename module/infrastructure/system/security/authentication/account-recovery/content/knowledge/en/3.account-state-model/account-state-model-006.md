# Deleted Account State

## 1. Definition and Boundaries of the Deleted State

**The deleted account state indicates that the account relationship has ended under the service's lifecycle process and the account can no longer be used through ordinary access paths.** This state must be enforced by the backend, even if some data remains in storage or the user still holds old authenticators.

In this lesson's model, `DELETED` blocks sign-in, ordinary access usage, and authenticator recovery through ordinary flows. If a product supports restoring a deleted account, that must be a separate state transition with clear conditions and authority.

The deleted state does not by itself answer how far physical data removal has progressed. A system may revoke usage rights first, and then execute data cleanup jobs per policy. Conversely, a remaining database row does not prove the account is allowed to sign in or be restored.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, users need assistance when losing passwords, MFA, passkeys, or authentication devices. However, **losing an authenticator differs from ending the account lifecycle**. A password reset flow must not automatically reinterpret a deleted account as an active account.

For example, Binh deleted their account yet still has a passkey on their phone. Producing a valid cryptographic response with the old key is not enough to allow account usage: the account's lifecycle conditions must still be checked.

## 2. Distinguishing Commonly Conflated States

| State or concept | Primary meaning | Relationship to account recovery |
| --- | --- | --- |
| Active | Account is within its active usage lifecycle | May recover if corresponding conditions are met |
| Locked | One or more access paths are restricted | May need unlocking or authenticator replacement within permitted scope |
| Disabled | Account operations halted by administrative decision or policy | Changing password does not implicitly reactivate |
| Deletion requested | Valid deletion intent exists, with remaining processing steps or grace period if supported | May have a separate cancellation path; does not mean recoverable via forgot-password |
| Business-deleted (`deleted`) | Account is no longer in ordinary use | Ordinary recovery flows must refuse to recreate access rights |
| Scoped-purged (`purged`) | Data within cleanup scope has been processed per policy | Must not promise retrieving data no longer recoverable |
| Remaining backups or retention records | Certain data persists within defined operational scope | Does not automatically create usage rights or account restoration rights |

The labels in the table are illustrative conventions. Products must define the exact semantics of each label rather than assuming the word "deleted" always has the same effect across every system.

A protocol-level standardized example is SCIM: RFC 7644 allows providers not to permanently purge a resource immediately, yet deleted resources must be excluded from query results and operations targeting them receive a not-found response per protocol rules. This illustrates the separation between visible state, operability, and internal data retention. This specific HTTP rule applies to SCIM, not as a general requirement for every recovery form. [Source: RFC 7644, Deleting Resources](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.6).

## 3. Separating Account Lifecycle from Data Cleanup Progress

### 3.1. A Single `deleted=true` Field Does Not Express Enough

If the same flag denotes both blocking access and finished data deletion, components easily misinterpret it. A failed cleanup worker might cause the system to accidentally keep the account usable; a password-change job might clear the flag and revive the account.

Conceptual dimensions can be distinguished:

```text
account_lifecycle       : ACTIVE / DISABLED / DELETE_REQUESTED / DELETED
ordinary_access        : access decision derived from lifecycle and policy
recovery_eligibility   : whether the requested type of recovery is permitted
deletion_cleanup       : NOT_STARTED / RUNNING / PARTIAL / COMPLETED
restoration_eligibility: unsupported / eligible / expired
```

This is a way of expressing the model, not a requirement to create those exact columns. If derived values are stored, the system must ensure they do not contradict the authoritative lifecycle.

For example, `account_lifecycle=DELETED` and `deletion_cleanup=PARTIAL` can be a valid state: access is blocked while cleanup work is incomplete. In this model, `DELETED` paired with ordinary password recovery still remaining valid is a contradiction that must be resolved.

### 3.2. Having a Data Retention Period Does Not Mean Having a Restoration Period

Certain data may be retained for specific operational purposes under applicable policies and requirements. That retention does not guarantee the system still holds complete data, secrets, or permissions to reconstruct the account.

If the product offers a restoration window, define clearly its start milestone, end milestone, still-recoverable data, and state transition conditions. Do not infer a restoration window from backup retention durations.

Similarly, finishing cleanup on one dataset does not mean every copy across all systems has vanished. States and messages must accurately state the scope that was processed.

## 4. Deletion State Transitions and Cancelling Deletion Requests

### 4.1. Illustrative Lifecycle Flow

```mermaid
stateDiagram-v2
    [*] --> Active
    Active --> DeletionRequested: Deletion request accepted
    DeletionRequested --> Deleted: Account termination conditions met
    DeletionRequested --> Active: Valid cancellation and eligible to operate
    DeletionRequested --> Disabled: Valid cancellation yet disabled decision remains
    Deleted --> Purged: Data cleanup within defined scope completed
    Purged --> [*]
```

The diagram does not assert that every product must have a grace period or allow cancellation. If deletion takes effect immediately and is unrecoverable per policy, do not create an informal backdoor merely because a database field can be edited.

The `Purged` state here describes a data-processing milestone in the illustrative model; it does not assert that all logs or backups were deleted simultaneously.

### 4.2. Deletion Requests Need Appropriate Authority

A public email address is insufficient to make an account deletion decision. Identity, execution permissions, and confirmation conditions commensurate with the operation's impact must be verified.

If a user lost their authenticators yet wants to delete the account, the system needs an appropriately verified handling path. Do not accept an unverified claim and delete an account just to avoid handling recovery.

### 4.3. Cancelling a Deletion Request Must Be an Explicit Decision

If cancellation during a grace period is permitted, verify the exact person, exact request, and that it is still within the allowed timeframe. Accessing via an old session should not silently cancel deletion intent if the user has not been notified and performed an appropriate confirmation action.

After cancellation, the system needs to recompute state from active policies. If the account is simultaneously disabled or has independent security restrictions, cancelling deletion must not automatically grant full access.

## 5. Access Paths Must Respect the Deleted State

### 5.1. Check Lifecycle at Permission Issuance and Usage Points

Blocking login in the UI is insufficient if mobile APIs, refresh tokens, or recovery endpoints still create access rights. The deleted state must be checked at relevant decision points.

OWASP recommends denying by default and validating permissions on every appropriate request, rather than relying on a single prior authentication. Applied here, valid authentication evidence must not bypass the target account's lifecycle conditions. [Source: OWASP, Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#validate-the-permissions-on-every-request).

| Access path | Required behavior when account is deleted |
| --- | --- |
| Password login | Do not issue normal usage sessions even if password matches |
| Passkey login | Do not grant permissions merely because cryptographic response is valid |
| Refresh token | Do not continue issuing access rights for a terminated account |
| Old sessions and access tokens | Blocked according to designed state-enforcement and revocation mechanisms |
| Old recovery links or codes | Must not replace authenticators and then reactivate the account |
| API keys and permissions issued to the account | Handled within account termination scope; do not overlook non-browser paths |
| Support or admin tools | Perform only separately authorized actions; no unconditional reactivation button |

Operations for administering deletion, reporting, or handling a separate restoration request may carry different authority. They should not use a normal session of the deleted account as if the account were still active.

### 5.2. Sessions Do Not Vanish Automatically When One Data Row Changes State

If APIs check only the signature and expiration of an access token, already-issued tokens may continue to be accepted even though the account changed state in another service.

The design needs an appropriate enforcement mechanism, such as state checks, security versions, or revocation mechanisms respected by access points. If the process has latency, the product contract must accurately reflect real guarantees and risk-mitigation measures during the transition window.

Do not claim "the account has ceased all access" immediately upon sending a message asking services to revoke sessions. Access-blocking obligations must be confirmed according to the chosen enforcement model.

### 5.3. Background Jobs Are Also a Permission-Using Path

Data export jobs, webhook senders, report generators, or message processors may run after deletion time. Define which jobs must stop and which continue solely to complete deletion administration obligations.

Workers should not continue using an old permission snapshot without checking new state when actions remain sensitive. Previously issued data-download links should also be reviewed within the access-termination scope.

## 6. Old Recovery Tokens and Concurrent Updates

### 6.1. A Previously Valid Token May No Longer Be Usable

Suppose a password reset token is issued while an account is active. Afterward, a deletion request completes. The token still being valid in terms of time does not mean it can still be used to change the password or open a session.

At token-usage time, the backend must verify the target account, purpose, current state, recovery grant validity, and related conditions. Do not check only the token string's signature or expiration timestamp.

A conceptual rule for an ordinary password reset flow could be:

```text
Within a concurrency-controlled update scope:
    read authoritative account state and recovery grant
    require account is not in DELETED state
    require lifecycle permits the exact type of reset being performed
    require token binds to the right account_id and purpose
    require token is unexpired, unused, and unrevoked
    require relevant version still matches if design uses versioning
    consume single-use grant and persist allowed change consistently
    do not automatically write account_lifecycle = ACTIVE
```

This is a behavioral specification, not complete implementation code. Locking, conditional updates, or transactions must ensure deletion and authenticator replacement cannot both pass stale checks.

### 6.2. Outcomes Must Have a Consistent Ordering

If the password change is written first, subsequent deletion must still terminate access and related recovery grants. If deletion takes effect first, a subsequent ordinary password change must be rejected.

A dangerous bug is when both operations read `ACTIVE`, and then one writes `DELETED` while the other overwrites the entire old record back to `ACTIVE`. Restrict updated fields and check lifecycle conditions at write time, not only at initial read time.

In distributed systems, a local transaction does not by itself resolve other APIs using stale caches. Combine state-change consistency with permission-enforcement mechanisms across relevant services.

## 7. Restoring a Deleted Account, If Supported by the Product

### 7.1. This Is a Distinct Operation Type

Restoring a deleted account should not be a side effect of resetting a password. It requires an explicit-purpose request, restoration eligibility checks, and authority for the state transition.

Conditions may include:

- The product actually permits restoring this account type.
- The request is still within the published window, if any.
- Necessary data still exists and may be used for restoration purposes under policy.
- Sufficient evidence links the requester to the right account and permission to request restoration.
- No administrative decision or independent restriction prevents the account from operating.
- Steps to re-establish authenticators and access rights follow current policy.

Having complete data does not replace the remaining conditions. Verifying the subject also does not make a policy-prohibited restoration permissible.

### 7.2. Do Not Mechanically Restore Old Secrets and Permissions

A permitted restoration flow must evaluate which authenticators were revoked, show signs of compromise, or no longer meet requirements. Never automatically revive old sessions, recovery tokens, and API keys merely because the account returns to a usable state.

Likewise, admin roles, memberships, and delegated permissions must be evaluated against current state. Someone who held permissions last month might no longer be granted them by the organization today.

If a new password, MFA, or passkey needs to be attached, grant a narrowly scoped setup capability. Open usage sessions only once the corresponding authentication and authorization requirements are met.

### 7.3. Do Not Promise Restoring What No Longer Exists

An account may retain minimal info to identify the deletion event yet lack the data required to reconstruct the prior experience. The system must state those limits clearly.

If an account is no longer eligible for restoration, a new registration—if permitted—is a new account relationship. Never use re-registration as a pretext to silently attach the old account's data or permissions to whoever currently holds the same contact address.

## 8. Reusing Emails, Identifiers, and Federated Login

### 8.1. Same Email Does Not Mean Same Account

Suppose an old account with `account_id=U-410` was deleted. Later, the service permits a new registration with the same email and assigns `account_id=U-963`.

These two IDs must represent two distinct account relationships. Old tokens of U-410 must not work for U-963; old data and permissions must not automatically carry over to the new account merely because the email string matches.

In SCIM, RFC 7643 specifies that the `id` attribute must be stable and not reassigned to another resource. This is a standardized example of separating resource identifiers from attributes that may be reused. [Source: RFC 7643, Common Attributes](https://www.rfc-editor.org/rfc/rfc7643.html#section-3.1).

Whether a service allows reusing emails or usernames is a separate policy. Whichever approach is chosen, never reuse account identifiers in a way that causes old tokens, links, or jobs to affect the new subject by mistake.

### 8.2. Federated Login Does Not Automatically Override Deletion

Users may remain able to sign in at an external identity provider while the application account has been deleted. Authentication at the provider proves an identity event; it does not automatically reactivate the old application account.

Define auto-provisioning behavior on federated login: reject, create a new account per policy, or route to an allowed workflow. Never automatically erase account-termination records and reattach all old permissions.

Similarly, a late-arriving identity sync message should not revive a deleted resource without an appropriate re-provisioning decision. Identifier mapping and event ordering must be controlled within the integration context.

## 9. Retained Data, Backups, and Tombstone Records

### 9.1. Remaining Data Needs Purpose and Scope

After terminating usage rights, the system may still hold operational records, data-cleanup metadata, or data shared with other subjects. Classify and handle them per policy rather than blindly deleting every related row or retaining indefinitely for support convenience.

Deleting a member account also does not implicitly delete entire workspaces, shared data, or other people's accounts. Permission and responsibility models for those resources must be defined separately.

Do not assume replacing a name with a pseudonym or hashing an email removes all ability to link to a person. Linkability also depends on other data and context the system retains.

### 9.2. A Terminated Account Record Is Not an Active Account

A minimal record of a deleted account, often called a *tombstone* in some designs, can help prevent replaying old events or misusing identifiers. It should not contain full secrets and profile data merely as a substitute for data cleanup.

The data scope and retention duration of this trace must be defined for accepted purposes. Needing to prevent account resurrection does not require keeping the user's full identity and sensitive data.

### 9.3. Backup Restoration Must Not Unintentionally Reverse Deletion

A backup created prior to deletion may contain the account in an active state. If using that backup to recover the system, there must be a mechanism to reapply account-termination decisions and related permission states before opening access.

Otherwise, infrastructure recovery workflows could accidentally make deleted accounts, old sessions, or old recovery info reappear as valid.

Data remaining in backups is also not a user account restoration feature. Backup access rights, usage purposes, and copy lifecycles must be managed separately.

## 10. Example: Old Token, Account Deletion, and Re-Registration

Suppose a service allows new registrations using a previously used email, yet does not allow the forgot-password flow to restore deleted accounts.

| Step | Event | Outcome to guarantee |
| --- | --- | --- |
| 1 | Account U-410 is active, issued password reset token R-12 | Token is bound to U-410 and the right purpose |
| 2 | A valid deletion decision completes | U-410 ceases use; related access and recovery rights are handled |
| 3 | Holder of R-12 opens link before token string expires | Backend rejects ordinary recovery because account state and permissions changed |
| 4 | A new account U-963 is created using the same email | Inherits no data, roles, or secrets from U-410 |
| 5 | Cleanup job for U-410 is redelivered | Affects only U-410's scope; does not look up by email and delete U-963's data |
| 6 | An old login or sync event for U-410 arrives late | Does not automatically reactivate U-410 and does not bind it to U-963 |

The example contains two symmetrical risk groups. One side is reviving an old account via old evidence or events. The other is letting old deletion jobs affect a new account because email was used as the lookup key instead of an appropriate internal identifier.

If an authorized deleted-account restoration workflow exists, the requester must go through that workflow. Do not change step 3's outcome to "set password and reactivate" just to reduce screens or processing steps.

## 11. Messaging and Conditions to Preserve in the Specification

### 11.1. Responses Based on Need-to-Know

Before verifying an appropriate context, recovery forms should avoid revealing whether an address ever had an account, was deleted, or was never registered. Public messages can remain uniform while the backend stores specific handling reasons.

In an authorized viewing context, distinguish: pending deletion request, account ceased use, data currently being purged, whether restoration is eligible, and which data cannot be recovered. Never say "all data deleted" when only a lifecycle state was set.

Operational logs should record internal identifiers, decisions and state versions, cleanup scope, revocation outcomes, and remaining tasks. Do not put tokens, passwords, or unnecessary sensitive data into logs to prove deletion occurred.

### 11.2. Behavioral Properties

| Scenario | Property to guarantee |
| --- | --- |
| Account deleted yet still has technically valid password or passkey | Do not grant ordinary usage permissions |
| Recovery token issued before deletion decision | Do not use token to reactivate account via ordinary flows |
| Deletion and authenticator reset happen concurrently | Consistent ordering and update conditions; do not overwrite lifecycle with stale data |
| Data cleanup partially fails | Account remains blocked by lifecycle; cleanup work tracked separately |
| Deletion request cancelled within allowed grace period | Does not automatically clear independent restrictions or disabled decisions |
| New registration with old email if policy permits | New account identifier and relationship kept separate; inherits no old rights |
| Old job or message reprocessed | Does not revive old account or mis-target new account |
| Infrastructure restored from backup | Does not unintentionally reopen terminated accounts and rights |
| Support staff wants to restore | Has separate operation, authority, and criteria; not just resetting password |

The deleted state must be treated as a lifecycle decision impacting access rights. Having remaining data, still receiving emails, or still holding authenticators does not automatically grant permission to return to the account. When restoration capability exists, that capability must be modeled separately and re-issue only permissions permitted by current policy.
