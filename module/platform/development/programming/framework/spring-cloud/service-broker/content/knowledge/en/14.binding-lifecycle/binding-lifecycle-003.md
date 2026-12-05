# DELETE service binding and implementing `deleteServiceInstanceBinding()`

When an application or workload no longer needs to use a service instance, the platform invokes the unbind operation to ask the broker to revoke the access permissions granted for that binding. In the Open Service Broker API (OSB API), this operation uses HTTP `DELETE` on the service binding endpoint. In Spring Cloud Open Service Broker, the application implements the `deleteServiceInstanceBinding()` extension point via `ServiceInstanceBindingService`.

Unbind ends only a single binding. If a database is shared among multiple consumers, the broker must revoke only the credentials or permissions of the consumer being unbound while keeping the service instance and other bindings intact. The broker needs to look up the mapping saved during bind, perform the revocation on the provider, record the state, and handle repeated requests safely.

With `SPRING_CLOUD_SERVICE_BROKER`, this is a critical step in the security lifecycle: credentials that are no longer needed must lose validity on the target system, not merely be deleted from the broker's database or the platform UI.

## 1. How unbind differs from deprovision

A service instance represents the service resource managed by the broker, such as a PostgreSQL database. A service binding represents the permissions or connection details granted to a consumer to use that instance.

Suppose the `orders-db` database has three bindings:

- `binding-api`: read/write account for the backend API.
- `binding-report`: read-only account for reporting jobs.
- `binding-migration`: account used for migration workflows.

When the backend API stops using the database, the platform deletes `binding-api`. The broker revokes the corresponding account or permissions. The remaining two bindings and the database continue operating.

| Operation | Revoked object | Objects to preserve |
|---|---|---|
| Unbind | One binding, its credentials, and permissions associated with that binding | The service instance and other bindings |
| Deprovision | The service instance and service resources per policy | Independent resources not belonging to that instance |

Do not use unbind to delete a shared database or volume. Conversely, do not merely delete a binding record and consider the instance revoked. The two operations have separate endpoints, identifiers, and purposes in the OSB API.

```mermaid
flowchart TD
    I[Service instance: orders-db] --> B1[Binding API]
    I --> B2[Binding Report]
    I --> B3[Binding Migration]
    B1 --> C1[API Credentials]
    B2 --> C2[Read-only Credentials]
    B3 --> C3[Migration Credentials]
    D[DELETE binding API] --> R[Revoke API Credentials]
    R --> X[Remove permissions and API binding mapping]
    X --> I
    B2 --> I
    B3 --> I
```

## 2. DELETE endpoint according to the OSB API

The platform sends a request to the binding endpoint with `service_instance_id` and `binding_id` in the path. `service_id` and `plan_id` are passed via the query string so the broker can identify the associated service and plan.

Example:

```http
DELETE /v2/service_instances/instance-42/service_bindings/binding-api?service_id=postgres-service&plan_id=standard HTTP/1.1
Host: broker.example.com
X-Broker-API-Version: 2.17
Authorization: Bearer <platform-token>
```

An unbind request typically does not require a JSON body. The broker identifies the binding from protocol identifiers and looks up the data stored during the bind process. Always verify the exact version header, query parameters, and response against the OSB API version advertised by the broker.

The successful response is typically HTTP `200 OK` with an empty body. Unbind is a synchronous operation in the OSB API contract; the `accepts_incomplete` and `last_operation` mechanism used for provision, update, or deprovision does not apply. If the provider needs time to revoke permissions, the broker must orchestrate the provider call and confirm revocation within the endpoint's processing window, or return a temporary error so the platform can retry per the contract.

## 3. Data in `DeleteServiceInstanceBindingRequest`

Spring Cloud Open Service Broker maps the HTTP request to the `DeleteServiceInstanceBindingRequest` model. Specific package and accessor names may vary by library version, but the handler typically needs the following identifiers:

| Data | Source | Purpose |
|---|---|---|
| `serviceInstanceId` | Path | Identify the instance containing the binding |
| `bindingId` | Path | Identify the binding to revoke |
| `serviceDefinitionId` | Query | Verify which service the binding belongs to |
| `planId` | Query | Verify the corresponding plan |

