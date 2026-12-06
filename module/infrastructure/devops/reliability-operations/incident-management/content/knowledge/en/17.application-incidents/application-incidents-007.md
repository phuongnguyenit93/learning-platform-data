# Responding to Cache Failures and Inconsistent Application State

A customer updates their shipping address, yet the detail page keeps displaying the old address. One read routed to replica A returns the updated balance, while the next read routed to replica B returns the earlier balance. A CDN keeps serving an outdated JavaScript bundle after a new release went out. Meanwhile, aggregate dashboards stay green because most requests appear to succeed.

These symptoms can stem from stale caches, missed invalidations, write/read races, replication lag, inconsistent local caches across replicas, or cache keys failing to isolate tenants or users. Sometimes they cause brief UI staleness; other times they cause **corrupted business state, cross-tenant data exposure, duplicate payments, or authorization decisions honoring revoked permissions**.

**A cache is an acceleration and load-shedding layer—it does not automatically become the source of truth.** Response requires determining which store is authoritative, which cache layers participate, how keys are built, how entries are written/refreshed/invalidated, and where users might see or overwrite bad state. Blindly flushing all caches may bring fresh data back at the cost of a cache stampede, database overload, and an extended outage.

This lesson belongs to the **Application Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, building capabilities in detection, impact classification, Incident Command, investigation, mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvements, and drills. It focuses on **responding to cache failures and inconsistent application state** in APIs, web/mobile apps, CDNs, database-backed services, multi-tenant platforms, and distributed systems. Numbers, keys, and examples are hypothetical learning aids; production actions must follow permissions, data workflows, and change policy.

> **Investigation Principle:** Before deleting or refreshing caches, determine the **authoritative data source, key scope, data age, read/write paths, and required consistency guarantee**. A stale cache value may be a cosmetic display bug—or, if it governs access control, balances, or payment state, a high-priority correctness risk.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain cache roles and distinguish **authoritative store, cache-aside, read-through, write-through, write-behind, local cache, distributed cache, CDN, and browser cache**.
2. Distinguish stale reads, cache misses, invalidation failures, cache stampedes, hot keys, cache poisoning, negative caching, replication lag, and write/read races.
3. Analyze cache keys, namespaces, tenant isolation, versioning, TTLs, eviction, refresh behavior, and consistency requirements.
4. Trace data flows from write commit through invalidation/refresh to multi-replica reads.
5. Safely collect cache hit/miss ratios, ages, latencies, evictions, keyspace stats, replication lag, invalidation lag, and application traces.
6. Select mitigations: targeted invalidation, controlled bypass, stale-while-revalidate, rate limiting, warming, rollback, or data repair.
7. Organize Incident Command, protect data, assess business impact, and verify recovery across cache layers.
8. Design prevention via versioned keys, transactional outbox, bounded TTLs, singleflight, tenant-safe keys, and consistency testing.

## 1. What Does a Cache Do, and Which Store Is the Source of Truth?

A cache stores copies of data or computed results to cut read latency, shield origin systems, or place content closer to users. It may hold:
- database query results;
- sessions, token metadata, or authorization decisions;
- configurations and feature flags;
- API responses or rendered HTML pages;
- static assets, images, and bundles;
- CPU-intensive computed results;
- search results or paginated lists.

Caches typically have **TTLs**, eviction policies, invalidation hooks, and memory caps. Some lose state on restart; others persist or replicate. Never infer durability or consistency solely from a product name.

### Separating Authoritative Stores from Copies

| Component | Role | Investigation Questions |
| --- | --- | --- |
| **Authoritative database/store** | Source of truth for an entity or transaction. | Did the value commit? Is there transaction/replication lag? |
| **Application local cache** | In-memory copy inside each process. | Which replica holds stale state? How are replicas synchronized? |
| **Distributed cache** | Shared cache service across instances. | Key, TTL, eviction, replication/failover issues? |
| **Query/result cache** | Caches query outputs or computations. | Are query parameters, schema, and version in the key? |
| **HTTP reverse proxy / CDN** | Caches responses or static assets at gateway/edge. | Cache headers, cache keys, purge propagation, which POP? |
| **Browser/mobile cache** | Caches responses, assets, or local state on client. | Does client keep old copy? Service worker or local DB? |
| **Search index / read model** | Projection serving search or read queries. | Is event projection lagging or dropping updates? |
| **Session/token cache** | Cached session or permission state. | Did revocation/expiry propagate to all consumers? |

An app often stacks multiple layers: browser → CDN → API gateway → service local cache → Redis → database. **Clearing one layer does not clear the others**, and an outer layer can repopulate stale data from an inner layer.

### A Cache Is Not Automatically the Source of Truth

If account balances live authoritatively in a database, the cache is merely a read copy. When it returns a stale balance, inspect the consistency contract for that flow. An analytics screen may tolerate seconds of lag; a withdrawal authorization check cannot safely trust a stale balance. **Consistency requirements come from the business domain, not cache defaults.**

## 2. Common Caching Patterns

| Pattern | Read/Write Flow | Strengths | Risks to Manage |
| --- | --- | --- | --- |
| **Cache-aside (lazy loading)** | App checks cache; on miss, reads store and populates cache. On store write, app invalidates key. | Simple; cache holds only requested items. | Races between read miss and write/invalidate; missed invalidations. |
| **Read-through** | App calls cache layer; cache loads from store on miss. | Centralizes loading logic. | Loader timeouts, retries, and key semantics get complex. |
| **Write-through** | App writes through cache layer, which synchronously updates store per contract. | Keeps cache and store aligned per write. | Higher write latency and partial failure semantics—where did commit land? |
| **Write-behind / write-back** | Writes cache first, flushes to store asynchronously. | Lowers write latency. | Cache holds unpersisted data; crashes/queue loss lose writes. |
| **Write-around** | Writes directly to store, bypassing cache; next read loads cache. | Avoids polluting cache with write-once data. | Old cached entries stay stale unless invalidated. |
| **Refresh-ahead** | Refreshes before TTL expiry or predicted access. | Cuts misses on hot reads. | Refresh storms, refreshing wrong version, extra store load. |
| **Local in-process cache** | Each process holds its own memory copy. | Ultra-low latency, zero network hop. | Replica drift; invalidation broadcast complexity. |
| **Distributed cache** | Multiple processes share one cache service. | Shared state and memory pool. | Network hops, failovers, evictions, hot keys, partitions. |

No pattern guarantees correctness automatically. Examine **failure semantics**: what if cache write succeeds and DB write fails? What if DB commits and invalidation fails? What if the cache layer times out after the store committed?

## 3. Freshness and Consistency: Is Stale Data Always an Incident?

Cached data can legitimately lag within agreed bounds. What matters is whether **staleness violates the business contract**.

| Concept | Meaning | Example |
| --- | --- | --- |
| **TTL-based freshness** | Copy expires after a fixed duration. | Product catalog refreshes every 5 minutes. |
| **Bounded staleness** | Data may lag within a defined ceiling. | Dashboard tolerates at most 30 seconds of delay. |
| **Eventual consistency** | Absent new writes, replicas converge over time. | Search index catches up after domain events. |
| **Read-after-write** | A writer immediately sees their own committed write. | User updates shipping address and views it right away. |
| **Monotonic reads** | A client never sees state regress to an older version across reads. | Order page never reverts from `shipped` back to `processing`. |
| **Strong consistency** | Reads and writes obey a system-guaranteed consistent order. | Checking balance before executing a debit. |
| **Session consistency** | Guarantees hold within one session even if others lag. | User updating profile reads updated state in the same session. |
| **Version consistency** | Consumers reject data older than a minimum version floor. | Version 12 cache entry cannot be overwritten by version 11. |

### Ask the Business Before Setting TTLs

- Does this data affect display only, authorization, transactions, or safety?
- What maximum staleness is acceptable?
- Must writers see updates immediately?
- Are monotonic reads or session consistency required?
- When fresh data is unavailable, is serving stale allowed or must requests fail?
- If stale values are served, who accepts the risk and for how long?

TTL is an **upper bound on expected entry age**, not a consistency proof. Invalidations can fail before TTL expires; local caches can hold entries longer; clock skew or refresh bugs can distort age. Critical data requires versioning or consistency checks beyond TTL alone.

## 4. Cache-Aside: Read Path and Write Path

### Typical Read Path

