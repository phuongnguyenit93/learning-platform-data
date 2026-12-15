# Hop-by-Hop Headers in Gateways/Proxies and Their Impact on HMAC Authentication

## 1. Lesson Context and Objectives

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, a client sends an HTTP request signed using **HMAC** with a shared secret. The server verifies the signature against a **canonical request** defined by the signing contract, which may include the HTTP method, URI, selected headers, and a hash of the body. The server must also prevent replays via timestamp/nonce, manage key lifecycles, and grant access only after knowing the exact authenticated client identity.

Requests rarely reach the application directly: they may traverse a CDN, load balancer, API gateway, and reverse proxy before arriving at Spring MVC or Spring WebFlux. Each intermediary may terminate the current HTTP connection and establish **a new HTTP connection** to the next hop. At this boundary, certain HTTP headers apply only to the local connection and **are not forwarded verbatim**. These are known as **hop-by-hop headers**.

This topic in the **Gateways and Proxies** chapter covers **Hop-by-Hop Headers**: what they are, why they affect HMAC canonical requests, how to place trust boundaries when gateways authenticate or forward requests, and how to test a real proxy chain.

After this lesson, learners will be able to:

- Distinguish hop-by-hop headers from end-to-end headers and explain the `Connection` rule in HTTP/1.1.
- Recognize changes when a gateway translates from HTTP/1.1 to HTTP/2 or HTTP/3.
- Select stable fields for HMAC signing, avoiding dependence on framing or headers stripped/added by proxies.
- Safely handle cases where `Connection` requests stripping headers carrying authentication proof.
- Design tests verifying signatures, anti-replay, and authorization through a gateway rather than testing only the controller.

## 2. An HTTP Request May Traverse Multiple Hops

Suppose the path is:

```mermaid
flowchart LR
    C["Client<br/>HTTPS / HTTP/2"]
    G["API Gateway<br/>TLS termination"]
    P["Reverse Proxy<br/>HTTP/1.1"]
    A["Spring API<br/>HMAC verifier"]
    C -->|"Hop 1: connection A"| G
    G -->|"Hop 2: connection B"| P
    P -->|"Hop 3: connection C"| A
```

Each arrow is a distinct connection that may use a different protocol or transport properties. The gateway can manage keep-alive on the client side differently from keep-alive toward the backend; a proxy may transfer the body as chunked on one hop while using `Content-Length` on the next.

**Hop-by-hop headers** control or describe a specific connection/hop. **End-to-end headers** carry message information intended for the ultimate sender and recipient, and are generally forwarded across proxies unless the system has an explicit transformation contract.

| Example | Scope of meaning | Consequence for HMAC |
| --- | --- | --- |
| `Connection: close` | Current HTTP/1.1 connection | Do not include in signatures spanning gateways |
| `Transfer-Encoding: chunked` | HTTP/1.1 transfer framing mechanism | Do not sign literal transfer framing values |
| `Content-Type: application/json` | Representation type of the message | May be signed if the contract ensures stability |
| `X-Key-Id`, `X-Timestamp`, `X-Nonce` | Application headers used for authentication | Must be protected by the signature and properly forwarded |
| `X-Signature` | Client-generated HMAC proof | Must reach the verifier intact; never implicitly trusted |
| Hash of raw body | Integrity of signed content | Must match exact bytes verified/processed by the backend |

**Do not equate "not forwarded by proxies" with "security-irrelevant."** Hop-by-hop information affects parsing, framing, routing, and whether application headers actually reach the verifier.

## 3. The `Connection` Rule in HTTP/1.1

In HTTP/1.1, `Connection` can list **connection options**. An intermediary forwarding a message must process the listed options: remove headers that `Connection` designates as specific to the current hop, and refrain from forwarding the `Connection` header itself to the next hop.

Example request entering the gateway:

```http
GET /integrations/orders/O-17 HTTP/1.1
Host: api.example.test
Connection: keep-alive, X-Hop-Debug
X-Hop-Debug: local-trace-123
X-Key-Id: reporting-v1
X-Timestamp: 2026-11-28T03:15:00Z
X-Nonce: n-001
X-Signature: <base64-hmac>
```

