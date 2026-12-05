# MutationState and Mutation-Based Consistency at the Java SDK Layer

## 1. The Problem: Document Written, Yet Field Query Does Not See It

In a **Spring Data Couchbase** application, a very common business flow is:

1. Write an Order document via Key–Value (KV).
2. Immediately afterward, run a SQL++ query to find Orders by `customerId`.
3. Return the latest list to the user.

The KV command can be acknowledged as successful while the **Global Secondary Index (GSI)** serving SQL++ is still processing the change. If the query runs with default scan consistency that does not force the index to catch up, the list may temporarily miss the newly created Order.

The Couchbase Java SDK provides **`MutationState`** to express a more specific requirement: *"Before scanning the index, ensure the index has processed at least the mutations whose watermarks I supply."* Instead of forcing the query to wait for every change prior to the query like `REQUEST_PLUS` does, the application can require the query to be consistent with **known write results**.

This lesson belongs to the **Consistency** chapter in the **SPRING_DATA_COUCHBASE** module. After this lesson, you should be able to:

- Distinguish a **mutation**, **mutation token**, **MutationState**, and **scan consistency**.
- Understand the meaning of the `AT_PLUS`/`consistentWith` mechanism when querying SQL++ via an index.
- Write the SDK flow: KV mutation → `MutationResult` → `MutationState` → query `consistentWith(state)`.
- Combine watermarks from multiple write operations within the proper scope and handle cases where no token is present.
- Compare `NOT_BOUNDED`, `REQUEST_PLUS`, and mutation-based consistency across practical cases.
- Coordinate the Java SDK alongside Repository, `CouchbaseTemplate`, and reactive APIs without mixing up mapping contracts.
- Design integration tests, observe latency, timeouts, and fallback mechanisms.
- Distinguish index freshness issues from CAS, durability, TTL, transactions, Search consistency, and idempotency.

**Key point:** `MutationState` is a set of watermarks for *progress of observed mutations*, not a historical snapshot, not a transaction, and not a document-locking mechanism.

## 2. Running Example Frame: Creating Two Orders Then Opening History

Suppose the application has:

~~~text
Bucket: shop
Scope: sales
Collection: orders

Order A:
  document ID = order::o-1001
  customerId  = c-1001
  status      = CREATED

Order B:
  document ID = order::o-1002
  customerId  = c-1001
  status      = CREATED
~~~

JSON body of each Order:

~~~json
{
  "customerId": "c-1001",
  "status": "CREATED",
  "createdAt": "2026-11-25T08:00:00Z",
  "totalVnd": 250000
}
~~~

The history screen queries by `customerId`:

~~~sql
SELECT META(o).id AS documentId,
       o.customerId, o.status, o.createdAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

Because not all Order IDs are known beforehand, the query must search by field and typically depends on a secondary index. A starter index:

~~~sql
CREATE INDEX ix_orders_customer_created
ON `shop`.`sales`.`orders`(customerId, createdAt DESC);
~~~

If the application just wrote **A and B**, it does not necessarily need the index to catch up with mutations from every other request across the cluster. It needs to know the index has passed **specifically the mutations for A and B** before querying, provided both documents still match `WHERE` and `LIMIT`.

~~~mermaid
flowchart TD
    A["SDK KV insert Order A"] --> TA["MutationResult A"]
    B["SDK KV insert Order B"] --> TB["MutationResult B"]
    TA --> MS["MutationState containing bounds A and B"]
    TB --> MS
    MS --> QUERY["SQL++ query with consistentWith(state)"]
    QUERY --> INDEX[("Index Service catches up to requested bounds")]
    INDEX --> ROWS["History results from sufficiently fresh data"]
~~~

The diagram depicts the **mutation-based consistency goal**, not a guarantee of row order or that results must contain every document: the query still applies filters, limits, permissions, and reflects any concurrent mutations.

## 3. Distinguishing Source Data, Indexes, and Mutation Watermarks

### 3.1. Source data in the Data Service

A document lives in a bucket/scope/collection with a metadata key. Example:

~~~text
shop.sales.orders
  key: order::o-1001
  body:
    customerId: c-1001
    status: CREATED
~~~

Operations `collection.insert`, `upsert`, `replace`, or `remove` alter source data under their respective semantics. After the SDK receives mutation acknowledgment, KV reads by ID on the active path of the same keyspace do not need a secondary index to locate the document.

### 3.2. Secondary index in the Index Service

An index on `customerId` maintains a lookup structure for matching documents. The Index Service processes changes streamed from source data; at any instant, the index may **lag behind the latest mutation**.

### 3.3. A mutation token is a watermark

Couchbase partitions data into partitions/vBuckets. A mutation token received by the SDK describes the progress position of a change for the relevant partition, containing information such as bucket, partition/vBucket ID, partition generation identifier, and sequence number.

It does **not** represent a JSON copy, carry full document contents, act as a laptop timestamp, or serve as CAS for optimistic locking checks.

### 3.4. MutationState collects watermarks to wait for

`MutationState` is an SDK structure used to carry tokens corresponding to the mutations a query requires to be reflected in the index. A `consistentWith(state)` query translates this intent into a mutation-based scan consistency requirement (commonly described as `AT_PLUS`).

**Important:** do not interpret carrying multiple tokens as "waiting for the index to scan all partitions up to one global sequence number". Mutation watermarks are partition-dependent; each token must be understood in the context of its partition/vBucket lineage and keyspace as supported by the SDK/Server.

## 4. Three Events Occurring at Different Times

An illustrative timeline:

~~~text
T0: Client sends upsert Order A
T1: Data Service acknowledges mutation A
T2: SDK receives MutationResult A (+ token if supplied)
T3: Client KV gets Order A -> sees document
T4: Index Service is still processing mutations prior to A
T5: SQL++ with NOT_BOUNDED -> may miss A
T6: Client runs SQL++ consistentWith(MutationState(A))
T7: Query Service waits for index to reach at least bound A
T8: SQL++ scans and returns results per current state/query plan
~~~

Do not treat T4–T8 as fixed intervals. In a low-load environment, the index may already have caught up with A by T2. When the Index Service has a backlog, `consistentWith` can cause the query to **wait a long time or time out**.

A query missing Order A can have many causes besides index lag: the document was deleted, `WHERE` did not match, `LIMIT` excluded A, wrong scope/collection, tenant permissions excluded A, or the query actually chose another index. Waiting for a fresher index **does not fix business logic or query plan bugs**.

## 5. MutationResult and mutationToken() in the Couchbase Java SDK

In Java SDK 3.x, many KV mutations return a `MutationResult`. The result can provide an **optional mutation token**; because it is optional, applications must not assume a token always exists under every circumstance.

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.MutationResult;
import com.couchbase.client.java.json.JsonObject;

public class OrderWriteGateway {
    private final Collection collection;

    public OrderWriteGateway(Collection collection) {
        this.collection = collection;
    }

    public MutationResult insertNew(
            String id, String customerId) {

        JsonObject body = JsonObject.create()
                .put("customerId", customerId)
                .put("status", "CREATED");

        return collection.insert(id, body);
    }
}
~~~

When using the SDK directly, obtain the exact `Collection`:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;

Collection orders = cluster.bucket("shop")
        .scope("sales")
        .collection("orders");
~~~

**Reuse application-managed `Cluster`/`Bucket`/`Collection` instances**; do not create a new connection per request. The account must hold appropriate KV mutation and SQL++ Query permissions.

### 5.1. Checking whether a token was issued

~~~java
MutationResult mutation = orders.insert(id, body);

if (mutation.mutationToken().isPresent()) {
    // SDK received token metadata; can be used for MutationState.
} else {
    // No token: choose an intentional fallback.
}
~~~

Reasons for token availability depend on SDK, Server, options, and operation type. If no token is present, **do not fabricate** a token from ID, CAS, machine time, or an application-incremented sequence.

### 5.2. Mutation result is not synonymous with Query result

`MutationResult` is the outcome of a KV mutation. `QueryResult` is the outcome of a SQL++ query. Keeping the two types distinct avoids designing a `save` method that secretly queries all history just to produce a return value.

## 6. Standard Flow: From MutationResult to MutationState to consistentWith

The core Java SDK usage builds a `MutationState` from a mutation result and passes the state into query options.

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.MutationResult;
import com.couchbase.client.java.query.MutationState;
import com.couchbase.client.java.query.QueryResult;

public class OrderReadYourWritesGateway {
    private final Cluster cluster;
    private final Collection orders;

    public OrderReadYourWritesGateway(Cluster cluster) {
        this.cluster = cluster;
        this.orders = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");
    }

    public QueryResult createAndFind(
            String documentId, String customerId) {

        JsonObject payload = JsonObject.create()
                .put("customerId", customerId)
                .put("status", "CREATED");

        // Step 1: KV mutation is acknowledged.
        MutationResult write = orders.insert(documentId, payload);

        // Step 2: state describes the mutation just written.
        MutationState state = MutationState.from(write);

        // Step 3: SQL++ begins scanning only when the index is fresh enough.
        String sql = """
            SELECT META(o).id AS documentId, o.customerId, o.status
            FROM `shop`.`sales`.`orders` AS o
            WHERE o.customerId = $customerId
            """;

        return cluster.query(
                sql,
                queryOptions()
                        .parameters(JsonObject.create()
                                .put("customerId", customerId))
                        .consistentWith(state));
    }
}
~~~

This snippet illustrates **Java SDK 3.x APIs**; verify the `MutationState.from(MutationResult)` signature, token availability configuration, and client/server versions in use before deploying. If a token is unavailable, a production flow must execute an explicit fallback rather than treating the query as having mutation consistency.

To call with an example ID:

~~~java
QueryResult result = gateway.createAndFind(
        "order::o-1001",
        "c-1001");
~~~

**Important semantics points:**

- `insert` creates a new document; if the key already exists, handle the conflict rather than automatically switching to `upsert` to "avoid errors" without considering idempotency.
- `MutationState.from(write)` expresses the watermark of the known write.
- `consistentWith(state)` requires the Query Service/Index Service to meet that watermark before scanning, without forcing the query to return the JSON state identical to insert time.
- Query parameters are bound via `JsonObject`, never concatenated directly into SQL++ strings.
- To verify one specific newly created Order, **reading by ID or returning the saved result** can be much simpler than querying via an index.

## 7. Distinguishing AT_PLUS, REQUEST_PLUS, and NOT_BOUNDED

The three read options serve different goals:

| Policy | What must the query wait for? | Needs token from app? | Trade-off |
| --- | --- | --- | --- |
| `NOT_BOUNDED` | Does not require index to catch up to new mutations before scanning | No | Usually lowers wait time; may read unrefreshed data |
| `REQUEST_PLUS` | Waits for relevant indexes to catch up to query/request bound per server semantics | No | May wait on mutations from many sources, raising latency |
| `AT_PLUS` / `consistentWith(state)` | Waits for index to reach the bound of **known mutation tokens** | Yes | Finer control of read-your-writes; must retain state |

### 7.1. Setting NOT_BOUNDED in the SDK

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;

