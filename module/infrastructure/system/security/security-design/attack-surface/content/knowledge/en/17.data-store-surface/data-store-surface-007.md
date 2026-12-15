# Cache

Caches temporarily store data or computation results to reduce latency, lower origin load, and improve availability. Caches can live in browsers, CDNs, reverse proxies, applications, runtime libraries, Redis, Memcached, database caches, or distributed platforms. Because caches are typically added for performance, development teams sometimes treat them as regenerable copies and skip controls applied to primary databases. This mindset can lead to data leaks across users or tenants, serving stale content, cache poisoning, unauthorized cache server access, and resource exhaustion.

A **cache** is a temporary storage layer holding data, responses, or processing outputs for reuse over a defined duration or policy. The cache attack surface spans stored data, cache key construction, cache hit/miss conditions, TTLs, invalidation, read/write permissions, serialization, network connections, replication, persistence, eviction, and intermediate caching layers.

Within the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, inventorying caches helps identify what data is stored where, who can read or write it, whether cache keys properly isolate identities and tenants, how long sensitive content persists, when caches are purged, and whether requests can receive another user's data. The goal is to gain caching benefits while preserving access boundaries, data integrity, and lifecycle control.

## 1. Where does caching sit in the architecture?

A request may pass through multiple caching layers before reaching the origin. Each layer may use different keys, TTLs, and policies; therefore, purging one layer does not guarantee data is removed from all remaining layers.

Common cache types:

- **Browser cache:** stores responses, images, scripts, stylesheets, and web data on user devices.
- **CDN/edge cache:** stores content near clients to reduce latency and origin load.
- **Reverse proxy cache:** stores HTTP responses at gateways or proxies.
- **Application cache:** stores query results, objects, sessions, or computed data inside application processes.
- **Distributed cache:** shares data across instances, commonly using Redis, Memcached, or equivalent services.
- **Database cache:** buffer pools, query caches, or database-provided caching layers.
- **Object cache:** stores objects by key, metadata, or processing results.
- **DNS cache:** stores name resolution results according to TTL.
- **Build/package cache:** stores dependencies, artifacts, or image layers to speed up pipelines.

### Example Request Path

~~~~mermaid
flowchart LR
    C["Browser / mobile client"] --> B["Browser cache"]
    B --> E["CDN / edge cache"]
    E --> P["Reverse proxy cache"]
    P --> A["Application"]
    A --> D["Distributed cache"]
    D --> DB["Database / origin"]
    E -. "miss / revalidate" .-> P
    P -. "miss" .-> A
    D -. "miss" .-> DB
    classDef client fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef cache fill:#eaf2ff,stroke:#4776b8,color:#16365c
    classDef origin fill:#eaf7ef,stroke:#43845a,color:#17452a
    class C client
    class B,E,P,D cache
    class A,DB origin
~~~~

The diagram is a conceptual model. Real systems may omit layers or apply caches differently. When inventorying, trace cache hits/misses, where data is generated, where it is stored, and which components can read or modify content.

## 2. Cache hits, cache misses, and data boundaries

A cache hit occurs when a request finds a matching entry under the current key and policy. A cache miss occurs when the entry is absent, expired, or fails conditions. The application usually fetches from the origin and may write the result into the cache.

Simplified flow:

1. A request arrives with attributes such as method, URL, user, tenant, locale, and headers.
2. The cache layer builds a key from selected attributes.
3. If a valid entry exists, the cache returns stored data.
4. On a miss, the request proceeds to the application or origin.
5. The result is authorized, normalized, and optionally written to the cache.
6. The entry remains until its TTL expires, it is invalidated, or it is evicted.

Crucially, the cache key must accurately represent every attribute that alters content or access permissions. If a response varies by user or tenant yet the key relies solely on URL, one user can receive a response generated for another.

### Caching Is Not an Authorization Layer

A cache can serve data without calling the origin again. Therefore, reading a cache entry does not mean the request was authorized. Permissions must be verified before returning sensitive data, and cache keys/policies must preserve those boundaries.

## 3. Cache keys and user/tenant isolation

A cache key is the identifier used to locate an entry. Keys may derive from URL, method, query, headers, locale, tenant, user, resource version, or a combination of attributes.

### Risk of Under-Specified Cache Keys

Suppose an API returns user profile details, yet the cache key uses only a shared path. User A's request populates the entry first; User B's subsequent request receives User A's entry if the cache fails to distinguish identities. Similarly, two tenants hitting the same endpoint can mix data if tenant context is omitted from the key or cache scope.

