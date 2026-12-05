# Idempotency Before Retrying Write Operations

## 1. Sending a Request Once Does Not Mean Executing Once

In the **SPRING_DATA_COUCHBASE** module, applications build their Couchbase access layer using Spring Data document mapping, repositories, `CouchbaseTemplate`, SQL++ queries, bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive API choices to ensure performance, consistency, and operability. In the **Error Handling** chapter, the most important question before retrying a write is not "is this exception retryable?", but rather:

> **If the server already applied the first write while the client never received the response, will resending the same intent produce duplicate effects or overwrite newer data?**

For example, suppose an application calls:

```java
orders.mutateIn(orderId, List.of(
    MutateInSpec.increment("stats.ship_attempts", 1),
    MutateInSpec.arrayAppend(
        "history", List.of(shippingEvent))
));
```

Couchbase may have persisted the counter and event before the network dropped ahead of the client receiving the response. An unconditional retry increments the counter a second time and appends a duplicate event. Conversely, simply giving up is insufficient: the application still does not know whether the command ran.

This lesson designs **idempotency** from the perspective of a **business command**, tying together SDK retries, CAS/`@Version`, Sub-document atomicity, SQL++, transactions, auditing, and reactive APIs.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **request retransmission**, **server-side mutation**, **idempotent effect**, **at-most-once**, **at-least-once**, and **exactly-once effect**.
2. Identify which operations are safe to repeat and which are not; spot concurrency assumptions, TTL effects, and external side effects.
3. Assign a stable **operation ID / idempotency key** per business command and detect key reuse with altered payloads.
4. Use `lookupIn`/`get` with CAS to re-evaluate before writing and reconcile after ambiguous timeouts.
5. Bundle state, audit fields, operation markers, and history in one atomic `mutateIn` on a document.
6. Understand the limits of `last_operation_id`, duplicate keys, and read-before-write checks.
7. Design a **dedup ledger** with transactions when writing multiple documents and an outbox for systems outside Couchbase.
8. Write bounded retries for reads and conditional workflows without blindly retrying `increment`/`arrayAppend`.
9. Test crashes, response loss, concurrent requests, key conflicts, transaction ambiguity, and reactive re-subscriptions.
10. Choose appropriate TTL, retention, security, metrics, and reconciliation policies.

## 2. Running Business Example: Transitioning an Order to `SHIPPED`

Suppose bucket `shop`, scope `sales`, collection `orders` holds key `order::1001`:

```json
{
  "_class": "order-document",
  "schema_version": 2,
  "state": "READY",
  "customer_id": "customer::42",
  "shipping": {
    "tracking_code": null
  },
  "stats": {
    "status_changes": 4
  },
  "modified_at_ms": 1795104000000,
  "modified_by": "checkout-service",
  "last_operation_id": "",
  "history": [
    {"event_id": "evt::1001::ready", "state": "READY"}
  ]
}
```

Client sends command:

```json
{
  "orderId": "order::1001",
  "operationId": "ship-order::01JABCXYZ",
  "trackingCode": "VN123456",
  "requestedBy": "shipping-service"
}
```

*Production must derive the actor from an authenticated identity; `requestedBy` inside the illustrative payload must never be trusted directly.*

The system wants to guarantee:

- If this command arrives multiple times due to retries or duplicate messages, the order transitions **only once for that intent**.
- Counter `stats.status_changes` increments only once.
- History contains a single event for this command.
- Audit timestamp/actor are persisted alongside the state change.
- Another command with a different operation ID is evaluated against the **state machine** rather than treated as a duplicate.
- If the response never reaches the client, status can be queried and the system **never declares success or failure without evidence**.

### 2.1. Two races to handle

**Same-intent race:** two retries carrying the same `operationId` hit two different pods.

**Different-intent race:** pod A tries to ship, pod B tries to cancel, or pod C updates a related field.

A marker alone or an in-memory `if (state == READY)` check is insufficient; atomicity and concurrency must be enforced at Couchbase.

## 3. Exact Definition: Idempotency at Which Layer?

In mathematics, a transformation `f` is idempotent if:

\[
f(f(x)) = f(x).
\]

For instance, "set state to `SHIPPED`" looks idempotent when considering only **a single state value**. Yet a business operation usually transforms **multiple components**:

```text
T = (order.state,
     order.history,
     order.stats.status_changes,
     order.modified_at_ms,
     inventory.available,
     payment.charge,
     emittedEvents)
```

If the same command sets `state` to `SHIPPED` while also incrementing a counter, appending an event, sending an email, or charging a card, the **overall effect** is no longer idempotent.

### 3.1. Identical final record content is not enough

```java
orders.upsert(id, sameBody);
```

Two calls may send identical JSON bodies, yet:

- The document's CAS changes.
- TTL may reset per options/bucket policy.
- Another writer may update the document between attempts and get overwritten.
- Spring auditing/callbacks may generate fresh timestamps.
- Events/messages or external payments may fire twice.
- Triggers/event consumers may observe two distinct mutations.

**Idempotency must be defined across all business-meaningful effects**, spanning all participating systems—not merely the final assignment.

### 3.2. Five terms to distinguish

| Term | Meaning | Does NOT imply |
| --- | --- | --- |
| At-most-once delivery | System attempts not to send a command more than once | Does not guarantee the command ran. |
| At-least-once delivery | May resend to increase delivery probability | Does not prevent duplicate effects. |
| Idempotent effect | Repeating the same command adds no extra effect beyond intended outcome | Does not automatically stop concurrent business conflicts. |
| Atomic mutation | One request commits all specs on a document or none | Does not give exactly-once across two requests. |
| Exactly-once business effect | One intent produces at most one recognized effect with confirmation/completion tracking | Does not mean the transport only transmitted once. |

In distributed systems, teams combine **at-least-once delivery + idempotent consumers + deduplication + reconciliation** to achieve effectively exactly-once outcomes within a **defined boundary**.

## 4. Why Do Timeouts Create Idempotency Hazards?

The Couchbase Java SDK request lifecycle has these stages:

1. **Pre-dispatch:** not yet sent to an endpoint.
2. **Dispatch:** request placed on the network; the server may receive it.
3. **Response:** client receives definite success or explicit error.

```mermaid
flowchart TD
    A["Service sends mutation"] --> B["SDK dispatch"]
    B --> C{"Server applied?"}
    C -->|"No"| D["Not committed"]
    C -->|"Yes"| E["Document committed, CAS changed"]
    D --> F{"Response reaches client?"}
    E --> F
    F -->|"Yes"| G["Client knows outcome"]
    F -->|"No"| H["Unknown outcome / ambiguous timeout"]
    H --> I["Readback / ledger / reconciliation"]
    I --> J{"Sufficient evidence?"}
    J -->|"Already applied"| K["Return completed result"]
    J -->|"Not applied + safe"| L["Consider conditional retry"]
    J -->|"Insufficient"| M["Keep pending, continue reconciling"]
```

### 4.1. `AmbiguousTimeoutException`

Per the Java SDK, this signals the client **cannot be sure** whether the request caused side effects—for example when the server committed and the response was lost. For mutations containing increments/appends, **never retry identically** based on this exception alone.

### 4.2. `UnambiguousTimeoutException`

The SDK determined the request could not have caused side effects in context. This makes KV-level retries safer, yet you must still check:

- Did earlier steps in the business workflow cause external side effects?
- Do deadlines, quotas, and concurrency budgets still allow retrying?
- Were inputs or configs changed?
- Was domain state mutated outside the KV request?

### 4.3. `RequestCanceledException`

Never equate cancellation with "no write occurred". The SDK may cancel due to `RetryStrategy`, backpressure, shutdown, or lifecycle rules; whenever data may have been dispatched, policies must still assess request/outcome certainty.

### 4.4. The SDK already has default retries

Java SDK 3 defaults to `BestEffortRetryStrategy` with conservative `RetryReason`/idempotence rules. After the SDK retries and times out, slapping `retryWhen(Retry.indefinitely())` in application code amplifies load. Domain idempotency **complements**, rather than replacing, SDK safeguards.

## 5. Operation Matrix: Effects Under Repetition

| API / intent | What can happen on repeat? | Default decision |
| --- | --- | --- |
| `get` / `lookupIn` / `exists` | No side effects, though later reads may see newer snapshots | Budgeted retry. |
| `insert(key, value)` | First creates key; repeat throws `DocumentExists` | Use key to claim when appropriate; verify payload/owner. |
| `upsert(key, value)` | Overwrites value, alters CAS/TTL; clobbers other writers | Never treat as domain-idempotent without proof. |
| `replace(key, value)` without CAS | Repeat can overwrite newer state | Require CAS/preconditions. |
| `replace` with stale CAS | Repeat normally conflicts; must reload | Never swap CAS blindly to force success. |
| `remove(key)` | Repeat may throw `DocumentNotFound` | Never equate NotFound with "my prior command succeeded". |
| `MutateInSpec.upsert("state", "SHIPPED")` | Same field value, yet metadata/events may still change | Evaluate total business effect. |
| `MutateInSpec.insert(path, value)` | Inserts only if path missing; repeat throws `PathExists` | Usable as server-side guard under explicit invariants. |
| `MutateInSpec.increment(path, 1)` | Increments again every time server applies | Non-idempotent. |
| `MutateInSpec.arrayAppend` | Appends a new element every time | Non-idempotent. |
| `MutateInSpec.arrayAddUnique` | Deduplicates primitives per SDK semantics | Does not deduplicate JSON objects or whole multi-spec calls. |
| SQL++ `SELECT` with `readonly(true)` | Read-only; retries may observe newer snapshots | Budgeted retries / consistency. |
| SQL++ `UPDATE`/`INSERT`/`MERGE` | Can affect multiple documents | Require guards/transactions/ledgers; never copy SELECT policy. |
| Transaction callback | May be re-executed by the SDK | Keep external side effects out of callbacks. |

