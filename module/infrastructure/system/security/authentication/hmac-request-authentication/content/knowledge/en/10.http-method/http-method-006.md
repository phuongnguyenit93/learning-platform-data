# HEAD Requests: HTTP Semantics and HMAC Signature Verification

> **Chapter:** HTTP method  
> **Topic:** HEAD request  
> **Module context:** Designing HTTP request authentication using HMAC with a shared secret and a canonical request containing the method, URI, headers, or body per signing contract. This lesson explains how HEAD differs from GET, how to include the HEAD method in the signed data, signature verification, timestamp/nonce replay prevention, key rotation, testing through proxies/gateways, and distinguishing authentication from authorization.

## 1. What is a HEAD request?

**HEAD** is an HTTP method asking the server to return **the resource metadata just as when processing GET**, but **without sending the content (response content/body) in the response**. It is useful when a client wants to check whether a resource exists, read `ETag` or `Last-Modified` timestamps, inspect the content type, or estimate download size without actually downloading the body.

Example:

~~~http
HEAD /v1/reports/report-42 HTTP/1.1
Host: api.example.test
Accept: application/pdf
~~~

The server might respond:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 184320
ETag: "report-42-v3"
Last-Modified: Wed, 25 Nov 2026 08:00:00 GMT

~~~

**Important:** the example above has no response body. `Content-Length: 184320` in a **HEAD response** indicates the number of content bytes the server *would send* if processing the corresponding `GET` request under matching conditions, **not** the number of bytes actually transmitted in the HEAD response. The server may also omit this header.

According to HTTP Semantics, HEAD has the same information-retrieval semantics as GET, except the server **must not generate response content**. Response headers are generally similar to GET, though the server may omit fields that can only be determined while actually generating content. Therefore, do not write brittle tests asserting that *every* HEAD response header always matches GET byte-for-byte.

### Why does HEAD matter for HMAC?

In HTTP authentication with **HMAC request signatures**, the sender signs a **canonical request**, for example:

~~~text
hmac-v1
HEAD
/v1/reports/report-42
...
~~~

If an attacker changes the method from `HEAD` to `GET` or vice versa after signing, **the signature must become invalid** when the signing contract includes the method. Even though HEAD and GET retrieve the same resource, they are **not the same signed message**. HEAD returns no body, whereas GET can return a document containing sensitive data; confusing the two methods can alter how much data is disclosed.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain HEAD semantics, its relationship to GET, response body characteristics, and `Content-Length`.
2. Distinguish **HEAD request body**, **HEAD response body**, and **canonical request body digest**.
3. Build a signing contract fixing the `HEAD` method, path/query, headers, timestamp/nonce, and body digest.
4. Write a Java 17 example signing/verifying HMAC-SHA-256 for HEAD, testing invalid method, URI, and body cases.
5. Design receiver/gateway tests when a framework automatically maps HEAD to a GET handler.
6. Apply key rotation, anti-replay, and authorization checks consistently with other methods.

## 2. HEAD vs. GET: what is the same and what differs?

| Property | GET | HEAD |
|---|---|---|
| Goal | Retrieve a representation of the resource | Retrieve corresponding metadata without downloading response content |
| Response body on normal success | May have a body | **No body** |
| `Content-Type` in response | Describes representation when present | May describe the representation of the corresponding GET |
| `Content-Length` in response | Usually actual response content length (when field is present) | If sent, reflects bytes that **would** be in the corresponding GET's content |
| `ETag`, `Last-Modified` | Useful for caching/conditional requests | Also useful, if provided by the server |
| HTTP method is safe | Yes | Yes |
| HTTP method is idempotent | Yes | Yes |
| HMAC canonical method | Literal `GET` | Literal **`HEAD`** |
| Needs authentication/authorization? | Depends on endpoint sensitivity | **Still needed** when metadata can be sensitive |

A **safe method** is one where the client does not request a state change on the server as a business goal; the system may still write logs, update access counters, or populate caches. **Idempotent** describes the intended effect of multiple identical requests on server state, not that requests are cheap or need no protection.

Gateways, crawlers, caches, and monitoring systems may issue HEAD frequently. Treating HEAD as "reads no data so always public" is wrong: from status codes, metadata headers, ETag, Content-Length, or response timing alone, a caller can infer whether a private resource exists or learn its characteristics.

### 2.1. A HEAD response has no body, yet still has headers describing the resource

Two requests:

~~~http
GET /v1/reports/report-42 HTTP/1.1
Host: api.example.test
~~~

~~~http
HEAD /v1/reports/report-42 HTTP/1.1
Host: api.example.test
~~~

can yield two responses:

~~~text
GET:  200 OK + Content-Type: application/pdf
      + Content-Length: 184320 + 184320 PDF bytes

HEAD: 200 OK + Content-Type: application/pdf
      + Content-Length: 184320 + NO body
~~~

During integration testing, **do not mistakenly attempt to read 184320 bytes from a HEAD socket just because Content-Length is 184320**. HTTP clients/parsers must obey HEAD framing rules: response termination is determined by HEAD semantics, not by waiting for the GET Content-Length number of bytes.

A HEAD response can also carry a non-200 status (such as 401, 403, 404, 405, 503). Those responses must still carry no body under HEAD semantics. Never assume every HEAD request succeeds or always includes an ETag.

### 2.2. Can a HEAD request send a body?

**HEAD request content has no generally defined semantics** in HTTP. Typical clients **should not generate a body for HEAD**; a request with content may also be rejected by implementations due to inconsistent processing/framing risks.

To eliminate ambiguity, **this lesson's illustrative HMAC contract requires HEAD to have an empty request body**:

- Do not send a request body; if framed with `Content-Length: 0`, the body is still a 0-byte array.
- The receiver rejects HEAD with non-empty request content; the gateway/parser must accurately detect framing and enforce request size limits.
- Never take the **GET response** body and use it as the **HEAD request body digest**. Those are two opposite directions of data flow.
- If a specialized protocol genuinely uses HEAD with content, it requires a dedicated signing contract describing the content bytes and compatibility across all intermediaries.

Do not confuse HEAD's "no **response** body" property with skipping `SHA-256` of the **request** body. Under this lesson's contract, the digest of an **empty request body** remains a deterministic SHA-256 value.

## 3. How HTTP HEAD requests are represented across protocol versions

### 3.1. HTTP/1.1

A typical request:

~~~http
HEAD /v1/reports/report-42?format=pdf HTTP/1.1
Host: api.example.test
X-Client-Id: partner-17
~~~

Breakdown:

~~~text
Method:           HEAD
Raw path:         /v1/reports/report-42
Raw query:        format=pdf
Request target:   /v1/reports/report-42?format=pdf
Host:             api.example.test
~~~

### 3.2. HTTP/2 and HTTP/3

In HTTP/2/3, equivalent information is normally carried via pseudo-headers:

~~~text
:method    = HEAD
:scheme    = https
:authority = api.example.test
:path      = /v1/reports/report-42?format=pdf
~~~

When a proxy translates HTTP/2 to HTTP/1.1, the framework may receive the translated request. If the contract signs the **raw target**, ensure the path/query at the **HMAC verification point** is accurately preserved. `:path`, `Host`, route prefixes, or percent-decoded paths cannot be substituted for one another arbitrarily.

### 3.3. Why sign both method and target?

Consider two requests:

~~~text
HEAD /v1/reports/report-42?format=pdf
GET  /v1/reports/report-42?format=pdf
~~~

Even with the same path/query and the same empty request body, **different methods must yield different canonical bytes**. If the server omits the method from HMAC, an attacker can replay HEAD's tag for GET; a file-serving endpoint could disclose full contents instead of just metadata.

Likewise, if only the method is signed without path/query, a caller could change `report-42` to `report-99` or alter `format=pdf` while the MAC still matches. The contract must bind every component that influences processing decisions.

## 4. Illustrative signing contract for HEAD: hmac-head-v1

This lesson uses an **illustrative application-defined** contract. It is neither a mandatory format for all HMAC APIs nor claimed to be an RFC 9421 implementation.

### 4.1. Components and rules

| Canonical line | Value | Rules |
|---|---|---|
| 1 | `hmac-head-v1` | Version literal distinguishing the contract |
| 2 | `HEAD` | Exact uppercase method, never converted to GET when signing |
| 3 | Raw origin-form target | Encoded path + raw query, e.g., `/v1/reports/report-42?format=pdf` |
| 4 | **Request** `Content-Type` | HEAD in this contract has no request content: represented by an **empty string** |
| 5 | `X-Client-Id` | Provisioned client ID, included in signature |
| 6 | `X-Key-Id` | Secret version provisioned to client, signed |
| 7 | `X-Timestamp` | Canonical decimal Unix epoch **seconds** |
| 8 | `X-Nonce` | Unpadded Base64URL of 16–32 CSPRNG bytes |
| 9 | Body digest | Lowercase hex SHA-256 of **0 bytes of request content** |

Lines are joined with LF (`\n`), with **no trailing LF**. The canonical string is encoded as **UTF-8 bytes**. The secret is **32 random bytes** provisioned per client/audience in the example. The signature is the **full 32-byte HMAC-SHA-256**, unpadded Base64URL encoded, sent in `X-Signature` (never include the signature itself in the signed data).

