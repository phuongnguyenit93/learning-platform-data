# Adding Safe Idempotency and Testing Concurrent Requests

In a service broker, a platform may send multiple provision requests for the same service instance nearly simultaneously. A request may be retried after a timeout while the first request is still running; a queue may redeliver the same message; or two workers may both pick up an operation when a lease expires. If the broker only checks with a SELECT statement before running INSERT, multiple requests can slip past the check simultaneously and create multiple resources on the provider side.

This capstone requires you to harden a **SPRING_CLOUD_SERVICE_BROKER** provision flow to safely handle repeated and concurrent requests. The broker uses the Open Service Broker API (OSB API), Spring Cloud Open Service Broker (SCOSB), a persistent database, and a provider adapter. You will design idempotency keys, request fingerprints, transactions, unique constraints, operation/outbox tables, worker claims, and provider reconciliation; then prove via concurrency tests and fault injection that a service instance is never provisioned more than once.

The exercise focuses on a concrete scenario: Cloud Foundry or an OSB platform sends multiple PUT provision requests for the same instance_id. Identical requests must converge to the same result; requests with a different plan or parameters must be rejected; and the provider may have already created the resource before the broker received a response. The target outcome is that the broker maintains a single instance record, a single authoritative provision operation, and a single verified provider resource.

## 1. Capstone Scenario

You are tasked with a broker offering a managed PostgreSQL service. The catalog contains service svc-postgresql with two plans:

| Plan ID | Illustrative Resources | Access Permissions |
|---|---|---|
| plan-small | 2 vCPU, 4 GB RAM, 50 GB storage | Per binding configuration |
| plan-standard | 4 vCPU, 16 GB RAM, 200 GB storage | Per binding configuration |

The platform sends a request:

~~~http
PUT /v2/service_instances/instance-orders-100?accepts_incomplete=true
Content-Type: application/json
X-Broker-API-Version: 2.17
~~~

~~~json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-standard",
  "parameters": {
    "storage_gb": 200,
    "region": "ap-southeast-1",
    "high_availability": true
  },
  "context": {
    "platform": "cloud-foundry"
  }
}
~~~

In a real-world situation, the following requests can occur:

1. The platform sends request A; the broker creates an operation and returns 202.
2. The platform does not receive the response due to a network timeout and resends request B with the same instance_id and same payload.
3. Another retry arrives while a worker is calling the provider.
4. The provider creates the database successfully, but the response is lost.
5. The queue redelivers the message to another worker.
6. Request C arrives with the same instance_id but requests plan-small.
7. Two workers may overlap if the first worker pauses and its lease expires.

The design must distinguish valid repeated requests, conflicting requests, operation retries, and undetermined provider outcomes. You cannot solve all of these merely by catching an AlreadyExists exception.

## 2. Implementation Objectives and Scope

After this capstone, the broker must meet the following objectives:

- One instance key creates at most one service instance record within the defined platform scope.
- Sending the same provision request multiple times does not create a new operation or provider resource.
- Requests with the same instance_id but a different service, plan, tenant, or significant parameters are detected as conflicts.
- Requests arriving while an operation is running receive the same active operation.
- Requests arriving after the instance is READY receive the current result per the OSB API contract.
- The database enforces uniqueness via constraints rather than relying on in-memory checks.
- Instance, operation, and outbox event records are written atomically.
- Workers claim operations with leases and mechanisms preventing stale workers from overwriting newer results.
- Provider calls use a stable idempotency token if supported by the provider.
- If the provider created a resource before the broker saved the response, worker reconciliation finds and verifies the resource before creating again.
- All behaviors have unit, integration, and concurrency tests.
- Logs, metrics, and responses do not leak secrets.

The capstone scope focuses on provisioning. You can apply the same principles to update, bind, unbind, and deprovision, though you do not need to re-implement the entire lifecycle if the current problem only requires proving safe idempotency for provisioning.

## 3. Target Architecture

Separate the request path from provider side effects. The HTTP handler authenticates, validates, and records the operation; workers execute provider calls outside the database transaction.

~~~mermaid
flowchart LR
    P["OSB Platform"] --> H["SCOSB HTTP adapter"]
    H --> V["Validate + fingerprint"]
    V --> A["Provision application service"]
    A --> DB[("Broker database")]
    DB --> O["Transactional outbox"]
    O --> Q["Queue / worker trigger"]
    Q --> W["Provision worker"]
    W --> I["Provider idempotency + lookup"]
    I --> C["Cloud / database provider"]
    C --> W
    W --> DB
    H --> R["OSB response"]
~~~

Components:

| Component | Responsibility |
|---|---|
| SCOSB HTTP adapter | Receives OSB requests, maps responses, and validates API contract |
| Request validator | Validates service, plan, parameters, and context |
| Fingerprint service | Canonicalizes business payload and generates a stable digest |
| Provision application service | Handles inserts, duplicates, conflicts, and operation creation |
| Instance repository | Persists service instance state and enforces unique keys |
| Operation repository | Persists state, attempts, leases, and provider references |
| Outbox publisher | Publishes events after transaction commit |
| Worker | Claims operations, calls the provider, and checkpoints results |
| Provider adapter | Calls provider APIs with idempotency keys and lookups |
| Reconciliation service | Reconciles broker state with the provider after uncertain outcomes |

