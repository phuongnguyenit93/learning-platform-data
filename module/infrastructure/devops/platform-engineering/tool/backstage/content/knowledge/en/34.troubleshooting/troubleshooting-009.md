# Investigating Missing Search Results or Unauthorized Data Exposure

> **Chapter:** Troubleshooting  
> **Module:** DEVOPS_BACKSTAGE  
> **Scope:** investigating Backstage search pipelines from UI, API, search collators, index, and search engine to the Software Catalog and permission policies; resolving missing, stale, duplicate, misfiltered results, or exposure of data beyond user permissions.

## 1. Objectives and Handling Principles

Search in a developer portal provides fast access to services, APIs, documentation, owning teams, and DevOps resources. A search bug can prevent users from locating needed resources; more seriously, it can leak names, descriptions, repository paths, snippets, or metadata of resources a user is unauthorized to view.

After this lesson, operators will be able to:

1. Reproduce defects using the exact query, user, role, filters, environment, and timestamp.
2. Distinguish UI, API, collator, indexing, search engine, Catalog ingestion, and authorization failures.
3. Trace a resource from its data source to a document in the search index.
4. Identify causes of missing, stale, duplicate, misordered, or filter-mismatched results.
5. Enforce backend permissions by identity and resource rather than relying on frontend hiding.
6. Test across multiple roles to verify both authorized visibility and resistance to leaks via snippets, facets, pagination, suggestions, or direct API calls.
7. Restore indexing or configuration in a controlled way, monitor impact, and preserve evidence.

**Priority principle:** if there is any sign users see results beyond their permissions, treat it as a security incident. Record scope, stop ongoing exposure per organizational procedure, and only then optimize search quality. Never widen permissions or disable permission policies just to make results reappear.

## 2. Understanding the Search Pipeline Model

Backstage can aggregate results from multiple sources. Implementation details vary by version, plugins, and configured search engine, yet the conceptual flow typically includes:

~~~text
User / Browser
      |
      v
Search UI (SearchBar, SearchPage, filters)
      |
      v
Backstage Search API
      |
      +------ Identity / Permission policy
      |
      v
Search backend
      |
      +------ Query parsing / filters / pagination
      |
      v
Search engine
      ^
      |
      +------ Search index
                ^
                |
          Search collators
            |       |       |
            v       v       v
          Catalog  TechDocs  Other sources
            |       |       |
            v       v       v
         Catalog   Docs    Plugin-specific
         providers  build   data sources
~~~

Key components:

- **Search UI:** accepts queries, document types, filters, sort, and pages; displays results.
- **Search API/backend:** authenticates requests, processes queries, calls the engine, and applies authorization per system design.
- **Search collator:** collects documents from Catalog, TechDocs, or other sources; transforms source data into searchable documents.
- **Search index/engine:** stores and queries indexed documents; the engine may be PostgreSQL or another configured backend.
- **Data sources:** Catalog entities, TechDocs pages, repositories, or plugin-provided data.
- **Permission policy:** determines which actions an identity may perform on which resources. Integration into search must be verified in the actual version and plugins deployed.

The search index is a query-optimized projection. It is not automatically the authoritative data source and may lag behind the Catalog or repositories. An entity appearing in the Catalog does not prove a search document exists; conversely, stale documents may linger in the index after sources changed or access was revoked.

## 3. Classify Symptoms Before Making Changes

| Symptom | Potential Cause Category | First Check |
|---|---|---|
| No results for any query | Search API, engine, backend, or index outage | Health/logs, API request, engine connectivity |
| Single Component missing | Catalog ingestion, collator filter, annotation, or stale index | Whether entity exists and collator emitted document |
| Single result type missing | Corresponding collator/module not running or wrong type filter | Document type, schedule, and collator logs |
| Stale results after source update | Index not updated, refresh error, or caching | Timestamps, collator run, and index state |
| Single-word queries work, phrases fail | Tokenization, analyzer, stemming, or query semantics | Compare single-term vs. phrase queries |
| Duplicate results | Multiple locations/providers/collators emit docs or unstable keys | Document identity, origin, and collators |
| Right results, wrong filtering | Filter mapping, namespace/kind, document type, or query parser | Request parameters and document fields |
| User A sees results, User B does not | Differing roles, group memberships, permissions, or identity-keyed cache | Compare token contexts and policy decisions |
| Regular users see internal resources | Missing or inconsistent backend authorization | Call API directly and inspect all response fields |
| Search UI hides results, API still returns them | Frontend-only filtering | Backend responses and permission enforcement |
| Only snippets/facets/suggestions leak data | Secondary fields unprotected | Inspect entire payload, not just result links |

