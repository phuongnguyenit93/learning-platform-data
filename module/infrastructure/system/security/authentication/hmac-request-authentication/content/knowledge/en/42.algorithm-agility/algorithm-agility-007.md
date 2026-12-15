# Algorithm negotiation: secure algorithm negotiation in HMAC HTTP request authentication

## 1. Context and objectives

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, both sides use a **shared secret** to generate/verify HMAC signatures for HTTP requests. The signed input is a **canonical request** defined by contract: HTTP method, URI/path/query, selected headers, and/or body hash. The server checks the signature, timestamp/nonce anti-replay, manages key rotation, and creates a principal; **authorization** remains a separate step.

Over an API's lifetime, cryptographic requirements and deployment environments evolve: some clients sign with HMAC-SHA256, newer versions require HMAC-SHA512, legacy algorithms must retire, JCA/crypto providers are upgraded, or individual partners need transition windows. You cannot simply change `Mac.getInstance("HmacSHA256")` to `"HmacSHA512"` and expect all clients to stay compatible simultaneously.

**Algorithm negotiation** is the process by which client and server establish a signing algorithm **supported by both and permitted by security policy**, while ensuring attackers cannot manipulate that choice to weaken security or alter request semantics.

The hardest part is not choosing between `"HMAC-SHA256"` and `"HMAC-SHA512"`, but **who holds decision authority**, **how the choice is authenticated**, **how it is bound into the MAC**, **how it traverses gateways**, and **how legacy algorithms are retired**.

After this lesson, learners can:

1. Distinguish algorithm negotiation, algorithm agility, protocol version, and key rotation.
2. Design algorithm allowlists per API/credential rather than trusting raw client headers.
3. Prevent downgrade, algorithm confusion, `alg=none`, and uncontrolled fallback.
4. Bind the algorithm ID into canonical bytes and verify strictly with the matching HMAC algorithm.
5. Build authenticated discovery/migration mechanisms with explicit retirement deadlines for old algorithms.
6. Implement HMAC selection/verification in Java/Spring Security while preserving anti-replay and authorization.
7. Test requests traversing gateways/proxies, key rotation, and algorithm spoofing scenarios.

**Scope:** This lesson uses HMAC-SHA256 and HMAC-SHA512 as examples. They are merely two options in the **same HMAC family**; do not treat this as a guide to algorithm negotiation in TLS, JWT/JWS, or HTTP Message Signatures. Each of those protocols has its own specification and you cannot copy an `alg` header without evaluating its trust model.

## 2. Algorithm agility does not mean "let the client pick any algorithm"

**Algorithm agility** is the capability to proactively upgrade/retire algorithms. **Negotiation** is a mechanism to implement agility when both endpoints support multiple options. However, a flawed negotiation mechanism turns flexibility into an attack surface.

Dangerous example:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
X-HMAC-Alg: MD5
X-Key-Id: partner-a
X-HMAC-Signature: ...
```

If the verifier executes:

```java
// WRONG: client controls the provider algorithm name directly.
Mac mac = Mac.getInstance(request.getHeader("X-HMAC-Alg"));
mac.init(secret);
```

then the system lets unauthenticated input steer a cryptographic primitive. Even if JCA rejects many names, code can still pick an off-policy algorithm, trigger costly exceptions/processing, or reopen a legacy algorithm that was supposed to be disabled.

A sounder model:

```text
Client supplies contract algorithm identifier
                    |
                    v
Server parses with strict grammar and size bounds
                    |
                    v
Server maps identifier to allowlisted enum
                    |
                    v
Check API policy + credential policy + key version
                    |
                    v
Construct canonical bytes containing algorithm ID / protocol version
                    |
                    v
Verify HMAC using the newly permitted algorithm
                    |
                    v
Freshness + atomic nonce + principal + authorization
```

The client may **propose** an algorithm, while the server retains authority to **reject** it. There is never a step saying "client sent a valid algorithm so treat it as authenticated": every client header before HMAC verification is untrusted data.

## 3. Distinguishing four frequently conflated concepts

| Concept | Example | Question answered |
| --- | --- | --- |
| **Algorithm ID** | `HMAC-SHA256`, `HMAC-SHA512` | Which MAC function computes the signature? |
| **Signing protocol/canonical version** | `HMAC-REQ-V1`, `HMAC-REQ-V2` | How are method, URI, headers/body joined and normalized? |
| **Key ID and key version** | `partner-a-key-v4` | Which shared secret and lifecycle state are used? |
| **Credential/client identity** | `partner-a` after authentication | Which application or partner has been proven? |

A key version **does not dictate** the canonicalization version. A canonical request version **does not dictate** the HMAC algorithm. And an algorithm ID is **not** proof the principal has permission to write orders.

Example:

```text
Protocol:   HMAC-REQ-V2
Algorithm:  HMAC-SHA512
Key ID:     partner-a-key-v4
Client:     partner-a  (known only after authentication)
Authority:  orders:create (server-side policy)
```

During a transition, the same protocol `V2` may permit two algorithms **if the contract and security policy explicitly state so**. Alternatively, the server can assign each key ID to exactly one algorithm, eliminating per-request negotiation altogether. The second approach is usually simpler and less ambiguous.

**Design rule:** Allow multiple options only for the exact window or credential set that genuinely needs them; avoid complex negotiation mechanisms if a single fixed algorithm meets requirements.

## 4. Threat model: downgrade, confusion, and protocol substitution

### 4.1. Downgrade attack

Suppose both client and server support the new algorithm, yet the server still accepts the old one during migration. An attacker tampers with negotiation metadata to make one side believe only the old algorithm is available.

A downgrade-prone design:

```text
Client: "I support NEW and OLD"
             |
         MITM strips NEW
             v
Server: "Only OLD available, picking OLD"
             |
        Client accepts
