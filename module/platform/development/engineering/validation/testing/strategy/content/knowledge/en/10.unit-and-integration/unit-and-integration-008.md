# Assessing Divergence Between Substitutes and Real Environments

Unit and integration tests frequently use substitutes to isolate functionality, create controllable data, and get fast feedback. This approach allows verifying logic without starting every service or external dependency. However, a stub, mock, fake, or simulated environment models only part of the real behavior. If the simulation differs significantly from the real service, tests may pass in development yet fail during integration or deployment.

Therefore, a testing strategy must assess **behavior-impacting divergence between substitutes and real dependencies**. The goal is not to make every fake identical to the real system, but to understand clearly what is simulated, which risks remain untested, and what evidence is needed to close the gaps.

## 1. What Are Substitutes in Testing?

A substitute (test double) is an object or service introduced in place of a dependency that software normally uses. It helps control inputs, responses, state, or interactions within a test.

For example, when testing an ordering service, the team may replace the real payment gateway with an object returning success or failure per scenario. When testing query logic, the team may use an in-memory fake repository instead of a real database.

Common test doubles include:

| Type | Purpose | Example |
|---|---|---|
| Dummy | Passed in to satisfy a function signature but never used | A context object not read during the test |
| Stub | Returns predefined responses when called | Payment gateway returning APPROVED or DECLINED |
| Fake | Has a simple working implementation within test scope | Repository storing records in memory instead of a database |
| Spy | Records how an object was called, optionally forwarding to real behavior | Recording how many times notifications were sent |
| Mock | Defines interaction expectations and verifies those expectations | Verifying the service sends exactly one refund request with matching transaction ID |

Libraries may support creating spies or mocks from the same object. What matters is understanding the role of the test double in use: supplying responses, emulating a working dependency, recording interactions, or verifying an interaction contract.

Do not call every test double a mock. Accurate terminology tells readers whether a test verifies business outcomes or how components communicate.

## 2. Why Use Substitutes?

Substitutes are helpful when real dependencies are hard to initialize, slow, costly, unstable, or unable to produce a rare scenario safely.

Common purposes:

- **Isolating logic:** testing one unit without starting databases, queues, or external services.
- **Controlling responses:** deliberately producing success, failure, timeouts, invalid data, or abnormal responses.
- **Speeding up execution:** running tests rapidly and frequently during development.
- **Determinism:** reducing interference from networks, time, shared state, and external services.
- **Reproducing rare scenarios:** simulating hard-to-reproduce faults such as timely connection drops, duplicate callbacks, or out-of-order responses.
- **Reducing cost and risk:** avoiding calling billable services, sending real notifications, or creating real financial transactions during testing.

These benefits carry a limitation: test doubles only exhibit behaviors put in by their authors. They may omit real rules, limits, latency, event ordering, or failure modes of the real dependency.

## 3. Divergence Between Substitutes and Real Environments

Divergence occurs when the behavior assumed by tests differs from the real dependency or environment in ways that can alter test outcomes, confidence levels, or release decisions.

### 3.1. Interface and Contract Divergence

Test doubles may use wrong field names, data types, status codes, date formats, headers, schemas, or version compatibility rules.

For example, a stub always returns a populated field, whereas the real API may omit it, return null, or alter schemas across versions. Unit tests pass, yet the response parser may crash on real payloads.

### 3.2. Business Semantics Divergence

Two components may share identical data structures while interpreting outcomes differently. A stub might treat HTTP 200 as payment success, whereas the real service only confirms request acceptance and delivers final outcomes via webhook.

Common differences:

- Request accepted vs. business process completed.
- Partial success vs. full success.
- Recording time vs. settlement/reconciliation time.
- Default values, rounding, time zones, or measurement units.
- Rule precedence and exception handling.

### 3.3. State and Consistency Divergence

Fakes typically hold simple state in memory. Real services may store distributed state, update asynchronously, have eventual consistency lag, or require reconciliation across systems.

A fake may return newly written data immediately, while the real system takes time before data appears in read replicas or dependent services. If tests never model intermediate states, ordering or synchronization defects can be missed.

