# Tenant identifier: identifying a tenant and using it safely in authorization

A SaaS application serves multiple organizations on the same platform. Each organization has its own members, projects, invoices, and data. When An logs in to organization **T-ALPHA**, a request carrying **tenantId=T-ALPHA** looks completely normal. But if An changes `tenantId` to **T-BETA** in the URL, header, or JSON and the API still returns another organization's invoice, the system has turned an **identifier value** into **proof of access permission**. That is a foundational design flaw in tenant isolation.

A **tenant identifier** is a value used to **identify a specific tenant** in a multi-tenant system. It helps route requests, determine where data belongs, and correlate records, caches, jobs, and audit logs. **A tenant ID is not a secret, a token, or a permission.** To perform an action on a tenant resource, the system must still determine the authenticated subject, the permissions/assignments in the corresponding tenant, the requested action, which tenant the resource actually belongs to, and other security conditions.

This lesson belongs to the **Tenant isolation** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. It connects tenant identifiers to the **subject – action – resource – context** model, distinguishing authentication from authorization, practicing RBAC/ABAC, object-level permissions, server-side enforcement, policy management, auditing, and testing cross-tenant access.

## 1. Learning objectives

After this lesson, you will be able to:

1. Define tenant and tenant identifier, and distinguish a tenant ID from a user ID, organization slug, session, role, or token.
2. Explain why a tenant ID is an **identifier**, not proof that the caller has permission.
3. Distinguish **requested tenant**, **resolved tenant**, **authorized tenant context**, and **resource tenant**.
4. Design a flow to extract a tenant from a path, subdomain, token, header, or body without trusting unverified data.
5. Check tenant membership, scoped RBAC, ABAC, resource relationships, and policies before reading or writing.
6. Safely model **tenant_id** in tables, keys, unique constraints, foreign keys, JOINs, and queries.
7. Understand the limitations and complementary use of Row-Level Security (RLS), database roles, connection pools, and session context.
8. Protect list, search, cache, file, export, GraphQL, webhook, worker, job, and cross-tenant operations.
9. Test cases involving tampering with tenant ID, object ID, tenant slug, cache key, token, and data access paths.
10. Write audit logs with complete tenant context and handle permission changes, slug renames, and tenant suspension according to the fail-closed principle.

## 2. What are a tenant and a tenant identifier?

A **tenant** is a logical management and isolation space for a customer/organization in a multi-tenant system. A tenant can be a company subscribing to SaaS, a school, a clinic, or an independent group depending on the product model.

A **tenant identifier (tenant ID)** is the key that identifies a tenant. For example:

~~~text
Tenant:
  id: 11111111-1111-4111-8111-111111111111
  slug: alpha-company
  displayName: Alpha Company
  status: active
~~~

- **id**: A stable internal identifier, usually a UUID or another server-managed key.
- **slug**: A short name for URLs or UX; it can change, is normalized, and maps to `id`.
- **displayName**: A display name, unsuitable as a security key because it can collide or change.
- **status**: An operational/security attribute, such as `active`, `suspended`, `deleted`.

A tenant can have many users; a user can belong to many tenants. A tenant ID identifies the **organization entity**; it does not by itself prove the user belongs to that organization.

### 2.1. Four things easily confused

| Concept | Meaning | Example | Does it prove permission? |
|---|---|---|---|
| **Tenant ID** | Tenant identifier | T-ALPHA | **No** |
| **Tenant slug** | Friendly alias/path | alpha-company | **No** |
| **User/principal ID** | Caller identifier | U-17 | Identifies only; AuthN/AuthZ still required |
| **Tenant membership** | Relationship that caller belongs to tenant, with status | U-17 belongs to T-ALPHA | One factor in authorization, not sufficient for every action |
| **Role assignment** | Role assigned to principal within scope | Editor at T-ALPHA | Grants candidate permissions within scope |
| **Resource.tenantId** | Tenant owning the resource | D-101 belongs to T-ALPHA | Boundary data that must be verified |
| **Active tenant** | Tenant selected for session/request | T-ALPHA | Valid only after verification |
| **Token/session** | Proof/framework authenticating principal | JWT/session ID | Does not automatically grant all tenant permissions |

**Key point:** Knowing a tenant's UUID or being able to enter another organization's slug **does not mean** being allowed to view that organization's data.

### 2.2. Is a tenant always equal to an "organization"?

Not necessarily. A conglomerate can have multiple tenants; a tenant can contain multiple workspaces and projects. Conversely, a B2B2C system can have organizations, resellers, and tenants at different layers.

Define the **tenant** boundary by the product contract: who owns the data, who administers membership, which policies apply, and what may be shared with another tenant. Do not implicitly treat **companyId**, **accountId**, **workspaceId**, and **tenantId** as the same concept unless the schema specifies so.

## 3. A running example with two tenants

Suppose a project management system has the following data:

| Principal | Membership/role | Scope |
|---|---|---|
| **U-17 / An** | ProjectEditor | Tenant T-ALPHA, Project P-10 |
| **U-17 / An** | ProjectViewer | Tenant T-BETA, Project P-90 |
| **U-29 / Binh** | TenantAdmin | Tenant T-ALPHA |
| **U-34 / Chi** | ProjectEditor | Tenant T-BETA, Project P-90 |
| **report-worker** | ExportJobProcessor | Assigned jobs, tenant bound per job |

Documents table:

| Document | Tenant | Project | Owner | Status |
|---|---|---|---|---|
| **D-101** | T-ALPHA | P-10 | U-17 | draft |
| **D-102** | T-ALPHA | P-20 | U-29 | draft |
| **D-201** | T-BETA | P-90 | U-34 | draft |
| **D-202** | T-BETA | P-91 | U-70 | approved |

Several decisions:

| Request | Required conditions | Result per example policy |
|---|---|---|
| An edits D-101 when active tenant=T-ALPHA | Editor on P-10; status draft | Permit if no other Deny applies |
| An edits D-102 | Not assigned Editor on P-20 | Deny |
| An reads D-201 when active tenant=T-BETA | Viewer on P-90, appropriate read permission | May Permit |
| An edits D-201 when active tenant=T-BETA | Only has Viewer on P-90 | Deny |
| An edits D-201 but sends tenantId=T-ALPHA | Actual tenant of D-201 is T-BETA | Deny/404 |
| Binh uses TenantAdmin T-ALPHA to manage T-BETA | Assignment does not cover T-BETA | Deny |

This table emphasizes that the **tenant ID in the request**, the **resource's tenant ID**, and the **scope assigned to the principal** must be cross-checked. A user belonging to multiple tenants must not have all permissions merged into global permissions.

## 4. Where do tenant identifiers appear?

An application can receive requests specifying a tenant from many surfaces:

| Source/representation | Example | Role | Risk if trusted directly |
|---|---|---|---|
| **Path** | /tenants/T-ALPHA/documents | Requested tenant | User changes T-ALPHA to T-BETA |
| **Subdomain** | alpha.example.test | Tenant hint/routing | Host spoofing or unverified slug |
| **Header** | X-Tenant-ID: T-ALPHA | Tenant hint | Client declares arbitrary tenant |
| **Query** | ?tenantId=T-ALPHA | Selector/filter | Cross-tenant enumeration |
| **JSON body** | tenantId in POST/PATCH | Request input | Assigning resource to another tenant |
| **Signed token** | claim tenant_id | Context from issuer | Wrong-scope, stale, or overly broad claim |
| **Server-side session** | activeTenantId | Stored currently selected tenant | Session not checked upon tenant switch |
| **Webhook** | account_id in payload | Partner reference | Forged payload or wrong mapping |
| **Queue/job** | tenantId in job | Background task scope | Job tampered with or worker trusts wrong scope |
| **Database row** | documents.tenant_id | Actual ownership relation | Altered from input or JOIN missing condition |

