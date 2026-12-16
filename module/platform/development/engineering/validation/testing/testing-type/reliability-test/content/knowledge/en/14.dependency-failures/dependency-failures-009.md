# Distinguishing Real Dependency Failures from Contract-Mismatch Simulation Failures

## Learning Objectives

After this lesson, learners can:

- Explain why test doubles can generate false failures or mask reliability bugs in real dependencies.
- Define a dependency contract covering protocols, schemas, success/failure semantics, timeouts, retries, ordering, and consistency.
- Distinguish mocks, stubs, fakes, simulators, sandboxes, and real dependencies; select the fidelity level suited to test objectives.
- Cross-check test double behavior against actual providers using contract tests and operational evidence.
- Design fault simulations reflecting accurate failure modes, failure timing, and observable outcomes.
- Recognize common discrepancies such as wrong response codes, fake timeouts, inaccurate retries, missing idempotency, or incompatible message acknowledgments.
- Build a test matrix to separate defects in the service-under-test, real dependency issues, and harness/simulation errors.
- Verify SLIs/SLOs, data, and recoverability using traceable evidence sources.

## 1. Why Distinguish Real Dependency Failures from Simulation Failures

A service often depends on databases, caches, message brokers, identity providers, payment providers, DNS, object storage, or internal APIs. During testing, these dependencies may be replaced by mocks, stubs, fake servers, or simulators for fast, repeatable runs. This works well, provided test doubles faithfully reflect the contract the service relies on.

If a simulation returns errors diverging from the contract, tests can fail even when the service handles real providers properly. Conversely, overly simplistic simulations can let tests pass while production fails due to timeouts, connection resets, retry semantics, eventual consistency, rate limits, or unexpected response bodies.

For example, a real payment provider may return `202 Accepted` with status `PENDING` and later send a confirmation webhook. A mock returning `200 OK` with `SUCCESS` immediately skips pending states, delayed webhooks, and duplicate callbacks. Passing tests against that mock does not prove the service handles the real contract.

In reliability testing, the goal is not eliminating test doubles. The goal is knowing precisely what is simulated, what is verified against real providers, and what limitations remain. When a test fails, determine whether it reflects:

1. A defect in the service-under-test.
2. Real failure behavior of the dependency.
3. A test double violating the contract.
4. A test harness or environment emitting false signals.
5. Divergence between documented contracts and deployed provider behavior.

Never assume every failure appearing only with mocks is a mock bug. A service may rely on behavior unguaranteed by contract; against real providers, that gap becomes a product defect requiring a fix.

## 2. What Does a Dependency Contract Include?

A contract is the set of rules shared by consumer and provider. Contracts extend beyond URLs or JSON shapes. For reliability, include interaction semantics and error behaviors.

### 2.1 Protocol and Data Structure

- HTTP methods, paths, headers, content types, and status codes.
- JSON/XML schemas, required fields, data types, enums, and versions.
- gRPC services, methods, protobuf fields, status codes, and metadata.
- Message schemas, keys, headers, partitions, ordering, and serialization.
- Database schemas, constraints, isolation levels, and transaction behavior.
- TLS, certificates, authentication, authorization, and credential rotation.

### 2.2 Outcome Semantics

- When the provider considers a request accepted, committed, or completed.
- Whether responses are synchronous or merely acknowledge job intake.
- Whether an error response guarantees no side effects occurred.
- Whether timeouts can occur after the provider has committed.
- Whether consumers can receive callbacks/webhooks multiple times.
- Within what bounds messages may be redelivered or reordered.
- Whether read-after-write is immediately consistent or converges after lag.

### 2.3 Timing and Load Semantics

- Connect timeouts, request timeouts, and overall deadlines.
- Retryable/non-retryable errors and retry budgets.
- Rate limits, quotas, burst allowances, and `Retry-After`.
- Connection keep-alive, pool reuse, idle timeouts, and connection resets.
- Backpressure, queue capacities, visibility timeouts, and leases.
- Latency distributions, maintenance windows, and failover durations.

### 2.4 Correctness and Recovery Semantics

- Idempotency keys and deduplication record retention windows.
- Transaction boundaries and commit acknowledgments.
- Ordering by key, partition, or aggregate.
- Replay, duplicate delivery, compensation, and reconciliation.
- Recovery points, watermarks, versions, and consistency boundaries.
- Whether error responses carry correlation IDs or queryable status.

