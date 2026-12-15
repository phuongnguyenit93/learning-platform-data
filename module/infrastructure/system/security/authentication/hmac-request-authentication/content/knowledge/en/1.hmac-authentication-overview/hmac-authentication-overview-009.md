# Limitations of the HMAC Model

HMAC (Hash-based Message Authentication Code) is a mechanism for producing a message authentication code from a **shared secret key** and input data. In HTTP request authentication, client and server agree on a signing contract: selecting the HTTP method, URI, critical headers, and/or body; turning them into a canonical byte string (canonical request); then computing and verifying the HMAC. This mechanism is useful for communication between key-provisioned systems, yet is secure only when understanding **what it verifies, what it does not verify, and which components outside HMAC it relies upon**.

This article places HMAC request authentication in the context of system security design: signatures, canonicalization, anti-replay with timestamps/nonces, key management and rotation, proxy/gateway behavior, as well as the boundary between **authentication** and **authorization**.

## 1. Learning Outcomes

After this lesson, learners can:

1. Interpret accurately the integrity and proof of shared-secret possession provided by a valid HMAC.
2. Identify limitations regarding data confidentiality, individual identity, anti-replay, non-repudiation, and availability.
3. Spot scenarios where a "properly signed" request remains dangerous due to missing fields in the canonical request, wrong proxy boundaries, or omitted permission checks.
4. Design timestamp/nonce mechanisms, key distribution, and rotation suited to multi-instance systems.
5. Build a test suite for signed requests passing through load balancers, reverse proxies, API gateways, and varying HTTP clients.
6. Choose among HMAC, mTLS, asymmetric signatures, or authorization mechanisms suited to a real threat model.

## 2. Scope of HMAC Guarantees

At a basic level, two parties share a secret K, a byte message M, and an HMAC function:

~~~text
signature = Base64UrlWithoutPadding(HMAC-SHA256(K, M))
M         = UTF-8(canonicalRequest)
~~~

The server independently recomputes the signature on the **exact same byte sequence** and compares it against the received signature. Provided the key remains secret and the protocol is free of flaws, a valid signature offers the following conditional guarantees:

| Property | What HMAC provides | Boundaries to understand |
| --- | --- | --- |
| Integrity of signed data | Detects tampering with bytes included in the canonical request | Fields omitted from the signing contract can be altered while the signature stays valid |
| Authentication of key holder | Signer had access to the corresponding shared secret | Does not prove which specific user or machine used the key |
| Request freshness | **Not provided automatically** | Requires timestamp validation, nonces, and anti-replay state tracking |
| Content confidentiality | **Not provided** | Data remains readable over unencrypted channels; TLS is required |
| Authorization | **Not provided** | Server must still check action, resource, tenant, and permission policies |
| Non-repudiation | **Not provided** | Both sides know the secret and either could generate a valid signature |
| Availability, DoS protection | **Not guaranteed** | Verifying signatures, reading bodies, and storing nonces still consume resources |

**Core condition:** HMAC protects the integrity of *the defined and signed message*, not automatically the entire business semantics of an HTTP request.

### 2.1. Example: Valid Signature, Invalid Business Operation

A partner is provisioned a key to call `POST /v1/orders`. A valid signature can confirm the request used the partner's key and the fields in the signing contract were unmodified. Still, it cannot answer:

- Is the partner permitted to place orders on behalf of the `customerId` sent in the body?
- Does the order belong to the tenant bound to `keyId`?
- Are the product, amount, and transaction state valid under business rules?
- Was the request replayed or already executed previously?

Therefore, the system must verify the signature **before performing protected operations**, then continue checking permissions and business constraints. Never equate "valid HMAC" with "permitted to perform every action."

## 3. Shared Secret Limitation: Who Actually Signed?

Because client and server both possess the secret, either party can produce a valid signature for an arbitrary message.

**Important consequences:**

- The server knows **which key** matched the request, yet has no cryptographic proof distinguishing a legitimate client from someone who stole the key.
- If multiple clients share one key, a signature alone cannot pinpoint the specific client. Logging by `keyId` only attributes accountability to the *group sharing that key*.
- If an intermediary system is provisioned with the secret, it too can forge or re-sign requests. It must be factored into the trust boundary.
- Unlike asymmetric digital signatures, HMAC creates no non-repudiation proof against the server itself, because the server also knows the secret.

