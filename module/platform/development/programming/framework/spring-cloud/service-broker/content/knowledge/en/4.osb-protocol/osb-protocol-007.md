# The context Field and Platform-Specific Data

A service broker following the Open Service Broker API (OSB API) can receive requests from multiple platforms. Each platform has its own way of representing organizations, deployment spaces, namespaces, applications, and identities. The `context` field lets the platform pass a subset of that environmental information to the broker so the broker knows the scope in which the request is being executed.

In the `SPRING_CLOUD_SERVICE_BROKER` module, context is a key input for determining provisioning policies, mapping tenants, recording service instance ownership, and creating bindings for the right consumer. The broker must understand context structures per each integrated platform's contract while normalizing them into a stable internal model. Context does not replace authentication, authorization, or service configuration data.

## 1. What Is context in the OSB API?

`context` is a JSON object containing contextual information sent by the platform with an OSB API request when the operation's schema supports that field. Its content typically describes the platform and scope from which the request originates, such as which platform is calling, which organization or space owns the service instance, or environmental details the broker needs to apply policies.

A context can contain groups of information such as:

- **Platform identity hint:** name or type of the integrated platform, such as Cloud Foundry or an adapter running on Kubernetes.
- **Platform scope:** organization, space, namespace, project, cluster, or workspace managed by the platform.
- **Resource ownership hint:** information helping identify the group or account that owns the request.
- **Consumer context:** information about the application or workload to associate with the service, depending on the operation and platform integration.
- **Platform metadata:** labels or attributes for policies, auditing, and integration, when defined in the contract.

Specific fields depend on the platform and integration version. The OSB API does not require every platform to send the exact same set of business attributes. Therefore, the broker should treat context as structured yet platform-originated data, without assuming every request contains `organization_guid`, `namespace`, or any fixed field name.

Context typically takes the form of a JSON object. Illustrative example:

~~~json
{
  "platform": "cloudfoundry",
  "organization_guid": "org-8f21",
  "space_guid": "space-a912",
  "organization_name": "commerce",
  "space_name": "production"
}
~~~

This is an example of one specific context contract, not a mandatory field list for every broker. The broker must rely on documentation for the actual platform client to determine which fields are sent, which are stable, and which are purely for display.

## 2. Distinguishing context from parameters and bind_resource

An OSB request can contain multiple objects or identifiers simultaneously. Merging them into a single concept makes it easy for a broker to misuse configuration data as identity data or overlook trust boundaries.

| Component | Source and Purpose | Example | How the Broker Uses It |
|---|---|---|---|
| `context` | Environmental information supplied by the platform | Platform, organization, space, namespace | Resolve platform scope, tenant, and policies |
| `parameters` | Configuration parameters sent by the user or client for the service | Storage GB, database name, retention days | Validate against service/plan schema and limits |
| `bind_resource` | Consumer resource info associated with a binding | App GUID, route, or bind resource details | Identify consumer or how permissions are issued for the binding |
| `service_id` | Service identifier in the catalog | `svc-postgresql` | Select service definition |
| `plan_id` | Plan identifier belonging to a service | `plan-postgresql-standard` | Select service configuration |
| `instance_id` | Instance identifier in the API path | `orders-db-prod` | Locate and manage the service instance |
| `binding_id` | Binding identifier in the API path | `orders-api-binding` | Locate and manage consumer access permissions |

### Context Is Not a Configuration Parameter

Suppose a user wants to create a database named `orders` with 100 GB of storage. `database_name` and `storage_gb` are service configuration parameters and therefore belong in `parameters`. The organization or namespace attached to the request by the platform is context. If the broker reads `tenant_id` from `parameters`, a caller could attempt to alter that value to create resources in another tenant.

### Context Is Not Proof of Authentication

A request may contain:

~~~json
{
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-8f21"
  }
}
~~~

The `platform` value in JSON is merely request data. The broker must not treat it as proof that the caller is genuinely Cloud Foundry. Platform identity must be authenticated through the configured connection mechanism, such as dedicated credentials, mutual TLS, or a trusted gateway. Only after authentication does the broker use context to resolve organization and tenant scope.

