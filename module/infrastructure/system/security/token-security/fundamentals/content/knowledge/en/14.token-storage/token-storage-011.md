# Never Store Tokens in Logs or Analytics

An authentication error occurs when calling an API. To investigate, a developer enables full HTTP request logging, including the **Authorization** header. Immediately, every request's access token lands in centralized logs; from there it can replicate into APM, tracing, log search tools, and analytics platforms. Even when the API uses HTTPS and a validly signed JWT, **a bearer token leaked through logs can still be replayed** while valid.

Worse still: accidentally logging a **refresh token** in a token-endpoint request lets anyone holding that copy attempt minting **new access tokens** in the future. Logging an **OIDC ID token** can expose identity claims inside the JWT payload. Even logging expired tokens—though unusable for API calls—can still expose sensitive personal info retained in observability systems far longer than expected.

**Core principle of this lesson: never store token values or reusable credentials in logs, telemetry, tracing, crash reports, or analytics.** Instead, collect only **minimal, verified, or aggregated metadata** sufficient for operations without turning observability into a second credential store.

This lesson belongs to the **Token storage** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It connects JWT/opaque token lifecycles, access/refresh tokens, OAuth 2.0/OIDC, claims like **iss**, **aud**, and **scope**, issuance, validation, revocation, and preventing stolen or replayed tokens.

After this lesson, you will be able to recognize unintended token leak paths, design **allowlist**-based log/analytics policies, understand redaction limits, select safe audit data, test against leaks, and respond when logs already contain real credentials.

## 1. Why Are Tokens in Logs a Security Incident?

In OAuth 2.0, a **client** uses an access token to reach a **Resource Server**, while refresh tokens are used at the **Authorization Server's token endpoint**. A bearer token is a potent credential: anyone holding the token string can try using it within its granted scopes and validity window unless sender-constraining or extra controls apply.

Logging systems have a totally different access audience from where tokens are meant to exist:

| Where Data Appears | Who or What Can Access It? | Problem If Tokens Are Present |
|---|---|---|
| **Apps and APIs during processing** | Components entrusted to handle the request | Tokens may need to exist briefly for verification |
| **API or gateway logs** | Operations staff, central log stores, search engines | Credentials persist beyond request processing lifecycle |
| **Distributed tracing/APM** | Collectors, tracing backends, monitoring vendors | Tokens cross multiple services or external organizations |
| **Analytics and session replay** | Client-side SDKs, behavioral analytics, dashboards | Credentials and claims mix into product events |
| **Crash reports, debug dumps, support tickets** | Diagnostic tools and support personnel | Copies persist long-term with hard-to-control reach |
| **Log backups and replicas** | Long-term archives, multi-region copies | Deleting live logs does not guarantee every copy vanishes |

**TLS encryption protects transport between endpoints; it does not prevent tokens from being logged after decryption at the client, proxy, or server.** JWT signatures also do not encrypt payloads: anyone holding a standard JWS token can Base64url-decode and read claims without the private signing key.

Consequently, there are **two layers of risk**:

1. **Credential exposure:** active tokens can be replayed to call APIs or mint new tokens.
2. **Information disclosure:** claims, metadata, and personal data remain readable even after the token expires.

Never settle for "logs are encrypted in the database." First and foremost, **keep credentials out of observability pipelines** whenever operations do not strictly require them.

## 2. Map of Places Where Tokens Easily Slip Into Observability

~~~mermaid
flowchart LR
    AS["Authorization Server"] -->|"access/refresh/ID token"| C["Client / BFF"]
    C -->|"Bearer access token"| G["API gateway"]
    G -->|"Bearer access token"| RS["Resource Server"]
    C -->|"refresh grant"| AS
    C -.->|"Console, RUM, analytics"| A["Event collector"]
    G -.->|"HTTP access/debug log"| L["Log pipeline"]
    RS -.->|"Exception, APM, tracing"| L
    AS -.->|"Token endpoint body/response log"| L
    L --> S["Search, alert, retention, backup"]
    A --> S
~~~