**Example:** Both service A and service B use `shared-secret-1` to call a payment API. When a refund request arrives with a valid HMAC, the signature alone cannot prove whether A or B originated it. Provision distinct keys per consumer, environment, and usage scope; bind `keyId` to a server-managed principal identity.

Key isolation aids traceability, blast-radius containment, and selective revocation, yet still cannot stop a consumer holding a valid key from sending malicious requests within its granted permissions. Authorization, rate limits, and auditing remain essential.

## 4. The Biggest Pitfalls Usually Lie in the Canonical Request

HMAC operates on bytes, while HTTP is interpreted by network layers and frameworks as method, path, query, headers, and body. Two parties may perceive the **same business-level request** yet produce **different byte sequences**; or worse, produce the **same canonical string from two requests with different meanings**.

### 4.1. The Signing Contract Must Be Explicit

Treat canonicalization as part of the protocol and version it like an API. An illustrative contract might define:

| Component | Rules that must be stated clearly |
| --- | --- |
| Version/scope of use | Fixed prefix, e.g., `HMAC-REQUEST-V1`; may additionally bind service name or audience |
| HTTP method | Casing rules and how method is captured behind proxies |
| Path | Which request-target is used; whether `%2F`, trailing `/`, or dot segments are normalized |
| Query | Byte sorting order; percent-encoding; duplicate query names; empty query; `+` vs. spaces |
| Headers | Allowlisted headers; lowercased names; whitespace handling; multi-valued/duplicate headers; missing headers |
| Body | Exact bytes to hash; handling of empty bodies, multipart, compression, and streaming; whether gateway transforms are allowed |
| Time/nonce | Timestamp unit; nonce format; uniqueness scope; duplicate header handling |
| Algorithm and signature | HMAC-SHA256; Base64URL encoding, padding, comparison method; `keyId` name/value syntax |

Edge cases such as `/a%2Fb` vs. `/a/b`, `?role=user&role=admin`, Unicode characters, or duplicate headers must follow an unambiguous rule. Both sides must apply the exact same rule, **never arbitrarily decoding and re-encoding differently**.

### 4.2. Illustrative Signing Contract Version 1

Suppose the contract selects method, path, normalized query, selected headers, timestamp, nonce, and SHA-256 of *the body bytes verified by the server*. Illustrative request:

~~~http
POST /v1/orders?item=a%2Bb&currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-17:k2
X-Timestamp: 1710000000
X-Nonce: 52eaa3b04198ed2f72a5cffd76c81928
X-Signature: <Base64URL_HMAC_SHA256>

{"sku":"A+B","qty":1}
~~~

The canonical request, under the *illustrative rule* that queries are sorted by percent-encoded name and body hash uses lowercase SHA-256, is:

~~~text
HMAC-REQUEST-V1
POST
/v1/orders
currency=VND&item=a%2Bb
content-type:application/json
x-key-id:merchant-17:k2
x-timestamp:1710000000
x-nonce:52eaa3b04198ed2f72a5cffd76c81928
body-sha256:<64-hex-chars>
~~~

The final line must be replaced with the real digest of the UTF-8 byte sequence in the body; `<64-hex-chars>` is only an example placeholder. Every line break in the canonical string must be specified precisely, such as LF (`\n`) with **no trailing LF**. Both sides must agree on query formatting, header names, line order, and UTF-8 encoding.

**What is unprotected in the example?** The `Host` header is unsigned. If host/authority influences tenant or routing target, the contract must bind a trusted audience/authority; a stable service ID may be signed instead of an external host rewritten by proxies. Headers like `X-User-Id`, `X-Tenant-Id`, or `Idempotency-Key`, if used by the server for critical decisions, must also be signature-bound or re-derived from the server-side principal.

### 4.3. When One Character Changes the Outcome

For a JSON body:

~~~json
{"sku":"A+B","qty":1}
~~~

The following representation is equivalent in JSON data semantics yet **differs in bytes**:

~~~json
{"qty":1,"sku":"A+B"}
~~~

Therefore, if signing the raw body hash, middleware must not reorder keys, strip whitespace, or transcode before the server recomputes the hash. If the problem mandates signing a normalized JSON representation, pick an independently defined canonical JSON standard and implement it consistently; never treat `toString()` or a default serializer as an implicit "standard."

A bodyless GET request must also have a unique representation: SHA-256 of an empty byte sequence is:

~~~text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

**Practical principle:** Anything influencing routing, permissions, or executed data must be bound to the trusted principal and signing contract. When unambiguous canonicalization cannot be defined across all components, simplify the protocol instead of adding ad-hoc "string fixups."

## 5. HMAC Does Not Prevent Replay on Its Own

Suppose an attacker captures a valid signed request. They do not need the secret to **replay the captured request verbatim**. The signature still validates because the message has not changed.

If the request is `POST /v1/transfers`, replaying it can cause duplicate transactions. Using HMAC alone fails to prevent this scenario.

### 5.1. Timestamps Bound the Time Window, Not Repeat Submissions

The server can require `X-Timestamp` as Unix time in seconds and apply a window, for example:

~~~text
abs(serverTimeSeconds - requestTimestampSeconds) <= 300
~~~

Outside the 5-minute window, the request is rejected. Yet **multiple copies inside the 5-minute window still carry valid signatures**. In multi-region deployments, align clocks, network latency, and NTP synchronization. The timestamp must be part of the canonical request; otherwise an attacker can modify the timestamp without invalidating the signature.

### 5.2. Nonces Require Storage and Atomicity

The client generates a sufficiently strong random `nonce`, such as 128 bits from a secure random generator; each new request gets a distinct nonce. The server uses a shared nonce store supporting **atomic** "set if absent," keyed under an appropriate namespace, e.g.:

~~~text
hmac:v1:<keyId>:<nonce>
~~~

Recommended processing flow:

1. Validate syntax of method, path, body size, timestamp/nonce/header format; reject malformed requests.
2. Look up `keyId` in the active key store, checking status and permitted scope.
3. Check that the timestamp falls within the accepted window.
4. Reconstruct the canonical request from data at the chosen verification boundary.
5. Compute HMAC with the matching secret and compare signatures without leaking secret-dependent timing.
6. **Only after a valid signature**, perform an insert-if-absent nonce write. If the nonce already exists, reject as replay.
7. Construct the principal bound to the key, checking authorization and business policies before handling the request.

For a ±5-minute window, a nonce's TTL must cover the **entire duration that the timestamp remains acceptable**, including cases where a request arrives early. You may choose at least `2 × 5 minutes + safety margin` from first acceptance, or store until an expiry derived from the timestamp. A TTL of only 5 minutes from first receipt can let the nonce expire while the timestamp is still valid.

**Beware of distributed pitfalls:** Per-instance local memory, eventually consistent caches, or separate "check then insert" operations let two concurrent copies both slip through. If the anti-replay store goes down or becomes unavailable, the system needs a **fail-closed** policy for sensitive operations; never silently switch to accepting all nonces.

### 5.3. Replay Differs from Retry and Idempotency

An HTTP client or gateway may automatically retry on timeout. If the retry reuses the identical signed request, the nonce collides and must be rejected; if it generates a new timestamp/nonce/signature, the request clears anti-replay yet **can still duplicate the business operation**.

For order creation or payments, add an `Idempotency-Key` signed or bound to the request, along with an idempotency store governing business outcomes. Nonces prevent **reusing the exact signed message**; idempotency prevents **executing the same business operation twice**. These are two separate requirements.

### 5.4. Scenarios Nonces Cannot Solve

- A client holding the secret can intentionally generate *multiple new requests* with fresh nonces and valid signatures.
- Someone who stole the secret can sign arbitrary new requests at will.
- A nonce cannot prove that business data is valid or that the client is authorized.
- If services share a secret, share an audience name, and maintain separate nonce stores, a request can be replayed across services if the canonical request fails to bind the exact destination.

## 6. HMAC Does Not Encrypt Data and Does Not Replace TLS

HMAC guarantees tamper detection for signed data; it **does not conceal content** from anyone observing the connection. Headers with customer IDs, bodies with sensitive info, and signatures themselves can all be harvested over an unencrypted channel.

Thus, signed HTTP APIs still require HTTPS/TLS for both external hops and relevant internal links. TLS protects payload in transit and assists endpoint authentication, while HMAC binds data to a secret and application contract. They address two different layers.

Even with TLS, secrets and requests can leak via debug logs, crash dumps, tracing, server memory, TLS-terminating proxies, or misconfigured secret managers. Restrict logging of sensitive headers, protect secret stores, enforce read least privilege, and set data retention policies.

