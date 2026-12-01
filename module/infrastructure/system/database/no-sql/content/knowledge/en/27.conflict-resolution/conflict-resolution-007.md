# Retaining Multiple Versions, Reporting Conflicts, or Domain-Aware Merging

A booking application supports both mobile phones and desktop computers. Before losing connectivity, both devices read booking B-901: check-in December 10, two guests. While offline, the phone changes check-in to December 15; while offline, the laptop increases the guest count to four. When connectivity returns, the two updates arrive at different replicas. What should the system do?

- **Pick the later-arriving update:** easily drops a valid user intent.
- **Combine both fields:** risks creating an invalid booking if the new date has no rooms for four guests.
- **Keep both versions:** avoids losing information immediately, yet requires a process to settle the state.
- **Report a conflict:** lets the user or workflow decide, yet requires clear UI and APIs.

This is the core **conflict and synchronization problem in NoSQL**. When multiple clients, geographic regions, or replicas cannot see each other prior to writing, you must distinguish **which versions are causally related**, **which versions contend**, and **which business rules are authorized to merge or reject changes**.

This lesson belongs to **NoSQL Databases → Conflict and Synchronization**, focusing on three strategies:

1. **Retaining multiple versions:** preserving unresolved values or revisions, such as siblings / multi-value registers.
2. **Reporting conflicts:** using version tokens, ETags, optimistic concurrency, conflict responses, and intentional resolve actions.
3. **Domain-aware merging:** applying operation semantics, validating invariants, and auto-merging only when proven safe.

The discussion extends to causal ordering, vector clocks, revision DAGs, LWW, CRDTs, deletes/tombstones, offline sync, idempotency, Java 21, NoSQL engines, observability, and fault testing.

> **Core Principle:** **Conflict detection** is not the same as **conflict resolution**. A vector clock can tell you two edits happened causally concurrently, yet cannot decide which balance is right, which room is available, or whether an access grant should be revoked.

> **Scope:** Concepts such as siblings, MVCC, conflict-free replicated data types, conditional updates, and multi-region replication do not share identical semantics across all engines. Diagrams, APIs, and numbers are educational illustrations; actual guarantees must be determined from your specific version, configuration, and product contract.

## 1. Why Can a Record Have Multiple Competing Versions?

A distributed system can accept changes from:

- Two user devices editing simultaneously while offline.
- Two regions with independent write authority.
- Replicas receiving updates asynchronously.
- Clients working from stale snapshots and submitting full replacements.
- Two requests updating the same item under optimistic concurrency.
- Duplicated or out-of-order event replays.
- Retries after a commit ACK is lost.
- Migrations changing schemas or ownership while old requests are still in flight.

Base example:

~~~~json
{
  "bookingId": "B-901",
  "revision": "r12",
  "checkIn": "2026-12-10",
  "guestCount": 2
}
~~~~

Both A and B edit starting from r12:

~~~~text
                         r12
                       /     \
                      /       \
      A: checkIn=15/12      B: guestCount=4
                 r13a       r13b
~~~~

If A never observed B and B never observed A, they are **concurrent** in the causal model. They carry no inherent order saying "which one intentionally overwrites the other."

### 1.1. A Conflict Is Not Necessarily a Database Bug

A good failure looks like:
- Update A commits.
- Update B receives `412` due to a stale base revision.
- The user is shown what changed.

A far more dangerous failure:
- Both A and B receive `200`.
- B silently overwrites the entire document.
- A's change vanishes without an audit trail or warning.

**Not seeing a `ConflictException` does not prove no lost updates occurred.**

### 1.2. Common Types of Conflicts

| Type | Scenario | Risk |
| --- | --- | --- |
| Write–write | Two updates modify the same field | One intent is lost |
| Field-disjoint | Two updates modify different fields | Structural merge succeeds yet invariants may break |
| Delete–update | A deletes, B edits offline | Deleted record resurrects |
| Create–create | Two requests with the same intent but different IDs | Duplicate booking/order |
| Schema conflict | Old client sends v1 payload after server moved to v2 | Dropped fields / wrong semantics |
| Business conflict | Two differently keyed orders claim the same slot | Double booking |
| Event-order conflict | Projection receives event v15 before v14 | State regresses |
| Unknown commit | Request committed but ACK was lost; client retries | Duplicate side effects |

**A sound design classifies conflicts by business behavior**, not merely by exception name or JSON similarity.

## 2. Three Questions That Must Be Answered Independently

For every pair of versions, ask:

1. **What is their relationship?** Did the later one observe the earlier one, or are they concurrent?
2. **What information must be retained?** A single winner, multiple siblings, full history, events, or tombstones?
3. **Who is authorized to decide the final state?** Storage rules, a domain resolver, the user, an admin, or a transaction authority?

| Axis | Mechanism | What It Does Not Solve |
| --- | --- | --- |
| Causality/order | Sequences, versions, Lamport/vector clocks | Business meaning |
| Retention | Snapshots, siblings, revision DAGs, audit logs | Selecting a valid winner |
| Resolution | LWW, conflict responses, CRDTs, domain rules | Write races without atomic commits |

A history storing every version is not automatically a **multi-value register**. An engine with **MVCC** does not automatically expose siblings to applications. A well-converging CRDT does not automatically enforce financial invariants.

## 3. Causal Relationships: Happens-Before and Concurrent

If update B is created after its writer **observed** update A, we can treat A as preceding B in the causal relation:

\[
A\rightarrow B
\]

Example:

~~~~text
A writes r11
B reads r11
B writes r12
~~~~

If B genuinely observed r11, r12 can supersede r11 under the versioning protocol.

Conversely:

~~~~text
A reads r10 -> writes r11a
B reads r10 -> writes r11b
~~~~

Neither update has a proven precedes relation over the other.

### 3.1. Wall-Clock Timestamps Are Not Causal Order

Client A's clock runs 15 minutes fast; client B in another region has a slow clock. A's timestamp exceeding B's proves neither that A was created after B nor that A observed B.

Even server receive time reflects only the order along **one server's** ingress path. Networks can delay, duplicate, and reorder messages.

Timestamp-based LWW may be deterministic while still losing user intent.

### 3.2. What Are the Limits of Lamport Clocks?

A Lamport logical clock ensures:

\[
A\rightarrow B\Rightarrow L(A)<L(B)
\]

Yet the converse **does not hold in general**. Knowing `L(A) < L(B)` does not prove A happened before B. Lamport clocks establish a logical order, not exact detection of all concurrent pairs.

### 3.3. Vector Clocks

A vector clock tracks one component per actor or replica, for example:

~~~~text
V_A={phone:2,laptop:0}
V_B={phone:1,laptop:1}
~~~~

Definitions:
- \(V_a\le V_b\) if every component of `a` ≤ the corresponding component of `b`.
- \(V_a<V_b\) if \(V_a\le V_b\) and at least one component is strictly smaller.
- If \(V_a<V_b\), `a` is causally earlier.
- If neither relation holds in either direction, the two vectors are **concurrent**.
- If equal, they represent the same causal frontier within the defined model.

Example:

\[
(2,0)\ \|\ (1,1)
\]

The symbol \(\|\) denotes concurrency.

A vector incorporating both branches must reflect observing both—for example, taking component-wise max and then emitting a new event per protocol rules.

### 3.4. Vector Clocks Do Not Replace Business Resolvers

Vector clocks can tell you "two updates compete," yet they do not know:
- Which product price is approved.
- Which guest gets the last room.
- Who is allowed to edit ACLs.
- Whether a cart should sum quantities or choose a snapshot.

The system must decide according to **domain rules**.

### 3.5. Metadata Cost

With many actors:
- Vectors grow in size.
- Actor identities require lifecycle management.
- Replica membership changes.
- Clients stay offline for long periods.
- Compaction or metadata versioning is needed.
- Causal contexts must be protected against forgery.

Therefore, do not ship a production vector clock built from a bare map expecting it to cover every membership and recovery edge case.

## 4. First Strategy: Retaining Multiple Versions

A **multi-value register** can store multiple values under the same key when they are concurrent:

~~~~json
{
  "entityId": "DOC-901",
  "heads": [
    {
      "revisionId": "r23a",
      "parents": ["r22"],
      "actor": "device-A",
      "content": {"title": "Copy A"}
    },
    {
      "revisionId": "r23b",
      "parents": ["r22"],
      "actor": "device-B",
      "content": {"title": "Copy B"}
    }
  ]
}
~~~~

Each head reflects a branch not yet proven to have been superseded by another branch.

### 4.1. What Is a Sibling?

A **sibling** is a competing version of a key, retained because causal/context metadata does not permit safely discarding it under the chosen rules.

Example:

~~~~text
          r23a
         /    \
r22 ----       ----> r24 merged
         \    /
          r23b
~~~~

