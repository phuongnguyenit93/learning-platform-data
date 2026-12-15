# Query Projection

## Learning Objectives

After this lesson, learners will be able to:

- Explain what **query projection** is, distinguishing **column/field projection** from **row/record selection**, filtering, masking, and aggregation.
- Apply the principle of **querying only the fields needed for the processing purpose** instead of using `SELECT *` or loading entire entities and stripping fields at the UI.
- Design a **field–purpose contract** for each API, use case, worker, report, and recipient, combining classification labels, business relationships, tenants, and permitted actions.
- Use projection patterns in **SQL, Spring Data JPA/ORM, MongoDB, GraphQL, and search/analytics**, and recognize when frameworks still fetch unexpected data.
- Distinguish **projection pushdown** from **predicate pushdown**, understanding both the performance benefits and security limitations when a column absent from output is still used in `WHERE`, `JOIN`, `ORDER BY`, or computed functions.
- Prevent **indirect leakage** through aggregated results, overly small groups, counts, facets, response timing, error messages, and repeated queries capable of inference.
- Verify projections at **database boundaries**, API responses, events/exports, ETL, caches, and AI/RAG; protect logs, copies, test data, retention, and deletion of derived assets.
- Write contract tests, authorization tests, and migration plans from broad queries to verifiable minimal projections.

This lesson belongs to the **Processing Minimization** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module's goal is to inventory, classify, label sensitivity, restrict usage purposes and sharing scope, practice masking, limit collection, manage retention and deletion, and protect logs, copies, and test data throughout the entire lifecycle. **Query projection** is a direct design technique in the processing stage: **passing into and out of each step only the fields truly needed**.

## 1. What Is Query Projection?

In the relational model, **projection** selects specific **attributes/columns** of a relation to construct a result set. In SQL, projection is typically expressed by the list of expressions following `SELECT`. However, SQL uses **bag/multiset** semantics by default, whereas projection in traditional set-based relational algebra removes duplicates; therefore, the two should not be completely equated when analyzing row counts or `DISTINCT`.

For example, a `support_cases` table has these columns:

```text
case_id, tenant_id, assigned_agent_id, status, updated_at,
customer_email, customer_address, identity_document_ref,
identity_ocr_text, internal_notes, attachment_metadata
```

A ticket list screen only needs `case_id`, `status`, and `updated_at`. Projection queries exactly those three fields:

```sql
SELECT case_id, status, updated_at
FROM support_cases
WHERE tenant_id = :authorized_tenant_id;
```

By contrast, the statement below returns data that does not serve the screen:

```sql
SELECT *
FROM support_cases
WHERE tenant_id = :authorized_tenant_id;
```

Even if the frontend only displays three values, columns like `identity_ocr_text` may have been **returned by the database over the connection, deserialized into objects, stored in cache, emitted in debug logs, or recorded in APM spans**. It cannot be called minimization simply because the final JSON response has fewer properties.

### Projection Is Not Row Filtering

Distinguish two dimensions clearly:

- **Projection / vertical minimization:** selecting only the needed **columns or expressions**.
- **Selection / row filtering / horizontal minimization:** selecting only the **rows/assets** authorized for processing, such as the right tenant and assigned tickets.

For instance, a query returning only three columns without a tenant filter can still expose record statuses belonging to others. Conversely, a query filtering a single ticket with `SELECT *` still loads unneeded fields.

```text
Source data: N rows x M columns

Row filter          -> only rows matching tenant/resource/purpose
Column projection   -> only fields needed for action/recipient
Output controls     -> masking, export limits, and retention per policy

All three conditions must be verified.
```

## 2. Why Is Projection Data Minimization at the Processing Stage?

Even when data collection has a valid basis, **not every service or recipient needs to process all stored fields**.

Benefits of projection:

1. **Reduces data crossing processing boundaries:** DB → service → API → client, DB → ETL → warehouse, source → model provider.
2. **Shrinks exposure surface:** fewer sensitive fields sit in DTOs, buffers, serializers, traces, or accidentally logged objects.
3. **Reduces risk of misuse:** jobs receive only approved fields, making misuse of remaining fields harder.
4. **Lowers transport and memory costs:** many databases/drivers avoid returning large columns or unneeded LOBs.
5. **Clarifies API contracts:** a source schema change does not automatically inject fields into responses.
6. **Supports field-level access:** a `read_masked` screen does not need to query raw scans or original secrets.
7. **Simplifies derived data retention:** output datasets contain only purpose-relevant fields, avoiding unnecessary extra copies.

**Limitations to remember:** projection reduces values returned by a query, yet **does not guarantee the database avoids reading pages, indexes, filter columns, or logging plans/queries**. Actual I/O reduction depends on engine, indexing, storage layout, and query plan. Projection also **does not replace authorization, encryption, retention, or data processing agreements**.

## 3. From Purpose to Field: Do Not Start with SELECT *

Before writing a query, define the **minimal output** for each activity.

A company operating sales and support has these flows:

| Activity | Recipient | Potentially needed fields | Not needed by default |
| --- | --- | --- | --- |
| Staff ticket list | Assigned agent | `case_id`, `status`, `updated_at` | Document images, OCR text, full address |
| Verification status detail | Assigned case agent | `case_id`, `verification_status` | Raw identity document and photo evidence |
| Special verification step | Authorized reviewer | Fields/documents approved for cross-checking | Full profiles of all customers |
| Order notification | Notification worker | `order_ref`, `status`, required contact channel | Support history or tokens |
| Support operations report | Approved BI | Aggregated counts/averages per period | Emails, ID numbers, per-customer rows |
| Performance monitoring | SRE/observability | Correlation ID, error code, latency | Payloads, passwords, access tokens |
| RAG answering case status | Tool invoked under user permissions | Relevant passages/fields from authorized source | Unrelated full documents |
| Partner export | Approved processor/recipient | Required transaction IDs and statuses | Raw entities, out-of-contract fields |

**"Potentially needed" is not automatic approval.** The business owner confirms necessity; the data owner reviews labels/lineage; privacy/security verify processing conditions and egress points where applicable.

### Sample Field–Purpose Contract

```text
Activity: ACT-RESOLVE-CASE
Subject: assigned_support_agent
Resource: one assigned case in authorized tenant
Action: read_case_status
Purpose: answer_status_question
Fields: case_id, status, updated_at
Excluded: identity_ocr_text, identity_document_ref, payment_details
Destination: approved support UI
Retention of response/cache: policy-bound, avoid raw payload logging
```

If a workflow transitions from viewing status to reviewing identity, **design a separate activity and projection** rather than elevating every status query to return full details.

## 4. Types of Projection to Distinguish

