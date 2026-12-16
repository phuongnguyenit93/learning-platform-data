# Verifying Dependencies and Auxiliary Services Are Ready

An application can start up successfully and still not be ready for testing. The main API may return HTTP 200 while the database is not yet accepting connections, the queue is inactive, the identity service is not issuing tokens, or file storage cannot write data. Starting tests in that state often triggers cascading errors and leads teams to mistake environment incidents for product defects.

Verifying dependencies and auxiliary services is an intentional check to prove that the components needed by the test scope are operating at the required level. This work includes listing dependencies, defining readiness conditions, checking connectivity and contracts, verifying data and access permissions, observing request-handling capability, and saving evidence to decide whether to start or pause a test cycle.

In the test operations module, dependency verification results form part of the readiness gate. They help ensure that the environment, data, and configuration are ready before execution, while providing information to classify failures, investigate flaky tests, and maintain reproducible CI/CD pipelines.

## 1. What Is a Dependency in a Test Environment?

A dependency is any component that the application or test scenario must interact with to complete a behavior. A dependency may reside inside the same system, be deployed separately, be provided by the platform, or belong to an external vendor.

Common categories include:

| Category | Examples | What to Verify |
|---|---|---|
| Data storage | PostgreSQL, MySQL, MongoDB | Connectivity, authentication, schema, migrations, read/write permissions, and baseline data |
| Caching | Redis, Memcached | Connectivity, authentication, namespace, TTL, and read/write capability |
| Messaging and background processing | Kafka, RabbitMQ, SQS, workers | Broker, topics/queues, publish/consume permissions, consumers, and message processing |
| Identity and access | OAuth/OIDC provider, LDAP, identity service | Token issuance capability, discovery/JWKS, clients, roles, and token lifetime |
| Internal services | Pricing, inventory, notification, search | Endpoints, API contracts, versions, status, and dependent data |
| External services | Payment gateway, SMS, email, maps | Sandbox or mock, credentials, quotas, callbacks, and environment limits |
| File storage | S3-compatible object storage, file server | Buckets/containers, permissions, capacity, upload/download operations, and cleanup |
| Infrastructure platform | DNS, ingress, service discovery, secrets manager | Name resolution, routing, TLS, configuration and secret distribution |
| Observability | Logging, metrics, tracing | Ability to send and query logs, metrics, and traces to investigate results |

Not every component on this list needs to be checked for every run. Scope must be based on business flows, the test suite, and the actual environment. For example, a pricing API test cycle may need the database, pricing service, and cache, but not an email provider. If the team is testing account registration, the identity provider and email service may become critical dependencies.

### 1.1. Distinguishing Required vs. Optional Dependencies

Classify each dependency by its role relative to the test scope:

- **Required:** without this component, the behavior under test cannot complete or results are meaningless. Example: the database required to save orders.
- **Conditional:** needed only when running a specific test group or enabling a specific feature. Example: object storage is needed only for document upload tests.
- **Optional:** may be absent while the main flow still functions by design. Example: an email service can be replaced by a stub when testing only order calculation.
- **Substituted:** a real dependency is replaced by a controlled mock, stub, fake, or simulator. The substitution must be documented in the scope so readers know what the test actually verified.

This classification helps determine how strict the readiness gate should be. Do not block the entire test suite just because an optional service is down. Conversely, do not ignore a required dependency and keep running tests that depend on it.

## 2. Mapping Dependencies and Dependency Flows

Before checking status, you need to know which component calls which and which tests use them. A flat list of service names is rarely enough because a dependency may only be invoked in one business branch or background job.

### 2.1. Gathering Information Sources

You can build a dependency map from:

- Architecture diagrams, deployment docs, and environment configurations.
- Service manifests, deployment manifests, Helm values, or container configs.
- API clients, connection strings, queue/topic names, and feature flags in application config.
- Logs, distributed traces, and service maps of the integration environment.
- Test cases, fixtures, setup hooks, and pipeline jobs.
- Discussions with service owners when documentation does not reflect current state.