Contracts must come from authoritative sources: API specifications, schema registries, provider documentation, service owners, or maintained contract tests. Never infer semantics from a single response observed incidentally in one run.

## 3. Distinguishing Types of Test Doubles

The terms mock/stub/fake are sometimes used interchangeably. What matters is documenting what the test double does and which contract aspects it models.

| Type | Characteristics | Appropriate When | Key Limitations |
| --- | --- | --- | --- |
| Stub | Returns predefined results for calls | Testing simple branches and input/output | Does not model full state, timing, or failure semantics. |
| Mock | Asserts expectations on calls, parameters, or call order | Checking whether service calls dependency properly | Overly strict expectations couple tests to implementation. |
| Fake | Lightweight stateful implementation, e.g., in-memory repository | Testing logic and workflows with controlled state | May differ from real provider transactions, locking, persistence, and concurrency. |
| Simulator | Models behaviors, load, or failure modes | Running scenarios with controllable timing/load | Trustworthy only within the verified model scope. |
| Protocol-compatible test server | Speaks identical protocol and schema as provider | Repeatable contract/integration tests | May omit operational nuances or provider-specific semantics. |
| Sandbox | Provider-hosted environment closely matching real contracts | Verifying authentication, schemas, and provider workflows | Often differs from production in quotas, latency, data volume, and failure behavior. |
| Real dependency | Connects to actual provider/service | End-to-end, compatibility, performance, and resilience validation | Cost, variability, data sensitivity, and controllability may be limited. |

No single test double fits every test. Unit tests may use stubs; integration tests need fake databases or real containers; contract tests validate schemas/semantics; resilience tests may require real dependencies in isolated environments or calibrated simulators.

## 4. Failure Fidelity: Simulations Must Match Error Types and Semantics

A fault simulation is valuable only when it creates conditions equivalent to the failure mode the service must withstand. Returning HTTP 500 does not simulate every dependency incident.

Distinct failure modes:

- **Connect failure:** TCP/TLS connection cannot be established; provider likely never received the request.
- **Connection reset:** connection closes unexpectedly; request may have reached the provider.
- **Read timeout:** client receives no response within deadline; provider may have completed processing.
- **HTTP/gRPC error response:** provider intentionally returns a status and body per contract.
- **Slow response:** provider responds slowly yet ultimately succeeds.
- **Partial response/stream interruption:** part of the payload is sent before the connection drops.
- **Rate limit/quota:** provider rejects due to time-window or consumer limits.
- **Unavailable/failover:** endpoint becomes unavailable temporarily before recovering.
- **Stale/inconsistent read:** provider returns outdated data or un-converged state per consistency model.
- **Duplicate/out-of-order event:** callbacks/messages redeliver or arrive outside guaranteed order.

For instance, HTTP 500 is typically a complete response. A read timeout is an undetermined outcome: the provider may have committed side effects while the client missed the response. Substituting HTTP 500 for read timeouts fails to exercise unknown-outcome handling and idempotency.

### 4.1 Classifying by Whether the Provider Received the Request

When simulating failures, distinguish whether errors occur before or after the provider receives and processes the request:

| Failure Timing | Possible State | Consumer Behavior to Verify |
| --- | --- | --- |
| Before connection | Provider has not received request | Retry may be safe if permitted by policy. |
| After sending partial request | Provider may receive partial input or reject | Do not assume request went unprocessed. |
| After provider receipt, before commit | Outcome may not be durable | Retry per contract and idempotency. |
| After commit, before response | Side effect occurred; client unaware | Query by operation ID/idempotency key before retrying. |
| After response, before local persistence | Provider succeeded; consumer hasn't saved result | Recovery/reconciliation must restore local state. |
| After publish, before acknowledgment | Message may redeliver | Deduplication and idempotent handlers. |

Simulators must allow injecting faults at the right window. Configuring only "return 500" cannot test these states.

## 5. Contract Testing and Compatibility Verification

Contract tests verify that consumer and provider agree on communication structure and semantics. Contracts can be checked from the consumer side (consumer-driven contracts), provider side (provider verification), or via schema/protocol conformance.

### 5.1 Consumer-Driven Contracts

Consumers declare the requests/responses or events they actually depend on. Providers verify implementations satisfy those contracts. This avoids assuming consumers use every API field while catching breaking behavioral shifts.

