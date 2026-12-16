# Identifying What Must Be Retested Against Real Dependencies

Test doubles such as stubs, mocks, or fakes help verify a component in a fast, controllable environment. However, passing tests with simulated dependencies do not prove the component integrates properly with real databases, message brokers, HTTP services, or external systems. Doubles simulate only the behaviors configured by the test author; they can overlook differences in protocols, transactions, serialization, event ordering, timeouts, retries, or constraints of real dependencies.

Therefore, you must determine **which behaviors must be retested against real dependencies**. Not every test needs to run on the full real system. Locate the boundaries where behavior depends on implementation characteristics of the dependency, evaluate the risk of inaccurate simulation, and design a targeted set of contract/integration tests to verify those points.

In **VALIDATION_TESTING_TEST_DESIGN**, a test case needs clear inputs, expected results, and traceability to requirements. This article explains how to distinguish what can be verified with doubles from what requires real dependencies, how to prioritize by risk, and how to design controlled retests for databases, message brokers, and external services.

## 1. What Do Test Doubles Prove?

A test double is an object or component substituting for a real dependency in a test. It allows controlling inputs, outputs, and errors to verify the logic of the component under consideration.

| Double type | Role | Example |
|---|---|---|
| Dummy | Value passed in but unused in the test | An empty context to satisfy a function signature |
| Stub | Returns predefined results | Repository returning a known order |
| Mock | Checks expected interactions or calls | Verifying the adapter calls `publish(event)` once |
| Spy | Records calls while potentially executing behavior | Recording arguments sent to a fake gateway |
| Fake | Simple implementation with executable behavior | In-memory repository supporting save and query |

Doubles are useful when verifying:

- Component decision logic under known dependency outcomes.
- Handling of deliberately simulated errors, timeouts, or anomalous responses.
- Call counts, arguments, and interaction ordering the component must perform.
- Branches difficult to reproduce reliably with real dependencies.
- Edge cases where calling external systems is prohibitively costly.

However, a test double usually does not prove that:

- Real requests serialize accurately per the dependency's protocol.
- Queries execute properly on the real database engine, schema, collation, or isolation level.
- Transactions, locks, constraints, and rollbacks work properly.
- Message brokers perform ack, retry, redelivery, partitioning, or ordering as expected.
- External services enforce expected contracts, authentication, rate limits, and error formats.
- Network configuration, TLS, DNS, credentials, timeouts, and connection pools work in the integration environment.

The key point is that doubles verify how a component reacts to a constructed dependency model; tests against real dependencies verify whether that model reflects the real implementation.

## 2. Demarcating Boundaries Needing Retesting

Before deciding to use real dependencies, map the boundary between the component under test and the systems it interacts with.

```mermaid
flowchart LR
    A[Test / Caller] --> B[Component under test]
    B --> C[Adapter / Port]
    C --> D[(Real database)]
    C --> E[Message broker]
    C --> F[External service]
    G[Test doubles] -. substitute in unit tests .-> C
```

A flow typically has three regions:

1. **Internal logic:** business decisions, condition checks, calculations, and state transitions. This part is usually well covered by unit tests and doubles.
2. **Adapters or integration layer:** data mapping, serialization, queries, protocols, error handling, and connection management. This region requires contract tests or integration tests against real dependencies.
3. **Cross-system behavior:** transactions spanning multiple components, async processing, eventual consistency, retries, and side effects. Needs testing in a representative integration environment, sometimes with selective end-to-end tests.

Not every part of an adapter needs an end-to-end scenario. Pure mapping can be verified with unit tests; the parts depending on actual drivers, protocols, or engines are what must run against real dependencies.

## 3. When Are Test Double Results Insufficient?

Consider retesting against real dependencies when one or more of the following apply:

- **Behavior determined by the dependency product:** query planner, transaction isolation, broker acknowledgements, or provider retry rules.
- **Critical protocol or serialization:** header names, data types, encoding, schema versions, signatures, or error structures.
- **Consistency and concurrency:** multiple requests updating the same record, locking, race conditions, or duplicate deliveries.
- **Side effects hard to simulate faithfully:** persisting data, emitting messages, collecting payments, sending notifications, or creating files.
- **Changes to dependencies or adapters:** upgrading driver, SDK, schema, broker, or API contract versions.
- **High business impact:** financial loss, wrong inventory, data loss, wrong permissions, or duplicate transaction processing.
- **Doubles oversimplify the dependency:** fakes lack transactions, mocks do not simulate event ordering, or stubs always return ideal responses.
- **Bugs previously occurred in integration environments:** defects surfacing only under real configuration, data, or protocols.