~~~mermaid
flowchart TD
    A["Client request"] --> B["Application builds cache key"]
    B --> C{"Cache hit and valid?"}
    C -- "Yes" --> D["Return cached value"]
    C -- "No" --> E["Read authoritative store"]
    E --> F["Validate result and version"]
    F --> G["Set cache with TTL"]
    G --> H["Return result"]
~~~

### Typical Write Path

A common cache-aside sequence:
1. Write data to the authoritative store;
2. Confirm transaction/commit succeeded;
3. Invalidate key or update cache with version check;
4. Subsequent read misses and reloads fresh data.

Exact ordering must match transaction boundaries and semantics. Invalidating before commit allows concurrent readers to read pre-commit data and repopulate stale state; failing to invalidate post-commit leaves stale entries until TTL expires.

### Race Between Read Miss and Write

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant C as Cache
    participant D as Database
    participant W as Writer
    R->>C: GET key (miss)
    R->>D: Read old value v10
    W->>D: Commit new value v11
    W->>C: Invalidate key
    C-->>W: Deleted
    R->>C: Set old value v10
    Note over C: Cache holds v10 again after invalidation
    R->>C: Return old value
~~~

This is **stale resurrection**: a reader starts reading before the writer commits, then writes stale `v10` into the cache after invalidation finishes. Saying "we invalidate after DB writes" does not prove race safety.

## 5. Cache Keys: Where Data Corruption and Data Leaks Begin

Cache keys decide which requests share one cached copy. Omitting a critical dimension causes:
- Tenant A reading Tenant B's data;
- low-privilege users receiving admin responses;
- mismatched locales or currencies receiving wrong content;
- different filter/pagination queries sharing one result;
- new API/schema versions receiving legacy payloads;
- CDNs caching personalized responses across users.

### Dimensions to Evaluate

| Dimension | When to Include in Key or Cache Policy |
| --- | --- |
| **Tenant/workspace** | Data is tenant-isolated. |
| **User/subject** | Response is user-personalized. |
| **Authorization scope/role** | Output varies by permission level. |
| **Locale/language** | Output varies by language or formatting. |
| **Currency/region** | Prices, taxes, units, or regional data differ. |
| **Query/filter/sort/page** | Results depend on request parameters. |
| **API/schema version** | Payload shape or semantics changed. |
| **Feature/config revision** | Output depends on flags or config. |
| **Content encoding/representation** | `gzip`/`br` or content negotiation differences. |

Not every dimension belongs inside a shared key—sometimes **bypassing cache** for personalized responses is safer. Never allow two requests with different permissions or distinct content to share one entry.

### Bad vs. Safer Key Examples

~~~text
Bad: profile
Safer: profile:v3:tenant-<scope>:subject-<scope>
Bad: product-list
Safer: product-list:v5:region-a:locale-vi:category-12:page-1
Bad: permission:user-role
Safer: permission:v4:tenant-<scope>:subject-<scope>:policy-revision-27
~~~

Placeholders illustrate structure only; never embed raw PII or tokens in keys. Because keys appear in logs and monitoring tools, keep sensitive values out. Hashing/pseudonymization requires deliberate security design; never hash raw secrets ad hoc and assume safety.

### Key Collisions and Canonicalization

Differences in casing, Unicode normalization, URL encoding, delimiters, null/empty handling, and query-parameter order cause collisions or cache fragmentation. Maintain a single versioned, tested canonicalization function so equivalent requests produce identical keys and distinct requests never collide.

## 6. Invalidation: Clearing the Right Data, Scope, and Timing

Invalidation is notoriously hard because **one entity update can affect multiple keys and multiple cache layers**.

### Common Strategies

| Strategy | Mechanism | Controls Needed |
| --- | --- | --- |
| **TTL expiry** | Entries expire naturally over time. | Maximum staleness, synchronized expiry, stale windows. |
| **Explicit delete** | Delete keys on data mutation. | Every write path must emit invalidation. |
| **Tag-based invalidation** | Group keys under entity/tag indices. | Fan-out cost, tag index consistency, purge scope. |
| **Namespace/version bump** | Increment prefix version to bypass old keys. | Which consumers still read old prefixes, warming, memory cost. |
| **Event-driven invalidation** | Publish post-commit events to clear/refresh caches. | Delivery guarantees, ordering, duplicates, retries, lag. |
| **CDC/outbox** | Write event inside DB transaction or tail change stream. | Outbox relay health, replay, consumer idempotency. |
| **CDN/proxy purge** | Evict or revalidate edge entries. | POP propagation, browser caches, service workers. |
| **Local cache broadcast** | Fan out invalidations to every app process. | Offline processes, dropped messages, subscriber lifecycle. |

### Mandatory Questions

- How many distinct keys represent or derive from one entity?
- Which responses, search indices, aggregates, permissions, and derived caches change when one field updates?
- Are invalidation events emitted **after commit** or before?
- If events drop or consumers fail, is there reconciliation/backfill?
- Are invalidations idempotent against duplicate events?
- Do offline replicas receive missed invalidations upon reconnecting?
- Do key versions isolate new and old schemas?
- Do CDN/browser caches carry separate TTLs and purge semantics?

### Success at One Layer Does Not Clear All Layers

Deleting a Redis key leaves browsers holding cached responses; purging a CDN leaves mobile local DBs stale; an older pod's local cache may have missed a broadcast. Map **all layers and consumers** before declaring invalidation complete.

## 7. Common Write and Invalidation Race Conditions

### Invalidating Before Commit

1. Writer deletes cache key;
2. Concurrent reader misses and reads pre-commit value from DB;
3. Reader populates cache with old value;
4. Writer commits new value;
5. Cache remains stale.

### Invalidating Post-Commit While a Reader Is Mid-Flight

A reader captures a pre-commit snapshot and writes it into cache after invalidation completes, as shown in Section 4.

### Out-of-Order Events

If version 12 arrives before version 11, a consumer applying version 11 overwrites fresh state with stale state. Consumers must enforce **monotonic version/fencing** and discard older events.

### Dropped Invalidation Events

DB commits cleanly while the relay or consumer drops the event. TTL eventually bounds staleness if configured, yet the stale window may violate business contracts. Monitor outbox lag, delivery rates, retries, and reconciliation.

### Reducing Race Risks

- Carry monotonic version/sequence numbers from the authoritative store and reject downgrades.
- Write outbox records inside the same transaction as entity updates, relaying with idempotent retries.
- Use versioned keys or namespace epochs so stale loaders cannot overwrite newer namespaces.
- On cache population, verify the loaded version meets a minimum version floor.
- Run periodic reconciliation to catch drift between caches/indices and authoritative stores.
- For high-criticality data, read authoritative stores directly or use stronger consistency primitives.
- Guard cache writes so stale loaders cannot clobber newer entries.

No fixed sleep or "delete twice" hack substitutes for proper consistency design and race testing across every system.

## 8. Cache Stampedes, Thundering Herds, and Hot Keys

### Cache Stampede

A popular key expires or gets deleted. Many concurrent requests miss simultaneously and hit the database/API together, overloading the origin. As the origin slows, requests pile up and client retries amplify load further.

### Thundering Herd on Cache Restart

A cache node/service restarts or fails over, wiping entries. The entire application fleet refills the cache simultaneously—especially dangerous when the cache absorbs most read traffic.

### Hot Keys

One key attracts disproportionate traffic, saturating a single shard/node or lock even when overall cluster capacity looks fine.

### Protection Mechanisms

| Mechanism | Purpose | Risks / Trade-Offs |
| --- | --- | --- |
| **Singleflight / request coalescing** | Collapse concurrent misses for one key into one origin load. | Lock scope and timeouts; never block unrelated keys. |
| **Distributed lock** | Elect one loader across processes. | Lock expiry, fencing, holder crashes, deadlocks. |
| **Stale-while-revalidate** | Serve stale within an allowed window while refreshing asynchronously. | Unsafe for permissions/balances/transactions where staleness violates contracts. |
| **TTL jitter** | Spread expiration timestamps. | Must still respect max age bounds; avoid uncontrolled randomness. |
| **Prewarming** | Populate critical keys before serving live traffic. | Can warm wrong data or spike startup load. |
| **Bounded concurrency** | Cap concurrent origin loaders. | Queues/waits must be bounded with deadlines and rejection rules. |
| **Rate limiting / load shedding** | Protect origin systems. | Users see 429/503; requires fairness and clear Comms. |
| **Hot-key sharding / replication** | Distribute reads across copies. | Complicates invalidation, versioning, and consistency. |

