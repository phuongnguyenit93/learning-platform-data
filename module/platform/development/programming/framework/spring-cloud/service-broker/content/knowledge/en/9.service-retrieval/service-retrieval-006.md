# Handling Nonexistent Instances or Deleted External Resources

## 1. The Problem of Retrieving Actual Service Instance State

A service broker typically stores service instance information in an internal database while creating actual resources in an external system such as a database, bucket, queue, namespace, or managed cluster. These two places can drift out of sync. For example, an administrator deletes the database directly on the cloud provider, a Kubernetes namespace is removed out-of-band, or an external account is revoked without the broker receiving an event.

In such cases, the broker's database may still show the instance in `ACTIVE` state, even though the resource it represents no longer exists. If the broker merely returns cached data, the platform will continue believing the service is operational and may allow applications to bind or use an invalid endpoint.

The Open Service Broker API (OSB API) defines the service instance retrieval endpoint:

```http
GET /v2/service_instances/{instance_id}
```

This endpoint allows the platform to read back information about a previously provisioned instance. In the `SPRING_CLOUD_SERVICE_BROKER` module, Spring Cloud Open Service Broker maps the endpoint to the `getServiceInstance()` method of `ServiceInstanceService`. The broker must reconcile its internal record with the resource state at the provider, distinguish genuinely missing resources from transient access failures, and return the proper result per contract.

The key is determining **whether the instance still exists from a business perspective**. A surviving broker database record alone does not prove the service instance is working; conversely, a provider query error alone does not prove the resource was deleted.

## 2. When Does the Platform Call GET Service Instance?

Service instance retrieval is an optional capability in the OSB API. A broker advertises this capability in its catalog using the `instances_retrievable` field at the service offering level:

```json
{
  "id": "managed-database",
  "name": "Managed Database",
  "description": "Managed database",
  "bindable": true,
  "instances_retrievable": true,
  "plans": [
    {
      "id": "standard",
      "name": "Standard",
      "description": "Standard plan"
    }
  ]
}
```

When `instances_retrievable` is `true`, the broker must support the retrieve endpoint for **all plans** belonging to that service offering. The endpoint must be ready immediately after platform polling of last operation receives `state: succeeded` for provisioning. If the broker does not advertise this capability, the platform should not call the retrieve endpoint under the OSB API contract.

The platform may call GET to refresh instance information and detect out-of-band changes, such as:

- An operator modifies configuration or parameters directly on the provider dashboard.
- The dashboard URL, maintenance information, or instance metadata changes.
- The resource is migrated or replaced at the provider.
- The primary resource was deleted out-of-band and the instance no longer exists.

GET retrieve is not a mandatory scheduled health check. The platform chooses when to call it; therefore, if the broker needs to detect deleted resources promptly, it must have a dedicated reconciliation or monitoring mechanism rather than just waiting for GET requests from the platform.

## 3. Request Contract for GET /v2/service_instances/{instance_id}

The request uses HTTP `GET` with no request body:

```http
GET /v2/service_instances/inst-1001?service_id=managed-database&plan_id=standard HTTP/1.1
Host: broker.example.com
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
Accept: application/json
```

Components:

| Component | Meaning |
|---|---|
| `instance_id` | ID of the previously provisioned service instance. |
| `service_id` | Service offering ID; optional query parameter for broker verification. |
| `plan_id` | Service plan ID; optional query parameter for broker verification. |
| `X-Broker-API-Version` | OSB API version used by the platform. |
| `Authorization` | Broker client authentication credentials per configured mechanism. |

`service_id` and `plan_id` are hints in the query string; if present, they must be non-empty strings and match the corresponding instance. The broker should use `instance_id` along with platform context to locate the record, then verify the service and plan. Never use a client-supplied `plan_id` to look up a different provider resource.

