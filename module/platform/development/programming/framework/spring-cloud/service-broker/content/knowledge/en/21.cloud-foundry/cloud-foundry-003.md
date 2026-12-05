# Distinguishing Global Brokers from Space-Scoped Brokers

Cloud Foundry allows registering a service broker at platform-wide scope (global) or restricted to a single space (space-scoped), depending on the platform version and configuration. The registration scope determines where the broker is published and where it can be called. This is a decision about administrative boundaries, catalog visibility, and the right to create service instances; it does not change the nature of Open Service Broker API (OSB API) operations.

With `SPRING_CLOUD_SERVICE_BROKER`, understanding these two scopes helps you choose how to deploy the broker, map `organization_guid`/`space_guid`, restrict access rights, and isolate provider resources. A global broker can serve many organizations and spaces, yet each service instance still belongs to a specific space. A space-scoped broker can only be used within the space where it is registered; that does not mean underlying infrastructure resources are automatically isolated if the broker shares a provider account or database.

## 1. What Is Broker Registration Scope?

A service broker is an application that provides a catalog and performs service instance/binding lifecycle operations through the OSB API. Cloud Foundry stores the broker registration information, including the endpoint and authentication credentials the platform uses when calling the broker.

Two common registration scopes:

- **Global service broker:** registered across the entire Cloud Foundry foundation. The broker's catalog can be offered to many organizations/spaces, subject to service access policies and platform configuration.
- **Space-scoped service broker:** bound to a specific space. The broker/catalog of that registration serves only the designated space; creating service instances through this registration is restricted to that corresponding space according to platform version capabilities.

This scope refers to broker registration in Cloud Foundry. It is not synonymous with provider resource scope. For example, a space-scoped broker can still call a shared AWS account; without dedicated policies, resources from multiple spaces may still reside in the same account/project.

## 2. Global Broker

A global broker is suitable when a platform team or central operations team provides services to multiple organizations and spaces. The broker is registered once at the foundation level, and then the platform can expose services/plans according to access policies.

Example:

```text
Cloud Foundry Foundation
|
+-- Organization: retail
|   +-- Space: dev
|   +-- Space: staging
|   +-- Space: prod
|
+-- Organization: analytics
|   +-- Space: notebooks
|   +-- Space: batch
|
+-- Global Service Broker: managed-postgresql
    +-- Catalog: postgres / small, standard, high-availability
```

A global broker can offer the same service to many spaces, but must determine the tenant and quota per instance. The broker must not use a single global default configuration that allows every instance to access the same database or credentials.

### Advantages

- One registration and one broker endpoint can serve many spaces.
- Centralized management of catalog, plans, versions, and operations.
- Easy to apply platform-wide standards for logging, monitoring, auditing, backups, and policies.
- Can share provider capacity and optimize operational cost with appropriate quotas and tenant isolation.

### Additional Responsibilities

- Every request must be bound to the organization/space that owns the instance.
- Quotas, billing, rate limits, and provider limits must be accounted for per tenant when needed.
- A misconfiguration or broker outage can impact multiple organizations.
- Catalog visibility must be coordinated with Cloud Foundry service access.
- One tenant must never be able to read, bind, update, or delete another tenant's resources.

## 3. Space-Scoped Broker

A space-scoped broker fits when a development team or organizational unit needs to provide a service solely for one space—for example, an internal experimental service, a specialized integration, or a broker operated by the application team itself.

```text
Cloud Foundry Foundation
|
+-- Organization: product
    +-- Space: checkout
    |   +-- Space-scoped Broker: checkout-private-services
    |       +-- Catalog: checkout-cache, checkout-events
    |
    +-- Space: fulfillment
        +-- Space-scoped Broker: fulfillment-services
            +-- Catalog: fulfillment-queue
```

A space-scoped broker narrows visibility and administration scope. Users in other spaces should not see the catalog from this registration or create instances through it. Even so, the broker still needs to authenticate the platform, verify registration scope, and manage provider resources for the right tenant.

### Advantages

