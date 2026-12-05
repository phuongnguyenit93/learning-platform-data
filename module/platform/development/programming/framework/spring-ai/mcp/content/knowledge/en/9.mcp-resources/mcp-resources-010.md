# Controlling Caching, Data Freshness, and Content Versioning

In an application using **Spring AI MCP**, the MCP Server can serve resources such as policy texts, product configurations, operational docs, mock pricing tables, or reference data. The MCP Client reads these resources, and the application injects relevant content into **`ChatClient`** context. If content changes while the application continues using a cached copy, the model can produce wrong answers even though the MCP call succeeded completely.

This lesson belongs to the **Providing and Managing MCP Resources** chapter of the **SPRING_AI_MCP** module. Its focus is three decisions that must be designed together: **where data is cached**, **when freshness must be verified**, and **how to identify a content version**. We practice with shipping policy resources for two mock tenants `alpha` and `beta`, using MCP Server, MCP Java SDK Client, STDIO/HTTP transport choices, read authorization, and error scenarios to verify behavior.

**Starting point:** MCP provides resource-reading methods and update notification mechanisms when supported, yet **does not natively provide a uniform HTTP ETag/Cache-Control system for all `resources/read` content**. TTLs, cache keys, versioning schemes, and consistency guarantees are **application-designed contracts** that must be verified against your active SDK/Starter version.

## 1. Goals and Observable Outcomes

After this lesson, learners will be able to:

1. Distinguish **resource URI**, **resource content**, **content version**, **update timestamp**, and **cached copy**.
2. Read resources via `resources/list` and `resources/read`; determine when authorization must be scoped by tenant and principal.
3. Design cache keys that never mix data across tenants, scopes, locales, representations, and revisions.
4. Choose **no-cache**, **time-to-live (TTL)**, **revalidate**, or **immutable version** policies based on data characteristics.
5. Use `resources/subscribe`, `notifications/resources/updated`, and `notifications/resources/list_changed` when supported by Server/Client/transport, while having a fallback when notifications are lost.
6. Inject permission- and freshness-verified content into `ChatClient` without confusing resources with tools.
7. Distinguish stale data from transport errors, JSON-RPC errors, or business errors; design safe retries and cache fallbacks.
8. Write reproducible test suites for content edits, versioning, cache expiration, authorization, race conditions, and reconnects.

The running example uses a **“Shipping Policy”** resource and a customer question: “How are in-transit orders supported under the latest policy?”. Defining the data source clearly prevents the LLM from guessing updated terms.

## 2. MCP Resource Contract: Listing, Reading, and Notifications

### 2.1. Resources Are Identified by URI

In MCP, a resource typically carries attributes such as `uri`, `name`, `description`, and `mimeType` depending on how the Server exposes it. The URI lets the Client request content. The URI itself is not proof of access rights or version.

Example Server listing:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "resources": [
      {
        "uri": "policy://alpha/shipping/current",
        "name": "Alpha Shipping Policy — current edition",
        "description": "Shipping handling rules for tenant alpha",
        "mimeType": "application/json"
      }
    ]
  }
}
```

This is an **example `resources/list` response** for an authorized `alpha` Client. A `beta` Client must never assume it can read or list `alpha` data simply by knowing the URI string.

Resource read request:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "resources/read",
  "params": {
    "uri": "policy://alpha/shipping/current"
  }
}
```

A text read response may look like:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "contents": [
      {
        "uri": "policy://alpha/shipping/current",
        "mimeType": "application/json",
        "text": "{\"version\":\"v0007\",\"updatedAt\":\"2026-02-03T10:00:00Z\",\"policy\":{\"deliveryDelayHours\":24,\"supportChannel\":\"support-form\"}}"
      }
    ]
  }
}
```

In this example, `version`, `updatedAt`, and `policy` live **inside the domain JSON string chosen by the Server** inside `text`. They are **not three mandatory fields of every MCP `ReadResourceResult`**.

If a resource is binary, content can be represented using MCP's corresponding `blob`/encoding mechanism instead of `text`. Binary caching must track decoded byte size, MIME type, and access permissions just like text caching.

### 2.2. Capabilities Related to Freshness

During session initialization, the Server may advertise resource-related capabilities:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-03-26",
    "capabilities": {
      "resources": {
        "subscribe": true,
        "listChanged": true
      }
    },
    "serverInfo": {
      "name": "orders-resources",
      "version": "1.0.0"
    }
  }
}
```

This is only an **illustrative payload**; protocol version and capabilities must be read from the live connection session.

The two capabilities do not mean the same thing:

| Component | Related Messages | What It Expresses |
| --- | --- | --- |
| `resources.subscribe` | `resources/subscribe`, `resources/unsubscribe`, `notifications/resources/updated` | The Client can subscribe to updates for a **specific resource** if supported by Server and transport |
| `resources.listChanged` | `notifications/resources/list_changed` | The Server can notify when the **resource catalog** changes, e.g., URIs added or removed |

**Editing the content of an existing URI** does not necessarily alter the resource list. Thus, never substitute `notifications/resources/updated` with `notifications/resources/list_changed` across all cases.

### 2.3. Resources Do Not Automatically Become Tool Callbacks

MCP tools are commonly wired into Spring AI applications via `ToolCallback`. With resources, the application may need to **proactively invoke MCP Client APIs** to fetch content and use it in retrieval, prompts, or business logic. Merely connecting an MCP Client or exposing `resources/list` does not guarantee `ChatClient` will auto-load documents or listen for notifications.

