# Percent Encoding

## 1. What Is Percent Encoding and Why Does It Matter for HMAC?

**Percent encoding** (also written *percent-encoding*) is the mechanism for representing a byte inside a URI as **`%HH`**, where `HH` are two hexadecimal digits. For example, byte `0x20` (ASCII space) is represented as `%20`; byte `0x2F` (forward slash `/`) is `%2F`.

In HTTP request authentication with **HMAC**, the server does not check the "rough similarity" of two URLs. The server must reconstruct **the exact canonical request byte sequence** that the client used when signing. If the sender signs `/files/a%2Fb` while the verifier uses `/files/a/b`, their HMAC signatures will differ even if an application layer or router maps both URLs to the same resource.

This lesson belongs to the **URLs and paths** chapter of the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module. The module focuses on authenticating HTTP requests using HMAC with a shared secret and a canonical request containing method, URI, headers, or body per signing contract, alongside replay prevention via timestamp/nonce, key rotation, proxy/gateway testing, and separating authentication from authorization. The focus here is **how URL/path/query encoding directly affects signatures**, not merely making URLs look tidy.

After this lesson, you should be able to:

- Read `%HH` accurately and encode Unicode text into **UTF-8 bytes before percent-encoding**.
- Distinguish **raw path/raw query** from **decoded path/decoded query**.
- Understand why `%2F`, `%252F`, `%20`, `+`, `%2E`, and repeated queries are sensitive cases.
- Design an unambiguous **canonical URI contract** across client–gateway–server.
- Write and test Java signers/verifiers so percent encoding **is never altered unexpectedly**.
- Avoid confusing a valid HMAC with a safe router, business layer, or authorization layer.

## 2. How Each Byte Is Encoded as `%HH`

Per standard RFC 3986 URI syntax, **unreserved** characters consist of:

```text
A-Z a-z 0-9 - . _ ~
```

These characters are typically kept verbatim when encoding a *component*. Bytes outside the unreserved set may require percent encoding depending on position and contract. The proper procedure for Unicode text is:

1. Take the Unicode string in the chosen encoding, **usually UTF-8**.
2. Convert the string into **UTF-8 bytes**.
3. For each byte needing escaping, write `%` followed by its **two hex digits**.
4. Explicitly specify whether hex digits are uppercase or lowercase when building the **canonical representation**; this lesson's examples use **uppercase** hex.

| Input | UTF-8 bytes (hex) | Percent-encoded inside a component |
| --- | --- | --- |
| `A` | `41` | `A` |
| Space | `20` | `%20` |
| `/` | `2F` | `%2F` |
| `+` | `2B` | `%2B` |
| `%` | `25` | `%25` |
| `é` | `C3 A9` | `%C3%A9` |
| `à` | `C3 A0` | `%C3%A0` |
| `đ` | `C4 91` | `%C4%91` |

For example, `café menu` becomes:

```text
café menu
  |
  | UTF-8 bytes
  v
63 61 66 C3 A9 20 6D 65 6E 75
  |
  | Percent-encode bytes outside unreserved
  v
caf%C3%A9%20menu
```

**One Unicode character does not necessarily map to one `%HH`.** `é` requires **two bytes** in UTF-8, yielding `%C3%A9`; other non-ASCII characters can take three or four bytes. Never take a Unicode code point and format it directly as a single `%HH`.

### 2.1. Hex Casing and Signature Uniqueness

`%2F` and `%2f` both represent byte `0x2F`. Likewise, `%7E` decodes to the unreserved character `~`. However, their **raw strings differ in bytes**:

```text
Raw A: /v1/files/a%2Fb
Raw B: /v1/files/a%2fb
Raw C: /v1/files/a/b
```

If an HMAC protocol signs the **raw path exactly as transmitted**, these three strings will not produce the same signature. Another system may choose to normalize `%2f` to `%2F`, but then **both sender and verifier must apply the exact same rule before signing**.

In this lesson, the sample contract **preserves raw path/query, mandates uppercase hex in `%HH` escapes, and rejects non-compliant spellings**. That limits unnecessary variations, though it does not by itself resolve routing or authorization issues downstream.

## 3. Reserved Characters and Boundaries Between Path, Segment, and Query

RFC 3986 distinguishes **unreserved** characters from characters that may serve syntactic or delimiter roles in a URI. Notable characters include:

```text
/ ? # [ ] @ : ! $ & ' ( ) * + , ; =
```

These characters **do not always require escaping everywhere**. Their meaning depends on the **URI component** being handled.

