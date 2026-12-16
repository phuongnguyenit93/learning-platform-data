# Choosing Test Boundaries from Component to System

A system can pass per-service tests yet still fail when services combine: timeouts stack up, retries amplify load, messages get lost between processes, or failover leaves data inconsistent. Conversely, running only end-to-end tests for the whole product makes defects hard to isolate, environments expensive, and results hard to reproduce. Reliability testing therefore requires choosing appropriate boundaries at multiple levels, from a single component to the entire system.

Test boundaries define what executes for real, what is replaced by simulation, which dependencies stay out of scope, and where outcomes are measured. Within the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, this choice supports verifying dependency failures, overload, SLIs/SLOs, soak runs, fault injection, failover, and RTO/RPO recovery. This lesson focuses on selecting test scope based on dependency paths and the risks users actually face.

## 1. Test Boundaries as Decisions About Scope and Evidence

A test boundary answers four questions:

- **What is the subject under test?** A function, module, service, group of services, deployment zone, or full user journey?
- **Which dependencies are real?** Are databases, message brokers, caches, DNS, networks, external providers, or other services run live or replaced with stubs/fakes/mocks?
- **Which conditions are controlled?** Load, data, time, network faults, node state, event ordering, and test start/end points.
- **Where is evidence measured?** At an interface, inside a service, across a user journey, or through post-recovery data reconciliation?

A boundary that is too narrow can miss interaction bugs. A boundary that is too wide makes root causes hard to pinpoint and raises cost per run. The goal is placing tests where representative faults can be produced and the impact requiring proof can be observed.

For example, testing a retry function alone can verify attempt counts and backoff. Only when combining a client with a slow dependency do you see whether retries keep requests within deadlines, exhaust connection pools, or amplify load. If you need to prove users still complete checkout, test wider to include payment, inventory, and order state.

## 2. Starting from Architecture and Dependency Paths

Before choosing boundaries, diagram the components participating in critical journeys. Note synchronous call flows, asynchronous event flows, state storage locations, and shared infrastructure.

```mermaid
flowchart LR
    U[User] --> G[API Gateway]
    G --> C[Checkout Service]
    C --> I[Inventory Service]
    C --> P[Payment Adapter]
    P --> X[Payment Provider]
    C --> O[Order Service]
    O --> DB[(Order Database)]
    O --> Q[Message Broker]
    Q --> W[Notification Worker]
    I --> IDB[(Inventory Database)]
```

For each dependency, record:

- Owner and operational boundary: internal team, shared platform, or external provider.
- Communication style: synchronous HTTP/gRPC, asynchronous event/queue, database, file, or other protocol.
- Contract: timeouts, retries, idempotency, schema, event ordering, consistency, and behavior when unavailable.
- Criticality: can the core flow continue when the dependency fails, or must it reject the operation?
- Shared resources: threads, connection pools, queues, CPU, memory, disk, network, and quotas.
- Observability: traces, metrics, logs, correlation IDs, sequences, replication lag, and system of record.

Pay special attention to indirect dependency paths. An API may not call the notification worker directly, yet the worker shares a database or broker with the checkout flow. Its background load can still raise latency or exhaust resources for the core feature.

## 3. Boundary Levels from Smallest to Largest

The levels below complement one another. Not every test needs to run at every level; choose levels based on hypothesis, risk, and required evidence.

| Test level | Execution scope | Suitable for verifying | Key limitations |
|---|---|---|---|
| Component/unit | One module, adapter, or in-process logic | Timeout calculation, retry budget, state machine, idempotency logic, local error handling | Does not prove real networks, brokers, or databases behave properly |
| Contract/API | Interface between two components, often checking both producer and consumer contracts | Schemas, statuses, deadlines, versions, backward compatibility, and error rules | Does not prove runtime topology and resources |
| Integration | One service with a real database, broker, cache, or specific dependency | Transactions, connection resets, duplicate events, persistence, retries, and consistency | Does not fully cover cross-service interactions |
| Service/subsystem | One service or core service group with key dependencies | Queues, pools, backpressure, circuit breakers, service-level SLIs, and nearby propagation | Full user journeys or multi-zone failover may remain untested |
| System/end-to-end | Full journey across multiple services and representative infrastructure | End-to-end SLIs/SLOs, user behavior, cross-system data, failover, and recovery | Slow runs, hard to pinpoint faults, complex data and environment needs |
| Production validation | Controlled canary, synthetic checks, or fault exercises on live systems | Environment drift, real configs, live traffic, and real dependencies | Risk of user impact; requires strict scope, bounds, and stop conditions |

