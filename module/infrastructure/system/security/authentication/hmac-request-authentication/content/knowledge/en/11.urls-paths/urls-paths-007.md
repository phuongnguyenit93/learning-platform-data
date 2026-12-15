# Double Slashes in URLs/Paths: Impact on Canonical Requests and HMAC

> **Chapter:** URLs and paths  
> **Topic:** Double slash  
> **Module scope:** HTTP request authentication using HMAC with a shared secret and a canonical request containing method, URI, headers, or body per signing contract. This lesson analyzes double slashes in paths, how HTTP layers process them, canonicalization/rejection approaches, gateway testing, and complementary controls including timestamps/nonces, key rotation, and authorization.

## 1. What Is a Double Slash?

A **double slash** typically refers to two consecutive slash characters (`//`). When appearing **inside an HTTP path**, they create an **empty segment** between two delimiters:

~~~text
/v1/orders/123        # normal path
/v1//orders/123       # double slash between v1 and orders
/v1/orders//123       # double slash between orders and 123
//v1/orders/123       # double slash at the start of the path
/v1/orders/123//      # double slash at the end of the path
~~~

Under URI syntax, a path consists of segments separated by `/`. In `/v1//orders`, there is an **empty segment** between the two adjacent slashes. Whether two URLs are treated by an application as equivalent, distinct routes, or invalid **depends on the API contract and how components parse URIs**; you cannot assume every server automatically collapses `//` into `/`.

For HTTP request authentication, this forms a security boundary:

~~~text
Client signs:   GET /v1//orders/123
Verifier signs: GET /v1//orders/123
Router uses:    GET /v1/orders/123      (if slashes were merged)
~~~

Even though HMAC validates the exact bytes seen by the verifier, **the resource semantics at the router may differ from the semantics approved by the verifier**. Conversely, if the client signs `/v1//orders/123` while a proxy collapses double slashes before the request reaches the verifier, the signature will fail to match.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `//` **inside a path** from `//` in URL syntax and slashes inside queries.
2. Explain **raw path**, **normalized path**, post-rewrite paths, and the path actually used by the router.
3. Choose between **preserve**, **reject**, or **controlled canonicalization** policies for double slashes during HMAC signing.
4. Design a canonical request containing method, target, headers/body digest, and authentication metadata.
5. Write Java 17 tests to detect double slashes and prove signatures bind to the real path.
6. Identify proxy/gateway, cache, and framework configurations causing routing drift or signature mismatches.
7. Explain why anti-replay, key rotation, and authorization remain necessary even when the HMAC path matches.

## 2. Distinguish `//` in Different Positions

Not every `//` substring in a URL is a **path** double slash.

### 2.1. The Two Slashes After the Scheme Are Not Part of the Path

~~~text
https://api.example.test/v1/orders/123
     ^^
     The // after the scheme, introducing the authority
~~~

In the URL above:

~~~text
scheme    = https
authority = api.example.test
path      = /v1/orders/123
query     = absent
~~~

`https://` normally contains two slashes; **never** run `rawUrl.contains("//")` and conclude the path is invalid. When inspecting the path, **parse the boundaries between scheme, authority, path, and query properly** (or capture the raw target directly at the chosen HTTP boundary).

### 2.2. Leading `//` in a URI Reference

In a **URI reference**, a string starting with `//` can represent a *network-path reference*:

~~~text
//other.example.test/collect
~~~

When resolved relative to a base URI such as `https://api.example.test/x`, this string can resolve to the authority `other.example.test`. It is **not the same** as a relative path `/collect`.

However, inside an **origin-form HTTP request target**, leading `//` can also appear as a path containing an empty segment, depending on parsing and the HTTP stack. The risk arises when **one layer treats it as a path while another treats it as an authority**.

An unsafe example occurs when an application generates a redirect by placing client-controlled input into a `Location` header without validating the target:

~~~text
Client supplies: //other.example.test/collect
Application:     Location: //other.example.test/collect
Browser:         May navigate to authority other.example.test
~~~

This is a specific **open redirect** risk involving URI references, not proof that every path with a double slash becomes a redirect. Validate redirect URLs against an allowlist using a context-appropriate parser.

### 2.3. `//` Inside a Query

~~~text
GET /v1/orders?next=https://example.test/a HTTP/1.1
                    ^^^^^^^^
~~~

Here, `//` belongs to the **query value**, not the path. A signing contract may allow it or require percent-encoding:

~~~text
GET /v1/orders?next=https%3A%2F%2Fexample.test%2Fa HTTP/1.1
~~~

**Never** apply a "reject paths containing `//`" rule to the entire request target without splitting path from query. Accepting URLs inside query parameters also requires SSRF/open-redirect controls at the business layer if the server fetches or redirects to those URLs.

### 2.4. Percent-Encoded `/`

~~~text
/v1/files/a%2Fb       # encoded slash in path
/v1/files/a/b         # literal slash: two segments
/v1/files/a%252Fb     # encoded percent; becomes %2F if decoded once
~~~

`%2F`, `%2f`, `/`, and `%252F` have **different bytes on the wire**. If a proxy percent-decodes and the server decodes a second time, a slash can appear after HMAC was checked against another form. The path-signing contract must specify what is allowed, how many times decoding runs, and which value the router receives.