**There is no rule that a tenant must appear in only one place.** However, every source provided by a client or partner must be treated as a **selection request**, not a permission grant.

### 4.1. Requested tenant differs from authorized tenant

For example, a client sends:

~~~http
GET /api/tenants/T-BETA/documents HTTP/1.1
Host: app.example.test
Authorization: Bearer <TOKEN_U17>
X-Tenant-ID: T-ALPHA
~~~

There are **two conflicting tenant values** between the path and the header. The application should have a clear rule: one canonical source is allowed to select the tenant, and the remaining sources must be ignored or required to match; never arbitrarily pick the value with broader permissions. Afterward, **membership and permissions** in the selected tenant must still be checked.

### 4.2. Tenant slug in the URL

The URL **/t/alpha-company/projects** is user-friendly. The server can resolve **alpha-company → internal tenant UUID**. If the tenant changes its slug, it should not break owner/foreign-key relationships in the DB.

A slug is public or guessable data; a valid slug does not prove the user belongs to the tenant. If aliases/redirects from old slugs are allowed, **tenant-name takeover** must be prevented when a slug is reused, and membership must be checked on the **canonical tenant ID**, not on the display name.

### 4.3. Subdomain and Host

If the product uses **alpha.example.test**, it must verify that the host/domain belongs to the configured domain list, avoiding taking tenant context from any `Host` / `X-Forwarded-Host` the client chooses to send. In an architecture behind a reverse proxy, trusted proxies must be identified and forwarded-header handling configured properly; even after resolving the host, the API must still verify the caller has tenant permissions.

## 5. Core principle: identification is not authorization

A secure request includes at least:

1. **Authenticate:** identify the principal from a session/token with verified issuer, audience, signature, expiry, and required claims.
2. **Resolve requested tenant:** translate the selected ID/slug to the canonical tenant from a trusted source.
3. **Authorize tenant context:** verify the principal is still active, has membership/delegation in that tenant, and is permitted to use the corresponding action.
4. **Resolve resource:** fetch owner tenant, project/parent, status, and classification from a trusted database/service.
5. **Authorize action on resource:** evaluate RBAC/ABAC/object-level policies, explicit Deny, data fields, and context.
6. **Enforce at server:** read/write/export only the data that received Permit; write operations use appropriate conditions.
7. **Audit:** record principal, tenant context, resource tenant, action, policy version, and block/execution outcome.

~~~mermaid
flowchart TD
    A["Request with tenant ID/slug"] --> B["AuthN: trusted principal"]
    B --> C["Resolve canonical tenant ID"]
    C --> D["Verify membership / delegation"]
    D --> E{"Authorized tenant context?"}
    E -- "No / error" --> X["No permission granted, no side effect"]
    E -- "Yes" --> F["Read resource metadata in tenant"]
    F --> G["PDP: subject, action, object, context"]
    H["PIP: role, resource owner, ACL, tenant status"] --> G
    I["PAP: policy/version"] --> G
    G --> J{"Permit?"}
    J -- "Yes" --> K["PEP: scope-restricted query/write"]
    J -- "Deny/Indeterminate" --> X
~~~

**There is no step "valid tenantId → Permit".** An ID existing in the database only confirms the tenant exists; it does not confirm the caller has permission.

## 6. Canonical tenant context in the backend

A **tenant context** should be an object created by a **trusted layer** after AuthN and membership verification, rather than an arbitrary string taken from the request.

Example structure:

~~~ts
type AuthenticatedPrincipal = {
  subjectId: string;
  enabled: boolean;
  sessionId: string;
};

type AuthorizedTenantContext = {
  tenantId: string;         // Canonical ID, not a client-supplied slug
  subjectId: string;
  membershipVersion: number;
  tenantStatus: "active";
  selectedFrom: "path" | "session" | "subdomain";
  authorizedAt: number;
};

type AuthorizationContext = {
  principal: AuthenticatedPrincipal;
  tenant: AuthorizedTenantContext;
  policyVersion: string;
};
~~~

In a real implementation, avoid letting handlers arbitrarily **new** an `AuthorizedTenantContext` object and treat it as trusted. Only dedicated middleware/services should construct this context after verification, or use types/visibility that make it hard for code to bypass the verification step.

### 6.1. Key invariants

- **principal.subjectId** comes from AuthN, not from the body.
- **tenant.tenantId** is the canonical ID resolved by the server.
- **membershipVersion** reflects a trusted membership source and satisfies the freshness contract.
- **tenant.status** is checked in case the tenant is suspended/deleted.
- **resource.tenantId** must be compared against the verified context, except for explicit cross-tenant workflows.
- **Role assignment** is scoped to tenant/project; a role in tenant A must not be used for tenant B.
- **Context must not be stored in global variables that can bleed between requests.**

### 6.2. Single active tenant or multiple tenants?

If an API uses one active tenant at a time, each request should have **exactly one tenant context** and not accept a second tenant via body/filter. If an API is designed for multi-tenant administration, **separate cross-tenant authorization** with explicit scope is required, without using an "all tenants" trick or omitting `WHERE tenant_id`.

A user may be a member of T-ALPHA and T-BETA, but a session active in T-ALPHA must not submit a set of T-BETA IDs and have the API process them using T-ALPHA permissions.

## 7. TypeScript/Express example: resolving and verifying a tenant

Assume the service provides:

- **requireAuthentication** verifies the token/session and constructs the principal.
- **tenantStore.resolveByKey** maps a tenant ID/slug to a canonical record.
- **membershipStore** retrieves active membership/version from IAM or a trusted DB.
- **permissionStore** verifies permissions by tenant and active role assignments.
- **documentRepo** queries data within the verified tenant.
- **authorization.decide** evaluates the action on the object and context.

~~~ts
type Principal = {
  subjectId: string;
  enabled: boolean;
};

type Tenant = {
  id: string;
  slug: string;
  status: "active" | "suspended" | "deleted";
};

type Membership = {
  subjectId: string;
  tenantId: string;
  active: boolean;
  version: number;
};

type TenantContext = {
  principal: Principal;
  tenantId: string;
  membershipVersion: number;
};

type Effect = "Permit" | "Deny" | "Indeterminate";

async function resolveTenantContext(
  principal: Principal,
  requestedTenantKey: string
): Promise<TenantContext | null> {
  if (!principal.enabled) return null;

  const tenant: Tenant | null =
    await tenantStore.resolveByKey(requestedTenantKey);
  if (!tenant || tenant.status !== "active") return null;

  const membership: Membership | null =
    await membershipStore.get(principal.subjectId, tenant.id);
  if (!membership || !membership.active ||
      membership.subjectId !== principal.subjectId ||
      membership.tenantId !== tenant.id) {
    return null;
  }

  return {
    principal,
    tenantId: tenant.id,
    membershipVersion: membership.version
  };
}

