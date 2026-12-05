# Rotating bindings with predecessor_binding_id when version-supported

A binding typically contains credentials or access permissions that an application uses to connect to a service instance. These credentials may expire, be leaked, or require periodic replacement under security policies. Simply deleting the old binding and creating a new one can cause the application to lose connectivity during the transition window; the platform might also not have saved all original parameters to recreate an equivalent binding.

Open Service Broker API (OSB API) v2.17 adds the **binding rotation** mechanism. The platform requests creation of a new binding and sends the **predecessor_binding_id** field to designate the old binding as its predecessor. This tells the broker which binding the new one inherits context and configuration from. Both bindings must be able to operate concurrently until the old binding expires or is deleted.

In the **SPRING_CLOUD_SERVICE_BROKER** module, this mechanism helps build a controlled credential rotation workflow, reducing application disruption and preserving relationships across binding generations. The feature should be used only when the platform, OSB API version, and Spring Cloud Open Service Broker version all support it. This lesson covers the v2.17 contract, catalog and request structure, successor/predecessor lifecycle, synchronous and asynchronous handling, idempotency, security, and implementation organization in Spring.

## 1. Why is binding rotation needed?

Suppose an application is using a binding with ID **binding-100**. The provider issued this binding a database user and password. After some time, the password is about to expire or the organization requires credential rotation.

The naive approach is to unbind binding-100 and then create a new binding. This can create a window where the application lacks valid access details. If a new binding is created before unbinding the old one, the platform may need to resend parameters it no longer retains. The broker also would not know how the new binding relates to the old one in order to carry forward metadata or configuration.

Binding rotation solves this by creating a new binding with an explicit relationship to the old binding:

- The old binding is called the **predecessor**.
- The new binding is called the **successor**.
- The successor has a new binding ID.
- The request creating the successor references the predecessor via `predecessor_binding_id`.
- The broker keeps both bindings active concurrently during the transition period.
- Once the application or platform has switched over to the successor, the predecessor can be unbound or expire per policy.

This mechanism fits database credentials, access tokens, API keys, message broker accounts, or time-limited access permissions. The broker can create a new identity, transfer the corresponding permission configuration, and keep the old connection working during the transition window.

### Rotation differs from creating another independent binding

An application can create multiple independent bindings for multiple consumers. Those bindings do not necessarily have any relationship to one another.

Rotation is an operation that creates a successor referencing a predecessor. The broker knows that the new binding replaces or succeeds an existing binding. Through this relationship, the broker can inherit appropriate parameters, permissions, metadata, and business state.

Rotation also differs from updating the password in place on the same user. If the provider changes the old user's password in place, the old credentials may become invalid immediately. When a non-disruptive transition period is needed, create a new principal or credential for the successor and keep the predecessor active until the cutover completes.

## 2. Version requirement: OSB API v2.17

Binding rotation was introduced in OSB API v2.17. The relevant fields include:

| Component | Field | Meaning |
|---|---|---|
| Catalog, Service Plan | binding_rotatable | Advertises whether the plan supports creating a successor binding |
| Create binding request | predecessor_binding_id | Identifies the ID of the predecessor binding |
| Binding response metadata | expires_at | Timestamp when the binding expires |
| Binding response metadata | renew_before | Timestamp when creating a new binding should begin |

These fields are additive extensions in v2.17. Brokers and platforms using older versions may not understand or send them. Therefore:

1. The platform must send an appropriate OSB API version header, e.g., **X-Broker-API-Version: 2.17**.
2. The broker must support v2.17 and properly recognize the rotation fields.
3. The catalog should declare `binding_rotatable` only when the handler and provider actually implement the workflow.
4. If the platform does not support v2.17, do not assume the platform can request rotation using `predecessor_binding_id`.
5. If the Spring Cloud Open Service Broker version in use does not yet map these fields, upgrade to a version that supports them or implement a compatible extension permitted by the framework before advertising the capability.