Do not start by rebuilding the entire index. First pinpoint whether the fault lies in the data source, collection, querying, or permissions; rebuilding cannot fix a broken permission policy and can expose more data if documents are indexed from unfiltered sources.

## 4. Collecting Reproduction Details

In every investigation, record:

- Environment, cluster/namespace, portal URL, and Backstage version.
- Release ID or image digest of frontend/backend.
- Exact query, casing, Vietnamese diacritics, quotes, and special characters.
- Document type, filters, sort, page limit, and page cursor.
- Test accounts, mapped roles, and groups; omit raw tokens or sensitive claims.
- Expected resource, entity ref, or source URL.
- Source update time, collator run time, and failure observation time.
- Actual outcome per user: results returned, no results, or unauthorized data visible.

### 4.1. Build a Reproduction Query Suite

Run the same query suite per role:

| Query | Purpose |
|---|---|
| Exact Component name | Check exact/near-exact matching |
| Partial name | Check tokenization and prefix behavior |
| Words from metadata description | Check full-text indexed fields |
| Owner or Group name | Check whether owner metadata enters documents |
| TechDocs page title | Check docs collator |
| Non-existent keyword | Confirm normal empty state |
| Keyword of a restricted resource | Test authorization and leaks |

Use one authorized resource and one intentionally restricted resource as test fixtures. Use synthetic names rather than production project names or sensitive data.

### 4.2. Inspect Request Path in Browser

Open Developer Tools in an authorized environment and record:

- Which endpoint the search request hits.
- Actual query/filter/type/page parameters.
- HTTP status, latency, and network errors.
- Response body structure: results, totals, facets, cursors, or metadata.
- Any retries, cache hits, or service worker responses.

Redact `Authorization` headers, cookies, queries containing personal data, and sensitive payloads before saving HAR files or screenshots. Never share unredacted HAR files if they hold credentials.

## 5. Inspecting the Search API and Backend

### 5.1. Separate Frontend from Backend Errors

- If UI sends no request on submit: check SearchBar, routes, state, and frontend plugin registration.
- If request returns 4xx: check inputs, query parameters, auth, and permissions.
- If request returns 5xx or times out: check backend logs, engine connectivity, and downstream health.
- If API returns right results yet UI renders wrongly: check mapping, result renderers, filter state, and frontend caching.
- If API returns wrong results: trace backend, engine, and collators.

Do not check only HTTP 200. Verify the response contains expected document types, titles, locations, filters, pagination, and content.

### 5.2. Inspect the Endpoint

Some Backstage configurations expose search queries via a backend route like `/api/search/query`. Exact endpoints, HTTP methods, request schemas, and responses vary by version/plugin. Confirm the actual route from configuration and network traces before running test commands.

Illustrative GET query example using a test account token:

~~~bash
curl --fail-with-body --get "$BACKSTAGE_URL/api/search/query" \
  --header "Authorization: Bearer $ACCESS_TOKEN" \
  --data-urlencode "term=orders"
~~~

Run this only if your installed Search backend supports that route and query shape. Use short-lived tokens for test users, never echo tokens, avoid shared shell history, and do not test as an admin when verifying regular user permissions.

### 5.3. Inspect Backend Logs

Search logs by request timestamp and correlation/request ID. Classify:

- Authentication or identity resolution failures.
- Permission policy decisions or permission service errors.
- Query parse/validation errors.
- Search engine timeouts, exhausted connection pools, or unavailable indices.
- Collator scheduling, collection, or indexing failures.
- Document mapping/serialization errors.
- Rate limits, retries, or upstream timeouts.

If logs lack request IDs, record exact timestamps and correlate traces/logs within the same window. Avoid broad debug logging in production if it could expose tokens or document contents.

## 6. Investigating Data Sources and the Catalog Collator

If only one entity or group of entities is missing, verify the resource exists and is valid at the source before inspecting the search engine.