The `X-Broker-API-Version` header is required by the OSB API. Communication between platform and broker should use TLS and authentication. If the broker serves multiple platforms, include the platform instance ID or path prefix in lookup scoping to avoid confusing two instances sharing the same ID across different platforms.

## 4. Valid Responses and Status Code Meanings

Per the Fetching a Service Instance contract of OSB API v2.17, the primary statuses are:

| HTTP status | When Used |
|---|---|
| `200 OK` | Instance exists and the broker can read the information to return. |
| `404 Not Found` | Instance does not exist or provisioning is still in progress. |
| `422 Unprocessable Entity` | Instance is being updated and cannot be retrieved yet; body must contain `error: ConcurrencyError`. |

Other statuses are treated by the platform as errors, and the platform must continue retaining the service instance. Therefore, the broker should not return an arbitrary status code to convey a "missing" state when the contract defines `404`.

### 4.1. 200 OK: Instance Exists

When the instance still exists and the broker can verify its state, return `200 OK` with current details:

```json
{
  "service_id": "managed-database",
  "plan_id": "standard",
  "dashboard_url": "https://console.example.com/databases/inst-1001",
  "parameters": {
    "database_name": "orders",
    "storage_gb": 100
  },
  "metadata": {
    "attributes": {
      "provider.region": "ap-southeast-1",
      "broker.resource-state": "available"
    }
  }
}
```

Response fields defined by the OSB API include `service_id`, `plan_id`, `dashboard_url`, `parameters`, `maintenance_info`, and `metadata`. The broker may omit some or all `parameters` if they contain sensitive data. Never include passwords, tokens, or private keys in a retrieve response.

If the broker wants to return `dashboard_url`, that URL must also have been returned in the initial provisioning response, including for asynchronous provisioning. Retrieve can refresh the current URL, but it is not the first way the platform learns a dashboard exists.

### 4.2. 404 Not Found: Instance Does Not Exist or Provisioning Is Incomplete

The OSB API requires returning `404 Not Found` in two situations:

- The broker has no service instance matching `instance_id`.
- Provisioning is still in progress and the instance is not yet ready for retrieval.

If the provider confirms the instance's primary resource was deleted out-of-band, the broker must treat that instance as no longer existing from a business perspective and return `404 Not Found`. Do not return `200 OK` solely on the basis of a stale internal record.

### 4.3. 422 Unprocessable Entity: Instance Is Being Updated

If an update is modifying the plan or configuration, a GET might observe an intermediate state. The OSB API requires the broker to return `422 Unprocessable Entity` with error code `ConcurrencyError`:

```http
HTTP/1.1 422 Unprocessable Entity
Content-Type: application/json

{
  "error": "ConcurrencyError",
  "description": "Service instance is being updated and cannot be fetched yet"
}
```

The platform can retry after the update operation completes. Do not use `404` for an instance that still exists but is updating; `404` means the instance does not exist or provisioning has not finished.

### 4.4. Do Not Use 410 Gone for GET Retrieve

`410 Gone` has semantics in certain other operations, such as DELETE service instance when the instance does not exist or polling last operation for a succeeded asynchronous deprovision. The GET retrieve endpoint defines `404` for a nonexistent instance and does not list `410` as a valid response.

Therefore, when a provider resource is deleted out-of-band and the platform calls GET retrieve, the broker returns `404 Not Found`. Do not substitute `410 Gone` for `404` on this endpoint. Do not confuse GET responses with DELETE or last operation responses.

## 5. Distinguishing the Broker Record from the Provider Resource

A service instance typically has at least two data layers:

1. **Broker record:** instance ID, service ID, plan ID, consumer context, internal state, and provider resource reference.
2. **Provider resource:** the actual database, bucket, queue, namespace, cluster, or resource represented by the instance.

The broker record enables locating the resource and managing its lifecycle. The provider resource is what actually delivers service capabilities. If the resource is deleted directly at the provider, the two layers are no longer synchronized.

