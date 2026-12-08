# Delegated object access — Securely delegating object access

## 1. Granting access does not mean granting ownership

Suppose employee A owns an expense report and wants B to review and add comments for two days. B needs access to that exact report, yet should not thereby be able to view all of A's reports, change the payee, approve disbursement, or share it further with others.

**Delegated object access** is a mechanism that lets a principal perform a limited set of actions on an object they do not own, based on a system-recognized delegation.

A secure design must preserve two things:

- The object's ownership and accountability are not silently altered.
- The recipient receives only the exact permissions, on the exact object, under the exact conditions granted.

Merely passing A's `ownerId` to the backend or letting B operate under A's identity easily loses track of who actually performed the work and opens business privilege-escalation paths.

This lesson uses expense reports as a running example, focusing on per-object permissions, delegation authority sources, expiration, revocation, transactions, idempotency, and testing abuse paths for delegated permissions.

## 2. Distinguishing delegation from similar mechanisms

| Mechanism | Meaning | What it does not automatically provide |
| --- | --- | --- |
| Ownership | Relationship of owning or managing an object per business model | Does not implicitly bypass state conditions or separation of duties |
| Scoped role | Capability by duty, tenant, or organizational unit | Does not by itself grant permission on every object of that type |
| Object sharing or delegation | Narrow permission on an explicitly named object | Does not automatically change owner or permit re-sharing |
| Impersonation / acting-as | A principal working in another identity's context via a special mechanism | Must not lose the original actor or masquerade as an independent person |
| Service calling on behalf of user | Service executing a step on behalf of an identified principal | Service technical privileges do not replace user scope |
| Bearer access link | Anyone holding the secret in the link can use its contracted permissions | Does not prove the user is a specific recipient if the link is not identity-bound |

Examples in this lesson use grants bound to the authenticated recipient's identity. A guessed or leaked grant ID is insufficient for a third party to gain access.

Anonymous sharing links are a different model with separate accountability and revocation limits. Do not silently apply a bearer model to a feature described as sharing only with designated colleagues.

## 3. Running business model

Consider an expense report with:

```text
ExpenseReport = {
    tenant_id,
    report_id,
    owner_subject_id,
    owner_epoch,
    state,
    version
}
```

Possible actions include:

| Action | Meaning |
| --- | --- |
| `REPORT_READ` | Read fields of the report permitted by policy |
| `REPORT_COMMENT_ADD` | Add comments when state permits |
| `REPORT_ATTACHMENT_DOWNLOAD` | Download attachments belonging to the report under separate conditions |
| `REPORT_EDIT_FINANCIAL_DATA` | Edit financial data |
| `REPORT_SUBMIT` | Submit the report into the approval workflow |
| `REPORT_APPROVE` | Make an approval decision |
| `REPORT_DELEGATE_ACCESS` | Create object access permissions for others |
| `REPORT_TRANSFER_OWNERSHIP` | Change ownership relationship via a separate workflow |

The illustrative delegation policy only allows sharing read and comment-add access. Attachment download is a separate option if permitted. Editing financial data, submitting, approving, transferring ownership, and re-delegating are not included.

Even if A is the owner, A must not be able to grant B an action that the sharing feature does not permit delegating. Being able to read an object also does not imply permission to grant read access to others.

## 4. What must a delegation grant represent?

```text
ObjectDelegationGrant = {
    grant_id,
    tenant_id,
    resource_type,
    resource_id,
    owner_epoch,
    grantor_subject_id,
    grantee_subject_id,
    allowed_actions,
    not_before,
    not_after,
    lifecycle_state,
    version,
    parent_grant_id_if_supported,
    policy_revision
}
```

| Component | Protection goal |
| --- | --- |
| Explicitly typed tenant and object | Prevents using a grant from elsewhere or another resource type |
| Grantor | Traces authority source and checks ongoing authority to grant |
| Grantee | Prevents a third party from using a grant ID like a password |
| Action set | Prevents turning view access into edit, approve, or share rights |
| Time window | Restricts when the grant may be used |
| State and version | Supports revocation and controlled changes |
| `owner_epoch` | Invalidates old permissions when ownership changes per policy |
| Policy revision | Explains which rules were applied |

