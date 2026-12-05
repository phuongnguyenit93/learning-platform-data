# Limitations of In-Memory Storage and Choosing a Durable Data Store

A service broker must remember which service instances have been provisioned, which bindings exist, which operations are still running, and which provider resources correspond to each request. This data determines how the broker responds when the platform retries a request, when a node restarts, or when multiple nodes simultaneously receive requests for an instance.

In-memory storage is convenient for prototyping or testing, but data only exists for the lifetime of a process and is usually visible to only a single node. For a broker running in the cloud, that creates risks of losing state, creating duplicate resources, and returning inconsistent responses. In the **SPRING_CLOUD_SERVICE_BROKER** module, you must choose a durable data store suited to the lifecycle of service instances, bindings, and operations, while separating sensitive data such as credentials into an appropriate secret management mechanism.

This lesson analyzes the limitations of process memory, storage options, data and transaction design, and examples of reactive persistence integration in Spring. The goal is to enable the broker to recover after failures, support multiple replicas, and maintain consistent state with both the platform and the provider.

## 1. What states does a broker need to store?

A service broker is not just an HTTP endpoint forwarding requests. It orchestrates the lifecycle of resources in external systems. To do that safely, the broker needs to store enough data to answer the following questions:

- Which service instances have been created, and under which service and plan?
- Which organization, space, or tenant was that instance provisioned for?
- What is the ID of the corresponding resource on the provider and what is its current state?
- Which bindings have been issued to which consumers, and which provider principals were created?
- Which provision, update, or deprovision operations are currently running?
- Is the current request the first attempt or a retry of an already processed request?
- If the broker stops mid-step, from which checkpoint should it resume?
- When the provider returns an ambiguous result, which identifier should be used for reconciliation?

Common data groups:

| Data group | Example | Why durable storage is needed |
|---|---|---|
| Service instance | instance ID, service ID, plan ID, tenant, state | Handle lifecycle actions and query again after restart |
| Binding | binding ID, instance ID, consumer, provider binding ID | Retry bind, unbind the right principal, and revoke access |
| Operation | operation ID, action type, state, provider operation ID | Track asynchronous tasks and recover workers |
| Idempotency | request fingerprint, idempotency key, processed outcome | Prevent duplicate resource or credential creation |
| Provider reference | resource ID, region, account, reference endpoint | Reconcile broker with actual resources |
| Audit metadata | correlation ID, timestamp, actor, outcome code | Trace changes and support operations |
| Policy snapshot | plan version, retention or lifecycle policy | Keep the exact policy applied to existing instances |

Not all data needs to live in the same database. Lifecycle metadata can live in a relational database; operation events can flow through a message broker; credentials can reside in a secret manager. What matters is that each type of data has a clear owner, lifecycle, access controls, and recovery mechanism.

## 2. Why is in-memory storage insufficient for production?

In-memory storage typically consists of structures like `HashMap`, `ConcurrentHashMap`, or an object repository holding data in the JVM heap. They are fast to read and write, easy to set up, and convenient for unit tests. However, process memory does not inherently provide durability, state sharing across nodes, or crash recovery.

### Data loss when the process stops

When the JVM restarts, a container is replaced, a pod is rescheduled, or a node fails, data in the heap disappears. If the broker only stores instances in a `HashMap`, after a restart the broker may have no idea which instance IDs were provisioned.

The consequence is worse than losing an internal record: the provider may still be running the database or queue created earlier. When the platform retries provision, the broker thinks the instance does not exist and creates another resource. When the platform sends deprovision, the broker lacks the provider resource ID to delete the right resource.

### No data sharing across multiple replicas

Suppose the broker runs three pods behind a load balancer. A provision request arrives at pod A and saves the instance in A's `HashMap`. The subsequent bind request may hit pod B. Pod B cannot see A's data and concludes the instance does not exist.

Even if sticky sessions keep requests on the same pod, that provides no guarantee when a pod is replaced or fails over. Sticky sessions also do not solve the case where a worker running on another node needs to read the operation.

### Cannot resolve concurrent requests

Two requests can simultaneously check that an instance or binding does not yet exist, and then both create resources on the provider. `ConcurrentHashMap` protects certain map operations, but it does not automatically create a transaction spanning multiple steps of checking, recording state, and calling the provider.

For example, `containsKey()` followed by `put()` are two separate steps. Two threads can both observe that the key does not exist. A thread-safe data structure does not mean the entire business operation is atomic.

