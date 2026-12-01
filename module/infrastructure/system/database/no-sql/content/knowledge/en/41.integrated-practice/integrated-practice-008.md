# Setting Up Stale-Read Scenarios and Verifying Consistency Guarantees

A user successfully confirms a booking. The primary NoSQL database has recorded status `CONFIRMED`, version 2, yet a read API hitting a replica, cache, or derived index still returns `PENDING`, version 1. This is a **stale read**. The exact same observation can be valid under an eventual-consistency contract or a bug if the API promised read-your-writes, monotonic reads, or linearizable reads.

This lesson belongs to **Database No SQL → Integrated Practice**. The goal is setting up reproducible experiments, identifying stale state precisely, comparing consistency models, and recording verification evidence.

> **Principle:** Never call a read “stale” before establishing **which write committed**, **which reference point is authoritative**, **which read path returned the older version**, and **which guarantee applies**. A stale read does not mean a write was lost. A write timeout does not mean the server rolled back.

> **Scope boundary:** The Java 21 lab below controls both source and projection in one process, producing stale reads deterministically. It illustrates verification logic, not the distributed/quorum mechanics of MongoDB, Cassandra, DynamoDB, or Redis. To make claims about native engines, run integration tests matching your exact version, topology, read concern/consistency level, and fault model.

## 1. Learning objectives

After this lesson, you will be able to:

- Construct a timeline where source moves v1 → committed v2 while the view remains at v1.
- Build fixtures containing `tenantId`, `bookingId`, `sourceVersion`, `deleted`, and `eventId`.
- Write a `PASS`/`FAIL`/`INCONCLUSIVE` oracle.
- Contrast eventual, read-your-writes, monotonic, causal, sequential, linearizable, bounded staleness, and snapshot reads.
- Implement an event gate, session `minVersion`, fallbacks, and stale-replay guards in Java 21.
- Plan tests for MongoDB source/view, secondary reads, DynamoDB GSIs, Cassandra consistency levels, Redis caches, and search/CDC.
- Measure freshness, stale-read fraction, unknown commits, and recovery time.
- Distinguish stale data bugs from lost updates, dirty reads, and timeouts.

## 2. Sample system

Suppose a Booking API includes:
- Authoritative source: stores bookings and business versions.
- Outbox/CDC: emits post-commit events.
- Read projection: serves customer timelines.
- Redis cache: caches booking details.
- Search index: supports search, allowed to lag.
- Java API and client sessions.

~~~mermaid
flowchart LR
    C["Client session"] --> A["Java API"]
    A --> S[("Authoritative source")]
    S --> E["Outbox / CDC"]
    E --> W["Projection worker"]
    W --> V[("Read projection")]
    A --> V
    A --> R[("Redis cache")]
    W --> I[("Search index")]
    A --> I
    A -. "Session fallback" .-> S
~~~

A single database product can expose multiple read paths with different consistency levels. Reading from a primary, follower, global secondary index, cross-region global table, and search index do not automatically share the same guarantees.

### 2.1. Data v1

~~~json
{
  "tenantId":"T-7",
  "bookingId":"B-91",
  "status":"PENDING",
  "sourceVersion":1,
  "deleted":false,
  "updatedAt":"2026-11-14T09:00:00Z"
}
~~~

### 2.2. Data v2

~~~json
{
  "tenantId":"T-7",
  "bookingId":"B-91",
  "status":"CONFIRMED",
  "sourceVersion":2,
  "deleted":false,
  "updatedAt":"2026-11-14T09:01:00Z"
}
~~~

The comparison anchor is **`sourceVersion` for the same logical key**, not simply `updatedAt`. Timestamps across hosts suffer clock skew and precision limits. Moreover, booking A at v100 is not necessarily newer than booking B at v2 in any global order.

## 3. Reproducible stale-read scenario

~~~text
t0 Source B-91 = PENDING v1
   View   B-91 = PENDING v1

t1 Client A sends confirm expectedVersion=1
t2 Source commits CONFIRMED v2
t3 Client A receives ACK confirmed version 2

t4 Read source -> CONFIRMED v2
t5 Read view   -> PENDING v1
t6 Consumer receives and applies event v2
t7 Read view   -> CONFIRMED v2
~~~

At `t5`, the view lags behind the source. To judge **whether that violates the contract**, ask:
- Which client issued the read?
- Had it already received the v2 ACK?
- Did the read start *after* the ACK?
- Which source and consistency option served the read?
- Did the API promise RYW, strong, or linearizable reads?
- If eventual, what is the freshness bound?

### 3.1. Why use an event gate?

Simply writing to a database and immediately reading a follower may or may not catch lag, making CI flaky. Holding back the consumer from applying event v2 guarantees the view stays at v1; releasing the event afterward deterministically tests convergence.

### 3.2. Do not conflate gated projections with native replica lag

Observing v1 can stem from distinct causes:
- Slow CDC projection.
- Slow replica replication.
- Stale cache.
- Eventual GSI propagation.
- Unrefreshed search index.
- Application querying the wrong namespace or region.

Experiments must report precisely which cause applies.

## 4. Consistency guarantees comparison table

| Guarantee | Meaning | Can source v2, read v1 be valid? |
| --- | --- | --- |
| Eventual consistency | Once writes stop and the system is healthy, replicas eventually converge; no default time bound | Yes, during propagation lag |
| Read-your-writes | A session sees its own writes per contract | No, if that session wrote v2 |
| Monotonic reads | Once a session reads v2, later reads never regress to v1 | No, within the same session |
| Monotonic writes | Write order within the same session is preserved | Does not by itself guarantee latest reads |
| Writes-follow-reads | Subsequent writes preserve dependencies on previously read data | Depends on causal history |
| Causal consistency | Effects are never seen before their causes within a causal context | Yes, for unrelated concurrent updates |
| Sequential consistency | Global order respects each process's program order, not necessarily cross-process real-time order | Yes, in certain schedules |
| Linearizability | Respects real-time precedence; each op appears atomic between invocation and response | No, if the read starts after confirmed write v2 |
| Bounded staleness | Lag never exceeds a defined time or version bound | Yes, while within the bound |
| Snapshot isolation | Transactions read a consistent snapshot that may predate concurrent writes | Valid against an older snapshot |

