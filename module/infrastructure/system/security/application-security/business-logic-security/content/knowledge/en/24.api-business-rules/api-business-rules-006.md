# API compatibility rules: Maintaining API compatibility while upholding business rules

In the **API Business Rules** chapter, API compatibility is the ability to evolve an API contract while keeping clients and related components working according to defined commitments. Compatibility is not just whether JSON still parses; it also covers data semantics, action permissions, states, errors, retries, and business consequences.

In the business logic security module, a secure new API can still be bypassed if an old API continues allowing price edits, arbitrary state setting, or skipping object-level permissions. Compatibility rules must preserve business invariants across every supported version, while providing a clear approach when a security requirement changes prior behavior.

This lesson uses the example of migrating from a status-updating API for purchase requests to an action-based approval endpoint. The focus is on preserving exact approval grounds and preventing duplicate execution, rather than preserving an unauthorized update path merely because old clients used to call it.

After this lesson, you will be able to:

- Distinguish structural compatibility from semantic and effect compatibility.
- Identify seemingly minor changes that impact permissions, money, state, or evidence.
- Use adapters to translate legacy contracts into shared commands with full guards.
- Design idempotency and outcomes when one intent spans multiple versions.
- Plan migrations across data, clients, workers, and legacy APIs without introducing weaker paths.
- Test compatibility together with cross-version security invariants.

## 1. Compatibility layers to evaluate

| Layer | Question | Example failure |
| --- | --- | --- |
| Request structure | Can old clients still send the supported schema? | Adding a mandatory field unknown to clients |
| Response structure | Can clients still read the result? | Changing a number to an object or adding an enum that breaks client handling |
| Data semantics | Do identical values still mean the same thing? | `amount` changes units while keeping the same name |
| Permissions and scope | Who may do what on which object? | V1 skips tenant checks or enforces weaker roles than v2 |
| State and workflow | Does an outcome still represent the same event? | V1 treats success as approved, while v2 only queued it |
| Errors and retries | Do clients know whether to retry or form a new intent? | Losing idempotency recognition when changing URLs |
| Data and events | Do old and new components interpret data alike? | Old worker overwrites state or drops new version fields |

An additive field change may not break parsers yet still leak sensitive data. A response remaining `200` may have shifted from a final outcome to accepted-for-processing, causing clients to take the wrong next step.

Evaluate the behavior valid clients rely on, and separately define the security invariants every active path must uphold.

## 2. Example of migrating a legacy API to a business command

Suppose v1 had the following contract for an approval intent:

```http
PATCH /v1/purchase-requests/pr-123
Idempotency-Key: approve-pr123-s3-01
Content-Type: application/json

{
  "status": "APPROVED",
  "expectedVersion": 7,
  "expectedSnapshotId": "snapshot-3",
  "comment": "Agreed per reviewed content"
}
```

In this example, v1's version and snapshot already serve as preconditions. The flaw in the old implementation is an overly broad update path able to assign state without fully enforcing permissions and evidence.

V2 expresses the action more clearly:

```http
POST /v2/purchase-requests/pr-123/approve
Idempotency-Key: approve-pr123-s3-01
Content-Type: application/json

{
  "expectedRequestVersion": 7,
  "expectedContentSnapshotId": "snapshot-3",
  "note": "Agreed per reviewed content"
}
```

Both shapes can represent the same intent. V1 needs an adapter mapping it to the same approval command that v2 uses, then running the same policy and transaction.

Do not keep two independent implementations where v2 has new guards while v1 still calls `setStatus`. Callers could simply pick the old route to evade the rules.

If v1 did not actually collect enough data to prove what content the user saw, do not pretend it did. That case requires a separate compatibility or client-upgrade plan rather than using the latest snapshot to manufacture consent that was never given.

## 3. Establish a shared baseline of invariants for all versions

For the approval action in the example, every version supporting the action must uphold:

```text
actor and tenant are verified
actor has approval permission on the exact object and scope
no self-approval under separation-of-duties policy
request is in an approvable state
version and snapshot match the submitted intent
decision binds to valid content and policy
state and evidence update consistently
retries do not create duplicate decisions or effects
```

An API version is a contract choice, not an option to select weaker checks. Flags like `legacy=true`, `compatibilityMode`, or client names must never turn off mandatory guards.

A proper permission fix may cause some previously succeeding requests to be rejected. Document the impact, update clients, and communicate remediation. Past behavior does not automatically become a valid business right that must be preserved.

