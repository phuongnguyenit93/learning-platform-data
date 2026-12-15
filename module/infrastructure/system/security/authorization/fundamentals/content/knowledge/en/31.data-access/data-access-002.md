# Row-level security: controlling access down to individual data rows

In a multi-tenant SaaS application, Lan works in tenant `T1` and Bình belongs to tenant `T2`. Both call the `GET /documents/:id` API and access the same `documents` table. If the backend runs `SELECT * FROM documents WHERE id = :id` and omits the tenant condition, someone who knows the ID of another tenant's document can receive unauthorized data, even if the UI never displays that document.

**Row-level security (RLS)** adds a boundary inside the **database management system**: which rows can be read, modified, or deleted is filtered according to **policies applied to database roles and execution context**. In PostgreSQL, RLS can enforce conditions on `SELECT`, `UPDATE`, `DELETE`, as well as acceptance criteria on **new rows** for `INSERT`/`UPDATE`. As a result, a business query missing `WHERE tenant_id = ...` can still be blocked by the DB from cross-tenant access—**provided the querying role is actually subject to RLS and policies/context are configured properly**.

RLS is not a system that automatically recognizes which SaaS user is calling. If every request shares a single database role `app_api`, the DB only sees `app_api` unless the application passes trusted principal/tenant context. It is the **combination** of authentication, server-side authorization, and RLS that forms a defense-in-depth barrier.

The **Row-level security** lesson belongs to the **Data access** chapter of module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. The module's goal is to master authorization fundamentals across **subject, action, resource, and context**, distinguish authentication from authorization, practice RBAC, ABAC, object- and tenant-level permissions, server-side enforcement, policy management, auditing, and access vulnerability testing. We use PostgreSQL for concrete illustration while deriving principles applicable to systems supporting row-level filtering.

> **Principle:** **RLS is an enforcement layer close to the data, not a silver bullet replacing the application PEP/PDP.** To be secure, policies must be designed correctly, the DB role must not bypass RLS, tenant/subject context must not be spoofable, queries/transactions must not leak state between requests, and sensitive actions must still be checked on the server.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain **RLS**, the difference between table/column access and **row** access, and when RLS helps prevent BOLA/IDOR or cross-tenant flaws.
2. Interpret `USING` and `WITH CHECK` in PostgreSQL for `SELECT`, `INSERT`, `UPDATE`, and `DELETE`.
3. Design policies based on **tenant**, **subject**, owner, membership, and integrity-protected context, while distinguishing **permissive** from **restrictive policies**.
4. Configure **least-privilege database roles**, `ENABLE/FORCE ROW LEVEL SECURITY`, transaction-scoped context, and connection pooling.
5. Write SQL and TypeScript patterns combining a **server-side PEP**, RBAC/ABAC, field-level restrictions, and RLS queries.
6. Identify bypass paths such as table owners, superusers, `BYPASSRLS`, views/`SECURITY DEFINER`, and high-privilege service accounts.
7. Test multi-tenant, multi-role, `WITH CHECK`, count/error leaks, revocation, races, caching, and access paths that do not pass through RLS.

## 2. Where does RLS sit in the authorization model?

An authorization request can be represented as:

```text
subject  = Lan (authenticated user)
action   = document:read
resource = D42 (row in documents)
context  = tenant T1, session, membership, classification, state

Application PDP -> Is Lan allowed to read D42?
Server PEP      -> Block or route to data-access layer with exact action
DB-level RLS    -> Is this database role allowed to see row D42?
```

### 2.1. Three common permission levels

| Level | Question | Example |
| --- | --- | --- |
| **Table-level** | Can the DB role read table `documents`? | `GRANT SELECT ON documents TO app_api` |
| **Column-level** | Can the DB role read/edit column `secret_note` or `tenant_id`? | `GRANT UPDATE (title, body)`, disallow editing `tenant_id` |
| **Row-level** | **Which rows** can the DB role see or edit? | Tenant T1 cannot see rows belonging to T2 |

These layers **complement**, rather than replace, one another. An RLS policy `USING (tenant_id = T1)` may allow seeing T1 rows, yet **does not automatically filter columns** like `bank_account` or `internal_secret`. Conversely, a column may have a SELECT grant, but if RLS hides the row, that row still will not be returned.

### 2.2. How does RLS support RBAC and ABAC?

- **RBAC** at the DB can use database roles or application roles/memberships to let actor groups perform a class of operations.
- **ABAC** uses row/context attributes such as `tenant_id`, `owner_id`, `classification`, `status`, `department`, or grant state.
- **Object-level permission** can rely on ownership or a per-row share/ACL table.
- **Deny by default**: a table with RLS enabled and no permissive policy matching an operation/role normally prevents rows from being used.

An application-tier `tenant_admin` role is **not automatically equivalent** to the PostgreSQL `postgres` role; mapping them that way can accidentally bypass RLS.

### 2.3. Overall flow

```mermaid
flowchart TD
  A[Browser or API client] --> B[Authentication: real principal]
  B --> C[Service PEP: action, tenant, object, field]
  D[PIP: membership, ACL, resource attributes] --> C
  E[PAP: versioned authorization policy] --> C
  C -->|DENY / error| X[Do not execute]
  C -->|PERMIT| T[DB Transaction: verified context]
  T --> R[PostgreSQL role app_api + RLS]
  R --> P{Row policies for operation}
  P -->|No match| X
  P -->|Match| Q[Scoped query / conditional write]
  Q --> L[Field-filtered result and audit]
```

**Core point:** if a query uses a database role exempt from RLS, the "RLS" boundary in the diagram does not exist. If context is client-controlled, RLS policies may filter by an **attacker-chosen tenant** and lose their protection.

## 3. How does PostgreSQL RLS work?

PostgreSQL enforces row-level policies when `ALTER TABLE ... ENABLE ROW LEVEL SECURITY` is set and the querying role **does not fall under a bypass exception**. Policies can be defined for `SELECT`, `INSERT`, `UPDATE`, `DELETE`, or `ALL`, targeting a list of DB roles.

### 3.1. `USING`: which rows are visible or selectable for operation?

`USING (<boolean expression>)` determines which **existing rows** qualify for an operation:

- `SELECT`: returned rows must satisfy the policy.
- `UPDATE`: existing rows eligible to be updated must satisfy the condition.
- `DELETE`: existing rows eligible to be deleted must satisfy the condition.

Example:

```sql
CREATE POLICY document_tenant_read
ON app.documents
FOR SELECT
TO app_api
USING (tenant_id = app.current_tenant_id());
```

If a request is bound to tenant T1 and the role is subject to RLS, `SELECT * FROM app.documents` can only return rows matching tenant T1. This policy does not automatically decide whether a user in T1 can view **all** private documents unless owner/ACL checks are added.

### 3.2. `WITH CHECK`: is the row written **after** the operation valid?

`WITH CHECK (<boolean expression>)` validates the **new row** values of `INSERT` and `UPDATE`. This is critical to prevent creating or moving rows into another tenant:

```sql
CREATE POLICY document_tenant_insert
ON app.documents
FOR INSERT
TO app_api
WITH CHECK (tenant_id = app.current_tenant_id());
```

When context is T1, an `INSERT` with `tenant_id=T2` is **rejected**, even if the actor was authorized to send a document-creation request.

For `UPDATE`, understand both stages:

```text
USING:
  May the OLD row be selected for update?

WITH CHECK:
  Does the NEW row after update still satisfy the policy?
```

Checking only the old row without protecting the new row can allow an operation to alter tenant/owner/scope contrary to policy. PostgreSQL applies default rules for `WITH CHECK` in certain policies when omitted; **always write it explicitly** for update/insert policies so reviewers can verify it easily.

### 3.3. Behavior summary table

| SQL command | Common clauses | If not satisfied |
| --- | --- | --- |
| `SELECT` | `USING` on each existing row | Row is omitted from results |
| `INSERT` | `WITH CHECK` on the row to be created | Insert fails with RLS error / does not commit |
| `UPDATE` | `USING` on old row and `WITH CHECK` on new row | Old row not selected, or update blocked if new row violates policy |
| `DELETE` | `USING` on the row to be deleted | Row is not selected for deletion |