For HEAD with no request content, the SHA-256 of 0 bytes is:

~~~text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

That is a **SHA-256 digest**; it is not an HMAC, not a tag for the HEAD response, and **not the SHA-256 of the PDF file content** that GET might return.

### 4.2. Signed request example

~~~http
HEAD /v1/reports/report-42?format=pdf HTTP/1.1
Host: api.example.test
X-Client-Id: partner-17
X-Key-Id: key-2026-11
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Signature: <base64url-hmac-sha256>

~~~

The canonical string has **9 lines**; the fourth line reserved for request Content-Type is **empty**:

~~~text
hmac-head-v1
HEAD
/v1/reports/report-42?format=pdf

partner-17
key-2026-11
1795824000
b75sZVQmhTBcfnX-bNbGqw
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

There is no trailing LF after the last line. The string `<base64url-hmac-sha256>` is only a placeholder, not a real signature. Key ID is a non-secret identifier for server-side lookup; **the shared secret is never transmitted in the request**.

### 4.3. Raw target and authority

In the example, the raw target is signed **verbatim**, including path and query. The contract does not auto-sort query parameters or decode/re-encode the path:

~~~text
/v1/reports/report-42?format=pdf&lang=vi
/v1/reports/report-42?lang=vi&format=pdf
~~~

These two strings **differ at the byte level** and produce two different HMACs under a raw-target contract, even if the application treats them identically. If you want to sign a sorted canonical query, define **a different contract** and ensure sender, receiver, and router agree.

The example also does not sign `Host`. To avoid a valid request being replayed against another service, **the key store must bind the client and key ID to trusted audience/host/environment metadata**. If the same secret is shared across multiple audiences, either split secrets or include the trusted authority/audience in the signing contract.

## 5. Designing a request receiver for HEAD

### 5.1. Verification flow

~~~mermaid
sequenceDiagram
    participant S as HTTP Sender
    participant G as Proxy / Gateway
    participant V as HMAC Verifier
    participant K as Key Store
    participant N as Shared Nonce Store
    participant A as Authorization
    participant R as HEAD Handler
    S->>S: Generate timestamp, nonce, canonical HEAD request
    S->>S: HMAC-SHA-256(shared secret, canonical bytes)
    S->>G: HEAD request + signed headers
    G->>V: Method HEAD and target per contract
    V->>V: Validate method, target, headers, framing, empty body
    V->>K: Lookup clientId + keyId + audience
    K-->>V: Valid secret to VERIFY
    V->>V: Check timestamp, rebuild canonical bytes
    V->>V: Compute HMAC, compare tag
    V->>N: Reserve nonce atomically + TTL
    N-->>V: Fresh / already used
    V->>A: Authenticated principal
    A->>A: Permission to read resource metadata
    A->>R: Allow HEAD handling
    R-->>S: Status + headers, no response body
~~~

Input validation steps may vary in exact order, yet all must finish **before authorizing execution of the HEAD handler**.

### 5.2. Syntax and framing checks

The receiver must:

1. Accept exact method `HEAD` at the verification point. Never "normalize" it to `GET` before building the canonical string.
2. Reject requests with multiple values for signed headers; never arbitrarily pick first/last.
3. Validate the request target against length limits, percent-encoding, `#`, path prefix, dot-segments, and query per signing contract.
4. **Ensure empty request content** per contract; reject inconsistent body framing, such as actual body bytes when the client declares HEAD.
5. Validate format and length limits for client ID, key ID, timestamp, nonce, and signature before decoding.
6. Never trust client-supplied `X-Original-URI` or `X-HTTP-Method-Override` when determining signed data.

Some systems support method override via `X-HTTP-Method-Override` or `_method` parameters. **Never allow a request verified as HEAD to execute as GET, POST, or DELETE** via a downstream override mechanism. If override is supported, the signing contract must protect the exact **effective method** and full transformation path; for sensitive APIs, it is usually best to disable overrides on HMAC-signed routes.

### 5.3. Key lookup and rotation

The receiver looks up the secret by `(clientId, keyId, audience)` and verifies the algorithm, validity window, and status:

| Status | Meaning | Outcome |
|---|---|---|
| `ACTIVE` | Key is currently valid for verification | Can authenticate |
| `VERIFY_ONLY` | Old key within an approved transition window | Verify before deadline, reject afterward |
| `REVOKED` | Key has been revoked | Reject even if HMAC matches |
| Key does not belong to client/audience | Invalid record for the request | Reject; never try another tenant's key |
| Key does not exist | No provisioned secret | Reject; never fall back to a default secret |

