# Data in Caches and Search Indexes

> **Chapter:** Storage and Retention  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy across the entire personal data lifecycle, from purpose specification, collection minimization, transparency, and data subject rights to Privacy by Design, sharing governance, retention, deletion, and impact assessment.  
> **Focus:** **Personal data copies in caches and search indexes**, their retention lifetimes, access controls, invalidation and propagated deletion, risks of stale data reappearing during sync/reindex/restore, and practical verification methods without overclaiming.

## Learning Objectives

After completing this lesson, learners can:

1. Explain why **caches** and **search indexes** are data stores requiring privacy governance, even when called “acceleration layers” or “derived data”.
2. Distinguish **TTL, cache eviction, invalidation, delete, index refresh, tombstone, compaction/segment merge, snapshot expiration, and physical eradication**, understanding the limits of each state.
3. Map personal data flowing through **browsers, service workers, CDNs, application caches, Redis/distributed caches, search engines, replicas, and snapshots**.
4. Define purpose, row/field scope, retention, source of truth, owner, and deletion triggers for each layer.
5. Design cache keys, namespaces, authorization, and cache-control headers to curb **cross-user, cross-role, and cross-tenant data exposure**.
6. Design search indexes using **field allowlists, tenant/subject scoping, permission-enforced filters, and sensitive-data limits**, recognizing UI hiding never secures an index.
7. Build flows for **update/delete/access revocation → outbox/CDC/events → invalidation/delete → reconciliation**, handling retries, DLQs, late events, and permission changes.
8. Prevent deleted or expired data from **resurrecting** via reindexing, stale cache refills, event replays, or snapshot restores.
9. Handle data subject rights, withdrawals, legal holds, and purpose-specific retention without improperly deleting obligated data or retaining indefinitely due to a cache.
10. Establish audits, internal SLOs, tests, and practical scenarios for an online learning SaaS system.

## 1. A Learner Changed Their Name, Yet Search Still Shows the Old Name

A hypothetical online learning platform, **LearningHub**, lets learners edit their display name. Learner A changes from their old name to a new name. The profile API reading from the primary DB returns the new name, yet:

- The instructor search bar still suggests A's **old name**.
- A class-roster page served from cache returns an old email.
- A support tool reading the application cache still shows a phone number removed from the profile.
- The search index holds a record from before the update.
- Search snapshots and a reindex job can still restore the old version.
- The CDN caches images or certificates whose metadata holds the previous name.

Engineering says: “Wait for the TTL to expire.” That claim holds only **within a cache having exact TTL and read mechanics as assumed**. It fails to prove:

- The search index processed the edit event;
- stale data stopped appearing in autocomplete;
- no other cache layer exists with a longer TTL;
- no user devices hold stale cached responses;
- stale data was removed from all snapshots and backups;
- old events will not recreate the entry after TTL expiry.

> **Key point:** Caches and search indexes must be treated as **distinct data-processing targets in the privacy lifecycle**. Updating or deleting data at the primary source is necessary, yet insufficient to conclude all copies match the new decision.

## 2. How Do Caches and Search Indexes Differ?

### 2.1. Caches

**Caches** store results or data to cut latency, query cost, or service dependencies. Caches may reside in RAM, disk, browsers, CDNs, key-value stores, or third parties.

Examples:

- HTML/JSON for progress dashboards.
- Serialized learner profiles.
- Course query results.
- Sessions and login permissions.
- Avatars and certificate PDFs.
- Computed grades or reports.

Caches drop entries via **TTLs, memory eviction, data changes, purge commands, or application events**. Not every cache enforces guaranteed TTLs, and eviction does not equal secure deletion in underlying storage.

### 2.2. Search Indexes

**Search indexes** organize data for full-text search, filtering, sorting, autocomplete, and fast analytics using structures like inverted indexes, postings, doc values, stored fields, segments, and replicas. An indexed document is typically a **copy or derived representation** of operational data.

Example search document:

~~~json
{
  "tenant_ref": "school-a",
  "learner_ref": "learner-24",
  "display_name": "Sample Learner",
  "course_refs": ["course-101"],
  "completion_status": "IN_PROGRESS",
  "last_activity_period": "2026-11"
}
~~~

This is synthetic educational data. Even with just these fields, the document remains **personal data** because `learner_ref` or attribute combinations can identify an individual.

### 2.3. Key Differences

| Dimension | Cache | Search Index |
| --- | --- | --- |
| Primary purpose | Speed up lookups/responses | Search, autocomplete, filtering, ranking/aggregation |
| Nature | Raw records or serialized responses | Indexed documents, analyzed fields, search structures |
| Freshness | May go stale per TTL/invalidation | May lag due to indexing/refresh/replication |
| Update operations | Invalidate, overwrite, refresh entry | Index/update/delete document and refresh |
| Retention mechanics | TTLs, eviction, persistence, snapshots | Index lifecycles, update/delete, snapshots/backups, segment merges |
| Specific risks | Cache poisoning, key collisions, cross-user responses | Autocomplete, counts/facets, stored fields, search leaks, reindexing |
| Access checks | At cache lookup and/or response serving | At query/search, document fetch, and index admin |
| Data deletion | Delete entry + linked persistence/copies | Delete document + linked copies/snapshots/reindex sources |
| Resurrection risk | Cache refill from stale source | Reindex/CDC/replay from stale source |

**Not all caches use Redis; not all search engines use Elasticsearch/OpenSearch.** General principles still apply, while exact commands, refresh windows, and deletion semantics must match your deployed product and version.

## 3. Why Copies “Just for Optimization” Remain Personal Data

A copy constitutes personal data whenever it carries **direct identifiers, linkable codes, behavioral traits, or identifying combinations**. Sitting in a cache or index does not change that nature.

### 3.1. Easily Overlooked Examples

- Cache key `user:email@example.test:progress` exposes the email directly in the key name.
- Redis value embeds `internal_support_note` even though the UI only needs course status.
- CDN access logs record IPs and learner certificate URLs.
- Search index holds names, classes, and grades.
- `did-you-mean` suggestions leak learner names outside authorized scope.
- Query logs record staff searching a specific learner's name.
- Search click analytics link searchers to searched learners.
- Index holds `deleted=false` and `tenant_id`, yet one query omitting filters leaks records.

### 3.2. Derived Data Does Not Lose Identifiability Automatically

Tokenizing, stemming, hashing, normalizing, or generating vector embeddings from learner data **does not prove anonymization**. Such structures still enable retrieval or inference about individuals and require real linkability assessments.

### 3.3. “We Don't Use It as Source of Truth” Is Not an Exemption

Data that remains readable, serves responses, or can be restored from snapshots still requires governing **purpose, retention, permissions, and end-of-life handling** within applicable scope.

## 4. How Storage Limitation Applies to Caches and Indexes

**Storage limitation** forbids keeping identifiable personal data **longer than necessary for processing purposes**, under applicable law and conditions. In GDPR, Article 5(1)(e) states this directly; specific conditions apply to longer-retention cases and must be evaluated per activity.

For caches and indexes, answer:

1. **Purpose:** which feature does the cache accelerate? Which business search does the index serve?
2. **Data scope:** is a full entity needed, or only a minimal field subset?
3. **Source linkage:** where do the source of truth and authoritative privacy decisions live?
4. **Necessary duration:** how long should entries/documents live, and which triggers refresh them?
5. **Permissions:** who may read/search, by tenant, class, case, and role?
6. **Change events:** name edits, account erasure, consent withdrawal, role revocation, legal holds, purpose end.
7. **End actions:** invalidate, purge, delete document, minimize fields, drop index generation, or other procedures?
8. **Copies:** replicas, snapshots, cache persistence, CDN, browsers, vendors.
9. **Evidence:** how are end actions measured/verified, and within what scope?

### 4.1. TTL Is a Tool, Not a Retention Policy

A 24-hour cache TTL may be appropriate **if approved for a specific purpose and risk**, yet there is no universal “24-hour” rule. If a learner updates their email or loses access, waiting out a TTL may be unacceptable; use **event-driven invalidation** or point-of-read authorization checks.

