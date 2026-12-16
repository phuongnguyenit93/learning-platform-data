# Mapping Components, Call Paths, and Data Flows

## Lesson Objectives

Reliability testing requires knowing which components make up a feature, the order in which they call each other, and how data moves through the system. An API may simply be the entry point of a long flow comprising a gateway, business services, databases, message brokers, and dependent services. If testing only covers individual components in isolation, a team can miss single points of failure, bottlenecked call paths, lost data, or inconsistent state across systems.

After this lesson, you will be able to:

- Map components within the scope of a feature and define their responsibility boundaries.
- Describe synchronous call paths, asynchronous flows, and direct/indirect dependencies.
- Trace data flows from ingestion to storage, transmission, reading, and reconciliation.
- Identify single points of failure, failure domains, critical dependencies, and failure propagation paths.
- Combine architecture diagrams with logs, metrics, traces, and configurations to verify that the map reflects the running system.
- Use component, call-path, and data-flow maps to select fault injection points, design failovers, and verify recovery.

## 1. Why Map Architecture When Testing Reliability?

A feature rarely resides in a single process. For example, placing an order might traverse an API gateway, an order service, an inventory service, a database, a broker, and a warehouse service. A slow or unavailable component can cause the entire operation to fail, even when the remaining components are healthy.

An architecture map helps answer essential questions:

- Where does a user or another system initiate the flow?
- Which components participate in completing the feature?
- Which component calls which, in what order, and over what protocol?
- Where is data created, read, updated, published as events, and replicated?
- Which components are mandatory, and which can degrade or use a fallback?
- Which components can a failure at one point propagate to?
- Are there any single points of failure, shared failure domains, or unprotected data paths?

The result of mapping is not just a drawing. It must help the team identify failure points, blast radius, observable metrics, and evidence to collect for each test scenario.

## 2. Distinguishing Components, Dependencies, and Boundaries

### 2.1. What Is a Component?

A *component* is a unit with a defined responsibility in the architecture. Depending on the level of detail, a component can be:

- An external system or a third-party platform.
- An independently deployable application or service.
- A module, worker, process, or background job.
- A database, cache, message broker, or object store.
- A gateway, load balancer, service mesh, or routing component.

Do not mix every type of component at the same level of detail. A high-level diagram might represent "Order Service" as a single block; a more detailed diagram might separate the API handler, worker, repository, and database adapter. Choose the level of detail based on the testing question.

### 2.2. What Is a Dependency?

A dependency is a component that another component requires to complete its work. A dependency can be:

- **Direct:** Order API calls Inventory Service.
- **Indirect:** Order API calls Pricing Service; Pricing Service in turn calls Promotion Service.
- **Infrastructure:** DNS, network, identity provider, secret store, storage, or broker.
- **Data:** database, cache, replica, search index, or analytical store.
- **Operational:** scheduler, configuration system, certificate issuance service, or observability platform.

A dependency is not necessarily an API call. A service can depend on DNS resolution, system time, TLS certificates, storage access permissions, or worker schedules.

### 2.3. Boundaries to Represent

When drawing a map, distinguish between:

- Organizational or system boundaries: internal, partner, external provider.
- Deployment boundaries: process, container, node, cluster, region, or availability zone.
- Network and security boundaries: subnet, firewall, ingress/egress, trust boundary.
- Data boundaries: database, schema, partition, tenant, and data ownership.
- Synchronous/asynchronous boundaries: request-response versus message/event/job.

Boundaries help clarify which failures can be isolated. Two services with separate names and processes can still reside on the same node, in the same zone, or on a single database. In that case, they are not necessarily two independent failure domains.

## 3. Architecture Map Views

No single diagram represents all information well. Use several complementary views, each answering a specific question.

### 3.1. System Context Diagram

A *system context* diagram shows the system under consideration, its users, and the external systems interacting with it. This diagram helps define the scope and dependencies outside direct control.