| Type | Meaning | Example | Note |
| --- | --- | --- | --- |
| **Column/field projection** | Returns only selected columns | `SELECT id, status` | Requires row filters and policy constraints |
| **Expression projection** | Returns transformed values | `CASE WHEN ... THEN ... END` | Expressions may still read sensitive columns |
| **Masked projection** | Returns partially masked values | Contact number showing last digits only | Must protect underlying query and test masking |
| **Aggregated projection** | Returns grouped SUM/COUNT/AVG | Ticket count per week | Small groups and repeated filters risk inference |
| **Join projection** | Returns columns from multiple sources | `SELECT o.id, s.status` | JOINs expand relations, risk, and row counts |
| **Nested/document projection** | Selects fields inside JSON/documents | `status`, `customer.contact_masked` | Nested objects leak extra fields if selected broadly |
| **Derived projection** | Produces output from source fields | `verification_status` | Outputs need distinct labels, owner, purpose, and lineage |
| **API/GraphQL selection** | Client specifies display fields | `{ caseId status }` | Client selection is not permission; server must enforce |

A projection can **have fewer fields and still contain sensitive data**. For example, returning only `identity_number` is a single column, yet it is a high-risk column. Classify by content and context, never assuming "fewer columns means more public."

## 5. Minimization Architecture from Query to Recipient

```mermaid
flowchart TD
  REQ["Request from user / job / recipient"] --> ACT["Determine activity and purpose server-side"]
  ACT --> SCOPE["Resolve subject, tenant, relationship, action"]
  SCOPE --> POLICY{"Policy for resource and fields?"}
  META["Data inventory, label, owner, lineage"] --> POLICY
  POLICY -- "DENY / REVIEW" --> STOP["Do not query/return out-of-scope data"]
  POLICY -- "ALLOW with projection" --> QUERY["Query needed columns + verified row filter"]
  QUERY --> DB["Database / data source"]
  DB --> DTO["Minimal DTO/view, no raw entity"]
  DTO --> REDACT["Mask/redact/aggregate if needed"]
  REDACT --> EGRESS{"Check destination and export action?"}
  EGRESS -- "No" --> STOP
  EGRESS -- "Yes" --> OUT["Exact output for recipient"]
  OUT --> AUDIT["Metadata audit, no raw payload"]
  OUT --> LIFE["TTL/cache/retention/deletion per policy"]
```

This diagram is a **logical architecture**: in many systems, policies are enforced at databases/views or multiple PEPs rather than in a single controller. What matters is having no direct call path to tables, objects, exports, or search indexes bypassing checks.

**Never let clients decide authorization by sending `purpose=approved`, `tenant_id`, or `allowed_fields`.** The server resolves purpose from the workflow and derives permissions from trusted sources; clients may request a smaller subset within the **permitted scope**, never expand it.

## 6. SQL: Selecting Specific Columns and Filtering Rows to Scope

### 6.1. Query with Excess Data

```sql
-- Anti-pattern: fetch full record then display a few fields.
SELECT *
FROM support_cases
WHERE case_id = :case_id;
```

This has two flaws: fetching **all fields** and lacking **tenant/relationship authorization**. An unpredictable ID does not replace resource authorization checks.

### 6.2. Minimal Query for an Assigned Staff Member

Suppose a system has `support_cases` and `case_assignments` tables:

```sql
-- All parameters are server-verified and safely bound.
SELECT
    c.case_id,
    c.status,
    c.updated_at
FROM support_cases AS c
WHERE c.case_id = :requested_case_id
  AND c.tenant_id = :authorized_tenant_id
  AND EXISTS (
      SELECT 1
      FROM case_assignments AS a
      WHERE a.case_id = c.case_id
        AND a.agent_id = :authenticated_actor_id
        AND a.assignment_state = 'ACTIVE'
  );
```

The query returns only fields needed for the screen; `EXISTS` verifies the relationship without duplicating rows as a multi-match JOIN might. In practice, you must also enforce assignment tenant, assignment validity window, supervisor roles, actions, classification, and purpose per your real data model.

**Parameter binding** must be used for request-influenced values. Never concatenate raw `case_id` into SQL strings. However, parameter binding does not fix **missing tenant/authorization predicates**.

### 6.3. Projection for Detail Screens with Masked Data

In some cases, the backend needs access to original values to compute a masked result. If policy allows, use an **authorized view/function** returning reduced output without granting raw columns to end users.

```sql
-- Example masking logic depends on format and database.
-- Do not treat this SQL as a complete redaction/permission policy.
SELECT
    c.case_id,
    c.status,
    CASE
        WHEN c.contact_last4 IS NOT NULL
        THEN CONCAT('***-***-', c.contact_last4)
        ELSE NULL
    END AS contact_masked
FROM support_case_views AS c
WHERE c.case_id = :requested_case_id
  AND c.tenant_id = :authorized_tenant_id;
```

This assumes `contact_last4` is an attribute validly generated/stored for the masked view. This avoids bringing full contacts onto the query path. If masking from raw contact in the database, the engine still reads the raw value within an authorized context, so **query permissions, functions, logs, caches, and data types must be controlled**.

### 6.4. Avoid SELECT * in JOINs

```sql
-- Anti-pattern: returns all columns from multiple tables, risking key collisions and leaks.
SELECT *
FROM orders AS o
JOIN customers AS cu ON o.customer_id = cu.customer_id
WHERE o.order_id = :order_id;

-- Intentional projection for status notification:
SELECT
    o.order_id,
    o.status,
    o.updated_at
FROM orders AS o
WHERE o.order_id = :order_id
  AND o.tenant_id = :authorized_tenant_id;
```

If a job only needs order status, **it does not even need to JOIN `customers`**. If joining a contact field is genuinely required, verify the purpose and fetch only that field along a controlled path.

## 7. Projection Does Not Block All Inference Paths

**Columns omitted from SELECT can still influence results.** This is a critical limitation:

```sql
-- Returns IDs only, yet WHERE leaks information from a sensitive field.
SELECT customer_id
FROM customer_profiles
WHERE medical_flag = TRUE;
```

The result reveals who belongs to the `medical_flag` group even though that column **never appears directly in the output**.

Similarly:

- `WHERE salary > ...` lets attackers infer salary brackets via repeated queries.
- `ORDER BY private_score` makes result ordering leak score information.
- `GROUP BY sensitive_category` forms groups tied to protected characteristics.
- `HAVING COUNT(*) = 1` can expose a single-person group.
- `JOIN` with a sensitive table confirms existence or linkage of a record.
- `COUNT(*)`, pagination totals, facet counts, or response timing can act as inference channels.
- Error messages like "record exists but forbidden" sometimes disclose asset existence.

**Projection controls directly selected output data; it is not a complete anti-inference defense.** You must restrict **which attributes may be queried**, limit filters/sorts/aggregations, enforce group-disclosure rules, rate-limit, and assess differential query risks per use case.

### Diagram of Projection and Inference Paths

```mermaid
flowchart LR
  RAW["Source with sensitive columns"] --> SEL["WHERE/JOIN/ORDER/GROUP on source columns"]
  SEL --> PROJ["SELECT only a few fields"]
  PROJ --> OUT["Short output"]
  SEL -. "Row count, ordering, groups, timing" .-> LEAK["Inference potential"]
  OUT --> REVIEW["Review permissions and content"]
  LEAK --> REVIEW
```

