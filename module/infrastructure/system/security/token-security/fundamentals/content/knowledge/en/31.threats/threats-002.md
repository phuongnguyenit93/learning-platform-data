# Token Leakage via Logs

An **access token**, **refresh token**, **session cookie**, or OAuth credential can be protected by TLS in transit and encryption at rest, yet still be exposed by a single log line:

```text
DEBUG outgoing request:
GET https://orders.example.test/v1/orders
Authorization: Bearer ACCESS_TOKEN_TEST_ONLY_DO_NOT_USE
```

If this were a real token, anyone with log read access—support engineers, analytics systems, observability vendors, compromised CI accounts, or attackers obtaining log copies—could **copy the credential and reuse it**. For a **bearer access token**, possession is generally enough to call APIs within the `aud`/`scope`/`exp` permitted by the resource server. For a **refresh token**, the consequences can be more severe and longer-lived: an attacker can attempt to request new access tokens from the authorization server (AS) if required bindings or reuse-detection controls are missing.

**Core rule:** *tokens and credentials are not observability data; they are secrets or security assets that must be excluded from logs, traces, metrics, crash dumps, support tickets, and observability exports.* Do not merely "mask part of a JWT so it looks nice": design systems to **avoid collecting raw credentials in the first place**.

```mermaid
flowchart LR
    C[Client / Browser / Service] -->|Authorization: Bearer| GW[Gateway / WAF]
    GW --> APP[Java / Spring API]
    APP --> OUT[Downstream API]
    GW -. unsafe HTTP logging .-> COL[Log / Trace Collector]
    APP -. exception / debug / MDC .-> COL
    OUT -. HTTP wire debug .-> COL
    COL --> SIEM[Search / APM / SIEM]
    SIEM --> EXP[Dashboards / Export / Backups / Support]
    EXP -. leaked token .-> ATK[Attacker or overprivileged reader]
    ATK -. credential replay .-> APP
```

TLS provides no protection if a token is printed **after TLS termination** at a gateway or service. A strongly signed JWT does not stop the credential from being replayed verbatim. An encrypted JWE payload also does not automatically prevent **replaying the raw bearer ciphertext token**. Therefore, preventing log leakage is an independent part of the **token lifecycle** and must be tested alongside OAuth 2.0/OIDC, token storage, audience, scope, and revocation.

This lesson belongs to the **Threats** chapter, topic **"Token Leakage via Logs"**, of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The module scope covers understanding token trust models and lifecycles, distinguishing JWT/opaque and access/refresh tokens, applying them in authentication, authorization, and OAuth 2.0/OIDC; issuing, validating claims/scopes/audience, storage, revocation, and preventing token theft or replay. This lesson focuses on **how credentials enter logs, how to prevent it, how to detect it, and how to respond when logs already contain real tokens**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a **bearer token in logs is equivalent to a copyable credential**, even for signed JWTs or encrypted JWEs.
2. Identify high-risk data: `Authorization`, `Cookie`, `Set-Cookie`, refresh tokens, authorization codes, PKCE verifiers, client secrets, ID tokens, and token endpoint responses.
3. Map **data flows** through gateways, servlet filters, interceptors, HTTP clients, APM, OpenTelemetry, tracing, CI/CD, log collectors, data lakes, and backups.
4. Distinguish the risks of **access token theft**, **refresh token theft**, **session cookie theft**, **ID token disclosure**, and **client credential leaks**.
5. Design **log allowlists**, field-level minimization, structured logging, pre-ingestion sanitization, retention, access controls, and safe correlation identifiers.
6. Recognize anti-patterns in Java/Spring: `request.getHeader("Authorization")`, `log.debug("{}", request)`, response body logging, wiretap, and exception-to-string.
7. Apply illustrative Java/Spring code for **secret-free request metadata logging**, HTTP client filters logging only status/method, and error handling that never returns raw tokens.
8. Test **synthetic canary tokens**, log sinks, traces, metrics, incident exports, and "no tokens in logs" as a security invariant.
9. Execute an incident runbook when logs expose credentials: **contain → identify → revoke/rotate → invalidate sessions/grants → investigate usage → remediate pipeline → verify**.
10. Combine TTL, scope, audience, DPoP/mTLS, refresh rotation, and revocation to **reduce blast radius**, without using them as excuses to skip log leak prevention.

## 2. Why Are Tokens in Logs a Security Problem?

### 2.1. Bearer Means Anyone Holding the Token Can Try to Use It

OAuth 2.0 bearer-token usage (RFC 6750) relies on the party holding an access token **presenting** it. The resource server decides authorization based on issuer/trust, audience, expiry, scope, grant state, and other rules. If an attacker holds the same bearer token string, the signature does not distinguish the attacker from the legitimate client.

```text
Normal request:
  Legitimate client --Bearer T--> Orders API

Log leak:
  Orders API or gateway --"Authorization: Bearer T"--> Log store
  Unauthorized reader --copy T--> Replay to Orders API

Unless additional controls block replay:
  same token T, same cryptographic signature, same claims.
```

**Important caveat:** Not every exposed token will succeed on replay: it might already be expired, revoked, restricted by audience/scope, require a DPoP/mTLS proof, or be blocked by anomaly policies. However, the possibility that a token might no longer work **does not make logging credentials acceptable**.

### 2.2. A JWT Payload Is Not Secret Just Because It Is Base64url

A JWS-formatted JWT typically looks like:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

The payload can contain `sub`, `aud`, `scope`, `tenant_id`, timestamps, or system-inserted PII. The signature detects tampering when verified, **it does not encrypt the contents**. A log reader can harvest both **a replayable credential** and **metadata/PII**.

Do not log "only the first two parts" of a JWT: the header and payload can still disclose identity, permissions, tenants, and key IDs; stripping the signature is not an adequate privacy policy.

### 2.3. An Encrypted JWE Is Still a Bearer Token

A JWE can hide claims from anyone lacking the decryption key, but if the API accepts **the raw compact JWE** via `Authorization: Bearer`, an attacker does not need to decrypt it to replay it. **Encryption at rest or in-token confidentiality does not replace credential redaction.**

### 2.4. Refresh Tokens Can Extend the Attack Window

A refresh token is sent to the **AS token endpoint** to obtain new access tokens; it typically demands stricter protection than an access token due to its lifetime/renewal capability. If logs contain a refresh token, an attacker can attempt to use it before expiration or revocation. Rotation/reuse detection can help detect or block abuse depending on client binding and AS policy, yet **never guarantees a leak is harmless**.

### 2.5. One Log Event Easily Spawns Many Copies

```text
Application stdout
  -> container log driver
  -> node daemon / log sidecar
  -> collector with persistent queue
  -> central log index
  -> APM trace attachment
  -> dashboard saved search
  -> exported CSV / ticket attachment
  -> object-storage backup
  -> disaster-recovery replica
```

Deleting a line from a dashboard **does not mean** the credential is gone from all other systems. This directly impacts **incident scope, containment, deletion/retention, and auditing**.

## 3. Credential Classification and Consequences When Logged

| Data | Where Does It Commonly Appear? | Risk When Exposed | Safe to Log? |
| --- | --- | --- | --- |
| **Bearer access token** | `Authorization` header, SDK debug, proxies | API replay to matching audience while valid | Never log raw token |
| **Refresh token** | Token endpoint request/response, DB debug | Minting new tokens; long-lived session/grant compromise | Never log raw token |
| **ID token** | OIDC callback/token response, RP session | Identity claims/PII leak; token confusion in flawed RPs | Never log raw token |
| **Authorization code** | OAuth redirect callback `?code=...` | Exchangeable for tokens if PKCE/client binding is weak | Never log raw code or callback URL |
| **PKCE code verifier** | Client storage, token endpoint form | Weakens code interception protection if leaked alongside code | Never log verifier/challenge transaction secrets |
| **Client secret / Basic auth** | Token/introspection endpoints, configs | Impersonating confidential client within allowed scope | Never log |
| **`private_key_jwt` assertion** | OAuth client authentication | Short-lived credential replayable if AS controls are weak | Never log assertion |
| **Session cookie** | `Cookie`/`Set-Cookie`, browser | Session hijacking/replay if unbound | Never log |
| **API key / mTLS private material** | Headers/config/TLS setup | Service/API impersonation | Never log |
| **DPoP proof JWT** | `DPoP` request header | May aid replay within bound window if captured with token; leaks metadata | Never log raw proof |
| **Signed JWT payload/claims** | Debug serialization, exceptions | PII/tenant/scope leakage, correlation risk | Never log raw; use allowlisted metadata |
| **JWE ciphertext** | HTTP logs, APM | Replay of encrypted bearer token | Never log raw |
| **Token fingerprint (HMAC)** | Safe audit if strictly needed | Can create a stable cross-event identifier | Log only under policy with key/retention controls |

**Note:** The PKCE `code_challenge` is generally sent publicly in the authorization request, unlike the secret `code_verifier` used at token exchange. Still, the authorization request URL contains `state`, client identifiers, redirect context, and potentially sensitive parameters; avoid logging full URLs merely because some fields are public.

### 3.1. ID Tokens and Access Tokens Are Not Interchangeable

An OIDC ID token serves the RP verifying login; an OAuth access token serves RS authorization. **An ID token is not a Bearer credential for calling business APIs under standard profiles**, yet leaking an ID token remains a privacy/security incident. If an RS/RP mistakenly checks only the signature while skipping `aud`/`typ`, cross-JWT confusion can worsen the impact.

### 3.2. Sender-Constrained Tokens Do Not Remove the Need for Redaction

DPoP/mTLS-bound access tokens reduce replayability when an attacker obtains only the access token **without the private proof key/certificate**. However:

- Logs sometimes capture **both the token and the DPoP proof** in the same event.
- A compromised workload may possess key material or proof-signing access.
- DPoP `htu`/`htm`/`ath`/`iat`/`jti`/nonce or mTLS `cnf` checks must still be implemented properly.
- Leaks still disclose metadata/PII and create other attack opportunities.

**Therefore, sender-constraining is defense-in-depth, not a license to write tokens into logs.**

## 4. Threat Model: Who Can Read Logs?

In system design, treat logs as **a secondary data system** with far more consumers than the production database.

| Actor | Capability | Why Logged Tokens Are Dangerous |
| --- | --- | --- |
| Support engineer | Views dashboards, searches request IDs | May inadvertently copy tokens into tickets/chats |
| Developer | Views dev/prod traces per access | "Print request" debugging scatters secrets |
| CI/CD runner | Captures stdout from tests/builds/deploys | Artifacts/traces persist long and have broad access |
| APM/SIEM vendor/operator | Receives events/traces | Shared responsibility, retention, and access outside the app |
| Compromised log collector | Reads spools, queues, tokenized payloads | Harvests large volumes of bearer credentials |
| Attacker with read-only log access | Lacks DB/KMS/AS access | Can still replay still-valid tokens |
| Insider with export rights | Extracts CSV/JSON, sends emails | Expands secret storage footprint |
| Application/infra admin | Enables DEBUG/wiretap | Accidentally logs inbound/outbound tokens |
| Malicious external client | Controls headers/paths/bodies in requests | Log injection, data pollution, DoS; can force logging other credentials via errors |

### 4.1. Assets to Protect

1. Raw bearer values and refresh token family credentials.
2. Confidential client credentials and cryptographic proof keys.
3. User/session identifiers, PII, authentication context, and tenant affiliations.
4. Token grant/consent state and ability to mint new tokens.
5. Integrity of incident/audit logs and tracing processes.
6. Retention/access/export policies across all log copies.

### 4.2. Typical Incident Flow

```mermaid
sequenceDiagram
    participant U as Legitimate Client
    participant API as Resource Server
    participant LOG as APM / Central Log Store
    participant X as Unauthorized Log Reader
    U->>API: GET /orders + Bearer T
    API->>LOG: Debug logs full HTTP headers, including T
    X->>LOG: Read/export event containing T
    LOG-->>X: Captured bearer T
    X->>API: Replay Bearer T before expiry/revocation
    API-->>X: Response if token and policy still allow
```

No assumption that the attacker broke TLS or SHA/RSA is needed. **Log read permission becomes an access path that bypasses credential authentication**—a trust-boundary failure.

### 4.3. Blast Radius Varies Widely

Impact depends on:

- **Token type:** access vs. refresh vs. ID vs. cookie vs. client credentials.
- **TTL:** remaining time until `exp`, and whether refresh capability exists.
- **Issuer/audience:** which API and AS the token targets, and whether the RS checks `aud`.
- **Scope/roles:** `read` vs. `write`/admin, and whether resource-level authorization is strict.
- **Sender binding:** whether DPoP/mTLS is actually verified.
- **Revocation awareness:** whether the RS uses introspection/denylists/grant versions or offline JWT validation.
- **Log read permissions and retention:** single event vs. many copies, and who has access.

**Never conclude "the token expired so no investigation is needed"** when logs contain refresh tokens/client secrets or when pre-expiry exposure has not been ruled out.

## 5. Map of Where Tokens Enter Logs

### 5.1. Gateways, Reverse Proxies, WAFs, and Load Balancers

Proxies routinely log request metadata (method, path, status, client address). Certain configs or debug extensions may log:

- `Authorization` and `Proxy-Authorization`.
- `Cookie`/`Set-Cookie`.
- Full URLs containing `?access_token=...`, `?code=...`, `?state=...`.
- Request/response bodies when inspection is enabled.
- Headers returned by the AS/token endpoint.
- Rewritten URLs or forwarded headers.

**Do not assume** every proxy logs `Authorization` by default or never logs it; **check the actual configuration**. It is safer to **log route templates or secret-stripped paths** rather than full query strings.

### 5.2. Java/Spring Applications

Common leak points:

```java
// ANTI-PATTERNS — never use these in production.
log.debug("headers: {}", request.getHeader("Authorization"));
log.debug("request: {}", request);
log.info("token response: {}", tokenResponse);
log.error("OAuth failed: " + exception.getMessage());
log.info("request DTO: {}", loginOrRefreshRequest);
log.debug("outgoing HTTP: {}", clientRequest);
```

Risk increases when DTOs have auto-generated `toString()` methods (records/Lombok/data classes), exception messages embed URLs/headers/bodies, or an HTTP client interceptor logs entire requests/responses.

### 5.3. OAuth Authorization Endpoint and Callbacks

The OAuth Authorization Code flow typically redirects the browser to a callback with `code` and `state` in the query string (or per profile/response mode). Web server access logs recording full URIs can capture the **authorization code**; browser history, diagnostics, and referrers also require protection.

**PKCE S256 and one-time codes** reduce exploitation of an isolated authorization code, but do not replace a no-code-logging policy and do not fix leaks if `code_verifier`/client credentials are also exposed.

### 5.4. Token Endpoint Request/Response

The OAuth token endpoint typically uses `application/x-www-form-urlencoded`, with fields such as:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_CREDENTIALS_TEST_PLACEHOLDER

grant_type=refresh_token&refresh_token=REFRESH_TOKEN_TEST_ONLY
```

If an interceptor logs the **request body**, `refresh_token` leaks. If a response logger prints the JSON token response:

```json
{
  "access_token": "ACCESS_TOKEN_TEST_ONLY",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "REFRESH_TOKEN_TEST_ONLY"
}
```

**All values above are placeholders**, not usable credentials. In production, **never log raw request/response bodies of the token endpoint**, even at DEBUG/TRACE.

### 5.5. Outbound HTTP Clients and Retries

`RestTemplate`, `RestClient`, `WebClient`, Feign, Apache HttpClient, OkHttp, or Reactor Netty may have debug interceptors/wire loggers attached. When a client calls a downstream API with an access token, logging request headers/bodies can print `Authorization: Bearer`. Retry/error handlers may also capture the request inside exceptions.

### 5.6. Telemetry and Asynchronous Processing

Credentials can enter:

- OpenTelemetry span attributes/events, exemplars, baggage, or instrumentation hooks.
- Traces stored in APM and sampled "failed requests."
- MDC/thread context propagated across asynchronous callbacks, queues, and batch jobs.
- Dead-letter queues or Kafka/RabbitMQ message dumps when payloads carry tokens.
- Server-side exception reports and crash/heap dumps.
- Browser consoles, frontend error trackers, and mobile crash reports.
- Shared pipeline exports and dashboards.

**Never treat trace IDs or request IDs as secret storage.** Correlation identifiers must be generated/validated per policy, never by reusing raw tokens.

## 6. Specific Anti-Patterns to Recognize

| Anti-Pattern | Short Example | Why It Is Wrong | Replacement |
| --- | --- | --- | --- |
| **Log all headers** | `log.info("{}", headers)` | Contains Authorization/Cookie/API keys | Allowlist method/status/route |
| **Log full request URI** | `request.getRequestURL()+"?"+query` | Contains code/token/query secrets | Query-free route template |
| **Log token response** | `log.debug("{}", oauthTokenResponse)` | Access + refresh tokens | `token_issued` event + safe metadata |
| **Log default DTO** | `log.info("{}", refreshRequest)` | `toString` contains refresh token | Safe DTO projection/event |
| **Log JWT claims** | `log.info("{}", claims)` | PII/scope/tenant exposure | Allowlist policy-safe fields |
| **Enable wiretap in production** | HTTP client full frames | Captures headers/bodies | Disabled/payload-redacting instrumentation |
| **Log arbitrary exception messages** | `log.error("{}", ex.getMessage())` | Message may hold URL/token | Safe error code + restricted stack if sanitized |
| **Put token in MDC** | `MDC.put("token", token)` | Spreads to every log in the request | MDC holds only safe correlation IDs |
| **Put token in OpenTelemetry baggage** | `baggage.put("auth", token)` | Baggage propagates across services | Baggage holds only low-sensitivity allowlisted values |
| **Mask only after first 5 chars** | `eyJhb...` | JWT claims may remain exposed; partial tokens carry risk | Never log credentials |
| **Rely only on end-of-pipeline regex** | Replace post-ingestion | Raw secrets already passed through collector/queue | Prevent collection + source redaction |
| **Treat deleting one dashboard as done** | Delete search result | Spools/exports/backups still exist | Full incident scope/remediation |
| **Print token to correlate requests** | `log.info("token={}", token)` | Turns logs into a secret store | Random request/transaction ID |
| **Log raw error response body** | `log.error("{}", responseBody)` | OAuth errors may contain sensitive fields | Error category/status only |
| **Log secrets on failed auth** | `invalid JWT: {}` token | Attackers can force bulk logging | Count/reason code, no raw input |

## 7. Designing Safe Logging from the Ground Up

### 7.1. "Log Allowlist" Beats "Redact Denylist"

**Default policy:** Only log fields with a clear observability purpose that contain no credentials. Example:

```json
{
  "event": "api_request_completed",
  "request_id": "req-test-7d3",
  "http_method": "GET",
  "route_template": "/v1/orders/{orderId}",
  "status_code": 200,
  "duration_ms": 42,
  "auth_result": "valid",
  "resource_ref": "orders-api"
}
```

This event contains **no** `Authorization`, `Cookie`, raw URL query, user token, or response body. The route template comes from **trusted routing metadata**, rather than copying paths with arbitrary IDs/tokens. `request_id` must be generated or validated/canonicalized; attacker-controlled correlation IDs can also cause log injection and high-cardinality noise.

### 7.2. Review Field Policies Like an API Contract

| Field | Loggable? | Notes |
| --- | --- | --- |
| Event name, service, deployment version | Usually yes | Verify no secrets in version/env strings |
| HTTP method | Yes | Normalized method |
| Route template | Yes if trusted | Never raw path/query |
| Status code, latency, error category | Yes | No raw exception message containing tokens |
| Correlation/request ID | Yes if safe | Random/trusted, bounded length/charset |
| JWT issuer ref | Yes if mapped trusted | Use registry ID, not arbitrary `iss` string |
| Token type | Yes if policy allows | `access`/`refresh`/`id`; never raw JWT |
| Scope/roles | Restricted | Can be sensitive and high-cardinality; consider categories |
| Subject/user ID | Needs privacy review | Pseudonymous internal ref if needed |
| `jti` | Restricted | Stable credential identifier; unnecessary on every request |
| `kid` from unverified token | Not directly | Log only normalized trusted key ref when needed |
| Bearer/refresh/ID token, cookie, code | **No** | Credentials |
| Full headers, full URL, request/response body | Default **no** | May contain credentials/PII |
| Raw stack trace/exception message | Per policy | Scrub at source; never embed requests/tokens in messages |

### 7.3. Safe Correlation Without Knowing the Token

```text
Request starts:
  generate request_id
  attach request_id to trusted request context

Log events:
  request_id + route + status + safe error category

Cross-service trace:
  use trace_id/span_id from tracing protocol
  never use bearer value as trace_id/baggage
```

If correlating **a specific token** across issuance and revocation is needed in an authorized security system, consider a dedicated AS-issued **token reference** or a **keyed HMAC fingerprint** restricted to security telemetry, with a separate short-lived rotated key, TTL, access reviews, and protections against cross-system linkage. **Do not default to logging `SHA-256(token)` on every request**: while a digest is hard to invert for high-entropy tokens, it still creates a stable identifier with privacy/correlation issues, and low-entropy strings can be guessed.

### 7.4. Avoid "Masking as the Sole Control"

Redaction/masking can serve as **defense-in-depth** when a system must log structured requests due to contractual requirements. However:

1. Masking rules often miss capitalization variants, nested JSON, URL-encoding, custom headers, and framework internals.
2. If masking runs at the collector, **app stdout and transport have already seen the raw token**.
3. Buggy regexes can miss matches or leave large substrings exposed.
4. For JWE/JWS, masking only the signature or trailing characters still leaves risk.
5. Exceptions, crash dumps, and manual exports can bypass the logging pipeline.

**Prioritize preventing secret collection at the source**, then layer collector/sink redaction as an extra guard.

## 8. Log Store Governance and Data Lifecycle

No Java configuration fixes an overprivileged SIEM account that can export millions of logs unchecked. You need:

- **Least privilege:** separate roles for technical event reading, security auditing, and export/admin.
- **MFA/SSO**, short-lived admin sessions, and access reviews for dashboards/log APIs.
- **Encryption in transit and at rest** for log pipelines, collector queues, and backups.
- **Bounded retention** per audit/legal/security policy; do not retain logs forever by default.
- **Access/export auditing**, alerting on bulk downloads or unusual reads.
- **Multi-stage DLP/secrets detection**, while avoiding forwarding raw leaked tokens to less-trusted destinations.
- **Isolation** across dev/test/prod, across tenants, and between business and security telemetry.
- **Deletion/remediation plans** for indexes, object stores, queues, cached views, exported files, and replicas within system limits.
- **Controlled incident evidence preservation**, avoiding deleting forensic trails contrary to legal/audit policy.

### 8.1. Shared Responsibility

With hosted APM/SIEM services, understand who can view the data, which region stores it, contractual retention, subprocessors, backup deletion, and how incident exports are governed. Never assume "we use a major vendor" makes passing raw bearer tokens acceptable.

### 8.2. What If Request Bodies Must Be Logged for Business Audit?

Log only a **designed safe projection**, such as a validated `order_id` and business event `order_created` under access controls. Never log raw HTTP bodies or entire DTOs, as bodies may hold `access_token`, `refresh_token`, `client_secret`, passwords, PII, or user data.

### 8.3. Logs Can Also Be Injected

Untrusted headers, URLs, or error strings may contain newlines, control characters, or forged JSON/log formatting causing **log injection**. Never insert arbitrary request data into event/metric labels. When user input must be audited, sanitize/escape and bound its length per policy—and **never log credentials**.

## 9. Java/Spring: Request Logging Without Authorization

Example servlet filter using **only method/status and a newly generated request ID**, without reading headers, query strings, bodies, paths, cookies, or tokens:

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public final class SafeHttpMetadataLoggingFilter
    extends OncePerRequestFilter {

    private static final Logger LOG =
        LoggerFactory.getLogger(SafeHttpMetadataLoggingFilter.class);

    @Override
    protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain
    ) throws ServletException, IOException {
        String requestId = UUID.randomUUID().toString();
        long started = System.nanoTime();

        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedMs =
                (System.nanoTime() - started) / 1_000_000L;
            LOG.info(
                "http_request request_id={} method={} status={} duration_ms={}",
                requestId,
                request.getMethod(),
                response.getStatus(),
                elapsedMs
            );
        }
    }
}
```

