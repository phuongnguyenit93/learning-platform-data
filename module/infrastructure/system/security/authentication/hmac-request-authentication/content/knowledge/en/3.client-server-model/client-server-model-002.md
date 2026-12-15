# Server Identity in the Client–Server Model Using HMAC Request Authentication

## 1. What Is Server Identity and Why Must It Be Verified?

In the client–server model, **server identity** answers the question: **“Is the client communicating with the exact service/endpoint it intends to trust?”** With a payment API, the client needs to know the connection truly goes to `https://api.payments.example.test` operated by the provider, rather than an endpoint stood up by an attacker.

This is a topic in the **Client–Server Model** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module covers signing HTTP requests using **HMAC with a shared secret** over a **canonical request** (method, URI, headers, body per contract), signature verification, replay protection with timestamps/nonces, key rotation, and proxy/gateway testing. Throughout that flow, you must clearly distinguish between **the client being authenticated to the server** and **the server being authenticated to the client**.

Suppose the client has key ID `merchant-42` and shared secret `K`. The client signs data:

```text
canonicalRequest = canonicalize(method, URI, headers, SHA-256(body))
signature        = HMAC-SHA256(K, UTF-8(canonicalRequest))
```

The server holding key `K` recomputes the HMAC and compares. **This signature primarily lets the server verify that the request came from a party holding the secret** and detect modifications to the signed parts. However, **looking only at the signature on the request gives the client zero proof that the other side is the intended server**. An attacker can set up a rogue server to receive the signed request or forward it along; they do not need to know `K` to receive data that the client sends.

Therefore, at least two control layers with different purposes are required:

| Question | Primary Control Layer | Desired Outcome |
| --- | --- | --- |
| “Is this the `api.payments.example.test` server the client intends to call?” | **TLS server authentication**: verify the certificate chain and domain name in the certificate when establishing an HTTPS connection. | The client only sends the request after verifying the target endpoint. |
| “Does the sender know the shared secret matching the key ID?” | **HMAC request verification** at the server. | The server identifies the caller's credential and detects tampering with signed data. |
| “Is the signature being used for the right API/authority?” | **Audience/authority binding** in the signing contract and route policy. | Prevents reusing a valid signature against a server/tenant/route outside the intended scope. |
| “Is the caller allowed to act on this resource?” | **Authorization** after authentication. | Enforces proper permissions by resource and business rules. |
| “Can an old request be replayed?” | **Timestamp + nonce + atomic nonce storage** or equivalent replay protection. | Limits replay within the signature validity window. |

**Remember:** HMAC does not replace server verification via TLS; nor does HTTPS by itself replace HMAC API authentication if the API requires identifying clients via a shared secret.

## 2. How Does TLS Help the Client Identify the Server?

When a client connects to `https://api.payments.example.test` over HTTPS with a secure TLS configuration, the security-relevant steps are:

1. The client selects the target **origin** from trusted configuration: scheme `https`, host `api.payments.example.test`, port (implicitly 443). This name is the **expected identity**, not merely an IP address returned by DNS.
2. During the TLS handshake, the server presents a certificate; the client verifies the certificate chain up to a trusted trust anchor, certificate validity period/policy, and that **the connected hostname matches an identity in the certificate's SAN**.
3. If verification fails, the client **aborts the connection and sends neither secrets, HMAC requests, nor sensitive payloads**. Never work around errors by disabling hostname verification or trusting all certificates.
4. Once the TLS handshake succeeds, the client has a communication channel protected for integrity, confidentiality, and endpoint authenticity; only then does it send the HTTP request containing the HMAC signature.
5. The server/gateway receives the request and verifies the HMAC over the canonical request per contract, then enforces authorization.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as HTTPS API Gateway
    participant S as Service / HMAC verifier

    C->>G: TLS handshake for api.payments.example.test
    G-->>C: Certificate + TLS handshake
    Note over C: Verify CA chain and SAN/hostname
    alt Invalid TLS certificate/hostname
        C-xG: Abort connection, send no request
    else Valid TLS
        C->>G: HTTPS request with X-Key-Id, timestamp, nonce, HMAC
        G->>S: Forward over trusted upstream channel
        Note over G,S: Preserve or canonicalize per signing contract
        S->>S: Select secret; verify canonical + HMAC
        S->>S: Check replay and authorization
        S-->>G: Processing result
        G-->>C: HTTPS response
    end
