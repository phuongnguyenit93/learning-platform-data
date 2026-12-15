# Tracing Login, Authentication Errors, and Token Issuance

A user reporting “I cannot log in” could be hitting a failure at many points: unable to reach Keycloak, wrong credentials, incomplete MFA, identity provider errors, callback rejected by the application, authorization code exchange failure, or the API rejecting an issued token.

To investigate accurately, you must reconstruct the chain of events from the application to Keycloak and back to the application, while distinguishing what has been proven at each step. This lesson shows how to combine user events, logs, request IDs, traces, and application-side data to find failures without exposing passwords, codes, or tokens.

## 1. Learning Objectives

After this lesson, you can:

- Break down a login flow into stages with separate outcomes and timings.
- Distinguish user authentication, client authentication, code exchange, refresh, and token verification at the resource.
- Combine events, access logs, application logs, and distributed traces according to confidence level.
- Explain the difference between HTTP status, OAuth error, and internal error in events.
- Isolate failures by realm, client, grant type, node, identity source, and change timestamp.
- Preserve sufficient evidence for investigation while avoiding collecting secrets or generating excess sensitive data.

## 2. Flow Map for Tracing

### 2.1 Authorization Code Flow

A typical OIDC flow may include:

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as Application
    participant K as Keycloak
    participant I as IdP or directory
    participant P as API
    U->>A: Login request
    A-->>U: Redirect to authorization endpoint
    U->>K: Authentication request
    K-->>U: Login page or next step
    U->>K: Credentials and MFA per flow
    K->>I: Interact with identity source if any
    I-->>K: Protocol result
    K-->>U: Redirect to callback with code
    U->>A: Callback
    A->>K: Exchange code at token endpoint
    K-->>A: Tokens or OAuth error
    A->>A: Verify result and create app session
    A->>P: Call API with access token
    P->>P: Verify token and permissions
    P-->>A: Allow or deny
```

Directories such as LDAP are usually called server-side. With external IdPs, part of the interaction may occur via the browser and multiple redirects. The diagram above is a general model; do not assume every integration has the exact same number of requests.

Any arrow can fail even while preceding steps succeeded. Specifically:

- Keycloak authenticating the user successfully does not prove the application received the callback.
- The callback reaching the application does not prove the code was exchanged for tokens.
- The token endpoint returning success does not prove the application accepted the ID token.
- The API receiving a token does not prove the principal has permission to perform the operation.

### 2.2 Flows Without Interactive User Login

Client credentials typically involve no browser or user entering a password. The authenticated principal here is the configured client, not an end user performing an interactive login.

Refresh tokens likewise do not repeat all credential entry steps. They use the token and associated state to request new tokens per policy.

Lumping all three together as “login” easily skews metrics and investigations. An expired client secret can cause machine-to-machine tokens to fail while human logins remain normal.

## 3. Different Evidence Sources

| Source | Questions it answers well | Limitations |
|---|---|---|
| User event | Which identity operation Keycloak processed, success or failure | Does not cover every request or errors before/after Keycloak |
| Admin event | Which configuration or admin data changed | Requires configuration and proper permissions; does not replace user events |
| Ingress/proxy access log | Which endpoint requests hit, status, and timing | HTTP success is not always authentication success |
| Keycloak runtime log | Connection, cluster, provider, or internal processing errors | Can be noisy; requires data and log level control |
| Application/client log | Callback, state checks, code exchange, token verification, session creation | Does not see full internal Keycloak processing |
| API/resource server log | Why tokens and permissions were accepted or rejected | Does not re-verify the entire login journey |
| Distributed trace | Which components a request traversed and where time was spent | Does not automatically span across redirects, browsers, and external IdPs |
| Metrics | Error trends, load, latency by group | Not detailed enough to conclude on one specific login |

No single source replaces all others. An effective approach uses metrics to locate anomaly scope, events to understand identity operations, and logs and traces to explain specific requests.

## 4. User Events: Interpreting Outcomes at Each Stage

### 4.1 Commonly Useful Event Groups

Event names and details must be checked against the running Keycloak version. Commonly encountered names in corresponding flows include:

| Operation group | Example success/error events | Interpretation |
|---|---|---|
| User login | `LOGIN`, `LOGIN_ERROR` | Outcome of the login stage recorded by Keycloak |
| Authorization code exchange | `CODE_TO_TOKEN`, `CODE_TO_TOKEN_ERROR` | Outcome of processing code exchange at token endpoint |
| Token refresh | `REFRESH_TOKEN`, `REFRESH_TOKEN_ERROR` | Outcome of refresh operation |
| Client authentication or related client flows | `CLIENT_LOGIN`, `CLIENT_LOGIN_ERROR` | Outcome per grant type and active implementation |

Do not infer from the table that every grant or authentication emits all of the above events. Run a controlled test to see what your actual system version, flow, and listener record.

A successful login event does not mean the entire application journey succeeded. An error event also must be read in context of retries or subsequent steps, rather than treating each event as a unique user.

### 4.2 Storing Events and Exporting Events Are Two Distinct Tasks

At the realm scope, enabling user event storage, choosing which event types to keep, and setting retention affect what data can be viewed or queried later. Listener/export mechanisms affect where events are forwarded.

Do not assume enabling database storage automatically forwards events to a central logging platform. Also do not assume a listener writing logs means the admin UI has complete history in the database.

Check the actual path:

```text
Controlled test operation
    -> Keycloak emits appropriate event
    -> configured storage/listener receives it
    -> collection system neither drops nor truncates required fields
    -> investigator can retrieve it within committed retention
