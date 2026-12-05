# Authorization by Platform, Customer, Service, and Resource

A service broker may receive requests from multiple platforms, serve multiple customers, and manage multiple types of service instances. Successfully authenticating a platform proves only that the request comes from a caller trusted by the broker; that is not sufficient to let the caller operate on every tenant, every service, or every resource. The broker must verify permissions across multiple layers: which platform is calling, which tenant owns the scope, which services/plans are permitted, and whether the specific instance or binding belongs within the request's scope.

In the **SPRING_CLOUD_SERVICE_BROKER** module, authorization must cover the full Open Service Broker API (OSB API) lifecycle: catalog, provision, update, bind, unbind, deprovision, and last-operation queries. An appropriate model typically combines role-based access control (RBAC), attribute-based access control (ABAC), and ownership relationships across objects. Spring Security guards the HTTP boundary; the domain authorization service decides permissions on the resolved resource; repositories and databases further scope data by platform and tenant.

## 1. Authentication and Authorization Are Two Different Decisions

**Authentication** answers who the caller is and whether their credentials are valid. **Authorization** answers whether that caller is allowed to perform a specific action on a specific target in the current context.

For example, the broker receives a request:

~~~http
DELETE /v2/service_instances/orders-db-prod?service_id=svc-postgresql&plan_id=plan-production
Authorization: Bearer <platform-token>
~~~

A valid token may establish that the request comes from Cloud Foundry foundation **cf-prod-a**. However, the broker still must determine:

- Whether this foundation is registered and currently active.
- Which organization/space or tenant the request belongs to.
- Whether instance **orders-db-prod** was created under that platform scope.
- Whether the service and plan in the query match the stored instance.
- Whether the platform is permitted to deprovision the instance in its current state.
- Whether any policy prohibits deletion due to legal hold, retention, or operational state.

If the broker merely validates the token and permits every operation, a single leaked platform credential becomes access to all broker data.

A key rule: **authenticate the caller first, resolve the scope from a trusted source, and only then decide permissions on the resource**. Never use a caller-supplied instance ID, tenant ID, or context field as proof of ownership.

## 2. Four Layers of Authorization

The broker should separate at least four permission layers rather than collapsing every decision into one generic role.

| Layer | Question to Answer | Example |
|---|---|---|
| Platform | Which platform registration may call the broker and use which capabilities? | cf-prod-a is permitted to call provision and binding |
| Tenant/customer | Which tenant is permitted to use the broker and its services? | tenant-commerce holds a PostgreSQL entitlement |
| Service/plan | Which services, plans, regions, and capabilities may the tenant use? | Allowed to use the Standard plan, not the Enterprise plan |
| Resource | May the caller act on the specific instance/binding/operation? | Deprovision only instances belonging to the verified tenant and platform scope |

These layers are nested. Permission at an outer layer does not automatically grant all permissions at an inner layer. A platform may be authorized to call the bind endpoint, yet a specific request is still rejected because the tenant lacks an entitlement or the instance belongs to another tenant.

For example: platform **cf-prod-a** is allowed to provision PostgreSQL for tenant **tenant-commerce**; that tenant may use only the **standard** plan; instance **orders-db-prod** belongs to this tenant; a bind request from an application consumer is accepted only if the consumer is within the permitted scope. Each decision must check the corresponding layer.

## 3. Principal Model and Authorization Context

In Spring Security, an authenticated request typically carries an `Authentication` representing the caller. The broker should convert that principal into a normalized internal context rather than letting domain services read headers or JWT claims directly in many places.

An illustrative model:

~~~java
public record BrokerPrincipal(
    String subject,
    String clientId,
    String platformRegistrationId,
    Set<String> authorities
) {}

public record AuthorizationContext(
    BrokerPrincipal principal,
    UUID platformId,
    UUID tenantId,
    UUID platformScopeId,
    String correlationId
) {}
~~~

`BrokerPrincipal` represents the authenticated identity. `AuthorizationContext` holds the platform, tenant, and scope verified by the resolvers. The tenant ID and platform scope ID must come from trusted registrations/mappings; never copy caller-declared values directly into the context.

A request context can be constructed in sequence:

1. Spring Security validates the token, client certificate, or platform credential.
2. An authentication converter builds a principal carrying the platform registration reference.
3. The platform resolver checks that the registration is active and determines the platform ID.
4. The context resolver reads permitted platform metadata.
5. The tenant resolver maps the external organization/space/project/namespace to an internal tenant.
6. The domain service receives an immutable context to evaluate permissions and look up resources.

