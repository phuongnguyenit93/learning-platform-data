# Registering a Broker with Multiple Foundations Using platformInstanceId

In the **SPRING_CLOUD_SERVICE_BROKER** module, an organization may operate multiple Cloud Foundry foundations—such as development, staging, and production—while sharing a single Spring Cloud Service Broker service. Each foundation registers the broker with the same endpoint and the same catalog offerings and plans, while service instances created in each foundation must be managed independently.

Challenges arise when each foundation sends OSB API requests to the same broker. Foundations may generate identical service instance IDs or binding IDs by value, yet they belong to different platforms. If the broker uses only instance ID as a global key, data and operations across foundations can collide. A deprovision request from foundation A could even risk affecting a resource created by foundation B if the broker fails to identify the origin accurately.

The Open Service Broker API provides the **platformInstanceId** query parameter to distinguish platform instances when a single broker is registered with multiple platform instances. The broker must use this value as part of its identifier namespace, combined with instance ID, binding ID, and operation ID. This lesson covers registering a shared broker across multiple Cloud Foundry foundations, accepting `platformInstanceId`, structuring persistence and idempotency, enforcing trust boundaries, and operating safely.

## 1. Single Broker Shared Across Multiple Foundations

Suppose an organization operates three Cloud Foundry foundations:

- **cf-dev:** development environment.
- **cf-staging:** pre-release testing environment.
- **cf-prod:** production environment.

All three foundations register the same broker endpoint—for instance, a service broker running at an internal URL. The broker publishes a PostgreSQL catalog with `small`, `standard`, and `enterprise` plans. Users in each foundation can provision service instances according to that foundation's permissions.

~~~mermaid
flowchart TD
    A["Cloud Foundry foundation DEV"] -->|OSB API + platformInstanceId DEV| B["Shared Spring Cloud Service Broker"]
    C["Cloud Foundry foundation STAGING"] -->|OSB API + platformInstanceId STAGING| B
    D["Cloud Foundry foundation PROD"] -->|OSB API + platformInstanceId PROD| B
    B --> E["Platform namespace / instance registry"]
    E --> F["Provider adapters"]
    F --> G["Cloud database / Kubernetes / infrastructure"]
~~~

The broker has a shared deployment or cluster of deployments, yet treats each foundation as an isolated platform namespace. Foundations can use the same service offering IDs and plan IDs because they consume the same catalog. However, instances and bindings created from different foundations must be stored under their respective `platformInstanceId` scopes.

Distinguish two concepts:

- **One broker endpoint:** the HTTP address called by multiple foundations.
- **Multiple platform instances:** distinct foundations sharing that endpoint.

Sharing an endpoint does not mean sharing tenant data, service instances, bindings, or access rights. The broker must isolate resources by foundation and by tenant within each foundation.

## 2. What Is platformInstanceId?

**platformInstanceId** is an identifier sent by the platform in the query string of OSB API requests so the broker knows which platform instance originated the request. When a broker is registered with multiple foundations, this value distinguishes foundations calling the same endpoint.

Illustrative example:

~~~http
PUT /v2/service_instances/instance-7f3a?platformInstanceId=cf-foundation-dev
X-Broker-API-Version: 2.17
Content-Type: application/json
~~~

The exact same instance ID can appear in a request from another foundation:

~~~http
PUT /v2/service_instances/instance-7f3a?platformInstanceId=cf-foundation-prod
X-Broker-API-Version: 2.17
Content-Type: application/json
~~~

These two requests belong to two different platform namespaces. The broker must not treat them as the same service instance merely because the path contains the same instance ID.

Key principles:

- Treat `platformInstanceId` as an opaque platform-supplied value; do not parse it by foundation naming conventions unless specified by contract.
- Persist the exact value after validating permitted length and format.
- Do not use `platformInstanceId` as a substitute for service instance ID, binding ID, or tenant ID.
- Do not treat `platformInstanceId` by itself as a credential or proof of authorization.
- Keep the value stable across the platform instance's lifecycle; if it changes, plan migration and mapping carefully.
- If a broker is shared across multiple foundations, never ignore the parameter and merge all resources into a single global namespace.

