# Interpreting test failures

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, tests verify that application events are published, routed, handled, and recovered according to inter-module contracts. When a test fails, the red failure line only tells you an expected condition was not met. It does not by itself tell you whether the root cause lies in business logic, Spring configuration, transactions, asynchronous execution, the database, the broker, or the test itself.

**Interpreting test failures** is the process of moving from a failure signal to an evidence-backed hypothesis, pinpointing the problematic boundary, and picking the next diagnostic check. The goal is understanding what the test proves, what actually happened, where the two diverge, and what evidence distinguishes candidate causes.

A sound investigation starts from the first failure, reads the assertion alongside the stack trace, reconstructs the test timeline, and inspects the right dependency scope. Never tweak assertions or raise timeouts just to make a test green before understanding what behavior changed.

## 1. What does a test failure actually tell you?

Test failures can originate from several kinds of signals:

- **Assertion failure:** the actual result differs from the expected result.
- **Exception:** the test or code under test threw an unexpected error.
- **Timeout:** a condition was not met within the allowed time window.
- **Context/bootstrap failure:** Spring failed to build the ApplicationContext or a bean.
- **Infrastructure failure:** a database, broker, HTTP service, or container is unavailable.
- **Test discovery/execution failure:** the test was not discovered, was skipped, or did not execute as expected.
- **Flaky failure:** the same code and data yield different outcomes across runs.

Distinguish a test failure from a test error in how the test runner reports it. An assertion typically indicates a specific expectation was violated; an exception may abort the test before reaching assertions. However, the runner's label alone is not enough to identify the root cause. An assertion can fail due to an environment issue, while an exception can stem from a business logic bug.

For example, a test waiting for `InventoryReserved` times out. That only proves the event was not observed within the test window. It does not prove the publisher failed to emit the event: the listener might not be registered, the transaction might not have committed, the executor might be saturated, database writes might have failed, or the test might be waiting on the wrong condition.

## 2. Reading a failure in order

When a test fails, gather evidence systematically so you do not get distracted by secondary log noise:

1. Test name, class, module, and test runner.
2. The first failure chronologically, not just the last failure in the report.
3. Failure category: assertion, exception, timeout, bootstrap, or infrastructure.
4. Expected and actual values, if present.
5. Exception type, message, and nested root cause.
6. The first stack trace frame belonging to project code.
7. Logs and event timeline immediately preceding the failure.
8. Relevant database, queue, publication, or test fixture state.

Example assertion:

~~~text
org.opentest4j.AssertionFailedError:
expected: <COMPLETED>
 but was: <WAITING_FOR_PAYMENT>
    at OrderScenarioTests.paymentCapturedCompletesOrder(OrderScenarioTests.java:84)
~~~

What can be concluded immediately is that the test observed the saga in `WAITING_FOR_PAYMENT` at assertion time, whereas it expected `COMPLETED`. You cannot yet conclude the Payment listener failed to run. Check whether `PaymentCaptured` was emitted, whether the process manager received it, whether the next command was written to the outbox, and whether the test waited for the right terminal state.

Do not read only the bottom line of a stack trace. Framework frames reveal the path through Spring, JUnit, or the broker client; the first frame in application code usually indicates where the exception was thrown or the assertion failed.

## 3. Distinguishing expected, actual, and observation point

Every assertion has three parts to understand:

- **Expected:** the contract or state the test claims must happen.
- **Actual:** the value the test actually observed.
- **Observation point:** when and how the test read that value.

A business-wise valid expectation can still be checked too early. For instance, a listener runs asynchronously and the test queries the repository right after publishing the event. The actual value is stale because the consumer has not finished yet, not necessarily because the logic is broken.

Conversely, a test might wait too long and accidentally mask latency exceeding an SLO. Determine whether the timeout is a technical test cap or reflects a business requirement.

When an assertion fails, rephrase it as a concrete statement: "At time T, the test read state S, whereas behavior requires state E after condition C." That phrasing forces the investigation to check data, timeline, and trigger conditions together.

## 4. Finding the first failure and separating cascading errors

A test suite may display dozens of errors following one root cause. For example, a Spring context failing to start causes every test sharing that context to fail. Fixing downstream assertions one by one wastes time without resolving the underlying cause.

Locate the earliest failure in execution order:

- A context creation error can break all subsequent tests sharing that context.
- A database failing to start can cause widespread connection timeouts.
- A test failing to clean up a queue can feed stale messages into the next test.
- A failed migration can break repository tests due to an invalid schema.
- An exception in an event handler can cause multiple downstream assertions to time out together.

Group failures by shared root cause, exception type, context, or dependency. When multiple tests share the same initial error, investigate that common failure before reading remaining individual assertions.

However, do not assume every later error is merely a cascade. A single run can contain multiple independent failures. After fixing the root cause, re-run the relevant scope to see which failures remain.

## 5. Classifying root causes by boundary

A practical approach is mapping a failure to the boundary capable of producing it:

| Category | Common symptoms | Evidence to look for |
|---|---|---|
| Domain/application logic | Wrong business outcome or state transition | Inputs, before/after state, decision branches |
| Module wiring | Bean or listener not created/registered | ApplicationContext, component scan, module boundaries |
| Transaction | Wrong commit/rollback-dependent behavior | Transaction timeline, transaction manager, database state |
| Async execution | Timeouts or late results | Executor, threads, task queue, completion condition |
| Event publication | Missing or incomplete publications | Event ID, registry state, listener outcome |
| Broker/transport | Routing, ACK, redelivery, or serialization errors | Queue/topic, headers, broker logs, consumer logs |
| Test fixture/isolation | Stale data, test order dependency | Seed data, cleanup, namespaces, execution order |
| Infrastructure | Connection refused, resource unavailable | Health checks, endpoints, container logs, credentials |
| Test expectation | Assertion coupled to wrong implementation or timing | Contract, observation point, setup and assertions |

This classification guides investigation rather than acting as a rigid decision tree. A transaction bug can manifest as an async timeout; a fixture bug can cause a domain assertion to fail. Use evidence to narrow the scope.

## 6. Reading stack traces and root causes

Stack traces often wrap multiple exception layers. The outermost exception might be **ListenerExecutionFailedException**, while the inner cause is a constraint violation, conversion error, or business exception.

How to read them:

1. Start at the outermost exception to see which stage the framework reported failing.
2. Walk down the **Caused by** chain to the deepest meaningful cause.
3. Locate the first frame in application code.
4. Identify the input or message tied to that frame.
5. Correlate with logs sharing the same correlationId/eventId.

Example:

~~~text
ListenerExecutionFailedException: Listener method failed
Caused by: DataIntegrityViolationException
Caused by: SQLIntegrityConstraintViolationException:
duplicate key value violates unique constraint "uq_event_id"
    at InboxRepository.insert(InboxRepository.java:52)
    at InventoryEventHandler.handle(InventoryEventHandler.java:41)
~~~

This snippet indicates an inbox insert hit a duplicate key. It could be normal duplicate delivery where the repository lacks insert-if-absent handling, or the test might have reused an eventId unexpectedly. Inspect consumer scope, fixtures, and transaction semantics before touching the unique constraint.

Do not ignore the first exception in logs when a listener retries multiple times. The initial error can differ from the final error after retries or dead-lettering.

## 7. Interpreting Spring context initialization failures

If a test fails before the test method body runs, treat it as a bootstrap failure until proven otherwise. Common causes:

- A bean cannot be found or has multiple candidates.
- Configuration is only enabled under another profile.
- An external dependency is instantiated in the context without a test endpoint.
- The module bootstrap mode excludes a required dependency.
- A test double bean is missing or conflicts with a real bean.
- A circular dependency or invalid module dependency exists.
- A required property is missing or has the wrong type.

With **@ApplicationModuleTest**, check which package the test resides in and whether the bootstrap mode fits. **STANDALONE**, **DIRECT_DEPENDENCIES**, and **ALL_DEPENDENCIES** construct different context scopes. A test running under a narrower mode may lack a bean present in a broader mode; that does not automatically mean you should widen the mode. Determine whether that dependency belongs to the module contract under test or should be replaced with a test double.

Read the start of the context failure and the first relevant **Caused by**. Errors like "ApplicationContext failure threshold exceeded" on later tests are often just consequences of the initial startup failure.

## 8. Interpreting events not reaching listeners

When a test publishes an event yet the listener produces no outcome, reconstruct the chain:

1. Was the use case actually invoked?
2. Was the publisher called with the right event type and payload?
3. Within which transaction was the event published?
4. Was the listener registered by Spring in the test context?
5. Does the listener have filter conditions, profiles, or qualifiers?
6. Was the event emitted after commit or rolled back?
7. Does the listener execute asynchronously?
8. Did the listener throw an exception or enter retry?
9. Where and how long after is the test observing the outcome?

Do not use a mocked publisher to conclude that the real event bus dispatched an event. When testing listener registration, publish events through Spring's mechanism in a module test. When testing only handler logic, calling the application service directly is an appropriate unit test scope.

With Spring Modulith, check listener annotations, package/module placement, bootstrap configuration, and the listener type in use. Standard listeners, transactional listeners, and **@ApplicationModuleListener** have different semantics; never assume all listeners execute at the same time or on the same thread.

## 9. Interpreting transaction and AFTER_COMMIT failures

A test may fail because an event was emitted when the transaction had not yet committed, or because the test never committed the transaction so `AFTER_COMMIT` listeners never fired.

Draw the timeline:

~~~text
T1  Start transaction
T2  Use case mutates data
T3  Application event is published
T4  Transaction commits or rolls back
T5  Eligible transactional listeners are triggered
T6  Listener processes and writes target data
T7  Test observes state
~~~

If a test method automatically rolls back upon completion, T4 may be a rollback instead of a commit. In that case, `AFTER_COMMIT` listeners will not run as expected. If the listener is asynchronous, T7 may happen before T6.

To interpret accurately, confirm the transaction manager, propagation, listener phase, test transaction behavior, and how the test waits. Inspect both source and target data after commit. Do not merely verify the publisher method was called, because publishing an event and completing a listener are two distinct milestones.

If an assertion requires the listener not to run on rollback, the test must perform an intentional rollback and observe side effects in the receiving module. If the listener is expected to run after commit, an actual commit must occur in the test scenario.

## 10. Interpreting asynchronous and timeout failures

A timeout indicates the condition was not met within the wait window. With asynchronous listeners, there are several possible causes:

- The executor has not run the task yet or the thread pool is saturated.
- The listener is blocked waiting for a database connection or external dependency.
- The task is blocked by a lock or deadlock.
- The event has not committed yet, so the listener has not been triggered.
- The test is waiting on the wrong state or a different ID than the emitted event.
- The listener failed, yet the exception was only logged on another thread.
- The test timeout is shorter than legitimate latency in the CI environment.

Check logs by eventId/correlationId, executor metrics, thread dumps if available, query timings, and database state. With Awaitility, wait conditions should observe business outcomes:

~~~java
await()
    .atMost(Duration.ofSeconds(5))
    .untilAsserted(() ->
        assertThat(orderRepository.findStatus(orderId))
            .isEqualTo(OrderStatus.COMPLETED)
    );
~~~

Do not increase timeouts mechanically. First determine actual timings and business expectations. If a listener takes 8 seconds while the test allows 2 seconds, find out whether it is a slow environment, a congested executor, or a performance regression. Longer timeouts reduce flakiness at the cost of hiding progress bugs.

## 11. Interpreting Event Publication Registry failures

The Event Publication Registry tracks publications to transactional listeners. When a test reports an incomplete publication or resubmission yields no effect, distinguish:

- The listener was never triggered because the transaction never committed.
- The listener ran and threw an exception.
- Publication persistence is not configured as the test expects.
- The listener completed, yet the publication status was not updated.
- The test queried the registry before an asynchronous listener finished.
- Resubmission did not select the matching publication or listener.
- The test uses a different persistence store/context than where the event was published.

Record the event type, listener identifier, publication state, creation time, completion time, and last exception. Inspect state via the API supported by your Spring Modulith version rather than relying directly on internal tables unnecessarily.

An incomplete publication does not by itself prove the event was lost. It indicates the publication has not been recorded as completed by the registry mechanism. Investigate the listener outcome and transaction before resubmitting, especially when handlers perform side effects outside the database. Consumers need idempotency so resubmission does not duplicate side effects.

## 12. Interpreting broker and transport failures

When events flow through RabbitMQ or Kafka, isolate errors across producer, broker, consumer, and adapter.

**Producer:** serialization failure, publish exception, wrong routing key, missing broker confirm, or outbox not dispatched.

**Broker:** missing exchange/queue/topic, wrong binding, missing permissions, expired TTL, unavailable partition/queue, or broker resource alarms.

