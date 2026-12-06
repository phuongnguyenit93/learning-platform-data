# Routing Reads by Business Requirements Rather Than Latency Alone

## 1. The Nearest Read Node May Not Answer the Right Question

A Java application using distributed databases often has several places capable of serving read queries: primary, secondary, local replica, replica in another datacenter, Redis cache, or an asynchronously updated projection. Picking the node with the lowest network latency speeds up responses in some situations, yet does not guarantee the returned value satisfies **business requirements for freshness and consistency**.

Consider a logistics system:

1. A courier scans a parcel and receives “delivery status updated successfully”.
2. Immediately afterward, the courier opens the confirmation screen to print a receipt.
3. The application reads from the replica closest to the user, which has not received the new record yet.
4. The screen displays “in transit”, even though the write was already acknowledged by the application.

A replica can be ultra-fast and still return **overly stale state**. For a recommendations list, that may be fine; for completing delivery or releasing funds, it can cause wrong decisions.

In the **Distributed Consistency** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, we study how Java applications access MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). This lesson focuses on: **where to route a read, under what policy, and how to verify the result** in distributed systems with replication, failovers, and diverse access patterns.

The goal is not to make every read “strongest” or every read “fastest”, but to **apply policies aligned with business actions** and measure trade-offs among freshness, availability, latency, and cost.

## 2. Distinguishing Business Requirements from Consistency Terminology

Before deciding between primary or replica, the engineering team must articulate the experience users or business processes must receive.

| Requirement | Testable Interpretation | Example |
| --- | --- | --- |
| **Read-your-writes (RYW)** | After a user receives write acknowledgment, their subsequent reads must not see a pre-write version within the defined guarantee scope | Editing a shipping address and reloading |
| **Monotonic reads** | Within the same user flow, never observe a version older than one already observed | Status page does not jump from `delivered` back to `in_transit` |
| **Causal consistency** | Causally linked operations are observed in matching order; usually requires session context/bookmarks or equivalent | Reading data right after a dependent write |
| **Bounded staleness** | Data is permitted to lag within a concrete budget, e.g., at most 30 seconds, when measurable/provable by the system | Operational statistics dashboard |
| **Eventual consistency** | When no new updates occur and the system operates normally under stated assumptions, replicas eventually converge; no fixed time bound promised | Low-criticality recommendation data |
| **Linearizability** | Operations appear atomic at a single point between call and reply, preserving real-time order among completed operations | Single-winner decision on a resource when genuinely required |
| **Snapshot/transactional read** | Read data belongs to a snapshot under a committed consistency rule | Reports or reads across multiple related entities |

These properties **are not synonymous**. For instance, reading from primary does not turn a multi-store sequence into a transaction; quorum reads do not automatically make conditional writes linearizable; a cache with a 30-second TTL does not guarantee data is **at most 30 seconds stale** if invalidation and refresh are flawed.

In real designs, write a concise **freshness contract** per operation, for example:

> “After the parcel status update returns success, the same user session must read a status version at least as new as the acknowledged version. If this cannot be satisfied within 2 seconds, return a temporary error; never display stale data as if it were the final state.”

The 2-second threshold here is an educational example, not a fixed property of any database.

### 2.1. “Strong Read” Is Usually Too Vague

Clarify the **scope**:

- One value/key? One document? One partition? Multiple records?
- Same read session, same user, or all clients across the whole system?
- Within one datacenter or across multiple geographic regions?
- Behavior when nodes lose connectivity: return an error, wait, or return a stale replica?
- What counts as an “acknowledged” write: server received command, multiple replicas ACKed, or transaction committed at the required level?

Without defining scope, “use strong consistency for orders” cannot be translated into reliable driver settings and tests.

## 3. Classifying Read Flows by Business Need

Consider a multi-region e-commerce system:

| Code | Read Path | Desired Freshness | If Eligible Source Is Unavailable | Routing by Intent |
| --- | --- | --- | --- | --- |
| R1 | Check order right after payment | Must see written and acknowledged status | Return “verifying” / temporary error; never claim unpaid | Authoritative source with version observation mechanism |
| R2 | Confirm inventory reservation | Strong enough never to oversell inventory | Reject or defer; never rely on stale cache | Atomic/conditional operation at inventory source |
| R3 | Order detail page for the editor | Read-your-writes within session | Bounded wait, then clear error | Prefer RYW-capable path carrying written version |
| R4 | Public tracking page | May lag a few seconds per agreed SLO | May display “updated at …” if data is fresh enough | Replica/cache with staleness checks |
| R5 | Hourly statistics dashboard | Tolerates lag per aggregation cycle | Display watermark or last-updated timestamp | Nearby projection/warehouse |
| R6 | Risk relationship analysis | Results must align with data version used for decision | Reject decision if projection has not caught up | Lag-verified graph projection or suitable source read |

This table depicts **hypothetical policies**. Each product must validate actual thresholds against business needs and SLOs.