### No history and reconciliation capability

Process memory usually cannot preserve operation history, provider request IDs, last errors, or checkpoints. When an action times out, operations teams struggle to determine whether the provider executed it. In that case, the broker cannot safely distinguish between a retry and a new request.

### TTL and eviction can accidentally delete critical state

A cache with a TTL or eviction policy can evict data under memory pressure. That is acceptable for recomputable data, but very dangerous for instances, bindings, and operations that require recovery.

Do not place service instances into a cache with a short TTL and treat the cache as the primary data source. If the cache is lost, the broker must still be able to reconstruct state from a durable data store.

### Diagram of risks when using only process memory

~~~mermaid
flowchart TD
    Platform["Cloud platform"] --> LB["Load balancer"]
    LB --> A["Broker pod A"]
    LB --> B["Broker pod B"]
    A --> MA["A's HashMap"]
    B --> MB["B's HashMap"]
    A --> Provider["Provider API"]
    B --> Provider
    Restart["A restarts"] -. "heap wiped" .-> MA
    MA -. "no instance metadata left" .-> Lost["Broker loses state"]
~~~

Each pod has its own isolated memory. The provider still retains external resources, while the broker may lose the data needed to manage them. This is why lifecycle state must be stored in a durable place shared across replicas.

## 3. When is in-memory storage still appropriate?

In-memory storage is not always wrong. It is appropriate when data is only valid within a single process scope or can be regenerated without side effects.

Commonly suitable cases:

- Unit tests for services or policies.
- Integration tests using mocked repositories.
- Single-process demos that do not manage real resources.
- Caching catalog metadata that can be reloaded from configuration or a database.
- Temporary caches for provider data that can be re-queried.
- Buffers that are not the sole data source and have recovery mechanisms.

For example, a map from `ServiceId` to `CatalogEntry` can serve as a cache because the catalog can be reloaded from versioned configuration. Conversely, a map from `InstanceId` to `ServiceInstance` should not be the primary data source in a production broker.

A useful rule of thumb: if losing that data could cause the broker to create duplicate resources, fail to revoke resources, issue wrong credentials, or fail to answer retries consistently, that data must be stored durably.

## 4. Durable data store options

There is no single database suited for every broker. The choice depends on data structure, transactions, scale, latency requirements, operations, and team skills.

| Option | Strengths | Limitations / considerations | Best suited for |
|---|---|---|---|
| Relational database (PostgreSQL, MySQL) | ACID transactions, unique constraints, clear relationships, strong querying and reconciliation | Requires schema management, connection pooling, migrations, and HA | Instances, bindings, operations, quotas, and idempotency |
| Document database | Flexible schema, convenient nested metadata storage | Transactions and consistency depend on product/config; relationships need careful design | Highly variable metadata, per-service documents |
| Key-value store | Fast lookup by ID, simple operations | Complex queries and relationships are limited; transactions vary by product | Lookups, idempotency records, or well-keyed state |
| Distributed cache with persistence | Fast access, shared across nodes, can support atomic operations | Persistence/replication have limits and require configuration; eviction remains a risk | Caches, controlled locks/leases, recoverable auxiliary data |
| Event log / message broker | Stores event sequences, decouples producers and workers, supports replay depending on platform | Does not replace a state-queryable database on its own; requires consumer offset and schema management | Outbox events, async tasks, audit streams |
| File or local disk | Simple for local data | Unsuitable for multiple replicas, failover, and ephemeral volumes | Local development or non-critical auxiliary data |

### Relational databases as a sensible default

For most service brokers, a relational database is a suitable starting point for lifecycle metadata. Instance, binding, and operation tables have clear relationships; unique constraints protect identifiers; transactions reserve internal resources before calling the provider.

PostgreSQL or MySQL can fulfill this model. Choose a system that the team can reliably operate, back up, monitor, upgrade, and recover.

### Document databases when metadata is genuinely flexible

Some brokers offer many service types with varying parameters and metadata. A document database can store configurations as flexible documents. However, identifier fields such as instance ID, binding ID, state, and operation ID still require appropriate indexes and constraints.

Do not choose a document database merely because OSB requests use JSON. The parts of data requiring transactions and uniqueness must still be clearly addressed.

### Distributed caches are not databases by default