One request can produce multiple copies without developers realizing it. Common paths:

**HTTP headers:** **Authorization**, **Cookie**, **Set-Cookie**, and occasionally custom headers holding API keys or session tokens.

**HTTP bodies:** **`grant_type=refresh_token`** requests, **`access_token`**, **`refresh_token`**, **`id_token`** responses, login/OAuth callback bodies, and verbatim debug payloads.

**URLs and queries:** access tokens in query strings are an anti-pattern to avoid. Authorization codes, states, session identifiers, or sensitive parameters can also copy into access logs, browser history, analytics, and referrers if poorly designed.

**Exceptions/debug output:** code logging entire request objects, error responses, HTTP client interceptors, stack contexts, session objects, or token-bearing JSON payloads.

**Browsers:** `console.log`, network instrumentation, session replay, or analytics SDKs auto-capturing URLs, form fields, the DOM, or error breadcrumbs.

**Infrastructure:** reverse proxies, WAFs, service meshes, load balancers, APM agents, OpenTelemetry collectors, message brokers, job workers, API test tools, and support systems. Some log only metadata by default, yet **verbose/debug/record-body** modes alter behavior; verify actual configurations.

## 3. Access, Refresh, ID, and Opaque Tokens: Different Consequences

| Credential Type | Risk If Logged | Logging Rule |
|---|---|---|
| **Bearer access token** | Can call Resource Servers matching audience/scope while valid; replayable | Never log full string or Authorization header |
| **Refresh token** | Can mint fresh access tokens at AS if unrevoked and unconstrained | Never log in token requests/responses, even in debug mode |
| **OIDC ID token** | JWT may hold identity claims; misuse across contexts or data leaks | Never log full ID tokens |
| **Opaque access token** | String hides claims yet remains a live usable credential while valid | Never treat random strings as harmless |
| **JWT access token** | Credential is replayable; JWS payload is readable despite signature | Never log JWTs; never log full decoded payloads |
| **Session cookie / API key** | Session or API privileges can be reused directly | Treat as credentials and strip from telemetry |
| **Authorization code / PKCE verifier** | Can affect exchanging codes for tokens under matching conditions | Never log raw values; codes are short-lived credentials |

**Access token, refresh token, and ID token** classify purpose; **JWT/opaque** describe format and how receivers validate them. Never infer an opaque token is safe to log merely because claims aren't human-readable. Conversely, a validly signed JWT must still be treated as a **bearer secret** whenever used to access resources.

If a token is stolen, **audience** and **scope** constrain where and what it can access, yet cannot stop someone holding the token from replaying it against the **matching** Resource Server. For refresh tokens, client binding, rotation, reuse detection, and sender-constraining reduce risk; they are **never an excuse to permit logging tokens**.

## 4. Do Not Rely Solely on Naive String Blacklists

A common approach logs the whole request and strips fields named **password** or **token**. This easily misses leaks:

- The **Authorization** header does not contain the word "token" in its field name.
- Tokens can hide inside **Cookie**, **Set-Cookie**, custom headers, query strings, nested JSON, or free-form error strings.
- An SDK may rename **accessToken** to **credential**, **auth**, **session**, or **jwt**.
- Exceptions can interpolate tokens into unstructured error messages.
- URLs and raw responses get logged at proxy layers **before** application code runs redaction.
- Tokens get split across fields or re-encoded before reaching collectors.

Prefer an **allowlist**: explicitly permit collecting only **pre-approved non-sensitive fields**, rather than shipping everything and hoping to scrub dangerous parts later.

### Allowlisted Metadata Instead of Raw Request Logs

Example acceptable log event designed with explicit fields:

~~~json
{
  "event": "authz_decision",
  "request_id": "req-example-104",
  "route_template": "GET /orders/{orderId}",
  "result": "denied",
  "reason_code": "INVALID_AUDIENCE",
  "token_kind": "access_token",
  "http_status": 401
}
~~~

This example uses **synthetic values, not real tokens**. Fields such as **token_kind** and **reason_code** must come solely from trusted validation results or server-controlled enums—never copy unverified self-asserted JWT claims directly into logs as fact.