```

If you need to investigate changes to client secrets, redirect URIs, flows, or mappers, use appropriate administrative history as well. Do not enable recording full administrative data representations without assessing whether they might contain sensitive information.

### 4.3 Absence of an Event Is Conditional Evidence

Not finding `CODE_TO_TOKEN` may be because the application did not call the token endpoint. But it could also be because that event type was not saved, the listener failed, data expired, the query used the wrong timezone, or the pipeline is lagging.

Before concluding “the request never arrived,” prove observability coverage is complete and query times are accurate. Use access logs or traces additionally to distinguish no request from no saved event.

## 5. HTTP Status, OAuth Error, and Event Error Are Not the Same Thing

### 5.1 HTTP Status Describes HTTP Protocol Handling

A login page returning HTTP 200 may be displaying a wrong-password message. A 302 redirect may be a normal step. Counting all 2xx/3xx as “successful logins” will produce wrong numbers.

Conversely, the token endpoint may return 400 when a grant is invalid; that is not automatically an infrastructure outage. Distinguish malformed request errors from server errors, while still checking whether valid requests are being rejected due to a bad configuration change.

### 5.2 OAuth Error Is the Contract at the Protocol Boundary

Codes such as `invalid_client`, `invalid_grant`, `invalid_request`, `unauthorized_client`, or `invalid_scope` tell the client the error category per the protocol.

For example, `invalid_grant` may relate to an expired code, a used code, mismatched redirect binding or PKCE, an invalid refresh token, or another state depending on the grant being processed. It is insufficient by itself to conclude the user entered a wrong password.

### 5.3 Internal Details Help Isolate Causes but Need Protection

Events or runtime logs may record more specific error codes, such as credential errors, disabled accounts, or invalid codes. Field names and values depend on flow and version.

Detailed information helps operators investigate; it should not necessarily be returned verbatim to end users. A system may intentionally display a generic message so as not to disclose whether an account exists.

Do not use full `error_description` strings or stack traces as metric labels. They may contain user data, create very high label cardinality, and destroy aggregation capability.

## 6. Correlation: Linking with the Right Identifiers

### 6.1 Identifiers Have Different Scopes

| Identifier | Useful scope | Limitations |
|---|---|---|
| Request ID | One request through proxy or service if propagated properly | Does not automatically persist across multiple redirects |
| Trace ID | Spans belonging to a trace with propagated context | Does not mean the whole login ceremony is one trace |
| Span ID | One operation within a trace | Does not represent a user or session |
| Session ID | A specific session state | May not exist prior to authentication; changes over lifecycle |
| User ID | An account within system/realm scope | One user can log in multiple times concurrently |
| Client ID | Requesting application | Many users and requests share one client |
| Realm ID/name | Identity configuration boundary | Does not identify a single attempt |
| Application attempt ID | A journey managed by the application | Does not automatically appear in Keycloak events without a linking mechanism |

Do not use IP as a definitive identifier for one user. NAT, proxies, mobile networks, and concurrent access mean multiple users can share an IP or one user can change IPs mid-flow.

Before trusting client IP, check the trusted proxy chain and forwarded header handling. Caller-supplied headers are not inherently trusted origin addresses.

### 6.2 Link Confidence Levels

They can be classified as:

- **Direct:** same request/trace context controlled and propagated end-to-end across relevant components.
- **State-bound:** linked via session or application-managed attempt ID, with well-understood lifecycle and scope.
- **Inferred:** close in time, same client, realm, user, or IP, without a direct linking identifier.

Investigation conclusions should reflect this level. Two close events for the same user do not automatically belong to the same login attempt, especially when clients retry or users open multiple tabs.

### 6.3 Linking Across the Browser

An OIDC journey spans multiple HTTP requests and includes time for the user to enter information. The browser does not automatically propagate distributed trace context from an application backend across every redirect to Keycloak and an external IdP.

The application can manage an attempt ID server-side and link it to request/callback state using a designed secure mechanism. Do not turn `state`, `nonce`, authorization codes, or session cookies into public log contents for convenient linking.

Putting a custom identifier into Keycloak events or traces requires a mechanism supported by the version, integration, or provider. Do not assume adding an arbitrary header from the application will automatically attach it to all user events.

Externally received request IDs must be bounded in length, character set, and trust policy; they can be regenerated at the system edge. This prevents log injection, collisions, and callers reusing the same ID to obfuscate evidence.

## 7. Distributed Tracing: Seeing Server Time Without Seeing the Whole Journey Automatically

### 7.1 Check Deployment Capabilities

Keycloak tracing depends on the version, features, configuration, and integrations in use. Before designing dashboards, confirm which spans the deployment can export, which protocol it uses, how collectors are configured, and to what extent logs can correlate with traces.

Do not assume enabling an environment variable automatically creates detailed spans for every LDAP call, custom provider, or external IdP. Generate a test operation and inspect actual spans.

When tracing is active, attach stable resource metadata such as service name, environment, version, and node per platform capabilities. Do not use tokens, passwords, or personal information as resource attributes.

### 7.2 Time Intervals to Separate

| Time interval | Meaning |
|---|---|
| App login initiation to callback | Journey including network, redirects, user interaction, and IdP |
| Single request to Keycloak | Server-side processing time for that specific request and dependencies |
| Waiting on LDAP or external service | Dependency time if directly measured evidence exists |
| Code exchange at token endpoint | Time to call and process the token request |
| Token verification/app session creation | Overhead in client backend or application |
| API call | Post-login resource processing time |

Do not label the entire 25 seconds a user spends entering MFA as “Keycloak processed slowly for 25 seconds.” Conversely, an 8-second token request needs analysis on the server path even though the total user journey may be much longer.

For external IdPs, time between outbound redirect and inbound callback is external round-trip time, which may include user actions. Conclude the IdP is slow only with appropriate telemetry or measurement, rather than attributing that whole interval to a single server call.

### 7.3 Sampling and Blind Spots

If traces are sampled, not seeing a trace for an error does not prove the error did not happen. Event and log pipelines can also experience drops, delays, or rate limits.

You can prioritize keeping error or high-latency traces when the platform supports it, but you must understand sampling at both the head and collector. A tail policy keeping errors cannot retain spans already dropped upstream.

Critical audits and events need separate retention policies. Do not use a small sampled trace set as a full replacement for security event history.

## 8. Normalizing Evidence for Querying

### 8.1 Which Fields Should Be Present?

A useful investigative record typically needs:

- Occurrence time and collection system ingestion time.
- Record source: event, ingress, runtime, application, or API.
- Realm, client, and flow/grant type when determinable.
- Stage: authorization, credential, MFA, callback, code exchange, refresh, or API validation.
- Outcome, normalized error group, and permitted source error code.
- Request ID, trace ID, session reference, or attempt ID if genuinely present.
- Node, version, and deployment location to spot configuration drift.
- Duration at stages that can be measured accurately.

Not every source has every field. User ID may be undetermined when an error occurs before account identification; session ID may not yet be created. Leaving it blank meaningfully is better than filling in a guessed value.

### 8.2 Normalized Record Example

The example below is a **custom-designed collection system schema**, not Keycloak's default log format, and does not assert that Keycloak emits all fields out of the box:

```json
{
  "occurred_at": "2026-11-30T02:10:15.420Z",
  "observed_at": "2026-11-30T02:10:15.870Z",
  "source": "keycloak_user_event",
  "event_type": "CODE_TO_TOKEN_ERROR",
  "stage": "code_exchange",
  "outcome": "failure",
  "realm_ref": "workforce",
  "client_ref": "employee-portal",
  "grant_type": "authorization_code",
  "error_group": "grant_rejected",
  "source_request_ref": "<present-only-if-actually-correlated>",
  "trace_ref": "<present-only-if-exported-and-linked>",
  "node_ref": "iam-node-02",
  "runtime_version": "<exact-version>"
}
```

The pipeline must distinguish directly extracted fields, enrichment fields, and inferred fields. If a request ID is linked via uncertain temporal correlation, note the confidence level rather than presenting it as a direct link.

Do not add raw codes or tokens to records thinking they help search more accurately.

### 8.3 Hypothesis-Driven Querying

Instead of opening all logs and reading from the top, ask specific questions:

- Are errors in one realm only or across all realms?
- Only one client, or all clients using the same IdP?
- Only code exchange, or refresh/client credentials as well?
- Did it start after changing a secret, hostname, flow, or version?
- Only one node or all nodes?
- Did dependency latency increase before errors appeared?

A conceptual query could be:

```text
Source: normalized event store
Time range: 02:00–02:20 UTC
Filters:
  realm_ref = workforce
  client_ref = employee-portal
  stage IN (authentication, callback, code_exchange)
