# Application Behavior During Failover, Rebalance, or Network Disruptions

## 1. Why Does “Couchbase Self-Heals” Not Mean Every Request Succeeds?

A **Spring Data Couchbase** system serving orders encounters one of three events: a Couchbase node suddenly drops offline, an administrator rebalances to add/remove nodes, or the network between some application instances and the cluster is disrupted. The Java SDK tracks topology and handles certain transient errors, yet during transitions requests can still time out, retry, fail, or yield **ambiguous mutation outcomes**.

For example:

- `GET /orders/{id}` by key may succeed again after vBucket ownership moves and the SDK refreshes its config.
- `POST /orders` may already have been applied by the server while the client loses the ACK mid-flight, causing a poorly designed retry to create a duplicate Order.
- `GET /customers/{id}/orders` may remain slow even after KV recovers, because the Query Service, Index Service, or GSIs are still catching up or under load.
- One Kubernetes pod may fail to reach newly advertised endpoints after a topology change while other pods remain fine.

This lesson belongs to the **Observability and Operations** chapter of the **SPRING_DATA_COUCHBASE** module, focusing on building the data access layer with document mapping, repositories, `CouchbaseTemplate`, SQL++, buckets/scopes/collections, indexes, TTL, CAS, transactions, reactive APIs, and real-world performance/consistency requirements.

**Learning objectives:**

1. Explain the differences between **failover**, **rebalance**, **network partition**, and **cluster-wide outage**.
2. Understand the role of vBucket ownership, replicas, bootstrap, configuration refresh, and endpoint discovery in the Java SDK.
3. Distinguish behavior for reads, writes, queries/indexes, Search/Analytics, and transactions during service disruptions.
4. Build sound timeout, retry, backoff, idempotency, CAS, and durability policies for mutations with uncertain outcomes.
5. Design Spring Boot readiness/liveness and circuit breakers/bulkheads to avoid amplifying incidents.
6. Measure SDK/client/Server signals and interpret p95/p99, error contexts, topology events, and GSI freshness.
7. Build failover/rebalance/network test scenarios in a **lab cluster** and recovery runbooks.

> A fault-tolerant system is not one that “never throws an exception”, but one that knows how to **reject or wait at the right moment, never duplicate business actions, and recover once connectivity returns**.

## 2. Cluster Model: Data, Query, Index, and Nodes Are Not All Alike

~~~mermaid
flowchart TD
    APP["Orders API / Spring Data"] --> SDK["Couchbase Java SDK"]
    SDK --> CONFIG["Bootstrap / topology configuration"]
    SDK --> DATA[("Data Service / vBuckets")]
    SDK --> Q[("Query Service / SQL++")]
    Q --> IDX[("Index Service / GSI")]
    Q --> DATA
    SDK --> S[("Search Service if used")]
    DATA --> REPL["Active + replica vBuckets in cluster"]
~~~

This is a conceptual relationship diagram; it does not claim every cluster deploys identical services, nodes, network paths, or synchronization mechanisms.

In Couchbase, **Data/KV** is organized into vBuckets with an active owner and optionally replica owners depending on bucket configuration. When a node fails or during rebalance, vBucket placement/routing can shift. Meanwhile, SQL++ uses the **Query Service**, typically coordinating with the **Index Service** for GSI scans and optionally fetching document bodies via the Data Service.

| Application Path | Primary Dependency | Consequence When a Component Fails |
| --- | --- | --- |
| `repository.findById(id)` | Data/KV and vBucket routing | May fail transiently while owner/reachability shifts |
| `repository.save(order)` | KV mutation, CAS/durability if used | Must separate ACK, timeout, and ambiguous outcome |
| Derived query by field | Query, GSI Index, and sometimes Data fetch | KV recovery does not guarantee SQL++ recovers simultaneously |
| `CouchbaseTemplate.findByQuery(...)` | Query/Index path | Needs query consistency/index plan and Query Service health |
| Full-text Search | Search Service/index if used | Has a distinct lifecycle/status from GSI |
| Analytics, Eventing if used | Separate services and pipelines | Backlog/freshness may recover slower than KV |

### 2.1. “Cluster UP” Is Too Coarse an Assessment

A successful SDK ping to some KV endpoints does not prove the Query Service, named indexes, or all vBuckets are ready. Conversely, SQL++ `SELECT RAW 1` succeeding does not guarantee a specific Order can be read via KV, or that a GSI has caught up to the latest mutation.

### 2.2. Active/Replica Is Not Multi-Region Transactional Replication

Replica vBuckets within **one Couchbase cluster** provide intra-cluster data redundancy, which differs from **XDCR/cross-cluster replication**. Intra-cluster automatic routing must not be assumed to mean automatic multi-region/multi-cluster failover; that requires separate routing, replication, and RTO/RPO policies.

## 3. Distinguishing Four Types of Events

| Event | Nature | Application-Side Observation |
| --- | --- | --- |
| **Failover** | A node stops serving its prior role; ownership/availability must adjust per cluster config | Transient errors, topology refresh, some KV/Query operations time out |
| **Rebalance** | Cluster actively moves data/partitions and redistributes resources on membership/topology change | Latency/resource pressure may rise; many requests still succeed |
| **Network partition** | Network splits client ↔ node or node ↔ node, without nodes necessarily dying | Some pods/endpoints connect while others time out; write outcomes may be ambiguous |
| **Service degradation/outage** | Only Data, Query, Index, or a specific service is affected | KV may work while SQL++/Search fails, or vice versa |

### 3.1. Failover Is Not Always an “Instantaneous Ownership Switch”

Failover detection, admission, promotion, and safety conditions depend on topology, Server config/version, and replica readiness. Applications must tolerate brief unavailability or transient errors; **do not design HTTP contracts around a zero-downtime assumption**.

### 3.2. Rebalance Is an Online Operation, but Not Free

Rebalance consumes network, disk, memory, and CPU while shifting ownership/placement. A heavily loaded SQL++/GSI workload can see p99 climb during rebalance even when most requests succeed. That is why capacity headroom and before–during–after monitoring are necessary.

### 3.3. A Network Partition Does Not Allow Assuming “The Server Never Received the Mutation”

The client missing an ACK may be due to the return path breaking **after the server applied the write**. Safe retries are a protocol/identity design problem, not simply setting a larger timeout.

## 4. Illustrative Incident Timeline

~~~text
10:00:00  Orders API sends KV replace for order::o-42
10:00:01  Network path to Data node drops packets or disconnects
10:00:02  Some requests hit timeouts/retries
10:00:04  Cluster topology/ownership shifts
10:00:06  SDK receives new config on some pods
10:00:08  KV get by key stabilizes
10:00:10  Queries by customerId still experience timeouts/high p99
10:00:20  Index backlog/Query latency gradually drops
~~~

This is a **hypothetical timeline for analysis**, not a guaranteed Couchbase SLA timeline.

Questions that must be answered individually:

1. Was the 10:00:00 mutation applied on the server or did it reach the requested durability?
2. When did the SDK receive the updated config on each pod?
3. Are the timeouts ambiguous or unambiguous per SDK/error context?
4. Are any pods unable to route to endpoints newly advertised by the cluster?
5. Have Query/Index returned to SLOs and required data freshness?
6. Is the system experiencing a retry/queue surge creating secondary load?

**Do not treat the moment KV gets recover as the moment all business capabilities have recovered.**

## 5. Bootstrap, Discovery, and Topology Updates in the Java SDK

A Spring Boot application may use an illustrative connection configuration:

~~~yaml
spring:
  couchbase:
    connection-string: couchbases://couchbase.internal.example
    username: YOUR_COUCHBASE_USERNAME
    password: YOUR_COUCHBASE_PASSWORD
  data:
    couchbase:
      bucket-name: shop
~~~

In production, inject credentials from a secret manager/protected configuration; never commit literal passwords. `couchbases://` enables TLS under appropriate configuration; verify trust/hostnames per deployment.

~~~mermaid
flowchart LR
    A["Seed DNS/connection string"] --> B["Bootstrap / TLS / auth"]
    B --> C["Cluster config and endpoints"]
    C --> D["KV vBucket map / active owners"]
    C --> E["Query/Search service endpoints"]
    D --> F["Operation routing"]
    E --> F
    F --> G{"Topology change?"}
    G -->|Yes| C
~~~

Java SDK 3.x manages connection lifecycles, routing, and topology refresh mechanisms. However, **auto-discovery does not mean every request retries forever or never fails**. Limiting scenarios include:

- Initial seeds are reachable, yet the SDK cannot reach node addresses advertised after bootstrap.
- A node is removed or changes roles while clients briefly hold stale config.
- TLS trust/hostnames or alternate addresses do not match a pod's network view.
- Cluster config changes while the app is partitioned and cannot receive the update.
- Query Service nodes remain unavailable even after the KV vBucket map recovers.

### 5.1. Do Not Reconnect on Every Request

Reuse Spring-managed `Cluster`/`Bucket`/`Collection` beans. Calling `Cluster.connect(...)` per operation, retry, or health probe adds bootstrap/TLS/network overhead and can cause a **reconnect storm** while the cluster recovers.

### 5.2. Do Not Hard-Code a Single Target Node as the Entire Topology

The connection string lists seed addresses, not every runtime Data/Query/Index endpoint. To diagnose a network partition, test network paths from **the actual failing pod** to the endpoints advertised by the SDK/server under the current topology—not just a ping to a seed hostname.

## 6. KV Read Behavior During Failover, Rebalance, and Network Partitions

For `repository.findById("order::o-42")`, the SDK routes KV calls by document key/vBucket mapping. When the active owner moves or an old endpoint stops serving, an operation may:

1. Succeed immediately via a still-valid route.
2. Receive a response/condition prompting a config/routing refresh and retry per SDK policy.
3. Time out before reaching a serving endpoint.
4. Fail due to permissions, keyspace, TLS, or service state.
5. Return not found if the document genuinely does not exist / expired — **which is not a network outage**.

### 6.1. Failover with Replicas Does Not Automatically Make Reads “Always Consistent”

Replica promotion capability, configured replica count, replica freshness, and failover/durability policies determine data state. Never claim **every recently ACKed write survives every failover** without specifying durability, replicas, topology, and when the ACK arrived.

### 6.2. KV Reads and Replica Reads Are Different Choices

The SDK may provide replica-read APIs within supported versions/scopes, yet replica reads have different freshness and failure semantics from reading the active owner. Do not turn every `findById` into a replica read to “solve availability” if the app requires the latest data. Analyze consistency contracts and actual SDK APIs before adopting fallbacks.

### 6.3. Do Not Conflate Not-Found, Expired, and Timeout

An Order whose TTL expired or whose key is wrong can be absent while the Data Service is completely healthy. Separate business HTTP 404 from timeouts/unavailability; turning every error into an empty response deceives both dashboards and users into thinking the system is healthy.

## 7. KV Write Behavior: ACK, Durability, and Uncertain Outcomes

~~~mermaid
sequenceDiagram
    participant APP as Orders API
    participant SDK as Java SDK
    participant DATA as Data Service
    APP->>SDK: upsert order::o-42
    SDK->>DATA: mutation request
    DATA->>DATA: may apply mutation
    DATA--xSDK: response/ACK lost on network
    SDK-->>APP: timeout or failure context
    Note over APP,DATA: Client cannot be sure whether mutation succeeded
~~~

**No ACK on the client does not prove the server did not write.** The SDK distinguishes certain unambiguous and ambiguous timeouts via exceptions/context APIs, yet certainty depends on operation semantics, retries, failure timing, and Server version.

| Observed Outcome | Valid Conclusion | Invalid Inference |
| --- | --- | --- |
| SDK returns write ACK with chosen durability | Operation was confirmed per the active durability contract | No future failover/disaster could ever lose data |
| Client receives ambiguous timeout | Insufficient evidence to know if mutation committed/applied | Definitely not written; safe to generate a new ID |
| Client receives unambiguous failure per SDK | Information exists to classify certainty for that specific operation | Every other “timeout” error has identical semantics |
| SDK cannot reach endpoint | Connectivity/routing failure | Every service/node in the cluster is dead |
| CAS mismatch/conflict | Contention or unmet mutation precondition | Network outage or write definitely never happened |

### 7.1. Idempotent Writes Are Not “Random Retries”

Creating a new Order with a different UUID on each retry allows one business command to create two Orders. You need **a stable idempotency key** for the logical request, plus state and outcome verification; that policy lives in the application/domain, not only the Java SDK.

### 7.2. Write Ambiguity Does Not Vanish with Longer Timeouts

Longer timeouts reduce deadline expirations, yet cannot prevent a network cut right after the server applies a write. Design for “pending/unknown” outcomes, verification/idempotency, and reconciliation when an immediate determination is impossible.

## 8. Idempotent Order Creation Pattern Using a Stable Key

Suppose every client order request sends a validated `idempotencyKey`. The app derives the document ID from a stable, opaque/normalized token without embedding raw PII in keys or logs.

~~~java
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public final class OrderCreationGateway {
    private final Collection orders;

    public OrderCreationGateway(Collection orders) {
        this.orders = orders;
    }

    public String createOnce(
            String safeOrderKey,
            String commandFingerprint,
            String customerId) {

        String docId = "order::" + safeOrderKey;

        JsonObject body = JsonObject.create()
                .put("commandFingerprint", commandFingerprint)
                .put("customerId", customerId)
                .put("status", "CREATED");

        try {
            orders.insert(docId, body);
            return docId;
        } catch (DocumentExistsException alreadyExists) {
            // A duplicate key alone is not enough to treat it as the same request.
            var existing = orders.get(docId)
                    .contentAsObject();

            String stored = existing.getString("commandFingerprint");
            if (!commandFingerprint.equals(stored)) {
                throw new IllegalStateException(
                        "Idempotency key used by another command");
            }

            return docId;
        }
    }
}
~~~

**This example is only one slice of the pattern**, not a complete production solution:

- `safeOrderKey` must be generated/verified under identity/tenant policies to prevent guessing and collisions.
- `commandFingerprint` is a stable digest/representation of the **canonical request payload**; do not log raw payloads or expose secrets.
- `insert` by key does not overwrite existing documents; `DocumentExistsException` must distinguish a retried identical command from a payload mismatch/collision.
- **A network timeout before ACK** can be ambiguous; the snippet above does not catch timeouts to falsely declare success. Callers must use the same key for controlled verification/retry.
- If Inventory, Payments, or downstream side effects exist, an existing Order document **does not prove** those other steps finished; use appropriate workflows/outboxes/sagas or transactions.
- Races can happen between verification and updates; the domain needs CAS/transactions/immutable fields to protect the idempotency record.

### 8.1. Reuse the Exact Same Key on Retry

A valid retry of a **logical create operation** must reuse the same token/key, never generate a new one. If the first request's insert succeeded, the retry hits `DocumentExistsException` and verifies the fingerprint; if the first insert never reached the server, inserting with the same key creates one Order. Neither path creates a second record under a new ID.

### 8.2. Separate Domain Layer from Transport Layer

Retries are safer when the logical operation identifier is persisted or fixed before sending the request, survives API gateway/client retries, and is enforced where uniqueness holds. Never assume the SDK automatically knows “this is the same order” just because SQL++/KV payloads look similar.

## 9. CAS and `@Version` During Failover/Retry

Couchbase uses CAS for optimistic concurrency; Spring Data Couchbase exposes `@Version` in entity mapping. CAS guarantees **the document has not changed since the version you read**; it does not turn a network timeout into a known result.

An illustrative entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class OrderDocument {
    @Id
    private String id;

    @Version
    private Long version;

    private String status;
    private String customerId;

    // Constructors/getters/setters omitted.
}
~~~

A versioned update service:

~~~java
public OrderDocument markPaid(String id) {
    OrderDocument current = repository.findById(id)
            .orElseThrow();

    current.setStatus("PAID");
    return repository.save(current);
}
~~~

**The example above is not a complete payment workflow** — especially when money was already captured in an external system; never call payment APIs inside a blind retry loop.

### 9.1. CAS Mismatch Is a Distinct Outcome

If two workers read Order v1 and both try to save, one receives a conflict/optimistic locking exception instead of silently overwriting. That can be a **correctness-preserving signal**, not a connection failure.

### 9.2. A Timeout After a CAS Write Can Also Be Ambiguous

If the server applies the replace yet the response is lost, the caller must not arbitrarily overwrite CAS and repeat the write. Re-read current state by key, compare command/state/version, and apply your idempotency policy. A CAS conflict after a retry may be caused by **the request's own prior write** succeeding or by another writer; the exception alone does not tell which.

### 9.3. Never Retry Optimistic Locks Infinitely

