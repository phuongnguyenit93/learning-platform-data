# Filtering Permissions Before and After Tool Search

With a catalog of dozens or hundreds of tools, Spring AI can use `ToolSearchToolCallingAdvisor` to inject only relevant tools into the prompt when the model needs them. However, **tool search is a discovery mechanism, not an authorization mechanism**. A tool appearing in search results does not mean the current user is permitted to invoke it.

To protect a large catalog, the application must filter at multiple boundaries:

1. **Before indexing:** place only tools that the current principal is allowed to discover into the session index.
2. **After searching:** re-check every result against current permissions before returning tool definitions to the model.
3. **Before executing:** re-verify permissions on the specific tool and resource directly inside the callback/service.

These three steps address three distinct risks: leaking tool names/descriptions, returning stale search results or ones inconsistent with current permissions, and the model invoking an action that the principal is not authorized to perform.

## 1. Tool Search Is Not an Access-Control List

`ToolSearchToolCallingAdvisor` performs progressive tool disclosure:

1. Reads tool callbacks registered on the request.
2. Indexes tool names and descriptions per session.
3. Initially sends only the `toolSearchTool` definition to the model.
4. The model searches capabilities using a natural-language query.
5. The advisor adds discovered tools into the subsequent request.
6. The model calls a tool and `ToolCallingManager` executes the callback.

The index may use regex, Lucene, or vector search by default. These strategies optimize finding relevant tools. They have no awareness of what permissions a principal holds, which tenant is active, or whether a permission was just revoked.

| Mechanism | Question it answers | What it does not guarantee |
| --- | --- | --- |
| Regex/Lucene/Vector `ToolIndex` | Which tools are closest to the query? | Whether the user is allowed to view or invoke the tool |
| `maxResults` / relevance threshold | How many matching results should return? | Whether results are valid under policy |
| `categoryFilter` | Which category hint should narrow the search? | Whether that category is permitted for the principal |
| Tool definition / schema | Which arguments must the model provide? | Whether the arguments are allowed by business rules |
| Authorization policy | May the principal perform this action on this resource? | Does not replace capability search |

Never use relevance scores, hard-to-guess tool names, or model-suggested categories as authorization checks.

## 2. Three Permissions to Distinguish

Do not collapse every decision into a single allow/deny flag:

| Permission | Question | Example |
| --- | --- | --- |
| Discover | Is the user allowed to know this tool/capability exists? | Support staff may see the order-lookup tool |
| Execute | Is the user allowed to invoke this tool? | Only managers may invoke the refund tool |
| Resource access | Is the user allowed to act on this specific resource? | Staff may view only orders belonging to their own tenant |

A tool may be discoverable while execution is restricted to specific roles. Even when execution is allowed, the service must still verify permissions on the specific `orderId`, `customerId`, `tenantId`, or target resource.

Tool definitions themselves can disclose internal capabilities. Names like `export_all_customers` or descriptions of administrative workflows should never appear in prompts for users who are not permitted to know about those capabilities.

## 3. Filtering Before Indexing

Spring AI calls `ToolCallingManager.resolveToolDefinitions(...)` to extract tool definitions from the request and insert them into `ToolIndex`. The index is created per session and can persist across multiple turns.

Therefore, the callback set must be bounded before passing it into `ChatClient` or `ToolSearchToolCallingAdvisor`. For example, build the list for the authenticated principal:

~~~java
public ToolCallback[] toolsFor(AuthenticatedPrincipal principal) {
    return toolRegistry.allCallbacks().stream()
        .filter(callback -> accessPolicy.canDiscover(
            principal, callback.getToolDefinition().name()))
        .map(this::wrapWithExecutionAuthorization)
        .toArray(ToolCallback[]::new);
}
~~~

Initialize the advisor and `ChatClient` once with the wrapped `ToolIndex`:

~~~java
ToolSearchToolCallingAdvisor toolSearchAdvisor =
    ToolSearchToolCallingAdvisor.builder()
        .toolIndex(authorizingToolIndex)
        .sessionIdKeyName("toolAccessSessionId")
        .referenceToolNameAccumulation(false)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(toolSearchAdvisor)
    .build();
~~~

On each request, resolve callbacks for the current principal before sending:

~~~java
ToolCallback[] permittedTools = toolAccessService.toolsFor(principal);

String answer = chatClient.prompt()
    .user(question)
    .tools(permittedTools)
    .advisors(a -> a.param("toolAccessSessionId", serverIssuedToolSessionId))
    .call()
    .content();
~~~

The key `toolAccessSessionId` is configured consistently across `sessionIdKeyName(...)` and the advisor context. Its value must be generated or resolved server-side after verifying conversation ownership.

If you use `defaultTools(...)` to register the entire catalog, the advisor will index that entire catalog. Never place sensitive tools into a shared default set and expect search to hide them automatically. Use a per-request filtered provider or callback set; keep only tools genuinely allowed for every request in the default set.

### Snapshotting Permissions When Creating the Index

The application should construct an access scope for the session index containing:

- Authenticated principal ID.
- Verified tenant ID.
- Required role/authority list or policy scope.
- Permission version or policy version.
- Ownership-verified conversation/session ID.

Create an opaque server-side session key, such as a hash of conversation ID, principal ID, tenant ID, and policy version. Never use a client-supplied string as a session ID without verifying ownership.

If two users in the same tenant have different roles, do not share a tool index solely because they share a tenant.

## 4. Filtering When Writing into ToolIndex

You can wrap an existing `ToolIndex` so only discoverable tools are indexed. The `ToolIndex` interface has four operations: `indexTool`, `indexTools`, `search`, and `clearIndex`.

The example below illustrates filtering when writing to the index:

~~~java
public final class AuthorizingToolIndex implements ToolIndex {

    private final ToolIndex delegate;
    private final ToolAccessPolicy accessPolicy;
    private final ToolSessionScopeResolver scopeResolver;

    public AuthorizingToolIndex(
            ToolIndex delegate,
            ToolAccessPolicy accessPolicy,
            ToolSessionScopeResolver scopeResolver) {
        this.delegate = delegate;
        this.accessPolicy = accessPolicy;
        this.scopeResolver = scopeResolver;
    }

    @Override
    public void indexTool(String sessionId, ToolReference reference) {
        var scope = scopeResolver.requireScope(sessionId);
        if (accessPolicy.canDiscover(scope, reference.toolName())) {
            delegate.indexTool(sessionId, reference);
        }
    }

    @Override
    public void indexTools(
            String sessionId,
            List<ToolReference> references) {
        var scope = scopeResolver.requireScope(sessionId);
        var permitted = references.stream()
            .filter(ref -> accessPolicy.canDiscover(scope, ref.toolName()))
            .toList();
        delegate.indexTools(sessionId, permitted);
    }

    @Override
    public ToolSearchResponse search(ToolSearchRequest request) {
        return delegate.search(request);
    }

    @Override
    public void clearIndex(String sessionId) {
        delegate.clearIndex(sessionId);
    }
}
~~~

`ToolSessionScopeResolver` and `ToolAccessPolicy` are application components. The resolver must look up the scope from server-side storage; never derive scope from a model-submitted session ID or `categoryFilter`.

The wrapper snippet above illustrates index-write filtering; in a complete class, replace the direct-delegating `search` body with the re-check step shown in the next section.

Filtering prior to indexing keeps forbidden tool names and descriptions out of the session index. However, filtering here alone is insufficient because permissions can change after indexing.

## 5. Re-Filtering After Search

An index built at login time may still exist when:

- A user has a role revoked.
- A user switches tenants.
- An administrator disables a tool or revokes group permissions.
- Access rights to a specific resource change.
- A tool is replaced or retired.

Accordingly, right after the delegate search returns results, re-check each `ToolReference` against current permissions before returning to `toolSearchTool`:

~~~java
@Override
public ToolSearchResponse search(ToolSearchRequest request) {
    ToolSearchResponse found = delegate.search(request);
    var currentScope = scopeResolver.requireCurrentScope(request.sessionId());

    List<ToolReference> permitted = found.toolReferences().stream()
        .filter(ref -> accessPolicy.canDiscoverNow(
            currentScope, ref.toolName()))
        .toList();

    // Do not retain totalMatches or metadata that could reveal how many tools were filtered out.
    return new ToolSearchResponse(permitted, permitted.size(), null);
}
~~~

Results contain only tools permitted for discovery at search time. Do not return the original total count or search metadata if those values could reveal the existence of restricted tools.

`categoryFilter` is a search-narrowing hint; it comes from the request/model and is not an authorization rule. Policy must run independently of query, category, or relevance score.

### Why Filter Both Before and After?

| Filtering only where? | Remaining risk |
| --- | --- |
| Only before indexing | Permissions may be revoked while the index remains cached; stale results could still return |
| Only after search | Forbidden tools remain in the index, increasing metadata leakage risk via logs, debug output, or other access paths |
| Only at callback | The model can see tool names/descriptions the user is not allowed to know about |
| Before index + after search + before execute | Controls discovery, results, and actions at every boundary |

## 6. Be Careful with Session Indexes and Caching

`ToolSearchToolCallingAdvisor` indexes tools per session. The advisor skips re-indexing if the tool set’s fingerprint has not changed. The default fingerprint is computed from tool names and descriptions; it does not represent user roles or permissions.

Do three things when permissions change:

1. **Session ID encodes permission scope:** use distinct server-side keys for different principal/tenant/policy versions.
2. **Evict on policy change:** call `advisor.evictSession(sessionId)` or switch to a new session key to force re-indexing.
3. **Re-check on every search and execution:** never treat a cached index as proof that permissions still hold.

Never share a session ID across all users. Never use a bare tenant ID if users within the same tenant hold different roles.

### Tool References Accumulated Across Turns

`referenceToolNameAccumulation` defaults to `true`. When enabled, tools found in earlier search turns can continue appearing in subsequent requests. If permissions change, a previously discovered tool may linger in history and be picked again.

For catalogs with per-user changing permissions, consider:

~~~java
ToolSearchToolCallingAdvisor advisor =
    ToolSearchToolCallingAdvisor.builder()
        .toolIndex(authorizingToolIndex)
        .referenceToolNameAccumulation(false)
        .sessionIdKeyName("toolAccessSessionId")
        .build();
~~~

Disabling accumulation prevents reusing stale search results across multiple search turns; parallel search calls within the latest turn are still preserved. It does not replace callback-level authorization. If permissions are revoked between two iterations of the same turn, the execution layer must still reject the callback.

## 7. Filtering Right Before Callback Execution

In Spring AI, `ToolSearchToolCallingAdvisor.prepareIteration` reads tool names from search results already in the conversation and selects matching callbacks from the map resolved for the request. That ensures only discovered tools enter the next model round.

However, callbacks may have been cached since the start of the request while user or resource permissions changed. Wrap callbacks or enforce authorization in the service to re-verify immediately before the delegate runs:

~~~java
public final class AuthorizingToolCallback implements ToolCallback {

    private final ToolCallback delegate;
    private final CurrentPrincipal currentPrincipal;
    private final ToolAccessPolicy accessPolicy;
    private final ToolArgumentParser argumentParser;

    public AuthorizingToolCallback(
            ToolCallback delegate,
            CurrentPrincipal currentPrincipal,
            ToolAccessPolicy accessPolicy,
            ToolArgumentParser argumentParser) {
        this.delegate = delegate;
        this.currentPrincipal = currentPrincipal;
        this.accessPolicy = accessPolicy;
        this.argumentParser = argumentParser;
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return delegate.getToolDefinition();
    }

