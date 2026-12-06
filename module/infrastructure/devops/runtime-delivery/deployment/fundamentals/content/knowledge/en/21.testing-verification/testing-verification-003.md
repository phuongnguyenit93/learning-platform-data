# Integration Testing with Representative Data and Dependencies

An application can pass unit tests yet fail upon deployment because how components coordinate in a real environment differs from individual module assumptions. An API might connect to the wrong database, a worker might fail to parse messages emitted by a producer, a migration might be incompatible with existing data, or a dependent service might respond slower than the configured timeout. Integration testing catches these failures before they affect users.

A valuable integration test requires **representative data** and **representative dependencies**. Data should reflect the structure, distribution, states, and meaningful business edge cases. Dependencies should reflect the actual protocol, schema, failure behavior, and operational limits of the components the application communicates with. Spinning up an empty database or mocking every external API is usually insufficient to evaluate deployability.

## 1. What Do Integration Tests Verify?

Integration testing checks interactions between two or more components with clear boundaries. In a deployment context, it confirms the artifact and configuration can work with the services, data, and infrastructure the application needs.

Common objectives:

- The application initializes database connections and executes queries properly.
- Migrations work on schemas and data shaped close to the target environment.
- Producers emit messages matching the contract and consumers process them.
- APIs call dependencies with proper authentication, timeouts, retries, and error mapping.
- Caches, object storage, file systems, or search indexes behave compatibly.
- Services properly handle missing data, large records, legacy states, and edge cases.
- Business flows across multiple components produce consistent outcomes.
- The application reacts properly when dependencies are slow, failing, or temporarily unavailable.

Integration tests do not need to run the entire production stack. Scope should be sufficient to verify contracts and behavior across critical boundaries, reproducible, and runnable inside the pipeline.

## 2. Selecting Integration Boundaries to Test

Before writing tests, map out the components a service depends on and the data flows passing through them.

| Boundary | What to verify | Test examples |
|---|---|---|
| Application – database | Connections, schema, transactions, constraints, queries, and migrations | Create an order, roll back transaction on write failure |
| API – other service | Endpoints, authentication, request/response, timeouts, and error mapping | Call inventory service with success and error responses |
| Producer – broker – consumer | Message schema, ordering, retries, ACK/NACK, and idempotency | Emit `OrderCreated` and confirm worker updates status |
| Application – cache | Serialization, TTL, invalidation, and cache misses | Read data after updating the primary source |
| Application – object storage | Permissions, buckets/keys, metadata, upload/download, and retries | Upload a document and read back identical contents |
| Application – identity provider | Tokens, issuer, audience, expiry, and permissions | Request missing required scope is properly rejected |
| Application – platform | DNS, TLS, network policies, volumes, secrets, and resource limits | Start up in a namespace with production-like configuration |

Prioritize high-risk boundaries: persistent data, transactions, access control, asynchronous messaging, external dependencies, and changes introduced in the release. Do not pick tests solely by service count; a single dependency can be a critical failure point for the entire system.

## 3. What Is Representative Data?

Representative data does not have to be a literal copy of production data. It is a dataset exhibiting the characteristics that affect application behavior and performance.

A good dataset should reflect:

- **Structure:** table relationships, foreign keys, data types, nullability, indexes, and constraints.
- **Distribution:** status ratios, record sizes, link counts, and skew across data groups.
- **Lifecycle:** new, in-progress, completed, canceled, expired, or long-term archived data.
- **Boundaries:** null fields, long strings, large numbers, boundary datetimes, and min/max values.
- **History:** records created by older versions, migrated data, and formats still present in backlogs.
- **Consistency:** valid data, records with missing relations, and discrepancies that must be detected or handled.
- **Volume:** sufficient count to test queries, pagination, batches, and migration duration at expected scale.

A fixture containing only one customer, one order, and one status often misses bugs that surface with multiple relationships, duplicates, legacy records, or large datasets.

## 4. Creating Safe and Reproducible Test Data

Create data using version-controlled factories, fixtures, or scripts instead of relying on a manually edited shared database.

Design principles:

