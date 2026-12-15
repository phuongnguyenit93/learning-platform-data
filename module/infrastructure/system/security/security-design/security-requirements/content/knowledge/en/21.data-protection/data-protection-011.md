# Search index protection

## 1. Why must search indexes be protected like data stores?

**Search index protection** is the set of requirements protecting data, access rights, and correctness across the entire lifecycle of a search index: reading source data, transformation, indexing, querying, storing copies, updating, deleting, and recovery.

An application can protect its database well yet still leak data through search. For example, support tickets allow reads only by assigned staff, while the search API uses an account authorized to read the entire index. Without enforcing proper permission scope, titles, snippets, or hit counts can expose content the ticket API withholds.

Indexes are not merely acceleration structures safely omitted from data models. They can hold content, source documents, text tokens, sorting values, permission metadata, and derived representations. Data can also live in replicas, old indexes, snapshots, caches, query logs, and indexing queues.

This lesson belongs to the Data protection chapter and focuses on translating those risks into concrete, measurable, verifiable security requirements. Durations, index names, and resources here are examples for a hypothetical system, not defaults or universal thresholds.

After this lesson, learners can specify:

- Which data may enter the index and in what stored form.
- How permissions by tenant, document, and field are enforced on every read path.
- How lag is controlled upon permission revocation, data deletion, or sensitivity changes.
- Requirements for pipelines, caches, snapshots, reindexing, and test evidence.

## 2. On which surfaces can data leak?

Suppose a support-ticket search system has these fields:

```json
{
  "documentId": "ticket-demo-42",
  "tenantId": "tenant-demo-a",
  "title": "Learning profile adjustment request",
  "searchText": "Content selected for search purpose",
  "readPrincipalIds": ["group:support-demo-a"],
  "sourceRevision": 108,
  "classification": "INTERNAL",
  "updatedAt": "2026-01-12T09:00:00Z"
}
```

This is an illustrative model, not a complete schema for every system. `tenantId`, permission lists, and revisions must come from authoritative sources; never trust raw end-user claims.

| Surface | Examples of data that may leak |
|---|---|
| Document results | IDs, titles, contents, metadata fields |
| Highlights or snippets | Sensitive excerpts even when main results drop that field |
| Autocomplete, suggestions, spellcheck | Names or phrases appearing only in restricted documents |
| Facets, aggregations, and total counts | Existence and counts of records in a sensitive group |
| Sorting, scoring, and term statistics | Signals about out-of-scope data the caller cannot read |
| Other read APIs | Get by ID, bulk reads, exports, multi-index queries |
| Admin or diagnostic APIs | Mappings, term vectors, explain, profile, or structural info |
| Pipelines and operations | Error payloads, slow logs, traces, snapshots, and reindex copies |

A requirement saying “do not return unauthorized documents” does not cover this whole table. Explicitly define both displayed data and existence signals the policy intends to protect.

If an index holds vectors or multiple chunks per document, permissions and lifecycles must cover every chunk, metadata item, citation, and content-retrieval path. Never treat vectors as harmless merely because they are not displayed as prose.

## 3. Threat model and security invariants

### 3.1. Risks to trace

| Code | Scenario | Consequence |
|---|---|---|
| R1 | Tenant A user queries tenant B data | Cross-customer or cross-organization leak |
| R2 | Sensitive field hidden in UI remains in index or another API | Reading or inferring content beyond need |
| R3 | Source permissions revoked while index, cache, or search session keeps old state | Continued exposure past stop deadline |
| R4 | Stale events or forged data overwrite tenant, ACL, or deletion status | Broadens permissions or resurrects data |
| R5 | Search account holds excessive write, admin, or snapshot rights | Alters results, destroys data, or exports whole store |
| R6 | Reindex, restore, or legacy index lacks current policy | Creates bypass around active controls |
| R7 | Expensive queries or bulk exports | Service disruption or large-scale extraction |
| R8 | Queries, results, and credentials written to telemetry | Creates unexpected shadow sensitive data stores |

### 3.2. Invariants to publish

For the hypothetical system, define these invariants:

1. All returned data or signals must stay within the caller's tenant and policy scope at contract enforcement time.
2. Users cannot expand that scope by modifying queries, choosing indexes, selecting fields, or switching endpoints.
3. Data is unsearchable when mandatory security metadata is missing or cannot be proven fresh enough per requirements.
4. Read accounts cannot use write, alias, snapshot, or reindex privileges to create an easier-to-access copy.
5. Deletions or revocations cannot be reversed by event replays, rollbacks, or restores.

