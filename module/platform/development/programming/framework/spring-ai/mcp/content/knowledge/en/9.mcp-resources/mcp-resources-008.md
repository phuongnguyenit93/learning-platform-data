# Subscribing to Resource Updates When Capabilities Allow

> **Chapter:** Providing and Managing MCP Resources  
> **Module:** SPRING_AI_MCP  
> **Context:** Spring AI implements the Model Context Protocol (MCP) so AI applications can access tools, resources, and prompts under a unified contract. This lesson focuses on **resource subscriptions**: enabling an MCP Client to detect when a resource changes, re-read data at the right time, and avoid relying on mechanisms the MCP Server has not advertised.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **reading a resource**, **tracking resource content updates**, and **detecting resource list changes**.
2. Inspect `capabilities.resources.subscribe` and `capabilities.resources.listChanged` after MCP initialization.
3. Understand the roles of `resources/subscribe`, `notifications/resources/updated`, and `resources/unsubscribe` in MCP versions that support them.
4. Design a subscribe → notify → re-read → unsubscribe lifecycle with disconnect recovery.
5. Identify Spring AI MCP Server/Client integration points without assuming SDK APIs remain unchanged across versions.
6. Test data updates, URI errors, authorization, session state, and missed notifications.

## 1. Why Do MCP Resources Need a Tracking Mechanism?

An **MCP Resource** is data readable through a URI identifier — such as policy documents, project status, product catalogs, or configurations an MCP Server exposes to an MCP Client. Unlike a **tool** used to execute actions or active queries, a resource is modeled as a discoverable, readable content source.

Suppose an MCP Server exposes a resource:

~~~text
orders://tenant-a/DH-108/summary
~~~

When the client calls `resources/read`, it receives content describing the order status at read time. Minutes later, the order is handed off to a carrier. If the client keeps only the stale copy in memory, `ChatClient` risks answering with outdated status.

There are three ways a client can handle updates:

| Approach | How It Works | Trade-offs |
| --- | --- | --- |
| **Read on demand** | Call `resources/read` whenever data is needed | Simple, but adds extra requests and potential latency |
| **Polling** | Periodically re-call `resources/read` | Fits when subscriptions are absent, but can perform redundant reads |
| **Subscription** | Subscribe to a URI, receive notifications on change, then re-read | Cuts polling overhead if server/transport support it, but requires session and missed-event handling |

Not every MCP Server supports subscriptions. A client must only rely on tracking when the **negotiated protocol version and capabilities** allow it.

## 2. Three Distinct Events That Should Not Be Equated

Resource discovery, resource content, and resource notifications serve distinct purposes.

| Operation or Notification | Meaning | Client Effect |
| --- | --- | --- |
| `resources/list` | Fetch the list of resources exposed by the server to the client | Display or refresh the catalog |
| `resources/read` | Read the content of a resource URI | Update active content |
| `resources/subscribe` | Request tracking a URI in supporting MCP versions | Record subscription if accepted by server |
| `notifications/resources/updated` | Indicates content at the associated URI changed | Re-call `resources/read` if still interested |
| `resources/unsubscribe` | Stop tracking a subscribed URI | Release tracking state |
| `notifications/resources/list_changed` | The list of available resources changed | Re-call `resources/list` |

**`notifications/resources/updated` does not carry the full new content by default.** It signals that the URI's content needs refreshing. The client must re-read it to obtain the updated copy.

Conversely, `notifications/resources/list_changed` concerns the **catalog** — such as newly added or removed resources. It **does not replace** notifications that a specific resource's content changed.

A resource's content can change while the URI list stays identical; in that case `list_changed` is not equivalent to `updated`.

## 3. Checking Capabilities Before Subscribing

During `initialize`, the MCP Client and Server exchange protocol versions and supported capabilities. On MCP versions advertising subscriptions via `resources.subscribe`, the server may return:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "resources": {
        "subscribe": true,
        "listChanged": true
      }
    },
    "serverInfo": {
      "name": "orders-resource-server",
      "version": "1.0.0"
    }
  }
}
~~~

Here:

- `resources.subscribe: true` indicates the server can support subscribing to resource content updates **under the active MCP version's contract**.
- `resources.listChanged: true` indicates the server can emit notifications when the **resource list** changes.
- The two flags are **independent**. `listChanged: true` does not imply `resources/subscribe` is supported.
- `protocolVersion` is the MCP protocol version, not the Spring AI BOM version or server implementation version.

