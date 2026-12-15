# Sender-constrained tokens

## Learning objectives

In the **Bearer security** chapter of the token security course, a central question is: **how can we prevent a copied access token from being easily used by someone else?** The answer lies not solely in JWT signatures, encryption, or token lifetimes. One major family of defenses is **sender-constrained tokens** — tokens **bound to the sender's ability to prove possession of a key or certificate**.

After studying this lesson, you will be able to:

1. Distinguish **bearer tokens** from **sender-constrained access tokens** and explain why signed/encrypted JWTs do not automatically stop replay.
2. Describe **DPoP (Demonstrating Proof of Possession, RFC 9449)**: asymmetric keys, signed proofs bound to HTTP requests, and access token binding via `cnf.jkt`.
3. Describe **mTLS certificate-bound access tokens (RFC 8705)**: binding tokens to TLS client certificates via `cnf["x5t#S256"]`.
4. Understand the distinct duties of the **Authorization Server** during issuance and the **Resource Server** when validating tokens, sender proofs, scopes, audiences, and resource permissions.
5. Design checks for `htm`, `htu`, `iat`, `jti`, `ath`, `nonce`, anti-replay, and key/certificate operations.
6. Evaluate limitations when attackers can invoke signing keys, when browsers suffer XSS, or when TLS terminates at proxies; choose DPoP/mTLS according to your threat model.

## 1. What happens when a bearer token is copied?

With a **bearer access token**, recipients typically accept requests based on the caller **presenting a valid token**, without requiring independent proof that the caller is the party originally issued the token.

~~~http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_PLACEHOLDER>
~~~

The Resource Server (RS) may verify the JWT signature or look up an opaque token, then check `iss`, `aud`, `exp`, `scope`, and resource permissions. Those checks matter, yet if an attacker steals the **raw unexpired access token**, they can present **that exact token string** to call APIs until it expires or is revoked.

~~~mermaid
sequenceDiagram
    participant C as Legitimate client
    participant A as Attacker
    participant API as Resource Server
    C->>API: Valid Bearer token T
    API-->>C: Allow if token and permissions are valid
    Note over C,A: T is copied from logs, XSS, or device
    A->>API: Resend exact bearer token T
    API-->>A: May allow within T's permission scope
~~~

**Signed JWTs** detect payload tampering, **JWE** protects encrypted confidentiality, **short TTLs** narrow the abuse window, and **narrow scopes/audiences** shrink blast radius. Yet **none of those automatically proves the request sender possesses a private key**.

### Goal of sender-constraining

Instead of asking only "Do you have token T?", the RS also asks:

> "Can you prove the ability to use the key/certificate **that the AS bound to token T**, and does that proof match the current request?"

An attacker who only copies the access token string **without** access to the matching key/certificate cannot easily use the token to call the API.

| Property | Bearer access token | Sender-constrained access token |
|---|---|---|
| Presentation requirement | Primarily holding a valid token. | Valid token **and** proof from the bound key/certificate. |
| Copying token string alone | Often suffices to call APIs. | Usually **insufficient**. |
| Typical mechanisms | `Authorization: Bearer ...` | DPoP or mTLS certificate-bound access tokens. |
| Permission limits | Still needs issuer, audience, scope, lifetime, and policy. | **Still needs every one** of those checks. |
| When attacker controls the key or app | Token can be abused. | **Still abusable** if the attacker can invoke the valid key. |

Sender-constrained tokens **reduce replayability when only the token leaks**, not an absolute guarantee that devices and apps are uncompromised.

## 2. Components of the trust model

An OAuth 2.0 flow typically involves:

- **Client:** application calling APIs; with DPoP, the client generates or receives an appropriate key pair and **holds the private key**.
- **Authorization Server (AS):** issues access tokens and records the **token binding to a key/certificate** per the chosen mechanism.
- **Resource Server (RS):** validates the access token alongside the **current sender proof**, then enforces request/resource permissions.
- **Principal/Resource Owner:** user or service principal authorized to act within granted boundaries.

Cryptographic binding does not replace authorization decisions:

~~~text
request ALLOW only when:
    token is verified and intended for this Resource Server
    AND token is unexpired / in valid state
    AND sender proof is valid and matches token binding
    AND scope suffices for action
    AND principal has permission on the specific resource/tenant
~~~

The AS **must not** merely mint access tokens containing a public-key claim while skipping proof verification during issuance. The RS **must not** check only that a proof has a valid signature while forgetting to compare that public key/certificate against the **issued token**.

## 3. What is DPoP?

**DPoP** per **RFC 9449** enables a client to prove it can use an **asymmetric private key** via a **DPoP proof**: a signed JWS JWT generated for a specific HTTP request. The public key is embedded in the proof header and used to verify the signature.

A DPoP-bound access token is bound by the AS to the **JWK Thumbprint** of the public key (commonly expressed as `cnf.jkt` in JWT access tokens or matching metadata in introspection).

### Distinguish three artifacts