    @Override
    public ToolMetadata getToolMetadata() {
        return delegate.getToolMetadata();
    }

    @Override
    public String call(String toolInput) {
        var principal = currentPrincipal.requireAuthenticated();
        var arguments = argumentParser.parse(
            delegate.getToolDefinition(), toolInput);
        accessPolicy.requireCanExecute(
            principal, delegate.getToolDefinition().name(), arguments);
        return delegate.call(toolInput);
    }

    @Override
    public String call(String toolInput, ToolContext context) {
        var principal = currentPrincipal.requireAuthenticated();
        var arguments = argumentParser.parse(
            delegate.getToolDefinition(), toolInput);
        accessPolicy.requireCanExecute(
            principal, delegate.getToolDefinition().name(), arguments);
        return delegate.call(toolInput, context);
    }
}
~~~

This is an illustrative decorator; parser and policy are application components. The decorator must preserve `ToolDefinition`/`ToolMetadata` and forward both `call` overloads so `ToolContext` is never lost.

With streaming or callbacks running on a different scheduler, do not assume a `ThreadLocal` security context is still present. Propagate security context through your application’s mechanism or bind a verified principal reference to the request’s `ToolContext`; the service must still verify resource-level permissions before performing side effects.

The authorization service must verify:

- Does the current principal hold authority for this operation type?
- Does the tenant in context belong to the principal?
- Does the resource named in arguments belong to that tenant?
- Does the resource’s state permit the action?
- Is the permission still valid at execution time?

Never skip this check just because the model saw the tool definition or search returned the tool name.

## 8. Combining with ToolContext

`ToolContext` can pass `tenantId`, `userId`, or request scope invisibly to the model. Construct the context from the verified security context:

~~~java
Map<String, Object> trustedContext = Map.of(
    "tenantId", authenticatedTenant.id(),
    "principalId", authenticatedPrincipal.id(),
    "authorizationVersion", permissionSnapshot.version()
);

chatClient.prompt()
    .user(question)
    .tools(permittedCallbacks)
    .toolContext(trustedContext)
    .call()
    .content();
~~~

Never put a model-supplied tenant ID, principal ID, or role into `ToolContext`. Nor does `ToolContext` grant permissions automatically; callbacks and services must still verify identity and resource authorization.

## 9. Filtering Tools from MCP Servers

An MCP client can connect to multiple servers and turn remote tools into `ToolCallback` instances. Never automatically expose every tool from every server into every request’s catalog.

### Legacy MCP: McpToolFilter

Spring AI supports an `McpToolFilter` bean to filter discovered tools by connection info and tool attributes:

~~~java
@Bean
McpToolFilter mcpToolFilter() {
    return (connectionInfo, tool) ->
        trustedMcpServers.contains(
            connectionInfo.initializeResult().serverInfo().name())
            && approvedRemoteToolNames.contains(tool.name());
}
~~~

`McpToolFilter` filters at the MCP client’s discovery boundary. It works well for excluding untrusted servers or disallowed tools from entering the catalog. Because it receives connection info and tool metadata—not per-request principals—do not use it as per-user authorization if the client/connection is shared.

### Modern MCP: McpModernToolFilter

For modern Streamable HTTP connections, use `McpModernToolFilter`:

~~~java
@Bean
McpModernToolFilter modernToolFilter() {
    return (connection, tool) ->
        !(connection.name().equals("tickets")
            && tool.name().startsWith("admin_"));
}
~~~

`McpToolFilter` applies to the legacy protocol; `McpModernToolFilter` applies to modern connections. If your application uses both, configure the matching filter for each.

If the application context defines an `McpToolFilter` and configures a modern connection without an `McpModernToolFilter`, Spring AI fails startup rather than silently ignoring the filter. Register only one bean of each filter type; combine multiple rules inside a single implementation.

### MCP Client Identity Must Also Be Properly Scoped

