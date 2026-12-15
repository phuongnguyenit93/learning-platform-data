# Tenant boundary

A SaaS platform typically serves multiple organizations on the same system. Employees of Company A may share the application with employees of Company B; both organizations may call the same API, run on one server cluster, and store data in the same database. Shared deployment saves costs and simplifies operations, yet imposes a critical security requirement: each organization must only see and act upon resources within its authorized scope.

A **tenant boundary** is the logical or technical boundary defining the scope of resources, data, configurations, and actions that a tenant is permitted to access in a multi-tenant system. A tenant may represent an enterprise customer, organization, workspace, account, project, or another isolation unit depending on the product model. This boundary must be enforced consistently across applications, APIs, identities, storage, background processing, infrastructure, and operational tools.

The goal is to prevent one tenant from reading, modifying, deleting, inferring, or taking control over another tenant's resources, while also preventing one tenant's operational privileges from spilling into platform-wide administrative scope. A well-designed tenant boundary helps teams clearly define testing scope, control placement, and paths that could leak data between customers.

## 1. What are tenants and tenant boundaries?

A tenant is a unit of management and isolation within a product. Across systems, a tenant may be called an organization, account, workspace, customer, or project. The label matters less than the question: which unit requires data, configuration, and access privileges isolated from other units?

For example, an HR management platform might organize data as follows:

- Company A is Tenant A, with its own users, departments, employee records, and policies.
- Company B is Tenant B, with its own users and data.
- A consultant may be invited into both A and B under different roles.
- Employees of A must not view records, reports, or files of B merely because both companies share the platform.

A user does not necessarily belong to only one tenant. User identity answers "who is performing the action?", while tenant context answers "within which organization's scope is that person acting?". Effective permissions must consider both factors along with role and specific resource.

| Concept | Question to answer | Example |
|---|---|---|
| User identity | Who is logged in? | User with identifier user-42 |
| Tenant identity | Which tenant is the user operating in? | tenant-A |
| Membership | Is the user a member of that tenant? | user-42 is a member of Tenant A |
| Role / permission | What is the user allowed to do in that tenant? | Accountant role may view invoices |
| Resource ownership | Which tenant owns the resource? | invoice-9 belongs to Tenant A |
| Tenant boundary | What access scope does the system guarantee? | Tenant A cannot read Tenant B's invoices |

A tenant ID is not a secret and cannot by itself prove access rights. Knowing or guessing another tenant's ID must never alter authorization decisions.

## 2. Distinguishing tenant boundaries from other boundaries

Tenant boundaries frequently intersect with other security boundaries, yet are not synonymous with them:

- **Authentication boundary:** verifies the identity of a user or workload. Successful login proves identity only; it does not prove the actor has access to all tenants or all resources.
- **Authorization boundary:** determines which actions an identity may perform on which resources. The tenant boundary is a key scope that authorization decisions must protect.
- **Trust boundary:** where data, identities, or permissions cross a zone with a different trust level. An API gateway, internal service, or queue can act as a trust boundary while processing multiple tenants.
- **Network boundary:** segments connectivity between networks or workloads. Two tenants may share a network yet still require isolation at the application and data layers; conversely, separate networks do not replace in-application authorization checks.
- **Administrative boundary:** restricts privileges of administrators, support staff, and operational systems. Platform administrative privileges can be broader than tenant privileges and must be controlled separately.

You cannot conclude tenants are isolated merely because each customer has a login account, a schema, or a subnet. Inspect the entire path from identity to resource, including shared components and background processes.

## 3. Tenant isolation models

There are multiple ways to implement tenant boundaries. Each carries different isolation strength, cost, scalability, and operational complexity. A real system may use different models at different layers.

### 3.1. Tenant-isolated (silo)

Each tenant has a dedicated set of resources, such as a separate database, application cluster, cloud account, or deployment environment.

**Pros:** cross-tenant blast radius can be smaller; configuration, encryption, storage, and recovery policies can be customized per customer; proving isolation at certain layers is simpler.

**Trade-offs:** higher infrastructure and operational costs; requires automating provisioning, updates, monitoring, and decommissioning; control plane bugs can still misallocate resources or permissions across tenants.

### 3.2. Shared resources (pool)

Multiple tenants share applications, server clusters, or databases. Data is distinguished using a tenant ID, partition key, row-level access policies, or equivalent mechanisms.

**Pros:** efficient resource utilization, uniform rollout of new versions, and easy scaling of tenant count.

