# Verifying Functionality, Transactions, and Deployability After Every Change

Refactoring a running system carries a distinct risk: source code may become cleaner while behaviors that users and other systems depend on change unintentionally. Splitting a method into several services, replacing a repository with a new adapter, or moving a transaction to another class can all alter results, data-write timing, error handling, and deployability.

Therefore, every change should be verified across three interrelated dimensions:

- **Functionality:** the system still performs the committed behaviors, including failure cases and rare rules.
- **Transactions and data:** read/write operations maintain consistent boundaries, roll back properly when needed, and do not corrupt existing data.
- **Deployability:** the new version can start up, operate alongside infrastructure and older versions during transition, and be observed and recovered if incidents occur.

In layered architecture, verification must span the proper boundaries: controllers and communication contracts, application services and use cases, domain models and invariants, repositories/adapters and data stores, and finally the deployment environment. This lesson presents how to build a repeatable verification loop after each change when refactoring an existing Java/Spring system.

## 1. Why verify after every change?

A large refactoring batch often alters multiple factors simultaneously: class structure, dependency injection, transactions, queries, and deployment configuration. If tests only run after everything finishes, diagnosing which change broke a failing test becomes difficult. If deployed all at once after weeks of work, defects may span many commits and rolling back to a stable state becomes hard.

A safe workflow typically follows a rhythm like this:

```mermaid
flowchart TD
    A[Select one small change] --> B[Identify behavior to preserve]
    B --> C[Run tests before changing]
    C --> D[Perform refactoring]
    D --> E[Run unit and architecture tests]
    E --> F[Run integration tests for data/transactions]
    F --> G[Verify build, config, and migrations]
    G --> H[Smoke test on production-like environment]
    H --> I{All criteria met?}
    I -->|Yes| J[Merge or roll out in batches]
    I -->|No| K[Stop, investigate, and fix or roll back]
    J --> L[Monitor metrics, logs, and errors]
    L --> M{System stable?}
    M -->|Yes| N[Proceed to next small change]
    M -->|No| K
```

The goal of this loop is not to run every kind of test after every line of code. Choose verification proportional to the risk of the change. Renaming a method may only need compilation, unit tests, and architecture tests; changing how orders are persisted requires database integration tests; altering schemas or transactions requires checking migrations, commit/rollback behavior, and deployment compatibility.

## 2. Identifying existing behavior before refactoring

In legacy systems, documentation may be incomplete, business rules scattered, or actual behavior different from the original design. Before making edits, clarify what constitutes the contract to preserve.

### Characterization tests

Characterization tests record the system's observed behavior, especially when it is uncertain whether that behavior matches documentation. These tests prevent refactoring from accidentally changing outcomes while internal structure is improved.

For instance, a legacy shipping fee calculator has undocumented rounding rules. You can record accepted inputs and outputs:

```java
class ShippingFeeCharacterizationTest {
    private final LegacyShippingCalculator calculator =
            new LegacyShippingCalculator();

    @Test
    void records_existing_rounding_for_fractional_fee() {
        var fee = calculator.calculate(
                new BigDecimal("125000"),
                new BigDecimal("0.075"));

        assertEquals(new BigDecimal("9375.00"), fee);
    }

    @Test
    void records_existing_minimum_fee_rule() {
        var fee = calculator.calculate(
                new BigDecimal("1000"),
                new BigDecimal("0.01"));

        assertEquals(new BigDecimal("500.00"), fee);
    }
}
```

These numbers are illustrative only; when writing characterization tests for a real system, derive data from observed behavior, production-safe fixtures, or rules confirmed by the business owner. Do not turn a known bug into a permanent contract. If current behavior is found to be wrong, explicitly record the decision: preserve it during structural refactoring, or fix the business rule in a separate approved change with tests reflecting the new behavior.

### Regression tests for critical behaviors

After identifying behaviors to preserve, write regression tests for high-impact flows: order creation, cancellation, refunds, inventory updates, authorization, list queries, and retry handling. Include edge cases and failure paths—not just the happy path.

