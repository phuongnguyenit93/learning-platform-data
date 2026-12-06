# Pre-Deployment Checklist for Putting Hibernate Data Access into Production

## 1. Purpose of the Deployment Checklist

A data access feature may work properly on a developer's machine and still fail in production: a migration misses an index, a transaction fails to span the full operation, a query triggers N+1, a tenant predicate is omitted, a detached entity is merged incorrectly, the connection pool is exhausted, or the cache serves stale data.

Before putting a Hibernate ORM feature into production, you must inspect the entire data path:

~~~text
HTTP / Job / Message
        |
        v
Application service + authorization
        |
        v
Transaction boundary
        |
        v
Repository / EntityManager / Hibernate
        |
        v
JDBC driver + connection pool
        |
        v
Database schema + constraints + indexes
        |
        v
Commit / events / cache invalidation
~~~

This checklist is intended for finalizing a persistence feature before merging, releasing, or enabling production traffic. It helps the team verify that mapping, schema, transactions, queries, security, performance, tests, and operations have suitable evidence.

Not every item applies to every feature. Mark N/A with a clear rationale; never skip an item simply because current tests have not yet uncovered an issue.

### Objectives

After this lesson, you will be able to:

1. Review the scope of entity/repository/schema changes before release.
2. Confirm alignment between mappings and migrations.
3. Verify identifiers, relationships, constraints, and indexes.
4. Define transaction boundaries and rollback behavior.
5. Control entity lifecycle, merging, cascading, and dirty checking.
6. Detect N+1 queries, broken pagination, and overly broad queries.
7. Confirm authorization, tenant isolation, and data visibility.
8. Verify concurrency, optimistic/pessimistic locking, and idempotency.
9. Establish consistency for caches, events, and side effects.
10. Verify connection pools, timeouts, observability, and failure handling.
11. Run tests on a production-equivalent database.
12. Prepare rollout, rollback, and post-deployment operations.

## 2. How to Use the Checklist

Each item should have one of three statuses:

| Status | Meaning |
|---|---|
| PASS | Concrete evidence demonstrates the requirement is met |
| N/A | Not applicable, with a brief explanation |
| BLOCKED | Missing evidence or open issue requiring resolution |

A good checklist does not merely state "checked." Attach reviewable evidence to each item:

- Test name or test report.
- Migration version and database version.
- SQL/execution plan.
- Logs or metrics.
- Pull request/review link.
- Architectural decision or risk acceptance.

### 2.1. Distinguish Technical Verification from Risk Acceptance

If a query has not been benchmarked yet but the feature has very low traffic, the team may decide to accept the risk within an explicit scope. Record the accountable owner, traffic limit, and revisit condition. Never mark PASS for a check that has not been performed.

### 2.2. Checklist by Change Scope

- New entity/mapping: prioritize lifecycle, schema, constraints, fetch plans.
- New query: prioritize scope, cardinality, pagination, SQL, and execution plans.
- Migration: prioritize legacy data, locking, rollback/forward-fix, and compatibility.
- Transaction/concurrency: prioritize isolation, locks, versioning, retries.
- Cache: prioritize invalidation, tenant keys, and stale data.
- Production rollout: inspect the full operational and rollback path.

## 3. Define Feature Scope and Data Ownership

- [ ] The business purpose of the data access component is clearly described.
- [ ] Identify which table/entity is the authoritative source of truth.
- [ ] Define the aggregate root and ownership boundaries.
- [ ] Identify services/jobs/message consumers that may read or write the same data.
- [ ] Identify whether external systems access the database directly.
- [ ] Identify who owns the schema and migrations.
- [ ] Identify which data is authoritative and which is projection/cache.
- [ ] Define consistency requirements and acceptable latency.
- [ ] Identify sensitive data, retention, and audit requirements.

### 3.1. A Table May Have Multiple Writers

Hibernate is not always the sole writer. Data may be written by:

- REST APIs.
- Batch jobs.
- Message consumers.
- Native JDBC.
- Stored procedures or triggers.
- ETL/import jobs.
- Admin scripts or legacy systems.

When multiple writers exist, critical invariants should be enforced in the database whenever possible: `NOT NULL`, `UNIQUE`, FK, `CHECK`, exclusion constraints, or deliberate triggers. Validating only in Java does not protect other write paths.

### 3.2. Define Consumer Contracts

If an entity/table is consumed by reporting, ETL, or other services, migrations must consider compatibility. Renaming columns or changing status semantics can break consumers outside the same repository.

## 4. Entity Mapping and Schema

- [ ] Every entity has a clearly defined identifier.
- [ ] Table and column names match the production schema.
- [ ] Nullability in mappings matches the domain and DDL.
- [ ] Column length, precision, scale, and SQL types fit the data.
- [ ] Enum mappings have a stable contract.
- [ ] Date/time mappings distinguish instant, local time, and timezone.
- [ ] UUID/binary/JSON mappings are verified with the production driver.
- [ ] Embedded/value objects have non-conflicting column names.
- [ ] Inheritance strategy fits queries and schema.
- [ ] Secondary tables/join tables are declared properly.
- [ ] Access type (field/property) is consistent and intentional.
- [ ] No duplicate writable mappings target the same column unless by deliberate design.

### 4.1. Nullability

If the domain requires a Customer to always exist, both the mapping and the schema must reflect this:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
~~~

DDL must also include `NOT NULL` and the corresponding FK. Annotations alone do not prove the production migration created the constraint.

### 4.2. Decimals and Monetary Values

- [ ] Precision/scale are sufficient for maximum values.
- [ ] Rounding mode and timing are defined.
- [ ] Currency is stored alongside amount when required by business rules.
- [ ] Floating point is never used for monetary amounts needing decimal precision.
- [ ] Overflow, boundary values, and scale are tested on the target database.

### 4.3. Date and Time

- [ ] `Instant`/`OffsetDateTime`/`LocalDateTime` are used according to exact semantics.
- [ ] Storage timezone and display timezone are kept distinct.
- [ ] Database column precision is accounted for.
- [ ] Range queries across local dates and DST (where applicable) are tested.
- [ ] Tests do not rely on the host machine's default timezone.

### 4.4. Enums

Prefer `STRING` or a converter with stable codes when enums represent durable data. If using `ORDINAL`, the risk of reordering/inserting constants has been assessed and a migration plan exists.

## 5. Identifiers and Generators