Questions to verify:

- Does the response vary by user, group, role, or tenant?
- Do any headers or cookies alter response content?
- Which query parameters affect results or access rights?
- Do locale, currency, feature flags, or API versions produce different responses?
- Is cache key normalization consistent across CDN, proxy, and application?
- Could two distinct URLs produce the same key after normalization?
- Could one URL produce the same key yet return different content depending on headers/session?

### Key Design Principles

- Include every attribute that varies content and is cacheable.
- Scope by tenant/user whenever responses are specific to a tenant/user.
- Prefer caching objects by internal ID and verified version.
- Normalize keys once under explicit rules.
- Never put raw tokens, cookies, or secrets into keys.
- If you cannot prove keys cleanly isolate data, do not cache sensitive responses in shared layers.
- Check for collisions, length limits, and character sets.
- Prevent client-controlled keys from creating unbounded namespaces.

### Tenant-Scoped Key Example

~~~~text
catalog:v3:tenant-42:product-815
~~~~

This example illustrates embedding tenant and schema version in the key. Tenant ID must come from server-verified identity, never trusted directly from client claims. Including a tenant ID in the key also does not replace resource authorization.

### When Should User Identity Be Omitted From Keys?

Not every cache needs per-user keys. Public data or content identical for everyone can share keys for efficiency, provided the response truly does not depend on permissions, sessions, tenants, or personal attributes. Clearly classify data and prove cacheability before sharing entries.

## 4. Cache poisoning and response integrity

Cache poisoning occurs when untrusted input alters cached content, causing other requests to receive wrong or malicious responses. Root causes include cache keys, header handling, host routing, query normalization, origin behavior, or cache write permissions.

Scenarios:

- Cache keys ignore headers that affect response content.
- Origins generate responses from unverified Host or forwarded headers.
- CDNs and origins normalize URLs differently.
- Caches store error responses or redirects containing client-controlled data.
- Users can write objects into a cache namespace read by another application.
- A worker writes cache entries without verifying the data source.
- Cache key collisions across object types or tenants.

### Mitigations

- Precisely define cache keys and which headers/queries participate in keys.
- Strip or overwrite untrusted forwarded headers at the edge.
- Cache only responses with stable semantics and verified permissions.
- Do not cache error responses, redirects, or personal responses unless permitted by policy.
- Verify data sources before writing to cache.
- Separate namespaces/prefixes by application, tenant, and environment.
- Restrict cache write access to specific producers.
- Test cache hits using requests from different identities.
- Monitor abnormal content shifts and cache miss/hit ratios.

Cache poisoning does not necessarily require direct access to the cache server. Requests passing through proxies or applications can taint shared entries if cache policies are flawed.

## 5. Caching private data and HTTP cache policies

HTTP cache policies govern how browsers, proxies, and CDNs store responses. Select directives according to data classification.

| Directive | General Meaning | Notes |
|---|---|---|
| public | Response may be stored by shared caches | Use only when content may be shared |
| private | Only private caches like browsers may store | Does not guarantee sensitive data was handled safely |
| no-store | Caches must not store the response per HTTP semantics | Suitable for sensitive content that must avoid caching |
| no-cache | May be stored but must revalidate before reuse | Does not mean "do not store" |
| max-age | Duration response remains fresh | Balance volatility and sensitivity |
| s-maxage | TTL for shared caches | Can differ from browser max-age |
| must-revalidate | Once stale, must verify before reuse | Requires working origin/revalidation |
| stale-while-revalidate | May serve stale while revalidating | Use only when stale data is acceptable |
| Vary | Specifies request headers affecting representation | Cache keys must honor Vary accurately |

Example response for versioned public assets:

~~~~http
Cache-Control: public, max-age=31536000, immutable
~~~~

Example response for personal data that must not be stored:

~~~~http
Cache-Control: no-store
~~~~

Example response cacheable by browsers but not shared caches:

~~~~http
Cache-Control: private, max-age=300
~~~~

These examples are templates only. Select directives based on business requirements, HTTP standards, browser/CDN behavior, and data policy. Never assume `private` equals encryption or authorization; it strictly governs HTTP caching semantics.

### Vary and Header-Dependent Content

If responses vary by `Accept-Language`, `Accept-Encoding`, or other headers, caches must handle `Vary` accordingly. If responses depend on cookies or `Authorization`, evaluate separately instead of blindly adding all headers to the key. Shared caches may ignore or handle certain headers differently by configuration; test actual provider behavior.