Conversely, if a test only verifies an internal logic branch when a repository returns `not found`, a stub may be the right choice. There is no need to spin up a real database for every business-rule variant.

## 4. Classifying Behaviors by Need for Real Dependencies

Use the following table as a starting point when building a test plan:

| Behavior to verify | Doubles usually suffice for | Real dependency needed to verify |
|---|---|---|
| Business rules | Decision branches, calculations, permissions, and state | Rules whose effects rely on constraints or real persisted data |
| Data mapping | Pure mapping between internal objects | Schema, data types, encoding, and serialization through drivers/protocols |
| Database | Logic choosing repository methods and handling simulated outcomes | Queries, indexes, constraints, transactions, locks, isolation, migrations |
| Message broker | How the component constructs events and handles simulated responses | Publish/consume, ack, redelivery, ordering, partitioning, schema registry |
| HTTP dependency | Logic handling predefined status codes and payloads | TLS, auth, headers, serialization, contracts, timeouts, and sandbox behavior |
| Retries | Attempt limit policy, backoff, and error branches | Dropped connections, real timeouts, duplicate requests, and recovery |
| Idempotency | Duplicate-key detection logic in a simulated model | Unique constraints, race conditions, and single real-world side effect |
| Observability | Creating logs/metrics/events at the component level | Correlation IDs, propagation, and cross-service observability |

This classification is not a rigid rule. If a fake database incompletely simulates transaction semantics, do not use fake results to draw conclusions about transactions. If a broker uses product-specific features, that product's contract must be verified in an appropriate environment.

## 5. Selecting Retest Scope by Risk

Running every combination against all real dependencies is rarely cost-effective. Prioritize by probability, impact, and uncertainty of the simulated model.

### 5.1. Evaluation Factors

- **Impact:** if behavior fails, what are the financial, data, security, or operational consequences?
- **Likelihood:** how frequently does the flow run or how easily is it triggered?
- **Dependency sensitivity:** does the outcome depend heavily on the engine, driver, broker, or provider?
- **Model uncertainty:** what behaviors do doubles/fakes omit or oversimplify?
- **Change exposure:** have dependencies, SDKs, schemas, adapters, or configs changed recently?
- **Detectability:** are failures caught by logs/metrics, or surfaced only when users are impacted?

### 5.2. Reference Priority Matrix

| Priority | Indicators | Suggested verification scope |
|---|---|---|
| High | Major impact, complex dependency semantics, recent changes, or past incidents | Retest with real dependencies for main flows, critical boundaries, and error recovery |
| Medium | Protocol or config dependence with bounded consequences | Contract tests and a representative set of integration tests |
| Low | Pure logic, stable dependencies, and doubles cover the contract sufficiently | Unit tests with doubles; scheduled real retests or upon dependency changes |

Do not let priority labels replace concrete analysis. A rare flow that can corrupt data may warrant higher priority than a frequent flow with minor consequences.

## 6. Designing Retests Against a Real Database

Here, a real database means the actual database engine supported by the project running in a dedicated test environment. It can be an ephemeral instance, container, temporary environment, or managed test service; never use production data or accounts.

### 6.1. Behaviors to Verify

- Queries and result mappings running on the real engine.
- Constraints such as primary keys, unique, foreign keys, check, and not-null.
- Transaction commits/rollbacks spanning multiple operations.
- Isolation levels and race conditions under concurrent updates.
- Locking, deadlocks, and timeouts under real configuration.
- Migrations from previous schema versions.
- Collation, timezones, precision, and data types.
- Connection pools, reconnects, and connection-loss handling.

### 6.2. Example: Preventing Two Transactions with the Same Idempotency Key

Suppose a requirement specifies that the same idempotency key creates at most one transaction. Unit tests with a mock repository can confirm the service calls `findByKey` then `save` in the expected order. Yet mocks cannot prove unique constraints or transactions protect data when two requests execute concurrently.

Integration tests with a real database should:

1. Create the schema and unique constraints matching deployed configuration.
2. Prepare clean fixtures.
3. Send two concurrent requests with the same key.
4. Wait for both operations to complete.
5. Query the database and verify only one business transaction exists.
6. Check responses for both requests per contract, including when one receives the existing result.
7. Clean up data and verify the test is repeatable.