- [ ] Generation strategy (`IDENTITY`, `SEQUENCE`, `TABLE`, `UUID`, assigned) is chosen deliberately.
- [ ] Do not rely on `AUTO` if the schema requires a specific generator without checking Hibernate version/dialect behavior.
- [ ] Logical generator name is distinguished from database sequence name.
- [ ] Sequence/schema/catalog names are explicit where needed.
- [ ] `allocationSize` matches the optimizer and database sequence increment.
- [ ] Sequence state is safe relative to imported/backfilled IDs.
- [ ] No code assumes sequential or gapless IDs.
- [ ] `MAX(id) + 1` is never used to allocate primary keys.
- [ ] Spring Data new-entity detection works properly with assigned IDs/UUIDs.
- [ ] JDBC batching is evaluated separately alongside the chosen generator.
- [ ] Rolling deployments cannot leave two versions allocating IDs from incompatible sources.

### 5.1. Post-Import Checks

If a migration/import preserves existing IDs:

1. Identify all tables using sequences.
2. Check `MAX(id)` or the full ID namespace.
3. Check current sequence state and increment.
4. Identify the active optimizer.
5. Synchronize sequences to match the generator contract.
6. Create new entities via Hibernate and verify no collisions occur.

Do not reset sequences while running application instances still hold preallocated ID blocks.

## 6. Relationships and Aggregate Ownership

- [ ] Every association has a clear owning/inverse side.
- [ ] `mappedBy` points to the right property on the owning side.
- [ ] `JoinColumn`/`JoinColumns` match the physical schema.
- [ ] Cascading is enabled only where lifecycle ownership requires it.
- [ ] `orphanRemoval` matches child deletion semantics.
- [ ] Collections are initialized following a consistent convention.
- [ ] Helper methods synchronize both sides of bidirectional relationships.
- [ ] `REMOVE`/`MERGE` cascades do not inadvertently propagate to shared reference entities.
- [ ] Composite foreign keys are used when enforcing same-organization/namespace integrity.
- [ ] Database FKs have supporting indexes for key join/delete paths.

### 6.1. Owning Side

In bidirectional relationships, the database FK is typically governed by the owning side. Modifying only the inverse collection may fail to update the FK as expected. Domain helpers should keep both sides synchronized:

~~~java
public void addItem(OrderItem item) {
    items.add(item);
    item.setOrder(this);
}

public void removeItem(OrderItem item) {
    items.remove(item);
    item.setOrder(null);
}
~~~

### 6.2. Cascade

Do not default to `CascadeType.ALL` on every association. For entities like `Customer`/`Product`/`User` shared across multiple aggregates, `REMOVE` or `MERGE` cascades can produce unintended effects.

### 6.3. Collection Semantics

- `List` when ordering is part of the domain.
- `Set` when uniqueness is genuine domain semantics and `equals`/`hashCode` are stable.
- `Map` when keys carry domain meaning.
- Do not switch `List` to `Set` merely to dodge `MultipleBagFetchException`.

## 7. Schema Migrations and Compatibility

- [ ] Migrations are versioned with Flyway/Liquibase or an equivalent process.
- [ ] Fresh migrations run cleanly from an empty database.
- [ ] Upgrade migrations run cleanly from a representative prior schema/data version.
- [ ] Migrations already applied to shared/production environments are never edited.
- [ ] DDL executes against the exact target database vendor/version.
- [ ] Indexes, constraints, triggers, functions, and policies are verified separately.
- [ ] Hibernate `ddl-auto` cannot accidentally modify schema outside migrations.
- [ ] Production sets an explicit schema policy (typically `validate`/`none` when migrations own the schema).
- [ ] Migrations have a lock, runtime, and data-impact plan.
- [ ] Expand/backfill/contract is used when multi-version compatibility is needed.
- [ ] A realistic forward-fix/rollback strategy exists.

### 7.1. Expand–Migrate–Contract

For breaking schema changes:

1. Add the new column/table/object while preserving the old path.
2. Deploy code compatible with both formats when required.
3. Backfill data in resumable batches.
4. Switch reads/writes to the new format.
5. Reconcile data and monitor legacy consumers.
6. Drop old objects in a subsequent release.

Do not combine adding a column, backfilling millions of rows, and dropping the old column into one operation without a lock and rollback plan.

### 7.2. Production Indexes

In PostgreSQL, `CREATE INDEX CONCURRENTLY` has specific transaction restrictions and operational behavior. Test migration syntax on the real database; assess runtime, locks, and disk impact against production-like data.

### 7.3. Schema Validation

Hibernate `validate` helps catch some table/column/type mismatches, but it does not replace catalog assertions for partial indexes, triggers, RLS, grants, or function definitions.

## 8. Naming Strategy and Physical Identifiers

- [ ] Active `ImplicitNamingStrategy` is clearly known.
- [ ] Active `PhysicalNamingStrategy` is clearly known.
- [ ] Spring Boot/Hibernate versions use compatible strategy classes.
- [ ] Table/column/sequence/join-table names match migrations.
- [ ] JPQL entity/property names are not confused with native SQL physical names.
- [ ] Schema/catalog/`search_path` are explicitly defined.
- [ ] App runtime role holds privileges on tables and sequences.
- [ ] Quoted identifiers/case folding/reserved words are handled explicitly.
- [ ] No identifier collisions occur after normalization/truncation.
- [ ] Changing naming strategies has a migration and compatibility plan.

### 8.1. Inspect Actual Objects

Inspect the schema catalog or migration output to verify physical names. Do not read annotations alone and assume Hibernate uses the literal string verbatim; physical naming strategies transform logical identifiers.

### 8.2. Native SQL

Native queries must use physical table/column names and database-appropriate quoting. JPQL/HQL uses entity/property names. The two query types operate in separate namespaces.

## 9. Transaction Boundaries

- [ ] Transactions begin at the appropriate application service/use-case boundary.
- [ ] Related reads and writes share the same transaction when atomicity is required.
- [ ] Transactions do not wrap long network calls unnecessarily.
- [ ] Transaction propagation is clearly understood.
- [ ] Checked/runtime exceptions and rollback rules are defined.
- [ ] `REQUIRES_NEW` is used only when an independent transaction is genuinely needed.
- [ ] Self-invocation does not accidentally bypass the Spring transaction proxy.
- [ ] Async jobs create their own transactions and persistence contexts.
- [ ] `EntityManager`s/managed entities are never shared across threads.
- [ ] Transaction timeouts fit the workload.

### 9.1. Service Boundary

Example:

~~~java
@Transactional
public OrderResponse createOrder(CreateOrderCommand command) {
    Customer customer = customerRepository
        .findByIdAndOrganizationId(
            command.customerId(), command.organizationId())
        .orElseThrow(CustomerNotFoundException::new);

    PurchaseOrder order = PurchaseOrder.create(
        command.orderNumber(), customer);

    orderRepository.save(order);
    return mapper.toResponse(order);
}
~~~

The transaction encompasses loading, validating, creating the aggregate, and flush/commit. The response DTO is mapped while required data remains accessible.

### 9.2. Rollback Behavior

- [ ] Test constraint violation rollback.
- [ ] Test exceptions occurring after partial writes.
- [ ] Confirm audit/outbox rows roll back together when in the same transaction.
- [ ] Confirm external side effects do not occur before commit without an appropriate safeguard.

### 9.3. Do Not Hold Transactions Open While Waiting on External Services

If calling payment/email/HTTP services is needed, consider an outbox or workflow orchestration. Keeping a DB transaction open during network calls holds connections and locks for too long.

## 10. Entity Lifecycle and Dirty Checking

- [ ] New/managed/detached/removed states are understood across code paths.
- [ ] Managed entities are modified inside transactions.
- [ ] `merge` return values are never discarded.
- [ ] Spring Data `save` return values are retained when merges can occur.
- [ ] Code does not assume `save` always persists or always merges.
- [ ] Detached objects are not mutated while expecting dirty checking.
- [ ] Entity graphs from HTTP requests are never merged blindly.
- [ ] Partial updates use commands/DTOs with explicit null semantics.
- [ ] Bulk/native DML includes a plan to clear/refresh the persistence context.
- [ ] Flush timing and commit timing are not confused.

### 10.1. Preferred Pattern for Commands

Load the managed entity by ID and scope, check permissions/business rules, then invoke the domain method:

~~~java
@Transactional
public void cancel(Long id, Long organizationId) {
    PurchaseOrder order = repository
        .findByIdAndOrganizationId(id, organizationId)
        .orElseThrow(OrderNotFoundException::new);

    order.cancel();
}
~~~

Calling `save` again after mutating fields is unnecessary when the entity is already managed and the transaction remains open.

### 10.2. Merge

If `merge` is chosen intentionally:

- [ ] Source state is complete/authoritative per contract.
- [ ] Returned managed instance is retained.
- [ ] Cascade graph is controlled.
- [ ] `@Version`/stale state is handled.
- [ ] Collection/orphan semantics are tested.
- [ ] Detached source is not mutated further after merging.

## 11. Fetch Strategy and Query Shape

- [ ] To-one/to-many associations are distinguished properly.
- [ ] Default mappings do not accidentally EAGER-load overly broad graphs.
- [ ] Every use case has an appropriate fetch plan.
- [ ] No N+1 queries occur in loops or serializers.
- [ ] `JOIN FETCH` on to-many relations does not cause uncontrolled row multiplication.
- [ ] Multiple collection bags are not fetched together if doing so triggers `MultipleBagFetchException`.
- [ ] Root pagination is not combined with unsafe collection fetch joins.
- [ ] Batch fetch/subselect is chosen based on access patterns.
- [ ] DTO projections are used when only read models or specific columns are needed.
- [ ] Query count, rows, and payload size are measured.

### 11.1. List and Detail Are Distinct Use Cases

List pages typically need lean DTOs: ID, number, status, customer name, counts. Detail pages may load a small collection. Large exports require streaming/chunking. Never create a single default entity graph that loads every association for every endpoint.

### 11.2. N+1

Check SQL counts when page size increases from 10 to 50. If query count grows linearly with the number of root entities, look for lazy associations accessed inside loops.

### 11.3. Batch Fetching

Measure batch sizes with a cold persistence context and a representative dataset. Batch fetching reduces round trips but does not eliminate child rows and does not replace DTO projections when only aggregates are needed.

### 11.4. Collection Fetch Pagination

Page IDs first, then fetch to-one/child data for that ID set. Enable `fail-on-pagination-over-collection-fetch` if supported by your Hibernate version to catch unsafe queries early.

## 12. SQL, Indexes, and Execution Plans

- [ ] Generated SQL is observed for critical queries.
- [ ] Tenant/status/soft-delete predicates are properly applied.
- [ ] Join keys have appropriate indexes.
- [ ] Composite indexes for filters/sorts are evaluated against the workload.
- [ ] Foreign key columns are indexed where needed for joins/deletes.
- [ ] Unused columns/collections are not selected.
- [ ] Count queries have accurate semantics with joins.
- [ ] Native queries have been executed on the actual target database engine.
- [ ] `EXPLAIN`/`EXPLAIN ANALYZE` is inspected on representative data for key queries.
- [ ] Actual rows, buffers, sort/hash spills, and plans are reviewed.

### 12.1. Indexes Are Not Just a Checklist Based on `WHERE`

Select indexes based on selectivity, predicate order, sorting, joins, data distribution, and write overhead. An index that speeds up SELECTs can slow down INSERT/UPDATEs and increase storage.

### 12.2. Do Not Use H2 Query Plans to Evaluate PostgreSQL

Execution plans belong to the specific database optimizer. Performance tests require the production engine/version and realistic data distribution.

### 12.3. Count Queries

If a root query joins a to-many relation, `COUNT(*)` may count child rows instead of root entities. Use `COUNT(DISTINCT root.id)` or a dedicated count query scoped to the business criteria.

## 13. Tenant Isolation and Authorization

- [ ] Tenant/organization ID comes from a trusted principal/context; client-supplied values are never trusted.
- [ ] Every read/write query enforces the appropriate scope.
- [ ] Repository methods do not permit accidental ID-only lookups where scope is mandatory.
- [ ] Association references are verified to belong to the same tenant.
- [ ] Composite FKs are used where needed to enforce same-tenant integrity.
- [ ] RLS policies are tested using the runtime role when RLS is used.
- [ ] Superusers/table owners are never used as evidence of RLS enforcement.
- [ ] Cache keys include tenant scope when data is tenant-dependent.
- [ ] Background jobs carry explicit tenant context.
- [ ] Admin/global access requires distinct privileges and is audited.

### 13.1. An ID Is Not Authorization

Knowing an Order ID does not mean the caller is authorized to access that Order. Query by both ID and trusted organization ID, and enforce permission checks:

~~~java
repository.findByIdAndOrganizationId(orderId, trustedOrgId);
~~~

### 13.2. RLS and Application Predicates