## 7. Reverse Proxies and API Gateways Can Alter Data the Server Verifies

In practice, requests traverse load balancers, WAFs, API gateways, service meshes, or frameworks before reaching signature-checking code.

~~~mermaid
flowchart LR
    A[HTTP client] --> B[Load balancer / TLS termination]
    B --> C[API gateway / WAF]
    C --> D[HMAC verifier]
    D --> E[Authorization]
    E --> F[Business handler]
~~~

Intermediary components can:

- Normalize paths; decode `%2F` or `%2e`; drop trailing `/`; rewrite `/api` prefixes.
- Reorder queries, handle duplicate parameters, turn `+` into spaces.
- Merge, drop, or add headers; modify `Host`; append `Forwarded` or `X-Forwarded-*`.
- Decompress requests, change `Transfer-Encoding` framing, or read and rewrite bodies.
- Retry requests or route requests to another region/backend.

If the client signs the request **before the proxy** while the server checks data **after proxy mutation**, signatures can fail for legitimate clients. Conversely, if the server signs/checks one representation while the router or business handler acts on another, a **parser differential** vulnerability can arise: same signature, yet routing or processing interprets it differently.

### 7.1. Choose and Lock Down the Verification Boundary

Two common patterns exist:

| Verifier placement | Requirements to ensure |
| --- | --- |
| At the gateway | Gateway verifies over the original request and passes the verified principal to the backend over a trusted channel; backend must not trust client-supplied principal headers |
| At the backend | Signing contract targets the exact request representation the backend actually receives; all pre-verifier rewrites are defined and tested |

In both models, never blindly trust `X-Forwarded-*` values from the Internet. The gateway must strip client-supplied identity headers before attaching trusted context, and gateway–backend links must be protected. If signing `authority`, distinguish external authority, internal hostname, and service audience.

**Failure example:** Client signs `/payments/%2Frefund`, yet the gateway decodes it to `/payments//refund`; the backend router collapses double slashes into a different path. If verifier and router disagree on the path, the outcome can be rejecting valid requests or verifying one path while invoking a different handler.

### 7.2. Test at Both Ends of the Boundary

Do not unit-test `Mac` alone. Run integration tests from a real HTTP client through the exact gateway/proxy used in runtime, inspecting the canonical request at the verifier and the final handler behavior. Test HTTP/1.1, HTTP/2 (if used), percent-encoded paths, duplicate queries, Unicode, duplicate headers, compressed bodies, and retry paths.

## 8. Key Rotation and Revocation Do Not Happen Automatically

Strong signatures are useless if a secret leaks or persists indefinitely without revocation. HMAC directly depends on the shared secret lifecycle.

### 8.1. Key Isolation and Selection by Key ID

Each consumer or workload needs a sufficiently random secret, e.g., 256 bits from a CSPRNG; isolate at least by environment and access scope. `X-Key-Id` is a **public identifier** for the server to retrieve the matching secret, not a secret itself. The server should never accept a secret from the request, derive keys from client-specified content, or let the client request a weaker algorithm.

Store secrets in an appropriate secret manager/KMS with least-privilege read access, avoiding Git commits, source packaging, or log output. Sharing one key across multiple services lets a compromise at one service enable forgery against all others.

### 8.2. Illustrative Two-Key Rotation Workflow

1. Create a new secret with `keyId = merchant-17:k3`, while keeping `merchant-17:k2` active for a controlled transition window.
2. Distribute k3 securely to the client; verify signing/verification with k3 and confirm all instances/regions have received the config.
3. Switch the client to sign with k3. The server verifies each request with the **exact secret corresponding to the sent keyId**, never blindly trying all keys.
4. Monitor k2 traffic, verification errors, and synchronization across nodes. After the transition window, expire k2 and revoke it.
5. Inspect nonces, audit logs, and cache behavior during rollout; update consumer documentation/guides.

The overlap window supports normal migration, **not delaying revocation when old key compromise is suspected**. Upon key compromise, revoke rapidly, replace keys, and audit previously accepted requests. With key caching, cache TTLs can keep an instance accepting a revoked key; provide invalidation or tightly bounded TTLs.

### 8.3. Key ID Is Not Permission

The server must map `keyId` to a trusted principal and permissions configured **server-side**. Clients must never pick their own tenant or scope by altering unsigned headers. During rotation, both old and new keys should map to the same intended principal/scope unless an explicit permission change was approved separately.