Items **excluded** from logs:

~~~text
Authorization: Bearer <redacted>
Cookie: <redacted>
refresh_token=<redacted>
access_token=<redacted>
id_token=<redacted>
code_verifier=<redacted>
client_secret=<redacted>
~~~

The **`<redacted>`** placeholder is purely illustrative. In practice, the preferred solution is **never emitting credential fields into events in the first place**; redaction serves as defense-in-depth where a system already handles sensitive structures.

### Not All Metadata Is Harmless

**sub**, email, username, tenant ID, **jti**, IP, user agent, and trace IDs can correlate activity or identify users. Never blindly log all claims post-validation merely because those claims were "verified."

When audits legitimately require user attribution, enforce purpose limits, read access controls, retention limits, and export restrictions. For routine metrics, counters keyed by **route template + result + reason_code** usually suffice; avoid attaching user IDs, token IDs, or request IDs as **metric labels** due to sensitivity and high cardinality.

## 5. Layer-by-Layer Defenses Before Logs Are Emitted

| Layer | Controls to Implement | Notes |
|---|---|---|
| **Browser/client** | Never `console.log` tokens; disable auto-capture of sensitive data in analytics/RUM | Check SDKs auto-capturing requests, URLs, DOM, or errors |
| **API Gateway / reverse proxy** | Disable logging raw Authorization/Cookie; log only permitted routes, methods, statuses, and request IDs | Access logs and debug/error logs may have separate configs |
| **Authorization Server** | Never log token-endpoint bodies, token issuance responses, codes, verifiers, or secrets | Refresh tokens usually travel in form bodies rather than Bearer headers |
| **Resource Server** | Audit via metadata and validation outcomes; never log raw tokens or JWT payloads | Use claims only post-verification and minimize data |
| **HTTP clients/interceptors** | Mask sensitive headers and bodies; avoid printing `request.toString` or response dumps | Audit retry, exception, and timeout paths |
| **APM/OpenTelemetry** | Allowlist span attributes/baggage/events; keep tokens out of spans, traces, and breadcrumbs | Sampling reduces copy volume, not per-copy risk |
| **Log collectors/pipelines** | Additional redaction/alerting prior to storage/indexing/export | Never treat as the sole defensive layer |
| **Analytics providers** | Strict event schemas; disable sensitive session replay/autocapture | Review SDKs and data-processing agreements |
| **Storage/backups** | RBAC, tight retention, encryption, access audits, policy-driven deletion | Supplemental protection for data that must persist |

**Stopping leaks at the source** matters because once raw tokens leave the process and hit collectors, deleting them in a UI dashboard **does not guarantee** copies in queues, caches, archives, exports, and backups are gone.

### 5.1. Access Logs and Body Capture

A log entry like:

~~~text
2026-11-23 INFO POST /oauth2/token body=grant_type=refresh_token&refresh_token=<actual-value>
~~~

is unsafe whenever **`<actual-value>`** is a real credential. Especially on token endpoints, never redact only the Authorization header while forgetting **form bodies** or **JSON responses** containing `access_token`/`refresh_token`/`id_token`.

Instead, log:

~~~text
2026-11-23 INFO auth.token_exchange result=denied grant_type=refresh_token reason=INVALID_GRANT request_id=req-example-81
~~~

Even **`grant_type`** should come from an allowlisted/normalized set without dumping malformed raw requests. Never interpolate refresh tokens, authorization codes, or client secrets into exception messages.

### 5.2. Protecting Error Paths Too

Authentication errors frequently prompt developers to turn on verbose debugging—precisely when credentials are most likely to leak. Handlers should emit **safe error codes** such as `INVALID_TOKEN`, `EXPIRED_TOKEN`, `INVALID_AUDIENCE`, `INSUFFICIENT_SCOPE`, or `INTROSPECTION_UNAVAILABLE`, never printing full requests, tokens, sensitive query URLs, or library error strings embedding credentials.

