# CreateServiceInstanceRequest and Data to Verify Before Creation

Provisioning is the operation where the platform asks the service broker to create a new service instance from a service and plan published in the catalog. In the Open Service Broker API (OSB API), the platform sends `PUT /v2/service_instances/{instance_id}` with a request body containing `service_id`, `plan_id`, and related data. When implemented with Spring Cloud Open Service Broker, this request is mapped into the `CreateServiceInstanceRequest` model for the handler to process.

Before calling a backing service to create a database, cache, queue, or cloud resource, the broker must thoroughly verify the identifiers, service/plan, parameters, context, ownership, quota, and current state. Skipping these checks can cause the broker to provision the wrong plan, create resources for an invalid tenant, exceed limits, or create duplicate resources when the platform retries the request.

In the `SPRING_CLOUD_SERVICE_BROKER` module, this lesson focuses on reading `CreateServiceInstanceRequest`, distinguishing protocol data from business data, and building a preflight workflow before executing side effects. These principles apply when integrating with Cloud Foundry, Kubernetes via an OSB-compatible component, or another platform.

## Learning Objectives

After this lesson, you will be able to:

- Describe the OSB API provision request and the role of `CreateServiceInstanceRequest`.
- Distinguish data located in the path, query parameters, headers, and JSON body.
- Verify `service_id` and `plan_id` against the catalog published by the broker.
- Validate `parameters`, context, tenant permissions, quota, and backing service capabilities.
- Design an idempotent workflow when `instance_id` is resent.
- Know when to persist state and begin calling the provider.
- Map preflight errors to appropriate OSB API responses.

## 1. What Does a Provision Request Contain?

The platform sends a provision request to the service instance endpoint. An illustrative request:

```http
PUT /v2/service_instances/instance-7f21?accepts_incomplete=true HTTP/1.1
Host: broker.example.internal
X-Broker-API-Version: 2.17
Content-Type: application/json
Accept: application/json
Authorization: Basic <credentials>

{
  "service_id": "postgres-service",
  "plan_id": "standard-plan",
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-42",
    "space_guid": "space-dev"
  },
  "parameters": {
    "database_name": "orders",
    "storage_gb": 20,
    "backup_enabled": true
  }
}
```

The components do not all live inside the JSON body:

| Location | Value | Role |
|---|---|---|
| HTTP method | `PUT` | Requests creating or establishing a service instance at the URI. |
| Path | `/v2/service_instances/{instance_id}` | Identifies the instance the platform wants to create; the ID is platform-managed. |
| Query | `accepts_incomplete=true` | Indicates the platform accepts an asynchronous result if the operation needs to run in the background. |
| Header | `X-Broker-API-Version` | Specifies the OSB API version used by the client. |
| Header | `Authorization` | Provides the platform's authentication credentials to the broker. |
| Body | `service_id`, `plan_id` | Selects the service and plan in the catalog. |
| Body | `context` | Carries platform or deployment environment context. |
| Body | `parameters` | Carries service-specific configuration options. |

`instance_id` is not a user-chosen parameter. It lives in the path and is the key identifier that lets the broker link the request, internal record, provider resource, and subsequent operations. Similarly, `accepts_incomplete` is a protocol query parameter, not a key inside `parameters`.

Environment fields such as `organization_guid` and `space_guid` used to be passed at the top level in older requests; they have been moved into `context` in the OSB API contract. When integrating with older platforms, the broker must comply with the supported API version and have clear compatibility rules.

## 2. `CreateServiceInstanceRequest` in Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides request models for each OSB API operation. `CreateServiceInstanceRequest` represents the provision request data after the protocol layer receives the HTTP request and maps fields according to the contract.

From a business logic perspective, the handler needs to read the following groups of information:

- Identifiers of the selected service and plan.
- Platform context, along with compatible environment fields if supported by the library version.
- Parameters requested by the user for the instance.
- Information indicating whether the platform accepts asynchronous processing.
- The service instance identifier extracted from the endpoint path.

