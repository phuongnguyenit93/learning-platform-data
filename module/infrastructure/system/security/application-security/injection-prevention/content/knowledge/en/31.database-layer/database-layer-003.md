# Write scope: restricting permitted data write boundaries at the database layer

## 1. What is write scope?

In a database-backed system, **write scope** is the boundary specifying **which write operations are allowed, on which tables/datasets, to which rows, on which columns, under what identity and business conditions**. Write operations include `INSERT`, `UPDATE`, `DELETE`, `UPSERT`, bulk writes, and calls to stored procedures, triggers, or jobs that modify data.

For example, a user edits the title of a document in their tenant:

~~~json
{
  "document_id": "9f07876b-03cd-4f7e-9033-fcbf798ac745",
  "title": "Release plan"
}
~~~

The system must ensure this request alters only **the exact document** the user is allowed to edit, changes only **the `title` column**, and does not permit modifying `tenant_id`, `owner_id`, `is_admin_approved`, or any other row.

A SQL statement using parameter binding yet lacking tenant scope can still be unsafe:

~~~sql
-- Syntactically parameterized, yet missing authorization scope.
UPDATE documents
SET title = $1
WHERE id = $2;
~~~

If `id` is guessed or taken from a document in another tenant, the statement can modify an unauthorized record when the application and database enforce no extra controls. **Preventing SQL injection does not equate to proper write authorization.**

Enforce the mandatory scope directly in the write statement:

~~~sql
UPDATE documents
SET title = $1,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = $2
  AND tenant_id = $3
  AND owner_id = $4
  AND version = $5
RETURNING id, version;
~~~

In this model:

- `$1` is the validated new title.
- `$2` is the document ID from the request, serving only as the **proposed target object**.
- `$3` is the tenant ID obtained from an **authenticated context** or trusted backend policy.
- `$4` is the user ID/owner verified by role and business logic.
- `$5` is the version used for concurrent write control.
- `RETURNING` returns only allowed fields; it does not expose unnecessary sensitive information.

The example above applies only to the "owner allowed to edit title" operation. Rules for admins, delegated editors, or other scenarios may have different policies, yet the client must never be allowed to rewrite mandatory predicates.

The lesson **"Write scope"** belongs to the **"Database layer"** chapter in module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module focuses on untrusted data being interpreted as queries, commands, or executable syntax — including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection — along with parameterization, output encoding, validation, and context-aware controls. At the database layer, this lesson combines two requirements: **preventing input from altering write statement syntax** and **preventing a syntactically valid operation from exceeding its authorized data scope**.

### Learning objectives

After this lesson, you can:

1. Define write scope across **operation, table, row, column, tenant, actor, time, and side effects**.
2. Distinguish **SQL injection prevention**, **write authorization**, **database privileges**, and **row-level security**.
3. Write clearly scoped `INSERT`, `UPDATE`, `DELETE`, and `UPSERT` statements using bound parameters.
4. Prevent clients from controlling system fields such as `tenant_id`, `owner_id`, and approval state.
5. Design dynamic updates using a **field allowlist** rather than concatenating identifiers/operators from requests.
6. Use transactions, optimistic locking, affected-row checks, and auditing to maintain correctness.
7. Understand the limits of ORMs, stored procedures, RLS, and `RETURNING`.
8. Test cross-tenant writes, bulk operations, race conditions, database permissions, and side effects.

## 2. What dimensions does write scope have?

Write scope is not just a `WHERE` clause. A write operation can exceed authorization across many dimensions:

| Dimension | Security question | Incorrect example |
| --- | --- | --- |
| **Operation** | Is the actor allowed `UPDATE`, `DELETE`, or read-only? | Viewer calls delete endpoint |
| **Table/collection** | Which tables can the service modify? | Profile-editing API writes to billing table |
| **Row/object** | Which records may be modified? | `WHERE id = ?` missing tenant |
| **Tenant/organization** | Is the data space bounded? | One tenant edits another tenant's record |
| **Owner/role** | Who inside the tenant may modify the document? | Member edits document restricted to admins |
| **Column/field** | Which columns can the client control? | Mass assignment `is_approved=true` |
| **Value/domain** | Is the new value valid? | Transitioning `paid` back to `pending` against workflow |
| **Temporal** | May it be edited in its current state? | Modifying a locked or archived invoice |
| **Quantity** | How many rows are modified? | Updating the entire table when ID is empty |
| **Transaction** | Which changes must succeed/fail together? | Writing only half of a multi-step job |
| **Side effects** | What will triggers/jobs/outbox do? | Updating one row triggers mass notifications |
| **Execution identity** | What privileges does the DB role hold? | Reporting API uses DB superuser |

A sound design typically applies multiple independent layers: **schema + authZ + scoped query + DB permissions/RLS + transaction/monitoring**. A single claim of "we use prepared statements" is not enough to prove every dimension.

## 3. Injection prevention and write scope are not the same

**SQL injection** occurs when external data is interpreted as SQL syntax. Example:

~~~python
# ANTI-PATTERN: request data becomes SQL source.
sql = (
    "UPDATE documents SET title = '" + new_title +
    "' WHERE id = '" + document_id + "'"
)
cursor.execute(sql)
~~~

A `new_title` containing quotes can change the SQL statement's meaning. A **parameterized query** keeps external values as data:

~~~python
cursor.execute(
    "UPDATE documents SET title = %s WHERE id = %s",
    (new_title, document_id),
)
~~~

However, even though the second SQL statement is parameterized, it can still modify **a document ID outside the tenant**. Actor/tenant/role constraints are needed:

~~~python
cursor.execute(
    """
    UPDATE documents
    SET title = %s
    WHERE id = %s
      AND tenant_id = %s
      AND owner_id = %s
    """,
    (
        new_title,
        document_id,
        actor.tenant_id,
        actor.user_id,
    ),
)
~~~

**Two questions must be checked separately:**

1. *Can data turn into SQL source?* → parameterization, query builders, identifier allowlists.
2. *Can a valid SQL statement write beyond permitted rows/columns/operations?* → authorization, scope predicates, DB privileges, and RLS.

These are complementary barriers. Do not confuse a missing tenant filter with SQL injection, though both can let an attacker **modify data without authorization**.

## 4. Trust boundary model for write operations

~~~mermaid
flowchart TD
    A["HTTP / webhook / job / GraphQL mutation"] --> B["Untrusted input"]
    C["Authenticated actor & tenant context"] --> D["Authorization policy"]
    B --> E["Typed schema validation"]
    E --> D
    D --> F["Server-owned write contract<br/>table, fields, operation"]
    F --> G["Parameterized SQL + scoped predicates"]
    G --> H["DB role grants / RLS / constraints"]
    H --> I["Transaction + affected-row/RETURNING check"]
    I --> J["Audit + bounded output / side effects"]
    K["Raw SQL fragments / arbitrary fields"] -. "Never ingest directly" .-> G
    L["Client tenant_id / role / owner_id"] -. "Not an authority source" .-> D
~~~

**A request's permissions must not be computed from data self-declared by the caller.** Distinguish these identifier values:

- `requested_document_id`: client may send this; object authorization must be verified.
- `actor.user_id`: obtained from server-side authentication.
- `actor.tenant_id`: obtained from verified session/identity/tenant membership.
- `new_title`: business value, validated for type/length.
- `database_role`: least-privilege DB identity for the service or task.

A `WHERE tenant_id = $3` is useless if `$3` is also taken from `request.body.tenant_id` without verification.

## 5. Table model for following the examples

Consider an illustrative PostgreSQL table:

~~~sql
CREATE TABLE documents (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    owner_id UUID NOT NULL,
    external_ref TEXT,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft',
    version INTEGER NOT NULL DEFAULT 1,
    is_approved BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT documents_version_positive CHECK (version >= 1),
    CONSTRAINT documents_status_known
      CHECK (status IN ('draft', 'review', 'published', 'archived')),
    CONSTRAINT documents_tenant_external_ref_unique
      UNIQUE (tenant_id, external_ref)
);

