# Host Header in Header Canonicalization for HMAC Request Authentication

## Learning Objectives

After this lesson, you will be able to:

- Explain how **`Host`** in HTTP/1.1 and **`:authority`** in HTTP/2/HTTP/3 identify the target authority; distinguish them from path, query, scheme, and TLS SNI.
- Describe why an HMAC-authenticated API should **bind the public host/authority** into the canonical request when the host affects routing, service, or tenant.
- Build a **versioned canonicalization contract** for host: casing rules, trailing dot, default port, internationalized hostnames, IPv6, and policies for rejecting ambiguous values.
- Control choosing **Host or `:authority`**, duplicate headers, invalid `Host` values, and client-sent `Forwarded`/`X-Forwarded-Host` headers.
- Write Java/JCA code to compute and verify HMAC-SHA256 on a canonical request containing a `host:...` line and accurately interpret the example's limitations.
- Design tests across client → CDN/gateway → verifier → backend, covering Host rewrites, virtual hosts, replay, key rotation, and **authentication vs. authorization**.

**Context:** This lesson belongs to the **Header canonicalization** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module teaches authenticating HTTP requests using a **shared secret**, signing a **canonical request** comprising method, URI, headers/body per contract, verifying signatures, preventing replay via timestamp/nonce, rotating keys, and testing proxy/gateway infrastructure. The direct topic here is the **Host header**: a seemingly simple component that easily becomes a source of discrepancies between client, proxy, and server.

> The `X-*` header names and `hmac-host-v1` contract in this lesson are **self-defined examples** for learning protocol design. They are not a generic HMAC format that clients can assume works with external services.

## 1. What Is the Host Header?

HTTP can serve multiple websites/APIs on the same IP or port. **Authority** indicates the target hostname, and may include a port, helping infrastructure select a virtual host and route the request.

A typical HTTP/1.1 request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"orderId":"O-42"}
```

- `POST` is the **method**.
- `/v1/orders` is the origin-form **request-target** (path, optionally with query).
- `Host: api.example.test` specifies the **target host** at the HTTP level.
- Body is the transmitted bytes, not part of the `Host` value.

If an API requires HMAC over method, request-target, host, and body digest, these values must be extracted and normalized under a **shared contract**. Signing only the body without signing the host allows an attacker to attempt redirecting a validly signed request to another authority, especially dangerous when authorities share credentials, routes, or backends.

### HTTP/1.1 `Host` vs. HTTP/2/HTTP/3 `:authority`

HTTP/1.1 uses the `Host` field. In HTTP/2 and HTTP/3, requests typically express authority via the `:authority` pseudo-header; handling cases where `Host` appears alongside `:authority` must be consistently specified and enforced.

```text
HTTP/1.1:
    POST /v1/orders HTTP/1.1
    Host: api.example.test

HTTP/2 (pseudo-headers illustration):
    :method = POST
    :scheme = https
    :authority = api.example.test
    :path = /v1/orders
```

`:authority` is not an ordinary header name starting with `:` that an HTTP/1.1 client can arbitrarily inject. HTTP gateways commonly translate between protocol versions: the verifier must have a way to obtain the **effective authority established by a trusted parser/gateway**, rather than just calling a `Host` lookup API and hoping protocols behave alike.

### How Do Host, Authority, Scheme, URL, and SNI Differ?

| Term | Example | Role |
|---|---|---|
| Hostname | `api.example.test` | Host name; one component of authority |
| Authority | `api.example.test:8443` | Host and optional port (without userinfo per API profile) |
| Scheme | `https` | URI scheme; not part of `Host` content |
| Path + query | `/v1/orders?region=vn` | Identifies resource/request parameters |
| Full URL | `https://api.example.test/v1/orders` | Scheme + authority + path/query |
| HTTP/1.1 Host | `Host: api.example.test` | Target authority field in request |
| HTTP/2 `:authority` | `api.example.test` | Authority pseudo-header for request |
| TLS SNI | `api.example.test` | Name sent by client during TLS handshake to assist config/certificate selection; **not HTTP Host** |

SNI, certificate names, and HTTP authority are operationally related yet **not inherently identical**. A successful TLS handshake **does not prove** any client-sent `Host` value is trustworthy. An API can mandate and enforce SNI/Host consistency, but that is an **edge policy** alongside HMAC verification.