### Provision Context vs. Binding Context

Context in a provision request typically identifies the environment owning the instance. Context in a bind request, if sent by the platform, may provide additional details about the scope or consumer performing the binding. These two contexts have related purposes but are not necessarily identical.

The broker must persist instance ownership from provisioning time. During bind, the broker verifies whether the consumer and binding are permitted to use that instance. Never use a new binding context to silently alter the tenant owning the instance.

## 3. Cloud Foundry-Specific Data

Cloud Foundry organizes applications within organizations and spaces. When integrating a broker, the platform can send context containing organization/space identifiers and related metadata so the broker knows where the request originated.

An illustrative example:

~~~json
{
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-8f21",
    "space_guid": "space-a912",
    "organization_name": "commerce",
    "space_name": "production"
  }
}
~~~

The broker can map the organization/space pair from an authenticated Cloud Foundry foundation to an internal platform scope and tenant. For example:

| Data from Cloud Foundry | Usable Meaning | Internal Model |
|---|---|---|
| Foundation or platform registration | Specific Cloud Foundry platform | `platform_id` |
| Organization GUID | Organization identifier on the foundation | `organization_ref` |
| Space GUID | Space identifier within the organization | `platform_scope_id` |
| Organization/space name | Display name or metadata | Descriptive attribute, not used as primary key |

Organization or space names can be renamed. GUIDs are also unique only within their respective platform. Therefore, do not use display names or standalone GUIDs as global identifiers. The mapping key must include the authenticated platform.

In older OSB API versions or profiles, requests may include top-level fields such as `organization_guid` and `space_guid`. These fields are treated as legacy compatibility fields in API versions that have moved to `context`. When implementing a broker, determine the exact API version and behavior of connecting Cloud Foundry clients; if legacy fields must be supported, route them through the same normalization layer and detect conflicts between legacy data and context.

The broker should not assume a one-to-one relationship between an organization or space and a tenant. One customer may span multiple organizations/spaces; an organization or space may also map under a different contractual model. Mapping rules must be defined by the tenant management system.

## 4. Kubernetes and OSB Adapter-Specific Data

Kubernetes uses concepts such as cluster, namespace, workload, service account, and project supplied by its governance ecosystem. However, Kubernetes core does not automatically define a single uniform OSB context for all clients. If an OSB-compatible service catalog, controller, or adapter calls the broker, that integration component decides how to represent Kubernetes details in requests.

Illustrative example of an adapter-specific contract:

~~~json
{
  "context": {
    "platform": "kubernetes",
    "cluster_id": "cluster-prod-a",
    "namespace": "orders",
    "project_id": "commerce-team",
    "controller_id": "osb-controller-prod"
  }
}
~~~

The broker can normalize this data as follows:

| Example Field | Meaning | Required Verification |
|---|---|---|
| `cluster_id` | Cluster originating the request | Cluster must belong to the authenticated platform registration |
| `namespace` | Namespace where the workload runs | Namespace must be mapped within that cluster |
| `project_id` | Project or owning group by organizational convention | Must be cross-checked against tenant mapping |
| `controller_id` | Control component sending the request | Accept only if registered and authenticated |

Do not use namespace name alone as a tenant ID. Two different clusters can both have an `orders` namespace; a single cluster can also be shared by multiple customers. Scope keys should combine cluster or platform registration with namespace and broker-managed tenant mappings.

When Kubernetes integrations use the Service Binding Specification, custom operators, or controllers, distinguish Kubernetes binding objects from service bindings in the OSB API. The adapter component is responsible for model translation and sending context per the chosen contract. Do not assume every Kubernetes cluster includes a built-in OSB client or sends the same context fields.

## 5. Normalizing context into an Internal Model

OSB handlers should not contain branches like "if Cloud Foundry read field A, if Kubernetes read field B." Place context parsing and conversion logic in a dedicated component, such as a platform context resolver.

An internal model may include:

- `platform_id`: authenticated platform registration.
- `platform_scope_id`: normalized organization or environment scope.
- `tenant_id`: internal customer owning the resource.
- `consumer_id`: application or workload, if the operation needs to identify the consumer.
- `attributes`: allowlisted set of metadata permitted for use.
- `context_schema_version`: version of the context interpretation rules.
- `raw_context_reference`: reference to the filtered context snapshot if stored for auditing or investigation.

Example Java data type at the business layer:

~~~java
public record ResolvedPlatformContext(
    String platformId,
    String platformScopeId,
    String tenantId,
    String consumerId,
    String schemaVersion
) {}
~~~

This is an illustrative internal model and can be adapted to your application structure. The key point is that business services use normalized identifiers rather than directly reading platform-specific fields.

A resolver can follow this workflow:

~~~java
ResolvedPlatformContext resolve(
        AuthenticatedPlatform platform,
        Map<String, Object> context) {

    // 1. Select parser based on the authenticated platform.
    PlatformContextParser parser = parsers.get(platform.platformId());

    // 2. Validate structure and extract stable platform scope.
    PlatformScopeReference scope = parser.parseScope(context);

    // 3. Match scope against registered mapping.
    TenantMapping mapping = tenantMappingRepository
        .findActive(platform.platformId(), scope)
        .orElseThrow(UnknownPlatformScopeException::new);

    // 4. Return verified internal identifiers.
    return new ResolvedPlatformContext(
        platform.platformId(),
        mapping.platformScopeId(),
        mapping.tenantId(),
        parser.consumerId(context),
        parser.schemaVersion()
    );
}
~~~

This snippet illustrates application-layer processing structure, not a fixed Spring Cloud Service Broker API. In real implementations, add null checks, type validation, payload size limits, access checks, and appropriate error handling.

### Request Processing Sequence

A request with context should be processed in this order:

1. Authenticate the platform connection and principal.
2. Validate the request against the OSB API schema.
3. Select the parser according to the authenticated platform principal.
4. Parse context and validate required fields per the integration contract.
5. Look up the mapping from platform scope to internal tenant.
6. Check tenant status, entitlements, quota, and operation permissions.
7. Attach `ResolvedPlatformContext` to the business execution context.
8. Record ownership on the corresponding instance, binding, or operation.

If context is missing required fields, contains invalid types, or cannot map to a valid tenant, the broker must reject the request per OSB API error rules. Never auto-create a new mapping inside the provision flow simply because a namespace or organization is unrecognized.

## 6. Using context Across Lifecycle Operations

### Provision

Provisioning creates a new service instance. Context helps the broker determine the tenant and platform scope owning the instance. The broker should persist the normalized identifiers alongside the service ID, plan ID, and resource reference.

Minimal example request:

~~~json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-postgresql-standard",
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-8f21",
    "space_guid": "space-a912"
  },
  "parameters": {
    "database_name": "orders",
    "storage_gb": 100
  }
}
~~~

Before calling the backend, the broker verifies the caller, maps the context, checks whether the tenant is allowed to use the plan, and validates quota. When saving the instance, store `platform_id`, `tenant_id`, and `platform_scope_id` alongside OSB identifiers.

### Retrieve and State Inspection

When a platform queries an instance, the broker must look up the instance within the correct ownership scope. If two platforms create the same `instance_id` string, a query from platform A must never return platform B's instance.

Lookups should use the authenticated identity from the current request and ownership persisted on the instance. Never rely on an organization or namespace name resent in an arbitrary request to perform a global lookup.

### Update and Deprovision

Update and deprovision must verify permissions against the existing instance. The broker should not depend on the platform resending the complete initial context on every lifecycle request. The persisted instance record is the primary source of truth for the tenant and platform scope owning the resource; current request details are used only for supplementary checks per the contract.

When a platform or tenant mapping is disabled, the broker needs a clear policy for existing resources: allow reclamation for cleanup, block new creations, or require administrative workflows. Never delete mappings in a way that causes the broker to lose track of who owns existing instances.