cluster.query(sql,
        queryOptions()
                .parameters(params)
                .scanConsistency(
                        QueryScanConsistency.NOT_BOUNDED));
~~~

### 7.2. Setting REQUEST_PLUS in the SDK

~~~java
cluster.query(sql,
        queryOptions()
                .parameters(params)
                .scanConsistency(
                        QueryScanConsistency.REQUEST_PLUS));
~~~

### 7.3. Setting AT_PLUS by mutation state

~~~java
cluster.query(sql,
        queryOptions()
                .parameters(params)
                .consistentWith(state));
~~~

Variables `sql`, `params`, and `state` in the snippets above are inputs constructed from the appropriate context.

**Do not combine** `scanConsistency(REQUEST_PLUS)` and `consistentWith(state)` on the same query options and guess precedence. Choose **one transparent policy** at the query boundary. If an application has fallback code paths, branch separately, with each branch building its corresponding `QueryOptions`.

### 7.4. Why can AT_PLUS require less waiting than REQUEST_PLUS?

If the cluster has many write streams unrelated to the current request, `REQUEST_PLUS` requires the index to reach a broader request bound. `consistentWith(state)` focuses on the partitions/mutations listed in the state. In some workloads, it **may** wait less. However, there is no guarantee `AT_PLUS` is always faster: it still depends on partitions, index lag, cluster status, query plan, and token count.

### 7.5. Do not mix policy names interchangeably

`AT_PLUS` is the conceptual/query-protocol name for mutation-vector consistency. The Java SDK usually exposes the more ergonomic **`QueryOptions.consistentWith(MutationState)`**, rather than manually passing a string `"AT_PLUS"` with a custom-built token.

## 8. Aggregating Multiple Mutations: Two Orders in One Flow

Suppose a request creates Order A and Order B and then queries a list containing both. A token describing only mutation A **does not automatically** guarantee the query sees mutation B.

Diagram:

~~~mermaid
sequenceDiagram
    participant S as Order Service
    participant KV as Data Service
    participant IDX as Index Service
    participant Q as Query Service
    S->>KV: insert Order A
    KV-->>S: MutationResult A
    S->>KV: insert Order B
    KV-->>S: MutationResult B
    Note over S: Merge state from A and B
    S->>Q: SQL++ consistentWith(state)
    Q->>IDX: Wait for specified partitions/bounds
    IDX-->>Q: Bound reached
    Q-->>S: Query result
~~~

A conceptual state-merging example:

~~~java
// Illustrates logic; verify exact overload/API for your SDK version.
MutationResult a = orders.insert(idA, bodyA);
MutationResult b = orders.insert(idB, bodyB);

// State must include BOTH mutations.
MutationState state = MutationState.from(a, b);

QueryResult result = cluster.query(
        sql,
        queryOptions()
                .parameters(params)
                .consistentWith(state));
~~~

Watermarks for mutations occurring on the **same partition** can be represented by the highest progress associated with that partition in the mutation state. Across different partitions, corresponding watermarks are needed. The SDK handles the structure, while the developer must ensure **all required mutations are included in the state**.

### 8.1. No need to collect tokens from every mutation on the cluster

If you are creating two Orders, there is no default reason to collect tokens from thousands of unrelated requests. Collecting tokens must align with the **desired business consistency**. For broad "latest across everything" needs without holding state, `REQUEST_PLUS` may be simpler.

### 8.2. Querying across multiple keyspaces

A SQL++ query can access multiple collections or JOIN multiple document types. If the business requirement is "read after mutations across multiple collections", verify compatibility among **MutationState, bucket/collection, query context, and SDK/Server limits**. Do not assume a token from an arbitrary bucket suffices to establish consistency for every index in another bucket.

A safe approach is explicitly defining which set of mutations must be observed, building state from supported write results, and testing the actual query against the right keyspace.

## 9. When No Token Is Present: An Explicit Fallback Is Needed

Code that runs well only on the happy path is not ready for operations. If `MutationResult.mutationToken()` is empty or the SDK cannot build a valid state, consider these options:

| Goal | Reasonable fallback | What to avoid |
| --- | --- | --- |
| View the exact document just written | Return written value or KV read by ID | Query by field and conclude it does not exist |
| SQL++ needs index fresh up to request bound | `REQUEST_PLUS` if API/Server supports | Silently downgrading to NOT_BOUNDED |
| List only needs approximate freshness | `NOT_BOUNDED` under lag-tolerant SLA | Pretending read-your-writes was guaranteed |
| Specialized consistency requirement cannot be met | Return explicit error or redesign business flow | Fabricating fake token from machine clock |
| Write timed out, state ambiguous | Check status by key/idempotency | Generating new ID and retrying unchecked |

A policy control pattern can look like this:

~~~java
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;

// Logic pseudocode: mutationResult, state, and variables are initialized
// according to the API in use.

QueryOptions options;
if (mutationResult.mutationToken().isPresent()) {
    options = QueryOptions.queryOptions()
            .consistentWith(state);
} else {
    // If SLA requires a sufficiently fresh index, use REQUEST_PLUS explicitly.
    options = QueryOptions.queryOptions()
            .scanConsistency(QueryScanConsistency.REQUEST_PLUS);
}
~~~

In production flows, construct `state` **only when the result has a token per the API check**, rather than calling the factory first and checking afterward. Each branch must also carry the same `parameters(...)`, timeout, and other options when applied to the same SQL++ statement.

### 9.1. Do not replace fallback with a fixed sleep

~~~java
Thread.sleep(200); // Does not prove the index caught up with the mutation.
~~~