## 2. Why Must Host Be Considered in the HMAC Signature?

Suppose a system has these authorities:

```text
api.example.test      -> Public Orders API
admin.example.test    -> Administrative API
partner.example.test  -> Partner API
```

If APIs share infrastructure, client keys, or the `/v1/orders` route, failing to bind the **request destination** can allow an HMAC signature over the same method/path/body to be accepted at an unintended service. An attacker needs no secret if they can **replay** a signed request to another host where the verifier checks only hostless data.

In a host-protected contract:

```text
signatureBytes = HMAC-SHA256(
    secretKeyBytes,
    UTF8(method + "\n" + requestTarget + "\n" + "host:" + canonicalHost + ...)
)
```

Changing `host:api.example.test` to `host:admin.example.test` alters the **canonical bytes**, invalidating the old signature, assuming the verifier takes the host from a trusted source and recomputes HMAC.

### Three Properties to Distinguish

1. **Integrity of signed authority:** attackers lacking the secret cannot alter the signed host while retaining the old tag.
2. **Safe route/service selection:** gateway and backend must execute on the **exact verified authority**; if the backend routes by a different host, a valid HMAC still protects the wrong target.
3. **Authorization per resource/tenant:** even when a client validly signs a request to an allowed host, it still needs permission for the specific action and resource.

**Signing Host does not turn Host into user identity.** Client identity comes from the verified key record; Host expresses the request's destination.

## 3. Canonical Host: Decisions That Must Be Written Into the Contract

No single Host normalization fits every API. Before signing, clearly specify the **wire-permitted form** and the **canonical string form**.

### 3.1. Case Sensitivity of DNS Hosts

DNS hostnames are commonly matched case-insensitively; therefore, in a profile allowing multiple spellings, you can specify **ASCII lowercase DNS host** when signing.

```text
Host: API.EXAMPLE.TEST
Host: api.example.test

canonical host (if contract allows case folding): api.example.test
```

However, this **does not permit** arbitrarily lowercasing the entire authority: userinfo, mixed scheme/host, or non-DNS strings follow different rules. An API can choose a profile **accepting only lowercase** to eliminate ambiguity; the practice example below adopts that approach.

### 3.2. Default Port vs. Non-Default Port

```text
Host: api.example.test
Host: api.example.test:443
Host: api.example.test:8443
```

Do not assume these three strings produce the same signed value. If an HTTPS API runs on the default port, one contract might normalize `:443` and portless Host identically. Another contract might **reject explicit ports** to enforce a single representation. Port `8443` is a different authority; never strip it arbitrarily.

For the `hmac-host-v1` example below, **exact `api.example.test` with no port** is required. This is a narrow profile enabling byte-for-byte checks and catching unexpected rewrites. When expanding to multiple ports, upgrade the policy and test in parallel.

### 3.3. Trailing Dot, IDN, IPv6, and Special Characters

| Variant | Point to resolve | Recommendation for example profile |
|---|---|---|
| `api.example.test.` | DNS name with trailing dot; equivalent in DNS yet differs as HTTP string | Reject instead of silently stripping dot |
| `API.EXAMPLE.TEST` | Host capitalization | Reject in a lowercase-only profile |
| Unicode domain | Must align on IDNA and ASCII/Punycode representation | Reject; if needed, define a separate IDNA profile |
| `[2001:db8::1]` | IPv6 literal using square brackets in authority | Reject since profile accepts only a fixed DNS name |
| `[2001:db8::1]:8443` | IPv6 literal + port, cannot split on first `:` | If supported, use a compliant authority parser |
| `api.example.test:443` | Default port yet different representation | Reject in narrow profile |
| `api.example.test,other.test` | Value merged like multiple headers or contains comma | Reject |
| `user@api.example.test` | Userinfo inappropriate for API Host profile | Reject |
| Control chars, CR/LF | Can enable HTTP header injection or parser differential | Reject at HTTP parser and ingress |
| Whitespace inside host | Not part of allowed hostname | Reject |

**Note:** Distinct hosts can still resolve to the same IP. That **does not** mean HMAC should canonicalize them to the same string. Signing authority binds the **logical destination of the request**, not the IP address DNS happens to resolve to.