During rotation, the sender switches to signing HEAD with the new key ID, while the receiver can temporarily verify the old key within a short overlap window before revoking it. New keys should be independent and high-entropy, such as 32 CSPRNG bytes; never derive secrets from client names or timestamps.

### 5.4. Timestamp and nonce for replay protection

HEAD has safe semantics, yet **may still need replay protection** per API policy. A valid HEAD could be replayed to probe metadata, amplify load, exceed request limits, or trigger operational impacts; HMAC alone cannot distinguish an original request from a copy.

Example time window:

~~~text
nowSeconds - 300 <= signedTimestamp <= nowSeconds + 300
nonceKey = namespace(clientId, keyId, audience, nonce)
reserve nonce atomically via insert-if-absent with TTL
~~~

With a ±5-minute window, a TTL of roughly 10 minutes from first receipt is an illustrative baseline to check against real clock skew. Multiple verifier nodes must use a **shared nonce store** with atomic operations, such as Redis `SET key 1 NX EX 600` or equivalent primitives.

**Reserve the nonce only after the MAC verifies cleanly**; reserving before MAC allows an attacker sending forged MACs to consume nonces belonging to real requests. If the nonce store fails and anti-replay is mandatory, the receiver must **fail closed** rather than silently processing HEAD as authenticated.

### 5.5. Authentication vs. authorization for HEAD

A valid MAC proves the caller has access to the **secret bound to a principal**, not that the principal is authorized to inspect a resource's metadata:

~~~text
authentication:
    principal = partner-17
    signedMethod = HEAD
    signedTarget = /v1/reports/report-42
    hmac = valid

authorization:
    action = reports:metadata:read
    resource = report-42
    resource.owner = partner-42
    principal = partner-17
    decision = DENY
~~~

Information such as "does this document exist," its size, `ETag`, `Last-Modified`, or `403/404` status can itself be sensitive. The authorization layer must verify **owner, tenant, and policy** before returning any metadata. Never "allow all HEAD requests so monitoring works" on APIs holding private resources.

## 6. Java 17 example: signing and verifying HEAD HMAC

The following program illustrates the **canonical bytes and MAC** part in JDK 17+. It fixes the `HEAD` method, empty request body, and simple raw target format to avoid parsing ambiguity. It intentionally omits HTTP server, key store, and nonce store implementations; those live in a production receiver.