Once a resolution `r24` has observed both `r23a` and `r23b`, a new revision can be written recording that **both branches were addressed**.

### 4.2. Retaining Siblings Differs from Normal Linear History

A linear history:

~~~~text
r1 -> r2 -> r3 -> r4
~~~~

retains multiple historical versions for rollback/audit, yet has **only one current head**.

A branching history:

~~~~text
r1 -> r2a
   \-> r2b
~~~~

has multiple current heads; that is the conflict representation requiring resolution.

### 4.3. MVCC Does Not Automatically Expose Siblings

MVCC is a storage-engine versioning mechanism for snapshot isolation and concurrency. An engine can retain internal snapshots while its API exposes only one committed value and uses CAS to reject stale writes.

Do not assume "MongoDB/DynamoDB has versions or transactions" means they automatically return **two sibling values** on concurrent writes.

### 4.4. When Should Multiple Versions Be Retained?

- Notes or documents that must preserve offline edits.
- Profile settings with multiple actors and custom merge policies.
- Branches requiring user review or auditability.
- Leaderless or multi-leader systems needing reconciliation.
- Domains lacking enough information to choose a winner immediately.
- When you need the ability to inspect lost-update incidents.

### 4.5. Trade-Offs

- Sibling count and payload size can grow.
- Every reader must understand `CONFLICTED` states.
- Users may have to resolve conflicts manually.
- Conflict backlogs require SLAs and retention rules.
- Storage, indexing, and write amplification increase.
- Access control and PII erasure must apply across **all revisions**.
- Conflicts cannot remain unresolved forever if the business requires a single authoritative value.

### 4.6. Even a Resolved Copy Can Hit a New Conflict

While a user inspects `r23a`/`r23b`, device C may write `r23c`. If the resolution commits without checking **current heads**, it can accidentally wipe out `r23c`.

Resolutions must use **expected head revisions / compare-and-set**, or an equivalent protocol.

## 5. Immutable Revisions and Head Pointers

An application-level design:

~~~~text
Revision table:
  R1: entity=DOC-901, revision=r23a, parents=[r22], content=A
  R2: entity=DOC-901, revision=r23b, parents=[r22], content=B

Head pointer:
  entity=DOC-901, heads=[r23a,r23b], state=CONFLICTED
~~~~

When resolving:
- Write `r24` with `parents=[r23a,r23b]`.
- Update `heads=[r24]` guarded by `expected=[r23a,r23b]`.
- Record audit / operation result.
- Emit an outbox event for read models.

If updating the head pointer and inserting the revision are two separate writes, evaluate **atomicity**. A crash in between can leave an orphan revision or a mispointed head. Use transactions, aggregate atomicity, or an idempotent workflow with reconciliation.

### 5.1. Snapshots, Deltas, and Event Logs

| Storage Approach | Advantages | Costs / Risks |
| --- | --- | --- |
| Full snapshot per revision | Simple reads and rollbacks | More bytes stored |
| Delta/patch + base | Captures exact field-level intent | Requires intact base and delta chain |
| Immutable domain events | Auditing/replay, operation semantics | Ordering, schema evolution, deduplication |
| Hybrid snapshots + events | Balances performance and recovery | More moving parts to operate |
| Heads + conflict queue | Fast conflict lookups | Must stay consistent with revision store |

### 5.2. Revision Retention

Clarify:
- How long can clients remain offline?
- How long are CDC/event logs retained?
- Is any data under legal hold?
- Must PII deletion purge history and backups?
- Can conflicts resolve after a base revision is garbage-collected?
- Must overly stale clients be rejected or rebased?

Retaining multiple versions does not mean keeping **all personal data forever**.

## 6. Second Strategy: Reporting Conflicts

With a single authoritative write source, use **optimistic concurrency control**:

1. Client reads value and version.
2. Client edits based on that version.
3. Server commits only if current version still matches expected.
4. If version changed, server returns a structured conflict.

### 6.1. HTTP `ETag` / `If-Match`

Client reads:

~~~~http
GET /bookings/B-901
~~~~

~~~~http
HTTP/1.1 200 OK
ETag: "booking-B-901-v12"
Content-Type: application/json

{"bookingId":"B-901","checkIn":"2026-12-10","guestCount":2}
~~~~

Then sends a patch:

~~~~http
PATCH /bookings/B-901
If-Match: "booking-B-901-v12"
Content-Type: application/json

{"checkIn":"2026-12-15"}
~~~~

If the server sees `v13`, it must not overwrite blindly.

### 6.2. Response Codes

- **412 Precondition Failed:** the `If-Match` precondition no longer holds.
- **409 Conflict:** a state or business conflict defined by the API.
- **428 Precondition Required:** the endpoint requires a conditional write but the request omitted the precondition.
- **400/422:** payload validation failure, not merely a stale version.

A system may define its own internal codes; what matters is a **consistent API contract** letting clients know whether to reload, resolve, or abort.

### 6.3. Conflict Response

~~~~json
{
  "status": "CONFLICT",
  "entityId": "B-901",
  "expectedRevision": "v12",
  "currentRevision": "v13",
  "conflictingFields": ["guestCount"],
  "resolutionOptions": [
    "RELOAD",
    "SAFE_MERGE",
    "MANUAL_REVIEW"
  ]
}
~~~~

If returning current data, enforce authorization and tenant scope; never let a conflict response leak another user's data.

### 6.4. Why Not Blindly `GET` the New Version and Resend `PATCH`?

If the client changed the date while another actor changed the room:
- The client may not accept the new price or room.
- The date range might now be invalid.
- Resending the original `PATCH` applies an intent against a **context the user never approved**.

Retrying after re-reading is safe only when:
- Domain rules allow it.
- Intent is recomputed over the new state.
- Invariants are revalidated.
- Attempts/deadlines are bounded.
- Commit uses the new expected version.

### 6.5. What Should a Conflict UI Show?

Users need to see:
- The original version they read.
- The edits they just made, preserved without loss.
- The latest version and changes made by other people/devices.
- Fields that can merge safely.
- Fields requiring a fresh decision.
- Save state: **UNSAVED / PENDING / SAVED**.

Avoid generic "Save failed" messages that wipe out local input.

## 7. Three-Way Merge: Base, Local, Remote

Accurate merging requires three versions:
- **Base:** the common state both actors originally read.
- **Local:** edits from the syncing client.
- **Remote:** current state at the source or other branch.

Example:

~~~~json
{
  "base": {"name":"An","phone":"111"},
  "local": {"name":"Bình","phone":"111"},
  "remote": {"name":"An","phone":"222"}
}
~~~~

If the two fields are independent, the result can be:

~~~~json
{"name":"Bình","phone":"222"}
~~~~

### 7.1. Per-Field Matrix

| Local vs. Base | Remote vs. Base | Preliminary Direction |
| --- | --- | --- |
| Unchanged | Unchanged | Keep base |
| Changed | Unchanged | Take local |
| Unchanged | Changed | Take remote |
| Both changed to identical value | Both changed | Take shared value if semantics permit |
| Both changed to different values | Both changed | Report conflict / apply domain rule |
| Delete | Concurrent update | Dedicated delete/update policy |

### 7.2. Two Different Fields Can Still Conflict

~~~~text
Base:   room=R1, guestCount=2
Local:  room=R2, guestCount=2
Remote: room=R1, guestCount=4
~~~~

Combining them:

~~~~text
room=R2, guestCount=4
~~~~

is invalid if `R2` holds at most two guests. Structural merging is therefore only a **proposed step**, followed by **invariant validation**.

### 7.3. Full `PUT` Loses Intent

A client sends a full snapshot when it only meant to change `phone`:

~~~~json
{"name":"An","phone":"222","address":"old-address"}
~~~~

If the server changed `address` elsewhere, a full `PUT` can overwrite the newer address. A **field-intent `PATCH`** helps avoid accidental overwrites, though CAS and domain validation are still needed.

### 7.4. Missing, Null, and Remove

Three behaviors must be separated:

~~~~text
ABSENT     -> do not modify field
SET_NULL   -> set field to null
REMOVE     -> remove field
~~~~

A Java DTO with a `null` `String` field cannot distinguish all three intents. You may need presence flags, typed patch operations, or explicit JSON Patch.

## 8. Third Strategy: Domain-Aware Merging

**Domain-aware merging** leverages operation semantics and business invariants to construct a valid new state.

| Domain | Potentially Suitable Rule | What Never to Do |
| --- | --- | --- |
| Profile preferences | Merge independent fields | Skip validation |
| Add-only tags | Union | Use union when removals exist |
| Shopping cart | Merge item operations with `opId` | Blindly add or max snapshots |
| Note/document | 3-way/text merge, manual | Silent whole-content LWW |
| View counter | Event dedup / CRDT counter | Retry increments without IDs |
| Room booking | Authority / conditional slot reserve | Confirm both concurrent intents |
| Inventory | Conditional decrement / escrow rights | Merge two stock snapshots |
| Wallet/balance | Authoritative ledger | LWW or add snapshots |
| Access control | Revocation semantics / authority | Unconditionally union permissions |
| Product pricing | Approval / authority | Pick max/min without business rules |