### 5.1. "Overwriting the same value" differs from "repeating the same intent"

Suppose command A sets a new email, command B sets another email, and A's retry runs after B:

```text
A: set email = a@example.test  (server commits; response lost)
B: set email = b@example.test  (server commits)
A: retry set email = a@example.test
```

Final value becomes A, destroying B's update. **Upserting the same value is not concurrency-safe**, even though an isolated assignment looks mathematically idempotent.

## 6. What Makes a Proper Idempotency Key?

An **idempotency key** identifies **one specific business intent**, staying unchanged when that intent is resent. It is not an SDK request ID, trace ID, or CAS.

Example:

```text
tenant=shop-a
command_type=SHIP_ORDER
aggregate_id=order::1001
operation_id=ship-01JABCXYZ
```

### 6.1. Key scoping

Never use a bare `operationId` if multiple tenants or command types can collide. Scope deduplication keys by:

```text
(namespace, tenantId, operationType, operationId)
```

Sometimes account/order constraints are also included per business rules. When encoding into Couchbase keys, use explicit delimiters/formatting to avoid concatenation collisions, respect key length limits, and never embed PII in keys or logs.

### 6.2. Generate once and preserve across every retry

```java
import java.util.UUID;

// Generated once when the business command is first initiated.
String operationId = UUID.randomUUID().toString();

// Same command: keep operationId constant across retries,
// message redeliveries, timeouts, and process restarts.
```

Never generate a UUID **inside a re-subscribed `retryWhen`/`flatMap`**, as each attempt would get a new key and defeat deduplication.

### 6.3. Keys are not authorization

A caller must never submit someone else's `operationId` to read or hijack their result. The API layer must verify actor, tenant, and order permissions **before** returning "duplicate success". Idempotency keys never replace authorization.

### 6.4. Never mix with correlation/trace IDs

| Identifier | Lifecycle | Purpose |
| --- | --- | --- |
| Idempotency/operation ID | Preserved across retries of one business command | Effect deduplication. |
| HTTP request ID | May change on every HTTP retry | Correlating a single HTTP attempt. |
| SDK request ID | Internal to SDK; may change per dispatch | Transport diagnostics. |
| Trace/span ID | Per tracing context | Observability, not unique business events. |
| CAS | Document version | Optimistic concurrency, not deduplication key. |

## 7. Same Key, Different Payload: Must Report Conflict

A client may accidentally reuse `operationId` for a different tracking code:

```json
{"operationId":"ship-01JABCXYZ","trackingCode":"VN123"}
```

and later:

```json
{"operationId":"ship-01JABCXYZ","trackingCode":"VN999"}
```

Never return the first command's success to the second command as if they shared the same intent. Compare a persisted **request identity/fingerprint**:

```text
same scope + same operationId + same normalized payload
    => duplicate of same intent

same scope + same operationId + different normalized payload
    => IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST
```

### 7.1. Canonicalization before fingerprinting

Decide explicitly which fields constitute "the same intent":

- Business fields: `orderId`, `trackingCode`, carrier/requested transition.
- Exclude server-generated dynamic timestamps, trace IDs, or retry counts if they are **not** part of intent.
- Normalize whitespace, Unicode, casing, and JSON key ordering per contract.
- Distinguish omitted fields from explicit JSON `null` if they differ semantically.
- Partition keyspaces by tenant, actor, and command type.
- Version fingerprint schemas to handle contract evolution.

### 7.2. Which hash is safe enough?

If a fingerprint includes guessable emails/PII, plain SHA-256 can be vulnerable to dictionary attacks if leaked to logs. Internally, prefer HMAC or a **PII-free** canonical payload with strict access/retention controls. Never log raw payloads or HMAC secrets.

Fingerprints catch payload reuse **in the ledger**, yet never replace input validation, authorization, or concurrency control.

## 8. Idempotency Record: Minimal Model

Example ledger entry (when stored separately):

```json
{
  "operation_type": "SHIP_ORDER",
  "tenant": "shop-a",
  "aggregate_key_token": "opaque-id",
  "operation_id": "ship-01JABCXYZ",
  "request_fingerprint": "hmac-v1:...",
  "status": "COMPLETED",
  "result": {
    "public_code": "ORDER_SHIPPED"
  },
  "created_at_ms": 1795104000000,
  "completed_at_ms": 1795104000380
}
```

This is an **application-managed record**, not Couchbase's internal transaction log.

### 8.1. Operation state machine

```mermaid
flowchart TD
    A["NEW"] --> B["PROCESSING / reserved"]
    B -->|"Atomic commit + ledger"| C["COMPLETED"]
    B -->|"Known domain violation"| D["REJECTED"]
    B -->|"Outcome uncertain"| E["UNKNOWN / RECONCILING"]
    E -->|"Proven committed"| C
    E -->|"Proven no effect + safe retry"| B
    E -->|"Cannot prove"| F["Manual/async reconciliation"]
```

`PROCESSING` **does not mean completed**. A process can crash after claiming the key and before persisting business effects. Require leases, expirations, fencing, and recovery so commands never remain stuck there forever.

### 8.2. What to store for returning duplicate responses?

Typically store:

- Final status: completed/rejected.
- Stable public result or authorized resource pointer.
- Request fingerprint.
- Timestamp/TTL per retention policy.
- Ledger technical version/state.

Never store raw JWTs, secrets, entire HTTP requests, full document bodies, or excessive data. Where response details vary over time, return "already processed" and fetch authorized live resource state rather than stale snapshots.

## 9. Why Simple Check-Then-Write Races

Anti-pattern:

```java
if (!alreadyProcessed(operationId)) {
    applyShipment(orderId, trackingCode);
    markProcessed(operationId);
}
```

Pods A and B can both observe `false` and both apply the update. Or A updates successfully and crashes before `markProcessed`, causing B's retry to duplicate the effect.

```text
Pod A: lookup marker -> absent
Pod B: lookup marker -> absent
Pod A: increment counter + append event
Pod B: increment counter + append event
Pod A: write marker
Pod B: write marker
```

**Read-before-write locks nothing.** Correctness requires server-side atomic primitives:

- A single `mutateIn` combining business fields + marker with CAS and state checks.
- An `insert` on a unique claim key **paired atomically with business effects** if stored in separate documents.
- A Couchbase transaction committing both the ledger and business state together.
- Or an explicit reconciliation/outbox workflow with well-defined semantics.

## 10. CAS and Operation IDs Solve Different Problems

CAS prevents two writers from applying decisions to **the same document version**. Operation IDs determine whether two requests share the **same business intent**.

| Tool | Protects against | Does NOT protect against alone |
| --- | --- | --- |
| CAS | Stale snapshots on a single document | Duplicates after process crashes without markers. |
| Field/key `insert` | Creating only if field/key was absent at server execution | Domain payload equality or effects on other documents. |
| Operation marker | Evidence a command applied to stored state | Marker overwrites, expiry, or crashes between two writes. |
| Atomic multi-spec `mutateIn` | Fields on one document commit/abort together | Atomicity across two separate requests or external effects. |
| Transaction + ledger | Atomicity between ledger and business documents (when all use transactional ops) | External email/payment APIs; responses can still be ambiguous. |

### 10.1. A CAS mismatch is a signal to reload, not proof of completion

Two distinct commands can read the same CAS. On mismatch, reload the latest state and evaluate whether the command remains valid. Never assume every `CasMismatchException` means **your own retry** already succeeded.

### 10.2. CAS is an opaque token

Spring Data Couchbase maps CAS to `@Version`. Never increment CAS with `+1` or compare it like a timestamp or business sequence; re-read it via SDK/repository.

## 11. One Atomic Mutation: State + Marker + History + Audit

Assume we read the document and verified:

- `state` is `READY`.
- Marker does not already equal `operationId`.
- `trackingCode` and actor are validated.
- Required JSON paths exist with expected types.
- `expectedCas` comes from the same snapshot.
- `history` is a JSON array.

Execute **one** mutation:

```java
import java.util.List;

import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.MutateInSpec;
import com.couchbase.client.java.kv.MutateInOptions;
import com.couchbase.client.java.kv.MutateInResult;
import com.couchbase.client.core.msg.kv.DurabilityLevel;

JsonObject event = JsonObject.create()
    .put("event_id", operationId)
    .put("state", "SHIPPED")
    .put("at_ms", nowMs)
    .put("actor", trustedActor);

MutateInResult updated = orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace("state", "SHIPPED"),
        MutateInSpec.upsert(
            "shipping.tracking_code", trackingCode),
        MutateInSpec.increment(
            "stats.status_changes", 1),
        MutateInSpec.arrayAppend(
            "history", List.of(event)),
        MutateInSpec.replace(
            "modified_at_ms", nowMs),
        MutateInSpec.replace(
            "modified_by", trustedActor),
        MutateInSpec.upsert(
            "last_operation_id", operationId)
    ),
    MutateInOptions.mutateInOptions()
        .cas(expectedCas)
        .durability(DurabilityLevel.MAJORITY)
        .preserveExpiry(true)
);

long newCas = updated.cas();
```

### 11.1. What this request guarantees

- Multi-spec `mutateIn` is atomic **on one document**: if any spec fails, no partial commit happens.
- CAS enforces that the server applies only to the unchanged snapshot.
- Marker, event, and counter commit **atomically with state**.
- Durability enforces configured replication/persistence guarantees.
- `preserveExpiry(true)` preserves document expiration where supported by SDK/server.

### 11.2. What this request does NOT guarantee alone

- Does not stop a subsequent valid command from overwriting `last_operation_id`.
- Does not deduplicate earlier/later events via a global ledger.
- Is not atomic with stock documents, payment services, or message brokers.
- Does not guarantee the client receives the response.
- Does not invoke Spring Data auditing/callbacks when using the raw SDK.
- Does not catch another request reusing the same operation ID with a different payload unless the adapter checks fingerprints.

**Critical limitation:** after `AmbiguousTimeoutException`, never resend the raw specs just because the application missed the response; read back marker and domain state first.