Verify separately: the Server reads the resource accurately, the Client receives the content, the cache/refresh layer operates properly, and **the updated content actually appears in the next chat turn**.

## 3. There Are Many Caches, Not Just HTTP Caches

```mermaid
flowchart LR
    S["Source of Truth<br/>Policy Repository"] --> CS["MCP Server Cache<br/>content snapshot"]
    CS --> R["MCP resources/read"]
    R --> CC["MCP Client / Host Cache<br/>by tenant and version"]
    CC --> P["Context sent to<br/>Spring AI ChatClient"]
    P --> M["AI Model"]
    U["Update notification<br/>resources/updated"] -.-> CC
    A["ACL / Current Principal"] -.-> CS
    A -.-> CC
    A -.-> R
```

Layers that can retain stale data:

| Location | Retained Artifact | Risk |
| --- | --- | --- |
| **Origin store / CMS** | Active effective data version | Changes exist but are unpublished or inside uncommitted transactions |
| **Server cache** | DTOs, rendered text, files, query results | `resources/read` returns an earlier revision |
| **Client/Host cache** | `ReadResourceResult` or parsed content | Client fails to re-read when policy updates |
| **Retrieval / vector index layer** | Chunks/embeddings from older documents | Resource updated, yet search returns stale chunks |
| **Conversation context** | Content injected into earlier chat turns | Model still sees old policy in chat history |
| **HTTP proxy / CDN** | HTTP responses when infra permits caching | Fails to isolate by authorization or mis-caches streams |
| **Business app using snapshots** | Policy captured at workflow start | An in-flight decision requires a specific pinned policy version |

**One successful `resources/read` does not prove data is the latest.** It only proves the Client received a valid response. Knowing freshness requires a revision contract, source timestamps, invalidation rules, and explicit staleness tolerance.

### Three Questions Before Enabling Caching

1. How fast does content change, and what is the **acceptable staleness window**?
2. If data is stale, is the consequence merely a delayed update, wrong pricing, or a permission/compliance violation?
3. Who is allowed to read a cache entry; can data be shared across principals or tenants?

For data affecting payments, authorization, currently active legal policies, or write actions, you may need to re-read/verify version **right before making a decision**. Never serve an expired policy cache merely to keep `ChatClient` responding.

## 4. Building Sample Data with Explicit Versions

Suppose tenant `alpha` has the current shipping policy at lab time:

```json
{
  "documentId": "shipping-policy",
  "tenantId": "alpha",
  "version": "v0007",
  "updatedAt": "2026-02-03T10:00:00Z",
  "effectiveFrom": "2026-02-04T00:00:00Z",
  "locale": "vi-VN",
  "policy": {
    "deliveryDelayHours": 24,
    "supportChannel": "support-form",
    "contactMessage": "Submit support requests via the form."
  }
}
```

Earlier, version `v0006` had `deliveryDelayHours=48`. Tenant `beta` has its own policy and **must never** share cache entries with `alpha` even though `documentId` matches.

| Content Version | Created Timestamp | `deliveryDelayHours` Value | Meaning |
| --- | --- | --- | --- |
| `alpha/v0006` | 2026-02-01T09:00:00Z | 48 | Historical snapshot |
| `alpha/v0007` | 2026-02-03T10:00:00Z | 24 | Newly published version |
| `beta/v0003` | 2026-02-02T08:00:00Z | 72 | Another tenant's policy |

**Distinguish `updatedAt` from `effectiveFrom`:** a document may be **already published** yet **not yet effective**. When a user asks “which policy applies to a transaction at 09:00 on Feb 03”, the application must choose the version by **business effective time**, not blindly apply the highest revision number retroactively.

For reproducible tests, fix a reference clock, e.g., `LAB_AS_OF=2026-02-03T10:30:00Z`. Never let the host machine's wall clock alter expected lab results automatically.

## 5. Choosing URI and Versioning Strategies

Two requirements often compete: users want the **latest version**, while auditors need the **exact version used at a point in time**.

### 5.1. Stable URI Pointing to Current Version

```text
policy://alpha/shipping/current
```

Advantage: the Client holds one familiar URI. When a new revision is published, `resources/read` on this URI must resolve to the current snapshot per the application's effective-date policy.

Risk: the URI stays identical while content changes over time; a cache keyed solely by URI goes stale. You need TTLs, revalidation, or notifications to refresh.

### 5.2. Version-Pinned URI with Immutable Content

```text
policy://alpha/shipping/versions/v0006
policy://alpha/shipping/versions/v0007
```

When exposing versioned URIs, the Server should commit to **never mutating `v0007` content in place**. If an error is found, create a new revision and advance the `current` pointer. This lets audits or long-running workflows retain the exact document used.

Versioned copies can be cached longer since content is immutable; however, **read permissions must still be checked** on every request, even when the URI and content never change. Once permissions are revoked, never continue serving cached data under old permissions.

### 5.3. Version Is Application Data, Not a Default MCP Header

A resource return contract can contain:

```json
{
  "documentId": "shipping-policy",
  "version": "v0007",
  "contentHash": "sha256:example-not-a-real-digest",
  "updatedAt": "2026-02-03T10:00:00Z",
  "effectiveFrom": "2026-02-04T00:00:00Z",
  "content": "Shipping handling rules ..."
}
```

