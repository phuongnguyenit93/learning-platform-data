# Query Injection in HMAC Request Authentication

## Lesson Objectives

In the **Query canonicalization** chapter, **query injection** refers to situations where untrusted data alters the **structure or interpretation** of the URL's query portion. A string intended as a single parameter value can be misinterpreted as a new parameter, a duplicate-name value, or a different business directive. The risk is especially acute when the HTTP client, gateway, HMAC verifier, and handler **parse queries using inconsistent rules**.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module's goal is designing HTTP request authentication using HMAC with a **shared secret** and a canonical request containing the method, URI, headers, or body per a signing contract; practicing MAC verification, timestamp/nonce replay protection, key rotation, proxy/gateway testing, and separating **authentication** from **authorization**.

After completing this lesson, you will be able to:

- Distinguish **query injection**, HTTP parameter pollution (HPP), and other injection classes such as SQL injection.
- Explain scenarios involving `&`, `=`, `?`, `+`, `%26`, `%3D`, `%2526`, and percent-decoding order.
- Identify steps where **one representation is signed yet a different representation is processed**, even when the HMAC signature remains valid.
- Choose an explicit canonical query contract covering duplicate parameters, undeclared parameters, ordering, encoding, empty values, and source of truth.
- Implement a Java 17 example with strict query grammar, HMAC-SHA256, query-tampering tests, and pinpoint what must be added in a real HTTP server.
- Combine query validation with a credential registry, timestamp/nonce, proxy/gateway, key rotation, per-tenant authorization, and business idempotency.

## 1. What Is Query Injection?

In an HTTP request-target, the query is the part following `?`:

```http
POST /v1/payouts?tenant=merchant-42&mode=standard HTTP/1.1
Host: payments.example.test
Content-Type: application/json

{"amount":120000,"currency":"VND"}
```

In this illustrative API, the server specifies exactly two parameters: `tenant` (business target) and `mode` (operation mode). Yet **generic URI syntax does not require every system to use `&` to separate parameters or `=` to separate name/value**. Those are application-chosen conventions. Consequently, a signing contract must publish **parser rules**, not merely say "sign the query."

### 1.1. When Data Becomes Syntax

Unsafe URL-building code example:

```java
String tenantInput = "merchant-42&mode=urgent";
String target = "/v1/payouts?tenant=" + tenantInput
        + "&mode=standard";

// /v1/payouts?tenant=merchant-42&mode=urgent&mode=standard
```

The original intent was setting `tenantInput` as **the single value of `tenant`**. Raw string concatenation turned `&mode=urgent` into **a new parameter pair**. With two `mode` parameters present, different parsers may:

- select the first value (`urgent`);
- select the last value (`standard`);
- return a list of both;
- or reject the request.

If the gateway/HMAC verifier chooses **last** while the handler chooses **first**, verification and authorization may evaluate one value while execution uses the other.

### 1.2. Query Injection Differs from SQL Injection

**Query injection** here concerns the structure of **HTTP query parameters**, not implicitly SQL injection. Prepared statements preventing SQL injection at the database **do not resolve** URL parsing disagreements. Conversely, even if a URL is canonicalized and HMAC-signed, SQL queries must still use **parameterized queries**.

HMAC signs bytes per contract. It is not an all-purpose business validator and cannot automatically strip query injection.

## 2. Query Representations Prone to Divergent Interpretation

### 2.1. Duplicate Keys — HTTP Parameter Pollution

```text
?tenant=merchant-42&mode=urgent&mode=standard
?tenant=merchant-42&tenant=merchant-99&mode=standard
?mode=standard&tenant=merchant-42&mode=urgent
```

HTTP URIs define no global "first value wins" or "last value wins" rule. Each framework, library, and configuration can behave differently. If a parameter governing **tenant, permission, amount, or operation mode** is single-valued, the safe choice is **rejecting duplicate names**.

Multi-valued parameters like `tag=a&tag=b` can still be valid, provided the API explicitly specifies whether duplicate names are permitted, whether order is preserved, whether empty values are valid, and whether canonicalization retains all elements.

### 2.2. Delimiters `&`, `=`, and a Second `?`

```text
?tenant=merchant-42&mode=standard
?tenant=merchant-42=extra&mode=standard
?tenant=merchant-42&&mode=standard
?tenant=merchant-42;mode=urgent
?tenant=merchant-42?mode=urgent
```

In many APIs, `&` separates pairs and the first `=` separates name/value. Some legacy parsers treat `;` as a separator while others treat it as data. A second `?` can appear inside a query without starting a new query.

The decisive factor is not what a character "ought to mean" in a developer's memory, but **whether the verifier's parser and the handler's parser follow the exact same contract**.

### 2.3. Percent-Encoding and Decoding Order

```text
%26 -> &        %3D -> =
%3F -> ?        %25 -> %
%2B -> +        %20 -> space
```

Example:

```text
?tenant=merchant-42%26mode%3Durgent&mode=standard
```