Re-read the latest state, check business preconditions, and cap attempts. For transitions like `CREATED → PAID`, the state machine and external payment confirmation matter far more than blindly calling `save` again to push past conflicts.

## 10. Durability Is a Separate Contract with Topology and Failover

Mutation durability specifies replication/persistence acknowledgment requirements in Couchbase per SDK/Server version and bucket/cluster setup. Example intent in SDK 3.x (verify the `DurabilityLevel` enum package for your SDK version):

~~~java
import com.couchbase.client.java.kv.InsertOptions;
// Import DurabilityLevel from the package used by your SDK version.

orders.insert(
        docId,
        body,
        InsertOptions.insertOptions()
                .durability(DurabilityLevel.MAJORITY));
~~~

### 10.1. Meaning of Higher Durability

Stronger durability levels require more acknowledgments before the client receives an ACK, improving survival guarantees for mutations under supported failure scenarios—at the cost of higher latency, resource consumption, or timeouts/unavailability when topology cannot satisfy the requirement.

### 10.2. Do Not Claim “`MAJORITY` Guarantees Zero Data Loss Forever”

Actual durability depends on Server version, replica count/vBucket placement, durability configuration, node states, failure type, and whether the ACK actually reached the caller. A single-node cluster or misconfigured replica layout does not provide the HA characteristics of a properly sized cluster.

### 10.3. Durability Is Not Transactions or Idempotency

Durability does not protect a multi-document workflow from business-level partial completion, nor does it prevent submitting the same command twice. Transactions and idempotency solve different classes of problems.

### 10.4. “Write Succeeded” and “Query Sees It Immediately” Are Two Contracts

A KV mutation can reach ACK/durability while the GSI still needs time to update. A `NOT_BOUNDED` SQL++ query may temporarily miss the Order; `REQUEST_PLUS` or mutation-based consistency waits for the appropriate index watermark, impacting latency/timeouts.

## 11. SQL++/GSI When Query Nodes or Index Nodes Change

A repository query like `findByCustomerId(customerId)` takes a different path from KV get:

~~~mermaid
flowchart LR
    APP["Orders Repository / Template"] --> Q[("Query Service")]
    Q --> IDX[("Index Service / GSI")]
    Q --> DATA[("Data Service when fetching bodies")]
    IDX --> Q
    DATA --> Q
    Q --> APP
~~~

During failover/rebalance:

- A Query endpoint may become unavailable or move.
- Index ownership/replicas/builds/recovery can affect the scan path.
- The query plan may fail to use the desired index or error if the index is offline.
- Shifting workloads can spike Query/Index CPU, disk I/O, memory, and p99.
- GSIs may lag behind mutations after a disruption.
- Data fetch paths can still encounter separate KV routing/resource pressure.

### 11.1. A Healthy Query Service Does Not Guarantee a Healthy Named GSI

SQL++ `SELECT RAW 1` can succeed while queries by `customerId` fail. You need `EXPLAIN`, named index states, Index Service scan/update metrics, and real queries with bounded inputs/pagination.

### 11.2. Queries Can Succeed Yet Return Stale Results

An Index Service catching up on GSIs after a topology change can serve a `NOT_BOUNDED` query from an index state that misses recent mutations. That is a **freshness issue**, invisible if you look only at error rates.

### 11.3. Do Not Build Query Failover by Hard-Coding One Query Node

The SDK learns service endpoints from cluster config. Hard-coding a single Query node URI in application code forfeits discovery/recovery benefits; do that only when your architecture has a specific reason, routing mechanism, and dedicated tests.

## 12. Scan Consistency After Failover: Which Mutations Are Visible?

| SQL++ Consistency | Terms to Understand | During Disruption |
| --- | --- | --- |
| `NOT_BOUNDED` | Does not force the index to wait for the latest request watermark | May return stale data, sometimes faster |
| `REQUEST_PLUS` | Query waits for the index to reach the request's consistency watermark per supported semantics | Can increase latency/timeouts during backlogs |
| `consistentWith(MutationState)` | Query waits for supplied mutation tokens per supported API | Useful for read-after-specific-writes, does not eliminate outages |

A SQL++ diagnostic specifying consistency:

~~~java
import java.time.Duration;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;

public class OrderListDiagnostic {
    private final Cluster cluster;

    public OrderListDiagnostic(Cluster cluster) {
        this.cluster = cluster;
    }

    public void checkQuery(String customerId) {
        String sql = """
            SELECT RAW META(o).id
            FROM `shop`.`sales`.`orders` AS o
            WHERE o.customerId = $customerId
            LIMIT 10
            """;

        cluster.query(
                sql,
                QueryOptions.queryOptions()
                        .parameters(JsonObject.create()
                                .put("customerId", customerId))
                        .scanConsistency(
                                QueryScanConsistency.NOT_BOUNDED)
                        .timeout(Duration.ofSeconds(2)));
    }
}
~~~

**This tests the Query/Index path, not freshness.** To test read-after-write, use proper fixtures and consistency modes, and never assert that `NOT_BOUNDED` must return stale data: the index might catch up very quickly.

### 12.1. Never “Fix Timeouts” by Unconditionally Downgrading Consistency

If creating an Order is followed immediately by showing a list that must contain that new Order, changing `REQUEST_PLUS` to `NOT_BOUNDED` returns faster yet drops the item. That is **lowering the correctness contract**, not merely tuning performance.

### 12.2. Mutation Tokens and Replay Have Clear Boundaries

Mutation-state consistency relies on tokens/metadata returned by the write per API and Server support. If a write timed out without an ACK/token, never fabricate a dummy token to claim freshness; verify the write via idempotency/key state.

## 13. Multi-Document Transactions Under Disruption

A workflow that creates an Order and updates Inventory may need a transaction rather than two independent `save` calls. Couchbase transactions provide coordination/retry mechanics per SDK and configuration; still, **transactions do not make the network reliable**.

Logical model:

~~~text
begin transaction
  read inventory
  assert available >= quantity
  decrement inventory
  create order with stable command ID
commit transaction
~~~

In practice, the transaction callback can be re-executed by the SDK on certain conflicts or transient failures depending on version/transaction mechanism. **Never place non-idempotent side effects** (sending emails, charging cards, calling external systems) inside the callback assuming it runs only once.

### 13.1. Commit Outcomes Can Also Be Unclear to the Caller

If the network drops right during commit/ACK, the client may not immediately know the outcome. Applications need idempotency/reconciliation for **logical transactions**, rather than assuming every exception guarantees rollback.

### 13.2. Avoid Uncontrolled Double-Layer Transaction Retries

If SDK transactions already manage retries, wrapping the service in `@Retryable` can multiply attempts. Understand version retry policies, cap total latency, and ensure steps outside the transaction are not repeated dangerously.

### 13.3. Data Transactions Do Not Cover External Email/Payment Systems

When events must be emitted post-commit, consider an outbox/persistent state machine, idempotent publishers, or sagas with compensation. Avoid sending “order confirmed” notifications before the outcome is verified.

## 14. Every Timeout Lives Inside a Total Time Budget

An HTTP request may have nested deadlines:

~~~text
Client/Gateway HTTP deadline          e.g., 3.0s
  App validation/auth                  portion
  App admission/bulkhead wait          portion
  SDK KV/SQL++ operation               e.g., max 1.5s
  Retry/backoff (if any)               portion
  Mapping/serialization                portion
~~~

Numbers are **illustrative only**, not Couchbase defaults or universal SLA recommendations.

### 14.1. Choose Timeouts Per Operation

- KV reads by ID have a different latency profile from GSI-backed SQL++ queries.
- KV writes with high durability may need a different budget from reads.
- Multi-step transactions have a different total budget from single KV mutations.
- `REQUEST_PLUS` queries may wait on indexes and must align with freshness requirements.
- Admission waiting already consumes part of the HTTP budget before the SDK call starts.

### 14.2. Overly Long Timeouts Also Carry Costs

Holding each request for many seconds when a dependency is unavailable drives up in-flight counts, connections, memory, and thread/scheduler pressure. Conversely, timeouts too short for normal workloads cause false errors, retries, and degraded throughput.

### 14.3. Liveness/Readiness Must Never Wait Longer Than Probe Deadlines

A health indicator running a 10-second Query when Kubernetes sets `timeoutSeconds=2` will be marked failed before completion. In particular, never run heavy `REQUEST_PLUS` queries inside every readiness probe, as that adds Index Service lag and risks **all-pods-NotReady**.