## 6. TTL, freshness, and stale data

Time-to-live (TTL) defines how long an entry is considered valid under cache policy. Overly long TTLs can keep serving outdated data or revoked permissions. Overly short TTLs raise origin load and risk cache stampedes.

### Selecting TTL by Data Type

| Data | Reference TTL Profile | Considerations |
|---|---|---|
| Content-hashed public assets | Long | URLs change when content changes |
| Public product catalogs | Short to medium | Prices, inventory, and campaigns change |
| User profiles | Short or no shared caching | Permissions and personal data |
| Permissions/roles | Very short or explicit invalidation | Revocations must take effect promptly |
| Sessions | Per session policy | Logout, revocation, and idle timeouts |
| Feature flags | Short or push invalidation | Changes can alter security behavior |
| DNS | Per record and resolver TTL | Stale caches prolong cutovers |
| Token/revocation state | Per security requirement | Avoid relying on stale revocation states |

TTLs must be paired with invalidation mechanisms. For access rights, logout, or account disabling, waiting on TTL alone is often insufficient when tight revocation windows are required.

### Stale Data

Stale entries may still be served under `stale-while-revalidate` or similar policies. This aids availability, provided you classify which data tolerates staleness. Public display data may tolerate a few minutes; locked accounts, admin rights, or payment status often require near-real-time checks.

## 7. Invalidation, purging, and privilege revocation

Invalidation marks entries unusable or removes them from the cache. It can target keys, tags, namespaces, versions, objects, or entire caches.

Risks:

- Purging only the application cache while CDNs/browsers keep stale copies.
- Delayed invalidation or dropped invalidation messages.
- New keys mismatching old keys, leaving sensitive entries behind.
- Broad invalidations wiping other tenants' data or causing load spikes.
- Permission caches not purged when user privileges are revoked.
- Consumers processing stale events or out-of-order updates.

### Designing Invalidation

- Identify every cache layer that could hold the data.
- Attach versions or tags for targeted invalidation.
- Use events with retries, idempotency, and dead-letter handling.
- Add reconciliation mechanisms in case events are lost.
- Prefer failing closed for permission or entitlement caches when state is unknown.
- Verify invalidation completes across edge, proxy, application, and distributed caches.
- Log requester, reason, key/tag, and outcome.
- Maintain an emergency purge procedure for exposed sensitive data.

### Cache Busting via Versioning

For public assets, embedding content hashes or versions in URLs enables safe releases: new assets get new URLs while old assets expire naturally. For private data or permissions, versioning does not replace access revocation; ensure old URLs/objects cannot be accessed without authorization.

## 8. Cache stampede, thundering herd, and resource exhaustion

A cache stampede happens when many concurrent requests hit a cache miss or expired entry and all call the origin to recompute the same data. A thundering herd occurs when many requests rush a resource simultaneously after an event such as a restart, invalidation, or synchronized expiration.

Impact:

- Origin/database overload.
- Exhausted CPU, memory, connection pools, or workers.
- Timeouts and retries amplifying load.
- Cache servers pressured by write/read spikes.
- Hot tenants or keys degrading other tenants.

### Mitigations

- Use request coalescing/single-flight so one request recomputes while others wait.
- Add TTL jitter so keys do not expire simultaneously.
- Use `stale-while-revalidate` when data permits.
- Cap concurrency and timeouts toward the origin.
- Apply circuit breakers and backpressure.
- Limit object sizes and entry counts.
- Enforce per-tenant/per-user quotas or rate limits.
- Perform controlled pre-warming for critical keys.
- Avoid infinite retries when caches/origins fail.

### Cache Key Cardinality

If clients can generate unbounded key variations via queries, headers, or identifiers, caches can fill with rarely used entries. Restrict valid parameters, canonicalize keys, and enforce per-namespace quotas to reduce cache pollution risks.

## 9. Cache server exposure and network security

Distributed caches typically sit on internal networks for low latency. That does not mean cache servers should be open to every workload in the VPC/VNet or cluster.

Check:

- Do Redis/Memcached or cache endpoints have public IPs?
- Are ports open to all IPv4/IPv6 addresses or unnecessary subnets?
- Can non-application workloads connect?
- Does the cache reside in a dedicated subnet or network segment?
- Is TLS or private connectivity enforced across untrusted networks?
- Is the cache reachable from workstations, VPNs, or dev environments?
- Do security groups, firewalls, or NetworkPolicies restrict sources?
- Are admin, metrics, or replication ports exposed?

