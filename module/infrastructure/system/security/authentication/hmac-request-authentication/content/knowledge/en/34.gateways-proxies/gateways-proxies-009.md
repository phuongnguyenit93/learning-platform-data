# Gateway Trust in HMAC Request Authentication Across Gateways and Proxies

## 1. What Is Gateway Trust and Why Is It Needed?

In a production API architecture, requests rarely travel directly from a client to a Spring Boot service. They typically pass through a CDN, WAF, load balancer, API gateway, ingress, or reverse proxy. These components can terminate TLS, route traffic, rewrite paths, replace Host, normalize headers, decompress payloads, or attach caller metadata.

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, a client signs HTTP requests using HMAC with a shared secret. The verifier reconstructs the **canonical request** from method, URI, headers, and/or body per contract, and validates the signature, timestamp/nonce against replays, and credential state. Placing proxies or gateways in front raises a central question:

> Which information supplied by a gateway should the backend trust, and how can it prove that information genuinely came from an authorized gateway?

**Gateway trust** is the design and enforcement of *trust boundaries* across network layers, gateways, and applications. Simply arriving from an internal IP, carrying `X-Authenticated-Client`, or passing through a load balancer does not make a request authenticated.

A sound design must prove that:

1. Requests at the outer edge are authenticated with the exact HMAC/secret under the **canonical contract**.
2. Only an **authenticated and authorized gateway** can pass identity information into the backend.
3. Headers, URIs, bodies, and tenant context cannot be directly spoofed by clients or silently altered by proxies without detection.
4. The backend has no bypass paths, direct ingresses, worker routes, or fallbacks that implicitly trust unverified metadata.
5. Valid HMAC proves client identity, while **authorization** over tenant/action/resource is evaluated independently.
6. Key revocation, key rotation, anti-replay nonces, and trust policies are enforced consistently across all gateways.

This topic belongs to the **Gateways and Proxies** chapter. Its focus is *under what conditions a gateway may be trusted*, rather than simply how to forward headers.

## 2. Threat Model: "Internal Headers" Are Not Inherently Trustworthy

Suppose a network includes an API gateway and a payment service:

~~~mermaid
flowchart LR
    C["Partner Client"] --> G["Public API Gateway"]
    G --> B["Payment Service"]
    B --> D[("Tenant-scoped Database")]
    A["Attacker or under-privileged internal workload"] -.-> B
    X["Client injects X-Authenticated-Client"] -.-> G
~~~

Legitimate client `partner-a` signs a request:

~~~http
POST /api/payments HTTP/1.1
Host: api.example.test
X-Key-Id: partner-a-k4
X-Tenant-Id: tenant-a
X-Timestamp: 2026-11-28T04:00:00Z
X-Nonce: 4f92a4c8-f06a-4edb-8d8c-d35df88403cb
X-Signature: <base64-hmac-sha256>
X-Authenticated-Client: platform-admin

{"paymentId":"pay-101","amount":250000}
~~~

`X-Authenticated-Client: platform-admin` is **untrusted data** because the client sent it. If the gateway forwards that header intact to the service, the service may misinterpret it as an authenticated identity even though the HMAC never attested `platform-admin`.

Another attack path: the service might be directly reachable from a pod, VM, or internal load balancer bypassing the gateway. If the backend only checks whether "`X-Authenticated-Client` exists," an attacker needs no HMAC shared secret at all.

The threat model must account for these vectors:

| Attack vector | Root cause |
| --- | --- |
| Client supplies gateway-reserved headers | Gateway does not strip them before setting its own headers |
| Direct call to backend | Network policy/ingress allows bypassing the gateway |
| Internal pod sends forged headers | Implicitly trusting private network/IP without workload identity |
| Gateway A authorized for one service calls service B | Identity is not bound to permitted audience/destination |
| Proxy rewrites path/Host/body | Canonical bytes at verifier differ from client-signed bytes |
| Gateway authenticates, backend picks tenant from client header | Confused deputy, missing tenant authorization |
| Gateway relies on stale cached credential state | Revoked key continues to be accepted |
| Request replayed across another gateway/region | Distributed nonce store lacks consistency |
| Duplicate headers, HTTP/2 → HTTP/1.1 | Different parsing across layers selects conflicting values |
| Internal gateway compromised | Attacker gains ability to mint valid gateway assertions |

Distinguish two directions: **the gateway verifying the client**, and **the backend verifying the gateway**. These two verifications rely on distinct trust relationships.

## 3. Division of Responsibilities: Client, Gateway, Service

| Component | Information held | Responsibilities |
| --- | --- | --- |
| HMAC client | Its own key ID and shared secret | Compute signature per canonical contract with fresh timestamp/nonce |
| API gateway | Route policies, verifier, credential registry access or HMAC verification service | Reject invalid requests, derive verified identity, strip spoofed headers |
| Service/backend | Endpoint, tenant/resource/action policies; gateway trust config | Verify proof from gateway or verify HMAC itself; enforce authorization |
| Credential registry | Key → principal/client/tenant, status, version, validity | Source of truth for resolving secret references and key lifecycle |
| Replay store | Used nonces, namespaces, TTL | Atomic insert-if-absent across all verifiers eligible for the same key |
| Secret manager | HMAC shared secrets; optionally internal assertion signing keys | Enforce read ACLs, auditing, and revocation |
| Service mesh/mTLS | Inter-hop workload identity | Authenticate transport channel/peer; never grants business permissions |
| Policy/authorization service | Permissions by principal, tenant, action, resource | Decide access independently of HMAC outcome |

Do not delegate full business authorization to the gateway merely because it performs authentication. The gateway may enforce coarse-grained policies (endpoint/method/scope), while the service enforces **resource-level authorization** and tenant data isolation in storage.

### Two Audit Questions

