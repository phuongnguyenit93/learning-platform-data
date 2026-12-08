# Untrusted mobile state: do not use device state as business authority

In the **Client Trust** chapter, untrusted mobile state is the principle of treating data sent by a mobile app as input requiring verification, even when that data was previously returned by the server or resides in protected local storage. Device state can be tampered with, restored from an old backup, used under the wrong account, or simply no longer reflect current data.

In the business logic security module, this issue arises when the server trusts an approved flag, limit, tenant, price, or verification result self-declared by the app. An official app, a valid login session, or a device passing environment checks does not by itself prove that each business decision is valid.

This lesson uses the example of an expense approval app capable of saving drafts and queuing commands when offline. The focus is on preserving per-object permissions, snapshots, workflow order, transactions, and idempotency when the device syncs back.

After this lesson, you will be able to:

- Distinguish a device-side state copy from the authoritative source on the server.
- Design an offline queue that stores intent rather than already-accepted conclusions.
- Prevent using stale permissions, values, or content to make new decisions.
- Handle account switching, multiple devices, lost responses, and duplicate syncs.
- Assign the proper roles to storage protection, device authentication, and anti-tampering signals.
- Test tampered local data along with natural failure scenarios of mobile apps.

## 1. Data sent by an official app still requires verification

Suppose the app stores a state record:

```json
{
  "currentTenantId": "tenant-a",
  "currentPersonId": "person-17",
  "roles": ["APPROVER"],
  "approvalLimitVnd": 100000000,
  "biometricPassed": true,
  "expense": {
    "id": "expense-42",
    "version": 7,
    "status": "APPROVED",
    "amountVnd": 1000000
  }
}
```

If a sync endpoint accepts this structure as-is and updates data, a caller can self-declare roles, limits, or approval results. Even without tampering, the data may be stale: the user lost permissions, the expense amount changed, or the current tenant is no longer the tenant at command creation time.

The server must separate:

```text
which expense the user wants to approve
from
whether the user is authorized to approve that expense when the decision is accepted
```

The first part can come from the client. The second part must be established using authoritative identity, data, and policy.

## 2. Mobile state can be wrong in many ways

It is not necessary to assume every device is compromised to see the risk.

| Scenario | Possible consequence |
| --- | --- |
| Local data modified | Price, role, approval flag, or principal is spoofed |
| App uses stale cache | User views and acts on permissions or content that already changed |
| Backup restored | Previously sent commands or old counters reappear |
| Multiple devices active concurrently | Two devices both think a resource or task is still unprocessed |
| Account switched on same device | User A's queued commands are sent using User B's session |
| Working tenant switched | IDs and data from previous tenant leak into new request |
| Device clock wrong or altered | Declared deadlines, ordering, or timestamps are untrustworthy |
| App closed mid-flow | Unknown whether request was unsent, committed, or only lost response |
| Stale notification or deep link | Navigates to an object whose permissions or state already changed |

These scenarios can produce business bugs identical to abuse: double execution, approving wrong content, or accessing the wrong object.

Good design does not rely on assuming the app will always follow exact screens or wipe all stale state at the right moment.

## 3. Classifying state by source of authority

| Data on device | What can it be used for? | What the server must verify itself |
| --- | --- | --- |
| Products, draft content, or user notes | Expressing intent and allowed proposed data | Schema, field permissions, and invariants |
| Expense ID or selected tenant | Reference and scope selection | Membership, object permissions, and relationships |
| Cached roles, permissions, limits | UI support and explaining expected capability | Current permissions at the decision boundary |
| Displayed amount or price | Indicating the version the user saw | Snapshot, calculation source, and applicability conditions |
| `approved`, `paid`, `verified` flags | May reflect local UI | Business evidence from an authoritative source |
| Client timestamp | Metadata for UX or investigation | Server time and actual validity |
| Command ID | Identifying an intent during retries | Key scope, fingerprint, and deduplication |
| Issued token or evidence | Carrying verifiable credentials or references | Issuer, purpose, audience, expiration, and relevant policy |

Data previously returned by the server had a valid origin at issuance time. That does not make every resent copy inherently valid forever or still belong to the right usage context.

## 4. Secure storage does not replace business checks

Encrypting the local database, protecting tokens, and using the platform's keystore can reduce risk when a device or data is accessed unintentionally. They do not turn every value sent by the client into business truth.

For example, a client can send a new request containing `approved=true` without needing to edit the exact data file where the official app stores that flag. The server should not depend on whether the caller can modify a specific storage layer.

Similarly:

- Encrypted connections protect data in transit; they do not prove the sender is allowed to set unit prices or roles.
- An officially distributed app does not mean every request follows the UI flow.
- Environment checks or attestation provide signals per platform mechanisms; they do not grant per-object permissions.
- A device with no anomaly detected can still use stale data or send duplicates.

Device protection layers are valuable, but must be placed in their proper purpose. They complement server decisions and can inform risk evaluation; they do not replace state, permissions, and business evidence.

## 5. Example mobile expense approval policy

Suppose the app allows:

- Employees to compose drafts and view cached data when offline.
- Authorized users to record an approval intent to be sent later.
- Only the server to accept a valid approval decision.
- Permissions and limits to be evaluated when the server receives the decision at the system's consistency boundary.
- No self-approval of an expense created by the same individual.
- Decisions to bind to the exact content snapshot the user intended to approve.
- Retries and multiple devices not to create duplicate records or side effects.

Under this policy, tapping approve while offline only creates a pending command. It does not make the expense approved at the authoritative source.

```text
On device: command pending send or confirmation
On server: no approval decision until valid commit
```

The UI must express that distinction. If it displays “Approved” immediately upon writing to local memory, users may misunderstand an action that the server later rejects.

## 6. Offline queues store intent, not self-declared authority

A queue item can reference:

```json
{
  "clientCommandId": "command-8",
  "action": "APPROVE_EXPENSE",
  "expenseId": "expense-42",
  "expectedVersion": 7,
  "expectedSnapshotId": "snapshot-3",
  "clientCreatedAt": "2026-11-22T03:00:00Z"
}
```

The app also needs to store the account and tenant context the user was in when creating the command to avoid sending it mistakenly after a session switch. This is local coordination support data; the server still verifies the actual actor and scope of the request.

Do not use queue items like:

```text
status = APPROVED
approvedBy = manager-7
approvalLimit = 100 million
skipServerValidation = true
```

These fields self-declare conclusions or allowance conditions instead of expressing intent to be checked.

A sync API accepting multiple commands must only support predefined action types. Do not let the client send an arbitrary entity graph and use a generic merge function to turn all local state into server data.

## 7. Designing requests with verified identity and scope

Example when network returns:

```http
POST /expense-requests/expense-42/approve
Authorization: Bearer <access-token>
X-Tenant-ID: tenant-a
Idempotency-Key: command-8
Content-Type: application/json

{
  "expectedVersion": 7,
  "expectedSnapshotId": "snapshot-3",
  "clientCreatedAt": "2026-11-22T03:00:00Z"
}
```

The server:

1. Verifies credentials and the actual actor identity.
2. Verifies the actor is allowed to use the selected tenant per the API contract.
3. Loads the expense within that scope and checks object permissions.
4. Obtains amount, department, creator, and snapshot from authoritative data.
5. Checks state, version, reviewer permissions, limits, and separation of duties.
6. Writes the decision using server time along with the idempotency result when valid.

`clientCreatedAt` does not prove permissions are still valid. If the user created the offline command before permission revocation but sends it afterward, the example policy still evaluates permissions at the boundary where the server receives the decision.

If the token expires, authentication mechanisms can require refresh or re-login. Having a fresh credential does not authorize applying an old intent to a new snapshot the user has not seen.

## 8. Java illustration: making decisions from server data

The example uses Java 16+ records and only models expense approval in VND. The session, authority, and expense records are built from trusted sources. Command ID and expense ID can be placed into the command model from parsed headers and routes per contract.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

enum ExpenseState {
    DRAFT, PENDING_APPROVAL, APPROVED, REJECTED
}

record VerifiedSession(
        UUID tenantId,
        UUID principalId,
        UUID personId,
        boolean active) {
}

record MobileApprovalCommand(
        UUID clientCommandId,
        UUID expenseId,
        long expectedVersion,
        UUID expectedSnapshotId,
        Instant clientCreatedAt) {
}

record ExpenseSnapshot(
        UUID id,
        UUID tenantId,
        UUID departmentId,
        UUID createdByPersonId,
        UUID contentSnapshotId,
        long amountVnd,
        ExpenseState state,
        long version) {
}

record ApprovalAuthority(
        UUID tenantId,
        UUID departmentId,
        UUID reviewerPersonId,
        long limitVnd,
        Instant validUntil,
        boolean active) {
}

record ServerApprovalDecision(
        UUID commandId,
        UUID tenantId,
        UUID expenseId,
        UUID snapshotId,
        UUID actorPrincipalId,
        UUID reviewerPersonId,
        Instant decidedAt) {
}