There is no universal group-size threshold guaranteeing anonymity for all datasets. For published reports, evaluate repeated queries, side information, external datasets, and risk-reduction techniques appropriate to the analytical model.

## 8. Projection Pushdown and Predicate Pushdown

These are performance concepts commonly found in databases, dataframes, SQL engines, and distributed analytics systems.

- **Projection pushdown:** pushing selection of required columns down close to the storage reader so unused columns are not loaded into upper processing layers when the engine supports it.
- **Predicate pushdown:** pushing row filter predicates (`WHERE`) down to the source, reducing rows transferred.
- **Aggregation pushdown:** performing aggregation at the source when feasible instead of sending raw rows to a service to count/compute.

Example:

```text
Without pushdown:
  DB -> loads many fields and many rows -> application filters/projects
  -> API returns a few fields

With pushdown when supported by engine:
  DB applies row filter + column projection
  -> application receives only needed data
  -> API returns minimal view
```

### Avoiding Misconceptions About Pushdown Capabilities

1. Writing `SELECT a, b` does not guarantee every DB reads only two columns physically. Row stores may read full pages; indexes or columnar stores use different strategies.
2. Query optimizers may rewrite plans, materialize intermediate data, or use temporary storage. Measure and verify **query plans/metrics** when risk or performance matters.
3. `WHERE` may access sensitive columns that are not returned. Permissions on predicates must also be evaluated.
4. An ORM may **load the full entity** before the application maps it to a DTO; that is not database-level projection.
5. An ETL connector may transmit full rows even if downstream selects only a few fields if pushdown is unsupported or misconfigured.
6. A narrow API response does not prove the database query did not return extra fields.

Security objectives must not depend entirely on the optimizer: enforce **field contracts at every data boundary and access controls at the source**.

## 9. Spring Data JPA/ORM: Return DTOs Instead of Broad Entities

In Spring Boot applications, an anti-pattern is having repositories return entities holding many sensitive fields and letting controllers extract three properties.

### Full Entities Can Carry Out-of-Purpose Data

```java
// Illustrative: repository returns an entity holding extensive data;
// mapping in controller afterward may still have loaded extra fields.
SupportCase entity = repository.findById(caseId).orElseThrow();

return new CaseListItem(
    entity.getId(),
    entity.getStatus(),
    entity.getUpdatedAt()
);
```

Aside from lacking tenant and relationship filters in this snippet, loading the entity can fetch more columns than needed. Lazy loading and `EAGER`/`FETCH`/`JOIN` associations make actual behavior depend on mappings and queries.

### DTO Projection via JPQL

```java
package com.example.support;

import java.time.Instant;
import java.util.UUID;

public record CaseListItem(
    UUID caseId,
    String status,
    Instant updatedAt
) {}
```

```java
package com.example.support;

import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface CaseReadRepository extends Repository<SupportCase, UUID> {

    @Query("""
        SELECT new com.example.support.CaseListItem(
            c.id,
            c.status,
            c.updatedAt
        )
        FROM SupportCase c
        WHERE c.id = :caseId
          AND c.tenantId = :tenantId
          AND EXISTS (
              SELECT 1 FROM CaseAssignment a
              WHERE a.supportCase = c
                AND a.agentId = :actorId
                AND a.assignmentState = 'ACTIVE'
          )
        """)
    Optional<CaseListItem> findAuthorizedCaseListItem(
        @Param("caseId") UUID caseId,
        @Param("tenantId") UUID tenantId,
        @Param("actorId") UUID actorId
    );
}
```

This is **illustrative code using hypothetical entities**, not a standalone compilable project. `tenantId` and `actorId` must originate from authenticated/server-side context; policies may also require checking role, purpose, classification, and action before or alongside the query.

**DTO constructor projection** specifies the exact attributes needed for output. Enable SQL inspection in a test environment with synthetic data to verify that ORM-generated queries **genuinely select only the expected columns**.

### Interface-Based Projection

Spring Data JPA also supports interface-based projections in some cases. However, **nested projections, open projections using SpEL, entity graphs, eager relations, or custom mappers** can cause the ORM to load unintended objects/relations. Never claim all interface projections reduce queries identically to constructor DTOs; verify actual SQL and your specific library version.

### ORM Implementation Rules

- Use **request-specific DTOs** and repository methods tied to the use case.
- Avoid returning JPA entities directly through REST serializers.
- Enforce column/row authorization directly in queries or a trusted data access layer.
- Use pagination; avoid loading entire datasets and slicing in memory.
- Watch out for `@EntityGraph`, lazy/eager settings, N+1, unneeded mappings, and `getReference`.
- Do not let mappers call sensitive getters just to populate a narrow view.
- Separate genuine admin `findAll` operations from regular workflows.
- Inspect generated SQL when mappings/schemas change, not only the returned JSON.
- Audit SQL logging/profiling so raw bind parameters containing PII/secrets are never recorded.

## 10. GraphQL: Client Field Selection Is Not Authorization

GraphQL normally lets clients define selection sets:

```graphql
query CaseStatus($caseId: ID!) {
  case(id: $caseId) {
    id
    status
    updatedAt
  }
}
```

This aligns nicely with projection, yet **does not prove the backend loaded only three fields**. The resolver may fetch the full entity from the database while the GraphQL serializer emits only three fields. If the schema allows clients to request `identityOcrText`, the fact that a normal client doesn't ask for it **is not protection**.

### Enforce Controls at Least at Three Layers

1. **Field authorization:** which fields are permitted per role, resource, purpose, and action?
2. **Resource authorization:** which cases/tenants/relationships may be queried?
3. **Data access projection:** the resolver selects only matching columns/fields; avoid fetching full entities or unneeded nested relations.

A GraphQL resolver must enforce permissions on **sensitive fields even inside nested objects**, not only on root queries. A client's field selection is a **data request**, not a policy.

### Specific Risks

- **Nested queries:** a query can traverse deep across relations to extract out-of-scope data.
- **Aliases:** renaming fields in a query does not change execution permissions.
- **Introspection:** knowing the schema does not grant data permissions, but metadata exposure should be evaluated per context.
- **Batching/DataLoader:** optimizes N+1, yet caches must be isolated per user/tenant/purpose for sensitive content.
- **Query complexity/depth:** unrestricted selections can cause heavy load or broad exposure.
- **Error paths:** never place sensitive values in exceptions or GraphQL error extensions.
- **Subscriptions:** access valid at connection time may become invalid when events arrive; re-check resource permissions.

Never substitute "only return fields the client asks for" for field allowlists or policies. Proper query projection combines **minimal selection** with **authorized access**.

## 11. MongoDB / Document Databases and Nested Projection

In document stores, avoid loading full documents just to read a few fields. For example, in MongoDB:

```javascript
// Synthetic example using MongoDB driver/shell syntax.
db.supportCases.find(
  {
    caseId: "CASE-EXAMPLE-104",
    tenantId: "TENANT-EXAMPLE-A"
  },
  {
    _id: 0,
    caseId: 1,
    status: 1,
    updatedAt: 1
  }
);
```

