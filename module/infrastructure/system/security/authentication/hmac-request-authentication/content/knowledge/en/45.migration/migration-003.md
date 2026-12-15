# Header Migration in HMAC Request Authentication

## 1. Problem Statement and Goals

Systems using **HMAC Request Authentication** typically require clients to send `keyId`, signature, timestamp, nonce, and potentially a body digest via HTTP headers. The server retrieves the shared secret associated with `keyId`, constructs a **canonical request** according to a defined signing contract, recomputes the HMAC, and compares signatures. Along with anti-replay via timestamp/nonce, the system must clearly separate **authentication** (who holds a valid secret) from **authorization** (which actions the client may perform).

As an integration protocol evolves, teams may need to rename headers, move the signature into `Authorization`, add a protocol version, or pass authentication metadata through a new API gateway. These changes are called **header migration**. Done poorly, legitimate requests can be rejected en masse; worse, the server might accept a weaker signature variant, allow replays, or omit a component that was supposed to be signed.

After this lesson, learners will be able to:

- Identify changes across **header syntax**, **canonicalization**, **proxy forwarding behavior**, and **credential acceptance policy**.
- Design `v1`/`v2` HMAC profiles with unambiguous identification and verification rules.
- Roll out changes in phases, monitor legacy header usage, and set a clear cutoff date.
- Safely handle duplicate headers, multi-valued headers, case-insensitive header names, gateway handling of `Authorization`, and downgrade risks.
- Test clients, gateways, Spring Security, key rotation, and replay protection during the transition.

**Scope:** This lesson focuses on header changes in an HTTP request authentication protocol using HMAC with shared secrets. If you also change the signing algorithm, body digest calculation, authorization policy, or key rotation rules, manage those as separate compatibility decisions; do not assume they are harmless side effects of renaming headers.

## 2. Headers Are Part of the Signing Contract

No single custom HMAC header convention is automatically understood by every Java/Spring Security system. Which headers carry the key ID, timestamp, nonce, and signature; which headers are included in the canonical request; and their ordering, encoding, and multi-value handling are all defined by the **client–server contract**.

Example legacy protocol:

```http
POST /v1/orders?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Auth-Key: partner-key-17
X-Auth-Date: 2026-11-28T05:00:00Z
X-Auth-Nonce: 6d1e4b9fa02c
X-Auth-Signature: <base64-hmac>

{"amount":150000}
```

The operations team wants to migrate to a new profile:

```http
POST /v1/orders?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: HMACv2 Credential="partner-key-17",Signature="<base64-hmac>"
X-HMAC-Timestamp: 2026-11-28T05:00:00Z
X-HMAC-Nonce: 6d1e4b9fa02c
X-Content-SHA256: <lowercase-hex-sha256-of-body>

{"amount":150000}
```

The names, delimiters, and `HMACv2` syntax here are an **application-defined example protocol**, not a built-in HTTP or Spring Security HMAC standard. `<...>` values are placeholders; real signatures must be computed over canonical request bytes. In production, publish protocol specifications, versions, and concrete test vectors with exact MAC outputs so SDKs behave consistently.

| Component | `v1` profile | `v2` profile | Must be explicitly decided |
| --- | --- | --- | --- |
| Key ID | `X-Auth-Key` | `Credential` parameter inside `Authorization` | Escaping rules and character limits for key IDs |
| Signature | `X-Auth-Signature` | `Signature` parameter inside `Authorization` | Standard Base64 vs URL-safe, whether padding is allowed |
| Timestamp | `X-Auth-Date` | `X-HMAC-Timestamp` | UTC, exact format, acceptable clock skew |
| Nonce | `X-Auth-Nonce` | `X-HMAC-Nonce` | Length, charset, uniqueness, and replay storage key |
| Body digest | Computed from body per `v1` rules | `X-Content-SHA256` header plus verification against actual body | Hex casing, raw body bytes, empty body handling |
| Profile ID | Determined by legacy envelope and key policy | `HMACv2` scheme, also bound inside canonical string | Prevent version downgrade by header modification |