### Network Principles

- Never expose distributed caches directly to the Internet.
- Allow only specific application identities or workloads to connect.
- Separate production caches from development/test.
- Use subnets/private endpoints and proper firewall policies.
- Restrict egress so unnecessary workloads cannot reach caches.
- Control client ports, cluster buses, replication, and management endpoints alike.
- Log flows and detect new connection sources.

A private IP address is not authentication. When multiple workloads share a network, combine network segmentation with distinct identities and credentials.

## 10. Authentication, authorization, and namespace isolation

Cache servers must authenticate clients and restrict allowed operations. If all apps share one password or an all-powerful Redis ACL user, compromising one workload exposes data across many services.

Measures:

- Enable authentication per platform capabilities.
- Issue separate users/credentials per application or workload.
- Apply ACLs by command, key pattern, and channel where supported.
- Restrict read, write, delete, flush, configuration, and replication rights.
- Separate namespaces/prefixes by application, tenant, and environment.
- Prevent normal applications from running admin commands or flushing the entire cache.
- Rotate credentials and revoke upon workload decommissioning.
- Store secrets in a secret manager, never hardcoded in images or repositories.
- Use TLS/mTLS where appropriate and verify certificates.

### Namespaces Do Not Automatically Create Security Boundaries

A prefix like `tenant-a:` organizes keys, yet does not stop an over-privileged client from reading `tenant-b:`. Enforce key scopes via ACLs, proxies, or policies. If a cache provider lacks strong isolation, consider dedicated instances for sensitive workloads or datasets.

## 11. Redis, Memcached, and common cache stores

Each cache engine has a distinct security model. Never apply a single port and command checklist across all products.

### Redis

Items to check:

- Network bind and protected mode.
- Authentication and ACL users.
- TLS, certificates, and client verification if configured.
- Permitted command categories and key patterns.
- Administrative commands such as `CONFIG`, `ACL`, `FLUSHDB`/`FLUSHALL`, `MODULE`, and replication.
- RDB/AOF persistence and file read permissions.
- Replication, cluster bus, and Sentinel endpoints.
- Snapshots, backups, and logs containing data.
- Versions, modules, and patch levels.

Avoid using a single user with all-command/all-key rights across apps when scoped ACL users can be created. Restrict administrative commands and configuration changes to operators.

### Memcached

Items to check:

- Listeners bound only to required interfaces.
- No UDP/TCP exposure broader than needed.
- Network policies restricting clients.
- SASL/TLS if supported by version and deployment.
- Do not skip segmentation simply because Memcached is traditionally deployed in trusted networks.
- Limit item size, memory, connections, and slab behavior per workload.

Memcached deployments vary significantly across versions and platforms; verify actual authentication and encryption rather than assuming they are enabled.

### Managed Cache Services

With managed services, the provider manages parts of the infrastructure, while customers remain responsible for network access, identities, ACLs, encryption settings, data classification, backup/restore, logging, and client configs. Distinguish provider-operated controls from customer-configured controls.

## 12. Serialization, deserialization, and object integrity

Applications often serialize objects before caching and deserialize them on read. If cached data can be tampered with by clients or other workloads, deserialization can introduce logic flaws or execution risks depending on format and library.

Risks:

- Deserializing untrusted data via formats capable of instantiating objects or invoking code.
- Not validating schema/version when reading entries.
- Cached objects holding outdated class/type definitions after new deployments.
- Key collisions causing one object type to be read as another.
- Cache entries altered without integrity checks.
- Compressing or parsing oversized entries consuming excessive resources.

Mitigations:

- Use simple data formats with explicit schemas and safe parsers.
- Avoid native object deserialization for data writable by untrusted sources.
- Verify type, schema version, length, and fields before use.
- Include versions in keys or envelopes to avoid reading incompatible entries.
- Allow only authorized producers to write to each namespace.
- Use MACs/signatures when integrity must hold across trust boundaries; manage keys separately.
- Cap sizes, nesting depth, and parsing cost.
- Purge or migrate old entries when schemas change.

Encrypting stored data does not replace integrity checks or authorization. If multiple workloads share a decryption key and write rights, an attacker can craft cryptographically valid yet semantically invalid entries.

## 13. Caching sessions, tokens, and permissions

Session caches may store session IDs, login state, or session attributes. Token caches may store token introspection results, revocation statuses, or credential metadata. Permission caches may store roles, entitlements, and authorization decisions.