## 12. Reading Back After a Timeout: Three Conclusions, Not Two

Suppose the client received `AmbiguousTimeoutException` on shipment. A KV readback distinguishes:

| Readback | Evidence | Decision |
| --- | --- | --- |
| Marker matches operation ID, state/tracking match | Since marker and business effects were written in one atomic mutation, the command shows proof of commit | Return completed; verify permissions/fingerprint. |
| Marker differs, state still `READY` | Insufficient alone to prove the original command **definitely did not commit**, especially with concurrent writers, TTL, or failover | Check causal history/ledger and CAS. |
| Marker differs, state `SHIPPED` | Could be another command, overwritten marker, or prior command | Conflict or check ledger; never assume success blindly. |
| Document missing | TTL/deletion/routing or never existed | Never recreate the order just to retry shipping. |
| KV read also times out | No evidence of outcome | Keep `UNKNOWN`, reconcile later. |

### 12.1. Why isn't a single `lookupIn` always enough?

`last_operation_id` is **a single slot**. Another writer may overwrite it later; a TTL-bound document may expire; event history may be trimmed by retention. One read reflects **current state**, not always full history.

For financial/audit guarantees or long-term exactly-once behavior, maintain an **append-only ledger keyed by operation ID with adequate retention and transactions when needed**.

### 12.2. Never rely on SQL++ returning zero rows as proof of non-commit

GSIs update asynchronously. To reconcile immediately after a KV mutation, read by key using KV `get`/`lookupIn`. When using SQL++, select appropriate scan consistency or mutation state—and still never treat missing query rows as absolute proof a mutation did not commit.

## 13. In-Document Markers: Right Scope and Failure Modes

The in-document `last_operation_id` pattern is simple and effective when:

- An aggregate is updated primarily via **one document key**.
- Allowed operations follow **monotonic state transitions** (e.g., `READY → SHIPPED`), without arbitrary "revert to READY" loops.
- The marker is written alongside state/history/counter in **one CAS-guarded `mutateIn`**.
- Commands store sufficient fingerprint/identity to recognize replays.
- Retention policies do not erase evidence before the retry horizon ends.

However, a single marker is not a universal "forever exactly-once" solution.

### 13.1. A newer command can overwrite the marker

```text
Operation A: SHIP_ORDER => last_operation_id = A
Operation B: ADD_TRACKING_NOTE => last_operation_id = B
Retry A: sees marker B, assumes A never happened
```

A's retry **must not infer** A never committed. It must check state, history, ledger, and domain rules. Where many commands target one aggregate, store a **bounded `applied_operation_ids` window** or a dedicated ledger keyed by operation ID.

### 13.2. An in-document history array is not a ledger either

- Arrays may be capped or trimmed for retention.
- Event objects can be appended twice if retries lack guards.
- `arrayAddUnique` enforces uniqueness only for primitives per SDK rules, not by `event_id` inside JSON objects.
- Unbounded arrays inflate document size, serialization cost, and hit size limits.
- Another writer may overwrite or clear `history`.

For long-lived auditability and O(1) lookup by operation ID, a dedicated ledger or document-per-event model is usually far cleaner.

### 13.3. TTL erasing evidence

An expired document or ledger turns late retries into apparent brand-new commands. Size the **idempotency retention window** to at least cover client retry caps, broker redelivery windows, job recovery, and business/regulatory needs.

## 14. Sample Java Gateway for a **Single Document** with CAS and Marker

This example demonstrates **APPLIED**, **ALREADY_APPLIED**, **STATE_CONFLICT**, **RETRY_EXHAUSTED**, and **UNKNOWN_COMMIT** branches. Extend it with validation, auth, logging, and tests; it is not a standalone exactly-once library.

```java
import java.time.Clock;
import java.util.List;
import java.util.Objects;

import com.couchbase.client.core.error.AmbiguousTimeoutException;
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutateInOptions;
import com.couchbase.client.java.kv.MutateInSpec;

enum ShipOutcome {
    APPLIED,
    ALREADY_APPLIED,
    STATE_CONFLICT,
    REUSED_KEY_WITH_DIFFERENT_PAYLOAD,
    RETRY_EXHAUSTED,
    UNKNOWN_COMMIT
}

public final class OrderShippingGateway {
    private final Collection orders;
    private final Clock clock;

    public OrderShippingGateway(
            Collection orders, Clock clock) {
        this.orders = Objects.requireNonNull(orders);
        this.clock = Objects.requireNonNull(clock);
    }

    public ShipOutcome ship(
            String orderId,
            String operationId,
            String requestFingerprint,
            String trackingCode,
            String trustedActor) {

        // Production: enforce tenant authorization, input validation,
        // request fingerprinting, and rate limits before calling this.
        if (orderId == null || operationId == null ||
            requestFingerprint == null ||
            trackingCode == null || trustedActor == null) {
            throw new IllegalArgumentException(
                "Required argument is null");
        }

        // Command timestamp kept stable across CAS retries;
        // policy may capture initial command receipt time instead.
        long nowMs = clock.millis();

        for (int attempt = 1; attempt <= 3; attempt++) {
            GetResult snapshot = orders.get(orderId);
            JsonObject body = snapshot.contentAsObject();

            String state = body.getString("state");
            String lastId =
                body.getString("last_operation_id");
            String lastFingerprint =
                body.getString("last_request_fingerprint");

            if (operationId.equals(lastId)) {
                if (!requestFingerprint.equals(
                        lastFingerprint)) {
                    return ShipOutcome
                        .REUSED_KEY_WITH_DIFFERENT_PAYLOAD;
                }

                if ("SHIPPED".equals(state) &&
                    trackingCode.equals(
                        body.getObject("shipping")
                            .getString("tracking_code"))) {
                    return ShipOutcome.ALREADY_APPLIED;
                }

                // Same marker yet inconsistent final state:
                // do not blindly treat as success.
                return ShipOutcome.UNKNOWN_COMMIT;
            }

            if (!"READY".equals(state)) {
                return ShipOutcome.STATE_CONFLICT;
            }

            JsonObject event = JsonObject.create()
                .put("event_id", operationId)
                .put("state", "SHIPPED")
                .put("at_ms", nowMs);

            try {
                orders.mutateIn(
                    orderId,
                    List.of(
                        MutateInSpec.replace(
                            "state", "SHIPPED"),
                        MutateInSpec.upsert(
                            "shipping.tracking_code",
                            trackingCode),
                        MutateInSpec.increment(
                            "stats.status_changes", 1),
                        MutateInSpec.arrayAppend(
                            "history", List.of(event)),
                        MutateInSpec.replace(
                            "modified_at_ms", nowMs),
                        MutateInSpec.replace(
                            "modified_by", trustedActor),
                        MutateInSpec.upsert(
                            "last_operation_id", operationId),
                        MutateInSpec.upsert(
                            "last_request_fingerprint",
                            requestFingerprint)
                    ),
                    MutateInOptions.mutateInOptions()
                        .cas(snapshot.cas())
                        .durability(
                            DurabilityLevel.MAJORITY)
                        .preserveExpiry(true)
                );

                return ShipOutcome.APPLIED;

            } catch (CasMismatchException conflict) {
                // Never reuse stale CAS. Next loop reloads and
                // re-checks marker, fingerprint, and state.
                continue;

            } catch (AmbiguousTimeoutException uncertain) {
                // NEVER resend mutation immediately:
                // separate workflow will reconcile.
                return ShipOutcome.UNKNOWN_COMMIT;
            }
        }

        return ShipOutcome.RETRY_EXHAUSTED;
    }
}
```

### 14.1. Code preconditions

The fixture must have:

- JSON object body conforming to schema.
- `state`, `shipping` object, numeric `stats.status_changes`, and `history` array.
- Existing `modified_at_ms` and `modified_by`.
- `last_operation_id` / `last_request_fingerprint` present or handled cleanly if MISSING per SDK version tests.
- Validated, normalized `trackingCode` and `trustedActor`.
- Server/SDK support for `preserveExpiry`, and replica topology supporting `MAJORITY`.

If Spring Data converters customize representations, the adapter must use **the exact storage JSON paths and types**. The raw SDK does not trigger Spring Data auditing or mapping.

### 14.2. Important limitations

- If another command overwrites the marker, this gateway returns `STATE_CONFLICT`/`UNKNOWN_COMMIT` instead of historical exactly-once proof.
- `requestFingerprint` must derive from a canonical command validated externally; never trust raw unverified inputs.
- `UNKNOWN_COMMIT` is a **pending state requiring follow-up**, never "not shipped" or confirmed success.
- CAS retries cap at 3; production should add overall deadlines, backoff/jitter, and circuit breakers.
- `orders.get` can also time out or hit missing collection/auth errors; never classify those as CAS conflicts.
- Full-JSON `get` keeps the example readable. For optimization, use `lookupIn` on selected fields and CAS from one snapshot, verifying required fields with tests.
- A rogue writer bypassing CAS can still break domain invariants. **Every entry point** must obey compatible concurrency rules.
- Never call external payment, email, or message brokers inside a retryable loop.

## 15. A Leaner `lookupIn` Version

When only state, marker, fingerprint, and tracking are needed, Sub-document lookups trim payload transfer:

```java
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.LookupInResult;

LookupInResult snapshot = orders.lookupIn(
    orderId,
    List.of(
        LookupInSpec.get("state"),
        LookupInSpec.get("last_operation_id"),
        LookupInSpec.get("last_request_fingerprint"),
        LookupInSpec.get("shipping.tracking_code")
    )
);

String state = snapshot.contentAs(0, String.class);
String lastId = snapshot.contentAs(1, String.class);
String fingerprint = snapshot.contentAs(2, String.class);
String tracking = snapshot.contentAs(3, String.class);
long cas = snapshot.cas();
```

**Notes:**

