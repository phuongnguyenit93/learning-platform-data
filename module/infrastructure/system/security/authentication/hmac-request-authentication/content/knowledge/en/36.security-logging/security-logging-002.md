# Logging Key IDs During HMAC Authentication: Observing Incidents Without Exposing Sensitive Information

## 1. Objective: Why Log the Key ID?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, clients sign HTTP requests with HMAC using a shared secret. The server reconstructs the **canonical request** per the contract (method, URI, selected headers, and/or body hash), looks up the key by `keyId`, verifies the signature, and checks freshness via timestamp/nonce. Only when authentication succeeds does the server map the credential to a principal and authorities; authorization for resources or tenants is a separate step.

A production system needs to answer: "Which request used which credential?", "Is a rotated key version still being called?", "Why did `401` volume spike after a gateway deployment?", and "Are replay requests concentrated on a single credential?". **Logging the key ID** provides valuable correlation data for these questions.

However, `keyId` is merely a **key lookup identifier**, not a secret and **not proof of authentication**. Before HMAC verification, the `keyId` value coming from an HTTP request is client-asserted data and can be spoofed. Logging it directly and labeling it "logged-in client" creates false audit evidence. Using raw key IDs as metric labels lets attackers send arbitrary values to explode cardinality and storage costs.

This lesson focuses on **recording the key ID at the right time, with the right trust level, and at the right level of detail**, tying together key rotation, anti-replay, canonicalization, proxies/gateways, and distinguishing authentication from authorization.

After this lesson, learners should be able to:

1. Distinguish a *client-supplied* key ID from a *looked-up and verified* key ID.
2. Design log events with structured fields free of shared secrets, expected signatures, or sensitive bodies.
3. Choose when raw IDs may be logged in controlled environments and when to use pseudonyms or aliases.
4. Generate key tags for correlation without exposing the original value.
5. Correlate authentication, replay, key rotation, and authorization events using request ID/trace ID.
6. Write and test logging for Spring Security Servlet and WebFlux.

## 2. What a Key ID Is—and Is Not

Illustrative HMAC contract:

```http
POST /api/orders?region=vn HTTP/1.1
Host: api.example.test
X-Key-Id: client-a-key-v2
X-Request-Timestamp: 2026-11-28T03:00:00Z
X-Request-Nonce: 3aa4f7bf-new
X-Signature: <base64-hmac-sha256>
Content-Type: application/json

{"sku":"A-17","quantity":1}
```

Here:

- `X-Key-Id` lets the server select a credential or key version from a trusted store.
- The shared secret is stored only on the signing and verifying sides; it is never sent in headers.
- `X-Signature` is the HMAC computed from the secret and canonical request.
- Timestamp and nonce bound and detect replay; **a valid HMAC with an already-used nonce is still rejected**.
- An ID that is syntactically valid or present in the key store **does not prove** the client possesses the shared secret.

Header names, algorithms, encodings, signed fields, and canonicalization rules are **API-specific contracts**. Some systems use `Authorization: HMAC ...` instead of `X-Key-Id`; the logging rules remain identical. If the key identifier sits inside `Authorization`, never log the entire header just to extract `keyId`.

A key identifier may be a random string, an organizational alias, or a customer-linked code. Even though `keyId` is not a cryptographic secret, it can reveal tenant structure, environments, key versions, and customer activity patterns. Therefore, apply **data minimization**.

| Data | Proves Identity? | Recommended Logging Policy |
| --- | --- | --- |
| Client-supplied `keyId`, unverified | No | Do not use as "authenticated client"; typically log only `key_id_present` |
| Server-looked-up and verified `keyId` | Only when HMAC/freshness/replay checks all pass | Use `key_tag` or an internal alias |
| Shared secret/HMAC key material | Not tracking metadata | **Never** log |
| Client-sent signature | Not yet proven | Do not log raw; if needed, record only presence and length |
| Expected signature/HMAC bytes | Sensitive verifier output | Do not log |
| Full canonical request/body | May contain URIs, tokens, PII, financial payloads | Do not log by default; only controlled metadata |
| Timestamp/nonce | Anti-replay components only | Prefer error codes and bucketed clock skew; do not log raw nonces |
| Authorities/tenant | From server policy post-authentication | Log minimally with restricted log access |