### 6.1. Complete Java code

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HeadHmacDemo {
    private HeadHmacDemo() {}

    private static final String ALGORITHM = "HmacSHA256";
    private static final String CONTRACT = "hmac-head-v1";
    private static final String EMPTY_BODY_SHA256 =
            "e3b0c44298fc1c149afbf4c8996fb924"
          + "27ae41e4649b934ca495991b7852b855";

    public record Request(
            String method,
            String rawTarget,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            byte[] rawBody) {}

    private static String line(String value, int maxLength) {
        if (value == null || value.isEmpty()
                || value.length() > maxLength
                || value.chars().anyMatch(c -> c < 0x20 || c == 0x7f)) {
            throw new IllegalArgumentException("Invalid signed field");
        }
        return value;
    }

    public static byte[] canonicalBytes(Request request)
            throws GeneralSecurityException {
        if (request == null || request.rawBody() == null) {
            throw new IllegalArgumentException("Missing request body");
        }
        if (!"HEAD".equals(request.method())
                && !"GET".equals(request.method())) {
            throw new IllegalArgumentException("Unsupported method");
        }
        if (request.rawBody().length != 0) {
            throw new IllegalArgumentException(
                    "This demo signs requests with empty body only");
        }
        // Illustrative grammar: no percent-encoding in path or query.
        // Query is signed in raw order, unsorted.
        if (!line(request.rawTarget(), 2048).matches(
                "/v1/reports(?:/[A-Za-z0-9_-]{1,64})?"
              + "(?:\\?[A-Za-z0-9_=&.-]{1,256})?")) {
            throw new IllegalArgumentException("Target outside contract");
        }
        String clientId = line(request.clientId(), 64);
        String keyId = line(request.keyId(), 64);
        String timestamp = line(request.timestamp(), 20);
        String nonce = line(request.nonce(), 64);
        if (!clientId.matches("[A-Za-z0-9_-]+")
                || !keyId.matches("[A-Za-z0-9_-]+")
                || !timestamp.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException("Bad identity or timestamp");
        }
        byte[] decodedNonce;
        try {
            decodedNonce = Base64.getUrlDecoder().decode(nonce);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Bad nonce", ex);
        }
        if (decodedNonce.length < 16 || decodedNonce.length > 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(decodedNonce).equals(nonce)) {
            throw new IllegalArgumentException("Bad nonce encoding");
        }
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(request.rawBody()));
        if (!EMPTY_BODY_SHA256.equals(bodyHash)) {
            throw new AssertionError("Empty-body digest mismatch");
        }
        String canonical = String.join("\n",
                CONTRACT,
                request.method(),
                request.rawTarget(),
                "", // HEAD/GET request has no Content-Type in this example.
                clientId,
                keyId,
                timestamp,
                nonce,
                bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] hmac(byte[] secret, byte[] data)
            throws GeneralSecurityException {
        if (secret == null || secret.length != 32 || data == null) {
            throw new IllegalArgumentException("Invalid secret/message");
        }
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(data);
    }

    public static String sign(Request request, byte[] secret)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(
                hmac(secret, canonicalBytes(request)));
    }

    public static boolean verifyHead(
            Request request, byte[] secret, String signature)
            throws GeneralSecurityException {
        // Never allow a GET signature to pass the HEAD route.
        if (request == null || !"HEAD".equals(request.method())
                || signature == null || signature.length() != 43) {
            return false;
        }
        final byte[] received;
        try {
            received = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (received.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(received).equals(signature)) {
            return false;
        }
        byte[] expected = hmac(secret, canonicalBytes(request));
        return MessageDigest.isEqual(expected, received);
    }

    private static void require(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret); // Test key only.
        byte[] nonceBytes = new byte[16];
        new SecureRandom().nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonceBytes);

        Request head = new Request(
                "HEAD", "/v1/reports/report-42?format=pdf",
                "partner-17", "key-2026-11",
                Long.toString(Instant.now().getEpochSecond()),
                nonce, new byte[0]);

        String signature = sign(head, secret);
        require(verifyHead(head, secret, signature), "HEAD must pass");

        Request changedPath = new Request(
                "HEAD", "/v1/reports/report-99?format=pdf",
                head.clientId(), head.keyId(), head.timestamp(),
                head.nonce(), head.rawBody());
        require(!verifyHead(changedPath, secret, signature),
                "Path change must fail");

        Request changedQuery = new Request(
                "HEAD", "/v1/reports/report-42?format=csv",
                head.clientId(), head.keyId(), head.timestamp(),
                head.nonce(), head.rawBody());
        require(!verifyHead(changedQuery, secret, signature),
                "Query change must fail");

        Request get = new Request(
                "GET", head.rawTarget(), head.clientId(), head.keyId(),
                head.timestamp(), head.nonce(), head.rawBody());
        require(!sign(get, secret).equals(signature),
                "HEAD and GET must have different signatures");
        require(!verifyHead(get, secret, signature),
                "GET must not pass HEAD verifier");

        Request withContent = new Request(
                "HEAD", head.rawTarget(), head.clientId(), head.keyId(),
                head.timestamp(), head.nonce(), new byte[] {1});
        try {
            sign(withContent, secret);
            throw new AssertionError("HEAD body must be rejected");
        } catch (IllegalArgumentException expected) {
            // Pass: contract forbids request content on HEAD.
        }
        System.out.println("PASS HEAD HMAC method/target/body checks");
    }
}
~~~

Save the code as `HeadHmacDemo.java` and run with JDK 17+:

~~~bash
javac HeadHmacDemo.java
java HeadHmacDemo
~~~

Expected output:

~~~text
PASS HEAD HMAC method/target/body checks
~~~

### 6.2. How to read the code and its limitations

The program tests two distinct things:

- **Method binding:** with the same target, secret, nonce, timestamp, and empty request body, `HEAD` differs from `GET`, so the two HMAC signatures are not identical. `verifyHead` accepts only `HEAD`.
- **Target binding:** changing the path or query while keeping the original signature causes a MAC mismatch.

The format checks in the code are **simplified example rules**, not a general-purpose HTTP parser. It allows simple query values without a full business parser, duplicate-key handling, audience verification, or true timestamp/nonce freshness checks. The body byte array could also be mutated if the caller retains a reference; the adapter should retain an immutable snapshot at the right boundary.

The code uses `String.equals` to compare the **canonical Base64URL representation** of the signature and to verify in the test whether generated tags differ; for **actual HMAC verification**, it uses `MessageDigest.isEqual(expected, received)` after verifying the tag is exactly 32 bytes.

**Do not use this `verifyHead` directly as production middleware.** Before calling it, the receiver must fetch the right key from the key store, verify key status/rotation, constrain signed headers and raw target/body, check timestamp within window, claim the nonce atomically, and then run authorization. `main` generates a random secret at runtime for demonstration, whereas a real system must obtain the shared secret via a secure provisioning channel.