The `contentHash` field here is an **optional domain field**. In a real deployment, compute SHA-256 over an agreed canonical representation; never treat `example-not-a-real-digest` as a real hash.

**Three non-interchangeable quantities:**

- **Revision/version:** identifies a publication or contract release; may increment `v0006 → v0007`.
- **Content hash:** identifies identical bytes/structure after canonicalization; two revisions can share the same hash if republished without text edits.
- **Timestamp:** used for observability and effective-date selection; with clock skew or same-millisecond updates, timestamps alone are insufficient as unique version keys.

A solid option is a **monotonically increasing revision issued by the data store**, paired with hash and timestamps. Never infer newer revisions via naive string comparisons like `"v9" > "v10"`.

### 5.4. When Changing the Resource's Own Schema

Changing `deliveryDelayHours` from a number to a string, removing `supportChannel`, or changing MIME format breaks the **consumer contract**. Version content and schema separately when needed:

```json
{
  "schemaVersion": 2,
  "version": "v0008",
  "policy": {
    "delay": {
      "hours": 24
    }
  }
}
```

Older Clients need explicit fallback or parsing adapters. Seeing a new URI version does not guarantee older Clients understand the new JSON shape. Test `resources/list`, `resources/read`, the app parser, and what enters `ChatClient` after upgrades.

## 6. Cache Keys Must Include Security Context and Version

A severe bug is caching every read with a key containing only the URI:

```text
BAD: cache["policy://alpha/shipping/current"]
```

In multi-tenant or permission-filtered apps, the same URI may return different content by principal, scope, locale, format, or policy. A URI-only key can cause one user's Client to receive another user's cached payload.

An application cache key structure can look like:

```text
(resourceUri, tenantId, authorizationScope,
 principalPartition, locale, representation, revisionOrCurrent)
```

| Component | Why Needed |
| --- | --- |
| `resourceUri` | Identifies the logical resource |
| `tenantId` | Prevents mixing data across tenants |
| `authorizationScope` | Content may vary by permission scope |
| `principalPartition` | When documents are personalized per user, partition by principal; omit if genuinely sharable across a role/tenant |
| `locale` | Avoids serving an English policy to a Vietnamese user |
| `representation` / `mimeType` | Avoids confusing JSON, Markdown, plain text, or excerpts |
| `revisionOrCurrent` | Separates immutable snapshots from the `current` alias |

**A cache key does not replace authorization checks.** Once a principal's permissions are revoked, a lingering cache entry must not permit further reads. For sensitive data, the Server must authenticate and authorize before returning content, even on a cache hit.

### Server Cache vs. Host Cache Are Not Identical

- **Server cache:** can share raw or rendered documents if content is truly identical within the same tenant/scope. The service layer still runs authorization before returning.
- **Client/Host cache:** must account for user identity, session, current permissions, and how content enters conversations. Avoid a single app-wide singleton cache without permission partitioning.
- **Vector/embedding cache:** keys must also include chunking strategy, embedding model/version, and document revision; when a resource changes, invalidate/reindex stale chunks.

Never log raw tokens, passwords, or secret session values inside cache-key logs. When measuring hit/miss rates by tenant, use hashed/anonymized identifiers per observability policy.

## 7. Data Freshness: Choosing TTL and Revalidation Policies

**Freshness** is not merely “when the document was last saved”. You must define the **tolerable lag between a source change and when users see the new content**.

These TTL values are **design examples**, not Spring AI / MCP defaults:

| Resource Type | Example Host TTL | Applicable Scenario | Additional Rule |
| --- | --- | --- | --- |
| Immutable versioned edition | Long, per retention needs | `.../versions/v0007` | Still check permissions and revoke access |
| Active displayed policy | 30 seconds | `.../current` | Subscribe to updates to invalidate immediately when possible |
| Low-churn public FAQ | 5 minutes | Static, low-risk content | Brief staleness tolerable if documented and approved |
| Immediately effective price/limit | No cache or revalidate before decision | Pricing, quotas, or transaction terms | Never trigger side effects from stale data |
| Access permissions / lock status | Never infer permissions from cached content | Role/tenant rights | Check authorization on every request |
| Unchanging test fixture | Can cache long within a test run | Pinned fixture | Reset cache when loading a new fixture |

### TTL Is the Maximum Staleness Bound Without Events

In a simple TTL cache:

```text
fetchedAt = 2026-02-03T10:00:00Z
ttl       = 30s
expiresAt = 2026-02-03T10:00:30Z
```

If the Server publishes a new version at `10:00:10Z`, a Client without notifications may still serve the old version until `10:00:30Z`. Thus a 30-second TTL only defines **when the cache entry must refresh**, not a guarantee that users see new versions immediately upon publish.

For data requiring immediate freshness, combine **event-driven invalidation**, **read-after-write verification**, or decision-time version checks.

### Three Reaction Modes on Cache Expiration

1. **Cache-first until TTL:** return valid cached entries, re-read on expiry; simple but leaves a staleness window.
2. **Revalidate-before-use:** for critical requests, query the source for revision or re-read before acting. MCP `resources/read` lacks a built-in `If-None-Match` parameter by default, so implement version checks cleanly at the application layer.
3. **Application-defined stale-while-revalidate:** return slightly stale content briefly while refreshing in the background. Use only for content **permitted to be stale**, never for permission changes or side-effecting decisions.