The actual value sent by Cloud Foundry depends on platform version and configuration. The broker must verify the behavior of each integrated foundation and comply with the OSB API version supported by the platform.

## 3. platformInstanceId Differs from Context and Tenant ID

Three kinds of identifiers are commonly confused:

| Value | Represents | Example |
|---|---|---|
| **platformInstanceId** | A platform instance/foundation | cf-foundation-prod |
| **tenant_id** | Customer or ownership scope inside the platform | tenant-payments |
| **service_instance_id** | A platform-identified service instance | instance-7f3a |

One foundation can contain many organizations, spaces, or tenants. One tenant can have many service instances. Therefore, `platformInstanceId` only establishes a namespace at the platform level; it does not replace tenant scoping.

`context` in the request body may contain organization GUID, space GUID, or other metadata. The broker should use a platform adapter to validate and normalize `context`, then resolve the tenant. Never take tenant ID from `platformInstanceId` or infer a tenant from a foundation name string.

An internal model:

~~~text
platformInstanceId
    └── tenant_id
          └── service_instance_id
                └── binding_id
                      └── provider credential/resource
~~~

When processing a request, the broker should check both platform namespace and tenant ownership. A request with a valid `platformInstanceId` whose tenant context does not match the instance owner must still be rejected.

## 4. Registering the Broker on Each Cloud Foundry Foundation

Each foundation manages its own broker registration. With the Cloud Foundry CLI, an administrator logs in to the target foundation and registers the same broker endpoint in that foundation.

Illustrative example:

~~~bash
cf api https://api.cf-dev.example.invalid
cf login
cf create-service-broker shared-postgres-broker BROKER_USERNAME BROKER_PASSWORD https://broker.example.invalid
cf enable-service-access postgresql
~~~

Repeat the registration process on staging and production foundations:

~~~bash
cf api https://api.cf-staging.example.invalid
cf login
cf create-service-broker shared-postgres-broker BROKER_USERNAME BROKER_PASSWORD https://broker.example.invalid
cf enable-service-access postgresql

cf api https://api.cf-prod.example.invalid
cf login
cf create-service-broker shared-postgres-broker BROKER_USERNAME BROKER_PASSWORD https://broker.example.invalid
cf enable-service-access postgresql
~~~

The URLs, broker names, credentials, and service access commands in the examples are illustrative. In real deployments, administrators must use real API endpoints and foundation names, securely managed secrets, and appropriate service access rights.

Each foundation maintains its own registration record, even though the broker URL is identical. Each platform calls the catalog endpoint to fetch offerings/plans and calls lifecycle endpoints when users provision, update, bind, or deprovision.

### 4.1. Shared Catalog or Separate Catalogs?

If foundations share the same product, the broker typically publishes identical service IDs, plan IDs, schemas, and capabilities to all of them. Each foundation can still enforce its own service access or entitlements on the Cloud Foundry side.

If catalogs or capabilities differ substantially across foundations, determine clearly whether the broker can express those differences under the contract and platform version. Do not alter the same service ID in ways that cause foundations caching the catalog to misinterpret semantics. If completely independent catalogs are needed, separate broker endpoints or separate deployments/configurations may be better than cramming every divergence into one shared broker.

## 5. OSB API Requests Carrying platformInstanceId

When the platform supports multi-platform identification, the broker receives `platformInstanceId` in the query string of the corresponding service lifecycle requests.

Provision example:

~~~http
PUT /v2/service_instances/instance-7f3a?platformInstanceId=cf-foundation-dev&accepts_incomplete=true
X-Broker-API-Version: 2.17
Content-Type: application/json
~~~

Create binding example:

~~~http
PUT /v2/service_instances/instance-7f3a/service_bindings/binding-billing?platformInstanceId=cf-foundation-dev
X-Broker-API-Version: 2.17
Content-Type: application/json
~~~

Update example:

~~~http
PATCH /v2/service_instances/instance-7f3a?platformInstanceId=cf-foundation-dev
X-Broker-API-Version: 2.17
Content-Type: application/json
~~~

Deprovision example:

~~~http
DELETE /v2/service_instances/instance-7f3a?platformInstanceId=cf-foundation-dev&accepts_incomplete=true
X-Broker-API-Version: 2.17
~~~

