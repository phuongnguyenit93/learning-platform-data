# AI Assistant Under the Bring-Your-Own-Agent and Model Provider Model

Jaeger v2 provides an AI Assistant following a bring-your-own-agent model. Jaeger acts as the gateway: receiving questions from the Jaeger UI or an AG-UI client, opening a session with an operator-run agent, and providing the agent with MCP tools to search and analyze traces. Jaeger does not bundle an agent, choose a model provider, or store model API keys. Operators deploy the agent themselves, select the model provider, configure credentials, and operate the agent loop.

This separation allows organizations to choose runtimes and model providers according to their own policies. You can use a self-hosted agent on an internal network, an agent integrated with an external model API, or an existing agent from the organization's AI platform. The key requirement is that the agent communicates with Jaeger over the Agent Client Protocol (ACP), while Jaeger exposes telemetry tools via the Model Context Protocol (MCP). The selected model must support tool calling so the agent actually queries traces instead of answering solely from pre-existing knowledge.

This lesson explains the AG-UI → Jaeger gateway → ACP agent → model provider and MCP tools architecture, how to configure Jaeger with an agent, how to inject API keys into the right runtime, requirements for custom-built agents, local/remote deployments, security, testing, and troubleshooting. By the end of this lesson, you can choose a deployment model, define responsibility boundaries between Jaeger and the agent, and verify that the agent used trace data to answer.

## Learning Objectives

After this lesson, you can:

- Explain why Jaeger AI Assistant follows a bring-your-own-agent and model provider model.
- Distinguish AG-UI, ACP, and MCP within a chat turn.
- Describe the roles of the Query gateway, agent runtime, model provider, and Jaeger telemetry tools.
- Configure `agent_url`, `agent_headers`, `mcp`, and `mcp.base_url`.
- Configure provider, model, and API key inside the agent runtime.
- Select a model with tool-calling capability and verify the agent actually invokes Jaeger tools.
- Run a prebuilt agent such as Goose or integrate a custom ACP agent.
- Understand health probes, per-turn sessions, and ephemeral MCP endpoints.
- Deploy the agent on the same host, in a separate container, or on a private network.
- Secure Jaeger–agent, agent–provider, and agent–MCP connections.
- Propagate trace context to observe agent activity inside Jaeger.
- Diagnose failures in health probes, WebSockets, MCP, provider credentials, and tool calling.

## 1. What Does Bring-Your-Own-Agent Mean?

In this model, Jaeger does not directly call a model provider to generate answers. The Jaeger Query extension provides a gateway connecting the chat UI to an agent chosen and operated by the operator.

The operator is responsible for three independent choices:

1. **Agent runtime:** the process executing the agent loop, managing conversation state, calling the model, and invoking tools.
2. **Model provider:** the service or runtime supplying model inference, such as a hosted API or self-hosted model.
3. **Model:** the specific model configured in the agent runtime; it must support tool/function calling if the agent needs to query telemetry.

Jaeger is responsible for:

- Receiving chat requests over AG-UI.
- Connecting to the agent via ACP over WebSocket.
- Provisioning a per-turn MCP endpoint for the agent.
- Providing telemetry tools backed by the current Query service.
- Streaming agent progress and content as events to the client.
- Providing gateway configuration, health probes, and related authentication options.

Jaeger is not responsible for:

- Selecting a model or provider for the operator.
- Providing model API keys.
- Running the agent loop or managing agent memory.
- Installing the agent runtime itself.
- Guaranteeing the model provider supports tool calling.
- Replacing agent data-access policies, quotas, or cost controls.

This is a key design point: changing the model provider is typically a change in agent configuration, whereas changing the agent address or connection headers is a change in the Jaeger gateway.

## 2. Protocols in the Architecture

Jaeger AI Assistant combines three protocols, each with a distinct boundary:

| Protocol | Connection | Role |
|---|---|---|
| AG-UI | Browser/AG-UI client ↔ Jaeger Query gateway | Send chat turn and receive event stream |
| ACP | Jaeger Query gateway ↔ agent runtime | Create session, send prompt, receive content and tool progress |
| MCP | Agent runtime ↔ Jaeger MCP endpoint | List and call trace-query tools |

Overall flow:

~~~mermaid
flowchart LR
    U["Jaeger UI / AG-UI client"] -->|"AG-UI: POST /api/ai/chat"| G["Jaeger Query AI gateway"]
    G <-->|"ACP over WebSocket"| A["Operator-managed agent"]
    A <-->|"Provider API / local inference"| M["Model provider"]
    A -->|"MCP Streamable HTTP"| T["Jaeger MCP tools"]
    T --> Q["Jaeger Query service"]
    Q --> S[("Trace storage")]
    G -->|"AG-UI event stream"| U
~~~

An agent may have its own tools, memory, or policy engine. However, Jaeger query tools are provided via Jaeger's MCP endpoint. The agent must combine model reasoning with tool outputs to analyze existing data.

### Why Not Connect Jaeger Directly to a Model API?

A model provider only offers inference. An agent runtime must also:

- Maintain turn state.
- Construct prompts and manage context.
- Invoke tools when requested by the model.
- Execute tools and feed results back to the model.
- Bound the number of tool-call iterations.
- Stream content and progress over ACP.
- Handle timeouts, provider errors, and cancellation.

The Jaeger gateway does not replace the agent loop. It provides a stable integration contract between the Jaeger UI and an operator-chosen agent.

## 3. Lifecycle of a Chat Turn

When a user enters a question in the Jaeger UI, the gateway processes a chat turn in sequence:

1. Browser sends an AG-UI request to the chat endpoint.
2. Jaeger Query opens a WebSocket to the agent at `agent_url`.
3. Gateway initializes a new ACP session.
4. Gateway provides a turn-scoped MCP server URL dedicated to that turn.
5. Agent lists tools and receives the prompt.
6. Model provider answers or asks the agent to call a tool.
7. Agent calls Jaeger MCP tools to search traces, read structure, and inspect needed spans.
8. Agent sends content and tool status via ACP.
9. Gateway translates them into AG-UI events for the browser.
10. UI renders the answer and analysis progress.

~~~mermaid
sequenceDiagram
    participant UI as Jaeger UI
    participant GW as Jaeger AI gateway
    participant AG as ACP agent
    participant LLM as Model provider
    participant MCP as Jaeger MCP
    participant Q as Query service
    UI->>GW: POST /api/ai/chat
    GW->>AG: WebSocket connect + initialize
    GW->>AG: session/new + turn-scoped MCP URL
    AG->>MCP: tools/list
    UI->>GW: User prompt
    GW->>AG: session/prompt
    AG->>LLM: Prompt + available tools
    LLM-->>AG: Tool call request
    AG->>MCP: tools/call
    MCP->>Q: Query traces/spans
    Q-->>MCP: Telemetry result
    MCP-->>AG: Tool result
    AG->>LLM: Tool result
    LLM-->>AG: Answer text
    AG-->>GW: ACP message chunks
    GW-->>UI: AG-UI streamed events
~~~

The gateway can also pass UI-facing tools. These tools let the agent ask the browser to open a trace or perform a UI action. UI tools return an acknowledgement to the agent; the browser performs the actual action. The agent does not receive data back from UI actions as it would from a normal telemetry tool.

Each turn gets a new session. Agents should not cache tool lists from previous turns because UI tools can vary depending on the current page or request.

## 4. Jaeger Does Not Supply a Model Provider

Jaeger does not choose OpenAI, Anthropic, Google, OpenRouter, or an internal model server. That decision sits in the agent runtime configured by the operator.

One example architecture:

- Jaeger Query runs in the `observability` namespace.
- Agent runtime runs as a separate Deployment.
- Agent calls the model provider over HTTPS.
- Agent calls the Jaeger MCP endpoint over an internal network.
- Jaeger Query only needs the ACP agent address and connection headers.

The provider API key lives in the agent's environment or secret store. Do not place model API keys in Jaeger Query config unless a specific integration requires Jaeger itself to use that credential; the standard AI Assistant does not need provider keys.

### Distinguishing Credential Types

| Credential | Used For Connection | Where Configured |
|---|---|---|
| Model provider API key | Agent → model provider | Agent runtime secret/environment |
| Agent access token/secret | Jaeger gateway → ACP agent | Jaeger `agent_headers` and agent server |
| MCP/Query credentials | Agent → Jaeger MCP endpoint | Agent MCP client and Jaeger auth/proxy |
| Browser user identity | User → Jaeger gateway | SSO/authenticator/reverse proxy |

Do not reuse one API key across all connections. Separating credentials lets you revoke or rotate one credential without disrupting other layers.

## 5. Selecting a Model with Tool-Calling Support