The version string above is only a **concrete example**, not a guarantee that every Spring AI / MCP SDK release emits or supports the exact same subscription methods. Check the specification for the exact version negotiated between both sides; if that version changes how subscriptions are represented, use **that version's mechanism** rather than forcing legacy methods.

### 3.1. Rules on the MCP Client Side

A client can branch according to this logic:

~~~text
initialize()
verifySupportedProtocolVersion()
sendInitializedNotification()

if serverCapabilities.resources.subscribe == true
   and protocolVersionSupportsResourceSubscription:
    enableSubscribeFeature()
else:
    enableReadOnDemandOrControlledPolling()

if serverCapabilities.resources.listChanged == true:
    enableResourceCatalogRefreshNotifications()
~~~

This is **pseudocode**, not concrete Spring AI APIs. Its goal is to highlight the functional branches clearly.

Do not assume every MCP Server exposes the `resources` capability, or that every SDK version surfaces both booleans on the exact same Java class. Read the properties from the actual initialization result.

### 3.2. A Capability Is Not an Access Permission

A server advertising `resources.subscribe: true` means **the feature exists**, not that every URI is open for subscription.

Example:

- Client A has permission to read `orders://tenant-a/DH-108/summary`.
- Client B from another tenant is forbidden from reading that URI.

Even when both clients connect to the same server with `subscribe: true`, the server must reject unauthorized subscriptions and must never emit sensitive content or events to unauthorized recipients.

## 4. Resource Subscription Lifecycle

A common lifecycle:

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    participant B as Data System
    C->>S: initialize
    S-->>C: protocolVersion + resources.subscribe
    C->>S: notifications/initialized
    C->>S: resources/subscribe(uri)
    S-->>C: Subscription succeeded
    C->>S: resources/read(uri)
    S-->>C: Current version content
    B-->>S: Data for URI changes
    S-->>C: notifications/resources/updated(uri)
    C->>S: resources/read(uri)
    S-->>C: Latest content
    C->>S: resources/unsubscribe(uri)
    S-->>C: Unsubscribe result
~~~

In practice, multiple updates can occur, notifications can arrive before or after a read, or connections can drop. Clients should design content updates around **re-reading current state**, never assuming each notification is a full payload patch applicable to old data.

### 4.1. Subscribing with `resources/subscribe`

Example JSON-RPC request:

~~~json
{
  "jsonrpc": "2.0",
  "id": 20,
  "method": "resources/subscribe",
  "params": {
    "uri": "orders://tenant-a/DH-108/summary"
  }
}
~~~

A successful response may return an empty result object:

~~~json
{
  "jsonrpc": "2.0",
  "id": 20,
  "result": {}
}
~~~

When the server accepts a subscription, **the exact subscribed URI** is the unit of subscription. A client must never assume subscribing to one URI automatically subscribes to all resources sharing a prefix or belonging to the same tenant.

Subscription can fail if the URI does not exist, is unsupported, the caller lacks permissions, or the server rejects subscriptions in the current session state. Inspect the exact error format for your MCP and SDK version.

### 4.2. Reading Initial Content

Right after subscribing successfully, the client normally fetches the current snapshot:

~~~json
{
  "jsonrpc": "2.0",
  "id": 21,
  "method": "resources/read",
  "params": {
    "uri": "orders://tenant-a/DH-108/summary"
  }
}
~~~

Illustrative response:

~~~json
{
  "jsonrpc": "2.0",
  "id": 21,
  "result": {
    "contents": [
      {
        "uri": "orders://tenant-a/DH-108/summary",
        "mimeType": "application/json",
        "text": "{\"orderId\":\"DH-108\",\"status\":\"PROCESSING\",\"version\":7}"
      }
    ]
  }
}
~~~

Here, `contents[0].text` is a **string containing JSON** because the resource is exposed as text. Clients must handle content types properly: binary resources may use an encoded `blob` per contract instead of `text`. Never assume every resource is a raw JSON object directly under `result`.

Why **subscribe first, read second**? This closes the gap where a resource mutates between the initial read and when the subscription takes effect. If the client **reads first and subscribes afterward**, an update occurring in between might never be noticed.

Even when subscribing first, the client must tolerate notifications arriving while the initial `resources/read` is in flight. A simple strategy marks the resource “dirty” and re-reads until state stabilizes, bounded to avoid infinite loops.

