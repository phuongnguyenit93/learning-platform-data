# Next Steps for Learning

Completing the **SPRING_MODULITH_APPLICATION_EVENTS** module equips you to organize inter-module communication using application events, emit and handle events, process after commit, track publications, retry, test, and observe event flows. The next step should apply these skills to a complete business workflow where multiple modules collaborate and part of the processing may run across a message broker or independent services.

A sound progression moves from a **modular monolith with reliable events** to a **resilient distributed event-driven system**. You do not need to move every event to Kafka right away. First prove that module boundaries and transactions are sound; then add durable storage, brokers, workflow orchestration, schema governance, and production operations.

## 1. Identify Existing Capabilities and Remaining Gaps

Before picking a new topic, check whether you can explain and practice the following:

- Decide when to use an event versus a service call or command.
- Place the event contract in the module that owns the business truth.
- Emit events inside an appropriate transaction and distinguish synchronous from after-commit processing.
- Explain the publication lifecycle and how to recover incomplete publications.
- Design idempotent listeners, bounded retries, and quarantine for unrecoverable errors.
- Test transaction rollbacks, listener failures, duplicates, and out-of-order events.
- Read traces, logs, and metrics to locate slow or failed events.
- Deploy a new version while still handling old events during the transition period.

If any area feels shaky, revisit the corresponding lesson and build a small example that can run, be tested, and be explained. Do not expand into a distributed system while an internal listener can still be marked successful even though its side effect was not persisted.

## 2. Choose a Learning Path Based on Goals

Beyond the application events foundation, there are three main directions. They can be combined, but pick one primary focus per stage.

| Direction | What to Study Deeply | When to Choose It |
|---|---|---|
| Reliable modular monolith | Module boundaries, transactions, publication registry, inbox/outbox, retries, and tests | When the application is still deployed as a single unit |
| Distributed messaging | Kafka, partitions, consumer groups, schema registry, delivery, and replay | When communication between independent processes or services is needed |
| Multi-step workflows | Sagas, process managers, timeouts, compensation, and reconciliation | When business logic coordinates multiple modules/services with long-lived state |

A well-designed system can keep most events internal within Spring Modulith and only externalize contracts that truly need sharing. Splitting into services should be driven by ownership, scaling, deployment, or fault-isolation needs—not simply because Kafka is available.

## 3. Recommended Roadmap

The sequence below increases complexity gradually while keeping every step verifiable:

| Stage | Next Topic | Expected Outcome |
|---:|---|---|
| 1 | Transactional outbox and inbox | Never lose publish intent and handle duplicates safely |
| 2 | Advanced Kafka producer/consumer | Understand partitions, keys, groups, offsets, retries, and DLTs |
| 3 | Event schema governance | Evolve contracts while keeping producers/consumers compatible |
| 4 | Sagas and process managers | Orchestrate multi-step workflows, timeouts, and compensation |
| 5 | Distributed tracing and reliability | Track events across services and handle backlogs |
| 6 | Resilience and production operations | Deploy, drain, replay, roll back, and recover from incidents |
| 7 | Architecture fitness and contract testing | Prevent invalid dependencies and catch breaking changes early |

You do not need to learn everything at once. Each stage should conclude with a tested change, a flow diagram, and a documented architectural decision.

## 4. Stage 1 — Transactional Outbox and Inbox

This step should be studied before externalizing events to a broker. The core problem is that a database transaction and sending a message to a broker normally do not share a single atomic transaction.

If the application commits an order and the process stops before sending the message, the system can lose the event. If the broker receives the message but the producer fails to receive the acknowledgment, the producer may resend and create duplicates.

A transactional outbox solves the producer side by recording the business change and the outbox record in the same database transaction:

~~~text
Begin database transaction
        |
        +---- Update business aggregate
        |
        +---- Insert outbox record
        |
        v
      Commit
        |
        v
Outbox publisher / CDC
        |
        v
      Broker
~~~

An inbox solves the consumer side by recording the processed event ID together with the business change in one transaction:

~~~text
Receive event
     |
     v
Begin transaction
     |
     +---- Insert inbox key (consumer, eventId)
     |
     +---- Apply business/projection change
     |
     v
   Commit
~~~

While studying this stage, clarify:

- Within which transaction is the outbox record created?
- Does the publisher claim records via locks or leases?
- When broker acknowledgment is uncertain, how do retries stay safe?
- Does the inbox have a unique constraint on consumer and event ID?
- Are inbox state and projection updates in the same transaction?
- When an event is quarantined or replayed, who is accountable?

The desired outcome is a producer that never loses publish intent and a consumer that can receive the same event multiple times without repeating side effects.

## 5. Stage 2 — Kafka and Distributed Messaging

After understanding outbox/inbox, study Kafka at the operational and semantic level, not just how to call a send API.

Topics to master:

- Topics, partitions, replicas, leaders, and retention.
- Message keys and ordering within a partition.
- Consumer groups, assignments, rebalances, and committed offsets.
- Producer acknowledgments, idempotence, and retries.
- Consumer acknowledgments, at-least-once delivery, and redelivery.
- Batch processing, backpressure, and consumer lag.
- Retry topics, dead-letter topics, and replay.
- ACLs, TLS, and credential management.