At the same time, do not use security as a pretext to arbitrarily break unrelated valid behavior. Pinpoint which boundaries change and test that permitted flows continue working.

## 4. Distinguish types of versions

| Version type | What it identifies | What it must never be used for |
| --- | --- | --- |
| API version | Selected contract shape and semantics | Choosing past policies to evade current permissions |
| Resource version | Version for concurrent-update control | Automatically creating proof of having viewed new content |
| Content snapshot or revision | Business content viewed or approved | Replacing the decision maker's permissions |
| Policy version | Rule set applicable under effective policy | Letting callers pick a lenient version at will |
| Authorization epoch or permission version | Detects changes to permission grounds | Replacing all object and state checks |

A v1 request can still require current permissions. Conversely, valid business evidence locked under an applicable policy does not automatically expire just because v2 of the API exists. That relationship must be governed by business policy.

Do not collapse everything into one `version` field interpreted differently across layers. Adapters must know whether they are translating a contract version or an object precondition.

## 5. Classify changes before deployment

| Change | Risks to evaluate |
| --- | --- |
| Add response field | Strict client parsers may fail; new field may leak data |
| Add response enum | Clients may lack a branch and fall into wrong defaults |
| Add optional input field | Default value may widen permissions or alter intent |
| Add mandatory input field | Old clients lack data; adapters cannot always supply it |
| Change meaning of null or omission | May delete data, retain data, or apply a different default |
| Change money or time units | Numbers remain valid while consequences differ drastically |
| Tighten object or state permissions | Old requests may be blocked; requires security baseline and migration plan |
| Switch synchronous to asynchronous | HTTP success no longer means completion |
| Change idempotency namespace | Same intent may re-execute across a different version |

There is no simple rule that "merely adding fields is always compatible". Evaluate clients, read permissions, defaults, business flows, and downstream components.

If a change cannot safely preserve old semantics, introduce a new contract and an explicit migration path. Never silently reinterpret an old request into a stronger action or a different consent.

## 6. Adapters only translate contracts; they never fabricate authority or evidence

An architecture can look like:

```mermaid
flowchart TD
    V1["V1 request"] --> A1["Adapter V1: parse and map defined intent"]
    V2["V2 request"] --> A2["Adapter V2: parse and map defined intent"]
    A1 --> C["Canonical approval command"]
    A2 --> C
    C --> P["Same permissions, state, snapshot, and invariants"]
    P --> T["Same transaction and duplicate-execution protection"]
    T --> R["Committed domain result"]
    R --> R1["V1 response projection"]
    R --> R2["V2 response projection"]
```

An adapter can rename fields, convert representations, or map a defined selector to a specific command. It must not:

- Set `approvedBy` on behalf of an unauthenticated user.
- Take tenant from the body and treat it as an authorized scope.
- Fabricate an approval vote to fill in a new field.
- Replace an old version with the current version while keeping the approval intent.
- Call an entity-persistence path bypassing shared policy.

If an old API allowed echoing back read-only fields, handle them per explicit contract: reject or ignore deterministically rather than applying them as edits. An unchanged `status` field in an echoed payload also never becomes a new approval request on its own.

Never route arbitrary status values through a default `UPDATE_ANY_STATE` branch. Each supported intent needs its own action, schema, and policy.

## 7. Java illustration: two inputs, one command with unified semantics

The example uses Java 16+ records. It illustrates only v1's approval branch, not a generic mapper for all states.

```java
import java.util.Objects;
import java.util.UUID;

record V1ApprovalInput(
        String status,
        long expectedVersion,
        UUID expectedSnapshotId,
        String comment) {
}

record V2ApprovalInput(
        long expectedRequestVersion,
        UUID expectedContentSnapshotId,
        String note) {
}

record ApproveRequestCommand(
        UUID requestId,
        long expectedRequestVersion,
        UUID expectedContentSnapshotId,
        String note) {
    ApproveRequestCommand {
        Objects.requireNonNull(requestId);
        Objects.requireNonNull(expectedContentSnapshotId);
        if (expectedRequestVersion < 0) {
            throw new IllegalArgumentException("INVALID_VERSION");
        }
        if (note != null && note.length() > 1000) {
            throw new IllegalArgumentException("NOTE_TOO_LONG");
        }
    }
}

record VerifiedActor(UUID tenantId, UUID principalId) {
}

record ApprovalResult(
        UUID requestId,
        UUID decisionId,
        long requestVersion) {
}

interface ApprovalCommands {
    ApprovalResult approve(
            VerifiedActor actor,
            ApproveRequestCommand command,
            String idempotencyKey);
}

final class ApprovalApiAdapters {
    private ApprovalApiAdapters() {
    }

    static ApproveRequestCommand fromV1(UUID requestId, V1ApprovalInput input) {
        Objects.requireNonNull(input);
        if (!"APPROVED".equals(input.status())) {
            throw new IllegalArgumentException("UNSUPPORTED_V1_INTENT");
        }
        return new ApproveRequestCommand(requestId, input.expectedVersion(),
                input.expectedSnapshotId(), input.comment());
    }

    static ApproveRequestCommand fromV2(UUID requestId, V2ApprovalInput input) {
        Objects.requireNonNull(input);
        return new ApproveRequestCommand(requestId,
                input.expectedRequestVersion(),
                input.expectedContentSnapshotId(), input.note());
    }
}
```

