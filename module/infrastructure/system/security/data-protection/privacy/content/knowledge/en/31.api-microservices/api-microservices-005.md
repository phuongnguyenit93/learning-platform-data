# Protecting Filter and Search Against Inference

## 1. Objectives and Context

In APIs and microservices, **filter** (filtering by attributes) and **search** (searching by keywords, indexes, or criteria) help users quickly locate needed records. However, an API returning only identifiers, result counts, filter group names, or "not found" messages can still disclose information about other people. An observer does not necessarily need to read a record's contents: merely knowing a record **exists**, which group it belongs to, whether it carries a sensitive tag, or when it changed can violate privacy.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, protecting search/filter connects to the entire personal data lifecycle: **purpose limitation and minimal collection**, transparency, data subject rights, **Privacy by Design**, restricting sharing across services/third parties, retention and deletion, and privacy impact assessments. The focus here is preventing a legitimate lookup feature from being abused as an **inference channel**.

After this lesson, learners will be able to:

1. Identify information leaks through result counts, ordering, suggestions, facets, errors, response times, and overlapping queries.
2. Distinguish **record read permission**, **permission to filter/search on a field**, and **permission to view statistics derived from that field**.
3. Enforce user- and tenant-level data access boundaries before filtering, aggregating, ranking, and paginating.
4. Design search APIs with field allowlists, quotas, and minimal responses; handle caches, search indexes, exports, and logs.
5. Test inference scenarios using controlled test data and record evidence to improve the system.

## 2. What Is Inference via Filter/Search?

**Information inference** occurs when someone lacking direct access to data still deduces an individual's attributes, presence, or relationships from system outputs. The output may be a matching result, a number, an error, or differences across queries.

### 2.1. Minimal Example: An API Returns No Profiles Yet Confirms Something Sensitive

Suppose a health survey app has a statistics endpoint using **synthetic** data:

~~~http
GET /api/v1/participants?district=K2&diagnosis=X&limit=0
~~~

The response contains only:

~~~json
{
  "items": [],
  "total": 1
}
~~~

If the caller knows only one person joined the survey in **K2** and the endpoint allows filtering by diagnosis **X**, then the number 1 can reveal that person's medical information. Omitting the profile list, masking names, or setting **limit = 0** does not stop leakage via **total**. This illustrates the risk, **not a guide to querying real systems**.

Even without sensitive filters, filtering by combinations of date, region, rare occupation, or usage behavior can isolate one person. An API that restricts content viewing yet lets users ask "does that person belong to this set?" remains an **existence/membership oracle**.

### 2.2. Three Commonly Confused Permission Levels

| Level | Example | Verification Question |
| --- | --- | --- |
| **Record view permission** | Staff view only support tickets of customers assigned to their group | Is this row permitted to appear within this person's lookup scope? |
| **Field filter/search permission** | User may view tickets but cannot filter by diagnosis, income, or privacy risk flag | Does the value of a hidden field alter the results, errors, or ordering returned to the user? |
| **Aggregate result permission** | Reports return group counts, distributions, and facets | Can personal attributes be inferred from small groups, overlapping queries, or repeated releases? |

**Permission to view records does not automatically mean permission to search by all attributes**; **permission to view counts does not mean permission to view counts for all filter combinations**. Policies must be defined at each level.

## 3. Common Leak Channels

| Channel | Example Manifestation | Data That Can Be Inferred |
| --- | --- | --- |
| **Presence/absence of results** | Empty result differs from one returned row | Whether a person or transaction matching criteria exists. |
| **Total count** | Returns total = 0/1 even when list is hidden | Presence of a record or attribute of a very small group. |
| **Facets / aggregations** | Breakdown by condition, financial status, or location | Sensitive attributes in narrow groups; difference between group and whole. |
| **Autocomplete / suggestions** | Suggests names, emails, record codes, rare keywords | Identifiers, confidential document titles, or values only in unauthorized data. |
| **Sorting / ranking / score** | Ordering shifts when sorting by a hidden attribute | Greater/lesser relationship or relative value of a sensitive field. |
| **Pagination / cursor** | Total pages, has_more, offset, result position | Dataset size and changes over time. |
| **Errors and status codes** | 403 for real ID, 404 for non-existent ID | Existence of a forbidden resource. |
| **Response timing** | Queries matching sensitive data show consistently distinct latency | Can form a side channel, especially when differences are repeatable. |
| **Caches and indexes** | Suggestions or counts from another tenant; revoked documents still appear | Data crossing tenant boundaries or data with changed permissions. |
| **Data exports / search logs** | CSVs, analytics, and audit logs retain filters containing emails or secrets | Sensitive data outside the main response, causing secondary leaks. |

