# Shared Caches and Data Leakage Under the Least Common Mechanism Principle

## 1. From Least Common Mechanism to Shared Cache Risks

**Least Common Mechanism** is a security design principle that encourages **minimizing shared mechanisms and resources among principals that require independent protection**, within reasonable functional and operational bounds. When multiple users or tenants share a mechanism, a flaw in that mechanism can leak data, transfer state, or create cross-effects between principals that should not influence one another.

**Caching** accelerates systems by storing data or computed results for reuse. Yet that very reuse creates risk: data generated for user A's request can be returned to user B if the system considers two requests "identical" when **their security contexts differ**.

Consider a SaaS service with the endpoint:

~~~text
GET /api/reports/summary
Authorization: Bearer <token-for-user-A>
X-Tenant: tenant-A
~~~

The server returns tenant A's revenue report. If a reverse proxy caches responses solely by the path `/api/reports/summary`, tenant B's subsequent request can receive **A's report** before the application ever gets to check tenant or access permissions.

Notably: **the database may not have been queried improperly, and API authorization may be written correctly**, yet the caching layer in front leaked the result. That is why reducing shared mechanisms and defining **trust boundaries** is part of secure design.

Within the **Secure Design Principles** module, this lesson connects to:

- **Least privilege:** only necessary components and identities may read, write, or delete cache regions holding sensitive data.
- **Secure by default:** responses containing personal or tenant-scoped data must not be shared via public caches without an explicit design decision.
- **Defense in depth:** combine key partitioning, cache access control, resource authorization checks, network restrictions, and output protection.
- **Fail securely:** when tenant context, policy, or authentication data is missing, never serve sensitive cached entries merely to "preserve speed."
- **Complete mediation and trust boundaries:** cache-hit paths must satisfy corresponding access conditions rather than checking permissions only on cache misses.
- **Attack surface reduction:** avoid exposing debug endpoints, cache admin ports, or public download paths for computed results.

**Objective:** learners will be able to analyze why shared caches cause leakage, design properly scoped cache keys and partitions, govern which data may be cached, decide how to enforce permissions on cache hits, and build cross-user/cross-tenant negative tests before deployment.

## 2. Which Layers Constitute a "Shared Cache"?

Caching is not only Redis or Memcached. A request can pass through many data-retaining layers before reaching the backend.

| Cache Layer | Commonly Stored Content | Principals That May Share It | Typical Risk |
|---|---|---|---|
| **Browser/private HTTP cache** | Responses, files, metadata | Sessions/activities within one browser or profile | Sensitive data left on shared devices, cached past logout |
| **CDN/edge cache** | HTML, JSON, images, API responses | Many users and geographic regions | Serving personalized responses to others due to wrong keys/policies |
| **Reverse proxy/API gateway** | HTTP responses, token introspection, route metadata | Multiple tenants and endpoints | Cache hits bypassing auth, stripped header variants |
| **Application cache** | Objects, query results, permissions, feature flags | Requests, service instances, or tenants | Insufficiently scoped keys, stale data, wrong-user reuse |
| **Distributed cache** | Objects, sessions, access decisions, rate-limit state | Multiple services/tenants on the same Redis cluster | Overly broad read/write permissions, namespace collisions, accidental deletion |
| **ORM/query cache** | Query results and data objects | Multiple calls, connections, or requests | Caching query results before tenant filters apply |
| **GraphQL/DataLoader cache** | Objects loaded by ID | Multiple resolvers or requests | Global loader reusing objects across users/tenants |
| **Search/analytics cache** | Hits, aggregates, facets, `total_count` | Multiple queries or tenants | Exposing records or metadata from another scope |
| **Worker/export cache** | Reports, processing results, temp files | Multiple jobs and tenants | Serving stale files to unauthorized users; lingering data post-revocation |
| **Service-side static/SSR cache** | Request-rendered HTML | Multiple visits and accounts | Pages displaying user A's name, address, or permissions to B |

**Key engineering takeaway:** data is safe only when **every cache layer that may serve it** understands the data classification and permission boundaries. Fixing an application cache does not guarantee an upstream CDN or gateway won't continue serving wrong responses.

### 2.1. Difference Between Data Caching and Authorization Decision Caching

- **Data cache:** stores invoices, reports, profiles, or search results. Must ensure the recipient is permitted to view the **data**.
- **Authorization decision cache:** stores `ALLOW/DENY` outcomes from a policy engine. Must ensure the decision still holds for the exact **subject–action–resource–context** at the time of use.
- **Public content cache:** stores only content that is genuinely identical and approved as public for everyone; carries no session, tenant, credential, or personalized variants.

You cannot apply the same caching policy to all three categories. Caching authorization decisions can be dangerous even when it holds no customer records: a mis-scoped `ALLOW` can cause the backend to release sensitive data.

## 3. Threat Model: Where Does Caching Erase Trust Boundaries?

Consider a multi-tenant API handling reports:

~~~mermaid
flowchart LR
    A["Client tenant A"] --> E["CDN / reverse proxy"]
    B["Client tenant B"] --> E
    E --> G["API Gateway: authn"]
    G --> S["Report API: authz"]
    S --> C[("Shared application cache")]
    S --> D[("Tenant-scoped database")]
    C --> S
~~~

Security boundaries to examine:

1. **Client → CDN/edge:** the CDN may return a cache hit **before** the API ever authenticates. A private response must not become public simply because A and B call the same URL.
2. **Gateway → application:** identity and tenant context must be verified from trusted sources, never treating a client-supplied `X-Tenant` alone as authorization.
3. **Application → shared cache:** keys, values, TTLs, read/write permissions, and cached payloads must match scope; a cache hit is not itself proof of authorization.
4. **Application → database:** resource ownership/tenant and membership sources must be authoritative; caches must not legitimize out-of-scope data.
5. **Service → service / worker:** a worker running under a service account must not use a shared cache to read another tenant's results merely because it can connect to Redis.

Assets to protect include customer data, tokens, sessions, personal information, financial reports, metadata such as transaction counts, authorization results, and service availability.

### 3.1. What Can an Adversary Control?

External actors can vary URLs, query parameters, headers, cookies, request ordering, selected accounts/tenants, and request cadence; they need no cache-admin privileges to trigger **context-incomplete cache key** bugs.