## 3. Double Slashes in a Multi-Layer Architecture

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant E as CDN / WAF / Gateway
    participant V as HMAC Verifier
    participant R as Router / Controller
    participant A as Authorization
    C->>C: Sign GET /v1//orders/123
    C->>E: GET /v1//orders/123 + HMAC
    E->>E: May merge //, rewrite, or reject
    E->>V: Request target per edge configuration
    V->>V: Validate path and canonical request
    V->>V: Verify HMAC, timestamp, nonce
    V->>R: Verified principal and request
    R->>R: Route on actual path
    R->>A: action/resource/tenant
    A-->>R: Allow or deny
~~~

For each layer, you must know **which bytes/representation** it observes:

| Layer | May see | Security question |
|---|---|---|
| Client SDK | Application-constructed URL | What data was signed? Was the path encoded before sending? |
| CDN/WAF | Edge request target | Does it collapse double slashes or block before origin? |
| API Gateway | Pre-/post-rewrite target | Is HMAC verified before or after rewriting? |
| Reverse proxy | Target per `location`/`proxy_pass` rules | Does the upstream path differ from the client-sent target? |
| Servlet container | URI after proxy/container handling | Which representation does `getRequestURI()` reflect? |
| Router framework | Path used to match handlers | Does the router auto-collapse `//` or issue redirects? |
| Authorization | Resource/tenant post-routing | Are permissions checked against the real resource ID or a different signed path? |

There is no single default behavior shared by all versions of Nginx, Envoy, Spring, Servlet containers, or CDNs. **Inspect your actual configuration and test along the real deployment path** rather than assuming every layer always preserves or always normalizes slashes.

### 3.1. Distinguishing Raw Path and Effective Path

~~~text
Received raw path:      /v1//orders/123
Proxy normalized path:  /v1/orders/123
Backend routing path:   /orders/123   (if /v1 prefix is also stripped)
Handler template:       /orders/{id}
Resolved resource ID:   123
~~~

These strings serve different purposes. HMAC signs **one contract-defined representation**, not automatically the route template or final ID value. If routes undergo prefix rewrites, ensure verification and authorization cannot misinterpret the request.

### 3.2. Why Can a Request Bypass Incorrect Checks?

Suppose a policy protects `/v1/admin`, yet one component treats `/v1//admin` as a different path and lets it pass, while the downstream router normalizes it to `/v1/admin`. A path where **checks run pre-normalization while execution runs post-normalization** creates a policy bypass vulnerability.

HMAC signing does not prevent this if policies or key lookups attach to a path different from the executed route. You need:

- A **consistent processing order** for validation, authentication, routing, and authorization.
- Rejection of ambiguous path forms at a single **trust boundary**, or strictly single-pass canonicalization per contract.
- Authorization based on **the final principal and resource**, not merely a preliminary path string match.

## 4. Three Strategies for Double Slashes in a Signing Contract

### 4.1. Strategy A — Sign the Raw Path Verbatim

~~~text
GET /v1/orders/123      -> HMAC over "/v1/orders/123"
GET /v1//orders/123     -> HMAC over "/v1//orders/123"
~~~

**Advantage:** original bytes are protected; if an attacker adds or removes a slash after signing, the tag fails.

**Requirement:** the receiver must observe the exact representation **signed by the sender**, and the router must not interpret that path as an out-of-policy resource. Signing raw paths works well when infrastructure consistently preserves request targets and rewrite/normalization points are well known.

### 4.2. Strategy B — Reject Double Slashes in the Path

~~~text
/v1/orders/123       -> allowed (if matching route grammar)
/v1//orders/123      -> reject
//v1/orders/123      -> reject
/v1/orders//123      -> reject
~~~

**Advantage:** reduces multiple spellings for the same resource; minimizes proxy/router disagreement.

**Cost:** clients must construct well-formed paths; endpoints genuinely needing empty segments must be designed separately. Using an **explicit path grammar** is even better than merely scanning for `//`, as it simultaneously blocks dot-segments, backslashes, encoded slashes, and other unsupported forms.

**This lesson adopts Strategy B** for the HMAC example below: permitting only two sample routes, `/v1/orders` and `/v1/orders/{id}`, with `id` restricted to ASCII letters, digits, `_`, and `-`. This is an illustrative API rule, **not a requirement for all HTTP servers**.

### 4.3. Strategy C — Canonicalize Double Slashes to Single Slashes

~~~text
Input:     /v1//orders///123
Canonical: /v1/orders/123
~~~

Use this only if **the signing contract specifies the exact transformation**, both sender and receiver run it, and **every resource-handling layer assigns identical semantics**. If the router or policy distinguishes empty segments, collapsing slashes causes two semantically distinct requests to share canonical bytes.

**Caution:** some URI libraries expose a `normalize()` method, but never assume its handling of double slashes, dot-segments, percent-encoding, or Unicode matches your signing contract. Independent fixtures and end-to-end tests are required.

### 4.4. Decision Table

