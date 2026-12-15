# Changed query test: testing query modification after HMAC signing

## 1. Objectives and risks to verify

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, an HTTP request is authenticated via **HMAC with a shared secret** and a **canonical request** agreed upon by client and server. Signed data may include method, URI, headers, and/or body digest. The server must verify the signature, protect against replay via timestamp/nonce, manage key rotation, validate paths through proxies/gateways, and separate **authentication** from **authorization**.

The **Testing HMAC** chapter turns these guarantees into regression-catching tests. The **Changed query test** focuses on the question:

> If the client signs the original URL query, but the query is modified before reaching the verifier while **the signature is not recomputed**, does the system detect and reject the request?

For example, the client intends to call:

~~~http
POST /public/v1/payments?account=A123&mode=preview HTTP/1.1
Host: api.example.test
X-Key-Id: partner-a-v3
X-Timestamp: 2026-11-28T03:30:00Z
X-Nonce: 4f159a74-69c8-41da-b33c-e545a83537f2
X-Signature: <signature-for-original-query>
Content-Type: application/json

{"amount":125000,"currency":"VND"}
~~~

An attacker or misconfigured proxy alters the query to:

~~~http
POST /public/v1/payments?account=B999&mode=execute HTTP/1.1
X-Key-Id: partner-a-v3
X-Timestamp: 2026-11-28T03:30:00Z
X-Nonce: 4f159a74-69c8-41da-b33c-e545a83537f2
X-Signature: <signature-for-original-query>
~~~

If the HMAC contract **protects the query**, the verifier must reject the altered request. If it still processes a payment for `account=B999`, the server may be omitting the query from the canonical string, extracting a different query than the controller processes, canonicalizing ambiguously, or executing business logic before verification.

**Crucial precondition:** HMAC only detects changes in fields **actually included in the signing contract**. If an API intentionally omits the query from signing, tests cannot expect HMAC to block query edits; in that case, re-evaluate the risk and enforce integrity/authorization on parameters affecting resources or privileges.

After this lesson, learners can:

1. Build **positive tests** for valid query requests and **negative tests** that modify the query while keeping the HMAC unchanged.
2. Distinguish signing the **raw query** from signing a normalized **canonical query**; determine expected behavior for reordering, encoding, and duplicate parameters.
3. Write Java/JUnit test vectors and integration tests sending real requests through a gateway/proxy.
4. Assert 401 and **zero side effects**, rather than inspecting only the response status code.
5. Cover timestamp/nonce, key rotation, route mapping, and authorization without polluting query-tampering test outcomes.

## 2. The canonical request contract is the test oracle

There is no single HTTP HMAC standard automatically covering every API. Before writing assertions, tests must know **the exact bytes signed**. For example, the illustrative `HMAC-V1` contract specifies:

~~~text
HMAC-V1
<UPPERCASE_HTTP_METHOD>
<PUBLIC_RAW_PATH>
<PUBLIC_RAW_QUERY_OR_EMPTY>
<KEY_ID>
<UTC_TIMESTAMP>
<NONCE>
<LOWERCASE_HEX_SHA256_OF_BODY_BYTES>
~~~

Canonical string for the first request:

~~~text
HMAC-V1
POST
/public/v1/payments
account=A123&mode=preview
partner-a-v3
2026-11-28T03:30:00Z
4f159a74-69c8-41da-b33c-e545a83537f2
<64-hex-chars-of-body-sha256>
~~~

Signing process:

~~~text
bodyDigest = lowercaseHex(SHA256(exactBodyBytes))
canonical  = UTF8(joinWithLF(signedFields, bodyDigest))
signature  = Base64(HMAC-SHA256(sharedSecret, canonical))
~~~

The server must reconstruct the **exact contract** and compare MACs using an appropriate byte comparison such as `MessageDigest.isEqual`. Key ID is merely a **lookup hint** prior to MAC verification; it is not yet an authenticated identity.

When changing `account=A123` to `account=B999`:

~~~text
canonicalOriginal != canonicalChanged
HMAC(secret, canonicalOriginal) != HMAC(secret, canonicalChanged)
~~~

This holds with overwhelming probability by the properties of HMAC-SHA256. Tests must transmit `canonicalChanged` on the wire while keeping the signature computed from `canonicalOriginal` to detect verifiers that fail to bind the query.