A behavior matrix can help define coverage scope:

| Use case | Success behavior to preserve | Failure cases to test |
|---|---|---|
| Place order | Order created with right price and quantity | Discontinued product, invalid quantity, unauthorized customer |
| Cancel order | Status and inventory updated properly | Already shipped, already cancelled, or refund failure |
| Payment | Transaction recorded once per business key | Timeout, duplicate callback, provider decline |
| Lookup | Filters and access permissions return right records | Not found, other tenant, invalid parameters |
| Reporting | Totals and date ranges accurate | Empty data, pagination, time zones, and day boundaries |

If the system has many hard-to-describe behaviors, prioritize critical flows by frequency, business value, and failure severity. Anonymized production samples or synthetic fixtures can produce repeatable scenarios, but never commit real personal data or secrets into the test repository.

## 3. Verifying each layer according to its responsibility

Layered architecture allows testing individual parts without always booting the entire application.

| Layer | Verification question | Appropriate test type |
|---|---|---|
| Presentation | Are request/response, validation, HTTP codes, and authorization correct? | Controller tests, MockMvc/WebTestClient |
| Application | Does the use case orchestrate in the right order and handle errors properly? | Unit tests with fake/mock ports |
| Domain | Are invariants and business rules enforced? | Pure Java unit tests |
| Data access/infrastructure | Do queries, mappings, transactions, and adapters work against real tech? | Repository integration tests, contract tests |
| Full application | Are configuration and component wiring working together? | Smoke tests and end-to-end tests |

For example, when moving the cancellation rule from `OrderService` into `Order.cancel()`, domain unit tests must prove a shipped order cannot be cancelled. Application unit tests must prove the use case does not call the refund or inventory-release port when domain rejects the action. Integration tests must verify persisted state and transaction rollback if a write step fails.

Do not rely on a single end-to-end test to verify every rule. When a test fails, boundary-targeted tests pinpoint the root cause faster and execute much quicker.

## 4. Verifying transaction boundaries

Refactoring can accidentally widen, narrow, or detach transactions from operations that require atomicity. Clearly determine which data must commit together, which can update independently, and which actions fall outside database transactions.

For example, a money transfer use case must debit the source account and credit the target account in the same transaction:

```java
@Service
class TransferService {
    private final AccountRepository accounts;

    TransferService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional
    public void transfer(AccountId sourceId, AccountId targetId, Money amount) {
        var source = accounts.findById(sourceId)
                .orElseThrow(AccountNotFoundException::new);
        var target = accounts.findById(targetId)
                .orElseThrow(AccountNotFoundException::new);

        source.withdraw(amount);
        target.deposit(amount);

        accounts.save(source);
        accounts.save(target);
    }
}
```

If saving the target account fails after the source account was written, the transaction must roll back both changes. This behavior must be verified against a real or compatible database—not just mocked repositories.

### Testing rollback

An integration test can deliberately trigger an error after the first write is flushed and verify that no partial data remains. Conceptual example:

```java
@SpringBootTest
class TransferTransactionIT {
    @Autowired TransferService transfers;
    @Autowired AccountJpaRepository accounts;

    @Test
    void rolls_back_both_accounts_when_second_write_fails() {
        var sourceBefore = accounts.findById(SOURCE_ID).orElseThrow();
        var targetBefore = accounts.findById(TARGET_ID).orElseThrow();

        assertThrows(RuntimeException.class, () ->
                transfers.transfer(SOURCE_ID, TARGET_ID, Money.of("50.00")));

        var sourceAfter = accounts.findById(SOURCE_ID).orElseThrow();
        var targetAfter = accounts.findById(TARGET_ID).orElseThrow();

        assertEquals(sourceBefore.getBalance(), sourceAfter.getBalance());
        assertEquals(targetBefore.getBalance(), targetAfter.getBalance());
    }
}
```

