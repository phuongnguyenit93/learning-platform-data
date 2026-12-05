# Designing a Multi-Platform and Multi-Tenant Broker

## Architectural Problem

A service broker often starts with a simple scenario: one platform calls one broker to provision one type of service for an application. As it scales, the same broker may need to serve multiple platforms such as different Cloud Foundry foundations or OSB API integration systems in Kubernetes environments. Each platform in turn contains multiple organizations, deployment spaces, namespaces, or service-consuming customers.

The `SPRING_CLOUD_SERVICE_BROKER` module builds service brokers conforming to the **Open Service Broker API (OSB API)** with Spring Cloud. Consequently, the architecture must preserve a unified communication contract while handling differences in platform identity, customer boundaries, service plan permissions, and downstream infrastructure systems.

Two scaling dimensions must be distinguished:

- **Multi-platform:** one broker serving multiple service-consuming platforms. Each platform may have different authentication mechanisms, organizational identifiers, and integration capabilities.
- **Multi-tenant:** one broker serving multiple independent customers. Each customer has its own data, resources, usage limits, and access permissions.

One platform can host many tenants. One tenant may also consume services across multiple platforms. Therefore, do not assume `platform`, `organization`, `namespace`, and `tenant` are the same concept. The architecture requires a clear internal identification model to avoid misallocating resources or leaking data across customers.

## Goals and Design Principles

A broker serving multiple platforms and tenants should achieve the following goals:

1. Accept OSB API requests from multiple platforms through one stable contract.
2. Identify the calling platform and the owning tenant of the request based on authenticated identity.
3. Isolate service instances, bindings, operations, configuration, and secrets across tenants.
4. Enable applying different catalogs, service plans, quotas, and policies by platform or tenant.
5. Maintain idempotency and consistent state when platforms retry or when the broker runs multiple replicas.
6. Integrate multiple downstream infrastructure types without letting provider details leak into the protocol layer.
7. Scale load, monitor, troubleshoot, and update policies without impacting other tenants.

Key principles include authenticating before resolving the tenant, enforcing authorization on every lifecycle operation, attaching ownership scope to every resource record, and retrying only operations guarded against duplicate creation. These principles must be applied end-to-end from HTTP endpoints through the state store and infrastructure adapters.

## Distinguishing Platform, Tenant, and OSB Resources

The OSB API provides identifiers such as service, plan, service instance, and binding. The platform may also pass context containing environment or ownership details. The broker must translate that information into an internal identification model.

| Concept | Meaning in the architecture | Example |
|---|---|---|
| Platform | A system or platform cluster authorized to call the broker. | Cloud Foundry cluster `cf-prod`; an OSB-integrating controller in Kubernetes. |
| Tenant | Customer or independent ownership scope for data and resources. | Company A, product team B, or a SaaS customer. |
| Platform scope | Sub-space defined and managed by the platform. | Organization/space in Cloud Foundry; namespace or project in a Kubernetes integration system. |
| Service | Category of service published by the broker. | PostgreSQL, Redis, or Kafka. |
| Plan | Configuration package and limits of a service. | PostgreSQL `small` or `production`. |
| Service instance | A single service allocation belonging to a defined tenant and platform scope. | Database `orders-db` of tenant A. |
| Binding | Access details or association issued to a consumer. | Dedicated database account for the `orders-api` application. |

An internal model can represent these relationships as follows:

```text
Platform
  └── Platform scope
        └── Tenant mapping
              ├── Service instance
              │     ├── Operation history
              │     └── Binding(s)
              └── Entitlements / Quotas
```

This relationship is the broker's management model. It does not require every platform to share the same organizational structure. Adapters or context resolvers are responsible for mapping each platform's specific structure to internal `tenant_id` and `platform_scope_id` values.

## Component Architecture

A reference architecture can be divided into the following layers:

- **Ingress and authentication:** accepts HTTPS, authenticates platform credentials, enforces rate limits, and passes the authenticated identity to business processing.
- **OSB API layer:** uses Spring Cloud Open Service Broker to implement the contract for catalog, provision, update, deprovision, bind, unbind, and operation status queries.
- **Platform identity resolver:** identifies the platform from authentication credentials; inspects request context and maps platform scope to an internal tenant.
- **Catalog and policy service:** returns catalogs tailored to platform/tenant entitlements; validates service plans, quotas, and policies at execution time.
- **Lifecycle orchestrator:** orchestrates resource lifecycles, persists state, handles idempotency, creates asynchronous jobs, and coordinates compensation when needed.
- **State store:** persists relationships among platforms, tenants, service instances, bindings, operations, and secret references.
- **Backend adapters:** translate business requests into calls to cloud systems, databases, message brokers, Kubernetes operators, or internal services.
- **Secret manager and observability:** protects credentials; provides logs, metrics, traces, and audits scoped appropriately.