- These paths are assumed to exist in the fixture; JSON `null` differs from `MISSING`.
- For optional paths, use `LookupInSpec.exists` and per-spec existence handling.
- Multi-spec lookups read one consistent snapshot whose CAS matches that snapshot.
- After reading, other writers may update the document; guard subsequent mutations with CAS.
- Never issue `exists` in one request and `get` in another assuming they share the same version without CAS revalidation.
- `lookupIn` is read-only and does not create business idempotency on its own.

## 16. Retrying After `CasMismatchException` Can Succeed—But Must Re-Check State

Two retry scenarios:

### Scenario A — Retry of the same operation

```text
A sends SHIP_ORDER operationId=O1; server commits
A loses response (ambiguous)
A reloads order, sees marker O1 + SHIPPED + matching tracking
=> ALREADY_APPLIED; no duplicate increment or append
```

### Scenario B — Another writer won

```text
A reads READY CAS=C1
B sends CANCEL_ORDER; server commits CAS=C2
A sends SHIP_ORDER CAS=C1 -> CasMismatch
A reloads CANCELLED
=> STATE_CONFLICT; no new Shipment created
```

Fetching `CAS=C2` and blindly re-sending `SHIPPED` is **not** a safe retry—it breaks the state machine.

### 16.1. Never confuse `CasMismatch` with `PathNotFound`

- CAS mismatch = document version changed since snapshot.
- PathNotFound/PathMismatch = JSON structure / operation contract mismatch.
- Multiple issues can overlap; let server responses and post-readback state guide decisions rather than guessing server evaluation order.

## 17. Using `insert` to Claim an Idempotency Key: Useful, Not Sufficient Alone

An `idempotency` collection holds keys like:

```text
idem::shop-a::SHIP_ORDER::ship-01JABCXYZ
```

Operation:

```java
idempotency.insert(
    ledgerKey,
    JsonObject.create()
        .put("operation_id", operationId)
        .put("status", "PROCESSING")
);
```

`insert` succeeds only if the **document does not yet exist**. Two pods concurrently inserting the same key yield at most one winner.

However:

```text
A: insert ledger PROCESSING (succeeds)
A: crashes before shipping order
B: retries and hits DocumentExists
B: returns "shipped" assuming duplicate  <-- WRONG
```

A claim record **does not prove** business effects committed.

### 17.1. Crash gap across separate requests

```text
Request 1: ledger.insert(PROCESSING)
Request 2: orders.mutateIn(SHIPPED, history++)
Request 3: ledger.replace(COMPLETED)
```

Three separate requests are **not** mutually atomic. Crashes at different points leave distinct states:

| Crash point | Ledger | Order | Handling |
| --- | --- | --- | --- |
| After request 1 | `PROCESSING` | `READY` | Lease/recovery; never report success. |
| After request 2 | `PROCESSING` | `SHIPPED` | Reconcile via marker/operation ID. |
| After request 3 | `COMPLETED` | `SHIPPED` | Safe to return cached result if ledger/payload match. |

Placing both documents in one Couchbase transaction provides atomic commit; otherwise, implement a **saga/reconciliation** workflow handling intermediate states.

### 17.2. Claim leases and fencing tokens

When using `PROCESSING`, define explicitly:

- Who owns the lease and when does it expire?
- Can an old worker waking up after lease expiry still commit writes?
- Use CAS/fencing tokens to prevent stale workers from finishing after a new worker takes over.
- Can expired claims be taken over, and must order state be checked first?
- Could ledger TTL expire the key and permit **re-claiming an old command**?
- If the claim wrote with an ambiguous outcome, reconcile before takeover.

Never ship a bare `"processing": true` flag lacking expiry and recovery protocols.

## 18. Transactions When Ledger and Business Document Must Commit Together

The Couchbase Java SDK supports distributed ACID transactions via `cluster.transactions().run(...)`. When ledger and order live under **two document keys**, a transaction binds both updates into one logical atomic commit.

### 18.1. Pattern for committing ledger and order in a transaction

Java skeleton using the synchronous Couchbase SDK 3.x API, assuming `orders`, `ledger`, `orderId`, `ledgerKey`, `operationId`, `fingerprint`, and `trackingCode` are prepared by the service:

```java
import com.couchbase.client.java.json.JsonObject;

// Transactions SDK may re-execute this lambda internally.
cluster.transactions().run(ctx -> {
    var orderResult = ctx.get(orders, orderId);
    JsonObject body =
        orderResult.contentAs(JsonObject.class);

    if (!"READY".equals(body.getString("state"))) {
        throw new IllegalStateException(
            "Shipping transition not allowed");
    }

    // Unique ledger key within the operation scope.
    // Duplicate insert aborts attempt; outside the transaction,
    // read ledger and verify fingerprint/result.
    JsonObject receipt = JsonObject.create()
        .put("operation_id", operationId)
        .put("request_fingerprint", fingerprint)
        .put("status", "COMPLETED")
        .put("order_id", orderId);

    ctx.insert(ledger, ledgerKey, receipt);

    // All body updates commit together inside the transaction.
    body.put("state", "SHIPPED");
    body.getObject("shipping").put(
        "tracking_code", trackingCode);
    body.put("last_operation_id", operationId);

    ctx.replace(orderResult, body);
});
```

**This is not a complete endpoint.** Production must add:

- Actor/tenant authorization before and inside the transaction per contract.
- Updating audit fields, history, and counters **inside the transaction body** to avoid drift.
- Handling existing ledger keys: return duplicate success only after reading the receipt and verifying fingerprint, actor, and committed state.
- Handling `TransactionCommitAmbiguousException` instead of assuming failure.
- Proper transaction timeouts, durability, topology, and permissions.
- Never mixing non-transactional `orders.mutateIn` outside `ctx` inside the transaction.
- Tests for duplicate/concurrent same-key calls, CAS contention, and transactional visibility.

### 18.2. Duplicate key does not prove matching payload

If `ctx.insert(ledger, ledgerKey, receipt)` fails because the key exists, the app must **read the receipt** and compare command scope, fingerprint, and final status. Another request might have used the same key with a different tracking code—returning success blindly masks a conflict.

### 18.3. Transaction lambdas can re-run

SDK docs note transactions automatically retry certain errors by **re-running the lambda**. Therefore:

- Generate operation IDs, resolve actors, and decide business intent **outside** the lambda.
- Never charge cards, send emails, call external HTTP APIs, write host files, or publish to Kafka inside the lambda.
- Construct fresh `JsonObject` instances **inside** the lambda rather than mutating shared objects across attempts.
- Operate on participating documents exclusively via transactional `ctx.get/insert/replace/remove`.
- Never wrap transactions in broad retry loops without understanding commit ambiguity and deadlines.

### 18.4. Transaction commit ambiguity

`TransactionCommitAmbiguousException` warns that it is uncertain whether the transaction reached its commit point. Query the ledger by key and/or run reconciliation instead of assuming total rollback.

A transaction may pass its commit point while documents are still finishing **unstaging**; SDK docs expose `TransactionResult.unstagingComplete()`. When non-transactional KV reads observe updated documents depends on the transaction protocol—never rely solely on one immediate `get` during recovery.

### 18.5. Why keep a ledger even when using transactions?

Transactions atomically commit business state + receipt. The **ledger** additionally lets you:

- Identify operation IDs after client timeouts.
- Return identical logical results to retries.
- Detect key reuse with altered payloads.
- Persist deduplication history for reconciliation.
- Link to outboxes or downstream workflows.

Never assume "we use transactions, so we don't need idempotency keys". A client can still submit **two separate transactions** for one business command; a unique ledger key prevents duplicate effects.

## 19. Beyond Transactions: Email, Payments, and Kafka Are Still External to Couchbase

Couchbase transactions cover only operations **executed inside the transaction** under SDK semantics. There is no shared atomic commit with:

- Email/SMTP.
- Payment gateways.
- External REST APIs.
- Kafka/RabbitMQ publishes outside the transaction.
- Object storage or webhooks.
- Local file writes or host side effects.

### 19.1. Transactional outbox

Common pattern:

```text
Couchbase transaction:
    update Order state
    insert idempotency receipt
    insert OutboxEvent keyed by operationId
COMMIT

Independent dispatcher:
    read pending OutboxEvent
    publish downstream
    mark delivered (with retry/CAS)
```

The transaction ensures **order, receipt, and outbox event commit together**. The dispatcher may publish twice if a broker ACK is lost, so **downstream consumers still need an idempotency key**—typically `event_id`.

### 19.2. Outboxes do not automatically deliver exactly once to consumers

If the dispatcher publishes successfully and crashes before marking delivered, it will publish again on restart. Consumers must deduplicate.

**The target guarantee** is "one business effect produces one stable event ID", not assuming networks deliver every message once.

### 19.3. Payment gateways need their own idempotency keys

When a PSP/payment service supports idempotency keys, pass the stable operation ID per their API. Never charge payments inside a Couchbase transaction lambda that can re-run. When a PSP times out, query the provider's transaction reference or reconcile directly; a Couchbase ledger **cannot by itself prove** whether the PSP charged the card.

## 20. Ledger Retention: TTL Is Your Deduplication Contract Window

Suppose clients retry for 24 hours, brokers redeliver for 7 days, and reconciliation jobs run for 14 days. If the ledger TTL is 5 minutes, a replay after 6 minutes looks brand new.

### 20.1. Choosing a retention window

Account for:

- HTTP/client retry horizons.
- Message queue retention, redelivery, and DLQ replays.
- Job recovery/reprocessing windows.
- Business settlement periods.
- Compliance and audit requirements.
- Operators replaying events weeks later.
- Storage/index costs and personal-data erasure rules.

No single TTL number fits every system.

### 20.2. Ledger expiry differs from order expiry

Ledgers might expire after 30 days while orders persist longer or indefinitely—**two distinct document lifecycle policies**.

```java
import java.time.Duration;
import com.couchbase.client.java.kv.InsertOptions;

ledger.insert(
    ledgerKey,
    receipt,
    InsertOptions.insertOptions()
        .expiry(Duration.ofDays(30))
);
```

