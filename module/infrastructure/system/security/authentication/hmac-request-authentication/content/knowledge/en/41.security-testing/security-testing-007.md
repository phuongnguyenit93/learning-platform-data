# Path Ambiguity Testing: Testing Ambiguous Paths in HMAC Authentication

## 1. The Security Problem to Verify

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, a client signs an HTTP request using **HMAC with a shared secret** over a **canonical request** agreed upon by both sides. Signed data may include the method, URI, selected headers, and/or body digest. The server must verify the signature, prevent replay via timestamp/nonce, handle key rotation, operate properly through gateways/proxies, and enforce **authorization** independently after authentication.

The **Security testing** chapter focuses on proactively uncovering discrepancies that can enable bypasses. The **Path ambiguity test** lesson asks:

> Is there any case where the **HMAC verifier validates path A**, yet the router, gateway, or controller **executes resource/route B** because each layer decodes or normalizes paths differently?

For example, a partner is permitted to sign a request:

~~~http
POST /public/v1/payments HTTP/1.1
Host: api.example.test
X-Key-Id: partner-a-v2
X-Timestamp: 2026-11-28T10:00:00Z
X-Nonce: 25c20a80-0fb3-44e8-a579-27b3dba8334a
X-Signature: <base64-mac-for-public-v1-payments>
Content-Type: application/json

{"amount":125000,"currency":"VND"}
~~~

If an attacker keeps the signature unchanged and swaps the path to `/public/v1/refunds`, the request must be rejected if the path is signed. Variants like `/public/v1/payments/..`, `/public/v1/payments/%2e%2e/admin`, `/public//v1/payments`, or `/public/v1/payments;mode=admin` are subtler: the proxy, HTTP server, security matcher, and handler might **interpret these bytes differently**.

**Goal:** detect *path interpretation mismatches* that lead to wrong signed data, wrong routing, security-filter bypass, or permissions applied to the wrong endpoint—not merely proving that changing HMAC-SHA256 input changes the MAC.

After this lesson, learners will be able to:

1. Distinguish the raw request-target, path seen by the gateway, decoded/normalized path, and path executed by the router.
2. Determine whether the contract signs the **raw public path** or a **canonical/logical path**, selecting the right expected outcome per variant.
3. Design post-signing path-mutation tests, ambiguous-path tests, proxy tests, and route/security-matcher tests.
4. Write Java/JUnit HMAC fixtures, mutation tests, and integration tests that **assert zero side effects**.
5. Clearly separate authentication errors (401), syntax/routing rejections (400/404), authorization errors (403), replay, and store errors (503).

## 2. One Request Can Have Multiple Path Representations

Never say "URI" without clarifying which representation is meant:

| Representation | Example | Who typically sees it? |
|---|---|---|
| Public request target | `/public/v1/payments?mode=preview` | Client and external gateway |
| Public raw path | `/public/v1/payments` | Signed input if contract uses raw path |
| Public raw query | `mode=preview` | Separate component, potentially also in canonical |
| Percent-encoded path | `/public/v1/payments/%2e%2e/admin` | Parsers prior to decoding |
| Decoded/normalized path | May collapse to `/public/v1/admin` | Some proxies/frameworks; configuration-dependent |
| Internal rewritten path | `/payments` | Service behind gateway rewrite |
| Route pattern | `POST /payments` | Router and Spring Security matcher |
| Effective resource/operation | `payments.create` | Business handler and authorization |

**Never assume** every proxy and framework normalizes identically. Some servers reject encoded slashes or path traversals, some forward original bytes, and some decode before route matching. Behavior also depends on HTTP version, servlet/reactive container, firewall settings, route matchers, and middleware ordering.

For example, `%2e` typically decodes to `.`. With `/public/v1/payments/%2e%2e/admin`, after decoding and dot-segment resolution, one component might resolve it to `/public/v1/admin`, while another keeps `%2e%2e` as a literal segment or returns 400. **Tests must never assume all stacks reach the same handler**; measure and assert actual behavior.

### 2.1. A "Raw Path" Is Not Always the Exact Wire Bytes

Java's `URI#getRawPath()` represents an escaped path inside a URI object, which the client library may already have normalized before sending. In Servlet, `HttpServletRequest#getRequestURI()` returns the URI provided by the container, **not necessarily the original external request-target at the gateway**. In WebFlux, `ServerHttpRequest#getURI().getRawPath()` also reflects data after passing through the proxy/container.

Therefore, when the contract specifies signing the **public raw path**, tests must observe multiple hops and prove the server receives the trusted representation of the signed path. Never rely on a method named "raw" and assume it faithfully reconstructs wire bytes.

### 2.2. Distinguishing Path, Query, Authority, and Fragment