**Watch HTTP status codes:** if RLS hides a row from `SELECT`, the API may return `404` instead of `403` to limit existence disclosure. However, `UPDATE 0` does not prove a row does not exist: it could be due to RLS, version, status, or another WHERE predicate. Do not leak information via detailed error messages to clients.

### 3.4. Enabling and forcing RLS

```sql
ALTER TABLE app.documents ENABLE ROW LEVEL SECURITY;

-- Table owners normally bypass RLS by default.
-- FORCE requires the owner to obey RLS for this table.
ALTER TABLE app.documents FORCE ROW LEVEL SECURITY;
```

In PostgreSQL, **superusers** and database roles with the **`BYPASSRLS`** attribute can bypass RLS. Table owners normally bypass it too unless `FORCE ROW LEVEL SECURITY` is set. `FORCE` **does not** subject superusers or `BYPASSRLS` roles to policies.

An API should normally query using a database role that **does not own tables, is not a superuser, and lacks BYPASSRLS**; verify enforcement with real tests rather than trusting SQL DDL by inspection.

### 3.5. Permissive policies vs. restrictive policies

PostgreSQL supports two policy combination modes:

- **Permissive** (default): multiple policies applying to the same operation combine with **OR** logic.
- **Restrictive**: restrictive conditions combine with applicable policies using **AND** logic.

```text
For applicable policies:
ALLOW row if
  (at least one permissive policy permits)
  AND (all applicable restrictive policies pass)
```

At least one permissive policy must match for a row to be allowed; **restrictive policies alone do not grant access**. Adding a permissive policy to "fix missing data" can open access too broadly if it lacks tenant boundaries.

Example:

```sql
-- Assumes a permissive read policy already grants access to the right users.
-- Restrictive guard adds a hard tenant requirement.
CREATE POLICY hard_tenant_guard
ON app.documents
AS RESTRICTIVE
FOR ALL
TO app_api
USING (tenant_id = app.current_tenant_id())
WITH CHECK (tenant_id = app.current_tenant_id());
```

**Note:** analyze combinations for `SELECT`, `INSERT`, `UPDATE`, and `DELETE` **separately**. A permissive policy granting `SELECT` does not automatically grant `UPDATE`. In the schema below, we write specific policies rather than relying solely on a "global admin flag."

## 4. Running example: multi-tenant documents

Suppose the system has:

| Subject | Tenant membership | Relationship to document | Requirement |
| --- | --- | --- | --- |
| **Lan** | Active in T1; role `editor` | Owner of `D42` | Read/edit D42 |
| **An** | Active in T1; role `viewer` | Not owner of D42 | Read tenant-visible documents; cannot edit D42 |
| **Bình** | Active in T2; role `editor` | Owner of `D99` | Cannot read/edit T1's D42 |
| **Support operator** | Platform operations role | No default T1 membership | Cannot bypass tenant boundaries with a platform role |

Documents have these fields:

```text
documents:
  id             UUID
  tenant_id      UUID
  owner_id       UUID
  title          TEXT
  body           TEXT
  visibility     private | tenant
  status         draft | published | archived
  locked         BOOLEAN
  version        BIGINT
```

In this illustration, `T1`/`T2` and `D42`/`D99` are **human-readable labels**, while SQL uses real UUIDs. A resource ID is data used for lookup, **not proof of ownership**.

### 4.1. Security invariants

1. Users outside tenant T1 cannot read, modify, create, or delete T1 rows.
2. Users in T1 can only read rows permitted by policy: owner or `visibility=tenant` documents; unauthorized private documents are blocked.
3. Users can only update a document when they are simultaneously the owner, hold an active `editor` role, the document is `draft`, and it is not locked.
4. Clients cannot directly alter `tenant_id`, `owner_id`, or sensitive fields via the title/body update endpoint.
5. The server retains authority over other actions such as `document:share`, `document:delete`, `document:export`, sensitive field reads, and approval workflows.
6. Events, jobs, exports, views, and derived tables must not use elevated privileges to bypass scope.

### 4.2. Example data schema

```sql
CREATE SCHEMA IF NOT EXISTS app;

CREATE TABLE app.documents (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  owner_id UUID NOT NULL,
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  visibility TEXT NOT NULL
    CHECK (visibility IN ('private', 'tenant')),
  status TEXT NOT NULL
    CHECK (status IN ('draft', 'published', 'archived')),
  locked BOOLEAN NOT NULL DEFAULT FALSE,
  version BIGINT NOT NULL DEFAULT 1,
  CHECK (version > 0)
);

CREATE INDEX documents_by_tenant_id
  ON app.documents (tenant_id, id);

CREATE INDEX documents_by_tenant_owner
  ON app.documents (tenant_id, owner_id);
```

**Schema is illustrative only.** Production systems need proper tenant/owner foreign keys, membership status, cross-resource/user integrity protections, audit/versioning, retention, and data classification. **RLS does not replace integrity constraints** or service-layer business rules.

## 5. Designing RLS policies by tenant and owner

The goal in this example is **DB enforcement of tenant and basic object bounds**, while the **business PEP still checks the editor role, action, fields, and extra conditions**. Do not use the `app_api` database role to assume an end user is an editor.

### 5.1. Least-privilege database role

```sql
-- Run under a controlled migration/DBA account; DO NOT run
-- role-management statements with everyday API credentials.
CREATE ROLE app_api LOGIN
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

-- app_api must NOT own app.documents.
-- Table owner and migration roles must be separated from runtime apps.
REVOKE ALL ON app.documents FROM PUBLIC;
GRANT USAGE ON SCHEMA app TO app_api;
GRANT SELECT ON app.documents TO app_api;

-- Illustrative API may only edit title/body and increment version.
-- Do not grant direct UPDATE on tenant_id, owner_id, visibility,
-- status, or locked to the runtime role.
GRANT UPDATE (title, body, version) ON app.documents TO app_api;
```

Do not grant `DELETE`, `TRUNCATE`, `ALTER TABLE`, `CREATE POLICY`, or schema-modification privileges to the runtime role. If the product needs document creation, define a dedicated `INSERT` flow with `WITH CHECK` and minimal insert privileges; never add `GRANT ALL` just to silence a 403 error.

**Security detail:** column `version` update privilege on the DB role is real; the service must use fixed, parameterized SQL and enforce concurrency checks. A SQL injection bug allowing arbitrary SQL execution can exploit everything granted to `app_api`. RLS does not fully stop SQL injection; passing custom session variables is likewise unsafe against arbitrary SQL injection.

### 5.2. Creating fail-closed context-reading functions

The example uses two request-scoped PostgreSQL variables:

```sql
CREATE FUNCTION app.current_tenant_id()
RETURNS UUID
LANGUAGE sql STABLE
SET search_path = pg_catalog
AS $$
  SELECT NULLIF(current_setting('app.tenant_id', true), '')::uuid;
$$;

CREATE FUNCTION app.current_subject_id()
RETURNS UUID
LANGUAGE sql STABLE
SET search_path = pg_catalog
AS $$
  SELECT NULLIF(current_setting('app.subject_id', true), '')::uuid;
$$;
```

If a variable is unset, the function returns `NULL` (or errors if the value is not a valid UUID). In `tenant_id = NULL`, the result is **not TRUE**, so no row is permitted; malformed or missing data must **fail closed**. Never use a fallback like `COALESCE(current_tenant_id(), tenant_id)`—that turns missing context into "all rows match."

Functions default to **SECURITY INVOKER**; do not add unnecessary `SECURITY DEFINER`. Reading a GUC does not create a trust boundary on its own: a DB role can overwrite custom variable `app.tenant_id` if it can run arbitrary SQL. **The API is responsible for verifying actor/tenant, preventing SQL injection, and controlling every SQL statement.**

### 5.3. Enabling RLS and defining the tenant guard

```sql
ALTER TABLE app.documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.documents FORCE ROW LEVEL SECURITY;

-- Mandatory condition: even if another permissive policy is added later,
-- it cannot expand into someone else's tenant.
CREATE POLICY documents_tenant_guard
ON app.documents
AS RESTRICTIVE
FOR ALL
TO app_api
USING (tenant_id = app.current_tenant_id())
WITH CHECK (tenant_id = app.current_tenant_id());
```

