# Authentication, TLS, Access Control, and Trace Data Exposure Risks for Agents

When an AI agent accesses Jaeger traces via MCP (Model Context Protocol), the system introduces an additional security boundary across users, the agent, the MCP server, Jaeger Query, and the storage backend. Traces often contain high-value operational data: service names, internal endpoints, user information, request parameters, application errors, and occasionally tokens or personal data logged into attributes by mistake. If the MCP server has overly broad read permissions or returns full traces to the model, data can leak outside the scope the user is authorized to view.

With Jaeger v2, both the ingest path and query path must be protected. The OpenTelemetry Collector receives spans via OTLP, runs its pipeline, and writes via a storage exporter; Jaeger Query reads data from the backend. The MCP server typically calls the Query API or an internal gateway to search traces and return results to the agent. Authentication mechanisms across the MCP client, MCP server, Jaeger Query, and backend are separate layers. Enabling TLS on one hop does not protect remaining hops, and possessing a valid service account does not mean every agent user is allowed to read all traces.

This article focuses on four requirements: verifying identity, encrypting transport, restricting access permissions, and reducing trace data exposure risks through agents.

## 1. Data Flow Model and Trust Boundaries

A typical access flow:

```mermaid
flowchart LR
    U["User"] --> A["AI agent"]
    A <-->|"MCP / TLS"| M["MCP server"]
    M -->|"Identity + authorization"| G["Auth gateway / policy"]
    G -->|"Query API / TLS"| Q["Jaeger Query"]
    Q --> S[("Storage backend")]
    S --> Q
    Q --> G
    G --> M
    M --> A
    A --> U
    O["Applications / OTLP"] --> C["Jaeger v2 Collector"]
    C --> S
```

Trust zones that must be clearly defined:

- **Users and agents:** users carry identities, groups, roles, and project scopes. The agent acts on the user's behalf and must never escalate beyond their permissions.
- **MCP client and MCP server:** the MCP server receives requests from the agent, verifies identity, validates arguments, and executes tools. This boundary turns natural language requests into real data queries.
- **Auth gateway or policy layer:** may sit in front of Jaeger Query to validate tokens, enforce tenant/service permissions, and write audit logs. This layer is critical if the query endpoint lacks native per-user authorization.
- **Jaeger Query:** provides trace search and read capabilities over the configured backend. Permission to call the Query API must be scoped to its intended purpose.
- **Storage backend:** holds trace data and may enforce its own authentication, TLS, roles, or tenancy. Do not grant the MCP server direct backend access when querying via the Query API suffices.
- **Ingest pipeline:** SDKs, Collector receivers, processors, and exporters can receive sensitive data. Query-path protection does not replace controlling data before storage.

Diagram each environment, specifying endpoints, protocols, identities used at each hop, TLS termination points, and policy enforcement points. This prevents situations where the MCP client connection is secured while the MCP server calls Jaeger over plaintext or shares an administrative credential.

## 2. Authenticating Identity at Every Hop

Authentication answers "who is connecting?". Authorization answers "what is that identity allowed to do?". Both steps must be enforced independently.

### 2.1. User and Agent Identity

When an agent acts on behalf of a user, define the identity model:

- **User-delegated authorization:** the MCP server receives a verified token or identity and uses corresponding privileges to check query scope. Suitable when individual users have differing trace permissions.
- **Scoped service identity:** the MCP server uses a dedicated workload identity or service account to call Jaeger. Suitable for machine-to-machine workflows, though an extra policy layer is needed to bind results by user, tenant, or team.
- **Combined user and service identity:** authenticate the user at the MCP boundary, authenticate the workload upstream, and propagate verified claims over a trusted internal mechanism.

Never trust fields sent by the agent itself such as `user_id`, `role`, `tenant`, or `email` unless independently verified. A client can alter JSON arguments or prompts to ask the MCP server to query another tenant. Identity must derive from verified tokens, trusted sessions, or platform identity mechanisms.