Do not let the controller perform SELECT, INSERT, provider calls, and retries all in one method. Layer separation makes each boundary testable and keeps transactions controlled.

## 4. Idempotency Rules for Provision Requests

The OSB API uses PUT with the service instance ID as the instance identifier. The broker must treat the same instance ID as the same entity within the defined platform scope.

In the capstone, apply these business rules:

| Existing State | New Request | Expected Behavior |
|---|---|---|
| No instance yet | Valid request | Create instance, operation, and outbox |
| Provisioning | Same tenant, service, plan, and fingerprint | Return active operation; do not create a new operation |
| Already READY | Same business payload | Return existing result per OSB API contract |
| Provisioning | Different plan or resource-affecting parameters | Reject with conflict |
| Already READY | Different service or plan | Reject with conflict per contract |
| Provider outcome unknown | Same request | Reconcile old operation before attempting new side effects |
| Operation definitely failed without creating resource | Same request | Allow retry per policy while keeping appropriate operation/idempotency identity |

For the deployed API version, verify status codes and response bodies against the OSB specification. Typically, a synchronous new provision returns 201 Created; an accepted asynchronous operation returns 202 Accepted with an operation identifier; a duplicate request for an existing instance returns an idempotent result per contract; and a conflicting request typically returns 409 Conflict. Never hardcode status codes solely from an illustrative table if your broker version/behavior specifies otherwise.

A core rule: repeated requests must never trigger a second side effect merely because the first request's HTTP connection closed.

## 5. Distinguishing Instance Keys, Request Fingerprints, and Provider Keys

These three identifiers serve three distinct purposes.

| Identifier | Used To | Changes Across Retries? |
|---|---|---|
| Instance key | Identify a service instance inside the broker | No |
| Request fingerprint | Compare business content of a request | No if business content is unchanged |
| Provider idempotency key | Identify a provision side effect at the provider | No across all retries of the same operation |

### Instance Key

For a multi-platform broker, you can use:

~~~text
instance_key = platform_id + ":" + instance_id
~~~

If a platform has its own namespace or tenant scope, persist the verified tenant with the instance record and check ownership when reading back. Never use the provider resource name as the instance key because names can collide across accounts or tenants.

### Request Fingerprint

The fingerprint is computed from validated and canonicalized data:

~~~json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-standard",
  "parameters": {
    "high_availability": true,
    "region": "ap-southeast-1",
    "storage_gb": 200
  },
  "provider_target": "postgres-prod/ap-southeast-1"
}
~~~

Never include trace IDs, timestamps, unrelated HTTP headers, or JSON field order in the fingerprint. If parameters contain secrets, never write plaintext into digests/logs; use HMAC with a separately managed key if protection against value guessing is needed. Fingerprints should be versioned so canonicalization rules can evolve in a controlled way.

### Provider Idempotency Key

Example:

~~~text
broker-prod:cf-prod:instance-orders-100:PROVISION
~~~

The key must remain stable for the same operation. Never append an attempt number or a fresh random UUID on each retry. If the provider enforces length limits, use a hash/digest of the stable identifiers.

## 6. Database Design with Constraints

The database is where uniqueness is enforced when multiple requests arrive simultaneously. Checking in Java is insufficient because two requests can run concurrently across multiple replicas.

Abbreviated PostgreSQL schema example:

~~~sql
CREATE TABLE broker_service_instance (
    platform_id VARCHAR(64) NOT NULL,
    instance_id VARCHAR(128) NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    service_id VARCHAR(128) NOT NULL,
    plan_id VARCHAR(128) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    fingerprint_version INTEGER NOT NULL DEFAULT 1,
    state VARCHAR(32) NOT NULL,
    provider_resource_id VARCHAR(256),
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (platform_id, instance_id)
);

CREATE TABLE broker_operation (
    operation_id VARCHAR(128) PRIMARY KEY,
    platform_id VARCHAR(64) NOT NULL,
    instance_id VARCHAR(128) NOT NULL,
    operation_type VARCHAR(32) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    provider_idempotency_key VARCHAR(256) NOT NULL,
    state VARCHAR(32) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    worker_id VARCHAR(128),
    lease_until TIMESTAMPTZ,
    fencing_token BIGINT NOT NULL DEFAULT 0,
    provider_operation_id VARCHAR(256),
    provider_resource_id VARCHAR(256),
    last_error_code VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (platform_id, instance_id)
        REFERENCES broker_service_instance(platform_id, instance_id),
    UNIQUE (platform_id, instance_id, operation_type)
);