- Use stable IDs so tests can reference records accurately.
- Create data in dependency order, such as customer before order and then payment.
- Support repeated runs without creating unintended duplicate records.
- Give each test its own namespace, tenant, or execution ID when running in parallel.
- Allow cleaning up data without affecting other tests.
- Make factories explicit about required fields and defaults.
- Include both valid and invalid data to verify validation.
- Version fixtures so you know which dataset a test ran against.

For example, a minimal dataset for an ordering flow might include an active customer, a shipping address, an in-stock product, currency-specific pricing, a pending-payment order, and a completed order. Add out-of-stock products, locked customers, expired coupons, canceled orders, and retry requests to test business rules.

## 5. Using Production Data While Protecting Privacy

Production data is highly representative but may contain personal information, business secrets, or payment details. Do not copy it directly into test environments without proper basis and safeguards.

Common options:

- **Synthetic data:** generate fake data according to known schemas and statistical distributions.
- **Masked data:** replace or remove sensitive fields in a data copy.
- **Tokenized data:** replace identifying values with consistent tokens when relationships between records must be preserved.
- **Controlled subset:** extract a small subset filtered and transformed per data policy.
- **Production-like generated data:** generate data matching production distributions, cardinality, and states without using real records.

Masking must be checked to prevent re-identification. Changing names while leaving emails, phone numbers, addresses, or rare attribute combinations intact can still expose identities. Do not put sensitive data into logs, test reports, or CI artifacts. Test environments also need appropriate access controls, retention, and deletion procedures.

## 6. Testing Schemas and Migrations on Representative Data

Migrations can succeed on an empty database yet fail on real data: duplicate keys, null values, strings exceeding limits, violated constraints, or prolonged locks.

Migration testing should include:

1. Initialize the schema at the pre-migration version.
2. Load fixtures containing legacy data, boundary data, and realistic relationships.
3. Run the migration using the same tool and configuration intended for production.
4. Verify the post-migration schema, indexes, constraints, and defaults.
5. Reconcile record counts, relationships, aggregates, and business invariants.
6. Run the new code reading/writing on the upgraded schema.
7. If rollback is needed, verify the old version can still read data after the migration.
8. Measure duration, locks, and resource usage at representative volume.

For large migrations, check batch sizes, checkpoints, retries, and re-run safety. A migration that finishes quickly on a few hundred records can cause long locks or replication lag across tens of millions of records. Testing on a sufficiently large dataset surfaces risks before selecting a deployment window.

## 7. Representative Dependencies: Real, Containerized, or Mocked?

Not every dependency requires a production-like instance. Choose test implementations based on risk and required fidelity.

| Test approach | When appropriate | Limitations |
|---|---|---|
| Real dependency in test environment | Need to verify behavior of a vendor or shared service | Hard to control, potentially costly and unstable |
| Containerized dependency | Databases, brokers, caches, or services with official images and reproducible config | May differ from production topology, security, or performance |
| Testcontainers/ephemeral service | Need isolated environments created per test run | Requires managing startup time, images, and runner resources |
| Service virtualization/mock server | External dependencies hard to reach or need controlled fault simulation | Reflects only configured contract/behavior; does not prove the real system works |
| Contract test | Need to verify both sides adhere to schema and communication expectations | Does not replace critical end-to-end integration flow tests |

Multiple approaches can be combined. For instance, use a PostgreSQL container to test queries and migrations, mock the payment provider in fast tests, and run a small smoke test suite against an official sandbox to verify integration config.

## 8. Choosing the Right Dependency Versions and Configurations

Tests can yield false results if dependencies differ from production versions. Database versions, broker protocols, TLS modes, authentication mechanisms, or feature flags can alter behavior.

Explicitly record:

- Image digests or versions of test databases, brokers, caches, and services.
- Extensions, plugins, collations, timezones, and key configurations.
- Schema versions and migration levels.
- Authentication modes, TLS certificate chains, and test identity permissions.
- Timeouts, retries, connection pools, and request limits.
- Feature flags, API versions, and contract versions.
- Required network paths, DNS names, and policies.

Pin versions or digests for test dependencies to prevent a test from passing today and silently switching to a new image tomorrow. When production upgrades a dependency, update the test matrix to verify compatibility with the target version and any transitional versions.

