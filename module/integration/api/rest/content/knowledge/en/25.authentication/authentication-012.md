# Secret Management, Avoiding Token Logging, and Credential Rotation

## 1. Exposed Secrets Are Often More Dangerous Than a Failed Login

`Authorization: Bearer ...` is a **credential**, not mere metadata. An access token in logs/APM can be replayed; an exposed JWT signing private key can forge arbitrary tokens; a leaked database password can open direct data access. Protect the **entire lifecycle**, not just token-validation code.

~~~http
GET /v1/orders/o-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted-access-token>
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"o-42","status":"PAID"}
~~~

The server must validate signature, issuer, audience, expiry, and permissions, **and never write Bearer tokens into logs, traces, metrics, or error responses**. The placeholder above is not a real token.

This lesson belongs to the **Authentication** chapter of module **INTEGRATION_API_REST**, within the curriculum covering resources/URIs/statuses, REST contracts, caching, idempotency, OpenAPI, and Java/Spring security. Objectives:

1. Classify secrets/tokens, defining **who owns them, who needs to read them, what they are used for, and how long they live**.
2. Design storage/distribution from a secret manager/KMS, never hardcoding or baking secrets into artifacts.
3. Prevent token leakage via HTTP URLs, logs, traces, exceptions, telemetry, and CI/CD pipelines.
4. Rotate **client secrets, API keys, JWT signing keys, and refresh tokens** with verification, rollback, and incident response.
5. Apply Java/Spring tests, exercises, and operational checklists.

Secret management does not replace OAuth/OIDC, TLS, CSRF, or tenant authorization; credentials still need **least privilege and reasonable TTLs**.

## 2. Classify Secrets Correctly Before Protecting Them

| Type | Owner / Usage | Exposure Risk | Typical Policy |
|---|---|---|---|
| **API key** | Client calling partner APIs or server-to-server | Calls APIs as the app, consumes quotas | Narrow scope, key ID, rotation, revocation, monitoring |
| **OAuth client secret** | Confidential client authenticating to token endpoint | Mints tokens as the client if other checks pass | Keep server-side, vault/secret manager, rotate; never use in SPA/native public clients |
| **Access token** | Client sending `Authorization: Bearer` | Replayed within scope/audience until expiry | Short TTL, TLS, audience/scope, no logging |
| **Refresh token** | Exchanged for fresh access tokens | Sustains long-term access | Secure storage, rotation or sender-constraining per policy, reuse detection |
| **JWT signing private key / HMAC secret** | Authorization server signs JWTs; resource server verifies | Allows token forgery if signing key leaks | KMS/HSM, key versions, JWKS with public keys, overlapping rollover |
| **Database password / cloud credential** | Application connecting to infrastructure | Direct access to data/infrastructure | Workload identity/dynamic credentials where available, least privilege, health-checked rotation |
| **Webhook signing secret** | Verifies partner requests | Spoofs webhooks; or silently drops forged requests | HMAC over raw bytes, timestamp/replay defense, dual-secret window |
| **mTLS private key** | Proves client/server identity in TLS | Impersonates endpoint if attacker holds key + valid cert | Keystore/HSM, automated issuance/revocation, overlap trust, expiry monitoring |

**Do not confuse identifiers with secrets:** `kid`, `client_id`, `jti`/`sub` are typically IDs/claims, whereas `client_secret` is a secret. Public verification keys are published via JWKS; private keys are not.

Bearer tokens carry replay risk; DPoP/mTLS sender-constraining reduces that risk, yet **never permits logging credentials**.

### 2.1. Every Secret Needs Minimal Ownership Metadata

Each secret needs metadata: **owner, consumer, scope, TTL, issuer, version, rotation/revocation plan, and audit**—never store the secret value in tickets, wikis, or dashboards.

`payment-partner-key` and `v12` are aliases/versions, **not secret values**; avoid putting credentials into message queues or correlation IDs.

## 3. Secret Protection Lifecycle: Issue → Use → Rotate → Revoke