**Trade-offs:** every query, cache, background job, and interface must preserve the correct tenant context; a single filtering or authorization bug can affect many customers. Isolation depends heavily on consistent multi-layer controls.

### 3.3. Hybrid model (bridge)

Some components are shared while others are dedicated. For instance, applications and APIs are shared while customers with stricter requirements receive dedicated databases or encryption keys. A tenant may share the control plane while having a dedicated data-processing environment.

Hybrid models balance cost and isolation requirements. However, precisely identify which components are shared versus dedicated, and how data and permissions cross that boundary. Giving a tenant dedicated storage does not ensure caches, logs, backups, or support services are also isolated.

### 3.4. Choosing a model per layer

| System layer | Applicable isolation approach | Points to verify |
|---|---|---|
| Application | Tenant context and authorization checks on every operation | No code branch bypasses tenant checks |
| Database | Dedicated database/schema, or tenant key and row-level security | Queries, joins, stored procedures, and background jobs maintain scope |
| Object storage | Dedicated buckets, or tenant prefixes and policies | Cannot read another tenant's objects via URL or shared permissions |
| Cache | Namespace or cache key including tenant context | No sharing of cached results between two tenants |
| Search / analytics | Index, partition, or tenant filter | Search, autocomplete, aggregations, and exports do not mix data |
| Compute | Dedicated workloads or namespaces when needed | Secrets, service accounts, and runtime resources match the tenant |
| Network | Segmentation, private endpoints, and connection policies | Services accept calls only from authorized sources |
| Control plane | Scoped provisioning and administrative authorization | Tenants cannot select another tenant's resources |

Model selection must reflect data sensitivity, contractual obligations, legal requirements, required assurance, operability, and cost. No single deployment pattern fits every product.

## 4. Establishing tenant context reliably

Tenant context indicates which tenant a request or task is operating within. If this context is missing, altered, or misused, downstream control layers can make incorrect decisions.

A secure handling flow typically includes these steps:

1. Authenticate the user or workload to establish identity.
2. Receive the tenant the user intends to act within, such as from an active workspace selection in the UI or a route containing a tenant slug.
3. Verify whether that identity holds active membership in the selected tenant.
4. Determine the identity's roles and permissions within that exact tenant.
5. Construct a verified tenant context and attach it to the request.
6. Propagate the context explicitly to downstream services, queries, background jobs, and dependent components.
7. Reject the request if the tenant or required permissions cannot be verified.

Client-supplied tenant information is merely a scope-selection input. It is not proof of membership or authorization. The backend must verify that selection against authenticated identity and authoritative data sources.

For example, a user may pass `tenant_id=tenant-B` in a query string. The server must accept this scope only if the user holds valid membership and appropriate permissions in Tenant B. Otherwise, the request must be denied or return results that do not disclose resources of other tenants per API policy.

### 4.1. Users belonging to multiple tenants

When a user holds permissions in multiple tenants, switching tenants must be an explicit action. The system must verify membership each time a context is created or refreshed; never assume permissions in Tenant A automatically apply to Tenant B.

If a token or session encodes the active tenant, ensure the value is issued from a trusted flow, carries an appropriate expiration, and is re-checked when permissions or membership change. When a user is removed from a tenant, the system needs mechanisms to revoke or invalidate related sessions and tasks according to risk level.

### 4.2. Preserving context across services

In multi-service architectures, tenant context can traverse API gateways, backends, queues, workers, storage services, and analytics systems. Each handoff is an opportunity to lose or mix up context.

Pass tenant context in a well-typed structure created from a verified source and modifiable only by authorized components. Avoid reading arbitrary headers and trusting them end-to-end. Receiving services must verify the caller, context integrity, and corresponding resource permissions.

## 5. Layers where the tenant boundary must be enforced

Tenant boundaries must be protected wherever data or permissions can cross. UI checks alone are insufficient because clients can call APIs directly, supply different IDs, or bypass display components.

### 5.1. Applications and APIs

Every resource operation must simultaneously verify:

- Authenticated identity.
- Membership and tenant status.
- Identity's permissions within that tenant.
- Target resource actually belongs to that tenant.
- Action permitted in the resource's current state.

For instance, `GET /invoices/{id}` must not simply look up an invoice by ID and return it. It must obtain the verified tenant context, restrict the query to invoices belonging to that tenant, and verify the user is authorized to view invoices.

This control must apply to reading, creating, updating, deleting, listing, counting, searching, downloading, sharing, and bulk operations. Secondary endpoints like previews, reports, autocomplete, or exports must follow the exact same rules.