### 8.1. Not Every Field Can Be Merged

An object might auto-merge its `description` field while requiring:
- Approvals for `price`.
- Authority checks for `availability`.
- Security policies for `permissions`.
- Numeric precision and transaction contracts for `currency`/`amount`.

Define **policies per field or domain command**, rather than forcing one merge strategy across the whole document.

### 8.2. Validate After Merging and Commit Conditionally

Flow:

~~~~text
Collect versions
  -> detect concurrent updates
  -> apply safe merge policy
  -> validate schema
  -> validate business invariants
  -> CAS / transaction commit against current heads
  -> write operation result + outbox
~~~~

If current heads change during validation, CAS must fail and the workflow must reload and recompute or report a conflict.

### 8.3. Operation Semantics Often Matter More Than Final Snapshots

Consider quantity:
- "Click +1" is a **delta operation**.
- "Set quantity to 2" is an **assignment**.
- "Remove SKU" is a **remove**.

These three operations cannot be reconciled via a single generic max or sum.

### 8.4. Decision Rules

A cautious default:
- Auto-merge only changes proven safe.
- Preserve sufficient causal and intent metadata.
- Prompt users when multiple valid choices require approval.
- Reject when invariants break.
- Never silently alter financial commitments, bookings, or access grants.

## 9. Last-Write-Wins (LWW) and Silent Lost Updates

LWW typically picks a value using a timestamp or ordering rule.

It can fit:
- Presence indicators.
- Recomputable cache state.
- Telemetry with "latest measurement" semantics.
- Fields explicitly permitted by policy to overwrite.

Avoid using it by default for:
- Balances.
- Bookings.
- Inventory.
- ACLs.
- Critical user documents.

### 9.1. Clock Skew

~~~~text
A clock 10 minutes fast: status=OFFLINE
B actually edits later:  status=ONLINE
~~~~

If A carries a larger timestamp, LWW can keep `OFFLINE` even though B occurred later in real time.

### 9.2. Server Timestamps Do Not Guarantee Intent Either

An update can be delayed over the network before reaching the server, and two regions can receive writes in opposite orders. Arrival time never proves a client observed the prior revision.

### 9.3. Deterministic Yet Business-Wrong

A tie-breaker such as `(timestamp,actorId)` makes every replica select the same winner, aiding convergence. Even so, it can still discard a valid edit.

**Deterministic convergence does not equal domain correctness.**

### 9.4. If Using LWW, Document Its Boundaries

Explicitly state:
- Where timestamps originate.
- Clock assumptions.
- Tie-breaker rules.
- Whether losers/audits are retained.
- Delete/tombstone policies.
- Which fields may drop intermediate edits.
- How anomalous timestamps are remediated.

## 10. CRDTs and Automatic Convergence

**Conflict-free Replicated Data Types (CRDTs)** define state or operation rules designed to converge despite delayed, duplicated, or reordered messages under appropriate assumptions.

### 10.1. State-Based Merges Typically Require

- **Commutative:** `merge(a,b) = merge(b,a)`.
- **Associative:** `merge(merge(a,b),c) = merge(a,merge(b,c))`.
- **Idempotent:** `merge(a,a) = a`.

These algebraic laws ensure convergence regardless of state delivery order.

### 10.2. G-Counter

Each replica maintains a monotonically increasing counter entry:

~~~~text
State A={A:5,B:1}
State B={A:4,B:3}
Merge=max(component-wise)={A:5,B:3}
Value=5+3=8
~~~~

Re-merging the same state never double-counts. However, a G-Counter does not support decrements directly.

### 10.3. PN-Counter

A PN-Counter tracks:
- `P`: increments.
- `N`: decrements.
- `Value = P - N`.

It converges reliably, yet **does not guarantee non-negative inventory** when multiple regions decrement independently. Bounded inventory requires escrow rights or a strong authority.

### 10.4. Set Merges: Add-Wins, Remove-Wins

Two replicas concurrently:
- A adds tag `VIP`.
- B removes tag `VIP`.

Possible semantics:
- Add-wins.
- Remove-wins.
- Observed-remove, removing only additions already observed.

No single rule fits every domain:
- User interests may suit add-wins.
- Permission revocation requires remove-wins or strict authoritative security rules.

### 10.5. CRDTs Differ from Idempotent Event Processing

Idempotent state merging does not mean a "debit 100" event can be applied twice. Operation-based CRDTs and event streams carry distinct delivery and causal assumptions. You still need `operationId`/`eventId` and proper execution semantics.

### 10.6. Metadata and Garbage Collection

OR-Sets, sequence CRDTs, and multi-value registers accumulate dots/tags, vector clocks, and tombstones. With many actors, metadata grows; design retention/compaction around expected replica and offline lifetimes.

**CRDTs are not a way to bypass transactions, authorization, and business constraints.**

## 11. Shopping Carts: Merging Snapshots Differs from Merging Operations

Suppose base quantity of `SKU-9 = 1`:
- Offline phone taps `+1` → local snapshot `quantity=2`.
- Offline laptop taps `+1` → remote snapshot `quantity=2`.

Taking the max:

\[
\max(2,2)=2
\]

loses one intent.

Adding both snapshots:

\[
2+2=4
\]

double-counts the base.

Storing distinct deltas with IDs:

~~~~json
{
  "baseQuantity": 1,
  "operations": [
    {"operationId":"INC-A","delta":1},
    {"operationId":"INC-B","delta":1}
  ]
}
~~~~

yields, with proper deduplication:

\[
1+1+1=3
\]

### 11.1. What About Concurrent Remove and Increment?

Example:
- A clicks `REMOVE SKU`.
- B clicks `+1`.

The application must choose a policy:
- Remove-wins.
- Add-wins.
- Flag conflict for confirmation.
- A "reset generation" so stale increments do not resurrect the SKU.

Simple addition alone does not handle removals properly.

### 11.2. Checkout Is a Different Boundary

A cart can converge eventually, yet at checkout:
- Prices or stock may have changed.
- Promotions may have expired.
- Inventory is finite.
- Taxes and shipping must be recomputed.

**Cart merging reconciles user intent; checkout must verify business conditions at an authoritative source.**

## 12. Bookings: Two Confirmations for the Same Slot Cannot Be Merged

Room `R-08` has only one slot left:
- Region VN creates intent A.
- Region EU creates intent B.

A set union:

~~~~text
Bookings={A,B}
~~~~

converges cleanly, yet the business suffers a **double booking** if both A and B report `CONFIRMED`.

### 12.1. Single Authority or Allocated Rights

One design uses:

~~~~text
SlotKey = TENANT#T42#ROOM#R08#DAY#2026-12-15
~~~~

with an atomic conditional guard:

~~~~text
IF slot.status == FREE:
    slot.status=RESERVED
    slot.bookingId=B-901
ELSE:
    reject_or_waitlist
~~~~

Both concurrent requests are arbitrated at a single authoritative checkpoint.

### 12.2. Storing Intents Differs from Confirming Outcomes

You can retain both A and B as:
- Intent A.
- Intent B.
- One winner `CONFIRMED`.
- One loser `WAITLISTED`/`REJECTED`.

Never show both users `CONFIRMED` bookings merely because the system accepted local writes.

### 12.3. Escrow Rights Have Their Own Scope

When a resource is divisible (e.g., quota 100):
- Region VN holds rights for 60.
- EU holds rights for 40.
- Neither region may exceed its budget.
- Transfers of rights must preserve the total and prevent double-spending.

However, **a single indivisible slot** cannot easily be split into independent quotas without breaking the invariant.

## 13. Balances, Payments, and Ledgers

Balance is 100:
- A offline debits 70 → snapshot `balance=30`.
- B offline debits 60 → snapshot `balance=40`.

LWW keeping 30 or 40 loses one debit. Adding snapshots `30+40=70` is also wrong. Summing deltas `100−70−60=−30` catches the overdraft, yet if both debits were already confirmed, the business damage is done.

You need:
- An authoritative ledger.
- `TransactionId`/`operationId` deduplication.
- Conditional reserves or an appropriate authorization protocol.
- Reconciliation and reversal workflows.
- Refusing to confirm debits when the authority cannot verify funds.
- Auditing retries and timeouts.

**A nicely converging merge function never proves "balance is never negative."**

## 14. Security: Conflicts Between Grant and Revoke

Two concurrent changes:
- Admin A revokes `WRITE` permission.
- Offline client B grants `WRITE`.