~~~mermaid
flowchart LR
    A["Generate randomly / via identity provider"] --> B["Store in secret manager / KMS / HSM"]
    B --> C["Grant access to workload identity"]
    C --> D["Load into application under controls"]
    D --> E["Use over TLS + least-privilege scope"]
    E --> F["Monitor metadata, never log values"]
    F --> G["Rotate with overlapping versions"]
    G --> H["Revoke old key / audit"]
    H --> B
~~~

### 3.1. Generation and Storage

- Generate secrets using a **CSPRNG**/provider; never default to `UUID` for all entropy needs or invent predictable passwords.
- Prefer **managed identities/workload identities**, short-lived credentials, or secret managers with auditing/IAM/versioning over static keys. Private signing keys can live in KMS/HSM so apps cannot read raw private keys and instead call **signing operations** under IAM policy.
- Encrypt at rest and in transit; separate permissions to **read**, **write versions**, **switch aliases**, and **revoke**. Log readers must not automatically have secret-read permissions.
- Never commit secrets to Git, Dockerfiles/images, `application.yml`, shared `.env` files, or CI artifacts. `.gitignore` does not remove already-committed credentials; they must be **rotated/revoked**.

**Kubernetes Secrets use base64, not automatic encryption.** Enable etcd encryption, RBAC, and auditing, restrict `kubectl get`, and consider CSI/external secret managers. Environment variables can leak via dumps/process listings/diagnostics: restrict access and never print full configs.

### 3.2. Delivering Secrets to Spring Boot

A common setup has Spring Boot read credentials via **config data** or a file path mounted by a secret manager/CSI driver. Example **containing only paths and property names**, no values:

~~~yaml
# application.yml - never store real credentials in the repository
app:
  partner:
    base-url: https://partner.example.com
    credential-file: /run/secrets/partner-api-key
  security:
    rotation-grace: PT5M
~~~

File-reading code must check permissions/size/encoding and handle missing secrets. Never print `@ConfigurationProperties.toString()` containing credentials, and never expose them via Actuator or heap dumps; **default masking can miss custom properties**.

Updating a secret mount **does not guarantee client pools/TLS contexts/JWT decoders reload automatically**. Implement version-aware refreshes, health checks, and rollback.

### 3.3. Keep Secrets Short-Lived in Memory, Without Promising "Zeroed RAM"

Minimize copies and serialization. Java `String` is immutable and **cannot be reliably zeroized**; `char[]`/`byte[]` only clears buffers you own. You must still protect process access, heap dumps, and debuggers.

## 4. Preventing Token Logging End-to-End

### 4.1. Surfaces That Accidentally Leak Credentials

| Surface | Anti-Pattern | Safe Alternative |
|---|---|---|
| Gateway/proxy HTTP access logs | Logging full `Authorization`/`Cookie`/URL queries | Log method, route template, status, latency, request ID, and allowlisted metadata |
| Java controller/filter | `log.info("headers={}", request.getHeaderNames())` or dumping full requests | Extract only approved fields; never log sensitive bodies/headers |
| WebClient/RestClient | Wiretap or interceptors logging raw requests/responses | Disable body/header debug logging in production; log normalized target, status, and duration |
| Exceptions / `toString()` | `throw new RuntimeException("token=" + token)` | Neutral error codes and non-sensitive context; never put credentials in `toString()` |
| Traces/APM | Capturing `http.request.header.authorization` or raw query URLs | Configure capture allowlists/redaction across **every exporter and collector** |
| Metrics | Using tokens as time-series labels | Low-cardinality labels like route/status/service; never identities/tokens |
| CI/CD | `set -x`, printing env, echoing secrets in pipelines | Use masking + suppress echoing; minimize runner/artifact permissions |
| Browser/mobile | Tokens in URLs, analytics, crash/error reporting | Authorization header over TLS, app-appropriate storage, strip tokens from telemetry |

Redacting app logs **is not enough**: proxies, meshes, APMs, CI test dumps, and dead-letter queues can also record credentials. Inspect dev/staging and retention/backups too.