For the test to be meaningful, trigger the failure at the right point and ensure the real transaction runs through the Spring proxy. You can use controlled constraint violations, test doubles at an appropriate invocation point, or a dedicated adapter test. Never assume a test mocking `save()` proves database rollback.

### Watch out for auto-rollback tests

Spring tests often run each test inside a transaction that rolls back when the test finishes. This isolates data conveniently, yet can mask bugs related to commits, post-commit callbacks, or nested transactions. For changes affecting commit boundaries, write tests that perform real commits and read back data in a fresh transaction. Depending on setup, use `TestTransaction` or omit `@Transactional` at the test level.

`@Transactional` in Spring is typically proxy-based. Calling a transactional method from another method on the same object (self-invocation) bypasses the proxy and thus fails to trigger expected transaction behavior under default proxy configuration. When moving methods across classes, verify actual callers, propagation, and where transactions begin and end.

### Checking rollback rules and non-database failures

Under common Spring defaults, runtime exceptions and errors trigger rollback, whereas checked exceptions do not unless configured explicitly. When refactoring changes exception types or wraps errors, verify rollback rules still match—using `rollbackFor` where needed.

Calling payment APIs, sending emails, or updating warehouse systems does not roll back automatically with a database transaction. If the database rolls back after an external API succeeds, the two systems can drift out of sync. Test failure points between steps and design idempotency, outbox, retries, or compensating actions. Do not write tests expecting a database transaction to undo HTTP side effects.

## 5. Verifying repositories and existing data

When changing repositories, ORM mappings, queries, or table schemas, verify that real data reads and writes correctly. Mocked unit tests verify only how application calls a port; they do not prove SQL statements, joins, keys, data types, or JPA mappings are accurate.

Repository integration tests should verify:

- Entity/domain mappings preserve values, nullability, and required relationships.
- Lookups by ID, filters, sorting, and pagination return accurate results.
- Unique constraints, foreign keys, and optimistic locking behave properly.
- Not-found cases, concurrent conflicts, and legacy records are handled explicitly.
- Transactions commit/roll back at use case boundaries.

Example repository test:

```java
@DataJpaTest
class OrderRepositoryIT {
    @Autowired TestEntityManager entityManager;
    @Autowired SpringDataOrderRepository orders;

    @Test
    void finds_orders_by_customer_and_status() {
        var order = OrderEntity.pending(CUSTOMER_ID, "ORD-1001");
        entityManager.persistAndFlush(order);

        var result = orders.findByCustomerIdAndStatus(
                CUSTOMER_ID, OrderStatus.PENDING, Pageable.unpaged());

        assertEquals(1, result.getTotalElements());
        assertEquals("ORD-1001", result.getContent().get(0).getOrderNumber());
    }
}
```

If production runs PostgreSQL, MySQL, or SQL Server, execute critical tests against the same database engine or a close match using Testcontainers. H2 can be helpful for fast tests, yet it does not guarantee production equivalence for SQL dialects, collations, locking, isolation levels, or data types.

For existing data, create fixtures representing both old and new records. Check nulls, defaults, time zones, decimal precision, and legacy records that violate newer assumptions. Do not test only against a clean database created from scratch by fresh migrations.

## 6. Verifying migrations and cross-version compatibility

Refactoring a live system often requires schema changes. Under multi-instance or rolling deployments, old and new versions may access the database simultaneously for a period. A breaking migration can crash old instances the moment the new version begins deploying.

The **expand-and-contract** strategy divides schema changes into compatible steps:

1. **Expand:** add new columns/tables or make changes in a way the old version continues working. Allow old and new columns to coexist if needed.
2. **Dual compatibility:** deploy application code capable of reading/writing compatibly with both old and new structures. Backfill data in batches and verify results.
3. **Switch:** switch reads to the new structure once data is complete and old versions no longer write in the old format.
4. **Contract:** drop old columns or tables only after all instances and background jobs use the new structure and no rollback path requires them.

For example, renaming `customer_name` to `display_name`: first add a nullable `display_name`; have the new app write both or sync them; backfill legacy rows; switch reads to `display_name`; after a stability verification period, drop `customer_name`. Exact steps depend on how old and new apps write data, yet the core principle is never dropping a structure still needed by a running version.