Spring Cloud Open Service Broker 5.2.0 announces support for OSB API v2.17, including `binding_rotatable`, `predecessor_binding_id`, and `renew_before`. Do not infer a project's dependency version from the module name alone; check the actual dependency and version-specific documentation before enabling the feature.

### The catalog must advertise the capability per plan

In OSB API v2.17, `binding_rotatable` is a field on the Service Plan. Its default value is false. If the field is absent or false, the platform MUST NOT request rotation for bindings of that plan.

Abbreviated catalog example:

~~~json
{
  "services": [
    {
      "id": "managed-postgres",
      "name": "managed-postgres",
      "description": "Managed PostgreSQL",
      "bindable": true,
      "plans": [
        {
          "id": "postgres-standard",
          "name": "standard",
          "description": "Standard database",
          "binding_rotatable": true
        },
        {
          "id": "postgres-legacy",
          "name": "legacy",
          "description": "Database using legacy credentials mechanism",
          "binding_rotatable": false
        }
      ]
    }
  ]
}
~~~

The catalog should set `binding_rotatable` to true only when the broker can create a successor, maintain the predecessor, handle independent unbinds, and recover from mid-flight errors. Having a provider API that creates a new user is not enough to advertise the capability if the broker does not yet manage the two-binding relationship and overlap window.

## 3. Request to create a successor with predecessor_binding_id

The platform uses the existing create binding endpoint, sending the new binding ID in the URL and `predecessor_binding_id` in the request body.

~~~http
PUT /v2/service_instances/instance-42/service_bindings/binding-101
Content-Type: application/json
X-Broker-API-Version: 2.17
~~~

Illustrative rotation request:

~~~json
{
  "service_id": "managed-postgres",
  "plan_id": "postgres-standard",
  "predecessor_binding_id": "binding-100",
  "bind_resource": {
    "app_guid": "app-orders"
  },
  "context": {
    "platform": "cloud-foundry",
    "organization_guid": "org-commerce",
    "space_guid": "space-production"
  }
}
~~~

In this example:

- **instance-42** is the provisioned service instance.
- **binding-101** is the new ID for the successor.
- **binding-100** is the referenced predecessor.
- **predecessor_binding_id** must point to a non-expired binding belonging to that exact service instance.
- The request still specifies `service_id` and `plan_id` per the create binding contract.
- The platform may omit the old parameters because the broker can read configuration from the stored predecessor.

The new binding ID must be a non-empty unique identifier as required by the OSB API. Do not reuse the predecessor's ID for the successor, because both bindings must exist separately so the platform can unbind each one.

### predecessor_binding_id is not a binding ID to update

This field does not instruct the broker to overwrite the predecessor. It designates the old binding as a reference source for creating the successor. The broker must retain the old record and create a new binding record with a clear relationship.

Do not interpret a rotation request as a command to revoke the old binding. Unbinding the predecessor is a separate operation sent by the platform after cutover or when the old binding expires.

## 4. Validation conditions for the predecessor

Before creating a successor, the broker must thoroughly verify the predecessor.

| Condition | How to verify |
|---|---|
| Predecessor exists | Look up binding by instance ID and `predecessor_binding_id` |
| Same service instance | `predecessor.instanceId` must equal `instanceId` in the URL |
| Not expired | Check `expires_at` and validity state at processing time |
| Usable as predecessor | Not in REVOKED, REVOKING, or unrecoverable FAILED state |
| Plan supports rotation | Catalog of the plan in use declares `binding_rotatable=true` |
| New successor ID | New `binding_id` differs from predecessor ID and is unused |
| Request authorized | Platform authenticated; tenant and consumer belong to instance scope |
| No conflicting rotation | No incompatible operation running on predecessor or instance |

The OSB API requires the predecessor to be a non-expired binding of the same service instance. Additional checks—such as requiring the predecessor to be ACTIVE, allowing only one pending successor, or forbidding concurrent rotations—are internal policies that the broker should document.