- `/public/v1/payments` is the **path**.
- `?mode=preview` is the **query**; path and query may be separate lines in canonical form.
- `Host`, scheme, and port belong to authority/origin; signing them requires explicit rules for proxies and forwarded headers.
- `#fragment` is never transmitted in an HTTP request-target, so it cannot be a server-signed field unless the application embeds it elsewhere.
- In HTTP/2, the `:path` pseudo-header carries both path and query; HTTP/1.1 typically uses origin-form request-target. Proxies may translate between versions, but must not alter the signed request's meaning.

A test mutating only the query does not replace a path-ambiguity test; a test mutating only the path does not replace canonical body/header tests.

## 3. Threat Model: Verify A, Execute B

~~~mermaid
flowchart TD
    A[Client signs public path A] --> B[Gateway / reverse proxy]
    B --> C{Path handling per hop}
    C -->|Unchanged / clear contract| D[Verifier signs exact A]
    C -->|Decoded or normalized differently| E[Verifier sees A or alias of A]
    D --> F[Route matching + authorization]
    E --> G{Which route does handler run?}
    G -->|B differs from A| H[Path confusion / bypass risk]
    G -->|A remains bound| F
    F --> I[Run handler only if authn and authz pass]
~~~

Common security breakpoints:

1. **Broken signature binding:** client signs path A, verifier omits path from canonical request, so MAC still matches when switched to path B.
2. **Cross-layer normalization mismatch:** HMAC checks one path, Spring Security matcher checks another, and the controller routes on a third.
3. **Gateway rewrite loses evidence:** service signs the internal path while the client signs the public path, or trusts client-spoofed `X-Original-URI`.
4. **Route bypass:** a path alias misses the HMAC-protected security matcher yet matches the business handler.
5. **Authorization mismatch:** principal has access to resource A, while path decoding causes the controller to access resource B.
6. **Double decoding:** `%252F` or `%252e` gets decoded across multiple hops, turning literal percent escapes into slashes/dot segments after the verifier checked the signature.
7. **Dangerous fallback:** a request failing to match the protected chain falls through to `permitAll` or a fallback route executing the same operation.

The testing goal is not to prove every path variant returns 401; the goal is to prove **no path exists where signed data, executed route, and access permissions contradict one another**.

## 4. Locking Down the Path-Signing Contract Before Writing Assertions

### 4.1. Contract A: Signing the Raw Public Path

An illustrative `HMAC-V1`:

~~~text
HMAC-V1
<UPPERCASE_METHOD>
<PUBLIC_RAW_PATH>
<PUBLIC_RAW_QUERY_OR_EMPTY>
<KEY_ID>
<TIMESTAMP_UTC>
<NONCE>
<LOWERCASE_HEX_SHA256_EXACT_BODY_BYTES>
~~~

Lines joined with LF, UTF-8 encoded, no trailing LF. Signature:

~~~text
signature = Base64(
    HMAC-SHA256(secret, UTF8(canonicalRequest))
)
~~~

In raw mode:

~~~text
A = /public/v1/payments
B = /public/v1/refunds
C = /public//v1/payments

canonical(A) != canonical(B)
canonical(A) != canonical(C)
~~~

If you keep A's signature and send B or C to a verifier enforcing the same contract, the MAC becomes invalid. However, if C is rejected by the server/parser **before** the verifier, HTTP 400/404 can also be expected behavior; verify zero side effects and zero bypasses.

### 4.2. Contract B: Signing a Canonical or Logical Path

Some architectures intentionally sign a logical route ID or canonical path:

~~~text
raw public path
    → strict parse + policy-defined normalization
    → canonical path or logical route ID
    → HMAC field
~~~

Under this model, `/public/v1/payments` and `/public/v1/payments/` **might** map to the same canonical path if the contract defines them as valid aliases and the router treats them as the same operation. Then 2xx can be correct for both with the same MAC, **but only if authorization, resource mapping, and handler behavior are also equivalent**.

Conversely, if normalization maps `/public/v1/admin` to the same route ID as `/public/v1/payments`, the system has conflated two resources; that is a logic/trust-boundary flaw, not a canonicalization optimization.

**Never automatically decode and re-encode paths just to "make tests pass."** Every normalization rule must be versioned in the contract, specifying handling for `%2F`, `%5C`, dot segments, casing, Unicode, trailing slashes, matrix params, and hop ordering.

### 4.3. Contract Must Align Between Verifier and Router

An invariant can be expressed as:

~~~text
If a request is accepted:
  signed_operation(request) == effective_routed_operation(request)
  AND authenticated_principal mayAccess(effective_routed_resource)
~~~