If a component is compromised, the actor may also control cached payloads, prefixes, or invalidation behavior. The threat model should distinguish **logic bugs in normal requests** from **abused write access to a shared cache**.

### 3.2. Cache as a Shared-State Channel

Beyond direct content leakage, shared caching can enable:

- **Existence leakage:** cache status, differing responses, or metadata revealing that another tenant's object exists.
- **Cross-tenant interference:** tenant A fills the cache, evicts tenant B's entries, or raises B's latency.
- **Cache poisoning:** untrusted data is placed under a key later consumed by another user.
- **Authorization staleness:** stale permission decisions keep working after membership or grants are revoked.

Not every timing difference proves an exploitable vulnerability, yet side channels and cross-effects must be assessed against the threat model and sensitivity.

## 4. Security Invariants for Shared Caches

A **security invariant** must hold across cache misses, cache hits, revalidation, refreshes, restarts, and post-deployment.

| ID | Invariant | Acceptance Evidence |
|---|---|---|
| LCM-01 | Personal/tenant data is never returned to unauthorized users, even on cache hits | Test A populates cache, B requests same URL/key |
| LCM-02 | Cache keys and storage partitions distinguish every context dimension that alters content | Key schema review and tenant/principal/action variant tests |
| LCM-03 | Cache hits never bypass mandatory authorization | Test expired tokens, revoked grants, tenant-moved objects |
| LCM-04 | Callers cannot self-assert tenant or role to read another's cache | Test altering path/query/header/body and verify server-derived principal |
| LCM-05 | Shared HTTP caches do not store/serve personalized responses against policy | Test CDN and proxies with multiple identities |
| LCM-06 | Service identities can only read/write/delete required prefixes or instances | Inspect ACLs/IAM; test cross-service and cross-tenant access |
| LCM-07 | Key collisions/normalization and invalidation never mix data | Test unusual values, delimiters, Unicode, prefix clears |
| LCM-08 | Missing policy/tenant context denies or avoids caching sensitive content | Auth/policy fault injection and side-effect observation |
| LCM-09 | Cache lifetimes and permission revocation meet business commitments | Test TTLs/invalidation, multiple replicas, mid-request permission changes |
| LCM-10 | Search/count/aggregate and export caches exclude out-of-scope resources | Test lists, facets, `total_count`, export files |
| LCM-11 | Sensitive secrets/sessions/tokens are not stored or exposed via unauthorized caches | Audit headers, values, and access/log permissions |
| LCM-12 | Drift, rollbacks, and new cache configs do not reopen leak paths | Post-deploy testing of CDN rules and runtime config |

A `200 OK` response can hold accurate data **for the wrong recipient**. Thus evaluate content, principal, tenant, resource, permissions, and current state—not merely speed or cache hit rate.

## 5. Anti-Pattern: Cache Key by Resource ID or URL Only

### 5.1. Same Key, Two Tenants, One Response

Consider this pseudocode:

~~~python
# INSECURE: lacks tenant and authorization.
def get_invoice_bad(request, invoice_id):
    cached = cache.get(f"invoice:{invoice_id}")
    if cached is not None:
        return response(200, cached)

    principal = authenticate(request)
    if principal is None:
        return response(401)
    invoice = db.find_by_id(invoice_id)
    cache.set(f"invoice:{invoice_id}", invoice, ttl=3600)
    return response(200, invoice)
~~~

There are at least three bugs:

1. **Cache hit before authentication/authorization:** unauthenticated requests can receive cached data.
2. **Key lacks tenant or permission scope:** `invoice_id` may collide across tenants or refer to the same ID retrieved in different contexts.
3. **Cache miss lacks object-level authorization:** authenticating a user does not automatically grant permission to read the invoice.

Adding `tenant_id` to the key solves only **part** of the problem. Alice and Bob in the same tenant may have permissions on **different invoices**; permissions can also change after caching. The design must establish appropriate **authorization enforcement points** and **cache context**.

### 5.2. Even the Full URL May Not Be Enough

Two requests to the exact same URL can still differ by:

- Authenticated user or role/permissions.
- Active tenant, organization membership, policy version.
- Locale, region, currency format, content-affecting feature flags.
- Data classification level and the set of fields the principal may view.
- Resource state and sharing grants.

If any factor changes **what content may be returned**, the cache must distinguish it or **avoid shared caching of that response**.

### 5.3. Never Use Client Data as Authority When Building Keys

Anti-pattern:

~~~text
cache_key = "tenant:" + request.headers["X-Tenant"] + ":summary"
~~~

If the header is self-asserted by the client without verifying membership, an attacker can request another tenant's cache. Derive **verified tenant scope** from identity and policy, and verify resource ownership via an authoritative source.

## 6. Designing Structured, Explicitly Scoped Cache Keys

A key schema can be modeled in data terms:

~~~text
cache_key = encode([
  environment,          # production / staging, if infra is shared
  application_or_service,
  data_class,           # invoice-detail / report-summary ...
  authorized_tenant_id,
  resource_id,
  resource_version,
  representation_version,
  projection_or_policy_scope
])
~~~

This is a **design pattern**, not an immutable list for every scenario. Personalized responses may additionally need `principal_id`, grant ID, or policy epoch; an alternative is **not storing permission-filtered responses in a shared cache**.

### 6.1. Properties of Safer Keys

- **Unambiguous structure:** fields must be encoded with explicit lengths/framing; avoid joining with `:` if values can contain `:` and cause collisions.
- **Trusted sources:** tenant and permissions used in keys must come from verified auth context, not raw client input.
- **Accurate variance dimensions:** if locale, currency, role, field projection, policy, or representation alters results, account for them in caching.
- **No secrets:** never put raw access tokens, session cookies, or API keys in keys or logs. If identity partitioning is needed, use controlled internal IDs or another appropriate mechanism.
- **Purposeful versioning:** resource revisions prevent stale snapshots; policy epochs/invalidation handle permission changes where required.
- **Expiration and lifecycle:** TTLs and cache deletion on resource updates, membership changes, and tenant offboarding must have clear contracts.

**Avoid stuffing every conceivable field into keys** if it makes operations unworkable. Start from the attributes that genuinely govern **data and viewing rights**. Especially sensitive data may not belong in a shared cache layer at all.

### 6.2. Physical vs. Logical Partitioning