Do not place secret values such as passwords, tokens, or private keys in the map. Record only secret reference names, the secret management system, and configuration versions if traceability is needed.

### 2.2. Describing Dependencies by Business Flow

For each test flow, record the caller, callee, protocol, required conditions, and observation method. For example, an order creation flow might look like this:

```mermaid
flowchart TD
    T[Test runner] --> A[Order API]
    A --> I[Identity provider]
    A --> D[(Order database)]
    A --> P[Pricing service]
    A --> C[(Cache)]
    A --> Q[Message broker]
    Q --> W[Order worker]
    W --> S[(Object storage)]
    W --> N[Notification service]
```

This diagram shows that a synchronous order-creation test may depend on identity, pricing, database, and cache. If the test verifies event emission after order creation, the broker and worker also become part of the path to verify. If the test only checks the API response before worker processing, verifying that the broker received the message may suffice without waiting for the entire notification job to finish.

For each dependency, record the following fields:

| Field | Meaning |
|---|---|
| Name and owner | Logical service name, responsible team |
| Role | Which business step or test group the dependency serves |
| Requirement level | Required, conditional, optional, or substituted |
| Version identifier | Build, image tag, API version, or configuration in use |
| Connection point | DNS name, endpoint, port, topic, queue, bucket, or database name; no secrets |
| Protocol and security | HTTP/gRPC, TLS, authentication mechanism, and client identity |
| Readiness conditions | Checks proving the component is ready |
| Initial data | Required schema, seeds, topics, buckets, or fixtures |
| Observation method | Health endpoint, logs, metrics, traces, or check commands |
| Substitution method | Mock/stub/simulator if allowed and limitations of the substitution |

### 2.3. Identifying Dependency Chains and Bottlenecks

Dependencies are often transitive. For example, Order API calls Pricing service, and Pricing service needs its own database and cache. Checking only Pricing service's endpoint may be insufficient if that endpoint merely confirms the process is running.

For each critical path, identify:

1. The entry component called directly by the test runner.
2. Synchronous dependencies that must respond before the API completes.
3. Asynchronous dependencies that receive messages or events after the response.
4. Foundational components such as DNS, secrets, TLS certificates, and network policies supporting connectivity.
5. Observability components needed to prove results.

Prioritize checking points where one failure can affect multiple test groups. A broker shared across multiple services, for instance, can be a broader bottleneck than a simulator serving a single test case.

## 3. Understanding Health and Readiness States Properly

Health endpoints often carry different meanings. Using the wrong type of check can cause a pipeline to start too early or cause a platform to keep restarting a service that could still recover.

| Check Type | Question | How to Use |
|---|---|---|
| Startup | Has the application finished initial startup? | Prevent evaluating liveness/readiness too early while initializing |
| Liveness | Is the process alive and able to continue running? | Detect hung processes or unrecoverable internal states |
| Readiness | Can the component accept and process required requests right now? | Decide whether to route traffic to the component or start dependent tests |
| Dependency probe | Does a specific dependency meet the conditions tests need? | Verify connectivity, permissions, contracts, and actual operational capability |

Liveness is not the same as readiness. A process can be alive while its database connection is down. If a liveness probe checks every external dependency and fails whenever one downstream service slows down briefly, the platform may keep restarting the application, worsening the outage. Liveness should focus on process viability; readiness reflects the ability to accept work under current conditions.

Similarly, a `/health` endpoint returning 200 does not guarantee that every required dependency is healthy. You need to know what that endpoint checks—whether it actually exercises dependencies or just returns a static status. Read the health check contract and add appropriate checks in the test harness or readiness job when necessary.

### 3.1. Avoiding Checks That Are Too Shallow or Too Deep

A probe that is too shallow may only confirm a TCP port is open while authentication or access permissions remain broken. A probe that is too deep may write real data, consume quotas, send emails, or trigger unintended side effects.

