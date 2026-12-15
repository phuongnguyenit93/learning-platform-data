# Signing Without Covering the Path — An HMAC Anti-Pattern That Breaks Target Binding of HTTP Requests

## 1. Problem: Valid Signature, Wrong Request Path

In **HMAC request authentication**, the client and server hold a *shared secret* to compute and verify the HMAC of a **canonical request**. The signing contract may include the HTTP method, URI, selected headers, timestamp, nonce, and body or body digest. The goal is to authenticate the party capable of using the secret and detect tampering with **the components actually signed**.

**The "signing without covering the path" anti-pattern** occurs when the HMAC signature does not bind the HTTP path—the path segment identifying the resource/route—even though the backend uses the path to select the endpoint, tenant, resource, or action. In that case, the same signature still matches if the path changes, as long as all other signed fields remain unchanged.

This lesson belongs to the **HMAC Anti-patterns** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. Learners must distinguish:

- **Integrity of signed parts:** The HMAC can be completely valid yet say nothing about an omitted path.
- **Authentication:** A valid credential only proves the request was signed with an accepted secret; it does not prove the request was signed for *the intended URL*.
- **Authorization:** Permissions on the target path/resource must still be checked independently; signing the correct path does not automatically grant access.
- **Replay protection:** Timestamp/nonce help prevent reusing the same request per policy, but do not automatically add the path into the signature.
- **HTTP pipeline:** Gateways, reverse proxies, servlet containers, and WebFlux may handle paths/encoding differently; only an explicit byte-level contract ensures consistent signing and verification.

Key takeaway: **an HMAC signature that does not cover the path cannot be used as proof that the request was sent to the intended path**. Do not assume every path modification leads to a successful exploit: TLS, intermediary controls, authorization, and nonce state can constrain individual scenarios. Nevertheless, lacking cryptographic binding to the path is an independent design flaw that must be fixed.

## 2. Concrete Example: Two URLs, One HMAC Signature

Suppose the application grants `partner-a` permission to operate on orders. The client prepares a request:

```http
GET /v1/orders/123 HTTP/1.1
Host: api.example.test
X-Key-Id: partner-a-key-1
X-Timestamp: 1795800000
X-Nonce: n-7d4f1c2a098b
X-Signature: <hmac-sha256-base64url>
```

The **flawed** contract only signs:

```text
BAD-HMAC-v1
GET
partner-a-key-1
1795800000
n-7d4f1c2a098b
<sha256-of-empty-body>
```

There is no `/v1/orders/123` line. Keeping method, key ID, timestamp, nonce, and body unchanged, the signature will be identical when the request-target becomes:

```http
GET /v1/orders/999 HTTP/1.1
Host: api.example.test
X-Key-Id: partner-a-key-1
X-Timestamp: 1795800000
X-Nonce: n-7d4f1c2a098b
X-Signature: <same-original-signature>
```

That is not a flaw in HMAC-SHA256; the server is verifying **the exact message, but the message omits an essential component**. The signature cannot detect changing `123` to `999`.

There are two important conditions:

1. **Nonce:** If the first request has already been accepted and the nonce atomically reserved, a second request reusing the nonce may be rejected as a replay. However, if a signed request is modified **before the nonce's first use**, or if an untrusted component sits inconsistently in nonce handling, replay protection does not prove the path is intact.
2. **Authorization:** If principal `partner-a` is not permitted to read order `999`, proper authorization must deny it. Yet in APIs with broad permissions, misconfigured authorization, or route-only authorization lacking resource-level ownership checks, omitting the path from the signature amplifies impact. The HMAC flaw and the authorization flaw are **two separate issues to test independently**; never use the presence of authorization as an excuse to omit the path from the signature.

### Higher Risk When Path Selects Tenant or Action

Paths can determine the resource, such as `/tenants/a/orders/123` vs. `/tenants/b/orders/123`, or the function, such as `/v1/payments/submit` vs. `/v1/payments/cancel`. If the path is unsigned, a valid signature does not prove which tenant or action the signer selected.

Actual risk scope depends on HTTP method, body schema, permission checks, route mapping, and who can alter the request-target. This is why an **end-to-end threat model** is required instead of checking only the HMAC computation.