A field hidden from JSON responses yet still used for **filtering, sorting, faceting, or ranking** can leak information. Inspect every computation affecting outputs, not merely whether the field is directly returned.

## 4. Inference Attack Patterns to Model

### 4.1. Membership and Existence Oracles

An API responds differently between **does not exist**, **exists but denied**, and **exists and viewable**. Without a business need, unauthorized users should not be able to determine whether a private resource exists solely from status codes or detailed messages. External responses for out-of-scope resources can be made uniform while still logging denial reasons to a protected audit channel.

Note: uniform messages **do not replace** data authorization checks; if counts, processing times, or caches still differ, the leak channel remains.

### 4.2. Differencing: Subtracting Adjacent Queries

Suppose a synthetic report on an employee group yields two results:

- Query A: people in a statistical cohort = **8**.
- Query B: same cohort, **excluding one known individual** = **7**.

If a sensitive field is added to the criteria, viewers can compare nearly identical totals to deduce the excluded or added person's attribute. Returning only counts greater than 1 does not eliminate this risk, because **the difference of two totals** can correspond to a single individual.

This is why minimum group thresholds **k** or small-cell suppression can help yet are **insufficient when arbitrary, overlapping, or repeated queries are allowed**. You must govern **query sets, permission scopes, and statistical mechanisms**, not merely check each response in isolation.

### 4.3. Facets, Filtering on Hidden Fields, and Attribute Inference

An agent has permission to view general support tickets but not the customer's **risk_flag** field. If the API allows filtering by risk_flag, whether a ticket disappears when toggling the condition reveals the flag's value. Even without direct filters, faceting or sorting by **risk_flag** can still leak it.

Hence **per-operation permissions** are required: read field, filter field, sort field, aggregate field, export field. Many systems enforce permissions only at JSON serialization, which is too late.

### 4.4. Enumeration and Autocomplete

Autocomplete can expose full names, emails, document titles, or sensitive values a user lacks permission to read. Very short query strings, wildcards, or unbounded pagination amplify enumeration risk. Minimum query lengths and rate limits reduce abuse scale, but **cannot replace filtering suggestions by permissions**.

### 4.5. Cross-Release and Cross-Service Linkage

Today a search returns 0 results and tomorrow it returns 1, revealing a new event; a cached result from an earlier query may persist after permissions are revoked; two microservices may enforce different policies for the same object. Combining result sets, filters, and timing increases risk even when each individual request is valid.

## 5. Design Principle: Data Authorization First, Filter/Search Second

~~~mermaid
flowchart TD
    A[Client sends search criteria] --> B[Authenticate and obtain trusted context]
    B --> C[Build permitted data scope]
    C --> D[Check permissions on filter/search fields and operators]
    D --> E[Query within permission-restricted dataset]
    E --> F[Rank, facet, count, paginate per policy]
    F --> G[Minimize response data and control cache]
    G --> H[Return response and log safely]
~~~

**Order matters:** do not fetch all data, compute totals, or generate suggestions first and hide forbidden rows only at the final step. Search, scoring, faceting, and pagination must run over **the actually authorized dataset** or follow an approved statistical disclosure policy.

### 5.1. Server-Derived Scope, Never Trust Client-Declared Tenant or Owner

In multi-tenant applications, the server determines the tenant from authenticated and authorized identity. Never treat query parameters **tenant_id**, **owner_id**, **role**, or self-supplied headers as proof of access rights.

For example, if someone may only view tickets assigned to them within their tenant, every query must simultaneously bind **valid tenant** and **assigned_to = caller** (except verified broader roles). This predicate must take effect before computing totals or suggestions.

PostgreSQL Row-Level Security (RLS) can serve as an extra defense layer, provided you control how trusted identity enters query sessions, RLS bypass privileges, connection pooling, and permission testing. Do not rely on RLS alone if the application also uses an external search index.

### 5.2. Policies for Fields and Operators