Choose checks according to the required depth:

- **Network/connectivity:** DNS resolves properly, port is reachable, TLS handshake is valid.
- **Authentication:** credentials are accepted and tokens are valid.
- **Authorization:** the test identity has the exact permissions needed on the specific resource.
- **Protocol/contract:** endpoint, API version, request/response schemas, and status codes match.
- **Operation:** representative action such as reading a test record, publishing to a test queue, or writing/deleting an object in a dedicated namespace.
- **Business readiness:** business conditions needed for the test are met, such as a product having inventory or an account being in a transactable state.

Not every dependency needs checking up to the business operation level. A test write should be used only when data can be isolated and cleaned up safely. Otherwise, verify permissions via a read operation or a bounded configuration check.

## 4. Verifying Each Dependency Category

### 4.1. Databases

A database is considered ready for a test group when the application can connect using the right identity, access the right database/schema, use the right structural version, and perform the operations the test requires.

Points to check:

- Hostname, port, database name, and TLS configuration match the environment.
- DNS and network routes from the test runner to the database work.
- Credentials are valid; role has the minimum required permissions.
- Migrations are complete and schema version matches the application build.
- Connection pool still has capacity to allocate connections; connection limit is not exceeded.
- Seed data, fixtures, and initial state are ready.
- Leftover transactions, locks, or residual data from previous runs do not skew results.

A `SELECT 1` query proves only connectivity and basic query execution. It does not prove the application has write permissions on required tables, that migrations are correct, or that business data is seeded. For tests needing writes, verify permissions and operations within a dedicated schema or namespace. Do not run destructive commands to test permissions.

### 4.2. Caches

For caches, check connectivity, authentication, namespace, and required operations. If tests depend on cache hits, populate the cache reproducibly. If tests verify cache misses or invalidation, cache state must be reset in a controlled manner.

Record TTL, eviction policy, and how test keys are deleted. Avoid sharing keys across parallel workers or flushing the entire cache of a shared environment. A successful ping proves only that the cache server responds; it does not prove the application points to the right database index, namespace, or serialization configuration.

### 4.3. Message Brokers and Workers

For brokers, verify:

- Broker endpoint and cluster point to the right environment.
- Topics, queues, exchanges, or subscriptions exist as configured.
- Clients have permissions to publish, consume, and access the right resources.
- Consumers/workers are registered or capable of receiving messages.
- Retention, dead-letter queues, retry policies, and consumer groups suit the test.
- Messages can be correlated with a Run ID or correlation ID.

A broker answering a health check does not prove consumers are active. If tests require asynchronous processing, verify the full path from publish to consumer using a test message with a unique ID, or use an appropriate offset/queue inspection mechanism. Test messages must be tagged and cleaned up so they are not processed as real business traffic.

For event-driven systems, define completion criteria. An API may return success after enqueueing while the worker processes only later. Tests should wait on an observable condition such as event status or business outcome with a clear timeout; avoid fixed sleeps assuming the task has finished.

### 4.4. Identity Services and Internal Services

For the identity provider, check the discovery endpoint, token issuance for the test client, audience/issuer, token lifetime, roles, and scopes. A token can be issued successfully yet still be rejected by the API if audience, issuer, or permissions do not match. Never store raw tokens in logs or artifacts.

For internal services, verify endpoints, contract versions, schemas, and critical response codes. Check version compatibility between client and server. If a service uses a circuit breaker, determine its initial state and how to reset it between runs so an open circuit from a prior run does not fail new tests.

A simple status endpoint can confirm a service has started. For integration tests, include at least one lightweight call through the exact API the application will use, with the corresponding identity and configuration.

### 4.5. External Services and Simulators

When testing integrations with external providers, prefer a project-controlled sandbox or simulator. Verify sandbox endpoints, credentials, quotas, rate limits, callback URLs, and test-data rules. Never allow automated tests to call production environments or create transactions with real-world consequences.