## 15. Retrying After Failover: Know What Is Safe to Retry

**There is no universal “retry all Couchbase errors three times” rule that fits every operation.**

| Operation Type | Retry May Be Appropriate When | Must Watch Out For |
| --- | --- | --- |
| KV read-only | Transient/reachability error, budget remains | TTL/not-found, consistency/fallbacks |
| SQL++ read-only | Transient query/transport error and query budget allows | Scan consistency, index freshness, Query Service load |
| KV insert with stable key | True domain idempotency exists | Ambiguous insert, `DocumentExists`, fingerprint verification |
| KV upsert/replace | Proven idempotent/conditional mutation | CAS, side effects, state transitions |
| Transaction | Per SDK/transaction policy and domain | Callback replay, commit outcome, external side effects |
| DDL/index management | Almost never auto-retried per app request | Permissions, build state, migration jobs |
| Payment/email/external actions | Requires **external system** idempotency | Avoid uncontrolled duplicate charges/emails |

### 15.1. The SDK May Retry Some Errors Automatically

The Java SDK handles certain transient failures and retries according to its policy/version. Applications must understand those semantics before layering Spring Retry/Resilience4j on top, because **stacking retry layers** causes request amplification and blows past budgets.

### 15.2. Retries Do Not Fix RBAC, Wrong Keyspaces, or Missing Indexes

Authentication failures, permission denied, non-existent collections, or Queries missing an index will not heal by waiting a few milliseconds. Classify exceptions/statuses before retrying.

### 15.3. Exponential Backoff with Jitter and Attempt Budgets

Instead of every pod retrying simultaneously every 100 ms, use exponential backoff, jitter, and caps on attempts and elapsed time. Even for read-only calls, excessive retries during outages keep Query/Index under load while trying to recover.

## 16. Bounds Required for Retries and Queues

A sound fault-tolerance policy has multiple guardrails:

1. **Per-operation timeout:** never let DB calls hang indefinitely.
2. **HTTP deadline:** total request duration must not drag on forever.
3. **Max attempts:** capped, never creating duplicate operations.
4. **Backoff + jitter:** desynchronize pods.
5. **Concurrency/bulkhead:** bound in-flight DB calls inside the app.
6. **Queue budget:** waiting for permits has a timeout; reject early under overload.
7. **Circuit breaker:** stop calling a severely failing path for a window when policy calls for it.
8. **Recovery probes:** bounded probing when a dependency recovers.
9. **Observability:** record original failures, retry attempts, cancellations, and final outcomes.
10. **Fallback correctness:** never return wrong data or fake successes when a dependency is down.

### 16.1. Do Not Let Every Layer Retry Three Times

If a gateway retries HTTP 3 times, the service retries DB 3 times, and the SDK also retries several attempts, total network operations can far exceed expectations. This **request amplification** example shows why you need a single **logical attempt budget** and correlation ID across layers, not an exact multiplier applied blindly across implementations.

### 16.2. Circuit Breakers Do Not Know Commit Outcomes

A circuit breaker stops new calls during high DB timeouts, yet cannot tell whether a server-side mutation already succeeded. For order creation, payments, and inventory, the app still needs idempotency + “unknown” state/reconciliation.

### 16.3. Retry Storms During Rebalance

While the cluster shifts ownership and experiences brief spikes, hundreds of pods retrying aggressively can prevent Query/Index/Data Services from stabilizing. Monitor retry rate, in-flight count, admission rejections, and HTTP p99 together.

## 17. Behavior Matrix by Operation and Event Type

| Access Path | Data Node Failover | Rebalance | Disconnect from One Pod | What to Verify |
| --- | --- | --- | --- | --- |
| **KV get** | Routing may shift; separate timeouts from not-found | Tail latency may rise | Pod cannot reach Data endpoint | vBucket map, endpoints, TTL |
| **KV insert** | ACK or ambiguous | Mutations may slow | Lost ACK | Idempotency, durability |
| **KV replace CAS** | Conflict or ambiguous | Contention may rise | Unclear if update applied | Readback, version/state |
| **Repository SQL++** | Data fetch may be impacted | Query/Index resource pressure | Query endpoint unreachable | GSI state, `EXPLAIN` |
| **SQL++ `REQUEST_PLUS`** | May depend on Index lag | Index backlog/consistency wait | Timeouts on Query path | Freshness SLO |
| **Search query** | Index/data pipeline varies by topology | Separate Search workload | Search endpoint partitioned | Search index/readiness |
| **Transaction** | Retries/conflicts or unclear commit outcome | Latency/resource impact | Lost commit ACK | Reconciliation/outbox |
| **Eventing/Analytics** | Pipeline may lag | Backlog or delayed processing | Processing/ingestion errors | Service metrics |

These are **possible outcomes**, not fixed guarantees across every topology and SDK/Server version. A pod blocked by a `NetworkPolicy` and a failed-over Data node can throw similar exceptions yet demand completely different fixes.

### 17.1. Separate Service Properties

- **Availability:** did the API complete successfully?
- **Latency:** are HTTP/SDK/Query p95/p99 still within SLO?
- **Freshness:** how far have GSI/Search/replicas caught up with mutations?
- **Correctness:** do CAS, durability, transactions, and idempotency hold invariants?
- **Recovery:** once cluster/network stabilizes, have errors, queues, and data recovered?

A green `UP` health status or passing ping cannot answer all five.

## 18. SDK Ping and Diagnostics During Topology Changes

Java SDK 3.x provides `Cluster.ping()` and `Cluster.diagnostics()`; results are meaningful by **service, endpoint, and timestamp**.

~~~java
import com.couchbase.client.java.Cluster;

public final class ClusterDiagnosticSampler {
    private final Cluster cluster;

    public ClusterDiagnosticSampler(Cluster cluster) {
        this.cluster = cluster;
    }

    public void sampleForOnCall() {
        var ping = cluster.ping();
        var snapshot = cluster.diagnostics();

        // Convert per-service/endpoint statuses into timestamped
        // metrics or redacted logs.
        // Never return raw reports on public HTTP endpoints.
    }
}
~~~

- `ping` checks reachability to service types/endpoints supported by the SDK within the call scope.
- `diagnostics` is a snapshot of the client's view; it does not execute an equivalent business SQL++ or KV operation.
- Missing Search in a report may simply mean Search is undeployed/unused by the SDK, not definitely DOWN.
- Pods A and B can hold different client views due to routing, TLS/trust, topology refresh timing, or network partitions.
- A responsive Query endpoint does not prove a named GSI is online.

### 18.1. Avoid Probe-Induced Reconnect Storms

Never call `Cluster.connect(...)` repeatedly inside a health handler to gather diagnostics. Reuse the Spring-managed `Cluster`, bound log frequency/size, and never expose IPs, ports, certificates, or detailed topology publicly.

### 18.2. Ping Does Not Replace Real Requests

`Collection.exists` on the right collection tests one KV operation; `SELECT RAW 1` tests the basic Query Engine; SQL++ by `customerId` plus `EXPLAIN` tests the Query/Index path. Those three have different scopes.

## 19. Mapping Application Errors and HTTP Statuses

Never turn every repository error into HTTP 200 / an empty list:

~~~java
// Anti-pattern: hiding operational failures.
try {
    return orderService.customerHistory(customerId);
} catch (RuntimeException ignored) {
    return java.util.List.of();
}
~~~

A policy should distinguish:

| Group | Appropriate Response | Must Not Do |
| --- | --- | --- |
| Invalid input | 400 / contract-specific | Retry Couchbase |
| Document not found | 404 if semantics match | Treat as Data Service down |
| CAS/business conflict | 409 / domain error | Lump into timeouts |
| Backend auth/RBAC error | 5xx + internal alert | Return raw stack trace/secrets |
| Dependency unavailable | 503 or contract equivalent | Return fake success |
| Gateway/backend deadline exceeded | 504/503 per architecture | Allow retries generating new IDs |
| Ambiguous mutation outcome | Error/pending status with trace code per contract | Assert definitely uncommitted |

No single fixed HTTP status applies universally to every deployment. For Order creation APIs, guide clients clearly: **retry with the same idempotency key** and provide an endpoint/status to verify the outcome.

### 19.1. Classify via SDK APIs Rather Than Text Parsing

Rely on actual exception classes, error contexts, or retry reasons in your SDK/Spring Data version. Never classify via `exception.getMessage().contains("timeout")`, as formats change and messages may include sensitive details.