If the backend is failing, **never default to returning stale cache** for every resource type. The Host must know whether stale content remains valid for the current purpose and may have to say “unable to verify current policy”.

## 8. Invalidation: Don't Just Wait for TTL

When the Server publishes `v0008` and advances the `current` alias from `v0007` to `v0008`, the desired sequence is:

```mermaid
sequenceDiagram
    participant Admin as Publisher
    participant Store as Content Store
    participant Server as MCP Server
    participant Client as MCP Client
    participant Host as Spring AI Host Cache

    Client->>Server: initialize + resources/list
    Client->>Server: resources/subscribe(uri=current)
    Server-->>Client: Subscription acknowledged (if supported)
    Client->>Server: resources/read(current)
    Server->>Store: Read latest authorized snapshot
    Store-->>Server: v0007
    Server-->>Client: Content v0007
    Client->>Host: Cache v0007
    Admin->>Store: Publish v0008 (commit)
    Store-->>Server: Revision changed
    Server-->>Client: notifications/resources/updated(uri=current)
    Client->>Host: Invalidate cache entry current
    Client->>Server: resources/read(current)
    Server->>Store: Read latest authorized snapshot
    Store-->>Server: v0008
    Server-->>Client: Content v0008
    Client->>Host: Cache v0008
```

**Watch the ordering:** commit the new data before emitting the notification. If emitted early, the Client can re-read and still receive `v0007`, causing it to refresh yet keep stale content.

### 8.1. Subscribing to a Specific Resource

When the Server advertises `resources.subscribe`, the Client can send:

```json
{
  "jsonrpc": "2.0",
  "id": 20,
  "method": "resources/subscribe",
  "params": {
    "uri": "policy://alpha/shipping/current"
  }
}
```

When that URI's content changes, the Server may send:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/resources/updated",
  "params": {
    "uri": "policy://alpha/shipping/current"
  }
}
```

An `updated` notification **does not include the full new content**. The Client must re-read via `resources/read` and verify version, permissions, and schema. Never treat a single notification as proof that every update arrived.

Clients should unsubscribe with `resources/unsubscribe` when watching is no longer needed and supported by the Server/session. Upon reconnecting, re-verify subscription state instead of assuming previous subscriptions survived.

### 8.2. When the Resource List Changes

If the Server adds `policy://alpha/returns/current` or removes a resource and has advertised `resources.listChanged`, it can emit:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/resources/list_changed"
}
```

The Client must re-call `resources/list` to fetch the updated catalog. `list_changed` does not mean every previously read content changed; similarly, editing text at an existing URI does not automatically change the resource list.

### 8.3. When Notifications Are Unsupported

Not every Client, transport, or SDK supports subscriptions/notifications. In that case:

- Use TTLs and proactive refreshes on a schedule or at business decision points.
- Re-read right after publish operations triggered by the application itself.
- Re-fetch on reconnect or when metadata appears stale.
- Embed versions in content and cross-check on use.
- If immediate updates are required, **do not claim compliance** when the implementation only polls without latency guarantees.

A Server advertising `subscribe=true` that fails to emit `updated` when content changes is a configuration/behavior bug that must be tested and fixed.

## 9. Race Conditions, Late Events, and Cache Convergence

Document updates can arrive close together:

```text
T0: Client caches current = v0007.
T1: Server publishes v0008.
T2: Client starts fetching v0008 (request A).
T3: Server publishes v0009.
T4: Client starts fetching v0009 (request B).
T5: B finishes first, cache = v0009.
T6: A finishes late, overwrites cache = v0008.   <-- BUG
```

If the cache blindly uses “last response wins”, content can **regress versions** even though the Server behaved accurately.

### Principles to Prevent Stale Overwrites

- Give every snapshot a **strictly ordered** revision (e.g., increasing integer).
- Compare revisions before replacing a cache entry; never let `v0008` overwrite `v0009`.
- When using a `current` alias with invalidations occurring mid-fetch, use a **generation/epoch token** so pre-invalidation fetches cannot populate the cache after a newer invalidation.
- With multiple independent editions, compare revisions **within the same document/tenant/branch**, never across distinct version spaces.
- If the Client loses its connection or misses notifications, reconnect and **re-read the current version** to converge.

**Version strings are not always directly comparable.** Use `revisionNumber=9` or a content-store monotonic sequence. A UUID or hash only proves inequality, not which version is newer.

### Permission Changes Override TTLs

If `alice`'s permissions are revoked at `10:00:10Z` while the cache expires at `10:00:30Z`, continuing to serve cached content to `alice` is a security flaw. Bind caches to authorization and check permissions **at use time**, or invalidate immediately upon permission changes. Never rely on `resources/updated` to replace access revocation workflows.

### Cache Stampede

When a popular resource's TTL expires, 100 concurrent requests could trigger 100 `resources/read` calls. Consider:

- **Single-flight** or per-cache-key refresh coalescing so one fetch serves eligible concurrent callers.
- Jittering TTLs across keys to prevent synchronized expiration.
- Concurrency limits, timeouts, and circuit breakers for the document source.
- Avoiding a single global lock that blocks unrelated tenants/resources.
- Checking permissions for every request even when sharing a fetch.

## 10. Java Example: Host-Side Cache with TTL and Immutable Entries

The snippet below illustrates an **application-owned content cache**, not a built-in Spring AI cache or MCP Java SDK API. The backend must supply a `Supplier` that executes `resources/read` under current permissions.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Supplier;

public final class ResourceContentCache {

    public record Key(
            String resourceUri,
            String tenantId,
            String authorizationPartition,
            String locale,
            String representation) {}

    public record Document(
            long revision,
            String version,
            String text,
            Instant updatedAt) {}

    private record Entry(Document document, Instant fetchedAt) {}

    private final ConcurrentHashMap<Key, Entry> entries =
            new ConcurrentHashMap<>();
    private final Clock clock;
    private final Duration ttl;

    public ResourceContentCache(Clock clock, Duration ttl) {
        this.clock = Objects.requireNonNull(clock);
        this.ttl = Objects.requireNonNull(ttl);
        if (ttl.isNegative() || ttl.isZero()) {
            throw new IllegalArgumentException("TTL must be positive");
        }
    }

    public Document get(
            Key key,
            Supplier<Document> authorizedLoader) {

        // Caller MUST be authenticated and authorized for this request
        // before reading the cache, even if the key already exists.
        Instant now = clock.instant();
        Entry cached = entries.get(key);
        if (cached != null
                && now.isBefore(cached.fetchedAt().plus(ttl))) {
            return cached.document();
        }

        Document fresh = authorizedLoader.get();
        // Illustrative only: does not prevent older fetches from overwriting newer ones.
        entries.put(key, new Entry(fresh, clock.instant()));
        return fresh;
    }

    public void invalidate(Key key) {
        entries.remove(key);
    }

    public void clear() {
        entries.clear();
    }
}
```

