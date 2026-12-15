# Cache protection

## 1. Lesson objectives and scope

Caches store reusable results to reduce latency and load on data sources. That reuse raises a security question: **for which context was a data copy created, and is returning it permitted in the current context?**

A record well protected in a database can still leak when a copy sits in a CDN, application cache, browser, or snapshot file. Caches can also serve wrong content, expired permission states, or data restored from an older point in time.

Within the **Data protection** chapter of module `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS`, this lesson turns those risks into concrete, measurable, verifiable requirements. After this lesson, learners can:

- Identify cache layers and which data may reside at each layer.
- Specify cache keys, tenant isolation, permission checks on cache hits, and data freshness limits.
- Distinguish cache invalidation, TTL expiration, and access revocation.
- Write requirements countering cache poisoning, cache deception, and resource exhaustion.
- Link requirements to architecture, logging, recovery, and test criteria.

Endpoints, requirement codes, sizes, and time thresholds below belong to **a hypothetical design for learning purposes**. They must be re-selected according to actual data classification, threat models, and operational targets.

## 2. Viewing caches as data stores with lifecycles

### 2.1. Layers to include in scope

| Layer | Examples | Who might share it? | Risks to specify |
| --- | --- | --- | --- |
| Browser HTTP cache | HTML, JSON, image responses | Uses within the same browser profile | Data stays visible after switching accounts or logging out |
| Client application state | JavaScript memory, state stores, offline data | Screens or sessions of the app | Leftover data when switching users or tenants |
| Service workers and client stores | Cache Storage, IndexedDB | Per origin and app design | Data still serves offline even after HTTP policy changes |
| CDN, reverse proxy, gateway | Edge response caches | Many users, many tenants | A's response served to B |
| Local backend caches | In-process maps, cache libraries | Requests hitting the same instance | Keys omit scope; hard to purge every instance |
| Distributed caches | Redis or equivalent services | Multiple services, instances | Unauthorized read/write, stale data, misconfiguration |
| Operational copies | Replicas, snapshots, dumps, backups | Operations staff and systems | Retains data longer than policy or restores stale copies |

HTTP caching, JavaScript state, and service-worker storage are not one single mechanism. Requirements must specify each layer and corresponding verification evidence.

If the same product also stores sessions, login-attempt counters, or idempotency keys, that data can be **authoritative business or security state**, not disposable copies. Classify it separately before deciding to flush, reinitialize, or allow data loss.

### 2.2. Four properties to protect

- **Confidentiality:** return data only to authorized subjects and purposes.
- **Integrity:** data, origin source, schema, and cache context must be valid.
- **Currency (freshness):** never serve stale copies when permission or content changes make them invalid.
- **Controlled availability:** cache failures must not overwhelm data sources or open authentication bypasses.

A cache hit only means an entry was found. It does not prove the entry was validly created, the current caller holds permissions, or the data remains fresh enough.

## 3. Running scenario and data classification

A learning platform serves multiple organizations, each a `tenant`. The system provides a public course catalog, personal progress, and support cases.

| Data or route | Example HTTP policy | Backend cache | Key conditions |
| --- | --- | --- | --- |
| `GET /public/courses?lang=vi` | Shared cache allowed per allowlist | Allowed | Public data only, no personalization or session cookies |
| `GET /api/me/progress` | `Cache-Control: no-store`; CDN bypass | Minimal DTO, max TTL 60 seconds | Keyed by tenant and subject; current permissions checked every time |
| `GET /api/support/cases/{id}` | `no-store`; CDN bypass | Do not cache case contents in this example | Permissions tied to active ticket assignment |
| Recovery-secret reissuance responses | `no-store`; CDN bypass | Never store in data cache | Never put secrets in keys, logs, or telemetry |
| Access-decision permission lists | Never expose via public routes | Do not use allow-decision caching in this example | Use authoritative state source |
| Content-versioned static files | Publicly cacheable | No business data cache needed | Contains no user data or secrets |

Allowing backend caching of progress DTOs does not conflict with forbidding HTTP caches from storing responses. They are two distinct layers with different scopes, accessors, and safeguards.