| Practical condition | Suitable approach |
|---|---|
| JSON/REST API needing no empty segments | **Reject double slashes** in paths; define route grammar |
| API integrating with partners that mandate raw-target signing | Preserve exact raw target per contract; verify proxy behavior |
| API required to accept multiple equivalent URI forms | Strictly specified canonicalization, parser/routing tests, and fixtures |
| Gateway auto-rewrites before backend | Verify at edge prior to rewrite or use a trusted original target |
| Layers cannot agree on path interpretation | Fail closed; never "patch around" by omitting components from signing |

## 5. Splitting Path from Query Before Checking for Double Slashes

In HTTP/1.1 origin-form, a request target is typically:

~~~text
/path/to/resource?rawQuery
~~~

Checking for `//` **must apply only to the path portion**:

~~~text
Target: /v1/orders/123?next=https%3A%2F%2Fexample.test%2Fa
Path:   /v1/orders/123
Query:  next=https%3A%2F%2Fexample.test%2Fa

Double slash in path: NO
~~~

Even if a client sends literal slashes in the query:

~~~text
/v1/orders/123?value=one//two
~~~

that is still **not a double slash in the path**. The **query** contract may accept, canonicalize, or reject raw slashes separately. Do not conflate these decisions.

### 5.1. Do Not Search a Decoded URI for Double Slashes

Example:

~~~text
Raw path:       /v1/files/a%2F%2Fb
Decoded path:   /v1/files/a//b
~~~

Checking `contains("//")` **on the decoded path** spots two slashes, yet **it is already too late to know the exact raw representation**. If the contract forbids encoded slashes, check **before decoding**; if the contract permits encoded slashes inside IDs, ensure the router does not re-split IDs along decoded slashes.

### 5.2. Do Not Use URLDecoder as a Raw Path Parser

Java's `URLDecoder` primarily handles `application/x-www-form-urlencoded` data, turning `+` into a space. RFC 3986 HTTP paths and queries do not automatically share full form semantics. Therefore:

~~~java
// Do not run blindly before signing a path:
String decoded = URLDecoder.decode(rawTarget, StandardCharsets.UTF_8);
~~~

Instead, capture the **raw target** from a trusted HTTP boundary, validate against the permitted grammar, and sign **the agreed representation**. If decoding is needed for business handlers, apply one consistent policy and never decode again after the verifier approves the route.

## 6. Illustrative Contract: `hmac-slash-v1`

To avoid ambiguity, this lesson defines a custom contract **`hmac-slash-v1`**:

| Component | Illustrative rule |
|---|---|
| Algorithm | HMAC-SHA-256, 32-byte random key provisioned per client/audience |
| Version | Literal first line `hmac-slash-v1` |
| Method | Exact HTTP method (e.g., `GET`), unchanged post-verification |
| Raw request target | Origin-form `/v1/orders` or `/v1/orders/{id}` with optional raw query |
| **Path grammar** | Rejects `//`, dot-segments, backslashes, percent-encoded paths, semicolons, or trailing slashes; ID matches `[A-Za-z0-9_-]{1,64}` |
| Raw query | Accepts only ASCII unreserved/percent-escape pairs per separate grammar; preserves ordering; endpoints must define duplicate policy |
| `Content-Type` | Single value or absent; trimmed and lowercased under `Locale.ROOT` |
| Client ID | `X-Client-Id`, signed |
| Key ID | `X-Key-Id`, signed |
| Timestamp | `X-Timestamp` in canonical Unix epoch seconds, signed |
| Nonce | `X-Nonce` unpadded Base64URL of 16–32 CSPRNG bytes, signed |
| Body digest | SHA-256 of **raw request body bytes**, lowercase hex |
| Line delimiter | LF (`\n`), no trailing LF |
| Signature | Full 32-byte HMAC, unpadded Base64URL in `X-Signature` |

**This is an application contract for learning**, not implicitly compatible with RFC 9421, AWS SigV4, or third-party protocols. If a partner contract permits double slashes, **never unilaterally alter the signing rules**; follow the contract or agree on a new version.

### 6.1. A Valid Request

~~~http
GET /v1/orders/order-42?view=summary HTTP/1.1
Host: api.example.test
X-Client-Id: merchant-17
X-Key-Id: key-2026-11
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Signature: <base64url-hmac-tag>

~~~

For an empty request body, the SHA-256 digest is:

~~~text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

The nine-line canonical request, with an empty fourth line (`Content-Type`):

~~~text
hmac-slash-v1
GET
/v1/orders/order-42?view=summary

merchant-17
key-2026-11
1795824000
b75sZVQmhTBcfnX-bNbGqw
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

`<base64url-hmac-tag>` is a **placeholder**, not a computed signature. In real programs, the secret is looked up from a store by `(clientId, keyId, audience)`; never send secrets inside HTTP requests.

### 6.2. Why Not Simply Replace `//` with `/` Before Signing?

If the sender signs:

~~~text
GET /v1//orders/order-42
~~~

while the verifier auto-corrects it to:

~~~text
GET /v1/orders/order-42
~~~