For example, with an ordering platform, external parties might include buyers, a payment system, a shipping service, an identity service, and a warehouse system. It is unnecessary to show every internal module at this level.

### 3.2. Container/Service Diagram

A container or service diagram shows applications, services, databases, brokers, and how they communicate. This is often the most useful view for reliability test planning because it reveals dependencies and key deployment boundaries.

### 3.3. Component Diagram

A component diagram decomposes a service into parts such as API handlers, domain services, adapters, workers, and repositories. Use this view when identifying fault injection points inside a service or checking error handling between modules.

### 3.4. Deployment and Failure Domain Diagram

A deployment diagram shows where components run: nodes, clusters, regions, availability zones, replicas, and network connections. This view is necessary to test failover, infrastructure fault tolerance, and the risk of multiple replicas being affected together by a single incident.

### 3.5. Data Flow Diagram

A data flow diagram describes where data is created, transformed, stored, published, received, replicated, and read. It helps identify the authoritative data source, replicas, commit points, retry mechanisms, and where reconciliation is needed after recovery.

## 4. Building a Component Inventory

Before drawing call paths, build a component inventory for a specific feature or business journey. The inventory should contain at least the following fields:

| Field | Meaning |
|---|---|
| Name/ID | Unique name for referencing in diagrams, logs, and test cases |
| Role | What responsibility the component fulfills in the flow |
| Type | API, worker, database, cache, broker, gateway, external service... |
| Owner | Team responsible for operations or incident handling |
| Deployment location | Cluster, region, zone, node, or provider |
| Interface | API, topic, queue, protocol, port, or access mechanism |
| Owned data | Type of data or aggregate the component is responsible for |
| Criticality | Critical, important, optional, or internal classification level |
| Redundancy mechanism | Replica, standby region, cache, queue, or fallback |
| Telemetry | Related dashboards, metrics, logs, traces, or health checks |

Example condensed inventory:

| Component | Role | Type | Criticality | Reliability notes |
|---|---|---|---|---|
| API Gateway | Authenticate and route requests | Gateway | Critical | Multiple instances; verify configuration and zones |
| Order Service | Orchestrate ordering business logic | Service | Critical | Writes order and publishes events |
| Inventory Service | Check/reserve inventory | Dependency | Critical for confirmation step | Has timeout and retry limits |
| Order DB | Store order state | Database | Critical | Verify replication and backup/restore |
| Message Broker | Transmit order events | Broker | Important | Has retry, dead-letter, and backlog |
| Warehouse Consumer | Update warehouse system | Worker | Important | Can process asynchronously |
| Notification Service | Send notifications | Service | Optional for order confirmation | Can retry after order is committed |

Criticality depends on the feature definition. Notification may not block order creation, yet still be important for a different commitment. Tie criticality to each business flow rather than assigning a single fixed label to a component.

## 5. Mapping Call Paths

A call path is the sequence of interactions a request passes through to complete an operation. For each call path, identify the order, protocol, timeout, retry, fan-out, and the point where the result is returned to the caller.

### 5.1. Synchronous Call Paths

In a synchronous flow, the caller waits for a response from the called component. For example:

```mermaid
sequenceDiagram
    autonumber
    actor User as Buyer
    participant GW as API Gateway
    participant Order as Order Service
    participant Inv as Inventory Service
    participant DB as Order DB
    User->>GW: POST /orders
    GW->>Order: Create order
    Order->>Inv: Check and reserve inventory
    Inv-->>Order: Reservation result
    Order->>DB: Commit order
    DB-->>Order: Commit succeeded
    Order-->>GW: Return order ID
    GW-->>User: 201 Created
```

In this example, the primary call path can be affected by the Gateway, Order Service, Inventory Service, and Order DB. If Inventory Service is slow, the wait time of Order Service increases. If the DB commit fails after inventory has been reserved, the system needs compensating behavior or a process to handle incomplete state.