Grantor information must come from trusted identity and policy, not raw `grantorId` from the request. The recipient is resolved server-side into an authorized principal or membership, not just an unverified email string.

### 4.1. Single-object scope must hold

A grant on report R1 does not automatically apply to:

- Report R2 of the same owner.
- All reports in the same project.
- The owner's account.
- Related data that has its own access policy.

If sharing a set of objects or an entire project is required, define a dedicated scope type and explicit propagation rules. Never automatically expand from one report to every object sharing the same `owner_id`.

## 5. Grant usage conditions must be fully checked

In this lesson, a live-authority policy is chosen: the grantor must still hold sufficient authority for the delegated action at the time the grantee uses it.

A general predicate:

```text
usable(grant, actor, report, action, t) =
    actor is authenticated
    AND actor is the exact bound grantee
    AND actor remains an active permitted principal in the tenant
    AND grant.tenant_id == report.tenant_id == active_tenant
    AND grant.resource_type == EXPENSE_REPORT
    AND grant.resource_id == report.id
    AND grant.lifecycle_state == ACTIVE
    AND grant.not_before <= t < grant.not_after
    AND grant.owner_epoch == report.owner_epoch
    AND action in grant.allowed_actions
    AND action remains delegable under policy
    AND grantor still holds sufficient authority to grant that action on the report
    AND no mandatory prohibition or conflict applies
```

Beyond authority-source checks, the action must also be valid against current state and data. An unexpired comment grant does not permit adding comments after the report has locked commenting.

### 5.1. Explicitly choose live vs. snapshot policy

Not all systems use the same grantor policy:

| Policy | Meaning | Additional design requirements |
| --- | --- | --- |
| Live authority source | Grant depends on the grantor's current permissions | Checks, data freshness, and revocation behavior when source changes |
| Independent grant after issuance | Grant carries standalone authority until expiry or explicit revocation per contract | Rules on who may issue this type, scope, audit, and dedicated revocation |

Do not check the grantor's permissions at creation time and promise automatic revocation tied to the grantor if the usage path has no mechanism enforcing it.

This lesson's example uses the first policy. Any consistency limits with external IAM sources must be stated accurately; a transaction annotation does not automatically keep permissions synchronized instantaneously across two separate systems.

## 6. Creating a delegation: owners have limits too

Grant creation must verify:

1. The caller is permitted to grant access on that exact report.
2. The recipient belongs to a principal type and tenant allowed by policy.
3. Every requested action is within the delegable set.
4. The grantor holds the required authority source per policy, not merely view access.
5. The time window is valid and within permitted bounds.
6. Field limits, attachments, or extra conditions are explicitly specified.
7. No sharing prohibition or unmet approval requirement exists.
8. The grant, audit, and mandatory outbox write in the same local transaction.

An illustrative request:

```http
POST /expense-reports/report-123/access-delegations
Authorization: Bearer <access-token>
Idempotency-Key: 5c54910c-4d67-44be-b984-d2a973e37afe
Content-Type: application/json

{
  "granteeMembershipId": "member-456",
  "actions": ["REPORT_READ", "REPORT_COMMENT_ADD"],
  "notAfter": "2026-12-03T09:00:00Z",
  "expectedReportVersion": 18,
  "reason": "Requesting document review before submission"
}
```

The server determines the tenant, grantor, recorded timestamp, `owner_epoch`, and initial state. Client-proposed deadlines must be validated against policy; they are not authoritative on their own.

If the request asks for `REPORT_APPROVE` or `canRedelegate=true` when the contract does not support it, never silently grant extra permissions. Reject out-of-scope requests so the caller knows precisely what was not granted.

### 6.1. Do not use mass assignment for grants

Do not map JSON directly into an entity containing fields such as revocation state, grantor, tenant, parent grant, or owner epoch. Grant-creation DTOs should contain only user-proposed fields; the server derives security fields from authoritative sources.

## 7. Re-delegation does not exist by default

In the simple version of this example, the recipient cannot share further merely from receiving a grant. B having permission to read A's report does not mean B can create a grant for C.

If B holds an independent sharing authority recognized by policy, that source must be evaluated separately. Do not treat delegated read permission as proof of re-granting authority.

### 7.1. If delegation chains are supported