### 4.1. “Strong consistency” is not one universal setting

The label “strong” can refer to one specific API. Record the engine's exact contract: linearizable, serializable, snapshot, base-table strong read, session consistency, or quorum read.

### 4.2. Eventual consistency does not imply a 5-second bound

If a product sets a 5-second freshness SLO, that is an application-level target to measure and operate. Eventual consistency alone makes no promise that every read converges within 5 seconds.

## 5. Designing the oracle

A test should specify:
- **Given:** source B-91 at v1 and view at v1.
- **When:** source commits v2 while the event is held before the view.
- **Observe:** source reads v2, view reads v1.
- **Then:** evaluate against each read path's guarantee.
- **Recovery:** apply event v2 and verify convergence.
- **Safety:** late-arriving v1 events must never overwrite v2.
- **Deletion:** `DELETE` v3 must never be resurrected by `UPSERT` v2.

Evidence should capture acknowledged `sourceVersion`, `returnedVersion`, read path, client/session, timestamps, region/replica, and consistency settings.

### 5.1. `PASS`, `FAIL`, and `INCONCLUSIVE`

- `PASS`: behavior matches the guarantee across the tested scope.
- `FAIL`: evidence shows a violated guarantee or invariant.
- `INCONCLUSIVE`: write is `UNKNOWN`, read path unclear, missing commit proof, or overlapping operation timing.

Never mark `PASS` merely because no exception was thrown.

## 6. Java 21: runnable deterministic model

This lab contains `Source`, `Projection`, and `SessionReader`. `Source` runs synchronously to give confirmed commit points. `Projection` updates only when the test invokes `apply`. `SessionReader` tracks the minimum version seen by the session.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class StaleReadLab {

    public record Key(String tenantId, String bookingId) {
        public Key {
            if (tenantId == null || tenantId.isBlank()
                    || bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("invalid key");
            }
        }
    }

    public record Booking(
            Key key,
            long sourceVersion,
            String status,
            boolean deleted
    ) {
        public Booking {
            Objects.requireNonNull(key);
            Objects.requireNonNull(status);
            if (sourceVersion < 1) {
                throw new IllegalArgumentException("version");
            }
        }
    }

    public static final class Source {
        private final Map<Key, Booking> rows = new HashMap<>();

        public synchronized void seed(Booking value) {
            if (rows.putIfAbsent(value.key(), value) != null) {
                throw new IllegalStateException("already exists");
            }
        }

        public synchronized Booking read(Key key) {
            Booking value = rows.get(key);
            if (value == null) {
                throw new IllegalStateException("missing");
            }
            return value;
        }

        public synchronized Booking change(
                Key key, long expected,
                String status, boolean deleted
        ) {
            Booking current = read(key);
            if (current.deleted()
                    || current.sourceVersion() != expected) {
                throw new IllegalStateException("conflict");
            }
            Booking next = new Booking(
                    key, Math.addExact(expected, 1),
                    status, deleted);
            rows.put(key, next);
            return next;
        }
    }

    public static final class Projection {
        private final Map<Key, Booking> rows = new HashMap<>();

        public synchronized void apply(Booking event) {
            Booking current = rows.get(event.key());
            if (current == null
                    || event.sourceVersion() > current.sourceVersion()) {
                rows.put(event.key(), event);
            } else if (event.sourceVersion()
                    == current.sourceVersion()
                    && !event.equals(current)) {
                throw new IllegalStateException(
                        "same version different payload");
            }
            // Older events do not overwrite newer events.
            // Deleted records remain as version tombstones here.
        }

        public synchronized Booking readRaw(Key key) {
            return rows.get(key);
        }
    }

    public static final class SessionReader {
        private final Source authority;
        private final Key key;
        private long minVersion = 0;

        public SessionReader(Source authority, Key key) {
            this.authority = Objects.requireNonNull(authority);
            this.key = Objects.requireNonNull(key);
        }

        public void observeWrite(Booking ack) {
            if (!ack.key().equals(key)) {
                throw new IllegalArgumentException("wrong entity");
            }
            minVersion = Math.max(
                    minVersion, ack.sourceVersion());
        }

        public Booking readWithFallback(Projection view) {
            Booking result = view.readRaw(key);
            if (result == null
                    || result.sourceVersion() < minVersion) {
                result = authority.read(key);
            }
            if (result.sourceVersion() < minVersion) {
                throw new IllegalStateException(
                        "minVersion not satisfied");
            }
            minVersion = Math.max(
                    minVersion, result.sourceVersion());
            return result;
        }
    }

    private static void require(boolean value, String reason) {
        if (!value) {
            throw new AssertionError(reason);
        }
    }

    public static void main(String[] args) {
        Key key = new Key("T-7", "B-91");
        Source source = new Source();
        Projection view = new Projection();

        Booking v1 = new Booking(key, 1, "PENDING", false);
        source.seed(v1);
        view.apply(v1);

        // Write v2 is confirmed by the in-memory authority.
        Booking v2 = source.change(
                key, 1, "CONFIRMED", false);
        require(source.read(key).sourceVersion() == 2,
                "source should be v2");

        // CDC event is deliberately not applied yet.
        require(view.readRaw(key).sourceVersion() == 1,
                "expected stale projection v1");

        SessionReader session = new SessionReader(source, key);
        session.observeWrite(v2);
        Booking afterWrite = session.readWithFallback(view);
        require(afterWrite.sourceVersion() >= 2,
                "RYW violated");

        // Release the event and then replay an older event.
        view.apply(v2);
        require(view.readRaw(key).sourceVersion() == 2,
                "view did not converge");
        view.apply(v1);
        require(view.readRaw(key).sourceVersion() == 2,
                "version regressed");

        // A deletion at v3 must survive delayed UPSERT v2.
        Booking v3 = source.change(
                key, 2, "CONFIRMED", true);
        view.apply(v3);
        view.apply(v2);
        require(view.readRaw(key).deleted(),
                "deleted booking resurrected");
        require(view.readRaw(key).sourceVersion() == 3,
                "tombstone version changed");

        System.out.println(
                "PASS: stale v1, RYW v2, convergence v2, " +
                "no regression, no resurrection");
    }
}
~~~