Redis or a distributed caching system can share data across nodes, supporting TTLs and atomic commands. However, if eviction, persistence, replication, or failover configurations do not meet requirements, data can still be lost.

Use caches to speed up queries, not as the sole copy of service instances or bindings. If you decide to use a key-value system as the primary store, explicitly verify durability, durability acknowledgments, backup, restore, replication, and atomicity for your exact deployment configuration.

## 5. Schema design for instance, binding, and operation

A simple relational schema can start with three main tables.

### The service_instance table

~~~sql
CREATE TABLE service_instance (
    instance_id          VARCHAR(255) PRIMARY KEY,
    service_id           VARCHAR(255) NOT NULL,
    plan_id              VARCHAR(255) NOT NULL,
    organization_guid    VARCHAR(255),
    space_guid           VARCHAR(255),
    provider_resource_id VARCHAR(512),
    provider_region      VARCHAR(128),
    state                VARCHAR(32) NOT NULL,
    version              BIGINT NOT NULL DEFAULT 0,
    request_fingerprint  VARCHAR(128),
    policy_version       VARCHAR(128),
    created_at           TIMESTAMP NOT NULL,
    updated_at           TIMESTAMP NOT NULL
);
~~~

This table stores the instance identifier, service/plan, ownership scope, provider reference, and state. `provider_resource_id` may not exist yet while provisioning is in progress. `version` supports optimistic locking. `request_fingerprint` helps detect retries with differing content.

### The service_binding table

~~~sql
CREATE TABLE service_binding (
    instance_id            VARCHAR(255) NOT NULL,
    binding_id             VARCHAR(255) NOT NULL,
    consumer_id            VARCHAR(255),
    provider_binding_id    VARCHAR(512),
    credential_secret_ref  VARCHAR(1024),
    state                  VARCHAR(32) NOT NULL,
    request_fingerprint    VARCHAR(128) NOT NULL,
    expires_at             TIMESTAMP,
    created_at             TIMESTAMP NOT NULL,
    updated_at             TIMESTAMP NOT NULL,
    PRIMARY KEY (instance_id, binding_id),
    FOREIGN KEY (instance_id)
        REFERENCES service_instance(instance_id)
);
~~~

The binding table stores metadata and secret references. Never place plaintext passwords into regular columns. If the broker supports multiple binding types, you can add binding type, provider scope, or filtered metadata JSON.

### The broker_operation table

~~~sql
CREATE TABLE broker_operation (
    operation_id           VARCHAR(255) PRIMARY KEY,
    instance_id            VARCHAR(255) NOT NULL,
    operation_type         VARCHAR(32) NOT NULL,
    state                  VARCHAR(32) NOT NULL,
    provider_operation_id  VARCHAR(512),
    request_fingerprint    VARCHAR(128),
    failure_code           VARCHAR(128),
    started_at             TIMESTAMP NOT NULL,
    updated_at             TIMESTAMP NOT NULL,
    completed_at           TIMESTAMP
);
~~~

Operations store the progress of long-running actions like provision, update, and deprovision. You can add `binding_id` or `step_name` if operations attach to bindings or have multiple checkpoints.

The schema above is a starting example, not a mandatory schema of the OSB API. Column names, data types, and indexes should be adjusted according to your database, identifier lengths, and actual scale.

### Required indexes and constraints

- Primary key or unique constraint on `instance_id`.
- Composite primary key `(instance_id, binding_id)` or equivalent uniqueness rule.
- Index on `(state, updated_at)` to find stuck operations.
- Index on `provider_resource_id` if reconciliation by provider is needed.
- Index on `operation_type`, `state`, and `started_at` for workers.
- Foreign keys where the data model and deletion requirements allow.
- Unique constraint for idempotency keys within the appropriate scope.

Do not rely solely on checks in Java. Database constraints are the final line of defense when multiple replicas process requests concurrently.

## 6. Transactions and boundaries with provider APIs

A common design mistake is opening a database transaction and then calling the provider API while the transaction still holds locks. The provider can take several seconds or minutes; long transactions increase lock contention, connection usage, and timeout risks.

A database transaction also cannot automatically roll back side effects that occurred in an independent provider system. If the provider finishes creating a database but the broker transaction rolls back, the provider resource still exists.

A better approach:

1. In a short transaction, reserve the instance or binding ID.
2. Write the operation and outbox event if async execution is needed.
3. Commit.
4. Call the provider outside the transaction.
5. In a new transaction, save the provider result and update the state.
6. If the outcome is uncertain, mark UNKNOWN/RECONCILIATION_REQUIRED and query the provider before retrying.

~~~mermaid
sequenceDiagram
    participant API as Broker API
    participant DB as Durable database
    participant Worker
    participant Provider

    API->>DB: Transaction: reserve instance + operation + outbox
    DB-->>API: Commit
    API-->>API: Return accepted response if async is supported
    Worker->>DB: Claim pending outbox item
    Worker->>Provider: Provision with stable idempotency key
    Provider-->>Worker: Resource ID / provider operation
    Worker->>DB: Transaction: save result + update state
    DB-->>Worker: Commit
~~~

For synchronous operations, the handler can still wait for the provider and return a response upon completion. However, the reservation and state transitions should be recorded in short transactions before and after the provider call. Never keep a transaction open just to wait on network I/O.

## 7. Outbox to coordinate the database and workers

If the broker uses a queue or workers for long operations, avoid situations where the database records the operation but the message is not sent, or the message is sent but the database transaction rolls back.

The transactional outbox closes this gap by writing the event in the same transaction as business data:

~~~sql
CREATE TABLE broker_outbox (
    event_id       VARCHAR(255) PRIMARY KEY,
    aggregate_id   VARCHAR(255) NOT NULL,
    event_type     VARCHAR(128) NOT NULL,
    payload        TEXT NOT NULL,
    created_at     TIMESTAMP NOT NULL,
    published_at   TIMESTAMP
);
~~~

Flow:

1. The transaction creates the instance in the PROVISIONING state.
2. The same transaction writes the operation and outbox event.
3. Commit.
4. The publisher reads unpublished events and sends them to the queue.
5. After delivery confirmation, update `published_at`.
6. The worker receives the event and processes it idempotently.
7. The worker updates the operation and instance.

The publisher may resend an event if confirmation is lost. Therefore, the worker must recognize already-processed events or use a stable operation ID. An outbox provides at-least-once delivery in typical patterns; never assume a message is processed exactly once.

Not every broker needs a message queue from the start. With low volume and short tasks, a worker can poll the operation table. However, operation state still needs durable storage so the broker can recover after a restart.

## 8. Choosing a synchronous or reactive model for persistence

Spring Cloud Open Service Broker typically integrates with Spring WebFlux applications where service handlers return Reactor `Mono` or `Flux`. Persistence needs to align with this processing model.

There are two common approaches:

| Approach | Example technology | Notes |
|---|---|---|
| Reactive persistence | Spring Data R2DBC, reactive database drivers | Can keep the flow non-blocking from HTTP to database |
| Blocking persistence | Spring Data JPA/JDBC | Must manage blocking I/O properly when the app runs on WebFlux |

R2DBC fits well when you want to maintain a non-blocking reactive pipeline end-to-end. JPA/JDBC can still be used if the organization already has that foundation, but blocking repositories must not be called directly on event-loop threads. Blocking work can be isolated on an appropriate scheduler, while controlling connection pools and backpressure.

Do not pick R2DBC solely because handlers return `Mono`. Evaluate transaction support, driver maturity, required queries, migration tools, observability, and operational readiness. A well-structured JDBC system may still be a better fit than a reactive stack the operations team has not yet mastered.

### Example reactive repository

~~~java
public interface ServiceInstanceRepository
        extends ReactiveCrudRepository<ServiceInstanceEntity, String> {

    Mono<ServiceInstanceEntity> findByProviderResourceId(
        String providerResourceId);

    Flux<ServiceInstanceEntity> findByStateAndUpdatedAtBefore(
        String state,
        Instant cutoff);
}
~~~

This is an illustrative interface with Spring Data R2DBC. Appropriate entity mapping, schema migrations, and connection configuration are required. Query method names must match entity properties.

### Reactive transactions

When using R2DBC, reactive transactions must be managed via `TransactionalOperator` or Spring's corresponding reactive transaction mechanism. Do not use imperative transactions and assume they propagate automatically across threads in Reactor.

Conceptual example:

~~~java
public Mono<Reservation> reserve(
        ProvisionCommand command) {

    return transactionalOperator.transactional(
        repository.insertReservation(command)
            .flatMap(reservation ->
                operationRepository.insertProvisionOperation(
                    reservation)
                    .thenReturn(reservation)
            )
    );
}
~~~