### 4.3. Server Emits `notifications/resources/updated`

When the order changes status, the server can emit:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/resources/updated",
  "params": {
    "uri": "orders://tenant-a/DH-108/summary"
  }
}
~~~

A notification **has no `id`** and **expects no response** for the notification itself. The URI tells the client which resource needs refreshing.

Upon receiving the notification, the client should:

1. Verify the URI belongs to the set of resources it is watching.
2. Mark the old cached content as needing refresh.
3. Call `resources/read` on that exact URI if fresh data is needed.
4. Handle re-read failures (URI deleted, permissions revoked, server temporarily unavailable).
5. Update the cache and context object supplied to `ChatClient` after validating the new content.

**Never treat the notification itself as the new content**, because `updated` only signals a change without promising the new payload or a delta patch.

### 4.4. Unsubscribing

When the client no longer cares about the resource or the user ends the session:

~~~json
{
  "jsonrpc": "2.0",
  "id": 22,
  "method": "resources/unsubscribe",
  "params": {
    "uri": "orders://tenant-a/DH-108/summary"
  }
}
~~~

Illustrative success response:

~~~json
{
  "jsonrpc": "2.0",
  "id": 22,
  "result": {}
}
~~~

The client should release both subscription cache state and related handlers. The server must stop sending notifications to the canceled subscription. How duplicate unsubscribes or unsubscribing an unsubscribed URI behave depends on the contract/SDK and should be tested rather than assumed to always succeed.

## 5. Content Tracking vs. Resource List Tracking

Suppose the server initially exposes:

~~~text
orders://tenant-a/DH-108/summary
orders://tenant-a/DH-109/summary
~~~

When `DH-108` transitions from `PROCESSING` to `SHIPPED`:

- The URI list can remain **unchanged**.
- If subscribed, the server emits `notifications/resources/updated` for that URI.
- The client calls `resources/read` to retrieve the new content.

When the server adds `DH-110` or retires `DH-109`:

- The catalog changed.
- If `listChanged` is supported, the server can send:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/resources/list_changed"
}
~~~

- The client uses `resources/list` to refresh the list.
- Existing subscriptions do not automatically cover new URIs; if the client wants to watch `DH-110`, it must decide and subscribe using the applicable mechanism.

| Business Event | Appropriate Notification When Supported | What Should the Client Do? |
| --- | --- | --- |
| Subscribed resource content changed | `notifications/resources/updated` | Call `resources/read` for that URI |
| A new resource appears in catalog | `notifications/resources/list_changed` | Re-call `resources/list`; decide whether to subscribe to the new URI |
| A resource disappears from catalog | `notifications/resources/list_changed` | Update catalog; clean up stale cache and subscription |
| Data behind an unadvertised resource changed | Not necessarily notified to client | Do not broadcast events to unauthorized callers |
| Server lacks `subscribe` | Do not rely on `resources/updated` | Use on-demand reads or controlled polling |

**`resources/templates/list`** may expose URI templates such as `orders://{tenant}/{orderId}/summary`. Discovering a template **does not equate** to permission to subscribe to all resources matching the template. When watching, apply the exact concrete URI and caller permissions. Some SDK/transport versions impose specific limits on dynamic URIs, so verify actual support.

## 6. Integrating with Spring AI MCP Server and Client

Spring AI provides starters/adapters for building MCP Servers and MCP Clients and using MCP capabilities inside `ChatClient` applications. However, resource-registration APIs, notification callbacks, and `subscribe` exposure can vary across Spring AI and MCP Java SDK lines.

**Distinguish two layers:**

- **Spring AI layer:** auto-configures server/client, connects tool callbacks or models, and provides version-dependent resource registration.
- **MCP Java SDK layer:** processes MCP messages, sessions, transports, and may expose lower-level hooks/callbacks to emit or receive notifications.

Never assume that merely adding a resource `@Bean` or providing `resources/list` will make the Spring AI starter **automatically** watch every database change and emit `notifications/resources/updated`. The application must wire domain change events to the real notification API available.

### 6.1. Server Architecture Minimizing SDK Coupling

~~~mermaid
flowchart LR
    DB["Database / domain events"] --> E["ResourceChangeListener"]
    E --> R["Resource registry / resolver"]
    R --> S["MCP resources/read"]
    E --> N["Subscription notifier adapter"]
    N --> X["MCP SDK / transport"]
    X --> C["MCP Client"]
    C -->|"resources/read"| S