```mermaid
flowchart TB
    subgraph Platforms["Consuming platforms"]
        CF["Cloud Foundry A"]
        K8S["OSB integration platform on Kubernetes"]
        OTHER["Platform B"]
    end

    EDGE["HTTPS Ingress and platform auth"]
    OSB["OSB API layer\nSpring Cloud Open Service Broker"]
    ID["Platform identity resolver\nPlatform scope → Tenant"]
    POLICY["Catalog, entitlement, quota, and policy"]
    ORCH["Lifecycle orchestrator\nIdempotency and async jobs"]
    DB[("State store")]
    SECRET["Secret manager"]

    subgraph Adapters["Backend adapters"]
        A1["Database adapter"]
        A2["Kubernetes adapter"]
        A3["Cloud service adapter"]
    end

    subgraph Backends["Downstream services"]
        B1["PostgreSQL / Redis"]
        B2["Kubernetes resources"]
        B3["Cloud services"]
    end

    CF --> EDGE
    K8S --> EDGE
    OTHER --> EDGE
    EDGE --> OSB --> ID --> POLICY --> ORCH
    ORCH <--> DB
    ORCH <--> SECRET
    ORCH --> A1 --> B1
    ORCH --> A2 --> B2
    ORCH --> A3 --> B3
```

Spring Cloud Open Service Broker provides the OSB API protocol integration layer within a Spring application. Components such as the identity resolver, policy service, state store, and adapters are architectural responsibilities of the broker application; they can be deployed as modules within the same application or as separate services depending on scale.

## Reliably Identifying Platforms and Tenants

This is the deciding factor for the security of a multi-tenant architecture. The broker must know who is calling before deciding which tenant owns the request.

### Authenticating Platform Identity

Each platform registration should have its own credentials, such as a distinct username/password pair per broker registration, or a stronger authentication mechanism supported by the gateway. After successful authentication, the broker maps the principal to a registered platform record:

```text
Credentials
       ↓
Authenticated platform principal
       ↓
platform_id = cf-prod
       ↓
Verify platform is active and authorized to call API
```

If multiple platforms share a single credential, the broker cannot distinguish them based solely on that credential. When an endpoint must be shared, another trusted mechanism is needed to identify the platform—for example, a gateway authenticates each client and forwards the verified identity over a protected internal channel. Never treat an arbitrary client-sent header such as `X-Platform-Id` as proof of identity.

### Mapping Context to Tenant

OSB requests may carry platform-provided context. The broker can use those fields as input to look up the tenant, such as organization/space or namespace/project. However, context is merely input to validate; it does not by itself prove the caller owns that tenant.

The resolution workflow should include the following steps:

1. Obtain `platform_id` from the authenticated principal.
2. Read context in the format supported by that platform.
3. Verify the platform scope belongs to the authenticated platform and is permitted to use the broker.
4. Look up the governed or registered mapping to retrieve the internal `tenant_id`.
5. Verify the tenant is active, holds the entitlement, and has not exceeded applicable limits.
6. Attach `platform_id`, `platform_scope_id`, and `tenant_id` to the request's execution context.

If a unique tenant cannot be determined or context is invalid, the broker must reject the request. Do not automatically create a new tenant merely because an unseen organization or namespace value was received.

### Common Mapping Cases

| Platform | Possible source fields | How the broker normalizes |
|---|---|---|
| Cloud Foundry | Organization, space, and request context fields. | Map the `(platform, organization/space)` tuple to tenant and platform scope. |
| Kubernetes via compatible service catalog/controller | Namespace, cluster, or project supplied by the integration component. | Map `(authenticated cluster, namespace/project)` to tenant. |
| Internal platform | Account, workspace, or project ID. | Use a dedicated adapter to normalize into a stable tenant ID. |

Specific fields depend on the API version and platform integration component. The broker should keep mapping logic inside dedicated adapters or resolvers instead of scattering Cloud Foundry or Kubernetes logic across individual business handlers.

