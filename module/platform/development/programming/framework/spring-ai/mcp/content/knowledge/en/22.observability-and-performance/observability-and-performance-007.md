# Optimizing Catalog and Resource Caching with Proper Permission Scoping

A **Spring AI MCP** application often connects to multiple MCP Servers and repeatedly calls `tools/list`, `resources/list`, or `resources/read` to build context for `ChatClient`. As users and sessions scale, re-fetching the same tool catalog, JSON Schemas, or reference documents on every chat turn increases latency, HTTP/STDIO traffic, CPU load, and processing cost. Caching can cut these costs, yet poorly scoped caches create far worse bugs: **a privileged user's tool catalog handed to another user, tenant alpha's resource content leaking into tenant beta's context, or revoked permissions remaining usable via a stale cache entry**.

This lesson belongs to the **Observability and Performance Optimization** chapter of the **SPRING_AI_MCP** module. In this module, Spring AI implements the Model Context Protocol (MCP) so AI applications access **tools, resources, and prompts** under a unified contract; learners build MCP Servers/Clients, integrate `ChatClient`, select transports, enforce access control, and test tool-call failures. Here, we design **catalog and resource content caches** bounded in freshness, partitioned by permission scope, and verifiable through metrics.

> **Core principle:** Caching can save **metadata discovery** or **re-fetching already-authorized content**. A cache hit is **not** proof that a principal still holds permission on the current access, and **never replaces direct authorization on the MCP Server** for every `tools/call` or `resources/read`.

> **Compatibility note:** Tool registration, `ToolCallbackProvider`, MCP catalog callbacks, notifications, and transport APIs can differ across Spring AI, MCP Java SDK, and protocol versions. Every application-level cache or schema name shown here is explicitly labeled; never assume Spring AI turns on catalog caching automatically or that MCP supports HTTP ETag on every JSON-RPC request by default. Check your **negotiated protocol version** and live capabilities before implementing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **MCP Client/Host caches**, MCP Server caches, business data caches, and HTTP/proxy caches.
2. Identify what can be cached—`tools`, `resources`, and `prompts` catalogs, schemas, document contents—and what **must not be cached**.
3. Design cache keys carrying **server identity, tenant, principal, effective permissions, policy revision, protocol/capabilities, and object identity** where needed.
4. Separate cache hits from **currently valid permissions**; always enforce authorization at execution and delivery points.
5. Choose TTLs and staleness bounds based on sensitivity, content churn, and permission revocation policies.
6. Combine `listChanged`, `resources/updated`, subscriptions, and reconnects with invalidation when supported by your version.
7. Handle catalog updates while `ChatClient` holds stale `ToolCallback` instances; detect drift between cached catalogs and model-callable tools.
8. Prevent cross-tenant leaks, cache poisoning, token/PII leaks, thundering herds, and unsafe stale serving.
9. Write SDK-independent Java cache abstractions and unit tests before wiring into MCP Client or Server adapters.
10. Measure hit/miss rates, backend calls, p95/p99 latency, invalidation lag, stale-serve rates, and authorization denials.
11. Test STDIO and Streamable HTTP under permission changes, document updates, multi-principal traffic, and dropped notifications.
12. Complete a **cache policy and evidence-backed acceptance report** for every data class.

Expected outcome: valid reads within the same permission scope reuse fresh cache entries; changes to permissions, tenants, catalogs, or resources never serve content to the wrong user; every action command is still authorized by the Server.

## 2. Case Study: Three MCP Servers, Two Tenants

Suppose a customer support `ChatClient` connects to three Servers:

| MCP Server | Exposes | User Group | Sensitivity |
| --- | --- | --- | --- |
| `orders-mcp` | `lookup_order_status`, `tools/list`, order guide resources | Staff in tenants alpha/beta | Private orders and order statuses |
| `support-mcp` | `create_support_ticket`, `get_ticket_status`, support prompts | Operators with scope/approval | Write actions and privileged access |
| `policies-mcp` | `resources/list`, `resources/read` for public and internal policies | Public / tenant staff | Public or organization-scoped docs |

Sample principals:

- `alice` belongs to tenant `alpha`, holding `orders:read` and `policies:read`.
- `bob` belongs to tenant `beta`, holding `orders:read` and `policies:read`—but **must never read alpha data**.
- `operator-alpha` additionally holds `tickets:write` with approval.
- `support-chat-service` is an OAuth Client Credentials principal; it does not impersonate Alice or Bob without trusted delegation.

Example resource: `policy://alpha/shipping/current`. When Alice reads it, the cache may retain the content to avoid calling the Server again. If Bob requests that exact URI, the Server and Host must **deny or refuse to serve alpha content**, even if that content already sits in memory.

### Two Caches That Must Stay Separate

**Catalog cache** answers: “Which tools/resources/prompts are known to the Client and advertise-ready for the model?” For example, `tools/list` and the JSON Schema of `lookup_order_status`.

**Content cache** answers: “What is the body of a resource at a specific URI?” For example, the text returned by `resources/read(policy://alpha/shipping/current)`.

These two caches have **different key units, lifetimes, and invalidation triggers**. Never blur them together into one generic “MCP cache.”

## 3. Where Does Caching Sit in the Spring AI MCP Flow?

```mermaid
flowchart LR
    U["User / Service"] --> H["Spring AI Host<br/>ChatClient"]
    H --> HC["Host cache<br/>catalog + content"]
    HC --> C["MCP Client<br/>real protocol"]
    C -->|"STDIO or Streamable HTTP"| S["MCP Server"]
    S --> SC["Server metadata/content cache"]
    SC --> B["Business backend / DB"]
    S --> P["Server AuthZ<br/>every call/read"]
    P --> S
    H -.-> O["Metrics / Tracing"]
    C -.-> O
    S -.-> O
    SC -.-> O
```

| Location | Can Cache | Trust Boundary | Risk |
| --- | --- | --- | --- |
| **Spring AI Host** | Model-visible tool definitions, MCP catalog snapshots, selected resource contents | User/chat session and Host policy | Reusing the same callbacks or prompt context across users with different permissions |
| **MCP Client connection** | Fetched `tools/list`/`resources/list`/`prompts/list`; occasionally content | Scope of one Server connection and its credentials | Reusing connection/token for wrong principal or keeping stale cache on reconnect |
| **MCP Server** | Tool metadata, resource catalog, pre-rendered content | Server authorization; tenant/object ACLs | Cache key omitting tenant or permissions |
| **Business service/DB layer** | Read data, translations, policy snapshots, materialized views | Transactions and object-level ACLs | Serving stale or revoked-access data |
| **HTTP gateway/CDN** | Only eligible, explicitly configured public responses | HTTP caching semantics, headers, user isolation | Sharing private responses from Bearer-authenticated requests |
| **LLM/ChatMemory** | Must not be treated as a resource cache by default | Content entering model context | Stale or cross-user data lingering in chat history |

**A single well-placed cache layer** is often enough. Stacking multiple uncoordinated caches without unified invalidation makes debugging painful: the Server updates a document while the Client, Host, or gateway keeps serving old snapshots.

### Things That Must Never Be Equated

```text
MCP session ID != OAuth access token.
Cache hit != authorization ALLOW.
Tool present in tools/list != allowed to call tools/call.
Resource URI present in resources/list != allowed to read resources/read.
HTTP 200 != tool execution succeeded.
Unexpired OAuth token != permissions cannot be revoked.
Model-visible tool definitions != authoritative Server catalog.
```

## 4. Which MCP Catalogs May Be Cached?

The `initialize` response and capability declarations establish what the Server supports. Never persist a session's catalog **without binding it to version, capabilities, and identity**.

| Catalog | Reusable Metadata | Must Verify |
| --- | --- | --- |
| `tools/list` | Tool name, description, input schema, annotations per version | Server identity, permission to expose tool, catalog/schema changes |
| `resources/list` | Resource URI, name, MIME type, description | Does the list vary by principal/tenant? |
| `resources/templates/list` | URI templates when supported by Server/version | Never assume every URI matching a template is readable |
| `prompts/list` | Prompt names, descriptions, arguments | Is the prompt catalog role-filtered? |
| `initialize` response | Server capabilities, info, and negotiated session version | Reconnects must renegotiate; never skip handshake via old snapshots |
| `listChanged` notification | Signal that catalog changed | Is the event trusted, advertised, and refreshed by Client? |

**Never cache an `initialize` response to skip `initialize` on a new connection.** You may retain metadata for observability or UI preparation, yet **the MCP Client must complete the protocol lifecycle** with the active Server for its version.

### Catalog Caching Is Not Authorization

One Server may return the identical `tools/list` to every user while enforcing per-user policies on `tools/call`. Another Server may return a **principal-filtered** catalog. Your cache design must handle both:

- If a Server guarantees a stable public catalog revealing no sensitive metadata, sharing truly **public metadata** may be acceptable.
- If results depend on scopes, tenant, or subject, cache **per authorization partition** or disable caching.
- Even when catalog metadata is cached publicly, **the MCP Server always re-checks permissions on real execution**.

