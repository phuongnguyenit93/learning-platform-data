# Interactive Queries and State-Based Query Routing

Kafka Streams does more than transform records and write results to topics. Applications can also store state inside state stores and read that state directly while serving requests—for example, retrieving a customer's total spend, an aggregated balance, or the latest status of an order. Querying state stores from outside the topology is called **Interactive Queries**.

A crucial point is that Kafka Streams state is partitioned by task and can be distributed across multiple application instances. An instance can only directly read the local state stores it owns. To query by key across the entire application, you must identify the instance holding that key's partition and route the request to that instance.

## 1. What Problem Do Interactive Queries Solve?

Suppose a Kafka Streams application reads the `orders` topic, aggregates order count and revenue by `customerId`, and materializes results into a state store. An API needs to answer: "How many orders and how much total revenue has `customer-7` generated?"

Two approaches exist:

- Read the output topic and maintain a separate query-serving database.
- Query the state store already maintained by Kafka Streams directly.

Interactive Queries let the application read state stores by key or range without publishing a query record into Kafka. It fits data already processed and materialized inside Kafka Streams, especially when low-latency local state lookups are required.

```mermaid
flowchart LR
    T[(orders topic)] --> KS[Kafka Streams topology]
    KS --> ST1[(State store - instance A)]
    KS --> ST2[(State store - instance B)]
    KS --> CH[(Changelog topic)]
    API[HTTP API / service] --> ROUTER[Key routing]
    ROUTER -->|customer-7 belongs to A| ST1
    ROUTER -->|customer-9 belongs to B| ST2
```

State stores are distributed according to the application's partitions. If a key belongs to a partition owned by an active task on instance A, instance A is the right place to read that key's current state. A request arriving at instance B must be forwarded to A, or sent through a routing-aware gateway.

## 2. Materializing a State Store to Make It Queryable

Interactive Queries require a state store with an explicit name and data types. In the DSL, aggregation results can be materialized using `Materialized.as("store-name")`.

Example aggregating order count and total amount per customer:

```java
public record CustomerSummary(long orderCount, long totalAmountCents) {
    CustomerSummary add(long amountCents) {
        return new CustomerSummary(
                orderCount + 1,
                totalAmountCents + amountCents
        );
    }
}
```

```java
Serde<String> customerIdSerde = Serdes.String();
Serde<CustomerSummary> summarySerde = customerSummarySerde;

KTable<String, CustomerSummary> summaries = orders
        .groupBy(
                (orderId, event) -> event.customerId(),
                Grouped.with(customerIdSerde, orderEventSerde)
        )
        .aggregate(
                () -> new CustomerSummary(0, 0),
                (customerId, event, current) ->
                        current.add(event.amountCents()),
                Materialized.<String, CustomerSummary,
                        KeyValueStore<Bytes, byte[]>>as("customer-summary-store")
                        .withKeySerde(customerIdSerde)
                        .withValueSerde(summarySerde)
        );
```

`customerSummarySerde` is an application-provided Serde for `CustomerSummary`. This snippet assumes `orders` has already been created from the input topic with type `KStream<String, OrderEvent>`.

The store name `customer-summary-store` is the application identifier used for querying. Keep the name stable across deployments to reuse existing state and its corresponding changelog. Renaming the store can create a new store and require restoring or recalculating state.

State stores can be key-value, window, or session stores. Choose the type matching your query pattern:

| Store Type | Read Interface | Common Queries |
|---|---|---|
| Key-value store | `ReadOnlyKeyValueStore<K, V>` | `get`, `range`, `all`, `approximateNumEntries` |
| Window store | `ReadOnlyWindowStore<K, V>` | Fetch values for a key within a timestamp range |
| Session store | `ReadOnlySessionStore<K, V>` | Fetch sessions by key or key range |

## 3. Reading a Local State Store

Once the Kafka Streams instance is initialized and state stores are ready, the application can obtain a store via `KafkaStreams#store()` and `StoreQueryParameters`.

```java
ReadOnlyKeyValueStore<String, CustomerSummary> store = streams.store(
        StoreQueryParameters.fromNameAndType(
                "customer-summary-store",
                QueryableStoreTypes.keyValueStore()
        )
);

CustomerSummary summary = store.get("customer-7");
```