Java property names in the model may differ from OSB API JSON names. For example, `service_id` in the protocol is often represented using the service definition concept in Spring Cloud Open Service Broker's model. Therefore, when reading models or writing handlers, rely on the API of the exact dependency version in your project; do not assume Java accessor names match JSON keys verbatim.

A conceptual handler can be structured as follows:

```java
public Mono<CreateServiceInstanceResponse> createServiceInstance(
        CreateServiceInstanceRequest request) {

    return requestValidator.validate(request)
            .flatMap(validatedCommand -> provisioningService.provision(validatedCommand));
}
```

This is a structural illustration, not a mandatory signature for every library version. The main idea is that the handler receives the protocol model, passes it through a validation step, and builds a verified internal command before invoking provisioning logic.

The provider adapter should not read an unvalidated request object directly and arbitrarily decide the service, tenant, or plan. Separating validation from provisioning keeps the boundary between the OSB protocol and provisioning business logic clear.

## 3. Verifying Identifiers and Service/Plan

This is the first group of checks because they determine what kind of resource the broker will create.

### 3.1. Checking `instance_id`

The broker needs to validate the identifier taken from the path:

- The value must be present and conform to a valid format per platform/broker conventions.
- It must be used consistently in the data store and when calling the backing service.
- Do not generate a different ID and lose the link to the platform-supplied ID.
- It must be looked up before creating a new instance to detect an already existing instance or an in-progress operation.

`instance_id` is the natural idempotency key for the service instance lifecycle within the broker's scope. It does not prove the caller owns the instance; authorization must still be verified based on client identity and trusted ownership data.

### 3.2. Verifying `service_id`

`service_id` must refer to a service published by the broker in its catalog. The broker needs to check:

- Whether the service ID exists in the current catalog.
- Whether the service is currently open for new provisioning or has been deprecated/retired.
- Whether the broker has the corresponding adapter or execution mechanism.
- Whether the service's capabilities and policies allow the provision operation.

Do not use display names like `PostgreSQL Database` in place of a stable ID. Display names can change for UI purposes; the ID is the key the platform uses in requests.

### 3.3. Verifying `plan_id`

A plan must belong to the exact selected service. A plan existing under a different service does not make the `service_id`/`plan_id` pair valid.

Example:

| Service | Plan | Result |
|---|---|---|
| `postgres-service` | `standard-plan` belonging to PostgreSQL | Valid if the plan is open for provisioning. |
| `postgres-service` | `redis-small-plan` belonging to Redis | Invalid because the plan does not belong to the service. |
| `unknown-service` | `standard-plan` | Invalid because the service does not exist. |

In addition to checking the relationship, the broker must verify that the plan still permits creating new instances, is not disabled, does not exceed tenant limits, and has a corresponding backing service configuration. A plan appearing in the catalog does not necessarily mean every tenant is eligible to use it.

### 3.4. Checking Capabilities and Policies

The broker must know which operations a service and plan support. If a service is marked non-bindable, that affects the later bind step; it does not automatically mean provisioning is forbidden. Similarly, plan update capability and plan limits must be checked according to the specific operation being executed.

The catalog is the contract published to the platform. Validation logic in the handler and provider adapter must be consistent with the catalog; do not accept a plan that the broker has published as unavailable or unexecutable.

## 4. Validating `parameters` Against Schema and Business Rules

`parameters` holds service-specific options. In the PostgreSQL example, the user requests a database name, storage size, and backup policy. This data must be validated before calling the provider.

### 4.1. Structure and Data Type Checks

Example rules:

| Parameter | Expected type | Check |
|---|---|---|
| `database_name` | String | Non-empty, valid length and characters per the provider. |
| `storage_gb` | Integer | Positive number, within the plan's limits. |
| `backup_enabled` | Boolean | Accepts a true boolean, not an arbitrary string. |

Successful JSON parsing does not mean parameters are valid. `storage_gb: -10` is a syntactically valid JSON integer but invalid for business rules. Likewise, the string `"true"` should not automatically be treated as a boolean if the schema requires a boolean type.

### 4.2. Matching Schema Against the Plan

