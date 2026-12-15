# Row-level access — controlling access at the individual record level

An employee has logged in successfully, has permission to open the invoices screen, and is allowed to call the invoice-read API. Those three facts still do not answer the question: which invoices may that employee view?

In an application sharing a data table across multiple customers, `invoice:read` is overly broad if interpreted as reading every row in the `invoices` table. Users may view their own invoices, accounting staff may view invoices in their active organization, and another organization’s invoices must remain out of bounds for both.

**Row-level access** is access control at individual-record granularity. When the database management system directly enforces this policy, the mechanism is commonly called **Row-Level Security**, abbreviated **RLS**. This lesson situates that mechanism within an IAM platform: identity provides a trustworthy subject; policy defines data scope; enforcement points verify that scope on every operation.

## 1. Learning outcomes

After this lesson, you will be able to:

- Distinguish permission to invoke a feature from permission to access a specific record.
- Express access conditions by tenant, owner, action, and record state.
- Explain why both the existing record and newly written values must be checked.
- Read a PostgreSQL RLS example with separate tenant boundary, read policy, and update policy.
- Identify identity-propagation flaws across connection pools, caches, reports, and background jobs.
- Design authorization verification scenarios using two users in the same tenant and a user in another tenant.

Prerequisites include authentication, authorization, least privilege, and basic SQL. Illustrative SQL uses PostgreSQL; RLS syntax and policy combination rules must be checked separately when using another DBMS.

## 2. Feature permissions vs. data permissions

### 2.1. One table, multiple permitted scopes

Suppose an invoicing system contains the following data:

| Invoice | Tenant | Owner | Status |
|---|---|---|---|
| I1 | A | An | `draft` |
| I2 | A | Binh | `draft` |
| I3 | B | Chi | `draft` |
| I4 | A | An | `issued` |

The example’s business rules are:

1. All access must be restricted to the active tenant in which the user has verified membership.
2. Users with invoice-read permission may read invoices they own.
3. Users with additional tenant-wide read permission may read every invoice in that tenant.
4. Users may edit only amount and notes on `draft` invoices they own, provided they hold edit permission at the application tier.
5. This flow does not provide delete or ownership-transfer permissions.

If An holds ordinary read permission, valid results are I1 and I4. If Binh is granted tenant-wide read in A, results are I1, I2, and I4. I3 must still be excluded, even when Binh holds an accounting role in tenant A.

When An edits data, I1 can be modified, whereas I4 is already issued and cannot be modified through the draft-editing flow. Permission to read a row does not imply permission to update that row.

### 2.2. Viewing across decision layers

| Control layer | Question | Example |
|---|---|---|
| Authentication | Who is sending the request? | Valid session identifies An |
| Feature permission | May the subject invoke this operation? | Holds `invoice:read` |
| Row permission | Which rows may the subject touch? | Invoices in A owned by An |
| Column permission | Which columns may be read or modified? | May edit `note`, not `owner_id` |
| Business constraints | Are state and values valid? | Edit drafts only, non-negative amount |

A request is valid only when all applicable layers pass. Holding `SELECT` privilege on a table does not prove permission to read every row inside that table.

### 2.3. Relationship to RBAC, ABAC, and ReBAC

Row-level access describes the granularity being protected. RBAC, ABAC, or ReBAC can supply how conditions at that granularity are constructed:

- RBAC specifies that the accountant role includes reading invoices; an extra constraint restricts that role to the granted tenant.
- ABAC compares subject and record attributes, such as `subject.tenant_id == invoice.tenant_id`.
- ReBAC uses relationships such as account manager, team member, or shared collaborator.

One row can be subject to multiple conditions simultaneously. Never create a dedicated role per invoice solely to turn the entire problem into RBAC; role count would scale with records and complicate lifecycle management.

## 3. Expressing policies accurately

### 3.1. Separate mandatory constraints from grant paths

For the invoice example, the read condition can be written as:

```text
allow_read(subject, invoice, context) =
    authenticated(subject)
    AND has_permission(subject, "invoice:read", context.tenant)
    AND active_member(subject, context.tenant)
    AND invoice.tenant_id == context.tenant_id
    AND (
        invoice.owner_id == subject.id
        OR has_permission(subject, "invoice:read:tenant", context.tenant)
    )
```

The tenant condition sits outside the `OR` group because it must hold for every allow path. Writing:

```text
(same_tenant AND is_owner) OR is_accountant
```

lets the accountant branch open access across all tenants. This is a boolean-combination bug even though each individual condition looks sensible.

Permissions such as `invoice:read:tenant` must be bound to the evaluated tenant. A user who is an accountant in A and a collaborator in B does not automatically hold accountant privileges in B.

### 3.2. Distinguish the old row from the new row

An update operation involves two objects to check:

```text
old_row: existing row selected for update
new_row: row after applying proposed new values
```

Checking only `old_row.owner_id == subject.id` would allow An to select her own invoice and attempt changing `tenant_id` or `owner_id` outside allowed scope. Checking the old row answers “may I pick this row to edit?”; checking the new row answers “does the post-edit result remain within allowed scope?”.

In the example, column privileges also restrict updates to `amount_cents` and `note`. Row conditions and column permissions solve two distinct aspects of the same request.

### 3.3. Scope applies across the entire result set

Permission checks must apply consistently to:

- Reading one record by ID and loading lists.
- Counts, search, aggregations, and pagination.
- Updates, inserts, and deletes supported by business flows.
- Report exports, multi-ID requests, and background-job access.

An API returning the right list while `totalCount` counts the whole tenant still leaks information. A safe detail endpoint paired with a CSV export dumping the whole table also breaks access scope.

OWASP defines Broken Object Level Authorization as allowing users to act on objects outside their authority via request identifiers. Unpredictable IDs or UUIDs do not replace object permission checks. [Source: OWASP API1:2023](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).

## 4. Which identity enters the decision?

### 4.1. Request data is a claim, not proof

A request may carry:

```http
GET /tenants/A/invoices/I1
Authorization: Bearer <access-token>
X-User-Id: An
```

The path indicates the client wants to access tenant A. The self-declared header says the client wants to be treated as An. Neither suffices to establish the subject or prove tenant membership.

The IAM layer must verify credentials, map them to an internal subject, resolve the active tenant, confirm membership, and compute permissions in that tenant. If using tokens, also enforce verification requirements matching token type and issuer. The database does not perform those steps automatically merely because an SQL statement sets a `subject_id` variable.

```mermaid
flowchart LR
    R[Request and credentials] --> I[Verify identity]
    I --> T[Verify tenant and current permissions]
    T --> C[Server-built access context]
    C --> Q[Scoped query]
    Q --> D[Database enforces RLS]
    D --> O[Results within permitted scope]
```

### 4.2. Context must be complete with a clear lifecycle

A typical context includes `subject_id`, `tenant_id`, the subject’s permissions in that tenant, and `request_id` for audit correlation. Never fall back to defaults like the first tenant or “system user” when values are missing.

For service-to-service calls, determine whether the action executes under service identity or user delegation. A service account should never assume every user’s rights merely because it can connect to the database.

Customer support cases requiring broader access must also be modeled with explicit scope: target tenant, expiration, permitted actions, and reason. A global `is_admin=true` flag does not capture these limits.

## 5. Where should enforcement points sit?

| Enforcement mechanism | Strengths | What must be managed |
|---|---|---|
| Predicates in repository/query | Close to domain model, easy to combine with actions | Every query path must apply the exact predicates |
| Application-tier policy evaluator | Handles rich attributes and relationships | Decisions must be enforced before returning data |
| Controlled database views or data APIs | Narrows caller interface | Base-table rights and view semantics |
| Database RLS | Enforces row boundaries wherever the table is queried | Roles, policies, context, and any bypass paths |
| Per-tenant database or schema isolation | Adds physical/logical storage separation | Connection routing, operations, and in-tenant permissions |