| Component | What is it? | Where is it used? |
|---|---|---|
| **DPoP-bound access token** | Token containing/linked to bound key info, audience, and granted permissions. | RS validates token and key binding. |
| **DPoP proof** | JWS signed by the **client's private key**, tied to method/URI/timestamp/request and at the RS also tied to the access token. | Client sends in HTTP `DPoP` header; RS/AS verifies proof. |
| **Public JWK thumbprint** | Standardized fingerprint of the public JWK used to match bindings. | AS stores/embeds in token; RS compares with proof's key. |

A DPoP proof **is not an access token**, nor does it grant scopes or confirm user data permissions. Conversely, an access token cannot substitute for per-request DPoP proofs.

### Token issuance and API call flow

~~~mermaid
sequenceDiagram
    participant C as Client holding private key K
    participant AS as Authorization Server
    participant API as Orders API
    C->>C: Generate key pair K (public/private)
    C->>AS: Token request + DPoP proof signed with K
    AS->>AS: Validate proof, client, grant, policies
    AS->>AS: Issue token T bound to public key K
    AS-->>C: access_token T, token_type DPoP
    C->>C: Create new proof for GET /orders/42
    C->>API: Authorization: DPoP T + DPoP header: proof
    API->>API: Verify T and proof, compare thumbprint
    API->>API: Verify scope and order permissions
    API-->>C: Authorized response
~~~

This illustrates the flow; obtaining tokens (Authorization Code + PKCE, Client Credentials, etc.) must follow OAuth and AS requirements. DPoP **supplements** key-possession proofs without replacing confidential client auth, PKCE, issuance policy, or consent where applicable.

## 4. What does a DPoP proof contain?

A DPoP proof uses the **JWS** structure, with an illustrative protected header:

~~~json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<PUBLIC_X_BASE64URL>",
    "y": "<PUBLIC_Y_BASE64URL>"
  }
}
~~~

The JWK here **contains only public key components**; never put the private key (`d`) in proofs. Signing algorithms must be **permitted asymmetric algorithms** per RFC/profile; reject `none` and never blindly trust header algorithms without an allowlist.

When calling a **Resource Server**, the payload looks like:

~~~json
{
  "jti": "proof-unique-id-001",
  "htm": "GET",
  "htu": "https://api.example.test/orders/42",
  "iat": 1893456000,
  "ath": "<BASE64URL_SHA256_OF_ACCESS_TOKEN>",
  "nonce": "<OPTIONAL_SERVER_NONCE>"
}
~~~

Placeholders merely explain structure and are **not a valid usable proof**.

| Field | Role | What RS/AS must watch |
|---|---|---|
| `jti` | Unique proof ID to prevent **replaying the same proof** within the acceptance window. | Track reuse across the appropriate RS scope; bound storage duration. |
| `htm` | HTTP method protected by the proof. | Must match the actual request method, e.g., `GET` or `POST`. |
| `htu` | Target URI protected by the proof. | Match effective URI per DPoP rules; **queries and fragments are excluded from `htu`**. |
| `iat` | Proof creation time in NumericDate. | Accept only sufficiently fresh proofs within the time window, allowing reasonable clock skew. |
| `ath` | Base64URL of SHA-256 over the **access token** value. | When presenting a token to the RS, must match the hash of the actual token in the request. |
| `nonce` | Server-supplied challenge value when nonces are enforced. | Verify valid, active nonce issued by the AS or RS. |

**Important:** when a client creates a proof at the **AS token endpoint**, it is not yet presenting an access token to an RS, so **no access-token `ath` is required** in that case. When using a DPoP-bound access token **at an RS**, the proof must include `ath` matching the exact token sent.

A DPoP proof **does not protect all query parameters, request bodies, or arbitrary HTTP headers**. Tampering with request bodies when an attacker can still sign valid proofs must be mitigated by authentication/authorization, TLS, application integrity checks, and business policies.

### HTTP request using DPoP

~~~http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: DPoP <DPOP_BOUND_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

With DPoP, **`Authorization: DPoP`** and the **`DPoP`** header play distinct roles. A DPoP-bound token must never be treated like a bearer token usable without a proof.

In the OAuth token response, the AS issues a DPoP-bound token with the matching `token_type`; for example:

~~~json
{
  "access_token": "<DPOP_BOUND_ACCESS_TOKEN>",
  "token_type": "DPoP",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

Never assume seeing `cnf` in a JWT means you can skip requiring the proof header. The Resource Server must enforce the exact mechanism designated by the token/profile.

## 5. DPoP: how is an access token bound to a public key?

### Issuance steps at the Authorization Server

When a client calls the token endpoint with a DPoP proof:

1. The AS receives the HTTP request with a **`DPoP` header**.
2. The AS validates the JWS proof using the public JWK in the proof header, checking `typ`, `alg`, `htm`, `htu`, `iat`, `jti`, and `nonce` if required.
3. The AS validates **grant, client authentication/PKCE, subject, scope, resource, and policies** like a normal OAuth transaction.
4. When issuing a DPoP-bound access token, the AS computes the **JWK thumbprint** of the public key that verified the proof.
5. The AS embeds that thumbprint in the **issued token**, or stores metadata retrievable via introspection when the RS uses opaque tokens.

Illustrative **JWT access token payload example**, not a proof:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1893456000,
  "exp": 1893456600,
  "cnf": {
    "jkt": "<BASE64URL_JWK_SHA256_THUMBPRINT>"
  }
}
~~~