final class MobileApprovalPolicy {
    private MobileApprovalPolicy() {
    }

    static ServerApprovalDecision decide(
            VerifiedSession session,
            MobileApprovalCommand command,
            ExpenseSnapshot current,
            ApprovalAuthority authority,
            Instant serverNow) {
        Objects.requireNonNull(session);
        Objects.requireNonNull(command);
        Objects.requireNonNull(current);
        Objects.requireNonNull(authority);
        Objects.requireNonNull(serverNow);

        UUID tenant = Objects.requireNonNull(session.tenantId());
        UUID person = Objects.requireNonNull(session.personId());
        UUID principal = Objects.requireNonNull(session.principalId());
        UUID snapshot = Objects.requireNonNull(current.contentSnapshotId());

        require(session.active() && authority.active(), "INACTIVE_AUTHORITY");
        require(tenant.equals(current.tenantId())
                && tenant.equals(authority.tenantId()), "TENANT_MISMATCH");
        require(Objects.requireNonNull(current.id())
                .equals(command.expenseId()), "EXPENSE_MISMATCH");
        require(person.equals(authority.reviewerPersonId()),
                "REVIEWER_MISMATCH");
        require(Objects.requireNonNull(authority.departmentId())
                .equals(current.departmentId()), "OUT_OF_SCOPE");
        require(!person.equals(current.createdByPersonId()),
                "SELF_APPROVAL_FORBIDDEN");
        require(current.state() == ExpenseState.PENDING_APPROVAL,
                "WRONG_STATE");
        require(current.version() == command.expectedVersion()
                && snapshot.equals(command.expectedSnapshotId()),
                "CONTENT_CONFLICT");
        require(serverNow.isBefore(authority.validUntil()),
                "AUTHORITY_EXPIRED");
        require(current.amountVnd() > 0
                && current.amountVnd() <= authority.limitVnd(),
                "AMOUNT_NOT_ALLOWED");

        return new ServerApprovalDecision(
                Objects.requireNonNull(command.clientCommandId()), tenant,
                current.id(), snapshot, principal, person, serverNow);
    }

    private static void require(boolean valid, String code) {
        if (!valid) {
            throw new SecurityException(code);
        }
    }
}
```

The decision uses no roles, limits, amounts, or biometric flags from the device. The decision timestamp uses `serverNow`, not the client-declared timestamp.

This snippet only produces an in-memory policy result. The service must still validate required data, manage current permissions, cumulative quotas if any, and protect checks through commit. An `ApprovalAuthority` loaded from a stale cache does not become current permission proof simply by having the types above.

## 9. Syncing and committing within a consistency boundary

A server flow can look like:

```text
BEGIN TRANSACTION
  claim key processing rights by tenant + actual actor + operation type
  if same command already committed:
    verify permission to view result and return old result

  load and protect expense, approval round, and snapshot
  read permissions and required authoritative data
  check action, scope, participants, and content
  check version, state, and server time
  protect quota or shared resources if action requires
  write decision, new state, and version via conditional mechanism
  write audit, outbox, and idempotency result