```

**DNS does not by itself prove server identity.** DNS can return the wrong IP due to misconfiguration or attack; TLS hostname verification detects when the party at that IP lacks a valid certificate for the host the client expects. Meanwhile, a valid certificate for `attacker.example.test` **cannot** be used to prove the identity of `api.payments.example.test`.

### At What Granularity Does Server Identity Verify?

- **Service name/origin:** Standard HTTPS verifies the entity serving a specific hostname according to the trusted certificate infrastructure. It does not prove the identity of a specific backend process or pod.
- **Backend behind a gateway:** if TLS from the client terminates at the gateway, the client verifies the **public TLS termination point** representing the service. The backend needs a separate trust relationship with the gateway, such as upstream mTLS, network policies, and caller identity propagation.
- **Application/business-level identity:** a valid TLS certificate for a hostname does not answer which merchant/tenant owns that API or what the caller is permitted to do. Those relationships require separate trust configuration and authorization.

Certificate pinning can be useful in certain environments with specialized requirements, but it easily causes outages during certificate/CA rotation; it is not a default requirement for using HTTPS securely. For most clients, proper PKI + hostname verification and a reliable trust store update policy form the foundation.

## 3. Why Doesn't an HMAC Request Prove Server Identity?

Consider a flow with client `C`, legitimate server `S`, and rogue server `M`:

1. `C` holds shared secret `K` shared with `S`; `C` computes an HMAC for `POST /v1/payments`.
2. Due to modified endpoint configuration or skipped TLS checks, the request is sent to `M`.
3. `M` can **receive and store the body and signature**. HMAC does not encrypt the payload, nor does it force the recipient to prove it knows the secret.
4. `M` can try **forwarding the exact signed request** to `S`. If the signing contract is not bound to the target authority and the request is still within the replay window, `S` might accept it.
5. `M` cannot alter the signed content and produce a valid HMAC without `K`; however, that **does not** eliminate the risk of relaying the original request or tricking the client into sending data to the wrong server.

If `M` **does not know** the secret, returning an arbitrary `200 OK` response is no proof of possessing `K`. If multiple servers are provisioned with the same shared secret, a server-generated HMAC message (when response authentication is designed) only proves **a member of the key-holding group**, not which specific node.

**Never send the shared secret in HTTP headers or body.** The client uses the secret locally only to compute the MAC; the server loads the secret from a trusted store via key ID. Yet even when the secret never traverses the network, business requests and responses still require TLS to prevent eavesdropping and tampering in transit.

## 4. Binding Signatures to the Right Service: Authority and Audience

When one organization operates multiple APIs, environments, or tenants, signing only `method + path + body` may be insufficient. For example, both of the following services have `POST /v1/orders`:

```text
https://orders.prod.example.test/v1/orders
https://orders.staging.example.test/v1/orders
```

If the same secret is reused and the signature contains no target indicator, a signature valid in one environment could be accepted in the other if other conditions allow. **Prefer separating keys by environment, service, tenant, and purpose**, while also binding the canonical request to the authority/audience the backend is intended to serve.

Example of an **illustrative signing contract** (not a universal default for every system):

```http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.payments.example.test
Content-Type: application/json
X-Key-Id: merchant-42-2026-11
X-Timestamp: 2026-11-28T02:05:00Z
X-Nonce: kNu0xA7qIuD3M6RlcG9fQWNd
X-Signature: <hex of HMAC-SHA256>

{"account":"A123","amount":100000}
```

**Canonical request v1**:

```text
HMAC-REQUEST-V1
POST
https://api.payments.example.test
/v1/payments?currency=VND
content-type:application/json
x-key-id:merchant-42-2026-11
x-timestamp:2026-11-28T02:05:00Z
x-nonce:kNu0xA7qIuD3M6RlcG9fQWNd
<lowercase-hex(SHA-256(bodyBytes))>
```

The illustrative contract specifies UTF-8 encoded lines joined by `LF` with **no trailing newline**. The last line is the actual hex digest value, not the literal `<...>` string; `bodyBytes` are the **exact body bytes the application actually consumes**, not JSON parsed and re-serialized.

Rules that must be specified and enforced on both client and server:

| Field | Rule |
| --- | --- |
| `scheme + authority` | Canonical contains `https://api.payments.example.test` per accepted target endpoint configuration; if using a non-default port, port formatting must be agreed upon. |
| `method` | Value such as `POST`, uppercase, matching the exact method the server handles. |
| `rawTarget` | Raw path + raw query (if any); must fix rules for percent-encoding, query ordering, and the `?` delimiter. Must not contain fragments. |
| `content-type` | For example, accept only `application/json`; reject duplicate headers or variants unsupported by the contract. |
| `x-key-id` | Identifies the active secret; signed to prevent undetected ID substitution. |
| `x-timestamp`, `x-nonce` | Sign both, and enforce freshness and nonce uniqueness on the server. |
| Body hash | Server computes SHA-256 itself from the **received body bytes** and uses that digest in the canonical string; do not trust a client-declared hash. |