| Field Group | Read | Filter/Search | Sort/Facet | Decision Example |
| --- | --- | --- | --- | --- |
| Authorized task status, creation date | By role | May allow | May allow | Supports approved workflows. |
| Name/email in private profiles | Restricted | Separately restricted | Usually restricted | Support can look up assigned cases, not search organization-wide. |
| Diagnosis, salary, risk_flag | Highly restricted | Not by default | Not by default | Do not indirectly filter by attributes forbidden to read. |
| Tokens, passwords, credentials | Never return | Forbidden | Forbidden | Do not index secrets for search. |
| Dynamically generated metadata fields | Per definition and review | Explicit allowlist only | Do not auto-enable | Prevent filter expansion when new columns are added. |

**Allowlists** should specify individual fields, operators, and data types. For example, allow only **status in fixed set**, **created_after as valid date**, and **sort_by from approved list**; reject arbitrary filters into JSON paths, nested properties, or engine query operators.

### 5.3. Limit and Return Minimal Necessary Metadata

Prefer responses with **items** and an appropriate next-page cursor, avoiding default returns of **total**, **total_pages**, **facets**, **distinct values**, or detailed scores. Hiding total closes only one channel; **has_more**, ordering, errors, and item counts can still leak information and must also be assessed.

If statistics are needed, define **who may view which statistics**, which cohort scope, what granularity, and whether continuous querying is allowed. Do not treat small-group thresholds, rounding, or response delays as complete guarantees.

## 6. Example: Permission-Bounded Support Ticket Filter API

The Python snippet below illustrates constructing a SQL query in a backend. Sample data sits in **support_tickets** with columns: ticket_id, tenant_id, assigned_user_id, status, created_at, and normalized_title. Regular agents view only their own tickets in the tenant; managers view tenant tickets once manager permissions are verified.

~~~python
from dataclasses import dataclass
import sqlite3

ALLOWED_STATUS = {"open", "pending", "closed"}
ALLOWED_SORT = {
    "newest": "created_at DESC, ticket_id DESC",
    "oldest": "created_at ASC, ticket_id ASC",
}


@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str
    can_view_tenant_tickets: bool  # Computed from server-verified permissions.


def search_tickets(
    connection: sqlite3.Connection,
    principal: Principal,
    *,
    status: str | None = None,
    keyword: str | None = None,
    sort: str = "newest",
    limit: int = 20,
) -> list[tuple]:
    if not principal.user_id or not principal.tenant_id:
        raise ValueError("Missing authentication context")
    if status is not None and status not in ALLOWED_STATUS:
        raise ValueError("Invalid status")
    if sort not in ALLOWED_SORT:
        raise ValueError("Invalid sort order")
    if type(limit) is not int or not 1 <= limit <= 50:
        raise ValueError("Invalid page limit")
    if keyword is not None:
        keyword = keyword.strip()
        if not 3 <= len(keyword) <= 80:
            raise ValueError("Invalid keyword")

    # Tenant comes from trusted principal, not from query parameters.
    sql = (
        "SELECT ticket_id, status, created_at "
        "FROM support_tickets WHERE tenant_id = ?"
    )
    values: list[object] = [principal.tenant_id]

    # Row-level authorization before applying filters/search.
    if not principal.can_view_tenant_tickets:
        sql += " AND assigned_user_id = ?"
        values.append(principal.user_id)

    if status is not None:
        sql += " AND status = ?"
        values.append(status)

    if keyword is not None:
        # Search normalized_title only when policy permits this role.
        # Depending on product, titles may need review to avoid PII.
        sql += " AND normalized_title LIKE ?"
        values.append("%" + keyword + "%")

    # ORDER BY comes from server constants, never concatenated arbitrary input.
    sql += " ORDER BY " + ALLOWED_SORT[sort] + " LIMIT ?"
    values.append(limit)
    return connection.execute(sql, values).fetchall()
~~~

**Understanding the example's scope:**

- The code illustrates **tenant binding, row limits, filter allowlists, parameterized SQL, and minimal returned fields**. Fields used for filtering and searching must be policy-permitted; if titles contain PII, sanitize or forbid searching that field.
- **can_view_tenant_tickets** must be determined by a trusted authorization mechanism, **never** read from client-declared bodies or queries. If permissions depend on group, department, status, or specialized cases, add corresponding constraints.
- **LIKE** treats `%` and `_` as wildcards; depending on requirements, escape wildcards or use controlled full-text search. This code does not implement rate limits, cursors, statistical controls, auditing, or search index synchronization.
- It omits **COUNT(*)** or facets because the endpoint only needs the authorized ticket list. If the product requires totals, design permissions and inference protections separately.
- Do not copy this SQLite prototype into production without handling authentication, real queries, safe pagination, input sanitization, and system testing.