If using mocks or stubs, explicitly document the simulated behaviors: success response, rejection, timeout, network error, slow response, or async callback. Mocks prove only how the application handles simulated responses; they do not prove the real integration with the vendor works. Contract or sandbox checks must be scheduled separately according to scope.

### 4.6. Object Storage and File Services

Check the bucket/container, region or endpoint, upload/download/delete permissions, encryption, and size limits. If tests only need to read sample files, verify that the files and metadata already exist. If tests upload files, use object names namespaced by Run ID to avoid overwriting other teams' data.

After read/write checks, clean up the created objects. Do not delete shared buckets or directories. If the system uses pre-signed URLs, verify expiration lifetimes and access permissions under the exact test identity.

### 4.7. DNS, Network, TLS, and Secrets

These foundational dependencies are frequently overlooked because they do not appear as services in business diagrams.

- DNS must resolve hostnames properly inside the runner's namespace and inside application containers/pods.
- Network policies, firewalls, routes, and proxies must allow the required traffic flows.
- TLS certificates must be unexpired, match the hostname, and have a valid trust chain.
- The secrets manager must supply the right secret version to the workload; secret read permissions must be properly scoped.
- System clocks must be sufficiently synchronized if tests depend on token expiry, signatures, timestamps, or time windows.

Do not work around TLS errors by broadly disabling certificate verification. Verify the CA, hostname, certificate chain, and trust store configuration in the test environment.

## 5. Designing Repeatable Readiness Checks

A good readiness check needs deterministic inputs, clear outcomes, bounded wait times, and the ability to store evidence. It must be repeatable without leaving junk data or altering shared state unexpectedly.

### 5.1. Building a Check Matrix

The matrix below is a template to adapt to actual dependencies:

| Dependency | Basic Check | Scoped Check | Evidence |
|---|---|---|---|
| Database | DNS, port, TLS, login | Schema version, read/write permissions, fixtures | Sanitized query result, migration version, connection log |
| Cache | Connectivity and auth | Namespace, set/get/delete test key | Operation result and test key |
| Broker | Cluster and access permissions | Publish/consume test message | Message ID, correlation ID, consumer state |
| Identity | Discovery and token endpoint | Token with matching audience/scope | Sanitized issuer, audience, and verification result; no raw token stored |
| Internal API | Endpoint and version | Lightweight request via needed contract | HTTP/gRPC status, trace ID, sanitized response |
| External sandbox | Endpoint and credentials | Simulated transaction or test callback | Sandbox transaction ID and status |
| Object storage | Bucket and access permissions | Upload/read/delete in dedicated namespace | Object key, checksum, cleanup result |
| Observability | Collector and dashboard reachable | Logs/metrics/traces of test request appear | Correlation ID and query link |

### 5.2. Using Controlled Timeouts and Retries

Dependencies may need time to start up, load schemas, or register consumers. Readiness checks should poll at reasonable intervals until passing or hitting an overall deadline. Timeouts must reflect dependency characteristics and pipeline limits.

Execution principles:

- Set an overall deadline per dependency and for the entire readiness gate.
- Use increasing intervals or bounded backoff when checking a starting service.
- Retry only likely transient errors, such as connection refused during startup.
- Do not repeatedly retry configuration errors, invalid credentials, wrong schemas, or missing permissions; these should fail fast.
- Cap the retry count and log attempt count, response time, and failure reason.
- Do not let retries exceed committed pipeline durations.

For example, a database not opening its port during the first few seconds may be normal startup behavior. Persistent authentication failures, however, usually indicate misconfiguration; waiting longer will not fix them. Classifying errors saves time and makes reports more accurate.

### 5.3. Ensuring Checks Cause No Side Effects

Probes must be idempotent or have a cleanup mechanism. If data must be written, use records with unique identifiers, rollbackable transactions, or a dedicated namespace. For message brokers, use test topics/queues or tagged test messages. For object storage, use a Run ID prefix.