### 6.1. Verify Entity in Catalog

Check:

1. Entity ref has right kind, namespace, and name.
2. Entity ingested cleanly.
3. Origin/location points to the right source.
4. `catalog-info.yaml` parses and validates.
5. Owner, system, lifecycle, and annotations hold valid values.
6. Provider/location has no fetch or permission errors.
7. Entity is not excluded by collator rules/filters.

Example Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: billing-api
  description: Test payment processing API
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
~~~

This is an illustrative fixture. TechDocs annotations and owners must match actual configuration; never add arbitrary metadata just to "force" an entity into search.

### 6.2. Entity Exists in Catalog, Missing in Search

Check in order:

- Catalog entity is actually visible via API/UI to the test user.
- Catalog search collator is registered and initialized.
- Collator scheduler/job ran recently.
- Collator collects the entity rather than excluding it via filters/annotations.
- Transforming the entity into a `SearchDocument` does not throw errors or drop fields.
- The index holds a matching document with the right document type.
- The search engine finds the document via a simple query.

An entity may be valid in the Catalog yet absent from the index due to unrun collators, source read permission failures, filters, mapping errors, or indexing failures. Pinpoint the exact layer before triggering a reindex.

### 6.3. Owner Metadata Does Not Equal Access Rights

`owner` defines management accountability and organizational relationships. Never assume only owners can view an entity or that all members of an owner Group can read every field. Actual access must be governed by permission policies, resource rules, and plugin integrations.

If product requirements restrict discovery by owner/group, implement explicit backend authorization rules. Putting owner filters only in the UI does not protect data.

## 7. Inspecting Collators and the Search Index

### 7.1. Check Each Collator

For each source, record:

| Attribute | What to Verify |
|---|---|
| Collator name | Plugin/package and data source |
| Registration | Backend loads module and registers collator |
| Schedule | Cadence, last run, timeouts, and retries |
| Source access | Read permissions to Catalog/TechDocs/SCM or API |
| Document count | Collected, skipped, and errored document counts |
| Document identity | Stable keys avoiding duplicates or accidental overwrites |
| Mapping | `title`, `text`, `location`, `type`, and filter metadata |
| Authorization | How documents are filtered or protected per policy |

A collator succeeding on its last run does not guarantee current documents are accurate. Compare source timestamps, collator run timestamps, and index state.

### 7.2. Distinguish Indexing from Querying

- **Indexing:** reading sources, building documents, updating/deleting documents in the index.
- **Querying:** parsing queries, applying document types/filters, enforcing authorization, returning results.

If a document was never indexed, tweaking queries cannot produce results. If a document exists yet queries fail to find it, inspect analyzers, mappings, filters, types, and pagination.

### 7.3. Inspect a Sample Document

If the engine or admin tools allow safe inspection, locate a document using a non-sensitive key and compare:

- Is document identity stable?
- Is source URL/location accurate?
- Are type and namespace right?
- Do title/text contain expected content?
- Are timestamps/versions up to date?
- Do filter fields reflect current sources?
- Did sensitive fields accidentally enter the index?

Never query the production index directly with broad privileges without an approved procedure. Never export the entire index to debug a single document.

### 7.4. Controlled Reindexing

Reindex only after pinpointing the root cause and assessing impact:

1. Record current document counts and state.
2. Identify affected collators/sources.
3. Verify source, mapping, or permission bugs are fixed.
4. Understand your engine's full-rebuild vs. incremental-update mechanics.
5. Test on staging or a narrow scope first.
6. Monitor runtime duration, errors, document counts, and resource usage.
7. Validate results using the defined query suite and roles.
8. Keep a rollback/recovery plan for the index or prior configuration if rebuilding drops needed data.

Reindexing can spike backend/database load and cause temporary result gaps depending on the engine. Never manually wipe indices or run concurrent rebuilds without understanding engine semantics.

## 8. Investigating Queries, Filters, and Relevance

### 8.1. Query Semantics

Compare sequentially:

- Short keywords vs. full names.
- Unaccented vs. Vietnamese-accented terms.
- Single words vs. multi-word phrases.
- Exact terms vs. partial terms.
- Queries with hyphens, dots, or special characters.
- Queries with vs. without filters.
- Queries per document type.