This is a **restrictive policy** and does not grant read/write access by itself. With only this policy, `app_api` has no matching permissive policy, so no rows should be expected.

**Important:** different DB roles can have different policies; operations must be evaluated individually. In multi-role designs, verify PostgreSQL role memberships and the policies actually applying to the querying role—never infer them from table names.

### 5.4. Allowing reads for owner or tenant-visible documents

```sql
CREATE POLICY documents_select
ON app.documents
AS PERMISSIVE
FOR SELECT
TO app_api
USING (
  tenant_id = app.current_tenant_id()
  AND (
    owner_id = app.current_subject_id()
    OR visibility = 'tenant'
  )
);
```

With context Lan/T1:

- Document D42 with `tenant_id=T1`, `owner_id=Lan` → can be visible.
- An's document in T1 with `visibility=tenant` → can be visible per the sample policy.
- An's private document in T1 → not visible.
- Any document in T2 → not visible even if `visibility` is `tenant`.

This policy **does not** look up tenant membership directly from the database; it trusts request context previously verified by the PEP. In a real system, **a user who is no longer a member of T1 must be blocked at the API**, even if stale context still mentions `T1`. For stronger defense in depth, a DB membership check can be added, provided read access to the membership table and policy recursion are handled properly (see advanced sections).

### 5.5. Allowing only the owner to update unlocked drafts

```sql
CREATE POLICY documents_update
ON app.documents
AS PERMISSIVE
FOR UPDATE
TO app_api
USING (
  tenant_id = app.current_tenant_id()
  AND owner_id = app.current_subject_id()
  AND status = 'draft'
  AND locked = FALSE
)
WITH CHECK (
  tenant_id = app.current_tenant_id()
  AND owner_id = app.current_subject_id()
  AND status = 'draft'
  AND locked = FALSE
);
```

**USING** blocks updating a T2 row or a row not owned by the actor. **WITH CHECK** blocks a resulting row from violating tenant/owner/status/lock invariants. Column privileges from section 5.1 additionally prevent `app_api` from directly altering `tenant_id`, `owner_id`, or `status` via this endpoint.

Limitation of this example: an owner might **no longer hold an active editor role**. The PEP/service must check the editor role before updating. For stronger DB enforcement, membership/permission checks can be sourced from trusted DB tables, provided membership access and revocation consistency are handled properly—**never trust a claim from the request body**.

### 5.6. What does having no delete/insert policy mean?

In this example, the runtime role **lacks DELETE and INSERT grants** and has no matching permissive policies. A `DELETE FROM app.documents` or `INSERT` attempted by `app_api` will be rejected by SQL/RLS permissions accordingly. If the API needs a delete/restore workflow, define a **separate** permission, policy, audit, and transaction rather than borrowing `document:update`.

**Common mistake:**

```sql
-- WRONG: policy opens all rows because "the app already checked."
CREATE POLICY unsafe_allow_all
ON app.documents
FOR ALL
TO app_api
USING (true)
WITH CHECK (true);
```

In a configuration with only permissive policies, `USING (true)` means **allowing every row permitted by GRANTs**, not "deferring to the API to check." Adding this broad permissive policy to a table without a restrictive tenant guard can shatter the entire tenant boundary. The snippet above **must never be deployed to production**.

## 6. Passing request context safely into PostgreSQL

### 6.1. Context must originate from the verified server

A request may pick `tenantId=T1` via URL, but **must not** choose a tenant by sending:

```http
X-Tenant-Id: T2
X-User-Id: usr_admin
X-Is-Admin: true
```

The server must:

1. Authenticate the principal/session/access token.
2. Verify the principal is active and holds appropriate membership/permissions in the requested tenant.
3. Determine the fixed **action** from the route/service method.
4. Load/open the resource within the proper tenant scope and check object policy.
5. Only then pass the **verified** `tenantId` and `subjectId` into the database transaction.

A client may request a tenant switch, but the server must re-verify membership and token/tenant binding per policy. If Lan's membership in T1 is revoked, **never** set context T1 for sensitive queries merely because Lan knows the tenant ID.

### 6.2. Use transaction-scoped settings, not arbitrary session-wide context

With connection pooling, **session-level `SET app.tenant_id=...` can persist on the connection after the request ends**, causing the next request to inherit the wrong tenant. Instead, set context via `SET LOCAL` or `set_config(..., true)` inside the **current transaction**.

```sql
BEGIN;

-- Two UUIDs verified by the server from authn + tenant membership.
SELECT
  set_config('app.tenant_id', :verified_tenant_uuid, true),
  set_config('app.subject_id', :verified_subject_uuid, true);

-- Query using a database role subject to RLS.
SELECT id, title, body, version
FROM app.documents
WHERE id = :document_uuid;

COMMIT;
```

The `true` argument of `set_config` makes the value **local to the transaction**, not persistent for the session. After `COMMIT/ROLLBACK`, the local value no longer applies to subsequent transactions. On error, roll back and **release the connection back to the pool in `finally`**, avoiding long-lived open transactions or unscoped queries.

**Never run `SET LOCAL` on one connection and execute SQL on another**; with pools or transaction pooling, both setting context and querying must use **the same logical transaction/connection**.

### 6.3. TypeScript wrapper for an RLS-context transaction

```ts
// TypeScript pseudocode with pg; not standalone runnable.
import type { Pool, PoolClient } from "pg";

type VerifiedRequestScope = Readonly<{
  actorId: string;    // UUID from verified identity service.
  tenantId: string;   // UUID with verified membership/token binding.
}>;

async function inRlsTransaction<T>(
  pool: Pool,
  verified: VerifiedRequestScope,
  work: (client: PoolClient) => Promise<T>,
): Promise<T> {
  // verifyScope() must obtain facts from a trusted source,
  // never construct VerifiedRequestScope from req.body.
  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    await client.query(
      "SELECT set_config('app.tenant_id', $1, true), " +
      "set_config('app.subject_id', $2, true)",
      [verified.tenantId, verified.actorId],
    );

    const result = await work(client);
    await client.query("COMMIT");
    return result;
  } catch (error) {
    try {
      await client.query("ROLLBACK");
    } catch (rollbackError) {
      reportRollbackFailure(rollbackError);
    }
    throw error;
  } finally {
    client.release();
  }
}
```

This function **assumes** the pool connects as `app_api` (which does not bypass RLS) and that the UUIDs are validated. `reportRollbackFailure` is illustrative. For a multi-operation transaction, **every query must run on the exact `client` that set the context**—never call `pool.query()` mid-transaction and let another connection run an unscoped query.

### 6.4. Warning: custom GUCs are not signed credentials

This is a critical limitation:

```sql
-- Illustrates what an attacker must never be allowed to execute.
SELECT set_config('app.tenant_id', 'some-other-tenant-uuid', true);
```

PostgreSQL custom settings do not verify that the SaaS user is authorized for that tenant. If SQL injection allows an attacker to call `set_config` or execute arbitrary SQL under the same DB role, they can change context and context-dependent policies can be bypassed. Never claim GUC-based RLS stops all SQL injection.

Mitigations include:

- **Parameterized queries**—never concatenate SQL from untrusted IDs, filters, sort orders, or client fragments.
- Never expose APIs allowing users to run arbitrary SQL under `app_api`.
- Least-privilege DB roles; restrict raw SQL/debug consoles, functions, and schema rights.
- Use a standardized data-access layer and test tenant context across every entry point.
- For high-risk workloads, consider **DB role per tenant/principal**, physical isolation, or context verification using sources an arbitrary caller cannot alter.
- Control connection pooling, statement caching, and trusted function execution.

RLS here is **defense in depth** against forgotten tenant predicates, not a replacement for preventing malicious/injected SQL from running with application DB privileges.

### 6.5. Transaction pooling and queries outside transactions

When using PgBouncer in transaction pooling mode, **session state is not guaranteed to remain on the same backend connection across transactions**. Never set tenant context via session-level `SET` in one request and rely on it in the next. Use `BEGIN` + `set_config(..., true)` + queries within the same transaction; test thoroughly against the real driver/ORM and pooler.

A query executed outside a transaction after local context has expired will **see no rows or fail closed**, rather than silently picking up the prior request's context. That behavior is far preferable to a tenant leak. Never "fix" it by removing RLS or setting a global default tenant.