Verify migrations on a representative copy of data for runtime duration, locks, storage impact, and backfill accuracy. Test both upgrade paths from the current schema and recovery options. Never test migrations only against an empty database.

## 7. Verifying deployability

A passing build does not guarantee an application can run in its target environment. After changes, check artifacts, configuration, secrets, dependency connectivity, permissions, and startup behavior.

A minimal deployment checklist:

| Item | Verification | Example failures to catch |
|---|---|---|
| Artifact | Built JAR/container image and version are valid | Missing runtime resources or dependencies |
| Configuration | Profiles, environment variables, secrets load properly | Wrong database URL or credentials |
| Startup | App starts in a production-like environment | Unsatisfied bean injection, failing migration |
| Readiness | Instance accepts traffic only when ready | App opens port before connecting to mandatory dependency |
| Health | Liveness/readiness accurately reflect status | Transient dependency blip triggers mass pod restarts |
| Database | Migrations and schema permissions work | Runtime account lacks privileges or schema is incompatible |
| Shutdown | Stops accepting new requests and drains in-flight work | Requests cut off mid-flight or in-progress messages lost |
| Observability | Logs, metrics, and traces are queryable | Unable to identify which version or instance produced an error |

Spring Boot Actuator can provide health endpoints. Separate readiness and liveness semantically: readiness indicates an instance can serve traffic; liveness indicates whether the process needs restarting. Do not blindly put every external dependency inside liveness, as a brief database outage could restart every replica simultaneously and worsen the incident.

Post-deployment smoke tests should exercise critical paths with safe test data: authentication, data reads, creating a test record if safe, and confirming responses from required dependencies. Smoke tests do not replace full integration or end-to-end tests; they confirm the newly deployed version operates properly in that environment.

## 8. Phased rollouts and preparing rollbacks

Large changes should roll out incrementally if infrastructure supports it:

- **Canary:** route a small fraction of traffic or a subset of instances to the new version first.
- **Blue-green:** run two equivalent environments and switch traffic to the new one once criteria pass.
- **Rolling deployment:** replace instances in batches while monitoring health throughout.

No single strategy fits every application. Canary limits blast radius but requires traffic routing and observability. Blue-green needs capacity for two environments and requires database compatibility across both versions during cutover. Rolling deployment uses fewer resources but requires old and new versions to coexist.

Before deploying, define stop or rollback criteria, such as:

- 5xx error rate exceeding an agreed threshold.
- Significant p95/p99 latency increase over baseline across a sufficient sample window.
- Rising failed transactions, duplicate records, or data discrepancies.
- Connection pools, queue depths, or resources exceeding operational thresholds.
- Unstable health/readiness probes or unreachable mandatory dependencies.

Rolling back the application does not automatically restore the database. If a migration dropped columns or performed irreversible data transformations, reverting to the old binary can break startup or queries. Design backward-compatible schemas and data recovery plans before release. For irreversible data changes, a forward-fix or dedicated recovery procedure may be required rather than automated down-migrations.

## 9. Post-deployment monitoring and behavior comparison

After deploying, continue tracking the same metrics measured before the change. Compare against the baseline per endpoint, transaction type, and version. Watch:

- Success/failure rates per use case.
- p50/p95/p99 latency and request timeouts.
- Database errors, connection wait time, lock waits, and transaction rollbacks.
- External system calls, retries, timeouts, and callback errors.
- Business metrics such as successfully created orders, declined transactions, duplicate records, or monetary discrepancies.

Logs should carry a correlation ID or trace ID to connect steps across controllers, application services, and adapters. Avoid logging sensitive data such as tokens, passwords, full payment details, or unnecessary personal information. When comparing versions, attach version/build identifiers to metrics, logs, and traces.

For changes touching money, inventory, or order statuses, technical metrics alone are not enough. Compare total transaction counts, monetary totals, state transition counts, and reconciliation records over time windows. Use read-only queries or controlled reports to avoid extra load and never modify production data during verification.