### Bind

Bind grants access permissions to a consumer. Context in a bind request can help identify the consumer's platform scope or environment. The broker must verify which tenant owns the instance, whether the consumer falls within an authorized scope, and whether the binding ID is already in use.

A binding should record its own ownership and consumer identity. If an instance belongs to tenant A while the binding context maps to tenant B, the broker must reject it. If it belongs to the same tenant but the consumer resides in a different scope, permission decisions must follow an explicitly defined resource-sharing policy.

### Unbind

Unbind revokes permissions for a binding. The broker locates the binding by instance, binding ID, and persisted ownership. Unbinding must not erase or alter the instance's tenant ownership. Missing context in an unbind request should not prevent the broker from revoking credentials if the caller is authenticated and the binding is validly identified.

## 7. Storing context and Ownership Data

It is unnecessary to store every raw context field across every table. Separate normalized identity data from optional metadata.

Reference storage model:

| Record | Suggested Fields | Purpose |
|---|---|---|
| Platform registration | `platform_id`, credential reference, status | Identify registered callers |
| Tenant mapping | `platform_id`, external scope key, `tenant_id`, status | Map platform scope to tenant |
| Service instance | `instance_id`, `platform_id`, `tenant_id`, `platform_scope_id`, `service_id`, `plan_id` | Store ownership and service selection |
| Binding | `binding_id`, `instance_id`, `tenant_id`, `consumer_id`, `secret_ref` | Store consumer relation and access permissions |
| Operation | `operation_id`, resource key, `tenant_id`, status | Track asynchronous jobs |
| Context audit | `schema_version`, filtered attributes, timestamp | Support auditing and interpreting historical data |

Unique keys must reflect actual scope. For example, if an instance ID is unique only within a platform, use a unique key combining `platform_id` and `instance_id`; if the broker allows independent tenant scopes on the same platform to share IDs, the key must also include `tenant_id` or an internal resource ID. Exact rules must align with the OSB API contract and how platforms generate IDs.

Context can change over time. Organizations can be renamed, namespaces can be recreated, and platforms can upgrade adapters. Therefore:

- Store stable IDs as relational keys; keep display names as metadata.
- Store the schema version or parser version used to interpret the context.
- Persist only fields required for operations, policies, or auditing.
- Optionally store a filtered snapshot to explain past provisioning decisions.
- Retain legacy mappings long enough to manage and reclaim previously created resources.
- Never use raw context as the sole source of ownership if it has not been validated and normalized.

## 8. context in Asynchronous Processing and Idempotency

Provisioning or updating can take significant time. If the broker returns an asynchronous response, workers executing later must have sufficient data to proceed without the original HTTP request still existing.

Before enqueueing a job, the broker should persist the operation alongside normalized values:

~~~json
{
  "operation_id": "op-2026-00421",
  "operation_type": "PROVISION",
  "platform_id": "cf-prod",
  "tenant_id": "tenant-commerce",
  "platform_scope_id": "scope-production",
  "instance_id": "orders-db-prod",
  "service_id": "svc-postgresql",
  "plan_id": "plan-postgresql-standard",
  "status": "PENDING"
}
~~~

Workers read the operation and call the backend using credentials scoped to the proper tenant or resource group. Do not pass raw context in messages and let workers blindly trust and re-interpret it without validation. If raw metadata is needed, store a filtered snapshot and reference it.

Idempotency keys should rely on stable identifiers for platform, tenant, operation, and resource ID. Request fingerprints can include context portions that genuinely affect outcomes, but should exclude display names or unrelated volatile fields.

~~~text
idempotency_key = hash(
    platform_id,
    tenant_id,
    operation_type,
    instance_id,
    binding_id_if_present,
    request_fingerprint
)
~~~

If the same instance ID is sent from two different platforms, the two requests must be distinguished by platform scope. If the same ID within the same scope is resent with conflicting context or parameter values, the broker must detect the conflict instead of overwriting previous ownership.

## 9. Security and Privacy of context