Resource Servers must **fail closed** when tokens cannot be verified, logging only enough reason codes for operations. For instance, a 401 from an invalid issuer never needs the JWT itself or its claims logged.

## 6. Product Analytics Is Not a Credential Store

Analytics teams often ask how many users logged in successfully, where API errors occur, how often refreshes fail, or how many sessions encounter issues. **Every one of these questions can be answered without access tokens or refresh tokens.**

### Unsafe Event Schema

~~~json
{
  "event": "login_completed",
  "access_token": "<access-token-value>",
  "refresh_token": "<refresh-token-value>",
  "id_token": "<id-token-value>",
  "authorization_header": "Bearer <access-token-value>",
  "user_profile": "<entire-profile-object>"
}
~~~

Never ship this schema in production. Tokens are credentials, and full user profiles often hold unnecessary personal data.

### Safer Event Schema

~~~json
{
  "event": "login_completed",
  "auth_flow": "authorization_code",
  "client_type": "browser_bff",
  "result": "success",
  "elapsed_bucket": "500-1000ms"
}
~~~

For refreshes:

~~~json
{
  "event": "token_refresh_result",
  "result": "failure",
  "reason_code": "INVALID_GRANT",
  "client_type": "public",
  "attempt_bucket": "first"
}
~~~

There is no need to send raw **scope**, raw **iss**, raw **aud**, **sub**, or **jti** to general analytics just to count successes/failures. If analyzing by app or issuer is genuinely needed, use **allowlisted logical identifiers**, assess privacy impact, and restrict dashboard access.

### Session Replay and Auto-Capture

Some SDKs capture DOM nodes, network metadata, URLs, form inputs, or breadcrumbs. You must:

1. Verify exactly what the SDK **collects by default** in your installed version.
2. Disable auto-capture or mask sensitive fields; never record screens showing tokens, OTPs, or auth inputs.
3. Exclude **Authorization**, **Cookie**, **Set-Cookie**, token endpoint requests/responses, and credential-bearing error objects.
4. Never pass tokens as **`user_id`**, analytics identifiers, event properties, or URL parameters.
5. Audit data flows to third-party vendors, storage regions, access controls, and retention.

DOM masking alone fails if the SDK still captures URLs, network calls, or console logs. Inspect the **actual serialized payload queued for transmission**, not merely the processed vendor dashboard.

## 7. Tracing, APM, and OpenTelemetry: Observability Without Retaining Payloads

**Traces** capture a request's path across services. They help measure token-validation latency or diagnose introspection/JWKS issues without needing the raw token itself.

### Span Attributes to Include vs. Exclude

| Useful After Evaluation | Never Put in Spans / Baggage |
|---|---|
| Route template, HTTP method, status code | Authorization, Cookie, Set-Cookie headers |
| Component/operation name, elapsed time | Access tokens, refresh tokens, ID tokens |
| Normalized error codes from validator | Authorization codes, PKCE verifiers, client secrets |
| Allowlisted logical issuer name if truly needed | Full JWTs, decoded payloads, JWKS private keys |
| Coarse policy permit/deny outcome | Raw request/response bodies of token endpoints |
| Secret-free Trace IDs and Request IDs | Tokens propagated across services in trace baggage |

**Baggage** in distributed tracing propagates across processes and requests. Never use it to carry access tokens, refresh tokens, or sensitive claims across services. Likewise, **span events** and error stacks can capture raw HTTP objects when auto-instrumentation runs unconstrained.

**Sampling is not redaction.** Lowering trace sampling from 100% to 1% still leaks credentials in that 1% of traces. Strip sensitive fields **before exporting traces**, then configure sampling, retention, and viewer access.

Example targeted log/span attributes:

~~~text
span: orders.get
http.route: /orders/{orderId}
http.status_code: 401
auth.validation.result: denied
auth.validation.reason: invalid_audience
~~~

This illustrates an **internal schema**, not mandatory attribute names for any specific OpenTelemetry release. Never emit raw URL queries or tokens as span attributes. Audit HTTP client/server auto-instrumentation libraries, as header/body capture varies by configuration.