## 4. `hmac-host-v1` Policy: One Clear Canonical Authority

Suppose the Orders API has:

- Single public authority: `api.example.test`.
- HTTPS terminated at an authorized gateway.
- Sample endpoint method: `POST`.
- Request-target: `/v1/orders`, **no query** in this profile.
- Content type: `application/json`.
- Body signed via SHA-256 digest of raw body bytes.
- Client/Key ID, timestamp, and nonce are signed fields.
- Signature is 32-byte HMAC-SHA256, encoded in **unpadded** Base64URL (43 characters).

**Host rules:**

1. For HTTP/1.1 requests at the trusted receipt point: require **exactly one** valid `Host` with exact value `api.example.test`. Reject missing Host, multiple values, ports, different casing, trailing dots, abnormal whitespace, and invalid headers.
2. For HTTP/2/HTTP/3: determine effective authority from `:authority` per valid HTTP parser; if `Host` also appears and **conflicts** with `:authority`, reject. Profile requires effective authority to be exact `api.example.test`.
3. Never trust `X-Forwarded-Host`, `Forwarded`, or `X-Original-Host` from the Internet as the signed host source. If received after a proxy rewrite, use original metadata **created and protected by a trusted gateway**, preventing client spoofing.
4. The verifier signs the canonical value `api.example.test` **only after verifying the request truly targeted the permitted authority**; do not merely hardcode the host while ignoring the client-sent authority.
5. The server must map the verified authority to the right Orders API; never allow unpublished host aliases to share HMAC tags.

This profile is **intentionally strict**; a multi-domain API needs a precise authority allowlist, canonicalization method, service/audience key selection, and matching routing policy. Never cram all these cases into a single `toLowerCase().trim()` call.

### Can Host Values Include a Port?

In general HTTP, authority may include a port. `hmac-host-v1` rejecting `:443` is a **product rule**, not a claim that "HTTP forbids ports in Host". The goal is forcing client and verifier onto one unique representation. When changing this decision, update the signing contract and re-test through CDNs/load balancers.

## 5. Building a Canonical Request Containing Host

Illustrative request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-17
X-Key-Id: k2
X-Timestamp: <current-unix-seconds>
X-Nonce: <128-bit-base64url-nonce>
X-Signature: <base64url-hmac-tag>

{"orderId":"O-42","amount":120000}
```

Values in `<...>` are **placeholders**; when running for real, replace with valid data. Body is assumed to be the **exact UTF-8 bytes** of the displayed JSON, with no trailing newline.

Canonical string per `hmac-host-v1`:

```text
POST
/v1/orders
host:api.example.test
content-type:application/json
x-client-id:partner-17
x-key-id:k2
x-timestamp:<current-unix-seconds>
x-nonce:<128-bit-base64url-nonce>
body-sha256:<base64url-sha256-of-exact-raw-body>
```

**Byte-level contract:**

- Line order is **fixed**: method → request-target → host → content-type → client ID → key ID → timestamp → nonce → body digest.
- Each line is separated by **LF** (byte `0x0A`), **with no trailing LF**.
- Canonical string is **UTF-8** encoded.
- Host line has lowercase name `host:` and value `api.example.test`; no automatic whitespace inserted after `:`.
- Query strings are forbidden in this profile; if an API actually uses queries, sign raw query under a pre-agreed canonicalization contract rather than omitting it.
- Body digest is `Base64URL_NoPadding(SHA256(rawBodyBytes))`, where **raw body bytes** are captured before JSON parsing/serialization.
- Signature = `Base64URL_NoPadding(HMAC-SHA256(secret, canonicalBytes))`. Do not include the `X-Signature` header itself in the canonical request.
- Client-controlled HTTP headers affecting business logic (e.g., `Idempotency-Key`, `If-Match`, tenant/audience) must be signed per contract if used, or bound by another trusted context.

**A note on the body hash:** SHA-256 of the body is an unkeyed digest; it is protected because it is **a line inside the HMAC message**. Sending `X-Body-Hash` alone without HMACing it does not prove request origin.

## 6. Two Flows: Client Signing Host and Server Verifying Authority

### 6.1. Client Side

```mermaid
flowchart TD
    A["Select HTTPS URL and public Host from endpoint config"] --> B["Finalize method, request-target, headers, and raw body"]
    B --> C["Verify effective authority per hmac-host-v1"]
    C --> D["Generate fresh timestamp and nonce"]
    D --> E["Build canonical string with host:api.example.test"]
    E --> F["HMAC-SHA256 using shared secret of keyId"]
    F --> G["Encode Base64URL; send exact signed request over HTTPS"]