Waiting 200 ms or 1 second might appear to work in dev yet fail under load. If business requires a watermark guarantee, use Couchbase's consistency options instead of guessing how many milliseconds to sleep.

### 9.2. Do not treat CAS as a mutation token

`MutationResult.cas()` is a value for optimistic concurrency. It does not replace `mutationToken()`; passing CAS into a homegrown "token" tool will lack semantics understood by the Index Service.

## 10. Token Metadata: Lifecycle Limits and Common Misunderstandings

Typically a mutation token carries **bucket identifier, vBucket/partition, partition UUID, and sequence number**. These components let the system distinguish one partition's progress from another's, including different lineages after topology events.

Do not:

- Convert a token into a global integer and compare tokens across different partitions.
- Use client timestamps to "recompute" sequences.
- Treat a token as a document's primary key.
- Assume tokens can be persisted for years and applied across arbitrary topology/failover events without verification.
- Replace business/audit logs with tokens.
- Attach Order A's token to unrelated queries without identifying the actual consistency bound needed.

### 10.1. Tokens belong to the context of the written mutation

A token reflects a mutation acknowledged by the SDK; it contains no service Java code, HTTP request, or domain object. If you want to attach orderId/customerId for tracing, the application must store/correlate them in a separate layer under safe logging policies.

### 10.2. State is a progress constraint, not a snapshot

Suppose:

~~~text
T0: SDK upserts Order A with status=CREATED
T1: Obtain token A
T2: Another worker updates Order A to CONFIRMED
T3: Query consistentWith(token A)
~~~

The query at T3 may see `CONFIRMED` if the index already processed mutation T2. `consistentWith` does **not mean "re-read the exact JSON from T0"**.

Similarly, if Order A was deleted before the query and the index reflected the deletion, the query does not have to return Order A merely because the insert's token was supplied.

## 11. Differences from CAS and Spring Data's @Version

Both CAS and mutation tokens are tied to a write operation, yet serve completely different goals.

| Property | CAS / `@Version` | Mutation token / `MutationState` |
| --- | --- | --- |
| Purpose | Check whether the document changed before writing | Wait for index to process up to known mutation bounds |
| Where used | KV replace/remove/conditional update | SQL++ query scan consistency |
| Scope | Document concurrency condition | Progress watermark by partition/mutation |
| Helps prevent lost updates | Yes, when used properly | No |
| Helps field queries see recent mutations | Not directly | Yes, within query/SDK support |
| Is it a transaction? | No | No |
| Reconstructs historical snapshot | No | No |

Write contention example:

~~~text
A KV gets Order, CAS=C1
B KV gets Order, CAS=C1
A replaces with CAS=C1 -> succeeds, new CAS=C2
B replaces with CAS=C1 -> conflict
~~~

If B had previously run a SQL++ query `consistentWith(state)`, that **does not automatically protect** B's replace call. To stay safe when multiple requests edit one document, use CAS or database conditional writes.

In Spring Data Couchbase, `@Version` maps to CAS to support optimistic locking on entities. Do not try to use an auto-incrementing `version` field in JSON as a substitute for a mutation sequence.

## 12. Durability and MutationState Also Differ

**Durability** answers: what persistence/replication requirement did the mutation meet before the client received acknowledgment?

**MutationState** answers: before a query scans a secondary index, has the index caught up with the known mutations?

A write with higher durability can still be acknowledged before the secondary index finishes processing it. A `consistentWith(state)` query can wait for a fresh index without raising the durability of the past write.

~~~text
KV mutation
  |-- durability option: write acknowledgment condition
  |
  +--> MutationResult (+ optional mutation token)
         |
         v
      MutationState
         |
         v
  SQL++ query consistentWith
  |-- scan consistency: is the index fresh enough yet?
~~~

Because the two address different goals, critical systems may require **both durability and scan consistency**. Do not treat enabling one as solving all data guarantees.

## 13. Transactions, Multiple Documents, and Consistency

An ordering flow may need to:

~~~text
1. Create Order document
2. Deduct Inventory document
3. Write PaymentIntent document
4. Query customer's order list
~~~

If steps 1–3 must succeed or fail together, you cannot merely combine three tokens into `MutationState` and assume the writes became a transaction. State is purely information **for query freshness**.

Couchbase supports multi-document transactions in supported versions. When using transactions:

- Use the appropriate transaction context/API for all involved mutations.
- Understand read-your-writes **inside a transaction** and visibility **after commit** according to their own semantics.
- Do not assume transactions return mutation tokens in the same way as ordinary KV mutations.
- Outside transactions, index queries still must apply appropriate consistency policies.
- External payment APIs sit outside database transactions; require idempotency/sagas/outbox per business logic.

**Important:** Running a `consistentWith` query after independent writes succeeded does not "roll back" one mutation if another mutation failed.

## 14. Spring Data Repository and CouchbaseTemplate: Why Drop to the Java SDK Layer?

Spring Data Couchbase is convenient for entity mapping and CRUD:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByCustomerId(String customerId);
}
~~~

Example:

~~~java
OrderDocument saved = repository.save(order);
List<OrderDocument> history =
        repository.findByCustomerId(saved.getCustomerId());
~~~

The second query path may use SQL++/index, yet **`Repository.save`** typically returns a mapped entity and **does not necessarily supply `MutationResult`/tokens directly** to the caller. Therefore, to explicitly control token-based consistency, you can build a dedicated **SDK gateway** for flows requiring this feature.

### 14.1. Options at the Spring Data layer

Without tokens, a derived query can use the scan consistency annotation when supported by your version:

~~~java
import org.springframework.data.couchbase.repository.ScanConsistency;
import com.couchbase.client.java.query.QueryScanConsistency;

@ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
List<OrderDocument> findByCustomerId(String customerId);
~~~

With `CouchbaseTemplate`, you can specify the consistency level for a SQL++ query:

~~~java
import com.couchbase.client.java.query.QueryScanConsistency;

// Query object created per actual criteria.
template.findByQuery(OrderDocument.class)
        .withConsistency(QueryScanConsistency.REQUEST_PLUS)
        .matching(query)
        .all();
~~~

Both approaches above typically use **`REQUEST_PLUS`**, which is not equivalent to passing a `MutationState`. Do not attach a static annotation and claim it captures dynamic per-request tokens.

### 14.2. SDK gateway and mapping do not sync automatically

If the SDK's `orders.upsert(id, json)` writes a raw JSON body, it **does not automatically run** all Spring Data annotations/converters. For example, Spring Data may write a type discriminator or different field naming conventions. If an SDK path and a Repository path target the same collection yet save different JSON shapes, derived queries may exclude documents due to type filters.

Align:

- Bucket, scope, collection, and document ID prefixes.
- JSON field names/types and type discriminators if present.
- TTL/expiry when rewriting documents.
- CAS/version handling when updating from both APIs.
- Durability, timeouts, permissions, tenant filters, and error mapping.
- Schema evolution/custom converter application.

**Do not use SDK raw upserts on entities carrying `@Version`** without considering data loss or bypassing the Repository code path's optimistic locking.

## 15. Reactive Java SDK: Chaining Mutation and Query in Proper Order

The Couchbase Java SDK has a reactive API. In Spring WebFlux systems, keep pipelines non-blocking when workloads demand it.

Basic idea:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.MutationState;
import com.couchbase.client.java.query.QueryOptions;
import reactor.core.publisher.Flux;

public class ReactiveOrderGateway {
    private final Cluster cluster;
    private final Collection orders;

    public ReactiveOrderGateway(Cluster cluster) {
        this.cluster = cluster;
        this.orders = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");
    }

    public Flux<JsonObject> insertThenFind(
            String id, String customerId) {

        JsonObject body = JsonObject.create()
                .put("customerId", customerId)
                .put("status", "CREATED");

        String sql = """
            SELECT META(o).id AS documentId, o.customerId, o.status
            FROM `shop`.`sales`.`orders` AS o
            WHERE o.customerId = $customerId
            """;

        return orders.reactive()
                .insert(id, body)
                .flatMap(write -> {
                    MutationState state = MutationState.from(write);
                    return cluster.reactive().query(
                            sql,
                            QueryOptions.queryOptions()
                                    .parameters(JsonObject.create()
                                            .put("customerId", customerId))
                                    .consistentWith(state));
                })
                .flatMapMany(result -> result.rowsAsObject());
    }
}
~~~

This reactive SDK pattern must be checked against your API/version and token availability before production use. `flatMap` ensures the query is built/executed after the insert Publisher emits the write result; `flatMapMany` unpacks the row stream.

### 15.1. Common pitfalls

~~~java
// Wrong: calls blocking SDK first and wraps the result afterward.
Mono.just(orders.insert(id, body));

// Wrong: blocks the event loop while already using the reactive SDK.
orders.reactive().get(id).block();

// Avoid fire-and-forget inside a service and immediately returning HTTP success.
orders.reactive().insert(id, body).subscribe();
~~~

With WebFlux, **return the Publisher** to the framework layer or compose further, rather than calling `subscribe` yourself and dropping lifecycle/errors. If a token is missing, decide the fallback/response behavior instead of silently dropping consistency requirements.

### 15.2. Reactive does not change index correctness

Reactive `Mono`/`Flux` orchestrate I/O and concurrency, yet do not make secondary indexes update instantaneously. `consistentWith(state)` may still need to wait on the Index Service. Manage timeouts, cancellation, and backpressure separately from scan consistency requirements.

## 16. Read-After-Write Across Two Independent HTTP Requests

Suppose:

~~~text
POST /orders
  -> SDK inserts Order
  -> returns 201 + Order ID

GET /customers/c-1001/orders
  -> SQL++ queries history
~~~

`GET` is a new HTTP request. It does not automatically know the `POST` request's mutation token unless the application has a proper way to pass or retain the watermark.

Several designs exist:

1. **Display the newly created result from POST:** the confirmation page receives the Order ID and saved representation; no index query needed.
2. **GET detail by ID:** use KV to read the exact Order just written.
3. **GET history requiring a fresh index:** use `REQUEST_PLUS` on the query without needing a token from `POST`.
4. **Passing mutation state across request boundaries:** consider only with a clear design for transport/authorization/token protection and compatibility; do not serialize internal state verbatim into an unauthenticated query parameter.

### 16.1. Why shouldn't you send mutation tokens arbitrarily to the frontend?

Tokens/state are internal metadata about mutation progress. Although not passwords, exposing tokens can increase coupling to SDK/cluster topology and risk clients requesting inappropriate watermarks, causing timeouts/load. If you must design cross-request "session read-your-writes", use a server-controlled **opaque consistency handle** with TTL, validation, authorization, and resource limits. Do not treat storing state in the web browser as a default requirement.

### 16.2. UI needs can sometimes be solved without tokens

A UI can update its local list from the POST response while refreshing the background query. When doing so, avoid displaying an incorrect final status if payment is not yet confirmed; return committed domain state rather than inventing outcomes on the client.

## 17. Performance: Index Wait Cost and Policy Selection

Although `AT_PLUS`/`consistentWith` can narrow the scope of mutations to wait for, it can still increase latency compared to `NOT_BOUNDED` queries.