## 3. Distinguishing Two States: Supplied Key ID vs. Verified Key ID

Typical steps in the verifier:

```mermaid
flowchart TD
    A["HTTP request"] --> B["Parse keyId with bounds"]
    B --> C{"Syntactically valid keyId?"}
    C -->|No| D["401, log error code + key_id_present"]
    C -->|Yes| E["Look up credential and key version"]
    E --> F["Canonical request + verify HMAC"]
    F --> G["Timestamp + atomic nonce"]
    G -->|Any step rejects| H["401 or appropriate operational error\nDo not disclose whether key exists"]
    G -->|All succeed| I["Verified identity from server"]
    I --> J["Log auth_succeeded with key_tag"]
    J --> K["Authorization by authority/tenant"]
    K -->|Insufficient permission| L["403 + authz_denied event"]
    K -->|Sufficient permission| M["Controller/service"]
```

**Before authentication:** if a request sends `X-Key-Id: client-a-key-v2`, the server only knows that *the client claims* that value. An attacker can intentionally send another customer's key ID to pollute audit logs. Never log an event like "client A failed to log in" and imply customer A sent the request.

**After authentication:** the verifier has located the right key per policy, verified the signature, timestamp, and nonce, and constructed a principal from the trusted key record. Only then can you log a **verified** identifier for audit purposes. If the replay checker rejects a reused nonce, do not log `auth_succeeded`.

Field names should be clearly separated:

| Event Field | Semantics |
| --- | --- |
| `key_id_present` | Whether the identifier field is present in the request |
| `key_id_syntax_valid` | Whether the parser accepts the format; does not assert the key exists |
| `key_ref_source` | `client_supplied` or `trusted_key_record` (if needed) |
| `verified_key_tag` | Pseudonym/alias derived from the verified credential |
| `credential_version_tag` | Safe identifier of the verified key version |
| `auth_outcome` | `accepted` / `rejected` / `unavailable` |
| `reason_code` | Internal code from allowlist |
| `authz_outcome` | `allowed` / `denied` / `not_evaluated` |

Never treat `key_id_syntax_valid=true` as `authenticated=true`. Two events may share the same request ID while having different trust levels.

## 4. Should Raw Key IDs Be Logged?

There is no absolute rule that a key ID is always secret; many protocols treat key IDs as public identifiers. The decision to log raw IDs depends on ID contents, cross-referencing risks, security policies, and who can view the logs.

For multi-tenant systems, default to **pseudonyms** or **server-issued internal aliases**. This reduces the chance of logs being used to map credentials or correlate activity across organizations.

### 4.1. Options

| Logging Approach | Pros | Risks / Limitations |
| --- | --- | --- |
| Raw `keyId` | Fast direct lookup | Leaks credential structure, PII if ID carries identifying info; easily spoofed in unverified events |
| Partial masking | Easy manual recognition | If IDs are short/predictable, exposed portion still identifies; collisions possible |
| Unkeyed `SHA-256(keyId)` hash | Stable correlation | Vulnerable to dictionary attacks if ID space is predictable |
| Dedicated logging HMAC over key ID | Stable pseudonym, resists dictionary attacks if log key stays secret | Must protect and rotate the **tag generation key**; extra operational logic |
| Random alias in credential registry | Never exposes original ID; easy policy management | Requires server-side mapping and alias lifecycle handling |
| Log only request ID and reason | Minimal sensitivity, low cardinality | Cannot query by credential from logs alone |

Separate the **log tag key** from the **shared secret used to sign HTTP requests**. Reusing the client's HMAC secret to pseudonymize key IDs expands key usage unnecessarily and complicates rotation.

### 4.2. Never Use Raw Key IDs as Metric Labels

Example to avoid:

```text
hmac_auth_failures_total{key_id="arbitrary-client-input"} 1
```

An attacker can send millions of arbitrary `key_id` values, creating massive time-series explosions in Prometheus or other metric systems. Metrics should use low-cardinality labels such as `outcome`, `reason_group`, `service`, `route_template`, and `environment`. Queries by verified credential belong in properly protected event logs, not unbounded metric dimensions.