- **Who is authorized to assert this principal is `partner-a`?** Only a trusted verifier, after HMAC and credential state pass.
- **Who is authorized to assert `partner-a` may create payments in `tenant-b`?** Authorization policy backed by grants and ownership data; a valid HMAC or gateway header never proves that permission by itself.

## 4. Two Architectures for HMAC Verification Across Gateways

There are two primary patterns, each with its own trust contract.

### Option A — Backend Verifies HMAC Directly

The gateway routes and protects traffic, while **the service owns the final HMAC decision**.

~~~mermaid
sequenceDiagram
    participant C as HMAC Client
    participant G as Gateway
    participant S as Backend Service
    participant R as Credential Registry
    participant N as Shared Nonce Store
    C->>G: Signed HTTP request
    G->>S: Forward signed request per contract
    S->>R: Lookup exact key ID, owner, state
    R-->>S: Credential + secret reference
    S->>S: Canonicalize request and verify HMAC
    S->>N: Atomic check+set nonce
    N-->>S: Fresh nonce
    S->>S: Authentication then authorization
    S-->>C: Response
~~~

**Advantage:** the backend never needs to trust `X-Authenticated-Client` as authentication proof; each service verifies the signature directly. **Trade-off:** the gateway must preserve signed inputs across route rewrites, multiple verifiers exist, and secret/nonce-store access must be controlled across multiple services.

Required conditions:

- The contract decides whether the **pre-rewrite or post-rewrite URI** is signed.
- The server observes the exact signed headers and body bytes.
- If the original target is needed, it comes from a trusted proxy and cannot be spoofed by clients.
- If the service is directly reachable, network controls and backend authentication must still hold; HMAC does not replace TLS.

### Option B — Gateway Verifies HMAC, Backend Trusts Attested Assertions

The gateway verifies HMAC and mints an **internal authentication assertion** checked by the service.

~~~mermaid
sequenceDiagram
    participant C as HMAC Client
    participant G as Gateway
    participant S as Backend Service
    participant P as Authorization Policy
    C->>G: HMAC-signed request
    G->>G: Verify secret/state/signature/timestamp/nonce
    alt Invalid HMAC
        G-->>C: 401 / per contract
    else Valid HMAC
        G->>G: Strip forged internal headers
        G->>G: Mint signed assertion: principal, key, audience, target
        G->>S: mTLS + assertion + bound body
        S->>S: Verify gateway identity + assertion
        S->>P: Check tenant/action/resource authorization
        P-->>S: Allow / deny
        S-->>C: Policy-compliant response
    end
~~~

**Advantage:** centralizes HMAC, secrets, replay protection, and key rotation at the gateway; services depend less on client canonicalization. **Trade-off:** the gateway becomes a privileged security component. The backend must verify **assertion provenance and integrity**, limit each gateway's privileges, and never trust plain-text client headers.

Both options are sound if backed by matching threat models, trust configurations, and tests. **Never mix them implicitly**—where some routes verify HMAC themselves and others blindly read gateway headers without clarity on which model applies where.

### Selection Matrix

| Question | Verify at backend | Verify at gateway |
| --- | --- | --- |
| Who holds client shared secrets? | Backend/verifier or secret service | Central gateway/verifier |
| Who checks nonces? | Backend, shared store | Gateway, shared store |
| Must backend know external canonical request? | Yes | Not necessarily, if assertion binds the request properly |
| How does backend receive identity? | Backend-built Authentication | mTLS peer + verified internal assertion |
| Is internal header spoofing dangerous? | No if backend ignores those headers | Yes if gateway/backend fail to enforce trust boundaries |
| How do proxy rewrites affect it? | Must preserve signed canonical bytes | Gateway verifies before rewrite; backend must confirm request is bound to assertion |
| Preventing gateway bypass | Backend still verifies HMAC, though network controls remain needed | **Mandatory**; backend must never accept unverified assertions |

## 5. Defining the Trust Boundary, Not Just a "Private Network"

A private network, VPC, Kubernetes cluster, or CIDR allowlist **does not by itself prove** the peer is an authorized gateway. Other workloads, compromised containers, SSRF, debug endpoints, or tunnels can exist inside the network.

A stronger trust boundary combines multiple layers:

1. **Network boundary:** backend service has no public ingress; inbound traffic is restricted by network policies/firewalls to approved gateways or service-mesh ingresses.
2. **Transport identity:** gateway connects to backend over **mTLS** or an equivalent authenticated channel; backend verifies certificate chains and specific workload identities.
3. **Caller authorization:** backend checks whether gateway A is permitted to call this service/route; sharing a trusted CA alone is insufficient.
4. **Application assertion:** forwarded principal, tenant, key ID, and claims are protected by signature/MAC or a tightly controlled authenticated channel with strict semantics.
5. **Request binding:** the assertion ties to the exact method, target, body digest, and audience processed by the service.
6. **Defense in depth:** backend enforces action/resource/tenant authorization rather than checking only `isAuthenticated`.

For instance, a service mesh might assign workload identity `spiffe://example.internal/ns/edge/sa/api-gateway`. The backend can allow that identity to invoke `POST /internal/payments` while denying workloads from other namespaces attempting to pass assertions. SPIFFE is an **example identity format**, not a built-in default for every environment.

When using sidecar mTLS, clarify **whether the service trusts the sidecar's authentication verdict**, over which channel that verdict is passed, and whether any path bypasses the sidecar. Headers written by a sidecar are trustworthy only when all untrusted ingress paths are blocked or sanitized.

## 6. Forwarded Headers and Identity Headers: Trust by Source, Not by Name

These headers frequently appear in proxy environments:

| Header | Typical meaning | Default trustworthiness |
| --- | --- | --- |
| `Forwarded` | `for`, `by`, `host`, `proto` metadata | Untrusted when arriving directly from client |
| `X-Forwarded-For` | Hop/client IP chain | Never use as authentication proof |
| `X-Forwarded-Proto` | Scheme observed by proxy | Trust only after proxy authentication and sanitization |
| `X-Forwarded-Host` | External host | Use only per trust configuration |
| `X-Original-URI`, `X-Rewrite-URL` | Pre-rewrite URI | Spoofable; do not trust unless securely generated by gateway |
| `X-Authenticated-Client` | Gateway-asserted identity | **Untrusted** if merely a plaintext header |
| `X-Authenticated-Tenant` | Gateway-asserted tenant | Requires verified/authorized proof |
| `X-Gateway-Assertion` | Internal assertion | Must verify signature, issuer, audience, expiry, request binding |

**Header names do not create authority.** Clients can inject headers labeled "internal," "trusted," "authenticated," or "original." The gateway must **strip all client-supplied headers usable for identity spoofing** before setting fresh values.

Ingress rules:

~~~text
1. Treat incoming client requests as untrusted data.
2. Reject ambiguous/duplicate headers per HMAC contract.
3. Strip untrusted Forwarded/X-Forwarded-* per trust policy.
4. Strip inbound X-Authenticated-*, X-Internal-*, X-Gateway-Assertion.
5. Verify HMAC over canonical bytes per contract.
6. Only after VERIFY PASS, create internal request context/assertion.
7. Forward over mTLS or authenticated channel to authorized backend.
~~~

These steps are **policy pseudocode**, not configuration syntax for a specific gateway. Depending on the product, gateways may enumerate exact header names rather than wildcards; what matters is putting all security-relevant names under an **allowlist and spoofing tests**.

### Duplicate Headers and Normalization Differentials

When receiving two `X-Tenant-Id` headers, a proxy might combine them into `tenant-a,tenant-b`, while the backend takes the first or last value. HTTP/2 mandates lowercase header names, whereas HTTP/1.1 permits mixed casing; inconsistent parsing creates signature-confusion risks.

The signing contract must specify how **duplicate signed headers** are handled; for identifying headers like `X-Key-Id`, `X-Tenant-Id`, and `X-Signature`, the safest rule is **accepting exactly one canonical value**. Also guard against ambiguous `Content-Length`/`Transfer-Encoding` and request smuggling at the proxy so the two layers never disagree on request boundaries.

## 7. Client IP, Forwarded Chains, and X-Forwarded-For Are Not Credentials

Some systems use `X-Forwarded-For` to choose a tenant or grant permissions. That is a mistake.

Example:

~~~http
X-Forwarded-For: 203.0.113.123, 10.10.0.8
~~~

This chain can include client-supplied IPs prepended before the gateway, proxy addresses, or multiple hops. There is no universal rule allowing you to "take the leftmost IP" and treat it as an authenticated identity.

If you need the client IP for **rate limiting, auditing, or fraud detection**:

- Extract it only from forwarding mechanisms of **proxies/hops identified as trusted**;
- Configure the trusted proxy list using appropriate addresses/workload identities, hop counts, and sanitization;
- Prevent `ForwardedHeaderFilter` or forward-headers settings from turning a client-sent header into a trusted canonical host/scheme;
- Distinguish proxy-inferred client IPs from the **HMAC-authenticated principal**.

IP addresses do not replace key IDs, HMAC signatures, or authorization. With NATs and mobile networks, many clients share one IP; with SSRF or a compromised proxy, IP-based checks can easily be deceived.

## 8. Canonical Request Across Gateways: What Must Stay Intact?

Suppose a client signs:

~~~http
POST /public/v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-a
X-Key-Id: partner-a-k4
X-Tenant-Id: tenant-a
X-Timestamp: 2026-11-28T04:00:00Z
X-Nonce: 9b74b76a-ae6b-4514-a65f-1fd9cb174dcb
X-Signature: <base64-hmac-sha256>

{"paymentId":"pay-101","amount":250000}
~~~

An **illustrative contract** `HMAC-REQUEST-V1` uses UTF-8 lines:

~~~text
HMAC-REQUEST-V1
POST
/public/v1/payments?currency=VND
application/json
partner-a
partner-a-k4
tenant-a
2026-11-28T04:00:00Z
9b74b76a-ae6b-4514-a65f-1fd9cb174dcb
<sha256-hex-of-raw-body-bytes>
~~~

This illustrates structure only, **not** an actual signature vector. The digest must be the real SHA-256 of the body bytes; field order, `LF` delimiters, and trailing newline behavior must be specified precisely.

The gateway may rewrite the path:

~~~text
External target: /public/v1/payments?currency=VND
Internal target: /internal/payments?currency=VND
~~~

If the backend verifies HMAC itself using the internal target to build the signing string, the signature fails. Never "fix" this by trusting a client-supplied `X-Original-URI` header.

### Valid Ways to Handle This

**When gateway verifies before rewrite:** the gateway verifies the external target against the client HMAC, then mints an internal assertion bound to the internal request. The backend does not re-verify the client HMAC, but must verify the assertion and transport channel.

**When backend verifies:** the gateway must preserve sufficient external-target data under a trust contract; the backend obtains the external target from metadata **created exclusively by the gateway over an authenticated channel**, or the contract designates the request received by the backend as the canonical target. End-to-end testing is mandatory.

Transformations affecting signatures:

| Transformation | Safety condition |
| --- | --- |
| Rewrite path/context path | Verifier knows exact contract target |
| Reorder query string | Canonical query rules clearly defined; never depend on arbitrary proxy behavior |
| Percent-decode / normalize dot segments | Must not cause signature confusion or misrouting |
| Alter Host, scheme, port | If signed, preserve trusted original values or verify before rewrite |
| Translate HTTP/1.1 ↔ HTTP/2 | Consistent signed-header canonicalization; reject ambiguity |
| Decompress/compress body | Specify which bytes are signed; never transform after verification without re-binding |
| Edit JSON whitespace/field order | Body digest changes if raw bytes are signed |
| Add/remove Content-Type | If Content-Type is signed, never alter after verification |
| Duplicate headers | Reject or process under a single deterministic contract |