Never state absolute invariants if the architecture accepts a staleness window. Explicitly state start anchors, time budgets, and behavior when budgets cannot be held.

## 4. Minimize data right before indexing

### 4.1. Catalog fields by purpose

Each field needs explicit decisions for searchability, storage, returnability, aggregation, and retention. Never copy whole source rows or JSON payloads merely for convenience.

| Illustrative field | Support-ticket search profile decision |
|---|---|
| `documentId` | Keep reference ID; still verify permissions when opening ticket |
| `tenantId`, permission metadata | Mandatory, sourced from trusted authority, used strictly per policy |
| `title`, `searchText` | Accept only content approved for search |
| Email, phone number | Include only with clear need and matching query profile |
| Passwords, recovery codes, access tokens, private keys | Exclude from this business index |
| Private note contents | Never merge into general search fields for all staff |
| Debug payloads or raw requests | Never store alongside search documents |

Profiles must cover attachment contents and free-text fields too. Banning a field name does not stop users from pasting credentials into an allowed text field.

### 4.2. Non-searchable does not mean non-stored

In Elasticsearch, `_source` holds the JSON submitted at indexing time and can be returned via read operations; see [`_source` documentation](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-source-field). Therefore, disabling indexing on a field is not proof that the value was removed from stored data or all read paths.

Similarly, selecting only a few fields in responses does not build an authorization boundary. [Retrieve selected fields documentation](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrieve-selected-fields) shows different ways to fetch fields; security specifications must assess every read capability granted to an account.

The direct way to lower exposure is never sending unneeded data to search in the first place. Then layer document-, field-, and endpoint-appropriate controls on top.

### 4.3. Schemas must be governed

Use an allowlist for indexer output documents and review mapping changes. A new field or multi-field can open extra query, retrieval, or aggregation capabilities.

Do not say “strict mapping is enough.” Specify payload transformation, free-text contents, schema errors, and quarantine handling for rejected records.

## 5. Separating tenants, document permissions, and field permissions

### 5.1. Separate indexes or shared index?

| Approach | Potential benefit | What still needs control |
|---|---|---|
| Separate index per tenant or sensitive domain | Lowers shared data footprint and simplifies some permissions | Wildcards, multi-tenant accounts, snapshots, routing, admin endpoints |
| Shared index with permission metadata | Operational convenience across many datasets | Mandatory predicates, proper DLS/FLS, inference limits, all read APIs |
| Separate cluster or deployment | Stronger infrastructure isolation for sensitive domains | IAM, admin rights, repositories, cross-system connections |

Index names, aliases, or routing alone do not prove isolation. Prove callers cannot pick another name, hit raw underlying indexes, or invoke an operation skipping filters.

### 5.2. DLS and FLS are scoped mechanisms

**Document-level security (DLS)** restricts readable documents; **field-level security (FLS)** restricts readable fields. Confirm behavior for your exact product, version, and configuration, including how multiple roles combine.