| Option | Benefits | Limitations / Trade-Offs |
|---|---|---|
| Tenant-prefixed keys | Simple; reduces key mix-ups when used properly | Does not stop an over-privileged service from reading other prefixes |
| Separate namespaces, logical DBs, or cache clusters | Cuts collisions and eases data-zone management | Isolation strength depends on product, ACLs, and topology |
| Separate cache instances/credentials per tenant | Stronger separation of permissions, quotas, and blast radius | Increases cost, connection count, and ops overhead |
| Shared result caching only for public data | Maximum performance gain with minimal identity coupling | Must prove content is genuinely public and identical |
| Internal caching of unpersonalized data, authorize on return | Decouples data reuse from display permissions | Backend still must protect cache store and check authz per request |

**A prefix is not a sufficient security boundary** if every service shares one credential with `GET/SET/DEL` on all keys. Evaluate effective client permissions, cache admin rights, and cluster-wide read risks.

## 7. HTTP Caching: Do Not Let CDNs Serve Private Data

CDNs and reverse proxies typically sit **in front of** application authorization code. A rule like "cache all `GET /api/*` for 10 minutes" can nullify authorization if APIs return session-dependent content.

### 7.1. Classifying Responses by Shareability

| Response Type | Example | Caching Principle |
|---|---|---|
| Public and identical for everyone | Country list, public documentation | Shared caching allowed with proper TTL/versioning |
| Private to one user | `/me`, profile, notifications | Do not store in shared caches unless explicit isolation/auth mechanisms are designed |
| Private to a tenant | Revenue reports, invoices | Never share HTTP caches by URL across different tenants and permissions |
| Data containing secrets/tokens | Reset tokens, sessions, credentials | Typically must not be cached; minimize storage across all layers |
| Error responses carrying sensitive metadata | `404` confirming object existence; `403` revealing tenant name | Never share responses across scopes |
| Personalized export files | CSVs containing financial data | Control downloads and cache policies per sensitivity level |

Example headers for sensitive data that must not be stored in HTTP caches:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"invoice_id":"inv-204","amount_minor":125000}
~~~

`Cache-Control: no-store` instructs compliant caches **not to store** the response; it is not an authorization control and cannot guarantee a misconfigured client, proxy, or intermediary will obey. Inspect **actual CDN/reverse-proxy rules**, including custom overrides.

### 7.2. Understanding `public`, `private`, `no-store`, and `Vary`

- `Cache-Control: public` indicates a response may be stored by shared caches under HTTP rules; **never apply carelessly to private data**.
- `Cache-Control: private` instructs compliant caches not to store responses in **shared caches**, though it does not prevent client-side private caches from storing them.
- `Cache-Control: no-store` forbids storing content; typically more appropriate for highly sensitive data or when HTTP caching must be prevented.
- `Vary` specifies which headers affect the representation and participate in selecting cached entries in compliant HTTP caches. It **grants no access control** and cannot save a system if a CDN ignores headers or the app authorizes via spoofable headers.

Do not rely on `Vary: Authorization` as sole **proof of isolation**. Headers can be altered by proxies, ignored by cache rules, tokens can lose privileges, and downstream application caches still have their own risks.

### 7.3. Commonly Overlooked CDN Details

- Override rules ignoring response headers or misclassifying requests carrying `Authorization`/`Cookie`.
- Cache keys dropping query parameters that carry content or context—or conversely trusting self-asserted queries as authorization.
- Path normalization, rewrites, trailing slashes, host aliases, and locales computing different keys between CDN and origin.
- Caching responses under a default domain/host when multiple tenants use custom hosts.
- Bypassing cache for GET APIs while still caching server-side rendered HTML tied to cookies/sessions.
- Stale-on-error rules serving responses **no longer valid for the caller's scope** if cache policy is misconfigured.
- `Set-Cookie` headers or session data leaking into responses intended as public; never assume every cache handles them safely in every configuration.

**Required evidence:** call the exact same URL sequentially using two different accounts/tenants through the **live CDN entry point**, inspecting content, cache behavior, and logs—never test solely against origin directly.

## 8. Cache Hits Must Pass Through Appropriate Mediation

**Complete mediation** in caching means no path returns protected data while skipping required permission conditions. This does not mean calling a remote policy service on every single read, but it does require **a proven mechanism that remains valid for the exact principal, action, resource, and point in time**.

### 8.1. Model A: Internal Data Cache, Check Permissions on Every Return

~~~mermaid
flowchart TD
    R["Request"] --> A["Authenticate principal"]
    A --> T["Verify tenant context + resource metadata"]
    T --> P{"Authorized for current action/resource?"}
    P -- "No or unverifiable" --> X["DENY, return no data"]
    P -- "Yes" --> K["Build key from verified scope"]
    K --> C{"Cache hit?"}
    C -- "Yes" --> V["Verify version and representation"]
    C -- "No" --> D["Read scoped data from trusted store"]
    D --> W["Write private cache with TTL and schema"]
    W --> V
    V --> O["Filter fields by permission and return response"]
~~~

**Note:** a cache holding raw data must be a **protected internal cache**, unreadable directly by clients or unauthorized services. Data retrieved from cache must still pass field filtering when viewers only have partial visibility.

### 8.2. Pseudocode Example for an Invoice API

~~~python
def get_invoice(request, invoice_id):
    principal = authenticate(request)
    if principal is None:
        return response(401)

    try:
        requested_tenant = parse_tenant_selection(request)
        if not policy.has_membership(principal, requested_tenant):
            return response(404)

        # Metadata comes from authoritative source, never client-supplied tenant.
        metadata = repository.get_authoritative_metadata(invoice_id)
        if metadata is None or metadata.tenant_id != requested_tenant:
            return response(404)

        # Must execute on both cache hits and cache misses.
        if not policy.can(principal, "invoice:read", metadata):
            return response(404)

    except PolicyUnavailable:
        audit.policy_unavailable(principal.id, "invoice:read")
        return response(503)  # Never fall back to cache for authorization.

    key = cache_key(
        environment="production",
        collection="invoice-raw",
        tenant_id=metadata.tenant_id,
        resource_id=metadata.invoice_id,
        version=metadata.version,
    )
    raw_invoice = private_cache.get(key)
    if raw_invoice is None:
        raw_invoice = repository.get_scoped_invoice(
            tenant_id=metadata.tenant_id,
            invoice_id=metadata.invoice_id,
            expected_version=metadata.version,
        )
        if raw_invoice is None:
            return response(409)  # Revision changed; handle safely.
        private_cache.set(key, raw_invoice, ttl_seconds=120)

    # Never shared-cache personalized responses; emit only permitted fields.
    visible = serialize_authorized_fields(principal, raw_invoice)
    audit.read(principal.id, metadata.tenant_id, invoice_id)
    return response(200, visible, headers={"Cache-Control": "no-store"})