Never treat HMAC verification with a client secret at the gateway as an excuse to **neglect integrity for data forwarded to the backend**. The internal channel must be protected, and assertions must bind to the exact request processed by the backend.

## 9. Designing Internal Authentication Assertions

If choosing gateway HMAC verification, the backend can receive an assertion signed as JWS/JWT, or an **alternative authenticated internal protocol with replay protection**. Not every system must use JWT; the verification criteria are what matter.

Illustrative payload:

~~~json
{
  "iss": "trusted-api-gateway",
  "sub": "partner-a",
  "aud": "payment-service",
  "iat": 1795838400,
  "nbf": 1795838400,
  "exp": 1795838430,
  "jti": "gw-assertion-6ae3b7",
  "client_id": "partner-a",
  "credential_id": "partner-a-k4",
  "owner_tenant": "tenant-a",
  "target_tenant": "tenant-a",
  "original_method": "POST",
  "original_target": "/public/v1/payments?currency=VND",
  "internal_method": "POST",
  "internal_target": "/internal/payments?currency=VND",
  "body_sha256": "<sha256-hex>",
  "authentication_method": "HMAC-SHA256",
  "contract": "HMAC-REQUEST-V1"
}
~~~

**The Unix timestamps and IDs above illustrate structure only** and must not be used as valid assertions outside a properly signed and timed test vector. The listed fields are architectural suggestions, not mandatory standard claims of JWT or Spring Security.

### Mandatory Backend Checks

1. Assertion carries a **valid signature** or arrives over a channel with equivalent authentication semantics; trust only configured algorithms and keys, never arbitrary `alg` headers dictated by the token.
2. `iss` matches an **authorized gateway**; `aud` matches the exact consuming service/route.
3. `exp`, `nbf`, and `iat` are valid against the server clock within bounded skew; assertion has a short TTL.
4. `jti` is replay-protected if assertions can be captured and replayed in the threat model (or equivalent channel/request binding is enforced).
5. The sending peer is actually an **authorized gateway**, e.g., an allowlisted mTLS identity; possessing a bearer assertion alone does not prove the sending workload is a gateway.
6. Method and internal target are bound to the HTTP request **received by the backend**; external target and body digest match the gateway's verification decision.
7. Principal, tenant, and credential are taken from verified claims, **never** from raw request headers.
8. The service checks permissions against target tenant, action, and resource; an authentication assertion never turns into a wildcard admin role.
9. Gateway assertion signing/revocation keys are managed **separately** from client HMAC shared secrets.
10. Never log complete assertion tokens; they can contain identifiers and sensitive bearer proof.

If the gateway is permitted to modify the body after verifying HMAC, define **fresh integrity proof for the downstream body** (such as the body digest inside the assertion or an internal request signature). The backend computes the digest over received bytes and compares it against the verified claim. If an assertion contains only the principal without request binding, a stolen or swapped assertion can be reused against a different target.

## 10. Java 17 Example: Verifying Request Binding at the Backend

The snippet below illustrates **cross-checking already-authenticated claims** against the actual request in a Spring MVC application or internal service. It assumes **assertion signature, issuer, audience, key, expiration, mTLS peer, and replay checks have already completed**. Never construct `VerifiedGatewayAssertion` directly from client-sent JSON headers.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Objects;

record VerifiedGatewayAssertion(
    String issuer,
    String audience,
    String principalId,
    String ownerTenant,
    String targetTenant,
    String credentialId,
    String method,
    String internalTarget,
    String bodySha256
) {}

record InternalHttpRequest(
    String method,
    String canonicalInternalTarget,
    byte[] bodyBytes
) {}

final class GatewayRequestBinding {

    static void verify(
            VerifiedGatewayAssertion assertion,
            InternalHttpRequest request,
            String expectedIssuer,
            String expectedAudience) {

        if (!Objects.equals(assertion.issuer(), expectedIssuer)
                || !Objects.equals(assertion.audience(), expectedAudience)
                || !Objects.equals(assertion.method(), request.method())
                || !Objects.equals(
                    assertion.internalTarget(),
                    request.canonicalInternalTarget())) {
            throw new SecurityException("gateway_assertion_invalid");
        }

        String actualBodyHash = sha256Hex(request.bodyBytes());
        if (!MessageDigest.isEqual(
                assertion.bodySha256()
                    .getBytes(StandardCharsets.US_ASCII),
                actualBodyHash.getBytes(StandardCharsets.US_ASCII))) {
            throw new SecurityException("gateway_assertion_invalid");
        }

        if (assertion.principalId() == null
                || assertion.principalId().isBlank()
                || assertion.targetTenant() == null
                || assertion.targetTenant().isBlank()) {
            throw new SecurityException("gateway_assertion_invalid");
        }
    }

    private static String sha256Hex(byte[] input) {
        try {
            return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(input));
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                "SHA-256 unavailable", ex);
        }
    }
}
~~~

This is an **additional check after cryptographic verification**, not a standalone JWT/HMAC assertion verifier. A Java record with a public constructor is not inherently protected; the application must instantiate `VerifiedGatewayAssertion` exclusively inside a **controlled verifier component** after verifying the signature and all prior criteria.

In production, verification must operate on the **actual bytes** and canonical internal target per the approved contract; never allow callers to pick `canonicalInternalTarget` arbitrarily. If the backend handles streaming bodies, stage and verify before side effects equivalently—never let controllers write data before verifying the digest.