Here `_id: 0` illustrates **excluding the default `_id` field** from results when unneeded. Query predicates must take tenant and resource scope from a trusted server; this example omits full assignment/role checks.

### Notes on Nested Objects

If a `customer` field holds `name`, `email`, `address`, and `identityDocument`, projecting the entire `customer` object returns excess data. Select only permitted subfields and test nested array/object mappings, schema evolution, null/missing fields, and aggregation pipelines.

With `aggregate`, stages like `$match`, `$project`, and `$group` filter/aggregate data. Still, the database engine must read fields participating in filters or calculations; they do not become public as a result. Users permitted to query via pipelines must be restricted from sensitive operations/filters to prevent inference.

### Search Engines and Source Filtering

Some search engines support source filtering to return a subset of fields from an index. However:

- `_source includes/excludes` or equivalent options **do not automatically constitute field-level security**.
- Indexes, inverted term dictionaries, highlights, facets, aggregations, and query filters can still contain/leak signals from sensitive fields.
- Search response projection does not necessarily remove fields from **index storage or replicas**.
- Search snippets, titles, and hit counts can disclose out-of-scope data.
- When sources are deleted or reclassified upward, reindex/invalidate and handle caches/replicas per policy.

## 12. Query Projection in ETL, BI, and Data Warehouses

Analytical pipelines often read many rows and produce derived assets. Projection should happen as close to the data source as possible **within technical and business constraints**.

```mermaid
flowchart LR
  OLTP["Operational DB: many fields"] --> CT["Source filter: tenant, purpose, column allowlist"]
  CT --> STAGE["Minimal staging"]
  STAGE --> AGG["Approved aggregate / join"]
  AGG --> MART["Audience-scoped data mart"]
  MART --> BI["Dashboard / export"]
  STAGE -. "No raw debug payloads" .-> OBS["Metadata metrics/audit"]
  OLTP -. "Separate policy backup" .-> BACKUP["Backup / restore"]
  MART --> LIFE["Retention, owner, lineage, sharing"]
```

### Do Not Select All Columns "For Convenient Reporting Later"

For example, BI needs weekly ticket counts:

```sql
-- An example aggregation with reduced output fields.
SELECT
    DATE_TRUNC('week', created_at) AS ticket_week,
    COUNT(*) AS ticket_count
FROM support_cases
WHERE tenant_id = :authorized_tenant_id
  AND created_at >= :window_start
  AND created_at < :window_end
GROUP BY DATE_TRUNC('week', created_at);
```

`DATE_TRUNC` syntax depends on the database; the example is illustrative. Output omits email or OCR text. Yet **`tenant_id`, `created_at`, and record existence are still processed to compute counts**; `COUNT(*)` can leak small-group data when filters permit. Evaluate reporting policies, subject populations, query combinability, and viewing permissions.

### Difference Between Raw Datasets and Data Marts

- **Raw landing zone:** may ingest multiple fields per approved ingestion; never open to BI by default.
- **Curated dataset:** enforces schemas, labels, lineage, field selection, and data quality.
- **Data mart:** contains only fields and aggregates needed for a specific audience/purpose.
- **Export/report:** a new derived asset with its own recipient, retention, and review requirements.

If analytical needs only require aggregates, organizations should consider avoiding sending raw customer rows into data marts. Not all aggregates are anonymous; small-group and differential query risks still require review.

### Partitions, Columnar Storage, and Execution Plans

Columnar storage systems can reduce reads of unneeded columns when queries allow; partition pruning and predicate pushdown reduce scanned data volume based on conditions. Performance outcomes depend on file format, statistics, engine, clustering, and indexes.

In security work, never cite "90% fewer bytes scanned" as proof that all sensitive fields are protected. Inspect **source permissions, query plans/field lists, staging locations, destination data, and egress points**.

## 13. Projection with JSON, Nested Fields, and Computed Values

Data does not always sit in flat columns. A single JSON column can hold an entire profile.

```json
{
  "caseId": "CASE-EXAMPLE-104",
  "customer": {
    "contactEmail": "example@example.test",
    "identityDocument": "DO-NOT-SEND-RAW-DOCUMENT",
    "address": "EXAMPLE-ONLY"
  },
  "status": "OPEN"
}
```

If a query selects only the `payload` column holding the full JSON, even though `SELECT payload` returns **one column**, it still carries many sensitive fields. Extract specific nested properties or design schemas aligned with purpose.

### Projection Must Be Analyzed Against Actual Data

- **JSON blob columns:** one technical column can equate to dozens of business attributes.
- **Encrypted blob columns:** may contain extensive info; decrypting in the app to pick a few fields still brings raw data into app memory.
- **Computed fields:** values calculated from sensitive data can expose or allow inference of attributes.
- **Joined identifiers:** combining two pseudonymous IDs can increase re-identification power.
- **User-defined functions:** may access data beyond the returned columns.
- **Maps/arrays:** selecting a parent object can include unneeded nested fields.
- **Full text:** extracting a snippet from a document still requires checking source, permissions, and snippet exposure risk.

**Counting SQL columns is insufficient to verify data minimization.** Inventory by **business field and content**, including values inside JSON/files/arrays.

## 14. Field-Level Authorization and Query Projection

A projection returning few fields does not automatically make those fields **authorized**. A sound policy typically combines:

```text
ALLOW projection only if:
  subject is authenticated and active
  AND resource/tenant/relationship are authorized
  AND processing activity & purpose are approved
  AND action (read_masked/read_original/export/aggregate) is permitted
  AND every projected field is within the server-side allowlist
  AND label/compartment/review conditions are satisfied
  AND destination/recipient is approved when data leaves the boundary
```

### Comparing Policies Across Two Roles

| Field | Support agent on assigned ticket | Authorized identity reviewer |
| --- | --- | --- |
| `case_id` | Viewable | Viewable |
| `status` | Viewable | Viewable |
| `contact_masked` | Viewable when needed | Viewable when needed |
| `contact_original` | Not by default | Only when purpose/conditions permit |
| `identity_document_ref` | Not by default | May be needed in verification workflow |
| `identity_ocr_text` | Not by default | Only cross-check portion if approved |
| `payment_secret` | No | Not merely because document viewing is allowed |
| `bulk_export` | Separate action | Separate action |

**Never use classification rank alone** to authorize queries. An employee with `RESTRICTED` clearance still cannot view records from another tenant or unassigned tickets.

### Authorization for WHERE Columns and Operations

Someone not permitted to view `identity_number` is also not automatically permitted to filter data by `identity_number` to check whether a person exists in the system. Policies should distinguish:

- `may_return_field`: allowed to view value?
- `may_filter_by_field`: allowed in search predicates?
- `may_group_by_field`: allowed to form groups?
- `may_order_by_field`: allowed to sort by attribute?
- `may_aggregate_field`: allowed in statistics?
- `may_export_field`: allowed to send externally?