The DELETE request should not be expected to provide all of `bind_resource`, `app_guid`, `route`, or the original credentials again. The data needed for revocation must be stored in the binding record when the binding is created. Upon receiving an unbind request, the broker uses `bindingId` and `serviceInstanceId` to look up the record and retrieve the provider credential reference, consumer identity, or granted role.

This is especially important when the application has already been deleted from the platform. The broker must still know which credentials to revoke even if the app GUID or route can no longer be queried.

## 4. `DeleteServiceInstanceBindingResponse`

When revocation succeeds, the handler returns `DeleteServiceInstanceBindingResponse`. A successful response normally does not need to return new credentials or connection details. The framework maps the result to an HTTP response according to the OSB API.

In versions of Spring Cloud Open Service Broker that use the reactive API, the response can be constructed with a builder:

```java
return Mono.just(DeleteServiceInstanceBindingResponse.builder().build());
```

This example represents an empty successful response. Do not return passwords or tokens in an unbind response. If revocation cannot be completed, the handler must emit an appropriate error for the framework to map to an error response; do not return a success response merely because the binding record has been marked for deletion.

## 5. Registering `ServiceInstanceBindingService`

The application provides a bean implementing `ServiceInstanceBindingService`. This bean serves as the adapter between the framework and business use cases. `deleteServiceInstanceBinding()` should convert the request into a command, invoke the revocation use case, and map the result into a response.

Illustrative example using the reactive API style:

```java
package com.example.broker.binding;

import org.springframework.stereotype.Service;
import org.springframework.cloud.servicebroker.model.binding.DeleteServiceInstanceBindingRequest;
import org.springframework.cloud.servicebroker.model.binding.DeleteServiceInstanceBindingResponse;
import org.springframework.cloud.servicebroker.service.ServiceInstanceBindingService;
import reactor.core.publisher.Mono;

@Service
public class BrokerServiceInstanceBindingService
        implements ServiceInstanceBindingService {

    private final DeleteBindingUseCase deleteBinding;

    public BrokerServiceInstanceBindingService(
            DeleteBindingUseCase deleteBinding) {
        this.deleteBinding = deleteBinding;
    }

    @Override
    public Mono<DeleteServiceInstanceBindingResponse>
            deleteServiceInstanceBinding(DeleteServiceInstanceBindingRequest request) {
        DeleteBindingCommand command = new DeleteBindingCommand(
                request.getServiceInstanceId(),
                request.getBindingId(),
                request.getServiceDefinitionId(),
                request.getPlanId());

        return deleteBinding.execute(command)
                .thenReturn(DeleteServiceInstanceBindingResponse.builder().build());
    }

    // Other bind methods are implemented according to the library version's interface.
}
```

This is a structural example, not a guarantee of a fixed signature across all versions. Verify the exact packages, accessors, return types, and error representations of the dependency in your project. Some older versions may use synchronous signatures. Do not create a separate HTTP controller if the framework already provides the OSB API endpoints.

The `DeleteBindingUseCase` should be responsible for looking up the binding, verifying its relationship to the instance/service/plan, revoking the provider credentials, and updating the state. The adapter should not contain logic specific to PostgreSQL, Redis, or a cloud provider.

## 6. Binding records must contain enough data to revoke

When bind succeeds, the broker must persist the mapping between OSB identifiers and access-permission resources at the provider. A binding record can contain:

| Field | Meaning |
|---|---|
| `bindingId` | Binding identifier from the platform |
| `instanceId` | Associated service instance |
| `serviceId`, `planId` | Service and plan of the binding |
| `tenantId` | Tenant owning the instance/binding |
| `consumerRef` | Normalized app/workload/route recorded during bind |
| `providerPrincipalId` | User, role, or principal created at the provider |
| `providerCredentialRef` | Reference to the secret or credentials in the secret store |
| `status` | Current binding state |
| `createdAt`, `revokedAt` | Creation and revocation timestamps |

It is not necessary to store plaintext passwords. You can store the provider principal ID and secret reference while keeping the secret in a secret manager. For some providers, the broker may not even need to read the password again to revoke access because the principal ID alone suffices to drop the user or revoke the token.

