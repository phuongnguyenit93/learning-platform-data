# Roles of AG-UI, ACP, and the Jaeger Gateway

Jaeger v2 connects the user interface, an operator-selected AI agent, and trace-query tools using three protocols with distinct roles. **AG-UI** carries chat turns and streaming events between the frontend and Jaeger. **ACP (Agent Client Protocol)** connects Jaeger's gateway to the external agent. **MCP (Model Context Protocol)** provides tools for the agent to search and analyze telemetry. The gateway resides in the `jaeger_query` extension, orchestrating these protocols and forwarding UI actions back to the browser.

The three protocols do not replace one another. AG-UI is not a trace-query protocol; ACP is not a telemetry tool registry; MCP is not a chat-streaming protocol for the UI. Once these boundaries are clear, you can integrate the Jaeger UI or another AG-UI client with your organization's agent while still leveraging Jaeger's trace tools.

In Jaeger 2.23, AI endpoints are served on the query HTTP listener and are disabled unless the `ai` block is configured. Jaeger provides the gateway and MCP tools, but does not bundle an agent, choose a model provider, or hold model provider API keys. Operators run the agent themselves, configure the model/tool calling, and point Jaeger to that agent.

## 1. The Big Picture

There are three primary communication layers:

| Layer | Protocol | Sender → Receiver | Responsibility |
| --- | --- | --- | --- |
| Interface | AG-UI | Jaeger UI or AG-UI client → AI gateway in `jaeger_query` | Send chat turns, receive streamed text/tool-call events |
| Agent | ACP | AI gateway → operator-run agent | Initialize sessions, send prompts, and receive progress/results from the agent |
| Tools | MCP | Agent → MCP endpoint served by Jaeger | Invoke tools to search traces, inspect trace structure, critical path, and span details |

Diagram:

~~~mermaid
flowchart LR
    U[Jaeger UI or AG-UI client]
    G[Jaeger AI gateway<br/>jaeger_query]
    A[ACP agent<br/>run by operator]
    M[Jaeger MCP tools]
    Q[Jaeger Query service]
    S[(Trace storage)]

    U -->|AG-UI request / SSE events| G
    G <-->|ACP over WebSocket| A
    A -->|MCP tool calls| M
    M --> Q
    Q --> S
    G -->|UI tool event| U
~~~

The Jaeger UI is an AG-UI client. Another frontend can also send AG-UI requests directly to the gateway without using the Jaeger UI. The agent can call MCP tools to read telemetry while also requesting UI actions such as opening a trace or highlighting a span; the gateway converts UI actions into events for the browser to execute.

## 2. AG-UI: Communication Between the UI and Gateway

AG-UI (Agent-User Interaction Protocol) defines how a frontend interacts with an agent backend in an event-driven model. In Jaeger's integration, AG-UI sits on the UI side:

- The frontend sends a chat turn to `POST /api/ai/chat`.
- The request carries conversation content and the UI tools the frontend can execute during that turn.
- The gateway returns a stream of server-sent events (SSE).
- The frontend displays response content, progress, and tool-call events as they arrive.
- When the agent proposes a UI action, the browser receives the event and executes the corresponding action.

The Jaeger UI includes an "Ask Jaeger" chat box. Users can ask, for example: "Which traces have errors in the checkout service?" or "Which span contributes most to the critical path?". The UI sends the question over AG-UI; the gateway handles connecting to the agent and streaming results back.

An AG-UI response may include events such as:

~~~text
RUN_STARTED
TEXT_MESSAGE_START
TEXT_MESSAGE_CONTENT
TOOL_CALL_START / TOOL_CALL_ARGS / TOOL_CALL_END
TEXT_MESSAGE_END
RUN_FINISHED
~~~

Exact event names and detailed ordering follow the AG-UI version supported by the endpoint. Frontends should use a compatible AG-UI client/SDK rather than assuming all versions share identical event schemas.

### 2.1. AG-UI Does Not Query Storage Directly