### 6.1. Running the program

In a practice directory with Java 21:

~~~bash
javac StaleReadLab.java
java StaleReadLab
~~~

Expected output:

~~~text
PASS: stale v1, RYW v2, convergence v2, no regression, no resurrection
~~~

### 6.2. Meaning

- The read projection returns v1 while the authority is already at v2.
- Session `minVersion=2` rejects v1 and falls back to the authority.
- Event v2 brings the projection into convergence.
- Late-arriving event v1 does not roll back the version.
- Delete v3 persists as a tombstone without resurrecting.

### 6.3. Limitations

This is a single-process program:
- `synchronized` does not replace replication or quorums.
- Does not measure durability or failover.
- Includes no idempotency ledger for booking creation.
- `minVersion` tracks only a single key.
- Tombstones stay forever in this lab, unlike production retention policies.
- Does not measure stale duration against an SLO.

It helps establish the **right oracle before configuring distributed tests**.

## 7. JUnit Jupiter: three independent tests

Using the public types in `StaleReadLab`:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

final class StaleReadLabTest {

    @Test
    void viewCanBeOlderThanConfirmedSource() {
        var key = new StaleReadLab.Key("T-7", "B-91");
        var source = new StaleReadLab.Source();
        var view = new StaleReadLab.Projection();

        var v1 = new StaleReadLab.Booking(
                key, 1, "PENDING", false);
        source.seed(v1);
        view.apply(v1);

        var v2 = source.change(
                key, 1, "CONFIRMED", false);

        assertEquals(2, source.read(key).sourceVersion());
        assertEquals(1, view.readRaw(key).sourceVersion());

        view.apply(v2);
        assertEquals(2, view.readRaw(key).sourceVersion());
    }

    @Test
    void sessionReadCannotGoBelowOwnWrite() {
        var key = new StaleReadLab.Key("T-7", "B-91");
        var source = new StaleReadLab.Source();
        var view = new StaleReadLab.Projection();

        var v1 = new StaleReadLab.Booking(
                key, 1, "PENDING", false);
        source.seed(v1);
        view.apply(v1);
        var v2 = source.change(
                key, 1, "CONFIRMED", false);

        var session = new StaleReadLab.SessionReader(source, key);
        session.observeWrite(v2);

        assertTrue(session
                .readWithFallback(view).sourceVersion() >= 2);
    }

    @Test
    void lateUpsertCannotUndoDeletion() {
        var key = new StaleReadLab.Key("T-7", "B-91");
        var source = new StaleReadLab.Source();
        var view = new StaleReadLab.Projection();

        var v1 = new StaleReadLab.Booking(
                key, 1, "PENDING", false);
        source.seed(v1);
        view.apply(v1);

        var v2 = source.change(
                key, 1, "CONFIRMED", false);
        var v3 = source.change(
                key, 2, "CONFIRMED", true);

        view.apply(v3);
        view.apply(v1);
        view.apply(v2);

        assertEquals(3, view.readRaw(key).sourceVersion());
        assertTrue(view.readRaw(key).deleted());
    }
}
~~~

These tests intentionally use **minimal data to isolate behavioral distinctions cleanly**. Never replace a crisp oracle with a giant random dataset that lacks assertions.

## 8. Session read-your-writes

Client A:
1. `POST confirm` returns version 2.
2. `GET booking detail` hits a projection still at version 1.
3. The API promises RYW.

To pass:
- Read directly from the authority, or
- Carry `minVersion=2` in the request.
- Route to a replica meeting the watermark.
- Wait within a deadline for the projection to reach v2.
- Fall back to the authority if the view lags.
- Return an explicit not-ready/error status if unmet per policy.

### 8.1. `minVersion` alone does not create the guarantee

Sending a `minVersion=2` header while the server still returns v1 violates an API RYW promise. The server **must check `returnedVersion >= requiredVersion`**.

### 8.2. Tokens must bind to authorization

- `minVersion` belongs to a specific tenant and key.
- Never drop the tenant filter during fallback reads.
- Never accept another tenant's version token.
- Validate and bound token format and size.
- If using opaque tokens, protect them with signatures and expirations.

### 8.3. API-level RYW does not mean the projection is strongly consistent

An API achieving RYW via fallback may still serve eventual projections to other traffic. Reports must separate **API guarantees** from **underlying store guarantees**.

## 9. Monotonic reads

Session B is not the writer, yet:
- B reads replica R1 and sees v2.
- B switches to R2 and sees v1.

If the API promises monotonic reads, v2→v1 is a violation. If the API is purely eventual without session tracking, backward reads can occur legitimately.

Mechanisms:
- Session watermarks / `minVersion`.
- Sticky read routing with explicit failover handling.
- Reading from a sufficiently caught-up replica.
- Bounded waits, source fallbacks, or explicit errors.

**Plain sticky routing** does not prove monotonicity across replica restarts, region failovers, or internal rollbacks; verify engine guarantees or enforce version checks.

## 10. Linearizability and real-time precedence

Linearizability requires every operation to appear to execute atomically at a point between its invocation and response, honoring real-time order for non-overlapping operations.