## 3. Why "Signing Body + Timestamp + Nonce" Is Still Not Enough

An implementation team often argues: "The body has SHA-256, and timestamp and nonce are signed, so the request is safe." That reasoning ignores the role of the path.

| Signed component | What is protected | What remains unprotected if path is omitted |
| --- | --- | --- |
| HTTP method | `GET` cannot silently turn into `POST` while reusing the signature | Can still swap between two paths sharing the same method |
| SHA-256 of body | Prevents body byte tampering without the secret | The same body can be directed to two different endpoints |
| Timestamp | Prevents modifying signing time, supports freshness window | Does not identify which path the request was signed for |
| Nonce | Prevents nonce modification; stops replay when server reserves properly | Does not put path into MAC input; a fresh/unused nonce does not bind the resource |
| Key ID | Binds credential selection if key ID is signed | Valid key can still be used for another path if policy allows |
| A few headers | Prevents tampering with only those listed headers | Does not protect path, query, or authority if they are unsigned |

**Do not try to fix this with a longer nonce, a "stronger" MAC algorithm, or a new secret** if the canonical request still omits the path. Those measures add no path information to the HMAC input.

Even over TLS, the problem persists at **application and proxy boundaries**: a gateway might rewrite the path, a system might sign one request object and send another, or a party obtaining a credential/signature output can construct messages for a different path. TLS limits external modification on the protected TLS connection, but does not replace verifying that **the business target is bound to the signature**.

## 4. Fixing the Signing Contract: Including the Path Accurately in the Canonical Request

The minimal fix is adding the path to the canonical request. However, simply calling `uri.toString()` on the client and `request.getPath()` on the server can still cause both sides to sign **two different representations** of the same request.

A complete contract should define:

| Input | Rules that must be agreed upon |
| --- | --- |
| `METHOD` | Exact signed method string, no arbitrary case changes |
| `PATH` | Chosen path form: raw percent-encoded or canonicalized per a specific versioned algorithm |
| `QUERY` | Whether signed, parameter ordering, duplicates, percent-encoding, and empty values |
| `HOST/AUTHORITY` | Does it participate in resource/tenant/routing identification? If so, must be contract-protected |
| `HEADERS` | List of security-relevant headers, normalization, duplicates, and value concatenation |
| `BODY` | Raw body bytes or digest at the agreed boundary |
| `VERSION` | Signature profile version to prevent schema misinterpretation |
| `KEY_ID` | Links the signature to the right credential |
| `TIMESTAMP/NONCE` | Format, units, time limits, and replay namespace |
| `ENCODING` | UTF-8, delimiters, newlines, digest/signature format |

### 4.1. Illustrative Contract `hmac-v2`

For illustration, define `hmac-v2` to sign the agreed origin-form **request-target**, including `path` and `?query` if present. For example:

```text
HMAC-REQUEST
hmac-v2
partner-a-key-1
GET
/v1/orders/123?expand=items
1795800000
n-7d4f1c2a098b
<lowercase-hex-SHA256-of-body-bytes>
```

The canonical string above has eight lines joined by LF (`\n`), with **no trailing LF**. HMAC-SHA256 is computed over the UTF-8 bytes of that string using the secret registered for `(client, keyId, profile)`. The signature is transmitted as unpadded Base64url of the 32-byte MAC.

In this illustrative contract:

- The line `/v1/orders/123?expand=items` must be the request-target finalized **at the signing point**, preserved or reconstructed **by the exact same canonicalization algorithm** at the verification point.
- `?expand=items` is also signed. Signing only the path while **omitting the query** still leaves business-relevant query parameters exposed to tampering.
- The path must contain no CR/LF in canonical input; the HTTP parser must reject malformed request-targets, control characters, excessive lengths, or ambiguous encoding.
- Method, key ID, timestamp, nonce, and body digest values must also have clear grammars so line joining cannot create **multiple ways to parse the same string**.
- If the system relies on authority/host to choose tenants, bind authority in the signature profile or enforce an independent trusted-routing policy; this example assumes **a single fixed authority**.
- If headers like `Content-Type`, `Idempotency-Key`, or `X-Tenant-Id` directly affect payload/tenant/action, decide and document whether to sign them. Never assume all headers are protected.