## 7. How can frameworks and gateways transform HEAD?

### 7.1. Some frameworks automatically map HEAD to a GET handler

In many web frameworks, GET routes automatically support HEAD. For instance, Spring MVC can handle HEAD using a GET mapping while ensuring no response content is transmitted. Reusing a **handler** does not mean the signature should be verified using method GET.

A proper flow:

~~~text
Client sends:     HEAD /v1/reports/report-42
HMAC verifier:    signs/verifies literal "HEAD"
Framework router: may pick a shared GET/HEAD handler
Authorization:    checks permission to read report-42 metadata
Response:         headers, no body
~~~

A dangerous flow:

~~~text
Client sends:     HEAD /v1/reports/report-42
Gateway:          rewrites effective method to GET
Verifier:         uses "GET" to build the canonical string
Policy:           ignores original HEAD method
~~~

If different layers use different methods for authentication, routing, and authorization, the signature may no longer reflect the actual executed action. **Fix the exact source of the method** and disable method overrides unless supported by an explicit contract.

### 7.2. Proxies can modify target, headers, and body

| Gateway/proxy effect | Risk for HEAD-HMAC | Remediation |
|---|---|---|
| Adds/strips `/public` path prefix | Canonical target differs | Verify before rewrite or use original target from trusted proxy |
| Reorders query/changes percent-encoding | Raw target signature differs | Test and enforce exact signing contract |
| Translates HTTP/2 to HTTP/1.1 | Method/`:path`/authority may be remapped | Test at the actual HMAC verifier boundary |
| Serves HEAD directly without forwarding to backend | Bypasses backend authentication/authorization | Gateway must verify/enforce equivalent policy or forward properly |
| Adds `X-HTTP-Method-Override` | Effective method differs from signed method | Reject override or protect with a dedicated contract |
| Cache serves HEAD from GET metadata | May disclose metadata without backend authorizing current request | Configure cache partitioning, auth, and `Cache-Control` appropriately |
| Misreads/merges `Content-Length` headers | Confuses request length with HEAD response metadata | Distinguish framing per direction; test HTTP parser |
| Gateway drops signed headers | Receiver lacks original signed data | Standardize header forwarding and verification placement |

**Special case:** a CDN or gateway can serve HEAD directly from cache or convert HEAD into an internal metadata lookup. If HMAC is verified at the backend and the request never reaches the backend, **the backend never authenticates that request**. Edge policies must prevent private data from leaking via cache or response headers before authentication completes.

Never trust `X-Original-URI`, `X-Forwarded-*`, or "client authenticated" claims from Internet requests. A trusted proxy must **strip forged client headers**, attach fresh internal metadata, and protect the proxy -> backend channel, e.g., via internal authentication/mTLS where appropriate.

### 7.3. Cache interactions

HEAD can be involved in validating or updating cached GET metadata. However:

- Never use public HEAD results to infer private metadata belonging to another user.
- Partition caches by authorization/tenant for personal data, or set `Cache-Control: private, no-store` according to policy.
- Never use `method + path` alone as a cache key if query/authority or authorization scope affects the representation.
- Never allow a cache to replay a sensitive HEAD response to another principal while bypassing HMAC/authentication.
- Test both paths: **edge cache hit** and **cache miss to origin**.

HEAD caching never replaces authorization policies or the HMAC contract's nonce checks.

## 8. Designing multi-layer HEAD tests

### 8.1. Unit tests for method semantics and signatures

| Test case | Input/action | Expected result |
|---|---|---|
| Valid HEAD | HEAD method, matching target, ACTIVE key, empty body | HMAC passes |
| Method swap | Same canonical fields, change HEAD -> GET, keep old tag | HEAD verification fails |
| Path swap | `report-42` -> `report-99` | MAC mismatch |
| Query swap | `format=pdf` -> `format=csv` | MAC mismatch |
| Client/key ID swap | Keep tag, alter signed identity | Fails key lookup or MAC mismatch |
| Non-empty body | HEAD carrying non-empty request content | Rejected per illustrative contract |
| Empty body | SHA-256 of 0 bytes | Matches known digest |
| Invalid Base64URL signature | Bad encoding, wrong byte length, disallowed padding | Rejected |
| Proxy-injected Content-Type | Request headers violate HEAD contract rules | Rejected or handled per documented contract |
| Duplicate signed header | Two `X-Client-Id` or `X-Signature` headers | Ambiguous input rejected |

### 8.2. Integration tests comparing HEAD vs. GET responses