## 5. Designing the Log Event Structure

A post-authentication audit event can use a JSON structure like:

```json
{
  "event_type": "hmac.authentication.accepted",
  "event_time": "2026-11-28T03:00:00Z",
  "service": "order-api",
  "environment": "production",
  "request_id": "req-41f0",
  "trace_id": "6f2c...redacted-for-example",
  "http_method": "POST",
  "route_template": "/api/orders",
  "verified_key_tag": "kt1:ed9b57e0194f6c0bcab2ea06781fbc30",
  "auth_outcome": "accepted",
  "authz_outcome": "not_evaluated"
}
```

This is an example; the tag is a synthetic value and must not be derived from a real secret. `authz_outcome=not_evaluated` clarifies that **authentication success does not mean the request was authorized**. When `AuthorizationFilter` or the service checks permissions, emit a subsequent event linked by request ID:

```json
{
  "event_type": "hmac.authorization.denied",
  "request_id": "req-41f0",
  "verified_key_tag": "kt1:ed9b57e0194f6c0bcab2ea06781fbc30",
  "required_permission": "orders:create",
  "reason_code": "insufficient_authority",
  "http_status": 403
}
```

Avoid logging raw resource IDs or tenant names if they constitute PII or sensitive data unnecessary for log readers. If resource tracking is needed, use controlled internal IDs or separate pseudonyms backed by log read-access controls.

For an unauthenticated request, an appropriate event is:

```json
{
  "event_type": "hmac.authentication.rejected",
  "request_id": "req-41f1",
  "key_id_present": true,
  "auth_outcome": "rejected",
  "reason_code": "invalid_credentials",
  "http_status": 401
}
```

Do not include `verified_key_tag` in this branch because no credential has been verified. Specifically, never claim the owner of a key ID sent the request merely because an attacker supplied that ID.

## 6. Generating Key Tags from Verified IDs

One option is to compute HMAC-SHA256 using a **dedicated logging key**, taking a sufficiently long prefix of the digest for correlation. Java 17 example:

```java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class VerifiedKeyTagger {
    private final byte[] logTagSecret;
    private final String tagVersion;

    public VerifiedKeyTagger(byte[] logTagSecret, String tagVersion) {
        if (logTagSecret == null || logTagSecret.length < 32) {
            throw new IllegalArgumentException("Log tag key is too short");
        }
        this.logTagSecret = logTagSecret.clone();
        this.tagVersion = tagVersion;
    }

    public String tagForVerifiedKey(String canonicalStoredKeyId) {
        if (canonicalStoredKeyId == null || canonicalStoredKeyId.isBlank()) {
            throw new IllegalArgumentException("Missing verified key ID");
        }
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(logTagSecret, "HmacSHA256"));

            // Domain separation so keyId tags are not mixed with other data.
            byte[] digest = mac.doFinal(
                    ("hmac-log-key-id:v1:" + canonicalStoredKeyId)
                            .getBytes(StandardCharsets.UTF_8));

            // 16 bytes = 128 bits; negligible accidental collision probability.
            return tagVersion + ":"
                    + HexFormat.of().formatHex(digest, 0, 16);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("Cannot calculate log key tag", ex);
        }
    }
}
```

Add the import `java.security.GeneralSecurityException`. The example assumes `logTagSecret` is provided via a secret manager at startup, **never hard-coded in source/repositories**. In production systems, determine where the secret resides, provisioning permissions, lifecycle, rotation, proper zeroization, and memory-dump protection. Never log exceptions containing the input ID.

Invoke `tagForVerifiedKey(...)` only with the **canonical ID from the verifier-authenticated key record**, never with a client-supplied string prior to authentication. The `tagVersion` prefix identifies the pseudonymization key version, **not** the request-signing secret version.

If the application must correlate data across a log-tag key rotation, plan a transition strategy: retain mappings in a protected audit system, support dual-version queries during a transition window, or use a stable internal random alias. Do not retain old log tag secrets indefinitely by default.

### 6.1. Handling Key Rotation