Any change altering the **canonical request-target** while keeping the old signature must be rejected, unless the contract **intentionally** defines two representations as the same canonical value.

### 4.2. Byte-Different Paths That Can "Look the Same"

The following pairs must be **decided in the contract**, not left to framework behavior:

| Representation pair | Consideration |
| --- | --- |
| `/a%2Fb` and `/a/b` | Encoded slash can change path segments when decoded |
| `/a/%2E%2E/b` and `/b` | Dot-segment normalization and percent-decoding |
| `/orders` and `/orders/` | Trailing slash can map to two different routes |
| `/a//b` and `/a/b` | Collapsing repeated slashes in proxy/router |
| `/%7Euser` and `/~user` | Percent-encoding of unreserved characters |
| `/api/%2fadmin` and `/api/%2Fadmin` | Hex case in percent-encoding |
| `/orders?id=1&id=2` and `/orders?id=2&id=1` | Duplicate query params and parameter order |
| `/café` and its percent-encoded UTF-8 form | Unicode/charset and normalization if supported |

Do not assume every pair is equivalent or non-equivalent across **all APIs**. What must be verified is that the same request is interpreted consistently by client, gateway, security filter, and router according to the published contract.

In particular, the path used for signing must correspond to **the route handled by the application after authentication**. If verification checks one path while the handler executes another due to rewrites, route aliases, or internal forwards, there must be trusted mapping rules and tests covering that binding.

## 5. Diagram: Boundaries Where the Path Can Change

```mermaid
flowchart LR
    A["Client signs method + target + timestamp + nonce + body digest"] --> B["HTTP request"]
    B --> C["Gateway / reverse proxy"]
    C --> D["HTTP framework"]
    D --> E["HMAC verifier"]
    E --> F{"Signature + freshness + nonce OK?"}
    F -->|No| X["Reject"]
    F -->|Yes| G["Authenticated principal"]
    G --> H["Authorization on actual path/resource"]
    H --> I["Business handler"]
    C -.-> J["Path rewrite/normalize point"]
    J -.-> D
```

There are two viable architectures, requiring an explicit choice:

**Option A — Verify at a trusted gateway before rewriting.** The gateway sees the request-target at the outer boundary and verifies over canonical bytes before routing. The backend trusts only the authenticated identity passed by the gateway over a secure internal channel and must ensure the backend route executed matches the checked request. Never trust client-sent identity headers.

**Option B — Verify at the backend.** The gateway must preserve the incoming canonical request-target or pass metadata **set by the trusted gateway itself**, with integrity protection, so the backend reconstructs the exact signed request. If using internal headers like `X-Original-URI`, the gateway must **strip all identically named headers sent by clients**, regenerate the value itself, restrict backend access paths, and protect inter-component channels.

Never directly use client-sent `X-Original-URI`, `X-Forwarded-Prefix`, or `Forwarded` as a trusted source to determine the canonical target or principal. Those headers are only meaningful when a trusted proxy enforces proper sanitization/overwriting policies.

In Spring MVC, you must understand the difference between the URI exposed by the Servlet API, `contextPath`, `servletPath`, and proxied URLs. In Spring WebFlux, `ServerHttpRequest.getURI().getRawPath()` and `getRawQuery()` represent **the request received by the backend**, not necessarily the original request-target at the outer edge. The system must verify the actual behavior of the gateway/HTTP stack rather than inferring from method names.

## 6. Java 17 + JUnit 5: Demonstrating the Flaw and the Fix

The example class below has two modes:

- `signWithoutTarget()`: **intentionally flawed**, simulating HMAC without covering path/query. Used only to demonstrate the anti-pattern and create regression tests.
- `signWithTarget()`: illustrates the new profile binding request-target into HMAC; changing path/query prevents reusing old signatures.

The code uses Java 17 and JUnit 5. It assumes `rawTarget` has been checked by a strict HTTP parser, has a stable representation, and **contains no LF/CR**. The snippet only tests cryptography/canonicalization and omits timestamp validation, replay store, key registry, Spring Security, or authorization; do not copy directly into a production filter.

