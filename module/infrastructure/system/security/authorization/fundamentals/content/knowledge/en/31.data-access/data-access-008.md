# Search result authorization: enforcing permissions on search results

## 1. Problem and objectives

In a multi-user application, a search box may query a shared data store, yet each person may see only a specific subset of resources. **Search result authorization** ensures that every piece of information produced by a search query obeys the subject's permissions at request time. This includes the result list, titles, snippets, counts, filters, suggestions, and links to resources.

For example, a document management system has two tenants, `Acme` and `Beta`. Within `Acme`, a document may be owner-only, shared with a specific user, or visible to tenant members. When employee `An` searches for `pricing plan`, the system must return only the documents `An` is allowed to read, even though the search engine has indexed `Beta`'s documents and colleagues' private documents.

After this lesson, learners will be able to:

- Distinguish authentication, permission to run a search operation, and permission to read **each individual result** (authorization).
- Express authorization decisions using **subject – action – resource – context**; combine roles (RBAC), attributes (ABAC), object-level permissions (ACL), and tenant boundaries.
- Place permission filters on the server, curb leaks from secondary outputs, and know when a final permission check is needed.
- Handle data in search indexes, caches, pagination, permission revocation, and unauthorized-access testing.

## 2. Why does search need dedicated authorization?

A direct access flow is typically `GET /documents/{id}`: the server fetches the document and checks `read` permission before returning data. Search is more complex because the server does not know upfront which results will match the query; the search engine may rank or compute statistics across thousands of documents.

Two independent questions must be answered:

1. **May the subject use search within this scope?** For example, the account is authenticated, an active member of the tenant, and allowed to search documents.
2. **May each matching document be disclosed to the subject?** For example, someone else's private document must remain hidden even when the user can open the search page.

Hiding the search button in the UI or checking permissions on the detail page **does not protect** the endpoint returning the search list. A restricted document can still leak its title, excerpt, or mere existence right inside the search API.

### Defining the authorization decision

A decision for a single result can be expressed as:

```text
allow = authorize(subject, action, resource, context)

subject  = user_id, tenant_membership, role, group, clearance
action   = search or read/search_preview
resource = document_id, tenant_id, owner_id, ACL, classification
context  = active tenant, account status, timestamp, policy version
```

A search hit may be displayed only when policy permits disclosing the returned fields. If `read` permits viewing content while `search_preview` is restricted, the server must enforce the exact permission required by product policy. A safe default is returning only fields allowed by `read`; permission to view search results does not automatically grant permission to download files or edit/delete documents.

## 3. Common leak surfaces

| Surface | Example leak | Defense |
| --- | --- | --- |
| `hits` list | Title of a private contract appears in results | Filter permissions before returning any field |
| Snippets, highlights | Excerpt exposes salary, API key, or customer name | Generate/return excerpts only for permitted results; enforce per-field permissions |
| `total`, `hasNext` | User learns there are 12 disciplinary files despite not reading them | Compute over the authorized document set |
| Facets and charts | Filter `Legal (7)` reveals hidden record categories | Compute facets/aggregations within the same permission scope |
| Autocomplete, suggest, spellcheck | Suggests secret project names from global index | Authorize suggestion sources too; never use a global secret dictionary |
| Sorting, ranking, pagination | Hidden documents alter ranking, page counts, or `nextCursor` | Score, sort, and paginate over the permission-filtered set |
| Caches and search indexes | Results cached from an admin appear to a viewer | Isolate caches by permission scope; check permissions before returning |
| Logs, telemetry, errors | Logs capture sensitive queries; errors include forbidden doc IDs/titles | Minimize sensitive data; safe log and error formatting |
| Exports, related APIs | CSV or `suggest` API returns more documents than the UI screen | Reuse the same policy across all retrieval paths |

**Principle:** empty results, zero counts, empty facets, and error messages must be determined strictly from the set of documents the user is permitted to know about. Do not expose per-hit `403` errors for hidden documents in a search response; unauthorized documents should simply not appear.

## 4. Server-side enforcement architecture

```mermaid
flowchart TD
    A[Client sends query] --> B[API authenticates subject and tenant]
    B --> C{Allowed to search?}
    C -- No --> D[401 or 403]
    C -- Yes --> E[Policy engine builds permitted scope]
    E --> F[Search index searches within permitted scope]
    F --> G[Check result and sensitive-field permissions]
    G --> H[Safe hits, facets, total, cursor]
    H --> I[Response]
```