Risks:

- Sessions remaining valid after logout or account disabling.
- Permission caches retaining old rights after user downgrades.
- Revocation lists or token statuses cached too long.
- Cache keys omitting issuer, audience, or tenant.
- Predictable session IDs or session IDs leaked in logs.
- Session entries overwritten or shared across users.

Mitigations:

- Use random session IDs containing no personal data.
- Bind sessions to identity and required context.
- Set TTLs per idle timeout and absolute lifetime.
- Invalidate on logout, password reset, account disabling, or privilege changes.
- For sensitive permissions, use short TTLs or check authoritative state.
- Differentiate token caches by issuer, audience, subject, and scope.
- Avoid storing raw credentials if minimal verification results suffice.
- Audit high-impact changes to session/permission caches.

Never rely on stale caches as the sole decision source for admin rights, funds transfers, or high-impact actions when policy requires real-time state.

## 14. Caching sensitive data, encryption, and data lifecycle

Caches can hold copies of sensitive data even when primary databases are well protected. Data may persist in memory, snapshots, swap, dumps, backups, replicas, or logs.

Evaluate:

- Which data is permitted to be cached?
- Must full records be cached, or only minimal fields?
- Is data classified by sensitivity?
- Can cache memory be written to swap or dumps?
- Is persistence enabled, and where do files reside?
- Do backups contain cache entries or session data?
- Who can access hosts, consoles, or managed service snapshots?
- Do TTLs and retention fit the purpose?

Mitigations:

- Cache only necessary data.
- Minimize cached fields and retention durations for sensitive data.
- Encrypt in transit and at rest per threat model.
- Protect dumps, snapshots, swap, and backups.
- Restrict read access to host memory/diagnostic interfaces.
- Never write cache values into application logs.
- Delete or invalidate entries when source data is deleted or classification changes.
- Maintain purge and post-incident verification procedures.

Encryption at rest in managed caches does not protect data from principals granted read access to the cache. Authorization, network controls, and credential hygiene remain essential.

## 15. Replication, clustering, and consistency

Distributed caches may use replication or clustering for availability and throughput. Misconfiguration can widen access, replicate sensitive data unexpectedly, or create inconsistent state.

Check:

- Which authentication and encryption protect replication links?
- Do nodes/replicas share the same network boundary as clients?
- Are cluster buses or gossip ports exposed?
- Can failover route workloads to nodes lacking equivalent protections?
- Are ACLs and configs consistent across primaries and replicas?
- How does replication lag affect permission/session states?
- Do key migrations or resharding preserve namespaces?
- Are backups and snapshots protected identically to primaries?

### Consistency and Permissions

If permission caches or revocation states replicate asynchronously, one node may serve stale state after another node receives invalidation. Define consistency requirements by data type and choose appropriate mechanisms. For critical security states, fail closed or re-verify against the authoritative source when uncertain.

## 16. Eviction policies and cache-full behavior

Eviction removes entries when caches need memory or per policy. Algorithms may rely on LRU, LFU, TTL, or engine-specific policies.

Risks:

- Critical permission/session entries evicted prematurely, spiking origin load or altering behavior.
- Full caches causing failed writes and unsafe application fallbacks.
- High key cardinality pushing hot entries out of the cache.
- One tenant saturating a shared cache.
- Misconfigured memory limits causing restarts or failovers.

Mitigations:

- Define eviction policies and write-failure behavior.
- Segregate caches by workload or data class where needed.
- Enforce per-tenant/namespace quotas and size limits.
- Monitor evicted keys, memory fragmentation, and rejected writes.
- Never use caches as the sole store for unrecoverable data.
- For sessions/permissions, define clear fallbacks and never default-allow on cache miss/error.
- Validate capacity plans with controlled load testing.

Cache misses must never lead to authorization bypasses. When caches are unavailable, applications must query authoritative sources or deny operations per policy.

## 17. Cache key cardinality, cache pollution, and multi-tenant fairness

Clients can generate many request variants via query parameters, headers, or resource IDs. If every variant creates a new entry, caches can suffer pollution and memory exhaustion.

Controls:

- Include only meaningful query parameters in keys.
- Canonicalize parameter ordering and encoding consistently.
- Ignore tracking parameters that do not alter content.
- Limit key lengths and variants per identity.
- Apply per-tenant quotas or rate limits.
- Monitor new keys, hit ratios, and evictions per namespace.
- Separate workloads with different traffic profiles or sensitivity.
- Never let clients arbitrarily pick cache namespaces.