The frontend does not need to know about Elasticsearch, OpenSearch, Cassandra, or trace storage schemas. It sends natural language requests and receives events. The agent uses MCP tools; those tools call Jaeger's Query service. This layering keeps the UI decoupled from storage backends and allows swapping agents without rewriting the frontend.

### 2.2. UI Actions Execute in the Browser

A UI tool call does not return UI data to the agent. The gateway acknowledges receipt of the request and emits an event for the browser to execute the action, such as opening a trace or highlighting a span. Because the browser holds actual UI state, only it can act on the active tab, route, and selection.

Consequently, the agent can ask to "open the trace just found", but cannot directly manipulate the DOM or read arbitrary browser state. If the frontend does not expose a given UI tool, the agent cannot assume that action exists.

## 3. ACP: Communication Between the Gateway and External Agent

ACP (Agent Client Protocol) connects Jaeger's gateway to the operator-chosen agent. In the Jaeger 2.23 integration, the agent serves ACP over WebSocket; the gateway opens a connection to `agent_url`, initializes a session, and sends the prompt.

The agent can be any ACP-compliant agent runtime with its own model provider. Jaeger does not need to know which model the agent uses; it only needs to communicate per the ACP contract and supply the MCP tools address for the agent to invoke.

Role of ACP in the flow:

1. Gateway opens a WebSocket to the ACP agent.
2. Gateway sends an `initialize` request to check agent capabilities and health.
3. For a chat turn, gateway creates a new session and sends the prompt.
4. Agent reports progress, content, and tool calls via ACP notifications.
5. Gateway translates progress into AG-UI events for the frontend.

Each chat turn is handled as a separate agent session under the integration contract. This isolates per-turn state and lets the gateway provide the list of UI tools matching the page the user currently has open.

### 3.1. The Agent Must Satisfy the Connection Contract

An ACP agent used with the gateway must:

- Serve ACP JSON-RPC over WebSocket at the configured URL.
- Accept authentication headers sent by Jaeger when opening the connection.
- Respond to `initialize` on a new connection so the health probe determines the agent is ready.
- Advertise MCP-over-HTTP capability, which the gateway needs to expose the session tool endpoint.
- Support sessions and prompts under a compatible ACP version.
- Call the MCP endpoint advertised for the current turn, never reusing URL/session-scoped tools from a previous turn.

The agent also requires a model provider and model supporting tool calling. If the model only generates text without calling tools, the agent may answer from prior knowledge without querying traces. In that case, answers may fail to reflect data stored in Jaeger.

### 3.2. Health Probes and UI State

The gateway periodically sends ACP `initialize` to probe the agent. If the probe succeeds, the backend advertises the AI capability to the Jaeger UI and the "Ask Jaeger" box appears. If the agent does not respond, the UI may hide the chat box as if the assistant were not enabled.

When the chat box disappears, check health probe status and `jaeger-query` logs rather than checking only JavaScript or frontend configuration. Probe interval and timeout can be tuned using configuration fields under `jaeger_query.ai`.

## 4. MCP: Telemetry Query Tools for the Agent

MCP (Model Context Protocol) provides a structured interface for the agent to discover and invoke tools. Jaeger serves telemetry tools via `jaeger_query`, sharing the same Query service as the UI and query API.

MCP tools are organized so the agent investigates progressively, avoiding loading an entire trace into the model context upfront:

| Group | Returned Data | Purpose |
| --- | --- | --- |
| Discovery | List of services/span names, trace summaries, service dependencies | Find candidates worth investigating |
| Structure | Trace structure, span ancestry, critical path, and self time | Understand relationships and locate suspect regions |
| Detail | Attributes, events, links, and full data for selected spans | Inspect cause within specific spans |
| Skills | Markdown playbooks via `read_skill` | Guide the agent to follow standardized analysis workflows |

A single trace can contain thousands of spans. Sending the entire payload to the model upfront consumes the context window and obscures key signals. Progressive disclosure lets the agent search traces first, read structure next, and fetch details only for suspect spans.

Exact tool names and JSON schemas are published by the `tools/list` endpoint. Agent clients should treat this catalog as the authoritative source rather than hard-coding a catalog that may change across Jaeger releases.