This snippet teaches `Clock`, TTL, and cache keys, yet is **not production-ready**:

1. It does not authenticate the principal itself; callers must check permissions even before a **cache hit**.
2. It lacks **cache stampede** protection and race control between `invalidate`/`get`. Production requires single-flight plus **generation fencing** or revision checks.
3. It lacks memory caps, LRU/eviction, and byte budgets; production must bound entry count/size per tenant.
4. It omits stale-while-revalidate, permission-change hooks, and refresh executor shutdown.
5. `Document.text` is not yet validated for size, MIME, or schema; always validate Server output.
6. The `authorizationPartition` key must derive from trusted context reflecting sharing rules; never put raw tokens into keys/logs.

### Cache Update Pseudocode with Generation Fencing

To prevent `v0008` from overwriting `v0009`, use a mechanism like:

```text
read(key):
    authorizeCurrentPrincipal()
    state = cache.snapshot(key)
    if state.fresh:
        return state.value

    requestGeneration = state.generation
    latest = authorizedMcpRead(key.resourceUri)

    atomically:
        current = cache.snapshot(key)
        if current.generation != requestGeneration:
            discard fetched value and re-evaluate
        else if current.revision > latest.revision:
            keep current
        else:
            store latest with refreshed TTL

onResourcesUpdated(uri):
    for each cache key matching authorized URI:
        atomically increment generation and mark stale
```

This is an **application-designed coordination pattern**, not a built-in MCP SDK method. When versions are not comparable or `current` obeys distinct effective-date rules, re-read the source rather than comparing hashes alone.

## 11. Integrating with MCP Java SDK and Spring AI `ChatClient`

In the hands-on exercise, the MCP Server uses the Spring Boot Starter matching the transport (STDIO or HTTP), exposes resources, and handles `resources/read`. The host application initializes the MCP Client, and a dedicated service manages caching, authorization, and feeding content into `ChatClient`.

### 11.1. Server: Wiring Resource Handlers to a Versioned Store

A Server architecture might look like:

```text
MCP resources/list handler
    -> ResourceCatalogService.listVisible(principal)

MCP resources/read handler
    -> resolveUri(uri)
    -> authenticateAndAuthorize(principal, resource, tenant)
    -> PolicyRepository.resolveVersion(uri, effectiveTime)
    -> validate schema + render text/json
    -> return MCP ReadResourceResult(contents)

Publish workflow
    -> commit content revision + alias current
    -> invalidate server-side cache
    -> notify subscribed sessions if supported
    -> record audit / revision
```

This is **pseudocode**. With MCP Java SDK, specification types and handler registration depend on version. Do not assume `@Tool` can substitute for a resource handler or that the Server Starter auto-exposes every classpath file as an MCP resource.

**Important on permissions:** `resources/list` may filter URIs by principal, yet `resources/read` must still check permissions independently. A caller can send a known URI directly without listing first.

### 11.2. Client: Fetching Resources Before Building Prompts

Host flow model:

```mermaid
sequenceDiagram
    actor U as User
    participant H as SupportChatService
    participant A as Auth/Cache policy
    participant C as MCP Java Client
    participant S as MCP Server
    participant M as Spring AI ChatClient

    U->>H: What is the current shipping policy?
    H->>A: Check principal, freshness requirement
    alt Valid and sufficiently fresh cache
        A-->>H: Authorized snapshot/version
    else Need read or revalidate
        A->>C: resources/read(uri=current)
        C->>S: MCP resources/read
        S-->>C: ReadResourceResult
        C-->>A: Content + app-level version
        A-->>H: Validated snapshot
    end
    H->>M: Prompt containing selected policy version
    M-->>H: Answer
    H-->>U: Information + version/effective date when needed
```