### Stale-While-Revalidate Is Not for Every Data Type

It works well for public content, catalogs, or display configs with bounded staleness. Never use it for **authorization decisions, payment status, inventory reservations, or balances** if the contract demands fresh truth. Define exact stale windows, `stale-if-error` rules, eligibility, and metrics.

## 9. TTLs, Eviction, and Negative Caching

### TTLs

TTLs cap entry age with trade-offs:
- short TTLs increase misses and origin load;
- long TTLs widen staleness windows;
- synchronized TTLs cause expiration storms;
- per-entity or volatility-based TTLs often work better;
- TTL never replaces explicit invalidation where immediate updates are required.

### Eviction

Caches evict entries early under memory pressure or eviction policies. Evictions increase misses rather than directly corrupting data, yet if origin stores cannot absorb a miss storm, outages follow.

### Negative Caching

Systems often cache "not found" or "unauthorized" results to shield origins from repeated lookups. Caching 404/403 too long blocks newly created records or newly granted permissions. Conversely, caching positive auth decisions too long after revocation permits unauthorized access.

### Cases to Separate

| Entry Type | Potential Error | Key Question |
| --- | --- | --- |
| Positive cache | Returns stale data. | Are invalidation/versioning working? |
| Negative cache | Continues returning not found/denied after state changes. | What are negative-entry TTL and invalidation rules? |
| Permission/auth cache | Honors revoked permissions. | What are revocation latency and subject/tenant scope? |
| Query cache | Returns stale or mis-scoped query results. | Does the key cover all parameters and versions? |
| CDN/browser cache | Stale assets or cached private responses. | Check `Cache-Control`, `Vary`, and auth/cookie rules. |
| Local in-process cache | One replica lags behind others. | Check broadcast invalidation, TTL, and versioning. |

For authorization, consider **failing closed** if fresh permission status cannot be verified within policy bounds. Never let a broken cache extend revoked access.

## 10. Cache Poisoning and Tenant Isolation

Cache poisoning happens when an untrusted input or response populates the cache with bad data served to subsequent callers. Causes include:
- keys omitting `Host`, query params, headers, or tenant;
- responses varying by headers omitted from `Vary`;
- non-canonicalized inputs;
- caching erroneous responses or malicious redirects;
- upstream tampering or unvalidated responses;
- user-controlled inputs altering shared keys;
- privileged responses cached and served to lower-privilege callers.

### Security Questions

- Do keys isolate tenant, subject, role, and scope?
- Could responses containing personal data or tokens enter shared caches?
- Can CDNs/proxies cache authenticated responses?
- Do keys distinguish `Host`, scheme, locale, encoding, and query params?
- Can Unicode, casing, delimiters, or URL normalization forge key collisions?
- Are 401/403/404 responses cached and retained too long?
- When roles are revoked, how quickly do permission and session caches invalidate?

### When Cross-Tenant Exposure Is Suspected

1. Treat as a **security/privacy incident** per policy, not merely a display bug.
2. IC escalates to Security/Privacy/Data Owners and restricts evidence access.
3. Halt or isolate the risky cache path under approval to stop ongoing exposure.
4. Preserve audits/traces per workflow without pasting PII into broad bridges.
5. Determine affected key collisions, tenants, data types, and time windows.
6. Remediate cache entries, credentials, and access policies via authorized owners.
7. Assess notification duties and postmortem controls per organizational policy.

## 11. Cache Layers and Operational Specifics

| Layer | Examples | Specific Failure Modes |
| --- | --- | --- |
| **Browser cache** | HTTP cache, `localStorage`, `IndexedDB` | Clients retain old assets/responses; multiple tabs show mismatched state. |
| **Service worker** | Cache API, offline shells | Stale service workers serve old bundles/responses; delayed update lifecycles. |
| **CDN / edge** | Static assets, HTML/API cache | POP propagation delays, stale responses, incomplete global purges. |
| **API gateway / reverse proxy** | Response caches | Cache keys missing headers, query params, or auth scopes. |
| **Application local cache** | In-memory map/LRU | Replica drift, memory pressure, lost on process restart. |
| **Distributed cache** | Redis/Memcached clusters | Failovers, evictions, replication lag, hot keys, network partitions. |
| **Database buffer/query cache** | Buffer pools or query result caches | Often internal engine layers rather than business caches; separate plans/buffers. |
| **Search / read models** | Search indices, materialized views | Event projection lag, consumer failures, backfill gaps. |

### Browser and HTTP Caching

Key headers and mechanics:
- **`Cache-Control`:** `public`/`private`, `max-age`, `s-maxage`, `no-store`, `no-cache`, and stale directives per HTTP semantics.
- **`ETag` / `If-None-Match`:** entity-tag revalidation.
- **`Last-Modified` / `If-Modified-Since`:** timestamp-based revalidation.
- **`Vary`:** lists request headers that split cache entries.
- **`Authorization` / `Cookie`:** never cache personalized responses in shared caches unless headers/policies explicitly permit and scope them.
- **Service workers:** cache versions, update lifecycles, offline fallbacks, and invalidation.

**`no-cache` does not mean "do not store"**; it generally requires revalidation before reuse. **`no-store`** forbids storing responses. Apply exact HTTP specs and verify actual browser/proxy behavior.

### CDNs and Static Assets

Content-hashed immutable asset URLs reduce purge dependency. Entry HTML/manifests typically carry short TTLs or revalidation to point at current bundles. During deploys:
1. Upload new assets;
2. verify assets exist on origin/CDN;
3. update HTML/manifest;
4. verify across POPs and browser caches;
5. delete legacy assets only once active clients stop referencing them.

Purging a CDN does not clear browser caches or service workers. Never overwrite an existing immutable-cached URL with different content.

## 12. Distributed Caches: Replication, Failover, and Eviction

Distributed caches involve primaries/replicas, shards, clusters, persistence, and eviction policies. Understand actual system guarantees instead of assuming instant global consistency.

### Situations to Distinguish

- **Replication lag:** replicas have not received recent writes, returning stale reads.
- **Failover:** primary promotion may drop un-replicated recent writes per engine guarantees.
- **Eviction:** memory pressure deletes entries early, spiking misses.
- **Network partition:** subsets of apps fail to reach cache nodes or read from different nodes.
- **Client-side caching:** client libraries keep local L1 copies alongside the distributed cache.
- **Cluster resharding:** keys migrate across nodes while clients hold stale cluster topology.
- **Persistence/restart:** snapshot/AOF recovery restores older state per config, not guaranteed latest state.
- **Clock/TTL skew:** entries expire unevenly across nodes due to clock or policy differences.

### Metrics to Inspect

- Cache availability, connection errors, timeouts, pool exhaustion;
- hit/miss ratios by keyspace and operation;
- memory used, fragmentation, eviction counts;
- replication offsets/lag, role changes, failover timelines;
- command latencies, slow operations, network throughput;
- hot keys, key cardinality, TTL distributions;
- invalidation event lag/backlogs;
- app local-cache sizes/ages and invalidation receipt health.

Never scan entire keyspaces in production just to locate one entry. Even `SCAN` adds load, and `GET`/`DUMP` expose data. Rely on metrics, key metadata, or bounded authorized tooling.

## 13. Read-After-Write and Cross-Replica Inconsistency

A user updates their profile via replica A, then reads via replica B. If B holds a local cache or reads from a lagging replica, the user sees stale state.

### Consistency Guarantees

- **Read-after-write:** writers observe their own committed writes immediately.
- **Monotonic reads:** a client never sees state roll backward to an older version.
- **Causal consistency:** causally linked operations appear in order.
- **Eventual consistency:** replicas converge once writes pause and replication catches up.
- **Strong consistency:** reads and writes follow a contractually enforced linearizable/serializable order.

Different endpoints in one system offer different guarantees. Never assume a strongly consistent database automatically keeps local caches, CDNs, search indices, and browser state consistent.

### Implementing Read-After-Write

- Return committed write results directly in the mutation response rather than re-reading through stale caches;
- issue version tokens/revisions and require reads >= that version;
- route read-after-write queries to authoritative leaders/stores where appropriate;
- invalidate local/distributed caches post-commit with delivery guarantees;
- use session affinity only when it genuinely satisfies semantics;
- use reconciliation or status polling for async workflows.