### 3.4. Error and Resilience Divergence

Stubs usually return only a few predefined errors. Real services can return many failure modes requiring distinct handling:

- Authentication or authorization errors.
- Rate limits, quota, or throttling errors.
- Timeouts before receiving responses.
- Connections closed after the request was already processed.
- Transient errors needing retries vs. permanent errors that should not be retried.
- Malformed or unparseable responses.
- Duplicate, late, or out-of-order callbacks.

An especially dangerous difference is ambiguity over whether a request was processed when the connection drops. Resending without idempotency mechanisms can duplicate transactions or side effects.

### 3.5. Timing and Concurrency Divergence

Fakes may run every operation sequentially and instantaneously. Real systems exhibit network latency, parallel execution, update contention, locks, timeouts, and non-fixed message ordering.

Issues easily missed:

- Two requests updating the same record simultaneously.
- A callback arriving before the transaction-creation flow finishes.
- A retry firing while the first request is still executing.
- A task expiring while another task updates state.
- A queue delivering messages in a different order than creation order.

### 3.6. Data and Constraint Divergence

Fake data is typically clean, small, and valid. Real data may contain legacy records, missing values, special characters, duplicates, size limits, foreign key constraints, numeric precision issues, or differing encodings.

A fake repository might accept two records sharing the same ID while the real database rejects them via a unique constraint. A fake may also omit transactions, rollbacks, isolation levels, or deadlock behavior.

### 3.7. Configuration, Security, and Permission Divergence

Simulated environments may use simplified credentials and bypass TLS, signatures, permissions, or network policies. Real environments enforce certificates, token expiration, IP restrictions, secret rotation, firewalls, and role-based permissions.

A test passing with an admin account in a simulated environment does not prove the service works under least-privilege permissions in the deployed environment.

### 3.8. Performance and Resource Divergence

In-process test doubles run vastly faster than network calls or real services. They do not accurately reflect throughput, latency, connection limits, payload sizes, quotas, memory usage, or resource costs.

Consequently, fake-based tests cannot replace performance evaluation of the integrated system under representative load.

## 4. Distinguishing Test Doubles from Simulated Environments

A test double typically replaces a single object or dependency at a specific boundary. A simulated environment may replace a broader system or group of services—such as a payment provider sandbox, cloud emulator, database container, or staging environment.

| Form | What Is Replaced | Value | Typical Remaining Gaps |
|---|---|---|---|
| Stub/mock in unit tests | An object or communication port | Fast logic checks, scenario control | Does not verify real protocols or behaviors |
| Fake repository | Data access layer | Testing logic that uses repositories | Does not fully reflect SQL, transactions, or DB constraints |
| Service virtualization | An external service or API | Simulates communication and varied responses | Fidelity depends on modeled rules and configured data |
| Vendor sandbox | Third-party test system | Verifies protocols close to real service | May differ in data, quotas, load, configs, and production flows |
| Staging or pre-production | Large portion of deployment architecture | Verifies integration and configs near reality | Not identical to production data, load, permissions, or infrastructure |

No single simulation tier fits every risk. Teams must understand precisely what is substituted and what stays real in each environment.

## 5. Systematically Assessing Divergence

### Step 1: Inventory Dependencies and Substitution Points

List dependencies replaced in each suite: databases, APIs, queues, system clocks, payment services, file stores, email services, or identity systems.

For each dependency, record:

- The real component or service.
- The test double or substitute environment in use.
- Which suites rely on it.
- Contracts, versions, and owners of the dependency.
- Behaviors simulated and behaviors omitted.

### Step 2: Identify Risks of Faulty Simulation

Assess divergence impacts across business, data, security, reliability, performance, and operability. Prioritize dependencies that could cause duplicate transactions, data loss, wrong monetary amounts, data exposure, or service outages.

You do not need to simulate every detail of the real dependency. Identify differences capable of changing test conclusions or release decisions.

### Step 3: Establish Authoritative Contracts and Expected Behavior

Select authoritative sources describing:

- Endpoints, methods, schemas, headers, and versions.
- Response codes and business semantics.
- Authentication, authorization, and signature rules.
- States, events, callbacks, and processing order.
- Timeouts, retries, idempotency, and rate limits.
- Data conditions, constraints, and conversion rules.

