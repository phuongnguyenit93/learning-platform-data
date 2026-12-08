# Permission revocation: revoking permissions with clear effective semantics

In the **Permission Semantics** chapter, permission revocation is the act of invalidating a permission, a grant source, or the ability to use a permission according to policy. Deleting an authorization row does not prove that every API, token, cache, and background task has stopped accepting the related action.

Within the business logic security module, revocation must prevent new actions from crossing the permitted boundary while properly handling decisions or effects that have already occurred. It connects directly to object-level authorization, state machines, transactions, idempotency, and testing concurrent execution schedules.

This lesson uses the example of a support agent losing permission to execute refunds. The goal is to define what the system commits to blocking, starting from what point in time, and at which enforcement point.

After this lesson, you will be able to:

- Distinguish revoking a single grant from a subject actually losing effective permission.
- Define clear effectiveness boundaries instead of making a vague promise of "immediate revocation."
- Handle tokens, login sessions, caches, and derived permissions after revocation.
- Prevent queued tasks or stale check results from creating new policy-violating actions.
- Test revocation running concurrently with execution, re-granting, and asynchronous processing.

## 1. Deleting a permission in the admin UI may not block the action yet

Suppose Mai holds `REFUND_EXECUTE` permission. At 10:00, the system enqueues a refund request. At 10:01, an administrator revokes Mai's permission. At 10:02, a worker begins processing the message.

At least three designs can produce different outcomes:

1. The worker simply trusts an `authorized=true` flag recorded at enqueue time and proceeds with the refund.
2. The worker re-checks but reads a stale permission cache and therefore still permits it.
3. The worker checks authoritative data at the execution-admission boundary and blocks the new operation.

You cannot evaluate a design simply by saying "the permission was deleted." You need to know whether at enqueue time the system already committed to executing an operation or only saved an intent, and at which step policy requires checking permission.

Similarly, an API might reject new requests while a pre-signed file download path, a long-lived connection, or another service still accepts old credentials. Revocation must be examined across every permission-usage path you commit to protecting.

## 2. Revoking a grant source vs. revoking effective permission

One person can receive the same capability from multiple sources:

```text
Mai
  ├─ direct grant: REFUND_EXECUTE in department A
  ├─ senior support group: REFUND_EXECUTE in department A
  └─ delegation D7: REFUND_EXECUTE with separate limits
```

Deleting the direct grant does not automatically remove permissions coming from the group or D7. If the system must block all refund executions by Mai in department A, it must identify all allowing sources or have an appropriate mandatory blocking condition.

| Admin action | What it actually changes |
| --- | --- |
| Delete a grant | Removes one specific authorization basis |
| Remove from group | Removes permissions derived from that group membership per policy |
| Revoke delegation | Removes ability to use the corresponding delegated grant |
| Lock account | Blocks actions covered by the account-lock policy |
| Block a capability within a scope | Can negate multiple allow sources if policy defines it that way |
| Revoke credential | Prevents continued use of that credential per verification mechanism |

Permission-merging rules must be explicit. A system may choose that "locked account" always blocks before any grant, yet you must not assume every policy language uses the same precedence between allow and deny.

When a user retains permission after one grant is deleted, the system needs to explain the remaining source. If the goal is to block an entire action while the UI touches only one source, the result may match the code yet violate administrative expectations.

## 3. Identifying the exact target and scope to revoke

A revocation request must answer:

- Revoke permissions of which principal, account, individual, or specific client?
- Within which tenant, department, project, or object?
- For which actions: read, approve, execute, or export data?
- Does it apply to direct permissions, inherited permissions, delegated permissions, or every basis in scope?
- Must related credentials or sessions also be invalidated?
- Does it affect previously accepted decisions and operations?

For instance, "revoke Mai's permissions" is too broad if Mai has multiple accounts and multiple roles. Conversely, blocking only a web account may be insufficient if another admin account belonging to the same person can still perform the same action.

Scoping should use verified stable identifiers. Do not use display names or mutable email addresses as the sole key for a durable revocation decision.