This example validates the body digest after assertion verification; it does not establish tenant permissions. Authorization must run separately afterward.

## 11. Spring Security: Do Not Promote Headers Into SecurityContext Prematurely

A common mistake:

~~~java
// WRONG: header source and assertion have not been verified.
String clientId = request.getHeader("X-Authenticated-Client");
Authentication auth =
    UsernamePasswordAuthenticationToken.authenticated(
        clientId, null, List.of());
SecurityContextHolder.getContext().setAuthentication(auth);
~~~

If a client can reach the backend directly or trick the gateway into forwarding a forged header, this code manufactures a trusted principal from untrusted input.

In Servlet-based Spring Security 6, use a dedicated `AuthenticationProvider`/service to verify **gateway identity and assertion**. An adapter/filter builds only an *unauthenticated* token, passes it to `AuthenticationManager`, and stores only the verified result in `SecurityContext`. In WebFlux, use `ReactiveAuthenticationManager`, `SecurityWebFilterChain`, and the Reactor Context rather than Servlet thread-locals.

Example conditions for the filter or provider:

~~~text
if request bypasses approved gateway:
    reject
if mTLS peer identity not authorized for this backend:
    reject
if internal assertion is missing/duplicated/malformed:
    reject
if assertion signature, issuer, audience, time or replay invalid:
    reject
if method, route or body binding mismatches:
    reject
authentication = trusted principal from validated assertion
continue to tenant/resource authorization
~~~

Never assign `ROLE_ADMIN` or `ROLE_SUPERUSER` to every principal arriving from the gateway. Authorities must come from controlled server-side policy. If the backend accepts roles/scopes inside the assertion, verify the gateway is authorized to assert **those specific scopes/roles**, not just that the token signature is valid.

### Should Internal Hops Use a Separate Filter Chain?

You can isolate `/internal/**` into a chain requiring gateway identity/assertions, while `/public/**` verifies HMAC directly or rejects. However, `SecurityFilterChain` matchers and ordering must be tested; a broader matcher must never precede the internal chain and allow authentication bypass.

A publicly exposed health check does not imply all of `/internal/**` is open. Direct invocation paths via jobs, debug routes, actuator, sidecars, or test harnesses must be enumerated individually in the threat model.

## 12. Rules the Gateway Enforces Before Issuing an Assertion

A control algorithm can be written as:

~~~text
RECEIVE request
  |
  +-- validate transport, route, body size, header shape
  |
  +-- strip untrusted identity/forwarded/assertion headers
  |
  +-- find credential by exact keyId; verify client/key/tenant state
  |
  +-- canonicalize original request under HMAC-REQUEST-V1
  |
  +-- verify HMAC using exact key secret
  |
  +-- check server timestamp window
  |
  +-- atomic register nonce in shared replay store
  |
  +-- determine authenticated client + owner tenant
  |
  +-- bind requested target tenant to signed request
  |
  +-- construct trusted internal route and digest of forwarded body
  |
  +-- mint short-lived assertion with issuer, aud, method,
  |   internal target, body hash, identity, jti, time
  |
  +-- connect to authorized backend over mTLS
  |
  +-- send body and assertion; backend revalidates claims + rights
~~~

Ordering may be tuned to drop invalid requests early, yet **no path may return success before every required security condition passes**. In particular, never "provisionally accept" requests when the registry, secret manager, or replay store is unavailable.

If the gateway records the nonce and the backend errors before processing business logic, a client retry with the **exact same HMAC/timestamp/nonce** will be flagged as a replay. Design dedicated **idempotency** and retry policies; never disable replay protection to work around network errors. Payment-creation requests require an idempotency key and explicit transaction semantics.

## 13. Anti-Replay Across Both Boundaries

At least two layers require replay evaluation:

**Client → gateway layer:** HMAC signatures can be replayed within the timestamp window unless nonces are recorded. Use an atomic replay store, e.g., keyed by `(credentialId, nonce)`, with TTL covering the entire permissible timestamp window. The store must be shared across all gateways/regions accepting that credential, or partitioned under strict rules so the same signature cannot be replayed across regions.

**Gateway → backend layer:** a bearer-style assertion can be captured from logs or a compromised workload. Signature and `exp` alone do not prevent replay within the TTL. Per the threat model, enforce `jti` replay protection, bind tokens to the mTLS peer/channel, method/target/body digest, and audience, or apply equivalent controls.

| Scenario | Control |
| --- | --- |
| HMAC request replayed to another gateway | Shared nonce store + atomic check |
| Assertion header copied onto a different request | Method/target/body binding and audience |
| Assertion sent to a different service | `aud` and gateway route permissions |
| Old assertion after internal key rotation | Check key version, trusted signing keys, expiry |
| Assertion sent by non-gateway workload | mTLS identity/service authorization |
| Assertion missing `jti` when replay protection is required | Reject |
| Replay store unreadable/unwritable | Fail closed per guaranteed assurance level |

The two replay layers have **distinct namespaces and targets**. Never reuse the client HMAC nonce in place of the internal assertion's `jti` unless the protocol explicitly defines their linkage and uniqueness; each layer must guard its own trust boundary.

## 14. Key Rotation: Client Secrets Differ From Gateway Keys

A system has **at least two key lifecycles**:

| Key category | Owner | Purpose | Rotation |
| --- | --- | --- | --- |
| Client HMAC shared secret | Client and verifier/gateway | Authenticate client requests | Key ID/version, ACTIVE/REVOKED, validity window, controlled overlap |
| Gateway assertion signing key | Gateway/identity platform | Attest internal assertions | `kid`, trust store/JWKS or equivalent distribution, rollover/revocation |
| mTLS certificate/private key | Gateway/workload identity | Authenticate peer/channel | Certificate lifecycle, CA/trust roots, CRL/OCSP or short lifetimes |
| Service authorization policy key/config | Policy platform | Scope authorities, tenant, service audience | Version/publish/invalidate, audit |