If the parser splits into pairs **first**, and then percent-decodes **each value**, `%26mode%3Durgent` stays data inside `tenant`. However, if middleware percent-decodes **the entire query before splitting**, the string becomes:

```text
?tenant=merchant-42&mode=urgent&mode=standard
```

creating a brand-new `mode` parameter. A decode step in the wrong place changes **structure** rather than merely decoding a value representation.

### 2.4. Double Encoding — Decoding Across Multiple Hops

```text
%2526 --decode 1--> %26 --decode 2--> &
%253D --decode 1--> %3D --decode 2--> =
```

If a gateway decodes before forwarding and the backend decodes again, a string initially free of `&` turns into a separator. Define the exact decode point and decode count in the contract, avoiding differing behavior across layers.

### 2.5. `+`, `%20`, and Form Encoding

In generic URIs, `+` is the plus character. Under `application/x-www-form-urlencoded`, `+` typically represents **a space**, whereas `%2B` represents **a literal plus**:

```text
?q=hello+world
?q=hello%20world
?q=hello%2Bworld
```

These strings have **different raw bytes**, and parsing depends on the encoding published by the API. Java's `URLEncoder` follows **form-encoding** rules, not universal URI canonicalization.

### 2.6. Parameter Names, Empty Values, and Parser Differences

```text
?tenant=merchant-42
?Tenant=merchant-42
?tenant=
?tenant
?tenant=merchant-42&
?tenant=merchant-42&&mode=standard
```

These inputs differ structurally. Some parsers equate `tenant` and `Tenant`; others treat them as distinct. Some systems distinguish "missing `=`" from "present `=` with empty value," while others merge them.

For security-critical APIs, pick **a single syntax or published set of representations**; reject out-of-contract cases instead of guessing silently.

### 2.7. Conflicts Across Query, Header, and Body

```text
Query:  ?tenant=merchant-42
Header: X-Tenant-Id: merchant-99
Body:   {"tenant":"merchant-99"}
```

If the verifier takes the tenant from the query while the handler reads it from a header or body, the risk is not just encoding—it is **diverging sources of truth**. The API must designate the **authoritative** field, sign all semantically influential fields per contract, and verify the selected tenant against server-side permissions. Never trust `X-Role`/`X-Scope`/`X-Tenant-Id` solely because the request carries a valid signature over **a different part**.

## 3. Why a Valid HMAC Alone Is Insufficient

HMAC protects the bytes **selected for signing**; it does not prove those bytes are semantically valid.

**Case A — Attacker alters raw query after signing.** If `tenant=merchant-42` is covered by HMAC and changed to `merchant-99`, the verifier reconstructing the canonical request from the received raw target produces a different MAC. That is what HMAC prevents.

**Case B — Client holding the secret signs an ambiguous query.** A valid client can still sign `?tenant=merchant-42&mode=urgent&mode=standard`. A matching MAC does **not** make duplicate keys valid. The server must still enforce query schema and authorization.

**Case C — Verifier signs a subset while handler reads the full query.** If the verifier retains only `mode=standard` and drops a duplicate `mode=urgent`, the MAC validates data from which **information was stripped**, while the business handler executes the other value.

**Case D — Gateway mutates before/after verification.** Reordering queries, decoding delimiters, or appending parameters can break the MAC or cause the backend to process a different request than what was verified.

### 3.1. Three Canonical Query Strategies

| Strategy | Canonical bytes | Risks to control |
| --- | --- | --- |
| **Raw target** | Signs exact path + `?` + raw query at verification point. | Gateway must preserve representation; still must enforce parser validation and authorization. |
| **Parsed/canonical query** | Parses all name/value pairs, applies standard ordering and encoding, re-serializes. | Duplicate keys, multi-value, empty, plus/space, Unicode, percent-decoding, sort byte basis. |
| **Parameter subset** | Signs only designated fields. | Any unsigned field **must not** affect routing, authorization, or business logic; otherwise reject or sign it too. |

No single canonical query suits every HMAC service. This lesson chooses **raw target with a strict schema**, well suited to demonstrating query-injection controls.

## 4. Signing Contract `query-strict-v1`

Suppose the API publishes:

```text
POST /v1/payouts?tenant=<tenantId>&mode=<mode>
```

Rules of this **educational contract**:

1. Exact method `POST`, exact path `/v1/payouts`; no method overrides supported.
2. Raw query must contain **exactly two pairs in exact order**: `tenant` first, `mode` second. No unknown parameters, duplicates, empty pairs, or extra `?`.
3. `tenantId` is 1–64 characters from `[A-Za-z0-9_-]`. `mode` is `standard` or `urgent`. This is a sample API policy, not a universal HTTP restriction.
4. No percent-encoding, `;`, spaces, `+`, or fragments accepted. Because valid values contain only safe ASCII, no decoding is needed for tenant IDs.
5. Exact Content-Type `application/json`. Body hash is computed from **received HTTP payload bytes** prior to JSON parsing/re-serialization. This contract accepts only absent or `identity` Content-Encoding.
6. `clientId`, `keyId`, timestamp/nonce, audience, method, raw target, and body hash are included in the signature.
7. Signed headers must each be **single-valued**, with no CR/LF or ambiguous duplicates.
8. Verifier and handler must use **the exact same validated tenant/mode values**; never re-parse the query with different rules after verification.