~~~text
SQL++ query total latency
  = SDK/network
  + Query Service planning
  + wait for index to reach required consistency
  + index scan/fetch/filter/sort/project
  + row transfer and decoding
~~~

If the Index Service has a backlog or an index is recovering/rebalancing, the wait portion can grow large and hit timeouts. A new token on a heavily lagging partition can make a query wait even when other partitions have caught up.

### 17.1. SLA-based selection matrix

| Need | Usually suitable approach | Risk to measure |
| --- | --- | --- |
| Single document just saved, key known | Return saved entity / KV get | KV latency, read path |
| Report tolerating small delay | SQL++ NOT_BOUNDED | Freshness lag |
| List right after write without holding tokens | SQL++ REQUEST_PLUS | Wait latency, timeouts |
| Query must see mutations written by the app | MutationState/consistentWith | Token availability, index lag |
| Cross-cluster data or Search/FTS | System-specific consistency | Replication/Search index delay |
| Contended writes with strict invariants | CAS/transactions/idempotency | Conflicts, retries, correctness |

### 17.2. Do not ignore the query plan

`consistentWith` cannot cure a missing index, a bad `WHERE`, or expensive sorting. Inspect `EXPLAIN` and measure query plans before changing policies. Even a query with `LIMIT 20` can be costly if it must sort/scan many documents.

### 17.3. Each query call should choose one deliberate mechanism

If code has a boolean named `fresh` that sometimes enables `REQUEST_PLUS` and other times passes a mutation token, semantics become hard to distinguish. Define a meaningful policy:

~~~java
public enum ReadFreshness {
    ACCEPT_INDEX_LAG,
    WAIT_FOR_REQUEST_BOUNDARY,
    CONSISTENT_WITH_MY_MUTATIONS
}
~~~

At the persistence boundary, define clearly which branch needs `MutationState`, which uses `REQUEST_PLUS`, and which skips waiting on the index. When tokens are absent, fallbacks must be governed by **SLOs/contracts**, never silent downgrades.

## 18. Timeouts, Retries, and Ambiguous Write Results

A critical failure lives in the **write**, not in the query.

~~~text
T0: SDK insert Order A sent to Couchbase
T1: Server may have written successfully
T2: Network timeout before client receives MutationResult
T3: Application does not know whether the mutation committed
T4: If retrying with a new ID -> risk of creating duplicate Orders
~~~

Having no `MutationResult` means the application also lacks a reliable mutation token from that write. Still, **never infer that the document does not exist**.

Mitigations:

- Use a stable **idempotency key** for each order-placement request.
- Look up status by the authoritative key before retrying.
- If create can be safely retried, use conditional insert and handle duplicate keys per domain rules.
- Never duplicate payment APIs/emails/side effects on retries.
- On a timed-out `consistentWith` query, distinguish an incomplete query from an already-completed KV mutation; never re-send the mutation merely because a list query timed out.

### 18.1. Retrying a query does not replace a consistency option

Looping a `NOT_BOUNDED` query until a row appears is **polling**. With a timeout cap and acceptance of eventual consistency, polling can be a valid UI pattern; however, it does not carry the same guarantees/semantics as a `consistentWith(state)` query. Do not use unbounded polling on critical business paths.

### 18.2. Do not invent wait durations with sleep

~~~java
Thread.sleep(500); // No evidence the index has processed the mutation.
~~~

Index lag varies with load and cluster health. A constant chosen in dev is not a consistency contract.

## 19. TTL, Deletions, and Search: Easy-to-Confuse Cases

### 19.1. Deletions can produce tokens for read-after-delete

A KV remove can return a mutation result/token per the API. Conceptually, a query consistent-with a deletion token can wait for the index to reflect the removal, reducing the risk of scanning a stale entry. Yet actual SQL++ results still depend on the query plan, source-document fetches, and subsequent mutations.

Do not treat an empty SQL++ query as sole proof that deletion succeeded when `remove` timed out; verify on the write/KV path.

### 19.2. TTL is not equivalent to mutation state

Session documents have expiry. Expiration is not a timestamp written by the application into JSON for `MutationState` to compute automatically. TTL is metadata/database behavior; query indexes may lag in reflecting expiry under their own mechanics. When validating sessions, use key/expiry/revocation rather than Search or index queries listing sessions.

### 19.3. Search/FTS has different consistency from SQL++

Search indexes have their own update pipeline and query semantics. `QueryOptions.consistentWith(state)` in this lesson is **for SQL++**; do not copy that option directly to the Search API assuming the Search Service treats it identically. If using Search, verify your running version's Search consistency API.

### 19.4. Replicas and cross-region

`MutationState` coordinating a SQL++ query/index on the target cluster **does not** automatically guarantee data in another cluster/region has synced via XDCR or separate replication mechanisms. Design freshness and failover semantics according to your actual topology.

## 20. Integration Tests: Proving Token-Based Read-Your-Writes

This test requires Couchbase Server or an equivalent environment, the exact bucket/scope/collection, online indexes, and an SDK version supporting mutation tokens. Mocking the Repository cannot prove the index caught up.

### 20.1. Test concept

1. Generate a unique `customerId` and a random Order ID.
2. Write the Order via SDK KV and obtain `MutationResult`.
3. Verify a mutation token is present or run an explicit fallback branch.
4. Build `MutationState` from the write result.
5. Query by `customerId` with `consistentWith(state)`.
6. If the query succeeds, there are no competing mutations, and the query limit does not exclude the row, it must find the written Order ID.
7. Clean up fixtures; measure query latency and record the consistency mode.
8. Do not force `NOT_BOUNDED` queries to be stale: the index may update very rapidly.