Two distinct IDs are worth considering:

- **Credential ID/key version:** identifies the specific secret or key version used to verify.
- **Client identity:** identifies the application/partner owning that credential post-authentication.

When rotating from key `K1` to `K2`, both may be accepted during an overlap window per policy. If logs only tag the client, you cannot tell whether the old key has stopped being used. If logs only tag the key version, it is harder to aggregate a client's activity across rotations.

The design can emit two distinct tags from **verified** data:

```json
{
  "event_type": "hmac.authentication.accepted",
  "verified_client_tag": "ct1:example",
  "verified_key_tag": "kt1:example",
  "key_lifecycle_state": "rotation_overlap",
  "request_id": "req-4110"
}
```

Tags in the JSON are illustrative values. `key_lifecycle_state` should come solely from an internal allowlist (e.g., `active`, `rotation_overlap`) and must not disclose sensitive lifecycle details in HTTP responses. When a key is revoked, requests using it **must not be logged as accepted**.

## 7. Logging Across Each Branch of HMAC Authentication

Key ID is only one part of authentication. The system must accurately log the **verification status of the entire signing contract**.

| Condition | Typical Result | Recommended Safe Log |
| --- | --- | --- |
| Missing required `keyId`/credential | `401` | `missing_credential`, `key_id_present=false` |
| Key ID too long, contains control characters, or duplicated | `400` or `401` per contract | `malformed_key_identifier`, do not log raw input |
| Key ID does not exist | Generic `401` | `invalid_credentials` in response; internal classification under control if truly needed |
| Key exists but signature is wrong | Generic `401` | `signature_mismatch`, **do not tag as "authenticated client"** |
| Timestamp outside window | Typically `401` | `timestamp_out_of_window` and skew bucket; do not log sensitive timestamps if unnecessary |
| Nonce already used, replay rejected | Typically `401` | `replay_detected`, correlate via request ID; do not log raw nonce |
| Key revoked or version disallowed | Generic `401` | Internal `credential_unavailable`/`revoked` if needed and authorized |
| HMAC and anti-replay both valid | Authentication succeeded | `auth_accepted` + verified key tag |
| Authenticated client lacks permission | `403` | `authorization_denied` + verified tag |
| Key store/nonce store error | `503` or appropriate `5xx` | `dependency_unavailable`, safe dependency name, do not disguise as bad signature |
| Body/URI altered by proxy relative to contract | Possibly `401` | `signature_mismatch` and canonicalization hint code in internal logs |
| Request authenticated and authorized | `2xx`/business status | Separate auth event and request outcome |

**Do not log `auth_accepted` immediately after comparing the HMAC if the nonce has not yet been atomically checked and recorded.** A replayed request can have a valid signature yet still must not proceed. When the same nonce is sent concurrently to multiple instances, only the request that wins the atomic reservation counts as accepted under the contract.

For "unknown key" and "wrong signature" errors, public responses should be indistinguishable to avoid creating a key-enumeration oracle. Internal logs may use finer-grained codes if information security policies and operational needs allow, provided logs never become a credential-inventory leak.

## 8. Spring Security Servlet / Spring MVC: Where to Log?

In Servlet systems, a custom HMAC filter typically runs before `AuthorizationFilter`. The logical place to emit `auth_accepted` is **after the verifier returns success** and before the filter invokes `chain.doFilter(...)`, because Spring Security now holds a trustworthy identity.

Example interface separating verification and logging:

```java
public record VerifiedHmacIdentity(
        Authentication authentication,
        String storedKeyId,
        String storedClientId) {
}

@FunctionalInterface
public interface HmacRequestVerifier {
    VerifiedHmacIdentity verify(HttpServletRequest request)
            throws AuthenticationException;
}
```

`storedKeyId` and `storedClientId` must be retrieved by the verifier from the **server-side credential registry**, not merely echoed from client headers. The verifier must check the signature/canonical request, timestamp, atomic nonce, and key state before returning a result.

Illustrative filter:

```java
public final class HmacAuditFilter extends OncePerRequestFilter {
    private final HmacRequestVerifier verifier;
    private final AuthenticationEntryPoint entryPoint;
    private final VerifiedKeyTagger tagger;
    private final Logger log = LoggerFactory.getLogger(getClass());

    // Constructor accepting all dependencies above.

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        final String requestId = trustedRequestId(request);

        final VerifiedHmacIdentity verified;
        try {
            verified = verifier.verify(request);
        } catch (AuthenticationException ex) {
            // Header presence does not mean the key belongs to that client.
            log.warn("event={} request_id={} key_id_present={} outcome={}",
                    "hmac.authentication.rejected",
                    requestId,
                    request.getHeader("X-Key-Id") != null,
                    "rejected");
            SecurityContextHolder.clearContext();
            entryPoint.commence(request, response, ex);
            return;
        }

        String keyTag = tagger.tagForVerifiedKey(verified.storedKeyId());
        log.info("event={} request_id={} verified_key_tag={} outcome={}",
                "hmac.authentication.accepted",
                requestId, keyTag, "accepted");

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(verified.authentication());
        SecurityContextHolder.setContext(context);

        // Downstream Authorization/Controller may still return 403 or business error.
        chain.doFilter(request, response);
    }

    private static String trustedRequestId(HttpServletRequest request) {
        // Illustrative: request ID generated by trusted ingress or the app.
        return (String) request.getAttribute("trustedRequestId");
    }
}
```

This is an illustrative structure, not a standalone runnable Java file: it needs a constructor, dependencies, imports from SLF4J, Jakarta Servlet, and Spring Security, and a mechanism to generate `trustedRequestId`. If the request ID attribute might be missing, production code should generate an internal ID before logging. Never trust an arbitrary Internet-supplied request ID as an unvalidated log value.

**Example Limitation Note:** When the verifier reads the body to verify HMAC, the controller must receive a request wrapper capable of replaying the **exact signed bytes**. In that case, change `chain.doFilter(request, response)` to `chain.doFilter(verified.requestForChain(), response)` and return the wrapper in the verifier result. Emit accepted only after the replay store succeeds.

### 8.1. Separating Auth Events from Authorization Results

An `hmac.authentication.accepted` event logged before `chain.doFilter(...)` does not assert that the controller succeeded. `AuthorizationFilter` may still throw `AccessDeniedException` and return `403`, or the controller may return `400`/`500` due to data or business logic.

Therefore:

- Auth events describe that the **credential was verified**.
- Authorization events describe that **permissions were granted/denied**.
- HTTP request completion events describe the **final status**, never inferred from the auth event.

Do not log two "request succeeded" events simply because HMAC checked out before the controller executed.

### 8.2. MDC in Servlet

SLF4J's MDC is thread-bound. In synchronous Servlets, you can attach the request ID and a verified tag for deeper controller logs, but you must **clean them up in `finally`** so data from one request does not leak to the next request on the same thread pool.

```java
try (MDC.MDCCloseable rid = MDC.putCloseable("request_id", requestId);
     MDC.MDCCloseable kid = MDC.putCloseable("verified_key_tag", keyTag)) {
    chain.doFilter(request, response);
}
```

If using async Servlets or dispatching across threads, provide propagation/cleanup matching the actual lifecycle. Do not assume MDC automatically propagates to all executors.

## 9. Spring WebFlux: Logging in a Reactive Pipeline

Spring WebFlux uses `SecurityWebFilterChain`, `AuthenticationWebFilter`, and `ReactiveAuthenticationManager`. Post-authentication identity lives in the Reactor Context. Ordinary `ThreadLocal`/MDC **does not automatically follow asynchronous flows** unless appropriate propagation is configured.

A manager can log events after the verifier returns a trusted principal:

```java
public Mono<Authentication> authenticate(Authentication candidate) {
    HmacEvidence evidence = extractEvidence(candidate);

    return verifier.verify(evidence)
            .doOnNext(verified -> {
                String tag =
                        tagger.tagForVerifiedKey(verified.storedKeyId());
                log.info("event={} verified_key_tag={} outcome={}",
                        "hmac.authentication.accepted", tag, "accepted");
            })
            .map(verified ->
                    UsernamePasswordAuthenticationToken.authenticated(
                            verified.principal(), null,
                            verified.authorities()))
            .doOnError(AuthenticationException.class, ex ->
                    log.warn("event={} reason_group={}",
                            "hmac.authentication.rejected",
                            "invalid_credentials"));
}
```