Before adding a probe to a pipeline, answer these questions:

1. What data does the probe create or modify?
2. Who can see that data?
3. What is the cleanup method, and is it safe if the probe is interrupted mid-run?
4. Does the probe affect quotas, rate limits, or costs?
5. Can it run in parallel across multiple workers without conflict?

If cleanup cannot be guaranteed, consider a safe read operation, a simulator, or a dedicated namespace with an auto-expiration policy.

## 6. Readiness Execution Procedure Before a Test Cycle

The work can be organized into the following steps:

### Step 1: Lock Scope and Build

Identify the build, commit, environment, test groups, and business flows to run. Lock the dependency list per test group. If the build or configuration changes after verification, re-evaluate dependencies that could be affected.

### Step 2: Check Foundational Configuration and Connectivity

Cross-check endpoints, DNS, ports, TLS, proxies, secret references, feature flags, and configuration versions. Run checks from the exact place where tests will execute or from a workload sharing the same network context. Checking from a personal laptop is not enough to prove a CI runner can connect.

### Step 3: Check Each Required Dependency

Run probes per the matrix. Verify state, permissions, contracts, and minimum operations needed for the scope. Explicitly record which dependencies passed, failed, were substituted, or do not apply.

### Step 4: Verify Data and Background Jobs

Verify migrations, seed data, fixtures, topics/queues, consumers, buckets, and accounts. If tests rely on asynchronous processing, confirm consumers are ready and completion state is observable.

### Step 5: Run a Lightweight End-to-End Path Check

Run a narrowly scoped smoke check via an API or representative flow. Use synthetic data and do not create real transactions. The goal is to confirm that dependencies work together along the path tests are about to use.

### Step 6: Record Results and Decision

Aggregate results into `READY`, `READY WITH RISK`, or `BLOCKED`. Record build, environment, timestamp, dependency list, errors, evidence, and risk approver. Launch dependent test groups only when mandatory conditions are met.

### Step 7: Monitor Throughout Execution

Readiness is not a guarantee that dependencies will remain stable forever. Monitor logs, metrics, traces, queue depth, connection pools, error rates, and latency during execution. If a dependency degrades, identify the time window and affected test groups; pause or mark blocked when results are no longer trustworthy.

## 7. READY, READY WITH RISK, and BLOCKED Decisions

Status definitions must stay consistent across operational docs and pipelines:

| Status | Condition | Action |
|---|---|---|
| `READY` | All required dependencies for the scope passed; config and data match | Allow corresponding test groups to start |
| `READY WITH RISK` | Known discrepancies assessed as non-impacting to scope, or approved workaround in place | Document risk, approver, restricted tests, and stop conditions |
| `BLOCKED` | A required dependency is unready, misconfigured, or required evidence cannot be collected | Do not start affected test groups; raise blocker and resolve first |
| `NOT APPLICABLE` | Dependency is out of scope or substituted as planned | Record reason and substitution to avoid assuming real verification occurred |

Use `READY WITH RISK` cautiously. For example, an unavailable notification provider may not impact pricing tests if they bypass notifications and use a stub by design. However, if the objective is to verify order confirmation emails, that exact same condition must be treated as `BLOCKED`.

When a dependency is `BLOCKED`, determine the blast radius. It is not always necessary to halt the entire test cycle if independent test groups can still run safely. Suites can be split by dependency with blocked portions clearly noted. Grouping rules should be pre-defined or approved by the lead, avoiding ad-hoc test skipping after seeing errors.

## 8. Analyzing Dependency Incidents and Avoiding Misclassification

When tests fail, correlate the failure timestamp with dependency status. Distinguish product bugs, infrastructure errors, configuration errors, data errors, and test errors. An API timeout could stem from a slow service, an exhausted DB connection pool, DNS failure, broker congestion, or an overly short timeout in the test harness.