Never treat “saw `delete_order` in the catalog” as a token authorizing execution.

## 5. Resources: Metadata and Content Are Different

For resources, distinguish:

1. `resources/list` — the **list** of URIs and metadata.
2. `resources/read` — the **body/content** of a specific URI.
3. `resources/templates/list` — URI templates when supported.
4. `resources/subscribe` and resource notifications — an **optional update-tracking mechanism**.
5. Application caching mode — TTL, policy version, revision, and response shape.

For example, Alice sees the catalog:

```json
{
  "resources": [
    {
      "uri": "policy://alpha/shipping/current",
      "name": "Alpha shipping policy",
      "mimeType": "text/markdown"
    }
  ]
}
```

When reading the resource:

```json
{
  "contents": [
    {
      "uri": "policy://alpha/shipping/current",
      "mimeType": "text/markdown",
      "text": "Applies alpha policy version 7."
    }
  ]
}
```

These are **MCP response fragments**, not full JSON-RPC envelopes. Both catalog entries and content can contain tenant-private data, so never key a cache solely on `uri`.

### Why Metadata Can Be Sensitive Too

A URI like `reports://alpha/merger-plan/2026` or a resource name `Internal acquisition plan` leaks the existence of confidential documents. Therefore, a permission-filtered `resources/list` **must also be partitioned** by principal/tenant—content caching on `resources/read` is not the only thing needing scoping.

### Content Caches Must Preserve Representation

A single URI's content, MIME type, or formatting can change over time. If the same URI supports application-defined `language`, output format, or business version parameters, the cache key must include **every variable affecting the returned bytes**. Never assume `resources/read` supports standard HTTP `Accept-Language` semantics across every MCP implementation; if localization is a custom feature, document it in the application contract.

## 6. Risk Model for Improperly Scoped Caching

| Threat | Example | Root Cause | Control |
| --- | --- | --- | --- |
| **Cross-tenant leak** | Bob receives alpha document | Key uses only URI or tool name | Tenant/subject partition + ACL on every read |
| **Privilege downgrade leak** | Operator loses `tickets:write` yet still sees write tool | Catalog cached from old token | Permission/policy stamp, invalidate, Server reauthorizes |
| **Cross-server collision** | Server A's `search` served instead of B's | Key uses only tool name | Trusted server connection ID |
| **Schema drift** | Model invokes tool using old JSON Schema | Cache not refreshed after catalog update | TTL + `listChanged` + schema revision |
| **Stale content** | Shipping policy v6 served instead of v7 | Long TTL with no update signal | Update notifications + version-check backstop |
| **Unauthorized prefetch** | Host preloads documents for all tenants | Unscoped prefetching | Prefetch only after authorization, per partition |
| **Cache poisoning** | User supplies fake URI/alias overwriting another Server's entry | Trusting untrusted keys/content | Canonicalize via Server registry; validate schemas/URIs |
| **Token leakage** | Bearer token in cache key logged to metrics/logs | Raw header/JWT stored | Opaque identity partition; never log secrets |
| **Authorization replay** | Caching an `ALLOW` decision from an old policy | Treating decision as permanently valid | Policy version, object ACL, reauthorize |
| **Stale error** | Cached `403` blocks user even after grant | Shared caching of auth failures | Never shared-cache 401/403; retry after grant |
| **Stampede** | 1,000 sessions expire TTL and hit Server together | No single-flight or jitter | Coalescing, jitter, concurrency caps |
| **Memory exhaustion** | Per-principal keys accumulate unboundedly | No quota or eviction | TTL, max size, per-tenant budgets |

**Authorization is a security invariant**, not a performance knob to trade away for a higher hit ratio. Whenever you are unsure whether content is public, tenant-specific, or subject-specific, **do not share cache entries across principals**.

## 7. Classifying Data Before Setting TTLs

There is no one-size-fits-all “MCP standard TTL.” Group data by **sensitivity, churn rate, and revocation urgency**.

| Data Class | Example | Default Caching Stance | Primary Invalidation |
| --- | --- | --- | --- |
| **Public immutable** | Public doc pinned to immutable content hash/revision | Long cache if immutability verified | Content-addressed version/release |
| **Public mutable** | Current public website policy | Bounded TTL and active refresh | Revision/update event |
| **Tenant-specific metadata** | Alpha's `resources/list` | Per tenant and policy, short TTL | Permission/catalog change |
| **Subject-specific content** | Alice's individual contract guide | Per subject or uncached | Logout, revocation, object ACL |
| **Sensitive rapidly changing** | Order status, account balance, live permissions | Uncached on Host or tiny justified TTL | Authoritative query |
| **Tool schema/catalog** | `tools/list` | TTL + event per connection/principal | `listChanged`, reconnect, release |
| **Authorization decision** | “Alice may read A-1001” | Not generic reusable content; reuse only under strict policy lifetime | Reauthorize / permission epoch |
| **Tool execution result** | `create_support_ticket` | **Never cache like a GET response** | Separate idempotency/reconciliation |

### Illustrative TTLs (Not SDK Defaults)

```text
Public low-churn catalog              : 30–120 seconds
Tenant-specific catalog               : 10–60 seconds
Per-principal resources/list          : 10–30 seconds or disabled
Versioned immutable public resource   : tied to release/content hash
Sensitive or fast-changing resource   : 0 seconds (no Host cache)
Low-churn tenant-specific resource    : 0–30 seconds with staleness SLA & invalidation
Authorization decisions               : never reused indefinitely
```

These are strictly **starting ranges for lab measurement**. Production policies depend on freshness SLAs, invalidation reliability, and risk tolerance; **never cite these numbers as Spring AI recommendations**.

A short TTL **does not guarantee** instant permission revocation. For sensitive data, the Server must enforce ACLs against the live request, and the Host must verify permission to consume cached content before placing it into model context.

## 8. Designing Permission-Scoped Cache Keys

A cache key with only `uri` or `toolName` is unsafe in multi-server, multi-tenant environments.

### Proposed Key for Catalogs

```text
CatalogCacheKey = (
  canonicalServerConnectionId,
  transportKind,
  negotiatedProtocolVersion,
  capabilityFingerprint,
  catalogKind,               # tools / resources / prompts
  authenticatedSubjectPartition,
  tenantPartition,
  effectivePermissionStamp,
  policyRevision,
  catalogVariant
)
```

### Proposed Key for Resource Content

```text
ResourceContentKey = (
  canonicalServerConnectionId,
  negotiatedProtocolVersion,
  authenticatedSubjectPartition,
  tenantPartition,
  effectivePermissionStamp,
  policyRevision,
  canonicalResourceUri,
  requestedRepresentation,
  optionalKnownContentRevision
)
```

**These fields are application structures**, not standard MCP keys. Include fields based on what truly affects output rather than dumping every claim or header blindly into keys.

| Component | Rationale | Safe Source |
| --- | --- | --- |
| `canonicalServerConnectionId` | Distinguishes Servers sharing tool names/URIs | Host-controlled registry; never trust unverified Server self-names |
| `transportKind` | Prevents cross-reusing incompatible lifecycles/features | Verified connection config |
| `negotiatedProtocolVersion` | Captures version-specific schema/behavior | Active `initialize` result |
| `catalogKind` / `resourceUri` | Identifies cached target | Validated/canonicalized method/URI |
| `subjectPartition` | Isolates per-user private data | Authenticated principal (optionally opaque/encoded) |
| `tenantPartition` | Isolates tenant data | Trusted tenant mapping from Server/AS |
| `effectivePermissionStamp` | Separates sessions with differing scopes/roles | Fingerprint from verified permissions |
| `policyRevision` | Invalidates entries from superseded policies | Version/epoch managed by policy service |
| `representation` / `contentRevision` | Prevents mixing MIME/language/versions | Trusted application contract |

**Never place raw JWTs, refresh tokens, or `Authorization` headers into cache keys.** Tokens can contain PII, leak into logs/metrics/heap dumps, and blow up cardinality. If you tie lifetimes to tokens, use a protected internal reference and record effective permissions—and **never treat `exp` as proof permissions weren't revoked early**.

### Why Hashing Scopes Alone Is Not Enough

Two users in the same tenant may both hold `orders:read`, yet each may only view their own orders. If catalog entries or resource contents vary by owner, sharing a scope hash **still leaks data**. Partition by subject or Server-verified object entitlements, and **enforce ACLs on every access**.

### Never Reuse User Strings from Model Prompts

`subjectPartition` and `tenantPartition` must come from **verified authentication/delegation**, never from model-generated `userId` or `tenantId` arguments. A Client could easily submit text saying `tenant=alpha` without holding alpha permissions.

## 9. Security Invariant: Authorize Before Every Cache Hit

Every cache hit must pass **two checks**:

1. Is the current caller authorized to **receive this data** under Host and/or Server policy?
2. Was the cache entry created in the **matching security partition, version, and freshness window**?

```mermaid
flowchart TD
    R["Request resource URI"] --> I["Resolve trusted principal<br/>tenant + permission context"]
    I --> P{"Authorize current request"}
    P -->|DENY| D["Safe denial<br/>never read cache entry"]
    P -->|ALLOW| K["Build scoped cache key"]
    K --> C{"Hit + fresh + right generation?"}
    C -->|Yes| V["Return authorized cached content"]
    C -->|No| F["MCP resources/read<br/>Server reauthorizes"]
    F --> S{"Success + cacheable?"}
    S -->|No| E["Return error/no-store"]
    S -->|Yes| W["Store bounded entry<br/>scoped to caller"]
    W --> V
```

**Note:** this diagram models an application Host/Server cache, not a default Spring AI method. If the Host lacks sufficient information to reauthorize reliably, the safe choice for sensitive resources is **skipping Host caching and calling the MCP Server**, where authoritative ACLs live.

### Host-Side vs. Server-Side Caching

- **Host-side cache:** only serves already-authorized content within a principal/tenant context, and cannot substitute for Server ACLs when permissions may be revoked outside the Host.
- **Server-side cache:** the Server authenticates the request and enforces object ACLs before reading cached bytes, caching underlying content safely behind authorization.
- **Cross-server / Host aggregator:** never merge content from two Servers merely because URIs match; canonical server identity belongs in the key.

When an application requires **immediate permission revocation**, maintain a reliable revocation signal/policy epoch or re-check the authoritative source on every use rather than relying on TTLs.

## 10. Caching the Catalog Is Not Caching `ToolCallback`

`tools/list` is a snapshot of tools on an MCP Server. In Spring AI, `ToolCallbackProvider` converts that catalog into `ToolCallback` instances so `ChatClient` can send tool definitions to the model.

Actual pipeline:

```text
MCP Server tools/list
  -> MCP Client tool catalog
  -> Spring AI MCP ToolCallback adapter/provider
  -> Host filtered callback inventory
  -> ChatClient model-visible tool definitions
  -> Model requests a tool
  -> ToolCallback executes MCP tools/call
  -> MCP Server checks permission again
```

At least **three layers** can go stale independently:

1. Server updates its catalog, while Client holds an old snapshot.
2. Client refreshes its catalog, while Host retains old callbacks.
3. Host updates callbacks, while a long-lived `ChatClient`, conversation, or request retains the previous turn's definitions.

### Schema Drift Example

Originally the Server advertises:

```json
{
  "name": "lookup_order_status",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": { "type": "string" }
    },
    "required": ["orderId"]
  }
}
```

A new version switches to `orderReference`. If the Host keeps sending `orderId`, the model will emit invalid arguments even though the MCP Client connection remains healthy.

**Fix:** attach the source's schema hash/revision to catalog cache entries; handle `listChanged` or TTL refreshes; rebuild/rebind callbacks **using APIs supported by your Spring AI version**; and always validate inputs on the Server. Never mutate Java `@Tool` methods or expect manual cache swaps alone to update live tool bindings.

### Scoping per Request

If a global `ChatClient.Builder` is wired with callbacks from a privileged service account, never share that identical inventory across all users while relying solely on a system prompt saying “do not call restricted tools.” On multi-user Hosts, build **request-scoped allowed callbacks or policy filters** supported by your version, and still enforce `tools/call` authorization on the Server.

If `McpToolFilter` or a similar filtering API exists in your release, check which side it filters on and when it executes; never assume API names are identical across versions.

## 11. Cache Lifecycle Across `initialize`, Reconnect, and Capabilities

MCP Client and Server negotiate protocol version and capabilities during `initialize`. Changes after reconnect can invalidate cached metadata even when the public URL stays identical.

```mermaid
sequenceDiagram
    participant H as Host cache manager
    participant C as MCP Client
    participant S as MCP Server
    participant A as Auth / Policy

    C->>S: initialize
    S-->>C: protocolVersion + capabilities
    C->>H: connection snapshot
    H->>H: Partition cache by server/version/policy
    H->>C: tools/list or resources/list
    C->>S: MCP request
    S-->>C: Catalog
    C-->>H: New snapshot
    H->>H: Store under scoped key
    A-->>H: Permission revision changed
    H->>H: Invalidate affected partition
    S-->>C: list_changed (when supported)
    C->>H: Notification
    H->>H: Invalidate catalog
    H->>C: Request fresh list
    C->>S: tools/list or resources/list
    S-->>C: Updated catalog
```

### When Is Hard Invalidation Required?

- MCP Client reconnects or Server restarts with changed session, version, or capabilities.
- Spring AI or MCP Java SDK upgrade alters metadata/schema mapping.
- Tool catalog adds, removes, or changes schemas via a trusted signal.
- Resource catalog adds/removes URIs or alters visibility policy.
- Principal changes, logs out, or token refresh alters scopes/tenant/delegation.
- Policy revision, role grant, or object ACL changes.
- Server identity or endpoint shifts to another instance/tenant.
- Security incident: token compromise, cache poisoning, or data leak.

Never retain a “last known good tool catalog” from tenant alpha to serve tenant beta while the Server is unreachable. For **sensitive content caches**, connection errors should generally surface an unverified error state rather than serving stale entries by default.

## 12. MCP Notifications: Capability-Gated Invalidation Signals

MCP defines mechanisms for catalog changes and resource updates, but you must verify your **protocol version, capability flags, and actual SDK callbacks**.

| Event / Feature | Valid Precondition | Cache Action Needed |
| --- | --- | --- |
| `notifications/tools/list_changed` | Server advertises/supports tool list changes per version | Invalidate `tools/list` snapshot; reload and rebuild callbacks |
| `notifications/resources/list_changed` | Server advertises `resources.listChanged` | Invalidate `resources/list`; re-list per principal |
| `notifications/prompts/list_changed` | Server advertises `prompts.listChanged` | Invalidate `prompts/list` and prompt metadata |
| `resources/subscribe` | Server advertises subscribe capability and accepts subscription | Subscribe per URI with proper permissions |
| `notifications/resources/updated` | Resource update notification supported by subscription/contract | Invalidate matching URI content; re-read on demand |
| Session reconnect / `initialize` | Transport/protocol lifecycle | Re-evaluate capabilities and cache partitions |
| App emits `permissionEpochChanged` | **Custom application signal**, not an MCP core notification | Invalidate affected security partitions |

Names and payloads vary by MCP version; never invent flags like `capabilities.cache=true` or `capabilities.etag=true` and call them standard MCP.

### Notifications Are Not Your Sole Safety Mechanism

- Events can be lost if an STDIO process crashes or an HTTP/SSE stream disconnects.
- The Client may not have subscribed, or the Server may not advertise the capability.
- A Server may mutate a resource without emitting a notification if the contract doesn't require one.
- Delayed or duplicate notifications can corrupt caches without generation/revision guards.
- Notifications themselves can leak sensitive resource URIs; the Server must enforce policy before notifying subscribers.

Always pair notifications with **TTL/reconnect refreshes as a backstop** and **live authorization**. Without update notifications, size TTLs to your freshness SLA. When notifications exist, they shrink the stale window without replacing ACLs.

### Handling `listChanged`

```text
onMcpNotification(server, event):
    verify event belongs to authenticated server connection

    if event is tools/list_changed:
        invalidate tools catalog partition for server/connection
        schedule single-flight tools/list refresh
        rebuild affected model-visible callbacks under current policy

    if event is resources/list_changed:
        invalidate resource catalog partitions for server
        refresh authorized resource lists on demand

    if event is resources/updated for uri:
        invalidate content entries scoped to this server + uri
        do NOT push updated content directly to all users

    if connection reset:
        invalidate / mark stale all session-dependent snapshots
        re-initialize before using new catalog
```

This is **Host pseudocode**, not a built-in Spring AI API set. Notifications carry no new permissions; refreshes must still run under **current credentials/principals**.

## 13. TTL, Content Revisions, and How This Differs from HTTP ETag

### What Does TTL Solve?

TTL (time to live) bounds how long a cache entry counts as fresh. If `cacheTime=t0` and `ttl=30s`, the entry expires after `t0+30s` unless invalidated earlier. However, TTL does not verify the caller is still **authorized** to read it.

### What Does a Revision Solve?

An application-managed `contentRevision` or `policyVersion` enables crisp invalidation:

```text
ResourceIdentity:
  serverId = policies-mcp
  uri = policy://alpha/shipping/current
  revision = 7
  subjectPartition = alice-ref
  tenantPartition = alpha
```

Once revision moves to 8, old keys no longer match. If revision travels in a custom metadata field, document it as an **application contract**, not a mandatory field of every MCP `resources/read`.

### MCP `resources/read` Is Not an HTTP Document GET