**Illustrative limitations:** the request ID is not returned or propagated to callers in this example; for real tracing, use a **normalized and validated** request/trace ID source. Filters can behave differently during async/error dispatches; status/duration may be incomplete for asynchronous responses. This filter **does not stop other filters/frameworks from logging tokens**. If route templates must be logged, retrieve them from resolved trusted routing metadata—never read raw `request.getRequestURI()`/`getQueryString()`.

### 9.1. Why Not Log `request.toString()`?

Some `toString()` implementations print only the class name; some wrappers/interceptors serialize headers/bodies. **Never rely on the accidental implementation detail** that "it doesn't print tokens right now." Allowlist logging guarantees that even if a library changes behavior, events remain credential-free.

### 9.2. `SecurityContext` Is Not Something to Serialize

Spring Security `Authentication`/`JwtAuthenticationToken` objects can hold tokens/claims in certain forms. Avoid:

```java
// WRONG: can expose sensitive authentication details.
log.debug("security context = {}",
    org.springframework.security.core.context.SecurityContextHolder
        .getContext().getAuthentication());
```

If auditing is needed, emit a **dedicated event with an allowlisted issuer reference, auth result, and safe principal reference** after privacy review; never `toString()` the principal or serialize claims.

### 9.3. Do Not Call `getInputStream()` Just to Log

A filter reading the request body for logging can:

- Leak `refresh_token`/`client_secret`/passwords.
- Consume the request stream, breaking controllers.
- Capture binary data, PII, or embedded JSON tokens.
- Cause memory amplification on large requests.

Never attach body-capture logging to authentication/token endpoints. When a business audit genuinely needs payload data, create a **safe projection after validation**.

## 10. HTTP Client Logging: Clean Inbound Still Leaks Outbound

A common mistake is fixing only the inbound servlet filter. When an API calls a downstream resource server with an access token, an HTTP client interceptor/logger may print the **outbound `Authorization` header** or AS responses.

### 10.1. Spring WebClient: Log Only Method and Status

Reactor `WebClient` example with `ExchangeFilterFunction`:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import org.springframework.web.reactive.function.client.WebClient;

public final class SafeWebClientTelemetry {
    private static final Logger LOG =
        LoggerFactory.getLogger(SafeWebClientTelemetry.class);

    public static ExchangeFilterFunction metadataOnly() {
        return (request, next) -> {
            long started = System.nanoTime();
            return next.exchange(request)
                .doOnNext(response -> LOG.info(
                    "outbound_http method={} status={} duration_ms={}",
                    request.method().name(),
                    response.statusCode().value(),
                    (System.nanoTime() - started) / 1_000_000L
                ))
                .doOnError(error -> LOG.warn(
                    "outbound_http_failed method={} error_class=transport",
                    request.method().name()
                ));
        };
    }

    public static WebClient newClient() {
        return WebClient.builder()
            .filter(metadataOnly())
            .build();
    }
}
```

**Note:**

- The filter **does not log** `request.url()`, headers, cookies, bodies, or exception messages.
- Do not accidentally log `/oauth2/token` or introspection response bodies when adding other filters.
- Measuring latency in reactive pipelines has specific semantics (subscription/retry/cancellation); this snippet illustrates a **safe logging surface**, not a comprehensive reactive latency profiler.
- `doOnError` avoids printing raw throwables; useful error classification still belongs in a controlled layer.
- Other HTTP clients (Feign, OkHttp, RestClient, RestTemplate, Apache HttpClient) have their own wiretap/DEBUG mechanisms; inspect **each client's** logging configuration.

### 10.2. Avoid Logging Token Endpoint Response Bodies

Wrong:

```java
// ANTI-PATTERN: access/refresh/ID tokens may be inside the response.
log.debug("oauth token endpoint returned {}", tokenResponseBody);
```

Replace with:

```java
log.info(
    "oauth_token_exchange grant_type={} status={} error_class={}",
    "authorization_code",
    200,
    "none"
);
```

This is an illustrative event using test constants. In practice, grant type and status should come from **trusted control flow**, never from dumping the request body; never log authorization codes, PKCE verifiers, `client_secret`, assertion JWTs, or token responses.

### 10.3. Especially Dangerous Debug Modes

- `curl -v`, HTTP wire logs, `trace logging`, or packet captures at TLS termination points.
- Feign `Logger.Level.FULL` on OAuth clients if it records request/response headers/bodies.
- Reactor Netty `wiretap` or logging hooks capturing byte frames.
- Apache HttpClient wire/header logging at DEBUG.
- Custom `RestTemplate` logging interceptors reading bodies/headers.
- Client retry libraries logging contexts containing `HttpRequest`/`HttpResponse`.

**Never assert** that every framework logs bearer tokens by default; the risk arises when configurations, plugins, middleware, or application code capture too much data. Security reviews must inspect **the exact deployed versions and configurations**.

## 11. Spring Security and OAuth-Specific Logging

### 11.1. Resource Server: Authentication Failures Must Not Print Tokens

A `JwtDecoder` or introspection component may report an invalid token. Never write:

```java
// WRONG: writes the credential to logs when verification fails.
try {
    jwtDecoder.decode(bearerValue);
} catch (Exception ex) {
    log.warn("rejected token={} cause={}", bearerValue, ex);
    throw ex;
}
```

Since attackers can send thousands of arbitrary tokens, this code turns logs into an **attacker-controlled byte sink**, while also logging real tokens whenever legitimate clients err.

Right in principle:

```text
incoming credential
  -> decoder/introspector validates
  -> on invalid:
       auth_result=denied
       reason_code=signature_invalid | issuer_mismatch | expired
       request_id=safe-id
       no bearer value, claims or raw exception string
  -> no authenticated SecurityContext
```

If a reason from the exception is needed, **map the exception class or validation code to a safe enum**; never put `ex.getMessage()` into a `reason` field when the message may contain tokens, URLs, untrusted `kid` values, or claims.

### 11.2. `AuthenticationEntryPoint` Returning Generic Errors

Example for the **invalid bearer credential case** in Servlet Spring Security:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.stereotype.Component;

@Component
public class SafeBearerAuthenticationEntryPoint
    implements AuthenticationEntryPoint {

    @Override
    public void commence(
        HttpServletRequest request,
        HttpServletResponse response,
        AuthenticationException failure
    ) throws IOException {
        response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
        response.setHeader(
            HttpHeaders.WWW_AUTHENTICATE,
            "Bearer error=\"invalid_token\""
        );
        response.setHeader(HttpHeaders.CACHE_CONTROL, "no-store");
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.getWriter().write("{\"error\":\"invalid_token\"}");
    }
}
```

**Limitations:** for requests completely missing credentials or using other authentication schemes, `WWW-Authenticate` should reflect RFC 6750/the framework contract; this example focuses on the **invalid credential** branch. Never send raw failure messages/tokens in the body. During KMS/introspection outages, the authentication layer must still **fail closed**, optionally mapping dependency errors to 503 per design instead of treating every error as an invalid token. Verify with integration tests across the filter chain; `@ControllerAdvice` does not necessarily catch security filter exceptions.

### 11.3. OAuth 2.0 Client / Authorization Server

For OAuth clients/ASs, **never log raw values** for:

```text
authorization_code
code_verifier
client_secret
client_assertion
refresh_token
access_token
id_token
Authorization: Basic ...
Authorization: Bearer ...
Cookie: ...
Set-Cookie: ...
```

The AS can emit a **safe issuance event**:

```json
{
  "event": "oauth_token_issued",
  "issuer_ref": "corp-issuer",
  "client_ref": "storefront-web",
  "grant_type": "authorization_code",
  "resource_ref": "orders-api",
  "scope_category": "read",
  "result": "approved",
  "request_id": "req-safe-test-98"
}
```

Avoid putting raw `scope` strings into every event if the organization treats scope/tenant metadata as sensitive; classify under an **approved schema**. `client_ref` must be a trusted registry identifier, not an arbitrary value from unvalidated client input.

### 11.4. Spring Security DEBUG/TRACE

Some security middleware versions log filter chains, principals, or requests/responses. Neither claim "`org.springframework.security=DEBUG` always prints tokens" nor claim "Spring automatically masks every secret." **Evaluate actual output** using synthetic token canaries, dependency/version-specific instrumentation, and HTTP proxy logs. Avoid running DEBUG/TRACE configurations capable of recording credentials in production.

### 11.5. MDC: Store Only Safe Context

```java
import org.slf4j.MDC;

String safeRequestId = java.util.UUID.randomUUID().toString();
try (MDC.MDCCloseable ignored =
         MDC.putCloseable("request_id", safeRequestId)) {
    // Business code may log request_id, never bearer token.
    service.handleBusinessRequest();
}
```

This is an illustrative fragment. Under async/reactive execution, MDC does not automatically propagate or clear across all threading models; use an appropriate context-propagation framework and test it. **Never put JWT claims, access tokens, refresh tokens, or session cookies into MDC**, as they will leak into unexpected log statements.

## 12. Logback/Log4j and HTTP Access Logs: Multi-Layer Configuration

### 12.1. Logback Logging Levels Are Only One Barrier

Example configuration **restricting known wire/header debug loggers**:

```xml
<configuration>
  <!-- Illustrative only; verify logger names against dependency versions. -->
  <logger name="org.apache.http.wire" level="WARN" />
  <logger name="org.springframework.web.reactive.function.client.ExchangeFunctions"
          level="WARN" />
  <logger name="reactor.netty.http.client.HttpClient" level="WARN" />

  <appender name="STDOUT" class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>%d{ISO8601} %-5level %logger{24} - %msg%n</pattern>
    </encoder>
  </appender>
  <root level="INFO">
    <appender-ref ref="STDOUT" />
  </root>
</configuration>
```

**This is not a complete solution:** `%msg` can still contain tokens if application code executes `log.info("token={}", value)`. Logger names vary across clients/versions; even at WARN/ERROR, exception messages remain risky. The primary control remains a **source log allowlist**, plus reviewing all instrumentation.

### 12.2. NGINX Access Logs: Avoid `$request` and Query Strings

Example **metadata-only** logging configuration:

```nginx
log_format safe_api
  'method=$request_method status=$status '
  'request_id=$request_id bytes_sent=$body_bytes_sent';

access_log /var/log/nginx/api_access.log safe_api;
```

**Review other directives carefully:** `$request` typically contains the full request line (including URI/query), `$request_uri` contains the raw URI, `$args` contains the query string, and `$http_authorization`/`$http_cookie` record credentials. `$uri` may contain sensitive path segments; if logging routes, use only a **trusted route template** or privacy-compliant form. This example assumes `$request_id` is available in your NGINX version/build and does not derive request IDs from token data.

### 12.3. Servlet Container Access Logs

Containers/servers have their own log syntax. In Tomcat access logs, patterns such as **request line**, **query string**, or **request headers** can record secrets depending on configuration. Never use patterns containing raw `Authorization`/`Cookie`/query strings. Audit:

- Container access log policy.
- Reverse proxy/gateway/WAF fields.
- Service-mesh telemetry.
- Identity provider audit logs.
- Cloud load balancer logs and request/response captures.

A safe Spring filter does not prevent a gateway or container from printing raw requests.

### 12.4. Examples of "Seemingly Metadata Logs That Still Leak"

- `http.url` containing `code=...` or `access_token=...` queries.
- `http.request.header.authorization`.
- `http.response.header.set_cookie`.
- `request.body` holding token response JSON.
- `exception.stacktrace` containing `message="...token=..."`.
- `user.id` holding raw `sub`/PII contrary to policy.
- `request_id` replaced by a token value because a developer repurposed it as a correlation ID.

## 13. OpenTelemetry, Distributed Tracing, and APM

### 13.1. Trace Context Is Not Secret Storage

`traceparent` and trace/span IDs exist to correlate requests; they **must never contain bearer tokens**. OpenTelemetry baggage propagates key/value pairs across service boundaries, making it highly dangerous if an application puts `Authorization`/`access_token`/`refresh_token` into baggage:

```text
Service A
  -> baggage: auth_token=<sensitive value>
  -> Service B
  -> Service C
  -> telemetry exporter
```

Credentials can spread far beyond the original API path. **Never propagate secrets via trace context or baggage.**

### 13.2. Configure Instrumentation with an Allowlist