The broker can publish parameter schemas in the catalog so the platform can render forms or validate early. The handler must still validate server-side:

1. Check that the object has the right type and does not exceed size limits.
2. Check required fields, data types, formats, and value ranges.
3. Check whether each key is supported in the provision operation.
4. Apply defaults per published rules if a field is allowed to be omitted.
5. Cross-check limits against the specific plan and tenant policy.

For example, `storage_gb` might be capped at 50 GB on the `small` plan but up to 500 GB on the `standard` plan. You should not check only a global limit and ignore the selected plan.

### 4.3. Handling Unsupported Keys

If a client sends `replica_count` when the service does not support replica configuration, the broker needs clear behavior. Depending on policy, the broker can reject the request and indicate the invalid parameter. Silently ignoring keys often causes confusion because users assume the configuration was applied.

Do not pass parameters directly into SQL, shell commands, or URLs without validation. Convert them into validated internal types and use safe backing service APIs.

## 5. Verifying Context and Tenant Ownership

Context helps the broker understand which platform sent the request and which environment the resource belongs to. For instance, Cloud Foundry may supply platform, organization, and space information; a Kubernetes adapter may use context matching the cluster, namespace, or tenant it manages.

The broker needs to verify:

- Whether the context has a valid structure for the supported platform and version.
- Which fields are required in the current integration.
- Whether the context is consistent with the organization/tenant stored in the system.
- Whether the authenticated client has permission to create resources for that tenant.
- Whether the tenant is permitted to use the service/plan and has remaining quota.

Do not treat `organization_guid`, `space_guid`, namespace, or project name sent in the request as proof of authentication. These values can be used for routing or correlation, but authorization must come from the authenticated identity and authorization policies.

A typical authorization flow:

1. Authenticate the platform/client at the broker's security layer.
2. Extract the principal or caller info from a trusted security context.
3. Determine which tenants the caller is allowed to act on.
4. Match that tenant against the request context and broker policy.
5. Proceed only when the caller is allowed to provision the service/plan within this scope.

If the context lacks enough information to identify the tenant or conflicts with the authenticated identity, the broker must reject the request or require valid data per the integration contract. Do not default to an arbitrary tenant, as that can create resources under the wrong owner.

## 6. Checking Quota, Capacity, and Provider Capability

Even when the service, plan, and parameters are valid, the broker must still determine whether the resource can be provisioned under current conditions.

### 6.1. Tenant and Plan Quotas

Suppose a tenant is allowed at most 10 PostgreSQL instances and 500 GB total storage. The tenant currently has 9 instances totaling 470 GB. A new request asks for 40 GB:

- The instance count limit still allows creating a 10th instance.
- The total storage limit does not allow increasing from 470 GB to 510 GB.
- The broker must reject the request or apply another published allocation policy.

Quotas can apply per tenant, service, plan, environment, or globally across the broker. Checks must account for resources currently provisioning or quota already reserved for in-progress operations, preventing two concurrent requests from both seeing the same remaining quota.

### 6.2. Capacity and Provider Status

The broker can check whether the cluster/provider has remaining capacity, whether admin credentials are valid, whether the provider endpoint is healthy, and whether the deployment region supports the plan. Publishing a plan does not guarantee every region or every tenant can use it at all times.

If capacity checks are only estimates, the result cannot guarantee the provider will accept the subsequent operation. The broker must still handle provider errors and update operation status accurately.

### 6.3. Concurrency-Safe Quota Reservation

Do not implement a "read remaining quota, then increment it later" flow as two separate unsynchronized operations. Two concurrent requests could both read 30 GB available and each request 20 GB, pushing total allocation past the limit.

You can use a transaction with conditional updates, row locks, optimistic versioning, or an appropriate reservation mechanism. Reservation records should link to `instance_id`/operation so they can be released if provisioning fails or is canceled.

## 7. Idempotency and Checking for Existing Instances

The platform may resend a request due to timeouts, retries, or lost responses. The broker must check `instance_id` before creating resources so a repeated request does not create an extra database or cloud resource.

A typical decision table:

| Stored state | New request | Suggested behavior |
|---|---|---|
| No instance yet | Valid request | Reserve the ID and start the provisioning workflow. |
| Instance is already active with same service/plan/configuration | Equivalent duplicate request | Return an idempotent result per the contract; do not recreate the resource. |
| Instance is `provisioning` with the same request | Duplicate request while operation is running | Return a response consistent with the existing operation; do not launch a second worker. |
| Instance exists, but service/plan/parameters are incompatible | Conflicting request | Reject according to OSB API conflict rules. |
| Instance has been deprovisioned | New provision request with the same ID | Handle according to the broker's lifecycle policy and stored state; do not confuse a tombstone record with an active instance. |

To ensure this across multiple replicas:

- Enforce a unique constraint on the instance identifier within the broker's scope.
- Store a fingerprint of the normalized request containing the fields meaningful to provisioning.
- Persist state and operation records in a durable data store.
- Use a transaction or lock/reservation mechanism so only one new request is authorized to start.
- Use an idempotency key or deterministic resource name when calling the provider if the provider supports it.

Do not include raw passwords or secrets in a fingerprint that might be logged. If parameters contain secrets, normalize and compare them securely according to the broker's security design.

## 8. Calling the Backing Service Only After Preflight Passes

Preflight is the verification and preparation phase before side effects. Its goal is to catch data, authorization, plan, quota, and conflict errors before creating actual resources.

An appropriate sequence:

1. Receive the request, authenticate the caller, and check the OSB API version.
2. Read `instance_id` from the path, validate its format, and look up current state.
3. Verify `service_id`, `plan_id`, and their relationship in the catalog.
4. Validate `parameters` against schema, business rules, and plan limits.
5. Verify context, tenant permissions, and access policies.
6. Check available quota, reservations, and capacity.
7. Handle idempotency or conflicts with existing instances/operations.
8. Persist the instance record with initial state and operation/reservation in durable storage.
9. Only after all steps above succeed, call the provider to create the resource.
10. Update state and respond according to the OSB API contract.

```mermaid
flowchart TD
    A[Receive CreateServiceInstanceRequest] --> B[Authenticate caller and API version]
    B --> C[Check instance_id and existing state]
    C --> D[Verify service_id and plan_id]
    D --> E[Validate parameters]
    E --> F[Check context and tenant permissions]
    F --> G[Check quota and capacity]
    G --> H[Reservation and idempotency]
    H --> I[Persist instance/operation durably]
    I --> J[Call backing service]
    J --> K[Update state and response]
```

If any preflight step fails, the broker returns an appropriate error and does not call the provider. If persisting the reservation or operation fails, the broker must also not proceed with creating the resource because there would be no reliable state to track or clean up.

## 9. Synchronous and Asynchronous Handling After Preflight

After data is verified, the broker decides whether it can complete provisioning within the current request or needs to accept a background operation.

If it can finish synchronously, the broker calls the provider, stores the resource ID and `active` state, and returns a success response per the OSB API. If it takes a long time, the broker only returns `202 Accepted` when the platform sent `accepts_incomplete=true` and the broker can track the operation to a terminal state.

If the operation must run asynchronously but the platform does not accept async, the broker must reject per the contract rather than starting background work the platform cannot track. Operation state must be persisted before returning `202` so the very first poll can look it up.

When the provider times out after receiving the command, you cannot assume the resource was not created. The broker must look up by resource ID/idempotency key, reconcile state, or perform a safe retry. The final outcome must be written to the operation so the `last_operation` endpoint accurately returns `succeeded` or `failed`.

## 10. Mapping Request Data to an Internal Command

After preflight, protocol data should be converted into a strongly typed internal command. For example:

```java
public record ProvisionCommand(
        String instanceId,
        String serviceId,
        String planId,
        String tenantId,
        String databaseName,
        int storageGb,
        boolean backupEnabled
) {}
```

This command is an illustrative application-defined business model. It is not a standard JSON request and does not replace `CreateServiceInstanceRequest`. `tenantId` is placed into the command only after the broker authenticates and cross-checks authorization; never copy an unverified GUID directly from context.

