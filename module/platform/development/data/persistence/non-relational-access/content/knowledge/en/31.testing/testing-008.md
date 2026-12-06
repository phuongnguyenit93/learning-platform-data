# Testing Timeouts with Unknown Write Outcomes

## 1. Context and Objectives

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications read and write across NoSQL models: MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). Driver configuration, consistency, transactions, indexes, scaling, and error handling remain incomplete if the application assumes every write call returning a timeout left data unchanged.

Suppose an order service sends a command deducting an item from inventory. The database server persists the change, but the acknowledgement response is lost on the wire. The Java client times out and receives an exception. If the application treats the timeout as a failure and sends a fresh deduction command, inventory may be deducted **twice**. Conversely, if it aborts everything on timeout, the user may see a failure message even though the order was already saved.

This topic covers **testing timeouts with unknown write outcomes** (*ambiguous/unknown write outcome*). After studying it, learners should be able to:

1. Distinguish transport failures, database acknowledgements, transaction states, and business outcomes.
2. Design write commands, idempotency keys, receipts, and reconciliation flows sufficient to retry without duplicating business effects.
3. Build fault scenarios **before writing**, **after writing but before response**, **during commit**, and **during reconciliation**.
4. Test with evidence against MongoDB, Redis, Cassandra, and Neo4j instead of only throwing mocked exceptions on the client.
5. Define acceptance criteria, operational observability, and runbooks for handling cases that cannot be confirmed within the deadline.

This lesson focuses on **data writes**, not merely read-query timeouts. A read timeout raises a latency problem; a write timeout can also leave the system uncertain whether the operation took effect.

## 2. A Timeout Is a Client-Side Observation, Not a Conclusion About Data

Consider the minimal timeline:

~~~text
Java client              Network                Database
    |                       |                       |
    | --- write(request) -->| ---------------------> |
    |                       |                 validate command
    |                       |                 write/commit data
    |                       | <---- ACK/result ------ |
    |       X lost ACK      X                       |
    |  client timeout       |                       |
    |                       |                       |
    |  ? written or not     |                 data may have changed
~~~

From the client's perspective, three key possibilities exist:

| Reality at the store | Client observation | What can be concluded |
| --- | --- | --- |
| Request never reached the server or was rejected before taking effect | Timeout or connection error | May not have written, though a single exception is rarely sufficient proof |
| Server applied the effect; ACK or commit result was lost | Timeout | Effect **may already have occurred** |
| Server is still processing, replicas lack consensus, or commit state is unclear | Timeout, write-concern error, commit error | Insufficient evidence to label success or failure |

A request can return **success** to the client while the configured acknowledgement level does not guarantee survival across every failover. Conversely, a durable write may fail to return success to the client. Therefore, distinguish:

- **Accepted:** the server or API received the request; not yet equivalent to written.
- **Applied:** the effect executed within the considered node/transaction scope.
- **Acknowledged:** the client received confirmation at the configured write concern/consistency/durability level.
- **Durable:** the effect satisfies the system's durability commitment, not always implied by a default ACK.
- **Visible:** reads observe the result under a specific consistency model, replica, and session.
- **Confirmed business outcome:** strong enough evidence that the business command completed once, was definitively rejected, or remains unknown.

The goal of testing is to verify **application behavior in all three states: success, proven failure, and unknown**, without discarding information about the third state.

## 3. Business State Model for Testing

Example write command:

~~~json
{
  "operationId": "op-2026-000137",
  "accountId": "account-A",
  "amount": 500,
  "currency": "VND"
}
~~~

Identifiers to keep distinct:

- **`operationId`/`idempotencyKey`:** identifies *one business intent*, stable across all retries of that intent. Must have clear scoping: command type, owner/tenant, and retention window.
- **`attemptId`:** identifies one network call; each retry gets a new `attemptId`. Never use `attemptId` as the deduplication key.
- **`requestHash`:** canonical fingerprint of the business content that must remain unchanged; catches reusing the same key with altered content. Must include every field determining the effect without relying on non-deterministic serialization order.
- **`receipt`/`result`:** record tying `operationId` to `requestHash` and the committed outcome, or a clearly defined workflow state.

Public application outcomes should be modeled as:

| Outcome | Minimum evidence | Client behavior |
| --- | --- | --- |
| `CONFIRMED_SUCCESS` | Durable receipt or business state matching `operationId` and `requestHash` | Return identical result for every retry |
| `CONFIRMED_REJECTED` | Definitive rejection with zero effect, e.g., pre-write validation or transactional rejection receipt | Never retry invalid commands |
| `UNKNOWN` | Timeout/network/commit error without confirming evidence of outcome | Keep `operationId`, reconcile or safely retry |
| `CONFLICT` | `operationId` exists with a different `requestHash`, or business rules forbid application | Report conflict, do not write further |

**Never equate `UNKNOWN` with `FAILED`.** When an interface must respond while the outcome is unclear, it can return `202 Accepted` with `operationId`/status endpoint, or an error code with an explicit retry contract. Exact HTTP codes depend on API design; the invariant to preserve is never promising "not written" without proof.

## 4. Why Retrying the Same Command Is Sometimes Safe and Sometimes Not

An **idempotent** command is one whose repeated application with the same semantics does not alter the outcome after the first execution under defined conditions.

| Command | Characteristic | Risk on timeout and retry |
| --- | --- | --- |
| Set attribute to fixed value: `status="PAID"` | Can be idempotent on final value | Can still emit duplicate events/audits/side effects if unguarded |
| Upsert document with same key and content | Often idempotent on document state | Can bump timestamps, versions, events, or overwrite newer data |
| Increment counter +1; deduct inventory -1 | Non-idempotent without conditions/receipts | One retry can increment or deduct again |
| Create order with server-generated random ID | No fixed identifier | Retry can create a second order |
| Create order with fixed `orderId` and unique constraint | Foundation against duplicate creation | Must distinguish identical vs. altered payloads and transaction state |
| Transfer funds or external payment | Multiple linked effects | Requires cross-system idempotency and reconciliation |

Evaluate **business idempotency**, not mere syntactic idempotency. A fixed `SET` command can still trigger a webhook twice; an `INSERT IF NOT EXISTS` prevents duplicate receipt rows yet does not protect updates to another table unless the two steps are safely coordinated.

## 5. Protection Pattern: Fixed Key + Durable Result + Atomicity

A test-friendly design pattern includes:

~~~text
             submit(operationId, requestHash, command)
                          |
                          v
              Lookup receipt for operationId
                 /                    \
            exists                   absent
              |                         |
    diff hash? -> CONFLICT    apply effect + write receipt
              |                 within an atomic boundary
    same hash -> return                   |
       old result                         v
                                  return same result
                            (or client loses ACK -> UNKNOWN)