Both the model provider and the model must support tool/function calling in the manner expected by the agent runtime. If a model lacks tool support, the agent may answer from background knowledge without querying telemetry.

This is a dangerous failure mode because the answer may sound plausible while having no basis in actual traces.

When choosing a model, verify:

- Does the provider support tool calling for that model?
- Does the agent runtime have a compatible adapter?
- Can the model emit tool calls matching the schema supported by the runtime?
- Does the provider cap the number of tool definitions or context size?
- Does the model support streaming if the agent needs to stream responses?
- Are there rate, token, concurrency, or request-timeout limits?
- Is the provider permitted to process telemetry data under organizational policy?
- Does the model handle the required technical terminology and language?

Do not assume every model from the same provider supports identical features. Check the exact model ID and capabilities of the target provider endpoint.

### How to Confirm the Agent Used Tools

A well-written answer is not proof that the model queried Jaeger. Verify at least one piece of evidence:

- ACP/agent logs record tool calls.
- Jaeger gateway stream emits tool-call events.
- MCP server logs record `tools/call` requests.
- The answer cites accurate services, Trace IDs, spans, or timestamps present in storage.
- Test with a question about data ingested after the model's knowledge cutoff; the agent must use tools to find it.

During testing, ask the agent to list services currently in storage and cross-check against Jaeger Search. If the agent answers only from prior knowledge, check whether MCP tools were provided and whether the model supports tool calling.

## 6. Configuring the Jaeger Query Gateway

The AI Assistant is configured under the `jaeger_query` extension. Example:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ws://127.0.0.1:17000/acp
      agent_headers:
        Authorization: Bearer ${env:MY_AGENT_TOKEN}
      mcp: {}
      health_check_interval: 30s
      health_check_timeout: 2s
      max_request_body_size: 1MiB

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

Fields:

- `agent_url`: WebSocket URL of the ACP agent, including scheme, host, port, and the path actually served by the agent.
- `agent_headers`: headers Jaeger sends when opening a WebSocket to the agent; used for agents requiring authentication.
- `mcp`: enables Jaeger telemetry tools for the agent to invoke.
- `health_check_interval`: interval for probing the agent.
- `health_check_timeout`: maximum duration for a single probe.
- `max_request_body_size`: size limit for chat requests.

Default health probe values in Jaeger v2.23 documentation are around 30 seconds interval and 2 seconds timeout. Setting the interval to 0 disables the probe, preventing the UI from showing assistant availability based on health checks. Keeping the probe enabled is usually helpful when the panel should appear only while the agent is ready.

### MCP Server and AI Assistant Can Be Separated

If you only want to expose MCP to an external client without the chat assistant, configure:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ""
      mcp: {}
~~~

If neither MCP nor the assistant is used, omit the `ai` block. With the embedded all-in-one config, you may need to override the default configuration to turn off AI surfaces:

~~~bash
jaeger --set extensions.jaeger_query.ai.enabled=false
~~~

Do not rely solely on the absence of the UI panel to conclude MCP is disabled. Check actual routes and the effective configuration.

## 7. Configuring the Agent and Model Provider

The agent runtime has its own configuration. It needs to know:

- Provider name or adapter.
- Model identifier.
- API endpoint if using an OpenAI-compatible provider or internal gateway.
- API key or workload identity.
- Tool-calling settings.
- Timeouts, retries, and concurrency.
- ACP listener address/path.
- Authentication for WebSocket upgrades.
- Tool policies and access restrictions.

Example using Goose as an ACP agent:

~~~bash
export GOOSE_PROVIDER=openrouter
export GOOSE_MODEL=<model-id-supports-tool-calling>
export OPENROUTER_API_KEY=<secret-from-secret-store>
export GOOSE_SERVER__SECRET_KEY=<random-agent-secret>
goose serve --host 127.0.0.1 --port 17000
~~~

This illustrates Goose's provider settings; model ID and provider must be chosen according to your account, capabilities, and organizational policies. Jaeger v2.23 documentation uses Goose v1.55.0 or later in its agent example and requires a model supporting tool calling.

The agent server may require a secret header on WebSocket upgrade. Jaeger sends the matching secret via `agent_headers`:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ws://127.0.0.1:17000/acp
      agent_headers:
        X-Secret-Key: ${env:GOOSE_SERVER__SECRET_KEY}
      mcp: {}
~~~

The agent must read secrets from the environment or a secret store. Never commit API keys or agent secrets directly into Git-tracked config files, container images, or logs.

