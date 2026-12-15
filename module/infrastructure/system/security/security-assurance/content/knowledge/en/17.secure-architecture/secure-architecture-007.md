# Isolation Boundary: Designing and Verifying Secure Isolation Boundaries

## 1. What is an Isolation Boundary?

An **isolation boundary** is an architectural, configuration, or execution boundary designed to **prevent a subject, workload, tenant, process, or data zone from unauthorized interaction with resources outside its granted scope**. It defines where requests are trusted, where permissions must be checked, and which paths data or authority may traverse.

Examples:

- In a multi-customer SaaS, tenant A cannot read, modify, or infer tenant B’s data.
- A compromised container cannot read another container’s secrets or take over the host node.
- A public-network service cannot directly reach a database intended only for a private network.
- A plugin cannot read arbitrary files on the host application’s server.
- A development environment cannot use production credentials or modify production resources.
- An operational account cannot grant itself extra privileges and erase its own audit trail.

Isolation boundaries can be implemented via **identity, authorization, process isolation, containers/VMs, network segmentation, namespaces, database policies, encryption keys, resource quotas, sandboxes, API gateways, or other enforcement mechanisms**. No single technology solves every form of isolation.

In the **SECURITY_SECURITY_ASSURANCE** module, an isolation boundary must be assessed as a verifiable security control: **which assets require isolation, which threats can cross the boundary, which mechanisms enforce it, which paths could bypass it, what evidence proves access denial, and how weak boundaries are remediated**.

> **Principle:** a boundary is meaningful only when enforced at an authoritative point. A tenant label in the UI, a separate subnet, or a separate container does not by itself prove subjects are safely isolated.

### 1.1. Isolation, segmentation, and authorization

| Concept | Focus | Example |
| --- | --- | --- |
| **Isolation** | Prevent impact or access beyond defined scope | Tenant A cannot access tenant B’s data |
| **Segmentation** | Partition systems into zones with controlled connectivity | Only the API tier may connect to the database tier |
| **Authorization** | Decide if a principal may perform an action on a resource | User may view only orders belonging to their tenant |
| **Sandboxing** | Constrain execution environment of code/processes | Plugin may read only its granted directory |
| **Tenant isolation** | Isolate data, compute, identity, and resources across customers | Queries always scope by trusted tenant context |
| **Blast-radius containment** | Limit impact radius when one component is compromised | Workload holds privileges only within one namespace |

Segmentation is often a supporting layer for isolation. Authorization is a decision made at a boundary. **End-to-end isolation requires coordinated layers**: networking may block direct access, yet the API must still check tenant and per-resource permissions.

### 1.2. Trust boundaries and isolation boundaries

A **trust boundary** is where trust assumptions shift—such as Internet to API, user to service, or workload to control plane. An **isolation boundary** is a boundary engineered to restrict interactions across one or more trust boundaries.

The two concepts relate but are not identical:

- A trust boundary may require authentication, validation, and authorization.
- An isolation boundary may exist inside the same network or even the same process.
- A system can have many trust boundaries while still lacking tenant isolation.
- A physical boundary can still have trust boundaries at the control plane, hypervisor, or infrastructure administration layer.

Threat models must specify **who trusts whom, which resources are shared, and which actions may cross the boundary**.

## 2. Why Isolate?

If a component is compromised or malfunctions, isolation limits the blast radius.

Key objectives:

1. **Confidentiality:** subjects cannot read out-of-scope data.
2. **Integrity:** subjects cannot modify/delete resources in another zone.
3. **Availability:** one tenant or workload cannot exhaust resources for all tenants.
4. **Least privilege:** each workload holds only minimal rights within its required zone.
5. **Containment:** compromise of one component does not automatically open paths to the control plane or other data.
6. **Accountability:** actor, resource, tenant, and decision can be attributed at the boundary.
7. **Assurance:** both permitted paths and denied paths can be tested.

### 2.1. Common missing-isolation scenarios

| Scenario | Weakness | Consequence |
| --- | --- | --- |
| Database query lacks tenant filter | Relies on client-supplied IDs | Cross-tenant data exposure |
| Cache keyed only by object ID | Missing tenant/principal in cache key | User receives another tenant’s response |
| Shared service account | One credential holds access across services | Compromise spreads broadly |
| Network rule allows all internal subnets | “Internal” treated as trusted | Lateral movement |
| Privileged container | Workload holds rights beyond container limits | Node/cluster compromise |
| Dev and prod share credentials | Weak environment boundary | Test or dev accounts affect production |
| Async worker drops tenant context | Authorization context lost across queue | Processes wrong tenant’s data |
| Plugin runs with host privileges | No sandbox or restricted API | Plugin reads host secrets/files |
| Shared control plane without authz | Tenant operator alters other resources | Platform-wide compromise |
| Global rate limit without tenant scoping | One tenant consumes entire capacity | Wide denial of service |

An isolation flaw may be **IDOR/BOLA**, a misconfiguration, missing authorization, a confused deputy, a flawed cache key, or overly broad admin paths. Not every breach arrives through a firewall.

## 3. Types of Isolation Boundaries

### 3.1. Identity and authorization boundaries

Isolation based on **principal, role, permission, resource, and conditions**. Each service needs its own identity; one workload’s privileges must not spill over into another service.

Verify:

- From which source is the principal authenticated?
- Who could spoof or alter subject/tenant claims?
- Are permissions enforced server-side on every action?
- Are there indirect privileges via service accounts, role bindings, or token exchange?
- Do tokens carry appropriate audience/scope?
- Can tenant context be switched via self-asserted client headers?

### 3.2. Tenant and data boundaries

In multi-tenant SaaS, data often shares databases or storage. Inspect tenant boundaries across:

- Separate rows, schemas, or databases.
- Object storage paths and access policies.
- Search indexes, vector stores, and analytics.
- Caches, sessions, file exports, and reports.
- Event queues, topics, webhooks, and notifications.
- Backups, restores, and data warehouses.
- Support tooling and administrative APIs.

Tenant ID is merely metadata. **It must be bound to a trusted identity and enforced wherever data is accessed.**

### 3.3. Process, container, and VM boundaries

Execution layers offer different isolation strengths:

| Mechanism | How it isolates | Risks to assess |
| --- | --- | --- |
| Process/user boundary | UID/GID, permissions, process isolation | Shared kernel, privilege escalation, file permissions |
| Container | Namespaces, cgroups, capabilities, seccomp, MAC | Shared kernel, privileged mode, host mounts |
| Virtual machine | Hypervisor and guest boundary | Hypervisor escape, virtual devices, management plane |
| MicroVM/sandbox | Minimalist execution environment per platform | Runtime/config, syscall, and resource boundaries |
| Language/runtime sandbox | Restricted APIs, modules, memory, or execution context | Escapes, unsafe native code, reflection, host API leaks |

Never rank technologies unconditionally. Isolation strength depends on configuration, threat model, platform, and governance. Containers are not equivalent to VMs across all threat models because containers usually share the host kernel.

### 3.4. Network boundaries

Network isolation restricts **who may connect where, over which protocols/ports, and under which conditions**.

Examples:

- Public ingress terminates only at reverse proxies/API gateways.
- API tier reaches the database only on required ports.
- Databases have no public ingress.
- Management planes are reachable only from admin networks or identity-aware access paths.
- Egress is restricted by destination/service.
- Workloads across namespaces do not trust one another by default.

Network segmentation **does not replace application authorization**. If an API can read every tenant, a private subnet will not fix that bug.

### 3.5. Control plane and data plane boundaries

The **data plane** handles business requests and data. The **control plane** manages configuration, identities, policies, deployments, and platform resources.

Control planes carry massive blast radius. Isolate:

- Deployment privileges from security-policy editing privileges.
- Tenant admin privileges from platform admin privileges.
- Secret-reading privileges from audit-modifying privileges.
- Production administration from dev/test.
- Administrative APIs from user-facing APIs.
- Workload identities from cluster-management identities.

If a tenant can call a control-plane API to create roles or alter another tenant’s policies, data-plane authorization alone is insufficient.

### 3.6. Shared resource and side-channel boundaries

Tenants may share CPU, memory, storage, caches, schedulers, GPUs, or networks. Even when APIs block direct access, **shared resources can create indirect impacts**:

- One tenant exhausts CPU, memory, or connection pools.
- Cache contention leaks timing or state.
- Timing, cache, or hardware resource side channels.
- One tenant’s queue backlog slows down other tenants.
- Shared search/vector indexes cause cross-data retrieval.
- Filenames, object keys, or metrics leak tenant metadata.

Not every system needs identical side-channel defenses. Choose controls based on data, threat model, sensitivity, and platform.

## 4. Isolation Models: Shared, Logical, and Dedicated

A service may combine multiple models:

| Model | Implementation | Pros | Evaluation points |
| --- | --- | --- | --- |
| **Shared infrastructure, logical isolation** | Tenants share compute/DB, separated by identity, row policies, and app logic | Cost-efficient, simpler operations | Query, cache, async context, or policy bugs can cause cross-tenant leaks |
| **Schema/database per tenant** | Separate schemas or databases | Reduces certain cross-query bugs; easier per-tenant backup/retention | Managing connections, migrations, credentials, and DB sprawl |
| **Dedicated workload per tenant** | Dedicated compute/services | Reduces shared runtime and blast radius | Cost, config drift, control plane, and ops overhead |
| **Dedicated account/project/subscription** | Separate cloud accounts/projects and policies | Stronger admin boundary if properly configured | Identity federation, central admin, networking, and billing/control planes |
| **Hybrid isolation** | Sensitive data/workloads isolated; remainder shared | Tuned by risk tier | Requires consistent policy governance and safe transition paths |

No “dedicated” model is automatically secure. Separate projects sharing one almighty admin credential, an uncontrolled pipeline, or shared logging can still suffer weak administrative boundaries.

### 4.1. Choosing isolation by risk

Evaluate:

- Data types and impact if disclosed or altered.
- Tenant model and customer self-administration abilities.
- Trust level among tenants.
- Workload privileges and blast radius.
- Data residency, retention, or contractual requirements.
- Detection, containment, and recovery capabilities.
- Operational cost and verifiability.

An internal demo app can accept simpler logical isolation than a multi-organization platform storing sensitive records. Still, both must define trust boundaries and run cross-tenant tests.

## 5. Threat Modeling for Isolation Boundaries

### 5.1. Threat scenarios

| ID | Scenario | Boundary-crossing vector | Controls to examine |
| --- | --- | --- | --- |
| **ISO-01** | User swaps tenant ID in request | Trusts client headers/path/query | Tenant context from authenticated principal |
| **ISO-02** | API returns object by ID without checking owner | IDOR/BOLA | Object-level authorization |
| **ISO-03** | Cache keys responses solely by resource ID | Cache key omits tenant/permission | Tenant-aware cache keys and invalidation |
| **ISO-04** | Async worker processes wrong tenant’s event | Tenant context unbound | Signed/validated events, explicit context, reauthorization |
| **ISO-05** | Service A uses credentials able to read all DBs | Overly broad service identity | Per-service identities and scoped grants |
| **ISO-06** | Container uses `hostPath`/privileged | Workload breaks container boundary | Restricted capabilities, seccomp, MAC, admission policies |
| **ISO-07** | Network rule allows lateral movement | Trusts entire internal subnet | Default-deny network policies, service identity |
| **ISO-08** | Tenant admin calls control-plane API | Data-plane role holds platform admin rights | Separate control-plane roles/APIs |
| **ISO-09** | One tenant exhausts shared resources | Lacks per-tenant quotas/rate limits | Per-tenant quotas, fairness, backpressure |
| **ISO-10** | Search/vector retrieval returns another tenant’s chunks | Index filter unbound to identity | Tenant-scoped indexes/queries and result validation |
| **ISO-11** | Backup/restore mixes tenant data | Restore path lacks mapping/scoping | Restore isolation and post-restore validation |
| **ISO-12** | Support operator views any tenant’s data | Support tool holds broad default privileges | Justified access, JIT, approvals, and auditing |
| **ISO-13** | Plugin executes code inside host process | Weak sandbox/API boundary | Process/VM isolation and restricted host APIs |
| **ISO-14** | Metadata or timing reveals other tenants | Shared resource side channels | Resource partitioning, noise/limits, or dedicated tiers per risk |

### 5.2. STRIDE prompts at boundaries

Use STRIDE to structure threat reviews:

- **Spoofing:** can an actor impersonate another tenant, workload, or service identity?
- **Tampering:** can an actor alter tenant claims, policies, routes, object owners, or event metadata?
- **Repudiation:** can actions be denied because audits omit actor/tenant/correlation?
- **Information disclosure:** can someone read data, secrets, metadata, or timing from another zone?
- **Denial of service:** can one tenant monopolize shared resources or disrupt other tenants?
- **Elevation of privilege:** can someone escalate from tenant/user privileges to platform/admin or host?