A chained design requires at least these conditions:

```text
child_actions is a subset of parent_actions
child_scope is no broader than parent_scope
child_validity_window lies within parent's allowed window
parent permits re-delegation
all required ancestor grants remain valid per contract
chain is acyclic and within supported depth
```

Revoking a parent must disable child permissions according to the chosen policy. Do not just mark the parent revoked while child-permission checks skip ancestors.

Do not let clients point `parentGrantId` to a grant they do not control or change the parent after creation to fabricate a valid chain.

Chains must preserve the actual actor, initiator, and required authority sources. Passing through multiple people or services does not turn a single transaction into two independent people if policy still considers the same principal responsible.

## 8. Real identity must be preserved when the grantee acts

If B adds a comment under A's grant, the record must show B as the author. Never assign `created_by=A` merely because A is the owner or grantor.

An event may preserve:

```text
actor_subject = B
grantor_subject = A
access_source = DELEGATION
grant_id = G
report_id = R
tenant_id = T
```

When a service calls on behalf of a user, the service principal and initiating principal may also be needed. Never use a generic `system` account that erases the entire accountability chain.

### 8.1. Protecting separation of duties

If a product version allows a grantee to edit financial data, history must record the actual editor and relevant accountability per policy. Never impersonate the owner to bypass maker–checker rules or shift liability onto the grantor.

Conversely, A granting access does not automatically mean every subsequent action by B is treated as executed by A. Policy must clearly define conflicting principals per business operation rather than guessing from an owner-name field.

Two accounts belonging to the same person also do not create two independent principals. Matching must rely on canonical identities or system-trusted identity links.

## 9. Checking child objects, fields, and secondary access paths

### 9.1. Attachments must truly belong to the shared report

Example endpoint:

```text
GET /expense-reports/R1/attachments/A1
```

Checking that the user can read R1 and then fetching A1 by global ID is insufficient. Verify that A1 belongs to R1, matches the tenant, and that the attachment download action is permitted under policy.

Swapping A1 for an attachment from R2 must never turn R1 permissions into R2 permissions.

### 9.2. Reading a record does not expose every related field

A report may reference payout accounts, HR details, or vendor data. Report read access only exposes data representations permitted by the sharing contract.

Do not return the entire entity with nested relationships and merely hide fields in the UI. Field filtering and related-data checks must occur server-side.

### 9.3. Search, export, and download links must also check permissions

Checking read access on the primary API is insufficient if search endpoints, export endpoints, or URL-signing services use a weaker model.

A time-limited download URL may allow continued access until expiration under its mechanism's contract. If immediate revocation is required, the download path itself must enforce it; do not promise early revocation solely by updating a database grant if issued URLs continue working independently.

## 10. Java example: using a grant to add a comment

### 10.1. Assumptions and synchronization order

This example uses Spring transactions and local storage for reports, grants, memberships, required permissions, audits, and outbox.

To enforce the live-authority policy:

- The usage path acquires a tenant authorization decision guard before reading the local permission snapshot.
- Membership or source-permission changes use a compatible locking protocol so protected data does not change between check and commit.
- After the decision guard, operations lock the report and then the grant in a fixed order.
- Grant creation, revocation, ownership transfer, and related state transitions follow the corresponding protocol.
- Never call external IAM or external services while holding this transaction.

The guard can be designed using read/write locks or an appropriate versioning mechanism. The example does not mandate the exact same lock type for every read, but alternative mechanisms must clearly define the authorization point and guarantee consistency.

### 10.2. Illustrative service

Repositories, policies, and types must be implemented. Constructor injection is omitted; this is not a complete runnable standalone application.