`cnf` (*confirmation*) identifies the key whose possession the sender must prove; `jkt` is the JWK thumbprint per RFC 7638 rules. With **opaque tokens**, the RS obtains `cnf.jkt` from introspection/trusted metadata instead of inspecting a JWT payload.

A `jkt` **is not a private key**, and the thumbprint value itself **is not a proof**. The sender must prove signing capability using the private key of the corresponding public JWK.

### Usage steps at the Resource Server

The RS checks **two independent yet linked objects**:

~~~text
Access token T:
    verified issuer, audience, exp, scope, state
    token confirmation thumbprint = jkt_expected

DPoP proof P:
    valid signature under public JWK in P
    JWK thumbprint = jkt_proof
    htm/htu match request
    iat fresh enough, jti unused in window
    ath = base64url(SHA-256(T))
    valid nonce if RS requires

Accept sender proof iff jkt_proof == jkt_expected
AND all other proof conditions pass.
Only then evaluate scope and resource permissions.
~~~

If the RS checks the proof signature without comparing `jkt_proof` against the access token's `cnf.jkt`, an attacker can generate their own key pair and sign a proof for a stolen token — defeating sender-constraining.

If the RS compares `jkt` without checking `htm`/`htu`, `ath`, timestamps, or `jti`, an exposed proof can be misused on other requests or replayed.

## 6. Anti-replay for DPoP proofs: `jti`, timestamps, and nonces

DPoP limits using copied tokens, yet **DPoP proofs themselves can be stolen/replayed**. Therefore proofs are designed to be short-lived and bound to individual HTTP requests.

### `jti` is not just a logging field

The RS/AS must detect **reuse of the same proof ID** within an appropriate acceptance scope. Multi-instance deployments must consider:

- The store tracking seen `jti` values must be shared/synchronized across the deployment; keeping it solely in single-instance memory permits replay against other instances.
- Anti-replay identifiers should incorporate **key/proof and necessary context** to avoid false collisions or confusion.
- Bound the time window and storage capacity; reject stale or duplicate proofs.
- If a mandatory anti-replay store goes down, **never silently accept duplicate proofs or skip checks**.

Do not merely add `jti` to a JWT and assume the system resists replay. **Uniqueness only works when the server enforces non-reuse.**

### `iat` and validity window

The RS defines an acceptance window ensuring proofs are recent enough while allowing reasonable clock skew. Stale or implausibly dated proofs must be rejected. Never give proofs lifetimes as long as access tokens; **generate a fresh proof per HTTP request**.

### Server-issued nonces by AS/RS

DPoP supports nonces when servers need proofs bound to a fresh challenge, e.g., limiting pre-computation of valid proofs over extended windows.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as Resource Server
    C->>API: Token T + DPoP proof lacking matching nonce
    API-->>C: Response use_dpop_nonce + DPoP-Nonce: N
    C->>C: Create new proof with nonce N and fresh jti
    C->>API: Token T + new DPoP proof
    API->>API: Verify nonce, jti, iat, htm, htu, ath, key binding
    API-->>C: Process request if all checks succeed
~~~

The AS and RS may have **distinct nonces** with separate scopes/policies. Clients must not confuse a nonce from one server with a nonce for another. On every retry, mint a new proof with a fresh `jti`; never replay the exact rejected proof.

**Limitation:** because DPoP `htu` excludes queries and fragments per RFC, a single proof does not bind individual query parameters. Thus **never rely on DPoP alone** to protect request semantics/mutations; API authorization must still validate full request inputs.

## 7. mTLS certificate-bound access tokens

**Mutual TLS (mTLS)** lets servers validate a **client certificate** during TLS connections. Per **RFC 8705**, access tokens can be bound to a client's certificate so the RS verifies **the current caller presents a certificate matching the token**.

### Two related but distinct concepts

| Concept | Purpose |
|---|---|
| **mTLS client authentication** | Client uses a certificate to authenticate its client identity to the AS per configured mechanism. |
| **mTLS certificate-bound access token** | AS binds the token to a certificate, and the RS requires the TLS connection to present a matching certificate to use the token. |

Systems may apply mechanisms per their policies/profiles; **authenticating the client at the AS** does not automatically guarantee the RS checks access token binding. Conversely, appropriate self-signed certificate models per RFC can support sender-constraining where supported, yet that **does not mean** the certificate is trusted by CAs for arbitrary purposes.

### Binding certificates via `cnf["x5t#S256"]`

When the AS issues a certificate-bound JWT access token, claims may look like:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "service-orders",
  "aud": "billing-api",
  "scope": "billing:read",
  "exp": 1893456600,
  "cnf": {
    "x5t#S256": "<BASE64URL_SHA256_OF_CERT_DER>"
  }
}
~~~