```java
import org.junit.jupiter.api.Test;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class UnsignedPathHmacTest {
    private static final byte[] SECRET =
            "test-only-long-random-looking-secret-123"
                    .getBytes(StandardCharsets.UTF_8);

    record Request(
            String method,
            String rawTarget,
            String keyId,
            String timestamp,
            String nonce,
            byte[] body
    ) {
        Request withTarget(String target) {
            return new Request(method, target, keyId, timestamp, nonce, body);
        }

        Request withBody(byte[] newBody) {
            return new Request(method, rawTarget, keyId,
                    timestamp, nonce, newBody);
        }
    }

    private static Request sample() {
        return new Request(
                "GET",
                "/v1/orders/123?expand=items",
                "partner-a-key-1",
                "1795800000",  // Fixed unit test value, not for HTTP freshness.
                "unit-test-nonce-12345",
                new byte[0]);
    }

    private static String sha256Hex(byte[] body)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
    }

    // ANTI-PATTERN: rawTarget is completely absent from the signed message.
    private static String canonicalWithoutTarget(Request r)
            throws GeneralSecurityException {
        return String.join("\n",
                "BAD-HMAC-v1", r.method(), r.keyId(),
                r.timestamp(), r.nonce(), sha256Hex(r.body()));
    }

    // CORRECT PROFILE: rawTarget includes both path and query.
    private static String canonicalWithTarget(Request r)
            throws GeneralSecurityException {
        return String.join("\n",
                "HMAC-REQUEST", "hmac-v2", r.keyId(), r.method(),
                r.rawTarget(), r.timestamp(), r.nonce(),
                sha256Hex(r.body()));
    }

    private static byte[] hmac(String text)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(SECRET, "HmacSHA256"));
        return mac.doFinal(text.getBytes(StandardCharsets.UTF_8));
    }

    private static byte[] signWithoutTarget(Request r)
            throws GeneralSecurityException {
        return hmac(canonicalWithoutTarget(r));
    }

    private static byte[] signWithTarget(Request r)
            throws GeneralSecurityException {
        return hmac(canonicalWithTarget(r));
    }

    private static boolean verifyWithoutTarget(Request r, byte[] signature)
            throws GeneralSecurityException {
        return signature != null && signature.length == 32
                && MessageDigest.isEqual(
                        signWithoutTarget(r), signature);
    }

    private static boolean verifyWithTarget(Request r, byte[] signature)
            throws GeneralSecurityException {
        return signature != null && signature.length == 32
                && MessageDigest.isEqual(
                        signWithTarget(r), signature);
    }

    @Test
    void oldSchemeAcceptsDifferentPathWithSameSignature()
            throws GeneralSecurityException {
        Request original = sample();
        byte[] signature = signWithoutTarget(original);
        Request changedPath = original.withTarget(
                "/v1/orders/999?expand=items");

        assertTrue(verifyWithoutTarget(original, signature));
        // Intentionally reproduces flaw: old signature still matches despite path change.
        assertTrue(verifyWithoutTarget(changedPath, signature));
    }

    @Test
    void newSchemeBindsPathAndQuery()
            throws GeneralSecurityException {
        Request original = sample();
        byte[] signature = signWithTarget(original);

        assertTrue(verifyWithTarget(original, signature));
        assertFalse(verifyWithTarget(
                original.withTarget("/v1/orders/999?expand=items"),
                signature));
        assertFalse(verifyWithTarget(
                original.withTarget("/v1/orders/123?expand=payments"),
                signature));
    }

    @Test
    void encodedSlashAndDecodedSlashAreDifferentUnderRawTargetPolicy()
            throws GeneralSecurityException {
        Request encoded = sample().withTarget(
                "/v1/orders/a%2Fb?expand=items");
        Request decoded = sample().withTarget(
                "/v1/orders/a/b?expand=items");
        byte[] signature = signWithTarget(encoded);

        assertTrue(verifyWithTarget(encoded, signature));
        assertFalse(verifyWithTarget(decoded, signature));
    }

    @Test
    void newSchemeAlsoBindsBody()
            throws GeneralSecurityException {
        Request original = sample().withBody(
                "{\"amount\":100}".getBytes(StandardCharsets.UTF_8));
        byte[] signature = signWithTarget(original);

        assertTrue(verifyWithTarget(original, signature));
        assertFalse(verifyWithTarget(
                original.withBody(
                    "{\"amount\":900}".getBytes(StandardCharsets.UTF_8)),
                signature));
    }
}
```