CREATE TABLE broker_outbox (
    event_id VARCHAR(128) PRIMARY KEY,
    aggregate_id VARCHAR(128) NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    event_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    published_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

This schema illustrates a single provision operation per instance. If the broker supports repeating the same operation type after deprovisioning/reprovisioning, add a generation or lifecycle sequence to the unique key. Never delete operation history just to avoid a unique conflict.

Items to verify:

- Primary keys/unique constraints accurately reflect platform and instance scope.
- Operations link to instances via foreign keys.
- Outbox events have unique IDs.
- Provider idempotency keys are persisted durably.
- State and version support conditional updates.
- Never store provider passwords/tokens in fingerprint columns or logs.
- Indexes are added for worker polling and reconciliation queries.

## 7. Writing Instance, Operation, and Outbox in One Transaction

Do not follow a SELECT-then-INSERT pattern without a unique constraint. Two requests can both observe no existing instance.

Safe insert flow:

~~~sql
INSERT INTO broker_service_instance (
    platform_id, instance_id, tenant_id, service_id, plan_id,
    request_fingerprint, fingerprint_version, state
)
VALUES (
    :platform_id, :instance_id, :tenant_id, :service_id, :plan_id,
    :fingerprint, :fingerprint_version, 'PROVISIONING'
)
ON CONFLICT (platform_id, instance_id) DO NOTHING
RETURNING platform_id, instance_id;
~~~

If the insert returns a row, this request won the right to create the instance. Within the same transaction:

1. Generate the operation ID.
2. Generate the stable provider idempotency key.
3. Insert the operation in state QUEUED.
4. Insert the outbox event ProvisionRequested.
5. Commit.

If the insert returns no rows, the request must read the existing instance, compare tenant/service/plan/fingerprint, and decide replay or conflict. With PostgreSQL READ COMMITTED, the subsequent read after an INSERT waits on a unique conflict will see the committed winning transaction; still handle the case where the winner rolls back and an insert could succeed on a subsequent attempt.

Never call the provider before this transaction commits. If a provider call happens before commit, the broker might create a resource without any durable record or outbox entry for recovery.

### Transaction Pseudocode

~~~text
BEGIN

  inserted = INSERT instance ON CONFLICT DO NOTHING

  IF inserted:
      INSERT operation(state = QUEUED)
      INSERT outbox(event = ProvisionRequested)
      COMMIT
      return NEW_OPERATION

  existing = SELECT instance FOR UPDATE

  IF ownership does not match:
      ROLLBACK
      return NOT_FOUND_OR_FORBIDDEN

  IF fingerprint differs:
      ROLLBACK
      return CONFLICT

  operation = SELECT current provision operation

  COMMIT
  return REPLAY(existing, operation)
~~~

SELECT ... FOR UPDATE on the duplicate branch serializes decisions based on the existing record. Design isolation and transaction retries for database serialization/deadlock errors.

## 8. Handling Duplicate Requests by State

Once the instance is found, not every repeated request receives the exact same response body. Decisions depend on the current state and operation.

| Instance state | Operation state | Behavior |
|---|---|---|
| PROVISIONING | QUEUED | Return status of accepted operation |
| PROVISIONING | CLAIMED/RUNNING | Return same operation ID; do not enqueue a new operation |
| PROVISIONING | RECONCILIATION_REQUIRED | Return active operation; let worker reconcile |
| READY | SUCCEEDED | Return existing instance result per OSB contract |
| FAILED | FAILED, provider created no resource | May retry per defined policy |
| FAILED/UNKNOWN | Unknown outcome | Preserve state and reconcile before retrying |
| DEPROVISIONING | Deprovision running | Do not initiate conflicting new provision |
| DELETED | Instance tombstone still active | Apply explicit reprovision/generation policy |

Never create a new provision operation merely because a new request carries a different request ID. Request IDs and correlation IDs aid tracing; they do not define a new provisioning action.

## 9. Worker Claim and Lease

A queue can deliver the same message multiple times. A worker can also die after claiming an operation. Therefore, workers must claim operations atomically with a bounded lease.

Claim example:

~~~sql
UPDATE broker_operation
SET state = 'CLAIMED',
    worker_id = :worker_id,
    lease_until = now() + interval '60 seconds',
    fencing_token = fencing_token + 1,
    attempt_count = attempt_count + 1,
    updated_at = now()
WHERE operation_id = :operation_id
  AND state IN ('QUEUED', 'RETRYABLE')
  AND (lease_until IS NULL OR lease_until < now())
RETURNING operation_id, fencing_token, provider_idempotency_key;
~~~

In a real system, you must also handle operations that are CLAIMED with an expired lease, using a dedicated UPDATE/claim query or FOR UPDATE SKIP LOCKED. A worker proceeds only when the claim succeeds.

Workers must:

- Heartbeat/renew the lease when an operation runs long.
- Retain the fencing token from the claim.
- Validate the fencing token on every result write.
- Never hold a database transaction open while calling the provider.
- Stop writing if the lease has been superseded by another worker.
- Check provider state before retrying side effects after lease expiry.

Leases coordinate workers, but they do not by themselves guarantee a provider side effect runs only once. Provider idempotency and reconciliation remain essential.

## 10. Calling the Provider with a Stable Idempotency Key

The provider adapter receives the operation and the key persisted in the database:

~~~java
public interface PostgreSqlProvider {
    Mono<ProviderResource> createDatabase(
            ProvisionSpec spec,
            String idempotencyKey);

    Mono<Optional<ProviderResource>> findByIdempotencyKey(
            String idempotencyKey);

    Mono<ProviderResource> getByResourceId(String resourceId);
}
~~~

This is an illustrative interface. A specific provider might not support lookup by idempotency key; in that case, use ownership tags/labels or a broker-generated external reference.

Workers never generate a new key per attempt:

~~~java
public Mono<ProviderResource> provision(
        ProvisionOperation operation) {

    return provider.findByIdempotencyKey(
                    operation.providerIdempotencyKey())
            .flatMap(Mono::justOrEmpty)
            .switchIfEmpty(Mono.defer(() ->
                    provider.createDatabase(
                            operation.provisionSpec(),
                            operation.providerIdempotencyKey())));
}
~~~

This snippet is pseudocode showing the flow. In a real implementation, Optional and Mono types should be aligned; lookup errors, timeouts, and not-found responses must be clearly classified. Never treat every lookup error as resource-does-not-exist.

If the provider returns AlreadyExists, the worker must look up and verify the resource. Only when markers, tenant, instance ID, provider account, and configuration match should the resource be attached to the broker instance.

## 11. Reconciliation When the Provider Response Is Lost

This is a mandatory failure mode to test:

1. A worker sends a create request with provider idempotency key K.
2. The provider creates the database.
3. The response is lost or the worker times out.
4. The broker does not know the resource ID.
5. The message is redelivered.
6. The new worker must look up the resource by K or ownership marker before creating again.

Diagram:

~~~mermaid
sequenceDiagram
    participant W1 as Worker A
    participant P as Provider
    participant DB as Broker DB
    participant W2 as Worker B

    W1->>P: Create with stable key K
    P->>P: Create database
    P--xW1: Response lost
    W1->>DB: Mark RECONCILIATION_REQUIRED
    W2->>DB: Claim expired operation
    W2->>P: Lookup by K / ownership marker
    P-->>W2: Existing resource
    W2->>W2: Verify owner and configuration
    W2->>DB: Attach resource ID and mark READY
~~~

Handling branches:

| Lookup Result | Action |
|---|---|
| Resource found, owner and config match | Attach mapping, complete operation |
| Resource still creating | Poll provider operation or retry lookup |
| Not found, provider confirms definitely not created | Call create again with the same key |
| Lookup timeout or eventual consistency | Keep outcome uncertain, retry lookup with bounded attempts |
| Resource has a different owner | Conflict/manual review, do not adopt |
| Resource has same owner but different config | Reconcile per policy or conflict; do not falsely mark READY |

Never automatically delete a resource upon encountering AlreadyExists. That resource might contain live data or belong to another instance.

## 12. Fencing So Stale Workers Cannot Overwrite Results

Suppose worker A claims an operation with fencing token 7 and then pauses. The lease expires; worker B claims the same operation with token 8 and completes it. Later, worker A wakes up and attempts to write an old provider resource ID.

Every result update must guard on the token:

~~~sql
UPDATE broker_operation
SET state = 'SUCCEEDED',
    provider_resource_id = :provider_resource_id,
    updated_at = now()
WHERE operation_id = :operation_id
  AND worker_id = :worker_id
  AND fencing_token = :fencing_token
  AND state IN ('CLAIMED', 'RUNNING');
~~~

If the update affects 0 rows, the worker no longer owns the operation. It must not overwrite the newer state.

The instance mapping must also be protected. Checking fencing on the operation while performing an unconditional UPDATE on the instance could still allow a stale worker to overwrite provider_resource_id. Update the instance and operation in the same transaction with matching fencing/version conditions.

## 13. Spring Application Service for Provision Requests

Define a command independent of the SCOSB request model:

~~~java
public record ProvisionCommand(
        String platformId,
        String tenantId,
        String instanceId,
        String serviceId,
        String planId,
        Map<String, Object> parameters,
        Map<String, Object> context
) {
}

public sealed interface ProvisionDecision {
    record Created(String operationId) implements ProvisionDecision {}
    record ReplayInProgress(String operationId) implements ProvisionDecision {}
    record AlreadyReady(String instanceId) implements ProvisionDecision {}
    record Conflict(String reasonCode) implements ProvisionDecision {}
}
~~~

The application service coordinates repositories inside a reactive transaction:

~~~java
public class ProvisionApplicationService {

    private final TransactionalOperator transaction;
    private final InstanceRepository instances;
    private final OperationRepository operations;
    private final OutboxRepository outbox;
    private final FingerprintService fingerprints;

    public Mono<ProvisionDecision> accept(ProvisionCommand command) {
        String fingerprint = fingerprints.create(command);

        return transaction.transactional(
                instances.insertIfAbsent(command, fingerprint)
                        .flatMap(inserted -> {
                            if (inserted) {
                                return operations.createQueued(
                                                command, fingerprint)
                                        .flatMap(operation ->
                                                outbox.addProvisionRequested(operation)
                                                        .thenReturn(
                                                                new ProvisionDecision.Created(
                                                                        operation.operationId())));
                            }

                            return instances.findForUpdate(
                                            command.platformId(),
                                            command.instanceId())
                                    .flatMap(existing -> {
                                        if (!existing.matchesOwner(command)
                                                || !existing.matchesRequest(fingerprint)) {
                                            return Mono.just(
                                                    new ProvisionDecision.Conflict(
                                                            "INSTANCE_REQUEST_MISMATCH"));
                                        }

                                        return operations.findProvisionForInstance(
                                                        command.platformId(),
                                                        command.instanceId())
                                                .map(this::decisionForExisting);
                                    });
                        })
        );
    }

    private ProvisionDecision decisionForExisting(
            ProvisionOperation operation) {
        return switch (operation.state()) {
            case QUEUED, CLAIMED, RUNNING, RECONCILIATION_REQUIRED ->
                    new ProvisionDecision.ReplayInProgress(
                            operation.operationId());
            case SUCCEEDED ->
                    new ProvisionDecision.AlreadyReady(
                            operation.instanceId());
            default ->
                    new ProvisionDecision.Conflict(
                            "OPERATION_REQUIRES_RECOVERY");
        };
    }
}
~~~

This is an architectural skeleton, not drop-in code. You must add imports, state enums, error handling, database-specific insertIfAbsent, transaction manager wiring, and SCOSB response mapping. In a reactive application, use an appropriate reactive transaction manager/TransactionalOperator; never mix blocking repositories into the event loop.

Never catch a duplicate-key exception and continue using a transaction already marked rollback-only by the database. Use ON CONFLICT DO NOTHING or a fresh transaction to re-read the existing record.

## 14. Mapping Results Back to OSB Responses

The SCOSB adapter converts ProvisionDecision into a response per the supported contract.

| ProvisionDecision | Adapter Handling |
|---|---|
| Created | Return synchronous success or 202 with operation ID depending on provider workflow |
| ReplayInProgress | Return the same in-progress operation; do not emit a new operation |
| AlreadyReady | Return existing instance result per OSB API version |
| Conflict | Return conflict error with a stable error code, without leaking internals |

Points to verify:

- The operation identifier in the response must be the persisted operation.
- dashboard_url is returned only if the offering has a valid value.
- Do not return the provider resource ID unless required by contract.
- Error descriptions must not contain SQL, provider tokens, or secrets.
- Requests missing accepts_incomplete=true must be handled per async capability and OSB API contract.
- The X-Broker-API-Version header is validated against supported versions.

Do not let the adapter make idempotency decisions via separate repository calls. Decisions must live in the application service and be guarded by database constraints.

## 15. Unit Testing Fingerprints and Decisions

Unit tests do not need a real provider or database.

Cases for FingerprintService:

- JSON objects with different key orderings but identical values must produce the same fingerprint.
- Different service IDs must produce different fingerprints.
- Different plan IDs must produce different fingerprints.
- Changes to resource-affecting parameters must produce different fingerprints.
- Changes to trace ID/timestamp must not alter the fingerprint.
- Secrets must not appear in logs or debug output.
- Fingerprint version is persisted with the instance.

Cases for the decision service:

| State | Request | Outcome |
|---|---|---|
| No instance | Valid | Created |
| PROVISIONING | Same fingerprint | ReplayInProgress |
| READY | Same fingerprint | AlreadyReady |
| PROVISIONING | Different fingerprint | Conflict |
| Different tenant | Same instance ID | Do not expose record; reject |
| RECONCILIATION_REQUIRED | Same fingerprint | ReplayInProgress/active reconciliation |

Example:

~~~java
@Test
void sameBusinessPayloadProducesSameFingerprint() {
    var first = commandWithParameters(
            Map.of("storage_gb", 200, "region", "ap-southeast-1"));
    var second = commandWithParameters(
            Map.of("region", "ap-southeast-1", "storage_gb", 200));

    assertThat(fingerprint.create(first))
            .isEqualTo(fingerprint.create(second));
}
~~~

## 16. Integration Testing Against Real PostgreSQL

Use Testcontainers to verify constraints, transactions, and isolation on a database matching the runtime environment.

Requirements:

- Each test starts with a clean database or an isolated transaction fixture.
- Run actual migrations before testing.
- Verify primary key/unique constraints.
- Verify instance, operation, and outbox commit together.
- Simulate an outbox insert failure to verify transaction rollback.
- Verify a second request reads the exact record created by the first request.
- Verify no transaction is held open during provider calls.
- Verify row counts and states after the test finishes.

Testcontainers example:

~~~java
@Testcontainers
@SpringBootTest
class ProvisionPersistenceIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void duplicateInstanceInsertCreatesOnlyOneRow() {
        // Arrange: configure application datasource with container.
        // Act: submit two insertIfAbsent calls for the same platform/instance.
        // Assert: exactly one call inserts; one instance row exists.
    }
}
~~~