Because `X-Hop-Debug` is listed in `Connection`, it must not be forwarded as an end-to-end header. The proxy also does not forward `Connection: keep-alive, X-Hop-Debug` verbatim; it establishes a **new** connection policy with its backend.

If the backend receives a new HTTP/1.1 message, it may look like:

```http
GET /integrations/orders/O-17 HTTP/1.1
Host: order.internal
X-Key-Id: reporting-v1
X-Timestamp: 2026-11-28T03:15:00Z
X-Nonce: n-001
X-Signature: <base64-hmac>
```

This is illustrative: a real proxy may add headers, change `Host`, rewrite paths, and choose framing per configuration. Dropping `X-Hop-Debug` itself is compliant; however, if the client had signed `Connection` or `X-Hop-Debug`, backend signature verification would likely fail.

Processing rules must cover **all values** of `Connection` in the message, not just the first token. HTTP header name matching is **case-insensitive**. Proxies must process valid tokens and strip designated fields before forwarding; never rely on the exact same literal string surviving across all hops.

### 3.1. Direct Security Impact: Naming Signature Headers in `Connection`

A client might send:

```http
POST /integrations/orders HTTP/1.1
Host: api.example.test
Connection: X-Signature
X-Signature: <base64-hmac>
X-Key-Id: fulfillment-v1
X-Timestamp: 2026-11-28T03:15:00Z
X-Nonce: n-002
Content-Type: application/json
Content-Length: 18

{"orderId":"O-17"}
```

On the next hop, a compliant proxy processing `Connection` will **strip `X-Signature`**. The backend will receive incomplete authentication proof. For an **HMAC-mandatory** API, the backend must **reject with `401 Unauthorized`**, never falling back to anonymous processing or bypassing signature verification.

Likewise, if `Connection` names `X-Key-Id`, `X-Timestamp`, or `X-Nonce`, the request must fail at the verifier due to missing required fields. Relying only on `Connection` checks at the backend is insufficient because the gateway may already have removed both `Connection` and the named header; enforce **gateway rules** for security-critical headers whenever you control the gateway.

## 4. Common Headers and Their Stability Across Proxies

| Header | Meaning | Handling for HMAC signatures |
| --- | --- | --- |
| `Connection` | Lists HTTP/1.1 connection options, including headers scoped to the current hop | Do not include in end-to-end canonical requests |
| `Keep-Alive` | Legacy HTTP/1.x connection keep-alive parameters | Do not sign |
| `Proxy-Connection` | Non-standard variant historically used with proxies | Do not trust or sign; filter at boundary |
| `Transfer-Encoding` | HTTP/1.1 transfer coding/framing, e.g., `chunked` | Do not sign as an end-to-end header |
| `TE` | Willingness to accept transfer codings/trailers on the connection; HTTP/2/3 permit only limited `trailers` exception | Do not pick as an application signed header |
| `Upgrade` | Request to switch protocols on the current connection | Do not sign across proxies |
| `Trailer` | Declares fields that may appear in the trailer section | Do not treat as stable application data to sign without a dedicated trailer contract |
| `Proxy-Authorization` | Credentials sent to a proxy, typically not meant for the origin server | Never use as HMAC client identity; handle per proxy policy |
| `Proxy-Authenticate` | Challenge issued by a proxy | Never use for origin permissions or authentication |
| `Content-Length` | Content/message framing length; can change across framing or protocol shifts | Avoid signing the literal text header; use a digest of protected content bytes |
| `Content-Encoding` | Representation encoding such as `gzip`, distinct from `Transfer-Encoding` | If signed, specify pre- vs. post-decompression bytes |
| `Content-Type` | Media type of the payload | May be signed if client and verifier agree on canonicalization |
| `Host` / `:authority` | Authority of the request-target; proxies may rewrite it | Contract must specify external vs. internal authority |
| `X-Key-Id`, `X-Timestamp`, `X-Nonce` | Application HMAC protocol fields | Should be mandatory, preserve semantics, and fall within signing scope |
| `X-Signature` | Client-generated signature | Proof to be verified; never implicitly grants access |

This list mixes **connection-control headers** with **framing/proxy-related headers** relevant to designing signing policies. Not every entry has identical normative status as "hop-by-hop" in every HTTP version: for instance, `Trailer` describes trailer-section fields, and `Proxy-Authorization` follows proxy-chain rules. The practical conclusion is **not to base HMAC proof on hop- or framing-dependent fields** when a signing protocol targets an origin across intermediaries.