### 8.1. Symptoms and Investigation Directions

| Symptom | Possible Cause | Evidence to Inspect |
|---|---|---|
| Connection refused | Service not started, wrong port, or no listener | Service status, port, deployment events, startup logs |
| DNS resolution failed | Wrong hostname, DNS record, or namespace | DNS lookup from runner/pod, service discovery config |
| TLS handshake failed | Expired certificate, hostname mismatch, or missing CA | Certificate chain, SANs, trust store, and system clock |
| Authentication failed | Wrong/expired secret, wrong client or credentials | Secret version/reference, sanitized auth logs, client config |
| Permission denied | Insufficient role, scope, or policy | IAM policies, database grants, topic/bucket permissions |
| HTTP 5xx or gRPC unavailable | Dependency error, overload, or internal error | Service logs, traces, error rates, resource metrics |
| Abnormal latency/timeout spike | Queue backlog, locks, pool exhaustion, or dependency latency | Queue depth, DB locks, pool metrics, trace spans |
| Inconsistent data | Missing seed, wrong migration, lagging consumer, or stale cache | Schema version, fixtures, event status, cache keys and timestamps |
| Intermittent pass/fail | Startup race, fluctuating load, tests sharing state | Attempt history, readiness timestamps, concurrency, and correlation IDs |

### 8.2. Preserving Evidence and Isolating Scope

When a dependency is found unready:

1. Preserve the Run ID, build, environment, and occurrence timestamp.
2. Record the involved dependency, failed probe, and original sanitized error message.
3. Collect logs, metrics, traces, deployment events, and queue/database status from the same time window.
4. Identify tests calling that dependency directly or indirectly.
5. Check whether any configuration, secrets, deployments, or data changed near the failure time.
6. After recovery, re-run readiness before resuming affected tests.

Do not erase failure history after a retry succeeds. The first outcome may reflect a startup issue or genuine instability. Record both the initial run and the post-recovery run so readers can distinguish the two states.

### 8.3. When to Open a Defect?

Open a product defect when evidence shows that application behavior or dependency integration violates requirements under valid environment conditions. If the fault lies with the environment, create an incident or operational ticket per team process. If the fault is in test setup, fix the fixture or readiness check. Cases where root cause is undetermined should be marked `inconclusive` or `investigation pending`, with evidence and an owner.

For example: a database unreachable because an environment secret expired is a configuration/operational incident. If the secret is valid, permissions are right, and the database is ready, yet the application constructs a malformed connection string due to a bug, that may be a product defect. Classification must rest on verifiable facts.

## 9. Mocks, Stubs, Fakes, and Real Services

Not every test needs to connect to real dependencies. The right choice depends on the test objective and the type of evidence required.

| Approach | Characteristics | Suitable When | Limitations |
|---|---|---|---|
| Mock | Simulates calls and responses; typically verifies interactions | Unit tests, verifying the app calls collaborators properly | Does not prove the real protocol or service works |
| Stub | Returns pre-defined responses for calls | Testing success/error/timeout handling branches | Responses may not fully mirror real behavior |
| Fake | Lightweight working substitute implementation | Fast integration testing, in-test storage or lightweight queues | May differ in semantics, concurrency, and performance |
| Simulator/emulator | Simulates a protocol or service with rich behaviors | Controlled integration, fault injection, and callbacks | Requires managing compatibility with real service versions |
| Real dependency in test environment | Connects to an actually deployed service | Contract, integration, end-to-end, and real readiness | Resource-heavy; sensitive to shared data and state |

A common strategy is multi-layer testing: unit tests use mocks/stubs to exercise code branches; integration tests use real databases or brokers in isolated environments; contract tests verify API agreements; end-to-end tests run against a representative dependency set. Results across these layers complement each other.

If a real dependency is replaced by a simulator in CI to speed up runs, the report must explicitly state so. Do not call results real-integration verification when tests have not traversed the actual system or corresponding sandbox.