## 9. Cryptographic Implementation Pitfalls

Even after choosing HMAC-SHA256, implementation bugs can break the protocol.

**Clarifications:**

- **Do not roll your own MAC:** never replace `HMAC(secret, message)` with `SHA256(secret + message)`. Direct concatenation lacks HMAC's security properties and is vulnerable to other attacks.
- **Use sufficiently strong random keys:** a guessable password is not a good secret for a production API. Standardize key length and distribute keys securely.
- **Pin algorithm and version:** never let requests choose `alg=none`, SHA-1, or arbitrary algorithms. The server dictates supported protocol versions.
- **Single signature format:** specify padded vs. unpadded Base64URL, digest length, and malformed signature rules; avoid multiple representations for the same signature.
- **Safe signature comparison:** after decoding and checking length, compare expected bytes against received bytes using an appropriate comparison API, such as `MessageDigest.isEqual` in Java, rather than `String.equals` on secret tags.
- **Avoid exposing detailed reasons:** return uniform authentication failure responses externally; record bounded internal metrics to detect clock drift, key rotation issues, or canonicalization errors.
- **Resource bounds:** limit body size, header count, read timeouts, and stored nonces; stream-hash bodies when needed. Large or deliberately slow requests can exhaust resources before HMAC is verified.

### 9.1. Java Example: Checking HMAC of Canonical Bytes

The code below performs **signature verification only**. `canonicalBytes` must already be constructed per the signing contract; the snippet does not handle canonicalization, timestamps/nonces, key lookup, or authorization.

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSignatureCheck {
    private HmacSignatureCheck() {}

    public static boolean matches(
            byte[] secret,
            byte[] canonicalBytes,
            String signatureBase64Url) throws GeneralSecurityException {

        if (signatureBase64Url == null || signatureBase64Url.isEmpty()) {
            return false;
        }

        byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(signatureBase64Url);
        } catch (IllegalArgumentException invalidEncoding) {
            return false;
        }

        // HMAC-SHA256 produces 32 bytes. Accept only one canonical Base64URL form.
        if (supplied.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied).equals(signatureBase64Url)) {
            return false;
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] expected = mac.doFinal(canonicalBytes);

        return MessageDigest.isEqual(expected, supplied);
    }
}
~~~

To obtain the body digest in Java 17 or later:

~~~java
import java.security.MessageDigest;
import java.util.HexFormat;

byte[] bodySha256 = MessageDigest.getInstance("SHA-256").digest(rawBody);
String bodyHashHex = HexFormat.of().formatHex(bodySha256);
~~~

`rawBody` must contain the **exact byte sequence defined by the signing contract**. If a servlet filter or middleware already consumed the body and a parser reads another version, design clear buffering/streaming. Never build canonical bytes from a parsed-and-reserialized body if the contract requires signing raw bytes.

### 9.2. What Other Layers Does an HMAC Verifier Need?

~~~text
HTTP request
  -> bounds checks and syntax/unambiguity validation
  -> read keyId; look up active key and scope
  -> check timestamp within allowed window
  -> canonicalize strictly per contract
  -> compute and compare HMAC
  -> atomically record nonce in shared store (reject if already exists)
  -> create authenticated principal
  -> authorize action/resource/tenant
  -> enforce idempotency and business constraints
  -> execute handler
~~~

The exact order may vary by architecture, yet these invariants must hold: **never create a trusted principal before a valid signature, never mark a nonce for an unverified request, never let replays slip through concurrent races, and never run business logic before authorization**.

## 10. Authentication Differs from Authorization

HMAC request authentication roughly answers: "Does this request carry a signature matching the secret managed for `keyId`?" Authorization answers: "Is the principal associated with this key permitted to perform **this action on this resource** at this time?"

Example:

~~~http
DELETE /v1/tenants/tenant-B/users/user-9 HTTP/1.1
X-Key-Id: tenant-A-client:k4
X-Timestamp: ...
X-Nonce: ...
X-Signature: ...
~~~

The signature can be completely valid for `tenant-A-client:k4`'s key. If the server merely verifies the signature and deletes `user-9` of tenant B, that is a **broken object-level authorization** vulnerability, not an HMAC flaw.