~~~

You can structure code as:

| Application Component | Responsibility | SDK-Dependent? |
| --- | --- | --- |
| `ResourceRepository` | Reads authorized source data | No |
| `ResourceUriResolver` | Maps URIs to resources and tenants | No |
| `ResourceSubscriptionRegistry` | Stores valid URI/session/subscriber entries when the SDK leaves management to the app | Depends on API |
| `ResourceChangeListener` | Receives change events and identifies affected URIs | No |
| `McpResourceNotificationAdapter` | Emits notifications via the active SDK API | Yes |
| `McpResourceReader` | Returns resource content via the read callback | Yes, at integration boundary |

Some SDK versions manage subscriptions internally; in that case **do not build a duplicate application registry**. If the SDK does not provide complete tracking out of the box, manage the registry, session lifecycle, and notification emission using the official hooks of your active version.

### 6.2. Server-Side Pseudocode

Illustrative example showing **conceptual flow**, not Java code you can copy and compile verbatim across every SDK version:

~~~java
// PSEUDOCODE: these methods and types are custom application APIs.
onSubscribe(requestContext, uri) {
    Caller caller = requestContext.verifiedCaller();
    ResourceId resource = resolver.parse(uri);

    authorization.requireRead(caller, resource);
    subscriptions.add(requestContext.sessionId(), caller, resource);
    return emptySuccess();
}

onDomainResourceChanged(resourceId) {
    for (Subscription subscription : subscriptions.forResource(resourceId)) {
        if (!authorization.canRead(subscription.caller(), resourceId)) {
            subscriptions.remove(subscription);
            continue;
        }
        notificationAdapter.sendResourceUpdated(
                subscription.sessionId(), resourceId.uri());
    }
}

onResourceRead(requestContext, uri) {
    ResourceId resource = resolver.parse(uri);
    authorization.requireRead(requestContext.verifiedCaller(), resource);
    return repository.loadCurrentContent(resource);
}
~~~

Notes:

- `notificationAdapter.sendResourceUpdated(...)` is an **illustrative** adapter name, not a promise that the SDK exposes that exact method.
- Notifications should target actually subscribed URIs and live sessions.
- Read permission must be verified **both at subscribe time and at read time**. When permissions are revoked, stop sending sensitive events to stale subscriptions.
- When a registry holds thousands of subscriptions, manage memory, prune dead sessions, and avoid redundant duplicate sends.
- Emitting a notification does not guarantee every client received it and re-read the new data.

### 6.3. Spring AI MCP Client Side

On the client, a resource manager can maintain:

~~~text
ResourceWatchManager
  ├── active capabilities
  ├── desired URIs to watch
  ├── server-accepted subscriptions
  ├── cached content and dirty flags
  └── refresh callback on notification arrival
~~~

When the MCP Client supports subscription APIs in the chosen SDK, this manager calls them. When the SDK lacks support or the server does not advertise the capability, it falls back to on-demand `resources/read` or bounded-interval polling.

Fresh data can be fed into an application using `ChatClient` through an appropriate context provider; **subscriptions do not automatically force the model to read the new resource**. The application must decide when to inject updated content into prompts/context, refresh UI, and avoid answering from stale caches.

## 7. Transports and Receiving Notifications While Connected

### 7.1. STDIO

With STDIO, the MCP Client and Server communicate over `stdin` and `stdout` using JSON-RPC messages. When the server needs to notify about updates, notifications travel over the protocol channel the client is reading.

- `stdout` is reserved exclusively for JSON-RPC; never print `System.out.println` or logs to it.
- `stderr` is suitable for diagnostics and logging.
- When the process exits or the client disconnects, subscriptions from that session must not be treated as permanently active.
- The client may need to restart, re-initialize the session, and re-subscribe to URIs after reconnecting.

### 7.2. Streamable HTTP

With MCP over Streamable HTTP, the server can send messages over SSE HTTP responses when supported by the version and transport. How the server performs **server-initiated notifications** depends on stream mechanics, sessions, and implementation; it may involve a GET SSE stream or an active open HTTP stream.

Conditions for notifications to reach the client:

1. The client has a listener mechanism over the selected transport.
2. The session/call correlation remains valid and the server knows where to emit.
3. Proxies or load balancers do not buffer SSE events until the request finishes.
4. Timeouts at the client, ingress, and reverse proxy do not sever connections prematurely.
5. Session headers such as `Mcp-Session-Id` are preserved when used by the version/implementation.

