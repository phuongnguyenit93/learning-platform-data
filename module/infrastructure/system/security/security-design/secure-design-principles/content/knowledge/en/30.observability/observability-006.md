# Tracing Across Trust Boundaries

## Learning Objectives

After this lesson, learners can:

- Identify **trust boundaries** in a request flow and distinguish trace correlation from identity authentication.
- Decide when to **continue a trace**, **start a new internal root trace**, or use **span links / correlation IDs** when data crosses a trust boundary.
- Design the ingestion and propagation of `traceparent`, `tracestate`, and `baggage` headers to prevent context spoofing, data leakage, resource abuse, and cross-tenant access.
- Establish collection, storage, query, and failure-handling rules for tracing systems aligned with least privilege, secure by default, and defense in depth.
- Evaluate a distributed tracing design using attack scenarios, tests, and observable operational evidence.

**Module context:** Secure design requires clearly identifying trust boundaries, reducing the attack surface, and evaluating architectural decisions before deployment. Traces are a tool for observing processing flows; the observability data itself crosses boundaries and becomes part of the attack surface. This lesson focuses on designing secure observability as traces travel across clients, gateways, services, queues, and external providers.

## 1. Traces and Trust Boundaries Are Two Different Concepts

A **distributed trace** is a collection of spans describing a request or task moving through multiple components. Each span typically has start/end timestamps, an operation name, status, attributes, and parent–child relationships or links to other spans. `trace_id` connects spans belonging to the same trace; `span_id` identifies an individual span.

A **trust boundary** is where trust assumptions change: for example, from the Internet into an API Gateway, from a single tenant to shared infrastructure, from an internal service to a partner, or from a message producer to a queue consumer. Across this boundary, the trustworthiness of the **sender, identity, permissions, integrity, and data sensitivity** must be re-evaluated.

Trace information only answers: **"Which tasks are technically related?"** It does not prove **"Who is authorized to perform this task?"** A client can generate a valid `trace_id`; two requests sharing the same `trace_id` does not prove they belong to the same user, the same tenant, or the same permission level.

| Component | Legitimate Purpose | Must Not Be Inferred |
| --- | --- | --- |
| `trace_id` | Correlating events and spans for diagnostics | Identity, access rights, data ownership |
| `span_id` and parent | Representing causal relationships in the execution flow | Trust relationships or authorization |
| `trace-flags` (e.g., sampled) | Hinting at trace collection state | Authority to force the system to store every trace |
| `tracestate` | Vendor/system-specific tracing context | Security configuration, permissions, or trusted metadata |
| `baggage` | Optional context propagated across services | Authoritative source for `tenant_id`, `role`, `user_id` |
| Internal `request_id` | Looking up requests in operations and support | Proof of identity authentication on its own |

Design principle: **correlatability for observability does not increase data trustworthiness**. If a system uses `baggage: role=admin` or `trace_id` to grant permissions, that is a security design flaw, even if telemetry works accurately.

## 2. Map Boundaries Before Deciding to Continue a Trace

Consider an illustrative architecture:

```mermaid
flowchart LR
    C["Untrusted client"] -->|HTTP + trace headers| G["API Gateway"]
    subgraph S1["Organization-controlled service domain"]
      G -->|Verified identity| A["Order Service"]
      A -->|mTLS + internal trace| P["Payment Adapter"]
      A -->|Message with filtered context| Q["Broker"]
      Q --> W["Fulfillment Worker"]
    end
    P -->|Outbound request| X["Payment Provider"]
    W -->|Safe telemetry| O["Collector"]
    A -->|Safe telemetry| O
    P -->|Safe telemetry| O
    G -->|Safe telemetry| O
```

In this example, there are at least four trust decisions:

1. **Client → Gateway:** all client-sent trace headers must be treated as externally controlled data; the gateway authenticates clients via dedicated mechanisms independent of tracing.
2. **Gateway → internal services:** propagate only trace metadata from context generated or normalized by the gateway; business identity is verified and authorized at the responsible components.
3. **Producer → broker → consumer:** the message producer and consumer may differ in timing, permissions, and trust domain; trace context in message metadata remains an input requiring validation.
4. **Payment Adapter → external provider:** carrying full internal context outward can leak service names, tenant identifiers, error codes, or business trails; a separate egress policy is required.

**An "internal" network connection does not automatically form a single trust domain.** For instance, services operated by another team, tenant-controlled workloads, staging environments, and production clusters may require distinct boundaries. Explicitly specify which actors can set headers, modify messages, read traces, and control sampling.

## 3. What Data Crosses Boundaries?

### 3.1. Syntactically Valid Trace Context Is Not Necessarily Trusted

Under the W3C Trace Context model, HTTP requests may carry:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=opaque-value
```

For `traceparent` version `00`, the fields are **version–trace-id–parent-id–trace-flags**. `trace-id` consists of 32 hexadecimal characters and `parent-id` consists of 16 hexadecimal characters; all-zero IDs are invalid. The `sampled` bit resides in `trace-flags` and is not a mandatory directive for the receiving system.

An application can receive a header that is **syntactically valid** yet **untrusted in origin**. For example, an attacker could send 10,000 requests sharing the same `trace_id` to pollute relationships in the trace UI, or repeatedly send `sampled=1` to inflate telemetry volume. Thus, format validation is only the first layer.

### 3.2. Data Classification and Policy

| Data | Potential External Source | Recommended Policy at Public Ingress |
| --- | --- | --- |
| `traceparent` | Client, browser SDK, external proxy | Enforce size limits and syntax validation; continue or start a new root per defined policy |
| `tracestate` | Other SDKs/vendors, client | Accept only allowlisted keys; drop unknown entries, cap total size |
| `baggage` | Client and any prior hop | Drop by default at public boundaries; allow specific fields only after explicit review |
| Client-supplied `x-request-id` | Client, intermediate proxy | Do not use as authoritative internal ID; validated form may be stored as external correlation |
| `Authorization`, cookies | Client | Pass to auth mechanisms; never record verbatim in spans/logs |
| `tenant_id`, `role` in custom headers | Client or proxy | Never use for authorization; derive from verified identity and server-side policy |

**Sensitive data is often added to spans accidentally.** Examples include URLs with query tokens, HTTP bodies with card numbers, session IDs in cookies, emails in span names, API keys in exception messages, and table names or queries containing customer data. Exposure surfaces exist across SDKs, agents, collectors, storage, dashboards, exports, and support tools.

### 3.3. Three Valid Options When Crossing a Boundary

| Strategy | When Appropriate | What Must Be Controlled |
| --- | --- | --- |
| **Continue trace**: accept remote parent | Two systems have an agreed tracing relationship, compatible trust levels, and compatible data policies | Validate context, restrict `tracestate`/`baggage`, distrust sampled flag or identity, prevent abuse |
| **Start new root**: create a new internal trace | Internet ingress, crossing untrusted tenants/units, flows requiring data isolation | Generate sufficiently strong random IDs; preserve minimal correlation for incident support |
| **Start new root + span link**: new trace with link | Async events, fan-out, or needing to record a relation to a foreign-domain trace without inheriting parent | Link is for observability only; linked context must be validated and must not leak privileged data |

There is no absolute rule that every boundary must break traces or every service must continue them. **The decision belongs in the trust model and data-sharing policy.** For instance, a gateway may start a new internal trace while storing a size-bounded external correlation ID so support staff can locate a request, without letting client IDs dictate internal trace structure.

## 4. Threat Modeling Traces Across Trust Boundaries

Ask questions across three areas: **who controls incoming context**, **what impact context has when processed**, and **who can view the resulting telemetry**.

| Threat | Concrete Scenario | Consequence | Design Control |
| --- | --- | --- | --- |
| Spoofing trace relationships | Attacker sets `traceparent` matching another user's request | Traces are falsely merged, misdirecting incident investigation and potentially leaking business links if dashboards are weak | Split root at public ingress; enforce trace search authorization; clear provenance |
| Privilege escalation via baggage | Service reads `tenant_id` or `role` from `baggage` to process a transaction | Cross-tenant access, authentication bypass | Derive tenant/role solely from verified sources, strip unauthorized baggage |
| Telemetry resource amplification | Attacker forces `sampled=1`, sends repeated headers or oversized attributes | Increased CPU, memory, storage cost, collector congestion | Server-controlled sampling, size caps, rate limits, and quotas |
| Data leakage via attributes | Auto-instrumentation captures query strings, tokens, or bodies | Secrets appear in collector/dashboard/vendor | Attribute allowlist, route normalization, SDK/collector masking, restrict exporters |
| Log/trace injection | Attacker injects control characters or payloads into recorded fields | Misleading dashboards; broken log structure; polluted queries | Structured logging, encoding, never place untrusted strings in span names |
| Tenant contamination | Tracing backend allows lookup solely by guessable/known ID | Tenant A user accesses Tenant B spans | Org/tenant access control at backend, server-side filtering, and access auditing |
| Partner data leakage | Adapter sends `tracestate`, `baggage`, and internal service names over the Internet | Exposes topology and business metadata | Egress policy, send only approved fields or create separate outbound context |
| Broken or wrong correlation | Gateway drops context without generating a stable internal ID | Difficult incident investigation and request tracing | Generate internal request ID, safely link logs–metrics–traces, test error paths |

**Security boundaries at storage are just as important as at ingress.** A single trace may contain data from multiple tenants in a multi-tenant system; knowing `trace_id` is not sufficient grounds to grant read access. Dashboards must enforce tenant or permitted-scope restrictions even if a user knows the exact trace ID.

## 5. Ingress Processing Workflow: Secure by Default

Design gateway/API services in the following order:

1. **Classify the caller and boundary.** Determine whether the request comes from the Internet, a contracted partner, an authenticated internal mesh, or a queue/event. Policy must be configured by source and endpoint, not inferred from the presence of trace headers.
2. **Bound resources before parsing.** Enforce overall header size limits, field count/length limits, and handling of duplicate headers. For `traceparent` version `00`, accept only valid format and non-zero IDs; for malformed or unsupported headers, drop the context rather than guessing.
3. **Apply propagation policy.** At public ingress, a secure baseline is starting a new internal root span, stripping external `baggage`, and ignoring unapproved `tracestate`. With trusted peers, continue remote parents only as agreed.
4. **Create an internal correlation ID.** Generate an unpredictable random ID; if preserving an external ID for support, store it in a separate provenance-labeled field with length limits and never use it for authorization.
5. **Authenticate and authorize independently.** JWTs, sessions, mTLS, API keys, or equivalent mechanisms must be verified per policy; attach `tenant_id`/`actor_type` to internal context only after verification. Never use trace headers for this decision.
6. **Emit selective telemetry.** Use route templates (e.g., `/orders/{orderId}`), HTTP status, categorized error codes, duration, and approved internal identifiers. Do not log raw headers, bodies, secrets, or sensitive identifiers by default.
7. **Decide sampling and cost limits server-side.** Systems may use head-based or tail-based sampling, quotas per route/verified tenant, and priority retention for incident traces; caller hints are untrusted inputs.

If a trace header is invalid, the typically appropriate behavior is to **drop that context, create a new internal trace, and continue processing the request per business rules**. A bounded security metric or rate-limited summary log may be emitted. Do not turn an observability header into a condition that breaks otherwise valid API requests, unless explicitly required by protocol contract.

### 5.1. Policy Implementation Pseudocode

This pseudocode illustrates security ordering, **not an executable API for any specific SDK**:

```text
function handlePublicRequest(request):
    # Enforce total header size limits at the reverse proxy before this step.
    requestId = newCryptographicallyRandomId()
    imported = parseTraceparentV00Strictly(request.header["traceparent"])

    # Internet is a trust boundary: isolate internal trace.
    span = tracer.startNewRootSpan("HTTP " + routeTemplate(request.path))
    span.set("request.id", requestId)
    span.set("http.route", routeTemplate(request.path))
    span.set("request.source_class", "public")
    # Do not copy raw traceparent/tracestate/baggage onto the span.

    if imported.isMalformed:
        metrics.incrementBounded("trace_context_rejected", reason="invalid")

    auth = authenticateUsingVerifiedCredentials(request)
    if not auth.success:
        span.set("auth.outcome", "denied")
        return httpResponse(auth.status)  # 401 or 403 per auth policy

    authorize(auth.principal, request.action, request.resource)
    businessContext = {
        requestId: requestId,
        principal: auth.principal,
        tenant: verifiedTenantFor(auth.principal, request),
        internalTraceContext: span.context
    }

    result = invokeBusinessLogic(businessContext)
    # Inject internal trace context only across approved hops.
    # Never place principal/token/tenant into baggage arbitrarily.
    return httpResponse(result)