In raw mode, mapping from the signed public path to an internal handler may rely on gateway + route policy. In logical mode, a route ID is trustworthy only if the source determining the route is protected and its handler mapping cannot silently diverge.

Never trust client-supplied `X-Internal-Route-Id` or `X-Original-URI` as an authenticated route ID. When using gateway metadata, ingress must strip/overwrite client headers, the channel to the service must be authenticated, and the service must verify consistency between the original target and internal handler.

## 5. Key Path-Ambiguity Matrix

The table below lists **test inputs**, not claims that every HTTP stack accepts each URI form. Expected outcomes must be defined per your contract, proxy config, and router:

| Group | Variant vs `/public/v1/payments` | Security question |
|---|---|---|
| Valid path swap | `/public/v1/refunds` | Can a payments signature be reused against refunds? |
| Trailing slash | `/public/v1/payments/` | Does router treat it as an alias or distinct route? |
| Double slash | `/public//v1/payments` | Does proxy collapse `//` before verifier while handler disagrees? |
| Dot segment | `/public/v1/./payments` | Which layer strips `./`? |
| Parent segment | `/public/v1/payments/../admin` | After normalization, does it cross route boundaries? |
| Encoded dot | `/public/v1/%2e/payments` | Where is `%2e` decoded to `.`? |
| Encoded dot-dot | `/public/v1/payments/%2e%2e/admin` | Does it alias to `/public/v1/admin`? |
| Encoded slash | `/public/v1/payments%2Fadmin` | Is `%2F` part of a segment or a path separator? |
| Encoded backslash | `/public/v1/payments%5Cadmin` | Does any layer treat backslash as a separator? |
| Literal backslash | `/public/v1/payments\admin` | Do HTTP stack, WAF, and router handle it uniformly? |
| Double-encoded slash | `/public/v1/payments%252Fadmin` | Does double decoding occur before the handler? |
| Percent-encoding case | `%2f` vs `%2F` | Does raw mode preserve bytes; how does canonical mode normalize? |
| Path parameters | `/public/v1/payments;role=admin` | Does any layer strip everything after `;`? |
| Query differences | `/public/v1/payments?mode=admin` | Is query signed separately? Never conflate with path |
| Case-sensitive path | `/Public/v1/payments` | Do matcher and router share casing rules? |
| Unicode path | NFC/NFD Unicode or percent-encoded UTF-8 | Do layers share normalization/charset? |
| Empty/repeated segments | `/public/v1//payments/` | Is there a route bypass via aliasing? |
| Malformed percent escape | `/public/v1/%ZZ/payments` | Rejected consistently at which layer? |
| Encoded percent | `/public/v1/%252e%252e/admin` | Does multi-decoding enable traversal? |
| Path prefix overlap | `/public/v1/payments-admin` | Does a prefix matcher match unintended routes? |
| HTTP/2 ↔ HTTP/1.1 | `:path` translated to request-target by gateway | Does protocol translation alter normalization? |

**Tests must be split into two categories**:

- **Category 1 — swap to another valid protected path that still reaches the HMAC verifier:** proves **MAC binds the path**. For example, payments → refunds, where both routes exist, both require HMAC, and timestamp/key/nonce are valid. With the old signature, expect 401.
- **Category 2 — ambiguous/malformed paths:** may be blocked prior to the verifier (400/404) or normalized per contract. The core expectation is **no bypass, no wrong handler executed, no authorization violation**, rather than forcing every variant to return 401.

### 5.1. Why Are Encoded Slashes Dangerous?

`/public/v1/payments%2Fadmin` may be parsed by one layer as a single segment `payments%2Fadmin` and decoded by another into two segments `payments/admin`. If the security matcher checks prefixes differently from the router, requests can land under unintended policies. Mitigation is usually **rejecting encoded slashes on routes that do not support them** or enforcing uniform canonicalization/matching across all hops.

### 5.2. Why Test Path Parameters and Matrix Variables?

Some HTTP stacks handle text after a semicolon in paths using special rules; one layer may preserve `;role=admin` while another strips it before routing. If the verifier signs the full path while authorization checks the stripped path—or vice versa—the contract can break. On APIs that do not use matrix variables, **rejecting `;` on signed routes** can be a simple, safe choice.

### 5.3. Do Not Confuse `+` in Paths with Form/Query Encoding

`+` is often decoded as space in `application/x-www-form-urlencoded`, yet there is no universal rule that "every plus in a URL path is a space." Never arbitrarily apply form `URLDecoder` to normalize paths. If the contract permits percent-encoded paths, define a dedicated path parser and encoder.

## 6. Determining Expected Outcomes at Each Layer