### 5.2. Fan-Out and Fan-In

A component can call multiple dependencies in parallel (*fan-out*) and then aggregate the results (*fan-in*). If a request requires all dependencies, end-to-end reliability can be lower than the reliability of each individual dependency.

For example, a dashboard page calls Profile, Balance, and Transaction Services. If all three are mandatory, a single dependency failure can cause the entire page to fail. If Balance is mandatory while Transaction can display the most recent cached data, the system can degrade gracefully.

When mapping fan-out, explicitly record:

- Whether calls run sequentially or in parallel.
- Which dependencies are mandatory and which can be skipped.
- Overall deadline and per-call timeout.
- Aggregation rules when one or more dependencies fail.
- Concurrency limits and the impact when one branch is slow.

### 5.3. Indirect Call Paths and Dependency Chains

Do not record only direct dependencies. A request might call service A, A calls B, and B accesses C. When C is slow, symptoms appear at A even though A itself is healthy.

For each critical flow, expand the map to sufficient depth to see dependencies that can break the feature. If an external service cannot be observed internally, record the contract start/end points and the telemetry your system can collect.

### 5.4. Circular Call Paths and Reverse Dependencies

Circular calls or reverse dependencies can increase complexity during recovery. For example, A calls B to process a request, while B calls A to fetch state. When one side slows down, both may hold resources and wait for each other.

Look for cycles in the dependency graph, check timeouts/deadlines, and verify whether flows can suffer deadlocks, retry loops, or load amplification.

## 6. Mapping Data Flows

Call paths describe who calls whom; data flows describe how data is created and transformed. The two diagrams are related but not identical. A request may return success before data is delivered to downstream systems.

### 6.1. Identifying the System of Record and Commit Point

For each data type, specify:

- Which component is the owner (*system of record*).
- Which operations create or update the data.
- Which point confirms a durable commit.
- Which components only hold copies, caches, projections, or search indexes.
- How unsynchronized data is detected and handled.

Do not treat a cache or read replica as the system of record unless the architecture defines it as such. After failover, you must know which records have been committed and which only reside in buffers or unacknowledged messages.

### 6.2. Write Flows and Read Flows

A write flow may include validation, transaction, commit, event publishing, and downstream synchronization. A read flow may go through a cache, replica, search index, or read model.

A data diagram needs to distinguish between:

- Data synchronized immediately within a transaction.
- Data transmitted asynchronously via messages/events.
- Data copied via replication.
- Data rebuilt from the authoritative source via projection/rebuild.

This distinction directly affects consistency and RPO. For example, if Order DB has committed but the event has not yet been processed by the consumer, the order already exists while warehouse inventory status may not yet be updated.

### 6.3. Message/Event Flows

For a message broker, map producers, topics/queues, partitions, consumer groups, acks, retries, and dead-letter queues. Specify:

- When the producer considers a message durably accepted.
- Which key partitions and orders messages.
- Whether the consumer acks before or after committing data.
- When a consumer fails, whether messages are retried, retained, or moved to dead-letter.
- Mechanisms to prevent duplicate processing and handle out-of-order messages.
- How missing messages are detected and how safe replay works.

A common failure occurs when a consumer finishes writing data but crashes before acking. The broker may redeliver the message, so the consumer must be idempotent or have deduplication. Conversely, if acking happens before writing durable data, a crash can lose work.

### 6.4. Replication, Caches, and Derived Data

For each replica or derived dataset, record the source, expected synchronization lag, invalidation rules, and rebuild mechanism. You need to know which replica has write authority, which replicas are read-only, and how increasing replication lag is handled.

Caching can improve availability when a dependency is slow, but stale data may not be suitable for every operation. Record TTL, stale-while-revalidate if any, fallback conditions, and behavior when the cache cannot be updated.

## 7. Analyzing Dependencies by Criticality