**Never pass tokens in URL query parameters** due to browser history, `Referer`, analytics, and proxy logs. Use `Authorization` and configure infrastructure layers not to log that header.

### 4.2. Allowlist Logging Instead of Blacklists

A blacklist matching `password`/`token` easily misses `apiKey`, `client_secret`, custom headers, cookies, or secrets nested inside JSON fields. An **allowlist** states explicitly which metadata may be emitted:

~~~text
Allowed: timestamp, service, operation/route template, HTTP method,
         HTTP status, duration, server-generated requestId, errorCode

Never log: Authorization, Cookie, Set-Cookie, API keys, raw JWTs,
           sensitive URL queries, request/response bodies, signing keys,
           OTPs, passwords, refresh tokens, full user claims
~~~

For request investigations, log **route templates** such as `/v1/orders/{id}` instead of raw URIs containing out-of-scope IDs; log error codes rather than exception messages that may echo unvalidated input. If capturing a sensitive field is ever strictly required during an incident, use an approved, time-bounded, scoped workflow with tested masking—never enable global payload logging.

### 4.3. Spring Boot Servlet Filter Logging Only Safe Metadata

~~~java
@Component
class SafeRequestLogFilter extends OncePerRequestFilter {
    private static final Logger LOG =
        LoggerFactory.getLogger(SafeRequestLogFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        String requestId = UUID.randomUUID().toString();
        long start = System.nanoTime();
        MDC.put("requestId", requestId);
        response.setHeader("X-Request-Id", requestId);
        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedMs =
                TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - start);
            LOG.info("http_request method={} status={} elapsedMs={} requestId={}",
                request.getMethod(), response.getStatus(),
                elapsedMs, requestId);
            MDC.remove("requestId");
        }
    }
}
~~~

Example for **Spring MVC/Servlet** using `OncePerRequestFilter`, Servlet APIs, SLF4J/`MDC`, `UUID`, and `TimeUnit`. The UUID is only a **correlation ID**, not a signing key. The filter **never logs raw URIs, headers, bodies, or claims**.

Filter ordering can miss security `401`s; also observe safely at the gateway/ingress. Logs need retention and access controls; WebFlux uses `WebFilter`/Reactor Context rather than thread-bound MDC.

### 4.4. Body/Error Logging and Exceptions

~~~java
// Bad: dumps credentials into logs/exceptions even when the HTTP call fails.
log.error("Partner call failed headers={} body={}",
          outboundHeaders, rawResponseBody);

// Good: logs allowlisted metadata; error responses use stable codes.
log.warn("partner_call_failed operation={} status={} requestId={}",
         "get-order", status, requestId);
~~~

Never return raw `exception.getMessage()`, stack traces, `Authorization`, or JWT claims inside `ProblemDetail.detail`. `401 Unauthorized` responses should carry safe contracted info and `WWW-Authenticate` challenges when appropriate; messages like "token validation failed because user email is ..." both leak data and couple clients to internals.

## 5. Choosing Where to Store Tokens by Application Type

### 5.1. Server-to-Server / OAuth Client Credentials

Confidential clients can hold client secrets, private keys, or workload identities to obtain access tokens. Cache tokens by **audience/scope and expiry** with a pre-expiry safety buffer, and never reuse a token with one audience for another API. Never log token-endpoint bodies because they contain `access_token`/`refresh_token`.

~~~http
POST /oauth2/token HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <redacted-client-credentials>

grant_type=client_credentials&scope=orders.read

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"access_token":"<redacted>","token_type":"Bearer","expires_in":300}
~~~

This is an HTTP format example **containing no usable credentials**. If the partner supports `private_key_jwt`/mTLS or workload identity, consider it to reduce long-lived client secrets; signing keys/certificates must still be managed and rotated.

### 5.2. Browsers with Session Cookies

For session cookies, set `Secure`, `HttpOnly`, `SameSite`, proper Path/Domain, and bounded TTLs, for example:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