The `x5t#S256` value is the Base64URL-encoded **SHA-256 thumbprint of the DER-encoded client certificate**. For opaque tokens, the RS can retrieve matching info via introspection.

### Verification steps at the Resource Server

1. The RS receives the request over TLS per mTLS policy and obtains the **client certificate properly verified by the TLS stack**.
2. The RS verifies the access token was issued by a trusted AS with valid audience, token type, timestamps, and state.
3. The RS computes the thumbprint from the **certificate genuinely attached to the trusted connection** and compares it to the token's `cnf["x5t#S256"]`.
4. Only after binding matches does the RS evaluate `scope`, principal, and object permissions.

~~~mermaid
sequenceDiagram
    participant C as Client holding certificate private key
    participant AS as Authorization Server
    participant API as Billing API
    C->>AS: Token request over TLS with client certificate
    AS->>AS: Apply policy and bind cert thumbprint to token
    AS-->>C: Certificate-bound access token T
    C->>API: TLS with client certificate + access token T
    API->>API: Verify TLS client cert and token T
    API->>API: Compare cert thumbprint with cnf x5t#S256
    API->>API: Verify audience, scope, and data permissions
    API-->>C: Return only authorized data
~~~

With mTLS-bound tokens, HTTP access token syntax may follow bearer-style conventions per profile, **yet in practice the RS must require the matching certificate**. Never treat a certificate-bound token as a plain bearer token just because the `Authorization` header uses a familiar scheme.

### Risks when TLS terminates at a reverse proxy or API Gateway

If a proxy **terminates TLS**, the backend no longer directly sees the original client certificate. An especially dangerous bug is a backend blindly trusting:

~~~http
X-Client-Cert: <CERTIFICATE_SUPPLIED_BY_UNTRUSTED_CALLER>
~~~

If external clients can set this header, an attacker can forge certificate or thumbprint data. The architecture must ensure:

- The proxy validates the client certificate on the **real** TLS connection.
- The proxy → backend channel is protected and reliably authenticated, or the proxy verifies token binding at a defined boundary.
- The proxy **strips/overwrites** any caller-supplied certificate headers and passes only verified metadata over a trusted channel.
- The backend trusts forwarded certificate context only from authenticated proxies under explicit rules, never arbitrary "client-cert" headers.
- End-to-end tests verify traversal across gateways, load balancers, service meshes, and reverse proxy layers.

mTLS sender-constraining fails if the system **breaks the trust link between the real TLS connection and the certificate compared against the token**.

## 8. DPoP vs. mTLS: which should you choose?

| Criterion | **DPoP (RFC 9449)** | **mTLS certificate-bound (RFC 8705)** |
|---|---|---|
| Proof mechanism | Per-HTTP-request JWS proof signed with private key. | TLS handshake with client certificate and matching private key. |
| Token bound to | JWK thumbprint `cnf.jkt`. | Certificate thumbprint `cnf["x5t#S256"]`. |
| Request binding | `htm`, `htu`, `iat`, `jti`, `ath`, and nonce when needed. | Relationship between token and certificate presented on TLS connection. |
| Operations | Generate proof per request; check replay cache/nonce and URI. | Manage PKI/certs, TLS gateways, certificate rotation. |
| Suitable environments | Public clients capable of generating/holding keys; proof-aware APIs. | Backend-to-backend and infrastructure with reliable client certificate support. |
| When token is copied | Copy alone is insufficient if attacker cannot invoke private key. | Copy alone is insufficient if attacker cannot use bound private key/certificate. |
| When private key is compromised or abused | Risk remains. | Risk remains. |

This is an **architectural selection** comparison, not a ranking that DPoP is universally safer than mTLS or vice versa. Consider client capabilities, key management, latency requirements, TLS topology, proxy/gateway architecture, and risk profile.

### Crucial commonalities

- **The AS must issue the binding** from a trusted token/metadata source.
- **The RS must verify the binding** on live requests, not merely check token expiration.
- **Scope, audience, and resource authorization** remain mandatory.
- **Private keys/certificates** must be protected; if attackers can invoke the key, sender-constraining no longer fully protects.
- **Refresh tokens** and sessions require dedicated protection/revocation strategies.

## 9. Sender-constrained tokens do not solve every incident

### 9.1. Token stolen, key NOT stolen

This is the exact scenario sender-constraining targets. An attacker holds the access token string yet cannot generate a valid DPoP proof or complete an mTLS handshake with the matching certificate/key. The RS rejects when binding checks are properly enforced.

### 9.2. Attacker can invoke the private key

If the private key leaks alongside the token, or the attacker controls an environment where the key can sign/complete TLS handshakes, the attacker **can keep generating valid proofs**. DPoP does not prove the client app is malware-free. HSMs, TPMs, secure enclaves, or non-exportable key stores reduce key extraction risk, yet **do not necessarily stop malware running in the same context from calling signing APIs**.

