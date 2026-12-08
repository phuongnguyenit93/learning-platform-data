# Planning Test Data, Environments, and External Services

A test plan may have thorough test cases and still fail to execute if suitable data is missing, environments are unready, or external services are unreachable. Conversely, a test passing in an oversimplified environment can create false confidence if it fails to represent how the product behaves when integrated with real systems.

Planning test data, environments, and external services is deliberate preparation before running tests. The team identifies what data is needed, how to create or acquire it, which environment fits, how external dependencies are connected or simulated, who is accountable, and how to proceed when a condition is unready. The plan must be specific enough for others to prepare, run, repeat, and clean up tests safely.

## 1. Objectives of a Test Preparation Plan

A sound plan answers these questions:

- What data do tests need, in what states, and how can it be recreated?
- Where does the data originate, how is it classified, and who approves its use?
- Which environments are used for each test level, and are configurations representative?
- Which external services are mandatory dependencies, do they have sandboxes, or must they be simulated?
- How are endpoints, accounts, certificates, keys, and secrets provisioned, stored, and revoked?
- How are test runs isolated so they do not overwrite another team's data?
- Which timeouts, errors, rate limits, retries, or abnormal responses must be simulated?
- What are readiness criteria, fallback options, support contacts, and preparation deadlines?
- After testing, how are temporary data, accounts, resources, and configurations cleaned up?

The plan is not merely a list of URLs and accounts. It describes how components work together to create reliable, safe, and reproducible test conditions.

## 2. Start from Testing Objectives and Scope

Before requesting data or environments, read the objectives, scope, and risks of the test cycle. Every preparation requirement should serve a concrete testing question.

For example, in an ordering flow:

- Pricing tests need controllable products, prices, taxes, promotions, and carts.
- Payment tests need test accounts, sandbox payment methods, callbacks, and transaction states.
- Inventory tests need initial stock counts, reservations, releases, and concurrent updates.
- Retry tests need the ability to trigger timeouts, resend requests, and observe idempotency keys.
- Performance tests need sufficiently large datasets with distributions close to expected load.
- Authorization tests need accounts spanning multiple roles and separate tenants.

Avoid preparing huge datasets or complex environments before knowing what tests must prove. Over-preparation raises cost, data risk, and cleanup time.

### 2.1. Build a needs matrix

List test groups and their required conditions:

| Test group | Required data | Environment/dependencies | Evidence to observe |
| --- | --- | --- | --- |
| Unit/component | Small fixtures, boundary values, valid/invalid states | Local runner and dependencies | Logic outcomes, exceptions, and states |
| Integration | Related records, transactions, events, and reference data | Database, broker, cache, or containers | Persisted data, events, and consistency |
| API/contract | Valid payloads, malformed schemas, error codes, and test tokens | API test environment, provider/consumer contracts | Status, headers, body, and compatibility |
| System/E2E | Accounts, orders, and cross-flow states | Staging or integration environment | End business results and traces |
| Performance | Representative data, distributions, and large volume | Load environment with instrumentation | Latency, throughput, error rate, and resources |
| Resilience | Pre-failure states, in-flight transactions, and recovery data | Isolated environment supporting fault injection | Recoverability, data integrity, and recovery time |

The matrix spots missing data, missing dependencies, or poor observability early. It also helps pick suitable environments instead of defaulting everything to staging.

## 3. Designing the Test Data Plan

Data must be sufficient to trigger the behavior under test, controllable, and free of unnecessary risk. Start from requirements and oracles, then identify required records, fields, relationships, and states.

### 3.1. Classifying data by purpose

Typical data categories to prepare:

- **Valid baseline data (happy path):** valid records for successful flows.
- **Boundary data:** min/max values, length limits, boundary timestamps, zero or near-limit quantities.
- **Invalid data:** missing fields, wrong formats, out-of-range values, nonexistent references.
- **State data:** newly created, processing, completed, failed, canceled, expired, or needing reconciliation.
- **Relational data:** parent/child records, foreign keys, accounts, tenants, roles, and cross-references.
- **Concurrency data:** multiple requests updating one resource or using the same business key simultaneously.
- **Scale data:** volumes and distributions sufficient to measure queries, load, pagination, and batch processing.
- **Fault-recovery data:** in-flight transactions, duplicate events, late events, retries, and controlled inconsistent states.

Not every cycle needs all data types. Choose based on risks, objectives, and test cases.

### 3.2. Identifying data sources

Common sources:

| Source | Advantages | Risks/limitations | When suitable |
| --- | --- | --- | --- |
| Synthetic data | Controllable, safer, easy to recreate and model rare cases | May not reflect real distributions or correlations | Unit, integration, E2E, and many load tests |
| Handcrafted mock data | Easy to understand, fits small scenarios | Hard to maintain as schemas or rules change | Specific test cases, demos, and exploratory |
| Automated factories/fixtures | Code-driven, versionable | Can create order dependencies or unrealistic records | CI and repeatable tests |
| Processed snapshots | Retains partial structure and distribution | Requires re-identification, access, and lifecycle controls | Tests needing near-real data |
| Provider sandboxes | Tests supported protocols and integration behavior | May differ from production; data and scenarios limited | External contracts and integrations |
| Direct production data | High realism | Privacy, security, real side effects, and compliance risks | Only in exceptional cases with clear justification and approval |

Prefer synthetic or properly processed data. Never copy production data into test environments merely because it is the fastest way to get data.

### 3.3. Classification and minimization

Before creating or ingesting data, check:

- Does it contain personal, financial, authentication, health, or trade-secret information?
- How is the data classified under policy?
- Does the test purpose truly require every field?
- Can fake data, masking, tokenization, or pseudonymization be used?
- Who gets access, in which environment, and for how long?
- Could data be exported, attached to tickets, or written into logs?

Take only the fields and record counts needed. Pseudonymized data remains sensitive if a mapping table or linkage risk exists. Stripping names and emails does not automatically anonymize data.

### 3.4. Defining structure and relationships

For each dataset, document:

- Entities/tables and required fields.
- Primary keys, foreign keys, and uniqueness rules.
- Relationships across accounts, tenants, orders, payments, and transactions.
- Default values, nullability, and constraints.
- Initial states and valid state transitions.
- Dates, time zones, currencies, units, and precision.
- ID or business-key generation rules.

For example, a refund test needs a paid order, a valid payment record, a refundable balance, an unlocked status, and proper caller permissions. Creating an order record without a payment reference is insufficient to test refunds.

## 4. Creating Reproducible Datasets

Tests must run repeatedly with comparable results. Manually prepared one-off data easily mutates or gets polluted by other tests.

### 4.1. Using factories, fixtures, and seed scripts

- **Factory:** creates valid entities with defaults while allowing overrides for attributes under test.
- **Fixture:** describes a specific dataset for a test or test group.
- **Seed script:** loads initial data into an environment.
- **Migration/initializer:** sets up schemas and required configuration before seeding.

Illustrative pseudocode for creating an order:

```javascript
const customer = await createCustomer({
  tenantId: testRun.tenantId,
  status: "ACTIVE"
});

const order = await createOrder({
  customerId: customer.id,
  currency: "VND",
  status: "PENDING_PAYMENT",
  items: [
    { sku: "SKU-TEST-01", quantity: 2, unitPrice: 50000 }
  ]
});

const payment = await createPayment({
  orderId: order.id,
  amount: 100000,
  status: "SUCCEEDED"
});
```

This is an illustrative example; function names and data models must be replaced with your project's real factories. Data must be created inside an isolated test namespace without calling live payment systems.

### 4.2. Data must carry per-run identifiers

To prevent tests from overwriting one another, use a dedicated `testRunId` or namespace:

```text
RUN_ID: ci-58214
TENANT: test-tenant-ci-58214
CUSTOMER: customer-ci-58214-001
ORDER: order-ci-58214-001
IDEMPOTENCY_KEY: idem-ci-58214-order-001
```

Naming rules should ensure:

- No collisions across parallel jobs or workers.
- All data belonging to one run is traceable.
- No secrets or real personal data are embedded.
- Identifiers can be used to clean up after completion.

If using random IDs, save generated IDs to sanitized artifacts or logs for investigation. If using fixed IDs, guarantee runs are isolated and never execute concurrently in the same namespace.

### 4.3. Cleaning up data between runs

Common strategies:

- Create a fresh database/schema/container per test run.
- Reset fixtures to baseline state before each test.
- Use transactions and rollback for tests runnable inside one transaction.
- Delete records by `testRunId` after tests finish.
- Restore a known snapshot if the environment supports it.

Choose an approach suited to the test type. Transaction rollback does not work when tests verify commits, async events, or multiple independent connections. Resetting an entire database can disrupt other teams in shared environments.

### 4.4. Handling time and non-deterministic data

Tests become flaky if they rely on wall clocks, random numbers, or unguaranteed ordering.

- Use controllable clocks or pass explicit timestamps when testing time rules.
- Set time zones and locales explicitly.
- Avoid order-dependent assertions if the API does not guarantee ordering.
- Use fixed random seeds when reproducibility is needed; log seeds on failure.
- Never use fixed sleeps instead of waiting for conditions or states.
- Match precision and rounding to monetary/numeric data types.