### 4.2. Indexes Often Outlive Cache Entries

Search documents for active courses may remain while courses run. Once courses end or profiles lose their purpose, assess **stripping fields, removing from search, deleting documents, or restricting access** rather than merely waiting for index rollover.

### 4.3. Discoverability Is Its Own Risk

A DB record behind strict authorization is hard to stumble upon. Once placed in an autocomplete index, callers may discover **the existence** of a learner or sensitive status. Storage limitation combines with **purpose, minimization, and authorization** to curb such exposure.

## 5. Data Map: From Source to Every Cache and Search Copy

~~~mermaid
flowchart LR
    USER["Learner / Instructor / Support"] --> API["Authorized API"]
    API --> PRIMARY[("Profiles / Progress<br/>Source Database")]
    PRIMARY --> OUTBOX["Change Events / Outbox"]
    OUTBOX --> BUS["Broker / Retry / DLQ"]
    BUS --> SEARCH[("Search Index<br/>Primary + Replicas")]
    BUS --> CACHE["Invalidation Consumer"]
    API --> APP[("Application / Redis Cache")]
    API --> CDN["CDN / Edge Cache"]
    USER --> BROWSER[("Browser / Service Worker<br/>Local Cache")]
    APP --> API
    CACHE --> APP
    CACHE --> CDN
    SEARCH --> API
    PRIMARY --> BACKUP[("DB Backups / Snapshots")]
    SEARCH --> SNAP[("Search Snapshots")]
    APP --> PERSIST[("Cache Persistence / Snapshots")]
    POL["Retention + Rights Policy"] --> DEL["Deletion / Reconciliation Orchestrator"]
    DEL --> PRIMARY
    DEL --> APP
    DEL --> SEARCH
    DEL --> CDN
    DEL --> BUS
    DEL --> AUD[("Minimal Audit + Exceptions")]
    SNAP --> REST["Restore / Reindex Controls"]
    BACKUP --> REST
    REST --> POL
~~~

This diagram is a **logical map**; not every system uses all components. User-device and vendor paths must be added per actual data maps.

### 5.1. Four Layers Always Worth Inventorying

**Storage layer:** cache stores, document indexes, replicas, snapshots, data files.  
**Transport layer:** outbox, CDC, event brokers, DLQs, batch APIs, ETL.  
**Serving layer:** REST, GraphQL, search, autocomplete, dashboards, exports, CDNs.  
**Governance layer:** deletion jobs, logs, policies, vendor consoles, backup/restore.

### 5.2. Ask “When Are Copies Created?”

Caches typically populate on the first read request. Search indexes populate via backfills or reindexing. Some copies appear only during **rare events** like failovers or report exports—still include them in the inventory.

### 5.3. Check Failure Paths, Not Just Happy Paths

Data copies into **error logs, traces, dead-letter messages, and debug snapshots** when normal paths fail. Retention schedules must cover these layers too.

## 6. Cache Types and Their Control Points

| Layer | Example | Privacy Risk | Required Controls |
| --- | --- | --- | --- |
| Browser HTTP cache | `/me/profile` response | Shared devices; another user reads stale data | Proper `Cache-Control`; avoid caching sensitive data undesignedly |
| Service worker | Offline progress | Data lingers after logout / account switch | Per-account namespaces, logout cleanup, offline policy |
| Local storage / IndexedDB | Drafts, offline courses | Persists across sessions and devices | Retention/clear strategy, encryption where appropriate |
| CDN / reverse proxy | JSON or certificate files | Serves one user's response to another | `private`/`no-store` by content, `Vary`/keys, proper auth |
| API / application cache | Profile/progress DTOs | Keys missing tenant/role; stale permissions | Scoped keys, TTLs, event invalidation |
| Redis / Memcached | Sessions, authz decisions | Revoked grants stay valid; PII in keys/values | TTL/invalidation/revalidation, access controls |
| Query cache | DB/BI query results | Out-of-scope aggregates; stale reads | Proper scoping, invalidation, aggregate controls |
| Search result cache | Search hits, facets, counts | Cross-user hits; stale deleted records | Scoped queries, index/policy-aligned invalidation |
| Image/media cache | Avatars, thumbnails, certificates | Old files remain fetchable | Storage lifecycles, cache purges, recipient controls |
| Vendor/client SDK cache | Buffered events, telemetry | Events from ended purposes send late | Purpose gating, buffer deletion, consumer validation |

**This table classifies by function**, without claiming every product shares identical cache semantics.

### 6.1. Private Data Caching Differs from Public Asset Caching

Public course catalogs may cache freely at CDNs, while responses holding **grades, emails, or learner notes** need distinct policies. “Same endpoint domain” does not create shared public scope.

### 6.2. Staff Data Also Needs Governance

Support agent sessions, audit metadata, and admin permission caches involve employee data and grant access to learners. Protect both staff and learner privacy.

## 7. Cache Keys: Information Leaks and Cross-User Mixing

### 7.1. Dangerous Key Examples

~~~text
progress:{course_id}
profile:{learner_id}
report:{tenant_id}
user:{email}:last_login
~~~

Whenever a response depends on **caller, tenant, role, or time**, an overly generic key can serve one person's data to another. Keys containing emails or phone numbers also leak identifiers inside Redis dashboards, logs, and monitoring.

### 7.2. Key Construction Principles

A key may need verified components:

- Service and schema/cache version.
- Server-verified tenant.
- Opaque resource identifier without direct PII.
- View/field-set identifier.
- Role or authorization scope when cached responses depend on privileges.
- Purpose or data state where applicable.
- Data/policy version for invalidation.

~~~text
cache_key = hash(
    service,
    verified_tenant,
    resource_reference,
    approved_view_id,
    policy_version,
    effective_scope_version
)
~~~

This is a **pattern**. Packing scopes into keys does not make caching safe if the API **skips authorization checks at read time**.

### 7.3. Cache Raw Data or Cache Responses?

**Caching projected responses** boosts performance, yet each role/tenant has a distinct field allowlist. Shared caches must reflect **permission differences** in both keys and invalidation.

**Caching source data** allows internal reuse, yet requires tightly permissioned storage and **re-authorizing/re-projecting** before responding; never let caches become a bypass around DB/API checks.

### 7.4. Yesterday's Valid Key Can Be Wrong Today

Instructor T loses access to `CLASS-7`, yet cached responses T previously viewed remain. If the API checks only “cache hit” and returns data, revocation fails. Re-verify current permissions or ensure permission-driven invalidation matches assessed risk.

## 8. TTL, Eviction, Expiration, and Invalidation Are Different

| Term | What Usually Happens | What Must Not Be Assumed |
| --- | --- | --- |
| **TTL** | Entry expires per cache mechanics | All copies were physically wiped immediately |
| **Eviction** | Cache drops entry due to memory/algorithm | Full retention policy is satisfied |
| **Lazy expiration** | Expired entry removed when accessed/swept | Bytes vanish at exact expiry second |
| **Proactive expiration** | Background job sweeps expired entries | Backups/persistence expired too |
| **Invalidate** | Marks entry unusable or deletes key | Source, index, and browser cache updated |
| **Overwrite** | Replaces entry value | Old value gone from snapshots/logs |
| **Purge** | Requests removing copies via system API | All edges, devices, and downloads recalled |
| **Reauthorize** | Verifies permissions before returning | Cached data fulfills retention limits |

### 8.1. TTL Alone Does Not Satisfy Rectification/Erasure Rights

When a user updates their name, avoid showing the old name for extended periods due to long TTLs if features/laws require timely updates. Pair **event-driven invalidation** with TTLs as a safety net.

### 8.2. Do Not Rely on Just One Clock

Data may carry:

- `created_at`.
- `source_updated_at`.
- `cached_at`.
- `expires_at`.
- `last_read_at`.
- `policy_version`.

Never let `last_read_at` extend retention forever when the purpose binds to the original event. “Sliding expiration” requires clear rationale and hard bounds.

### 8.3. Expired Entries Can Persist on Disk

Some cache engines write snapshots or append-only logs holding stale values. Deleting keys in memory does not prove persistence/backup copies were cleaned; verify actual product behavior.