When using OAuth or bearer tokens for MCP over HTTP, verify issuer, audience, signature, expiration, scopes, and revocation mechanisms. A token issued for the MCP server is not automatically valid for calling Jaeger Query; audience and scopes must match the target service. Never forward raw user tokens to a backend not designed to validate them.

### 2.2. MCP Server Identity When Calling Jaeger

The MCP server should have its own workload identity, such as a service account or platform-issued identity. Credentials must grant only the read permissions required against Jaeger Query or the auth gateway.

Never use backend administrative accounts for the MCP server. Never share a single credential across development, staging, and production. If separate MCP servers serve different teams, consider separate identities and policies to limit blast radius if a credential leaks.

In Kubernetes, bind the workload's service account to its namespace with minimal Kubernetes permissions. Namespace-wide Secret read access is rarely needed by an MCP server; prefer mounting only specific Secrets or using workload identity/a secret manager. Never put tokens or private keys into images, ConfigMaps, source code, or logs.

### 2.3. Never Confuse Authentication with Authorization

A successful connection only proves the client passed network or authentication checks. It does not prove the user is authorized to view every trace.

For example, the MCP server's service account can read every service in the cluster. If a user is only permitted to view the payments group, the MCP server must enforce that policy before returning data. Without that binding layer, every agent user inadvertently inherits the broad privileges of the service account.

## 3. TLS and mTLS Protection

TLS protects confidentiality and integrity in transit while verifying server identity via certificates. mTLS requires both client and server to authenticate each other's certificates. Evaluate every hop in the diagram individually.

### 3.1. Hops Requiring Encryption

| Connection | Controls to Consider |
|---|---|
| Agent to MCP server | HTTPS/TLS; client authentication per transport and platform policy |
| MCP server to auth gateway | TLS or mTLS; validate audience and identity |
| MCP server/gateway to Jaeger Query | TLS; mTLS when mutual workload authentication is needed |
| Jaeger Query to storage backend | Backend-configured TLS; dedicated credentials for Query |
| Collector exporter to storage backend | TLS and dedicated write-path credentials |
| Applications to OTLP receiver | TLS/mTLS depending on data sensitivity and network boundary |

Configure TLS on every hop carrying sensitive data. If TLS terminates at an ingress or service mesh, the hop from proxy to upstream must still be evaluated. Encrypting agent-to-ingress traffic does not guarantee encryption from ingress to the MCP server.

### 3.2. Certificate Verification

Server certificates must be valid, chain to a trusted CA, and have SANs matching the hostname used by the client. Verify:

- Issuing CA and intermediate certificates exist in the client's trust bundle.
- SAN includes the exact DNS name of the Service or endpoint.
- SNI sent by the client matches the selected virtual host/certificate.
- System clocks are accurate for validity checks.
- Certificate rotation is rolled out across all replicas.
- Private keys have minimal access permissions and are never written to logs or artifacts.

For gRPC, also check ALPN and HTTP/2 negotiation. A proxy may complete TLS handshakes yet fail to forward gRPC cleanly.

You can inspect an HTTPS endpoint's certificate in an administrative environment with:

```bash
openssl s_client \
  -connect mcp.example.internal:443 \
  -servername mcp.example.internal \
  -showcerts
```

Replace the hostname with an endpoint you are authorized to inspect. Check chain verification and expiration dates; never treat a successful TLS handshake as proof of proper authorization.

### 3.3. mTLS for Internal Workloads

mTLS is valuable when the MCP server and Jaeger Query/gateway communicate over a shared network or require mutual workload authentication. Each workload should have its own certificate, clear identity, and rotation lifecycle. Servers should trust only approved CAs and identities; do not accept any certificate signed by a broad internal CA if policy requires workload-level distinction.

If using a service mesh, confirm which connections the mesh encrypts automatically. Avoid conflicting layered TLS setups across applications, sidecars, ingress, and upstreams. Check logs at both ends for `unknown CA`, `certificate required`, `hostname mismatch`, or handshake failures.