## 8. Java Example: Audit Outcomes, Never Credentials

In Java, never write code like:

~~~java
// WRONG: intentional anti-pattern, never use in real applications.
log.info("Incoming Authorization header: {}", request.getHeader("Authorization"));
log.debug("Request body: {}", rawBody);
log.error("Auth failure, full request={}", request);
~~~

Headers, bodies, and `request.toString()` can all expose credentials. Instead, build a **logging API accepting controlled fields** that never accepts tokens:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class AuthAuditLogger {
    private static final Logger LOG =
            LoggerFactory.getLogger(AuthAuditLogger.class);

    public enum Outcome { ALLOWED, DENIED }
    public enum Reason {
        NONE, INVALID_TOKEN, EXPIRED_TOKEN,
        INVALID_AUDIENCE, INSUFFICIENT_SCOPE
    }

    public void record(
            String requestId,
            String routeTemplate,
            Outcome outcome,
            Reason reason
    ) {
        // Both requestId and routeTemplate must be server-generated
        // or normalized/controlled to contain no arbitrary input.
        LOG.info("authz request_id={} route={} outcome={} reason={}",
                requestId, routeTemplate, outcome, reason);
    }
}
~~~

In this example, the logger **does not accept access tokens, refresh tokens, JWT payloads, request bodies, or HTTP headers**, making accidental credential logging far harder. **Outcome/Reason** are bounded enums. Even so, **`requestId`** and **`routeTemplate`** must be generated or sanitized server-side; never turn raw URLs with query strings, error text, or client-supplied values holding tokens into request IDs.

When recording principals for regulatory audit trails, use only the **principal established after token validation**, with controlled purpose, read permissions, and retention. Avoid logging all claims or raw `Authentication`/`SecurityContext` objects, as libraries may retain credentials inside them.

### Separating Two Logging Points

- **Token validation failure:** the token is untrusted, so log only the **reason code** and minimal infrastructure context. Never log unverified `iss`, `sub`, or `scope` from a failed JWT as ground truth.
- **Authorization decision:** the principal is verified; approved internal identifiers and policy versions may be logged if audits genuinely require them. Raw tokens remain unnecessary.

Never pass third-party library exception messages straight into logs without verifying they omit tokens. Map exceptions cleanly to **application-defined error codes**.

## 9. Should You Log Token Hashes, `jti`, or Last Few Characters?

Operations teams sometimes want to know whether two requests used the same access token. While understandable, avoid turning that into disguised token storage.

**Do not default to the following practices:**

- **First/last few characters:** still discloses part of a credential; does not guarantee uniqueness, and fragments can aid correlation or guessing.
- **Decoded JWT payloads:** no longer a complete bearer token, yet still exposes PII, roles, audience, tenants, and business metadata.
- **Raw `jti`:** not a credential itself in normal designs, yet serves as a cross-request/cross-user tracking identifier needing privacy/security controls.
- **`SHA-256(token)` across all logs:** hashes cannot be used directly as tokens, yet create linkable identifiers; for low-entropy or guessable tokens, plain hashes can also be brute-forced. Never treat "hashed" as automatically harmless.

If correlating events by token is strictly mandatory, a carefully reviewed design can use an **HMAC fingerprint with a separately managed secret server key**, strictly bounding retention and viewer access without retaining raw tokens or treating fingerprints as credentials. Remember that fingerprints remain linkable activity data carrying retention and privacy duties, and the HMAC key itself needs protection.

The **preferred choice** for most operational needs is **safe request IDs/trace IDs, controlled internal session correlation, and validation outcome counters**, rather than tracking raw tokens or token fingerprints across every service.

## 10. Testing to Prove Credentials Never Appear in Logs

You cannot rely solely on a convention that "developers won't log tokens." Test the **actual telemetry pipeline**, especially when adding gateways, APM agents, or analytics SDKs.

### Negative Test Matrix