This is a skeleton. In your project, use DynamicPropertySource or service connections appropriate for your Spring Boot version to configure the datasource from the container. Tests must run with two genuinely separate connections/transactions to simulate contention; do not merely call the repository sequentially inside a single transaction.

## 17. Concurrency Testing for Identical Requests

The core test sends many concurrent requests with the same instance ID and fingerprint.

Scenario:

- Spawn 30 or 50 worker request threads.
- Use a CountDownLatch to synchronize the start time.
- Each request uses the same platform_id, instance_id, tenant, service, plan, and parameters.
- Execute through the application service or HTTP endpoint.
- Wait for all results.
- Query the database and fake provider to count side effects.

Mandatory outcomes:

| Object | Expected Count |
|---|---:|
| Instance record | 1 |
| Provision operation representing the request | 1 |
| Outbox event ProvisionRequested | 1 |
| Provider create effect | 1 |
| Provider resource | 1 |
| Accepted/replayed requests | All converge to that same operation |

HTTP responses do not have to be byte-for-byte identical if the initial request and a retry traverse two different states. The requirement is that every response obeys the contract and creates no second operation or resource.

Test skeleton example:

~~~java
@Test
void concurrentIdenticalRequestsCreateOneOperation() throws Exception {
    int callers = 30;
    var ready = new CountDownLatch(callers);
    var start = new CountDownLatch(1);
    var executor = Executors.newFixedThreadPool(callers);

    try {
        var futures = IntStream.range(0, callers)
                .mapToObj(index -> executor.submit(() -> {
                    ready.countDown();
                    start.await();
                    return provisionService.accept(command())
                            .block(Duration.ofSeconds(10));
                }))
                .toList();

        ready.await();
        start.countDown();

        var decisions = new ArrayList<ProvisionDecision>();
        for (var future : futures) {
            decisions.add(future.get(10, TimeUnit.SECONDS));
        }

        assertThat(decisions).hasSize(callers);
        assertThat(instanceRepository.count()).isEqualTo(1);
        assertThat(operationRepository.provisionCount()).isEqualTo(1);
        assertThat(outboxRepository.provisionEventCount()).isEqualTo(1);
    } finally {
        executor.shutdownNow();
    }
}
~~~

