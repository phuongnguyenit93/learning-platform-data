# Choosing a Registry

The Event Publication Registry is the mechanism Spring Modulith uses to track delivery of application events to transactional listeners. The registry records which publications need to be processed, which listeners are the target recipients, and which publications have completed. When a listener fails or the application stops mid-flight, incomplete publications can be detected and recovered according to the mechanisms supported by your Spring Modulith version.

Choosing a registry is a decision about data durability, transactions, recoverability, and operations. For experimental applications or flows that do not need recovery across restarts, keeping state in memory may suffice. For production systems that must ensure events are not forgotten after a business transaction commits, choose a persistence implementation compatible with the application's data platform and transaction manager. In Spring Modulith, the registry tracks publications to listeners; it does not by itself replace an outbox, broker, or event store.

## 1. What problem does the registry solve?

Suppose the Order module commits an order and publishes `OrderConfirmed`. The Inventory module receives the event via `@ApplicationModuleListener` to reserve stock. The listener runs asynchronously after commit. If the process terminates while the listener is processing, the system needs to know whether the publication completed or remains unfinished in order to decide on recovery.

The registry tracks the state of each target publication. A single event may be delivered to multiple listeners, so completion state must be tied to each listener/target. When a listener finishes, its corresponding publication is marked complete. If it has not completed, the registry can provide information for operators to investigate and resubmit.

```mermaid
flowchart TD
    A[Order Transaction] --> B[Publish OrderConfirmed]
    B --> C[Registry records publication per listener]
    C --> D[Source transaction commits]
    D --> E[Inventory listener]
    D --> F[Billing listener]
    E --> G{Inventory completed?}
    F --> H{Billing completed?}
    G -->|Yes| I[Mark Inventory publication complete]
    G -->|No| J[Inventory publication incomplete]
    H -->|Yes| K[Mark Billing publication complete]
    H -->|No| L[Billing publication incomplete]
    J --> M[Investigate / resubmit per policy]
    L --> N[Investigate / resubmit per policy]
```

The registry helps answer: which listener has not completed which publication? It does not by itself answer why the listener failed, how far business side effects committed, or whether external systems have received the message. Those questions require logs, traces, metrics, inbox/outbox state, and broker status.

## 2. Distinguish the registry from other mechanisms

The term "registry" is sometimes conflated with an outbox, event store, or broker. They solve different problems.

| Mechanism | Primary responsibility | When needed |
| --- | --- | --- |
| Event Publication Registry | Tracks publications to transactional listeners inside the application and their completion status. | Need to know which listeners processed a publication and which publications remain incomplete. |
| Transactional Outbox | Writes messages to send externally within the same business transaction, then relays publication. | Need to avoid losing messages between database commit and broker publish. |
| Message broker | Stores/transports messages across processes, manages subscriptions, acknowledgements, and retention. | Consumers run independently or communication crosses process boundaries. |
| Event Store | Stores historical business events as a re-readable data source. | Need event sourcing, audit history, or long-term historical replay. |
| Consumer Inbox | Records events already applied by a consumer to prevent duplicate processing. | Delivery can repeat and side effects require idempotency. |

A system may need multiple mechanisms simultaneously. For example, Spring Modulith uses the registry for internal listeners, an outbox to forward events to a broker, and an inbox at external consumers to guard against duplicates. Do not choose one mechanism and expect it to solve every delivery guarantee.

## 3. Registry persistence options

Operationally, options can be categorized by where publication state is stored. Specific module names, dependencies, and integration capabilities must match the Spring Modulith version your project uses.

| Option | Characteristics | Appropriate when | Limitations to consider |
| --- | --- | --- | --- |
| In-memory | Publication state exists only in process memory. | Unit tests, isolated integration tests, demos, or flows that tolerate state loss on restart. | Cannot recover publications after process restart; state is not shared across instances. |
| JDBC / relational database | Publication state is stored in a relational database via the corresponding persistence module. | The application already uses a relational database and needs to tie publication state to business transactions. | Must manage schemas, indexes, transaction managers, connection pools, and retention. |
| MongoDB or supported document store | Publication state is stored using a persistence adapter for a document database. | The platform already operates MongoDB and transaction semantics meet requirements. | Must verify transaction support, replica set setup, indexes, write concern, and integration with the source transaction. |
| Custom repository | Custom persistence implemented via supported SPIs/extension points. | Special requirements exist that built-in adapters cannot meet. | Increases design, maintenance, concurrency testing, and upgrade compatibility costs. |