A query builder letting users freely choose `WHERE`/`GROUP` while locking only `SELECT` still leaks information.

## 15. Dynamic Projection: Clients Must Not Open Fields Themselves

An API sometimes supports `fields=caseId,status`. This feature lets clients request fewer fields, yet becomes a vulnerability if the backend accepts arbitrary column names sent by the client.

### Anti-Pattern

```text
GET /cases/CASE-104?fields=caseId,status,identityOcrText
```

If the server passes `fields` directly into a `SELECT` list or serializer mapping, attackers can request fields hidden from the UI. Concatenating column names directly into SQL also introduces injection risks; parameter binding generally cannot substitute SQL identifiers.

### Proper Design: Server-Side Field Allowlist

```javascript
// Illustrative pseudocode; not connected to a real database.
const views = {
  case_status: ["case_id", "status", "updated_at"],
  case_masked_contact: ["case_id", "status", "contact_masked"]
};

function allowedProjection(viewName, subject, resource, purpose) {
  if (!policyAllowsView(subject, resource, viewName, purpose)) {
    throw new Error("ACCESS_DENIED");
  }
  return views[viewName]; // Static mapping controlled by the server.
}

// Query builder must use approved mappings, parameterize values,
// and never concatenate raw field names from requests into SQL.
```

In real implementations, consider **action, tenant, relationship, classification, consent/processing conditions where applicable, and recipient**. Clients may request a subset of an approved view, yet **cannot add fields** outside the server contract. Behavior should not silently change on unknown field names without tests/telemetry to catch faulty clients.

### When High-Privilege Ad-Hoc Queries Are Needed

For data scientists/analysts permitted to build dynamic queries, do not necessarily ban all custom queries. Use approved datasets/views, restrict fields and scope, enforce time-bound access, log metadata, review exports, and enforce small-group policies. **Dynamic querying rights do not mean viewing every production column.**

## 16. Masking, Redaction, Tokenization, and Projection

| Control | What does it do? | Key difference to remember |
| --- | --- | --- |
| **Projection** | Excludes unneeded fields from output/query path | Does not make selected fields less sensitive |
| **Row filtering** | Limits which records are read/returned | Does not reduce field count per record |
| **Masking** | Obscures part of a value on display | If query loads raw into app, raw was still processed |
| **Redaction** | Removes content from shared copies | Must check text layers, metadata, embedded objects, and versions |
| **Tokenization** | Replaces values with mapped tokens | Vault/mapping still requires access limits and retention |
| **Pseudonymization** | Replaces identifiers; remains linkable | Does not automatically become anonymous |
| **Aggregation** | Summarizes instead of individual records | Small groups/repeated filters still risk inference |
| **Encryption** | Protects stored/transmitted data under proper conditions | On valid decryption or query, permissions and purpose still apply |

An API should prioritize **minimal field projection before serializing**, followed by masking/redaction per permissions. If only a status is needed from a verification service, querying that status expands processing far less than loading the entire document file and masking on the frontend.

### Labeling Derived Projections

A projection may be persisted as a **view, materialized view, cache, report, or export**. It then becomes a data asset with:

- `derived_asset_id` and list of sources.
- List of fields and transformations.
- Purpose and owner.
- Label evaluated from **remaining information and inference potential**.
- Tenant/compartment/ACL and recipients.
- Retention and source-linked update/deletion conditions.
- Copies across caches, logs, backups, BI, or processors.

Never automatically label an asset `PUBLIC` because the output has fewer columns than the source. A single ID-number column still needs protection; an approved aggregate may be reviewed for a distinct label once risks are verified.

## 17. Query Projection in OCR, AI, and RAG

An AI pipeline can easily inject **entire records** or documents into prompts when a question needs only a few fields.

### Support Status Question Example

An authenticated user asks: "Is my verification request finished?" The system can use:

```text
Authorized input: case_id
Query projection: case_id, verification_status, last_updated
Output: status and update time (if needed)
Excluded: document photos, OCR text, raw document, payment details
```

If an answer can be fetched directly from an authoritative source, **do not pass full documents into RAG/models**. This is also data minimization: avoiding an unnecessary egress point to a provider.

### RAG with Authorized Queries and Minimal Chunk Selection

```mermaid
flowchart TD
  USER["User + workflow"] --> AUTH["Authn, tenant, relationship, purpose"]
  SOURCE["Document + label + ACL + source version"] --> INDEX["Index / chunk / metadata"]
  AUTH --> RETRIEVE["Query authorized scope only"]
  INDEX --> RETRIEVE
  RETRIEVE --> CHECK{"Verify permission per chunk/source"}
  CHECK -- "Missing permission / metadata" --> DENY["Do not send into prompt"]
  CHECK -- "Valid" --> PROJECT["Select needed passage/fields, not full document"]
  PROJECT --> MODEL["Approved model/provider"]
  MODEL --> OUTPUT["Review output/citation/egress"]
  OUTPUT --> CACHE["Cache by tenant/subject/policy/version"]
  SOURCE --> INVALIDATE["Revoke permission / edit / delete"]
  INVALIDATE --> INDEX
  INVALIDATE --> CACHE
```

Key points to remember:

1. **Filter retrieval before the prompt**, rather than fetching all chunks and telling the model "do not disclose."
2. Search snippets, titles, and citations can also leak content; validate them like outputs.
3. Vector store projections may return little metadata, yet **embeddings/indexes remain risky derivatives**, not inherently anonymous.
4. Prompt builders must never serialize full `Customer`, `SupportCase`, or broad tool responses.
5. Tool calls must verify permissions like standalone APIs; models hold no authority on behalf of users.
6. Query-only caches are insufficient if they ignore subject/tenant/source ACLs.
7. Prompt and output logging must limit content; never turn transient inputs into long-lived logs.
8. Training/evaluation have separate purposes; permission to answer a ticket does not authorize using data for training.
9. When sources change labels or are deleted, handle chunks, embeddings, summaries, and caches by lineage.

### Projection in Ingestion Pipelines

If a multi-page PDF only requires extracting specific approved attributes, select relevant pages/regions/fields before invoking OCR or models. However, this must **preserve task accuracy** without cutting out data needed for verification. If a parser must read the entire file to locate fields, protect input files and intermediate data just like the source.

## 18. APIs, Events, Exports, and Processors: Multiple Projection Layers

You can query exactly three columns from the DB and then **re-attach sensitive fields** in the service before sending. Therefore, a minimal contract must apply to **final outputs and every egress point**.

### Response DTO

```json
{
  "caseId": "CASE-EXAMPLE-104",
  "status": "RESOLVED",
  "updatedAt": "2026-11-30T09:30:00+07:00"
}
```

Do not return the entire entity under a `details` or `metadata` key if raw PII remains inside.

### Approved Event Schema

```yaml
event_contract:
  event_type: case-status-changed
  version: 2
  activity_id: ACT-NOTIFY-CASE-STATUS
  fields:
    - case_id
    - status
    - occurred_at
  excluded_fields:
    - identity_document_image
    - identity_ocr_text
    - customer_full_profile
  allowed_consumers:
    - approved-notification-service
  log_raw_payload: false
```