### 20.2. JUnit/Spring Boot example with the Couchbase Java SDK

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.fail;

import java.util.UUID;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.MutationResult;
import com.couchbase.client.java.query.MutationState;
import com.couchbase.client.java.query.QueryResult;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class MutationStateConsistencyIT {
    @Autowired
    private Cluster cluster;

    @Test
    void querySeesItsOwnAcknowledgedInsert() {
        Collection orders = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");

        String id = "order::it-" + UUID.randomUUID();
        String customerId = "it-customer-" + UUID.randomUUID();
        boolean acknowledged = false;

        try {
            MutationResult result = orders.insert(
                    id,
                    JsonObject.create()
                            .put("customerId", customerId)
                            .put("status", "CREATED"));
            acknowledged = true;

            if (result.mutationToken().isEmpty()) {
                fail("Test requires a mutation token; " +
                        "check SDK/cluster support");
            }

            MutationState state = MutationState.from(result);

            String sql = """
                SELECT META(o).id AS documentId
                FROM `shop`.`sales`.`orders` AS o
                WHERE o.customerId = $customerId
                """;

            QueryResult queried = cluster.query(
                    sql,
                    queryOptions()
                            .parameters(JsonObject.create()
                                    .put("customerId", customerId))
                            .consistentWith(state));

            assertTrue(queried.rowsAsObject().stream()
                    .anyMatch(row ->
                            id.equals(row.getString("documentId"))));
        } finally {
            if (acknowledged) {
                orders.remove(id);
            }
        }
    }
}
~~~

This is an **environment-dependent test**:

- Requires a `Cluster` bean, bucket `shop`, scope `sales`, collection `orders`, appropriate permissions, and an online secondary index.
- `result.mutationToken()` is checked before constructing state so missing token support is not masked.
- If the insert executed yet the client missed the ACK, `acknowledged` may remain false. Production-grade suites need independent fixture cleanup to remove leftover test documents.
- The query omits `LIMIT` to avoid excluding the test document, while random `customerId` minimizes collisions.
- A `NOT_BOUNDED` query **can** also see the document right away; a single test seeing a row does not prove the right policy was chosen unless you also check options/logs/tracing.
- Never run create/delete tests on a production cluster.

### 20.3. Testing multiple mutations

Create A and B, build state containing both results, query by customerId, and assert the returned IDs include A and B. When writing tests, ensure other workers/transactions do not alter or delete the data between steps. Even if two tokens share a partition, use the proper state API rather than manually comparing numeric sequences across unrelated partitions.

### 20.4. Do not write tests saying "index must always lag"

~~~text
upsert(Order)
query NOT_BOUNDED immediately
assert result DOES NOT contain Order  // Wrong: timing depends on the system.
~~~

An index can catch up immediately in a low-load environment. `NOT_BOUNDED` does not force queries to return stale data.

## 21. Diagnosing When consistentWith Does Not Yield Expected Results

~~~mermaid
flowchart TD
    A["Query consistentWith misses Order"] --> B{"Did write ACK succeed?"}
    B -->|No or ambiguous| C["Check state/idempotency by key"]
    B -->|Yes| D{"Valid mutation token present?"}
    D -->|No| E["Fallback to REQUEST_PLUS or KV per SLO"]
    D -->|Yes| F{"Query right keyspace / filter / index?"}
    F -->|No| G["Fix mapping, SQL++, EXPLAIN, permissions"]
    F -->|Yes| H{"Query error or timeout?"}
    H -->|Yes| I["Measure index lag, timeout, and Index Service"]
    H -->|No| J["Check LIMIT, sort, post-write mutations, and tenant filter"]
~~~

Common symptoms:

| Symptom | Possible cause | Action |
| --- | --- | --- |
| `mutationToken()` is empty | SDK/Server/operation did not supply token | Check capabilities, use explicit fallback |
| `consistentWith` query times out | Index has not reached token or slow query | Measure Index Service, query plan, timeout |
| KV sees Order yet SQL++ does not | Index lag, wrong filter/collection | Verify keyspace, query consistency |
| Query succeeds yet misses Order | `WHERE`/`LIMIT`/type filter/concurrent delete | Inspect source data and generated SQL++ |
| Token from mutation in another keyspace | State/query context mismatch | Verify bucket/index and SDK restrictions |
| SDK raw document misses Repository query | Different type discriminator/schema mapping | Align JSON/converters |
| CAS error on write | Concurrent update, not index lag | Handle optimistic locking |
| Duplicate Order created after timeout | Non-idempotent retry | Stable key and conditional insert |
| WebFlux request blocks | Blocking SDK called on event loop | Use reactive SDK end-to-end |

### 21.1. Use traces and metrics instead of checking rows alone

A query returning the expected row **does not by itself prove** the SDK passed mutation state, since the index can catch up quickly even for `NOT_BOUNDED`. To verify configuration, inspect request options/tracing or check that state is properly constructed and passed into `QueryOptions`.

Metrics to collect: KV write latency, SQL++ p50/p95/p99, query timeout rate, Index Service mutation backlog, query plan/index usage, CAS conflicts, retry count, and ratio of requests choosing each policy.

## 22. Designing APIs with Freshness SLAs

For a business system, describe data requirements in unambiguous terms.