Not all dependencies have the same level of impact. Evaluate each dependency according to the feature it supports and how the system reacts when it is unavailable.

| Dependency type | Analysis question | Example behavior on failure |
|---|---|---|
| Mandatory (hard dependency) | Without it, can the operation complete safely? | Reject request within deadline or fail over |
| Degradable | Can part of the feature be skipped? | Return dashboard missing one widget |
| Cache/fallback capable | Is the most recent cached data acceptable? | Return cached data with update timestamp |
| Asynchronous dependency | Can the primary operation complete first? | Durably store event and process downstream later |
| Operational dependency | Does failure affect deployment, configuration, or recovery? | Cannot fetch new secrets or cannot orchestrate failover |

For each dependency, also record timeout, deadline, retry policy, circuit breaker, bulkhead, fallback, concurrency limit, and owner. This information indicates whether failures will be amplified, isolated, or turned into controlled degradation.

## 8. Identifying Failure Domains and Single Points of Failure

### 8.1. Failure Domains

A failure domain is the scope of components that can be affected together by a single common incident. For example, multiple replicas running on the same node or in the same availability zone can become unavailable together when that node/zone experiences an outage.

When mapping deployment, check:

- Do multiple replicas reside on the same node or same rack?
- Do zones share a network gateway, DNS, identity provider, or control plane?
- Do database replicas share storage or network paths?
- Do workers share a broker, credentials, or secret store?
- Does failover depend on the very component that is failing?

Two replicas provide real redundancy only if their failure domains are sufficiently independent for the failure type under consideration.

### 8.2. Single Points of Failure

A single point of failure is a component whose loss leaves a critical feature without a usable alternative path. It can be found by walking the path from entry point to completion and identifying mandatory components without redundancy.

For example: two Order Service instances both writing to a single database without failover. Even though the application tier has two replicas, the database can still be a single point of failure for placing orders.

Do not conclude redundancy solely from instance counts. Check routing, configuration, data, access permissions, standby replica capacity, and actual load-transfer capability.

### 8.3. Cascading Impact Analysis

For each component, ask:

1. If the component stops completely, which features fail?
2. If only 10% of requests fail, do aggregate metrics hide it?
3. If the component slows down 5x, how long do callers hold resources?
4. If connectivity between two zones is lost, how are write authority and data handled?
5. When the component recovers, how are backlogs and in-flight state handled?

The result is a risk list that can be translated into concrete fault injection scenarios.

## 9. Comprehensive Example: Order Service Architecture Map

Assume a system has the following components: API Gateway, Order Service, Inventory Service, Order DB, Message Broker, Warehouse Consumer, and Notification Service.

### 9.1. Component and Interaction Diagram

```mermaid
flowchart LR
    U[Buyer] -->|HTTPS request| GW[API Gateway]
    GW -->|REST/gRPC| O[Order Service]
    O -->|Check/reserve inventory| I[Inventory Service]
    O -->|Transaction| DB[(Order DB)]
    O -->|Publish OrderCreated| B[(Message Broker)]
    B -->|Consume| W[Warehouse Consumer]
    B -->|Consume| N[Notification Service]
    W --> WH[(Warehouse System)]
```

The diagram shows both synchronous call paths and asynchronous event paths. When used in real documentation, annotate protocols, timeouts, retries, topics/queues, and deployment boundaries.

### 9.2. Order Creation Data Flow

1. The buyer sends a request to the Gateway.
2. The Gateway authenticates and forwards the request to Order Service.
3. Order Service calls Inventory Service to check or reserve inventory.
4. Order Service writes the order to Order DB and commits the transaction.
5. After commit, the `OrderCreated` event is durably published through an appropriate mechanism, such as a transactional outbox.
6. Warehouse Consumer receives the event, updates the warehouse system, and acks after processing succeeds.
7. Notification Service sends notifications according to its own retry policy.