```

Clients should obtain authority from a **configured and verified endpoint**, never an arbitrary hostname from business input. After signing, the HTTP library must not silently change scheme, host, port, or path in ways that invalidate canonical bytes. On redirect to another host, **never forward the old signature/key metadata automatically**; re-verify the trusted destination and re-sign per policy.

**When clients go through a proxy:** an HTTP proxy or TLS layer may add, alter, or preserve authority per contract. The system must select a verification point such that the **authority checked by HMAC is the authority the backend uses for security routing**.

### 6.2. Server Side

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as CDN / Gateway
    participant V as HMAC verifier
    participant K as Secret store
    participant N as Shared nonce store
    participant B as Backend
    C->>C: Pick public host, build canonical bytes, sign HMAC
    C->>G: HTTPS POST with Host / :authority, signature
    G->>G: Parse HTTP, enforce header limits, reject ambiguous Host
    G->>G: Record verified public authority
    G->>V: Request + authority metadata over protected hop
    V->>V: Validate method, target, effective authority, signed header format
    V->>K: Lookup(environment, clientId, keyId)
    K-->>V: Key/owner/state belonging to Orders API
    V->>V: Rebuild canonical with trusted authority; compute HMAC
    alt Wrong signature, different Host, or revoked key
        V-->>G: Reject authentication / invalid request
        G-->>C: Reject
    else Valid HMAC
        V->>N: Atomic insert-if-absent(clientId, nonce)
        alt Duplicate nonce or store error
            V-->>G: Reject replay / fail closed
            G-->>C: Reject
        else Fresh nonce
            N-->>V: Inserted
            V->>B: Authenticated principal + protected routing context
            B->>B: Authorization by tenant/resource/action
            B-->>G: Business response
            G-->>C: HTTPS response
        end
    end
```

Initial `Host`/`:authority` data is **client-controlled input**. Only after parsing and ingress validation may the verifier use the **selected, provenance-assured authority** to build the canonical string. Still, valid authority **does not authenticate client identity**; client identity is established only when HMAC matches and the key is authorized to verify.

**Do not let the backend read a client-sent `X-Authenticated-Client` to bypass HMAC.** The gateway must strip/overwrite internal identity headers, protect the backend transport path, and block requests that reach the backend directly around the verifier.

## 7. Java/JCA: Signing HMAC-SHA256 Bound to Host