~~~

A useful receipt typically holds:

~~~json
{
  "operationId": "op-2026-000137",
  "requestHash": "sha256-of-canonical-business-command",
  "state": "COMMITTED",
  "resultRef": "order-5491",
  "committedAt": "2026-11-29T10:30:00Z"
}
~~~

Mandatory conditions:

1. **Same key, same payload:** replay returns the committed outcome without re-executing the effect.
2. **Same key, different payload:** returns `CONFLICT`; never overwrites the old result with the new payload.
3. **Two concurrent requests with the same key:** at most one takes effect; both cannot slip past the "absent" check.
4. **Receipt and effect must have an atomic relationship or a recoverable workflow.** Writing the receipt and losing connection before executing the effect makes retries think work finished; applying the effect first and saving the receipt later lets retries double the effect.
5. **Receipt retention must cover retry lifetimes and possible delays.** Expiring TTL while clients still retry turns an old command into a brand-new one.
6. **Keys must be properly scoped.** For instance, `(tenant, operation type, operationId)` rather than an arbitrary client string someone else could hijack.

Within one database transaction, receipt and effect can be written together. When effects also reach external systems, use outbox/inbox, receiver idempotency, and reconciliation; never casually claim "exactly once" across a network.

## 6. Choosing Observation Points for Evidence Rather Than Guessing

When a call times out, inspect in order:

1. **Query receipt** by `operationId`, `requestHash`, and identifier scope.
2. **Query business state** by stable identifier (`orderId`, `paymentId`, `eventId`) if receipts are not separate.
3. **Query under matching consistency conditions:** replicas, read concern, consistency level, sessions/bookmarks, post-commit reads, and failover all affect reliability.
4. **Wait and re-check within a finite time budget** if the distributed system has visibility lag.
5. **If still unclear**, keep `UNKNOWN` for manual/automated reconciliation, or retry with the same key only if the protocol guards against duplicate processing.

A read returning "not found" does not always prove a record never committed: you could be reading a lagging replica, async projection, wrong partition, stale snapshot, or an in-flight transaction. A `COMMITTED` receipt from a trustworthy store carries far stronger evidentiary weight than a freshly refreshed dashboard.

Define the **test oracle** (source of truth) before injecting faults:

| Claim to prove | Oracle to use | Insufficient on its own |
| --- | --- | --- |
| No two orders created for one `operationId` | Uniqueness check by `operationId` in primary store, committed effect count | Counting HTTP 200 responses alone |
| Inventory not deducted twice | Compare inventory/version and transaction receipt/effect | Reading an unsynchronized replica alone |
| No duplicate webhooks emitted | Outbox/inbox receipts at receivers and send logs | Checking sender service logs alone |
| Same key, different payload rejected | Receipt hash + conflict code; state unchanged | Checking exception type alone |
| Every `UNKNOWN` eventually resolves or escalates | Operation state after bounded reconciliation and dashboard | Relying solely on auto-retry "finished running" |

## 7. Fault Boundaries That Must Be Tested

To reproduce unknown outcomes, inject faults at the exact moment they happen. A suite that simply throws `TimeoutException` before touching the database **never tests** the case where the server committed yet the client lost the ACK.

| Injection point | Scenario | Expectation |
| --- | --- | --- |
| F0: before sending | Client fails to send or times out acquiring a connection | Zero effect; never generalize to all timeouts |
| F1: mid-send | Request severed; server may receive all or part depending on protocol | App transitions to `UNKNOWN` without proof; reconciles |
| F2: after server applies, before ACK | Server committed; proxy drops response path | Client `UNKNOWN`; receipt/effect exist; same-key retry causes no second effect |
| F3: during commit / waiting for write concern | Commit or replication may finish after client times out | Must verify via oracle at appropriate consistency level |
| F4: after driver ACK, before service persists/publishes result | App crashes or HTTP response drops | Caller retries with same key and receives old result |
| F5: during reconciliation | Read timeout, replica lag, service restart | `UNKNOWN` stays persisted; reconciliation retries never duplicate effect |
| F6: failover and node switch | Primary/leader changes mid-request | Reconcile on new topology; never assume identical ACK, durability, or visibility |
| F7: receipt expired or deleted | Client retries late past TTL/retention | Must have rejection or recovery policy; never silently re-apply effect |

In F2, you need **commit evidence from the backend** (such as a server marker/receipt or failpoint) before severing the ACK. Randomly cutting the network through a proxy after a delay **does not guarantee** hitting F2; such a test proves only "a timeout occurred," not unknown-after-commit.

## 8. General Test Matrix

Construct tests along independent axes:

| Axis | Suggested values |
| --- | --- |
| Fault point | F0–F7 from Section 7 |
| Command type | create, replace/upsert, increment/decrement, multi-step transaction |
| Network outcome | Normal ACK, timeout, connection reset, response drop |
| Retry pattern | No retry, sequential retries, concurrent retries |
| Payload | Same hash, different hash, validation-failing payload |
| Topology | Single node, replica, failover, reconnect |
| Consistency level | Default level, application-required guarantee level |
| Resource pressure | Normal load, exhausted pool, backlog, retry storm |
| Reconciliation | Receipt found, not found, read error, temporarily invisible data |

You do not need the full Cartesian product of all cases. Pick a discriminating minimal set:

1. Timeout before send: zero effect.
2. Timeout after commit and lost ACK: effect happens exactly once.
3. Timeout with unknown drop point: system keeps `UNKNOWN` and reconciles.
4. Same-key retry after timeout: no second record or effect.
5. Two concurrent retries with same key, same hash: converge to one effect.
6. Two retries with same key, different hash: one command rejected.
7. Write succeeds yet HTTP response to user is lost.
8. Retry across primary/leader change and client reconnection.
9. Backend cannot read receipt within deadline: operation remains `UNKNOWN` and escalates.
10. Receipt/TTL nearing expiry: late retry policy verified.

Tests must assert **final state**, **business effect count**, **receipts**, **how the client represents `UNKNOWN`**, and **recoverability**, rather than checking only the timeout exception.

## 9. Designing a Java Gateway to Isolate Write Intent and Outcome

Instead of letting controllers call databases directly and treating every `IOException` as failure, expose an interface returning meaningful outcome information:

~~~java
public record WriteCommand(
        String operationId,
        String requestHash,
        String aggregateId,
        long delta) {}

public enum WriteStatus {
    CONFIRMED_SUCCESS,
    CONFIRMED_REJECTED,
    UNKNOWN,
    CONFLICT
}