~~~text
W2 invoked ------- W2 confirmed
                              |
                              R3 invoked ----- R3 returns v1
~~~

If R3 starts *after* W2 completed, no intervening write reverted the state to v1, and R3 uses a read path promising linearizability for that logical object, returning v1 is a violation.

### 10.1. When operations overlap

~~~text
W2 invoked ------------ W2 confirmed
       R3 invoked -------- R3 returns v1
~~~

R3 can be linearized before W2; returning the older value is not by itself a violation.

### 10.2. Never compare `System.nanoTime()` across two hosts

`System.nanoTime()` has no shared epoch across machines. A test controller can wait for W2's confirmation before invoking R3 to establish reliable real-time ordering. In distributed logs, account for clock uncertainty.

### 10.3. Sequential consistency

Sequential consistency requires a single global order respecting each individual process's program order, without forcing real-time precedence across independent processes. Thus cross-client schedules exist where sequential consistency permits reading v1 even after W2 finished on wall-clock time. Never equate sequential consistency with linearizability.

## 11. Causal consistency: seeing cause before effect

Two events:
- E1: Booking B-91 confirmed at v2.
- E2: Notification N-1 created because booking confirmed, carrying dependency `B-91 >= v2`.

Showing N-1 in a read model before E1 is visible within the same causal context can violate promised causal consistency.

### 11.1. Practice

1. Seed booking v1.
2. Commit E1 (booking v2).
3. Create notification N-1 carrying dependency E1.
4. Delay E1 while letting E2 reach the consumer.
5. A causal-aware consumer must not publish N-1 independently yet.
6. Apply E1, then publish E2.
7. Assert readers never see the effect before its cause.

### 11.2. Concurrent operations

Two causally independent writes may be observed in different orders. Causal consistency does not impose a global total order.

### 11.3. A single per-key `sourceVersion` is insufficient

Multi-key causal dependencies may need session tokens, dependency vectors, or commit frontiers. `updatedAt` does not reliably encode happens-before.

## 12. Bounded staleness and freshness

This can be defined as:
- `maxVersionLag = k` versions for the same key, or
- `maxVisibilityDelay = Δ` seconds from a defined commit point, or
- another engine-provided bounded-staleness model.

Never infer `Δ = 5 seconds` automatically from eventual consistency.

### 12.1. Version lag differs from time lag

Source v100 vs. view v99 might reflect 20 minutes of lag on a rarely updated key. Source v200 vs. view v150 might be only 200 ms of lag during a heavy burst. Pick the metric matching the domain.

### 12.2. Bounded polling

A test procedure:
1. Record confirmed `sourceVersion = 2`.
2. Record start timestamp.
3. Poll the target read projection at a bounded interval.
4. If `observedVersion >= 2` before the deadline, record time-to-visibility.
5. If the deadline expires, `FAIL` freshness SLO and log `latest observedVersion`.
6. Never fall back to the source during a test **measuring projection freshness**, as fallback hides real lag.

### 12.3. Measuring p99 requires many samples

One run converging in 100 ms does not prove `p99 <= 5 seconds`. Run many writes across tenants, partitions, and regions, avoid survivor bias from completed-only samples, and track timeouts.

## 13. Bounded wait in Java

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.function.LongSupplier;

public final class WaitForVersion {
    private WaitForVersion() {}

    public static boolean until(
            LongSupplier readVersion,
            long minVersion,
            Duration deadlineBudget,
            Duration pollInterval
    ) throws InterruptedException {
        long budget = deadlineBudget.toNanos();
        long step = pollInterval.toNanos();

        if (budget <= 0 || step <= 0) {
            throw new IllegalArgumentException("invalid duration");
        }

        long start = System.nanoTime();

        while (true) {
            if (readVersion.getAsLong() >= minVersion) {
                return true;
            }

            long elapsed = System.nanoTime() - start;
            long remaining = budget - elapsed;
            if (remaining <= 0) {
                return false;
            }

            TimeUnit.NANOSECONDS.sleep(
                    Math.min(step, remaining));
        }
    }
}
~~~

This snippet assumes `readVersion` returns a valid `long` without throwing. Production code must handle timeouts, cancellation, errors, unreachable sources, and resource bounds. Never poll thousands of times per millisecond and overload the very projection under measurement.

## 14. MongoDB: reproducing source and view across two collections

This application-level example uses MongoDB for **source and derived collections**, rather than testing native MongoDB secondary replication lag.

Run only inside an isolated test database. Illustrative `mongosh` commands:

### 14.1. Seed v1

~~~javascript
use stale_read_lab_586

db.sourceBookings.insertOne({
  _id: "T-7#B-91",
  tenantId: "T-7",
  bookingId: "B-91",
  status: "PENDING",
  sourceVersion: 1,
  deleted: false
})

db.bookingReadView.insertOne({
  _id: "T-7#B-91",
  tenantId: "T-7",
  bookingId: "B-91",
  status: "PENDING",
  sourceVersion: 1,
  deleted: false
})
~~~

### 14.2. Confirm source v2

~~~javascript
const result = db.sourceBookings.updateOne(
  {
    _id: "T-7#B-91",
    tenantId: "T-7",
    sourceVersion: 1,
    deleted: false
  },
  {
    $set: { status: "CONFIRMED" },
    $inc: { sourceVersion: 1 }
  }
)
printjson(result)
printjson(
  db.sourceBookings.findOne({ _id: "T-7#B-91" })
)
~~~

When `matchedCount=1` and the operation confirms per write settings, the source is at v2.

### 14.3. Read projection before applying

~~~javascript
printjson(
  db.bookingReadView.findOne({ _id: "T-7#B-91" })
)
~~~

The projection stays at v1. That lag is **because the experiment intentionally held back the view update**, not a bug in MongoDB's read concern.

### 14.4. Sync v2