CREATE INDEX documents_tenant_owner_idx
ON documents (tenant_id, owner_id, id);
~~~

This is a teaching schema, not a mandatory migration for every project.

**Fields carry different trust levels:**

| Field | Source/meaning | Who may modify? |
| --- | --- | --- |
| `id` | Backend-generated ID | Immutable after creation |
| `tenant_id` | Verified tenant | Not selectable from payload |
| `owner_id` | Creator/owner determined by backend | Only permitted ownership transfer workflow |
| `external_ref` | Business external ID | Only per specific policy and uniqueness |
| `title` | User-entered data | Authorized editor |
| `status` | Workflow state | Authorized transition handler |
| `version` | Concurrency token | Server increments; client sends expected version only |
| `is_approved` | Approval decision | Approver via separate workflow |
| `deleted_at` | Soft-delete metadata | Server-managed deletion flow |
| `updated_at` | Timestamp | Determined by DB/server |

**Mass assignment** happens when code accepts every field in a request and applies it directly to an object/database, including fields the client has no right to decide.

## 6. Anti-pattern: insufficiently scoped UPDATEs

~~~sql
-- 1) Cross-tenant if id can reference records system-wide.
UPDATE documents
SET title = $1
WHERE id = $2;

-- 2) Missing owner/role check, despite having tenant.
UPDATE documents
SET title = $1
WHERE tenant_id = $2;

-- 3) Missing WHERE; alters every record visible to the DB role.
UPDATE documents
SET status = 'archived';
~~~

The second statement is worse in many situations: it updates **every document in the tenant**, even when the request only intended to update one document. Never treat a tenant-only predicate as sufficient for a **single-object update**.

### 6.1. Minimal scope for an update

~~~sql
UPDATE documents
SET title = $1,
    updated_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = $2
  AND tenant_id = $3
  AND owner_id = $4
  AND deleted_at IS NULL
  AND status <> 'archived'
  AND version = $5
RETURNING id, version, updated_at;
~~~

A sample policy simultaneously requires:

- **Exact document ID**.
- **Exact tenant**.
- **Exact owner** per actor or computed policy.
- **Not deleted**.
- **Not archived**.
- **No concurrent write** since the expected version.

If a tenant admin role is permitted to edit all documents in the tenant, provide a **separate code path and policy**. Do not implement it by accepting `is_admin` from the client and dropping `owner_id`.

### 6.2. Fallback "retry without tenant" is dangerous

~~~python
# ANTI-PATTERN: removing tenant guard when first attempt finds nothing.
updated = update_with_tenant_scope(...)
if updated == 0:
    update_by_id_only(...)
~~~

Finding zero rows within the actor's scope must be a **safe outcome** (not found, forbidden, or stale version per policy), not a signal to issue a broader query.

## 7. Bound parameters protect values, not identifier policy

A query usually has two parts:

- **SQL structure:** table names, column names, operators, list of updated fields, `WHERE` clause.
- **Data values:** title, ID, tenant ID, expected version.

Driver parameters like PostgreSQL `$1` or psycopg `%s` represent **values** only. Never use them for a column name:

~~~python
# Does NOT "bind a column name" as intended.
cursor.execute(
    "UPDATE documents SET %s = %s WHERE id = %s",
    ("title", new_title, document_id),
)
~~~

If dynamic column selection is needed, **allowlist identifiers** on the server and use a query builder/driver-appropriate identifier quoting, without inserting raw fields from JSON.

### 7.1. Do not use string escaping as a replacement for parameterization

~~~python
# ANTI-PATTERN: manual quote replacement is not SQL binding.
safe_title = new_title.replace("'", "''")
sql = "UPDATE documents SET title = '" + safe_title + "'"
~~~

Even if a specific quoting bug is avoided, the SQL statement still easily lacks tenant/owner predicates or contains other dynamic structures. Use driver-level parameter binding.

### 7.2. Scope must not be chosen via client SQL fragments

~~~json
{"filter": "tenant_id = '...' OR 1=1"}
~~~

Do not accept raw `WHERE`, `ORDER BY`, `SET`, or table names from requests. If the product supports dynamic filtering, build a **typed DSL** and translate it into code-generated SQL.

## 8. Python psycopg 3: scoped update without taking authority from body

Example assuming a configured PostgreSQL connection and an `actor` from authentication:

~~~python
from dataclasses import dataclass
from uuid import UUID

@dataclass(frozen=True)
class Actor:
    user_id: UUID
    tenant_id: UUID

class NotFoundOrForbidden(Exception):
    pass

class Conflict(Exception):
    pass

def update_document_title(
    conn,
    *,
    actor: Actor,
    document_id: UUID,
    expected_version: int,
    new_title: str,
) -> dict:
    if type(new_title) is not str or not (1 <= len(new_title) <= 200):
        raise ValueError("Invalid title")
    if type(expected_version) is not int or expected_version < 1:
        raise ValueError("Invalid expected version")

    query = """
        UPDATE documents
        SET title = %s,
            version = version + 1,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = %s
          AND tenant_id = %s
          AND owner_id = %s
          AND deleted_at IS NULL
          AND status <> 'archived'
          AND version = %s
        RETURNING id, version, updated_at
    """
    with conn.transaction():
        row = conn.execute(
            query,
            (
                new_title,
                document_id,
                actor.tenant_id,
                actor.user_id,
                expected_version,
            ),
        ).fetchone()

        if row is None:
            # Do not retry with a broader scope.
            # A uniform error can mask existence outside permissions.
            raise NotFoundOrForbidden()

        return {
            "id": row[0],
            "version": row[1],
            "updated_at": row[2],
        }
~~~

**Key points:**

- `document_id` and `new_title` are request data; **they do not control SQL source**.
- `actor.tenant_id`, `actor.user_id` are server-authenticated context.
- Modified columns are fixed: `title`, `version`, `updated_at`.
- `expected_version` protects against certain lost updates.
- `row is None` does not trigger a broad fallback.
- `RETURNING` exposes only three fields per contract.
- The transaction keeps the outcome and related side effects consistent.

The example does not solve the entire permission matrix; a system with group-based editor permissions must apply corresponding business rules, possibly via a membership table or authorized subquery. `Actor` must be built by a trusted authentication context, never directly from a JSON body.

### 8.1. Distinguishing not found, unauthorized, and version conflict

When `UPDATE ... WHERE ... RETURNING` returns 0 rows, it could mean:

- The document does not exist.
- The document belongs to another tenant.
- The actor is not the owner.
- The document is archived/deleted.
- The expected version is stale.

Do not **run an unscoped SELECT by default to explain the exact reason** and leak existence details to the caller. If business logic needs to display `CONFLICT` instead of `NOT_FOUND`, run a follow-up query **within the actor's permitted scope**, adhering to transaction/snapshot policy and never revealing unauthorized resources.

## 9. Safe single-column UPDATE differs from arbitrary PATCH

A PATCH endpoint might receive:

~~~json
{
  "title": "New title",
  "is_approved": true,
  "tenant_id": "another-tenant"
}
~~~

If code automatically maps JSON keys to DB columns, the client can bypass **column-level write scope**.

Anti-pattern:

~~~javascript
// ANTI-PATTERN: ORM data spread from request body.
await orm.document.update({
  where: { id: req.params.id },
  data: { ...req.body },
});
~~~

Even if the ORM parameterizes SQL properly, the payload can still affect server-managed fields.

### 9.1. Use per-operation schemas

~~~text
PATCH /documents/:id/title
  Allowed data:
    title: string(1..200)

POST /documents/:id/submit-review
  Allowed data:
    expected_version: positive integer

POST /documents/:id/approve
  Allowed data:
    expected_version: positive integer
  Required role:
    APPROVER

Never client-writable in generic PATCH:
  tenant_id, owner_id, is_approved, deleted_at, updated_at
~~~

An "update any field" endpoint is harder to audit than commands expressing **business intent**.

### 9.2. Do not rely on a denylist of a few dangerous fields