Illustrative request:

```http
POST /v1/payouts?tenant=merchant-42&mode=standard HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-Client-Id: payout-worker-prod
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: BVLOV3evw9S3Zewpz5JgYQ
X-Content-SHA256: <base64url-sha256-body>
X-Signature: <base64url-hmac-sha256>

{"amount":120000,"currency":"VND"}
```

The fixed timestamp and `<...>` strings are merely placeholders for explanation; real requests must use the current time and a signature computed from the shared secret.

### 4.1. 11-Line Canonical Request

```text
HMAC-SHA256
query-strict-v1
payments-api-prod
payout-worker-prod
key-2026-11
POST
/v1/payouts?tenant=merchant-42&mode=standard
application/json
<base64url-sha256-body>
1795800000
BVLOV3evw9S3Zewpz5JgYQ
```

| Line | Field | Rule |
| --- | --- | --- |
| 1 | `HMAC-SHA256` | Algorithm label; Java JCA uses `HmacSHA256`. |
| 2 | `query-strict-v1` | Version pinning grammar and encoding. |
| 3 | `payments-api-prod` | Trusted audience from server configuration/registry. |
| 4–5 | Client ID, key ID | Signed and looked up for credential; not yet authenticated before MAC. |
| 6 | `POST` | Signed method; overrides rejected. |
| **7** | Raw target | Full `/v1/payouts?...` matching grammar, **never omitting query parameters**. |
| 8 | `application/json` | Validated Content-Type header. |
| 9 | Base64URL(SHA-256(exact body)) | Hashes payload bytes without JSON re-serialization. |
| 10 | Unix epoch seconds | Signed timestamp to bound request age. |
| 11 | Nonce | Unpadded Base64URL of 16 random bytes. |

The contract joins fields with **a single LF (`\n`)**, UTF-8, **no trailing LF**, and forbids CR/LF inside signed fields. The HMAC-SHA256 MAC is 32 bytes, encoded as 43 characters in unpadded Base64URL.

**Note:** signing the raw query verbatim does not allow the backend to interpret it arbitrarily. The backend may process only a **ValidatedQuery** that passed grammar, HMAC, and authorization checks.

### 4.2. Why Not Sort the Query in This Example?

Some protocols choose to **sort names/values** during canonicalization. That can be valid if sorting before/after encoding, duplicates, multivalues, empty/null, `+`, Unicode, and percent-encoding are all explicitly specified. Here, fixed ordering eliminates ambiguity. Switching to sorting requires a new version and test vectors; the server must never silently sort queries for clients signing raw targets.

## 5. Building Queries from Untrusted Input

### 5.1. Never Concatenate Arbitrary Values Directly

```java
String target = "/v1/search?q=" + searchInput;
// searchInput = "hello&admin=true" injects an extra query parameter.
```

For APIs with free-form query values (e.g., Unicode search strings):

1. Treat input as a **value** per schema, never as a pre-validated query fragment.
2. Use a URI builder with APIs adding **name and value separately**; explicitly choose percent-encoding, UTF-8, and form- vs. URI-encoding rules.
3. Build the final raw request-target and sign **the exact bytes that will be sent**, rather than signing a Map before the HTTP client mutates it.
4. On the receiving side, check every parameter, duplicate, and encoding under **the same contract** before using values.
5. If a proxy/gateway transforms queries, place verification where **the effective query cannot change meaning post-verification**.

Java `URLEncoder` example for **`application/x-www-form-urlencoded`** rules:

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String input = "trà & bánh";
String encoded = URLEncoder.encode(input, StandardCharsets.UTF_8);
String target = "/v1/search?q=" + encoded;
// URLEncoder uses '+' for space. The server must decode under the same contract.
```

**Never encode an entire URL** with `URLEncoder`: it is not a general URI normalizer and turns structural `/`, `?`, or `&` into data. Under `query-strict-v1`, `tenant` and `mode` allow only safe ASCII so no percent-encoding is needed; inputs with `&`, `%`, or spaces are rejected.

### 5.2. Parse Once and Pass the Validated Query Through All Layers

```text
Raw request-target + method + body
            |
            v
Strict parser -> ValidatedQuery(tenant, mode)
            |
            +----> canonical request + HMAC verify
            |
            +----> authenticated principal / tenant authorization
            |
            +----> handler uses the exact same ValidatedQuery
