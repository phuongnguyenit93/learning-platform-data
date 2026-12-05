# Testing Repeated Requests, Concurrent Operations, and Broker Restarts

A service broker following the Open Service Broker API (OSB API) must withstand common distributed-system scenarios: the platform re-sends the same request after a timeout, two requests mutate the same service instance concurrently, a worker receives duplicate messages, or the broker restarts while the provider is provisioning a resource. If only the single-run happy path is tested, the broker may work in development yet create duplicate resources, drop operations, or persist wrong state in production.

Three closely related test categories are required:

- **Repeated requests (duplicate/retry):** the same operation is resent because the client missed the response or intentionally retried.
- **Concurrent operations (concurrency):** multiple requests or workers act on the same instance, binding, or operation simultaneously.
- **Broker restarts (restart/recovery):** a process stops at any point and restarts while requests, operations, or provider calls are incomplete.

The testing goal is to prove the broker maintains idempotency, protects state transitions, never loses accepted work, and can recover state from durable storage. This lesson covers testing strategies from the HTTP contract down to the database, queue, and provider adapter; designing controlled failure scenarios; and defining invariants that must hold after retries, race conditions, and restarts.

## 1. Why Test Distributed Scenarios?

A provision request can traverse multiple components:

1. The platform sends an HTTP request to the broker.
2. The broker authenticates the request and validates service/plan.
3. The broker writes the service instance, operation, and outbox event.
4. The broker returns a synchronous result or HTTP 202.
5. The relay publishes the job to a queue.
6. A worker calls the provider API.
7. The provider creates the resource and may return its own provider operation ID.
8. The worker updates the mapping and state.
9. The platform polls `last_operation`.

Between any two steps, networks can time out, processes can be killed, or messages can be redelivered. A timeout does not prove the provider never executed the request. A duplicated message does not prove the queue is broken. A stopped worker does not mean the operation failed.

~~~mermaid
flowchart TD
    A[Platform sends request] --> B[Broker receives and authenticates]
    B --> C[Commit instance + operation + outbox]
    C --> D[Return response]
    C --> E[Relay publishes job]
    E --> F[Worker processes]
    F --> G[Provider API]
    G --> H[Worker persists result]
    H --> I[Platform polls last_operation]
    X[Timeout / crash / duplicate] -.-> B
    X -.-> E
    X -.-> F
    X -.-> G
~~~

Tests must verify not only HTTP responses but also durable state and provider-side effects. For instance, a platform sending provision twice may receive two 202 responses, yet the broker must still create only one logical operation and one provider resource.

## 2. Defining Invariants Before Writing Tests

An invariant is a condition that must always remain true even under request retries, concurrent workers, or process restarts.

Important invariants include:

| Scope | Invariant to Preserve |
|---|---|
| Service instance | One OSB instance ID must not represent two unintended provider resources |
| Operation | Retrying the same request does not create an independent operation when the contract identifies it as the same action |
| Provider resource | One idempotency key never creates multiple resources |
| Binding | One binding ID maps to a single logical binding and the right instance |
| State transition | An instance never transitions from DEPROVISIONING back to ACTIVE due to a stale worker |
| Queue | Redelivered messages do not repeat side effects |
| Outbox | Committed events are never lost when a relay or broker restarts |
| Worker | One operation is not executed concurrently by multiple workers outside policy |
| Last operation | The platform reads durable, consistent state |
| Tenant | One tenant's requests never modify another tenant's resources |

Write invariants as concrete verification checks. For example, after two identical provision requests:

- Only one service instance record exists.
- Only one logical operation represents that request.
- The fake provider records one created resource.
- Both responses conform to the endpoint's idempotency semantics.
- `last_operation` returns the same operation state.
- No orphaned binding or resource mapping records exist.

Do not assert only HTTP 202 or 200. Those status codes alone do not prove the broker preserved idempotency.

## 3. Distinguishing Types of Repeated Requests

Not every request sharing an instance ID is a valid duplicate. Test at least these cases:

1. Same instance ID, same operation type, same payload, and same idempotency identity.
2. Same instance ID with a different payload.
3. Same instance ID while the first request is still processing and a second arrives concurrently.
4. First request already finished and the platform resends the old request.
5. New valid request after the prior operation has completed.
6. Two requests from different tenants trying to use the same ID.
7. Retry request after the broker committed but the response was lost.

For example, a provision retry with the same service ID and plan ID can be recognized as the same request. However, if the subsequent request changes the plan or parameters, the broker must enforce OSB conflict/idempotency rules and internal design. Never rely solely on instance ID to return the old response when the new payload carries a different intent.

## 4. Testing Idempotency for Provisioning

Provisioning is prone to creating duplicate resources if the broker mishandles retries.

A baseline scenario:

- Send PUT provision for `instance-123`.
- Fake provider receives the create command.
- Simulate the broker's HTTP response being lost or the client timing out.
- Resend the exact same request with the same instance ID.
- Verify the broker returns a response consistent with the existing operation/resource.
- Verify the provider created only one resource.

The fake provider should record the number of create calls and received idempotency keys. Example:

~~~java
public final class FakeProvider {

    private final Map<String, String> resourcesByKey =
            new ConcurrentHashMap<>();
    private final AtomicInteger createCalls = new AtomicInteger();

    public String create(String idempotencyKey) {
        createCalls.incrementAndGet();
        return resourcesByKey.computeIfAbsent(
                idempotencyKey,
                key -> "resource-" + UUID.randomUUID());
    }

    public int createCalls() {
        return createCalls.get();
    }
}
~~~

This is a simple fake for testing the idempotency contract. To measure actual side effects, distinguish adapter calls to the provider from the count of distinct resources created. A provider may receive multiple retry requests yet create only one resource thanks to the idempotency key.

Tests should also assert:

- Logical resource count equals one.
- Instance-to-provider-resource mapping is stable.
- Operation ID is preserved or returned per semantics.
- No unnecessary new operations are created.
- Request fingerprint is not mutated.
- No credentials leak in responses or logs.

## 5. Same ID with Different Payload

A repeated request with a differing payload must be tested separately. For example, the first request provisions plan `small`, and the second uses the same instance ID with plan `production`.

The broker can store a request fingerprint or normalized payload to detect conflicts. Tests must prove:

- The broker does not silently use the new payload to alter the old operation.
- The broker does not create a second resource.
- The broker does not return a fake success response for an incompatible request.
- The error response conforms to the OSB contract and broker policy.
- The original operation and instance remain consistent.

Fingerprints should be computed from canonicalized data, excluding fields irrelevant to idempotency and avoiding storing raw secrets in fingerprint columns. If parameters contain secrets, use an HMAC with a managed key or fingerprint only selected business fields.

Conceptual test example:

~~~java
@Test
void rejectsSameInstanceWithDifferentPlan() {
    provision("instance-123", "small");

    var response = provisionHttp(
            "instance-123",
            "production");

    assertThat(response.statusCode())
            .isEqualTo(409);
    assertThat(instanceRepository.countById("instance-123"))
            .isEqualTo(1);
    assertThat(fakeProvider.createdResources())
            .hasSize(1);
}
~~~

The status in the example is illustrative; verify the actual response against the OSB contract and how the framework handles the specific case.

## 6. Testing Idempotency for Update and Deprovision

Updates can alter plans, quotas, or provider configuration. Retrying an update after a timeout can resend the same change or apply a different one if the broker does not track operation identity.

Cases to test:

- Identical update request is resent.
- Two updates target the same instance with different target plans.
- Update retry while the first operation is still running.
- Update retry after the provider succeeded before the broker persisted the result.
- Stale update redelivered after a newer update has already started.

Deprovisioning also requires idempotency. Platforms can retry DELETE if no response arrives. The broker must handle cases where the provider resource was already deleted, while never accidentally deleting a recreated resource or another tenant's resource.

Deprovision tests should verify:

- Deleting a resource multiple times causes no invalid side effects.
- Provider `NOT_FOUND` is interpreted based on current state.
- Mappings are retained long enough for reconciliation when outcomes are unclear.
- The instance is not marked `DELETED` before completion conditions are verified.
- An old worker cannot delete resources after an instance has moved to a new generation.