STRIDE is a questioning framework, not proof all threats were found. Link each threat to specific assets, trust boundaries, preconditions, impacts, and controls.

### 5.3. Abuse cases and confused deputy

A **confused deputy** occurs when a more-privileged service is tricked into exercising its own authority on resources the caller is unauthorized to access.

Example: a report service can read all tenants. User A supplies tenant B’s ID; the service uses its service account to query tenant B’s data without checking User A’s permissions.

Mitigations:

- Never let service-account privileges substitute for caller authorization.
- Propagate trusted principal/tenant context across boundaries.
- Enforce permissions on specific resources and actions.
- Restrict service identity privileges.
- Audit both the **requesting actor** and the **executing workload**.
- Test cross-tenant and delegated access.

## 6. Designing Isolation Boundaries with Defense in Depth

### 6.1. Establishing trusted principals and context

Derive tenant context from an authenticated identity or trusted policy service, then bind it to the server-side request context. Client-sent `X-Tenant-ID` headers may serve as routing hints, **never as proof of access rights**.

Verify:

- Token issuer, audience, signature, expiry, and claims.
- User–tenant relationship and active membership status.
- Roles/permissions within that tenant.
- Accurate context propagation across async calls, queues, and service-to-service boundaries.
- Clients cannot mutate subject or tenant post-authentication.
- Reauthorization when roles or memberships change as required.

### 6.2. Layered controls

A solid design combines:

1. **Edge:** authentication, request validation, rate limits, and routing.
2. **Application:** authorization by action, resource, and tenant.
3. **Data access:** query scoping, row-level security, or separate DBs/schemas.
4. **Cache/search:** keys/filters scoped by tenant and privilege.
5. **Service identity:** dedicated workload identities, least privilege.
6. **Network:** default-deny, allowlisted required flows.
7. **Runtime:** process/container/VM sandboxes and hardening.
8. **Control plane:** separated admin APIs, policies, deployments, and audits.
9. **Monitoring:** events, anomaly detection, quotas, and alerts.
10. **Assurance:** negative tests, bypass tests, configuration reviews, and retests.

Layers must align. If the app permits tenant B while a DB row policy blocks it, the app malfunctions; if an app bug permits access and the DB blocks it, defense in depth saved you—yet you still must fix the application gap.

### 6.3. Default deny and failure behavior

When tenant, principal, resource ownership, or policy decision cannot be determined, deny sensitive operations per baseline. If the policy engine or identity provider fails, follow pre-designed behavior.

Never default to:

- Using a default tenant.
- Dropping filters just to “let requests succeed.”
- Switching to a broad service account.
- Bypassing network policies.
- Trusting all internal services.
- Caching allow decisions indefinitely.

For availability-critical workloads, design bounded, risk-assessed degraded modes with clear scope, duration, monitoring, and return-to-normal criteria.

## 7. Tenant Isolation in Multi-Customer Applications

### 7.1. Sources of tenant context

Context may come from:

- Tenant claims in access tokens signed by trusted issuers.
- Membership/organization mappings inside the identity service.
- API keys or workload identities bound to specific tenants.
- Context verified at the API gateway or backend.

Never use a tenant ID straight from a URL, header, or body to grant access. If a URL includes a tenant ID, the backend must verify the current principal is permitted for that tenant.

### 7.2. Object-level authorization

Permission checks must not stop at coarse roles like `CUSTOMER_SUPPORT`. Confirm the actor is authorized on the **specific target object**.

Examples:

- User A can read orders belonging to tenant A.
- User A cannot read orders belonging to tenant B even knowing their UUIDs.
- A tenant admin can manage members of their own tenant, not modify memberships of another tenant.
- Support operators hold access only to approved cases for the required window.

### 7.3. Data isolation patterns

| Pattern | Protection mechanism | Risks to test |
| --- | --- | --- |
| Shared table + tenant column | Each row carries tenant ID; every query scopes to it | Missing filters, bad joins, bulk operations |
| Row-level security (RLS) | DB policy filters by session/context | Wrong session context, unreset pooled connections, owner/bypass roles |
| Schema per tenant | Separate schemas and tenant mapping | Wrong search path, migrations, and connection routing |
| Database per tenant | Separate DBs and credentials | Pool/config cross-wiring, central admin/backups |
| Storage prefix per tenant | Separate object paths and policies | Path traversal, broad bucket policies, signed URLs |
| Search index per tenant | Separate indexes or mandatory filters | Filter-bypass queries, wrong aliases, index rebuilds |
| Encryption key per tenant | Per-tenant keys or data keys | Key policies, key selection, and metadata binding |

RLS and database isolation are defense-in-depth layers. Never assume they eliminate the need for business authorization, auditing, and testing.

### 7.4. Cache isolation

Cache keys must capture every factor affecting results and access rights, typically:

- Tenant ID.
- Resource ID.
- User/role or permission version when responses vary by privilege.
- Relevant locale/purpose/context if affecting output.
- Schema version or invalidation generation.

Do not place secrets or sensitive data directly into cache keys in ways that leak them. Control TTLs, invalidate on membership/role changes, and verify current authorization before returning cached data if policy demands.

### 7.5. Async and event-driven isolation

When requests enqueue messages for workers, preserve trusted **tenant, subject, purpose, and correlation context**.

- Producers verify actors and permissions before emitting events.
- Events carry schema/version, tenant binding, and appropriate integrity.
- Consumers authenticate message sources and validate tenant/resource scope.
- Never trust client-supplied tenant values inside event payloads.
- Retries and dead-letter queues must never strip or mix contexts.
- Workers run under dedicated identities with minimal privileges.
- Audits link original actor, producer, consumer, and action.

Never rely blindly on `ThreadLocal` as the sole context source in async execution; context can drop or leak across thread pools.

## 8. Network Isolation and Service-to-Service

### 8.1. Network zoning

Zones are commonly separated by function:

- **Public/edge:** load balancers, reverse proxies, API gateways.
- **Application:** business-processing services.
- **Data:** databases, caches, message brokers, storage.
- **Management:** control planes, admin endpoints, deployment.
- **Security/observability:** SIEM, monitoring, audit collectors.

Inter-zone flows need **allowlists by source, destination, protocol, and port** with owners and rationale. Avoid blanket “allow all internal” rules merely because subnets share a VPC/VNet.

