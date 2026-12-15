# Authentication Boundary

## 1. What Is an Authentication Boundary?

In the **client–server model**, the *authentication boundary* is the point where a request from an **untrusted** zone must pass identity verification before the system accepts it as originating from an authenticated principal. In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, authentication proof is an **HMAC signature** over a **canonical HTTP request**, computed using a shared secret agreed upon by client and server.

For instance, a partner using a transfer API sends `POST /public/v1/transfers` with `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and `X-Signature`. Before the boundary, all of these headers are **merely caller-asserted data**. Only after the system validates the key, signature, timestamp, and replay protection may the server establish a principal such as `merchant-42` to handle the request.

Distinguish three commonly confused boundaries:

| Boundary | Question It Answers | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| **TLS boundary** | Which TLS endpoint is receiving encrypted/authenticated traffic? | That the application client is authenticated via HMAC; that the caller is authorized to transfer funds |
| **Authentication boundary** | Which HMAC credential has the caller proven possession of? | That the credential is permitted to perform every action |
| **Authorization boundary** | Is the authenticated principal allowed to perform this action on this resource? | That the original request was truly signed if authentication was bypassed |

The learning objective of this lesson is to determine where to place the authentication boundary, how to preserve the boundary across **client → proxy/gateway → service**, how to construct a canonical request consistent with the signing contract, and how to propagate the **verified identity** to business components without opening spoofing paths.

## 2. Trust Zone Diagram for HMAC Request Authentication

```mermaid
flowchart LR
    subgraph U["External zone: untrusted"]
        C["API client / partner"]
        A["Actor able to send arbitrary requests"]
    end

    subgraph E["Ingress / gateway"]
        T["TLS termination"]
        H["HMAC verification\nkey + canonical request\n+ timestamp + nonce"]
        R["Routing / rewrite"]
    end

    subgraph I["Internal service zone"]
        P["Verified principal\nover trusted channel"]
        Z["Authorization"]
        B["Business operation"]
    end

    C -->|"HTTPS + signed request"| T
    A -.->|"May spoof headers"| T
    T --> H
    H -->|"Reject on failure"| X["401 / reject"]
    H -->|"Pass: authentication boundary"| R
    R --> P
    P --> Z
    Z -->|"Allowed"| B
    Z -->|"Denied"| F["403 / reject"]
```

The path above illustrates **verifying at the gateway**. HMAC verification can instead be placed at the service rather than the gateway, in which case the boundary sits **deeper** inside the system and upstream components must still treat the request as **unauthenticated**.

Two points to remember:

1. **TLS termination does not equal HMAC authentication.** HTTPS lets the gateway receive request contents over a protected channel; a successful TLS connection itself does not prove the client knows the shared secret.
2. **An internal network does not automatically make headers trustworthy.** The backend should consume only a verified identity from an authenticatable source, such as an in-process security context or an internal assertion issued by a trusted gateway over an authenticated channel.

Draw an imaginary line directly **in front of** the HMAC verifier. Every piece of data crossing from outside that line—method, URI, headers, body, client ID, signature, forwarded headers—is untrusted input until verified.

## 3. Data That Must Cross the Authentication Boundary

With HMAC, the boundary must not merely check whether an `X-Signature` header exists. It must verify the binding between **credential**, **request**, and **submission time**.

An illustrative request:

```http
POST /public/v1/transfers?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: key-2026-11
X-Timestamp: <unix-epoch-seconds>
X-Nonce: <unique-random-nonce>
X-Signature: <base64url-hmac-sha256>