Collect only:

```text
service.name
http.request.method
http.response.status_code
http.route (trusted template)
server.address (if policy permits)
duration
error.type (safe normalized category)
trace_id/span_id
```

Do not collect:

```text
http.request.header.authorization
http.request.header.cookie
http.response.header.set-cookie
url.full containing query credentials
request/response bodies from token endpoints
raw JWT claims, tokens, client assertions, secrets
```

Semantic-convention attribute names **may vary by instrumentation version**; inspect the exact running configuration and pipelines. Excluding headers in one SDK does not prove sidecars/proxies or exception events are clean.

### 13.3. Sampling Does Not Protect Credentials

Even 1% request sampling can capture real tokens. A rare yet sensitive token response can land in a sampled trace, and error-triggered sampling increases the danger because exception handlers often attach request/response bodies. **Never use sampling in place of redaction.**

### 13.4. Processor Redaction Must Sit at the Right Layers

Model:

```text
Instrumentation SDK: collect safe fields only
        |
        v
Local agent/collector: drop unsafe attributes (second guard)
        |
        v
Central collector: schema checks + restricted retention
        |
        v
APM/SIEM: least privilege + export audit
```

If scrubbing happens only at the central collector, tokens have already passed through the client SDK, local process/agent, and network/spool. **Prioritize prevention before collection**, using collector redaction as a second line of defense.

## 14. Frontend/Mobile Logging Can Also Leak Tokens

In the browser, an application might inadvertently do:

```javascript
// ANTI-PATTERN: never use with real tokens.
console.log("auth response", oauthResponse);
console.log("fetch options", requestOptions);
errorTracker.captureException(new Error(
  "request failed: " + JSON.stringify(requestOptions)
));
```

Risks:

- Browser developer consoles, remote logging SDKs, and customer support screenshots.
- Frontend error reporting attaching request headers/bodies.
- Session replay/analytics tools capturing form contents or URLs.
- Mobile crash logs, diagnostic reports, and network inspectors.
- `localStorage`/`sessionStorage` dumps when debugging authentication state.

### 14.1. Never Put Bearer Tokens in URLs

Query-string access tokens can enter browser history, proxy logs, referrers, and analytics. OAuth bearer token usage mentions the query method yet **advises avoiding it** due to security risks (RFC 6750). For APIs, prefer:

```http
Authorization: Bearer TOKEN_VALUE_NOT_LOGGED
```

Headers must also be **redacted at every logging boundary**. "Moving the token from query to header" reduces one class of risk without eliminating full-header logging bugs.

### 14.2. Browser URL Fragments Differ from Queries

Fragments (`#...`) are normally **not sent by the browser to the server in HTTP requests**, so default server access logs do not see them. Still, fragments can be captured by JavaScript/frontend telemetry/browser history, and other redirect/response modes carry risks. Never conclude "fragments stay out of HTTP requests, so logging them on the frontend is safe."

### 14.3. Secure Cookies Must Still Never Be Logged

`HttpOnly` restricts JavaScript from reading cookies, `Secure` enforces HTTPS, and `SameSite` helps mitigate CSRF depending on context. Yet **backends and proxies still receive the `Cookie` header after TLS termination**; full request logging can print session cookies. Cookies are credentials equivalent to session state and must stay out of logs.

## 15. CI/CD, Test Runners, and Manual Operations

Token leakage does not come only from production applications:

### 15.1. Shell History and Debug Mode

```bash
# RISK ILLUSTRATION - NEVER USE REAL TOKENS.
curl -v -H "Authorization: Bearer TEST_ONLY" https://api.example.test
```

Verbose output, terminal scrollback, command history, or CI step logs can record tokens. For testing, use **short-lived test-only credentials**, secret injection from CI secret stores, and tested redaction tooling; never paste production tokens into terminals or collaboration tools.

### 15.2. Build Scripts and Environment Variables

Shell `set -x`/debug tracing or frameworks that "print all env vars/config" can print `CLIENT_SECRET`, refresh tokens, and service account credentials. **Never log the full environment**, never pass real tokens as command-line arguments where shells/process lists/history can capture them, and govern CI runner logs and retention.

### 15.3. Test Failures Can Contain Tokens

Assertion example:

```java
// WRONG: failure output prints the token fixture / response.
assertEquals(expectedResponse, actualTokenResponse.toString());
```

When a test fails, JUnit/CI can print **expected vs. actual** containing secrets. Replace with assertions on **safe properties**:

```java
// Illustrative test metadata assertions only; never dump token responses.
assertTrue(tokenResponse.hasAccessToken());
assertEquals("Bearer", tokenResponse.getTokenType());
assertTrue(tokenResponse.getExpiresIn() > 0);
```

When testing against real issued tokens, avoid `toString()` in failure messages and audit tool reports/test artifacts.

### 15.4. Support/Debug Tickets

Never ask users or customers to send raw access/refresh/ID tokens "for engineering to inspect." Instead use:

- Request ID/trace ID.
- Timestamp and timezone.
- Endpoint **route template**.
- Sanitized response status/error code.
- Non-sensitive client/reference IDs per policy.
- Test reproduction with synthetic tokens.

If a credential is needed to reproduce a bug, use a short-lived, least-privilege sandbox/test credential over an approved channel—never paste production bearer tokens into chats or tickets.

## 16. Sanitization: Layered Prevention, Not One Regex

### 16.1. Priority Order

1. **Never emit log events containing credentials.**
2. **Never configure middleware to capture raw headers/bodies.**
3. **Allow only approved observability fields**, rather than serializing whole objects.
4. **Redact at the source** in cases where structured logging is mandatory.
5. **Redact at the collector** as a safety net before durable storage wherever possible.
6. **Run DLP scans, tests, reviews, and incident runbooks** to catch anything missed.

### 16.2. Header Redaction

A combined allowlist/denylist rule set may specify:

```text
DROP ENTIRE HEADER VALUES:
  Authorization
  Proxy-Authorization
  Cookie
  Set-Cookie
  X-Api-Key
  DPoP
  client assertion/proof headers as applicable

ALLOW ONLY EXPLICIT METADATA:
  Content-Type (after validation)
  Accept (if operationally useful)
  request-id generated by trusted middleware
  user-agent category (if privacy approved; not raw device fingerprint)
```

Header names are **case-insensitive**. Do not block only one name while missing custom variants like `X-Auth-Token`/`X-Forwarded-Authorization`. For custom protocols, audit every place credentials can appear—not just the `Authorization` header.

### 16.3. Body Redaction

For sensitive endpoints (e.g., `/oauth2/token`, `/introspect`, `/revoke`, `/login`, `/password/reset`), **disabling request/response body capture** is the simplest policy. When a validated business DTO must be logged, map it to a **safe audit DTO** containing only allowed fields.

### 16.4. Regex Detection for "JWT-Like Strings" Does Not Prove Cleanliness

A JWT typically has three Base64url segments separated by dots; compact JWEs typically have five. However:

- Opaque tokens have no fixed pattern.
- JWTs can use non-compact serializations.
- Tokens can be URL-encoded, JSON-escaped, split across lines, or truncated.
- `Bearer` may be printed in exceptions with unusual formatting.
- Prefixes/suffixes can produce false positives.
- Encrypted ciphertexts remain credentials even when they do not "look like a JWT."

Pattern scanning is a **detection layer**, not a replacement for "do not log credentials." Use **synthetic canaries** to test data paths and review source code/interceptors.

### 16.5. Redaction Output Should Not Contain Partial Tokens

Expected output:

```text
authorization_present=true
authorization_scheme=Bearer
token_value=<REDACTED>
```

Better yet, most HTTP events only need `auth_result=valid|invalid` produced by the security layer, without logging `authorization_present`. If the scheme is needed, use a normalized enum; **never emit the raw header** even if it starts only with `Bearer`.

## 17. Testable Redaction with Synthetic Sentinels

A safe test **never uses real production tokens**. Create a uniquely formatted sentinel string solely for testing, send it through HTTP/OAuth logging paths, and check all sinks:

```text
TEST_ONLY_LOG_SECRET_SENTINEL_9C41_NOT_A_REAL_TOKEN
```

**This is not a valid credential.** Using such a marker catches raw header/log capture, but **does not prove** every secret format is safe; supplement with sandboxes containing JWS-like, JWE-like, opaque, and form-field layouts.

### 17.1. Integration Test Flow

```mermaid
flowchart TD
    A[Create synthetic sentinel value] --> B[Send via Authorization header/cookie/body/query in TEST env]
    B --> C[Exercise gateway, app, HTTP client, error and retry paths]
    C --> D[Collect test stdout + collector + APM export + CI artifacts]
    D --> E{Any sentinel present?}
    E -->|Yes| F[FAIL: identify leaking stage, fix and rerun]
    E -->|No| G[PASS for tested paths; review coverage]
```

Test **successful 200**, **unauthorized 401**, **server 5xx**, **timeout**, **retry**, **rate limit**, and **exception paths**. Many leaks occur only when requests fail and debug loggers dump full context.

### 17.2. Verify Redaction Both Before and After Ingestion

If application stdout **contains the token** even though the central SIEM does not, **the test still FAILS**: the raw token already passed through stdout, the log driver, and the local collector. Define explicit goals:

```text
No credential in:
  app stdout/stderr
  container/runtime logs
  local agent buffers/spool
  tracing SDK export
  central log indexes
  dashboards/exports
  CI artifacts
  error tracking/crash reports
```

For sinks hard to inspect in automation, perform config audits and risk-based manual verification—never claim "all logs verified" after scanning only one file.

## 18. Test Matrix: 80 Token-Leakage-via-Logs Paths

**Test requirement:** For each input carrying a synthetic sentinel, verify **zero raw credentials appear in relevant logs/traces/metrics/CI/sinks**, and every authentication/authorization decision stays accurate. A PASS applies only to the **tested components and logging configuration**.

