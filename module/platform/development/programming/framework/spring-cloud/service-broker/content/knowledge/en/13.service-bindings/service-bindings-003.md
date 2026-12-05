# Implementing createServiceInstanceBinding() in ServiceInstanceBindingService

In the Open Service Broker API (OSB API), binding is the operation that grants access information so an application or consumer can use a provisioned service instance. With Spring Cloud Open Service Broker, the handler implements this operation via the `createServiceInstanceBinding()` method in `ServiceInstanceBindingService`.

For example, an ordering application already has a PostgreSQL instance. When the platform requests a bind, the broker can create a dedicated database role for the application, generate a password, scope permissions on the database, and return connection details. The application uses those credentials to connect to the database. When the binding is deleted, the broker must revoke the corresponding permissions at the provider.

In the **SPRING_CLOUD_SERVICE_BROKER** module, binding is a critical security boundary between a service instance and a consumer. The handler must validate the instance, service, plan, and bind request; enforce access policies; handle duplicate requests; create credentials securely; persist binding metadata; and return a response conforming to the OSB API contract. This lesson covers the processing flow, data design, reactive Java examples, credential security, idempotency, provider integration, and testing.

## 1. Where does binding sit in the service lifecycle?

Provisioning creates a service instance, such as a database or a queue. Binding grants access to that instance for a specific consumer. The two operations have different purposes:

| Operation | Object created/managed | Outcome |
|---|---|---|
| Provision | Service instance | Service resource is created |
| Bind | Service binding | Connection info and access permissions for a consumer |
| Unbind | A specific binding | Consumer's access permissions are revoked |
| Deprovision | Service instance and its resources | Service resource is reclaimed |

One instance can have multiple bindings. For example, a PostgreSQL instance is shared by an application suite, yet has different database roles for order-service, reporting-service, and migration-job. Each binding should have its own identifier and least-privilege permissions tailored to that consumer.

Do not return a shared administrative account to every application. When one consumer is removed, the broker must revoke only that consumer's binding without disrupting the remaining consumers.

## 2. Create binding request per OSB API

OSB API v2 uses an endpoint of the form:

~~~http
PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}
Content-Type: application/json
Accept: application/json
~~~

Example request:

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
    "role": "application"
  },
  "context": {
    "platform": "cloud-foundry",
    "organization_guid": "org-commerce",
    "space_guid": "space-production"
  }
}
~~~

Key fields:

| Field | Meaning | How the handler uses it |
|---|---|---|
| instance_id | Service instance ID in URL | Look up the provisioned resource |
| binding_id | Binding ID supplied by the platform | Idempotency key and access-permission identifier |
| service_id | Service ID in catalog | Match against the instance's service |
| plan_id | Plan ID sent in request | Match against the plan and bind policy |
| app_guid | Application identifier if bound to an app | Identify the consumer |
| bind_resource | Metadata about the consumer resource per OSB API | Determine binding type and related details |
| parameters | Binding-specific parameters | Select database/schema/role or granted permissions |
| context | Platform context | Apply platform-specific integration policy |

Some binding types are not directly tied to an application, so do not assume `app_guid` always has a value. The broker needs to determine the binding types supported by the service and validate required fields according to the OSB API version's contract.

The request body is input data, not proof that the consumer is authorized to access the instance. The broker must authenticate that requests come from a trusted platform and enforce tenant, organization, space, or consumer policies accordingly.

## 3. What responsibilities belong to ServiceInstanceBindingService?

Spring Cloud Open Service Broker provides the `ServiceInstanceBindingService` abstraction for applications to implement binding creation logic. The handler receives `CreateServiceInstanceBindingRequest` and returns `CreateServiceInstanceBindingResponse` using the corresponding framework version's reactive API.

The handler should orchestrate binding business logic, while communication with the provider should live in a separate adapter.

One way to divide responsibilities:

| Component | Responsibility |
|---|---|
| ServiceInstanceBindingService implementation | Orchestrate bind requests and construct the OSB response |
| ServiceInstanceRepository | Read instance state and provider resource ID |
| Catalog/Plan registry | Identify advertised service, plan, and capabilities |
| BindingPolicy | Validate consumer, binding type, and granted permissions |
| BindingRepository | Persist binding metadata and state |
| CredentialService | Generate, encrypt, store, or retrieve credentials |
| Provider adapter | Create users, roles, tokens, vhosts, or permissions at the provider |
| Idempotency component | Detect existing bindings and handle duplicate requests |
| Secret manager | Protect credentials and secret references |

A clean handler allows changing how PostgreSQL or RabbitMQ users are created without altering the OSB API contract.

## 4. Checking the instance before creating a binding

A binding may only be created when the service instance has provisioned successfully and is in a usable state.

Conditions to check:

1. Instance ID exists in the broker datastore.
2. Instance belongs to the exact service and plan sent in the request.
3. Instance is in a ready state, not provisioning, deprovisioning, or failed.
4. The service is advertised as bindable.
5. The plan and provider support the requested binding type.
6. The consumer or app context is valid per platform policy.
7. The instance has not exceeded its binding limit if the service enforces such a quota.
8. No other operation is revoking or modifying access permissions in a conflicting way.

The catalog includes the `bindable` field to advertise a service's binding capability. If `bindable` is false, the broker must not accept bindings as an advertised capability. If `bindable` is true, the broker must still verify instance state, consumer type, and specific limits.

Do not rely merely on the service having a connection endpoint. A database URL does not establish secure access control. A binding usually must create dedicated credentials or grant scoped permissions that can be revoked and reconciled.

## 5. Validating bind parameters and bind_resource

Binding parameters can be used to select a database, schema, role, access permissions, or endpoint type. The broker must validate them against the plan schema and service-specific policies.

Example allowed parameters:

~~~json
{
  "database_name": "orders",
  "role": "read-write",
  "connection_limit": 20
}
~~~

The broker must check:

- Whether `database_name` is valid and belongs to this instance.
- Whether `role` is in an allowlist such as `read-only` or `read-write`.
- Whether `connection_limit` is within the plan's limits.
- Whether the consumer is permitted to receive that permission level.
- Whether parameters contain unsupported fields or fields capable of escalating administrative privileges.

Do not concatenate parameters directly into SQL statements or shell commands. Database and role names must be format-checked, properly escaped according to the provider API, or bound via an appropriate parameterized query mechanism.

`bind_resource` contains metadata describing the consumer. Depending on the binding type and platform, the broker may need `app_guid` or other metadata. Use only fields defined by the OSB API and supplied by a trusted platform; do not treat values in `context` as verified authorization.

## 6. Designing ServiceBinding data

The broker needs to store binding metadata to handle retries, unbinds, and reconciliation. Do not simply return credentials and forget the created binding.

A binding record may contain:

| Attribute | Purpose |
|---|---|
| bindingId | ID sent by the platform |
| instanceId | Bound service instance |
| serviceId, planId | Instance's service and plan |
| appGuid | Consumer if bound to an application |
| bindResource | Normalized consumer metadata |
| parametersFingerprint | Parameter fingerprint to detect conflicting retries |
| providerBindingId | User/role/resource ID at the provider |
| credentialSecretRef | Reference to a separately managed secret |
| state | CREATING, SUCCEEDED, REVOKING, or REVOKED |
| createdAt, updatedAt | Creation and update timestamps |
| lastErrorCode | Safe error code for reconciliation |

The binding identifier typically needs to be unique within the scope of an instance. A unique constraint can be placed on the `(instanceId, bindingId)` pair.

Do not store plaintext passwords in the binding table. If the broker needs to return the same credentials upon receiving duplicate requests, store the secret encrypted using key management or store a reference to a secret manager with appropriate retrieval permissions. Storing only a password hash is insufficient if the broker must return the original password in a retry response.