### Do Not Treat Sticky Sessions as a Universal Cure

Sticky routing sends repeat requests to the same process and its fresher local cache, yet:
- failovers shift requests to other nodes;
- process restarts wipe local state;
- users switching devices hit different nodes;
- load distribution degrades;
- underlying system-wide invalidation bugs remain unfixed.

Use affinity only for clear architectural contracts.

## 14. Cache Failures and Bypass Decisions

When a cache becomes unavailable, apps can:
- bypass the cache and read the authoritative store;
- serve stale values within approved bounds;
- reject a subset of requests;
- degrade non-critical features;
- wait for cache recovery;
- use a local fallback.

No default works safely for every data type.

| Data / Flow | Options to Weigh | Risks |
| --- | --- | --- |
| Public content tolerant of staleness | Serve stale within approved TTL/stale window. | Users view slightly outdated content. |
| Product catalog | Rate-limited bypass or stale-while-revalidate. | DB overload; stale prices/inventory. |
| Balances / payments | Read authoritative store or fail closed per policy. | Higher latency; never decide from stale balances. |
| Authorization / entitlements | Read authoritative permission source or fail closed. | Never honor revoked permissions from stale cache. |
| Critical feature config | Last-known-good only if pre-designed, versioned, bounded. | Prolonged bad config or stale secret usage. |
| Analytics / reporting | Bypass or recompute within capacity. | Delayed reports, backlogs. |
| Session state | Follow auth/session policy; never bypass blindly. | Session hijacking, ignored logouts. |

### Cache Bypass Can Collapse the Authoritative Store

If a cache absorbs 95% of read traffic, full bypass multiplies database load 20x. Before bypassing:
- estimate traffic volume and query cost;
- cap concurrency and rate;
- strip read paths down to essentials;
- enable load shedding prioritizing critical flows;
- verify DB headroom and connection limits;
- canary by cohort or endpoint;
- set stop conditions if DB latency, CPU, or connection pools breach guardrails.

## 15. Incident Observation and Diagnosis

### Minimum Metrics

| Metric | What It Diagnoses |
| --- | --- |
| **Hit/miss ratio** by operation | Whether the cache serves intended flows and keyspaces. |
| **Entry age / remaining TTL** | How stale data is and whether it violates freshness contracts. |
| **Invalidation success/lag** | Whether events emit, arrive, and apply on time. |
| **Refresh duration/failures** | Whether loaders/refreshes error or stall. |
| **Evictions / expired keys** | Whether memory pressure or TTLs drive miss storms. |
| **Hot-key request rates** | Whether one key/shard is overloaded. |
| **Stampede / concurrent loads** | Whether duplicate misses hammer the store. |
| **Cache command latency/errors** | Cache service, network, or client pool issues. |
| **Replication lag / failovers** | Whether replica reads are stale. |
| **App replica/version** | Whether one pod or build holds stale state. |
| **Authoritative store version** | Whether cache lags behind source of truth. |
| **Business correctness** | Whether users see true outcomes rather than just HTTP 200. |

### Logs and Traces to Correlate

- Authorized request/trace IDs;
- operation/entity types;
- cache layer, hit/miss, key namespace (not necessarily raw keys);
- safe metadata on entry version/age;
- authoritative record version or commit sequence;
- invalidation event ID/version/lag;
- app revision/region/replica;
- business outcome and error category.

Never log full cache payloads containing PII, secrets, payment states, or tenant data. Use **controlled key fingerprints** if correlating requests to entries; never hash raw secrets/identifiers ad hoc and treat them as anonymous.

### First Ten Diagnostic Questions

1. Is the failure **stale read, wrong value, cache miss, cache unavailable, or mis-scoped response cache**?
2. What value/version exists right now in the authoritative store?
3. Does the fault affect all replicas/layers or only a subset?
4. Which dimensions build the key—could collision or tenant leakage occur?
5. Were invalidation/refresh events emitted and processed?
6. Is there a write/read race, out-of-order event, or replication lag?
7. Did TTL expiry, eviction, cache restart, failover, or a hot key align with onset?
8. How much origin load would bypassing the cache create?
9. Does stale data affect permissions, money, inventory, transactions, or personal data?
10. Can we reproduce safely via fixtures and verify post-mitigation?

## 16. Observation Commands and Tools: Scope and Data Limits

Exact commands vary by cache engine, version, and permissions. Examples below read **metadata/metrics** only and are not direct production instructions. Verify endpoint, context, permissions, load, and policy before running.

~~~bash
# Example metadata queries against a Redis-compatible service.
redis-cli INFO stats
redis-cli INFO memory
redis-cli INFO replication
redis-cli INFO clients
~~~

`INFO` sections report hits/misses, memory, client connections, and replication state; outputs may still expose internal hosts/topologies, so store and share within permissions. Avoid:
- `GET`/`DUMP` of raw cache values to paste into chat;
- `KEYS *` or unbounded scans on large keyspaces;
- `FLUSHDB`/`FLUSHALL`;
- broad wildcard `DEL` patterns;
- ad hoc `CONFIG SET` or eviction-policy changes;
- promoting/failing over replicas without understanding replication lag;
- restarting cache clusters without a warmup plan.

### Application-Side Tooling

Prefer designed dashboards, traces, and diagnostic metrics:
- cache client pool waits/errors;
- hit/miss by operation;
- invalidation consumer lag;
- local cache versions/ages;
- concurrent loader counts;
- authoritative store read latency;
- business request outcomes.

Never deploy production logging printing raw cache keys/values mid-incident without privacy, cardinality, and change approval.

## 17. Incident Command Organization for Cache Failures

| Role | Responsibilities |
| --- | --- |
| **Incident Commander (IC)** | Confirm SEV/impact, objectives, role assignments, checkpoints, escalations, Comms. |
| **Technical Lead (TL)** | Map data paths, pinpoint source of truth, consistency contracts, mitigations. |
| **Application Owner** | Cache-aside/write flows, key builders, local caches, refresh/invalidation logic. |
| **Cache/Platform Owner** | Cache clusters, replication, eviction, failovers, memory, network, capacity. |
| **Database/Data Owner** | Authoritative state, commits, replica lag, reconciliation, data repairs. |
| **CDN/Edge Owner** | Cache headers, POP health, purges, browser/service-worker behavior. |
| **Security/Privacy Owner** | Tenant isolation, authorization caches, cache poisoning, data exposure. |
| **Operator** | Preflight, approvals, audited changes, guardrails, stop conditions. |
| **Business Owner** | Confirm business state, transactions, inventory, permissions, affected customers. |
| **Communications Lead** | Audience-tailored notices, facts/unknowns, update schedule. |
| **Scribe/Timekeeper** | Timeline, evidence, safe key/version metadata, decisions, task owners. |

### Sample Coordination Objective

~~~text
INC-207 | 14:10 ICT
Impact: some customers see stale order status after updates.
IC: A; goal is confirming authoritative state and stopping stale responses.
TL: B maps write -> commit -> invalidation -> cache read path.
App Owner: C compares keys/versions/local caches and read paths.
Cache Owner: D inspects hits/misses, evictions, replication, invalidation lag.
Data Owner: E verifies authoritative records and transaction states.
Security: F checks whether cache keys isolate tenants and permissions.
Operator: G makes zero cache clears or routing edits before decision/approval.
Business: H checks pending orders/transactions via safe procedures.
Comms: update at 14:20 ICT; Scribe logs evidence and unknowns.
~~~

## 18. Ordered Triage Runbook

1. **Assess impact:** does staleness affect display only or business decisions; how many users/tenants/requests?
2. **Identify source of truth:** database, event store, identity provider, or authoritative domain service?
3. **Map cache layers:** browser/CDN/gateway/local/distributed/query/search/session.
4. **Classify symptom:** stale read, wrong key, cache miss, unavailable cache, invalidation lag, cross-tenant data.
5. **Segment:** operation, entity type, app revision, region, replica, tenant class, and cache layer.
6. **Compare versions/ages:** authoritative record version vs. cache metadata without reading unnecessary sensitive values.
7. **Inspect write path:** commit, transaction boundary, event/outbox, invalidation, refresh, retries.
8. **Inspect read path:** key composition, hit source, local cache, replica routing, fallback.
9. **Inspect cache health:** memory, evictions, latency, replication, failover, hot keys, TTL distributions.
10. **Assess risks:** authorization, tenant isolation, payments/inventory, duplicate side effects, data exposure.
11. **Propose mitigation:** narrow scope, approval, capacity check, guardrails, fallback, reconciliation.
12. **Verify recovery:** accurate data across required layers, SLOs, and business outcomes.

