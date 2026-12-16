# Choosing Real vs. Simulated Dependencies Based on Suite Objectives

When a test suite must call a database, identity provider, payment gateway, message broker, or another system's API, the team must decide whether to connect to a real dependency or use a simulated model. This choice affects what the suite can prove, feedback time, stability, operating cost, and failure reproducibility. A suite using solely real dependencies can be slow and hard to control; a suite using solely simulated models can miss critical integration defects.

There is no "always use real" or "always mock" rule. Choose based on **the test objective and the risk to mitigate**. When you need to verify configuration, protocols, permissions, transactions, or provider behavior, some tests must use real dependencies or an appropriate sandbox. When you need to test logic across many rare outcomes, timeouts, or deliberate errors, simulated models are usually more effective. A reliable suite combines multiple verification layers and clearly states the evidence provided by each layer.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, this decision should be reflected in how test runs are organized: which dependencies are started, which are substituted, which data is isolated, which readiness conditions must be met, and which results are preserved for analysis. The goal is to deliver sufficiently fast feedback while still verifying critical integration risks.

## 1. Start from the question the test needs to answer

Before picking a dependency mode, write down explicitly what the test must prove. A single feature may require multiple tests with different choices because each test answers a different question.

For example, with a payment feature:

- "When the provider declines a payment, does `OrderService` keep the order unconfirmed?" This is an application logic question; a stub can return the declined result deterministically.
- "Does the HTTP client send the right URL, headers, signature, and payload according to the contract?" It must go through the HTTP stack; a mock server or contract test fits.
- "Are the credentials, TLS, and request accepted by the provider sandbox?" This requires connecting to the real sandbox.
- "When the provider is slow or returns 503, does the service retry properly and avoid creating duplicate transactions?" A mock server or service virtualization helps control errors; a few fault tests against a real dependency in an isolated environment can supplement this.

Do not pick a tool first and then figure out how to write tests for it. Identify the risk, expected result, and required evidence first; choosing the dependency mode is a test design decision to obtain that evidence.

## 2. Distinguishing options when making decisions

In this article, "real dependency" refers to the actual software component the application integrates with—not necessarily production. "Simulation" is used broadly for substitute models at either the code or service level.

| Option | Characteristics | Primary evidence |
|---|---|---|
| Real dependency | Application connects to an actual database, broker, provider, or service in a test environment | Integration with the real implementation and configuration of that dependency |
| Provider sandbox | Vendor-operated endpoint using test credentials and data | Flow, auth, protocol, and behavior in the vendor's sandbox |
| In-code test double | Stub, fake, or mock injected into a component | Component logic when collaborators return defined outcomes |
| Mock server / service virtualization | Separate service simulating dependency protocols and behavior over the network | HTTP/gRPC/message client, serialization, error mapping, timeouts, and state transitions at the boundary |
| Contract test | Verifies consumer/provider compliance with an agreed contract | Compatibility under the verified contract and version |

A provider sandbox is a real service in a test environment; a mock server is a model controlled by the team. Test doubles typically replace calls at an in-process interface boundary. Contract testing is a way to verify contracts and may use a contract-generated mock server, though a contract test itself does not mean all real dependencies ran.

## 3. Criteria to weigh

Do not compare speed alone. A good choice fits the test question, risk level, and operating constraints of the suite.

| Criterion | When real dependencies have the advantage | When simulation has the advantage |
|---|---|---|
| Fidelity | Need to verify real implementation behavior, configuration, or protocols | Only need a well-modeled subset of specific behaviors |
| Controllability | Dependency offers test APIs to construct needed states | Need to trigger rare errors, boundary data, or exact state sequences |
| Determinism | Service is stable, data is isolated, and environment is controlled | Outcomes must repeat identically given the same input and scenario |
| Feedback time | Startup and connection latency are acceptable | Need to run many cases quickly in the feedback loop |
| Availability | Reliable sandbox or test instance exists | Provider has no sandbox or experiences frequent outages |
| Side effects | Safe test transactions, tenants, or isolated data exist | Must avoid creating real transactions, sending emails, or impacting external systems |
| Cost / quota | Small number of real tests and sufficient quota | Many scenarios or repeated runs would exceed quotas/cost |
| Diagnostics | Need logs/traces from the real dependency | Need named scenarios with controlled responses and errors |
| Maintenance | API and environment are stable with clear owners | Models can be versioned and updated alongside contracts |
| Test surface | Need to check DNS, TLS, auth, connections, transactions | Need to isolate logic or check response handling at the boundary |