Typical components:

- **PEP (Policy Enforcement Point):** the search endpoint or retrieval layer that actually gates data. The PEP must run on the server, even when clients call the API directly.
- **PDP (Policy Decision Point):** business code or policy service making decisions from identity, roles, groups, ACLs, resource attributes, and context.
- **PIP (Policy Information Point):** source of trusted facts such as membership, data classification, and sharing grants.
- **Search backend:** PostgreSQL full-text search, Elasticsearch/OpenSearch, Solr, vector search services, etc.; this engine enforces scope only when the application configures and controls it.

Two defense layers play distinct roles:

1. **Pre-query filtering (security trimming / pre-filter):** push tenant, document state, ACL, and ABAC conditions into the query so the engine only searches, scores, and aggregates over the permitted set. This is preferred to keep `total`, facets, and pagination accurate while avoiding scanning irrelevant documents.
2. **Pre-response verification (post-check):** verify candidates against live authorization data or the PDP, especially when index ACL updates may lag. Results no longer permitted must be dropped. Post-checking only `top N` after the search engine already computed totals, facets, or cursors globally **is insufficient** to protect those fields or ensure full pages.

If the search backend cannot express the full policy (such as nested group relations or dynamic attributes), use a conservative query scope returning eligible candidates, run post-checks, and recalculate statistics/pagination accurately. When safe counts or facets cannot be guaranteed, omit them rather than returning global figures.

## 5. Permission model: RBAC + ABAC + ACL + tenant

Suppose the application stores these attributes:

| Entity | Relevant fields |
| --- | --- |
| `Document` | `id`, `tenant_id`, `owner_id`, `visibility`, `required_clearance`, `deleted_at`, `title`, `body` |
| `TenantMembership` | `tenant_id`, `user_id`, `status`, `role`, `clearance` |
| `DocumentGrant` | `tenant_id`, `document_id`, `grantee_user_id`, `permission`, `revoked_at` |

Sample policy to read document `d`:

```text
canRead(u, d, tenant) =
    authenticated(u)
    AND activeMember(u, tenant)
    AND d.tenant_id == tenant
    AND d.deleted_at IS NULL
    AND roleAllows(u.role, "document.read")
    AND u.clearance >= d.required_clearance
    AND (
        d.owner_id == u.id
        OR d.visibility == "TENANT"
        OR explicitGrant(u.id, d.id, "read")
    )
```

In this example, `visibility = TENANT` only permits valid members of **the same tenant** who pass role and clearance checks; it never means system-wide public. `DocumentGrant` only adds read permission within the same tenant; it does not override clearance requirements. `roleAllows` is RBAC, `required_clearance` and membership status are ABAC, and `DocumentGrant` is an object-level ACL.

Other products may include explicit `deny` rules, project groups, share expirations, row/column permissions, or sensitive fields. Define precedence (e.g., `deny` overrides `allow`), inheritance, and administrative exceptions in **one unified policy**. Never assume an `admin` role may cross tenants or bypass data classification; any privileged workflow needs its own policy, audit, and scope.

### Illustrative decisions

| Subject and document | Outcome | Reason |
| --- | --- | --- |
| An is an Acme member, clearance 2; Acme `TENANT` doc requires 1 | Allow | Right tenant, valid role, sufficient clearance |
| An belongs to Acme; Bình's private doc in Acme, no grant | Deny | Not owner, not shared, not tenant-visible |
| Bình shares private doc with An via `read` grant; doc requires clearance 2 | Allow | Valid grant and common conditions hold |
| An has a grant, yet doc requires clearance 3 | Deny | Fails ABAC condition |
| An sends a Beta doc ID or tampers with `tenant_id` in request | Deny | Wrong tenant; client input does not set scope |
| An's Acme membership is deactivated | Deny | No longer has active membership |

## 6. PostgreSQL query example: permission filtering before ranking

Suppose the application stores `search_vector` on `documents` for full-text search; indexed fields should contain only content the backend is authorized to process and must be protected like the original content. The API has authenticated `actor_id`, verified active tenant membership, and capped result limits on the server. All SQL parameters use prepared statements; `tenant_id`, `role`, and `clearance` are never taken from user claims.

