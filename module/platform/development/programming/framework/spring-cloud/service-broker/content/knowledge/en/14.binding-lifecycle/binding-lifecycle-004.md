# Revoking access permissions, accounts, and binding-owned resources

## 1. What does unbind revoke?

A service binding represents the permissions granted to an application or consumer to use a service instance. When a broker creates a binding, it may create a database account, password, API key, token, certificate, IAM permissions, ACL, route, or connection configuration dedicated to that consumer. When the platform requests deleting a binding, the broker must revoke the permissions and resources created specifically for that binding.

In the Open Service Broker API (OSB API), this operation is called *unbind* and is performed via the `DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}` endpoint. It has a lifecycle independent from the service instance: unbind ends the access permissions of a single consumer; deprovision revokes the service instance itself and the resources owned by the instance.

With the `SPRING_CLOUD_SERVICE_BROKER` module, Spring Cloud Open Service Broker provides request models, response models, and a service interface to handle unbind operations. The broker application must accurately identify which resources belong to the binding, revoke permissions on the target system, update state, and retain sufficient audit trails to handle retries or failure recovery.

For example, a PostgreSQL service instance may be bound by two applications. Each binding receives its own database role and password. When application A unbinds, the broker revokes A's role and password; the database and application B's role continue operating. The broker must not delete the entire database instance simply because one binding was deleted.

## 2. Distinguishing binding-owned resources and instance-owned resources

Before implementing unbind, you must define the ownership of each resource. A binding typically owns the credentials and access permissions of a single consumer. The service instance owns shared service resources or the primary data platform.

| Resource type | Examples | On unbind |
|---|---|---|
| Binding-specific credentials | Username/password, API key, OAuth client secret, certificate | Revoke or invalidate. |
| Binding-specific identity | Database user, service account, application identity | Disable or delete after revoking permissions. |
| Binding-specific grants/ACLs | Database role grant, bucket policy, queue ACL, IAM policy attachment | Remove only the grants belonging to the binding. |
| Binding-specific connection config | Route, endpoint registration, subscription, webhook | Delete if it serves only that binding. |
| Binding-specific auxiliary resources | Consumer queue, subscription, client registration, key pair | Delete according to service policy. |
| Instance resources | Database, cluster, primary storage volume, shared namespace | Keep intact; handle during instance deprovision. |
| Shared resources | Shared pool, provider account, common network | Do not delete when a single binding unbinds. |

Important rule: delete only resources that the binding truly owns. If two bindings share an identity or a resource, the broker must manage reference counts or ownership relationships before deleting. Good design usually creates dedicated credentials per binding so revocation has a small, controllable blast radius.

```mermaid
flowchart TD
    Instance[Service instance: database]
    BindingA[Binding A]
    BindingB[Binding B]
    UserA[Database user A + credential A]
    UserB[Database user B + credential B]
    SharedDB[(Shared database for instance)]
    Instance --> BindingA --> UserA
    Instance --> BindingB --> UserB
    Instance --> SharedDB
    UserA --> SharedDB
    UserB --> SharedDB
```

When unbinding A, the broker deletes or disables `UserA` and credential A while preserving `UserB` and the database. Only when deprovisioning the instance does the broker process the database and instance-owned resources according to the lifecycle policy.

## 3. OSB API DELETE Service Binding contract

The unbind endpoint has the form:

```http
DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}?service_id={service_id}&plan_id={plan_id} HTTP/1.1
Host: broker.example.com
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
Accept: application/json
```

Key components:

| Component | Meaning |
|---|---|
| `instance_id` | ID of the service instance to which the binding belongs. |
| `binding_id` | Unique ID of the binding supplied by the platform. |
| `service_id` | Service definition ID in the catalog. |
| `plan_id` | Plan ID used by the instance. |
| `accepts_incomplete` | Optional query parameter indicating whether the platform accepts asynchronous unbind. |
| `X-Broker-API-Version` | OSB API version used by the platform. |

`service_id` and `plan_id` are passed via the query string. The broker must verify them against the stored instance and binding. Do not use client-supplied values to arbitrarily select an account or provider resource.

Example request accepting asynchronous processing:

```http
DELETE /v2/service_instances/inst-1001/service_bindings/bind-app-a?service_id=managed-database&plan_id=standard&accepts_incomplete=true HTTP/1.1
Host: broker.example.com
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
```