### 5.2. Databases

In shared models, data tables typically require a tenant key. Queries must constrain the tenant directly at data retrieval; do not rely on filtering results after reading multi-tenant data.

Illustrative SQL example:

~~~sql
SELECT invoice_id, total, created_at
FROM invoices
WHERE tenant_id = :verified_tenant_id
  AND invoice_id = :invoice_id;
~~~

`verified_tenant_id` must originate from the backend's verified tenant context, never assigned directly from an unverified client-supplied value.

Additional controls may include:

- Row-level security (RLS) so the database enforces tenant predicates.
- Composite foreign keys and constraints pairing tenant ID with resource ID to prevent cross-tenant references.
- Least-privilege database accounts, scoped per service or tenant when architecture allows.
- Inspecting joins, views, stored procedures, triggers, migrations, reports, and maintenance tasks.
- Ensuring connection pools do not retain session variables or prior request context across reuse.

RLS is a useful defense-in-depth layer when configured properly. Table ownership, roles able to bypass policies, administrative connections, and migration paths must be evaluated separately.

### 5.3. Files and object storage

Uploaded files, invoices, images, backups, and exported documents also fall within tenant scope. Dedicated buckets or tenant-based prefix conventions can be used, combined with storage policies and application-layer authorization checks.

Signed URLs or file download links must be generated only after verifying authorization on the specific object. Restrict lifetime, HTTP method, and usage scope; do not treat unguessable URLs as an authorization mechanism. Filenames, metadata, thumbnails, and previews can also leak information if stored or served over shared paths.

### 5.4. Cache, search, and analytics

Caches can return wrong data if keys rely solely on resource ID or URL without tenant context. For example, a cached invoice result for Tenant A can be served to a Tenant B request if both tenants share the same path or cache key.

Search indexes, autocomplete, suggestions, dashboards, reports, and analytics stores must maintain tenant scope on both write and read paths. Tenant filters living only in the UI can be bypassed via direct API calls or queries. Multi-tenant aggregation jobs require clear authorization and purpose.

### 5.5. Queues and background jobs

A request may enqueue a job for later worker processing. If the job carries only a resource ID without verified tenant context, the worker may look up the wrong resource or run under broad service account permissions.

Messages and jobs should carry the tenant identifier, resource identifier, and details needed to re-verify authorization or validity during processing. Workers must verify the tenant-resource relationship rather than trusting a tenant ID sent by an untrusted producer. Preserve context across retries, dead-letter queues, scheduled jobs, and batch flows.

### 5.6. Integrations, webhooks, and external services

Every integration must be bound to its owning tenant, permission scope, secrets, and appropriate receiving endpoints. Inbound webhooks must verify origin and signature, then map events to the correct tenant using trusted configuration. Do not pick a tenant solely based on an unverified field inside the payload.

When sending data to partners, verify which tenant authorized the integration, which data is shared, and which destination is permitted. One tenant's secret must never allow reading data or calling APIs on behalf of another tenant.

### 5.7. Control plane and operational tools

The control plane manages tenant creation, configuration, plans, resources, encryption keys, and account lifecycles. Because this layer carries high privileges, authorization bugs here can impact many tenants at once.

Separate platform administrative roles from tenant administrative roles. Actions such as customer support, data access, impersonation, account recovery, or data export require appropriate approvals and audit trails. Internal tools, operational scripts, and support accounts must also adhere to tenant boundaries.

## 6. Common cross-tenant leakage paths

Certain bugs recur in multi-tenant systems:

| Origin point | Design or implementation flaw | Potential consequence |
|---|---|---|
| Resource read API | Lookup by ID without verifying owning tenant | Reading another tenant's data |
| Update/delete API | UI-only permission checks missing backend enforcement | Modifying or deleting out-of-scope resources |
| DB queries | Missing tenant predicate in a query branch or join | Mixed data across tenants |
| Cache | Cache key omits tenant | Serving wrong cached content |
| Object storage | Overly broad policies or file download URLs | Accessing another tenant's files |
| Background jobs | Worker uses broad service account and skips tenant verification | Misprocessing or exporting data across tenants |
| Search/report | Tenant filter skipped in secondary endpoints | Leakage through search results or reports |
| Tenant switching | Session retains old tenant or accepts unverified new tenant | Acting within the wrong privilege scope |
| Operations support | Support staff hold uncontrolled broad access | Accessing data beyond support purpose |
| Backups/exports | Combined files lack tenant separation or reside in shared locations | Bulk data leakage |