Changing a **header name** differs from changing **signed fields**. If `v1` includes the line `x-auth-date:...` in the canonical request, changing it to `x-hmac-timestamp:...` alters the signed input even when the timestamp value is unchanged. The server must enforce the exact matching profile, never rewriting header names and trying multiple MAC variants until one succeeds.

### Error-prone HTTP header rules

- **Header names are case-insensitive.** `X-HMAC-Nonce` and `x-hmac-nonce` refer to the same header; HTTP/2 typically lowercases header names. Do not require clients to preserve header-name casing for a valid signature unless the canonical contract requires lowercasing names before signing.
- **Header values carry byte and semantic meaning.** Do not arbitrarily trim, merge, alter whitespace, split on commas, or URL-decode values outside published canonicalization rules. Security-critical HMAC fields should be defined as single-valued with strict parsers.
- **Duplicate headers and folded values** may be handled differently by proxies or frameworks. Do not call `getHeader(name)` and silently ignore a second value; inspect `getHeaders(name)` and reject invalid forms per contract.
- **`Authorization` is special.** Reverse proxies, gateways, middleware, Bearer/Basic auth mechanisms, and log redactors may inspect, strip, or rewrite this header. Verify it reaches the right verifier untouched and does not conflict with existing auth chains.
- **`Content-Length`, `Transfer-Encoding`, and hop-by-hop headers** can change with HTTP framing. Do not sign values that compliant proxies legitimately rewrite unless the contract accounts for them; sign a body digest over payload bytes agreed upon by both endpoints.

## 3. Designing Versioned Signing Profiles

Define `v1` and `v2` as two **distinct authentication profiles**. Each profile specifies the header envelope, parser, signed field set, algorithm, encoding, and canonicalization rules. A request must be parsed under **one** selected profile and verified exclusively against that profile.

### 3.1. Illustrative canonical contract

Assume both versions use `HmacSHA256`, UTF-8, `LF` newlines, uppercase HTTP methods, identical canonical URI/query rules, and lowercase hex SHA-256(body bytes).

Profile `v1` signs:

```text
POST
/v1/orders?currency=VND
x-auth-date:2026-11-28T05:00:00Z
x-auth-nonce:6d1e4b9fa02c
sha256:<body-digest-hex>
```

Profile `v2` signs:

```text
HMACv2
partner-key-17
POST
/v1/orders?currency=VND
x-hmac-timestamp:2026-11-28T05:00:00Z
x-hmac-nonce:6d1e4b9fa02c
x-content-sha256:<body-digest-hex>
```

In this example, the `HMACv2` and `keyId` lines are part of the new canonical string. The server computes the digest from the **received body** and compares it against `X-Content-SHA256` before accepting, because having a digest signed does not prove it matches the body unless verified. A `v2` signature is not automatically compatible with `v1`; clients must re-sign using the exact profile they send.

The implementation contract must specify details omitted from the abbreviated example: raw request-target vs post-gateway path, percent-encoding handling, duplicate query parameter ordering, empty queries, empty bodies, Unicode/charsets, presence of a trailing newline, canonical host if included in the MAC, and whether body bytes are hashed before or after decompression. **Both sides must sign the exact same byte sequence**, not rely on vague descriptions like "sign the URL and headers."

### 3.2. Selecting the profile before verification

A safe profile-selection rule for an HMAC-only endpoint:

1. If `Authorization: HMACv2 ...` is present, verify no `v1` auth headers exist, strictly parse the entire `v2` envelope, and check **only** the `v2` signature.
2. If the `v1` header group is present, verify no `v2` envelope indicators exist, parse the full `v1` set, and check **only** the `v1` signature.
3. If required fields are missing, duplicated, mixed across profiles, `Authorization` uses an unsupported scheme, or syntax is malformed, return a generic authentication failure. Never "fall back to v1 if v2 fails."
4. After extracting `keyId`, look up the **allowed profile policy for that key/client** from a trusted configuration source. A request claiming `HMACv2` cannot grant itself `v2` access, and omitting markers cannot restore a disabled `v1` right.
5. Verify HMAC, timestamp, and nonce per contract; only then establish the authenticated principal and run authorization independently.