`QueryableStoreTypes.keyValueStore()` requests a key-value store. Key/value generic types must match the materialized Serdes. The API returns a read-only view for reading state; never use Interactive Queries to mutate state stores directly. State is updated by the topology while processing records.

Example creating a query service:

```java
@Service
public class CustomerSummaryQueryService {
    private static final String STORE_NAME = "customer-summary-store";

    private final KafkaStreams streams;

    public CustomerSummaryQueryService(KafkaStreams streams) {
        this.streams = streams;
    }

    public Optional<CustomerSummary> findByCustomerId(String customerId) {
        ReadOnlyKeyValueStore<String, CustomerSummary> store = streams.store(
                StoreQueryParameters.fromNameAndType(
                        STORE_NAME,
                        QueryableStoreTypes.keyValueStore()
                )
        );
        return Optional.ofNullable(store.get(customerId));
    }
}
```

This abridged snippet assumes the application manages `KafkaStreams`' lifecycle and queries only when the store is ready. During startup, restoration, or rebalances, `store()` can throw `InvalidStateStoreException` because the store is unready or temporarily inaccessible. Request-serving APIs should handle this state with bounded short retries or return a temporary error rather than retrying infinitely.

When calling `range()` or `all()`, the result is an iterator that must be closed after use:

```java
try (KeyValueIterator<String, CustomerSummary> iterator = store.all()) {
    while (iterator.hasNext()) {
        KeyValue<String, CustomerSummary> entry = iterator.next();
        process(entry.key, entry.value);
    }
}
```

Do not hold iterators open across long HTTP responses or leak iterators outside the service. Page or limit record counts to avoid holding state store resources open too long.

## 4. Local Stores Do Not Automatically Look Up State on Other Instances

`streams.store(...)` queries the local state store on the calling instance. If a key belongs to a partition managed by another instance, the local store does not automatically send a network request to that instance.

This leads to a common scenario:

- A client sends a request to instance B through a load balancer.
- Key `customer-7` belongs to a partition currently active on instance A.
- B calls `store.get("customer-7")`, yet B's local store does not own that key.
- B must identify the owner and forward the request to A.

Kafka Streams provides metadata to locate the host owning a key. The application must combine that metadata with an RPC/HTTP layer to route queries.

## 5. Advertising `application.server` per Instance

To let instances advertise the address other instances can call, configure `application.server` (`StreamsConfig.APPLICATION_SERVER_CONFIG`). Each instance needs a host/port directly reachable from peer instances or a query gateway.

Example configuration:

```java
Properties props = new Properties();
props.put(StreamsConfig.APPLICATION_ID_CONFIG, "customer-summary-app");
props.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG, "kafka-1:9092,kafka-2:9092");
props.put(StreamsConfig.APPLICATION_SERVER_CONFIG, "streams-0.internal:8080");
```

Other instances share the same `application.id`, yet must advertise their own unique endpoint, such as `streams-1.internal:8080`. All instances of the same Kafka Streams application use the same `application.id`; `application.server` is unique per instance.

`application.server` only publishes endpoint info into metadata. It does not start an HTTP server, create REST controllers, or forward requests on its own. The application must implement its own query endpoints and routing logic.

The advertised address must be reachable from callers. In Kubernetes, use DNS/service discovery that routes to the specific pod or per-instance endpoint. If all instances advertise a shared load balancer address, routers may forward requests back to instances that do not own the partition, creating loops or lookup failures.

## 6. Finding the Instance Owning a Key

`KafkaStreams#metadataForKey()` returns metadata about the partition and active host for a key in a state store. For store `customer-summary-store` with `String` keys, for example:

```java
KeyQueryMetadata metadata = streams.metadataForKey(
        "customer-summary-store",
        "customer-7",
        Serdes.String().serializer()
);

if (metadata == KeyQueryMetadata.NOT_AVAILABLE) {
    throw new IllegalStateException("Kafka Streams metadata is not available yet");
}

HostInfo activeHost = metadata.activeHost();
int partition = metadata.partition();
```