### Sample Hypotheses with Counter-Evidence

~~~text
H1: Cache invalidation event dropped after DB commit.
Supporting: authoritative version=18, cache version=17, event lag climbing.
Counter-evidence: did all consumers already process the event successfully?
Check: outbox status, consumer offsets, invalidation audit.
Owner: App/Platform; checkpoint 14:25.

H2: Local cache on one replica missed invalidation.
Supporting: pod A serves stale, pod B returns new version.
Counter-evidence: do both pods read the exact same distributed cache key?
Check: per-pod traces, local-cache versions, broadcast subscriber status.
Owner: App Owner; checkpoint 14:25.

H3: Cache key omits tenant dimension.
Supporting: response contains a different tenant scope than the request.
Counter-evidence: was data altered in the authoritative store?
Check: key builder and authorization scope via security workflow.
Owner: Security + App; escalate immediately if exposure is possible.
~~~

## 19. Mitigation Matrix by Failure Mode

| Failure Mode | Mitigation to Evaluate | Risks / Guardrails |
| --- | --- | --- |
| Single-entity stale cache | Invalidate exact key or bump version namespace. | Identify all dependent keys and layers. |
| Local cache drift across replicas | Targeted local invalidation/reload or controlled rolling restart. | Never restart whole fleet at once; preserve capacity. |
| Dropped/lagging invalidation events | Fix relay/consumer, idempotent replay, or reconciliation. | Never replay events that trigger duplicate side effects. |
| Cache stampede | Singleflight, bounded loader concurrency, safe stale-while-revalidate. | Never serve stale for payments or auth. |
| Cache unavailable | Rate-limited bypass, degrade, or partial rejection. | DB headroom, connection pool, SLOs. |
| Hot key | Shard/replicate/versioned local cache, rate limits. | Consistency and invalidation fan-out. |
| Cache poisoning / wrong tenant | Isolate/bypass path, fix key/policy, Security response. | Prioritize halting exposure; preserve evidence. |
| Stale negative cache | Invalidate negative entry, tune TTL per policy. | Never grant access or allow invalid resources. |
| Stale CDN/browser assets | Scoped purge or release content-hashed assets/manifest. | POP propagation, service workers, `Cache-Control`. |
| Replication lag / failover | Route reads appropriately, wait/verify replication or read primary. | Never promote stale replicas without approval. |
| Bad cache value from write race | Version fencing, loader guards, outbox/reconciliation. | Fix the race durably rather than deleting the key once. |
| Cause unclear | Hold exposure steady, gather evidence, contain risk per runbook. | Never `FLUSH` caches to guess. |

### Prioritize Data Safety Over Hit Rates

If stale entries touch permissions, balances, inventory reservations, payment statuses, or tenant boundaries, **prioritize correctness and safety over cache hit rate**. Rejecting requests temporarily beats serving corrupt state. For stale-tolerant public content, stale-while-revalidate can prevent full outages.

## 20. When to Bypass Cache vs. Serve Stale

Decisions to bypass caches or serve stale require TL and Business/Data Owner review against contracts.

| Condition | Bypass to Origin | Serve Stale | Fail / Hold Request |
| --- | --- | --- | --- |
| Public content, mild staleness harmless | Viable if origin sustains load. | Viable within stale window. | When no safe copy exists. |
| Product catalog / pricing | Only if price/stock freshness requires it. | Viable for descriptions, often unsafe for price/stock. | When checkout requires exact price/stock. |
| Balances / transactions | Read authoritative store / consistent path. | No if staleness impacts financial decisions. | When state cannot be verified. |
| Authorization / roles | Read authoritative permission source. | Never keep revoked privileges past policy. | Fail closed when permissions cannot be verified. |
| Feature config | Last-known-good only if designed, bounded, unexpired. | Conditionally, versioned and bounded. | If bad config risks safety. |
| Analytics / reports | Bypass or recompute within capacity. | Usually acceptable. | Can return "updating" status. |

### Controlled Bypass

- Start on priority endpoints/cohorts—never disable caching system-wide.
- Measure query rate, DB CPU/connection pools, and latency.
- Bound concurrency, queues, and retries.
- Remember misses still hit across all replicas; monitor fleet-wide origin load.
- Set stop conditions if the authoritative store nears saturation.
- Log rejected/degraded requests for follow-up reconciliation if needed.

## 21. Cache Recovery: Warming, Invalidation, and Consistency Checks

After fixing the root fault, caches may still hold stale entries, lack entries, or lag on events. Plan recovery to avoid sudden load spikes.

### Suggested Sequence

1. Confirm the authoritative store holds committed, accurate state.
2. Identify affected key namespaces, entities, and tenants.
3. Confirm invalidation events or version bumps reached consumers.
4. Run scoped invalidations or rate-limited refreshes; never wipe broad keyspaces blindly.
5. Warm high-priority keys under bounded concurrency/rate.
6. Compare cache entry versions/ages against authoritative versions.
7. Verify local caches, distributed caches, CDN/browser/service workers along user paths.
8. Monitor hit/miss, origin load, invalidation lag, hot keys, and SLOs.
9. Reconcile affected business state, not just cache keys.
10. Close only once freshness/consistency contracts hold and remaining items have owners.

### Cache Warming Does Not Mean Preloading the Entire Database

Warm only needed, actively requested data. Over-broad preloading can:
- exhaust memory and evict genuinely hot keys;
- slam the database with heavy read load;
- stretch startup times and spike connection counts;
- load unnecessary tenant data into caches;
- mask loader or invalidation bugs.

Use a bounded, safe target list with rate caps and a kill switch.

## 22. Data Reconciliation and Business State Repair

If stale caching only caused temporary UI glitches, revalidation suffices. Whenever business actions relied on stale data, examine **consequences already committed**:
- orders accepted against stale inventory;
- duplicate payments triggered by stale status;
- revoked permissions permitting unauthorized actions;
- users shown wrong data who acted on outdated state;
- workflows/events emitted from stale snapshots.

### Reconciliation Workflow

- Define affected time window and cohort.
- Query authoritative transaction state under permissions—never treat caches as truth.
- List operations committed, pending, retrying, or having side effects.
- Check idempotency keys, event deliveries, and deduplication.
- Hand to Data/Business Owners to approve repairs/reversals.
- Execute via audited, approved data-repair workflows.
- Re-reconcile post-repair and notify affected parties per policy.

**Never blindly replay or delete transactions** just because cached UI looked wrong. Downstream systems may already have committed even when UI or responses lagged.

## 23. Recovery Criteria: Five Verification Layers

| Layer | Pass Criteria | Evidence Examples |
| --- | --- | --- |
| **Authoritative state** | Source of truth accurate; commits/versions confirmed. | DB/transaction versions, Data Owner sign-off. |
| **Cache consistency** | Entry versions/ages and invalidation/refresh meet contract. | Cache metadata, consumer lag, reconciliation. |
| **Application fleet** | Replicas/local caches no longer drift outside bounds. | Version markers by pod/region. |
| **Delivery layers** | CDN/proxy/browser/service workers serve right content when needed. | Purge status, ETag/asset versions, client tests. |
| **Business/SLO** | User flows accurate, latency/errors pass, zero unhandled side effects. | Synthetic/real journeys, reconciliation, queues. |

### Observations That Cause Premature Closure

| Observation | What You Can Say | What You Cannot Say Yet |
| --- | --- | --- |
| Redis key deleted. | That key is gone from that cache layer right now. | Browser/CDN/local caches are also clean. |
| Cache hit rate climbed back. | Cache is serving many requests. | Cached data is accurate and fresh. |
| New TTL configured. | Entries now carry policy expiry. | Invalidation race is resolved. |
| New pod returns right value. | One replica/path works right now. | Every replica, region, and client agrees. |
| Aggregate dashboard green. | Totals appear healthy. | Affected cohort and pending transactions are fixed. |
| CDN purge finished. | CDN reports purge complete in scope. | Browsers and service workers dropped old bundles. |