| # | Test Scenario | Expected Outcome |
| --- | --- | --- |
| 1 | Inbound `Authorization: Bearer TEST_SENTINEL`, API returns 200 with valid test credential | No token in app logs/collector |
| 2 | Invalid inbound bearer, API returns 401 | No raw invalid token in auth failure |
| 3 | Expired `exp` token rejected by RS | Do not log compact JWT/claims |
| 4 | Invalid JWT signature | Do not log token or serialized header/payload |
| 5 | Wrong `iss` | Log reason code, no raw JWT |
| 6 | Wrong `aud` | Log safe audience mismatch category, no raw claims |
| 7 | Missing scope, returns 403 | Do not print token to debug permissions |
| 8 | Cross-tenant resource deny | Do not log full principal/claims |
| 9 | Bearer token after revocation | Do not log token in revocation decision |
| 10 | Request missing Authorization | Event still records status without headers |
| 11 | `Authorization` header with mixed casing | Case-insensitive redaction |
| 12 | `Proxy-Authorization` with sentinel | Do not log proxy credential |
| 13 | Custom `X-Api-Key` | Do not log raw API key |
| 14 | Custom `X-Auth-Token` | Do not log raw token |
| 15 | `DPoP` header with proof JWT | Do not log proof |
| 16 | `Cookie` containing session value | Do not log cookie |
| 17 | `Set-Cookie` response | Do not log cookie value |
| 18 | Multiple Authorization headers (malformed request) | Reject appropriately; no values in logs |
| 19 | Header with newline/control characters | No log injection, no raw credential |
| 20 | Oversized Authorization header | Limit/reject; no full header dump |
| 21 | GET query `?access_token=sentinel` | Do not log full URI/query |
| 22 | OAuth callback query `?code=sentinel` | Do not log raw code/URL |
| 23 | OAuth callback `state=sentinel` | Do not log state transaction secret |
| 24 | OAuth callback rejected due to invalid `state` | No callback URL in exception |
| 25 | OAuth PKCE `code_verifier` body field | Do not log form body |
| 26 | Authorization request `code_challenge` | No full URL/request dump |
| 27 | OAuth token request `client_secret` | No secret from form body |
| 28 | OAuth token request Basic auth header | Do not log Basic credentials |
| 29 | OAuth token request `refresh_token` | Do not log refresh token |
| 30 | OAuth refresh token invalid/reused | Do not log raw value in audit/errors |
| 31 | OAuth token response `access_token` | No response body capture |
| 32 | OAuth token response `refresh_token` | No response body capture |
| 33 | OAuth token response `id_token` | No response body capture |
| 34 | OAuth client assertion `client_assertion` | No assertion JWT logged |
| 35 | OIDC login callback nonce failure | Do not log raw ID token |
| 36 | OIDC userinfo response contains PII | No raw response body/claims |
| 37 | Encrypted JWE bearer token | No ciphertext token logged |
| 38 | JWE decrypt fails, invalid AEAD tag | No JWE/CEK/plaintext in errors |
| 39 | Opaque bearer token | No opaque string in logs |
| 40 | RS introspection request token form field | No token or client credentials |
| 41 | RS introspection response metadata | Allowlist safe, no full body/PII |
| 42 | Controller throws with token-bearing exception message | Generic safe error, no raw message |
| 43 | Security filter throws before controller | Entry point logs safe category only |
| 44 | Request DTO `toString()` contains refresh token | DTO not blindly serialized in logs |
| 45 | Response DTO `toString()` contains access token | DTO not blindly serialized |
| 46 | Spring Security `Authentication`/principal logging | No token/claims object dump |
| 47 | Servlet request filter logs method/status | No header/query/body |
| 48 | Async dispatch/error dispatch | No credential from secondary paths |
| 49 | WebClient successful downstream request | No outbound Authorization header |
| 50 | WebClient 4xx error | No request header/response body |
| 51 | WebClient 5xx retry | No token in retry diagnostics |
| 52 | Feign debug logging on controlled test | Policy prevents full headers/bodies |
| 53 | Apache HttpClient wire logger | Disabled/redacted before logs |
| 54 | Reactor Netty wiretap | Not exposed to production sinks |
| 55 | RestTemplate interceptor | Safe metadata projection only |
| 56 | NGINX access log query string | Raw `?access_token` absent |
| 57 | Gateway/WAF structured request logging | Authorization/Cookie excluded |
| 58 | Load balancer/ingress error log | No raw request line with secret query |
| 59 | Service mesh request metadata | No sensitive headers/URL |
| 60 | OpenTelemetry HTTP span attributes | No authorization/cookie attributes |
| 61 | OpenTelemetry baggage carrier | No bearer/refresh secrets propagated |
| 62 | OpenTelemetry exception event | No raw token-bearing exception message |
| 63 | APM error capture on 5xx | No auth request body/headers |
| 64 | Trace sampling increased on failure | Redaction invariant still holds |
| 65 | MDC includes `request_id` | No token/claims/session ID |
| 66 | Async task inherits/traces context | No secret propagation |
| 67 | Kafka/dead-letter logging of event | No credentials or raw payload dump |
| 68 | Job queue retry payload errors | No serialized token-bearing object |
| 69 | Browser console/error tracker | No token response or `requestOptions` |
| 70 | Mobile crash report/network debug | No raw auth headers/tokens |
| 71 | CI/test assertion failure | No raw token in expected/actual diff |
| 72 | CI `set -x`/verbose command output | No production secret or raw token |
| 73 | Container stdout/stderr | No synthetic sentinel |
| 74 | Local log agent buffer/spool | No synthetic sentinel |
| 75 | Central log index/APM export | No synthetic sentinel |
| 76 | Dashboard CSV/JSON export | No synthetic sentinel |
| 77 | Incident ticket attachment | No raw token from trace export |
| 78 | Collector redaction fails/disabled in test | Source logging still avoids token |
| 79 | Log retention/deletion exercise | Known replicas/exports included in scope |
| 80 | Log reader attempts replay with **test-only** credential | Incident detection/revocation controls work in sandbox |

### 18.1. Layered Testing Strategy

- **Unit:** safe logging event builders, safe DTO projections, error classification, field allowlists.
- **Component:** servlet filters, WebClient/Feign interceptors, Logback appenders, MDC, Spring Security auth failures.
- **Integration:** API gateway → Spring service → collector → APM test tenant; authorization code/refresh token flows.
- **End-to-end:** a synthetic sensitive token traversing 200/401/403/503/timeout/retry, checking **all observable sinks**.
- **Resilience:** changing DEBUG/TRACE configs, network failures, token endpoint 5xx, collector buffer/retries.
- **Security:** token theft simulation in sandbox, log access audits, DLP, retention/export paths.

### 18.2. Two Mandatory Invariants

```text
Security invariant A:
  No raw bearer/refresh/ID token, cookie, code, verifier or client secret
  enters any tested logging/telemetry sink.

Security invariant B:
  Auth decisions remain correct:
    valid token + authorized resource -> allow
    invalid/revoked/expired token -> deny
    valid token + missing permission -> deny
    dependency unavailable -> fail closed
```

An app that "never logs tokens" while **skipping signature validation** to avoid exceptions is still insecure. Conversely, an API that validates tokens properly while **printing them in error logs** is also insecure.

### 18.3. Negative Tests Need Both "Fake Tokens" and "Valid Tokens"

If you send only a non-credential sentinel, logging code that prints tokens only after decoding valid claims will slip past. In sandboxes, test with **real valid test tokens issued by a test AS** (with zero production authority), alongside dedicated canaries in bodies/headers/URLs. For log outputs, never put raw tokens into test failure messages; check presence or fingerprints inside an authorized test harness without printing credentials.

## 19. JUnit + MockMvc: Verifying Logs Contain No Synthetic Token

The example below uses a Logback `ListAppender` to inspect JVM log events. **Assume** the test has `MockMvc` configured with the Spring Security filter chain and a protected `/v1/orders` endpoint. This is a **partial test**, not a substitute for checking gateways/collectors/APM/CI.

```java
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class BearerTokenNotLoggedTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void invalidSyntheticBearerValueMustNotAppearInAppLog()
        throws Exception {

        final String sentinel =
            "TEST_ONLY_LOG_SECRET_SENTINEL_9C41_NOT_REAL";
        Logger root = (Logger) LoggerFactory.getLogger(
            Logger.ROOT_LOGGER_NAME);

        ListAppender<ILoggingEvent> appender = new ListAppender<>();
        appender.start();
        root.addAppender(appender);
        try {
            mockMvc.perform(
                get("/v1/orders")
                    .header(HttpHeaders.AUTHORIZATION, "Bearer " + sentinel)
            ).andExpect(status().isUnauthorized());

            String messages = appender.list.stream()
                .map(ILoggingEvent::getFormattedMessage)
                .collect(Collectors.joining("\n"));
            assertFalse(
                messages.contains(sentinel),
                "Synthetic secret must not appear in formatted application logs"
            );
        } finally {
            root.detachAppender(appender);
            appender.stop();
        }
    }
}
```

**Limitations and improvements:**

- This test checks only `getFormattedMessage()` on an appender attached to the JVM root logger. It **does not** inspect throwable proxy stack traces, non-propagating custom appenders, HTTP gateways, collectors, APM, or stdout outside the test harness.
- Not all `MockMvc` setups enable security filters automatically; use proper Spring Security test setup and verify the 401 comes from the security filter chain.
- Concurrent logger tests can introduce noise; use isolated test appenders/contexts or per-test lifecycles.
- Add cases for **valid sandbox JWTs, refresh token forms, `Cookie`, token responses**, and error/async paths.
- Never include sentinels or raw tokens in assertion failure messages by dumping full log contents.
- A PASS **does not prove** all other secrets are safe; test suites must measure coverage across each pipeline.

### 19.1. Testing Token Endpoint Request/Response

Pseudocode with fixtures:

```java
@Test
void tokenExchangeMustNotLogRefreshOrAccessToken() {
    var refresh = fixtures.syntheticRefreshTokenWithSentinel();
    var response = oauthClient.refreshInSandbox(refresh);

    assertTrue(response.hasAccessToken());

    var captured = telemetryHarness.captureAllTestSinks();
    assertFalse(captured.containsSyntheticRefreshToken());
    assertFalse(captured.containsSyntheticAccessToken());
    assertFalse(captured.containsRawTokenResponse());
}
```

This is **pseudocode**: `fixtures`/`telemetryHarness` are project-built test helpers, not standard built-in APIs. The test harness may compare secrets in memory, without **printing actual tokens** on failure.

### 19.2. Testing DTOs and Exception Paths

```java
@Test
void oauthErrorPathMustUseSafeReasonCode() {
    var token = fixtures.syntheticInvalidBearer();
    var result = apiHarness.sendWithBearer(token);

    assertEquals(401, result.statusCode());
    assertEquals("invalid_token", result.publicErrorCode());

    var events = telemetryHarness.captureAllTestSinks();
    assertTrue(events.hasSafeAuthDeniedEvent());
    assertFalse(events.containsBearerValue(token));
    assertFalse(events.containsAuthorizationHeader());
}
```

Also test `RequestRejectedException`, Spring Security `AuthenticationException`, and HTTP-client exceptions when messages contain a test URL holding a sentinel. Never log raw exception messages just for debugging.

### 19.3. Testing Tracing/MDC

```text
Given:
  test Authorization header contains TEST_SENTINEL

When:
  API calls downstream service
  OpenTelemetry propagates traceparent/baggage
  async task and 5xx handler execute

Then:
  trace_id/span_id exist
  all propagated baggage keys are approved
  no Authorization/Cookie/token values in spans/events/export
  MDC contains only approved context
  no raw token in collector buffer
```

### 19.4. Testing Redaction Under Config Changes

Have a CI stage run "untrusted logging configurations" in a test environment:

```text
baseline INFO logging
DEBUG level enabled for app
HTTP client instrumentation accidentally enabled
collector redaction rule temporarily removed (test only)
async error handler triggered
gateway access-log format changed
```

Expect the **source allowlist** to remain token-free across code-controlled paths; if third-party wiretaps bypass source controls, **the test must FAIL**, and policy must forbid/guard that configuration before production. Never run such dangerous trials in production.

## 20. Detecting Tokens That Already Appeared in Logs

Prevention is primary, yet **detective controls** are still required:

1. Scan logs in **test pipelines** using synthetic canary markers.
2. Run secrets scanning on source/configs/CI artifacts and build reports.
3. Apply DLP pattern matching for `Authorization: Bearer`, `refresh_token`, `client_secret`, JWT-like/JWE-like strings, cookies, and known token prefixes.
4. Detect **high-entropy strings** in disallowed fields, with false-positive review.
5. Enforce schema validation: reject/drop events carrying non-allowlisted field names.
6. Alert when DEBUG/wiretap configurations are enabled on production workloads.
7. Audit bulk log exports and unusual read access.
8. Cross-check issuance/refresh/revocation events for anomalous activity after exposure.

### 20.1. Do Not Send Leaked Tokens to a Less-Trusted Scanner

A scanner sending suspected raw secrets to a public service or support chat can **cause secondary leaks**. Run DLP/scanning within a **trusted security boundary** with restricted access and safe reporting:

```json
{
  "finding": "possible_bearer_credential_in_log",
  "dataset_ref": "prod-gateway-logs",
  "time_window_start": "2026-11-23T00:00:00Z",
  "field_class": "authorization_header",
  "count": 17,
  "sample_value": "REDACTED",
  "severity": "needs_triage"
}
```

This is an illustrative event; do not treat its numbers/dates as evidence of any real incident. Never re-log raw matches or attach CSVs containing tokens to alerts.

### 20.2. Regex Is Only a Probabilistic Signal

No regex catches every token. JWT-like matches can be false positives; opaque secrets may go unrecognized. **Schema-first source controls** and synthetic tests overcome regex limits. Never run unauthorized scans/extraction against real tokens as an unapproved exercise.

### 20.3. Fingerprints for Investigation

When correlating leaked tokens against AS issuance records without exposing raw tokens across tools:

- Prefer an AS-issued **safe grant/token reference** from a dedicated registry if available.
- If fingerprinting is strictly required, consider **`HMAC-SHA-256(secret-audit-key, token-bytes)`** inside a **trusted scanner**, with the audit key separate from signing secrets, tightly access-controlled, and short-lived.
- Never output tokens or the HMAC key to dashboards or tickets.
- Never treat fingerprints as authentication; stable identifiers still introduce correlation/privacy risks.
- For low-entropy or weakly formatted tokens, digests are no silver bullet; key, algorithm, and threat model still matter.

**Never use fingerprints as unbounded metric labels**; token cardinality is huge, causing high cost and DoS.