### Bringing an Agent Other Than Goose

Any agent runtime meeting the ACP contract can be used. Operators should verify that the agent:

- Serves ACP JSON-RPC over WebSocket.
- Accepts `agent_headers` during the WebSocket upgrade.
- Responds to `initialize` so the health probe succeeds.
- Advertises the HTTP MCP capability.
- Uses the MCP URL Jaeger provides for the current turn.
- Supports streaming content and tool progress over ACP.
- Does not rely on filesystem or terminal capabilities not advertised by the gateway.
- Enforces bounds on tool loops, timeouts, and token usage.

No Jaeger-specific plugin is needed if the agent conforms properly to the ACP contract.

## 8. Agent Contract and Compatibility Requirements

A custom agent must comply with the ACP contract used by the Jaeger gateway.

### Transport

The agent serves ACP JSON-RPC over WebSocket at the URL configured in `agent_url`. Each JSON-RPC object is transmitted in a single WebSocket message. The agent must accept `agent_headers` and any identity headers forwarded by Jaeger when opening the connection.

### Health

Jaeger probes the agent with an `initialize` request on a new connection. The probe sends `agent_headers` without request-specific identity headers. Therefore, the agent must not require a user identity header for health `initialize`; agent-level secrets can authenticate the server.

### Capabilities

The `initialize` response must advertise `agentCapabilities.mcpCapabilities.http`. If the agent does not declare HTTP MCP capability, the gateway will not provide an MCP server to the agent.

The gateway does not advertise filesystem or terminal client capabilities. The agent must not assume it can read local files, run shell commands, or use a terminal through the gateway.

### Sessions and Tools

Each turn consists of `initialize`, `session/new`, and `session/prompt` over a new connection. `session/new` carries a Streamable HTTP MCP server scoped to the current turn. The agent must use this URL during that turn and never cache the tools list across turns.

Telemetry tools and UI tools are returned together in `tools/list`. UI tools are namespaced with `ui__` to avoid colliding with telemetry tool names. When calling a UI tool, the agent receives an acknowledgement; the browser performs the action.

### Streaming and Tracing

The gateway translates `agent_message_chunk` into the text stream and `tool_call`/`tool_call_update` into tool progress. Thought chunks and plans are omitted from the displayed stream. The agent may request permissions, though it must not depend on a user answering permission prompts in every scenario.

ACP `session/prompt` carries `traceparent` and `tracestate` in `_meta` per SEP-414. The agent can propagate those two values into `_meta` of MCP `tools/call` requests so agent spans link into the chat request trace. This is optional but helpful when investigating agent latency and errors.

## 9. How MCP Tools Help the Agent Analyze Traces

Jaeger MCP tools are designed around progressive disclosure to avoid loading an entire trace into the model context upfront.

Three main groups:

1. **Discovery:** list services/span names, search trace summaries by criteria, and fetch the service dependency graph.
2. **Structure:** describe spans of a trace as a flat list, ancestry paths, and critical path.
3. **Detail:** retrieve attributes, events, and links for specific spans flagged as suspect.

Appropriate analysis flow:

- Search a group of traces relevant to the question.
- Select traces with errors or abnormal latency.
- Inspect structure and critical path.
- Read details only for suspect spans.
- Cross-check results with service dependencies and timestamps.
- Answer with Trace IDs or query details so users can verify.

Do not ask the agent to read all span attributes across thousands of spans at once. That rapidly inflates context, wastes tokens, and feeds irrelevant data to the model.

### Example Questions

- "List the services currently available in storage."
- "Find error traces for `checkout` in the last 15 minutes."
- "Which trace has the longest critical path in this result set?"
- "Which span accounts for most of the wait time?"
- "Which services lie on the call path to `payment`?"
- "Summarize the errors appearing in the spans of this trace."

Results must be anchored to concrete data. If no matching traces exist in storage or an MCP tool returns an error, the agent should explicitly state that no evidence was found rather than fabricating Trace IDs or figures.

## 10. Running the Agent on the Same Host vs. a Separate Container

When the agent and Jaeger run on the same host without TLS and the gateway can infer a suitable MCP address, default settings often suffice for local labs.

When the agent runs in a separate container, pod, or host, or when Query uses TLS, the agent needs an address it can itself reach. Set `mcp.base_url` to the scheme and authority of the Query listener:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ws://goose-agent:17000/acp
      agent_headers:
        X-Secret-Key: ${env:GOOSE_SERVER__SECRET_KEY}
      mcp:
        base_url: https://jaeger-query.observability.svc:16686