Auto-configured legacy MCP clients are singletons and share an MCP protocol session. Filtering the tool list at initialization under the first user’s identity does not produce distinct lists for subsequent users. The MCP server must still authorize every tool call using the caller’s credentials.

With shared legacy clients, if the server needs to know the end user, the application must pass verified identity through a protected per-call metadata channel or manage separate clients/sessions per caller. Never infer the end user from the MCP connection’s `clientInfo`; that identifies the MCP client application, not the chatting principal.

With modern connections:

- `client-scope=PER_REQUEST` creates a client per tool-resolution pass; this is the default.
- `client-scope=CUSTOM` lets the application select clients by user/tenant.
- `client-scope=SHARED` is appropriate only when every request shares the same identity.
- `McpClientCustomizer` can supply transport context; `McpHttpRequestCustomizer` translates identity into HTTP headers.

Never share a single client for an MCP server whose tool list or outputs vary by caller. When the server requires per-user authorization, forward the right caller’s credentials and let the server authorize every request.

When a modern MCP server returns user-specific tool lists, the server must mark the listing as private rather than public. Public listings can be reused across requests; private listings are not retained under `PER_REQUEST` scope. If you need per-user listing caching, use `CUSTOM` scope with per-caller clients and manage TTL/eviction. Even after proper listing filtering, the MCP server must still authorize every tool call because permissions can change after the listing was created.

For modern connections using an ASYNC client, use `AsyncModernMcpTransportContextProvider` to provide caller identity during tool resolution; if using `client-scope=CUSTOM`, also configure `AsyncModernMcpClientScope` to pick a client per caller. The provider is invoked on the tool-resolution thread and its context is bound to the callback, so callbacks executing later on a Reactor scheduler keep the right caller. Never read a thread-bound security context during callback execution unless identity was propagated. Under `PER_REQUEST`, both listing and tool callbacks share the same caller context. Never re-expose modern callbacks resolved under a service account from another MCP server if per-user identity must be preserved.

## 10. Do Not Leak Permissions via MCP Metadata

`ToolContextToMcpMetaConverter.defaultConverter()` strips the MCP exchange key and null values, yet forwards other context entries. If `ToolContext` holds access tokens, secrets, the full principal, or internal data, they could be sent to the MCP server as metadata.

Use an allowlist converter:

~~~java
@Bean
ToolContextToMcpMetaConverter safeMetaConverter() {
    return context -> {
        if (context == null || context.getContext() == null) {
            return Map.of();
        }

        Object tenantRef = context.getContext().get("tenantRef");
        if (tenantRef == null) {
            return Map.of();
        }

        return Map.of("tenantRef", tenantRef);
    };
}
~~~

Send only metadata the MCP server genuinely needs for execution and can protect. Never forward raw access tokens or the entire `ToolContext` to a remote server without an explicit credential design.

## 11. Common Security Mistakes

| Symptom | Root cause | Fix |
| --- | --- | --- |
| Model discovers admin tools | Index contains the entire catalog | Filter callbacks before indexing |
| Revoked tool still appears | Stale session index or tool-name accumulation | Evict/re-index, disable accumulation where appropriate, and re-filter after search |
| Unauthorized tool still executes | Permissions checked only at discovery | Re-authorize in callback/service before execution |
| Another user sees discovered tools | Shared session ID/index | Key sessions by principal, tenant, and policy version |
| `categoryFilter` treated as authorization | Trusting model-chosen categories | Use categories only for relevance narrowing; run authorization separately |
| Sensitive MCP tool appears on every request | Missing MCP tool filter | Configure `McpToolFilter`/`McpModernToolFilter` and per-request providers |
| MCP server uses first caller’s identity | Shared legacy client/session | Authorize every call on the server or isolate clients/sessions per caller |
| Secrets sent to MCP server | Default `ToolContext` metadata converter forwards too many entries | Use an allowlist `ToolContextToMcpMetaConverter` |
| Model calls a tool absent from search results | Executable tool set is wider than discoverable set | Pass only permitted callbacks and check name/permissions at execution gate |