If the predecessor does not exist, belongs to another instance, or has expired, the broker must not create a successor based on that reference. Return a contract-compliant error and perform no side effects at the provider.

### Verifying authoritative data

Do not rely solely on `predecessor_binding_id` data in the request. The broker must read the predecessor record from its state store and reconcile with the provider when needed.

Important data includes:

- service instance and provider resource ID.
- service ID, plan ID, and consumer scope.
- normalized parameters.
- granted permissions or roles.
- provider binding ID.
- secret reference.
- `expires_at` and `renew_before`.
- binding state and active operation.

There is no need to return the predecessor's secret to the platform just to create a successor. The broker uses internal data and the provider adapter to issue new credentials.

## 5. Inheriting configuration from the predecessor

A key purpose of `predecessor_binding_id` is helping the broker know which configuration to inherit when the platform did not retain the original parameters.

Suppose the predecessor was created with:

~~~json
{
  "database_name": "orders",
  "role": "read-write",
  "connection_limit": 30,
  "tls_required": true
}
~~~

During rotation, the platform may send only `predecessor_binding_id`. The broker reads the stored configuration and creates the successor with the same database, role, connection limit, and TLS policy.

Inheriting configuration should follow these principles:

1. Inherit only parameters belonging to the binding and permitted for reuse.
2. Re-validate configuration against current service and plan policies.
3. Never inherit an old password, access token, or private key as a new credential.
4. Generate or request the provider to issue a new secret.
5. Keep the same consumer scope if the rotation request is still for that consumer.
6. Clearly record which fields were inherited and which changed per policy.
7. If the old configuration is no longer valid, reject rotation with a reason or require a dedicated migration flow.

Do not store the raw request body containing secrets or sensitive data solely to support inheritance. Store normalized configuration and separate secret references. If parameters contained data unnecessary after binding creation, purge them per data policy.

### Carrying over binding-associated state

Some providers have per-binding metadata or state, such as schema access rights, subscriptions, roles, or policies. The broker must decide which state carries over to the successor.

For example:

- Roles and permission scopes can be recreated equivalently.
- Consumer identity can be preserved.
- Credentials must be freshly generated.
- Expiration and renewal timestamps are recalculated.
- Audit history of the predecessor remains intact.
- The successor's provider binding ID must be a new ID.

Do not transfer broader administrative privileges merely because the predecessor once had them. The successor must be evaluated against policies and least privilege at rotation time.

## 6. Both bindings must operate concurrently

The core rule of binding rotation is that both predecessor and successor must remain valid concurrently until they expire or are deleted.

Cutover flow:

~~~mermaid
sequenceDiagram
    participant Platform
    participant Broker
    participant Provider
    participant App as Application

    Platform->>Broker: PUT successor + predecessor_binding_id
    Broker->>Broker: Validate predecessor and reserve successor
    Broker->>Provider: Create new principal/credential
    Provider-->>Broker: New credential and provider binding ID
    Broker->>Broker: Persist successor and predecessor link
    Broker-->>Platform: 201 Created + successor credentials
    Platform->>App: Deliver successor credentials
    App->>Provider: Connect with successor credentials
    App-->>Platform: New connection verified
    Platform->>Broker: DELETE predecessor binding
    Broker->>Provider: Revoke predecessor principal
    Provider-->>Broker: Revocation confirmed
    Broker-->>Platform: 200 OK
~~~

The exact sequence may vary by platform and service, but the overlap principle must hold:

- Do not revoke the predecessor immediately when creating the successor.
- The successor must have sufficient credentials and endpoints for consumer use.
- The platform or application has time to switch to the successor.
- The platform can verify the new connection before unbinding the predecessor.
- Unbinding the predecessor revokes only permissions belonging to the predecessor.
- The successor continues operating independently after the predecessor is deleted.

