# Tracing and Request Correlation Across Applications

A login operation can pass through the browser, application, ingress, Keycloak, external identity sources, and APIs. When errors or latency occur, each component sees only part of the journey. Distributed tracing connects server-side operations that propagate context; application-side correlation links requests separated by redirects, callbacks, and user interaction.

These two mechanisms complement each other. You do not need to force an entire multi-minute login into one long trace, nor can you simply add a header and assume every Keycloak user event automatically carries that same identifier.

This lesson designs trace context propagation, cross-application request linking, and evidence reading in a Keycloak-backed system. The content applies to applications and services regardless of language or framework.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish request ID, trace ID, span ID, login-attempt ID, and session ID.
- Design context propagation across server calls without breaking OIDC/SAML bindings.
- Use links between traces to follow journeys crossing browsers or external IdPs.
- Identify where instrumentation, collectors, log correlation, and synthetic tests are needed.
- Control sensitive data, trust boundaries, and sampling.
- Read traces to localize latency without inferring beyond the evidence.

## 2. Observation Units Have Different Scopes

### 2.1 Traces and Spans

A **trace** is a collection of linked spans within a distributed processing context. A **span** describes an operation with start time, end time, and related attributes.

For example, a backend request exchanging an authorization code might create the chain:

```text
Backend handles callback
└── HTTP client calls token endpoint
    └── Keycloak processes token request
        └── Internal operations supported by instrumentation
```

Do not assume every line in the diagram appears in your deployment. Keycloak version, how tracing is enabled, application instrumentation, and dependencies determine which spans are actually created.

A successful span at the HTTP level only proves the request was processed according to instrumentation rules. It does not replace verifying protocol results, tokens, or access permissions.

### 2.2 Journey Identifiers Differ from Request Identifiers

| Identifier | Purpose | What not to use it in place of |
|---|---|---|
| Request ID | Find a single request per system convention | User identity or proof of authentication |
| Trace ID | Group spans belonging to the same trace | Tokens, sessions, or CSRF state |
| Span ID | Identify one operation within a trace | The entire login journey |
| Login-attempt ID | Link steps of one attempt managed by the application | Credentials or proof of successful login |
| Session ID | Reference a session over a specific lifecycle | Identifying all pre-auth and post-auth requests |
| User ID | Principal within an appropriate identity scope | A single login occurrence |

In some systems, a request ID is preserved across hops; others generate a fresh request ID per hop alongside a shared correlation ID. Publish the convention explicitly. Do not infer scope from header name alone.

A trace ID has no authentication property. A caller can craft a syntactically valid value. Never use it to make authorization decisions, bypass MFA, or confirm two requests belong to the same user.

## 3. Context Propagation Model Across Services

### 3.1 Standards-Based Trace Context

A system using W3C Trace Context may send a header like:

```http
traceparent: 00-11111111111111111111111111111111-2222222222222222-01
```

This is an illustrative value, not a static ID for operations. In version `00` format:

- The prefix indicates format version.
- Trace ID is 32 hex characters.
- Parent ID is 16 hex characters, identifying the sender's span for the receiver to link.
- Trace flags carry relevant flags, including sampling decisions.

ID values must satisfy the standard's validity rules; use compliant propagation libraries to generate, parse, and validate them. Do not concatenate strings from user data and treat the result as valid trace context.

`tracestate` can carry tracing-vendor information. `baggage` is a mechanism for passing extra key/value pairs when used by the system. Neither is a place to store tokens, passwords, emails, sensitive roles, or application secrets.

### 3.2 Receivers Create Their Own Spans

When an internal request arrives:

1. The receiving component applies trust policies and validates context.
2. If permitted to continue, it creates a server span linked to that context.
3. During processing, instrumented operations create child spans.
4. When calling the next service, the HTTP client injects the outbound span's context per standard.
5. The next receiver repeats the process.

Each component generates its own span IDs. Do not copy the same span ID across all operations in the system.

A custom request ID header may coexist to aid log lookup, but does not by itself construct a span tree. Conversely, tracing may work while user events do not yet contain trace IDs; verify correlation capabilities for each data type.

### 3.3 Propagation Must Be Configured on Both Sides

```mermaid
flowchart LR
    A[Instrumented outbound backend] -->|Trace context| P[Ingress or proxy]
    P -->|Headers handled per policy| K[Instrumented inbound Keycloak]
    K --> E[Exporter]
    A --> E
    E --> C[Collector]
    C --> T[Trace store]
```

If the backend does not inject context, Keycloak may start a new trace. If the proxy strips headers, the link breaks. If Keycloak does not export traces or the sampler drops data, you may only see client-side spans.