app.get(
  "/api/tenants/:tenantKey/documents/:documentId",
  requireAuthentication,
  async (req, res) => {
    const principal = req.principal as Principal;
    let ctx: TenantContext | null;

    try {
      ctx = await resolveTenantContext(principal, req.params.tenantKey);
    } catch {
      return res.status(503).json({ code: "TENANT_CONTEXT_UNAVAILABLE" });
    }
    if (!ctx) return res.sendStatus(404);

    // Scope is verified on the server. Do not trust req.query.tenantId.
    const document = await documentRepo.findMetadataWithinTenant({
      tenantId: ctx.tenantId,
      documentId: req.params.documentId
    });
    if (!document) return res.sendStatus(404);

    let effect: Effect;
    try {
      effect = await authorization.decide({
        subject: ctx.principal,
        action: "document:read",
        resource: document,
        context: {
          tenantId: ctx.tenantId,
          membershipVersion: ctx.membershipVersion
        }
      });
    } catch {
      return res.status(503).json({ code: "AUTHORIZATION_UNAVAILABLE" });
    }

    if (effect === "Deny") return res.sendStatus(404);
    if (effect !== "Permit") {
      return res.status(503).json({ code: "AUTHORIZATION_UNAVAILABLE" });
    }

    // Fetch content in the right tenant only after Permit.
    const content = await documentRepo.getContentWithinTenant({
      tenantId: ctx.tenantId,
      documentId: document.id
    });
    if (!content) return res.sendStatus(404);

    return res.json({
      id: document.id,
      title: content.title
    });
  }
);
~~~

**This is architectural illustration code, not a complete server.** In a real system, **permissionStore** or the PDP must check active scoped assignments/roles, handle revoked memberships, restrict returned fields, and write audit logs. **404** is used to reduce resource enumeration risk; an API contract may use 403 for Deny if it does not disclose unauthorized information.

**TOCTOU warning:** Membership or permissions can be revoked between `resolveTenantContext` and `getContentWithinTenant`. For sensitive resources, a freshness contract, re-authorization/version fence, or queries bound to current snapshot/visibility are required. A once-verified context does not become permanent authorization.

### 7.1. Two incorrect examples

~~~ts
// WRONG: Being logged in and having a tenantId allows reading any tenant.
app.get("/api/documents", requireAuthentication, async (req, res) => {
  return res.json(await db.documents.findMany({
    tenantId: req.headers["x-tenant-id"]
  }));
});

// WRONG: Being assigned Editor in any tenant allows editing any document.
if (principal.roles.includes("Editor")) {
  await db.documents.update(req.params.documentId, req.body);
}
~~~

The first approach trusts a client-supplied tenant source. The second omits role scope and resource attributes. Both can create cross-tenant access even when the caller is logged in.

## 8. Designing tenant identifiers: UUID, surrogate key, and slug

A good internal ID needs to be:

- **Stable:** Does not change whenever the tenant renames its display name/slug.
- **Unique** within its scope of usage: avoids collisions causing wrong-tenant JOINs/lookups.
- **From a trusted issuing source:** Server, provisioning service, or consistent mechanism.
- **Free of access rights:** Knowing the ID must not unlock permissions.
- **Governed by lifecycle rules:** Creation, alias change, deactivation, merge/migration, or deletion.
- **Integrity-protected:** Do not allow callers to arbitrarily modify a resource's `tenant_id`.

### 8.1. Are UUIDs mandatory?

No. A system can use UUID, UUIDv7, ULID, auto-incrementing numeric keys, or snowflake IDs depending on infrastructure. Random hard-to-guess IDs help reduce enumeration, but **do not replace authorization**. Sequential IDs can still be used if all requests enforce proper authorization checks.

**IDs can leak** via URLs, logs, emails, webhooks, exports, or integrations. Therefore, a tenant ID should not be treated as a secret.

### 8.2. Should a slug be used as the primary key?

Usually, **canonical tenant ID** should be separated from a mutable slug. If a slug is used as the unique key across all tables, renaming a business can trigger updates to many foreign keys and introduce slug reuse risks. Mapping slugs to a stable ID on the server reduces coupling.

### 8.3. Tenant identifier and storage placement

A tenant can belong to a specific region/shard/database. A mapping can be maintained:

~~~text
tenantId -> region -> shard -> database/schema namespace
~~~

This mapping is **system-managed routing metadata**, not caller permission. If a user sends `shardId` or `regionId` to pick a database, the API must not trust them in place of a verified tenant context. Architectures using database-per-tenant still require membership and action authorization checks.

## 9. Relational data structure with tenant_id

In a shared-database/shared-schema model, many tables typically have **tenant_id** to separate data scope. An illustrative PostgreSQL schema:

~~~sql
CREATE TABLE tenants (
  id uuid PRIMARY KEY,
  slug text NOT NULL UNIQUE,
  status text NOT NULL
    CHECK (status IN ('active', 'suspended', 'deleted'))
);