For example, with PostgreSQL, the broker should create a new role, grant the same required scope of permissions, and return a new password. Once the application uses the new role, the platform sends unbind for the old binding so the broker drops the old role. If the broker changes the password on the same role, the old credentials could become invalid before the application finishes switching over, defeating the benefit of rotation.

### Do not delete the predecessor right when the successor is created

The moment successor creation succeeds does not prove the application has switched to the new credentials. The broker cannot infer on its own that the platform has finished updating secrets or workloads.

Keep the predecessor until receiving unbind or reaching its metadata expiration time. If the platform encounters an error updating the consumer, the old credentials remain valid and can sustain operations during the promised overlap period.

## 7. expires_at and renew_before

OSB API v2.17 adds two metadata fields to support binding lifecycles:

- **expires_at**: timestamp when the binding expires and should no longer or can no longer be used.
- **renew_before**: timestamp when creating a new binding should begin.

Example response metadata:

~~~json
{
  "metadata": {
    "expires_at": "2027-03-31T00:00:00.0Z",
    "renew_before": "2027-03-24T00:00:00.0Z"
  },
  "credentials": {
    "username": "orders_app_v2",
    "password": "new-secret-value",
    "host": "db.example.internal",
    "port": 5432,
    "database": "orders"
  }
}
~~~

Timestamps must follow the ISO 8601 format specified by the OSB API. When both fields are present, `renew_before` must be before or equal to `expires_at`. The broker should leave enough time between the two timestamps for the platform to create a successor, roll out new credentials, and handle cutover issues.

For instance, if a binding expires after 30 days, the broker might recommend rotation 7 days ahead. This is only an illustrative policy; actual intervals should be based on SLAs, application rollout duration, and provider capabilities.

The platform can use `renew_before` to trigger automatic rotation. The broker should return consistent metadata when creating or fetching a binding if supported. When a successor is created, the successor's metadata must reflect the new lifetime; do not copy the old `expires_at` if the provider issued new credentials with a different lifecycle.

Metadata is for binding management, not for holding connection data. Credentials remain in the response's `credentials` field.

## 8. Synchronous and asynchronous handling during rotation

Rotation uses the create binding endpoint and therefore follows the create binding response mechanisms of OSB API v2.17.

### Synchronous handling

If the provider creates the successor immediately:

1. Broker validates the predecessor.
2. Broker reserves the new binding ID.
3. Provider creates new credentials.
4. Broker saves the secret and predecessor/successor link.
5. Broker returns HTTP 201 Created with the binding response.

If the same binding ID and same request already completed previously, the broker may return HTTP 200 OK per synchronous repeat-request rules. If the same ID has different parameters or predecessor, return HTTP 409 Conflict.

### Asynchronous handling

OSB API v2.17 supports asynchronous bindings. The platform sends the `accepts_incomplete=true` query parameter if it can handle asynchronous operations.

Example:

~~~http
PUT /v2/service_instances/instance-42/service_bindings/binding-101?accepts_incomplete=true
X-Broker-API-Version: 2.17
~~~

If the provider needs time to create the user or credentials, the broker can:

1. Reserve the successor binding and create an operation.
2. Record predecessor ID, successor ID, and fingerprint.
3. Place the work into an outbox or worker.
4. Return HTTP 202 Accepted with an operation ID.
5. Worker creates resources at the provider and stores credentials.
6. Platform polls the binding's last operation endpoint.
7. Once the operation succeeds, the platform can fetch the binding if the broker advertises `bindings_retrievable`, or receive binding data via the specified mechanism.

The polling endpoint has the form:

~~~http
GET /v2/service_instances/instance-42/service_bindings/binding-101/last_operation?service_id=managed-postgres&plan_id=postgres-standard&operation=rotate-101
X-Broker-API-Version: 2.17
~~~

A 202 response must not contain credentials or binding details. The broker returns only the operation identifier. When the operation finishes, the last operation response reports `succeeded` or `failed` per contract.