Crucial point: a single `GET /orders/{id}` API may be called from multiple screens. A read path suited for a lag-tolerant history page may **not** suit payment transfer confirmation, even though both fetch an `Order` by the same ID.

### 3.1. Never Substitute “Re-Reading” for Proper Write Rules

For the invariant “never sell beyond inventory”, if two clients both read stock = 1 and both subtract 1, picking a faster replica **is insufficient** to preserve the invariant. You need an **atomic/conditional** check-and-update inventory operation at the authoritative source per store capabilities and transaction model.

Read routing fulfills data-observation contracts; it **does not replace** conditional writes, locks, transactions, or idempotency required by business workflows.

## 4. Mapping Data Flow Before Choosing Read Preference

A multi-store system might look like this:

```mermaid
flowchart TB
    A[Java application] --> P[Business read policy]
    P -->|Critical decision| S[(Authoritative write store)]
    S --> E[Outbox / change feed]
    E --> C[(Redis cache)]
    E --> H[(Read replica / materialized view)]
    E --> G[(Neo4j graph projection)]
    P -->|Bounded stale allowed| C
    P -->|History query| H
    P -->|Relationship traversal| G
    P --> V[Verify version / freshness / scope]
    S --> V
    C --> V
    H --> V
    G --> V
    V --> R[Result or controlled failure]
```

An authoritative store does not have to be MongoDB. It can be another store depending on invariant protection and transaction needs. Nor does the diagram require deploying all four stores simultaneously; **each added copy introduces sync, error-handling, and recovery costs**.

Decisions to document explicitly:

1. **Authoritative source:** when copies diverge, which source does the system trust for decisions?
2. **Write acknowledgment boundary:** when is the application allowed to say “saved”?
3. **Replication path:** how do replicas sync, do projections update via events or batches, and can events be dropped, reordered, or duplicated?
4. **Freshness markers:** which version, sequence, offset, or watermark proves catch-up?
5. **Behavior without proof:** if freshness cannot be verified, may stale data be returned, or must it fail cleanly?

A `latency=10 ms` metric does not answer question 4.

## 5. Signals Used to Decide Read Routing

Below are factors a read router can evaluate. Not every driver supports all of them; the application may need coordination across domain layer, gateway, cache, or dedicated services.

| Signal | Meaning | Limitation |
| --- | --- | --- |
| Server role | Primary, secondary, leader, reader, writer | Role alone does not prove “latest” data in every scope |
| Geography / DC | Node close to user or inside permitted data region | Nearby does not mean fresh enough or properly authorized |
| Read preference | Preferred node group allowed to serve reads | Routing intent only; does not replace read concern |
| Read/write concern or consistency level | Sync/ACK level required by the operation | Must be paired with replication setup and operation scope |
| Version/sequence | Minimum marker the client saw or just wrote | Requires consistent ordering definition and verification |
| Replication lag/watermark | Delay of a replica or projection | Aggregate lag does not prove every individual key updated |
| Transaction/session state | Causal context or suitable snapshot | Has lifetime bounds, overhead, and cross-request propagation requirements |
| Deadline and error state | Is there time left to wait for an eligible source? | Unbounded waits hurt availability; bad fallbacks break correctness |
| Data residency / permissions | Which nodes/regions are allowed to hold/serve data | Legal/security constraints can override latency |

If an API detects a replica returned `version=42` when the client requires at least `version=43`, it **must not treat the 42 reply as fulfilling read-your-writes**. It can perform a bounded retry against an eligible source or return a clear error.

### 5.1. Do Not Blindly Measure Lag via Untrusted Clocks

A common pattern compares `now - updatedAt`. Yet JVM clocks, server clocks, and business write timestamps can diverge; `updatedAt` may reflect event creation time rather than when replication finished. A record untouched for 5 days is not stale simply because it has not been updated recently.

To verify **“has the replica seen at least change X?”**, a version/sequence or causal token is usually more meaningful than unsynchronized application timestamps. For *bounded staleness* requirements, define the source marker, measurement method, and clock tolerance; if unmeasurable, return **unverifiable** instead of claiming compliance.

## 6. MongoDB: Read Preference Is Not Read Concern

In a MongoDB replica set, the Java driver discovers and monitors primary/secondaries via topology monitoring. When reading, distinguish two configuration groups:

- **Read preference:** which **server type** the driver may pick to handle reads, e.g., `primary`, `secondary`, `secondaryPreferred`, or `nearest` (subject to server selection rules).
- **Read concern:** defines the **consistency/durability semantics of returned data** per supported mode, e.g., `local`, `majority`, `snapshot`, or `linearizable` under product-supported conditions.

Using `readPreference=nearest` for low latency **does not** guarantee fresher data. Using `readConcern=majority` also **does not** mean every secondary read sees a record just committed by another client. Consider session requirements, write levels, read sources, and failover paths.

### 6.1. Choosing Policies by Case