```

This avoids the verifier reading `getParameter("tenant")` from parser A while the handler reads from parser B under different rules. If layers must re-parse, prove compatibility with test vectors and verify the final route/effective resource.

### 5.3. Signature in Query vs. in Header?

This example places the signature in **`X-Signature`**, not in the query. If a real API uses `?sig=...`, you must specify how to strip **exactly one** `sig` from canonical input, handle duplicate `sig`, ordering, and encoding—never delete all unknown parameter names. Signing a query containing the signature itself creates self-reference without explicit exclusion rules.

Placing the MAC in a header is usually simpler and lowers the risk of signatures leaking into URL logs, browser histories, telemetry, or URL caches.

## 6. Java 17: Rejecting Query Injection Before Processing

This example uses JDK 17+ and standard APIs only. It is **not a complete HTTP server**: it simulates request data captured at a trust boundary where both sides share a secret. The focus is a parser accepting only the published raw target, never dropping unknown parameters or choosing first/last duplicate values.

### 6.1. Complete Program

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Arrays;
import java.util.Base64;
import java.util.Objects;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class QueryInjectionHmacDemo {
    private static final String AUDIENCE = "payments-api-prod";
    private static final Pattern TARGET = Pattern.compile(
            "/v1/payouts\\?tenant=([A-Za-z0-9_-]{1,64})&mode=(standard|urgent)");
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");
    private static final Pattern TIMESTAMP =
            Pattern.compile("[1-9][0-9]{0,18}");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder B64_DECODER =
            Base64.getUrlDecoder();

    private QueryInjectionHmacDemo() {}

    record RequestData(
            String method, String rawTarget, String contentType,
            byte[] body, String clientId, String keyId,
            String timestamp, String nonce) {
        RequestData {
            body = Objects.requireNonNull(body, "body").clone();
        }
        @Override public byte[] body() {
            return body.clone();
        }
    }

    record ValidatedQuery(String tenant, String mode) {}
    record SignedHeaders(String bodyHash, String signature) {}

    static ValidatedQuery parseStrict(RequestData r) {
        if (!"POST".equals(r.method())
                || !"application/json".equals(r.contentType())) {
            throw new IllegalArgumentException("Invalid method/content-type");
        }
        String rawTarget = r.rawTarget();
        if (rawTarget == null || rawTarget.length() > 2048) {
            throw new IllegalArgumentException("Invalid raw target");
        }

        // matches() checks the ENTIRE target. Duplicate keys, unknown
        // params, and percent-encoded delimiters are all rejected.
        Matcher matcher = TARGET.matcher(rawTarget);
        if (!matcher.matches()) {
            throw new IllegalArgumentException("Invalid query grammar");
        }
        if (r.body().length > 1_048_576) {
            throw new IllegalArgumentException("Body too large");
        }
        if (r.clientId() == null || !ID.matcher(r.clientId()).matches()
                || r.keyId() == null || !ID.matcher(r.keyId()).matches()) {
            throw new IllegalArgumentException("Invalid client/key ID");
        }
        if (r.timestamp() == null ||
                !TIMESTAMP.matcher(r.timestamp()).matches()) {
            throw new IllegalArgumentException("Invalid timestamp");
        }
        String nonce = r.nonce();
        if (nonce == null || !NONCE.matcher(nonce).matches()) {
            throw new IllegalArgumentException("Invalid nonce syntax");
        }
        byte[] decoded = B64_DECODER.decode(nonce);
        if (decoded.length != 16
                || !B64.encodeToString(decoded).equals(nonce)) {
            throw new IllegalArgumentException("Noncanonical nonce");
        }
        return new ValidatedQuery(matcher.group(1), matcher.group(2));
    }

    static String sha256Body(byte[] body)
            throws GeneralSecurityException {
        return B64.encodeToString(
                MessageDigest.getInstance("SHA-256").digest(body));
    }

    static String canonical(RequestData request, String hash) {
        parseStrict(request);
        // Exactly 11 fields, LF-joined, no trailing LF.
        return String.join("\n",
                "HMAC-SHA256", "query-strict-v1", AUDIENCE,
                request.clientId(), request.keyId(), request.method(),
                request.rawTarget(), request.contentType(),
                hash, request.timestamp(), request.nonce());
    }

    static byte[] hmac(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    static SignedHeaders sign(RequestData request, byte[] secret)
            throws GeneralSecurityException {
        String hash = sha256Body(request.body());
        return new SignedHeaders(
                hash, B64.encodeToString(hmac(secret, canonical(request, hash))));
    }

    static boolean verifyMac(RequestData received, SignedHeaders headers,
                             byte[] secret)
            throws GeneralSecurityException {
        if (headers == null || headers.bodyHash() == null
                || headers.signature() == null) {
            return false;
        }
        try {
            String actualHash = sha256Body(received.body());
            if (!actualHash.equals(headers.bodyHash())) {
                return false;
            }
            String encoded = headers.signature();
            if (!encoded.matches("[A-Za-z0-9_-]{43}")) {
                return false;
            }
            byte[] supplied = B64_DECODER.decode(encoded);
            if (supplied.length != 32
                    || !B64.encodeToString(supplied).equals(encoded)) {
                return false;
            }
            byte[] expected = hmac(secret, canonical(received, actualHash));
            return MessageDigest.isEqual(expected, supplied);
        } catch (IllegalArgumentException ex) {
            return false;
        }
    }

    static RequestData withTarget(RequestData r, String newTarget) {
        return new RequestData(r.method(), newTarget, r.contentType(),
                r.body(), r.clientId(), r.keyId(), r.timestamp(), r.nonce());
    }

    static boolean grammarRejects(RequestData r) {
        try {
            parseStrict(r);
            return false;
        } catch (IllegalArgumentException ex) {
            return true;
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        SecureRandom random = new SecureRandom();
        byte[] secret = new byte[32]; // Simulates provisioning only.
        random.nextBytes(secret);
        byte[] nonceBytes = new byte[16];
        random.nextBytes(nonceBytes);

        RequestData original = new RequestData(
                "POST", "/v1/payouts?tenant=merchant-42&mode=standard",
                "application/json",
                "{\"amount\":120000,\"currency\":\"VND\"}"
                        .getBytes(StandardCharsets.UTF_8),
                "payout-worker-prod", "key-2026-11",
                Long.toString(Instant.now().getEpochSecond()),
                B64.encodeToString(nonceBytes));

        SignedHeaders signed = sign(original, secret);
        System.out.println("Original signature valid: "
                + verifyMac(original, signed, secret));

        RequestData changedTenant = withTarget(original,
                "/v1/payouts?tenant=merchant-99&mode=standard");
        System.out.println("Changed tenant accepted: "
                + verifyMac(changedTenant, signed, secret));

        RequestData duplicateMode = withTarget(original,
                "/v1/payouts?tenant=merchant-42&mode=urgent&mode=standard");
        System.out.println("Duplicate mode rejected: "
                + grammarRejects(duplicateMode));

        RequestData encodedSeparator = withTarget(original,
                "/v1/payouts?tenant=merchant-42%26mode%3Durgent&mode=standard");
        System.out.println("Encoded separator rejected: "
                + grammarRejects(encodedSeparator));

        RequestData unknownParam = withTarget(original,
                "/v1/payouts?tenant=merchant-42&mode=standard&debug=true");
        System.out.println("Unknown parameter rejected: "
                + grammarRejects(unknownParam));

        Arrays.fill(secret, (byte) 0);
    }
}
```