{"transferId":"tr-19","amount":250000}
```

Values inside `<...>` are placeholders. They are **not usable signatures or timestamps**.

Canonicalization contract for this **lesson example**:

```text
POST
/public/v1/transfers
currency=VND
content-type:application/json
x-client-id:merchant-42
x-key-id:key-2026-11
x-timestamp:<unix-epoch-seconds>
x-nonce:<unique-random-nonce>
<lowercase-hex-sha256-of-exact-body-bytes>
```

Conventions: lines joined by LF (`\n`), no trailing LF; signed header names lowercased; method uppercased; `raw path` and `raw query` captured in their agreed form **at ingress before rewrite**; the last line is lowercase hex SHA-256 of the **exact body bytes** after HTTP transfer codings are removed per contract, before any middleware alters content. The entire canonical string is UTF-8 encoded before computing `HMAC-SHA256(secret, canonicalBytes)`. The signature is transmitted as Base64url per the agreed rule.

This is only **an illustrative contract**. Production systems must explicitly define casing, whitespace, newlines, percent-encoding, trailing `/`, duplicate query keys, duplicate headers, empty bodies, encodings, and security-relevant fields. Client and verifier must use **the exact same definition**, even when HTTP libraries have differing parsing rules.

### Verification Conditions

| Check | Security Question | If Skipped |
| --- | --- | --- |
| **Client ID + Key ID** | Does the credential belong to the right client, environment, and active status? | Keys may be mixed across clients, or revoked/expired keys accepted |
| **Complete canonical request** | Does the signature bind method, URI/query, critical headers, and body? | Unsigned fields can be modified while HMAC stays valid |
| **HMAC signature** | Does the sender know the shared secret bound to an allowed credential? | Caller-claimed data may be treated as authenticated |
| **Signed timestamp** | Is the request within the allowed time window? | Old signatures can be replayed far longer |
| **Signed nonce** | Has the client's nonce been used previously? | A validly signed request can be re-sent repeatedly within the timestamp window |
| **Revocation / rotation state** | Is this secret version still allowed? | Compromised keys can still sign new requests after revocation was needed |

If resource selection or authorization depends on HTTP authority/`Host`, the contract must also bind an appropriately normalized authority into the signature or enforce equivalent routing protections. If a client can sign the body yet modify a query parameter selecting recipient/currency without breaking the signature, the boundary is protecting **too little data**.

## 4. Flow for Crossing the Boundary

```mermaid
flowchart TD
    A["Untrusted HTTP request"] --> B["Size limits, strict parsing\nand duplicate signed header check"]
    B --> C["Read client ID + key ID"]
    C --> D{"Lookup credential matching client,\nkey, environment, status?"}
    D -- "No" --> R["Reject authentication"]
    D -- "Yes" --> E["Build canonical request\nper contract"]
    E --> F{"Valid HMAC\nsafe comparison?"}
    F -- "No" --> R
    F -- "Yes" --> G{"Timestamp still valid?"}
    G -- "No" --> R
    G -- "Yes" --> H{"Atomically claim nonce\nnever used before?"}
    H -- "No / store error" --> R
    H -- "Yes" --> I["Create verified principal\nin trusted context"]
    I --> J{"Authorization allows\nresource + action?"}
    J -- "No" --> K["403 Forbidden"]
    J -- "Yes" --> L["Execute business logic\nwith idempotency"]
```

Explanation of ordering:

- **Input limits and parsing:** reject oversized requests, duplicate signed headers, headers with invalid CR/LF, ambiguous encodings, or undefined canonicalization; handle errors without leaking secrets.
- **Credential lookup:** `clientId` and `keyId` are initially self-declared data used only to **locate the record**. Verify the record belongs to the right principal, scope, and `ACTIVE` or permitted rotation state. Never fall back arbitrarily to any other secret.
- **HMAC verification:** compute over canonical bytes per contract, decode the signature strictly, and compare using an appropriate timing-safe operation. If the HMAC mismatches, **never** create a principal.
- **Replay protection:** timestamp and nonce must be inside the signed data. Mark the nonce used **only after the signature passes** so an adversary without the secret cannot burn the client's nonces; claiming must be atomic across instances.
- **Trust transition:** only after all authentication checks pass does the verifier create `VerifiedPrincipal` from the **verified credential**. An `X-Client-Id` header on a request never implies “authenticated” by itself.

Requests with **malformed** or out-of-window timestamps may be rejected early before computing HMAC to save resources, but never use that check to grant access or claim nonces. Nonce TTL must cover the entire window during which the request could be accepted, including clock skew and propagation delays across deployment zones.

### Java: Representing Identity at the Boundary

The Java 17 snippet below describes the **contract between the authentication layer and the business layer**, not a replacement for a full HMAC implementation. `RawHttpRequest` is untrusted data; `Authenticator` must execute all verification steps above.

```java
import java.time.Instant;
import java.util.Set;