| Test Input | Where to Inspect | Pass Condition |
|---|---|---|
| Synthetic Bearer access token in Authorization header | API logs, gateway logs, tracing | Contains no token value or full header |
| Synthetic refresh token in token-endpoint form body | AS logs, HTTP interceptors, APM | Contains no refresh token |
| JSON response issuing access_token/refresh_token/id_token | Response debugging/tracing | Contains no raw token response |
| Token in Cookie or Set-Cookie | Proxy, server, and browser telemetry | Contains no sensitive cookies |
| Synthetic token in query parameter | Access logs, analytics, span attributes | Sensitive raw URL query values excluded from collectors |
| Synthetic token inside exception message | Error logs, crash reports | Error mapping emits no credentials |
| JWT payload with fake personal info | Debug decoding, audit logs | Contains no full payload or unnecessary PII |
| Client SDK auto-capturing request data | Analytics collector and session replay | Contains no tokens or auth secrets |
| `401 invalid_token` / `403 insufficient_scope` | Audits/metrics | Safe diagnostic error codes present without tokens |
| Temporarily enabled debug mode | Entire pipeline | Debug mode never disables redaction/allowlists |

### Designing an Automated Leak Test

Use **synthetic sentinel values** dedicated solely to tests, such as:

~~~text
SYNTHETIC_ACCESS_TOKEN_NEVER_EXPORT_01
SYNTHETIC_REFRESH_TOKEN_NEVER_EXPORT_02
SYNTHETIC_ID_TOKEN_NEVER_EXPORT_03
~~~

Send them across every code path receiving credentials while capturing logs, traces, and analytics via mock collectors or test sinks. Assert against both the **raw sentinel strings** and common encodings/transformations your tooling might emit—never check only local stdout.

~~~text
testNoCredentialInTelemetry():
    configureTestLogTraceAndAnalyticsCollectors()

    sendApiRequest(Authorization = "Bearer " + SYNTHETIC_ACCESS)
    sendRefreshRequest(refresh_token = SYNTHETIC_REFRESH)
    emitHandledErrorWithSyntheticCredential()

    exported = collectAllTestTelemetryPayloads()
    assertNoRawOrEncodedSyntheticToken(exported)
    assertExpectedSafeAuthResultEventsExist(exported)
~~~

This is **test pseudocode**, not crypto/signature testing. Its goal is catching leaks through **telemetry collection infrastructure**. Run with synthetic credentials in test environments—never real production tokens. Across multi-environment/multi-region setups, test every export route a request can traverse.

A solid test suite also asserts that **request IDs, route templates, outcomes, and reason codes** remain present for diagnostics; preventing token leaks never requires turning off observability altogether.

## 11. Responding When Tokens Are Found in Logs or Analytics

Suppose an HTTP logging interceptor wrote verbatim **Authorization** headers to central logs for days. This is a **potential credential compromise**, not merely a log formatting bug.

### Step 1. Stop Ongoing Exposure

- Disable or fix raw request/header/body logging at the emitting source.
- Pause collectors, session replay, or offending rules if needed to stop further propagation.
- Never paste real tokens into incident tickets or chats during investigation; reference request IDs and sanitized evidence.

### Step 2. Determine Scope and Impact

- Which credential types were logged: access, refresh, ID tokens, session cookies, authorization codes, or client secrets?
- Which dates, APIs, clients, tenants, and users were affected?
- Did data reach gateway logs, application logs, SIEM, APM, analytics vendors, exports, archives, or backups?
- Who had read, download, or forwarding access? Are there signs of anomalous token use?
- Do sender constraints, short TTLs, or revocation states cap the impact?

### Step 3. Handle Still-Usable Credentials

If **refresh tokens** may have leaked, evaluate revoking those refresh tokens/token families and forcing reauthentication per policy. For active **access tokens**, consider revocation/denylists/state checks or waiting out short TTLs if risk allows; never assume access tokens vanish just because logging stopped. For **session cookies/client secrets**, execute matching invalidation/rotation procedures.

If only bearer tokens leaked into logs, **do not automatically assume the issuer's signing key was compromised**; rotating signing keys has wide blast radius and should follow real compromise evidence or policy. Conversely, if the **issuer or private signing key itself was compromised**, remediate at the root of trust and update all Resource Servers, including JWKS caches.