If the broker can only create bindings asynchronously but the request lacks `accepts_incomplete=true`, the broker must return HTTP 422 Unprocessable Entity with the `AsyncRequired` error code.

### Retries while an operation is running

If the platform resends the same PUT while the successor is still being created, the broker must return HTTP 202 Accepted with the same operation identifier. Do not return HTTP 200 as if the binding were already finished.

If the repeated request has the same binding ID but a different `predecessor_binding_id` or parameters, the broker returns HTTP 409 Conflict. Do not create a second operation for the same successor ID.

The predecessor must remain valid throughout the time the successor is being created. If the predecessor is about to expire, the broker needs an appropriate handling policy, such as prioritizing rotation completion within the advertised buffer window or reporting an actionable error. Do not assume an in-progress operation automatically extends the predecessor's expiration.

## 9. Idempotency and controlling concurrent rotations

Rotation creates a new binding, so the broker must ensure repeated requests do not create multiple successors or multiple credentials.

A rotation fingerprint should include:

- `instanceId`.
- successor `bindingId`.
- `predecessorBindingId`.
- `serviceId` and `planId`.
- normalized consumer identity or `bind_resource`.
- parameter overrides if sent in the request.
- context fields that actually affect configuration or permissions.

Do not include request timestamps, trace IDs, or correlation IDs that change on every retry in the fingerprint.

Rules:

| Scenario | Behavior |
|---|---|
| Successor ID does not exist, predecessor valid | Reserve and start rotation |
| Successor creating, same fingerprint | Return same operation ID if asynchronous |
| Successor already ACTIVE, same request | Return existing successor result |
| Successor ID already exists, different predecessor | Return 409 Conflict |
| Predecessor missing or expired | Reject, do not create provider resource |
| Two different successors referencing one predecessor | Apply anti-fork policy; typically allow only one active rotation |
| Predecessor unbind running while rotation incomplete | Handle concurrency per policy, without depriving successor of config source |
| Provider timeout after creating credentials | Reconcile by external reference before recreating |

Place a unique constraint on `(instanceId, successorBindingId)`. You can add an internal constraint to prevent multiple pending successors for the same predecessor. If multiple successors are allowed, the broker must clearly define the use case and permission management, because creating multiple credentials inheriting from one predecessor can unintentionally widen the access surface.

Do not hold a database lock across provider calls. Reserve the successor in a short transaction, persist the operation durably, and use versions or leases to prevent duplicate worker execution.

## 10. Error handling and safe rollback

Rotation needs to keep the predecessor active until the successor is ready. If creating the successor fails, the broker must not disrupt the access currently used by the application.

| Error | Handling approach |
|---|---|
| predecessor does not exist | Reject before calling provider |
| predecessor belongs to another instance | Reject request |
| predecessor expired or revoked | Reject rotation |
| plan does not declare `binding_rotatable` | Platform must not request rotation; broker rejects non-compliant requests |
| successor ID already used by another request | Return 409 Conflict |
| Provider refuses to create credentials | Mark operation failed, keep predecessor |
| Provider timeout, outcome unknown | Look up by external reference before retrying |
| Secret manager fails after provider creates credentials | Recover secret or run compensating revoke of newly created successor |
| Broker restarts mid-operation | Worker recovers from operation record |
| Platform has not switched to successor yet | Keep predecessor active until unbind or expiration |
| Unbind predecessor fails | Keep revocation state and retry; successor continues independently |

Rollback must be scoped to the new successor. Never delete or modify the predecessor simply because the successor failed.

If the provider created credentials but the broker failed to save the result, the state must be marked `UNKNOWN` or `NEEDS_RECONCILIATION`. A worker queries the provider using the external reference attached to the successor ID. If the resource exists, continue saving the secret; if it does not exist, retry with a stable idempotency key. If credentials cannot be recovered, revoke the created successor and keep the predecessor.

## 11. Predecessor and successor data model

A binding record should include fields to trace relationships:

| Attribute | Purpose |
|---|---|
| bindingId | ID of the current binding |
| instanceId | Service instance owning the binding |
| predecessorBindingId | ID of the predecessor binding, nullable for the initial binding |
| successorBindingId | ID of the latest successor if created |
| rotationSequence | Generation sequence number in the rotation chain |
| state | RESERVED, CREATING, ACTIVE, REVOKING, REVOKED, EXPIRED, or internal state |
| providerBindingId | Principal/resource ID at the provider |
| credentialSecretRef | Dedicated secret reference |
| expiresAt | Expiration timestamp |
| renewBefore | Timestamp when rotation should start |
| requestFingerprint | Used to recognize retries |
| operationId | Successor creation operation if asynchronous |
| createdAt, updatedAt | Creation and update timestamps |

The relationship can be visualized:

~~~mermaid
flowchart LR
    B1["binding-100<br/>predecessor"] --> B2["binding-101<br/>successor"]
    B2 --> B3["binding-205<br/>next successor"]
    B1 -. "unbound/expired" .-> X1["REVOKED or EXPIRED"]
    B2 -. "unbound/expired" .-> X2["REVOKED or EXPIRED"]
~~~

Each binding keeps its own history. Do not delete the predecessor record immediately once the successor becomes active, because the broker still needs to handle unbind, retries, auditing, and reconciliation.

If a binding already has a successor, the broker should record the relationship to prevent unintended chains or branches. A common policy is allowing only one active or in-progress successor at a time per predecessor. This policy makes rotation easier to control.

## 12. Designing BindingRotationCoordinator in Spring

In a Spring Cloud Open Service Broker application, the create binding handler receives the request and delegates business logic to a coordinator. The coordinator is responsible for validating the predecessor, reserving the successor, inheriting configuration, calling the provider, and producing the response.

An internal command can be modeled as:

~~~java
public record BindingRotationCommand(
    String instanceId,
    String successorBindingId,
    String predecessorBindingId,
    String serviceId,
    String planId,
    String consumerId,
    Map<String, Object> parameterOverrides,
    String idempotencyKey
) {}
~~~

An internal result:

~~~java
public record BindingRotationResult(
    boolean asynchronous,
    String operationId,
    Map<String, Object> credentials,
    Instant expiresAt,
    Instant renewBefore
) {}
~~~

These models are application abstractions, not mandatory standard types required by the framework.

The coordinator can be implemented conceptually as:

~~~java
@Service
public class BindingRotationCoordinator {

    private final BindingRepository bindings;
    private final RotationPolicy rotationPolicy;
    private final BindingConfigurationResolver configurationResolver;
    private final ProviderBindingAdapter provider;
    private final SecretStore secretStore;
    private final OperationRepository operations;

    public Mono<BindingRotationResult> rotate(
            BindingRotationCommand command) {

        return bindings.findPredecessor(
                    command.instanceId(),
                    command.predecessorBindingId())
            .switchIfEmpty(Mono.error(
                new PredecessorBindingNotFoundException()))
            .flatMap(predecessor ->
                rotationPolicy.validate(command, predecessor)
                    .then(configurationResolver.resolve(
                        predecessor,
                        command.parameterOverrides()))
                    .flatMap(configuration ->
                        bindings.reserveSuccessor(
                                command, predecessor, configuration)
                            .flatMap(reservation ->
                                executeOrReplay(
                                    reservation, configuration))
                    )
            );
    }

    private Mono<BindingRotationResult> executeOrReplay(
            RotationReservation reservation,
            BindingConfiguration configuration) {
        if (reservation.isExisting()) {
            return replayExisting(reservation);
        }

        return provider.createSuccessor(
                reservation.command(),
                configuration)
            .flatMap(providerBinding ->
                secretStore.store(
                        reservation.successorBindingId(),
                        providerBinding.credentials())
                    .flatMap(secretRef ->
                        bindings.markActive(
                            reservation,
                            providerBinding.providerBindingId(),
                            secretRef,
                            providerBinding.expiresAt(),
                            providerBinding.renewBefore())
                    )
                    .thenReturn(
                        resultFrom(providerBinding))
            );
    }
}
~~~