Do not confuse `Content-Encoding: gzip` (part of the representation) with `Transfer-Encoding: chunked` (transport framing). Both can alter how bytes are read if a proxy transforms payloads; the contract must identify which byte stream is signed.

## 5. Translating HTTP/1.1 to HTTP/2 or HTTP/3

HTTP/2 and HTTP/3 forbid HTTP/1.1 connection-specific header mechanisms. Fields such as `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, and `Upgrade` must not appear as ordinary headers in HTTP/2/3 messages; `TE` has a narrow protocol exception only for the value `trailers`.

Example:

```text
Client --HTTP/1.1--> Gateway --HTTP/2--> Backend
      Connection: keep-alive             (no Connection)
      Transfer-Encoding: chunked         (DATA frames)
      Host: api.example.test             :authority (per routing)
      Body data = {"a":1}                Body data = {"a":1}
```

When payload content is **unmodified**, an HMAC signing the digest of **agreed raw content bytes** can still verify correctly whether transported via chunked encoding or HTTP/2 DATA frames. Conversely, signing literal `Transfer-Encoding: chunked` guarantees breakage when the gateway upgrades to HTTP/2.

A gateway translating HTTP/1.1 to HTTP/2/3 must drop connection-specific fields per target protocol rules; never emit HTTP/2 requests with leftover `Connection` headers. Tests must also confirm the gateway neither forwards forbidden fields nor merges/splits headers in a way that alters **signed application fields**.

The HMAC contract must make clear that signatures cover **HTTP request semantics** (method, defined request-target, stable signed headers, content digest) rather than raw wire bytes of a single network framing. It must also define casing, whitespace, URI encoding, and query ordering so both ends produce identical canonical bytes.

## 6. Choosing Signed Headers When an API Sits Behind a Gateway

A simple HMAC contract—serving purely as an **application example**—might specify a six-line LF-delimited UTF-8 canonical request with no trailing newline:

```text
UPPERCASE_HTTP_METHOD
EXTERNAL_REQUEST_TARGET
KEY_ID
TIMESTAMP
NONCE
LOWERCASE_HEX_SHA256_OF_CANONICAL_BODY_BYTES
```

Example:

```text
POST
/public-api/orders?source=partner
key-2026-11
2026-11-28T03:15:00Z
n-1024
7d80b6a6a8f73d80a7d1885b3cfed04d011be252c4a54f5606ba9ff3bbdeead7
```

The digest line above illustrates format only; implementations must compute the real SHA-256 over contract-defined bytes and verify against confirmed test vectors. The signature is then computed as:

```text
signature = Base64(
    HMAC-SHA-256(shared_secret, UTF8(canonical_request))
)
```

This contract omits `Connection`, `Transfer-Encoding`, `Keep-Alive`, and `Content-Length`. Those are hop/framing-dependent or subject to intermediary modification. Timestamp, nonce, and key ID are included in the signed string so they cannot be tampered with independently of the MAC.

If business logic needs to protect `Content-Type`, tenant routing, a custom application header, or authority, add **only fields with stable semantics and canonicalization**. Specify completely:

1. **Header names** canonicalized to lowercase; fixed field order; exact delimiters and spacing.
2. **Header values** following mutually agreed normalization rules; clear rules for duplicate-named values or rejection of ambiguous requests.
3. **Raw path/query** captured at a defined trust boundary; exact handling of percent-encoding, `+`, duplicate query keys, and trailing `/`.
4. **Body bytes** defined as pre- or post-decompression/transformation payload, and whether trailers or multipart are signed.
5. **Key ID/timestamp/nonce** covered by the signature and preserved by proxies; clients must not choose a weaker subset of signed headers.
6. If `Host`/authority or forwarded headers are signed, trust only values **set by a trusted gateway** and defined in the contract.

**Never let the client arbitrarily decide which headers suffice for authentication.** If the API uses `X-Signed-Headers`, the verifier must enforce a server-side allowlist/mandatory set; never allow a client to omit `X-Timestamp`, `X-Nonce`, or the body digest for "convenience."

## 7. Verification Placement Changes Trust Requirements

There are two common deployment models.

### 7.1. Verifying Directly at the Gateway

```mermaid
flowchart LR
    C["Client signs request"] --> G["Gateway verifies HMAC\n+ nonce + key lifecycle"]
    G -->|"Verified identity\non trusted internal channel"| A["Backend checks authorities\n+ tenant/ownership"]