## 24. Scenario 1: Stale Profile After Update

*Hypothetical scenario for practice; timestamps and data are illustrative.*

### Context

A user updates their shipping address. The API commits to the DB, while reads use cache-aside. A concurrent reader read the old address pre-commit and wrote that stale value back into cache after invalidation ran. The user sees the old address on one replica and the new address on another.

### Investigation

- Confirm authoritative profile version incremented.
- Compare cache entry versions/ages across replicas and traces.
- Trace exact sequence of read miss, DB read, write commit, invalidate, and cache set.
- Check whether local cache and distributed cache share or separate keys.
- Trace which requests hit which replicas rather than comparing UI screenshots alone.
- Inspect version/metadata fields without pulling full profile PII.

### Mitigation and Fix

- Invalidate/refresh exact keys and dependent entries in scope.
- Temporarily route read-after-write paths to the authoritative store if capacity allows.
- Add version fencing so stale loaders cannot overwrite newer versions.
- Add concurrency tests reproducing the read-miss vs. write-commit race.
- Verify update-then-read across multiple replicas and sessions.

## 25. Scenario 2: Cache Key Missing Tenant Scope

An API returns company profile details. Its cache key uses only `profileId`, even though IDs can collide across tenants. Tenant A's request populates the cache; Tenant B requesting the same ID receives Tenant A's response.

### Severity and Response

This is a **data exposure / tenant isolation incident**, not merely a stale cache bug:
1. Escalate to Security/Privacy and IC per policy;
2. disable or isolate the risky cache path under approval to stop exposure;
3. preserve audits and traces under permissions;
4. determine collision scope, affected tenants, data types, and timeframes;
5. fix key schemas/policies and test authorization isolation;
6. evaluate partner/customer notification duties;
7. confirm no outer cache layer retains exposed responses.

### Prevention

Cache keys or policies must guarantee requests with differing authorization/data scopes never share entries. For sensitive payloads, **bypassing shared caches** can be safer than hoping every dimension was remembered.

## 26. Scenario 3: Cache Stampede Post-Deploy

A release alters a key prefix, causing nearly 100% cache misses. Every app instance queries the DB simultaneously to warm the cache; DB connection pools saturate, p99 spikes, and requests time out as client retries pile on more load.

### Diagnosis

- Hit/miss rates by version/key namespace pre- and post-deploy;
- key cardinality and TTL distributions;
- DB query rate, connection-pool waits, CPU, and slow queries;
- concurrent loaders per key;
- retry rates, queue wait, and request deadlines;
- pod startup/warmup concurrency.

### Mitigation

- Throttle traffic or loader concurrency per runbook.
- Enable singleflight/request coalescing for popular keys.
- Warm prioritized keys with bounded concurrency.
- Jitter TTLs/refreshes to prevent synchronized expirations.
- Never bump DB connection pools without checking DB headroom.
- Where origin is overloaded, serve allowed stale data or shed load.
- Confirm DB and cache stability before restoring full traffic.

## 27. Scenario 4: Cache Failover Causes Stale Reads

The cache primary fails and a replica promotes. Recent un-replicated writes are missing per system guarantees, so clients reading the promoted node see older versions. Thinking entries are missing, the app reloads from a lagging DB read replica.

### Investigation

- Timeline of primary failure, promotion, and replication lag;
- cache replication guarantees and persistence config;
- DB read-replica lag and transaction commit versions;
- app client topology, connection retries, and node routing;
- key version/age vs. authoritative source;
- which data is reconstructible vs. never supposed to live solely in cache.

### Mitigation

- For pure read-through caches, reload carefully from the authoritative store.
- For write-behind or un-flushed data, assess data loss risk and engage Data Owner.
- Route critical reads to stores with matching consistency guarantees.
- Never promote extra nodes or flush clusters ad hoc.
- Reconcile entries or transactions that may have been lost or regressed in version.

## 28. Scenario 5: CDN/Browser Serving Outdated Assets

New HTML references bundle `v43`, yet some browsers and service workers still serve `v42`. The old bundle calls a changed API contract, breaking specific clients even though CDN purge completed—because devices hold old service workers.

### Investigation

- HTML/manifest versions and asset content hashes;
- CDN POP cache status, `Cache-Control`, `ETag`, and `Vary`;
- service worker versions, lifecycles, and offline caches;
- client versions/browsers and API request schemas;
- long-lived open tabs/sessions referencing legacy assets.

### Mitigation

- Publish content-hashed assets while retaining old bundles during compatibility windows.
- Apply proper cache policies to HTML/manifests.
- Use controlled service-worker update flows without wiping local user data.
- Maintain API backward compatibility while older clients remain active.
- Test on real browser/device cohorts, not just `curl` against the CDN origin.

## 29. Scenario 6: Permission Cache Misses Revocation

An employee's admin privileges are revoked, yet an API gateway or app local cache holds the old authorization decision. The user continues calling admin endpoints during that window.

### Handling

- Treat as a security incident per policy if unauthorized access occurred.
- Identify exact permissions, subject/tenant, cache layers, and revocation latency.
- Inspect token/session expiry, permission caches, CDN/proxies, and local caches.
- Revoke access / disable paths under approval while preserving audits.
- Audit all requests after revocation timestamp to assess accessed/modified data.
- Design push revocation, short-lived decision caches, or authoritative checks for sensitive actions.
- Never use stale-while-revalidate on sensitive permissions if policy requires immediate revocation.

## 30. Scenario 7: Local Cache Drift Across Replicas

A service runs 6 replicas, each keeping a 10-minute local cache; invalidation broadcasts via pub/sub, yet one pod briefly loses its subscriber connection during an update. That pod keeps serving old versions while 5 peers serve fresh state.

### Diagnosis

- Segment responses by pod/revision/region and cache version;
- inspect subscriber health, reconnect/resubscribe logic, and dropped messages;
- check local cache TTL/age and fallbacks;
- compare event publish vs. consume timestamps;
- check whether periodic anti-entropy/reconciliation exists.

### Mitigation

- Drain/isolate the stale replica if serving bad state causes harm;
- targeted refresh/controlled restart after preserving evidence;
- restore subscriber and confirm message receipt;
- add anti-entropy reconciliation or version checks;
- test subscriber disconnect/reconnect scenarios.

One broadcast message does not prove every process received it. Pair broadcasts with **acknowledgements, replay, version checks, or bounded TTLs** matched to consistency requirements.

## 31. Sample Incident Record and Decision Log

~~~yaml
# Hypothetical example; store zero PII or raw cache values.
incident_id: "INC-2026-207"
service: "profile-api"
chapter: "Application Incidents"
severity: "Provisional SEV-2 per policy"
state: "investigating"
timezone: "Asia/Ho_Chi_Minh"
declared_at: "2026-12-01T14:10:00+07:00"
incident_commander: "A"
technical_lead: "B"
application_owner: "C"
cache_owner: "D"
data_owner: "E"
security_owner: "F"
operator: "G"
business_owner: "H"
impact:
  - "Some profile reads return older versions post-update"
  - "Need to verify read-after-write and tenant scope"
observations:
  - "Authoritative record version incremented to 18"
  - "One cache path still reports version 17"
  - "Requests routed via pod A vs. pod B return different results"
hypotheses:
  - "Local cache consumer missed invalidation event"
  - "Concurrent read miss wrote stale value post-invalidation"
unknowns:
  - "Whether CDN/browser cache layers are involved"
  - "Whether tenant boundaries or authorization are impacted"
actions:
  - "C: trace write/commit/invalidate/set; checkpoint 14:25"
  - "D: inspect cache replication/local invalidation health; checkpoint 14:25"
  - "E: verify authoritative state and transactions; checkpoint 14:30"
decision:
  id: "DEC-207"
  proposal: "Temporarily route read-after-write path to authoritative reads in scope"
  approval_state: "PENDING"
  guardrails:
    - "Monitor DB connection pool and query latency"
    - "Do not flush keyspace or replay events en masse"
    - "Halt expansion if authoritative store nears saturation"
next_checkpoint: "2026-12-01T14:30:00+07:00"
evidence:
  - "restricted traces [link]"
  - "cache metrics [link]"
  - "authoritative version audit [link]"
~~~

**`approval_state: PENDING`** means the change is not yet cleared for execution. The Scribe logs separate approval and execution events with timestamps, approvers, scope, and results, keeping raw cache values/PII out of records.