This is a skeleton illustrating the processing flow; exact getters, repositories, and APIs must be adjusted for your dependency version. In production, add error handling, transactional reservation, provider timeouts, asynchronous operations, retries, and reconciliation.

### The handler should not manage all of rotation directly

The `ServiceInstanceBindingService` handler should only:

1. Receive `CreateServiceInstanceBindingRequest`.
2. Map standard fields into an internal command, including `predecessorBindingId` if supported by the framework version.
3. Call `BindingRotationCoordinator` when the request includes a predecessor.
4. Call the regular create binding flow when no predecessor is present.
5. Map the result to a response per the OSB API contract.

If your framework version does not yet include the `predecessorBindingId` model field, do not assume the builder or getter exists. Upgrade to a Spring Cloud Open Service Broker version supporting v2.17 or use a documented compatible extension mechanism. Do not manually parse JSON and bypass the framework's version header or contract validation.

## 13. Provider adapter and strategy for issuing new credentials

The provider adapter must understand the service type and how to safely create a successor.

### For databases

A common strategy:

1. Create a new database role for the successor.
2. Grant the same necessary permissions on the database or schema.
3. Generate a new password using a cryptographically secure random source.
4. Store the new credentials in a secret manager.
5. Keep the old role for the predecessor.
6. After receiving unbind for the predecessor, drop the old role.

Do not change the password of the old role right when creating the successor if doing so invalidates the predecessor.

### For message brokers

Create a new user, grant permissions on the same vhost or topic scope, verify the new connection, and revoke the old user on unbind. Do not share an admin user between both bindings.

### For object storage or API tokens

The provider can create a new access key or token, scope it to the corresponding bucket/actions/resources, and set an expiration. When the predecessor is unbound, revoke the old key. If the provider supports two concurrent keys, use an overlap window so the consumer can update safely.

### Adapter must return clear metadata

`ProviderBindingResult` can contain:

- the new `providerBindingId`.
- new credentials or a secret reference.
- `expiresAt` and `renewBefore`.
- relevant endpoints.
- provider operation ID if tracking is needed.
- confirmation status of principal creation.

Do not log credentials. If the provider displays the secret only once, store the secret securely before marking the successor ACTIVE or returning the initial response.

## 14. Security during the overlap period

While two bindings are valid simultaneously, the number of credentials able to access the service increases. The broker must control the overlap duration and each binding's permissions.

- Give each binding its own principal or token if supported by the provider.
- The successor receives only necessary permissions, never automatically escalated privileges.
- The predecessor keeps working, but must not be extended beyond policy limits.
- Record `expires_at` and `renew_before` accurately.
- Bound the overlap window according to SLAs and application deployment capabilities.
- When unbinding the predecessor, revoke at the provider and verify the result.
- Do not delete old secrets before old permissions are revoked if needed for reconciliation.
- Do not return the predecessor's credentials in the successor response.
- Audit successor creation, secret reads, unbind, and revocation events.

If a predecessor is compromised or needs emergency revocation, policy may require immediate revocation rather than maintaining overlap. However, that is a separate emergency procedure and can disrupt consumers. Do not confuse emergency handling with normal rotation.

## 15. Testing binding rotation

Tests must verify the v2.17 contract, predecessor/successor relationship, and actual side effects at the provider.