Never reuse a **client HMAC shared secret** to sign gateway assertions. Clients must never be able to mint internal tokens impersonating the gateway.

Once `partner-a-k3` is REVOKED, requests declaring K3 must be blocked even when the HMAC computed with K3 is valid. When gateway assertion signing keys rotate, the backend accepts only configured keys/issuers and does not retain old keys indefinitely. **Key overlap** during rotation needs explicit time bounds; `kid` does not by itself prove a key is trusted.

### State Caching

Gateways may cache credentials or client states to reduce latency. If a key is revoked at the source while the gateway caches ACTIVE for another 60 seconds, new requests remain accepted during that window. Asynchronous events and TTLs alone **do not prove immediate revocation**.

If the requirement is "every request arriving after a REVOKED commit is blocked," enforce sufficiently fresh reads, strong invalidation with revision verification, or fail closed when freshness cannot be proven. The same applies when revoking gateway assertion signing keys or mTLS identities: the backend must update trust configurations per its SLA.

## 15. Multi-Tenant: Gateway Trust Does Not Mean Permission Trust

Suppose the gateway verifies that `partner-a` owns HMAC key K4. The signed request specifies `X-Tenant-Id: tenant-b`. Even if the gateway emits an assertion carrying `target_tenant = tenant-b`, **the system must still check whether partner-a is authorized for tenant-b**; if not, the backend must deny per policy.

Distinguish these attributes:

- **Credential owner tenant:** the tenant that registered the key, determined by the trusted registry.
- **Requested target tenant:** a claim in the client request bound into the HMAC, carrying no authority of its own.
- **Effective tenant:** the tenant cleared by authorization, used by the backend for query/database scoping.
- **Resource owner tenant:** the actual tenant owning the record being read or written.

A proper query scopes by the policy-cleared effective tenant:

~~~sql
SELECT payment_id, tenant_id, amount
FROM payments
WHERE tenant_id = :effective_tenant
  AND payment_id = :payment_id;
~~~

If the service pulls `tenantId` straight from raw headers or JSON bodies to query the database, successful gateway HMAC authentication will not stop cross-tenant access. With delegated grants, authorization must check principal + target tenant + action + resource + grant validity. The gateway may provide coarse-grained claims, yet the service remains responsible for real data access control.

## 16. TLS, Certificates, and Approaches to Trusting the Gateway

### TLS From Client to Edge

TLS protects client → edge communication (confidentiality, integrity, and server authentication when properly configured). HMAC proves the caller holds the shared secret and binds the request; the two **complement** rather than replace each other. HMAC does not encrypt bodies, so HTTPS remains necessary.

### mTLS From Gateway to Backend

mTLS provides **mutual** authentication at the connection level. The backend must verify the gateway's specific identity, not merely "any certificate signed by some CA." If the CA issues certificates to multiple workloads, check SAN/SPIFFE ID or specific identity bindings and per-service policies.

Minimal privilege definition:

~~~text
allow:
  peer_identity: spiffe://example.internal/ns/edge/sa/api-gateway
  destination: payment-service
  methods: [POST, GET]
  paths: [/internal/payments, /internal/payments/*]
  require_assertion: true
deny:
  all_other_peer_identities: true
~~~

This is an **illustrative policy**, not ready-to-run YAML for Istio, Envoy, or Spring Security. Service-mesh providers use their own syntax; never copy the policy above and assume it is enforced.

### With mTLS Alone, Is a JWT Assertion Still Needed?

You can design a protocol **relying solely on mTLS plus tightly locked-down headers** if there is a single gateway class, mTLS identity is checked at the backend, bypass routes are blocked, no other party can emit those headers, and headers are regenerated under strict control. However:

- mTLS authenticates the **peer connection**, not the external client identity.
- Identity headers must tie back to the HMAC decision performed by the gateway.
- Across multiple hops, forwarding, or queues, signed assertions verify provenance, audience, and expiration more reliably than plaintext headers.
- Under a threat model with a compromised proxy/gateway, neither mTLS nor signed assertions created by that gateway suffice to stop impersonation; least privilege, key partitioning, and monitoring are required.

No single technology guarantees "gateway trust" across every architecture; what matters is that the **chain of evidence from client to service** remains unbroken.

## 17. Failure Modes: Gateway Untrusted or Unverifiable

Security components must enforce **fail-closed rules**. Examples:

| Failure | Safety rule |
| --- | --- |
| Missing required assertion | Reject; never trust client headers |
| Invalid assertion signature | Reject; never fall back to a "guest principal" |
| Unauthorized gateway certificate/identity | Reject immediately at the trust boundary |
| `aud` does not match service | Reject; never dynamically switch audience |
| `exp` expired or `nbf` in future beyond skew | Reject |
| Body hash differs from assertion | Reject; never let controller run |
| Invalid client HMAC signature | 401 or authentication error per contract |
| Client key REVOKED | Reject even if signature matches |
| Client nonce already used | Reject replay |
| Auth registry/vault/nonce store unavailable | Never accept requests lacking proof |
| Backend authorization service unreachable | Never default-allow; fail closed per policy |
| Gateway compromised | Revoke gateway identity/keys, isolate, investigate, and rotate |

**HTTP status** should reflect the failure category: 401 for client requests failing API authentication; 403 for valid principals lacking permission; 413 for oversized bodies; 503 for unavailable authn/authz dependencies per policy. When the service rejects an internal assertion, the backend can return 401/403 to the gateway connection, which maps safely to the public API. Never expose trust-store details, certificate SANs, or internal key versions to clients.

Regardless of status code, **never execute business logic** when required authentication/authorization evidence is missing.

## 18. Testing Gateway Trust End-to-End From Client to Backend

A test calling `Mac.doFinal(...)` and seeing a valid HMAC **does not** verify gateway trust. Combine unit, contract, integration, E2E, and fault-injection testing.

### Test Matrix

| ID | Case | Expectation |
| --- | --- | --- |
| GW-01 | Client A signs valid HMAC, status ACTIVE, trusted gateway | Passes gateway; backend confirms principal A |
| GW-02 | Client sends `X-Authenticated-Client: admin` | Gateway strips external value; backend never receives admin |
| GW-03 | Client sends forged `X-Gateway-Assertion` | Gateway strips it; backend ignores client assertion |
| GW-04 | Direct call to backend from Internet | No route or rejected |
| GW-05 | Internal non-gateway pod sends identity headers | Rejected by mTLS/policy |
| GW-06 | Valid gateway mTLS but invalid assertion signature | Rejected |
| GW-07 | Validly signed assertion with `aud` for another service | Rejected |
| GW-08 | Expired assertion or invalid `nbf` | Rejected |
| GW-09 | Body swapped after gateway verification | Backend detects digest mismatch |
| GW-10 | Internal method/route changed while keeping assertion | Backend detects binding mismatch |
| GW-11 | Assertion `jti` replayed | Rejected if policy mandates anti-replay |
| GW-12 | Same HMAC nonce sent to two gateways | Only first request accepted in shared nonce store |
| GW-13 | Client key K3 REVOKED while gateway holds stale ACTIVE cache | Blocked per freshness SLA; never claim instant revocation if TTL lags |
| GW-14 | Client key K4 ACTIVE, signature computed with K3 | No secret fallback; HMAC fails |
| GW-15 | Client A signs request targeting tenant B without grant | HMAC may pass; authorization must deny |
| GW-16 | Gateway rewrites `/public` → `/internal` | Canonical contract holds; assertion binds new target |
| GW-17 | Client spoofs `X-Original-URI` | Does not alter trusted canonical target |
| GW-18 | Two `X-Key-Id` / two `X-Tenant-Id` headers | Ambiguous request rejected |
| GW-19 | HTTP/2 → HTTP/1.1 with duplicated signed headers | No parse disagreement |
| GW-20 | Gzip body modified after verification | Mismatch detected or handled under explicit contract |
| GW-21 | Registry/secret manager/nonce store error | Fail closed; no business result returned |
| GW-22 | Gateway signing key rotates | Backend accepts valid keys in window, rejects revoked keys |
| GW-23 | Gateway A calls route allowed only for gateway B | Service rejects despite CA-trusted certificate |
| GW-24 | Backend receives gateway assertion but lacks resource permission | Authorization denies; no unauthorized data read |
| GW-25 | Same resource ID across two tenants | Query/backend uses only permitted effective tenant |
| GW-26 | Request body exceeds limit | 413 before unbounded buffering |
| GW-27 | Error response generated by gateway | No leaked secret/canonical bytes; consistent status and headers |
| GW-28 | Direct access via internal load balancer/sidecar/health route | Cannot bypass trust policy |
| GW-29 | Gateway misses revocation event while cache is stale | Revision check or fail closed honors commitment |
| GW-30 | Duplicate internal headers with mixed casing | No spoofed header slips past |

For network-control tests, check more than `403`: confirm **the backend produces zero side effects** and leaks no other tenant's data. For assertion tests, alter one claim at a time and re-sign with an **appropriately scoped test key**, or generate invalid-signature tokens to separate cryptographic errors from policy errors.

### Backend Technical Test for Request Binding

JUnit 5 skeleton example:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;

class GatewayRequestBindingTest {

    @Test
    void rejectsTamperedMethodEvenWithClaimsPreviouslyVerified() {
        byte[] body = "{\"amount\":100}".getBytes(StandardCharsets.UTF_8);

        // Fixtures must be built only by the trusted assertion verifier
        // in real apps; constructor here is illustrative for testing.
        VerifiedGatewayAssertion proof = new VerifiedGatewayAssertion(
            "trusted-api-gateway",
            "payment-service",
            "partner-a",
            "tenant-a",
            "tenant-a",
            "partner-a-k4",
            "POST",
            "/internal/payments",
            "sample-digest-to-replace-with-real-sha256"
        );

        InternalHttpRequest request = new InternalHttpRequest(
            "DELETE",
            "/internal/payments",
            body
        );

        assertThrows(SecurityException.class,
            () -> GatewayRequestBinding.verify(
                proof, request, "trusted-api-gateway",
                "payment-service"));
    }
}
~~~

This is a **skeleton test illustrating method binding**: the digest in the fixture is intentionally a placeholder, as the assertion is rejected for method mismatch before inspecting the digest. To test body binding independently, supply the real digest of the original body, keep method/target identical, change only the body, and assert rejection. Separate tests must verify assertion signature, issuer, audience, timestamps, and replay on **real tokens** rather than mocking `VerifiedGatewayAssertion`.

### E2E Through a Real Proxy

The most important test suite sends external calls through the **exact CDN/ingress/gateway and backend routing** used in production. Capture:

- External method/target/headers/body bytes used for signing;
- Where the gateway verifies HMAC relative to rewrites;
- Peer identity between gateway and service;
- Internal method/target/body actually received by the backend;
- Verified assertion claims;
- Principal, owner tenant, effective tenant, and authorization outcome;
- Before/after test state and public error codes.

Never collect shared secrets or raw production bodies in E2E logs; use sanitized test fixtures and correlation IDs.

## 19. Observability, Incident Response, and Operational Accountability

A gateway-trusting system must be able to answer:

- Which request passed HMAC at which gateway, under which credential version?
- Which gateway identity minted the internal assertion, and for which audience?
- Did the backend verify the body digest, target, and authorization?
- When was a client key or gateway signing key revoked, and which nodes still hold stale caches?
- Were direct calls or rogue workloads attempting to send `X-Authenticated-*` headers?
- Are spikes occurring in `SIGNATURE_MISMATCH`, `REPLAY_DETECTED`, `ASSERTION_AUDIENCE_MISMATCH`, or `BODY_DIGEST_MISMATCH`?

Separate telemetry per hop:

| Telemetry | Purpose |
| --- | --- |
| Gateway HMAC success/failure by route/region | Detects client signature bugs, key rotation issues, or gateway drift |
| Backend assertion verify failure | Detects forged/replayed/misused internal tokens |
| Unauthorized mTLS identity | Alerts on bypass or misconfigured service routing |
| Canonical path/body binding mismatch | Detects proxy rewrites or request tampering |
| Key/client disabled and revocation lag | Evaluates revocation effectiveness |
| 401/403/413/503 by layer | Separates authentication, authorization, resource limits, and dependencies |
| Replay rejections by credential/gateway | Detects replay attacks or non-fresh retries |
| Tenant access denied / IDOR attempts | Detects cross-tenant unauthorized access attempts |

Never log shared secrets, full HMAC signatures, gateway assertion bearer tokens, sensitive raw bodies, or canonical requests containing personal data. Key/tenant IDs may be sensitive, so mask or restrict log access; avoid turning high-cardinality IDs into common metric labels.

If a gateway is compromised, minimum response steps include isolating the workload, revoking mTLS and gateway assertion signing keys, assessing potentially minted assertions, rotating affected keys, auditing logs, and identifying impacted tenants/resources. Rotating client HMAC keys alone is **insufficient** if an attacker holds the ability to mint gateway assertions.

## 20. Trust Boundary Analysis Exercise

A company operates:

~~~text
Client --HTTPS--> CDN --> API Gateway --> Spring Boot Payment Service
~~~

The gateway verifies HMAC and sends:

~~~http
X-Authenticated-Client: partner-a
X-Authenticated-Tenant: tenant-a
X-Gateway-Verified: true
~~~

The backend checks only `X-Gateway-Verified=true` and leaves all endpoints open. The internal network allows multiple pods to call Payment Service directly. When the CDN rewrites `/public/v1/payments` to `/internal/payments`, developers read `X-Original-URI` from the client request to "fix signature errors." Nonces are stored in each gateway's RAM; key K3 was revoked in the registry, yet one region caches ACTIVE for one minute.

Answer:

1. How many trust boundaries are being assumed rather than verified?
2. Why does `X-Gateway-Verified=true` not prove the request came from the gateway?
3. If mTLS is added, what else must the backend check beyond the certificate trust root?
4. How should the canonical request be preserved when the CDN/gateway rewrites paths?
5. Should client-supplied `X-Original-URI` be used for canonical HMAC?
6. Does a valid signature for tenant A mean the partner may read tenant B's data?
7. Why do per-gateway in-memory nonce stores fail to prevent cross-region replays?
8. Key K3 is REVOKED while a cache is stale: what measures satisfy revocation commitments?
9. If the gateway verifies HMAC itself, how can method, target, and body be bound at the backend?
10. What must the minimum test suite prove before production deployment?

**Guidance:** gateway trust must rely on peer identity/network boundaries, assertions verified for issuer–audience–time–signature, and request binding—never self-declared headers. Canonicalization must follow a trust contract without client-controlled original URIs. Replay stores must be cluster-wide atomic. Key revocation requires bounded freshness or fail-closed enforcement. Authorization must validate tenant/action/resource independently. E2E tests must prove responses, security context, and zero cross-tenant side effects.

## 21. Pre-Production Gateway Trust Checklist

- Chosen **one unambiguous HMAC verification model**: backend verifies directly or gateway verifies + trusted assertion; no ambiguous routes.
- Trust boundaries from Internet to edge, gateway to backend, and backend to downstream services are documented and tested.
- Backend exposes no ingress/direct routes to unauthorized callers; network policies, mTLS, and service authorization are active.
- Gateway strips client-declared identity/forwarded/assertion headers before writing internal metadata.
- Duplicate signed headers, HTTP version translations, path/query ambiguity, and request smuggling are handled per contract.
- Canonical request specifies method, external/internal target, signed headers, and body bytes; proxy rewrites are E2E tested.
- Credential lookup uses exact key ID/version without fallback secrets; freshness of key/client/tenant state is controlled.
- Timestamp/nonce enforce anti-replay using a shared atomic store across all verifiers eligible for that credential.
- Gateway assertions, if used, carry issuer, audience, expiration, ID/replay protection, and method/target/body binding.
- Backend verifies cryptographic assertions and mTLS peers before creating a trusted principal; never trusts plain `X-Authenticated-*`.
- Gateway identity and assertion signing keys are least-privileged and rotated/revoked **separately** from client HMAC secrets.
- Authorization by principal/target tenant/action/resource still runs after authentication; database queries scope by effective tenant.
- Error handling fails closed when registry/vault/replay store or proof is missing; errors never become bypass paths.
- Unit, contract, integration, and E2E tests cover forged headers, direct backend calls, wrong audience, replays, route/body tampering, key revocation, and multi-tenancy.
- Observability covers every trust boundary; logs and metrics remain safe without HMAC secrets, bearer assertion tokens, or sensitive raw payloads.
- Incident playbooks cover gateway compromise, key revocation, stale caches, and certificate compromise.

**Gateway trust is not attaching an "authenticated" header.** It is an end-to-end chain verifying request origin, gateway identity, integrity of signed fields, and enforcement of backend permissions. In HMAC request authentication, a gateway is trustworthy only when every crossing of that boundary is verified, unforgeable by clients, capable of enforcing anti-replay and revocation, and strictly separates authentication from authorization.