| Case | Example Configuration Direction | Things to Remember |
| --- | --- | --- |
| Need read-after-write in a user flow | Prefer primary and keep necessary context; consider causal sessions | Primary alone does not automatically protect multi-store sequences |
| Reporting queries tolerating old data | May use secondary if replica lag fits budget | `secondaryPreferred` can fall back per policy; understand behavior |
| Screen needs majority-acknowledged copy | Evaluate `readConcern=majority` with suitable read preference | Majority read is not automatically linearizable |
| Need linearizable guarantee for a supported read | Check prerequisites for `linearizable` on primary with matching write concern | Test cost, availability, and supported scope |
| Need multi-record snapshot | Consider sessions/transactions or snapshot reads per deployment | Control snapshot retention overhead and lifetimes |

These are hints **for evaluation**, not rigid defaults. For example, MongoDB `linearizable` reads have concrete prerequisites and cannot be arbitrarily mixed with every read preference and cluster mode.

### 6.2. Java Example Separating Read Location and Read Concern

```java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

// client is created/shared in application configuration.
final class MongoReadBindings {
    private final MongoCollection<Document> authoritativeReads;
    private final MongoCollection<Document> tolerantReads;

    MongoReadBindings(MongoClient client) {
        var source = client.getDatabase("shipping")
            .getCollection("shipments");

        // Primary read for majority-committed data.
        // Do not assume this guarantees linearizability for all operations.
        authoritativeReads = source
            .withReadPreference(ReadPreference.primary())
            .withReadConcern(ReadConcern.MAJORITY);

        // Only for flows tolerating replication lag.
        tolerantReads = source
            .withReadPreference(ReadPreference.secondaryPreferred())
            .withReadConcern(ReadConcern.MAJORITY);
    }

    MongoCollection<Document> forImportantRead() {
        return authoritativeReads;
    }

    MongoCollection<Document> forTolerantRead() {
        return tolerantReads;
    }
}
```

This example separates two access paths by **routing intent**. It does not perform version/lag checks itself. Applications may need to inspect returned versions against `minVersion` and handle stale replies per policy, especially with multiple writers, caches, or cross-region routing.

### 6.3. Causal Sessions and Read-Your-Writes

MongoDB supports **causal consistency** with sessions under proper conditions, typically pairing `majority` read concern and `majority` write concern for the relevant causal guarantees. Verify:

- Do writes and reads share the proper **session context**?
- Across distinct API requests, how does the application pass causal metadata or session context?
- Are reads mixed with caches/projections that do not participate in the same causal mechanism?
- During failovers, do retries preserve written results and required observation order?

Never label the entire system “has read-your-writes” simply because `retryWrites` is enabled or `primary` is selected. Write a **successful write → immediate read** test verifying values/versions under load and role transitions.

## 7. Redis: Master, Replicas, Cache, and Replication Limits

Redis read paths are typically very fast, yet freshness depends on deployment topology:

- **Standalone:** reading the same instance that handles writes avoids replica lag, while durability and concurrent updates still require care.
- **Sentinel replication:** master receives writes and replicas receive updates asynchronously in standard setups, so replicas can lag.
- **Redis Cluster:** clients route by hash slot; replica reads require explicit client/infrastructure modes. Replicas do not satisfy read-your-writes by default.
- **Redis as cache:** data can be stale due to TTLs, delayed invalidation, ill-timed cache fills, or pending update events even when Redis itself is completely healthy.

Example timeline:

```text
t0  Source of truth: order-101 = paid, version=8
t1  Application writes version=9 ("refunded") to source
t2  User sees "Refund accepted"
t3  Cache still serves version=8 ("paid"), very quickly
t4  Invalidation/update arrives, cache serves version=9
```

At `t3`, fast does not mean right for a refund confirmation screen. An eventual-consistency read path can display `version=8` with an update timestamp; a path requiring `version=9` must verify versions or read the authoritative source.

### 7.1. Strategies for Designing Read Routing with Cache

| Strategy | When Suitable | Risks to Control |
| --- | --- | --- |
| Cache-aside, read source on miss | Data less sensitive to freshness or has effective invalidation | Stale hits can persist longer than a change |
| Bypass cache for critical operations | Transactions requiring authoritative source reads | Higher load and latency on canonical source |
| Versioned/watermarked cache | Needs fast reads when copy is fresh enough | Must verify versions share the same definition/source |
| Bounded wait for cache catch-up | Projections usually catch up fast with progress signals | On lag/failure, return clear errors or fall back |
| Return data with “updated at” | Users accept disclosed lag | Timestamps alone do not prove latest version |

In Redis, `WAIT` can wait for replicas to acknowledge receiving preceding connection writes under supported conditions; **it does not turn Redis into a strongly consistent system or guarantee zero write loss across all failovers**. Separate replication acknowledgments, persistence, and multi-step correctness.

### 7.2. Critical Data Must Not Be Decided from Stale Cache

A check like “is enough stock left to reserve 2 items?” must never read stock from cache and send two unconditioned writes. If using Redis as the authoritative source for an invariant, design appropriate atomic/conditional operations and test failovers/durability. If Redis is purely a cache, execute the reservation at **the authoritative source**.