| API | Desired freshness | Recommended implementation |
| --- | --- | --- |
| `POST /orders` returns ID and just-saved status | Data from acknowledged mutation | Return saved representation, do not query list |
| `GET /orders/{id}` | Current document by key | KV read on active path |
| `GET /customers/{id}/orders` after POST in same service | See newly created Orders | `consistentWith(state)` if tokens exist; `REQUEST_PLUS` otherwise |
| `GET /customers/{id}/orders` normal history browsing | Tolerates index lag | NOT_BOUNDED, pagination, refresh |
| `PATCH /orders/{id}/status` | No lost updates | CAS/`@Version`/conditional write |
| Place order while deducting inventory | Multiple mutations must succeed together | Transaction/compensation and idempotency |
| Validate active session | Must reject expired sessions | KV key + TTL/revocation, never lagging index |
| Search product descriptions | Keyword search | Search index and dedicated consistency |

**Do not let clients arbitrarily choose every consistency option** on public APIs. The application service should choose policies per SLO and resource budget, with timeout/concurrency limits.

## 23. Practice Exercises

### Exercise A — Choosing the read path

A service just wrote an Order and has `orderId`. It only needs to return that exact Order.

**Question:** Do you need `MutationState` and a query `WHERE customerId = ...`?

**Suggested solution:** Usually no. Use the saved entity or KV `get(orderId)`. Tokens are useful when you genuinely need to **query via an index**.

### Exercise B — Multiple mutations

A service writes two Orders A and B under different keys, then queries history with a state containing only token A.

**Question:** Is seeing B guaranteed?

**Suggested solution:** No. You must include B's corresponding watermark in the state if seeing both is required. Do not assume token A represents every mutation.

### Exercise C — Comparing REQUEST_PLUS and consistentWith

The cluster handles many unrelated write requests. A service only needs its query to see two of its own recent mutations.

**Question:** Which mechanism can reduce waiting?

**Suggested solution:** `consistentWith(MutationState)` can focus on the required tokens, though it requires token availability and real measurement; there is no guarantee it is always faster than `REQUEST_PLUS`.

### Exercise D — CAS is not a token

A developer uses `MutationResult.cas()` as a "mutation state" to prevent queries from missing data.

**Question:** What is wrong?

**Suggested solution:** CAS is a document concurrency condition, not an index progress watermark. You need SDK-supported tokens/state.

### Exercise E — Missing token

A KV insert is ACKed, yet `mutationToken()` returns empty. The history query still requires freshness at the request bound.

**Question:** What should you do?

**Suggested solution:** Use `REQUEST_PLUS` if supported by API and allowed by SLA, or redesign the flow to read by ID; do not silently fall back to `NOT_BOUNDED` or arbitrary sleeps.

### Exercise F — Timeout while creating Order

A client times out on KV insert, generates a new ID, and retries. Two documents appear.

**Question:** Can `consistentWith` fix this bug?

**Suggested solution:** No. You need an idempotency key/conditional insert and write-status checks; scan consistency does not replace duplicate prevention.

### Exercise G — Transactions

A service creates an Order and deducts Inventory; after each write, it collects tokens into `MutationState` and queries.

**Question:** Does this guarantee Order and Inventory commit together?

**Suggested solution:** No. `MutationState` does not create atomicity. You need a transaction or compensating workflow plus handling for external side effects.

### Exercise H — Test missing rows

An integration test runs a `consistentWith(state)` query that succeeds yet returns no Order. The index already reached the state.

**Question:** What could cause this?

**Suggested solution:** Check `WHERE`, scope/collection, type discriminator, tenant filters, `LIMIT`, concurrent updates/deletes, and query projections; do not blame every missing row on index lag.

## 24. Pre-Production Checklist

- [ ] Does the query flow genuinely require **SQL++ via an index**, or is the ID already available for a KV read?
- [ ] Are mutations acknowledged and does the SDK provide suitable tokens?
- [ ] Does the state include **all mutations that must be observed** in the right keyspace/partitions?
- [ ] Avoided mixing `consistentWith` with other scan consistency options on the same query?
- [ ] When tokens are absent, are fallbacks chosen per SLO and tested?
- [ ] Does SQL++ use parameter binding, with query plans and secondary indexes verified?
- [ ] Are `WHERE`, `ORDER BY`, `LIMIT`, projections, type discriminators, and authorization correct?
- [ ] Is raw SDK JSON aligned with Spring Data Repository/Template mappings?
- [ ] Are CAS, TTL, durability, transactions, and idempotency handled separately?
- [ ] Do query timeouts account for waiting on the Index Service? Are concurrency/retries bounded?
- [ ] Do reactive pipelines sequence write then query by subscription order without calling `block()` on the event loop?
- [ ] Avoided using `MutationState` as a historical snapshot or authorization proof?
- [ ] Are integration tests run against real clusters/indexes without forcing `NOT_BOUNDED` to stay stale?
- [ ] Is fixture cleanup present even on ambiguous writes, without touching production?
- [ ] Are p95/p99 SQL++ latency, index lag, timeout metrics, and tracing in place?
- [ ] Are cross-request, cross-region, and Search consistency boundaries designed independently?

## 25. Conclusion

**`MutationState` in the Couchbase Java SDK is a tool for expressing read-your-writes on secondary-index SQL++ queries.** When the SDK returns mutation metadata from a KV operation, the application can collect the watermarks it needs to observe and call `QueryOptions.consistentWith(state)` to require the Index Service to catch up to those mutations before scanning.

This differs from `NOT_BOUNDED` (no wait for a fresher index) and `REQUEST_PLUS` (waiting for the request's appropriate bound), while **never replacing CAS, durability, TTL, or transactions**. In a Spring Data Couchbase access layer, use Repository/Template for standard operations and a Java SDK gateway when mutation tokens must be retained intentionally, keeping mappings/keyspaces unified. Measuring index lag, timeouts, and building non-flaky integration tests turns a consistency policy into an operable real-world guarantee.