Binding metadata and secrets should have separate lifecycles. When unbind succeeds, delete or disable the secret per policy while retaining the minimum metadata needed to recognize retries or for auditing.

## 7. Idempotency when the same binding is resent

The platform may retry a bind request on timeout or lost response. If the broker creates a new database user on every retry, a single binding ID could generate multiple unintended credentials and access grants.

The broker should generate a fingerprint from the data that affects the binding:

- `instanceId` and `bindingId`.
- `serviceId` and `planId`.
- `appGuid` or consumer identity.
- Normalized `bind_resource`.
- Normalized `parameters`.

Processing rules:

| Binding state | Duplicate request with same fingerprint | Request with same ID but different fingerprint |
|---|---|---|
| Does not exist | Reserve and begin creation | Not applicable |
| CREATING | Return in-progress status per handler policy | Reject conflict |
| SUCCEEDED | Return stored binding result and securely retrievable credentials | Reject conflict |
| FAILED | Reconcile before retrying or perform controlled retry | Reject conflict |
| REVOKING/REVOKED | Do not auto-recreate permissions; handle per lifecycle rules | Reject or require a new binding ID |

Use a unique constraint to resolve race conditions. Two concurrent requests might both see that the binding does not exist yet; only one request is allowed to reserve the ID. The other request reads the existing record and compares fingerprints.

If the provider supports an idempotency key, use a stable key derived from `instanceId` and `bindingId`. If the provider does not support one, the adapter must look up the user or resource by external reference before recreating it.

Exactly-once semantics between broker and provider cannot be guaranteed by a database transaction alone. The design must tolerate retries, persist step-by-step outcomes, and perform reconciliation when a provider response is lost.

## 8. Creating credentials and least privilege

For a database, a binding can create a dedicated user for the application. For RabbitMQ, a binding can create a user and restrict permissions on a vhost or exchange/queue. For object storage, a binding can issue an access key or token scoped to a bucket and specific actions.

Credentials should follow the principle of least privilege:

- Create a separate identity per binding when the provider supports it.
- Grant only the read, write, or administrative permissions needed for the use case.
- Restrict database, schema, table, bucket, vhost, or resource scope.
- Set expiration or rotation policies when appropriate.
- Do not use provider administrative accounts as application credentials.
- Revoke the exact identity on unbind.
- Do not reuse one binding's credentials for another binding.

Passwords or tokens must be generated using a cryptographically secure random number generator. Do not use the current timestamp, instance ID, binding ID, or a standard UUID as a password.

If the provider generates credentials itself, the broker should retrieve the secret over a protected channel and store it in the secret manager. If the broker generates them, ensure the provider receives the secret securely and the broker can return the response per contract.

Example PostgreSQL binding response:

~~~json
{
  "credentials": {
    "uri": "postgres://orders_app:secret-value@db.example.internal:5432/orders",
    "username": "orders_app",
    "password": "secret-value",
    "host": "db.example.internal",
    "port": 5432,
    "database": "orders"
  }
}
~~~

This is an illustrative response. The `credentials` field contains data defined by the broker per the service contract. Do not include sample passwords or real values in logs, public docs, or metric labels.

## 9. Creating bindings via a provider adapter

The provider adapter receives a validated internal command rather than depending directly on `CreateServiceInstanceBindingRequest` across all layers.

Example model:

~~~java
public record CreateBindingCommand(
    String instanceId,
    String bindingId,
    String providerResourceId,
    String consumerId,
    String databaseName,
    String role,
    String idempotencyKey
) {}
~~~

The adapter can expose reactive methods:

~~~java
public interface DatabaseBindingProvider {

    Mono<ProviderBinding> createBinding(
        CreateBindingCommand command);

    Mono<Void> revokeBinding(
        String providerBindingId,
        String idempotencyKey);
}
~~~

The provider result may include `providerBindingId`, `username`, endpoint, and secret reference. If the provider returns the secret only once, the adapter must persist the secret into the secure store before completing and returning the result to the orchestration layer.