Many applications combine action permissions in services, scoped queries in repositories, and RLS in the database. All layers must enforce the same business semantics. If one layer reads tenant from the session while another reads tenant from the body, stacking checks fails to form a consistent policy.

### 5.1. Load-then-filter anti-pattern

The following pseudocode is problematic:

```java
var invoices = repository.findAll();
return invoices.stream()
    .filter(invoice -> mayRead(subject, invoice))
    .toList();
```

Unauthorized data has already entered application memory. It can leak into logs, caches, traces, or pre-filter totals. Paginating before filtering also causes short or empty pages and inaccurate totals.

A scoped query states intent more clearly:

```sql
SELECT invoice_id, status, amount_cents, note
FROM billing.invoices
WHERE tenant_id = :verified_tenant_id
  AND (
      owner_id = :verified_subject_id
      OR :verified_can_read_tenant
  )
ORDER BY invoice_id;
```

The `verified_*` values are computed server-side from the IAM context. Bind parameters safely handle input values in SQL; they do not verify the caller’s authority to supply those values.

## 6. PostgreSQL example: invoices in a multi-tenant application

### 6.1. Assumptions and trust boundaries

This example uses a shared connection role `billing_runtime`. The backend sets three transaction-scoped variables: `app.tenant_id`, `app.subject_id`, and `app.can_read_tenant`, derived from the request’s verified context.

**This is a trusted-backend model passing context into the database.** These custom settings are not independent identity proof. Anyone able to run arbitrary SQL under that role could attempt modifying them. Therefore, never hand this credential to browsers, end users, or uncontrolled SQL tools; do not treat this mechanism as defending against a fully compromised backend impersonating another subject.

The goal of the example is centralizing row constraints and reducing the risk of a query path forgetting a predicate. Protecting context-setting channels, preventing SQL injection, and controlling credentials remain part of the overall design.

The admin commands below target a fresh lab database. The deployment account needs rights to create roles, schemas, and switch to the owning role. Never use `billing_owner` as the request-serving credential.

### 6.2. Schema and lab data

```sql
CREATE ROLE billing_owner NOLOGIN NOSUPERUSER NOBYPASSRLS;
CREATE ROLE billing_runtime LOGIN NOSUPERUSER NOBYPASSRLS;

CREATE SCHEMA billing AUTHORIZATION billing_owner;

SET ROLE billing_owner;

CREATE TABLE billing.invoices (
    tenant_id uuid NOT NULL,
    invoice_id uuid NOT NULL,
    owner_id uuid NOT NULL,
    status text NOT NULL CHECK (status IN ('draft', 'issued')),
    amount_cents bigint NOT NULL CHECK (amount_cents >= 0),
    note text NOT NULL DEFAULT '',
    PRIMARY KEY (tenant_id, invoice_id)
);

CREATE INDEX invoices_by_owner
    ON billing.invoices (tenant_id, owner_id, invoice_id);

-- Seed before enabling RLS. UUIDs are lab sample data only.
INSERT INTO billing.invoices
    (tenant_id, invoice_id, owner_id, status, amount_cents, note)
VALUES
    ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
     '00000000-0000-4000-8000-000000000001',
     '11111111-1111-4111-8111-111111111111', 'draft', 10000, 'I1'),
    ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
     '00000000-0000-4000-8000-000000000002',
     '22222222-2222-4222-8222-222222222222', 'draft', 20000, 'I2'),
    ('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
     '00000000-0000-4000-8000-000000000003',
     '33333333-3333-4333-8333-333333333333', 'draft', 30000, 'I3'),
    ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
     '00000000-0000-4000-8000-000000000004',
     '11111111-1111-4111-8111-111111111111', 'issued', 40000, 'I4');
```

In this dataset, UUIDs starting with `aaaa` represent tenant A, and `bbbb` represent tenant B. Subject UUIDs with digits `1`, `2`, `3` represent An, Binh, and Chi respectively.

`tenant_id` is part of the primary key to make identifier scoping explicit. If an invoice-line-items table exists, a foreign key on `(tenant_id, invoice_id)` enforces same-tenant integrity. Foreign or primary keys alone neither grant nor deny row read access.