| Request / test condition | Illustrative HTTP status | Minimum conditions |
|---|---|---|
| Valid path, MAC/key/time/nonce valid, authorized | API 2xx | Handler executes right operation, single side effect |
| Swapped to **another valid protected path**, old MAC | **401** | No handler/side effect; confirm MAC failure |
| Malformed path, policy-forbidden encoded slash | **400** or **404** per route/container | Never falls into an out-of-policy handler |
| Valid path alias in canonical mode | May be 2xx | Only when alias genuinely shares operation/permissions |
| Path alias reaches different resource with valid MAC | **Must never be accepted** | Route-binding bug if 2xx |
| Valid MAC for path B yet principal lacks permission on B | **403** | Authentication succeeded, authorization denied |
| Out-of-window timestamp | **401** | Do not misclassify as path mismatch |
| Previously claimed nonce | **401** | Replay blocked across replicas |
| Revoked/non-existent key | **401** | Never try other keys to rescue MAC |
| Key/nonce store unavailable | **503** per contract | Fail closed, handler never runs |
| Body too large | **413** | No unbounded buffering prior to verification |

A test returning 401 **does not prove** the verifier checked the path: it could be an expired timestamp or nonce replay. A test returning 404 **does not prove** an ambiguous URL is safe: a proxy might route it differently in production configs. During tests, observe **which route matched, which filter ran, the internal reason, and whether any side effects occurred**.

HTTP 401 should carry `WWW-Authenticate` per contract. The `HMAC` scheme shown in examples is an API-specific choice, not a mechanism automatically provided by Spring Security. Public responses must not reveal expected MACs, secrets, sensitive canonical bytes, or key-enumeration details.

## 7. Fixture Design: Holding Non-Path Factors Constant

An effective server fixture for this lesson requires:

| Component | Configuration | Why |
|---|---|---|
| Test secret | Synthetic shared secret only, no real credentials | Stable key for signer/verifier |
| Key ID | One active, valid key | Key errors will not mask path errors |
| Server clock | `Clock.fixed(...)` | Prevents timestamps from expiring mid-run |
| Timestamp | Inside the clock fixture's window | Avoids mixing freshness rejections |
| Nonce | Fresh for every negative test | Avoids mixing replay rejections |
| Nonce store | Atomic fake for unit tests, real Redis for multi-replica | Clear state and boundaries per test |
| Protected routes | At least both payments and refunds require HMAC | Path mutations still enter the verifier |
| Authorization | Test principal holds baseline permissions | Separates MAC mismatch from 403 |
| Gateway | Production-like rewrite/trust profile | Catches multi-hop decoding bugs |
| Business spy | Counts invocations and side effects | Proves rejection occurred before handler |

**Keep the two test categories separated into distinct fixtures.** The "MAC binds path" test changes `/public/v1/payments` to another *valid, protected* endpoint. The "ambiguous path does not bypass" test sends encodings/dot segments that may be rejected at the gateway or security layer; assert on routing/handlers rather than one rigid status code.

~~~text
Test A precondition:
  signPath   = "/public/v1/payments"
  actualPath = "/public/v1/refunds"
  nonce      = fresh for THIS test
  signature  = HMAC(secret, canonical(signPath, ...))
  request sent with actualPath + original signature

Expected:
  401 from the protected security chain
  refundHandler not called
  paymentHandler not called
  nonce not claimed if claim happens after valid MAC
~~~

### 7.1. Avoiding False Positives from Replay

If a positive test sends path A with nonce N first, and a negative test then sends path B **reusing nonce N**, the 401 may come from replay. Therefore:

1. Every negative case uses a **previously unclaimed nonce**.
2. Compute the signature for path A using that fresh nonce.
3. Change only **`actual request path`** to B without re-signing.
4. Keep key/clock/body/method/other headers unchanged and valid.
5. If internal audit hooks exist, confirm MAC mismatch occurs before nonce claim; never expose this detail in HTTP responses.

Never reset a nonce store shared with production. Test fixtures must use isolated namespaces and independent teardown; parallel tests must not race over shared mutable fixtures.

## 8. Java 17: Building a Signer Under the Illustrative Raw-Path Contract

The following class is for testing and is not automatically the contract of every API. It hashes the exact body bytes received, places the raw path on a canonical line, and computes HMAC-SHA256. HTTP adapter tests must validate header format/length/count and forbid newlines inside canonical fields:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class PathHmacTestSigner {
    private PathHmacTestSigner() {}

    public static String canonical(
            String method, String publicRawPath, String publicRawQuery,
            String keyId, String timestamp, String nonce, byte[] rawBody)
            throws GeneralSecurityException {

        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(rawBody));
        return String.join("\n",
                "HMAC-V1",
                method,
                publicRawPath,
                publicRawQuery == null ? "" : publicRawQuery,
                keyId,
                timestamp,
                nonce,
                bodyHash);
    }

    public static byte[] sign(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    public static String signBase64(byte[] secret, String canonical)
            throws GeneralSecurityException {
        return Base64.getEncoder().encodeToString(sign(secret, canonical));
    }
}
~~~