A key may permit both `v1` and `v2` during transition, but must have an end date. Once a key is promoted to **v2-only**, `v1` requests must be rejected even if the MAC computed with the old secret is valid. If stronger anti-downgrade protection is needed during dual support, prefer **separate key IDs or secrets per version**, or enforce per-client minimum profile binding; avoid sharing one secret across both profiles indefinitely.

### 3.3. Preventing cross-profile replay

Timestamp and nonce remain mandatory. The replay store should use an **atomic insert-if-absent** operation keyed at minimum by the trusted internal credential identifier and nonce; if the same secret/key is allowed to sign both profiles, **do not partition the nonce namespace by `v1`/`v2`**. Separating the nonce store by profile can allow replaying the same nonce across versions during the overlap window. Nonce retention must cover the allowed timestamp window, clock skew, and expected processing latency.

Verify the HMAC on the request before recording the nonce; invalidly signed requests must not "burn" a legitimate client's nonces. If the API causes side effects, enforce an independent idempotency key/transaction ID: HMAC anti-replay and business transaction deduplication serve different purposes.

## 4. Step-by-Step Migration Strategy

### Phase 0 — Inventory and freeze the `v1` contract

Catalog clients/SDKs, versions, routes, deployment regions, gateways/WAFs, applications managing HMAC keys, verifier locations, and security filters. Collect request volumes on the legacy profile and error rates by internal cause (missing headers, canonical mismatch, clock skew, bad signature, replay). Never log secrets or verbatim `Authorization`/signature values.

Create **immutable `v1` test vectors**: method, raw URI/query, headers, body bytes, canonical string, and expected signature using test secrets. These vectors catch accidental compatibility regressions when adding the new profile.

### Phase 1 — Publish the `v2` contract and build the verifier

Specify scheme/version, header names, parsing, charset, canonical string, body digest, nonce, and error responses. Create `v2` test vectors for both Java clients and other SDKs. Add the profile-selecting parser, per-key/client profile authorization checks, shared replay store, and version-labeled metrics.

Verify that HMAC routes receive `Authorization` intact. If the system uses Bearer or multiple authentication schemes in the same Spring Security application, route requests through appropriate `SecurityFilterChain` configurations and define rules for multi-scheme requests. Never combine HMACv2 and Bearer in a way that lets parsers accept parts of one token and parts of another.

### Phase 2 — Controlled dual acceptance, without ambiguous dual signing

Deploy the server supporting both profiles before clients begin switching. During overlap, each request carries **exactly one** valid envelope and is verified under **one** profile. Discourage clients from sending both `X-Auth-Signature` and `Authorization: HMACv2 ...`; the server should reject mixed envelopes to prevent gateway/backend discrepancies.

Enable `v2` gradually per key ID/client ID via feature flags or policies; clients remaining on `v1` continue until the announced deadline. Record the profile that **actually authenticated successfully**, rather than trusting self-declared request headers.

### Phase 3 — Canary, expansion, and monitoring

Migrate a rollback-capable pilot cohort to `v2`; test requests with bodies, large uploads, complex query signing, retries, and gateway traversal. Then expand across integration cohorts and regions.

Monitor `authentication_success`, `invalid_signature`, `missing_or_mixed_headers`, `timestamp_out_of_window`, and `replay_rejected` by profile, route, and SDK version, along with verifier latency. Avoid high-cardinality metric labels like `keyId` or `clientId`; use access-controlled audit logs for per-client tracing.

### Phase 4 — Tighten policy and retire `v1`

Once a client has migrated, set its policy to **v2-only**. Announce the `v1` retirement milestone, review approved exceptions, and disable `v1` on the server at the cutoff time; do not merely remove old headers from SDK documentation. Monitor remaining public `v1` traffic to detect unmigrated callers.

Remove legacy parsers, metrics, and docs only after the support window closes and no approved `v1` clients remain. If compromise is suspected during migration, **revoke the compromised key immediately**; migration is never a reason to extend a grace period for an exposed secret.

### Phase 5 — Rollback on failure

Rollback may mean reverting the SDK to send `v1` for **clients still allowed to use `v1`**, or fixing a `v2` proxy/parser bug and redeploying. Avoid silently re-enabling `v1` for clients already at `v2-only`: that is a policy downgrade requiring controlled incident governance, audit, expiration, and risk sign-off. Never restore revoked credentials.