## 9. Testing Database Integrations

Database tests should use the same engine and a version close to the target environment whenever SQL behavior matters. In-memory SQLite can help for simple tests, but it does not replace PostgreSQL, MySQL, or SQL Server if the application relies on transaction isolation, JSON operators, collations, sequences, locking, or dialect-specific SQL.

Critical scenarios:

- Open connections using credentials and TLS matching the target environment model.
- Run migrations from the current schema, not only from an empty database.
- Verify transaction commits/rollbacks and required isolation levels.
- Check unique constraints, foreign keys, check constraints, and defaults.
- Verify pagination, sorting, filtering, and query plans with sufficiently large data.
- Test concurrent updates, lock contention, and deadlock handling.
- Test pool exhaustion, timeouts, and reconnection after database restarts.
- Verify the application properly handles constraint violations and connection errors.

Do not use an admin database account if production grants only restricted schema/runtime privileges. Testing with realistic permissions catches migrations or applications relying on overly broad privileges.

## 10. Testing Message Broker Integrations

With Kafka, RabbitMQ, or other brokers, verify both contracts and asynchronous processing behavior. A producer sending successfully does not mean the consumer processed successfully.

Recommended scenarios:

- Messages matching the current schema and legacy messages still in the backlog.
- Optional fields, new enums, and invalid data.
- Consumer restarts while processing a message.
- ACK/NACK, retries, visibility timeouts, or redelivery.
- Duplicate messages and idempotency.
- Ordering within partitions/queues per required semantics.
- Dead-letter queues and replay capability.
- Broker unavailability, network partitions, and authentication failures.
- Growing consumer lag and recovery once the broker comes back online.

Tests should assert final state in durable storage rather than merely checking consumer logs for a “processed” line. If messages trigger side effects, use test data and idempotency keys to avoid real impacts or duplicate outcomes.

## 11. Testing APIs and External Dependencies

When a service calls another API, test request/response contracts, auth, timeouts, retries, and error mapping. A mock returning only HTTP 200 does not adequately reflect dependency behavior.

At minimum, cover:

- Success responses with full payloads and payloads with optional fields.
- Responses with missing fields, nulls, unknown enums, or old schema versions.
- HTTP 400/401/403/404/409/429/500/503 for meaningful scenarios.
- Timeouts, connection resets, TLS errors, and DNS failures.
- Rate limits including `Retry-After`.
- Expired tokens, wrong audiences, or missing scopes.
- Slow responses and large payloads.
- Retries not causing duplicate side effects.

For partner services, maintain a sandbox or contract tests updated per official documentation. If using a mock server, version response fixtures and validate periodically against the sandbox to keep mocks from drifting from the real contract.

## 12. Testing Caches, Object Storage, and Search Indexes

Storage dependencies have characteristics distinct from relational databases:

- **Cache:** verify hits/misses, TTLs, invalidation, old/new serialization, and behavior when the cache is unavailable.
- **Object storage:** verify upload/download, multipart, metadata, content types, access permissions, and retries after timeouts.
- **Search index:** verify mappings, analyzers, reindexing, alias switches, eventual consistency, and query results.
- **Shared file system:** verify permissions, mounts, atomic renames, locking, and behavior when nodes are replaced.

Tests should verify the application can recover when cache data is lost, object storage temporarily errors, or indexes have not yet updated. Do not assume every dependency shares database-like consistency. When a system is eventually consistent, tests should wait on conditions or poll with a deadline instead of using long fixed sleeps.

## 13. Testing Failures and Operational Conditions

An integration environment that only exercises happy paths misses failures that occur in production. Proactively place dependencies into controlled failure states.

Example fault scenarios:

- Database refuses connections briefly and then recovers.
- Broker is slow to accept messages or a consumer stops mid-processing.
- Partner API returns 429 or 503.
- DNS fails to resolve for a period.
- TLS certificate is wrong or expired.
- Cache times out or returns stale data.
- Storage returns an error after upload began but the response was lost.
- Connection pool exhausts or thread pool bottlenecks.
- Network latency, packet loss, or connection resets spike.