| Case | Expected outcome |
|---|---|
| Plan has `binding_rotatable=true` | Platform can send rotation requests |
| Plan lacks field or is false | Rotation support is not advertised |
| Predecessor exists, unexpired, same instance | Allows creating successor |
| Predecessor belongs to another instance | Rejected before side effects |
| Predecessor expired or revoked | Rejected |
| Successor has new binding ID | Creates separate record and links predecessor |
| Parameters not resent | Broker inherits valid configuration from predecessor |
| Successor credentials | Freshly generated, does not reuse old secret |
| Successor created successfully | Both predecessor and successor remain valid |
| Unbind predecessor | Revokes only predecessor; successor keeps working |
| Repeated request with same successor ID | Returns existing result or operation |
| Same successor ID with different predecessor | Returns 409 Conflict |
| Two rotations for same predecessor | Concurrency policy prevents unintended successor branching |
| Provider timeout | Reconciles before recreating |
| Provider creates credentials but secret store fails | Recovers or runs compensating revoke of successor |
| Async rotation with `accepts_incomplete=true` | Returns 202 and operation ID; no credentials in 202 response |
| Retry while operation running | Returns 202 with same operation ID |
| Async rotation not accepted by client | Returns 422 AsyncRequired if only async is supported |
| `renew_before` and `expires_at` | Properly formatted; `renew_before` is not after `expires_at` |
| Logs and traces | Contain no credentials or tokens |

Include contract tests verifying catalog serialization, `X-Broker-API-Version`, `predecessor_binding_id` request body, status codes, and last-operation polling. Integration tests should simulate the provider creating two concurrent principals, confirming both work during overlap, and verifying only the old principal is revoked when unbinding the predecessor.

## 16. Common implementation mistakes

**Enabling `binding_rotatable` when the provider does not support overlap.** If creating a successor immediately invalidates old credentials, applications can suffer downtime. Verify the ability to create independent principals or multiple concurrent keys.

**Reusing the old binding ID.** The successor must have a new ID so the platform can manage two distinct bindings.

**Treating `predecessor_binding_id` as an unbind command.** This field only identifies the predecessor binding. Unbind is a separate request.

**Not checking that the predecessor belongs to the same instance.** This can link bindings across wrong tenants or wrong resources. Always look up by both `instanceId` and `predecessorBindingId`.

**Requiring the platform to resend all old parameters.** One purpose of rotation is for the broker to retrieve configuration from the predecessor. Store required configuration safely and retrievably.

**Copying old credentials to the successor.** Rotation must issue fresh credentials; simply returning the old secret defeats the purpose of replacing credentials.

**Revoking the predecessor immediately after creating the successor.** The platform and application may not have finished updating. Maintain overlap per contract.

**Not handling async binding according to the OSB API.** If binding creation takes long, use `accepts_incomplete`, operation IDs, and the last-operation endpoint per the supported version. Do not return credentials inside a 202 response.

**Not retaining relationship history.** Deleting the predecessor record too soon forfeits the ability to handle unbind, retries, auditing, and reconciliation.

## 17. Implementation principles in Spring Cloud Service Broker

In Spring Cloud Open Service Broker, advertise `binding_rotatable` only when both the dependency and platform support OSB API v2.17. The catalog must accurately reflect each Service Plan's capabilities. When a request includes `predecessor_binding_id`, the handler delegates to `BindingRotationCoordinator` to verify the predecessor, inherit configuration, reserve the successor, create new credentials, and persist the relationship between the two bindings.

The broker must keep both predecessor and successor active concurrently until the old binding expires or is deleted. Unbinding the predecessor must revoke only the old provider principal without affecting the successor. Metadata `expires_at` and `renew_before` help the platform schedule rotation before credentials expire. For long-running operations, use the asynchronous binding mechanism of OSB API v2.17 and persist operations durably.

Idempotency, unique constraints, provider adapters, and a secret manager are essential components for handling retries and mid-flight failures. When a successor fails, keep the predecessor active and reconcile new resources before retrying. This approach yields a traceable binding chain, controlled credential cutover, and reduced application disruption risk.

## Reference documentation

- [Open Service Broker API specification – Binding Rotation](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#binding-rotation)
- [Spring Cloud Open Service Broker releases – v5.2.0, OSB API v2.17 support](https://github.com/spring-cloud/spring-cloud-open-service-broker/releases)