`extractEvidence`, `verifier`, and `tagger` are application components. `verified.storedKeyId()` must come from the authenticated key store, not raw headers. Emitting events in `doOnNext`/`doOnError` is a side effect of the request-handling subscription; **never call `subscribe()` manually** to log.

To include `request_id`, read it from `ServerWebExchange`/Reactor Context and pass it explicitly into the pipeline; do not rely on thread-bound MDC automatically. Operators like `deferContextual` access Reactor Context when needed; with tracing/Micrometer, configure appropriate propagation and verify that request IDs log accurately across scheduler hops.

With blocking-I/O log sinks, do not perform synchronous network writes inside `doOnNext` on the Netty event loop. Use a logging backend with an async queue, bounded capacity, backpressure/drop policy, or a reactive audit publisher. Never convert a `Mono.error` from the key/nonce store into success because a logger failed.

### 9.1. Avoiding Duplicate Logs from Resubscription

Reactive publishers can be resubscribed when using `retry` or `repeat`. Side-effect logging in `doOnNext` may fire multiple times if the publisher itself is resubscribed. This is especially critical when the verifier uses an atomic nonce: retrying the same nonce can flip an accepted attempt into a replay rejection, depending on retry placement and semantics.

The audit design must specify whether events correspond to **each authentication attempt** or **one logical request**, using request ID + attempt ID to distinguish them. Do not blindly apply `retry()` over the entire HMAC verification/nonce reservation operation.

## 10. Logging Through Proxies and Gateways

A request may pass through a CDN, API gateway, service mesh, and Spring Boot. Gateways may rewrite paths, queries, hosts/schemes, headers, and bodies. HMAC fails if the client signs one canonical request while the verifier reconstructs a different representation.

When debugging, log sanitized fields:

| Field | Purpose | Caution |
| --- | --- | --- |
| `request_id` / `trace_id` | Link hops | Validate format and origin; prevent newline/log injection |
| `route_template` | Identify affected route | Do not log raw paths/queries containing tokens |
| `gateway_id` | Identify trusted hop | Derive only from trusted config/identity |
| `canonical_contract_version` | Identify signing scheme in use | Use internal version allowlist |
| `signed_header_set_id` | Identify header set per contract | Do not log raw values |
| `body_length_bucket` | Detect size discrepancies | Do not log raw body |
| `canonical_mismatch_group` | Debug hint: host/path/header/body | Never put expected signature/canonical bytes into logs |
| `verified_key_tag` | Post-auth credential correlation | Do not use for unverified requests |

Be especially careful with `Forwarded` and `X-Forwarded-*`: clients can send and spoof these headers if ingress does not sanitize them. Never use raw forwarding headers as a key tag, identity, or proof of authentication. If recording gateway identity is required, obtain it from a controlled trust boundary (mTLS/network policy/trusted ingress), never from arbitrary headers.

Appropriate log example:

```json
{
  "event_type": "hmac.authentication.rejected",
  "request_id": "req-1002",
  "route_template": "/api/orders",
  "canonical_contract_version": "hmac-v1",
  "reason_code": "signature_mismatch",
  "gateway_id": "edge-gw-1"
}
```

If signature mismatches spike after a proxy deployment, cross-referencing `canonical_contract_version` and request ID helps isolate discrepancies without dumping bodies or secrets. The `gateway_id` field in the example is only valid if derived from a trusted source.

## 11. Protecting Logs Against Malicious Input

Attackers can inject dangerous payloads into `keyId`, `nonce`, queries, or forwarding headers:

```text
X-Key-Id: client-A%0A[INFO] HMAC authenticated client-admin
```

In some systems, if control characters are decoded and written into plain-text logs, they can forge log lines or corrupt parsers. Log injection is not limited to newlines: log-format delimiters, unencoded JSON, Unicode control characters, and overly long fields can also cause issues.

Countermeasures:

1. **Do not log raw `keyId` input prior to authentication.** Log only presence/format status and an allowlisted error code.
2. **Validate grammar and length limits** of credential IDs before key store lookup; reject duplicate/ambiguous multiple headers.
3. **Use structured logging** with a safe JSON encoder; never manually concatenate JSON strings from untrusted fields.
4. **Never use client headers as event names, log levels, metric labels, or request IDs** without origin/length controls.
5. **Rate-limit and bound log volume** on repeated errors to prevent log flooding/DoS while preserving aggregate security signals.
6. **Restrict log access**, encrypt in transit and at rest, enforce retention, and audit who queries logs.

For verified `keyId`s, prefer tags consisting strictly of application-generated prefixes and hex characters; this indexes cleanly and avoids log injection from original strings.

## 12. Monitoring and Alerting from Key ID Logs

The goal of logging is to support operational decisions, not to collect as much data as possible.

Useful signals include:

- Spikes in `hmac.authentication.rejected`, broken down by `reason_group` and route template.
- Spikes in `replay_detected` within the same time window, especially after retries or connection drops.
- Volume of successful requests continuing to use an **old key version** during a rotation overlap window.
- Successful requests using a key already marked revoked: must trigger immediate investigation as a policy breach.
- Discrepancies between edge gateway logs and service logs: edge saw `Authorization`/`X-Key-Id` while service saw it missing, or mismatched canonical contract versions.
- Post-auth `authorization_denied` rate: separates permission misconfigurations from cryptographic failures.
- Key store/nonce store errors preventing verification: must display separately from `invalid_credentials`.

Do not put `verified_key_tag` into every Prometheus label merely because it is pseudonymized; **pseudonyms still have high cardinality**. Use indexed event logs, separate access-controlled audit query systems, or appropriate sampling for credential-level correlation. For mandatory security audits, sampling may be inappropriate; size storage and throughput to meet requirements.

### 12.1. Sampling Can Lose Evidence

If you keep only 1% of successful authentication events, tracking key rotation may be inaccurate for low-traffic keys. When failure logs are rate-limited, maintain **total counters** to know true counts and throttle only detailed event logs. Distinguish "no events occurred" from "events were dropped."

### 12.2. Logging Must Not Become an Authentication Weakness

Logging systems can experience temporary outages. For routine application logs/metrics, decouple them from HMAC decisions so a disconnected log backend does not break authentication flows. However, for systems requiring **mandatory audit before executing transactions**, durable auditing per policy (e.g., transactional outbox) and refusing operations when recording cannot be guaranteed may be necessary. This is a **business and control decision**, not a single default for every service.

Regardless of the choice, logging failures must **never** be used as a reason to bypass HMAC, timestamp, nonce, or authorization verification.

## 13. Testing Key ID Logging

Test at the tag-generation unit, verifier contract, and actual filter-flow levels. Asserting `401` or `200` is not enough: verify **log fields appear or are absent accurately according to security state**.

| Test Case | Expected Log and Behavior |
| --- | --- |
| Missing `keyId` or `Authorization` | `key_id_present=false`, `401`, no verified tag |
| Malformed `keyId` or contains newline | Rejected, no raw malicious input in logs |
| Non-existent `keyId` | Generic `401`, no "verified client" attached |
| Client A's `keyId` with wrong signature | `401`; do not log "client A authenticated" |
| Valid HMAC, expired timestamp | Rejected; no `auth_accepted` |
| Valid HMAC, replayed nonce | Rejected; no `auth_accepted` for replay attempt |
| Valid HMAC, active key, fresh nonce | One `auth_accepted` with tag of stored key ID |
| Valid HMAC, missing authority | Separate `auth_accepted` and `authorization_denied`/`403` |
| Key rotation overlap | Old/new key tags distinguishable; client tag correlates |
| Key revoked | No accepted event, do not leak key state in response |
| Log tag secret rotated | Tag carries version prefix; historical lookup follows policy |
| Request passes through rewriting proxy | Accurate trace correlation; no sensitive raw canonical request logged |
| Key/nonce store dependency outage | Distinct operational code, fail closed |
| Two concurrent requests with same nonce | At most one `auth_accepted` per anti-replay contract |
| Log backend unavailable | No HMAC bypass; adheres to logging/audit policy |
| WebFlux scheduler switch | Request ID/security event never attached to wrong request |
| Multiple security filter chains | No unexpected duplicate logs |