Consider fairness in shared caches. One tenant can consume most memory or connection pools, degrading other tenants even without cross-tenant data access.

## 18. Cache poisoning via HTTP headers and URL normalization

Caching layers and origins may interpret requests differently. Discrepancies in Host, path, query, percent-encoding, duplicate headers, or content negotiation can cause two requests to share a cache key while the origin processes them differently.

Review points:

- Are `Host` and forwarded host headers normalized and verified?
- Do paths handle encoded slashes, dot segments, repeated slashes, and casing identically to the origin?
- Are query parameters sorted or stripped consistently?
- Which headers participate in cache keys?
- Which headers are stripped, merged, or overwritten at proxies?
- Is `Vary` supported accurately at every layer?
- Do redirects depend on request headers?
- Do caches store 4xx/5xx or unintended responses?

Mitigations include inspecting request normalization end to end across CDN, proxy, and origin; defining a canonical request representation; caching only verified responses; and testing valid request variants in permitted environments.

## 19. Logging, monitoring, and anomaly detection

Caches need telemetry sufficient to trace where data was served from, who accessed it, and what changes occurred. Avoid logging full values since caches may contain tokens, sessions, or personal data.

Useful fields:

- Cache instance/cluster and namespace.
- Masked key ID or key hash, rather than raw keys when sensitive.
- Operation: get, set, delete, expire, invalidate, flush, or admin.
- Hit/miss, remaining TTL, size, and eviction.
- Application/workload identity and tenant context.
- Source network, client version, and environment.
- Latency, timeouts, retries, connection counts, and memory usage.
- ACL/auth failures and rejected commands.
- Invalidation event ID, producer, and outcome.
- Configuration, persistence, replication, and access policy changes.

### Alerts

- Cache endpoints receiving connections from new workloads or subnets.
- Spikes in authentication failures or ACL denials.
- Admin or flush commands invoked outside change windows.
- Abnormal surges in key cardinality, write rate, or memory.
- Cache hits returning content differing from origin or wrong tenant.
- Growing invalidation backlogs, event failures, or replication lag.
- Rapid rises in evictions/rejected writes.
- Mass cache misses overloading the origin.
- Session/permission entries persisting past TTL or revocation.
- Persistence/snapshots enabled or created out of policy.

Never log tokens, cookies, session values, or sensitive data. Use correlation IDs and key hashes to trace without exposing contents.

## 20. Cache inventory

Every cache surface needs a record of its data, key policy, permissions, and lifecycle.

| Field | Details to Record |
|---|---|
| Cache ID | Identifier |
| Type/engine | Browser, CDN, proxy, application, Redis, Memcached, or managed service |
| Environment | Development, staging, production |
| Network endpoint | Host, port, private/public, subnet, and protocol |
| Owner | Application team and operations team |
| Data class | Public, internal, confidential, personal, or credential-related |
| Producers | Workloads permitted to write entries |
| Consumers | Workloads/users permitted to read entries |
| Key schema | Namespace, tenant/user scope, version, and normalization |
| TTL/freshness | Default TTL, max TTL, and stale policy |
| Invalidation | Key/tag/version/event and purge workflow |
| Authentication | Client identities, credentials, and ACLs |
| Authorization | Command/key pattern/tenant scope |
| Encryption | In transit, at rest, and key management |
| Persistence | RDB/AOF/snapshots/backups and retention |
| Replication | Nodes, regions, cluster bus, and consistency |
| Capacity | Memory, object size, quotas, eviction, and rate limits |
| Monitoring | Hit/miss, latency, eviction, auditing, and alerts |
| Evidence | Config, access policies, test results, and review date |

### Discovery Sources

- Application configs, source code, and framework cache settings.
- CDN, reverse proxy, and HTTP response header configurations.
- Browser/client caching behavior and service workers.
- Redis/Memcached configs, ACLs, and network listeners.
- Cloud managed cache inventories, subnets, and endpoints.
- Kubernetes Secrets/ConfigMaps, workload environments, and Services.
- Firewalls, security groups, NetworkPolicies, and flow logs.
- Persistence, snapshot, backup, and replication configs.
- Application logs, cache metrics, and audit trails.
- Data catalogs, service catalogs, and owner mappings.

Reconcile desired configurations, runtime behavior, and access evidence. A cache may be absent from the CMDB yet instantiated by a library or sidecar; a private endpoint may still be reachable from unauthorized workloads.