For example, testing expired discount codes requires knowing the store's time zone, validity window, and whether end boundaries are inclusive. Relying on uncontrolled test-runner system time can yield different results depending on when tests run.

## 5. Managing State and Data Consistency

Many integration bugs appear only when data is in transitional or partially consistent states. The plan should specify initial state, action, and expected final state.

Example for orders:

| Initial state | Action | Expected state | Cases to check |
| --- | --- | --- | --- |
| DRAFT | Submit | PENDING_PAYMENT | Missing address or empty cart |
| PENDING_PAYMENT | Payment success | PAID/CONFIRMED per contract | Duplicate or late callbacks |
| PENDING_PAYMENT | Payment timeout | PAYMENT_PENDING/UNKNOWN | Provider received call but response lost |
| PAID | Cancel request | CANCELED or REFUND_PENDING per rules | Cancellation racing with shipment |
| REFUND_PENDING | Provider refund success | REFUNDED | Callback failure or retries |

Do not assume all services update state simultaneously. If the system is asynchronous, define valid intermediate states, wait deadlines, and completion criteria.

### 5.1. Checking cross-system consistency

For cross-service data, check:

- The same business key links across systems.
- Totals, currencies, and statuses remain consistent.
- Events are emitted and consumed per contract.
- Retries do not create duplicate business side effects.
- Failed records can be reconciled or recovered.
- Data reaches expected final state within defined time limits.

Do not check only that an API returned `200` or `202`. Check business outcomes and downstream records when objectives require it.

## 6. Planning Data by Test Type

### Unit and component

Use small, clear datasets focused on single rules. Prepare normal, boundary, null, missing, invalid, and special-state values. Prefer simple factories so tests remain readable and avoid real databases unless needed.

### Integration

Prepare schemas, relationships, transactions, and reference data. Test before/after states, rollbacks, retries, duplicates, and error handling. Containers or dedicated databases can control versions and lifecycles.

### API/contract

Prepare valid payloads, schema errors, optional fields, unsupported fields, contract versions, and auth states. Store secret-free sample requests/responses.

### System/E2E

Prepare accounts, roles, tenants, business data, and dependency states. Use stable data scoped by run identifiers. Include cleanup if flows create many resources.

### Performance

Prepare large datasets with realistic distributions: record counts, skew, relationships, field lengths, access patterns, and read/write ratios. Document data loading, cache state, index config, and warm-up times.

Never use an empty database to judge production query performance. Data volume and distribution change query plans, caching, and lock contention.

### Resilience/recovery

Prepare data and transactions in vulnerable states: in-flight, partially committed, awaiting callback, queued events, and records needing reconciliation. Verify after recovery that no business effects are lost or doubled.

## 7. Planning Test Environments

Environments must match test objectives, have known configurations, and enforce appropriate access controls. No single environment fits every test type.

### 7.1. Choosing environments by objective

| Environment | Used for | What to control |
| --- | --- | --- |
| Local/development | Unit, component, debugging, and rapid trials | Runtime versions, dependencies, config, and local data |
| CI ephemeral | Automated unit/integration, parallel runs | Provisioning, isolation, quotas, caches, and cleanup |
| Shared test/QA | Integration, functional, and regression testing | Shared schedule, data, deployed versions, and permissions |
| Staging/pre-production | E2E, release rehearsal, and production-like checks | Configuration, sanitized data, dependencies, and differences |
| Performance environment | Load, stress, soak, and capacity | Resources, topology, background load, and measurement conditions |
| Sandbox/vendor test | External provider integration | Endpoints, credentials, test accounts, quotas, and sandbox gaps |

Choose the lowest environment that satisfies the objective. A unit test does not need staging; a load test should not run on an uncontrolled shared environment.

### 7.2. Recording environment configuration

For each environment, record:

- Name, purpose, owner, and how to request access.
- App versions, image digests, runtimes, and dependencies.
- CPU, memory, instances, databases, brokers, and caches.
- Network, DNS, certificates, firewalls, and endpoints.
- Feature flags, config variables, and secret references.
- Data, reset procedures, and change history.
- Monitoring, logs, traces, and dashboards.
- Maintenance windows, usage limits, and support contacts.

Never store real secret values in documentation. Record only secret names, secret manager paths, or request procedures.

### 7.3. Assessing production parity

Staging need not mirror production in every detail. Compare factors that affect results:

- Runtime, library, and database versions.
- Topology, instance counts, and scaling mechanisms.
- Network latency, TLS, DNS, and connection limits.
- Retry, timeout, cache, and queue settings.
- Data size and distribution.
- Permissions, identity, and security policies.
- Real integrations vs. sandboxes/mocks.