For each scenario, define the expected result: bounded retries, circuit breaker opens, requests fail cleanly, messages are requeued, readiness drops, or alerts fire. Do not inject faults into production without proper scope, limits, and control procedures.

## 14. Testing Concurrent Multi-Version Integration

During rolling deployments, old and new versions may read/write the database or publish/consume messages concurrently. Test suites should simulate combinations possible during the transition period.

Example matrix:

| Producer | Consumer | Scenarios to test |
|---|---|---|
| Old | Old | Pre-release baseline |
| New | Old | Does the old consumer understand new data? |
| Old | New | Can the new consumer read old backlog? |
| New | New | Is the target post-rollout flow correct? |

For databases, test the old version running on the expanded schema and the new version running against unbackfilled data. For caches, verify both versions can read each other's serialization. For events, verify the new consumer processes old messages and the old consumer safely handles new fields.

You do not need to run every combination if you can prove certain combinations can never coexist. However, that assumption must be enforced by rollout ordering and orchestration mechanisms, not wishful thinking.

## 15. Isolating Tests and Avoiding Data Contention

Integration tests often run in parallel to shorten pipelines. If multiple tests share databases, queues, or buckets, they can overwrite data, read each other's results, or delete resources by mistake.

Isolation techniques:

- Create a dedicated database/schema per execution or test suite.
- Use unique tenant IDs or namespaces for test data.
- Use separate queues/topics or distinct routing keys when message isolation is needed.
- Use bucket prefixes containing execution IDs with lifecycle cleanup.
- Avoid fixed resource names across parallel jobs.
- Clean up data by owner/execution ID rather than wiping the entire shared environment.
- Ensure timeouts and cleanup handlers run even if tests fail or runners cancel.

If a dependency does not support isolation, serialize tests by group or use dedicated environments. Never resolve contention by randomly disabling tests without identifying the root cause.

## 16. Organizing Tests in CI/CD

Not every integration test needs to run on every commit. Tier them by duration, cost, and risk.

| Stage | Test type | Objective |
|---|---|---|
| Pull request | Unit, contract, and a few fast integration tests | Catch bugs early with local/ephemeral dependencies |
| Build candidate | Integration tests with real containerized databases/brokers | Verify artifact with pinned dependency versions |
| Pre-release | Migration tests, compatibility matrices, selective fault scenarios | Validate risky changes before promotion |
| Staging | Smoke tests and business flows with production-like config | Verify wiring, identity, networking, and environment config |
| Post-deploy | Health, synthetic checks, and business verification | Confirm the running version serves properly |

Tests should run against the artifact closest to what will be deployed. If rebuilt after testing, re-link via digest and run mandatory gates on the new artifact.

## 17. Measuring Data and Dependency Representativeness

A test suite can be green while remaining unrepresentative. Periodically evaluate data and dependency coverage against criteria:

- Proportion of important business states covered by fixtures.
- Coverage of data types, nullability, sizes, and relationships.
- Record counts and distributions sufficient to test critical queries/batches.
- Whether test dependency versions match the production support matrix.
- Whether timeout, retry, auth, TLS, and network faults have been simulated.
- Whether old/new consumers and producers are tested per the compatibility matrix.
- Whether migrated data is represented.
- Whether less frequent paths such as batch, export, webhook, and reconciliation are tested.

Record `dataset_version`, `dependency_matrix_version`, and `test_suite_revision` in reports to trace the conditions behind results. When data or dependencies change, update the test suite rather than assuming old results stay representative.

## 18. Example: Integration Testing an Order Placement Flow

Suppose `orders-api` receives order creation requests, reads pricing from catalog, checks inventory, writes to PostgreSQL, and publishes `OrderCreated` to a broker. `order-worker` consumes the event and creates a fulfillment task.

An integration test suite might execute:

1. Start PostgreSQL and the broker at pinned versions.
2. Load fixtures for an active customer, in-stock product, VND pricing, and valid address.
3. Send an order creation request via the API with an appropriately scoped test identity.
4. Verify the order commits with the correct total and status.
5. Verify the event is emitted with the expected schema version and idempotency key.
6. Start the worker and confirm the event is processed exactly once from a business standpoint.
7. Simulate worker termination after writing results but before ACK; verify redelivery creates no duplicate effects.
8. Simulate catalog returning 503; verify the API performs bounded retries or returns an error per contract.
9. Run migrations over fixtures with legacy orders and verify the new API/worker can still read them.
10. Collect logs, traces, test reports, and database/queue states as evidence.

Additional fixtures should cover out-of-stock products, price changes, expired coupons, locked customers, duplicate idempotency keys, and malformed message schemas. Tests must inspect database and queue states, not just the API status code.

## 19. Verifying Results and Storing Evidence

An integration test is only trustworthy when its results are explainable and reproducible. Reports should include:

- Test suite/revision and test case IDs.
- Artifact digest or source revision tested.
- Dataset/fixture version and how data was generated.
- Dependency versions, image digests, and configurations.
- Environment, network mode, and identity used.
- Start/end timestamps, duration, and attempts.
- Pass/fail results, assertions, and observed errors.
- Relevant logs, traces, or reference reports.
- Migration version and cleanup status if tests mutated data.

Do not include passwords, tokens, or sensitive payloads in reports. When a test fails, preserve necessary evidence before cleanup while applying suitable retention and access controls. A passing test does not prove all production behaviors are sound; reports must clearly state the scope and limitations of the test suite.

## 20. Common Mistakes

- **Using only an empty database:** misses duplicates, nulls, legacy data, and violated constraints.
- **Mocking every dependency:** tests miss protocol, auth, schema, or real configuration errors.
- **Using a different database engine than production:** misses SQL, transaction, locking, and collation differences.
- **Testing only happy paths:** misses timeouts, retries, redeliveries, and dependency failures.
- **Using unprotected production data:** leaks personal info or business secrets.
- **Not pinning dependency versions:** test outcomes change when images or services auto-upgrade.
- **Running parallel tests on shared data:** causes flakiness and accidental cleanup collisions.
- **Checking only HTTP 200:** fails to verify database state, messages, and business outcomes.
- **Ignoring data created by old versions:** new releases can break on backlogs or historical records.
- **Failing to test migrations at representative scale:** underestimates production locks and duration.
- **Not recording dataset/dependency versions:** makes it hard to explain why previously passing tests fail now.
- **Marking pass after retry without keeping the first attempt:** hides dependency or test instability.

## 21. Pre-Deployment Integration Testing Checklist

**Data**

- [ ] Fixtures cover structure, states, relationships, boundary values, and historical data.
- [ ] Data volume is representative enough for critical queries, batches, and migrations.
- [ ] Sensitive data is synthesized, masked, or tokenized per policy.
- [ ] Datasets have versions, stable IDs, and safe cleanup mechanisms.
- [ ] Invalid data and concurrent update cases are tested.

**Dependencies**

- [ ] High-risk integration boundaries are identified.
- [ ] Test dependencies use production-like versions/configs and are pinned.
- [ ] Databases, brokers, caches, storage, and APIs have tests matching real contracts.
- [ ] Authentication, TLS, DNS, timeouts, and permissions are tested.
- [ ] Fault scenarios exist for timeouts, rate limits, unavailability, and retries.
- [ ] Compatibility tests exist for concurrent old/new versions.

**Pipeline and evidence**

- [ ] Tests run against the artifact digest to be promoted or have a clear link to that artifact.
- [ ] Tests are tiered across PR, candidate, pre-release, staging, and post-deploy.
- [ ] Parallel tests use isolated namespaces and cleanup.
- [ ] Reports store dataset/dependency versions, outcomes, and attempts.
- [ ] Secrets or sensitive data are not written to logs/reports.
- [ ] Test failures halt release gates per defined policy.

Integration testing is valuable when it reproduces conditions capable of altering deployment outcomes: historical data, accurate dependency versions, network and permission configs, legacy messages, representative load, and transient failures. Select critical boundaries, build reproducible safe fixtures, verify both success and failure paths, and store evidence linked to the artifact. That way, test results help the team evaluate how a release will behave against real data and dependencies.