A real dependency does not automatically guarantee high fidelity in every case. A sandbox can differ from production, a database container can differ from production configuration, and an internal test service may run an older version. Likewise, simulated models are only useful when the modeled portion matches the contract and the test's objective.

## 4. Choosing dependencies by test layer

Different test layers require different evidence. A practical organization puts test doubles where speed and control are needed, then increases integration depth at high-risk points.

| Layer | Commonly chosen dependencies | Question answered |
|---|---|---|
| Unit | Stub, fake, mock | Does method/service logic react properly to collaborator outcomes? |
| Component/service | Fake, mock server, or selected lightweight real dependencies | Does the component coordinate properly with adapters and selected dependencies? |
| Contract | Contract artifacts, provider verifiers, contract-generated mocks | Are consumer and provider compatible with the agreed schema/interactions? |
| Integration | Real database/broker in test environment, provider sandbox, real internal services | Do connectivity, serialization, transactions, auth, and integration behaviors work? |
| End-to-end | Critical real dependencies or sandboxes | Does the business flow across multiple services work in a near-realistic environment? |
| Resilience/fault | Mock server, service virtualization, controlled fault injection | How does the system handle timeouts, retries, failures, and recovery? |

Every layer does not need to call every dependency. A unit test for fee calculation does not need to start a payment provider. A database integration test does not need to call an email service if email is unrelated to the test question. Limiting irrelevant dependencies keeps tests understandable, fast, and resilient to out-of-scope outages.

## 5. Decision matrix by suite objective

The table below serves as a starting point when designing suites. "Real" here includes test instances or sandboxes; final choices should account for the specific system's risks.

| Suite objective | Preferred choice | Considerations to supplement | Rationale |
|---|---|---|---|
| Fast developer feedback | Test doubles | Selected component tests with simulated services | Runs fast, stays stable, covers many logic branches |
| Verify HTTP clients and adapters | Contract-backed mock server | Selected sandbox smoke tests | Exercises the HTTP stack and inspects real client requests/responses |
| Verify database access | Real database engine in container/test instance | Fake repositories for unit tests | Checks SQL, constraints, transactions, and mapping |
| Verify vendor integration | Provider sandbox | Contract tests and mock servers for rare errors | Sandbox verifies live flow; simulation allows deliberate fault testing |
| Pre-release regression | Risk-based mix of mock/real | E2E on a production-like environment | Keeps feedback fast enough while still verifying critical flows |
| Verify network errors and retries | Mock server / service virtualization | Controlled fault tests against real dependencies in isolation | Controls timing, counts, and error types |
| Verify migrations | Real database with prior schema/version | Versioned data snapshots or fixtures | Fakes rarely reproduce real migrations and engine behavior |
| Verify multi-system integration | Real/sandbox dependencies at critical boundaries | Virtualization for inaccessible systems | Verifies real protocols while controlling unavailable systems |

This matrix is not a rigid law. If a dependency carries high security risks or severe side effects, shrink real-call scope and choose sandboxes/mocks. If a test verifies exact behavior of a database engine or broker, code-level simulation cannot provide equivalent evidence.

## 6. Assessing risk when deciding

A useful technique is listing the risks the suite must detect, then identifying which test type gives the strongest evidence.

Example with a payment provider:

| Risk | Required evidence | Suitable option |
|---|---|---|
| Service computes wrong amount sent to gateway | Payload and amount match business rules | Unit tests with mocks/stubs; HTTP client tests with mock server |
| Wrong path/headers/serialization | Actual request emitted by client | Mock server or contract test |
| Invalid credentials/issuer/TLS | Connection and authentication at provider endpoint | Integration test against sandbox |
| Provider declines transaction | Decline handling logic and order state | Stub/mock server; sandbox for supported cases |
| Provider returns 429/503 or times out | Retry, backoff, idempotency, and final state | Service virtualization/mock server; controlled fault tests |
| Provider changes schema breaking consumer | Contract compatibility | Consumer/provider contract verification and sandbox regression |
| Callbacks arrive late or duplicated | Idempotency and event handling | Stateful virtualization; selected sandbox integration tests if supported |

The more severe the risk and the more it depends on external implementation behavior, the more evidence is needed from real dependencies or provider sandboxes. Hard-to-reproduce conditions can be tested with simulation models, provided assumptions are documented and cross-checked with contracts or real systems whenever possible.

## 7. When to prefer real dependencies

Choose real dependencies or sandboxes when the test question depends on their actual behavior. Typical cases:

- **Database behavior:** SQL dialects, constraints, transaction isolation, locking, migrations, indexes, or query semantics.
- **Protocol compatibility:** TLS, certificates, OAuth flows, HTTP headers, gRPC metadata, serialization, and version negotiation.
- **Identity integration:** issuer, audience, key discovery, token signatures, refresh flows, and role mapping.
- **Messaging behavior:** broker acknowledgements, delivery guarantees, partitions, ordering, redelivery, and consumer groups.
- **Live provider contracts:** requests accepted by the sandbox, verified callbacks, transaction codes, and provider statuses processed.
- **Critical end-to-end flows:** multiple services actually collaborating across key boundaries.

Before using a real dependency, confirm a safe environment, test accounts, isolated data, quotas, timeouts, cleanup, and supporting owners exist. If a dependency only exposes a production endpoint, do not automatically route write tests to production. Separate procedures for read-only smoke checks or safe synthetic operations are needed if permitted by the organization.

## 8. When to prefer simulation

Simulation is appropriate when the goal is controlling a branch of behavior or creating conditions hard to control with real dependencies:

- Need to verify many error codes, schema-invalid responses, or boundary data.
- Need to simulate timeouts, connection resets, `Retry-After`, rate limits, or delayed responses.
- The dependency has high cost, strict quotas, or heavy startup time.
- The provider sandbox does not support rare states such as declines, duplicate callbacks, or partial failures.
- Tests must run offline or in developer environments lacking provider access.
- Need to isolate a component to tell whether a bug belongs to its logic or an external system.
- Tests must repeat with deterministic results to investigate regressions.

Choose the right simulation level. If only a service branch needs checking, a stub may suffice. If an HTTP client needs checking, use a mock server so requests traverse the network stack. If multi-step state transitions are needed, use service virtualization. Do not build an elaborate simulation system when a simple test double answers the question.

## 9. Do not use simulation to substitute un-simulatable evidence

Certain properties must be verified on real implementations:

- Database query plans, transaction isolation, and locking.
- Actual broker delivery semantics, partitioning, and redelivery.
- TLS handshakes, certificate chains, and trust stores of real endpoints.
- DNS, proxies, routing, firewalls, ingress, and service meshes.
- Provider-operated authentication/authorization flows.
- Real vendor quotas, rate limits, timeouts, and response behavior.
- End-to-end interactions across deployed service versions.

Mocks can simulate similar responses without proving underlying mechanisms work. For instance, a stub returning `403` can verify the UI displays an error banner on 403; it does not verify that the identity provider actually issues tokens with the right scopes or that the API gateway enforces policies properly.

## 10. Do not use real dependencies for every case

Calling real dependencies for every test can create a suite that is hard to operate:

- Every test depends on network, service, and external data state.
- Rare failures are hard to reproduce or impossible to trigger repeatably on demand.
- Quotas, costs, and rate limits can be consumed rapidly.
- Parallel tests contend over tenants, accounts, queues, transactions, or resources.
- A single provider outage can fail huge numbers of tests despite unchanged code.
- Debugging is difficult because failures span multiple systems without shared log access.
- Cleanup and state reset become complex.

Keep real tests where they yield valuable evidence. Everything else can be tested with test doubles or simulated services, as long as evidence limits are clearly recorded.

## 11. Combining real and simulated dependencies in the same suite

A suite can use multiple dependency types for the same feature. For example, for an ordering service:

```text
OrderService unit suite
  PaymentGateway -> stub/mock
  InventoryRepository -> fake

Payment adapter suite
  Payment HTTP client -> contract-backed mock server

Order integration suite
  PostgreSQL -> real database in container
  Message broker -> real broker in container
  Payment provider -> mock server for controlled responses

Provider integration smoke suite
  Payment provider -> real sandbox
  Identity provider -> test tenant

End-to-end release suite
  Critical services -> production-like test deployment
  External providers -> approved sandbox or integration endpoints
```

Suites should be named and reported by integration level. Never lump all results under one "integration passed" label if part of it ran only with stubs. Every test result should indicate which dependency implementation or profile was used, at least in run metadata.

## 12. Allocating tests across feedback loops

Execution frequency should reflect runtime, cost, and evidence value:

| Trigger | Suitable test group | Typical dependencies |
|---|---|---|
| Every code edit / local | Fast unit and component tests | Test doubles, fakes, local mock servers |
| Every pull request | Unit, contract, selective integration | Database/broker containers, mock servers, contract verification |
| Main branch / nightly | Broader regression and sandbox smoke | Isolated real test dependencies, provider sandboxes, service virtualization |
| Pre-release | Targeted E2E, provider integration, and resilience | Real/sandbox dependencies at critical boundaries, simulation for rare faults |
| Scheduled or after provider change | Compatibility, contract, and integration regression | Real sandbox/provider and latest contract artifacts |