### 6.1. Why Can Permissions Not Be "Filtered at the Final Step"?

Anti-pattern of wrong processing order:

~~~text
1. Search the organization's entire index using sensitive criteria.
2. Compute total, facets, and top_score across all matched records.
3. Then strip forbidden items from response.items only.
4. Return total and facets unchanged.
~~~

The user does not see forbidden items, yet **total, facets, and scores were influenced by those items**. The right approach restricts the authorized document set right inside the engine query before computing any secondary outputs. When business logic allows aggregates without row-level data, enforce a **dedicated statistical output policy** rather than arbitrarily reusing list-item permissions.

### 6.2. Using Elasticsearch, OpenSearch, or External Search Engines

Queries must inject **mandatory server-generated filters** by tenant and document ACL. These filters apply uniformly to hits, suggestions, aggregations, highlighting, and vector/hybrid search; verify whether engine features generate suggestions or collect term dictionaries independently of the hits filter.

Never let clients submit raw engine DSL with arbitrary fields. Consider splitting indexes where needed to reduce data exposure, yet still enforce ACLs on read paths. When documents change owners, lose permissions, or receive deletion requests, **indexes, search replicas, autocomplete, and caches** must be updated/revoked properly. Updating permissions only in the primary database is insufficient if the index still serves stale content.

## 7. Protecting Secondary Search Features

### 7.1. Totals, Facets, and Statistics

Permission to view an aggregate report does not automatically allow arbitrary granular filter combinations. Mitigations to evaluate case by case:

- Use **predefined statistics** instead of letting users combine arbitrary predicates.
- Suppress results for overly small groups while considering **adjacent or overlapping queries** that permit differencing.
- Coarsen granularity for time, location, age brackets, and restrict combining sensitive attributes.
- Limit queries by user, tenant, purpose, time window width, and access scope.
- When mathematical statistical guarantees are needed, consider properly designed **differential privacy** with defined privacy units, noise mechanisms, and managed privacy budgets; do not label arbitrary rounding or noise as differential privacy.

**K-anonymity, small-cell suppression, and rounding are insufficient for all query sets**, especially when multiple outputs can be compared. Rate limiting likewise cannot stop a single query from causing a serious leak.

### 7.2. Autocomplete, Suggestions, and Fuzzy Search

Suggestions must run over authorized documents or dictionaries. Never build a system-wide dictionary of full names, emails, or confidential document titles accessible across tenants. Control keyword length, suggestion counts, and wildcard queries. For highly sensitive data, disable suggestions on that field or use only approved public catalogs.

Fuzzy search, semantic search, and embeddings also need protection: similarity scores, snippets, highlights, or citations from forbidden documents can leak information if the pipeline does not filter by permissions at the retrieval layer. Never use a language model to summarize or paraphrase documents the caller lacks permission to access.

### 7.3. Pagination and Cursors

**Offset**, **total_pages**, and **has_more** can reveal dataset size or churn. Page cursors should be tamper-resistant, time-limited, and bound to **user/tenant context, filters, and valid sort orders** where needed; never treat a cursor as a pass to skip authorization on the next request. Even with cursors, every page must enforce active read policies.

If a cursor encodes sensitive IDs/sort keys, sign or protect its contents appropriately; plain base64 encoding does not secure values. Returning to a cursor after permission revocation must obey the updated policy.

### 7.4. Errors and Timing Differences

For resources whose existence must stay hidden, unify response codes and messages for out-of-scope cases. While every endpoint does not strictly require identical latency, assess whether consistent timing differences create a material side channel, particularly with guessable IDs or small-set queries.

Avoid detailed messages like "Record ID is valid but belongs to another tenant" on client channels. Diagnostic details belong in protected audit logs with limited retention.

### 7.5. Caches and CDNs

Personalized or tenant-scoped search results must not be shared under URL-only cache keys when responses depend on caller permissions. Choose `private`/`no-store` properly, or use caches keyed with policy context and explicit invalidation rules. Audit caching at gateways, reverse proxies, search services, CDNs, and clients.