```

The gateway sees the external request-target before rewriting and evaluates the signature against the agreed canonical representation. After verification, it passes `clientId`, `tenantId`, and authentication outcome to the backend **only through a protected mechanism**: mTLS between hops, a signed internal assertion, or equivalent identity integration; the backend must authenticate the gateway rather than trusting arbitrary Internet-supplied headers.

For example, if using an internal `X-Verified-Client` header, the gateway must **strip any client-supplied value**, then generate a fresh value after authentication. The backend must accept that header exclusively from the trusted channel/gateway or verify internal cryptographic proof; otherwise, clients can self-assert identities.

The backend must still check **authorization** and tenant/ownership per policy. HMAC authentication at the gateway does not grant `ROLE_ADMIN` or access to all data. Explicitly assign responsibility for replay protection and key revocation.

### 7.2. Verifying at the Backend After Traversing the Gateway

```mermaid
flowchart LR
    C["Client signs external request-target"] --> G["Gateway filters hop headers\n+ rewrites path/host"]
    G --> B["Backend builds canonical request\nand verifies HMAC"]
```

This is common in Spring MVC or WebFlux applications using a custom authentication filter. It requires resolving **canonical request mismatches** when the gateway changes `/public-api/orders` to `/integrations/orders` or alters `Host`.

The contract must choose one clear direction:

- Sign the request-target **actually received by the backend**, only when the client can know it and the gateway commits to preserving those semantics.
- Sign the **external** request-target, with the gateway forwarding the captured value through a trusted mechanism so the backend reconstructs the canonical request; never trust client-supplied `X-Original-URI` or `X-Forwarded-*`.
- Move signature verification to the gateway **before** rewriting, then forward the verified internal identity over a trusted channel.

Never try multiple canonical variants and accept whichever matches without an explicit contract; doing so widens the accepted request surface and complicates auditing. If the contract requires data lost during rewriting, fail closed rather than dropping that field from the signature.

## 8. Controlling Headers Named in `Connection`

Consider a request containing:

```http
Connection: X-Timestamp, X-Signature
X-Timestamp: 2026-11-28T03:15:00Z
X-Signature: <signature>
```

Once the gateway strips fields named in `Connection`, the backend may observe only `X-Key-Id` and `X-Nonce`. A secure verifier must check that **all required fields are present** and reject the request; it must never proceed with a default timestamp or empty signature.

To reduce trust-boundary ambiguity, organization-controlled gateways should enforce policies to:

- Reject or strictly sanitize HTTP/1.1 requests whose `Connection` header names end-to-end security headers such as `Authorization`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature`, or tenant routing headers.
- Strip `Connection` itself and any headers named by connection options before forwarding; never forward forbidden values into HTTP/2/3.
- Reject invalid header names, duplicate/ambiguous values, or malformed `Connection` syntax; never guess and continue.
- Block requests missing any security-critical field after normalization. Never treat "the gateway stripped the header" as a reason to bypass authentication.

**Do not enforce this only at the backend:** once the proxy processes the request, the backend typically no longer sees the original `Connection` header to know which fields were named. Input-control rules must sit at the **first HTTP/1.1 hop you control**; the backend verifier still validates completeness of credentials on the final request.

### 8.1. Java Example for Controlling Signed Headers

Suppose policy mandates a fixed set of HMAC headers. The Java snippet below illustrates rejecting a signer's attempt to put transport headers in the signed-header list; this is **application-contract validation**, not a replacement for an HTTP parser or gateway security policy.