Highlight significant differences and their impact on conclusions. If staging runs one instance while production runs many, race condition or failover tests may not be representative.

### 7.4. Managing shared environments

Shared environments need rules to keep test runs from interfering with each other:

- Reserve time slots for load tests and major config changes.
- Use dedicated tenants, schemas, queues, or namespaces.
- Record deployed versions and announce changes.
- Do not reset databases or delete other teams' resources.
- Maintain clear deployment and access governance.
- Log environment incidents and downtime.

If a test requires environment-wide config changes, coordinate with the owner and schedule a clear window.

## 8. Environment Isolation and Access Control

Isolation prevents testing from affecting real users or other teams.

Measures:

- Separate accounts, endpoints, databases, and networks between test and production.
- Use distinct identities for humans and service accounts.
- Grant least privilege by role, action, and duration.
- Never use production credentials in CI or test scripts.
- Protect secrets via a secret manager or organization-approved mechanism.
- Disable or mock actions that could trigger real transactions, real emails/SMS, or live data updates.
- Keep audit logs for permission, configuration, and feature-flag changes.

Double-check which environment tests point to before running write-heavy suites. One misconfigured variable can send automated tests against production even if the job is named `staging-test`.

### 8.1. Pre-run safety gates

Before any test run, verify:

1. Base URLs and DNS belong to the target test environment.
2. Accounts and credentials are test accounts.
3. Databases/schemas/tenants belong to the test run.
4. Payment, email, SMS, or external write services point to sandboxes/mocks.
5. No production keys or tokens exist in environment variables.
6. Appropriate traffic limits and write scopes are enforced.
7. An abort mechanism exists if an environment mismatch is detected.

In CI jobs, automate these checks wherever possible—such as validating host allowlists, environment labels, or service accounts.

## 9. Cataloging External Services

External services include payment providers, email/SMS gateways, identity providers, maps, shipping carriers, data feeds, partner systems, or APIs managed by other teams.

For each dependency, record:

- Service name and used capabilities.
- Provider/owner and support contact.
- Endpoints per environment.
- Protocol, API version, and contract.
- Auth mechanism, secret reference, and credential expiry.
- Available sandbox, mock, stub, or fake.
- Quotas, rate limits, data limits, and availability windows.
- Callbacks/webhooks, IP allowlists, and certificates if any.
- Simulatable errors and how to trigger them.
- Timeout, retry, circuit breaker, and fallback behavior.
- Any real data or real side effects that could occur.

### 9.1. Dependency matrix

| Service | Purpose | Test approach | Risks/limitations | Owner |
| --- | --- | --- | --- | --- |
| Payment provider | Authorize, capture, refund, and callbacks | Sandbox + contract tests + fault simulation | Sandbox may not reflect real settlement | Payments owner |
| Email/SMS gateway | Send notifications | Local fake or sandbox recipient | Quotas, latency, and risk of emailing real users | Notification owner |
| Inventory service | Check and reserve stock | Test environment or service virtualization | Shared data and race conditions | Inventory owner |
| Identity provider | Login and tokens | Test/sandbox tenant | Token expiry, MFA, and policy differ from production | Identity owner |
| Shipping partner | Create shipments and track | Sandbox or contract mocks | Real states and webhooks may be incomplete | Logistics owner |

The matrix must reflect actual project dependencies. Never assume every provider offers a sandbox or that every sandbox supports every scenario.

## 10. Choosing How to Test External Services

Four approaches are commonly used, each delivering different kinds of evidence.

### 10.1. Connecting to a provider sandbox or test environment

A sandbox lets you send real-protocol requests to a vendor-provided testing environment.

Suitable for verifying:

- Authentication and request/response structure.
- Status codes, error codes, and schemas.
- Callbacks/webhooks and endpoint registration flows.
- Business states explicitly simulated by the provider.

Limitations to note:

- Data and accounts may be reset or restricted.
- Load, latency, quotas, and availability may differ from production.
- Rare failures, reconciliation, or live settlement cannot be fully simulated.
- Providers may alter sandboxes or deprecate endpoints.

Sandboxes provide valuable integration evidence but do not automatically prove identical production behavior.

### 10.2. Mocks and stubs

- **Stubs** return predefined responses for specific calls, typically to control test inputs.
- **Mocks** simulate collaborators and allow verifying interactions such as calls, arguments, or call counts.

Mocks/stubs excel at testing error branches, timeouts, and rare responses or avoiding network dependencies. However, mocks can drift from real contracts if not kept synchronized with the provider.

### 10.3. Fakes or service virtualization

