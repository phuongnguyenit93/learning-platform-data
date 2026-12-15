# Tenant data boundary

## 1. What is a tenant data boundary?

In a multi-tenant system, multiple organizations share the same service without thereby gaining permission to access one another's data. A **tenant data boundary** is the boundary that defines which data belongs to which tenant and which principals may perform which actions on that data.

This boundary covers reading, creating, editing, deleting, searching, exporting, and background job processing alike. It must be upheld across every component that data passes through, not solely in a user-facing screen or a single database table.

For example, a contract management application serves two organizations:

- Tenant An Phu has internal contract `contract-101`.
- Tenant Binh Minh may also have a contract with internal ID `contract-101`.

A member of An Phu must not be able to read Binh Minh's contract simply by swapping a URL parameter. Even if contract IDs are generated globally uniquely, knowing an ID never creates access rights.

For tenant-private data without special sharing mechanisms, an access condition can be stated as:

```text
Allow access when all hold:
  - Principal and tenant context are verified.
  - Principal has a valid access relationship with the tenant.
  - Resource belongs to that tenant.
  - Action is permitted by policy within the tenant.
  - Additional resource and session conditions are satisfied.
```

After this lesson, you should be able to spot where tenant context is easily lost, distinguish business permissions from data isolation, and design end-to-end checks for access flows.

## 2. What does a tenant boundary add to authentication and authorization?

Authentication answers who the principal is. Authorization answers what the principal may do with a resource. The tenant boundary is an essential part of authorization decisions in multi-tenant systems: permissions must be evaluated within the exact organizational scope.

| Check | Question to answer | Insufficient example if checked in isolation |
|---|---|---|
| Authentication | Who is sending the request? | Lan logged in validly yet requests another organization's contract |
| Membership | With which tenants does Lan hold a valid relationship? | Lan belongs to An Phu, yet permissions at An Phu are suspended |
| Resource tenant ownership | Which tenant owns the data? | Contract belongs to Binh Minh even though the URL states An Phu |
| Permission | Which actions may Lan take in the tenant? | Lan has view rights but lacks export rights |
| Additional conditions | Does the operation satisfy current policy? | Sensitive exports require step-up authentication or approval |

Permission `contract.read` should never be interpreted as permission to read every contract across the platform. A meaningful decision binds that permission to a specific tenant and resource.

One person can simultaneously be an administrator at An Phu and a viewer at Binh Minh. Upon switching to Binh Minh, the system must apply Binh Minh's permissions. Never collapse all roles across tenants into a single global permission set.

Similarly, a tenant administrator holds administrative permissions only within their scope. Authority to manage members does not implicitly permit reading all business data, and certainly does not permit accessing other tenants.

## 3. Establishing a trustworthy tenant context

Tenant context is the tenant environment the system uses to make decisions and execute operations. It typically includes a canonical tenant identifier, the acting principal, membership relationship, and relevant permission bounds or credentials.

Clients can propose a tenant via paths, subdomains, or headers. However, that data is merely input. The server must resolve and cross-check it against authentication proof and access policy.

A typical processing sequence:

1. Verify the principal's credential or session.
2. Resolve the requested tenant to the system's canonical tenant.
3. If the credential is bound to a single tenant, verify the requested tenant matches that constraint.
4. Verify a valid membership or grant for the principal in the target tenant.
5. Determine the principal's permissions in the target tenant and verify relevant status.
6. Construct a server-side tenant context to propagate through subsequent processing calls.

In token-based systems, a `tenant_id` claim may participate in decisions only after the token passes system authentication checks and its issuer is trusted for that semantics. Reading an unverified token payload and using its `tenant_id` as a query scope is insufficient.

If multiple authentication sources can emit identical `subject` values, identity mapping also requires issuer context. Never merge users across two sources or two tenants solely because they share a display email.

### What if tenant context is absent?

For an operation that requires tenant scope, missing tenant context must result in denial or a controlled error. Never silently fall back to reading all data.

```text
Dangerous:
  empty tenantId → omit tenant_id filter from query

Appropriate for tenant-scoped operations:
  empty tenantId → abort processing before querying data
```

Platform operations that genuinely need multi-tenant access must use a separate authorized workflow. Never use an empty tenant or a magic client-supplied string to represent platform-wide authority.

## 4. Binding the tenant in the data model

### 4.1. Resources must have clear tenant ownership

For tenant-private data, every resource needs a clear way to identify its owning tenant. In shared databases, the common approach is storing `tenant_id` alongside the data. With separate databases, the tenant can be bound to a connection or storage location via controlled routing.

Illustrative SQL example for a shared-table model:

```sql
CREATE TABLE tenant_document (
    tenant_id   VARCHAR(64)  NOT NULL,
    document_id VARCHAR(64)  NOT NULL,
    title       VARCHAR(255) NOT NULL,
    PRIMARY KEY (tenant_id, document_id)
);

CREATE TABLE document_version (
    tenant_id   VARCHAR(64) NOT NULL,
    document_id VARCHAR(64) NOT NULL,
    version_no  INTEGER    NOT NULL,
    PRIMARY KEY (tenant_id, document_id, version_no),
    FOREIGN KEY (tenant_id, document_id)
        REFERENCES tenant_document (tenant_id, document_id)
);
```

The composite foreign key forces document versions to reference documents within the same tenant. It prevents an An Phu record from accidentally linking to a Binh Minh document when IDs are unique only per tenant.

Data constraints assist integrity, yet they do not replace authorization. A read query omitting the tenant condition can still return another tenant's data even when every foreign key is valid.

### 4.2. Reads and writes must both be constrained

A query by a single ID may fail to uphold the boundary needing protection:

```sql
-- Insufficient for tenant-scoped resources without other checks.
SELECT title
FROM tenant_document
WHERE document_id = :documentId;
```

A properly scoped query:

```sql
SELECT title
FROM tenant_document
WHERE tenant_id = :verifiedTenantId
  AND document_id = :documentId;
```

`verifiedTenantId` must originate from the verified tenant context. Using parameterized statements handles input values safely at the query syntax level, yet by itself does not prove the caller is authorized for the passed tenant.

The same principle applies to updates and deletes:

```sql
UPDATE tenant_document
SET title = :newTitle
WHERE tenant_id = :verifiedTenantId
  AND document_id = :documentId;
```

If no matching resource exists, the application must never drop the tenant filter to search platform-wide. Handle the outcome per the API contract while avoiding unnecessary existence disclosure of out-of-scope resources.

On creation, a resource's `tenant_id` should be assigned from server context rather than accepted verbatim from a client-submitted object. Fields like `tenant_id`, owner, or ACL scope must not be arbitrarily updatable through an endpoint meant to rename a title.

### 4.3. Joins, aggregations, and searches are still data access

An endpoint may filter the primary table by tenant yet err in joins or subqueries. When IDs are tenant-scoped, join conditions must also express the matching tenant:

```sql
SELECT d.document_id, v.version_no
FROM tenant_document d
JOIN document_version v
  ON v.tenant_id = d.tenant_id
 AND v.document_id = d.document_id
WHERE d.tenant_id = :verifiedTenantId;
```

Not only document contents require isolation. Total record counts, search suggestions, pagination results, "already exists" messages, and aggregate metrics can leak another tenant's information if not properly scoped.

## 5. Storage isolation models

A tenant data boundary is a requirement on permissions and data flows. It can be backed by various storage layouts.

| Model | Organization | What to control |
|---|---|---|
| Shared tables | Multiple tenants share tables; each row carries a tenant key | Query filtering, relational constraints, access policies, and application DB role rights |
| Separate schemas | Each tenant gets a dedicated schema inside the DBMS | Schema routing, connection privileges, and pooled connection state |
| Separate databases | Each tenant gets a dedicated database | Tenant-to-connection mapping, credentials, backups, and admin tools |
| Hybrid | Some tenants share resources while others are isolated | Preserve a uniform authorization contract and prevent falling back to the wrong store |

Separate databases do not complete isolation automatically. If a service picks Binh Minh's connection while serving an An Phu request, data still crosses boundaries. If all connections use one broadly privileged credential, routing bugs retain a wide blast radius.

In shared models, database row-level security policies—when used and configured properly—can add another control layer. Understand which accounts are subject to policies, which accounts can bypass them, and how tenant context is set and cleared across connection pools. Never assume enabling one toggle protects every read and write path.

Data encryption also does not replace authorization. If the application can decrypt and return data to the wrong user, data still leaks. Per-tenant keys only deliver intended protection when key usage rights and key routing are also bound to the tenant.

## 6. Maintaining the boundary through the entire processing flow

Data frequently traverses multiple components:

```text
User request
        ↓
Verified tenant context + authorization decision
        ↓
Business service
        ├── Database
        ├── Cache
        ├── Search index
        ├── Object storage
        └── Queue → Worker → File export
```

Every branch must preserve the right tenant and action bounds. One check at the API edge is inadequate if a downstream component looks up by ID while dropping tenant context.

### 6.1. Caches

A cache key with only `document-101` can collide when multiple tenants use that document ID. A key like `tenant-an-phu:document:101` expresses scope more clearly.