An operation generation or version can be attached to each action to distinguish old and new requests on the same instance.

## 7. Testing Repeated Binding and Unbinding

Bindings have their own IDs and typically create credentials or attachments on the provider. Retrying bind can create multiple database users or volume attachments if the adapter is not idempotent.

Key tests:

| Scenario | Expected Outcome |
|---|---|
| Same binding ID, same instance, same request | Returns the existing logical binding |
| Same binding ID but different instance | Rejects conflict |
| Two concurrent binds with same binding ID | Only one binding is created |
| Two different binding IDs on same instance | Handled as two separate consumers if plan allows |
| Resent unbind | Does not revoke other bindings by mistake |
| Unbind timeout after provider revoke | Reconciles state before calling again |
| Deprovision while bindings remain active | Enforces defined policy and contract |

Do not count only `service_binding` rows. Check actual credentials or attachments in the fake provider. If the provider allows multiple credentials per binding, tests must prove retries do not issue extra unmanaged credentials.

## 8. Testing Concurrency with Barriers

A race condition is hard to reproduce if requests are sent sequentially. Concurrency tests need to coordinate multiple threads or requests to start simultaneously.

`CountDownLatch` can be used to synchronize:

~~~java
@Test
void concurrentProvisionCreatesOneLogicalInstance()
        throws Exception {

    int requestCount = 10;
    var ready = new CountDownLatch(requestCount);
    var start = new CountDownLatch(1);
    var pool = Executors.newFixedThreadPool(requestCount);

    var futures = IntStream.range(0, requestCount)
            .mapToObj(index -> pool.submit(() -> {
                ready.countDown();
                start.await();
                return provision("instance-123", "small");
            }))
            .toList();

    ready.await();
    start.countDown();

    var responses = new ArrayList<Response>();
    for (var future : futures) {
        responses.add(future.get());
    }

    pool.shutdown();

    assertThat(instanceRepository.countById("instance-123"))
            .isEqualTo(1);
    assertThat(fakeProvider.createdResources())
            .hasSize(1);
}
~~~

This is an illustrative example. Add timeouts for latches/futures, clean up the executor in a `finally` block, and pick a request count appropriate for the test environment. For HTTP tests, each task should send a request via an HTTP client to the broker instead of calling service methods directly, so the web layer is also covered.

Barriers help create near-simultaneous contention, though they do not guarantee identical scheduling every run. Run tests multiple times or use fault injection to widen critical race windows.

## 9. Controlling Concurrency in the Database

Checking existence in Java before inserting is insufficient to stop two requests from creating the same instance:

~~~text
Request A: SELECT instance-123 -> not found
Request B: SELECT instance-123 -> not found
Request A: INSERT instance-123
Request B: INSERT instance-123
~~~

Without a unique constraint, two rows can be inserted. With a unique constraint, one transaction fails; the application service must translate the duplicate error into an appropriate idempotent result or conflict.

Common mechanisms:

- Unique constraint on service instance ID or business key.
- Unique constraint on binding ID.
- Optimistic locking via version column.
- Pessimistic row locking when operations must be serialized.
- Conditional updates checking state and version.
- Short transaction boundaries to reduce lock hold times.

Example constraints:

~~~sql
ALTER TABLE service_instance
    ADD CONSTRAINT uq_service_instance_id
    UNIQUE (service_instance_id);

ALTER TABLE service_binding
    ADD CONSTRAINT uq_binding_id
    UNIQUE (binding_id);
~~~

Never rely solely on an application-layer distributed lock while omitting unique constraints. Database constraints are the last line of defense for data uniqueness.

## 10. Testing Optimistic Locking and State Transitions

A versioned entity enables detecting concurrent updates. Example:

~~~java
@Entity
public class ServiceInstanceEntity {

    @Id
    private String serviceInstanceId;

    @Version
    private long version;

    private String state;
}
~~~

Two transactions both read version 4. Transaction A updates to version 5. Transaction B attempting to write with version 4 encounters an optimistic locking conflict.

Tests must prove:

1. Two requests read the same version.
2. Request A executes a valid transition and commits.
3. Request B writing with a stale version is detected.
4. The broker re-reads the latest state and decides whether to return conflict, retry internally, or recognize a duplicate.
5. No invalid transition is committed.

State machines must also guard preconditions. For example, an instance in `DEPROVISIONING` must never revert to `ACTIVE` because an old provision worker wrote a late result.

Conditional updates can be used:

~~~sql
UPDATE service_instance
SET state = 'ACTIVE',
    version = version + 1
WHERE service_instance_id = :instance_id
  AND state = 'PROVISIONING'
  AND version = :expected_version;
~~~

If zero rows are updated, the worker must re-read the state. Never blindly assume a failed update is a database error; another operation may have already transitioned the state.

## 11. Testing Two Different Operation Types on the Same Instance

Duplicate requests of the same operation are not the only source of races. Different operation types can collide:

- Provision and deprovision on the same instance.
- Update and bind.
- Update and update with two different plans.
- Deprovision and unbind.
- Two workers processing operations in reverse order.
- Reconciliation and a new request modifying the mapping concurrently.

Build a concurrency matrix:

| Operation A | Operation B | What to Verify |
|---|---|---|
| Provision | Provision | Single logical instance/resource |
| Provision | Deprovision | Deprovision does not run before provision reaches a clear state |
| Update | Update | Serialized or conflicted per policy |
| Update | Bind | Binding observes consistent configuration |
| Unbind | Unbind | Idempotent revocation |
| Deprovision | Unbind | No out-of-order deletion of bindings/resources |
| Old worker | New worker | Fencing/version prevents stale worker overwrites |

A common design allows only one active lifecycle operation per service instance. If you choose this approach, tests must prove the unique active-operation constraint or lock works across multiple broker replicas, not just inside one JVM.

## 12. Testing Multiple Broker Replicas

In-memory locks such as `synchronized`, `ReentrantLock`, or concurrent maps protect only a single process. When a broker runs multiple replicas, each replica has its own memory locks.

Multi-instance tests should start two broker instances connected to the same test database and queue. Send identical requests concurrently to both instances.

Outcomes to verify:

- Database constraints prevent duplicates.
- Operation claiming yields at most one valid owner.
- Outbox relay drops no events.
- Worker leases/fencing handle dead processes.
- Both replicas read the same durable state.
- No logic depends on replica-local memory.

Use Testcontainers to run a real database and message broker in integration tests. If tests use only H2 or in-memory queues, differences in locking, isolation, SQL dialects, and delivery semantics may remain hidden.

## 13. Testing Outbox and Duplicate Message Delivery

A transactional outbox guarantees events are recorded in the same business transaction, yet the relay may publish events more than once. Consumers must be idempotent.

Scenarios:

1. Database commits, relay has not run yet.
2. Relay publishes successfully, then crashes before marking published.
3. Queue delivers the same event twice.
4. Consumer finishes processing, then crashes before acking.
5. Consumer claims the operation, then crashes before calling the provider.
6. Consumer calls the provider successfully, then crashes before saving the result.
7. Lease expires and another worker takes over.

In every case, tests must prove events are not lost and side effects are not duplicated.

An inbox table with a unique key on consumer and event ID helps deduplicate:

~~~sql
CREATE TABLE inbox_message (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(255) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Tests must redeliver the same event ID and verify the consumer does not execute business logic a second time after the first transaction committed. If a message is redelivered because the first transaction rolled back, the consumer must be able to retry processing.

## 14. Testing Provider Idempotency and `UNKNOWN` Outcomes

One of the hardest failure modes:

1. The worker sends POST create to the provider.
2. The provider creates the resource successfully.
3. The response is dropped or the worker times out.
4. The broker does not know whether the resource was created.

Provider adapter tests should use a fake supporting these modes:

- Create resource and return normal response.
- Create resource and close connection before responding.
- Receive the same idempotency key multiple times.
- Return an operation ID and complete later.
- Return conflict when the resource already exists.
- Return timeout before receiving the request.
- Return timeout after receiving and processing the request.

The broker must preserve `UNKNOWN` or `NEEDS_RECONCILIATION` when outcomes are undetermined. Subsequent workers must query by idempotency key, resource tag, or provider operation ID before issuing a new create command.

Never test by assuming every timeout means the provider did nothing. That assumption is a classic cause of duplicate resources in distributed systems.

## 15. Testing Restarts After Each Checkpoint

A broker can stop at many points. A fault-injection plan should map crash points to expected post-restart behavior.

| Crash Point | Might Data Be Committed? | Behavior on Restart |
|---|---|---|
| Before transaction accepts | No | Platform retries request |
| After committing instance/operation/outbox | Yes | Relay resumes publishing |
| After publish, before marking outbox | Yes | Event may republish; consumer deduplicates |
| After worker claim | Yes | Lease expires or recovery takes over |
| Before provider call | Yes | Worker resumes processing |
| Provider created resource, mapping not yet saved | Provider side effect occurred | Lookup/idempotency before creating again |
| Provider operation ID saved | Yes | Worker resumes polling |
| `SUCCEEDED` saved, queue not yet acked | Yes | Redelivery safely ignored |
| While sending HTTP response | Likely committed | Retried request must recognize existing operation |

Do not restart the broker only while idle. Intentionally kill processes at chosen checkpoints and verify state after startup.

## 16. Designing Test Hooks for Fault Injection

Never add public debug endpoints to kill workers or trigger provider failures. In tests, use internal hooks, fake clocks, latches, or test-only providers.

Example checkpoint interface:

~~~java
public interface FailurePoint {
    void reach(String checkpoint);
}
~~~

In production implementations, the method can be a no-op. In tests, a fake can pause or throw an exception at a specific checkpoint:

~~~java
public final class TestFailurePoint implements FailurePoint {

    private final String target;
    private final CountDownLatch reached = new CountDownLatch(1);
    private final CountDownLatch release = new CountDownLatch(1);

    public TestFailurePoint(String target) {
        this.target = target;
    }

    @Override
    public void reach(String checkpoint) {
        if (!target.equals(checkpoint)) {
            return;
        }
        reached.countDown();
        try {
            release.await();
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(error);
        }
    }

    public void awaitReached() throws InterruptedException {
        reached.await();
    }

    public void resume() {
        release.countDown();
    }
}
~~~

In tests, call `awaitReached`, stop the process or inject an error, then restart and verify. Hooks must be enabled only in the test profile, never exposed via HTTP or production configuration.

Another option is using a fake provider scripted to fail on demand and a controllable queue to govern delivery/ack timing.

## 17. Testing Operation Recovery and `last_operation`

After a restart, the platform may keep polling the `last_operation` endpoint. The broker must return state from persistent storage rather than relying on in-memory `Mono`s or futures from before the process stopped.

Tests should verify:

- Old operation IDs remain queryable.
- `ACCEPTED`/`QUEUED`/`RUNNING` states recover per policy.
- Expired worker leases are detected.
- Operations are not marked `FAILED` merely because a process restarted.
- Provider operation IDs are preserved.
- Workers can resume polling the provider.
- Final `SUCCEEDED` or `FAILED` states are persisted and returned consistently.
- Repeated `last_operation` requests do not trigger extra provider calls.

If an operation remains stuck in `RUNNING` after restart, recovery jobs must inspect leases and provider state before taking over. Never blindly reset every `RUNNING` operation back to `QUEUED` and rerun from scratch; that can trigger duplicate side effects.

## 18. Testing Broker Restarts and Worker Restarts Separately

The broker HTTP process and workers may run in the same process or as separate deployments. Tests must match the actual deployment architecture.

If co-located in one process:

- Stop the entire process while an operation is running.
- Verify the HTTP server, relay, and worker all restart.
- Verify incomplete jobs are recovered.

If deployed separately:

- Restart the API broker while workers keep running.
- Restart workers while the API broker keeps accepting requests.
- Restart the relay while messages remain in the queue.
- Restart the queue or database in test environments where feasible.
- Verify components coordinate via durable state.

Do not treat restarting the API process as equivalent to restarting workers if they are separate deployments. Tests must simulate the real failure domains.

## 19. Testing the HTTP Contract with `WebTestClient`

Service unit tests are not enough to prove OSB endpoints return proper responses. Use `WebTestClient` or an appropriate HTTP client to send requests through a real server in the test context.

Example structure:

~~~java
webTestClient.put()
        .uri("/v2/service_instances/{id}?accepts_incomplete=true",
                "instance-123")
        .header("X-Broker-API-Version", supportedApiVersion)
        .headers(headers ->
                headers.setBasicAuth("broker-user", "test-password"))
        .bodyValue(provisionRequest)
        .exchange()
        .expectStatus().isAccepted()
        .expectBody()
        .jsonPath("$.operation").isNotEmpty();
~~~

Adjust this example to your broker's routes, versions, and security setup. Never hardcode assumptions that response bodies stay identical across every framework release; verify the contract against your exact version.

After the response, tests should inspect the database and fake provider to confirm the operation was saved and the job enqueued. Then poll `last_operation` until a terminal state using an explicit timeout.

## 20. Testing Reactive Pipelines with `StepVerifier`

`StepVerifier` is suited for verifying `Mono`/`Flux` signals at the service or adapter layer:

~~~java
StepVerifier.create(service.provision(command))
        .assertNext(result ->
                assertThat(result.operationId()).isNotBlank())
        .verifyComplete();
~~~

For errors:

~~~java
StepVerifier.create(service.provision(command))
        .expectErrorMatches(error ->
                error instanceof BrokerFailure)
        .verify();
~~~

`StepVerifier` does not test transaction commits, HTTP statuses, queue delivery, or process restarts. It verifies only that the publisher emits the expected signals.

For retries, use a fake clock or virtual time to test backoff without waiting real wall-clock time. Ensure schedulers in code can be injected or controlled in tests.

## 21. Testing Transactions and Database Isolation

Race conditions often depend on isolation levels and database engines. Tests using an in-memory database may not reproduce production behavior.

Use Testcontainers with a matching database engine to test:

- Unique constraints when inserting identical instance IDs.
- Optimistic locking conflicts.
- `SELECT FOR UPDATE` and `SKIP LOCKED` if used by the application.
- Transaction rollback when outbox insertion fails.
- Atomicity across instance, operation, audit, and outbox.
- Lease claiming across multiple workers.
- Deadlocks and transaction retries under contention.

Transaction rollback test:

~~~java
@Test
void rollsBackInstanceOperationAndOutboxTogether() {
    outboxRepository.failNextInsert();

    assertThatThrownBy(() ->
            acceptanceService.accept(command))
            .isInstanceOf(RuntimeException.class);

    assertThat(instanceRepository.existsById("instance-123"))
            .isFalse();
    assertThat(operationRepository.countByInstanceId("instance-123"))
            .isZero();
}
~~~

This example uses a fake repository to simulate failure. In integration tests, trigger real database or constraint errors to verify the production configuration's transaction manager and rollback behavior.

## 22. Testing Worker Leases and Fencing Tokens

A worker can hold a lease and stall; the lease expires, and another worker takes over. If the old worker resumes, it must not overwrite the new worker's outcome.

Example claim fields:

| Field | Meaning |
|---|---|
| operation_id | Operation being processed |
| lease_owner | Current owning worker |
| lease_until | Lease expiration time |
| fencing_token | Monotonically increasing token per claim |
| attempt_count | Number of processing attempts |

Test scenario:

1. Worker A claims the operation with token 10.
2. A pauses past the lease expiration.
3. Worker B re-claims with token 11.
4. B finishes and writes state `SUCCEEDED`.
5. A resumes and attempts to write state `FAILED`.
6. The database rejects A's update because token 10 is older than the current token.
7. Operation remains `SUCCEEDED`.

Lease timestamps alone can fail if an old worker keeps running after lease expiration. Fencing tokens or version checks protect state from stale owners.

## 23. Testing Ordering and Stale Events

Queues can deliver messages late or workers may process events out of expected order. An old `ProvisionRequested` event might arrive after `DeprovisionRequested`.

Tests should:

- Attach sequence/version numbers to events or aggregates.
- Dispatch events in reverse order.
- Verify workers reject invalid transitions.
- Verify stale events do not recreate deprovisioned resources.
- Verify operation generations distinguish old and new actions.
- Verify dead-lettering and reconciliation for unapplicable events.

Do not test queue ordering only with a single consumer. When scaling multiple consumers, partitions and retries can produce unexpected arrival orders.

## 24. Testing with Testcontainers and Provider Simulators

A reliable test environment can include:

- Spring Boot application context.
- A database using the same engine as production.
- An equivalent message broker or queue.
- A provider simulator or WireMock.
- Test clocks and fault-injection hooks.
- `WebTestClient` for OSB HTTP.
- Metrics/log capture to verify observability.

The provider simulator should be able to:

- Store resources by idempotency key.
- Return operation IDs and progress states.
- Return `429`/`5xx` errors.
- Delay responses.
- Close connections after processing a request.
- Return conflict for duplicate creates.
- Allow querying resources by tag or operation ID.

Simulating the entire provider SDK in every test is unnecessary. Unit tests can use fast fakes; integration tests verify the adapter against an HTTP simulator; sandbox or contract tests additionally verify the real provider API.

## 25. Testing Consistency After Restarts

After a restart, verify more than just that the process came back up. Check data relationships:

- Instance state matches the latest operation.
- Operation holds the provider operation ID if the provider returned one.
- Resource mapping points to the real resource.
- Binding records match provider credentials/attachments.
- Pending outbox entries are still relayed.
- Inbox prevents already-processed messages from running again.
- Expired leases are reclaimed.
- Audit history retains all committed transitions.
- `last_operation` returns identical results across all broker replicas.

A reusable consistency assertion can be created:

~~~java
assertThat(instance.state()).isEqualTo("ACTIVE");
assertThat(operation.state()).isEqualTo("SUCCEEDED");
assertThat(instance.providerResourceId())
        .isEqualTo(provider.resourceFor(operation.id()));
assertThat(outboxRepository.pendingFor(operation.id()))
        .isEmpty();
~~~

Fields and methods in the example are illustrative. Assertions should reflect the broker's real schema. For `UNKNOWN` or `NEEDS_RECONCILIATION` states, consistency tests must verify no extra resources were created and the operation is flagged for resolution.

## 26. Recommended Test Matrix

Organize the test suite by category:

| Category | Scenario | Test Level |
|---|---|---|
| Duplicate | Provision same request twice | HTTP integration + DB/provider assertions |
| Duplicate | Same ID, different payload | HTTP contract + state assertions |
| Duplicate | Repeated bind/unbind | Adapter integration |
| Concurrency | Multiple provisions for same instance | Multi-thread/multi-replica |
| Concurrency | Concurrent updates | Database integration |
| Concurrency | Overlapping provision and deprovision | State machine integration |
| Queue | Redelivered message | Consumer integration |
| Outbox | Crash after publish before mark | Relay integration |
| Provider | Timeout after side effect | Provider simulator |
| Restart | Crash after commit before publish | Process recovery |
| Restart | Crash after provider success before DB update | Recovery/reconciliation |
| Restart | Expired worker lease | Worker integration |
| Restart | Broker restarts while operation RUNNING | End-to-end recovery |
| Security | Different tenant reuses same instance ID | Authorization integration |
| Observability | Correlation ID across workers | Log/trace assertions |

Not every row needs to run on every build. Split as follows:

- Fast unit tests on every change.
- Integration tests with Testcontainers in CI.
- Fault-injection and multi-replica tests on schedule or before releases.
- Sandbox contract tests when changing provider adapters.
- Recovery drills in staging environments.

## 27. Common Testing Pitfalls

| Symptom | Why Tests Missed It | Improvement |
|---|---|---|
| Duplicate test passes, yet production creates two resources | Asserted only DB rows, not provider side effects | Check fake/simulated provider too |
| Concurrency test fails to reproduce race | Sent requests sequentially | Use barriers and multiple replicas |
| Restart test passes, yet jobs are lost | Restarted while broker was idle | Kill processes at specific checkpoints |
| H2 test passes, yet PostgreSQL fails | Differences in locks/isolation/SQL | Use Testcontainers with production engine |
| Worker reprocesses duplicate after restart | Inbox kept only in memory | Persist inbox and test redelivery |
| Provider timeout treated as definite failure | Fake only timed out before processing | Add timeout-after-side-effect cases |
| Stale worker overwrites state | Did not test lease expiry and stale owners | Fencing tokens/versions |
| Wrong `last_operation` after restart | Test called service method directly | Call HTTP endpoint after restart |
| Flaky timing-dependent tests | Used `Thread.sleep` to wait for state | Use latches, polling conditions, and fake clocks |
| Intermittent test failures | Missing cleanup of executors/containers or shared data | Isolate tests, deterministic IDs, and `finally` cleanup |

## 28. Workflow for Building the Test Suite

An implementation workflow can follow these steps:

1. Write invariants for instances, operations, bindings, and provider resources.
2. Define idempotency identities and request fingerprints.
3. Define valid and forbidden state transitions.
4. Build a fake provider that tracks side effects and simulates timeouts.
5. Write HTTP duplicate request tests.
6. Write same-ID, different-payload tests.
7. Write concurrent request tests using barriers.
8. Test unique constraints, optimistic locking, and leases on a real database.
9. Test outbox/inbox and queue redelivery.
10. Add failure checkpoints after every critical transaction/provider boundary.
11. Restart the broker/worker and verify recovery and `last_operation`.
12. Run multi-replica tests for shared-state operations.
13. Verify audits, logs, and correlation IDs are preserved and leak no secrets.
14. Partition the suite to match CI speed and release gates.

Tests should assert on final state and side effects, not only initial responses. Use per-test fixed IDs or isolated data namespaces so parallel tests do not interfere with one another.

## 29. Pre-Release Checklist

**Idempotency**

- [ ] Retrying the same provision request creates no duplicate service instances or provider resources.
- [ ] Same ID with different payload is handled per explicit rules.
- [ ] Update and deprovision retries are safe.
- [ ] Bind/unbind retries never create or revoke the wrong credentials.
- [ ] Provider idempotency keys remain stable across retries.
- [ ] Timeouts after side effects are resolved via lookup/reconciliation.

**Concurrency**

- [ ] Multiple concurrent requests are tested over HTTP.
- [ ] Unique constraints protect instance IDs and binding IDs.
- [ ] Optimistic/pessimistic locking works on a production-like database.
- [ ] Two conflicting operations on the same instance cannot commit invalid transitions.
- [ ] Multi-replica tests prove locks do not depend on a single JVM.
- [ ] Leases/fencing prevent stale workers from overwriting results.

**Restarts and Recovery**

- [ ] Operations and outbox entries commit durably before returning 202.
- [ ] Relays resume publishing pending events after restarts.
- [ ] Consumers deduplicate redelivered messages via inbox/idempotency.
- [ ] Worker restarts do not re-create provider resources.
- [ ] Provider operation IDs and resource mappings are recovered.
- [ ] `RUNNING` operations have leases/deadlines and recovery policies.
- [ ] `last_operation` returns accurate state after restarts.
- [ ] Audit history and correlation IDs remain intact.

**Test Quality**

- [ ] Unit tests, HTTP contract tests, and integration tests are all present.
- [ ] Database/queue tests closely mirror production.
- [ ] Provider simulator covers timeouts both before and after side effects.
- [ ] Fault injection covers critical transaction/provider boundaries.
- [ ] Tests use latches/conditions instead of arbitrary sleeps.
- [ ] Parallel tests share no unintended data.
- [ ] Log/metric assertions cover critical errors and recovery paths.

Testing repeated requests, concurrent operations, and broker restarts must prove that durable state and external side effects remain consistent under timeouts, duplicate deliveries, and process crashes. Idempotency protects retries; database constraints, versions, and leases protect concurrency; operation journals, outbox/inbox patterns, and reconciliation enable recovery after restarts. When tests span HTTP responses, databases, queues, and provider simulators, a service broker has a solid foundation for operating safely across multiple replicas and distributed failures.