Enabling tracing in one component does not mean the entire path is observed.

## 4. Why Login Redirects Usually Split Traces

### 4.1 Browser Navigation Differs from Server-Side HTTP Clients

In OIDC, the application usually returns a redirect so the browser navigates to the authorization endpoint. Standard browser navigation does not let the backend arbitrarily attach trace headers to the next request the way its HTTP client can.

Afterward, the user may:

- Enter a password.
- Perform MFA.
- Redirect to an external IdP.
- Return to Keycloak and then to the application callback.
- Open multiple tabs or retry.

Each request may have its own trace. This does not mean tracing is misconfigured; it reflects real boundaries of protocols and browsers.

CORS for a `fetch` call is a separate concern from navigation redirects. Do not open CORS broadly just to try carrying trace context across login flows.

### 4.2 Multiple Traces and One Attempt Model

A useful model:

```mermaid
flowchart TD
    L[App-managed login attempt A] --> T1[Trace 1: login initiation]
    L --> T2[Trace 2 or more: Keycloak requests]
    L --> T3[Trace 3: callback handling in app]
    T3 --> X[Client span exchanging code]
    X --> K[Keycloak token endpoint span if context propagated]
    T3 --> P[API call span if any]
    L --> S[Journey outcome and timing summary]
```

Links from an attempt to traces must rest on real mechanisms. Do not attach Keycloak traces using a login-attempt ID that Keycloak never received or has no capability to record.

When direct links are absent, user events, client, realm, and time range can aid investigation, provided uncertainty is preserved.

### 4.3 Do Not Use State or Nonce as Tracing Headers

`state`, `nonce`, PKCE, and OIDC bindings serve protocol protection. Trace IDs do not replace them.

The application can create a server-side record for the attempt, binding the request's security state to an internal support reference. When a valid callback returns, the application updates that record with the callback's trace ID.

Do not log raw state, nonce, code, or verifier for correlation. Do not stuff full trace metadata and user details into query strings. For SAML, `RelayState` must likewise follow secure application design rather than becoming a public observability store.

Correlation info must only be trusted after the callback passes required security checks. A callback carrying a “matching” support reference must never bypass state or request-binding validation.

## 5. Designing Application-Side Linking

### 5.1 Server-Side Attempt Record

A conceptual record might contain:

```text
login_attempt:
  attempt_reference: random non-identifying reference
  started_at: start timestamp
  application: application name
  expected_issuer: configured issuer
  expected_client: configured client
  initiation_trace: initiation trace if available
  callback_trace: callback trace after verifying binding
  token_exchange_trace: related trace or span if available
  outcome: normalized status
  finished_at: completion or expiration timestamp
```

This is a custom data model, not a built-in Keycloak schema. Flow security state may live in another component and must be managed per actual OIDC/SAML mechanisms.

Attempt references need a lifecycle, retention limit, and read controls. They should assist user support without exposing user IDs, tokens, or sensitive endpoints.

### 5.2 Lifetimes and Multiple Tabs

One user can open two logins concurrently. Do not keep a single “current trace” field for all of a user's activity and overwrite it on every redirect.

Correlate per attempt and bind to the original request. Handle late callbacks, closed browsers, user cancellations, and retried codes.

Attempts without callbacks should be classified as expired or abandoned per policy. Do not automatically treat all of them as server errors or wrong passwords.

### 5.3 Span Links Instead of Fake Parent-Child Trees

Some tracing systems support span links to associate related contexts without creating false parent-child relationships.

For example, the callback trace can link to the login-initiation trace via the verified application record. Both traces keep their own timings and sampling decisions.

If tooling lacks span links, use a correlation table or summary events keyed by attempt reference. What matters is evidence-backed, queryable relationships—not forcing all data into one single tree view.

Keeping a span open for many minutes waiting on a user creates trouble for timeouts, sampling, and reading server latency. Separating real processing operations from user-journey measurement usually yields clearer interpretation.

## 6. Directly Linkable Parts: Callback, Code Exchange, and API Calls

### 6.1 Creating a Trace at Callback

When the callback hits the application, middleware or instrumentation creates a server span per system policy. The application verifies the callback per protocol before recording which attempt it belongs to.

After valid binding, record the attempt reference in the appropriate observability source and link to the initiation trace if present. Do not immediately trust correlation metadata carried in query strings.

### 6.2 Propagating When Calling Token Endpoint

The backend HTTP client can inject trace context into the token request. If Keycloak receives, processes, and exports tracing under compatible settings, the token request can appear in the same trace as the callback.

Illustrative pseudocode:

```text
handle_callback(request):
    callback_span = instrumentation.current_server_span()

    verified_flow = oidc_client.verify_callback_and_request_binding(request)
    attempt = server_side_attempt_store.find(verified_flow.internal_reference)

    attempt.attach_callback_trace(callback_span.context)
    callback_span.link(attempt.initiation_trace_if_available)

    with instrumentation.client_span("exchange authorization code"):
        token_result = oidc_client.exchange_code(
            verified_flow,
            propagate_trace_context = policy_allows_trusted_endpoint,
            record_request_body = false,
            record_response_body = false
        )

    oidc_client.validate_protocol_result(token_result)
    application_session = create_application_session()
    attempt.complete_with_sanitized_outcome()
```

This pseudocode illustrates responsibilities, not a specific library API. OIDC verification must be handled by a compliant component. Observability attributes must never alter credential content or bypass security checks.

Verify whether instrumentation automatically records request/response bodies, headers, or queries. The token endpoint especially requires filtering because requests and responses contain secret material.

### 6.3 From Application to API

After receiving a valid access token, the backend can call APIs with the token and propagate trace context per both services' policies. The two pieces of data serve distinct roles:

- The token handles protocol authentication/authorization.
- Trace context handles observability linking.

Never place tokens into trace attributes. Never use trace context as proof the API call was authorized.

If the application passes tokens to another client per architecture, subsequent API request traces may start separately. Linking must follow actual instrumentation capabilities and policies of that client.

### 6.4 Retries Create Multiple Spans

A timed-out code exchange may cause the client to retry. Authorization codes have strict lifecycles and usage conditions; retries must never be assumed unconditionally safe.

In traces, keep each network attempt, timing, and outcome separate. You may group them under the client's logical operation, but do not collapse them into one “slow successful request” that hides failed attempts.

Similarly for refresh tokens: rotation and reuse-detection policies can cause concurrent retries to yield different outcomes. Tracing reveals concurrency; it does not replace retry design aligned with token policies.

## 7. Correlating with Keycloak, Logs, and User Events

### 7.1 Check Version Capabilities

Before deploying, confirm:

1. Whether the version and topology support tracing via the intended mechanism.
2. Which span types are emitted and which attributes are available.
3. Supported methods for exporting data to collectors.
4. Propagation rules, sampling, and data limits.
5. Which configuration enables logs to include trace/span context.
6. Whether user events link directly with traces or need another correlation source.

Do not reuse configuration from a different version assuming identical behavior. Do not claim every database, LDAP, or provider operation produces a span without inspecting real output.

### 7.2 Log Correlation

When supported by the framework or runtime, request logs can carry the current trace ID and span ID. Example **custom-designed normalized record**:

```json
{
  "time": "2026-11-30T03:00:01.120Z",
  "service": "employee-portal",
  "stage": "token_exchange",
  "outcome": "failure",
  "error_group": "grant_rejected",
  "trace_id": "11111111111111111111111111111111",
  "span_id": "3333333333333333",
  "attempt_reference": "attempt-example-A",
  "issuer_reference": "workforce",
  "client_reference": "portal"
}
```

The IDs above are illustrative only. The record contains no authorization codes, verifiers, tokens, secrets, or cookies.

Clearly indicate what is an application log, a Keycloak event, and collector enrichment. Never attach a trace ID to an event solely by picking the nearest-in-time request and presenting it as an original field.

### 7.3 User Events and Traces Answer Different Questions

A user event tells you whether login or code exchange succeeded or failed. A trace tells you which components a request traversed and how time was distributed.

For example:

- A login success event exists, yet the callback trace in the application failed before the token request.
- The token request trace shows an HTTP response, yet the OAuth outcome was rejected.
- A token was issued successfully, yet the API trace rejected audience or permissions.

Keycloak does not necessarily emit an error user event when an API validates a token locally and rejects it. Evidence for that stage belongs to the application/API.

### 7.4 Choose Appropriate Conclusion Confidence

| Link | Typical confidence level |
|---|---|
| Trace context propagated and confirmed across HTTP call | Direct |
| Callback bound to attempt in application store | State-bound |
| Session reference with well-understood lifecycle | Depends on scope and timing |
| Same user/client/realm within a few seconds | Inferred, coincidence possible |
| Same IP | Weak clue, does not identify user |

When links are missing, report blind spots explicitly. An incomplete but honest timeline is more valuable than a pretty trace tree stitched from assumptions.

## 8. Proxies, Trust Boundaries, and Propagated Data

### 8.1 Decisions at the System Edge

For Internet-facing requests, organizations need a trace context policy:

- Continue valid context or start a new trace.
- Whether to preserve a link to external context.
- Which propagators and baggage keys are accepted.
- Bounds on header length, field count, and character set.
- Which policy governs sampling.
- Which headers may pass to internal services or third parties.

Never let caller-supplied sampling flags force the system to collect 100% of traffic uncontrolled. Syntactically valid context does not imply a trusted sender.

Trace IDs can also be intentionally reused by callers to confuse investigations. Systems must distinguish where context originated and never treat it as a security identifier.

### 8.2 Baggage Needs an Allowlist

Baggage can propagate across many hops and reach places the request creator never anticipated. Propagate only fields with clear purpose, controlled values, and non-sensitive data.

User IDs, emails, groups, roles, tenant secrets, or access tokens should not propagate as baggage. If per-tenant analysis is needed, select approved identifiers, classification policies, and appropriate export scopes.

Watch out for user-supplied headers copied verbatim into spans/logs. Validate and bound them to avoid log injection, oversized payloads, and spoofing operational attributes.

### 8.3 IdPs and External Services

Propagate context externally only under agreed and approved policies. Seemingly harmless headers can still expose cross-system activity correlation.

An IdP not supporting or sharing traces is normal. You can measure time before redirect and after callback, but label it accurately as external round-trip time including user interaction.

If a protocol involves callbacks or asynchronous jobs, use verified message/state correlation and span links where appropriate. Do not simulate a continuous HTTP parent when no direct call exists.

## 9. Collection Pipeline and Sampling

### 9.1 Collection Architecture

A common model:

```mermaid
flowchart LR
    A[Applications and APIs] -->|Exporter| C[Collector]
    K[Keycloak] -->|Supported exporter| C
    C --> F[Filter and bound data]
    F --> S[Sampling per policy]
    S --> T[Trace store]
    C --> M[Pipeline metrics]
    L[Centralized logs] --> Q[Lookup by trace ID when present]
    T --> Q
```

This is a conceptual architecture; processing order and sampling capabilities depend on the platform. Collectors need permissions, protected connections, resource limits, and queue/dropped-data monitoring.

Trace export should avoid making authentication paths tightly dependent on trace store availability. When collectors fail, systems must have defined buffering, bounding, and drop behaviors, plus appropriate observability alerts.

### 9.2 Head Sampling and Tail Sampling

Head sampling decides early whether to capture a trace. Tail sampling decides after receiving spans—for example, keeping errored or slow traces.

Tail sampling cannot retain spans already dropped at the head. It also requires related spans to route together and wait long enough per collector design. Test these conditions rather than merely enabling a “keep errors” rule.

For a login attempt spanning multiple traces, each trace may have a separate sampling decision. Correlation records must tolerate missing traces; never turn an unfound ID into a conclusion that the request never happened.

### 9.3 Do Not Infer Error Rates from Sample-Biased Trace Sets

If the trace store intentionally retains all errors but only a fraction of successes, the errored-trace ratio in the UI is not the true request error rate.

Use metrics with explicit denominators to measure rates. Use traces to explain retained examples. Critical events/audits require separate retention policies rather than relying entirely on performance-oriented sampling.

### 9.4 Cardinality and Cost

Span names should describe stable operations—such as “token exchange”—rather than embedding tokens, user IDs, or full URLs. Where instrumentation supports route templates, prefer normalized routes.

Fields like trace ID suit individual record lookups, not metric labels. With large numbers of realms/clients/tenants, choose appropriate aggregation levels and cost bounds.

## 10. Reading Traces to Localize Latency

### 10.1 Total Duration vs. Self Time

A 900 ms server span may contain an 800 ms dependency call. Do not conclude Keycloak consumed 900 ms of CPU.

Conversely, do not mechanically sum all child span durations into the parent: operations may run in parallel or overlap. Read relationships and timelines rather than merely adding numbers.

Clock skew between hosts can make waterfalls look out of order. Use time synchronization and reliable duration measurements; investigate clock skew when child spans appear outside reasonable bounds.

### 10.2 Boundaries with Missing Spans

If you see a 5-second HTTP client span calling Keycloak but no server span, possibilities include:

- Keycloak is not exporting traces.
- Headers were stripped or the receiver started a new trace.
- Sampling dropped part of the trace.
- Exporter/collector failure.
- The request never reached Keycloak.
- Network or TLS failure occurred before server span creation.

Use access logs, exporter logs, and propagation tests to distinguish them. Do not automatically blame Keycloak internals for the entire 5 seconds.

### 10.3 HTTP Outcome Differs from Identity Outcome

