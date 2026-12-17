# Version Requirements and Configuration for Enabling AI Surfaces

This lesson belongs to the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module: understanding Jaeger v2 as a distributed tracing backend that ingests traces via OpenTelemetry/OTLP and manages the processing pipeline, storage, and querying. Jaeger v2 can serve trace data to AI clients via the Model Context Protocol (MCP) and can also display an AI Assistant in the Jaeger UI. These surfaces share the query service but have different version requirements, configurations, and security needs.

The objective of this lesson is to identify the right Jaeger version, choose the surfaces to enable, configure MCP or the AI Assistant, add playbooks if needed, and verify that endpoints work without inadvertently exposing trace data to unauthorized users or agents.

## 1. Distinguishing AI Surfaces in Jaeger

Jaeger does not embed a built-in language model or AI agent. Jaeger provides query tools and a gateway to connect to an operator-chosen agent. Three components are involved:

| Surface | Role | Required Components |
|---|---|---|
| MCP Server | Provides tools to search traces, inspect trace structure, critical path, and span details for MCP clients | Jaeger Query extension and an MCP client supporting Streamable HTTP |
| AI Assistant | Allows users to ask about traces from the UI or another AG-UI client; Jaeger forwards requests to an external agent | MCP tools, Jaeger's AI gateway, and an agent supporting Agent Client Protocol (ACP) over WebSocket |
| Custom Skills | Provides Markdown playbooks guiding an agent on how to analyze a specific scenario | MCP Server, `read_skill` tool, and a configured skills directory |

The MCP Server can operate standalone without the AI Assistant. The Assistant requires an external agent; that agent holds the model provider and tool-calling permissions. Custom Skills are add-ons for the agent, not a separate model or AI service.

~~~mermaid
flowchart TD
    USER["User / MCP client"]
    UI["Jaeger UI: Ask Jaeger"]
    MCPCLIENT["MCP client: IDE or coding agent"]
    QUERY["jaeger_query extension"]
    MCP["MCP endpoint<br/>/api/ai/mcp/"]
    CHAT["AI gateway<br/>/api/ai/chat"]
    AGENT["Operator-run ACP agent"]
    SKILL["Custom Skills<br/>read_skill"]
    STORAGE[("Trace storage")]

    USER --> UI
    UI --> CHAT
    MCPCLIENT --> MCP
    CHAT -->|"ACP over WebSocket"| AGENT
    AGENT -->|"MCP tool calls"| MCP
    MCP --> QUERY
    QUERY --> STORAGE
    MCP --> SKILL
~~~

Both MCP and the Assistant query the same data used by the Jaeger UI and Query API. Tools are designed so the agent progresses from overview to detail: searching for relevant traces, viewing structure and critical path, and only then reading attributes, events, or errors of notable spans. This reduces unnecessary data sent into the model's context.

## 2. Version Requirements and Configuration Changes

Pin the Jaeger image version before using AI configuration fields. Releases have changed how MCP is declared and progressively added transport and authentication options.

| Version | Relevant Change | Deployment Implication |
|---|---|---|
| Jaeger v2.20 | `jaeger_mcp` extension merged into `jaeger_query`; AI gateway and session-scoped MCP endpoint developed as experimental | MCP is served alongside the query service; do not rely on the legacy separate extension/port model |
| Jaeger v2.21 | Boolean `ai.enable_mcp` configuration replaced by optional `ai.mcp` block | Use the `ai.mcp` block config for the new schema; inspect and migrate old config files |
| Jaeger v2.23 | Added `ai.mcp.streamable_http` options and `ai.auth` mechanism | Use v2.23+ if you need the new transport options or separate restrictions for AI users |

In Jaeger v2.20, release notes record merging the MCP extension into the Query extension, with AI integrations still listed as experimental. From v2.21 onward, `ai.enable_mcp` is no longer current; the `ai.mcp` block expresses enabling MCP. The v2.23 documentation specifies that `streamable_http` and `ai.auth` options require Jaeger 2.23 or later.

For new deployments, use documentation that matches the exact running image tag. Do not copy examples from the `2.dev` branch or newer documentation into an older image. If using a Helm Chart or Kubernetes manifests, pin both the Jaeger image and chart version, then verify the config is mounted into the right container.

### 2.1. Baseline Prerequisites

Before enabling AI/MCP, verify:

- Jaeger runs a v2 version with MCP integrated in `jaeger_query`; configuration examples in this lesson use the Jaeger 2.23 schema.
- The Query HTTP listener is enabled and reachable from the MCP client or agent.
- The Query service can connect to storage and has permission to read traces.
- The MCP client supports Streamable HTTP.
- If enabling AI Assistant, the external agent must support ACP over WebSocket and have a model provider supporting tool calling.
- If using custom skills, the skills directory must be mounted into the query server and contain a readable `SKILL.md` file.

The MCP endpoint shares the query HTTP listener, which defaults to port 16686. It does not open a separate MCP port. If Jaeger is deployed behind a reverse proxy or with a `base_path`, the MCP URL must include the corresponding `base_path`.

## 3. Enabling the MCP Server Without the AI Assistant

This configuration is appropriate when you want to connect an IDE, coding agent, or other MCP client directly to trace data. The MCP client can invoke Jaeger tools to search services, span names, traces, dependencies, topology, and critical paths.

Configuration in the Jaeger file:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ""
      mcp: {}
~~~

An empty `mcp` block is enough to enable the MCP endpoint. The `agent_url` field is set to an empty string to disable the AI Assistant. This matters because the `ai` block may inherit Jaeger's default `agent_url`; if you only add `mcp` without setting `agent_url` to empty, the query service may register the chat gateway and attempt health checks to the default agent address.

The MCP endpoint takes the form:

~~~text
http://<jaeger-host>:16686/api/ai/mcp/
~~~

If `base_path` is configured as `/jaeger`, the URL will be:

~~~text
http://<jaeger-host>:16686/jaeger/api/ai/mcp/
~~~

MCP uses Streamable HTTP on the query listener. Clients must accept the transport response types supported by Jaeger and send required credentials in request headers if the deployment is protected by a proxy or authenticator.

### 3.1. Disabling AI Surfaces

With a custom config file, remove the `mcp` block to disable MCP. If neither MCP nor the Assistant is needed, remove the entire `ai` block. An `ai` block must have at least one of the two surfaces: MCP or AI Assistant.

With the embedded all-in-one configuration built into the binary, Jaeger enables MCP in its default config. Both AI surfaces can be disabled via command-line override:

~~~bash
jaeger --set extensions.jaeger_query.ai.enabled=false
~~~

Do not confuse the default state of the embedded all-in-one with a self-authored config file. Jaeger documentation describes AI surfaces as disabled until the `ai` block is configured; the embedded all-in-one is a case where MCP is pre-declared.

## 4. Enabling the AI Assistant with an External Agent

The AI Assistant follows a bring-your-own-agent model. Jaeger accepts chat requests via AG-UI, opens an ACP WebSocket connection to an operator-run agent, and provides Jaeger MCP tools to the agent for that chat turn.

Jaeger does not bundle a model, select a model provider, or store model API keys. The operator must deploy the agent, configure the model provider, protect credentials, and ensure the model supports tool calling. If the model does not support tool calling, the agent may answer from pre-existing knowledge without querying traces.

Example Jaeger configuration pointing to an ACP agent:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ws://127.0.0.1:17000/acp
      agent_headers:
        Authorization: Bearer ${env:MY_AGENT_TOKEN}
      mcp: {}
~~~

Field explanations:

- **agent_url** is the WebSocket URL Jaeger uses to connect to the agent. Path and port must match the actual ACP server.
- **agent_headers** sends headers each time Jaeger opens a connection to the agent. Use environment variables to supply tokens, avoiding hardcoded credentials in files.
- **mcp: {}** enables Jaeger tools for the agent to call. Without this block, the agent may run but will not receive Jaeger telemetry tools.
- The agent must respond to ACP `initialize` for the health check to succeed. The Jaeger UI only shows the chat panel when the agent health probe succeeds.

The default agent address is `ws://localhost:16688`. Adding an `ai` block without setting `agent_url` may cause Jaeger to use this default value. In an MCP-only environment, set `agent_url` to empty as shown earlier so no dependency on an agent is created.

### 4.1. Agent Running on a Different Host or Network

When the agent and Jaeger are not in the same network namespace, the agent needs to know an MCP URL it can reach. Configure `ai.mcp.base_url` with the scheme and authority of the query listener:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ws://ai-agent.observability.svc.cluster.local:17000/acp
      agent_headers:
        Authorization: Bearer ${env:MY_AGENT_TOKEN}
      mcp:
        base_url: https://jaeger.example.com:16686
~~~

`base_url` contains only scheme, hostname, and port. Jaeger automatically appends `base_path` and the MCP path; do not append `/api/ai/mcp/` to this value. Set `base_url` when Jaeger uses TLS, sits behind a proxy, or when the agent runs in another container or network where Jaeger cannot automatically infer the MCP address.