## 7. Combining RLS with API/service PEPs

RLS can block rows outside the tenant and owner, yet **does not understand the full business meaning** of `PATCH /tenants/T1/documents/D42/rename`. For instance, renaming may require the `editor` role, an unarchived document, quotas, recent MFA, or approval—which the application PEP/PDP must check.

### 7.1. Derive action from the route, not self-reported data

| Endpoint | Server action | RLS supports | Business PEP must add |
| --- | --- | --- | --- |
| `GET /tenants/:t/documents/:id` | `document:read` | Visible rows by tenant/owner | Active membership, field policy, classification |
| `PATCH /tenants/:t/documents/:id/rename` | `document:update-title` | Blocks updates for wrong tenant/owner/status | Editor role, input validation, version, revocation |
| `POST /tenants/:t/documents` | `document:create` | `WITH CHECK` protects new rows | Create permission, quota, server-set owner/tenant |
| `DELETE /tenants/:t/documents/:id` | `document:delete` | `USING` can restrict deletable rows | Role/action, object state, audit, approval |
| `GET /tenants/:t/documents/export` | `document:export` | Filters rows by tenant | Export permission, data classification, artifact lifetime |
| `POST /tenants/:t/documents/:id/share` | `document:share` | Insufficient if ACLs live in another table | Share permission / ACL transaction / SoD |

A new endpoint without an explicit action mapping or policy must **deny by default**; never let `document:read` implicitly unlock `document:export`.

### 7.2. RBAC/ABAC decision before writing

A pure authorization function (small PDP) for renaming a title:

```ts
type Role = "viewer" | "editor" | "tenant_admin";

type VerifiedActor = Readonly<{
  id: string;     // UUID obtained from authentication and IAM
  active: boolean;
  authenticated: boolean;
}>;

type CurrentMembership = Readonly<{
  tenantId: string;
  subjectId: string;
  roles: readonly Role[];
  active: boolean;
  version: number;
}>;

type DocumentRow = Readonly<{
  id: string;
  tenant_id: string;
  owner_id: string;
  status: "draft" | "published" | "archived";
  locked: boolean;
  version: number;
}>;

type Decision =
  | { effect: "PERMIT"; action: "document:update-title" }
  | { effect: "DENY"; reason: string };

function authorizeTitleUpdate(
  actor: VerifiedActor | null,
  membership: CurrentMembership | null,
  document: DocumentRow | null,
  tenantId: string,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!actor?.authenticated || !actor.active) {
    return deny("INVALID_ACTOR");
  }
  if (!membership?.active ||
      membership.subjectId !== actor.id ||
      membership.tenantId !== tenantId ||
      !membership.roles.includes("editor")) {
    return deny("ROLE_OR_MEMBERSHIP_INVALID");
  }
  if (!document || document.tenant_id !== tenantId ||
      document.owner_id !== actor.id) {
    return deny("RESOURCE_OUTSIDE_SCOPE");
  }
  if (document.status !== "draft" || document.locked) {
    return deny("DOCUMENT_NOT_EDITABLE");
  }
  return { effect: "PERMIT", action: "document:update-title" };
}
```

This is an **example policy**: another system might allow an editor collaborator to rename on behalf of the owner. What matters is that the decision is made **on the server**, never trusting `req.body.role`, `req.body.ownerId`, or permission lists shown on the frontend.

### 7.3. HTTP handler must enforce transaction and row scope

```ts
// Express-like pseudocode; identity/policy/repository and audit
// functions are integration points the application must implement.
app.patch(
  "/tenants/:tenantId/documents/:id/rename",
  requireVerifiedSession,
  async (req, res) => {
    try {
      const actor = await identity.currentActor(req.auth);
      if (!actor?.authenticated || !actor.active) return res.sendStatus(401);

      const tenantId = parseUuid(req.params.tenantId);
      const documentId = parseUuid(req.params.id);
      const newTitle = parseStrictRenameBody(req.body).title;
      const expectedVersion = parseIfMatchVersion(req.headers["if-match"]);
      if (expectedVersion === null) return res.sendStatus(400);

      // PIP verifies active membership from a trusted source,
      // not treating path/body tenantId as permission.
      const membership = await membershipPip.currentFor(
        actor.id, tenantId
      );
      if (!membership?.active ||
          !membership.roles.includes("editor")) {
        return res.sendStatus(403);
      }

      const result = await inRlsTransaction(
        pool,
        { actorId: actor.id, tenantId },
        async (db) => {
          const loaded = await db.query<DocumentRow>(
            "SELECT id, tenant_id, owner_id, status, locked, version " +
            "FROM app.documents WHERE id = $1",
            [documentId],
          );
          const doc = loaded.rows[0] ?? null;
          const decision = authorizeTitleUpdate(
            actor, membership, doc, tenantId
          );
          if (decision.effect !== "PERMIT") {
            return { outcome: "DENY" as const, decision };
          }

          // UPDATE remains guarded by RLS + WHERE + optimistic version.
          const updated = await db.query(
            "UPDATE app.documents " +
            "SET title = $1, version = version + 1 " +
            "WHERE id = $2 AND tenant_id = app.current_tenant_id() " +
            "AND owner_id = app.current_subject_id() " +
            "AND status = 'draft' AND locked = FALSE AND version = $3 " +
            "RETURNING id, version",
            [newTitle, documentId, expectedVersion],
          );
          if (updated.rowCount !== 1) {
            return { outcome: "CONFLICT" as const };
          }
          await auditOutbox.addWithinTransaction(db, {
            actorId: actor.id, tenantId, documentId,
            action: "document:update-title",
            result: "COMMITTED",
          });
          return { outcome: "UPDATED" as const };
        },
      );
      if (result.outcome === "DENY") return res.sendStatus(403);
      if (result.outcome === "CONFLICT") return res.sendStatus(409);
      return res.sendStatus(204);
    } catch (error) {
      reportAuthorizationOrDatabaseFailure(error);
      return res.sendStatus(503);
    }
  },
);
```

This code is **integration pseudocode**, not a runnable application. `parseUuid()`, `parseStrictRenameBody()`, `membershipPip.currentFor()`, and `auditOutbox.addWithinTransaction()` must be implemented and tested. For state-changing cookie-authenticated endpoints, add architectural **CSRF defense**; `requireVerifiedSession` does not handle CSRF automatically.

**Two main locks:** the application PDP can reject because the user is not an editor, while RLS rejects rows outside tenant/owner scope. Even if a developer forgets `AND tenant_id` in `SELECT`, RLS still has a chance to block T2's row when the app role is subject to RLS. However, **RLS does not know** whether `membershipPip` is still active at commit time; that is a TOCTOU concern addressed by the contract in section 10.

### 7.4. Missing rows do not mean a resource does not exist

In `SELECT ... WHERE id=:id`, if RLS filters out private document D99 or tenant T2's document, the result may be `0 rows`. The application must not invoke a higher-privilege API to "check whether it really exists" and then return `403: D99 belongs to Bình` to an unauthorized caller.

Depending on product policy, return `404` for out-of-scope resources or a generic error; avoid differences in body, status, or timing that leak existence, classification, or ownership outside the caller's permissions.

## 8. RLS does not replace field-level, membership, or complex object permissions

### 8.1. Blocking rows does not block individual columns

Suppose the `documents` table adds `secret_api_key`, `billing_account`, and `internal_note`. RLS may let Lan read row T1/D42, yet not every viewer in T1 should automatically read those fields.

```sql
-- Example: instead of GRANT SELECT on the whole table to every DB role,
-- grant only the columns the endpoint projection actually needs.
GRANT SELECT (
  id, tenant_id, owner_id, title, visibility, status, version
) ON app.documents TO app_readonly;
```

This GRANT assumes role `app_readonly` **has already been created by the DBA with matching RLS policies**; it is not meant for the `app_api` role from the earlier example. A DB role granted full-table `SELECT` can still read sensitive columns if policies do not restrict columns.

Strategies:

1. **Column-level GRANT/REVOKE** for DB roles split by purpose.
2. **Service-layer field serializer/PDP**: return only permitted attributes even when RLS makes the row visible.
3. **Minimal-column views/projections** with dedicated view-reading roles, verifying `SECURITY INVOKER`/`DEFINER` semantics.
4. **Separate tables for highly sensitive data** with dedicated grants, RLS, encryption, and access policies.