The Java 17+ example below pins `hmac-host-v1` to public authority `api.example.test`. It is designed so **other Host values cannot be silently canonicalized to the fixed host**: before HMAC, `canonical()` must confirm effective authority matches the profile.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HostBoundHmacV1 {
    private static final String HOST = "api.example.test";
    private static final String TARGET = "/v1/orders";
    private static final String ALGORITHM = "HmacSHA256";
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern TIMESTAMP =
            Pattern.compile("(?:0|[1-9][0-9]{0,11})");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern SIGNATURE =
            Pattern.compile("[A-Za-z0-9_-]{43}");
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();

    private HostBoundHmacV1() {}

    // effectiveAuthority must come from trusted HTTP parser/ingress.
    public record Parts(
            String method, String rawTarget, String effectiveAuthority,
            String contentType, String clientId, String keyId,
            String timestamp, String nonce, byte[] rawBody) {}

    private static boolean validNonce(String value) {
        if (value == null || !NONCE.matcher(value).matches()) {
            return false;
        }
        try {
            byte[] decoded = Base64.getUrlDecoder().decode(value);
            return decoded.length == 16 &&
                    B64.encodeToString(decoded).equals(value);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    public static String canonical(Parts p)
            throws GeneralSecurityException {

        if (p == null ||
                !"POST".equals(p.method()) ||
                !TARGET.equals(p.rawTarget()) ||
                !HOST.equals(p.effectiveAuthority()) ||
                !"application/json".equals(p.contentType()) ||
                p.clientId() == null ||
                !ID.matcher(p.clientId()).matches() ||
                p.keyId() == null ||
                !ID.matcher(p.keyId()).matches() ||
                p.timestamp() == null ||
                !TIMESTAMP.matcher(p.timestamp()).matches() ||
                !validNonce(p.nonce()) ||
                p.rawBody() == null) {
            throw new IllegalArgumentException("Invalid signed request fields");
        }

        // Digest computed over the exact raw body bytes received by the API.
        byte[] bodyDigest = MessageDigest.getInstance("SHA-256")
                .digest(p.rawBody());

        return String.join("\n",
                "POST",
                TARGET,
                "host:" + p.effectiveAuthority(),
                "content-type:" + p.contentType(),
                "x-client-id:" + p.clientId(),
                "x-key-id:" + p.keyId(),
                "x-timestamp:" + p.timestamp(),
                "x-nonce:" + p.nonce(),
                "body-sha256:" + B64.encodeToString(bodyDigest));
    }

    private static byte[] mac(byte[] secret, Parts p)
            throws GeneralSecurityException {
        Mac instance = Mac.getInstance(ALGORITHM);
        instance.init(new SecretKeySpec(secret, ALGORITHM));
        return instance.doFinal(
                canonical(p).getBytes(StandardCharsets.UTF_8));
    }

    public static String sign(byte[] secret, Parts p)
            throws GeneralSecurityException {
        return B64.encodeToString(mac(secret, p));
    }

    public static boolean verify(
            byte[] secret, Parts received, String signature)
            throws GeneralSecurityException {

        if (signature == null ||
                !SIGNATURE.matcher(signature).matches()) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException invalid) {
            return false;
        }

        // Require full HMAC-SHA256, canonical encoding.
        if (supplied.length != 32 ||
                !B64.encodeToString(supplied).equals(signature)) {
            return false;
        }

        final byte[] expected;
        try {
            expected = mac(secret, received);
        } catch (IllegalArgumentException invalidRequest) {
            return false; // Request outside hmac-host-v1.
        }

        return MessageDigest.isEqual(expected, supplied);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        // Simulate key provisioning; production does not generate a new
        // key at the verifier per request.
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret);
        byte[] nonceBytes = new byte[16];
        new SecureRandom().nextBytes(nonceBytes);

        Parts original = new Parts(
                "POST", TARGET, HOST, "application/json",
                "partner-17", "k2",
                Long.toString(Instant.now().getEpochSecond()),
                B64.encodeToString(nonceBytes),
                "{\"orderId\":\"O-42\",\"amount\":120000}"
                        .getBytes(StandardCharsets.UTF_8));

        String signature = sign(secret, original);
        if (!verify(secret, original, signature)) {
            throw new AssertionError("Valid request rejected");
        }

        // Alter only authority, keep method/URI/body/tag unchanged.
        Parts changedHost = new Parts(
                original.method(), original.rawTarget(),
                "admin.example.test", original.contentType(),
                original.clientId(), original.keyId(),
                original.timestamp(), original.nonce(), original.rawBody());

        if (verify(secret, changedHost, signature)) {
            throw new AssertionError("Host tampering accepted");
        }

        Parts explicitPort = new Parts(
                original.method(), original.rawTarget(),
                "api.example.test:443", original.contentType(),
                original.clientId(), original.keyId(),
                original.timestamp(), original.nonce(), original.rawBody());

        if (verify(secret, explicitPort, signature)) {
            throw new AssertionError("Unspecified port accepted");
        }

        System.out.println("Host-bound HMAC checks: PASS");
    }
}
```

### Security Limitations of the Code

The code above **only** handles canonical bytes and HMAC. The HTTP layer must perform the following **before calling** `verify()`:

1. Distinguish HTTP/1.1 `Host` and HTTP/2/HTTP/3 `:authority`; check cardinality, conflicting values, and syntax.
2. Bind `effectiveAuthority` to the **destination accepted by the edge router**, not from an arbitrary header.
3. Block oversized input, duplicate headers, invalid request-targets, oversized bodies; ensure the handler uses the exact verified body/authority.
4. Look up secret by **`(environment, clientId, keyId)`** and verify the key belongs to an allowed service/audience; never try all keys or use another client's key.
5. Check timestamp against server clock, signed nonce via shared/atomic store; reject replays.
6. Build principal from the **verified key record**, propagate context securely, and enforce separate authorization.

`HOST.equals(p.effectiveAuthority())` is a **narrow allowlist policy**, not proof the input came from a trusted host. If an HTTP adapter simply injects the constant `api.example.test` without checking what host the caller sent, a request aimed at `admin.example.test` could be verified as targeting `api.example.test`. Alignment between external network authority and internal context **must be proven at ingress/router**, not solely inside `canonical()`.

### What Changes When the API Has Multiple Hostnames?

A multi-authority system should use an explicit allowlist such as `api.example.test`, `eu.api.example.test`, or `orders.example.test:8443` with specific rules. Key selection, tenant scope, service/audience, and canonical string must **bind to the verified effective authority**. Do not casually call `String.toLowerCase()` and strip `:443` without publishing compatibility policies and testing them.

## 8. Reverse Proxy: Public Host Can Differ from Internal Host

A common architecture:

```mermaid
flowchart LR
    C["Client<br/>Host: api.example.test"] --> G["Gateway<br/>TLS terminate + verify Host"]
    G --> P["Upstream proxy<br/>Host: orders.internal.svc"]
    P --> V["HMAC verifier"]
    V --> B["Orders backend"]
