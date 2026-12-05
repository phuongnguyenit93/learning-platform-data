# Synchronous binding, asynchronous binding, and responding to duplicate creation requests

In the Open Service Broker API (OSB API), the binding operation grants connection information and access permissions so a consumer can use a provisioned service instance. The platform sends a binding creation request to the broker, the broker creates or identifies an access identity at the provider, and then returns credentials to the consumer.

When implementing with Spring Cloud Open Service Broker, distinguish two concepts: **how processing works inside the application** and **the OSB API response contract**. The handler can use Reactor, call providers with asynchronous I/O, coordinate multiple steps, or wait for a provider operation. However, the binding creation operation under the standard OSB API contract must return the complete binding result within the current request; you cannot arbitrarily return an async-accepted response and expect the platform to call last operation as with provision, update, or deprovision.

This lesson explains synchronous binding creation, organizing asynchronous work inside the broker, handling timeouts and duplicate requests, and ensuring the same binding ID does not generate multiple unintended credentials or access grants.

## 1. Binding creation flow and response contract

After provisioning succeeds, a service instance can be used by multiple consumers. Each consumer needs its own binding so the broker can grant the right access permissions and revoke them independently.

For example, a PostgreSQL instance serves three applications. The broker creates separate roles for `order-service`, `reporting-service`, and `migration-job`. Each role has different permissions; when `reporting-service` is removed, the broker revokes only that application's binding.

OSB API v2 uses the endpoint:

~~~http
PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}
Content-Type: application/json
Accept: application/json
~~~

Illustrative request:

~~~json
{
  "service_id": "postgres-service",
  "plan_id": "postgres-standard-v1",
  "app_guid": "app-orders-123",
  "bind_resource": {
    "app_guid": "app-orders-123"
  },
  "parameters": {
    "database_name": "orders",
    "role": "read-write"
  },
  "context": {
    "platform": "cloud-foundry",
    "organization_guid": "org-commerce",
    "space_guid": "space-production"
  }
}
~~~

The broker looks up the instance by `instance_id`, validates the service and plan, checks the consumer and parameters, and creates access permissions at the provider. The response contains credentials or binding fields appropriate for the service type.

On the first successful creation, the broker returns a binding creation response per OSB API, typically HTTP `201 Created`. When the same binding already exists and the duplicate request has the same semantics, the broker returns HTTP `200 OK` with the original binding result. If `binding_id` has already been used for a request with incompatible parameters or consumer, the broker returns an HTTP `409 Conflict` per the OSB API contract.

The crucial point is that the duplicate response must represent the exact binding already created. Never create a new user or a new password simply because the platform resent the request after losing the initial response.

## 2. Protocol-level synchronicity vs. application-internal asynchronicity

The word "asynchronous" can refer to two different behaviors.

**Protocol-level asynchronicity** means the broker replies that the operation was accepted but is not yet complete, along with an operation identifier for the platform to query status later. The OSB API has this mechanism for certain lifecycle operations such as provision, update, and deprovision via `accepts_incomplete` and `last_operation`.

**Implementation-level asynchronicity** means the application uses non-blocking I/O, Reactor, `CompletableFuture`, message queues, or workers to carry out internal steps. The HTTP request still completes only when the handler returns a valid binding response.

For standard OSB API create binding, keep the response contract synchronous. A Spring handler can return `Mono`, yet `Mono` does not automatically turn binding into an async OSB operation. The framework waits for `Mono` to emit `CreateServiceInstanceBindingResponse` or an error before completing the HTTP response.

| Approach | Example | Behavior toward platform |
|---|---|---|
| Fully synchronous | Provider creates user quickly and returns credentials immediately | Handler returns response once binding is ready |
| Reactive/non-blocking | Calls provider API via WebClient and composes `Mono` | Still returns binding response within the current request |
| Provider has its own operation | Provider returns an operation ID; broker polls or receives internal callback | Handler waits until binding result or error within request bounds |
| Internal worker | Offloads sub-steps to a queue while handler waits for the step required to obtain credentials | Does not return a fake success response when binding is not ready |
| Custom extension | Platform and broker agree on a different protocol | Use only when both sides explicitly support it; do not treat as portable OSB behavior |

Never transplant the async model of provision directly onto binding. If the broker returns `202 Accepted` or an arbitrary operation ID for binding and expects the platform to call `last_operation`, a standard OSB platform may have no idea how to handle that response.

## 3. Steps in a binding request

A create binding workflow should be divided into clear steps:

1. Read the instance and confirm it has provisioned successfully.
2. Match `service_id`, `plan_id`, and `bindable` capability.
3. Validate `app_guid`, `bind_resource`, `context`, and `parameters`.
4. Normalize the request and compute a fingerprint.
5. Atomically reserve the `(instance_id, binding_id)` pair.
6. If the binding already exists, check the fingerprint and return the existing result.
7. If it is a new binding, call the provider adapter to create the principal or access grant.
8. Save the provider binding ID and store credentials securely.
9. Transition the binding to the `ACTIVE` state.
10. Build the response containing required credentials and return it to the platform.

The reservation, result persistence, and provider invocation steps must be designed to withstand duplicate requests, concurrent requests, and mid-flight failures. Do not simply check whether a binding exists before creating a user, as two concurrent requests can both pass the check.

## 4. Designing binding state and data

The broker needs durable state persistence to recover after process restarts. An internal model may include:

| Attribute | Purpose |
|---|---|
| instanceId | Bound service instance |
| bindingId | Binding identifier sent by the platform |
| serviceId, planId | Validated service and plan |
| consumerId | Corresponding app or consumer |
| requestFingerprint | Detects duplicate requests and conflicts |
| providerBindingId | User, role, or permission ID at the provider |
| credentialSecretRef | Secret reference in the secret manager |
| state | Internal processing state |
| createdAt, updatedAt | Creation and update timestamps |
| failureCode | Safe error code for reconciliation |

The following internal states can be used:

~~~mermaid
stateDiagram-v2
    [*] --> RESERVED
    RESERVED --> CREATING
    CREATING --> ACTIVE
    CREATING --> FAILED
    CREATING --> UNKNOWN
    UNKNOWN --> ACTIVE: reconcile found created binding
    UNKNOWN --> FAILED: reconcile confirms no binding
    FAILED --> CREATING: controlled retry
    ACTIVE --> REVOKING
    REVOKING --> REVOKED
~~~

This is the broker application's state machine, not mandatory standard states in the OSB API response. The platform receives only the final binding result or an error for the current request; intermediate states are used by the broker for coordination.

Place a unique constraint on the `(instanceId, bindingId)` pair. If the system mandates globally unique binding IDs across the entire broker, a broader constraint can be used, provided it aligns with how the platform identifies bindings. In the common model, a composite key scoped by instance accurately reflects the endpoint scope.

Do not store plaintext passwords in the binding table. Store `credentialSecretRef` pointing to a secret manager or data encrypted via key management. Metadata and secrets should have separate access controls, audits, and lifecycles.

## 5. Idempotency: recognizing duplicate requests

The platform may retry when responses are lost, gateways time out, or connections drop. The broker must recognize duplicate requests and return the same result.

Compute the fingerprint from data that affects the binding:

- `instanceId` and `bindingId`.
- `serviceId` and `planId`.
- Consumer identity such as `appGuid` if present.
- Normalized `bind_resource`.
- Normalized `parameters`.
- `context` including only attributes that genuinely affect permissions or configuration.

Do not include trace IDs, request timestamps, or headers that change per retry in the fingerprint. If defaults apply, normalize them before hashing so two semantically identical requests produce the same fingerprint.

Processing rules:

| Scenario | Behavior |
|---|---|
| Binding does not exist | Reserve and begin creation |
| Binding `ACTIVE`, same fingerprint | Return stored response, HTTP 200 |
| Binding `ACTIVE`, different fingerprint | Return HTTP 409 Conflict |
| Binding `CREATING`, same fingerprint | Join waiting on the current result within request bounds; do not call provider a second time |
| Binding `CREATING`, different fingerprint | Return conflict; do not alter the running binding |
| Binding `FAILED` | Reconcile before deciding on a safe retry |
| Binding `REVOKED` | Do not auto-reactivate old permissions; handle per ID and lifecycle policy |

If the same binding ID is sent with different parameters, do not overwrite the existing binding. The platform must use a new binding ID if it wants to create another binding with a different configuration.

### Why preserve the exact credentials on retry?

Suppose on the first attempt the provider creates user `db_orders_01` and password `P1`. The broker saved the secret, but the response was lost in transit. The platform resends the same request.

If the broker creates a new user with password `P2`, the platform might receive `P2` while another consumer already received `P1` or the provider still retains the old user. As a result, two access grants coexist for a single binding ID.

The right approach is to retrieve the stored secret for the current binding and return a response equivalent to the first attempt. If the secret cannot be retrieved, the broker must handle the internal error and reconciliation; never silently generate new credentials under the same binding ID.

## 6. Handling two concurrent requests

Checking existence as two separate steps is unsafe:

~~~text
Request A: SELECT binding -> not found
Request B: SELECT binding -> not found
Request A: CREATE provider user
Request B: CREATE provider user
Request A: INSERT binding
Request B: INSERT binding -> duplicate key
~~~

Even though the database ultimately has only one record, the provider may have created two users. Therefore, reserve the ID before calling the provider.

One strategy:

1. Open a short transaction.
2. Insert the binding in `RESERVED` state with the fingerprint.
3. Unique constraint guarantees only one request wins.
4. Commit the reservation.
5. Winning request calls the provider.
6. Losing request reads the existing record and compares fingerprints.
7. If same fingerprint and still processing, losing request waits for the current result within a bounded window.
8. If already `ACTIVE`, losing request retrieves the secret and returns a duplicate response.
9. If different fingerprint, return 409.

Do not hold a database transaction or row lock open across the HTTP call to the provider. Doing so increases lock hold times and can cause contention when the provider is slow.

Sequence diagram:

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant A as Broker node A
    participant B as Broker node B
    participant DB as Binding database
    participant S as Provider/Secret manager

    P->>A: PUT binding-123
    P->>B: Retry PUT binding-123
    A->>DB: Reserve ID + fingerprint
    B->>DB: Reserve same ID
    DB-->>A: Reservation created
    DB-->>B: Unique conflict
    B->>DB: Read existing reservation
    DB-->>B: Same fingerprint, CREATING
    A->>S: Create provider principal
    S-->>A: Principal + credentials
    A->>S: Store credentials securely
    S-->>A: Secret reference
    A->>DB: Mark ACTIVE
    DB-->>A: Saved
    A-->>P: 201 + binding response
    B->>DB: Read ACTIVE binding
    B->>S: Retrieve same credentials
    S-->>B: Original credentials
    B-->>P: 200 + equivalent response
~~~

If request B cannot wait for request A to finish within the allowed timeout, the broker can return a transient error so the platform retries with the same binding ID. Do not return a success response when credentials are not yet ready, and do not start a second provider creation.

## 7. Synchronous implementation with Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides `ServiceInstanceBindingService` to handle binding creation requests. The handler typically returns `Mono<CreateServiceInstanceBindingResponse>`. `Mono` is a reactive type; the framework waits for the publisher to complete in order to produce the HTTP response.

An illustrative skeleton:

~~~java
@Service
public class DatabaseBindingService
        implements ServiceInstanceBindingService {

    private final BindingCoordinator coordinator;

    public DatabaseBindingService(BindingCoordinator coordinator) {
        this.coordinator = coordinator;
    }

    @Override
    public Mono<CreateServiceInstanceBindingResponse>
            createServiceInstanceBinding(
                CreateServiceInstanceBindingRequest request) {

        return Mono.defer(() -> coordinator.create(request))
            .map(result ->
                CreateServiceInstanceBindingResponse.builder()
                    .credentials(result.credentials())
                    .build()
            );
    }
}
~~~

This is a directional skeleton. Interface signatures, request accessors, and response builders must be verified against the exact Spring Cloud Open Service Broker version in the project. `BindingCoordinator`, `BindingResult`, and repositories are application-defined abstractions.

The handler should not contain SQL, password generation logic, database role creation commands, or complex retry handling. Those belong in the coordinator and provider adapter.

Do not call `subscribe()` inside the handler. Subscribing manually can cause the handler to return a response before work finishes, detaches errors from the request, and strips the framework of reactive lifecycle control. Return `Mono` for the framework to execute the processing chain.

## 8. Organizing asynchronous I/O inside binding

The provider adapter can use `WebClient` or a reactive SDK to perform non-blocking I/O. Example:

~~~java
public Mono<ProviderBinding> createPrincipal(
        CreateBindingCommand command) {

    return webClient.post()
        .uri("/resources/{resourceId}/bindings",
             command.providerResourceId())
        .header("Idempotency-Key", command.idempotencyKey())
        .bodyValue(command.toProviderRequest())
        .retrieve()
        .bodyToMono(ProviderBinding.class)
        .timeout(Duration.ofSeconds(8));
}
~~~

The example above illustrates `WebClient`; the endpoint, header, and response are hypothetical provider APIs. Timeouts must be based on SLAs and the request time budget; do not copy illustrative numbers into production.

If the provider SDK has only a blocking API, isolate that call in the adapter and run it on a scheduler dedicated to blocking I/O. Do not call `block()` on an event-loop thread. If there are multiple I/O steps, compose them with `Mono`/`Flux` and keep error flows explicit.

Coordinator example:

~~~java
public Mono<BindingResult> create(
        CreateServiceInstanceBindingRequest request) {

    return commandFactory.from(request)
        .flatMap(bindingRepository::reserve)
        .flatMap(reservation -> {
            if (reservation.isExisting()) {
                return replayService.loadExistingResult(reservation);
            }

            return provider.createPrincipal(reservation.command())
                .flatMap(providerBinding ->
                    secretStore.store(
                            reservation.bindingId(),
                            providerBinding.credentials())
                        .flatMap(secretRef ->
                            bindingRepository.markActive(
                                reservation,
                                providerBinding.providerBindingId(),
                                secretRef)
                        )
                        .thenReturn(
                            resultFactory.from(providerBinding))
                )
                .onErrorResume(error ->
                    failureCoordinator.handle(
                        reservation, error));
        });
}
~~~

This is pseudocode showing the business sequence. In a real implementation, handle the reservation transaction, `CREATING` state, and saving the provider result and secret so recovery is possible if one step fails.

### When the provider returns an operation ID

Some providers do not create a principal immediately, instead returning an operation ID for their internal task. The broker can poll the provider or receive a callback to wait for credentials.

Possible implementation:

1. Call the provider to create the binding.
2. Receive `providerOperationId` and save it on the binding record.
3. Poll status with bounded backoff or wait for an authenticated callback.
4. When the provider reports completion, retrieve credentials.
5. Store the secret and mark the binding `ACTIVE`.
6. Return the OSB response to the waiting request if still within the time limit.
7. If timeout is exceeded, transition the binding to a state requiring reconciliation and return an appropriate transient error; do not return fake success.

This is internal asynchronicity. The OSB platform still receives the final binding outcome through the current request or receives an error to retry.

## 9. Timeouts and indeterminate outcomes

A timeout does not prove the provider failed to create the binding. The provider may have created the user while the response was lost. If the broker resends the creation command without looking it up, a single binding could create multiple principals.

When encountering a timeout:

- Keep the binding in `CREATING` or `UNKNOWN` state.
- Look up the provider by a stable external reference tied to `instanceId` and `bindingId`.
- If the provider resource already exists, fetch the result and continue saving the secret.
- If the provider confirms it was not created, retry with the old idempotency key.
- If indeterminate, retain the state for reconciliation and do not silently create a new binding with a different ID.

If the provider creates the principal successfully but the secret manager fails, the broker must have a compensating workflow. You can retry storing the credentials if still in secure memory or if the provider allows re-reading them. If unrecoverable, revoke the newly created principal and mark failed after confirming revocation. Never write secrets to logs for manual recovery.

## 10. Storing and replaying responses safely

OSB requires duplicate binding creation requests to receive the result corresponding to the already-created binding. Because the response can contain passwords or tokens, the broker must plan how to replay it.

A common design:

- Binding metadata is stored in the database.
- Credentials are stored in a secret manager or encrypted via envelope encryption.
- The database stores only `credentialSecretRef` and necessary metadata.
- The secret manager authorizes reads by service identity and binding ownership.
- Every response replay verifies instance, binding, and tenant.
- Secrets emit an audit event when read to serve a response.

A password hash cannot reconstruct a response containing the original password. If the provider shows the secret only once, the broker must store the secret securely before returning the initial response. If storing the secret fails and the provider does not allow retrieval, a recovery or revocation mechanism is needed; never return a brand-new password under the same binding ID as if it were the original result.

Illustrative response:

~~~json
{
  "credentials": {
    "uri": "postgres://orders_app:secret-value@db.example.internal:5432/orders",
    "username": "orders_app",
    "password": "secret-value",
    "database": "orders"
  }
}
~~~

`credentials` is a broker-defined object for the service. Do not write the full response into logs, tracing spans, metric labels, or exceptions. When logging is needed, log only `bindingId`, `instanceId`, provider request ID, and sanitized error codes.

## 11. Responses for duplicate request scenarios

Common cases:

| Scenario | Response/behavior |
|---|---|
| New binding and created successfully | HTTP 201 with binding response |
| Binding already `ACTIVE`, same request | HTTP 200 and response equivalent to original result |
| Binding ID exists, request has different parameters/consumer | HTTP 409 Conflict |
| Instance does not exist | Error per OSB contract, do not call provider |
| Instance not ready | Error matching instance state |
| Two identical concurrent requests | Only one provider creation; the other waits or replays |
| Duplicate request arrives while binding is creating | Join same progress or return transient error to retry |
| Provider timeout, unclear outcome | Reconcile; do not create another principal |
| Binding already revoked | Do not replay old credentials; apply lifecycle and ID policy |

Exact HTTP status codes must be mapped according to the OSB API version and framework in use. This table outlines expected contract-level behavior and does not replace verifying response mapping for your library version.