~~~javascript
const applied = db.bookingReadView.updateOne(
  {
    _id: "T-7#B-91",
    tenantId: "T-7",
    sourceVersion: 1
  },
  {
    $set: {
      status: "CONFIRMED",
      sourceVersion: 2,
      deleted: false
    }
  }
)
printjson(applied)
printjson(
  db.bookingReadView.findOne({ _id: "T-7#B-91" })
)
~~~

The view now reaches v2. Real consumers need version-aware upserts, idempotent event handling, and tombstones; this is an illustrative update.

### 14.5. Stale events must not overwrite

~~~javascript
const ignored = db.bookingReadView.updateOne(
  {
    _id: "T-7#B-91",
    tenantId: "T-7",
    sourceVersion: { $lt: 1 }
  },
  {
    $set: {
      status: "PENDING",
      sourceVersion: 1
    }
  }
)
printjson(ignored)
~~~

Expected `matchedCount=0` because the view is already at v2. In real apps, never enable `upsert: true` with a `< version` filter thinking it solves missing records—that risks duplicate-key races. Use proper insert-if-absent, CAS, and reconciliation protocols.

## 15. MongoDB: primary vs. secondary

To test native consistency:
1. Spin up a test replica set with sufficient nodes.
2. Configure supported `writeConcern`, `readConcern`, and `readPreference`.
3. Confirm write v2 and ACK.
4. Read primary/secondary along the chosen path.
5. Record node, role, `sourceVersion`, and latency.
6. To force lag, use approved fault injection in an isolated lab.
7. Heal and measure catch-up.
8. Evaluate against your server version's documented guarantees.

### 15.1. `readConcern: majority` is not automatically linearizable

Read concerns and read preferences differ. Distinguish `linearizable` reads (under supported conditions) from `majority` reads and `secondary` reads—never group them all under one generic “strong” label.

### 15.2. Causal sessions must actually be wired through

If relying on MongoDB causal sessions for RYW/causal guarantees:
- Share one real `ClientSession` across related operations.
- Set matching read and write concerns.
- Pass the session into both writes and reads.
- Never drop session context across driver or API boundaries.

### 15.3. Never seeing a stale read once does not prove replicas are always fresh

Secondaries may catch up before your read arrives. Control derived projections for deterministic stale-read demos; use proper topologies, fault injection, and history checks to test native guarantees.

## 16. DynamoDB: base tables, GSIs, and global tables

In DynamoDB, distinguish:
- Base-table `GetItem` can request strongly consistent reads where supported.
- Eventually consistent base-table reads can return older versions.
- GSIs update asynchronously and do not support base-table-style strongly consistent reads.
- Multi-region Global Tables have distinct cross-region replication and conflict semantics.

### 16.1. Scenario

1. Seed item with `sourceVersion=1`.
2. Update item to v2 conditioned on `expectedVersion=1`.
3. Run `GetItem` on the base table with `ConsistentRead` where supported.
4. Query the GSI and record the observed `sourceVersion`.
5. Poll within a budget until v2 appears and measure time-to-visibility.
6. Repeat to capture the latency distribution.

### 16.2. The GSI may already have caught up

A GSI returning v2 once does not prove it is strongly consistent. Returning v1 can satisfy eventual consistency while still breaking a tight application freshness SLO.

### 16.3. Never read a GSI to conclude a write rolled back

A GSI miss never proves the source item failed to commit. After a write timeout, read the base table or operation ledger with matching consistency to reconcile.

## 17. Cassandra: `ONE` and `LOCAL_QUORUM`

A Cassandra lab with `RF=3` in one datacenter:
- Seed key `K` at v1.
- Identify the replicas owning `K`'s partition.
- Delay one replica in the isolated lab.
- Write v2 at the chosen consistency level.
- Read at `ONE` and `LOCAL_QUORUM` and record outcomes.
- Heal and observe repair/catch-up.
- Evaluate against topology, replica ownership, and actual consistency levels.

### 17.1. Quorums do not mechanically guarantee latest reads everywhere

Membership views, coordinator behavior, consistency levels, repairs, concurrent writes, and timestamp conflicts all matter. Never treat `R + W > N` as universal proof of linearizability.

### 17.2. Storage timestamps differ from `sourceVersion`

Cassandra's timestamp conflict resolution can overwrite a `version` column if a stale write carries a higher timestamp. When CAS is required, use conditional writes / LWT or an appropriate protocol rather than merely storing a version integer.

### 17.3. Multi-DC

`LOCAL_QUORUM` differs from `QUORUM`. Tests must know datacenter and replica placement—never kill a random node and assume it held the key.

## 18. Redis: replicas and stale cache fills

Tests can cover:
- Primary vs. replica `GET`.
- Cache key holding v1 after source reached v2.
- Delayed cache invalidation.
- Stale-fill races.
- Failover and Redis persistence.
- TTLs and negative caching.

### 18.1. Stale-fill race

~~~text
t0 Reader R1 misses cache, reads source v1
t1 R1 pauses before SET cache
t2 Writer updates source to v2
t3 Cache invalidated
t4 R1 executes SET cache v1
t5 Reader R2 hits cache and reads v1
~~~

This is an application-level cache race, not replica lag. Tests should verify versioned cache fills, generation counters, or equivalent guards.

### 18.2. Read-your-writes with caches

If session `minVersion=2` and the cache holds `entryVersion=1`, the API must not return v1 under an RYW contract—it must fall back, wait, or reject.

### 18.3. Redis replication is not global consensus

Replica `ACK`/`WAIT` and failover have bounds; never assume every acknowledged write survives every failure. Check durability contracts for your exact Redis version and topology.

## 19. Search indexes: CDC lag and refresh lag

A stale search result can come from:
- CDC event not yet emitted.
- Broker lag.
- Offline consumer.
- Slow index writes.
- Search index refresh not yet making the doc visible.
- Alias still pointing to an older index.
- Query cache.