~~~javascript
// ANTI-PATTERN: newly added fields later may be modified accidentally.
delete payload.is_admin;
delete payload.tenant_id;
await orm.update(payload);
~~~

A denylist depends on knowing **every** blocked field ahead of time. An allowlist accepts only fields defined for this operation and **rejects unknown fields** per contract.

## 10. Dynamic SET: build from a field allowlist and standard SQL identifiers

Some APIs genuinely need to support updating multiple optional fields. Keep the field set in code:

~~~python
from psycopg import sql

ALLOWED_PATCH_COLUMNS = {
    "title": "title",
    "external_ref": "external_ref",
}

def make_scoped_patch_query(patch: dict):
    if type(patch) is not dict or not patch:
        raise ValueError("Empty or invalid patch")
    if set(patch) - ALLOWED_PATCH_COLUMNS.keys():
        raise ValueError("Unsupported patch field")

    assignments = []
    values = []

    for field_name in ("title", "external_ref"):
        if field_name in patch:
            value = patch[field_name]
            if type(value) is not str or len(value) > 200:
                raise ValueError("Invalid field value")

            assignments.append(
                sql.SQL("{} = %s").format(
                    sql.Identifier(ALLOWED_PATCH_COLUMNS[field_name])
                )
            )
            values.append(value)

    statement = sql.SQL("""
        UPDATE documents
        SET {}, version = version + 1,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = %s AND tenant_id = %s AND owner_id = %s
          AND deleted_at IS NULL AND version = %s
        RETURNING id, version
    """).format(sql.SQL(", ").join(assignments))

    # Caller must append:
    # document_id, trusted actor.tenant_id, actor.user_id,
    # expected_version in exact final order, then execute in a transaction.
    return statement, values
~~~

### 10.1. Guarantees in the example

- `ALLOWED_PATCH_COLUMNS` has **keys and column mappings defined in code**.
- Raw user keys are never taken directly as SQL fragments.
- `sql.Identifier` quotes identifiers per psycopg rules.
- Values are still passed via `%s` parameters, never rendered by string concatenation.
- Scope predicates are **static structure**, not removable via request options.
- The caller must still check role/tenant and execute with parameters in the exact order.

### 10.2. Implementation notes

The `make_scoped_patch_query` example only **builds the SQL statement**, it does not execute it; do not take its output and append a user-supplied dynamic `WHERE`.

For production, each field should have its own validator: `title` and `external_ref` do not necessarily share max length or nullability. If the client is allowed to clear `external_ref` with `null`, define explicit semantics and validation.

In PostgreSQL with constraint `UNIQUE(tenant_id, external_ref)`, updating `external_ref` can cause duplicates; handle unique constraint errors according to business policy. **Allowlisting columns does not replace database constraints.**

## 11. Proper ORM usage: Prisma updateMany with scope

Node.js/TypeScript example with Prisma; assumes `actor` comes from authentication:

~~~typescript
type Actor = {
  userId: string;
  tenantId: string;
};

async function updateTitle(
  prisma: any,
  actor: Actor,
  documentId: string,
  title: string
) {
  if (typeof title !== "string" ||
      title.length < 1 || title.length > 200) {
    throw new Error("INVALID_TITLE");
  }

  const result = await prisma.document.updateMany({
    where: {
      id: documentId,
      tenantId: actor.tenantId,
      ownerId: actor.userId,
      deletedAt: null,
      status: { not: "archived" },
    },
    data: {
      title,
      updatedAt: new Date(),
      // version/optimistic locking can be added via
      // expectedVersion in where and atomic increment.
    },
  });

  if (result.count !== 1) {
    throw new Error("NOT_FOUND_OR_FORBIDDEN");
  }

  return { updated: true };
}
~~~

The snippet uses **hypothetical camelCase Prisma model field names**, not necessarily identical to the SQL column names in section 5. This is an example of a **scope-aware ORM update**, not a complete Prisma schema.

### 11.1. `updateMany` can return a count other than 1

If the API is a single-object update and scope is right, the expectation is **1 row**. Result `0` may mean lacking permission or nonexistent. A result greater than 1 indicates a broken contract or data model; verify carefully because multiple rows could have been written.

With a unique PK `id`, the update scope is normally at most one row; still keep an **affected-row assertion** to catch dangerous schema/query changes. If the API must return updated data, use a transaction/query supporting `RETURNING` and race protection.

### 11.2. ORM parameterization does not automatically add a tenant filter

An ORM reduces the risk of malformed SQL concatenation when used properly, but does not know every owner/tenant/role policy of the product. Developers must **explicitly express scope** in ORM API calls or enforce a database-level mechanism.

### 11.3. Do not trust "auto-tenant-filtering" middleware without verification

Tenant middleware/scopes may not apply to all operations (raw SQL, bulk updates, nested writes, upserts, deleteMany, relation updates, migrations, background jobs). Test every code path used and add DB-level defense-in-depth where appropriate.

## 12. DELETE and soft delete also need write scope

~~~sql
-- Dangerous when missing tenant/owner.
DELETE FROM documents WHERE id = $1;
~~~

A delete statement must apply the same principle:

~~~sql
DELETE FROM documents
WHERE id = $1
  AND tenant_id = $2
  AND owner_id = $3
  AND status = 'draft'
RETURNING id;
~~~

If business logic uses **soft delete**, it is still a write:

~~~sql
UPDATE documents
SET deleted_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND owner_id = $3
  AND deleted_at IS NULL
  AND version = $4
RETURNING id, version;
~~~

### 12.1. Do not confuse soft delete with data security

Soft delete does not physically remove the row. Subsequent queries must scope `deleted_at IS NULL` appropriately; raw admin/export/search APIs can still read old data. Access control, retention, and purge are separate policies.

### 12.2. Foreign keys, cascades, and triggers

A `DELETE` targeting one parent row can trigger **ON DELETE CASCADE** across many child rows or fire triggers. Actual write scope must account for **transitive impacts**, not just direct rows in the SQL statement.

When deleting sensitive data, review relationships, triggers, audit/outbox, and downstream copies; **parent affected-row count does not describe the full consequences**.

## 13. INSERT: tenant and owner are not decided by the client

An `INSERT` has no `WHERE`, yet still has write scope over:

- Which table/collection can be inserted into?
- Which tenant/owner does the new record belong to?
- Which columns may the caller supply?
- Does it satisfy workflow/business constraints?
- What triggers/outbox/defaults are affected?

Anti-pattern:

~~~python
# ANTI-PATTERN: letting the request set tenant and owner.
cursor.execute(
    """
    INSERT INTO documents (id, tenant_id, owner_id, title)
    VALUES (%s, %s, %s, %s)
    """,
    (
        body["id"],
        body["tenant_id"],
        body["owner_id"],
        body["title"],
    ),
)
~~~

Better approach:

~~~sql
INSERT INTO documents (
    id, tenant_id, owner_id, title, status,
    version, is_approved
)
VALUES (
    $1, $2, $3, $4, 'draft',
    1, FALSE
)
RETURNING id, version;
~~~

Where `$1` is a server-generated UUID, `$2` and `$3` come from the trusted actor context, and `$4` is the validated title.

### 13.1. DB defaults do not replace source checking

`DEFAULT` can be set for `id`, `status`, `version`, and timestamps. However, if the API lets the client **explicitly override** those columns, defaults offer no protection. Explicitly specify the inserted columns.

### 13.2. Foreign keys do not verify tenant permissions without proper design

An `owner_id` might reference an existing user who belongs to another tenant. A normal foreign key only checks **referential existence**, not membership/authorization.

In multi-tenant schemas, consider composite keys/foreign keys including `tenant_id`, DB policies, and application checks to prevent cross-tenant references per threat model.

## 14. UPSERT: the conflict target is also part of write scope

`INSERT ... ON CONFLICT DO UPDATE` (PostgreSQL) or similar statements in other DBs can **write to an existing row**. Thus an API assumed to be "create new" can actually modify someone else's data.

### 14.1. Issues when an external ID is globally unique