Uses the `HMAC-V1` example from Section 4; canonical join has **no trailing LF**. Never convert `rawBody` to a String and re-serialize JSON before hashing. If the contract signs other headers (e.g., `Content-Type`), add them using the exact agreed representation.

### 8.1. Unit Test: Changing a Valid Path Invalidates the MAC

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import org.junit.jupiter.api.Test;

class PathHmacTestSignerTest {
    @Test
    void changingSignedPathChangesHmac() throws Exception {
        byte[] secret = "synthetic-contract-key-1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] body = "{\"amount\":125000}"
                .getBytes(StandardCharsets.UTF_8);

        String timestamp = "2026-11-28T10:00:00Z";
        String nonce = "nonce-path-mutation-001";

        String original = PathHmacTestSigner.canonical(
                "POST", "/public/v1/payments", "",
                "partner-a-v2", timestamp, nonce, body);
        String changed = PathHmacTestSigner.canonical(
                "POST", "/public/v1/refunds", "",
                "partner-a-v2", timestamp, nonce, body);

        byte[] signedMac = PathHmacTestSigner.sign(secret, original);
        assertTrue(MessageDigest.isEqual(
                signedMac, PathHmacTestSigner.sign(secret, original)));
        assertFalse(MessageDigest.isEqual(
                signedMac, PathHmacTestSigner.sign(secret, changed)));
    }
}
~~~

This test shows different HMAC inputs produce different MACs; **it does not yet prove the server verifier extracts the right path**. If signer and verifier share a bug omitting the path from canonicalization, positive tests still pass. You need an **independent golden vector** for canonical bytes plus HTTP tests through the security chain.

### 8.2. Unit Test for a Strict Path Policy

Some APIs expose only a handful of fixed public routes. **If the contract intentionally allows only plain ASCII paths without encoding**, pre-authentication allowlisting is straightforward to verify:

~~~java
import java.util.Set;

public final class StrictSignedPathPolicy {
    private static final Set<String> ALLOWED = Set.of(
            "/public/v1/payments",
            "/public/v1/refunds");

    private StrictSignedPathPolicy() {}