To prevent signatures from being used against the wrong service, the server **must compare the signed audience/authority against the trusted target route**. Do not blindly accept `Host`, `Forwarded`, or `X-Forwarded-Host` from the request without controlling header provenance; caller-supplied values can be forged. At the gateway, maintain a configured mapping between allowed hosts and backends, and strip client-supplied forwarding headers before attaching trusted metadata.

If the system has only a single fixed endpoint configured and the secret is valid solely for that endpoint, audience can be bound via route/key-scope policy checks rather than a separate canonical line. **What matters is proving that keys/signatures cannot be reused on out-of-scope targets.**

## 5. Java 17+ Example: Client Verifies HTTPS Before Sending HMAC Request

The example below uses `java.net.http.HttpClient` with the JDK's default TLS verification mechanism. The client pins a configured endpoint, requires HTTPS, disables automatic redirects, signs method/authority/raw target/headers/body, and sends the request. `api.payments.example.test` is an illustrative hostname: in deployment, replace it with a real DNS name with a valid TLS certificate.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedApiClient {
    private static final String ALLOWED_HOST = "api.payments.example.test";
    private static final String KEY_ID = "merchant-42-2026-11";
    private static final URI ENDPOINT = URI.create(
            "https://api.payments.example.test/v1/payments?currency=VND");

    public static HttpResponse<byte[]> sendPayment(byte[] sharedSecret)
            throws Exception {
        // Fix the origin the client expects before signing and connecting.
        if (!"https".equalsIgnoreCase(ENDPOINT.getScheme())
                || !ALLOWED_HOST.equalsIgnoreCase(ENDPOINT.getHost())
                || (ENDPOINT.getPort() != -1 && ENDPOINT.getPort() != 443)
                || ENDPOINT.getUserInfo() != null
                || ENDPOINT.getFragment() != null) {
            throw new IllegalArgumentException("Untrusted API origin");
        }
        if (sharedSecret == null || sharedSecret.length < 32) {
            throw new IllegalArgumentException("Invalid HMAC secret");
        }

        byte[] body = "{\"account\":\"A123\",\"amount\":100000}"
                .getBytes(StandardCharsets.UTF_8);
        String timestamp = Instant.now().truncatedTo(ChronoUnit.SECONDS).toString();
        byte[] nonceBytes = new byte[24];
        new SecureRandom().nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonceBytes);
        String rawTarget = ENDPOINT.getRawPath()
                + (ENDPOINT.getRawQuery() == null
                    ? "" : "?" + ENDPOINT.getRawQuery());
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));

        // Must match the server-side canonical contract 100%.
        String canonical = String.join("\n",
                "HMAC-REQUEST-V1",
                "POST",
                "https://" + ALLOWED_HOST,
                rawTarget,
                "content-type:application/json",
                "x-key-id:" + KEY_ID,
                "x-timestamp:" + timestamp,
                "x-nonce:" + nonce,
                bodyHash);
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(sharedSecret, "HmacSHA256"));
        String signature = HexFormat.of().formatHex(
                mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8)));

        HttpClient http = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build(); // Default trust store + hostname verification
        HttpRequest request = HttpRequest.newBuilder(ENDPOINT)
                .timeout(Duration.ofSeconds(15))
                .header("Content-Type", "application/json")
                .header("X-Key-Id", KEY_ID)
                .header("X-Timestamp", timestamp)
                .header("X-Nonce", nonce)
                .header("X-Signature", signature)
                .POST(HttpRequest.BodyPublishers.ofByteArray(body))
                .build();

        // TLS handshake + certificate/hostname check happens on connect.
        // If it fails, send() throws instead of returning an HTTP response.
        return http.send(request, HttpResponse.BodyHandlers.ofByteArray());
    }
}
```

Explanation of key decisions:

- **Do not configure trust-all certificates or disable hostname verification.** The default block assumes the JDK/runtime trust store is properly managed; if a private CA is needed, install the trusted anchor according to specific policy.
- **Keep the endpoint on target.** Fixing the host and disabling redirects prevents sending signed requests to an unintended host; if a legitimate redirect occurs, a fresh flow is needed to validate the destination and re-sign the request rather than reusing the signature.
- **Do not put secrets in HTTP.** Only `X-Signature` is transmitted; in a real application, the secret must come from an appropriate secret store instead of being hardcoded in source code or logs.
- **Keep the body consistent.** The hashed body bytes are the exact bytes sent via `BodyPublishers.ofByteArray`. Signing `rawTarget` requires client/proxy/server agreement on URI representation.
- **The example does not implement the server verifier.** The server must reconstruct this exact canonical string from the received request, select the trusted secret by key ID, compare MACs with timing-leak resistance, check timestamp/nonce, verify audience, and then authorize.

The Java API is only an illustrative example; other languages/frameworks must follow the same two principles: **verified TLS target** and **canonical HMAC matching the exact bytes processed by the backend**.

## 6. Server Identity Behind Reverse Proxies and API Gateways

Production systems commonly have this path:

```text
Client
  ── HTTPS / TLS(public) ──> Edge proxy / API Gateway
                                  │
                                  └── TLS/mTLS(private) ──> Backend HMAC verifier
                                                              │
                                                              └── Authorization + business logic