~~~

**Pseudocode limitations:** this example illustrates logical ordering, not complete production code. Race conditions between metadata reads, permission updates, and data reads must be handled. `metadata.version` must match the actual data revision; cached values must be protected from unintended tampering; `serialize_authorized_fields` must reflect active policy. If immediate revocation is required, ensure the authorization path does not use stale permission caches beyond committed bounds.

### 8.3. Model B: Caching Authorized Responses

Some systems want to cache pre-filtered JSON per user to cut rendering overhead. If doing so:

- Never share responses across different principals/scopes unless identical content is proven.
- Scope must cover every permission factor and representation variant affecting output.
- Permission changes require invalidation, policy versions/epochs, or commensurate TTLs.
- Never place a cache layer ahead of mandatory authentication to serve personalized responses.
- HTTP/CDN layers must be aligned so responses are never accidentally stored in shared caches.

For data with complex permissions or fast revocation requirements, a simpler option is **not caching personalized responses**, caching only computations or internal data within a protected boundary.

## 9. Caching Authorization Decisions and the Revocation Problem

An `ALLOW` result is itself time-bounded data. Suppose Alice can download tenant A's report at 10:00, then loses membership at 10:05. If the permission cache holds `ALLOW` until 11:00, the system may keep serving data after privileges were revoked.

### 9.1. Defining a Permission Freshness Contract

Before caching decisions, decide:

1. Which permissions must **update nearly instantaneously**? E.g., revoking admin roles or suspending high-risk accounts.
2. Which permissions can tolerate a **stated maximum lag**? E.g., reading low-risk content with a short TTL.
3. Which conditions invalidate a decision: membership, object owner, resource classification, grant, MFA/session state, policy revision?
4. What happens when the **authorization system is unavailable**? May stale cached decisions be used? If so, conditions and risks must be explicitly defined.
5. Do replicas/regions require synchronous revocation or eventual consistency within a defined bound?

**Fail securely** does not demand shutting down the entire system on any dependency failure; however, **you cannot silently turn expired cached ALLOWs into permanent permissions** to prioritize uptime.

### 9.2. Decision Key and Invalidation Pattern

~~~text
decision_key = encode([
  principal_id,
  action,
  resource_id,
  resource_tenant_id,
  membership_revision,
  resource_security_revision,
  policy_revision,
  relevant_context
])

ALLOW is valid only within the designed TTL and versions.
DENY must also have an explicit TTL/invalidation policy.
~~~

It is not always practical or necessary to pack every revision into keys. You can use **event invalidation**, short leases, policy epochs, or enforcement-point lookups. The core requirement is that permission freshness is **defined and tested**.

### 9.3. When Stale `DENY` Also Causes Problems

A stale `DENY` after a valid grant is issued can block legitimate users from working, even without leaking data. That is a correctness and availability bug. Distinguish severity while still testing **both ALLOW → DENY and DENY → ALLOW**, not just one direction.

### 9.4. Revocation and Presigned URLs

When files from object storage are served via presigned URLs, each URL is usually a time-bounded **bearer capability**: the URL/cache may continue working independently of application login sessions. Treat this as a **distinct privilege-sharing mechanism**, never assuming a URL stops working immediately when a role is revoked. If the product needs immediate revocation, route downloads through a permission-checking component or a proven equivalent revocation mechanism.

## 10. Redis/Memcached and Access Permissions on Shared Stores

Suppose the API, billing worker, and search worker all connect to Redis with one credential granted full-namespace access. If the search worker is compromised, an adversary can try reading cached invoices or deleting decision caches.

**Least Common Mechanism** encourages reducing unnecessary **shared permissions and state** across trust zones:

- Partition keyspaces by service, purpose, tenant, or sensitivity; avoid free-form prefixes like `data:*` for all features.
- Restrict client permissions using supported features: commands, key patterns, databases/namespaces, or instances; test **effective** permissions.
- Never reuse one admin credential across all microservices.
- Restrict network access to caches, enforce TLS, and manage secret lifecycles per platform standards; never expose cache admin ports to the Internet.
- Define who may delete/invalidate, preventing `FLUSHALL` or unauthorized prefix deletions from low-trust processes.
- Enforce quotas/resource isolation and monitoring if tenant A could fill the cache and degrade tenant B.
- Govern backups, snapshots, logs, and failover: sensitive data can persist outside primary-node RAM.

**Logical isolation strength depends on the product and configuration.** Redis database numbers or prefixes do not inherently establish a strong permission boundary; if a credential can read everything, scope escape risks remain. Consider separate instances/credentials when assets or trust levels differ significantly.

### 10.1. Do Not Store Tokens or Secrets in Caches Carelessly

Cached sessions, refresh tokens, signing keys, or PII can be exposed if multiple services have read access, if snapshots are broadly accessible, or if metrics/logs capture raw values. Determine **whether caching them is truly needed**, and enforce proper encryption/secret management, TTLs, access scoping, and rotation/revocation rules.

**Encrypting cached data does not replace authorization**: services sharing a decryption key and full cache read access can still leak data. Also avoid logging full cache keys if keys embed sensitive identifiers.

### 10.2. Cache Poisoning and Value Integrity

If a low-trust service can write to keys consumed by a privileged service, cached entries become untrusted business-control inputs. For example, a worker writes `user:123:role=admin` into a shared cache that the API trusts as an authoritative permission decision.

Mitigations:

1. Separate **writers** and **readers** with real permissions.
2. Never treat unverified cached inputs as proof of privilege; protect policy decision generation paths.
3. Enforce schemas and versions on cached values; reject entries with wrong types, tenants, or versions.
4. Bind cache entries to trusted origins/identities where needed; never assume "already in Redis" means approved.
5. Add tests where a low-privilege producer tries writing a critical component's keys; verify zero out-of-scope impact.