### 4.1. Shared MCP Endpoint

The shared MCP endpoint is served on the query HTTP listener, defaulting to port `16686`, at:

~~~text
<base_path>/api/ai/mcp/
~~~

The endpoint uses Streamable HTTP. A standalone MCP client such as an IDE or coding agent can connect directly to search traces without opening the chat panel or running an ACP agent.

The `mcp` block in `jaeger_query.ai` enables this endpoint. You can use MCP alone without enabling the AI Assistant by setting `agent_url` to an empty string. Exact configuration should be verified against the running Jaeger release.

### 4.2. Per-Turn MCP Endpoint

In the AI Assistant flow, the gateway exposes a dedicated MCP endpoint for the current turn:

~~~text
/api/ai/mcp/<turn-id>/
~~~

This endpoint provides Jaeger's telemetry tools along with the UI tools sent by the frontend for that turn. The agent calls this endpoint while processing the prompt; the UI tool list may differ on the next turn.

Distinguish the shared MCP endpoint from the per-turn endpoint. The shared endpoint is meant for external MCP clients. The per-turn endpoint is part of a chat session, bound to the gateway streaming that turn, and has distinct routing rules when Jaeger Query runs multiple replicas.

With multiple Query replicas, the per-turn endpoint holds in-memory state on the process handling the chat. `mcp.base_url` and the load balancer must ensure the agent routes back to the exact process owning the turn, or route by turn ID. Do not apply these rules mechanically to the shared MCP endpoint.

## 5. What Does the Jaeger Gateway Do?

The gateway in `jaeger_query` is the orchestration layer across AG-UI, ACP, and MCP. It is not a model, does not infer root causes itself, and does not replace storage. Its core responsibilities are:

1. Receive AG-UI chat requests from the frontend.
2. Establish an ACP connection to the configured agent.
3. Create a session and publish a per-turn MCP endpoint.
4. Give the agent access to Jaeger telemetry tools.
5. Receive progress, messages, and tool-call updates from the agent.
6. Translate those updates into AG-UI SSE events.
7. Forward UI tool calls back to the browser for execution.
8. Monitor agent health and advertise assistant capability to the UI.

The gateway also decouples the agent runtime from Jaeger. Operators can swap agents or model providers as long as the new agent satisfies the ACP contract and can reach the MCP endpoint. The frontend does not need custom integrations per model provider.

~~~mermaid
sequenceDiagram
    participant B as Browser / AG-UI client
    participant G as Jaeger AI gateway
    participant A as ACP agent
    participant M as Jaeger MCP
    participant Q as Query service
    participant S as Storage

    B->>G: POST /api/ai/chat
    G->>A: WebSocket ACP initialize / session
    G->>A: session prompt
    A->>M: MCP tools/list
    M-->>A: Telemetry tools + turn UI tools
    A->>M: search_traces / get_trace_topology
    M->>Q: Query request
    Q->>S: Read traces
    S-->>Q: Trace data
    Q-->>M: Query result
    M-->>A: Tool result
    A-->>G: ACP progress / message
    G-->>B: AG-UI SSE events
    A->>M: UI tool call
    M-->>G: Acknowledgement
    G-->>B: UI tool event
    B->>B: Open trace or highlight span
~~~

The gateway should not be viewed as a plain HTTP proxy. It translates event models, manages per-turn sessions, and coordinates tool calls between the agent and the browser.

## 6. Configuring AG-UI, ACP, and MCP in Jaeger

The AI block sits inside the `jaeger_query` extension. The example below illustrates configuring the agent WebSocket, outbound authentication headers, and MCP endpoint:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ws://jaeger-agent.observability.svc:17000/acp
      agent_headers:
        Authorization: "Bearer ${env:MY_AGENT_TOKEN}"
      mcp:
        base_url: http://jaeger-query.observability.svc:16686

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

This is a conceptual configuration. Integrate it into your actual Jaeger v2 config and verify exact schemas/components for the running image.

### 6.1. `agent_url`

`agent_url` is the WebSocket URL Jaeger uses to connect to the ACP agent. Path and port must match the endpoint the agent actually serves. Do not check only the hostname; a wrong path can return `404` even when host and port are reachable.