```mermaid
flowchart TD
    Platform[Platform]
    Get[GET /v2/service_instances/{instance_id}]
    Broker[Service Broker]
    Record[(Broker instance record)]
    Provider[Provider API]
    Resource[(External resource)]
    Platform --> Get --> Broker
    Broker --> Record
    Broker --> Provider --> Resource
    Record --> Decision{Reconcile state}
    Resource --> Decision
    Decision -->|Exists and ready| OK[200 OK]
    Decision -->|Actually does not exist| Missing[Mark MISSING internally]
    Missing --> NotFound[404 Not Found]
    Decision -->|Provider unreachable| Error[5xx / dependency error]
    Decision -->|Instance is updating| Conflict[422 ConcurrencyError]
```

For example, the broker holds record `inst-1001` pointing to provider resource `db-7821`. An operator deletes `db-7821` in the cloud console. The broker database still holds `inst-1001`, yet GET retrieve cannot continue returning details as if the database were still running.

The broker must maintain the mapping between `instance_id` and the provider resource ID, including the associated provider account, region, tenant, or namespace. Without this scoping data, a "not found" response could be misinterpreted when the actual resource resides in another account or region.

## 6. Distinguishing a Deleted Resource from Provider Access Errors

This is the most critical step when handling external resources. Not every failure when calling the provider means the resource was deleted.

| Outcome from Provider | Interpretation | Broker Action |
|---|---|---|
| `200` and resource ID matches | Resource exists. | Update current details and return `200 OK`. |
| `404` after verifying account, region, and resource ID | Resource no longer exists. | Mark internal state `MISSING`, retain audit/tombstone, and return `404 Not Found`. |
| `401` or `403` | Provider credentials expired or insufficient permissions. | Do not conclude resource is lost; surface config/permission error and return an appropriate server error. |
| Timeout, DNS, or network error | Resource state cannot be determined. | Do not mark `MISSING`; return an appropriate dependency error so retries can occur. |
| `429` or API quota limit | Provider is rate-limiting requests. | Apply backoff retry or return a transient error. |
| `5xx` from provider | Provider outage. | Do not turn into `404`; retain indeterminate state and return an appropriate server error. |
| Resource ID belongs to another account/region | Mapping data or configuration may be wrong. | Halt processing, alert, and inspect mapping; do not delete record. |

The broker should only conclude a resource was deleted when backed by reliable evidence. For providers with eventual consistency, perform a bounded verification or lookup by resource ID/tag before transitioning the instance to `MISSING`. Never retry indefinitely inside a GET request.

If the provider returns `403`, the broker must never mask an authorization error as `404`. Doing so turns an operational error into a lost-resource state, complicating remediation and reconciliation.

## 7. Classifying Missing Resources in a Composite Instance

A service instance can comprise multiple resources: primary database, security group, backup policy, DNS record, monitoring agent, and secrets. Losing a secondary resource does not necessarily mean the entire service instance ceases to exist.

Classify them as follows:

- **Primary resource:** the resource defining the service instance, such as the primary database or cluster. If this resource is deleted and the service is unusable, the instance is considered nonexistent; GET returns `404`.
- **Required dependency:** a component mandatory for the service to function, such as an encryption key or network attachment. If the dependency is lost while the primary resource remains, the instance may still exist in an unusable state. The broker should reflect a degraded state per service design and trigger repair; do not automatically declare the instance nonexistent.
- **Optional resource:** dashboard widget, metric exporter, or auxiliary configuration. If lost, the broker can return `200` with current details and record that repair is needed.
- **Binding-owned resource:** consumer-specific credentials or identity. These belong to the binding lifecycle; never mark the service instance missing merely because a binding credential was revoked.

If the instance still exists but is degraded, the broker must define repair, notification, and usability policies. Do not use `404` as a catch-all error code for every failing dependency; that status signifies that the service instance itself does not exist or is provisioning.