- Smaller usage scope and blast radius than a global registration.
- Can provide custom configuration, catalogs, or provider integrations tailored to a single space.
- Easy to delegate operational responsibility to the space-owning team when governance allows.
- Can apply dedicated quotas, endpoints, or provider credentials for the space.

### Trade-offs

- Can produce many broker registrations, endpoints, credentials, and rotation workflows.
- Updating the catalog or broker version may require coordinating across many spaces.
- If each space has a separate broker deployment, operational and monitoring costs increase.
- Space-scoped does not automatically create network or IAM boundaries at the provider; the broker must configure those boundaries.

## 4. Comparing Global and Space-Scoped

| Criterion | Global Broker | Space-Scoped Broker |
|---|---|---|
| Registration scope | Entire foundation | One designated space |
| Catalog visibility | Usable by many organizations/spaces per service access | Restricted to the registered space per platform capability |
| Governance | Usually centralized in the platform team | Can be delegated to the space-owning team per platform permissions |
| Tenant authorization | Broker must enforce boundaries across multiple organizations/spaces | Broker still checks scope and permissions within that space |
| Blast radius | Broader | Narrower in registration scope |
| Operations | Fewer registrations, requires strong multi-tenant controls | Potentially more registrations/credentials |
| Provider account | Can be shared or separated per tenant | Can be dedicated to the space, though not automatically guaranteed |
| Best fit | Shared platform services, centralized managed services | Team/space-specific services or limited integrations |

Neither option is secure by default. A global broker with strong tenant isolation can be safer than multiple space-scoped brokers sharing a single broad administrative provider credential. Evaluate registration scope, identity, provider accounts, network boundaries, and operational procedures together.

## 5. Registration Scope Differs from Service Access

A common point of confusion is that broker registration scope and service/plan visibility are two separate concepts.

- **Broker registration scope** determines whether the broker is registered at foundation level or tied to a single space.
- **Service access** controls which organizations are allowed to use services/plans published by the platform, especially with global brokers.
- **Service instance scope** specifies the concrete organization/space where an instance is created.
- **Provider resource scope** specifies which account, project, subscription, cluster, or namespace holds the actual resource.

For example, a global broker can be registered at the foundation level while a plan is enabled only for certain organizations. Conversely, a service/plan appearing in the catalog does not mean every user has permission to provision; instance creation rights also depend on Cloud Foundry roles and policies.

For a space-scoped broker, catalog visibility is bounded by the space registration; do not use global-broker service access as a substitute for space-scoped boundaries. How service access and catalog governance work can vary across Cloud Foundry releases, so confirm behavior on the target foundation.

## 6. Organization and Space Context in OSB Requests

When Cloud Foundry sends a lifecycle request, the broker needs to know which organization and space the service instance belongs to. The context may contain fields such as:

```json
{
  "platform": "cloudfoundry",
  "organization_guid": "org-123",
  "space_guid": "space-456"
}
```

Depending on the OSB API and platform version, some requests may also include legacy fields like `organization_guid` or `space_guid` at top-level positions. The broker should normalize them into an internal model while handling missing or conflicting fields according to the supported contract.

Example internal model:

```java
public record CloudFoundryScope(
        String foundationId,
        String organizationGuid,
        String spaceGuid,
        BrokerRegistrationScope registrationScope
) {}

public enum BrokerRegistrationScope {
    GLOBAL,
    SPACE
}
```

`foundationId` and `registrationScope` are internal broker metadata; they are not mandatory standard OSB fields. If the same broker serves multiple Cloud Foundry foundations, add a foundation identifier to avoid ID collisions or applying the wrong policy across environments.

### Scope Checks for a Global Broker

A global broker must accept many valid spaces, yet every operation on an instance must verify ownership:

1. Authenticate the platform/broker registration sending the request.
2. Load the instance record by `instance_id`.
3. Compare the organization/space context in the request against the scope persisted at provision time.
4. Check the service ID, plan ID, and tenant policy.
5. Operate only on the external resource mapping belonging to that instance.

Do not use a single `space_guid` in global configuration for all requests. Each instance's context must be persisted separately.

### Scope Checks for a Space-Scoped Broker

A space-scoped broker can know the space bound to the registration through configuration/metadata provisioned to the broker. When handling a request:

- Verify that the request's `space_guid` matches the registered space.
- If an organization GUID is present, verify that organization is the valid parent of the space.
- Reject requests referencing an instance belonging to another space.
- Do not trust body context alone without authenticating the caller and registration scope.
- Do not allow callers to alter scope by sending a different GUID in the request.

If the platform does not supply enough context for the broker to verify scope under the active contract, configure an appropriate adapter or registration boundary; never infer tenant identity from the service instance name.

## 7. Catalog and Service Access in Practice

The catalog is the list of services/plans published by the broker. With a global broker, the catalog can include shared services for the entire foundation, while the platform enables/disables service access by organization to control who may use which plans.

Example policy:

| Service/Plan | Allowed Organizations | Purpose |
|---|---|---|
| PostgreSQL small | `product`, `analytics` | Dev/test environments |
| PostgreSQL HA | `product` | Production workloads |
| Redis standard | `product`, `fulfillment` | Shared cache with quotas |
| Internal event stream | `analytics` | Specialized service |

Service access should not be treated as the sole authorization check in the broker. The broker still needs to validate context and policy during provision/bind/update. A user may see a service in the catalog, yet the request must still adhere to organization/space roles, quotas, and policies.

For a space-scoped broker, the catalog should contain only services that actually serve that space. Do not publish a plan requiring a provider account or network scope that the broker cannot access in that space.

## 8. Impact on the Service Instance Lifecycle

Whether a broker is global or space-scoped, a service instance in Cloud Foundry is still created inside an organization/space. Registration scope does not turn a service instance into a global resource.

A typical lifecycle:

1. Platform reads the catalog and determines usable services/plans.
2. An authorized user in the space submits a request to create a service instance.
3. Cloud Foundry calls the broker's provision endpoint with the instance ID and corresponding context.
4. The broker saves the organization/space scope along with service/plan and external resource ID.
5. Platform calls bind/unbind for consumers within the appropriate scope.
6. When deleting the service instance, the platform sends deprovision; the broker checks the saved scope before reclaiming the provider resource.

If an instance is moved between spaces or organizations, do not automatically update scope merely because a display name changes. Moving service instances depends on Cloud Foundry capabilities and service type; in many cases you need to create a new instance, migrate data/bindings, and deprovision the old instance via a dedicated procedure.

## 9. Persisting Scope and Mappings in the Broker Database

The broker must store registration scope and tenant context as part of lifecycle data:

| Internal Field | Meaning |
|---|---|
| `foundation_id` | Cloud Foundry foundation that called the broker. |
| `registration_id` | Broker registration identifier or internal credential principal. |
| `registration_scope` | `GLOBAL` or `SPACE`. |
| `registered_space_guid` | Space attached to the registration if space-scoped. |
| `organization_guid` | Organization owning the instance. |
| `space_guid` | Space owning the instance. |
| `service_instance_id` | Instance ID from the OSB API. |
| `provider_account_ref` | Reference to the selected provider account/project. |
| `external_resource_id` | Provider resource ID. |

Do not store broker passwords or provider secrets directly in this table. Use a secret manager and store only the credential reference or required principal ID.

If the broker has multiple registrations pointing to the same endpoint, determine which registration a request belongs to. You can use the credential principal, separate endpoints, or platform-supplied metadata per your integration design. Never infer the registration from `space_guid` in the request body while skipping authentication.

## 10. Designing Spring Cloud Service Broker for Both Scopes

Keep domain services shared and place global/space-scoped differences into a policy/resolver. For example:

```java
public interface RegistrationScopeResolver {
    Mono<ResolvedBrokerScope> resolve(AuthenticatedBrokerClient client,
                                      ProvisionCommand command);
}

public record ResolvedBrokerScope(
        String foundationId,
        String registrationId,
        BrokerRegistrationScope scope,
        String registeredSpaceGuid,
        String organizationGuid,
        String spaceGuid
) {}
```

The resolver can:

- Identify the broker registration based on the authenticated client/endpoint.
- For global scope, accept valid spaces and check tenant policies.
- For space scope, require `spaceGuid` to match the registered space.
- Verify the parent organization and service/plan limits.
- Return a normalized scope object for the provisioning service layer to use.