## 12. Security and access control in bindings

Binding grants permissions to a consumer, so credentials must follow least privilege:

- Create a dedicated principal per binding if the provider supports it.
- Restrict permissions by database, schema, bucket, queue, vhost, or resource scope.
- Use passwords/tokens generated from a cryptographically secure random source.
- Transmit secrets over TLS and store them in a secret manager.
- Do not use provider administrative accounts as application credentials.
- Authenticate consumer and tenant using the platform's trusted identity.
- Do not treat `app_guid` or `context` in the request as standalone proof of authorization.
- Revoke the principal at the provider on unbind.
- Delete or disable secrets after permissions have been revoked per policy.
- Audit creation, retrieval, and revocation of credentials.

If the service supports multiple binding types such as application binding, route service, or volume binding, validate capabilities and corresponding response fields. Return only the credentials or metadata needed by the consumer and platform.

## 13. Testing synchronous, asynchronous, and idempotency behavior

A test suite should verify HTTP contracts, database state, secret store, and provider side effects.

| Scenario | Outcome to verify |
|---|---|
| Valid binding | Returns 201 and valid credentials |
| Retry same binding ID and fingerprint | Returns 200, same provider principal and credentials |
| Retry with different parameters | Returns 409, does not alter existing binding |
| Two identical concurrent requests | Only one provider creation is executed |
| Two concurrent requests with different fingerprints | One request reserves; the other gets conflict |
| Fast reactive provider I/O completes | `Mono` emits final response |
| Provider returns operation ID | Handler waits for result within internal timeout |
| Provider timeout before creation | Controlled retry |
| Provider timeout after possible creation | Reconcile before retrying |
| Secret manager failure | Recovers result or compensatingly revokes principal |
| Broker restart while `CREATING` | Reconciliation continues or determines outcome |
| Binding `ACTIVE` but response lost | Retry returns equivalent response |
| Binding `REVOKED` | Does not replay old secret |
| Logs and traces | Contain no passwords/tokens |

Use provider test doubles to simulate success responses, rate limits, and timeouts before and after side effects. For concurrency tests, run multiple simultaneous requests with the same binding ID and assert that the actual number of principals at the provider is only one.

Beyond unit tests, include contract tests verifying status codes, response bodies, headers, and errors per the OSB API version the broker claims to support. Replay tests must assert that returned credentials match the original secret, rather than merely comparing HTTP status codes.

## 14. Common mistakes

**Confusing `Mono` with an OSB asynchronous operation.** `Mono` is a reactive programming mechanism. The framework still waits for `Mono` to complete to return the binding's HTTP response.

**Returning `202` and waiting for the platform to call `last_operation`.** Standard binding does not share the async provision/update/deprovision flow. Implement custom response styles only when an extension and explicit compatibility agreement exist.

**Creating new credentials for retry requests.** This ties one binding ID to multiple access grants. Persist and replay the exact same result.

**Checking existence without reserving.** Two concurrent requests can both create principals. Use a unique constraint and reservation before side effects.

**Returning success when the provider has only accepted the operation.** Credentials may not exist yet. The handler returns the binding response only once required data is ready.

**Treating timeouts as guaranteed failures.** The provider may already have created the user. Look up by external reference and reconcile before sending a new command.

**Not storing the secret before the first response.** If the response is lost and the provider returns the secret only once, the broker cannot replay the original result. Save the secret securely before marking the binding `ACTIVE`.

**Calling `subscribe()` inside the handler.** This detaches side effects from the request lifecycle and makes errors hard to control. Return `Mono` for the framework to manage.

## 15. Implementation principles in Spring Cloud Service Broker

Keep `createServiceInstanceBinding()` as the entry point receiving OSB requests and delegate business logic to `BindingCoordinator`. The coordinator validates the instance and consumer, normalizes the fingerprint, reserves the binding ID, handles existing requests, calls the provider adapter, and stores credentials securely. The repository needs a unique constraint to protect against concurrency; the secret manager must support secure retrieval when replaying responses.

Use Reactor or an async SDK to avoid blocking threads when calling the provider, while still completing the binding contract within the current request. If the provider has a long-running operation, the broker can poll or receive an internal callback within a time limit; if it cannot finish, keep a state requiring reconciliation and return an appropriate retryable error. Never return success without credentials.

For duplicate requests, the same binding ID and same fingerprint must receive the created result; the same ID with different content must be rejected with a conflict. For concurrent requests, only one execution may create side effects at the provider. These principles keep bindings safely retryable, protect credentials, and preserve state consistency across the platform, broker, and provider.