If the binding record stores only `bindingId` without a provider reference, unbind might not know which user to revoke. If it stores only `app_guid` without the principal ID, the broker could run into trouble when the application has been deleted or renamed. Persist the provider resource identifier as soon as the binding is created.

## 7. Steps to perform a safe unbind

A workflow typically includes these steps:

1. Receive `serviceInstanceId`, `bindingId`, service ID, and plan ID.
2. Authenticate the caller and look up the binding record within the permitted tenant scope.
3. Verify that the binding belongs to the specified service instance, service, and plan.
4. If the binding is already revoked, handle according to idempotency rules and the OSB API response contract.
5. Mark the binding in the `REVOKING` state or claim the operation to prevent two requests from revoking simultaneously.
6. Call the provider to revoke credentials, roles, tokens, policies, or access rights.
7. Confirm that the provider has revoked access or that the access resource no longer exists.
8. Mark the binding `REVOKED`, record the timestamp and audit result; keep a tombstone if needed to guard against repeated requests.
9. Return a successful response.

Do not delete the binding record before the provider successfully revokes permissions. If the broker deletes the mapping and the provider times out, the credentials could remain active while the broker no longer has enough information to revoke them on a subsequent retry.

```mermaid
flowchart TD
    A[DELETE binding request] --> B[Look up and verify binding]
    B --> C{Already revoked?}
    C -->|Yes| D[Apply idempotent response]
    C -->|No| E[Claim binding: REVOKING]
    E --> F[Call provider revoke]
    F --> G{Provider confirmed?}
    G -->|Yes or already absent| H[Save REVOKED and tombstone]
    G -->|Temporary error| I[Keep mapping and log error]
    H --> J[Success response]
    I --> K[Return error for retry per contract]
```

## 8. Revoking credentials and permissions at the provider

Specific actions depend on the service type:

| Service | Resources to revoke | Example actions |
|---|---|---|
| PostgreSQL | Database role/user, grants, and credentials | `REVOKE` privileges, terminate sessions if needed, `DROP ROLE` after resolving dependencies |
| MySQL | User and grants | `REVOKE` privileges, drop user or rotate secret |
| Redis | ACL user or access key | Disable/delete ACL user and verify the key is invalidated |
| Object storage | Access key, policy, or service account | Disable key, delete binding-specific policy |
| API service | API key, OAuth client, or token grant | Revoke token/client or revoke scopes |
| Message broker | User, credentials, and ACLs | Delete principal or revoke permissions on topics/queues |

Revocation must reflect the provider's actual behavior. For instance, dropping a database user may fail if object ownership or dependencies remain. In that case, the broker must revoke grants, transfer ownership, or drop dependent objects according to policy before dropping the role.

Some systems have sessions authenticated prior to revocation. Deleting credentials does not necessarily terminate already open sessions. If security requirements call for immediate session termination, the adapter must also invoke any terminate/revoke session operation supported by the provider.

Do not delete a shared instance credential if it still serves other bindings. Designing dedicated principals per binding scopes revocation cleanly and reduces the risk of disrupting active consumers.

## 9. Idempotency when DELETE is resent

The platform may resend DELETE if a response is lost, a proxy times out, or it does not know whether the previous call completed. Unbind must behave safely under retries.

Example:

- On the first call, the broker successfully revokes the provider principal but loses the connection before returning the response.
- The platform resends DELETE with the same `bindingId`.
- The broker sees the binding is `REVOKING` or already `REVOKED`, reconciles with the provider, and creates no additional side effects.

Essential rules:

- Same binding ID and same instance: handle according to the recorded outcome or confirm that the principal no longer exists at the provider.
- Non-existent binding ID: return the response code specified by the OSB API version and framework exception mapping; do not assume every case is an infrastructure error.
- Binding ID exists but belongs to a different instance/service: reject the conflict or invalid request; do not revoke based on mismatched data.
- Provider returns "principal not found": if that proves the permissions no longer exist, the revocation step can be considered fulfilled and the mapping finalized.
- Provider timeout: do not conclude revocation succeeded; retain the record for reconciliation and retry.