This API example is for a non-transactional ledger insert. For **transactional inserts**, check how your SDK/transaction version handles expiry rather than copying `InsertOptions` blindly into `ctx.insert` if unsupported.

### 20.3. Never treat TTL as a strict lock

Expiration is a lifecycle policy, **not a fencing token**. A stalled worker can wake up after a lease/TTL expires; enforce CAS/lease-owner fencing on writes or use transactions properly.

### 20.4. Deleting ledgers reopens a replay window

Once a ledger expires, the same operation ID becomes "unseen" again. If business rules forbid replays permanently, retain receipts/tombstones/constraints long enough, or ensure terminal aggregate states themselves reject repeated transitions.

## 21. Defending Against Collisions and Key Reuse

A solid key design:

- Scopes cleanly by tenant + command type.
- Uses high-entropy or uniquely allocated IDs.
- Compares **normalized payload** fingerprints.
- Enforces resource authorization before reading or returning cached responses.
- Keeps raw PII out of keys, logs, and metrics.
- Enforces length and character-set limits to block newline/log injection.
- Never lets clients supply arbitrary Couchbase keyspaces or paths.
- Supports versioning, rotation, and migration policies.

### 21.1. Same key, different tenants

```text
tenant A: operationId=abc
tenant B: operationId=abc
```

Tenant namespacing must separate both commands. Using bare `idem::abc` lets tenant B collide with A and receive A's receipt. Tenant isolation requires **key derivation, RBAC, and API authorization**.

### 21.2. Never log raw fingerprints containing secrets

If a fingerprint incorporates emails, account IDs, or payment tokens, treat it as correlatable sensitive data. Log only categories, operation types, and trace/correlation IDs per allowlists; if per-document correlation is required, use HMACs governed by security policy.

## 22. SQL++ Mutations and Idempotency

SQL++ executes `UPDATE`, `INSERT`, `DELETE`, and `MERGE`, sometimes across multiple documents. Retrying the same statement can repeat side effects or affect a changed set of matching rows.

### 22.1. An `UPDATE` can be field-idempotent yet not request-idempotent

```sql
UPDATE `shop`.`sales`.`orders` AS o
SET o.state = "SHIPPED"
WHERE META(o).id = $orderId;
```

Final state looks identical across two runs, yet:

- CAS changes.
- Triggers/audits may record multiple writes.
- Another command may update state between attempts.
- Query consistency and response ambiguity still apply.

### 22.2. Increments are definitively non-idempotent

```sql
UPDATE `shop`.`sales`.`orders` AS o
SET o.stats.status_changes =
    o.stats.status_changes + 1
WHERE META(o).id = $orderId;
```

Sending twice increments twice. For multi-document updates or deduplication, use transactions/ledgers or conditional state machines; never attach generic `retryWhen` loops to mutating queries.

### 22.3. A `WHERE` predicate is not an idempotency ledger

Adding `WHERE o.state = "READY"` stops **repeats once state leaves READY**, yet:

- If the command triggers external side effects, `WHERE` does not coordinate them.
- If another writer transitions back to `READY`, the stale command can run again.
- A lost query response still leaves outcome uncertain.
- Multi-row predicates lack single-key CAS guarantees.

**Define invariants** before choosing SQL++ mutations rather than sprinkling `WHERE` clauses to hide risks.

## 23. Spring Data Couchbase: Repository `save` Does Not Provide Exactly-Once

Sample entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
class OrderDocument {
    @Id
    private String id;

    @Version
    private Long version;

    @Field("state")
    private String state;

    @Field("last_operation_id")
    private String lastOperationId;

    // Constructors / getters / setters.
}
```

Spring Data `@Version` provides optimistic locking. When `repository.save(entity)` throws `OptimisticLockingFailureException`, the service must **reload, inspect marker and state, and then decide whether to write**.

### 23.1. Never retry `repository.save(staleEntity)` directly

```java
// Wrong if entity/version remains stale:
repository.save(staleEntity);
repository.save(staleEntity); // Retry without reload/revalidation.
```

Manually injecting a fresh CAS onto a stale body overwrites concurrent actors. Proper retries follow **load → validate → modify → save**, bounded, with an operation ID.

### 23.2. Auditing can introduce non-idempotent side effects

`@LastModifiedDate`, `@LastModifiedBy`, callbacks, and custom converters can produce different values across attempts. When replaying one logical business command, audit metadata should reflect the **accepted execution**, rather than mutating timestamps on every HTTP retry.

Raw Java SDK `mutateIn` bypasses Spring Data auditing/converters: update audit fields atomically in the same mutation, or stick to a Spring Data entity path whose behavior is integration-tested.

### 23.3. `CouchbaseTemplate` Sub-document differs from Repository `save`

`CouchbaseTemplate.mutateInById` offers fluent path mutations depending on version, yet do not assume it triggers all `save` lifecycle callbacks or exposes every SDK counter/array/XATTR capability. When marker + counter + history must commit atomically, a raw SDK adapter with explicit mapping/auditing is often clearer.

## 24. Never Infer Write Outcomes from API Status Alone

An HTTP client observes:

- `200/201`: application confirmed success.
- `409`: duplicate key with different payload, CAS conflict, or business conflict.
- `503`: service temporarily unavailable.
- Timeout/dropped connection: **no conclusive proof** whether business effects executed or not.

An endpoint supporting `Idempotency-Key` should work like this:

1. Submit command with a stable key.
2. Resend the same key/payload if the response was lost.
3. Server checks ledger/snapshot, fingerprint, and authorization.
4. If `COMPLETED`, return the stable logical result.
5. If `PROCESSING`/`UNKNOWN`, return in-progress/reconciling status + lookup link without re-running effects.
6. If same key has a different payload, return conflict.

### 24.1. HTTP retries and SDK retries operate at different scopes

The SDK may retry **one KV call** inside one HTTP request; an API gateway may retry **an entire HTTP request** spanning multiple KV/SQL++ calls. Hence idempotency keys must cover the **end-to-end business command**, not just a single Java SDK call.

## 25. Reactive Publishers Can Be Subscribed Multiple Times

`Mono`/`Flux` execute on subscription; `retryWhen` re-subscribes upstream. If upstream mutates data:

```java
// Unsafe without deduplication/reconciliation:
Mono<?> wrong = orders.reactive()
    .mutateIn(orderId, specs)
    .retryWhen(
        reactor.util.retry.Retry.backoff(
            3, java.time.Duration.ofMillis(100))
    );
```

An ambiguous timeout causes a second write. Never generate operation IDs inside a retrying pipeline's `Mono.defer`.

### 25.1. Retry CAS only across the **entire read-validate-write cycle**

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<ShipOutcome> operation = Mono.defer(() ->
    loadValidateAndConditionalMutate(orderId,
        operationId, requestFingerprint)
);

Mono<ShipOutcome> withBoundedCasRetry =
    operation.retryWhen(
        Retry.backoff(2, Duration.ofMillis(50))
            .maxBackoff(Duration.ofMillis(250))
            .jitter(0.5)
            .filter(error ->
                error instanceof
                    com.couchbase.client.core.error
                        .CasMismatchException)
    )
    .timeout(Duration.ofSeconds(2));
```

`loadValidateAndConditionalMutate` is a service method that:

- Performs lookup/get of snapshot and CAS **inside** every subscription.
- Distinguishes matching replays from key-reuse conflicts.
- Validates state before mutating.
- Uses CAS for the write.
- Emits `Mono.error(CasMismatchException)` only on confirmed CAS conflicts.
- Never converts ambiguous timeouts into CAS exceptions to "enable retries".
- Never sends emails, charges cards, or publishes events inside the retried pipeline.

**Never call `Mono.block()` on a WebFlux event loop.** `timeout` only bounds client waiting; cancelling a write never proves server rollback.

### 25.2. `onErrorResume` for ambiguous timeouts

```java
Mono<ShipOutcome> safeResult =
    operation.onErrorResume(
        com.couchbase.client.core.error
            .AmbiguousTimeoutException.class,
        error -> reconcileOperation(operationId)
    );
```

`reconcileOperation` returns a `Mono<ShipOutcome>` backed by ledger/readback with its own timeout, retry, and circuit policies. It does **not** mean "immediately retry the mutation". If outcome cannot be proven, return `UNKNOWN_COMMIT` or enqueue async reconciliation—never fabricate success.

## 26. Async `CompletableFuture` and Retry Orchestration

With `orders.async().mutateIn(...)`, failures wrap in `CompletionException`/`ExecutionException`. Classifiers must walk the typed cause chain rather than parsing messages or dumping raw `ErrorContext` containing document IDs/statements.

```java
CompletableFuture<?> future =
    orders.async().mutateIn(orderId, specs);

future.whenComplete((result, failure) -> {
    if (failure == null) {
        // Success confirmed: record APPLIED.
        return;
    }

    // Classify via typed cause chain.
    // For ambiguous outcomes, schedule reconciliation instead of
    // immediately calling orders.async().mutateIn again.
    enqueueReconciliation(operationId);
});
```

`enqueueReconciliation` is an illustrative helper; production must separate deterministic schema/config failures from ambiguous outcomes. Never block event-loop threads inside callbacks with synchronous network calls; offload to bounded queues/executors.

## 27. Retrying Transactions Is a Different Story

The Couchbase transactions SDK retries many transient/concurrency conflicts by re-executing the lambda. Inside a transaction lambda, never:

- Mint a new idempotency key per attempt.
- Call payment gateways, SMTP, webhooks, or Kafka publishers.
- Write local files, open non-transactional KV operations outside `ctx`, or stash side effects in static state.
- Rely on an in-memory counter incremented on each lambda run for business logic.

Generate operation IDs before the transaction, use `ctx` operations, persist ledger/outbox records inside the transaction, and handle `TransactionCommitAmbiguousException` via reconciliation.