## 10. Automating Dependency Checks in CI/CD

Readiness checks should be integrated into the pipeline at the right stage of the deployment lifecycle. A pipeline might follow these steps:

```mermaid
flowchart TD
    A[Deploy test environment] --> B[Wait for startup]
    B --> C[Check network, DNS and TLS]
    C --> D[Probe required dependencies]
    D --> E[Verify config, permissions and test data]
    E --> F[Run focused smoke check]
    F --> G{Readiness result}
    G -->|READY| H[Run dependent test suites]
    G -->|READY WITH RISK| I[Run approved scope and record risk]
    G -->|BLOCKED| J[Stop affected suites and report blocker]
    H --> K[Collect evidence and summarize]
    I --> K
    J --> K
```

### 10.1. Organizing Probes into Clear Jobs

Each job should have stable inputs and outputs. For example:

- `environment-info`: records build, deployment, non-sensitive config, and runner ID.
- `network-check`: checks DNS, routes, and TLS from the exact execution context.
- `dependency-probe`: runs probes for database, broker, cache, identity, and related services.
- `test-data-check`: verifies schema, fixtures, permissions, and data namespace.
- `smoke-check`: runs a few representative flows with controlled side effects.
- `readiness-report`: aggregates status and decisions for each test suite.

Do not lump every error into a single “environment not ready” message. Reports must identify the dependency, probe step, wait duration, attempt count, and final cause so operators can take action.

### 10.2. Mapping Dependencies to Test Suites

When test suites carry dependency metadata, the pipeline can block only the test groups actually affected. For example:

| Test Suite | Required Dependencies | Substituted or Optional Dependencies |
|---|---|---|
| Unit pricing | No external services needed; uses fixtures | Mock inventory client |
| Order API integration | Database, pricing API, cache | Notification stub |
| Event processing | Broker, worker, database | Notification simulator |
| File upload | Object storage, identity | Malware scan stub if scope excludes scanning |
| Email notification | Notification service or sandbox provider, broker | None if goal is testing real sending in sandbox |

This metadata avoids waiting on unrelated dependencies and clarifies actual coverage. When a substituted dependency changes, the pipeline still needs to record the simulator's version and configuration.

### 10.3. Protecting Pipelines from Retries Masking Errors

Readiness jobs may retry during startup, but every attempt must be preserved. If only the final attempt is reported, the team will miss slow startups or flaky dependencies.

Principles to apply:

- Enforce deadlines for each job and for the whole pipeline.
- Classify transient vs. configuration errors to select appropriate retries.
- Do not retry infinitely or turn fail into pass without keeping history.
- Use concurrency limits to keep multiple pipelines from overloading shared dependencies simultaneously.
- Provision dedicated data and namespaces per pipeline/run.
- Publish readiness artifacts even when the job fails.
- Bind probe results to build, commit, environment ID, and test suite Run ID.

## 11. Practical Example: Verifying Dependencies for Order Creation

Suppose the team is testing the order creation API after a change to pricing logic. The test suite covers creating an order, checking inventory, writing the order to the database, and emitting an event for a worker to process. Notifications are replaced with a simulator because this cycle's goal is not testing real email delivery.

**Scope identification:** required dependencies are Order API, identity provider, order database, Pricing service, Inventory service, and broker. The worker must be ready for the event processing test group. The notification simulator is recorded as a substituted dependency.

**Foundational checks:** the runner resolves all service hostnames, TLS is valid, and secret references point to test environment credentials. No production endpoints exist in config. Build IDs of the API and services match the plan.

**Per-dependency checks:** identity issues tokens with the right audience and scopes; database connects, migrations are at the required version, and the role has rights on the test schema; Pricing and Inventory respond via the right APIs; the broker has the required topics and the client can publish; the worker has registered its consumer. Each probe saves timestamp, result, and correlation ID.