### 9.3. XSS in the browser

DPoP reduces the risk of an attacker **exfiltrating a token from the browser to use on another device** when the private key is non-exportable. However, malicious JavaScript running in a compromised origin can **read or invoke tokens** and ask the runtime to sign proofs/drive the app while the session stays active. Therefore prevent XSS, apply appropriate CSP, limit token exposure to JS, consider BFFs, and never treat DPoP as a substitute for frontend security.

### 9.4. Replaying an unexpired proof

Copied DPoP proofs can still be replayed if `jti` is untracked or time windows are overly wide. `nonce` plus `iat`, `jti`, `htm`, `htu`, and `ath` checks mitigate this. Ensure multiple RS instances share consistent replay enforcement.

### 9.5. Over-privileged client grants

A valid DPoP/mTLS token **does not protect** against an AS unnecessarily granting `payments:refund`. These mechanisms verify key usability, **not whether consent, scope, or policy is appropriate**. The Authorization Server must apply least privilege and the Resource Server must enforce business operations.

### 9.6. Another tenant's data with valid token and proof

A user with `orders:read`, `aud=orders-api`, and a valid proof still **cannot** read another user's/tenant's order without authorization. Sender constraints are only **one token-usage protection layer**, not a replacement for object-level authorization.

## 10. Verification flow at the Resource Server

### Recommended processing sequence

~~~mermaid
flowchart TD
    A["Client calls API with access token"] --> B{"Valid token type, format, and channel?"}
    B -- No --> R1["Reject: unacceptable token"]
    B -- Yes --> C{"Token verified? Valid iss/aud/exp/state?"}
    C -- No --> R1
    C -- Yes --> D{"Binding type per policy?"}
    D -- DPoP --> E["Verify JWS proof, htm/htu/iat/jti/ath/nonce"]
    D -- mTLS --> F["Verify TLS client cert and thumbprint"]
    D -- Unbound --> G{"Does API allow bearer per policy?"}
    E --> H{"Proof key matches cnf.jkt?"}
    F --> I{"Cert matches cnf.x5t#S256?"}
    G -- No --> R1
    G -- Yes --> J["Proceed under bearer policy"]
    H -- No --> R1
    I -- No --> R1
    H -- Yes --> K{"Scope sufficient?"}
    I -- Yes --> K
    J --> K
    K -- No --> R2["403: insufficient permission"]
    K -- Yes --> L{"Principal permitted on object/tenant?"}
    L -- No --> R2
    L -- Yes --> OK["Allow action within bounds"]
~~~

For endpoints **requiring sender-constrained access tokens**, the unbound bearer branch must be rejected; never "fall back to bearer" simply because DPoP/mTLS verification failed.

### Pseudocode for validating DPoP-bound access tokens

~~~text
handleRequest(request):
    token = parseAccessTokenWithExpectedAuthorizationScheme(request)
    if token missing:
        rejectUnauthenticated()

    validatedToken = validateTokenFromTrustedIssuer(token)
      # JWT: verify signature/key/algorithm, iss/aud/exp/nbf/type
      # opaque: authenticated introspection + active/aud/scope/exp
    if invalid(validatedToken) or not intendedForThisAPI(validatedToken):
        rejectUnauthenticated()

    if validatedToken.isDpopBound:
        proof = parseDpopHeader(request)
        if missing(proof):
            rejectUnauthenticated()
        verifiedProof = verifyDpopJws(proof, allowedAlgs, publicJwk)
        if invalid(verifiedProof):
            rejectUnauthenticated()
        if verifiedProof.htm != actualMethod(request)
            or verifiedProof.htu != effectiveUriWithoutQueryOrFragment(request):
            rejectUnauthenticated()
        if not recent(verifiedProof.iat):
            rejectUnauthenticated()
        if not constantTimeEquals(verifiedProof.ath, hashAccessToken(token)):
            rejectUnauthenticated()
        if serverRequiresNonce and not validNonce(verifiedProof.nonce):
            rejectUnauthenticated()
        if thumbprint(verifiedProof.publicJwk) != validatedToken.cnf.jkt:
            rejectUnauthenticated()
        if not atomicallyRegisterUniqueProofId(
                verifiedProof.publicJwk, verifiedProof.jti, replayWindow):
            rejectUnauthenticated()

    else if validatedToken.isMtlsBound:
        certificate = verifiedClientCertificateFromTrustedTlsContext(request)
        if certificate missing or sha256Thumbprint(certificate) != validatedToken.cnf.certThumbprint:
            rejectUnauthenticated()

    else if thisAPI.requiresSenderConstrainedTokens:
        rejectUnauthenticated()

    if not validatedToken.grantedScopes.containsExact(requiredScope(request)):
        rejectInsufficientScope()

    resource = loadTrustedResource(request.resourceId)
    if not authorized(validatedToken.principal, request.action, resource):
        rejectForbidden()

    return performAuthorizedAction(resource)
~~~