Mini-exercise: externalize an event like OrderConfirmed to a dedicated topic. Use order ID as the key if per-order ordering is required. Have the consumer write a projection to a database through an inbox; then intentionally stop the consumer mid-processing and verify the event is redelivered while the data changes only once.

Do not equate Kafka's producer idempotence with business idempotence. Producer idempotence helps curb duplicates caused by retries at the producer protocol level; consumers must still protect their own side effects.

## 6. Stage 3 — Schema Governance and Compatibility

When producers and consumers deploy independently, event payloads become versioned contracts. Learn how to:

- Distinguish schema compatibility from business semantic compatibility.
- Evaluate backward, forward, and full compatibility.
- Add optional fields with meaningful defaults.
- Rename fields or change types via dual-read/dual-write.
- Handle new enum values and unknown fields.
- Use a schema registry if the system needs centralized schema management.
- Upcast historical events to newer internal models.
- Manage topic versions and support windows for older contracts.

Exercise: evolve the OrderConfirmed event from a payload with only order ID to a payload containing amount and currency. Deploy tolerant consumers first, then deploy the producer emitting the new fields. Keep fixtures of the old schema to prove newer consumers still read historical data.

Do not remove old fields immediately after deploying the new producer. Scheduled consumers, replay jobs, or data pipelines may still need to read older events.

## 7. Stage 4 — Sagas and Process Managers

When a business process requires multiple modules or services to collaborate, a single event is not enough to describe overall progress. For example, an order fulfillment process might consist of:

~~~text
OrderPlaced
    |
    v
ReserveInventory
    |
    v
InventoryReserved
    |
    v
CapturePayment
    |
    v
PaymentCaptured
    |
    v
CreateShipment
    |
    v
OrderFulfilled
~~~

If inventory reservation fails, the process can reject the order. If payment fails after inventory was already reserved, an action must be issued to release inventory. This is business compensation, not a distributed database rollback across services.

Learn both organization styles:

- **Orchestration:** a process manager maintains workflow state and sends commands to each participant.
- **Choreography:** participants react to each other's events without a central coordinator.

Orchestration makes state, timeouts, and branching paths explicit; choreography reduces direct coordination but can make reaction chains harder to trace as participants grow. Choose based on workflow complexity and operational needs.

Exercise: build an order workflow with states PENDING, INVENTORY_RESERVED, PAYMENT_CAPTURED, COMPLETED, and COMPENSATING. Define timeouts, retries, compensation, reconciliation, and behavior when receiving duplicate or out-of-order events.

## 8. Stage 5 — Observability Across Producers and Consumers

When events cross multiple processes, per-service logs alone are insufficient to see the full journey. Combine:

- Trace context propagated via message headers.
- Stable event IDs for deduplication and history lookup.
- Correlation IDs to connect steps within a workflow.
- Causation IDs to identify the event or command that produced the next step.
- Low-cardinality metrics for throughput, failures, lag, and backlogs.
- Structured logs for querying individual events.
- Dashboards and alerts tied to each consumer's SLA.

Practice scenario: an order stalls after Inventory reserved stock but Payment has not completed. Use the correlation ID to locate related events, traces to pinpoint the slow step, metrics to inspect the backlog, and logs to see which retry policy was chosen.

Do not use trace IDs or event IDs as metric labels. Keep them in traces/logs; metrics should use event type, topic, consumer group, and outcome.

## 9. Stage 6 — Reliability and Production Operations

Once the pipeline works in test environments, learn to operate it when dependencies slow down, brokers experience disruptions, or new versions roll out.

Essential capabilities:

- Bounded retries with exponential backoff, jitter, and deadlines.
- Quarantine/DLT with replay runbooks.
- Circuit breakers and concurrency limits for overloaded dependencies.
- Consumer pause/resume and backpressure.
- Graceful shutdown and draining of in-flight handlers.
- Rolling/blue-green/canary deployments with compatible event contracts.
- Database expand-migrate-contract.
- Binary rollbacks without losing already-emitted events.
- Monitoring incomplete publications, outbox age, consumer lag, and DLT growth.

Exercise: simulate a broker outage lasting several minutes, continue accepting requests by persisting to the outbox, restore the broker, and verify the backlog drains. Then simulate a persistently failing consumer and demonstrate that the event is quarantined instead of retrying forever.

## 10. Stage 7 — Architecture Fitness and Contract Testing

As module counts grow, automate architectural rules so new changes do not erode boundaries.

Practice:

- Verify module dependencies and named interfaces.
- Prevent modules from accessing another module's internal packages.
- Detect dependency cycles.
- Test event contracts with versioned fixtures.
- Consumer-driven contract tests for independently integrated systems.
- Test schema compatibility in CI.
- Test failures and recovery with real databases/brokers or Testcontainers.
- Keep async tests deterministic using clocks, conditions, and timeouts.

The goal is turning architectural decisions into repeatable checks. A test that merely asserts a method was invoked is not enough to prove publications, broker acknowledgments, or committed side effects.