`agent_headers` authenticates outbound connections from Jaeger to the agent. It does not automatically authenticate inbound requests from the agent to the MCP endpoint. Configure credentials and CA trust separately on the agent's MCP client.

### 4.2. Health Checks and Chat Panel Visibility

Jaeger periodically sends ACP `initialize` to the agent to check service availability. Two related parameters:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ws://ai-agent.observability.svc.cluster.local:17000/acp
      health_check_interval: 30s
      health_check_timeout: 2s
      mcp: {}
~~~

The default `health_check_interval` is 30 seconds and `health_check_timeout` is 2 seconds. Setting the interval to 0 disables the probe; in that case the chat panel is not displayed. If the Ask Jaeger panel disappears, check health probe status, `jaeger-query` logs, DNS, WebSocket path, token, and ACP `initialize` responses before modifying UI configuration.

## 5. Enabling Custom Skills

Custom Skills are Markdown playbooks that the agent reads via the `read_skill` tool before analyzing a scenario. Jaeger includes several built-in skills; operators can add skills matching their organization's investigation workflows.

Declare a directory on the query server's filesystem:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ""
      mcp:
        skills_dir: /etc/jaeger/skills
~~~

The directory must have a `SKILL.md` file at its root acting as an index. For example:

~~~text
/etc/jaeger/skills/
  SKILL.md
  slow-checkout/
    SKILL.md
  database-retry/
    SKILL.md
~~~

Jaeger serves custom content under the `custom/` prefix. The agent reads `custom/SKILL.md` first, then follows links to the appropriate skill. The directory is read directly when the agent calls `read_skill`, so file changes take effect on the next read. Jaeger validates the directory at startup and refuses to start if the path does not exist or lacks a readable `SKILL.md`.

The skills directory is part of the trusted configuration surface. Anyone with write access to this directory can influence how the agent investigates traces. Grant write access only to the Jaeger administration team or controlled service accounts; do not mount from a directory that application workloads can arbitrarily modify.

A good skill should describe the applicable scenario, measurement/cross-check workflow, and common pitfalls that lead to wrong conclusions. A skill is neither policy enforcement nor a sandbox. Front matter such as `allowed-tools` is purely descriptive; Jaeger serves Markdown and does not enforce that field as a tool-permission boundary.

## 6. Streamable HTTP Options and v2.23+ Requirements

Transport options reside under `ai.mcp.streamable_http`. Per Jaeger documentation, this configuration group requires version 2.23 or later.

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ""
      mcp:
        streamable_http:
          stateless: true
          json_response: true
          disable_localhost_protection: false
~~~

Fields:

- **stateless:** processes each request independently without holding sessions in a single replica's memory. Use when running multiple `jaeger-query` replicas behind a load balancer without session affinity. With the default stateful mode, subsequent requests must return to the replica that created the session.
- **json_response:** returns POST responses as `application/json` instead of `text/event-stream`. The MCP client must support the response formats provided by the endpoint.
- **disable_localhost_protection:** disables the DNS rebinding guard when a proxy or sidecar is forced to call upstream via loopback and cannot rewrite the `Host` header. Enable only after understanding the proxy flow and implementing corresponding protections.

When running multiple replicas, the default MCP endpoint stores sessions in memory of the process that handled `initialize`. A load balancer without sticky sessions may route subsequent requests to another replica and receive a session-not-found error. When `stateless` is chosen, individual requests do not depend on prior session state; Jaeger tools are inherently stateless across calls, making them well suited to this mode.

Do not enable `disable_localhost_protection` mechanically just to fix a 403 error. First check whether the reverse proxy is calling upstream via `127.0.0.1` while preserving the public `Host` header. If possible, configure the proxy to rewrite `Host` to the upstream address. Disable the guard only when the proxy cannot modify the header and the access path is securely restricted.

## 7. Protecting AI Endpoints and Trace Data

MCP tools are primarily read tools, yet reading traces can still expose sensitive information. Spans may contain user IDs, URLs, queries, exceptions, transaction details, or data mistakenly logged into attributes by applications. Therefore, do not equate read-only with safe to expose publicly.

By default, the Query HTTP listener may listen on all interfaces without TLS or an authenticator. The MCP endpoint and AI chat endpoint share the query HTTP listener. Before allowing remote agents access:

- Enable TLS on the query server or reverse proxy.
- Require authentication; restrict network paths so clients cannot bypass the proxy.
- Grant access only to trace data needed by the agent and users.
- Manage tokens via a secret store or environment variables, rotate credentials, and never log tokens.
- If using multi-tenancy, require the proper tenant header and validate tenant authorization at the proxy or query authorization layer.
- Restrict read and write permissions on the custom skills directory.
- Check the query gRPC listener separately; protect it with TLS/auth or bind it only to a private network.

### 7.1. Using ai.auth to Restrict AI Surfaces Separately

Jaeger 2.23 and later supports `ai.auth` to apply a separate authenticator to the MCP endpoint, chat endpoint, and chat panel visibility flag. This is useful when users can view the regular Jaeger UI, but only a subset is allowed to use AI tools.

Example with a basic auth authenticator:

~~~yaml
extensions:
  basicauth/ai:
    htpasswd:
      file: /etc/jaeger/ai.htpasswd

  jaeger_query:
    ai:
      mcp: {}
      auth:
        authenticator: basicauth/ai

service:
  extensions: [basicauth/ai, jaeger_storage, jaeger_query]
~~~

`ai.auth` only protects the AI surfaces described in the documentation. If `http.auth` is configured on the query listener, the entire query HTTP surface—including UI, API, and MCP—is protected together. Basic authentication must run over TLS so passwords are not sent in plaintext over the network.

Note: session-scoped MCP endpoints created by the AI Assistant for a chat turn have their own routing and identity-propagation rules. Do not assume `ai.auth` automatically protects all session-scoped endpoints. Configure proxy, identity forwarding, and query authorization according to the security documentation for the running version.

### 7.2. Distinguishing Authentication from Data Authorization

Authentication answers who is calling the endpoint. Authorization determines which traces the caller is allowed to read. A tenant header only selects a tenant; the header itself does not prove the sender is authorized to access that tenant. When data isolation by group is required, apply a query interceptor or authorization layer that checks identity and tenant on every query.

With the AI Assistant, the agent can invoke multiple tools in a single chat turn. You must know which credentials are sent to the agent, whether the agent retains history or telemetry outside Jaeger, and where the model provider processes the data. Place the agent inside the same trust boundary as trace data or apply equivalent data-protection policies.

## 8. Verifying the MCP Endpoint

After deploying the configuration, verify that the MCP endpoint works through the query listener. Example `initialize` request per Jaeger 2.23 documentation:

~~~bash
curl --include \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/json, text/event-stream' \
  --data '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"deployment-check","version":"1.0"}}}' \
  http://localhost:16686/api/ai/mcp/
~~~

A working endpoint returns HTTP 200 and the `Mcp-Session-Id` header in stateful mode. If MCP is disabled, the same request returns HTTP 404 while the UI and Query API may still function.

Next, connect an MCP client and call `tools/list`. This is the authoritative catalog of tools provided by the server; do not hard-code a tool list based on an older documentation version. Try a small investigation flow:

1. List services and span names.
2. Search traces by service, time range, or error condition.
3. Retrieve trace structure and critical path.
4. Read details of a few spans showing anomalies.
5. If custom skills are enabled, call `read_skill` with `custom/SKILL.md` to confirm the directory is mounted.

When using TLS or basic auth, supply the CA certificate and credentials matching the deployment config. The MCP endpoint does not issue challenges for clients to auto-discover an OAuth flow; the MCP client must be pre-configured with authentication headers.

## 9. Verifying the AI Assistant

For the Assistant, verify in order from the agent up to the UI:

1. Start the ACP agent and confirm it listens on the expected WebSocket path.
2. Verify the model provider and API credentials are present in the agent's environment.
3. Verify the model supports tool calling.
4. Start Jaeger with `agent_url`, `agent_headers`, and the `mcp` block.
5. Confirm the ACP `initialize` health check succeeds.
6. Open the Jaeger UI and verify the Ask Jaeger panel appears.
7. Send a question requiring telemetry queries, such as asking to list services with traces.
8. Confirm the agent calls Jaeger MCP tools and answers based on real data.

If the agent runs outside the Jaeger host or Jaeger uses TLS, configure `ai.mcp.base_url` with the scheme/authority reachable by the agent. If the agent does not call Jaeger tools, check the `mcp` block and `base_url`. If the chat panel does not appear, inspect `jaeger-query` logs and health probe status rather than checking only the frontend.