This is **conceptual pseudocode**, not a complete hand-rolled DPoP/mTLS algorithm. Trusted libraries/gateways must handle URI canonicalization, JWS validation, `jwk` checks, atomic anti-replay, nonces, TLS client identity, protocol errors, and detailed RFC conditions. Never hand-roll cryptographic primitives or ad-hoc comparisons when middleware supports them.

### Java example: authorization over verified results

The `ValidatedAccessToken` and `SenderProofResult` types here are constructed solely by a **trusted security verification layer**, never from client-supplied data:

~~~java
import java.util.Objects;
import java.util.Set;

record ValidatedAccessToken(
    String subject,
    String tenantId,
    Set<String> audience,
    Set<String> scopes,
    boolean active
) {}

record SenderProofResult(boolean verified, String bindingMethod) {}
record Order(String id, String ownerId, String tenantId) {}

final class OrderAccessPolicy {
    static boolean canRead(
            ValidatedAccessToken token,
            SenderProofResult proof,
            Order order) {
        if (token == null || proof == null || order == null) {
            return false;
        }
        if (!token.active() || !proof.verified()) {
            return false;
        }
        if (token.audience() == null
                || !token.audience().contains("orders-api")
                || token.scopes() == null
                || !token.scopes().contains("orders:read")) {
            return false;
        }
        return token.tenantId() != null
                && token.subject() != null
                && Objects.equals(token.tenantId(), order.tenantId())
                && Objects.equals(token.subject(), order.ownerId());
    }
}
~~~

The code above **does not** verify DPoP JWTs, certificates, issuers, or signatures; it illustrates only the **business permission** layer operating on middleware-verified outputs. Never let callers pass `SenderProofResult(verified=true)`. Enforce DPoP and mTLS along every route reaching business logic, including internal endpoints inside the protected boundary.

## 11. Storage, re-issuance, refresh, and key rotation

### Storing keys and access tokens

- **Never log or leak private keys in logs, URLs, repositories, analytics, crash reports**, or public frontend assets.
- Where possible, use a **secure key store/keystore** or non-exportable platform keys; control explicitly who may **invoke** the key.
- Tokens should keep **audience, scope, and TTL minimal** as needed. Sender-constrained tokens still need token protection because attackers may target the app or steal keys too.
- In browsers, prevent **XSS**; in mobile/backends, protect backups, deployment secrets, and key access permissions.
- With mTLS, manage certificate lifecycles, expiry, renewal, CA/trust policies, and authenticated TLS channels.

### When keys rotate, can old tokens still be used?

A DPoP token is bound to the **old key's** thumbprint. A proof signed with a **new** key must not automatically be accepted for the old token simply because the client ID matches. The client must obtain a **new access token bound to the new key** per AS flow and policy.

With mTLS, swapping certificates can change `x5t#S256`; tokens bound to the old certificate stop working with the new certificate. AS/RS must coordinate lifetimes, issuance flows, and certificate transitions.

Never weaken policy to "accept any key belonging to the same user" to avoid disruption, as that defeats binding **a specific token to a specific key**.

### Should refresh tokens also be sender-constrained?

Refresh tokens can sustain access far longer than access tokens, requiring special protection. Depending on design and client type, the AS may apply **refresh token rotation**, sender-constraining, or combined controls to detect/stop stolen tokens.

When a refresh token is bound to a DPoP key, the AS must verify a **valid proof from the matching key** whenever the client uses the refresh token, per profile and policy. DPoP proofs presented at the token endpoint **do not include an RS access token `ath`**.

Never assume a **DPoP-bound access token automatically means all related refresh tokens are properly protected**. Verify refresh token policy and implementation separately.

### Revocation and permission state

Sender-constraining stops thieves holding only the token, yet **does not replace revocation**. When a user is locked, a client is disabled, consent is withdrawn, a key leaks, or tenant permissions shift, RS/AS need TTLs, introspection, denylists, or live status/permission checks.

Signatures and `cnf` can remain valid after permissions are revoked. How rapidly permission updates apply is an **authorization** requirement, not something DPoP/mTLS solves automatically.

## 12. Microservice calls and multiple Resource Servers

A client holds a token `aud=orders-api` and a valid DPoP proof for `GET https://api.example.test/orders/42`. The Orders API needs to call the Billing API. **You cannot simply forward the old token/proof**:

- A token with `aud=orders-api` is not intended for the Billing API.
- The DPoP proof binds to the `htm`/`htu` of the Orders request, invalid for a different request to Billing.
- The Orders API lacks the original client's private key and **must never impersonate** the client holding that key.

~~~mermaid
sequenceDiagram
    participant Client
    participant Orders as Orders API
    participant AS as Authorization Server
    participant Billing as Billing API
    Client->>Orders: Token O + proof for Orders
    Orders->>Orders: Verify token O, proof, read permission
    Orders->>AS: Request token B for Billing per supported grant/policy
    Note over Orders,AS: E.g. service token or token exchange
    AS-->>Orders: Token B aud=billing-api, appropriate sender binding
    Orders->>Billing: Token B + Orders' sender proof/certificate
    Billing->>Billing: Verify B, binding, scope, and permissions
    Billing-->>Orders: Result per policy