    public static boolean accepts(String publicRawPath) {
        return publicRawPath != null && ALLOWED.contains(publicRawPath);
    }
}
~~~

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;

class StrictSignedPathPolicyTest {
    @Test
    void rejectsAliasesNotPresentInTheContract() {
        assertTrue(StrictSignedPathPolicy.accepts(
                "/public/v1/payments"));
        assertFalse(StrictSignedPathPolicy.accepts(
                "/public/v1/payments/"));
        assertFalse(StrictSignedPathPolicy.accepts(
                "/public//v1/payments"));
        assertFalse(StrictSignedPathPolicy.accepts(
                "/public/v1/./payments"));
        assertFalse(StrictSignedPathPolicy.accepts(
                "/public/v1/payments%2Fadmin"));
        assertFalse(StrictSignedPathPolicy.accepts(
                "/public/v1/payments;role=admin"));
    }
}
~~~

This is only a **sample policy for two fixed paths**, not a full URI parser. For routes with path parameters or applications needing valid percent-encoding, design a dedicated parser/canonicalizer and test equivalence. Crucially, the policy must receive the public raw path **from a trusted source before normalization discards information**. If the container collapses `/public//v1/payments` to `/public/v1/payments` beforehand, this check cannot see the original variant; configure/verify at ingress or container level.

## 9. Integration Test: Mutating the Path **After Signing** over HTTP

To test the HTTP boundary, the fixture must expose both `POST /public/v1/payments` and `POST /public/v1/refunds`, **both requiring HMAC**, even if the gateway rewrites them to different internal routes. First sign for payments, then send the request to refunds keeping the exact same signature.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class PathBindingThroughGatewayIT {
    private final HttpClient client = HttpClient.newHttpClient();
    private final URI gatewayBase = URI.create("http://127.0.0.1:18080");
    private final byte[] secret = "synthetic-contract-key-1"
            .getBytes(StandardCharsets.UTF_8);

    private HttpResponse<String> send(
            String pathToSign, String actualPath, String nonce)
            throws Exception {

        byte[] body = "{\"amount\":125000}"
                .getBytes(StandardCharsets.UTF_8);
        // Real tests must stay synchronized with the server fixture Clock.
        String timestamp = Instant.now().toString();
        String canonical = PathHmacTestSigner.canonical(
                "POST", pathToSign, "", "partner-a-v2",
                timestamp, nonce, body);
        String signature = PathHmacTestSigner.signBase64(
                secret, canonical);

        HttpRequest request = HttpRequest.newBuilder(
                URI.create(gatewayBase.toString() + actualPath))
                .header("Content-Type", "application/json")
                .header("X-Key-Id", "partner-a-v2")
                .header("X-Timestamp", timestamp)
                .header("X-Nonce", nonce)
                .header("X-Signature", signature)
                .POST(HttpRequest.BodyPublishers.ofByteArray(body))
                .build();
        return client.send(request, HttpResponse.BodyHandlers.ofString());
    }

    @Test
    void changedProtectedPathFailsAuthentication() throws Exception {
        String nonce = UUID.randomUUID().toString();
        HttpResponse<String> response = send(
                "/public/v1/payments",
                "/public/v1/refunds",
                nonce);

        assertEquals(401, response.statusCode());
        // Test harness must also assert paymentSpy=0, refundSpy=0,
        // and that the security filter processed the request.
    }
}
~~~

`gatewayBase` illustrates a **test harness** gateway port, not a server auto-started by this snippet. In a real suite, it must target the proxy/test server configured with key/clock/nonce injection, paired with a **baseline** signing refunds and sending to refunds successfully per API. If refunds returns 404 because no route exists, a test expecting 401 will not prove path binding; ensure both routes exist and are protected.

**Timestamp note:** if the server uses `Clock.fixed`, do not send `Instant.now()` outside the window; supply the fixture timestamp instead. If the server uses a real clock, keep client and fixture synchronized. For negative cases, a fresh unused nonce is mandatory.

### 9.1. Keep Body/Headers Unchanged When Mutating the Path

A proper changed-path case alters only **`actualPath`**, keeping method, raw query, body bytes, signed headers, key ID, timestamp, and nonce matching the computed signature. If your HTTP client helper automatically re-signs requests after modifying the URI, the test turns into another valid case. Never call the signer after the mutation step.

### 9.2. Assert Both Handlers and Side Effects

~~~java
// Pseudocode inside integration test with spy fixtures and fake DB.
int beforePayments = paymentSpy.createCalls();
int beforeRefunds = refundSpy.createCalls();

HttpResponse<String> rejected = send(
        "/public/v1/payments",
        "/public/v1/refunds",
        "nonce-not-previously-claimed");

assertEquals(401, rejected.statusCode());
assertEquals(beforePayments, paymentSpy.createCalls());
assertEquals(beforeRefunds, refundSpy.createCalls());
verifyNoInteractions(paymentEventPublisher, refundEventPublisher);
~~~

When testing against a real database or broker, also verify written record counts, published messages, and downstream calls. If HTTP returns 401 yet the refund handler executed a refund, the test must fail: security must prevent side effects **before rejecting the request**.

## 10. Testing Ambiguous Paths Across Proxies and HTTP Stacks

A thorough test observes the entire path:

~~~text
Test client raw request target
    → edge gateway / WAF (input validation)
    → reverse proxy (rewrite / normalize / forwarded metadata)
    → HTTP container (URI parsing)
    → HMAC filter (signed public target)
    → Spring route matcher / handler mapping
    → authorization (resource/operation)
    → business handler
~~~

Tests may use a real gateway or a staging-equivalent container. For anomalous URIs, Java `HttpClient` or `URI.create` might normalize, escape, or reject **before sending**. Hence, **verify the actual request-target arriving at the first hop**; in an isolated test environment, use a low-level HTTP client capable of sending exact request targets. Never assume a Java String equals the bytes received by the gateway.

### 10.1. Designing Per-Hop Test Cases

| Test | Input/path | Primary assertion |
|---|---|---|
| Raw happy path | `/public/v1/payments` | Valid HMAC, correct route/permissions |
| Valid cross-route tamper | Sign payments, send to refunds | 401, neither handler executes |
| Double slash | `/public//v1/payments` | Reject/normalize per policy, no bypass |
| Dot segments | `/public/v1/./payments`, `/../` | Normalization layers behave stably and are verified |
| Encoded slash | `%2F` and `%2f` | No security discrepancy across WAF, verifier, router |
| Double decode | `%252F`/`%252e` | Signed literal path does not turn into another route |
| Semicolon | `;role=admin` | Field not stripped at one layer leaving another meaning for handler |
| Backslash | Literal `\` or `%5C` | Does not bypass security matcher via alternate separator |
| Malformed percent escape | `%ZZ` or trailing `%` in path | Explicitly rejected, no filter bypass |
| Trailing slash | `/payments/` | Matches contract, never falls into `permitAll` route |
| Unicode NFC/NFD | Distinct byte representations | Normalized/rejected per contract, no wrong resource access |
| HTTP/2 translation | `:path` through gateway | Does not alter signed operation |
| Client-supplied original URI | Forged `X-Original-URI` header | Ingress strips/overwrites, never trusts client value |
| Direct backend access | Bypassing gateway | Blocked safely by network/mTLS or service policy |

For each case, record **matched route ID**, **handler ID**, and **reason enum** in an internal test sink, without logging sensitive raw URIs in production. If rejected at the gateway, verify the gateway response and confirm the service **never received the request**. If it reaches the service, inspect the HMAC/security chain, route mapping, and side effects.

### 10.2. Testing Header Spoofing Through the Gateway

Client attempts to send:

~~~http
POST /public/v1/refunds HTTP/1.1
X-Original-URI: /public/v1/payments
X-Internal-Public-Target: /public/v1/payments
X-Internal-Route-Id: payments.create
X-Signature: <signature-valid-for-payments>
~~~

**Never accept** the payments signature just because an attacker added a header claiming the original request was payments. The gateway must strip/overwrite client metadata; only services accepting traffic over authenticated hops may trust gateway metadata, and they must still validate alignment between the original target, internal route, and operation.

If the gateway intentionally verifies HMAC at the edge instead of the service, it must issue a **protected** assertion to the backend bound to the actual target/operation; the backend must never trust an unauthenticated header string as verification proof.

### 10.3. Filter Coverage Testing: Every Alias Must Be Protected

A dangerous bug occurs when the security chain matches only the "clean" path:

~~~text
Security matcher: /public/v1/payments
Handler mapping:  /public/v1/payments or normalized alias

Ambiguous request reaches handler
while skipping the HMAC verifier.
~~~

Tests should include a route scanner or fixture confirming **every path that can reach a business handler falls under an explicit policy**. Default-deny or operation-based route matchers reduce risk. Avoid fallback `permitAll` rules for "unmatched" requests while allowing the router to execute business logic after another normalization pass.

## 11. Authentication, Authorization, Replay, and Key Rotation

**Authentication:** MAC fails because a signed path changed → generic 401 per contract (with appropriate challenge). Do not diagnose as body mismatch or wrong key without verifying the fixture.

**Authorization:** suppose a client creates a **valid** new signature for `/public/v1/refunds` using an active secret, yet the principal holds only `payments:write`. The request authenticates, then must receive **403 Forbidden** for lacking `refunds:write`. A valid HMAC does not automatically grant permissions on other routes/resources.

**Replay:** an old request with the same nonce and valid MAC can still be replayed. Nonces must be claimed **atomically** in a shared store after a valid signature. Changed-path tests must not reuse claimed nonces so they do not receive a "right status for the wrong reason" 401.

**Key rotation:** if a key is revoked, any path—even with a mathematically valid signature—must be rejected. During overlap, key IDs K1/K2 are accepted only per policy; never iterate over every secret looking for a matching signature. Path-binding tests use one stable active key, while key-lifecycle tests run separately.

**Proxy/tenant:** a route alias could inadvertently shift from `tenant A` to `tenant B`. Tenant identity used to build the principal must come from the verified key record, and the requested resource/tenant must pass authorization. Never blindly trust client-declared `X-Tenant-Id`, forwarded paths, or roles.

**Failure mode:** when the key store or nonce store is unavailable, the server fails closed (e.g., 503) rather than passing requests "to protect SLA"; internal metrics must separate system outages from credential rejections.

## 12. Property-Based Testing and Mutation Testing

To avoid relying solely on a handful of hardcoded URIs, build controlled generators for each group:

- Generate valid ASCII paths within protected routes; swap to a **different operation** while keeping the old MAC.
- Insert/remove slashes, trailing slashes, dot segments, encoded dots, and encoded slashes.
- Generate valid/invalid percent escapes, upper/lowercase encodings, and double encodings.
- Generate path segments with NFC/NFD Unicode, special characters, and near-limit lengths.
- Inject semicolon matrix variables or backslashes at varying positions.
- Generate variants mapping to the same logical operation **only when defined as equivalent by the contract**.

Properties to verify:

~~~text
P1: If raw path changes and raw-path contract does not define it as an alias:
    keeping original MAC => not authenticated.

P2: If input is rejected by policy before HMAC:
    handler never runs, with or without MAC.

P3: If contract defines two paths as equivalent:
    verifier, router, and authorization must resolve to the same operation/resource.

P4: If effective operation differs from signed operation:
    request cannot produce side effects.

P5: No public path can reach a protected business handler
    while bypassing the security filter.
~~~

**Mutation testing** is particularly valuable: temporarily modify the verifier to use an empty path, omit path from canonicalization, trust client-supplied `X-Original-URI`, or disable strict path policy. The test suite must turn red. If it stays green, it is merely asserting HTTP status codes without protecting the path-binding invariant.

## 13. Diagnosing Failing Tests

### 13.1. Valid Baseline Receives 401

Before suspecting path ambiguity, check:

1. Is the timestamp inside the server clock window, nonce fresh, and key active?
2. Do client and verifier match on HMAC version, LF separator, UTF-8 encoding, and secret?
3. Which raw path/query did the client actually send? Did a URI library normalize it pre-flight?
4. Did the gateway rewrite the public path to an internal path, and is the verifier reading the **trusted public target**?
5. Did the HMAC filter hash the raw body or re-serialize it, and sign the exact same headers?
6. Did duplicate headers, content encoding, or proxy-added/stripped signed headers alter canonicalization?

Draw conclusions from negative path cases only once the baseline fixture is verified sound.

### 13.2. Changed-Path Receives 2xx

This can be a severe flaw if the actual path executes a different operation:

1. Did the test sign **after mutating** `actualPath`? If so, the case is no longer negative.
2. Was the path accidentally omitted from the canonical string?
3. Is the verifier reading the path from an untrusted internal header or route constant?
4. Did the security matcher skip a path alias that the handler still accepts?
5. Did the gateway normalize `actualPath` to `signedPath`? If that is a **contract-permitted alias**, verify same operation; otherwise, policy must reject.
6. Do the handler and authorization use the same path decoding and effective resource?
7. Did any side effect execute before the authentication exception was raised?

### 13.3. Ambiguous Path Receives 400 or 404

This **can be a good outcome**, yet verify:

- Exactly which hop the request reached and where it was rejected.
- No internal retry/fallback routed it to another endpoint.
- Zero handlers or downstream calls were triggered.
- No dangerous divergence across HTTP/1.1 ↔ HTTP/2, percent-encoding variants, or proxy configs.

For diagnostics, logs/traces should use gateway/service-trusted correlation IDs, route templates, and bounded reason enums. **Never log secrets, full signatures, bodies containing PII, or sensitive raw queries**. When inspecting raw request-target bytes, use synthetic fixtures in an isolated test environment and retain evidence according to access/retention policy.

## 14. CI and Staging Implementation Checklist

- [ ] Contract specifies raw public path, canonical path, or logical route ID; version, encoding, and alias/normalization policy.
- [ ] Independent HMAC golden vector covers the path; tests ensure signer and verifier do not both omit the path.
- [ ] Two **protected** routes exist to test signing A and sending to B without re-signing.
- [ ] Valid timestamp, active key, and fresh nonce per negative case; never confuse replay 401 with MAC mismatch.
- [ ] Ambiguity tests cover trailing slash, `//`, dot/parent segments, `%2F`, `%2e`, `%252F`, backslash, semicolon, Unicode, and malformed percent escapes.
- [ ] Each variant has contract-defined expected behavior (reject or valid alias), without forcing everything to 401.
- [ ] Actual request-target observed at the right hop; Java URI/HTTP clients can normalize pre-flight.
- [ ] Gateway strips/overwrites spoofed original-target metadata, authenticates service communication, and maintains trusted route mapping.
- [ ] Security matcher, verifier, router, and authorization share operation/resource semantics, with no `permitAll` fallback.
- [ ] HMAC is never skipped when an alias path misses a matcher; handlers never run before authentication.
- [ ] Assert HTTP status, matched route/handler ID, and **zero side effects** across all rejection cases.
- [ ] Validly signed request lacking permission to route B receives 403, not 401.
- [ ] Replay, key rotation/revocation, and store outage are tested independently to avoid false positives in path tests.
- [ ] Property-based/mutation tests detect regressions if path binding is disabled.
- [ ] CI runs unit/vector + Spring Security integration tests; staging tests real proxies, HTTP version transitions, and multiple replicas as needed.
- [ ] Logs/metrics omit secrets, raw MACs, and unverified high-cardinality identifiers.

## 15. Conclusion

**Path ambiguity testing** verifies far more than "changing the URI breaks the MAC." It enforces consistency across the entire pipeline—**client → gateway → HTTP parser → HMAC verifier → security matcher → router → authorization**—regarding **the signed path and the executed operation**. A validly signed path must never be redirected to a different resource; an ambiguous path must never become a shortcut past the security filter.

An effective approach combines **negative cases swapping to another valid protected path** to prove HMAC protects the path, with an **ambiguity variant suite** to catch inconsistent decoding, normalization, or rewrites. Every case must check both status codes and side effects while isolating timestamps, nonces, key rotation, and authorization. Only when these invariants hold across proxies, frameworks, and HTTP versions does the system truly protect the exact resource the client signed.