For instance, [OpenSearch DLS documentation](https://docs.opensearch.org/latest/security/access-control/document-level-security/) distinguishes read controls from write permissions and notes field-type requirements for filter predicates. Fields storing tenant or principal IDs need exact-match semantics per contract; avoid full-text analysis that could tokenize two distinct IDs into accidental matches.

[OpenSearch FLS](https://docs.opensearch.org/latest/security/access-control/field-level-security/) also requires reviewing subfields and interactions with DLS. Specifications naming only parent fields can miss access paths through their variants.

Effective permissions must be tested after merging all roles, groups, API keys, and inherited privileges. Never sign off on roles individually and assume their combination keeps the same restrictions.

### 5.3. Do not over-extrapolate mechanisms to every leak type

Elastic documents DLS limitations, including effects of index-wide term statistics on scoring and certain aggregate-inference vectors; see [document and field access control limits](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/controlling-access-at-document-field-level).

If requirements forbid tenant A from inferring the existence of tenant B data, evaluate isolation level and enabled APIs accordingly. Never substitute “DLS is enabled” for that requirement. Separate data domains or disabling non-compliant features may be necessary.

## 6. Search gateways must scope from trusted context

An intermediary search gateway helps enforce public contracts. However, the gateway helps only if clients lack direct paths to query the search engine with broad accounts.

```mermaid
flowchart LR
    U[User] --> G[Search API]
    G --> A[Authentication and current policy]
    G --> Q[Scoped query builder]
    Q --> I[Protected search engine]
    I --> F[Verify and build response]
    F --> U
    S[Authoritative source] --> P[Versioned pipeline with ACLs]
    P --> I
    I --> B[Protected snapshots]
```

Pseudocode:

```text
search(identity, userInput):
    context = authenticateAndResolveTenant(identity)
    authorization = resolveCurrentSearchAuthorization(context)
    require authorization is valid and fresh enough

    request = validatePublicSearchContract(userInput)
    require request uses only approved fields and features

    predicate = AND(
        tenantEquals(context.tenant),
        readableBy(authorization.principalSet),
        allowedClassification(authorization),
        activeAndEligibleForSearch()
    )

    query = buildQueryFromApprovedTemplate(request, predicate)
    result = searchEngine.execute(query, restrictedServiceIdentity)
    return buildAuthorizedResponse(result, context, authorization)
```

Here, `principalSet` comes from the authorization system, never user-supplied parameters. `AND` is a mandatory conjunction, not an optional clause that full-text query syntax can override.

Public APIs may accept only keywords, approved business filters, and allowlisted sort choices. If accepting full query DSLs, analyze the impact of every feature; never assume a DSL is harmless merely because it is not SQL.

In the example, clients cannot select indexes, arbitrary fields, scripts, cross-cluster searches, or admin functions. Such needs, if valid, use separate contracts and permissions.

## 7. Filter before computing results, not only after fetching hits

### 7.1. Why application-side post-filtering is insufficient

A weak pattern searches everything, pulls 100 hits, and strips unauthorized documents before returning the response. That can still leak:

- Total hit counts or statistical buckets computed over the broader set.
- Suggestions or highlights built from unauthorized documents.
- Traces via pagination, sorting, and presence of out-of-scope data.
- Sensitive payloads entering intermediate app memory, traces, or logs.

Proper requirements place permission scope where results and signals are computed, and verify every feature. Re-checking each hit can serve as defense in depth, yet cannot fix an aggregation already computed over unauthorized records.

### 7.2. Each feature needs its own contract

| Feature | Required controls |
|---|---|
| Hits and get by ID | Return only documents matching tenant and current permissions |
| Snippets, highlights | Generate only from permitted fields and content versions |
| Facets, counts, aggregations | Use only permitted dataset or disable if guarantees fail |
| Autocomplete, suggestions | Scope permissions properly; never use system-wide dictionaries if leaking |
| Exports and multi-document reads | Enforce per-object rights and volume limits |
| Pagination or long search sessions | Handle permission shifts and context expirations per policy |
| Vector or chunk queries | Enforce permissions at retrieval and on returned content |

Never assume every feature supports the same filters or DLS. If a feature lacks required controls, specifications must pick an alternative or exclude it from the allowed profile.

### 7.3. Never reuse stale snippets after policy changes

A document may stay readable while a paragraph was deleted or raised in sensitivity. Checking only “user still has read access to document” is insufficient to return old snippets.

Bind outputs to appropriate content and policy versions, or pull snippets from currently sanitized sources. Synchronization rules must cover field edits, not just document-level ACL changes.

## 8. ACL freshness is a security requirement

### 8.1. Distinguish recording changes from stopping disclosure

Updates can pass through multiple milestones:

```text
T0: source commits permission revocation or data edit
T1: event enters queue
T2: indexer processes new version
T3: change takes effect on live search paths
T4: caches, old contexts, and other read paths stop returning forbidden data
```

An HTTP success from an indexing call does not prove every search path sees the new state. Elasticsearch uses near-real-time search and refreshes; see [near-real-time search documentation](https://www.elastic.co/docs/manage-data/data-store/near-real-time-search). Never cite a default refresh interval as proof of system-wide revocation timing.

### 8.2. Example revocation budget

> After the authoritative source commits a revocation at T0, all search responses emitted at or after T0 + 60 seconds must stop disclosing hits, snippets, or statistics belonging to the revoked scope.

This is a target for the hypothetical system. Committing to it requires specifying mechanisms: live permission checks at the query gateway, guaranteed metadata updates, revocation overlays, or equivalents. Mechanisms must cover all allowed outputs.

If staleness exceeds the budget or state cannot be verified, stop serving the affected scope or disable related features. Never keep serving stale results indefinitely just because queues lag.

Specifications must also state behavior for in-flight requests and data delivered before the cutoff. Knowledge a recipient already read cannot be recalled; requirements here govern stopping further system disclosure.

### 8.3. Measure on the consumer side

Measure from source decision to final responses nodes, replicas, caches, or contexts can emit. Monitoring queue lag is an indicator, not a substitute for measuring outcomes.

If reporting only p99, specify handling for tail outliers. A requirement permitting zero overdue exposure must block serving when past budget rather than merely alerting.

## 9. Pipelines must protect tenant, ACLs, and integrity

### 9.1. Data and metadata must travel together

Indexers need dedicated workload identities granted only approved sources and scopes. Tenants, ACLs, classifications, and active statuses must originate from trusted sources or be verified before writing.

Missing ACLs must never default to public. Invalid events must be rejected or quarantined in protected storage, never indexed under broader defaults.

If one document yields multiple chunks, every chunk must inherit proper metadata and source revisions. ACL updates or deletions must cover the whole chunk set, including chunks created by older pipelines.

### 9.2. Stale events must not resurrect data

Requirements must handle duplicates, out-of-order delivery, and retries. Stale updates must never overwrite newer ACLs; stale create events must never recreate documents after deletion.

One specification uses ordered revisions from the authoritative source covering data and relevant permissions. If content and ACLs have independent version streams, define explicit merge rules; never blindly pick the higher timestamp and assume consistency.

Deletion markers or tombstones must survive at least across the supported replay window, or pair with equivalent source reconciliation. Purging tombstones too early reopens paths for stale data to return.

### 9.3. Distinguish write acceptance from protection completion

A bulk request can fail per item. Pipelines must check individual operation outcomes, retry boundedly, and track convergence of both content and ACLs. Never mark batches complete solely because the HTTP layer returned success.

Reconciliation jobs must detect missing, extra, wrong-tenant, wrong-revision, or policy-mismatched documents. Reconciliation must never widen permissions just to make record counts match.

## 10. Caches, pagination, and direct access paths

Application response caches must separate contexts with differing permissions. Cache keys may need tenant, permission scope, policy version, normalized query, fields, and pagination options per design. Caching solely by keyword string easily leaks prior users' results to subsequent callers.

Never assume “same role” means identical permissions: two users sharing a role name can still differ in tenant, groups, per-document grants, or grant expirations.

When permissions change, apply invalidation or version/TTL mechanisms plus live checks meeting budgets. TTL alone never guarantees revocation faster than the TTL plus other latencies.

Pagination contexts, cursors, or point-in-time handles must bind to callers and scope. If contexts retain old state, cancel, refresh, or reapply current policy before returning further data per contract. Never let a cursor act as a transferable bearer credential.

Bypass paths to include in tests:

- Get-by-ID or bulk-read endpoints bypassing the search UI.
- Old index names, alternate aliases, wildcards, and post-rollover indexes.
- Dashboards, API consoles, exports, and diagnostic credentials.
- Direct access from internal networks or other workloads.
- Multi-index or cross-cluster queries if enabled.

## 11. Operational permissions, encryption, and resource limits

### 11.1. Separate identities by duty

| Identity | Illustrative permissions |
|---|---|
| Search API | Read approved serving indexes and features; no writes or admin |
| Indexer | Write updates within granted sources and indexes; no role or repository management |
| Delete/reconciliation job | Necessary task operations, audited and scoped |
| Snapshot/restore job | Separate backup/restore permissions, never used as user-serving credentials |
| Emergency admin | Time-bound privileges, strong authentication, audited per procedure |

Document read rights must never imply snapshot, clone, reindex, or alias-swap rights to open copies. Inspect real engine operations, not just role names chosen by developers.

### 11.2. Which layers does encryption protect?

Use encrypted channels and endpoint identity verification per design across client, gateway, node, pipeline, and repository connections. Protect stored data on volumes, snapshots, and copies accordingly; manage keys separately from data per operational model.

Disk encryption does not stop an account granted search access from reading data through the running engine. Encrypting fields before indexing also alters search capabilities; never claim standard encryption preserves every full-text feature.

If using transforms to search sensitive identifiers, separately assess input guessing, equality leakage, and key-use permissions. Never invent custom searchable encryption and skip cryptographic review.

### 11.3. Resources and extraction scale

Contracts should cap page size, query size, processing time, bucket counts, expensive queries, and exports. Apply quotas per tenant or workload so one customer cannot exhaust shared resources.

Rate limits do not replace authorization. One unauthorized result is still a defect even if read only once. Under overload or timeouts, never drop security filters just to return results faster.

## 12. Data deletion, reindexing, and snapshots

### 12.1. Separate deletion goals

Distinguish:

1. **Stop serving data** across all read paths within the security budget.
2. **Remove from online structures** including indexes, chunks, caches, and old copies per plan.
3. **Expire historical copies** per snapshot, queue, and backup retention.
4. **Sanitize storage media** via provable mechanisms and scope.

A successful delete call does not prove all four goals finished. Disappearing from search results does not mean physical copies and snapshots are gone.

For instance, the hypothetical system has a 60-second disclosure-stop budget and a 15-minute online-index cleanup target. Each needs separate evidence; backup deadlines must also be published separately rather than inferred from those two numbers.

### 12.2. Reindexing must enforce current policy

New indexes must not open to consumers before mappings, permissions, minimal schemas, and security checks pass. When switching aliases or routes, verify latest data, ACLs, tombstones, and access limits.

Rollbacks are security decisions too. Never revert to an old index holding revoked permissions or deleted content merely because it once worked well.

After cutover, lock serving rights on old indexes and handle them per retention. Removing an alias is insufficient if accounts can still read the index by its raw name.

### 12.3. Snapshots can retain more than search data

Snapshots can hold both data and system configuration state; see [Elastic snapshot and restore documentation](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore). Repositories require dedicated read, write, encryption, and retention controls.

Documentation on [creating and securing snapshots](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/create-snapshots) also notes sensitive data inside certain feature states. Repository read rights must never be treated as less sensitive than index read rights just because content sits in backup form.

Restores must target isolated environments, reapplying current policies and deletion/revocation decisions before serving. Inspect restored credentials, roles, aliases, and configs too; never let stale security state overwrite fixed state.

Handle retention via supported snapshot/repository mechanisms; never arbitrarily delete component files of an active repository. Specifications must state what is deleted, when, and what evidence confirms that scope.

## 13. Logging and response upon discovering leaks

Search strings can contain emails, phone numbers, names, or secrets pasted by users. Never treat queries as harmless metadata safe to log in full across proxies, analytics, and slow logs.

Audits should capture enough info for investigation: audit identity, tenant, route, policy version, decision, operation scope, and correlation ID. Retaining detailed queries or results, if genuinely required, needs its own purpose, access restrictions, duration, and sensitive handling.

Illustrative event:

```yaml
eventType: SEARCH_SCOPE_ENFORCEMENT
requesterAuditId: user-demo-8
tenantId: tenant-demo-a
policyVersion: search-policy-12
indexGeneration: tickets-v7
decision: DENY
reasonCode: AUTHORIZATION_STATE_TOO_OLD
correlationId: trace-demo-573
```

When discovering over-indexed data or wrong-scope responses, procedures must:

- Block affected serving paths and revoke relevant credentials as needed.
- Identify impacted indexes, generations, snapshots, caches, and export streams.
- Preserve controlled evidence before running steps that erase traces.
- Fix root causes, sanitize or rebuild indexes, and verify invariants before reopening.
- Assess already-delivered responses; fixing current indexes does not recall data that already left the system.

## 14. Verifiable sample security requirement set

| ID | Requirement | Risks and evidence |
|---|---|---|
| SEARCH-01 | Each search profile has an allowlist of stored, indexed, returned, and aggregated data; schema changes require review | R2, R8; mappings, indexer output payloads, canary data |
| SEARCH-02 | Every read path enforces tenant and policy from trusted identity; clients cannot select broader scopes | R1; effective permission checks and tampered query/tenant/index cases |
| SEARCH-03 | Hits, snippets, suggestions, counts, and aggregations enforce identical disclosure policy; non-compliant features stay disabled | R1, R2; test each enabled feature and API |
| SEARCH-04 | Permission metadata has verified provenance and revision; missing or invalid metadata causes quarantine/denial | R4; missing, spoofed, and mistyped payload tests |
| SEARCH-05 | Source permission revocations or deletions halt forbidden disclosure past published budget, including caches and old contexts | R3; end-to-end timing across nodes and dependency faults |
| SEARCH-06 | Duplicate, out-of-order, and replayed events never restore revoked permissions or deleted data | R3, R4; state checks across retries, replays, and restarts |
| SEARCH-07 | Search-serving identities lack write, security-admin, snapshot, or copy-creation privileges outside duties | R5; audit merged permissions and attempt forbidden actions |
| SEARCH-08 | Caches and cursors bind to permission context; never share results across distinct scopes | R1, R3; identical queries across users/tenants and post-revocation |
| SEARCH-09 | Reindex, cutover, and rollback use only generations compliant with current policy | R6; verify permissions pre-cutover, post-cutover, and on rollback |
| SEARCH-10 | Deletion, retention, and restore cover indexes, chunks, old copies, staging, and snapshots per published scope | R3, R6; deletion/restore drills and retention records |
| SEARCH-11 | Sensitive queries and outputs are excluded outside approved telemetry; audits protect access decisions | R8; check proxies, engine, app, error queues, log configs |
| SEARCH-12 | Quotas and query/export limits exist; overload never bypasses security policies | R7; load and fault tests with permissioned test data |

A detailed specification for the revocation budget might be:

```yaml
id: SEARCH-05
asset: support-ticket-search
trigger: Authoritative source commits access revocation
startTimestamp: sourceCommitTime
maximumDisclosureDelaySeconds: 60
coverage:
  - Search hits and snippets
  - Counts and approved aggregations
  - Application cache and existing pagination contexts
  - Every online serving generation
failureBehavior: Deny affected scope if freshness cannot be proven
evidence:
  - End-to-end revocation test
  - Cache and pagination revocation test
  - Delayed-event and dependency-failure test
owner: search-platform
```

This requirement is achievable only when the architecture has mechanisms to enforce budgets and block serving when necessary. Adding `sourceRevision` to the index without checking it anywhere creates zero freshness guarantee.

## 15. Boundary-accurate test matrix

These are test design criteria, not QA results of a specific implementation. Use synthetic data and authorized accounts in test environments.

| Scenario | Expected outcome |
|---|---|
| Same keyword matches docs in tenants A and B; caller belongs only to A | Receives only data and signals permitted for A per contract |
| Client alters tenant, index name, wildcard, or field | Scope does not expand; invalid requests rejected |
| Caller holds multiple overlapping roles | Effective permissions still honor approved profile |
| Sensitive field absent from UI yet requested via another API | Cannot read or query out of contract |
| Canary keyword exists only in restricted document | Absent from snippets, suggestions, and forbidden statistics |
| Invoke get, multi-get, multi-search, export, or other enabled routes | Identical permission guarantees at corresponding enforcement points |
| Revoke permission while requests and cursors are active | Zero forbidden data emitted after specified cutoff |
| Edit sensitive content while keeping document read access | No stale snippets returned outside version contract |
| Queue lags, policy fails, or ACL metadata missing | Never falls back to unfiltered results or public access |
| Stale update event arrives after deletion or revocation | Never resurrects document or old ACL |
| Two users run identical keyword with different document rights | Never receive each other's cached responses |
| Cutover and rollback across old index | Never serve a generation violating current policy |
| Restore snapshot predating deletion decision | Reapply decisions before opening serving |
| Expensive query or export exceeding quotas | Bounded per contract without dropping security checks |
| Audit telemetry across both success and failure cases | No credentials or off-policy content in logs |

Do not check HTTP status codes alone. Inspect response bodies, highlights, counts, buckets, caches, contexts, actual index documents, and direct APIs. An empty UI response does not prove the search engine lacks a bypass read path.

For cross-tenant anti-inference requirements, test cases must match the signal being hidden. Testing one canary via one query is only partial evidence; it does not prove every possible inference channel is closed.

## 16. Common specification mistakes

- **Protecting only the source database.** Overlooks the search copy and its separate lifecycle.
- **Hiding fields in the UI is enough.** Fails to check `_source`, alternate APIs, highlights, subfields, and aggregations.
- **Adding client-sent tenant filters.** Lacks trust boundaries stopping scope tampering.
- **Post-filtering hits after searching everything.** Leaves metadata and signals computed over unauthorized data.
- **Assuming permission revocation means the queue catches up later.** Lacks budgets or serving blocks when lag grows too large.
- **Sharing admin credentials with search accounts.** Expands read, tamper, and export blast radius on compromise.
- **Treating reindex and restore as purely operational tasks.** Ignores reintroducing old policies and deleted data.
- **Assuming delete success removes data everywhere.** Fails to separate stopping serving, online cleanup, and copy retention.

Search index protection requires treating every search result and signal as a data disclosure. Good requirements state what data may be indexed, permission scope at disclosure time, staleness limits, and behavior when those conditions cannot be proven. Only from those invariants should architectural mechanisms and acceptance evidence be selected.