Do not pick in-memory for production solely because configuration is simple if the business requires not losing publications across restarts. Conversely, do not add a new database just for the registry if your existing relational store already meets the required durability and transaction needs.

## 4. Decision criteria

Before choosing an implementation, evaluate the following criteria:

1. **Durability:** must publications survive restarts, deployments, crashes, and failovers?
2. **Transaction atomicity:** can writing the publication participate in the same transaction as business changes?
3. **Deployment topology:** does the application run as a single instance or multiple instances, with rolling deployments and horizontal scaling?
4. **Data platform:** does the application already operate a relational database, MongoDB, or another data store?
5. **Recovery:** should incomplete publications be resubmitted automatically or through controlled operational procedures?
6. **Volume:** what is the publications-per-second rate, payload size, listener count, and record retention period?
7. **Operations:** does the operations team have backups, monitoring, schema migrations, and on-call support for that store?
8. **Security:** where are payloads stored, who can read them, and how are retention and data deletion managed?
9. **Consistency:** are consumers idempotent, and how does the system handle duplicates?
10. **Lifecycle:** when are completed publications cleaned up, how long are incomplete ones retained, and how are schema upgrades handled?

Registry durability must match the durability required by the business. If an order commits yet the event is not delivered after a restart, the system may leave the order inconsistent with Inventory or Billing. For critical flows, this is the practical reason to choose a persistent registry.

## 5. When is in-memory sufficient?

In-memory is suitable when publication state only needs to live for the lifetime of a single process or during tests. For example:

- Unit tests verifying publishers and listeners.
- Short-lived application context tests that do not need recovery after JVM shutdown.
- Demos or prototypes without durability requirements.
- An event that triggers only non-critical side effects where losing events is acceptable.

In-memory is unsuitable if:

- The event represents committed business changes.
- Listeners update critical data in other modules.
- The application runs multiple instances and needs shared publication state.
- Restarts/deployments can happen before listeners finish.
- Audit, recovery, or SLA requirements apply to event processing.

In a multi-instance environment, each instance has its own memory. One instance cannot see publication state held in RAM by another instance. Therefore, in-memory is not an option for durable publication coordination across replicas.

## 6. When should you choose a JDBC registry?

JDBC is usually the natural choice when a Spring Modulith application already uses a relational database as its business data source. A key advantage is the ability to persist publication state within the same transaction ecosystem as business changes, when configured with the proper datasource and transaction manager.

Example flow:

1. The use case updates Order inside a transaction.
2. The application event is published.
3. The registry records publications to deliver to transactional listeners.
4. Transaction commit durably persists both business changes and publication records according to shared transaction configuration.
5. Listeners process after commit and the registry records completion.

If the source transaction rolls back, publication records belonging to that transaction must also roll back when the persistence adapter genuinely participates in the same transaction. This guarantee must be verified through configuration and integration tests, not merely assumed from the fact that both components use JDBC.

A JDBC registry fits when:

- A relational database is already standard application infrastructure.
- Clear transaction semantics are needed and operations already handles database backups/monitoring.
- Publication traffic fits within database capacity.
- Querying incomplete publications is needed to support operations.
- Adding a new storage system is undesirable.

Costs to account for:

- The publication table grows with the number of events multiplied by the number of transactional listeners.
- Indexes and cleanup can affect write/read performance.
- Sharing a connection pool with business workloads can create contention.
- Schema migrations and database permissions must be managed as application artifacts.
- Large payloads can increase storage footprint if the adapter serializes the event.

## 7. When should you choose MongoDB or a document store?

If the application already uses MongoDB as its primary data platform, a Spring Modulith-supported document store persistence adapter can help unify operational tooling and storage models.

Before choosing, verify:

- Whether your Spring Modulith version provides an appropriate official adapter.
- Whether publication writes participate in transactions alongside business changes.
- Whether the MongoDB cluster is configured to support transactions as required by the application.
- Whether write concern and durability meet RPO/RTO targets.
- Whether indexes for querying incomplete/completed records are created and maintained.
- Whether multiple instances can share the repository and handle concurrency safely.
- Whether backup/restore preserves consistency between business state and publication state.