CREATE TABLE tenant_memberships (
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  user_id uuid NOT NULL,
  active boolean NOT NULL DEFAULT true,
  membership_version bigint NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE projects (
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  id uuid NOT NULL,
  name text NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE documents (
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  id uuid NOT NULL,
  project_id uuid NOT NULL,
  owner_user_id uuid NOT NULL,
  title text NOT NULL,
  status text NOT NULL,
  version bigint NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, project_id)
    REFERENCES projects(tenant_id, id),
  FOREIGN KEY (tenant_id, owner_user_id)
    REFERENCES tenant_memberships(tenant_id, user_id)
);
~~~

Worth noting are the foreign keys **(tenant_id, project_id)** and **(tenant_id, owner_user_id)**. They help protect relational integrity: a document of T-ALPHA cannot directly point to a project or membership of T-BETA merely by supplying a valid project ID or user ID.

**Limitation:** Foreign keys guarantee a membership record exists; they do not guarantee **active=true**, do not grant `document:read/update`, and do not prevent a document from leaking through a flawed query. Authorization logic must still verify principal, action, status, and current relationships.

### 9.1. Composite keys and uniqueness

With primary key **(tenant_id, id)**, `documentId` may only be guaranteed unique within each tenant. Therefore, queries, caches, events, logs, and all foreign keys should carry **both `tenantId` and `documentId`** when referencing documents.

Even when using globally unique document UUIDs, **tenant_id still needs to appear in queries/decisions** to restrict access scope. Do not infer that global UUIDs solve tenant isolation.

### 9.2. Unique constraints must match business scope

An invoice code or project slug may only need to be unique within a tenant. For example:

~~~sql
CREATE UNIQUE INDEX projects_name_per_tenant
  ON projects (tenant_id, name);
~~~

If an unnecessary global `unique(name)` is placed, tenant A could be blocked from using the same name as tenant B, and a "name already exists" error could disclose the existence of another organization's data. Conversely, values like verified domains need to be platform-wide unique; uniqueness scope must follow business requirements.

### 9.3. Tenant ID on derived tables

Tables for comments, attachments, invoice lines, audit events, and export jobs should have a trusted link back to the tenant. Do not store only `documentId` without `tenantId` when the source entity uses a composite key. If denormalizing `tenant_id` into child tables, **constraints or transaction checks** are needed to prevent a child's tenant from diverging from its parent's tenant.

## 10. SQL: tenant-scoped queries and safe joins

An example document query for a user authorized to view a project:

~~~sql
-- :verified_tenant_id and :verified_user_id come from trusted principal/context.
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN projects AS p
  ON p.tenant_id = d.tenant_id
 AND p.id = d.project_id
JOIN project_memberships AS pm
  ON pm.tenant_id = d.tenant_id
 AND pm.project_id = d.project_id
 AND pm.user_id = :verified_user_id
 AND pm.active = true
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id;
~~~

The **project_memberships** table is an illustrative dependency: a real implementation must define the `(tenant_id, project_id, user_id)` key, membership, and project read permission. The query does not yet handle classification or explicit sharing if policy requires them; add as needed.

### 10.1. JOINs missing tenant are a source of vulnerabilities

~~~sql
-- WRONG when project IDs can collide across tenants or data is scoped:
SELECT d.*
FROM documents d
JOIN projects p ON p.id = d.project_id
WHERE d.id = :document_id;
~~~

If `projectId` is not globally unique, the JOIN can link to another tenant. Even if `documentId` is global, the query still lacks tenant and permission constraints. **Every JOIN across tenant-scoped tables must check the corresponding tenant**, or use key structures that guarantee correctness and review every query.

### 10.2. Tenant conditions must also be checked on writes

Example of updating a document within the principal's scope, under an illustrative policy where only an owner with `update:own` permission and `status=draft` may edit:

~~~sql
UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND owner_user_id = :verified_user_id
  AND status = 'draft'
  AND version = :expected_version
RETURNING id, version;
~~~

Before running, the PEP must still confirm the caller has **document:update:own** permission for the right tenant and object; SQL only adds enforcement for conditions that can be checked directly at write time. If 0 rows are updated, do not report success. Return 404/403/409 per contract without disclosing unauthorized object state.

### 10.3. Tenant filtering alone is not enough

~~~sql
SELECT * FROM documents
WHERE tenant_id = :verified_tenant_id;
~~~

This query may prevent cross-tenant access, yet still expose documents **between two users within the same tenant** if policy only allows reading objects they own or that were shared with them. Tenant isolation is one layer of authorization; it **does not replace object-level authorization**.

### 10.4. Parameterized queries do not replace authorization

Parameterized SQL prevents injection, but a syntactically safe query can still suffer from BOLA if it uses a caller-chosen `tenantId`. Input validation, principal verification, scope/tenant authorization, and resource conditions are all required.

## 11. RLS in PostgreSQL and database tenant context

Row-Level Security (RLS) can add a barrier preventing cross-tenant reads/writes in a shared schema. For example:

~~~sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

-- Illustrates an application role without BYPASSRLS/superuser.
CREATE POLICY documents_tenant_policy ON documents
FOR ALL
USING (
  tenant_id = NULLIF(
    current_setting('app.tenant_id', true), ''
  )::uuid
)
WITH CHECK (
  tenant_id = NULLIF(
    current_setting('app.tenant_id', true), ''
  )::uuid
);
~~~

By default, if `app.tenant_id` is absent, the condition does not produce Permit. However, an invalid string can cause the SQL statement to error; that is a query rejection error, not an open permission. The server must validate IDs and manage context before calling the DB.

### 11.1. Binding tenant context within a transaction

~~~sql
BEGIN;

-- app.tenant_id must come from the server's AuthorizedTenantContext.
SELECT set_config('app.tenant_id', :verified_tenant_id, true);

SELECT id, title
FROM documents
WHERE id = :document_id;

COMMIT;
~~~

The **true** parameter in `set_config` scopes the setting to the transaction. With connection pools, setting context per transaction avoids retaining the previous request's `tenantId` in the session. Ensure **every query path, including workers and ORMs**, sets context consistently; connections without a tenant context must fail closed.

### 11.2. Security limitations of custom session variables

**A custom setting like `app.tenant_id` is not a defense against someone able to execute arbitrary SQL using the same credentials.** A caller with sufficiently strong SQL injection can change the setting or run other queries. Setting-based RLS is useful for mitigating coding mistakes, but also requires:

- Reducing SQL injection risk and arbitrary SQL execution privileges.
- Least-privilege database roles without **BYPASSRLS** and not superuser.
- Understanding the difference between owner/table owner and **FORCE ROW LEVEL SECURITY**.
- Checking permissive/restrictive policies because multiple policies can combine via OR/AND.
- Aligning RLS with owner/share/action when policy requires; `tenant_id` alone is insufficient.
- Initializing tenant context from a verified principal and managing it properly across connection pools.

Never claim "we use RLS so we don't need a PEP at the API." Function-level authorization, field-level authorization, auditing, and job protection remain the service's responsibility.

### 11.3. Does database-per-tenant solve everything?

The **one database/schema per tenant** model can reduce certain query bugs once connections are routed correctly. But if the service picks a database based on a client-supplied `tenantId` without checking membership, the system can still access another tenant. **Isolating storage** does not replace **authorizing tenant selection**.

## 12. Tenant identifier in read, list, search, and count paths

Protecting the detail endpoint is insufficient if list/search/count returns out-of-scope data.

A list API must:

- Authenticate the principal and authorized tenant.
- Filter by the **record's tenant**.
- Further filter by object-level visibility: project membership, owner, share, classification.
- Apply filters before pagination.
- Compute counts, facets, aggregates, and autocomplete over the **same permitted set** or a more narrowly defined set.
- Return only allowed fields according to field policy.

~~~sql
-- The document_shares table is an illustrative model only.
SELECT d.id, d.title
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND (
    d.owner_user_id = :verified_user_id
    OR EXISTS (
      SELECT 1
      FROM document_shares AS s
      WHERE s.tenant_id = d.tenant_id
        AND s.document_id = d.id
        AND s.subject_id = :verified_user_id
        AND s.permission = 'read'
        AND s.revoked_at IS NULL
    )
  )
ORDER BY d.id
LIMIT :validated_page_size;
~~~

**Permission note:** The query illustrates an owner/share object-level predicate, but the application must also check whether the caller has the corresponding **read:own** or **read:shared** permission before enabling each branch. Merely being the owner or having a share record should not bypass permissions if policy requires both.

### 12.1. COUNT and facets are data

A user who is only allowed to see 12 documents but receives **totalDocuments=900** for the tenant on a dashboard can leak unauthorized figures. If the tenant itself is sensitive data, cross-tenant statistics are even more severe. Apply tenant/object visibility to COUNT, facets, search suggestions, and background computations.

### 12.2. Search index

A search engine may retain documents that have changed tenants, had shares revoked, or changed classification. Results must be filtered/re-verified against the appropriate source before returning titles/snippets. Putting `tenantId` in the index filter helps limit scope, but if `tenantId` comes unverified from the client or the index is stale, it is insufficient.

### 12.3. Pagination cursor

A cursor can contain `tenantId`, `documentId`, or a timestamp. Tamper resistance or verification binding the cursor to the principal, authorized tenant, filter, and expiration is required. A signed cursor still does not replace query-scoping; a validly signed cursor must not be used in another tenant if policy forbids it.

## 13. Cache keys and tenant-mixing risks

A dangerous bug is caching a document solely by `documentId` when IDs are only unique **within a tenant**:

~~~text
WRONG cache key:
  document:D-101

Scoped cache key:
  document:T-ALPHA:D-101
~~~

For personalized responses or those with sensitive fields, adding just the tenant is still insufficient:

~~~text
permission-aware response cache:
  principalId + tenantId + resourceId + action
  + visibilityScope + policyVersion + relevantAttributeVersions
~~~

Define TTL, invalidation, and permission revocation behavior. If caching full records and filtering elsewhere, ensure the filtering layer can never be bypassed; for sensitive data, consider avoiding shared response caching.

### 13.1. HTTP cache/CDN

A URL like **/api/documents/D-101** can be identical across tenants; a CDN or reverse proxy that does not distinguish tenant/principal could serve tenant A's response to tenant B. Use **private/no-store** cache policies for private data or design trusted cache partitioning/`Vary`; do not put tokens/PII into unsafe cache keys/logs.

### 13.2. In-memory and ORM identity maps

A singleton repository, DataLoader, or global ORM cache keyed by ID can mix objects belonging to different tenants. Use request scope or composite keys, avoiding having a request carrying tenant context A reuse an instance loaded in tenant B.

### 13.3. Cached authorization decisions

Do not cache **Permit document:read** by `resourceId` alone. Authorization decisions depend on subject, action, tenant, resource, policy, and mutable attributes. After membership revocation or ownership transfer, cached Permits must expire within approved bounds.

## 14. GraphQL and nested IDs

A GraphQL API might allow the query:

~~~graphql
query {
  document(id: "D-201") {
    id
    title
    project {
      id
      name
    }
  }
}
~~~

If the **document(id)** resolver looks up records solely by global ID, U-17's token could read D-201 even when the active tenant is T-ALPHA. Required steps:

1. Resolve the principal and authorized tenant context.
2. Query the document by ID **and tenant** or the appropriate relationship policy.
3. Check `document:read` on the object.
4. For nested project/owner/attachment fields, check relationships and field policies when child resources have distinct scopes.
5. Protect global `node(id)`, `nodes(ids)`, aliases, fragments, and DataLoaders.

### 14.1. Global IDs do not replace authorization

GraphQL Relay-style node IDs or base64 encoding are not secrets. Decoding a global ID can reveal the resource type and raw ID; the backend must still verify the tenant and object. Never use an "encoded ID" as proof of authorization.

### 14.2. A single query containing objects from two tenants

If GraphQL allows requesting multiple objects at once, **each object** may belong to a different tenant. For single-tenant APIs, return only items within the authorized tenant. For approved cross-tenant APIs, each tenant/item must be scope-checked individually. Do not let a Permit for the first object unlock reading the second object.

## 15. Files, object storage, exports, and BI

A tenant ID may appear in a storage key:

~~~text
tenants/T-ALPHA/documents/D-101/file.pdf
tenants/T-BETA/documents/D-201/file.pdf
~~~

Prefixes help with organization, but they are **not authorization**. A leaked signed URL or object key can still lead to file reads if the bucket/proxy does not enforce proper controls.

Secure download workflow:

1. Authenticate principal and authorized tenant context.
2. Resolve attachment from trusted metadata, confirming parent tenant and actual document.
3. Check **attachment:download** action and related `document:read`/field policies.
4. Issue download link/stream only after Permit, with appropriate object scope and expiration.
5. Write audit logs and provide a way to handle revoked permissions.

### 15.1. Export is a separate action

Having permission to view a list in T-ALPHA does not automatically grant permission to export the whole tenant or T-BETA. An export job requires **function-level permission**, collection scope, object-level and field-level permissions, tenant-bound queries, and separate file/result access control.

Even if the output file is stored under a key containing the tenant ID, the worker must still **verify actor/job scope**; a filename starting with `tenants/T-ALPHA` does not prove the caller is allowed to download it.

### 15.2. BI and data warehouse

ETL and BI pipelines may aggregate data across multiple tenants. Tenant IDs must be preserved across lineage, joins, and aggregates; dashboards/reports must enforce appropriate tenant scopes. If the warehouse uses shared service credentials, viewer permissions must be enforced through the BI/query layer or properly configured row/column security mechanisms.

Do not interpolate a user-selected `tenantId` directly into analytical SQL while skipping membership verification.

## 16. Background jobs, queues, webhooks, and integrations

An HTTP request can create a **job** that runs minutes later. The tenant context at job creation time does not guarantee permissions still hold when the worker executes.

### 16.1. Scoped job envelope

Example job content created by a trusted server:

~~~json
{
  "jobId": "J-701",
  "action": "document:export",
  "tenantId": "T-ALPHA",
  "requestedBy": "U-17",
  "resourceScope": {
    "projectId": "P-10"
  },
  "policyVersion": "v13",
  "status": "queued"
}
~~~

The worker needs to know **the job comes from a trusted source**, `tenantId` was attested by the server, and the actor/delegation has appropriate permissions. If a queue can receive payloads from multiple sources, authenticate the job source and payload integrity; do not trust every dequeued object blindly.

### 16.2. Worker credentials differ from user authorization

A worker may use database credentials capable of querying multiple tenants for operational duties. That **does not grant a job-submitting user permission to export every tenant**. The worker must apply the job's approved tenant context, collection/object/field policies, and appropriate reauthorization/revocation mechanisms.

### 16.3. When a job waits and the user leaves the tenant

One strategy is **re-authorizing at execution time**. Another strategy uses an approved delegation with scope/expiration that can be revoked. Never use infinitely lived tokens/permission snapshots to legitimize running a job after permissions are revoked.

### 16.4. Webhooks and tenant mapping

A payment partner sends an event with `accountId` or `merchantId`. The server should:

1. Verify the webhook signature/mTLS or agreed trust mechanism.
2. Check replay protection and event ID.
3. Resolve **integration account → canonical tenant ID** via internal mapping.
4. Verify the resource being updated belongs to the corresponding tenant.
5. Record and process events idempotently; do not let the payload arbitrarily choose another tenant.

**Do not use an unverified webhook's `body.tenantId` as the source of authority.** Even a valid partner payload can contain a stale account mapping; check integration lifecycle and link status.

### 16.5. Per-tenant API keys

An API key can be issued to an integration belonging to a tenant. Store **key → principal/workload → tenant scope → permissions**, with expiration and revocation. When using an API key, action/object checks are still required. Do not accept a self-declared `tenantId` in the request in place of the scope bound to the key.

## 17. Tenant authorization model with RBAC and ABAC

A role assignment:

~~~text
Principal U-17
Role ProjectEditor
Scope { tenantId: T-ALPHA, projectId: P-10 }
Permissions { document:read, document:update }
~~~

A request to edit D-101 requires:

- Principal U-17 is authenticated and enabled.
- T-ALPHA membership is active.
- Role `ProjectEditor` on P-10, within T-ALPHA, is effective.
- D-101 actually belongs to T-ALPHA/P-10.
- D-101's status allows updates, and object-level/field-level rules are satisfied.
- No overriding explicit Deny applies.

If U-17 has another role in T-BETA, permissions from that role **must not be added** to P-10.

### 17.1. TenantAdmin is not GlobalAdmin

`TenantAdmin` is permitted to manage members or settings **of the assigned tenant**. The system must not interpret the `Admin` role name to automatically permit:
- Switching tenants arbitrarily.
- Viewing another tenant's data.
- Modifying global policies.
- Granting `GlobalAdmin` to oneself.
- Assigning roles in a tenant to which the actor does not belong or is not delegated.

Role management, tenant ownership transfer, and support actions must be protected by separate policies.

### 17.2. Legitimate cross-tenant access is a special case

Some products allow collaboration between tenants or authorized support administration. That requires explicit policies:

- Who can request cross-tenant access?
- How are the source tenant and destination tenant identified?
- Does the data owner approve?
- Is the scope an object, project, or entire tenant?
- Which permissions are allowed, for what duration, and for what purpose?
- Can it be revoked immediately?
- How are auditing and approver trails recorded?

**Do not solve cross-tenant sharing by removing the `tenant_id` condition** across the API. Use verified resource sharing/delegation with least-privilege scope.

## 18. Tenant status and identifier lifecycle

Tenant identifiers are also tied to lifecycle states:

1. **Provision:** Create canonical tenant ID and metadata; establish initial owner/membership through an approved workflow.
2. **Active:** Tenant serves requests within configured policies and quotas.
3. **Suspended:** Block actions according to rules; do not merely hide the tenant in a menu.
4. **Renamed:** Update `displayName`/`slug` while keeping the tenant ID stable.
5. **Migrating:** Move shard/region/database while ensuring consistent routing.
6. **Offboarded/deleted:** Disable access, revoke tokens/keys/jobs, and retain/delete data according to policy.

### 18.1. Changing slug must not change tenant identity

If `alpha-company` changes its slug to `alpha-team`, documents must still belong to the same canonical tenant ID. Old slug mappings may still work via redirects, but controls are needed against unsafe slug reuse.

### 18.2. Moving data between tenants

A request to "move project P-10 from T-ALPHA to T-BETA" is not a simple update `tenant_id='T-BETA'`. It changes ownership, membership, ACLs, foreign keys, key material, caches, search indices, backups, audit scope, and permissions on all child resources.

It requires a workflow authorized by the relevant parties, scope review, atomic processing or controlled migration, and ensuring **no window where resources appear with unauthorized access**. By default, standard object edit APIs must not allow changing `tenantId`.

### 18.3. Deleting a tenant and identifier reuse risks

If a deleted tenant's ID is reused, old links, caches, jobs, or audit records could refer to the new tenant. Avoid reusing canonical IDs. Tombstones/retention can be used to prevent old references from causing confusion, depending on the system.

### 18.4. Tenant keys and encryption keys

Some systems use per-tenant encryption keys. A tenant ID can serve as a key lookup index, but **is not itself the secret key**. KMS binding, permissions, key rotation, and decryption policies must be controlled independently.

## 19. Tenant ID in HTTP responses, logs, and telemetry

Tenant IDs often appear in traces, metrics, audit logs, or responses. They are not necessarily secrets, but **mappings between tenant ID ↔ customer name, activity, or resources** can be sensitive.

An audit event:

~~~json
{
  "requestId": "req-tenant-103",
  "principalId": "U-17",
  "action": "document:read",
  "requestedTenantKey": "T-BETA",
  "resolvedTenantId": "T-BETA",
  "resourceType": "Document",
  "resourceId": "D-201",
  "decision": "Deny",
  "reasonCode": "NO_TENANT_SCOPE",
  "policyVersion": "v13",
  "enforcementOutcome": "BLOCKED"
}
~~~

Internal logs store only fields needed for investigation; do not return unauthorized tenant/resource info to callers. If the tenant cannot be resolved or membership is unverified, avoid falsely recording **authorizedTenantId** — explicitly record this as the requested/resolved tenant, not yet authorized.

### 19.1. Distinguishing requested, resolved, and authorized

Use distinct names in audit logs:

- **requestedTenantKey:** The value chosen by the client.
- **resolvedTenantId:** The canonical tenant found from the key.
- **authorizedTenantId:** The tenant that passed membership/delegation policy.
- **resourceTenantId:** The tenant retrieved from the actual record (if lookup is permitted).
- **executionTenantId:** The tenant applied when executing the query/worker.

They **must not silently be treated as identical**. Logging the distinction clearly helps detect header/path mismatches or PEPs forgetting checks.

### 19.2. Avoid over-logging

Do not log raw JWTs, API keys, DB credentials, full document contents, or unnecessary personal data. Restrict audit read permissions, retention periods, and detail levels according to sensitivity.

### 19.3. Useful metrics

- Deny rate due to tenant scope/membership mismatch.
- Number of requests with conflicting tenant selectors.
- Number of responses/queries missing a tenant filter caught by tests.
- Number of PDP/PIP instances using stale membership versions.
- Cache contamination or cross-tenant data access detected.
- Time for membership revocation to take effect across all PEPs.
- Number of jobs/exports blocked due to tenant mismatch or policy drift.
- Tenant routing error rate across regions/shards.

A single wrong-tenant request can be a UX bug; do not automatically assume it is an attack. Correlate traces, frequency, multiple IDs, and other evidence before concluding.

## 20. 401, 403, 404, and fail closed

| Situation | Typical behavior | Guarantee |
|---|---|---|
| Not AuthN | 401/appropriate challenge | No tenant data returned |
| No membership/scope | 403 or 404 per policy | Does not confirm out-of-tenant data if hiding is needed |
| Tenant key does not exist | 404 | Avoids leaking unnecessary mappings |
| Tenant is suspended | Deny or status-appropriate response | Not processed in violation of policy |
| Resource belongs to another tenant | Consistent 404 or 403 | Resource not read or written |
| PIP/membership store unavailable | 503 or Indeterminate | Never auto-Permits |
| Permit granted for action/item | 2xx per business logic | Correct tenant, object, fields, and scope |
| State changed at write time | 409/no update | Does not use stale decision |

**Fail closed** does not mean every blocked case returns 403. It means **do not execute without a valid and sufficiently fresh Permit**. PIP/PDP errors should be distinguished from Denies due to missing permissions for proper operations.

### 20.1. Do not return object metadata before authorization

If the caller lacks T-BETA membership, the response should not reveal the tenant name, owner of D-201, project count, or billing info. A common choice is consistent 404 for unauthorized objects; also consider timing, counts, and error messages.

### 20.2. Tenant IDs can be enumerated

Rate limiting and enumeration detection are useful, yet even a single request using a known tenant ID must be Denied if permission is lacking. Hard-to-guess IDs only help slow enumeration; they do not replace AuthZ.

## 21. Common mistakes with tenant identifiers

### Mistake 1: Trusting client-declared X-Tenant-ID

~~~ts
// WRONG: Having a tenant header selects data from that tenant.
const tenantId = req.headers["x-tenant-id"];
return db.documents.findMany({ tenantId });
~~~

**Fix:** Header is only the requested tenant; resolve + verify membership and permissions.

### Mistake 2: Treating Tenant ID in JWT as an immutable Permit

A validly signed claim can be stale or represent only a default tenant, not permission on an action/resource. **Fix:** Verify scope/assignment and revocation per contract.

### Mistake 3: User has Editor role in one tenant, used in another tenant

**Fix:** Role assignments must have explicit scope; compute permissions based on the tenant of the resource being accessed.

### Mistake 4: SELECT by documentId while omitting tenant_id

**Fix:** Use tenant-scoped repositories/queries and object-level policies, limiting global internal `findById` APIs.

### Mistake 5: JOIN by project_id alone when IDs can collide

**Fix:** Composite keys/foreign keys and JOINs on `tenant_id` + ID.

### Mistake 6: Trusting document tenantId from create/update payloads

**Fix:** Server determines `tenantId` at creation from authorized context; disallow changing `tenantId` via normal PATCH APIs.

### Mistake 7: One shared cache key for multiple tenants

**Fix:** Cache key includes tenant and scope; personalized responses must also include principal/action/field/version or avoid shared caching.

### Mistake 8: RLS using session variable with improper connection reuse

**Fix:** Transaction-scoped context, no lingering session state; test pool concurrency and fail closed when setting is absent.

### Mistake 9: Trusting RLS to handle all business permissions

Tenant RLS does not verify whether a user has permission to approve, share, or export. **Fix:** Service PEP and dedicated function/object/field policies.

### Mistake 10: Worker trusting tenantId from queue

**Fix:** Process only trusted-source jobs bound to tenant/actor/delegation; re-authorize per contract.

### Mistake 11: Export/search lacking tenant filters

Detail APIs block properly, but CSV, search index, or COUNT leaks cross-tenant data. **Fix:** Apply visibility predicates to all access paths.

### Mistake 12: Using slug/display name as permanent tenant identity

Renaming or reusing slugs can mix links and caches. **Fix:** Stable canonical ID, lifecycle-controlled aliases.

### Mistake 13: Interpreting TenantAdmin as global

**Fix:** Guard admin actions by scope; cross-tenant support requires separate permission/delegation, expiration, and audit.

### Mistake 14: Tenant moves regions while routing cache is stale

**Fix:** Versioned routing mappings, consistency/cutover checks; never use caller-chosen region.

### Mistake 15: Using tenant_id as a secret against IDOR

Tenant ID leakage via URL/logs can still happen. **Fix:** Every API enforces AuthZ; never rely on unpredictability as the primary barrier.

### Mistake 16: HTTP Deny yet UPDATE already happened

**Fix:** Check permissions before side effects and use transactions/conditional updates; inspect DB/jobs/files after every Deny case.

## 22. Tenant identifier test matrix

Sample data from Section 3, including U-17 with Editor T-ALPHA/P-10 and Viewer T-BETA/P-90, U-29 with TenantAdmin T-ALPHA, and D-101/D-102/D-201/D-202.

| # | Scenario | Expected outcome |
|---|---|---|
| 1 | Unauthenticated user sends tenantId=T-ALPHA | No access, appropriate AuthN |
| 2 | U-17 reads D-101 T-ALPHA/P-10 | Permit when read policy holds |
| 3 | U-17 edits draft D-101 | Permit if Editor has update and no Deny |
| 4 | U-17 edits D-102 T-ALPHA/P-20 | Deny by project/object scope |
| 5 | U-17 reads D-201 T-BETA/P-90 with Viewer | May Permit per T-BETA read policy |
| 6 | U-17 edits D-201 T-BETA with Viewer | Deny |
| 7 | U-17 selects T-ALPHA but sends documentId D-201 | Deny/404, no cross-tenant |
| 8 | U-17 swaps path tenant T-ALPHA for unauthorized tenant | No authorized context created |
| 9 | U-17 sends X-Tenant-ID header of foreign tenant | Does not bypass membership |
| 10 | Path=T-ALPHA, header=T-BETA | Rejected or follows safe canonical rule |
| 11 | Body tenantId=T-BETA while active T-ALPHA | Does not create/edit resource under other tenant |
| 12 | Client sends another user's ownerId | Cannot claim ownership or switch tenant |
| 13 | User modifies req.query.tenantId | Does not affect server-authorized scope |
| 14 | Old tenant slug redirects alias | Maps to right canonical ID or rejects per policy |
| 15 | A slug is reused without proper controls | Test detects takeover/stale references |
| 16 | User knows UUID of unauthorized tenant | Still Deny |
| 17 | Guessable sequential numeric tenant ID | AuthZ still blocks other tenants |
| 18 | Token has Editor T-ALPHA role, request T-BETA | Does not apply wrong-scope role |
| 19 | Token still valid but T-ALPHA membership revoked | No Permit beyond revocation window |
| 20 | Tenant status=suspended | Action blocked per policy |
| 21 | Membership store/PIP timeout | Does not fail open |
| 22 | Tenant context not constructed | Repository/PEP disallows query |
| 23 | Resource.tenantId differs from authorizedTenantId | Deny before serialization/update |
| 24 | Project foreign key points cross-tenant | DB constraint blocks if schema supports it |
| 25 | JOIN by project_id alone | Test detects out-of-scope data |
| 26 | List query missing WHERE tenant_id | No data returned; test catches bug |
| 27 | List query right tenant but object in other project | Does not leak out-of-scope object |
| 28 | COUNT/facet/search includes other tenant | Test FAILS if stats leak |
| 29 | Search index retains document moved to another tenant | Does not return out-of-scope snippets |
| 30 | Cursor from tenant A used in tenant B | Does not expose out-of-scope data |
| 31 | GraphQL node(id) points to D-201 while active T-ALPHA | Deny |
| 32 | GraphQL nested project/owner belongs to another tenant | Does not bypass policy |
| 33 | DataLoader/cache shared by documentId | Does not reuse wrong-tenant object |
| 34 | CDN serves T-ALPHA response to T-BETA | Test FAILS if cross-tenant exposure |
| 35 | RLS query missing app.tenant_id | Returns no data / no Permit |
| 36 | RLS context leftover from previous request in pool | Test detects and blocks |
| 37 | Application role has BYPASSRLS/superuser | Config check detects least-privilege violation |
| 38 | SQL injection alters app.tenant_id | Do not treat custom GUC as sole boundary |
| 39 | Attachment key containing T-BETA sent by T-ALPHA caller | Cannot download file |
| 40 | Export job of T-ALPHA includes T-BETA IDs | Does not export other tenant's objects |
| 41 | Worker receives job with tampered tenantId | Does not process out-of-scope job |
| 42 | Job status/result of tenant B accessed by ID | Object-level Deny |
| 43 | Webhook has accountId mapping to foreign tenant | Uses only verified mapping |
| 44 | Invalid webhook signature | Does not update tenant data |
| 45 | Tenant A API key sent with tenant B tenantId | Does not exceed key-bound scope |
| 46 | TenantAdmin T-ALPHA assigns role in T-BETA | Deny |
| 47 | TenantAdmin T-ALPHA requests GlobalAdmin | Deny unless special policy exists |
| 48 | Time-bound delegated cross-tenant workflow | Permits only within approved scope/expiry |
| 49 | Tenant changes slug while ID stays unchanged | Data/FK/audit keep original tenant |
| 50 | Tenant migrating shards | Routes with right ID and version; no wrong DB read |
| 51 | Tenant offboarded while old job queued | Job does not auto-continue against policy |
| 52 | PATCH document with different tenantId | Disallows changing tenant via standard update |
| 53 | Row version changes between check and UPDATE | Conditional write avoids wrong update |
| 54 | API returns 403 yet DB modified D-201 | Test FAILS: unauthorized side effect |
| 55 | API returns 404 yet body reveals tenant B name | Test FAILS: information leak |
| 56 | Audit Deny on tenant mismatch | Contains requested/resolved/authorized (if any), action, and outcome |
| 57 | Metric on a tenant hits cache contamination error | Alerts and traces by scope |
| 58 | Policy version drift across PDP replicas | Does not use stale Permit outside contract |

### 22.1. Testing beyond HTTP status

Verify that:

- Response body contains no records, titles, owners, secrets, or counts outside the tenant.
- Database is unchanged on Deny or lack of Permit.
- No unauthorized jobs/queue messages/export files are created.
- Cache does not store or serve the wrong tenant.
- Audit records correct principal, tenant context, object, and outcome.
- Workers, GraphQL, and search enforce the same scope.
- Permission revocation timing obeys the freshness contract.

### 22.2. Integration test example

~~~ts
describe("Tenant identifier isolation", () => {
  it("denies document from another tenant", async () => {
    const response = await request(app)
      .get("/api/tenants/T-ALPHA/documents/D-201")
      .set("Authorization", "Bearer TEST_TOKEN_U17");

    expect([403, 404]).toContain(response.status);
    expect(response.text).not.toContain("PRIVATE_D201_BODY");
  });

  it("does not let a header switch authorized tenant", async () => {
    const response = await request(app)
      .get("/api/tenants/T-ALPHA/documents/D-201")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .set("X-Tenant-ID", "T-BETA");

    expect([400, 403, 404]).toContain(response.status);
    expect(response.text).not.toContain("PRIVATE_D201_BODY");
  });

  it("does not update a cross-tenant document", async () => {
    const original = await testDb.readDocument("D-201");

    const response = await request(app)
      .patch("/api/tenants/T-ALPHA/documents/D-201")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ title: "forbidden", tenantId: "T-BETA" });

    expect([403, 404, 422]).toContain(response.status);
    expect(await testDb.readDocument("D-201")).toEqual(original);
  });
});
~~~