Overview diagram:

```mermaid
flowchart LR
    A[Lock v1 contract and test vectors] --> B[Server supports v1 + v2]
    B --> C[Canary v2 clients]
    C --> D{Checks pass?}
    D -- No --> E[Fix SDK or proxy, roll back eligible canary]
    E --> C
    D -- Yes --> F[Expand across client cohorts]
    F --> G[Switch keys/clients to v2-only]
    G --> H[Retire v1 on schedule]
```

## 5. Control Points Across Gateways, Proxies, and Spring Security

**Gateway and trust boundaries.** Ensure gateways forward the new `Authorization` header without stripping it under Bearer/Basic policies, modifying timestamp/nonce/signature, or injecting equivalent `v1` headers "for compatibility." If the gateway verifies HMAC and passes identity downstream, strip client-supplied identity headers and transmit the principal over a trusted internal channel (such as mTLS or signed gateway assertions). If the backend also verifies HMAC, it must observe the exact request representation specified by the canonical contract.

**URI/query.** Reverse proxies may add prefixes, normalize slashes, re-encode paths, reorder queries, or rewrite hosts. The signing contract must define which request-target the server verifies. Never trust Internet-supplied `X-Forwarded-Host`, `X-Original-URI`, or similar headers; read original metadata only from trusted proxies configured to sanitize those headers.

**Body and streaming.** When a body digest is signed, the verifier must read/capture the exact signed payload bytes without consuming the body before the controller runs. In Servlet, use a bounded wrapper or streaming approach that prevents unbounded buffering; in WebFlux, use a `WebFilter` managing `DataBuffer` lifecycles properly. Test gzip, charsets, and gateway body transformations against the signing contract.

**Browser/CORS.** If browser clients exist, new headers may trigger preflight requests; configure `Access-Control-Allow-Headers` for `Authorization`, `X-HMAC-Timestamp`, `X-HMAC-Nonce`, and `X-Content-SHA256` per allowed origins and methods. CORS is a browser policy, not a replacement for HMAC authentication. Never embed long-lived shared secrets in public browser JavaScript.

**Caching, CDN, and logging.** `Authorization` often alters caching behavior; ensure sensitive responses are not mis-cached and log redaction rules recognize the new header names. Use TLS, appropriate `Cache-Control`, and avoid storing raw secrets, signatures, or full timestamp+nonce pairs in unprivileged locations.

**Filter ordering.** The `v1`/`v2` parser and HMAC verifier must run before establishing a principal. After authentication, check blocked client/key policies and run business authorization. Changing headers alone must never alter the `403` vs `401` distinction between insufficient permissions and invalid signatures.

## 6. Java Example: Selecting Exactly One Envelope

The function below demonstrates **header structure classification** at an HMAC-only endpoint prior to HMAC computation. Names and syntax match the example contract above. `readExactlyOneHeader` checks the value count returned by the Servlet container; a full parser must still validate `Credential`, `Signature`, timestamp, nonce, digest, forbidden characters, and byte encoding.