A minimal event must be verified at the **producer serializer, broker schema, retry payloads, DLQ, and consumers**. An illustrative YAML file does not by itself guarantee those components stopped emitting fields.

### CSV/PDF Exports

A download endpoint may require different permissions than a read screen. Beyond query projection:

- Identify audience, recipient, purpose, and the `export` action.
- Use a server-side field allowlist; never let clients pick raw out-of-scope fields.
- Inspect outputs after JOINs, computed fields, and aggregations.
- For PDF redaction, check text layers, metadata, and embedded objects.
- Attach output ID/version, expiry, or retention per policy.
- Manage signed URLs, caches, and recipient-side copies within controlled boundaries.

### Processors and Partners

A processor may be approved to receive `status` without being authorized to receive identifying details. API projections must combine **destination policies**, recipient contracts, processing regions, subprocessors, and retention. TLS or encryption in transit does not permit sending extra fields outside purpose.

## 19. Logs, Traces, and Query Telemetry Must Not Break Minimization

A SQL query returning very few columns can still cause leaks if **ORMs or logging frameworks record raw bind values, SQL results, request bodies, or mapper exceptions**.

Places to inspect:

- SQL debug logs, Hibernate bind parameter tracing, ORM object `toString`.
- APM spans capturing query text, parameters, or sample rows.
- Exception stack traces printing results or filenames containing PII.
- BI query history and audit logs holding sensitive filters.
- Data pipeline debug dumps or snapshots on transformation failures.
- Cache keys containing identifiers or secrets.
- Search logs, LLM prompt/response tracing, and SaaS monitoring tools.

### Minimal Query Audit

```yaml
query_audit_event:
  event_id: QUERY-EXAMPLE-001
  actor_ref: ACTOR-EXAMPLE-007
  activity_ref: ACT-RESOLVE-CASE
  asset_ref: SUPPORT-CASES
  projection_contract_ref: CASE-STATUS-V3
  projection_fields: [case_id, status, updated_at]
  action: read_case_status
  decision: ALLOW
  policy_version: AUTHZ-V4
  row_scope_ref: VERIFIED-ASSIGNMENT
  destination_ref: APPROVED-SUPPORT-UI
  result_count_bucket: "1"
  raw_result_values_logged: false
  raw_bind_parameters_logged: false
  retention_policy_ref: ACCESS-AUDIT-RETENTION
```

This record uses **synthetic metadata**. `actor_ref`, `asset_ref`, and result counts can still relate to individuals or reveal activity, so audits need separate classification, permissions, and retention. Never print raw emails, identity numbers, tokens, or full query parameters just to prove a query used a projection.

### Query Plans Can Be an Information Source

`EXPLAIN` or query plans help verify columns/indexes and performance, yet on some systems outputs expose table names, predicates, parameters, or sensitive internals. Test with synthetic/sanitized data and restrict permissions and export paths for plans. Do not publish production plans to parties without a need.

## 20. Caches, Data Lineage, Retention, and Deletion of Derived Data

The goal of projection is reducing processed data, not merely shrinking response size. When query results are **cached or persisted**, evaluate their lifecycles separately.

| Asset | Control point |
| --- | --- |
| **In-memory DTO** | Do not serialize into out-of-purpose logs/dumps; release per runtime lifecycle |
| **Distributed cache** | Scope user/tenant/action/purpose, TTL, and invalidation |
| **Materialized view** | Source/column lineage, refresh policy, permissions, and labels |
| **Search index** | Stored/indexed fields, ACLs, reindex on source changes |
| **BI data mart** | Purpose/owner, small groups, retention, and export controls |
| **CSV/PDF report** | Output version, recipient, expiration, and copies |
| **Event/DLQ** | Schema allowlist, retry payloads, TTL, and recipients |
| **AI summary/embedding** | Source content, inference risk, RAG permissions, lineage-based deletion |
| **Log/audit** | Minimal metadata, access controls, and separate retention |
| **Backup/restore** | Copies may contain original fields even after projections stop returning them |

### If a Field Is Reclassified Upward or Deleted at the Source

Suppose `support_cases.identity_ocr_text` is deprecated and must be handled per policy. Related changes:

1. New queries no longer select that field.
2. ORMs/response mappers no longer fetch the raw field via broad mappings.
3. Events, exports, and reports stop transmitting the value.
4. Caches, search indexes, OCR-derived summaries, and snapshots must be evaluated.
5. Historical data, logs, backups, and processor copies are handled per separate retention and obligations.
6. If a dataset still serves another valid purpose, document the reason and scope instead of blind deletion.
7. After restore, never re-open permissions or re-expose data restricted/deleted under active decisions.

**Projection does not delete columns in the source database.** If **storage minimization** is needed, add a retirement/deletion process and assess obligations. If a field is merely deprecated from queries, historical values still require classification and access restrictions.

## 21. Measuring Effectiveness and Correctness

Measure both **actual data reduction** and **absence of functional errors or missed authorization**.

| Metric | Goal |
| --- | --- |
| % of queries with approved explicit projection | Reduce `SELECT *` in sensitive processing flows |
| Source fields loaded vs fields truly needed | Detect ORM over-fetch |
| Result/transfer bytes per endpoint/job | Verify transferred data reduction |
| Occurrences of sensitive fields outside approved views | Detect drift and faulty egress |
| % of endpoints with row/tenant/resource authz tests | Ensure projection does not replace horizontal filtering |
| % of fields with purpose, label, owner | Inventory coverage |
| % of data marts/derived assets with lineage and retention | Control persisted outputs |
| Ad-hoc queries using out-of-scope sensitive filters/groups | Detect inference surfaces |
| % of logging free of raw results/bind PII | Reduce copies in observability |
| Query latency and I/O before/after changes | Check performance trade-offs |
| Cache/RAG responses serving data from revoked sources | Assess invalidation |
| Regressions from consumers missing fields | Preserve valid operations |

Never measure success solely by reduced column count or byte size. A query fetching only `identity_number` can be smaller yet far riskier than an aggregate query of 20 non-identifying indicators. Evaluate **purpose, content, recipient, and permission constraints**.

## 22. Testing Query Projection

### Test Matrix