**Data checks:** fixtures contain valid customers, active products, and sufficient inventory. Data is namespaced by Run ID. Product cache is initialized per scenario, avoiding shared keys with other pipelines.

**Smoke check:** create a test order with synthetic data, confirm the API returns an order ID, the database holds the matching state, and the broker receives the event carrying the correlation ID. The worker processes the event and updates final status within the allowed time. Then clean up the test order or reset the namespace per process.

**Decision:** if all required dependencies pass, the run is marked `READY`. If the notification simulator is down while tests have excluded notifications from scope, the team can mark `NOT APPLICABLE` or `BLOCKED` specifically for the notification group; do not conclude that real email delivery was verified. If the broker is not accepting events, synchronous order-creation tests may still run if scope and owner approve, while event-processing tests must be `BLOCKED`.

**During execution:** if the API starts timing out and traces show wait time concentrated in the Inventory service, the team inspects Inventory metrics and logs, checking pools and error rates. Once the dependency recovers, the team re-runs readiness for the affected path and re-runs affected tests under a new Run ID/attempt. The initial failure remains preserved for traceability.

## 12. Readiness Report Template

The following structure can be used in tickets, run reports, or CI artifacts:

```text
READINESS REPORT
Run ID:
Build / Commit:
Environment ID:
Test suites in scope:
Checked at (timestamp and timezone):
Checked from (runner / namespace):

Dependency:
  Role and test suites:
  Required / Conditional / Optional / Substituted:
  Version or configuration reference:
  Probe performed:
  Attempts and total wait:
  Result: READY / BLOCKED / NOT APPLICABLE
  Evidence links or correlation IDs:
  Known limitation or risk:

Overall decision: READY / READY WITH RISK / BLOCKED
Accepted risk and approver:
Blocked test suites:
Follow-up owner and next action:
```

Do not put passwords, tokens, private keys, connection strings with credentials, or personal data into the report. When sharing logs, sanitize secrets and restrict artifact access per project policy.

## 13. Quick Checklist

### Before Running

- [ ] Build, commit, environment, and in-scope test suites identified.
- [ ] Direct and indirect dependencies listed per flow.
- [ ] Each dependency classified as required, conditional, optional, or substituted.
- [ ] DNS, network, TLS, and secret references verified from the exact test execution location.
- [ ] Required database, cache, broker, identity, APIs, and storage passed appropriate probes.
- [ ] Migrations, schemas, topics/queues, consumers, buckets, and fixtures ready.
- [ ] Read/write permissions and data namespaces fit the tests.
- [ ] Readiness checks have timeouts, bounded retries, and safe cleanup.
- [ ] Logs, metrics, traces, and artifacts can be collected for investigation.
- [ ] `READY`/`READY WITH RISK`/`BLOCKED` decision recorded with evidence and risk approver.

### During Execution

- [ ] Monitor health, latency, error rate, queue depth, and connection pools of critical dependencies.
- [ ] Each error has timestamp, Run ID, test ID, and correlation ID where possible.
- [ ] When a dependency degrades, identify affected test suites and mark appropriate statuses.
- [ ] Preserve attempt history and first-failure results when retrying.
- [ ] Prevent probes or tests from creating out-of-scope data, messages, or transactions.

### After Running

- [ ] Failing dependencies classified as product, infrastructure, configuration, data, or test setup.
- [ ] Readiness and incident evidence saved alongside build and environment ID.
- [ ] After recovery, readiness re-checked before resuming.
- [ ] Blocked tests or tests using substituted dependencies clearly noted in coverage reports.
- [ ] Temporary data, objects, messages, and namespaces cleaned up or have an auto-expiration policy.
- [ ] Action items created for slow, unstable, or poorly observable dependencies.

Good dependency verification produces a grounded conclusion on whether the environment can serve the target test group. When the dependency map is clear, probes reflect the actual operations needed, and results are tied to the build and evidence, the team can start testing at the right time, isolate failures faster, and keep CI/CD pipelines reliable across runs.