Search engines differ in tokenization, diacritic folding, stemming, and phrase handling. Never assume all engines process Vietnamese identically.

### 8.2. Filters and Pagination

Check:

- Do filter keys match indexed fields?
- Do filter values match expected types, namespaces, and casing?
- Does the UI inject default filters?
- Do page cursors/page limits confine users to the first page?
- Does sort order bury relevant results?
- Do multi-value filters use AND or OR per API semantics?
- Are results truncated by maximum page size or query timeouts?

A wrong filter can produce an empty state even when documents exist in the index. Re-run the exact query while dropping filters one by one to isolate the condition hiding results.

### 8.3. Relevance and Ranking

When results exist yet appear in an unexpected order, check:

- Which fields are included in full-text search.
- Weighting of `title` vs. `description`/`text`.
- Boosting by document type or metadata.
- Query parsers and analyzers.
- Duplicate documents pushing important results down.
- Whether ranking runs after filtering.

Never tweak ranking to compensate for indexing or permission bugs. Relevance governs ordering quality; authorization governs data protection.

## 9. Investigating Access Permissions and Data Exposure Risks

This is top priority whenever search returns data beyond a user's permissions.

### 9.1. Identify the Source of Truth for Permissions

Map clearly:

1. Which provider the user signed in through.
2. Which User entity the identity resolver mapped to.
3. Where group memberships sync from.
4. Which permission policies and rules apply.
5. Which resources are protected: Catalog entities, TechDocs pages, repositories, pipelines, or search documents.
6. Which plugins/collators enforce or forward authorization.
7. Whether the search backend checks permissions before returning documents.
8. Whether detail endpoints check permissions independently.

Permission framework and plugin integrations evolve across versions. Inspect the actual permission definitions, policy rules, modules, and backend wiring registered in your portal. Never assume installing the permission framework means every search collator automatically enforces per-document authorization.

### 9.2. Distinguish UI Hiding from Backend Authorization

Hiding a card or filter in the frontend only improves UX. Users can still call the Search API or other endpoints directly. Therefore:

- The backend must authenticate identity and enforce authorization properly.
- Every access path to detailed data must enforce its own permission checks.
- Search responses must not return sensitive fields merely because destination links are blocked.
- Caches must partition by user/permission context whenever responses vary by permissions.
- Facets, counts, suggestions, and snippets must also be audited for information leakage.

If policies filter only on the frontend, log it as a design vulnerability and handle it per your organization's security workflow.

### 9.3. Role Matrix Testing

Use representative test accounts:

| Role | Permitted Public/Internal Resources | Restricted Resources |
|---|---|---|
| Anonymous or unauthenticated | Per public policy | Hidden |
| Regular developer | Permitted per role/group | Hidden |
| Member of owner group | Permitted for group | Out-of-scope resources hidden |
| Maintainer/owner | Resources within responsibility scope | Does not imply portal-wide admin |
| Portal admin | Per granted admin rights | Still subject to audits and policies |

Do not assume the role names in the table exist out of the box. Map them to your organization's real roles/groups and inspect the active permission policy.

For each user, run the exact same queries and inspect:

- Search UI results.
- Direct Search API responses.
- Totals/counts/facets.
- Snippets/titles/locations/metadata.
- Autocomplete or suggestions if enabled.
- Entity/TechDocs/repository pages when opening links.
- Pagination and page cursors.
- Results after permissions/group memberships are revoked.

Restricted resources must not leak through any field or endpoint a user is unauthorized to read.

### 9.4. Caching and Permission Changes

A frequent failure occurs when permissions change while search result caches or indices stay stale.

Investigate:

- Whether caching sits in the frontend, reverse proxy, API gateway, backend, or search engine.
- Whether cache keys include user/role/permission context.
- TTLs and invalidation when group memberships or policies change.
- Whether search documents store stale access metadata.
- Whether collators sync permission revocations/entity deletions.
- Whether detail endpoints re-verify permissions when users open results.

If you cannot prove caches isolate by authorization context, never share cached responses holding restricted results across users.

### 9.5. Responding to Confirmed Data Exposure