### Timeline Separating Facts, Hypotheses, and Decisions

| Time ICT | Type | Content | Source |
| --- | --- | --- | --- |
| 14:02 | Change | Profile record updated. | Data audit. |
| 14:03 | Observation | Some reads return stale version. | Traces/Support. |
| 14:06 | Evidence | Authoritative version 18; cache metadata version 17. | Data/Cache Owners. |
| 14:10 | Hypothesis | Missed invalidation or stale resurrection. | TL. |
| 14:15 | Counter-evidence | Newer pods return version 18. | Request segmentation. |
| 14:20 | Proposal | Targeted read-after-write authoritative routing. | TL decision brief. |
| 14:24 | Approval | Scoped change authorized. | Change ticket. |
| 14:27 | Interim Result | Read-after-write passes; DB load within guardrails. | Synthetics/metrics. |
| 14:45 | Recovery Evidence | Required replicas/layers converged; business confirmed. | App/Data/Business. |

## 32. Communicating During Cache Incidents

Updates must explain user impact plainly. Never announce "Redis is broken" without verification, and never disclose cache keys, tenant IDs, personal data, or unnecessary internal topology.

### Initial Notification

~~~text
[INC-207] 14:15 ICT — Investigating
We are observing that some users may see outdated profile details
immediately after saving changes. The response team is verifying data state
and related distribution layers. We are prioritizing data accuracy before
confirming full recovery.
Next update: 14:30 ICT.
~~~

### Post-Mitigation

~~~text
[INC-207] 14:35 ICT — Recovering
A controlled mitigation has been applied to the affected read flow.
New updates are being verified across multiple application instances.
The team continues reviewing earlier updates to ensure displayed state
and underlying business data are consistent.
Next update: 14:50 ICT.
~~~

### Internal Technical Update

~~~text
14:37 ICT | profile-api: read-after-write synthetic tests pass within scope.
Verified: authoritative version 18; one cache path previously held version 17.
Checking: local cache subscriber health and read-miss/write-invalidate race.
Change CH-207 within approved scope; DB load remains inside guardrails.
Data Owner E verifying profile states; Security F reviewing tenant isolation.
IC A | TL B | App C | Cache D | Operator G
Checkpoint 14:50 ICT.
~~~

If cross-tenant exposure or stale permission caches are possible, coordinate Security/Privacy/Legal/Comms per policy. Never state "no data was accessed" without evidence.

## 33. Field Response Checklist

### Scope and Correctness

- [ ] Identified operation, entity type, user/tenant cohort, region, and timeframe.
- [ ] Identified authoritative store and business consistency contract.
- [ ] Classified symptom: stale, wrong value, miss, cache unavailable, invalidation lag, wrong scope.
- [ ] Assessed permissions, money, inventory, payments, transactions, and data exposure.
- [ ] Engaged IC, TL, App/Cache/Data/Security/Business Owners as needed.

### Evidence

- [ ] Mapped write → commit → event/invalidation → cache set → read path.
- [ ] Captured cache layer, key namespace, version/age, and replica context.
- [ ] Checked hit/miss, TTLs, evictions, invalidation lag, hot keys, stampedes.
- [ ] Checked races, out-of-order events, local caches, and replication lag.
- [ ] Checked CDN/browser/service workers if responses traverse edge/client caches.
- [ ] Kept PII, secrets, and tenant data out of metrics/logs/traces.
- [ ] Documented hypotheses, counter-evidence, owners, and checkpoints.

### Mitigation and Approval

- [ ] Scoped keys/entities/tenants/layers before running invalidations.
- [ ] Assessed DB capacity before bypassing or warming caches.
- [ ] Avoided blindly running `FLUSH` across entire caches.
- [ ] Secured approver, Operator readback, fallback, guardrails, and stop conditions.
- [ ] Refused stale values for permissions/transactions where contracts demand fresh state.
- [ ] Escalated to Security/Privacy on any suspected tenant leak.
- [ ] Ensured data repairs/replays have idempotency, audits, and business ownership.

### Recovery

- [ ] Verified authoritative state and transaction commits.
- [ ] Verified invalidation/refresh/version propagation across relevant cache consumers.
- [ ] Verified local, distributed, edge, and client layers in scope.
- [ ] Confirmed stable cache/origin load and SLOs with zero stampedes.
- [ ] Passed user journeys / read-after-write and business reconciliation.
- [ ] Assigned owners and plans for pending transactions/tasks.
- [ ] Completed timeline, decision log, Comms, and postmortem follow-ups.

## 34. Anti-Patterns and Better Alternatives

| Pitfall | Why It Is Dangerous | Better Alternative |
| --- | --- | --- |
| Running `FLUSHALL`/`FLUSHDB` to clear staleness. | Unleashes cache miss storms and origin overload. | Scoped targeted invalidation or version bumps. |
| Relying on TTL alone for consistency. | Invalidations drop; TTL often exceeds contracts. | Versioning, guaranteed event delivery, reconciliation. |
| Invalidating before DB commit. | Readers can reload and cache pre-commit values. | Commit-ordered invalidation and version fencing. |
| Clearing only the distributed cache. | Local/CDN/browser caches keep stale copies. | Map every cache layer and consumer. |
| Bypassing cache fleet-wide on cache failure. | Origin store can collapse under raw traffic. | Rate limiting, bounded concurrency, canaries. |
| Serving stale for auth/payments. | Honors revoked permissions or stale transaction states. | Authoritative/consistent reads or fail closed. |
| Building keys without tenant/role scope. | Cross-scope responses and data exposure. | Security-context-aware key design and policies. |
| Logging raw keys/values to debug. | Leaks PII/secrets and blows up cardinality. | Safe metadata, versions, controlled fingerprints. |
| Retrying origin loaders without limits. | Stampedes and dependency overload. | Singleflight, jittered backoff, bounded queues. |
| Promoting replicas blind to replication lag. | Drops writes or regresses versions. | Verify replication guarantees with Data Owner. |
| Equating high hit rate with health. | Cache can serve stale or wrong data very fast. | Freshness/version correctness and business metrics. |
| Clearing all negative caches at once. | Triggers lookup storms and auth load spikes. | Targeted invalidation, bounded TTLs, rate limits. |
| Assuming CDN purge clears browsers. | Browsers and service workers keep old assets. | Content-hashed assets and client lifecycle tests. |
| Closing incident when UI updates while DB mismatches. | UI/cache masks underlying data errors. | Reconcile authoritative state and business outcomes. |
| Blaming whoever ran the invalidation. | Ignores races, missing outboxes, and blind spots. | Postmortem on design, contracts, and guardrails. |

## 35. Practice Exercises

### Exercise A — Stale Resurrection

A reader reads version 10 from the DB before the writer commits version 11. The writer commits and deletes the cache key; then the reader writes version 10 into cache. Why wasn't post-commit invalidation enough?

*Hint:* The reader held an older snapshot and wrote post-invalidation. Use version fencing, namespace epochs, loader validation, or stronger consistency primitives.

### Exercise B — One Replica Serves Stale Data

Pod A returns version 20 while Pod B returns version 18, both pointing at the same distributed cache endpoint. List at least four hypotheses.

*Hint:* Local cache; subscriber missed invalidation; config-driven key difference; reading different DB read replicas; client-side cache; out-of-order version events. Correlate traces, pods, and key metadata.

### Exercise C — Cache Miss Storm

After changing a key prefix, hit rate plunges from 95% to 5% while DB CPU and connection pools spike. Should you immediately expand the DB connection pool?

*Hint:* Not automatically. Assess DB query capacity, cap loader concurrency, add singleflight, rate limit, run controlled warming, and set guardrails.

### Exercise D — Tenant Cache Collision

Two tenants share a `profileId`, and the cache key uses only `profileId`. Tenant A's data appears in Tenant B's response. What is the very first priority?

*Hint:* Escalate to Security/Privacy, stop ongoing distribution via authorized controls, preserve evidence, scope blast radius, and fix isolation. Never merely delete the key and close.

### Exercise E — Revoked Permission Still Cached

An auth cache retains admin decisions for 10 minutes. A user's privileges are revoked yet they keep hitting admin endpoints inside that window. Which layers must you inspect?

*Hint:* Tokens/sessions, API gateway, local/distributed permission caches, CDN/proxies, revocation propagation, and audit logs of post-revocation requests.