```java
import java.util.Locale;
import java.util.Set;

public final class HmacSignedHeaderPolicy {
    private static final Set<String> REQUIRED = Set.of(
            "x-key-id", "x-timestamp", "x-nonce", "content-type");

    private static final Set<String> UNSUITABLE_FOR_END_TO_END_SIGNING = Set.of(
            "connection",
            "keep-alive",
            "proxy-connection",
            "te",
            "transfer-encoding",
            "upgrade",
            "trailer",
            "proxy-authorization",
            "proxy-authenticate",
            "content-length");

    private HmacSignedHeaderPolicy() {}

    public static void validate(Set<String> configuredSignedHeaders) {
        Set<String> normalized = configuredSignedHeaders.stream()
                .map(name -> name.toLowerCase(Locale.ROOT))
                .collect(java.util.stream.Collectors.toUnmodifiableSet());

        for (String header : normalized) {
            if (UNSUITABLE_FOR_END_TO_END_SIGNING.contains(header)) {
                throw new IllegalArgumentException(
                        "Unsupported signed header: " + header);
            }
        }
        if (!normalized.equals(REQUIRED)) {
            throw new IllegalArgumentException(
                    "Invalid signed headers contract");
        }
    }
}
```

In this example, `Content-Type` is required in the signature because the API uses a JSON body; the `REQUIRED` set can vary by endpoint or contract version, as **determined by the server**. When receiving a header list from a client, also check for missing values, duplicates, invalid names, and compliance with the configured contract. The `Set` here validates configuration and is insufficient on its own to parse and validate raw HTTP headers.

Marking `Trailer` and proxy headers as "unsuitable for end-to-end signing" is a **safety policy of this HMAC example**, not a claim that all of them are protocol-forbidden across every HTTP version. Designs that genuinely sign trailers require a dedicated contract covering trailer framing, receipt timing, and integrity verification.

## 9. Distinguishing Message Integrity From Transfer Framing

Suppose a client sends a `POST` with JSON:

```json
{"orderId":"O-17","amount":125000}
```

On an HTTP/1.1 hop, a proxy may use:

```http
Transfer-Encoding: chunked

22
{"orderId":"O-17","amount":125000}
0
```

The chunked snippet above illustrates one chunk containing 34 ASCII bytes (`22` in hexadecimal). In HTTP/2, the same content bytes travel in DATA frames with no `Transfer-Encoding: chunked`. If HMAC signs the raw **content bytes after decoding transfer framing**, the signature can remain valid as long as the representation is unchanged.

If a reverse proxy **decompresses** `Content-Encoding: gzip`, normalizes JSON, or changes body encoding, the digest will change. You must decide which side verifies the signature over pre-transform bytes or design a strictly specified normalized signing contract; never silently accept a mismatched body hash.

Never sign raw chunk sizes or transfer-framing boundaries as application content. Nor should you use `Content-Length` as integrity proof instead of a digest: identical length does not prove identical bytes.

### 9.1. Request Smuggling and Framing Differentials

A multi-proxy system can fail when hops interpret framing fields such as `Content-Length` and `Transfer-Encoding` differently, particularly across HTTP/1.1 ↔ HTTP/2 translations. This risk is tied to HTTP request smuggling/desynchronization.

System-level mitigations:

1. Use up-to-date HTTP parsers/gateways that normalize or reject invalid framing immediately at the edge.
2. Reject messages with conflicting or ambiguously interpretable `Content-Length`/`Transfer-Encoding` structures.
3. Ensure gateway and backend agree on message boundaries before computing body digests or making authorization decisions.
4. Test protocol translations and malformed framing over **real network paths**; never infer safety from a pure HMAC unit test.

HMAC cannot fix message-boundary desynchronization across proxies. Verifying a valid signature over **the message one component sees** is meaningful only when the entire pipeline agrees on which message is being processed.

## 10. Timestamp, Nonce, and Key Rotation Must Still Be Preserved

### 10.1. Stripped Headers Can Break Replay Protection

If `Connection` causes `X-Timestamp` or `X-Nonce` to disappear, the server lacks the data needed to check replays. **Never substitute missing values with current server time or a fresh nonce.** A secure verifier must fail closed before executing business logic.

Timestamp and nonce must be **included in the HMAC canonical request** so an attacker cannot modify them while keeping a valid signature. The server bounds clock skew and records nonces atomically with a TTL in a shared store when multiple instances exist.

### 10.2. Key Rotation Is Independent of Hop Transport