The revocation endpoint itself also needs object-level and administrative-scope authorization. Someone managing permissions in tenant T1 must not use the same API to revoke or alter T2's grants. Clients must never supply their own version or epoch to fabricate proof that revocation has been applied.

## 4. Defining effectiveness boundaries

An operation can be described using milestones:

```text
T0: request is received
T1: permission is checked
T2: operation is durably admitted for execution
T3: request with side effects is sent externally
T4: outcome is confirmed
```

Revocation can race between any pair of milestones. Therefore, choose a verifiable contract.

In this lesson's example, the contract is:

> After the revocation transaction has committed at the authoritative source, no new refund operation may be admitted using the blocked permission. Operations already admitted prior to that boundary are handled under a separate stop and reconciliation policy.

Here, a queued message is merely an intent. The worker must pass T2 to obtain execution admission; enqueueing prior to revocation does not bypass that boundary.

This contract does not mean every in-flight network call stops instantly at the moment revocation commits. An operation past T2 may not yet have reached T3. If the product requires blocking even unsent outbound calls, you need an additional cancellation protocol or send-time check against authoritative state, along with clear rules for send races.

| Commitment level | What must be designed |
| --- | --- |
| Effective after a bounded delay | Delay bound, sources of delay, and detection of bound violations |
| Block new operations after revocation commit | An authoritative decision boundary and stale-update exclusion mechanism |
| Stop even operations pending dispatch | Cancellation protocol and dispatch admission against authoritative state |
| Stop effects already occurred externally | May not be stoppable; requires resource revocation or business compensation |

Do not call every level above "immediate." Each level has distinct technical limits and product consequences.

## 5. Epochs or versions to detect stale decisions

A common mechanism is attaching a version to permission state:

```text
Mai's permission state in scope X
  authzEpoch = 41

after relevant permission change
  authzEpoch = 42
```

An allow decision created under epoch 41 must not be reused as current when the authoritative source is already at epoch 42.

An epoch is only a change indicator, not the permission itself. Matching epochs still require a valid policy decision for the right subject, action, and object. Differing epochs require re-evaluation per policy, rather than proving the subject has lost all permissions.

Version scope must cover all relevant decision data. A user-only epoch does not automatically detect tenant-wide policy changes or role edits if those changes do not update that epoch or an additional checked version.

Versions may be scoped by principal, membership, group, policy, or tenant. When combining multiple versions, read and compare them under a consistent mechanism. Comparing a stale token version against an equally stale cache does not enforce revocation at the source.

Object-level permissions also depend on attributes such as owner, unit, state, or amount. Those data require their own versioning or checks; a permission epoch does not replace the business object's version.

## 6. Revocation and execution admission in one consistent mechanism

Consider a local design using a control row per subject, scope, and capability:

```text
permission_gate
  tenantId, principalId, capability
  blocked
  authzEpoch
```

`blocked` is a mandatory blocking condition defined by the example policy. Setting it to `false` does not grant permission by itself; grants and other conditions must still allow.

Both revocation and execution admission lock the appropriate control row. Every relevant permission change must participate in the chosen versioning or locking protocol.

```text
revoke:
  BEGIN
    lock permission_gate
    update targeted blocking condition or permission source
    increment authzEpoch
    write audit and revocation event to outbox
  COMMIT  ← point R

admit execution:
  BEGIN
    lock same permission_gate
    read authoritative permission state and check blocked
    load and protect business object
    check policy, scope, state, and required evidence
    check decision version if using a pre-computed decision
    create operationId and persist durable execution intent
    write audit, outbox, and idempotency result
  COMMIT  ← point X
```

If R commits before the executor acquires admission, the executor must observe the blocking condition or lost permission. If X commits first, the operation belongs to the set admitted before the revocation boundary.

```mermaid
sequenceDiagram
    participant A as Administrator
    participant R as Authoritative Permission Store
    participant W as Intent Worker
    A->>R: Lock, revoke, increment epoch
    R-->>A: Commit R
    W->>R: Request admission for new operation
    R-->>W: Blocked or stale decision no longer valid
    W->>W: Do not create new refund intent
```