Both adapters feed into the same `ApprovalCommands.approve`. The shared handler must load the scoped object, verify actor and current permissions, check snapshot, state, version, separation of duties, and commit the decision.

`status=APPROVED` in v1 here acts as an intent selector under the stated contract, not proof the request was already approved. The adapter neither alters state nor generates a decision ID.

The HTTP layer must still validate schemas, unsupported fields, aliases, and duplicate parameters per each version's contract. `VerifiedActor` is constructed from verified authentication and scope mechanisms, never bound from the body.

## 8. Unknown fields, nulls, defaults, and enums need explicit rules

"Tolerant reader" on the client does not mean the server should bind every incoming property onto entities. Command inputs need an explicit allowlist of fields to prevent mass assignment.

Cases requiring explicit decisions:

```text
omitted field
field = null
false, 0, or empty string
read-only field returned by an older version's response
two representations or two values for the same property
```

If v1 treats omission as keep-existing while v2 treats omission as clear or reset to default, a shared mapper failing to track field presence can cause data loss or unintended unlocking.

Defaults must be business decisions. Never use `skipApproval=true`, tenant-wide scope, or a generous limit just to help old clients pass new schemas.

For new response enums, clients need a way to handle unknown values without inventing fake outcomes. For example, failing to recognize `RECONCILING` must not default to `SUCCEEDED` or automatically retry a new transaction. If old clients cannot handle it safely, provide a semantically accurate projection or upgrade the contract rather than renaming to fit an old enum.

## 9. Authorization must remain compatible across all active paths

A common mistake is v2 checking tenant and owner properly while v1 checks only login. New gateways or docs do not protect legacy routes that remain reachable.

Check uniformly:

- Credentials and actual actor identity.
- Tenant or permitted usage scope.
- Permissions on objects, actions, and fields.
- Parent-child, creator, approver, and beneficiary relationships when required by policy.
- Direct, inherited, or delegated permission sources with their respective validity.

If v1 uses a shared API key that does not identify an individual, it may lack grounds for person-based non-self-approval rules. Adapters cannot manufacture that identity; appropriate authentication or restricting the action on the legacy path is required.

Response compatibility also has permission boundaries. Adding `internalCost`, investigation notes, or cross-tenant data is an issue even if old clients ignore the new field. Build responses per read permissions rather than serializing full entities for every version.

Never let clients self-declare an old API, app name, or compatibility mode to select a broader permission set. Such metadata may aid routing or support, not prove authority.

## 10. Preserve data semantics and handle in-flight evidence

Some changes do not break schemas yet alter outcomes:

| Change | Possible consequence |
| --- | --- |
| Money from major units to minor units under the same name | Collects or refunds the wrong amount |
| Duration from seconds to milliseconds | Leases or permissions stay valid for the wrong span |
| Rate from `0.10` to `10` | Incorrect discount or limit multiplier |
| Changed interpretation of approval state | Unfinished decision treated as eligible for execution |
| Role scope widened from department to tenant-wide | Expands privileges beyond original grant intent |

Units, rounding, timezones, and expiration boundaries must reside in explicit contracts or types. Never guess units from number magnitude to maintain compatibility.

For in-flight data, decide which policy applies. For example, a new policy requires two approval groups instead of one. The system may require re-evaluation or establish an approved transition rule for valid decisions made before a cutoff.

Transition rules must depend on the object, authoritative timestamp, state, and evidence. Calling `/v1/` is never proof that an old policy applies.

Never backfill a second approval vote, `approvedBy`, or agreed snapshot without an authoritative source. Schema migrations must never turn missing data into a business event that never happened.