| Character | In context | Risk when mishandled |
| --- | --- | --- |
| `/` | Separates path segments | `a/b` has two segments; `a%2Fb` is one segment containing a slash when decoded |
| `?` | Introduces the query in a URI | Incorrect encoding/decoding can shift data between path and query |
| `&` | Typically separates query parameters | Literal ampersands inside values must be encoded to avoid splitting extra parameters |
| `=` | Typically separates query name and value | Mis-encoding/decoding alters parameter parsing |
| `#` | Introduces the fragment | Fragments **are not sent** as part of the HTTP request target |
| `%` | Introduces a percent triplet | Literal `%` must become `%25` inside components |
| `+` | Ordinary plus sign in URI queries | Easily mistaken for a space by form decoders |
| `;` | Data character or delimiter in custom path/query parsing | Proxies/routers/frameworks may handle matrix/path params differently |

Given the URI:

```text
https://api.example.test/v1/files/caf%C3%A9%20menu?folder=a%2Fb&tag=a&tag=b
|______ scheme+authority ______|________ raw path ________|______ raw query ______|
```

We must distinguish the **path** from **each path segment**, and the **query string** from a **query parameter value**. To place `a/b` inside **one segment**, the segment encoder must output `a%2Fb`. Conversely, when `/` is a real separator between segments, leave `/` literal. Never encode an entire URL using a function designed for a query value.

### 3.1. `%2F` Is an Encoded Slash, Not Automatically a Delimiter

Two request targets:

```http
GET /v1/files/a%2Fb HTTP/1.1
GET /v1/files/a/b HTTP/1.1
```

May be **interpreted differently** by routers, proxies, or frameworks. Some systems reject encoded slashes; some decode them and route; some keep the slash within a single segment. HMAC over the raw path distinguishes the two values, **yet does not dictate how the router interprets them**.

If an application stores files by path or enforces permissions per segment, adopt an explicit policy: permit encoded slashes only when all layers agree; otherwise, **reject `%2F`, `%5C`, and dangerous variants at ingress** to avoid routing drift, path traversal, or authorization bypasses.

## 4. Raw URI, Decoded URI, and Double Encoding

A URL often has **multiple representations** in code.

Example:

```text
Raw path:
  /v1/files/caf%C3%A9%20menu
Decoded path:
  /v1/files/café menu

Raw query:
  folder=a%2Fb&tag=a&tag=b
Decoded query:
  folder=a/b&tag=a&tag=b
```

The two representations serve different roles. Under a contract signing the **raw request target**, use the **raw path/query**—never decode and re-encode to "clean it up".

### 4.1. Double Encoding: `%252F` Is Not `%2F`

The percent sign `%` is byte `0x25`, encoded as `%25`. Consequently:

```text
a%252Fb
  |
  | decode once
  v
a%2Fb
  |
  | decode a second time
  v
a/b
```

If a gateway decodes **once** while the backend decodes **twice**, the two components observe different paths. Not only does this break HMAC, it creates risks of **path traversal, route confusion, or permission bypasses** when router and security middleware disagree.

**Never "fix" this by decoding in a loop until no `%` remains.** Multi-pass decoding is dangerous on untrusted input. The contract must state **whether decoding happens, which exact layer decodes once, and which layers may consume the decoded result**.

### 4.2. Encoded Unreserved Characters and "Same Meaning, Different Signature"

`%61` decodes to `a`. Thus `/v1/%61pi` and `/v1/api` may be routed identically, yet signing raw paths gives different signatures. A stricter canonicalization policy can mandate that unreserved characters appear literally; if chosen, client and server must test it in sync rather than assuming a URI library already normalized properly.

Conversely, if the contract signs the raw path, **not equating** those two strings is completely consistent. What matters is that the server's **routing/authorization** rules leave no backdoor through an alternate spelling.

## 5. Spaces: `%20` Is Not Equivalent to `+` in Every URI

A common pitfall is mixing **URI percent encoding** with **`application/x-www-form-urlencoded`**.

In **form encoding**, a space becomes `+`, while a literal plus becomes `%2B`. In **general URI queries**, however, `+` is just a literal plus unless the application intentionally applies form decoding rules.

```text
Input text: "a b"
RFC3986-style percent-encoded component: a%20b
Form-encoded value:                   a+b

Input text: "a+b"
RFC3986-style percent-encoded component: a%2Bb
Form-encoded value:                   a%2Bb
```

Consider two queries:

```text
?q=a+b
?q=a%20b
```

A form decoder may read both as `a b`, yet their **raw query bytes differ**, producing different HMACs under a raw-query contract. If a client signs `q=a+b` while the server calls `URLDecoder` and reconstructs `q=a%20b`, the signature breaks.