The provider adapter receives the verified command and performs the concrete work. As a result, the adapter does not need to know HTTP structures, query parameters, or how the platform represents context. It only receives the data needed to create the resource.

## 11. Mapping Preflight Errors to OSB API Responses

When checks fail, the broker needs to return clear errors per the endpoint and supported OSB API version. The following table provides general guidance; exact codes must follow the provision operation contract:

| Scenario | Potentially suitable response group | Behavior |
|---|---|---|
| Malformed JSON or request structure | `400 Bad Request` | Indicate the invalid field or structure without leaking internals. |
| Unauthenticated caller | `401 Unauthorized` | Require valid authentication. |
| Caller lacks permission for the tenant | `403 Forbidden` | Do not proceed with resource creation. |
| Invalid service or plan | `422 Unprocessable Entity` per endpoint/API rules | Return an error with a stable code; do not call the provider. |
| Instance ID already tied to a different configuration | `409 Conflict` | Keep the existing resource intact. |
| Quota or business condition not met | Appropriate error response per contract | State the unmet condition and do not hold reservations permanently. |
| Provider unavailable before operation acceptance | Appropriate `5xx` | Return a server/dependency error and let the client act per retry policy. |

Error responses may contain `error` and `description`. Do not return passwords, tokens, stack traces, SQL statements, or sensitive infrastructure details. Log the correlation ID/operation ID for traceability while ensuring secrets are scrubbed from logs.

## 12. End-to-End Example: Creating a PostgreSQL Instance

A user selects `standard-plan` and requests an `orders` database with 20 GB capacity. The platform sends a provision request with a stable `instance_id`.

The broker executes:

1. Authenticate the platform through the security layer.
2. Look up `instance_id` to determine whether the request is a retry.
3. Verify that `postgres-service` and `standard-plan` exist, the plan belongs to the service, and provisioning is enabled.
4. Verify that `database_name` is valid, `storage_gb` is within plan limits, and `backup_enabled` is supported.
5. Verify that context points to a valid tenant and the caller is permitted to create PostgreSQL for that tenant.
6. Check the tenant's total quota and reserve 20 GB atomically.
7. Write the instance record in `provisioning` state along with the corresponding operation.
8. Call the provider to create the database using a stable resource name/idempotency key.
9. Save the provider resource ID, update the instance to `active`, and mark the operation `succeeded`.
10. Return a successful provision response; if processed asynchronously, the platform polls via `last_operation`.

If a duplicate request arrives while step 8 is running, the broker looks up the existing instance and operation and returns a consistent response. It does not create a second database. If a duplicate request uses the same ID with a different plan, the broker detects the conflict and returns an error.

## 13. Pre-Creation Checklist for Service Instances

- [ ] Caller is authenticated and authorized to call the broker.
- [ ] API version is supported.
- [ ] `instance_id` from the path is valid and has been looked up in the state store.
- [ ] `service_id` exists in the catalog and permits provisioning.
- [ ] `plan_id` exists, belongs to the right service, and is available.
- [ ] `parameters` match the schema, data types, value ranges, and plan limits.
- [ ] `context` matches the verified tenant and environment.
- [ ] Caller has permission to create resources for that tenant.
- [ ] Quota, reservations, and capacity have been checked safely against concurrency.
- [ ] Duplicate requests are recognized; conflicting requests are rejected.
- [ ] Instance/operation is durably persisted before calling the provider.
- [ ] Async is accepted only when the platform permits it and the broker can track the operation.
- [ ] Secrets do not appear in logs or error responses.

## Conclusion

`CreateServiceInstanceRequest` is the entry point for provisioning logic in Spring Cloud Open Service Broker. Before creating resources, the broker must verify the instance identifier, service/plan pair, parameters, context, tenant authorization, quota, capacity, and current state. Only after necessary checks and reservations are durably saved should the broker invoke the backing service. Combining preflight validation with idempotency and operation tracking makes provisioning predictable, safe under retries, and easy to operate in Cloud Foundry or OSB API-compatible platforms.