## 10. Example: moving payment processing to a new adapter

Suppose the legacy system calls a payment SDK directly inside `OrderService`. We want to extract `PaymentPort` and `PaymentAdapter` while preserving behavior.

Before refactoring, record:

1. When payment succeeds, how are order status and transaction ID saved?
2. When the provider times out, what status does the order receive?
3. Do duplicate callbacks create extra transactions or send duplicate emails?
4. When database commit fails after the provider charged payment, does the system reconcile or retry?
5. Does the current API return the same HTTP codes and error payloads clients depend on?

Then extract the port and adapter:

```java
public interface PaymentPort {
    PaymentResult charge(PaymentCommand command);
}
```

```java
@Component
class HttpPaymentAdapter implements PaymentPort {
    private final PaymentClient client;

    HttpPaymentAdapter(PaymentClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(PaymentCommand command) {
        var response = client.charge(command.idempotencyKey(), command.amount());
        return PaymentResult.fromProvider(response);
    }
}
```

The application service calls `PaymentPort`, while the adapter knows the specific SDK/HTTP details. The post-change verification suite includes:

| Level | Verification |
|---|---|
| Application unit test | Success updates status; decline does not mark paid; timeout transitions to pending verification per rule |
| Adapter contract test | Requests, authentication, timeouts, responses, and provider errors map properly |
| Database integration test | Order status, payment reference, and idempotency record commit/roll back properly |
| Callback test | Duplicate or out-of-order callbacks do not corrupt status |
| Deployment smoke test | Endpoint/secret config valid, health stable, sandbox transaction succeeds |
| Production canary | Success rate, timeouts, duplicates, and reconciliation match or beat baseline |

If all tests pass yet production shows increased timeout rates, halt rollout expansion and investigate networking, timeouts, connection pools, or environment differences. Never conclude a refactoring is safe solely because unit tests are green.

## 11. Selecting verification suites by risk level

Not every check needs to run at the same frequency. Categorize by blast radius:

| Change type | Minimum checks | Additional checks when appropriate |
|---|---|---|
| Rename or move class without behavior change | Compile, relevant unit tests, architecture tests | Module/build tests if API package changed |
| Extract application service or domain behavior | Domain/application unit tests, controller regression tests | Integration tests if transactions or persistence changed |
| Replace repository or query | Repository integration tests, pagination/filter/mapping tests | Load tests if critical query changed |
| Change transaction or error handling | Commit/rollback integration tests, concurrency tests | Outbox/idempotency checks if external systems involved |
| Change schema or data | Migration tests on representative data, compatibility tests | Backup/restore rehearsal, migration timing check |
| Change configuration or deployment | Artifact build, startup, readiness, and smoke tests | Canary, failover, and rollback rehearsal |

For legacy systems with low test coverage, do not wait for a perfect test suite before refactoring. Add characterization tests for critical behavior, take small steps, perform documented manual checks where automation is missing, and gradually expand test coverage as boundaries become clear.

## 12. Criteria to proceed to the next change

A change is ready for the next step when:

1. Preserved or new behaviors are specified via tests or verifiable criteria.
2. Relevant unit, integration, and architecture tests all pass.
3. Transaction commit/rollback, error handling, and external side effects have been verified at the right boundaries.
4. Migrations and schemas are compatible with versions that will coexist during deployment.
5. The artifact boots in the target environment, health/smoke tests pass, and metrics/logs provide visibility.
6. Rollout stop criteria, recovery procedures, and an owner for investigating discrepancies are in place.

If any criterion is unmet, keep change scope small enough to investigate, fix, or revert. Do not pile on another refactoring while current errors remain unexplained; otherwise every new change multiplies the hypotheses that must be checked.

Verifying functionality, transactions, and deployability is an integral part of improving an existing system. When every refactoring step has protected behavior, verified data integrity, and a clear release plan, teams can improve internal structure while keeping risk to users and operations under control.