## 10. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Config rejects `ai.enable_mcp` | Using new schema after config was replaced by `ai.mcp` block | Use the optional `ai.mcp` block per Jaeger version |
| MCP endpoint returns 404 | `mcp` block not enabled or query route not registered | Check `ai.mcp`, query listener, and `base_path` |
| MCP client receives 404 session not found | Stateful session created on another replica | Enable `stateless` or configure sticky sessions |
| MCP client gets 403 invalid Host header | Proxy calls upstream via loopback while keeping public `Host` | Rewrite `Host` at proxy; disable guard only when impossible and access is restricted |
| Assistant panel does not appear | ACP agent unreachable or health probe failed | Check `agent_url`, WebSocket path, `agent_headers`, and ACP `initialize` |
| Agent answers without using traces | Missing `mcp` block or model lacks tool calling | Check `mcp`, agent capabilities, and model provider |
| Agent cannot reach MCP when in another container | Jaeger cannot infer proper URL or `base_path` | Configure `ai.mcp.base_url` with scheme and authority reachable by the agent |
| Jaeger fails to start when adding `skills_dir` | Directory does not exist or lacks `SKILL.md` | Check volume mount, read permissions, and index file |
| Out-of-group users can still call AI endpoints | UI panel hidden without protecting API | Configure `ai.auth` or proxy authentication for endpoint requests |
| MCP reads data outside expected tenant | Tenant header mistaken for authorization | Check identity, tenant allowlist, and query authorization |

## 11. Configuration Selection Matrix

| Requirement | Configuration |
|---|---|
| Allow only MCP clients to query traces | `ai.agent_url: ""` and `ai.mcp: {}` |
| MCP together with AI Assistant | `ai.agent_url` pointing to ACP agent and `ai.mcp: {}` |
| Assistant using agent on another host/container | Add `ai.mcp.base_url` |
| Add internal analysis playbooks | Add `ai.mcp.skills_dir` |
| Multiple query replicas without MCP sticky sessions | Jaeger 2.23+ and `ai.mcp.streamable_http.stateless: true` |
| Proxy needs JSON responses instead of SSE | Jaeger 2.23+ and `ai.mcp.streamable_http.json_response: true` |
| Loopback proxy cannot rewrite `Host` header | Jaeger 2.23+ and consider `disable_localhost_protection` after checking trust boundary |
| Restrict AI tools to a user group | Jaeger 2.23+ and `ai.auth` with appropriate authenticator |
| Disable both MCP and Assistant | Remove `ai` block; for embedded all-in-one use command-line override |

## 12. Deployment Checklist

- [ ] Verified Jaeger image version and used documentation for the exact version.
- [ ] Migrated legacy `ai.enable_mcp` config to `ai.mcp` where applicable.
- [ ] Clearly chosen MCP-only or both MCP and AI Assistant.
- [ ] If enabling MCP only, `agent_url` is set to an empty string.
- [ ] If enabling Assistant, ACP agent, model provider, tool calling, and `agent_headers` are ready.
- [ ] Query listener and `base_path` are configured properly.
- [ ] If agent is on another network or TLS is used, `ai.mcp.base_url` has the appropriate scheme/authority.
- [ ] Custom skills include `SKILL.md`, are mounted, and only trusted groups have write access.
- [ ] `streamable_http` and `ai.auth` options are used only on Jaeger 2.23+.
- [ ] TLS, authentication, tenant enforcement, and authorization have been verified.
- [ ] MCP `tools/list` returns the expected tool catalog.
- [ ] AI Assistant health check succeeds and panel is shown only to authorized users.
- [ ] Tested querying traces with MCP client and Assistant against test data.
- [ ] Plan exists to disable endpoints, revoke tokens, and handle agent or model provider downtime.

## References

- [Jaeger 2.23 — AI Assistant and MCP Server](https://www.jaegertracing.io/docs/2.23/ai/)
- [Jaeger 2.23 — MCP Server](https://www.jaegertracing.io/docs/2.23/ai/mcp-server/)
- [Jaeger 2.23 — AI Assistant](https://www.jaegertracing.io/docs/2.23/ai/assistant/)
- [Jaeger 2.23 — Custom Skills](https://www.jaegertracing.io/docs/2.23/ai/skills/)
- [Jaeger 2.23 — Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/)
- [Jaeger — Release v2.21.0](https://github.com/jaegertracing/jaeger/releases/tag/v2.21.0)
- [Jaeger — Release v2.20.0](https://github.com/jaegertracing/jaeger/releases/tag/v2.20.0)
- [Jaeger — Release v2.23.0](https://github.com/jaegertracing/jaeger/releases/tag/v2.23.0)