| Test | What to assert |
|---|---|
| Successful HEAD | Response **has no body** |
| HEAD with `Content-Length` | If present, equals corresponding GET content length under matching conditions; **not** the HEAD body byte count |
| HEAD with `Content-Type` and `ETag` | Matches resource metadata if provided by server |
| HEAD to non-existent resource | Application-defined status; response still has no content |
| HEAD missing authentication | Response leaks no private metadata |
| HEAD with valid HMAC but missing authorization | Denied consistently with resource read policy; discloses no body |
| HEAD via HTTP/2 gateway | HEAD method and signed target preserved/interpreted properly |
| HEAD handled by GET handler | HMAC still verifies **HEAD**; handler emits no content |
| HEAD from CDN cache hit | Does not bypass auth or properly partitions cache by principal |
| HEAD forwarded to origin | Headers/target arriving at verifier match contract |

**Note:** A HEAD request may succeed without returning certain GET metadata when generating that metadata requires producing content; therefore assert required headers against the **API contract** rather than requiring all headers to match GET byte-for-byte.

### 8.3. HTTP framing and method-confusion tests

Run these variants through the **real gateway/container configuration**:

~~~text
HEAD /v1/reports/report-42
GET  /v1/reports/report-42
HEAD /v1/reports/report-42?format=pdf
HEAD /v1/reports/report-42?format=csv
HEAD /external/v1/reports/report-42 (gateway prefix rewrite)
HEAD with Content-Length: 0
HEAD with actual non-empty request body
HEAD with duplicate signed headers
HEAD with X-HTTP-Method-Override: GET
~~~

The goal is not merely asserting HTTP status codes, but proving:

1. **Which method/target does the HMAC verifier use?**
2. **Which handler does the router actually invoke?**
3. **What permissions does authorization evaluate?**
4. **Are any body bytes transmitted in the HEAD response?**
5. **Can any cache/gateway path bypass authentication or return metadata for the wrong principal?**

If an internal GET handler generates a PDF file and the framework simply discards the body at the last moment, HEAD can still consume significant CPU/I/O. That is not an HMAC bug, yet it is why **rate limiting**, abuse protection, and metadata-optimized endpoints matter if the system serves frequent HEAD traffic.

### 8.4. Replay and key rotation tests

| Scenario | Expected result |
|---|---|
| Valid HEAD HMAC, timestamp in window, fresh nonce | Authenticated principal may be established |
| Replay identical HEAD request | Nonce already used; rejected per contract |
| Two nodes receive same nonce nearly simultaneously | At most one atomic `reserve` succeeds |
| Timestamp older than `now - 300` | Rejected |
| Timestamp newer than `now + 300` | Rejected |
| Nonce store unreachable | Fail closed |
| Valid HMAC with ACTIVE key | Verifiable |
| Valid HMAC with expired VERIFY_ONLY key | Rejected |
| Valid HMAC with REVOKED key | Rejected |
| Valid HEAD HMAC for client A targeting client B's resource | Authentication may pass; authorization must deny |

For accurate timestamp tests, inject a clock rather than calling `Thread.sleep`. To test cross-node races, use a shared atomic nonce store; single-instance unit tests using an in-memory `HashSet` **do not prove** system-wide replay protection.

## 9. Common misconceptions and implementation mistakes

### 9.1. "HEAD has no body, so it needs no signature"

False. HEAD still carries the method, path, query, and resource-identifying metadata. If you check only a generic token or omit HMAC, requests can be used to probe whether confidential resources exist. Private endpoints must enforce proper authorization even when response content is empty.

### 9.2. "HEAD response Content-Length must be 0"

False. `Content-Length` in a **HEAD response** (if present) describes the number of bytes **that would be sent by the corresponding GET**, not the actual response content of HEAD. Never use that value as the **request body digest**.

### 9.3. "HEAD can reuse a GET signature because the URL is the same"

False when the method is signed properly. `HEAD` and `GET` have different canonical bytes. Transforming the method after authentication could allow a higher level of data access or cause verifier and handler to disagree on the action.

### 9.4. "HEAD does not modify state, so it needs no nonce"

Not necessarily. HMAC proves integrity/authenticity only within the secret's scope; old replays can still leak metadata, induce load, or violate the API's anti-replay policy. Depending on the threat model, a system may enforce timestamps/nonces uniformly across all methods. Once required by the contract, **never quietly skip it for HEAD**.

### 9.5. "If GET is permitted, HEAD is permitted by default"

Not a universal authorization rule. Some systems align HEAD with GET's read policy; others apply a separate metadata policy or disallow HEAD on that route. **Design explicitly** and test both HEAD and GET so matchers do not guard only GET while the framework still routes HEAD to the handler.

### 9.6. "A valid HMAC grants access to view the report"