For reactive APIs, import java.time.Duration and block with a timeout on the test thread so the Future receives the actual ProvisionDecision. Only use block in the test harness; never use block on the production reactive request path. Use a database container and thread-safe fake provider so the test reflects real concurrency.

## 18. Concurrency Testing for Conflicting Requests

Next, send two groups of requests with the same instance ID but different plans or parameters:

- Group A requests plan-standard.
- Group B requests plan-small.
- Both start simultaneously.
- One request wins the right to create the instance; the other must detect the fingerprint mismatch.

Outcomes:

- Only one instance record exists.
- Only one request is allowed to create an operation.
- The other request receives a conflict per contract.
- The provider receives only one create call with the winning request's plan.
- No silent plan overwrite occurs.
- Final correctness does not depend on which request wins first.

Do not hardcode that plan-standard always wins. The test must accept either request winning, while requiring that the database state, operation, and provider spec stay consistent with the winning request.

## 19. Testing Workers on Repeated Message Delivery

Simulate the queue delivering the same event two or more times:

1. Worker A claims the operation.
2. Worker A calls the fake provider.
3. The queue redelivers the event.
4. Worker B attempts to claim while A's lease is still valid.
5. Worker B must fail to claim.
6. When the lease expires, a new worker claims with a new fencing token.
7. The new worker looks up the provider before recreating.
8. The fake provider has only one resource for the stable key.