~~~

**Client Credentials** or **Token Exchange (RFC 8693)** may fit if supported by the AS and system. Issuing token B must rely on **trusted relationships and Orders' actual authority**, or controlled user delegation. Never forge new tokens by altering `aud`/`cnf`/`scope` on the initial token.

If multiple Resource Servers are issued the same access token, **each RS must still verify audience, scope, and sender binding properly**; a **fresh DPoP proof is generated per HTTP request**.

## 13. Common mistakes and mitigations

| Mistake | Why is it dangerous? | Right principle |
|---|---|---|
| "The JWT is signed, so we don't need DPoP/mTLS." | JWT signatures do not prove the current caller holds a private key. | Use sender proofs if your threat model requires limiting stolen-token replay. |
| "A validly signed DPoP proof is enough." | Attackers can sign proofs with their own key for a stolen token. | **Match the proof's thumbprint against the token's `cnf.jkt`**. |
| "No need for `ath` at the RS." | The proof is not bound to the presented access token. | Verify `ath` matches the request's token per RFC. |
| "Check only `htm`, skip `htu`." | Proofs can be replayed against unintended URIs. | Verify method **and** effective target URI. |
| "Having `jti` automatically stops replay." | Without state tracking, proofs can be accepted repeatedly. | Enforce uniqueness within an appropriate window. |
| "DPoP proofs cover queries and bodies too." | The DPoP RFC does not protect the full request payload. | Validate request contents and authorization separately. |
| "A token with `cnf` is automatically safe." | Skipping proof/cert verification at the RS degrades it to bearer. | Enforce binding at the receiving server. |
| "`X-Client-Cert` header from the Internet proves mTLS." | Callers can forge headers. | Trust TLS certificate context only from trusted proxies/stacks. |
| "mTLS client auth at AS suffices for all APIs." | The RS might not verify cert-bound tokens. | Separate client auth from token binding; enforce wherever needed. |
| "Non-exportable DPoP keys eliminate XSS worries." | Malicious scripts can still invoke the key inside the compromised origin/app. | Prevent XSS, protect sessions, and limit privileges. |
| "Rotate keys and keep using old tokens." | Tokens were issued for the prior key's thumbprint. | Request new tokens bound by the AS to the new key. |
| "With sender proofs, skip scope/audience." | Proofs do not establish business permissions. | Keep checking issuer, audience, scope, tenant, and objects. |

## 14. Testing matrix

Suppose the Orders API accepts only **DPoP-bound access tokens** with `aud=orders-api` and `scope=orders:read`. Order 42 belongs to `tenant-a` and is owned by `user-123`.

| Token and proof | Expectation | Reason |
|---|---|---|
| Valid token, proof matches key/method/URI/`ath`, fresh `jti`; user-123 reads order 42 | **PERMIT** when other policies pass. | Matching binding, scope, and resource permissions. |
| Valid token, **missing** `DPoP` header | **DENY**. | Missing mandatory proof. |
| Token `cnf.jkt=K1`, proof signed with K2 | **DENY**. | Proof key mismatches token. |
| Proof uses right key, invalid JWS signature | **DENY**. | Invalid cryptographic proof. |
| Proof uses right key, `htm=POST` on GET request | **DENY**. | Wrong HTTP method. |
| Proof uses right key, `htu` targets another API | **DENY**. | Wrong target URI. |
| Proof uses right key, `ath` hashes a different token | **DENY**. | Proof not bound to the presented access token. |
| Proof has stale `iat` or exceeds future skew | **DENY**. | Outside validity window. |
| Proof reuses `jti` within anti-replay window | **DENY**. | Proof replay. |
| RS requires nonce, proof omits/has wrong nonce | **DENY** or return appropriate nonce challenge. | Fails challenge requirement. |
| Access token has valid proof, `aud=billing-api` | **DENY**. | Token not meant for Orders. |
| Valid token and proof, missing `orders:read` | **DENY (typically 403)**. | Insufficient scope. |
| Valid token/proof, user in tenant B, order in tenant A | **DENY**. | Lacks object-level authorization. |
| mTLS token has `cnf["x5t#S256"]=C1`, caller presents cert C2 | **DENY**. | Certificate mismatches binding. |
| mTLS token with valid cert, backend sees only forged client-cert header | **DENY**. | Header is not a trusted TLS certificate context. |
| Attacker steals token, **lacks private key** | **DENY** when sender binding is enforced properly. | Copying token alone is insufficient. |
| Attacker holds token **and can invoke private key** | **Remains abusable**. | Sender constraining does not guarantee a clean caller environment. |

Add **integration tests through real gateways** with HTTPS, proxy header errors, key rotation, nonce retries, multi-instance RS clusters, and anti-replay cache failures; unit testing a `cnf` comparison helper alone does not prove end-to-end safety.

## 15. Reasoning scenarios