Example scope validation:

```java
public void validateRegistrationScope(
        ResolvedBrokerScope scope,
        String requestSpaceGuid
) {
    if (scope.scope() == BrokerRegistrationScope.SPACE
            && !scope.registeredSpaceGuid().equals(requestSpaceGuid)) {
        throw new BrokerScopeViolationException();
    }
}
```

This is a simplified example. In production, handle nulls, verify the organization/space relationship, foundation identity, and authentication principal. Never take `requestSpaceGuid` from unauthenticated data and treat it as proof of access rights.

### Single Endpoint or Multiple Endpoints?

You can deploy one shared broker application for multiple registrations, or separate deployments/endpoints per space. The choice depends on how Cloud Foundry manages registrations, the ability to distinguish credential principals, and isolation requirements.

- **Single shared endpoint:** fewer deployments, but requires a resolver to accurately identify registration and scope for each request.
- **Dedicated endpoint per space:** clearer network/configuration boundaries, but increases deployments, certificates, credentials, and upgrade effort.
- **Single deployment with multiple broker registrations:** requires mapping credentials/registrations to the corresponding scope and catalog, avoiding returning space A's catalog to space B's registration.

Do not assume that because the URL is the same, all registrations share the same catalog or permissions. Registration identity must still be distinguished.

## 11. Selecting Provider Accounts and Resource Boundaries

A global broker may use one shared provider account or select an account/project by organization, space, environment, and plan. A space-scoped broker can use a dedicated account for its space, but that is an architectural decision of the broker rather than an automatic consequence of Cloud Foundry scope.

| Provider Model | When Appropriate | Control Requirements |
|---|---|---|
| Single shared account | Provider supports strong quotas, IAM, and tag isolation | Resource-level permissions, ownership tags, tenant quotas, and auditing. |
| Account/project per organization | Organizations need cost or IAM boundaries | Org → account mapping must be managed and authorization-checked. |
| Account/project per space | Strong isolation or dedicated environments required | Managing multiple credentials/accounts and mapping lifecycle. |
| Credentials per service/plan | Plans require different provider permissions | Secret rotation, least privilege, and no credential mixing across plans. |

Do not use full-privilege admin provider credentials simply because a global broker serves multiple tenants. Prefer workload identity or credentials scoped to account/project/resource. For a space-scoped broker, also avoid accidentally reusing another space's credentials due to copy-pasted configuration.

## 12. Securing Global and Space-Scoped Brokers

### Global Broker

- Authenticate the platform registration and identify the foundation/registration.
- Store organization/space context per instance.
- Verify ownership on all retrieval, update, bind, unbind, and deprovision operations.
- Apply quotas/rate limits per organization/space so one tenant cannot exhaust capacity.
- Separate provider credentials or roles per tenant when needed.
- Write audit logs with instance ID, organization/space, and operation ID, without logging secrets.
- Ensure catalog/service access is not confused with API call authorization.

### Space-Scoped Broker

- Bind the registration to the exact space verified by the platform.
- Reject requests whose context belongs to a different space.
- Restrict provider accounts/projects and networking according to space policy.
- Do not let the broker share broader administrative credentials than necessary.
- Track registration owners/admin roles and cleanup procedures when the space is deleted.
- Ensure service instances/bindings do not exist outside the registration scope.

In both models, `organization_guid` and `space_guid` are context for checking scope; they are neither secrets nor authentication credentials. The caller must be authenticated first, and only then does the broker use context for authorization.

## 13. Operating and Governing the Registration Lifecycle

A broker registration has a lifecycle separate from service instances:

- Create the registration and configure endpoints/credentials.
- Verify connectivity and catalog.
- Enable service/plan access per policy.
- Rotate broker credentials and TLS certificates.
- Update endpoints/catalog when releasing new versions.
- Disable service access or remove the registration following a migration procedure.

Before deleting a global broker, identify every organization/space currently using service instances and bindings managed by the broker. Before deleting a space-scoped broker, handle instances/bindings in that space. Deleting a registration does not automatically mean provider resources have been deprovisioned; the broker and platform need clear handoff or cleanup procedures.