The tokens are test fixture placeholders. Tests run only in authorized environments with synthetic data. Products with different responses must adjust assertions, but **the invariant of no cross-tenant disclosure or writes** must hold.

## 23. Case study: fixing a tenant identifier vulnerability

A SaaS uses the endpoint:

~~~ts
app.get("/api/tenants/:tenantId/invoices/:invoiceId",
  requireAuthentication,
  async (req, res) => {
    const invoice = await db.invoices.findFirst({
      id: req.params.invoiceId,
      tenantId: req.params.tenantId
    });
    return res.json(invoice);
  }
);
~~~

The application has two tenants; An belongs to T-ALPHA and was previously granted Viewer in T-BETA, though T-BETA membership was just revoked. The API also has a CSV export worker processing jobs containing **tenantId** from the request body. Invoices have global IDs, while the service uses a shared database credential able to read all tenants.

**Tasks:**

1. Find at least seven issues or missing checks in the endpoint and export architecture.
2. Distinguish the path `tenantId`, verified membership, and the actual invoice's `tenantId`.
3. Design middleware to resolve **AuthorizedTenantContext** for T-ALPHA.
4. State how to check the `invoice:read` role/permission and object-level rules before serializing.
5. If An's token still holds the Viewer T-BETA claim, may that claim be used to read invoice B? Why?
6. Propose schema/foreign keys or queries that help reduce cross-tenant JOIN errors.
7. How should the system behave if the membership PIP is unavailable when a request arrives?
8. Propose at least six negative tests covering URL, header, cache, export, and worker.
9. If a tenant changes its slug, how do you keep data relationships and old links safe?