Group by:
  stage, outcome, error_group, node_ref
Order by:
  occurred_at within each reliably linked attempt ID
```

This is a query description, not an existing Keycloak table name or API. Use restricted read permissions and syntax appropriate for the storage platform.

### 8.4 Preventing Double Counting

One action may produce a user event, access log, runtime log, and application log. Counting four records as four failures will skew the error rate.

Similarly, one user may generate multiple attempts and clients may retry. Separate units of measurement: requests, events, attempts, or users. If the pipeline must deduplicate records, use source identifiers when available and appropriate idempotency mechanisms; do not rely solely on timestamps because multiple events can share the same time.

Do not add `LOGIN` and `CODE_TO_TOKEN` counts and call the sum total logins. They measure different stages of a flow.

## 9. Building an Investigation Timeline

Suppose an attempt is managed by the application under internal ID A. Sources provide the following evidence:

| UTC Time | Source | Evidence |
|---|---|---|
| 02:10:00 | Application | Initiated attempt A and sent redirect |
| 02:10:01 | Keycloak Ingress | Authorization request hit endpoint, with its own request ID |
| 02:10:08 | User event | Successful `LOGIN` for corresponding realm/client |
| 02:10:08 | Application | Valid callback belonging to attempt A |
| 02:10:09 | Application and ingress | Token endpoint called, token request's request ID/trace context linked |
| 02:10:09 | User event | `CODE_TO_TOKEN_ERROR` per confirmed linking mechanism |
| 02:10:09 | Application | Token endpoint returned OAuth error; app session not created |

The conclusion that can be drawn is that the user passed the login stage at Keycloak but failed during code exchange. There is not yet enough evidence to conclude whether the specific cause is PKCE, an expired code, or client credentials; you must inspect redacted token request details and related configuration.

Requests across two stages do not need the same trace ID to build a timeline. You need a reliable linking mechanism and must clearly note which links are direct and which are only inferred.

If the `LOGIN` event was only linked by user/client/time, preserve that uncertainty. Do not force every record into the same journey simply because they “look like they match.”

## 10. Workflow for Isolating a “Cannot Log In” Report

### 10.1 Gather Minimal Starting Information

You need approximate time, realm or application address, relevant client, error type seen by user, and support/correlation ID if available. Do not ask for passwords, OTPs, refresh tokens, or screenshots containing codes in the URL.

Convert times to a common timezone and open an appropriate search window. User device clocks may drift; reported time is not necessarily exact request time.

### 10.2 Identify the Last Succeeded Stage

Ask for evidence sequentially:

1. Did the request reach ingress and Keycloak?
2. Was the authorization request valid?
3. Did the user complete credentials/MFA/IdP?
4. Did Keycloak return the callback?
5. Did the application receive and accept the callback?
6. Was the code exchanged for tokens?
7. Did the application accept the tokens and create a session?
8. Did the API accept the token and permissions?

The last proven successful stage narrows the investigation scope. There is no need to raise log levels across the entire system when the error clearly lies in an API's audience check.

### 10.3 Check Changes and Dependencies

Cross-reference the failure timestamp against:

- Upgrades or configuration changes on a subset of nodes.
- Rotation of client secrets, signing keys, or certificates.
- Changes to redirect URIs, hostnames, or proxy handling.
- Changes to authentication flows, MFA, client scopes, or mappers.
- Database, cache, DNS, LDAP, or external IdP errors.
- Overload, connection limits, timeouts, and retries.

Temporal correlation is a clue, not proof of causality. To conclude a change caused the failure, you need an explanatory mechanism and controlled testing or corresponding direct evidence.

## 11. Typical Scenarios

### 11.1 Successful Login Without Successful Token

Symptom: `LOGIN` present, application reports error after callback, no successful code exchange seen.

Investigation directions:

- Did the application actually receive the callback, or was it blocked by DNS, proxy, or routing errors?
- Were state and request bindings verified properly?
- Was the code exchanged twice due to retries or multiple instances processing it?
- Did the redirect URI sent during code exchange match the initial request?
- Did PKCE use the right verifier for that attempt?
- Did a confidential client use the right credentials and authentication method?
- Did the code expire due to slowness or clock skew?
- Does the event pipeline cover the event types being looked for?

Do not reset the user's password when evidence already points to the code exchange step.

### 11.2 Only Client Credentials Failing

Symptom: users log in normally, but a machine-to-machine job cannot obtain tokens.

Check whether the client is allowed to use the corresponding grant, credentials are still valid, authentication method matches, and service account/client permissions are appropriate. Check recent secret rotations and where the application retrieves the secret value.

Do not look for user MFA errors in a flow that has no interactive user.

### 11.3 Token Endpoint Succeeds but API Returns Error

If tokens were issued, shift to client/API evidence:

- Does the issuer match the trusted realm?
- Does the audience contain the target API?
- Can the API find the key from trusted JWKS?
- Is the key cache stale or pointing to the wrong issuer?
- Is the token expired, not yet valid, or checked against a skewed clock?
- Did the application send the access token rather than the ID token?
- Do roles, scopes, and mappings satisfy the operation?

Keycloak does not necessarily generate an error event when an API verifies and rejects a token locally. Seeing no Keycloak error is expected in that case.

### 11.4 Slow Login with LDAP or External IdP

Compare Keycloak request time, measurable dependency time, and user interaction time. Check network connectivity, TLS, connection pools, timeouts, and external system status.

If only a long gap between outbound redirect and inbound callback is visible, user input time cannot yet be separated from IdP processing time. The report should accurately describe measurement limitations.

An event typically reflects the outcome when an operation finishes. A hanging request that has not yet emitted a completion event does not mean the system did not receive it. Traces/access logs and active request counts help fill this blind spot.

### 11.5 Only One Node Generating Errors

Group results by node and version. Check that node's effective configuration, mounted secrets, truststore, providers, clock, cluster membership, and dependency connectivity.

If requests are randomly load-balanced, users may experience intermittent failures. One successful attempt does not rule out a localized node failure. Check the full set of nodes traffic can traverse.

## 12. Protecting Data During Observability

### 12.1 Data That Should Not Be Logged Verbatim

- Passwords, OTPs, recovery codes, and MFA material.
- Authorization headers, session cookies, and client credentials.
- Access tokens, ID tokens, refresh tokens, and SAML assertions.
- Authorization codes, code verifiers, device codes, and similar values.
- Request/response bodies containing credentials or sensitive user data.
- Full URLs, query strings, or referrers that may carry codes and state.
- User attributes unnecessary for investigative purposes.

Filtering must be applied across ingress, applications, runtime, collectors, and support interfaces. Keycloak redacting data does not help if the proxy still writes raw callback query strings into access logs.

Debug-level logs are not inherently safe. When increased detail is needed, limit the component, duration, test subject, and readers; inspect the actual data generated and revert after investigating.

### 12.2 Identifiers Can Also Be Personal Data

User IDs, IPs, session references, and client names may relate to users or organizational structure. Apply role-based access, appropriate retention, and pseudonymization mechanisms where helpful.

Pseudonymization does not mean data is no longer sensitive. If multiple actions of the same person can still be linked, the data continues to require protection.

Do not destroy necessary investigative capability by randomly deleting all identifiers. Design policies specifying which fields are kept, who can view them, how long they are kept, and intended purpose.

### 12.3 Pipeline Integrity and Reliability

Restrict log edit/delete permissions, audit access, and protect transport channels. Monitor delivery errors, queues, ingest lag, dropped events, and retention times.

Synchronizing clocks and storing both occurrence time and receive time helps distinguish “late-occurring event” from “late-arriving pipeline data.” Do not order every timeline solely by ingest time and infer execution order.

## 13. From Isolated Investigations to Continuous Observability

From normalized fields, build metric groups:

| Metric group | Meaning |
|---|---|
| Success/failure by stage | Shows whether errors are in login, code exchange, refresh, or client credentials |
| Token endpoint latency | Tracks token issuance/refresh processing separate from user time |
| Errors by realm/client or integration group | Detects blast radius |
| Errors by node/version | Detects configuration drift and rollout failures |
| Event/log collection health | Alerts when evidence is missing or delayed |
| Synthetic flow results | Tests login behavior and resource calls on a schedule |

Use labels with controlled cardinality. Do not make user IDs, IPs, session IDs, trace IDs, or full error messages metric labels. With many tenants/clients, use an aggregation strategy so time series counts do not grow excessively.

An error ratio must state its denominator. Code exchange failure rate over total code exchanges differs from users unable to log in over total initiated journeys. Server-side event data cannot by itself accurately measure users abandoning the login page.

When alerting, distinguish bad credentials, credential-stuffing behavior, and system errors. However, do not dismiss all 4xx errors as “user error”: rotating a secret wrongly or misconfiguring PKCE can cause valid requests to be rejected en masse.

## 14. Practice Exercise

A portal uses the authorization code flow with PKCE, MFA, and an external IdP. Users report increasing errors after a client configuration change. Overall HTTP metrics still show most requests returning 200 or 302.

Create an investigation plan including:

1. A diagram of stages requiring evidence.
2. User events, application logs, ingress logs, and traces to inspect.
3. How to link callbacks with token requests without logging raw codes, state, or tokens.
4. Queries distinguishing successful login with failed code exchange from successful token with API rejection.
5. How to verify the pipeline so you do not draw wrong conclusions from missing events.
6. A list of data to redact and log read permissions to grant.
7. A timeline table clearly marking direct links and inferred links.
8. Metrics to add to catch the same class of failure next time.

A good investigation outcome pinpoints the last succeeded stage, the failed stage, the linking evidence between them, and remaining limitations. Conclusions must be specific enough to fix the right component without turning the observability system into a storage site for passwords and tokens.