The transaction here covers only short database operations. The provider call must take place after the transaction completes.

## 9. Optimistic locking and controlling concurrent updates

Multiple requests may target the same instance simultaneously: update, bind, unbind, or deprovision. The broker must protect state transitions so two conflicting operations cannot proceed together.

One approach is optimistic locking. The instance record has a `version` column. When updating, the statement only succeeds if `version` still matches the value the worker read:

~~~sql
UPDATE service_instance
SET state = 'UPDATING',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE instance_id = :instanceId
  AND version = :expectedVersion
  AND state = 'SUCCEEDED';
~~~

If the number of updated rows is 0, the state has changed or another operation won. The broker must re-read and decide whether to retry, return a conflict, or wait according to policy.

For operations requiring longer locks, do not hold a row lock across a network call. You can reserve the operation using state and a time-bounded lease; the worker sends heartbeats to extend the lease. When a worker dies, another worker takes over after confirming lease expiration and provider state.

### State machine as the source of rules

An internal state machine helps define valid state transitions:

~~~mermaid
stateDiagram-v2
    [*] --> PROVISIONING
    PROVISIONING --> SUCCEEDED
    PROVISIONING --> FAILED
    SUCCEEDED --> UPDATING
    UPDATING --> SUCCEEDED
    UPDATING --> UPDATE_FAILED
    SUCCEEDED --> DEPROVISIONING
    DEPROVISIONING --> DEPROVISIONED
    DEPROVISIONING --> DEPROVISION_FAILED
~~~

The state names above are internal examples. The OSB API specifies the behavior and responses the broker must provide; the application can use a more detailed state machine for orchestration. Each transition should have preconditions, an actor, and an audit event.

## 10. Storing idempotency for safe retries

The platform may retry provision, bind, or deprovision on timeouts. The broker needs to store traces of processed requests to detect retries.

An idempotency table may include:

~~~sql
CREATE TABLE broker_idempotency (
    scope_key           VARCHAR(512) PRIMARY KEY,
    request_fingerprint VARCHAR(128) NOT NULL,
    operation_id        VARCHAR(255),
    response_reference  VARCHAR(512),
    state               VARCHAR(32) NOT NULL,
    created_at          TIMESTAMP NOT NULL,
    expires_at          TIMESTAMP
);
~~~

`scope_key` can be a combination of operation type, instance ID, and binding ID depending on the action. `request_fingerprint` is computed from the normalized payload. Do not use request timestamps or correlation IDs as components that determine payload equivalence.

When receiving a request:

1. Compute the fingerprint.
2. Attempt to insert the idempotency record.
3. If the insert succeeds, the request is permitted to start.
4. If the key already exists, read the existing record.
5. Matching fingerprint: return the existing result/operation or wait on the current state.
6. Different fingerprint: return a conflict error per the contract.
7. Upon completion, update the response reference and state.

You do not need to store the entire response containing credentials in the idempotency table. Store a reference to the binding/secret record and reconstruct the response from the protected source.

The retention duration of idempotency records must be long enough to cover platform retries, operation execution time, and the reconciliation window. Do not delete the record merely because the operation just succeeded if an old request could still be resent.

## 11. Separating credentials from the business database

A service broker may handle usernames, passwords, access tokens, private keys, or certificates. Such data requires higher protection than ordinary metadata.

Do not store plaintext secrets in `service_binding`, operation payloads, outbox, or logs. Some options:

- Secret managers such as Vault or cloud secret management services.
- KMS and envelope encryption if ciphertext must be stored in the database.
- Per-tenant or per-instance encryption to limit blast radius.
- Store `credential_secret_ref` in the binding record instead of the secret value.
- Audit secret read, update, rotation, and revocation operations.

Outbox events also need filtering. Send only IDs, operation types, resource references, and non-sensitive data. Never place credentials in message payloads just because a worker needs them; use a secret reference and grant access based on the worker's identity.

### Secret rotation and backups

If the database contains ciphertext, database backups are still sensitive data. You must protect backups, KMS keys, and restore permissions. When deleting an instance or binding, the broker must handle both the secret reference and the actual secret according to retention policies.

If the secret manager only returns a secret once, the broker must store it securely before returning the first response to the platform. If responses need to be replayed on retries, the secret must be retrievable by binding ownership. A one-way hash is not sufficient to reconstruct the original password.

