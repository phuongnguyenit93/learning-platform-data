# Event Flow Diagrams

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events allow modules to exchange business information without directly depending on each other's implementation. When a system has many producers, listeners, transactions, publication registries, and brokers, reading individual classes alone makes it hard to see the full path of an event. An **event flow diagram** describes where an event is created, which boundaries it crosses, who handles it, when data is committed, and what happens when a step fails.

A good diagram helps developers, reviewers, and operators quickly answer key questions: who emits the event, who receives it, whether the listener runs synchronously or asynchronously, whether the event is processed only after commit, where publications are stored, whether messages pass through a broker, at which layer retries occur, and how duplicate deliveries are detected.

The diagram must accurately represent the running architecture. It is documentation of flows and responsibilities, not a generic illustration for all event-driven systems. Start from a specific use case, draw meaningful boundaries, and add the failure branches that affect business correctness.

## 1. What questions does an event flow diagram answer?

An event flow typically needs to present six groups of information:

1. **Emission source:** Which use case, domain operation, or adapter creates the event?
2. **Path:** Is the event published within the application context, via the registry, or externalized to a broker?
3. **Timing:** Does the listener run immediately, after commit, or on a separate executor?
4. **Receivers:** Which module, listener, or consumer owns processing?
5. **Reliability:** How are failures retried, recorded as publications, redelivered, or routed to a DLQ?
6. **Observability:** Which `eventId`, `correlationId`, traces, and states help track the flow?

Not every diagram needs all details. An overview diagram might show only modules and event directions. A sequence diagram for a use case needs to show interaction order. An operational diagram should focus on retries, acknowledgments, backlogs, and recovery points.

Before drawing, write a single sentence describing the goal. For example: "Describe how `OrderConfirmed` is emitted after an order commits, Inventory reserves stock, and Notification sends a notice via a broker." This sentence defines the scope and prevents the diagram from turning into a map of the entire system.

## 2. Distinguishing event, command, and message

Diagrams must use accurate terminology because each term represents a different responsibility:

| Element | Meaning | Primary question |
|---|---|---|
| Command | Request for a component to perform an action | Who is asked to do what? |
| Domain event | Fact that occurred within the domain | What happened? |
| Application event | Notification inside the application context | Which components in the application need to know? |
| Integration event | Event contract published across a boundary | What data does an independent consumer receive? |
| Message | Unit of data delivered by a transport | Which queue/topic is the message on? |
| Publication | A single event delivery to a listener or adapter | Has the listener completed? |

A domain event is not necessarily sent to a broker. An application event may only be received by internal listeners. An integration event can be constructed from a domain event through a mapper to avoid exposing entities or internal data.

In the diagram, explicitly show when an event is converted into an integration message. Do not merge the publisher, event bus, externalization adapter, and broker into a single block if they have different transaction or failure semantics.

## 3. Choosing the diagram type for the purpose

Each diagram type answers a different question:

| Diagram type | Used to describe | When to use |
|---|---|---|
| Context/flowchart | Modules and boundaries exchanging events | Introducing architecture or ownership |
| Sequence diagram | Order of publish, commit, listener, and ACK | Explaining a specific use case |
| State diagram | Publication/message lifecycle | Retries, incomplete state, DLQ, and recovery |
| Deployment/topology | Brokers, exchanges, queues, topics, consumer groups | Operations and deployment |
| Data flow | Where payloads travel and where they are stored | Security, retention, and data lineage |

Do not use a single flowchart to express everything. If chronological order matters, a sequence diagram is usually clearer. If state can transition through retries or quarantine, a state diagram is better suited. If exchanges, queues, and routing keys must be shown, add a topology view.

You can use one overview diagram and one or two detailed diagrams for critical flows. Each diagram should have a title, scope, assumptions, and a brief legend.

## 4. Basic components in a Spring Modulith event flow

An internal event flow may consist of the following components:

- **Producer module:** The module owning the use case and emitting the domain/application event.
- **Application event publisher:** The entry point for publishing events into the Spring application context.
- **Event multicaster:** Distributes events to registered listeners.
- **Transactional listener:** Receives events according to the configured transaction phase.
- **Application module listener:** A listener following Spring Modulith's mechanism, typically combining asynchronous and after-commit processing depending on configuration/version.
- **Event Publication Registry:** Tracks publications to transactional listeners and their completion status.
- **Externalization adapter:** Converts internal events into messages with the appropriate contract and destination.
- **Broker:** A transport such as RabbitMQ or Kafka.
- **Consumer module/service:** Receives messages and executes the use cases under its ownership.
- **Observability:** Logs, metrics, and traces linking the steps together.