RLS can serve as an extra layer of defense. Application predicates still clarify queries, reduce scans, and avoid total dependence on session context. Test both database policies and service authorization.

### 13.3. Tenant Context and Connection Pools

If RLS uses session variables, ensure context is safely set and cleared per transaction/connection. Connection pools reuse physical connections; tenant context must never leak to the next request.

## 14. Constraints and Valid Data

- [ ] PK/UNIQUE/FK/CHECK/NOT NULL constraints exist in migrations.
- [ ] Business key scope is accurate (global, organization, year, store, etc.).
- [ ] Soft-delete uniqueness is explicitly modeled.
- [ ] Composite FKs enforce necessary relationship invariants.
- [ ] Application validation still provides user-friendly errors.
- [ ] Database constraints serve as the final guard across all writers.
- [ ] Error mapping distinguishes unique/FK/check/not-null failures.
- [ ] SQLState/constraint names are tested on the target DB if application code relies on them.
- [ ] Legacy data is audited before adding new constraints.
- [ ] `NOT VALID`/deferred constraint validation rollout is planned if supported by the database.

### 14.1. Application Validation Does Not Replace Database Constraints

Check-then-insert suffers from race conditions. `UNIQUE` constraints remain necessary whenever business rules require uniqueness under concurrency.

### 14.2. Error Handling

Do not map every `DataIntegrityViolationException` to "duplicate key." Identify the relevant root cause/constraint; FK, CHECK, and NOT NULL violations carry distinct meanings.

### 14.3. Reconciling Legacy Data

Before adding a constraint, run queries to find duplicates, orphans, and out-of-range rows. Remediate existing data before validating the constraint.

## 15. Concurrency and Locking

- [ ] Entities with critical concurrent updates use `@Version` where appropriate.
- [ ] Stale updates translate into understandable conflicts.
- [ ] Pessimistic locks are used only with clear justification.
- [ ] Lock timeouts and deadlocks are handled.
- [ ] Locks are never held across network calls.
- [ ] Retries apply only to transient errors and safely retryable operations.
- [ ] Idempotency keys/unique constraints guard against duplicate commands.
- [ ] Concurrency tests use multiple transactions/connections.
- [ ] Tests run against the production database whenever semantics depend on the vendor.

### 15.1. Optimistic Locking

~~~java
@Version
private long version;
~~~

Verify that when two transactions read the same version, one commits first and the second encounters a conflict. Never test with only a single thread.

### 15.2. Pessimistic Locking

If using `PESSIMISTIC_WRITE`, `NOWAIT`, or `SKIP LOCKED`, verify SQL and behavior on the target database. Define timeout and retry policies.

### 15.3. Retries

Do not retry every exception. Retrying deadlock/serialization failures can be appropriate if the transaction restarts from scratch and the command is idempotent. Unique violations are typically business conflicts, not transient errors.

## 16. Caching and Consistency

- [ ] Identify whether L1, Hibernate L2, query cache, or application caches are in use.
- [ ] Cache regions/TTL/eviction policies are defined.
- [ ] Updates/deletes invalidate the right cache entries.
- [ ] Cache keys include tenant/organization scope.
- [ ] Bulk/native DML handles cache invalidation properly.
- [ ] Managed entities or lazy proxies are never cached as shared objects.
- [ ] Cold/warm behaviors are measured.
- [ ] Read-your-writes requirements are satisfied.
- [ ] Eventual consistency guarantees are documented for consumers.

### 16.1. L1 Cache

L1 lives for the duration of a persistence context. After bulk DML or native JDBC updates, managed entities can become stale. Clear/refresh at the right time and avoid mixing write paths unnecessarily.

### 16.2. L2/Query Cache

Caches can make test query counts appear artificially low. Verify cold paths and invalidation. Do not use caching to mask N+1 queries or poor query shapes.

### 16.3. Application Caches

If caching DTOs by ID, keys must include all necessary scoping dimensions. A cache key omitting tenant scope can leak data even when database queries are properly scoped.

## 17. Post-Commit Events and Side Effects

- [ ] Emails/HTTP calls/payments/event publishing never occur before required transactions commit.
- [ ] Event payloads carry stable identifiers/versions.
- [ ] Consumers are idempotent.
- [ ] When DB + messaging atomicity is required, use an outbox or proven equivalent.
- [ ] Outbox rows are written inside the same transaction as aggregate changes.
- [ ] Publisher retries cannot emit uncontrolled duplicate side effects.
- [ ] Audit events capture actor, timestamp, correlation, and business context appropriately.

### 17.1. `@TransactionalEventListener`

If using `AFTER_COMMIT`, verify behavior on transaction rollback and when the listener fails. An after-commit listener does not make external side effects atomic with the DB; if the process crashes after commit before publishing, an outbox may be required.

### 17.2. Outbox

Outbox rows share the transaction with entity updates. Workers poll/claim and publish; this requires unique event IDs, retries, locks/leases, and consumer idempotency.

### 17.3. Do Not Publish While Holding Long Transactions

Calling a broker or network service directly inside a transaction prolongs connection and lock duration. Design side effects around explicit transaction semantics.

## 18. Validation, Domain Invariants, and Lifecycle Callbacks

- [ ] Invariants live in appropriate domain/service layers.
- [ ] Bean Validation constraints reflect input contracts.
- [ ] Database constraints safeguard the final persisted state.
- [ ] `@PrePersist`/`@PreUpdate` perform only lifecycle-appropriate work.
- [ ] ORM callbacks are not relied upon by writers using JDBC/native SQL.
- [ ] Audit fields are updated at the proper layer.
- [ ] Bulk DML interaction with callbacks/versions is verified.
- [ ] Domain state transitions include before/after tests.

### 18.1. Callbacks Are Not Triggers

JPA lifecycle callbacks run only on provider-managed lifecycle paths. Native SQL, direct JDBC, or ETL bypasses callbacks. If an invariant must apply to every writer, consider database constraints/triggers or ensure all writers go through a shared service contract.

### 18.2. Bean Validation Does Not Replace CHECK

Pre-persist validation produces friendly errors. `CHECK`/`NOT NULL` constraints protect the database from alternative write paths and race conditions.

## 19. Testing Mappings and Repositories

