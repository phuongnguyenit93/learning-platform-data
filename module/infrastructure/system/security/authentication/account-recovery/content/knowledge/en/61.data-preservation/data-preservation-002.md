# Preserving authorization data during account recovery

## 1. Recovering authentication does not mean re-granting all permissions

A user loses a phone containing MFA, yet remains a member of the organization, still owns documents, and still holds previously granted permissions. If the recovery process deletes the account and recreates it, authorization links can be lost. Conversely, if recovery copies all permissions from an old snapshot, it can resurrect administrative privileges that were revoked.

**Preserving authorization data** means protecting the integrity, subject associations, and history of the data that determines who can do what on which resources throughout the account recovery process. The goal is to change the identity-proofing method without accidentally losing, misassigning, or expanding access rights.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, this ties into secure recovery when a user loses a password, MFA, passkey, or authentication device. Identity verification, risk assessment, single-use tokens, and session control must integrate with authorization: proving account ownership does not automatically prove that every permission in an old copy is still valid.

Three questions must be separated:

1. **Authentication:** who is proving control over the account?
2. **Authorization:** which actions is that principal currently permitted to perform?
3. **Recovery restriction:** during and after recovery, what additional restrictions apply?

Keeping authorization data intact does not mean bypassing recovery restrictions, pausing permission expiration clocks, or restoring every permission that ever existed.

## 2. What does authorization data include?

Authorization typically lives in more places than a single `role` column in a users table.

| Data group | Examples | What needs to be preserved |
| --- | --- | --- |
| Membership | Tenant, organization, or workspace member | Correct subject, correct scope, state, and duration |
| Role binding | Editor of workspace A, approver of project B | Role bound to the right resource and grant conditions |
| Direct permissions | Read access to a specific document | Subject, resource, action, and grant validity |
| Ownership | Owner of a document, repository, or configuration | Do not transfer owner due to email or credential change |
| ABAC attributes/conditions | Department, sensitivity level, device requirement | Authoritative source and policy version |
| Entitlement | Plan-based features or usage rights | Current state from the corresponding business source |
| Restrictions and revocations | Account suspension, deny, revoked permissions | Must not lose effect due to password reset or factor replacement |
| Delegation and temporary grants | Delegated rights, temporary elevation | Grantor, scope, and original expiration time |
| Decision trail | Grantor, reason, version, and timestamp | Traceability and reconciliation after an incident |

Some data is merely a derived representation: roles embedded in an access token, a permission cache, or a search replica. They are not necessarily the authoritative source. Preserving them by keeping all old tokens alive can preserve revoked permissions.

Before designing recovery, you must know which service is authoritative for each group. For example, membership is managed by the organization service; entitlement is determined by subscription logic; a cache in the sign-in service has no authority to write back and restore those sources.

## 3. Keeping the subject stable while changing credentials

A key principle is preserving the stable internal identifier of the principal, such as `principalId` or `accountId`, and replacing the credentials attached to that principal. Do not use email as the sole key to reconnect all permissions after recovery.

For example:

```text
principalId = principal_482
  ├── membership: tenant_A / ACTIVE
  ├── role: project_17 / EDITOR
  ├── ownership: document_901
  └── authentication:
        password credential: replaced
        MFA factor: re-enrolled
```

If a user's email changes from `old@example.test` to `new@example.test`, the document owner remains `principal_482`. Changing a contact address does not create a new principal, nor does it transfer permissions to another account using the same email string.

Error-prone practices include:

- Deleting the old user, creating a new user, and hoping links automatically match back up.
- Finding all resources by email and updating the owner after a password reset.
- Changing `principalId` when switching sign-in providers without a dedicated identity-linking workflow.
- Copying roles to a new account simply because the requester knows information about the old account.

If merging, transferring, or recreating an internal identity is genuinely needed, that is a change with a different scope from routine credential recovery. It requires a dedicated workflow to verify principals, resolve permission conflicts, and record the transfer of rights. Do not hide that change behind a "Reset MFA" button.

## 4. Preservation invariants

A design can establish the following invariants:

1. Recovery does not automatically add roles, memberships, ownership, or entitlements.
2. Recovery does not resurrect revoked grants or extend expired grants.
3. Resources continue to reference the verified internal principal.
4. Existing denies, suspensions, and security holds are not cleared merely because credentials changed.
5. Any recovery restrictions are explicitly represented and enforced across all relevant access paths.
6. Roles and permissions remain subject to current policy, even if policy changes during recovery.
7. The history of grants, revocations, and permission changes is retained to explain decisions.

These invariants do not mean authorization data must be completely immutable while recovery is in progress. Administrators may legitimately revoke permissions, the subscription service may update entitlements, and temporary grants may expire. Recovery must respect those changes instead of restoring the state from when the case was opened.

A concrete requirement must answer: which fields is this recovery allowed to write? Typically it only changes credentials, authentication version, case state, and a policy-permitted temporary restriction. Role, ACL, ownership, and membership tables should not be part of a broad update command sent by the client.

## 5. Authoritative sources, snapshots, and derived data

A pre-recovery snapshot is useful for reconciliation and investigation, but it is not an unconditional restore command.

For example:

```text
T0: User has EDITOR role and temporary ADMIN, ADMIN expires at T3.
T1: Recovery starts, snapshot taken.
T2: Administrator revokes EDITOR due to duty change.
T3: Temporary ADMIN expires.
T4: Recovery completes.
```

If the T1 snapshot is copied back at T4, both the revoked role and the expired role can be resurrected. True preservation means keeping the authoritative source and history at T4, not forcing the system back to T1.

It helps to classify:

- **Authoritative source:** role bindings, memberships, or policies maintained by the authoritative service.
- **Reconciliation evidence:** snapshots, audit events, versions, and digests used to verify changes.
- **Derived data:** token claims, permission caches, or indexes that may need invalidation and rebuilding.

Snapshots must be protected from tampering and unauthorized access. If digests are used, a digest helps detect data discrepancies, but does not prove the snapshot is clean or authorized to be applied. A signed snapshot could still contain permissions added by an attacker before it was taken.

Do not write entire ACLs or sensitive resource lists into routine support tickets. Snapshot references and revisions can be stored in an access-controlled store, allowing only authorized personnel to inspect details when needed.

## 6. Authorization during recovery: keep data, restrict execution

An account can keep its roles while temporarily blocked from sensitive actions during recovery. A clean approach is to use a separate restriction layer, rather than deleting roles and trying to remember to re-grant them.

For example:

```yaml
principalId: principal_482
recoveryState: RESTRICTED
restrictionReference: recovery_case_25
blockedBusinessActions: true
allowedRecoveryCapabilities:
  - factor:replacement:enroll
  - recovery:status:read
```

The structure above merely illustrates authoritative server-side state. The client must not declare its own capability list or turn off `blockedBusinessActions`.

In this design, a decision to allow a business action must simultaneously satisfy:

```text
correct principal and tenant
AND account is active
AND no security hold blocks the action
AND authentication session is valid
AND current authorization policy allows
AND recovery restriction allows
```

These are required conditions of the illustrative design, not an assumption that every off-the-shelf policy engine follows a "deny always wins" rule. If an engine combines allow/deny differently, the application must place the mandatory gates in the right places and enforce them on every access path.

A recovery session should be a restricted-scope principal or session context, not a regular application session carrying all roles. Someone enrolling a new MFA factor must not be permitted to export data or approve transactions simply because old roles remain in the database.

When recovery completes, lifting the restriction must check specific conditions. It does not clear other security holds, does not extend temporary permissions, and does not replace separate decisions by an organization administrator.

## 7. Keeping authentication version and authorization version separate

Changing a password or factor modifies authentication state. Adding a role or revoking an ACL modifies authorization state. The two types of changes are related but not identical.

A model might use:

```text
authenticationEpoch: incremented when old authentication sessions must be invalidated
authorizationVersion: incremented when relevant roles, grants, or restrictions change
policyVersion: policy version used to make decisions
```

Not every system needs these exact three fields. The key idea is that verifiers must be able to detect stale sessions and stale permission data in a manner consistent with the architecture.

For example, an access token carrying the `ADMIN` role issued before the role was revoked should not continue to be accepted merely because its signature is still valid. Introspection, version checks, invalidatable caches, or another suitable token design can be used. Incrementing a version in the database has no effect if the resource service never checks it.