`X-Key-Id` enables the verifier to look up the right secret version. During rotation, multiple valid keys may be accepted per policy; upon revocation, old keys must be rejected once revocation takes effect, even when the MAC itself computes cleanly.

A gateway must never elevate privileges simply because a request uses a newer key. Keys must map to server-controlled client/tenant identities and authorities. If the gateway authenticates on the backend's behalf, forward a trusted result and maintain policy refresh/revocation; if the backend authenticates directly, ensure `X-Key-Id` cannot be stripped or altered in transit.

### 10.3. Authentication Is Not Authorization

After HMAC succeeds:

| Client | Server-policy authorities | Action | Expectation |
| --- | --- | --- | --- |
| `reporting-client` | `ORDER_READ` | GET order in same tenant | Allowed if resource exists |
| `reporting-client` | `ORDER_READ` | POST create order | `403 Forbidden` |
| `fulfillment-client` | `ORDER_READ`, `ORDER_CREATE` | POST in correct tenant | May pass authorization |
| Client with altered/missing `X-Signature` | No valid authentication | Any protected request | `401 Unauthorized` |
| Client with `ORDER_READ` fetching another tenant's order | `ORDER_READ` | GET across tenants | `403` or `404` per policy |

Never turn an invalid HMAC request into an "anonymous read-only principal" when the endpoint requires HMAC. In Spring MVC and WebFlux, the authorization layer must receive only authorities verified from server-side policy.

## 11. Testing Hop-by-Hop Headers Through Gateways/Proxies

### 11.1. What Can MockMvc / WebTestClient Verify?

`MockMvc` can verify that the Spring MVC/Security filter returns `401` when `X-Signature` is missing, or how the application handles a test-supplied `Connection` header. `WebTestClient` can exercise the WebFlux pipeline. Without a real proxy in front, however, they **do not prove** that the proxy strips headers or translates HTTP/1.1 to HTTP/2 properly.

Therefore, at least two test layers are needed:

- **Application integration tests:** send validly/invalidly signed requests, missing headers, duplicate nonces, expired keys, and missing authorities; assert `401/403` and zero side effects.
- **End-to-end tests along the real gateway/proxy path:** send requests through actual protocols and routing, inspect which semantic fields reach the backend, and compare canonical requests and authentication outcomes post-transformation.

### 11.2. Core Test Matrix

| Test case | Expectation |
| --- | --- |
| HTTP/1.1 with `Connection: keep-alive` | Gateway manages per-hop keep-alive; application signature remains valid |
| `Connection: X-Hop-Debug` with `X-Hop-Debug` | Named header absent on next hop; HMAC does not depend on it |
| `Connection: X-Signature` on HMAC-required endpoint | Gateway rejects or backend sees missing signature and returns `401`; never reaches business logic |
| `Connection: X-Timestamp, X-Nonce` | No default value fallback; authentication fails safely |
| `Connection` with multiple tokens, mixed casing | Gateway processes all tokens and strips named fields |
| HTTP/1.1 → HTTP/2/HTTP/3 | Forbidden connection-specific fields not forwarded; signed application fields intact |
| Chunked HTTP/1.1 → HTTP/2 DATA | Body digest still matches if content bytes unchanged |
| Gateway changes `Host` or rewrites path | HMAC verifies per trust-boundary contract or returns `401` |
| Gateway alters signed `Content-Type` | Signature mismatches unless canonical transformation is agreed |
| Duplicate HMAC header names with conflicting values | Ambiguous request rejected; never pick arbitrarily |
| Conflicting/invalid framing | Edge rejects before business processing |
| Identical nonce on two independent HTTP requests | Second request blocked by replay policy |
| Keys during rotation window | Valid keys accepted per policy; revoked keys rejected |
| Valid HMAC but insufficient permissions | `403`; zero side effects |
| Client sends `X-Verified-Client` to gateway | Gateway strips self-declared value; backend rejects unprotected data |

### 11.3. Sample Test Ensuring Missing Signatures Cannot Bypass