~~~

Jaeger appends `base_path` and the MCP route to this address. Specify only scheme, hostname, and port; do not include `/api/ai/mcp` or the base path in `base_url`.

If TLS is used, the agent must trust the Query endpoint's CA. If behind a reverse proxy, `base_url` must be the address the agent actually reaches through the proxy. Verify DNS, NetworkPolicy, certificate SANs, SNI, and route paths.

### Kubernetes Topology

A common topology:

~~~mermaid
flowchart TB
    subgraph OBS["Namespace observability"]
      Q["Jaeger Query Service"]
      A["ACP agent Deployment"]
      S[("Trace storage")]
      Q --> S
      A -->|"MCP HTTPS"| Q
      Q <-->|"ACP WebSocket"| A
    end
    subgraph EXT["External provider network"]
      P["Model provider API"]
    end
    A -->|"HTTPS inference"| P
    B["Browser / SSO proxy"] --> Q
~~~

When the agent and Query run in Kubernetes:

- Use stable Service DNS for `agent_url`.
- Allow only Query pods to connect to the ACP agent port.
- Allow only the agent to connect to the Query MCP endpoint.
- Restrict agent egress to approved model providers only.
- Store provider keys and agent secrets in Kubernetes Secrets or a secret manager.
- Configure `mcp.base_url` to a Query address the agent can resolve and reach.
- If running multiple Query replicas, handle routing for turn-scoped MCP endpoints as described next.

## 11. Turn-Scoped MCP Endpoints and Multiple Query Replicas

For each chat turn, the gateway creates an MCP endpoint of the form `/api/ai/mcp/<id>/`. This endpoint resides in memory of the `jaeger-query` process streaming the chat to the browser.

With a single Query replica, the agent can usually call the endpoint via the Query Service. With multiple replicas, MCP requests must reach the exact process owning that turn. If a load balancer routes a request to another replica, that replica lacks the turn's state and may return a session/route-not-found error.

Two architectural solutions exist:

- Point `mcp.base_url` to the address of the specific Query process/pod owning the turn.
- Configure the load balancer/proxy to route by the turn ID path segment so requests return to the right replica.

The `stateless` option on the shared MCP endpoint does not solve turn-scoped endpoints because turn routes maintain dedicated state. Check the documentation for your running Jaeger release before scaling Query replicas.

## 12. Health Probes and UI Panel State

The gateway periodically opens a new connection to the agent and sends `initialize`. If the agent responds successfully, the Jaeger UI marks the assistant capability ready and displays the chat panel.

Parameters:

| Setting | Role |
|---|---|
| `health_check_interval` | Interval between probes |
| `health_check_timeout` | Maximum wait per probe |
| `agent_url` | WebSocket target of the agent |
| `agent_headers` | Headers sent on probes and dials |

If the health probe fails, the Ask Jaeger panel may not appear. This does not necessarily mean the Query service is broken; the agent may not be running, the URL may be wrong, or headers may be invalid.

Probes carry no user-specific identity headers. The agent must allow health `initialize` using agent-level authentication.

### Checking Status

Jaeger Query embeds backend capabilities into the UI page. You can check the assistant flag by inspecting the capability config returned by the page, taking care not to log responses containing tokens or sensitive data into shared logs.

When debugging, cross-check:

- Jaeger Query logs for AI health state.
- Agent logs showing received `initialize`.
- HTTP/WebSocket status codes.
- Injected header names and secret values.
- DNS and network connectivity.
- Agent process readiness.

## 13. Protecting the Model Provider and Agent Runtime

The agent typically holds provider API keys and permissions to call Jaeger MCP tools. If the agent runtime also has shell, filesystem, or other extensions, the blast radius can far exceed trace-reading privileges.

Apply least privilege:

- Run the agent under a dedicated service account.
- Do not mount the Docker socket or host filesystem unless needed.
- Disable unnecessary shell/tool extensions.
- Restrict network egress to the provider and Query endpoint.
- Store provider keys in a secret store; never expose them in command history or logs.
- Rotate API keys and agent secrets periodically.
- Enforce timeouts, concurrency caps, and rate limits.
- Cap prompt size and tool result size.
- Audit user, agent, provider model, and tool calls.
- Treat trace attributes/events as untrusted data; they may contain user-controlled content.