Never place tenant context manually into a `ThreadLocal` in reactive WebFlux and assume it persists across every callback. On the reactive stack, use Reactor Context or pass `AuthorizationContext` explicitly across command/service boundaries. On the imperative stack, a request-scoped context may be used if its lifecycle is controlled and always cleaned up properly.

## 4. Trusted Sources for Platform and Tenant

The OSB API can carry `context`, `bind_resource`, or `parameters`, but these fields do not equal an authenticated identity.

Example request context:

~~~json
{
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-123",
    "space_guid": "space-456"
  },
  "bind_resource": {
    "app_guid": "app-orders-api"
  }
}
~~~

The broker can use organization GUID, space GUID, and app GUID to identify scope or consumers, but it must verify them relative to the platform principal. Never let a caller arbitrarily send `tenant_id=tenant-admin` and treat that value as ownership.

### Cloud Foundry

The platform registration identifies the foundation. The broker maps organization/space GUIDs within that foundation to an internal tenant. If the same organization GUID appears on a different foundation, the two scopes remain independent.

### Kubernetes

Cluster identity must come from the adapter's registration or credentials. A namespace name alone cannot distinguish multiple clusters; namespace UIDs and cluster registrations help prevent a newly created namespace with the same name from inheriting an old namespace's permissions.

### Integration via an Adapter

If a controller or gateway calls the broker on behalf of a workload, the broker must determine whether the adapter is authorized to assert the consumer identity. If the gateway merely forwards an unsigned or unauthenticated header, that header is not trusted proof. Depending on the architecture, use workload identity, signed assertions, mTLS, or a dedicated API to verify consumers.

## 5. RBAC: Role-Based Permissions

RBAC assigns permissions to roles, then assigns roles to principals or groups. This is a convenient way to manage operational and administrative permissions.

Example internal roles:

| Role | Typical Permissions |
|---|---|
| PLATFORM_CLIENT | Call OSB endpoints under the granted platform registration |
| TENANT_OPERATOR | View and manage resources belonging to the assigned tenant scope |
| SERVICE_OPERATOR | Operate a specific service/plan |
| BROKER_SUPPORT | Read status and controlled diagnostics |
| BROKER_ADMIN | Manage registrations, entitlements, and policies |
| SECURITY_AUDITOR | Read audit/security events with read-only permissions |

Roles should not attempt to encode every tenant or resource condition directly. `TENANT_OPERATOR` does not mean operating across all tenants; the role must be bound to a specific tenant scope. Similarly, `SERVICE_OPERATOR` might manage PostgreSQL without having permissions on Redis.

Assignments can be represented as:

| Principal | Role | Scope |
|---|---|---|
| client-cf-prod-a | PLATFORM_CLIENT | platform cf-prod-a |
| user-ops-17 | TENANT_OPERATOR | tenant tenant-commerce |
| team-database | SERVICE_OPERATOR | service svc-postgresql, tenant tenant-commerce |
| audit-user-4 | SECURITY_AUDITOR | entire broker, read-only |

Never assign global admin roles to a platform client just to make OSB requests work. A platform client can be allowed to call a set of endpoints under its platform registration without having rights to read admin data or modify entitlements.

## 6. ABAC: Attribute- and Policy-Based Permissions

ABAC evaluates attributes of the principal, resource, action, and environment. It fits when the broker needs finer-grained conditions than roles alone.

A decision may evaluate:

- Principal: platform ID, client ID, authorities, authentication method.
- Resource: tenant ID, service ID, plan ID, instance state, sensitivity.
- Action: provision, update, bind, unbind, deprovision, retrieve.
- Environment: region, maintenance window, risk flag, request origin, policy version.

Example policy:

~~~text
ALLOW provision WHEN
  platform.status == ACTIVE
  AND tenant.status == ACTIVE
  AND tenant.entitlement CONTAINS requested.service_id
  AND requested.plan_id IN tenant.allowed_plans
  AND requested.region IN tenant.allowed_regions
  AND quota.available >= requested.capacity
~~~

Example policy for deprovision:

~~~text
ALLOW deprovision WHEN
  principal.platform_id == instance.platform_id
  AND resolved.tenant_id == instance.tenant_id
  AND requested.service_id == instance.service_id
  AND requested.plan_id == instance.plan_id
  AND instance.lifecycle_state IN allowed_delete_states
  AND NOT instance.legal_hold