- [ ] Repository methods are genuinely invoked in tests.
- [ ] Tests cover diverse data and boundary cases.
- [ ] Tests flush to force SQL generation when needed.
- [ ] Tests clear or open a new `EntityManager` to prevent L1 from masking bugs.
- [ ] Cascade and orphan removal are tested.
- [ ] Lazy loading and transaction boundaries are tested.
- [ ] Paging/count/sorting are tested.
- [ ] Native SQL runs on the target database engine.
- [ ] Generated IDs and sequences are tested.
- [ ] Exceptions and constraints are tested.

### 19.1. Flush in Tests

~~~java
repository.save(order);
entityManager.flush();
entityManager.clear();
~~~

`flush` emits pending SQL; `clear` evicts managed objects from L1. Query again afterward to verify the real read path. If tests need commit visibility, use a new transaction.

### 19.2. Independent SQL Verification

For critical invariants, query physical columns/joins/constraints with `JdbcTemplate` instead of validating solely through the same mapping under test.

### 19.3. Avoid Brittle Implementation Assertions

Avoid asserting Hibernate aliases, exact SQL whitespace, consecutive sequence IDs, or full error messages. Assert data, invariants, constraint behavior, and SQL properties that form real contracts.

## 20. Testing on the Actual Production Database

- [ ] Integration suite uses the same database vendor.
- [ ] Database image/version is pinned.
- [ ] JDBC driver version is compatible.
- [ ] Flyway/Liquibase runs before Hibernate validation.
- [ ] Native SQL/functions/operators are executed.
- [ ] Data types/UUIDs/timezones/precision are verified.
- [ ] Indexes/partial indexes/constraints/triggers are tested.
- [ ] Isolation/locking/concurrency are tested where relevant.
- [ ] RLS/permissions are tested using the runtime role.
- [ ] Testcontainers/CI runtime is properly configured.

### 20.1. H2 Remains Useful

H2 can give fast feedback on portable mappings/queries and simple repository logic. However, H2 is not a miniature PostgreSQL/MySQL. Do not use H2 compatibility mode to prove vendor-specific SQL, migrations, or locking.

### 20.2. `@DataJpaTest`

Inspect the actual `DataSource` used by slice tests. Spring Boot may replace the `DataSource` with an embedded database if configured to allow it. Use `Replace.NONE` when you must retain a container `DataSource` and supply real connection details.

### 20.3. Testcontainers

Use a container matching the production engine/version. CI must provide a Docker-compatible runtime; if the integration suite cannot run, report that explicitly rather than silently falling back to H2 and treating it as verified.

## 21. Testing Migrations and Upgrade Paths

- [ ] Migrations run cleanly on an empty schema.
- [ ] Migrations from prior versions run cleanly against representative data.
- [ ] Backfills are resumable or have clear error-handling procedures.
- [ ] Post-migration data audits find no orphans/duplicates/out-of-range values.
- [ ] Index/constraint definitions are accurate.
- [ ] Post-import sequence states are safe.
- [ ] Runtime role has necessary grants.
- [ ] Hibernate `validate` succeeds on the migrated schema.
- [ ] Old/new app versions are mutually compatible during rollout when required.
- [ ] Rollback/forward-fix procedures are rehearsed.

### 21.1. Migrations Are Not Only DDL

Migrations can alter data semantics, defaults, triggers, indexes, RLS, grants, and query performance. Verify both data transformations and runtime behavior.

### 21.2. Upgrade Tests

Provision a database using the previous release's schema, seed legacy data, run the new migration, then start the new code. This provides stronger evidence than running migrations on an empty database alone.

## 22. Connection Pools and Database Connectivity

- [ ] Pool implementation and version are identified.
- [ ] Maximum pool size aligns with the database connection budget.
- [ ] Connection timeout is reasonable.
- [ ] Idle/max lifetime settings fit the DB/proxy environment.
- [ ] Leak detection/metrics are enabled appropriately.
- [ ] Connection validation/keepalive matches the environment.
- [ ] Transactions do not hold connections longer than necessary.
- [ ] Pool exhaustion is observable and alerted.
- [ ] Database `max_connections` accommodates all pods/workers/jobs combined.

### 22.1. Calculate Total Connection Budget

For example, 8 pods with a max pool of 20 each:

~~~text
8 × 20 = 160 connections
~~~

Add migration jobs, workers, admin tools, and other services. Never size per-pod pools while forgetting the global database limit.

### 22.2. Larger Pool Sizes Are Not Always Better

Too many connections can increase DB contention and lower throughput. Measure queue time, active connections, DB CPU, and latency before raising pool sizes.

### 22.3. Leak Detection

When connections/transactions are held too long, check for slow queries, network calls inside transactions, unclosed streams, and exception paths.

## 23. Timeouts, Retries, and Failure Handling

- [ ] Query timeouts are configured for operations with explicit SLAs.
- [ ] Transaction timeouts fit the workload.
- [ ] Lock timeouts/deadlocks are handled.
- [ ] Connection acquisition timeouts are distinguished from query timeouts.
- [ ] Retries are bounded with backoff and jitter where appropriate.
- [ ] Retries do not repeat non-idempotent side effects.
- [ ] Database unavailability maps to appropriate operational errors.
- [ ] Exceptions are never swallowed to return fake success.
- [ ] Rollback state is verified after failures.

### 23.1. Error Classification

| Error Type | Example | Common Handling |
|---|---|---|
| Validation/domain | Invalid status transition | Return business error |
| Constraint | Unique/FK/CHECK violation | Map according to constraint/business rule |
| Optimistic conflict | Stale version | Return conflict or reload/resolve |
| Deadlock/serialization | Transaction aborted | Retry full transaction if safe |
| Connection failure | DB/pool unreachable | Fail fast, circuit breaker/alert per architecture |
| Query timeout | Query exceeds time limit | Investigate plan/locks/load; do not retry infinitely |

### 23.2. Do Not Retry Duplicate Keys as Transient Errors

Unique violations usually signify a conflict or duplicate command. Immediately retrying the exact same payload typically triggers the same error.

### 23.3. Do Not Retry Partial Transactions

When a transaction is aborted, retry the entire use case in a new transaction. Never reuse an `EntityManager` or connection in a broken state.

## 24. Observability: Logs, Metrics, and Tracing

- [ ] SQL logging can be enabled for diagnostics.
- [ ] Bind parameter logging does not expose PII/secrets.
- [ ] Slow query logs/APM spans are collected.
- [ ] Query counts or N+1 detection are observable.
- [ ] Connection pool metrics are graphed on dashboards.
- [ ] Transaction duration and rollback rates are measured.
- [ ] Lock waits/deadlocks are observable in the DB.
- [ ] Error rates are classified by SQLState/exception class.
- [ ] Correlation IDs link requests, service spans, and database spans.
- [ ] Logs do not dump entire entity graphs or sensitive data.