### 6.3. Enable RLS and create a tenant boundary

Continuing under the table-owning role:

```sql
ALTER TABLE billing.invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE billing.invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY invoices_tenant_boundary
ON billing.invoices
AS RESTRICTIVE
FOR ALL
TO billing_runtime
USING (
    tenant_id =
        nullif(current_setting('app.tenant_id', true), '')::uuid
    AND nullif(current_setting('app.subject_id', true), '')::uuid
        IS NOT NULL
)
WITH CHECK (
    tenant_id =
        nullif(current_setting('app.tenant_id', true), '')::uuid
    AND nullif(current_setting('app.subject_id', true), '')::uuid
        IS NOT NULL
);
```

This guardrail requires a matching tenant and a present subject in context. `NULL` or empty strings resolve to missing context. Malformed UUIDs trigger cast errors rather than opening access. The application tier must reject invalid contexts before reaching SQL and handle errors without granting access.

`FORCE ROW LEVEL SECURITY` subjects the table owner to RLS during normal data access; it does not disable `superuser` or `BYPASSRLS` privileges. The runtime role must stay separate from the owning role with no path to switch into privileged roles. PostgreSQL also enforces default deny when RLS is enabled with no matching policies. [Source: PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/17/ddl-rowsecurity.html).

### 6.4. Add per-action allow policies

```sql
CREATE POLICY invoices_select
ON billing.invoices
FOR SELECT
TO billing_runtime
USING (
    owner_id =
        nullif(current_setting('app.subject_id', true), '')::uuid
    OR coalesce(
        nullif(current_setting('app.can_read_tenant', true), '')::boolean,
        false
    )
);

CREATE POLICY invoices_insert
ON billing.invoices
FOR INSERT
TO billing_runtime
WITH CHECK (
    owner_id =
        nullif(current_setting('app.subject_id', true), '')::uuid
    AND status = 'draft'
);

CREATE POLICY invoices_update
ON billing.invoices
FOR UPDATE
TO billing_runtime
USING (
    owner_id =
        nullif(current_setting('app.subject_id', true), '')::uuid
    AND status = 'draft'
)
WITH CHECK (
    owner_id =
        nullif(current_setting('app.subject_id', true), '')::uuid
    AND status = 'draft'
);

GRANT USAGE ON SCHEMA billing TO billing_runtime;
GRANT SELECT, INSERT ON billing.invoices TO billing_runtime;
GRANT UPDATE (amount_cents, note)
    ON billing.invoices TO billing_runtime;

RESET ROLE;
```

This example grants neither `DELETE` nor permission to change `owner_id`, `tenant_id`, or `status`. Issuing an invoice and transferring ownership require dedicated workflows; permission to perform them cannot be inferred from editing notes.