To prevent cache stampedes, combine concurrency limits, request coalescing, TTL jitter, and reload guards, without breaking freshness contracts for performance optimizations.

## 8. Cassandra: Consistency Level and Topology Govern the Read Path

Cassandra uses a peer-to-peer architecture where the client selects a **coordinator** node for a query; the coordinator coordinates reads across involved replicas. Coordinator selection rules may prefer the local datacenter or token-aware routing, yet **a nearby coordinator does not determine the consistency of returned data**.

For Java applications, two decision groups are typically separate:

1. **Load balancing / driver routing:** chooses a coordinator based on geography, datacenter, and token metadata.
2. **Statement consistency level:** specifies how many replicas must respond, such as `ONE`, `LOCAL_ONE`, `QUORUM`, or `LOCAL_QUORUM` (per deployment and operation).

### 8.1. Simple Quorum Example

Suppose one datacenter has replication factor `RF = 3` for the target partition with replicas operating normally. A design might choose:

```text
Write: LOCAL_QUORUM -> needs replies from 2 replicas in local DC
Read:  LOCAL_QUORUM -> needs replies from 2 replicas in local DC

R + W = 2 + 2 = 4 > RF (3)
```

`R + W > RF` expresses intersection under simplified reasoning within the same replica set, relevant assumptions, and read/write modes. **Do not infer from this formula that Cassandra automatically provides linearizable transactions for every operation**, especially under concurrent updates, multi-DC reads/writes, incomplete repairs, network partitions, or compare-and-set requirements. Invariants need dedicated verification; conditional operations may need Lightweight Transactions (LWT) within Cassandra's capabilities and limits.

### 8.2. Choosing Consistency Levels by Use Case

| Use Case | Evaluation Direction | Trade-off |
| --- | --- | --- |
| Lag-tolerant statistics timeline | Consider `LOCAL_ONE` | Better latency/availability in many cases, may return stale data |
| Read-after-write within one DC | Consider `LOCAL_QUORUM` for related operations and test | Availability drops if too few replicas reach threshold |
| Cross-DC writes/reads | Evaluate replication, CL, and region failover | `LOCAL_QUORUM` in DC A does not mean DC B caught up instantly |
| Conditional update checks | Evaluate LWT and operation contract | Higher cost than normal operations; do not infer from read CL alone |

Cassandra has dedicated requirements for `SERIAL` / `LOCAL_SERIAL` in LWT flows; they are not generic substitutes for all read/write levels. Rely on driver and product documentation for your deployed version.

### 8.3. Example Setting Consistency Level on a Java Statement

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

final class CassandraStatusQuery {
    private final CqlSession session;

    CassandraStatusQuery(CqlSession session) {
        this.session = session;
    }