A fake is a simplified working implementation with richer state than a stub, such as an in-memory store or stateful payment simulator. Service virtualization simulates a service via documented interfaces and behaviors.

Suitable for:

- Running fast, stable, repeatable tests.
- Simulating error responses or delays.
- Controlling state, data, and event ordering.
- Reducing reliance on unstable or quota-limited sandboxes.

Fakes/virtual services must be validated against real contracts. If simulated behavior is wrong, tests pass while real integration breaks.

### 10.4. Contract testing

Contract tests verify providers and consumers share the same interface understanding: schemas, required fields, error codes, data types, and compatibility rules.

Contract testing detects interface drift without running full end-to-end journeys against real providers. However, it does not replace operational checks like latency, quotas, availability, or settlement.

### 10.5. Comparing options

| Option | Best evidence | Primary weakness |
| --- | --- | --- |
| Sandbox | Protocol integration and provider-supported flows | Differs from production, limited scenarios |
| Mock/stub | Consumer logic and controlled response branches | Easily drifts from contract |
| Fake/virtual service | Stateful flows and stable repeatable scenarios | Simulated behavior may be incomplete |
| Contract test | Schema and interface compatibility | Does not prove end-to-end operational quality |
| Controlled production verification | Real post-release behavior | Carries real impact, needs strict process and approval |

Multiple options are usually combined. For example, unit/integration uses mocks for error branches; contract tests check schemas; sandboxes verify provider flows; production monitoring checks real post-release signals.

## 11. Preparing External Service Failure Scenarios

Do not test only happy responses. External services can be slow, unavailable, return malformed data, or respond ambiguously regarding whether a transaction executed.

Scenarios to consider:

- Connection refused or DNS resolution failure.
- Timeouts before sending, mid-flight, or after provider processing.
- HTTP 4xx/5xx or business error codes.
- Missing fields, wrong types, or unexpected new fields in responses.
- Exceeded rate limits/quotas.
- Expired credentials, invalid signatures, or expired certificates.
- Duplicate, late, out-of-order, or missing callbacks.
- Provider succeeds while client receives no response.
- Retries creating duplicate requests or exceeding limits.
- Circuit breaker opening and fallback activation.

### 11.1. Distinguishing timeouts from indeterminate outcomes

A timeout does not always mean the provider failed to process the request. The call may have been received and executed while the response was lost. For financial transactions or non-idempotent actions, blind retries can cause duplicate effects.

Tests should verify:

1. Client sends requests with an idempotency key when supported by the contract.
2. Simulate provider completing the work while the response drops.
3. Client enters an indeterminate state or queries status per rules.
4. Safe retries do not duplicate business side effects.
5. Reconciliation determines the final outcome.

### 11.2. Webhooks and callbacks

Prepare callback-receiving endpoints in test environments and verify:

- Signature or authentication verification.
- Handling duplicate callbacks.
- Handling callbacks arriving before or after internal state updates.
- Never trusting payloads solely because requests originate from a familiar IP.
- Logging and handling schema-invalid callbacks.
- Retries or dead-lettering per contract.
- Ensuring test callbacks never hit production endpoints.

### 11.3. Rate limits and quotas

Know request limits, quota windows, limit-exceeded responses, and retry policies. Never generate heavy load against a sandbox without provider permission. Use mocks or dedicated load environments when testing backoff algorithms.

## 12. Managing Credentials, Secrets, and Endpoints

Access details are part of the plan, yet secret values should never be stored in documentation or source code.

Define:

- Where secrets live and who may read them?
- Which credentials apply to local, CI, staging, and sandbox?
- How are they issued, rotated, revoked, and expired?
- Are test keys clearly separated from production keys?
- Are callback URLs and IP allowlists registered?
- Is credential usage logged without exposing secret values?

Documents should record only references like:

```text
PAYMENT_SANDBOX_BASE_URL: https://sandbox.example.invalid
PAYMENT_SANDBOX_CLIENT_ID: secret-manager/ref/payment-sandbox-client-id
PAYMENT_SANDBOX_CLIENT_SECRET: secret-manager/ref/payment-sandbox-client-secret
PAYMENT_WEBHOOK_TEST_URL: https://test.example.invalid/webhooks/payment
```

The `.invalid` hostnames in the example are placeholders. Replace them with endpoints provisioned by your organization or provider; never guess real URLs. Secret values must only be fetched from a secret manager under approved permissions.

## 13. Handling Unavailable Dependencies

Dependencies may be down at test time. The plan must predefine:

- Who confirms availability status and restoration ETAs?
- Are there maintenance windows or quota resets?
- Are backup sandboxes, mocks, or fakes available?
- What parts can still be tested independently?
- Which outcomes count as blocked instead of failed?
- When to reschedule or escalate?