### 2.1. Which query is the signed query?

| Component | Role | Example |
|---|---|---|
| Public raw path | Path visible to the client | `/public/v1/payments` |
| Raw query | Query bytes in the request target, **excluding `?`** under the sample contract | `account=A123&mode=preview` |
| Parsed query map | Business structure after parsing | `account -> A123`, `mode -> preview` |
| Internal route | Path seen by the service after rewrite | `/payments` |
| Fragment | Exists client-side only, never transmitted in HTTP request target | `#section` |

If a gateway rewrites the public path to an internal path, the service must obtain the signed public target from a trusted source or use an agreed logical route identifier. **Never trust client-sent `X-Original-URI` or `X-Forwarded-*` headers as truth**, since attackers control those values. Ingress must sanitize internal metadata, protect each hop, and verify route mappings in the service.

### 2.2. Distinguishing two common query contracts

**Contract A — sign raw query:** sign the original query representation from the HTTP request target reliably observed at verification:

~~~text
q1 = account=A123&mode=preview
q2 = mode=preview&account=A123

q1 != q2
=> reusing q1's MAC to send q2 must be rejected.
~~~

**Contract B — sign canonical query:** parse according to fully defined rules, normalize encoding and ordering, then sign the canonical representation:

~~~text
q1 = account=A123&mode=preview
q2 = mode=preview&account=A123

canonicalQuery(q1) == canonicalQuery(q2)
=> both may be accepted if client, verifier, and handler
   interpret parameters identically and the contract allows it.
~~~

Never assume solely from the name "Changed query" that **reordering** must always fail HMAC. Tests must follow the contract. However, **modifying a protected value** such as `account=A123` → `account=B999` must still cause a MAC mismatch unless canonicalization explicitly equates them.

## 3. Threat model: changing query can alter the action

Queries do more than filter data. Many APIs use queries to choose tenant, resource, privilege, or execution mode:

| Query | Example modification | Risk if query is unsigned or misinterpreted |
|---|---|---|
| `account`/`tenant` | `A123` → `B999` | Accesses another tenant's resources |
| `mode` | `preview` → `execute` | Escalates from preview to write operation |
| `amount` | `100` → `1000` | Alters monetary amount/business limits |
| `redirect_uri` | Intended domain → attacker domain | May redirect data/tokens improperly depending on flow |
| `includeDeleted` | `false` → `true` | Expands readable dataset |
| `page`/`limit` | `20` → `1000000` | Induces heavy load; may bypass quotas |
| `resourceId` | One resource → another resource | Breaks object-level authorization binding |

If a query parameter influences business semantics, it must be protected by the signing contract or enforced by sufficiently strong authentication/authorization; never trust it merely because method and body are signed.

Notably, **valid HMAC is not a blank check to access any resource**. With a freshly re-signed query using a valid secret, the client must still receive **403 Forbidden** if it does not own the resource or lacks required authorities. Changed query tests verify *integrity*; authorization tests verify *permissions*.

## 4. Proper positive and negative test structure

### 4.1. Positive test: keep query unchanged

~~~text
Q_original = "account=A123&mode=preview"
S_original = HMAC(secret, canonical(method, path, Q_original, ...))

send HTTP request:
  actual_query = Q_original
  signature    = S_original

Expected:
  authentication succeeds if key/time/nonce are valid
  authorization decides the resource
  expected handler is called according to API contract
~~~

A passing baseline proves fixture, secret, clock, route, and signature align. Yet **a passing baseline alone does not prove the query is protected**: a verifier that drops the query will still accept the request if both signer and verifier omit the query.

### 4.2. Negative test: sign query A, send query B

~~~text
Q_original = "account=A123&mode=preview"
Q_changed  = "account=B999&mode=execute"
S_original = HMAC(secret, canonical(method, path, Q_original, ...))

send HTTP request:
  actual_query = Q_changed
  signature    = S_original   // DO NOT re-sign query B

Expected:
  401 authentication failure per API policy
  no authenticated principal, no controller side effect
  nonce is not claimed if policy claims only after valid signature
~~~

**Common test mistake:** calling `signRequest()` **after mutating the query**. Doing so produces a fresh MAC matching query B, turning the negative case into a valid request. Tests must intentionally preserve A's signature while altering **only the field under test**.

### 4.3. Avoiding timestamp and nonce interference