```

If the proposed list, server choice, or confirmation message **is not integrity-protected**, an attacker can alter the outcome. Properly configured TLS protects metadata in transit, yet does not automatically protect messages altered by internal TLS-terminating intermediaries or negotiation metadata copied out-of-band.

### 4.2. Algorithm confusion

For example, the server parses `X-HMAC-Alg: HMAC-SHA512` yet checks a 32-byte digest, or one branch treats `HMAC-SHA256` as an **unkeyed** SHA-256 hash. Here algorithm ID and implementation diverge.

A dangerous variant accepts signatures in both Base64 and hex via unversioned fallback. Another uses an unverified algorithm ID to dispatch into a verification routine with weaker semantics.

### 4.3. `alg=none` and bypass

Some protocols define unsigned tokens, yet **HMAC-only APIs must never accept `none`**. If a client sends:

```http
X-HMAC-Alg: none
X-HMAC-Signature:
```

the server must reject per contract, never "skip verification because algorithm is none". Never include a branch saying "if unknown algorithm then `permitAll`".

### 4.4. Cross-protocol substitution

Even with the same HMAC-SHA256 primitive, two protocols can differ in canonical bytes. If they share a secret and messages lack protocol identifiers, a signature generated in flow A could be replayed in flow B if inputs happen to collide.

Use explicit **domain separation** in canonical bytes—such as a leading line `HMAC-REQ-V2`—and preferably separate keys per protocol/purpose when feasible. Algorithm negotiation must never accidentally strip the protocol separator or allow multiple interpretations of a message.

### 4.5. Fallback oracle

A verifier doing "try HMAC-SHA512, if that fails try HMAC-SHA256, if that fails try canonical v1, v2..." widens accepted inputs, inflates compute cost, and makes retiring legacy algorithms nearly impossible. Especially alongside key rotation, trying all keys × all algorithms × all canonical versions is hazardous.

Replace that with **one transparent, bounded, controlled choice** per key ID, protocol version, and server policy.

## 5. Three architectures for algorithm selection

Not every API needs dynamic per-request negotiation.

| Architecture | Selection method | Advantages | Trade-offs |
| --- | --- | --- | --- |
| **Fixed per API version** | `/v1` uses algorithm A; `/v2` uses B | Simple, minimal ambiguity | Clients must upgrade API version |
| **Fixed per credential/key ID** | Registry stores allowed algorithm(s) for key | One choice per credential, no offer list needed | Key rotation/upgrades require tight coordination |
| **Authenticated negotiation** | Client sends capabilities, server selects and confirms with integrity | Supports diverse clients/versions | More complex; requires downgrade and replay defenses |

For server-to-server HMAC APIs, **fixing per credential** is usually the best starting point: the key record specifies the algorithm, and the client learns it during trusted provisioning. An `X-HMAC-Alg` header may still be sent to declare the contract explicitly and be signed, without overriding policy.

Dynamic negotiation should be adopted only when its benefits outweigh design and testing complexity. **Agility does not require "negotiating on every request".**

### 5.1. Authenticated capability discovery

A discovery flow can work as:

1. The client is provisioned out-of-band over a trusted admin channel: learning service identity, endpoint, minimum algorithm, or pinned policy.
2. The client queries a capability endpoint over TLS with verified server identity, or receives signed config metadata from a trusted source.
3. The server returns the algorithms **currently permitted for that client/credential** and supported protocol versions.
4. The client picks an algorithm inside the intersection of local and server policy, preferring the published order.
5. The HMAC request carries the algorithm ID and protocol version; **both are bound into canonical bytes**.
6. The server re-verifies the choice against active policy, never trusting "client claims server picked it".

The capability endpoint must expose only necessary metadata; never leak secrets, credential inventory details, or revoked key statuses to unauthorized callers. If discovery times out, the client **must not drop to a weaker algorithm** below its pinned minimum.

### 5.2. Negotiation at bootstrap

A practical question: before possessing a valid HMAC credential, how do you protect negotiation? Use out-of-band provisioning, mTLS, a server-authenticated TLS channel paired with local policy, or tokens/metadata signed by an established trust anchor. You cannot rely solely on "HMAC under the newly chosen algorithm from an unverified message" if downgrade risks remain unmitigated.

In some deployments, servers publish general public capabilities while clients still **pin minimum policy** and servers re-check credential allowlists. Public discovery alone does not guarantee safe selection.

## 6. Specifying algorithm negotiation in an HMAC request

An illustrative version 2 contract:

```http
POST /api/orders?region=vn HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Protocol: HMAC-REQ-V2
X-HMAC-Alg: HMAC-SHA256
X-Key-Id: partner-a-key-v4
X-Request-Timestamp: 1795834800
X-Request-Nonce: n-test-20261128-001
X-HMAC-Signature: BASE64_MAC_BYTES

{"sku":"A-12","quantity":2}
```

These headers and grammar are an **example self-defined contract**, not a universal HTTP authentication standard. Server policy dictates that `partner-a-key-v4` permits `HMAC-SHA256` and temporarily `HMAC-SHA512` if migration requires it. Sending `X-HMAC-Alg: HMAC-SHA512` never forces the server to accept it.

### 6.1. Canonical string must bind the selection

Example UTF-8 canonical bytes, lines delimited by LF (`0x0A`):

```text
HMAC-REQ-V2
alg:HMAC-SHA256
kid:partner-a-key-v4
method:POST
target:/api/orders?region=vn
content-type:application/json
body-sha256:BASE64_SHA256_OF_EXACT_BODY_BYTES
timestamp:1795834800
nonce:n-test-20261128-001
```

The `body-sha256` line must hold the **actually computed** Base64 digest of the raw bytes, not the literal `BASE64_SHA256_OF_EXACT_BODY_BYTES`. This is an example line-oriented contract, not an official spec imposed on every API.

Invariants:

- `alg`/`protocol` and `kid` are included in the **MAC-covered data**.
- The MAC is computed using algorithm `alg` **after** checking the server allowlist and key policy.
- `method`, `target`, signed header values, and body hash must come from the **actual request received by the service at the trust boundary**, not a "canonical string" sent by the client in a header.
- Encoding, casing, whitespace, query order, Unicode, path percent-encoding, duplicate headers, and newlines must be precisely specified.
- Timestamp/nonce are signed and checked for freshness/anti-replay after appropriate signature verification.

**Why bind `alg`:** If the client signed `HMAC-SHA256` and an attacker swaps the header to `HMAC-SHA512`, the canonical bytes change too; the server cannot accept the old signature under another interpretation. MAC-binding alone **is insufficient** if the server still allows weak algorithms or fallback; server policy is also required.

### 6.2. Body hash does not change automatically with MAC algorithm

In the contract above, `body-sha256` always uses SHA-256 over the exact body bytes, **even when the HMAC algorithm switches to HMAC-SHA512**, if that is what protocol v2 specifies.

To change the body hash from SHA-256 to SHA-512, change the **signing protocol/canonical version** or publish explicit compatibility rules. Never derive `SHA-256` or `SHA-512` from `X-HMAC-Alg` and silently alter canonical fields.

### 6.3. HMAC digest length and encoding

HMAC-SHA256 outputs 32 bytes; HMAC-SHA512 outputs 64 bytes before encoding. Standard padded Base64 has corresponding lengths, and the parser should:

1. Limit raw header length per policy.
2. Decode strictly per the published Base64 alphabet/grammar.
3. Verify the **decoded signature** length matches the allowed algorithm.
4. Compare byte arrays using a timing-leak-mitigating method.
5. Reject truncated signatures unless the protocol **explicitly specifies truncation** with a separate security review.

Never treat `HMAC-SHA512-256` as an arbitrary alias for `HMAC-SHA512` truncated to 32 bytes; they are not necessarily the same primitive/encoding. Every algorithm name must map to **one** deterministic implementation.

## 7. Policy engine: client proposes, server decides

Policy data might look like:

```yaml
# Illustrative domain model, not a mandatory config format.
hmac:
  protocol: HMAC-REQ-V2
  algorithms:
    allowed-globally: [HMAC-SHA256, HMAC-SHA512]
    default-for-new-credentials: HMAC-SHA512
  credentials:
    partner-a-key-v4:
      allowed: [HMAC-SHA256, HMAC-SHA512]
      state: rotation-overlap
    partner-b-key-v2:
      allowed: [HMAC-SHA512]
      state: active