public record WriteResolution(
        WriteStatus status,
        String operationId,
        String resultReference,
        String diagnosticCode) {}

public interface WriteGateway {
    WriteResolution submit(WriteCommand command);
    WriteResolution reconcile(String operationId, String requestHash);
}
~~~

Keep the application service responsible for preserving `operationId` across retries. MongoDB, Redis, Cassandra, or Neo4j adapters provide the write implementation, receipt lookup, and error classification. Translating exceptions into `UNKNOWN` must inspect each driver and phase; never write `catch(Exception)` and blindly assume every error means "already written."

In production systems, commands also carry tenant scoping and ownership validation for `operationId`, and `requestHash` is computed from canonicalized payloads. The types above clarify only the test contract, not full security or transaction mechanics.

## 10. Unit Test Model: Commit Succeeds Yet ACK Is Lost

The code below intentionally creates a **synchronous fake store** with an in-memory atomic boundary. It writes both effect and receipt first, then throws a timeout to simulate F2. This tests application retry logic and **does not replace** integration tests for durability, failover, or driver behavior.

~~~java
import java.util.HashMap;
import java.util.Map;

final class SimulatedTimeout extends RuntimeException {
    SimulatedTimeout() {
        super("ACK lost after commit");
    }
}

final class FakeAtomicWriteStore {
    record Receipt(String payloadHash, long resultingBalance) {}
    record Result(boolean wasNew, long balance) {}

    private final Map<String, Receipt> receipts = new HashMap<>();
    private final Map<String, Long> balances = new HashMap<>();
    private boolean loseNextAckAfterCommit;

    synchronized void loseNextAckAfterCommit() {
        loseNextAckAfterCommit = true;
    }

    synchronized Result apply(
            String operationId, String payloadHash,
            String accountId, long delta) {
        Receipt previous = receipts.get(operationId);
        if (previous != null) {
            if (!previous.payloadHash().equals(payloadHash)) {
                throw new IllegalArgumentException("IDEMPOTENCY_CONFLICT");
            }
            return new Result(false, previous.resultingBalance());
        }

        // In this fake, effect and receipt share the synchronized boundary.
        long newBalance = balances.getOrDefault(accountId, 0L) + delta;
        balances.put(accountId, newBalance);
        receipts.put(operationId, new Receipt(payloadHash, newBalance));

        if (loseNextAckAfterCommit) {
            loseNextAckAfterCommit = false;
            throw new SimulatedTimeout();
        }
        return new Result(true, newBalance);
    }

    synchronized long balance(String accountId) {
        return balances.getOrDefault(accountId, 0L);
    }

    synchronized Receipt receipt(String operationId) {
        return receipts.get(operationId);
    }
}
~~~

JUnit 5 verifying **timeout does not lose the effect and retry does not double the effect**:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AmbiguousWriteTest {
    @Test
    void commitSucceededButAckLostRetryMustNotApplyTwice() {
        FakeAtomicWriteStore store = new FakeAtomicWriteStore();
        store.loseNextAckAfterCommit();

        assertThrows(SimulatedTimeout.class,
                () -> store.apply("op-7", "hash-A", "account-1", 500));

        // Oracle reads persisted state: the operation actually happened.
        assertEquals(500, store.balance("account-1"));
        assertNotNull(store.receipt("op-7"));

        // Retry with the EXACT same intent.
        FakeAtomicWriteStore.Result replay =
                store.apply("op-7", "hash-A", "account-1", 500);

        assertFalse(replay.wasNew());
        assertEquals(500, replay.balance());
        assertEquals(500, store.balance("account-1"));
    }

    @Test
    void sameKeyDifferentPayloadMustNotChangeBalance() {
        FakeAtomicWriteStore store = new FakeAtomicWriteStore();
        store.apply("op-8", "hash-A", "account-1", 500);

        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> store.apply("op-8", "hash-B", "account-1", 999));

        assertEquals("IDEMPOTENCY_CONFLICT", error.getMessage());
        assertEquals(500, store.balance("account-1"));
    }
}
~~~

This test also exposes a common mistake: replacing the `receipt` map with a map storing only a boolean `processed` leaves the app unable to tell whether a retry payload matches the original; keeping receipts without an atomic link to the effect still lets crashes between the two steps corrupt data.

### 10.1. Concurrency Testing

Submit multiple tasks via `ExecutorService`, all calling the same `operationId` and `requestHash`, using `CountDownLatch` to start nearly simultaneously. Expectations:

- Balance increases only once.
- All calls completing (after retry/reconciliation if needed) observe the same business outcome.
- When the same key is submitted with different hashes, only one hash succeeds; the other receives `CONFLICT`.

With a `synchronized` fake, invariants are proven within one process. On real systems, repeat the test across **multiple service instances** to confirm backend uniqueness constraints/transactions coordinate access rather than JVM locks.

## 11. Bounded Retry and Reconciliation Strategy

An algorithm handling `UNKNOWN` should have three distinct branches: **safe retry**, **state verification**, and **escalation on budget exhaustion**.

~~~text
submit(opId, hash, command)
  |
  +--> confirmed success/rejected/conflict --> return durable outcome
  |
  +--> timeout/unknown
          |
          +--> reconcile(opId, hash) via trusted read source
          |       |
          |       +--> receipt matching hash, committed --> success
          |       +--> receipt differing hash --> conflict
          |       +--> proven rejection --> rejected
          |       +--> not seen / read error --> still UNKNOWN
          |
          +--> if budget remains and primitive is replay-safe:
          |       retry EXACT same operationId, payload, hash
          |
          +--> deadline exceeded / uncertain:
                  persist UNKNOWN + reconciliation schedule + alert
~~~

Retry principles:

- Reuse the **same `operationId`**; a new attempt must never generate a new `operationId`.
- Use **exponential backoff + jitter**, capping attempt counts and total deadline to prevent retry storms.
- Separate retriable errors (network drop, election, timeout) from non-retriable errors (validation, hash conflict, invalid business preconditions).
- Even when the initial outcome is `UNKNOWN`, retries must not corrupt data thanks to idempotency keys and atomic conditions.
- Failing to find a receipt on one read may guide a retry only inside a replay-safe model; never treat it as proof of "uncommitted."
- When `UNKNOWN` outlives the budget, enqueue the operation for reconciliation and expose status lookup by `operationId`.

Example test-environment policy: max 3 attempts, total application timeout 5 seconds, re-reconcile at 1, 5, and 30 seconds. These numbers are **illustrative test parameters**, not universal optimal settings; tune them to each system's SLOs, p99 latency, load cost, and durability.