PostgreSQL combines applicable permissive policies with `OR` and restrictive policies with `AND`; a permissive policy must grant access before a restrictive policy narrows the row set. `USING` checks existing rows, while `WITH CHECK` checks inserted rows or new values after updates. Certain write statements also require an appropriate select policy. [Source: PostgreSQL — CREATE POLICY](https://www.postgresql.org/docs/17/sql-createpolicy.html).

In the example, the tenant condition is a restrictive policy, whereas action policies default to permissive. Consequently, tenant-wide read expands rows strictly within the verified tenant and never expands update permissions.

`GRANT` remains necessary: row policies do not replace object or column privileges. The converse also holds: holding `UPDATE` on two columns does not make every row updatable.

### 6.5. Executing a request with the runtime role

Connections in this lab step must authenticate as `billing_runtime`, not an administrative connection that bypasses RLS.

```sql
BEGIN;

SELECT set_config(
    'app.tenant_id', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', true
);
SELECT set_config(
    'app.subject_id', '11111111-1111-4111-8111-111111111111', true
);
SELECT set_config('app.can_read_tenant', 'false', true);

SELECT invoice_id, status, amount_cents, note
FROM billing.invoices
ORDER BY invoice_id;

UPDATE billing.invoices
SET note = 'An updated draft invoice'
WHERE tenant_id = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
  AND invoice_id = '00000000-0000-4000-8000-000000000001';

COMMIT;
```

Given the seed data and assumptions above, the read query is expected to return I1 and I4; the update on I1 is expected to affect one row. Updating I2 selects no valid row for An. I4 is readable yet non-updatable because it is already issued.

These outcomes are lab expectations to verify in practice, not claims that the SQL was executed against a live database here.

The third argument `true` to `set_config` scopes the setting to the current transaction. `current_setting` with `missing_ok=true` returns `NULL` when unset. `nullif(..., '')` also handles cases where an observed setting is an empty string. [Source: PostgreSQL — Configuration Settings Functions](https://www.postgresql.org/docs/17/functions-admin.html#FUNCTIONS-ADMIN-SET).

## 7. Integrating with Java and connection pools

### 7.1. One transaction must use one context

Connection pools reuse physical connections. Setting tenant A at session scope, returning the connection to the pool, and handing it to a tenant B request lets stale context affect subsequent queries.

The sequence to preserve is:

1. Backend verifies subject, tenant, and permissions in that tenant.
2. Borrow a connection and begin a transaction.
3. Install the complete context at transaction scope.
4. Execute all related queries on that exact connection.
5. Commit or rollback and return the connection per pool contract.

Never set context on connection one and let an ORM run queries on connection two. Never switch subjects mid-transaction after reading or writing data. If pools or proxies use special multiplexing modes, ensure the transaction and its context remain pinned to the same backend throughout the unit of work.

### 7.2. Java pattern for read operations

The example below uses plain JDBC. `VerifiedContext` is created by the server’s IAM layer after checking membership; never bind this record directly from request JSON. Permissions inside it are resolved for the exact `tenantId`.

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import javax.sql.DataSource;

public final class InvoiceReader {
    public record VerifiedContext(
            UUID tenantId, UUID subjectId, Set<String> permissions) {
        public VerifiedContext {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(subjectId);
            permissions = Set.copyOf(permissions);
        }
    }

    public record InvoiceView(
            UUID invoiceId, String status, long amountCents, String note) {}

    public static List<InvoiceView> firstPage(
            DataSource dataSource, VerifiedContext context)
            throws SQLException {
        Objects.requireNonNull(context);
        if (!context.permissions().contains("invoice:read")) {
            throw new SecurityException("Missing invoice:read");
        }

        try (Connection connection = dataSource.getConnection()) {
            // This method owns the transaction; do not call inside an existing transaction.
            if (!connection.getAutoCommit()) {
                throw new SQLException("Expected a fresh pooled connection");
            }
            connection.setAutoCommit(false);

            try {
                String contextSql = """
                    SELECT set_config('app.tenant_id', ?, true),
                           set_config('app.subject_id', ?, true),
                           set_config('app.can_read_tenant', ?, true)
                    """;
                try (var statement = connection.prepareStatement(contextSql)) {
                    statement.setString(1, context.tenantId().toString());
                    statement.setString(2, context.subjectId().toString());
                    statement.setString(3, Boolean.toString(
                        context.permissions().contains("invoice:read:tenant")));
                    try (var result = statement.executeQuery()) {
                        if (!result.next()) {
                            throw new SQLException("Context was not installed");
                        }
                    }
                }

                String sql = """
                    SELECT invoice_id, status, amount_cents, note
                    FROM billing.invoices
                    WHERE tenant_id = ?
                    ORDER BY invoice_id
                    LIMIT 100
                    """;
                List<InvoiceView> invoices = new ArrayList<>();
                try (var statement = connection.prepareStatement(sql)) {
                    statement.setObject(1, context.tenantId());
                    try (var result = statement.executeQuery()) {
                        while (result.next()) {
                            invoices.add(new InvoiceView(
                                result.getObject("invoice_id", UUID.class),
                                result.getString("status"),
                                result.getLong("amount_cents"),
                                result.getString("note")));
                        }
                    }
                }

                connection.commit();
                return List.copyOf(invoices);
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

This sample requires a Java version supporting records and text blocks. The pool must reset transaction/auto-commit state upon return and evict broken connections per pool rules. When a framework manages transactions, integrate context installation into that transaction rather than opening nested transactions.

The tenant predicate in the query still makes repository intent explicit; RLS re-verifies row scope. The tenant-wide read flag is always explicitly set to `true` or `false` on every call rather than depending on residual state from another layer.

`invoice:read` is verified in the application. With a shared database role like this example, the database trusts the backend picked an authorized action; it does not independently know all end-user functional privileges. Write flows must verify create or edit rights before exercising the runtime role’s `INSERT`/`UPDATE` privileges.

### 7.3. Transaction-local does not verify data itself

If the backend reads `subjectId` from the request body and passes it to `set_config`, transaction scoping still impersonates the wrong user. If SQL injection lets an attacker overwrite `app.can_read_tenant`, policy receives attacker-controlled context.

Thus two independent questions exist: are values isolated between requests, and who is trusted to determine those values? Transaction-local scoping solves lifecycle isolation; verification and restricting context-installation points solve trust provenance.

## 8. Writing data: row permissions must accompany integrity

### 8.1. Inserts

When creating an invoice, the server populates tenant and owner from verified context rather than letting clients supply them freely. The insert policy still checks the new row to guard against repository or ingestion bugs passing wrong values.

Under the defined policies, inserting an invoice into tenant B under context A is rejected. Inserting into A with Binh as owner under An’s context is also rejected. Inserting an invoice in `issued` status is rejected because this flow only creates drafts.

### 8.2. Updates

Separating both conditions is essential:

```text
Allowed to pick row for update:
    same tenant, is owner, current status is draft

Allowed to accept post-update row:
    still same tenant, exact owner, still draft
```

When updates are column-restricted to amount and note, column privileges prevent altering owner or tenant upfront. If column update privileges expand later, re-evaluate the `WITH CHECK` row policy and permission-transfer flows; never treat `GRANT` changes as independent from IAM.

`CHECK (amount_cents >= 0)` protects the value domain. Policies protect who may act. An invoice with a valid amount can still be one the sender lacks authority to edit.

### 8.3. Deletes, upserts, and bulk operations

Deletion requires dedicated action permission, database privilege, and row-selection policy. The current example intentionally omits deletion. For soft deletes via `UPDATE deleted_at`, soft deletion must be treated as a distinct business action rather than piggybacking on note-editing permission.

Upserts, `RETURNING` clauses, and bulk updates can involve read, insert, and update permissions together. Define every execution path explicitly; never assume `SELECT` permission implies `INSERT ... ON CONFLICT DO UPDATE` shares the same authorization.

When updating a list of IDs, the API contract must choose explicitly between all-or-nothing rollback or per-item results per policy. Never silently report “all updated” when the actual updated row count differs from requested IDs.

### 8.4. Permission changes and data concurrency

RLS does not automatically turn permission checks into business locks. When permissions depend on concurrently changing membership tables, sharing grants, or assignees, define when decisions take effect.

Transfers or approvals may require transactions, record version checks, or domain locks beyond policy checks. For policies querying external permission tables, also consider snapshot isolation and how revocations interact with in-flight transactions. Never promise “instant revocation” when tokens, transactions, or caches still hold prior state.

## 9. Access paths must be treated as part of the design

### 9.1. Read-by-ID, listings, and pagination

`GET /invoices/{id}` must enforce the same scope as the listing endpoint. Never expose an unscoped `findById` merely because IDs appeared in an earlier listing page.

Count functions and page queries must use identical tenant, subject, and permission predicates. Pagination cursors must never act as proof of authorization: the subject may lose permissions between pages. Every subsequent page request must be evaluated under current context.

For invisible records, some APIs return `404` to avoid distinguishing “does not exist” from “not permitted”; others may use a `403` contract suited to their audience. Keep contracts consistent and avoid existence leaks via side channels.

### 9.2. Joins and related tables

If invoices are protected yet an invoice-lines table allows unrestricted direct reads, users still have a path to unauthorized data. Every directly queryable table needs a corresponding protection strategy.

Join conditions should also reflect tenant boundaries:

```sql
SELECT i.invoice_id, l.line_no, l.description
FROM billing.invoices AS i
JOIN billing.invoice_lines AS l
  ON l.tenant_id = i.tenant_id
 AND l.invoice_id = i.invoice_id;
```

This illustrates the join principle; `invoice_lines` is not part of the lab schema created earlier. Accurate joins do not replace authorization checks on direct reads of the line-items table.

### 9.3. Caches and search indexes

A cache keyed solely by `invoice_id` can serve one user’s data to another. Full-response caches must incorporate tenant and effective permission scope, or re-evaluate authorization before serving cached data.

When permissions differ among users within the same tenant, adding only tenant to cache keys is still insufficient. Sharing changes or revocations require invalidation strategies matching product guarantees.

Data replicated into a search index does not automatically inherit source-table policies. The search layer must enforce equivalent document scopes, including snippets, autocomplete suggestions, and result counts.

### 9.4. Report exports and background tasks

Background jobs should receive subject or workload identity, tenant, action, job ID, and granted scope. At execution start or export delivery, apply verification rules fitting execution time.

A tenant A job must never drift into tenant B context merely because it acquired a fresh connection. A worker using an administrative role to export reports can bypass every RLS guardrail applied to ordinary requests.

Output files, object stores, and download links also require access controls. Protecting the query yet publishing a public download URL breaks boundaries at the final step.

## 10. Limits of database RLS to understand accurately

### 10.1. Privileged accounts and administrative paths

Never use `superuser`, `BYPASSRLS` roles, owning roles, or roles able to `SET ROLE` into them to run application user requests. Owners can also alter policies; separating request-serving accounts from deployment accounts is a stronger boundary than relying solely on `FORCE`.

Row-level policies also do not filter every table-level operation. For example, never grant `TRUNCATE` to runtime expecting it to delete only visible rows. Administrative and object privileges must match actual runtime duties.

### 10.2. Views and functions running under different privileges

A view does not automatically evaluate policies under the caller’s identity as you might assume. PostgreSQL offers `security_invoker` to evaluate permissions on underlying relations as the view caller; `security_barrier` addresses a different predicate-evaluation concern. Read the exact semantics of each option and base-table rights rather than treating them as equivalent. [Source: PostgreSQL — CREATE VIEW](https://www.postgresql.org/docs/17/sql-createview.html).

Similarly, `SECURITY DEFINER` functions access data with the definer’s privileges. If such a database API is needed, restrict execute privileges, allowed actions, and object/context handling; never turn it into an arbitrary SQL runner.

### 10.3. Inference leaks and error messages

RLS does not promise eliminating all inference channels. Uniqueness or foreign-key errors can disclose the existence of rows the user cannot read. Never forward verbatim database error messages containing sensitive values to APIs.

Reducing leaks requires combining key models, grant patterns, error contracts, and query controls. If the product allows aggregations over sensitive sets, also evaluate what can be inferred from published aggregates.

### 10.4. Replicated data and backups

RLS enforces policy at that database’s enforcement point. Exports, summary tables, data warehouses, and backup files need their own authorization models. Never assume source-table policies travel automatically with copied data.

Backup and restore procedures must verify completeness under the proper operational role. A filtered backup query mistakenly treated as “complete” can produce an incomplete backup.

## 11. Performance and operability

Permission design should align with query shape. For tenant-and-owner queries, an index on `(tenant_id, owner_id, invoice_id)` is a candidate to evaluate, not a guarantee of optimality for every data distribution.

Inspect query plans using the actual runtime role and representative contexts: small tenants, large tenants, owner-only readers, and tenant-wide readers. Plans measured under administrative accounts may not reflect restricted execution paths.

Policies invoking functions or querying permission tables per row can add overhead. When adding sharing relationships, evaluate indexing for those relations, decision reuse, and revocation requirements. Never remove the tenant predicate to work around a performance issue.

Operationally, distinguish:

- No records match the business query.
- Subject cannot see the record due to policy.
- Context is missing or invalid.
- Query lacks object permission or hits a data error.

Public APIs may intentionally collapse some cases, yet internal telemetry must distinguish policy-deployment bugs from context-propagation failures. Never log access tokens, credentials, or entire data rows to debug causes.

## 12. Self-verification matrix

The matrix below uses the four rows I1–I4 defined earlier. Each case starts from known lab data, verified context, and the real runtime connection. Intentional error tests should run in separate transactions because SQL errors abort the active transaction.

| Context and operation | Expected | What is verified |
|---|---|---|
| An in A, normal read | I1, I4 | Restricted by owner |
| Binh in A, normal read | I2 | Same tenant alone grants no access to others’ rows |
| Binh in A, tenant-wide read | I1, I2, I4 | Expands read strictly within tenant |
| Binh in A, tenant-wide read searching for I3 | I3 not visible | Tenant guardrail remains mandatory |
| An edits `note` on I1 | One row updated | Owner and draft status |
| An edits `note` on I2 | Zero rows updated | Cannot edit someone else’s invoice |
| An edits `note` on I4 | Zero rows updated | Readable, yet status forbids edits |
| Binh has tenant-wide read in A, edits I1 | Zero rows updated | Broad read permission grants no write rights |
| An inserts invoice in B | Policy error | New-row tenant validation |
| An inserts in A with owner Binh | Policy error | New-row owner validation |
| An inserts an `issued` invoice | Policy error | Creation flow allows drafts only |
| An changes `owner_id` via runtime | Column privilege error | Restricted writable columns |
| Runtime runs `DELETE` | Privilege error | Flow has no delete permission |
| Runtime reads without setting context | Zero rows visible | Missing context opens no access |
| Request A ends, connection reused for B | Only context B data | Pool context isolation |
| Client self-sends tenant-wide read flag | Ignored by backend | Permission source must be verified |

Beyond visible rows, verify `COUNT`, total amounts, pagination, exports, and multi-ID APIs. Using at least two subjects inside the same tenant catches bugs that two-tenant-only tests miss.

An important test is adding a broad read policy in a test environment and confirming the tenant guardrail still holds. If a new privilege leaks cross-tenant data, policy combination or role setup failed to enforce mandatory boundaries.

These scenarios are practice guidelines for learners; implementation and sign-off on production systems must follow that system’s verification procedures.

## 13. Case study: listing works yet file export leaks

A multi-tenant system has an invoice list screen showing only the logged-in user’s rows. The team adds an Excel export feature calling `findAllByTenantId`, reasoning everyone in the company already passed SSO.

An exports a file and receives Binh’s I2 as well. Tenant isolation still holds: An does not see I3 from tenant B. However, row-level access inside tenant A expanded beyond policy.

Two false assumptions caused this. First, SSO login verifies session and identity per configuration, not permission to read all invoices. Second, matching tenant is only one mandatory condition; policy also requires ownership or tenant-wide read permission.

The right design makes the export job use the same scope semantics as interactive queries, propagates context with matching lifecycle, and protects the output file. If the job genuinely needs broader aggregation rights, grant them to an explicit workload identity or delegated workflow with matching audits.

A useful audit record might store subject, tenant, action `invoice:export`, job ID, policy version, and exported row count. Audits explain decisions; they do not replace data-filtering predicates.

## 14. Key takeaways

Row-level access answers which records a subject may read or mutate. Authentication, action rights, column permissions, and business validation all contribute to decisions without replacing row scoping.

Tenant conditions must hold across every allow branch. Read and write permissions must be defined separately; updates must validate both old rows and resulting new rows. Identities and permissions passed to the database must come from verified sources with lifecycles matching the request or unit of work.

RLS helps when the database enforces policies under the right role and context. Its effectiveness still depends on surrounding access paths: connection pools, views, functions, caches, search indexes, exports, and background workloads. A solid self-check is picking distinct subjects, predicting the exact permitted record set, and matching every operation against that prediction.