public record VerifiedPrincipal(
    String clientId,
    String keyId,
    Set<String> scopes,
    Instant authenticatedAt
) {
    public VerifiedPrincipal {
        scopes = Set.copyOf(scopes);
    }
}

interface RawHttpRequest {
    String method();
    String rawPath();
    String rawQuery();
    byte[] bodyBytes();
    String singleHeader(String name); // reject if signed header is duplicated
}

interface Authenticator {
    // Throws AuthenticationException if HMAC/key/timestamp/nonce fails.
    VerifiedPrincipal authenticate(RawHttpRequest request);
}

interface Authorizer {
    boolean canTransfer(
        VerifiedPrincipal principal, String fromAccountId
    );
}

final class TransferEndpoint {
    private final Authenticator authenticator;
    private final Authorizer authorizer;

    TransferEndpoint(Authenticator authenticator, Authorizer authorizer) {
        this.authenticator = authenticator;
        this.authorizer = authorizer;
    }

    void handle(RawHttpRequest untrustedRequest, String fromAccountId) {
        // Only the authenticator may construct a principal after checks.
        VerifiedPrincipal caller = authenticator.authenticate(untrustedRequest);

        // Successful authentication does not mean the caller may transfer.
        if (!authorizer.canTransfer(caller, fromAccountId)) {
            throw new SecurityException("Forbidden");
        }

        // Only here check idempotency and invoke the business use case.
    }
}
```

In production code, `VerifiedPrincipal`'s constructor should be restricted to trusted components or managed via a security framework. Merely naming an object “Verified” **creates no authentication proof**. What matters is that the business call path receives only a context populated by a successful verifier, never a principal deserialized from client body or headers.

**Authentication differs from authorization:** HMAC can verify that a request used `merchant-42`'s credential, while `merchant-42` is still forbidden from transferring funds out of an account it does not own. Authorization must verify principal, scope, action, and resource (plus quotas and approval rules if applicable) **after** authentication.

## 5. Should the HMAC Verifier Sit at the Gateway or Service?

Three organizational patterns are common; choose one primary owner for authentication and clarify the boundary before implementation.

| Option | Authentication Boundary | Advantages | Technical Obligations |
| --- | --- | --- | --- |
| **Gateway verifies HMAC** | At ingress/gateway, **before** routing or rewrites affecting signed fields | Rejects forged requests early; standardizes auth policy across services | Protect secrets at gateway; propagate verified principal safely; backend distrusts client headers; block bypass paths |
| **Service verifies HMAC** | At each verifying service | Service independently checks credentials and builds principal; avoids total reliance on gateway assertions | Preserve exact raw method/path/query/headers/body through proxies; sync keys/nonces/revocation across services; control ingress paths |
| **Verify at one layer, authorize at another** | HMAC at gateway; authorization at service | Cleanly separates shared authentication from resource-level authorization | Require a **trusted channel** carrying the principal; service must detect forged, stale, or wrong-audience assertions |

Do not verify HMAC independently at both the gateway and service while **each claims the same nonce**: the second verifier would treat a valid request as a replay. If defense-in-depth is desired, designate **one single owner of the nonce**, propagate verifiable authentication results, or use a **separate** authentication mechanism between gateway and service rather than duplicating the exact HMAC check inconsistently.

### Example: Gateway Rewrite Breaking Signatures

Client calls:

```text
POST /public/v1/transfers?currency=VND
```

Gateway forwards to backend:

```text
POST /v1/transfers?currency=VND
```

If the client signs `/public/v1/transfers` while the backend builds the canonical request from `/v1/transfers`, the HMAC will mismatch even with the right secret. Design options:

1. **Verify before rewrite at ingress:** gateway constructs the canonical request from the external request, verifies HMAC, and passes the trusted principal down to the service.
2. **Verify at the service with an explicit contract:** preserve the original path via an internal **tamper-resistant** mechanism with source authentication, used only when trusted; also reject cases where gateway and application disagree on path interpretation.
3. **Define a stable canonical form across layers:** if the signing contract uses a normalized path form, publish and test that normalization across client, gateway, and verifier. Avoid reconstructing the “original path” from `X-Forwarded-*` headers that clients can inject themselves.

Never use “if the signature fails, try all possible path and query variants,” as that creates multiple interpretations of a request and undermines integrity guarantees.

### Headers, Queries, and Bodies Can Also Be Transformed

- **Headers:** reverse proxies may change header-name casing, merge repeated headers, trim whitespace, or add `X-Forwarded-*`. The contract must specify exact normalization; reject duplicate or ambiguous signed headers.
- **Queries:** `a=1&b=2` and `b=2&a=1` may mean the same to a handler yet are different byte strings. Never sort or decode speculatively unless defined by the contract.
- **Percent-encoding:** `%2F` and `/`, `%2e` and `.` may be decoded differently across tiers; test discrepancies between router and verifier. If canonicalization signs the raw request target, preserve the exact raw form at the defined boundary.
- **Body:** JSON parsers may alter field order, whitespace, newlines, or charset; middleware may decompress bodies. If the contract signs body bytes, the verifier must hash the **exact signed bytes**. HTTP chunked framing is not part of the body after transfer decoding; define handling for content codings like gzip explicitly.
- **Authority/Host:** if host affects tenant, routing, or authorization, never let an unsigned host change the meaning of a verified request; include an appropriate authority in the contract or enforce via controlled routing.

## 6. How to Pass the Verified Principal Across Internal Boundaries?

After authenticating at the gateway, the service needs to know **which client was authenticated**, yet external clients may inject headers such as:

```http
X-Verified-Client: admin-tenant
X-Authenticated: true
X-Forwarded-User: superuser
```

If the gateway forwards those headers verbatim and the service trusts them, attackers can bypass the authentication boundary without a valid HMAC. Enforce one of the following guarantees:

- **In-process:** store the principal in a request/security context created solely by the authentication middleware. Handlers never trust objects/fields chosen by the caller.
- **Gateway → service:** the gateway **strips/overwrites** all external identity headers or metadata before attaching the result. The internal channel must authenticate its source (e.g., mTLS for service identities), restrict direct access to the service, and ensure only the gateway may assert principals.
- **Signed internal assertions:** the gateway issues a short-lived token containing issuer, audience, issued-at/expiry, and verified identity; the service checks signature, audience, expiry, and scope before using it. This token is **another internal credential** requiring proper key management and anti-leak/replay protection.
- **Backend verifies HMAC itself:** if the service has no trusted mechanism to accept gateway assertions, the service verifies request HMAC at its own boundary. This requires preserving the canonical request across hops.

**mTLS between gateway and service proves the internal workload/channel identity**, not that `merchant-42` signed the external HTTP request. Where a service relies on gateway authentication results, ensure simultaneously that the gateway actually verifies HMAC, the service accepts traffic only from trusted gateways, principal data cannot be spoofed by clients, and the service still enforces authorization.

### Binding Identity to the Right Credential

Suppose the store holds:

```text
(clientId = merchant-42, keyId = key-2026-11)
  secret = [protected, never logged]
  state  = ACTIVE
  scope  = transfers:create
  env    = production