```java
import jakarta.servlet.http.HttpServletRequest;
import java.util.Enumeration;

final class HmacHeaderMigration {
    enum Profile { V1, V2 }

    static Profile selectProfile(HttpServletRequest request) {
        boolean legacy = has(request, "X-Auth-Key")
                || has(request, "X-Auth-Date")
                || has(request, "X-Auth-Nonce")
                || has(request, "X-Auth-Signature");

        boolean modern = has(request, "Authorization")
                || has(request, "X-HMAC-Timestamp")
                || has(request, "X-HMAC-Nonce")
                || has(request, "X-Content-SHA256");

        if (legacy && modern) {
            throw new InvalidHmacEnvelopeException("Mixed HMAC profiles");
        }
        if (modern) {
            String authorization = readExactlyOneHeader(request, "Authorization");
            if (!authorization.startsWith("HMACv2 ")) {
                throw new InvalidHmacEnvelopeException("Unsupported HMAC scheme");
            }
            readExactlyOneHeader(request, "X-HMAC-Timestamp");
            readExactlyOneHeader(request, "X-HMAC-Nonce");
            readExactlyOneHeader(request, "X-Content-SHA256");
            // Strictly parse Credential and Signature; forbid duplicate fields.
            return Profile.V2;
        }
        if (legacy) {
            readExactlyOneHeader(request, "X-Auth-Key");
            readExactlyOneHeader(request, "X-Auth-Date");
            readExactlyOneHeader(request, "X-Auth-Nonce");
            readExactlyOneHeader(request, "X-Auth-Signature");
            return Profile.V1;
        }
        throw new InvalidHmacEnvelopeException("Missing HMAC envelope");
    }

    private static boolean has(HttpServletRequest request, String name) {
        return request.getHeader(name) != null;
    }

    static String readExactlyOneHeader(
            HttpServletRequest request, String name) {
        Enumeration<String> values = request.getHeaders(name);
        if (values == null || !values.hasMoreElements()) {
            throw new InvalidHmacEnvelopeException("Missing header: " + name);
        }
        String value = values.nextElement();
        if (values.hasMoreElements()
                || value == null || value.isBlank()
                || value.indexOf('\r') >= 0 || value.indexOf('\n') >= 0) {
            throw new InvalidHmacEnvelopeException("Invalid header: " + name);
        }
        return value;
    }

    static final class InvalidHmacEnvelopeException extends RuntimeException {
        InvalidHmacEnvelopeException(String message) {
            super(message);
        }
    }
}
```

**Limitations of this example:** This is only the profile-selection layer. Production implementations must handle proxies folding duplicate headers into one value, forbid commas in single-valued fields where commas are disallowed, enforce header size limits, and parse `Authorization` against an exact grammar rather than `startsWith`. Exception messages are internal details; public responses should return generic authentication errors to avoid key enumeration.

After profile selection, the verifier must execute in this logical order:

```text
profile = selectProfile(request)
envelope = parseStrict(profile, request)
credential = credentialStore.findActive(envelope.keyId)
require credential.allowedProfiles contains profile
require credential not revoked and client not blocked
canonicalBytes = canonicalizer(profile).build(request, envelope, rawBody)
require bodyDigestMatchesActualBytesIfPresent(envelope, rawBody)
presentedMac = decodeAndValidateMacLength(envelope.signature)
expectedMac = HMAC_SHA256(credential.secret, canonicalBytes)
require constantTimeEqual(expectedMac, presentedMac)
require timestampWithinWindow(envelope.timestamp)
require nonceStore.claimOnceAtomically(credential.id, envelope.nonce)
principal = trustedClientPrincipal(credential.clientId)
authorize(principal, route, action)
```

This is **pseudocode**, not a standalone compilable program. Checking whether a client is blocked relies on the internal credential mapping (and may happen early to save work), but a request may only be marked "authenticated" after the MAC validates. `nonceStore.claimOnceAtomically` must use consistent TTL and scoping across instances. Ensure MAC comparison timing does not depend on byte mismatch position, and bound MAC size and decoding to avoid parser issues. Also keep replay protection distinct from business duplicate-transaction controls.

## 7. Header Migration Test Matrix