### Step 4. Control and Remediate Stored Data

- Immediately lock down read access to affected logs/analytics; preserve needed forensic evidence per incident procedures.
- Coordinate with relevant teams and vendors to locate **copies in indexes, queues, caches, exports, archives, and backups**.
- Execute deletion/retention-reduction procedures in line with legal, security, and privacy policies.
- Never declare "all copies deleted" without confirming independent downstream copies and vendor retention.

### Step 5. Verify and Prevent Recurrence

Re-run synthetic-token leak tests across **every log/tracing/analytics pipeline**, verify redaction/allowlists, restrict debug toggles, tighten log access permissions, and monitor for recurring token patterns. Add config checks to code review and deployment gates.

**Revoking tokens does not erase personal data already copied from JWTs into logs.** Credential impact and privacy/data disclosure impact must be handled as **two related yet distinct tracks**.

## 12. End-to-End Example: Orders, Refresh Tokens, and Analytics

Assume:

- **Authorization Server:** `https://auth.example.org`.
- **Orders API:** audience **`orders-api`**, scope **`orders:read`**.
- **Web client:** Authorization Code + PKCE, receiving access tokens and refresh tokens where policy allows.
- **Observability:** API gateway logs, application logs, tracing, and analytics dashboards.

### Unsafe Flow

1. User logs in; analytics SDK records the entire token-endpoint response, including the refresh token.
2. Client calls Orders API; gateway logs the raw `Authorization` header.
3. When the access token expires, an interceptor logs the raw refresh-grant request body for debugging.
4. Resource Server returns 401 and an exception handler logs the decoded JWT payload.
5. All of this flows into centralized logs with broader retention and viewers than token-handling components.

**Outcome:** A short-lived access token leaked via logs, a refresh token stayed exposed far longer, and identity claims persisted even after credential expiration.

### Safer Flow

1. Token responses stay inside authorized handlers; analytics receives only a **`login_completed`** event with outcome and flow type.
2. Gateway logs **route template, status, request ID, and latency**—never Authorization or Cookie headers.
3. Client refreshes at the Authorization Server and emits only **`token_refresh_result`** with an outcome enum, no refresh token.
4. Resource Server verifies issuer, audience, expiration, and scope; audit emits **`INVALID_TOKEN`** or **`DENIED_POLICY`** with no JWT or raw claims.
5. Collectors and dashboards enforce allowlists, access controls, and retention, keeping credentials out of tracing and analytics.

### Useful Metrics Without Tokens

| Operational Question | Metrics / Events to Use |
|---|---|
| Are API auth errors spiking? | **401** rate by route template and reason code group |
| Are token refreshes failing often? | Counts of **`refresh_success`**, **`refresh_invalid_grant`** by allowlisted client type |
| Are JWKS or introspection slow? | Dependency latency histograms, availability, and error codes |
| Is a policy denying too often? | **`permit/deny`** totals by low-cardinality policy identifier |
| Is refresh token reuse occurring? | Dedicated restricted-access security event without raw tokens |

Sensitive security events can route to a tightly access-controlled audit store rather than general commercial analytics. **Focus on observability goals** without hoovering up credentials "just in case we need to debug later."

## 13. Retention, Access Control, and Vendor Responsibilities

Even when collecting only safe metadata, observability systems can hold personal or behavioral data. Define:

1. **Purpose limitation:** which operational need or investigation justifies each field?
2. **Minimization:** can raw URLs become route templates, raw user IDs become cohorts, and raw errors become reason codes?
3. **Access control:** who can read sensitive audits, export logs, adjust sampling, or toggle body capture?
4. **Retention:** how long must each category be kept for operations, security, or legal duties?
5. **Vendors/exports:** do SDKs, collectors, or analytics ship data outside expected boundaries?
6. **Incident response:** can collection be halted, access narrowed, and copies purged upon leak detection?
7. **Change review:** when adding an SDK or enabling debug mode, who checks that tokens cannot enter the new stream?