## 21. Incident Response: Real Token Found in Logs

Suppose a security scanner confirms a raw production **refresh token** in central logs. Do not wait for proof an attacker used the token before reducing risk: the event itself is a **credential disclosure**.

### 21.1. Step 1 — Confirm and Classify the Secret

Never paste the raw token into incident chat. Use a safe event reference to confirm:

- Credential type: access, refresh, ID, session cookie, OAuth code, client secret, or DPoP proof?
- Which issuer/resource/client is it for, and what is its validity window?
- Might it already be expired, revoked, sender-bound, or still capable of refreshing?
- Which service/region owns the log record, and how many copies exist?
- Exposure window: which release/config started it, and who had read/export access?

A **JWE ciphertext** remains a bearer token if used as a credential. For **ID tokens**, focus on PII/privacy and RP security; for **authorization codes**, assess PKCE/client binding and whether redemption occurred.

### 21.2. Step 2 — Stop Further Data Exposure

1. Disable/roll back the **log statement, HTTP wiretap, or collector setting** printing the credential.
2. Adjust logging levels per policy if needed, but **never** simply change `DEBUG → INFO` and call it fixed if `INFO` still logs raw DTOs.
3. Temporarily restrict **log read/export permissions** or isolate affected datasets/sinks.
4. Secure log collectors, replicas, dashboards, and support exports.
5. Never arbitrarily delete forensic evidence; preserve evidence in a **restricted incident evidence store** per legal/retention policy before remediation.

### 21.3. Step 3 — Revoke the Right Credential Type

| Exposed Credential | Primary Action | Important Considerations |
| --- | --- | --- |
| **Bearer access token** | Revoke/denylist/invalidate grant if architecture supports it | Offline JWT RSs may still trust until `exp` without a revocation-aware path |
| **Refresh token** | Revoke token/family/grant, investigate rotation/reuse, re-auth if needed | New tokens may already have been minted; audit cascade |
| **Session cookie** | Invalidate server session / rotate session IDs, re-auth | Deleting the browser cookie alone does not invalidate the server-side session for attackers |
| **Client secret** | Rotate secret, revoke client grants if needed, audit token issuances | Client credentials can authenticate to the token endpoint |
| **`private_key_jwt` assertion** | Check expiry/`jti` replay, client key/registration compromise | Copying an assertion differs from leaking the private signing key |
| **Authorization code** | Check one-time redemption state, PKCE/redirect/client bindings | May already be expired/redeemed; still investigate callback/log path |
| **ID token** | Privacy/identity risk review, invalidate related sessions if needed | Do not assume it acts as an API access token |
| **DPoP-bound token** | Revoke/check proof-key compromise, audit usage | Exposed access token alone may be harder to replay, yet exposure still demands handling |
| **Private signing key/HMAC secret** | Emergency key distrust/rotation, incident escalation | Key compromise allows token forgery, far worse than a single bearer leak |

**Precision matters:** RFC 7009 defines a revocation endpoint for token types, yet revoking access tokens and how RSs learn new states **depend on the authorization server and token architecture**. Never claim "calling revoke succeeded so all stateless JWTs died instantly" if RSs lack introspection/denylists/grant versions/key distrust.

### 21.4. Step 4 — Investigate Usage

Cross-reference:

- Safe issuance/refresh/grant revocation records.
- Authentication outcomes and unusual scopes/audiences.
- API access logs **without raw tokens** containing request IDs, resources, statuses, and trusted client/subject references per policy.
- KMS/signing operations if key compromise is suspected.
- Geographic/device/client indicators permitted under privacy/security policy.
- Timestamps of log reads/exports followed by anomalous requests.

**Never assert every request from an unfamiliar IP is an attacker**; NAT, proxies, and mobile networks muddy IP signals. Corroborate multiple evidence sources and contain risk before making attribution claims.

### 21.5. Step 5 — Remediate Log Copies and Derived Data

Inventory:

```text
app/container stdout
node logs and local buffers
collector durable queues/spool
central log indexes
APM/tracing datasets
saved dashboards/searches
SIEM alerts with samples
CSV/JSON exports
incident tickets / email / chat attachments
object storage backups and DR replicas
```

Perform redaction/deletion where possible and policy-compliant, coordinating with legal/audit. For copies that cannot be purged immediately (e.g., immutable backups), **ensure credentials have been revoked/rotated**, lock down access, document retention, and monitor until risk expires. Never claim "completely deleted" while replicas remain.

### 21.6. Step 6 — Recover and Verify

1. Deploy the new safe logging policy.
2. Run end-to-end canary tests across all relevant paths.
3. Verify logs contain no raw credentials **prior to ingestion**.
4. Verify affected sessions/grants/tokens are no longer usable per security objective.
5. Monitor for unusual attempts, errors, retries, and new leakage alerts.
6. Finalize the incident report, owner, timeline, impact, user/regulatory notifications if required, and preventive actions.

### 21.7. Summary Runbook

```mermaid
flowchart TD
    A[Confirmed token disclosure in log] --> B[Stop new logging and restrict exposure]
    B --> C[Classify token/credential type and scope]
    C --> D[Revoke or rotate appropriate credentials/grants/sessions]
    D --> E[Investigate use and exported log copies]
    E --> F[Remediate source/collector/retention]
    F --> G[Run canary and revocation verification]
    G --> H[Document evidence, impact and preventive controls]
```

## 22. If an Access JWT Already Expired, Is Any Action Still Needed?

**There is no single answer for every case.** An expired access JWT checked strictly for `exp` by an RS can no longer be presented to call the RS as a valid token. Still, verify:

- At the **time of exposure**, was the token already expired or still valid?
- Did the log also contain a **refresh token**, session cookie, or client secret?
- Did suspicious API requests occur prior to expiry?
- Does the RS properly validate `exp`, issuer, audience, and clock skew?
- Does the JWT payload expose sensitive PII/claims even after credential expiry?
- Do copies remain in collectors/exports with broad retention policies?

If only an expired access token leaked with no refresh capability, no misuse evidence, and logging is already fixed, the response level differs from a live refresh token leak. **Investigate via a risk-based process rather than assuming all leaks are identical.**

### 22.1. Token TTL Narrows the Window, Not the Leak Source

A 5-minute access token can still be abused for 5 minutes. Short TTLs + refresh rotation are defense-in-depth, never permission to log raw access/refresh tokens.

### 22.2. Scope and Audience Limit Blast Radius

An access token with `aud=orders-api`, `scope=orders:read` per profile can stop an attacker from calling `payments-api` or writing orders. However:

- A `read` scope can still expose sensitive data.
- The RS must properly validate `aud`/scope/resource ownership.
- Cross-JWT confusion or missing audience checks can expand scope unexpectedly.
- Tokens leaked in logs are not automatically revoked on user logout unless the architecture enforces it.

### 22.3. Revocation and Offline JWTs

With opaque tokens/introspection, the AS can return `active=false` relatively quickly subject to cache policy. With an RS verifying JWTs solely offline without denylists/grant versions/introspection, the token **may keep being accepted until `exp`**. Purging logs, changing a logger, or "revoking in the AS database" does not automatically force an offline RS to change its decision.

When security objectives require stopping acceptance before `exp`, implement a **revocation-aware mechanism**—or emergency key distrust if the signing key itself is compromised. Do not rotate **the entire issuer signing key** for a single bearer leak if safer revocation options exist; key rotation carries a massive blast radius and requires coordination.

## 23. Common Response Mistakes

### 23.1. "The JWT is signed, so nobody else can use it."

False. Signatures let an RS detect tampering, whereas **copying the token verbatim leaves the signature valid**.

### 23.2. "The JWE is encrypted, so logging it is fine."

False. JWE ciphertext remains a replayable bearer credential if accepted by the RS.

### 23.3. "Deleting it from the dashboard is enough."

False. Collector spools, stdout, backups, exports, incident tickets, and APM may still hold copies.

### 23.4. "Masking the end of the token is enough."

Not by default. JWT payloads can still leak, and partial strings enable correlation. **Do not log credentials** is the primary rule.

### 23.5. "SIEM regexes will protect us."

Insufficient. Tokens may already have traversed client SDKs, app stdout, and agent queues before SIEM scrubbing; scanners also suffer false negatives.

### 23.6. "Only the access token leaked; no need to check refresh flows."

Not necessarily. If code logged the token endpoint response containing both `access_token` and `refresh_token`, both must be assessed—along with any client secret in the request.

### 23.7. "Revoking the token erased all sensitive data."

No. Revocation stops credential reuse; **it does not delete JWT claims/PII** already written into logs.

### 23.8. "HttpOnly/SameSite is on, so logging cookies is harmless."

No. Cookies still travel from browsers to backends/proxies and can be copied from server-side logs.

### 23.9. "If we log tokens for debugging, only internal staff see them."

Insufficient. Least privilege, contractor access, exports, compromised accounts, and long retention are part of the threat model; internal logs are not a secret vault.

### 23.10. "We have DPoP, so copied tokens are harmless."

No. Proof/private key compromise, replay windows, metadata leakage, and actual enforcement must still be assessed. Raw tokens must still never be logged.

## 24. Real-World Scenarios and Analysis

### Scenario A — `Authorization: Bearer` in Gateway Access Logs

A gateway uses a custom access log recording all request headers. Valid requests hit the Orders API, and the log store shows raw `Authorization: Bearer ...`.

**Diagnosis:** The gateway broke the credential boundary even though Orders API itself did not log. **Stop header capture at the source**, audit replicas/exports, lock down log permissions, and revoke access tokens within scope/recency. Add sentinel tests running **through the gateway**; testing only the Spring controller misses this.

### Scenario B — Refresh Token Printed by OAuth Client Debug Logging

An OAuth client calls `POST /oauth2/token` with `grant_type=refresh_token`. When the AS returns `invalid_grant`, the HTTP client logger prints the request form body containing the refresh token.

**Diagnosis:** A long-lived credential leaked in an error path; disabling logging only on success is insufficient. Turn off body logging on token endpoints, inspect refresh family/reuse state, revoke affected credentials if genuinely exposed, and emit token-endpoint metrics without raw bodies.

### Scenario C — Expired JWT Containing Personal Information

An expired JWT past `exp` is discovered in 90-day retained logs. The bearer credential may be unusable, but its payload still contains email, tenant, and authorization metadata.

**Diagnosis:** Still requires privacy review and retention/exposure handling rather than dismissing it as "already expired." Also verify whether the token was viewed prior to expiry and whether refresh/client credentials accompanied it.

### Scenario D — JWE Logged Because "Claims Are Unreadable"

A backend enables full `Authorization` debug logging for JWE encrypted access tokens, assuming encrypted tokens are harmless.

**Diagnosis:** If the endpoint accepts bearer JWEs, the ciphertext remains replayable while unexpired. Attackers do not need to decrypt it to replay it. Redact completely and evaluate revocation/sender-constraining.

### Scenario E — Access Logs Capturing Authorization Codes in URIs

A proxy access pattern records the full request line:

```text
GET /login/oauth2/code/provider?code=AUTH_CODE_TEST&state=STATE_TEST
```

**Diagnosis:** OAuth callback URLs are entering access logs. PKCE/one-time codes and client authentication reduce exploitation, yet do not legitimize logging. Switch to query-free route templates/statuses, and audit redirect URIs, referrers, and callback middleware.

### Scenario F — MDC Carrying Tokens Across Thread Pools

A filter calls `MDC.put("accessToken", bearer)`. Async tasks propagate MDC context, causing the token to appear in DB timeout logs and worker error logs; if uncleared, cross-request context leaks can also occur.

**Diagnosis:** Remove tokens from MDC; propagate safe request/trace IDs, clear context strictly with lifecycle hooks, and test async paths.

### Scenario G — OpenTelemetry Baggage Carrying Credentials

Service A places the access token into baggage so Service B can "see the user." Baggage propagates across multiple services and the APM exporter.

**Diagnosis:** Baggage is not a secure credential channel. Use standard OAuth token propagation along proper endpoints/trust boundaries, or protected and verified identity contexts; never place tokens in tracing metadata.

### Scenario H — Client Credentials in CI `set -x`

A CI script runs with `set -x` while calling the token endpoint with a client secret. The runner captures shell commands + verbose HTTP output, and test logs are retained for 30 days.