The broker must authenticate the platform before revoking permissions. Do not log the `Authorization` header, passwords, tokens, or binding credentials.

## 4. Responses and meanings of HTTP statuses

When unbind completes synchronously, the broker returns `200 OK`. If the binding does not exist, the broker returns `410 Gone` per the OSB API contract. If the operation needs to run in the background and the request accepts async, the broker returns `202 Accepted` with an optional operation ID.

| HTTP status | Meaning |
|---|---|
| `200 OK` | The binding was successfully revoked synchronously. |
| `202 Accepted` | The broker accepted the asynchronous unbind operation. |
| `401 Unauthorized` | The broker client has missing or invalid authentication credentials. |
| `410 Gone` | The binding no longer exists; or used by last-operation polling when an asynchronous unbind completed successfully. |
| `422 Unprocessable Entity` | Cannot execute in the current state, e.g., async is required but the client did not accept it, or an operation conflict exists. |
| `500 Internal Server Error` | Unexpected error inside the broker. |
| `502` / `503` / `504` | The provider or dependency encountered a gateway error, temporary unavailability, or timeout. |

A synchronous response typically requires no body:

```http
HTTP/1.1 200 OK
Content-Length: 0
```

An asynchronous response may include `operation`:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operation": "unbind-bind-app-a-001"
}
```

`202 Accepted` only confirms that the broker has accepted the work. Credentials must not be considered fully revoked solely because the broker returned this response. The platform will poll the binding's last operation to know when unbind finishes.

If the operation requires asynchronous execution but the request lacks `accepts_incomplete=true`, the broker must not unilaterally return `202`. Return `422 Unprocessable Entity` with the `AsyncRequired` error per the OSB API contract.

## 5. Order of revoking access permissions

A safe unbind workflow usually involves multiple steps. The exact order depends on the provider, but priority should be given to blocking new access first before cleaning up identities and auxiliary resources.

1. **Mark binding as revoking:** transition the binding to `REVOKING` or an equivalent state, preventing concurrent permission grants or binding modifications.
2. **Invalidate credentials:** revoke API keys, tokens, certificates, or passwords as supported by the provider. If possible, invalidate credentials first to cut off access immediately.
3. **Remove grants and ACLs:** revoke database, bucket, queue, topic, IAM, or policy permissions attached to the binding.
4. **Disable or delete identity:** lock or delete the database user, service account, OAuth client, or binding-specific identity.
5. **Delete auxiliary configuration:** delete webhooks, routes, subscriptions, client registrations, or resources serving only that binding.
6. **Verify outcome:** check that old credentials can no longer be used and permissions have been removed.
7. **Update state:** mark the binding `UNBOUND`, and store the timestamp, operation, and audit record.

```mermaid
flowchart TD
    Start[DELETE binding received]
    Lock[Mark binding REVOKING]
    Revoke[Revoke credential / token]
    Grants[Remove grants and ACL]
    Identity[Disable or delete binding identity]
    Extras[Delete binding-owned resources]
    Verify[Verify access is denied]
    Done[Mark binding UNBOUND]
    Retry[Persist cleanup state and retry]
    Start --> Lock --> Revoke --> Grants --> Identity --> Extras --> Verify --> Done
    Revoke -->|Temporary failure| Retry
    Grants -->|Temporary failure| Retry
    Identity -->|Temporary failure| Retry
    Extras -->|Temporary failure| Retry