In the example, `verifyWithoutTarget()` succeeding on the wrong path does not mean the request is **authorized**; it is concrete evidence that the **authentication integrity** step fails to protect the route. `verifyWithTarget()` fixes the omission in the signed data under the illustrative profile, but does not address other issues such as leaked secrets, replay races, header parsers, or authorization.

`Base64` is used when sending signatures on the wire, though the test compares MAC bytes directly to focus on path binding. In a real implementation, parse the signature according to the published format and length, bound input before decoding, avoid multiple ambiguously interpreted representations, and use an appropriate MAC comparison such as `MessageDigest.isEqual` after checking length.

For systems routing on decoded values, do not simply copy `r.rawTarget()` into production: ensure the request-target from the client and the request-target at the verifier are extracted at the exact same boundary, with a canonicalization policy backed by independent test vectors.

## 7. Real Integration Tests: Binding the Right Path Through the Security Filter

A unit test only proves whether the MAC formula covers or omits the target. To verify the HTTP path, test with **actually signed valid requests** through the exact security filter used in production. Spring MVC can use `MockMvc`; Spring WebFlux uses `WebTestClient`. Variants depending on raw path/percent-encoding must also run through the actual gateway and HTTP server because test clients/mocks may normalize before sending.

Test pattern:

```text
given:
  tenant/client has ACTIVE key and is permitted to use signature profile hmac-v2
  method GET
  original target = /v1/orders/123?expand=items
  current timestamp within freshness window
  unused nonce
  empty body bytes
  signature = HMAC(secret, canonical(original target + other fields))

positive control:
  send exact original target with a fresh unused nonce
  expect authentication succeeds (and resource authorization passes)

negative test:
  create an independent request, valid timestamp and new nonce
  sign over original target before mutating
  change only the raw target on the actually sent request to /v1/orders/999?expand=items
  keep signature and all other signed fields unchanged
  expect HMAC mismatch at the authentication layer

assert:
  no authenticated principal for negative test
  protected handler is not invoked and causes no side effects
  status matches API contract (typically 401 for invalid signature)
  no unexpected 5xx
  internal reason = INVALID_SIGNATURE, not NONCE_REPLAY or EXPIRED_TIMESTAMP
```

**Note on nonces:** Do not send two integration requests with **the same nonce** already consumed by the positive test, because the second request may be rejected for replay before the path is checked. Each real HTTP request needs a fresh nonce; the test can generate two independent signed pairs and then mutate the target of the negative pair.

**Note on authorization:** The principal may need permission to access **both paths** in the test to ensure the negative case fails due to HMAC rather than being rejected early for insufficient permissions. Even so, never omit permission checks in production. Unit tests simulating the same signature on two paths prove the coverage flaw; integration tests must pinpoint the exact rejection boundary.

### Cases That Must Run Through the Gateway

1. Original path and rewritten path with identical method, body, and headers.
2. Encoded slash `%2F`, dot segments, repeated slashes, trailing slash.
3. Changed query while path stays identical.
4. Different header name casing, duplicate `Host`/credential headers, client-supplied `X-Original-URI`.
5. Gateway strips path prefix, e.g., public `/api/v1/orders/123` → backend `/v1/orders/123`.
6. HTTP/1.1 and HTTP/2 (if supported by the product), including `:path` in HTTP/2 and its conversion to request-target.
7. Direct backend calls bypassing the gateway; must be protected or blocked per network/authentication policy.
8. Multiple regions/instances during rolling deploys; the same test vector must produce identical outcomes.

On every route, compare **the canonical form used by the verifier** using a controlled test hook, without logging secrets or sensitive full bodies. If the gateway verifies before rewriting, also verify that the backend handles the exact route the gateway authorized and rejects spoofed client identity headers.

## 8. Risks of "Quick Fixes" Using Normalization or Fallback

### 8.1. Trying Multiple Paths Until a Signature Matches

Example of a second anti-pattern:

```text
if verify(request, rawPath) fails:
    try verify(request, decodedPath)
    try verify(request, normalizedPath)
    try verify(request, xOriginalUriHeader)
```