the signature will fail against a sender that signed the raw target. Even if both collapse slashes, routers may interpret certain variants differently or gateways may redirect before verification. Under this lesson's contract, **reject the input** instead of normalizing, preventing extra spellings for the same resource.

## 7. Java 17: Detecting and Rejecting Double Slashes Before HMAC

The complete snippet below simulates the HMAC signing boundary, focusing on **path validation over an origin-form raw target**. It requires no Spring or external libraries beyond JDK 17.

### 7.1. Source Code

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Locale;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class DoubleSlashHmacDemo {
    private static final String ALGORITHM = "HmacSHA256";
    private static final String VERSION = "hmac-slash-v1";

    private DoubleSlashHmacDemo() {}

    public record Request(
            String method, String rawTarget, String contentType,
            String clientId, String keyId,
            String timestamp, String nonce, byte[] body) {
        public Request {
            if (body == null) {
                throw new IllegalArgumentException("Missing body bytes");
            }
            body = body.clone(); // Snapshot to prevent caller mutation.
        }
        @Override
        public byte[] body() {
            return body.clone();
        }
    }

    private static boolean unreserved(char c) {
        return (c >= 'A' && c <= 'Z')
                || (c >= 'a' && c <= 'z')
                || (c >= '0' && c <= '9')
                || c == '-' || c == '.' || c == '_' || c == '~';
    }

    // Query in this example is signed RAW; this validates characters only,
    // not replacing business parsing or duplicate policies.
    private static void validateRawQuery(String rawQuery) {
        if (rawQuery == null) return;
        if (rawQuery.isEmpty() || rawQuery.length() > 256) {
            throw new IllegalArgumentException("Invalid query size");
        }
        for (int i = 0; i < rawQuery.length(); i++) {
            char c = rawQuery.charAt(i);
            if (unreserved(c) || c == '&' || c == '=') continue;
            if (c == '%' && i + 2 < rawQuery.length()) {
                char hi = rawQuery.charAt(i + 1);
                char lo = rawQuery.charAt(i + 2);
                if (hi < 128 && lo < 128
                        && Character.digit(hi, 16) >= 0
                        && Character.digit(lo, 16) >= 0) {
                    i += 2;
                    continue;
                }
            }
            throw new IllegalArgumentException("Query outside contract");
        }
    }

    public static String validatedRawPath(String rawTarget) {
        if (rawTarget == null || rawTarget.isEmpty()
                || rawTarget.length() > 2048
                || !rawTarget.startsWith("/")
                || rawTarget.indexOf('#') >= 0
                || rawTarget.indexOf('\\') >= 0) {
            throw new IllegalArgumentException("Invalid request target");
        }
        // Printable ASCII only: reject raw control/Unicode chars.
        for (int i = 0; i < rawTarget.length(); i++) {
            char c = rawTarget.charAt(i);
            if (c < 0x21 || c > 0x7E) {
                throw new IllegalArgumentException("Invalid target character");
            }
        }

        int question = rawTarget.indexOf('?');
        String path = question < 0
                ? rawTarget : rawTarget.substring(0, question);
        String query = question < 0
                ? null : rawTarget.substring(question + 1);

        // Check double slash on PATH only, never on full URL.
        if (path.contains("//")) {
            throw new IllegalArgumentException("Double slash in path");
        }
        // Allow /v1/orders and /v1/orders/{id} in this example.
        if (!path.matches("/v1/orders(?:/[A-Za-z0-9_-]{1,64})?")) {
            throw new IllegalArgumentException("Path outside route grammar");
        }
        validateRawQuery(query);
        return path;
    }

    private static String line(String field, int max) {
        if (field == null || field.isEmpty() || field.length() > max
                || field.chars().anyMatch(c -> c < 0x21 || c > 0x7E)) {
            throw new IllegalArgumentException("Invalid signed field");
        }
        return field;
    }

    private static String safeContentType(String contentType) {
        if (contentType == null) return "";
        if (contentType.length() > 128
                || contentType.indexOf('\r') >= 0
                || contentType.indexOf('\n') >= 0) {
            throw new IllegalArgumentException("Invalid Content-Type");
        }
        return contentType.trim().toLowerCase(Locale.ROOT);
    }

    public static byte[] canonicalBytes(Request request)
            throws GeneralSecurityException {
        if (request == null) {
            throw new IllegalArgumentException("Missing request");
        }
        if (!line(request.method(), 12)
                .matches("GET|POST|HEAD|PUT|PATCH|DELETE")) {
            throw new IllegalArgumentException("Unsupported method");
        }
        validatedRawPath(request.rawTarget());
        String clientId = line(request.clientId(), 64);
        String keyId = line(request.keyId(), 64);
        String timestamp = line(request.timestamp(), 20);
        String nonce = line(request.nonce(), 43);
        if (!clientId.matches("[A-Za-z0-9_-]+")
                || !keyId.matches("[A-Za-z0-9_-]+")
                || !timestamp.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException("Invalid metadata");
        }
        final byte[] nonceBytes;
        try {
            nonceBytes = Base64.getUrlDecoder().decode(nonce);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid nonce encoding", ex);
        }
        if (nonceBytes.length < 16 || nonceBytes.length > 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(nonceBytes).equals(nonce)) {
            throw new IllegalArgumentException("Invalid nonce size");
        }

        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(request.body());
        String bodyHex = HexFormat.of().formatHex(digest);
        String canonical = String.join("\n",
                VERSION,
                request.method(),
                request.rawTarget(), // Raw path + raw query per contract.
                safeContentType(request.contentType()),
                clientId,
                keyId,
                timestamp,
                nonce,
                bodyHex);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] key, byte[] message)
            throws GeneralSecurityException {
        if (key == null || key.length != 32 || message == null) {
            throw new IllegalArgumentException("Invalid key/message");
        }
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(key, ALGORITHM));
        return mac.doFinal(message);
    }

    public static String sign(Request request, byte[] key)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(hmac(key, canonicalBytes(request)));
    }

    // Checks MAC only; clock, nonce store, and key status live in receiver.
    public static boolean verifyMac(Request request, byte[] key,
                                    String signature)
            throws GeneralSecurityException {
        if (signature == null || signature.length() != 43) {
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
        byte[] expected = hmac(key, canonicalBytes(request));
        return MessageDigest.isEqual(expected, received);
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        byte[] key = new byte[32];
        new SecureRandom().nextBytes(key); // Demo key only.
        byte[] nonceRandom = new byte[16];
        new SecureRandom().nextBytes(nonceRandom);
        String nonce = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonceRandom);
        String timestamp = Long.toString(Instant.now().getEpochSecond());
        Request original = new Request(
                "GET", "/v1/orders/order-42?view=summary",
                null, "merchant-17", "key-2026-11",
                timestamp, nonce, new byte[0]);

        String signature = sign(original, key);
        require(verifyMac(original, key, signature), "Valid path");

        Request changed = new Request(
                "GET", "/v1/orders/order-99?view=summary",
                null, original.clientId(), original.keyId(),
                timestamp, nonce, new byte[0]);
        require(!verifyMac(changed, key, signature),
                "Path tampering must fail MAC");

        Request changedMethod = new Request(
                "POST", original.rawTarget(), null,
                original.clientId(), original.keyId(),
                timestamp, nonce, new byte[0]);
        require(!verifyMac(changedMethod, key, signature),
                "Method tampering must fail MAC");

        String[] badTargets = {
                "/v1//orders/order-42",
                "//v1/orders/order-42",
                "/v1/orders//order-42",
                "/v1/orders/order-42//",
                "/v1/orders/../order-42",
                "/v1/orders/a%2Fb",
                "/v1/orders/order-42/",
                "https://api.example.test/v1/orders/order-42"
        };
        for (String target : badTargets) {
            try {
                validatedRawPath(target);
                throw new AssertionError("Should reject " + target);
            } catch (IllegalArgumentException expected) {
                // PASS: request target is outside contract.
            }
        }

        // Two encoded slashes sit in QUERY, not in path.
        Request queryWithSlashes = new Request(
                "GET", "/v1/orders/order-42?next=%2F%2F",
                null, original.clientId(), original.keyId(),
                timestamp, nonce, new byte[0]);
        require(verifyMac(queryWithSlashes, key,
                sign(queryWithSlashes, key)), "Encoded query slashes");
        System.out.println("PASS double-slash HMAC/path tests");
    }
}
~~~