Measure each stage:
1. Source commit.
2. Event emitted.
3. Consumer received.
4. Index write acknowledged.
5. Search first observes version 2.

### 19.1. Separate consistency from freshness

An eventual search index lagging by 30 seconds stays valid under eventual consistency yet **FAILs a 5-second service-level freshness SLO**.

### 19.2. Version guards for consumers

Event v3 can arrive before v2. Applying stale v2 after v3 regresses data. Delete event v4 must block upsert v3 from resurrecting the deleted record.

### 19.3. Search misses do not prove a booking is absent

If a UI creates a booking and search does not show it yet, never retry creation with a new `operationId` without reconciling the authoritative store.

## 20. Out-of-order events and deletes/tombstones

Events:
- E1: `UPSERT B-91 v1 PENDING`.
- E2: `UPSERT B-91 v2 CONFIRMED`.
- E3: `DELETE B-91 v3`.

Test permutations:
- `1, 2, 3`.
- `2, 1, 3`.
- `3, 2, 1`.
- `2, 2, 3`.
- `1, 3, 2`.

**Oracle:** once deleted v3 applies, E2 and E1 never resurrect B-91. A legitimate new `UPSERT` v4 per business policy is a distinct case.

### 20.1. Tombstones need retention

Physical deletion without a watermark lets an old backfill reinsert v1. Keep a tombstone/erasure ledger long enough to cover replay windows and privacy rules.

### 20.2. Duplicate event idempotency

If E2 arrives twice, final state stays v2 with zero duplicate business side effects. If two events carry the same `sourceVersion` yet different payloads, quarantine and reconcile rather than picking one arbitrarily.

### 20.3. Checkpointing

Consumers must not checkpoint or ACK before durable target application per contract. Crashing between target write and ACK causes redelivery, so adapters must be idempotent.

## 21. Timeouts and `UNKNOWN` commits

A confirm request:
1. Server writes v2.
2. ACK drops.
3. Client times out.
4. Client reads GSI view and sees v1.
5. Client mistakenly assumes the write did not commit.
6. Client retries with a new `operationId`, causing a duplicate business effect.

Prevention:
- Keep a stable `operationId` / idempotency key.
- Reconcile against the authoritative source or operation ledger.
- Distinguish `CONFIRMED`, `REJECTED`, and `UNKNOWN`.
- Never treat an eventual index miss as proof of rollback.
- Never call a read “stale relative to a confirmed write” without proof of commit.

### 21.1. Conditions for strong reads

An overlapping read concurrent with an in-flight write can legitimately return v1 even under linearizability, because the read can linearize before the write. Wait for the write response before invoking the read when testing real-time precedence.

## 22. Snapshot reads do not mean latest reads

Under snapshot isolation, a transaction that began before W2 can keep seeing v1 in its snapshot even after W2 commits. When that matches the transaction contract, reading v1 is not a bug.

### 22.1. Dirty reads vs. stale reads

- Dirty read: observing uncommitted data that may later roll back.
- Stale read: observing an older state relative to a committed point.
- Snapshot read: observing consistent state as of an earlier snapshot point.

### 22.2. Multi-shard snapshots

Never combine a read from shard A at `t1` and shard B at `t2` and call it a globally consistent snapshot without a consistent-cut mechanism.

## 23. Paginating across replicas

Timeline API:
- Page 1 hits replica R1 which already has the latest update.
- Page 2 hits lagging replica R2.
- Bookings can be duplicated or skipped unless queries/cursors control snapshots.

Fixture:
- B-003 @10:00.
- B-001 @09:00.
- B-002 @09:00.
- `pageSize=2`.
- Sort `createdAt DESC, bookingId ASC`.

Expected on a quiescent source:
- Page 1: B-003, B-001.
- Page 2: B-002.

### 23.1. Cursors do not automatically guarantee snapshots

Keyset cursors preserve ordering over sort keys. Concurrent inserts and deletes can still shift pages. If traversal must be snapshot-consistent, use snapshot/causal/session frontiers or document live-pagination semantics.

## 24. Safe fault injection

Faults to test in an isolated lab:
- Consumer pause/restart.
- Delay source → broker.
- Delay broker → projection.
- Block app → replica.
- Primary/follower failover.
- Cross-region network partition.
- Cache outage.
- Index refresh delay.
- Lost ACK after write commit.

For each fault, record:
- Target link/traffic direction.
- Duration.
- Test namespace.
- Data seed.
- Target metrics.
- Expected oracle.
- Stop/cleanup steps.
- Responsible owner.

**Never inject network-disrupting commands on shared hosts or production outside approved procedures.** An in-process lab with event gates suffices to verify logic before cluster chaos testing.

## 25. Metrics to collect

| Metric | Meaning |
| --- | --- |
| `confirmedSourceVersion` | Committed/ACKed milestone |
| `observedVersion` | Version returned by read |
| `requiredMinVersion` | Session minimum threshold |
| `staleReadFraction` | Stale reads / eligible reads |
| `versionLag` | `SourceVersion - ObservedVersion` per key |
| `timeToVisibility` | Commit → projection visible |
| `oldestUnprocessedEventAge` | Backlog event age |
| `CDC offset lag` | Consumer checkpoint lag |
| `RYW violations` | Reads below `minVersion` |
| `monotonic read violations` | Regressing reads within a session |
| `tombstone resurrection` | Deleted records reappearing against policy |
| `unknown write count` | Unreconciled writes |
| `retry amplification` | Physical attempts / logical operations |
| `crossTenantLeak` | Access-control safety |
| `recoveryToSlo` | Time after heal until SLO is restored |

### 25.1. Never hide hot tenants behind averages

Break down by tenant tier, partition, region, and read path. One large tenant can suffer minutes of lag while the system-wide mean looks tiny.

### 25.2. Keep denominators explicit

A read lacking a known authoritative frontier cannot be reliably classified as stale—never count it as fresh merely because no mismatch was detected.