**Data already written to logs is not "made legitimate" solely by restricting read permissions.** Access controls and at-rest encryption are important defenses, never substitutes for **not collecting credentials at ingestion**.

## 14. Pre-Deployment Checklist

1. **Token handling:** do clients send access tokens only to Resource Servers and refresh tokens only to the Authorization Server?
2. **HTTP logging:** are raw `Authorization`, `Cookie`, `Set-Cookie`, queries, token-endpoint bodies, and responses excluded?
3. **JWT processing:** are decoded payloads, sensitive claims, JWT-containing exceptions, and raw `SecurityContext` objects kept out of logs?
4. **Gateways/proxies:** do access logs, debug logs, WAFs, service meshes, and traffic captures mask sensitive data properly?
5. **Analytics/RUM:** do SDKs auto-capture URLs, network calls, session replays, DOM, or console? Are tokens kept out of event properties?
6. **Tracing/APM:** are spans, baggage, attributes, and error breadcrumbs restricted to an allowlist?
7. **Audit schema:** do logs include request IDs, route templates, outcomes, and reason codes without credentials?
8. **Metadata privacy:** are `sub`, email, tenant, `jti`, IP, and linkable user identifiers minimized?
9. **Token fingerprints:** is token-level correlation truly necessary; if so, are risks, keys/retention, and viewer scope assessed?
10. **Access control:** who can view logs, download exports, access collectors, enable debug mode, or alter pipelines?
11. **Retention:** do logs, traces, analytics, backups, and vendor copies follow defined retention/deletion workflows?
12. **Tests:** are synthetic sentinels tested across every export path, including 401 errors, refresh grants, exceptions, and debug modes?
13. **Incident response:** is there a runbook to halt logging, scope impact, revoke tokens, and purge leaked copies?
14. **Review:** do SDK, framework, or logging config updates require a token-leak review before deployment?

## 15. Self-Assessment Questions

**1. Why shouldn't bearer access tokens be logged when HTTPS is enabled?** HTTPS protects tokens in transit, whereas logs sit past TLS termination and can be viewed or replicated across many systems. Valid bearer tokens can be replayed.

**2. If an opaque token's claims can't be decoded, can it be sent to analytics?** No. Opaque tokens remain usable credentials; unreadable contents do not make them safe to share.

**3. Why is logging a refresh token more dangerous than logging a short-lived access token?** It can mint fresh access tokens while valid, prolonging unauthorized access. Client binding, rotation, or sender-constraining reduce risk without making logs valid storage.

**4. If a token is deleted from the log UI dashboard, can you conclude no copies remain?** No. Queues, indexes, caches, exports, archives, backups, or third-party vendors may still hold copies. Verify through formal procedures.

**5. Does 1% trace sampling replace redaction?** No. A token can still land in the 1% sampled traces. Strip or exclude credentials before export.

**6. Can you log all verified JWT claims because they are trustworthy?** Not recommended. Verified claims often contain personal info and business permissions; log only genuinely required metadata under strict access and retention.

**7. Do auth error-rate metrics need raw tokens?** No. HTTP status, route template, reason code, and counters/histograms normally suffice.

**8. When raw refresh tokens are spotted in logs, is fixing the logging config enough?** No. Assess the scope of leaked copies, who had access, whether credentials remain usable, revoke as needed, and clean up stored/vendor copies.

**9. Should you log token hashes in every log line?** Not by default. Hashes still link requests and carry risks depending on token entropy. If a specific need requires correlation, design a controlled mechanism; prefer request IDs and safe metadata.

**Remember:** **Logs and analytics exist to observe systems, not to store credentials.** Keep access tokens, refresh tokens, ID tokens, session cookies, authorization codes, and auth secrets out of logs, tracing, and analytics. Enforce **allowlists at the source**, relying on request IDs, route templates, error codes, and minimal aggregates; test every export pipeline and maintain an incident runbook for leaks. Token expiration or revocation **does not automatically purge** copies sitting inside observability stores.