Do not pick MongoDB merely because payloads are JSON. The deciding criteria remain transaction boundaries, durability, concurrency, and operational readiness. If business transactions live in a relational database while the registry lives in a separate document store, the two writes are not automatically atomic. In that case, carefully evaluate the risk of lost publications or orphaned publications.

## 8. When is a custom registry repository needed?

A custom implementation should only be chosen when built-in adapters cannot meet specific requirements, such as:

- An internal storage platform with a proprietary transaction contract.
- Specialized partitioning or tenant isolation policies.
- Integration with an organization-wide standardized persistence system.
- Specific encryption, auditing, or routing requirements unsupported by existing adapters.

Before building your own, define the full semantics the registry must uphold:

- Creating a publication record per transactional listener.
- Maintaining the link between event, listener target, and publication timestamp.
- Marking completion for the exact publication.
- Querying incomplete publications.
- Handling concurrent access from multiple application instances.
- Ensuring publications are not lost when the source transaction commits.
- Supporting serialization/schema evolution and reading older publications.
- Cleaning up completed publications without mistakenly deleting incomplete ones.

A custom repository can introduce subtle bugs in crash windows or under concurrency. You must test crash/restart, rollback, duplicate completion, multi-instance behavior, and upgrade compatibility. If you only want to change how dashboards display data, do not rewrite the persistence repository.

## 9. Registry and transaction manager

One of the most important criteria is whether the registry participates in the proper transaction boundary. If business state and publication records are written by two independent transactions, two failure modes arise:

**Business commits, but the publication is not saved:**

1. Order commits.
2. Registry write fails or the process terminates before writing.
3. No publication record remains to recover the listener.

**Publication is saved, but business rolls back:**

1. Registry writes the publication in a separate transaction.
2. The Order transaction rolls back.
3. Listeners may receive an event describing a change that never committed.

Therefore, with a JDBC registry, prefer configuring publication records to participate in the source transaction when the architecture and adapter support it. If using a separate store, do not assume atomicity; use a transactional outbox, coordination protocol, or appropriate reconciliation mechanism.

`@ApplicationModuleListener` processes events after commit in the listener's own transaction according to Spring Modulith semantics. The listener transaction and source transaction are two separate boundaries. The registry helps track listener completion; it does not turn every non-database side effect into a distributed transaction.

## 10. Registry in multi-instance applications

Applications running multiple replicas need a shared, durable source of publication state. If each instance keeps its own registry in RAM, restarts or request routing can cause loss of publication visibility.

When using a persistent registry:

- All instances must point to the same logical repository and schema.
- Transaction manager configuration must align with business transactions.
- Query/resubmit mechanisms must handle concurrency when multiple operators or workers act simultaneously.
- Prevent two instances from resubmitting the same publication simultaneously if the API/mechanism does not enforce coordination.
- Monitor connection pools, lock contention, and query latency.
- Backup/restore must preserve publication state alongside related business data.

Do not treat a persistent registry as a general-purpose distributed lock or scheduler. If work needs to be coordinated across multiple workers, use a locking/claiming mechanism or a job scheduler designed for that purpose.

## 11. Scale and performance

One event can generate multiple publication records if there are multiple transactional listeners. Estimate record count:

\[
N_{records} \approx N_{events} \times N_{transactional\ listeners}
\]

This is an initial estimate; actual record counts also depend on registered listeners, filters, and implementation. At high event rates, the registry can generate significant write load.

Evaluate:

- Average and peak events per second.
- Transactional listeners per event type.
- Serialized payload size.
- Ratio of completed vs. incomplete publications.
- Retention duration for completed publications.
- Frequency of operational queries and resubmissions.
- Impact on database connection pools, indexes, and vacuum/compaction depending on the store.

Do not enlarge connection pools or add partitions merely to mask slow queries. Measure write latency, cleanup latency, and oldest incomplete age before scaling capacity.

## 12. Retention and cleanup

The registry must retain incomplete publications long enough for recovery and investigation. Completed publications can be purged per policy, but retention must fit audit, support, and recovery needs.

A policy should define:

- How long incomplete publications are kept and who has authority to resolve them.
- How long completed publications are retained.
- Whether audit metadata must be retained after deleting payloads.
- How long backups keep records and what the restore procedure is.
- How sensitive data in events is protected/deleted.
- Whether cleanup runs in batches, is rate-limited, and emits metrics.

Do not delete an incomplete publication simply because it is old. Before purging, determine whether the listener already produced side effects and whether another recovery source exists. Likewise, do not use the registry as an indefinite historical event archive; if long-term replay is needed, design a dedicated event store/archive.

## 13. Security of payloads stored in the registry

Depending on the persistence adapter, the registry may store event payloads or sufficient details to recover listeners. Choosing a registry is therefore also a decision about where event data resides.

- Minimize event payloads prior to publishing.
- Protect the database/collection with least-privilege access controls.
- Use encryption at rest and backup protection aligned with platform policies.
- Do not store passwords, tokens, private keys, or credentials inside events.
- Avoid logging full publication payloads during investigations.
- Set retention and deletion procedures suitable for sensitive data.
- Audit view, resubmit, and cleanup operations if data has a high classification level.

Do not assume the registry only stores event IDs and status. Inspect the actual serializer/persistence adapter to know what payload data is kept and for how long.

## 14. Does the registry replace an outbox?

No. The Event Publication Registry tracks publications to Spring Modulith transactional listeners. An outbox solves reliably transferring messages from a database transaction to external systems such as Kafka or RabbitMQ.

If the application must ensure database changes and broker publish requests are recorded together, a transactional outbox is usually the right pattern. A relay reads the outbox and publishes messages; the relay needs idempotency because it may republish if it crashes before marking records sent.

A registry can coexist with an outbox:

1. A domain event is published inside the application.
2. Internal listeners are tracked by the registry.
3. An integration listener writes an outbox record within an appropriate transaction.
4. A relay delivers the outbox record to the broker.
5. External consumers use an inbox/idempotency to handle duplicates.

Do not assume the broker received a message just because internal publication completed. Those are two distinct stages requiring separate metrics and state.

## 15. Does the registry replace an event store?

No. The registry focuses on publication delivery status, especially incomplete publications. An event store persists historical business events as a queryable/replayable data source.

If you need to rebuild projections months later, audit history, or run migrations from full event logs, use an event store, broker retention, or an archive designed for that goal. Do not rely on the registry to preserve every completed event; registry retention/cleanup may purge completed publications.

## 16. Registry selection workflow

You can use the following decision flow:

```mermaid
flowchart TD
    A[Need publication recovery after restart?] -->|No| B[In-memory may be sufficient]
    A -->|Yes| C[Choose a persistent registry]
    C --> D[Business transactions use a relational DB?]
    D -->|Yes| E[Supported JDBC adapter]
    D -->|No| F[Other store has a supported adapter?]
    F -->|Yes| G[Evaluate adapter transactions and durability]
    F -->|No| H[Evaluate custom repository or adjust architecture]
    E --> I[Verify shared transaction manager, schema, retention]
    G --> I
    H --> J[Test crash, rollback, and concurrency]
    I --> K[Test crash, rollback, and concurrency]
    J --> L[Finalize runbook and monitoring]
    K --> L
```

The decision sequence should be:

1. Determine whether durability across restarts is required.
2. Identify the source transaction and current store.
3. Select an official adapter compatible with your Spring Modulith version.
4. Verify atomicity, multi-instance behavior, and recovery.
5. Estimate volume, retention, and operational cost.
6. Test failure modes before going to production.

## 17. Examples of typical decisions

| Context | Usually reasonable choice | Reason |
| --- | --- | --- |
| Listener unit test | In-memory/test fixture | No persistence across restarts needed. |
| Single-instance prototype, non-critical events | In-memory may be acceptable | Simple, but explicitly document that losing publications on restart is acceptable. |
| Production app using PostgreSQL and critical business events | JDBC registry | Reuses existing relational platform; can tie publications to transactions when configured properly. |
| App using MongoDB as primary transaction store | Supported MongoDB adapter | Keeps persistence close to the existing data platform, after verifying transaction semantics. |
| Need reliable Kafka message delivery | Internal registry plus suitable outbox/relay | Two mechanisms protect two distinct boundaries. |
| Need multi-month historical replay | Dedicated event store/archive, registry for listeners | The registry is not a long-term history store. |
| Specialized persistence infrastructure | Custom repository only when necessary | Choose only after evaluating maintenance costs and testing semantics. |