Do not hold this lock while calling external providers or waiting on users. Critical sections must be short; if an operation holds the lock for a long time, revocation may stall and fail to commit.

This is one illustrative strategy. Systems can use conditional updates, decision versioning, or other consistency mechanisms. An application transaction does not automatically lock permissions residing in an external service; that boundary needs its own protocol and guarantees.

## 7. Java illustration: never reusing a stale decision

The snippet below checks an allow decision bound to the right actor, action, object, and version. All records represent internal data from trusted sources; clients must never supply `allowed = true` to construct evidence. The example uses Java 16+ records.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

enum Action {
    EXECUTE_REFUND
}

record Actor(UUID tenantId, UUID principalId) {
}

record ResourceSnapshot(UUID tenantId, UUID id, long version) {
}

record PermissionGate(
        UUID tenantId,
        UUID principalId,
        Action action,
        long authzEpoch,
        boolean blocked) {
}

record BoundDecision(
        UUID tenantId,
        UUID principalId,
        Action action,
        UUID resourceId,
        long resourceVersion,
        long authzEpoch,
        Instant validUntil,
        boolean allowed) {
}

final class RevocationGuard {
    private RevocationGuard() {
    }

    static void requireCurrent(
            Actor actor,
            Action expectedAction,
            ResourceSnapshot resource,
            PermissionGate gate,
            BoundDecision decision,
            Instant now) {
        Objects.requireNonNull(actor);
        Objects.requireNonNull(expectedAction);
        Objects.requireNonNull(resource);
        Objects.requireNonNull(gate);
        Objects.requireNonNull(decision);
        Objects.requireNonNull(now);

        UUID tenant = Objects.requireNonNull(actor.tenantId());
        UUID principal = Objects.requireNonNull(actor.principalId());

        require(tenant.equals(gate.tenantId())
                && tenant.equals(decision.tenantId())
                && tenant.equals(resource.tenantId()), "TENANT_MISMATCH");
        require(principal.equals(gate.principalId())
                && principal.equals(decision.principalId()),
                "PRINCIPAL_MISMATCH");
        require(expectedAction == gate.action()
                && expectedAction == decision.action(), "ACTION_MISMATCH");
        require(Objects.requireNonNull(resource.id())
                .equals(decision.resourceId()), "RESOURCE_MISMATCH");
        require(!gate.blocked(), "PERMISSION_BLOCKED");
        require(decision.allowed(), "NOT_ALLOWED");
        require(decision.authzEpoch() == gate.authzEpoch(),
                "STALE_AUTHORIZATION");
        require(decision.resourceVersion() == resource.version(),
                "STALE_RESOURCE");
        require(now.isBefore(decision.validUntil()), "DECISION_EXPIRED");
    }