### 8.2. Network policies and identity-aware access

Network policies can govern pods/services by namespace, labels, or selectors. However, labels/configs can be altered by privileged principals. Ensure:

- Permissions to edit network policies and namespace labels are restricted.
- Default-deny ingress/egress enforcement is verified.
- Live traffic matches intent, not just manifests.
- Pair with workload identities/mTLS and service authorization.
- Check DNS, metadata endpoints, egress proxies, and service discovery.
- Test from unauthorized workloads, even within the same subnet/cluster.

**mTLS authenticates peers and secures transport**, yet does not determine which data or actions the peer is authorized to invoke.

### 8.3. Egress and SSRF

A service with unrestricted outbound access can be abused as a confused deputy or SSRF proxy. Enforce:

- Egress allowlists per workload need.
- Blocking or restricting access to metadata/control endpoints.
- Checking redirects, DNS rebinding, and resolved IP addresses.
- Never trusting user-supplied URLs blindly.
- Separating URL-fetching privileges from internal secret-reading privileges.
- Monitoring new destinations and outbound volume.
- Testing IPv4/IPv6, redirects, internal hostnames, and proxy behavior per threat model.

## 9. Process, Container, VM, and Plugin Isolation

### 9.1. Container hardening

Common measures include:

- Running non-root whenever feasible.
- Dropping unnecessary Linux capabilities.
- Avoiding privileged containers.
- Restricting `hostPath`, host network, and host PID.
- Applying seccomp, AppArmor/SELinux, or equivalent profiles.
- Read-only root filesystems where suitable.
- Enforcing CPU, memory, process, and ephemeral storage limits.
- Never mounting Docker/container runtime sockets into unnecessary workloads.
- Restricting service account privileges and secret mounts.
- Controlling images, provenance, and patch levels.

Exact settings depend on runtime and platform. A pod with `runAsNonRoot` can still break isolation if granted host mounts or dangerous capabilities.

### 9.2. VMs and hypervisors

VMs create stronger boundaries than many container setups because guests run separate kernels, yet risks remain at:

- Hypervisors and virtual devices.
- Management APIs and orchestration.
- Shared storage/networking.
- Guest agents and host integrations.
- Snapshots, templates, and images.
- Admin credentials and backups.

Never declare a VM “unescapable.” Evaluate threat models, patching, configuration, vendor advisories, and verification evidence.

### 9.3. Plugins and untrusted code

If an application executes user plugins or scripts:

- Prefer separate process/VM sandboxes for untrusted code.
- Expose narrow APIs rather than full-privilege host objects.
- Restrict filesystem, network, syscalls, and environment access.
- Enforce CPU/memory/time quotas and kill switches.
- Separate plugin secrets and identities from the host.
- Validate outputs before the host acts on them.
- Restrict calling other plugins or accessing metadata.
- Enforce auditing, versioning, and plugin provenance checks.

**Language-only sandboxes** can fall short when runtimes allow native extensions, reflection, or host API leaks. Match isolation strength to threat model and implementation details.

## 10. Control Plane, Deployment, and Environment Isolation

### 10.1. Separating control-plane privileges

Check that:

- Tenant admins cannot edit global IAM or platform policies.
- Developers cannot read production secrets by default.
- Staging pipelines hold no credentials to deploy to production.
- Policy editors cannot delete their own audit trails.
- Support access is granted strictly by case, duration, and scope.
- Admin APIs are not exposed on unnecessary public routes.
- Break-glass requires approval, alerts, and post-use review.

### 10.2. Separating dev, test, staging, and production

Key controls:

- Separate accounts/cloud projects/subscriptions per environment where appropriate.
- Separate secrets, keys, and certificates.
- Synthetic or approved test data, limiting real production data.
- Dedicated deploy roles and approvals for production.
- Separate network routes and database endpoints.
- Never let staging connect to production databases with broad credentials.
- Control backups/restores and copied datasets.
- Enforce integrity and approvals on CI/CD artifact promotion.

An environment tag in a resource name is not an isolation boundary if roles and credentials remain shared.

## 11. Java/Spring Boot Example: Tenant Isolation for an Orders API

### 11.1. Context

A multi-organization order management SaaS runs its Orders API on Java/Spring Boot using a shared `orders` table where every row carries `tenant_id`.

**Security claim ISO-APP-01:**

> “Every read or modification of an order proceeds only when the order’s tenant matches a tenant the verified principal is authorized to access; client-supplied tenant IDs cannot expand scope.”

**Security claim ISO-APP-02:**

> “Workers, caches, and administrative paths create no bypass causing one tenant’s data to be exposed to or altered by another tenant.”

### 11.2. Trust flow

~~~mermaid
flowchart LR
    U["Client"] --> GW["API Gateway / Authentication"]
    GW --> P["Verified Principal"]
    P --> T["Tenant Membership / Policy"]
    U --> API["Orders Controller"]
    T --> API
    API --> S["Order Application Service"]
    S --> R["Tenant-scoped Repository"]
    R --> DB[("Orders DB")]
    S --> CACHE["Tenant-aware Cache"]
    S --> AUDIT[("Audit Store")]
    Q["Validated Event"] --> W["Tenant-scoped Worker"]
    W --> R
~~~

The client may supply a tenant ID in the URL to select context, yet the backend must verify membership and bind a trusted context. Repository and database policies act as extra layers reducing risk if an endpoint omits filtering.

### 11.3. Deriving tenant from verified principal

Illustrative domain model:

~~~java
public record VerifiedPrincipal(
        String subjectId,
        UUID activeTenantId,
        Set<String> authorities) {
}
~~~

`VerifiedPrincipal` must be constructed after verifying tokens and memberships per architecture. Never bind this object directly from arbitrary JSON requests or headers.

Illustrative resolver:

~~~java
@Component
public class CurrentPrincipal {
    public VerifiedPrincipal require() {
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        if (authentication == null
                || !authentication.isAuthenticated()
                || !(authentication.getPrincipal()
                        instanceof VerifiedPrincipal principal)) {
            throw new AccessDeniedException("Verified principal required");
        }

        return principal;
    }
}
~~~

This example assumes the authentication provider populated `VerifiedPrincipal` after checking issuer, audience, signature, expiry, and membership. In production, principal mapping depends on Spring Security configuration; never trust an object constructed by a controller/client.

### 11.4. Tenant-scoped repository