Save as `DoubleSlashHmacDemo.java` and run with JDK 17+:

~~~bash
javac DoubleSlashHmacDemo.java
java DoubleSlashHmacDemo
~~~

Expected output:

~~~text
PASS double-slash HMAC/path tests
~~~

### 7.2. Design Explanation

- `validatedRawPath` splits path from query before looking for `//`. Thus `next=%2F%2F` is **not** misclassified as a double slash in the path.
- The path regex restricts allowed routes, simultaneously blocking encoded slashes in paths, dot-segments, semicolons, double slashes, and unintended trailing slashes.
- `canonicalBytes` feeds **the exact request method and raw target** into HMAC. Altering the path or method after signing changes the tag.
- `Mac.getInstance("HmacSHA256")` obtains a standard HMAC implementation; `Mac.init` loads the key. Never hand-roll `SHA-256(secret || message)`.
- `MessageDigest.isEqual` compares **raw HMAC tag bytes** after Base64URL decoding/validation. `String.equals` in the code checks only canonical encoding format.
- `Request` clones the body byte array to reduce the risk of caller mutation after record creation. The HTTP adapter must still enforce size limits before buffering the body.

**Intentional limitations:** this is a **crypto + path validation** example, not a production server. It does not check duplicate signed headers, duplicate query values, business query structure, timestamp freshness against current time, used nonces, audience/key status, or authorization. `safeContentType` handles string formatting only and does not replace an HTTP header parser. Those belong to the outer request receiver and policies.

### 7.3. Why Not Call `contains("//")` on the Full Raw URL?

~~~java
// DO NOT DO THIS: "https://" itself contains two slashes.
boolean reject = fullUrl.contains("//");

// BETTER: capture request target at a trusted boundary,
// split path from query, validate against path grammar.
String path = validatedRawPath(rawTarget);
~~~