Spring MVC example using `MockMvc` with security filters active:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class HmacGatewayBoundaryTest {
    @Autowired MockMvc mockMvc;

    @Test
    void missingSignatureMustNotReachBusinessLogic() throws Exception {
        mockMvc.perform(post("/integrations/orders")
                .header("X-Key-Id", "fulfillment-v1")
                .header("X-Timestamp", "2026-11-28T03:15:00Z")
                .header("X-Nonce", "nonce-001")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"orderId\":\"O-17\"}"))
            .andExpect(status().isUnauthorized());
    }
}
```

This test proves only that **the application rejects requests missing a signature**; it does not simulate the gateway stripping `X-Signature`. In a real environment, also send `Connection: X-Signature` to the **HTTP/1.1 entry point** and confirm the request cannot trigger backend side effects.

When debugging, log only sanitized metadata such as request ID, signed field names, byte lengths, and per-component hashes where permitted; never log shared secrets, raw signatures, sensitive bodies, or full credential-bearing headers.

## 12. Design Checklist for Self-Application

1. **Choose verification point:** gateway before rewrite or backend after rewrite, with proof of which request-target and representation are signed.
2. **Define canonical request:** method, path/query, allowlisted signed headers, body digest, timestamp/nonce, encoding, exact ordering, and newlines.
3. **Exclude hop-dependent fields:** never sign `Connection`, `Keep-Alive`, `Transfer-Encoding`, `TE`, or framing values; dedicated trailers require a dedicated trailer-signing protocol.
4. **Control security headers:** gateway handles connection options without letting clients strip security-critical headers to bypass checks; backend mandates full evidence before authenticating.
5. **Bind metadata provenance:** forwarded/original URI and verified identity come only from trusted gateways or independent cryptographic proof.
6. **Fail-closed HMAC verifier:** invalid signature, revoked key, out-of-window timestamp, or used nonce never reaches controllers.
7. **Authorize separately:** resolve authorities and tenant only after authentication; valid HMAC requests can still receive `403`.
8. **Test realistically:** verify H1↔H2/H3, path rewrites, body/framing, duplicate/malformed headers, key rotation, and replays via both integration and E2E tests.

## 13. Self-Check Questions

**1. Are hop-by-hop headers forwarded unchanged from client to backend?** You cannot assume so. Each intermediary manages its own connection; HTTP/1.1 `Connection` specifies options/fields for the current hop and is not forwarded verbatim.

**2. What scenario does `Connection: X-Signature` trigger?** The gateway may strip `X-Signature` before the request reaches the backend. An HMAC-mandatory endpoint must reject the request for missing proof rather than skipping authentication.

**3. Why shouldn't `Transfer-Encoding: chunked` be signed?** It is HTTP/1.1 transfer framing. Gateways can change framing or use HTTP/2 DATA frames while content bytes stay identical; the signature would be brittle.

**4. How do `Content-Length` and a SHA-256 body digest differ?** Length does not prove content is unchanged; a digest protects content bytes per the signing contract. `Content-Length` can also change across protocol or framing translations.

**5. Can a client-supplied `X-Forwarded-Uri` be trusted to reconstruct the original request-target?** No. Use only forwarding values set by a trusted gateway after sanitizing client-supplied headers, or an equivalently protected mechanism.

**6. Can HTTP/2 use `Connection: keep-alive`?** No. HTTP/2 forbids HTTP/1.1 connection-specific header fields; `TE` has only a narrow exception for `trailers`.

**7. Does a valid HMAC behind a gateway mean the caller is authorized to create orders?** No. Authentication verifies identity and contract integrity, whereas authorization checks authorities and resource scope.

**8. Does `MockMvc` prove a gateway strips `X-Signature` via `Connection`?** Not without a real proxy. End-to-end tests traversing the gateway are required to verify stripping and protocol translation.

## 14. Key Takeaways

**Hop-by-hop headers carry information scoped to a single HTTP connection**, so gateways/proxies may process and strip them before issuing the next-hop request. HTTP/1.1 allows `Connection` to designate hop-scoped headers; HTTP/2/3 forbid connection-specific fields. Therefore, HMAC for APIs behind gateways must rely on a **stable canonical request**, avoid signing transfer framing, and explicitly set the verification point relative to rewrites.

More importantly, a gateway stripping an HMAC-evidence header **must never become a bypass path**: missing signature, timestamp, or nonce must trigger authentication failure. Combining edge header policies, a fail-closed verifier, replay protection, key rotation, server-side authorization, and testing through real proxies establishes clear trust boundaries for the system.