The fix is binding `keyId` to principal and tenant on the server, comparing the path/body tenant/resource against actual permissions, and enforcing permission checks per operation. A self-declared `X-Tenant-Id` header is not a source of truth if the client controls it. Sometimes it is safer to derive the tenant from the principal instead of letting requests specify it.

Likewise, HMAC does not replace scope policies, quotas, rate limits, input validation, anti-fraud checks, atomic transactions, or audit trails.

## 11. Operational, Performance, and Availability Risks

Request security is not just picking an algorithm.

| Operational risk | Potential consequence | Appropriate mitigation |
| --- | --- | --- |
| Clock drift between client/server | Valid requests rejected or replay window widened | NTP, stable clocks, uniform timestamp units, skew monitoring |
| Slow or disconnected nonce store | Latency, verification errors; if bypassed, replays accepted | Store with atomic operations, TTL, timeouts, fail closed for sensitive actions |
| Very large or slow-dripped body | Exhausts RAM/CPU/connections before verification | Body/timeout limits, stream hashing, controlled buffering |
| Key leaked via logs, CI, or client | Attacker crafts new valid requests | Secret manager, access control, audit, rotation, and revocation |
| Inconsistent proxy rewrites | Valid requests fail signatures or parser differentials arise | Clear canonical contract, end-to-end gateway tests |
| Reusing keys across tenants/services | One breach spreads across other scopes | Per-consumer, per-environment, per-audience keys |
| Client holds valid key yet acts maliciously | Malicious requests still carry valid signatures | Authorization, quotas, rate limits, anomaly detection |
| Unversioned contract changes | Client and server sign two different messages | Protocol versioning and compatibility tests |

Track internal failure reasons separately: `unknown_key_id`, `expired_timestamp`, `bad_signature`, `replayed_nonce`, `unauthorized_resource`, and infrastructure errors. Avoid returning details in HTTP responses that help attackers enumerate keys or probe canonicalization.

## 12. When Is HMAC Not the Right Choice?

| Context | Assessment |
| --- | --- |
| Server-to-server API calls with well-protected secrets | HMAC can fit well if canonicalization, anti-replay, rotation, and authorization are complete |
| Web browsers or mobile apps distributed to end users | Shared secrets embedded in clients cannot be treated as long-term secrets; consider appropriate token/delegation mechanisms |
| Need an independent third party to verify signer without private key | HMAC is unsuitable because verifiers also know the secret; consider asymmetric signatures |
| Need connection-layer workload identity authentication | mTLS may fit; application-layer permission checks are still needed |
| Need proof of user consent for a specific transaction | Server-to-server HMAC does not replace user authentication, transaction confirmation, or digital signature evidence |
| Need to stop duplicate payments, orders, or transfers | HMAC + nonce alone are insufficient; add idempotency and transactional business rules |

No single choice automatically replaces all other layers. For instance, mTLS authenticates the connection peer, yet does not verify object-level access rights. Asymmetric signatures solve private/public key distribution differently from HMAC, yet also grant no permissions and prevent no replays unless designed into the protocol.

## 13. Boundary Test Suite to Have

A reliable test suite must cover both **accept** and **reject** cases executed along the system's real HTTP path.

| Test | Action | Expectation |
| --- | --- | --- |
| Baseline request | Valid key, timestamp, fresh nonce, valid canonical request | Authentication succeeds; proceed to authorization check |
| Body altered after signing | Modify 1 byte in JSON body | Reject signature |
| Signed path/query altered | Change `/orders/1` to `/orders/2` or modify query | Reject signature |
| Unsigned header altered | Modify a header affecting business logic | Exposes signing contract gap if handler is affected while signature still passes |
| Timestamp too old/too far in future | Use time outside window | Reject |
| Replay exact request | Send one signed request twice | First accepted (if authorized), second rejected |
| Concurrent replay | Send multiple copies to multiple nodes/regions | At most one clears the nonce gate |
| Nonce store failure | Disconnect nonce store at verification time | Reject under safe policy; do not bypass anti-replay |
| Wrong key ID | Send signature of k2 while claiming k3 | Reject |
| Revoked key | Send valid signature with old secret | Reject once revocation takes effect |
| Case/whitespace/duplicate headers | Test variants per contract | Deterministic outcome; reject ambiguous inputs |
| Duplicate query or percent-encoding | `a=1&a=2`, `%2F`, `+`, Unicode | Client/verifier/router interpret consistently or reject |
| Gateway rewrite, HTTP/2 | Route through real proxy, inspect path/body/headers | Signing contract holds; handler processes verified request |
| Valid HMAC but excessive privilege | Tenant A's key accesses tenant B's resource | Authentication may succeed, **authorization must reject** |
| Business retry | Send new request, new nonce, same `Idempotency-Key` | Business action does not execute twice |