Expected output:

```text
Original signature valid: true
Changed tenant accepted: false
Duplicate mode rejected: true
Encoded separator rejected: true
Unknown parameter rejected: true
```

**Analysis:** When `tenant` changes from `merchant-42` to `merchant-99`, syntax stays valid yet **the old MAC fails**. When duplicate `mode`, encoded separators, or unknown `debug` appear, `parseStrict` rejects **the entire raw target** before an operation can run. `verifyMac` computes the MAC from the **actually received** raw target, never from a Map that discarded order or duplicates.

**Intentional limitations:** The code does not directly read HTTP headers, verify Content-Encoding, duplicate headers, timestamp skew, nonce stores, key status in a registry, or per-tenant authorization. A real server must read request bytes at a trusted inspection point, look up the secret by `(clientId, keyId)`, prevent replays, and authorize—never accepting a client-sent canonical string as the source of truth.

### 6.2. Valid Schema, Valid MAC, and Valid Permission Are Three Separate Conditions

```text
Query syntax valid
    AND registered credential + signature valid
    AND timestamp fresh + nonce unused
    AND authorized principal for tenant/mode/action
    => request may be processed
```

A client holding a valid shared secret can still **sign** a request for `tenant=merchant-99`. Hence a valid MAC does not mean `merchant-99` belongs to the client.

## 7. Proxies/Gateways: Which Query Was Signed?

```mermaid
sequenceDiagram
    participant C as Client SDK
    participant G as Proxy / gateway
    participant V as HMAC verifier
    participant B as Business service
    C->>G: POST /v1/payouts?tenant=merchant-42&mode=standard
    Note over G: May sort, decode, append, or filter query
    G->>V: Raw target at verification point
    V->>V: Validate grammar, build canonical, verify MAC
    alt Invalid grammar/MAC
        V-->>C: 400/401 per contract
    else Valid
        V->>B: Principal + validated query over trusted channel
        B->>B: Authorize effective tenant/operation
    end
```

| Intermediate operation | Before/after example | Consequence |
| --- | --- | --- |
| Reordering | `tenant=m42&mode=standard` → `mode=standard&tenant=m42` | Query violates v1 grammar and differs from signed bytes. |
| Adding a key | `...&mode=standard` → `...&mode=standard&debug=true` | Must not strip unknown keys and verify the reduced query. |
| Decoding delimiter | `%26mode%3Durgent` → `&mode=urgent` | Value turns into new syntax if whole query is decoded before splitting. |
| Merging duplicates | `mode=urgent&mode=standard` → `mode=standard` | Loses evidence that original request held two values. |
| Form encoding | `q=a+b` → `q=a%20b` | Raw bytes differ even though form parsers equate them. |
| Path rewrite | `/public/v1/payouts` → `/v1/payouts` | Client and verifier see different raw targets. |
| HTTP version bridging | HTTP/1.1 request-target → HTTP/2 `:path` | Requires accurate method and raw target mapping at trust boundary. |