~~~

These expressions are architectural pseudocode illustrating logic, not a built-in Spring Security policy language. They can be implemented using a Java policy service, a Spring `AuthorizationManager`, or a dedicated policy engine if complexity and governance requirements justify it.

## 7. Relationship-Based Access: Permissions Based on Ownership Relationships

Some decisions are expressed more naturally through relationships between objects:

- Platform registration owns platform scope.
- Platform scope maps to tenant.
- Tenant owns service instance.
- Service instance has service binding.
- Binding belongs to consumer.
- Operation targets instance or binding.

Example:

~~~mermaid
flowchart TD
    P["Authenticated Platform"] -->|registered scope| S["Platform Scope"]
    S -->|mapped to| T["Tenant"]
    T -->|owns| I["Service Instance"]
    I -->|contains| B["Service Binding"]
    B -->|granted to| C["Consumer"]
    I --> O["Lifecycle Operation"]
~~~

When handling `DELETE` binding, the broker must verify that the binding belongs to the right instance, the instance belongs to the resolved tenant, and the tenant belongs to the calling platform scope. Never simply look up a binding by `binding_id` and delete it.

Relationship checks also handle resource-sharing scenarios. If tenant A grants tenant B access to an instance, there must be an explicitly persisted share/grant relationship specifying permission scope, expiration, and grantor. Never infer sharing rights merely because a consumer ID exists in the request.

## 8. Permission Matrix by OSB Endpoint

A matrix helps define the minimum required permissions for each operation:

| Endpoint/action | Platform permission | Tenant/service checks | Resource checks |
|---|---|---|---|
| GET /v2/catalog | Permitted to read broker catalog | May filter catalog by entitlement if design supports it | Does not read instances |
| PUT service_instances/{id} | PROVISION | Tenant active, service/plan permitted, quota/region valid | ID unused within scope or retry with matching fingerprint |
| PATCH service_instances/{id} | UPDATE | Tenant still holds entitlement for the change | Instance within scope, state allows update |
| DELETE service_instances/{id} | DEPROVISION | Tenant and service policies allow teardown | Ownership, matching service/plan, binding/operation policy |
| PUT service_bindings/{binding} | BIND | Service bindable, tenant authorized | Instance active, valid consumer, binding belongs to instance |
| DELETE service_bindings/{binding} | UNBIND | Tenant may still revoke binding | Binding matches instance and ownership |
| GET last_operation | READ_OPERATION | Valid platform/tenant scope | Operation belongs to queried resource |

Permission names in the table are illustrative internal permissions. The OSB API defines endpoints and response contracts; it does not mandate these specific role/permission names.

### Does the Catalog Need Authorization?

The catalog is usually read by platforms to discover services and plans advertised by the broker. If the catalog is identical for all platforms, read access can be granted to authenticated platform clients. If the broker has per-tenant or per-platform entitlements, it can filter the catalog or plans by policy, while ensuring provision operations still re-verify permissions server-side.

Never rely on hiding a plan from the catalog as the sole security control. Callers can send `service_id` and `plan_id` directly; the broker must verify entitlements during provision and update.

## 9. Verifying Service and Plan Entitlements

Entitlements determine which services or plans a tenant may use. They may be based on commercial contracts, licenses, subscriptions, quotas, or operational policies.

Example model:

~~~java
public record ServiceEntitlement(
    UUID tenantId,
    String serviceId,
    Set<String> allowedPlanIds,
    Set<String> allowedRegions,
    int maximumInstances,
    boolean bindingAllowed,
    Instant validUntil
) {}
~~~

Before provisioning:

1. Verify the tenant is active.
2. Load the entitlement for the service ID.
3. Verify the plan ID is in the allowed list.
4. Verify the entitlement is neither expired nor revoked.
5. Verify the target region/provider.
6. Reserve quota if needed so two concurrent requests cannot both exceed the limit.
7. Record the entitlement/policy version used for the decision.

Entitlements must be re-checked on update if the operation increases capacity or changes plans. On deprovision, the tenant's entitlement may already have expired, yet the broker must still allow tearing down resources and revoking access. Never let an expired subscription prevent resources from being cleaned up.

## 10. Lifecycle-State Authorization

Permissions on a resource can depend on its current state. A principal authorized to update an instance must not be allowed to update it while the instance is deprovisioning.

Example state-based policy:

| State | Retrieve | Bind | Update | Deprovision |
|---|---|---|---|---|
| PROVISIONING | Per policy | Usually denied | Denied or serialized | Per cancellation/cleanup policy |
| ACTIVE | Allowed within scope | Allowed if bindable | Allowed if entitled | Allowed per policy |
| UPDATING | Read state | Per policy | Disallow conflicting operations | Serialize or temporarily reject |
| DEPROVISIONING | Read required state | Denied | Denied | Replay current operation |
| DEPROVISIONED | Per retention/tombstone | Denied | Denied | Idempotent per contract |
| FAILED | Read/diagnose | Per state and policy | Only when recovery is permitted | May allow cleanup |

This table is a reference policy; the broker must define concrete state transitions based on its backend and OSB API version. Never compute an `authorized=true` boolean at the start of a request and ignore state changes while the operation executes.

For destructive operations, also check legal hold, retention, approvals, or data protection policies if the system enforces those constraints. Such exceptions must be stored and audited.

## 11. Spring Security at the HTTP Boundary

Spring Security protects OSB endpoints using an authentication mechanism aligned with the platform. General example configuration for WebFlux:

~~~java
@Configuration
@EnableWebFluxSecurity
public class BrokerSecurityConfiguration {

    @Bean
    SecurityWebFilterChain brokerSecurity(
            ServerHttpSecurity http) {

        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/v2/catalog")
                    .hasAuthority("BROKER_CATALOG_READ")
                .pathMatchers("/v2/service_instances/**")
                    .hasAuthority("BROKER_OSB_CLIENT")
                .anyExchange().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt())
            .build();
    }
}
~~~

This is an illustrative configuration for a resource server using JWT. Actual authentication may be OAuth2, mTLS, or a credential mechanism supported by the platform. Authorities in the example represent normalized authorities produced by a converter/authorization layer.

Key considerations:

- Configuration must match the application's WebFlux or Servlet stack.
- Never enable both security stacks just to reuse one example.
- Never let sensitive OSB endpoints fall under `permitAll`.
- Verify issuer, audience, expiry, signature, and key rotation when using JWT.
- With mTLS, map the certificate identity to a platform registration and check revocation status.
- Never trust an `X-Platform-Id` header if a client can set it arbitrarily.
- Catalog and health/metrics endpoints require separate policies rather than sharing admin privileges.

`hasAuthority("BROKER_OSB_CLIENT")` is only an endpoint guard. It does not replace tenant, service, plan, and resource checks in the domain service.

## 12. Domain Authorization Service

A centralized policy service lets provision, bind, unbind, update, and deprovision handlers apply consistent rules.

Example:

~~~java
public interface BrokerAuthorizationService {
    Mono<Void> assertCanProvision(
        AuthorizationContext context,
        String serviceId,
        String planId,
        String region
    );

    Mono<Void> assertCanAccessInstance(
        AuthorizationContext context,
        ServiceInstance instance,
        BrokerAction action
    );

    Mono<Void> assertCanAccessBinding(
        AuthorizationContext context,
        ServiceInstance instance,
        ServiceBinding binding,
        BrokerAction action
    );
}
~~~

An implementation can combine roles, tenant mappings, and ownership:

~~~java
public Mono<Void> assertCanAccessInstance(
        AuthorizationContext context,
        ServiceInstance instance,
        BrokerAction action) {

    if (!instance.platformId().equals(context.platformId())) {
        return Mono.error(new ResourceNotFoundException());
    }

    if (!instance.tenantId().equals(context.tenantId())) {
        return Mono.error(new ResourceNotFoundException());
    }

    if (!actionPolicy.isAllowed(
            context.principal().authorities(),
            action,
            instance.serviceId(),
            instance.lifecycleState())) {
        return Mono.error(new AccessDeniedException(
            "Action is not permitted"
        ));
    }

    return Mono.empty();
}
~~~

This is architectural pseudocode; exception mappings and repository models must be adapted to the application. In some cases, returning the same not-found error for out-of-scope resources helps avoid revealing the existence of other tenants' resources. For resources confirmed to belong to the caller where the action is forbidden, a contract-appropriate access-denied error may be returned. Standardize this mapping across the broker and never leak sensitive data in error messages.

### Do Not Enforce Checks Only in Controllers

If authorization lives only in controllers or HTTP event flows, background workers and internal tasks can bypass it. Domain services should require an `AuthorizationContext` or an authorization decision derived from a trusted source. For workers, use a narrow-scoped service identity stored/delegated for the specific operation.