A 200 on the login page may show a credential error. A 302 may be a normal redirect. A token endpoint returning an OAuth error also differs from a connection failure.

HTTP instrumentation span status rules may not reflect full business outcomes. You may add normalized outcome events or attributes in the application—such as code exchange rejected—without recording secret payloads.

Use user events and client/API verification outcomes to determine identity results, rather than reading only red or green span colors.

## 11. Testing Correlation Before Relying on It

### 11.1 Minimum Test Suite

| Test case | What to prove |
|---|---|
| Backend calls token endpoint | Context propagates and spans on both sides link if supported |
| Valid callback | Login-attempt links accurately to callback trace |
| Two concurrent login tabs | Two attempts are not cross-wired |
| Late or invalid callback | Creates no trusted link or policy-violating app session |
| Proxy strips context | System detects split trace and still authenticates properly |
| Malformed/oversized context header | Handled per policy without uncontrolled errors |
| Sampler drops one trace | Report reflects blind spot without concluding request never occurred |
| Collector temporarily down | Login path behaves properly and telemetry pipeline alerts |
| Flow using external IdP | Context is not assumed to cross third parties |
| Exported data inspection | No codes, verifiers, tokens, cookies, or secrets in spans/logs |

Use test accounts and clients within permitted scope. Drill data needs a lifecycle; do not leave test tokens and personal data lingering in observability stores.

### 11.2 Reconcile at Every Hop

Follow a test request from client span through proxy, server span, and collector. Verify trace ID, parent relationship, service names, and timestamps.

If using custom request IDs, test cases where callers deliberately reuse the same ID across requests. Investigations must still separate requests via proper context and trusted sources.

Announce event–trace correlation only after seeing the linking mechanism work in real data.

## 12. Real-World Scenario

A portal reports logins taking 20 seconds. Initially, operations sees one span starting when the user clicked login and ending when the callback completed, concluding Keycloak is 20 seconds slow.

After separating the observability model:

- Request opening Keycloak's login page took 120 ms.
- The user spent about 14 seconds entering credentials and MFA.
- The external IdP round trip took about 4 seconds, though telemetry could not yet split user time from IdP processing.
- Backend callback code exchange took 180 ms.
- Application API calls and page rendering took the remaining time.

The initial conclusion attributed user interaction time to the server. The new model keeps a login-attempt summary for end-to-end experience while maintaining separate traces for request processing.

In another incident, code exchange spiked to 6 seconds. Traces showed client spans without Keycloak server spans. Propagation tests revealed the proxy stripped headers and Keycloak's sampler kept only a fraction of requests. Access logs showed Keycloak processing was much shorter; the rest required investigating the network/proxy path. Missing spans were insufficient to blame Keycloak slowness.

## 13. Common Design Mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Using trace ID instead of state | Breaks OIDC request correlation protection | Keep protocol mechanisms; correlate observability via server-side records |
| Putting tokens in spans for easy search | Trace store becomes a credential store | Use attempt references and filtered metadata |
| Keeping one span open for minutes waiting on users | Distorts latency readings, complicates sampling | Separate server processing from journey tracking |
| Assuming redirects carry headers automatically | Lost correlation silently | Design multi-trace model and app correlation |
| Merging temporally close events into one trace | Wrong conclusions during retries or multiple tabs | Record confidence levels; prefer state-bound links |
| Trusting Internet sampled flags blindly | Uncontrolled telemetry cost and volume | Enforce policy at edge |
| Using sampled traces as sole audit log | Missing security history | Separate event/audit policies |
| Enabling exporter without testing | Unknown actual fields, spans, and propagation | Test every hop and exported data |

## 14. Practice Exercise

Design observability for an OIDC portal, Keycloak, one external IdP, and two APIs. The portal exchanges codes on its backend, clients can open multiple tabs, and one API calls the second API.

Prepare:

1. A diagram showing HTTP calls that can propagate context directly and redirects that must not assume header propagation.
2. Conventions for request ID, trace ID, login-attempt ID, and retention lifecycle.
3. How verified callbacks link to initiation traces without logging state/codes/tokens.
4. Propagation allowlists at the edge, internally, and toward third parties.
5. Required spans/attributes alongside fields excluded from telemetry.
6. Sampling policy and how error rates are measured from unbiased sources.
7. Test cases for two tabs, failed callbacks, collector disruption, and missing traces.
8. A sample timeline explicitly distinguishing direct links and blind spots.

A satisfactory design connects steps backed by evidence, preserves protocol protections, and honestly exposes where visibility ends. Tracing helps explain request paths; correlation is trustworthy only when each identifier's scope and origin are well understood.