## 12. MongoDB: Retryable Writes, Write Concern, and Ambiguous Commit Results

MongoDB provides related features that still do not replace business idempotency:

1. Driver **retryable writes** can retry certain supported commands under specific conditions. They do not guarantee deduplication across every timeout horizon, session, topology, and code path.
2. **Write concern** governs write acknowledgement strength. A timeout waiting for write concern does not prove the operation was not applied.
3. **Transactions:** when commit returns an ambiguous state, you may encounter an error label corresponding to *unknown transaction commit result*. Follow commit-retry and reconciliation protocols rather than rerunning the entire transaction body with external side effects.
4. **Read concern/read path:** a read from a lagging replica or stale snapshot is not a strong enough oracle to disprove a commit.

### 12.1. Structuring Receipt and Effect in One Transaction

Suppose balance updates and receipts are written in one MongoDB transaction, backed by a **unique index** on `receipt.operationId` (or a composite tenant/operation key). Illustrative MongoDB Java Sync Driver snippet:

~~~java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.inc;

void applyInTransaction(
        MongoClient client,
        MongoCollection<Document> receipts,
        MongoCollection<Document> balances,
        String operationId,
        String payloadHash,
        String accountId,
        long amount) {

    try (ClientSession session = client.startSession()) {
        session.startTransaction();
        try {
            receipts.insertOne(session, new Document("_id", operationId)
                    .append("hash", payloadHash)
                    .append("accountId", accountId)
                    .append("state", "COMMITTED"));

            var result = balances.updateOne(
                    session, eq("_id", accountId), inc("balance", amount));
            if (result.getMatchedCount() != 1) {
                throw new IllegalStateException("Account does not exist");
            }

            session.commitTransaction();
        } catch (RuntimeException exception) {
            // Production code must classify commit errors: outcome may be UNKNOWN.
            // Never call abort and claim the transaction did not commit.
            throw exception;
        }
    }
}
~~~

This snippet illustrates **the atomic boundary**, not a complete transaction retry loop. Create a unique index or use unique `_id`, configure read/write concern, and implement duplicate-key handling. On duplicate receipt insertion, never blindly report success: read the existing receipt, compare `requestHash`, and return the prior result or `CONFLICT`. On commit timeout, the state may be `UNKNOWN`; closing the session does not prove rollback.

### 12.2. Required MongoDB Tests

| Scenario | Test action | Oracle |
| --- | --- | --- |
| Failure before command sent | Block request at proxy | Zero receipts; zero effect |
| Transaction commit succeeds, ACK lost | Sync on commit marker then cut response | Exactly 1 receipt and 1 effect; client reports `UNKNOWN` |
| Duplicate request | Resend old `operationId`/hash | Balance does not increase again |
| Hash conflict | Send old `operationId` with new hash | No new effect; returns `CONFLICT` |
| Failover during commit | Exercise on test replica set | Reconciles accurately; never infers rollback from timeout |
| Write concern timeout | Configure delayed replica ACK scenario | Never confuses ACK error with "unwritten" |

MongoDB transaction error labels have distinct rules: transient errors in the transaction body may require rerunning the transaction depending on the case; **unknown commit results** require retrying commit on the open session or reconciling by `operationId` when unable to continue, avoiding re-running external side effects. Tests must distinguish both groups.

## 13. Redis: Commands May Have Executed Even When the Socket Times Out

Redis typically executes individual commands atomically on a node, yet clients cannot conclude a command did not run merely because a socket read timed out. For example, `INCRBY` may have completed while the updated value response was lost. Retrying `INCRBY` unguarded increments twice.

For effects residing on the same Redis node/slot, a **Lua script** can check the receipt and update the counter. Be very careful: Redis executes scripts atomically relative to other clients, yet **never rolls back commands already run before an error inside the script**. The safer example below stores balance and receipt inside the **same Redis hash key**, then updates both fields via **a single `HSET` command** after validating inputs. It suits illustrating aggregate deduplication, not a long-term financial ledger:

~~~lua
-- KEYS[1]: account hash key, e.g. account:{account-1}
-- ARGV[1]: operationId scoped to account
-- ARGV[2]: requestHash covering accountId and delta
-- ARGV[3]: delta, bounded integer
local receiptField = "receipt:" .. ARGV[1]
local prior = redis.call("HGET", KEYS[1], receiptField)
if prior then
  if prior == ARGV[2] then
    return 0                    -- REPLAY: no second effect
  else
    return 2                    -- CONFLICT
  end
end

local previous = redis.call("HGET", KEYS[1], "balance")
local balance = tonumber(previous or "0")
local delta = tonumber(ARGV[3])
if not balance or not delta
   or delta ~= math.floor(delta)
   or math.abs(balance) > 9007199254740991 then
  return redis.error_reply("Invalid number")
end
local nextBalance = balance + delta
if math.abs(nextBalance) > 9007199254740991 then
  return redis.error_reply("Balance outside safe numeric range")
end

-- A single HSET updates both fields in the same key.
redis.call("HSET", KEYS[1],
    "balance", tostring(nextBalance),
    receiptField, ARGV[2])
return 1                        -- FIRST APPLY
~~~

This example illustrates idempotency for a counter/aggregate; it omits `resultRef`, audit metadata, negative-balance checks, and full financial arithmetic rules. It uses integers within Lua's exact numeric range; real financial systems should choose more suitable representations and primitives. Receipt fields in the same hash **grow with every `operationId`**; design safe retention/archival, guard against eviction, and avoid purging receipts before the replay window closes. For **multi-key** scripts in Redis Cluster, keys must share a hash slot. Never execute `INCRBY` followed by `SET` receipt in two separate `redis.call` invocations expecting Redis to roll back `INCRBY` if `SET` fails.

Redis test checkpoints:

- Timeout after `EVAL` updates balance and receipt via `HSET`: same-key retry returns replay without incrementing twice.
- Same `operationId` with different hash: returns conflict, counter unchanged.
- Two clients running the script concurrently: only one applies the effect.
- Receipt cleaned up, evicted, or expired via a separate ledger while clients still retry: test whether stale commands re-apply; choose proper retention or move receipts to more durable storage.
- Redis restart/failover after ACK or right when ACK drops: verify durability guarantees per configured AOF/RDB/replication. Single-node atomicity **does not equal** durability across failovers.
- Where stronger guarantees are needed, understand the exact semantics and limits of `WAIT`, `WAITAOF`, and your deployment; never interpret them as cluster-wide consensus transactions.

Redis `MULTI/EXEC` groups commands transactionally per Redis semantics, yet does not resolve **whether `EXEC` ran** when its response is lost. Tests still need receipts or reconcilable state.