## 12. Permission Test Matrix

Test discovery, search, and execution independently:

| Case | What to verify |
| --- | --- |
| Principal A has read access, no write access | Index contains only read tools; write tools never appear |
| Principal B has admin access | Only B’s session indexes admin tools |
| Two principals in same tenant, different roles | Never share session indexes or search results |
| Permissions revoked after indexing | Subsequent search does not return old tools |
| Permissions revoked after search, before execute | Callback/service rejects execution |
| Model guesses a tool name directly | No callback exposed or execution policy rejects it |
| `categoryFilter` requests a forbidden category | Cannot bypass policy |
| `referenceToolNameAccumulation` enabled | Verify previously discovered tools cannot bypass policy changes |
| `referenceToolNameAccumulation` disabled | Only results from the latest search turn are considered |
| Legacy MCP filter | Tools from untrusted servers excluded from provider |
| Modern MCP filter | Admin tools excluded per connection policy |
| Multi-user shared MCP client | First caller’s tool list never becomes everyone’s permissions |
| `ToolContext` forwarded to MCP | Only allowlisted metadata is transmitted |
| Session eviction | Old index cleared on logout or permission version change |

Mock `ToolIndex` to return a forbidden tool, mock `ToolCallback` to count invocations, and assert the callback is never executed. For MCP tests, use a fake server returning identity-dependent tool lists and verify each caller’s credentials are sent properly.

## Hands-On Lab

A customer support system has a catalog containing:

- `lookup_order`: look up an order.
- `update_shipping_address`: update shipping address.
- `issue_refund`: issue a refund.
- `export_customer_data`: export customer data.
- `manage_user_roles`: modify user roles.

Design the following:

1. Support staff can discover only `lookup_order` and `update_shipping_address`.
2. Managers can discover `issue_refund` but can execute it only within spending limits and after confirmation.
3. Only the security team can discover and execute `manage_user_roles`.
4. `export_customer_data` appears only in separately authorized workflows.
5. Filter the callback set before indexing.
6. Build an `AuthorizingToolIndex` filtering both at index time and after search.
7. Bind the session index to principal, tenant, and policy version; evict on permission changes.
8. Wrap callbacks to re-authorize immediately before execution.
9. If using MCP, filter tools per server/connection and propagate the right caller identity; do not forward secrets via the default metadata converter.
10. Write a test for permissions revoked between discovery and execution.

Afterward, explain why tool search relevance is not authorization, why post-search filtering is necessary, and why callbacks must still perform a final permission check.

## Key Takeaways

In a large tool catalog, permissions must be checked before indexing, after searching, and right before execution. Before indexing, supply only callbacks the principal may discover. After searching, re-filter `ToolReference` results using current policy without trusting stale indexes or categories. Before executing, verify current principal, tenant, resource, and permissions inside the callback/service. With `ToolSearchToolCallingAdvisor`, session indexes and tool-name accumulation can retain stale entries; isolate sessions by permission scope, evict on policy changes, and consider disabling accumulation. For MCP, filter tools at discovery, scope client identities properly, and forward only allowlisted metadata.

## References

- [Spring AI 2.1.0 — Tool Search Tool](https://docs.spring.io/spring-ai/reference/api/tools/tool-search-tool.html)
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — MCP Client Boot Starter: Tool Filtering and Identity](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html)
- [Spring AI 2.1.0 — MCP Tool Callbacks](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-tool-callbacks.html)
- [ToolSearchToolCallingAdvisor API — Spring AI 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/toolsearch/ToolSearchToolCallingAdvisor.html)
- [ToolIndex API — Spring AI 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/toolsearch/ToolIndex.html)
- [ToolSearchRequest API — Spring AI 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/toolsearch/ToolSearchRequest.html)
- [ToolSearchResponse API — Spring AI 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/toolsearch/ToolSearchResponse.html)