`activeHost` is the host/port of the instance owning the active task for the partition containing that key. `partition` indicates the target partition. Metadata may be unavailable right after startup or during rebalances; never assume the returned host is always ready.

Owner lookup must use the exact key serializer and partitioning scheme used by the topology. If key Serdes, partitioners, or topic configs are inconsistent, routing may compute the wrong partition.

You can use `allMetadataForStore(storeName)` to fetch metadata for all instances hosting the store. This is useful for fanning out queries across multiple hosts, building service discovery, or investigating partition assignments. For single-key lookups, `metadataForKey()` is typically more direct.

## 7. Routing Queries via HTTP/RPC

A common pattern is exposing HTTP endpoints on every instance, checking key ownership before reading the store:

1. A request arrives at any instance.
2. The receiving instance calls `metadataForKey()` to locate the active host.
3. If the active host is the current instance, read the local store.
4. If the active host is another instance, forward the request to that host's endpoint.
5. The target host reads its local store and returns the result to the caller.

```mermaid
sequenceDiagram
    participant Client
    participant B as Instance B / API
    participant M as Streams metadata
    participant A as Instance A / State store
    Client->>B: GET /customers/customer-7/summary
    B->>M: metadataForKey(store, customer-7)
    M-->>B: activeHost = Instance A
    B->>A: GET /internal/state/customers/customer-7
    A->>A: store.get(customer-7)
    A-->>B: CustomerSummary
    B-->>Client: 200 + summary
```

Pseudocode example for a router:

```java
public CustomerSummary query(String customerId) {
    KeyQueryMetadata metadata = streams.metadataForKey(
            STORE_NAME,
            customerId,
            Serdes.String().serializer()
    );

    if (metadata == KeyQueryMetadata.NOT_AVAILABLE) {
        throw new QueryTemporarilyUnavailableException();
    }

    HostInfo owner = metadata.activeHost();
    if (isLocal(owner)) {
        return localQueryService.findByCustomerId(customerId).orElse(null);
    }

    return remoteQueryClient.fetch(owner, customerId);
}
```

`isLocal()` compares the owner host/port with the endpoint advertised by the current instance. `remoteQueryClient` is an application-implemented HTTP/gRPC client; Kafka Streams does not provide this RPC transport out of the box. The internal endpoint on the target host should call the local query service directly rather than invoking the router again, avoiding forwarding loops.

In production, configure timeouts, bounded retries, and circuit breakers for RPCs. If the target host recently left the group, metadata may be stale; routers should refresh metadata and retry within tight bounds. Never retry infinitely, as that can create loops between instances.

## 8. Standby Replicas and Fallback Reads

Kafka Streams can maintain standby replicas of state stores on peer instances to reduce restoration time when active tasks migrate. `num.standby.replicas` determines how many standby replicas are maintained per task when the cluster has sufficient resources.

Key metadata can list both the active host and standby hosts. When the active host is unavailable, applications can consider fallback reads, while respecting clear limits:

- Standby state updates asynchronously from changelogs and can lag behind active state.
- Never assume standbys hold the latest data at the moment of a request.
- Confirm that your Kafka Streams version's API/query mode supports reading standbys in the intended manner.
- If high consistency is required, prefer returning a temporary error while waiting for task promotion rather than serving potentially stale standby state.

Standby replicas cut state recovery time; they do not turn queries into a strongly consistent synchronous database replica. More standbys also consume additional CPU, network, disk, and changelog restore bandwidth.

## 9. Querying Multiple Keys or Full Cluster State

`metadataForKey()` targets single keys. For range queries or full-store scans, data can span multiple partitions and multiple instances. Kafka Streams does not automatically merge results from every instance into a single distributed query.

One implementation pattern:

1. Call `allMetadataForStore()` to discover all hosts owning parts of the store.
2. Send local queries to each host.
3. Paginate or bound record counts per host.
4. Merge, sort, and deduplicate results per application rules.
5. Handle cases where a host leaves the group mid-fan-out.

For `range(from, to)` queries, explicitly define global ordering, cross-partition consistency, and result limits. A fan-out result is not an atomic snapshot of the entire state store at one instant. If business requirements demand complex ad hoc queries, multi-attribute joins, or stable pagination across the entire dataset, consider materializing results into a dedicated query database/search index.