    private static void require(boolean condition, String code) {
        if (!condition) {
            throw new SecurityException(code);
        }
    }
}
```

This method provides no revocation guarantee if `gate` comes from a stale cache or can change after the check without protection. It must be used inside a proper execution-admission protocol.

In this model, `epoch` represents permission changes relevant to the decision. If the system has policy versions or other uncovered permission sources, check those as well. Correctness does not come merely from naming a field `authzEpoch`.

When an old decision is no longer valid, you may require re-evaluation against current sources. Never just copy the new epoch onto the old decision while keeping `allowed` unchanged, as that merely relabels the version without re-verifying authority.

## 8. An unexpired token does not mean permissions still exist

An access token may embed roles or scopes from issuance time. If the API verifies only signature, audience, and expiration, deleting a role in the identity store may not yet cause that token to be rejected.

Different mechanisms have different meanings:

| Mechanism | What must be understood accurately |
| --- | --- |
| Short-lived access token | Can shrink the window of stale-permission use, yet does not create immediate revocation |
| Revoking refresh token | Blocks obtaining new tokens per that mechanism; already issued access tokens must be considered separately |
| Token revocation list | Blocks identified tokens when the recipient actually checks the list |
| Token status check against authoritative source | Effectiveness depends on source freshness and caching rules |
| Comparing permission versions | Detects stale permission evidence when the current version is fetched properly |
| Action policy check | Determines permission from current object and business conditions |

Logging out in one browser does not implicitly invalidate a copied bearer token or other sessions. Credential revocation and permission revocation must be coordinated under the system's session model.

Rotating signing keys can impact a broad set of tokens. It should not be confused with precisely revoking one person's permissions merely because tokens share a key.

Service credentials also need dedicated policies. An operator whose permissions were revoked must not continue driving actions via a shared API key that the system can no longer tie to an authorized actor or scope.

## 9. Caches and revocation events may be delayed or out of order

Revocation events help checkpoints purge stale data, yet a message can arrive late, be redelivered, or be missed if delivery lacks expected guarantees.

Example:

```text
permission source: epoch 41 → epoch 42, permission blocked
checkpoint A: already knows epoch 42
checkpoint B: still holds allow result from epoch 41
```

If point B still admits new operations, the system fails the revocation contract across all those points. Point A having applied it does not justify claiming the whole system is protected.

Design measures can include:

- Caches scoped appropriately by tenant, principal, action, and decision context.
- Monotonically increasing versions so old events never overwrite newer state.
- Re-reading the source when version gaps or indeterminate data are detected.
- Sweeping reconciliation or resync to recover from missed events.
- Bounding how long stale decisions may be used per the chosen contract.
- Authoritative checkpoints for actions requiring stronger guarantees than caching.

Another race occurs when a request reads epoch 41 before revocation, pauses, and writes an allow result into cache after the event already evicted the cache. Version checks on load/write, or another safeguard, are needed so stale results cannot resurrect.

TTL bounds staleness only when assumptions about data sources, refresh paths, clocks, and error paths hold. A cache refreshed from an equally stale source can extend permissions beyond the intended TTL.

When the permission source is unavailable, define failure policies by action type. For sensitive operations requiring current authorization evidence, never silently allow indefinitely from stale cache. Return a retryable error or block per contract while ensuring no operation was admitted.

## 10. Inherited permissions, groups, and derived delegations

Revocation must consider the permission-source graph. A change to a group or policy can affect many people without editing individual grant records directly.

If the requirement is that all new decisions reflect that change, versioning and checks must cover relevant groups or policies. Incrementing an epoch only on direct grant edits misses derived changes.

For delegation, clarify the semantics:

- Does the delegated grant depend on the source permission remaining active?
- Does revoking the parent grant block child grants?
- Does the system allow a delegated contract to persist independently?
- How are tokens or decisions issued along that chain validated?

If policy chooses continuous derived validity, a leaf grant still marked `ACTIVE` is insufficient once the parent grant or source permission is lost. Each link must be verified via an appropriate mechanism.

Conversely, do not assume a permission change automatically invalidates every historical business decision. A grant authorizing creation of a decision and an already-created decision are two distinct forms of evidence; the revocation relationship between them must be defined by policy.

## 11. Pending tasks and already-admitted operations

Distinguish the types of items in a queue:

| Item | Sufficient basis to execute? |
| --- | --- |
| User intent | Not yet; must be checked at the operation-admission boundary |
| Reference to a durably admitted operation | May proceed per the operation's contract and related guards |
| Notification of an already committed outcome | Reflects only that outcome; grants no permission to create a new one |

In the example, Mai's refund intent was enqueued before revocation but had not passed the execution-admission gate. The worker must load current actor, permission, and object context; never use broad service technical permissions to replace Mai's lost permission.

If an operation was admitted before R, the system must know its policy: continue, attempt to cancel if unsent, or transition to reconciliation. Policy changes must be represented by explicit states and actions.

A worker holding data for a long time or reassigned mid-flight might proceed with a stale version. Generation or fencing tokens help block stale updates at points that validate them. They do not automatically block an external API that does not understand those tokens.

Messages should reference the operation, actor, object, snapshot, and required permission basis via durable state. Never pass an unscoped, non-expiring `authorized=true` flag as a permanent license.

## 12. External side effects are not undone by deleting a permission

If a provider has already executed a refund, revoking Mai's permission does not automatically bring the money back. Likewise, deployment permission used to launch a job can leave an active workload running after the account is locked.

Distinguish:

```text
revoking permission to initiate new actions
requesting cancellation of an incomplete operation
revoking created resources or credentials
compensating for an outcome that already happened
```

Each action has its own object, permission, and guards. Never mark an operation "unauthorized" and ignore real external results.

A timeout does not prove side effects did not occur. When outcomes are uncertain, keep the operation and stable identifier to reconcile or perform idempotent retries per protocol. Revocation is not a license to create a fresh operation under a service account to continue without business basis.

If outbound calls must be blocked after a cutoff, the component authorized to admit or dispatch the call must participate in that guarantee. Checking once in the application and delaying dispatch does not eliminate the window between check and side effect.

## 13. Data read paths and long-lived connections

Permission revocation applies to data reads too, not only write actions.

| Access path | Post-revocation risk |
| --- | --- |
| Long-lived connections or subscriptions | Once-authenticated connection continues receiving new data |
| Generated export files | User loses app permissions yet can still download the file |
| Pre-signed URLs | URL may act as an independent capability still accepted by storage |
| Response caches or CDNs | Private content continues to be served under stale configuration |
| Other login sessions | One session is terminated while remaining sessions keep access |

For long-lived connections, you may need periodic or per-message permission checks, bounded data-stream authorization lifetimes, and active event-driven connection closure. The chosen approach must meet committed effectiveness semantics.

For export files, checking permission at generation request time may not suffice for later downloads. You may need a download gate checking current permissions or time-bounded, revocable capability mechanisms. Pre-signed URLs do not automatically revoke themselves just because the application's permission table changed.

Data a user has already downloaded and saved locally cannot be clawed back solely by a server-side permission change. Designs must minimize initially granted data and clearly distinguish blocking new access from recalling copies that already left the system.

## 14. Re-granting, retries, and out-of-order events

A change sequence might be:

```text
epoch 41: allowed
epoch 42: revoked
epoch 43: re-granted under a narrower scope
```

A delayed epoch 42 event must not overwrite epoch 43 state with an old snapshot. Conversely, an allow message from epoch 41 must never restore permission after revocation.

Re-granting does not make all old tokens or decisions valid again. The new scope may be narrower and the target object may have changed. Fresh decisions against current sources are needed if the contract requires them.

For retried revocation commands, clarify whether the target is a specific grant or a capability-wide block. Deleting grant G1 must not accidentally delete a newly issued grant G2 merely because both share the same permission type. A capability-wide block, by contrast, may be designed to remain blocked until an explicit unblock action occurs.

Version records, events, and legacy grant IDs should be retained per policy to handle late messages and audits. Never purge history so cleanly that an old grant-issuance event gets misinterpreted as a fresh grant.

Operation idempotency must also be scoped accurately. Retrying the same already-admitted operation must not create extra side effects; an old key must not be used to create a new operation after revocation. Paths reading committed outcomes must still check current read permissions.

## 15. Reporting revocation results accurately per guarantee level

Administrative outcomes should distinguish:

- The permission store has committed the change.
- Mandatory enforcement points have applied it or are still synchronizing.
- Pre-boundary operations are still running or reconciling.
- Credentials, sessions, or standalone capabilities have been handled as requested or not.

If the system relies on events and accepts a propagation window, notifications must not claim every enforcement point is already blocking the moment a message is written. Provide status or operational visibility sufficient to know which bound has been reached.

Audits should record:

```text
revoking actor and their administrative scope
affected principal, grant, or capability
resource scope, reason, and applied policy
before and after version or epoch
commit timestamp at the authoritative source
propagation events, enforcement points, and related errors if relevant
pre-boundary operations remaining along with handling outcomes
```

Do not log full access tokens, secret keys, or complete credentials in audits. Record traceable identifiers without turning logs into an access-granting store.

Monitor application lag, enforcement points still on old epochs, newly blocked operations, and operations under reconciliation. These metrics verify the revocation contract rather than merely counting deleted permission rows.

## 16. Testing effective permissions and access paths

| Test case | Guarantee to preserve |
| --- | --- |
| Delete direct grant while group permission remains | Effective permissions reflect remaining source; admin outcome does not misreport scope |
| Block mandatory capability within selected scope | Allow grants do not override blocking condition per policy |
| Revoke in tenant T1 | Does not leak into T2 data or permissions |
| Revoke one action | Other actions remain unaffected beyond policy |
| Unexpired old token | Behavior matches designed token and permission revocation mechanism |
| Revoke refresh token | Does not assume all old access tokens are immediately invalidated |
| Permission changes via group or policy | Versions and checkpoints do not miss derived sources |
| Parent grant revoked | Child grants reflect chain validity policy accurately |
| Pre-generated download URL or long-lived connection | Does not keep serving new data against revocation contract |
| Calls via CLI, batch API, or another service | Equally honor enforcement points and protection scope |

Also test unauthorized callers attempting to revoke, manipulate epochs, or block people outside their scope. Revocation mechanisms must never become an arbitrary denial-of-service tool against others.

## 17. Testing races, failures, and durability

| Schedule or failure | What must be verified |
| --- | --- |
| R commits before operation obtains admission | New operation is blocked under the example contract |
| X commits before R | Operation was admitted pre-boundary and handled per defined policy |
| Permission checked before R yet operation tries to commit after R | Stale decision cannot bypass stale-update exclusion |
| Stale cache load finishes after invalidation event | Stale result does not resurrect out of contract |
| Re-grant event arrives before old revocation event | Newer version is not overwritten by stale state |
| Checkpoint network-partitioned from permission source | Does not open access beyond error policy and latency bound |
| Worker starts after actor loses permission | Distinguishes queued intent from admitted operation |
| Old worker restarts after version change | Cannot admit new operations using stale basis |
| Success callback arrives after revocation | Records actual operation and real effect without creating extra actions |
| Retry of a revocation or execution command | Produces no duplicate effects or unintended impact on new grants |
| Permission source committed yet event publish temporarily fails | Recovery, replay, or compensating sync path works as designed |
| Revocation while object changes owner or state | Both permission and object data are validated at proper versions |

For locking mechanisms, use synchronization points in tests to construct exact schedules. Calling revocation followed sequentially by the execution API never tests the window between check and commit.

Verify durable state: operations, outbox, consumed permission decisions, object state, and audits. A rejected response is insufficient if a task was effectively scheduled beforehand.

Tests must align with the chosen contract. Do not flag a system as buggy simply because a valid operation admitted before R proceeds when policy allows it; nor ignore a new operation after R merely because its HTTP request arrived earlier.

## 18. Designing permission revocation for your system

1. Enumerate direct, inherited, delegated, and credential sources that can lead to the action you need to block.
2. Specify the principal, action, and resource scope of the revocation request.
3. Define the effectiveness boundary and handling of pre-boundary operations in testable terms.
4. Choose an authoritative decision source with appropriate versioning, locking, or consistency protocols.
5. Cover tokens, caches, long-lived connections, exports, and separately issued capabilities.
6. Distinguish queued intents, admitted operations, and already-occurred effects; design cancellation or reconciliation separately.
7. Handle re-grants, retries, and late events via versions and durable identifiers.
8. Log audits and monitor enforcement latency against published guarantees.
9. Test revocation–execution races, sync failures, and all related access paths.

Permission revocation is meaningful when the system blocks the right actions at the exact committed boundary. Permission stores, issued evidence, and enforcement points must all follow one coherent effectiveness semantics, while already-executed outcomes are handled through dedicated business workflows.