**Practical rule:** decide whether URI queries use **form semantics** or not. Under this lesson's illustrative contract, queries are signed **as raw bytes** and the sender encodes names/values with RFC3986-style rules (`space → %20`, `+ → %2B`); never use `URLEncoder` or `URLDecoder` to arbitrarily normalize paths/queries.

## 6. Query Parameters: Ordering, Duplicate Names, Empty Values, and Delimiters

A URL can contain simple queries or ambiguous cases:

```text
?a=1&b=2
?b=2&a=1
?tag=a&tag=b
?tag=b&tag=a
?flag
?flag=
?x=&x=2
?x=a%26b
```

Avoid converting raw queries straight into `Map<String,String>` before signing:

- A standard `Map` can lose **parameter ordering**.
- Repeated keys can be overwritten, picking first or last depending on the framework.
- `?flag` and `?flag=` can parse differently.
- `%26` is an `&` **inside a value**; decoding too early and then splitting turns data into extra parameters.
- Some frameworks normalize or sort queries, yielding a different string from the original request target.

Two common strategies:

| Query signing strategy | How it works | Requirement |
| --- | --- | --- |
| **Raw-preserving** | Sign the exact raw query string in transmitted order | Server must capture/preserve the raw request target at verification |
| **Canonical query parameters** | Parse strictly, encode, and sort deterministically | Must specify byte-level key/value sorting and handling of duplicates, empties, `+`, and `%HH` |

Both work if specified in sufficient detail. In this lesson we use **raw-preserving** to highlight percent-encoding effects. The server **must not sort queries**, collapse duplicates, or turn `%2F` into `/` before computing the signature.

**Important:** signing the query also requires ensuring the business and authorization layers **interpret the query consistently** with the signature-checking layer. If the server verifies raw query `merchantId=m-42&merchantId=m-99` while business logic reads only the last value, a policy flaw remains; for sensitive fields such as merchant IDs, **reject repeated parameters**.

## 7. Illustrative Canonical Request Contract: Raw Path / Raw Query

Let us define a version named **`HMAC-SHA256-V1`** for a file-metadata `GET` API with no body. This is a **learning contract**, not a universal URL signing standard applicable automatically to every product.

### 7.1. Mandatory Rules

1. Uppercase `GET` HTTP method; transmitted over HTTPS.
2. `rawPath` is the public path starting with `/`, taken **verbatim as sent in the request target**. `rawQuery` is the portion after `?`, **excluding `?`**; when absent, it is the empty string.
3. URI components are UTF-8 encoded; every percent triplet must use **uppercase hex** (`%2F` valid, `%2f` rejected in V1). **Never decode and re-encode at the verifier**.
4. In this learning example, use properly percent-encoded ASCII raw path/query without literal spaces, CR, LF, fragments, or `#`. The router must enforce separate policies for encoded slashes, backslashes, and dot segments.
5. Signed metadata includes `X-Client-Id`, `X-Key-Id`, `X-Timestamp` (Unix seconds), and `X-Nonce`, each strictly single-valued and syntax-checked.
6. `bodyHash` is lowercase hex of `SHA-256` over **0 bytes**, since the sample request has no body.
7. The canonical request has **nine lines** in the order below, joined by `LF`, **with no trailing LF**.
8. HMAC-SHA-256 is computed over the UTF-8 bytes of the canonical request; transmit the **full 32-byte tag** as padded standard Base64 in `X-Signature`.
9. The gateway **must not rewrite the raw target before verification**, or else must verify directly at the gateway; with a backend verifier, public-original metadata must come from a trusted source and never from caller-declared headers.

Sample request:

```http
GET /v1/files/caf%C3%A9%20menu?folder=a%2Fb&tag=a&tag=b&space=x%20y HTTP/1.1
Host: api.example.test
X-Client-Id: client-42
X-Key-Id: key-demo-01
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
X-Signature: <base64-hmac-sha256>
```

Here:

- `caf%C3%A9%20menu` comes from the text `café menu`.
- `folder=a%2Fb` carries the parameter value `a/b`, where the slash **is not a path delimiter**.
- `tag=a&tag=b` intentionally keeps **two parameters with the same name** to verify raw-query signing. This is not recommended for sensitive business fields.
- `space=x%20y` uses `%20` for space.

Exact canonical request (9 lines):