## 9. HTTP Cache-Control for Personal Data

HTTP headers guide browser and intermediary caches, yet never replace authentication, authorization, or non-browser data governance.

### 9.1. Illustrative Sensitive Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Vary: Authorization

{
  "course_id": "course-101",
  "completion_status": "COMPLETED"
}
~~~

This is illustrative only. `Cache-Control: no-store` instructs compliant HTTP caches not to store responses/requests; it **does not purge previously stored entries**, stop screenshots/downloads, or guarantee custom clients obey it.

### 9.2. Directives to Understand

| Directive / Concept | General Function | Warning |
| --- | --- | --- |
| `no-store` | Instructs compliant caches not to store request/response per HTTP semantics | Not a purge command for existing copies |
| `private` | Permits private caching only per HTTP rules, blocking shared caches in that scope | Does not mean data is “never written to disk” |
| `no-cache` | Cache may store yet must revalidate before reuse per semantics | **Not synonymous with `no-store`** |
| `max-age` | Duration response is considered fresh | Does not replace underlying deletion policies |
| `s-maxage` | Freshness lifetime for shared caches per HTTP semantics | Dangerous if wrongly set on personal responses |
| `Vary` | Specifies headers selecting cached variants | Has limits; never replaces authorization |
| ETag / conditional requests | Helps check whether content changed | Assess privacy risk of ETags/metadata too |

### 9.3. Never Apply One Header Across All Endpoints

Public assets may use long caching; personal profiles or tokens require stricter policies. **Classify endpoints by data category and action**, never setting domain-wide `max-age=3600` for speed.

### 9.4. Test Real Proxies and CDNs

Passing unit tests on response headers does not prove CDNs enforce private/bypass caching properly. Test **cache keys, hit/miss statuses, purges, cookies/headers, edge logs, and permissions** in production-equivalent setups.

## 10. Redis and Distributed Caches: Technical Examples

Redis is a common key-value cache. These examples show TTL and invalidation; exact guarantees depend on version, cluster/persistence mode, and deployment.

### 10.1. Setting an Expiring Entry

~~~text
SET learner-view:example-key "approved-serialized-view" EX 600
TTL learner-view:example-key
~~~

`EX 600` is strictly an **illustrative number explaining syntax**, not a recommended retention policy. Pull real durations from approved configs/policies aligned with data type, permissions, and freshness needs.

### 10.2. Invalidating on Data Change

~~~text
DEL learner-view:example-key
~~~

`DEL` removes the key from the active keyspace under Redis semantics, yet does not prove **snapshots, persistence logs, replicas, client caches, or telemetry logs** cleared the info.

### 10.3. Additional States to Verify

- Is Redis memory-only or using RDB/AOF persistence?
- Are replicas, Sentinel, clustering, or backups active?
- Do evicted keys persist in snapshots?
- Do keys or values contain direct PII?
- Who can run `SCAN`, dump data, or access consoles?
- Are keys lacking TTLs detected and reviewed?
- Does the eviction policy alter behavior unexpectedly?
- Does an in-process app cache sit in front of Redis?
- Can cache misses regenerate entries from stale sources?

### 10.4. Avoid Uncontrolled Pattern Scans/Deletes in Production

Prefix-scanning deletions affect performance, concurrency, permissions, and risk wiping the wrong tenant. Prefer **namespaced keys, version/generation prefixes, event-driven invalidation, or scoped key indexes** suited to your architecture.

## 11. Browsers, Offline Caches, and Service Workers

On web/mobile, data persists off-server in **browser caches, Cache Storage, IndexedDB, local/session storage, or app memory**.

### 11.1. Typical Privacy Scenarios

- Learner A logs out, Learner B logs into the same device, and the offline screen still shows A's data.
- A's certificate caches under a URL unlinked to its owner.
- Service worker uses cache-first for `/api/me/progress` without checking session state.
- Local storage retains old emails and tokens after account closure.
- Analytics events buffered offline send after the user withdrew consent.
- PWA update fails to migrate/clear legacy cache schemas.

### 11.2. Balancing Offline Features and Privacy

**Offline learning** can be a valid need, requiring:

- Minimal data and clear purpose for offline mode.
- Per-account/tenant and per-device namespacing.
- Authentication/authorization checks when opening sensitive offline data where supported.
- Explicit offline retention limits or expiry conditions.
- Cleanup on logout, account switch, access revocation, or disabling offline mode.
- Device-level data protection aligned with threat models.
- Honest communication of limits when devices stay offline during deletions.

### 11.3. Never Promise Instant Wipe on Offline Devices

Servers record deletion requests and block future sync, yet an offline device retains its local copy until reconnecting. Implement **local expiry, state checks on next reconnect, and device security policies**, disclosing limits accurately in responses.

## 12. CDNs, Edge Caches, and Shared-Cache Leaks

CDNs distribute copies across edges serving shared URLs. Without separating public and personal content, one user's response can be cached and served to another.

### 12.1. Common Mistakes

- Personal responses marked `public`.
- Cache keys built solely from URLs lacking user/tenant context.
- CDNs stripping or ignoring key headers.
- Query strings holding guessable user IDs on unauthenticated endpoints.
- CDNs caching export downloads via tokenized links and logging URLs.
- Purging one URL while query/version variants remain cached.
- Other edge nodes or browsers retaining stale artifacts.

### 12.2. Controls

- Avoid caching sensitive responses in shared caches unless tightly permissioned by design.
- Set per-resource `Cache-Control`.
- Never let cache hits bypass API authorization.
- Keep personal data out of URLs, filenames, headers, and logs.
- Tie purges/invalidations to permission and data changes.
- Test multi-region edges, stale responses, and error paths.
- Assess storage locations and retention of CDN logs/caches where obligated.

### 12.3. “Purge Success” Does Not Erase Downloaded Files

A file already downloaded, previewed, or saved offline by a recipient cannot be recalled by a CDN purge. **Distinguish edge-serving purge from deleting every downstream copy.**

## 13. Search Indexes: Documents Are More Than API JSON

Search engines like **Lucene-based systems** store content across multiple internal structures. Deleting a document from search results **does not automatically wipe underlying bytes from all segments, replicas, or snapshots immediately**.

### 13.1. Internal Structures That May Exist

| Structure | Purpose | What to Assess |
| --- | --- | --- |
| Stored fields / `_source` equivalent | Returns documents/values to apps | Does it retain sensitive fields unneeded for search? |
| Inverted index / postings | Searches terms/values in docs | Are sensitive fields indexed even if not returned? |
| Doc values | Filtering, sorting, aggregation | Can sorting/facets/counts leak hidden values? |
| Term dictionary | Token lookup for queries | Are identifying fields unnecessarily tokenized? |
| Replicas/shards | Availability and distributed search | Propagating updates/deletes and access controls. |
| Segments | Physical engine storage units | Deletes may mark records until segment merges/engine cleanup occur. |
| Translog / WAL equivalent | Crash recovery of recent writes | Separate retention/copies; verify per product. |
| Snapshots/backups | Index recovery | May hold pre-deletion states. |
| Search/result caches | Query acceleration | May serve stale/out-of-scope data if keys/policies fail. |
| Reindex pipelines | Rebuilds documents from sources | Can resurrect data if sources/conditions are stale. |

Exact structure names **do not apply identically across all search engines**. Check your actual engine version's docs on deletions, refreshes, merges, snapshots, and persistence.

### 13.2. “Not Returning a Field” Differs from “Not Storing a Field”

An app may strip `staff_private_note` from API JSON while still storing it in `_source`/stored fields. Admins, snapshots, or other endpoints could still read it. Minimization recommends **never indexing or storing fields unneeded for search**.

### 13.3. Multiple Ways One Document Gets Used

Beyond basic search, indexes power:

- Autocomplete and suggestions.
- Facets and aggregations.
- Sorting and filtering.
- Related content and ranking.
- Search highlights/snippets.
- Exports or BI connectors.
- Search logs and personalized query histories.

Each use case requires assessing **permissions, field scopes, and retention** individually.