1. Record query, test user, document, exposed response fields, and timestamp.
2. Follow your organization's incident/security procedure to restrict access or halt the affected data path.
3. Do not delete logs or indices before preserving approved evidence.
4. Identify all sources/collators/plugins and endpoints capable of leaking the same data.
5. Fix backend authorization or document filtering at the right layer.
6. Audit caches, stale indices, facets, and suggestions.
7. Retest with unauthorized roles, including direct API calls.
8. Record scope, exposure window, operators, and closure decisions.

Never paste payloads containing leaked data into public tickets/chats. Store only minimal redacted excerpts per policy.

## 10. Quick Diagnostic Decision Tree

~~~text
Search failing?
    |
    +-- UI not sending requests?
    |       |
    |       +-- Check frontend state, routes, plugins
    |
    +-- API erroring or timing out?
    |       |
    |       +-- Check auth, backend logs, engine connection
    |
    +-- API returning empty?
    |       |
    |       +-- Does source have data?
    |              |
    |              +-- No: fix Catalog/provider/source
    |              |
    |              +-- Yes: did collator index document?
    |                        |
    |                        +-- No: fix collator/schedule/indexing
    |                        +-- Yes: check query/filter/analyzer
    |
    +-- API returning stale/wrong data?
    |       |
    |       +-- Cross-check source, document, mapping, cache, and ranking
    |
    +-- API returning unauthorized resources?
            |
            +-- Prioritize security incident response
            +-- Check backend permissions, collators, cache, facets
            +-- Retest API directly across role matrix
~~~

## 11. Sequential Incident Runbook

### Step 1 — Assess Impact Scope

- No results for any user: check Search backend/engine availability.
- Results missing from one source only: isolate collator and source.
- One user/role seeing wrong results: check identity, groups, policies, and caches.
- Unauthorized results visible: prioritize containment/security response.
- Stale or duplicate results: check freshness, document identity, and index updates.

### Step 2 — Controlled Reproduction

Run the exact same query suite using an authorized account and an unauthorized account. Record request parameters, redacted responses, and timestamps. Never use an admin account to represent regular user behavior.

### Step 3 — Trace a Single Document

Pick a target resource and trace:

~~~text
Source record / Catalog entity
       |
       v
Collator input
       |
       v
Search document
       |
       v
Search index
       |
       v
Query/filter/permission
       |
       v
API response
       |
       v
Search UI
~~~

Pinpoint the first stage where data drops, goes stale, transforms incorrectly, or loses protection.

### Step 4 — Fix at the Right Layer

- Source error: fix entity descriptor/provider or source read permissions.
- Collator error: fix registration, schedule, filters, mappings, or error handling.
- Index error: execute appropriate incremental/full reindex workflow.
- Query/filter error: fix request mapping, analyzers, or UI state.
- Permission error: fix backend policies/integration, audit caches and all response fields.

Never apply broad workarounds like granting admin rights or disabling filters to fix localized bugs.

### Step 5 — Post-Fix Verification

- Re-run initial queries and control queries.
- Verify results across every role.
- Verify direct Search API responses.
- Verify titles, snippets, locations, facets, counts, and pagination.
- Open target links to confirm detail endpoints also enforce access.
- Verify document freshness and zero duplicates.
- Monitor error rates, latency, collator schedules, and index health.

### Step 6 — Close Incident

Record root cause, release/config revisions, affected resources, detection/recovery timestamps, test evidence, residual risks, and owners. If permissions or freshness remain unverified, keep the incident open/HOLD instead of marking it resolved.

## 12. Scenario Walkthroughs and Diagnosis

### Scenario A — Component Exists in Catalog, Missing in Search

**Symptom:** Entity page opens via direct URL, yet searching the Component name returns zero results.

**Investigation:**

1. Confirm entity ref and Catalog status.
2. Check whether the user has permission to view the entity.
3. Check Catalog collator registration and last run time.
4. Check whether the entity was filtered out of the collator.
5. Look up the document by entity ref in the index using approved tools.
6. If document is absent, inspect collator logs/mapping; if present, inspect types/filters/analyzers/queries.
7. Retry with a shorter name and drop filters to isolate the cause.

**Recovery:** fix collator/filters/mapping or indexing jobs, update the document via the system's workflow, and rerun the query matrix. Never add a duplicate entity just to force a search hit.

### Scenario B — External User Sees Internal Service Name