```text
HMAC-SHA256-V1
GET
/v1/files/caf%C3%A9%20menu
folder=a%2Fb&tag=a&tag=b&space=x%20y
x-client-id:client-42
x-key-id:key-demo-01
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

The last line is `SHA-256(empty byte[])`. To provide an **independently verifiable test vector**, use the 32-character ASCII **test** secret:

```text
0123456789abcdef0123456789abcdef
```

The canonical request string is **244 UTF-8 bytes** long, producing the full Base64-encoded HMAC-SHA-256 signature:

```text
CCaFBfJKWrtXFN1DivLuso6ZZq3ei+ykOcIFKLDEa0g=
```

The fixed timestamp, repeated-`A` nonce, and secret in this documentation **must never be used in production**. Production requires high-entropy random secrets, current timestamps, and fresh CSPRNG nonces per request, with the server rejecting replays.

## 8. Java 17+: Distinguishing `URI.getRawPath()` and `URI.getPath()`

`java.net.URI` exposes several easily confused methods:

| Java API | Logical result | Impact on raw-target HMAC |
| --- | --- | --- |
| `uri.getRawPath()` | Path preserving percent escapes | Suitable if the client-constructed URI matches the transmitted public raw path |
| `uri.getPath()` | Path percent-decoded per URI rules | **Do not** use as raw path in V1 contract |
| `uri.getRawQuery()` | Query preserving percent escapes | Use to sign raw query, preserving order/triplets |
| `uri.getQuery()` | Percent-decoded query | Can lose encoded-delimiter boundaries upon re-serialization |
| `uri.getRawFragment()` | Fragment, if present | Fragments **are not transmitted** in HTTP request targets; exclude from signing contract |
| `uri.normalize()` | Resolves certain path dot segments | **Never** call post-signing or blindly pre-signing outside the contract |

Example:

```java
import java.net.URI;

URI uri = URI.create(
        "https://api.example.test/v1/files/caf%C3%A9%20menu"
      + "?folder=a%2Fb&tag=a&tag=b&space=x%20y");

System.out.println(uri.getRawPath());
// /v1/files/caf%C3%A9%20menu

System.out.println(uri.getPath());
// /v1/files/café menu

System.out.println(uri.getRawQuery());
// folder=a%2Fb&tag=a&tag=b&space=x%20y

System.out.println(uri.getQuery());
// folder=a/b&tag=a&tag=b&space=x y
```

**Never call `getPath()` followed by `URLEncoder.encode(...)` to reconstruct the raw path.** Doing so can turn `/` delimiters into `%2F`, spaces into `+`, or double-encode `%`. Multi-argument `URI` constructors taking decoded components also re-escape input; know whether an API expects **raw** or **decoded** components to avoid `%252F`.

### 8.1. `URLEncoder` and `URLDecoder` Are for Form Data

In the JDK, `java.net.URLEncoder` implements **`application/x-www-form-urlencoded`**, not a general encoder for entire URI paths. Example:

```java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

System.out.println(
    URLEncoder.encode("a b", StandardCharsets.UTF_8));
// a+b

System.out.println(
    URLEncoder.encode("a/b", StandardCharsets.UTF_8));
// a%2Fb

System.out.println(
    URLDecoder.decode("a+b", StandardCharsets.UTF_8));
// a b
```

`URLDecoder.decode("a+b")` yields `a b` under form semantics; that **does not mean** every raw URI query containing `+` represents a space. It is best to keep three data types distinct in code: **decoded component value**, **encoded component**, and **raw request target**.

## 9. Java 17+: Single-Component Encoder Following RFC3986-Style Rules

When **constructing** URLs, you can write a simple encoder that leaves unreserved bytes untouched and percent-encodes everything else in uppercase. This encodes **a single path segment or a single query name/value**, never a full URL.

```java
import java.nio.charset.StandardCharsets;
import java.util.Objects;

public final class UriComponentEncoder {
    private static final char[] HEX = "0123456789ABCDEF".toCharArray();

    private UriComponentEncoder() {}

    public static String encode(String value) {
        Objects.requireNonNull(value, "value");
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        StringBuilder out = new StringBuilder(bytes.length * 3);

        for (byte b : bytes) {
            int ub = b & 0xff;
            if (isUnreserved(ub)) {
                out.append((char) ub);
            } else {
                out.append('%')
                   .append(HEX[ub >>> 4])
                   .append(HEX[ub & 0x0f]);
            }
        }
        return out.toString();
    }

    private static boolean isUnreserved(int b) {
        return (b >= 'A' && b <= 'Z')
            || (b >= 'a' && b <= 'z')
            || (b >= '0' && b <= '9')
            || b == '-' || b == '.' || b == '_' || b == '~';
    }
}
```

Using it to construct segment/query values:

```java
String segment = UriComponentEncoder.encode("café menu");
// caf%C3%A9%20menu

String value = UriComponentEncoder.encode("a/b");
// a%2Fb

String query = "folder=" + value
        + "&tag=a&tag=b"
        + "&space=" + UriComponentEncoder.encode("x y");