## 14. Purpose-Based Search Schemas: Never Serialize Whole Entities

### 14.1. Dangerous Pattern

~~~text
indexDocument = JSON.serializeEntireLearnerEntity(databaseRow)
searchEngine.upsert(indexDocument)
~~~

If the entity later gains verification emails, private notes, or sensitive attributes, the index starts storing them unreviewed.

### 14.2. Minimal Document per Use Case

Example for instructors searching learners in **assigned classes**:

~~~json
{
  "tenant_ref": "school-a",
  "class_ref": "class-7",
  "learner_ref": "learner-24",
  "display_name": "Sample Learner",
  "enrollment_state": "ACTIVE",
  "search_schema_version": "2.0",
  "source_revision": 18
}
~~~

Check whether real names are even needed for that role vs. IDs/aliases, and **who may search**. Having `tenant_ref` in the document protects nothing if queries omit verified class relationships.

### 14.3. Enforce Allowlists on Both Write and Read

- **Write allowlist:** only approved fields enter the index.
- **Index mapping:** specify which fields are searchable, filterable, sortable, and stored.
- **Read projection:** return only fields permitted to the caller.
- **Query authorization:** enforce row/tenant/relationship filters on every request.
- **Data-classification review:** adding new fields triggers purpose and retention reviews.

### 14.4. Full-Text Can Leak Unintended Content

If Support needs to search error codes while the index ingests full ticket bodies holding emails/private notes, searches can expose content to unauthorized roles. **Split indexes by purpose/data category**, index fewer fields, or restrict queries to authorized services.

## 15. Search Access Control: Enforce on Results and Suggestions Alike

Search indexes often span tenants and roles; a query missing filters leaks out-of-scope records.

### 15.1. Check Pattern

~~~text
function searchLearners(actor, query, classRef):
    authContext = requireCurrentAuthenticatedActor(actor)
    verifiedScope = resolveClassesAssignedToActor(authContext)

    if classRef not in verifiedScope:
        return NOT_AUTHORIZED

    result = searchEngine.query(
        tenant = authContext.verifiedTenant,
        class = classRef,
        term = validateSearchTerm(query),
        fieldSet = approvedInstructorSearchFields
    )

    return projectAndRecheckIfRequired(result, authContext)
~~~

Production designs must verify **whether authorization runs at the search layer or service layer**, how role assignments sync, and how index lag is handled. Never trust client-supplied `tenant_id`, `role`, or `class_id` as proof of authorization.

### 15.2. Suggestions Are Disclosures Too

An `/autocomplete?q=Lan` endpoint can disclose learner names, enrollments, or account existence. Enforce permissions **matching the sensitivity of disclosed data**, never skipping checks because only ten characters return.

### 15.3. Filters and Sorts Can Expose Hidden Fields

A caller barred from reading `score` who can query `score > 95` or sort by `risk_label` can infer hidden values. **Filter/sort/aggregation permissions** must align with field policies.

### 15.4. Scope Search Result Caches

Sharing search result caches across roles risks serving admin hits to ordinary learners. Factor policies, roles, tenants, and assignments into cache keys and serving checks.

## 16. Autocomplete, Facets, Counts, and Re-identification Risks

Even after a profile disappears from detail hits, secondary APIs can leak it.

| Leak Vector | Example | Mitigation |
| --- | --- | --- |
| **Autocomplete** | Deleted name persists in suggest dictionary | Scoped suggestion rebuild/invalidation |
| **Facet counts** | One-learner class with sensitive attribute | Enforce small-cell thresholds and aggregate controls |
| **Total hits** | Search returns `1 hit` even if detail view blocks | Apply row filters before counting; consistent errors |
| **Snippets/highlights** | Private notes appear in preview snippets | Field allowlists; disable/limit highlights |
| **Spell correction** | Query suggestions expose deleted proper names | Curate suggestion corpus inputs |
| **Ranking** | Sorting by secret score reveals signal | Restrict ranking features/fields and sort rights |
| **Search analytics** | Query logs retain learner-name searches long-term | Separate retention for query logs |
| **Cached reports** | Stale dashboards keep old rosters/scores | Invalidation, scoping, TTL, storage lifecycles |

### 16.1. Dropping Email Is Not Anonymization

Facets on rare courses or tiny classes still permit identification. **Aggregates require combination/differencing checks**, never automatic privacy exemptions just for lacking direct IDs.

### 16.2. Deletion Must Include Derived Suggestions

Autocomplete often builds from query logs or older indexes. Deleting a document may leave suggestion corpora intact. Track **derived indexes** as explicit deletion targets.

## 17. Differences Between Search Update, Delete, Refresh, and Physical Cleanup

This distinction is frequently misunderstood during compliance audits.

### 17.1. Update

Updating a document writes a new representation and logically marks the old one superseded per engine internals. **Never assume old version bytes were instantaneously overwritten.**

### 17.2. Delete

A delete operation hides the document from search hits once refresh/visibility applies. However:

- Unsynced **replicas** or in-flight requests may still see it.
- Old segments may keep data until merges/compaction run.
- Snapshots/backups may retain earlier versions.
- Query caches/suggestions may hold stale hits.
- Other indexes or aliases may still hold the document.
- Data pipelines may re-ingest the document afterward.

### 17.3. Refresh

In many search engines, refresh makes recent changes **searchable**; it **does not prove physical removal from all segments or snapshots**. Check your exact engine and version semantics.

### 17.4. Force Merge / Compaction

Some engines merge segments to purge deleted document markers. **Never treat force merge as mandatory for every erasure request** or trigger it recklessly in production; it carries heavy ops costs and never cleans snapshots, sources, or external copies.

### 17.5. Milestones to Separate

~~~text
DELETE_REQUESTED
    -> SEARCH_DELETE_ACCEPTED
    -> SEARCH_VISIBILITY_VERIFIED
    -> REPLICAS_AND_ALIASES_CHECKED
    -> SNAPSHOT_LIFECYCLE_EVALUATED
    -> SOURCE_REINDEX_GUARD_VERIFIED
    -> RETENTION_TASK_VERIFIED_IN_DEFINED_SCOPE
~~~

**No single step in this chain proves every copy everywhere has vanished.**

## 18. Search Engine Lifecycles: Rollover, Aliases, and Snapshots

Search clusters commonly use index generations, read/write aliases, time-partitioned indexes, and snapshots.

### 18.1. Rollover Does Not Delete Old Data

Creating `learners-v4` and pointing `learners-current` to v4 does not delete `learners-v3`. Old indexes remain queryable directly, captured in snapshots, or read by other jobs.

### 18.2. ILM/ISM and Retention

Engines offer index lifecycle management, yet require verifying:

- Which indexes fall under policy.
- Rollover/delete conditions.
- Whether data is time-partitioned or mixed across timeframes.
- Whether legal holds or other purposes share the index.
- Snapshots/replicas and warm/cold tiers.
- Whether deleting an index destroys data still under retention duties.
- Who may alter policies and what requires review.

**Index-level retention** suits time-series logs, yet fails when one individual must be deleted from an index holding other active records.

### 18.3. Aliases Can Hide Legacy Indexes

Apps reading the active alias won't see old indexes, yet admins, tools, or reindex jobs still can. Inventory **every index generation** and access path, not just API aliases.

### 18.4. Snapshots Are Separate Copies

Deleting live documents or indexes does not delete existing snapshots. Snapshot lifecycles and restores belong inside **retention schedules and exception reviews**; never assume selective per-doc deletion inside snapshots.

## 19. CDC, Outbox, and Event-Driven Invalidation

To sync primary stores, caches, and search, systems use events or CDC (*change data capture*). Designs must define **the source of truth and triggering events**.