**Component tests** work well for verifying many edge cases quickly and repeatably. For instance, passing different deadline values to verify retries never exceed total request time. Replacing dependencies with mocks enables reproducible fault injection, provided mocks accurately reflect real interfaces and semantics.

**Contract tests** guard boundaries between two teams or two services. They are especially valuable when one side changes schemas, timeouts, or error interpretations. Contract tests catch incompatible changes before full-system integration.

**Integration tests** bring a critical dependency into real scope—for example, running a service against a real database to verify transaction rollback, connection pooling, durability, and behavior during database restarts. This is where discrepancies between mocks and real systems surface.

**Service/subsystem tests** verify protective mechanisms across a group of components: circuit breakers, bulkheads, bounded queues, retry budgets, and load shedding. They reveal which dependency initiates failures and which resources are hit.

**System/end-to-end tests** prove user journeys meet SLIs/SLOs. This level is essential when outcomes span multiple services, multiple stores, or asynchronous workflows. Never use a single end-to-end test to replace all smaller tests.

## 4. Choosing Test Levels by Risk Type

An effective approach starts with the claim needing proof, then picks the smallest boundary that still contains the mechanism capable of producing the risk.

| Risk or hypothesis | Minimum boundary to consider | When to widen scope |
|---|---|---|
| Retries exceed deadline | Component test for retry policy and client adapter | Integration to measure real network and latency; system to assess user wait time |
| Incompatible event schema | Contract test between producer/consumer | Integration to verify real broker serialization, routing, and versions |
| Write ACKed yet not durable | Integration with database/broker and transaction boundary | End-to-end when reconciling business state across multiple services |
| Slow dependency exhausts workers | Service/subsystem with dependency and representative load | System when measuring impact on other journeys and overall SLOs |
| Replica lag causes stale reads | Integration with primary/replica and consistency checks | End-to-end when verifying read-after-write user experience |
| One node or zone is lost | Subsystem or system test with redundant topology | Production validation when test topology lacks production fidelity |
| Background job causes periodic degradation | Soak test across services and shared resources | System test when verifying impact across multiple journeys |
| Incident recovery | System/recovery exercise with representative data | Widen when proving RTO/RPO at zone or whole-system scale |

Do not choose boundaries solely by org charts or repository names. Boundaries must follow actual data flows and shared resources. Two services owned by different teams may belong in the same subsystem test if together they create a propagation risk.

## 5. Balancing Simulation and Real Dependencies

Mocks, stubs, and fakes provide controlled test conditions:

- **Stub:** returns predefined outputs to test how the caller handles responses.
- **Mock:** simulates a dependency and typically asserts expected calls or interactions.
- **Fake:** a lightweight implementation mimicking real dependency behavior, such as an in-memory repository.

They are valuable for triggering rare errors, timeouts, malformed responses, or reproducible event sequences. However, they can miss failures caused by DNS, TLS, connection pools, transaction isolation, disks, brokers, network partitions, quotas, or deployment configs.

Use simulation for well-bounded logic and real dependencies when risks depend on real infrastructure or protocol behavior. A sensible strategy is:

1. Verify logic and error branches quickly using component tests with simulated dependencies.
2. Verify interfaces with contract tests.
3. Run integration tests against real dependencies or behaviorally equivalent versions.
4. Test interactions and load at the service/subsystem level.
5. Run a compact end-to-end suite for critical journeys and failover/recovery scenarios.

Never assume a simulated dependency shares the limits, timing, or semantics of the live service. Explicitly document which dependencies are simulated in reports so readers understand conclusion limits.

## 6. Criteria Governing Test Boundaries