### 19.2. `202 Accepted` Is Not a Way to Hide Write Errors

202 is appropriate when the app has **reliably recorded the command** yet background processing is not done. If recording itself was ambiguous, never return 202 casually without a status-lookup contract.

## 20. Spring Boot Liveness and Readiness During Cluster Degradation

Spring Boot Actuator can expose:

~~~text
/actuator/health
/actuator/health/liveness
/actuator/health/readiness
~~~

Example configuration:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health,info
~~~

**Liveness** answers whether the process/JVM is still operational. It **should not depend on Couchbase** when restarting pods cannot fix a shared database outage.

**Readiness** decides whether a pod should accept traffic under the deployment contract. You may include a critical dependency in readiness when warranted, yet if the entire Query Service cluster fails, putting Query into readiness for every Orders pod can cause **all-pods-NotReady** even when KV detail routes can still serve.

### 20.1. Custom Groups by Capability

If a custom `HealthIndicator` bean `queryEngine` is registered in the context, you can expose a dedicated monitoring group:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        query-path:
          include: queryEngine
~~~

Verify contributor IDs and Spring Boot version; this name is not built in by default. Never run heavy Query/Index synthetic tests in liveness.

### 20.2. Readiness Does Not Replace Request-Level Resilience

Probes run periodically; a vBucket can fail between probes or only one Query endpoint may fail. Controllers/services still need deadlines, error mapping, cancellation, and idempotency.

## 21. Kubernetes Probes and Restart Storms

Example Deployment when Actuator shares the main application HTTP port:

~~~yaml
containers:
  - name: orders-api
    image: registry.example.invalid/orders-api:TAG
    ports:
      - containerPort: 8080

    startupProbe:
      httpGet:
        path: /actuator/health/liveness
        port: 8080
      periodSeconds: 2
      timeoutSeconds: 2
      failureThreshold: 30

    livenessProbe:
      httpGet:
        path: /actuator/health/liveness
        port: 8080
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3

    readinessProbe:
      httpGet:
        path: /actuator/health/readiness
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3
~~~

Values are illustrative only and must fit workload/SLOs.

- `startupProbe` gives the app time to initialize.
- `livenessProbe` triggers container restarts when the process is truly unhealthy.
- `readinessProbe` controls Service endpoints / traffic admission.

### 21.1. Losing Couchbase Does Not Necessarily Require Restarting the JVM

Restarting every pod at once triggers a wave of reconnect/TLS/bootstrap requests just as the cluster is trying to recover. When the SDK can refresh configuration and reconnect, keep liveness independent of dependencies and alert separately on the outage.

### 21.2. Probe Health on the Right Port

A separate management port can remain UP while the main HTTP port is stuck or broken. Use additional health endpoints on the main serving port where appropriate and supported by your Spring Boot version; never treat management-only status as proof all business APIs work.

### 21.3. Graceful Shutdown and In-Flight Requests

During rollouts/scale-downs, traffic draining, graceful shutdown, and termination grace periods cut down mid-flight aborted requests. Still, sudden failovers/network partitions can sever a write right at ACK time, so correctness policies remain mandatory.

## 22. Circuit Breakers, Bulkheads, and Rate Limiting Per Capability

Define capabilities individually:

~~~text
orders.kv.read
orders.kv.write
orders.list.sqlpp
products.search
reports.analytics
~~~

If the Query Service fails, the `orders.list.sqlpp` breaker can open while the KV detail route keeps running. A single monolithic “Couchbase” breaker paralyzes healthy features when one subsystem fails.

### 22.1. Do Not Count Every 404/409 as a Dependency Failure

Missing Order keys or optimistic lock conflicts can be valid business outcomes. Breakers/alerts should distinguish **timeout/unavailable/permission** from **not-found/conflict/validation** per contract. Unit-test the classifier.

### 22.2. Bulkheads and Queue Budgets

A concurrency limit for SQL++ reports prevents reports from starving the entire service, yet once permits are exhausted there must be a wait timeout or rejection policy. Never queue unboundedly, as queue wait plus SDK timeout blows through the HTTP budget.

### 22.3. Lightweight Half-Open Probes

When testing whether to close a breaker after an outage, never let every pod fire `REQUEST_PLUS` SQL++ sorting millions of rows. Use bounded, read-only/short-deadline checks, then watch real error rates and p99.

### 22.4. Breakers Do Not Guarantee Exactly-Once

Breakers block new calls; they cannot tell whether a timed-out mutation already committed. The domain still needs stable operation IDs, command fingerprints, state machines, and reconciliation.

## 23. Reactive Spring Data on Flaky Networks

With `ReactiveCouchbaseRepository`/`ReactiveCouchbaseTemplate`, a `Mono`/`Flux` typically runs I/O upon subscription. A retry pattern **strictly for read-only KV**, with a custom classifier per SDK version:

~~~java
import java.time.Duration;

import com.couchbase.client.java.ReactiveCollection;
import com.couchbase.client.java.kv.GetResult;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public final class ReactiveOrderRead {
    private final ReactiveCollection orders;
    private final ReadFailureClassifier classifier;

    public ReactiveOrderRead(
            ReactiveCollection orders,
            ReadFailureClassifier classifier) {
        this.orders = orders;
        this.classifier = classifier;
    }

    public Mono<GetResult> get(String id) {
        return orders.get(id)
                .retryWhen(
                    Retry.backoff(2, Duration.ofMillis(50))
                        .maxBackoff(Duration.ofMillis(300))
                        .jitter(0.5)
                        .filter(classifier::isRetriableReadFailure));
    }
}

// ReadFailureClassifier is an application abstraction:
// implement and unit-test against the real exception taxonomy.
~~~

**Do not apply this pattern as-is to writes/transactions.** It must also respect HTTP/SDK budgets; the SDK may already retry some failures before Reactor sees the exception.

### 23.1. Never Block the WebFlux Event Loop

~~~java
// Anti-pattern:
var result = reactiveOrders.get(id).block();
~~~

When a dependency slows down, blocking the event loop ruins HTTP p99 and can trigger false liveness timeouts. Use reactive chains, timeouts/backpressure, and proper cancellation handling.

### 23.2. Cancellation Does Not Automatically Mean Rollback

The client closing HTTP or canceling a `Mono` does not guarantee a server-side mutation is aborted before being applied. For writes, outcome verification and idempotency are still needed.

### 23.3. Timers Before vs. After Retries Mean Different Things

A Timer inside `retryWhen` measures individual attempts; an outer Timer measures the logical call including backoff/retries. Label clearly so one HTTP request does not appear as multiple business requests on dashboards.

## 24. Diagnosing Network Partitions Layer by Layer

One pod timing out does not mean the whole cluster failed over. Investigate:

1. DNS resolution from **the exact failing pod**.
2. TCP/TLS reachability to SDK-discovered endpoints, not just seeds.
3. Firewalls, `NetworkPolicy`, NAT/alternate addresses, and service mesh.
4. Certificate trust, hostname/SAN, secret rotation, and identity.
5. SDK `ping`/`diagnostics` comparing the failing pod vs. a healthy pod.
6. Node/zone routing, packet loss/latency, and endpoint statuses.
7. CPU/GC, thread starvation, and application admission queues.
8. RBAC permissions on the exact bucket/scope/collection and operations.
9. Query vs. KV service types and different namespace/index states.
10. Server cluster events/status from authorized management tools.

### 24.1. Reachable Seeds Do Not Mean Cluster Endpoints Are Reachable

The SDK may receive topology with node addresses different from the seed; under NAT/Kubernetes, advertised addresses may be unroutable from pods. Test the real **app → endpoints** path, not just seed DNS.

### 24.2. TLS, Authentication, and Authorization Differ

TLS handshake failures, invalid passwords/tokens, and permission denied sit at different layers. Never raise retries or index quotas to fix a certificate SAN mismatch or a missing `SELECT` role.

### 24.3. Never Expose Raw Diagnostics Publicly

Hosts/IPs, certificate details, connection strings, and Query parameters belong in operator logs/diagnostics protected by RBAC, auditing, and retention. End-user HTTP responses only need a safe error code and request ID.

## 25. XDCR / Multi-Cluster: Regional Failover Differs from Node Failover

~~~mermaid
flowchart LR
    W["Writer region A"] --> A[("Cluster A")]
    A --> XD["XDCR replication"]
    XD --> B[("Cluster B")]
    R["Reader after regional failover"] --> B
~~~

**Clearly separate:**