## 12. Catalog and cache differ from lifecycle data

The catalog can be built from static configuration, an administrative database, or an internal registry. Caching the catalog in memory can be appropriate because the data can be reloaded. However, the cache must have an invalidation mechanism when plans or capabilities change.

Service instances, bindings, and operations have a different lifecycle. They are transactional states that the broker must be able to recover after a restart.

| Data | Can be cached? | Primary data source should be |
|---|---|---|
| Catalog definitions | Yes, if versioned/invalidated | Versioned configuration or durable registry |
| Service instance | Read-through cache possible | Durable database |
| Binding metadata | Read-through cache possible | Durable database |
| Operation state | Cache only to assist queries | Durable database or event store with reliable projection |
| Provider resource status | Cache with TTL | Provider API combined with broker state |
| Credentials | Do not cache arbitrarily | Secret manager or encrypted secret store |
| Quota usage | Short-term cache possible | Authoritative quota source and reservation store |

If caching is used, define how cache misses, stale data, and invalidation behave. A stale cache must never cause the broker to reissue revoked credentials or allow updates on a deprovisioning instance.

## 13. Backup, restore, and disaster recovery

Durable storage is not just writing to a database. The broker must have a recovery plan when the database fails, a cloud region goes down, or data is accidentally deleted.

Aspects to define:

- **RPO (Recovery Point Objective)**: maximum acceptable data loss measured in time.
- **RTO (Recovery Time Objective)**: target time to restore service.
- Backup frequency and backup retention period.
- Point-in-time recovery mechanisms if the database supports them.
- Replication and failover.
- Backup encryption and key management.
- Procedures to restore into a clean environment.
- Reconciling provider resources after restore.

### Why does database restore require reconciliation?

Suppose the broker database is restored from a backup older than the provider state. The provider may have created an additional database or deleted a resource after the backup timestamp. The broker may lack the corresponding record or still think a resource exists.

After restoring, do not immediately process all requests as if state were accurate. You need to:

1. Start the broker in restricted mode if necessary.
2. Read in-progress instances and operations.
3. Query the provider using external references or stable tags.
4. Reconcile actual resources with broker records.
5. Recover missing operations or flag orphan resources.
6. Verify whether bindings and credentials are still valid.
7. Reopen full provisioning traffic only after reconciliation satisfies criteria.

Provider resources should have tags or external references containing the broker instance ID, without placing secrets or personal data in tags. This identifier helps locate resources when the broker loses part of its metadata.

## 14. Schema migration and data compatibility

The broker schema will evolve when adding capabilities, binding rotation, retention policies, or provider metadata. Migrations must be managed in a controlled manner.

Common principles:

- Use versioned migrations such as Flyway or Liquibase.
- Make backward-compatible changes whenever possible.
- Add nullable columns or columns with defaults before new code requires them.
- Backfill data in retryable batches.
- Drop old columns only after code and data no longer depend on them.
- Do not change the meaning of old states without a migration.
- Test upgrades from the current schema and restores from backups.

With a broker running multiple replicas during a rolling deployment, two application versions may access the database simultaneously. Migrations must remain compatible during the transition period; do not deploy schema changes that break old nodes before they are replaced.

Old instance data may also require policy snapshots. If a plan changes or is retired, the broker still needs to know which plan and policy applied when the instance was created to handle update, bind, and deprovision.

## 15. PersistenceService example in Spring

A service can orchestrate reserving the instance and creating the operation before calling the provider.

Abstraction example:

~~~java
public interface InstanceStateStore {
    Mono<ServiceInstance> find(String instanceId);

    Mono<Reservation> reserveProvision(
        ProvisionCommand command);

    Mono<ServiceInstance> markProvisioned(
        Reservation reservation,
        ProviderResource resource);

    Mono<ServiceInstance> markFailed(
        Reservation reservation,
        String safeFailureCode);
}
~~~

A conceptual implementation:

~~~java
@Service
public class ProvisioningStateService {

    private final InstanceStateStore stateStore;
    private final ProviderAdapter provider;

    public ProvisioningStateService(
            InstanceStateStore stateStore,
            ProviderAdapter provider) {
        this.stateStore = stateStore;
        this.provider = provider;
    }