```java
@Service
public class DelegatedReportCommentService {
    private final AuthorizationDecisionGuard authorizationGuard;
    private final AuthorizationSnapshotRepository authorizationSnapshots;
    private final ExpenseReportRepository reports;
    private final ObjectDelegationRepository delegations;
    private final ReportCommentRepository comments;
    private final DelegatedAccessPolicy policy;
    private final DatabaseTimeSource databaseTime;
    private final IdempotencyRepository idempotency;
    private final WorkflowAuditRepository audits;
    private final OutboxRepository outbox;
    private final CommandFingerprint fingerprints;

    @Transactional(rollbackFor = Exception.class)
    public CommentReceipt addComment(
            VerifiedActor actor,
            AddDelegatedReportCommentCommand command) {

        actor.requireAuthenticated();
        command.validateSyntaxAndLimits();

        authorizationGuard.lockForDecision(actor.tenantId());

        ExpenseReport report = reports.lockForUpdate(
                actor.tenantId(), command.reportId())
            .orElseThrow(ReportNotFoundException::new);

        ObjectDelegationGrant grant = delegations.lockForUse(
                actor.tenantId(), command.grantId(),
                ResourceType.EXPENSE_REPORT, report.id())
            .orElseThrow(DelegationNotFoundException::new);

        AuthorizationSnapshot authorization =
                authorizationSnapshots.loadUnderDecisionGuard(
                        actor.tenantId());
        authorization.requireValidAndComplete();

        Instant checkedAt = databaseTime.currentInstant();

        // Covers exact grantee, tenant, object, action,
        // validity window, owner epoch, and grantor's current source authority.
        DelegationDecision decision = policy.requireDelegatedAuthority(
                actor, report, grant,
                BusinessAction.REPORT_COMMENT_ADD,
                authorization, checkedAt);

        CommandScope keyScope = new CommandScope(
                actor.tenantId(), report.id(),
                actor.canonicalSubjectId(),
                "ADD_REPORT_COMMENT", command.idempotencyKey());
        String fingerprint = fingerprints.forDelegatedComment(command);

        var previous = idempotency.find(keyScope);
        if (previous.isPresent()) {
            if (!previous.get().fingerprint().equals(fingerprint)) {
                throw new IdempotencyConflictException();
            }
            return previous.get().receipt();
        }

        // State guard applies to the new comment insertion.
        report.requireCommentsOpen(command.expectedReportVersion());

        UUID commentId = UUID.randomUUID();
        comments.insert(
                commentId, actor.tenantId(), report.id(),
                actor.canonicalSubjectId(), command.commentText(),
                grant.id(), checkedAt);

        int changed = reports.noteCommentAdded(
                actor.tenantId(), report.id(), report.version(),
                report.ownerEpoch(), checkedAt);
        if (changed != 1) {
            throw new ConcurrentReportChangeException();
        }

        audits.appendDelegatedCommentAdded(
                actor, report, grant, decision, commentId);
        outbox.appendReportCommentAdded(
                UUID.randomUUID(), actor.tenantId(),
                report.id(), commentId);

        CommentReceipt receipt = new CommentReceipt(
                commentId, report.id(), report.version() + 1);
        idempotency.insert(keyScope, fingerprint, receipt);
        return receipt;
    }
}
```

`final` dependencies must be initialized via constructor. With typical Spring proxy-based transactions, calls must go through a managed bean and repositories must participate in the example's transaction manager.

`lockForUse()` must genuinely bind tenant, grant ID, resource type, and report ID—not merely by method name. Policy verifies the grantee from authenticated identity; the grant ID does not replace authentication.

`noteCommentAdded()` must conditionally update on version, owner epoch, and permitted state while incrementing the version. If writing mandatory audit or outbox fails, the transaction must roll back both the comment and the report update.

### 10.3. Retry contract of the example

The example checks the current grant before returning a prior receipt. If the grant was revoked or expired and no separate mechanism grants receipt-read access, retries are denied; any previously committed comment remains stored and is not re-executed.

This is an intentional contract choice. A system may offer a command-status endpoint with separate permissions, without turning an idempotency key into a standalone access credential.

While the grant remains usable, the same key and content return the saved receipt before the new-write version guard. The fingerprint must bind the report, grant used, comment content, and intent-defining fields per the API contract.

Changing the key may legitimately create a new comment. If business rules require deduplication by a specific intent, add an explicit constraint for that intent; idempotency does not automatically treat identical text as the same intent.

## 11. Grant revocation and races with in-flight actions

### 11.1. Who may revoke?

Revocation may be allowed for the grantor who still holds sufficient authority, the owner, or an authorized access-administration role. Revocation permissions must be checked on the exact object and tenant.

The grantee may be allowed to decline or stop using their own grant via a separate action. That does not grant permission to revoke someone else's grant.