## 8. Handling Flow When a Provider Resource Was Deleted Out-of-Band

When GET retrieve discovers the primary resource has vanished, the broker can follow this flow:

1. **Look up broker record:** find the instance by platform context and `instance_id`.
2. **Check state machine:** determine whether the instance is provisioning or updating.
3. **Read provider reference:** extract resource ID, account, region, namespace, and ownership tags from the trusted record.
4. **Verify at provider:** call the resource status API, distinguishing genuine `NotFound` from permission errors, timeouts, or provider outages.
5. **Verify ownership:** confirm the resource ID belongs to that exact instance. Do not mark missing just because a different resource with the same name was not found.
6. **Record drift:** transition internal state to `MISSING` or `OUT_OF_BAND_DELETED`, saving timestamp, provider response code, and request identity.
7. **Return GET response:** return `404 Not Found` because the service instance no longer exists from a business perspective.
8. **Enqueue reconciliation:** inspect lingering credentials, bindings, backups, reservations, and auxiliary resources for recovery or cleanup per policy.

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Broker
    participant DB as Broker database
    participant I as Infrastructure provider
    P->>B: GET /v2/service_instances/inst-1001
    B->>DB: Load instance and provider reference
    DB-->>B: ACTIVE, resource=db-7821
    B->>I: GET resource db-7821
    I-->>B: 404 Resource Not Found
    B->>I: Verify account/region/ownership if needed
    I-->>B: Confirmed missing
    B->>DB: Mark MISSING + audit/tombstone
    B-->>P: 404 Not Found
```

GET is a read operation. The broker should not silently recreate a database, cluster, or bucket inside a retrieve request just because the resource is gone. Automatic recreation can cause data loss, generate a new resource ID, incur unexpected costs, or leave existing bindings pointing to the wrong resource. Repair requires an intentional workflow with explicit data validation and authorization.

## 9. Managing Internal State and Tombstones

The broker should maintain enough states to distinguish unready resources, resources undergoing modification, and resources lost out-of-band.

| Internal State | Meaning | GET Retrieve |
|---|---|---|
| `PROVISIONING` | Provider is creating the resource. | `404 Not Found` until provisioning finishes. |
| `ACTIVE` | Resource has been verified ready. | `200 OK` if provider still confirms existence. |
| `UPDATING` | Broker is changing plan or configuration. | `422` with `ConcurrencyError`. |
| `MISSING` | Primary resource has been verified nonexistent. | `404 Not Found`. |
| `DEGRADED` | Instance exists, but a mandatory dependency has an issue. | Return details appropriate to retrieval capabilities; do not assume missing by default. |
| `DEPROVISIONING` | Broker is reclaiming the instance. | Apply concurrency/lifecycle policy and return status consistent with actual existence. |
| `DEPROVISIONED` | Instance lifecycle has ended. | `404 Not Found` for GET retrieve. |

Do not immediately delete the broker record upon discovering the provider resource is gone. Retain a tombstone or historical record sufficient to:

- Recognize retry requests for the same `instance_id`.
- Prevent new provisioning from accidentally reusing an old ID.
- Allow DELETE/deprovision to continue cleaning up lingering auxiliary resources.
- Reconcile bindings, credentials, backups, and quotas.
- Keep an audit trail of the out-of-band resource deletion.

Tombstones need a retention policy. After an appropriate retention period and once no operations or dependencies remain to process, the broker can archive the data to an audit store or purge it per policy.

## 10. GET Retrieve Does Not Replace Reconciliation

The platform may call GET retrieve to refresh state, yet there is no guarantee it will call immediately after an operator deletes a resource. Thus, the broker should run a separate reconciliation process if proactive drift detection is required.

A reconciliation job can:

1. Fetch broker records in `ACTIVE` state in batches.
2. Look up provider resources by ID or tag, limiting concurrency to avoid exceeding API quotas.
3. Reconcile results against broker records.
4. Mark `MISSING` when the provider confirms the resource no longer exists.
5. Mark `PROVIDER_UNAVAILABLE` or keep an indeterminate state on provider timeout/5xx.
6. Emit metrics, audit logs, and enqueue cases needing repair into a processing queue.
7. When the platform subsequently calls GET, return a response based on the latest verified and updated state.

Avoid scanning the entire provider on every GET request. Use a time-bounded cache or background reconciliation to reduce load, ensuring the cache has strict expiration rules and never serves stale `ACTIVE` data indefinitely after a resource is gone.

## 11. Implementing getServiceInstance() with Spring Cloud

In Spring Cloud Open Service Broker, if the catalog declares `instances_retrievable: true`, the application must provide an implementation of `getServiceInstance()` in `ServiceInstanceService`. The framework converts the HTTP request into `GetServiceInstanceRequest` and invokes the corresponding bean.

Condensed implementation example:

```java
import org.springframework.cloud.servicebroker.exception.ServiceInstanceDoesNotExistException;
import org.springframework.cloud.servicebroker.model.instance.GetServiceInstanceRequest;
import org.springframework.cloud.servicebroker.model.instance.GetServiceInstanceResponse;
import reactor.core.publisher.Mono;