Last operation example:

~~~http
GET /v2/service_instances/instance-7f3a/last_operation?platformInstanceId=cf-foundation-dev&operation=op-123
X-Broker-API-Version: 2.17
~~~

Exact query parameters and endpoints must adhere to the OSB API version sent by the foundation. The broker should not assume `platformInstanceId` always appears on every request in every version. Verify actual requests and the supported version's contract, and explicitly handle missing parameters when multi-foundation mode is enabled.

The catalog is metadata describing offerings and plans, typically shared. Do not place instance or tenant data into the catalog merely to distinguish foundations. For the catalog endpoint, follow the corresponding OSB API/platform contract; do not unilaterally require `platformInstanceId` if the endpoint and version do not specify it.

## 6. Creating Composite Namespaces for Resource Identity

In a single-foundation model, a broker might use instance ID as its primary key. When multiple foundations call one broker, switch to composite keys.

Suggested keys:

| Entity | Business Key |
|---|---|
| Service instance | `platform_instance_id` + `instance_id` |
| Service binding | `platform_instance_id` + `instance_id` + `binding_id` |
| Async operation | `platform_instance_id` + `operation_id` |
| Request idempotency | `platform_instance_id` + resource identity + operation type |
| Tenant mapping | `platform_instance_id` + platform tenant reference |
| Provider resource mapping | provider account + external resource key |

For example, two foundations create instances sharing the ID `instance-7f3a`:

| platform_instance_id | instance_id | tenant_id | provider_resource_id |
|---|---|---|---|
| cf-foundation-dev | instance-7f3a | tenant-dev | pg-dev-991 |
| cf-foundation-prod | instance-7f3a | tenant-prod | pg-prod-441 |

Both records are valid because their platform namespaces differ. If the broker only has a unique constraint on `instance_id`, the second request will falsely be treated as a duplicate or overwrite the first resource.

### 6.1. Illustrative Database Schema

~~~sql
CREATE TABLE service_instance (
    platform_instance_id VARCHAR(128) NOT NULL,
    instance_id VARCHAR(128) NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    service_id VARCHAR(128) NOT NULL,
    plan_id VARCHAR(128) NOT NULL,
    provider_resource_id VARCHAR(256),
    lifecycle_state VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (platform_instance_id, instance_id)
);

CREATE TABLE service_binding (
    platform_instance_id VARCHAR(128) NOT NULL,
    instance_id VARCHAR(128) NOT NULL,
    binding_id VARCHAR(128) NOT NULL,
    principal_id VARCHAR(256),
    credential_ref VARCHAR(512),
    status VARCHAR(32) NOT NULL,
    PRIMARY KEY (platform_instance_id, instance_id, binding_id),
    FOREIGN KEY (platform_instance_id, instance_id)
      REFERENCES service_instance(platform_instance_id, instance_id)
);
~~~

This is an illustrative schema. A production schema needs appropriate indexes, timestamps, foreign keys, encryption, and migrations. Every repository query must always include `platform_instance_id` in search and update predicates.

### 6.2. Do Not Just Add a Column While Leaving Global Unique Keys

If you add `platform_instance_id` to entities while leaving global unique constraints on `instance_id` or `binding_id`, the broker will still suffer collisions. Audit consistently across:

- Primary keys.
- Unique constraints.
- Foreign keys.
- Repository query methods.
- Cache keys.
- Distributed lock keys.
- Idempotency keys.
- Provider external names.
- Audit and metrics dimensions.

Every layer must use the same namespace to prevent a request from looking up the right database record while hitting the wrong cache entry or distributed lock.

## 7. Idempotency Must Be Scoped to the Foundation

Platforms may retry requests due to timeouts. The same instance ID from two foundations is not the same resource. Therefore, request fingerprints and idempotency keys must include `platformInstanceId`.

Example idempotency keys:

~~~text
cf-foundation-dev:instance-7f3a:provision
cf-foundation-prod:instance-7f3a:provision
~~~

When receiving a retry:

1. Resolve `platformInstanceId`.
2. Build the composite resource identity.
3. Normalize the request and compute its fingerprint.
4. Look up the reservation or operation within that namespace.
5. If fingerprints match, return or resume the existing result.
6. If fingerprints differ, return conflict per policy.
7. If no record exists, reserve the resource within a transaction.

Never look up operations solely by instance ID. If DEV and PROD foundations share an instance ID, a retry request from DEV must never return an operation from PROD.

For bindings, the fingerprint must be bound to `platformInstanceId`, instance ID, and binding ID together. Unbind must also look up the exact composite binding so it never revokes another foundation's credentials.

## 8. Async Operations and last_operation in Multi-Foundation Mode

When provisioning, updating, or deprovisioning asynchronously, the platform polls `last_operation` using instance ID and operation token. The broker must namespace operations by `platformInstanceId`.

An operation record:

| Field | Meaning |
|---|---|
| **platform_instance_id** | Foundation owning the operation |
| **operation_id** | Operation token returned to the platform |
| **instance_id** | Related instance |
| **operation_type** | Provision, update, or deprovision |
| **state** | Accepted, running, succeeded, or failed |
| **request_fingerprint** | Identifies retries |
| **provider_request_id** | Request ID on the provider side |
| **created_at / updated_at** | Timestamps |
| **completed_at** | Completion timestamp |

When the platform calls `last_operation`, the broker must check `platformInstanceId`, instance ID, and operation ID together. An operation token is not an authorization credential; the broker still authenticates the foundation and checks ownership.

A database index could be:

~~~sql
CREATE UNIQUE INDEX uq_operation_platform_token
ON service_operation(platform_instance_id, operation_id);
~~~

Even if the broker generates globally random operation tokens, still persist `platformInstanceId` and verify the namespace. Do not rely on the low probability of token collisions to skip ownership checks.

## 9. Catalog and Plans When Multiple Foundations Register Together

The catalog is typically shared if the broker serves the same product to every foundation. Fields such as service ID, plan ID, tags, metadata, schemas, `bindable`, and `plan_updateable` should remain consistent across foundations.

An illustrative catalog:

~~~json
{
  "services": [
    {
      "id": "service-postgresql",
      "name": "postgresql",
      "description": "Managed PostgreSQL",
      "bindable": true,
      "plan_updateable": true,
      "plans": [
        {
          "id": "plan-small",
          "name": "small",
          "description": "Plan for small workloads"
        },
        {
          "id": "plan-standard",
          "name": "standard",
          "description": "Plan for production"
        }
      ]
    }
  ]
}
~~~

Keep service IDs and plan IDs consistent across foundations when they represent the same offering. If a plan ID carries the same value yet has different semantics across foundations, the broker needs clear policies and must avoid misleading platforms into treating disparate plans as equivalent.

Certain differences can be controlled per foundation via service access, quotas, or entitlements. Never place secrets or foundation-specific tenant data into a shared catalog.

## 10. Platform Authentication and Binding Credentials to platformInstanceId

`platformInstanceId` is a query parameter sent by the platform; the broker should not trust it in isolation. If all foundations share one set of Basic Auth credentials, a compromised foundation could attempt to pass another foundation's `platformInstanceId`.

A stronger approach is issuing dedicated credentials per foundation:

| Foundation | Broker Username/Principal | Allowed platformInstanceId |
|---|---|---|
| cf-dev | cf-dev-broker-client | cf-foundation-dev |
| cf-staging | cf-staging-broker-client | cf-foundation-staging |
| cf-prod | cf-prod-broker-client | cf-foundation-prod |

After authenticating a request, the broker identifies the logged-in principal and verifies that `platformInstanceId` belongs to that principal. If they do not match, reject the request before accessing resources.

If platform registration or environment constraints prevent separate credentials, use other trust controls such as mTLS identities, network allowlists, or signed gateway assertions. Never treat source IP alone as a durable identity if traffic traverses shared proxies or NAT.

### 10.1. Authentication and Authorization Are Two Separate Steps

- Authentication identifies which foundation/platform client is calling the broker.
- `platformInstanceId` selects the resource namespace in the request.
- `context` is used to resolve the tenant/organization/space inside the foundation.
- Authorization checks that the caller has permission to act on that specific instance or binding.
- Provider adapters use a least-privilege service identity to execute side effects.