### 24.1. Useful Metrics

- Request latency p50/p95/p99.
- DB query duration.
- Queries per request.
- Connection acquisition time.
- Active/idle/pending pool connections.
- Transaction duration.
- Rollback/deadlock/timeout counts.
- Rows returned/affected if instrumentation supports it.
- Cache hit/miss/invalidation rates.

### 24.2. SQL Logs in Production

Avoid enabling bind-parameter `TRACE` logging broadly when personal data, tokens, addresses, or payment details are present. Prefer APM/slow query logging and controlled sampling.

### 24.3. Correlation

An order-creation request should be traceable via request ID across service logs, transaction/DB spans, outbox events, and consumer processing. Correlation does not require logging raw SQL parameter values.

## 25. Security of Database Connections and SQL

- [ ] Credentials come from an appropriate secret manager/environment.
- [ ] App runtime role obeys least privilege.
- [ ] Migration role is separated from runtime role where appropriate.
- [ ] TLS/encryption follows environment policy.
- [ ] SQL parameters are bound; user input is never concatenated.
- [ ] Dynamic table/column/order expressions are whitelisted.
- [ ] Native SQL is reviewed for tenant predicates and injection safety.
- [ ] RLS/permissions are tested using the actual runtime role.
- [ ] Credentials never appear in logs/test reports/repositories.
- [ ] Database network access is restricted per environment.

### 25.1. Dynamic Sorting

Never bind a column name using a JDBC parameter. If sort fields come from a request, map them through a whitelist:

~~~java
Map<String, Sort> allowed = Map.of(
    "createdAt", Sort.by(DESC, "createdAt"),
    "orderNumber", Sort.by(ASC, "orderNumber")
);
~~~

Never concatenate raw client strings into `ORDER BY`.

### 25.2. Runtime Role

Applications should not run as database superuser/owner unless strictly necessary. Test grants, sequence privileges, schema usage, and RLS using a production-equivalent role.

## 26. Data Retention, Deletion, and Privacy

- [ ] Soft-delete/hard-delete rules are defined.
- [ ] Retention periods and archival workflows are clear.
- [ ] Foreign key delete behavior is appropriate.
- [ ] PII fields have access/masking policies.
- [ ] Logs/traces do not record unnecessary sensitive data.
- [ ] Backup/restore and deletion obligations are accounted for.
- [ ] Caches and search indexes are invalidated when data is deleted.
- [ ] Audit trails preserve required data without storing excess sensitive details.

### 26.1. Soft Delete Does Not Automatically Satisfy Privacy Deletion

If policy requires physical deletion or anonymization, setting `deleted_at` alone may be insufficient. Review backups, replicas, caches, exports, and downstream systems.

### 26.2. Foreign Keys and Retention

Hard-deleting a parent may be blocked by an FK or cascade-delete children. Define each table's retention policy before enabling cascades.

## 27. Batch Jobs, Streaming, and Bulk Processing

- [ ] Jobs use an explicit chunk size.
- [ ] Persistence contexts do not grow without bound.
- [ ] Flush/clear is applied properly during batched entity writes.
- [ ] JDBC batching is configured and measured separately.
- [ ] Read streaming has a clear transaction/cursor lifecycle.
- [ ] Lazy loads inside loops do not cause N+1.
- [ ] Jobs support checkpointing/resume/idempotency.
- [ ] Failures mid-batch do not leave partial state outside contract.
- [ ] Jobs do not hold connections/transactions too long.

### 27.1. Flush/Clear per Chunk

~~~java
for (int i = 0; i < items.size(); i++) {
    entityManager.persist(map(items.get(i)));

    if ((i + 1) % 50 == 0) {
        entityManager.flush();
        entityManager.clear();
    }
}
~~~

After `clear`, all earlier entities are detached. Do not keep references and mutate them as if they were still managed.

### 27.2. `StatelessSession`

Hibernate `StatelessSession` has different semantics than stateful `Session`: no persistence context, dirty checking, or typical cascading. Use it only when trade-offs are understood and tested separately.

### 27.3. Job Retries

Chunk retries require idempotency or checkpoints. A batch may commit right before a worker dies; retries must not create duplicate rows or side effects.

## 28. Test Data and Environments

- [ ] Test fixtures reflect realistic cardinality and data shapes.
- [ ] Tests are independent of execution order.
- [ ] Databases/schemas are isolated across suites/parallel workers.
- [ ] Test transaction rollback behavior is well understood.
- [ ] Migration tests cover both clean schemas and prior schemas.
- [ ] H2 is not treated as a substitute for the production DB.
- [ ] Testcontainers images/versions are pinned.
- [ ] Runtime roles and permissions are simulated.
- [ ] Cold vs warm cache states are distinguished in benchmarks.
- [ ] Test data contains no real secrets/PII.

### 28.1. Small Tests Can Hide Cardinality Issues

Two Orders and two Items are not enough to uncover N+1 or row multiplication. Build datasets with 20–100 roots, uneven child counts, and some roots with high cardinality.

### 28.2. Data Skew

Multi-tenant applications often have both small and large tenants. A query plan for 10 rows can differ completely from 5 million rows. Include large/representative tenants in performance tests.

## 29. Performance Acceptance Criteria

- [ ] p95/p99 SLAs are defined for endpoints/jobs.
- [ ] Query counts have reasonable bounds.
- [ ] Rows/bytes returned do not exceed requirements.
- [ ] Query plans are reviewed on representative datasets.
- [ ] Indexes do not introduce unacceptable write overhead.
- [ ] Pool wait time does not dominate request latency.
- [ ] Heap/persistence context size is monitored for large graphs.
- [ ] Load tests simulate concurrency matching expected traffic.
- [ ] Regression baselines are recorded for critical queries.
- [ ] Alert thresholds and responsible owners are established.

### 29.1. Measure Across Multiple Layers

A slow request can stem from:

1. Waiting on the connection pool.
2. Waiting on locks.
3. Database execution.
4. Network/result transfer.
5. Hibernate hydration/dirty checking.
6. DTO mapping/serialization.

Measuring total request latency alone does not reveal where the bottleneck resides.

### 29.2. Do Not Optimize Solely for Query Count

One query returning hundreds of thousands of rows can be slower than a few well-targeted small queries. Measure rows, bytes, DB time, app time, and concurrency.