| Test ID | Inputs / conditions | Expected outcome | Why real DB is needed |
|---|---|---|---|
| DB-IDEM-01 | Two concurrent requests, same key | Only one transaction record | Verify unique constraints and race conditions |
| DB-TX-02 | Header write succeeds but detail write fails | No leftover partial data if atomicity is required | Verify transaction rollback |
| DB-MIG-03 | Upgrade schema from prior version | Existing data remains readable and new constraints apply | Verify migrations on the real engine |

### 6.3. Controlling the Test Database

- Use a dedicated test database/schema.
- Create and tear down data via appropriate fixtures or transactions.
- Never depend on test order or leftover data from previous runs.
- Record engine version, driver, migrations, and isolation level.
- Use synthetic data; never copy sensitive data.
- For concurrency tests, define wait clocks, worker counts, and synchronization conditions explicitly.

## 7. Designing Retests Against a Real Message Broker

A mock publisher can prove a component calls `publish` with the expected payload. It does not prove the broker accepts the message, stores it, routes it, retries it, or handles acknowledgements properly.

### 7.1. Behaviors to Verify

- Topics/queues/exchanges and routing keys are configured accurately.
- Payloads serialize with the right schema and version.
- Consumers receive and deserialize actual messages.
- Ack/nack, redelivery, and dead-letter policies operate properly.
- Ordering and partition keys match requirements.
- Consumers handle duplicate messages safely.
- Messages are not lost when producers or consumers fail within the broker's guarantee scope.
- Correlation IDs and metadata propagate across boundaries.

### 7.2. Example: Handling Duplicate Messages

Suppose a consumer receives `OrderPaid` events and updates order state. Unit tests can mock the repository and confirm update calls match logic. Yet the broker may redeliver a message after the consumer processed it if the ack was lost.

Integration tests should send the same message through the broker twice or trigger real redelivery mechanics, then verify:

- The order transitions to `Paid` only once in business terms.
- Duplicate invoices or notifications are not created.
- The consumer acks properly per policy.
- On transient processing failures, the message retries or moves to dead-letter per configuration.

| Test ID | Scenario | Expected outcome |
|---|---|---|
| MQ-ACK-01 | Consumer processes valid message | Message is acked after successful processing |
| MQ-REDELIVERY-02 | Same message redelivered | No duplicate business side effects |
| MQ-RETRY-03 | Consumer hits transient error | Retried per policy; no message loss within guarantee scope |
| MQ-DLQ-04 | Message fails after configured retry limit | Message lands in dead-letter queue with trace metadata |

### 7.3. Environmental Conditions

Use the same broker product or a compatible configuration matching deployment. If the project relies on product-specific features, fakes or a different broker are insufficient for verification. Record broker version, topology, retention, retry policy, and schema registry if used.

## 8. Designing Retests Against HTTP Services or External Providers

HTTP stubs are great for testing every response branch: success, authentication errors, business errors, rate limits, timeouts, and malformed payloads. Yet stubs do not confirm whether the real service accepts your requests as expected.

### 8.1. Aspects to Verify

- URLs, methods, headers, and content types.
- Authentication, token scopes, signatures, and credential expiry.
- Serialization, encoding, and required fields.
- Actual status codes and response structures.
- Provider idempotency rules.
- Rate limits, `retry-after`, timeouts, and network errors.
- Callbacks/webhooks, webhook signatures, and duplicate event handling.
- API versions and compatibility when the provider changes.

### 8.2. Example: Payment Gateway Integration

Unit tests with stubs can force the gateway to return `DECLINED` or `TIMEOUT` to check how the service updates order state. Integration tests against the provider's sandbox verify that real requests are accepted, signatures and headers are valid, response mappings hold, and callbacks can be verified.

| Test ID | Scope | Expected outcome |
|---|---|---|
| PAY-UNIT-01 | Stub returns `DECLINED` | Order does not become Paid; error mapped accurately |
| PAY-SBX-02 | Send test transaction to sandbox | Request accepted by sandbox and response matches contract |
| PAY-SBX-03 | Valid signed callback | State updates exactly once |
| PAY-SBX-04 | Duplicate or delayed callback | No duplicate transaction or side effect; handled per state machine |
| PAY-SBX-05 | Expired credential or wrong scope | Auth failure recognized; payment not marked successful |

Never use real-money transactions for routine testing. Use sandboxes, test credentials, or provider-designated test environments; verify explicitly which sandbox actions simulate side effects and which limits differ from production.