A request with valid credentials whose `platformInstanceId` does not belong to those credentials must be rejected. A request with a valid `platformInstanceId` whose tenant context does not match the owner must also be rejected.

## 11. Provider Resource Naming and Tag Attribution

The broker may create resources in a shared cloud account or Kubernetes cluster. Resource names should avoid collisions across foundations.

An external key can be constructed from `platformInstanceId` and instance ID:

~~~text
cfdev-pg-instance-7f3a
cfprod-pg-instance-7f3a
~~~

Avoid using raw `platformInstanceId` directly if it may be long, contain invalid characters, or leak internal naming. You can derive a prefix from a stable shortened hash while storing the full mapping in the database.

Provider tags/labels should hold normalized references:

~~~json
{
  "managed_by": "spring-cloud-service-broker",
  "platform_instance_ref": "pfi-dev-7a91",
  "broker_instance_ref": "instance-7f3a",
  "service_id": "service-postgresql",
  "plan_id": "plan-standard"
}
~~~

Tags assist inventory and reconciliation, yet the database mapping remains the source of truth. Never use user-editable tags as proof of authorization.

## 12. Caches and Distributed Locks Must Be Namespaced

An easily overlooked bug is switching the database to composite keys while the cache still keys solely on instance ID.

Example wrong cache key:

~~~text
service-instance:instance-7f3a
~~~

Namespaced cache keys:

~~~text
service-instance:cf-foundation-dev:instance-7f3a
service-instance:cf-foundation-prod:instance-7f3a
~~~

Similarly, distributed locks for provision/update/deprovision must include `platformInstanceId`. Otherwise, an operation on the DEV foundation could mistakenly lock or release a lock belonging to the PROD foundation.

Apply the same rule to:

- Redis caches.
- Lock providers.
- In-memory caches.
- Request deduplication.
- Rate limiting if scoped by foundation.
- Metrics and audit aggregation.

Do not use an unvalidated `platformInstanceId` string directly in keys if it might contain separators or ambiguous characters. Encode or structure keys from distinct components.

## 13. Migrating from Single-Foundation to Multi-Foundation

If the broker initially served only one foundation, existing data may use instance ID alone as a key. When enabling multi-foundation support, perform a controlled migration.

A procedure:

1. Identify the existing foundation and the `platformInstanceId` that will represent it.
2. Add the `platform_instance_id` column to instance, binding, operation, and reservation tables.
3. Backfill legacy data with the verified `platformInstanceId` of the existing foundation.
4. Create composite primary/unique keys and foreign keys.
5. Update repository queries, cache keys, lock keys, and idempotency logic.
6. Update the API boundary to parse `platformInstanceId`.
7. Bind the foundation's credentials to its `platformInstanceId`.
8. Test requests from the existing foundation before onboarding a new foundation.
9. Enable registration on the second foundation once migration and testing finish.
10. Monitor collisions, missing `platformInstanceId`, and cross-foundation access attempts.

Never backfill `platformInstanceId` by guessing from environment names or hostnames. Verify the owning foundation for every legacy resource. If ownership cannot be determined, route the record into investigation rather than assigning a default.

### 13.1. Temporary Compatibility Mode

During transition, the broker may need to support requests without `platformInstanceId` from an older foundation. Allow fallback only when the broker is explicitly in single-foundation mode and only one namespace is configured.

Once multiple foundations are registered, requests missing `platformInstanceId` must be rejected if the broker cannot uniquely determine the source. Never fall back to a default foundation, as that risks accessing the wrong resources.

## 14. Spring Cloud: Handling platformInstanceId at the API Boundary

In Spring Cloud Service Broker, parse `platformInstanceId` at the HTTP/request adapter layer and pass it as part of internal commands. Do not let every repository read query strings or infer foundations on its own.

An internal model:

~~~java
public record PlatformScope(
    String platformInstanceId,
    String authenticatedPlatformPrincipal,
    String tenantId
) {}

public record ServiceInstanceKey(
    String platformInstanceId,
    String instanceId
) {}