This is an organizational suggestion, not a mandatory schedule. One project may run fast integration tests on every pull request if infrastructure is stable; another may schedule sandbox tests periodically due to quota limits. Optimize total feedback time while retaining evidence for release risks.

## 13. Evaluating fidelity and maintaining simulation models

Simulation is only valuable when the model reflects the portion of the contract tests rely on. When contracts change, mock servers or fakes can become stale and keep letting tests pass falsely.

Evaluate models across these dimensions:

1. **Schema:** do required/optional fields, data types, formats, encodings, and validation match the contract?
2. **Protocol:** are methods, paths, status codes, headers, metadata, and content types accurate?
3. **State:** are pre/post states, idempotency, ordering, and callbacks modeled?
4. **Error behavior:** are timeouts, retries, 4xx/5xx, rate limits, and auth errors in scope?
5. **Version:** which contract version does the mapping or fake simulate?
6. **Verification:** are there contract tests or integration tests cross-checking against the real implementation?
7. **Ownership:** who updates the model when the provider changes and who approves changes?

Version mock scenarios or contract artifacts. If a mock server is shared across multiple modules, contract updates require review from consumer/provider owners. Never modify shared response mappings mid-run; create a new version or namespace so results remain reproducible.

## 14. Controlling state and side effects

Both real dependencies and simulation models hold state. One test can mutate state such that a later test observes different results.

- Use dedicated tenants, databases/schemas, queues/topics, or buckets per run/worker if tests write data.
- For provider sandboxes, use distinct references or idempotency keys per test attempt.
- Reset mock server mappings and state before each scenario or spin up dedicated instances.
- Set bounded timeouts and retry caps; avoid hanging workers indefinitely when dependencies fail to respond.
- Record correlation IDs to link requests, responses, events, and records.
- Clean up test-created resources, even when assertions fail or pipelines are canceled.
- Never send emails, SMS, transactions, or webhooks to real external systems outside authorized scope.
- Never put real credentials, tokens, cookies, or personal data into fixtures, mappings, or reports.

If a sandbox resource cannot be cleaned up, record its owner, status, and expiration window; do not assume sandboxes auto-purge all data after every run.

## 15. Readiness and fallback when dependencies are unavailable

When tests require real dependencies, the runner must verify endpoints, credentials, health/readiness, and quotas before sending requests. If a dependency is unavailable, classify it properly as a setup failure or blocked per convention; never silently swap to a mock and report real integration tests as passed.

Principles:

1. Verify environment profile and hostname allowlist before connecting.
2. Wait for readiness using polling with a bounded timeout.
3. Check build/version or provider environment if a supporting endpoint exists.
4. Verify credentials and permissions without logging secrets.
5. Check quotas/rate limits and required test resources.
6. When a dependency fails, save sanitized logs/responses and mark the blocked test scope.
7. Run independent double-based tests if they do not depend on the broken dependency, reporting results separately.

Falling back to a simulation model can help developers keep testing logic, but it does not substitute for the integration suite's results. Document explicitly which run used real dependencies and which used simulated dependencies so readers do not misjudge coverage.

## 16. Cost and operational efficiency

Compare total cost rather than just single-test execution time:

- Dependency startup and data preparation time.
- Test execution time and provider wait time.
- Sandbox costs, request quotas, compute, and storage.
- Effort to maintain mock mappings, contracts, and test doubles.
- Time spent investigating false positives and environment failures.
- Cleanup, reset, and orphan resource remediation costs.

A mock server can make tests run faster but requires contract maintenance effort. A sandbox test may run slower yet catch auth or schema errors mocks cannot catch. A good decision balances total cost against the value of risks uncovered, rather than picking whichever option runs fastest.

## 17. Dependency decision record template

To keep decisions from being lost when test authors or owners change, record the rationale in the test plan or suite documentation.

```yaml
suite: "payment-adapter-regression"
test_goal: "Verify payment request contract and error mapping"
dependency:
  name: "payment-provider"
  mode: "mock-server"
  contract_version: "payments-v2.4"
  scenario_set: "payment-errors-2026-12"
reason:
  - "Need deterministic 429, 503 and timeout scenarios"
  - "Provider sandbox does not expose all required error cases"
real_dependency_coverage:
  suite: "payment-sandbox-smoke"
  frequency: "nightly-and-before-release"
limitations:
  - "Does not verify provider TLS or live authentication"
owner: "payments-platform-team"
```