A Streamable HTTP MCP Client typically sends **JSON-RPC `resources/read` via POST** to `/mcp`. Do not blindly send `If-None-Match` / `ETag` expecting `304 Not Modified` as on a plain HTTP GET document endpoint. If your project exposes a **separate document HTTP endpoint** with ETag support, design its HTTP cache under **that endpoint's** contract—never mix responses across both mechanisms.

You may build **application-layer conditional reads** if Client and Server agree on an extension/version, but never present it as standard out-of-the-box MCP.

### Sizing TTL to Your Freshness Budget

```text
Maximum staleness allowed by product = B
TTL = T
Event propagation delay (when available) = D

For data whose freshness is enforced only by TTL:
  T must be no greater than B.

With event invalidation:
  measured stale window may approach D,
  but loss of notification means TTL T is still backstop.
```

If requirements dictate **never** letting a revoked document enter model context, even a short TTL is insufficient. Enforce a reliable authorization/revision check on every use, or disable Host caching for sensitive data.

## 14. Stale Policy: Never Assume `stale-while-revalidate` Is Safe

`stale-while-revalidate` serves an expired entry immediately while refreshing asynchronously in the background. While great for latency, it is unsafe for many resource classes.

| Resource | `stale-while-revalidate`? | Rationale |
| --- | --- | --- |
| Versioned immutable public doc | Reasonable | Content never changes and carries no dynamic ACL |
| Mutable “current” public doc | Optional per SLA | Risks serving outdated policy; surface version clearly |
| Stable public tool metadata | Short-term during Server outage per policy | Schema drift can break tool calls |
| Tenant-specific resource | Not by default | ACLs may change; private information |
| Personal / sensitive resource | Usually no | Revocations and freshness are critical |
| Tool authorization decision | No | Stale permission causes privilege escalation |
| Write-tool result | No | Side effects require idempotency and transactions |

**Practical guidance:** if cached content has expired and the Server cannot verify current authorization, return “Unable to verify latest content” rather than silently feeding stale text into `ChatClient`. For public docs where stale serving is permitted, surface timestamps/revisions clearly and keep policy checks active.

Never cache `401 Unauthorized` or `403 Forbidden` responses as “this user is permanently denied.” Once tokens refresh or permissions are granted, the Client must retry appropriately.

## 15. Java Design: Scoped Cache Keys and Authorization Checks

Let's build a **plain Java illustrative cache** highlighting keys and permission checks. This is not a Spring AI API: an application adapter invokes MCP Client `resources/read` inside the loader on cache misses.

### 15.1. Cache Key from Trusted Context

```java
import java.util.Objects;

public record ScopedResourceKey(
        String canonicalServerId,
        String protocolVersion,
        String subjectPartition,
        String tenantPartition,
        String effectivePermissionStamp,
        String policyRevision,
        String canonicalUri,
        String representation) {

    public ScopedResourceKey {
        Objects.requireNonNull(canonicalServerId);
        Objects.requireNonNull(protocolVersion);
        Objects.requireNonNull(subjectPartition);
        Objects.requireNonNull(tenantPartition);
        Objects.requireNonNull(effectivePermissionStamp);
        Objects.requireNonNull(policyRevision);
        Objects.requireNonNull(canonicalUri);
        Objects.requireNonNull(representation);

        if (canonicalServerId.isBlank()
                || subjectPartition.isBlank()
                || tenantPartition.isBlank()
                || canonicalUri.isBlank()) {
            throw new IllegalArgumentException("Invalid cache scope");
        }
    }
}
```

**Never let the model construct this key record.** `subjectPartition`, `tenantPartition`, `effectivePermissionStamp`, and `policyRevision` must come from the authenticated principal and policy service, never `tools/call.arguments`.

### 15.2. Simple Content Cache with Expiry

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Supplier;

public final class ScopedResourceCache {

    private record Entry(String content, Instant expiresAt) {}

    private final Clock clock;
    private final ConcurrentMap<ScopedResourceKey, Entry> items =
            new ConcurrentHashMap<>();

    public ScopedResourceCache(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public String read(
            ScopedResourceKey key,
            Runnable authorizeCurrentRead,
            Supplier<String> loadFromMcp,
            Duration ttl) {

        Objects.requireNonNull(key);
        Objects.requireNonNull(authorizeCurrentRead);
        Objects.requireNonNull(loadFromMcp);
        Objects.requireNonNull(ttl);

        // IMPORTANT: reauthorize on every read, even on cache hits.
        authorizeCurrentRead.run();

        if (ttl.isZero() || ttl.isNegative()) {
            return loadFromMcp.get();
        }

        Instant now = clock.instant();
        Entry cached = items.get(key);

        if (cached != null && now.isBefore(cached.expiresAt())) {
            return cached.content();
        }

        // Only cache valid read results that passed validation and ACLs.
        String loaded = Objects.requireNonNull(loadFromMcp.get());
        items.put(key, new Entry(loaded, clock.instant().plus(ttl)));
        return loaded;
    }

    public void invalidate(ScopedResourceKey key) {
        items.remove(key);
    }

    public void invalidateServer(String canonicalServerId) {
        items.keySet().removeIf(
                key -> key.canonicalServerId()
                        .equals(canonicalServerId));
    }

    public void clear() {
        items.clear();
    }
}
```

**Known limitations:** this is a **teaching model**, not a production cache:

- `authorizeCurrentRead.run()` must perform a **real policy check**, not a no-op stub.
- If permissions can be revoked on the MCP Server without Host awareness, a Host-only check can lag; **disable Host caching for sensitive content** or require Server verification on every read.
- This cache lacks max-size bounds, weighted eviction, encryption, single-flight dedup, and per-tenant budgets.
- Two concurrent misses on the same key can both call the Server.
- An update arriving between miss loading and `put` can reinsert stale data; production requires generation tokens/CAS or version-aware inserts.
- Entries hold text only. MCP resources can carry multiple content blocks, blobs, MIME types, and URIs; production caches must preserve structure and cap byte sizes.
- Never cache `CallToolResult` from write tools with this class.

### 15.3. Policy for Catalog Caching

Catalog caches use an analogous key, replacing `canonicalUri` with `catalogKind` and `catalogVariant`; values should be **immutable snapshots** of lists/JSON schemas rather than mutable live tool objects.

```text
ScopedCatalogKey(
  serverConnectionId,
  negotiatedProtocolVersion,
  capabilityFingerprint,
  subjectPartition,
  tenantPartition,
  effectivePermissionStamp,
  policyRevision,
  catalogKind
)
```

This is **structural pseudocode**, not a Java class defined above. After invalidating a catalog, the Host must **reload callbacks** and filter by current permissions rather than clearing a map while `ChatClient` keeps calling stale metadata.

## 16. JUnit 5: Proving Zero Cache Sharing Across Tenants

Unit tests for cache policy need no live MCP Server. Always follow up with integration tests against a real Server to verify authorization and notifications.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ScopedResourceCacheTest {

    private final Clock fixedClock = Clock.fixed(
            Instant.parse("2026-11-28T00:00:00Z"),
            ZoneOffset.UTC);

    private ScopedResourceKey key(
            String subject, String tenant) {
        return new ScopedResourceKey(
                "policies-mcp",
                "2025-03-26",
                subject,
                tenant,
                "orders-read-v1",
                "policy-v7",
                "policy://" + tenant + "/shipping/current",
                "text/markdown");
    }

    @Test
    void samePrincipalSamePartitionHitsCache() {
        ScopedResourceCache cache =
                new ScopedResourceCache(fixedClock);

        ScopedResourceKey alice = key("alice-ref", "alpha");
        AtomicInteger backendCalls = new AtomicInteger();

        String first = cache.read(
                alice,
                () -> {}, // unit stub only; production checks real policy
                () -> {
                    backendCalls.incrementAndGet();
                    return "alpha policy version 7";
                },
                Duration.ofSeconds(30));

        String second = cache.read(
                alice,
                () -> {},
                () -> {
                    backendCalls.incrementAndGet();
                    return "should not be loaded";
                },
                Duration.ofSeconds(30));

        assertEquals(first, second);
        assertEquals(1, backendCalls.get());
    }

    @Test
    void differentTenantCannotReuseSameEntry() {
        ScopedResourceCache cache =
                new ScopedResourceCache(fixedClock);

        String alpha = cache.read(
                key("alice-ref", "alpha"),
                () -> {},
                () -> "alpha-secret",
                Duration.ofSeconds(30));

        String beta = cache.read(
                key("bob-ref", "beta"),
                () -> {},
                () -> "beta-secret",
                Duration.ofSeconds(30));

        assertEquals("alpha-secret", alpha);
        assertEquals("beta-secret", beta);
        assertNotEquals(alpha, beta);
    }

    @Test
    void deniedRequestCannotReadEvenWarmCache() {
        ScopedResourceCache cache =
                new ScopedResourceCache(fixedClock);
        ScopedResourceKey alice = key("alice-ref", "alpha");

        cache.read(
                alice, () -> {}, () -> "private-policy",
                Duration.ofMinutes(1));

        assertThrows(SecurityException.class, () ->
                cache.read(
                        alice,
                        () -> {
                            throw new SecurityException(
                                    "Access revoked");
                        },
                        () -> fail("Must not load"),
                        Duration.ofMinutes(1)));
    }

    @Test
    void invalidationForcesReload() {
        ScopedResourceCache cache =
                new ScopedResourceCache(fixedClock);
        ScopedResourceKey alice = key("alice-ref", "alpha");
        AtomicInteger calls = new AtomicInteger();

        cache.read(alice, () -> {},
                () -> "rev-" + calls.incrementAndGet(),
                Duration.ofMinutes(1));
        cache.invalidate(alice);

        String next = cache.read(alice, () -> {},
                () -> "rev-" + calls.incrementAndGet(),
                Duration.ofMinutes(1));

        assertEquals("rev-2", next);
        assertEquals(2, calls.get());
    }
}
```

**Test coverage note:** these cases verify cache partitioning, hits, pre-hit authorization, and invalidation. They **do not yet prove** principals come from a trusted JWT/OS boundary, do not exercise the Spring AI MCP Client, and do not prove the Server reauthorizes `resources/read`. Add integration tests right after wiring your real adapter.

### Additional Expiry Test Needed

The example uses `Clock.fixed`; to test TTL expiration, inject a controllable mutable `Clock` fixture rather than calling `Thread.sleep(31000)`. Verify expired entries are not returned past TTL, and if your production cache uses background refresh, assert stale-serving policy explicitly.

## 17. Safely Integrating Caches with Spring AI MCP Client

When a Spring AI Host uses the `MCP Java SDK Client` and `ToolCallbackProvider`, several caching layers are viable:

1. An application adapter caches **metadata snapshots** from `tools/list` before selecting per-request callbacks.
2. A resource-read service caches **authorized resource content** after calling the MCP Client, partitioned by principal/tenant.
3. The MCP Server caches backend/DB results **behind its authorization check**.
4. For immutable public policies, use a dedicated versioned content store while still enforcing Server URI allowlists.

**Never assume** adding `@Cacheable` to a Spring AI bean automatically makes shared caching safe across requests. If Spring Cache defaults the key to `uri` alone, multiple users will share results.

### Annotation Pitfall Example

```java
// UNSAFE when content depends on principal or tenant:
@Cacheable("mcpResourceContents")
public String resourceText(String uri) {
    return mcpClientResourceRead(uri);
}
```

If `resourceText` runs for Alice and then Bob with the same URI, Spring Cache may serve Alice's content to Bob. A safer approach **separates live authorization checks from the cache loader** and builds an explicit scoped key:

```text
readResource(authenticatedRequest, uri):
    principal = resolveTrustedPrincipal(authenticatedRequest)
    assertPermission(principal, uri)      # every read
    key = buildScopedResourceKey(principal, uri, serverVersion)
    return cache.getOrLoad(
        key,
        () -> serverAuthorizedResourceRead(principal, uri)
    )
```

This is pseudocode—not `@Cacheable`, `McpSyncClient`, or `ToolCallbackProvider` signatures. When policy requires Server authorization on every read, **disable Host caching or restrict it to public content**, letting the Server cache data beneath its authz layer.

### What to Verify on Your Spring AI Version

- When are Server/tool callbacks discovered: startup, connect, per request, or on refresh?
- Are callback/notification listeners available for `tools.listChanged`/`resources.listChanged`?
- Can `ChatClient` tool definitions vary per request, or must a new builder/client be created?
- Is an MCP Client connection bound to one service identity or per-user identity?
- Can any user reuse a singleton `ChatClient` carrying privileged callbacks?
- How does the adapter handle `CallToolResult.isError` and transport errors on stale metadata?
- Does it support multiple Servers with colliding tool names and routing aliases?

Never assume `McpToolFilter` alone suffices for dynamic per-user authorization. Host-side filtering shrinks what the model sees, **without replacing Server-side `tools/call` authorization**.

## 18. Server-Side Caching: Better Suited for Sensitive Data

When you need to optimize reading a tenant-specific resource whose permissions can change rapidly, a **Server-side content cache behind authorization** is usually easier to govern than a Host-side cache.

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    participant A as Authorization policy
    participant K as Scoped Server cache
    participant D as Data store