Suppose `external_ref` is a partner-supplied identifier. If the table places `UNIQUE(external_ref)` across all tenants, one tenant can collide with another tenant's record. An upsert relying on global uniqueness can update the wrong record or leak existence.

Decide the key's namespace: if external ref is only unique **within a tenant**, the constraint must reflect `UNIQUE(tenant_id, external_ref)`.

### 14.2. PostgreSQL tenant-scoped upsert

~~~sql
INSERT INTO documents (
    id, tenant_id, owner_id, external_ref,
    title, status, version
)
VALUES (
    $1, $2, $3, $4,
    $5, 'draft', 1
)
ON CONFLICT (tenant_id, external_ref)
DO UPDATE SET
    title = EXCLUDED.title,
    updated_at = CURRENT_TIMESTAMP,
    version = documents.version + 1
WHERE documents.tenant_id = EXCLUDED.tenant_id
  AND documents.owner_id = EXCLUDED.owner_id
  AND documents.status = 'draft'
  AND documents.deleted_at IS NULL
RETURNING id, version;
~~~

**Assumptions:** `$2` and `$3` are verified tenant/actor, `$1` is a server-generated UUID; the `UNIQUE(tenant_id, external_ref)` constraint already exists. Use a separate workflow for updating existing rows if authorization/expected-version requirements differ from insert.

### 14.3. What upsert does not guarantee automatically

- Are the conflict target and unique constraint properly tenant-scoped?
- Does the `DO UPDATE WHERE` predicate check owner/workflow?
- Do RLS/grants block unauthorized updates?
- Is the client permitted to edit the fields in `SET`?
- When conflict occurs yet the `WHERE` predicate is false, `RETURNING` may return no row; code must handle this.
- In other DBs, `MERGE`/`ON DUPLICATE KEY UPDATE` semantics differ and must be checked per engine.

**`UPSERT` is an operation with two write branches**, so both the create and update branches must be audited.

## 15. Bulk update/delete: scope must not be inferred from client-sent IDs

A request can select multiple records:

~~~json
{
  "document_ids": [
    "8ed01836-38b2-4965-9b2a-16fc7ddf8b09",
    "6ea3ad3e-c26f-407a-89cf-4e1c8a3a6e28"
  ],
  "operation": "archive"
}
~~~

Even if the ID list is syntactically valid, an ID can belong to another tenant.

### 15.1. PostgreSQL scoped bulk write

~~~sql
UPDATE documents
SET status = 'archived',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = $1
  AND id = ANY($2::uuid[])
  AND owner_id = $3
  AND status = 'draft'
  AND deleted_at IS NULL
RETURNING id;
~~~

**`tenant_id` and `owner_id` come from the authenticated context.** `$2` is a validated UUID list with bounded item count and total bytes.

### 15.2. Counting rows to detect partial fulfillment

If a client requests updating 10 document IDs yet only 7 rows are authorized:

- If the contract requires **all-or-nothing**, use a transaction, compare the count of unique IDs against `RETURNING id`, and **rollback** if any are missing.
- If the contract allows **partial success**, report only succeeded IDs that the caller is permitted to know; do not disclose metadata of out-of-tenant IDs.
- With duplicates in the list, deduplicate/define semantics before comparing counts.
- Do not conclude "0 rows = document definitely does not exist"; it may be unauthorized or in a non-writable state.

### 15.3. Hard caps for bulk operations

Cap maximum ID count, total bytes, rows affected, transaction duration, and concurrency. A properly scoped bulk write that is too large can still cause lock contention, replication lag, or resource exhaustion.

## 16. Read-check-then-write and TOCTOU at the database

A reasonable-looking flow:

~~~text
SELECT owner_id, status FROM documents WHERE id = ?;
Check owner/status in application code;
UPDATE documents SET status = ? WHERE id = ?;
~~~

If data changes between check and update, code can write based on **a stale condition**. This is a **time-of-check to time-of-use (TOCTOU)** race.

### 16.1. Keep conditions in an atomic UPDATE statement

~~~sql
UPDATE documents
SET status = 'review',
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND owner_id = $3
  AND status = 'draft'
  AND version = $4
RETURNING id, version;
~~~

This checks conditions at **the moment of update** per transaction/isolation semantics, rather than relying only on an earlier SELECT.

### 16.2. When transactions and row locks are needed

A complex workflow may require:

~~~sql
BEGIN;

SELECT id, status, version
FROM documents
WHERE id = $1
  AND tenant_id = $2
  AND owner_id = $3
FOR UPDATE;

-- Verify transition and extra data, only if an authorized row exists.
-- Write with scoped predicates and constraints.

COMMIT;
~~~

`SELECT ... FOR UPDATE` is useful for certain transaction workflows; **it does not replace tenant/owner authorization in the UPDATE** if the final write could be called from another code path. Transaction isolation levels, lock duration, and deadlock/retry handling must be evaluated per database.

## 17. Optimistic locking and version guards

Two clients both read version 5, then both try to edit the title:

~~~text
Client A: expected_version = 5
Client B: expected_version = 5
A UPDATE ... WHERE version = 5 -> success, version = 6
B UPDATE ... WHERE version = 5 -> 0 rows
~~~

This helps prevent **lost updates**.

### 17.1. Version is not authorization

A client might know `version=5` of an out-of-tenant document, which grants no permission to modify it. `WHERE version = $n` is a **concurrency guard**, whereas tenant/owner/role predicates are **authorization guards**.

### 17.2. Do not fall back to dropping version on conflict

~~~python
# ANTI-PATTERN: silently overwriting on version mismatch.
if rows_updated == 0:
    update_without_expected_version(...)
~~~

A conflict must be handled per policy: report stale data, require reload, or merge safely. Never silently remove the guard.

### 17.3. Version must increment atomically

`SET version = version + 1` inside the `UPDATE` itself performs an atomic increment. Avoid reading current version in the app and computing/writing without `WHERE version = expected`.

## 18. Transactions: atomicity differs from authorization

A transaction guarantees a set of changes commits/rolls back per database semantics. Yet:

~~~sql
BEGIN;
UPDATE documents SET is_approved = TRUE;
COMMIT;
~~~

can still write out of scope despite being in a transaction.

**Transactions do not automatically protect write scope**; they ensure **the set of already-authorized operations** succeeds or fails together.

### 18.1. Transactions in state-transition workflows

~~~text
BEGIN
  -> Fetch document scoped by tenant/owner + lock/version
  -> Verify transition and policy
  -> UPDATE ... WHERE id AND tenant AND status AND version
  -> INSERT audit/outbox row with the same tenant/job
COMMIT
~~~

If the audit or outbox write fails and the contract requires consistency, roll back the entire transaction. For external side effects (email, webhook, file), consider a **transactional outbox** rather than firing external requests inside the transaction and trying to roll back after an external service has already received them.

### 18.2. Do not use transactions to "temporarily broaden privileges"

A privileged connection or service account can do many things inside a transaction, yet still needs *least privilege*. If injected SQL runs on a privileged connection, the transaction does not restrict which objects an attacker can write.

### 18.3. Multi-step workflows need consistent scope

A workflow writing `documents`, `document_versions`, and `audit_events` must ensure every row uses **the same trusted tenant ID** and the same business object scope. Do not take tenant from payload in the first step and from session in the last step.

## 19. Database privileges: limiting the service account's rights

Even when application code is properly scoped, **the database identity** should not have permissions to modify every table/column. If an injection flaw or bug causes an unexpected SQL statement, the DB role's privileges determine **the maximum blast radius**.

~~~text
public-api-reader
    -> SELECT granted on required views/tables
document-editor-service
    -> restricted SELECT + UPDATE on selected columns of documents
    -> no DROP/ALTER/TRUNCATE/GRANT
report-worker
    -> read permitted data + INSERT results
migration-runner
    -> higher DDL privileges, used only during deployment
    -> never used for normal HTTP requests
~~~

**Least privilege:** a connection has only enough rights for its actual function.

### 19.1. PostgreSQL: column-level grants example

~~~sql
-- Illustrative DDL; deployment must manage role and schema grants.
REVOKE ALL ON TABLE documents FROM app_writer;