public Mono<GetServiceInstanceResponse> getServiceInstance(
        GetServiceInstanceRequest request) {

    String instanceId = request.getServiceInstanceId();

    return instanceRepository.findByPlatformAndInstanceId(
                    request.getPlatformInstanceId(), instanceId)
            .switchIfEmpty(Mono.error(
                    new ServiceInstanceDoesNotExistException(instanceId)))
            .flatMap(instance -> providerClient.findById(
                            instance.getProviderResourceId(),
                            instance.getProviderAccount(),
                            instance.getRegion())
                    .switchIfEmpty(markMissing(instance)
                            .then(Mono.error(
                                    new ServiceInstanceDoesNotExistException(instanceId))))
                    .map(resource -> GetServiceInstanceResponse.builder()
                            .serviceDefinitionId(instance.getServiceId())
                            .planId(instance.getPlanId())
                            .dashboardUrl(resource.getDashboardUrl())
                            .parameters(instance.getPublicParameters())
                            .build()));
}
```

`ServiceInstanceRepository`, `ProviderResourceClient`, and `markMissing()` are illustrative internal components. The provider client must distinguish not-found results from timeouts, 401/403, and 5xx. Only cases where the resource genuinely does not exist should translate into `Mono.empty()` in this example. Indeterminate provider errors must propagate as appropriate server errors, never turned into `ServiceInstanceDoesNotExistException`.

The snippet shows the method body inside a bean implementing `ServiceInstanceService`; it is not the entire interface implementation. The actual bean must still implement the other lifecycle methods supported by the application, such as create, delete, update, or last operation.

Spring Cloud Open Service Broker 4.4.1 maps `ServiceInstanceDoesNotExistException` to HTTP `404 Not Found` when thrown in the retrieve flow. The same exception maps differently in DELETE service instance: when deleting a nonexistent instance, the framework returns `410 Gone`. Therefore, never infer status codes from exception names alone; consider the active endpoint.

### 11.1. Handling Provisioning and Updating States

The snippet above omitted state checks to focus on the provider resource. In a complete implementation, validate state before calling the provider:

- If the instance is `PROVISIONING`, return `404 Not Found` per the retrieve contract.
- If the instance is `UPDATING`, return `422 Unprocessable Entity` with `error: ConcurrencyError`.
- If the instance is `MISSING` or `DEPROVISIONED`, return `404 Not Found`.
- If the instance is `ACTIVE`, query the provider to verify the resource and retrieve current details.

Concurrency error mapping should use the exception/error response mechanism matching the Spring Cloud version in use. Do not return `404` for an instance that still exists but is currently updating.

## 12. Handling Deleted Resources While the Broker Record Remains

When a provider resource has been deleted out-of-band, GET returns `404`, yet the broker record may still be required for subsequent operations. For instance, the instance might still have binding credentials, secret references, DNS records, or reservations awaiting cleanup.

The broker should retain information needed for cleanup:

- Provider resource ID and account/region details.
- Associated binding IDs and binding states.
- Secret references requiring revocation.
- Network, IAM, DNS, or quota allocations requiring release.
- Audit events and previous operations.

When the platform later calls DELETE service instance, the deprovision handler can detect that the primary resource is already gone, treat that resource deletion step as completed after verifying ownership, and proceed to clean up remaining components. If the instance no longer exists in the broker per contract, DELETE returns `410 Gone`; if the DELETE request completes cleanup of an instance still tracked by the broker, return a success response according to deprovision rules.

Never let GET retrieve purge the entire broker record and secret references. Doing so can cause the broker to lose the details needed to revoke credentials or clean up leftover resources.

## 13. Idempotency and Race Condition Handling

A resource can be deleted out-of-band while the broker is serving GET, update, bind, or deprovision. The broker must handle these situations consistently.

- **Two concurrent GETs:** both may detect the lost resource simultaneously; marking `MISSING` must be idempotent.
- **Concurrent GET and DELETE:** use versioning or conditional state transitions so GET does not overwrite `DEPROVISIONING` back to `ACTIVE`.
- **Concurrent GET and UPDATE:** if an update is running, return `422 ConcurrencyError` instead of a half-old, half-new snapshot.
- **Provider deletes resource right after GET:** a `200` response only reflects state at the moment the broker verified it; it cannot guarantee the resource persists indefinitely afterward.
- **Repeated provider not-found responses:** mark missing only once and keep a traceable audit event.
- **Provider times out, then returns not-found on the next call:** only conclude missing when a clear verification result is obtained.

Use optimistic locking or compare-and-set when updating state. For example, only transition `ACTIVE` to `MISSING` if the current version/state has not already been altered by a deprovision or update operation.

## 14. Security and Data Protection

GET retrieve can return instance configuration or metadata. The broker must secure the endpoint and returned data:

- Authenticate broker clients and use HTTPS per platform configuration.
- Look up instances by platform context together with `instance_id`, preventing cross-tenant access.
- Verify service ID and plan ID if the platform sends query parameters.
- Return only necessary parameters; strip passwords, tokens, private keys, and sensitive data.
- Never place provider credentials or raw error responses into `description`.
- Restrict logging of provider resource IDs and contexts per data protection policies.
- Write audit logs when out-of-band resource deletion is detected, without logging secrets.

Do not rely on `instance_id` alone as proof that the caller is authorized to read instance data. Requests must come from an authenticated broker client and be partitioned by the appropriate platform scope.

## 15. Testing Handling of Nonexistent Instances and Deleted External Resources

Testing must verify both the HTTP contract and provider outcome classification.

| Case | Expected Result |
|---|---|
| Broker has no instance record | `404 Not Found`. |
| Instance is provisioning | `404 Not Found` until provisioning finishes. |
| Instance is updating | `422 Unprocessable Entity`, `error: ConcurrencyError`. |
| Instance active, provider resource exists | `200 OK` with current details. |
| Primary resource deleted out-of-band | Mark `MISSING`, return `404 Not Found`. |
| Optional dependency deleted while instance exists | Do not default to `404`; reflect appropriate state and trigger alert/reconciliation. |
| Provider returns 401/403 | Do not mark missing; return appropriate error and alert on credentials/permissions. |
| Provider timeout or 5xx | Do not mark missing; return appropriate dependency error. |
| Provider returns 404 in wrong account/region | Do not conclude missing before verifying mapping. |
| Repeated GET after marked missing | Continue returning `404`, do not recreate resource. |
| Concurrent GET and DELETE | Do not overwrite state transitions or delete required tombstones. |
| Parameters contain secrets | Sensitive fields excluded from response. |
| Catalog does not declare `instances_retrievable` | Platform does not call endpoint per contract; do not rely on GET for reconciliation. |

A key integration test is: provision an instance, confirm GET returns `200`, delete the resource directly in the provider test environment, call GET again, and verify the broker returns `404` alongside internal state `MISSING`. Then invoke the cleanup workflow to confirm binding credentials, quotas, and auxiliary resources are still properly processed.

## 16. Implementation Checklist

1. Advertise `instances_retrievable: true` only when the broker supports GET for all plans of the service.
2. Ensure the endpoint is ready immediately once provisioning last operation returns `succeeded`.
3. Look up broker records by platform context and `instance_id`.
4. Verify service ID and plan ID if query parameters are supplied.
5. Verify the primary provider resource before returning `200`.
6. Return `404` only when the instance genuinely does not exist or provisioning is still running.
7. Return `422 ConcurrencyError` when the instance is updating.
8. Never use `410 Gone` for GET retrieve.
9. Distinguish provider NotFound from credential errors, permission errors, timeouts, rate limits, and provider outages.
10. Never automatically recreate resources inside a GET request.
11. Retain tombstones and cleanup data when resources are deleted out-of-band.
12. Maintain separate reconciliation if proactive drift detection is needed.
13. Protect parameters, provider credentials, tenant context, and audit logs.
14. Test scenarios where external resources are deleted alongside indeterminate provider errors.

## 17. Key Principles to Remember

- `GET /v2/service_instances/{instance_id}` is an optional endpoint enabled by `instances_retrievable: true`.
- Once retrieval capability is advertised, the broker must support all plans of that service offering.
- `200 OK` should only be returned when the instance still exists and the broker holds current information.
- `404 Not Found` is used when the instance does not exist or provisioning is still in progress.
- `422 ConcurrencyError` is used when the instance is being updated.
- GET retrieve does not use `410 Gone`; that code belongs to the semantics of other operations such as delete and asynchronous deprovision polling.
- A provider 404 proves a resource is lost only after the broker verifies the correct resource ID, account, region, and ownership.
- Timeouts, 401/403, and 5xx are not evidence that the resource has been deleted.
- Upon detecting a primary resource lost out-of-band, mark `MISSING`, return 404, and retain a tombstone for cleanup/reconciliation.
- GET must not recreate resources; repair must be a controlled workflow.

## References

- [Open Service Broker API v2.17 – Fetching a Service Instance](https://github.com/cloudfoundry/servicebroker/blob/v2.17/spec.md#fetching-a-service-instance): `instances_retrievable` capability, GET route, response fields, and `200`/`404`/`422` statuses.
- [Open Service Broker API v2.17 – Service Broker Errors](https://github.com/cloudfoundry/servicebroker/blob/v2.17/spec.md#service-broker-errors): error response rules and `ConcurrencyError` code.
- [Spring Cloud Open Service Broker 4.4.1 – Service Instance Retrieval](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/#service-instance-retrieval): requirement to implement `getServiceInstance()` when the catalog enables retrieval.
- [Spring Cloud Open Service Broker 4.4.1 – ServiceInstanceService](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/service/ServiceInstanceService.html): interface for instance lifecycle and retrieval.
- [Spring Cloud Open Service Broker 4.4.1 – ServiceInstanceDoesNotExistException](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/exception/ServiceInstanceDoesNotExistException.html): how the framework maps the exception to `404` on retrieve and `410` on delete.
- [Spring Cloud Open Service Broker 4.4.1 – GetServiceInstanceRequest](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/model/instance/GetServiceInstanceRequest.html): request model for `getServiceInstance()`.
- [Spring Cloud Open Service Broker 4.4.1 – GetServiceInstanceResponse](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/model/instance/GetServiceInstanceResponse.html): response model and returnable fields.