**Symptom:** A regular user searches a restricted service name and sees its title/snippet despite being blocked from opening the entity page.

**Investigation:**

1. Record query and redacted response.
2. Confirm test user's identity/groups.
3. Call the Search API directly using that user's credentials in a safe environment.
4. Check whether the search backend enforces permission policies on documents or checks access only when opening links.
5. Check facets, counts, suggestions, and caches.
6. Check whether document sources/collators attach accurate access metadata or filters.

**Recovery:** restrict the leaking data path per incident workflow, fix backend/collator authorization, invalidate or partition caches properly, update the index if needed, and retest with an unauthorized user. Never consider an entity endpoint returning 403 sufficient while search responses still expose metadata.

### Scenario C — Search Returns Stale Data After Owner Change

**Symptom:** Catalog updated the owner, yet search results or owner filters still display the old group.

**Investigation:**

1. Compare the current entity against its `SearchDocument`.
2. Check collator schedule and last index timestamp.
3. Verify which source maps the `owner` field into the document.
4. Check caches and query filters.
5. Check permissions following the owner/group membership change.

**Recovery:** fix mapping or schedules if needed, update documents and caches per system mechanics, then verify search and permissions for both old and new owners.

### Scenario D — TechDocs Title Found in Search, Opening Page Fails

**Symptom:** Search returns a TechDocs document, yet clicking the page returns 404/403.

**Investigation:** inspect document location, publisher path, existing artifacts, storage read permissions, entity annotations, and authorization on the docs endpoint.

**Recovery:** fix source/publisher/path or corresponding permissions; republish if needed. Search documents and TechDocs artifacts have independent lifecycles, so verify both after fixes.

## 13. Observability and Alerting

Monitor per collator, search engine, and endpoint:

| Signal | Meaning |
|---|---|
| Search API request rate | Traffic and usage spikes |
| Search API error rate | 4xx/5xx and upstream errors |
| Query latency p50/p95/p99 | User experience and query bottlenecks |
| Engine connections/timeouts | Search engine health |
| Collator run success/failure | Ingestion continuity |
| Collator duration | Whether jobs overrun schedules |
| Document count/churn | Detect empty indices, sudden drops, or spikes |
| Index freshness lag | Delay from source update to searchability |
| Permission denies/errors | Policy failures and access behavior |
| Cache hits/invalidations | Risk of stale data or cross-identity cache |

Alerts should use baseline-derived thresholds and service severity. Examples:

- Search API 5xx exceeds threshold over a sustained window.
- p95 latency spikes well above baseline.
- Collators fail consecutively or freshness lag breaches internal SLAs.
- Document count drops abnormally post-release.
- Permission service timeouts or policy evaluation errors.
- Security tests detect unauthorized resources in responses.

Never alert based purely on total document count. An index with a normal document count can still miss an entire source or leak restricted documents.

## 14. Recurrence Prevention

### 14.1. Catalog and Data Source Quality

- Standardize catalog descriptors and validate in CI.
- Require valid owners/groups and minimum metadata.
- Verify repository/location access via integration identities.
- Monitor provider errors and unresolved relations.
- Define sources of truth for every entity type and document set.

### 14.2. Collator/Index Governance

- Version-control collator configs and document mappings.
- Test document fixtures before upgrading plugins/engines.
- Implement update and deletion handling when sources change or are revoked.
- Configure sensible timeouts/retries/backoff.
- Monitor freshness lag, document counts, and job failures.
- Rehearse reindex and index recovery runbooks.

### 14.3. Permission Governance

- Enforce backend permission policies across every data-returning route.
- Verify identity resolvers and Group memberships.
- Separate admin rights from search read rights.
- Run negative authorization tests in CI/staging.
- Audit the Search API, detail endpoints, facets, snippets, and suggestions.
- Partition caches by permissions or avoid shared caching of sensitive responses.
- Re-verify permissions after owner transfers or membership revocations.

### 14.4. Pre-Release Testing

Every search-related change should pass:

1. Unit/contract tests for query mapping and document transformation.
2. Integration tests for each collator and search engine.
3. Functional tests for queries, filters, sorting, and pagination.
4. Multi-role authorization tests.
5. Negative tests proving unauthorized users receive neither documents nor metadata.
6. Regression tests for caches and membership changes.
7. Load tests matching expected document and query volumes.
8. Reindex/recovery rehearsals when changing engines or schemas.