Authoritative sources may include OpenAPI specs, event schemas, vendor docs, acceptance criteria, business policies, or team-approved contracts.

### Step 4: Compare Identical Scenarios Across Environment Tiers

Pick a representative scenario set and check behavior across test doubles, sandboxes, and real dependencies in safe settings. Compare by contract and business outcomes rather than byte-for-byte payloads.

For instance, a stub and a real provider might return different codes that map to the same defined business state. Conversely, two identical HTTP responses can carry different meanings if one means queued while the other means settled.

### Step 5: Classify Divergence and Decide Remediation

Distinguish:

- Divergence with no behavioral impact or outside test goals.
- Acceptable divergence when limitations are documented.
- Divergence requiring updates to test doubles or contracts.
- Divergence requiring additional integration tests with real dependencies.
- Critical divergence requiring resolution before release.

Record owners, priority, required evidence, and closure criteria.

### Step 6: Maintain Substitute Models

When APIs, schemas, policies, or dependency versions change, update test doubles, data, and contract tests. Maintain ownership and change-review processes to prevent substitute models from going stale.

## 6. Techniques for Detecting Divergence

### 6.1. Contract Testing

Contract testing verifies that providers and consumers adhere to an agreed communication spec. Contracts can describe endpoints, message structures, data types, states, compatibility rules, and response meanings.

In consumer-driven contracts, consumers record needed interactions; providers verify their implementation satisfies those interactions. This detects early drift between consumer stubs and provider APIs.

Contract tests are valuable yet do not prove full business logic, load, security, or resilience. Combine them with integration tests and other risk-based checks.

### 6.2. Integration Testing with Real Dependencies

Replace selected substitutes with real services or infrastructure in controlled test environments. For example:

- Run against a real database in a container to verify SQL, constraints, and transactions.
- Call vendor sandbox APIs to verify auth, schemas, and callbacks.
- Use a real message broker to check retries, acknowledgements, and processing order.
- Test identity systems with real tokens, scopes, and expirations.

You do not need the entire production stack. Choose the exact boundary to verify and isolate data so runs remain safe and repeatable.

### 6.3. Differential Testing

Run identical inputs through two implementations or environments and compare results on defined properties. This detects differences between fakes and real services, or between old and new versions.

Normalize outputs before comparison. Ignore timestamps, random IDs, or insignificant ordering while still comparing business properties such as amounts, states, permissions, and data side effects.

Never assume one side is always right. When differences surface, consult an authoritative oracle or contract to decide which side is defective.

### 6.4. Fault and Resilience Testing

Deliberately inject timeouts, dropped connections, transient errors, malformed payloads, duplicate callbacks, and mid-flight failures. Verify retries, backoff, idempotency, rollbacks, or compensation.

Test doubles excel at triggering rare faults deterministically. Follow up with representative cases on real services or infrastructure, as connection drops, keep-alives, and request handling can differ.

### 6.5. Staging and Production-Adjacent Checks

Staging verifies configuration, permissions, networking, deployment, and integration in a near-production architecture. Document differences in versions, data, secrets, quotas, regions, and traffic.

If testing against live traffic, use safe mechanisms such as canaries, synthetic transactions, or read-only shadow traffic. Never replay requests that can trigger charges, refunds, notifications, or real data mutations without impact isolation.

## 7. Example: Payment Gateway Stub vs. Real Provider

Suppose an order service calls a payment gateway. In unit tests, the team uses a stub with two responses:

- APPROVED: transaction succeeded.
- DECLINED: transaction rejected.

Tests verify the order transitions to the expected state. However, the real provider processes asynchronously: the initial call returns ACCEPTED, and a webhook later delivers the final outcome.

### 7.1. Divergences That Can Emerge