Overview diagram:

~~~mermaid
flowchart LR
    subgraph Order["Order module"]
        U["Confirm order use case"]
        P["Publish OrderConfirmed"]
    end
    subgraph Spring["Spring application context"]
        M["Event multicaster"]
        R["Publication registry"]
        L1["Inventory listener"]
        L2["Externalization listener"]
    end
    subgraph Transport["Messaging boundary"]
        B["Broker"]
        C["Remote consumer"]
    end
    U --> P
    P --> M
    M --> R
    M --> L1
    M --> L2
    L2 --> B
    B --> C
~~~

This is a conceptual diagram. In a real application, the registry tracks publications belonging to eligible listeners; not every listener or every event is necessarily persisted in the same way. Adjust the blocks to match the actual listener types, adapters, and persistence in use.

## 5. Synchronous publish and listener flow in the same application context

When a standard listener is registered with the default Spring event multicaster, it may be invoked synchronously in the publishing thread. This means the publisher call may only return after the listener completes. If the listener throws an exception, the exception may propagate back to the caller depending on the dispatch mechanism and configuration.

~~~mermaid
sequenceDiagram
    participant U as Order use case
    participant P as ApplicationEventPublisher
    participant M as Event multicaster
    participant L as Inventory listener
    participant D as Inventory database
    U->>P: publish(OrderConfirmed)
    P->>M: Dispatch event
    M->>L: Invoke listener
    L->>D: Reserve inventory
    D-->>L: Result
    L-->>M: Return
    M-->>P: Dispatch complete
    P-->>U: Return
~~~

In a synchronous flow, listener execution time directly affects use case latency. A slow listener can prolong the request or transaction. If a listener fails, it is important to understand whether the exception rolls back the producer's transaction; that depends on the publish site, transaction boundary, and listener semantics.

Diagrams should explicitly note synchronous listeners if this is an important assumption. Do not infer that every application event is synchronous; an executor or multicaster configuration can change the behavior.

## 6. Event flow after transaction commit

With a transactional event listener in the `AFTER_COMMIT` phase, the event is published within the transaction, but the listener becomes eligible to process it only after the transaction commits successfully. If the transaction rolls back, the `AFTER_COMMIT` callback is not executed.

~~~mermaid
sequenceDiagram
    participant U as Order service
    participant DB as Order database
    participant E as Event publisher
    participant R as Publication registry
    participant L as Inventory listener
    participant I as Inventory database
    U->>DB: Begin transaction
    U->>DB: Save confirmed order
    U->>E: Publish OrderConfirmed
    E->>R: Register listener publication
    U->>DB: Commit
    DB-->>U: Commit success
    R-->>L: Trigger eligible publication
    L->>I: Reserve inventory
    I-->>L: Commit inventory result
    L-->>R: Mark publication complete
~~~

This diagram illustrates the concept of transactional publication. The actual ordering and persistence details depend on the Spring Modulith configuration, transaction manager, and listener type. When documenting a specific application, verify against the actual configuration rather than assuming all listeners use the same phase.

Points to clarify:

- Is the event published before or after the source data commits?
- Is the publication durably persisted in the same transaction?
- Does the listener run after commit on the current thread or a different executor?
- How is the publication marked when the listener fails?
- Is there a mechanism to resubmit incomplete publications?
- Is the consumer idempotent when a publication is redelivered?

Do not describe an `AFTER_COMMIT` listener as part of the source transaction. Once the source transaction has committed, a failure in the listener cannot automatically roll back the already committed source data.

## 7. Rollback flow

An event flow diagram should show the transaction rollback branch, especially when events are processed only after commit.

~~~mermaid
sequenceDiagram
    participant U as Order service
    participant DB as Order database
    participant E as Event publisher
    participant L as AFTER_COMMIT listener
    U->>DB: Begin transaction
    U->>DB: Save order
    U->>E: Publish OrderConfirmed
    U->>DB: Commit attempt
    DB-->>U: Rollback
    Note over L: AFTER_COMMIT listener does not run
    Note over DB: Order change is not committed
~~~

If tests or documentation draw only the happy path, readers may mistakenly assume an event always triggers its listeners. Add a rollback branch whenever it affects invariants or represents an important operational question.

Also distinguish rollback from post-commit listener failure. Rollback means the source transaction did not commit; listener failure means source data committed, but the publication remains incomplete or the consumer did not finish processing.