Do not delete the broker endpoint or revoke credentials before the platform completes required lifecycle operations, unless responding to an urgent security incident. When retiring a service, stop new provisioning first, notify users, migrate or deprovision instances, and only then remove the registration.

## 14. Cloud Foundry Integration and Version Verification

Space-scoped broker capabilities, registration management APIs, and CLI commands depend on the Cloud Foundry foundation release and installed CLI version. Therefore, when deploying, verify:

1. Which release the foundation runs and whether it supports space-scoped brokers.
2. How the current API/CLI version creates global or space-scoped registrations.
3. Which roles are permitted to register, update, or delete brokers within that scope.
4. How catalog visibility and service access apply to each registration type.
5. What context is sent in provision/bind/update requests and how the platform represents organizations/spaces.
6. Which OSB API version the platform uses for retries and async polling.

Do not copy CLI/API syntax from a different release without verifying. Command names, flags, and admin endpoints may vary across versions; this lesson focuses on registration scope semantics and security boundaries.

## 15. Testing Global and Space-Scoped Brokers

Maintain separate test cases for each scope:

| Test Case | Global Broker | Space-Scoped Broker |
|---|---|---|
| Request within valid space | Accepted if service access and authorization permit | Accepted if matching registered space |
| Request from another space | Accepted only if registration/service access/tenant policy permit | Rejected |
| Organization does not match parent space | Rejected | Rejected |
| Same instance ID in another foundation | Distinguished by foundation/registration if serving multiple foundations | Distinguished by foundation/registration |
| Catalog visibility | Check service access per organization | Visible only in the attached space |
| Provider account mapping | Selects right account by tenant/plan | Does not use another space's account |
| Deprovision | Deletes only resources belonging to the instance/tenant | Deletes only resources belonging to the registered space |
| Credential rotation | Does not affect tenants outside the change scope | Rotates credentials only for the corresponding registration/space |

Other critical tests:

- Unauthenticated callers cannot invoke `/v2/**`.
- Requests with forged `space_guid` fail scope validation.
- Binding IDs from another instance cannot be used to access credentials.
- A global broker does not return instance data belonging to another organization.
- A space-scoped broker does not provision or bind for another space.
- Provision retries do not create duplicate provider resources.
- Catalogs from one registration do not leak into another registration sharing the same endpoint.
- Logs/audits include scope and operation IDs but contain no broker/provider secrets.

## 16. Model Selection Checklist

Choose a **global broker** when:

- The service is centrally operated by a platform team for many organizations/spaces.
- Clear tenant authentication and authorization are in place.
- Multi-tenant quotas, rate limits, audits, and provider resource mappings exist.
- Centralized catalog and release management is desired.

Choose a **space-scoped broker** when:

- The service serves only one space or a limited group of workloads.
- A space-specific catalog or integration is needed.
- Governance allows the space-owning team to manage the broker registration.
- Credentials, endpoints, and provider accounts can be operated within an isolated scope.

Before deciding, answer:

- Who owns the broker and holds operational responsibility?
- Who can see the catalog and plans?
- From which spaces will the broker be called?
- Are provider accounts/projects shared?
- How is scope verified from the authentication principal and registration metadata?
- When a space/org is deleted, who cleans up instances, bindings, and provider resources?
- How many endpoints/registrations/credentials are needed to satisfy isolation requirements?

## 17. Conclusion

Global and space-scoped describe two service broker registration scopes in Cloud Foundry. A global broker centrally provides a catalog and manages services for multiple organizations/spaces; a space-scoped broker restricts registration and usage to a single space. Service access, user permissions, service instance ownership, and provider resource scope are distinct layers that must be designed coherently.

With Spring Cloud Service Broker, normalize foundation/registration identity together with organization/space context, authenticate the caller before checking scope, persist ownership on every instance and binding, and select provider accounts according to policy. When these boundaries are explicit, the broker serves the exact intended scope, prevents cross-tenant access, and manages resource lifecycles consistently whether registered globally or space-scoped.