```

Invalidating credentials first reduces the window during which access remains active if deleting the identity or auxiliary resources fails. However, check provider behavior: some systems require revoking grants before dropping a user, or deleting a client identity automatically revokes associated tokens. The broker should encode this order in the adapter and test against a real provider or test environment.

## 6. Revocation examples by service type

### 6.1. Database

When creating a binding, the broker typically creates a dedicated database user and grants permissions on the instance's database. On unbind:

- Revoke the corresponding password or credentials.
- Revoke active sessions or tokens if supported by the database.
- Remove role grants and database/schema access permissions.
- Terminate the user's active sessions if policy requires immediate disconnection.
- Drop the binding-specific user after verifying no dependencies remain.

Do not drop the instance's database when only a single binding is unbound. For example, if `inst-1001` contains the `orders` database and has two users `app_a` and `app_b`, unbinding A revokes only `app_a`; the `orders` data and user `app_b` remain intact.

### 6.2. Object storage

A binding may receive an access key or policy for a bucket/prefix. On unbind, the broker revokes the key, deletes the policy, and removes access permissions. If the bucket is shared across multiple bindings, do not delete the bucket or instance data objects. If the binding owns a dedicated bucket, deleting the bucket is performed only when service policy explicitly specifies it and the broker verifies that the bucket belongs to that binding.

### 6.3. Message broker

A binding may create a dedicated username, virtual host, queue, topic, or ACL. Unbind must invalidate credentials, disconnect consumer connections if supported by the provider, delete ACLs, and delete queues/topics owned exclusively by the binding. Do not delete exchanges, clusters, or shared queues belonging to other instances.

### 6.4. OAuth, API key, and certificate

For services issuing API keys or OAuth clients, the broker revokes tokens/keys, disables the client, revokes certificates, and removes the secret reference. If issued tokens have a long lifetime, use appropriate introspection/revocation or rotation mechanisms to ensure old credentials are no longer accepted.

## 7. Binding data model and cleanup operation

The broker should store relationships among the binding, credentials, and auxiliary resources. This helps identify the exact deletion scope and resume cleanup after a process restart.

A conceptual model:

```text
service_binding
  binding_id
  instance_id
  service_id
  plan_id
  consumer_id
  state                 -- ACTIVE, REVOKING, UNBOUND, CLEANUP_REQUIRED
  created_at
  revoked_at

binding_credential
  id
  binding_id
  credential_reference -- reference to secret manager
  credential_type
  state                 -- ACTIVE, REVOKED
  revoked_at

binding_resource
  id
  binding_id
  provider_resource_id
  resource_type
  ownership_scope       -- BINDING or SHARED/INSTANCE
  state

binding_operation
  operation_id
  binding_id
  operation_type        -- CREATE or DELETE
  state                 -- PENDING, RUNNING, SUCCEEDED, FAILED
  current_step
  retry_count
  last_error_code
  created_at
  completed_at
```

This is an illustrative schema, not a mandatory OSB API schema. `ownership_scope` helps prevent the adapter from deleting instance-owned resources during an unbind flow. In a real database, add appropriate foreign keys, unique constraints, and indexes. `binding_id` must be checked together with `instance_id` and platform context to avoid operating on a binding in another tenant.

Do not store plaintext passwords, private keys, or tokens in binding tables. Store secrets in a secret manager, encrypt them with properly managed keys, and store only the reference along with minimal metadata. On unbind, update the reference state to revoked and delete the secret according to retention policy.

## 8. Implementing deleteServiceInstanceBinding() in Spring Cloud

Spring Cloud Open Service Broker converts the HTTP request into `DeleteServiceInstanceBindingRequest` and calls `deleteServiceInstanceBinding()` on the `ServiceInstanceBindingService` implementation.

An illustrative synchronous implementation:

```java
import org.springframework.cloud.servicebroker.model.binding.DeleteServiceInstanceBindingRequest;
import org.springframework.cloud.servicebroker.model.binding.DeleteServiceInstanceBindingResponse;
import org.springframework.cloud.servicebroker.service.ServiceInstanceBindingService;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class BrokerBindingService implements ServiceInstanceBindingService {

    private final BindingCleanupService cleanupService;

    public BrokerBindingService(BindingCleanupService cleanupService) {
        this.cleanupService = cleanupService;
    }

    @Override
    public Mono<DeleteServiceInstanceBindingResponse> deleteServiceInstanceBinding(
            DeleteServiceInstanceBindingRequest request) {

        BindingCleanupCommand command = new BindingCleanupCommand(
                request.getServiceInstanceId(),
                request.getBindingId(),
                request.getServiceDefinitionId(),
                request.getPlanId());

        return cleanupService.revokeSynchronously(command)
                .thenReturn(DeleteServiceInstanceBindingResponse.builder().build());
    }
}
```

`BindingCleanupService` and `BindingCleanupCommand` are application-defined business components. The example only shows how to pass the OSB request to a domain service; error handling for a non-existent binding or mismatched IDs must map to OSB exceptions compatible with your library version.

If cleanup takes time, the method can record an operation and return an asynchronous response:

```java
return cleanupService.startOrResume(command)
        .map(operationId -> DeleteServiceInstanceBindingResponse.builder()
                .async(true)
                .operation(operationId)
                .build());