## 13. Repository Lookups Must Be Scoped

Authorization after loading a resource must still be paired with scoped queries. Never look up by a global ID and return the entity to arbitrary callers.

Spring Data example:

~~~java
public interface ServiceInstanceRepository
        extends ReactiveCrudRepository<ServiceInstance, UUID> {

    Mono<ServiceInstance>
    findByPlatformIdAndTenantIdAndExternalInstanceId(
        UUID platformId,
        UUID tenantId,
        String externalInstanceId
    );
}
~~~

If the contract guarantees instance IDs are unique within a platform, you can use platform ID and instance ID as a composite lookup and then verify the tenant against the stored record. Repository methods must reflect the designed unique keys.

When querying bindings, also scope by the parent instance:

~~~java
Mono<ServiceBinding> findByInternalInstanceIdAndExternalBindingId(
    UUID internalInstanceId,
    String externalBindingId
);
~~~

Avoid methods like `findById(externalInstanceId)` when the external ID is not the primary key and lacks explicit scoping. Database unique constraints are the last line of defense against concurrent requests; Java-side checks before insert are insufficient.

## 14. Protecting Binding Operations and Consumer Identity

Binding creates credentials or access permissions for a consumer. This operation requires checking both instance ownership and consumer authorization.

Before binding:

- The service definition has `bindable=true`.
- The instance belongs to the verified platform/tenant scope.
- The instance is in a state that permits binding.
- The service ID and plan ID match the instance metadata.
- Consumer identity is verified via the platform adapter.
- The tenant still holds binding entitlements and quota.
- Parameters are within the allowlist and cannot escalate privileges beyond policy.
- The binding ID does not already exist with a conflicting request.

Never use `app_guid`, workload name, or namespace from the request as sole proof that the consumer belongs to the tenant. The adapter must verify the consumer through platform APIs, signed contexts, or registered mappings.

On unbind, revoke only the permissions belonging to the specified binding. Never revoke shared credentials if other bindings still depend on them. When deprovisioning an instance, the broker must apply its policy to all remaining bindings and leave no active credentials behind.

## 15. Worker Permissions and Service-to-Service Identity

Asynchronous provision or deprovision can continue after the HTTP request finishes. Workers do not have the request's user session and must not run with global admin privileges.

When creating an operation, the broker persists the necessary details:

- Internal instance/binding ID.
- Verified platform ID and tenant ID.
- Operation type and operation ID.
- Resource specification or fingerprint needed for the task.
- Policy/entitlement version used for the decision.
- Service identity or execution scope authorized to run the operation.

The worker fetches the operation from the state store, verifies the current state, and acts strictly on the persisted target. Never accept a tenant ID, backend resource ID, or new permissions from a message payload without cross-checking the database.

Separate service accounts can be used per provider adapter. For example, a provision worker has permissions only to create and read the required resource type; a deprovision worker has delete rights scoped to the designated account/region. Provider credentials should be issued via workload identity or a secret manager with rotation and auditing.

If policy requires re-checking entitlements when the worker starts, define the decision point clearly: whether rights are evaluated at request receipt, at worker execution, or both. Never let a mid-flight entitlement change cause a worker to expand its scope of action. For deprovision, cleanup rights should generally be preserved to avoid orphaned resources even if the subscription has expired.

## 16. Deny by Default and Error Distinction

An ambiguous authorization decision must deny by default. Never treat a missing policy, entitlement read error, or policy engine timeout as an allow.

| Situation | Decision |
|---|---|
| Unauthenticated principal | Reject at the security filter |
| Suspended platform registration | Reject the request |
| Unable to resolve tenant scope | Reject; never auto-create mappings |
| Tenant lacks entitlement | Reject the service/plan operation |
| Service/plan absent from catalog or mismatched with instance | Reject the request |
| Resource outside platform/tenant scope | Reject and avoid revealing existence |
| Action absent from permission set | Reject |
| Policy service unavailable | Fail closed with an appropriate operational error |
| Worker operation no longer valid | Stop and mark state as needing reconciliation |
| Admin break-glass | Allow only through a dedicated flow with short expiry and full audit |

HTTP statuses and error bodies must be mapped according to the OSB API version and the broker's exception handler. Never return stack traces, tokens, internal tenant mappings, or backend credentials to the platform.