### Data Sent to the Model Provider

When the agent calls MCP, tool results may contain service names, operations, attributes, events, exception messages, and business metadata. This data may be included in prompts sent to the model provider.

Before choosing a provider, determine:

- Is the provider permitted to process telemetry data from that environment?
- Does data cross the network boundary?
- How long does the provider retain prompts and tool outputs?
- Are appropriate retention/training/data-residency options in place?
- Must sensitive attributes be redacted before the agent receives results?
- Is a self-hosted model or private endpoint required?

Jaeger does not enforce these policies on behalf of the agent/operator.

## 14. Securing Connections Between Components

There are independent connections that must be secured:

| Connection Path | Protection |
|---|---|
| Browser → Jaeger Query | TLS, SSO/authenticator, authorization, and rate limiting |
| Jaeger Query → ACP agent | WSS/TLS across networks, `agent_headers`, network restrictions |
| Agent → Jaeger MCP | HTTPS/TLS, auth/proxy, and accurate `mcp.base_url` |
| Agent → model provider | HTTPS, provider credentials, egress allowlist |
| Agent → other tools/runtimes | Least privilege, tool policy, sandboxing, and auditing |

`agent_headers` are headers Jaeger sends to the ACP agent. They are not the provider API key. Conversely, `OPENAI_API_KEY` or `OPENROUTER_API_KEY` are used by the agent when calling the provider and are not automatically forwarded to Jaeger.

If using a proxy, the proxy must strip client-supplied identity headers and inject verified headers. Never trust `X-User`, `X-Tenant`, or identity headers if requests have not passed through a trusted authentication layer.

## 15. Propagating Identity and Tenant Context

An agent may need to know who asked the question to enforce policies or attribute costs. Jaeger Query can forward configured headers via `header_forwarding` to the ACP agent.

Example:

~~~yaml
extensions:
  jaeger_query:
    header_forwarding:
      - http_name: X-Identity-Token
    ai:
      agent_url: ws://goose-agent:17000/acp
      agent_headers:
        X-Secret-Key: ${env:GOOSE_SERVER__SECRET_KEY}
      mcp: {}
~~~

Forward only headers validated and set by a trusted reverse proxy. If the proxy does not strip matching client-supplied headers, callers can spoof identity.

Distinguish:

- `agent_headers`: static credentials for Jaeger → agent.
- `header_forwarding`: identity headers from the user request forwarded to the agent.
- Tenant header: selects tenant scope if multi-tenancy is enabled; the header itself does not prove the user is authorized for that tenant.
- `Mcp-Session-Id`: session identifier, not a credential.

Turn-scoped MCP endpoints may have different protection boundaries than shared endpoints. Consult the security documentation of your exact Jaeger release and do not assume `ai.auth` protects every turn-scoped tool request identically.

## 16. Managing Skills and Analysis Guides

Jaeger can serve Markdown skills instructing the agent on how to analyze traces. Skills standardize playbooks, such as:

- How to search for error traces.
- How to read critical paths.
- How to compare client/server spans.
- How to investigate latency spikes.
- How to analyze the dependency graph.
- How to spot retries or timeouts.

Skills do not replace the model or agent runtime. They are instructions the agent can read and follow when using tools. Operators must review skill content like code/config: include no secrets, add no arbitrary commands, and do not let skills instruct the agent to escalate privileges.

If using a custom skills directory, mount it read-only and restrict file sources. Version skills alongside the agent to explain behavioral changes across deployments.

## 17. End-to-End Integration Verification

An integration is working only when the Jaeger gateway reaches the agent, the agent uses the model provider, and the agent invokes MCP tools.

### Step 1 — Start the Agent

Configure provider, tool-capable model, API key, and agent authentication. Start the ACP server at the chosen endpoint. Check agent process status and `initialize` logs.

### Step 2 — Configure Jaeger

Set `agent_url`, `agent_headers`, and `mcp`. If the agent runs in a different network namespace or Query uses TLS, set `mcp.base_url`.

### Step 3 — Check the Health Probe

Wait one health check interval or inspect the diagnostic endpoint as documented. Confirm the agent returns a successful `initialize` and UI capability is enabled.

### Step 4 — Send a Question Requiring Telemetry

For example: "List the services currently in storage and show the latest trace for each service." This forces the agent to use discovery/search tools.

### Step 5 — Verify Tool Calls

Check agent logs, gateway stream, and MCP server logs. You should see `tools/list` and at least one corresponding `tools/call`.

