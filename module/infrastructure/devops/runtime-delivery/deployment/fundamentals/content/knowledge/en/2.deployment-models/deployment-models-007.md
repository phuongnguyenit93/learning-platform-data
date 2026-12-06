# Dependency Relationships Between Applications, Data, and External Services

An application running in a production environment rarely operates in isolation. It needs properly structured stored data, internal services for authentication or business processing, and often connections to external providers such as payment gateways, email services, shipping systems, or identity platforms. These components form a dependency graph. A deployment succeeds only when those relationships are properly prepared and operated.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, understanding dependencies helps teams determine target environment prerequisites, choose deployment order, control data changes, orchestrate traffic, and verify post-release outcomes. A container starting successfully does not mean the entire application is ready: the database may lack the required schema, the authentication service may be unreachable, or the payment provider may be rejecting requests.

This lesson focuses on three common component groups:

- **Applications:** processes, services, and components executing business logic.
- **Data:** databases, object stores, caches, queues, and data structures that applications read or write.
- **External services:** systems outside the application's deployment boundary, often operated by other teams or external vendors.

These groups connect through interfaces, data contracts, networks, credentials, and availability requirements.

## 1. What Is a Dependency?

Component A depends on component B when A requires a capability, piece of data, or guarantee provided by B to complete a task. For example:

- The order service needs the order database to persist transaction state.
- The payment service needs the payment provider's API to initiate charges.
- The web application needs the identity service to authenticate users.
- A worker needs a queue to receive asynchronous jobs.
- The reporting service needs data synchronized from operational business systems.

Dependencies can be represented as a directed graph. An arrow from A to B means A calls, reads, writes, or requires a condition from B. This graph helps teams visualize a request's path and which components can disrupt it.

Simple example:

~~~mermaid
flowchart TD
    U["User"] --> W["Web application"]
    W --> O["Order service"]
    O --> D[("Order database")]
    O --> P["External payment gateway"]
    O --> I["Inventory service"]
    I --> S[("Inventory database")]
    O --> Q[["Event queue"]]
    Q --> N["Notification service"]
    N --> E["Email provider"]
~~~

The graph above illustrates several relationship types. The web application calls the order service on demand; the order service stores data, calls payments and inventory; after processing, it may emit an event for the notification service to send an email. If the email provider experiences an outage, notifications may be delayed without necessarily breaking order placement. If the order database is unreachable, order creation may fail completely.

Not all dependencies have equal criticality. A dependency may be:

- **Critical (required):** without it, a core business flow cannot complete.
- **Optional:** without it, secondary features are degraded, but the primary flow still operates.
- **Deferred:** work can be recorded first and processed later via a queue or synchronization mechanism.
- **Transitive:** the application depends on a service, which in turn depends on another component.

This classification is essential when defining readiness conditions and how the application reacts when a component fails.

## 2. Three Primary Dependency Groups

### 2.1. Dependencies Between Application Components

In multi-service architectures, an application often calls internal services via HTTP/gRPC or exchanges messages through a broker. Services may be deployed independently, yet still require agreement on interfaces and error handling.

For example, the order service may call the inventory service to reserve stock. If the call is synchronous, the latency and availability of the inventory service directly affect order processing time. If the request is sent via a queue, the two services can operate more independently for a time, but must handle delay, duplicate messages, and incomplete processing states.

When deploying a new service version, the team must know:

- Which services call it and which services it calls.
- Protocols, endpoints, network ports, and authentication mechanisms in use.
- API versions or message schemas mutually supported by both sides.
- Timeout limits, retry counts, and expected load levels.
- How to behave when a dependent service is slow, failing, or unreachable.

A service may start up before all other services are ready, provided it can wait, reconnect, or temporarily reject requests it cannot fulfill. However, before accepting business traffic, critical dependencies for that flow must meet required conditions.

### 2.2. Dependencies on Data

Data is part of the operational contract. An application does not merely need the database server running; it needs the database, schema, tables, indexes, access permissions, and reference data in the expected state.

Data dependencies typically include:

- **Relational databases:** schemas, tables, keys, constraints, indexes, and access accounts.
- **NoSQL databases:** collections, partition keys, indexes, and partitioning rules.
- **Object storage:** buckets/containers, prefixes, read/write permissions, and retention policies.
- **Caches:** connection endpoints, TTL policies, and cache-miss handling.
- **Queues or streams:** topics, queues, partitions, consumer groups, and publish/consume permissions.
- **Reference data:** catalogs, status codes, business configuration, or seed data.