## 28. Concurrency, Write Rates, and Hot Keys

An aggregate with many concurrent writers hits frequent CAS mismatches. Contention on a hot key causes retries to collide:

- Every retry re-reads JSON and adds I/O.
- Writers updating counters still advance CAS and block state transitions.
- Unbounded retries overload nodes, spike latency, and degrade throughput.
- Operation IDs deduplicate one command, yet do not eliminate contention between **different commands**.

Mitigations:

- Cap retries and overall deadlines.
- Apply backoff + jitter when CAS conflicts can resolve cleanly.
- Enforce clear ordering/priority on domain state transitions.
- Split hot counters into separate documents when invariants permit.
- Use transactions when multiple keys must coordinate.
- Partition/queue by aggregate key to serialize contention, still keeping idempotency for broker redeliveries.

## 29. Error Handling Policies Must Evaluate **Outcomes**, Not Just Exception Names

| Error or scenario | What is known | Can write be resent immediately? |
| --- | --- | --- |
| `AmbiguousTimeoutException` | Server may have committed | **No** for non-idempotent writes; reconcile. |
| `DurabilityAmbiguousException` | Durable write outcome uncertain | **No**; reconcile by operation ID. |
| `UnambiguousTimeoutException` | SDK proved request caused no side effects | Conditionally: workflow safe and budget left. |
| `CasMismatchException` | Stale snapshot/version | Never retry same CAS; reload + revalidate + check marker. |
| `DocumentExistsException` on ledger insert | Key exists | Read receipt, compare fingerprint/status; never assume success. |
| `DocumentNotFoundException` | Outer document absent | Domain 404/TTL/routing; never blindly upsert. |
| `PathNotFoundException` | Path/parent missing | Fix schema or optional policy; no blind retries. |
| `PathExistsException` | Leaf exists or unique duplicate | Separate guard success from conflict per business rules. |
| `PathMismatchException` | Incompatible JSON type | Fix converter/migration. |
| `RequestCanceledException` | SDK aborted request (backpressure/lifecycle) | Assess stage/idempotency; never force retries. |
| `TemporaryFailureException` | Infra temporarily busy/unavailable | Retry only if write is safe or pre-side-effect; avoid storms. |
| `TransactionCommitAmbiguousException` | Transaction commit point uncertain | Check ledger/transaction state. |
| `AuthenticationFailureException` | Credential/RBAC error | Fix config; retrying same credentials will not help. |
| `CollectionNotFoundException` | Missing/misrouted keyspace | Fix deployment/routing; never auto-create collections. |
| `DurabilityImpossibleException` | Topology cannot meet durability | Fix replicas/bucket; never silently downgrade. |

### 29.1. Why isn't `DocumentExists` enough to prove idempotent success?

When a ledger key already exists:

- The **prior command** may have completed.
- Another process may still be `PROCESSING` before writing the order.
- The same key may carry a **different payload**.
- The ledger may be corrupt or mid-migration.
- The existing receipt may be `REJECTED`, not success.

Always **read the ledger with authorization checks** and verify contract state rather than turning every duplicate key into HTTP 200.

### 29.2. Retries after `UnambiguousTimeout` still need external side-effect checks

Even when a KV call is proven not to have caused side effects, the surrounding workflow may already have sent email or called a PSP **before** that KV call. Retrying the whole service method is unsafe unless those external calls are deduplicated too.

## 30. Configuration and Data Errors Are Never Reasons to Bump Retry Counts

Teams sometimes crank up retries hoping for "reliability", yet these require entirely different fixes:

- `@Field` renamed JSON fields while raw SDK code writes the wrong path.
- `@TypeAlias` or custom converters fail to decode subtypes/values.
- Wrong SQL++ index/hint or query planning error.
- Collection routed to wrong scope, tenant, or environment.
- Expired JWT/service credentials or missing RBAC.
- Insufficient bucket replicas for `MAJORITY`/`PERSIST_TO_MAJORITY`.
- Oversized JSON bodies or excessive nesting depth.
- TTL expiring documents before retries run.
- Raw SDK skipping audit fields, corrupting history.

**Never** alter schemas, downgrade durability, or mint new ledger records inside catch blocks just to make a retry succeed. Fix via migrations, rollouts, and config reviews first.

## 31. Clocks, TTLs, and Reporting `PROCESSING` Status

Deduplication systems track command states under constant concurrency races.

### 31.1. Distinguishing leases, TTLs, and deadlines

| Concept | Purpose | Does NOT guarantee |
| --- | --- | --- |
| Request timeout | Caps client wait on one call | Does not roll back committed writes. |
| Retry deadline | Total budget for a business request | Does not resolve ambiguous commits. |
| Processing lease | Worker ownership window with owner/fencing | Does not stop stalled workers unless fencing is enforced. |
| Ledger TTL | Receipt lifetime | Does not replace permanent idempotency constraints. |
| Order expiry | Aggregate lifecycle | Independent of retries or ledger lifetime. |
| Event retention | Audit/outcome evidence lifetime | Need not equal ledger lifetime. |

### 31.2. When to return `PROCESSING`/`UNKNOWN`?

If two concurrent calls share a key while the first is still running, return:

```json
{
  "code": "OPERATION_IN_PROGRESS",
  "operationId": "ship-01JABCXYZ",
  "status": "PROCESSING"
}
```

or when commit outcome is uncertain:

```json
{
  "code": "OPERATION_OUTCOME_UNKNOWN",
  "operationId": "ship-01JABCXYZ",
  "status": "RECONCILING"
}
```

Messages must never declare "confirmed failure" or "confirmed success". Public APIs must authorize callers before returning state or receipts and never expose raw database error contexts.

### 31.3. Reliable timestamps for records

Use UTC epoch millis or normalized offset ISO-8601 strings; never mix up seconds and millis. When comparing leases across nodes, account for clock skew and use fencing tokens/CAS versions. `System.nanoTime()` measures **intra-process durations**, not cross-service wall clocks.

## 32. Audit Trails Without Data Leaks

Idempotency ledgers can hold sensitive identifiers. Log safe structured metrics instead:

```json
{
  "event": "idempotency.check",
  "operation": "SHIP_ORDER",
  "decision": "ALREADY_APPLIED",
  "source": "LEDGER",
  "duration_ms": 28,
  "retries": 1,
  "logical_collection": "orders"
}
```

Never log:

- Raw document keys like `customer::email`, full order bodies, or tracking codes.
- JWTs, passwords, or Couchbase connection strings.
- SQL++ statements containing literal emails/PII or bind values.
- Raw `CouchbaseException`/`ErrorContext` carrying sensitive keys/endpoints.
- HMAC secrets used for request fingerprinting.
- Idempotency keys embedding PII when derived from domain identifiers.

### 32.1. Low-cardinality metrics

Track:

- `idempotency_attempt_total{operation,outcome}`.
- `idempotency_duplicate_total{operation}`.
- `idempotency_payload_conflict_total{operation}`.
- `idempotency_reconciliation_total{operation,result}`.
- `idempotency_processing_age_seconds{operation}`.
- `db_write_ambiguous_total{operation}`.
- `db_cas_conflict_total{operation}`.
- p95/p99 latency and retry amplification.

Never put `operationId`, `orderId`, `tenantId`, or raw fingerprints into metric labels (high cardinality and identity leakage).

### 32.2. Signs of uncontrolled duplicate writes

- One operation ID produces multiple duplicate business events.
- Counters grow faster than unique commands.
- `UNKNOWN_COMMIT` climbs with no reconciliation worker draining it.
- Ledger `PROCESSING` entries hang past lease deadlines.
- Duplicate key conflicts rise alongside fingerprint mismatches after a deploy.
- Transaction retries exceed business command counts.
- DLQ replays occur after ledger TTLs already expired.

Alert on these signals instead of tracking only "HTTP success rate after retries".

## 33. Shedding Load During Outages: Budgets and Jitter

Even idempotent operations trigger retry storms if all clients retry simultaneously.

Design:

1. Max attempts and end-to-end deadlines.
2. Exponential backoff + jitter.
3. Circuit breakers, bulkheads, and rate limits.
4. Cancellation propagation.
5. Operation IDs held constant across retries.
6. No retries for path/schema, auth, config, or state conflicts.
7. Separate reconciliation queues off the critical HTTP path when outcomes remain unresolved.
8. Backoff sleeps capped to remaining deadline budget.

### 33.1. Enforcing deadlines across whole business commands

```text
Deadline: 2,000 ms
Attempt 1: 400 ms
Backoff: 100 ms
Attempt 2: 400 ms
Backoff: 200 ms
Attempt 3: remaining budget
```

Never give **each** attempt a 2s timeout and let the call take 6–8s. Since the SDK also retries internally, application retries must track total dispatches.

### 33.2. Retrying a read vs. retrying a write

Read-only `get` calls can use `Retry.backoff` filtered to transient faults. Writes dispatched with unknown outcomes must transition to **reconciliation** instead of letting generic Retry operators re-subscribe.

## 34. Test Fixtures for the Single-Document Marker Pattern

Use a dedicated test collection and a fresh key per test. Example fixture:

```java
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.json.JsonObject;

String testId = "order::idem::test-008";

JsonObject fixture = JsonObject.create()
    .put("_class", "order-document")
    .put("schema_version", 2)
    .put("state", "READY")
    .put("shipping", JsonObject.create()
        .put("tracking_code", null))
    .put("stats", JsonObject.create()
        .put("status_changes", 4))
    .put("modified_at_ms", 1795104000000L)
    .put("modified_by", "checkout-service")
    .put("last_operation_id", "")
    .put("last_request_fingerprint", "")
    .put("history", JsonArray.create());

orders.insert(testId, fixture);
```

Never share one key across parallel tests without isolation/reset. Never inject deliberate faults in production. If `_class`/`@TypeAlias` matters for Spring Data, add a repository-created fixture to test mapping compatibility.