An illustrative update:

```sql
UPDATE report_delegation
SET lifecycle_state = 'REVOKED',
    revoked_by_subject_id = :actorSubjectId,
    revoked_at = :checkedAt,
    version = version + 1
WHERE tenant_id = :tenantId
  AND report_id = :reportId
  AND id = :grantId
  AND lifecycle_state = 'ACTIVE';
```

The SQL only illustrates the lifecycle transition. Permission checks, lock ordering, mandatory audits, and outbox writes must still occur in the appropriate transaction. Parameters must be bound via the data access layer.

### 11.2. Choose a clear serialization point

If both comment-addition and revocation lock the report and then the grant:

| Valid ordering | Outcome |
| --- | --- |
| Comment is accepted and committed first | Comment exists with valid grant evidence at the gate; revocation blocks new uses |
| Revocation commits first | Subsequent comment attempts cannot use the revoked grant |

Do not require revocation to retroactively erase already valid actions unless another business workflow is specifically designed to reverse them.

For read responses already accepted before revocation, data may already be in transit. Revoking permission does not make the recipient forget viewed data or recall previously downloaded files.

### 11.3. Do not confuse worker state with business outcome

If a delegated action triggers external side effects, cancelling a task or losing a lease does not prove the side effect stopped. Durable commands, effect identifiers, idempotency, and reconciliation are required.

Whether a grant expiring after command acceptance affects that command depends on the chosen contract. Separate permission to accept new actions from execution of already accepted work, avoiding duplicate side effects when retrying execution.

## 12. Expiration, source-permission changes, and ownership transfer

### 12.1. Expiration does not depend on a scheduler

The grant usage path must check the `[not_before, not_after)` interval directly. A background job that has not yet marked `EXPIRED` must not keep access alive past the deadline.

At exactly `not_after`, the grant expires under the half-open convention. The gate timestamp must come from an appropriate server time source after any lock waits, not from a client-supplied timestamp.

### 12.2. Source permissions revoked

Under this lesson's live-authority policy, once the grantor loses the necessary authority, the grant is no longer eligible for use. Aggregated status may be recorded asynchronously, but enforcement relies on gate-time source checks and published consistency mechanisms.

If the authority source lives in an external IAM system synced periodically, state that lag accurately. Stale caches or tokens do not automatically support immediate revocation.

### 12.3. Ownership transfer

Example:

```text
Before transfer: owner=A, owner_epoch=7.
After transfer:  owner=C, owner_epoch=8.
Old grant G:     owner_epoch=7.
```

Old grant G does not automatically remain valid under owner C. If C wants to continue sharing, issue a new decision per policy rather than reviving old permissions.

Epochs increase monotonically. Never reset the epoch when a record returns to a former owner, because stale requests or tokens could match again.

Same-tenant ownership transfer differs from tenant transfer. Never use sharing features to silently alter `tenant_id` or move an object into another administrative domain.

### 12.4. Copying an object

A copy has its own identity and ownership relationships. Do not copy all grants from the original by default. If the product wants to retain certain permissions, model and check that as a new grant-creation action tailored to the target object.

## 13. Self-contained tokens, server-stored grants, and caches

### 13.1. Server-stored grants

The execution path can look up the current grant by ID and verify actor, object, time, and authority source. This supports decisions against current state, while still requiring consistency with caches and concurrent mutations.

### 13.2. Self-contained tokens or capabilities

If a signed token carries access rights, protect at least the meaningful components: tenant, object, action, recipient (if identity-bound), expiration, owner epoch, and reference to the grant or authority source per design.

A valid signature does not prove the grant has not been revoked. Without status checks or a revocation mechanism, tokens can remain usable until expiration per their contract.

Do not use a bearer token and describe it as restricted to a single authenticated user if the server does not actually verify the recipient.

### 13.3. Caches must preserve proper scope

Caching decisions solely by `reportId` can let B's permission be used by C. Caching by user and report while omitting action can turn read permission into comment-add or download permission.

Dependencies also include grant version, owner epoch, source permissions, membership, policy revision, and time bounds. Simply shortening TTL does not guarantee immediate revocation or correct handling of ownership transfers.

If caching is used on sensitive paths, prove the invalidation contract or version checks. Sharing badges in the UI are never final proof for the server to execute an action.