## 11. Idempotency must recognize intent across versions

Suppose an approval intent is sent via v1, commits successfully, yet loses its response. The client upgrades or switches to v2 and retries the same intent.

If keys are scoped solely by literal URL, `/v1/...` and `/v2/...` may be treated as two distinct operations. The system must decide how to identify canonical operations and continue enforcing the invariant against duplicate decisions.

A logical scope can be:

```text
(tenantId, actorId, APPROVE_PURCHASE_REQUEST, idempotencyKey)
```

Fingerprints use the canonicalized command when two contracts genuinely share semantics. Renaming `comment` to `note` should not make the intent look different; changing snapshot or version remains a meaningful change per contract.

Do not mechanically strip API version from every hash. If v2 truly alters action semantics, use proper namespaces or distinctions. Object invariants must still prevent a "retry" from becoming a second approval violating policy.

When an idempotency namespace already exists, migration plans must handle legacy records or provide an appropriate bridge. Changing the key formula solely in new code can break recognition of committed commands.

Logical outcomes and versioned responses must also be decoupled. The same `decisionId` can be presented via v1 or v2 schemas under the replay contract, without re-executing the action just to build a new body. Check current read permissions before returning results; never return raw entities or out-of-scope internal responses.

## 12. Success, errors, and asynchronicity are part of the contract too

If v1 returned success only once a decision committed, semantics cannot be preserved by returning an identical-looking response as soon as a message is enqueued.

Distinguish:

- Command accepted for processing.
- Business decision committed.
- External side effect confirmed.
- Data synced to other read points.

Moving to asynchronous execution may require an operation resource, status polling, and new client logic. Never fake `APPROVED` or `COMPLETED` so old clients keep proceeding as if finished.

An adapter may preserve a synchronous path if the system can truly fulfill that contract. It must neither hang indefinitely nor fabricate results while an operation is incomplete.

Error codes and error fields also require scrutiny. Turning a version conflict into a transient error can cause clients to automatically retry stale intents; turning a permission error into a code triggering fallback to a weaker API can open a bypass path.

Cross-version fallback must never turn a policy-blocked request into an allowed action. Paths producing the same effect must share the baseline; clients need to distinguish business errors, input errors, and transient faults per published contract.

## 13. Schema transitions and multi-version concurrent deployments

During a deployment, old code, new code, and workers may run concurrently. Account for reading, writing, and protecting data throughout that window.

A sequence might be:

1. Define shared invariant baseline and canonical commands.
2. Expand schema to support new data without granting default permissions.
3. Route legacy paths to shared policy enforcement and controlled writers.
4. Deploy new adapters or endpoints and test concurrently.
5. Migrate clients and monitor traffic still using legacy contracts.
6. Retire legacy paths on schedule before dropping unused columns or structures.

During transition, an old worker writing full entities can wipe out versions, permission epochs, or new evidence fields. Protect writers rather than ensuring only legacy `SELECT` queries still run.

Backfills may draw only from authoritative sources. When evidence cannot be reconstructed, keep a pending status or require an appropriate business step rather than filling dummy values to pass constraints.

When running shadow comparisons, run only side-effect-free parts or use safe observation mechanisms. Never dispatch the same command to two real write handlers to compare outcomes, as that can create duplicate side effects.

Rollback plans must preserve the security baseline. Reverting to an old mapper that writes arbitrary states is not a safe rollback merely because its response fits old clients.

## 14. Legacy APIs, offline clients, and long-lived messages

Zero traffic for a few hours does not prove no old callers remain. Mobile apps may be offline, batch jobs may not have hit their schedule, and old messages may still be queued.

Account for:

- Validly identified clients and the contract versions they use.
- Queues, retries, outboxes, or unfinished operations.
- Existing time-limited tokens, links, or capabilities.
- Import files or delayed integrations.
- Ops scripts, support tools, and internal APIs.

When receiving a legacy command after migration, determine whether semantics can be mapped accurately or an upgrade-required error must be returned. Never convert a command approving an old snapshot into one approving a new snapshot just to avoid sync failures.

Event messages also carry contracts. Consumers must know what fact an event represents, which data version it carries, and how to skip duplicates or stale events. Never introduce a new status field that old consumers default-interpret as success.

When sunsetting an API version, reject per an explicit contract rather than silently falling back to another version with different meaning. While a legacy path remains live, it must maintain policy, tenant scope, and object permissions like every other path.

## 15. Compatibility and authorization test matrix