public record ServiceBindingKey(
    String platformInstanceId,
    String instanceId,
    String bindingId
) {}
~~~

Resolver pseudocode:

~~~java
public PlatformScope resolveScope(
        String platformInstanceId,
        AuthenticatedPlatformPrincipal principal,
        Map<String, Object> context) {

    PlatformRegistration registration =
        platformRegistry.requireByPrincipal(principal.id());

    if (!registration.platformInstanceId().equals(platformInstanceId)) {
        throw new PlatformInstanceMismatchException();
    }

    TenantId tenantId = tenantResolver.requireTenant(
        registration,
        context
    );

    return new PlatformScope(
        registration.platformInstanceId(),
        principal.id(),
        tenantId.value()
    );
}
~~~

This is pseudocode illustrating responsibilities; how Spring Cloud Open Service Broker exposes query parameters and request metadata depends on the library version. Use the appropriate extension point to extract the query parameter and authenticated principal, then pass `PlatformScope` into application services.

### 14.1. Repository Methods Always Accept Scope

Example:

~~~java
public interface ServiceInstanceRepository {
    Optional<ServiceInstance> findByKey(ServiceInstanceKey key);

    ServiceInstance save(ServiceInstance instance);

    void deleteByKey(ServiceInstanceKey key);
}
~~~

Do not expose methods accepting only `instanceId` on multi-foundation execution paths if they could return resources from another namespace. If a global administrative use case exists, separate the method and require explicit admin privileges.

### 14.2. Provider Adapter Receives Verified Resource Mappings

The provider adapter should receive a resource reference already resolved by the broker from the composite key. Do not let the adapter construct provider resource names solely from instance ID. This prevents the adapter from inadvertently touching resources of another foundation.

## 15. Auditing, Metrics, and Operations per Foundation

When a broker is shared across multiple foundations, logs and metrics must show which foundation originated a request without exposing sensitive data.

Structured logs may include:

- Normalized `platformInstanceId`.
- Authenticated platform principal.
- Service instance ID or binding ID per logging policy.
- Internal tenant reference.
- OSB operation type.
- Correlation ID.
- Authorization outcome.
- Sanitized provider resource reference.

Never log Basic Auth passwords, raw originating identity payloads, or binding credentials.

Metrics should carry a `platformInstanceId` dimension when the number of foundations is finite and controlled. Do not place high-cardinality instance IDs, binding IDs, or tenant IDs into metric labels. Use logs/tracing for detailed identifiers.

An operations dashboard should track:

- Request count and error rate per foundation.
- Requests missing or carrying an invalid `platformInstanceId`.
- Authentication principal mismatches against `platformInstanceId`.
- Active provision/update/deprovision operations per foundation.
- Provider errors and timeouts per foundation/provider.
- Stuck quota reservations.
- Missing or duplicate resource mappings.
- Rejected cross-foundation mismatches.

## 16. Reconciliation and Disaster Recovery

The broker must reconcile both its internal database and provider resources. When multiple foundations share a broker, reconciliation must run within each namespace or apply explicit filtering.

A reconciliation process:

1. Read instance registry entries by `platformInstanceId`.
2. Look up provider resources using stored provider ID or external key.
3. Verify platform reference tags/labels.
4. Compare lifecycle state between broker and provider.
5. Classify missing, orphaned, duplicate, or stale mappings.
6. Raise issues scoped by foundation and tenant.
7. Execute controlled repair without deleting resources before confirming ownership.
8. Record audit logs and verify outcomes.

Backups and restores must also preserve `platformInstanceId` mappings. If a database is restored from a snapshot while losing platform registry or credential mappings, the broker may fail to identify which foundation owns which resources. Platform registration configs and secret references require dedicated backup/rotation procedures.

## 17. Multi-Foundation Testing

Tests must verify that the same endpoint properly handles requests from multiple foundations.