Checks:

- Provider create count is one when provider idempotency is supported.
- Provider lookup count increments during reconciliation.
- The operation never has two concurrent valid owners.
- Stale workers cannot write once the fencing token changes.
- Final state is READY/SUCCEEDED if the resource passes verification.

## 20. Fault Injection: Provider Creates Resource but Response Is Lost

This is the most important test to distinguish database idempotency from external side-effect idempotency.

The fake provider must support the scenario:

~~~text
create(key=K):
  if K does not exist:
      create resource R
      store K -> R
      throw TimeoutException after storing
  if K exists:
      return existing resource R
~~~

Test steps:

1. Worker sends create with key K.
2. Fake provider creates resource R but throws a timeout.
3. Broker marks the operation RECONCILIATION_REQUIRED or an uncertain-outcome state.
4. Worker retries/recovers.
5. Worker looks up by K.
6. Fake provider returns R.
7. Broker verifies ownership and configuration.
8. Broker persists provider_resource_id=R and marks operation SUCCEEDED.
9. No second resource R2 exists.

If the provider does not support idempotency tokens, the fake provider must simulate lookup via ownership markers. Without reliable tokens, markers, or lookup APIs, document the limitation and require manual reconciliation; never assume the broker can guarantee exactly-once execution.

## 21. Testing Lease Expiration and Fencing

Use two simulated workers:

| Time | Worker A | Worker B |
|---|---|---|
| T1 | Claim token 10 | Not claimed |
| T2 | Starts provider call, gets paused | Not claimed |
| T3 | Lease A expires | Claim token 11 |
| T4 | Resumes execution | Lookup/reconcile provider |
| T5 | Attempts write with token 10 | Writes result with token 11 |
| Result | Updates 0 rows | Update succeeds |