| Scenario | Expectation |
| --- | --- |
| Status query for valid ticket, tenant, and agent | Returns only `case_id`, `status`, `updated_at` |
| Client calls same endpoint for a different tenant | `DENY` or returns no record per API contract |
| Staff with same role but unassigned | No out-of-scope results |
| SQL uses `SELECT *` while DTO exposes three fields | SQL/query-plan contract test detects over-fetch |
| Mapper accesses `identity_ocr_text` outside view | Test detects unapproved query/field read |
| JPA interface projection triggers entity/association fetch | Generated-SQL integration test catches extra columns/relations |
| Client appends `fields=identityOcrText` | Does not widen access; rejected/denied per policy |
| JSON column holds nested document | Projection returns needed subfields, not blob with raw PII |
| GraphQL queries out-of-scope nested field | Field resolver denies; does not load raw for caller |
| GraphQL client asks only status while resolver loads full entity | Data-access contract test catches it despite narrow response |
| `WHERE` on sensitive field by user lacking filter permission | `DENY` per filter policy |
| `COUNT` query producing single-person group | Reviewed/published per policy, not auto-treated as anonymous |
| Valid role lacks `export` entitlement | `DENY` despite valid `read` permission |
| BI job joins customer identity out of purpose | `DENY/REVIEW` and blocks raw row transfer |
| Search returns snippet from out-of-ACL source | Blocked before emitting sensitive snippet/title/count |
| RAG prompt builder serializes full `Customer` | Synthetic prompt test catches and trims fields |
| Cached results lack tenant/user isolation | No cross-sharing; validate keys and authz |
| ORM logs record raw binds/emails/tokens | Log sanitizer/test detects and blocks |
| Query returns status only, yet downstream event carries full customer | Event contract test catches it |
| Source reclassified upward; derived materialized view stale | Block or restrict access; alert propagation |
| Derived report reaches end of retention | Handle report/cache per policy; do not keep indefinitely |
| Backup restores old schema/results | Re-apply projection policy, authz, and deletions |
| Parser/classification metadata unreadable | `DENY/REVIEW`; do not fall back to full entity |
| User allowed masked view calls direct object download | `DENY` at storage gateway |

### What Should Integration Tests Verify?

- **Executed SQL**: field lists, JOINed tables, predicates, number of ORM-generated queries.
- **Response contracts**: JSON/XML/CSV contain only allowed fields, including errors and pagination metadata.
- **Authorization**: test cross-tenant, cross-record, field/action/scope; simulate spoofed client roles/purposes.
- **Data minimization**: queries do not pull raw fields into service memory unnecessarily.
- **Runtime drift**: mapping changes, new entity fields, or GraphQL schema additions do not open data automatically.
- **Egress**: inspect events, webhooks, logs, BI, AI prompts, exports, and processors.
- **Lifecycle**: when sources change or delete, caches and derived assets update per policy.

### Sample Assertions with Synthetic Data

```text
GIVEN agent A is assigned CASE-001 in tenant X
WHEN A reads the status view of CASE-001
THEN result fields == {case_id, status, updated_at}
 AND no identity_document_ref or identity_ocr_text is loaded
 AND query is scoped to tenant X and current assignment

GIVEN agent A tries to request identity_ocr_text via dynamic fields
WHEN server resolves field projection
THEN field is not added to SELECT/response
 AND policy returns DENY for unsupported action/field

GIVEN GraphQL resolver returns only {id, status}
WHEN integration test observes database calls
THEN generated SQL must not fetch the full confidential entity

GIVEN source document is revoked
WHEN RAG retrieves chunks
THEN revoked chunks are not passed to the model
 AND cached responses do not bypass current authorization
```

Depending on ORM and database, verifying "was not loaded" may require repository/driver instrumentation or integration queries with test data; **never infer from small JSON that the source did not read sensitive columns**.

## 23. Rollout from Broad Queries to Minimal Projections

A migration process can proceed in phases:

1. **Inventory:** find endpoints/jobs/queries using `SELECT *`, broad entities, JSON blobs, or raw exports; attach data owners and processing activities.
2. **Necessity analysis:** which fields are genuinely used in outputs and business logic; are there rarely observed consumers, period-end batches, or processors?
3. **Classification and review:** labels, tenants, purposes, obligations, and derived/small-group risks.
4. **Define contracts:** create DTOs/views/field allowlists per action and audience.
5. **Design row filters and access controls:** do not switch to narrow columns while forgetting tenant/record/purpose filters.
6. **Versioned rollout:** add versioned repository queries/endpoints/reports and migrate consumers without breaking valid clients.
7. **Test generated SQL and outputs:** integration tests using synthetic data with canary sensitive fields, never real credentials.
8. **Observe:** compare field lists, transferred bytes, query performance, logs, and other query conditions.
9. **Retire broad paths:** remove `findAll`/raw entity responses, block unneeded exports, revoke excessive service/job grants.
10. **Handle historical data:** caches, events, reports, search indexes, backups, and processors per policy.
11. **Evidence and approval:** owners, recipients, purposes, query/projection versions, test results, and exceptions.
12. **Monitor drift:** new fields/schemas, serializers, GraphQL resolvers, or BI jobs must not open out-of-scope data.

There is no need to blindly delete every `SELECT *` across the entire organization in one sweep. Prioritize flows handling sensitive data and outputs with broad recipients; for administrative/recovery work genuinely requiring broad reads, set appropriate **purpose, permissions, approvals, time limits, and audits** rather than skipping reviews.

## 24. Sample Projection Governance Metadata

The YAML template below illustrates a **proposed contract requiring review**; it is not the standard configuration of a specific engine.

```yaml
projection_contract_id: CASE-STATUS-QUERY-V3
status: REVIEW_REQUIRED
owner_role: support-data-owner
processing_activity_id: ACT-RESOLVE-CASE
purpose_ref: CASE-STATUS-LOOKUP

source:
  asset_id: SUPPORT-CASES
  source_schema_version: 5
  classification_ref: SUPPORT-CLASSIFICATION-V2

access:
  subject_role_family: [assigned_support_agent]
  tenant_scope: match_authenticated_subject
  relationship: active_case_assignment
  action: read_case_status
  destination: approved_support_ui

query:
  fields:
    - case_id
    - status
    - updated_at
  prohibited_output_fields:
    - identity_document_ref
    - identity_ocr_text
    - raw_payment_details
  mandatory_predicates:
    - authorized_tenant
    - requested_case_id
    - active_assignment
  user_supplied_column_identifiers: forbidden
  raw_result_logging: forbidden
  raw_bind_logging: forbidden

derived_output:
  asset_type: transient_api_view
  cache_policy_ref: CASE-STATUS-CACHE-POLICY
  retention_policy_ref: CASE-STATUS-OUTPUT-RETENTION
  audit_policy_ref: ACCESS-AUDIT-RETENTION

review:
  reviewer_role: data-governance
  evidence_ref: null
  sql_contract_test_ref: null
  egress_contract_test_ref: null
```

`status: REVIEW_REQUIRED` and `evidence_ref: null` indicate **no final approval yet**. Only once policy is enforced and tested in practice does the system have evidence meeting the contract. Never directly alter the source asset's label simply because a query output has few fields.

## 25. Common Design Mistakes