~~~mermaid
sequenceDiagram
    participant U as User / Rights Workflow
    participant API as Application API
    participant DB as Authoritative DB
    participant OUT as Transactional Outbox
    participant BUS as Broker + Retry
    participant CC as Cache Invalidation
    participant IDX as Search Indexer
    participant AUD as Reconciliation & Audit

    U->>API: Edit / Delete / Revoke access per conditions
    API->>DB: Commit data/permission state
    DB->>OUT: Write event in same logical transaction
    OUT->>BUS: Publish event with ID/revision
    BUS->>CC: Invalidate scoped keys/views
    BUS->>IDX: Update/Delete document with new version
    CC-->>AUD: Per-cache outcome / exception
    IDX-->>AUD: Search-visible outcome / exception
    AUD->>DB: Reconcile policy and revision
    AUD-->>API: Bounded outcome and open gaps
~~~

### 19.1. Why Outbox Helps

If the DB commits yet the app crashes before publishing, caches/indexes go stale. Transactional outbox or equivalent delivery guarantees **close the gap between commit and change broadcast**. You still must handle duplicates, ordering, retries, and downstream tracking.

### 19.2. Events Need Enough Context Without Excess PII

An event like:

~~~json
{
  "event_id": "evt-example-091",
  "aggregate_type": "learner_profile",
  "tenant_ref": "school-a",
  "resource_ref": "learner-24",
  "source_revision": 47,
  "event_type": "PROFILE_UPDATED",
  "changed_field_categories": ["display_name"],
  "policy_version": "2026.11",
  "occurred_at": "2026-11-30T03:00:00Z"
}
~~~

avoids pushing full emails, grades, or notes to every consumer when authorized consumers can read trusted sources as needed.

### 19.3. Limit Consumer Permissions

Event buses are not public feeds; services subscribe only to events/data needed for their purpose. A cache invalidation consumer needs no permission to read full learner profiles.

## 20. Late-Arriving Events and Data Resurrection Risks

Consider this sequence:

~~~text
T1  Record R revision 14 added to search
T2  Learner deletes/revokes under valid decision, revision 15
T3  Search processes DELETE revision 15
T4  Broker retries UPSERT revision 14
T5  Search skips revision check and recreates R
~~~

At T5, deleted data **resurrects** from a stale event.

### 20.1. Protecting with Revisions and Ordering

Design controls:

- Every resource carries a **monotonic revision** from the authoritative source.
- Consumers reject events older than the latest applied revision.
- Deletions/tombstones persist long enough to block stale replays.
- Idempotency keyed by `event_id`/resource/revision.
- Reindexes query authoritative state rather than blindly copying old snapshots.
- Tombstone/ledger retention assessed separately so identifiers aren't stored forever.

### 20.2. Why Timestamps Alone Are Risky

Client timestamps can be wrong or delayed. Distinct services suffer clock skew. Use **authoritative source revisions/sequences** or equivalent guarantees for ordering rather than relying solely on `updated_at`.

### 20.3. Deleting Tombstones Too Early Also Causes Bugs

If tombstones expire while queues retain older messages longer, replayed events recreate records. Align **event/retry/reindex retention windows** with anti-resurrection windows, setting purpose-bound limits on tombstone metadata.

## 21. Reindex and Backfill: Check Sources Before Rebuilding

A frequent cause of old data returning is **reindexing from data lakes, backups, warehouses, or snapshots lacking recent decisions**.

### 21.1. Safer Reindex Procedure

1. Document reason, dataset, and purpose of the reindex.
2. Select authoritative sources for both data **and deletion/restriction decisions**.
3. Apply current schema/field allowlists.
4. Check retention and active holds/exceptions per data class.
5. Rebuild only documents still permitted to exist.
6. Test tenant/row/field authorization.
7. Verify the new index before switching aliases.
8. Block access to the old index post-cutover.
9. Catch up with events emitted during the rebuild window.
10. Review snapshots and reconciliation evidence.

### 21.2. “Use the Latest Backup” Is Not Enough

The latest backup may still predate recent deletion decisions. Reconcile **tombstones/revisions/rights states** rather than assuming recent snapshots reflect complete privacy truth.

### 21.3. Reindexing Can Shift Processing Locations

If reindexing runs in another region or vendor, evaluate **recipients, locations, and purposes** beyond retention alone. Temporary rebuild jobs can also leave PII files or logs behind.

## 22. Rights-Based Erasure: Syncing Source, Caches, and Indexes

When someone requests erasure or rectification, evaluate rights and exceptions first under applicable law. Include caches and indexes as target sinks without wiping records under active retention duties.

### 22.1. Conceptual Workflow

~~~text
REQUEST_RECEIVED
    -> IDENTITY_AND_SCOPE_VERIFIED
    -> APPLICABLE_RIGHTS_AND_EXCEPTIONS_REVIEWED
    -> DECISION_APPROVED
    -> PRIMARY_ACTION_APPLIED
    -> CACHE_INVALIDATION_DISPATCHED
    -> SEARCH_UPDATE_OR_DELETE_DISPATCHED
    -> DOWNSTREAM_OUTCOMES_RECONCILED
    -> BACKUP_RESTORE_RULE_REVIEWED
    -> RESPONSE_WITH_VERIFIED_SCOPE
~~~

### 22.2. Different Requests Yield Different Outcomes

- **Name correction:** update source, name index, profile cache, autocomplete.
- **Unnecessary email removal:** drop from source/dependents, caches, and indexes; keep obligated copies under restricted access if required.
- **Analytics consent withdrawal:** halt purpose-bound flows, clean buffers/queues/vendors and old data per decision.
- **Account closure:** revoke access, check per-category retention rather than blanket-deleting all.
- **Restriction of processing:** block indexing/search for restricted purposes while retaining data for another valid purpose.

### 22.3. “Search Returned Zero Results” Is Not Proof of Full Erasure

Queries may miss documents due to row filters, alias switches, refresh delays, or separate indexes. Verify **document states, index generations, in-scope copies/snapshots, and reindex sources**.

## 23. Legal Holds, Longer Retention, and Restricted Processing

Valid obligations or approved legal holds may require keeping data. That **never authorizes keeping that data in autocomplete or ordinary user caches**.

### 23.1. Separate “Must Keep” from “May Use”

A transaction record kept for a specific duty can:

- Move into a restricted-access datastore.
- Be removed from classroom search indexes.
- Be excluded from normal dashboard caches.
- Be accessed strictly under approved tasks.
- Carry separate review triggers and end actions.

### 23.2. Search Indexes Are Rarely Primary Evidence Vaults

For legal preservation, do not rely on a search index tuned for discovery as **the authoritative evidence store**. Dedicated governed preservation stores with versioning, permissions, and audits may be needed depending on requirements.

### 23.3. Never Enable Indefinite Legal Holds

Holds need **case references, scopes, authority, review schedules, and release conditions**. Never set an unowned `do_not_delete=true` flag bypassing TTLs across everything.

## 24. One Person, Multiple Purposes: Do Not Mix Cache/Index Retention

Learner data may serve login, studying, optional analytics, and security. When one purpose ends, caches and indexes must respect **which purpose each copy belongs to**.

### 24.1. Learner Email Example

- Email in **account service** may remain needed for login under applicable terms.
- Email in **marketing index** must leave upon opt-out.
- Email in **support search** serves only approved cases/roles.
- Email in **security audits** follows distinct policies/limits.
- Email in **class-progress report caches** is usually unnecessary if reports are aggregated.

Never keep every copy just because “account service still needs email”. Equally, never wipe email from account service merely because marketing stopped when an independent basis exists.

### 24.2. Purpose-Bound Indexes

Consider splitting indexes by purpose—or at least by policy and permitted fields—avoiding mega-indexes queried by diverse roles.

### 24.3. Document-Type Retention

Search indexes holding courses, accounts, events, and tickets mix lifecycles. Avoid blanket index rollover policies without classification, since **dropping an index too early** loses needed data while keeping too long creates risk.

## 25. State Map for a Deletion Operation

To prevent false reporting, track **each destination** with unambiguous semantics.