## Data Isolation and Resource Identification

Every query and state mutation must be scoped by tenant alongside platform scope. Storing only `instance_id` or `binding_id` is insufficient when a single endpoint serves multiple platforms and platforms can generate colliding IDs.

An internal identifier key can combine:

```text
service_instance_key = (platform_id, tenant_id, instance_id)
binding_key          = (platform_id, tenant_id, instance_id, binding_id)
```

If one tenant operates across multiple platforms, `platform_id` still helps the broker identify the request origin and enforce platform-specific policies. If the architecture specifies that an instance can be managed cross-platform, an explicit ownership model and transfer rules are required; never implicitly treat two records sharing `instance_id` as the same resource.

### Reference Data Model

| Table or aggregate | Key fields | Required constraints |
|---|---|---|
| `platform` | `platform_id`, `credential_ref`, `status` | Stable ID; credentials stored or referenced securely. |
| `tenant` | `tenant_id`, `status`, `policy_ref` | Tenant has its own lifecycle and policies. |
| `platform_tenant_mapping` | `platform_id`, `platform_scope_id`, `tenant_id` | Never unintentionally map one active scope to multiple tenants. |
| `service_instance` | `platform_id`, `tenant_id`, `instance_id`, `service_id`, `plan_id`, `backend_resource_id`, `state` | Unique within the chosen identifier scope; every query includes ownership predicates. |
| `service_binding` | `platform_id`, `tenant_id`, `instance_id`, `binding_id`, `secret_ref`, `state` | Binding must belong to the right instance and tenant. |
| `operation` | `operation_id`, `platform_id`, `tenant_id`, `instance_id`, `type`, `state`, `request_hash` | Guard key against duplicate processing and state history. |
| `tenant_entitlement` | `tenant_id`, `service_id`, `plan_id`, `quota` | Validate entitlements and quotas before provisioning. |

The fields above are a conceptual model, not a mandatory schema of Spring Cloud Open Service Broker. When implementing in SQL, use foreign keys and unique constraints to protect critical relationships at the data layer. Read, update, or delete queries must always carry tenant scope; never take an ID from the URL and query globally while bypassing ownership checks.

### Choosing an Isolation Level

| Model | Advantages | Trade-offs |
|---|---|---|
| Shared database, shared schema, with `tenant_id` | Low operational cost, easy aggregation and application scaling. | Requires strict tenant-scoping discipline in every query; one filtering bug can affect multiple customers. |
| Shared database, separate schemas or schema groups | Increases data separation and can support per-customer customization. | Migrations, connection pools, and operations are more complex. |
| Dedicated database per tenant | Clear data boundary, easier to satisfy strict isolation requirements. | Cost, connection management, backups, and upgrades scale with tenant count. |
| Dedicated broker/control plane per tenant or platform | Isolates credentials, load, and failure domains. | Multiple deployments, configurations, and versions to manage. |

No single model fits every system. A SaaS broker with many small tenants often starts with a shared database and mandatory tenant ID, then adds separate schemas or dedicated databases for customer tiers with higher requirements. Tenants with heavy traffic or special compliance needs can be routed to dedicated worker pools or deployments.

## Catalog, Service Plans, and Per-Tenant Policies

The catalog is the contract describing the services and plans advertised by the broker. When serving multiple platforms, the catalog must remain consistent in identifiers and semantics. `service_id` or `plan_id` should not change arbitrarily across catalog responses, because platforms may cache and reuse those IDs in subsequent lifecycle requests.

The broker can enforce different policies by platform or tenant:

- Platform A is allowed to use PostgreSQL and Redis; Platform B is allowed only PostgreSQL.
- Tenants on a basic tier can provision only the `small` plan.
- Enterprise tenants can be granted high-performance plans or higher quotas.
- One platform might not support a particular feature or binding type.

There are two common ways to represent catalog policies:

1. **Shared catalog:** return the same service/plan list to platforms, then enforce entitlements and capabilities at provision time. This is simple and stable, though users might see plans their tenant is not allowed to select.
2. **Scoped catalog:** filter the list based on the authenticated platform or tenant. This reflects usage permissions more clearly, but requires managing platform caching and guaranteeing the same ID always retains stable semantics.