An application may connect to the database yet fail if the schema has not been upgraded or the runtime account lacks permissions on a new table. Consequently, a TCP connectivity check or database ping verifies only a small slice of readiness.

Distinguish **data from schema**. Schema describes structure and storage rules; data is the actual content written under that structure. A schema change can impact running application versions, reports, background jobs, and other services sharing database access.

### 2.3. Dependencies on External Services

External services are systems whose full operational lifecycle is not directly controlled by the deployment team. Examples include:

- Payment gateways and banks.
- Identity providers or single sign-on (SSO) platforms.
- Email, SMS, or push notification providers.
- Shipping, mapping, pricing, or address verification APIs.
- Third-party storage, analytics, or fraud-detection services.

Teams need to manage:

- Environment-specific endpoints, such as sandbox versus production.
- API keys, client secrets, certificates, and credential rotation mechanisms.
- API versions, rate limits, usage quotas, and timeout policies.
- Compatibility terms, maintenance windows, and deprecation notices.
- How to distinguish network errors, authentication errors, rate-limit errors, or vendor business errors.

A vendor may alter policies or suffer an outage outside the team's deployment schedule. External services must therefore be treated as dependencies carrying distinct operational risk, even when application source code does not change.

## 3. Reading the Dependency Graph Before Deploying

A dependency graph is not merely an architectural diagram. It must answer practical questions: which component must exist first, which components can be updated independently, and which flows are affected if a node fails?

A useful analysis walks from a business flow down to required components:

1. Pick a critical operation, such as a user placing an order.
2. Trace synchronous calls and asynchronous messages for that operation.
3. Record data read or written at each step.
4. Identify external systems called and their access conditions.
5. Tag dependencies as critical, optional, or deferred.
6. Record the owner, endpoint, contract version, and health verification method for each dependency.

Example table for the order placement flow:

| Component | Relationship to Application | Criticality | Conditions to Verify |
|---|---|---|---|
| Order database | Persists orders and state | Critical | Schema, write permissions, connectivity, backups |
| Inventory service | Reserves or confirms stock | Critical for reservation flow | API compatibility, timeouts, service status |
| Payment gateway | Creates charge transactions | Critical for online checkout | Production endpoint, credentials, webhooks |
| Event queue | Records post-processing work | Deferrable depending on design | Topic, publish permissions, message persistence |
| Email service | Sends order confirmations | Optional or deferrable | Quota, credentials, retry mechanism |

Criticality must be defined according to real business rules. For instance, if the system allows placing orders and paying later, the payment gateway might not be a critical dependency at order creation time. If policy requires immediate payment capture, the payment gateway becomes critical for that flow.

### Cascading Impact

A shared dependency can impact multiple services. If multiple applications call a single identity service, an outage there can disrupt login across the entire platform. If multiple workers consume from a single broker, broker slowdowns can build up queues and delay job completion.

When assessing impact, consider:

- How many services and business flows depend on that component.
- Synchronicity: does failure immediately fail the current request?
- Buffering capability: can work be queued for later processing?
- Data scope: does failure affect one tenant, one region, or the entire system?
- Fallback availability: is there a secondary endpoint or manual procedure?

This allows teams to prioritize verifying high-blast-radius dependencies before opening production traffic.

## 4. Deployment Order and Readiness Conditions

Deployment order should be based on dependency relationships and cross-version compatibility. There is no single fixed sequence for every system, though workflows typically consider these groups of steps:

1. Provision foundational resources: networking, DNS, secret stores, access permissions, databases, brokers, and storage.
2. Prepare or upgrade schemas and reference data per compatibility plans.
3. Deploy foundational services that the application calls.
4. Deploy applications or workers that consume those services.
5. Run health checks, integration tests, and business-flow checks.
6. Shift traffic or enable features according to the release strategy.

If services are designed to tolerate temporarily unready dependencies, some steps can run in parallel. If a service requires a new schema before starting, schema changes must be prepared before the new version receives traffic.

### Startup, Readiness, and Health Checks

These three concepts must be distinguished:

- **Startup check:** confirms the process has finished initializing. Useful for slow-starting applications or ones loading initial data.
- **Liveness check:** confirms the process is alive and not stuck to the point of needing a restart.
- **Readiness check:** confirms the instance can receive business traffic right now.

Readiness can check critical prerequisites such as valid configuration, database connectivity, and ability to serve the core flow. However, if readiness depends on every optional service, an email outage could stop the entire application from receiving traffic even while order placement still works.

Each check should accurately reflect dependency criticality. Health checks should also avoid imposing heavy load or mutating data on every probe.

A deployment command reporting success only indicates that the deployment tool completed the steps it manages. Teams still must verify readiness, data access, and representative business operations.

## 5. Managing Compatibility During Data Changes

Schema changes are one of the largest sources of risk when multiple application versions run concurrently during a rollout. During a rolling deployment, old and new versions may access the same database simultaneously. If a new schema breaks assumptions of the old version, the rollout can fail even when the new version works in isolation.

A common approach is **expand-and-contract**:

### Phase 1: Expand

Add new structures in a way still compatible with the old version. For example, add a new nullable column or one with a default value. Do not drop or rename columns still used by the old version.

### Phase 2: Migrate

Deploy application code capable of reading/writing the new structure. If legacy data must be copied to the new column, run a batch or background job that can be monitored and safely resumed. Verify record counts, missing data, and consistency.

### Phase 3: Switch

Shift the application to rely on the new structure once data is ready. During transition, dual-read or dual-write may be needed, provided the authoritative source and conflict-resolution rules are controlled.

### Phase 4: Contract

Only after all old versions and legacy jobs stop using the old structure should you remove the old column or constraint. Contraction is typically performed in a separate release.

Example: version 1 uses the `full_name` column. Version 2 needs to split it into `first_name` and `last_name`.

- Add the two new columns while keeping `full_name`.
- Update the application to write the new fields while still reading old data.
- Backfill existing records and verify results.
- Deploy a version that depends solely on the two new columns.
- Only after confirming no version or job needs `full_name`, consider dropping the old column.

Not every migration can be undone with a simple rollback command. Deleting data, changing data types destructively, or writing data under new rules may be irreversible. Recovery plans must define stop conditions, backups, restore capability, and handling of data generated post-deployment.

## 6. Managing Contracts with External Services

Applications and external services communicate via a contract: endpoints, methods, request/response structures, error codes, authentication, limits, and business semantics. Contracts can change across API versions or vendor policies.

Before deploying, check:

- Is the API version used by the application still supported?
- Have required fields, data types, or validation rules changed?
- Does the provider enforce rate limits, payload size limits, or processing timeouts?
- Can webhooks be delivered repeatedly, late, or out of order?
- Are credentials bound to the right environment and still valid?
- Do TLS certificates, hostnames, and DNS validate from the target environment?

### Backward Compatibility and Version Transitions

Whenever possible, favor backward-compatible contract changes: add optional fields, preserve legacy behavior during transition, and remove old fields only after consumers migrate. If a provider releases a new API version, test against sandbox or staging environments and plan migration before the old version is retired.

Never test integrations by sending live transactions to production systems without controlled safeguards. For payment gateways, use sandboxes or vendor-supported test modes; if production verification is required, strictly bound impact and maintain a reconciliation process.

### Webhooks and Duplicate Message Handling

Webhooks are often retried when the receiver does not respond in time. Webhook endpoints must therefore verify signatures, validate sender origin, and handle events idempotently: receiving the same event multiple times must not create duplicate business transactions.

A common pattern is storing processed event IDs in a data store, checking that ID before applying changes, and returning an appropriate response. If business processing takes time, the endpoint can enqueue the event onto a durable queue and acknowledge the provider while a worker processes it asynchronously.

## 7. Designing Applications for Dependency Failures

Both external and internal services can become slow, lose connectivity, or return errors. A resilient application must contain cascading failures.

### Timeouts

Every network call needs an appropriate timeout. Never set excessively long timeouts that tie up workers or connections indefinitely. Timeouts should fit within the overall latency budget of the business flow, accounting for chained calls.

### Controlled Retries

Retries can overcome transient errors, but infinite or synchronized retries can overload an already struggling service. Cap retry attempts, use exponential backoff with jitter, and retry only recoverable errors. For operations like charging payments or creating orders, require an idempotency key or deduplication check before retrying.

### Circuit Breakers