| Status | What It Proves | What Must Not Be Inferred |
| --- | --- | --- |
| `REQUESTED` | Request created | Validly reviewed |
| `APPROVED` | Scope and action approved | Destination received it |
| `DISPATCHED` | Command/event sent | Destination applied it |
| `ACCEPTED` | Consumer received/queued task | Search stopped returning hits |
| `CACHE_INVALIDATED` | Specific entry or namespace invalidated | All browsers/CDNs/backups cleared |
| `INDEX_DELETE_APPLIED` | Engine applied logical delete via API | All segments/snapshots wiped immediately |
| `SEARCH_VISIBILITY_VERIFIED` | Gone from defined queries/tests | No bytes/copies remain out of scope |
| `REPLICA_SYNC_CHECKED` | Replicas reconciled within test scope | Old snapshots expired |
| `RESTORE_GUARD_VERIFIED` | Anti-resurrection verified across source/backups | Already-downloaded copies erased |
| `EXCEPTION_RECORDED` | Documented rationale, owner, review for retained target | Valid indefinite retention |
| `VERIFIED_IN_SCOPE` | Eligible for closure within evidenced scope | “Deleted everywhere, forever” |

### 25.1. JSON Status Example

~~~json
{
  "task_id": "PRIVACY-DELETE-EXAMPLE-081",
  "tenant_ref": "school-a",
  "subject_scope_ref": "restricted-learner-ref",
  "policy_version": "2026.11",
  "decision": "APPROVED_FOR_SCOPED_DELETION",
  "targets": [
    {
      "name": "profile_primary",
      "state": "APPLIED"
    },
    {
      "name": "redis_profile_cache",
      "state": "CACHE_INVALIDATED"
    },
    {
      "name": "learner_search_index",
      "state": "SEARCH_VISIBILITY_VERIFIED"
    },
    {
      "name": "autocomplete_derived_index",
      "state": "PENDING_REBUILD"
    },
    {
      "name": "search_snapshots",
      "state": "BACKUP_LIFECYCLE_REVIEWED"
    }
  ],
  "overall_status": "PARTIALLY_VERIFIED",
  "raw_personal_payload_logged": false
}
~~~

This is synthetic data. Never switch `overall_status` to complete while `autocomplete_derived_index` stays pending, unless explicit exception/termination rules apply and disclosures remain accurate.

## 26. Observability and Audits Without Rebuilding a PII Store

Proving retention works requires evidence, yet **audits and logs are themselves copies needing retention limits**.

### 26.1. Suggested Audit Event

~~~json
{
  "event_id": "retention-evidence-example-117",
  "action": "INVALIDATE_CACHE_AND_DELETE_SEARCH_DOCUMENT",
  "processing_activity_id": "learner_profile_service",
  "resource_scope_ref": "restricted-ref-117",
  "tenant_ref": "school-a",
  "policy_version": "2026.11",
  "source_revision": 56,
  "cache_target": "profile_view_cache",
  "search_target": "learner_directory_v3",
  "cache_outcome": "APPLIED",
  "search_outcome": "VISIBLE_REMOVAL_VERIFIED",
  "reindex_guard_outcome": "PASSED",
  "timestamp": "2026-11-30T03:11:00Z",
  "evidence_ref": "restricted-reconciliation-117",
  "raw_personal_payload_logged": false
}
~~~

Store **controlled references or hashes** instead of emails, names, and full documents; even references remain linkable to individuals and require protection and their own retention.

### 26.2. Avoid Logging These

- Full cache values or serialized profiles.
- Raw search documents containing grades or notes.
- Session tokens, signed URLs, passwords, API keys.
- Full query strings with sensitive names/identifiers.
- Full DSAR requests with verification IDs.
- Delete commands embedding raw personal payloads in monitoring.

### 26.3. “DELETE Succeeded” Has Multiple Meanings

Audits should distinguish:

- Command sent successfully.
- Backend accepted.
- Key unreadable at test time.
- Index omits document post-refresh.
- Snapshot lifecycle enforced.
- Reindex guard active.

A `status=200` log fails to separate these layers.

## 27. Metrics, SLOs, and Tracking Deletion Lag

Set **internal SLOs** for cache/index freshness and retention latency based on risk. Never present internal targets as universal statutory deadlines.

| Metric | Meaning | What to Avoid |
| --- | --- | --- |
| Cache invalidation latency | Time from source edit until entry stops serving | Measuring only Redis while ignoring CDN/browsers |
| Search update visibility lag | Time from source revision until search reflects change | Confusing refresh with physical cleanup |
| Pending deletions per destination | Incomplete tasks by sink | Treating Accepted as Applied |
| Stale authorized-result rate | Responses served from stale permissions/data | Testing only happy paths |
| Index schema drift | Fields outside allowlist | Ignoring `_source` / stored fields |
| Cache keys without TTL | Keys needing policy review | Treating every non-TTL key as an automatic breach |
| DLQ age / replay window | How long stale events can replay | Expiring tombstones before replay window closes |
| Snapshot retention compliance | Snapshots/replicas follow approved lifecycles | Assuming doc delete wipes snapshots |
| Rights reconciliation coverage | Data map sinks reporting outcomes | Checking primary source only |
| Legal hold reviews overdue | Unreviewed holds | Auto-purging without authority |
| Privacy incident recurrence | Repeat stale/index leak defects | Counting alerts without fixing design |

### 27.1. Aggregate Success Rates Can Mislead

A job hitting 99.9% deletion success where the remaining 0.1% exposes **sensitive learner records** broadly can still be severe. Evaluate by **impact on individuals, data sensitivity, scale, and exposure**, not just job counts.

### 27.2. Anomalies to Review

- Unexpectedly long TTLs.
- Sudden spikes in unbounded keys.
- Old indexes still serving docs post-alias cutover.
- Delete tasks retrying repeatedly.
- Stale DLQs holding identifiable records.
- Vendor indexes unresponsive to deletes.
- Snapshot restores reintroducing deleted docs.
- Cache misses triggering unauthorized source reads.

## 28. Privacy by Design for Caches and Search

### 28.1. Collect and Store Less from the Start

- Cache only **projections** needed per purpose, or isolate raw caches and re-authorize at read.
- Exclude secrets, tokens, and private notes from keys/values unless truly needed.
- Never index a field just because the DB entity has it.
- Separate public and private CDN/cache policies.
- Permit search only on approved fields.
- Limit retention of raw autocomplete/query history per specific need.
- Enforce versioned schemas, field allowlists, owners, and reviews.
- Structure keys/indexes to delete by subject/tenant/purpose without blind cluster scans.
- Build update/delete events and lifecycles from initial design.
- Assess snapshots/reindexing before go-live.

### 28.2. Avoid “Cache Everything”

Teams may dump full profiles into Redis “for speed” when only `display_name` is used. Using minimal DTOs cuts both memory footprint and key-compromise impact.

### 28.3. Curb Debug and Support Exposure

Never grant raw Redis admin or search index access to all engineers. Use task-scoped access, sanitized logs, JIT elevation when needed, and block non-prod environments from auto-syncing full production copies.

## 29. Testing Strategy: Functionality, Permissions, Retention, and Recovery

### 29.1. Minimum Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Learner edits display name | Profile API, cache, and search serve new name per update policy |
| Learner changes email | Old email no longer leaks via cache/search outside retained scope |
| Support ticket closes | Case-scoped support cache/index loses active use per policy |
| Instructor loses class access | Cannot view cached/indexed results even while TTL remains |
| A uses B's ID/key | Authorization blocks; no cross-user leak |
| Tenants A and B share resource ID | Cache keys and search scopes never mix data |
| Admin response cached, learner queries | Admin field set never served to learner |
| CDN with private response | Not publicly cached; HIT/MISS and headers verified |
| Browser logout, another user logs in | No offline data from prior account rendered |
| PWA service worker offline | Expiry/cleanup and reconnect permission checks enforced |
| Redis entry TTL expires | Stale entry unserved; persistence evaluated separately |
| Cache invalidation event lost | Reconciliation or fallback limits stale window |
| Duplicate cache invalidation event | Idempotent; never wipes wrong tenant |
| Search document updated | Visibility reflects update post-refresh/revision |
| Document deleted yet suggest holds entry | Derived suggest invalidated/rebuilt appropriately |
| Search facets/counts beyond access | Cannot infer records outside row scope |
| New field added to entity | Index schema allowlist blocks until reviewed |
| Query sorts by forbidden field | Ordering leaks no hidden attributes |
| Reindex from old snapshot | Newer deletion decisions/revisions applied |
| Stale UPSERT arrives after DELETE | Document does not resurrect |
| Queue retries after TTL/withdrawal | Consumer checks current purpose/rights state |
| DLQ holds expired data | Retention, owner, and cleanup verified |
| Search alias flips to new index | Old index has no unauthorized read path |
| Post-deletion snapshots | Lifecycle/exceptions and restore guards match policy |
| Old index restored | Search stays blocked until rights/deletions reconciled |
| Vendor search cache holds data | Instructions, outcomes, and verification limits tracked |
| Retention delete hits valid legal hold | No wrong purge; broad search blocked |
| Legal hold releases | Triggers end-action reassessment |
| Deletion audit | No full PII stored in evidence |
| Delete API returns 202 | Not marked Verified |
| Search returns zero results | Checks aliases, replicas, and index generations |
| Stale query cache | Results from old schema/policy versions rejected |
| CDN purge succeeds | Never claims downloaded files were recalled |
| Cache persistence/backup restore | Post-restore copies respect current rights/retention |