    String readStatus(String shipmentId) {
        var statement = SimpleStatement.newInstance(
                "SELECT status_code FROM shipment_state WHERE shipment_id = ?",
                shipmentId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

        var row = session.execute(statement).one();
        return row == null ? null : row.getString("status_code");
    }
}
```

This snippet assumes `shipment_state` allows lookup by `shipment_id` as its partition key. It shows where to set the **read consistency level**; it omits `minVersion` checks, authorization, deadlines, and missing-record classification. Using `LOCAL_QUORUM` is meaningful only when keyspace replication/DC settings are verified.

In multi-use-case systems, do not force every read query onto one CL just because they share a `CqlSession`. Define policies per data path and measure per operation type.

## 9. Neo4j: Reader/Writer Routing and Bookmarks for Causal Relationships

A Neo4j cluster can route read transactions to readers and write transactions to writers per routing tables. The Java driver selects targets from routing URIs and transaction modes. However, a nearby reader may not yet have observed changes committed in another session.

When an application executes:

```text
Write: create relationship (Customer)-[:PLACED]->(Order)
Read:  query the customer's just-created orders
```

the read path must declare whether **read-after-write** is required. If so, evaluate **bookmarks / causal chaining** provided by the Neo4j driver and how context propagates across sessions/requests. Bookmarks establish causal ordering within deployment capabilities, yet they do not bring external Redis/Cassandra projections into that same mechanism.

### 9.1. Java Example: Purpose-Clear Read/Write Transactions

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

final class Neo4jOrderRelations {
    private final Driver driver;

    Neo4jOrderRelations(Driver driver) {
        this.driver = driver;
    }

    long countOrders(String customerId) {
        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            return session.executeRead(tx ->
                tx.run(
                    "MATCH (:Customer {id: $id})-[:PLACED]->(o:Order) "
                    + "RETURN count(o) AS total",
                    java.util.Map.of("id", customerId))
                .single()
                .get("total").asLong()
            );
        }
    }
}
```

`executeRead` is a managed read transaction per the corresponding driver API; with routing URIs, the driver may target a reader. For operation chains needing causal consistency, use a **session/bookmark manager** or compatible driver mechanism. Never open two independent sessions and assume the second automatically sees the first's write.

Managed transaction callbacks may re-run if the driver retries eligible failures. Never place external side effects (sending emails, calling payments) inside callbacks without idempotency design.

### 9.2. Graph Projections Are Not Automatic Final Decision Sources

If the graph is updated from order events via an asynchronous pipeline, Neo4j's own bookmarks do not prove it has consumed the latest **source event**. When making risk decisions from the graph, use projection watermarks/sequences, sync SLAs, and fallback or move decisions to the authoritative source.

Distinguish:

- **Consistency within Neo4j cluster** via transactions, routing, and bookmarks.
- **Consistency between Neo4j and other business stores** via update pipelines.

A database-level feature does not automatically solve cross-store integration guarantees.

## 10. Designing Read Policies in the Java Application Layer

Driver capabilities should be orchestrated by **explicit business intent**, not scattered `readFromReplica=true` flags in controllers.

A three-layer structure works cleanly:

- **Use case / application service** specifies the guarantee level it needs.
- **Repository port** expresses read behavior in business terms, e.g., `readForConfirmation` vs. `readForTracking`.
- **Adapter** selects MongoDB read preference/concern, Cassandra consistency level, Redis cache/source, or Neo4j routing/bookmarks; the adapter must fail if it cannot satisfy the promise.

```mermaid
flowchart TD
    REQ[Incoming Java API request] --> AUTH[Authenticate and authorize]
    AUTH --> NEED{What read guarantee is required?}
    NEED -->|Must observe committed change| A[Authoritative / causal read]
    NEED -->|Bounded stale allowed| B[Candidate replica / cache]
    NEED -->|Eventual read allowed| C[Replica / projection]
    A --> VERIFY[Validate status and minimum version]
    B --> PROOF{Freshness proof available?}
    PROOF -->|Yes, within budget| VERIFY
    PROOF -->|No| FALL[Fallback to adequate source or fail]
    FALL --> VERIFY
    C --> VERIFY
    VERIFY --> OK{Business contract satisfied?}
    OK -->|Yes| RES[Return data with appropriate freshness metadata]
    OK -->|No| ERR[Controlled unavailable / stale / unknown result]
```

Note: in practice, a system might lack a way to prove absolute cache freshness. In that case, never label it “guaranteed at most 5 seconds old” simply because a 5-second TTL was set. Either change the requirement to disclose *eventually consistent* data or add trustworthy signals/versions.

### 10.1. Separating Read Paths Requiring a Minimum Version

The Java 17 example below illustrates making business contracts explicit. Assume each status change on a parcel at **the same authoritative source** increments `version` monotonically; both read source and projection store that exact version.

```java
import java.time.Instant;
import java.util.Optional;

record ShipmentId(String value) {}
record ShipmentState(
    ShipmentId id,
    long version,
    String status,
    Instant updatedAt
) {}

record ReadFence(long minimumVersion) {
    ReadFence {
        if (minimumVersion < 0) {
            throw new IllegalArgumentException("negative version");
        }
    }
}

interface AuthoritativeShipmentReader {
    Optional<ShipmentState> find(ShipmentId id);
}

interface ShipmentReadProjection {
    Optional<ShipmentState> find(ShipmentId id);
}

final class StaleReadException extends RuntimeException {
    StaleReadException(String message) { super(message); }
}

final class ShipmentReadService {
    private final AuthoritativeShipmentReader authoritative;
    private final ShipmentReadProjection projection;

    ShipmentReadService(
        AuthoritativeShipmentReader authoritative,
        ShipmentReadProjection projection
    ) {
        this.authoritative = authoritative;
        this.projection = projection;
    }

    // Decision flow: read from source designed to meet contract,
    // then verify data is not older than acknowledged write.
    ShipmentState readForConfirmation(
        ShipmentId id, ReadFence fence
    ) {
        ShipmentState value = authoritative.find(id)
            .orElseThrow(() -> new IllegalStateException(
                "Missing authoritative shipment"));

        if (value.version() < fence.minimumVersion()) {
            throw new StaleReadException(
                "Authoritative read has not reached required version");
        }
        return value;
    }

    // Tracking flow: may display projection.
    // Do not claim bounded staleness from application timestamps.
    Optional<ShipmentState> readForTracking(ShipmentId id) {
        return projection.find(id);
    }
}
```

This pattern **is not a complete router yet**. It deliberately splits two capabilities: confirmation requires reaching a version, whereas tracking accepts projection data. Missing projection data may trigger policy-based fallback. Production code still needs access control, deadlines, timeouts, observability, exception mapping, and enforcing all authoritative source preconditions.

**Never take `version` from an independent counter in cache to compare against the primary source's version.** Markers must share the same definition and scope—for example, the state version of `shipmentId` itself generated on write success. Across multiple related entities, a per-record version may not suffice to prove a consistent multi-entity snapshot.

### 10.2. Propagating Read-Your-Writes Context Across Multiple Requests

Suppose `POST /shipments/{id}/status` returns:

```json
{
  "shipmentId": "S-101",
  "status": "delivered",
  "committedVersion": 43
}
```

Immediately afterward, the client sends:

```text
GET /shipments/S-101/status
X-Min-Observed-Version: 43
```

The server must verify identity, version scope, and validity of client-supplied context. The header above **is purely an illustrative API format**. A client could supply a fabricated version or one from another resource; never treat the header as proof a write occurred or grant unauthorized access.

The read flow can:

1. Read from a source capable of meeting the requirement.
2. Compare the observed version against the validated/object-bound `minimumVersion`.
3. If behind, wait or retry within an **overall deadline** against an eligible read path.
4. If still unmet, return a temporary unconfirmed status—**never** return version 42 as if 43 had been reached.

When database sessions/bookmarks apply, use the driver's causal mechanisms properly. A custom version header cannot replace all session and transaction guarantees.

### 10.3. Read Policy Is Not a Single “Strong/Weak” Enum

A `ReadPolicy.STRONG` looks convenient yet vague. Consider separating attributes:

```java
import java.time.Duration;

enum FreshnessMode {
    AUTHORITATIVE,
    MINIMUM_VERSION,
    EVENTUAL
}

enum FailureBehavior {
    FAIL_CLOSED,
    FALLBACK_TO_AUTHORITATIVE,
    DISPLAY_STALE_WITH_LABEL
}

record ReadRequirements(
    FreshnessMode freshness,
    FailureBehavior onUnavailable,
    Duration deadline
) {}
```

This is a sample structure to capture intent; callers should not pick arbitrary combinations freely. For example, `MINIMUM_VERSION + DISPLAY_STALE_WITH_LABEL` **must not** be allowed for operations needing accurate decisions where stale fallback is banned. Restrict combinations via domain use cases, policy validation, or explicitly named methods.

## 11. When the Preferred Source Is Unavailable: Prioritize Correctness Over Latency

During failovers or network partitions, a replica may still respond in 5 ms without recent updates. A critical read path may have to **return a temporary error** rather than serving stale replica data.

| Failure Scenario | Critical Read Path | Stale-Tolerant Read Path |
| --- | --- | --- |
| No valid primary/writer found | Bounded wait or error; never silently downgrade guarantee | May use replica if policy permits and display freshness |
| Local replica lagging | Do not use if version/causal requirement fails | May use if within allowed staleness budget |
| Fresh replica hits network error | Pick another eligible source or return error | May try another source with bounded retries |
| Redis cache missing or expired | Read authoritative source per contract | Fall back or display unavailable per policy |
| Neo4j projection missed recent events | Do not rely on graph for freshness-critical decisions | Allow history/analytics reads with explicit watermark |
| Timeout after preceding write | Do not conclude write failed; reconcile outcome | Never use stale replica to decide whether to re-write |

This is the trade-off between **consistency and availability during network failures**. During a partition, certain guarantees force operations to wait or fail rather than return potentially wrong data. Never interpret CAP as “pick a database and it is always strong or always available”; real behavior depends on **operation, configuration, and failure type**.

### 11.1. Read Fallbacks Must Be Intentional

Bad example:

```java
try {
    return readFromPrimary(orderId);
} catch (Exception ex) {
    return readFromAnyReplica(orderId); // silently downgrades guarantee
}
```

If the use case is confirming payment, that fallback can return wrong data disguised as success.

Instead:

```java
OrderState readForPaymentConfirmation(OrderId id, long minVersion) {
    OrderState value = readFromApprovedSource(id);

    if (value.version() < minVersion) {
        throw new StaleReadException(
            "Payment state not sufficiently fresh");
    }
    return value;
}
```

`readFromApprovedSource` here is a **placeholder for an adapter implementing proper policy**, not a built-in driver API. Handle timeouts, not-found, network faults, and unavailable sources as well. A point-in-time read also does not replace transactions when business logic writes subsequently based on the read value.

### 11.2. Designing Time Budgets for Read Routes

Suppose an API has a 1,200 ms overall deadline. A feasible breakdown:

```text
0..100 ms     Validate scope, version token, query preconditions.
100..800 ms   Try primary read route per policy.
800..1100 ms  Optional retry/fallback only to paths preserving the guarantee.
1100..1200 ms Return result/timeout, record metrics and traces.
```

Intervals are **illustrative**. In production, budget for queuing, pool acquisition, network, server selection, query execution, deserialization, and retries. Never give each layer an independent 2-second timeout that stretches total request time beyond the promised deadline.

Valid retries must ask: is the read idempotent, is the error retryable, does another source satisfy freshness, is enough deadline left, and will retries trigger a storm?

## 12. Multi-Region Reads: More Than Just Ping

In multi-region systems, one latency optimization routes users to the nearest node. Yet three distinct factors apply:

1. **Consistency rules:** must a write made in region A be immediately visible from region B?
2. **Data residency and security:** is region B permitted to store or process that data?
3. **Availability and cost:** cross-region reads add RTT, bandwidth cost, and network dependencies; waiting on cross-region quorums can increase latency or failures.

For example, a user writes status in region A and then roams to region B. Without propagating session/version context, a reader in region B may return a stale version. Reasonable options are reading from the authoritative source in region A, waiting with a deadline for B's copy to catch up, or reporting unsynchronized data; **do not default to always reading B simply for lower ping**.

For Cassandra, `LOCAL_QUORUM` in one DC does not prove the latest change replicated to another DC. For Redis replication/caches, account for sync lag as well. For MongoDB or Neo4j, verify routing configuration and session/causal context across regions.

## 13. Observing Read Quality by Use Case

`db_read_latency_ms` is necessary yet insufficient. A fast read path returning the wrong version can be a severe business incident.

Useful measurements to track:

| Metric | Question It Answers |
| --- | --- |
| `read_latency_p50/p95/p99` by use case | How long do users wait, including fallbacks/retries? |
| `read_route` by policy group | Did reads hit primary, replica, cache, or projection? |
| `stale_read_detected` | How often did returned data fall below `minVersion` or required watermark? |
| `freshness_unverifiable` | How often was evidence insufficient to prove freshness? |
| `read_fallback_count` | When did fallbacks occur, and did they uphold the contract? |
| `replica_lag` / `projection_lag` | Are copies keeping up with source events per defined measurement? |
| `consistency_timeout` | How many requests timed out waiting for sufficient guarantees? |
| `read_your_writes_violation` | Did users observe older versions after acknowledged writes? |
| `cache_hit_ratio` | Is caching effective—though insufficient to prove correctness |
| `driver_pool / server_selection_latency` | Was delay in node selection or query execution? |

Distinguish **acceptable staleness** from **contract-violating staleness**. If operational stats tolerate 60-second lag, a 20-second delay is valid; if payment confirmation demands RYW, being behind by one version is a defect.

Never attach `orderId`, `shipmentId`, accounts, or sensitive details to unbounded-cardinality metric labels. Diagnostic logs may carry controlled hashes/trace IDs under strict access, data minimization, and retention policies.

### 13.1. Measuring Staleness Accurately Is Harder Than Measuring Latency

Measure both **when the write was acknowledged at the source** and **when the projection observed that version**, not just HTTP request duration. Across multiple machines, guard against clock skew; source sequences/offsets or versions are more reliable for observation ordering.

A cluster-wide aggregate lag metric does not prove every key caught up. A consumer may process most events while stalling on one hot partition; small average lag can mask a customer seeing wrong data.

## 14. Testing Read Routing Under Real System Failures

Test suites should prove **policy correctness** before tuning latency. Create two use-case classes: one requiring RYW and one tolerating asynchronous updates.

### 14.1. Experiment Matrix

| ID | Scenario | Behavior to Observe |
| --- | --- | --- |
| T1 | Write `version=43` succeeds, immediate read in same session | Critical read path gets at least 43 or errors per contract |
| T2 | Client saw 43, then gets routed to replica at 42 | Never displays 42 as a monotonic-read success |
| T3 | Replica at `version=42`, read API requires 43 | Verifies freshness/fallback/timeout; never silently accepts stale |
| T4 | Primary/writer disconnects after write | Distinguishes no eligible node found from non-existent record |
| T5 | MongoDB primary steps down / changes role | Read preference, read concern, and session policy still honor use case |
| T6 | Redis cache holds stale entry across failover/delayed invalidation | Confirmation flow never treats cache hit as final state |
| T7 | Cassandra reads at `LOCAL_ONE` and `LOCAL_QUORUM` under load | Measures latency/availability and checks observed data against contract |
| T8 | Client moves from DC A to DC B | What do RYW/monotonic require when replicas are unsynced? |
| T9 | Neo4j reads newly written relationship in another session | Checks bookmark/causal context, not latency alone |
| T10 | Graph projection lags behind source events | Decision flow waits/falls back/rejects; never relies on stale graph |
| T11 | Post-write timeout; client unsure if committed | Can look up idempotency key/state before deciding to rewrite |
| T12 | Application retries aggressively during failover | Enforces deadlines and retry caps; prevents cascading overload |
| T13 | Sensitive data barred from crossing into region B | Routing obeys security boundary despite B's low latency |
| T14 | Cache miss, replica down, source overloaded | Failure policy executes and metrics classify accurately |

Each test must log **fault start time, detection time, chosen read target, returned version, latency, outcome category, and recovery behavior**. Never merely count HTTP 200s and assume everything works: an API can return 200 with wrong data.

### 14.2. Operational Scenario Example

```text
Precondition:
    Source shipment S-101 is at version 10.
    Projection has received version 10.

Action:
    Client writes version 11 and receives success ACK.
    Temporarily hold projection update events so projection stays at 10.
    Client requests readForConfirmation(S-101, minVersion=11).

Expected:
    Never return version 10 as a successful confirmation.
    May read eligible source or return a temporary error.
    Record stale_detected metric and used route.

Then:
    Allow projection to receive version 11.
    Client requests readForTracking(S-101).
    Result may display version 11 per policy.
```

Run this in a controlled test environment. Never arbitrarily sever networks or pause replication on production clusters just for demonstration.

### 14.3. Measuring the Trade-Off When Increasing Consistency

With identical datasets, workloads, and queries, compare permitted configurations:

- `p50/p95/p99` latency reading primary vs. replicas/caches.
- Rate of contract-violating stale results, unverifiable results, and timeouts.
- Error rate when one node or datacenter loses connectivity.
- Retry counts and end-to-end latency during failover.
- CPU, network, read load, replica lag, consistency timeouts, and operational cost.

Never pick a configuration merely for a low `p95` if it came from a flow returning out-of-bounds stale data. Compare performance only among **options that satisfy the same contract**.

## 15. Common Design Mistakes

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Picking `nearest` for every read | Fastest node may not have caught up | Bind read policies to each use case |
| Treating low replica lag as proof of RYW | Average lag does not prove the target key reached needed version | Use causal tokens, versions/fences, or sufficiently guaranteed read paths |
| Treating 30-second TTL as max 30-second staleness | Cache can populate from already-stale data; invalidations lag | Design freshness proofs or disclose eventual |
| Falling back to cache when primary fails | Breaks critical decision contracts | Fail or fall back only to eligible sources |
| Using one Cassandra consistency level for all queries | Adds unneeded latency or leaves gaps in guarantees | Classify read paths and test each CL |
| Treating majority read concern as linearizable | Two different concepts | Specify exact requirement and supported guarantees |
| Picking a Neo4j reader while forgetting bookmarks | May miss newly written relationships as expected | Propagate causal context per driver |
| Treating graph projection as source of truth | Async projections can lag | Use watermarks or authoritative sources |
| Retrying until fresh data appears | Stalls requests and piles load on cluster | Overall deadlines, backoff, jitter, explicit errors |
| Treating post-write timeout as failed write | Risks duplicating business side effects | Idempotency and request-ID reconciliation |
| Measuring only latency | Tells nothing about data correctness | Track versions/freshness, correctness, and failovers |
| Routing every read to primary | Can overload write source | Route only required paths; use policy-governed projections elsewhere |

## 16. Hands-On Exercise: Designing Read Routing for a Java Application

A multi-region delivery app uses:

- MongoDB replica set for canonical orders and statuses.
- Redis to cache public status on the tracking screen.
- Cassandra storing parcel scan events by device and day.
- Neo4j storing route graphs updated by an event pipeline.

Business requirements:

1. After a driver confirms delivery, the receipt screen must show the written status.
2. Customers tracking delivery tolerate lagged updates within a published budget.
3. Hourly dashboards use aggregated data that can lag one cycle.
4. A graph-based fraud check may decide only once relationship data includes a specific new event.

**Tasks:**

1. Write freshness contracts, wait budgets, and failure behavior for all four read paths.
2. Identify authoritative sources, replicas/caches/projections, and corresponding progress mechanisms.
3. Design two Java repository ports: one for confirmed reads with `minVersion`, one for display reads carrying freshness metadata.
4. For each store, explain how the driver routes and what requires extra application logic.
5. Create at least six test scenarios covering failover, lag, region switching, causal tokens, and timeouts.
6. Propose metrics distinguishing **fast yet wrong-version** reads from **fresh-enough contract-compliant** reads.
7. If asked to “always return results in 50 ms even when primary is lost”, evaluate whether that conflicts with consistency promises and propose a justified adjustment.

**Hint:** a strong answer goes beyond “read primary when important”. It specifies what makes a write confirmed, how versions/sessions propagate, when replicas apply, what happens when no eligible source exists, and how tests prove it.

## 17. Read Routing Decision Checklist

Before picking a node for reads, answer in order:

1. **What guarantee does the use case need?** RYW, monotonic, causal, bounded stale, eventual, or snapshot?
2. **Which store is the authoritative source?** How far can copies/projections lag?
3. **What is the write acknowledgment level?** Is there sufficient proof a `version` committed?
4. **What guides driver server selection?** Read preference, replica role, DC, consistency level, tokens, or bookmarks?
5. **Can freshness be verified?** Versions, causal context, watermarks—never infer from TTL/ping.
6. **What if no eligible read target is available?** Bounded wait, contract-preserving fallback, or clear error.
7. **Are access permissions and data-residency bounds enforced?** Fastest is not always permitted.
8. **Are retries safe?** Separate read failures from indeterminate prior write outcomes.
9. **Are both correctness and performance monitored?** Stale violations, consistency timeouts, p95/p99, and read routes.
10. **Has it been tested under adverse conditions?** Replica lag, failovers, DC switches, stale caches, and held events.

**Conclusion:** latency is an optimization criterion, whereas **freshness and consistency are correctness preconditions for business actions**. A well-designed Java NoSQL application routes requests only to read paths meeting the use case's promises; when guarantees cannot be met, it fails cleanly instead of silently serving stale data.