// folder=a%2Fb&tag=a&tag=b&space=x%20y

String rawPath = "/v1/files/" + segment;
```

Key notes:

- **Never call `encode` twice on an already-encoded component.** Passing `a%2Fb` through a second call turns it into `a%252Fb`.
- This encoder uses `String.getBytes(UTF_8)`; in production code, reject invalid Unicode such as unpaired surrogates using a UTF-8 encoder configured with **REPORT** instead of allowing silent character replacement.
- Encoding each value individually does not automatically handle **query parameter ordering**, duplicates, or merchant/tenant binding; those belong to the signing contract and business policy.
- **Do not pass a raw path already containing `/` separators to this encoder**: it will encode the separators and flatten route structure into literal data.
- Raw inputs must be checked for length limits, character types, and validity before being placed into a URI.

## 10. Java 17+: Signing the Exact Raw Path and Raw Query

The example below builds the **nine-line** canonical request from Section 7. It uses `URI.getRawPath()` and `URI.getRawQuery()`, validates raw ASCII/percent-triplet syntax, and computes HMAC-SHA-256. This focuses on **canonical URL handling** and does not yet implement a complete HTTP verifier, anti-replay cache, or authorization.

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class RawUrlHmacSigner {
    private RawUrlHmacSigner() {}

    public static String canonicalGet(
            URI uri, String clientId, String keyId,
            String timestampSeconds, String nonce) {

        Objects.requireNonNull(uri, "uri");
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getRawFragment() != null) {
            throw new IllegalArgumentException(
                    "Expected HTTPS URL without fragment");
        }
        String path = uri.getRawPath();
        String query = uri.getRawQuery();

        if (path == null || !path.startsWith("/")) {
            throw new IllegalArgumentException("Invalid raw path");
        }
        if (query == null) {
            query = "";
        }

        validateRawAscii(path);
        validateRawAscii(query);
        checkId(clientId);
        checkId(keyId);
        if (!timestampSeconds.matches("[0-9]{1,20}")
                || !nonce.matches("[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException(
                    "Invalid timestamp/nonce syntax");
        }

        return String.join("\n",
                "HMAC-SHA256-V1",
                "GET",
                path,
                query,
                "x-client-id:" + clientId,
                "x-key-id:" + keyId,
                "x-timestamp:" + timestampSeconds,
                "x-nonce:" + nonce,
                "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
    }

    public static String signatureBase64(
            byte[] secret, String canonicalRequest)
            throws GeneralSecurityException {
        Objects.requireNonNull(secret, "secret");
        Objects.requireNonNull(canonicalRequest, "canonicalRequest");
        if (secret.length == 0) {
            throw new IllegalArgumentException("Missing HMAC secret");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] tag = mac.doFinal(
                canonicalRequest.getBytes(StandardCharsets.UTF_8));
        return Base64.getEncoder().encodeToString(tag);
    }

    private static void checkId(String value) {
        if (value == null
                || !value.matches("[A-Za-z0-9._-]{1,80}")) {
            throw new IllegalArgumentException("Invalid client/key ID");
        }
    }

    private static void validateRawAscii(String raw) {
        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);
            if (c == '%') {
                if (i + 2 >= raw.length()
                        || !upperHex(raw.charAt(i + 1))
                        || !upperHex(raw.charAt(i + 2))) {
                    throw new IllegalArgumentException(
                            "Malformed/noncanonical percent triplet");
                }
                i += 2;
            } else if (c < 0x21 || c > 0x7e
                    || c == '#' || c == '\\') {
                throw new IllegalArgumentException(
                        "Unsupported raw URI character");
            }
        }
    }

    private static boolean upperHex(char c) {
        return c >= '0' && c <= '9'
            || c >= 'A' && c <= 'F';
    }
}
```

**Intentional limitations of the sample code:**

1. It checks that percent triplets are uppercase; it does **not** prove the escapes decode to valid UTF-8 or that the full URI has safe routing semantics. The server must separately check encoded slashes/backslashes, dot segments, NUL, and Unicode input.
2. It does not provide a complete HTTP server URI parser and does not automatically preserve the request-target across reverse proxies. Test the **actual raw target** delivered by your HTTP stack to the verifier.
3. It does not forbid every reserved character in raw queries/paths; **per-component** encoding rules and router policies must still be enforced when building URIs.
4. A 22-character nonce syntax does not prove the nonce was CSPRNG-generated or unused. The timestamp is a numeric string; the server must still parse it safely, enforce the time window, and block replays per principal and key policy.
5. Real applications must manage secret/`keyId` lookup, Base64 tag length validation, authorization, and rate limiting; the example keeps percent-encoding isolated deliberately.