| Test case | Input or scenario | Expected outcome |
| --- | --- | --- |
| `v1` before deadline | Complete `v1` headers, valid MAC, key allowed `v1` | Authenticates successfully; authorization proceeds as before |
| `v2` under new profile | `Authorization: HMACv2 ...`, valid timestamp, nonce, digest, and MAC | Authenticates successfully; logs profile `v2` |
| Renamed headers only, old MAC kept | Canonical string `v2` with `v1` signature | Rejected; no profile fallback |
| Both profiles sent | Both `X-Auth-Signature` and `Authorization: HMACv2 ...` | Rejected as mixed envelope |
| Missing field or duplicate header | Missing nonce or two timestamps | Rejected, never arbitrarily picks first value |
| Header name casing | `x-hmac-nonce` instead of `X-HMAC-Nonce` | Consistent result per HTTP and canonical contract |
| Invalid signature | Signature wrong by 1 byte or invalid Base64 | Rejected `401`, no principal established |
| `v2`-only key sends `v1` | Valid `v1` MAC with old secret, but policy disabled `v1` | Rejected `401` per profile policy |
| Revoked key | `v1` or `v2` request using revoked credential | Both rejected |
| Cross-version nonce reuse | Same key/nonce in `v1` and `v2` within valid window | Shared replay store rejects second claim |
| Clock skew | Timestamp outside allowed window | Rejected, internal reason `TIMESTAMP_OUT_OF_WINDOW` |
| Proxy alters path/query | Proxy adds prefix or normalizes query | Test vector catches mismatch; fix contract alignment |
| Proxy strips Authorization | `v2` header disappears before verifier | Rejected, alerts gateway deployment bug |
| Body tampered | Actual body does not match `X-Content-SHA256` | Rejected, no business execution |
| HTTP/2 and HTTP/1.1 | Same request over both protocols with equivalent representation | Canonical bytes/MAC identical per contract |
| Unauthorized client | Valid MAC, allowed profile, missing permission | `403` from authorization; not conflated with signature failure |
| CORS/browser | Preflight for new headers, allowed origin/method | Proper CORS headers; no secrets stored in public JS |
| Multi-region rollout | One region supports `v2`, another not yet updated | Block `v2` rollout until all target regions support it; avoid random failures |

Beyond HTTP status codes, verify the system produces **no side effects** on authentication failure, audits/metrics leak no credentials, retries use fresh nonces per contract, and key rotation never accidentally re-enables legacy profiles. For requests with duplicate query names, empty bodies, or Unicode characters, use test vectors with expected bytes and signatures to catch differences between SDKs, frameworks, and gateways.

## 8. Anti-Patterns and Remediations

1. **"Try all headers and accept whichever signature matches."** Creates ambiguity and can push `v2-only` clients back onto `v1` logic. Select a profile once, check policy, and verify only that profile.
2. **Renaming headers at the proxy without updating the canonical string.** If header names are signed, the signature breaks. Specify canonical contracts per profile and run E2E tests through real proxies.
3. **Automatically merging old and new headers.** When the two sources carry different values, gateway and backend may choose differently. Reject mixed or duplicate envelopes.
4. **Moving the signature into `Authorization` without updating the gateway.** The header gets stripped, consumed by Bearer middleware, or logged raw. Update routing/auth chains/redaction before client release.
5. **Keeping both profiles open indefinitely.** Expands attack surface and complicates incident triage. Bind allowed profiles to keys/clients with an audited sunset date.
6. **Using separate nonce stores per profile for the same key.** Creates a cross-version replay gap during the overlap window. Scope replay by actual credential and nonce with atomic insert.
7. **Treating a valid HMAC as sufficient authorization.** Migration changes only the authentication envelope; route, tenant, and action permissions must still be verified independently.
8. **Rolling back by re-enabling a leaked old secret.** Compromised credentials must stay revoked; protocol syntax rollback must never override incident response policy.

## 9. Header Migration Delivery Checklist

- [ ] Published complete contracts for `v1` and `v2`, including HMAC test vectors with test data.
- [ ] Servers and gateways in all target regions understand `v2` before SDKs begin sending it.
- [ ] Parser selects exactly one profile, rejects mixed/duplicate headers, and strictly validates required fields.
- [ ] Profile allowlists are bound per key/client with no fallback on MAC failure.
- [ ] Timestamp/nonce checks are enforced; replay store is consistent across profiles sharing a credential.
- [ ] Canonical URI/query/header/body digest verified across gateways, Servlet/WebFlux, and HTTP/2.
- [ ] New `Authorization` header forwards cleanly without Bearer/Basic conflicts, and logs redact it.
- [ ] CORS, CDN/cache, and WAF rules updated for actual traffic patterns.
- [ ] Profile-labeled metrics and auditing in place; no secrets or raw signatures in logs.
- [ ] Canary, go/no-go criteria, `v1` sunset milestone, and controlled rollback plan defined.
- [ ] Revoked keys remain rejected; authorization and blocked-client policies still work post-migration.

Header migration succeeds when clients and servers transition from the `v1` to `v2` envelope **without unintended changes to signed bytes, trust boundaries, or security policy**. Explicit profile design, strict signature validation, unified key/client policy enforcement, and data-driven rollout make the transition safe, observable, and clearly bounded.