Taking the union of permissions can reinstate revoked access. You need:
- Explicit revocation rules.
- Policy authority/epochs or versions.
- Authorization checks when applying offline operations.
- Cache and token controls.
- Auditing.
- Fail-closed behavior on sensitive endpoints.

**Permission sets are not add-only tag sets.** Never share one merge rule between user preferences and access control.

## 15. Delete–Update: Tombstones and Resurrection

Suppose A deletes `DOC-901` while offline B still holds `r12` and edits text. When B syncs:
- If the server forgets the deletion, the stale update can recreate the document.
- If clock-based LWW runs, the delete might lose erroneously.
- If siblings are kept, both the tombstone and the competing update must be preserved for the resolver.

A tombstone:

~~~~json
{
  "entityId": "DOC-901",
  "revisionId": "r13-delete",
  "deleted": true,
  "causalContext": {"A":5,"B":2},
  "deletedAt": "2026-11-14T09:00:00Z"
}
~~~~

### 15.1. Delete-Wins / Update-Wins / Manual

- **Delete-wins:** fits privacy and strict deletion policies.
- **Update-wins:** may fit collaborative docs if deletion was tentative.
- **Keep both:** retain tombstone and edit revision for user choice.
- **Soft-delete/restore:** enables intentional recovery with an audit trail.

### 15.2. Tombstone Retention

If tombstones are garbage-collected after 7 days while a device stays offline for 30 days:
- The device can send stale updates.
- No delete marker remains to block resurrection.
- Read models may recreate the deleted record.

Account for:
- Offline windows.
- Maximum replica outages.
- Log and CDC retention.
- Repair and anti-entropy.
- Snapshot and backup restores.
- Legal retention and erasure rules.

### 15.3. Erasing Personal Data

Keeping every revision forever can violate data-erasure policies. Design:
- Data deletion across source, history, indexes, caches, and backups as feasible.
- Minimal audit metadata.
- Legal hold exceptions.
- Bounded retention.
- Access control over historical siblings.

**Never use "keeping multiple versions" as an excuse to bypass erasure policies.**

## 16. Event Sourcing and Preserving Intent

Instead of overwriting final state, store commands/events:

~~~~text
BookingCreated(B-901)
GuestCountChanged(B-901,2->4)
CheckInChanged(B-901,10->15)
BookingConfirmed(B-901)
~~~~

Each event carries:
- `eventId`.
- `operationId`.
- `aggregateId`.
- `expectedAggregateVersion` or causal context.
- `schemaVersion`.
- Authorized actor/provenance.
- Business intent.

### 16.1. Advantages

- Auditing.
- Rebuilding read models.
- Capturing intent rather than snapshots alone.
- Detecting duplicates and out-of-order arrivals.
- Reconciling after failovers.

### 16.2. Not All Events Commute

Two events:
- `SetPrice(100)`.
- `SetPrice(200)`.

have no meaningful "addition." An authoritative ordered event log picks one commit order; if two regions maintain independent logs, they still require reconciliation.

### 16.3. Event Deliveries Can Duplicate

Producer retries after a lost ACK:
- The event publishes twice.
- Consumers must deduplicate by `eventId`.
- Projections need `lastAppliedVersion` or idempotent updates.
- Never assume an outbox alone gives end-to-end exactly-once delivery.

## 17. Outbox/CDC and Read Models

A pipeline:

~~~~mermaid
flowchart LR
    API["Command + conflict decision"] --> AUTH[("Authoritative NoSQL")]
    AUTH --> OUT[("Outbox / changelog")]
    OUT --> BUS["CDC / event bus"]
    BUS --> SEARCH[("Search projection")]
    BUS --> ANALYTICS[("Analytics")]
    BUS --> AUDIT[("Revision audit")]
~~~~

### 17.1. Conflict Resolution Must Commit at the Authority

Sound flow:
1. Receive command with expected version.
2. Detect stale or concurrent edits.
3. Retain candidates or apply domain resolver.
4. Validate.
5. Conditional commit.
6. Write outbox.
7. Projectors update asynchronously.

If `BookingConfirmed` publishes from an unvalidated sibling before hitting the authority, downstream services may act on an **invalid intent**.

### 17.2. Index Visibility Differs from Source Commit

The source committed `r24`, yet search still reflects `r23`. Search missing `r24` does not mean resolution failed. Define freshness SLOs and query the source when strong freshness is needed.

### 17.3. Reordering v15 Before v14

A consumer may receive:
- Version 15.
- Version 14 arriving late.

Applying in arrival order regresses state. Use `aggregateVersion`/`eventId` and handle gaps and out-of-order delivery per semantics. Never blindly discard lower-versioned events if they are needed for auditing or represent independent deltas.

## 18. Application-Level Conflict Record Model

~~~~json
{
  "conflictId": "CF-901",
  "tenantId": "T-42",
  "entityType": "Booking",
  "entityId": "B-901",
  "status": "UNRESOLVED",
  "baseRevision": "r12",
  "headRevisions": ["r13a","r13b"],
  "policyVersion": "booking-merge-v3",
  "riskClass": "BUSINESS_REVALIDATION",
  "conflictingFields": ["checkIn","guestCount"],
  "resolutionOperationId": null
}
~~~~

Possible states:

~~~~text
DETECTED
  -> AUTO_MERGE_CANDIDATE -> VALIDATING -> RESOLVED
  -> MANUAL_REVIEW -> RESOLVED
  -> ESCALATED
  -> REOPENED if new concurrent head appears
~~~~

### 18.1. Atomic Resolution

When a user chooses to merge:
- Server verifies the expected head set.
- Validates business rules.
- Writes new revision with `parents=[r13a,r13b]`.
- Writes operation ledger and outbox.
- Commits within an appropriate transaction/atomic boundary.

If a new head appeared meanwhile, CAS must reject the commit to avoid erasing the new intent.

### 18.2. Conflict Queues Must Not Grow Unboundedly

Monitor:
- Siblings per key.
- Max unresolved age.
- Bytes per conflict.
- Manual-review backlog.
- Reopened conflicts.
- High-risk domain conflicts.

Archive or quarantine stale intents per retention policy rather than silently dropping items needed for auditing or recovery.

### 18.3. Permissions for Viewing Historical Revisions

A conflict can contain content authored by multiple actors. Endpoints must verify:
- Tenant scope.
- Field-level read permissions.
- Permission to resolve.
- Policies for deleted data.
- PII retention rules.

Never let predictable `conflictId` values leak cross-tenant data.

## 19. Offline Sync API

Client queue item:

~~~~json
{
  "entityId": "B-901",
  "deviceId": "device-A",
  "operationId": "OP-901",
  "baseRevision": "r12",
  "schemaVersion": 2,
  "patch": {"checkIn":"2026-12-15"}
}
~~~~

Server may return:

~~~~json
{
  "outcome": "CONFLICT",
  "conflictId": "CF-901",
  "baseRevision": "r12",
  "currentRevision": "r13b",
  "intentRecorded": true,
  "resolutionRequired": true
}
~~~~

**`intentRecorded` does not mean the booking update is `CONFIRMED`.**

### 19.1. What Must the Client Retain?

- Stable `operationId` across retries and restarts.
- Base revision / causal token.
- Local edit intent, not merely a final full snapshot.
- Schema version.
- Sync status: unsent / ACK / PENDING / CONFLICT.
- Local queue integrity.
- A reload/rebase path when tokens expire.

### 19.2. Operation-Based vs. Snapshot-Based Sync

A snapshot:

~~~~json
{"guestCount":4,"checkIn":"2026-12-10"}
~~~~

does not tell the server which field the client actually changed.

An operation:

~~~~json
{
  "type":"SET_GUEST_COUNT",
  "value":4,
  "baseRevision":"r12",
  "operationId":"OP-77"
}
~~~~

lets the resolver understand intent. Even with operation intent, always validate room availability, price, and permissions.

### 19.3. Offline for Too Long

A client offline for six months may encounter:
- Base revision garbage-collected.
- Schema v1 retired.
- Entity deleted.
- Client permissions revoked.
- Prices/terms changed.

Return `STALE_BASE_REQUIRES_RELOAD` while preserving local edits for the user to review. Never promise every offline update can auto-merge.

## 20. Read-Your-Writes and Monotonic Reads Reduce False Conflicts

A user edits in VN and immediately reads from an EU replica:
- EU may still hold `v12`.
- The user edits based on `v12` even though the source is already at `v13`.
- Resyncing generates an unnecessary conflict.

If the API supports session/causal tokens:
- Client supplies `minVersion`.
- Reads wait or route to a sufficiently fresh replica.
- Never serve `v12` under a read-your-writes promise.

If strictly eventual:
- UI should display "last synced."
- Avoid triggering sensitive actions from stale state.
- Retain `baseRevision` to detect conflicts.

**A stale replica does not roll back an earlier committed source write.**

## 21. Java 21: Strongly Typed Update Outcomes