Contracts should include key error scenarios:

- Status codes and error bodies.
- Nullable/absent fields and new enum values.
- Timeout/retry semantics where expressible.
- Duplicate events or callbacks.
- Version/schema compatibility.
- Idempotency and operation status lookups.

Do not test only happy paths. A provider may stay compatible on success responses while breaking compatibility on rate limits, pending states, or error mappings.

### 5.2 Provider Verification

Providers run contract suites confirming live APIs/events meet registered consumer contracts. Verify contracts across versions and deployment environments. If a provider alters status codes or schemas, pipelines should pinpoint which consumers risk breaking.

### 5.3 Schema Compatibility Does Not Guarantee Semantic Compatibility

Two responses can share identical JSON schemas while carrying different semantics. For example, `status` remains a string, yet the provider adds `REVIEW_PENDING`. Consumers using closed enums may break on the new value. Or `200` remains schema-valid yet shifts meaning from "completed" to "accepted."

Contract tests must check critical values and semantics, not merely JSON shape.

## 6. Comparing Simulations Against Real Dependencies

A cross-check procedure can include:

1. Lock in the provider contract and version.
2. Select representative requests/responses covering success, error, pending, retry, and edge cases.
3. Run the same contract suite against both test double and sandbox/real provider.
4. Normalize variable fields like IDs, timestamps, and correlation tokens.
5. Compare statuses, schemas, state transitions, timing envelopes, and side effects.
6. Document intentional differences and unexplained discrepancies.
7. Update test doubles or fix consumers per the authoritative contract.
8. Re-run reliability tests with required failure modes.

Do not compare byte-for-byte if responses include random fields or timestamps. Compare semantic fields, invariants, and state transitions. For timing, compare distributions and defined bounds rather than demanding identical latencies across environments.

### 6.1 Test Double Drift

Test doubles gradually drift from providers as APIs evolve. Causes include:

- New schemas not updated.
- Error mappings in mocks reflecting outdated assumptions.
- Mocks returning instant responses, skipping async/pending states.
- Omitting rate limits, `Retry-After`, or quota resets.
- Omitting duplicate callbacks, eventual consistency, or connection resets.
- Fake databases lacking real database constraints/isolation.
- Simulators assuming latency or failure distributions no longer representative.

Curb drift via automated contract verification, schema version pinning, periodic sandbox tests, and clear test-double ownership. Whenever provider contracts change, review consumers and test doubles together.

## 7. HTTP/API Dependencies: Common Simulation Discrepancies

### 7.1 Status Codes and Error Bodies

Test doubles must return semantically accurate statuses and bodies. Commonly overlooked distinctions:

- `400` (invalid request) differs from `409` (conflict).
- `401` (unauthenticated) differs from `403` (authenticated but unauthorized).
- `404` (not found) does not necessarily match policy-hidden resources.
- `409` conflict may require re-reading state before retrying.
- `429` requires quota/rate-limit semantics and possibly `Retry-After`.
- `503` signals temporary service unavailability.
- `202` confirms accepted only, not business completion.

If mocks return `500` for every error, consumers cannot verify retry policies or per-error handling.

### 7.2 Headers, Authentication, and TLS

Real providers may enforce version headers, idempotency keys, correlation IDs, authorization scopes, or certificates. Mocks ignoring these checks can let tests pass while production requests get rejected.

Contract tests should verify required headers, credential scopes, and behavior on token expiry/rotation. Never store real tokens in fixtures or logs; use properly managed test secrets.

### 7.3 Timeouts and Connection Behavior

Mock HTTP servers returning instantaneously cannot test:

- Connect timeouts vs. read timeouts.
- Keep-alive and idle connection expiry.
- Connection resets after requests are sent.
- Slow headers or slow bodies.
- Partial responses/stream interruptions.
- Client cancellation and deadline propagation.

Testing these scenarios requires fault proxies, network shaping, time-controllable servers, or delay-capable dependency sandboxes. Isolate whether faults occur at the client, network, or provider to interpret results accurately.

## 8. Database Dependencies: Fakes/In-Memory vs. Real Databases

In-memory fakes work well for business logic yet cannot fully replicate production databases.

Differences impacting reliability:

- Transaction isolation and visibility.
- Locking, deadlocks, and lock timeouts.
- Unique constraints, foreign keys, and deferred constraints.
- Query planners, indexes, and execution plans.
- Replication lag and failover.
- Durability, WAL/binlog, and commit semantics.
- Connection pools, network resets, and prepared statements.
- Timezones, collations, numeric precision, and null behavior.

A fake repository may permit two transactions to update a record concurrently where a real database locks or throws a conflict. Logic tests remain helpful, yet transaction and concurrency behavior requires integration tests against matching database engines/versions.

### 8.1 Verifying Database Contracts

Select tests verifying:

- Migrations run on real schemas and can resume.
- Constraints reject invalid data.
- Transaction rollbacks/commits match expectations.
- Lock waits/deadlocks are handled properly.
- Read-after-write and replica consistency obey contracts.
- Connection drops before/after commit yield classified outcomes.
- Backups/restores preserve data and transaction boundaries.

Never use fake databases to draw conclusions about RTO/RPO or durability of production engines.

## 9. Message Broker Dependencies: Semantics Matter More Than API Shape

Two brokers may expose similar publish/consume APIs while differing in delivery guarantees, ordering, acknowledgments, visibility timeouts, retention, and consumer rebalancing.

Test doubles must mirror the guarantees consumers rely on:

- At-most-once, at-least-once, or other broker-specific semantics.
- Ordering globally, per partition, or per key.
- Ack before/after commit and redelivery on consumer crashes.
- Offset commits and rebalance behavior.
- Visibility timeouts and lease extensions.
- Retention, compaction, and message expiry.
- DLQs, retry topics, and backoff.
- Transactional publishing or outbox integration.

Simple in-memory queues usually fail to simulate rebalances, duplicate deliveries, or post-restart persistence. Use them for unit-testing logic, then add integration/reliability tests against compatible brokers.

## 10. Payment/Identity/Cloud Providers: Sandbox vs. Production Differences

Sandboxes let teams test workflows without real side effects, yet carry typical limitations:

- Lower or steadier latency than production.
- Quotas/rate limits differing from production.
- Incomplete simulation of outages, network partitions, or maintenance.
- Callbacks/webhooks dispatched on simplified schedules.
- Small data volumes and low concurrency.
- Certain error states triggerable only via test cards or special fixtures.
- Credentials, certificates, and permissions differing from production.

Never treat sandbox passes as proof of production load resilience. Document what sandboxes verified vs. what requires testing in production-like environments or against real providers.

For payments, test pending, success, decline, duplicate webhooks, delayed webhooks, timeouts after authorization/capture, and status lookups via provider references. For identity providers, test token expiry, key rotation, JWKS caching, clock skew, rate limits, and discovery endpoint outages. For cloud APIs, test quotas, throttling, eventual consistency, and resource state transitions.

## 11. Designing Simulators/Fault Proxies with Explicit Contracts

A useful simulator should be declaratively configured rather than hiding behavior in code. Each fault profile can specify:

- Target dependency/endpoint.
- Fault type: connect failure, delay, reset, status code, malformed response, duplicate callback, or stale read.
- Application rate and timing distribution.
- Injection point: pre-receipt, post-receipt, post-commit, or pre-response.
- Duration and auto-clear conditions.
- Request filters/correlation IDs to scope impact.
- Expected observations and guardrails.
- Contract/schema version being simulated.

Illustrative configuration example:

```yaml
profile: payment-read-timeout-after-commit
contractVersion: v3
target: payment-authorize
fault:
  type: response_delay_then_reset
  injectionPoint: after-provider-commit
  probability: 0.05
  delay: 3s
scope:
  testRunId: reliability-run-042
limits:
  maxAffectedRequests: 100
  duration: 2m
expected:
  operationOutcome: queryable-by-idempotency-key
  duplicateCharge: 0
```

This is a conceptual example, not a standard schema for any specific tool. Simulators must publish per-fault semantics and undergo dedicated testing. If `after-provider-commit` merely delays a response without persisting state, it fails to simulate post-commit unknown outcomes.

### 11.1 Simulators Must Maintain State and History

For stateful dependencies, persist operation state, idempotency keys, emitted events, and dispatched callbacks. Time control may be required to test TTLs, `Retry-After`, or webhook delays. Isolate state per test run so runs do not interfere with one another.

### 11.2 Never Simulate Every Failure with One Exception