Do not file product defects when tests could not run because a provider sandbox went down. At the same time, never switch to mocks and claim real integration passed. Reports must state which option ran and what evidence is present or missing.

### Fallback matrix

| Dependency | Primary option | Fallback option | Limitation when using fallback |
| --- | --- | --- | --- |
| Payment provider | Sandbox | Mock + contract tests | Does not verify real provider flows |
| Email gateway | Sandbox test recipient | Fake mail server | Does not verify real provider delivery |
| Inventory service | Shared test env | Contract-based virtual service | Does not verify real cross-service stock state |
| Identity provider | Test tenant | Stub tokens/claims in isolated tests | Does not fully verify login/MFA |

Fallbacks keep useful work moving while keeping evidence gaps transparent. Replaced checks must be scheduled to rerun once dependencies recover.

## 14. Automating Environment and Dependency Setup

To reduce variance across runs, automate repeatable steps:

- Provision databases/schemas/namespaces per test run.
- Load versioned fixtures and seed data.
- Start containers or virtualized services.
- Configure endpoints and secret references per environment.
- Run health checks and readiness checks.
- Run contract/schema checks prior to testing.
- Collect logs, traces, and dependency statuses.
- Clean up data and resources after tests.

The sequence can be modeled as:

```mermaid
flowchart TD
    A[Receive test plan and commit] --> B[Select environment]
    B --> C[Check permissions, endpoints, and secrets]
    C --> D[Provision database, broker, and test services]
    D --> E[Seed data by testRunId]
    E --> F[Health/readiness and contract checks]
    F --> G{Ready?}
    G -->|No| H[Mark blocked, notify owner]
    G -->|Yes| I[Run tests]
    I --> J[Collect reports, logs, and traces]
    J --> K[Clean up data and resources]
    K --> L[Archive evidence and results]
```

Never allow tests to proceed when health checks or safety checks fail. If an optional dependency is down, tests must explicitly specify whether skipping is allowed by scope; never proceed arbitrarily.

## 15. Pre-Run Readiness Checks

Before starting a test cycle, use a readiness checklist:

### Data

- [ ] Data sources and classification are defined.
- [ ] Approvals are secured for sensitive data if any.
- [ ] Fixtures/seeds match test cases and are versioned.
- [ ] States, relationships, and reference data are verified.
- [ ] Namespaces or `testRunId` are created and isolated.
- [ ] Reset, cleanup, and cleanup verification methods exist.

### Environment

- [ ] Correct environment, build, config, and dependencies.
- [ ] Required databases, brokers, caches, and services are ready.
- [ ] Resources, quotas, and shared schedules meet demand.
- [ ] Least-privilege access is granted.
- [ ] Endpoints and DNS belong to the intended environment.
- [ ] Logs, metrics, traces, and dashboards operate properly.

### External services

- [ ] Providers, endpoints, and API versions are confirmed.
- [ ] Sandbox or simulation approach is explicitly chosen.
- [ ] Credentials are valid and retrieved from secret manager.
- [ ] Callbacks/webhooks, signatures, and allowlists are configured.
- [ ] Quotas, rate limits, and maintenance windows are checked.
- [ ] Timeouts, errors, retries, duplicates, and late callbacks have plans.
- [ ] Real impacts like live charges, emails, or production writes are blocked.

### Coordination

- [ ] Owners for data, environments, and each dependency are assigned.
- [ ] Start/end times and support contacts are confirmed.
- [ ] Blockers and fallbacks are agreed upon.
- [ ] Stop criteria and incident reporting channels are published.

## 16. Running a Small Slice Before a Full Cycle

Before launching an entire suite, execute a preparation smoke test:

1. Generate a new `testRunId`.
2. Connect to the right test database and services.
3. Create one account and one minimal business record.
4. Call one check endpoint or safe sandbox flow.
5. Verify data persists and is queryable.
6. Verify logs/traces contain the correlation ID.
7. Clean up created records and confirm no leftover resources remain.

Smoke tests catch broken credentials, endpoints, schemas, seeds, or readiness issues before burning time on large suites.

Never use smoke tests to trigger real financial transactions or send messages to real users. If a provider sandbox requires test transactions, use the exact test accounts and codes designated by the provider.

## 17. Monitoring, Troubleshooting, and Cleanup

During a test run, monitor:

- Did the environment change or restart?
- Did external services hit timeouts, quotas, or abnormal errors?
- Was data polluted by another test?
- Are there duplicate events, late callbacks, or queue backlogs?
- Are secrets, certificates, or tokens about to expire?
- Did tests generate unexpected external resources?