### 29.3. Regression Thresholds

Performance tests should run in a sufficiently stable environment. Use p95/p99 across multiple runs; avoid setting tight millisecond thresholds in unit tests on noisy CI hosts.

## 30. Deployment and Rolling Compatibility

- [ ] Migrations are deployed in the right sequence relative to app versions.
- [ ] New schemas remain compatible with old app versions during rolling deploys when needed.
- [ ] New app versions run cleanly on migrated schemas.
- [ ] Background workers/consumers are also compatible during schema transitions.
- [ ] No two versions use incompatible ID generators/sequences simultaneously.
- [ ] Feature flags/traffic rollout plans exist.
- [ ] Read/write paths are independently observable.
- [ ] Rollout halt conditions and decision owners are defined.
- [ ] Rolling back app binaries does not render the schema unable to read written data.

### 30.1. Migration First or Application First?

There is no single order for all changes. Additive schemas can often migrate before deploying the app. Destructive renames/drops require expand–contract across multiple releases. Document an explicit compatibility matrix.

### 30.2. Feature Flags

When changing a query path or read model, consider rolling out by percentage of traffic or tenants. Monitor correctness, latency, and error rates before expanding rollout.

### 30.3. Consumer Lag

If outbox/event consumers have not finished processing older payloads, do not drop columns or tables that older consumers still require.

## 31. Rollback and Recovery

- [ ] Application versions can roll back without losing newly written data.
- [ ] Destructive migrations have recovery/forward-fix plans.
- [ ] Backup/restore points are defined according to release risk.
- [ ] A plan exists to reconcile sequence/identifier state after rollback.
- [ ] A plan exists to handle already-published outbox/events.
- [ ] Cache invalidation can be re-executed.
- [ ] Data repair scripts are reviewed and support dry-runs.
- [ ] Partial rollouts/mixed schemas are detectable.

### 31.1. Schema Rollbacks Are Not Always Safe

If the new app has already written data to a new column or enum value, rolling back the schema can lose data. A forward-fix is often safer than rolling back DDL. Base the decision on data compatibility.

### 31.2. Recovery Scripts

Data repair scripts need:

- Explicit scope predicates.
- Dry-run mode/affected-row reporting.
- Transaction/chunking strategy.
- Backups/checkpoints.
- Post-execution verification.

## 32. Runbooks and Operations

- [ ] Database/pool/query dashboards are available.
- [ ] Alerts exist for connection exhaustion, deadlocks, slow queries, and error rates.
- [ ] Runbooks document how to investigate N+1, lock waits, and pool leaks.
- [ ] An owner/on-call is assigned for database migrations and incidents.
- [ ] An approved procedure exists for killing/canceling long-running queries.
- [ ] Controlled guidelines exist for scaling workers/pools.
- [ ] Procedures exist for restoring and verifying data.
- [ ] A way exists to inspect currently applied migration versions.
- [ ] A way exists to verify app version and schema compatibility.

### 32.1. Diagnostic Queries

Prepare database-appropriate queries to inspect active sessions, locks, long-running queries, sequence states, and migration history. Run queries only with proper authorization and a clear understanding of production impact.

### 32.2. Do Not Fix Pool Exhaustion by Immediately Increasing Pool Size

First determine whether connections are held by slow queries, long transactions, unclosed streams, lock waits, or traffic spikes. Increasing pool size when the DB is already overloaded can make the outage worse.

## 33. Checklist by Change Type

| Change Type | Priority Checks |
|---|---|
| New entity | Mapping, ID, constraints, indexes, migration, lifecycle |
| New association | Owning side, FK, cascade, fetch plan, orphan behavior |
| New repository query | Tenant scope, joins, N+1, count, pagination, plan |
| Native SQL | Physical names, parameter binding, vendor integration test, L1/cache |
| Bulk update/delete | Predicates, version, callbacks, clear/refresh, affected rows |
| Migration | Data audit, locks, compatibility, catalog, upgrade/rollback |
| Cache | Key scope, invalidation, staleness, serialization |
| Concurrency | `@Version`/locks, isolation, idempotency, retries |
| Batch job | Chunking, flush/clear, JDBC batching, resume, pool |
| Identifier change | Generator, optimizer, sequence state, rolling compatibility |
| Naming change | Physical names, migration, native SQL, external consumers |
| Multi-tenant change | Trusted context, composite FK, RLS, cache keys |

## 34. Pre-Release Sign-Off Template

Checklist results can be recorded using this template:

~~~text
Feature:
Owner:
Release:
Database vendor/version:
Hibernate/Spring Boot version:
Migration version:

Mapping:
  Status: PASS / N/A / BLOCKED
  Evidence:

Transaction and lifecycle:
  Status:
  Evidence:

Query and performance:
  Status:
  Evidence:

Tenant/security:
  Status:
  Evidence:

Concurrency/cache:
  Status:
  Evidence:

Migration/upgrade:
  Status:
  Evidence:

Tests/CI:
  Status:
  Evidence:

Deployment/rollback:
  Status:
  Evidence:

Open risks:
Accepted by:
Review date:
Revisit condition:
~~~

### 34.1. Risks Must Be Scoped

Never write "performance will be checked later." Specify which endpoint, which traffic limit, which metric, the accountable owner, and the exact revisit date or trigger condition.

### 34.2. Evidence Must Be Reproducible

Link to test reports, migration runs, sanitized `EXPLAIN` outputs, or dashboard panels. Reviewers must be able to verify independently without relying solely on verbal confirmation.

## 35. Minimum Criteria for Releasing Hibernate Data Access

A feature is generally not ready for release if any of the following remain:

- Production schema lacks the corresponding migration.
- Migrations have not run on the right database vendor/version.
- Entity mappings and physical schema mismatch.
- Transaction boundaries are unclear or rollback behaves improperly.
- Tenant/authorization predicates are untested.
- Severe N+1 queries or uncontrolled collection-fetch pagination exist.
- Critical constraints are validated only in Java without database protection where required.
- Detached merges discard the returned instance or risk null overwrites.
- Concurrency can create duplicates/lost updates without constraints/versioning/locking.
- Cache can leak another tenant's data or stay stale after writes.
- Required integration tests have not run.
- High-risk migrations lack a rollback/recovery plan.

### 35.1. Not Every Feature Needs Every Test Type

A simple read-only lookup may not require a dedicated concurrency test. A payment workflow or invoice-number allocator demands deeper verification. Choose tests based on risk and invariants, marking N/A with clear justification.