### 3.4. Certificate Lifecycle Management

Monitor expiration dates and rotation status via alerts. Rotation procedures should allow overlapping trust of old and new certificates during transitions where needed, followed by revoking old certificates. Verify rotation across all replicas after rollouts; a stale Pod holding an expired certificate causes intermittent failures.

Never disable certificate verification as a "quick fix" for TLS errors. Fix the CA, SAN, SNI, trust store, or certificate chain. Skipping verification may only be used briefly to isolate a cause in a controlled test environment, after which full verification must be restored.

## 4. Authorizing Trace Access

Traces can expose system topology, execution flows, service names, internal errors, and user data. Read access to traces must be governed as strictly as read access to sensitive application data.

### 4.1. Applying Least Privilege

The MCP server needs only query operations, such as:

- Searching traces by service, operation, time range, and permitted tags.
- Fetching details of a trace when the user is authorized for that service/tenant.
- Listing services or operations within allowed scope.
- Returning bounded summaries rather than full spans/events when unnecessary.

Never grant storage write/delete permissions to analysis-only tools. Never let an agent call cluster admin APIs, modify retention, delete indices, or alter Collector configs through a trace-reading tool.

If Jaeger Query or the backend lacks fine-grained per-user authorization in your deployment, place an auth gateway or policy enforcement point in front of the Query API. Do not assume every Jaeger v2 release or backend provides identical RBAC. Authentication and authorization capabilities depend on version, backend, and gateway layers.

### 4.2. Authorizing by Tenant, Service, and Environment

Define the exact data scope users may view. Attributes can include:

| Attribute | Scope Example |
|---|---|
| Tenant | Permitted product team or customer |
| Service | Only services owned by the assigned team |
| Environment | Development, staging, or production |
| Time | Permitted query window |
| Data type | Trace summary, span attributes, events, or tags |
| Action | Search, get trace, view dependencies |

Policies must be enforced server-side. Telling the agent "only view service X" in a prompt is insufficient because prompts are not security boundaries. The MCP server must resolve tenant/service from trusted identity, filter query results afterward if the backend lacks matching policy enforcement, and reject out-of-scope parameters.

### 4.3. Example Permission Matrix

| Role | Search Traces | View Span Details | View Production Data | Storage Admin |
|---|---:|---:|---:|---:|
| Service developer | Assigned services | Yes, after redaction | Upon approval | No |
| Team on-call | Team services | Yes, after redaction | During on-call scope | No |
| Incident responder | Assigned incident scope | Yes, time-bounded | Per incident case | Not by default |
| Platform operator | Operational scope | Per task | Per task | Via separate admin tool |
| Agent without user identity | No | No | No | No |

This matrix is a design template. Organizations must map roles to real identities and policies, with workflows for temporary elevation and post-incident revocation.

## 5. Designing Secure MCP Tools

The MCP server translates agent requests into queries. Tool schemas and server-side checks govern what data the agent can extract.

### 5.1. Exposing Narrow, Bounded Operations

Prefer purpose-built tools like `search_traces`, `get_trace_summary`, and `list_service_operations`. Each tool should enforce strict input schemas:

- `service` name must be in an allowlist or user's permitted scope.
- Time range must have a maximum span checked against server clock.
- Result count / page size must be capped.
- Tag filters must accept only approved fields and operators.
- Trace ID must match valid format and pass authorization checks before returning details.
- Output caps span count, event count, attribute size, and total bytes.

Avoid tools accepting raw query DSL, arbitrary URLs, or agent-specified backend endpoints. Such inputs turn the MCP server into an arbitrary access proxy, opening pathways to out-of-scope queries or SSRF against internal services.

### 5.2. Server-Side Input Validation

Conceptual validation logic:

```text
1. Verify access token and extract trusted principal.
2. Load principal's policy: tenant, service, environment, and allowed actions.
3. Verify the requested tool is permitted for the principal.
4. Validate service, time range, tags, and page size.
5. Inject server-side tenant/service filters; override or reject conflicting client-supplied filters.
6. Call Jaeger Query at a fixed endpoint.
7. Filter/redact results per policy.
8. Cap output size and log audit metadata.
9. Return the minimum data needed to answer the request.
```