- vBucket/Data node failover **within one cluster**.
- Shifting application traffic to **another cluster**, usually requiring DNS/config/routing/orchestration; the SDK refreshing A's topology never swaps Cluster A for Cluster B automatically.
- Replication status, backlog, target freshness, and conflict resolution.
- Cross-region read-after-write and multi-writer idempotency.
- Query/GSI consistency **on the target cluster**, never inferred from the source cluster.

### 25.1. RTO and RPO

**RTO** is the Recovery Time Objective for restoring service; **RPO** is the acceptable data loss/lag window. Neither is guaranteed automatically by Cluster A's durability config or `REQUEST_PLUS` on A. Dedicated architecture, monitoring, and DR drills are required.

### 25.2. Preventing Duplicate Orders Across Regions

If two clusters briefly process the same idempotency key before replicating, two independent states can arise. You need multi-region identity, write ownership, reconciliation, and conflict resolution policies—never assume XDCR acts as a global transaction.

## 26. Observing Failure Onset, State Transitions, and Recovery

A useful dashboard during failover/rebalance needs more than “Couchbase UP”. It must answer **which path failed, on which node/pod, for how long, and whether it has truly recovered**.

| Observation Layer | Signals Needed | Meaning |
| --- | --- | --- |
| **HTTP/user impact** | Request rate, 5xx, p95/p99, client retries | How users are impacted |
| **Spring application** | Logical commands, in-flight, admission wait/rejected | Overload or retry amplification? |
| **KV SDK** | Get/insert/replace latency, timeouts, ambiguous outcomes | Data path and write correctness |
| **SQL++ SDK** | Query duration/errors, client context ID | Query path and correlation |
| **SDK endpoints** | Ping/diagnostics by service and pod | Topology/reachability recovery |
| **Data Service** | Node/vBucket state, KV latency, failover events | Ownership/replica health |
| **Query Service** | Active/queued, errors, CPU/memory, slow requests | SQL++ recovery |
| **Index Service** | Named GSI state, mutation backlog, scan latency | Index availability/freshness |
| **Kubernetes/network** | Pod restarts, readiness transitions, DNS/TLS errors | Pod-local vs. shared outage |
| **Business correctness** | Duplicate prevention, pending commands, reconciliation | No lost or duplicated Orders |

Exact meter/field names depend on Couchbase Server, SDK, Micrometer, and monitoring stack versions; **never assume** a time-series name exists in every deployment.

### 26.1. Recording Timestamps with Correlation and UTC Anchors

An application-defined event log:

~~~text
timestamp=2026-11-25T10:05:07Z
traceId=...
route=POST /orders
logicalCommand=opaque-id
db.service=kv
db.operation=insert
db.outcome=ambiguous_timeout
elapsedMs=1400
pod=orders-api-a
~~~

Never log `customerId`, payment tokens, Order JSON, or private topology to public channels. Keep this ID in logs/traces with proper retention and access control, **not as a metric label**.

### 26.2. Separate Request Attempts from Logical Business Operations

During an outage, one logical create command can produce multiple attempts across SDK, service, and gateway retries. Dashboards should separate `operations_requested`, `attempts`, `committed/verified`, `ambiguous_pending`, `deduplicated`, and `rejected` per policy. Never count raw attempts as actual Orders created.

### 26.3. “Recovered” Has Multiple Criteria

- Network/SDK can reach endpoints again.
- KV gets and mutations complete within deadlines.
- SQL++/Index Service for named indexes are serving again.
- GSI freshness meets SLOs.
- Pending write/transaction outcomes are reconciled.
- 5xx, retry rates, and p99 return to target.
- No ongoing queue/pod flapping from probes or reconnect storms.

A green cluster UI does not replace verifying these functional SLOs.

## 27. Incident A: Failover While an Order Is Being Created

**Hypothetical scenario:**

~~~text
09:00:00  Client sends POST /orders with idempotencyKey=A1
09:00:01  API derives a stable document key from A1
09:00:02  SDK sends KV insert
09:00:03  Network/owner interrupted before client gets ACK
09:00:04  API records ambiguous outcome, creates no new ID
09:00:07  Cluster/SDK begins recovering KV path
09:00:10  Client checks status or retries with A1
~~~

**Investigation and handling steps:**

1. Check account, collection, permissions, durable write options, and actual SDK timeout type.
2. Record command fingerprint + idempotency key without logging raw payloads.
3. On an unclear write outcome, never assert the Order does not exist.
4. Once KV path is usable, read back **the exact document key**.
5. If the document exists and fingerprint matches, verify business state and return the corresponding status.
6. If the document does not exist, consider retrying insert with **the same key** per policy; avoid generating a new ID.
7. If the document exists with a different fingerprint, return conflict and investigate key collision/reuse.
8. Cross-check Inventory, Payment, or downstream events via transaction/outbox/reconciliation.
9. Monitor failover events, SDK endpoint recovery, ambiguous write rate, and deduplicated command counts.
10. Verify user-visible outcomes, not just the absence of exceptions.

**Correctness criterion:** One command never silently creates two Orders, and the system never confirms payment without corresponding business evidence.

### 27.1. What If the Client Disconnects While the Outcome Is Unknown?

The application needs a status-query API by stable operation ID, or a background reconciliation workflow built **inside the application itself**, rather than relying on endless SDK retries. Operations should track pending counts and age distributions to catch stuck commands.

### 27.2. Replica Promotion and Latest Data

Do not assume documents enjoy identical protection under every durability/replica topology. Cross-check write durability settings, replica counts, and cluster events to assess data-loss risk under your chosen contract.

## 28. Incident B: Rebalance Drives Up SQL++ p99

**Hypothetical scenario:**

~~~text
10:00  Planned rebalance starts
10:04  Data/Index network and disk I/O increase
10:06  Query p99 rises, some requests time out
10:08  Index mutation backlog grows
10:09  REQUEST_PLUS queries wait longer
10:11  KV get stays near baseline latency
10:20  Rebalance finishes
10:24  Query p99 and backlog gradually drop
~~~

A Query timeout inside this window **is not enough to declare the entire cluster down**.

Steps:

1. Capture the rebalance timeline and which nodes/services/indexes are involved.
2. Compare Index Service updates/s, scans/s, memory, disk I/O, and named-index states.
3. Compare Query Service CPU/memory, queued/active counts, errors, and request profiles if available.
4. Verify `EXPLAIN` on real SQL++ to see whether plans changed.
5. Separate `REQUEST_PLUS` consistency waits from sort/fetch/query queues.
6. Inspect client retries/timeout budgets and API admission waiting.
7. Consider throttling non-critical reports during the maintenance window per policy.
8. Measure **how long after rebalance finishes** it takes for backlogs and SLOs to return to baseline.

**Do not remediate blindly** by switching everything to `NOT_BOUNDED`, raising every timeout, or building new indexes while the cluster is already under pressure. Decisions must preserve business freshness and remain reversible.

### 28.1. Managing Expectations During Maintenance

Even a planned rebalance needs a capacity/performance budget and communication channel. If an API tier has strict SLOs, test rebalance tolerance in a lab with matching topology and choose maintenance windows/traffic policies beforehand.

## 29. Incident C: Only One Pod Loses Connectivity After a Topology Change

**Hypothetical situation:**

~~~text
Pod orders-a  KV get OK, SQL++ OK
Pod orders-b  KV get timeout, SQL++ possibly OK
Pod orders-c  KV get OK, SQL++ OK
Cluster UI    nodes healthy / rebalance done
~~~

You cannot conclude Data Service is down cluster-wide simply because `orders-b` is timing out.

**Cause tree to inspect:**

- Is pod B on a node/zone with different routing?
- Does DNS seed resolution, service discovery, or SDK endpoint view differ?
- Are some discovered Data endpoints unroutable from B?
- Does pod B have different `NetworkPolicy`/egress rules, mesh sidecars, or NAT?
- Are B's TLS truststore/certificates/secrets broken or out of sync?
- Did pod B instantiate multiple SDK `Cluster` beans or get stuck bootstrapping?
- Is JVM B suffering starvation/GC or a blocked event loop?
- Is one specific vBucket owner unreachable from B?
- Did B's application cache/retry config diverge in an image/config rollout?

### 29.1. Controlled Verification

From **pod B** (or an authorized debug pod in the same network context), check DNS and TCP/TLS to **the exact service endpoints**. Then run SDK `ping`/`diagnostics` and a read-only KV operation on the right collection. Do not test only the seed hostname.