GRANT SELECT (
    id, tenant_id, owner_id, status,
    version, deleted_at
) ON TABLE documents TO app_writer;

GRANT UPDATE (
    title, version, updated_at
) ON TABLE documents TO app_writer;
~~~

PostgreSQL can restrict `UPDATE` by column. Read permissions on columns referenced in `WHERE` and `RETURNING` also need consideration. The example does not cover `USAGE` on schema, default privileges, ownership, role inheritance, or privileges on other objects; production config must be reviewed via migrations/IaC.

### 19.2. Do not use database superuser for APIs

Superusers or roles with `BYPASSRLS` can bypass many RLS controls. APIs should generally never use these roles. Separate migration roles from runtime roles.

### 19.3. Column grants do not replace row scope

`GRANT UPDATE(title)` still allows editing `title` on every row the role is allowed to update. To restrict tenant/owner, scoped queries, RLS, or an appropriate DB identity model are still required.

### 19.4. Functions can expand effective privileges

A service might lack direct table write rights yet hold `EXECUTE` on a privileged function. Audit permissions of functions, views, triggers, and role owners: effective write privileges are more than direct table grants.

## 20. PostgreSQL Row-Level Security: additional defense

**Row-Level Security (RLS)** enables PostgreSQL to enforce per-row policies. For multi-tenant systems, RLS can reduce risk from code paths that omit a tenant predicate.

### 20.1. Policy using transaction-local tenant context

Example assuming role `app_writer` serves a tenant determined by the trusted backend:

~~~sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_select_tenant
ON documents FOR SELECT TO app_writer
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);

CREATE POLICY documents_insert_tenant
ON documents FOR INSERT TO app_writer
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);

CREATE POLICY documents_update_tenant
ON documents FOR UPDATE TO app_writer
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

CREATE POLICY documents_delete_tenant
ON documents FOR DELETE TO app_writer
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);
~~~

In this example:

- `USING` checks whether existing rows may be selected/modified/deleted.
- `WITH CHECK` constrains the **new** row of `INSERT`/`UPDATE`.
- If tenant context is missing, the comparison is not true, granting no access under the policy.
- `FORCE ROW LEVEL SECURITY` applies to the table owner in relevant scopes, yet **does not cover superuser/BYPASSRLS**.
- An `UPDATE` policy may require a corresponding `SELECT` visibility policy.
- The policy checks tenant only; it does not automatically protect owner, columns, and workflow state.

### 20.2. Setting context inside a transaction

With psycopg 3, example:

~~~python
def scoped_title_update(conn, actor, doc_id, title, version):
    with conn.transaction():
        conn.execute(
            "SELECT set_config('app.tenant_id', %s, true)",
            (str(actor.tenant_id),),
        )

        return conn.execute(
            """
            UPDATE documents
            SET title = %s,
                version = version + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
              AND tenant_id = %s
              AND owner_id = %s
              AND version = %s
              AND deleted_at IS NULL
            RETURNING id, version
            """,
            (
                title, doc_id, actor.tenant_id,
                actor.user_id, version,
            ),
        ).fetchone()
~~~

`set_config(..., true)` has transaction-local semantics within a proper transaction context. With pooling, prevent a previous request's session-level tenant setting from affecting the next request. All queries must run inside properly scoped transactions, including error/rollback paths.

### 20.3. Limitation: a custom GUC is not an authentication source by itself

A **custom session setting** like `app.tenant_id` does not prove tenant identity by itself. If SQL injection allows running arbitrary SQL under that same role, an attacker may be able to change the custom setting. Therefore:

- Do not treat a custom GUC as a secret or standalone authentication mechanism.
- Do not claim this style of RLS blocks all SQL injection.
- Use parameterization; do not let clients supply raw SQL.
- Where strong isolation is required, consider separate DB roles/principals, restricted stored operations, or a security context unforgeable by the SQL privileges in use.
- Verify runtime roles, ownership, bypass assumptions, and rights to alter context.
- Never take `app.tenant_id` directly from the client body.

RLS is **defense in depth**, not a replacement for authZ or DB role least privilege.

### 20.4. `USING` differs from `WITH CHECK`

If a row in tenant A is updated to tenant B, `USING` checks the old row; `WITH CHECK` checks the new row. Do not grant `UPDATE(tenant_id)` to normal APIs; tenant transfer is a separate administrative workflow.

### 20.5. Other databases

Do not assume SQL Server, MySQL/MariaDB, or document databases share PostgreSQL's RLS API/policy semantics. Check the exact engine/version, privileges, views/procedures, session context creation, and test directly.

## 21. SQL injection can expand the "blast radius" of data writes

If an application has a SQL injection flaw, the damage depends on the executing role.

| DB permission | Potential impact | Additional layer |
| --- | --- | --- |
| Read-only | Unauthorized reads within role's access | Parameterization + read auth/RLS |
| UPDATE selected columns | Modify data in granted columns | Scoped predicates + RLS |
| Broad INSERT/DELETE | Create/delete many rows | Reduce grants, quotas, audit |
| DDL grants | Alter schemas/objects | Never use DDL roles at runtime |
| SECURITY DEFINER EXECUTE | Invoke privileged logic | Review function contracts |
| Superuser/BYPASSRLS | Very broad risk | Never use for HTTP APIs |

### 21.1. One connection shared across all domains

If one service handles profiles, billing, and migrations with an all-powerful role, a bug in one endpoint can affect **other domains as well**. Split privileges by workload or service where needed, even if it requires managing multiple roles and pools.

### 21.2. Disallowing multi-statement queries is not enough

Even if the driver executes only a single statement at a time, an improperly scoped `UPDATE` or overly broad stored procedure can still modify an entire table. Do not rely solely on blocking stacked queries.

## 22. UPDATE ... FROM, JOIN, and subqueries: scope across the entire query

Suppose a system has `memberships(tenant_id, user_id, role)`. Authorization can be checked inside SQL itself:

~~~sql
UPDATE documents AS d
SET title = $1,
    version = d.version + 1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.deleted_at IS NULL
  AND d.status <> 'archived'
  AND EXISTS (
      SELECT 1
      FROM memberships AS m
      WHERE m.tenant_id = d.tenant_id
        AND m.user_id = $4
        AND m.role IN ('editor', 'admin')
  )
  AND d.version = $5
RETURNING d.id, d.version;
~~~

The example assumes editors may edit all documents in the same tenant; if only owners or owner+editor are permitted, replace the predicate to match that policy.

### 22.1. Subqueries must correlate to the target row

~~~sql
-- ANTI-PATTERN: checks only if the actor belongs to ANY tenant.
UPDATE documents
SET title = $1
WHERE id = $2
  AND EXISTS (
    SELECT 1 FROM memberships WHERE user_id = $3
  );
~~~

Membership in tenant A does not prove permission to edit a document in tenant B. Correlate `memberships.tenant_id = documents.tenant_id` and check the appropriate role.

### 22.2. Cardinality in UPDATE ... FROM

If a target row joins to multiple source rows in `UPDATE ... FROM`, PostgreSQL may pick a source row unpredictably relative to app expectations. For Boolean permission checks, use `EXISTS` or enforce unique constraints on join cardinality.

### 22.3. Scope read sources as well

An update targeting the right row that reads or returns another tenant's data via a subquery/`RETURNING` can still leak data. Verify **every data source** in the statement.

## 23. Stored procedures and SECURITY DEFINER are not safe by default

A function taking a few parameters can act as a narrow write API. Yet if it runs with elevated privileges and lacks scope:

~~~sql
-- ANTI-PATTERN if missing tenant/actor policy.
UPDATE documents
SET status = p_status
WHERE id = p_document_id;
~~~

a caller can modify unauthorized rows even when holding only `EXECUTE` privilege.

### 23.1. Function contracts must be specific