## 8. Event Publication Registry in diagrams

The Event Publication Registry tracks publications to transactional listeners and determines whether a publication is completed or still incomplete. Diagrams should place the registry at the right boundary and tie it to listener publications rather than drawing it as a central broker for all events.

A conceptual lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> Registered: Event published
    Registered --> Processing: Listener eligible
    Processing --> Completed: Listener succeeds
    Processing --> Incomplete: Listener fails
    Incomplete --> Processing: Resubmit/retry
    Completed --> Retained: Keep for operational window
    Retained --> Purged: Cleanup policy
    Purged --> [*]
~~~

The states in the diagram are an explanatory model. Actual state names, management APIs, resubmit conditions, and cleanup depend on the Spring Modulith version and persistence adapter. Do not map illustrative state names onto a database schema if the application does not actually store those states.

When drawing the registry, show at least:

- Which listener a publication is created for.
- When the listener becomes eligible to receive the event.
- The listener outcome and how the publication is marked completed.
- The incomplete branch when a listener throws an exception or the process stops.
- The mechanism for observing and recovering incomplete publications.
- Retention and cleanup of completed publications.

## 9. Externalization flow via a broker

When an event needs to reach an independent system or service, an externalization adapter converts the internal event into an integration message. The message is sent to a broker, and the consumer then receives, deserializes, and invokes its own use case.

~~~mermaid
sequenceDiagram
    participant O as Order module
    participant A as Externalization adapter
    participant B as Broker
    participant C as Inventory consumer
    participant D as Inventory database
    O->>A: OrderConfirmed
    A->>A: Map to integration envelope
    A->>B: Publish message
    B-->>A: Broker confirmation
    B->>C: Deliver message
    C->>C: Validate and deserialize
    C->>D: Apply reservation
    D-->>C: Commit
    C-->>B: ACK/commit offset
~~~

This is a general flow. With RabbitMQ, consumers typically ACK/NACK deliveries using channel semantics. With Kafka, consumers typically manage offset commits; do not use a single generic ACK label that obscures semantic differences if the documentation focuses on a specific broker.

If the application uses a transactional outbox, add the outbox store and dispatcher to the diagram. If it uses an externalization listener managed by the registry, show the publication registry on the application side. Do not merge the two mechanisms into one block if the implementation uses only one of them or if they have different transaction boundaries.

## 10. Transactional outbox flow

A transactional outbox stores outbound messages in the same transaction as the business change. A dispatcher sends the message after commit. This avoids the scenario where the database commits successfully but the process stops before publishing the message.

~~~mermaid
sequenceDiagram
    participant S as Order service
    participant DB as Database
    participant O as Outbox table
    participant W as Dispatcher
    participant B as Broker
    S->>DB: Begin transaction
    S->>DB: Save order
    S->>O: Insert OrderConfirmed
    S->>DB: Commit
    DB-->>S: Commit success
    W->>O: Read pending message
    W->>B: Publish message
    B-->>W: Confirm
    W->>O: Mark sent
~~~

There is a critical failure window: the broker may have received the message, yet the dispatcher stops before marking the outbox row as `SENT`. Upon restart, the dispatcher can send the same message again. Therefore, an outbox typically provides at-least-once delivery, and consumers require deduplication/idempotency.

If a flow does not use an outbox, do not add an outbox table just because it is a popular pattern. Describe the module's actual persistence mechanism.

## 11. Retry, duplicate, and recovery flow

Retries can happen at multiple layers: listener invocation, publication resubmission, outbox dispatcher, broker redelivery, or consumer retry policies. Diagrams must clearly show who owns retries and the stop condition.

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant I as Inbox store
    participant D as Business database
    B->>C: Deliver event E-42
    C->>I: Claim event identity
    I-->>C: First delivery
    C->>D: Apply business change
    D-->>C: Commit
    Note over C,B: ACK is lost or process stops
    B->>C: Redeliver event E-42
    C->>I: Check event identity
    I-->>C: Already completed
    C-->>B: ACK duplicate
~~~

When duplicate delivery occurs, the consumer uses the event identity and an inbox/dedup store to avoid repeating business side effects. Without an inbox, another invariant or idempotency key must protect side effects.

A retry diagram should show:

- Retry triggers: timeout, transient exception, broker redelivery, or incomplete publication.
- Backoff and max attempt limits, if any.
- Where attempt state is stored.
- Conditions for routing to a DLQ/quarantine/manual review.
- How operators replay messages.
- The consumer's idempotency mechanism.