When choosing scope, evaluate these factors:

**Risk and impact severity.** Payment flows, confirmed data, authorization, and recoverability demand stronger evidence than supporting features. Higher risk requires testing at boundaries enclosing the entire path of data and state.

**Location of the failure mode.** If a bug lies in retry math, a component test may suffice. If the hypothesis is that retries exhaust another service's pool, scope must include client, dependency, and pool. If the hypothesis involves split-brain, topology needs multiple nodes and write-authority orchestration.

**Controllability.** Can faults be injected, load generated, timing controlled, tenants isolated, and state reset repeatably? If not, tests become hard to interpret and reproduce.

**Observability.** Can requests correlate via traces, queues be measured, nodes identified, data state inspected, and true service recovery time determined? A wide scope lacking proper signals produces hard-to-diagnose results.

**Representativeness.** Do topology, configuration, capacity, versions, data, and dependencies reflect the target environment closely enough? A single-node test cannot prove multi-zone failover capability.

**Cost and feedback speed.** Small tests run fast and suit every change; system tests consume heavy resources and can run on schedules or before major releases. High cost is never a reason to ignore risk; it is a reason to design a balanced coverage portfolio.

## 7. Setting Boundaries for Synchronous vs. Asynchronous Flows

For synchronous flows, boundaries follow request/response chains and deadlines. Measure end-to-end latency, per-hop timeouts, retries, connection pools, and fallback behavior. Total hop timeouts must align with user-facing deadlines; if every service sets its own timeout without propagating deadlines, requests can keep executing after the client gives up.

For asynchronous flows, boundaries must include producers, brokers, consumers, state stores, and retry/dead-letter handling. Confirming a producer sent successfully or a consumer received a message does not prove durable completion. Verify:

- Are events durably written and routed to the right partitions?
- Can consumers safely reprocess duplicates via idempotency?
- When are acks sent relative to data commits?
- How are queue lag, retry queues, and dead-letter queues bounded and observed?
- When a consumer stops or fails over, are queued events resumed without loss or duplicate outcomes?
- Can input events be reconciled against final business state?

Test boundaries must reach the completion point of the business contract. For a `PaymentConfirmed` event, completion may be when order state is saved and reconciled against the payment ledger—not when the broker reports a successful publish.

## 8. Building a Multi-Tier Testing Portfolio

A strong portfolio allocates tests by risk and required evidence rather than repeating identical scenarios across tiers without distinct goals.

```mermaid
flowchart TD
    A[User journeys and risks] --> B[Component and contract tests]
    B --> C[Integration tests with real dependencies]
    C --> D[Service/subsystem reliability tests]
    D --> E[System and end-to-end tests]
    E --> F[Controlled production validation]
    B --> G[Fast feedback and fault localization]
    C --> H[Verify protocols, persistence, and consistency]
    D --> I[Measure propagation, load, and safeguards]
    E --> J[Prove SLIs/SLOs, failover, and recovery]
    F --> K[Check real environment drift]
```

Example portfolio for checkout:

| Tier | Scenario | Evidence |
|---|---|---|
| Component | Retry policy stops when deadline expires; stable idempotency keys | Attempt count, elapsed time, logic outcome |
| Contract | Payment adapter handles timeouts, pending state, and provider schemas | Contract compatibility, error mapping, and versions |
| Integration | Order service writes database and publishes events via broker; restarts at different points | Transaction state, durable events, duplicate handling |
| Subsystem | Slow inventory under load; checkout bounds workers and retries | Queue depth, pool utilization, circuit breaker, p99 |
| System | Stop a node or make dependency unavailable in checkout journey | Accurate checkout rate, downtime, blast radius, SLI/SLO |
| Recovery | Restore node, replay events, and reconcile payment/orders | RTO/RPO, queue drain, zero lost or duplicate transactions |

Each test should answer one primary question. For example, component tests prove retry policy logic; integration tests prove database and broker durability; system tests prove users receive consistent state when a dependency breaks. Dividing roles this way avoids slow, overlapping wide tests.

## 9. Practical Example: Choosing Boundaries for Slow Inventory