Whichever approach is chosen, the catalog never replaces authorization checks during operations. A client could send `service_id` and `plan_id` directly; the broker must re-verify entitlement, tenant status, quota, and platform capabilities before provisioning or updating.

Do not reuse a single `plan_id` for two semantically different configurations in a way that causes existing resources to be misinterpreted. When configuration changes are needed, clearly define plan versioning, migration, and compatibility rules.

## Provisioning Flow in a Multi-Platform, Multi-Tenant Environment

Suppose Cloud Foundry A and a Kubernetes platform with a compatible controller both call the same broker. Both host multiple tenants and both want to provision PostgreSQL. The provisioning flow should be structured as follows:

1. Ingress authenticates credentials and identifies the calling platform.
2. The OSB API layer validates request structure against the contract.
3. The identity resolver inspects context, locates the platform scope, and maps it to a tenant.
4. The policy service validates the service, plan, entitlement, quota, and platform capabilities.
5. The orchestrator creates or looks up an operation by idempotency key scoped to platform/tenant/instance.
6. The state store records the request and initial state. If processed asynchronously, work is placed into a durable queue or outbox.
7. The backend adapter calls the PostgreSQL management system using appropriately scoped credentials.
8. The broker stores `backend_resource_id`, state, and operation outcome; it responds synchronously or returns `202 Accepted` according to actual progress.

```mermaid
sequenceDiagram
    participant P as Platform
    participant G as Gateway / Auth
    participant O as OSB Broker
    participant T as Tenant Resolver / Policy
    participant D as State Store
    participant W as Worker / Adapter
    participant B as Backend Service

    P->>G: PUT service_instances/{instance_id}
    G->>G: Authenticate platform principal
    G->>O: Request + authenticated platform identity
    O->>T: Resolve context and validate plan/quota
    T-->>O: platform_id, tenant_id, policy
    O->>D: Find idempotency record / write pending operation
    D-->>O: Operation recorded
    O-->>P: 202 Accepted + operation token
    W->>D: Claim pending operation
    W->>B: Create resource with idempotency key
    B-->>W: Backend resource ID
    W->>D: Save resource ID and succeeded state
    P->>O: GET last_operation
    O->>D: Read state within right tenant scope
    D-->>O: succeeded
    O-->>P: Completion status
```

If the operation completes immediately and the platform permits synchronous processing, the broker can return a synchronous response per the OSB API. If `202 Accepted` has been returned, the broker must retain operation state long enough for the platform to poll and must not report success before the backend finishes.

## Idempotency, State, and Asynchronous Processing

In a multi-platform environment, retries can stem from timeouts at the platform, gateway, broker, or backend. Therefore, deduplication keys must be scoped to the resource and operation rather than using a global key that could collide across tenants.

A reference logical key:

```text
idempotency_key = hash(
    platform_id,
    tenant_id,
    operation_type,
    instance_id,
    binding_id_if_present,
    request_fingerprint
)
```

`request_fingerprint` distinguishes resending the same request from reusing the same ID with altered content. If the key already exists:

- Same fingerprint and operation in progress: return the existing operation details per API rules.
- Same fingerprint and operation completed: return the stored result, avoiding creating a new resource.
- Same identifier but different fingerprint: handle as a conflict per broker/API rules; never silently trigger another resource creation.

For asynchronous work, persist operation state and job messages in a way that avoids cases where the database records `PENDING` yet the message is never sent. The transactional outbox pattern is one option: the transaction writes both the operation and outbox event; a publisher forwards the event to a queue; a worker processes it and updates the outcome. Workers must still be idempotent because queues can redeliver messages.

States can be modeled through steps such as `PENDING`, `IN_PROGRESS`, `SUCCEEDED`, and `FAILED`. State transitions must be guarded by transactions or optimistic locking so two workers cannot concurrently complete the same operation in conflicting ways. Retries need attempt limits, backoff, and stop conditions; never retry configuration or permission errors indefinitely.

## Binding and Tenant-Scoped Secret Protection

Bindings typically issue details for a consumer to connect to a service instance. For multi-tenancy, each binding must be tied to the corresponding platform, tenant, instance, and consumer. If the backend supports distinct credentials per binding, the broker should prefer that approach so one consumer can be revoked without disrupting other consumers.

Sensitive data such as passwords, tokens, certificates, or private keys must be stored in a secret manager or dedicated encrypted store. The state store persists only `secret_ref` and required metadata. The broker returns secrets only to authenticated callers authorized for that binding; logs, traces, and audits must never record secret values.