```

Here, the `tenant` source is re-verified by server policy. Even if the caller passes `baggage: tenant=another-tenant`, business execution is unaffected. If a strategy to continue traces with a trusted partner is chosen, replace the root-creation step with a policy function accepting a **syntactically validated remote parent** and retaining only approved trace fields.

### 5.2. Two Typical Flows

**Flow A — Browser → API Gateway → internal:** the browser sends an arbitrary trace ID; the gateway generates a new internal trace and a new `request_id`; `Order Service` and `Inventory Service` receive internal context from the gateway/channel-authenticated service; logs share the request ID without recording tokens. When the browser needs support, return an opaque `request_id` per policy without exposing the full internal trace ID.

**Flow B — Service → payment partner:** the payment adapter creates outbound call context per contract policy. If the partner does not need distributed tracing, omit internal `tracestate`, `baggage`, and trace IDs. If both sides require correlation, use a dedicated correlation identifier and restrict shared metadata. Information returned by the partner is not automatically trusted for internal trace queries or authorization.

## 6. Secure Propagation Internally and Externally

### 6.1. Within an Authenticated Service Domain

An operational domain controlled by the organization may continue traces over HTTP/gRPC using standard propagators, while still enforcing:

- **Service and transport authentication** such as mTLS, workload identity, and network policies; `traceparent` only carries trace linkage and never replaces mTLS or auth tokens.
- **Data minimization**: propagate only necessary `traceparent` and `tracestate`; use allowlisted `baggage` only with a genuine use case, enforcing length and lifetime limits.
- **Separating telemetry context from security context**: user/service permissions are determined by verified tokens, matching audiences, expirations, and resource policies—not span attributes.
- **Intentional hop definition**: retries, proxies, service meshes, and batch jobs create distinct spans; never construct span names or labels verbatim from inputs that cause high cardinality.

For example, if `tenant_id` is needed to partition telemetry, it should be attached at a verified source and access-controlled at the backend query layer. **Never treat the presence of `tenant_id` on a span as proof allowing access to business data.**

### 6.2. Across Queues and Asynchronous Jobs

Events may be processed minutes later, retried, fanned out to multiple consumers, or replayed by another tenant. A **parent–child** relationship does not always accurately model the work.

- For simple jobs within an agreed trust domain, the consumer may extract `traceparent` from validated metadata and continue the trace.
- For batch/fan-out, processing spans can create **span links** to one or more producer spans rather than misrepresenting them as a single-parent tree.
- For public/shared topics, the consumer can start a new root trace and record a validated correlation ID; producer metadata must not be treated as identity.
- When messages are retried or moved to a dead-letter queue, record the internal `message_id`, bounded `attempt` count, and reason code; do not copy sensitive payloads into events or attributes.

The broker layer also needs producer/consumer ACLs, workload authentication, and message protection; observability context replaces none of those controls.

### 6.3. Across Partner APIs and Observability Vendors

Each outbound connector should have an **egress contract**: which fields are sent, for what purpose, retention duration, and recipient. If cross-organization tracing is unnecessary, drop trace context and sensitive data by default. If trace continuation is agreed upon, share only random IDs and approved metadata, letting each party retain its own sampling authority.

For exporters sending telemetry to vendors, verify environment partitioning, TLS, exporter credentials, write permissions, retention configuration, and where data is processed. Minimize data **before** it leaves the process or internal collector; masking solely in the dashboard UI is insufficient.

## 7. Designing Collectors, Storage, and Dashboards with Least Privilege

A tracing system spans multiple boundaries: application → collector → pipeline → storage → readers/API. Secure design requires controls at every stage.

| Component | Technical Rule | Reason |
| --- | --- | --- |
| SDK/instrumentation | Attribute allowlist, route normalization, do not capture sensitive bodies/headers; cap events and attributes per span | Minimize data at the source, reducing cost and leakage risk |
| Gateway/collector | Authenticated receivers; field filtering, payload size caps, sampling/quotas, separate pipelines by environment or tenant if needed | Block abuse and prevent out-of-scope data routing |
| Exporter | TLS, dedicated credentials, route only to approved endpoints; avoid over-privileged read/write accounts | Restrict data paths and blast radius if credentials leak |
| Trace storage | Encryption, appropriate retention, policy-driven deletion, isolation of sensitive data | Traces can expose business flows and identifiers |
| Query API/dashboard | RBAC/ABAC, tenant/scope-restricted queries; audit searches/exports; rate-limit search | Knowing a trace ID does not authorize viewing the trace |
| Alerting | Include minimal data in notifications; strip stack traces and sensitive attributes | Prevent leakage via chat, email, and ticketing systems |

**Defense in depth:** a single masking step can fail if data appears under another field name. Combine SDK limits, collector processing, storage isolation, query authorization, and sensitive-payload testing. However, collectors cannot undo secrets already written to local logs or other application exporters.

**Cardinality:** span names like `GET /orders/123456` create unbounded values; use `GET /orders/{orderId}`. Avoid placing emails, tokens, full URLs, or transaction IDs into metric labels. For investigating specific incidents, store internal IDs per policy on access-controlled spans; do not turn high-cardinality IDs into aggregated metric labels.

## 8. Resilience: How Should the System Handle Tracing Failures?

Tracing is an operational dependency and can fail. Behavior must be decided upfront when collectors disconnect, telemetry queues fill up, sampling surges, or exporters are blocked.

**For standard diagnostic telemetry**, a common approach is:

1. Bound buffers, timeouts, and retry counts; never block request-handling threads indefinitely on an exporter.
2. When budgets are exceeded, shed/drop telemetry per policy and increment a dropped-span counter; do not automatically dump sensitive data to temporary files.
3. Maintain authentication, authorization, and business error handling as normal. Tracing being disabled must never cause a service to bypass access control.
4. Use independent metrics/health signals to detect collector failures, high drop rates, or sudden sampling shifts.

**For mandatory security audits required by business rules**, design explicit integrity, durability, and unavailability policies. Some sensitive transactions must be rejected when audit logging cannot be guaranteed; this must be an explicit risk and business decision. **Diagnostic traces do not automatically satisfy audit standards** merely because they capture many spans.

The **fail securely** principle has two sides here: the system neither opens permissions when tracing fails, nor lets malicious telemetry headers become an unbounded bottleneck or backdoor that degrades the API.

## 9. Testing Policy at Trust Boundaries

A compact, targeted test suite should cover the following cases:

| Test | Input or Action | Expected Result |
| --- | --- | --- |
| Malformed header | `traceparent` missing fields, all-zero IDs, oversized string, or duplicate fields | Drop invalid context; internal trace still created; auth still enforced |
| Attacker-controlled context | Two clients send the same `trace_id` and `sampled=1` | Do not unconditionally merge internal traces; sampling budget still respected |
| Tenant spoofing | `baggage` contains `tenant_id=tenant-B` in a Tenant A request | Identity/authorization follow verified source; no Tenant B data read |
| Secret leakage | Tokens in query, `Authorization`, cookies, body, and exceptions | Traces, collector exports, and dashboards contain no secrets across configured paths |
| Cross-tenant query | Tenant A user knows a Tenant B trace ID | API/dashboard denies access or returns no Tenant B data |
| Egress | Call partner API with internal trace context | Outbound headers contain only contract-approved fields; no sensitive baggage sent |
| Replay and fan-out | Replay old event, one event spawns multiple jobs | Context validated; span/link relations accurate; no permissions granted from message metadata |
| Telemetry overload | Collector down, slow exporter, traffic spike | Business latency stays within design bounds; dropped spans measured; no privilege escalation |

### 9.1. Architecture Review Scenario

A SaaS platform has services `API Gateway → Account → Billing`. The implementation team wants the browser to pass `traceparent` and `baggage: tenant_id` to the gateway, and then all services reuse that data. Support agents can look up traces using an ID sent by the browser.

**Analysis Questions:**

1. Should the browser choose `tenant_id` for billing records? Why or why not?
2. Should the gateway continue the browser's parent trace or create a new root? What circumstances would change that choice?
3. If a support agent knows a user-submitted trace ID, what checks are required before displaying spans?
4. To still diagnose errors, what minimal information can the system correlate?

**Suggested Answers:**

1. No. `tenant_id` used for business data must be verified through authenticated identity and resource access policies; baggage is untrusted forwarded metadata.
2. The secure baseline is creating a new internal root at public ingress. Continue external traces only with a clear trust model, data-sharing agreement, header normalization, and sampling controls.
3. Verify RBAC/ABAC permissions, authorized tenant support scope, access purpose, and audit the lookup. A trace ID is not a credential.
4. An internal `request_id` and a bounded external correlation ID if needed, alongside safe attributes such as route template, status class, timestamp, service name, and categorized error codes. Link external context strictly per policy.

## 10. Pre-Deployment Design Review Checklist

For each boundary (`client→gateway`, `service→service`, `queue→consumer`, `service→third-party`, `collector→storage`), reviewers should require concrete evidence for:

- **Source and authority:** who can set context? Which hops are authenticated? Does any component use trace headers or baggage for identity/authorization?
- **Propagation:** where is the continue/root/span-link policy enforced? Are there allowlists, size limits, and rules for duplicate/invalid fields?
- **Data protection:** where are span attributes, span names, exceptions, headers, URLs, and message payloads classified and filtered? Are there anti-leak tests for tokens and PII?
- **Access isolation:** can another tenant view the same trace? Do query APIs and exporters enforce least privilege, auditing, and retention caps?
- **Cost and resilience:** what happens if an attacker forces the sampled flag, replays duplicate trace IDs, or if the collector goes down? How are budgets, quotas, and drop metrics measured?
- **Egress and partners:** which fields leave the organization, under what contract, and enforced at which adapters and collectors?

Practical acceptance criteria rely on **test evidence**: spoofed requests neither elevate privilege nor access the wrong tenant; payloads with tokens never appear in trace exports; collector disconnection does not break auth policies; and telemetry remains sufficient to connect authorized investigation chains.

## 11. Key Takeaways

**Tracing across trust boundaries is a security architecture decision, not merely turning on SDK propagation.** Every boundary needs explicit policies for untrusted inputs, allowed propagation context, collected attributes, read permissions, and failure behavior.

In secure design:

- **Least privilege:** propagate and store only necessary metadata; enforce authorization on trace access.
- **Secure by default:** distrust caller-controlled trace/baggage; initialize internal context when sources are untrusted.
- **Defense in depth:** enforce controls across gateway, instrumentation, collector, exporter, storage, and query APIs.
- **Reduce attack surface:** bound headers, attributes, sampling, and data leaving the organization.
- **Fail securely:** tracing failures neither weaken authentication/authorization nor turn telemetry pipelines into unbounded bottlenecks.

When these principles are upheld consistently, distributed tracing enables multi-service flow investigation without blurring identity, permission, or data boundaries.