```

In this model, **the certificate the client sees belongs to the gateway** for the public hostname. The client does not directly verify the backend's certificate if TLS terminates at the gateway. Therefore:

1. **Client → gateway:** verify hostname and certificate chain, require HTTPS, and restrict redirects.
2. **Gateway → backend:** use TLS/mTLS or equivalent infrastructure-level trust to prevent upstream endpoint spoofing and request tampering. If using an unencrypted internal network, evaluate network and operational risks separately.
3. **Request forwarding:** you must know whether the gateway rewrites path, query, authority, headers, or body. Verification must run on a canonical form **matching the request the business logic will process**. If the gateway verifies HMAC on behalf of the backend, it must pass the authentication result over a protected channel and the backend must trust **the gateway itself**.
4. **Forwarded identity:** the gateway strips forgeable caller headers such as `X-Authenticated-Client` before attaching caller identity from the verified result; the backend trusts this header only when the request comes from an authenticated gateway.
5. **Block bypasses:** the backend must not allow callers to reach it directly via another path to bypass the gateway and forge internal headers; enforce routing, network policy, and upstream authentication.

Two especially easy-to-miss pitfalls:

| Scenario | Consequence | Mitigation |
| --- | --- | --- |
| Client signs `/v1/files/a%2Fb`, gateway decodes it to `/v1/files/a/b`. | HMAC mismatch or router handles **a different resource than what was signed**. | Pin the raw target used for verification and routing; test percent-encoding through the proxy. |
| Backend uses client-supplied `X-Forwarded-Host` as the signed authority. | Caller can control target info; audience checks become untrustworthy. | Gateway strips inbound headers and sets metadata from validated routes; backend verifies audience against configuration. |

**Note:** If HMAC is verified behind a gateway, signing hop-by-hop headers (`Connection`, `Transfer-Encoding`, many forms of `Content-Length`) often causes mismatches; only include fields in the signing contract when clear end-to-end representation rules exist.

## 7. What If Server Responses Also Need Authentication?

TLS already provides **server authentication, confidentiality, and data integrity within the connection** when certificate verification succeeds. Most online APIs therefore do not need a separate HMAC on responses merely to prove server identity inside an HTTPS channel.

In cases where response data will be **stored, forwarded, or verified outside the TLS session**, application-layer response authentication may be needed. However, a **separate response contract** must be designed:

```text
RESPONSE-HMAC-V1
<bound request-id>
<status-code>
<selected-response-headers>
<SHA-256(response-body-bytes)>
<response-timestamp-or-nonce>
```

Then compute the MAC using a **purpose-separated key** (for example, a response key independently derived via an appropriate KDF), rather than reusing the same message format and key for both requests and responses. The client must match the response against the pending request, key scope/audience, and anti-replay metadata, avoiding acceptance of stale responses or replies from another API.

**Fundamental limitation:** because HMAC is **symmetric** cryptography, any party knowing the response key can generate the MAC; it only proves possession of the key and does not establish independent proof of a single server's identity. If third parties need long-term origin verification, consider asymmetric digital signatures with proper key management and trust chains. Do not treat HMAC response signing as a replacement for TLS.

## 8. Key Rotation, Multi-Tenancy, and Server Identity

In a multi-server or multi-tenant system, key management directly affects the scope within which a signature is trusted:

- **Key ID and key scope:** map key ID to credential, client identity, environment, and allowed service/audience. Do not let clients dictate scope solely via unverified fields.
- **Key separation:** avoid using a single shared secret across multiple environments, services, or tenants; if shared across a cluster, recognize that HMAC proves membership in the **key-holding group**, not a single backend instance.
- **Rotation:** issue a new key with a new key ID, allow a bounded transition window, then revoke the old key. Revoked keys must no longer be used for verification.
- **Certificate rotation:** rotate TLS certificates independently of HMAC rotation; if trust stores and DNS are correct, a new valid certificate for the right hostname continues to be accepted by clients. Test both certificate deployment and API key rotation procedures.
- **Auditing:** record key ID, audience, TLS/HMAC/replay outcomes, and route safely; never log secrets, full signatures unnecessarily, or sensitive data.

Suppose `merchant-42` is only authorized to sign for `payments.prod`, even though it holds a valid credential. A request to `refunds.prod` must be **rejected by audience/key-scope or authorization checks**, even if the MAC can be computed correctly. Identifying the caller does not automatically mean the caller is allowed to use every API.

## 9. Scenarios That Must Be Tested

The following tests should run in an environment with real HTTPS or a test CA properly trusted by the client, covering both the gateway and backend paths.

| Test | Expected Result |
| --- | --- |
| Server presents valid certificate for the right hostname; valid HMAC; fresh nonce. | TLS succeeds; server proceeds to check HMAC, replay, and permissions. |
| Expired certificate, untrusted CA, or SAN mismatch with hostname. | **Client aborts connection**, no request sent. |
| DNS points to rogue server IP with a cert valid only for attacker's domain. | **Client rejects** on hostname mismatch. |
| Client is configured to point to a host outside the trusted target list. | **Rejected before sending**; never signs requests for an unknown target. |
| Server returns a redirect to another hostname. | Never automatically resend the signed request; validate the destination before any new signing/sending. |
| Valid HMAC, but audience in canonical request mismatches configured route. | **Server rejects**; no business processing. |
| Valid HMAC for client, but client lacks permission on the resource. | **Authorization rejects**, even though authentication succeeded. |
| Attacker replays an unexpired HMAC request verbatim to the real server. | TLS does not automatically block relays; **nonce/replay** protection must prevent re-execution once the nonce is used. |
| Caller injects `X-Forwarded-Host` or bypasses gateway to hit backend directly. | Gateway/backend distrusts unverified metadata; request is rejected per route policy. |
| Gateway rewrites percent-encoding, `Host`, headers, or body. | Tests catch discrepancies between signed canonical, verified canonical, and processed data; never ignore HMAC failures. |
| Revoked HMAC key or key ID from another environment. | **Rejected**, even when the signature was properly computed with the old key. |
| Independent rotation of TLS certificate and HMAC key. | Only endpoints with matching certificates and requests signed by currently valid keys are accepted. |

**Understanding replay accurately:** If a request is intercepted and forwarded **before the original request**, the system may treat the first arrival as valid when the timestamp and nonce have not yet been seen. A nonce store typically blocks the **second duplicate**, and cannot always distinguish which arrival was the original sender. TLS endpoint verification and client-side channel protection remain essential layers to reduce request capture and relay risks.

## 10. Design Checklist

- [ ] Configure a **trusted HTTPS origin** per API and verify hostname/SAN + certificate chain; never disable TLS verification to work around errors.
- [ ] Clearly define whether the gateway or backend is the public TLS endpoint and which component owns HMAC verification.
- [ ] Sign method, URI, headers, and body per canonical contract; bind audience/authority to permitted services and key scopes.
- [ ] Ensure the gateway handles `Host`/`Forwarded`, raw path, query, and body consistently; never trust caller-spoofed headers as internal identity.
- [ ] Use TLS/mTLS or a trusted upstream channel between gateway and backend; block bypass paths.
- [ ] Protect shared secrets, separate keys by service/environment/purpose, and control rotation and revocation.
- [ ] Sign and verify timestamps/nonces; use an atomic nonce store across instances; implement separate idempotency for critical operations.
- [ ] Enforce authorization after HMAC; if TLS-independent response authentication is needed, design a separate message format and key scope.
- [ ] Test connecting to the wrong server, bad TLS certificates, valid signature with wrong audience, proxy rewrites, key rotation, and relays.

**Conclusion:** In HMAC request authentication, *server identity* is primarily verified by the client through **TLS and trusted hostnames**. HMAC verifies that **the request was signed with the shared secret**, while authority binding ensures the signature applies to the intended target API. Combining these three elements with replay protection, gateway transport security, key management, and authorization yields a client–server model with clear trust boundaries.