```

If the client signs:

```text
host:api.example.test
```

yet the verifier uses the internal connection's `Host`:

```text
host:orders.internal.svc
```

the two sides will compute **different HMACs**. A common but dangerous wrong fix is "just sign `X-Forwarded-Host`" without origin control. Attackers can send forged `X-Forwarded-Host` or `Forwarded` headers to manipulate the canonical request, routing, generated URLs, or permission decisions.

### Two Architectural Options to Consider

**A. Verify at the edge before rewriting:** the edge uses the public authority it parsed and routed, verifying HMAC there. After verification, the edge passes the authenticated principal/resource/context to the backend over a protected internal channel; the backend refuses direct requests bypassing the edge.

**B. Verify at the service after rewriting:** an authorized gateway must pass a **provenance-trusted original authority** to the verifier, e.g., via internal channel metadata/mTLS or a header only the gateway is permitted to set. The gateway strips or overwrites client-sent forwarding headers, secures internal paths, and guarantees the **verified host matches the actual route** served by the backend.

In both options, the verifier must reject whenever original authority cannot be determined or conflicts with an allowed route. Never use raw `X-Forwarded-Host` from the public Internet or an unauthenticated `X-Original-Host` header to pass verification.

### Invariants That Must Be Verified

```text
Public authority signed by client
          ==
Public authority checked/routed by ingress
          ==
Authority used by verifier in canonical request
          ==