**Verify at the gateway:** the gateway validates before lossy rewrites/parsing, claims the nonce, and passes the authenticated principal and validated operation to the backend over a protected trusted channel. The edge must strip internet-supplied principal headers.

**Verify at the backend:** the gateway must preserve the signed raw target or supply original metadata reconstructed via a tamper-resistant internal mechanism. The backend must never trust `X-Original-URI` sent from the internet by clients.

If the gateway strips a parameter before the verifier, the verifier **cannot deduce** that the original request omitted it. The contract must establish who authoritatively receives/validates the query and how verified data passes to the handler.

### 7.1. HTTP Clients Can Also Mutate Raw Queries

An SDK might accept a parameter Map and automatically sort, percent-encode, or transform `+` when issuing the request. **Signing the Map before the builder generates the final URL** can yield signature mismatches.

For an HMAC SDK, sign **the actual outgoing request-target**, or encapsulate canonicalization and HTTP transport in one component. Tests should inspect the raw request emitted by the HTTP client, not only unit-test the query-building helper.

## 8. Complete Authentication and Anti-Replay Flow

HMAC is meaningful only inside **a complete control chain**. For `POST /v1/payouts`, the server can execute:

1. **Ingress and bounds:** check HTTP syntax, request/query/body sizes, framing, duplicate signed headers, method, and Content-Type; protect parsers from ambiguous fields. Do not invoke the business handler prematurely.
2. **Validate query per contract:** extract raw request-target at the chosen verification boundary; validate the entire query against the schema. Use an immutable `ValidatedQuery` for subsequent steps.
3. **Look up credential:** treat `clientId`, `keyId` as **unverified claims**; look up the registry by **pair `(clientId, keyId)`**, checking audience `payments-api-prod`, key state, expiration, and algorithm `HmacSHA256`. Load the secret from server storage, never from the request.
4. **Check timestamp:** allow skew, e.g., **±300 seconds**, against a synchronized server clock. Timestamp must be covered by the MAC; never trust it before the HMAC verifies.
5. **Rebuild canonical and compute HMAC:** hash exact body bytes, check `X-Content-SHA256`, use method/raw target/content-type/client/key/timestamp/nonce per contract; compute MAC with the registered secret. Decode the Base64URL signature and compare **MAC bytes** with `MessageDigest.isEqual`.
6. **Anti-replay:** after the MAC passes, record the nonce once in a shared store using an **atomic put-if-absent** operation. Reject used nonces or when uniqueness cannot be guaranteed.
7. **Construct authenticated client principal:** read scopes/tenants/owner/audience from the server-managed registry, not from `X-Role` headers or caller-supplied queries.
8. **Authorization:** check `payouts:create`, permitted tenant, permitted mode, and resource business state using **the exact signed validated query**.
9. **Business processing:** for payouts/transfers, enforce transactions and required idempotency to prevent duplicate transactions.

Pseudocode example:

```text
received = parseHttpRequestWithLimits()
validated = strictQueryParser(received.rawTarget)
if !validSyntax(received.signedHeaders, received.contentEncoding):
    reject 400

credential = registry.find(received.clientId, received.keyId)
if credential not eligible for audience/algorithm: reject 401
if abs(nowSeconds - signedTimestampSeconds) > 300: reject 401

canonical = buildFromActualReceivedRequest(received, validated)
if !constantTimeHmacVerify(credential.secret, canonical, received.signature):
    reject 401

if !nonceStore.claimOnce(audience, clientId, keyId, nonce, ttl=610s):
    reject 401

principal = createPrincipalFromTrustedRegistry(credential.client)
if !authorize(principal, validated.tenant, validated.mode, "payouts:create"):
    reject 403

createPayoutWithIdempotency(principal, validated, received.body)
```

When allowing ±300 seconds of timestamp skew, a request arriving at the earliest boundary can remain valid for nearly **600 seconds** afterward; a nonce TTL of e.g. **610 seconds from claim** leaves a small margin. The nonce store must be shared across instances with atomic claims (Redis `SET ... NX EX` is one example); never split `GET` then `SET`.

### 8.1. Three Distinct Protection Layers

| Layer | Question answered | Does not solve |
| --- | --- | --- |
| **Schema/query validation** | Does the query have permitted structure and values? | Whether the sender knows the secret. |
| **HMAC authentication + freshness** | Which credential signed these bytes and is the request replayed? | Whether the sender has rights to the specific tenant or mode. |
| **Authorization + business idempotency** | Is the client allowed to execute and has the operation already run? | Does not validate signatures or raw query integrity. |

If a legitimate client uses its own secret to sign `tenant=merchant-99`, the MAC may pass, yet authorization must still reject if the client is allowed only `merchant-42`.