### Suggested solution

**1. Issues:** AuthN only; trusts path tenant; does not verify membership; does not check role/action; does not check object-level permissions; does not handle null/404; may serialize sensitive fields; lacks auditing; token permissions may be stale; worker trusts client-sent job `tenantId`; lacks reauthorization/visibility during export.

**2. Three values:** Path is **requested**; membership/context confirms **authorized tenant**; `invoice.tenantId` from DB is **resource tenant**. Must cross-check per policy, never equate them by assumption.

**3. Context:** AuthN principal, resolve canonical `tenantId` from path, check tenant status and active membership/version, verify role scope, construct context only when valid.

**4. Permissions:** API/PEP checks `invoice:read` in the tenant, invoice belongs to that tenant, and caller is permitted to view the object per owner/project/ACL/classification; serialize only permitted fields.

**5. Stale claim:** No. A validly signed token does not guarantee active membership; it must obey the revocation/freshness contract.

**6. Schema/queries:** Composite key `(tenant_id, invoice_id)`, foreign keys preserving tenant for child records, JOINs and WHERE clauses using verified `tenantId`, plus complementary RLS where appropriate.

**7. PIP error:** Never auto-Permit. Return an inability-to-evaluate error such as 503 or a defined safe state; audit the incident.

**8. Tests:** Altering path tenant, conflicting headers, other-tenant invoice ID, stale role, cache key missing tenant, forged export job tenant, worker reading B's data, GET unauthorized job result, DB side effect after Deny.