```

**Never store shared secrets in this illustrative YAML config.** In reality, a credential registry/secret manager supplies key material safely alongside trusted policy; runtime must never let client headers modify the allowlist.

Decision table:

| Client sends | Credential policy | Result |
| --- | --- | --- |
| `HMAC-SHA512` | `HMAC-SHA512` only | Proceed to verify |
| `HMAC-SHA256` | `SHA256` and `SHA512` overlap | Proceed if server has not ended overlap |
| `HMAC-SHA256` | `HMAC-SHA512` only | Reject; **never** drop down |
| `HMAC-SHA512` | `HMAC-SHA256` only | Reject or migrate via provisioning channel; never try another algorithm |
| `MD5`, `none`, unknown value | Any | Reject immediately after parse/policy |
| Missing `X-HMAC-Alg` | v2 requires this field | Reject; never default to a weak algorithm |
| Duplicate `X-HMAC-Alg` | Any | Reject ambiguity; never pick first/last |
| Different header name casing | Any | Recognize properly per case-insensitive header semantics |

Rejections for disallowed algorithms are typically represented as `401` in an HMAC authentication contract; malformed HTTP metadata can be `400` depending on the API. Public HTTP errors **should not reveal** which key IDs exist or which algorithms are uniquely allowed for a specific credential.

### 7.1. Safe validation order

Use a flow like:

```mermaid
flowchart TD
    A["HTTP request enters protected route"] --> B["Parse version/alg/keyId\nbounded, reject duplicates"]
    B -->|Invalid| C["Generic 400/401 per contract"]
    B --> D["Map alg to allowlisted enum"]
    D -->|Unsupported| C
    D --> E["Lookup trusted credential + key policy"]
    E -->|Store error| U["5xx, fail closed"]
    E -->|Credential/algorithm forbidden| C
    E --> F["Build canonical request\nincluding protocol/alg/keyId"]
    F --> G["Compute exact HMAC; compare bytes"]
    G -->|Mismatch| C
    G -->|Match| H["Timestamp window + atomic nonce"]
    H -->|Expired/replay| C
    H -->|Store error| U
    H --> I["Authenticated principal"]
    I --> J["Authorization by authority/tenant"]
    J -->|Lacks permission| K["403"]
    J -->|Permitted| L["Controller / business"]
```

You need not read the body to compute a MAC when the `alg` header is outside the allowlist; cheap early rejection helps mitigate DoS. Once verification proceeds, however, the signed body must be hashed over **exact bytes** per contract with a body-size limit. Avoid returning timing differences or detailed public errors that can enumerate key IDs.

## 8. Java 17: algorithm enum with fixed mapping

Never pass `X-HMAC-Alg` strings straight into `Mac.getInstance(...)`. Use an enum with explicit wire IDs, JCA names, and digest lengths:

```java
import java.util.Arrays;
import java.util.Optional;

public enum HmacAlgorithm {
    HMAC_SHA256("HMAC-SHA256", "HmacSHA256", 32),
    HMAC_SHA512("HMAC-SHA512", "HmacSHA512", 64);

    private final String wireId;
    private final String jcaName;
    private final int outputBytes;

    HmacAlgorithm(String wireId, String jcaName, int outputBytes) {
        this.wireId = wireId;
        this.jcaName = jcaName;
        this.outputBytes = outputBytes;
    }

    public String wireId() {
        return wireId;
    }

    public String jcaName() {
        return jcaName;
    }

    public int outputBytes() {
        return outputBytes;
    }

    public static Optional<HmacAlgorithm> fromWire(String input) {
        return Arrays.stream(values())
                .filter(v -> v.wireId.equals(input))
                .findFirst();
    }
}
```

Case-sensitive `equals` is an **example contract choice** for the **header value**. HTTP header *names* are case-insensitive, yet value `HMAC-SHA256` does not automatically equal `hmac-sha256`. If an API permits case-insensitive values, specify a canonical representation explicitly and sign that representation rather than implicitly accepting aliases.

Never dynamically admit algorithms into the allowlist by querying the provider "do you support this name?" at request time. JCA supporting an algorithm **does not mean** the API is permitted to use it.

## 9. Java: verifying the exact algorithm, exact key, exact message

Core verifier example (omitting Servlet/WebFlux adapters) using:

- `CredentialRegistry` returning a trusted record by key ID.
- `CanonicalRequestBuilder` assembling bytes from the **actual request** and parsed algorithm ID.
- `FreshnessPolicy`/`NonceStore` checking replay per credential.
- Verifier exceptions yielding sanitized authentication failures or distinct infrastructure errors.

```java
public final class HmacNegotiatedVerifier {