### 25.3. Bounded polling instead of fixed sleeps

Poll until `version >= required` or the deadline expires. Record elapsed time and `latest observedVersion` on failure. Never poll so aggressively that you overload the index under test.

## 26. Comprehensive test matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | `Source=view=v1` | Baseline |
| T02 | Source confirmed v2, view gated at v1 | Stale observation |
| T03 | Same-session write v2, view reads v1 | RYW fallback/wait |
| T04 | Session reads v2 then v1 | Monotonic violation if promised |
| T05 | Linearizable read starts after ACK v2 | Never v1 |
| T06 | View receives event v2 | Converges to v2 |
| T07 | Replay E1 after E2 | Version never regresses |
| T08 | Delete v3, replay E2 | Zero resurrection |
| T09 | Duplicate event E2 | One logical effect |
| T10 | Lost ACK after commit | `UNKNOWN`, then reconciled |
| T11 | Notification depends on booking | Causal ordering |
| T12 | View lag `> Δ` | Bounded freshness failure |
| T13 | Cache invalidation then stale fill | Version guard holds |
| T14 | GSI lag | Eventual behavior / SLO |
| T15 | Native secondary lag | Matches read concern |
| T16 | Cassandra `ONE`/`LOCAL_QUORUM` | Matches topology / consistency |
| T17 | Redis replica lag | Matches replication contract |
| T18 | Search index lag | CDC / refresh breakdown |
| T19 | Cross-tenant identical `bookingId` | Zero leakage |
| T20 | Pagination across differing replicas | Matches snapshot/live contract |
| T21 | Region A write, B read | Matches regional guarantees |
| T22 | View recovers from old snapshot | Deletes preserved |
| T23 | Read timeout | Availability error, not stale value |
| T24 | Overlapping read/write | History analyzed accurately |

## 27. Sample report

~~~text
SCENARIO=STALE-READ-586-01
ENVIRONMENT=Java 21 deterministic model
KEY=T-7/B-91
SOURCE_WRITE=CONFIRMED v2
SOURCE_READ=CONFIRMED v2
VIEW_BEFORE_DELIVERY=PENDING v1
SESSION_MIN_VERSION=2
SESSION_READ=CONFIRMED v2 via fallback
VIEW_AFTER_DELIVERY=CONFIRMED v2
OLD_EVENT_REPLAY=v1 ignored
DELETE=v3 preserved after v2 replay
RESULT:
  STALE_REPRODUCTION=PASS
  RYW_APPLICATION_LOGIC=PASS_IN_MODEL
  CONVERGENCE_AFTER_EVENT=PASS_IN_MODEL
  NATIVE_REPLICA_GUARANTEES=NOT_TESTED
  BOUNDED_FRESHNESS_P99=NOT_MEASURED
~~~

### 27.1. Scope limits of the report

An in-memory simulation does not prove linearizability of a real cluster. One converged view does not prove p99 freshness. One read returning v2 does not prove every replica has converged.

## 28. Runbook

### Step 1 — Lock down the contract

State the read path, entity/key, consistency model, SLO, and invariants.

### Step 2 — Seed v1

Both source and view hold `B-91 PENDING v1`. Verify tenant scope.

### Step 3 — Control delivery

Pause event-to-view delivery in the lab; confirm the consumer has not applied new events.

### Step 4 — Commit v2

Use conditional `expectedVersion=1`. If the write times out, reconcile first.

### Step 5 — Read source

Verify the authority holds v2 using matching read settings.

### Step 6 — Read view

Record v1, read path, session, timestamps, and trace ID.

### Step 7 — Compare against guarantees

Eventual may allow v1; RYW/linearizable under their preconditions do not; monotonic forbids intra-session regression; bounded staleness measures Δ.

### Step 8 — Verify session fallback

Pass `minVersion=2` and assert `returnedVersion >= 2` or explicit failure per contract.

### Step 9 — Release the event

Apply v2, poll within deadline, and measure convergence.

### Step 10 — Replay, out-of-order, and deletes

Test v1 after v2, v2 after `DELETE` v3, duplicate events, and missing events.

### Step 11 — Native integration

Swap the fake for MongoDB/Cassandra/DynamoDB/Redis test clusters recording read levels, topologies, and versions. Never extrapolate from the fake.

### Step 12 — Report

Output `PASS`/`FAIL`/`INCONCLUSIVE` by guarantee, metric, and evidence, including every unproven scope boundary.

## 29. Exercises

### A. Stale observation

Construct source v2 and view v1. When is it stale? When is staleness acceptable?

### B. RYW

A session just wrote v2 while the view stays at v1. Design a `minVersion` token and fallback. What should happen if the source is unavailable?

### C. Monotonic reads

A session observes v2 on replica R1, then v1 on R2. What is violated? How do you maintain a watermark?

### D. Linearizability

Write a schedule where W2 completes before R3 starts and R3 returns v1. When is that enough to conclude a violation? What if R3 overlaps W2?

### E. Sequential consistency

Why can a valid serial order respecting per-process program order differ from cross-process wall-clock order?

### F. Causal consistency

Confirmed booking v2 triggers a notification. The notification arrives before the booking event. How must the dependency be preserved?

### G. Bounded staleness

Set a 5-second freshness SLO, run 1,000 synthetic writes, and report p99 and missing fraction.

### H. MongoDB

Create `sourceBookings` and `bookingReadView`, seed v1, advance source to v2, observe view at v1, then apply v2. Why is this not a test of native secondary replication?

### I. DynamoDB

Contrast base-table strong reads vs. eventual GSIs; how do you measure convergence, and why is a GSI not guaranteed to look stale on the first query?

### J. Cassandra

Given `RF=3`, `ONE`/`LOCAL_QUORUM`, token replica ownership, write timestamps, and LWT, what data is needed to build the oracle?