**9. Slug change:** Keep canonical tenant ID stable, update slug mapping and aliases/redirects through a controlled process, do not reuse slugs in a way that enables takeover, and always perform AuthZ by ID.

## 24. Tenant identifier implementation checklist

- [ ] Tenant is clearly defined as a data/governance boundary in the product.
- [ ] Canonical tenant ID is stable, unique, and not used as a secret or permission.
- [ ] Tenant ID, slug, account ID, workspace ID, and user ID are not arbitrarily conflated.
- [ ] Requested tenant, resolved tenant, authorized tenant, and resource tenant are distinguished.
- [ ] Tenant from URL/header/body/subdomain is treated only as a selector until verified.
- [ ] Principal AuthN comes from a trusted source; client-declared roles, owners, or tenants are not trusted.
- [ ] Membership/delegation and role assignments have explicit scope, status, and expiration.
- [ ] Policy exists for handling a user belonging to multiple tenants and switching active tenants.
- [ ] Object `tenantId` is fetched from trusted database/resource metadata.
- [ ] PEP checks subject, action, resource, context, and field policies before returning/writing data.
- [ ] TenantAdmin does not become GlobalAdmin; cross-tenant access is a separate reviewed privilege.
- [ ] Data has `tenant_id` or a verifiable tenant ownership chain.
- [ ] Keys, unique constraints, FKs, and JOINs are designed with tenant scope.
- [ ] List, search, count, facet, and pagination queries use valid visibility scopes.
- [ ] Write queries include tenant/status/version conditions; `tenantId` cannot be altered arbitrarily.
- [ ] RLS (if used) has least-privilege DB roles, safe pool contexts, and awareness of custom GUC limits.
- [ ] Caches/ORMs/DataLoaders/CDNs do not serve the wrong principal or tenant.
- [ ] GraphQL node/nested resolvers do not bypass tenant/object/field authorization.
- [ ] Files, signed URLs, search indices, and exports carry trusted tenant scopes.
- [ ] Jobs/queues/webhooks/API keys bind actor, integration, and tenant to the right source.
- [ ] Membership revocation, tenant suspension, and policy version drift take effect per contract.
- [ ] Slug changes, migrations, offboarding, and tenant deletion avoid unsafe ID reuse.
- [ ] Audit distinguishes requested/resolved/authorized/resource tenant and decision.
- [ ] Fail closed when PIP/PDP lacks required data; no Permit means no side effects.
- [ ] Cross-tenant testing covers URL, body, header, JWT, GraphQL, SQL, cache, export, and worker.
- [ ] Tests verify responses, database, jobs, files, and logs; do not assert only HTTP status.

## Key takeaway

**A tenant identifier answers "which tenant is the resource or request referring to?", not "does the principal have permission in that tenant?".** A tenant ID can arrive via path, subdomain, token, or header, but the server must resolve it to a canonical identifier and verify membership/role assignment/delegation within the appropriate scope. Next, every real resource must be verified against **tenant_id** along with action, owner, project, fields, and ABAC conditions; queries and JOINs must preserve scope, and all cache/search/worker/export paths must maintain isolation. **Never grant Permit merely for knowing a tenant ID**; always enforce authorization on the server, fail closed when evidence is missing, clearly audit tenant context provenance, and test paths that could leak cross-tenant data.