An Nginx configuration may need response buffering disabled for the SSE-enabled MCP endpoint:

~~~nginx
location /mcp {
    proxy_pass http://mcp_backend;
    proxy_http_version 1.1;
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 300s;  # Example value; tune to workload
}
~~~

This is an **illustrative config snippet**. Do not blindly copy `300s` as a universal default. An outer load balancer may enforce shorter timeouts. Never add WebSocket upgrade headers, since SSE is not WebSocket.

### 7.3. Notifications Can Be Missed

**Subscriptions do not equate to a guaranteed-delivery message queue.** If the network drops or the client reconnects, updates occurring during the gap may never reach the client unless the transport/server supports resumption for that version and the application uses it properly.

A safe recovery strategy:

~~~text
Disconnect or session expiration
    ↓
Mark existing cache as potentially stale
    ↓
Reconnect and run initialize / capability check
    ↓
Re-subscribe to URIs still needing tracking
    ↓
Re-read current data via resources/read
    ↓
Restore UI / ChatClient context
~~~

If the SDK/transport supports resuming events via `Last-Event-ID` and the server implements resumability, you may leverage it per the actual contract; **never assume every server has it**. Even with resumption, maintain a re-read strategy upon desynchronization.

## 8. Security and Authorization When Subscribing

Subscriptions increase the MCP Server's responsibility: it must protect not just a single read, but **every future notification emitted**.

### 8.1. Do Not Treat a URI as Proof of Read Permission

A URI such as:

~~~text
orders://tenant-b/DH-108/summary
~~~

does not grant access to a caller from tenant A. The server must parse the URI, identify the tenant, and check policies against the authenticated identity.

With HTTP, identity must come from trusted authentication mechanisms — never a `tenantId` invented by the LLM in `arguments` or an unverified custom header. With STDIO, establish the host/process trust boundary; never spoof user identities from metadata.

### 8.2. Enforce Permissions at Multiple Checkpoints

| Checkpoint | Required Check |
| --- | --- |
| `resources/list` | Advertise only resources the caller is allowed to see |
| `resources/subscribe` | Accept only URIs within the caller's read/watch permissions |
| `resources/read` | Authenticate and authorize the specific read |
| Before emitting `updated` | Do not send events to subscribers whose permissions expired or whose session is invalid |
| On unsubscribe or session close | Clean up subscriptions, memory, and associated state |

If permissions change after subscribing, the server must block subsequent leaks. The client must also handle `resources/read` authorization errors by purging or invalidating sensitive cached content per application policy.

### 8.3. Resource Bounds

To prevent subscriptions from exhausting memory or flooding notifications:

- Cap the number of watched URIs per session/caller.
- Cap URI size and validate syntax before mapping.
- Enforce allowlists for schemes, URI kinds, and tenant scopes.
- Coalesce/throttle rapid-fire change events when only the latest state matters.
- Clean up subscriptions on client unsubscribe, session expiration, or server shutdown.
- Log method names, redacted URIs, timestamps, and error codes; avoid logging tokens or resource payloads.

Never use `notifications/resources/updated` as a channel to broadcast sensitive data; it only needs to identify the changed resource per contract.

## 9. Optimizing Re-Reads and Avoiding Race Conditions

When a resource changes rapidly multiple times, the server may emit multiple notifications. A naive client calling `resources/read` for every notification would read a single URI dozens of times in a few seconds.

### 9.1. Client-Side Coalescing

One strategy:

~~~text
onResourceUpdated(uri):
    markDirty(uri)
    if not refreshInProgress(uri):
        scheduleRefresh(uri)

refresh(uri):
    do:
        clearDirty(uri)
        content = readResource(uri)
        updateCacheIfValid(content)
    while dirty(uri) and refreshAttemptsWithinLimit
~~~

This is **pseudocode**; add retry limits, backoff, and session-close checks. If a notification arrives mid-read, the dirty flag is set again so the client refreshes once more. For out-of-order responses, use reliable content versions/timestamps if exposed by the resource rather than assuming completion order reflects newer data.

### 9.2. Server Emits Notifications After Data Commits

When an order's state changes inside a transaction:

1. Commit the business transaction.
2. Emit a domain event using a durable mechanism.
3. Identify affected resource URIs.
4. Notify active valid subscriptions.
5. Clients re-read and observe the newly committed content.

If `updated` is emitted **before the transaction commits**, clients can re-read and still receive stale data. That is a common synchronization bug. In distributed systems, consider an outbox/event bus so critical events are not lost between commit and notification emission. Note that this is application architecture; MCP itself does not provide database transaction semantics.

### 9.3. Do Not Treat Notifications as a Complete History

Each notification only states that a resource changed; it does not promise monotonic sequence numbers or every intermediate version. If business requirements demand an exact change history (e.g., financial auditing), expose a dedicated history API/resource or durable event log. MCP subscriptions should be used to **trigger state refreshes**, not replace audit systems.

## 10. Error Handling and Degraded Behavior

| Scenario | Recommended Handling |
| --- | --- |
| `resources.subscribe` not advertised | Do not call subscribe; use on-demand reads or bounded polling |
| Server rejects `resources/subscribe` as unknown | Check version/capabilities; never retry infinitely |
| URI does not exist | Report clear error; refresh catalog if needed |
| URI exists but caller lacks read access | Reject per policy; do not leak sensitive content |
| Subscription accepted yet client gets no notifications | Check transport, callbacks, session, SSE buffering, and connection errors |
| Notification arrives but `resources/read` fails transiently | Retry with bounded backoff; retain dirty flag |
| Resource deleted after subscription | Update catalog/cache; clean up subscription and unreadable state |
| Session expired | Reconnect, re-negotiate capabilities, re-subscribe, and re-read |
| Duplicate events arrive | Coalesce; read current state rather than applying deltas |
| Event arrives after client unsubscribes | Ignore per current state; never use cleared cache |
| A tool or write action modifies a resource | Emit notifications only after data is committed |

JSON-RPC errors at the method/params layer differ from resource-read errors or business authorization denials. When testing, inspect the **actual response** of your chosen SDK rather than assuming all errors share a single code.

## 11. Subscription Test Matrix for Spring AI MCP

An end-to-end test suite should cover:

| Code | Condition | Expected Result |
| --- | --- | --- |
| C1 | Server advertises `subscribe: true`, valid URI | Client subscribes successfully |
| C2 | Server omits `subscribe` | Client does not invoke unsupported method |
| C3 | Server advertises `listChanged: true` without `subscribe` | Client handles catalog changes only; does not auto-subscribe to content |
| C4 | Subscribe then call `resources/read` | Receives initial data |
| C5 | Subscribed resource changes content | Receives `updated(uri)`, then reads new content |
| C6 | Unsubscribed resource changes | Does not treat event as data for watched URI |
| C7 | New URI published | `list_changed` when supported; client re-fetches catalog |
| C8 | Client sends `resources/unsubscribe` | Server stops watching/pushing events per contract |
| C9 | Two tenants subscribe to each other's URIs | Server denies unauthorized access |
| C10 | Permissions revoked after subscribing | No data leak; subsequent reads fail |
| C11 | Connection drops while resource updates | Client reconnects, re-subscribes, re-reads, and resyncs cache |
| C12 | 10 rapid updates on one URI | Client avoids `resources/read` storm; final state is accurate |
| C13 | SSE buffered by proxy | Detects delayed events; proxy config fixed |
| C14 | Resource updated before transaction commit | Test catches stale read; emission order fixed |
| C15 | Upgrade Spring AI / MCP SDK | Real capabilities/APIs verified; tests still pass |

### 11.1. Verifying the Wire Protocol

On versions supporting `resources/subscribe`:

1. Connect the MCP Client to the MCP Server over STDIO or Streamable HTTP.
2. Send `initialize` and inspect the actual `capabilities.resources`.
3. Complete initialization and confirm subscription support.
4. Send `resources/subscribe` with a concrete URI and read via `resources/read`.
5. Mutate source data via an authorized business operation.
6. Observe the server emitting `notifications/resources/updated` with the exact URI and **no `id`**.
7. Re-call `resources/read` and confirm post-commit state is returned.
8. Send `resources/unsubscribe` and trigger further changes.
9. Repeat with missing permissions, unknown URIs, dropped connections, new sessions, and multiple concurrent clients.

Even if the SDK automates parts of this flow, inspect **actual messages and runtime behavior**; registering a Java callback alone does not prove the full transport works.