## 9. Contract Tests and Integration Tests Complement Each Other

Contract tests verify that both sides agree on structure and communication rules. Depending on implementation, contracts may be verified via provider verification, consumer-driven contracts, or schema validation. Integration tests verify that components actually interact in a representative environment.

| Test type | Focus | Real dependency required? |
|---|---|---|
| Unit test with doubles | Component logic and reaction to controlled outcomes | No |
| Consumer contract test | Requests/responses or messages expected by consumer | Can use mocks/provider states; need not call real provider |
| Provider contract verification | Actual provider meets published contract | Usually needs provider implementation or suitable verification env |
| Integration test | Adapters and dependencies actually connect and exchange data | Yes |
| End-to-end test | Business flows across multiple systems | Yes, though count and scope should stay bounded |

Contract tests catch communication drift early and fast. Integration tests catch issues static contracts miss, such as connection config, transactions, real serialization, or broker semantics. Neither should be treated as a full replacement for the other.

## 10. Deciding What to Retest: A Step-by-Step Method

1. **List dependencies:** databases, brokers, HTTP services, file systems, caches, identity providers, clocks, or other systems.
2. **Identify boundaries:** adapters, ports, SDKs, drivers, and data-crossing points.
3. **List behaviors simulated by doubles:** responses, errors, ordering, side effects, and state.
4. **Spot potential differences:** protocols, transactions, consistency, timeouts, ordering, auth, schemas, and concurrency.
5. **Assess risks:** impact, likelihood, dependency sensitivity, uncertainty, and recent changes.
6. **Select evidence:** unit tests, contract tests, integration tests, or targeted E2E tests.
7. **Pick representative cases:** happy path, boundaries, key errors, retries, duplicates, and recovery based on risk.
8. **Prepare environment:** isolated real dependencies or sandboxes, fixtures, credentials, resets, and cleanup.
9. **Execute and observe:** check requests/responses, persisted data, messages, side effects, and logs.
10. **Trace and maintain:** link tests to requirements, contracts, dependency versions, and retest scope decisions.

### 10.1. Sample Decision Table

| Question | If yes | Action |
|---|---|---|
| Does behavior depend on dependency-specific semantics? | Yes | Retest with the matching dependency type or compatible environment |
| Do doubles fully simulate transactions/ordering/retries? | No | Create integration tests for those properties |
| Did the dependency or adapter recently upgrade versions? | Yes | Run relevant contract and integration regressions |
| Is the impact of mismatch high? | Yes | Prioritize real dependencies for main flows and failure recovery |
| Is the behavior purely internal logic with controlled dependency results? | Yes | Unit tests with doubles usually suffice |
| Does the provider lack a sandbox or direct testability? | Yes | Use contract verification and official simulators, and document evidence limits |

## 11. Defining a Minimal Meaningful Retest Set

A retest set does not need to repeat every combination already covered by unit tests. Choose cases that verify properties doubles cannot prove.

For each dependency, consider at minimum:

- One happy path over the real protocol.
- One schema or data-type boundary case.
- One critical failure mode such as timeout, unavailable, or authentication failure.
- One retry or duplicate case if the dependency can deliver duplicates.
- One final state/data check after the interaction.
- One cleanup and repeatability check.

This is a starting point, not a mandatory checklist for every dependency. If a dependency has no retry mechanism or side effects, omit irrelevant cases and document why. For financial or critical data flows, you may also need concurrency, rollback, and reconciliation cases.

## 12. Managing Data, Environments, and Reproducibility

Tests with real dependencies are typically slower and more environment-sensitive than unit tests. Without controls, results can be flaky or leave side effects that are hard to clean up.

### 12.1. Environment Isolation

- Use dedicated test instances, schemas, namespaces, topics, or tenants.
- Prefer containers/ephemeral environments or official sandboxes.
- Never point automated tests at production.
- Grant least-privilege credentials with scoped data access.
- Use only synthetic or explicitly approved test data.

### 12.2. Reset and Cleanup

- Prepare deterministic fixtures before each test.
- Use unique IDs or dedicated namespaces to avoid collisions.
- Clean up simulated data, messages, files, or transactions after tests.
- Where rollback is impossible, establish explicit cleanup or expiry routines.
- Ensure mid-test failures still leave no residue that breaks subsequent runs.

### 12.3. Controlling Flakiness