## 14. Cassandra: Write Timeouts, Consistency, and Conditional Writes

Cassandra organizes data by partitions, replicas, and consistency levels. When a client hits a write timeout, some replicas may already have received the write or the write may still propagate asynchronously. Acknowledged replica counts, coordinator handling, and write types shape the outcome, yet a client-observed timeout **is never proof that data does not exist**.

### 14.1. Commands Behave Differently

| Cassandra write pattern | Retry considerations |
| --- | --- |
| Upsert same primary key, same values | May converge to the same final state, though timestamps/TTL, concurrent writes, and LWW still matter |
| Counter increment | Never retry arbitrarily after timeout; increment may already have applied |
| `INSERT ... IF NOT EXISTS` (LWT) | Can establish a unique business record; inspect `[applied]` and handle timeouts |
| Conditional update by version | Reduces risk of applying stale commands; requires consistent version/condition management |
| Receipt in a different partition from effect | No cross-step atomicity from receipt `IF NOT EXISTS` alone; requires recovery workflow |

Example identifying a command by a stable business key:

~~~sql
CREATE TABLE payment_commands (
    command_id text PRIMARY KEY,
    account_id text,
    amount bigint,
    payload_hash text,
    state text
);

INSERT INTO payment_commands (
    command_id, account_id, amount, payload_hash, state
) VALUES (?, ?, ?, ?, 'ACCEPTED')
IF NOT EXISTS;
~~~

If `payment_commands` **is itself the desired effect**, `INSERT IF NOT EXISTS` prevents creating two commands with the same key. If the system must also update a balance in another table, an `ACCEPTED` row **does not prove the balance changed**. Design a state machine, co-partitioned data model matching Cassandra's capabilities, or step-by-step idempotent handling via outbox and reconciliation.

Never automatically treat an LWT timeout as returning `FALSE`, and never read at overly weak consistency to conclude a command is absent. With LWT, serial consistency, regular consistency, session/driver retries, and topology all affect observability.

### 14.2. Cassandra Matrix Points Needing Extra Care

1. Timeout on normal write where some replicas see the data and others do not.
2. Retrying the same mutation at the chosen consistency level; does final value stay stable?
3. LWT timeout; look up `command_id` and verify `payload_hash` along an appropriate read path.
4. Two coordinators processing competing commands with the same `command_id`; only one payload is accepted.
5. Counter update timeout and unguarded retry: test proves this design is **unsafe**, motivating switching primitives.
6. Coordinator loss or datacenter disruption; system preserves `UNKNOWN` until strong enough evidence arrives.

**Cassandra's oracle** must be defined alongside its consistency model. Reading from one replica does not reflect all replicas, and convergence takes time. Tests must avoid demanding strong read-after-write when configuration does not provide it.

## 15. Neo4j: Transaction Commits, Uniqueness, and Graph Effects

Neo4j provides transactions for graph mutations. A commit may be durable per system guarantees while the driver loses the response. A `CREATE` node/relationship without uniqueness keys can duplicate graph elements on retry.

Protection combines a uniqueness constraint on the idempotency key with receipt and effect in **the same graph transaction**:

~~~cypher
CREATE CONSTRAINT write_receipt_key IF NOT EXISTS
FOR (r:WriteReceipt)
REQUIRE r.operationId IS UNIQUE;
~~~

Within one business transaction:

~~~cypher
CREATE (r:WriteReceipt {
  operationId: $operationId,
  payloadHash: $payloadHash,
  state: 'COMMITTED'
})
WITH r
MATCH (a:Account {id: $accountId})
SET a.balance = a.balance + $delta
RETURN r.operationId AS operationId, a.balance AS newBalance;
~~~

**Precondition for this example:** `Account` must exist; the transaction must verify a row was returned, rolling back rather than committing an orphaned receipt if unmatched. Configure appropriate constraints and explicit transactions. On duplicate `operationId` `CREATE`, distinguish valid duplicate replays from `requestHash` conflicts via a separate receipt query; never treat every constraint error as success.

In the Java Neo4j Driver, transaction functions such as `executeWrite` can automatically retry eligible transient errors. Therefore, the transaction function body must be safe to re-execute; never call external payment gateways, send emails, or emit non-idempotent notifications inside transaction callbacks. Push events to an outbox and process them separately.

In clustered deployments, bookmarks/sessions and routing affect causal read-after-write visibility. Tests should read back along a path with appropriate causal consistency when verifying receipts, rather than querying an arbitrary follower and concluding the effect is missing.

Required Neo4j tests: lost commit ACK, contention on the same receipt key, hash conflicts, transaction retries, failover, graph traversals confirming one business node/relationship, and readback on valid sessions.

## 16. Testing Multi-NoSQL Systems and External Side Effects

A service may write orders to MongoDB, update Redis cache, create Neo4j projections, and publish events for Cassandra workers. In this architecture, **there is no default single transaction spanning all four systems**. A timeout at one step cannot be resolved by blindly retrying every step without preserving business identity.

A realistic flow:

~~~text
API receives operationId
    |
    v
MongoDB transaction: order + outbox event
    |
    v
Outbox publisher (may re-emit on timeout/lost ACK)
    |
    +-- Redis consumer: idempotent cache mutation/invalidation
    +-- Cassandra consumer: upsert/projection by eventId/version
    +-- Neo4j consumer: update graph by eventId/version
~~~

In tests, a committed API operation where the publisher loses the broker ACK or a consumer fails to report completion must be handled as **potentially repeated delivery**. Every consumer must track `eventId`, version, or an idempotency key scoped to its effect. If a projection updates before saving the event receipt, a timeout between the two steps can still duplicate effects; receiver tests must reflect that storage's atomicity limits.

Deletions are especially hazardous: an old delete event retried after a newer record is created can accidentally wipe live data. Tests must verify version checks, fencing tokens, or tombstones, especially when ordering differs across partitions, queues, and databases.

Never claim "end-to-end exactly once" simply because a broker or driver retries. What tests can prove is: **one `operationId` produces one business effect**, within declared boundaries and retention windows, under stated durability and ordering assumptions.

## 17. Fault-Injection Toolkit for Integration Tests

Available options can be combined:

- **Toxiproxy or controllable TCP proxies:** block connections, inject latency, throttle bandwidth, cut response paths, trigger connection resets. Tests client behavior, retries, and recovery.
- **Database faultpoints/failpoints in test environments:** force timeouts, elections, commit delays, or errors supported by your database version. Verify the failpoint truly models the intended phase.
- **Testcontainers/Docker Compose:** run isolated backends and proxies with resettable test data, and build replica sets/clusters when scenarios demand them.
- **Java barriers/`CountDownLatch` at adapter layers or test hooks:** precisely control "after backend confirms write succeeded, before returning result to application service."
- **Kill/restart service instances:** verify `operationId`/receipts survive restarts and retries from a fresh JVM never produce a second effect.
- **Clock and TTL controls:** create scenarios where receipts near expiry or retries exceed idempotency windows.

**Distinguish test layers:** injecting a fault in a repository wrapper after the database returns success tests how the app handles ACK loss **from adapter to service**. Proving the driver survives ACK loss **from database to driver** requires a harness with backend commit proof and response-path control. Cutting connections randomly via a proxy lacks the precision to prove F2.

### 17.1. Sample Integration Harness Layout

~~~text
JUnit 5 / Spring test runner
        |
        v
Java service -- operationId / requestHash
        |
        v
Controllable proxy / fault injection barrier
        |
        v
Database container(s)
        |
        +--> Receipt/effect oracle reader
        |
        +--> Metrics, logs, traces of the attempt
~~~

Scope test resources with a **fixed `testRunId`** to avoid colliding with other tests. Parallel tests must own distinct namespaces or keys; never destabilize a proxy/network shared across the entire test suite unless that is explicitly the test target.

## 18. Procedure for Testing Post-Commit, Pre-ACK Failure

This is the most critical and hardest scenario to simulate accurately.

**Given**

1. Backend starts with balance 1,000; `operationId=op-101`, `requestHash=H1`, `delta=-200`.
2. Receipt does not exist yet; transaction or script applies effect and receipt per design.
3. Harness has a response-blocking hook between backend/adapter and application.

**When**

1. Client sends write request `op-101`.
2. Harness waits for backend commit proof, confirming receipt for `op-101` exists and balance updated.
3. Harness cuts or stalls the response so the client times out.
4. Client transitions the operation to `UNKNOWN` without minting a new `operationId`.
5. Connectivity recovers; service reconciles and/or retries with the same `op-101`/`H1`.

**Then**

1. Final balance is 800, not 600.
2. Only one logical receipt/effect exists for `op-101`.
3. Retry returns the stored outcome or confirms success from the receipt.
4. Traces record one timeout/unknown before the operation resolves to success.
5. Zero duplicate events, webhooks, or payment charges occur from the retry.

To avoid tests that only "appear" to succeed, capture these diagnostics: `operationId`, `attemptId`, exact fault point, timestamp commit marker appeared, client exception class, receipt snapshot, effect state after stabilization, and reconciliation outcome.

## 19. Testing Early Failures and Proving Rejection

Not every `UNKNOWN` leads to `COMMITTED`. Negative tests are needed to ensure the system never falsely returns success for unexecuted commands.

Examples:

- **Pre-send validation failure:** missing `accountId`, malformed amount; API rejects definitively with zero effect. No `UNKNOWN` state needed.
- **Transactional business rejection:** insufficient balance; `REJECTED` receipt written per design or transaction condition proves rollback. Retrying the same key returns the same rejection.
- **Network failure before backend receives any bytes:** harness proves the request was never transmitted; once connectivity recovers, a safe retry applies the effect once.
- **Proven transaction rollback:** application marks `REJECTED`/`FAILED` only upon reading reliable rollback/rejection evidence, never guessing from a socket timeout.
- **Duplicate idempotency key with altered payload:** returns `CONFLICT` even when the original command succeeded and is being replayed.

Note: if the system persists receipts for rejected requests too, distinguish permanent rejections (e.g., invalid `requestHash` syntax) from transient rejections that might succeed once source state changes. That policy dictates whether clients may mint a **new intent** with a fresh `operationId`.

## 20. Concurrent Retries, Multiple Instances, and Contention

A single isolated fault rarely exposes race conditions. Key scenarios:

1. Request times out; client retries concurrently with a background reconciliation job.
2. Two service instances receive the same `operationId` after load-balancer retry.
3. Worker restarts mid-retry; a new worker picks up the old `operationId`.
4. Two different payloads share an `operationId` due to a client ID-generation bug.
5. Stale retry arrives after an operation was canceled or superseded by a newer version.
6. Replica or cache returns a stale receipt while a transaction is committing.

Run cases across multiple JVMs; place barriers forcing two calls to reach the receipt check nearly simultaneously. Tests must rely on real backend enforcement (unique keys, CAS, LWT, or transactions), not `synchronized` or in-process locks in a single instance.

Whenever two distinct intents can target the same aggregate, add **aggregate version, `expectedVersion`, or fencing tokens**. Idempotency keys solve *retrying one intent*; they do not resolve *two valid competing intents*.

## 21. TTL, Retention, and Late Retries

Receipts must not be purged while retries are still permitted without reopening the risk of duplicate execution.

Tests should define:

- Receipt retention duration `T`.
- Client retry window `R`.
- Maximum queue/replay delay `Q`.
- Reconciliation lag and expected outage window `D`.

By design, `T` must cover **all valid retransmission windows** plus an operational safety margin. If `T` is shorter than `R` or `Q`, tests can reproduce an already-processed command executing a second time after expiry.

Where receipts cannot live forever, define clear rules: overly late retries are rejected requiring status checks via another business key, or a durable tombstone/history prevents reprocessing. Increasing TTL alone is insufficient if Redis eviction, failover data loss, backup restores, or asynchronous purges can delete receipts early.

### 21.1. Restore and Replay

Test restoring from backups taken before vs. after commits. If business data is restored without matching receipts, a retry can cause a second effect. Conversely, restoring receipts without effects causes false successes. Verify **consistency of the effect–receipt pair** across backup/restore and migration plans.

## 22. Java-Layer Timeouts and How to Write Assertions

In Java applications, timeouts arise at multiple layers:

| Layer | Example | Meaning when it occurs |
| --- | --- | --- |
| Pool acquisition | Timed out waiting for a connection | Likely not sent yet; verify with evidence rather than guessing |
| Connection setup / server selection | Could not select node/connect | New command likely unexecuted, though distinguish from internal driver retries |
| Socket/read timeout | Waiting for reply after sending | Write outcome may be `UNKNOWN` |
| Operation/deadline timeout | Total client/driver budget expired | May be written, running, or canceled depending on engine |
| Write concern / consistency timeout | Waiting for required ACKs | Partial or full effect may already exist |
| Transaction commit timeout | Commit outcome unclear | Requires commit verification/retry and receipt lookup |
| API gateway / HTTP client timeout | Caller lost response | Backend may already have acknowledged and persisted |

An inadequate test often looks like:

~~~java
// Insufficient test: mock throws timeout before touching backend.
when(repository.save(any())).thenThrow(new RuntimeException("timeout"));
assertThrows(RuntimeException.class, () -> service.createOrder(command));
~~~

This tests only the exception branch; it fails to prove post-commit lost ACK handling. A stronger test verifies **at least four observations**:

~~~text
assert(clientSawTimeoutOrUnknown);
assert(oracleShowsExpectedCommittedEffect);
assert(retryUsesSameOperationIdAndHash);
assert(afterRetryExactlyOneBusinessEffectRemains);
~~~

These assertions are requirement pseudocode, not built-in JUnit APIs. In real integration tests, replace them with receipt/effect queries, test instrumentation, and concrete assertions. If the write never actually committed, an F2 test should fail for lack of commit proof rather than passing merely because a timeout occurred.

## 23. Wait Deadlines and Avoiding Infinite Test Hangs

Fault-injection scenarios often wait for replicas, elections, containers, or reconciliation jobs. Avoid fixed `Thread.sleep` followed by blind success assumptions:

- Wait on an observable condition (such as receipt appearance on the selected read path) with a bounded deadline.
- Conclude only after the backend had agreed convergence time.
- If the deadline expires, mark the test **`FAILED`/`INCONCLUSIVE`** with evidence rather than hanging forever or treating "not found" as "not written."
- Use a monotonic clock for elapsed measurements; separate business timestamps inside databases from test-runner clocks.
- Reset proxies/failpoints inside `finally` or test teardown so subsequent tests stay uncontaminated.
- Record fault delay, client timeout, and oracle deadline; avoid flakes from timeouts shorter than container startup.

Define separate deadlines per phase: DB startup, readiness wait, reaching the barrier, triggering the fault, observing timeout, checking receipt, retrying, and verifying effect. Test runners should report which phase failed so application bugs separate cleanly from harness issues.

## 24. Observability in Test and Production Environments

To debug unknown outcomes, emit structured records at API, adapter, and reconciliation boundaries:

~~~text
event=nosql_write_unknown
db_system=mongodb
operation=decrement_inventory
operation_id=op-101
attempt_id=a-2
exception_category=socket_timeout
resolution_state=UNKNOWN
reconcile_due_at=...
~~~

**Security:** log `operation_id` only per policy; never log raw payloads, payment tokens, passwords, or Redis keys. Use internal correlation/`trace_id` values to trace operations. Never put `operationId`, `accountId`, `requestId`, or exception messages into **metric labels**, as that causes unbounded cardinality.

Suggested low-cardinality metrics:

| Metric | Type | Bounded labels | Purpose |
| --- | --- | --- | --- |
| `nosql_write_attempts_total` | counter | `db_system`, `operation`, `outcome_category` | Rate of success/timeout/rejected |
| `nosql_write_unknown_total` | counter | `db_system`, `operation` | Track `UNKNOWN` occurrences |
| `nosql_write_reconciliation_total` | counter | `db_system`, `result_category` | Reconciliation outcomes: committed, rejected, unresolved |
| `nosql_write_unknown_pending` | gauge | `db_system`, `operation` | Count of unresolved operations |
| `nosql_write_resolution_duration_seconds` | histogram | `db_system`, `operation` | Latency from `UNKNOWN` to resolution |
| `nosql_write_idempotency_replay_total` | counter | `db_system`, `operation` | Track deduplicated retries |

For SLOs, distinguish **client confirmation latency** from **business completion latency**. A request might commit quickly yet require seconds for client reconciliation; both experiences deserve visibility.

A useful dashboard answers: when did `UNKNOWN` spike, what is the reconciliation success rate, what is the oldest unresolved age, how many retries per operation, failover readiness, and hash-conflict counts. Use bounded enum outcome labels; never group by `operationId`.

## 25. Integration Matrix by Storage System

| Test | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Post-write timeout and lost ACK | Transaction / unique receipt + effect | Lua updating effect and receipt atomically | LWT or write model with stable key | Graph transaction + unique receipt |
| Same-key retry | Read receipt, compare hash, skip second update | Script replay code | Inspect `command_id`/recorded conditions | Constraint + read receipt |
| Two concurrent retries | Unique index/transaction | Atomic script in same slot | LWT and partition boundaries | Unique constraint/transaction |
| Timeout at commit/ACK | Error labels, write concern, failover | Connection reset/replication/persistence | Write timeout/CL/LWT | Unknown commit, managed retries |
| Readback to conclude | Read concern/primary/majority per architecture | Appropriate Redis state/durability | CL/serial CL per model | Session/bookmark/cluster routing |
| Common pitfalls | Retrying full transaction and firing side effects twice | Unguarded `INCRBY`; receipt TTL/eviction | Counter retries; receipt and effect in separate partitions | `CREATE` without constraints; callbacks with external side effects |

**Never assume the same reconciliation approach works across all four stores.** Atomicity, visibility, durability, and retry primitives differ. Each adapter must prove shared invariants using an oracle fitted to that engine.

## 26. Frequently Overlooked Design Mistakes

1. **Treating timeout as rollback:** the server may have committed; retries cause a second effect.
2. **Minting a new UUID per retry:** defeats deduplication even when the database enforces a unique key on UUID.
3. **Writing receipt after effect in a separate transaction:** a timeout in between allows duplicate effects.
4. **Writing receipt before effect without recovery:** the service marks work done even though the effect never ran.
5. **Storing only `processed=true`:** fails to catch same-key/different-payload conflicts and cannot return prior results.
6. **Relying solely on local locks/caches:** other instances can still process concurrently.
7. **Reading caches or lagging replicas to prove non-commit:** draws false conclusions during visibility lag.
8. **Retrying transaction callbacks containing external effects:** emails, payment APIs, and Kafka publishes run multiple times.
9. **Assuming an atomic Redis script prevents data loss:** atomicity differs from durability and replication.
10. **Using Cassandra counters for exactly-once commands without a ledger:** retry increments double-count.
11. **Unique receipt exists without atomicity to the effect:** stopping duplicate receipts does not stop duplicate effects.
12. **Receipt TTL shorter than retry window:** old commands get treated as brand new.
13. **Testing only with mocked exceptions without inspecting the backend:** never proves unknown-after-commit.
14. **Lumping every error into `UNKNOWN`:** masks clear validation/conflicts and clogs reconciliation queues.
15. **Reconciliation without deadlines/escalation:** `UNKNOWN` items hang indefinitely with no owner.
16. **Putting `operationId` into metric labels:** causes high cardinality and spikes operational costs.

## 27. Comprehensive Practice: Multi-Store Ordering Service