## 10. Consistency and When State Becomes Visible

Interactive Queries read local state stores actively updated by Kafka Streams. They do not provide a globally consistent snapshot across instances or cluster-wide transactional reads.

Scenarios to account for:

- Record produced by producer yet not yet processed by Streams: queries will not see the change.
- Task restoring or rebalancing: stores may be temporarily unqueryable.
- Metadata just shifted: routers may hit the previous owner.
- Multi-key queries across multiple hosts: results can reflect differing update points.
- Standby replicas: data may be stale relative to the active task.

If an API needs read-your-writes guarantees, define an explicit confirmation marker. For example, after writing an event, a service can wait until that correlation ID or version is processed before returning read results. Simply publishing a record to Kafka does not mean the state store has already updated.

Kafka Streams can apply processing guarantees for processing and writing state/changelogs/outputs, yet those guarantees do not turn HTTP queries into linearizable reads. API consistency contracts must be designed separately.

## 11. Handling Lifecycle, Rebalances, and Query Errors

Common errors:

| Scenario | Cause | Handling |
|---|---|---|
| `InvalidStateStoreException` | Store uninitialized, restoring, or temporarily inaccessible | Bounded short retry; check Streams state and rebalances |
| Metadata has no host | Application just started or group unstable | Return temporary error, retry later; never route to a dummy host |
| Owner host unreachable | Worker/app instance died or metadata stale | Refresh metadata, bounded retry, or await rebalance |
| Query returns stale state | Event not yet processed or reading standby | Define consistency contract; check processing lag and task assignment |
| Range query too slow | Scanning too many keys or heavy concurrent fan-out | Paginate, limit scope, and offload analytical queries to suitable storage |
| Request forwarding loop | Internal endpoint invokes router again or host metadata mismatches | Separate local endpoint from router; enforce hop limits/request IDs |

Applications should track `KafkaStreams.State` via a state listener. Accept queries only when the instance is in an eligible state and stores are ready. During shutdown, stop accepting new requests before closing `KafkaStreams` to avoid querying closed stores.

## 12. Securing Query Endpoints

`application.server` typically advertises an internal address for routing. Actual HTTP/RPC endpoints are implemented by the application and must be secured:

- Permit traffic to internal query endpoints only from trusted services/gateways.
- Use TLS/mTLS or appropriate internal authentication.
- Enforce data authorization on public APIs; never assume routing a request to the right host implies authorization.
- Bound query ranges, result counts, and execution timeouts to prevent exhausting state store resources.
- Never log sensitive payloads or tokens.
- Prevent external clients from passing arbitrary hosts to proxy requests, avoiding SSRF.

If using a shared gateway, the gateway should look up metadata and call exact instance endpoints. Never let clients specify arbitrary URLs for the router to fetch.

## 13. Interactive Queries Implementation Checklist

- Materialize state stores with stable names and type-matched Serdes.
- Identify store type: key-value, window, or session.
- Use `KafkaStreams#store()` to read local stores and handle `InvalidStateStoreException` during startup/rebalances.
- Configure a unique, reachable `application.server` per instance.
- Use `metadataForKey()` to locate active hosts with the exact store name and key serializer.
- Implement HTTP/RPC endpoints and routers; remember `application.server` does not create a REST server automatically.
- Separate local endpoints from routing endpoints to prevent forwarding loops.
- Handle unavailable metadata, dead hosts, and rebalances with bounded timeouts/retries.
- Recognize standby replicas can be stale and avoid reading standbys by default for strict consistency requirements.
- For full-store queries, fan out with pagination and limits; never assume a global snapshot.
- Clearly define read-your-writes, acceptable staleness, and API consistency contracts.
- Secure internal endpoints, enforce data authorization, and bound query resources.

Interactive Queries let applications read state stores maintained by Kafka Streams. Local queries are fast yet only see state on the current instance; cluster-wide key queries require metadata to find the active host and forward requests over HTTP/RPC. When adding routing, standbys, and rebalance handling, explicitly design consistency, retries, security, and query limits so APIs accurately reflect topology-processed state.