### 10.1. Verifying the Test Vector

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;

URI uri = URI.create(
        "https://api.example.test/v1/files/caf%C3%A9%20menu"
      + "?folder=a%2Fb&tag=a&tag=b&space=x%20y");

String canonical = RawUrlHmacSigner.canonicalGet(
        uri, "client-42", "key-demo-01",
        "1795856400", "AAAAAAAAAAAAAAAAAAAAAA");

byte[] testSecret = (
        "0123456789abcdef0123456789abcdef"
).getBytes(StandardCharsets.US_ASCII);

String signature = RawUrlHmacSigner.signatureBase64(
        testSecret, canonical);

if (!signature.equals(
        "CCaFBfJKWrtXFN1DivLuso6ZZq3ei+ykOcIFKLDEa0g=")) {
    throw new AssertionError("Unexpected HMAC signature");
}
```

The signed value **changes** if `%2F` becomes `/`, `%20` becomes `+`, `tag=a&tag=b` is reordered, the raw path changes, or a trailing LF is appended to the canonical string. This test vector allows a Java client and a verifier in another language to verify exact **canonical bytes**, rather than merely verifying HMAC against the same implementation.

## 11. Gateways, Reverse Proxies, and Verification Boundaries

Percent encoding becomes trickier when requests cross multiple layers:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / Proxy
    participant V as HMAC verifier
    participant B as Backend router
    C->>C: Encode URI and sign raw path/query
    C->>G: GET /v1/files/caf%C3%A9%20menu?folder=a%2Fb...
    Note over G: May decode, normalize, rewrite, route
    G->>V: Forward request-target
    V->>V: Build canonical path/query at defined point
    alt Raw target preserved per contract
        V->>V: HMAC can match
    else Raw target modified
        V->>V: HMAC fails or explicit rewrite contract needed
    end
    V->>B: Pass authenticated principal + request
    B->>B: Route and check authorization
```

**Typical pitfalls:**

- **Decoding before verification:** client signs `/v1/files/a%2Fb`, gateway turns it into `/v1/files/a/b`; the verifier cannot reconstruct the original raw target from the decoded path alone.
- **Normalizing percent triplets:** gateway changes `%2f` to `%2F` or `%7E` to `~`; raw signatures diverge.
- **Removing dot segments:** `/a/../b` or encoded variants get normalized to `/b`, breaking signer/verifier alignment.
- **Reordering queries:** `a=1&b=2` becomes `b=2&a=1` under a raw-query contract.
- **Collapsing duplicate queries:** `tag=a&tag=b` gets collapsed to a single value.
- **Double decoding:** one layer decodes `%252F` to `%2F`, and the next decodes it further to `/`.
- **Authority confusion:** client signs public host/path, backend sees internal host/path; never "fix" this mismatch by dropping host/URI from the signature.

### 11.1. Place the HMAC Verifier Before or After Gateway Rewrites?

Two models are valid if tightly designed:

**Option A — verify at the gateway before rewriting.** The gateway sees the public request target, constructs canonical bytes prior to path transformations, and verifies HMAC. The gateway then forwards only the **authenticated principal** and request to the backend over a trusted internal channel. The backend must never trust caller-supplied principal headers from the Internet.

**Option B — verify at the backend.** The gateway must **preserve the signed raw path/query** up to the backend verification point, or provide the public-original version over a metadata channel protected from client spoofing, with rules preventing conflicts. Headers like `X-Original-URI` sent by the client themselves **are not proof** of the original URI.

A critical operational rule: **the representation used for authorization and routing must match the verified data**. If the verifier signs a raw path while the router silently decodes again and lands on a different resource, a "valid" signature will not prevent routing/authorization failures.

## 12. Percent Encoding, Dot Segments, and Path Traversal

For paths, stay especially alert to dot and slash representations:

```text
/admin/../public
/admin/%2E%2E/public
/admin/%2e%2e/public
/admin/%252E%252E/public
/files/a%2Fb
/files/a%5Cb
/files/%00secret
```

Not every HTTP server handles all of these strings identically. **The danger lies in decoding/normalization differences across layers.** For instance, if a gateway checks a prefix before decoding while the backend decodes `%2E%2E` into `..` and applies path traversal, a simple path check can be bypassed.

A raw-path HMAC contract ensures **the integrity of the signed raw path**, yet **does not automatically make that path safe**. Routing and authorization checks must:

1. Define explicitly the **number of decodes**, handling of invalid `%HH`, invalid slashes/backslashes, and invalid Unicode.
2. **Never decode repeatedly** just to "find a valid path".
3. Specify whether `. / ..` segments, encoded variants, NUL, encoded separators, and path parameters are permitted; reject variants unnecessary for the API.
4. After applying **one consistent path canonicalization policy**, check permissions on **the actual routed resource**.
5. Test the exact same policy across gateway, load balancer, reverse proxy, web framework, and file storage layer.
6. Avoid evaluating authorization on a raw path different from the path used by the router to pick the handler/resource.

**Never equate** uppercase percent triplets with a safe path; `%2E%2E` uses uppercase hex yet still carries special meaning if decoded downstream into `..`.

## 13. Percent Encoding and Other Defensive Layers

### 13.1. Timestamp and Nonce Must Be Inside the Signed Data

Suppose a GET request has a valid raw path/query and matching HMAC. An adversary who captures a **full copy of the request** can resend it verbatim unless the server uses **timestamp and nonce** to detect replays.

The design requires:

- Sender signs a **Unix timestamp** and **fresh nonce** along with method, raw URI, and protected headers/body.
- Verifier checks the timestamp against a configured freshness window.
- Verifier **accepts the nonce only after the HMAC is valid**, using an *atomic insert-if-absent* in a store shared per principal, keeping the TTL until the timestamp is no longer accepted.
- When a sender intentionally retries, it generates a new timestamp/nonce/signature. For business operations with side effects, add a stable **idempotency key** for the same intent.

Percent encoding does not prevent replay. It only determines **which exact URI** went into the HMAC.

### 13.2. Key Rotation and URI Consistency

When rotating from secret `key-A` to `key-B`, the same raw URL must still produce **the exact same canonical URI bytes**, though the HMAC changes because the secret and key ID changed. `X-Key-Id` must be bound into the signature; the server accepts only keys active for the right client. If a key is compromised, an adversary can forge fresh signatures for arbitrary URIs; key revocation is required, as percent-encoding normalization cannot stop this.

### 13.3. Authentication Differs from Authorization

A valid signature on raw target `/v1/merchants/m-99/payments` **does not mean** the client is allowed to view merchant `m-99`. Authorization must still evaluate the authenticated principal and the final resource resolved by the router.

For endpoints carrying `merchantId` in the query, never let `merchantId=m-42&merchantId=m-99` pass through with differing parsing behavior between verifier and application. Signing protects **query bytes**, not **duplicate-parameter semantics**; explicit validation rules are required at the application layer.

## 14. Mandatory Test Matrix

A thorough suite needs both **independent cryptographic test vectors** and **tests across the HTTP stack/gateway**. Never rely solely on calling `sign` then `verify` with the same library: both functions might share the same re-encoding bug and still pass.

| Test | Raw input / action | Expected |
| --- | --- | --- |
| UTF-8 multibyte | Encode `café menu` | `caf%C3%A9%20menu` |
| Literal plus | Encode value `a+b` | `a%2Bb` per component encoder |
| Space | Encode `a b` | `a%20b`, not `a+b` |
| Slash in segment | Encode `a/b` as one segment | `a%2Fb`; routing needs explicit policy |
| Literal percent | Encode `a%2Fb` as new literal text | `a%252Fb`, detect double encoding |
| Hex casing | Put `%2f` in raw URI when V1 requires uppercase | Reject under V1; do not silently normalize |
| Malformed escape | `%`, `%2`, `%GG` | Reject invalid input |
| Raw vs. decoded path | `getRawPath()` vs. `getPath()` | Different results; signer uses raw |
| Unicode raw/decoded | Path `caf%C3%A9` vs. `café` | Never assume identical signed bytes |
| Query ordering | Swap `a=1&b=2` to `b=2&a=1` | Raw-query signatures differ |
| Duplicate query | `tag=a&tag=b` | Preserve order and values when signing |
| Encoded delimiter | `x=a%26b` | Does not split extra parameters when parsed properly |
| Empty query | Absent query vs. `?` or `flag` | Distinguish per contract; do not silently collapse |
| `+` vs. `%20` | `q=a+b` and `q=a%20b` | Raw signatures differ |
| Encoded dot segment | `%2E%2E` and `..` | Test routing/security policy, not just HMAC |
| Encoded slash/backslash | `%2F`, `%5C` | Consistent reject/route policy across layers |
| Double decoding | `%252F` through two middlewares | Never decode twice; detect discrepancies |
| Fragment | URI with `#fragment` | Fragments excluded from HTTP request target; sample signer rejects |
| V1 test vector | Raw URL and fixed secret from Section 7 | 244 canonical bytes, matching signature |
| Tamper method | Change `GET` to `POST`, keep old tag | HMAC mismatch |
| Tamper URI | Change path/query after signing | HMAC mismatch |
| Gateway rewrite | Rewrite path or query before verifier | Detect canonical mismatch or verify at defined boundary |
| HTTP/2 migration | Proxy translates HTTP/2 to HTTP/1.1 | Preserve semantic request target and raw representation per contract |
| Replay | Resend exact request with used nonce | Rejected by replay store |
| Key rotation | Sign with active, retiring, and revoked keys | Only permitted keys authenticate |
| Unauthorized merchant | Valid HMAC on valid URI for wrong merchant | Denied at authorization |
| Oversized/malformed target | Overlong raw URI, control characters, or malformed percent | Reject before expensive processing |