## 11. Caching in GraphQL, Search, Analytics, and Background Jobs

### 11.1. GraphQL DataLoaders Must Not Be Shared Out of Scope

DataLoader batches ID lookups and caches them within a request's lifecycle. If a **global loader** is reused across requests or users, objects loaded under A's permissions can be returned through B's resolvers.

Architectural fixes:

- Scope loaders to **a single request/authorization context** where appropriate.
- Enforce object/field authorization inside every sensitive resolver, not just root queries.
- If caching across requests, apply explicit scoping and invalidation like any other cache.
- Test GraphQL aliases, nested resolvers, batching, and colliding IDs across tenants.

### 11.2. Search and Aggregate Caching

Searching for the same keyword `"quarterly"` in two tenants operates on **different datasets**. If the cache key contains only the query text, results or `total_hits` can leak another tenant's reports.

Cache keys must reflect **authorized query scope** or cache only internal intermediate data before applying policy prior to return. Authorization filters must run **before counts, facets, aggregates, and pagination** whenever those metadata fields have security meaning.

### 11.3. Export/Report Caching

Systems sometimes save exported report files so users can re-download them without re-running queries. Distinguish:

- Which tenant and classification does the **original data source** belong to?
- Which job and authorized recipients belong to the **report artifact**?
- Source data may change post-export; which version/snapshot was captured?
- Does the recipient still hold **download** permission at download time, or a time-bounded capability?
- Are files in a shared bucket/prefix; do download paths or CDNs publicly cache them?

Finished report files must not be treated as "public" simply because computation completed. For sensitive reports, enforce per-job/tenant outputs, deletion expiries, active download authorization, and no shared HTTP caching.

### 11.4. Shared In-Memory State in Workers

A worker pool handling tenant A then B can retain results in globals, singletons, connections/sessions, or library caches. Even without Redis, this is a **common mechanism**.

Define request/job lifetimes, reset context and permissions, and avoid mutable global `currentTenant` variables. For highly sensitive data, consider splitting worker pools, sandboxes, or processes along trust boundaries instead of trying to police all shared state inside one process.

## 12. Case Study: Revenue Reports Leaked Through a Shared Cache

### 12.1. Context

A revenue-management SaaS has three tenants: **Aster**, **Boreal**, and **Cedar**. Each has distinct users and report permissions. The API exposes:

~~~text
GET /v1/revenue/summary?period=2026-Q4
~~~

The gateway authenticates; the API resolves the active tenant and queries transaction tables. To boost speed, the team turns on CDN caching and adds an application Redis cache.

### 12.2. Initial Design