## 14. Service integration and asynchronous tasks

A service with technical read access must never become a proxy that fetches arbitrary objects by client-supplied IDs.

For example, an export job created from a grant must preserve the command reference, tenant, report, action, initiator, and accepted evidence. The payload must not be swapped to another report while still running under the worker's broad privileges.

Explicitly define:

- Must the grant be valid when accepting the job, or also when the worker starts reading data?
- If the grant expires while generating the file, does the job continue, stop, or transition to a specific state?
- When downloading the output file, must the user still hold permission on the report?
- How are generated files stored and expired?

Saying "the grant was valid when export was clicked" does not answer these questions. If re-checking permissions at download is required, the download path must enforce it; an independent unexpired URL may not satisfy that requirement.

For batches, every report and action must be covered by valid authority sources. Never check a grant for the first item and apply it to the entire list.

## 15. Auditing and decision explainability

Audits must link:

- Grantor, grantee, and actual actor for each action.
- Tenant, resource type, object ID, and owner epoch.
- Grant ID, version, action set, and validity window.
- Grantor authority source used per policy.
- Gate timestamp, policy revision, and command ID.
- Related state changes, revocations, expirations, or ownership transfers.

Do not log simply "owner accessed successfully" when the actual worker was a delegate. Also never log sharing tokens, access tokens, or URLs containing raw secrets.

Comments, recipient names, and sharing reasons are untrusted data. Enforce input bounds and proper output escaping; permission to add comments does not include permission to inject executable content into a reviewer's tool.

| Signal | What to inspect |
| --- | --- |
| Grant used by multiple mismatched actors | Grant ID may be inadvertently treated as a bearer token, or enumeration/probing is occurring |
| Multiple requests changing report ID while keeping grant | Possible horizontal access probing across sibling objects |
| Old grant appearing after ownership transfer | Replay or check path omitting `owner_epoch` |
| Grantee attempting to re-grant or add sensitive actions | Attempted privilege escalation beyond contract |
| Permission still usable long after revocation | Cache, token, or worker may not honor revocation contract |
| Service acting on an object different from original command | Possible confused-deputy bug using broad privileges |
| History records owner instead of actor | Loss of accountability and risk of bypassing SoD |

Mandatory success audits must commit alongside corresponding local side effects. Denied attempts may require a separate logging path because a rolled-back transaction will not retain records written inside it.

## 16. Testing logic attack scenarios

### 16.1. Recipient, object, and action

| Scenario | Outcome to prove |
| --- | --- |
| B is shared R1 and accesses R1 with allowed action | Permitted when remaining conditions hold |
| C uses B's grant ID | Denied even though grant exists and is unexpired |
| B swaps R1 for R2 with the same owner | Does not expand access by `ownerId` |
| Tenant A grant used for tenant B object | No access or disclosure out of scope |
| Read grant used to add comments or approve | Cannot infer ungranted actions |
| B injects `canRedelegate` or extra actions into body | Does not alter server-decided permissions |
| B re-shares based solely on read grant | Denied in models disallowing re-delegation |
| Grant on report used to download another report's attachment | Blocked by child-object relationship check |
| Report exposes sensitive nested relationships | Only policy-permitted fields are returned |

### 16.2. Time, revocation, and source permissions

Test before, exactly at, and after `not_before` and `not_after` at real precision. Use a controllable time abstraction for pure logic rather than relying on `sleep` to wait for expiration.

Required cases:

1. Expiry scheduler is stopped, yet the grant has passed its deadline.
2. Grantor loses source authority under live-authority policy.
3. Grantee's membership is disabled.
4. Grant is revoked, yet stale tokens or caches remain.
5. Ownership changes and changes back; `owner_epoch` still differs from the old grant.
6. Request starts before expiration, waits for a lock until after expiration.
7. Client alters its clock or sends an old timestamp to request access.
8. Extending or recreating a grant requires explicit decision and evidence rather than auto-renewing on read.

In PostgreSQL, if the gate needs fresh time after waiting on locks, understand that `now()` and `CURRENT_TIMESTAMP` reflect transaction start time. Choose an appropriate time source—such as reading fresh time via `clock_timestamp()` after lock waits—and verify those exact semantics with integration tests.