~~~~java
import java.util.List;

public sealed interface UpdateOutcome
        permits UpdateOutcome.Committed,
                UpdateOutcome.Conflict,
                UpdateOutcome.Rejected,
                UpdateOutcome.Unknown {

    record Committed(
            String entityId,
            String newRevision
    ) implements UpdateOutcome {}

    record Conflict(
            String entityId,
            String baseRevision,
            List<String> currentHeads,
            String conflictId
    ) implements UpdateOutcome {}

    record Rejected(
            String entityId,
            String reasonCode
    ) implements UpdateOutcome {}

    record Unknown(
            String operationId,
            String explanation
    ) implements UpdateOutcome {}
}
~~~~

### 21.1. Separate `Conflict` from `UNKNOWN`

- **Committed:** confirmed commit proof.
- **Conflict:** expected precondition or head set mismatched.
- **Rejected:** validation or invariant disallowed the change.
- **Unknown:** the request may have committed, yet the client never saw the outcome.

A network timeout after sending a write **is not proof of `REJECTED`**.

### 21.2. UI Handling

~~~~java
public String message(UpdateOutcome result) {
    return switch (result) {
        case UpdateOutcome.Committed c ->
                "Saved " + c.newRevision();
        case UpdateOutcome.Conflict c ->
                "Concurrent changes detected; choose how to merge.";
        case UpdateOutcome.Rejected r ->
                "Cannot save: " + r.reasonCode();
        case UpdateOutcome.Unknown u ->
                "Unable to verify operation outcome.";
    };
}
~~~~

Java switch pattern matching illustrates Java 21 usage; it omits localization, accessibility, and full UI workflows.

## 22. Java: Repositories and CAS

~~~~java
public interface BookingRepository {
    UpdateOutcome patch(
            String tenantId,
            String bookingId,
            long expectedVersion,
            BookingPatch patch,
            String operationId
    );

    BookingSnapshot readAuthoritatively(
            String tenantId,
            String bookingId
    );

    UpdateOutcome findOperationResult(
            String tenantId,
            String operationId
    );
}
~~~~

`BookingPatch` and `BookingSnapshot` are application-defined types.

### 22.1. Non-Atomic Read-Then-Write Is Wrong

~~~~text
current = read(B-901)
if current.version == 12:
    write(B-901, changedValue)
~~~~

Another request can commit `v13` between the read and write.

Use an atomic conditional operation:

~~~~text
UPDATE booking
SET value=..., version=13
WHERE id=B-901 AND version=12
~~~~

### 22.2. A Single Integer Version Fits Only an Ordered Authority

If VN and EU independently read `v12` and increment:
- VN produces `v13a`.
- EU produces `v13b`.

Seeing integer `13` alone cannot distinguish them. You need unique revision identities, causal context, or a single ordering authority.

### 22.3. CAS Retry on Conflict

Workflow:
1. Reload the authoritative current version.
2. Recompute intent per domain rules.
3. Validate.
4. Run CAS with the new expected current version.
5. Bound retry loops; if unmergeable, return conflict.

Never blindly resend the old payload with the new expected version just to "push past" the guard.

## 23. Java: Comparing Vector Clocks

~~~~java
import java.util.HashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class VectorClockOrder {
    private VectorClockOrder() {}

    public enum Relation {
        EQUAL, BEFORE, AFTER, CONCURRENT
    }

    public static Relation compare(
            Map<String, Long> a,
            Map<String, Long> b
    ) {
        Objects.requireNonNull(a);
        Objects.requireNonNull(b);

        Set<String> actors = new HashSet<>();
        actors.addAll(a.keySet());
        actors.addAll(b.keySet());

        boolean less = false;
        boolean greater = false;

        for (String actor : actors) {
            long av = a.getOrDefault(actor, 0L);
            long bv = b.getOrDefault(actor, 0L);

            if (av < 0 || bv < 0) {
                throw new IllegalArgumentException(
                        "negative vector clock counter");
            }

            if (av < bv) less = true;
            if (av > bv) greater = true;

            if (less && greater) {
                return Relation.CONCURRENT;
            }
        }

        if (!less && !greater) return Relation.EQUAL;
        return less ? Relation.BEFORE : Relation.AFTER;
    }
}
~~~~

Example:

~~~~java
var a = Map.of("phone", 2L, "laptop", 0L);
var b = Map.of("phone", 1L, "laptop", 1L);

var result = VectorClockOrder.compare(a,b);
// CONCURRENT
~~~~

**Limitations:**
- Does not implement increment, merge, or vector GC.
- Actor identities must be authenticated.
- Counters must prevent overflow and reuse.
- Many actors cause metadata growth.
- Does not resolve business conflicts automatically.
- Does not replace replica protocols or database transactions.

## 24. Java: Detecting Field Conflicts

~~~~java
import java.util.Map;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Set;
import java.util.Objects;

public record FieldMerge(
        Map<String, Object> merged,
        Set<String> conflictingFields
) {}

public final class ThreeWayFields {
    private ThreeWayFields() {}

    public static FieldMerge merge(
            Map<String, Object> base,
            Map<String, Object> local,
            Map<String, Object> remote
    ) {
        Set<String> keys = new HashSet<>();
        keys.addAll(base.keySet());
        keys.addAll(local.keySet());
        keys.addAll(remote.keySet());

        Map<String, Object> merged = new HashMap<>();
        Set<String> conflicts = new HashSet<>();

        for (String key : keys) {
            Object b = base.get(key);
            Object l = local.get(key);
            Object r = remote.get(key);

            boolean lc = !Objects.equals(l, b);
            boolean rc = !Objects.equals(r, b);

            if (lc && rc && !Objects.equals(l,r)) {
                conflicts.add(key);
            } else if (lc) {
                merged.put(key,l);
            } else {
                merged.put(key,r);
            }
        }

        return new FieldMerge(
                Map.copyOf(merged),
                Set.copyOf(conflicts)
        );
    }
}
~~~~

**Sample code caveats:**
- `Map.get` does not distinguish missing keys from `null` values.
- `Map.copyOf` rejects `null` values.
- Nested objects and lists need dedicated semantics.
- Does not validate cross-field invariants.
- Does not handle domain commands or side effects.
- Does not commit atomically.
- Contains no causal metadata.

This is a **structural illustration**, not a production-ready resolver. In a real system, patch operations require presence semantics and validation.

## 25. Resolution Requests Require Idempotency

User chooses to merge:
- Server commits `r24`.
- ACK is lost.
- Client retries.

If each retry mints a new `resolutionOperationId`:
- Duplicate revisions or notifications may be created.
- Side effects can repeat.

The request should carry:

~~~~json
{
  "resolutionOperationId": "RESOLVE-901",
  "conflictId": "CF-901",
  "expectedHeadRevisions": ["r23a","r23b"],
  "decision": "MERGE",
  "resultFingerprint": "sha256:..."
}
~~~~

Server:
1. Check whether `operationId` already has a stored outcome.
2. Same ID + different payload → conflict.
3. Validate expected heads are still current.
4. Validate schema and business rules.
5. Commit revision + ledger + outbox within an appropriate atomic boundary.
6. Retrying with the same ID returns the prior result.

**Conflict resolution itself can encounter conflicts or lost ACKs.** No write path is exempt from retry/idempotency handling.

## 26. Merge Rules Must Be Deterministic and Versioned

If two replicas independently merge the same sibling set A/B, we want:
- Event arrival order does not alter the outcome.
- Replays produce no new side effects.
- Duplicate events do not change the result.
- Serialization, numeric precision, and timezones remain consistent.

Record:
- `policyId`.
- `policyVersion`.
- `schemaVersion`.
- Revision lineage.
- Decision operator / authority.
- `operationId` / result.

### 26.1. Random Winners and System Clocks

If a resolver randomly picks A or B on each replica, replicas can diverge. Whenever a nondeterministic choice is needed, route the decision through **one authority**, record it as an event/version, and replay that exact outcome.

### 26.2. Replaying Under a New Policy

Policy v1 was add-wins; policy v2 is remove-wins:
- Replaying the same history can produce a different state.
- Migrations need explicit version cutovers and checkpoints.
- Audits must know which policy decided each historical point.
- Never silently swap policies and rebuild projections expecting identical outcomes.

### 26.3. Tie-Breakers

A tuple `(sequence,operationId)` can be deterministic under a specific protocol. Yet determinism alone only ensures convergence; prove **the rule is acceptable to the domain**.

## 27. Multi-Leader and Leaderless Systems

Two regions accept writes independently:

~~~~text
VN: r12 -> r13a
EU: r12 -> r13b
         |
     network heals
         v
   replication exchanges revisions
         |
   conflict resolution
~~~~

Benefits:
- Lower latency for certain local/offline writes.
- Can accept intents when another region is unreachable.
- Higher write availability under certain fault models.