- Fixed operation and target table.
- Typed parameters; never accept raw SQL.
- Actor/tenant from valid authenticated sources.
- Scoped predicates by row, role, and state.
- Allowlisted columns and allowed transitions.
- Bound values in dynamic SQL: PostgreSQL `EXECUTE ... USING`.
- Affected rows/return contract, quotas, and auditing.
- `EXECUTE` privileges granted only to appropriate roles.

### 23.2. SECURITY DEFINER needs a trusted search_path

PostgreSQL `SECURITY DEFINER` runs with the function owner's privileges; if `search_path` contains untrusted schemas, name resolution can be affected. Pin trusted schemas, verify owner privileges, dynamic SQL, extensions, and object references. Do not treat privileged functions as a default way to bypass RLS/authZ for all callers.

## 24. Triggers, cascades, and outbox: write scope extends beyond one row

An `UPDATE documents` can trigger:

- Triggers writing `audit_events`.
- Creating `document_versions`.
- Change-data-capture or indexing pipelines.
- Outbox events sending emails/webhooks.
- Foreign-key cascades.
- Background jobs when `status` changes.

### 24.1. One row can cause many side effects

Changing `status='published'` can send mass notifications. If a user is permitted to edit the title but not to publish, letting them modify `status` exceeds **business operation scope** even though the database modifies only one row.

### 24.2. Transactional outbox and idempotency

An outbox keeps business data writes and events in the same transaction, yet consumers still need to check tenant, resource ownership, message origin, and idempotency. High-privilege triggers/functions must be reviewed independently.

## 25. Auditing: who modified what, in which scope?

Example structured audit event:

~~~json
{
  "event": "document_title_updated",
  "request_id": "req_123",
  "actor_id": "user_456",
  "tenant_id": "tenant_abc",
  "document_id": "doc_789",
  "field_names": ["title"],
  "old_version": 7,
  "new_version": 8,
  "outcome": "success"
}
~~~

IDs are illustrative. Actor/tenant must come from trusted context.

### 25.1. Which outcomes should be recorded?

- Write accepted/completed.
- Validation or authorization denied.
- 0 rows within scope.
- Optimistic conflict.
- Bulk partial result.
- Constraint violation.
- Job retry/rollback/failure.

This does not mean logging all SQL statements and parameters; they may contain PII, tokens, or confidential documents.

### 25.2. Log field encoding

User-entered document names or fields can contain CR/LF/control characters. Use structured logging with format-safe serialization, and control length/secrets, retention, and read permissions on audit logs.

### 25.3. Auditing does not replace enforcement

Knowing an unauthorized change occurred aids investigation, not prevention. **Prevent first, detect second.**

## 26. Error handling: do not leak out-of-scope data

If `UPDATE ... RETURNING` returns 0 rows, a public error like "this document belongs to tenant B" leaks existence.

An API can return:

~~~json
{
  "error": "DOCUMENT_NOT_FOUND_OR_NOT_EDITABLE",
  "request_id": "req_123"
}
~~~

The error code is an illustrative policy, not a universal standard.

### 26.1. Constraint violations can be side channels

A system-wide unique constraint on an external ref can reveal that a record already exists even in another tenant. Design unique namespaces per business semantics and mask errors appropriately.

### 26.2. Do not return raw DB exceptions

Do not send stack traces, SQL source, DB hosts, full query parameters, or sensitive index names in public APIs. Use server-owned errors and redacted private logs.

### 26.3. 0 rows is a valid scoped result

0 rows is never an excuse to fall back to an `UPDATE` without tenant predicates or to bypass RLS.

## 27. Workflow states: write scope by transitions

A document has a workflow:

~~~text
draft -> review -> published -> archived
            |
            +-> draft (returned for edits)
~~~

If the API accepts a raw `status` from the client, an actor can skip approval.

### 27.1. Fixed transition in SQL

~~~sql
UPDATE documents
SET status = 'review',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = $1
  AND tenant_id = $2
  AND owner_id = $3
  AND status = 'draft'
  AND version = $4
RETURNING id, status, version;
~~~

`'review'` is a server-defined literal of the submit operation, not an arbitrary client choice. An `approve` operation requires an approver role and a different `status='review'` condition.

### 27.2. Additional conditions

Publishing may require scanned attachments, or payment approval may require monetary limits and valid state. Enforce checks within the transaction/workflow to avoid races, rather than trusting client claims.

### 27.3. Owner/tenant transfer is a separate workflow

Do not add `tenant_id` to a generic PATCH. Ownership transfers can involve multiple rows, auditing, approvals, and ACL updates.

## 28. Webhooks and background jobs: write identity requires verification

Not every write originates from a user session. A webhook or background job has a different trust model.

### 28.1. Payment webhook

~~~json
{
  "event_type": "payment_succeeded",
  "external_payment_id": "pay_123",
  "tenant_id": "tenant_claimed_by_sender"
}
~~~

Do not use raw `tenant_id` as authority. Appropriate pipeline:

1. Verify the provider's signature/secret/certificate per integration contract.
2. Check event type, schema, and replay protection.
3. Resolve `external_payment_id` via internal mapping.
4. Determine tenant/order from the stored mapping, not the raw claim.
5. Verify state transition, amount/currency against business rules.
6. Execute a scoped update in a transaction, idempotent by provider event ID.
7. Audit and handle duplicate deliveries.

**A signature proves protocol-level origin**, not automatic authorization over every resource mentioned in the payload.

### 28.2. Background jobs

Queue messages outlive user sessions. Consumers must verify origin, tenant context, and applicable authorization policy at execution time. Never blindly trust serialized payloads or a self-declared type/actor field.

### 28.3. Service-to-service

An internal service may write on behalf of a user, yet still requires operation scopes, trusted resource mappings, least-privilege database roles, and auditing. "Internal network" is not authorization.

## 29. GraphQL mutations, REST PATCH, and ORM nested writes

### 29.1. GraphQL input objects

~~~graphql
mutation UpdateDocument($input: UpdateDocumentInput!) {
  updateDocument(input: $input) {
    id
    title
  }
}
~~~

GraphQL schema validation does not automatically check resource ownership. Resolvers must still scope actor/tenant, allowlist writable fields, bind queries, check version guards, and enforce output policy.

### 29.2. JSON Patch is an operation language

JSON Patch contains operations and dynamic paths like `replace`/`remove`. Do not execute arbitrary client-chosen paths; allowlist operations/fields and map them to server-defined writes.

### 29.3. ORM nested writes

A mutation creating a document for tenant A and `connect`ing an attachment from tenant B can create a cross-tenant relation. Validate **every related object** and enforce tenant-scoped constraints/FKs, not just the root row.

## 30. Batches, migrations, and admin workflows have different scopes

| Workload | Scope | Controls |
| --- | --- | --- |
| User-facing API | One/a few rows per actor/tenant | Scoped SQL, low-privilege runtime |
| Tenant admin batch | Many rows belonging to one tenant | Approval, row caps, audit |
| Background cleanup | Rows eligible for retention | Trusted job, bounded batches |
| Migration | Potentially full table via plan | Separate migration role, rollback |
| Incident repair | Approved set of IDs | Ticket, review, exact scope |
| Backfill | Large scheduled set | Scheduling, quotas, safe stop |

### 30.1. Dry runs do not guarantee safe writes

`SELECT COUNT(*)` before `UPDATE` does not prevent data from changing between steps and does not prove the exact rows are permitted. Keep predicates in the actual write, use transactions/locks when needed, and verify affected rows.

### 30.2. Operational resource scope

A properly authorized yet massive update can lock many rows, causing replication lag or I/O saturation. Batches need row count limits, rate limits, lock timeouts, transaction duration caps, scheduling, and rollback plans.

## 31. Unit test: in-memory SQLite illustrating scope + parameterization

This example illustrates **mandatory WHERE predicates** and **values with SQL punctuation remaining data**. It does not replace integration tests on PostgreSQL/RLS.

~~~python
import sqlite3