    private final CredentialRegistry credentials;
    private final CanonicalRequestBuilder canonicalizer;
    private final FreshnessPolicy freshness;
    private final NonceStore nonceStore;

    public VerifiedIdentity verify(HmacEvidence evidence) {
        HmacAlgorithm algorithm = HmacAlgorithm
                .fromWire(evidence.algorithmId())
                .orElseThrow(this::invalidCredential);

        if (!"HMAC-REQ-V2".equals(evidence.protocolVersion())) {
            throw invalidCredential();
        }

        CredentialRecord stored =
                credentials.findActiveForVerification(evidence.keyId())
                        .orElseThrow(this::invalidCredential);

        if (!stored.allowedAlgorithms().contains(algorithm)) {
            throw invalidCredential();
        }

        if (evidence.signatureHeaderTooLong()) {
            throw invalidCredential();
        }

        byte[] signature;
        try {
            signature = Base64.getDecoder()
                    .decode(evidence.signatureBase64());
        } catch (IllegalArgumentException ex) {
            throw invalidCredential();
        }

        if (signature.length != algorithm.outputBytes()) {
            throw invalidCredential();
        }

        byte[] canonical = canonicalizer.build(
                evidence.requestForVerification(),
                evidence.protocolVersion(),
                algorithm.wireId(),
                stored.canonicalKeyId(),
                evidence.timestamp(),
                evidence.nonce());

        byte[] expected = computeMac(
                algorithm, stored.secretKeyBytes(), canonical);

        if (!MessageDigest.isEqual(expected, signature)) {
            throw invalidCredential();
        }

        if (!freshness.withinWindow(evidence.timestamp())) {
            throw invalidCredential();
        }

        // Atomic reserve mandatory; store errors must fail closed.
        if (!nonceStore.reserveOnce(
                stored.credentialScope(), evidence.nonce())) {
            throw invalidCredential();
        }

        return new VerifiedIdentity(
                stored.clientId(), stored.authorities());
    }

    private byte[] computeMac(
            HmacAlgorithm algorithm, byte[] key, byte[] message) {
        try {
            Mac mac = Mac.getInstance(algorithm.jcaName());
            mac.init(new SecretKeySpec(key, algorithm.jcaName()));
            return mac.doFinal(message);
        } catch (GeneralSecurityException ex) {
            throw new HmacConfigurationException(
                    "Allowed HMAC algorithm unavailable");
        }
    }

    private AuthenticationException invalidCredential() {
        return new BadCredentialsException("Invalid HMAC credential");
    }
}
```

**This is structured Java pseudocode**, not an immediately compilable class: `HmacEvidence`, `CredentialRegistry`, `CredentialRecord`, `CanonicalRequestBuilder`, `FreshnessPolicy`, `NonceStore`, `VerifiedIdentity`, and `HmacConfigurationException` are application-defined, with corresponding JCA/Base64/Spring Security imports needed.

Implementation constraints:

- `findActiveForVerification` must enforce real **key state**, version, and lifecycle policy, rejecting revoked keys.
- `stored.secretKeyBytes()` is sensitive material; manage lifecycle/copying/zeroization per credential store rules. **Never log key bytes, expected MACs, supplied signatures, or canonical strings.**
- `canonicalizer.build(...)` must **build bytes from the request itself**, never trusting a client-supplied canonical string. When reading the body, any wrapper/replay for downstream must preserve exact bytes.
- `NonceStore.reserveOnce` is **atomic** in distributed setups; duplicate nonces and dependency outages must be distinguished. For instance, `false` means the nonce already exists; timeout/unknown-result exceptions must become an appropriate `5xx`, never accepting the request.
- `MessageDigest.isEqual` should be called on length-validated byte arrays; it reduces data-dependent timing leakage, though it is not a whole-system guarantee against all side channels.
- `HmacConfigurationException` represents configuration/provider failures; never turn every infrastructure error into `401`/`invalid_signature`.
- Early syntax/window timestamp checks can save resources, yet must **never** allow requests lacking a valid MAC.

### 9.1. Do not share a `Mac` singleton across requests

`javax.crypto.Mac` is stateful and unsafe for unsynchronized concurrent sharing. Each verification needs a controlled instance/strategy, especially when multiple keys and algorithms coexist. Never keep a `Mac` initialized with an old key or reuse it for an `HMAC-SHA512` request just as a micro-optimization.

### 9.2. Separate keys per algorithm/protocol when possible

A strong design provisions **separate key material per algorithm/purpose**, or uses an appropriate KDF with domain separation when contracts and key management allow. Reusing one secret across HMAC-SHA256 and HMAC-SHA512 during overlap must be assessed for operational and interoperability trade-offs; never let a single `keyId` string map ambiguously to multiple keys that the verifier tries one by one.

When separating keys, the request `keyId` must identify a single explicit key record with its associated algorithm/policy. Never let an attacker flip the algorithm header and make the server try different secrets or leak key-enumeration details.

## 10. Client signer: choose from trusted policy, do not retry-downgrade

Clients should obtain `minAllowedAlgorithm`/allowed sets from provisioning or authenticated discovery. Example model:

```java
public record HmacClientPolicy(
        String protocolVersion,
        Set<HmacAlgorithm> permitted,
        HmacAlgorithm preferred) {

    public HmacClientPolicy {
        if (!permitted.contains(preferred)) {
            throw new IllegalArgumentException(
                    "Preferred algorithm must be permitted");
        }
    }

    public HmacAlgorithm choose(
            Set<HmacAlgorithm> authenticatedServerCapabilities) {

        if (authenticatedServerCapabilities.contains(preferred)) {
            return preferred;
        }

        // Never auto-select another algorithm simply on an HTTP 401.
        throw new IllegalStateException(
                "No acceptable negotiated HMAC algorithm");
    }
}
```

This is a simple **fail-closed** example; not all clients use only `preferred`. Where a transition fallback set is needed, alternatives must come from a **pre-provisioned, ordered/minimum-bounded, authenticated policy**. Clients never accept a "server supports only old algorithm" hint from an unverified error body.

A client might be provisioned with:

```text
protocol = HMAC-REQ-V2
allowed  = { HMAC-SHA256, HMAC-SHA512 }  # Migration overlap
preferred= HMAC-SHA512
minPolicy= never accept HMAC-SHA1/MD5/none
deadline = pre-announced HMAC-SHA256 retirement date
```

Values are policy examples. Once the deadline passes and the server accepts only `HMAC-SHA512`, clients must upgrade or fail; **never continue using SHA-256 indefinitely** for compatibility.

### 10.1. Do not re-sign and downgrade after 401

Dangerous flow:

```text
POST request with HMAC-SHA512 -> 401
Client guesses: server doesn't support SHA512
Client re-signs same operation with SHA256 -> retry
```

`401` can stem from a wrong signature, expired timestamp, replayed nonce, revoked key, gateway rewrite, or missing credentials in another scheme. It **does not prove** the server wants a weaker algorithm.

If re-signing to retry after fixing a legitimate issue, generate a fresh timestamp/nonce per contract and handle **idempotency** for mutating requests. Anti-replay nonces do not by themselves prevent two differently nonced requests from executing a business effect twice.

### 10.2. Downgrade defense on first contact

Pin minimum policy in SDK/config/client enrollment; validate TLS and metadata discovery; limit capability cache lifetimes and reject tampered caches. Without a trust anchor, an unauthenticated challenge cannot securely "persuade" a client to pick a safe algorithm by name alone.

## 11. Spring Security MVC: boundary for selecting the algorithm

In the Spring Boot Servlet stack, an HMAC filter (typically extending `OncePerRequestFilter`) checks credentials before controllers. On HMAC-only APIs, it should:

1. Run only on protected routes, avoiding blocking health/public routes through overly broad matchers.
2. Read `X-HMAC-Alg` via `request.getHeaders(...)` to catch duplicates rather than taking only the first value.
3. Bound string lengths/grammar before parsing.
4. Map against the enum allowlist, then call the verifier and policy repository.
5. On authentication exception: invoke `AuthenticationEntryPoint`, record an allowlisted reason code, and **return**.
6. On success: populate the principal in `SecurityContext` so authorization proceeds.
7. On dependency outage: fail closed and return an appropriate infrastructure error rather than mislabeling as `invalid_signature`.

Filter skeleton example:

```java
public final class HmacAlgorithmFilter extends OncePerRequestFilter {