```

The verifier looks up the exact pair `(merchant-42, key-2026-11)`, computes HMAC with that record's secret, validates status, and attaches principal `merchant-42` on success. If a client claims `merchant-73` while using `merchant-42`'s secret, the verifier **must never** pick a secret solely by signature and trust the self-claimed client ID. Client ID and key ID must be part of the canonical request, and credential lookup must bind them to the owner.

If a secret leaks, an attacker can still produce valid signatures **within that credential's scope** until revoked; HMAC cannot tell who holds the same shared secret. Least-privilege scopes, authorization, quotas, and revocation limit blast radius.

## 7. Authentication Boundary Bypass Paths

A design is secure only if **all** paths to sensitive business logic pass through proper verification.

| Boundary Flaw | What an Attacker Can Do | Fix |
| --- | --- | --- |
| Gateway requires HMAC, but service exposes an internal/public port directly | Bypass gateway, call business logic unauthenticated | Restrict ingress to service, enforce service-to-service auth, check boundary at exact entrypoint |
| Backend trusts `X-Verified-Client` from request | Self-assert high-privilege identity | Strip/overwrite headers at gateway, authenticate channel/assertion, reject external headers |
| HMAC signs only body, not method/query/path | Alter behavior-controlling fields without breaking signature | Sign all components affecting semantics and permissions; align canonicalization |
| Gateway and service parse query/path differently | Signature binds one interpretation, backend executes another | Unify normalization, reject ambiguous encoding/queries, test through proxy |
| No timestamp/nonce check or per-instance nonce cache | Replay requests against another replica | Signed timestamp, atomic nonce claim in shared store, proper TTL |
| Revoked key accepted via stale verifier cache | Continue accepting signatures using compromised secret | Propagate/invalidate revocation promptly; fail closed for sensitive endpoints |
| Valid HMAC without permission checks | Client exceeds scope or accesses others' resources | Authorization based on verified principal and resource/action post-authn |
| Two layers claim the same nonce without coordination | Legitimate requests rejected at second layer | Designate single replay-check owner; propagate verified assertions over trusted channel |
| Checking only for presence of signature header | Self-claimed data treated as authenticated | Verify HMAC with right secret, canonical request, and key state; handle auth errors safely |

Separate errors for operability: unauthenticated requests or bad proofs typically receive HTTP `401 Unauthorized`; authenticated but unauthorized requests receive `403 Forbidden`. Never put secrets, full sensitive canonical requests, or credential lookup details in error responses.

## 8. Hands-on: Designing a Boundary with a Gateway and Java Service

### Context

The system has this call path:

```text
Partner app
    |
    | HTTPS + HMAC-signed POST /public/v1/transfers
    v