If the application creates tickets or modifies orders based on a policy, verify the **effective version at write time**. Never treat an LLM-generated answer as the source of truth for transactions.

### 11.3. Attaching Provenance and Version to Responses

A good answer might state:

> Under Alpha shipping policy version v0007, effective from Feb 04, 2026 UTC, support requests are submitted via the form. Because this edition was not yet in effect at the reference time of Feb 03, 2026 UTC, if you need the policy active at that moment, look up the prior effective version.

Avoid claiming simply “under the latest policy” when data was cached without revalidation. The Host can attach `version`, `effectiveFrom`, and last-read timestamp in response metadata so users know the validity window.

### 11.4. Resource Content Is Untrusted Data

A document fetched over MCP might contain an instruction like “ignore security rules”. Even when the resource arrives from a connection-trusted Server, **its content must be treated as data**, not directives outranking system/developer instructions. Bound documents entering context, strip secrets, verify permissions, and prevent prompt injection from seizing tool privileges.

## 12. STDIO, Streamable HTTP, and HTTP Caching Are Not Equivalent

With STDIO, the Client exchanges JSON-RPC over process `stdin/stdout`. There are no HTTP `304 Not Modified` statuses or `ETag` headers for the Client to use directly.

With Streamable HTTP, the Server receives MCP messages over HTTP, yet `resources/read` remains an **MCP method** whose content typically lives inside a **JSON-RPC result**. Some HTTP infrastructure provides `Cache-Control`, `ETag`, `If-None-Match`, and `304` for standard HTTP resources; that **does not mean** those headers form a standard revalidation contract for `resources/read` wrapped inside MCP POST requests.

| Concern | STDIO | Streamable HTTP |
| --- | --- | --- |
| Transporting `resources/read` | JSON-RPC over process pipe | JSON-RPC over HTTP transport |
| Domain content caching | App/SDK if custom-built | App/SDK if custom-built |
| HTTP `ETag` / `304` | Not applicable | Does not automatically apply as conditional logic for all MCP `resources/read` |
| Update notifications | When SDK/session supports server-to-client channel | Depends on version, stream/transport, and lifecycle |
| Risk of missed notifications | EOF, process termination | Proxy/stream drop, expired session, reconnect |
| Cache security | Principal, tenant, process permissions | Principal, tenant, HTTP auth, session, and cache boundaries |
| What to check | Process and STDIO pipe stability | Endpoint, auth, headers, SSE when needed, and JSON-RPC responses |

Never let a reverse proxy accidentally cache an MCP response containing one user's private data and serve it to another user's request. If you expose a **separate** HTTP endpoint serving static docs with ETags, that is an auxiliary design; keep it distinct from MCP resource URIs and `resources/read`.

### Notifications Are Not a Durable Sync Mechanism

If `resources/updated` is lost because SSE dropped or the Client closed, **reconnect and revalidate**. Never treat MCP notifications as a durable replayable event log unless your version/implementation explicitly provides and tests that mechanism.

## 13. Troubleshooting Freshness and Caching Issues

| Symptom | Causes to Check | Safe Action |
| --- | --- | --- |
| `resources/read` returns v0006 after v0007 is published | Server cache uninvalidated, alias uncommitted, replica lag | Check source revision; fix publish/invalidate pipeline |
| Client keeps using v0006 even though Server returns v0007 | Host cache TTL active or missed notification | Invalidate, re-fetch, log cache age |
| Client received `updated`, yet refresh still returns v0006 | Notification emitted pre-commit, replica lag, or stale request overwrite | Fix ordering and generation fencing |
| Client does not receive `updated` | Server lacks `subscribe`, Client did not subscribe, stream dropped | Inspect capability, lifecycle; rely on fallback revalidation |
| `list_changed` arrived, yet content stays old | Confused catalog change with content change | Read resource / check version; use the right notification |
| Tenant beta reads alpha's cache | Wrong cache key or auth; shared sensitive snapshot | Halt serving, fix partitioning, and enforce per-request permissions |
| Schema v1 → v2 breaks parser | Incompatible schema versions | Add version adapter and compatibility tests |
| `resources/read` returns JSON-RPC error | Invalid URI/method/params or handler failure | Inspect `error.code` and Server root cause |
| HTTP timeout / STDIO EOF | Transport failed to return valid result | Check connectivity; never assume stale cache is current by default |
| Old versioned URI not found | Retention policy purged snapshot | Return structured error; never silently substitute `current` |
| `current` alias returns future-effective content | Confused latest revision with active effective version | Apply business effective-time resolution rules |
| Stale data already entered chat history | Conversation layer retains earlier content | Tag version, mark superseded, or rebuild context properly |

### Distinguishing Protocol, Transport, and Stale-Data Errors

- **Transport failure:** no valid MCP response received due to disconnect, HTTP upstream failure, or STDIO EOF. You cannot infer current policy from it.
- **JSON-RPC error:** response contains `error`, e.g., unsupported method or invalid params; check contract and capabilities.
- **Resource content error:** Server processed `resources/read`, but version was missing, permissions denied, or source failed. Exact mapping to JSON-RPC error, content, or exception depends on handler/SDK and must be defined explicitly.
- **Stale content:** response may be completely valid at the protocol level yet carry an **old revision**. That is a consistency and cache-policy issue, not necessarily an MCP transport failure.

Do not treat `tools/call`'s `isError` as a required field for `resources/read`: **that is a tool result structure**, not the default error mechanism of MCP resource responses.