1. **`SELECT *` then filtering on the frontend:** database/service still processed and potentially logged raw fields.
2. **Using projection instead of row-level authorization:** returns few columns, yet exposes another tenant's data.
3. **Trusting client-supplied fields/purpose:** clients open sensitive fields via query parameters or GraphQL selections.
4. **Querying DTOs while ORM loads full entities:** failing to inspect generated SQL and eager relationships.
5. **Assuming fields absent from SELECT are unprocessed:** `WHERE`/`JOIN`/`ORDER BY` still read and allow inference.
6. **Failing to control predicates on sensitive data:** repeated counts/filters infer personal values.
7. **Selecting an entire JSON blob when one subfield is needed:** one technical column still holds extensive sensitive data.
8. **Allowing nested GraphQL queries without field authz:** resolvers expose out-of-scope relations/profiles.
9. **Failing to control CSV/exports:** view permissions exploited to download raw data.
10. **Over-fetching in DataLoaders:** loading entire tables/tenants into RAM before slicing by ticket.
11. **Assuming projection always reduces physical I/O:** depends on database, indexes, and query plans.
12. **Unscoped caches:** user/tenant A's output served to B.
13. **Treating COUNT reports as anonymous:** small groups and differential queries still reveal individuals.
14. **Omitting lineage on materialized views/reports:** unknown impact when sources are edited or deleted.
15. **Labeling outputs PUBLIC because few columns remain:** one column can be a secret or direct identifier.
16. **Logging raw SQL parameters/results for debugging:** observability creates extra sensitive copies.
17. **Checking only API responses:** events, webhooks, BI, search, and RAG still emit raw entities.
18. **Using one DTO/entity for every purpose:** signup, support, export, and analytics require distinct fields.
19. **Not re-testing mappings after framework upgrades:** ORMs/resolvers/serializers can change fetch behavior.
20. **Ignoring processor/subprocessor permissions:** query is minimal in DB while payload sent to provider expands.
21. **Projections omitting required integrity fields:** accidentally dropping keys/versions causes corrupted joins or wrong decisions.
22. **Failing to manage versions and compatibility:** legacy clients/consumers break due to missing fields without migration.
23. **Using production test data:** test queries and SQL logs capture real PII/secrets.
24. **Confusing query removal with data deletion:** fields remain in sources, backups, caches, exports, and vendors.
25. **Skipping reviews for broad query requests:** special admin queries may need JIT/approval, not standing privileges.

## 26. Comprehensive Exercise: Minimizing Queries for a Support Platform

A company runs a sales support and account verification system. The `support_cases` table contains:

```text
case_id, tenant_id, assigned_agent_id, status, created_at, updated_at,
customer_email, customer_phone, shipping_address,
identity_document_ref, identity_ocr_text, payment_token_ref,
verification_status, internal_notes
```

Currently the system has these access paths:

- **A — Ticket list:** support staff receive `SELECT * FROM support_cases` and the frontend displays only `case_id`, `status`, `updated_at`.
- **B — Status API:** clients send arbitrary `tenant_id` and `fields`, and the backend concatenates field names into SQL.
- **C — Identity review:** specially authorized reviewers need to cross-check certain fields of one profile for a short time.
- **D — BI report:** the dashboard only needs weekly ticket counts, yet ETL copies every column into staging.
- **E — GraphQL:** clients query `status`, yet the resolver loads the full entity with OCR and contacts.
- **F — RAG:** indexing chunks tickets and OCR text, missing assignment metadata on some chunks.
- **G — Export/monitoring:** the export API returns raw entities; ORM debug logs record bind values including email and token references.
- **H — Backup/test:** production database snapshots and test datasets retain excess fields; there is an external OCR processor.

### Requirements

1. Design a **field–purpose matrix** for ticket list, status, identity review, BI, and RAG.
2. Write two SQL queries: **status view with row/tenant authorization** and **BI aggregate** using only needed fields; explain why they do not replace other policy checks.
3. Propose a Spring Data JPA DTO projection and how to verify the ORM does not fetch `identity_ocr_text`.
4. Design an API `fields` policy and GraphQL resolver controls, including nested fields.
5. Explain why `SELECT case_id WHERE identity_ocr_text LIKE ...` can still disclose information without returning OCR text.
6. Design handling for RAG chunks lacking ACLs, pre-prompt authorization checks, and scoped caching.
7. Provide three positive tests, six negative tests, and two historical-data/restore tests.
8. Write a YAML projection contract including owner, purpose, field list, predicates, recipient, retention, and evidence.
9. Describe a non-breaking migration from `SELECT *` for valid clients, plus a remediation plan for logs/BI/exports already holding historical data.

### Reference Guidance

| Flow | Minimal projection or output | Additional controls |
| --- | --- | --- |
| **A — Ticket list** | `case_id`, `status`, `updated_at` | Row filter by tenant/assignment; do not fetch broad entities |
| **B — Status API** | Fixed server-approved view | Untrusted `tenant_id`/`fields`; bind values; never concatenate raw identifiers |
| **C — Identity review** | Only fields needed to verify the active case | JIT privileges, dedicated action, purpose, labels, audit |
| **D — BI** | Weekly/group counts for approved dimensions | Do not transfer raw identities; review small groups and inference filters |
| **E — GraphQL** | Authorized fields per selection | Field/resolver authz and true query projection |
| **F — RAG** | Chunks matching source, ACL, tenant, purpose | Block un-metadated index entries; check before prompt |
| **G — Export/logs** | Contract-compliant exports; metadata logs | Separate export permission; SQL parameter/result sanitizers |
| **H — Backup/test** | Synthetic tests where appropriate; obligation-based backups | Retention, restore reconciliation, and restricted access |

**Positive tests:** assigned agent sees exact three fields; approved identity reviewer sees exact fields/case; BI receives reviewed aggregate metrics.

**Negative tests:** tenant A agent views ticket B; requests `fields=identityOcrText`; GraphQL nested query fetches out-of-scope contact; ORM SQL still fetches OCR text; RAG returns chunk missing ACL; export API emits raw under masked-only role; logs print tokens/emails; query filters on out-of-scope sensitive fields.

**Historical/restore tests:** raw data in old staging/reports is inventoried and handled per retention; restored snapshots do not reopen prohibited fields in APIs, search, or exports.

### Self-Check Questions

- Is `SELECT id, status` sufficient protection without a tenant filter?
- Does an API returning few JSON fields prove the database did not load sensitive fields?
- Can a column appearing only in `WHERE` leak information?
- Is a GraphQL selection set automatically field-level authorization?
- Does a BI projection automatically make aggregate results anonymous?
- Does stopping `SELECT` on a column mean the column and all its copies are deleted?

All six answers are **no**. You must verify **right principal, right asset, right fields, right computation, right purpose, right recipient**, and all derived copies.

## Key Takeaway

**Query projection is the technique of retrieving only the columns/fields or expressions required for an approved processing activity**, instead of loading everything and stripping it at the end of the flow. Projection must pair with **row/tenant authorization, field-level policies, purpose limitation, masking/aggregation where appropriate, output contracts, and generated-query testing**. Returning few fields in results does not rule out inference via `WHERE`, `JOIN`, or `COUNT`, nor does it delete data from logs, caches, BI, backups, processors, and AI/RAG. From databases to every egress point, the goal is always processing **enough data to complete the task accurately, and no extra unnecessary data**.