In Jaeger 2.23, the default address is `ws://localhost:16688`. If the agent runs in another container or Pod, `localhost` typically points to the Jaeger container itself, so replace it with a DNS/service name reachable from the Query Pod.

### 6.2. `agent_headers`

`agent_headers` are headers Jaeger sends when opening a WebSocket connection to the agent. Use them to authenticate Jaeger to the agent if the agent requires a token or secret.

This authenticates the **Jaeger → agent** connection. It does not automatically protect **MCP client/agent → Jaeger** requests. Never place secrets directly inside committed config files; use environment variables or a secret manager and protect logs/config dumps.

### 6.3. `mcp: {}` and `mcp.base_url`

The `mcp: {}` block enables Jaeger telemetry tools for the agent. If the agent runs on another machine, in a different container/network namespace, or if the Jaeger query listener uses TLS/a proxy, set `mcp.base_url` to the scheme and authority the agent can reach. Jaeger automatically appends `base_path` and the MCP path; do not add `/api/ai/mcp/` to `base_url`.

If you only need the MCP server for standalone clients without the assistant, set `agent_url: ""` alongside `mcp: {}`. This avoids assistant health probes targeting the default agent address.

### 6.4. Other Configuration Constraints

- `health_check_interval` and `health_check_timeout` control ACP probe frequency and wait time.
- `max_request_body_size` caps chat request size.
- `mcp.skills_dir` specifies the directory holding custom skills when configured.
- `mcp.streamable_http` holds MCP transport options such as JSON responses, proxy handling, and multi-replica support.
- `ai.auth` can restrict access to AI surfaces if an authenticator is loaded in `service.extensions`.

Field names and options depend on the release. Check the Jaeger configuration docs for the exact release before applying.

## 7. Processing Flow for a User Question

Suppose a user asks: "Why did this checkout request take more than two seconds?"

1. Jaeger UI sends an AG-UI request to `/api/ai/chat`.
2. Gateway receives the prompt and opens an ACP session with the agent.
3. Gateway advertises the turn's MCP endpoint, including telemetry tools and available UI tools.
4. Agent calls a discovery tool to find matching traces by service, time, and errors.
5. Agent retrieves trace structure, identifying the critical path and spans with abnormal durations.
6. Agent calls detail tools for suspect spans to read attributes, events, and errors.
7. Agent synthesizes evidence and sends progress/messages via ACP.
8. Gateway translates content into AG-UI events so the UI streams the answer.
9. If opening a trace or highlighting a span is helpful, the agent calls a UI tool; the gateway sends the event to the browser.
10. Browser executes the action, and the user continues inspecting the trace in Jaeger.

This workflow grounds answers in stored traces rather than relying solely on the model's general knowledge. Even so, the agent can still misinterpret data or miss a cause. Operators should verify cited Trace IDs, spans, timestamps, and attributes before taking action.

## 8. Skills: Guiding How the Agent Investigates Traces

Jaeger can serve skills as Markdown playbooks. The agent calls `read_skill` to read the right procedure before performing a task, such as finding error traces, locating the first span producing an error, or analyzing a critical path.

Skills can contain:

- Questions to ask when investigating a trace.
- How to filter traces by service, operation, and time range.
- How to distinguish application latency from downstream latency.
- How to interpret span events, status, and exceptions.
- How to present conclusions with Trace IDs and evidence.
- Rules against exposing sensitive data in responses.

Jaeger may include built-in skills and let operators specify a custom skills directory. A skill is guidance for the agent, not a policy engine. It does not replace authentication, authorization, query filtering, or controls on agent actions.

## 9. Securing the Gateway and Trace Data

MCP tools and the AI Assistant can read span attributes, events, and errors. Access to AI endpoints is therefore equivalent to access to trace data. Traces can contain URLs, user identifiers, exception messages, business details, or sensitive data.

Points to secure:

- The Query HTTP listener has no TLS/authenticator enabled by default; never expose it directly to the public Internet.
- Enforce TLS and authentication at a reverse proxy or query server authenticator.
- If using a proxy, block direct access to the Query listener so clients cannot bypass the proxy.
- Protect both query HTTP and query gRPC; an HTTP proxy does not automatically protect the gRPC listener.
- To restrict only AI surfaces, use `ai.auth` with a properly loaded authenticator.
- Supply credentials to MCP clients per request according to deployment policy; do not expect endpoints to emit OAuth discovery challenges.
- `agent_headers` protects the outbound connection to the agent, not inbound credentials for MCP.
- Restrict network egress and permissions of the agent runtime; the agent may possess additional tools outside Jaeger.
- Never place tokens, passwords, or personal data into prompts, baggage, or custom skills.
- Apply query interceptors or data policies so users can read only traces within their authorized scope.

In particular, per-turn MCP endpoints have different authentication and routing rules from the shared endpoint. Do not assume `ai.auth` or browser identity automatically protects all per-turn tool calls. Consult the security documentation for your running Jaeger release and test caller identity in query interceptors before enabling for multi-tenant data.

## 10. Multi-Replica Query Deployment and Routing

The Query service can run multiple replicas behind a load balancer. However, you must distinguish the two MCP endpoint types:

| Endpoint | Used By | Routing Requirement |
| --- | --- | --- |
| `/api/ai/mcp/` | Standalone MCP clients | Per transport and shared endpoint settings of the release |
| `/api/ai/mcp/<turn-id>/` | Agent during a chat turn | Must return to the Query process owning the turn or route by turn ID |

The turn-scoped endpoint is bound to the Query process holding the browser chat stream. If a load balancer sends a tool call to another replica, that replica may lack the turn's state and fail the request. `mcp.base_url`, ingress, and routing must reflect the actual topology.

With multiple replicas, test all of the following:

- A chat request lands on one replica and the ACP agent receives a reachable MCP URL.
- MCP tool calls route back to the exact turn owner.
- Browser receives a continuous SSE stream.
- Query replica restarts mid-turn are handled gracefully.
- Shared MCP clients do not inadvertently inherit turn-scoped affinity rules.

## 11. Integration Verification

Run in staging before enabling for users:

### 11.1. Verify the Agent

- Agent serves ACP WebSocket at the expected host, port, and path.
- Agent accepts `agent_headers`.
- `initialize` succeeds on a new connection.
- Agent has a model provider and model supporting tool calling.
- Agent advertises the required MCP capability.

### 11.2. Verify MCP Tools

- `mcp: {}` enables the endpoint.
- Agent can reach `mcp.base_url` from its network namespace.
- `tools/list` returns a valid catalog and JSON schemas.
- A discovery tool locates test services or traces.
- Structure/detail tools return the selected trace/spans accurately.
- If using custom skills, `read_skill` reads the intended skill.

### 11.3. Verify AG-UI

- `POST /api/ai/chat` accepts requests matching the AG-UI schema.
- Health probe succeeds and UI displays "Ask Jaeger".
- SSE stream emits start, content, tool call, and finish events.
- Questions requiring telemetry actually trigger MCP tool calls.
- UI tool calls open the right trace or highlight the right span in the browser.

Example of sending a chat request without a browser, per Jaeger 2.23 documentation:

~~~bash
curl -N -X POST http://127.0.0.1:16686/api/ai/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "threadId": "test-thread",
    "runId": "test-run",
    "messages": [
      {"role": "user", "content": "List the services visible in Jaeger"}
    ],
    "tools": []
  }'
~~~

The command illustrates an unauthenticated internal HTTP endpoint. For deployments protected with TLS/authentication, add CA trust and credentials per configuration. Never run unauthenticated examples against public production endpoints.