**Scenario A — Is signing the token enough?** A JWT access token is RSA-signed and unexpired. An attacker steals a copy without the AS's private key. Can they still call a bearer-token API?

**Explanation:** Yes, potentially. The attacker needs no new signature—just resending the **exact token**. Sender-constraining adds possession of the **client's** key/certificate, distinct from the **AS's** issuance signature.

**Scenario B — Attacker's own DPoP proof.** An attacker holds a token carrying the legitimate client's `cnf.jkt`. They generate another key pair and sign a fresh DPoP proof. Will the API accept it?

**Explanation:** No, if the RS compares the proof's JWK thumbprint against the token's `cnf.jkt`. A valid signature under an arbitrary key **is not enough**.

**Scenario C — Proof copied to another endpoint.** A proof has `htm=GET` and `htu=https://api.example.test/orders/42`, yet the attacker uses it for `POST /orders/42/cancel`. Outcome?

**Explanation:** Rejected due to method mismatch; additionally, the cancel endpoint needs its own scope/permission. Checking only the JWS signature while skipping `htm`/`htu` is a severe flaw.

**Scenario D — Multi-instance replay.** The RS runs two instances, each tracking spent `jti` values in local RAM. Proof P hits instance 1 and is immediately replayed to instance 2. What is the risk?

**Explanation:** Instance 2 will not know P was already spent and accepts the replay. Anti-replay stores and distributed state must match validity windows and deployment topology.

**Scenario E — Private key abused via XSS?** The DPoP key is non-exportable from WebCrypto, yet an attacker executes JavaScript inside the origin and calls the signing API using that key. Does DPoP completely stop them?

**Explanation:** No. Non-exportability curbs moving the key to another device, yet malicious code can still **invoke the key** inside the compromised context. Prevent XSS, limit privileges, and protect sessions.

**Scenario F — Gateway forwards certificate via header.** The backend accepts `X-Client-Cert`, yet external clients can set that header. The backend checks its hash against `cnf`. Safe?

**Explanation:** No. Unless the header arrives over a trusted channel from a proxy that verified the TLS client certificate, attackers can spoof it. Control TLS termination, strip untrusted headers, and bind proxy–backend trust.

**Scenario G — Valid key, wrong tenant.** A client has a DPoP-bound token with `orders:read` and a valid proof, yet requests an order belonging to another tenant. Should data be returned?

**Explanation:** No, absent explicitly designed cross-tenant authorization. Sender binding verifies only **who can use the key**, not permission to read the record.

## Implementation checklist

1. **Choose a threat model:** are you defending against copied tokens, TLS channels, XSS-affected apps, leaked keys, or untrusted clients? Sender-constraining solves a specific slice.
2. **Define supported token types:** bearer, DPoP-bound, mTLS certificate-bound, JWT/opaque; never fall back automatically to bearer when a required proof fails.
3. **AS binds on issuance:** verify proof/cert, client/grant, resource, and scope; emit tokens/metadata with accurate key confirmation.
4. **RS validates tokens before authorizing:** trusted issuer, signature/introspection, audience, timestamps, state, and API-appropriate token type.
5. **Full DPoP proof checks:** JWS with trusted public JWK, allowed `alg`, `typ`, `htm`, `htu`, `iat`, `jti`, `ath` at RS, nonce when required, plus matching `cnf.jkt`.
6. **Distributed anti-replay:** fresh proof ID per request; check duplicates, timestamps, nonces, and handle anti-replay store failures per policy.
7. **mTLS certificate-bound:** certificates validated in the TLS stack, thumbprint matching `cnf["x5t#S256"]`; trusted proxy–backend channel rejecting forged headers.
8. **Protect keys/certificates:** appropriate storage, minimal key invocation rights, rotation, TTLs, key-compromise response, and re-issuing tokens upon key change.
9. **Refresh and revocation:** protect refresh tokens separately, bound renewals, revoke on permission/consent shifts, and check current rights on sensitive actions.
10. **Authorization unchanged:** action-appropriate scopes, RS-specific audiences, tenant/owner checks, business/field rules, and resource state.
11. **Negative testing:** missing proofs, mismatched `ath`/`jkt`/certs, replayed `jti`, wrong method/URI/nonce/time, gateway spoofing, wrong-audience tokens, and wrong tenants.

## Key takeaways

**Sender-constrained tokens** require API callers to prove **the ability to use a key or certificate that the AS bound to the access token**. **DPoP** uses per-request JWS proofs bound via `cnf.jkt`; **mTLS certificate-bound tokens** use TLS client certificates and the `cnf["x5t#S256"]` thumbprint. Both mitigate attacks where an attacker **copies only the token**, without guaranteeing safety if the attacker can invoke the key, controls the client, or holds overly broad granted privileges. The Resource Server must always verify **issuer, audience, lifetime, scope, state, principal, and per-resource permissions**, while also protecting token lifecycles, refresh tokens, and revocation.

### References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638)
- [RFC 7800 — Proof-of-Possession Key Semantics for JWTs](https://www.rfc-editor.org/rfc/rfc7800)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