After recovery, old refresh tokens, trusted device sessions, and machine credentials must be handled according to risk policy. Revoking tokens does not delete role-binding data. Issuing new tokens must not blindly copy role claims from old tokens; permissions must be re-evaluated from the current source.

Permission caches must be keyed with sufficient scope—such as principal, tenant, resource, relevant revision, and policy version. A cache keyed only by `userId` can return permissions from one tenant for a request belonging to another tenant.

## 8. Java example: an authorization gate that does not resurrect stale permissions

The following example is for regular business APIs. It shows that the session and permission snapshot must match current state, while a recovery restriction can block actions without deleting roles. Recovery APIs need a dedicated capability gate and must not bypass checks simply to reuse this function.

Required IDs are assumed to be checked non-null. `PrincipalState` and `PermissionDecision` must be fetched by the server from authoritative sources and the policy evaluator for the exact request, not mapped from client-supplied fields.

```java
import java.util.Objects;

public final class AuthorizationPreservationGuard {
    public record SessionContext(
            String principalId,
            String tenantId,
            long authenticationEpoch,
            long authorizationVersion,
            boolean recoveryOnly) {}

    public record PrincipalState(
            String principalId,
            String tenantId,
            long authenticationEpoch,
            long authorizationVersion,
            boolean active,
            boolean businessSecurityHold,
            boolean recoveryRestricted) {}

    public record Resource(String id, String tenantId) {}

    public record PermissionDecision(
            String principalId,
            String tenantId,
            String resourceId,
            String action,
            long evaluatedAuthorizationVersion,
            boolean allowed) {}

    public record Result(boolean allowed, String reason) {}

    public static Result authorizeBusinessAction(
            SessionContext session,
            PrincipalState current,
            Resource resource,
            String action,
            PermissionDecision permission) {
        Objects.requireNonNull(session);
        Objects.requireNonNull(current);
        Objects.requireNonNull(resource);
        Objects.requireNonNull(action);
        Objects.requireNonNull(permission);

        if (!session.principalId().equals(current.principalId())
                || !session.tenantId().equals(current.tenantId())
                || !current.tenantId().equals(resource.tenantId())) {
            return new Result(false, "PRINCIPAL_OR_TENANT_MISMATCH");
        }
        if (!current.active() || current.businessSecurityHold()) {
            return new Result(false, "ACCOUNT_RESTRICTED");
        }
        if (session.authenticationEpoch() != current.authenticationEpoch()) {
            return new Result(false, "REAUTHENTICATION_REQUIRED");
        }
        if (session.recoveryOnly() || current.recoveryRestricted()) {
            return new Result(false, "RECOVERY_CAPABILITY_ONLY");
        }
        if (session.authorizationVersion() != current.authorizationVersion()
                || permission.evaluatedAuthorizationVersion()
                        != current.authorizationVersion()) {
            return new Result(false, "AUTHORIZATION_REFRESH_REQUIRED");
        }
        boolean decisionMatchesRequest =
                current.principalId().equals(permission.principalId())
                && current.tenantId().equals(permission.tenantId())
                && resource.id().equals(permission.resourceId())
                && action.equals(permission.action());
        if (!decisionMatchesRequest || !permission.allowed()) {
            return new Result(false, "PERMISSION_DENIED");
        }
        return new Result(true, "CURRENT_POLICY_ALLOWED");
    }
}
```

The example uses a strict choice: a session carrying a stale authorization version is required to refresh instead of continuing to use stale claims. Another architecture may evaluate permissions directly per request without placing a version in the session; in that case it must still ensure stale permission results are not used.

`authorizationVersion` in the example must change whenever any data source affecting the decision changes, or be replaced by an equivalent revision mechanism. If a global policy changes without the version reflecting it, a simple numeric comparison will not detect that change.

A pure function also does not resolve races between the check and the business side effect. For sensitive operations such as transferring ownership, the service must protect the relevant revision or state at execution time rather than relying indefinitely on an old allow decision.

## 9. Write scope of a recovery transaction

A simple way to avoid losing authorization data is to prevent the recovery flow from writing it outside defined exceptions. A transaction completing credential recovery can be organized as follows:

```text
BEGIN TRANSACTION
  confirm recovery case, principal, and valid capability
  verify evidence and validated new factor
  check security holds and current completion preconditions
  consume completion capability exactly once
  update authorized credentials
  increment authentication epoch if required by policy
  update recovery restriction within permitted scope
  write audit and outbox
COMMIT
```

There is no "delete all roles then copy snapshot back" step. Memberships and grants continue to be managed by authoritative authorization workflows. If changing a recovery restriction alters effective permissions, it must trigger the appropriate version or invalidation mechanism.

Entities and DTOs should clearly separate editable fields. A password reset request should not include `roles`, a new `ownerId`, `tenantId`, or `isAdmin`. Sharing a `saveUser()` function with a client-supplied object makes authorization fields easy to overwrite or expose to mass assignment.

At the storage layer, tables can be separated or service account permissions restricted so the recovery service cannot directly modify role bindings. However, physical separation does not replace logic checks: an internal API with broad privileges can still be called improperly if scope and intent are not validated.

If the authorization source lives in another service, recovery should not call an API to overwrite-sync the entire user from an old copy. Emit only a meaningful event such as "credential recovery completed" and let the authoritative service decide the effects within its own scope.

## 10. Concurrency with legitimate permission changes

While a user is recovering their account, an administrator may move them to another project or revoke a membership. You cannot assume all data remains static from case open to completion.

Two principles must be maintained together:

- Recovery does not lose legitimate authorization changes occurring concurrently.
- Recovery does not complete based on security conditions that changed in a way that makes the outcome no longer permitted.

For example, revoking an `EDITOR` role might not block a user from completing recovery to log in with their remaining permissions. Conversely, a security hold due to suspected compromise may need to block completion. The system must distinguish routine permission changes from mandatory gate conditions.

Optimistic locking, version fences, or locks on related state can be used. Writers must adhere to the same consistency model; locking a recovery record does not prevent another service from modifying account protection state if that service does not participate in the control mechanism.

If recording authorization fingerprints before and after recovery, a difference does not automatically indicate an error. You must inspect revisions and legitimate change events between the two points. A comparison that forces both snapshots to be identical can inadvertently lead to copying data backward and erasing valid changes.

In distributed systems, an outbox and idempotent consumers can be used to propagate epoch changes or invalidations. When a component has not yet updated, sensitive access paths need design-time effective-state checks. Do not mark everything safe merely because a message has been enqueued.

## 11. When authorization data is suspected of unauthorized modification

Preservation does not mean continuing to trust every existing grant. If an attacker previously added an administrative role or changed an owner, you must both preserve evidence and re-establish valid state.

A structured approach:

1. Apply appropriate restrictions to prevent further modifications and sensitive access from causing harm.
2. Preserve current state evidence, grant history, and relevant versions in a protected store.
3. Determine the suspected time window and the authoritative source for each permission.
4. Reconcile a verified baseline with current state and legitimate changes in the interval.
5. Produce a specific remediation proposal with accountable owners and approval per policy.
6. Apply authorization fixes through a separate workflow, while revoking related sessions or tokens.

Do not pick a snapshot "before the user reported losing their phone" and assume it is clean. The time the user noticed the loss does not necessarily match when the compromise began.

Do not apply a simple union or intersection across all permission types either. Taking a union can restore dangerous grants; taking an intersection can drop legitimate rights or mishandle denies and ABAC conditions. Reconciliation must understand the semantics of each binding type and authoritative decisions.

If a newly added permission of unknown origin is found, its use may be temporarily blocked per policy during evaluation. Removal, restoration, or transfer of permissions must be explicitly recorded, rather than altering history as if the unauthorized event never happened.

## 12. Ownership, temporary rights, and entitlements needing special attention

### Resource ownership

Ownership is often a long-lived association and may carry higher privileges than ordinary roles. Credential recovery must not automatically transfer ownership to a support agent, a new email address, or a replacement account. If a resource's owner is a recreated principal, an authoritative link-remediation workflow is required rather than matching by display name.

### Temporary rights and delegation

Time-bound grants must retain their original expiration timestamp. Do not recalculate `expiresAt = recovery completion time + old duration`, as that extends the grant. Delegation must also retain grantor, grantee, scope, and revocation conditions.