### Step 6 — Cross-Check Results

Take a service or Trace ID from the response and verify it directly in Jaeger Search. If the model reports nonexistent service names, check whether it actually called MCP.

### Step 7 — Verify Streaming

Confirm the browser receives text chunks and tool progress. A final non-streamed answer might still work, but check proxy timeouts and response buffering.

### Step 8 — Verify Trace Context

If supported by the agent, pass `traceparent`/`tracestate` from the ACP prompt into MCP calls. Search for the chat request trace in Jaeger to confirm agent spans link into that trace.

## 18. Testing Chat Requests Without a Browser

You can test the AG-UI gateway directly with an HTTP client in a lab:

~~~bash
curl -N -X POST http://127.0.0.1:16686/api/ai/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "threadId": "lab-thread-1",
    "runId": "lab-run-1",
    "messages": [
      {
        "role": "user",
        "content": "List the services available in Jaeger storage."
      }
    ],
    "tools": []
  }'
~~~

The gateway streams AG-UI events. Events may include `RUN_STARTED`, `TEXT_MESSAGE_START`, `TEXT_MESSAGE_CONTENT`, `TOOL_CALL_*` frames, `TEXT_MESSAGE_END`, and `RUN_FINISHED`.

The example above suits an unauthenticated lab endpoint only. If Query is protected, supply credentials and TLS per policy. Never run `curl` with real tokens stored in shell history or paste secret-containing outputs into tickets.

## 19. Common Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Ask Jaeger panel does not appear | Agent health probe failed | Query logs, agent `initialize`, `agent_url`, and `agent_headers` |
| WebSocket returns 401 | Missing/wrong header or mismatched secret | Check Jaeger env and agent server secret |
| WebSocket returns 404 | Wrong ACP path | Verify the path served by the agent, e.g., `/acp` |
| Panel flickers in and out | Agent restarting or probe timeouts | Health interval, timeout, and agent readiness |
| Agent answers with no tool calls | Missing `mcp` block or model lacks tool support | `tools/list`, provider/model capability |
| Agent claims no telemetry despite existing traces | Wrong MCP endpoint URL or agent did not call tools | `mcp.base_url`, network, and MCP logs |
| Works on same host but fails across containers | `localhost` refers to wrong network namespace | Use service DNS and `mcp.base_url` |
| MCP TLS handshake fails | Agent does not trust CA or hostname mismatch | CA bundle, SAN, SNI, and certificate chain |
| Tool calls return 404/session not found | Request routed to Query replica not owning the turn | `base_url` or sticky routing by turn ID |
| Provider returns 401 | API key missing from agent environment | Secret injection and provider config |
| Provider returns model/tool error | Model lacks tool calling or wrong adapter | Model capability and agent runtime logs |
| Agent uses built-in tools instead of Jaeger | MCP server not advertised or tools cached | `mcp` block, `initialize` capability, and `tools/list` |
| Chat panel hidden after enabling Basic Auth | Authenticator incompatible with browser flow | Use proxy/SSO or browser-compatible authenticator |
| Agent does not see tenant | Tenant header not forwarded or wrong session | Proxy headers, tenant policy, and session lifecycle |
| Chat response hangs | Slow provider, tool timeout, or proxy buffering | ACP logs, MCP timeouts, SSE proxy settings |

### Separating Provider Errors from Jaeger Errors

- If Jaeger cannot connect to the agent, inspect ACP WebSocket and health probes.
- If the agent connects but the model errors, inspect provider credentials, quota, model ID, and rate limits.
- If the model answers without calling tools, inspect tool-calling capability and MCP `tools/list`.
- If tool calls succeed but return no trace results, inspect MCP URL, Query storage, and access permissions.
- If tool results exist but the browser displays nothing, inspect the AG-UI stream and reverse proxy.

Do not swap model providers when the real fault is `agent_url` or MCP routing. Diagnosing link by link saves resolution time.

## 20. Lab Exercise: Bringing Your Own Agent and Model Provider

Objective: run a custom ACP agent, connect a model provider, and have the agent analyze traces in Jaeger.

### Phase A — Preparation

1. Select a Jaeger v2 release with AI Assistant support.
2. Select an agent runtime supporting ACP WebSocket.
3. Select a provider and model supporting tool calling.
4. Create a provider API key in the secret store.
5. Create a separate agent access secret.
6. Prepare a synthetic trace with a known service name and Trace ID.