| Test Case | Foundation DEV | Foundation PROD | Expected Result |
|---|---|---|---|
| Same instance ID | `instance-7f3a` | `instance-7f3a` | Two independent instances |
| Same binding ID | `binding-billing` | `binding-billing` | Two independent bindings |
| Provision retry | Same platform ID + fingerprint | Unrelated | Only one resource in DEV |
| Cross-foundation lookup | Query DEV namespace | Request PROD | Does not read DEV resource |
| Deprovision | Delete DEV instance | PROD instance with same ID | Deletes only DEV resource |
| Async polling | DEV operation | PROD operation with hypothetical same token | Does not return cross-namespace state |
| Credential mismatch | DEV principal | PROD `platformInstanceId` | Rejected |
| Missing `platformInstanceId` | Multi-foundation mode | No namespace | Safely rejected |
| Catalog | Same service/plan IDs | Same service/plan IDs | Consistent metadata when catalog is shared |
| Cache | Same instance ID | Same instance ID | Isolated cache entries |
| Lock | Update DEV | Update PROD | Independent locks per namespace |
| Migration | Legacy resource | Second foundation | Correct owner backfilled, zero collisions |

Beyond unit tests, run integration tests with two independent platform clients, each with its own credentials and `platformInstanceId`. Inspect database keys, provider external names, cache keys, and audit events. Checking HTTP responses alone is insufficient to detect cross-written data.

## 18. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Ignoring `platformInstanceId` | Resource IDs across foundations can collide | Use composite identity |
| Treating `platformInstanceId` as tenant ID | Loss of tenant isolation within a foundation | Separate platform scope and tenant scope |
| Sharing Basic Auth without binding principal to platform ID | A foundation can spoof another foundation's namespace | Dedicated credentials or controlled trust assertions |
| Adding column only while keeping global unique `instance_id` | Collisions still happen | Update primary/unique keys and every query |
| Cache key uses instance ID alone | Returns cross-foundation data | Namespace caches and locks |
| Operation lookup by instance ID alone | Polls the wrong operation | Scope operations by `platformInstanceId` |
| Unnamespaced provider resource names | Provider resource collisions | Stable external key with platform reference |
| Default fallback platform ID in multi-foundation mode | Requests missing ID can hit the wrong foundation | Reject when source cannot be uniquely resolved |
| Using catalog metadata to store foundation state | Wrong catalog scope and caching issues | Separate catalog from instance registry |
| Migration backfill with guessed values | Misattributes ownership of legacy resources | Verify owners before migration |
| Reconciliation without platform filtering | Can modify or delete another foundation's resources | Scope all reconciliation by platform namespace |

## 19. Checklist for Registering a Broker with Multiple Foundations

Before onboarding a new foundation, verify:

- [ ] Broker endpoint is securely reachable from each foundation.
- [ ] Each foundation has its own broker registration and appropriate service access.
- [ ] Catalog service IDs and plan IDs are consistent if offerings are shared.
- [ ] Broker receives `platformInstanceId` per supported OSB API/platform version.
- [ ] `platformInstanceId` is validated and persisted as an opaque namespace.
- [ ] Authentication principal is bound to allowed `platformInstanceId` values.
- [ ] Tenant context is resolved separately inside each foundation.
- [ ] Instance identity uses `platformInstanceId` + instance ID.
- [ ] Binding identity uses `platformInstanceId` + instance ID + binding ID.
- [ ] Operations, idempotency keys, caches, and distributed locks are namespaced.
- [ ] Provider resource naming and labels prevent cross-foundation collisions.
- [ ] Requests missing `platformInstanceId` are handled explicitly without ambiguous fallbacks.
- [ ] Single-foundation data migration verified resource ownership.
- [ ] Async polling and deprovisioning cannot access cross-foundation operations/resources.
- [ ] Audits and metrics can be analyzed per foundation without leaking secrets.
- [ ] Reconciliation, backup, and restore preserve platform mappings.
- [ ] Integration tests exist with at least two independent platform identities.

A single broker can serve multiple Cloud Foundry foundations through a shared endpoint and catalog, provided every resource lifecycle is namespaced by `platformInstanceId`. Combining `platformInstanceId` with instance ID, binding ID, operation ID, authentication principal, and tenant context lets the broker accurately identify request origins and prevent cross-foundation access. This is the foundation for scaling Spring Cloud Service Broker from one foundation to multiple Cloud Foundry environments while preserving idempotency, ownership, security, and reconcilability.