### K. Redis

Construct a stale cache-fill race. Why is invalidation alone insufficient? Design a version guard.

### L. Search

Distinguish CDC lag, consumer backlog, and refresh lag. Why is a search miss not evidence that booking creation failed?

### M. Deletes

Apply `DELETE` v3 followed by stale `UPSERT` v2. How do you prevent resurrection, including restores from older snapshots?

### N. `UNKNOWN` commits

A write loses its ACK. Before classifying reads as stale, what evidence must be gathered?

### O. Incident report

Write a report containing source commit proof, `observedVersion`, read path, guarantee, verdict, and unproven scope.

### Solution guide

- Build a timeline with confirmed source v2 while the projection stays at v1.
- Separate **stale observations** from **guarantee violations**.
- RYW and monotonic reads need session `minVersion` or an engine mechanism that genuinely enforces them.
- Linearizability tests must complete writes before invoking reads.
- Causal tests must preserve cause-before-effect order.
- Eventual and bounded staleness must measure time-to-visibility.
- Use version and tombstone guards on replay.
- Never rely on indexes or caches to infer a source write rolled back.
- Execute native replica tests in isolated environments with documented configurations.
- Scope conclusions strictly to evidence without overclaiming.

## 30. Common misconceptions

1. **Reading v1 when source is v2 is always a bug.** It can be valid under eventual consistency.
2. **A stale read proves the write was lost.** It can simply be propagation lag.
3. **Observing zero staleness once proves strong consistency.** False.
4. **Primaries, replicas, and GSIs share identical consistency.** False.
5. **`readConcern: majority` is automatically linearizable.** They are distinct guarantees.
6. **GSIs support strong reads like base tables.** False.
7. **Redis replicas are always up to date.** Not by default.
8. **`R + W > N` universally guarantees linearizability.** False.
9. **`updatedAt` can replace commit order.** False.
10. **Versions across two different keys compare directly.** False.
11. **A write timeout means rollback.** It may be `UNKNOWN`.
12. **A search miss means retry creation.** Risks duplicate effects.
13. **An overlapping read seeing v1 always breaks linearizability.** False.
14. **Monotonic reads and RYW are the same.** They differ.
15. **Causal consistency equals linearizability.** False.
16. **Sequential consistency enforces cross-client real-time order.** False.
17. **An old snapshot is a dirty read.** False.
18. **Eventual consistency always converges within 5 seconds.** Not by default.
19. **`Thread.sleep` creates deterministic replica lag.** False.
20. **Sending a `minVersion` header makes an API RYW.** The server must enforce it.
21. **Falling back to source proves the projection converged.** False.
22. **Event arrival order equals commit order.** Not always.
23. **Physical `DELETE` needs no tombstones.** Risks data resurrection.
24. **HTTP 200 guarantees fresh/correct data.** False.
25. **A timeout is a stale read.** No value was returned.
26. **An in-memory unit test proves native quorum behavior.** False.
27. **One fast convergence proves p99.** False.
28. **Incident reports do not need the read path.** Without it, comparison is impossible.
29. **Fallback reads can skip tenant checks.** Security risk.
30. **Cursors automatically guarantee snapshots.** False.
31. **Read-your-writes replaces conditional writes.** False.
32. **`System.nanoTime()` shares an epoch across hosts.** False.
33. **One per-key version handles all multi-key causal dependencies.** False.
34. **An index refresh means all clients immediately see identical state.** False.
35. **A test throwing no exceptions is a `PASS`.** You need an oracle.

## 31. Completion checklist

1. **Are the authoritative source and read path clearly defined?**
2. **Are key and tenant explicitly specified?**
3. **Is there a reliable `sourceVersion`/commit token?**
4. **Were source and view both seeded at v1?**
5. **Is there a deterministic way to gate/delay event delivery?**
6. **Was write v2 confirmed?**
7. **Were any `UNKNOWN` outcomes reconciled?**
8. **Did reading the source show v2?**
9. **Did reading the view show v1 before delivery?**
10. **Were the read path and consistency settings recorded?**
11. **Are eventual vs. RYW clearly separated?**
12. **Is session `minVersion` enforced?**
13. **Was monotonic v2 → v1 regression tested?**
14. **Was non-overlapping real-time ordering tested?**
15. **Were causal dependencies tested where applicable?**
16. **Does bounded staleness define concrete `k`/`Δ` bounds?**
17. **Does polling enforce a deadline?**
18. **Does the view converge to v2 after event delivery?**
19. **Do older events fail to roll back versions?**
20. **Do tombstones prevent resurrection?**
21. **Was stale cache fill tested?**
22. **Were cross-tenant assertions run?**
23. **Are application projections distinguished from native replicas?**
24. **Are engine, driver, and topology versions documented?**
25. **Are freshness, CDC, and index metrics collected?**
26. **Are timeouts never mislabeled as stale reads?**
27. **Is the test isolated and cleaned up using synthetic data?**
28. **Is the report scored as `PASS`/`FAIL`/`INCONCLUSIVE`?**
29. **Are unproven test boundaries documented?**
30. **Is there a plan to expand to real integration/fault tests?**

**Conclusion:** A trustworthy stale-read test requires **a confirmed v2 source, a controlled v1 read view, explicitly recorded sessions and read paths, and an oracle aligned with the promised consistency guarantee**. Eventual consistency permits convergence lag; RYW protects a session's own writes; monotonic reads prevent backward jumps; causal consistency preserves cause-before-effect; bounded staleness requires measurable bounds; and linearizability enforces real-time precedence. The Java 21 lab verifies stale→fallback→convergence logic and stale-replay/tombstone guards, though it cannot replace real NoSQL cluster testing. Every conclusion must record **commit points, `sourceVersion`, consistency settings, read paths, sessions, time-to-visibility, and evidence bounds** so acceptable lag is never confused with a real consistency bug.