## 11. Recommended Capstone Project

A strong project to tie these stages together is **Order Fulfillment** with these modules:

| Module | Responsibility | Typical Events/Commands |
|---|---|---|
| Orders | Create and manage order lifecycle | OrderPlaced, OrderConfirmed |
| Inventory | Reserve and release stock | ReserveInventory, InventoryReserved, InventoryReleased |
| Payments | Capture and refund payments | CapturePayment, PaymentCaptured, PaymentFailed |
| Shipping | Create and track shipments | CreateShipment, ShipmentCreated |
| Notifications | Send notifications | OrderStatusChanged |
| Operations | Monitor errors and replay | EventQuarantined, ReplayRequested |

Implement iteratively:

1. Start with a modular monolith and verify module boundaries.
2. Use application events for committed internal occurrences.
3. Add publication tracking and idempotent listeners.
4. Add outbox/inbox before externalizing.
5. Externalize one or two contracts to Kafka.
6. Add schema versioning and consumer compatibility.
7. Use a process manager for workflows needing timeouts/compensation.
8. Add tracing, metrics, alerts, and dashboards.
9. Test restarts, duplicates, out-of-order events, broker outages, and replay.
10. Perform a rolling deployment with old and new versions coexisting.

Keep scope small in each iteration. You do not need to split every module into a microservice to complete the project; you can keep Orders and Inventory in the same application and externalize only one contract to learn distributed boundaries.

## 12. Artifacts to Produce After Each Stage

Each stage should leave concrete artifacts for review:

| Artifact | Contents |
|---|---|
| Event catalog | Event type, owner, producer, consumers, and contract version |
| Architecture diagram | Modules, brokers, topics, workflows, and dependencies |
| ADR | Rationale for choosing events, commands, outboxes, sagas, or topic versions |
| Contract fixtures | Sample payloads for each schema version |
| Failure matrix | Failure points, states to preserve, and recovery steps |
| Runbook | Retry, quarantine, replay, pause/resume, and rollback |
| Dashboard | Throughput, latency, incomplete publications, lag, and DLT |
| Test suite | Unit, integration, contract, recovery, and failure tests |

These artifacts help others understand the system without tracing through all source code. Update them in the same pull request whenever contracts or subscriptions change.

## 13. 6-Week Study Plan

If you want a time-boxed learning pace, you can divide it across six weeks:

| Week | Focus | Weekend Practice |
|---:|---|---|
| 1 | Transactional outbox/inbox | Producer writes outbox and consumer deduplicates |
| 2 | Kafka partitions, groups, offsets | Produce and consume keyed events; verify redelivery |
| 3 | Schema compatibility | Evolve payload while old and new consumers coexist |
| 4 | Sagas/process managers | Fulfill orders with timeouts and compensation |
| 5 | Tracing and reliability | Trace a failed event end-to-end across producer-consumer |
| 6 | Production rollout and recovery | Deploy two versions, drain, roll back, and replay |

Hold a review session each week: explain trade-offs, run failure scenarios, and update ADRs/runbooks. If time is tight, extend each stage; do not skip recovery testing just to stay on schedule.

## 14. Self-Assessment Criteria for Readiness

You are ready to move on to the next topic when you can independently implement and explain the following:

- Choose appropriately between events, commands, and queries based on semantics.
- Prove events do not trigger side effects when the source transaction rolls back.
- Explain how the publication registry, outbox, and inbox differ.
- Handle duplicates without creating duplicate side effects.
- Preserve per-aggregate ordering when business logic requires it.
- Deploy new producer/consumer versions while still reading older events.
- Coordinate multi-step workflows with timeouts and compensation.
- Locate a stuck event using event ID, correlation ID, traces, and metrics.
- Recover from a broker outage or process restart.
- Deploy changes without disrupting active consumers.

If a criterion is not met yet, pick the matching stage for extra practice instead of expanding the entire system.

## 15. Picking the Immediate Next Lesson After This Module

A practical starting sequence:

1. **Transactional outbox/inbox:** solidify durability and idempotency before sending events over the network.
2. **Kafka consumer reliability:** understand offsets, rebalances, retries, DLTs, and replay in a brokered environment.
3. **Sagas/process managers:** learn multi-step business orchestration and compensation.
4. **Schema evolution:** protect contracts when producers and consumers deploy independently.
5. **Distributed observability:** trace and measure events across services.
6. **Production operations:** deployments, draining, rollbacks, and backlog recovery.

If your goal is building a modular monolith, go deep on outbox/inbox, module boundaries, transactions, and architecture tests first. If your goal is integrating multiple systems, prioritize Kafka, schema governance, and consumer reliability. If business logic involves long-running multi-step workflows, prioritize sagas/process managers before splitting out more services.

The next step in learning is not piling more technologies onto the application. Pick one verifiable business workflow, extend it from internal events to distributed communication when needed, and prove the system remains accurate when errors, duplicates, restarts, and deployments occur. That is how knowledge of application events turns into the skill to design and operate a reliable event-driven system.