Do not draw an infinite retry loop without a stopping policy. Poison messages or contract errors will not resolve themselves through endless retries.

## 12. State diagram for messages and publications

Message transport and the publication registry have different lifecycles. Use two state diagrams if both need explanation.

The message lifecycle at a consumer can be modeled as:

~~~mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Validating
    Validating --> Processing: Contract valid
    Validating --> Quarantined: Invalid payload
    Processing --> Completed: Business transaction committed
    Processing --> Retryable: Transient failure
    Processing --> Failed: Permanent failure
    Retryable --> Received: Retry/redelivery
    Failed --> Quarantined: Retry exhausted
    Completed --> [*]
    Quarantined --> [*]
~~~

These are illustrative business/consumer states, not built-in states of RabbitMQ, Kafka, or Spring Modulith. Rename them to match the actual store and retry policy.

Do not conflate message ACK with the `Completed` state if the two steps can happen separately. A consumer can commit business data and then lose the ACK; the message will then be redelivered even though the business effect already completed. This is why deduplication should be shown explicitly in the flow.

## 13. Distinguishing commit and acknowledgment points

In an event flow diagram, commit points must be clearly labeled because they determine which data is durable when a failure occurs.

| Point | What is confirmed | What is not yet guaranteed |
|---|---|---|
| Producer DB commit | Source business change committed | Listener or broker has processed it |
| Publication persisted | Publication state recorded per registry mechanism | Consumer has completed business effects |
| Outbox commit | Outbound message saved alongside business data | Broker has received the message |
| Broker confirm | Broker acknowledged publish per transport semantics | Consumer has processed it |
| Consumer DB commit | Consumer business effects committed | ACK/offset recorded by broker |
| ACK/offset commit | Broker can advance to next message per transport semantics | All other downstream consumers finished |

Diagrams should use labels such as "DB commit", "broker confirm", "consumer commit", and "ACK/offset commit" instead of a generic "success" label. This helps readers pinpoint failure windows accurately.

## 14. Drawing failure paths per boundary

Each boundary has distinct failure modes and recovery mechanisms. The table below helps determine which branches belong in detailed diagrams:

| Boundary | Example failure | Action or state to show |
|---|---|---|
| Producer → database | Transaction rollback | No committed changes emitted |
| Publisher → listener | Listener exception | Exception propagation or incomplete publication |
| Registry → listener | Process stops before handling | Publication requires recovery per configuration |
| Outbox → broker | Broker unavailable | Keep pending, dispatcher retries |
| Broker → consumer | Consumer offline | Message remains in queue/topic per retention |
| Deserialize | Incompatible schema | Reject, quarantine, or DLQ |
| Consumer → database | Constraint/deadlock | Rollback, retry if appropriate |
| Consumer commit → ACK | ACK lost | Redelivery and deduplication |
| Consumer → external API | Timeout with unknown result | Idempotency key and reconciliation |

You do not need to put every rare failure into an overview diagram. Select failures that affect data correctness, duplicates, message loss, or recoverability. Detailed errors can be documented in a dedicated failure-handling diagram.

## 15. Event identity, correlation, and tracing

A flow spanning multiple modules or services requires identifiers to connect steps across logs and traces.

- **eventId:** Unique identifier of a single event.
- **correlationId:** Links operations belonging to the same business flow.
- **causationId:** Points to the message or command that caused the current event.
- **aggregateId:** The business entity involved.
- **aggregateVersion:** Aggregate version at the time of the event.
- **traceId/spanId:** Connects spans in distributed tracing.

For example, `OrderConfirmed` leads to `InventoryReserved`, then `ReservationFailed`. Each event has its own `eventId` while potentially sharing the same `correlationId`. The `causationId` of `InventoryReserved` may reference `OrderConfirmed` if contracts and tracing policies specify it.

In sequence diagrams, you can annotate key messages with `eventId` and `correlationId`. Never include customer emails, tokens, or sensitive payloads in labels. Diagrams should assist tracing using stable metadata without exposing data.

## 16. Drawing module ownership and dependency direction

An event flow diagram must show which module owns the data and use cases. A producer should not directly manipulate a consumer's internal repository. The consumer receives an event and invokes an application service in its own module.

Example:

~~~mermaid
flowchart LR
    subgraph Order["Order module"]
        O1["Confirm order"]
        O2["Order repository"]
        O3["OrderConfirmed"]
        O1 --> O2
        O1 --> O3
    end
    subgraph Inventory["Inventory module"]
        I1["Inventory event listener"]
        I2["Reserve inventory use case"]
        I3["Inventory repository"]
        I1 --> I2
        I2 --> I3
    end
    O3 -. "Published event contract" .-> I1