In all cases, never run `SELECT *` and return the raw database object as JSON when field-level protection is required.

### 8.2. Tenant membership must come from an authoritative source

The earlier RLS policy trusted `app.current_tenant_id()` and `app.current_subject_id()`. If membership changes mid-request, DB conditions might not automatically know. Membership checks can be added inside policies:

```sql
-- Extension idea, NOT directly applicable as-is:
-- SELECT 1 FROM app.tenant_memberships m
-- WHERE m.tenant_id = app.current_tenant_id()
--   AND m.subject_id = app.current_subject_id()
--   AND m.state = 'ACTIVE'
--   AND m.role IN ('viewer', 'editor', 'tenant_admin')
```

However, that approach raises real security and engineering questions:

- Does the DB role have **`SELECT` privilege** on the membership table? If so, could it expose members of other tenants?
- Does the membership table also have RLS? Could a policy querying it cause **cycles/recursion** with the `documents` policy?
- Do role/ACL-dependent policies need **locks/versioning** while jobs or transactions are writing?
- Could a `SECURITY DEFINER` helper checking membership run under an overly broad role or allow SQL injection via `search_path`?
- Could stale membership caches cause the PEP to accept a revoked user?

For safe production use, establish a clear architecture for the **membership PIP**, DB access rights, and source of truth. RLS can check tenant/owner while the business PDP verifies membership; or the DB can verify membership via separately reviewed mechanisms. Never copy an `EXISTS` into RLS and assume every problem is solved.

### 8.3. ACLs and collaborators must bind to the exact resource

An owner-only policy does not capture collaborators:

```text
document: D42, tenant T1, owner Lan
collaborator:
  user An
  relation editor
  expiresAt 2026-11-30T00:00:00Z
  state ACTIVE
```

If `document_collaborators` is added, check **tenant_id, document_id, user_id, relation, state, expiry**, and any inherited membership. A relation on D42 must not grant access to D43 or to a document with the same ID in another tenant. If using ACLs inside RLS, design indexes, RLS on the relation table, and subquery race protections; per-object permissions cannot be collapsed into a tenant-wide `role='editor'`.

### 8.4. RLS does not automatically stop mass assignment

An endpoint calling:

```ts
// WRONG: SQL/ORM accepts every field the client sends.
const patch = req.body;
await repository.update(documentId, patch);
```

lets an attacker try changing `owner_id`, `tenant_id`, `locked`, `visibility`, or sensitive columns. `WITH CHECK` blocks some row-scope changes, yet cannot tell **which fields the operator is permitted to edit** if the resulting row still passes the policy.

Use **per-action field allowlists**, DB column grants, and proper auditing. For a PATCH mixing one valid field and one unauthorized field, the sample policy may require **rejecting the whole request** rather than partially writing.

### 8.5. RLS cannot distinguish every business action on its own

The same SQL `UPDATE documents` statement may correspond to renaming, transitioning state, sharing, marking approved, or transferring ownership. Row-level RLS policies do not automatically enforce **SoD, quotas, approvals, or MFA** per business operation.

Create explicit service methods and permissions such as `document:update-title`, `document:share`, and `document:change-owner` instead of a generic `update-any-field` endpoint. RLS guards row scope; the business PEP/PDP guards **action semantics**.

## 9. Key PostgreSQL bypass paths and limitations

Having a `USING (tenant_id = ...)` policy in the schema does not guarantee every access path goes through it. Review the **actual querying database role**, SQL shape, views/functions, jobs, exports, and operations.

### 9.1. Table owners, superusers, and `BYPASSRLS`

| Actor/DB role | PostgreSQL default for RLS | Control |
| --- | --- | --- |
| Normal runtime role, no bypass | Subject to table RLS when enabled | Use for normal APIs |
| Table owner | Normally bypasses RLS on owned tables | `FORCE ROW LEVEL SECURITY` and never use owner for APIs |
| Superuser | Can bypass RLS | Never use superuser credentials for applications |
| Role with `BYPASSRLS` | Can bypass RLS | Do not grant to runtime/service workers unnecessarily |
| Migration/DBA role | Can alter schemas and policies | Isolate from API, monitor, require approval |

If an application runs as table owner or superuser, an RLS test using that API credential may return all rows. Never test solely as `postgres` and conclude the policy works for real runtime roles.

### 9.2. `row_security = off` is not a privilege for normal roles to bypass policies

PostgreSQL has a `row_security` setting. For roles without bypass privileges, setting `row_security=off` **does not simply disable row filtering to expose data**: it can cause queries subject to RLS to fail with an error. It is an option to detect when filtering would occur (e.g., in certain backup workflows), **not** a way to turn off enforcement in APIs.

Never write a fallback like:

```text
Query fails due to RLS -> retry with owner/superuser connection.
```

That defeats the very protection intended. When privileged maintenance is needed, give it a **separate workflow, service identity, tenant/data scope, approval, and audit**.

### 9.3. Views can execute with the view creator's privileges

A normal view may access underlying tables with the **view owner's** privileges per PostgreSQL semantics. If the view owner can bypass RLS on those tables, users querying the view risk seeing rows they could not see when querying the base table directly.

On PostgreSQL versions supporting **security-invoker views** (PostgreSQL 15+), you can use:

```sql
-- Illustrated for PostgreSQL versions supporting security_invoker.
CREATE VIEW app.document_catalog
WITH (security_invoker = true)
AS
SELECT id, tenant_id, title, visibility
FROM app.documents;
```

With `security_invoker=true`, base-table privileges and RLS are evaluated as the **invoking user** rather than the view owner under the corresponding semantics. Verify the PostgreSQL version and view/table privileges, especially if frameworks auto-generate views.

**Never assume a view listing only a few columns is safe.** A view might filter columns properly while running under a role that reads other tenants' rows; both **row-level and field-level** checks must hold.

### 9.4. `SECURITY DEFINER` functions must be treated as privileged APIs

A `SECURITY DEFINER` function runs with the privileges of the **function owner**. If that owner can bypass RLS, the function can become a backdoor retrieving out-of-scope data.

```sql
-- Risky pseudocode: DO NOT use directly.
-- CREATE FUNCTION app.get_any_document(...)
-- RETURNS ...
-- SECURITY DEFINER
-- AS $$ SELECT * FROM app.documents WHERE id = input_id $$;
```

If business logic requires a privileged function to read memberships/ACLs, design it deliberately: least-privilege owner, fixed `search_path`, no unvalidated dynamic SQL, parameterized queries, `REVOKE EXECUTE` from unnecessary roles, tenant/action/object checks, and auditing. **`EXECUTE` on a function is a data access privilege requiring review**, not a harmless implementation detail.

### 9.5. Privileges that RLS does not guard the same way

RLS primarily governs **row access** via relevant DML; do not assume it protects every operation:

- `TRUNCATE` and many DDL commands do not apply RLS row filters like `DELETE`; only roles with the corresponding privilege can run them, so **do not GRANT them** to APIs.
- **Unique constraints, primary keys, and foreign key integrity** checks can operate independently of RLS visibility to preserve integrity. Error messages can create **existence oracles**.
- Functions, triggers, background maintenance, extensions, replication/backups, and privileged service roles can access data under different privileges; threat-model and scope them separately.
- Indexes, constraints, and database metadata can leak indirect information if the API exposes raw errors or improper counts/states.

### 9.6. Unique constraints and cross-tenant existence errors

For example, if `documents.external_code` has a **table-wide** unique constraint, a T1 user trying to create a code matching a T2 document may receive a uniqueness error even though RLS hides T2's row. That can disclose that the code exists.

When business semantics allow, consider tenant-scoped constraints:

```sql
-- Illustrative example after designing an external_code column.
-- UNIQUE (tenant_id, external_code)
```

Not all uniqueness can be tenant-scoped (for instance, globally unique identifiers), so assess **error messages and inference risks**. APIs should return consistent errors without disclosing another tenant's row names or owners.

### 9.7. Querying across schemas, tables, and storage