Distinguishing authentication errors, authorization errors, request errors, and missing resources aids operational diagnostics. However, for out-of-scope resources, intentionally using responses that do not reveal existence helps curb ID enumeration. Apply this decision consistently across endpoints.

## 17. Policy Caching and Permission Revocation

Authorization decisions can be cached to reduce load, but stale caches can preserve permissions after a tenant is suspended or an entitlement is revoked.

If caching, keys must include full scope:

~~~text
authz:{principal_id}:{platform_id}:{tenant_id}:{resource_id}:{action}:{policy_version}
~~~

Define:

- Short TTLs aligned with risk level.
- Invalidation when a platform/tenant/entitlement is suspended.
- Policy versions to discard old decisions.
- Never caching allows longer than the lifetime of the token or entitlement.
- Never using a shared cache missing tenant/platform scope.
- Failing closed when a critical decision cannot be verified.

For destructive or credential-issuing actions, perform direct checks or use very short caches. When an operation has been accepted and runs in the background, store the policy version alongside the operation so the initial decision remains explainable.

## 18. Auditing and Monitoring Authorization Decisions

Auditing must show who did what, on which object, under which policy, and with what outcome. A record can include:

| Field | Purpose |
|---|---|
| event_id | Identifies the audit event |
| timestamp | Time of decision |
| principal_id | Caller or service identity |
| platform_id | Platform registration |
| tenant_id | Resolved tenant scope |
| action | PROVISION, BIND, UPDATE, UNBIND, DEPROVISION |
| resource_type/resource_id | Instance, binding, or operation |
| decision | ALLOW or DENY |
| reason_code | Standardized reason code |
| policy_version | Policy version |
| correlation_id | Links to the request/operation |
| source | HTTP, worker, or admin workflow |

Never log tokens, passwords, private keys, connection URIs containing credentials, or raw request bodies. Audit events must be protected from unauthorized modification/deletion and governed by a retention policy.

Metrics can track deny counts by action/reason, suspended tenant counts, scope resolution errors, and worker operations halted by authorization. Avoid using tenant IDs or resource IDs as high-cardinality metric labels; use reason/action or normalized groups instead.

## 19. Administrative Permissions and Break-Glass

Broker administrators need broader permissions than platform clients, yet those permissions must also be controlled. Separate capabilities:

- Managing platform registrations.
- Creating/suspending tenant mappings.
- Managing service entitlements and plan availability.
- Viewing audit/security events.
- Running reconciliation.
- Force cleanup or handling stuck resources.

Break-glass is an emergency privilege for incident response when normal workflows cannot cope. It should require:

1. Strongly authenticated administrative identity.
2. Justification and ticket/incident reference.
3. Specific resource/action scope.
4. Short duration with automatic expiration.
5. Pre/post-action auditing.
6. Notification or independent post-incident review.

Never use an `isAdmin` flag to bypass all ownership and lifecycle checks. Even administrative actions must record explicit targets and reasons, especially when deleting resources or reading sensitive data.

## 20. Example Policies for Provision and Deprovision

A policy service can decouple decisions from handlers:

~~~java
public Mono<Void> authorizeProvision(
        AuthorizationContext context,
        String serviceId,
        String planId,
        String region) {

    return platformPolicy.assertActive(context.platformId())
        .then(tenantPolicy.assertActive(context.tenantId()))
        .then(entitlementPolicy.assertPlanAllowed(
            context.tenantId(), serviceId, planId))
        .then(regionPolicy.assertAllowed(
            context.tenantId(), region))
        .then(quotaPolicy.assertCapacityAvailable(
            context.tenantId(), serviceId));
}
~~~

For deprovision:

~~~java
public Mono<Void> authorizeDeprovision(
        AuthorizationContext context,
        ServiceInstance instance) {

    return ownershipPolicy.assertOwnedBy(
            context.platformId(),
            context.tenantId(),
            instance
        )
        .then(servicePolicy.assertServiceMatches(
            instance.serviceId()))
        .then(lifecyclePolicy.assertCanDeprovision(
            instance.lifecycleState()))
        .then(retentionPolicy.assertDeletionAllowed(instance));
}
~~~

These policy methods are illustrative internal abstractions. In real implementations, quota must be reserved atomically if concurrent requests can occur; checking availability first and creating the resource later can allow two requests to exceed quota together. Deprovision must preserve cleanup paths even when entitlements have expired, while still honoring legal holds or retention.

## 21. Testing Multi-Layer Authorization