~~~

Dashed arrows represent event contracts, not direct calls to an implementation. This diagram emphasizes that Inventory owns the stock reservation decision and inventory data.

If a module has a direct dependency through a public API, draw it differently from event publication. Never use the same arrow style for method calls, events, and broker deliveries without a legend.

## 17. Security and data flow on diagrams

Events can cross multiple trust boundaries. Diagrams should highlight when payloads leave the application context, cross a network, enter a broker, or reach another service.

Include necessary details:

- Trust boundaries and network boundaries.
- Producer identity and consumer authorization.
- Event types or destinations permitted for publish/subscribe.
- Sensitive payload fields and minimization mechanisms.
- Encryption in transit/at rest, if applicable.
- Redaction, retention, and deletion procedures.
- Secrets or credentials managed outside the payload.

Never draw real tokens or secrets in a diagram. If a consumer needs to access object storage, show the service identity or authorization boundary rather than putting a long-lived signed URL in an example.

A security/data flow diagram can be separated from the business sequence diagram to avoid clutter. However, if an event leaves a module or application, at least mark the externalization point and consumer boundary.

## 18. Observability tied to each step in the flow

Operational diagrams should show which signals each step emits so on-call engineers can trace an event.

| Step | Logs/traces/metrics to include |
|---|---|
| Producer creates event | `eventType`, `eventId`, `aggregateId`, `schemaVersion` |
| Publish to context | publisher outcome, `correlationId`, trace context |
| Registry records publication | listener identifier, publication age/state |
| Externalization | destination, payload bytes, publish latency |
| Broker receives message | confirm/return, queue/topic, partition |
| Consumer receives message | delivery attempt, consumer version |
| Consumer processes | handler duration, result, exception category |
| Consumer completes | DB commit, ACK/offset outcome |
| Retry/DLQ | attempt, delay, reason, quarantine count |

Metrics should use low-cardinality tags such as `eventType`, logical destination, and controlled `consumerName`. `eventId` and `aggregateId` belong in logs/traces, not as high-cardinality metric tags.

When drawing a sequence diagram, you can add an `Observability` participant on the side to illustrate trace spans or log correlation. Do not turn observability into a business step that alters processing order; it is a signal accompanying boundaries.

## 19. Testing to verify diagram accuracy

A diagram is a testable hypothesis. Every major arrow or transition should link to a test or operational evidence.

| Diagram part | Appropriate test |
|---|---|
| Domain creates event | Unit test or application service test |
| Event dispatched to listener | Module test with Spring context |
| Module dependency | Spring Modulith architecture verification |
| `AFTER_COMMIT` | Transaction integration test with commit/rollback |
| Publication registry | Persistence and listener completion/recovery tests |
| Externalization adapter | Component/adapter test |
| Broker routing/ACK/redelivery | Broker integration test |
| Inbox/idempotency | Integration test with database constraints |
| Retry and DLQ | Retry policy and transport topology tests |
| End-to-end flow | Selected scenario tests for critical journeys |

Never treat a diagram as the sole proof that the system behaves that way. Cross-check listener annotations, executor configurations, transaction managers, registry persistence, adapters, and broker topology. When implementation changes, update the diagram in the same pull request or contract change.

## 20. Mermaid presentation conventions

Mermaid keeps diagrams alongside Markdown docs and makes them easy to review in Git. Apply consistent conventions:

- Flowchart: use blocks for modules, databases, brokers, and adapters; use labeled arrows for interaction types.
- Sequence diagram: participants are components with responsibilities; message labels start with a clear verb.
- State diagram: use only for states with specific transitions and conditions.
- Subgraph: group by module or trust boundary.
- Colors: use only with a legend and stable meaning.
- Naming: use event contract names or use cases, not temporary implementation class names.
- Scope: one diagram explains one use case or one perspective.
- Failure paths: use `alt`/`opt` or labeled branches to distinguish success, rollback, retry, and DLQ.

Example sequence diagram with success and failure branches:

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant R as Registry
    participant L as Listener
    participant DB as Consumer DB
    P->>R: Publish Event
    alt Listener succeeds
        R->>L: Invoke listener
        L->>DB: Apply business change
        DB-->>L: Commit
        L-->>R: Complete publication
    else Listener fails
        R->>L: Invoke listener
        L-->>R: Exception
        Note over R: Publication remains incomplete per configuration
    end