**Consumer:** deserialization failure, listener exception, incorrect ACK/NACK, uncommitted offsets, or consumer group not assigned partitions.

**Adapter:** mismatched header mapping, converters, retry interceptors, error handlers, or destination configuration.

Correlate eventId, routing key/topic, partition, delivery tag/offset, correlation ID, and timestamps across logs. Check queue depth, unacknowledged counts, redeliveries, DLQs, or consumer lag. Do not conclude the publisher failed to send simply because the listener has not processed; the message may have reached the broker while the consumer failed to receive or deserialize it.

Tests using a fake broker do not prove protocol semantics. When failures involve ACKs, redeliveries, routing, or broker limits, verify with broker integration tests in an isolated environment.

## 13. Distinguishing code bugs from environment issues

An environment issue typically shows symptoms like unavailable dependencies, DNS/connection failures, resource exhaustion, invalid credentials, or container startup problems. A code bug typically shows valid inputs consistently producing wrong results, logic exceptions, or contract mismatches.

However, environments can expose code bugs: a slow database exposes a race condition; parallel CI runs expose tests sharing data; differing timezones break deadlines; broker restarts expose non-idempotent consumers.

To tell them apart, compare:

- Does the same commit and test fail both locally and in CI?
- Do identical fixtures and configurations produce deterministic outcomes?
- Was dependency health normal at the time of failure?
- Is the failure tied to timing, concurrency, or test execution order?
- Did any profile, environment variable, timezone, locale, or service version change?
- Does the failure disappear when running the test in isolation?

"Re-running made it pass" only proves the failure did not reproduce on that attempt. It proves neither an environmental cause nor that a flaky test has been fixed.

## 14. Identifying flaky tests and race conditions

A flaky test can pass or fail without meaningful changes to code or controlled inputs. Common causes:

- Relying on `Thread.sleep()` and unstable timing.
- Calling `Instant.now()` directly instead of a controlled `Clock`.
- Sharing static state, database rows, queues, or ports across tests.
- Parallel tests writing to the same business key.
- Failing to clean up messages or background tasks.
- Relying on event ordering where the system guarantees none.
- Using unseeded random data without logging the seed.
- Waiting on a condition that does not represent business completion.

To investigate, record seeds, test execution order, thread/executor context, eventId, and timestamps. Running a test alone versus within the full suite exposes order dependencies; controlled repeated runs establish failure frequency. Never treat repeated passes as proof that a bug is fixed.

Typical fixes include isolating data, using a fixed `Clock`, waiting on meaningful conditions, synchronizing threads properly, assigning dedicated namespaces, and avoiding shared mutable state. Do not just raise test runner retries when a failure reflects a real race condition.

## 15. Interpreting false assertions caused by test fixtures

Fixtures may establish a state different from what the test assumes. For instance, the test expects a listener to process `OrderConfirmed`, while the fixture creates an event with an outdated `schemaVersion`, a colliding `orderId`, or a saga already in `WAITING_FOR_PAYMENT`.

Inspect fixtures layer by layer:

- Initial data in the database and caches.
- Event type, eventId, schemaVersion, and payload.
- CorrelationId, causationId, and aggregate version.
- Publication, inbox, and outbox state.
- Leftover messages in queues/topics from previous tests.
- Clock, timezone, and deadlines.
- Whether mocks/stubs return the expected values for the test branch.

Fixtures should be small, explicit, and declare fields affecting behavior directly. Avoid factories stuffed with hidden defaults that obscure the actual state. On failure, print or log metadata needed for reproduction without logging sensitive payloads.

## 16. Reading diffs and recent changes

When tests start failing after a change, correlate the failure against the relevant diff:

- Did a DTO/event schema or serializer change?
- Did a transaction boundary or listener annotation change?
- Did package/module placement affect component scanning?
- Did a profile or property alter the bootstrap mode?
- Did retry/acknowledgement configuration change?
- Did a migration change constraints or columns?
- Were test fixtures, seeds, or cleanup modified?
- Did a broker/client/framework version change?

Focus on changes causally related to the failure. Do not blindly scan or revert the entire diff. A new failure after a commit does not prove the latest line of code caused it; the commit may simply have exposed a pre-existing bug.

Even with no recent diff, failures can still arise from external dependency changes, leftover test data, or infrastructure shifts. Record dependency versions and states instead of assuming Git history holds every answer.