If an API joins `documents` with `document_collaborators`, `tenant_memberships`, and `attachments`, enabling RLS only on `documents` is rarely enough. A direct query against `attachments` could expose data that the `GET document` route protected.

Stores outside PostgreSQL—such as Redis, Elasticsearch, object storage, data warehouses, CDNs, search indexes, analytics projections, and exported CSVs—**do not inherit the source database's RLS policies**. Every channel needs corresponding tenant/object/field authorization.

### 9.8. Partitioned tables, materialized views, and data copies

When partitions or materialized views exist, test the **actual query paths**:

- Policies on a **partitioned parent** must be tested both when querying through the parent and if anyone can access **partitions directly**; do not assume all paths behave identically.
- A **materialized view** stores its own materialized data rather than dynamic base-table rows; read permissions for it must be designed explicitly even when source tables have RLS.
- Backups, replication, ETL/exports, and caches move data to other contexts that need proper scope and retention; never claim "the export file is safe because the source has RLS."

An integration test calling one repository method is not enough to prove every read path enforces policy.

## 10. Consistency, revocation, concurrency, and performance

### 10.1. RLS does not automatically solve TOCTOU in business policies

Suppose:

```text
t1: Lan has active T1 editor membership; service PDP -> PERMIT.
t2: Admin revokes Lan's editor role.
t3: Service updates document T1/D42 with context Lan/T1.
```

The sample RLS policy checks **tenant + owner + draft/lock**, but does not query the editor role from the DB. If the service relies on an old membership snapshot, the update at t3 **can still succeed**. This is a **Time-of-check to time-of-use (TOCTOU)** vulnerability if the revocation contract requires blocking before t3.

Mitigations:

1. **Membership/ACL version**: bind the PEP decision to a version; reject at commit if the version changed.
2. **Transactions and appropriate row locks**: keep related permission and resource records consistent over the operation.
3. **Conditional update/SQL predicates**: verify tenant, owner, status, and document version in the DB.
4. **Live permissions in DB policy**: when designed safely, RLS can read current membership; still account for races and snapshot isolation.
5. **Policy/grant epochs**: never serve cached PERMITs after permissions are revoked.

**Checking `document.version` alone cannot detect a revoked role** if roles live in another table and do not increment the document's version. The consistency contract must define **the authority freshness boundary** and blocking mechanism commensurate with risk.

### 10.2. Policies using secondary tables can race

In PostgreSQL, if an RLS policy contains a subquery reading a role/membership table, the policy is evaluated under the **query's snapshot and transaction semantics**. During concurrent updates to permissions and resources, a subquery might observe an older snapshot while other state changes concurrently.

Safe implementation requires understanding isolation levels, lock ordering, deadlock avoidance, and checking within a consistent boundary. Some designs use locking reads in trusted functions or serializable transactions for critical operations, **but never blindly add `FOR UPDATE` inside policies**: it alters performance, changes privilege requirements, and can cause deadlocks.

### 10.3. ORM snapshots and identity maps

An ORM may cache entities per request/session or use an identity map. A row fetched before a role/tenant changed does not vanish from memory when RLS subsequently blocks a new query.

Never use cached entities from tenant T1 when the request/service context switches to T2. Never span a single DB transaction or customer context across multiple tenants, and never share an ORM session across tenants without clear isolation. RLS only governs reads/writes that **actually hit the DB**; it does not purge data already loaded in application memory.

### 10.4. Caches must distinguish principal, tenant, action, and fields

A cache key of `documentId` can be dangerous if the same object has different projections by user or tenant. For example:

```text
cache["D42"] = fullDocumentForOwnerLan
An (viewer) requests D42 -> service returns cache["D42"]
=> private columns leaked despite accurate DB RLS/field policies.
```

Use appropriate cache keys, versioning/invalidation, or field projections: `tenantId + subjectId/permission context + resourceId + action + policyVersion + field-level view + relevant grant epochs`. You do not have to list every raw attribute verbatim in the key string, but every factor affecting the decision must be represented.

Caches cannot be trusted as live authority when roles/relations are revoked without invalidation. For sensitive operations, recheck at PEP and commit.

### 10.5. Query plans and indexes under complex policies

RLS appends predicates to every query, adding overhead if policies query membership tables, call expensive functions, or lack tenant/resource indexes. To manage this:

- Index `(tenant_id, id)`, `(tenant_id, owner_id)`, and frequently queried relation/status columns.
- On ACL tables, index `(tenant_id, resource_id, subject_id)` along with relevant state columns.
- Measure with `EXPLAIN (ANALYZE, BUFFERS)` in a safe test environment using **the real runtime role and context**.
- Avoid policy functions with side effects, dynamic SQL, or per-row network calls.
- Test both small tenants and very large tenants, pagination/sorting/search, multi-table joins, and batch updates.

**Never solve performance problems by turning off RLS or granting runtime `BYPASSRLS`.** Optimize policies, indexes, data layout, and queries; if SLAs still cannot be met, any architectural change must undergo security review.

### 10.6. What happens when RLS or the PIP fails?

Missing `current_setting`, malformed context UUIDs, missing app role GRANTs, failing policy functions, unavailable policy/PIP stores, or connection pools failing to preserve transactions must **fail closed**.

```text
No trusted context -> do not PERMIT.
Policy evaluation error -> do not fall back to SELECT as DB admin.
SELECT returns 0 rows -> do not query with higher privileges to locate hidden rows.
UPDATE affects 0 rows -> do not report success.
Mandatory audit fails -> follow transaction/outbox contract; never
  claim nothing was written if the DB actually committed.
```

HTTP may return `403`, `404`, `409`, or `503` depending on cause and contract, but **must never expose unauthorized data or side effects**.

## 11. Testing RLS with real database roles and request contexts

Because RLS is **DB-side enforcement**, tests that only call an application PDP function are insufficient. Combine:

1. **Database tests:** connect as the real non-bypass app role, set tenant/subject context as in production, run `SELECT/INSERT/UPDATE/DELETE`, and verify returned rows.
2. **Service/API integration tests:** send HTTP requests with real users/sessions, membership PIP, policies, connection pool, ORM, and audits.
3. **Concurrency tests:** revoke membership or alter status/owner/context mid-flight.
4. **Cross-entrypoint tests:** REST, GraphQL, workers, exports, views, search, admin consoles, and materialized views.

### 11.1. Test with the real role, not only as DBA

Example check in an **isolated test database**, using the tables and policies above:

```sql
-- Example assumes test UUIDs are pre-provisioned:
-- 11111111-1111-4111-8111-111111111111: tenant T1
-- 22222222-2222-4222-8222-222222222222: tenant T2
-- aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa: subject Lan
-- bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb: subject Bình
--
-- Connect using the actual database role app_api in tests;
-- must NOT be superuser/owner/BYPASSRLS.
BEGIN;
SELECT
  set_config(
    'app.tenant_id', '11111111-1111-4111-8111-111111111111', true
  ),
  set_config(
    'app.subject_id', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', true
  );

SELECT id, tenant_id, owner_id, title
FROM app.documents
ORDER BY id;

ROLLBACK;
```

Expected: only **T1** rows where Lan is owner or `visibility=tenant` are returned. T2 rows must be absent even though the query has no `WHERE tenant_id=...`. **If tests run as superuser or an unforced table owner, results will not represent production.**

### 11.2. Test with missing context to verify fail-closed behavior

```sql
BEGIN;

-- Do not set app.tenant_id or app.subject_id.
-- Test environment must ensure the connection carries no stale session context.
SELECT id, title FROM app.documents;

ROLLBACK;
```

Expected: **zero rows visible**, or a safe context/policy failure—never returning all rows. To ensure no stale session-level state lingers, use a fresh connection or reset session state in the test harness. Never run a single test and claim connection pooling is safe.

### 11.3. Test that tenant T1 cannot spoof T2 results via URL

```text
HTTP authenticated subject Lan
  GET /tenants/T1/documents/D99  (D99 actually belongs to T2)
  -> PEP/rules/DB RLS: does not return T2 row

HTTP authenticated subject Lan
  PATCH /tenants/T2/documents/D99
  Body: {"ownerId":"usr_lan","title":"Attacker"}
  -> T2 membership invalid: DENY
  -> T2 DB unchanged
```