If the positive test runs first and the negative test **reuses the same nonce**, the second request can be rejected for replay even if the verifier omits the query from canonicalization. Such a test **does not prove** query tampering was detected.

Solution:

1. The negative test uses a **fresh, unclaimed nonce**, computing the signature over **Q_original** with that fresh nonce; after signing, alter only `actual_query`.
2. Tests use `Clock.fixed` on the server or generate current timestamps within the window.
3. Key is seeded active, secret is valid, body/method/path/headers are unchanged, and nonce store is operational.
4. In unit tests of the verifier, observe explicit `SIGNATURE_INVALID` or use a spy confirming **no nonce claim** occurs on an invalid MAC, if that matches the design order.
5. External HTTP tests may observe only a generic 401; attribute query mismatch using controlled fixtures and privileged test telemetry, never via public error bodies.

**Never reset the production nonce store to "fix" a test.** In isolated test environments, give each case its own namespace/fixture and clean up afterward.

## 5. Query mutation variants to test

A suite that only swaps `mode=preview` to `mode=execute` is a good start, yet misses common canonicalization bugs.

| Case | Signed query | Actual sent query | Expectation if signing **raw query** |
|---|---|---|---|
| Change value | `mode=preview` | `mode=execute` | Invalid MAC |
| Add parameter | `account=A123` | `account=A123&debug=true` | Invalid MAC |
| Remove parameter | `account=A123&mode=preview` | `account=A123` | Invalid MAC |
| Rename key | `account=A123` | `accountId=A123` | Invalid MAC |
| Reorder | `a=1&b=2` | `b=2&a=1` | Invalid MAC in raw mode |
| Duplicate key | `role=user` | `role=user&role=admin` | Invalid MAC; handler must not pick a non-contract value |
| Change encoding | `q=hello%20world` | `q=hello+world` | Invalid MAC if raw bytes differ |
| Percent-encoding case | `path=%2Fhome` | `path=%2fhome` | Invalid MAC if raw mode preserves encoding |
| Empty value difference | `flag=` | `flag` | Invalid MAC if contract distinguishes |
| Drop query | `x=1` | No query | Invalid MAC |
| Delimiter encoding | `x=1%26y%3D2` | `x=1&y=2` | Invalid MAC; different parameter structure |
| Unicode encoding | `name=%C3%A9` | Alternative representation of same char after parsing | Invalid MAC if wire representation differs |
| Fragment | `x=1` | Client URL adds `#part` | Must not expect invalid MAC solely from fragment, since fragment is not sent in request target |

**In canonical query mode**, the table shifts: some cases like parameter reordering may be valid if sorting and duplicate-parameter rules are clearly defined. Build a **separate expectation table** for canonical mode; never weaken the verifier to pass arbitrary variants just to make raw-mode tests green.

### 5.1. Common sources of ambiguity

**Parameter order.** `a=1&b=2` and `b=2&a=1` are typically equivalent when a handler reads a map, yet **differ as raw strings**. If the contract normalizes and sorts by key, also define ordering when keys collide.

**Duplicate parameters.** `role=user&role=admin` may be read by a framework as the first value, last value, a list, or an error; a verifier calling `getParameter("role")` while the handler reads a list enables **HTTP parameter pollution**. Prefer rejecting duplicates on single-value parameters or canonicalizing the **entire value collection** consistently.

**Percent encoding.** `%2F` vs. `/` or `%20` vs. `+` may be interpreted equivalently by some parsers in certain contexts yet differ byte-for-byte. If normalizing, specify decode passes, hex uppercase/lowercase, allowed characters, and handling of invalid percent-escapes.

**Unicode.** Unicode NFC/NFD forms look identical yet differ in bytes. If applying canonical Unicode normalization, apply the exact agreed standard on both sides; if signing raw query, never normalize implicitly on one side only.

**Absent query vs. empty query.** `/path` and `/path?` can yield `rawQuery=null` or `rawQuery=""` depending on the library. The sample contract maps `null` to empty string; if distinguishing the two is required, add an explicit marker to the canonical string and test it separately.

**The `#` character** in a client URL denotes a fragment and is not part of the HTTP request target. If a literal `#` is needed in a query, encode it properly (e.g., `%23`) and test the actual wire request.