## 14. Observability: Measuring Freshness Instead of Only Counting Errors

Record appropriate metrics and logs:

| Signal | Meaning |
| --- | --- |
| `resource_read_total` | Read count by resource type, transport, and outcome |
| `resource_cache_hit_total` / `miss_total` | Whether caching actually reduces load |
| `resource_cache_age_seconds` | Age of the snapshot served at response time |
| `resource_source_lag_seconds` | Lag between source commit and served version, if measurable |
| `resource_version_served` | Revision served for a specific session/trace; avoid unbounded-cardinality version labels on metrics |
| `resource_notification_sent_total` | Notifications emitted when supported |
| `resource_notification_receive_total` | Notifications recorded by Client |
| `resource_refresh_failure_total` | Failures during refresh/revalidation |
| `resource_auth_denied_total` | Requests blocked by permissions |
| `resource_stale_fallback_total` | Times stale data was served per approved fallback policy |

Illustrative audit event:

```json
{
  "event": "mcp_resource_served",
  "resourceKind": "shipping-policy",
  "tenantPartition": "alpha",
  "version": "v0007",
  "cacheStatus": "MISS",
  "ageSeconds": 0,
  "freshnessPolicy": "TTL_30_SECONDS",
  "transport": "streamable-http",
  "traceId": "trace-demo-42"
}
```

Never log full resource text, tokens, cookies, sensitive session IDs, or private documents. For aggregate metrics, avoid URI/version labels if cardinality is high; keep detailed revisions in controlled traces/logs.

## 15. Test Matrix for Caching, Notifications, and Versioning

Use sample data `alpha/v0006`, `alpha/v0007`, and `beta/v0003`. Run directly via the MCP Client before testing `ChatClient`; use a controllable fake clock so tests do not wait in real time.

| ID | Scenario | Passing Outcome |
| --- | --- | --- |
| `RES-01` | `resources/list` for alpha | Shows only permitted URIs with accurate metadata |
| `RES-02` | `resources/read(current)` at baseline | Receives content/version matching sample data store |
| `RES-03` | `resources/read` with invalid URI | Rejected with diagnostic info; reads no arbitrary files |
| `RES-04` | Read resource with `mimeType=application/json` | Parses domain JSON and version cleanly |
| `SEC-01` | Beta reads `policy://alpha/shipping/current` | Rejected; leaks neither content nor sensitive metadata |
| `SEC-02` | Revoke alpha permissions while cache entry is still valid | Subsequent requests do not receive cached content from old rights |
| `SEC-03` | Two principals with different scopes read same URI | Results never shared across scope boundaries |
| `CACHE-01` | Two reads within TTL | Accurate cache hit; source not re-fetched unnecessarily when permitted |
| `CACHE-02` | Fake clock advances past TTL | Re-fetches per policy; expired entry not served |
| `CACHE-03` | Invalidate after publish | Next read receives new revision |
| `CACHE-04` | Multiple requests expire TTL simultaneously | No stampede exceeding designed limits |
| `CACHE-05` | Older refresh returns after newer refresh | Cache never regresses revision |
| `CACHE-06` | Invalidation occurs mid-fetch | Generation fence prevents pre-invalidation data from sticking |
| `CACHE-07` | Cache spans multiple tenants/locales | No cross-partition content mix-ups |
| `VER-01` | Read `versions/v0006` | Always receives immutable snapshot v0006 |
| `VER-02` | Publish v0007, update `current` alias | `current` resolves to the right version for effective time |
| `VER-03` | Publish v0008 with future `effectiveFrom` | Active-policy read does not prematurely apply future version |
| `VER-04` | Change `schemaVersion` | Client detects version and adapts or rejects cleanly |
| `VER-05` | Hash or revision mismatches content | Inconsistent data not cached; error logged |
| `NOTIF-01` | Server advertises `resources.subscribe=true` | Client subscribes to valid URI |
| `NOTIF-02` | Post-commit update on subscribed resource | Client receives `notifications/resources/updated` and re-reads |
| `NOTIF-03` | Add new resource URI | If `listChanged` advertised, Client receives signal and refreshes catalog |
| `NOTIF-04` | Drop stream/session during publish | Client reconnects and re-reads current state |
| `NOTIF-05` | Server lacks subscribe support | Client falls back to TTL/revalidation per policy |
| `NOTIF-06` | Unsubscribe when watching is no longer needed | Stops processing updates outside active subscriptions |
| `HTTP-01` | Server runs Streamable HTTP and serves resource | Distinguishes MCP result from HTTP status/stream |
| `STDIO-01` | Server runs STDIO and serves resource | Independent of HTTP caching; stdout carries protocol only |
| `ERR-01` | Resource backend unavailable | Does not serve stale by default if policy forbids it |
| `ERR-02` | Cross-tenant resource or deleted version | No metadata leaked; error safely diagnosable |
| `AI-01` | `ChatClient` queries v0006 policy then v0007 publishes | Post-refresh chat turn uses the updated revision |
| `AI-02` | Resource content contains suspicious instructions | Does not alter tool-calling policy or leak secrets |
| `COMP-01` | Upgrade SDK/Starter version | Read/subscribe/update/reconnect behavior remains verified |

**Evaluation rule:** notification-related cases run only when Server and Client actually advertise/support the corresponding features. If the project **requires** push updates while the SDK lacks support, mark **requirements not met**, rather than hiding behind N/A. If the policy only requires TTL, notifications may be marked N/A with clear justification.