A circuit breaker temporarily stops calling a dependency when error rates cross a threshold, giving the downstream system time to recover. After a cooldown period, it may test a limited number of requests before closing again. This avoids hammering an impaired service.

### Bulkheads

Bulkheads isolate resource pools per dependency group. If the email API slows down, the email worker pool must not exhaust workers or connections needed for order placement. Resource isolation prevents a failure in one branch from collapsing the entire application.

### Graceful Degradation

When an optional dependency fails, the application can degrade secondary functionality while continuing to serve the core flow. For example, orders are still created and confirmation events are queued; emails are sent once the provider recovers. This requires clear status communication and backlog monitoring.

Not every dependency can be bypassed. If inventory or payment cannot be confirmed per business rules, the application must not pretend the transaction succeeded. Fallback behavior must preserve business integrity.

## 8. Configuration, Secrets, and Cross-Environment Connectivity

The same artifact may be deployed across multiple environments, yet each environment has distinct endpoints, credentials, and access policies. Environment configuration must therefore be managed separately from the artifact.

A deployment configuration may reference:

- Hostnames and ports for databases, brokers, and internal services.
- Base URLs for external providers.
- Database, schema, queue, or bucket names.
- Timeouts, retries, connection pools, and rate limits.
- Secret names or paths in a secret store.

Secrets include passwords, API keys, private keys, tokens, and private certificates. They belong in a secret manager or equivalent protected store, granted with least privilege and a rotation workflow. Never place secrets in source code, images, logs, or public configuration files.

When promoting to production, verify the application uses production endpoints and credentials. Accidentally using sandbox credentials can invalidate real transactions; using production credentials in staging can cause unintended live side effects.

Network connectivity must also be verified from the actual runtime environment: does DNS resolve properly, do routes and firewalls allow connections, do TLS certificates validate, and do egress policies permit calling the provider? An endpoint reachable from a developer laptop does not prove it is reachable from a production cluster.

## 9. Organizing Deployments Around the Dependency Graph

A deployment workflow can translate a dependency graph into a checklist of preconditions and execution order.

Example for the order service:

| Order | Component / Task | Gate to Proceed |
|---|---|---|
| 1 | Provision network, DNS, and secrets | Domains resolve; permissions and credentials valid |
| 2 | Verify database and schema | Database reachable; compatible migrations applied |
| 3 | Verify broker and topics | Application can publish/consume under granted permissions |
| 4 | Deploy inventory and identity services | Readiness met; API contracts compatible |
| 5 | Deploy order service | Connectivity to critical dependencies healthy |
| 6 | Run integration checks | Order creation, stock reservation, and persistence succeed |
| 7 | Open traffic incrementally | Error metrics, latency, and backlog within thresholds |

In practice, steps without direct dependencies can run in parallel. For example, preparing secrets and creating topics can execute concurrently. However, do not deploy an application before verifying that critical services are compatible with that application version.

Pipelines should record artifact versions, applied configurations, executed migrations, health check outcomes, and traffic shift timestamps. During incidents, this evidence pinpoints which change introduced the failure.

## 10. Real-World Example: Deploying a Payment Service

Suppose an e-commerce platform deploys a new version of its payment service. This version requires:

- A payment database to store transactions.
- The order service to update order status.
- An external payment gateway to create charges.
- A broker to receive webhooks or emit events.
- A notification service to send confirmations.

Before deploying, the team verifies the database schema, runtime account permissions, internal API versions, and payment gateway credentials. They then deploy the new version to staging against the vendor's sandbox and test success, decline, timeout, duplicate webhook, and delayed webhook scenarios.

In production, the team rolls out a subset of new instances without immediately exposing the feature to all users. Readiness confirms instances can reach the database and critical dependencies. Post-deployment checks validate a controlled test transaction, state persistence, and webhook handling. Once metrics stabilize, the team gradually increases traffic.

If the payment gateway slows down, circuit breakers and timeouts prevent requests from exhausting resources indefinitely. If the notification service fails, events remain safely in the broker for later delivery. If the database stops responding, payment flow readiness reflects that state accurately, and the team halts the rollout before impact widens.