This creates multiple credential interpretations and increases the risk of path confusion or off-contract signature acceptance. If client and server need two canonical schemas during migration, **define distinct signature profiles/versions**, include the version in the signed data, and enforce a per-client/key allowlist. **A request must be verified against only one allowed profile**, never by trying every variant until one matches.

### 8.2. Using Only the Route Template

Signing `/v1/orders/{id}` instead of the concrete path `/v1/orders/123` is insufficient when the ID identifies a security-relevant object. An HMAC over a route template does not protect the ID. Route templates are fine for telemetry, but the signature must protect **the target components identifying the actual resource**.

### 8.3. Using the Post-Rewrite Path While Ignoring the External Path

If the gateway rewrites the public path to an internal path and the backend verifies the internal path, a client signing the public path will hit a mismatch. "Fixing" this by telling clients to sign the internal path couples the contract to internal infrastructure and creates discrepancies across client/proxy/backend. Explicitly choose the verification point or define a trusted, tested mapping that the client cannot control.

### 8.4. Adding Only Path While Omitting Query

Many APIs use query parameters to select IDs, filters, operations, or access permissions. If the query is unsigned yet affects the resource or action, the same anti-pattern repeats for the query. Evaluate path and query by **actual effect**, not just URL appearance.

### 8.5. Disabling HMAC Mismatch Checks to Rescue Availability

A spike in 401s after a gateway deploy can result from path canonicalization drift. Never respond by disabling HMAC verification, verifying only the body, or downgrading to a weaker secret/algorithm. Prefer rolling back the rewrite change, locking down test vectors, and fixing the signature contract in a controlled manner.

## 9. Test Matrix and Acceptance Criteria

| Variant | Expected under raw request-target profile |
| --- | --- |
| Original properly signed request, fresh nonce | Authentication succeeds if key/time/nonce are valid |
| Only path changed `/123` → `/999` after signing | HMAC mismatch |
| Only query changed `expand=items` → `expand=payments` | HMAC mismatch |
| Only method changed `GET` → `POST` | HMAC mismatch |
| Body bytes altered in request with signed body | HMAC mismatch |
| Signed timestamp altered | HMAC mismatch or freshness rejection; avoid creating an oracle |
| Signed key ID altered | Rejected by key binding/policy or HMAC mismatch |
| Nonce already used within window | Replay rejected; do not use this case to prove path binding |
| `/a%2Fb` → `/a/b` after signing | HMAC mismatch under raw-target policy |
| `/%7Euser` → `/~user` after signing | HMAC mismatch if contract does not normalize equivalently |
| Different `Host` field in host-routed systems | Rejected by policy/binding, or include authority in signed contract |
| Client-added `X-Original-URI` | Must not be treated as a trusted source for verification |
| Gateway strips prefix before backend | Consistent HMAC via verified trusted mapping or ingress verification |
| HTTP/2 `:path` with query | Must bind the exact target the router actually handles |
| Duplicate signed header or ambiguous parser | Controlled rejection |
| Valid signature but principal lacks resource permission | Authorization denies, not conflated with authn |
| Client uses legacy profile without path after cutoff | Rejected even with a valid legacy MAC |
| Long path, malformed percent-encoding, CRLF | Rejected at HTTP/parser boundary; no 5xx/side effects |

**Passing criteria:** every security-relevant route is bound to the signed canonical target; a single request is never verified under multiple interpretations; client, gateway, and backend share common test vectors; negative tests altering path/query after signing are rejected for **the right reason**; and failed requests execute no business logic.

## 10. Migration from an Old Profile Without Path Signing

If legacy clients already sign method/body/timestamp/nonce while **omitting the path**, execute a controlled migration rather than changing the HMAC formula all at once across every client.

**Step 1 — Inventory.** Identify which clients use the old canonical schema, affected resources/endpoints, who can alter targets, and current permissions of legacy credentials. Record which clients can still authenticate on the old profile.

**Step 2 — Define the new profile.** Choose a version name like `hmac-v2`; lock down raw/canonical path, query, authority if needed, signed headers, body digest, encoding, signature format, timestamp/nonce, and key scope. Issue **new key IDs/secrets** if needed to separate profiles and reduce risk; never reuse a leaked secret for the new profile.