## 35. Test 1: Calling the Same Operation ID Twice Causes No Double Effect

Steps:

1. Insert `READY` fixture with counter=4 and 0 history events.
2. Call `ship(testId, O1, F1, tracking, actor)`.
3. Assert `APPLIED`, state `SHIPPED`, counter=5, 1 history event.
4. Call **again with the same `O1/F1`**.
5. Assert `ALREADY_APPLIED`.
6. Read raw JSON: counter remains 5, history still has 1 event, and audit fields were untouched by the duplicate call.
7. Server CAS should remain unchanged on a read-only replay; never assert CAS incremented.

### 35.1. Testing key reuse with a different payload

Call `ship(testId, O1, F2, anotherTracking, actor)` after `O1/F1` completed. Assert `REUSED_KEY_WITH_DIFFERENT_PAYLOAD` with counter, tracking, and history untouched.

**Never** treat matching `operationId` as permission to overwrite a different tracking code and return success.

## 36. Test 2: Two Pods Concurrently Using the Same Idempotency Key

Use a barrier so two threads/requests read `READY`/CAS before mutating:

```text
A reads READY/CAS C1
B reads READY/CAS C1
A mutates with CAS C1 -> succeeds
B mutates with CAS C1 -> CasMismatch
B reloads, sees marker O1/F1, returns ALREADY_APPLIED
```

Assert:

- Only **one** increment+append committed.
- Both callers receive semantically consistent results.
- Zero duplicate events.
- No lost audit fields or unintended tracking edits.

When two pods share a key with **different fingerprints**, one wins and the other returns conflict—never duplicate success for mismatched intents.

## 37. Test 3: Server Committed, Then Response Lost

A mock throwing *before writing* does not prove idempotency. Simulate:

1. Mutation actually persists into fixture/test-double state.
2. Response is dropped or converted into `AmbiguousTimeoutException` for the client.
3. Handler **does not resend the mutation immediately**.
4. Reconciliation reads marker, fingerprint, and state.
5. Because commit succeeded properly, it returns `ALREADY_APPLIED`/logical success.
6. Counter and history still reflect exactly one execution.

Do not break production networks. Use fault-injection proxies, test harnesses, or contract-compliant doubles implementing "commit then fail response". Random timeouts alone do not guarantee hitting this branch.

### 37.1. Control test: not committed and response lost

Simulate the request never reaching the server. Readback finds no marker; depending on domain/ledger/fencing, the service may perform a conditional retry. Never assume every absence guarantees the operation never committed.

## 38. Test 4: Process Crash Between Claim and Business Update

With a separate non-transactional ledger:

```text
write ledger PROCESSING -> crash -> order remains READY
```

Assert:

- Duplicate requests never return success.
- Lease/recovery/fencing policies engage.
- A new worker checks state and takes over per protocol without creating duplicate effects.
- An old worker waking past lease expiry **cannot** commit thanks to fencing/CAS.

Also test crashing **after** the business write and **before** marking the ledger `COMPLETED`: handlers must reconcile without re-running non-idempotent mutations.

### 38.1. Contrast with transactions

When ledger and order share a transaction, verify:

- Crash before commit → zero visible partial commits.
- Commit completed → both ledger and order show valid states.
- `TransactionCommitAmbiguousException` → handler retains unknown and reconciles per protocol.
- Lambda re-runs → zero email/payment external side effects.
- Non-transactional visibility/unstaging follows SDK rules without assuming every read sees both docs immediately during recovery.

## 39. Test 5: Overwritten Marker and Expired TTL

### 39.1. Overwritten marker

After `O1` ships, run command `O2` updating metadata and overwriting `last_operation_id`. Replay `O1`. Handler must not treat "different marker" as proof `O1` never ran; inspect ledger/history/state and protect the state machine.

### 39.2. Expired TTL

Give test ledgers a very short TTL. After expiry, replay the same operation ID. Observe the risk of treating an old command as new, and mitigate via proper retention or terminal-state invariants.

### 39.3. Fingerprint normalization

Two JSON bodies sharing intent with reordered properties must yield identical fingerprints **if specified by schema canonicalization**. Two requests with different tracking codes must conflict. Test Unicode, whitespace, omitted vs. explicit `null`, and command schema versions.

## 40. Test 6: Reactive APIs and Backoff

Reactor tests must prove ambiguous writes are never re-subscribed:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

AtomicInteger attempts = new AtomicInteger();
RuntimeException transientError =
    new RuntimeException("synthetic transient");

Mono<String> readOnlySource = Mono.defer(() ->
    attempts.incrementAndGet() <= 2
        ? Mono.error(transientError)
        : Mono.just("ok")
);

StepVerifier.withVirtualTime(() ->
    readOnlySource.retryWhen(
        Retry.backoff(2, Duration.ofSeconds(1))
            .jitter(0)
            .filter(error -> error == transientError)
    )
)
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(4))
    .expectNext("ok")
    .verifyComplete();