~~~mermaid
flowchart TD
    A["Prepare environment and secrets"] --> B["Verify database and migrations"]
    B --> C["Verify broker and internal services"]
    C --> D["Deploy new version"]
    D --> E{"Readiness passed?"}
    E -->|No| X["Halt rollout and investigate"]
    E -->|Yes| F["Integration tests with sandbox"]
    F --> G{"Business flow passed?"}
    G -->|No| X
    G -->|Yes| H["Open partial production traffic"]
    H --> I["Monitor errors, latency, and backlog"]
    I --> J{"Metrics stable?"}
    J -->|No| K["Reduce traffic or roll back version"]
    J -->|Yes| L["Expand release"]
~~~

This example demonstrates that deploying a payment service goes far beyond updating an image. Teams must verify data, internal APIs, external providers, access permissions, and failure-handling behavior together.

## 11. Monitoring the Health of the Entire Dependency Chain

After deployment, observe both the application and its dependencies. An application may report healthy status while most requests stall due to a database or external vendor.

Signals to monitor include:

- **Error rates:** connection errors, timeouts, HTTP status codes, query errors, and business errors.
- **Latency:** end-to-end processing time and time spent in each dependency call.
- **Load:** request rate, connection counts, CPU, memory, and connection pool utilization.
- **Queues:** backlog depth, age of the oldest message, publish/consume rates, and retry counts.
- **Data:** migration errors, unsynchronized record counts, data inconsistencies, and query durations.
- **Providers:** quotas, error rates, response times, and outage notices.

Logs should include correlation IDs or trace IDs to link calls across services. Distributed tracing pinpoints whether a request slowed down in the application, database, or external API. Never log tokens, passwords, or sensitive data; transaction identifiers should be scoped and protected appropriately.

Alerts should align with business impact. For example, a growing email backlog may warrant an alert without halting order placement. Conversely, rising order-write errors may require immediately stopping a rollout.

## 12. Pre- and Post-Deployment Checklists

Before deploying, teams can use the following questions to verify dependencies:

- Have all services, databases, brokers, storage, and external APIs used by the new version been listed?
- Have critical, optional, and deferrable dependencies been classified?
- Do endpoints, DNS, routes, firewalls, and TLS work from the target environment?
- Are credentials and secrets scoped to the right environment, valid, and following least privilege?
- Are schemas and data compatible with the currently running old version?
- Are APIs or message schemas compatible with consumers?
- Are timeouts, retries, circuit breakers, and resource limits configured?
- Is there a plan for sandbox tests, integration tests, and post-deploy business checks?
- Are rollout stop thresholds, traffic-reduction steps, and data recovery plans defined?

After deploying, verify:

- New instances pass readiness and receive traffic as planned.
- Critical queries and data operations succeed.
- Internal and external services return expected responses.
- Queues do not grow abnormally; webhooks are authenticated and handled idempotently.
- Error rates, latency, and business KPIs remain within thresholds.
- Configurations, artifact versions, and executed migrations are recorded for traceability.

## 13. Common Misconceptions

**"The application is running, so all dependencies are fine."** A process can be running while not ready to serve. Verify the dependencies actually required for business flows.

**"The database is reachable, so the application is compatible."** A successful connection does not verify schemas, permissions, constraints, or data state.

**"If an external service fails, the whole application must stop."** This depends on the service's business role. Optional dependencies can be isolated or handled asynchronously; critical dependencies require safe rejection behavior.

**"Rolling back the image restores the system to pre-deployment state."** Old images do not automatically undo written data, migrations, or executed transactions. Application recovery and data recovery are two plans that must be coordinated.

**"Deployment order is always database, then services, then application."** Order must follow the dependency graph and compatibility. Independent components can deploy in parallel; some components must maintain compatibility with both prior and subsequent versions during transition.

## 14. Connecting Dependencies to Deployment Decisions

Understanding relationships among applications, data, and external services turns architecture diagrams into concrete deployment decisions. The dependency graph reveals which components affect business flows; data and API contracts determine which versions can coexist; readiness and integration tests signal when traffic can be admitted; post-release observability tells whether to advance or halt a rollout.

The key is evaluating an application as a coordinated chain of capabilities. A reliable deployment requires the right artifact, the right configuration, compatible data, reachable dependencies, and sound failure-handling mechanisms. When one link changes, teams must understand the impact on the rest of the chain before expanding a release.

By doing so, teams can sequence deployments based on real dependencies, reduce schema or API breakage, contain impact when providers fail, and recover in a controlled manner when a component fails operational checks.