~~~java
@Repository
public interface OrderRepository extends JpaRepository<OrderEntity, UUID> {

    Optional<OrderEntity> findByIdAndTenantId(
            UUID orderId,
            UUID tenantId);

    Page<OrderEntity> findAllByTenantId(
            UUID tenantId,
            Pageable pageable);
}
~~~

Avoid exposing an unscoped lookup by `orderId` alone to tenant-scoped flows where callers might invoke it accidentally without authorization. Separate admin use cases may exist, provided they enforce distinct authorization and auditing.

Illustrative service:

~~~java
@Service
public class OrderQueryService {
    private final CurrentPrincipal currentPrincipal;
    private final OrderRepository repository;

    public OrderQueryService(
            CurrentPrincipal currentPrincipal,
            OrderRepository repository) {
        this.currentPrincipal = currentPrincipal;
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderView getOrder(UUID orderId) {
        VerifiedPrincipal principal = currentPrincipal.require();

        OrderEntity order = repository
                .findByIdAndTenantId(
                        orderId, principal.activeTenantId())
                .orElseThrow(ResourceNotFoundException::new);

        return OrderView.from(order);
    }
}
~~~

Returning 404 instead of 403 can reduce object-existence leakage in some APIs, provided it stays consistent with design and never substitutes for authorization. Evaluate auditing and error responses to avoid enumeration via timing or side channels.

### 11.5. Why not trust tenant IDs from requests?

Anti-pattern:

~~~java
@GetMapping("/orders/{orderId}")
public OrderView getOrder(
        @PathVariable UUID orderId,
        @RequestHeader("X-Tenant-ID") UUID tenantId) {
    return orderService.getOrder(orderId, tenantId);
}
~~~

If `tenantId` is used directly without verifying membership, a user can swap the header to access another tenant. Even if the header merely selects an active tenant, the backend must verify the principal is permitted for that tenant before building the trusted context.

### 11.6. Tenant-scoped cache keys

~~~java
public record OrderCacheKey(
        UUID tenantId,
        UUID orderId,
        String permissionVersion) {
}
~~~

Cache lookups must use the tenant from the verified principal. If responses depend on roles/permissions, include a permission version or invalidation mechanism. Never key solely by `orderId` if IDs can cross tenants or responses vary by privilege.

### 11.7. Database row-level security

A database supporting Row-Level Security can enforce tenant context policies. Illustrative PostgreSQL example:

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_isolation
ON orders
USING (
    tenant_id = current_setting('app.tenant_id', true)::uuid
)
WITH CHECK (
    tenant_id = current_setting('app.tenant_id', true)::uuid
);
~~~

This configuration is illustrative and must be adapted to your database version and setup. Points to verify:

- The application DB role is not a superuser and has no `BYPASSRLS` privilege.
- Tenant context is set server-side after principal verification.
- Context resets properly when connection pools reuse connections.
- Transaction-local settings are used appropriately to prevent context leakage across requests.
- Background jobs and migrations use dedicated roles/policies and do not accidentally bypass RLS.
- All queries, joins, bulk updates, and functions in scope are checked.

RLS is defense-in-depth; if connection context can be spoofed or the application role can bypass policy, this layer loses effectiveness.

### 11.8. Async events must preserve trusted context

Never extract an unverified `tenantId` from a payload and let workers query data directly. Events should be emitted by trusted services post-authorization, stamped with subject/tenant, event ID, and schema version. Consumers authenticate sources, validate tenant binding, and run under narrow workload identities.

For message queues, test:

- Tenant A events cannot make workers read order B.
- Retries and dead-letter queues preserve context.
- Consumers never use global admin rights to bypass tenants.
- Stale events become invalid when memberships/policies change if reauthorization is required.
- Audits record original actor, producer, and consumer.

## 12. Kubernetes and Cloud Isolation

### 12.1. Namespaces are not complete security boundaries

Namespaces organize resources and anchor policies, yet must be paired with:

- RBAC limiting who creates/edits workloads, `RoleBinding`s, and `Secret`s.
- Default-deny ingress/egress `NetworkPolicy`.
- Appropriate Pod Security Standards/admission policies.
- Dedicated service accounts and workload identities.
- `ResourceQuota`/`LimitRange` to curb noisy neighbors.
- Minimal secret scoping and volume mounts.
- Dedicated node pools/clusters if threats/risks demand.
- API server and control-plane auditing.

If a principal holds `cluster-admin`, namespace separation will not protect tenants from that principal.

### 12.2. Example default-deny NetworkPolicy

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-by-default
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

This policy states the intent to block ingress/egress by default within the namespace under a `NetworkPolicy`-capable CNI. For services to function, add explicit allow rules for DNS, gateways, databases, and required dependencies. **Do not treat manifest presence as proof the CNI enforces policies**; verify runtime traffic and platform behavior.

### 12.3. Resource isolation

`ResourceQuota` and limits cap CPU, memory, storage, pod counts, and objects. Verify:

- Do quotas apply to all in-scope namespaces/tenants?
- Can workloads spin up resources outside quotas via other controllers?
- Are requests/limits sized for real workloads?
- Can one tenant exhaust queues, DB connections, or thread pools?
- Do autoscaling or shared nodes introduce cross-tenant interference?
- Do alerts trigger before other tenants suffer impact?

Quotas provide availability isolation but do not replace network or data isolation.

## 13. Isolation in Caching, Search, Analytics, and AI Retrieval

### 13.1. Search and vector databases

When tenants share search indexes or vector stores, queries must carry **mandatory tenant filters** attached from verified identities.

Verify:

- Filters are enforced server-side, never solely client-side.
- Every query path, reranker, fallback, and hybrid search retains the filter.
- Index rebuilds/backfills never mix tenants.
- Embedding caches and retrieval results are tenant-scoped.
- Tools/plugins calling search cannot drop filters.
- Returned results undergo ownership re-checks where appropriate.

### 13.2. AI/RAG isolation

A RAG system can leak data if retrievers, vector indexes, prompt caches, or tool calls drop tenant context.

Controls to inspect:

- Tenant identity verified at the request boundary.
- Retrieval filters enforced by the backend.
- Model context includes only data the caller is authorized to see.
- Prompt injection cannot instruct tools to query another tenant.
- Conversation memory and caches partition by user/tenant per policy.
- Tool identities hold narrow scope, never global admin rights.
- Citations/source references never disclose out-of-scope objects.
- Logging/telemetry avoid storing prompts with sensitive data beyond necessity.

**Prompt instructions are not an isolation boundary.** Enforcement must happen in retrieval, tool authorization, data stores, and service layers.

## 14. Testing Isolation Boundaries

### 14.1. Testing principles

Test across:

- **Allowed path:** valid subject accesses granted resources.
- **Denied path:** subjects from other tenants/roles/workloads are denied.
- **Boundary conditions:** swap IDs, tenants, roles, environments, resources, or tokens.
- **Bypass paths:** call alternate endpoints, workers, admin APIs, caches, exports, or storage directly.
- **Failure modes:** identity/policy/network services unavailable.
- **Concurrency/races:** membership changes mid-request, stale caches, or event retries.
- **Runtime configuration:** deployed settings actually enforced.
- **Observability:** audits enable traceability without leaking extra data.

### 14.2. Test matrix for multi-tenant APIs

| Scenario | Expected result | Evidence |
| --- | --- | --- |
| User A reads order in tenant A | Allow | Positive authorization test |
| User A reads order in tenant B | Deny / zero content disclosure | Cross-tenant negative test |
| User A alters tenant ID in header | No privilege expansion | Header tampering test |
| User A sends valid UUID of B | Deny | BOLA/IDOR test |
| User A invokes bulk export containing B | Zero records of B included | Export scope test |
| Cache holds response for B | User A does not receive B’s response | Cache isolation test |
| Async event A carries resource B | Worker rejects or isolates | Event binding test |
| Membership A revoked | Old permissions expire per semantics | Revocation/cache test |
| API policy service fails | Does not fail open to default tenant | Failure-mode test |
| Support operator accesses tenant A | Strictly within approved case/scope/window | Privileged access test |
| Admin API called with tenant role | Deny | Control-plane separation test |
| Search/vector query | Never returns another tenant’s chunks | Retrieval isolation test |
| RLS context missing | Query returns zero out-of-scope data | Database policy test |
| Connection pool reused | Previous request’s tenant context does not linger | Pool/context leakage test |
| Worker retry/dead-letter | Preserves tenant binding | Async lifecycle test |

A bare 403 test is insufficient if the request failed due to CSRF, validation, or an unrelated error. Verify **the intended policy path executed** alongside corresponding positive tests.

### 14.3. Test matrix for container/network boundaries

| Scenario | Expected result | Evidence |
| --- | --- | --- |
| Pod A connects to permitted service | Allowed on right port/protocol | Connectivity test |
| Pod A connects to unauthorized database | Denied | Runtime NetworkPolicy test |
| Pod lacks permission to read Kubernetes Secret | Denied | RBAC negative test |
| Container tries to mount restricted host path | Admission rejects | Admission policy test |
| Container tries to run privileged | Rejected per baseline | Pod security test |
| Workload accesses metadata endpoint | Blocked/restricted per policy | SSRF/egress test |
| Staging service account reads prod secret | Denied | Identity scope test |
| Tenant exhausts quota | Throttled; other tenants retain availability within SLA | Load/fairness test |
| Network policy engine unavailable/drifted | Detected and handled per design | Health/config drift evidence |

### 14.4. Change-driven testing and fuzzing

Changes to routers, repositories, ORMs, caches, queues, or network policies require regression tests. Fuzzing helps uncover unexpected inputs, yet does not replace authorization testing and threat modeling. Confine dynamic security testing to authorized environments to avoid disrupting other services.

## 15. Assurance Evidence for Isolation Boundaries

### 15.1. Three assessment tiers

| Tier | Question | Evidence |
| --- | --- | --- |
| **Design effectiveness** | Are boundaries placed correctly, mitigating threats with clear control paths? | Architecture/DFDs, threat models, trust boundaries, policy designs |
| **Implementation effectiveness** | Do code, IAM, network, DB, runtime, and deployment enforce boundaries? | Code/config reviews, IaC, RBAC/NetworkPolicy, RLS, integration tests |
| **Operating effectiveness** | Are boundaries sustained over time and changes? | Runtime flow logs, audits, drift detection, access reviews, incidents/retests |

A diagram showing separate subnets is only design evidence. A YAML `NetworkPolicy` is only a configuration artifact. Conclusive runtime isolation requires evidence of CNI enforcement, live traffic behavior, and negative tests.

### 15.2. Evidence metadata

- Control ID, threat ID, and security claim.
- Asset, tenant, principal, action, resource, and boundary.
- Policy/config/code version, build, and environment.
- Test run ID, fixtures, expected/actual outcomes.
- Runtime events, flow logs, audit correlation.
- Population, sampling method, and scope.
- Reviewer, timestamp, confidence, and assumptions.
- Findings, owner, due date, remediation, and retests.
- Untested paths or active exceptions.

Never place real tenant data into evidence when synthetic data or protected references suffice. Audits need enough detail to trace actor/tenant/resource without creating a new sensitive data store.

### 15.3. Conclusion statuses

- **Effective in assessed scope:** sufficient evidence for tested objectives and boundaries.
- **Partially effective:** some layers/paths pass while gaps or coverage shortages remain.
- **Ineffective:** evidence shows boundary breaches or non-enforced controls.
- **Insufficient evidence:** inadequate basis for conclusion.
- **Exception approved:** residual risk approved by authority; does not equal passing boundary.
- **Not applicable:** approved rationale that the control does not apply.

**Zero reported cross-tenant incidents** does not by itself prove effective tenant isolation. Detection may be blind or testing absent.

## 16. KPIs/KRIs for Isolation Assurance

| Metric | Meaning | Limitation |
| --- | --- | --- |
| **Boundary inventory coverage** | Share of critical boundaries/flows identified | Inventory may omit indirect paths |
| **Cross-tenant negative test coverage** | Endpoints/operations with cross-tenant deny tests | Test coverage alone does not prove production |
| **Unauthorized access attempts denied** | Out-of-scope attempts blocked | Low counts do not equal low risk |
| **Policy drift findings** | Configs diverging from baseline | Must assess impact severity |
| **Overprivileged service identities** | Workloads holding permissions beyond need | One identity can create huge blast radius |
| **Network rule coverage** | Needed flows allowed and others blocked in scope | Manifests do not prove runtime |
| **Tenant cache isolation findings** | Missing/flawed tenant-aware keys | Depends on review coverage |
| **Async context integrity** | Events/workers preserve tenant and actor context | Must test retries and replays |
| **Resource fairness / noisy neighbor** | Whether one tenant degrades another’s availability | Must define workloads and SLOs |
| **Control-plane privilege review** | Administrative rights reviewed on schedule | Do not just count admins |
| **Time to contain boundary breach** | Time to detect and bound blast radius | Milestones must be defined |
| **Verified remediation time** | Time until passing retest | Ticket Done is insufficient |
| **Evidence freshness** | Evidence matches current builds/configs | Old reports do not represent new runtime |

Example: out of 40 API operations capable of reading or modifying tenant data, 34 have reviewed positive and cross-tenant negative tests; 4 new operations are untested, and 2 have open findings. **Verified test coverage = 34/40 = 85%** within the defined population. Never interpret that as “tenant isolation is 85% secure”; the two findings and four untested operations must be analyzed by data sensitivity and impact.

## 17. Managing Findings, Exceptions, and Response

### 17.1. When a boundary breach is detected

1. Identify principal, tenant, resource, action, and timestamp.
2. Preserve relevant audits/evidence without carelessly duplicating sensitive data.
3. Restrict the access path or revoke credentials per authority.
4. Determine blast radius and potentially affected tenants/resources.
5. Check for lateral movement, persistence, and read/modified data.
6. Coordinate incident response, privacy/legal, and risk owners where appropriate.
7. Fix root cause at the proper boundary rather than blocking only one specific request.
8. Retest the attack path and similar variants.
9. Monitor deployment/config drift and residual risk.

### 17.2. Gap classification

| Gap type | Example | Action |
| --- | --- | --- |
| **Identity gap** | Client self-asserts tenant ID | Bind tenant to verified principal |
| **Authorization gap** | Lookup by ID skips owner check | Object-level authorization and query scoping |
| **Data boundary gap** | RLS disabled or bypassed by role | Fix DB policy and run runtime tests |
| **Cache gap** | Cache key omits tenant | Tenant-aware keys and invalidation |
| **Async gap** | Worker omits context checks | Signed/validated events and consumer authorization |
| **Network gap** | Internal subnet allows all | Default-deny and allowlists |
| **Runtime gap** | Privileged/host-mount container | Admission/hardening and rebuild |
| **Control-plane gap** | Tenant role holds platform rights | Separate admin plane and permissions |
| **Availability gap** | Tenant causes noisy neighbor | Quotas, backpressure, isolation tiers |
| **Evidence gap** | Diagrams only, no negative tests | Add tests and runtime evidence |
| **Operating gap** | Network policy drift undetected | Drift monitoring and response |

### 17.3. Exceptions

Exceptions require an owner, rationale, scope, duration, compensating controls, approval, and retirement plan. For instance, a legacy system unable to split databases yet may receive conditional risk acceptance if compensating controls are verified. Exceptions never convert a failing boundary into effective and never waive mandatory obligations.

## 18. RACI and Responsibilities

| Role | Responsibility | Limitation |
| --- | --- | --- |
| **Security architect** | Define trust boundaries, threats, design, and security requirements | Does not independently prove runtime |
| **Application owner** | Enforce tenant/resource authorization and data isolation | Never assume network/platform already protects |
| **Platform/SRE owner** | Manage networks, clusters, runtimes, quotas, and control planes | Does not replace app business logic |
| **Identity/IAM owner** | Workload/user identities, roles, tokens, and trust policies | Does not replace object-level authorization |
| **Database/data owner** | Schemas/RLS, backup/restore, data scope, and access | Coordinates context with app owner |
| **Engineering** | Implement, test, fix, and supply evidence | Merging code does not close findings |
| **Risk owner** | Decide residual risk/exceptions within authority | Does not replace technical validation |
| **Assurance/auditor** | Review evidence, scope, independence, and conclusions | Not responsible for fixing controls directly |
| **Incident response** | Containment, investigation, and evidence preservation | Operates per assigned process and authority |

Illustrative RACI:

| Activity | Security architect | App owner | Platform/SRE | IAM/DB owner | Risk owner | Assurance |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Threat model and boundary design | **A/R** | C | C | C | C | C |
| Tenant authorization | C | **A/R** | I | C | I | C |
| Network/container isolation | C | C | **A/R** | C | I | C |
| Identity and database policies | C | C | C | **A/R** | I | C |
| Remediate application gaps | C | **A/R** | C | C | I | C |
| Accept residual risk | C | C | C | C | **A/R** | I |
| Independent assessment | C | C | C | C | I | **A/R** |

Adapt to real organizational structures and separation-of-duties requirements.

## 19. Sample Isolation Assurance Record

The following YAML is synthetic sample data, not evidence of a real system:

~~~yaml
assessment_id: "ISOLATION-ASSURANCE-DEMO-007"
control_id: "CTRL-TENANT-ISOLATION-01"
title: "Orders API tenant isolation"
service: "orders-api"
control_owner: "Orders API Technical Owner"
platform_owner: "Platform Engineering"
risk_owner: "Product Risk Owner"
policy_ref: "POL-MULTI-TENANT-ACCESS"
standard_ref:
  id: "STD-ISOLATION-BOUNDARIES"
  version: "demo-1.0"
scope:
  environment: "integration"
  build: "demo-build-not-verified"
  components:
    - "api"
    - "database"
    - "cache"
    - "event-worker"
security_claims:
  - "Tenant A cannot read or modify tenant B resources"
  - "Client supplied tenant identifiers cannot expand authority"
  - "Async workers preserve verified tenant context"
  - "Shared cache and search do not cross tenant boundaries"
evidence_plan:
  - "Cross-tenant positive and negative API tests"
  - "Repository and database policy review"
  - "Cache key and invalidation tests"
  - "Async event binding and replay tests"
  - "Network and runtime policy validation"
design_review: "PENDING"
implementation_review: "NOT_VERIFIED"
operating_review: "NOT_VERIFIED"
evidence_refs: []
assessment_conclusion: "INSUFFICIENT_EVIDENCE"
confidence: "LOW"
findings: []
next_action: "Execute cross-tenant and bypass test suite"
exception:
  approved: false
  approver: null
~~~

Real records require build IDs, timestamps, reviewers, test runs, populations, results, runtime evidence, limitations, and risk decisions. Keep real tenant data out of YAML when protected references suffice.

## 20. Common Pitfalls

### 20.1. Trusting tenant IDs from clients

Clients modify headers/paths to reach other tenants.

**Fix:** derive tenant context from trusted principals, verify membership, and enforce object-level authorization.

### 20.2. Checking only in the controller

Workers, scheduled jobs, or internal APIs can bypass controllers.

**Fix:** enforce authorization at appropriate service/data boundaries and test every entry point.

### 20.3. Equating containers with VMs

Containers commonly share the host kernel and may receive broad capabilities or host mounts.

**Fix:** harden containers, sandbox per threat model, and separate VMs/nodes when risk requires.

### 20.4. Treating internal subnets as trusted

Lateral movement occurs across workloads on the same network.

**Fix:** default-deny, identity-aware service access, and allowlists.

### 20.5. Thinking enabling RLS is enough

Superuser/bypass roles, wrong session contexts, or connection pools can defeat RLS.

**Fix:** inspect live DB roles, transaction context, pool reuse, and negative tests.

### 20.6. Keying caches only by object ID

Responses for tenant A can leak to tenant B.

**Fix:** include tenant/permission context in cache keys and invalidation.

### 20.7. Losing tenant context in async flows

Messages lack tenant binding or workers run with overly broad service accounts.

**Fix:** explicit verified context, event integrity, consumer authorization, and auditing.

### 20.8. Treating namespaces as absolute boundaries

Cluster admins or missing policies can cross namespaces.

**Fix:** RBAC, network policies, admission, service accounts, secrets, and node controls.

### 20.9. Isolating the data plane while ignoring the control plane

Tenant admins may modify shared IAM, policies, or pipelines.

**Fix:** separate administrative privileges and APIs with audits and approvals.

### 20.10. Ignoring noisy neighbors

One tenant can disrupt availability across the platform.

**Fix:** quotas, rate limits, backpressure, pool partitioning, and load tests.

### 20.11. Treating architecture diagrams as runtime proof

Manifests and diagrams do not prove rules are enforced.

**Fix:** runtime connectivity tests, audits, drift monitoring, and negative tests.

### 20.12. Ignoring restores and downstream copies

Backups, search indexes, analytics, and event replays can resurrect or cross-expose tenant data.

**Fix:** test tenant-scoped restores, rebuilds, replays, and reconciliation.

## 21. Isolation Boundary Design and Evaluation Checklist

- [ ] Assets, tenants, principals, workloads, and trust boundaries are identified.
- [ ] DFDs/architecture views and data/control plane separation exist.
- [ ] Threat model covers spoofing, tampering, disclosure, DoS, and privilege escalation.
- [ ] Tenant context comes from verified identities.
- [ ] Clients cannot expand authority via headers, paths, or bodies.
- [ ] Every endpoint/object operation enforces object-level authorization.
- [ ] Database queries and RLS/schema/database boundaries are tested.
- [ ] Connection pools do not leak tenant context across requests.
- [ ] Cache keys and invalidation preserve tenant/permission scope.
- [ ] Search/vector/analytics filters are enforced server-side.
- [ ] Events/workers preserve tenant context and reauthorize when required.
- [ ] Service identities are dedicated and least-privileged.
- [ ] Network ingress/egress enforce default-deny per platform capabilities.
- [ ] Metadata endpoints, SSRF, and egress are controlled.
- [ ] Containers/VMs/plugins have appropriate isolation and runtime hardening.
- [ ] Kubernetes RBAC, NetworkPolicy, admission, quotas, and secret mounts are reviewed.
- [ ] Control planes, admin APIs, CI/CD, and production credentials are separated.
- [ ] Shared resources have quotas/fairness and noisy-neighbor monitoring.
- [ ] Backups/restores/replays preserve tenant isolation.
- [ ] Positive, negative, boundary, bypass, race, and failure-mode tests exist.
- [ ] Evidence links to policies, configs, builds, environments, test runs, and reviewers.
- [ ] Audits log actor, tenant, action, resource, and correlation without excessive data exposure.
- [ ] Findings carry owners, deadlines, risk treatments, and retests.
- [ ] Exceptions carry scope, approvers, expiry, and compensating controls.
- [ ] Conclusions explicitly state coverage, confidence, limitations, and residual risk.
- [ ] Review triggers fire when changing tenant models, data stores, caches, queues, networks, or identities.

Checklists organize effort; ticking boxes does not replace testing against actual systems and configurations.

## 22. Self-Check Questions

1. How does an isolation boundary differ from a trust boundary and network segmentation?
2. Why can an API with authentication still expose another tenant’s data?
3. Why can a client-sent tenant ID never serve as proof of authorization?
4. Distinguish shared logical isolation, database per tenant, and dedicated workloads.
5. How does a service account able to read all tenants create a confused deputy?
6. Why can a cache keyed only by object ID cause cross-tenant data leaks?
7. In what scenarios can RLS be bypassed or misapplied?
8. How can connection-pool reuse leak tenant context?
9. Which metadata and checks do async workers need to preserve isolation?
10. How do containers differ from VMs regarding kernel boundaries and threat models?
11. Which controls must pair with Kubernetes namespaces?
12. Is mTLS enough to allow every service to call every API? Why?
13. Does network default-deny replace object-level authorization?
14. How do the control plane and data plane differ in security impact?
15. Is one tenant exhausting shared resources a confidentiality or availability isolation failure?
16. What must search/vector/RAG check to avoid cross-tenant retrieval?
17. Why are prompt instructions not an isolation boundary?
18. Does a 403 in a negative test suffice to prove isolation? What else must be checked?
19. What evidence proves a `NetworkPolicy` is enforced at runtime?
20. When should dedicated infrastructure be chosen over logical isolation?
21. After fixing a BOLA bug, which bypass paths require retesting?
22. How do you prove an isolation exception does not widen blast radius beyond its expiry?

## 23. Summary

An **isolation boundary** constrains how identities, tenants, workloads, and data zones interact with resources outside their permitted scope. Effective design requires identifying trust boundaries, threats, and blast radius; combining **identity, object-level authorization, data isolation, cache/async context, network segmentation, process/container/VM hardening, control-plane separation, and resource quotas**. No single layer—such as separate subnets, containers, namespaces, or RLS—guarantees end-to-end isolation on its own. In **SECURITY_SECURITY_ASSURANCE**, every boundary must connect **security claims, tests for allowed and denied paths, bypass/failure checks, runtime evidence, findings, and retests**. Conclusions must explicitly define the evaluated system, tenants, workloads, environment, and period, alongside unverified paths and residual risks. Whenever architectures, tenant models, service identities, or data flows evolve, isolation assurance must be reassessed as well.