**A shared canonicalization bug in both signer and verifier.** If tests reuse the server's helper to sign requests, both may drop the query while positive tests still pass. Use independent test vectors or hardcoded expected MACs from another implementation to catch contract errors.

## 6. Java 17+ example: signing the query and mutating after signing

The following Java code implements the **illustrative HMAC-V1 contract**: body SHA-256, raw query, key ID, timestamp, and nonce. Values must already pass syntax/length validation per contract before entering the canonical string; specifically forbid newlines and control characters in LF-delimited fields.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class QueryHmacTestSigner {
    private QueryHmacTestSigner() {}

    public static String canonical(
            String method, String publicRawPath, String publicRawQuery,
            String keyId, String timestamp, String nonce, byte[] body)
            throws GeneralSecurityException {

        String digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
        return String.join("\n",
                "HMAC-V1",
                method,
                publicRawPath,
                publicRawQuery == null ? "" : publicRawQuery,
                keyId,
                timestamp,
                nonce,
                digest);
    }

    public static byte[] sign(
            byte[] secret, String canonical)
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

To test query mutation at the algorithm level, the test below computes a signature over canonical A and then mutates the query in canonical B:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import org.junit.jupiter.api.Test;

class ChangedQueryHmacUnitTest {

    @Test
    void changingSignedQueryInvalidatesOriginalMac() throws Exception {
        byte[] secret = "secret-for-testing-only"
                .getBytes(StandardCharsets.UTF_8);
        byte[] body = "{\"amount\":125000}".getBytes(StandardCharsets.UTF_8);
        String nonce = "fresh-nonce-0001";
        String timestamp = "2026-11-28T03:30:00Z";

        String canonicalA = QueryHmacTestSigner.canonical(
                "POST", "/public/v1/payments",
                "account=A123&mode=preview",
                "partner-a-v3", timestamp, nonce, body);

        byte[] macFromA = QueryHmacTestSigner.sign(secret, canonicalA);

        String canonicalB = QueryHmacTestSigner.canonical(
                "POST", "/public/v1/payments",
                "account=B999&mode=execute",
                "partner-a-v3", timestamp, nonce, body);

        assertTrue(MessageDigest.isEqual(
                macFromA, QueryHmacTestSigner.sign(secret, canonicalA)));
        assertFalse(MessageDigest.isEqual(
                macFromA, QueryHmacTestSigner.sign(secret, canonicalB)));
    }
}
~~~

The algorithm test above confirms the **MAC changes when the signed input changes**. It **does not prove the HTTP verifier extracts the query properly**. Two calls to the same helper signer also do not replace an independent test vector. A trustworthy suite needs the integration tests below plus at least one vector with an expected signature computed by an independent implementation.

### 6.1. Why comparing HMACs alone is not enough

A verifier might have this bug:

~~~java
// WRONG: drops the actual query in the canonical string.
String canonical = method + "\n" + path + "\n" + "" + "\n" + bodyDigest;
~~~

`HMAC(secret, canonicalA) != HMAC(secret, canonicalB)` still passes because the test never calls the verifier. **Changed query integration tests** must send HTTP requests into the real security chain and confirm the request is rejected before the controller.

## 7. Integration test through HTTP/gateway keeping the signature unchanged

The test environment should have:

- A real client capable of controlling **raw request target**, headers, and body bytes.
- A real gateway/reverse proxy or staging-equivalent configuration capable of rewriting the public path to an internal route.
- The service running the HMAC filter/verifier, key store/nonce store, and Spring Security authorization as in production.
- An active test key and dummy secret, fixed/synchronized clock, and isolated nonce namespace for tests.
- Spies or a test database to confirm **zero side effects** on rejected requests.

For instance, the external endpoint is `/public/v1/payments`; the gateway routes to `/payments`. The contract signs **public raw path/query**. In the JUnit 5 code below, `proxyBase` must be provided by the test harness (e.g., mapped port of the test proxy); do not call the service directly:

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

class ChangedQueryThroughProxyIT {
    private final HttpClient client = HttpClient.newHttpClient();
    private final URI proxyBase = URI.create("http://127.0.0.1:18080");
    private final byte[] testSecret =
            "secret-for-testing-only".getBytes(StandardCharsets.UTF_8);

    private HttpResponse<String> send(
            String signedQuery, String actualQuery, String nonce)
            throws Exception {

        String path = "/public/v1/payments";
        String keyId = "partner-a-v3";
        // In a real suite, obtain from a Clock synchronized with the verifier.
        String timestamp = Instant.now().toString();
        byte[] body = "{\"amount\":125000,\"currency\":\"VND\"}"
                .getBytes(StandardCharsets.UTF_8);

        String canonical = QueryHmacTestSigner.canonical(
                "POST", path, signedQuery,
                keyId, timestamp, nonce, body);
        String signature = QueryHmacTestSigner.signBase64(
                testSecret, canonical);

        // Only the transmitted URL uses actualQuery; signature still signs signedQuery.
        URI target = URI.create(
                proxyBase.toString() + path + "?" + actualQuery);
        HttpRequest request = HttpRequest.newBuilder(target)
                .header("Content-Type", "application/json")
                .header("X-Key-Id", keyId)
                .header("X-Timestamp", timestamp)
                .header("X-Nonce", nonce)
                .header("X-Signature", signature)
                .POST(HttpRequest.BodyPublishers.ofByteArray(body))
                .build();

        return client.send(request, HttpResponse.BodyHandlers.ofString());
    }

    @Test
    void originalQueryIsAcceptedButChangedQueryIsRejected() throws Exception {
        String original = "account=A123&mode=preview";
        String changed = "account=B999&mode=execute";

        // Independent nonce for baseline so it does not trigger replay on negative case.
        HttpResponse<String> baseline = send(
                original, original, UUID.randomUUID().toString());
        assertEquals(200, baseline.statusCode());

        HttpResponse<String> tampered = send(
                original, changed, UUID.randomUUID().toString());
        assertEquals(401, tampered.statusCode());

        // Add assertion: no new payment created for account B999.
        // And verifier reason/signature check must align with policy.
    }
}
~~~

`200` holds only if the test API specifies 200 on success; resource-creating APIs may return 201 or another code. In real execution, the `account=A123` fixture must hold permissions, and body/nonce/key/timestamp must all be valid. Inject/fix a `Clock` or use a synchronized time source so tests do not flake over time. In HTTP clients, `URI.create` and proxies can interpret/normalize URIs: **for percent-encoding, duplicate query, and unusual URL cases, inspect the raw request target on the wire**, using a driver capable of byte-level control when needed.

### 7.1. Negative cases must not be masked by replay

In the example above, the signature for the tampered request is computed **before** mutating the URL, using a fresh nonce. Never send a valid request with the **same nonce** beforehand. Under a policy that stores nonces after HMAC matches, an invalid signature does not trigger a nonce claim. If a system intentionally checks in another order, document the expected outcome and corresponding internal reason; the goal remains proving **MAC mismatched because of the query** rather than merely replay.

### 7.2. Assert side effects, not just HTTP status

Example test with a repository spy or test database:

~~~java
// Pseudocode: inside an integration test with paymentRepository and publisher.
long before = paymentRepository.count();

HttpResponse<String> response = send(
        "account=A123&mode=preview",
        "account=B999&mode=execute",
        UUID.randomUUID().toString());

assertEquals(401, response.statusCode());
assertEquals(before, paymentRepository.count());
verifyNoInteractions(paymentEventPublisher);
~~~

If the handler still records a payment and only later returns 401, the system failed at the authentication boundary. For requests with external side effects beyond the database, verify external calls, message publishing, and business audits as well. Do not let positive tests insert rows that throw off negative-test counts; use separate fixtures/namespaces or capture state after the baseline.

## 8. Testing query canonicalization strictly against the contract

### 8.1. Raw query mode: every byte change is suspect

In this mode, these variants:

~~~text
mode=preview
mode=Preview
mode=preview&
mode=preview%20
mode=preview%2520
mode=preview&debug=true
~~~

all differ from the signed raw query. If the contract genuinely signs the intact raw query, negative tests must show that **keeping the old signature + sending a different raw query → authentication failure**.

Note that signing at the agreed **byte/canonical** level means an API may reject malformed URL normalizations upfront with **400** rather than reaching the MAC check. Tests must verify the request never enters business logic and check the stage/status defined by the contract.

### 8.2. Canonical query mode: separating representation changes from semantic changes

If the contract specifies sorting keys, normalizing percent-encoding, and retaining all values:

~~~text
Raw A:      mode=preview&account=A123
Raw B:      account=A123&mode=preview
Canonical:  account=A123&mode=preview
~~~

Valid tests may expect **the same signature**, but only if the parser and handler interpret both requests identically. Conversely:

~~~text
Raw C:      account=B999&mode=preview
Canonical:  account=B999&mode=preview
~~~

must not match signature A.

A canonical query specification must fully answer:

1. How many times are names and values percent-decoded, and under which charset are they re-encoded?
2. Are Unicode normalization, key lowercasing, or `+` to space conversion applied?
3. Is `;` treated as a separator or a character within a value?
4. Is sort order based on Unicode code points or UTF-8 bytes?
5. Are **duplicate-key** parameters all kept, sorted by value, kept in arrival order, or rejected?
6. Do empty query and absent query share the same canonical string?
7. Are unknown parameters rejected, all signed, or filtered via an allowlist?

Never canonicalize using a `Map<String, String>` that drops duplicate keys while the controller uses a `MultiValueMap` or reads first/last values differently. That lets a signature authenticate **one meaning** while the handler executes **another**.

### 8.3. Property-based and mutation testing

Over randomly generated valid parameter sets, you can construct properties:

~~~text
If query has a semantic change in a signed field:
    verify(originalSignature, mutatedRequest) == false

If canonicalQuery(A) == canonicalQuery(B) per contract:
    A's signature may be valid for B
    AND server handler must interpret A and B identically.

If a query is rejected for ambiguous encoding/duplicates:
    zero side effects.
~~~

Property-based tests should generate percent encoding, Unicode NFC/NFD, empty parameters, duplicate keys, and special separators. Mutation testing can try **removing the query field from the canonicalizer** or substituting a fixed empty query: a solid test suite must fail when the verifier stops binding the query.

## 9. How can gateways/proxies break Changed query tests?

A common path:

~~~mermaid
flowchart LR
    A[Client: signs public raw query A] --> G[Gateway / ingress]
    G -->|Path rewrite, query preserved or transformed| S[Service]
    S --> V{Verify canonical public target}
    V -- Query mismatch --> R[401; stop]
    V -- Valid --> N[Nonce claim + authz]
    N --> H[Handler]
~~~

Behaviors to test through a **live running proxy**:

| Proxy behavior | What to verify |
|---|---|
| Rewrites path while preserving raw query | Service uses public target per contract; baseline signature succeeds |
| Automatically reorders query | Raw mode rejects old signature; canonical mode handles per contract |
| Appends parameters like `tracking=true` | If full query is signed, old signature must no longer be valid |
| Drops query or truncates at special characters | Request is rejected; no alternate business logic runs |
| Decodes `%2F`/`%26` before forwarding | Causes no interpretation discrepancy between verifier and handler |
| Uses untrusted `X-Original-URI`/`Forwarded` | Client spoofing headers cannot steer the canonical request |
| HTTP/2 externally, HTTP/1.1 internally | Query semantics are preserved per contract |
| WAF/proxy normalizes URL | Explicit policy exists; test vectors through WAF/gateway achieve expected outcome |

**Never fix a 401 by dropping the query from the signature.** If a proxy must alter the query, either redesign the contract to sign a **logical target**, specify a unified canonical query, or verify HMAC at the gateway and pass a protected assertion to the service. Every approach requires binding the original request to the executed action; never trust any internal header if clients can spoof it.

### 9.1. Testing query-related header spoofing

Client intentionally sends:

~~~http
POST /public/v1/payments?account=B999 HTTP/1.1
X-Internal-Original-Target: /public/v1/payments?account=A123
X-Internal-Route-Id: payments.create.v1
X-Signature: <signature-for-account-A123>
~~~

Expectation: ingress strips/overwrites client-supplied internal metadata, the service accepts metadata only over authenticated channels/hops, and **never** lets a signature for account A123 authorize a business request for B999. Beyond HMAC, check public target ↔ route handler mapping so one endpoint's signature cannot be replayed on another endpoint.

## 10. HTTP status, authentication, and authorization

| Scenario | Expectation under example API |
|---|---|
| Signed query altered while keeping old signature | **401 Unauthorized**, handler never runs |
| Query/HTTP request target malformed before canonicalization | **400 Bad Request** may fit per parser/policy |
| Valid signature for new query, client lacks resource permission | **403 Forbidden** |
| Missing mandatory signature header | **401** |
| Unknown/revoked key ID or invalid MAC | Generic **401**, avoid revealing key status |
| Expired timestamp or nonce replay | **401**; do not misclassify as query mismatch |
| Key/nonce store error, unable to verify | **503 Service Unavailable** per policy; fail closed |
| Oversized query / exceeds configured limit | **400/414/431** depending on layer/protocol/policy; must block before business logic |

When returning 401, HTTP requires an appropriate `WWW-Authenticate` challenge; if the API uses a custom `HMAC` scheme, responses may include `WWW-Authenticate: HMAC realm="signed-api"` per its contract. Never return the expected canonical string, expected MAC, shared secret, nonce state, or whether a key exists.

**Do not return 403 for a bad MAC merely because the query mentions a tenant.** If HMAC is wrong, the request is unauthenticated. Only when HMAC passes while the client lacks rights to the signed tenant/resource is it an authorization case.

Tests should inspect safely grouped internal error reasons like `CREDENTIAL_INVALID`, yet never assume "query changed" from every 401: method, body, headers, timestamp, or key can also cause mismatches.

## 11. Replay, key rotation, and test isolation

**Replay:** resending the same method/path/query/body/timestamp/nonce/signature usually still produces a valid MAC; replay protection requires atomic nonce claiming in a shared store. Changed query tests do not replace replay tests. If a tampered request reuses the same nonce as a succeeded request, rejection may come from replay; isolate fixtures to prove the exact cause.

**Timestamp:** use `Clock.fixed` in the verifier or synchronized time between test client and service; test expired or future timestamps in a **dedicated freshness test**. Never let a hardcoded historical timestamp make every query test accidentally return 401.

**Key rotation:** seed an active key for the happy path; test old/new keys during overlap and revocation in dedicated tests. Key ID is a lookup hint, not a self-authenticating credential. Never change key/secret between baseline and tampering cases when testing only the query.

**Multi-tenant:** a client signing a query targeting another tenant with a **valid** secret must still pass through authorization. Changed query tests with an old signature verify integrity; tests with a validly re-signed new query receiving 403 verify tenant/resource policy separately.

**Retries:** if a client modifies the query on retry, it must re-sign the entire request per contract, typically with a fresh timestamp/nonce. For write APIs, use a separate **idempotency key**; HMAC nonces do not guarantee business idempotency.

## 12. Recommended CI test matrix

| Case | How constructed | Acceptance criteria |
|---|---|---|
| Valid baseline | Sign Q, send Q, fresh nonce | Succeeds per API and authz |
| Change value | Sign Q, send Q' with different value | 401, zero side effects |
| Add parameter | Sign Q, send Q + extra param | 401 in raw mode |
| Remove parameter | Sign Q, send Q minus key | 401 in raw mode |
| Reorder | Sign `a=1&b=2`, send `b=2&a=1` | Raw: 401; canonical: per contract |
| Duplicate query key | Sign one value, send two values | Never resolves wrong value via parameter pollution |
| Empty/absent query | Sign per specified representation | Consistent results across all HTTP stacks |
| Percent encoding | Sign `%20`, send `+` or swap `%2F` | Raw: differing must reject; canonical: per contract |
| Unicode normalization | Sign NFC, send NFD | Documented behavior with test vectors |
| Delimiter encoding | `%26`/`%3D` ↔ `&`/`=` | Never authenticates an altered meaning |
| Unusually long query | Send oversized query | Bounded memory/CPU usage, zero side effects |
| URL fragment | Append `#fragment` client-side | Never treats fragment as transmitted HTTP field |
| Proxy path rewrite | Send through gateway, internal path differs | Signed public target matches route |
| Proxy query rewrite | Gateway adds/removes parameters | No silent bypass; handled per contract |
| Forged forwarded header | Client sends fake original-target | Ingress/service refuses forged metadata |
| Validly sign new query, lack permission | Re-sign Q', principal lacks permission | 403, zero side effects |
| Re-send same nonce | Replay signed request verbatim | Replay blocked across all replicas |
| Invalid timestamp | Use ts outside window | 401, not mislabeled query mismatch |
| Revoked key | Sign with revoked key | 401, not mislabeled query mismatch |
| Key/nonce store failure | Inject timeout/outage | Fail closed, typically 503 |

**In CI:** include at minimum canonicalizer unit tests, independent HMAC test vectors, integration tests through Spring Security, and one test **through a real gateway/proxy** performing route rewrites. Whenever upgrading SDKs, routers, WAFs, canonical versions, or query parsers, rerun the encoding/duplicate-parameter group.

## 13. Diagnosing unexpected Changed query test results

### 13.1. Negative test unexpectedly returns 2xx

Check in order:

1. Did the signer compute the signature **before** the query was modified? Is a helper automatically re-signing the final URL?
2. Does the verifier actually include the query in the canonical string, or is it substituting an empty string/constant?
3. Did one of the layers accidentally skip the HMAC filter or match a `permitAll` route?
4. Do the verifier and handler read the query from **the same trusted representation**? Are there duplicate parameters or inconsistent decoding?
5. Is the gateway passing client-spoofed `X-Original-URI` back into the verifier?
6. Does a MAC failure terminate the filter chain before the controller runs, or was a 2xx response already written earlier?

If the test swapped to an **equivalent** query under the canonical contract (e.g., parameter reordering when the contract sorts), 2xx may be **correct**. Verify expectations before changing code.

### 13.2. Positive test unexpectedly returns 401

Possible causes:

- Timestamp expired, nonce already used, wrong key ID state, or secret mismatch between test and service.
- The HTTP client library re-encoded the query after the signer signed the raw bytes.
- Gateway rewrote/normalized path/query; service built canonical over internal path or altered query.
- Signed headers were added/removed by a proxy, or body bytes were re-serialized instead of hashing raw body.
- Verifier uses a different encoding, separator, HMAC version, or empty-query convention than the signer.

In an isolated test environment, compare lengths/digests of **canonical bytes** across controlled components without ever logging shared secrets, expected MACs, sensitive financial bodies, or sensitive queries in production. Safe trace IDs, route templates, and coarse reasons help correlate events across gateways.

### 13.3. Negative test returns 401 yet fails to prove query protection

A 401 response could stem from a wrong secret, revoked key, or nonce replay. Build a **fixture qualified to pass every other check** and use a verifier spy or unit-level contract test. Where privileged access to internal events exists, verify MAC verification failed specifically on the altered query; keep HTTP responses generic without leaking signature-probing details.

## 14. Practical checklist

- [ ] Specify raw query vs. canonical query, empty-query handling, encoding, duplicate keys, Unicode, and contract version.
- [ ] Create an independently computed golden vector; verify signer and verifier do not both omit the query.
- [ ] Positive test signs Q and sends Q; negative test **signs Q yet sends Q'** without re-signing.
- [ ] Each negative case uses a fresh nonce, active key, and valid timestamp to avoid replay/freshness interference.
- [ ] HTTP tests traverse the real HMAC filter and, where applicable, a real gateway with public path/query.
- [ ] The signed query binds to the query interpreted by the handler/authorization; zero parameter pollution.
- [ ] Clients cannot spoof `X-Original-URI` or gateway original queries to bypass verification.
- [ ] 401 for unauthenticated requests with bad MAC; 403 only when authenticated yet lacking permissions.
- [ ] All tampered requests write zero DB records, emit zero events, and trigger zero downstream side effects.
- [ ] Nonce is claimed atomically **after valid signature**; replay tests are isolated from changed-query tests.
- [ ] Key rotation/revocation, timestamp/window, and store failures have dedicated tests without polluting query tests.
- [ ] Suite covers value swaps, add/remove, reorder, duplicates, percent encoding, Unicode, and empty query.
- [ ] Logs/test artifacts contain zero shared secrets, full signatures, sensitive raw queries, or bodies containing PII.
- [ ] Regressions rerun when upgrading gateway/proxy, HTTP client, router, or canonicalization libraries.

## 15. Conclusion

A **Changed query test** is more than "change a parameter and get 401." It proves that **queries influencing request execution are properly bound to the HMAC signature**, over the exact representation signed by client and server under the contract. Tests must preserve the old signature when mutating the query while eliminating confounding factors like nonce replay, expired timestamps, or wrong keys.

A compliant implementation both rejects out-of-contract query edits and accepts **genuinely equivalent representations when canonicalization permits**, without being fooled by duplicate parameters or forged forwarded headers across proxies. Once HMAC passes, authorization must still check permissions on the requested resource; every failure branch must halt before any side effect. That is the critical boundary the test suite must defend.