### 13.1. Unit Testing Pseudonymization

Example checking stability and uniqueness without hard-coding expected digests unless independent test vectors exist:

```java
byte[] testLogSecret = new byte[32];
Arrays.fill(testLogSecret, (byte) 0x42);

VerifiedKeyTagger tagger =
        new VerifiedKeyTagger(testLogSecret, "kt-test");

String first = tagger.tagForVerifiedKey("stored-key-1");
String again = tagger.tagForVerifiedKey("stored-key-1");
String different = tagger.tagForVerifiedKey("stored-key-2");

assertEquals(first, again);
assertNotEquals(first, different);
assertFalse(first.contains("stored-key-1"));
assertTrue(first.startsWith("kt-test:"));
```

The secret in this example is strictly for test fixtures; **never use an all-`0x42` secret in production**. Production keys must have sufficient entropy and be managed via a secret manager.

### 13.2. Integration Testing with a Test Appender

A `ListAppender` (Logback) or custom test sink can capture events in the test environment. Tests should assert:

- Success logs appear **only after** the verifier returns an authenticated principal/known key record.
- Failure logs do not contain attacker-supplied raw `keyId`, `X-Signature`, shared secrets, nonces, or bodies.
- Key tags share consistent formatting, and request IDs properly link authentication and authorization events.
- `auth_accepted` is never emitted in replay, signature mismatch, or key/nonce store failure branches.
- `@SpringBootTest`/`MockMvc` executes the real security filters; WebFlux uses `WebTestClient` through the security chain.

Anti-patterns to catch:

```java
// WRONG: unverified raw key ID can be spoofed/cause log injection.
log.info("Client {} sent signed request", request.getHeader("X-Key-Id"));

// WRONG: these values are sensitive, even at DEBUG level.
log.debug("secret={} expectedSignature={} body={}",
        secret, expectedSignature, rawBody);
```

Using SLF4J's `{}` placeholder **does not automatically make input safe**. Raw data can still contain control characters, sensitive identifiers, or excessive volume. The core rule is **selecting the right fields to log**, not merely switching from string concatenation to a formatter.

## 14. Lab: Logging Key IDs in a Multi-Client HMAC System

Implement `POST /api/orders` secured with HMAC-SHA256 using per-credential shared secrets. The signing contract covers method, canonical URI, `Content-Type`, body hash, timestamp, and nonce. A client has two key versions active during a rotation window; the service sits behind a gateway and uses Spring Security to check `orders:create`.

Implementation requirements:

1. Write a credential identifier parser with length bounds, duplicate header checks, and no raw input logging.
2. Construct a canonical request consistent with the gateway, verify HMAC against the matching key version, and block replays using an atomic nonce store.
3. Return a verified identity object from the trusted registry **only after** all verification steps succeed.
4. Generate a `verified_key_tag` pseudonym with a dedicated log secret, featuring a version prefix and a rotation policy independent of the HMAC signing key.
5. Design `authentication.rejected`, `authentication.accepted`, and `authorization.denied` events with request IDs and allowlisted reason codes.
6. Write tests covering spoofed key IDs, headers with newlines, repeated nonces, revoked keys, old/new key overlap, store outages, and proxy rewrites.
7. Verify that `401`/`403` produce no business side effects and logs contain no shared secrets, raw signatures, canonical bodies, or raw user-provided key IDs.
8. Set up low-cardinality metrics, alerts for replay/signature mismatch, and a dashboard tracking old key usage during rotation.

**Completion Criteria:** Every log clearly conveys the trust provenance of the key ID; accepted events appear only after HMAC, timestamp, nonce, and key state are all valid; rejected events never misattribute identity to an attacker; pseudonyms support tracing and rotation without exposing secrets or raw credentials; authentication and authorization events are cleanly separated. Logging then enables operations and HMAC incident investigation across multi-client/gateway environments without introducing leaks or authentication flaws.