```sql
WITH eligible AS (
    SELECT d.id, d.title, d.category, d.search_vector
    FROM documents AS d
    JOIN tenant_memberships AS m
      ON m.tenant_id = d.tenant_id
     AND m.user_id = :actor_id
     AND m.status = 'ACTIVE'
    WHERE d.tenant_id = :tenant_id
      AND d.deleted_at IS NULL
      AND m.role IN ('VIEWER', 'EDITOR', 'ADMIN')
      AND m.clearance >= d.required_clearance
      AND (
          d.owner_id = :actor_id
          OR d.visibility = 'TENANT'
          OR EXISTS (
              SELECT 1
              FROM document_grants AS g
              WHERE g.tenant_id = d.tenant_id
                AND g.document_id = d.id
                AND g.grantee_user_id = :actor_id
                AND g.permission = 'read'
                AND g.revoked_at IS NULL
          )
      )
), hits AS (
    SELECT id, title, category,
           ts_rank(search_vector, plainto_tsquery('simple', :q)) AS score
    FROM eligible
    WHERE search_vector @@ plainto_tsquery('simple', :q)
)
SELECT id, title, category, score,
       COUNT(*) OVER () AS authorized_total
FROM hits
ORDER BY score DESC, id ASC
LIMIT :safe_limit;
```

**Reading the query in defense order:** `tenant_id` bounds the data partition; `tenant_memberships` proves active membership; role, clearance, and object grants determine eligible documents. Only then does the keyword filter `eligible` to form `hits`; `authorized_total` and ordering both derive from authorized `hits`. Cap `:safe_limit` on the server (e.g., max 50) to prevent oversized queries. The `'simple'` dictionary is illustrative only; Vietnamese applications may require an appropriate tokenizer.

To build facets by `category`, group over the same authorized `hits` logic, e.g., `SELECT category, COUNT(*) FROM hits GROUP BY category`. Never compute facets from a separate query that omits ACLs. For pagination, use a keyset cursor holding `(score, id)` bound to query, tenant, and policy version; the server must sign or validate cursors so users cannot alter scope. When data changes between pages, pick a consistency strategy such as snapshots or accept shifting results while always rechecking permissions.

Real systems typically separate policy from raw SQL using tested predicate builders, views, or Row-Level Security (RLS). When using RLS with connection pools, set session/transaction context safely and clear it on connection reuse; SQL policies must still cover per-document permissions. This example illustrates a **lesson policy** and omits full DDL, indexes, group permissions, or explicit `deny` rules of a production product.

## 7. Integrating search engines, vector search, and RAG

In Elasticsearch/OpenSearch or similar search engines, the application typically embeds `tenant_id` and authorization conditions in the query `filter`. The backend and index credentials are trusted server components; browsers must never hold credentials capable of querying the entire index and choosing security filters themselves.

A reference flow:

```text
1. Server authenticates user and active tenant.
2. Server checks permission for action "document.search".
3. PDP generates access conditions for "document.read" in that tenant.
4. Search engine applies conditions before computing hits/facets.
5. Server rechecks returned documents against live permission facts.
6. Server builds snippets, links, counts, facets, and cursors strictly from safe scope.
7. Detail/download APIs recheck "document.read" at access time.
```

**Indexed documents remain sensitive data.** Even if search filters accurately, anyone with index admin access, query logs, snapshots, backups, or operational dashboards could see unintended content. Restrict service account privileges, secure connections, enable appropriate encryption, manage index/log lifecycles, and avoid indexing secret fields unless needed for search.

For **vector search / semantic search**, one document can yield many chunks and embeddings. Every chunk must carry accurate `document_id`, `tenant_id`, source version, and required permission attributes; vector retrieval must filter permissions before feeding chunks into a model prompt. Encoding text into vectors does not remove sensitivity. Never fetch global top-k, pass them to an LLM, and hope the model refuses to leak them: by then the data has entered the processing context.

For **RAG**, distinguish three moments: when documents are ingested into the store, when chunks are retrieved, and when evidence passages are shown or synthesized into an answer. Permissions valid at ingestion may have expired; filter or reconcile permissions at retrieval, drop unauthorized chunks before calling the model, and include only citations/links the subject may access. Citations, source titles, summaries, and text generated from forbidden documents can all leak data. If rechecks fail, exclude the data from context and regenerate from valid documents.

## 8. Permission updates, caching, and consistency