### 8.2. Replay, Retry, and Idempotency

**Replay** means resending the exact signed request with the old timestamp/nonce; the HMAC may still pass. The shared nonce store blocks subsequent attempts.

**A retry with a fresh nonce** has a valid HMAC and passes replay checks, yet the same payout payload can still create **two transfers** unless business logic has its own idempotency mechanism. Bind an `Idempotency-Key` under the signing contract or tightly to the principal/operation, persist outcomes, and coordinate concurrency at the transaction layer.

### 8.3. Key Rotation and Changing Query Contracts

**Key rotation:** same `clientId` with a different `keyId`/secret; the server may accept the old key in `RETIRING` state during a bounded transition window. Once `REVOKED`, reject even if the mathematical MAC still matches. Generate **independent fresh keys**, not just new key ID names.

**Contract migration:** adding new parameters, changing sort order, allowing duplicates/multivalues, or encoding Unicode changes **canonicalization and semantics**. Publish `query-v2` with clear rules and fresh test vectors. Never automatically try multiple query-parsing methods until one signature matches: that creates ambiguity zones across versions.

## 9. Query Injection Test Matrix in HMAC

Tests should compare **raw target at client**, **raw target at verifier**, **validated tenant/mode**, **actual operation at handler**, and authorization decision. Asserting only a `401` status does not distinguish whether the failure came from key, body hash, query grammar, or nonce.

| Scenario | Input/mutation | Expected outcome under `query-strict-v1` |
| --- | --- | --- |
| Valid request | `?tenant=merchant-42&mode=standard` | Grammar passes; signature matches if all other checks pass. |
| Duplicate mode | `?tenant=merchant-42&mode=urgent&mode=standard` | **Reject**; do not pick first/last value. |
| Duplicate tenant | `?tenant=merchant-42&tenant=merchant-99&mode=standard` | Reject; do not pick tenant arbitrarily. |
| Unknown parameter | `?tenant=merchant-42&mode=standard&debug=true` | Reject; do not strip `debug` and verify reduced query. |
| Reordered parameters | `?mode=standard&tenant=merchant-42` | Reject because it violates contract grammar. |
| Empty value | `?tenant=&mode=standard` | Reject. |
| Missing equals sign | `?tenant&mode=standard` | Reject. |
| Empty pair | `?tenant=merchant-42&&mode=standard` | Reject. |
| Encoded ampersand | `tenant=merchant-42%26mode%3Durgent` | Reject per ASCII grammar disallowing `%`. |
| Double-encoded delimiter | `%2526` or `%253D` in value | Reject; never decode across layers. |
| Semicolon | `tenant=merchant-42;mode=urgent` | Reject; do not treat `;` as separator. |
| `+` / space | `tenant=merchant+42` / `merchant%2042` | Reject per illustrative grammar. |
| Different-case parameter name | `Tenant=merchant-42` | Reject. |
| Absent query or bare `?` | `/v1/payouts` or `/v1/payouts?` | Reject; do not supply defaults. |
| Alter tenant after signing | `merchant-42` → `merchant-99` keeping old MAC | Grammar passes, yet **HMAC fails**. |
| Alter mode after signing | `standard` → `urgent` keeping old MAC | Grammar passes, yet **HMAC fails**. |
| Client signs out-of-scope tenant | Valid MAC for `merchant-99` | Authentication may pass; authorization denies, typically `403`. |
| Gateway adds or sorts params | Query at verifier differs from signer | Reject/mismatch; do not normalize outside contract. |
| Gateway verifies then rewrites | Backend uses different tenant/action | Reject or bind handler to verified data. |
| JSON body altered | Parsed and re-serialized after client signs | Body SHA-256/MAC mismatch. |
| Duplicate headers | Two `X-Signature` or two `X-Client-Id` | Reject before authentication. |
| Expired timestamp | Too old or too far in the future | Reject. |
| Concurrent replay across two nodes | Send identical nonce simultaneously | At most one nonce claim succeeds. |
| Revoked key | MAC signed with `REVOKED` key | Reject before constructing principal. |
| Business retry | Same payout with fresh nonce/signature | HMAC may pass; **business idempotency** decides whether to create another payout. |

### 9.1. Cross-Language Test Vectors

Publish fixed fixtures using **dummy test secrets only**:

- Method, verbatim raw path+query, and Content-Type.
- Body bytes (hex/Base64) and Base64URL body SHA-256.
- `clientId`, `keyId`, audience, timestamp, and nonce.
- **11-line UTF-8** canonical string, LF-joined, no trailing LF, optionally with hex of canonical bytes.
- HMAC-SHA256 MAC bytes and Base64URL signature.
- **Reject** test vectors for duplicates, encoded delimiters, `+`, unknown parameters, reversed order, and absent queries.

A Java SDK can build a different URL than a Go/Node SDK due to encoding and query ordering. Compare **the actual transmitted raw request-target**, not just parameter Maps inside unit tests.