The test must prove Worker A cannot overwrite B's result. Fencing tokens must increase monotonically within the scope of an operation and be checked inside the UPDATE statement.

## 22. Testing the HTTP Contract Through SCOSB

In addition to application service tests, run tests through OSB endpoints to verify adapter mapping.

Cases:

| ID | Request | Expected Result |
|---|---|---|
| HTTP-001 | First PUT, async provider, accepts_incomplete=true | 202 and operation ID |
| HTTP-002 | Repeated PUT while operation is running | Same operation ID |
| HTTP-003 | Repeated PUT after READY | Idempotent result per OSB contract |
| HTTP-004 | PUT with same instance ID but different plan | 409 or version-compliant conflict response |
| HTTP-005 | Missing/unsupported API version | Error response per contract |
| HTTP-006 | Tenant does not own instance | Rejected without leaking data |
| HTTP-007 | Provider timeout with unknown outcome | Operation retained for reconciliation |
| HTTP-008 | Invalid request parameters | Validation error, provider not called |

Use WebTestClient or the corresponding HTTP integration tool. Verify status, body, operation ID, database rows, and provider call counts.

## 23. Checking Observability

Safe idempotency must be observable in production.

Suggested metrics:

| Metric | Meaning |
|---|---|
| broker_provision_requests_total | Total provision requests |
| broker_provision_replays_total | Requests identified as retries |
| broker_provision_conflicts_total | Requests with same instance ID but different fingerprint |
| broker_provider_create_total | Calls to provider create |
| broker_provider_already_exists_total | Provider reported resource already exists |
| broker_reconciliation_total | Number of reconciliations |
| broker_operation_lease_expired_total | Expired operation leases |
| broker_operation_duration_seconds | Operation duration |
| broker_outbox_backlog | Unpublished events |
| broker_orphan_resource_total | Resources needing reconciliation |

Metric labels should have bounded cardinality such as service ID, operation type, and provider type. Never use instance ID, tenant ID, request fingerprint, or secrets as labels due to cardinality and data leakage.

Logs can record:

~~~text
event=provision_replayed
platform_id=cf-prod
instance_id=instance-orders-100
operation_id=provision-op-100
fingerprint_version=1
decision=IN_PROGRESS
correlation_id=trace-abc
~~~

Never log raw parameters, passwords, provider tokens, or entire request bodies. For conflict requests, log an error code and correlation ID sufficient for investigation.

## 24. End-to-End Dry Run Scenario

After completing the code, execute in order:

1. Register the test broker on the platform or call OSB endpoints directly in an integration environment.
2. Fetch the catalog and confirm service/plans.
3. Send a valid provision request for instance-orders-100.
4. Resend the exact same request concurrently multiple times.
5. Verify all requests converge to the same operation/instance.
6. Poll last_operation until the operation finishes.
7. Resend the request after the instance is READY.
8. Send a request with the same instance ID but a different plan.
9. Verify conflict and no provider side effects.
10. Run the provider create-success-response-lost fault injection.
11. Restart a worker while an operation is running.
12. Verify reconciliation finishes without creating a second resource.
13. Run deprovision if the environment allows.
14. Verify the provider resource was handled properly and database state is consistent.

Example endpoint call using curl:

~~~bash
curl -i -X PUT \
  "https://broker.example.test/v2/service_instances/instance-orders-100?accepts_incomplete=true" \
  -H "Content-Type: application/json" \
  -H "X-Broker-API-Version: 2.17" \
  -H "Authorization: Bearer $BROKER_TOKEN" \
  --data @provision-request.json
~~~

In a real environment, tokens must be retrieved from a secret store and never placed in shell history or shared logs. Send repeated requests with the exact same payload; for concurrency tests, use a test script or synchronized test harness instead of running sequentially by hand.

## 25. Definition of Done

The capstone is considered complete only when evidence exists for all of the following conditions.

### Data Correctness

- [ ] Unique constraints protect instance keys.
- [ ] Identical request fingerprints are recognized as replays.
- [ ] Requests with the same instance ID but different fingerprints trigger conflicts.
- [ ] Instance, operation, and outbox commit atomically.
- [ ] Operations carry stable provider idempotency keys.
- [ ] Worker claims use leases and fencing/versioning.
- [ ] Provider resources carry ownership markers or an equivalent lookup mechanism.
- [ ] Uncertain outcomes pass through reconciliation before retrying.

### Concurrency Testing

- [ ] 30 or 50 concurrent identical requests create only one instance.
- [ ] Only one provision operation and one outbox event exist.
- [ ] Provider create creates only one resource.
- [ ] Requests with different plans/parameters do not overwrite the winning request.
- [ ] Queue duplicates do not trigger a second side effect.
- [ ] Stale workers cannot overwrite a newer worker's results.
- [ ] Provider resource creation with a lost response recovers safely.

### OSB Contract and Operations