## 21. Controlled cache testing

Testing is performed only on approved cache instances, tenants, accounts, hostnames, and environments. Use synthetic data, test identities, and dedicated key namespaces. Never flush production caches or generate large key volumes for load tests without explicit approval.

Verification steps:

1. Reconcile cache engine, endpoints, owners, and network scopes with the inventory.
2. Verify authentication and ACLs per workload.
3. Confirm one workload cannot read/write another application's namespace.
4. Use two test users/tenants to verify cache keys do not mix data.
5. Verify cache hits, misses, TTLs, and stale behavior.
6. Confirm permission/session revocations trigger invalidation within required windows.
7. Check public/private responses and `Cache-Control` across browsers, proxies, and CDNs.
8. Verify invalidation events implement retries, idempotency, and reconciliation.
9. Test serialization schemas and size/depth limits.
10. Verify cache misses/errors do not bypass authorization.
11. Test quotas, eviction, and write-failure behavior under bounded test load.
12. Cross-check audits, metrics, and alerts without logging sensitive values.

### Completion Criteria

- Every cache has a clear owner, data class, and producers/consumers.
- Cache keys accurately isolate users/tenants and representations.
- Clients access only authorized namespaces and commands.
- TTLs, stale policies, and invalidation satisfy data/permission requirements.
- Cache misses or errors never widen privileges.
- Network endpoints are non-public and accept only required sources.
- Sensitive data is protected across memory, persistence, dumps, and backups.
- Monitoring covers hits/misses, eviction, invalidation, ACLs, and config changes.

## 22. Common design mistakes

| Mistake | Risk | Mitigation |
|---|---|---|
| Cache key uses only URL for user-specific responses | Cross-user data leakage | Scope by identity/tenant or avoid shared caching |
| Shared cache stores personal responses | Cache serves data to wrong requests | Use `private`/`no-store` or proper cache scoping |
| Trusting client-supplied headers | Cache keys or origin responses manipulated | Strip/overwrite headers at edge |
| Cache server open to entire VPC | Unrelated workloads can connect | Network segmentation and client identity |
| Single shared all-privilege credential | Compromising one app affects entire cache | Dedicated ACLs/users per workload |
| Tenant prefixes without ACLs | Clients can read other tenants' keys | Enforce key scopes or separate instances |
| Overly long permission TTLs | Revoked rights persist | Short TTLs and fail-safe invalidation |
| Invalidation runs on only one layer | Stale content remains in other layers | Inventory all cache layers and verify purges |
| Deserializing untrusted objects | Parser/runtime risk or schema mismatch | Safe formats, schema validation, writer isolation |
| Unbounded key cardinality | Cache pollution and memory exhaustion | Key normalization, quotas, and rate limits |
| Cache miss fallback grants access | Authorization bypass on cache errors | Query authoritative source or fail closed |
| Unprotected dumps/snapshots with sensitive data | Leakage via backup/diagnostic paths | Encryption, access control, and retention |

## 23. Risk prioritization

Evaluate based on data type, reachability, key isolation, client privileges, and impact of cache abuse.

| Scenario | Potential Impact | Priority |
|---|---|---|
| Shared cache uses URL keys for user/tenant responses | Data leakage across users or organizations | Critical |
| Public or unauthenticated cache server | Reading/modifying/deleting data and service disruption | Critical |
| Permission/session cache not invalidated on revocation | Revoked privileges continue to be honored | High |
| Cache holds tokens/credentials with broadly accessible dumps/backups | Credential leakage | High |
| Workload holds flush or full-cache admin rights | Can disrupt multiple applications | High |
| Unbounded cache key cardinality | Memory exhaustion and elevated origin load | Medium to High |
| Versioned public assets with long TTL | Acceptable if content is immutable | Monitor |
| Stale cache entries for low-sensitivity data | Stale content within acceptable bounds | Per policy |

Never rank solely by cache technology or hit ratio. Understand what data is stored, who can access it, how keys are built, and what happens when entries go stale, are tampered with, or disappear.

## 24. Cache change management and lifecycle

The cache surface changes when adding endpoints, changing key schemas, increasing TTLs, enabling persistence, adding replicas, modifying ACLs, or switching CDNs/providers.