### 29.2. Critical Negative Tests

Do not only test that “authorized users find data”; test that:

- **Unauthorized** users cannot find or infer records.
- **Newly revoked** permissions are enforced even on cache hits.
- **Deleted** data stays gone across replays.
- **New sensitive** fields do not auto-index.
- **Legacy** indexes are locked down post-migration.
- **Autocomplete and facets** obey all filters.
- **Token URLs and PII** stay out of logs.
- **Browser caches** never bleed across accounts offline.

### 29.3. Scoped Evidence

Tests should log build, policy version, dataset, role, tenant, query, search index/alias/generation, cache layer, outcome, timestamp, and limits. Use **synthetic fixtures** wherever possible; never export real records just to test.

## 30. End-to-End Scenario: LearningHub Renaming, Account Deletion, and Reindexing

### 30.1. Hypothetical Context

LearningHub runs:

- `learner_profile` and `course_progress` in DB.
- Redis profile cache.
- CDN for certificate files and select APIs.
- Search cluster for class rosters.
- Separate suggest/autocomplete index.
- Broker and dead-letter queue.
- Warehouse for reporting.
- Search snapshots for disaster recovery.

Tenants `School-A` and `School-B` share the platform, requiring strict tenant isolation. Data here is synthetic.

### 30.2. Flawed Initial Design

~~~text
Cache:
  key = "profile:" + learner_id
  value = entire_learner_entity
  ttl = long_by_default

Search:
  document = serialize_entire_learner_entity
  query_filter = tenant_id_only_if_frontend_sends_it

Deletion:
  delete from primary DB
  return "success"
~~~

Problems:

- Key omits tenant and purpose/view scope.
- Cache stores full entity with unneeded fields.
- TTL set overly long out of habit.
- Search trusts client filters.
- Index holds private notes and billing details needlessly.
- Suggestions, aliases, and old generations left uncleaned.
- Missing event ordering and tombstone guards.
- API reports success before downstream updates.
- Snapshot restores can resurrect documents.

### 30.3. Phase A — Learner Renames Profile

Learner L24 updates display name. DB records revision 21. Consumer updates search while Redis cache holds stale data. System must:

1. Record source revision/event.
2. Invalidate L24's cache by namespace/tenant.
3. Update search document using field allowlist.
4. Refresh/verify visibility per engine semantics.
5. Invalidate/rebuild autocomplete if names are stored.
6. Verify authorized class instructors see the new name.
7. Verify other instructors and other tenants do not see L24.
8. Log minimal evidence for updated and pending targets.

### 30.4. Phase B — L24 Requests Erasure Under Approved Conditions

The rights workflow evaluates scope, exceptions, and purposes; transaction data carries an independent retention duty, yet **no basis remains to keep L24's name in class directories**.

Decisions may:

- Revoke account access.
- Delete/minimize profile data within approved scope.
- Invalidate caches and controlled browser flows.
- Delete document from directory index.
- Remove name from suggest index.
- Restrict/reconcile warehouse and vendors per purpose.
- Retain needed transaction records in restricted storage under applicable rules.
- Govern backup lifecycles and restore guards.
- Record per-target outcomes rather than a blanket `deleted_everywhere`.

### 30.5. Phase C — Replay Incident

After L24 leaves search, an old retry job sends `UPSERT revision 20`. A naive indexer resurrects the document.

Fixed design:

~~~text
function applySearchEvent(event):
    assertTrustedProducerAndTenant(event)

    currentDecision = lookupAuthoritativePrivacyState(
        event.tenantRef, event.resourceRef
    )

    if currentDecision.prohibitsIndexingForPurpose:
        removeDocumentIfPresent(event.resourceRef)
        return BLOCKED_BY_CURRENT_POLICY

    lastRevision = loadAppliedRevision(event.resourceRef)

    if event.sourceRevision <= lastRevision:
        return STALE_OR_DUPLICATE_IGNORED

    doc = buildApprovedDocumentFromAuthoritativeSource(
        event.resourceRef,
        allowedFields = currentIndexSchemaAllowlist
    )

    upsertDocument(doc, externalRevision = event.sourceRevision)
    saveAppliedRevision(event.resourceRef, event.sourceRevision)
~~~

This pseudocode omits atomicity between revision stores and search engines; real implementations must handle **concurrency, crash windows, idempotency, and races**. For deletions, maintain state ensuring stale upserts cannot overwrite deletions even across restarts or reindexes.

### 30.6. Phase D — Pre-Release Reindex

Search team builds index v4 from snapshot v2 and forgets to apply the deletion ledger. L24 reappears in the new index despite v3 having deleted them.

Fixes:

- Rebuild only from current authoritative sources/decisions or apply trusted reconciliation.
- Ensure v4 field allowlist omits sensitive notes.
- Test deleted and restricted subjects.
- Check v3/v4 aliases and access to legacy indexes.
- Block alias cutover until tests PASS.
- Apply new events emitted during rebuild.
- Record policy/schema versions.
- Review snapshot lifecycles before release.

### 30.7. Improvement Table

| Dimension | Before | After |
| --- | --- | --- |
| Cache key | Learner ID only | Trusted tenant + resource + view/policy scope |
| Cache value | Full entity | Minimal DTO or tightly controlled raw + reauthorization |
| Cache expiry | Habitually long TTL | Policy-driven + event invalidation |
| Search document | Serialize full entity | Purpose-based field allowlist |
| Search auth | Trust frontend filter | Server verifies tenant/relationship/action |
| Deletion | Primary DB only then DONE | Per-target status, reconciliation, exceptions |
| Ordering | Last event wins regardless of age | Revision/authoritative state guard |
| Autocomplete | Old corpus keeps names | Derived index updated/deleted |
| Reindex | Direct rebuild from old snapshot | Rebuild with rights/retention reconciliation |
| Snapshot/restore | Restore then serve immediately | Restricted restore + reapply newer decisions |
| Evidence | HTTP 200 | Policy, layer, outcome, timestamp, test scope |

### 30.8. What Remains Unproven

Even when all production-path tests PASS:

- Downloaded external files/screenshots outside control cannot be declared deleted.
- All bytes inside unmerged search segments cannot be assumed instantly overwritten.
- Snapshots cannot be assumed expired without checking backup lifecycles.
- Vendors returning `Accepted` cannot be claimed deleted.
- Having a written retention policy does not prove every service obeys it.

**Lesson:** Caches and search indexes are copies with their own lives; source edits or deletions must be **propagated, verified, and protected from resurrection**.

## 31. Hands-On Exercises

### Exercise A — Analyzing a Cache Design

An app stores full entities in Redis under `profile:{learnerId}` for 7 days. An instructor in Tenant A views Learner L's profile and is later removed from the class. An hour later, L changes their email.

Answer:

1. Which authorization elements are missing from the cache key?
2. Should full entities or only dashboard fields be stored?
3. Which triggers must invalidate the cache?
4. When the instructor loses access, what must the API do before returning a cache hit?
5. Where else beyond Redis might the old email persist?
6. Is a 7-day TTL justifiable without a defined purpose?
7. Which test detects cross-tenant leaks?
8. What evidence proves the cache stopped returning the old email?