COMMIT
```

If permissions can be revoked concurrently, the check-and-accept boundary must match the validity commitment. A check performed before the transaction does not automatically protect against subsequent changes.

Two devices both seeing a pending expense must not both create mutually exclusive decisions or duplicate effects. Versions, task constraints, and operation records must preserve invariants independently of the number of devices.

Do not hold transactions open while the device is offline or the user is thinking. Pending states are stored durably; each server acceptance of an action is a short transaction by design.

## 10. Content conflicts must not be resolved by automatic version bumping

Suppose the phone displayed a 1 million VND expense at snapshot S3. While offline, the expense was edited to 10 million VND at S4.

The command approving S3 must not be automatically converted into approving S4 by a process like:

```text
server reports stale version
app fetches new version
app replaces expectedVersion and expectedSnapshotId
app resends APPROVE without a new user decision
```

Altering version preconditions changes the meaning of the original consent. The approver may need to inspect the new content before forming a new intent.

Sync rules should depend on the data type:

| Data | Potentially suitable handling per policy |
| --- | --- |
| Draft with no side effects yet | Controlled merge or ask user to choose |
| Independent notes | May append a new note if permissions still suffice |
| Approved amount, recipient, or content | Create revision and re-evaluate related evidence |
| State, owner, or permissions | Perform via guarded commands, do not use generic last-write-wins |
| Already committed result | Re-sync result, do not create new action |

Timestamps or conflict-detection structures can help detect concurrent updates. They do not by themselves decide which updates are business-allowed.

## 11. Account switching, tenant switching, and shared devices

A common bug is an offline queue not tied to the context at creation time. User A logs out, User B logs in, and the app sends all pending commands using B's token.

The app needs to partition data and queues appropriately by account and tenant, with clear rules upon logout, account removal, or scope switching. Do not automatically convert A's intent into B's action.

The server must still check the actual actor on every command. A client-sent `originalActorId` field can be useful to detect mismatches per contract, but does not grant permission to act as that actor.

For multi-tenant users, each request has a verified scope. Having membership in both A and B does not allow mixing A's expense ID with B's approval permissions or cached data.

`deviceId` or `installationId` can serve routing, support, or risk evaluation, but is not a basis for identity or permissions by itself. Reinstalling the app or using a new device must not reset global quotas for the same individual if quotas are defined at that level.

## 12. Device time and local authentication evidence

Do not use the phone's clock to decide that a grant has not expired, a coupon is still valid, or an approval was created before revocation.

Client timestamps can be stored for display or investigation, but must be distinguished from:

```text
when the server received the request
when permissions were checked and the decision was accepted
when the transaction committed
when external effects were confirmed
```

A `biometricPassed=true` flag also does not prove the server received strong authentication evidence per policy. If an action requires additional assurance, the server needs to verify evidence according to platform-supported registration, challenge, and validity mechanisms.

Even a signature from a device key must be understood properly: it can protect origin or data integrity per that mechanism, but does not prove unit prices, roles, or business results in the payload are valid. Purpose, actor, object, content, expiration, and anti-replay must be bound by design.

Do not embed secrets capable of issuing system-wide permissions inside the app and treat them as inaccessible secrets. Client capability to hold scoped credentials must be separated from server authority establishing permissions for everyone.

## 13. Notifications, deep links, and SDK results are not final decisions

The app might be opened via a link containing:

```text
expenseId=expense-42&status=APPROVED&role=manager
```

Links should only navigate to the appropriate action or screen after loading and verifying data. They do not grant roles or establish state. Notifications from legitimate sources can also arrive late and reflect a stale snapshot.

Direct action buttons on notifications must call the same backend mechanisms as normal screens. Do not create a weaker endpoint just because the UI assumes the button tap event can only come from the official app.

Similar examples:

- A purchase-success flag in device memory does not automatically grant lasting server-side entitlement.
- A payment-complete screen or in-app callback does not prove money was processed.
- A status reported by an SDK must be interpreted within the protocol and reconciled against authoritative sources before creating business consequences.

If transaction evidence is received, the server needs to verify source, object, transaction, linked account, and duplicate prevention per the corresponding model. Do not just accept `isPremium=true`, `paid=true`, or a result screenshot.

## 14. True offline capability requires its own authorization model

This lesson's example only queues intent offline. If a product truly must allow creating recognized consequences while disconnected from the server, a dedicated design is needed rather than treating a role cache as a permit.

Issues that must be defined include:

- Which actions are allowed offline and what level of consequence is acceptable.
- Pre-granted scope, validity period, and limits.
- How evidence is bound to device, principal, object, or single use per the model.
- How duplicates, old backups, and multiple devices are handled.
- When a decision is considered valid and how reconciliation works upon reconnection.
- By what mechanism and with what latency revocation can affect offline-issued permissions.

A local counter alone cannot enforce a global quota when multiple independent replicas can spend concurrently without sharing consistent state. Pre-allocated permissions or resources, bounded consequences, usage proofs, and appropriate reconciliation may be required.

If the enforcement point cannot know that a grant was just revoked on the server, immediate revocation should not be promised for every offline action. The product contract must accurately reflect that limitation.

Do not build a custom signing scheme and consider the problem solved. Integrity, permission allocation, replay, revocation, and cross-device invariants are separate parts of the design.

## 15. Idempotency and recovery after lost responses

Mobile frequently encounters situations where the server committed but the device did not receive the response. The app needs to continue the same intent instead of creating a new command on every send.

A scope can be:

```text
(tenantId, actualActorPrincipalId, operationType, clientCommandId)
```

The fingerprint also includes the object, snapshot, version, and meaningful data of the command. An unguessable command ID is not an authorization token; the server must still verify the request and permission to view the result.

| Scenario | Behavior to preserve |
| --- | --- |
| Same command, same content already committed | Return old result per current permissions, do not create new record or effect |
| Same command ID but changed snapshot or action | Reject reuse for a different intent |
| New command ID on an already decided task | State machine and business constraints continue blocking duplicate execution |
| Backup restored containing already sent commands | Sync result, do not treat as a valid new request by default |
| Reinstall app or use different device | Do not reset quotas or allowed execution counts |
| Token expired after successful attempt | Re-authenticate and verify read permission; no need to re-execute old decision |

Do not treat retries as an opportunity to automatically update command content to match new data. When the user genuinely forms a new intent, that new intent must be clearly identified and verified.

If a subsequent step calls an external system, use a stable operation and handle unknown outcomes via reconciliation. Network switches, app termination, or timeouts do not prove the external party did not execute.

## 16. Test matrix for untrusted mobile state

Create test data and credentials with valid control cases. Do not only test the UI; send commands directly per the API contract in an authorized environment.

| Test case | Outcome to preserve |
| --- | --- |
| Modify role or limit in local state | Does not change server permissions |
| Send `approved=true`, `paid=true`, or verification flags | Does not self-create evidence or results |
| Modify actor or tenant in payload | Does not override verified identity and scope |
| Expense creator approves using cached data | Still blocked based on actual participants |
| Offline command uses old snapshot after amount changes | Not automatically applied to new content |
| Command created before but sent after permission revocation | Result follows chosen validity boundary, does not trust client timestamp |
| Adjust device clock forward or backward | Does not extend permissions, quotes, or business deadlines |
| Link or notification self-declares role and state | Only navigates or creates checked intent, does not grant permission |
| Local biometric flag sent as evidence | Does not replace server-required verification mechanism |
| Validly signed data for wrong object or purpose | Not usable outside granted scope |
| Device passes environment checks but request lacks permission | Still blocked by business policy |
| Caller lacks sufficient data to establish authority | Does not default to allow just because mobile or offline mode is used |

Account-switching cases must verify both app and server sides: A's queue is not automatically sent as B, and the server does not allow self-declared actor fields to turn B's request into A.

## 17. Testing synchronization, multiple devices, and observing side effects

| Scenario | Invariant or behavior to preserve |
| --- | --- |
| Two devices approve the same task simultaneously | Does not create two mutually exclusive decisions or duplicate effects |
| App closed after sending but before receiving response | Can query or retry same command safely |
| Old queue backup restored | Does not recreate already accepted operations |
| Tenant switched before network returns | Does not send or apply to wrong scope |
| Worker processes intent after permissions change | Checks at the proper decision-creation boundary, not just at enqueue |
| Failure after consuming quota but before writing decision | Does not leave quota deducted outside chosen transaction or protocol |
| Server committed but push result arrives late | App does not overwrite newer state with stale cache |
| Same person creates multiple command IDs across devices | Quotas and business invariants are not multiplied |
| External outcome succeeded while app reported timeout | Reconciles exact operation, does not recreate side effects |

Observe durable data including snapshots, decisions, versions, quotas, operations, outbox, and external boundary calls. An error response is insufficient if side effects were already produced beforehand.

Contention testing needs controlled execution schedules and appropriate storage mechanisms. Tests that merely mutate an in-memory app variable do not prove server safety without testing the actual request and commit path.

Audits should capture actual actor, tenant, command ID, object, snapshot, server time, and committed or rejected result. Client timestamps can be stored as declared metadata, with clear labels.

Do not write access tokens, device secrets, or full private data into sync logs. Signals such as frequent snapshot mismatches, stale tenant usage, or repeated commands help investigate integration bugs and abuse, but do not replace guards on the processing path.

## 18. How to apply the principle to a mobile feature

1. List local data and identify what is strictly for display, what is intent, and what must be established by the server.
2. Explicitly decide whether offline actions are only queued or genuinely recognized under a dedicated authorization model.
3. Design narrow commands carrying object, snapshot, version, and command ID; do not send entire entities to merge.
4. Verify actor, tenant, object permissions, state, and limits using authoritative data.
5. Bind decisions to the exact content the user intended to process; do not automatically bump versions to approve a new version.
6. Partition queues and caches by account and scope, with rules for logout, tenant switching, and data restoration.
7. Protect commits, quotas, and side effects with transactions, versions, stable operations, and idempotency.
8. Use storage protection, device authentication, and environment signals as supporting layers for their proper purposes.
9. Test tampered state, stale data, multiple devices, lost responses, and permission changes while offline.

Device state helps the app function and express intent, but does not grant authority for business outcomes. The server must prove permissions, content, and conditions remain valid at the acceptance boundary, then return durable results for the device to sync back.