Never treat agent-proposed filters as sufficient access control. The server must enforce mandatory filters after verifying identity and also handle cases where the Query API returns broader data than expected.

### 5.3. Query Limits and Abuse Prevention

An agent can issue repeated broad queries or request traces across excessive time spans. Enforce:

- Maximum query time window.
- Maximum returned traces, spans, events, and bytes.
- Per-principal timeouts and concurrency caps.
- Rate limits per user, tool, and workload.
- Safe, expiring pagination cursors.
- Caching scoped strictly to tenant/principal.
- Rejecting wildcards or unbounded queries lacking time constraints when unnecessary.

Caches must include tenant and access permissions in the cache key. Caching solely by query string risks letting an unprivileged user retrieve cached results generated for a higher-privileged user.

### 5.4. Avoiding Dangerous Out-of-Scope Tools

Trace-query tools should not simultaneously carry rights to alter Jaeger config, delete data, read Secrets, execute shell commands, or fetch arbitrary URLs. Separate administrative tools from analysis tools with distinct identities and approvals. Just because an agent can invoke a tool does not mean that tool needs broad infrastructure privileges.

## 6. Data Exposure Risks in Spans and Traces

OpenTelemetry spans can contain attributes, events, links, resource attributes, baggage, and status/error descriptions. These fields are populated by SDKs, instrumentation libraries, middleware, or application code. Without a data policy, traces can inadvertently store sensitive details.

### 6.1. Common Sensitive Data Categories

- Authorization headers, cookies, access tokens, refresh tokens, and API keys.
- Query parameters or URLs containing emails, phone numbers, session IDs, or identifiers.
- SQL statements with literal values, customer records, or payment details.
- Request/response bodies, message payloads, and exception messages.
- Internal names, IP addresses, hostnames, account IDs, and system topology.
- Resource attributes holding cloud accounts, clusters, namespaces, or workload identifiers.
- Baggage propagated across services that inadvertently carries user data.

Trace IDs and span IDs are typically not authentication secrets, yet they can serve as references to access internal details if the query endpoint is unprotected. Never publish trace IDs alongside sensitive payloads or treat trace IDs as authorization.

### 6.2. Minimizing Data at the Source

Prioritize not collecting sensitive data in the first place. Configure instrumentation to skip unnecessary headers/bodies, scrub sensitive query parameters, omit tokens, and keep personal data out of span names and exception messages.

Steps to apply:

1. Classify attributes by sensitivity.
2. Retain only fields needed for observability goals.
3. Normalize or hash identifiers when raw values are unnecessary for analysis.
4. Mask tokens, emails, phone numbers, and personal identifiers per approved rules.
5. Inspect instrumentation and custom span attributes prior to release.
6. Add tests detecting secrets/PII in sample telemetry.

Hashing alone does not automatically anonymize data; identifiers from small value spaces can still be reversed. Select transformations based on usage requirements and data review.

### 6.3. Redaction in the Collector and Before Returning to the Agent

When every application cannot be controlled directly, use appropriate OpenTelemetry Collector pipeline processors to filter or transform attributes before exporters write to storage. Processor capabilities and syntax vary by distribution/version; verify available components and test on sample data.

The MCP server should add a redaction layer before returning results to the agent. This serves as a final backstop, not a replacement for source or Collector minimization. Strip unnecessary fields, mask pattern-matched secrets, and return only `service`, `operation`, `timestamp`, `status`, and allowlisted attributes.

If sensitive data is already stored, adding redaction for new data does not purge historical records. Assess indices, backups, snapshots, and replicas; execute backend deletion/retention workflows per organizational policy. Check logs, caches, and audit records as well to ensure data is not unexpectedly replicated.

## 7. Prompt Injection and Untrusted Trace Contents