### Phase B — Running the Agent

1. Configure provider name and model ID in the agent runtime.
2. Inject the provider key via environment/secret manager.
3. Enable authentication on the ACP server.
4. Bind the ACP listener to loopback or a private interface.
5. Start the agent and confirm `initialize` works.

### Phase C — Connecting Jaeger

1. Configure `agent_url` pointing to the ACP WebSocket.
2. Configure `agent_headers` with the agent secret.
3. Enable the `mcp` block.
4. If the agent is on another network, set `mcp.base_url`.
5. Restart/reload per your deployment mechanism.
6. Wait for the health probe to become healthy.

### Phase D — Querying Traces

1. Open Ask Jaeger.
2. Ask for the service list or search the synthetic trace.
3. Confirm the agent calls MCP tools.
4. Ask the agent to describe the critical path.
5. Cross-check Trace ID and span details in the UI.
6. Confirm the agent does not hallucinate services or traces absent from storage.

### Phase E — Failure Testing

1. Stop the agent and verify the panel disappears or health state turns unhealthy.
2. Restore the agent and confirm the panel returns.
3. Test a wrong agent secret and observe 401.
4. Test a model without tool calling in the lab and observe the agent failing to call MCP.
5. Test a wrong MCP base URL and observe tool connection errors.
6. Rotate the provider key and agent secret per secret management procedures.

Expected result: the agent uses the chosen provider, receives tools from Jaeger, finds real traces, and answers based on queried data.

## 21. Production Checklist

- [ ] Jaeger Query gateway and ACP agent have clear operational ownership.
- [ ] Agent runtime is selected and supports ACP WebSocket.
- [ ] Model provider and model ID are verified to support tool calling.
- [ ] Provider API key lives only in the agent's secret store/environment.
- [ ] Agent access secret is separate from the provider key.
- [ ] Jaeger `agent_url` points to the exact ACP path.
- [ ] `agent_headers` is configured and redacted in logs.
- [ ] `mcp` block is enabled if the agent requires Jaeger tools.
- [ ] `mcp.base_url` is configured for remote/TLS/proxy agents.
- [ ] Health probe interval/timeout match startup and latency expectations.
- [ ] Turn-scoped MCP routing works across the current Query replica count.
- [ ] Agent does not depend on filesystem/terminal capabilities not advertised by the gateway.
- [ ] Agent tool loops, concurrency, timeouts, and token usage are bounded.
- [ ] Provider network egress and data-processing policies are approved.
- [ ] Query, MCP, and ACP are protected with appropriate TLS/auth.
- [ ] Agent runs with least OS privileges.
- [ ] Sensitive trace attributes/events are filtered or redacted per policy.
- [ ] Identity and tenant headers are forwarded only from trusted proxies.
- [ ] Sessions are not shared across users/tenants.
- [ ] Logs/metrics exist for health probes, ACP, MCP, and provider errors.
- [ ] Tests prove the agent invokes Jaeger tools and answers match real traces.
- [ ] Rotation procedures exist for provider keys and agent secrets.
- [ ] Operational fallbacks exist when the agent or provider is unavailable.

## Conclusion

Jaeger v2's AI Assistant acts as a gateway for an operator-provided agent. Jaeger receives chat via AG-UI, connects to the agent over ACP, and exposes telemetry tools over MCP; the agent itself calls the model provider and manages the tool loop. Consequently, provider, model, and API keys are configured in the agent runtime, while Jaeger only needs the ACP address, connection headers, and MCP settings. To deploy reliably, verify model tool-calling support, check health probes and turn-scoped MCP routing, secure each connection boundary independently, and cross-check answers against actual Trace IDs and spans in storage.

## References

- [Jaeger v2.23 — AI Assistant](https://www.jaegertracing.io/docs/2.23/ai/assistant/)
- [Jaeger v2.23 — AI Assistant and MCP Server](https://www.jaegertracing.io/docs/2.23/ai/)
- [Jaeger v2.23 — MCP Server](https://www.jaegertracing.io/docs/2.23/ai/mcp-server/)
- [Jaeger v2.23 — Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/)
- [Agent Client Protocol — Specification](https://agentclientprotocol.com/)
- [AG-UI — Agent User Interaction Protocol](https://docs.ag-ui.com/)
- [Model Context Protocol — Specification](https://modelcontextprotocol.io/specification)
- [Goose — ACP Agent](https://block.github.io/goose/)