Service/audience actually processed by backend
```

Here `==` means **same logical destination per contract rules**, not necessarily the exact same `Host` string on an internal hop after the proxy substitutes an internal DNS name.

## 9. Attacks Commonly Associated with the Host Header

| Situation | Design flaw | Potential consequence | Defense |
|---|---|---|---|
| **Host header injection** | Trusting client host to build absolute URLs, redirects, or email links | Phishing, password-reset poisoning, cache confusion | Host allowlist, configured public origin, encoding, and safe URL policy |
| Duplicate Host | Accepting two `Host` headers with different values | Proxy and backend choose different Hosts | Reject missing/duplicate/invalid Host at ingress |
| HTTP/2 authority mismatch | `:authority` differs from `Host` while layers use different values | Cross-host routing or signature confusion | Define precedence and reject conflicts per profile |
| TLS SNI differs from HTTP authority | Treating successful TLS handshake as sufficient to trust any Host | Accessing unintended virtual host/service | Enforce SNI/Host per edge policy, never infer permissions automatically |
| Default-port normalization | Client signs without port, verifier strips or adds `:443` | Signature failure or unintended authority equivalence | Version the rule, test both variants |
| Host lowercase/trailing dot | Two parsers canonicalize differently | Signature failure, cache/routing divergence | Pick a concrete profile; reject unknown forms |
| Host rewrite via proxy | Verifier signs internal Host while client signed public Host | HMAC mismatch | Pass trusted public authority or verify pre-rewrite |
| Trusting self-declared `X-Forwarded-Host` | Client spoofs original host | Bypass routing or break destination binding | Gateway strips/overwrites, mTLS/protected hop |
| Key shared across multiple services | Authority/audience unsigned | Cross-service replay if other fields also match | Sign host/audience, isolate keys by purpose and endpoint |
| Fixed canonical host without validating request | Every request treated as sent to standard host | Tag accepted on another virtual host | Match authority at ingress before canonicalizing |
| Unverified key scope | Lookup only by key ID, omitting client/service/env | Key confusion, cross-tenant | Scope lookups and verify key owner/state |
| Missing authorization | Valid HMAC on valid host treated as full permission | Modifying another tenant's data | Principal from verified key + resource-level authz |

A Host checking layer alone cannot resolve all these risks; consistent design is needed across **TLS edge, HTTP parser, routing, verifier, and backend**.

## 10. Host Header, Replay Protection, and Key Rotation

### Timestamp and Nonce

Signing Host protects only the **signed destination**. Attackers can still replay **the exact request with the same Host, body, timestamp, nonce, and signature** without a replay policy. For HMAC request authentication:

- Sign `x-timestamp` and `x-nonce` into the canonical request.
- Verifier rejects timestamps outside the server-configured window (e.g., ±300 seconds).
- After HMAC tag matches, record `(clientId, nonce)` in a store **shared across all replicas** using an **atomic insert-if-absent** operation.
- TTL must cover until the request's timestamp can no longer be valid, including requests arriving at the earliest edge of the window.
- When the nonce store fails, sensitive endpoints should **fail closed**.

If a client retries an operation with a fresh nonce and fresh signature, replay protection does not automatically stop business logic from running twice. Endpoints such as order/payment creation need an appropriate **idempotency** mechanism, and if `Idempotency-Key` comes from the client, bind that field in the signing contract.

### Key ID and Rotation

`X-Key-Id: k2` only selects the secret version; it is **not the secret**. The verifier looks up `(environment, clientId, keyId)` and should also check **service/audience**. During rotation, the verifier may temporarily accept `k1` and `k2` per policy; once `k1` is revoked, every replica must reject it immediately upon policy enforcement.

If a secret is compromised, attackers can sign **new requests to other hosts** if allowed and missing scope checks, or sign new requests to the right host with fresh nonces. Nonces do not prevent forgery with a stolen secret; revoke the key, isolate the tenant/environment, and audit.

### Authentication Is Not Authorization

A client with a valid signature for `api.example.test` could send:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
X-Client-Id: partner-17
X-Key-Id: k2
X-Signature: <valid-hmac-of-signed-request>
```

The verifier can authenticate **partner-17**. The backend must still check whether this partner has permission to create orders for the tenant/resource referenced in the request. **Valid Host + valid HMAC does not automatically grant permissions.** Never use Host as an indicator of admin privileges, tenant ownership, or roles.

## 11. Host Canonicalization Test Matrix

| Scenario | Operation | Expected result per `hmac-host-v1` |
|---|---|---|
| Happy path HTTP/1.1 | Single `Host: api.example.test`, properly signed request | HMAC passes; proceed to replay/authz |
| Happy path HTTP/2 | `:authority=api.example.test`, non-conflicting request | HMAC passes after proper authority mapping |
| Alter Host after signing | `api.example.test` → `admin.example.test` | HMAC fails or Host rejected at ingress |
| Missing Host HTTP/1.1 | No `Host` | Reject before verify |
| Duplicate Host | Two `Host` headers, even differing in name case | Reject |
| Merged Host | `api.example.test, admin.example.test` | Reject |
| Add port | `api.example.test:443` | Reject because outside narrow profile |
| Different port | `api.example.test:8443` | Reject |
| Uppercase Host | `API.EXAMPLE.TEST` | Reject per lowercase-only profile |
| Host with trailing dot | `api.example.test.` | Reject |
| IPv6 literal | `[2001:db8::1]` | Reject because outside profile |
| Unicode / other hostname | Domain outside allowlist | Reject |
| HTTP/2 conflict | `:authority=api.example.test`, `Host=evil.example.test` | Reject conflict |
| SNI/authority policy | SNI differs from allowed public HTTP target | Handle per ingress policy; do not assume valid |
| Rewritten Host | Client signs public Host, upstream is `orders.internal.svc` | Use trusted public authority; never mistakenly sign internal Host |
| Forged Forwarded-Host | Client sends `X-Forwarded-Host: api.example.test` while Host is evil | Never use forged header to pass checks |
| Method/URI altered | Sign `POST /v1/orders` then alter method/path | HMAC mismatch or rejection |
| Body altered | Alter JSON after signing | HMAC mismatch via body hash |
| Old key | HMAC with revoked key `k1` | Reject per key lifecycle |
| Replay | Resend exact Host + signature/nonce through another replica | At most one request processed |
| Valid signature, wrong tenant | Valid client operates on another tenant's resource | Authentication may pass, authorization denies |
| Backend bypass | Call service directly with forged `X-Authenticated-Client` | Must not bypass verifier/authz |