### Business entitlements

Subscription-based rights or organization state must rely on the current source. A snapshot from when a user had a higher plan does not allow recovery to restore entitlements after the plan has legitimately changed.

### Privileged accounts

Recovering a credential is not necessarily sufficient to re-activate a sensitive administrative role. Policy may require fresh step-up authentication, approval, or temporary re-granting through an administrative workflow. These requirements should be explicit enforcement conditions, not dependent on whether the role happens to remain in an old token.

## 13. Audit, privacy, and explainability

A recovery record must show what changed and what remained governed by current authorization. Useful audit records may contain:

```text
recoveryCaseId, principalId, tenantScope
actorId, approverReferences, executionService
authenticationEpochBefore, authenticationEpochAfter
authorizationRevisionObserved, policyVersionObserved
credentialChangeReferences
recoveryRestrictionBefore, recoveryRestrictionAfter
securityHoldReferences
authorizationSnapshotReference, reconciliationReference
result, reasonCode, occurredAt, correlationId
```

Do not log recovery tokens, password hashes, MFA secrets, or full lists of sensitive permissions into general logs. Snapshot and revision references are usually more appropriate than replicating every ACL into observability systems with broad read access.

Actual authorization changes, if needed for incident remediation, must have separate events showing who authorized them and why. Do not log everything under a single "user recovered" label that erases the distinction between resetting a credential and modifying roles.

User notifications should describe the authentication change and remaining applicable restrictions at an appropriate level of detail. They do not need to list internal permission structures or resources the recipient is not yet permitted to view. Successful notification delivery itself does not prove authorization was preserved.

## 14. End-to-end scenario: losing MFA while permissions change

Mai has a fixed principal, is a member of workspace A, owns a document, and holds a temporary `APPROVER` role until the end of the day. Mai loses her MFA device, opens a recovery case, and is placed in business-access-restricted mode.

The system preserves her membership, ownership, and grant records. It allows the recovery session to execute the capabilities needed to enroll a new factor, while not treating this session as a full application session.

While the case is in progress, an administrator revokes Mai's edit permission on a project due to a role change. The temporary `APPROVER` role also expires on its original schedule. These changes are recorded at the authorization source and update the corresponding revision.

After evidence is accepted and the new factor is verified, recovery updates the credentials of that exact principal, handles old sessions, and lifts only the case's restriction if conditions are met. It does not copy roles from the snapshot taken when the case was opened.

When Mai logs back in, the document still belongs to Mai and valid membership remains. The revoked edit permission does not return; the expired temporary permission is not extended. If a separate security hold exists from the incident system, the hold continues to be enforced.

This is the right preservation outcome: no data links lost due to changing factors, no extra permissions granted by recovery, and no invalidation of legitimate authorization decisions made during the processing window.

## 15. Common design mistakes

| Mistake | Consequence | Design direction |
| --- | --- | --- |
| Deleting and recreating the user on MFA reset | Loss of ownership, grants, or membership | Keep principal stable, replace credentials |
| Copying permission snapshot on completion | Resurrecting revoked or expired permissions | Keep current authoritative source and reconcile changes |
| Deleting roles to enforce recovery restriction | Hard to restore accurately and easy to lose history | Use a separate restriction with clear removal conditions |
| Issuing new tokens from old token role claims | Retaining stale permissions | Re-evaluate permissions from current state |
| Using email to reconnect ownership | Misassigning resources when email changes or is reused | Use stable internal principal identifiers |
| Recovery automatically clears all security holds | Bypassing incident protection conditions | Lift only authorized restriction, keep other holds |
| Extending temporary grants from recovery time | Granting permissions longer than originally decided | Preserve original expiration and conditions |
| Incrementing version without verifier checking it | Stale sessions and caches remain valid | Enforce invalidation or true state checks |
| Letting recovery DTO modify role or tenant | Self-privilege escalation or cross-tenant bypass | Allowlist fields and separate write workflows |

Preserving authorization data during account recovery means keeping the right principal, authoritative source, scope, and history of access rights. Credentials can be replaced, sessions can be revoked, and restrictions can change, but those changes must carry their own distinct meaning and must not silently rewrite the user's permissions.