~~~

Use business-meaningful labels. Avoid participant names like `Service1`, `Handler2`, or `QueueA` unless a legend explains them. If a diagram gets long, split it into a context view and a sequence view instead of shrinking fonts or cramming many participants together.

## 21. Complete example: OrderConfirmed to Inventory and Notification

Suppose the Order module confirms an order within a transaction. After commit, the Inventory module receives `OrderConfirmed` to reserve stock; an externalization adapter sends an integration event to the Notification service.

Business flow:

1. Order service checks preconditions and saves the `CONFIRMED` state.
2. Order publishes `OrderConfirmed` inside the transaction.
3. The transaction commits successfully.
4. Inventory listener handles the event across the module boundary and records the reservation.
5. Externalization adapter converts the event into an integration envelope.
6. Broker receives the message and the Notification consumer sends the notice.
7. Each consumer records its outcome according to its appropriate idempotency mechanism.

~~~mermaid
sequenceDiagram
    participant U as Order use case
    participant ODB as Order DB
    participant E as Application event
    participant R as Publication registry
    participant I as Inventory listener
    participant IDB as Inventory DB
    participant X as Externalization adapter
    participant B as Broker
    participant N as Notification consumer
    U->>ODB: Save CONFIRMED
    U->>E: Publish OrderConfirmed
    E->>R: Register transactional publications
    U->>ODB: Commit
    R->>I: Invoke after commit
    I->>IDB: Reserve items
    IDB-->>I: Commit reservation
    I-->>R: Mark complete
    R->>X: Invoke externalization
    X->>B: Publish integration message
    B-->>X: Confirm
    B->>N: Deliver message
    N->>N: Send notification idempotently
    N-->>B: ACK/commit offset
~~~

The diagram above assumes the Inventory listener and externalization publication are managed under an appropriate transactional listener configuration. If externalization actually uses a separate outbox, replace the `Registry`/`Externalization` participants with an `Outbox table` and `Dispatcher`. If Notification is only an internal listener, remove the broker from the diagram.

Separate failure paths should also be drawn: Inventory reservation can fail after Order has committed; Notification can be redelivered; broker confirms can be lost; listeners can be resubmitted. Those scenarios are not addressed by a happy-path diagram alone.

## 22. Event flow diagram review checklist

Before adding a diagram to documentation or a pull request, check:

- [ ] Event names and module owners match the contract.
- [ ] Producer, listener, adapter, registry, and broker are clearly distinguished.
- [ ] Arrows accurately indicate the interaction type: method call, event publish, or message delivery.
- [ ] Transaction begin, commit, and rollback are placed accurately.
- [ ] Listener sync/async mode and transaction phase are described accurately.
- [ ] Publication registry appears only in flows that actually use it.
- [ ] Outbox is drawn only when the implementation has an outbox.
- [ ] Broker-specific ACK/offset semantics are not conflated.
- [ ] Retry, duplicates, DLQ, or recovery are shown where relevant.
- [ ] `eventId`/`correlationId`/trace context are sufficient for tracing.
- [ ] Trust boundaries and sensitive data are represented appropriately.
- [ ] The diagram links to verifying tests or configurations.
- [ ] The diagram's scope is focused enough for readers to follow.

## 23. Maintaining diagrams alongside architectural changes

Diagrams quickly lose value if created only once. Any change to event contracts, listener phases, module ownership, registry persistence, externalization adapters, broker topology, or retry policies can change the flow.

Update the diagram when:

- Adding or removing a producer/consumer.
- Changing event type, schema version, or routing destination.
- Switching a listener from synchronous to asynchronous.
- Changing a transaction phase or transaction manager.
- Adding an outbox, inbox, deduplication, or DLQ.
- Changing broker, exchange, queue, topic, or consumer group.
- Changing retry, resubmit, or replay behavior.
- Adding a trust boundary or modifying sensitive payload fields.

Place the diagram near the contract or use case description it explains. Record the owner, update date, and event version if needed. Avoid creating an isolated diagram document with no links to event definitions, listeners, or tests.

An event flow diagram is valuable when readers can see the true path, boundaries, transactions, and recovery behavior of an event. Distinguish internal events from integration messages, clearly show commit and listener phases, place the registry/outbox/broker where they actually operate, and add failure branches and tracing metadata. When verified by tests and updated alongside contracts, diagrams become reliable technical documentation for developing, reviewing, and operating Spring Modulith application events.