### Example: cross-tenant object access flaw

Suppose a user in Tenant A calls an API to view an invoice by ID. The application authenticates the user but queries only by `invoice_id`. If Tenant B's invoice ID leaks via email, logs, or a link, User A can read that invoice.

The issue is not whether IDs are predictable. The flaw is failing to bind the resource to the verified tenant context. The fix is enforcing object-level authorization server-side and scoping queries by tenant; using random IDs only reduces guessing risk and never replaces authorization.

### Example: cache leakage

Two tenants call the same reporting endpoint with identical time parameters. If the cache key contains only URL and parameters, Tenant B's request may receive the output generated for Tenant A. Include tenant scope in cache keys or separate namespaces, and verify authorization before serving cached data. This rule applies equally to CDNs, gateway caches, and per-service caches.

## 7. Diagram of tenant context and control layers

The following diagram illustrates how tenant context is verified and passed across processing layers. Downstream services must still re-enforce scope appropriate to their responsibilities.

~~~mermaid
flowchart TD
  user["User"] --> auth["Identity authentication"]
  auth --> select["Select tenant"]
  select --> membership{"Verify membership and permissions"}
  membership -->|Invalid| deny["Deny request"]
  membership -->|Valid| context["Verified tenant context"]
  context --> api["API / business service"]
  api --> authz["Resource-level authorization check"]
  authz --> db["Tenant-scoped DB"]
  authz --> storage["Policy-enforced object storage"]
  authz --> cache["Tenant-namespaced cache / search"]
  api --> queue["Job / event carrying tenant context"]
  queue --> worker["Worker re-verifies tenant-resource"]
  worker --> db
~~~

Tenant context must retain its meaning across services, yet each component must still check access conditions within its responsibility. An upstream service validating the tenant does not permit downstream services to skip verifying caller origin or resource permissions.

## 8. Principles for tenant boundary design

When designing or reviewing a multi-tenant system, apply the following principles:

1. **Deny by default:** if tenant context is missing, invalid, or authorization cannot be determined, the request must not proceed.
2. **Server-side tenant scope:** tenant is verified from identity and membership; never trust client-declared tenant IDs.
3. **Object-level authorization:** authentication and membership are not enough; verify the target resource belongs to the tenant and the action is permitted.
4. **Preserve tenant context end-to-end:** enforce consistently across requests, queries, caches, events, jobs, exports, and integrations.
5. **Least privilege:** service accounts, support staff, and administrators hold only required privileges for required durations.
6. **Defense in depth:** combine checks across application, database, storage, infrastructure, and operational processes.
7. **Constrain data relationships:** design keys, relations, and policies so unintended cross-tenant links are hard to create.
8. **Controlled audit trails:** logs should identify tenant context and actor without writing secrets or sensitive data.
9. **Treat tenant changes as security changes:** tenant creation, data migration, membership changes, merges, or deletion all require governed workflows.
10. **Continuous isolation testing:** verify direct, asynchronous, and operational paths whenever architecture or permissions change.

## 9. Verifying the tenant boundary

Testing must demonstrate that Tenant A cannot perform out-of-scope actions on Tenant B's resources, even when the tester knows resource IDs or calls APIs directly.

### 9.1. Preparing test datasets

Create at least two independent tenants, each with clearly distinguishable users, roles, and resources. For example:

- Tenant A has user A1 with a read-only role and user A2 with tenant admin rights.
- Tenant B has user B1 with equivalent roles.
- Each tenant has profiles, invoices, files, reports, and several resources with known IDs in the test environment.
- Include one user belonging to both tenants to test tenant switching.

Do not use real customer data for testing without appropriate approval and safeguards.

### 9.2. Testing via an action matrix

| Scenario | Expected outcome |
|---|---|
| User A reads an authorized A resource | Allowed |
| User A reads a B resource | Denied or existence not disclosed per policy |
| User A modifies/deletes a B resource | Denied |
| User A lists, searches, or exports B data | Returns no B data |
| User A calls secondary endpoints with B's ID | Tenant check still applies |
| Non-member user selects that tenant | Denied |
| User belonging to both A and B switches tenants | Uses only verified permissions of active tenant |
| Membership revoked | Access invalidated per revocation policy |
| Worker processes job with tenant-resource mismatch | Rejected or routed to controlled error handling |
| Cache holds A data; User B calls same endpoint | Does not receive A data |

### 9.3. Testing paths outside synchronous requests

Beyond CRUD APIs, test:

- Search, autocomplete, reports, dashboards, and bulk exports.
- Uploads, downloads, thumbnails, previews, and signed URLs.
- Application, gateway, CDN, and data-service caches.
- Queues, retries, dead-letter queues, scheduled jobs, and workers.
- Inbound/outbound webhooks and partner integrations.
- Backups, restores, data migrations, analytics, and support tools.
- Tenant creation, suspension, merging, ownership transfer, and deletion flows.
- Sessions, tokens, tenant switching, and membership changes during active sessions.

### 9.4. Testing errors and concurrency scenarios

Test cases where context is missing, malformed, expired, or inconsistent across services. Test concurrent requests from two tenants, connection pool reuse, warm/cold caches, and retries after failures. Bugs that surface only when reusing state can cause leaks even when single-request tests pass.

Results should record source tenant, target tenant, identity, action, resource, control layer, expected result, and actual result. When discovering a violation, retain minimum necessary evidence and avoid copying another tenant's sensitive data into reports.

## 10. Tenant lifecycle and scope changes

The tenant boundary must be maintained across the entire lifecycle:

- **Tenant creation:** issue unique identifiers, resources, configurations, keys, and default roles; verify no accidental reuse of another tenant's resources.
- **Inviting and revoking members:** verify inviter permissions, constrain roles, validate invitations, and invalidate access when membership ends.
- **Transferring tenant or ownership:** verify authority, update data associations, and record change history.
- **Merging or splitting tenants:** identify which data, resources, identities, integrations, and keys transfer; verify no unintended data mixing.
- **Suspending a tenant:** determine which logins, APIs, background tasks, and integrations must halt; prevent old jobs from continuing data access.
- **Deleting a tenant:** apply retention policies, delete data, backups, analytics copies, and secrets; verify deletion completes as required.

Any change capable of expanding or narrowing access scope requires an owner, appropriate approval, audit trail, and rollback plan. When tenant boundaries change, update asset maps, data flows, and testing scope.

## 11. Monitoring and incident handling

Logs and alerts help detect cross-tenant access or misconfigurations. A useful security event typically records actor, tenant context, action, resource type, allow/deny outcome, call source, and timestamp. Limit logging of data payloads, tokens, or secrets; log read access must also be controlled.

Signals to watch include:

- An identity repeatedly requesting resources belonging to other tenants.
- High volume of denials due to tenant mismatch.
- A service account accessing multiple tenants outside normal behavioral patterns.
- Anomalous changes to memberships, roles, policies, or storage configurations.
- Unusually large exports, queries, or file downloads.
- Workers processing jobs whose tenant context mismatches the resource.

When suspecting a tenant boundary breach, responders must identify affected tenants, data types, timeframe, identities, and involved components; restrict access paths; revoke related tokens or permissions; preserve evidence; evaluate copies, caches, exports, and logs; then remediate root cause and retest all similar paths.

## 12. Review checklist

Before putting a multi-tenant feature into operation, check:

- [ ] Tenant is clearly defined and has an owner.
- [ ] Tenant context is created only after verifying identity and membership.
- [ ] Users belonging to multiple tenants have an explicit tenant-switching flow.
- [ ] Every resource operation checks tenant ownership and authorization.
- [ ] DB queries, joins, RLS, connection pools, and maintenance tasks maintain tenant scope.
- [ ] Caches, search, analytics, object storage, and exports are isolated.
- [ ] Queues, workers, retries, and webhooks carry trusted context and re-verify.
- [ ] Control plane, support tools, and service accounts enforce least privilege.
- [ ] Logs, backups, restores, and tenant deletion workflows follow scope rules.
- [ ] Cross-tenant testing covers read, write, delete, search, export, and async flows.
- [ ] Architecture or membership changes trigger review and attack surface map updates.

## 13. Self-check

1. Why is a client-submitted tenant ID insufficient to prove a user has permissions in that tenant?
2. Which control layers can enforce a tenant boundary in a system sharing a database?
3. Why must cache keys and background jobs preserve tenant context?
4. How must permissions be verified when an employee belonging to two tenants switches from Tenant A to Tenant B?
5. Besides CRUD APIs, which components can leak data between tenants?

The tenant boundary is a cross-cutting architectural property. It starts with identifying tenant and membership, is enforced in every access decision, continues through storage, caching, background processing, and operations, and is verified via cross-tenant testing and change monitoring. When every layer preserves proper scope, a bug or privilege in one tenant is far less likely to spill into another tenant's data and resources.