The `__Host-` prefix also requires no `Domain` and `Path=/`; it helps mitigate cookie-overwriting from subdomains, though it is **not an independent authentication mechanism**. Browsers still attach cookies automatically per rules, so cookie/session APIs need **CSRF protection** on state-changing operations and Origin checks where appropriate. `HttpOnly` prevents JS cookie reads but does not stop all XSS/CSRF attacks.

**SPA/mobile public clients must never embed a client secret expecting it to stay confidential inside binaries or JavaScript.** With OIDC/OAuth, use appropriate flows like Authorization Code + PKCE; store tokens only where allowed by your threat model, minimize long-lived storage, and sanitize telemetry. Never put access/refresh tokens in redirect query URLs, local logs, or analytics.

### 5.3. Refresh-Token Rotation

Some authorization servers issue a **new refresh token on each refresh**, invalidating the prior one and tracking a **token family**. If an old refresh token is reused after rotation, it signals possible theft: revoke the family, force re-authentication, and investigate. Because **races can occur between two legitimate tabs/requests**, synchronize refreshes client-side or design grace/reuse handling per IdP policy—never disable replay detection just to avoid races.

Do not implement refresh-token rotation inside a REST resource server whose only job is verifying access tokens when an **OAuth Authorization Server/IdP** already exists. Tokens may be opaque or JWT; rapid revocation depends on introspection, token stores, denylists, or TTLs—not merely `exp`.

## 6. Rotating API Keys and Client Secrets Without Downtime

**Rotation** replaces an active credential with a new one. **Revocation** invalidates a credential. These differ: routine rotation needs an **old/new overlap window** so consumers migrate smoothly; when a credential is stolen, prioritize early revocation over continuity and trigger incident response.

### 6.1. Routine Rotation Runbook

| Step | Issuer / Consumer | Exit Criterion |
|---|---|---|
| **1. Inventory** | Identify owner, consumers, scope, TTL, version, dependencies | Know who is affected and how to roll back |
| **2. Provision** | Create **v2** in secret manager/IdP while keeping **v1** valid | v2 works in test environments |
| **3. Dual acceptance** | Provider accepts v1/v2 during grace window if protocol permits | Zero disruption to live traffic |
| **4. Distribute** | Update secret references/mounts; refresh provider/client pools | Workloads load v2 without exposing values |
| **5. Cut over** | Use v2 exclusively for new requests/signing; v1 verifies in-flight only | Track error/success rates by **key version ID** |
| **6. Verify** | Audit all consumers, slow jobs, batches, queues, DR sites | Zero legitimate traffic still using v1 |
| **7. Revoke** | Disable/revoke v1, purge unnecessary copies | Test confirms v1 rejected; update audit log |

The **grace window** depends on TTLs, refreshes, caches, and offline consumers. If a provider allows only **one active key**, schedule a hard cutover rather than assuming dual-key support.

**Bounded rollback:** if v2 breaks *and v1 was not compromised*, you may temporarily fall back during the planned window. If v1 was compromised, **never roll back to a compromised credential** just to restore availability.

### 6.2. Java/Spring Reading Fresh Credentials per Call

~~~java
interface CredentialProvider {
    // Loaded from a cache refreshed by the secret manager, never from Git.
    String currentApiKey();
}

@Component
class PartnerOrderClient {
    private final WebClient webClient;
    private final CredentialProvider credentials;

    PartnerOrderClient(WebClient.Builder builder,
                       CredentialProvider credentials) {
        this.webClient = builder
            .baseUrl("https://partner.example.com").build();
        this.credentials = credentials;
    }

    Mono<OrderDto> get(String orderId) {
        return Mono.defer(() -> webClient.get()
            .uri("/v1/orders/{id}", orderId)
            .headers(h -> h.set("X-Api-Key", credentials.currentApiKey()))
            .retrieve()
            .bodyToMono(OrderDto.class));
    }
}
~~~