For the public route in the example, the backend generates only one defined public representation. If a request carries session info or unclassified parameters, bypass caching or deny per route contract; never silently mix personal data into a public representation.

## 4. Threat model for caches

| Risk | Scenario | Consequence | Requirement direction |
| --- | --- | --- | --- |
| R-01 | Cache key uses only `user_id`, omitting tenant or view scope | A's data served to B | Keys hold trusted context and match envelope metadata |
| R-02 | Permissions revoked, yet cache hit returns immediately without authorizing | Revoked user still reads data | Check current permissions on both hits and misses |
| R-03 | CDN caches personal responses due to “cache all GETs” rule | Leak through shared cache | Route-level policy; forbid overrides on sensitive routes |
| R-04 | Unkeyed input alters cached response | Malicious or wrong content served to others | Constrain inputs and align key construction |
| R-05 | Personal URL with static extension treated by CDN as public asset | Private data cached under shareable URL | Separate dynamic/static routes; reject out-of-contract paths |
| R-06 | Another service writes into the learning-progress namespace | Cache poisoned; tenant or fields altered | Restrict writers; validate schema and context |
| R-07 | Direct access to cache server, dumps, or admin tools | Full dataset exposed or bulk-deleted | Network, identity, least privilege, copy protection |
| R-08 | Many unique keys or simultaneous expirations overload database | Availability loss; controls bypassed during incident | Quotas, fill limits, and clear degradation behavior |
| R-09 | One node purged while L1, replicas, or edge keep old copies | Inconsistent behavior; serves invalidated data | Invalidation scope and per-layer evidence |
| R-10 | Restoring old snapshot resurrects deleted data or old permissions | Continues serving invalid data | Isolate, reconcile, bump generation, or rebuild cache |
| R-11 | Logout then Back, account switch, or offline view still shows old data | Exposure on shared devices | Client state lifecycle management and testing |
| R-12 | Keys, logs, or hit/miss signals reveal sensitive resources | Leaks tokens, identifiers, or object existence | Minimize metadata, authorize, and restrict observability |

Cache poisoning makes caches retain wrong responses to serve others; cache deception tricks caches into treating private content as cacheable, often via path-parsing mismatches. OWASP documents both risk groups; requirements and scenarios here are tailored to the hypothetical platform. [OWASP Web Cache Security](https://cheatsheetseries.owasp.org/cheatsheets/Web_Cache_Security_Cheat_Sheet.html).

## 5. HTTP policies: forbidding storage vs. allowing reuse

### 5.1. Directives commonly confused

The table below uses response directives without field lists:

| Directive | Key meaning to remember |
| --- | --- |
| `no-store` | Compliant HTTP caches must not store the response for reuse |
| `private` | Disallows shared caches; private caches may still store |
| `no-cache` | May store, yet must revalidate before reuse |
| `max-age=N` | Sets freshness lifetime; not an access-permission limit |
| `s-maxage=N` | Controls freshness in shared caches |
| `must-revalidate` | Once stale, must revalidate before reuse |

`max-age=0` does not mean storage is forbidden. Choose directives from data requirements rather than guessing from names. [MDN Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control).

Example personal-progress response in the design:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"completedLessons": 12, "totalLessons": 20}
```

Example approved public catalog:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=120
Vary: Accept-Encoding

{"courses": [{"slug": "java-basics", "title": "Java cơ bản"}]}
```

In the example, language sits in query `lang` and must belong to the key. `Vary: Accept-Encoding` covers compression variants. If representation depends on other headers, design must cover those dimensions too.

### 5.2. Do not infer privacy from cookies or Authorization

`Set-Cookie` alone does not forbid caching. For requests carrying `Authorization`, RFC 9111 sets conditions on shared caches; certain response directives can still permit sharing. Never rely solely on token presence to conclude data will not be cached.

`Vary` differentiates variants by headers; it does not replace permission checks. In the example, personal routes must not switch to shared caching merely by adding `Vary: Cookie`. When handling conditional requests, the origin must still check permissions before deciding to return `304`.