Tests must validate both allow and deny decisions. In particular, prove that identical IDs across tenants/platforms do not enable cross-access.

| Test Case | Condition | Expected Result |
|---|---|---|
| Valid token, active platform | Authenticated caller | Passes authentication |
| Valid token, suspended platform | Registration locked | Denied |
| Spoofed tenant in context | Principal belongs to tenant A but body declares tenant B | Tenant B is not used |
| Tenant missing entitlement | Service/plan not granted | Denied before provider call |
| Plan hidden in catalog | Caller sends plan ID directly | Server still verifies entitlement |
| Tenant A instance, tenant B caller | External ID known in advance | Cannot read or modify resource |
| Same instance ID across two platforms | Platforms A/B have separate scopes | No cross-access |
| Binding of another instance | Identical binding ID | Parent instance scope governs access |
| Non-bindable service | Bind request | Denied, no credentials created |
| Instance currently deprovisioning | Bind/update request | Denied per lifecycle policy |
| Out-of-scope last_operation | Operation belongs to another tenant | Does not reveal state |
| Worker redelivery | Same operation redelivered | Executes only persisted target, idempotent |
| Revoked entitlement | New provision request | Denied |
| Entitlement expires after 202 | Worker continues accepted operation | Follows defined policy version and execution rules |
| Policy engine timeout | No decision available | Fails closed |
| Cache after suspension | Old allow decision still cached | Invalidation/TTL prevents lingering permissions |
| Break-glass | Admin acts with scope and reason | Full audit, privilege expires |
| Secrets in audit | Request contains credentials | Sensitive data not logged |

Include unit tests for each policy, integration tests through the Spring Security filter chain, repository tests against a real database, and worker replay tests. On the reactive stack, use `StepVerifier`/`WebTestClient` to verify context is not lost across operators.

## 22. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating authentication as authorization | Platform credentials hold overly broad rights | Verify permissions by scope and action |
| Trusting tenant ID from request body | Callers can spoof ownership | Resolve tenant from platform registration |
| Using only global RBAC | Roles fail to distinguish tenants/resources | Bind roles to scopes and add ABAC/ownership |
| Filtering only the catalog | Callers sending plan IDs directly bypass restrictions | Check entitlements server-side |
| Looking up resources by global ID | IDOR/cross-tenant access risk | Scoped repository lookups |
| Checking permissions only in controllers | Workers or internal services bypass policy | Domain authorization at service boundaries |
| Sharing admin roles with platform clients | Data exposure and out-of-scope actions | Separate platform authorities and admin roles |
| Workers using omnipotent credentials | One compromised job impacts the whole broker | Service identities and least privilege |
| Caching allows without scope/version | Stale permissions or cross-tenant leaks | Full cache keys and invalidation |
| Failing open when policy service errors | Loss of access control | Deny by default |
| Error responses leaking other resources | ID and tenant enumeration | Error mapping that does not reveal existence |
| Not auditing deny decisions | Hard to detect attacks and misconfigurations | Audit reason codes, actions, scopes |
| Letting break-glass bypass all policies | Emergency privileges become permanent privileges | Narrow scope, short duration, review |

## 23. Key Principles to Remember

Authorization in a service broker must be evaluated by caller, platform, tenant, service/plan, and resource. Spring Security authenticates and protects the HTTP boundary; the authorization context normalizes identity and scope; domain policies decide permissions by action, entitlement, ownership, and lifecycle; repositories/databases restrict data; workers use narrow-scoped execution identities.

When implementing **SPRING_CLOUD_SERVICE_BROKER**, uphold these principles:

- Separate authentication from authorization.
- Derive platform identity from the authenticated principal.
- Resolve tenants and external scopes from trusted mappings.
- Combine RBAC with ABAC and ownership relationships where needed.
- Enforce service/plan entitlements server-side for both provision and update.
- Enforce ownership and lifecycle checks on every instance/binding/operation action.
- Scope repository lookups by platform/tenant/parent resource.
- Never let background workers run with global admin privileges or trust queue payloads blindly.
- Deny by default when no reliable policy decision is available.
- Audit allow/deny outcomes without logging secrets.
- Design caches, quotas, and break-glass mechanisms with explicit scope, versioning, and expiration.

When permission layers are separated and enforced consistently, the broker can serve multiple platforms and customers on shared infrastructure while keeping access strictly scoped, protecting resources, and supporting safe operations.