The second approach is sound only when `rawTarget` comes from a controlled HTTP source and the gateway did not mutate it out of contract. Once you have only a normalized URI, **the original raw bytes cannot be reliably recovered** with string functions alone.

## 8. Capturing the Raw Path at the Right Place in Java/Spring

### 8.1. Servlet APIs

In a Servlet or Servlet-backed Spring MVC application:

| API | Conceptual value | Caveat |
|---|---|---|
| `request.getRequestURI()` | URI path observed by the container, without query | May already reflect proxy or container rules |
| `request.getQueryString()` | Query provided by container, without `?` | Must be combined per signing contract |
| `request.getServletPath()` | URI portion mapped to servlet | Never assume it equals the client-sent raw target |
| `request.getPathInfo()` | Path info per servlet mapping | May involve container decoding/processing |
| `request.getRequestURL()` | URL reconstructed by container from request | Not an origin-form raw target |

Example assembling target from data **received by the Servlet**:

~~~java
String pathAtServlet = request.getRequestURI();
String rawQueryAtServlet = request.getQueryString();
String targetAtServlet = pathAtServlet
        + (rawQueryAtServlet == null ? "" : "?" + rawQueryAtServlet);

// Validate here before canonicalizing.
String path = DoubleSlashHmacDemo.validatedRawPath(targetAtServlet);
~~~

**Warning:** `targetAtServlet` does not necessarily match the **original edge** request-target bytes, because reverse proxies, HTTP servers, or servlet containers may already have rewritten, decoded, or rejected double slashes. For APIs requiring raw-target signing from the Internet, it is safer to **verify at the edge prior to normalization** or pass original-target metadata from a trusted proxy over a protected internal channel.

Never trust client-supplied `X-Original-URI` or `X-Forwarded-*`. The proxy must strip external values and set metadata strictly from the request it actually received.

### 8.2. Spring Routing and Security Matchers

If a Spring Security matcher protects `/v1/orders/**`, test directly:

~~~text
/v1/orders/123
/v1//orders/123
/v1/orders//123
/v1/orders/%2e%2e/admin
/v1/orders/a%2Fb
~~~

The goal is ensuring the authentication filter and authorizer **see the exact resource** handled by the router. A matcher blocking only one path spelling while the router normalizes to the same handler creates a bypass. Never rely solely on direct controller tests while skipping the gateway/servlet/security filter chain.

### 8.3. HTTP/2 and HTTP/3

In HTTP/2/3, path and query typically live in the `:path` pseudo-header. A gateway translating to HTTP/1.1 may construct a new request line. Tests must establish how **post-translation method, `:path`, and target** enter the canonical request.

Edge cases like automatic redirects, 301/308, 400 rejections, or path rewrites before verification must be tested against the API's concrete goals. Never assume every 404 is a "safe rejection" if another route could still be reached via a normalized path.

## 9. Connecting Double Slashes with Key Rotation, Replay, and Authorization

### 9.1. Valid Path Does Not Imply Valid Principal

A verifier must look up secrets by **(clientId, keyId, audience)**, not merely by path or a global key ID:

~~~text
clientId = merchant-17
keyId    = key-2026-11
audience = payments-api-production
path     = /v1/orders/order-42
~~~

After lookup, check status:

| Key state | Meaning | Handling |
|---|---|---|
| `ACTIVE` | Key currently permitted for verification | Can compute HMAC |
| `VERIFY_ONLY` | Old key during transition window | Verify until deadline; bound overlap |
| `REVOKED` | Revoked key | Reject even when HMAC matches |
| Wrong client/audience | Misconfigured key or impersonation attempt | Reject; never try another tenant's secret |

Each HMAC calculation must call `Mac.init` with the corresponding key record's secret; `mac.reset()` does not switch keys. Secrets should have strong entropy, be provisioned via a secret manager/KMS, and rotate cleanly.

### 9.2. HMAC Does Not Prevent Replay

Suppose an attacker captures a valid request:

~~~text
GET /v1/orders/order-42?view=summary
X-Client-Id: merchant-17
X-Key-Id: key-2026-11
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Signature: <valid-tag>
~~~

Keeping path, query, timestamp, nonce, and HMAC unchanged does not make the copy fresh. If the receiver only recomputes HMAC, both original and replay yield matching MACs.

Illustrative policy:

~~~text
now - 300 <= signedTimestamp <= now + 300
MAC matches secret looked up by client/key/audience
nonceScope = (clientId, keyId, nonce)
reserve nonce atomically, TTL covering entire window
~~~

For example, a shared Redis store across verifiers can use an operation equivalent to `SET nonceKey 1 NX EX 600`; never use separate `GET` then `SET` due to races. Reserve the nonce **only after** the MAC matches to stop forged requests from burning legitimate nonces. If the nonce store is unavailable and replay protection is mandatory, **fail closed**.

For requests with side effects, retries carrying fresh nonces can still repeat mutations; **idempotency** is a separate business control against replays. Signing the path properly does not replace idempotency.

### 9.3. Authentication Differs from Authorization on Normalized Paths

Suppose client `merchant-17` holds a real secret and signs:

~~~text
GET /v1/orders/order-99
~~~