However, adding the tenant to the key is insufficient if cached contents depend on user permissions. Results for an administrator may contain fields a viewer cannot see. Cache designs must then account for representation variants, audience, and relevant permission or policy versions.

Before serving a cache hit, the system must still have an appropriate access decision. A cache is not an independent authorization source. Authorization decision caches also need expiration or invalidation aligned with permission revocation requirements.

### 6.2. Search indexes

Searches must be restricted by tenant before returning results. Not only main records, but total hit counts, facets, autocomplete, and suggestions must abide by the permitted data scope.

If a tenant filter is missing, the application must never treat it as a platform-wide query for a regular tenant user. If filtering relies on an indexed field, indexing pipelines must attach the right tenant from the start.

### 6.3. Object storage and file download paths

An object key with a tenant prefix aids organization, yet knowing a path grants no read rights. File download services must verify the caller may access that object or issue an appropriately bounded access mechanism.

When using signed download links, verify tenant and permissions before issuing the link, bind the link to the exact object, and choose an appropriate expiration. A link may remain usable until expiration depending on design; revoking a role in the app does not automatically invalidate all issued links if storage does not support it.

File uploads must also be assigned their tenant on the server side. Never let clients pick another tenant's path and overwrite files there. Ownership metadata and object location must stay consistent.

### 6.4. Queues and workers

Background jobs must carry the canonical tenant ID and necessary execution context. Yet a `tenantId` field inside a message confers no authority by itself: the system must control who may publish messages, which task types exist, and which scopes workers may process.

For jobs running on behalf of a user, define when the requester's permissions are re-checked. A job approved yesterday might execute after that user's permissions were revoked. For scheduled system jobs, permissions may belong to a workload identity assigned the task rather than the originating user.

Both models must be defined explicitly. Never blindly grant a worker broad credentials to process any tenant arbitrarily specified by a message. If workers reuse threads, connections, or context memory, prevent the previous job's tenant from leaking into the next job.

### 6.5. Logs, audits, and observability data

Audit logs should record the action's tenant for accountability, yet log reading must also be scoped. An An Phu tenant administrator must never discover Binh Minh audits via log filtering.

Avoid dumping tokens, credentials, or full business payloads into logs just for debugging convenience. Centralized logs can turn into a cross-tenant data store if they collect excessive content and allow broad read access.

For platform actions legitimately affecting multiple tenants, audits must capture the acting principal, affected scope, and reason rather than disguising them as requests from a tenant member.

## 7. Cross-tenant sharing and shared reference data

Data isolation does not mean every product forbids inter-organization collaboration. It means cross-tenant access requires an explicit authorization model.

For example, An Phu shares a specific contract with a collaborator from Binh Minh. The system must establish:

1. Which An Phu principal has authority to share that resource.
2. Who the receiving principal or organization is.
3. Which actions are granted, such as read-only access to one contract.
4. Whether the grant has an expiration and how it is revoked.
5. Which related data is excluded from expanding under that grant.

A grant to read one contract should not become permission to list all An Phu documents. A share link must also never allow altering the resource's owning tenant.

For common catalog data provided by the platform, classify it explicitly as platform-wide data with its own policy. Never use `tenant_id = null` as an ambiguous shortcut simultaneously meaning "shared data," "unknown tenant," and sometimes "skip checks."

Moving a resource from one tenant to another is also a distinct operation. It can affect permissions, child references, files, audits, and related credentials. Never permit transfers through an arbitrary update to `tenant_id`.

## 8. Scenario: exporting contracts via a background job

Lan belongs to An Phu and holds `contract.export` permission. Lan requests exporting contracts she is permitted to read. The task is queued and executes a few minutes later.

A controlled design flow may look like:

1. The API authenticates Lan, verifies An Phu membership, and checks export permission along with the requested contract scope.
2. The server creates an export record owned by An Phu, persisting the requester and approved data scope.
3. An authorized publisher emits the job ID; the worker fetches the tenant and parameters from the trusted record rather than accepting an arbitrary query or tenant supplied by the client.
4. At execution time, the worker applies runtime permission rules per product policy. In this example, the worker re-verifies Lan's membership and permissions.
5. The worker queries data within An Phu and Lan's exportable scope, then generates the file with metadata owned by the right tenant.
6. Status-checking and result-download APIs continue verifying caller permissions at access time.
7. Audit logs link the initial request, job, and output file for investigation.

Cases that must be handled cleanly:

| Scenario | Guaranteed outcome |
|---|---|
| Lan inserts a Binh Minh contract ID into the list | Never include Binh Minh data in the file |
| Lan's permissions are revoked before the worker runs | Worker handles per defined re-check policy; in this example, denies the export |
| Another An Phu user knows Lan's job ID | Can view or download only if authorized for the job and corresponding data |
| Lan switches the UI tab to Binh Minh | The An Phu job retains its verified tenant; never reads the current UI selection |
| Worker processes a Binh Minh job right after an An Phu job | Connections, caches, and context state never carry An Phu's tenant into the new job |
| File was generated, then requester's membership is removed | File download permission and issued access mechanisms follow actual revocation design |

This example demonstrates that an export file is itself a resource requiring a tenant boundary. Checking properly at request submission does not guarantee file generation and download steps stay automatically safe.

## 9. Operations and data lifecycle

When a tenant is suspended, the system must define how that status affects APIs, queued jobs, scheduled jobs, sessions, and file access. Blocking only the login page while letting workers continue exporting data may fail to uphold the suspension promised by the product.

Backups and restores must also preserve boundaries. A shared backup may contain multiple tenants; rights to download or restore backups therefore carry different blast radii than administering one tenant. Restoring An Phu's data must never overwrite Binh Minh's data or expose Binh Minh's data inside an An Phu-accessible environment.

When migrating a tenant between storage locations, govern tenant mapping, replica access permissions, read/write routing, and cutover timing. Temporary copies containing customer data remain within the scope requiring protection.

When deleting a tenant, examine every place data persists: object storage, search indexes, caches, export files, and operational copies. Retention or deletion of backups must be defined in the product's data policy; you cannot conclude every copy is gone solely from deleting rows in the primary database.

## 10. Testing the data boundary with adversarial cases

Effective testing proves both legitimate access and denied access. Create at least two independent tenants and principals with differing permissions, including a principal participating in both tenants.

| Test case | What to observe |
|---|---|
| An Phu member reads an authorized An Phu resource | Returns exact permitted data within scope |
| An Phu member swaps ID to a Binh Minh resource | Never returns content or executes unauthorized mutations |
| Both tenants use identical internal IDs | Data resolves by tenant; caches and joins never collide |
| One user is An Phu admin and Binh Minh viewer | Never exercises An Phu admin privileges when operating in Binh Minh |
| Batch list includes resources from both tenants | No unauthorized processing; all-or-nothing or partial behavior follows API contract |
| Tenant context is missing or malformed | Never falls back to an unrestricted tenant query |
| Pagination, count, or search suggestion APIs | Never leak metadata of another tenant |
| Cache holds data from another tenant or role | Never serves wrong content due to underscoped keys or representation variants |
| Job executes after membership revocation | Enforces exact runtime authorization policy |
| File download flow uses a known ID or link | Access permissions and actual expiration apply as designed |

For a batch containing unauthorized items, a product may choose to reject the entire request or process only valid items. Both behaviors must be clearly defined, avoiding silent partial mutations or leaking existence of out-of-scope data via detailed error messages.

Error messages and logs are also part of observability. Applications need sufficient evidence for investigation, yet client responses must not inadvertently become enumeration tools for other tenants' resources. Choosing an error code never substitutes for real authorization checks.

## 11. Misconceptions to avoid

**"Having `tenant_id` in the table means it's isolated."** That column only models ownership; the application and storage layers must actually enforce that relationship.

**"Random IDs mean nobody can guess them."** Unguessability is not authorization. IDs can appear in links, logs, or shared data.

**"Prepared statements already protect the data."** They do not decide whether the caller is permitted to use the passed tenant or resource.

**"Separate databases mean no more tenant checks needed."** Routing, credentials, and access rights must still be verified before using a connection.

**"Only public APIs need isolation."** Caches, workers, support tools, search, and exports can all create out-of-scope data access paths.

**"We checked permissions when creating the job, so downstream steps don't need policy."** Permissions can change; jobs and output files need an end-to-end authorization model.

**"Per-tenant encryption solves everything."** Selecting the right key and authorizing decryption still require binding to the tenant and legitimate actions.

## 12. Self-check questions

1. Why is a client-submitted tenant claim insufficient to become a trusted tenant context?
2. When documents and versions use tenant-local IDs, what must foreign keys and joins express?
3. Why can a tenant-scoped cache key still return overly privileged data to a viewer in the same tenant?
4. In an asynchronous export flow, at which points must permissions be evaluated?
5. How does a cross-tenant share grant for one document differ from omitting the tenant filter from all queries?

A tenant data boundary is upheld through consistent decisions about principal, tenant, resource, and action. Every component receiving data or acting on a user's behalf must preserve those limits—from the initial query to replicas, background tasks, and final outputs.