### 11.2. Distinguishing Spring AI Bugs from Protocol Bugs

If `ChatClient` still answers with old content after `updated` arrives, check in order:

- Did the MCP Client receive the notification?
- Did the handler re-call `resources/read`?
- Was the application's cache refreshed?
- Was the fresh content injected into the next model call's prompt/context?
- Is a stale context snapshot still pinned inside the conversation?

Subscriptions can work flawlessly at the MCP layer while the application still fails to feed fresh content to the model. That is a **`ChatClient` data-integration bug**, not necessarily an MCP Server bug.

## 12. Hands-On Exercise

**Scenario:** Build a Spring AI MCP Server exposing resource `orders://tenant-a/DH-108/summary`. Content includes `orderId`, `status`, and `version`. An MCP Client uses `ChatClient` to report order status and wants to detect whenever content changes.

**Tasks:**

1. Expose the resource with a stable URI and appropriate content type; implement reading current content via `resources/read`.
2. From the running server, inspect the `initialize` result and verify subscription capabilities for your actual version.
3. If supported by server/SDK, subscribe to the URI via `resources/subscribe`; otherwise use on-demand reads or bounded polling.
4. After subscribing, read the initial snapshot. Change the order status from `PROCESSING` to `SHIPPED` via business logic and commit the data.
5. Use the notification API supported by your SDK to emit `notifications/resources/updated` to subscribed, still-authorized clients; the client re-reads content.
6. Add and remove a resource in the catalog; distinguish `notifications/resources/list_changed` from `updated`.
7. Send `resources/unsubscribe` and verify the client stops processing updates for that URI.
8. Drop the connection while updates occur, then reconnect, re-subscribe, and re-read, confirming caches do not hold stale state forever.
9. Test a cross-tenant caller, permission revocation, rapid notifications, and an HTTP proxy configured with SSE buffering.
10. Feed the fresh content into the next `ChatClient` context construction; observe the model answering with updated data.

**Completion criteria:** the client only subscribes when capabilities/methods support it; when a resource changes, notifications reach the right authorized subscriber or a fallback refresh runs; unauthorized URIs/content are never leaked; post-disconnect resync works via re-reading; `ChatClient` flows never depend on stale caches.

## 13. Self-Check Questions

**Question 1.** A server advertises `resources.listChanged: true` without `resources.subscribe`. Can the client call `resources/subscribe`?  
**Answer:** It should not. `listChanged` only covers list-change notifications. Subscriptions require separate protocol-supported capability advertisement.

**Question 2.** Does receiving `notifications/resources/updated` mean you already have the full new data?  
**Answer:** No. The notification normally contains only the URI. The client must call `resources/read` to retrieve current content.

**Question 3.** Should you read first or subscribe first when building a synchronized cache?  
**Answer:** Usually subscribe successfully first and then read, minimizing the window for missed updates; you must still handle notifications arriving concurrently with the read.

**Question 4.** When a new resource appears, which notification applies?  
**Answer:** `notifications/resources/list_changed` if the server advertises `listChanged` and the version supports it; the client can then re-call `resources/list`.

**Question 5.** Is a syntactically valid URI automatically subscribable?  
**Answer:** No. The server must check permissions and whether that specific resource supports tracking.

**Question 6.** Why must a client re-read upon reconnecting even if it had subscribed earlier?  
**Answer:** Notifications sent during disconnection may be lost unless resumption is implemented and used properly. Re-reading synchronizes current state.

**Question 7.** Does Spring AI `ChatClient` automatically change its answer when the MCP Client receives `updated`?  
**Answer:** Not by default. The application must update its data/cache and inject the fresh version into the next model call's context.

**Question 8.** Why should the server emit notifications after transaction commit?  
**Answer:** So when the client re-reads, it sees the persisted data. Emitting pre-commit causes clients to refresh and still read stale state.

## Key Takeaways

**MCP Resource tracking is a capability- and protocol-version-dependent feature.** When supported by the server, clients can call `resources/subscribe` for a concrete URI, receive `notifications/resources/updated`, re-read content via `resources/read`, and finish with `resources/unsubscribe`. `resources.listChanged` is a separate capability for resource list changes. With Spring AI MCP, verify actual SDK/transport APIs, enforce permissions at every stage, handle disconnects, and update caches consumed by `ChatClient`. Subscriptions help detect changes, but **never replace authorization testing, recovery mechanisms, and reading current state**.