A point to clarify is the order of order commit and event publishing. If the database commit succeeds but the process crashes before publishing the event, the system may have an order without a downstream event. A transactional outbox can reduce this gap by writing the order and the outbox record in the same transaction, after which a publisher converts the outbox record into a message. Consumers still need idempotent processing because messages can be redelivered.

### 9.3. Dependency and Risk Table

| Point | Dependency type | Risk on failure | Suggested test |
|---|---|---|---|
| Gateway → Order Service | Synchronous, mandatory | Buyer cannot create orders | Stop one instance, verify routing and availability |
| Order → Inventory | Synchronous, critical | Timeout or indeterminate inventory hold | Increase latency, return partial errors, verify deadline and idempotency |
| Order → Order DB | Synchronous, mandatory | Cannot commit order | Controlled disconnect, verify transaction and failover |
| Order → Broker | Event publishing | Downstream misses updates | Broker unavailable, check outbox and backlog |
| Broker → Warehouse Consumer | Asynchronous | Delayed warehouse update or duplicate messages | Pause consumer, replay messages, verify deduplication |
| Broker → Notification | Asynchronous, deferrable | Delayed or duplicate notifications | Slow down provider, verify retry and dead-letter |

### 9.4. Evidence to Collect

- Trace ID connecting the request from Gateway through Order and Inventory.
- Operation ID or idempotency key for each order creation intent.
- Transaction ID, commit status, and outbox sequence.
- Message ID, partition/offset, delivery count, and ack status.
- Queue depth, oldest message age, and replication lag.
- Count of confirmed orders versus published events and updated warehouse records.
- Timestamps for incident start, detection, failover, recovery, and when the backlog is fully drained.

## 10. Verifying the Map Against Runtime Data

Static diagrams often fail to reflect full runtime behavior. Configurations may have changed, routing may depend on feature flags, and a dependency may only be called in a specific business branch. Verify the map using multiple sources.

### 10.1. Reading Configurations and Contracts

Check API specifications, service configurations, deployment manifests, routing rules, topic/queue definitions, schemas, and operational runbooks. Identify endpoints, timeouts, retries, pools, replicas, zones, permissions, and owners.

### 10.2. Using Distributed Tracing

Traces show which spans a request actually traverses, the duration of each span, called dependencies, and where errors originate. Use traces to discover hidden dependencies, fan-out, retries, and call paths that differ from design diagrams.

Traces do not replace data diagrams: a span may show that a service calls a database without fully describing transactions, replication, outbox tables, or subsequent consumer processing.

### 10.3. Cross-Checking Logs and Metrics

Logs help identify events, states, and operation IDs. Metrics reveal error rates, latency, throughput, connection counts, and backlogs over time. Cross-check all three sources to confirm whether an edge in the diagram is actually used and where failures occur.

### 10.4. Verifying by Business Journey

Run an end-to-end test transaction, follow the same correlation ID across components, and verify results in both the authoritative data source and downstream systems. For asynchronous flows, wait for convergence conditions or backlog drain within defined limits rather than checking only the initial response.

## 11. Turning the Map into a Reliability Test Plan

After mapping, build a test matrix by component and dependency:

| Target | Fault to simulate | Observed metrics | Recovery evidence |
|---|---|---|---|
| Service instance | Crash, CPU pressure, restart | Availability, request error, latency | Stable routing, end-to-end requests succeed |
| Synchronous dependency | Latency, timeout, partial errors | p95/p99, retries, circuit breaker | Caller recovers, no hung requests |
| Database | Disconnect, failover, replication lag | Commit rate, connection pool, replication lag | Record reconciliation, RTO/RPO |
| Message broker | Unavailable, slow ack, backlog | Queue depth, message age, publish/consume rate | Backlog drain, no missing/duplicate messages beyond policy |
| Consumer | Pause, crash, slow processing | Consumer lag, retry, dead-letter | Safe replay, downstream data converges |
| External provider | Timeout, 5xx, rate limit | Error rate, latency, fallback | Bounded retries, pending tasks processed |