Do not let the adapter log full requests or responses if they contain passwords, tokens, or access keys.

## 10. Example implementation of createServiceInstanceBinding()

The snippet below illustrates the reactive handler structure in Spring Cloud Open Service Broker. Interface signatures, request accessors, and response builders must be verified against the actual dependency version. Repositories, policies, and coordinators are application-defined abstractions.

~~~java
@Service
public class DatabaseServiceInstanceBindingService
        implements ServiceInstanceBindingService {

    private final ServiceInstanceRepository instances;
    private final BindingPolicy bindingPolicy;
    private final BindingCoordinator coordinator;

    public DatabaseServiceInstanceBindingService(
            ServiceInstanceRepository instances,
            BindingPolicy bindingPolicy,
            BindingCoordinator coordinator) {
        this.instances = instances;
        this.bindingPolicy = bindingPolicy;
        this.coordinator = coordinator;
    }

    @Override
    public Mono<CreateServiceInstanceBindingResponse>
            createServiceInstanceBinding(
                CreateServiceInstanceBindingRequest request) {

        return Mono.defer(() ->
            instances.findById(request.getServiceInstanceId())
                .switchIfEmpty(Mono.error(
                    new ServiceInstanceNotFoundException()))
                .flatMap(instance ->
                    bindingPolicy.validate(instance, request)
                        .then(coordinator.create(instance, request))
                )
                .map(result ->
                    CreateServiceInstanceBindingResponse.builder()
                        .credentials(result.credentials())
                        .build()
                )
        );
    }
}
~~~

This is an illustrative skeleton. Getter and builder method names may differ by framework version; check the Javadoc or source of the dependency in use before copying into a project. The example also omits mapping optional response fields such as syslog drain, route service, or volume mount because they apply only to their respective service types.

The handler returns a `Mono` for the framework to manage subscription. Do not call `subscribe()` inside the method to run background work manually; doing so detaches errors from the request and loses reactive lifecycle management.

### Coordinator orchestrating binding creation

The coordinator can execute in the following order:

1. Normalize the request and compute a fingerprint.
2. Reserve the binding ID via a unique constraint.
3. If the binding already exists, verify the fingerprint and return the existing result.
4. Create the provider binding with a stable idempotency key.
5. Store `providerBindingId` and the secret reference.
6. Transition the binding state to `SUCCEEDED`.
7. Build the response containing the required credentials.

A conceptual skeleton:

~~~java
public Mono<BindingResult> create(
        ServiceInstance instance,
        CreateServiceInstanceBindingRequest request) {

    BindingCommand command = commandFactory.from(instance, request);

    return bindingRepository.reserve(command)
        .flatMap(reservation -> {
            if (reservation.isExisting()) {
                return bindingRepository.loadResult(
                    reservation.bindingId());
            }

            return provider.createBinding(command)
                .flatMap(providerBinding ->
                    secretStore.store(
                            command.bindingId(),
                            providerBinding.credentials())
                        .flatMap(secretRef ->
                            bindingRepository.markSucceeded(
                                reservation,
                                providerBinding.providerBindingId(),
                                secretRef)
                        )
                        .thenReturn(
                            resultFactory.from(providerBinding))
                )
                .onErrorResume(error ->
                    bindingRepository.markFailure(
                            reservation, safeErrorCode(error))
                        .then(Mono.error(error)));
        });
}
~~~

This is pseudocode: reservation, repository, and provider types belong to the application. In a real implementation, explicitly define behavior if the provider creates the user successfully but storing the secret or updating the database fails. In that case, look up `providerBindingId` by external reference and either finish saving the result or revoke the newly created resource through a compensating workflow.

Do not hold a database transaction open across the provider call. Short transactions can be used to reserve the binding and write an outbox record when coordinating multiple steps; OSB binding is normally synchronous by contract. If the binding cannot complete within the request window and the protocol version does not support asynchronous binding for that scenario, the broker must return an appropriate error rather than arbitrarily returning a non-compliant async response.

## 11. Binding responses and access information types