Suppose checkout calls inventory to reserve stock, payment to collect funds, and order service to record the order. When inventory slows down, checkout requests can hold workers too long, retries add load, and users may resubmit actions. The team wants to prove inventory failures do not crash all of checkout, create duplicate orders, or charge payment without valid stock holds under business rules.

No single test proves every aspect. Split the questions across boundaries:

1. **Component:** verify timeouts, retry budgets, deadline propagation, and idempotency in the checkout client. Inject simulated latency to cover edge branches.
2. **Contract:** confirm inventory returns accurate semantics for `available`, `rejected`, `timeout`, and unknown status; check schema versions.
3. **Integration:** run checkout with real or equivalent inventory service and database; verify reservations use transactions/idempotency and do not duplicate when clients retry.
4. **Subsystem:** generate concurrent load and slow down inventory; observe worker pools, connections, queues, circuit breakers, and impact on unrelated requests.
5. **System:** run the end-to-end checkout journey with payment/orders; measure accurate completion rate, p95/p99, and affected user scope.
6. **Recovery:** restore inventory, process pending requests, reconcile reservations, payments, and orders; measure time for SLIs to return to target and verify RPO for confirmed writes.

Pass criteria must be defined upfront: checkout stays within agreed latency or error limits; operations create no duplicate reservations, orders, or payments; unrelated requests remain within SLO; post-recovery, queues drain per policy and data stays consistent. If component tests pass while subsystem tests exhaust workers, fix the mechanism at the interaction boundary instead of declaring full reliability achieved.

## 10. Template for Describing Test Boundaries and Plans

The template below helps document the scope and conclusion limits of a scenario. Replace values to fit actual architecture.

```yaml
reliability_test:
  journey: checkout
  objective: contain_inventory_dependency_latency
  boundary:
    level: service-subsystem
    included:
      - checkout-service
      - inventory-service
      - checkout-worker-pool
    simulated:
      - payment-provider
    excluded:
      - notification-worker
  dependencies:
    protocol: synchronous-http
    timeout: approved_deadline
    retry_budget: approved_limit
  injected_fault:
    target: inventory-service
    condition: controlled_latency
    duration: approved_window
  measurements:
    - checkout_success_rate
    - checkout_p99
    - worker_pool_utilization
    - queue_depth
    - reservation_order_consistency
  recovery:
    service_restore_target: approved_rto
    data_loss_target: approved_rpo
  limitations:
    - payment_provider_is_simulated
```

In test reports, clearly state what ran live, what was simulated, topology, versions, load, data, faults, measurement windows, and SLIs/SLOs. Also note limitations preventing broader claims. For instance, if the payment provider was simulated, the test does not prove real provider quotas, TLS, rate limits, or failover behavior.

## 11. Common Mistakes When Choosing Boundaries

- **Testing only individual services in isolation.** Misses bugs from timeouts, retries, shared resources, and cross-service state.
- **Testing only end-to-end.** Slow execution, hard root-cause localization, and poor coverage of rare failure branches.
- **Mocking every dependency.** Fails to catch networking, persistence, transaction, quota, and real config discrepancies.
- **Using environments far smaller than production.** Cannot draw valid conclusions about capacity, queues, fan-out, or failover when topology and load diverge sharply.
- **Failing to document simulated dependencies.** Readers may mistakenly assume real providers or infrastructure were covered.
- **Picking scope along team boundaries.** Failures spread across teams and shared resources; tests must follow real dependency paths.
- **Skipping post-test data checks.** Healthy endpoints do not prove transactions, events, replicas, and queues are consistent.
- **Omitting stop and recovery criteria.** Broad fault injection can exceed intended blast radius without bounds and stop triggers.

Choosing good test boundaries means picking the smallest scope that reproduces the risk mechanism alongside a scope wide enough to prove user impact. Combining component, contract, integration, subsystem, system, and recovery tests builds evidence from interfaces to final journeys. When each tier has a distinct purpose, reliability testing both localizes defects rapidly and proves SLIs/SLOs, dependency isolation, and post-failover data correctness.