When failures occur, capture initial state, request IDs, traces, created data, and versions. Separate product, test, environment, and dependency failures; never blindly retry operations that could cause duplicate effects.

### Post-test cleanup

- Revoke or expire temporary accounts and tokens.
- Delete data by `testRunId` and verify linked relations are handled.
- Stop temporary containers, virtual services, workers, and resources.
- Deregister unused test callbacks or webhooks.
- Purge artifacts containing sensitive data per retention policy.
- Restore feature flags and environment settings.
- Record non-deletable resources and their accountable owners.

Cleanup must be safe. Never delete by broad prefixes that could collide with other teams' data. Use isolated labels/namespaces and verify target lists before deletion.

## 18. Practical Example: Preparing Payment Integration Testing

Suppose a team must test order creation, payment, callbacks, retries, and refunds against an external provider.

### 18.1. Required data

- One test customer inside an isolated tenant.
- One product with sufficient stock and known price.
- One order in `PENDING_PAYMENT` state.
- One payment record linked to the order with defined amount/currency.
- Unique idempotency key per test run.
- Data variants for approved, declined, timed-out, and refunded payments.

Never use real payment cards or accounts. Use test methods published by the provider sandbox and create data only in provisioned environments.

### 18.2. Environment

- Application API and database in the integration environment.
- Test broker with topics/queues isolated per test run.
- Payment provider sandbox.
- Public callback URL via an approved tunnel or test endpoint.
- Sandbox secrets in secret manager.
- Dashboards for requests, callbacks, retries, and ledger state.

### 18.3. Scenario matrix

| Scenario | Action | Result to verify |
| --- | --- | --- |
| Payment success | Send authorize/capture per sandbox script | Order confirmed, ledger records exactly one transaction |
| Payment declined | Use test method returning decline | Order stays in appropriate state, no successful charge recorded |
| Ambiguous timeout | Simulate lost response after provider accepts request | Indeterminate state handled safely, retries do not double-charge |
| Duplicate callback | Send the same callback twice | Single logical business effect, duplicate safely logged |
| Late callback | Send callback after client timeout | Final state synchronized or reconciled |
| Refund | Send refund request | Refund amount, status, and ledger remain consistent |

### 18.4. Readiness criteria and fallbacks

Before the run, the provider owner confirms sandbox and quota; the platform owner confirms callback endpoints; QA verifies data and oracles; security verifies secrets and data handling. If the sandbox goes down, the team can still run unit/integration tests with mocks for retry logic, while marking provider integration as blocked and rerunning when the sandbox recovers.

### 18.5. Evidence to archive

- Test run ID, build, and environment.
- Provider sandbox reference ID, without saving credentials.
- Sanitized requests/responses.
- Callback event IDs and timestamps.
- Ledger/order states before and after.
- Retry and reconciliation outcomes.
- Sandbox limitations and unexecuted scenarios.

This example shows data, environments, and external services must be prepared together. A payment test needs more than an endpoint; it requires order states, sandbox accounts, callbacks, ledger data, and full-flow observability.

## 19. Template for Test Data, Environments, and External Services Plan

Use the template below to plan a test cycle:

```text
TEST CYCLE:
PRODUCT / BUILD:
TEST OBJECTIVES / RISKS:
TEST LEVELS:

DATA PLAN
  Dataset / fixture:
  Source and classification:
  Required entities / fields:
  Initial states and relationships:
  Generation / seed method:
  TestRun ID / isolation:
  Reset / cleanup:
  Data owner / approval:

ENVIRONMENT PLAN
  Environment name / purpose:
  Application build / image:
  Runtime / database / broker:
  Endpoint / DNS / network:
  Config / feature flags:
  Access roles:
  Capacity / quota / schedule:
  Monitoring / logs / traces:
  Environment owner:

EXTERNAL SERVICES
  Provider / service:
  API version / contract:
  Endpoint per environment:
  Sandbox / mock / fake / virtual service:
  Credential reference:
  Callback / webhook:
  Quota / rate limit:
  Failure scenarios:
  Fallback and evidence limitation:
  Dependency owner / contact:

READINESS AND EXECUTION
  Health checks:
  Safety checks:
  Smoke test:
  Start / end window:
  On-call / escalation:
  Stop conditions:

CLEANUP
  Data and resource cleanup:
  Credential revocation:
  Callback / flag reset:
  Artifact retention:
  Cleanup owner / verification:

OPEN RISKS / BLOCKERS:
APPROVALS:
```

Store this plan where the team manages test cycles and link it to requirements, the risk register, test reports, and dependency tickets. Never write secret values or real personal data in the template.