A generic `IOException` cannot distinguish DNS failures, connection refused, resets, timeouts, or TLS handshake errors. Consumers may handle each differently. Wherever contracts or resilience policies distinguish them, simulators must too.

## 12. Classifying Failure Sources When Tests Fail

When tests fail, apply a consistent investigation procedure:

1. Identify which assertion failed and which contract was under test.
2. Collect test run ID, seed, service build, dependency version, and simulator profile.
3. Cross-reference requests/responses or messages on both sides where available.
4. Check whether the real provider/sandbox complied with the contract at that time.
5. Check whether the simulator injected the exact failure point, timing, and side effects.
6. Verify whether the service-under-test handled documented semantics accurately.
7. Separate observed facts, hypotheses, and unknowns.
8. Create a regression scenario once root cause is identified.

### 12.1 Triage Matrix

| Evidence | Likely Classification | Next Action |
| --- | --- | --- |
| Real provider returns out-of-contract status/schema | Real dependency or provider regression | Archive response, provider version/time; check docs and notify owner/provider. |
| Real provider matches contract; mock differs | Test double drift | Fix simulator/contract fixture and rerun. |
| Both mock and provider match contract; service mishandles | Service-under-test defect | Fix consumer and add regression test. |
| Fails only on runner; requests never reach provider | Harness/network/environment | Check DNS, proxies, resources, and load generator. |
| Timeout occurs post-commit yet test expects unprocessed | Wrong contract/test semantics or consumer bug | Verify operation lookup and idempotency. |
| Sandbox passes yet production has different quotas/latency | Unrepresentative environment | Add test profiles and document applicability limits. |
| No trace/correlation ID to cross-check | Insufficient evidence | Record `inconclusive`, add observability, and rerun. |

Do not force a single root cause when multiple factors contribute. For instance, if the simulator misconfigured timeouts while the consumer also lacked unknown-outcome handling, log both issues separately.

## 13. Example: Payment Provider Timing Out After Receiving Transaction

Suppose an order service calls a payment provider to authorize payment. The provider contract states:

- Requests include a unique idempotency key per logical authorization.
- `200` with `AUTHORIZED` means the provider authorized funds.
- `202` with `PENDING` means the provider accepted and is processing.
- `429` may include `Retry-After`.
- Client timeouts do not prove the provider left the request unprocessed.
- Consumers can query status by idempotency key or provider reference.
- Webhooks may redeliver and require deduplication.

### 13.1 Contract-Mismatched Mock

The existing mock exhibits only two behaviors:

- Immediately returns `200 AUTHORIZED`.
- Immediately returns `500 FAILED`.

The mock lacks `PENDING`, `429`, post-commit timeouts, and duplicate webhooks. Passing tests fail to prove the order service handles real provider states.

### 13.2 Designing a Better Scenario

Build a stateful simulator:

1. Accept authorize requests and persist operations by idempotency key.
2. For a subset of requests, commit `AUTHORIZED` state.
3. Delay responses past the read timeout or reset connections.
4. Let consumers query status using the same idempotency key.
5. Dispatch a delayed webhook, then redeliver the same event ID.
6. Verify the order service never issues a second authorization and applies webhook side effects once.

Another scenario returns `202 PENDING`, transitions state to `AUTHORIZED`, and sends a callback. The consumer must maintain pending status rather than marking the order paid before receiving contract-defined completion evidence.

### 13.3 Evidence to Collect

- Request ID, order ID, idempotency key, and provider reference.
- Timestamps for send, provider receipt/commit, timeout, and webhook.
- Provider operation state and response/error codes.
- Order/payment state transitions in the database.
- Count of logical authorizations vs. actual side effects.
- Webhook delivery counts and deduplication records.
- Latency/error SLIs and reconciliation durations.

If a mock lacks durable provider state, tests cannot verify unknown outcomes. Upgrade the simulator or run integration tests against a sandbox supporting equivalent workflows.

## 14. Example: Fake Broker Failing to Model Redelivery

A unit-test fake queue deletes messages immediately inside `receive()`. A worker executes a database transaction and then calls `ack()`. If the worker crashes after committing yet before acking, the fake queue has already deleted the message, so no redelivery occurs. Tests pass even though the real broker guarantees at-least-once delivery and redelivers the message.

To test properly:

1. The fake must keep messages invisible/in-flight until ack or visibility timeout expiry.
2. When a worker crashes before ack, the message must become deliverable again.
3. A new worker receives the same message ID.
4. Inbox/idempotency logic must prevent duplicate side effects.
5. Tests reconcile database, outbox, and broker state.
6. Integration tests with a compatible broker confirm actual visibility/ack/rebalance behavior.

If a fake omits these semantics, it remains useful for simple business-logic tests yet unsuitable for proving consumer crash recovery.

## 15. Matching Test Layers to Reliability Questions

| Test Layer | Typical Dependencies | Questions Answerable | What Not to Conclude |
| --- | --- | --- | --- |
| Unit | Stubs/mocks/fakes | Mapping logic, retry decisions, state machines | Real providers match mock latency/failures. |
| Contract | Provider verification/schema fixtures | Do consumer/provider share declared protocols and semantics? | System survives outages or peak loads. |
| Integration | Containers, high-fidelity fakes, or sandboxes | Do transactions, protocols, persistence, acknowledgments work? | Production capacity or regional DR meets targets. |
| End-to-end | Multiple real/sandbox dependencies | Do critical journeys operate across services? | Every rare failure mode is covered. |
| Reliability/fault injection | Real dependencies in isolated env, fault proxies, calibrated simulators | Do timeouts, failover, overload, retries, recovery hold invariants? | Different environments behave identically if topology/capacity differs. |
| Production observability/game day | Production telemetry or approved experiments | What are real runtime behaviors and limits? | One run represents all loads and failure modes. |

Combine layers to balance feedback speed and fidelity. Do not invoke real providers in every unit test; nor rely solely on mocks to prove dependency resilience.

## 16. Verifying SLIs/SLOs and Test Double Credibility

Test doubles skew measurements. If a mock replies in 1 ms while the real provider's p99 is 400 ms, end-to-end latency tests will look overly optimistic. If a simulator injects a fixed 2-second delay, it may miss provider tail distributions or bursts.

To use simulators for performance/reliability:

- Document sources of latency distributions and failure rates.
- Calibrate against telemetry or contract/provider sandboxes whenever possible.
- Model load-failure correlation if grounded in evidence.
- Isolate simulator overhead from service-under-test processing time.
- Verify generators/simulators do not become bottlenecks themselves.
- Record versions and profiles for reproducibility.
- Explicitly bound conclusions to the verified model scope.

A simulator producing accurate status codes with unrepresentative latencies remains useful for functional resilience tests, yet insufficient for capacity conclusions. State test goals explicitly to prevent over-extrapolating profiles.

## 17. Pre-Acceptance Checklist

- [ ] Dependency contracts are versioned and sourced from authorities.
- [ ] Protocols, schemas, and error semantics are documented.
- [ ] Timeouts, retries, rate limits, idempotency, and ordering are specified.
- [ ] Test doubles are explicitly classified: stub, mock, fake, simulator, or sandbox.
- [ ] Failure profiles specify fault types and timing relative to receive/commit/response.
- [ ] Contract tests cover happy paths alongside critical error/pending/retry cases.
- [ ] Provider verification or sandbox tests guard against test double drift.
- [ ] Database/broker fakes are not used to claim unmodeled semantics.
- [ ] Tests emit correlation IDs, request/message IDs, and sufficient artifacts for reconciliation.
- [ ] Timeouts/unknown outcomes are distinguished from guaranteed-unprocessed failures.
- [ ] Duplicates, missing items, ordering, and business invariants are verified.
- [ ] SLI/SLO and latency claims rely strictly on profiles with matching fidelity.
- [ ] Failures are triaged into service, dependency, simulator, harness, or inconclusive.
- [ ] Environmental limits and unverified areas are documented in reports.

## Conclusion

A dependency failure test is trustworthy only when test doubles accurately mirror the contracts and failure semantics consumers face in reality. Specify protocols, state transitions, timeouts, retries, idempotency, ordering, and consistency; validate simulators with contract tests and cross-check periodically against sandboxes or real providers. When tests fail, gather two-sided evidence to separate service defects, dependency behavior, simulation gaps, and harness issues. Assert reliability, SLIs/SLOs, or recovery conclusions strictly within verified fidelity bounds; when evidence is missing, mark findings insufficient rather than dismissing them as false failures.