**Step 3 — Parallel support without fallback.** Per client, manage `allowedProfiles` server-side. Each request declares and signs its version, routed to a single verifier per policy. Never try legacy when v2 mismatches.

**Step 4 — Canary.** Use golden vectors and gateway integration tests for raw path, `%2F`, duplicate queries, body, headers, timestamp/nonce, and rolling deploys. Monitor `INVALID_SIGNATURE`, `UNKNOWN_PROFILE`, replays, and valid legacy request counts.

**Step 5 — Cutoff.** Set new clients to `v2-only`, revoke or disable legacy profiles/keys, and test a request **validly signed with a legacy secret**: it must still be rejected at every gateway/backend/region. Remove the legacy branch after verifying no acceptance path remains.

**Rollback:** If the new profile fails due to canonical drift, prioritize fixing the contract/proxy or pausing the rollout. Re-enabling legacy for a cutover client is a **security change requiring approval and a time limit**; never re-enable a compromised secret.

For endpoints with side effects, use a business-meaningful idempotency key. Nonces only prevent nonce reuse; they **do not automatically prevent** a party holding a valid credential from sending the same operation with a different nonce.

## 11. Observability and Diagnostics After Fixing

An internal authentication result record should indicate why a request failed without leaking secrets or sensitive data:

```json
{
  "event": "hmac_auth_rejected",
  "requestId": "req-example-123",
  "clientId": "partner-a",
  "keyId": "key-2026-b",
  "profile": "hmac-v2",
  "routeTemplate": "GET /v1/orders/{id}",
  "reasonCode": "INVALID_SIGNATURE",
  "canonicalizationRevision": "target-v2",
  "gatewayRevision": "gw-42",
  "region": "region-a"
}
```

Things to track:

- Rate of `INVALID_SIGNATURE` after proxy deployments, broken down by route/client/gateway revision.
- Requests where canonical target differs between client SDK test vectors and the backend.
- Legacy cases still accepted past the cutoff date.
- Path rewrites/normalizations rejected by policy, separating parser errors from HMAC mismatches.
- Authorization denials on authenticated requests, avoiding confusion with authn failures.
- Requests failing authentication where the business handler still caused side effects — must be zero.

Never log shared secrets, raw signatures, canonical requests containing sensitive information, bodies, or sensitive resource IDs into regular logs. For debugging data, log only minimal information with appropriate retention and access controls.

## 12. Hands-on Exercises

**Exercise A — Find the flaw.** A verifier uses the canonical string `METHOD + "\n" + TIMESTAMP + "\n" + NONCE + "\n" + BODY_SHA256`. List all unprotected fields, and show why changing the path from `/tenants/a/payments` to `/tenants/b/payments` can keep the signature valid. Distinguish when the signature matches from when authorization may reject it.

**Exercise B — Write regression tests.** Extend `UnsignedPathHmacTest` to test changing `GET` to `POST`, changing key ID, changing duplicate queries, and changing `/orders` to `/orders/`. Each test must hold other components constant and explicitly state whether it exercises the parser, HMAC, replay, or authorization.

**Exercise C — Gateway rewrite.** Given a gateway mapping `/api/v1/orders/123` to `/v1/orders/123` at the backend, choose where to perform HMAC verification and how to ensure the backend endpoint handles the exact authorized request-target. Explain why client-sent `X-Original-URI` headers are untrusted data.

**Exercise D — Rollout.** Build a migration plan for 50 legacy clients not signing paths: cohort grouping, v2 credential issuance, direct/backend/gateway testing, per-client allowlists, metrics, cutoff, and evidence blocking legacy signatures past the end-of-support date.

**Final message:** An HMAC signature protects only **the bytes fed into the MAC**. If the path determines the endpoint, tenant, or resource yet is omitted from the canonical request, the system has no cryptographic binding between the signature and the HTTP destination. **Sign the exact canonical request-target (along with security-relevant authority/headers when needed), align bytes across gateway/backend, enforce replay protection, and verify authorization independently.** This eliminates the "signing without covering the path" anti-pattern without turning the fix into a new canonicalization or downgrade vulnerability.