When permissions change or records are deleted, invalidate stale results and suggestions. A **cache hit** must never bypass authorization checks for sensitive data.

## 8. Microservices Environment: Avoiding Policy Drift

Suppose the **patients** service enforces permissions strictly on profile reads, yet **analytics** allows clinic-wide faceting across the whole repository, or **search** retains documents whose access was revoked at the source. Observers can then bypass controls via the secondary service.

### 8.1. Boundaries to Keep Synchronized

| Component | Risk if Inconsistent | Primary Control |
| --- | --- | --- |
| API gateway | Checks login only, not data permissions | Edge authentication; object authorization at the responsible service. |
| Search service | Index holds cross-tenant data or stale ACLs | Scope enforced from trusted context, document filtering before scoring/aggregation. |
| Analytics service | Accepts arbitrary statistical queries over wider data than permitted | Statistical permission policies, coarsened granularity, differencing controls. |
| Autocomplete service | Returns dictionary built from entire data store | Public suggestion source or permission-verified dataset. |
| Export service | Exports more columns/rows than UI list | Independent authorization and allowlists; never rely on frontend masking. |
| Cache/queue | Tenant A data served to Tenant B; revoked rights linger | Policy-keyed caching, TTL/invalidation checks, permission-event handling. |
| Logs/APM | Records raw search terms, emails, tokens, sensitive filters | Minimize log data, redact at source, protect audit logs and retention. |

### 8.2. Do Not Treat Service-to-Service Authentication as Sufficient

A service authorized to connect to a search index must still not run arbitrary queries for any user. Propagate **verified caller identity and permissions** across internal boundaries via trusted mechanisms, purpose limits, and scoped service accounts. Enforce authorization at the resource-owning service; never blindly trust headers callers send to public APIs.

Background jobs, scheduled reports, or event consumers need **dedicated service principals and access scopes**, rather than borrowing a global admin account by default. Revoking a user's permissions must take effect consistently across related services.

## 9. Testing Inference Scenarios With Synthetic Data

Never test by intentionally enumerating real profiles or probing sensitive attributes in production. Prepare synthetic fixtures or an authorized test environment containing at least:

- **Tenant A** and **Tenant B** with distinct data.
- **User A1** viewing only own records, **A-manager** with group permissions, **B1** in another tenant.
- A record with a protected attribute nobody outside an authorized role may learn.
- A small-group case, an overlapping-query pair, and a recently revoked document.

### 9.1. Minimal Verification Matrix

| Check | Synthetic Condition | Expectation |
| --- | --- | --- |
| Tenant boundary | B1 queries an ID, filter, or keyword existing only in Tenant A | Receives no documents, counts, facets, or suggestions disclosing A. |
| User boundary | A1 queries a ticket viewable only by A-manager | Receives no items or existence signals exceeding policy. |
| Forbidden field | A1 attempts filter/sort/facet on sensitive flag | Rejected per policy; no distinct responses leaking value. |
| Totals and small groups | Analyst views report containing a 1-person synthetic group | Does not expose individual via total/facet under reporting policy. |
| Overlapping queries | Two valid reports can be differenced to isolate one person | Statistical policy addresses combined-query risk. |
| Autocomplete | Synthetic keyword exists only in a forbidden document | Suggests no content, names, or IDs from that document. |
| Sorting and pagination | Alter sort/cursor to reach forbidden records | Every page respects permissions; unaffected by out-of-scope records. |
| Permission revocation | View access removed after index/cache populated | Search, facets, suggestions, caches no longer return stale data. |
| Export | Viewer role downloads data or reports | Export stays within permitted scope and columns. |
| Logs | Search includes synthetic identifier test value | Logs retain no unnecessary search terms/PII; audits are purposeful and bounded. |

### 9.2. Recording Metrics Without Exposing Real Data

Collect **pass/fail per test case**, permission level, route, output type, and violation counts. When sensitive data appears in logs or responses, redact evidence and store it under access control. Record build version, timestamp, synthetic principal, expected policy, and actual result for re-testing after fixes.

Negative tests show no leak was found in tested cases; **they do not prove zero inference channels exist**. Changes to filters, index mappings, permissions, search engines, or sharing scopes can open new channels.

## 10. API Design and Review Checklist

Before deploying a filter/search feature involving personal data to production, verify:

- [ ] Search purpose is clear; do users truly need counts, facets, scores, or per-attribute search?
- [ ] Caller context, tenant, and permissions derive from trusted auth, not self-declared params?
- [ ] Record permissions are enforced **before** searching, ranking, aggregating, and paginating?
- [ ] Per-role allowlists exist for fields, operators, filter predicates, query lengths, sorts, and exports?
- [ ] Fields forbidden to read are also blocked from **filtering, sorting, faceting, highlighting, and suggestions**?
- [ ] Every query has reasonable cost, result-count, and rate limits, plus abuse controls?
- [ ] Aggregate reports account for small groups, overlapping queries, differencing, and repeated releases?
- [ ] Search indexes, vector stores, autocomplete, and auxiliary services stay synced with source permissions and data?
- [ ] Caches/cursors bind policy context; permission changes invalidate stale data?
- [ ] Errors, total pages, has_more, and latency cannot be exploited as unauthorized signals?
- [ ] Search terms, PII-bearing filters, or secrets are kept out of logs, tracing, analytics, and third-party tools?
- [ ] Data subject rights workflows, retention, and deletion apply to indexes, caches, copies, and related logs?
- [ ] Tested with at least two tenants, multiple roles, a synthetic sensitive record, and revocation scenarios?
- [ ] Privacy impact assessment decisions made where scale, sensitivity, or processing types require under applicable rules?

## 11. Case Exercises

### Case A — Hiding Results While Keeping Total

An API returns only the three most recent authorized tickets. Although the caller cannot view records from other groups, **total** is still computed across all keyword-matching records before applying permissions.

**Question:** Is there a leak? Where should total be calculated?

**Hint:** Yes, it can leak the existence and size of unauthorized groups. If total is needed and allowed, compute it strictly over the permission-bounded set. For separate statistical reports, design an appropriate disclosure policy instead of global totals.

### Case B — Search Does Not Return Salary Field

Users view an employee list without seeing salaries. Yet the API permits filtering by **salary_above** and returns matching employees.

**Question:** Is hiding salary from JSON enough?

**Hint:** No. Filtering by salary exposes ordering/threshold comparisons even without the salary field in the response. Control **filter/sort permission on salary** independently of row viewing and field return.

### Case C — Autocomplete Index Across Entire Repository

The autocomplete index mixes public and internal document titles across tenants, while main search results enforce strict tenant checks.

**Question:** Where is the flaw?

**Hint:** Suggestions are a separate output; suggestion dictionaries must never contain or expose data from unauthorized documents. Filter at the suggestion source, partition data, or use only appropriate public dictionaries.

### Case D — Cache After Permission Revocation

A user had permission to read a ticket at 09:00. Permission was revoked at 09:10, yet cached search results still returned that ticket at 09:15.

**Question:** What principles must the cache satisfy?

**Hint:** Caches must bind user/permission scope and support invalidation or re-authorization when serving sensitive data. Short TTLs do not replace permission checks when immediate revocation is required.

## 12. Self-Check Questions

1. Why can an API returning no **items** yet returning **total = 1** still leak information?
2. If a user can view a list, are they automatically allowed to filter or sort by sensitive fields on those rows?
3. Why is blocking small groups in individual responses insufficient when overlapping statistical queries are permitted?
4. With an external search index separate from the primary database, when must document permissions be applied?
5. Which copies beyond the main search API must be checked after revoking permissions or deleting a record?

**Answer hints:** (1) Counts can confirm an individual's presence or attribute. (2) No; filter/sort/aggregate permissions are distinct controls. (3) Differencing or intersecting multiple totals can isolate an individual. (4) Before returning hits, suggestions, scores, facets, and counts, while updating the index on permission changes. (5) Caches, autocomplete, vector/search indexes, exports, analytics, snapshots, and related logs per applicable rules.

## 13. Takeaways

**Filter and search can disclose data without directly returning personal profiles.** Counts, ordering, suggestions, statistics, response times, and changes across queries can all become inference channels. Therefore, privacy protection must be enforced at the query layer and across all auxiliary services—not merely in the UI or by stripping JSON fields.

A **Privacy by Design** architecture defines purpose, sets authorized data scopes from trusted context, separately governs filter/search/sort/aggregate permissions per field, minimizes returned metadata, protects search indexes/caches/exports/logs, manages permissions and retention across the lifecycle, and tests inference scenarios with synthetic data before and after system changes.