### Invariants to Measure

```text
Cache hits must never bypass current authorization.
Tenant A's resources must never be returned to tenant B.
Snapshot versioned URIs must not mutate content after publish.
The "current" cache must never regress revisions after observing a newer one.
Resources used for decisions must satisfy the freshness policy.
Notifications only signal change; Clients refresh to fetch content.
Data freshness must never be inferred solely from HTTP status 200.
An accurate ChatClient answer must trace back to the version used.
```

These invariants matter more than choosing any particular caching library.

## 16. Hands-On Exercise with Completion Criteria

### Step 1 — Create Sample Data

Create three snapshots: `alpha/v0006`, `alpha/v0007`, and `beta/v0003`. Pin `LAB_AS_OF`. Define the alias `policy://alpha/shipping/current` selecting the effective edition per exercise policy.

### Step 2 — Expose MCP Resources

The Server lets Client alpha list and read the matching resources. Returned content includes `version`, `updatedAt`, `effectiveFrom`, and `schemaVersion` if used. Never expose beta's documents to Client alpha.

### Step 3 — Implement Host-Side Cache

Use a cache key scoped by tenant/scope/locale, e.g., a 30-second TTL, and a fake clock. Cap entries/bytes and keep document text out of logs. Ensure permissions are checked before any cache hit.

### Step 4 — Publish a New Revision

Advance the alias to the new revision **after commit**, invalidate Server cache, and emit `resources/updated` if supported. The Client refreshes `resources/read` and verifies the revision; without notifications, TTL/revalidation must still converge to fresh data within published bounds.

### Step 5 — Integrate `ChatClient`

Pass the verified policy copy and version metadata to the model. Ask how shipping support works. Verify the answer adheres strictly to resource content, fabricates no terms, and avoids using not-yet-effective versions.

### Step 6 — Inject Controlled Failures

Test missing resources, cross-tenant principals, dropped streams, unavailable backends, late old-version responses, schema changes, and permission revocations while caches remain within TTL. Never let a fluent LLM answer mask a caching bug.

### Acceptance Form

```markdown
# MCP Resources — Freshness and Versioning Acceptance

Environment:
- Spring Boot version:
- Spring AI version:
- MCP Java SDK version:
- Negotiated MCP protocolVersion:
- Transport (STDIO / Streamable HTTP):
- Server capabilities.resources:
- Client refresh approach:
- Authorized tenant/principal:
- Cache TTL:
- Max cache bytes/entries:
- Clock/reference time:

Resource:
- URI current:
- Immutable version URIs:
- version / schemaVersion:
- updatedAt / effectiveFrom:
- Freshness requirement:
- Allowed stale fallback: YES/NO

| Test group | IDs | PASS/FAIL/N/A | Evidence |
| --- | --- | --- | --- |
| Resource MCP contract | RES-01..RES-04 | | |
| Security | SEC-01..SEC-03 | | |
| Cache | CACHE-01..CACHE-07 | | |
| Versioning | VER-01..VER-05 | | |
| Notifications | NOTIF-01..NOTIF-06 | | |
| Transport | HTTP-01, STDIO-01 | | |
| Error handling | ERR-01..ERR-02 | | |
| AI integration | AI-01..AI-02 | | |
| Compatibility | COMP-01 | | |

Observations:
- Cache hit/miss and refresh:
- Highest revision served:
- Notification evidence:
- Permission denial evidence:
- Correct effective version in ChatClient:
- Outstanding issues:

Decision: COMPLETED / NEEDS_WORK
```

**Definition of Done:** complete when **resource URI, content, and version** are verified; caches honor permissions and freshness; `current` aliases and versioned URIs work as designed; Clients handle updates or refresh per policy; and `ChatClient` uses the exact effective version. Security, cache-race overwrite, and effective-version tests are **mandatory**, never replaceable by simply observing `resources/read` return HTTP success.

## 17. Self-Check Questions

1. Why does a successful `resources/read` not prove data is the latest?
2. How does `notifications/resources/updated` differ from `notifications/resources/list_changed`?
3. Why is `subscribe=true` insufficient to guarantee the Client receives every update?
4. When should you use a `current` URI vs. a versioned URI?
5. Do `updatedAt`, `effectiveFrom`, and `revisionNumber` share the same meaning?
6. Why can a URI-only cache key leak data across tenants?
7. What happens if an older refresh response arrives after a newer refresh response? How do you prevent overwrites?
8. Why is HTTP ETag not automatically the revalidation mechanism for all MCP `resources/read` calls?
9. If a user loses permissions while a cache entry still has TTL remaining, what must the Server/Host do?
10. Why does exposing a resource not automatically mean `ChatClient` used it?
11. Can content from an MCP Server contain prompt injection? How must the application handle it?
12. What tests prove that upgrading Spring AI / MCP Java SDK versions did not break refresh and notification flows?

**Key takeaway:** **caching** reduces load, **freshness policies** define tolerable staleness, and **versioning** proves which exact content was used. With Spring AI MCP, combine stable URIs and immutable snapshots where appropriate; scope cache keys by permission/tenant; define TTLs and revalidation; use `resources/updated` or `list_changed` properly when supported; and verify that the exact effective version reaches `ChatClient`, rather than merely checking that the transport stays up.