## 10. Common Implementation Mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Building query values via string concatenation | Input containing `&name=value` injects parameters. | Contract-compliant URI builder; validate/encode **values**. |
| Verifier only calling `getParameter("tenant")` | Misses duplicates and parser mismatches. | Validate full raw target before creating principal. |
| Dropping unknown parameters from canonical | Handler might still read unsigned parameters. | Never drop silently; reject influential unknowns. |
| Gateway first-value, backend last-value | Verifies tenant A while acting on tenant B. | Single validated representation; test across layers. |
| Decoding entire query before splitting | `%26` turns into a separator. | Align parse/decode order or enforce strict grammar. |
| Double decoding | `%2526` becomes `&` after two hops. | Enforce a single decoding boundary. |
| Applying `URLEncoder` to the whole URI | Alters delimiters and raw target. | Encode only values per published rules. |
| Server silently sorting queries | Breaks MAC or mismatches SDK canonicalization. | Never sort under raw-target signing; version migrations. |
| Query signature with duplicate `sig` | Unclear which MAC is verified and excluded. | Use a header or define a single `sig`. |
| Skipping authorization because HMAC exists | Valid client requests unauthorized tenant/mode. | Authorize by principal and effective resource. |
| No nonce store | Signed requests can be replayed. | Signed timestamp/nonce with atomic claim. |
| Changing key ID while keeping old secret bytes | Exposed key remains usable under new ID. | Rotate with fresh secret; revoke old key. |

You cannot fix query injection by lengthening the HMAC key or switching hash algorithms. The crux is **binding the exact same validated parameter set to both the signature and business execution**.

## 11. Hands-On Exercise

Build a mock `POST /v1/payouts` application with HMAC-SHA256:

1. **Define query grammar:** only `tenant` and `mode`, fixed order, names and values matching allowlists. Reject duplicates, unknowns, encoded delimiters, and empty queries.
2. **Test URL construction from input:** enter `merchant-42&mode=urgent` as tenant and observe raw string concatenation's effect. Then replace it with a contract-compliant builder/validation.
3. **Generate secret/nonce:** use `SecureRandom` for a 32-byte shared secret and 16-byte nonce. Provision the secret over a secure channel, never placing it in headers or logs.
4. **Implement signer:** SHA-256 over exact body bytes, HMAC-SHA256 over the 11-line canonical request, sending unpadded Base64URL signature.
5. **Implement verifier:** capture actually received method, raw target, headers, and body bytes; validate query before execution; look up exact `(clientId, keyId)`/audience; compare MAC by bytes.
6. **Test ambiguous inputs:** duplicate names, encoded/double-encoded delimiters, `+`/`%20`, `;`, empty/unknown parameters, and reordered queries. Prove none are accepted by stripping parameters.
7. **Test proxy:** configure a gateway to sort/decode/append queries, identify the trust boundary, and compare raw target, validated query, and effective tenant in the handler.
8. **Add anti-replay:** ±300-second timestamp, shared atomic nonce store; fire concurrent duplicate-nonce requests at two instances.
9. **Rotation and authorization:** provision a new key during a bounded overlap window then revoke the old key; validly sign a request for an unauthorized tenant and verify `403` rejection.
10. **Idempotency:** simulate a payout request retried with a fresh nonce/signature after a timeout; use a bound idempotency key and transaction store to avoid processing twice.

**Self-assessment questions:**

- Why is `?mode=urgent&mode=standard` still dangerous even when the client signed the entire raw query?
- Why is decoding `%26` before splitting parameters different from splitting parameters and then decoding each value?
- If the verifier reads the first tenant and the handler reads the last tenant, does a valid HMAC resolve that discrepancy?
- Is `URLEncoder` a canonicalizer for every URL? Why do `+` and `%20` require an explicit contract?
- Does signing `tenant=merchant-99` prove the client is authorized to access that tenant?
- How do rotating a secret, changing a query contract, and storing nonces differ as tasks?
- If API v2 needs multi-value `tag`, should v1 parsing be silently changed?

## 12. References

- **RFC 3986 — Uniform Resource Identifier: Generic Syntax:** URI query structure and percent-encoding.
- **RFC 9110 — HTTP Semantics:** request target, method, and HTTP component semantics.
- **HTML Living Standard — `application/x-www-form-urlencoded`:** form-encoding rules, specifically `+` and spaces.
- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** MAC using a secret and hash function.
- **RFC 4648 — Base Encodings:** Base64URL representation for digests and signatures.
- **Java SE API — `java.net.URI`, `java.net.URLEncoder`, `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, `java.security.MessageDigest`:** URI encoding and HMAC operations in Java.

**Conclusion:** Query injection arises when **query construction, parsers, canonicalization, and handlers disagree on semantics**. HMAC protects the signed bytes, yet cannot automatically eliminate duplicate parameters or grant permission for arbitrary client-signed values. A secure design requires a clear query contract, full input validation, a single verified representation across trust boundaries, replay protection, and authorization by principal, action, and actual resource.