## 15. Practice Exercise

**Context:** A portal runs Catalog, TechDocs, and a DevOps plugin. The Platform team receives two reports: developers cannot find a newly registered API, while a user outside a team sees snippets of an internal service.

### Tasks

1. Pick one Component and one TechDocs document as authorized fixtures.
2. Pick one restricted fixture viewable only by the owner group per lab policy.
3. Create three representative test users: developer, owner, and external user.
4. Record baseline queries, results, filters, document types, and responses per user.
5. Simulate a Catalog collator failing to update documents after a source edit.
6. Determine whether the document stalled at source, collator, index, or query.
7. Restore indexing and verify freshness.
8. Simulate a search config returning restricted metadata to the external user in a test environment.
9. Identify which response fields leaked: title, snippet, location, count, facet, or suggestion.
10. Fix backend authorization/collator per defined policy.
11. Test the direct API, UI, and detail endpoints using the external user.
12. Revoke one test user's membership and verify caches/indices afterward.
13. Save redacted logs, queries, document refs, policy decisions, and test outputs.
14. Write an incident record detailing root cause, containment, remediation, verification, and residual risk.

### Investigation Result Template

| Field | Value |
|---|---|
| Incident/Lab ID | |
| Environment/release | |
| User role | |
| Query and filters | |
| Expected result | |
| Actual result | |
| Source/entity ref | |
| Collator and run time | |
| Document/index state | |
| API response | |
| Permission decision | |
| Root cause | |
| Remediation | |
| Retest result | PASS / FAIL / HOLD |
| Evidence location | |
| Residual risk/owner | |

### Self-Assessment Questions

1. Does an entity existing in Catalog yet missing from search prove the Catalog is broken?  
   *No. You must inspect collators, document mapping, index, filters, and queries.*

2. Why should you avoid rebuilding the index immediately when search returns empty results?  
   *Because the bug may lie in queries, permissions, or sources; rebuilding adds load without fixing the cause.*

3. Is hiding a result in the UI sufficient to protect data?  
   *No. The Search API and all endpoints must enforce permissions on the backend.*

4. Why can a title or facet still constitute sensitive data?  
   *Service names, owning groups, counts, or paths can disclose internal systems even when full details are blocked.*

5. When Group membership is revoked, what must be checked beyond the Catalog?  
   *Identity mapping, permission decisions, search documents, caches, suggestions, and detail endpoints.*

6. When is reindexing appropriate?  
   *Once missing/stale index documents or mapping changes are confirmed and source/collator causes are fixed; execute using engine-appropriate procedures.*

## 16. Incident Closure Checklist

**Reproduction and Isolation**

- [ ] Query, filters, document type, user role, and environment recorded.
- [ ] UI, API, collator, index, engine, source, and permissions distinguished.
- [ ] Authorized control resource and restricted resource tested.

**Result Quality**

- [ ] Source/entity is valid with right owner metadata.
- [ ] Collator registration, schedule, and logs inspected.
- [ ] Document identity, mapping, freshness, and duplicates verified.
- [ ] Query semantics, filters, ranking, and pagination checked.
- [ ] Reindexing ran only with clear root cause and recovery plan.

**Authorization**

- [ ] Identity and group memberships verified.
- [ ] Backend permission policy inspected.
- [ ] Direct Search API returns zero unauthorized resources.
- [ ] Snippets, locations, facets, counts, and suggestions leak no data.
- [ ] Caches partition by authorization context or skip shared caching of sensitive data.
- [ ] Detail endpoints check permissions independently.
- [ ] Negative tests after permission revocation pass.

**Incident Closure**

- [ ] Re-ran queries and smoke tests across all roles.
- [ ] Search API latency/errors and collator freshness returned to normal.
- [ ] Redacted evidence stored properly.
- [ ] Root cause, remediation, owner, and residual risks documented.
- [ ] Security incident escalated per policy if data exposure occurred.

**Expected outcome:** operators pinpoint why results were missing or improperly exposed by tracing from data sources through collators, index, queries, and backend authorization. Search is considered recovered only when authorized users locate expected resources, unauthorized users receive neither documents nor sensitive metadata, and results reflect current source state.