The MAC can verify cleanly because the client signed the request itself. Yet `order-99` belongs to `merchant-42`:

~~~text
authentication:
    principal = merchant-17
    signedPath = /v1/orders/order-99
    hmac = valid

authorization:
    action = orders:read
    resource = order-99
    owner = merchant-42
    decision = DENY
~~~

This constitutes **Broken Object Level Authorization** if the server allows access solely because the HMAC matched. Check ownership/tenant against the final resource **after controlled routing and normalization**. If a matcher protects one path while the router dispatches another, authorization bugs can arise despite flawless signatures.

## 10. Multi-Layer Double-Slash Testing

### 10.1. Path Validation Unit Tests

| Input path/target | Expected under hmac-slash-v1 | Reason |
|---|---|---|
| `/v1/orders` | Accept | Collection endpoint |
| `/v1/orders/order-42` | Accept | Valid ID |
| `/v1/orders/order-42?view=summary` | Accept if query matches grammar | Query split from path |
| `/v1//orders/order-42` | Reject | Double slash in path |
| `//v1/orders/order-42` | Reject | Leading double slash in path |
| `/v1/orders//order-42` | Reject | Double slash before ID |
| `/v1/orders/order-42//` | Reject | Trailing double slash |
| `/v1/orders/order-42/` | Reject | Trailing slash outside route grammar |
| `/v1/orders/../order-42` | Reject | Dot-segment |
| `/v1/orders/%2F` | Reject | Encoded slash forbidden in path |
| `/v1/orders/order%252F42` | Reject | Percent-encoding forbidden in path |
| `/v1/orders\order-42` | Reject | Backslash |
| `https://api.example.test/v1/orders` | Reject | Not an origin-form request target |
| `/v1/orders/order-42?next=%2F%2F` | Accept if query matches grammar | Encoded slashes in query, not path |
| `/v1/orders/order-42?x=//` | Reject per **query rules**, not path | Sample query forbids raw slashes |

**Distinguish rejection points:** some inputs are rejected immediately by the edge HTTP parser, others by path grammar, others by HMAC or business validation. Tests should assert **the exact boundary** where rejection happens rather than assuming identical exceptions/statuses.

### 10.2. Signature Tests

| Action after signing | Expected |
|---|---|
| Keep method/target/body/signed headers/key intact | MAC matches |
| Change `/v1/orders/order-42` to `/v1/orders/order-99` | MAC mismatch |
| Insert double slash into path while keeping old tag | Reject path **before** computing MAC |
| Change `GET` to `POST` | MAC mismatch |
| Change query `view=summary` to `view=full` | MAC mismatch |
| Add/alter a critical signed header | MAC mismatch |
| Alter raw body bytes | MAC mismatch |
| Use secret or key ID of another tenant | No false principal created; MAC rejected |
| Invalid Base64URL signature or not 32 bytes | Reject |

Under a contract **permitting signed double slashes**, the "insert `//`" case should expect a MAC **mismatch** rather than pre-MAC rejection. Expectations must always reflect the official policy rather than test assumptions.

### 10.3. Integration Tests Through the Gateway

Send requests along the real path:

~~~text
Client
  -> WAF/CDN (if present)
  -> reverse proxy/API gateway
  -> HTTP server / Servlet container
  -> HMAC verifier/filter
  -> router/controller
  -> authorization/business
~~~

For each path test, observe:

1. Is the **raw target at the edge** preserved intact?
2. Does the proxy **redirect**, **reject**, or **forward**? If forwarded, did the target change?
3. What is the **target actually signed by the HMAC verifier**?
4. What are the **final handler** and **resource ID**?
5. Did **authorization** check the right principal/resource/tenant?
6. Which **response status** does policy dictate? Were there unintended redirects?

Specifically test both HTTP/1.1 and HTTP/2, leading/middle/trailing double slashes, encoded slashes, dot-segments, queries with encoded URLs, duplicate queries/signed headers, and gateway prefix rewrites.

### 10.4. Replay, Concurrency, and Rotation Tests

| Scenario | Expected |
|---|---|
| Valid request with valid path, fresh nonce | Authenticated |
| Resend exact request inside window | Replay blocked |
| Two nodes receive same nonce concurrently | At most one atomic reservation succeeds |
| Timestamp outside window | Rejected even with valid HMAC |
| Nonce store unavailable | Fail closed |
| Expired `VERIFY_ONLY` key | Rejected |
| `REVOKED` key | Rejected even when path and HMAC match |
| Validly signed path yet resource belongs to another tenant | Denied by authorization |

Never use long `Thread.sleep` calls to test timestamps or expiration; inject a `Clock` and use a proper nonce store to test boundaries. In-memory unit tests prove single-node logic only, not distributed atomicity.

## 11. Troubleshooting and Operational Observability

When an HMAC request fails behind a proxy, diagnose step by step:

1. **Verify independent HMAC-SHA-256 test vectors** (e.g., RFC 4231) before suspecting the crypto provider.
2. **Compare canonical bytes with test fixtures** on sender and verifier; separate method, raw target, signed headers, and body digest.
3. **Compare targets at each boundary** (gateway/container/filter) using non-sensitive payloads; never log raw secrets or PII.
4. **Check normalization:** double slashes, dot-segments, percent-encoding, query ordering, and prefix rewrites.
5. **Check key lookup** by client ID, key ID, and audience; identify key rotation/revocation.
6. **Check timestamp/nonce:** clock skew, duplicate nonces, and atomic reservations.
7. **Check routing and authorization:** a valid HMAC can still return 403 if the resource is unauthorized.

Useful metrics: `invalid_target`, `double_slash_rejected`, `invalid_signature`, `stale_timestamp`, `replayed_nonce`, `key_not_allowed`, `permission_denied`. Do not return key-existence details or expected signatures to Internet callers.

### 11.1. Common HTTP Status Codes

| Scenario | Reference response |
|---|---|
| Path outside grammar, forbidden double slash | 400 Bad Request or equivalent validation response |
| Invalid signature | 401 Unauthorized per authentication contract |
| Valid principal lacking resource permission | 403 Forbidden, sometimes 404 to limit information disclosure |
| Body too large | 413 Content Too Large |
| Mandatory nonce store unavailable | 503 Service Unavailable or appropriate infrastructure error status |

Avoid publicly distinguishing "nonexistent key" from "wrong signature" if doing so enables enumerating identities/key IDs. Internally, secure logs can retain reason codes and trace IDs.

## 12. Common Mistakes

1. **Checking `fullUrl.contains("//")`:** falsely blocks `https://` or queries while missing URI boundaries.
2. **Silently collapsing slashes before HMAC without a contract:** sender and receiver sign different bytes.
3. **Signing only the route template:** `/v1/orders/{id}` fails to bind the signature to `order-42`.
4. **Signing raw paths while the router normalizes differently:** policy and handler see two different resources.
5. **Assuming `%2F` and `/` are always equivalent:** decoding can alter segments or trigger double decoding.
6. **Trusting client-sent `X-Original-URI`:** lets callers spoof metadata used to compute HMAC.
7. **Testing only controllers:** misses gateway slash merging, CDN redirects, or servlet filter bypasses.
8. **Omitting audience binding:** same secret and canonical target can be replayed against another service.
9. **Assuming valid HMAC prevents replay:** requires signed timestamp/nonce and shared atomic store.
10. **Assuming valid HMAC grants access:** requires authorization on the final resource.

## 13. Practice Exercises

**Exercise 1 — Identifying slashes:** Given `https://api.example.test/v1/orders`, `/v1//orders`, and `/v1/orders?next=https://x.test/a`, identify which has a **double slash in the path**. Why is running `contains("//")` on the whole string wrong?

**Exercise 2 — Path vs. query:** Write code splitting path and query on an origin-form target. Test with `/v1/orders/order-42?next=%2F%2F` and `/v1//orders/order-42?view=full`.

**Exercise 3 — Signing raw path:** Sender signs `GET /v1/orders/order-42`; attacker alters it to `GET /v1//orders/order-42`. Describe the outcome if the contract **rejects double slashes**, vs. if the contract **permits arbitrary raw paths**.

**Exercise 4 — Gateway rewrite:** Client signs `/external/v1/orders/123`; gateway strips the prefix and merges slashes. Would you verify at the edge or at the backend? If at the backend, which source metadata can be trusted and how must it be protected?

**Exercise 5 — Encoded slash:** Compare `/files/a%2Fb`, `/files/a/b`, and `/files/a%252Fb`. Explain how single decoding and double decoding alter routing; choose a policy if the API does not need IDs containing slashes.

**Exercise 6 — Security matcher:** Spring Security protects `/v1/admin/**`, yet a proxy or router turns `/v1//admin/x` into `/v1/admin/x`. Design an integration test proving the policy cannot be bypassed.

**Exercise 7 — Key rotation/replay:** A request has a valid path and matching MAC, yet the key is `REVOKED` or the nonce was already used. At which stage must it fail? Why does path normalization not solve these two issues?

**Exercise 8 — Resource permissions:** Client A validly signs `GET /v1/orders/order-of-client-B`. Distinguish what authentication verifies from what authorization must deny.

## 14. Conclusion

**Double slashes in HTTP paths** normally represent **empty segments**, yet gateways, routers, and frameworks may handle them differently. This matters for HMAC request authentication because **HMAC protects only the exact signed byte sequence**, without guaranteeing downstream layers interpret the path identically. An API needing no empty segments can **reject double slashes at a trusted boundary**; APIs that must support richer forms need exact canonicalization specs and end-to-end tests. Either way, sign method and URI per contract, test proxies/gateways, bind secrets to client/audience, prevent replay with timestamps/nonces, manage key rotation, and **authorize against the final resource**.

**References:**

- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): path segments, percent-encoding, authority, and network-path references.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, request semantics, and methods.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target, origin-form, and request-line.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): `:path` and `:method` pseudo-headers.
- [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104): keyed-hash authentication mechanism.
- [Java SE 17 — javax.crypto.Mac](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): computing HMAC-SHA-256 via JCA.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): reference standard for signing HTTP components. The `hmac-slash-v1` contract is illustrative only and **does not claim RFC 9421 compliance**.