Permissions are mutable. Users can be removed from a tenant, documents can change owners, groups can be revoked, or grants can expire. When the index and permission source update asynchronously, checking only ACLs replicated into the index can create a **post-revocation leak window**.

Coordination patterns:

- Update indexes via events/outboxes with retries and lag monitoring; monitor backlogs and permission-sync failures.
- Tag documents or tenants with `policy_version`/`acl_version` to spot stale caches and indexes; for sensitive documents, post-check against the authoritative source before responding.
- Key caches by tenant, identity/permission scope, filters, query, and meaningful policy versions; trigger invalidation when memberships, roles, ACLs, or classifications change.
- Never share a pre-authorized response cache **by query alone** ignoring the caller. If caching permission-independent candidate sets, you must still filter and recompute aggregate fields per subject.
- Define revocation-latency requirements: if the product requires immediate blocking, maintain a strongly consistent check path and fail closed rather than serving stale results when it is unavailable.

There is always a time gap between permission check and content download. Detail, export, and download APIs must therefore authorize independently at request time; a file link inside search results is not sufficient proof of permission. Signed URLs, if used, need short TTLs, exact resource scope, and revocation considerations when policy demands immediate effect.

## 9. Testing commonly overlooked cases

Set up test data with at least two tenants, two users in the same tenant, an internal-public document, a private document, a granted document, a document above clearance, and a revoked-grant document. Give each document a unique keyword to detect leaks via the API easily.

| Test case | Expected |
| --- | --- |
| Unauthenticated call to `/search` | Rejected by authn; returns no documents |
| Acme user searches keyword existing only in Beta doc | `hits` empty; `total` and facets do not reflect Beta doc |
| User searches keyword existing only in colleague's private doc | No title, snippet, suggestion, count, or cursor reveals the doc |
| Owner and user with valid `read` grant | Receives the exact doc unless common gates like clearance fail |
| User has grant but insufficient clearance | Does not see doc |
| Grant revoked, membership deactivated, or classification raised | Subsequent searches omit doc, even if previously cached/indexed |
| Client tampers with `tenant_id`, user ID, ACL filter, or cursor | Server rejects or enforces verified scope; no tenant bypass |
| Searching with `sort`, facets, pagination, `suggest`, export | Every output obeys the exact permitted document set |
| Search backend error or PDP unreachable | Safe error response; never widens scope to return data |
| RAG retrieves forbidden or newly revoked chunk | Chunk excluded from prompt; answer/citations use no forbidden info |

A useful invariant for automated testing:

```text
For every hit in searchResponse(subject, query, tenant):
    assert authorize(subject, "document.read", hit.document, context) == ALLOW

assert all response fields and aggregations derive only from authorized documents
assert changing unobservable documents does not change visible counts/facets/suggestions
```

Also test queries containing highly distinctive strings from forbidden documents (such as internal project codes) across multiple roles, tenants, and ACL versions. Log authorization decisions for auditing with subject ID, action, resource/tenant, outcome, policy version, and correlation ID; limit storing sensitive search queries or document content. Test post-search paths too: detail-by-ID APIs, previews, file downloads, and spreadsheet exports.

## 10. Implementation checklist and exercise

Before releasing search to production, verify you can answer:

- Where does the server obtain `subject` and tenant, and has active membership been verified?
- Which policy governs `search` and `read`, and how do roles, attributes, ACLs, and denies combine?
- Where are permission filters applied **before** computing hits, scores, totals, facets, suggestions, and pagination?
- Which parts require post-checking against live authority, and how does the system behave when post-checks fail?
- When permissions change, how are caches, indexes, vector chunks, and old cursors invalidated or guarded?
- Do export, autocomplete, RAG, logs, and detail-read APIs obey the exact same policy?

**Hands-on exercise:** Build `GET /documents/search?q=...` for tenant `Acme` per section 5's policy. Seed data for An and Bình, including Bình's private document containing keyword `orion-confidential`; verify An receives no matching hit, total, facet, or suggestion. Next, grant `read` to An and verify results appear if clearance suffices; revoke the grant and confirm the next query hides the document within the system's consistency requirements. Finally, try altering `tenant_id` and tampering with cursors to confirm scope cannot be bypassed.

**Takeaway:** Search authorization means authorizing **every piece of data derived from a query**, not just the list of IDs. The permitted document set must be the shared foundation for search, ranking, statistics, suggestions, and RAG context; the server is responsible for enforcing and auditing that policy.