- [ ] HTTP responses match the OSB API version.
- [ ] In-flight retry requests receive the active operation.
- [ ] Conflicting requests do not leak tenant or provider metadata.
- [ ] last_operation accurately reflects operation state.
- [ ] Metrics distinguish replays, conflicts, provider duplicates, and reconciliations.
- [ ] Logs contain no secrets or raw sensitive parameters.
- [ ] Runbooks exist for handling AlreadyExists and manual reconciliation.

## 26. Mistakes to Avoid

**Using only synchronized or in-JVM locks.** Brokers run multiple replicas; a lock in one process does not protect against requests hitting another replica. Use database unique constraints/transactions and proper coordination.

**SELECT before INSERT.** Two concurrent requests can both observe no existing row. The database must enforce uniqueness.

**Creating a new operation per HTTP retry.** A different request ID does not mean a different business intent. Replays must return the active operation.

**Fingerprinting raw JSON.** Key ordering, timestamps, or trace IDs can make identical requests look different. Canonicalize business fields.

**Generating a new provider key on every attempt.** The provider will treat retries as brand-new creates. Keys must be stable per operation.

**Holding transactions open during provider calls.** This holds locks and connections too long and still cannot provide ACID transactions across the database and provider.

**Treating AlreadyExists as immediate success.** The resource may belong to another tenant. Ownership and configuration must be verified.

**Treating timeouts as definite failures.** The provider may have created the resource. Transition to reconciliation when the outcome is unknown.

**Testing only sequentially.** Race conditions surface only when requests genuinely contend across multiple transactions/connections.

**Only mocking repositories.** Mocks do not test unique constraints, isolation levels, deadlocks, or transaction rollbacks. Integration tests with a real database are required.

**Ignoring worker leases and fencing.** At-least-once queue delivery can cause multiple workers to process the same operation concurrently.

## 27. Recommended Implementation Roadmap

Break the capstone into small milestones so each part can be reviewed:

| Milestone | Work | Evidence |
|---|---|---|
| 1. Baseline | Reproduce the race with two concurrent requests | Failing test prior to fix |
| 2. Data model | Add unique constraints and fingerprints | Migrations and repository tests |
| 3. Atomic acceptance | Persist instance, operation, outbox in a transaction | Integration tests |
| 4. Replay decision | Distinguish replays and conflicts | Unit/HTTP contract tests |
| 5. Worker safety | Claim, lease, heartbeat, fencing | Worker concurrency tests |
| 6. Provider safety | Stable key, ownership marker, lookup | Provider adapter tests |
| 7. Recovery | Timeout after side effect and reconciliation | Fault injection tests |
| 8. Verification | Run load/concurrency tests and review metrics | Test report, Definition of Done |

In Milestone 1, keep the race-reproducing test as a regression test. Do not delete the old failing test once the new code turns green; that test serves as proof the root cause was fixed.

## 28. Handover Package

Upon completing the capstone, prepare artifacts for reviewers to evaluate:

- Diagrams of the request path and worker path.
- Descriptions of instance keys, fingerprints, and provider idempotency keys.
- Database migrations and constraints.
- Replay/conflict rules by operation state.
- Provider adapter contract and ownership markers.
- Test reports for identical requests and conflicting requests.
- Test reports for provider timeouts/lost responses.
- Test reports for worker leases/fencing.
- Sample metrics and redacted logs.
- Reconciliation runbook and Definition of Done.

Never include access tokens, passwords, secret responses, or real tenant data in the handover package. Use fixtures and mock identifiers.

## Conclusion

The capstone requires building a provision flow resilient to repeated requests, concurrent requests, duplicate queue deliveries, and provider timeouts. The solution coordinates instance keys, request fingerprints, unique constraints, transactions/outbox, operation states, worker leases/fencing, and provider idempotency/reconciliation. Tests must run across multiple real transactions/connections to prove that identical requests converge to a single operation, conflicting requests are rejected, and the provider holds only one verified resource. With Spring Cloud Service Broker, this forms the foundation for preserving the OSB API contract and accurate service instance state even when platforms retry or external infrastructure fails to respond in time.

## References

- [Open Service Broker API Specification](https://github.com/openservicebrokerapi/servicebroker/blob/master/spec.md) — provisioning, asynchronous operations, and service instance lifecycle.
- [Spring Cloud Open Service Broker Reference Documentation](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/reference/) — service abstractions and request/response models.
- [PostgreSQL — INSERT](https://www.postgresql.org/docs/current/sql-insert.html) — ON CONFLICT and uniqueness handling.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html) — row-level locks and concurrency control.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — isolation and concurrent transaction behavior.
- [Transactional Outbox pattern](https://microservices.io/patterns/data/transactional-outbox.html) — persisting database state and events in the same transaction.
- [AWS — Making requests idempotent](https://docs.aws.amazon.com/ec2/latest/devguide/ec2-api-idempotency.html) — idempotency tokens in provider APIs.
- [Kubernetes — Leases](https://kubernetes.io/docs/concepts/architecture/leases/) — lease coordination.
- [Testcontainers for Java](https://java.testcontainers.org/) — integration testing with PostgreSQL and real dependencies.
- [Project Reactor Reference Guide](https://projectreactor.io/docs/core/release/reference/) — composition, retries, and reactive error handling.