    private final HmacHttpAuthenticator authenticator;
    private final AuthenticationEntryPoint entryPoint;

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        List<String> algorithms = Collections.list(
                request.getHeaders("X-HMAC-Alg"));

        if (algorithms.size() != 1
                || algorithms.get(0).length() > 32
                || HmacAlgorithm.fromWire(algorithms.get(0)).isEmpty()) {
            entryPoint.commence(request, response,
                    new BadCredentialsException(
                            "Invalid HMAC authentication"));
            return;
        }

        final Authentication verified;
        try {
            verified = authenticator.authenticate(request);
        } catch (AuthenticationException ex) {
            SecurityContextHolder.clearContext();
            entryPoint.commence(request, response, ex);
            return;
        }

        if (verified == null || !verified.isAuthenticated()) {
            throw new ServletException("Invalid authenticator result");
        }

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(verified);
        SecurityContextHolder.setContext(context);

        chain.doFilter(request, response);
    }
}
```

This snippet illustrates only the **algorithm header** portion: constructors/imports, request matchers, key/nonce verification, error handlers, and body wrappers must be completed by the project. If `authenticator` reads the body, `chain.doFilter(request, response)` must pass a request wrapper able to replay the **exact signed bytes**. Do not rely blindly on `ContentCachingRequestWrapper` as a default rewind mechanism.

**Never place `chain.doFilter(...)` inside the verifier's `catch (AuthenticationException)` block.** Exceptions from downstream authorization/handlers belong to another layer; catching them there produces bogus `401`s or double responses.

### 11.1. 401 vs. 403

- `401`: missing/invalid HMAC credentials, disallowed algorithm, signature mismatch, invalid timestamp/nonce per contract.
- `403`: HMAC verified cleanly, yet the principal lacks the required authority/tenant ownership.
- `503` or appropriate `5xx`: key store/nonce store unavailable making safe verification impossible; must fail closed.

Rejecting algorithm negotiation **does not** mean the client was authenticated. A valid `alg` header only allows verification to proceed.

## 12. Spring WebFlux: algorithm negotiation in reactive authentication

In WebFlux, filters can use `AuthenticationWebFilter`, `ServerAuthenticationConverter`, and `ReactiveAuthenticationManager`. Never call `block()` to query key stores/nonce stores on the Netty event loop.

Example converter validating metadata early:

```java
public final class HmacAlgorithmConverter
        implements ServerAuthenticationConverter {

    @Override
    public Mono<Authentication> convert(ServerWebExchange exchange) {
        List<String> ids = exchange.getRequest()
                .getHeaders()
                .getOrEmpty("X-HMAC-Alg");

        if (ids.size() != 1
                || HmacAlgorithm.fromWire(ids.get(0)).isEmpty()) {
            return Mono.error(new BadCredentialsException(
                    "Invalid HMAC credential"));
        }

        Authentication candidate =
                UsernamePasswordAuthenticationToken.unauthenticated(
                        exchange, null);

        // Candidate is unauthenticated; manager must actually verify HMAC.
        return Mono.just(candidate);
    }
}
```

This is a **conceptual illustration**; storing `ServerWebExchange` directly as the principal as shown can retain references to the request/body too long if the token is stored, so production should construct a dedicated `HmacAuthenticationCandidate` holding only data needed for verification and keep exchange/request lifetimes narrow. By default `UsernamePasswordAuthenticationToken` does not understand HMAC; supply a dedicated `ReactiveAuthenticationManager`.

The manager must:

- Look up credentials via reactive drivers with timeouts and bounded concurrency.
- Enforce the algorithm allowlist from trusted store key policy.
- Build canonical bytes containing the algorithm ID/protocol version.
- Verify MAC, timestamp, and atomic nonce without calling `subscribe()` or `block()`.
- Return an authenticated `Authentication` with authorities from the server registry.
- Route `AuthenticationException` via `ServerAuthenticationEntryPointFailureHandler` to `401`; handle outages with appropriate `5xx`.

When the body is in signed fields, the verifier must read `Flux<DataBuffer>` with a **size limit**, release buffers properly, and replay exact bytes to the handler. Requests with unlisted `alg` can be rejected before body buffering, without treating that metadata as a bypass.

## 13. Gateway/proxy: who is responsible for protecting negotiation?

A request may traverse:

```mermaid
sequenceDiagram
    participant C as HMAC Client
    participant G as TLS Gateway
    participant S as Spring HMAC Service
    participant K as Trusted Key Registry
    C->>G: X-HMAC-Protocol / X-HMAC-Alg / signature
    G->>S: Forward per contract\n(sanitize untrusted forwarding headers)
    S->>K: Lookup key record + allowed algorithms
    K-->>S: Trusted policy / key state
    S->>S: Canonicalize + MAC + nonce check
    S-->>G: 2xx or 401/403/5xx
    G-->>C: Response