`Mono.defer` resolves the credential at **subscription time**, avoiding capturing a stale key when assembling the pipeline. `CredentialProvider` must use **atomic snapshots/versions**, synchronized refreshes, bounded TTLs, secret-manager outage handling, and zero key logging. Never retry `401` indefinitely: distinguish an expired key from insufficient permissions, rate limits, or provider policy. For OAuth bearer APIs, send `Authorization` and manage token caching through the OAuth client—never convert it into a custom API-key header.

**On the verifier side:** when an API key is a high-entropy random string, store a **protected peppered digest/HMAC** and `keyId` for lookup, compare verification digests in constant time, and avoid plaintext storage unless recovery is required by business rules. Never build user password authentication out of a single SHA-256 hash; passwords require dedicated KDFs like Argon2id/bcrypt/scrypt.

## 7. Rotating JWT Signing Keys and JWKS: Distinct from Rotating Access Tokens

In asymmetric JWT systems, the **Authorization Server/IdP** holds private signing keys while **resource servers** fetch **public verification keys** from a trusted JWKS endpoint. `kid` in the JWT header identifies the key version—**it is neither a secret nor a URL that clients may tell the server to fetch**.

~~~json
{
  "keys": [
    {"kty":"RSA","kid":"signing-2026-11","use":"sig","alg":"RS256",
     "n":"<public-modulus>","e":"AQAB"},
    {"kty":"RSA","kid":"signing-2026-12","use":"sig","alg":"RS256",
     "n":"<new-public-modulus>","e":"AQAB"}
  ]
}
~~~

This is a **mock JWKS, not valid keys**. **Never put private keys, HMAC signing secrets, or tokens in JWKS**. For HMAC `HS256`, verifiers share the same secret, which must be distributed via a secret manager across the trust boundary—never published in a public JWKS.

### 7.1. Zero-Downtime Signing Key Rollover

~~~text
T0: JWKS has public key K1; IdP signs tokens with private K1
T1: Publish public K2 in JWKS, continue signing with K1
T2: Wait for resource servers/caches to receive K2; test K2 verification
T3: IdP starts signing new tokens with K2; JWKS still holds K1 + K2
T4: Wait for unexpired K1 tokens to expire + clock skew/cache budget
T5: Remove K1 from JWKS; revoke/archive private K1 per policy
~~~

During T3–T4, unexpired K1 tokens must still verify; JWKS caches may refresh only periodically. Never remove K1 immediately after publishing K2. Opaque tokens/introspection have different revocation mechanics than JWTs.

### 7.2. Verifiers Must Block Forged JWTs Even When JWKS Is Valid

Resource servers must validate **signatures with allowed algorithms**, `iss`, `aud`, `exp`, `nbf` where present, reasonable clock skew, and endpoint scopes/roles. Never accept `alg=none`, never switch algorithms based on untrusted headers, and never use `kid` as a file path, SQL input, or URL; look up keys only in the **configured trusted JWKS origin**. A JWT with a valid signature for another API's audience **must still be rejected**.

**A compromised signing key is not routine rollover:** do not keep K1 active "until TTL expires" if an attacker can forge new tokens. Rotate to K2, **remove K1 from trust**, consider invalidating sessions/refresh tokens, apply denylists/introspection/re-auth as needed, and follow incident communication procedures. For K1-issued tokens, broad logouts may occur; that is a necessary security trade-off to anticipate.

## 8. Spring Security: Verify Bearer Tokens, Never Hand-Parse JWTs

A Spring Boot resource server should use **Spring Security OAuth2 Resource Server**, never extract `Authorization`, Base64-decode the JWT, and trust its claims directly. Example configuration for Bearer JWTs:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://idp.example.com/issuer
# Add audience validation per contract: orders-api.
# JWKS URI/TTL are governed by trusted issuer/runtime config.
~~~