Context comes from external requests and must be validated like any other input. Platform authentication does not mean every field inside context is accurate or safe to use for every purpose.

Principles to apply:

- **Independent authentication:** platform identity comes from connection authentication, not from the `platform` field in JSON.
- **Ownership verification:** cross-check organization, space, namespace, or project against managed platform registrations and tenant mappings.
- **Field allowlisting:** interpret only fields defined in the integration contract; ignore or reject unsupported fields per policy.
- **Structural validation:** validate data types, lengths, object sizes, characters, and nesting depth limits to prevent malformed payloads.
- **Least privilege:** backend credentials and binding permissions have only the scope needed for the tenant/consumer.
- **Data minimization:** do not store personal data or unnecessary metadata; never place secrets in context.
- **Safe logging:** log only platform ID, internal tenant ID, operation ID, and filtered fields; never log raw context indiscriminately.
- **Administrative access control:** modifying tenant mappings or platform registrations requires auditing and dedicated admin permissions.

Do not echo the entire context back in OSB responses or embed it inside credentials. Responses should contain only data required by the operation's schema and purpose. If a context field is used for display or auditing, govern access permissions and retention periods.

## 10. Handling context Errors

The broker should categorize errors so platforms can handle them properly:

| Situation | Example | Handling |
|---|---|---|
| Context missing required data | Missing namespace in an adapter requiring namespace | Reject request and return appropriate validation error |
| Wrong type or format | `organization_guid` is an object instead of a string | Reject and record safe audit log |
| Unregistered platform | Syntactically valid credentials not mapped to a platform | Reject authentication or access permissions |
| Unmapped scope | Namespace has no tenant mapping yet | Reject; require registration/admin workflow |
| Scope belongs to another platform | Context declares a cluster outside the caller's registration | Reject and log security event |
| Conflicting context | Legacy field differs from standard context value | Reject or apply published compatibility rules; never pick arbitrarily |
| Disabled tenant | Mapping exists but tenant is deactivated | Reject new creations; handle legacy resources per policy |
| Context changed post-provision | Organization renamed or namespace recreated | Rely on stored ownership and controlled mapping update workflow |

Error messages sent to the platform must be clear enough to fix the request without revealing other customers' tenants or resources. For example, report that the scope is invalid without returning the internal tenant name that scope actually belongs to.

## 11. Organizing context Handling in Spring Cloud Service Broker

Spring Cloud Service Broker provides request models and service interfaces for OSB operations. At the handler layer, the application can extract context from the corresponding request model and pass it through a dedicated resolver before calling domain services.

Reference package structure:

~~~text
broker/
  api/
    instance/
    binding/
  platform/
    AuthenticatedPlatform.java
    PlatformContextParser.java
    PlatformContextResolver.java
    CloudFoundryContextParser.java
    KubernetesContextParser.java
  tenant/
    TenantMappingRepository.java
    TenantPolicyService.java
  lifecycle/
    ServiceInstanceOrchestrator.java
    ServiceBindingOrchestrator.java
  persistence/
    ServiceInstanceEntity.java
    ServiceBindingEntity.java
    OperationEntity.java
~~~

Handlers should keep processing flows concise:

~~~java
public CreateInstanceResult provision(
        CreateServiceInstanceRequest request,
        AuthenticatedPlatform platform) {

    ResolvedPlatformContext context =
        platformContextResolver.resolve(platform, request.getContext());

    tenantPolicyService.assertCanProvision(
        context.tenantId(),
        request.getServiceDefinitionId(),
        request.getPlanId(),
        request.getParameters()
    );

    return serviceInstanceOrchestrator.provision(request, context);
}
~~~

Model names and method signatures in this example illustrate layering; verify against the exact Spring Cloud Service Broker version in use. Do not let the resolver read arbitrary HTTP headers or determine the principal itself. The authenticated principal must be passed from the security layer into the business layer.

For bindings, use the same resolver while adding instance ownership and consumer context verification:

~~~java
public CreateBindingResult bind(
        CreateServiceInstanceBindingRequest request,
        AuthenticatedPlatform platform,
        ServiceInstance instance) {

    ResolvedPlatformContext context =
        platformContextResolver.resolve(platform, request.getContext());

    tenantPolicyService.assertCanBind(
        context,
        instance,
        request.getBindResource(),
        request.getParameters()
    );

    return serviceBindingOrchestrator.bind(request, instance, context);
}
~~~

If the library version does not expose context using the exact types shown in the example, convert from the actual request model inside the adapter. The goal is for domain services to receive only normalized data without depending on platform-specific JSON structures.

## 12. context Integration Testing

Testing should cover valid data, missing data, and deliberate spoofing attempts.

| Test Category | Data or Scenario | Expected Result |
|---|---|---|
| Valid platform | Cloud Foundry credentials and mapped organization/space | Resolver returns accurate platform scope and tenant |
| Valid Kubernetes | Registered controller, mapped cluster and namespace | Resolver returns accurate tenant |
| Missing context | Request missing adapter-required fields | Request clearly rejected |
| Spoofed platform | JSON states `platform=kubernetes` while principal is another platform | Broker still uses principal identity; invalid scope rejected |
| Spoofed tenant | Caller swaps namespace/organization to point at another tenant | Ownership check rejects |
| Duplicate scope names | Two clusters have namespaces with the same name | Both scopes distinguished by platform/cluster ID |
| Legacy context | Request uses legacy compatibility fields | Adapter handles per published version rules |
| Conflicting context | Legacy fields and context hold different values | Detected and rejected or handled per explicit compatibility rules |
| Retry | Provision resent with identical identifiers and fingerprint | Returns existing operation/result without creating duplicate resources |
| Async restart | Worker restarts while operation is pending | Resumes using normalized context and persisted state |
| Disabled tenant | Tenant mapping disabled before new request | New operations rejected; existing resources still manageable per policy |

In addition to unit tests for each parser, write integration tests verifying the full path from platform authentication to tenant mapping, state store, and backend adapter. A critical test is creating two instances with the same `instance_id` string across two different platforms, then confirming each platform can access only the resource within its own scope.

## 13. Common Design Mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Treating context as trusted data | Caller can spoof tenant or platform scope | Authenticate platform and cross-check mappings |
| Using organization/namespace names as keys | Names can change or collide across platforms | Use stable IDs paired with platform scope |
| Mixing context with parameters | Users can alter ownership data via service config | Separate platform metadata from configuration inputs |
| Parsing context in every handler | Divergent logic across provision, update, and bind | Use a shared resolver/parser |
| Storing unfiltered raw context | Exposes sensitive data and complicates migrations | Allowlist, filter, and version |
| Requiring every platform to send the same schema | Hard to integrate platforms with different models | Use per-platform adapters and a normalized internal model |
| Passing only raw context to workers | Async jobs depend on initial request and risk misinterpretation | Persist resolved context with the operation |
| Dropping legacy mappings | Unable to determine ownership when reclaiming old resources | Version and manage mapping lifecycles |

## 14. Key Principles to Remember

Context helps the broker understand which platform and scope an OSB API request originated from. Platform-specific data may vary, but the broker must translate it into a unified internal model for handling service instances, bindings, operations, and tenant policies.

When implementing with Spring Cloud Service Broker, preserve these boundaries:

- The authenticated principal identifies the platform caller.
- Context supplies metadata to resolve platform scope and tenant.
- Parameters describe the service configuration requested by the user.
- Bind resource and binding context help identify the consumer per the integration contract.
- The resolver normalizes platform-specific data into internal identifiers.
- The state store retains verified ownership for consistent use by lifecycle operations and async workers.

Cloud Foundry may supply organization/space info; a Kubernetes adapter may supply cluster/namespace/project details per its own contract. The broker does not need to force both platforms to use the exact same JSON schema. What must be unified is how callers are authenticated, scopes mapped to tenants, ownership persisted, permissions checked, and retries handled. That way, a single broker can serve multiple platforms while protecting each customer's data boundaries and resource lifecycle.