```

Before returning this response, the broker must durably persist the operation and ensure a worker can continue processing it. Do not return `async(true)` if you only spawn an in-memory task for the request, because the task would be lost on process restart.

Do not place database provider calls, OAuth client revocation, ACL deletion, and retry logic directly inside the service interface. Separate `BindingCleanupService` and provider-specific adapters for easier testing, replacement, and recovery.

## 9. Asynchronous handling and last operation

The OSB API has supported asynchronous bindings since v2.14. When unbind needs background execution, the broker returns `202 Accepted` with an optional operation ID. The platform then polls:

```http
GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}/last_operation?service_id={service_id}&plan_id={plan_id}&operation={operation}
```

In Spring Cloud, the `getLastOperation()` method of `ServiceInstanceBindingService` returns `GetLastServiceBindingOperationResponse`. When the delete operation completes successfully, the response must mark `deleteOperation(true)` along with `OperationState.SUCCEEDED`; the framework maps a successfully completed asynchronous unbind to HTTP `410 Gone` per the OSB API contract.

| Internal state | Last operation | Outcome |
|---|---|---|
| `PENDING` or `REVOKING` | `IN_PROGRESS` | Platform continues polling. |
| `UNBOUND` | `SUCCEEDED`, `deleteOperation(true)` | HTTP `410 Gone`; platform records that the binding was deleted. |
| `CLEANUP_FAILED` | `FAILED`, `deleteOperation(true)` | Platform stops polling; broker continues managing cleanup per operational policy. |

Keep the operation record and binding tombstone long enough for late polling requests to still receive the final state. Do not delete the record immediately after revoking credentials, because the platform may not yet have received the final polling response.

## 10. Idempotency and retry handling

The platform may resend DELETE after a timeout or connection drop. The provider may also have already revoked the credentials without the broker receiving the response. Therefore, unbind must be idempotent.

- If the binding is `REVOKING`, a repeated request should reference the existing operation or resume the same cleanup workflow.
- If the binding is already `UNBOUND`, a repeated request is handled under `410 Gone` semantics; do not create new credentials or resources.
- If the provider reports that the credentials or user do not exist, that step can be considered complete after verifying that the resource belongs to the binding and non-existence is the desired outcome.
- If `binding_id` matches but `instance_id` or service/plan mismatches, reject the request; do not delete resources based on unverified IDs.
- Persist each cleanup step and its result before moving to the next step.
- Use an idempotency key if the provider supports one; otherwise, check the credential/resource state before retrying.
- Only retry transient errors with backoff and a maximum retry limit; permission or configuration errors must be treated as terminal failures or routed to an intervention queue.

Do not treat every `404` response from a provider as an immediate success. You must verify the exact resource ID, tenant, and ownership. If an ID is wrong, treating `not found` as success could mask the broker attempting to delete the wrong resource.

## 11. Partial failure handling and cleanup recovery

Unbind may finish some steps and fail on another. For example, the API key was revoked, but the provider failed to delete the user due to a connection error. In that case, the binding no longer has active access permissions, yet an identity or auxiliary resource remains to be cleaned up.

The broker should record `current_step`, each resource's state, and the latest error. On retry, resume from the incomplete step; do not recreate credentials or unsafely repeat already completed steps.

A recovery workflow can:

1. Find bindings in `REVOKING` or `CLEANUP_REQUIRED` past their deadline.
2. Read the state of credentials and auxiliary resources from the provider.
3. Mark completed steps based on evidence from the provider.
4. Retry missing steps using an idempotency key or a pre-check operation.
5. Verify no access permissions remain and transition the binding to `UNBOUND`.
6. Raise an alert if the provider cannot revoke after the allowed number of retries.

If credentials have been revoked but the user has not been deleted, the broker can keep the binding in `CLEANUP_REQUIRED`. Do not report a final success state to the platform if the service contract promises to delete both identity and resources while they still exist. If policy allows revoking permissions first and performing physical cleanup later, clearly define completion criteria and track background cleanup as a separate operation.

## 12. Concurrency with create binding and instance deprovision

The broker must protect bindings against concurrent operations:

- **Create and delete on the same binding:** use locking by `instance_id`/`binding_id` or optimistic versioning to avoid issuing credentials while unbind is running.
- **Two delete requests:** create only one active operation; the duplicate request references that operation.
- **Delete binding and deprovision instance:** deprovision starts only after bindings are unbound or the broker has clear orchestration to revoke all bindings first.
- **Two bindings sharing an instance:** unbinding one must not affect credentials, ACLs, or resources of the remaining binding.
- **Shared resources:** if auxiliary resources are shared among bindings, delete them only when no valid owners/references remain.

Checking whether a binding is still active must be done on the backend, rather than relying on the request ordering the platform usually sends. Requests may arrive late or be retried after another operation has already changed state.

## 13. Security, auditing, and secret protection

Unbind is a permission-revoking operation, so the broker must ensure the operation affects only the intended consumer:

- Authenticate the broker client and validate `instance_id`, `binding_id`, `service_id`, and `plan_id`.
- Verify that the binding belongs to the corresponding instance and platform context.
- Use provider credentials with least privilege, scoped to revoke/delete operations.
- Revoke tokens, keys, or certificates early according to provider capabilities.
- Do not include secrets in operation descriptions, exception messages, or logs.
- Encrypt secrets at rest and restrict read permissions on the secret manager.
- Record audit events including actor/request identity, binding ID, operation ID, resource type, cleanup steps, timestamp, and outcome.
- Retain audit records according to retention policy, even after the binding record is purged from active tables.

If the broker runs behind a proxy, trust only identity headers set by the trusted proxy. Do not use a client-supplied `app_guid` or context as the sole proof of binding ownership.

## 14. Testing unbind

Tests must verify the HTTP contract, provider behavior, and the scope of deleted resources.

| Case | Outcome to verify |
|---|---|
| Binding exists, synchronous cleanup | Returns `200 OK`; binding-specific credentials and resources are revoked. |
| Binding does not exist | Returns `410 Gone`; other resources are unaffected. |
| Asynchronous cleanup accepted | Returns `202 Accepted` and operation ID; last operation tracks to final state. |
| Async required but client does not accept | Returns `422 AsyncRequired`; does not pretend revocation succeeded. |
| Credential revocation fails transiently | Persists state and retries in a controlled manner. |
| Credentials already revoked by previous call | Retry causes no errors or unintended side effects. |
| User already deleted | Verifies ownership and treats deletion step as complete. |
| Two bindings on one instance | Deleting binding A does not affect binding B or instance resources. |
| Shared binding resource | Deleted only when no other binding/reference uses it. |
| Concurrent deprovision | Does not delete instance while binding is active or cleaning up. |
| Broker restart | Worker resumes cleanup from persisted operation. |
| Secrets and audit | Secrets never appear in logs; audit captures full revocation outcome. |

Integration tests should use a simulated provider to verify revocation order, mid-step failures, timeouts, and retries. An important test is creating two bindings on the same instance, unbinding the first, and verifying that the second credentials and database instance still work.

## 15. Checklist before taking unbind to production

1. Clearly define resource ownership: binding-owned, instance-owned, or shared.
2. Validate `instance_id`, `binding_id`, `service_id`, and `plan_id` before deleting.
3. Revoke credentials and grants in a safe order, prioritizing cutting off new access.
4. Delete identities, ACLs, routes, and resources belonging exclusively to the binding.
5. Keep the service instance and shared resources intact when a single binding unbinds.
6. Durably persist operations and cleanup steps if execution is asynchronous.
7. Handle repeated requests and provider timeouts idempotently.
8. Prevent conflicting create/delete/deprovision via locking or version checks.
9. Retain tombstones and operations long enough for last-operation polling and auditing.
10. Have reconciliation for incomplete binding cleanups.
11. Protect secrets, provider credentials, and audit logs.
12. Test two bindings on the same instance to prove unbind does not disrupt remaining consumers.

## 16. Key principles to remember

- Unbind revokes permissions and resources owned exclusively by the binding; deprovision revokes the service instance.
- `DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}` is the standard endpoint for unbind.
- Binding-specific credentials, tokens, certificates, identities, and ACLs must be revoked or deleted.
- Do not delete databases, clusters, or instance-owned resources when only a single binding is revoked.
- `200 OK` confirms synchronous unbind completed; `202 Accepted` confirms the broker accepted background processing.
- If async is required but the client does not accept it, return `422 AsyncRequired`.
- Retries must be idempotent and delete only resources verified to belong to the binding.
- Retain operations/tombstones so last operation returns the right outcome after the binding has been revoked.
- Include auditing and reconciliation to handle partial cleanup, timeouts, and provider failures.

By accurately defining ownership boundaries and executing revocation in recoverable steps, a broker can terminate one consumer's access without disrupting other bindings or destroying an active service instance.