## 12. Symptom-Based Troubleshooting

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| "Ask Jaeger" does not appear | ACP health probe cannot reach agent or agent fails to reply to `initialize` | Check `agent_url`, path, DNS, port, TLS, and `agent_headers`; review AI health state logs |
| ACP dial returns 401 | Missing/wrong header or environment variable absent in Jaeger process | Compare header name, secret reference, and Jaeger environment |
| ACP dial returns 404 | URL path does not match agent endpoint | Verify whether agent serves `/acp` or another path |
| Agent answers without calling Jaeger tools | Missing `mcp: {}` or agent failed to receive MCP endpoint | Check AI config, `mcp.base_url`, and MCP capability |
| Agent cannot reach MCP | Wrong DNS/TLS/base path or network policy | Verify the scheme/authority the agent actually reaches |
| MCP client receives 401 | Wrong credentials or tenant header | Check auth, tenant policy, and headers on every request |
| UI chat stream breaks | Proxy buffering SSE, timeout, or Query connection reset | Enable SSE streaming, check timeouts and proxy buffering |
| UI tool call has no effect | Frontend does not expose the tool or browser did not receive event | Check AG-UI tool list and browser event handling |
| Tool call works on one replica but fails on another | Turn-scoped MCP request routed to wrong Query process | Check `mcp.base_url` and load-balancer routing by turn ID |
| Answer lacks trace evidence | Agent did not call MCP or model lacks tool calling | Check tool-call events and agent model capability |

When investigating, separate AG-UI, ACP, and MCP errors. For instance, a missing chat box usually relates to ACP health probes; chat producing text without trace evidence usually relates to MCP tools or agent tool calling; broken SSE streams may lie in the reverse proxy rather than the agent.

## 13. Design and Operations Checklist

- [ ] AG-UI is used for frontend-to-gateway chat and event streaming.
- [ ] ACP agent runs independently, serves WebSocket, and satisfies the `initialize`/session contract.
- [ ] MCP is enabled so the agent has access to Jaeger telemetry tools.
- [ ] Operators understand Jaeger does not ship an agent, model provider, or model API keys.
- [ ] `agent_url` has the accurate scheme, DNS, port, and path.
- [ ] `agent_headers` pulls secrets from a secure source and applies only to Jaeger → agent connections.
- [ ] `mcp.base_url` is a scheme/authority reachable by the agent; do not duplicate paths Jaeger appends automatically.
- [ ] Health probes, timeouts, and request body limits fit expected load.
- [ ] Shared MCP endpoint and turn-scoped MCP endpoint are distinguished.
- [ ] Multi-replica routing keeps turn-scoped requests on the owning Query process.
- [ ] TLS, authentication, authorization, and network policies protect both query HTTP and gRPC.
- [ ] AI endpoints are granted only to user groups authorized to read traces.
- [ ] Query interceptors and tenant policies are tested against agent tool calls.
- [ ] Agent runtime has only the minimum necessary permissions and network egress.
- [ ] Custom skills are reviewed as code/config that can influence agent behavior.
- [ ] Smoke tests cover AG-UI streaming, ACP health, MCP tools, and UI actions.

## 14. References

- [Jaeger 2.23 — AI Assistant and MCP Server](https://www.jaegertracing.io/docs/2.23/ai/) — overview of both AI surfaces and configuration in `jaeger_query`.
- [Jaeger 2.23 — AI Assistant](https://www.jaegertracing.io/docs/2.23/ai/assistant/) — AG-UI → gateway → ACP agent flow, sessions, health probes, and agent config.
- [Jaeger 2.23 — MCP Server](https://www.jaegertracing.io/docs/2.23/ai/mcp-server/) — Streamable HTTP endpoint, tools, and transport options.
- [Jaeger 2.23 — Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/) — TLS, authentication, query access, and protecting AI endpoints.
- [AG-UI Protocol](https://docs.ag-ui.com/) — event-driven contract between agent backends and user interfaces.
- [Agent Client Protocol](https://agentclientprotocol.com/) — protocol connecting clients to agent runtimes.
- [Model Context Protocol](https://modelcontextprotocol.io/) — protocol for discovering and invoking tools.

When integrating AI into Jaeger, keep the three boundaries distinct: AG-UI serves user interaction, ACP connects the gateway to the agent runtime, and MCP provides telemetry operations. The `jaeger_query` gateway coordinates those three layers, while operators remain responsible for operating the agent, authorizing trace access, securing connections, and verifying all tool calls before moving the integration into production.