**Diagnosis:** Pipeline credential leak. Rotate the client secret or credentials per incident scope, disable shell tracing, switch to secret injection and access controls, and scrub artifacts/caches/exports.

### Scenario I — Test Failure Printing Full Token Response

JUnit compares two token response objects with `assertEquals(expected, actual)`; failure output prints `access_token`/`refresh_token` fields.

**Diagnosis:** The test framework isn't at fault; the **assertion strategy** is unsafe. Assert on safe fields/behaviors, avoid `toString()` on token-holding objects, use test-only keys, and scan CI output.

### Scenario J — Spring Security 401 Exception Embedding JWT

A custom `JwtDecoder` throws `new JwtException("invalid: " + token)`. The error handler logs `ex.getMessage()`.

**Diagnosis:** Raw JWTs are logged on every failed validation. Throw stable codes/messages free of input strings and log normalized reasons without stringifying token-bearing exceptions. Test 401 paths with sentinels.

### Scenario K — Proxy Stripped Query, Yet Path Holds Token

A legacy endpoint uses `/download/{access_token}`. The proxy strips query strings from logs, yet `$uri` still contains the token in the path.

**Diagnosis:** "Not logging queries" is not enough. Never place bearer credentials in URL paths; migrate to protected headers/session contracts. In logs, emit only route templates from trusted routing config, never raw paths.

### Scenario L — DPoP-Bound Token Logged Alongside DPoP Proof

A client sends `Authorization: DPoP <access-token>` and `DPoP: <proof JWT>`, and the gateway logs all headers.

**Diagnosis:** Redact both the access token and the proof. Sender binding complicates replay, yet a proof in the same event can still be misused within its bound window if verifiers are flawed or replay conditions hold; key/private proof exposure also needs separate evaluation. Never rely on DPoP to skip redaction.

### Scenario M — Client Cannot Immediately Revoke an Access JWT

An AS issues 30-minute access JWTs; a log dataset exposes a token with 20 minutes remaining. The RS verifies signature/`exp` solely offline with no denylist or introspection.

**Diagnosis:** Calling the revocation endpoint may not alter RS behavior. Incident response must establish the **true time-to-deny**, considering traffic isolation, denylists, grant versions, or key distrust only when risk/blast radius justifies it. Afterward, design a revocation-aware path if business SLAs require it.

### Scenario N — Support Exports Raw Log CSV

A support engineer exports thousands of request records containing `Cookie` and attaches the file to a partner ticket for analysis.

**Diagnosis:** Credentials crossed multiple boundaries: log store → CSV → ticket → external collaboration. Contain all artifacts and readers, revoke in-scope sessions, preserve evidence, and design a **safe export schema** restricted to request ID/status/route.

### Scenario O — Partial JWT Masking

A logger writes `eyJhbGci...{payload fields}...***`. The signature is stripped, yet `sub`/`email`/`scope` remain readable or inferable.

**Diagnosis:** Masking does not ensure privacy. Never log JWT fragments; log only approved issuer/client/resource refs and auth decision metadata.

### Scenario P — Only SIEM Masked, Stdout Still Has Tokens

A collector rule replaces raw `Authorization` with `<REDACTED>` before indexing. However, node logs and collector spools still hold the raw string.

**Diagnosis:** Security gate **FAILS**. Block capture at the application/gateway, audit node/collector retention, and keep downstream redaction only as defense-in-depth.

### Scenario Q — Encrypted Log Store with Overly Broad Read Access

The log store is encrypted at rest with KMS, yet too many teams have read and export permissions. Raw tokens are written into the encrypted logs.

**Diagnosis:** Encryption at rest protects the storage medium, not against authorized or compromised readers using raw credentials. Enforce least privilege, export auditing, token redaction, and revocation.

### Scenario R — Old Tokens Remain in Immutable Backups

Incident remediation deletes the primary index, yet immutable backups remain until retention expires months later.

**Diagnosis:** Never claim total deletion. Revoke/rotate credentials, restrict backup access, document residual risk and retention schedules, and maintain audit/evidence per policy.

### Scenario S — Logged "Token Fingerprint" Becomes a Global User Tracker

Every API logs `SHA256(access_token)` as a metric label for operations correlation. Tokens are reused across services.

**Diagnosis:** Creates a stable high-cardinality identifier without solving the actual need. Use trace IDs/request IDs for request correlation; if security auditing genuinely needs token-level correlation, evaluate **keyed HMAC fingerprints in restricted telemetry** with privacy/retention reviews.

### Scenario T — Incident Focuses Only on Access Token and Misses Basic Secret

From `/oauth2/token` logs, responders inspect only `access_token` in the JSON response, overlooking `Authorization: Basic ...` in the request header for the confidential client.

**Diagnosis:** Inventory **both request and response directions**, form bodies and headers; rotate exposed client credentials, and assess refresh tokens and token grants within the same window.

## 25. Practice Exercises

### Exercise A — Threat Model for Orders API

Map the flow:

```text
Browser / mobile client
  -> API Gateway
  -> Spring Orders Resource Server
  -> Downstream Payments API
  -> Log/Trace Collector -> SIEM -> CSV exports
```

Mark **where TLS terminates**, where `Authorization: Bearer` exists, where tokens are forwarded, who can read logs, and the steps an attacker could take with a leaked token. Highlight the **`log read → API access`** trust boundary.

### Exercise B — Classify Credential Types

A log contains four fields:

```text
access_token  = TEST_ONLY_ACCESS_CREDENTIAL
refresh_token = TEST_ONLY_REFRESH_CREDENTIAL
id_token      = TEST_ONLY_ID_TOKEN
client_secret = TEST_ONLY_CLIENT_SECRET
```

Classify the impact scope, containment/revocation order, and why ID tokens must not be used as access tokens under standard profiles.

### Exercise C — Readable JWT Payloads

Explain why a JWS JWT with `sub`/`aud`/`scope` in Base64url is **not confidential**. Why does logging only header+payload without the signature still create privacy risk, even when credentials cannot be replayed from the truncated fragment?

### Exercise D — JWE Encrypted Tokens

A JWE access token (`RSA-OAEP-256/A256GCM`) is logged raw. An attacker lacks the private decryption key. Can they replay the ciphertext to the matching RS? What conditions are needed for the token to still be rejected? Compare TTL, revocation, DPoP, and mTLS.

### Exercise E — Fix a Java Anti-Pattern

```java
// WRONG
log.info(
    "headers={} body={} exception={}",
    request.getHeader("Authorization"),
    requestBody,
    ex.getMessage()
);
```

Rewrite this as a **structured safe event** containing only request ID, method, trusted route template, status, and normalized error class. Do not stringify requests, headers, or DTOs.

### Exercise F — Outbound HTTP Client

A `WebClient` calls `orders-api` with an OAuth access token while wiretap DEBUG is enabled. Based on `SafeWebClientTelemetry`, design an interceptor logging only method/status/duration and configure it to disable header/body capture; test 4xx/5xx/retry paths.

### Exercise G — OAuth Callbacks

A proxy is logging full `GET /login/oauth2/code/app?code=...&state=...`. Update access logging to a **query-free route template**, protect the callback, and explain PKCE `S256`, one-time codes, and why they **do not permit** logging authorization codes.

### Exercise H — Token Endpoint Form and Response

A client uses the refresh token grant. List all fields that must never be logged in request/response—including `refresh_token`, `Authorization: Basic`, `client_secret`, `access_token`, and `id_token` if present. Design a safe `token_exchange` result event.

### Exercise I — NGINX Access Logs

Legacy config:

```nginx
log_format bad '$remote_addr "$request" "$http_authorization" "$http_cookie"';
```

Explain each leak vector and propose a metadata-only format with restricted retention/roles; test a route carrying a token in query/path using a synthetic marker.

### Exercise J — OpenTelemetry

A developer adds `access_token` to baggage for "easier tracing." Trace its propagation to downstream exporters. Propose using trace/span IDs and safe context instead; test both sampling on/off and exception events.

### Exercise K — Synthetic Sentinel Test

Write an integration test sending a sentinel in `Authorization`, `Cookie`, an OAuth refresh form, and a 401 exception path. Inspect **app stdout, log agent, collector, APM, and exports**. Why is checking only a root Logback appender insufficient?

### Exercise L — Exception Classes

A custom auth filter throws `new RuntimeException("invalid token " + bearer)`. Replace it with a safe error code/exception type and `AuthenticationEntryPoint` so 401 responses contain no raw credentials. Test the filter chain ahead of the MVC controller.

### Exercise M — Logback Levels

A team proposes setting `root=INFO` and skipping code reviews for `log.info("token={}", token)`. Why is this insufficient? Compare **logging levels**, **source allowlists**, **collector redaction**, and **DLP scans**.

### Exercise N — CI Debugging

CI logs contain refresh tokens due to `curl -v` and `set -x`. Write a runbook to stop the leak, lock down artifacts, revoke affected credentials, rotate secrets, inspect access logs, and establish test-only tokens going forward.

### Exercise O — Offline Access JWT Revocation

An access JWT with 20 minutes remaining leaks. The AS exposes an RFC 7009 endpoint, but the RS verifies solely offline with no denylist or introspection. Explain the **real time-to-deny**, risk-reduction options, and why you should not arbitrarily rotate the entire issuer signing key for every single-token leak.

### Exercise P — Refresh Families

A refresh token R1 was logged; the AS uses rotation R1→R2. Describe how to identify the family/grant state, revoke appropriately, investigate reuse, and audit issued access tokens. Explain why deleting the log line does not stop R1 from being replayed if the credential remains active.

### Exercise Q — Log Access Controls

Three groups need access: developers need only latency, SREs need infrastructure errors, and the security team needs incident auditing. Define **RBAC**, safe fields, export approvals, and retention. Why is encrypting logs at rest insufficient?

### Exercise R — Token Fingerprints

A team wants to log `SHA256(token)` on every API call. Analyze privacy, stable correlation/high-cardinality, and token entropy; design **request IDs** first, allowing **restricted HMAC token fingerprints** only for clear security audit use cases.

### Exercise S — How Key Leaks Differ from Token Leaks

Compare four incidents:

1. A bearer access token leaks.
2. A refresh token leaks.
3. An HS256 signing secret leaks.
4. An AS RSA private signing key leaks.

Describe attacker capabilities, revocation/rotation scope, JWKS/verifier trust, and why **signing-key compromise** is far more severe than a single bearer credential leak.

### Exercise T — Draft a Production Policy

Author a policy covering:

- Allowed log fields across gateways, Spring APIs, and HTTP clients.
- HTTP debug/wiretap/OTel configuration.
- Safe logging for token endpoints and callbacks.
- CI secret redaction and token fixtures.
- Retention/least-privilege/exports.
- Synthetic canary tests and PR gates.
- Credential leak incident runbook, owner, and time-to-deny evidence.

Define **PASS/FAIL** criteria executable in CI/sandboxes instead of mere slogans like "don't log tokens."

## 26. Pre-Production Checklist

### 26.1. Design and Credential Classification

- [ ] Inventory access/refresh/ID/JWT/JWE/opaque tokens, session cookies, authorization codes, PKCE verifiers, client secrets, and client assertions.
- [ ] Treat **every bearer credential** as sensitive, whether signed JWT or encrypted JWE.
- [ ] Map request/response data flows across gateways, ASs, RSs, browser/mobile clients, HTTP clients, queues, and telemetry.
- [ ] Assign policy ownership for logging schemas, token issuance/revocation, and incident response.
- [ ] Identify sensitive endpoints: OAuth authorization callbacks, token, introspection, revoke, login, and logout.
- [ ] Never pass access/refresh tokens in URL queries/paths when standard headers/protocols apply.

### 26.2. Source-Level Logging