| Phase | Actions |
|---|---|
| Design | Define data class, producers/consumers, keys, TTLs, and invalidation |
| Review | Verify tenant isolation, ACLs, networking, serialization, and failure modes |
| Deployment | Configure identities, TLS, private endpoints, quotas, and monitoring |
| Operations | Track hits/misses, eviction, latency, invalidation, and access |
| Changes | Version keys/schemas, assess cache migrations, and handle stale data |
| Retirement | Purge entries, revoke credentials, delete snapshots, and update inventory |

Exceptions such as caching sensitive data, raising TTLs, or enabling admin commands need an owner, justification, scope, and expiration. When changing schemas or keys, plan for old entries to prevent reading incompatible data.

## 25. Applied example: tenant-scoped profile caching

A SaaS platform exposes an API returning customer profile info. Multiple application instances share Redis to cache results. Initially, keys contained only a `profile` prefix and the client-supplied profile ID. The team discovered two tenants could share profile IDs, and responses included admin-only fields.

The team redesigned as follows:

| Component | Design | Controls |
|---|---|---|
| Tenant context | Derived from verified identity | Never trust client-declared tenant IDs |
| Authorization | Verify profile access before reading | Object-level authorization |
| Cache key | Tenant, profile ID, representation version, and required access scope | Canonical key schema |
| Redis ACL | Dedicated user for profile service | Read/write access restricted to granted prefix |
| TTL | Short, matching data volatility | Invalidation on profile or permission changes |
| Network | Private subnet and source allowlist | Only profile workloads connect |
| Monitoring | Hits/misses, ACL denials, and invalidation lag | Never log raw profile values |

The team separated public and permission-dependent responses into distinct representations. Admin data was excluded from keys shared with standard users. When user roles change or profiles are deleted, invalidation events propagate to both application and distributed caches with retry and reconciliation.

Staging tests used two tenants with identical synthetic profile IDs. The team confirmed Tenant A cannot receive Tenant B's entries, standard users cannot receive admin representations, other services' Redis users cannot read the profile prefix, and cache misses invoke authorization before returning data. They also verified timely privilege revocation and confirmed snapshots/persistence enforce matching access policies.

This example shows that cache keys, authorization, ACLs, and invalidation must jointly protect a data boundary. Adding a tenant ID to a key alone is insufficient if clients can pick tenants or cache credentials can read every prefix.

## 26. Tracking metrics

Useful metrics:

- Number of cache instances/namespaces by environment and data class.
- Percentage of caches with documented owners, producers, and consumers.
- Percentage of key schemas including tenant/user scope where required.
- Count of workloads holding all-key or admin command privileges.
- Count of public cache endpoints or endpoints accepting out-of-allowlist connections.
- Hit ratio, miss rate, latency, and origin load.
- Evictions, rejected writes, memory usage, and key cardinality.
- Invalidation lag and retry/dead-letter event counts.
- Count of stale permission/session cache incidents.
- Count of ACL denials, authentication failures, and admin commands.
- Count of snapshots/dumps/backups holding sensitive data.
- Time to complete purges after revocation requests.

Clearly define denominators and telemetry sources. A high hit ratio does not prove a cache is secure; track isolation, authorization, invalidation, and data lifecycle alongside performance.

## 27. Self-check list

Before considering caching governed, verify:

1. Have browser, CDN, proxy, application, database, and distributed caches been inventoried?
2. Does every cache have a clear owner, data class, producers, and consumers?
3. Do cache keys include every attribute that changes content/permissions?
4. Is tenant/user scope derived from verified identity?
5. Are private responses prevented from being stored in shared caches?
6. Have cache poisoning vectors via `Host`, forwarded headers, paths, queries, and `Vary` been evaluated?
7. Do TTLs and stale policies match data sensitivity and permissions?
8. Do logout, revocation, account disabling, and data deletion trigger complete invalidation?
9. Are cache endpoints private, segmented, and source-restricted?
10. Are authentication, ACLs, command permissions, and key namespaces minimally scoped?
11. Does serialization enforce schema validation, versioning, and safe parsers?
12. Do session/token/permission caches have clear failure modes and fail closed when needed?
13. Are persistence, replicas, dumps, snapshots, and backups protected?
14. Are quotas, key cardinality, eviction, and cache stampedes controlled?
15. Can logs, audits, alerts, and purge workflows trace activity without exposing sensitive values?

If any question cannot be answered, document the cache layer, key schema, data, identities, TTLs, invalidation path, and accountable verifier. A useful cache inventory tells you what data lives where, who can read/write it, under what conditions requests share an entry, and how the system revokes data or access when source state changes.