API Gateway: verify HMAC, timestamp, nonce
    |
    | mTLS + authenticated caller context
    | rewrite to /v1/transfers
    v
Transfer Service: authorize + idempotency + business logic
```

Set up two clients:

- `merchant-42`: scope `transfers:create`, allowed to transfer only from assigned accounts.
- `merchant-73`: scope `transfers:read`, lacks permission to create transfers.

Each client has its own secret, key ID, and rotation state. Both gateway and service must understand the verified-caller contract, though the service **does not need to know partner shared secrets** if it trusts a protected internal assertion from the gateway.

**Exercise 1 — Map the boundary:** Mark on a diagram where TLS terminates, where HMAC is checked, where the nonce is recorded, where the principal is formed, where scope/resource checks run, and where the gateway rewrites the path. Explain why the backend cannot trust `X-Client-Id` from an external request without verification.

**Exercise 2 — Trace a request:**

1. Client signs the canonical request with method `POST`, external path `/public/v1/transfers`, query `currency=VND`, signed headers, and body hash.
2. Gateway reads the raw request, looks up the credential, verifies signature and timestamp, and claims the nonce.
3. Only after authn succeeds does the gateway rewrite the path for the internal route and attach trusted principal `merchant-42` to the security context or internal assertion.
4. Service authenticates the internal identity source, checks `transfers:create` scope and source-account ownership, then enforces idempotency.
5. Use secret-free logs to trace request ID, key ID, authn/authz outcomes, and rejection reasons.

**Exercise 3 — Test attack cases:** Run tests using dummy data in a lab environment:

| Test | Request / Condition | Expected Result |
| --- | --- | --- |
| 1. Valid | Valid HMAC, fresh timestamp, fresh nonce, sufficient permissions | Passes authn and authz; business logic succeeds |
| 2. Missing signature | No `X-Signature` | `401`, no principal created |
| 3. Principal spoofing | Send `X-Verified-Client: merchant-42` without HMAC | `401` at boundary; self-asserted header stripped |
| 4. Body tampered | Keep old signature, modify `amount` | `401` due to HMAC mismatch |
| 5. Query tampered | Keep signature, modify `currency` | `401` when query is signed per contract |
| 6. Replay | Resend identical valid request, including to another instance | Subsequent attempt rejected due to used nonce |
| 7. Expired timestamp | Properly signed request with old timestamp | `401` due to time window |
| 8. Revoked key | Valid HMAC with old `REVOKED` secret | `401` from all verifiers, including caches/replicas |
| 9. Gateway rewrite | Client signs external path, gateway rewrites to internal path | Succeeds if verified pre-rewrite; never verify on altered path |
| 10. Duplicate header | Two `X-Client-Id` or `X-Signature` headers | Ambiguous input rejected, never pick arbitrarily |
| 11. Impersonate another client | Use `merchant-42`'s secret while claiming `merchant-73` | `401`; credential lookup enforces owner |
| 12. Insufficient permissions | `merchant-73` properly signs transfer creation request | Passes authn then `403` at authz |
| 13. Direct backend call | Hit service bypassing trusted gateway | Rejected at network/entrypoint or for missing internal auth |
| 14. Multi-instance nonce race | Two concurrent requests with same client/nonce | At most one nonce claim succeeds |
| 15. Revocation during cache failure | One instance misses revoked-key update | Must reject or be removed from serving; never rely on stale allow data |

**Exercise 4 — Identity handoff:** Write an internal contract containing at least `clientId`, `keyId`, `scopes`, `authenticatedAt`, `issuer`, `audience`, and `expiresAt` if using signed assertions. Specify who may issue, who may accept, how signatures are verified, how header spoofing is prevented, and lifetime bounds. If in-process, identify which middleware sets the security context and where it is cleared after the request.

## 9. Operating and Observing the Boundary

Key metrics to monitor at the **authentication point**: HMAC pass/fail counts, canonicalization errors, out-of-window timestamps, duplicate nonces, nonexistent/revoked keys, key/nonce lookup errors, and verification latency. Track `403` authorization denials separately so permission policy issues are not confused with HMAC signing errors.

Investigation logs may include request ID, server timestamp, handled endpoint, verified client ID/key ID, policy version, authn/authz status, and outcome. **Never log shared secrets**, sensitive bodies, complete replayable requests, or protected internal assertion payloads. An HMAC signature alone does not reveal the secret; however, **a complete request with a valid signature** can be replayed if replay defenses have gaps.

For **key rotation**, boundary verifiers must select secrets by key ID and lifecycle status; scheduled rotation may allow a defined transition period. When a secret is **suspected compromised**, revoke the old version immediately, propagate state to gateways/services, and audit bypass paths. Adding a new secret while still accepting the leaked one does not fix the issue.

Ensure availability without lowering standards: when the nonce store or revocation source is unavailable, sensitive endpoints should **fail closed**, returning appropriate errors and triggering operational alerts. Never silently downgrade an “unverifiable” request into a default principal.

## 10. Authentication Boundary Design Checklist

- [ ] Designate **one authoritative place** responsible for verifying external HMAC requests; all business access paths must traverse an enforced boundary.
- [ ] Separate TLS termination, HMAC authentication, and authorization; never treat internal connections or self-asserted headers as authenticated principals.
- [ ] Maintain an exact canonical request contract covering method, raw path, query, signed headers, body/body hash, encoding, and duplicate/ambiguous input handling.
- [ ] Bind key ID/client ID strictly to credential, environment, scope, and rotation/revocation state; look up valid keys only by owner.
- [ ] Verify signature with the exact secret, signed timestamp, and atomically claimed nonce across instances; never claim nonces before signature validation.
- [ ] Test gateways/reverse proxies against path rewrites, queries, percent-encoding, header normalization, body transforms, and authority/routing.
- [ ] Construct the verified principal only after authn succeeds and pass it via an in-process security context or source-authenticated, spoof-resistant internal channel/assertion.
- [ ] Enforce service authorization by principal, scope, action, and resource; apply idempotency/quotas as needed.
- [ ] Test gateway bypasses, spoofed headers, multi-instance replays, revoked keys, stale caches, and key/nonce store failures.
- [ ] Ensure logs/metrics support investigation without leaking secrets or sensitive data, and authentication errors do not leak credential details.

**Main Point:** The *authentication boundary* is where an untrusted HTTP request is transformed into a **verified identity** via HMAC and accompanying checks. The boundary is meaningful only when the canonical request is preserved per contract, every path passes through verification, and the post-authentication principal is securely handed off to **authorization**.