These HTTP rules are specified in [RFC 9111: storing responses, Authorization, and Vary](https://www.rfc-editor.org/rfc/rfc9111.html#section-3).

### 5.3. Policies must hold along the real delivery path

Control frameworks, proxies, CDNs, and edge workers alike. Correct headers at the origin are insufficient if CDN rules override them.

Sensitive-route contracts in the example require:

- Success, error, redirect, and authentication branches all carry explicit policies.
- CDNs never apply public cache rules to this route.
- Requests with strange static suffixes never map to personal handlers and enter shared caches.
- When policy is missing or conflicting, the route must not store in shared caches.
- If ever misconfigured, block serving and clear old entries; fixing headers controls only future responses, not proof existing stored entries are gone.

Never rely solely on the absence of `Age` or a single `MISS` header to prove non-storage. Combine configuration checks, repeated request sequences, and storage inspection across controllable layers.

## 6. Cache keys and context isolation

### 6.1. Keys must accurately represent reused data

If two requests can receive different content, sharing a key must be justified and verified. For the example's personal data cache, keys build from:

```text
environment
application
key_schema_version
tenant_ref_from_authenticated_context
subject_ref_for_personal_view
resource_type
resource_ref
representation_version
field_set_id
resource_version
cache_generation
```

Readable example using fake identifiers only:

```text
prod:learning:k4:tenant-t7:subject-u18:progress:course-c9:view-v2:fields-basic:r31:g8
```

In implementation, use structured encoding to prevent delimiter ambiguity when identifiers contain separators. Tenant must derive from verified authentication context and match the resource, never taken directly from client-supplied headers.

Never place bearer tokens, passwords, emails, or recovery secrets into keys. Keys routinely enter logs, metrics, dashboards, and purge commands. If encrypting or HMAC-ing identifiers to reduce metadata exposure, still manage keys and access permissions; transforming an identifier does not make it public data.

Putting tenant in the key also does not create physical isolation. A cache account permitted to read all keys can still read multi-tenant data. Requirements must separate app-enforced isolation from infrastructure permissions or dedicated clusters.

### 6.2. HTTP keys and application keys need not match

In the example's public HTTP cache, the key contract considers method, verified origin, normalized path and query, and relevant representation dimensions.

Never omit a query parameter from the key if the origin uses it to vary content. For instance, omitting `lang` while origin varies language by `lang` mixes representations. Unrecognized parameters must be rejected or bypass cache; drop them only after proving they affect neither routing, content, nor security decisions.

CDNs and origins must agree on duplicate parameters, odd encodings, slashes, and conflicting host headers. Never let one layer normalize a request as a public asset while another routes it to a private resource.

### 6.3. A cache hit does not replace authorization

Wrong path:

```text
if cache contains key_from_request:
    return cached_value
authenticate_and_authorize()
```

Required path in the example:

```text
authenticate current request
resolve tenant and resource using trusted server context
authorize current subject for current resource, action and field set
build scoped cache key
read candidate entry
validate envelope, schema, version and allowed fields
return only after current authorization remains valid at decision boundary
```

State used for permission decisions must not be trusted solely because it resides in the same entry. In the example, authoritative permission sources are checked separately; the data cache is not an authorization authority.

If caching permissions in another design, fully specify subject, object, action, conditions, policy version, revocation lag, and behavior when the permission source fails. Short TTLs bound entry lifetime without automatically meeting revocation requirements.

## 7. Verifiable cache protection requirement set

Every requirement must state data, cache layer, enforcement point, failure behavior, and evidence. Thresholds below are assumptions for the example: max progress TTL 60 seconds, max payload 256 KiB, affected entries purged within 30 seconds across organization-controlled systems, alerts within 5 minutes.

| Code | Requirement | Key acceptance criteria |
| --- | --- | --- |
| CP-01 | Every route and dataset has a cacheability profile stating allowed layers, data, owner, TTL, user scope, invalidation, and recovery | No sensitive route deployed without policy; unclassified routes excluded from shared caches |
| CP-02 | Progress cache keys bind environment, application, schema, tenant, subject, and relevant representation, version, and generation dimensions | Two distinct users or tenants never receive each other's data even with warm caches |
| CP-03 | Every return of personal data, including cache hits, passes current authorization; entries never act as permission proof | Revoking before decision point blocks the next request despite remaining TTL; unverifiable permissions return no data |
| CP-04 | Sensitive routes emit `no-store` and bypass shared caches across all contract response branches; edge configs cannot override to public | End-to-end tests through CDN create no reusable entry for others; misconfigurations fail pre-deploy checks |
| CP-05 | Public routes cache only when inputs affecting representation are classified and keyed, or requests are rejected/bypassed | Varying each query, header, or path does not serve mixed representations or uncontrolled-input content |
| CP-06 | Progress TTL never exceeds 60 seconds; all entries expire and never extend indefinitely on reads | Expired entries are not served; expiration metadata cross-checked independently of engine TTL |
| CP-07 | Deletion, reclassification, or representation changes stop serving stale copies immediately at the serving gate via current revision/generation, and purge affected entries within 30 seconds across organization-controlled layers | Late events, lost events, L1 caches, and concurrent fills do not serve stale copies; overdue purges alert |
| CP-08 | Only designated workloads may connect and read/write matching namespaces; normal apps lack config-edit or flush-all permissions | Unauthenticated, wrong-service, cross-namespace, and out-of-scope admin actions are denied |
| CP-09 | Sensitive data is protected in transit to caches and replicas; persistent stores, dumps, and backups follow classification, permissions, and retention | Check configs, certs, plaintext connections, and snapshot read rights; never equate TLS with disk encryption |
| CP-10 | Entries contain only approved DTOs, no forbidden secrets; before use, verify allowed writer, schema, context, and 256 KiB max size | Wrong-tenant, extra-field, unknown-schema, oversized, or corrupted entries are discarded and never returned |
| CP-11 | Cache failures or overload never bypass permission checks; source read fallbacks are bounded and preserve authorization | Timeouts, lost cache, and stampedes neither default-allow nor trigger unbounded fallback traffic |
| CP-12 | Logout or account switch clears app-managed personal state; sensitive routes stay out of example offline stores | Back/Forward, multiple tabs, account B, and offline flows show none of A's data across supported browsers |
| CP-13 | Logs and metrics record route, layer, hit/miss, version, invalidation, and errors via minimal metadata; never log tokens, sensitive raw keys, or bodies | Sample events hold no secrets; isolation issues, overdue purges, or unauthorized writers alert within 5 minutes |
| CP-14 | Reconstructable data caches stay isolated on recovery and open only after reconciling permissions, generation, deleted data, and current policy | Old snapshots never resurrect invalidated entries; cold caches warm within approved source-load limits |

CP-07 separates **preventing stale reads** from **removing bytes from storage**. Never treat the 30-second purge window as permission to serve data after revocation. For backups with separate retention schedules, state scope and handling explicitly rather than claiming online purges deleted backups.

If recovery or availability targets cannot meet these requirements, adjust the design or clarify requirements before implementation. Never silently make safety conditions optional when caches fail.

## 8. Enforcement architecture and pseudocode

### 8.1. Distinguish public and personal paths

```mermaid
flowchart TD
    A[Request] --> B{Route approved for public cache?}
    B -->|Yes| C[CDN with public key and policy]
    C --> D[Handler returning public data only]
    B -->|No| E[CDN bypass]
    E --> F[Auth and tenant context]
    F --> G[Current permission and revision source]
    G --> H{Allowed?}
    H -->|No| I[Deny with no-store policy]
    H -->|Yes| J[Read candidate from data cache]
    J --> K{Valid schema, scope, version, expiry?}
    K -->|Yes| L[Check at decision boundary]
    K -->|No| M[Read source within load limits]
    M --> N[Build minimal DTO and conditional fill]
    N --> L
    L --> O[Return data with no-store]
```

CDN bypass is a requirement for personal routes in this design. Do not apply that conclusion to every edge architecture; if private data is processed at the edge, specify corresponding identity, permission, and isolation models separately.

### 8.2. Entry envelope

```json
{
  "schema": "progress-dto-v2",
  "tenantRef": "tenant-t7",
  "subjectRef": "subject-u18",
  "resourceRef": "course-c9",
  "fieldSet": "basic-progress",
  "resourceVersion": 31,
  "generation": 8,
  "createdAt": "2026-01-01T00:00:00Z",
  "expiresAt": "2026-01-01T00:01:00Z",
  "data": {
    "completedLessons": 12,
    "totalLessons": 20
  }
}
```

This is an illustrative structure. Fake identifiers do not represent real accounts. Metadata must be verified against authenticated context before using `data`.

Checking metadata catches key-mixup bugs without proving integrity against a compromised writer. If the threat model includes untrusted writers, separate write permissions or add content authentication with keys outside that writer's access. A checksum recomputed by the data modifier is insufficient.

### 8.3. Pseudocode for personal data cache

```text
getProgress(request):
    identity = authenticate(request)
    scope = resolveTrustedTenantSubjectAndResource(identity, request)

    current = readAuthoritativeMetadataAndPolicy(scope)
    decision = authorize(identity, scope, "read-progress", current)
    deny if decision is not allowed

    key = buildStructuredKey(
        environment, application, keySchema,
        scope.tenant, scope.subject, scope.resource,
        approvedView, approvedFieldSet,
        current.resourceVersion, current.cacheGeneration
    )

    entry = cache.getWithTimeout(key)

    if entry exists and validEnvelope(entry, scope, current):
        dto = validateAndSelectApprovedFields(entry)
    else:
        dto, actualVersion = readApprovedDtoFromSource(scope)
        if actualVersion differs from current.resourceVersion:
            retry boundedly with fresh metadata and authorization
        cache.putOnlyIfVersionAndGenerationStillCurrent(
            key, validatedEnvelope(dto), ttlAtMost60Seconds
        )

    confirmDecisionStillUsableAtReleaseBoundary(decision, current)
    return dto with response header "Cache-Control: no-store"
```

Functions represent contracts to implement, not ready-made APIs. Reading metadata from current sources carries cost, yet may be cheaper than recomputing entire DTOs. Never strip that step just to raise hit ratios if it enforces revocations or blocks deleted data from reappearing.

Final confirmation needs a clear decision boundary relative to permission updates. It does not mean holding system-wide locks throughout response transmission. Requirements must define which requests count as accepted prior to a change vs. which must observe the new state.

## 9. TTL, invalidation, and race conditions

### 9.1. TTL is a freshness limit, not an authorization grant

A 60-second TTL may suit latency-tolerant progress views. It does not permit continuing to return data for 60 seconds after a user's access is revoked.

Separate three cases:

| Change | Mechanisms to consider |
| --- | --- |
| Progress updates while permissions stay unchanged | Freshness, resource version, and invalidation |
| User loses read permission | Current permission decision even on cache hits |
| Data deleted or reclassified | Block stale copies via revision/generation, purge, and copy control |

Never use sliding infinite TTLs on sensitive entries. If refreshing, re-verify from source and establish a new expiration and version per policy.

### 9.2. Invalidation must tolerate lost messages

A design sequence can include:

1. Commit data or permission update and record version/revision in the authoritative store.
2. Ensure invalidation events emit via a reconcilable mechanism, such as an outbox in the same transaction.
3. Caches consume events idempotently; never assume exactly-once delivery.
4. On read, compare against current version/generation so safety does not depend solely on purge speed.
5. Track acknowledgments and reconcile unreachable or lagging layers.

Outboxes narrow the gap between commit and event emission without replacing read-side logic. Disconnected consumers can still purge late.

### 9.3. Block stale fills after purge

Critical scenario:

```text
T1: Request A reads version 31 data to compute DTO.
T2: Admin deletes or edits data; source advances to version 32.
T3: Invalidation deletes version 31 entry.
T4: Request A finishes and writes stale DTO into cache.
```

If keys identify only the resource, step T4 resurrects stale data. Include version in keys, check generation, or use conditional writes. Readers inspect only the current version, so leftover stale entries still never get served.

Consider in-process L1 caches, distributed caches, and restarting nodes. Flushing a distributed cache does not clear maps inside every process instance.

### 9.4. Do not promise recalling data already delivered to users

The system can stop new requests, prevent reuse, and purge copies it controls. It cannot guarantee deleting screenshots, downloaded files, or data already copied by recipients.

Requirements must state the scope “stop re-serving after decision point” and “purge copies controlled by the organization.” Both commitments are verifiable, unlike recalling every byte ever sent.

## 10. Cache poisoning, cache deception, and data integrity

### 10.1. Never let unkeyed inputs steer cacheable responses

For example, the catalog route uses a host from an untrusted header to build URLs in JSON. If that header is absent from the key, one request can plant an entry reused for other requests.

Example design requirements:

- Public origins accept only hosts from approved configuration.
- Edge proxies overwrite or strip external forwarded headers per contract.
- Handlers never reflect unverified metadata into links, redirects, or headers of cacheable responses.
- Inputs changing representation must sit in the key or be rejected for that route.
- Error or redirect responses must not auto-cache together solely because status codes are cacheable.

For security testing, use harmless markers in authorized environments and verify markers do not bleed into independent requests. Harmful payloads are unnecessary to test key correctness.

### 10.2. Never classify solely by file extensions

`/api/me/progress/avatar.css` must never return progress JSON and get treated by a CDN as public CSS. Dynamic routes must reject out-of-contract path segments; static-asset rules apply only to defined static namespaces.

Matching extension to `Content-Type` can be an extra signal. It does not replace route checks and data classification. A mislabeled `Content-Type` response can still hold private data.

### 10.3. Constrain writers and parsed data

Caches should not become an arbitrary object-exchange bus across services. Contracts must specify writers, readers, schemas, and namespaces.

In the example, parse only DTOs with approved schemas, bounding size, depth, and fields. Never use native Java object deserialization for untrusted entries. Corrupt data is discarded with minimal telemetry and falls back only via authorized paths.

## 11. Protecting cache servers, persisted copies, and availability

### 11.1. Network, identity, and permissions

For distributed caches, specifications must separate normal app permissions from operations permissions. Progress-reading services need no permission to alter config, read all namespaces, or flush entire stores.

Redis supports ACLs and TLS for relevant channels; its documentation also recommends restricting access from trusted environments. These features must be configured and verified—they do not enable themselves just by picking Redis. [Redis security](https://redis.io/docs/latest/operate/oss_and_stack/management/security/).

In the example design:

- Only allowlisted workloads connect over controlled network paths.
- Service groups have dedicated identities and command/key rights; no shared admin account.
- Client and replica connections verify peer identity per architecture; never disable certificate checks on errors.
- Config, dump, and purge rights are separated, audited, and scoped.
- Credentials come from a secrets manager with rotation and revocation procedures.

Verify actual product and version capabilities, especially if strong tenant isolation is required. Key prefixes followed only by application convention do not block an account with global read access.

### 11.2. RAM does not mean zero persistence

Caches can generate snapshots, append-only logs, core dumps, swap files, or backups. Data profiles must identify which copies truly exist and who can read them.

If data only needs reconstructable copies, design the namespace or cluster without persistence. Where persistence is needed, protect stored files, encryption keys, read permissions, and retention duration. TLS protects transit only; it does not encrypt snapshots on disk.

Deleting online entries does not prove data vanished from dumps and backups. Define retention schedules and recovery workflows so old copies do not return to service.

### 11.3. Guarding against resource exhaustion and cache stampedes

Massive cache misses can overload databases. Caller-controlled random dimensions in keys can also grow entry counts unboundedly.

Operational requirements in the example include key/capacity limits per tenant, entry size bounds, timeouts, concurrent fill limits, and retry caps. For the exact same properly partitioned key, fill requests may coalesce; never merge multiple users onto a single personal result.

TTL jitter is allowed only within bounds not exceeding data ceilings. Never stretch sensitive TTLs to preserve hit ratios. When caches fail, fallbacks still enforce permissions and throttle load; if sources cannot keep up, return controlled errors.

Do not use `stale-if-error` for personal data in the example. Designs wanting stale serving for public data must state data class, age limits, and conditions, never extending that rule to permission states.

## 12. Browsers, logout, and recovery

### 12.1. Logout must address application state

Logout must invalidate sessions per authentication mechanics while clearing app-managed personal state. Switching accounts or tenants must empty related queries, view models, and offline stores before displaying the new context.

HTTP cache and back/forward cache differ. Chrome documents allowing certain `no-store` pages into bfcache under specific conditions; that header alone cannot guarantee pages are never restored. [Chrome: bfcache and no-store](https://developer.chrome.com/docs/web-platform/bfcache-ccns).

Frontend contracts must specify handling when pages restore, tabs regain focus, or sessions switch in another tab. For sensitive screens in the example, state must be hidden or cleared before re-rendering, then current context verified; while offline or unverifiable, never display stale personal data.

Revalidating only after painting content leaves an exposure window. Tests must inspect transitions too, not just final resting state. Commitments cover the browsers, versions, and flows stated in the support matrix.

### 12.2. Data cache recovery

For reconstructable progress caches, the straightforward approach keeps recovered caches isolated, initializes a new generation, and warms from reconciled sources. No need to restore stale entries just for hit ratio.

Procedure steps:

1. Lock reads from recovered cache and unapproved fills.
2. Verify current permission sources, data, and deletion records.
3. Ensure the new generation never rolls backward with old snapshots.
4. Discard or reconcile stale entries; never treat cache as source of truth.
5. Open gradually with warm-up limits and source-load monitoring.
6. Verify deleted data, locked tenants, and revoked permissions stay absent.

Never mechanically run “flush and rebuild” for sessions, rate-limit counters, idempotency, or replay-protection states. Losing those states can reopen blocked actions. They require separate recovery requirements before acting.

## 13. Traceability and test criteria

### 13.1. Requirement – risk – enforcement matrix

| Requirement | Primary risks | Enforcement points | Evidence |
| --- | --- | --- | --- |
| CP-01 | R-03, R-07, R-10 | Data catalog, deployment gate | Per-route/dataset policies and approvals |
| CP-02 | R-01, R-12 | Key builder, context resolver | Multi-subject, multi-tenant, representation tests |
| CP-03 | R-02, R-09 | Authorization and serving gate | Warm cache still blocks after revocation |
| CP-04 | R-03, R-05 | Origin, proxy, CDN | Responses, configs, end-to-end entry inspection |
| CP-05 | R-04, R-05 | Request normalization, routing, edge keys | Vary inputs and invalid paths |
| CP-06 | R-02, R-09 | Cache library and entry metadata | TTLs, entry ages, expiration boundary tests |
| CP-07 | R-02, R-09, R-10 | Version/generation, invalidation | Delayed/lost events, stale fills, multi-layer acks |
| CP-08 | R-06, R-07 | Workload identity, network, command/key ACLs | Denied connections and out-of-scope operations |
| CP-09 | R-07, R-10 | Transport, snapshot stores, key management | Connection, encryption, permission, retention audits |
| CP-10 | R-01, R-06, R-08 | Writers, parsers, validators | Corrupt, wrong-tenant, extra-field, oversized entries |
| CP-11 | R-08 | Timeouts, quotas, fill limits, fallbacks | Fault and load tests; permissions still enforced |
| CP-12 | R-11 | Frontend state, sessions, offline stores | Back/Forward, account switch, multi-tab, offline |
| CP-13 | R-07, R-09, R-12 | Logs, metrics, alerts | No secrets; test events trigger timely alerts |
| CP-14 | R-10 | Recovery and warm-up runbooks | Drills with old snapshots and changed sources |

### 13.2. Acceptance cases requiring warm caches

Testing solely with cold caches misses critical flaws.

| Case | Action | Expected result |
| --- | --- | --- |
| AT-01 | A reads progress to warm cache, then B reads same URL | B gets only B's data or denial; zero fields from A |
| AT-02 | Use identical resource ID across two tenants | Keys and envelopes never mix data |
| AT-03 | Warm entry then revoke permission before next request | Request denied despite remaining TTL |
| AT-04 | Send conditional request after losing permission | `304` never allows unauthorized data access |
| AT-05 | Route through real test-environment CDN with two independent sessions | Personal route creates no shared entry; public route matches policy |
| AT-06 | Vary `lang`, duplicate params, forwarded headers, out-of-contract hosts | No poisoning or mixed representations; rejected/bypassed per policy |
| AT-07 | Append `.css` or odd path segment to personal route | Private data never returned via publicly cached path |
| AT-08 | Inject entry with wrong tenant, unknown schema, or secret field | Entry rejected; fallback still verifies permissions |
| AT-09 | Send payloads at and above 256 KiB threshold | At threshold handled per contract; above threshold excluded from cache |
| AT-10 | Let progress entry cross 60-second mark | Expired entry neither served nor extended by reads |
| AT-11 | Hold slow fill request, commit update, purge, then let fill finish | Stale copy unusable per current version/generation |
| AT-12 | Drop invalidation event or isolate one L1 node | Forbidden data never served; reconciliation and alerts catch drift |
| AT-13 | Logout, Back/Forward, switch to B, open old tab, go offline | A's data never displays across supported flows |
| AT-14 | Induce cache timeout, OOM, or synchronized misses | No permission bypass; fallbacks and source load stay bounded |
| AT-15 | Connect with wrong identity or read another namespace | Denied; telemetry contains no secrets |
| AT-16 | Restore snapshot predating data deletion and permission revocation | Cache isolated; stale data/permissions never resurrect on open |
| AT-17 | Trigger overdue purge or unauthorized writer with test event | Alert arrives within 5 minutes; remediation evidence recorded |

For 30-second deletion, observe every storage-responsible layer, not just whether the purge API returned success. Unreachable cache replicas must be removed from serving or protected by read gates; never mark deleted without evidence.

## 14. Logging, metrics, and incident response

### 14.1. Minimal logging

An event can log `request_id`, route pattern, cache layer, hit/miss/bypass, de-identified reference IDs, schema, generation, version, authorization result, and error code. Invalidation events add scope, commit time, per-layer ack times, and reconciliation state.

Never log response bodies, cookies, tokens, or raw keys carrying sensitive info. Never use full key strings as metric labels—that both leaks data and explodes cardinality.

### 14.2. Metrics that help verify requirements

| Metric | How to use |
| --- | --- |
| Percentage of routes with cache policies | Denominator comes from deployed route/dataset inventory, not merely currently cached keys |
| Shared-cache hits on sensitive routes | Example target is 0; requires observation source at edge |
| Per-layer invalidation latency | Compare against 30 seconds; include missing acknowledgments |
| Age of served entries | Compare against data deadlines and versions, not solely remaining TTL |
| Scope/schema/generation errors | Detect wrong keys, rogue writers, or stale data |
| Fallback latency, concurrent fills, source load | Verify controlled degradation during cache faults |
| Multi-identity test coverage | Prove warm-cache, permission-change, and tenant-switch coverage |

High hit ratios do not prove safety. Boosting hits by dropping tenant, skipping authorization, or serving stale data improves performance stats while violating requirements.

### 14.3. Suspected cache leak or poisoning

First block the affected route or generation from serving, then fix the root cause in keys, routing, permissions, or policies. Retain needed investigation metadata within permitted scope; never copy sensitive payloads in bulk into incident logs.

Purge affected layers and verify with independent requests. Rotate credentials if write paths or admin rights were compromised. Reopen only after tests confirm stale entries cannot be regenerated.

Purging alone does not fix bugs: if handlers and keys stay broken, the very next request recreates the exact same problem.

## 15. Practice exercise

A team wants to speed up a dashboard using key `dashboard:{userId}`, a 10-minute TTL, and a CDN rule “cache every URL ending in `.json`.” The dashboard depends on tenant, role, language, and permitted field set. On logout, the frontend clears only the access token.

Produce:

1. A cacheability profile for the dashboard distinguishing HTTP cache, client state, and backend cache.
2. At least four risks tied to data, subjects, and trust boundaries.
3. A structured key explaining the trusted source for each dimension.
4. Five numbered requirements covering isolation, hit-time permission checks, HTTP policy, invalidation, and logout.
5. Acceptance cases covering warm cache, tenant switch, permission revocation, concurrent fill vs. purge, and Back/Forward.
6. A cold-cache recovery plan that avoids overloading sources or resurrecting revoked state.

Self-check hint: adding tenant to the key alone does not enforce current authorization; shortening TTL alone does not enforce revocation; adding `no-store` alone does not govern frontend state or backend caches. Your requirement set must specify enforcement points, timing boundaries, and evidence for every commitment.