| Test case | Result to preserve |
| --- | --- |
| Valid v1 client invokes supported approval intent | Produces same valid domain decision as v2 |
| Valid v2 client invokes same intent | Drops no data or conditions of shared command |
| Unauthorized caller uses v1 and v2 | Neither produces unauthorized decision or effect |
| Object from different tenant, owner, or department | No version allows bypassing scope |
| Read-only or sensitive fields sent on legacy contract | Not bound onto entity outside authority |
| New field omitted, sent as null, or sent as default | Semantics match each version's contract |
| Additive response fields | No out-of-scope data leaked even if client parser still reads it |
| New enum in response | Client or projection handles without fabricating outcome |
| Calling v1 to select weaker approval policy | Cannot pick historical policy via API version |
| Mismatched version or snapshot | Does not auto-bump preconditions to apply old intent |
| Different money or time units across contracts | Explicit conversion, never guessed or mis-multiplied |
| V1 uses credential lacking grounds for action | Does not impersonate actor to bypass separation of duties |

Expected outcomes must derive from independent contracts and business rules. Response snapshots detect shape changes, yet do not prove permissions, transactions, or execution counts are right.

Include positive control cases so routing, fixture, or parser errors are not mistaken for working security guards.

## 16. Cross-version, retry, and in-flight state testing

| Scenario | What to verify |
| --- | --- |
| V1 commits then drops response; retried via v2 | Same intent does not create extra decisions or side effects |
| V2 succeeds then retried via v1 | Logical outcome and projection match contract; no reopening state |
| Same key but changed snapshot or meaningful content | Not merged into replay of old command |
| Both versions submitted concurrently on same object | Versioning, uniqueness, and invariants hold |
| Adapter drops or adds fields when hashing fingerprint | Does not merge distinct intents or split one intent into two executions |
| Old worker runs alongside new writer | Does not overwrite evidence, version, or new epoch |
| In-flight object when policy changes | Handled by transition rules; no fabricated votes |
| V1 expects sync while v2 runs in background | Each response reflects accurate outcome level; no fake completion |
| Old callback arrives after newer progress | Does not overwrite newer progress or repeat effects |
| Deployment version rollback | Does not restore a fixed guard-bypassing write path |

Test oracles must inspect decisions, states, versions, snapshots, idempotency, operations, outbox, and external boundary calls where applicable. A schema-valid response is insufficient if budget or transactions were processed twice.

Concurrency cases require controlled execution schedules against realistic storage. Calling two adapters on the same mock object only tests mapping, not commit and retry compatibility.

## 17. Observability, auditing, and migration documentation

An investigation record should link:

```text
API version and adapter used
actor, verified client, and tenant scope
canonical command type and object
resource version, snapshot, and relevant policy
idempotency or command ID
decision, operation, and emitted events
committed outcome or rejection reason
```

This reveals whether v1 and v2 genuinely traverse the same logic, or whether failures cluster in old clients, mappings, or downstream writers.

Track schema errors, unknown enums, fingerprint mismatches, version conflicts, requests blocked by new guards, and legacy route traffic. Self-declared client names or versions can aid analytics, not replace verified identity or permissions.

Migration documentation should specify renamed fields, units, defaults, nulls, error codes, async states, retry scopes, and deprecation dates. State which behaviors are preserved and which security conditions apply mandatorily to every version.

Do not log tokens, credentials, or raw sensitive payloads to monitor compatibility. Keep minimal identifiers and correlation data under audit-access controls.

## 18. How to design API compatibility rules for a change

1. Inventory contracts and dependent clients, workers, data, or messages.
2. Define invariant baselines for permissions, scope, state, evidence, and duplicate protection.
3. Classify changes across structure, semantics, permissions, errors, timing, and effects.
4. Map equivalent contracts to shared commands without fabricating permissions or evidence in adapters.
5. Keep meanings of versions, snapshots, policies, nulls, defaults, and units explicit.
6. Design idempotency and outcome projections for intents crossing multiple versions.
7. Plan schemas, writers, in-flight data, rollouts, and rollbacks without losing guards.
8. Test client-server pairs alongside retry schedules, concurrency, and stale events.
9. Monitor usage, support migration, and sunset legacy paths under clear contracts.

API compatibility succeeds when valid clients keep understanding and executing intents accurately while every active version upholds mandatory business boundaries. A sound compatibility layer preserves necessary shapes while funneling effective decisions into a single source of policy, evidence, and controlled commits.