This test must inspect both the HTTP response and DB state **before and after**. An API that returns `403` yet still updates the row because code forgot `return` is an **enforcement failure**, even if the DB policy looks correct.

### 11.4. Test `WITH CHECK` on new rows

If a creation workflow has an `INSERT` policy and DB insert grant, test:

```text
Context T1:
  INSERT row tenant_id=T1  -> may pass RLS; still requires business policy.
  INSERT row tenant_id=T2  -> RLS WITH CHECK must block.

Context T1, old row T1:
  UPDATE tenant_id=T2      -> blocked by WITH CHECK / column GRANT.

Context T1, old row T2:
  UPDATE row T2            -> blocked by USING on old row.
```

Because the example in section 5 **did not grant INSERT** or declare a permissive INSERT policy, a "valid" insert test cannot run directly under `app_api` without building a dedicated policy. **Never loosen production permissions just to test**; configure an appropriate test database setup/role.

### 11.5. Test policy combination

To verify OR/AND semantics:

```text
Permissive SELECT A: owner = current_subject.
Permissive SELECT B: visibility = tenant.
Restrictive ALL G: tenant_id = current_tenant.

T1 owner                 -> A=true, G=true  => visible.
T1 tenant row            -> B=true, G=true  => visible.
T1 private other owner   -> A=false, B=false => hidden.
T2 tenant row            -> B=true, G=false => hidden.
No permissive policy for UPDATE -> no update permission,
  even though restrictive G=true.
```

Verify that adding a new permissive policy to a table does not accidentally **OR-open** every tenant. If any query's results change after a migration adds a policy, investigate policy composition before deploying.

## 12. Row-level security test matrix

Test across multiple identities and tenants. On `DENY`, assert **no row/field leaks, no DB changes, and no mistakenly dispatched jobs, exports, or log disclosures**.

| Test case | Context | Expected result |
| --- | --- | --- |
| RLS enabled, policy present | Runtime `app_api` reads with Lan/T1 context | Only rows visible under policy |
| RLS enabled, no permissive policy | Role lacks a policy for the action | **Default deny** |
| Role lacks GRANT SELECT | RLS SELECT policy exists, SQL privilege missing | Cannot SELECT |
| Role lacks UPDATE privilege | UPDATE policy exists, SQL GRANT missing | Cannot update |
| Superuser role | Query using admin DB role | Test highlights bypass; never use for API |
| Owner without FORCE | Table owner queries own table | Test catches owner bypass |
| FORCE set, role has BYPASSRLS | Runtime accidentally holds BYPASSRLS | Bypass still possible; config must remove it |
| Context T1 owner Lan | D42 in T1, owned by Lan | Can view D42 |
| Context T1 viewer An | Lan's private D42 | Cannot view D42 |
| Context T1 viewer An | Tenant-visible D42 | Can view D42 if PEP membership passes |
| Cross-tenant T2 | Lan/T1 queries D99/T2 | Cannot see T2 |
| Context missing tenant | `app.tenant_id` unset | Returns no rows / does not permit |
| Non-UUID tenant context | Garbage value | Safe error, never falls back to all rows |
| Context missing subject | Private row needs owner match | Cannot see private row |
| Wrong subject in GUC | Client attempts to claim `actorId=Bình` | API refuses to set trusted context from body |
| Spoofed tenant header | Client sends `X-Tenant-Id:T2` | Does not grant tenant access |
| Tenant-switch request | Lan no longer a T1 member | PEP refuses to set T1 context for sensitive actions |
| RLS with only restrictive policy | No permissive policy | Does not permit on its own |
| Broad permissive OR added | `USING (true)` policy accidentally introduced | Review/test detects scope widening |
| Restrictive tenant guard | Permissive select for tenant documents | Does not open other tenants |
| UPDATE owner draft | Lan/T1 owns D42, active editor role | Can update per contract |
| UPDATE non-owner | An/T1 is editor but not owner | RLS UPDATE denies per sample policy |
| UPDATE archived | Lan owns document, status archived | **DENY** |
| UPDATE locked | Lan owns document, locked | **DENY** |
| UPDATE stale version | If-Match mismatch | 0 rows / conflict, no write |
| UPDATE `tenant_id` | Client tries moving T1 row to T2 | Blocked by column grant / `WITH CHECK` |
| UPDATE `owner_id` | Client tries changing owner | Blocked by column grant / policy |
| UPDATE forbidden field | PATCH includes `classification`/`acl` | Blocked by field-level policy |
| INSERT T2 from T1 context | Insert workflow has `WITH CHECK` | RLS blocks cross-tenant new row |
| UPDATE 0 rows | Resource hidden by RLS or version changed | Must not report update succeeded |
| DELETE without GRANT | `app_api` calls DELETE | Cannot delete |
| TRUNCATE as runtime | TRUNCATE not granted | Cannot wipe table |
| `SELECT *` field leak | Row visible, contains secret column | Field policy/GRANT blocks unauthorized data |
| RLS on main table, missing on attachment | Request downloads file by attachment ID | Integration test catches/blocks bypass path |
| View owner bypass | View created under privileged role | Test detects out-of-scope rows |
| `security_invoker` view | PostgreSQL version supports option | Privileges/RLS follow invoker, properly configured |
| `SECURITY DEFINER` function | Function owner reads unrestricted | Test detects/limits `EXECUTE` privilege |
| RLS with ACL subquery | Membership table also has RLS | No recursion / membership leak |
| Collaborator grant on D42 | Editor relation on D42, not D43 | D43 cannot be updated |
| Stale policy cache | Editor role revoked | Stops permitting per revocation contract |
| Revocation before commit | Membership changes between check/update | Fence/transaction blocks unauthorized write |
| Document moved tenant | Resource moves T1→T2 before query | Only valid scope applies, no leak |
| Connection pool requests A/B | A is Lan/T1, B is Bình/T2 | No tenant context reuse |
| Query outside transaction | `SET LOCAL` expired | Missing context fails closed |
| PgBouncer transaction pooling | Query and context set in same transaction | Context neither lost nor borrowed |
| ORM uses different connection | Transaction context on A, query on B | Test catches bug and blocks |
| Policy version changes | Rules tighten permissions | Does not fall back to wider old policy |
| SQL injection attempt | Input tries SQL injection or `set_config` | Parameter binding prevents arbitrary SQL execution |
| Global uniqueness constraint | Value collides with another tenant's row | Does not disclose owner; review oracle |
| FK/unique error | Error hints at row existence | Public response leaks no metadata |
| Read-only report | Report uses privileged DB read role | Apply authz to reports and roles |
| Search/index | Elasticsearch holds T2 rows | Equivalent tenant/object scope; do not rely on source RLS |
| Export/CSV | User views T1 list and downloads CSV | No out-of-scope rows/fields in file |
| Materialized view | Data warehouse snapshots all tenants | Dedicated authorization for views/exports |
| GraphQL resolver | Queries nested fields from other tables | RLS/field PEP not bypassed |
| Background job | Worker has privileged credential | Separate worker scope/service auth and job authz |
| Audit DB commit | PDP PERMIT, update fails on version | Audit reflects conflict, does not log fake commit |
| Database dependency failure | Policy function/context/query errors | Fail closed; never retry as superuser |
| Side-channel count | User reads `COUNT(*)`/stats leaking T2 | Never return out-of-scope counts |
| Malformed payload / unknown field | Entity mapper accepts `ownerId` from client | Validation, GRANTs, and RLS defend |

**The test matrix is a suggested suite**, not an automatic security guarantee. Implement concrete assertions using connections with real privileges, well-seeded schemas, and production-like integration paths.

### 12.1. Combining unit and integration tests

```ts
// Pseudocode test runner with RLS enabled in the DB environment.
const lan = await loginAs("lan", "T1");
const binh = await loginAs("binh", "T2");

const beforeT2 = await adminTestFixture.readDocument("D99");

const crossTenant = await apiAs(lan).get("/tenants/T1/documents/D99");
expect([403, 404]).toContain(crossTenant.status);
expect(crossTenant.body).not.toContain("T2 secret");

const unauthorizedUpdate = await apiAs(lan).patch(
  "/tenants/T2/documents/D99/rename",
  { title: "changed", ownerId: "lan" }
);
expect([403, 404]).toContain(unauthorizedUpdate.status);
expect(await adminTestFixture.readDocument("D99")).toEqual(beforeT2);

const own = await apiAs(binh).get("/tenants/T2/documents/D99");
expect(own.status).toBe(200);
```