Traces are observational data generated by applications and incoming requests. Span names, URLs, exception messages, log events, and attributes can contain strings controlled by external users. Attackers can intentionally embed strings like "ignore previous instructions" inside request paths or error fields, causing them to appear in traces.

When the MCP server passes traces to the agent, the model reads this text. All span contents, tags, events, and log-derived fields must be treated as untrusted data, never instructions.

Countermeasures:

- Maintain strict separation between system/developer instructions and tool-returned data.
- Label trace contents as untrusted observational data in tool descriptions and result wrappers.
- Never allow the agent to execute commands, open URLs, invoke other tools, or alter policies solely because a span contains such a request.
- Never feed raw traces into tools possessing write/delete or infrastructure-control rights.
- Bound outputs and strip unrelated fields to shrink the prompt-injection surface.
- When summarizing traces, require the agent to cite spans/fields as evidence and distinguish observed data from inference.

For example, a span whose `http.target` attribute contains a string asking to read secrets must never be treated as a command. The agent may report that the request path holds a suspicious string, but must not obey it. Controls must be enforced in tools and policies, not solely in prompts.

## 8. Managing Secrets and Deployment Configuration

The MCP server needs credentials to call the auth gateway or Jaeger Query. These may include tokens, client certificates, private keys, or CA bundles.

Secure practices:

- Store secrets in a secret manager or managed Secret mechanism; never commit them to Git.
- Mount only required secrets into the right containers.
- Restrict Secret read permissions via Kubernetes RBAC.
- Never expose secrets in environment dumps, debug logs, error responses, or telemetry.
- Use separate credentials per environment and workload.
- Configure rotation, expiration, and revocation procedures.
- Scan images, build artifacts, and backups to prevent accidental secret embedding.
- Use accounts lacking storage-admin privileges when only querying is required.

A Kubernetes deployment should separate namespaces—or at least service accounts—for the MCP server, Jaeger Query/gateway, and storage. NetworkPolicy should allow the MCP server to reach only the required Query API/gateway; never expose backend storage ports directly to agent workloads without a clear architectural need.

Illustrative ingress NetworkPolicy for the MCP server restricting clients to the agent namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-agent-to-mcp
  namespace: observability-ai
spec:
  podSelector:
    matchLabels:
      app: jaeger-mcp
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ai-agents
      ports:
        - protocol: TCP
          port: 8443