def make_db():
    db = sqlite3.connect(":memory:")
    db.execute("""
        CREATE TABLE documents (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            owner_id TEXT NOT NULL,
            title TEXT NOT NULL,
            version INTEGER NOT NULL
        )
    """)
    db.executemany(
        """
        INSERT INTO documents
        (id, tenant_id, owner_id, title, version)
        VALUES (?, ?, ?, ?, ?)
        """,
        [
            ("doc-a", "tenant-a", "alice", "Original A", 1),
            ("doc-b", "tenant-b", "bob", "Original B", 1),
            ("doc-c", "tenant-a", "charlie", "Original C", 1),
        ],
    )
    db.commit()
    return db

def update_title(
    db, *,
    tenant_id, actor_id, doc_id,
    new_title, expected_version
):
    if type(new_title) is not str or not (1 <= len(new_title) <= 200):
        raise ValueError("Invalid title")
    if type(expected_version) is not int or expected_version < 1:
        raise ValueError("Invalid version")

    with db:
        cursor = db.execute(
            """
            UPDATE documents
            SET title = ?, version = version + 1
            WHERE id = ?
              AND tenant_id = ?
              AND owner_id = ?
              AND version = ?
            """,
            (
                new_title, doc_id, tenant_id,
                actor_id, expected_version,
            ),
        )
        return cursor.rowcount

def test_correct_owner_update():
    db = make_db()
    try:
        assert update_title(
            db, tenant_id="tenant-a", actor_id="alice",
            doc_id="doc-a", new_title="Edited A",
            expected_version=1,
        ) == 1
        assert db.execute(
            "SELECT title, version FROM documents WHERE id = ?",
            ("doc-a",),
        ).fetchone() == ("Edited A", 2)
    finally:
        db.close()

def test_cross_tenant_write_rejected():
    db = make_db()
    try:
        assert update_title(
            db, tenant_id="tenant-a", actor_id="alice",
            doc_id="doc-b", new_title="Must not change",
            expected_version=1,
        ) == 0
        assert db.execute(
            "SELECT title FROM documents WHERE id = ?",
            ("doc-b",),
        ).fetchone() == ("Original B",)
    finally:
        db.close()

def test_wrong_owner_rejected():
    db = make_db()
    try:
        assert update_title(
            db, tenant_id="tenant-a", actor_id="alice",
            doc_id="doc-c", new_title="Must not change",
            expected_version=1,
        ) == 0
    finally:
        db.close()

def test_sql_punctuation_is_literal():
    db = make_db()
    try:
        title = "O'Brien'; UPDATE documents SET title='bad' --"
        assert update_title(
            db, tenant_id="tenant-a", actor_id="alice",
            doc_id="doc-a", new_title=title, expected_version=1,
        ) == 1

        assert db.execute(
            "SELECT id, title FROM documents ORDER BY id"
        ).fetchall() == [
            ("doc-a", title),
            ("doc-b", "Original B"),
            ("doc-c", "Original C"),
        ]
    finally:
        db.close()

def test_stale_version_does_not_overwrite():
    db = make_db()
    try:
        assert update_title(
            db, tenant_id="tenant-a", actor_id="alice",
            doc_id="doc-a", new_title="First", expected_version=1,
        ) == 1
        assert update_title(
            db, tenant_id="tenant-a", actor_id="alice",
            doc_id="doc-a", new_title="Stale", expected_version=1,
        ) == 0
    finally:
        db.close()
~~~

### 31.1. Scope of the SQLite test

These tests **do not** prove PostgreSQL RLS/grants, UPDATE FROM/ON CONFLICT, triggers, pool contamination, isolation/locking, ORM nested writes, or role authorization in the HTTP API. Test against **the exact DB engine/version and runtime roles**.

## 32. Multi-layered write scope test matrix

| Scenario | Expected |
| --- | --- |
| Owner updates title | 1 row, only allowed columns change |
| Cross-tenant ID | 0 writes, no tenant B metadata leaked |
| Wrong owner in same tenant | Rejected |
| Viewer calls mutation | Rejected before write |
| Body forges tenant/role | Does not alter trusted actor scope |
| Body contains `is_approved` | Unknown writable field rejected |
| SQL punctuation in title | Stored literally, does not alter SQL |
| Missing/null ID | Rejected, never drops `WHERE` |
| Missing RLS context | Fail closed |
| Pool tenant A then tenant B | No context leakage |
| Affected rows 0/1 | Handled per contract |
| Stale version | Does not overwrite |
| Archived → draft against workflow | Rejected |
| Bulk IDs mixing tenants | No out-of-scope writes |
| Oversized bulk IDs | Rejected/rate-limited |
| Upsert matching external_ref in other tenant | No cross-tenant update |
| Runtime DB role lacks column grant | DB permission denied |
| RLS USING/WITH CHECK | Cannot move row out of tenant |
| Table owner/BYPASSRLS | Privileged role not used for API |
| Forged custom GUC | Review threat model; never treat GUC as auth |
| High-privilege stored function | Function checks actor/scope |
| Trigger/cascade | Side effects remain within policy |
| Raw DB error | Masked, private log redacted |
| Duplicate webhook | Idempotent |
| Transaction failure | Rolled back in proper scope |
| ORM nested connect | Cannot reference another tenant's object |
| API uses migration account | Disallowed |
| Two updates with same version | One succeeds under concurrent race |
| `RETURNING` | Only authorized public fields |
| Audit event | Actor/tenant have provenance |
| Resource limits | DB lock time, rows, and concurrency bounded |

### 32.1. Verify DB state after errors

An endpoint returning HTTP 403 yet having already written a row before failing is **a failure**. Tests must verify **before/after DB state**, triggers, outbox, and side effects, not just response status.

### 32.2. Test using the actual runtime role

Run integration tests under `app_writer` with production-like grants/RLS, rather than using the migration superuser to prepare fixtures and assuming RLS works.

### 32.3. Connection-pool contamination

~~~text
Request tenant A
  -> transaction with context A
  -> commit/rollback
  -> connection returns to pool

Request tenant B
  -> transaction with context B
  -> cannot see/modify tenant A data
~~~

Test exception paths, timeouts, and rollbacks; unreset session-level `SET` can leak tenant context.

## 33. Case study: editing and publishing multi-tenant reports

### 33.1. Initial design

~~~javascript
// ANTI-PATTERN: update by ID and raw body.
await prisma.report.update({
  where: { id: req.params.id },
  data: req.body,
});
~~~

The payload could contain:

~~~json
{
  "name": "Month-end report",
  "tenantId": "another-tenant",
  "published": true
}
~~~

Issues: ID unscoped by tenant, mass assignment, self-publishing, missing version guard, overly broad DB role, resource enumeration errors, and triggers causing side effects.

### 33.2. Redesigned with commands

~~~text
PATCH /reports/:id/name
  input:
    name, expected_version
  auth:
    authorized editor in tenant
  write:
    only name/version/updated_at
    WHERE id AND tenant AND editor-policy AND version

POST /reports/:id/publish
  input:
    expected_version
  auth:
    approver
  write:
    published = true decided by server
    WHERE id AND tenant AND status = 'review' AND version
  side effect:
    outbox event with same tenant/job
~~~

### 33.3. Processing flow

~~~mermaid
flowchart TD
    A["Authenticated actor / request"] --> B["Typed validation"]
    B --> C["Role/operation authorization"]
    C --> D["Tenant + target row scope"]
    D --> E["Bound UPDATE + version guard"]
    E --> F["DB grants / RLS / constraints"]
    F --> G{"Affected rows = 1?"}
    G -->|No| H["Not found / conflict / denied"]
    G -->|Yes| I["Audit + outbox transaction"]
    I --> J["Commit + bounded result"]
    K["Raw body / SQL fragments"] -. "Does not decide scope" .-> E
~~~

### 33.4. Acceptance criteria

- Tenant A cannot edit tenant B's report even if knowing the ID.
- Editor cannot self-publish or change tenant.
- Approver can only transition `review → published` per policy.
- Stale version does not overwrite committed writes.
- Retries/webhooks do not emit duplicate notifications outside contract.
- API DB role has no DDL rights or ability to edit out-of-workflow columns.
- RLS/pooling tested under the runtime role.
- No fallback dropping tenant/owner/version.
- Audits record actor/tenant from trusted context.
- Responses/`RETURNING` do not expose unauthorized data.