### 29.2. Impact and Recovery

Marking B NotReady makes sense if it can no longer meet the traffic contract, whereas a liveness restart may only worsen things if the network path has not changed. Fixing the `NetworkPolicy`/route/secret/config addresses root cause; re-measure **specifically on pod B**, not only cluster aggregates.

## 30. Unit Tests for Retries, Idempotency, and Error Classification

Tests that do not require a real Couchbase cluster can use fake gateways to simulate failure sequences without harming a cluster.

| Case | Behavior to Verify |
| --- | --- |
| Read-only KV hits one transient timeout | Bounded retry per classifier, preserving same logical request |
| KV read returns valid not-found | No pointless retry; returns 404/domain outcome |
| Backend permission denied | No infinite retry; error/alert classified properly |
| Create Order hits ambiguous write | No new key generated; preserves uncertain status |
| Retry create with same key and existing document | Verify fingerprint/state; no duplicate created |
| Same key but different payload fingerprint | Report conflict instead of treating as idempotent success |
| CAS mismatch | Re-read and check business preconditions before retrying |
| Transaction callback re-executed | No non-idempotent payment/email calls inside callback |
| Query/Index outage while KV healthy | Query circuit breaker does not block healthy KV routes |
| Breaker open | Reject/fallback appropriately without hammering SDK |
| Reactive cancellation | Do not log write as definitely uncommitted |
| Retry attempts exceed budget | Fail boundedly without holding requests forever |

### 30.1. JUnit Sample with Failure Classifier Fake

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class RetryPolicyContractTest {

    private final RetryDecisionPolicy policy =
            new RetryDecisionPolicy();

    @Test
    void readOnlyTransientFailureMayRetryWithBudget() {
        assertTrue(policy.shouldRetry(
                "kv_get",
                FailureCategory.TRANSIENT_UNAVAILABLE,
                1,
                true));
    }

    @Test
    void permissionFailureMustNotRetry() {
        assertFalse(policy.shouldRetry(
                "kv_get",
                FailureCategory.PERMISSION_DENIED,
                1,
                true));
    }

    @Test
    void ambiguousNonIdempotentWriteMustNotRetryBlindly() {
        assertFalse(policy.shouldRetry(
                "create_order",
                FailureCategory.AMBIGUOUS_OUTCOME,
                1,
                false));
    }
}

// RetryDecisionPolicy / FailureCategory are application
// abstractions to implement; example illustrates a contract test.
~~~

The goal is proving **application policy**, not assuming the SDK ships those exact enums/classes. Tests should add deadline/attempt caps and state-verification logic, not merely one boolean.

### 30.2. Test That Logs and Metrics Never Leak PII

Use fake customer/email samples and assert that logs/tags contain no raw values. Measure `retry_attempts`, `ambiguous_pending`, and `deduplicated_commands` with finite service/operation/outcome labels—never use `idempotencyKey` as a Prometheus label.

## 31. Controlled Integration/Fault Tests on a Lab Cluster

On an **authorized test cluster** with node/replica counts and service placement close to production, structure phases:

1. Baseline: healthy KV read/write and SQL++ queries on an online GSI.
2. Warm up SDK/Java app; record baseline p95/p99 and errors.
3. Create an Order with a fixed key/isolated fixture and verify state.
4. Start a rebalance **in the lab** while running a bounded workload.
5. Observe SDK endpoint reports, KV errors, Query p99, and Index backlog.
6. Test disconnecting **one lab client/pod**, distinct from node failover.
7. Test lab node failover when the cluster has sufficient replicas and a rollback plan.
8. In write-ambiguity tests, verify the system creates no duplicates under the same key.
9. In transaction tests, verify callbacks execute no external side effects.
10. Post-recovery, check query freshness, outstanding operations, and latency.
11. Collect needed metadata, clean up fixtures, and restore topology.
12. Report measured RTO/RPO and experiment limitations.

### 31.1. Pre-Test Expectations Table

| Test | What to Record | Must Not Assume |
| --- | --- | --- |
| Data node lost in lab | KV routing recovery/errors/latency | Every write survived without checking durability |
| Rebalance | Tail latency, Index backlog, recovery time | Zero latency impact |
| Client network partition | SDK config/endpoint errors on one pod | Cluster definitely failed over |
| Query Service unavailable | SQL++ failure, KV may remain OK | All services are dead |
| GSI rebuild/lag | Query plan/freshness/`REQUEST_PLUS` wait | Query Engine `SELECT RAW 1` fails |
| Lost commit response | Unknown transaction outcome handling | Exception guarantees rollback |
| Full outage | Circuit breaker/bulkhead/load shedding | Infinite retries bring recovery |

### 31.2. Never Inject Faults in Production

Cutting networks, rebalancing, failing over, killing nodes, shrinking disks, or altering `NetworkPolicy` can impact data availability and correctness. Run them only in a lab with authorization, a plan, and rollback. Never trigger destructive operations just to inspect metrics.

### 31.3. Never Assert Fixed Recovery Times

A test doing `Thread.sleep(500)` and asserting recovery will be flaky/unrealistic. Use bounded eventual assertions aligned with test budgets, log actual elapsed times, and investigate failures exceeding limits; cluster size, workload, and topology all change recovery behavior.

## 32. On-Call Runbook: From Symptom to Recovery

~~~mermaid
flowchart TD
    A["Orders API sees timeouts/5xx"] --> B{"KV, Query, or multiple services?"}
    B --> K["KV: key/vBucket, active owner, SDK endpoints"]
    B --> Q["SQL++: Query engine, GSI, consistency"]
    B --> M["Multiple services: network, auth, topology"]
    K --> C{"Write outcome ambiguous?"}
    C -->|Yes| V["Keep key, verify state, reconcile"]
    C -->|No| D["Check timeout/retry/failure classification"]
    Q --> D
    M --> D
    V --> E["Inspect failover/rebalance timeline"]
    D --> E
    E --> F["Measure latency/errors/backlog and fix root cause"]
    F --> G["Verify SLOs + business correctness"]
~~~

**Execution sequence:**

1. Establish timeframe, routes, error rate, p95/p99, and pod/node/service blast radius.
2. Categorize KV read, KV mutation, SQL++/GSI, transaction, Search/Analytics.
3. Cross-check failover/rebalance events, SDK topology/endpoint diagnostics, and network/DNS/TLS/RBAC.
4. For KV, check vBucket owner/reachability and run a read-only check on the exact collection.
5. For write timeouts, determine ambiguous vs. unambiguous from SDK/error context—**never assume it did not write**.
6. Isolate the logical command/idempotency key; avoid creating a new ID or re-triggering side effects.
7. For SQL++, test minimal Query Engine, real query, and `EXPLAIN`; check Index online/backlog state.
8. Measure Query/Index CPU, memory, disk I/O, Query queue, and Index mutation backlog separately.
9. Inspect timeout budgets, retry amplification, app waiting/breakers/half-open probes.
10. If only one pod fails, check network paths and secrets/config on that specific pod.
11. If many pods fail due to a shared dependency, avoid mass restarts as the default fix.
12. Remediate root cause: routing, certs, RBAC, capacity, index plans, resource pressure.
13. Throttle load/retries per policy if needed while preserving consistency and durability contracts.
14. Post-recovery, verify pending commands, duplicates, transaction outcomes, and user-visible state.
15. Re-measure KV/SQL++ p95/p99, error rates, SDK retry rates, Index freshness, and readiness.
16. Disable temporary debug/profiling and archive a postmortem with redacted fields.

### 32.1. When to Escalate

Escalate to DBAs/cluster operators to verify failover state, replica topology, GSI rebuilds, resource quotas, or inaccessible data. Escalate to network/SRE when errors hit a single zone/pod/route. Escalate to application owners when idempotency, duplicate payments, CAS state machines, or external side effects are at risk.

### 32.2. Distinguish Mitigation from Root-Cause Fix

Lowering report concurrency may help the Query Service recover temporarily, yet does not fix a missing index or storage quota. Raising timeouts can cut errors under reasonable workloads, yet cannot fix broken RBAC or TLS hostnames. Clearly separate temporary mitigation from long-term action items.

## 33. Operational Misconceptions to Avoid