    public Mono<ServiceInstance> provision(
            ProvisionCommand command) {

        return stateStore.reserveProvision(command)
            .flatMap(reservation -> {
                if (reservation.isExisting()) {
                    return Mono.just(reservation.instance());
                }

                return provider.provision(
                        command,
                        command.idempotencyKey())
                    .flatMap(resource ->
                        stateStore.markProvisioned(
                            reservation, resource))
                    .onErrorResume(error ->
                        stateStore.markFailed(
                                reservation,
                                safeFailureCode(error))
                            .then(Mono.error(error)));
            });
    }
}
~~~

This is an illustrative skeleton, not a built-in class in Spring Cloud Open Service Broker. `Repository`, `Reservation`, `ProviderAdapter`, and the models belong to the application. In production, you must distinguish definitive provider failures from timeouts with unknown outcomes; do not mark FAILED and recreate resources if the provider may have already provisioned successfully.

For long operations, replace the direct provider call with an outbox/worker. The OSB handler invokes this service and maps the result to a response per the contract. The persistence layer should not depend directly on the framework's HTTP request objects; use internal commands and entities for easier testing and provider replacement.

## 16. Testing persistence and recovery

Tests must verify that data survives restarts, multiple nodes observe the same state, and concurrent requests do not produce duplicate side effects.

| Scenario | Outcome to verify |
|---|---|
| Broker restarts after provision | Instance is still found |
| Subsequent request hits another node | That node reads the same instance state |
| Two provision requests for same instance ID | Unique constraint permits only one reservation |
| Two binds for same binding ID | Only one provider binding is created |
| Broker stops after provider success, before DB update | Reconciliation locates the provider resource |
| Worker restarts mid-operation | Operation resumes from checkpoint |
| Outbox event delivered twice | Worker processes idempotently |
| Cache cleared | Broker reloads from durable source |
| Database failover | Broker reconnects without losing committed state per durability contract |
| Restore from backup | Reconciliation detects discrepancies with provider |
| Schema migration | Legacy data preserved and nodes remain compatible during rolling deploy |
| Secret manager unavailable | Does not return fake credentials or create unrecoverable bindings |
| Stale operation | Monitoring detects it and reconciliation handles it |

Use Testcontainers or an appropriate test database to test repositories and constraints on the real database engine. Unit tests with mocked repositories cannot prove unique constraints, isolation levels, or database transaction behavior.

## 17. Common mistakes

**Using HashMap as a production data source.** Restarts or requests routed to another node lose state. Move instances, bindings, and operations to a durable store.

**Assuming ConcurrentHashMap guarantees idempotency.** It does not protect business transactions across multiple nodes or between the database and provider. Use unique constraints, reservations, and provider idempotency keys.

**Using a cache as the primary data source.** TTL or eviction can erase critical state. Caches should only accelerate reloadable data.

**Holding a database transaction open while calling the provider.** Long network calls hold locks and connections. Use short transactions before and after side effects.

**Storing plaintext credentials alongside metadata.** This expands the blast radius of leaks. Separate secrets into a secret manager or encrypted store.

**Backing up the database without testing restores.** Backups may miss decryption keys or diverge from provider state. Rehearse restores and reconciliation.

**Not using unique constraints.** Existence checks in Java do not prevent race conditions. Let the database enforce identifier uniqueness as the final barrier.

**Deleting operations immediately upon completion.** Loses history needed for retries, audits, and reconciliation. Apply retention policies to operation metadata instead of deleting arbitrarily.

**Assuming reactive means no transactions are needed.** Reactive changes how I/O executes, not the requirements for atomicity and consistency. Use the transaction manager matching your driver.

## 18. Selection principles for Spring Cloud Service Broker

For a broker running one or more replicas, use a durable data store as the source of truth for service instances, bindings, operations, and idempotency. A relational database is typically a strong fit because it provides transactions, unique constraints, and clear reconciliation queries. You can supplement it with a message queue for long jobs, a cache for speed, and a secret manager to protect credentials.

Maintain a clear boundary between lifecycle metadata and secrets. Record state before calling the provider, never hold transactions open across network calls, use an outbox when coordinating database and workers, and use stable idempotency keys to handle retries. When the provider returns an uncertain result or the broker recovers from backup, reconciliation must align internal records with actual resources.

In-memory storage remains useful for tests, demos, and regenerable caches. However, data that governs creating, authorizing, updating, and revoking resources must outlive a single JVM. Choosing the right data store enables the broker to recover from restarts, operate consistently across multiple nodes, and uphold its contracts with both the platform and providers.