When a test fails, pinpoint which layer broke: canonicalization, crypto, freshness, store synchronization, gateway, authorization, or idempotency. Never "fix" a signature mismatch by loosening checks and dropping a sensitive field.

## 14. Case Study: Payment Webhook with HMAC

A provider sends payment notification webhooks, each carrying `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and `X-Signature`. The receiving system sits behind an API gateway and updates order status.

**Initial design:** The backend computes HMAC only on the JSON body after framework parsing, ignoring timestamp/nonce; the callback carries `orderId` and `status` in the body. Developers assumed "having HMAC means no extra checks are needed."

**Problems that can occur:**

1. A valid webhook is replayed multiple times, causing duplicate callbacks to mutate business state or misreport revenue.
2. The gateway deserializes/re-serializes the body, changing bytes and causing valid client requests to fail.
3. If `orderId` is not checked against the merchant/tenant tied to `keyId`, one partner could tamper with orders outside its scope.
4. One shared secret used across multiple merchants makes blast-radius containment difficult upon key leak.

**Improved design:** Explicitly define body bytes to sign and verify at a stable boundary; sign version, target service, key ID, timestamp, nonce, and body digest; enforce a time window with an atomic nonce store; isolate secrets per merchant; map key ID to merchant server-side; verify order ownership by merchant; use event ID/idempotency for exactly-once business processing; test through gateway and verify rotation.

In this case, HMAC remains valuable, yet is only **one link** in the webhook protection chain.

## 15. Self-Check Questions

1. If an attacker captures a valid signed request without knowing the secret, what can they do? **Hint:** Replay the request verbatim if freshness/nonces are missing; they cannot arbitrarily modify signed contents while keeping a valid signature.
2. Why can signing a JSON body produced by a serializer cause errors? **Hint:** Two data-equivalent representations still differ in bytes; verifier and client must follow identical canonicalization rules.
3. Is a ±5-minute timestamp sufficient to stop replay? **Hint:** No; copies inside the window remain valid—an atomic nonce store with suitable TTL is required.
4. Tenant A's key produces a valid signature for an operation on tenant B. Which layer must block it? **Hint:** Authorization based on server-managed principal and permissions.
5. Why does rotation need `keyId` and a transition period? **Hint:** To identify the exact active secret, roll out the new key across instances, and revoke the old key in a controlled manner.
6. When a request traverses a reverse proxy, what must be compared? **Hint:** Method, path, query, headers, body bytes, audience, canonical string, and final handler before/after the proxy.
7. Can an HMAC secret embedded in frontend JavaScript authenticate an individual user? **Hint:** Secrets exposed to browsers cannot be treated as confidential; a different user authentication/authorization model is required.

## 16. Production Adoption Checklist

- [ ] Have a threat model: where can attackers observe, alter, replay requests, compromise clients, or extract keys?
- [ ] Versioned signing contract specifying canonical bytes explicitly, including fields affecting permissions and actions.
- [ ] Use HMAC-SHA256, strong individually provisioned keys managed in a secret manager; decode and compare signatures safely.
- [ ] Bounded timestamps, strong random nonces, and a shared store with atomic operations and proper TTL.
- [ ] Business retry/idempotency handling separated from nonce anti-replay.
- [ ] Key IDs, principal mapping, rotation, revocation mechanism, and appropriate failure observability.
- [ ] Tested through the exact reverse proxy/gateway, covering encoding, header, and body variations.
- [ ] Backend checks authorization by action/resource/tenant, even when HMAC is valid.
- [ ] TLS, rate limiting, size limits, timeouts, and safe logging deployed.
- [ ] Failure playbooks for nonce store outage, clock skew, and secret compromise, specifying fail-closed policies.

**Conclusion:** HMAC is a tool for verifying integrity and proving shared-secret possession over *the signed bytes*. The security of HTTP request authentication depends on an unambiguous canonical request definition, key protection, replay controls, proxy boundaries, and post-authentication authorization. A valid signature does not automatically prove freshness, confidentiality, individual user identity, access rights, or transaction validity.