1. “Having replicas means writes can never be lost.” — Depends on durability, placement, ACK, and failure mode.
2. “Network timeout means the server didn't write.” — The ACK may be lost after commit.
3. “Retrying POST with a new UUID is always safe.” — Can create duplicate Orders.
4. “CAS conflict is a connectivity error.” — Usually optimistic concurrency contention.
5. “Infinite retries speed up failover.” — Can trigger a retry storm.
6. “The SDK retries automatically, so the app needs no deadline.” — Still need HTTP budgets and domain error handling.
7. “Transaction callbacks run strictly once.” — They may replay; avoid external side effects.
8. “An SDK transaction exception guarantees rollback.” — Certain commit outcomes require verification.
9. “KV UP means SQL++/GSI are also UP.” — Different service paths.
10. “Online index means Queries see new mutations immediately.” — Backlogs can exist.
11. “`REQUEST_PLUS` is slow, so switch to `NOT_BOUNDED` unconditionally.” — Can violate freshness.
12. “Intra-cluster failover means switching to Region B.” — XDCR/multi-cluster needs dedicated routing/DR.
13. “Seed host ping passing proves every discovered endpoint is reachable.” — Insufficient.
14. “One pod timing out means the cluster is dead.” — Could be a `NetworkPolicy`/secret/zone issue.
15. “Liveness must go DOWN whenever the database errors.” — Restart storms worsen outages.
16. “Putting every dependency into readiness is always right.” — Can make all pods go NotReady.
17. “Breakers guarantee exactly-once.” — Still need idempotency/reconciliation.
18. “404 due to TTL is a database outage.” — May be expected expiration.
19. “Health `UP` means data is fresh enough.” — Freshness has its own SLO.
20. “Raising permits always boosts throughput.” — When the server is saturated, it can worsen p99.
21. “Cutting production networks is a routine test.” — Risks data and availability.
22. “Query Engine `SELECT RAW 1` passing means the named GSI is online.” — That query uses no GSI.
23. “A 1-node test environment proves HA.” — Lacks equivalent topology.
24. “Rebalance finishing means all pending requests are reconciled.” — Track domain state explicitly.
25. “No exceptions seen means all orders are accurate.” — Duplicates or missing side effects may exist.
26. “It's fine to expose raw SDK diagnostics on public APIs.” — Leaks topology/credentials.
27. “Reactive cancel means the server stopped the write.” — Not guaranteed.
28. “HTTP 202 can hide an uncertain mutation.” — Only use when durable accepted state exists.

## 34. Case Exercises

### A. `POST /orders` Times Out During Failover

The client retries with a new UUID and sees two orders.

**Solution guide:** Use a stable idempotency key, insert under a unique key, verify the fingerprint, and handle ambiguous outcomes. Design a status-lookup/reconciliation endpoint for logical commands.

### B. Rebalance Pushes Up SQL++ p99 While KV Stays Fast

**Solution guide:** Inspect Query/Index capacity, named GSI states, Index mutation backlog, `EXPLAIN`, and consistency waits. Never declare the whole cluster DOWN.

### C. Pod A Connects Fine, Pod B Times Out After a Topology Change

**Solution guide:** Compare DNS/TLS, discovered endpoints, `NetworkPolicy`/zones, alternate addresses, and SDK diagnostics per pod.

### D. CAS Conflict After a Retry

A `PAID` update may have succeeded while the caller missed the ACK; the retry hits a CAS mismatch.

**Solution guide:** Re-read state by key and verify command/state rather than assuming every conflict is another writer or bypassing CAS to overwrite.

### E. `REQUEST_PLUS` Queries Time Out After a Large Write Burst

**Solution guide:** Measure GSI update backlog/Index Service pressure, freshness SLOs, and query latency. Do not downgrade consistency if the API requires read-after-write.

### F. Liveness Restarts Every Pod When a Data Node Goes Offline

**Solution guide:** Decouple process liveness from database dependencies; govern readiness/alerts by traffic contracts and avoid reconnect storms.

### G. Transaction Callback Calls the Payment Gateway

A failover causes the callback to replay.

**Solution guide:** Move side effects to a post-commit state machine/outbox with verification and idempotency on the payment provider.

### H. Query Breaker Opens While KV Remains Healthy

**Solution guide:** Scope breakers per capability; a Query outage should not block healthy KV detail routes.

### I. Client Cancels a Reactive HTTP Request

**Solution guide:** Never assume `Mono` cancellation rolls back a KV write; if the mutation was already dispatched, handle idempotency/reconciliation.

### J. Cross-Region Switch to Cluster B Sees Stale Data

**Solution guide:** XDCR freshness/RPO, conflict policies, and routing to Cluster B are separate DR concerns; `REQUEST_PLUS` on A does not make B catch up.

## 35. Pre-Production Checklist

- [ ] Every use case has a dependency map for KV, Query, Index, Search, and other services as needed?
- [ ] Team distinguishes failover, rebalance, client network partitions, and service outages?
- [ ] SDK `Cluster`/`Bucket`/`Collection` beans are reused rather than reconnected per request?
- [ ] Seed DNS, discovered endpoints, TLS, and alternate addresses are verified?
- [ ] Replica/vBucket placement and failover policies are understood for the actual topology?
- [ ] KV read not-found/TTL separated from timeouts/unavailability?
- [ ] Ambiguous write outcomes have explicit state and reconciliation, avoiding fake successes/failures?
- [ ] Order creation has a stable idempotency key, fingerprint, and collision handling?
- [ ] Client retries reuse the exact same key instead of generating new UUIDs?
- [ ] CAS/`@Version` and business state machines prevent lost updates?
- [ ] Durability levels and backup/replica contracts documented per version/topology?
- [ ] Transaction callbacks perform no non-idempotent external side effects?
- [ ] Unknown transaction commit outcomes handled in domain logic?
- [ ] Query/Index availability and Index freshness monitored separately?
- [ ] `NOT_BOUNDED`, `REQUEST_PLUS`, and mutation-based consistency aligned with SLOs?
- [ ] Heavy `REQUEST_PLUS` SQL++ queries excluded from readiness probes?
- [ ] HTTP/SDK/retry/queue timeout budgets summed as one end-to-end budget?
- [ ] Retry classifiers exclude permissions/validation/not-found and use backoff+jitter?
- [ ] Aware that SDK retries and application retries can stack?
- [ ] Circuit breakers/bulkheads/rate limits scoped per vital capability?
- [ ] Half-open probes bounded in concurrency and timeout?
- [ ] Liveness independent of shared Couchbase outages?
- [ ] Readiness contracts avoid accidental all-pods-NotReady cascades?
- [ ] Kubernetes probes target the right serving port with startup and graceful shutdown configured?
- [ ] Reactive code never calls `block()` on the event loop and tracks cancellations separately?
- [ ] Reactive cancellation is never treated as a write rollback?
- [ ] SDK ping/diagnostics interpreted per service/endpoint and never exposed raw publicly?
- [ ] Metrics track p95/p99, timeouts, ambiguous writes, retries, in-flight/queues, and readiness?
- [ ] GSI mutation backlog and Index state tracked after failover/rebalance?
- [ ] Monitoring excludes document IDs and idempotency keys from metric labels?
- [ ] Multi-cluster XDCR/region switches have RTO/RPO and conflict/idempotency plans?
- [ ] Fault-injection tests run strictly in authorized labs with rollback plans?
- [ ] Tests verify no-duplicates, CAS, transactions, and rollback/unknown outcomes?
- [ ] Post-recovery checks verify pending commands, HTTP SLOs, and data freshness?
- [ ] Runbooks coordinate SRE/DBA/application teams with security redaction?

## 36. Conclusion

**Failover, rebalance, and network disruptions do not produce one uniform behavior across all Spring Data Couchbase operations.** KV reads can recover once the SDK refreshes topology, while some writes remain in an uncertain outcome state. Query/Index and GSIs may still lag or run slowly after KV returns to normal. Transactions and reactive code must still respect timeout, retry, and cancellation semantics.

In **SPRING_DATA_COUCHBASE**, the key is not just auto-reconnecting, but **preserving business invariants when you cannot immediately tell whether an operation happened**: stable idempotency keys, CAS/`@Version`, sensible durability, transaction callbacks free of non-idempotent side effects, budgeted retries with backoff/jitter, and reconciliation for uncertain outcomes. Keep liveness for the process, readiness for traffic contracts, circuit breakers per capability, and observability across KV, Query, Index, networking, and business state.

A well-operated system is only considered recovered once **serving availability, latency, data freshness, and the correctness of in-flight Orders** are all verified — not merely when node statuses or health checks turn green again.