assert attempts.get() == 3;
```

This tests **retry mechanics** with a synthetic error; it does not simulate SDK timeouts. Write a separate test with an `AmbiguousTimeoutException`/test double on a mutating source proving the policy **does not retry** and transitions to reconciliation.

### 40.1. Never instantiate SDK exceptions via guessed constructors

Some Couchbase exceptions require `ErrorContext`/cause arguments. Use mocks, test doubles, or version-compatible fault injection instead of calling `new AmbiguousTimeoutException()` when no zero-arg constructor exists.

### 40.2. Testing reactive cancellation

A client cancelling a `Mono` does not prove the server rolled back a dispatched write. Test cancellation post-dispatch and inspect state/ledger via KV—never return `NOT_APPLIED` solely from a cancellation signal.

## 41. Production-Readiness Testing Matrix

| Case | Expected outcome |
| --- | --- |
| Same key + same fingerprint after success | Returns identical logical outcome; no second mutation. |
| Same key + different fingerprint | Conflict; no overwrite. |
| Different key + same aggregate | State machine/CAS enforced; not treated as duplicate. |
| Two pods with same key/snapshot | One effect; second pod reloads and deduplicates. |
| Stale CAS due to cancel command | Reloads `CANCELLED`; refuses to ship. |
| GET or lookup timeout | Bounded read retry; no mutation. |
| Ambiguous timeout **after commit** | Reconciles; no double increment/append. |
| Ambiguous timeout **before commit** | Never falsely claims applied. |
| Durability ambiguous | Never downgrades or blindly retries. |
| Multi-spec path error | Atomic failure; zero partial state/audit. |
| Ledger claim crash | `PROCESSING` recovered; never fakes success. |
| Ledger post-write crash | Reconciles via marker; no repeat effect. |
| Transactional ledger + order | No logical partial commit; duplicate conflicts checked. |
| Transaction lambda rerun | Zero external side effects inside lambda. |
| Transaction commit ambiguous | Verifies outcome via ledger/transaction protocol. |
| Outbox dispatcher publishes then crashes | Consumer deduplicates by event ID. |
| Overwritten last marker | Never concludes old op didn't run. |
| Ledger TTL expired | Replay risk mitigated per retention policy. |
| SQL++ SELECT misses recent mutation | Never uses GSI lag as proof of non-commit. |
| SQL++ UPDATE retried | Zero double effects. |
| Stale Spring `@Version` entity | Reload + revalidate; never re-saves stale body. |
| Raw SDK audit fields | Business + audit updated in one atomic mutation. |
| Security/tenant | Scoped keys/auth; no cross-tenant receipts. |
| Privacy/metrics | No logged payloads/keys/PII; bounded labels. |
| Retry storm | Max attempts, jitter, circuit breakers. |
| Reactor `retryWhen` | Filtered errors; never repeats ambiguous writes. |
| Fault injection | Simulates commit-then-response-loss, not only pre-write throws. |

## 42. Runbook for Ambiguous Write Timeouts

1. **Identify the business command**: operation type, idempotency key, tenant/resource scope (via authorized tooling).
2. **Identify category**: `AmbiguousTimeout`, `DurabilityAmbiguous`, `TransactionCommitAmbiguous`, or CAS conflict?
3. **Stop blind retries** on non-idempotent writes.
4. **Check SDK retry history**, overall deadlines, and node/service health.
5. **Look up ledger/marker via KV by key**, not solely SQL++ queries that may lag.
6. **Verify fingerprint and authorization**; never serve another command's receipt.
7. **Inspect state/counter/history** per storage contract and check whether the marker was overwritten.
8. **Classify** as `ALREADY_APPLIED`, `NOT_PROVEN_APPLIED`, or `INCONCLUSIVE`/`CONFLICT`.
9. **When evidence is insufficient**, route to reconciliation queue or manual review; never declare definite failure.
10. **If external effects exist**, query PSP/broker/downstream receipts by stable operation/event ID.
11. **Bound attempts, backoff, jitter, and concurrency** to avoid retry storms.
12. **Never log raw secrets/JSON**; emit categories, metrics, and correlation IDs.
13. **Check ledger retention** to confirm the incident did not exceed deduplication windows.
14. **Add a regression test** covering the exact failure timeline and document schema.

### 42.1. Comprehensive anti-pattern

```java
// Do NOT use:
try {
    chargeCustomer();
    orders.mutateIn(orderId, specs);
    publishShippingEvent();
} catch (Exception ex) {
    chargeCustomer();                // Double charge?
    orders.mutateIn(orderId, specs); // Double counter/append?
    publishShippingEvent();          // Duplicate event?
}
```

You cannot know which step succeeded before the exception. Never retry an **entire workflow** unless every step has its own idempotency or transaction protocol.

## 43. Hands-On Exercises

### Exercise 1 — Classify idempotency

For `get`, `insert`, `upsert`, `replace(CAS)`, `increment`, `arrayAppend`, `arrayAddUnique`, `remove`, and SQL++ `UPDATE`, explain under what assumptions each is safe and why a fixed true/false flag at the domain layer is inadequate.

### Exercise 2 — Stable command ID

Design `Idempotency-Key` for a ship-order API. One business command experiences two HTTP retries and one message redelivery; show all three carry **one** operation ID while having distinct request/trace IDs.

### Exercise 3 — Payload fingerprinting

Canonicalize JSON payloads with differing key orders; compute a stable fingerprint and test conflicts on differing tracking codes, tenants, or command types. Keep raw PII out of logs.

### Exercise 4 — CAS + marker

Write a `lookupIn` reading state, marker, fingerprint, and CAS, followed by a `mutateIn` updating state + marker + counter + event. Test atomicity when one spec has an invalid path.

### Exercise 5 — Duplicate success

Send the same operation ID twice; verify the second call leaves counter, history, audit timestamp, and CAS unchanged when no mutation occurs.

### Exercise 6 — Key reuse with different payload

Send `O1` with tracking A, then `O1` with tracking B. The API must return conflict rather than cached success or silent overwrite.

### Exercise 7 — Two-pod race

Use a barrier so two requests concurrently read READY/CAS with the same operation ID. Assert one mutation commits and the other reads the marker and returns duplicate success.

### Exercise 8 — CAS from business conflict

A reads READY, B cancels the order, A ships with stale CAS. On reload, A must return conflict instead of using the fresh CAS to force shipping.

### Exercise 9 — Ambiguous commit

Simulate a committed mutation whose response is dropped. Reconciliation must detect the marker without double appending or incrementing. Contrast with a pre-dispatch failure.

### Exercise 10 — Non-transactional ledger claim

Simulate crashing after `ledger.insert(PROCESSING)` and before `orders.mutateIn`. Prove why `DocumentExists` alone does not mean the order shipped.

### Exercise 11 — Transactional ledger

Use a Couchbase transaction to write order and receipt atomically. Test duplicate keys, payload fingerprint mismatches, and `TransactionCommitAmbiguousException` via fault injection/harnesses.

### Exercise 12 — Transaction lambda retries

Trigger a conflict forcing lambda re-execution. Prove zero email/PSP side effects inside the lambda and fresh mutable state per attempt.

### Exercise 13 — Outbox dispatcher

Persist order + outbox event in a transaction; simulate the dispatcher publishing and crashing before marking sent. Consumer must deduplicate by event ID.

### Exercise 14 — TTL and replay horizon

Set ledger TTL shorter than broker replay horizon. Observe how replays look like new commands, and design retention/terminal-state guards to prevent replays.

### Exercise 15 — Reactive retries

Wrap lookup + CAS mutation in `Mono.defer`, filtering only `CasMismatchException`. Verify `AmbiguousTimeoutException` never retries and test backoff with `StepVerifier.withVirtualTime`.

### Exercise 16 — SQL++ and index consistency

Run a counter-incrementing `UPDATE`, simulate a timeout, and explain why retrying the query is dangerous. Contrast with `SELECT` using `readonly(true)` and KV readbacks after writes.

### Exercise 17 — Spring Data interoperability

Use an entity with `@Version`, `@Field`, and auditing. Save via Repository, patch via raw SDK, and test stale CAS, exact JSON paths, atomic audit updates, and duplicate commands.

### Exercise 18 — Security/tenancy

Two tenants submit the same operation ID. Design key derivation and authorization preventing cross-tenant receipt reads and preventing keys from acting as proof of identity.

### Exercise 19 — Retry storm

Simulate multiple pods and synchronized redeliveries. Apply max attempts, deadlines, backoff, jitter, and circuit breakers, measuring request amplification and reconciliation queue depth.

### Exercise 20 — Incident runbooks

Write runbooks for post-commit response loss, overwritten markers, expired ledger TTLs, ambiguous transaction commits, PSP charge timeouts, and duplicate outbox events.

## 44. Self-Check Questions

1. Why isn't "assigning the same value twice" sufficient proof of business idempotency?
2. What does `f(f(x))=f(x)` express, and what are its limits in distributed systems?
3. How does at-least-once delivery differ from an exactly-once effect?
4. Why is a timeout a symptom rather than a root cause?
5. How does pre-dispatch differ from a dispatched request?
6. What does `AmbiguousTimeoutException` confirm, and what does it leave unconfirmed?
7. Does `UnambiguousTimeoutException` allow unconditionally retrying an entire business workflow?
8. Does `RequestCanceledException` prove a mutation rolled back?
9. Does the SDK's `BestEffortRetryStrategy` understand payment or order state machines?
10. Why can attaching `retryWhen` to all `CouchbaseException`s cause harm?
11. Which KV APIs are read-only by default?
12. How can `upsert` with identical JSON overwrite another writer?
13. Why isn't a second `insert` throwing exists enough proof the first command succeeded?
14. Why are `increment` and `arrayAppend` non-idempotent?
15. Does `arrayAddUnique` guarantee unique `event_id` fields across JSON objects?
16. When should an operation ID be generated?
17. Why never regenerate an operation ID inside a retry lambda?
18. How does an operation ID differ from HTTP request IDs, SDK request IDs, and trace IDs?
19. Should idempotency keys be namespaced by tenant and command type?
20. Why must same key + different payload report conflict?
21. What must a canonical payload fingerprint decide?
22. What risk does plain SHA-256 pose when hashing guessable PII?
23. Does a `PROCESSING` ledger entry prove business effects applied?
24. How do check-then-write races happen?
25. What does CAS protect, and what does it not protect?
26. Why never increment CAS manually?
27. Does an atomic multi-spec `mutateIn` ensure exactly-once across retries?
28. Why must the marker live in the same mutation as state, counter, and history?
29. After an ambiguous timeout, what does a matching marker + matching fingerprint support concluding?
30. Does a differing marker prove a command never ran?
31. Why doesn't `last_operation_id` replace a long-term ledger?
32. What crash gap exists between separate ledger `insert` and order `mutateIn`?
33. When is a transaction needed for ledger and business document?
34. Can the Transactions SDK re-run a lambda?
35. Why keep PSP/email calls outside transaction lambdas?
36. How should `TransactionCommitAmbiguousException` be handled?
37. What does `TransactionResult.unstagingComplete()` indicate?
38. Which components does an outbox commit atomically?
39. Why do consumers still need idempotency even with an outbox?
40. What bug occurs if ledger TTL is shorter than replay horizons?
41. How does a processing lease differ from a TTL and a retry deadline?
42. Why does a stale worker need a fencing token after lease expiry?
43. Do raw SDK mutations run Spring auditing and custom converters?
44. How does Spring `@Version` help when retrying repository saves?
45. Why can't SQL++ `UPDATE` share `SELECT`'s retry policy?
46. Why doesn't a query missing a row prove a KV write didn't commit?
47. How does `Mono.defer` help in CAS retry pipelines?
48. Why doesn't reactive cancellation guarantee write rollback?
49. What should diagnostic logs include and exclude?
50. Which failure timelines must be tested with fault injection?
51. Why test **commit then response loss** instead of only mocking pre-write exceptions?
52. When should `UNKNOWN_COMMIT` be returned instead of success or failure?
53. How can retry storms be mitigated without losing recoverability?
54. Why do auth, schema, and config errors need remediation rather than retries?
55. Does command idempotency permit skipping authorization?
56. What must change when high command volume overwrites single markers?
57. When must receipts be stored permanently or long-term?
58. If a duplicate key points to a `REJECTED` receipt, should success be returned?
59. When should reconciliation escalate to manual review?
60. Which effect boundaries must an "exactly-once" business API define clearly?

## 45. References

1. [Couchbase Java SDK — Handling Errors](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): pre-dispatch/dispatch/response stages, idempotency, `AmbiguousTimeout`, `UnambiguousTimeout`, and `BestEffortRetryStrategy`.
2. [Couchbase Java SDK — Error Messages](https://docs.couchbase.com/java-sdk/current/ref/error-codes.html): timeout, CAS, document/keyspace, durability, and SDK exception classification.
3. [Couchbase Java SDK — KV Data Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `insert`, `upsert`, `replace`, `get`, CAS, and expiry.
4. [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): atomic multi-spec mutations, `increment`, `arrayAppend`, CAS, and lookups.
5. [Couchbase Java SDK — MutateInOptions Javadoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/MutateInOptions.html): CAS, durability, expiry, and `preserveExpiry`.
6. [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): `cluster.transactions().run`, transactional `ctx` operations, and callback retries.
7. [Couchbase Java SDK — Transaction Error Handling](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions-error-handling.html): `TransactionCommitAmbiguousException`, commit status, and `unstagingComplete`.
8. [Couchbase Java SDK — Durability Failure Considerations](https://docs.couchbase.com/java-sdk/current/concept-docs/durability-replication-failure-considerations.html): durable write ambiguity, replicas, and persistence.
9. [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): read-only flag, named parameters, and index/query consistency.
10. [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Version`/CAS, `@Field`, and custom mapping.
11. [Spring Data Couchbase — Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): entity operations, sub-document paths, and direct SDK access.
12. [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html): creation/last-modified metadata and context.
13. [Project Reactor — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `retryWhen`, resubscription, and error signals.
14. [Project Reactor — RetryBackoffSpec](https://projectreactor.io/docs/core/release/api/reactor/util/retry/RetryBackoffSpec.html): filters, jitter, backoff, and retry limits.

> **Conclusion:** Before retrying a Couchbase write operation, ask **"does repeating preserve the business effect?"** rather than only asking whether the error is transient. Multi-spec `mutateIn` and CAS provide atomicity and concurrency protection on **one document**, not exactly-once across timeouts and retries. Use stable operation IDs and fingerprints, record markers alongside effects, and read back after ambiguous outcomes; when ledgers and data span multiple keys, use transactions or explicit reconciliation, and pair outboxes with downstream deduplication for external effects. Never blindly retry `increment`, `arrayAppend`, SQL++ mutations, or transaction callbacks holding side effects. **Idempotency is an end-to-end business command contract, not an SDK toggle.**