Upon unbind, the broker revokes that binding's credentials or permissions. Upon deprovision, the broker checks binding lifecycles and resource retention policies before deleting the backend resource. Every operation must enforce ownership checks so one tenant cannot use another tenant's `binding_id` or `instance_id` to retrieve or revoke data.

## Update, Deprovision, and Error Compensation

Updates may modify plans, parameters, or resource configurations. The broker must re-verify tenant permissions and quotas, validate transition eligibility between old and new plans, and coordinate the adapter to apply changes. Do not update plan metadata in the state store before the backend confirms success, unless a clear transitional state model and recovery mechanism are in place.

Deprovision must confirm the resource belongs to the right platform and tenant. The broker should handle repeated requests safely, check binding status, apply retention/backup policies if any, and record the reclamation outcome. If the backend already deleted the resource before the broker lost connection prior to saving the result, the next retry must reconcile that the resource is gone and finalize state without unintended side effects.

A workflow spanning multiple systems cannot always be protected by a single ACID transaction. Sagas or compensating steps can be used. For example, if creating a database succeeds but creating a binding user fails, the broker can retry user creation; if policy requires aborting the entire provision, the broker runs a compensating action to delete the database and records the outcome. Compensation decisions must match the nature of the data and service contract.

## Integrating Multiple Platforms and Multiple Backends

The OSB API establishes a common communication boundary, yet each platform may have its own way of registering brokers, authenticating, supplying context, and handling capabilities. The broker should place platform-specific logic into small adapters or resolvers, then convert into a normalized business model.

Similarly, backend adapters hide how resources are created on each provider. The lifecycle orchestrator works only with business operations such as `provision`, `bind`, `update`, and `deprovision`; adapters take responsibility for calling specific APIs, translating errors, and mapping resource IDs.

| Boundary | Adapter responsibility | What must not leak into business core |
|---|---|---|
| Platform adapter/resolver | Authenticate or interpret platform identity, normalize context and capabilities. | Platform-specific organization/namespace field names. |
| Backend adapter | Create, update, query, and delete resources; translate provider errors. | Provider-specific API URLs, payloads, and error codes. |
| Secret adapter | Create, read references, and revoke secrets. | Specific secret manager API calls. |
| Queue adapter | Enqueue operations and receive processing outcomes. | Message broker protocol details. |

In a Kubernetes environment, a compatible service catalog/controller or adapter component can act as the OSB API client. Kubernetes core does not automatically provide all behaviors of an OSB platform. When integrating, define which component sends requests, how platform identity is authenticated, and how tenant scope is mapped from cluster/namespace/project.

## Deployment Models

One of three primary deployment patterns—or a combination of them—can be chosen:

| Model | When suitable | Operational notes |
|---|---|---|
| Single shared broker endpoint | Multiple platforms and tenants share similar policies with moderate request volume. | Credentials must distinguish platforms; tenant isolation must be verified end-to-end. |
| Shared control plane, worker pools split by platform or tenant group | Heterogeneous backends, uneven load, or need to contain blast radius when one backend is slow. | Requires job routing, queue management, and centralized state tracking. |
| Dedicated broker deployment per platform/tenant group | Distinct networking, credential, compliance, or fault-domain requirements. | Requires consistent version, catalog, and migration management across deployments. |

A practical scaling path is starting with a stateless broker application running multiple replicas, a durable state store, and asynchronous workers. As load grows, split workers by backend or platform so one slow provider does not stall the entire system. Tenants with strict isolation requirements can be routed to dedicated worker pools or deployments while continuing to share the same business model and OSB API contract.

## Security and Operational Controls

Multi-tenant design amplifies the impact of authorization bugs. Security controls must therefore be enforced across multiple layers:

- **Platform authentication:** use TLS, dedicated credentials, or equivalent authentication; maintain credential rotation and revocation workflows.
- **Tenant authorization:** derive tenant from verified mappings; enforce ownership checks on catalogs, instances, bindings, and operations.
- **Backend isolation:** use service accounts or credentials with least privilege; when possible, isolate credentials per tenant or resource group.
- **Secret protection:** store secrets in a secret manager, encrypt in transit and at rest, and mask data in logs and traces.
- **Quotas and rate limits:** enforce limits per platform, tenant, and operation type so one customer cannot exhaust shared capacity.
- **Audit:** record caller, platform, tenant, resource ID, operation, timestamp, and outcome; never log passwords or tokens.
- **Administrative access control:** tenant support operations must require explicit authorization, justification, and clear audit trails.