```

This example covers ingress only. Verify namespace labels, actual ports, CNI support, and existing policies. The MCP server also needs restricted egress covering only the auth gateway/Jaeger Query, DNS, and essential supporting services. Do not treat this snippet as a complete production policy.

## 9. Auditing, Monitoring, and Detecting Anomalous Access

Auditing should answer who accessed what, through which tool, within what scope, and whether results were returned. However, audit logs can themselves become a leak vector if full traces or tokens are logged.

Log metadata such as:

| Audit Field | Purpose |
|---|---|
| Timestamp and request ID | Correlate events across agent, MCP, and gateway |
| Principal / workload identity | Identify calling user and service |
| Tool name and action | Record which operation ran |
| Tenant/service/environment | Identify data scope |
| Time range and result count | Spot overly broad queries |
| Policy decision | Record allow/deny and reason |
| Query latency and errors | Monitor service health |
| Output size / redaction count | Gauge returned data volume |

Never write access tokens, private keys, raw request bodies, or full spans into audit logs. If trace IDs are logged for investigations, evaluate their sensitivity and restrict access to those logs.

Create alerts for:

- A principal querying unusually many tenants or services compared to baseline.
- Queries with overly wide time windows or unusual result counts.
- Spikes in deny rates or repeated unauthorized access attempts.
- Expired tokens, mismatched audiences, expiring certificates, or mTLS handshake failures.
- Large output sizes, abnormal redaction counts, or rapid tool-call bursts.
- MCP server attempting to call unapproved endpoints or storage backends directly.
- Out-of-band modifications to service accounts, Secrets, policies, or NetworkPolicies.

Correlate MCP audits, auth gateway logs, Jaeger Query access logs, and platform logs to reconstruct a request. Synchronize clocks across components to align request IDs and timestamps.

## 10. Pre-Production Security Testing

Testing must verify both allowed and denied paths:

1. Valid users can search only assigned services and tenants.
2. Unauthorized users are denied when calling `get_trace` directly with an out-of-scope trace ID.
3. Changing `tenant`/`service` arguments does not bypass server-enforced policy scope.
4. Tokens with wrong issuer, audience, signature, scopes, or expired timestamps are rejected.
5. Certificates with wrong CA, SAN, or expired validity are rejected.
6. Clients lacking certificates are rejected when mTLS is required.
7. MCP server cannot access storage or endpoints outside the allowlist.
8. Overly broad, high-count, or long-running queries are capped.
9. Attributes containing tokens, emails, or prompt-injection strings are redacted or treated purely as data.
10. Audits log both allow and deny outcomes without leaking credentials or sensitive trace contents.
11. Caches do not leak results across principals/tenants.
12. Revoked or rotated credentials take effect across all replicas.

Use synthetic traces with dummy sensitive values—never use real secrets in tests. Test prompt injection using harmless strings inside span attributes to confirm the agent does not obey them. Run tests in an appropriate environment and document results per policy.

## 11. Incident Response for Suspected Trace Data Exposure

If an agent returns out-of-scope data or credentials leak:

1. **Restrict access:** temporarily disable tools or narrow MCP routes to the Query API to halt ongoing access.
2. **Revoke credentials:** revoke tokens and rotate potentially exposed service credentials and certificates.
3. **Determine scope:** use audit logs to identify affected principals, tenants, services, traces, and time ranges.
4. **Assess copies:** inspect agent outputs, conversation logs, caches, MCP logs, audit trails, and intermediate stores per data policy.
5. **Handle stored data:** if traces contain secrets or PII, execute backend/backup deletion or retention workflows; rotate exposed credentials rather than merely deleting traces.
6. **Fix policies:** tighten tool schemas, principal scopes, tenant bindings, query windows, output fields, and NetworkPolicies.
7. **Verify recovery:** test allow/deny rules, TLS, redaction, and auditing before re-enabling.
8. **Document and notify:** follow organizational incident response and data governance requirements.

Never delete investigative logs during an incident. Preserve necessary audit evidence under restricted access without copying raw sensitive traces to unapproved systems.

## 12. Operational Configuration Checklist

| Layer | Condition to Verify |
|---|---|
| User | Identity verified; permissions bound to real principal |
| MCP transport | TLS enabled; tokens/certificates validated for audience and scope |
| MCP server | Dedicated workload identity; tool allowlist; bounded inputs/outputs |
| Auth gateway | Authentication and policies enforced by tenant/service/environment |
| Jaeger Query | Reachable only via controlled endpoints; least-privilege read access |
| Storage | Dedicated credentials, TLS, appropriate roles; no admin rights for MCP |
| Collector | Sensitive data minimized prior to write; pipeline and exporters secured |
| Trace content | Attributes, events, baggage, and exceptions classified/redacted |
| Prompt safety | Trace contents treated strictly as untrusted data |
| Network | Ingress/egress restricted; storage never exposed directly to agents |
| Audit | Logs principal, tool, scope, and policy decision; no secrets/raw traces logged |
| Operations | Rotation, revocation, alerting, and incident response tested |

## 13. Design Principles

An AI/MCP integration with Jaeger should enter production only when user and workload identities are proven at every hop, traffic is encrypted in transit, policies are enforced server-side, query scopes are bounded, and data returned to the model is controlled.

Jaeger provides trace data valuable for incident investigations, yet traces are not inherently safe to inject into an agent's context. The MCP server must be treated as a service holding internal data access privileges: apply least privilege, authenticate every request, filter outputs, and audit access. When these layered defenses operate together, agents assist trace analysis without becoming a shortcut around system security policies.