The standard bind response can contain `credentials` and several fields dedicated to specific service types depending on the OSB API version:

| Response field | Purpose | Usage example |
|---|---|---|
| credentials | Service-defined authentication and connection info | URI, username, password, token |
| syslog_drain_url | Log destination endpoint if the service supports syslog drain | Collector URL |
| route_service_url | Route service endpoint if the service provides that capability | Proxy URL |
| volume_mounts | Volume mount description if supported by the service | Driver, container directory, mode |

Not every service needs these fields. A typical database may return only `credentials`. A volume-providing service may need `volume_mounts`. The broker should return only the fields actually supported by the service and platform.

`credentials` is a broker-defined object. It can include URI, host, port, username, password, database, token, or TLS details. Keep the schema stable so consumer applications do not break if the broker renames fields.

Do not return internal secret references, provider admin tokens, or administrative account details. The response should contain only the data the consumer needs to use the service.

## 12. Securing credentials throughout the binding lifecycle

Credentials are sensitive data. Protecting them only when returning the response is not enough; the broker must enforce controls from generation, storage, and transmission through revocation.

### During creation

- Use a cryptographically secure random generator.
- Restrict permissions of the newly created user or token.
- Use TLS when calling the provider and when the platform calls the broker.
- Store secrets in a secret manager or controlled encrypted form.
- Do not write requests/responses containing secrets to logs.
- Do not include secrets in exception messages, trace attributes, or metrics.

### During storage and retrieval

- Encrypt secrets at rest and control decryption permissions.
- Separate secrets from binding metadata.
- Restrict which service accounts can read secrets.
- Verify tenant and binding ownership before retrieval.
- Emit audit events for secret read or export operations.
- Define how credentials are returned when a bind request is retried.

### During revocation

- Call the provider to revoke the user, token, or permission.
- Verify the provider has disabled the access if the API supports confirmation.
- Delete or disable the secret in the secret manager.
- Mark the binding `REVOKED` and retain minimal metadata.
- Never allow old credentials to retain access because only the broker record was deleted.

If the provider supports rotation, a separate credential rotation workflow can be built. Rotation requires coordinating secret updates with the consumer or platform to avoid connection disruptions.

## 13. Handling errors and indeterminate provider outcomes

Binding is usually a synchronous operation, yet it can still encounter timeouts, rate limits, or errors when creating users at the provider.

| Error type | Example | Handling |
|---|---|---|
| Instance does not exist | `instance_id` absent in broker | Reject, do not call provider |
| Instance not ready | Provisioning or deprovisioning | Reject per state policy |
| Service not bindable | Capability not advertised | Do not create binding |
| Invalid parameters | Role not in allowlist | Reject request |
| Binding ID conflict | Same ID but different consumer/parameters | Return conflict error |
| Provider rejection | Insufficient privilege to create user | Map error safely |
| Provider rate limit | Too many binding creation requests | Bounded retry per policy |
| Provider timeout | Unclear whether user was created | Reconcile before recreating |
| Secret store failure | Provider created credentials but secret not saved | Recover result or compensatingly revoke binding |
| Database error after provider | Provider created binding but broker failed to persist | Look up external reference and reconcile |

Do not return stack traces or sensitive provider details to the platform. Logs should include `instanceId`, `bindingId`, correlation ID, and sanitized error codes.

If the provider times out after receiving the user creation command, do not assume the user does not exist. Look it up by name or stable external reference before retrying. If it cannot be determined, keep the binding in a state requiring reconciliation and alert operations.

## 14. Unbind must revoke the exact binding's permissions

Binding creation and binding revocation must share the same identifier. When the platform sends unbind, the broker looks up the binding by `instanceId` and `bindingId`, then revokes the exact `providerBindingId`.

An unbind flow can consist of:

1. Read the binding and verify its relationship with the service instance.
2. Transition the binding to the `REVOKING` state.
3. Call the provider adapter to disable or delete the user/token/role.
4. Confirm that access permissions have been revoked.
5. Delete or disable the secret in the secret manager.
6. Mark the binding `REVOKED` and retain necessary tombstones.