Using a database admin test fixture to **inspect before/after state** is a controlled test mechanism, not a credential allowed in production APIs. The test suite must verify the real app uses `app_api` (non-owner, non-BYPASSRLS) when handling HTTP requests.

### 12.2. Testing transaction scope across consecutive requests

```text
Request A:
  actor = Lan, tenant = T1
  BEGIN -> set_config(T1/Lan, local=true) -> SELECT D42 -> COMMIT

Request B reuses the same physical connection:
  actor = Bình, tenant = T2
  BEGIN -> set_config(T2/Bình, local=true) -> SELECT D99 -> COMMIT

Assert:
  B cannot see private D42.
  A cannot see private D99.
  No dependence on arrival order, pool size, or retries.
```

Repeat with a small connection pool, high concurrency, transaction rollbacks, mid-request exceptions, and queries outside transactions to catch context leakage.

## 13. Case study and solutions

A SaaS application has RLS enabled on `documents`:

```sql
-- Illustrates a policy missing one condition.
CREATE POLICY docs_read
ON app.documents
FOR SELECT TO app_api
USING (
  visibility = 'tenant'
  OR owner_id = app.current_subject_id()
);
```

In the system:

- Lan: active user in tenant T1, role editor, owner of D42.
- An: active user in tenant T1, role viewer.
- Bình: active user in tenant T2, role editor, owner of D99.
- D42: tenant T1, `visibility='tenant'`.
- D99: tenant T2, `visibility='tenant'`.
- Backend uses role `app_api`, sets `app.subject_id` and `app.tenant_id` per request, **and has no restrictive tenant guard on this policy**.

### Questions

1. With the policy above, when Lan runs `SELECT * FROM app.documents`, could T2's D99 be visible?
2. Why is `owner_id = current_subject_id()` insufficient without a tenant guard?
3. What condition must be added so users only see owner/tenant-public rows **within the current tenant**?
4. If the API runs as superuser, does adding `ENABLE ROW LEVEL SECURITY` fix the vulnerability?
5. When Lan is allowed to read D42, can she automatically edit `owner_id` or `secret_api_key`?
6. If Lan's token is authenticated, yet her editor membership is revoked before PATCH, may the service rely on a cached old role?
7. If a SQL exception rolls back a transaction, may the next request on the same connection inherit the old `app.tenant_id`?
8. If a permissive policy `USING (true)` is added, what can happen?

### Answers and explanations

1. **Yes, it can be visible.** D99 has `visibility='tenant'`, and the policy checks visibility **without checking tenant**, so even an RLS-constrained runtime role can see the T2 row.
2. Ownership is not a tenant condition. For tenant-public rows, `OR visibility='tenant'` exposes rows of other tenants. In schemas with complex ID/owner relations, omitting a tenant guard also increases scope-confusion risk.
3. At minimum:

   ```sql
   USING (
     tenant_id = app.current_tenant_id()
     AND (
       owner_id = app.current_subject_id()
       OR visibility = 'tenant'
     )
   )
   ```

   With the updated policy, also check other permissive policies and consider a restrictive tenant guard. The server must still verify T1 membership.
4. **No.** Superusers can still bypass RLS; `FORCE ROW LEVEL SECURITY` does not bind superusers or `BYPASSRLS` roles to policies. APIs must use a least-privilege DB role.
5. **Not automatically.** RLS determines visible rows; field-level permissions and column GRANTs control readable/editable columns, while `document:change-owner` requires its own policy.
6. **No**, once the revocation contract takes effect. Tokens and tenant/owner RLS could still permit writes if the role is only checked at the service; you need permission/epoch/version/transaction fences at commit.
7. **It must never rely on old context.** Use `SET LOCAL`/`set_config(..., true)` inside a transaction; after commit/rollback the context must expire. Test connection reuse to be sure.
8. Permissive policies normally combine with other permissive policies using `OR`, potentially widening visibility to every row **without an appropriate restrictive guard**; always review policy composition.

### Verifiable hands-on exercise

Build a dataset with T1, T2, two owners, and one viewer. Perform these steps in order:

1. Create the table and two distinct runtime/test DB roles without bypass privileges.
2. Enable RLS, write a `SELECT` policy, and an `UPDATE` policy with both `USING` and `WITH CHECK`.
3. Set transaction-local tenant/subject context.
4. Run a `SELECT` query directly without `WHERE tenant_id`; assert zero cross-tenant rows appear.
5. Attempt updating owner, wrong tenant, and archived documents, recording row counts/errors.
6. Call the HTTP API with a valid token/session but the wrong role; assert the DB remains unchanged.
7. Use a pooling setup with reuse to interleave two tenants, then revoke membership mid-flight.
8. Add a view and test whether the view enforces RLS per invoker or unexpectedly returns extra rows.

The goal is not merely to make every test return `403`, but to **prove no unauthorized data or side effects occur** even across different access paths.

## 14. Implementation checklist and key takeaways

Before shipping RLS to production, check:

1. **Define scope:** Which tables need RLS? Which tenant, owner, collaborator, classification, and actions determine access?
2. **DB privileges:** Runtime is not owner/superuser/BYPASSRLS; no unnecessary DDL/TRUNCATE/ALL grants.
3. **Real RLS enforcement:** `ENABLE` and `FORCE` where appropriate, verified with the **real runtime credential**.
4. **Policy semantics:** `USING` protects old rows; `WITH CHECK` protects new rows; separate `SELECT/INSERT/UPDATE/DELETE`.
5. **Policy composition:** Understand permissive `OR`, restrictive `AND`, and deny-by-default when no permissive policy exists.
6. **Trusted context:** Principal and tenant come from authentication/IAM/PIP; client headers/bodies are not grants.
7. **Transaction-local scope:** Set context and run queries in the same transaction; roll back and release pool connections cleanly without cross-tenant leaks.
8. **SQL injection defense:** Parameterized queries, fixed SQL, and least-privilege DB roles; custom GUCs are not signed context.
9. **Business PEP/PDP:** Role, action, MFA, SoD, ACL/fields, object status, and approval/expiry must be checked on the server per policy.
10. **TOCTOU/revocation:** Memberships/ACLs/policies can change; enforce appropriate consistency/version/lock/fences before commit.
11. **Bypass audit:** Views, `SECURITY DEFINER` functions, DB owners, privileged jobs, reports, materialized views, and derived stores must not open backdoors.
12. **Leak prevention:** Constraint errors, counts, existence checks, and API responses must not inadvertently disclose out-of-scope rows.
13. **Performance:** Index by tenant/object/ACL and measure query plans under real roles and context; never disable RLS for speed.
14. **Testing:** Direct SQL, HTTP, GraphQL, workers, pools, revocations, inserts/updates, side effects, and audits across multiple tenants and users.

**Core takeaways:**

- **RLS controls row-level visibility and mutation inside the database**, providing strong support for tenant isolation and object-level access when implemented properly.
- **RLS is neither authentication nor a replacement for business authorization.** Seeing the right DB row does not mean a user may invoke every action or read every field.
- **`USING` and `WITH CHECK` serve distinct purposes**, and together with permissive/restrictive policies and GRANTs determine actual DML permissions.
- **Table owners, superusers, `BYPASSRLS`, and privileged views/functions** can bypass RLS; always test under the real runtime role and apply least privilege.
- **Tenant/subject context must come from verified sources and be bound to transactions**, never taken raw from clients or leaked across connection pools.
- **RLS does not replace SQL injection defense, column grants, revocation fences, auditing, or policies on derived data**. Whenever authorization cannot be proven, **deny by default / fail closed**.

**Conclusion:** A trustworthy authorization system relies on neither a lone `WHERE tenant_id = ?` in the API nor an RLS policy in the database alone. It combines **verified principals**, **actions/resources/contexts evaluated properly by a PDP**, **a server-side PEP**, **RLS-subject DB roles**, **tenant-scoped queries**, **field-level policies**, **consistent transactions/revocations**, and **bypass-path testing** to prevent unauthorized data access.