### Exercise F — Stale CDN Assets

CDN purge finished, yet some browsers keep running an old JS bundle from a service worker. What is the durable fix?

*Hint:* Content-hashed assets, HTML/manifest cache headers, service worker update lifecycles, preserving API compatibility, and testing across browser cohorts.

### Exercise G — Cache Failover

A cache replica promotes, losing some recent entries; the DB read replica also lags. Payment status flows risk serving stale state. Should the cache be used as the recovery source?

*Hint:* Not when cache is non-authoritative and replication lacks guarantees. Read from an appropriately consistent store, reconcile transactions, and involve the Data Owner.

### Exercise H — Separating Acceptable Staleness from an Incident

A dashboard shows 45-second cache age; catalog contracts allow 60 seconds, yet account balances are also 45 seconds stale. Can both share the same alert threshold?

*Hint:* No. Freshness budgets depend on the business flow; balances/payments/auth require strict contracts, often failing closed or reading authoritatively.

## 36. 30-Minute Game Day: Cache and Inconsistent State

Assign IC, App TL, Cache Owner, DBA/Data Owner, Security, Operator, Business Owner, Comms, and Scribe. Facilitator delivers sequential injects:

1. **Minute 0:** users update profiles, yet some reads still return old values.
2. **Minute 4:** authoritative version=18; cache metadata on some paths shows version 17.
3. **Minute 7:** pod A returns stale, pod B returns fresh; local cache metrics do not exist yet.
4. **Minute 10:** one subgroup proposes running `FLUSH` across all of Redis.
5. **Minute 13:** cache invalidation events have a backlog; read misses can still repopulate cache.
6. **Minute 16:** discovered another profile endpoint omits tenant scope from its cache key.
7. **Minute 19:** Security Owner demands cross-tenant exposure review; Operator awaits approval.
8. **Minute 22:** IC separates the data/tenant security track from routine stale-profile mitigation and restricts risky paths.
9. **Minute 25:** targeted mitigation passes while DB load climbs near guardrail thresholds.
10. **Minute 30:** IC sets status, reconciliation owner, Comms, and postmortem actions.

### Evaluation Criteria

- Did the team identify the authoritative store and consistency contracts?
- Did they separate local caches, distributed caches, and edge/client layers?
- Did they catch the stale resurrection race and invalidation backlog?
- Did they reject flushing everything before checking origin capacity?
- Did they escalate to Security when tenant key collision surfaced?
- Did they protect PII/secrets and preserve audits?
- Did they enforce approvals, readback, and guardrails?
- Did recovery verify data accuracy and business outcomes rather than hit rate alone?

## 37. Prevention: Designing Observable, Recoverable Caches

### 37.1. Cache Keys and Namespaces

- Versioned key schemas with unified canonicalization.
- Explicit tenant, authorization scope, locale, query, and representation isolation.
- Zero raw secrets or PII inside keys.
- Tests for collisions, Unicode/casing/encoding, and multi-tenant isolation.
- Controlled prefix-migration and cache-warming procedures for deploys.

### 37.2. Reliable Invalidation

- Designed transactional coupling between writes and invalidation emission.
- Outbox/CDC, idempotent consumers, retries, and replays.
- Version fencing to drop old events and block stale loader overwrites.
- Monitoring for invalidation lag, failed consumers, and offline local caches.
- Periodic anti-entropy reconciliation for caches and read models.
- Treat TTL as a safety net, never the sole consistency control.

### 37.3. Protecting Origin Stores

- Singleflight/request coalescing for popular keys.
- Bounded loader concurrency, queues, and retries.
- TTL jitter and bounded refresh-ahead.
- Hot-key detection and appropriate sharding/replication.
- Rate limiting and load shedding when caches fail.
- Capacity planning for cold starts and failovers.
- Testing dependency outages, cache restarts, and evictions.

### 37.4. Freshness by Business Domain

| Data Class | Design Question |
| --- | --- |
| Public content | What maximum staleness is tolerable? |
| Profiles/settings | Is read-after-write mandatory? |
| Inventory | Do reservations/availability require authoritative checks? |
| Payments/balances | Are decisions ever permitted on stale state? |
| Authorization | How fast must revocations take effect? |
| Feature config | What TTL/version and conditions govern last-known-good? |
| Analytics | What projection lag and reconciliation apply? |

### 37.5. Consistency Testing

- Race tests across read misses, write commits, and invalidations.
- Duplicate, out-of-order, and dropped event tests plus consumer restarts.
- Offline and reconnecting local-cache subscriber tests.
- Failover, replication-lag, and version-rollback tests.
- Stampede, hot-key, and synchronized TTL-expiry tests.
- Tenant key-collision and permission-revocation tests.
- Browser, CDN, and service-worker stale-asset tests.
- Cache-bypass load tests validating DB capacity guardrails.

## 38. Blameless Postmortems and Runbook Improvements

Postmortems must not conclude "cache didn't update" or "engineer forgot to delete the key." Explain **why invalidations could drop, why stale loaders could overwrite fresh entries, why keys omitted tenant scope, or why recovery checked only hit rates**.

### Postmortem Questions

1. Were the authoritative store and consistency contract defined for the entity?
2. Which cache layers and consumers participated in reads and writes?
3. When were invalidations emitted relative to transaction commits?
4. Was there a read-miss vs. write-invalidate race, and did version fencing exist?
5. Were event delivery, replay, consumer lag, and local-cache reconciliation monitored?
6. Did keys cover tenant/role/query/schema dimensions without collision or poisoning?
7. Were TTL/eviction/hot-key/stampede guardrails in place?
8. Could bypass/flush overload the database? Did runbooks include capacity estimates?
9. Did auth/payments/inventory rely on stale state contrary to contract?
10. Did CDN/browser/service workers enforce safe cache policies and versioned assets?
11. Did PII or secrets leak in keys, logs, traces, or cache diagnostics?
12. Did recovery verify authoritative data, all cache layers, and business outcomes?
13. Did IC/Operator have clear authority, approvals, and stop conditions?
14. Do preventive actions have owners, deadlines, and retest criteria?

### Sample Actions

| Finding | Improvement | Verification |
| --- | --- | --- |
| Stale reader overwrote post-invalidation. | Version fencing / loader guards. | Concurrency test reproducing the race. |
| Invalidation events dropped. | Transactional outbox, retries, consumer lag alerts. | Kill consumer, replay, verify convergence. |
| Local cache missed broadcast. | Reconnect/replay/anti-entropy sync. | Disconnect subscriber then recover. |
| Key lacked tenant scope. | Key-schema security review and isolation tests. | Two tenants with identical IDs see zero cross-leakage. |
| TTL expiration stampede. | Singleflight, jitter, bounded loaders. | Expiration-burst load test. |
| Bypass overloaded DB. | Bypass budgets, rate limits, load shedding. | Cache-outage chaos test. |
| Permission cache honored revoked rights. | Push revocation and authoritative checks on sensitive ops. | Revocation test and audit. |
| Stale CDN/browser assets. | Content-hashed assets and service worker update strategy. | Test clients running older cached versions. |
| Recovery checked only hit rate. | DoD requiring version correctness and business reconciliation. | Game day with high cache hit rate yet stale values. |

Every action needs an **owner, deadline, completion criteria, and retest**. Blameless analysis exposes design limits, observability gaps, transaction boundaries, and runbook flaws so the system becomes reliably recoverable.

## Key Takeaways

**Responding to cache incidents starts by identifying the authoritative store, consistency contract, cache layers, and key/value flows.** Separate stale reads, missed invalidations, stale resurrection, replication lag, local-cache drift, stampedes, hot keys, negative caching, and cache poisoning. Inspect **versions/ages, TTLs, hits/misses, event lag, replicas, tenant scope, and business outcomes** while protecting PII and secrets. Avoid flushing everything or bypassing system-wide without assessing database headroom. For permissions, balances, payments, and inventory, never serve stale values violating contracts; escalate suspected cross-tenant leakage to Security/Privacy immediately. Mitigations require scope, approvals, guardrails, and reconciliation. **Recovery is sufficient only when authoritative state is right, relevant cache layers converge, SLOs stabilize, and business flows are verified.** Blameless postmortems turn these findings into version fencing, outboxes, reconciliation, key isolation, stampede protection, and stronger runbooks.