These are directional guidelines, not rigid rules. Final decisions must be grounded in durability requirements, transaction boundaries, dependency versions, and operational capabilities of your system.

## 18. Testing the registry before production

Do not merely verify that the application starts cleanly. An integration test suite must confirm key failure modes:

1. When the source transaction commits, required publications are persisted.
2. When the source transaction rolls back, no publications remain for events from rolled-back changes.
3. When a listener completes, the corresponding publication is marked completed.
4. When a listener fails, the publication is not marked completed.
5. Process restarts do not lose incomplete publications with a persistent adapter.
6. Resubmitting incomplete publications works via the supported API/mechanism.
7. Multiple listeners maintain independent publication states.
8. Multiple instances do not lose or falsely complete publications.
9. Cleanup does not delete incomplete publications needing recovery.
10. The serializer can read older events still inside the retry window.

Test against a real database or Testcontainers when verifying transactions, unique constraints, locking, and restart behavior. Mock repositories cannot prove that a persistence adapter behaves properly across a crash window.

## 19. Observability and alerting

Essential operational metrics include:

- Current incomplete publication count.
- Age of the oldest incomplete publication.
- Completed publication count and cleanup rate.
- Listener processing success/failure counts and latency.
- Retries scheduled/executed/exhausted if the application has a retry coordinator.
- Database write/query latency and persistence errors.
- Count of publications failing deserialization after deployments/schema changes.

Metric labels should be low-cardinality dimensions such as listener, event type, and outcome. Do not use event ID, aggregate ID, or exception messages as tags. Put specific identifiers in controlled logs/traces.

Alert when incomplete publications exceed age SLOs, counts grow continuously, registry queries fail, or the database nears capacity. If the collector fails to query the registry, report collector error status; do not emit false zeros.

## 20. Common mistakes when choosing a registry

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Using in-memory for flows requiring durability | Restarts can lose publication state. | Choose a persistent adapter and test restarts. |
| Picking a store separate from the source transaction without evaluating atomicity | Business commits and publication writes can diverge. | Verify the transaction manager or use an appropriate outbox/coordination. |
| Assuming the registry guarantees broker delivery | Externalization or consumer failures may go unnoticed. | Monitor outbox, broker, and consumers separately. |
| Using the registry as an event store | No complete history after cleanup. | Use an event store/archive for long-term replay. |
| Not designing retention | Tables/collections grow unbounded or incomplete records get deleted accidentally. | Establish cleanup policies, metrics, and audits. |
| Assuming a persistent registry prevents duplicate side effects by itself | Listeners may commit before completion is recorded and crash. | Make consumers idempotent via an inbox/unique key. |
| Writing a custom repository too early | Increases concurrency and upgrade risk. | Prefer supported adapters; customize only with strong justification. |

## 21. Decision checklist

- [ ] Identified which publications need tracking and which transactional listeners are targets.
- [ ] Defined durability requirements across restarts/deployments.
- [ ] Distinguished the registry from outbox, broker, event store, and inbox.
- [ ] Selected an adapter compatible with the Spring Modulith version.
- [ ] Verified the registry participates in the source transaction as required.
- [ ] Evaluated multi-instance behavior, concurrency, and failover.
- [ ] Estimated event volume, listener count, and payload size.
- [ ] Defined retention/cleanup and backup/restore policies.
- [ ] Protected payloads and registry access permissions.
- [ ] Ensured consumers have idempotency for crash windows and resubmissions.
- [ ] Built integration tests for commit, rollback, listener failure, and restart.
- [ ] Established metrics, alerts, investigation runbooks, and resubmission procedures.

Choosing the right registry starts with the requirement to recover publications after a transaction commit. In-memory may suffice for tests or flows that tolerate state loss; a persistent registry fits production workloads requiring publication tracking across restarts. JDBC is usually the natural choice when an existing relational database and transaction manager meet requirements; document stores or custom repositories must be evaluated on transactions, durability, and operational readiness. In Spring Modulith, the registry tracks listener publications; an outbox protects broker delivery, an inbox protects consumers from duplicates, and an event store retains long-term history. Separating these responsibilities clearly helps choose a simple architecture that still meets the reliability the business demands.