This is an illustrative example. Do not record secrets, tokens, or sensitive endpoints. Suite names, contract versions, scenario sets, owners, and frequencies should reflect actual project configuration. When decisions change, update the rationale, evidence scope, and related tests.

## 18. End-to-end example: choices for an order suite

Suppose an order suite depends on PostgreSQL, Redis, an inventory service, a payment provider, and an email service. The goals are fast pull-request feedback, detecting integration bugs before release, and reproducing rare failures.

1. **`OrderService` business rules:** use stubs for payment and inventory to test accepted, rejected, out-of-stock, and timeout; these cases run fast on every pull request.
2. **Repositories:** use real PostgreSQL in a container to verify queries, unique constraints, transactions, and migrations.
3. **Cache and broker:** use real Redis/broker when tests verify their semantics; use fakes when simply checking how the service reacts to a known cache value or event.
4. **Inventory API:** use a contract-backed mock server for boundary responses and errors; contract verification runs when schemas change.
5. **Payment provider:** use a mock server for 4xx/5xx, timeouts, delayed callbacks, and duplicates; run sandbox smoke tests to verify auth, endpoints, and real requests.
6. **Email:** use an email sink or mock server to verify content and triggers without emailing real recipients; test provider integration separately only if required.
7. **End-to-end:** run selected critical flows on an integration test environment using real/sandbox dependencies at chosen boundaries.
8. **Reporting:** record test goal, dependency mode, contract/scenario version, build, run ID, and evidence limitations.

With this setup, pull requests get fast feedback from unit/component/contract tests. Nightly and pre-release runs supply additional evidence from sandboxes and integration environments. When the sandbox is unavailable, integration results are marked blocked; stubbed unit tests can still run but are not counted as integration coverage.

## 19. Anti-patterns to avoid

- **Choosing dependencies out of habit:** using mocks or real services without stating the test question to answer.
- **Using one dependency mode across all layers:** overly heavy unit tests or integration tests lacking real evidence.
- **Using only mocks while calling results end-to-end:** exaggerating evidence scope.
- **Using only real dependencies:** hard-to-reproduce tests, burned quotas, and exposure to out-of-scope outages.
- **Using fakes for engine-specific behavior:** fake repositories do not verify real transactions or SQL.
- **Using sandboxes to trigger unsupported rare errors:** tests rely on capabilities the sandbox does not provide.
- **Mocks disconnected from contracts:** tests pass against old schemas after consumer/provider changed.
- **Silent fallback from real to mock:** reports mislead readers into thinking real integration tests passed.
- **Sharing state across tests:** mappings, payment references, or queues from earlier tests affect later tests.
- **Omitting documented limitations:** reviewers cannot tell what remains unverified.
- **Not rerunning real tests after dependency changes:** simulation models drift further from implementations.

## 20. Decision checklist for a test suite

**Objectives and risks**

- [ ] Each test group states the question and risk to mitigate.
- [ ] Identified which properties must be verified on real implementations.
- [ ] Identified which scenarios need simulation control.
- [ ] Expected results and contract/spec sources are clear.

**Dependency choices**

- [ ] Chose test doubles for logic needing fast feedback and deterministic outcomes.
- [ ] Chose mock servers/service virtualization when checking protocol boundaries or rare failures.
- [ ] Chose real databases/brokers/services when verifying implementation behavior.
- [ ] Chose sandboxes when verifying provider integration over test endpoints.
- [ ] Documented evidence limitations for each choice.

**Suite operations**

- [ ] Real dependencies have readiness checks, credentials, quotas, and safe namespaces.
- [ ] Simulation models are versioned and reconciled against contracts.
- [ ] State, data, and resources are isolated per run/worker.
- [ ] Timeouts, retries, cleanup, and fallbacks are defined.
- [ ] No silent fallbacks or accidental production calls occur.
- [ ] Reports record dependency mode, version, scenario, and run metadata.
- [ ] Real integration tests run at a frequency appropriate for release risk.

Choosing real versus simulated dependencies must stem from each test group's objective. Use real dependencies to verify properties only real implementations can prove; use test doubles and simulated services to verify logic, protocols, and hard-to-reproduce scenarios under controlled conditions. Combining them by layer, versioning contracts, isolating state, and explicitly stating evidence limits ensures suites provide both fast feedback and detection of critical integration risks in CI/CD.