Trade-offs:
- Conflict metadata and anti-entropy overhead.
- Complex domain rules.
- Cross-region uniqueness and inventory invariants.
- Delete and tombstone handling.
- Replay and reconciliation.
- Users in different regions can observe different states temporarily.

### 27.1. Automatic LWW Does Not Eliminate Business Conflicts

The engine picks a winner and the app sees only one value. Losing intents can vanish unless a separate history is kept. **`ConflictCount=0`** on a dashboard proves nothing about lost updates.

### 27.2. Accepting Intent Differs from Confirming Business Outcomes

You can accept draft or cart updates offline, yet bookings or payments require an authority or explicit constraints before returning `CONFIRMED`.

## 28. Quorums/Consensus and Conflicts

A consensus-backed aggregate can serialize writes:
- Leader/authority accepts commands.
- Commits per protocol.
- CAS rejects stale clients.
- Prevents two contenders from confirming the same slot.

Yet you still face:
- Optimistic concurrency conflicts.
- Offline client edits based on stale revisions.
- Business validation conflicts.
- External payment side effects.
- Read replica and search lag.
- Unknown ACKs.

**Consensus decides order; it does not replace domain rules deciding which commands are valid.**

### 28.1. Do Not Use Eventual Reads to Resolve Against the Latest Copy

A follower or search index may return `v12` while the source is already at `v13`. Resolvers must read authoritative/sufficiently fresh state per contract rather than treating an eventual query as proof of no conflict.

### 28.2. Multi-Shard Transactions

A business flow writes:
- Inventory.
- Order.
- `OperationResult`.
- Outbox.

Even if each individual write uses a quorum, together they are not automatically all-or-nothing. You need transactions or a workflow with explicit compensation and reconciliation.

## 29. MongoDB: Version Fields and Application History

MongoDB supports atomic conditional single-document updates per its API, as well as transactions within supported scopes. Applications can use an explicit version field.

Data:

~~~~json
{
  "_id":"B-901",
  "tenantId":"T-42",
  "version":12,
  "guestCount":2
}
~~~~

Java driver example:

~~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class BookingMongoVersioned {
    private final MongoCollection<Document> bookings;

    public BookingMongoVersioned(MongoCollection<Document> bookings) {
        this.bookings = bookings;
    }

    public boolean changeGuestCount(
            String tenantId,
            String bookingId,
            long expectedVersion,
            int guestCount
    ) {
        UpdateResult result = bookings.updateOne(
                and(
                        eq("_id",bookingId),
                        eq("tenantId",tenantId),
                        eq("version",expectedVersion)
                ),
                combine(
                        set("guestCount",guestCount),
                        inc("version",1L)
                )
        );
        return result.getMatchedCount() == 1L;
    }
}
~~~~

### 29.1. What Does CAS Protect?

Given two concurrent updates with `expectedVersion=12`, once one increments `version` to 13, the other no longer matches. It will not silently overwrite.

### 29.2. What Does CAS Not Solve?

- Business invariants across other documents.
- Retaining revision history when overwriting in place.
- Automatically storing all siblings.
- Protecting external payments.
- Resolving lost ACKs / idempotency.

### 29.3. `matchedCount=0` Has Multiple Causes

The document may not exist, belong to another tenant, be deleted, or have a stale version. Never leak whether another tenant's record exists when explaining a conflict.

### 29.4. Lost ACK

If `v12 → v13` committed and its ACK was lost, retrying `v12` returns `matchedCount=0`. An operation ledger is required to look up the prior outcome rather than creating a brand-new intent.

## 30. Cassandra: Ordinary LWW Writes vs. LWT

In Cassandra, ordinary storage writes have specific timestamp, tombstone, and conflict semantics; it does not automatically return all siblings like an application multi-value register.

- Normal `QUORUM` does not mean every write goes through a single Raft replicated log.
- LWT / conditional updates have separate APIs and serial consistency levels.
- Client-generated timestamps must be handled carefully.
- Tombstones, repair, and retention govern delete-resurrection risk.

Illustrative CAS under an appropriate schema:

~~~~sql
UPDATE bookings
SET guest_count = 4, version = 13
WHERE tenant_id = 'T-42'
  AND booking_id = 'B-901'
IF version = 12;
~~~~

When the condition is not applied, handle the conflict; on timeout, treat as `UNKNOWN`. Never retry the same stale version indefinitely.

### 30.1. Do Not Treat Collection Types as Guaranteed CRDTs

CQL `set`/`list`/`map` have their own update semantics and do not automatically provide offline add-wins/remove-wins convergence or inventory-safe transactions. Model domain operations explicitly.

### 30.2. If Siblings Are Needed

Store application revisions/history and reconcile via an explicit authority/workflow rather than assuming ordinary cell overwrites preserve losing versions.

## 31. DynamoDB: `ConditionExpression`, Transactions, and Global Replication

A conditional `UpdateItem` can verify an expected version:

~~~~text
ConditionExpression:
    #version = :expected

UpdateExpression:
    SET #guestCount = :newCount,
        #version = :nextVersion
~~~~

If the condition fails, do not auto-retry identically like a transient error; re-read and apply domain policy.

### 31.1. Transactions Differ from a Revision DAG

`TransactWriteItems` protects multiple items within API limits, yet does not automatically retain history or siblings. If two offline intents must be preserved, the application must store revisions or conflict records.

### 31.2. Global Tables Depend on Mode

Multi-region modes and features have different consistency and replication behaviors by configuration. Never assume every global-table deployment offers:
- Global linearizable writes.
- Cross-region atomic uniqueness.
- Identical LWW/conflict policies.
- Strong reads in every region.

Verify the exact authority and replication mode.

### 31.3. GSIs Can Be Stale

GSIs update asynchronously per contract. Never conclude a conditional source write failed to commit simply because a GSI does not show the item yet.

## 32. Redis: Optimistic Concurrency and Limits

Redis `WATCH`/`MULTI`/`EXEC` supports optimistic updates within its scope:

~~~~text
WATCH booking:B-901
GET booking:B-901
# read version=12, compute patch
MULTI
SET booking:B-901 <new-value-version-13>
EXEC
~~~~

If the key changes before `EXEC`, the optimistic transaction aborts per `WATCH` semantics.

However:
- You must handle CAS conflicts.
- Multi-key Redis Cluster commands have same-slot constraints.
- `WATCH` does not maintain siblings, history, or CRDTs.
- Failover durability follows separate policies.
- External payments live outside Redis transactions.

### 32.1. An Atomic Lua Script Is Not a Global Workflow Transaction

A script on one node/slot does not atomically coordinate a MongoDB Order, a payment provider, and keys on other Redis slots.

### 32.2. Offline Intents Still Need Metadata

A late-arriving `SET` does not tell the server which fields changed or which revision the client saw. Operation and version context must be modeled in the application.

## 33. CouchDB: Revisions and Conflict Visibility

CouchDB illustrates revision trees and replication conflicts, where competing leaf revisions can exist. There may be:
- A winning revision served by default reads per policy.
- Conflicting revisions retrievable and resolvable via dedicated APIs.
- Revision ancestry revealing conflict lineage.

**The engine-selected winning revision is not automatically business truth.** A booking or access grant still requires domain authority.

### 33.1. Revision Tokens Are Not Timestamps

Engine revision IDs/tokens carry internal semantics; never treat "a larger ID" as proof of causality or business recency.

### 33.2. Retaining History Does Not Exempt Retention Policies

If a document contained PII slated for deletion, evaluate conflict branches, revision histories, backups, and replicated copies.

## 34. Riak-Style Siblings and Causal Context

Some distributed key-value systems, historically such as Riak, use **siblings** paired with vector or dotted version metadata.

Typical flow:
1. Client reads value + context.
2. Client edits and writes back carrying the observed context.
3. If concurrent with other writes, the system retains multiple siblings.
4. Resolver reads and writes a revision covering those siblings.

If a client reads A yet **drops the context**, the server cannot tell B intended to supersede A, spawning unnecessary siblings.

Dotted version vectors represent events and causality more efficiently in some models. Never improvise them from a couple of counters while ignoring actor lifecycles, retention, membership, and deduplication.

## 35. Handling `UNKNOWN` After a Resolution Commit

Timeline:

~~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as Conflict API
    participant DB as NoSQL authority
    C->>API: Resolve CF-901, opId RES-901
    API->>DB: Conditional commit r24 + ledger
    DB->>DB: Commit
    DB--xAPI: ACK lost
    API-->>C: UNKNOWN
    C->>API: Query/retry same RES-901
    API->>DB: Find operation result
    DB-->>API: COMMITTED r24
    API-->>C: COMMITTED r24
~~~~

**A timeout does not prove rollback.** Never mint `RES-902` simply because the client missed the ACK.

### 35.1. Idempotency Scope