**Important:** functional tests **must run through CDN, load balancer, gateway, HTTP/1.1, and HTTP/2 adapters** when those hops are used in production. Unit tests of `HostBoundHmacV1` alone do not prove the HTTP edge blocks duplicate Hosts or distrusts forged forwarding headers.

### Observability and Logging

You may log the **canonicalized authority** (after constraining and filtering invalid data), route, signing contract version, loggable client ID/key ID, generic error codes, and metrics `invalid_host`, `host_mismatch`, `signature_mismatch`, `replay_detected`. **Never log raw secrets**, and restrict logging unfiltered raw headers/bodies since they can contain sensitive data or control characters. Observability must not turn self-asserted Host data into uncontrolled log strings.

## 12. Practice Exercise: Building Host-Bound HMAC at the Gateway

A company operates three public authorities:

```text
api.example.test           -> Orders API
billing.example.test       -> Billing API
sandbox-api.example.test   -> Sandbox Orders
```

The gateway receives HTTPS (HTTP/1.1 and HTTP/2) and forwards requests to internal services; verifiers run multiple replicas with a shared nonce store. Clients are provisioned secrets by client/environment/audience, with key rotation `k1 → k2`.

Carry out the following:

1. **Propose a canonicalization policy** for Host/authority: does it accept uppercase, trailing dots, `:443` port, IDN, IPv6, and multiple aliases? If allowed, describe how to reduce to a single representation; if not, describe rejection criteria.
2. **Describe the HTTP adapter:** for HTTP/1.1 validate exactly one `Host`, for HTTP/2/HTTP/3 process `:authority` and reject conflicting `Host`; ignore client-sent `X-Forwarded-Host`.
3. **Define the canonical request** containing method, request-target, trusted public authority, content-type, client ID, key ID, timestamp, nonce, and SHA-256 digest of raw body.
4. **Write a Java verifier:** read authority from the established ingress context, look up the matching key by client/environment/service, recompute HMAC-SHA256, and compare tag bytes safely.
5. **Enforce route control:** prove a request signed for `api.example.test` cannot execute as a `billing.example.test` or sandbox operation by altering Host post-signing.
6. **Replay protection and rotation:** store nonces via atomic insert-if-absent across replicas, rotate keys, and test revoking the old key while verifier caches are inconsistent.
7. **Authorization:** with a valid signature on the right host, attempt accessing another tenant's resource; confirm backend rejection.
8. **Test through a real gateway:** duplicate Host, Host/`:authority` mismatch, default port, SNI mismatch per policy, Host rewrite, forged forwarding headers, HTTP/1.1→HTTP/2 conversion, and direct backend calls.

**Completion criteria:** Evidence that the three values—**public authority signed by client – authority verified by verifier – backend service executed**—are consistently bound. Zero cases where HMAC passes on authority A yet the handler executes on authority B. Meanwhile, a valid Host must never bypass **replay checks** or **authorization**.

---

## Key Takeaways

In `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, the **Host header** (or HTTP/2/HTTP/3 `:authority`) is HTTP destination data that must be processed under **an explicit canonicalization rule**. When host affects routing or audience, sign the **ingress-validated public authority** alongside method, URI, headers/body, and metadata with HMAC. Never trust self-asserted `X-Forwarded-Host`, never treat an internal post-proxy Host as the client's public Host, and never treat a valid HMAC as permission to access any tenant. Authority verification must be paired with **timestamp/nonce replay protection**, **key rotation**, **proxy/gateway testing**, and **authorization**.