## 17. Reproduction and scope-narrowing workflow

Once you have an initial hypothesis, reproduce while progressively narrowing scope:

1. Run the exact failing test with the same configuration and fixture.
2. Run the containing test class or related group to check for shared state.
3. Run the module test with the identified bootstrap mode.
4. Add a real database or broker if the hypothesis involves their semantics.
5. Run the broader suite to inspect interactions and ordering.
6. Compare outcomes before and after changing one factor.

Change only one significant factor per experiment: transaction commit, event payload, executor, broker, test data, or timeout. Changing multiple settings at once obscures which factor actually resolved the error.

Record the command, profile, test name, seed, dependency versions, and result. When a failure occurs only in CI, compare environment settings and concurrency before adding CI-specific workarounds.

## 18. Fixing the root cause while keeping assertions meaningful

Once the root cause is identified, fix it at the boundary that owns the behavior:

- Wrong domain state: fix the business rule or transition.
- Unregistered listener: fix wiring/module placement.
- Wrong commit phase: fix transaction boundaries or test setup.
- Duplicate side effects: fix idempotency/inbox handling.
- Wrong routing: fix adapter/destination configuration.
- Dirty fixtures: fix setup/cleanup and isolation.
- Timeout from real congestion: fix the bottleneck or size capacity to meet SLOs.

Never make a test pass by deleting assertions, swallowing exceptions, arbitrarily cranking up timeouts, or mocking the very component under test. If the expected outcome changed because the contract intentionally evolved, update the assertion alongside the contract and explain the business change.

A good test fails when behavior breaks and passes when the contract holds. Assertions should verify outcomes meaningful to users or consuming modules without over-coupling to method call order or internal details.

## 19. Writing actionable test failure reports

A useful failure report is concise yet provides enough evidence for someone else to continue investigating:

| Field | Content |
|---|---|
| Test | Class, method, module, and profile |
| Outcome | Assertion, exception, timeout, or bootstrap |
| Expected/actual | Expected and observed values |
| Current root cause | Confirmed or still a hypothesis |
| Evidence | Stack frames, event ID, logs, state, or broker metrics |
| Boundary | Domain, module, transaction, async, registry, broker, or fixture |
| Reproduction | Command and conditions to reproduce |
| Proposed change | Where to fix and why |
| Missing validation | Which scenarios remain unverified |

Clearly distinguish **confirmed**, **suspected**, and **unknown**. Never label a hypothesis as the root cause without discriminating evidence. When a test fails due to an unavailable external dependency, report it accurately as an infrastructure blocker rather than logging it as a business bug.

Example report:

~~~text
Test: OrderScenarioTests.paymentCapturedCompletesOrder
Failure: timeout waiting for COMPLETED
Observed: saga remains WAITING_FOR_PAYMENT
Evidence: PaymentCaptured event exists; no ArrangeShipment command in outbox
Hypothesis: process manager did not accept the event for the current saga state
Next check: compare event sagaId/correlationId and persisted saga version
Status: hypothesis, not yet confirmed
~~~

This report presents evidence and the next diagnostic step without prematurely blaming listeners or the broker.

## 20. Workflow for interpreting test failures

When encountering a test failure, follow this sequence:

1. Identify the test, environment, profile, and timestamp of occurrence.
2. Locate the first failure and classify it as assertion, exception, timeout, bootstrap, or infrastructure.
3. Read expected, actual, observation point, and the root cause in the stack trace.
4. Identify the boundary likely responsible for the divergence.
5. Reconstruct the timeline across publish, transaction, listener, registry, broker, and assertion.
6. Correlate eventId/correlationId along with source and target state.
7. Check fixtures, test isolation, async execution, and dependency health.
8. Formulate a testable hypothesis.
9. Reproduce at the smallest possible scope and widen as needed.
10. Fix the root cause at the owning boundary while keeping assertions aligned with the contract.
11. Re-run the affected test, then run the appropriate suite scope.
12. Document conclusions, remaining evidence gaps, and unverified risks.

Interpreting test failures is the skill of connecting an assertion back to real behavior and system timelines. By separating expected/actual, finding the first failure, reading root causes, pinpointing module and transaction boundaries, and correlating events with correlation metadata, teams avoid patching symptoms. Reports should separate evidence from hypotheses and provide concrete reproduction steps so failure resolution proceeds consistently.