- Record dependency, driver, SDK, schema versions, and configurations.
- Synchronize clocks or use simulated time if supported by the dependency.
- Use finite timeouts and bounded retries.
- Wait on observable completion conditions instead of fixed sleeps.
- Record correlation IDs, request IDs, and timestamps for traceability.
- Distinguish product bugs from environment, quota, or sandbox issues.

## 13. Example Allocation Matrix: Test Doubles vs. Real Dependencies

Suppose an order-processing service uses a database, a broker, and a payment provider:

| Requirement / behavior | Unit with doubles | Contract test | Integration with real dependency |
|---|---|---|---|
| Total and discount calculation | Full coverage of partitions and boundaries | Not needed without external contract | Check mapping/persisting totals only as needed |
| Atomic saving of order and line items | Can simulate repository errors | Insufficient to prove transactions | Verify rollback on real DB |
| Creating payments | Cover status mapping and error branches | Verify request/response contract | Call sandbox and verify test transaction |
| Emitting `OrderCreated` | Verify payload and publisher call count | Check event schema | Publish/consume through real broker |
| Handling duplicate messages | Cover idempotent logic with fakes | Verify schema and consumer contract | Test redelivery and side effects on broker/DB |
| Provider timeouts | Simulate timeouts and retry branches | Check error types in contract | Controlled sandbox/network fault cases |

The matrix reveals what is already verified at the logic level and where integration evidence is missing. Any high-impact behavior backed only by mock tests is a clear candidate for retesting against real dependencies.

## 14. When Real Dependencies Cannot Be Used in Every Test

Some dependencies are costly, quota-limited, lack sandboxes, or cannot inject faults on demand. In those situations, combine multiple evidence sources:

- Consumer/provider contract tests.
- Official simulators or sandboxes.
- Test doubles for rare errors and hard-to-trigger branches.
- Periodic integration tests in controlled environments.
- Post-deployment canary or synthetic monitoring under approved operational procedures.
- Configuration reviews and vendor-provided evidence.

State limits explicitly. For example, simulator tests prove the component conforms to the simulator's model; they do not completely prove the real provider's behavior. Never overstate the level of evidence beyond what was actually verified.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming passing mocks means integration works | Misses protocol or configuration mismatches | Add contract/integration tests at boundaries |
| Using real dependencies for all unit tests | Slow tests, hard to isolate, hard to diagnose | Keep internal logic at unit level; retest semantics-dependent parts |
| Using a fake DB and concluding transactions work | Fakes may skip isolation and rollback | Verify transactions on the real engine |
| Checking only that the publisher was called | Unknown if broker receives and delivers messages | Test publish/consume through a real broker |
| Checking only payment response | Misses duplicate transactions or broken callbacks | Verify transaction reference, state, and side effects |
| Retesting against production | Can trigger real charges or mutate real data | Use sandboxes or isolated test environments |
| Skipping data resets | Order-dependent and flaky tests | Use isolated fixtures and deterministic cleanup |
| Omitting dependency versions | Hard to reproduce after SDK/engine updates | Record versions, configs, and contract baselines |
| Retesting everything without risk focus | Wastes time and misses weak spots | Prioritize high-semantics, high-impact boundaries |

## 16. Checklist for Identifying Retests Against Real Dependencies

- Are related dependencies and boundaries listed?
- Is what stubs/mocks/fakes simulate explicitly documented?
- Does any behavior depend on engine, protocol, or provider semantics?
- Do transactions, concurrency, ordering, retries, and idempotency have suitable evidence?
- Have schema, serialization, authentication, and version compatibility been verified?
- Are high-impact points prioritized?
- Are test doubles simulating an inaccurate or overly simplified contract?
- Do contract tests and integration tests exist for critical boundaries?
- Is the test environment isolated with proper cleanup and credentials?
- Are results traceable to requirements, dependency versions, and test IDs?
- Are limitations clearly documented when real dependencies cannot be used?

## 17. Conclusion

Test doubles enable fast, controlled logic testing, yet they do not prove properties governed by real dependencies. Retest the parts that rely on protocols, serialization, transactions, consistency, concurrency, ordering, retries, idempotency, authentication, and deployment configuration. Scope retests by risk and by how much doubles simplify real behavior.

A balanced strategy uses unit tests with doubles to cover business rules and failure branches, contract tests to verify communication agreements, integration tests to check interactions with real dependencies, and selective E2E tests to validate cross-system flows. Every test requires clear inputs, expected results, data, and evidence; environments must stay isolated and reproducible. This gives the team exact visibility into what was verified via simulation and what was verified against real deployed dependencies.