Specify:
- Within which tenant/entity/workflow is `operationId` unique?
- How is same ID + different payload handled?
- How long is the ledger retained?
- Can it migrate across shards or regions?
- Do retries from another device receive the prior result?
- How are concurrent requests with the same ID serialized?

### 35.2. Reading a Stale Replica Is Insufficient

If a client queries eventual search and misses `r24`, it cannot assume `r24` did not commit. Query authoritative operation results with appropriate read consistency.

## 36. Conflict Monitoring Must Measure Lost Intent Too

| Metric | Meaning |
| --- | --- |
| Conflict rate / 1,000 writes | Prevalence of concurrent edits |
| Siblings per key p95/max | Metadata and payload growth |
| Oldest unresolved age | Conflict backlog age |
| Auto-merge rate | Share of conflicts resolved automatically |
| Manual review count/time | UX and operational load |
| Reopened conflict count | Resolutions racing with new heads |
| Lost-update incidents | Silent overwrites |
| Business invariant violations | Domain-invalid merges |
| Duplicate operation effects | Retry/dedup failures |
| Tombstone resurrections | Delete/retention bugs |
| Schema incompatibility | Incompatible offline clients |
| Commit-to-index visibility | Projection lag |
| Conflict resolution p99 | Save/resolve latency experience |
| Audit completeness | Whether decisions remain traceable |

### 36.1. Do Not Count `ConflictException` Alone

An auto-LWW system can report `conflict=0` while silently losing updates constantly. Measure:
- User reports.
- Revision comparison histories.
- Business anomalies.
- Dropped unresolved intents.
- Number of field edits superseded.

### 36.2. Securing Metrics and Logs

Never put every `entityId`, `userId`, or `operationId` into metric labels. Group by entity type, policy version, region, shard, and top-N; keep granular details in access-controlled traces and logs.

## 37. Fault Injection: Validating All Three Strategies

| Scenario | How to Simulate | Correctness Criterion |
| --- | --- | --- |
| Two writers, same field | Same base, two differing values | Conflict or evidence-backed domain winner |
| Two writers, disjoint fields | Name/phone | Merge only if fields are independent |
| Cross-field dependency | `room`/`guestCount` | Never produce an invalid booking |
| Clock skew | One client +30 minutes fast | Never infer false causal order |
| Delete–update | Tombstone + stale offline edit | No resurrection outside policy |
| Two-region partition | Concurrent accepted intents | Clean convergence, no double confirmation |
| CAS race | Two requests expecting `v12` | No silent lost updates |
| ACK lost after commit | Drop resolution response | Retry with same `opId` returns prior result |
| New head during review | C edits while A/B resolve | Expected-head guard rejects stale resolution |
| Duplicate CDC event | Deliver `eventId` three times | Single logical effect |
| Out-of-order events | `v15` then `v14` | Projection does not regress outside contract |
| Old schema client | `v1` payload sent to `v2` server | Upcast or reject; never drop fields blindly |
| Tombstone GC | Offline replica returns | Deleted record does not resurrect |
| Security revoke/grant | Concurrent ACL edits | Revoked access is not wrongly restored |
| Double booking | Two regions book same slot | At most one `CONFIRMED` |
| Concurrent wallet debits | `100−70` and `100−60` | Never confirm violating invariant |
| Index outage | Pause indexer | Source truth unaffected by stale index |
| Hot-key conflict storm | Many clients racing CAS | Bounded retries, clear conflict UX, p99 within SLA |
| Reshard during resolution | Move ownership authority | Ledger/heads neither lost nor duplicated |
| Privacy erasure | Delete revisions/backups per policy | No leaked stale PII |

### 37.1. What Test Histories Must Record

- `operationId` / `revisionId` / `parentIds`.
- Causal context or `expectedVersion`.
- Invoke and return timestamps.
- Result: `COMMITTED` / `CONFLICT` / `REJECTED` / `UNKNOWN`.
- Source region, shard, and authority.
- Final version heads.
- Business invariant checks.
- Event and checkpoint IDs.
- Recovery and retention boundaries.

Never classify a timeout as a failed write in a history checker when the client outcome was unknown.

### 37.2. Synthetic Benchmark

~~~~yaml
experiment: nosql-conflict-retain-report-merge
actors:
  devices: 1000
  regions: [VN, EU, US]
entities:
  - profile
  - shopping_cart
  - booking
  - inventory
  - access_policy
workload:
  operations:
    - read
    - offline_patch
    - conditional_update
    - delete
    - resolve_conflict
    - replay_projection
  concurrentEditSharePercent: 20
policies:
  - keep_siblings
  - reject_stale
  - three_way_merge
  - domain_merge
  - lww_for_allowed_fields_only
faults:
  - region_partition
  - lost_commit_ack
  - clock_skew
  - out_of_order_delivery
  - offline_client_30_days
  - tombstone_gc_boundary
measure:
  - conflict_count_and_age
  - sibling_count_and_bytes
  - lost_update_rate
  - auto_merge_success
  - invalid_domain_merge
  - double_booking
  - duplicate_operation_effects
  - tombstone_resurrections
  - resolution_p99
  - projection_freshness
~~~~

This is an illustrative specification, not a configuration file executed directly by a NoSQL engine.

## 38. Runbook When the Conflict Backlog Grows

### Step 1 — Quantify Scope

- Which entities, tenants, and regions are affected?
- How many conflicts, what is the oldest age, and how many siblings per key?
- Was there an offline sync burst or region recovery?
- Was a new schema or merge policy recently deployed?
- Are clients omitting `baseRevision`?

### Step 2 — Classify

- Same-field conflicts.
- Field-disjoint auto-merge candidates.
- Delete/update races.
- High-risk booking, inventory, security, or financial items.
- Duplicate or late events.
- Incompatible schemas.

Never auto-merge everything merely to shrink a dashboard counter.

### Step 3 — Stop New Conflicts at the Source

- Fix clients dropping causal tokens.
- Enable read-your-writes on edit paths where feasible.
- Never use stale search results as a base.
- Enforce stable `operationId` and bounded retries.
- Apply admission control / backoff for offline sync bursts.
- Clarify routing and authority rules.

### Step 4 — Resolve

- Auto-merge categories proven safe.
- Run domain validation before commit.
- Enforce CAS on expected head sets.
- Route high-risk cases to manual review.
- Audit policy versions.
- Quarantine malformed or obsolete-schema edits.

### Step 5 — Resynchronize

- Verify CDC checkpoints.
- Replay or rebuild indexes where needed.
- Verify tombstone retention.
- Reconcile sources against projections.
- Throttle backfills to avoid noisy-neighbor impact.

### Step 6 — Close the Incident

- Conflict backlog back within threshold.
- Zero lost updates, duplicate bookings, or double debits.
- Zero delete resurrections.
- Sync p99 and freshness meeting SLOs.
- Tenant and security isolation verified.
- Postmortem covering clients, causality, and rules completed.

## 39. Common Misconceptions

1. **"With replication, the database resolves every conflict properly."** Convergence differs from domain correctness.
2. **"The newest timestamp is the latest user intent."** Lacks causal proof.
3. **"Arriving last at the server means the client saw the earlier copy."** Networks reorder traffic.
4. **"Vector clocks know the right price."** They only track causality.
5. **"Lamport clocks detect all concurrent writes."** False.
6. **"MVCC means clients always see siblings."** Internal MVCC differs from a conflict API.
7. **"Keeping revisions automatically gives authoritative state."** Heads and resolution are still needed.
8. **"LWW raises zero conflicts, so it is safe."** It can silently lose updates.
9. **"Different fields can always merge."** Cross-field invariants exist.
10. **"Unioning all sets is always safe."** Removal and ACL semantics differ.
11. **"Counter CRDTs keep stock non-negative."** Not without allocated rights or an authority.
12. **"Cart merging is the same as checkout."** User intent differs from finite-resource reservation.
13. **"Two differently ID'd orders cannot conflict."** They can compete for the same slot or inventory.
14. **"Atomic increments are exactly-once."** ACK loss plus retry can increment twice.
15. **"DELETE means no record left, so no tombstone needed."** Stale replicas can resurrect it.
16. **"Short tombstone TTLs are always better."** Breaks recovery for long-offline clients.
17. **"409 and 412 are identical."** Precondition mismatch vs. domain conflict.
18. **"On 412, just swap in the new `expectedVersion` and `PUT` again."** Ignores intent and invariants.
19. **"The UI only needs to say 'Save failed'."** Risks discarding local user edits.
20. **"Once resolved, no new head can appear."** Concurrent writes can still race.
21. **"Resolutions don't need an `opId`."** ACKs can still be lost.
22. **"Missing from search means the source didn't commit."** Indexing is asynchronous.
23. **"Reading any follower is fresh enough to merge."** Follower reads can be stale.
24. **"Event logs never receive duplicates."** Delivery and replay can duplicate events.
25. **"A global integer version suffices for multi-leader."** Two regions can both mint `v13`.
26. **"Same version number means same content."** Unique revision IDs and lineage are needed.
27. **"New schemas can just drop old fields."** Can discard semantic intent.
28. **"A random winner still converges."** Replicas can pick different winners.
29. **"Merge policies don't need versioning."** Replays produce inconsistent outcomes.
30. **"Manual resolutions can skip validation."** Never.
31. **"Single-document atomicity makes cross-shard workflows atomic."** False.
32. **"Cassandra `QUORUM` is equivalent to LWT."** False.
33. **"All DynamoDB global table configurations share the same conflict policy."** False.
34. **"Redis `WATCH` automatically stores history."** False.
35. **"CouchDB's winning revision is automatically business truth."** False.
36. **"Keeping siblings means keeping PII forever."** Must obey retention and erasure rules.
37. **"Zero conflict rate proves zero lost updates."** LWW can hide conflicts.
38. **"More automatic version merging is always better."** High-risk operations require authority.
39. **"Having operation intent removes the need for idempotency."** Retries still need deduplication.
40. **"Client-sent causal tokens are unconditionally trustworthy."** Authentication and integrity checks are required.