| Aspect | Simple Stub | Real Provider | Risk |
|---|---|---|---|
| Response timing | Returns final result immediately | Returns ACCEPTED, then sends webhook | Orders confirmed prematurely |
| States | Only APPROVED/DECLINED | Includes PENDING, AUTHORIZED, CAPTURED, FAILED, REVERSED | Missing handling for intermediate states |
| Callbacks | None or called once | Can repeat, arrive late, or arrive out of order | Duplicate state updates or payment recording |
| Authentication | Skips signatures | Requires verifying signatures and timestamps | Accepting spoofed callbacks |
| Timeouts | Returns fixed error | May time out after transaction was already processed | Retries create duplicate charges |
| Data | Returns simplified schema | Has optional fields, error codes, and versions | Response parsing failures |
| Limits | Unlimited calls | Has quotas and rate limits | Failures under load or burst calls |
| Reconciliation | Not simulated | Has post-transaction settlement and reconciliation | Internal states mismatch provider reports |

### 7.2. Supplementing Evidence Across Levels

**Unit tests:** continue using stubs to check order logic across success, failure, timeout, and pending states. Add duplicate callbacks, malformed responses, and retries.

**Contract tests:** verify the payment adapter sends accurate requests, parses responses properly, checks webhook signatures, and conforms to published schemas.

**Sandbox integration tests:** submit test transactions, receive callbacks, check async states, validate signatures, and test timeouts or resends as supported by the sandbox.

**Near-production checks:** verify secret configuration, TLS, networking, logs, alerts, and reconciliation workflows in a representative deployment environment. Use test transactions or provider-approved isolation mechanisms.

### 7.3. Conditions for Drawing Conclusions

You cannot conclude payment integration is reliable just because stub-based test cases pass. Evidence is needed that the adapter obeys the contract, callbacks are authenticated, retried transactions do not duplicate effects, and final states reconcile properly. Necessary verification depth depends on financial risk and sandbox capabilities.

## 8. Choosing Substitution Levels by Risk

Not every dependency needs real-environment testing on every run. Effort can be allocated as follows:

| Risk / Dependency Level | Suitable Approach | Suggested Cadence |
|---|---|---|
| Internal logic, simple dependencies | Unit tests with appropriate stubs/fakes/mocks | Every code change |
| Adapters or APIs with stable contracts | Unit tests plus contract tests | Every pull request or when contracts change |
| Critical databases, brokers, or internal services | Integration tests with real infra in controlled environments | CI, scheduled runs, or pre-release |
| External providers with financial or data impact | Contract tests, sandboxes, and representative flow checks | When adapters, configs, or versions change; pre-release |
| High operational, performance, or security risk | Near-production environments, specialized testing, and post-deploy monitoring | Per release plan and risk level |

This is a guide, not a fixed schedule. Teams should balance confidence, cost, feedback speed, and test environment limits.

## 9. Designing Test Doubles with Appropriate Fidelity

A good test double does not need to rebuild the entire real system. It must accurately simulate the aspects relevant to the test goal.

When designing them:

- Share the same interface or schema as the real dependency.
- Reuse shared data models and types where appropriate.
- Represent business-meaningful states and errors.
- Model async behavior, retries, or callbacks if part of the risk under test.
- Set clear default behaviors; avoid returning success for every request.
- Allow tests to trigger fault conditions deterministically.
- Document which behaviors are not simulated.
- Name test doubles by role and scenario so readers do not confuse them with real services.

Do not copy the full implementation code of a dependency into a fake. Two copies sharing the same bug will not expose divergence. Keep fakes simple, focused on needed contracts, and independently checked against reference examples.

## 10. Managing Comparison Data and Environments

When comparing test doubles against real environments, ensure data or configuration differences do not skew conclusions.

Items to control:

- Use the same input sets or semantically equivalent data.
- Record API versions, schemas, configurations, and adapter libraries.
- Control time, time zones, locales, and random inputs.
- Separate data per run so stale state does not interfere.
- Clean up or reset data between tests when needed.
- Never use personal data or production secrets without authorization and proper safeguards.
- Document sandbox limits such as quotas, mock data, or unsupported features.

If a real environment cannot be reset, use unique transaction IDs, test accounts, reconcilable data, and safe cleanup procedures. Never let one run corrupt the next.

## 11. Recording Divergence and Remediation Decisions