For each scenario, specify fault point, scope, intensity, duration, trigger, background load, stop conditions, and rollback procedure. Do not inject faults into multiple components simultaneously before understanding the individual impact of each dependency.

### 11.1. Prioritizing Tests

Testing can be prioritized based on these factors:

- Dependency lies on the mandatory path of a critical feature.
- No qualified replica or fallback exists.
- Multiple features depend on the same component.
- Dependency has high tail latency or volatile error rates.
- Data flow has multiple asynchronous steps, is hard to reconcile, or risks duplicate processing.
- Shared failure domain could make multiple replicas unavailable simultaneously.

This is a method for test ordering, not a substitute for quantitative risk assessment. Document the rationale for prioritization and the uncertainty level of the map.

## 12. Architecture Documentation Template

The following template can be used for each critical feature:

```text
Feature/journey name:
Entry point and expected outcome:
User/tenant/region scope:

Participating components:
- ID / name:
- Role:
- Deployment location / failure domain:
- Owner:
- Owned data:
- Telemetry:

Synchronous call paths:
- Caller -> Callee:
- Protocol / endpoint:
- Timeout / deadline:
- Retry / circuit breaker / fallback:

Asynchronous flows:
- Producer / topic or queue / consumer:
- Partition key / ordering:
- Ack / retry / dead-letter:
- Idempotency / deduplication:

Data flows:
- System of record:
- Commit point:
- Replicas / cache / projection:
- Replication lag / consistency expectation:
- Reconciliation and replay method:

Reliability risks:
- Single points of failure:
- Shared failure domains:
- Mandatory dependencies:
- Degradation/fallback behavior:
- Impact of complete/partial/slow failure:

Test scenarios:
- Fault point / blast radius:
- Intensity / duration / trigger:
- SLI/SLO:
- Stop conditions:
- RTO/RPO:
- Recovery evidence:
```

## 13. Common Mistakes

- **Drawing only main services:** omitting DNS, identity, broker, scheduler, storage, or operational dependencies.
- **Showing only synchronous call paths:** missing messages, events, workers, and eventually updated data.
- **Confusing replica count with redundancy level:** replicas may reside in the same failure domain.
- **Failing to identify the system of record:** making it hard to know which record is right after failover or replay.
- **Omitting timeouts and retries:** preventing prediction of resource hold times and load amplification.
- **Relying solely on design diagrams:** missing routing, dependencies, or branches that only appear at runtime.
- **Not linking traces with operation IDs:** making it hard to follow a transaction across services and data stores.
- **Assuming message publish means downstream completion:** ignoring consumer lag, retries, and dead-letter queues.
- **Not verifying data after recovery:** a feature may resume working while state has still not converged.

## 14. Completion Checklist

- [ ] Feature scope and level of detail for the map have been defined.
- [ ] Component inventory with roles, owners, and deployment locations has been created.
- [ ] Direct, indirect, infrastructure, and data dependencies have been distinguished.
- [ ] Synchronous call paths, fan-out/fan-in, and asynchronous flows have been mapped.
- [ ] Critical timeouts, deadlines, retries, circuit breakers, and fallbacks have been recorded.
- [ ] Producers, brokers, consumers, acks, retries, and dead-letter queues have been identified.
- [ ] System of record, commit points, replicas, caches, and derived data have been recorded.
- [ ] Failure domains, single points of failure, and mandatory dependencies have been identified.
- [ ] Diagram has been cross-checked against runtime configuration, traces, logs, and metrics.
- [ ] Fault injection points and recovery evidence have been selected for priority risks.

Mapping components, call paths, and data flows reveals what a feature truly depends on. Once the diagram is verified against telemetry and runtime data, the team can choose the right test points, predict propagation scope, and prove that the system recovers completely after a failure.