**Context:** A Java Order Service accepts `POST /orders` with an `Idempotency-Key` header, stores orders and outbox events in MongoDB, and uses workers consuming events to update Redis caches and Cassandra/Neo4j projections. A client may time out at the gateway, or a worker may time out updating projections.

**Requirement 1 — API Design.** Define `operationId`, `requestHash`, and `resultRef`, along with return statuses for success, conflict, and unknown. Guarantee resending the same intent never creates a second order.

**Requirement 2 — Guard Primary Writes.** Use MongoDB transactions to persist order, receipt, and outbox within one atomic boundary. Create suitable unique keys; specify retry and receipt-lookup rules on unknown commit results.

**Requirement 3 — Guard Downstream.** Each consumer uses stable `eventId`/`aggregateVersion`. Redis uses upsert/invalidation without duplicating effects; Cassandra and Neo4j use receipts/versions or conditional writes. Define rules blocking stale events from overwriting newer versions.

**Requirement 4 — Fault Injection.** Inject F0, F2, F4, F6, and F7; test concurrent same-key requests, hash conflicts, lost worker ACKs, and primary storage failover.

**Requirement 5 — Evidence Collection.** For every case, record fault timestamp, client response, receipt, order count, outbox events, converged projection snapshots, per-consumer effect counts, and conclusions.

### 27.1. Sample Expectation Table

| Case | Client observes | State to prove | Conclusion |
| --- | --- | --- | --- |
| A. Request never reached MongoDB | Timeout | Zero receipts, zero orders | Retry with same key creates exactly one order |
| B. MongoDB committed then lost ACK | Timeout/`UNKNOWN` | One receipt, order, outbox | Retry returns original order, creates no duplicate |
| C. Two `POST`s with same key/hash | One or both wait/reconcile | One order, one receipt, one logical outbox | Both receive `resultRef` upon completion |
| D. Same key, different hash | `CONFLICT` for mismatched command | Order retains original payload | No second order created |
| E. Redis worker loses ACK | Timeout | Mutation per `eventId` has at most one logical effect | Replay converges accurately |
| F. Old event replayed after newer event | May receive redelivery | Projection keeps newer version | State never regresses |
| G. Backend unavailable for minutes | `UNKNOWN` | Operation stays queued with explicit owner | Never reports false success or false failure |
| H. Receipt expired | Very late retry | No extra effect beyond policy | Reject or reconcile via durable source |

### 27.2. Acceptance Criteria

- One `operationId`/hash produces **at most one business effect** within the declared protocol scope, even across timeouts and restarts.
- Altered payloads on the same key are rejected and properly audited/logged.
- Never return false success when receipt and effect diverge.
- `UNKNOWN` has durable, queryable state and reconciles or escalates within deadline.
- Downstream projections converge to the valid version without stale overwrites.
- System avoids retry storms when databases slow down; resources and deadlines stay bounded.
- Tests capture evidence for **exact fault points**, backend state, and retry outcomes rather than inspecting exceptions alone.

## 28. Self-Check Questions

1. If MongoDB throws a socket timeout, why must you not immediately return "order was not saved"?
2. Why must `idempotencyKey` stay constant across all attempts and why must `requestHash` also be compared?
3. Under what scenarios can writing receipt before effect or writing receipt after effect go wrong? What is the general fix?
4. If Redis `EVAL` returned a result yet the reply was lost, what conditions must retries satisfy to avoid incrementing the counter twice?
5. Why can a 10-minute receipt TTL be dangerous if retry queues still hold messages from an hour ago?
6. In Cassandra, what differs between upserting the same primary key and incrementing a counter on retry?
7. If a Neo4j transaction function is rerun by the driver, is sending an email inside the callback safe?
8. Does a proxy causing random timeouts prove lost ACK **after commit**? What additional evidence is needed?
9. Does a replica read returning "not found" prove the earlier write failed?
10. After a service restart, what ensures another worker recognizes an already-processed `operationId`?
11. Under what circumstances can an operation have succeeded in the database yet remain `UNKNOWN` at the API?
12. Which metrics measure pending `UNKNOWN` commands and resolution latency?

**Answer hints:** (1) timeout proves only missing response; (2) same key identifies one intent, hash prevents mismatched reuse; (3) need atomic transactions or recoverable state machines/reconciliation; (4) receipt inside the same atomic boundary, same key/hash; (5) after expiry, stale commands can re-apply; (6) upsert may converge to old value while counter keeps changing; (7) no, external side effects can fire repeatedly; (8) not enough—need commit markers/backend oracle and precise response-cut timing; (9) no, depends on consistency/visibility; (10) durable backend receipt with right scope; (11) lost ACK, unknown commit result, unreliable reads; (12) total `UNKNOWN`, pending gauge, oldest age, reconciliation result/rate/latency, and retry counts.

## 29. Test Design and Review Checklist

- [ ] `operationId` generated per business intent and preserved across retries, reconnects, and restarts.
- [ ] `requestHash` covers all effect-determining fields; same key with different hash returns conflict.
- [ ] Atomic boundary between receipt and effect explicitly stated, or recoverable state machine implemented.
- [ ] Acknowledgement/durability/consistency level specified for every NoSQL store.
- [ ] Tests cover both pre-send failures and post-commit lost ACKs.
- [ ] Oracles measure actual business effects rather than relying solely on client exceptions.
- [ ] Tested sequential retries, concurrent retries, multi-instance execution, and worker restarts.
- [ ] Tested commit ambiguity, failovers, and readbacks along reliable read paths.
- [ ] Zero infinite retries; bounded backoff, jitter, deadlines, and escalation present.
- [ ] Receipt retention covers replay windows and restore plans.
- [ ] Effects in Redis/Cassandra/Neo4j and external systems have appropriate deduplication.
- [ ] Logs, metrics, and traces capture `UNKNOWN` and reconciliation without high-cardinality ID labels.
- [ ] Test harness proves exact fault points, resets proxies on teardown, and preserves debugging evidence.

## 30. Conclusion

A write timeout indicates only that **the caller received no reply within the wait budget**. Whether data was applied, committed, replicated, and made visible is a separate question governed by the primitives and consistency models of MongoDB, Redis, Cassandra, or Neo4j. Good tests must intentionally construct **successful write with lost response**, observe ground truth at the backend, and prove retries carrying the same `operationId` never trigger a second effect.

A reliably operable design combines **stable idempotency keys, `requestHash`, an atomic boundary between receipt and effect, bounded reconciliation, and evidence-backed fault injection**. That is the foundation for Java applications handling unknown write outcomes while protecting business invariants in distributed NoSQL systems.