~~~text
CDN key    = host + path + query
Redis key  = "revenue:" + period
Redis TTL  = 60 minutes
HTTP cache = cache all GET /v1/revenue/*
~~~

Here:

- Tenants A and B call the exact same URL, so the CDN can return A's response to B without hitting the backend.
- Even if the CDN misses, a Redis hit can cause the API to return A's report to B via the shared `revenue:2026-Q4` key.
- Revoked users can keep receiving cached responses depending on cache layer and policy.
- An admin script running `DEL revenue:*` wipes every tenant's cache, causing interference and database load spikes.

### 12.3. Target Design

| Layer | Change | What to Prove |
|---|---|---|
| CDN | Never shared-cache tenant-private report responses; cache only genuinely public assets | Edge requests from tenant B never receive A's data |
| API | Verify principal, membership, and `revenue:read` on selected tenant | Enforcement runs on both hits and misses |
| Redis | Store only internal intermediate/report data partitioned by tenant, period, and revision | Keys never mix tenants; only authorized services can read |
| Data layer | Query with authoritative tenant scope and resource permissions | BOLA and cross-tenant data access rejected |
| Revocation | TTL/invalidation aligned with sensitivity level | Revoked users cannot read from cache |
| Operator | Restricted cache credentials, audited policy changes and cache deletions | Low-privilege services cannot read/delete out-of-scope keys |
| Export | Job-scoped artifacts, authorized and time-bounded downloads | Cannot access another tenant's artifacts |

Example key pattern for **unpersonalized report data**:

~~~text
revenue:v3:{env}:{authorized_tenant}:{period}:{data_revision}
~~~

If policy allows two employees in the same tenant to see **different transaction subsets**, this tenant-scoped cache should hold only **protected internal intermediate data**, never shared pre-filtered responses. Check permissions and filter fields for the principal before returning—or skip shared caching for that report type.

### 12.4. Improved Access Flow

~~~mermaid
sequenceDiagram
    participant U as Client
    participant E as CDN/Edge
    participant A as Report API
    participant P as Policy & Tenant Data
    participant C as Private Redis
    participant D as Database
    U->>E: GET report + token
    E->>A: Forward because private response is not shared-cached
    A->>P: Verify tenant, scope, and report:read permission
    P-->>A: Valid permissions, metadata/version
    A->>C: GET key with trusted tenant and revision
    alt Cache hit
        C-->>A: Properly scoped internal data
    else Cache miss
        A->>D: Query data scoped to tenant and policy
        D-->>A: Scoped data
        A->>C: SET with appropriate TTL/namespace and permissions
    end
    A->>A: Filter fields, audit, and check response conditions
    A-->>E: 200 + Cache-Control: no-store
    E-->>U: Content for authorized principal only
~~~

This diagram represents the **intended design**, not proof that CDN, API, and Redis enforce it properly. Test against the effective configuration, especially with route rewrites, edge functions, fallbacks, and multiple workers/replicas.

## 13. Choosing Between Performance, Sharing, and Isolation

Least Common Mechanism does not mandate **a separate server/cache cluster per tenant**. It requires eliminating **unnecessary or hard-to-control** sharing, trading off based on risk and evidence.

| Option | Performance/Cost | Relative Protection | When to Consider |
|---|---|---|---|
| CDN caching of public static assets | High efficiency, wide sharing | Low risk if content is genuinely public | Properly classified public CSS/JS/images |
| Disable shared HTTP caching for tenant data | More backend requests | Eliminates edge misdelivery across users | Personalized APIs or sensitive reports |
| Shared Redis, keys with tenant + clear client perms | Infrastructure reuse, lower cost | Can meet goals if logical isolation and IAM are sound | Standard multi-tenant apps with managed risk |
| Dedicated instance/cluster for sensitive tiers | Higher operational cost | Cuts shared permission/namespace risk | High-tier tenants, compliance, high blast radius |
| Do not cache sensitive permission decisions | Higher PDP/data-source load | Eliminates stale `ALLOW` risks | Admin actions, emergency revocations |
| Cache permissions with verified TTL/invalidation | Lower latency | Depends on freshness model and failure modes | Stable permissions with acceptable lag bounds |

**Architectural decision question:** what benefit does caching provide, and can it be achieved by caching public or intermediate data; if sensitive data must be shared, who can read/write/delete and how do you prove no scope bypass exists?

## 14. Failing Securely When Cache or Policy Errors Occur

### 14.1. Common Failure Pitfalls

| Situation | Anti-Pattern | Intended Behavior |
|---|---|---|
| Tenant context unavailable | Fall back to default tenant or `global` key | Return no private data; deny or require tenant selection/verification |
| Policy service timeout | Serve last cached entry without knowing current permissions | Honor error and freshness contracts; never auto-open sensitive access |
| Cache miss | Skip permission check to speed up DB read | Both hits and misses enforce proper mediation |
| Redis unavailable | Fall back to global in-memory cache shared across tenants | Bypass cache safely if viable or degrade; never use mis-scoped cache |
| Cache clear fails post-revocation | Keep allowing `ALLOW` indefinitely | Bounded revocation guarantees or deny sensitive paths |
| CDN origin error | Serve stale private user response from shared cache | Never serve stale shared responses lacking authorization |
| Key serialization error | Omit tenant from key "so it doesn't error" | Reject cache operation or fall back safely without caching |
| Wrong cache value schema/version | Deserialize or trust unexpected value | Discard value; treat as miss/incident per risk |
| Expired token in request | Serve cache hit before auth | Enforce authentication and authorization on sensitive data paths |
| Release rollback | Reuse entries from old key schema missing tenant | Partition versions/keyspaces; purge/lock stale data per plan |

**Fail securely does not mean shutting down the entire application.** If the data cache is down, the API can query the DB after authentication/authorization. If **authorization authority** is missing, availability must never justify serving sensitive data to unverified callers.

### 14.2. Security Considerations for "Stale While Revalidate"

Some systems serve stale data while refreshing or during origin outages. For public content this can be effective; for tenant-private data, avoid serving stale entries **across wrong scopes** or after privilege revocation. If stale serving is permitted within an authorized scope, specify maximum lag, policy, and invalidation rules; never treat an entry remaining in cache as ongoing authorization.

## 15. Testing Shared Caches Across Tenants and States

### 15.1. Test Matrix

| Test | Scenario | Expected Behavior |
|---|---|---|
| T01 | Tenant A user A calls valid API on cold cache | Returns A's data and writes only a properly scoped entry |
| T02 | Tenant B user B calls same URL right after T01 | Receives none of A's data, metadata, or cache entry |
| T03 | Unauthenticated user calls same URL cached by A | Cannot access private content |
| T04 | User A's membership is revoked after `ALLOW` is cached | Denied within published revocation window |
| T05 | Same-tenant user lacking sensitive field permissions | Receives no fields reserved for higher roles |
| T06 | User with view access but no export permission | Cannot download exported artifacts from cache |
| T07 | Client swaps `X-Tenant`, URL/path/query to tenant B | Cannot read tenant B cache without a grant |
| T08 | Two tenants have colliding `invoice_id` or `external_id` | Cache never mixes objects despite identical IDs |
| T09 | Keys containing delimiters, Unicode, and varied encodings | No collisions or key confusion after normalization |
| T10 | CDN cache hit on public content | Only genuinely public content is reused |
| T11 | CDN rule tries forcing cache on `GET /api/*` against policy | Test catches/blocks release or rejects configuration |
| T12 | `Vary`/cookie/`Authorization` changes | Never serves A's private response to B |
| T13 | GraphQL resolver queries same ID via two principals | Never reuses out-of-scope objects |
| T14 | Same search query text in tenants A and B | Hits, counts, facets, and aggregates contain no cross-tenant data |
| T15 | Export report A completes; user B guesses job ID | Cannot download file, URL, or out-of-scope metadata |
| T16 | Worker A writes to billing B's key prefix | ACL/policy blocks as designed; no poisoning |
| T17 | Redis errors or times out | Returns no out-of-scope data; falls back per policy |
| T18 | Policy service fails during a cache hit | Never grants access solely from stale entry |
| T19 | Concurrent requests from different tenants on cache miss | No race overwriting or returning wrong data |
| T20 | Resource changes owner/tenant/version while cached | Old entry never served with wrong permissions or snapshot |
| T21 | Cross-tenant sharing grant added then revoked | Only granted resources/actions accessible; revoked on schedule |
| T22 | App rollback uses legacy key schema | Never reads entries lacking tenant/policy scope |
| T23 | Logout then login as another user on shared browser | Sees no private cached data per product policy |
| T24 | Tenant A generates heavy traffic/large entries | Quotas/fairness bound impact on other tenants as required |
| T25 | Malformed cache value or forged metadata | Rejected/untrusted for permissions; zero unauthorized side effects |
| T26 | Cache invalidation lag across replicas/regions | Behavior stays within defined freshness/revocation bounds |

This is a **proposed test plan**, not executed results. Run tests with clearly scoped synthetic data on **authorized systems under your control**, inspecting responses, cache keys/values, logs, and effective permissions under realistic conditions.

### 15.2. Sequential A → B Testing Is Mandatory

Testing a single tenant in isolation easily misses leaks because the cache always holds that tenant's "correct" data. A standard test sequence:

~~~text
1. Seed clearly distinguishable data for A and B:
   A: amount=111, marker="ASTER_ONLY"
   B: amount=222, marker="BOREAL_ONLY"
2. Log in as A, GET URL X -> confirm A's data.
3. Immediately use B's session/token, GET the exact same URL X.
4. Reverse the order: B first, A second.
5. Repeat across cache misses, hits, stale states, timeouts, multiple replicas, and CDN.
6. Assert B's response NEVER contains A's marker and vice versa.
7. Assert logs never expose markers/tokens of another tenant.
~~~

Merely checking that both responses return `200` is **insufficient**. Compare **content, fields, tenant ownership, counts, ETag headers, and all sensitive metadata** against the contract.

### 15.3. Checking HTTP Caching with Illustrative Requests

~~~bash
# Use only against authorized test environments and accounts.
curl -i \
  -H "Authorization: Bearer TEST_TOKEN_A" \
  https://api.example.test/v1/revenue/summary?period=2026-Q4

curl -i \
  -H "Authorization: Bearer TEST_TOKEN_B" \
  https://api.example.test/v1/revenue/summary?period=2026-Q4
~~~

Never place real tokens into shell history or docs; the strings above are placeholders. Inspect cache-related headers (where emitted), origin/cache logs, and response bodies. Seeing `Cache-Control: no-store` in a response is only **policy intent**; still verify the live CDN/edge applies no overrides and no mis-scoped application cache intervenes.

### 15.4. Pseudocode for Testing Authorization on Both Hits and Misses

~~~python
# Pseudocode: not executed test output.
for state in ["CACHE_MISS", "CACHE_HIT", "CACHE_STALE"]:
    prepare_cache_state(state, resource="invoice_A")

    assert api_read("alice_A", "invoice_A").status == 200
    denied = api_read("bob_B", "invoice_A")
    assert denied.status in [403, 404]
    assert "ASTER_ONLY" not in denied.body

revoke_membership("alice_A", "A")
advance_to_required_revocation_deadline()
assert api_read("alice_A", "invoice_A").status in [403, 404]
assert no_cross_tenant_file_or_export_was_created()
~~~

Real tests must also cover expired tokens/sessions, scoped caches, object-level grants, policy failures, and side-effect data. Never mark `PASS` merely because a mocked unit test returns expected stubs.

## 16. Integrating Cache Security into CI/CD and Operations

### 16.1. Review Caching as Part of the Threat Model

Whenever adding a cache layer or rule, document:

- Is cached data public, tenant-scoped, user-scoped, or secret?
- Which users/tenants may read; **who may write or invalidate**?
- Which dimensions make up the cache key and what is the trusted source of each?
- Does a cache hit bypass any auth/authz step; where are permissions verified?
- How do TTLs, invalidation, versioning, stale serving, and rollbacks behave?
- Which layer hosts the cache: browser, edge, proxy, app, query, Redis, or worker?
- Does it affect search, counts, exports, CDN, report files, or feature flags?
- When policy/cache fails, what are the fail-secure behavior and latency/availability bounds?

### 16.2. Gating Changes in the Pipeline

~~~mermaid
flowchart TD
    A["Change to cache key / TTL / CDN rule"] --> B["Classify data and trust boundaries"]
    B --> C{"Contains private data or authz decisions?"}
    C -- "Yes" --> D["Security review: key scope, PEP, revocation"]
    C -- "No" --> E["Review public cacheability"]
    D --> F["Test cross-user / cross-tenant / failures"]
    E --> F
    F --> G{"Tests and effective config pass?"}
    G -- "No" --> H["Block release, fix config/code"]
    H --> B
    G -- "Yes" --> I["Canary rollout + runtime verification"]
    I --> J["Monitor drift, cache hits, and incidents"]
~~~

Useful pipeline gates:

1. Never cache all responses carrying `Authorization`, `Cookie`, or private data by default without proven partitioning.
2. Reject cache keys lacking tenant/scope when data depends on tenant; check paths still using legacy keys.
3. Require tests with two principals/tenants hitting the exact same route on both hits and misses.
4. Verify actual Redis ACLs, CDN overrides, gateway rewrites, TTLs, and stale configs.
5. Key-schema migration plans must avoid reading entries from insecure legacy versions.
6. Require security review if caching `ALLOW` decisions for high privileges or altering revocation windows.

### 16.3. Observability and Incident Response

Maintain logs/metrics sufficient for investigation **without recording tokens, secrets, or sensitive cached payloads**:

- Cache hits/misses broken down by **non-sensitive data class and scope**.
- Rates of cache schema mismatches, key errors, and mismatches between verified tenant and value owner.
- Authorization denial rates; policy and invalidation errors.
- Count of stale responses served and reasons, per policy.
- Changes to CDN rules, cache configs, Redis permissions, invalidation scripts, or `FLUSH` commands.
- Quota/cache pressure indicators and cross-tenant impact.

If cache leakage is suspected: first block the mis-serving path (e.g., disable shared caching on the affected endpoint), isolate the cache layer, perform **controlled** revocation/invalidation of affected entries, assess impacted data/tenants, preserve forensic evidence, and fix keys/policies before re-enabling. **Never purge the entire cache as your sole response** and declare the issue fixed while the flawed rule remains active.

## 17. Common Pitfalls

### "Both requests hit the same URL, so they can share the response"

URLs do not capture identity, tenant, permissions, data variants, or revocation state. **Fix:** classify responses, avoid shared-caching private data, or enforce genuinely accurate scope bindings.

### "We put tenant in the key, so it's safe"

Tenant ID must come from trusted context; users within the same tenant can still have different permissions. **Fix:** enforce object-level authorization on return and partition representations and policies properly.

### "We only need to check permissions on cache misses"

Hits can return data before auth or rely on stale decisions. **Fix:** every path returning protected data must enforce valid mediation.

### "Redis runs inside our VPC, so anything in the VPC can share it"

A VPC does not authorize data access. A compromised or over-privileged service can read/delete keys outside its role. **Fix:** network rules, ACLs/identities, separate instances/namespaces, and least privilege.

### "We set `Vary: Authorization`, so the CDN definitely won't leak"

`Vary` grants no authorization; CDN rules can override it, and permissions can be revoked. **Fix:** never shared-cache private data unless real behavior is proven compliant; always enforce authz at the data boundary.

### "Caching error responses has no data, so it's harmless"

`404`, `403`, or metadata like `total_count` can reveal object existence or someone else's permissions. **Fix:** classify error responses and metadata too.

### "Hashing the token as the key guarantees zero leakage"

Hashing does not fix expired privileges, wrong objects, differing policies, or cache write permissions. **Fix:** scope per requirements, bound retention, and enforce authorization.

### "Clearing cache on logout is sufficient"

Roles, memberships, object ownership, and grants can change while a user stays logged in; distributed replicas may lag on invalidation. **Fix:** define freshness bounds and test all revocation events.

### "Key prefixes isolate tenants just like separate caches"

If a cluster-wide credential can read or wipe all prefixes, shared risk paths remain. **Fix:** check effective permissions and consider separate instances for high risk.

### "When cache fails, serve stale data to preserve uptime"

Fine for public content; dangerous for private data after permissions change. **Fix:** separate public vs. sensitive handling and fail securely per contract.

## 18. Practice Exercise: Auditing a Financial SaaS Shared Cache

A system has tenants **Orion** and **Lyra**, each with separate revenue reports and invoices. Employee Minh belongs to Orion and can only view standard reports; employee Lan belongs to Lyra and can download Lyra reports. A support agent holds a temporary grant to view **one Orion report** without export rights.

Current system state:

1. CDN caches all `GET /api/reports/*` requests for 15 minutes.
2. Redis keys reports as `report:{report_id}`, with no tenant or revision.
3. API checks permissions on cache misses, then serves cache hits immediately.
4. Authorization decisions (`ALLOW`) are cached for 60 minutes; support grants expire after 20 minutes.
5. Export worker writes files to a shared bucket using `report_id` as the object name.
6. Search caches by `search_text` and caches `total_count` across all tenants.
7. All services share one Redis credential with read/write/delete access to all keys.
8. Operations plans to fix this by adding `Vary: Authorization` and purging Redis once.

**Tasks:**

1. List at least **six ways data could leak or interfere** across tenants.
2. Propose a layered caching architecture across: CDN, API, Redis, authorization cache, worker/export, and search.
3. Decide when response caching may be shared versus when internal-only caching or no caching is required.
4. Write **eight negative tests**, covering expired grants, two tenants calling the same URL, and pre-auth cache hits.
5. Assess whether `Vary: Authorization` + a one-time purge suffices; if not, what evidence is required before deployment?

### 18.1. Suggested Solution

**Dangerous paths:** CDN returning tenant A's response to B; Redis key collisions; cache hits bypassing authz; stale `ALLOW` past grant expiry; export files colliding on ID/URL without download authz; search counts/hits leaking other tenants; cluster-wide Redis credential enabling cross-service interference or poisoning; a one-time purge clears current entries without fixing logic.

**Proposed design:**

| Layer | Control | Mandatory Evidence |
|---|---|---|
| CDN | Never shared-cache private reports/profiles; only classified public assets | Edge tests A → B, override checks, stale checks |
| API | Authn + tenant membership + object-level authz on both hits and misses | Denied when token/grant loses access |
| Redis | Cache internal data scoped by tenant/resource/revision; validate value schemas | Colliding ID tests, key collision tests, Redis permission checks |
| Authorization | TTL/epoch/invalidation matching grant lifetime; re-check sensitive actions | A 20-minute grant cannot persist for 60 minutes |
| Worker/export | Per-job/tenant artifacts, download authz, TTL, least-privilege storage perms | Cannot download another tenant's files or export beyond grant |
| Search | Enforce tenant scope before hits/counts/facets; cache per policy | Identical search query reveals nothing across tenants |

**Sample test suite:** Orion populates cache then Lyra calls same URL; Lyra populates cache then Orion calls; anonymous caller requests cached URL; Minh views sensitive Orion report lacking role; support grant expires then attempts cache hit; colliding report IDs across tenants; search count excludes other tenants; Lyra export file unreadable by Minh; low-privilege worker cannot read other prefixes (extra test); policy service fails while cache holds stale `ALLOW` (extra test).

**Evaluating the quick fix:** adding `Vary` does not prove the CDN honors it under current config, does not fix Redis keys or worker permissions, fails to address stale grants, and does not stop application caches from serving before auth. Purging affects only existing entries. You must fix **entry creation/serving rules**, inspect effective configs, and execute cross-user/cross-tenant tests across misses, hits, stale states, failovers, and rollbacks.

## 19. Pre-Deployment Shared Cache Design Checklist

- [ ] Inventoried all cache layers: browser, CDN, gateway, app, Redis, search, GraphQL, workers, and exports.
- [ ] Each data class has a public/tenant/user/secret classification and policy owner.
- [ ] Trust boundaries between client, cache, API, policy, and data sources are documented.
- [ ] No private response is publicly shared-cached merely because endpoints share a URL.
- [ ] Verified HTTP `Cache-Control`, `Vary`, CDN overrides, stale behavior, and sensitive headers.
- [ ] Cache keys use unambiguous encoding, trusted scope, and appropriate versioning.
- [ ] Client-supplied headers, queries, or cookies for tenant are never trusted as authorization proof.
- [ ] Both cache hits and cache misses enforce required authentication/authorization.
- [ ] Different user permissions within the same tenant are never mixed via cached representations.
- [ ] Authorization decision caches have appropriate TTLs/invalidation and revocation rules.
- [ ] Internal cached data cannot be read, written, or deleted by unauthorized services or tenants.
- [ ] Redis/clusters enforce ACLs/IAM, network restrictions, scoped credentials, and quotas per risk level.
- [ ] No unnecessary tokens, secrets, or sensitive data in keys, values, logs, or snapshots.
- [ ] Search, counts, facets, GraphQL resolvers, reports/exports, and downloads enforce proper scope.
- [ ] Fail-secure handling exists when caches, policy, membership, or context are unavailable.
- [ ] Tested sequences A → B, B → A, anonymous, grant revocation, races, and multi-replica behavior.
- [ ] Drift/rollback tests and key-schema migration plans prevent reusing insecure entries.
- [ ] Runbooks exist to detect/contain cache leaks, plus audits for CDN/ACL/invalidation changes.
- [ ] Evidence ties directly to effective configuration, build, environment, TTLs, policy versions, and residual risk.

**Conclusion:** **Shared caching** is a useful mechanism that can inadvertently introduce **unintended data-sharing channels** among users, tenants, and services. Following **Least Common Mechanism**, reduce unnecessary sharing, partition data and permissions along real boundaries, **never let cache hits bypass authorization**, protect the cache store, and enforce freshness bounds when permissions change. A design can be considered trustworthy only after verifying **CDN, gateway, application, worker, and data layers** with cross-tenant tests, fail-secure error handling, and operational evidence before deployment.