## 34. Common misconceptions

**"Prepared statements guarantee you cannot edit another tenant."** No. They protect SQL syntax; row/tenant authorization is independent.

**"An unguessable UUID is enough."** No. An ID is not proof of permission.

**"One row updated means the scope is right."** That row could belong to another tenant or be in a disallowed state.

**"Having a tenant predicate means any member can edit."** Owner, role, and workflow also apply.

**"Checking owner with SELECT beforehand is enough."** Not if the subsequent write lacks guards or faces a race.

**"ORMs automatically prevent mass assignment."** No. Spreading a raw body can update sensitive fields.

**"A transaction will save an unscoped UPDATE."** Not if the bad query gets committed.

**"Optimistic version is authorization."** No. It protects concurrency.

**"Column grants replace RLS."** No. Grants do not automatically restrict tenant rows.

**"RLS blocks all injection."** No. Bypass roles, trusted context, and arbitrary SQL altering custom settings still exist.

**"FORCE RLS applies to superusers too."** No. Superusers/BYPASSRLS remain an issue.

**"RLS USING is enough to block all tenant changes."** `WITH CHECK` for the new row and column grants are needed.

**"Pooling automatically resets every session setting."** No. Test exact transaction lifecycles.

**"A parameterized stored procedure is already safe."** It can still run with high privileges and lack scope.

**"UPSERT is just an INSERT."** It has an update branch on existing rows requiring separate authorization.

**"Foreign keys guarantee same tenant."** Not unless the FK design encodes the tenant relationship.

**"`RETURNING *` causes no leaks."** It can return sensitive columns.

**"Soft delete is not a write."** It modifies the row and can fire triggers.

**"Auditing replaces authorization."** Auditing is detection, not prevention.

**"A signed webhook makes every tenant claim valid."** Must cross-check internal mappings.

**"GraphQL schema validation is authZ."** Valid input can still target an unauthorized resource.

**"Admin batches share the runtime DB role."** Privileged jobs must have separate identities and approvals.

**"SQL injection is only dangerous for reads."** It can INSERT/UPDATE/DELETE and trigger side effects within the DB role's scope.

## 35. Code review checklist — Write scope

1. Does every write entrypoint have a clear operation and business intent?
2. Do actor/tenant come from authentication rather than raw request bodies?
3. Are role/permissions checked before writing?
4. Does the target row carry appropriate **ID + tenant + owner/role**?
5. Do archived/deleted/locked rows have state guards?
6. Are there any `UPDATE`/`DELETE` statements missing `WHERE`?
7. Are there any fallbacks dropping predicates when 0 rows match?
8. Do SQL values use bind parameters?
9. Are dynamic identifiers/operators allowlisted and properly quoted?
10. Are client fields allowlisted per command, avoiding body spreading?
11. Are tenant/owner/approval/version/timestamps server-managed?
12. Do INSERTs pull tenant/owner from trusted context?
13. Are UPSERT conflict targets unique within the tenant?
14. Does UPSERT DO UPDATE include owner/state/version guards?
15. Do bulk operations have caps, deduplication, and rowcount handling?
16. Does read-check-then-write have races requiring guarded updates/transactions?
17. Is there a concurrency token/optimistic lock?
18. Does the transaction write data/audit/outbox consistently?
19. Does the runtime DB role hold minimal table/column/function grants?
20. Are migration/admin roles separated from the API?
21. Do DB RLS/constraints match the threat model?
22. Are RLS USING/WITH CHECK clauses right for each operation?
23. Can RLS be bypassed via owner, superuser, BYPASSRLS, or SECURITY DEFINER?
24. Can tenant context for RLS be forged by arbitrary SQL?
25. Does pooling use transaction-local context and cleanup?
26. Do joins/subqueries correlate the actor's tenant to the target row?
27. Do composite FKs prevent cross-tenant relationships where needed?
28. Can triggers/cascades/jobs exceed business scope?
29. Do procedures have trusted search_path and no raw dynamic SQL?
30. Do DB errors avoid resource enumeration?
31. Do RETURNING/API responses match read scope?
32. Do audits have trusted provenance, field encoding, and retention?
33. Do webhooks/retries/jobs have idempotency and origin checks?
34. Are row counts/locks/bulk sizes monitored and budgeted?
35. Do tests cover cross-tenant, wrong owner, field abuse, stale version, and SQL punctuation?
36. Do integration tests use the actual production-equivalent DB role/RLS?
37. Are DB states verified after errors, not just HTTP status codes?
38. Are regression tests run after ORM/database/schema migrations?

## 36. Practical exercises

### Exercise 1 — Bound SQL yet missing tenant

~~~python
cursor.execute(
    "UPDATE documents SET title = %s WHERE id = %s",
    (title, doc_id),
)
~~~

**Task:** explain why values are safe from SQL injection yet another tenant's ID can still be modified. Write a query with trusted tenant/owner and a cross-tenant test.

### Exercise 2 — Mass assignment

An endpoint uses `data: { ...req.body }`.

**Task:** create an allowlist for `title`/`external_ref`; handle inputs containing `is_approved`, `tenant_id`, `owner_id`, and unknown fields.

### Exercise 3 — Dynamic SET

PATCH accepts `{"field":"title","value":"..."}` and concatenates `field` into SQL.

**Task:** use a registry/identifier API; bind the value; prove the `status` field cannot be changed through the title endpoint.

### Exercise 4 — Multi-tenant bulk

A user sends 10 IDs, 3 of which are outside their tenant.

**Task:** design an all-or-nothing or partial-success contract, tenant predicates, input caps, RETURNING checks, and errors that do not disclose other tenants.

### Exercise 5 — RLS context leak

An application uses a pool with session `SET app.tenant_id`, yet some error paths fail to reset.

**Task:** analyze the tenant A → B leak; design transaction-local context, test rollback, and explain why a custom GUC is not auth when arbitrary SQL is possible.

### Exercise 6 — UPSERT conflict target

Two tenants share the same external ref `INV-2026-001`.

**Task:** use `UNIQUE(tenant_id, external_ref)`, describe the DO UPDATE branch, and add owner/state guards.

### Exercise 7 — Optimistic concurrency

Clients A and B both observe version 4.

**Task:** design WHERE version=expected, atomic increment, 0-row handling, and no fallback dropping version.

### Exercise 8 — SECURITY DEFINER

A DB function updates by document ID without checking tenant.

**Task:** analyze effective privileges, trusted search_path, role execution grants, and policy.

### Exercise 9 — Payment webhook

A provider sends a signed event containing `external_payment_id` and `tenant_id`.

**Task:** identify the trusted source, map order/tenant from internal DB, verify state transition, and enforce idempotency.

### Exercise 10 — Nested ORM relations

A mutation creates a document in tenant A and connects an attachment from tenant B.

**Task:** authorize every related object, use composite FKs where appropriate, transactions, and integration tests.

## 37. Summary

**Write scope** is the contract defining **who may change what, on how many records, within which tenant/owner and state boundaries, and with what side effects**. Parameterized SQL statements can still write without authorization if row/column predicates are missing; conversely, a SQL statement with proper business scope can still suffer injection if raw SQL syntax is concatenated.

Defense combines **typed inputs, field/operation allowlists, trusted actor/tenant context, SQL parameter binding, scoped UPDATE/DELETE/INSERT/UPSERT, transactions, and optimistic concurrency**, alongside **database grants/RLS/constraints** where appropriate. Never derive authority from a client-supplied `tenant_id`, never fall back to broader queries, never trust an ORM to check every relationship automatically, and never use overly privileged connections for routine requests.

Write scope must be verified **end-to-end** across triggers, cascades, outbox, background jobs, webhooks, bulk writes, logging, errors, and responses. Regression tests must verify **database state and side effects**, under the real runtime role and multiple tenants. The overarching principle of the injection prevention module: **untrusted data must neither dictate query syntax nor exceed the operational permissions granted to the actor**.