### 35.2. Do Not Replace Code Review with a Checklist

A checklist helps prevent overlooking whole risk categories. Reviewers still need to read mappings, queries, migrations, service logic, and test code.

## 36. Integrated Practice Exercises

### Exercise A — Prepare a New Aggregate

1. Create `Order` and `OrderItem` entities.
2. Choose an identifier strategy and sequence.
3. Declare owning/inverse relationships.
4. Write migrations for PK/FK/UNIQUE/CHECK/indexes.
5. Write a transactional service to create the aggregate.
6. Verify generated IDs and persisted rows with SQL.
7. Run Testcontainers against the production database.

### Exercise B — Add a List Endpoint

1. Define required DTO fields.
2. Write a query enforcing the organization predicate.
3. Choose to-one JOINs and projections/counts for to-many relations.
4. Verify pagination and count queries.
5. Measure query counts and actual rows.
6. Inspect `EXPLAIN` on representative data.
7. Test for absence of IDOR/cross-tenant access.

### Exercise C — Add a Status-Update Workflow

1. Accept a command DTO.
2. Load the managed `Order` using a trusted scope.
3. Verify authorization and state transitions.
4. Apply `@Version`.
5. Commit the update and outbox event in the same transaction.
6. Test stale updates and duplicate commands.
7. Confirm row/version/outbox via independent SQL.

### Exercise D — Add Soft Delete

1. Choose `deleted_at` semantics.
2. Create a partial unique index if needed.
3. Update repository filters.
4. Define restore behavior.
5. Test native SQL/JDBC writers.
6. Check cache invalidation.
7. Reconcile duplicate active business keys.

### Exercise E — Upgrade Hibernate

1. Document current versions/dialect/generators/naming strategies.
2. Upgrade dependencies on a dedicated branch.
3. Run migrations from an earlier schema.
4. Verify sequences/optimizers and physical names.
5. Run repository and native SQL integration tests.
6. Inspect generated SQL and schema catalog.
7. Test rolling compatibility/rollback if needed.

### Exercise F — Check Production Readiness

1. Walk through the entire checklist.
2. Attach evidence to every PASS item.
3. Mark N/A and BLOCKED explicitly.
4. Identify open risks and owners.
5. Run CI/DB integration/performance suites per scope.
6. Rehearse migrations and recovery.
7. Enable traffic only once release criteria are satisfied.

## 37. Short Pull-Request Review Checklist

### Schema and Mapping

- [ ] Entities/columns/relationships match the schema.
- [ ] Migrations run on the production DB engine.
- [ ] PK/FK/UNIQUE/CHECK/NOT NULL are accurate.
- [ ] Indexes and generator/naming strategies are verified.

### Application and Transactions

- [ ] Transaction boundaries are clear.
- [ ] Managed/detached lifecycles are accurate.
- [ ] `merge`/`save` return values are retained.
- [ ] Authorization/tenant scope is verified.
- [ ] Cascade/orphan removal is intentional.

### Queries and Performance

- [ ] No uncontrolled N+1 queries.
- [ ] Fetch plans fit cardinality.
- [ ] Pagination/count queries are correct.
- [ ] Queries/rows/plans measured where needed.
- [ ] Pool/timeouts match the workload.

### Consistency and Security

- [ ] `@Version`/locking/idempotency are appropriate.
- [ ] Cache invalidation and tenant keys are accurate.
- [ ] Events/outbox define clear consistency contracts.
- [ ] SQL parameters are safely bound.
- [ ] Runtime DB role holds least privilege.

### Tests and Operations

- [ ] Unit/repository/integration tests pass.
- [ ] Database-specific tests run on the real engine.
- [ ] Migration upgrade path is tested.
- [ ] Logs/metrics/alerts are observable.
- [ ] Rollout/rollback/runbooks are clear.

## 38. Summary: Ship Only with Evidence at the Right Layer

~~~mermaid
flowchart TD
    A[Hibernate feature ready for review] --> B[Mapping + schema]
    B --> C[Transaction + lifecycle]
    C --> D[Query + performance]
    D --> E[Security + consistency]
    E --> F[Production DB tests]
    F --> G[Migration + rollout]
    G --> H[Observability + recovery]
    H --> I{Critical checks PASS?}
    I -->|Yes| J[Release per rollout plan]
    I -->|No| K[Block / resolve risk]
~~~

Principles to remember:

1. **A Hibernate feature is more than entities and repositories.** It encompasses schema, transactions, security, query behavior, caching, and operations.
2. **Mappings must match migrations and the real database.** Annotations alone do not prove the production schema is right.
3. **Database constraints protect every writer.** Application validation gives friendly errors, but it does not replace `UNIQUE`/`FK`/`CHECK`/`NOT NULL` when invariants must be enforced in the DB.
4. **Transaction boundaries govern atomicity.** Clarify commit, rollback, propagation, and external side effects.
5. **Managed entities are dirty-checked; detached entities are not.** Always use the managed result after `merge`, and prefer load-then-update for commands.
6. **Fetch plans must follow use cases and cardinality.** Check N+1, row multiplication, pagination, and DTO projections.
7. **Tenant isolation must be verified on every read/write path.** An ID is not authorization; caches, jobs, and RLS need scope too.
8. **Concurrency requires matching constraints/versioning/locking/idempotency.** A single-threaded test never proves safety under race conditions.
9. **Caches and events carry their own consistency contracts.** Invalidation, outbox, and retries must be verified alongside transaction behavior.
10. **Test on the actual database when behavior depends on the vendor.** H2 does not validate PostgreSQL migrations, native SQL, locking, or query plans.
11. **Performance must be measured across layers.** Query count alone hides row volume, bytes transferred, DB time, hydration, pool waits, and concurrency effects.
12. **Migrations need upgrade and recovery plans.** Legacy schemas, legacy data, rolling deployments, and rollback paths are all part of a release.
13. **Observability must exist before traffic scales.** Logs, metrics, traces, alerts, and runbooks make issues detectable and actionable.
14. **PASS requires evidence, N/A requires justification, and BLOCKED requires an owner.** The checklist is an auditable release decision tool.

Hibernate data access is ready for production when the team understands every layer the data traverses, knows where invariants are enforced, and holds concrete evidence for the key risks. Apply the checklist according to change scope, tie each item to a specific test, migration, or metric, and record remaining risks before enabling traffic. Doing so keeps releases predictable, observable, and recoverable whenever production behavior diverges from expectations.