You can store `revocationRequestFingerprint`, `revokedAt`, and the provider result to handle retries. A unique constraint on `bindingId` with `instanceId`, optimistic locking, or a distributed lock helps prevent two concurrent requests from executing the same operation.

## 10. Error responses and retries

Not all errors are handled the same way. The broker must distinguish identifier errors, state errors, and provider errors.

| Scenario | Required behavior |
|---|---|
| Binding exists and revocation succeeds | Return `200 OK` |
| Binding no longer exists | Map according to OSB API semantics and the exception mapping of the version in use; a non-existent binding is commonly represented by `410 Gone` |
| Service/plan does not match binding | Reject the request with the appropriate protocol error |
| Instance ID does not match binding record | Do not revoke; return not-found or invalid-request error per configured mapping |
| Provider rejects due to business dependency | Retain the binding record, return a diagnosable error, and handle per policy |
| Provider timeout or transient network error | Retain the mapping, return a server-side error so the platform can retry |
| Provider confirms principal was previously deleted | Mark complete if the actual state has reached the target |

Final HTTP status codes must follow the OSB API version and Spring Cloud Open Service Broker exception mapping. Do not turn every exception into `500`, and do not return `200` if the credentials are still active and the broker lacks confirmation of revocation.

If the provider experiences a transient error, the broker may retry internally within a short limit compatible with the request timeout. When completion is not possible within the HTTP processing window, preserve state and return a transient error so the platform can retry. Because unbind does not use async operations under the OSB API, do not return `202` or an operation ID as a default workaround.

## 11. Synchronizing binding state and handling crashes

Revoking at the provider and updating the broker database happen across two separate systems, so they cannot be assumed to fall inside a single ACID transaction.

Crash example:

1. The broker marks `REVOKING`.
2. The provider deletes the principal successfully.
3. The broker stops before updating the binding to `REVOKED`.
4. The platform retries DELETE.

Upon restart, the broker needs to reconcile with the provider using `providerPrincipalId` or an idempotency key. If the principal is already gone, the broker finalizes the `REVOKED` state and returns the corresponding result. If the principal still exists, the broker continues revoking it.

An internal state model can look like this:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> REVOKING: receive DELETE
    REVOKING --> REVOKED: provider confirms
    REVOKING --> REVOKE_FAILED: retryable error
    REVOKE_FAILED --> REVOKING: retry/reconcile
    REVOKED --> [*]
```

These are the broker's internal states, not asynchronous OSB operation states. The platform receives the outcome via the DELETE response. The broker may keep a `REVOKED` tombstone for a period to handle repeated requests and auditing before purging unneeded data.

## 12. Relationship between unbind and instance deprovision

The normal lifecycle is that a consumer stops using a binding, the platform calls unbind, and then when the service instance is no longer needed, it calls deprovision. The broker must maintain this boundary.

- Unbinding one binding must not delete the instance.
- Deprovision must identify and handle any remaining bindings according to OSB API rules and service policy.
- Do not let unbinding one binding invalidate credentials of another binding.
- Do not let deprovision delete the instance while a binding is still being created or revoked without a coordination mechanism.
- If the instance is `DEPROVISIONING`, a late unbind request must be handled according to the state machine and stored mapping.

There should be locking or serialization per instance when bind, unbind, and deprovision operations may contend. For example, deprovision transitions the instance to `DELETING`, blocking new bindings; existing bindings are revoked before or during the deletion workflow according to policy. Avoid race conditions where a worker drops the database before unbind finishes revoking permissions.

## 13. Security during binding revocation

Unbind is a sensitive operation because it alters access permissions. The broker must:

- Authenticate the platform calling the API and check permissions on the service instance/binding.
- Bind `bindingId` to the stored `instanceId`, tenant, and service.
- Revoke only the provider principal belonging to that binding; do not use arbitrary consumer data from the request to select the principal.
- Protect provider tokens and secret references.
- Do not log passwords, API keys, or tokens.
- Record audit events including actor, tenant, instance, binding, provider reference, timestamp, and outcome.
- Limit error details so hostnames, internal usernames, or provider structure are not disclosed.

An operation ID or binding ID is not an authentication mechanism. The caller must be authenticated and authorized to operate within the corresponding tenant. Even if a binding ID is guessed or leaked, the broker must still verify ownership before revoking.

## 14. Testing `deleteServiceInstanceBinding()`

Both adapter behavior, use cases, and provider integration should be tested.

| Case | Expected outcome |
|---|---|
| Binding exists, provider revoke succeeds | Binding becomes `REVOKED`, response succeeds |
| Binding does not exist | Exception/HTTP status matches OSB API version |
| Binding belongs to another instance | Provider is not called, appropriate error returned |
| Service ID or plan ID mismatch | Request rejected, no accidental revocation |
| Provider reports principal already deleted | Completed per idempotent policy |
| Provider timeout | Mapping and retryable state preserved |
| Two concurrent DELETE calls | Only one flow revokes at provider; the other receives consistent result |
| Broker crashes after provider revoke | Retry/reconciliation completes `REVOKED` without new side effects |
| Unbind one of multiple bindings | Other bindings and the instance keep working |
| Concurrent deprovision | State/lock prevents deleting instance before bindings are handled per policy |

Example unit test for the use case with a mocked provider:

```java
@ExtendWith(MockitoExtension.class)
class DeleteBindingUseCaseTest {