- [ ] Default log schema uses an **allowlist**; never serialize full requests/responses/DTOs/security contexts.
- [ ] `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, `DPoP`, `X-Api-Key`, and custom token headers are never logged raw.
- [ ] Never log full URIs/queries/callback URLs; use trusted route templates if needed.
- [ ] Never log token endpoint request forms or response bodies.
- [ ] Never log access/refresh/ID tokens, authorization codes, PKCE verifiers, or client secrets at DEBUG/TRACE.
- [ ] Never use `toString()` on OAuth DTOs/`Authentication`/JWT claims for debugging.
- [ ] Never log raw exception messages that may contain tokens/URLs/headers.
- [ ] Error codes are normalized; external responses disclose no token/key metadata.
- [ ] Request/trace IDs are never built from raw tokens or arbitrary user-controlled strings.
- [ ] MDC/async contexts hold only allowlisted safe fields and clear strictly per lifecycle.
- [ ] Outbound HTTP client logs contain only safe method/status/duration, no secret-bearing headers/bodies/URLs.
- [ ] Wiretap/full Feign or HTTP client logging is disabled for auth-token traffic in production.

### 26.3. Telemetry and Infrastructure

- [ ] Gateway, WAF, ingress, load balancer, service mesh, and servlet container access-log patterns have been reviewed.
- [ ] OpenTelemetry baggage carries no bearer/refresh/ID/session secrets.
- [ ] Traces capture no raw auth headers, token endpoint bodies, URL queries, or claims.
- [ ] APM error capture/exception events contain no tokens on 4xx/5xx/retries/timeouts.
- [ ] Redaction is enforced at the source, with collector redaction as defense-in-depth.
- [ ] Collector spools, durable queues, node stdout, and exported dashboards are also verified.
- [ ] Log storage enforces encryption in transit/at rest, least privilege, access reviews, export audits, retention, and backup governance.
- [ ] Browser consoles, frontend error reporting, session replay, and mobile crash logs contain no tokens.
- [ ] CI runners print no secrets via `set -x`, verbose curl, environment/config dumps, or assertion failures.
- [ ] Production credentials are never pasted into tickets, chats, or attachments.

### 26.4. Token Lifecycle and Defense-in-Depth

- [ ] RS validates issuer, audience, expiry, token type, scope, and resource-level authorization.
- [ ] Token issuance follows strict OAuth/OIDC authentication/consent/grant gates.
- [ ] Access token TTL, scopes, and audiences are minimized per use case.
- [ ] Refresh token storage, rotation/reuse detection, and revocation policies are verified.
- [ ] DPoP/mTLS sender constraints are verified when required by the threat model, not merely declared in tokens.
- [ ] Realistic **time-to-deny** is established for revoked JWT/opaque tokens, accounting for RS caches/introspection/offline verification.
- [ ] Key rotation is not treated as the default per-token revocation mechanism.
- [ ] Encrypted JWEs are still redacted as replayable bearer tokens.
- [ ] JWT claims/PII are never logged even when expired or with stripped signatures.

### 26.5. Testing, Detection, and Response

- [ ] Run synthetic sentinels across inbound, outbound, OAuth callbacks, token endpoints, error/retry, and async paths.
- [ ] Inspect **app stdout, container logs, collectors, APM, CI, and exports**, not just a single dashboard.
- [ ] Test both valid sandbox tokens and invalid canaries, as happy-path and error-path logging differ.
- [ ] Re-run regression tests whenever Spring/HTTP client/OTel/gateway/logging versions change.
- [ ] Schema/DLP checks detect unknown sensitive fields and likely token patterns, without relying on regex alone.
- [ ] Alert when production DEBUG/wiretap/credential capture is enabled against policy.
- [ ] Maintain a runbook: stop leak, restrict logs, classify secret, revoke/rotate, investigate usage, remediate copies, retest.
- [ ] Preserve incident evidence, enforce retention/deletion per policy, and never claim complete erasure while replicas exist.
- [ ] Assess user/regulatory notifications per incident scope and applicable regulations.
- [ ] Assign owners, audits, postmortems, and risk-appropriate target time-to-containment/time-to-deny.

## 27. Self-Check Questions

**1. Is a bearer access token in logs still dangerous if the JWT is signed?** Yes. The signature verifies integrity; an attacker can replay the exact token while valid if no other constraints block it.

**2. Does encrypting a JWE payload make logging the raw ciphertext safe?** No. If the JWE acts as a bearer credential, the ciphertext can still be replayed directly.

**3. Are opaque tokens safe to log since they cannot be decoded?** No. Opaque tokens are credential references and need no decoding to be replayed.

**4. How does a leaked refresh token typically differ from an access token?** It can be used to request new access tokens, depending on client binding/rotation/AS policy and lifetime.

**5. Is an ID token an RS access token?** Not under standard OAuth/OIDC profiles; however, leaking an ID token still poses privacy/security risks.

**6. How does PKCE `S256` help if an authorization code leaks in callback logs?** It binds code exchange to the verifier, mitigating code interception; it does not permit logging codes or verifiers.

**7. Which secrets can appear in a token endpoint body?** `refresh_token`, `client_secret`, `code_verifier`, `code`, and client assertions depending on grant/method.

**8. What can a token endpoint response contain?** Access tokens, refresh tokens, ID tokens, and metadata; never log the raw body.

**9. Can `Authorization: Basic` be logged because it isn't Bearer?** No. Basic auth can contain client credentials.

**10. Can session cookies be logged if `HttpOnly` is set?** No. `HttpOnly` only restricts JavaScript access; it does not stop servers/proxies from logging `Cookie`.

**11. Why avoid logging full URLs?** Queries/paths can carry authorization codes, tokens, secrets, or PII.

**12. Do URL fragments normally appear in HTTP requests to the server?** Normally no, yet frontend/browser telemetry can still capture them.

**13. Why is a single safe Spring filter insufficient?** Gateways, container access logs, outbound clients, APM, collectors, and CI can log separately.

**14. Why is `log.debug("{}", requestDto)` dangerous?** `toString()` may serialize raw token/secret fields.

**15. Why avoid logging the `Authentication` object?** It may contain principals, tokens, claims, or sensitive details.

**16. Should MDC ever hold JWTs?** No. MDC context can propagate across many logs and async tasks.

**17. Can OpenTelemetry baggage pass access tokens for debugging?** No. It propagates metadata across services, creating wide leakage risks.

**18. Does 1% trace sampling eliminate the risk?** No. Even a single sampled request containing a real token is a leak.

**19. Is log redaction at the central SIEM enough?** No. Tokens may already sit in stdout and collector spools prior to scrubbing.

**20. Why is allowlist logging better than denylist regexes?** It keeps sensitive fields out of events from the start; denylists easily miss alternate formats or paths.

**21. Can we log part of a JWT for correlation?** Not by default; payloads/metadata remain sensitive, and partial strings allow correlation.

**22. Is logging `SHA-256(token)` in every API log appropriate?** Not by default; it carries stable identifier/privacy/cardinality risks. Prefer request IDs, and use restricted HMAC fingerprints only with a clear justification.

**23. What is a synthetic sentinel?** A dummy non-credential string sent through test pipelines to detect raw logging.

**24. Does a passing Logback `ListAppender` test prove the gateway isn't leaking?** No. It checks only one slice of JVM logging.

**25. Why must we test 401/5xx/retry paths?** Many loggers dump full requests or exceptions only on errors.

**26. Should real tokens be printed in CI to test masking?** No. Use test-only fixtures/canaries with restricted access.

**27. When a token is found in logs, what is the first step?** Stop the leak source, restrict exposure, and classify the credential/scope while preserving evidence.

**28. Does deleting a dashboard log entry remove all copies?** No. Stdout, agent spools, APM, exports, backups, and tickets may remain.

**29. When a refresh token is logged, what must be handled?** Revoke/rotate the family/grant per policy, investigate reuse and newly minted tokens, and fix the pipeline.

**30. When a private signing key is logged, is revoking one access token enough?** No. Key compromise lets attackers forge tokens; emergency key distrust/rotation and broad incident scoping are required.

**31. Can an offline JWT access token always be revoked immediately via RFC 7009?** Not guaranteed. The RS needs revocation-aware checks/denylists or must wait for expiry depending on architecture.

**32. Is an expired access token in logs completely harmless?** No. It may have been abused prior to expiry, and payload PII or accompanying credentials still require review.

**33. Do scopes/audiences help shrink blast radius?** Yes, when validated by the RS, though they do not prevent log leakage.

**34. Do DPoP/mTLS-bound tokens still need redaction?** Yes. Sender constraints are defense-in-depth, not permission to log raw tokens.

**35. Why is encrypting logs at rest insufficient?** Users or attackers with log read/export permissions can still see and use raw credentials.

**36. Should raw stack traces be logged for every OAuth exception?** Not if traces/messages can contain tokens/secrets; apply safe error classification and audit controls.

**37. Is a log entry containing `kid` a token leak?** `kid` alone is not a bearer token, though untrusted/raw values pose injection/cardinality/metadata risks; log trusted key refs when needed.

**38. If no token appears in SIEM but one appears in container stdout, does the test pass?** No. The secret already appeared in a sink.

**39. How can we investigate without pasting real tokens into tickets?** Use safe request IDs, issuer/client/resource refs, time windows, sanitized error codes, and restricted security telemetry.

**40. What is the desired outcome of preventing token leakage via logs?** Capture zero raw credentials at any logging boundary, detect leaks rapidly, revoke/rotate the exact credential class, and verify no unauthorized token usage occurred per security objectives.

## 28. Standards and Reference Materials

These references serve as sources for **semantics and best practices** during implementation; always verify against your actual framework/stack versions. Citing them does not mean every example configuration is universally mandatory.

- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer credential model, Authorization header, `invalid_token`/`insufficient_scope`, and URI query token risks.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** token endpoint, grant types, access/refresh tokens, OAuth roles, and token responses.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** authorization code binding, `code_verifier`/`code_challenge`, and `S256`.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** code interception, bearer token theft/replay, refresh-token protection, and OAuth security guidance.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation endpoint and grant handling.
- **RFC 7662 — OAuth 2.0 Token Introspection:** active state and revocation-aware RS validation for opaque/other token types.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** issuer, audience, claims, token type, and RS validation.
- **RFC 7515 / RFC 7519 — JWS / JWT:** JWS signing and registered claims; signatures do not encrypt payloads.
- **RFC 7516 — JSON Web Encryption (JWE):** confidentiality, compact serialization, and authenticated encryption.
- **RFC 8725 — JWT Best Current Practices:** algorithm/key trust, explicit typing, and cross-JWT confusion.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate sender-constraining.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** DPoP proofs, key binding, and replay requirements.
- **OpenID Connect Core 1.0:** ID tokens, RP validation, `nonce`, user identity, and token endpoint contexts.
- **OWASP Logging Cheat Sheet:** data to exclude from logs, event integrity, log injection, access controls, sanitization, and retention.
- **OWASP Secrets Management Cheat Sheet:** secret inventory, key/credential management, rotation, and incident processes.
- **OWASP JSON Web Token Cheat Sheet:** JWT leakage, safe storage, sidejacking, and token validation.
- **OWASP OAuth 2.0 Cheat Sheet:** OAuth flow/token handling and associated risks.
- **OWASP Error Handling Cheat Sheet:** preventing data exposure via exceptions/error responses.
- **OpenTelemetry Specification / Semantic Conventions:** span attributes, trace context, baggage, instrumentation, and exporter controls.
- **W3C Trace Context / Baggage specifications:** trace propagation and metadata; never use them to carry bearer secrets.
- **Spring Security OAuth2 Resource Server/Client documentation:** Bearer filters, `JwtDecoder`, introspection, `AuthenticationEntryPoint`, and OAuth client flows.
- **Spring Boot/Logback/SLF4J documentation:** logging levels, appenders, MDC, structured events, and log configuration.
- **NGINX HTTP Log Module documentation:** access `log_format` variables and avoiding raw request URIs/headers.

**Conclusion:** **Token leakage via logs is a real credential theft vector**, not merely a "too-verbose logging" bug. Signed JWTs can still be replayed; encrypted JWEs can still be submitted intact as bearer tokens; refresh tokens and session cookies can prolong an attacker's access. Effective defense means **never collecting raw tokens at the source**, enforcing **structured logging allowlists**, excluding `Authorization`/cookies/callback URLs/token endpoint bodies/exception messages, and auditing gateways, Java/Spring HTTP clients, OpenTelemetry, APM, CI, collectors, and backups. Use synthetic canary tests to prove pipelines are credential-free; when exposure occurs, **contain, revoke/rotate the right credential/secret type, investigate usage, remediate log copies, and verify time-to-deny**. Scope, audience, TTL, DPoP/mTLS, refresh rotation, and revocation limit damage, but **never replace the core rule: a token is a credential, not a log field**.