No. The HMAC can be valid even when a client signs a path to another tenant's report. Authorization must check principal, action, and resource ownership, not just the MAC or `ACTIVE` key status.

### 9.7. "Caching automatically protects HEAD"

No. A CDN may return cached metadata without reaching the backend; a cache lacking auth partitioning can disclose resource existence or sizes. Test edge caching and pre-response authentication policies.

## 10. Applied exercises

**Exercise 1 — Reading the response:** A server returns HEAD with `Content-Length: 184320` and no response body. Explain why this is not a contradiction; how do you test an HTTP client so it does not block waiting for 184320 bytes?

**Exercise 2 — Canonical method:** Write two canonical strings under `hmac-head-v1` differing only in the method line (`HEAD` vs. `GET`), with the same secret and raw target. Why must the tags differ with overwhelming probability?

**Exercise 3 — Gateway method rewrite:** Client signs HEAD, but the gateway rewrites the request to GET before the verifier. Identify where the guarantee breaks and propose a verification point or a trusted effective-method mechanism.

**Exercise 4 — Path and query:** Given a signed `HEAD /v1/reports/report-42?format=pdf`, an attacker alters it to `HEAD /v1/reports/report-42?format=csv`. If HMAC protects the raw target, what is the verification outcome?

**Exercise 5 — SHA-256 of an empty body:** Distinguish three quantities: digest of an **empty HEAD request body**, HMAC tag of the **canonical HEAD request**, and `ETag` of the **response representation**. Must they be equal?

**Exercise 6 — Authorization:** Client A holds a valid secret and signs HEAD for client B's report. The receiver authenticates successfully. Why must the response still pass resource policy before revealing `ETag` and `Content-Length`?

**Exercise 7 — Multi-node replay:** A validly signed HEAD is replayed concurrently to two nodes. What test verifies that the nonce store blocks the second request? What happens if the nonce store is unavailable?

**Exercise 8 — HEAD through cache:** A CDN returns a HEAD response from cached metadata without forwarding to the backend. What design ensures HMAC and access permissions are still enforced for every client/tenant?

## 11. Safe HEAD-HMAC implementation checklist

1. **Sign literal HEAD:** protect the method; never let GET/overrides reuse a HEAD signature.
2. **Protect target:** sign business-relevant path and query per contract; handle gateway rewrites consistently.
3. **Distinguish request/response:** HEAD responses have no body; request body is empty per illustrative contract; 0-byte digest differs from GET representation's `Content-Length`.
4. **Validate headers:** reject duplicate signed headers or ambiguous framing; enforce request size limits.
5. **Use standard HMAC:** `Mac.getInstance("HmacSHA256")`, `init` with provisioned secret, compare raw tags with `MessageDigest.isEqual`.
6. **Look up keys with audience:** bind client ID, key ID, environment, and service; support key rotation and revocation.
7. **Prevent replay:** timestamp within window, unique nonce, shared/atomic nonce store, fail closed.
8. **Check authorization:** verify the principal is allowed to read metadata for the actual resource/tenant.
9. **Control gateway/cache:** never serve private HEAD from cache prior to auth; avoid HEAD/GET method confusion.
10. **Test end-to-end:** unit cryptography, HTTP parser, HTTP/2<->HTTP/1.1 proxy, routing, cache, status/headers, and zero-byte response body.

## 12. Conclusion

**HEAD requests** query resource metadata **without receiving response content**. That does not make HEAD inherently public, does not mean response `Content-Length` is 0, and does not allow reusing GET signatures to authenticate HEAD. In HMAC request authentication, **the `HEAD` method must appear in the canonical request** alongside the specified target/headers/body digest; the receiver validates the shared secret, timestamp/nonce, key state, and post-gateway consistency. After authentication, **authorization** must still protect resource metadata. Testing HEAD must cover bodyless responses, automatic framework GET-route mapping, and caching, because those layers can break security boundaries even when HMAC cryptography itself is sound.

**References:**

- [RFC 9110 — HTTP Semantics, Section 9.3.2 HEAD](https://www.rfc-editor.org/rfc/rfc9110#section-9.3.2): definition of HEAD, response/request content semantics.
- [RFC 9110 — Content-Length](https://www.rfc-editor.org/rfc/rfc9110#section-8.6): meaning of Content-Length on HEAD responses.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): caching and metadata updates from HEAD.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, framing, and response semantics.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): method/path/authority pseudo-headers.
- [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104): HMAC algorithm structure.
- [Java SE 17 — javax.crypto.Mac](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): `getInstance`, `init`, `doFinal`.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): reference standard for signing HTTP components. `hmac-head-v1` in this lesson is an educational example and does **not** claim RFC 9421 compliance by default.