    @Mock BindingRepository bindings;
    @Mock ProviderCredentialRevoker revoker;

    @InjectMocks DeleteBindingUseCase useCase;

    @Test
    void revokesOnlyTheRequestedBinding() {
        BindingRecord record = BindingRecord.active(
                "binding-api", "instance-42", "principal-api");
        when(bindings.find("instance-42", "binding-api"))
                .thenReturn(Optional.of(record));

        useCase.execute(new DeleteBindingCommand(
                "instance-42", "binding-api", "postgres-service", "standard"));

        verify(revoker).revoke("principal-api");
        verify(bindings).markRevoked("binding-api");
    }
}
```

This is an illustrative test; repository and use case signatures depend on application design. Integration tests must verify that the provider actually revokes the credentials, old credentials no longer work, and other bindings are unaffected.

## 15. Common implementation mistakes

**Deleting only the binding record:** credentials at the provider remain active. Revoke actual permissions before marking complete.

**Deleting the entire service instance on unbind:** disrupts other consumers. Only revoke resources tied to the requested binding.

**Relying on `app_guid` in the DELETE request:** unbind requests do not always re-supply consumer data. Use the mapping saved during the bind operation.

**Deleting the record before the provider succeeds:** loses the information needed to retry. Keep the record/tombstone until revocation is confirmed.

**Treating a timeout as revoked:** the provider may or may not have executed the command. Reconciliation is required before concluding.

**Not handling repeated requests:** platform retries can cause the broker to return unnecessary errors or produce duplicate side effects. Use state and provider references for idempotent handling.

**Returning `202` for unbind:** do not apply the async provision/update mechanism to the unbind endpoint. Follow the synchronous OSB API contract.

**Revoking shared credentials:** revokes access for other bindings. Create per-binding principals or manage grants at an independently revocable scope.

## 16. Implementation sequence for a service broker

When building `deleteServiceInstanceBinding()` for a broker, you can follow this sequence:

1. Identify the binding data stored at bind time and the corresponding provider principal/reference.
2. Build a request mapper from `DeleteServiceInstanceBindingRequest` to the business command.
3. Validate the instance, binding, service, plan, and tenant before calling the provider.
4. Design `ACTIVE`, `REVOKING`, `REVOKED` states and locking/optimistic locking mechanisms.
5. Write a provider adapter that revokes credentials, roles, tokens, or policies within the proper scope.
6. Handle provider timeouts, missing principals, retries, and reconciliation.
7. Mark `REVOKED` only after confirming access permissions are no longer valid.
8. Map the result to `DeleteServiceInstanceBindingResponse` or the corresponding OSB API error.
9. Coordinate unbind with new binds and deprovision to avoid race conditions.
10. Test idempotency, crash recovery, multiple bindings on the same instance, and post-revocation access.

When `deleteServiceInstanceBinding()` revokes the right provider principal, preserves mappings long enough to handle retries, and completes only after access permissions lose validity, the broker maintains the boundary between the binding lifecycle and the instance lifecycle. This is essential for a service broker to protect credentials and manage consumers safely throughout service usage.