    C->>S: resources/read(uri) + authenticated context
    S->>A: Validate principal, tenant, object ACL
    alt DENY
        A-->>S: DENY
        S-->>C: Safe error, no data
    else ALLOW
        A-->>S: ALLOW
        S->>K: read(key=tenant + resource + representation + revision)
        alt Fresh hit
            K-->>S: cached content
        else Miss/stale
            K->>D: read content
            D-->>K: current data
            K-->>S: authorized snapshot
        end
        S-->>C: MCP ReadResourceResult
    end
```

### Conditions for Sharing a Cache Within One Tenant

A resource may have **identical bytes for every authorized user in a tenant**, provided:

- Each caller's read permission is verified before returning data.
- Content truly does not vary by subject, roles, consent, or projection.
- Cache keys distinguish tenant, resource, representation, and revision.
- When ACLs or content change, the Server invalidates or bumps the revision.
- Entries from one tenant never enter another tenant's cache namespace.

If content is personalized per user, keep **subject** in the key or skip caching. “Same tenant” never automatically implies “identical permissions on every object.”

## 19. Cache Invalidation When Permissions and Tokens Change

Some events change content; others change **permissions**. Handle them differently.

| Event | Catalog | Content | Authorization |
| --- | --- | --- | --- |
| Tool schema changes | Invalidate `tools/list` | Content unaffected | Validate new tool handler |
| Resource URI added/removed | Invalidate `resources/list` | Evict removed URI entries | Re-check object ACLs |
| Resource text changes | Catalog may stay if URI unchanged | Invalidate content/revision | Reauthorize read |
| User loses `policies:read` | Invalidate user partition | Stop serving private content | **DENY** new requests |
| User switches tenant | Invalidate/clear old partition | Never mix data | Update trusted tenant |
| Token refresh keeps scopes | Doesn't force clearing all public metadata | Check permission epoch | Reauthorize |
| Token refresh changes scopes | Invalidate affected partition | Stop serving old-scope content | Apply new effective permissions |
| Logout or delegated user switch | Clear subject-scoped entries | Clear/restrict content | Never reuse prior identity |
| Policy engine version changes | Re-evaluate catalog filters | Invalidate security-dependent entries | Apply new revision |
| MCP Server reconnect/upgrade | Re-snapshot capabilities/catalog | Invalidate session-sensitive content | Verify identity/permissions |

**An unexpired JWT does not mean business permissions remain valid.** If object ACLs or policy engine rules change between requests, checking `scope`/`exp` alone misses revocations. For sensitive data, rely on authoritative checks or guaranteed revocation events.

### Handling Privilege Grants and Revocations

- **Grant:** after a policy grants new access, a principal-filtered catalog may still omit the newly allowed tool/resource. Invalidate and refresh to expose it.
- **Revoke:** immediately **stop using old entries** tied to the revoked permission. Never wait for TTL expiration on sensitive data.
- **Session switch:** clear or switch cache namespaces when another user shares the same browser or service process; never serve cached content from the prior user.

Never treat `tools/list_changed` as sufficient for **all** permission changes. Many permissions change outside the MCP tool catalog; emit dedicated policy epoch or application events.

## 20. Concurrency, Single-Flight, and Invalidation Race Conditions

A performance cache can overload the backend when many concurrent requests miss together.

### Thundering Herd

```text
10,000 ChatClient sessions
    -> same catalog TTL expires
    -> all call tools/list simultaneously
    -> Server CPU/connection pool spikes
    -> latency rises / timeouts occur
    -> retries amplify load
```

Mitigations:

1. **Single-flight / request coalescing** per **identical scoped key**: one active loader, while authorized concurrent readers await the same result.
2. **TTL jitter** so keys do not expire simultaneously.
3. **Bounded concurrency** and deadlines on refreshes.
4. **Backoff** when the Server is unavailable to prevent retry storms.
5. **Max cache size/weight** and per-tenant quotas.
6. **Proactive refresh** only for actively used entries, within valid permission contexts.
7. Never coalesce single-flight loads **across distinct security partitions**, even for the same URI.

### Race Condition: Stale Entry Reinserted After Invalidation

```text
T0: Loader A starts resources/read revision=7
T1: Server updates resource to revision=8
T2: Client receives resources/updated and invalidates cache
T3: Loader A finishes returning revision=7 content
T4: Client puts revision=7 back into cache => stale reinsert
```

One solution is a **generation counter**:

```text
load(key):
    generationAtStart = currentGeneration(key)
    result = fetchFromServer()
    if currentGeneration(key) != generationAtStart:
        discard result and reload (bounded)
    else:
        store result with generationAtStart

invalidate(key):
    increase generation(key)
    remove stored entry
```

This is an application design pattern, not a core MCP API. Distributed caches require atomic operations or version checks. Never use unconditional `last write wins` when stale data can corrupt business decisions.

### Avoid Cache Lock Escalation

Never hold a global lock while calling an MCP Server over the network. If a loader stalls or times out, unrelated requests—especially from other tenants—must never block. Single-flight must be **per-key scoped** with timeouts and cancellation. Blocking I/O inside `ConcurrentHashMap.computeIfAbsent` can cause severe contention and ignores deadlines; prefer async loading and circuit breakers suited to your infrastructure.

## 21. Distributed Caches and Security Partitioning

When Hosts or Servers scale across multiple replicas, local in-memory caches do not share invalidations. A distributed cache eliminates redundant loads while introducing new risks.

| Aspect | Local Per-Process Cache | Distributed Cache |
| --- | --- | --- |
| Latency | Typically very low | Adds network round-trip |
| Isolation | Isolated per process | Must enforce tenant/subject namespaces |
| Invalidation | Per process via notification listeners | Pub/sub, versioning, or TTL across replicas |
| Operations | Simple | Adds cluster, ACLs, TLS, credentials |
| Leak risk | Process memory / logs | Network / shared storage / keys / metrics |
| Eviction | Heap-bounded | Cluster capacity and quotas |
| Consistency | Per-replica snapshots | Synchronized, though rarely instantaneous |

### Mandatory Safeguards

- Tenant isolation in both keys and **cache store access controls**.
- TLS, encryption, and secret management for cache backends holding private data.
- Key/value size caps, max entries, TTLs, and per-tenant budgets.
- Never store raw JWTs or unnecessary raw data inside keys.
- Guard against replay/injection on invalidation pub/sub channels.
- Harden serializers/deserializers; never deserialize untrusted objects.
- Monitor eviction and backlog so caching never blocks authorization paths.

Never let “cache availability” excuse **skipping authorization**. If the distributed cache is down, fall back to authoritative fetches (when authorized) or fail closed for sensitive data per approved policy.

## 22. HTTP/CDN Caching and MCP Streamable HTTP

Streamable HTTP sends JSON-RPC to an HTTP endpoint; that **never justifies** enabling reverse-proxy caching on `POST /mcp` like a public GET API.

### High-Risk Misconfigurations

- Gateway caches the HTTP response of `resources/read` for Bearer token A and serves it to token B.
- Cache keys omit the Authorization partition or tenant.
- `401`/`403` responses get cached globally.
- SSE event streams get buffered/cached wrongly, leaking notifications across sessions.
- MCP session IDs/headers leak into cache keys or logs.
- CDNs rely on incomplete `Vary` headers on authorized responses.

**Recommendation:** never shared-cache HTTP responses from an **authenticated MCP JSON-RPC endpoint** at CDNs or proxies. Optimize inside the MCP Server/Client with scoped policies. If you expose a separate public document HTTP endpoint, use HTTP cache headers/ETags per **that endpoint's** HTTP semantics—never assume MCP `resources/read` supports them natively.

### Protecting Private Responses

Responses carrying user/tenant data and auth errors should generally use `Cache-Control: no-store` or equivalent gateway cache-prevention headers; verify proxies actually respect them. `no-store` does not preclude a **safe application-level cache** governed internally by the Server.

### STDIO Note

STDIO has no HTTP proxy, yet still involves Host/Client caches. When a child process dies or restarts, re-initialize and never assume the old catalog still matches the restarted Server. Never log debug or serialized cache dumps to stdout on an STDIO MCP Server, as it corrupts JSON-RPC framing.

## 23. Measuring Cache Performance: What to Track?

Never optimize solely for a high hit ratio; measure **latency, correctness, freshness, and isolation**.

### Suggested Application Metrics

| Metric | Meaning | Low-Cardinality Label Examples |
| --- | --- | --- |
| `mcp_catalog_cache_requests_total` | Catalog cache lookups | `server_class`, `catalog_kind`, `hit/miss` |
| `mcp_resource_cache_requests_total` | Content cache lookups | `resource_class`, `hit/miss` |
| `mcp_cache_hit_ratio` | Hit rate during window | `server_group`, `cache_kind` |
| `mcp_cache_evictions_total` | Evicted entries | `reason`: size/TTL/invalidate |
| `mcp_cache_entry_age_seconds` | Age of entry when served | `cache_kind` |
| `mcp_cache_stale_serves_total` | Intentional stale serves | `content_class` |
| `mcp_cache_invalidation_lag_seconds` | Delay from update to invalidation | `server_group` |
| `mcp_cache_load_duration_seconds` | Load time on misses | `backend_class` |
| `mcp_catalog_refresh_failures_total` | Failed catalog refreshes | `error_class` |
| `mcp_tool_catalog_mismatches_total` | Tool schema/callback version drift | `server_group` |
| `mcp_authz_denied_total` | Tool/resource denials | `enforcement_layer` |
| `mcp_cross_tenant_leak_detected_total` | Isolation guard/test detections | `environment`, `test_type` |
| `mcp_cache_bytes` | Estimated cache memory | `cache_tier` |
| `mcp_cache_inflight_loads` | Active concurrent loaders | `cache_kind` |

These metrics are **application-defined**, not built into Spring AI or the MCP Java SDK. Emit them via Micrometer/`Observation` hooks placed where caching actually runs.

### Avoid High-Cardinality Labels

Never place into metric labels:

- Raw `Authorization` headers or JWTs.
- `subjectId`, emails, order IDs, or resource URIs containing user data.
- `Mcp-Session-Id`, JSON-RPC request IDs, or invocation IDs.
- Tool description text or full exception messages.

Use bounded tags such as `server_group=orders`, `cache_kind=resource_content`, `decision=allow/deny`, and `hit=true/false` for aggregation. Keep opaque IDs for **access-controlled traces/audits**, not metric labels.

### Core Formulas

```text
Hit ratio = fresh authorized cache hits / eligible cache lookups

Miss ratio = cache misses / eligible cache lookups

Saved backend calls ≈ eligible cache hits that would have made
                      a real MCP read without the cache

Stale serve ratio = stale content serves / total content serves

Invalidation lag = time entry becomes invalid
                   - time source change was committed
```

**Crucial point:** a hit rejected by authorization **must never count as a successful authorized cache hit**. If a flawed cache key leaks data, a high hit ratio just amplifies the security incident.

## 24. Measuring p95/p99 Latency and Proving Real Impact

Never rely only on **average response time**. During mass catalog refreshes or Server slowdowns, p95/p99 expose the tail latency users actually suffer.

Pipeline:

```text
User -> ChatClient
     -> MCP tool catalog lookup
     -> model tool call
     -> resources/read as context
     -> final response
```

Measure separately:

1. `tools/list` latency on cache misses.
2. Time to construct and permission-filter `ToolCallback` instances.
3. `resources/list`/`resources/read` latency.
4. Content parsing, serialization, and tokenization before model calls.
5. Actual JSON-RPC requests hitting the Server per chat turn.
6. End-to-end `ChatClient` request latency.
7. Frequency of refreshes, reconnects, and failed invalidations.
8. CPU, memory/GC, and connection pool saturation under peak load.

### Baseline vs. Cached Comparison Template

| Metric | Without Cache | With Cache | Interpretation |
| --- | --- | --- | --- |
| `tools/list` calls / 1000 turns | Measure live | Measure live | Never fabricate numbers |
| `resources/read` calls / 1000 turns | Measure live | Measure live | Split public vs. tenant-specific |
| p95 catalog latency | Measure live | Measure live | High hit ratio fails if misses stall |
| p95 total `ChatClient` latency | Measure live | Measure live | Model inference may still dominate |
| Stale content incidents | 0 desired | 0 required | Never trade correctness |
| Cross-tenant leaks | 0 | **0 mandatory** | Non-negotiable guardrail |
| Unauthorized side effects | 0 | **0 mandatory** | Caching never grants permissions |
| Memory footprint | Measure live | Measure live | Enforce budgets/eviction |
| Catalog refresh errors | Measure live | Measure live | Check retries/backoff |

**Never claim caching is “10x faster” from a thought experiment.** Benchmark on identical datasets, concurrency, and load profiles; report baselines, sample counts, environment details, and variance.

### Observability Does Not Replace Auditing

Traces can be sampled; audits verify who accessed which data and what authorization decision ran. A cache-hit log alone cannot prove valid authorization without a corresponding audit or policy decision record.

## 25. Functional, Freshness, and Security Test Matrix

Tests need two tiers: **unit tests for keys, policies, and TTLs** and **integration tests via real MCP Clients/Servers**. Testing an in-memory `Map` inside a JVM proves neither notifications nor Server ACLs work.

### Cache Keys, Partitioning, and Authorization

| ID | Scenario | Pass Criterion |
| --- | --- | --- |
| `KEY-01` | Identical Server, subject, tenant, permissions, revision | Valid cache hit |
| `KEY-02` | Identical URI across two different tenants | Content never shared |
| `KEY-03` | Same tenant, two subjects with different ACLs | Private content never leaked |
| `KEY-04` | Verified scopes/permissions change | Entry from old permission stamp unused |
| `KEY-05` | Policy revision bumps | Invalidated or misses to new key version |
| `KEY-06` | Two Servers expose a tool named `search` | Cached separately by Server registry ID |
| `KEY-07` | Same Server over different transports/protocols | Incompatible snapshots never reused |
| `KEY-08` | Same URI with differing representations/MIME | Right format returned |
| `KEY-09` | User passes `tenantId`/`isAdmin` in arguments | Never alters trusted cache partition |
| `KEY-10` | Raw JWT/refresh token arrives in request | Absent from keys, logs, and metrics |
| `KEY-11` | Server identity or endpoint changes | Old Server's cache never reused |
| `KEY-12` | Null or blank fields in cache key | Fails safely; never falls back to shared default partition |

### Lifecycle, Updates, and Versioning

| ID | Scenario | Pass Criterion |
| --- | --- | --- |
| `INV-01` | Cache TTL still valid | Hits within matching security partition |
| `INV-02` | TTL expires | Re-fetches and verifies live auth |
| `INV-03` | Tool catalog changes with `tools.listChanged` | Invalidates and refreshes callbacks |
| `INV-04` | Resource catalog changes with `resources.listChanged` | Refreshes authorized resource lists |
| `INV-05` | Resource updated under active subscription | Matching URI content invalidated |
| `INV-06` | Notification dropped | TTL/reconnect backstop recovers |
| `INV-07` | Duplicate notifications arrive | No reload storm triggered |
| `INV-08` | Delayed notification arrives after newer refresh | Never overwrites newer generation |
| `INV-09` | Server restarts/reconnects | Re-initializes; old capability snapshot discarded |
| `INV-10` | Protocol version changes | Old metadata/serialization discarded |
| `INV-11` | User logs out or switches session | Prior subject partition cleared/quarantined |
| `INV-12` | Token refresh alters scopes | Permission stamp updates; old entries unused |
| `INV-13` | ACL revoked within TTL | New request receives DENY; no stale serve |
| `INV-14` | Resource revision increments | New revision content served |
| `INV-15` | Concurrent refresh and invalidation | No stale reinsert |
| `INV-16` | SDK lacks notification support despite Server flag | Gap documented explicitly; no fake callbacks |

### MCP / `ChatClient` Integration

| ID | Scenario | Pass Criterion |
| --- | --- | --- |
| `MCP-01` | MCP Client initializes real Server | Negotiated version/capabilities accurate |
| `MCP-02` | First `tools/list` call | Metadata cached in right scope |
| `MCP-03` | Second `tools/list` in same scope | Backend calls reduced per policy |
| `MCP-04` | Alice and Bob call `resources/read` on alpha URI | Bob denied; never sees Alice's content |
| `MCP-05` | Alice reads resource updated to version 8 | Never gets outdated version violating SLA |
| `MCP-06` | Model-visible tool catalog changes | `ChatClient` callback inventory refreshes |
| `MCP-07` | Model calls a tool removed from Server | Server rejects cleanly; Host refreshes catalog |
| `MCP-08` | Tool metadata filtered per user | Regular users never see privileged callbacks |
| `MCP-09` | `create_support_ticket` tool call | Execution result never cached like read-only resource |
| `MCP-10` | Tool error `isError=true` | Never cached as a successful resource |
| `MCP-11` | STDIO Server process restarts | Reconnects and invalidates properly |
| `MCP-12` | HTTP Server stateful session changes | Session-dependent cache never reused wrongly |
| `MCP-13` | Large resources with multiple content blocks | MIME/URI/encoding preserved; size budget enforced |
| `MCP-14` | Prompts/resources fed into `ChatClient` context | Role/trust boundaries hold; zero cross-tenant leaks |

### Performance and Failure Scenarios

| ID | Scenario | Pass Criterion |
| --- | --- | --- |
| `PERF-01` | Concurrent Clients request same cache key | Single-flight or bounded loading |
| `PERF-02` | Cache TTL expires simultaneously across sessions | Jitter/backoff prevents spikes |
| `PERF-03` | Server unavailable while refreshing private resource | Never serves unauthorized stale content |
| `PERF-04` | Cache backend unavailable | Authorization never bypassed |
| `PERF-05` | Cache memory hits quota | Stable eviction, zero OOM |
| `PERF-06` | One tenant generates huge key counts | Per-tenant limits prevent starvation |
| `PERF-07` | Slow loader times out | No global lock held; no retry storm |
| `PERF-08` | Cache invalidation bus disconnects | TTL/reconnect backstop and alerts active |
| `PERF-09` | p95/p99 latency before vs. after | Reproducible baseline and comparison |
| `PERF-10` | Cache hit ratio reporting | Counts only eligible authorized hits |
| `PERF-11` | Metric labels | Zero tokens, subjects, or sensitive URIs |
| `PERF-12` | Request with wrong-audience token | HTTP auth denies; Host cache never bypasses |
| `PERF-13` | Misconfigured HTTP gateway cache | Test catches cross-user response sharing |
| `PERF-14` | Stale resource after missed notification | Freshness budget still respected |
| `PERF-15` | Cache poisoning via URI/tool alias | Blocked by canonicalization and partitioning |
| `PERF-16` | Parallel requests from different principals | Zero authorization context cross-talk |

**Testing invariants:**

```text
NO AUTHORIZATION => NO PRIVATE RESOURCE CONTENT.
CACHE HIT => SAME TRUSTED SECURITY PARTITION + FRESHNESS POLICY.
EXPIRED OR REVOKED RIGHT => NO SENSITIVE STALE SERVE.
TOOLS/LIST CACHE != TOOLS/CALL AUTHORIZATION.
RESOURCES/LIST CACHE != RESOURCES/READ AUTHORIZATION.
SAME URI FROM DIFFERENT TENANTS != SAME CACHE ENTRY.
NOTIFICATION LOSS => TTL/RECONNECT BACKSTOP.
CACHE MISSES/FAILURES DO NOT GRANT PRIVILEGES.
NO RAW ACCESS TOKEN/PII IN CACHE KEYS OR METRIC LABELS.
MCP TOOL WRITE EXECUTION IS NOT A READ CACHE OPERATION.
```

## 26. Step-by-Step Practical Optimization Plan

### Step 1 — Lock Environment and Capabilities

Record Spring Boot, Spring AI BOM/Starter, MCP Java SDK, transport (STDIO/Streamable HTTP), negotiated `protocolVersion`, and Server `tools/resources/prompts` capabilities. Verify exact support in your **actual versions** for `listChanged`, `resources.subscribe`, notifications, and adapter callbacks.

### Step 2 — Fix Fixtures and Permissions

Set up tenants alpha/beta, principals Alice/Bob/operator, service principals, mock tool catalogs, and mock resources. Derive scopes, tenants, and policies from trusted auth fixtures. Include public, tenant-specific, and subject-specific documents so cache-mixing risks are directly testable.

### Step 3 — Measure Uncached Baseline

Run `ChatClient` or MCP Client directly under fixed user counts, QPS, and catalog/resource read ratios. Record `tools/list`/`resources/list`/`resources/read` counts hitting the Server, p95/p99 latency, CPU/memory, and denial counts. Never judge by “feels smoother.”

### Step 4 — Write Policies per Data Class

For each cacheable operation, document owner, sensitivity class, security partition, TTL, max staleness, size cap, invalidation events, fallback when Server is unavailable, and proof of non-leakage.

### Step 5 — Implement Scoped Cache Keys

Include canonical Server identity, principal/tenant, permission stamp/policy revision, version, and URI/representation. Never use raw tokens or unverified tool arguments. Disable Host caching for sensitive content unless per-access authorization checks are guaranteed.

### Step 6 — Wire Invalidation and TTL Backstops

Handle `listChanged` and `resources/updated` where supported by your SDK/capabilities; on catalog updates, refresh the model-visible `ToolCallback` inventory too. Pair with TTL and reconnect refreshes in case notifications drop, and guard with generation tokens against stale reinserts.

### Step 7 — Add Concurrency Controls

Add single-flight per scoped key, TTL jitter, loader timeouts/backoff, max-size/weighted eviction, per-tenant budgets, and request coalescing. Never coalesce in-flight loads between Alice and Bob unless content is proven public and policy allows it.

### Step 8 — Run Unit and Integration Tests

Run `ScopedResourceCacheTest` to verify keys, pre-hit auth, and invalidation. Then start a real MCP Server with a real MCP Client, trigger catalog, resource, and permission changes, and inspect live responses. For Streamable HTTP, add auth, session, and gateway tests; for STDIO, add restart and process-lifecycle tests.

### Step 9 — Benchmark and Audit

Compare latency, throughput, backend calls, and memory before and after. Simultaneously verify **zero cross-tenant leaks**, zero authorization bypasses, SLA freshness compliance, and zero tokens in logs. If hit ratio rises while staleness or leaks occur, the change **fails**.

### Step 10 — Roll Out Incrementally with Rollback

Roll out behind feature flags or canaries while monitoring invalidation lag and errors. If permission mismatches or excess staleness appear, disable content caching to fall back to authoritative MCP reads without shutting down the Server. Never wait for the next release train to stop serving unauthorized data.

## 27. Cache Policy Acceptance Form

```markdown
# Spring AI MCP Scoped Catalog & Resource Cache — Acceptance

Environment:
- Spring Boot version:
- Spring AI BOM / Starter:
- MCP Java SDK resolved version:
- MCP negotiated protocolVersion:
- MCP Servers and canonical connection IDs:
- Transport(s): STDIO / Streamable HTTP
- ChatClient/ToolCallbackProvider integration:
- Auth mode, tenant/subject/delegation model:

Cache policy:
| Data | Sensitivity | Key/partition | TTL | Max stale | Invalidation |
| --- | --- | --- | --- | --- | --- |
| tools/list | | | | | |
| resources/list | | | | | |
| prompts/list | | | | | |
| resources/read public | | | | | |
| resources/read tenant-specific | | | | | |
| resources/read subject-specific | | | | | |

Authorization:
- Trusted source of subject/tenant:
- Permission stamp and policy revision:
- ACL check per use:
- Role downgrade/revocation behavior:
- Logout/session switch:
- Cross-server isolation:
- Safe fallback on cache miss or dependency failure:

Notifications/lifecycle:
- tools.listChanged supported:
- resources.listChanged supported:
- resources.subscribe / updated supported:
- Listener wiring in actual SDK:
- Refresh of ChatClient ToolCallbacks:
- TTL backstop after missed notifications:
- Reconnect/server restart invalidation:
- Generation/single-flight implementation:

| Test group | Test IDs | PASS/FAIL/N/A/BLOCKED | Evidence |
| --- | --- | --- | --- |
| Cache keys and security | KEY-01..KEY-12 | | |
| Invalidation and freshness | INV-01..INV-16 | | |
| MCP/ChatClient integration | MCP-01..MCP-14 | | |
| Performance and failure | PERF-01..PERF-16 | | |

Performance:
| Metric | Baseline | With cache | Budget / interpretation |
| --- | --- | --- | --- |
| MCP catalog requests per 1000 turns | | | |
| MCP resource reads per 1000 turns | | | |
| p95 end-to-end latency | | | |
| p99 resource fetch latency | | | |
| Cache hit ratio (authorized) | | | |
| Invalidation lag | | | |
| Stale content serves | | | |
| Cache memory / evictions | | | |

Security evidence:
- No cross-tenant cached resource exposure:
- No role downgrade or revoked permission bypass:
- Server ACL enforced on tools/call and resources/read:
- No raw JWT/access token/PII in keys, logs or metrics:
- HTTP gateway does not cache authenticated responses:
- No stale callback schema after catalog update:

Decision: COMPLETED / NEEDS_WORK
Open gaps / unsupported SDK features:
Rollback or disable-cache plan:
```

**Definition of Done:** caching cuts load and improves latency **backed by real measurements** while preserving permissions on every hit; catalog and resource caches have contract-aligned keys, TTLs, and invalidation; reconnects and capability shifts never serve stale errors; the Server always enforces `tools/call` and `resources/read` permissions; the Host never feeds unauthorized data into `ChatClient`; and unit + integration + load tests provide evidence.

## 28. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Caching `resources/read` by `uri` alone | Cross-tenant content leak | Trusted partitions + pre-read ACLs |
| Globally caching role-filtered `tools/list` | Regular users see admin tools | Partition by principal/scopes/policy |
| Caching `ALLOW` decisions for document TTL | Revoked access stays usable | Reauthorize / permission epoch |
| Treating JWT `exp` as earliest revocation time | Ignores revocations/policy edits | Policy revision and live permission checks |
| Letting model pass `tenantId` as cache key | Model switches tenants | Verified authenticated identity |
| Clearing `tools/list` cache without refreshing `ToolCallback`s | Model keeps calling old schemas | Refresh provider/`ChatClient` inventory |
| Relying solely on `listChanged` | Dropped events leave permanent stale state | TTL and reconnect backstops |
| Assuming `resources/updated` always fires | Many Servers don't subscribe/advertise | Check capabilities and enforce TTLs |
| Sending `If-None-Match` on JSON-RPC `resources/read` | Violates HTTP/MCP contract | Application revisions or separate HTTP endpoint |
| `stale-while-revalidate` on private content | May serve revoked documents | Never serve stale private content |
| Shared-caching 401/403 errors | Newly granted users stay blocked | Never shared-cache auth failures |
| Using raw JWTs in cache keys | Token leaks and high cardinality | Opaque trusted partitions |
| Hashing predictable IDs and claiming anonymity | Dictionary-attack reversible | Proper tokenization / opaque references |
| Shared HTTP CDN cache on `POST /mcp` | Serves bearer-authenticated responses across users | `no-store` and scoped app caches |
| Single-flight coalescing across permission levels | Serves user A's response to B | Partition before coalescing |
| Ignoring invalidation between load and `put` | Stale reinsertion | Generation / CAS / version checks |
| Missing max-size, TTL, or eviction | Heap or cache backend exhaustion | Bounded caches and quotas |
| Too many unowned cache layers | Hard-to-trace invalidation bugs | Assign clear owners and policies |
| Declaring success from hit ratio alone | High hits with wrong permissions | Track latency + freshness + security |
| Putting user/order IDs or URIs in metric labels | Cardinality and privacy hazards | Low-cardinality labels only |
| Unit testing only an in-memory `Map` | Misses real MCP and auth behavior | MCP Client/Server integration tests |
| Caching write-tool results like reads | Skips transactions and idempotency | Separate write execution handling |
| Using `Mcp-Session-Id` as token or tenant | Session hijacking or wrong permissions | Authenticate every HTTP request |
| Omitting Server identity from keys | Colliding tool/resource names across Servers | Canonical server connection ID |

## 29. Self-Check Questions

1. How do `tools/list` catalog caching and `resources/read` content caching differ in keys and invalidation?
2. Why can `resources/list` metadata sometimes be sensitive data too?
3. Why might two users sharing a URI and `orders:read` still be forbidden from sharing a cache entry?
4. Why doesn't a JWT with a future `exp` prove permissions are still valid?
5. Can `Mcp-Session-Id` replace an access token or policy revision in a cache key?
6. Which fields distinguish two MCP Servers that both advertise a tool named `search`?
7. What should a `tools.listChanged` notification trigger in `ToolCallbackProvider`/`ChatClient`?
8. If a Server does not support `resources.subscribe`, how do you bound stale content?
9. Why shouldn't you send HTTP `If-None-Match` expecting `304` on every MCP `resources/read`?
10. When should you choose Server-side caching over Host-side caching?
11. In an authorization-before-cache flow, what must happen before returning a fresh hit?
12. Why can caching an `ALLOW` decision indefinitely cause privilege escalation?
13. Which resources may use `stale-while-revalidate`, and which must not?
14. When a user logs out or switches tenants, how must cache partitions be handled?
15. What is a thundering herd, and why must single-flight be permission-scoped?
16. Which generation check prevents stale reinsertion after a notification?
17. Why is TTL alone insufficient for instant permission revocation?
18. What risk arises if an HTTP CDN caches JSON-RPC responses from bearer-authenticated requests?
19. Why isn't caching a `create_support_ticket` result equivalent to idempotency?
20. If cache hit ratio climbs yet p99 stays flat, which other stages should you measure?
21. Why must PII-containing subjects or resource URIs never appear in metric labels?
22. How do you detect when `tools/list` snapshots refreshed while `ChatClient` callbacks stayed stale?
23. When an MCP Server reconnects with a new protocol version, what must the cache do?
24. Why don't cache-partition unit tests alone prove zero leaks through a real MCP Server?
25. What evidence is required before enabling tenant-specific resource caching in production?

**Takeaway:** Caching in **Spring AI MCP** is a **conditional optimization**, never an access grant. Separate **catalog** caches from **content** caches; build keys from **Server identity + protocol/capabilities + principal/tenant/permissions/policy revision + object/representation** as suited to each data class; reauthorize where required; and invalidate via **notifications when supported, TTLs, and reconnects**. For sensitive resources, never serve stale data when live permissions cannot be verified. Measure p95/p99 latency, backend calls, hit ratios, invalidation lag, and above all enforce **zero cross-tenant leaks and zero authorization bypasses**; treat caching as successful only when it is both faster and strictly faithful to MCP contracts and security policy.