## 40. Exercise: Multi-Region Profile and Booking Synchronization

Suppose a SaaS operates across:
- VN, EU, US.
- Profile edits accepted while offline.
- Bookings `CONFIRMED` only at an authoritative source.
- Search updated asynchronously.
- Clients offline up to 30 days.
- `Transaction` / `OperationResult` stored in the NoSQL source.
- Bounded audit/PII retention.
- Java 21 service tier.

### Part A — Two Disjoint-Field Edits

Base `r10`:

~~~~json
{"name":"An","phone":"111","notifications":["EMAIL"]}
~~~~

Phone changes `phone` to `222`. Laptop adds `PUSH` to `notifications`. Both start from `r10`.

1. Draw the revision DAG.
2. Are the two updates concurrent or sequential?
3. What can be auto-merged?
4. Which policy should govern adding/removing `notifications`?
5. Construct the merged revision carrying both parent IDs.

### Part B — Same-Field Conflict

Phone sets `name="Bình"`; laptop sets `name="Bảo"`, both from `r10`.

1. What does LWW lose?
2. Sketch the base/local/remote UI.
3. How do `ETag` / `If-Match` detect this?
4. When the user clicks resolve and the ACK is lost, which `operationId` is needed?
5. Why does search not showing the update yet fail to prove resolution failed?

### Part C — Vector Clocks

Given:

~~~~text
V1={A:3,B:1,C:0}
V2={A:2,B:2,C:0}
V3={A:3,B:2,C:1}
~~~~

1. Relationship between V1 and V2?
2. V1 and V3?
3. V2 and V3?
4. Which pair is concurrent?
5. Which components must the vector retain after observing both V1 and V2?

**Hint:** V1 and V2 are concurrent; V3 is causally after both in this example.

### Part D — Delete/Update

VN deletes `DOC-9` at `r13a`. Offline EU edits `r13b` based on `r12`.

1. What does delete-wins yield?
2. How must keep-siblings retain the tombstone?
3. If the offline window is 30 days while tombstones GC after 7 days, what is the risk?
4. How does privacy erasure alter the policy?
5. How must a user restore be modeled as a fresh operation?

### Part E — Booking Slot

Two guests both book `R-08` for December 15.

1. Why is union-merging both bookings wrong?
2. What does the slot conditional guard protect?
3. Distinguish a booking intent from a confirmed booking.
4. How must retries on lost ACKs preserve `operationId`?
5. How do escrow rights help divisible quotas while failing to fit a single indivisible slot?

### Part F — Shopping Cart

Base `SKU-9 quantity=1`. Two devices tap `+1`.

1. What is `MAX` of the two snapshots?
2. What is `SUM` of the two snapshots?
3. What is the expected correct result using delta operations with IDs?
4. How should a concurrent remove and increment be handled?
5. Why must checkout still check stock?

### Part G — Java

Design:
- `UpdateOutcome` sealed interface.
- CAS with `expectedVersion`.
- `GET` current heads API.
- `POST` resolve conflict API.
- `ResolutionOperationId` ledger.
- Domain validator.
- Retrying `UNKNOWN` without creating duplicates.

Clearly explain how `Conflict` differs from `Unknown`.

### Part H — Engine Comparison

Build a table covering:
- MongoDB version fields / transactions.
- Cassandra ordinary timestamp writes vs. LWT.
- DynamoDB conditional writes / global replication.
- Redis `WATCH`.
- CouchDB revision trees.

For each engine, state **whether it exposes siblings natively**, how CAS works, how application history is stored, and how lost ACKs are handled.

### Part I — Fault Injection

Design tests for:
1. Two writers, same base / same field.
2. Two writers, disjoint fields.
3. Clock skew +30 minutes.
4. Delete vs. update.
5. Out-of-order CDC.
6. Duplicate `eventId`.
7. Lost resolution ACK.
8. New head during review.
9. Offline beyond retention.
10. Permission revoke vs. grant.
11. Leader failover during CAS.
12. Search index lag.

For each test, record:
- Expected outcome.
- Business invariant.
- Source truth.
- Head/revision context.
- Pass/fail evidence.

### Part J — Critique

A colleague proposes:

> "Just take the latest timestamp, merge differing JSON fields, and never bother the user. On DELETE, remove the key right away—no tombstone needed. If a record is missing from search, just retry creating a new record."

Critique this using causal ordering, field dependencies, lost updates, tombstone resurrection, source vs. index distinction, idempotency, and business correctness.

### Solution Direction

A sound design can:
- Retain **base/local/remote** or siblings while concurrency remains unresolved.
- Use CAS/ETags to catch stale writes at the authority.
- Auto-merge **independent fields that pass domain validation**.
- Report conflicts on same-field or high-risk edits.
- Use CRDTs where semantics permit—never casually for stock, bookings, or balances.
- Align tombstone retention with offline and repair windows.
- Commit resolutions with expected heads, `operationId`, and outbox events.
- Monitor conflict age, lost updates, duplicate effects, projection lag, and invariants.

## 41. Pre-Production Design Checklist

1. **Which entities allow concurrent or offline writes?**
2. **What are the causal context and revision tokens?**
3. **Do you distinguish concurrent updates from causally later ones?**
4. **Do clients persist `baseRevision` and stable `operationId`?**
5. **Are reads used for resolution sufficiently fresh?**
6. **Which fields are permitted to use LWW?**
7. **Which fields require retaining siblings or history?**
8. **Is there a clear conflict API and UX?**
9. **Are `ETag` / `If-Match` / `409` / `412` semantics consistent?**
10. **Do CAS or transaction guards prevent lost updates?**
11. **Do field merges distinguish missing, null, and remove?**
12. **Does domain validation run after structural merging?**
13. **Do shopping carts and inventory use separate semantics?**
14. **Do booking slots use an authority or rights protocol?**
15. **Do financial flows use ledgers and idempotency?**
16. **Do ACL revocations follow a fail-safe policy?**
17. **Do deletes emit tombstones preventing resurrection?**
18. **Is tombstone retention long enough for offline and repair windows?**
19. **Does privacy erasure cover revisions and backups?**
20. **Do resolution requests carry idempotency keys and fingerprints?**
21. **Is the expected-head set verified atomically?**
22. **Are schema and policy versions persisted?**
23. **Is the resolver deterministic on replay?**
24. **Do CDC consumers handle deduplication and out-of-order events?**
25. **Do read models have explicit freshness SLOs?**
26. **Are sibling counts and metadata growth bounded?**
27. **Are conflict review, escrow, and quarantine operationally supported?**
28. **Do metrics track lost updates and invalid merges, not conflict counts alone?**
29. **Are authorization and tenant isolation enforced when viewing revision history?**
30. **Have you fault-injected partitions, clock skew, ACK loss, and tombstone GC?**

**Conclusion:** When NoSQL replicas and offline devices edit the same object concurrently, **the newest timestamp** should never be treated as the sole answer. **Retaining multiple versions** protects unarbitrated intents, **reporting conflicts** keeps clients and users from silent overwrites, and **domain-aware merging** automates reconciliation only where both semantics and invariants hold. Causal metadata, vector clocks, version tokens, and ETags/CAS help detect and control contention; CRDTs aid convergence in fitting domains; yet bookings, inventory, finance, and access control still require an authority or an appropriate rights-allocation protocol. Every resolution must be **a newly validated commit carrying lineage and an `operationId`**, while also accounting for tombstones, ACK-loss retries, CDC lag, and schema evolution. Validate your design against **concurrent edit histories, partitions, clock skew, duplicate deliveries, delete resurrection, and business invariants**—not merely API success rates.