If unbind is resent, the broker must return an idempotent result per contract. Do not delete permissions of another binding just because usernames or role names collide. The provider resource ID must be tied to the specific binding.

When deprovisioning an instance, the broker must also reconcile any remaining bindings. Typically the platform requires unbind first, yet the broker must still guard against inconsistent state or out-of-order requests.

## 15. Testing createServiceInstanceBinding()

Testing should verify both the OSB response and provider side effects:

| Case | Expected outcome |
|---|---|
| Provisioned and bindable instance | Binding created successfully |
| Instance does not exist | Rejected, provider not called |
| Instance provisioning | Rejected per policy |
| Service not bindable | No credentials created |
| Valid parameters | Provider creates exact permissions |
| Parameters contain invalid role | Rejected before side effects |
| Duplicate bind request with same fingerprint | Returns same binding and securely retrievable credentials |
| Same binding ID with different fingerprint | Conflict rejected |
| Two concurrent requests | Only one binding reserved |
| Provider timeout | Reconcile before recreating |
| Secret store failure after provider succeeds | Can recover or perform compensating revocation |
| Unbind | Credentials and provider permissions revoked |
| Consumer A's binding unbound | Consumer B's binding keeps working |
| Logs and traces | Contain no passwords or tokens |

Use provider test doubles to control responses, timeouts, and errors. Assert user creation count, binding record count, secret references, provider permissions, and response content. With a real database, verify that the role only has permissions within the intended scope rather than merely checking that the user exists.

With Reactor, avoid calling `block()` inside the reactive processing path. If the provider SDK only offers a blocking API, isolate it in the adapter and run it on a scheduler dedicated to blocking I/O. Do not let blocking calls occupy event-loop threads.

## 16. Common implementation mistakes

**Sharing one administrative account across all applications.** When one application is compromised or unbound, the broker cannot revoke that consumer's permissions individually. Create a dedicated principal per binding if the provider supports it.

**Creating credentials before reserving the binding ID.** Two concurrent requests can create two users for the same binding. Reserve the ID via a unique constraint before executing side effects.

**Storing only a password hash and expecting to return credentials on retry.** Hashes cannot recover the password. If the same secret must be returned, store an encrypted secret or use a secret manager with appropriate retrieval access.

**Assuming a timeout means the provider did not create the user.** The provider may have completed the operation while the response was lost. Look up the external reference and reconcile before recreating.

**Storing plaintext passwords in the binding table.** This widens the sensitive data footprint. Use a secret manager or key-managed encryption and store a reference in metadata.

**Deleting the secret without revoking provider permissions.** The consumer can still use the already-known credentials. Disable permissions at the source and confirm the outcome.

**Returning another binding's credentials when an ID conflicts.** Always compare fingerprint and ownership before returning an existing result.

**Calling subscribe() inside a reactive handler.** The framework loses full control over lifecycle and errors. Return `Mono` for the framework to manage.

## 17. Implementation principles in Spring Cloud Service Broker

In a Spring Cloud Open Service Broker application, `createServiceInstanceBinding()` should be the orchestration point between the OSB contract and the provider's access-granting logic. The handler reads the instance, validates service/plan and consumer, checks capability, and then invokes `BindingCoordinator`. The coordinator reserves the binding ID, handles idempotency, calls the provider adapter, stores the secret securely, and constructs the response.

Each binding needs its own identifier, durable state, and link to a provider resource. Credentials must be returned only to the corresponding consumer and must be revocable on unbind. On retries, the broker must return the exact created result without generating extra users or tokens. On provider timeouts, reconciliation is required before retrying.

Test creation, retries, conflicts, provider timeouts, secret store failures, and unbind paths. Implementing `createServiceInstanceBinding()` properly ensures each application receives only the minimum required access permissions, fully traceable and independently revocable throughout the service instance lifecycle.