Metrics and traces should tag platform/tenant using normalized internal IDs while avoiding placing personal data or secrets into high-cardinality labels. Monitor pending operation counts, provision/update/deprovision durations, error rates by backend and tenant, retry counts, quotas nearing thresholds, and state store latency.

## End-to-End Example

Suppose a broker serves two platforms:

- `cf-prod` has tenants `tenant-a` and `tenant-b`.
- `k8s-prod` has namespaces for `tenant-a` and `tenant-c`, mapped by a compatible OSB controller.

Tenant A uses PostgreSQL on the `standard` plan from both platforms. Tenant B is allowed only the `small` plan. Tenant C is allowed Redis but has no entitlement for PostgreSQL.

When a provision request arrives:

1. A request from `cf-prod` is authenticated using that platform's credentials.
2. The organization/space context is validated and mapped to `tenant-a`.
3. The broker confirms tenant A is permitted to use PostgreSQL `standard`.
4. The broker creates an instance record scoped to `cf-prod + tenant-a + instance_id`.
5. The adapter creates the database on the backend and saves `backend_resource_id`.

When the controller from `k8s-prod` sends a request with the same `instance_id` string, the broker still processes it within the `k8s-prod + tenant-a + instance_id` scope. The two requests do not automatically point to the same resource. If the business requires sharing one database across two platforms, an explicit ownership-sharing and binding workflow must be designed.

If tenant B sends the `standard` plan, the broker rejects it per entitlements even though that plan appears in the shared catalog. If tenant C sends a PostgreSQL request, the broker rejects it because the tenant lacks entitlement. These decisions happen after platform authentication and tenant resolution, preventing callers from choosing a tenant by altering the payload.

## Common Design Pitfalls

| Pitfall | Consequence | Prevention |
|---|---|---|
| Using `instance_id` as a global key | Two platforms or tenants can collide on IDs. | Use keys scoped by platform/tenant and matching unique constraints. |
| Trusting `tenant_id` directly in requests | Callers can impersonate another tenant. | Resolve from authenticated principal and governed mappings. |
| Filtering tenants only in the catalog | Direct provision requests can bypass permissions. | Enforce entitlements on every lifecycle operation. |
| Storing credentials in instance tables or logs | Increases secret leakage risk and complicates rotation. | Store secrets separately; state store holds only references. |
| Sharing one credential across all platforms | Difficult to identify caller origin and revoke individually. | Per-platform credentials or authenticated gateway identity. |
| Retrying backend creation commands blindly | Can create duplicate resources or double billing. | Idempotency keys, reconciliation, and conditional retries. |
| Leaving platform/backend logic in handlers | Hard to add platforms, hard to test, prone to inconsistent behavior. | Separate resolvers and adapters behind stable internal contracts. |
| Sharing unbounded worker pools | One slow tenant or backend stalls the entire system. | Scoped quotas, concurrency limits, queues, and worker pools. |

## Pre-Deployment Design Checklist

- [ ] Every platform has an authenticated identity and credential rotation workflow.
- [ ] Rules exist to map platform scope to internal tenant and handle invalid context.
- [ ] Every service instance, binding, and operation carries ownership metadata.
- [ ] Identifier keys and unique constraints prevent collisions across platforms/tenants.
- [ ] Catalog, plans, entitlements, and quotas have stable identifiers and are checked at execution time.
- [ ] Provision, update, bind, unbind, and deprovision support safe retries.
- [ ] Asynchronous operations are persisted durably and can recover after worker restarts.
- [ ] Secrets are kept out of logs and support per-binding/per-tenant revocation.
- [ ] Backend adapters implement timeouts, retry limits, and state reconciliation.
- [ ] Metrics, traces, audits, and alerts can be sliced by platform, tenant, and backend.

Designing a broker for multiple platforms and multiple customers succeeds when every request is bound to an authenticated platform, a resolved tenant, and an explicit resource scope. On that foundation, Spring Cloud Open Service Broker handles the OSB API contract, while policy, state store, orchestrator, and adapter components ensure service lifecycles execute consistently, securely, and scalably.