```

Risks:

- Gateway strips or rewrites `X-HMAC-Alg` outside the contract.
- Gateway changes path/query/host/body after signing, causing signature mismatches.
- Client injects `X-Original-URI`, `Forwarded`, or `X-Forwarded-Host` to influence the canonical target.
- Edge receives algorithm A while service logs/picks algorithm B due to parsing/header normalization differences.
- Gateway publishes unprotected capabilities, which clients use as grounds to auto-downgrade.

If the service itself verifies HMAC, the edge must **preserve signed fields verbatim per contract**, or else adopt an explicitly designed verify-at-edge architecture. Never accept self-declared client identity headers in place of verification.

### 13.1. Forwarded metadata is not a negotiation credential

`Forwarded` per RFC 7239 defines `for`, `by`, `host`, and `proto` parameters, **not a standardized original path/query**. Even when a proxy generates trusted metadata, it never turns a client-requested algorithm into a server-allowed one.

If the canonical contract signs the public URI, a verifier behind a proxy needs a trusted way to obtain that exact public path/query; never "try public/internal URIs until HMAC matches". Signing the algorithm ID does not cure path canonicalization bugs.

### 13.2. Contract tests through the gateway

A test suite should include:

1. Client signs with an allowed algorithm through the gateway → accepted.
2. Mutate `X-HMAC-Alg` after signing while keeping old signature → rejected.
3. Proxy adds/removes `X-HMAC-Alg` → rejected or caught as contract violation.
4. Client sends duplicate `X-HMAC-Alg` → reject ambiguity.
5. Client spoofs `X-Original-URI`, `X-Forwarded-Host` → edge sanitizes; canonical target unaffected.
6. Valid gateway public path rewrite → verification matches exact contract representation.
7. Routes on another security chain must not inadvertently accept the same HMAC signature.
8. Every test confirms zero business side effects when HMAC is rejected.

## 14. Migration from old to new algorithm

A migration requires **deadlines, owners, telemetry, and rollback policy**, not just adding an enum constant.

### Phase 1 — Assessment and preparation

- Inventory contract versions/credential policies; confirm exactly which algorithms are currently accepted.
- Document reasons for change (org policy, provider, partner needs, assurance upgrade).
- Finalize permitted target algorithms and SDK signer support.
- Write independent golden vectors covering method/path/query/headers/body, Unicode, and key versions.
- Define events/metrics using **finite algorithm classes**, never raw key IDs as metric labels.

### Phase 2 — Deploy server support for new algorithm

- Server accepts the new algorithm ID **only when both allowlist and credential policy agree**.
- Keep the old algorithm scoped to specific keys/credentials and a finite deadline, with no global fallback.
- Canonical contract must bind algorithm ID, protocol version, and key ID.
- Rotate or separate keys where appropriate; never accidentally attach old keys to the new algorithm.
- Ensure 401/403/5xx errors and atomic nonces behave identically across branches.

### Phase 3 — Authenticated client migration

- Update SDKs and golden vectors.
- Provision/discover via trusted channels, pin minimum policy; never treat 401 as a downgrade signal.
- Issue new keys where rotation/key separation is needed.
- Enable canary and staged rollouts by registered client cohort.
- Track accepted requests by algorithm class/key version class from verified metadata.

### Phase 4 — Retire the old algorithm

- Announce the cutoff.
- Server removes the old algorithm from credential policies, even for clients that missed the deadline.
- Revoke old keys per lifecycle; delete fallback code and obsolete tests once unneeded.
- Test that sending the old algorithm **no longer succeeds**, including via gateways and stale caches.
- Update runbooks, audit retention, and incident procedures.

### 14.1. Rollback does not mean automatic downgrade

If the new algorithm causes compatibility bugs, rolling back requires an approved decision and risk assessment. **Never re-enable an algorithm banned for security reasons** just to cut down `401`s. Roll back SDK/canonicalization bugs or fix configs while preserving minimum algorithm policy.

### 14.2. Handling in-flight requests and nonces

During transition, requests signed with algorithm A before cutoff may arrive after cutoff. The contract must specify grace period/timestamp policy. Never skip nonce checks or retry another algorithm on the same request to "rescue" in-flight requests.

A client retrying with a valid new algorithm must re-sign canonical bytes with a fresh timestamp/nonce; mutating requests need a separate idempotency key to prevent duplicate side effects.

## 15. Metrics, audits, and alerts without leaking secrets

To observe migration/negotiation, measure:

| Signal | Safe labels/values | Avoid |
| --- | --- | --- |
| Auth accepted by algorithm | `algorithm=sha256/sha512` from verified policy | Labeling raw client header as verified algorithm |
| Auth rejected | `reason=unsupported_algorithm/invalid_signature` | Using key ID or signature as label |
| Key rotation overlap | `key_class=current/previous_allowed` post-verification | Dumping secret/key bytes |
| Protocol version | `contract=v1/v2` allowlist | Allowing arbitrary client versions (unbounded cardinality) |
| Replay | `reason=replay_detected` | Using nonce as label |
| Dependency outage | `dependency=key_store/nonce_store` | Lumping store errors into 401 |
| Authorization denied | `stage=authorization`, route template | Treating 403 as signature mismatch |
| Gateway failures | `gateway_group` from trusted config | Untrusted raw `Forwarded`/host/query |

Never log shared secrets, old/new key material, supplied/expected HMACs, full canonical requests, or sensitive bodies. Example event:

```json
{
  "event": "hmac.authentication.accepted",
  "request_id": "req-4217",
  "algorithm": "sha512",
  "contract_version": "HMAC-REQ-V2",
  "verified_key_tag": "kt2:7b3a2f4d",
  "auth_outcome": "accepted"
}
```

`verified_key_tag` here is an illustrative pseudonym, not a real key ID. Log it only after signature, timestamp, nonce, and key state are all verified. For failed requests, log categorized reason codes and parsed `algorithm_requested_class` from the enum, without attributing an authenticated client identity.

### 15.1. Migration alerts

Alert on:

- Accepted traffic on the old algorithm persisting close to the deadline.
- Spikes in `unsupported_algorithm`/`invalid_signature` after gateway or SDK deployments.
- Key/nonce store outages causing `5xx`, kept distinct from bad credentials.
- Any revoked key appearing in accepted events: critical security incident.
- Clients seeing high `401` rates while their SDK retries multiple algorithms: sign of uncontrolled fallback.

Thresholds should reflect actual traffic baselines, never using bad-request counts as justification to re-enable a banned algorithm.

## 16. Test matrix: proving negotiation cannot be subverted

A test suite must verify both **algorithm selection** and the **full security flow**.

| Test case | Setup | Expected result |
| --- | --- | --- |
| Allowed algorithm, valid MAC | Active key, fresh timestamp/nonce | Authentication accepted |
| Same request signed with SHA256/SHA512 | Credential permits both | Each signature verifies under its **exact** algorithm |
| Algorithm not in allowlist | Key allows only SHA512, client sends SHA256 | Reject; no fallback |
| `none`/MD5/unknown name | Raw algorithm header altered | Reject early, no bypass |
| Missing mandatory algorithm | Header omitted | Reject per contract |
| Duplicate algorithm header | Two headers or ambiguous merged value | Reject; never pick arbitrarily |
| Change algorithm ID after signing | Keep MAC of original algorithm | Reject via binding/policy |
| Change protocol version after signing | Keep old MAC | Reject; never try v1/v2 |
| Change key ID after signing | Keep algorithm/signature | Reject; never try another key |
| Wrong digest length | SHA512 with 32-byte digest | Reject; no implicit truncation |
| Invalid Base64 signature | Malformed input | Reject, no unhandled 500 |
| Changed path/query/headers/body | Sign A, send B keeping signature | Signature mismatch before controller |
| Expired/future timestamp | Valid signature out of window | Reject |
| Nonce replay | Re-send valid signed request | Reject replay |
| Two-node same nonce | Two parallel requests across two pods | At most one accepted |
| Key rotation overlap | Previous/current allowed | Only policy-permitted key/version/algorithm accepted |
| Revoked key | Valid signature with old secret | Reject |
| Store outage | Unable to lookup/reserve | Fail closed, appropriate `5xx` |
| Valid HMAC lacking permission | Principal lacks `orders:create` | `403`, not 401 |
| Client forced to downgrade via forged metadata | Discovery/challenge altered | Client rejects per pinned policy |
| Gateway alters algorithm header | Signed request through proxy | Reject or catch contract violation |
| Public route without HMAC | `permitAll` policy endpoint | Does not force HMAC algorithms |
| Multi-scheme API | Bearer and HMAC allowed on distinct routes | HMAC filter does not block other schemes |

**Key point in negative tests:** every attempt mutating algorithm/path needs a **fresh unused nonce** if you want to conclude rejection came from signature/algorithm rather than replay. Positive controls validly signed for the new target/algorithm must succeed when policy permits, avoiding false greens caused by 404/403.

## 17. Java tests and independent contract vectors

### 17.1. Unit test mapping algorithm ID

```java
@Test
void algorithmIdUsesStrictAllowlist() {
    assertEquals(
            HmacAlgorithm.HMAC_SHA256,
            HmacAlgorithm.fromWire("HMAC-SHA256").orElseThrow());

    assertTrue(HmacAlgorithm.fromWire("none").isEmpty());
    assertTrue(HmacAlgorithm.fromWire("HMAC-MD5").isEmpty());
    assertTrue(HmacAlgorithm.fromWire("hmac-sha256").isEmpty());
}
```

This test only verifies the parser; it **does not** prove MACs are computed over the right canonical bytes and keys.

### 17.2. Known-answer tests

Test HMAC primitives with independent test vectors (e.g., publicly published HMAC-SHA256/HMAC-SHA512 vectors) and HTTP golden vectors featuring:

- `HMAC-REQ-V2` + alg + key ID + timestamp/nonce.
- Empty body and JSON raw body containing Unicode.
- Raw path/query with percent-encoding and duplicate query parameters per contract.
- Signed headers with convention-compliant whitespace/casing.
- SHA256 and SHA512 sharing the **same signing contract** yet differing in MAC bytes/length.
- Distinct key versions per policy.
- Client signers in other languages to avoid repeating canonicalizer bugs.

Never have the verifier generate its own expected vector and treat it as an "independent oracle"; if signer and verifier share the same bug, tests pass erroneously.

### 17.3. HMAC algorithm tampering integration test (MockMvc)

Example assuming a test signer `signWith(algorithm, ...)` produces canonical bytes and headers matching the contract:

```java
@Test
void changingAlgorithmHeaderAfterSigningIsRejected()
        throws Exception {

    SignedHmacRequest signed = signer.signWith(
            HmacAlgorithm.HMAC_SHA256,
            "POST",
            "/api/orders",
            "{\"sku\":\"A\"}".getBytes(StandardCharsets.UTF_8),
            freshTimestamp(),
            freshNonce());

    mockMvc.perform(post("/api/orders")
            .contentType("application/json")
            .content(signed.bodyBytes())
            .header("X-HMAC-Protocol", "HMAC-REQ-V2")
            .header("X-HMAC-Alg", "HMAC-SHA512") // MUTATED
            .header("X-Key-Id", signed.keyId())
            .header("X-Request-Timestamp", signed.timestamp())
            .header("X-Request-Nonce", signed.nonce())
            .header("X-HMAC-Signature", signed.signature()))
            .andExpect(status().isUnauthorized());

    verify(orderService, never()).create(any());
}
```

This is **fixture/test pseudocode**; `SignedHmacRequest`, `signer`, `freshTimestamp`, `freshNonce`, and `orderService` are test-provided, with `verify(...)` using real signatures. To ensure the case isn't rejected **merely because policy forbids SHA512**, create a test credential permitting both SHA256 and SHA512 during migration overlap. Mutating `X-HMAC-Alg` without re-signing must then fail due to MAC/canonical binding; follow up by re-signing with SHA512 and a fresh nonce as a positive control and confirm success.

### 17.4. WebFlux and gateway tests

In WebFlux, run `WebTestClient` through `SecurityWebFilterChain`; verify `ServerAuthenticationConverter` never bypasses HMAC on missing/duplicate algorithm headers, `ReactiveAuthenticationManager` is non-blocking, and body bytes replay faithfully. Run end-to-end tests through the gateway confirming algorithms/signed paths are not rewritten and client-supplied `X-Original-URI` is ignored.

If clients support HTTP/2, verify `:authority`/`:path` when the protocol signs host/request-target; mock transports often miss wire-level transformations.

## 18. Common implementation mistakes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Passing raw header to `Mac.getInstance` | Client controls primitive | Map via allowlist enum |
| Server accepts `alg=none` | Authentication bypass | Reject on HMAC-only endpoints |
| Picking algorithm before checking credential policy | Downgrade/algorithm confusion | Validate global + per-credential allowlists |
| Not signing algorithm ID | Algorithm metadata unbound | Include algorithm/protocol/key ID in canonical bytes |
| Signing algorithm ID yet still falling back | Multiple interpretations accepted | Single selection strictly per policy |
| One key ID with arbitrary secrets/algorithms tried sequentially | Credential confusion and timing oracle | Explicit key records, key separation |
| Treating `401` as "try a weaker algorithm" | Downgrade on arbitrary auth errors | Authenticated discovery, pinned min policy |
| Reusing nonce on retry | Non-algorithm replay rejection | Fresh nonce and idempotency |
| Skipping nonce check on key/nonce store timeout | Replays slip through | Fail closed, appropriate `5xx` |
| Implicitly changing body hash alongside MAC algorithm | Client/server canonical mismatch | Version the signing protocol |
| Accepting arbitrarily truncated digests | Weakened MAC assurance | Specify explicit length/truncation or reject |
| Catching all exceptions as `401` | Masks outages and bugs | Separate authn failures from dependency/config errors |
| Logging secrets/expected MAC for debugging | Credential leak | Reason codes, request IDs, test vectors |
| Metric labels using raw `alg`/keyId | High cardinality, untrusted data | Low-cardinality enums |
| Confusing `403` with algorithm incompatibility | Wrong security layer | Authn passes before authz policy |
| Gateway modifies algorithm ID | Signature mismatch, trust confusion | Preserve signed headers, contract tests |
| No cutoff for old algorithm | Legacy persists indefinitely | Phased rollout + deadline + revocation |
| Testing only new happy paths | Misses downgrade and confusion | Mutation, outage, multi-version tests |

## 19. Exercise: negotiating HMAC-SHA256 → HMAC-SHA512

Consider a Spring Boot application protecting `POST /api/orders` with HMAC. Clients sign method, public URI/path/query, `Content-Type`, SHA-256 raw body hash, timestamp, and nonce. The service sits behind a path-rewriting gateway, with a credential registry and atomic Redis nonce store. During migration, certain credentials may use HMAC-SHA256 and HMAC-SHA512, while after cutoff only HMAC-SHA512 remains allowed. `POST /api/orders` requires `orders:create` authority.

Accomplish the following:

1. **Define `HMAC-REQ-V2`:** algorithm and key ID are signed fields; specify newlines, canonical raw target, body hash, header normalization, Base64 encoding, and signature byte lengths.
2. **Build registry policy:** each key/version has an algorithm allowlist and lifecycle state; never store secrets in public configs.
3. **Write the algorithm enum:** only HMAC-SHA256 and HMAC-SHA512, strict parsing, rejecting aliases/`none`/MD5.
4. **Write a client fixture:** sign each request per provisioned algorithm using test-only secrets and fresh timestamps/nonces, without falling back on `401`.
5. **Write the Java verifier:** check global/per-key algorithm policy, build canonical requests with algorithm ID, compute MAC via the right JCA provider, check signature length, timestamp, and atomic nonce, then issue the principal.
6. **Separate errors:** authn failures return `401`, authz denials return `403`, key/nonce store outages return appropriate `5xx` and fail closed.
7. **Add tests:** tamper algorithm ID keeping signature, forbidden algorithm, duplicate/missing headers, malformed Base64, truncated signature, replay/rotation, and revoked key.
8. **Use golden vectors:** Java signer and an independent reference implementation produce identical canonical bytes/signatures on dummy data.
9. **Test the proxy:** send requests signing the public path through a rewrite; if the gateway alters the algorithm header or client spoofs original URI, the verifier must reject.
10. **Migration plan:** canary rollout, accepted metrics by algorithm class, legacy cutoff, and rollback policy respecting minimum algorithm rules.
11. **Protect sensitive data:** never log shared secrets, supplied/expected signatures, or raw request bodies; never include key ID/nonce/raw alg header in metric labels.

### Self-check questions

- Why must the server not call `Mac.getInstance(request.getHeader("X-HMAC-Alg"))` even if the provider supports that algorithm?
- If a client changes `X-HMAC-Alg` from SHA256 to SHA512 while keeping the signature, what two independent mechanisms reject it?
- Why does `HMAC-SHA512` not automatically imply `body-sha512`?
- Why is trying every algorithm × every key × every canonical version until a match dangerous?
- Should a request with a valid HMAC lacking authority receive `401` or `403`?
- When the Redis nonce store disconnects, may we skip reserving nonces to avoid downtime?
- Why should HTTPS discovery still be paired with a pinned minimum policy?
- How do you retire a legacy algorithm without leaking secrets and without accepting requests past cutoff?

**Completion criteria:** Learners design an HMAC algorithm selection mechanism featuring **server-managed allowlists, metadata bound into signatures, and no off-policy fallback/downgrade**, distinguishing protocol version from key version, supporting deadline-driven migration, and preserving timestamp/nonce anti-replay, key rotation, proxy canonicalization, and authorization. Tests must prove unknown/forbidden algorithms are never accepted, algorithm tampering fails, dependency outages fail closed, and secrets never appear in logs or metrics.