### 14.1. Diagnosing Invalid Signature Errors

When a sender reports signing properly yet the verifier rejects, inspect layer by layer:

1. What is the **sender's raw request target**, including exact path and query?
2. Is the **raw request target at the verifier** byte-identical? Did a proxy rewrite, decode, or sort queries?
3. Does the contract preserve `%HH`, uppercase percent escapes, reject encoded slashes, or normalize unreserved characters?
4. Do the remaining canonical request fields (method, headers, body hash, timestamp, nonce) match byte-for-byte?
5. Do secret/`keyId`, HMAC algorithm, tag length, and Base64 encoding match?
6. After HMAC, did the replay store or authorizer reject for a separate reason?

In test environments, you can dump a **hex dump of canonical bytes** using dummy data to compare byte-by-byte. In production, avoid logging shared secrets, intact signatures, or URLs containing sensitive info; use request IDs, error codes, and masked fingerprints per security policy.

## 15. Practice Exercise

A Java service uses HMAC-SHA-256 to authenticate:

```text
GET /v1/files/caf%C3%A9%20menu?folder=a%2Fb&tag=a&tag=b&space=x%20y
```

The gateway may decode URLs before forwarding to the backend. The backend signature checker calls `URI.getPath()`, while the client uses `getRawPath()`.

Answer:

1. Why do `getRawPath()` and `getPath()` return different values? Under a raw-path signing contract, which method should be used?
2. How many percent triplets does `é` encode into under UTF-8?
3. Do `a%2Fb`, `a/b`, and `a%252Fb` share the same raw bytes? When could they be interpreted identically?
4. Do `q=a+b` and `q=a%20b` mean the same under RFC3986-style raw queries? What confusion can `URLDecoder` introduce?
5. If the verifier sorts `tag=a&tag=b` and rejoins or drops one value, will the signature match?
6. Why can a valid HMAC request on a path containing `%2E%2E` still pose a path traversal risk?
7. When a gateway rewrites paths, should verification run before or after rewriting, and what information must be preserved?
8. The client double-encodes the raw path: `%2F` becomes `%252F`. What happens to the signature and routing?
9. Why is fragment `#section` missing from the canonical request target received by the HTTP server?
10. If the client signs the right URI yet the request is replayed verbatim within the timestamp window, what control is needed?
11. If the secret leaks, does proper percent encoding stop an attacker from forging new signatures?
12. After HMAC succeeds, a client accesses another merchant via a query string containing duplicate parameters. What checks are needed beyond the signature?

**Answer hints:** (1) Raw preserves escapes; use `getRawPath` for V1; (2) two triplets `%C3%A9`; (3) different raw bytes, converging only through different decoding/normalization steps; (4) raw strings differ; `URLDecoder` uses form semantics and turns `+` into space; (5) no; (6) the router may decode to `..` and traverse outside scope; (7) verify before rewrite or preserve the public-original target from a trusted gateway; (8) signature differs and routed resource may change; (9) fragments are client-side and absent from HTTP request targets; (10) signed timestamp + nonce, atomic replay store; (11) no, key revocation/rotation is required; (12) unify duplicate-parameter parsing and authorize on the actual resource.

## 16. Summary

**Percent encoding is part of the authentication contract, not merely URL beautification.** With HMAC request authentication, distinguish UTF-8 bytes, `%HH` escapes, raw path/query, decoded path/query, and post-router semantics. `%2F`, `%252F`, `%20`, `+`, encoded dot segments, or duplicate query parameters can all create discrepancies across sender, gateway, verifier, and application.

A trustworthy system requires **one unified canonical URI contract**, verification at a boundary preserving the request target, consistent raw/decoded handling, rejection of unnecessary ambiguous path forms, and **authorization on the actual routed resource**. Alongside this, HMAC must protect method, critical headers, and body; timestamps/nonces prevent replay, and key rotation/secret management sustain trust. Only when all layers cooperate does the signature genuinely protect requests from client to server.