## 20. Common Mistakes

- **Preparing data disconnected from test objectives:** lots of data that fails to trigger target behaviors.
- **Using production data without controls:** creates privacy and security risks.
- **Fixtures lacking unique identifiers:** parallel tests overwrite or delete each other's data.
- **Not resetting state:** results depend on prior runs.
- **Only having happy-path data:** misses boundary values, errors, transitional states, and retries.
- **Using staging for every test type:** drives up costs and cross-team interference.
- **Not noting production differences:** test conclusions are over-generalized.
- **Using mocks as real integration proof:** misses contract drift or provider quirks.
- **Ignoring callbacks/webhooks:** misses async flows and signature verification.
- **Using production credentials in CI:** risks real side effects or secret leaks.
- **Retrying on timeout without checking idempotency:** creates duplicate transactions or effects.
- **No plan when a sandbox is down:** blocks cycles with no substitute strategy.
- **Skipping cleanup:** temporary data and accounts linger and pollute future runs.
- **Overly broad cleanup:** accidentally deletes another team's data or resources.

## 21. Plan Completion Checklist

**Data**

- [ ] Data is linked to test objectives and risks.
- [ ] Sources, classification, and usage approvals are defined.
- [ ] Fields and record counts are minimized.
- [ ] Fixtures cover happy paths, boundaries, invalid inputs, and required states.
- [ ] Relationships, business keys, time zones, and precision are defined.
- [ ] Data has `testRunId`/namespaces and is reproducible.
- [ ] Reset, cleanup, and verification plans exist.

**Environment**

- [ ] Environment fits test level and objectives.
- [ ] Builds, runtimes, databases, brokers, and configs are documented.
- [ ] Key differences from production are stated.
- [ ] Endpoints, DNS, permissions, and secrets are verified.
- [ ] Resources, quotas, shared schedules, and owners are clear.
- [ ] Monitoring, logs, traces, and health checks are ready.
- [ ] Safety gates prevent tests from accidentally hitting production.

**External services**

- [ ] Dependencies, providers, and owners are cataloged.
- [ ] Sandbox/mock/fake/contract choices align with needed evidence.
- [ ] API versions, endpoints, credential references, and callbacks are verified.
- [ ] Quotas, rate limits, and sandbox limits are recorded.
- [ ] Timeouts, failures, retries, duplicates, and late callbacks have scenarios.
- [ ] Fallbacks and evidence gaps are explicitly documented.

**Coordination and closure**

- [ ] Readiness, smoke tests, and stop criteria are defined.
- [ ] Support contacts and escalation paths are agreed upon.
- [ ] Cleanup plans exist for data, credentials, callbacks, and resources.
- [ ] Evidence and result limitations are archived in authoritative sources.

## 22. Key Takeaways

- Data, environment, and external service plans must originate from test objectives and risks.
- Data needs proper structure, relationships, states, and scale; prefer synthetic or appropriately processed sources.
- Use versioned fixtures/factories/seeds and per-run identifiers for reproducibility, isolation, and cleanup.
- Match environments to test levels; document configurations and key differences from production.
- Isolate endpoints, credentials, databases, and write actions to avoid real-world side effects.
- For every external service, record owner, endpoint, contract, sandbox, quota, credential reference, and error simulation method.
- Sandboxes, mocks, fakes, and contract tests yield different evidence; never let one substitute for all others.
- Timeouts can occur after provider processing; test idempotency, indeterminate states, and reconciliation.
- When dependencies are unready, distinguish blocked from product failures and document limitations when using fallbacks.
- Readiness, smoke tests, monitoring, rollbacks, and cleanup are part of the plan, not ad-hoc afterthoughts.

## Self-Check Questions

1. Why must test data, environment, and external service plans derive from testing objectives?
2. Distinguish synthetic data, fixtures, processed snapshots, and production data; list the risks of each source.
3. Which entities and data relationships does a payment test need to verify a refund flow?
4. How can `testRunId` prevent parallel tests from overwriting each other's data?
5. Which environments fit unit, integration, E2E, and performance tests? Explain the differences.
6. Distinguish sandboxes, mocks, stubs, fakes/service virtualization, and contract tests by the type of evidence each provides.
7. Why does a timeout from a provider not prove the transaction wasn't processed? What must tests verify before retrying?
8. If a provider sandbox is unavailable, what parts can the team still test and what limitations must be noted?
9. Which safety checks help ensure tests do not accidentally call production or submit real transactions?
10. Draft a complete preparation plan for an external-service integration cycle covering data, environment, credentials, error simulation, readiness, fallbacks, and cleanup.