Each finding should have a record sufficient for the team to understand the gap and track follow-up actions:

| Field | Content |
|---|---|
| Dependency | Name of service, database, broker, or component |
| Substitute | Stub, fake, mock, service virtualization, or sandbox |
| Version/contract | API version, schema, documentation, and configuration |
| Comparison scenario | Inputs, initial state, and conditions |
| Result from test double | Observed response and side effects |
| Result from real environment | Observed response and side effects |
| Divergence description | Differences in interface, semantics, state, errors, or timing |
| Impact/risk | Consequences if undetected |
| Action | Fix double, add contract/integration tests, update adapter, or accept limitation |
| Owner and closure evidence | Responsible person, due date, and verification outcome |

A divergence can be accepted if it does not impact the risk under test and is explicitly documented. However, never use phrases like "fully tested" when significant differences remain unverified.

## 12. Measuring Substitute Reliability

You can track:

- Contract discrepancies detected between doubles and providers.
- Defects surfacing only in integration tests or sandboxes.
- Production incidents originating from unsimulated behaviors.
- Rate at which test doubles are updated when contracts change.
- Rate of test failures caused by unstable environments or data.
- Time from detecting divergence to updating doubles and related tests.
- Count of critical dependencies lacking contract or real integration tests.

View these metrics alongside risk levels and severity. A low discrepancy count does not prove high fidelity if the team has not run enough comparative scenarios.

## 13. Common Mistakes

- **Believing passing mock tests means integration will pass:** mocks verify only simulated behavior. Contract and integration tests are needed for key boundaries.
- **Using stubs that always return success:** overlooks errors, pending states, timeouts, retries, and malformed responses.
- **Over-simplifying fakes relative to risk:** omits necessary transactions, constraints, state, or consistency semantics.
- **Copying real logic into fakes:** two copies can share the exact same bug and produce matching wrong results.
- **Failing to version contracts:** test doubles keep using outdated schemas after providers change.
- **Comparing HTTP status codes only:** overlooks business semantics, final states, and data side effects.
- **Testing only in sandboxes:** assuming sandboxes match production in load, data, quotas, and configuration.
- **Running real tests with unintended side effects:** creating live transactions, sending notifications, or mutating un-isolated data.
- **Failing to document limits:** readers mistake unsimulated areas as verified.
- **Eliminating all test doubles:** tests become slow and hard to control; pick the right substitution level per goal.

## 14. Checklist Before Relying on Test Results

- [ ] Which dependencies are substituted and why is documented.
- [ ] Test double types and simulated behaviors are stated clearly.
- [ ] Interfaces, schemas, and contracts are at the right versions.
- [ ] Differences in business semantics and state have been reviewed.
- [ ] Errors, timeouts, retries, duplicate callbacks, and async behavior are tested where relevant.
- [ ] Data, constraints, transactions, and consistency have been evaluated.
- [ ] Configuration, access permissions, signatures, and secrets are verified at appropriate levels.
- [ ] High-risk dependencies have contract tests or integration tests with real systems.
- [ ] Sandbox and staging limitations are documented.
- [ ] Real-environment testing causes no unintended side effects.
- [ ] Divergences, owners, and remediation actions are logged.
- [ ] Test doubles are updated when contracts or dependency behaviors change.

## 15. Relationship Between Test Doubles and Real Evidence

~~~mermaid
flowchart TD
    A["Identify dependencies and risks"]
    B["Describe contracts and standard behaviors"]
    C["Design test doubles for fast feedback"]
    D["Run unit tests"]
    E["Contract tests"]
    F["Integration tests with real dependencies or sandboxes"]
    G["Near-production checks and monitoring"]
    H["Compare, classify divergence, and update"]
    A --> B --> C --> D
    B --> E --> F --> G
    D --> H
    E --> H
    F --> H
    G --> H
    H -. "Update contracts and test doubles" .-> B
~~~

Substitutes give the team fast and controlled testing, while real environments supply evidence on protocols, states, data, and operating conditions that simulations may miss. When teams document each test double's limits, verify contracts, and add risk-based integration tests, unit and integration results become far more trustworthy and better reflect post-deployment behavior.