~~~java
@Configuration
class ApiSecurityConfig {
    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .sessionManagement(s ->
                s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(a -> a
                .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().authenticated())
            .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

This example is for **Spring MVC/Servlet, Boot 3.x**: it needs Spring Security/resource-server dependencies, trusted issuer/JWKS settings, and an **`orders-api` audience validator** before production. `issuer-uri` supports discovery/issuer validation as configured; **never assume audience is verified solely because a JWT signature is valid**. Roles/scopes matter only after token verification; the service still needs BOLA/tenant checks per order.

**CSRF:** the example is a stateless bearer API with no cookie/session setup. Adjust CSRF only after identifying client authentication and state-changing methods; if browsers auto-send session cookies, enforce CSRF protection. Bearer JWTs in `Authorization` headers **must never be logged** even on `401`/`403`/`500`.

To log authentication failures, record only **error category**, status, request ID, and safe endpoint/route. Never log raw tokens, `Jwt.getTokenValue()`, full `Authentication`/principal claims, or token-endpoint bodies. In `@RestControllerAdvice`/`AuthenticationEntryPoint`, return neutral Problem Details without exposing token values or key configurations.

## 9. When a Secret Leak Is Detected: Emergency Procedure

Suppose a `client_secret` appears in CI output or a private signing key lands in an image layer. **Do not merely delete the log line or push a new commit**: contents may already be downloaded, synced, backed up, or accessed by third parties.

1. **Scope the leak:** secret type, credential ID/version, issuing system, permissions, exposure window, affected artifacts/logs, and impacted consumers. Never paste the raw secret into an incident ticket.
2. **Contain:** revoke read access and lock publications/artifacts if needed; preserve evidence per procedure while restricting access.
3. **Rotate/revoke:** issue new credentials and **disable the leaked credential as early as safely possible**. For signing keys, you may need to invalidate old tokens and force re-authentication; for DB keys, manage connection pools and active sessions.
4. **Assess impact:** query audit logs, anomalous requests, data scope, and access logs; never assume "no observed abuse" means "no abuse occurred."
5. **Recover:** verify consumers run on new credentials; watch 401/403s, latency, and downstream errors; remove old credentials from trust stores and artifacts.
6. **Prevent recurrence:** fix log pipelines, secret scanning, IAM/RBAC, and TTL/rotation policies; purge copies from Git history, backups, and exports per retention/compliance policy.

**Emergency rotation and routine rotation have different SLOs**: routine favors zero downtime via overlap; emergency favors **shrinking the attacker's usability window**, accepting controlled disruption. Record *detection → revocation → recovery* timestamps and verify the old key is genuinely rejected.

## 10. Security Testing: Zero Token Logging and Effective Rotation

| Case | Input / Event | Mandatory Outcome |
|---|---|---|
| S01 | Send `Authorization: Bearer SECRET_SENTINEL` | Sentinel absent from app/access/error logs, traces, and responses |
| S02 | `401` from bad/expired token | Proper status/challenge, never echoes token or JWT claims |
| S03 | Valid caller with wrong scope/tenant | `403`/`404` per policy, no resource leak |
| S04 | API keys v1/v2 during overlap window | Both credentials valid **only within the permitted window** |
| S05 | After revoking v1 | v1 rejected, v2 keeps working |
| S06 | JWT signed with K2 once JWKS publishes K1+K2 | Resource server verifies `kid` K2 |
| S07 | Token signed with K1 after emergency revocation | Rejected; stale cache never trusted past policy |
| S08 | JWT with valid signature but wrong `aud`/`iss` | `401`, never becomes principal |
| S09 | JWT with `alg=none` or anomalous `kid` | Rejected, never fetches JWKS from token-suggested URL |
| S10 | Secret manager refresh failure | No secret/config logged; fallback/fail-closed per policy |
| S11 | Batch job using old credential post-cutover | Alerted via version ID, never logs key |
| S12 | Token appears in simulated CI fixture/dump | Secret scanning/DLP detects and blocks artifact |

### 10.1. Java Test Asserting Filter Output

~~~java
@Test
void requestLoggingNeverPrintsBearerToken() throws Exception {
    String marker = "SECRET_SENTINEL_DO_NOT_LOG";
    var logger = (ch.qos.logback.classic.Logger)
        LoggerFactory.getLogger(SafeRequestLogFilter.class);
    var appender = new ListAppender<ILoggingEvent>();
    appender.start();
    logger.addAppender(appender);

    try {
        var req = new MockHttpServletRequest("GET", "/v1/orders/o-42");
        req.addHeader("Authorization", "Bearer " + marker);
        var res = new MockHttpServletResponse();
        new SafeRequestLogFilter().doFilter(
            req, res, (request, response) -> {});

        assertTrue(appender.list.stream().noneMatch(
            event -> event.getFormattedMessage().contains(marker)));
    } finally {
        logger.detachAppender(appender);
        appender.stop();
    }
}
~~~

Uses JUnit 5, Spring `MockHttpServletRequest`/`Response`, SLF4J, and Logback Test `ListAppender`. It tests the **filter's logger**, which does not prove gateways, APMs, HTTP wiretaps, or other exception handlers avoid logging tokens; add **integration tests capturing the entire pipeline** and verify telemetry configs in production-like environments.

### 10.2. Test Rotation in Phases, Not Just "New Key Works"

Build a mock secret provider with **key IDs v1/v2**. Test: provision v2 → requests using v1 and v2 succeed during overlap → all consumers migrate to v2 → revoke v1 → v1 requests fail while v2 continues working. For JWTs, publish public K2 before signing with K2, verify `iss/aud/exp/kid`, and simulate JWKS caches and K1 removal timing. Also test **asynchronous rotation, network timeouts, and non-compromise rollbacks**.

Never use real production secrets in tests; use sentinels or isolated test keys. Negative tests checking `Authorization` leakage in responses, logs/traces, and issue metadata are just as important as 200 status tests.

## 11. Exercise and Solution

**Scenario:** a Spring Boot worker calls a partner API using `X-Api-Key` read from an environment variable. Today the key appeared in debug logs; the partner permits at most two active keys concurrently. Propose remediation and prove the incident is resolved.

**Solution hints:** (1) treat the key as compromised; audit logs/artifacts and restrict access without pasting the secret into tickets; (2) issue v2 in the secret manager and deliver it to workers; (3) verify v2 works and migrate all consumers and batch jobs to v2; (4) **revoke v1 early**, verify v1 is rejected, and audit suspicious requests; (5) disable debug/wiretap logging, enforce logging allowlists and secret scanning; (6) test that sentinel values never appear in app/gateway/APM logs and that restarts/reloads keep using v2.

**Open question:** if the **JWT signing private key** itself is compromised, should you wait for old access tokens to expire before removing K1 from JWKS? **No**: that applies to *routine rotation*, not *compromise*. Remove the compromised key from trust early, handle tokens/sessions signed by it, and assess re-authentication impact.

## 12. Production Checklist and References

- [ ] No secrets/tokens in Git, images, CI output, URLs, logs/traces/metrics, or error responses.
- [ ] Secrets generated securely, with owner/TTL/scope, stored in secret manager/KMS/HSM under least-privilege IAM.
- [ ] Consumers reload by version; tested startup, refresh failures, rotation overlap, and revocation.
- [ ] JWT verifiers check signature/algorithm, `iss`, `aud`, `exp`; JWKS publishes only public keys.
- [ ] Access/refresh tokens have appropriate TTLs and replay/rotation policies; cookies/sessions have CSRF controls.
- [ ] Logs/telemetry use **allowlists** with retention/access audits, not merely regexes matching `password`.
- [ ] Emergency runbooks specify owners, revocation steps, verification that old keys fail, and incident observability.
- [ ] Security tests cover unit, HTTP integration, gateway, CI, and secret scanning.

**References:** [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html), [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750), [RFC 9700 — OAuth 2.0 Security BCP](https://www.rfc-editor.org/rfc/rfc9700), [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725), [Spring Security OAuth2 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html), [Kubernetes Secrets good practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

**Conclusion:** protecting credentials is **lifecycle management**, not encryption at a single point. Secrets must be delivered across trust boundaries, **kept out of logs and traces**, rotated by version, and **genuinely revoked** when exposed. Contract-compliant HTTP/Java/Spring is only secure when issuance, usage, observability, testing, and incident response are all controlled.