### 16.3. Concurrency and idempotency

Use two independent transactions with barriers or latches to force deterministic schedules:

```text
A. Revocation commits before comment addition.
   Result: comment is not accepted using the revoked grant.

B. Comment accepted and committed before revocation.
   Result: comment preserves exact actor and source evidence;
   revocation blocks new uses without recreating or silently deleting the old comment.

C. Ownership transfer races against old grant usage.
   Result: gate and owner_epoch follow protected ordering;
   former owner's permissions are not used on new owner's state contrary to policy.
```

Send two requests with the same key and content while the grant is valid to prove only one comment is created. Same key with a different grant or content must conflict by fingerprint. After losing permission, retries must follow the current receipt-read policy rather than turning the key into new access.

### 16.4. Transaction failures and secondary paths

| Scenario | Outcome to prove |
| --- | --- |
| Mandatory audit or outbox fails | Comment, version, and receipt do not partially commit |
| Response lost after commit | No duplicate comment when retry with same intent is recognized |
| Queue message alters report or tenant | Worker does not use technical privileges to act on another object |
| Batch mixes multiple reports | Every element is checked against valid authority sources |
| Download URL issued before revocation | Behavior matches the limits actually supported by the download mechanism |
| Search or export follows a path distinct from primary read API | Does not widen permissions beyond the grant |
| Actor via service recorded as owner | Audit test catches loss of accountability |
| Broken or overly deep delegation chain (if supported) | Never grants access from partial resolution |

Do not check only HTTP status codes. Inspect report rows, comments, grants, audits, outbox entries, jobs, and artifact download permissions. Repository mocks cannot prove locking, commit behavior, or revocation capabilities of file storage.

## 17. Design pitfalls to avoid

| Practice | Why it creates a logic vulnerability | Alternative |
| --- | --- | --- |
| Treating grant ID as sufficient authority | Third parties can reuse it | Bind identity and verify authority source |
| Sharing one object but querying by owner | Opens access to all objects of that owner | Bind tenant, resource type, and object ID |
| Read implies edit, approve, or delegate | Grants actions beyond the decision | Explicit action sets and policy limits |
| Recording grantor as actor | Loses real accountability and risks bypassing SoD | Preserve real actor alongside delegation source |
| Checking grantor only at creation while promising live revocation | Contract is not enforced at usage time | Check source at gate or clearly adopt an independent-grant model |
| Relying solely on expiry scheduler | Lagging jobs keep permissions alive past deadline | Check time bounds directly at the gate |
| Changing owner while keeping old grants | New owner inherits unintended shares | `owner_epoch` or equivalent invalidation mechanism |
| Caching by object ID | One user's or action's permissions bleed to another | Sufficiently scoped cache keys and versions |
| Revoking in DB while promising to recall all files | Downloaded data or standalone URLs have different limits | Disclose and enforce exact download contracts |
| Locking grant while ignoring source-permission changes | Decisions rely on stale authority under live policy | Consistent protocol covering required dependencies |
| Worker trusts payload with broad privileges | Service becomes a confused deputy | Durable commands, bound objects, and source verification |
| Sharing alters tenant or owner | Mixes access granting with data transfer | Separate workflows for ownership changes |

## 18. Design exercise

Design a feature allowing an expense-report owner to share read and comment access with colleagues in the same tenant. Attachments may contain separately protected data. Access must expire, be revocable, and not carry over automatically after ownership changes.

Describe:

1. How the grant binds grantor, grantee, object, and actions.
2. What permissions the grantor needs beyond read access, and whether source authority must remain live at usage time.
3. What prevents re-delegation or using an R1 grant for R2.
4. At which gate `owner_epoch`, time bounds, and report state are checked.
5. What valid outcomes exist when adding a comment races against revoking the grant.
6. How real actor, grantor, and acting-on-behalf service are stored so separation of duties is not bypassed.
7. What revocation contract applies to attachment downloads and exports, including limitations of issued URLs.
8. Which tests prove the primary API, queues, batches, and caches all preserve delegation boundaries.

A satisfactory design explains who is acting, where permission comes from, which object it applies to, and what invalidates it—while preserving ownership relationships and business invariants.