### Exercise B — Fixing a Search Index

Current document:

~~~json
{
  "tenant_id": "school-a",
  "learner_id": "L24",
  "full_name": "Sample A",
  "email": "a@example.test",
  "private_support_note": "Internal content",
  "score": 92,
  "risk_label": "HIGH",
  "course_id": "C101"
}
~~~

The use case lets instructors search learners **in their assigned classes** by name or reference code. Design:

- Indexed field allowlist.
- Tenant/class query authorization.
- Fields barred from search/filter/sort.
- Autocomplete handling.
- Events for name changes, class transfers, and account erasure.
- Index lifecycles and snapshots.
- Tests for leaks via counts, highlights, and `_source` retrieval.

### Exercise C — Interpreting a Deletion Report

~~~json
{
  "primary_db": "APPLIED",
  "redis": "APPLIED",
  "search_document": "DELETE_ACCEPTED",
  "suggest_index": "PENDING",
  "snapshot": "RETENTION_POLICY_APPLIES",
  "reindex_guard": "NOT_TESTED"
}
~~~

Explain:

1. May you report “deleted everywhere”?
2. Which component has not yet verified search visibility?
3. Why does the suggest index need its own task?
4. What does the snapshot status say about surviving copies?
5. Why is an untested reindex guard problematic?
6. What owner/evidence/next actions apply to each sink?
7. When may the task close within defined scope?

### Exercise D — Event Ordering

A resource receives:

~~~text
UPSERT revision 10
UPSERT revision 12
DELETE revision 13
UPSERT revision 11 (arrives late)
~~~

Describe a state machine or pseudocode preventing revision 11 from reappearing. Consider:

- Current authoritative deletion decision from source.
- Monotonic revisions/counters issued by source.
- Duplicates and retries.
- Tombstone retention windows.
- Reindexing from backups.
- Cases where deletion covers one purpose while source keeps data for another.

### Solution Guidance

Do not merely “shrink TTL” or “call DELETE API”. Sound designs enforce **purpose, live permissions, minimal schemas, authoritative decision sources, update triggers, per-target outcomes, and anti-resurrection guards**. When backups or unmanaged copies remain, disclose exact limits instead of claiming absolute erasure.

## 32. Cache & Search Index Design and Review Checklist

### Purpose, Data, and Retention

- [ ] Each cache/index has a clear purpose, owner, and data category.
- [ ] Personal/linkable data evaluated, including derived terms and suggestions.
- [ ] Full entities neither cached nor indexed when subsets suffice.
- [ ] Appropriate retention criteria or durations defined, never arbitrary TTLs.
- [ ] Triggers handle renames, field edits, purpose/role/tenant shifts, and retention expiry.
- [ ] Adding fields or search features triggers reviews.
- [ ] Pseudonymization/aggregation never conflated with anonymization.

### Caches and Permissions

- [ ] HTTP/CDN/browser caches classified public vs. private.
- [ ] Cache keys avoid direct PII where feasible and enforce namespaces/scopes.
- [ ] Cached responses never served after permissions revoke.
- [ ] Role/tenant field sets never shared improperly across caches.
- [ ] TTL, expiration, invalidation, and persistence distinguished.
- [ ] Redis/session/cache admin access minimized with log retention limits.
- [ ] Browser/service worker/offline data handles cleanup and account switches.
- [ ] CDN purges never misrepresented as recalling downloaded files.

### Search Indexes

- [ ] Index documents enforce field allowlists and explicit schema versions.
- [ ] Tenant/row/relationship authorization enforced server-side or in trusted search tiers.
- [ ] Autocomplete, suggestions, facets, counts, sorts, highlights, and query caches permission-checked.
- [ ] Sensitive fields omitted from stored source when unneeded.
- [ ] Index generations, aliases, replicas, snapshots, and lineage inventoried.
- [ ] Engine-specific delete/refresh/segment semantics understood.
- [ ] Both index-level and document-level policies aligned rather than rollover-only.
- [ ] Reindexes/backfills never bypass newer rights/deletion decisions.

### Sync, Deletion, and Recovery

- [ ] Reliable outbox/CDC/events or equivalent propagation in place.
- [ ] Consumers enforce idempotency, ordering, and retries.
- [ ] Revisions/tombstones/live policy checks stop stale events from resurrecting documents.
- [ ] DLQs and replay streams have retention, owners, and controls.
- [ ] Per-target statuses separate `REQUESTED`/`ACCEPTED`/`APPLIED`/`VERIFIED`.
- [ ] Search-visible removal tested after appropriate refresh.
- [ ] Persistence, snapshots, backups, and restore guards reconciled in scope.
- [ ] Valid legal holds do not leave caches/indexes broadly exposed out of purpose.
- [ ] Subject rights/withdrawals propagate to relevant copies.

### Evidence, Testing, and Operations

- [ ] Audits store minimal metadata without copying full cache values or search docs.
- [ ] Negative tests cover cross-tenant, cross-role, stale permissions, stale caches, hidden fields.
- [ ] Late events, duplicates, DLQs, reindexes, and restores tested.
- [ ] Internal SLOs and monitors track stale updates/deletes, backlogs, and policy drift.
- [ ] Tested on production-equivalent engine/version/infra.
- [ ] Owners and review cadences set for cache, search, vendor, and retention changes.
- [ ] Deletion conclusions state exact layers, evidence scope, and remaining exceptions.

## Guidance References

- **GDPR — Regulation (EU) 2016/679:** [Official text on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), notably Article 5(1)(e) on storage limitation, Article 5(2) on accountability, Article 17 on right to erasure within conditions, Article 25 on data protection by design and default, Article 28 on processors, and Article 32 on security of processing.
- **HTTP Caching — RFC 9111:** [Official RFC](https://www.rfc-editor.org/rfc/rfc9111) covering semantics of `no-store`, `private`, `no-cache`, `max-age`, `Vary`, and HTTP caching limits.
- **Redis documentation:** [Redis docs](https://redis.io/docs/latest/) on expiration, eviction, persistence, replication, and `SET`/`DEL` semantics in your deployed version.
- **Apache Lucene / Elasticsearch / OpenSearch documentation:** Version-specific docs on document update/delete, refresh, segments, replicas, aliases, reindexing, index lifecycles, and snapshots. Never extrapolate one engine/version to all search engines.
- **OWASP API Security:** [OWASP API Security Top 10](https://owasp.org/API-Security/) on Broken Object Level Authorization and Broken Object Property Level Authorization applied to search, autocomplete, and cached endpoints.
- **NIST Privacy Framework:** [NIST documentation](https://www.nist.gov/privacy-framework) on data processing management, data flow inventories, and privacy risk governance.
- **Vietnam:** Cross-reference **Personal Data Protection Law No. 91/2025/QH15**, implementing decrees, and sector rules **in force at deployment time**. Retention periods, deletion rules, exceptions, and processor duties depend on data type, activity, role, and applicable law.

This is educational material, not legal advice or technical guarantees for any specific cache/search engine. Verify **actual configurations, versions, behaviors, rights scopes, and applicable obligations**.

## Key Takeaways

**Caches and search indexes are data copies with their own lifecycles**, not zones exempt from storage limitation simply because they serve performance. Define **purpose, minimal data, per-user/tenant/field permissions, duration, edit/delete events, copies, and reconciliation** for every layer. **TTLs, eviction, refreshes, index deletes, alias cutovers, and snapshot expiries are not equivalent**; disappearing from search results does not prove bytes or copies vanished. Build **outbox/CDC, idempotent invalidation, revisions and tombstones, reindex/restore safeguards, per-target statuses, and negative tests** to prevent old data or revoked permissions from resurrecting. Never overlook **autocomplete, facets, CDNs, browser/offline caches, Redis persistence, search snapshots, queues, and vendors**. Claim “deleted” **only within verified scope**, keep pursuing open targets, and prioritize storing less data by design.
