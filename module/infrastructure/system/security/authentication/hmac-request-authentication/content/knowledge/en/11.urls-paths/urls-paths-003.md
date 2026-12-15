# Path Encoding in URLs: Canonicalizing Bytes Correctly Before HMAC Signing

> **Chapter:** URLs and paths  
> **Lesson:** Path encoding  
> **Context:** Designing HTTP request authentication with **HMAC** using a shared secret and a canonical request containing the method, URI, headers, or body per signing contract. This lesson explains how paths are percent-encoded in URIs, why decoding/canonicalization mismatches can break signatures or create vulnerabilities, and how to control this when clients traverse proxies/gateways.

## 1. What Is Path Encoding?

The **path** is the portion of a URI identifying a hierarchical path to a resource. In URIs, the **`/`** character typically serves as the delimiter between **path segments**. **Path encoding** is the method of converting bytes that cannot be represented directly in a URI into **percent-encoding** `%HH`, where `HH` are two hexadecimal digits representing **a single byte**.

Example URL:

```text
https://api.example.test/v1/files/h%E1%BB%93%20s%C6%A1?download=1
                         |----------------------------| |--------|
                                   path                   query
```

Here, the path is:

```text
/v1/files/h%E1%BB%93%20s%C6%A1
```

In terms of user-facing meaning, the final segment may represent `hồ sơ`. However, HMAC does not sign "similar-looking meaning"; it signs **a specific sequence of bytes defined by the contract**. If the client signs a path containing `%E1%BB%93` while the server constructs the path in another representation, the tags will not match unless both parties agree on a safe canonicalization rule.

Immediate takeaways:

- `%HH` represents **one byte**, not necessarily one Unicode character.
- The `/` character is not an arbitrary byte: it signifies **segment boundaries**.
- **`%2F` is an encoded slash**, which can carry a different meaning from a delimiter slash; arbitrarily decoding it can alter routing.
- Method, path, query, headers, and body digest are signed according to the **HMAC contract**; path encoding addresses only one component.
- **Path encoding is not security encryption.** Percent-encoding does not hide information; HTTPS/TLS is required to protect data in transit.

## 2. Separating URL, Request Target, Path, and Query

Consider:

```text
https://api.example.test:443/v1/orders/ORD-42/items?view=full#details
|___| |___________________| |____________________| |_______| |_____|
scheme      authority               path          query    fragment
```

| Component | Example | Role in HTTP HMAC request auth |
| --- | --- | --- |
| **Scheme** | `https` | Governs transport access; TLS is mandatory under API policy. |
| **Authority** | `api.example.test:443` | May determine virtual host/tenant/service; sign or pin via trusted configuration if it affects routing. |
| **Path** | `/v1/orders/ORD-42/items` | Usually **must be signed**, as it selects the endpoint and resource. |
| **Query** | `view=full` | Must be handled **separately** under query encoding/canonicalization contract rules. |
| **Fragment** | `details` | Not sent to HTTP servers in standard request targets; never rely on fragments to protect server operations. |

In HTTP/1.1, an origin-form request target typically looks like:

```http
GET /v1/orders/ORD-42/items?view=full HTTP/1.1
Host: api.example.test
```

In HTTP/2, the equivalent meaning is represented using pseudo-headers `:method`, `:scheme`, `:authority`, and `:path`. The signing contract must define **which logical components are used**, rather than depending on whether the request arrives over HTTP/1.1 or HTTP/2.

**Never merge path and query arbitrarily.** In `/a%3Fb?x=1`, `%3F` lies **inside the path** (a percent-encoded `?` character), while the unencoded `?` later separates the query. Decoding the whole request target before splitting components can turn `%3F` into a new delimiter and yield incorrect results.

## 3. Percent-Encoding Rules per RFC 3986

### 3.1. Unreserved and Reserved

The **unreserved** characters of a URI are:

```text
ALPHA / DIGIT / "-" / "." / "_" / "~"
```

Many canonical path contracts keep these as literal ASCII characters. Remaining bytes may need percent-encoding depending on position and contract.

**Reserved characters** include:

```text
gen-delims: ":" / "/" / "?" / "#" / "[" / "]" / "@"
sub-delims: "!" / "$" / "&" / "'" / "(" / ")" / "*" / "+" / "," / ";" / "="
```

**Warning:** RFC 3986 does **not** require every reserved character to be percent-encoded in every position. In a path segment, certain characters such as `:`, `@`, and sub-delims can appear validly. Because their interpretation depends on the application/router, a signing contract is entitled to pick a **stricter subset**: for example, keeping only unreserved characters literal and requiring all other allowed bytes to be percent-encoded.

| Byte / Character | Common representation in path | Notes |
| --- | --- | --- |
| `A`, `9`, `-`, `_`, `.`, `~` | Kept literal | Part of unreserved set. |
| Space (byte 0x20) | `%20` | **Never default to `+` in paths**. |
| Plus sign `+` | `%2B` if contract uses a strict subset | In paths, `+` does not implicitly mean space as in form query encoding. |
| Percent `%` | `%25` | Prone to double-decoding bugs; requires an explicit policy. |
| Slash `/` | Kept as **segment delimiter** | `%2F` inside a segment is routing-sensitive. |
| Question mark `?` **inside a segment** | `%3F` | An unencoded `?` starts the query. |
| Hash `#` **inside a segment** | `%23` | An unencoded `#` starts the URI fragment. |
| Unicode character `ồ` | UTF-8 bytes encoded individually: `%E1%BB%93` | One character may become **multiple triplets**. |

### 3.2. Percent-Encoding Is **Byte-Level**, UTF-8 Is **Character Encoding**

For the string `hồ sơ`:

1. Unicode text is encoded into **UTF-8 bytes**.
2. Unreserved ASCII bytes can be kept verbatim.
3. Remaining bytes are written as `%HH`, following the contract's hex formatting rule.

Example:

```text
"hồ sơ" (Unicode)
UTF-8 bytes:
  h = 68
  ồ = E1 BB 93
  <space> = 20
  s = 73
  ơ = C6 A1

Path segment:
  h%E1%BB%93%20s%C6%A1
```

Never take the Unicode code point `U+1ED3` of `ồ` and write `%1ED3`: `%HH` always represents **a single byte** and requires **exactly two hex digits**.

**Hex display rule:** `%2f` and `%2F` both encode byte `0x2F` in URI syntax. Many canonical contracts mandate **uppercase** hex (`%2F`), yet changing triplet casing is only one form of normalization; **never unconditionally equate `%2F` with a `/` path delimiter**.

### 3.3. Why Is `+` in a Path Different from `+` in a Form/Query?

In `application/x-www-form-urlencoded`, a space byte can be represented as `+`. This convention belongs to **form encoding**, not general URI path rules.

```text
Path segment representing "a b":
    a%20b

Path segment representing "a+b":
    a%2Bb          (under a contract keeping only unreserved literal)

Form body/query under x-www-form-urlencoded:
    a+b            may be decoded as "a b"
```

Using `java.net.URLEncoder` to "encode a path" is a common mistake: `URLEncoder` serves **form encoding**, not general path-segment encoding. It turns spaces into `+`, which is wrong when the path contract requires `%20`.

## 4. A Path Segment Is Not the Whole Path

The `/` character separates segments:

```text
/v1/users/alice/orders/42
    |___| |___| |____| |__|
   segments after leading slash
```

A route may have a `{userId}` variable. If `userId` is `alice/bob`, you **cannot simply encode the whole path** and trust that `%2F` will be interpreted by every proxy/router as a slash **inside** the ID. Different stacks behave differently:

- Preserve `%2F` and route on the raw path.
- Decode `%2F` into `/` before routing, **increasing the segment count**.
- Reject encoded slashes to prevent path confusion.
- Decode at one layer, then accidentally decode **a second time** downstream.

That is why APIs should prefer **segment identifiers without slashes** (or encode IDs in a safe alphabet such as Base64URL/custom slugs) if every hop in the system cannot be uniformly controlled.

**Encoding a segment ≠ encoding the whole path.** To build `/v1/users/{userId}`, construct the hierarchical `/` separators explicitly and encode **only the segment value**. Do not pass `/v1/users/alice` into a form-urlencode function, which could turn path delimiter slashes into `%2F`.

## 5. Path Encoding Cases That Can Break HMAC or Create Vulnerabilities

| Input path | Risk | Contract decision required |
| --- | --- | --- |
| `/a/b` and `/a%2Fb` | Encoded slash can turn a segment into a different route. | **Prefer rejecting encoded slashes** unless the entire stack is proven consistent. |
| `/a%5Cb` | Encoded backslash may be treated as a path delimiter by some layers. | Reject or enforce a strict, consistent policy. |
| `/a/../admin` | Dot-segment traversal if router collapses it. | Reject dot segments or normalize at the exact trust boundary. |
| `/a/%2e%2e/admin` | Encoded dot segments can become `..` after decoding. | Validate **after contract decoding**, not just by scanning raw `../`. |
| `/a//b` | Repeated slashes may be collapsed by proxies or distinguished by routers. | Specify explicitly; simple APIs can reject. |
| `/a/b/` and `/a/b` | Trailing slash may produce different routes/redirects. | Pick a consistent policy; do not assume equivalence if the framework distinguishes them. |
| `/%41` and `/A` | Percent-encoded unreserved characters can often be normalized. | Normalize **only if** downstream agrees; or reject noncanonical forms. |
| `/%2f` and `/%2F` | Different hex case representing the same byte. | Specify hex case; do not decode slashes into path delimiters. |
| `/a%252Fb` | Double encoding: one decode → `a%2Fb`, two decodes → `a/b`. | Never double-decode; reject ambiguous encodings. |
| `/a%00b` | NUL byte can truncate strings in parsers/libraries or trigger rejection. | Reject NUL/control bytes. |
| `/%C0%AF` | Overlong/malformed UTF-8 may be handled differently across parsers. | Decode UTF-8 **strictly**, rejecting malformed sequences. |
| `/cafe%CC%81` and `/caf%C3%A9` | Unicode decomposed/composed forms look similar. | Specify whether NFC is applied or raw bytes are preserved; verifier and business logic must agree. |
| `/a;b=1` and `/a` | Some routers support matrix parameters after `;`. | Sign/validate exact semantics or reject `;` if unused by the API. |
| `/api/%3Fsecret` | Decoding `%3F` into `?` before splitting path/query shifts parsing. | Split components at the right layer; reject ambiguity. |

**Core security failure:** the verifier signs a **different logical path** than the one the business router actually executes. The HMAC can match what the verifier saw while the request acts on a different resource.

### 5.1. Percent-Encoding ≠ Authorization Bypass Protection

Suppose the system lets a client write to `/v1/users/alice/files` while forbidding `/admin`. If the verifier checks the path before decoding and the backend subsequently decodes `%2e%2e` or `%2F`, an attacker can attempt to route the request outside the signed/permitted scope. An HMAC signature **cannot fix** interpretation discrepancies between layers.

You need **the exact same authenticated request representation** for routing/authorization checks and execution, while rejecting variants unsupported by the contract.

### 5.2. Why Not Decode and Re-Encode Arbitrarily?

A naive "normalizer":

```text
decoded = URLDecode(rawPath)
canonical = URLEncode(decoded)
```

has many flaws:

- `URLDecode` usually applies form rules, turning `+` into a space.
- It can decode `%2F` into a new slash, changing the segment count.
- It can collapse dot segments before/after routing in a different order from the backend.
- Re-encoding Unicode can use a different charset or normalization form.
- Decoding twice turns `%252F` into `/`.
- It may silently ignore invalid percent triplets or malformed UTF-8.

**Every parse/decode/normalize step must have a byte-level specification and clear owner.** Many internal APIs are safer requiring clients to send **one exact canonical path form** and rejecting all others, rather than accepting arbitrary variants and guessing equivalence.

## 6. A Strict Path Encoding Contract for Learning

The illustrative contract `PATH-V1` below **is not a universal URI standard**. It deliberately supports only a **subset of URI paths** to make security testing straightforward in an HMAC API:

1. Path starts with `/`. The root path `/` is allowed.
2. No **empty segments** inside the path (no `//`), and no trailing slash except for root.
3. Client segments may contain Unicode, but on the wire **must be ASCII with UTF-8 percent-encoding**.
4. Inside each segment, keep only **unreserved** ASCII `A-Z a-z 0-9 - . _ ~` literal; every other byte is encoded as `%HH` with **uppercase hex**.
5. Reject `.` and `..` after percent-decoding; do not "collapse" them.
6. Reject slash, backslash, `;`, and control characters inside segments even when percent-encoded; disallow hidden matrix-params or path delimiters.
7. Reject literal `?`/`#` in the raw path: they are URI delimiters, not segment data.
8. Decode percent-encoding using **strict UTF-8**, rejecting invalid/overlong UTF-8 and unpaired surrogates.
9. For the illustrative API, **forbid `%` characters after decoding** to reduce double-encoding/double-decoding risk (`%25` is rejected). If business requirements demand literal percent signs, add dedicated rules and tests.
10. Do not implicitly Unicode-normalize NFC/NFD: Unicode strings with different bytes remain distinct. If NFC is desired, specify it explicitly across client, verifier, **and business logic** before changing the contract.
11. The verifier computes the canonical representation from the raw path, then **requires the incoming raw path to equal the canonical path**. Never silently accept `/%41` for `/A` or `/%2b` for `/%2B`.

**Why reject noncanonical inputs?** When multiple reverse proxies and routers handle URIs differently, accepting alternative representations can cause the verifier to sign one path while the backend routes another. Requiring a single wire form reduces the surface of behaviors to support.

**Intentional limitation:** this example rejects certain **RFC 3986-valid** paths such as segments containing `;` or encoded slashes. That does not make the RFC wrong; it is an **API contract decision**. Use `PATH-V1` only when the ingress path, framework, and router can all enforce the same policy.

## 7. Java 17+: Encoding Segments and Checking Canonical Raw Paths

The code below clearly demonstrates how to:

- Encode each **UTF-8 byte** of a segment.
- Avoid `URLEncoder` for path encoding.
- Parse `%HH` from a **raw path** provided by the HTTP adapter before decoding into logical segments.
- Reject hidden slashes/backslashes, dot segments, control characters, `;`, post-decode percent signs, and invalid UTF-8.
- Compare against canonical form to reject mixed-case escapes or encoded unreserved characters.
- Preserve application-constructed slash delimiters.

```java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

public final class StrictPathEncodingV1 {
    private static final char[] HEX = "0123456789ABCDEF".toCharArray();

    private StrictPathEncodingV1() {}

    private static boolean unreserved(int b) {
        return (b >= 'A' && b <= 'Z')
                || (b >= 'a' && b <= 'z')
                || (b >= '0' && b <= '9')
                || b == '-' || b == '.' || b == '_' || b == '~';
    }

    private static void validateSegmentText(String text) {
        if (text.isEmpty() || text.equals(".") || text.equals("..")) {
            throw new IllegalArgumentException("Empty/dot path segment");
        }
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            // Contract restriction for this API, not general URIs.
            if (c == '/' || c == '\\' || c == ';' || c == '%'
                    || c < 0x20 || c == 0x7F) {
                throw new IllegalArgumentException(
                        "Forbidden character in path segment");
            }
        }
    }

    public static String encodeSegment(String segment)
            throws CharacterCodingException {
        validateSegmentText(segment);
        ByteBuffer bytes = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .encode(CharBuffer.wrap(segment));

        StringBuilder encoded = new StringBuilder();
        while (bytes.hasRemaining()) {
            int b = bytes.get() & 0xFF;
            if (unreserved(b)) {
                encoded.append((char) b);
            } else {
                encoded.append('%')
                        .append(HEX[b >>> 4])
                        .append(HEX[b & 15]);
            }
        }
        return encoded.toString();
    }

    private static int hex(char ch) {
        if (ch >= '0' && ch <= '9') return ch - '0';
        if (ch >= 'a' && ch <= 'f') return ch - 'a' + 10;
        if (ch >= 'A' && ch <= 'F') return ch - 'A' + 10;
        return -1;
    }

    private static String canonicalSegment(String rawSegment)
            throws CharacterCodingException {
        if (rawSegment.isEmpty()) {
            throw new IllegalArgumentException("Empty path segment");
        }

        ByteArrayOutputStream decodedBytes = new ByteArrayOutputStream();
        for (int i = 0; i < rawSegment.length();) {
            char ch = rawSegment.charAt(i);
            if (ch == '%') {
                if (i + 2 >= rawSegment.length()) {
                    throw new IllegalArgumentException("Truncated %HH");
                }
                int high = hex(rawSegment.charAt(i + 1));
                int low = hex(rawSegment.charAt(i + 2));
                if (high < 0 || low < 0) {
                    throw new IllegalArgumentException("Malformed %HH");
                }
                decodedBytes.write((high << 4) | low);
                i += 3;
            } else {
                // Wire path must be unreserved ASCII or %HH.
                if (ch > 0x7F || !unreserved(ch)) {
                    throw new IllegalArgumentException(
                            "Raw path contains noncanonical character");
                }
                decodedBytes.write(ch);
                i++;
            }
        }

        String decoded = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(decodedBytes.toByteArray()))
                .toString();

        // encodeSegment enforces slash, backslash, dot segments,
        // %, semicolon, and control char limits after decoding.
        String canonical = encodeSegment(decoded);
        if (!rawSegment.equals(canonical)) {
            throw new IllegalArgumentException(
                    "Noncanonical segment; use: " + canonical);
        }
        return canonical;
    }

    public static String canonicalRawPath(String rawPath)
            throws CharacterCodingException {
        if (rawPath == null || rawPath.length() > 4096
                || !rawPath.startsWith("/")) {
            throw new IllegalArgumentException("Invalid raw path");
        }
        if (rawPath.equals("/")) return "/";

        String[] parts = rawPath.substring(1).split("/", -1);
        List<String> canonicalParts = new ArrayList<>();
        for (String part : parts) {
            canonicalParts.add(canonicalSegment(part));
        }
        return "/" + String.join("/", canonicalParts);
    }

    private static void expectRejected(String rawPath) throws Exception {
        try {
            canonicalRawPath(rawPath);
            throw new AssertionError("Must reject: " + rawPath);
        } catch (IllegalArgumentException
                 | CharacterCodingException expected) {
            // Reject ambiguous or noncanonical inputs.
        }
    }

    public static void main(String[] args) throws Exception {
        String raw = "/v1/files/" + encodeSegment("hồ sơ+2026");
        String expected = "/v1/files/h%E1%BB%93%20s%C6%A1%2B2026";
        if (!expected.equals(raw)
                || !raw.equals(canonicalRawPath(raw))) {
            throw new AssertionError("Canonical UTF-8 path mismatch");
        }

        expectRejected("/v1/files/a%2Fb");   // encoded slash
        expectRejected("/v1/files/%2e%2e"); // encoded dot-dot
        expectRejected("/v1/files/%41");    // encoded unreserved
        expectRejected("/v1/files/a//b");   // empty segment
        expectRejected("/v1/files/%C0%AF"); // malformed UTF-8
        expectRejected("/v1/files/a%252Fb");// double encoding

        System.out.println("PASS: strict path encoding");
        System.out.println("Canonical raw path: " + raw);
    }
}
```

### Reading the Code and Important Limitations

- `encodeSegment("hồ sơ+2026")` UTF-8 encodes **byte by byte**; `+` becomes `%2B` and space becomes `%20`.
- `canonicalRawPath(...)` accepts only **already-canonical raw paths**; it does not silently normalize.
- `/%41` is rejected even though `%41` corresponds to `A`, because the contract requires writing unreserved characters literally. This behavior is **intentionally stricter than the RFC** to cut ambiguity.
- `/%2F` is rejected because it decodes to a slash **inside a segment**.
- `/%2e%2e` is rejected because it decodes to the dot segment `..`.
- `/%C0%AF` is rejected due to invalid UTF-8.
- `/%252F` is rejected because a `%` remains after decoding; the example contract disallows literal percent signs.
- The example does not perform Unicode NFC normalization; if an API needs it, it must be defined and implemented explicitly.
- The example does not solve all proxy issues, request smuggling, route controls, host handling, queries, or framework mappings. **Deploy to production only after the full contract and verification boundary have been designed.**

**Never let a URL framework decode the path before passing it to this function**, because the distinction between `%2F` and `/` may already be lost. The canonicalizer must receive a **trusted raw-path representation at the exact verification point**.

## 8. Java `URI` and the Mistake of Misusing `URLEncoder`

### 8.1. `java.net.URI` Raw Path vs. Decoded Path

Java example:

```java
import java.net.URI;

URI uri = URI.create(
        "https://api.example.test/v1/files/a%2Bb?download=1");

System.out.println(uri.getRawPath()); // /v1/files/a%2Bb
System.out.println(uri.getPath());    // /v1/files/a+b
System.out.println(uri.getRawQuery()); // download=1
```

`getRawPath()` preserves percent-encoding in the URI object; `getPath()` returns the path after percent-decoding. **Neither automatically guarantees the original wire bytes if a framework/proxy already processed the request before constructing the `URI`.**

For HMAC, do not blindly use `uri.getPath()` to build the signing input if the contract needs to distinguish encoded slashes from delimiter slashes. At the same time, `getRawPath()` is **not automatically a "canonical path"**: it must still be validated and normalized/rejected per contract.

### 8.2. Why Is `URLEncoder` Unsuitable for Paths?

`java.net.URLEncoder` implements `application/x-www-form-urlencoded` rules. For example:

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String value = "hồ sơ+2026";
String form = URLEncoder.encode(value, StandardCharsets.UTF_8);
// Example form output: h%E1%BB%93+s%C6%A1%2B2026
```

Here spaces become `+`, whereas the `PATH-V1` contract requires `%20`. **Do not use `URLEncoder.encode(...)` to sign raw paths**, and do not run `URLDecoder.decode(...)` across an entire path using form rules.

To build a multi-segment URL, encode **each segment separately**, then join them with application-controlled `/` delimiters. For frameworks with their own URI builders, verify the encoder's semantics—especially slashes in path parameters, existing percent-encodings, and double-encoding behavior.

## 9. From Path Encoding to Canonical Request and HMAC

An example request using a canonicalized path:

```http
POST /v1/files/h%E1%BB%93%20s%C6%A1%2B2026?mode=replace HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: client-A-k2
X-Timestamp: 1795800000
X-Nonce: 46812f7bdfd342699bd04a9f955c3eb4
X-Signature: v1=<BASE64URL_TAG>

{"visibility":"private"}
```

Suppose the `HMAC-SHA256/v1` signing contract specifies:

```text
canonicalRequest =
    METHOD + "\n" +
    AUTHORITY + "\n" +
    CANONICAL_PATH + "\n" +
    CANONICAL_QUERY + "\n" +
    CANONICAL_SIGNED_HEADERS + "\n" +
    SIGNED_HEADER_NAMES + "\n" +
    LOWERCASE_HEX_SHA256_RAW_BODY

bytesToSign =
    UTF8("HMAC-SHA256/v1\n" + canonicalRequest)

tagBytes = HMAC-SHA256(sharedSecretBytes, bytesToSign)
```

`CANONICAL_PATH` must pass the `PATH-V1` policy: `/v1/files/h%E1%BB%93%20s%C6%A1%2B2026`. The query `mode=replace` needs **its own rules**; do not mix form-query rules with path encoding.

The illustrative canonical request takes the form:

```text
POST
api.example.test
/v1/files/h%E1%BB%93%20s%C6%A1%2B2026
mode=replace
content-type:application/json
x-key-id:client-A-k2
x-nonce:46812f7bdfd342699bd04a9f955c3eb4
x-timestamp:1795800000
content-type;x-key-id;x-nonce;x-timestamp
<SHA256_HEX_OF_EXACT_RAW_BODY>
```

`<SHA256_HEX_OF_EXACT_RAW_BODY>` and `<BASE64URL_TAG>` are **teaching placeholders**, not precomputed hashes/signatures; in real execution, replace them with values computed from the exact body bytes and secret. The timestamp/nonce are for illustration only; never reuse them.

**Why must the path be signed?** If the signature protected only the body and an attacker altered the request from `/v1/files/alice` to `/v1/files/bob`, the endpoint/resource could change while the tag remained valid. When method, authority/path, query, and body digest are included in the signed input, modifying those fields causes an HMAC mismatch—provided the verifier and router interpret **the exact same verified path**.

### Verification Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / reverse proxy
    participant V as HMAC verifier
    participant R as Credential registry
    participant N as Nonce store
    participant B as Business router
    C->>C: Encode segments, build canonical raw path
    C->>C: Build canonical request, HMAC with secret
    C->>G: HTTP request + keyId, timestamp, nonce, tag
    G->>V: Forward request and trusted raw path
    V->>R: Look up credential by keyId
    R-->>V: Secret, principal, status
    V->>V: Validate path encoding, canonical request
    V->>V: Compare HMAC over bytesToSign
    V->>N: Atomic claim (keyId, nonce)
    N-->>V: Nonce unused
    V->>B: Authenticated principal + verified path
    B->>B: Authorize on actual resource
```

The diagram omits timestamp checking and parsing-error paths for brevity. **Claim the nonce only after the HMAC is valid** and the timestamp falls within the freshness window; business logic must use the same verified route/identity.

## 10. How Can Proxies/Gateways Alter the Path?

Behind a gateway, encoding the path properly on the client is **not enough**. Hops can:

- Rewrite path prefixes: `/public/v1/files/a` → `/v1/files/a`.
- Decode `%2F` or reject encoded slashes before forwarding.
- Collapse `//` to `/` or resolve dot segments `/a/../b`.
- Normalize percent-hex uppercase/lowercase.
- Alter `Host`/`:authority` or translate HTTP/1.1 to HTTP/2.
- Transform URI path parameters, matrix parameters, or servlet routing paths based on configuration.
- Forward `X-Original-URI`, `X-Rewrite-URL`, or `X-Forwarded-*` with unverified values if the application blindly trusts client-sent headers.

| Verification point | Advantages | Mandatory requirements |
| --- | --- | --- |
| **Gateway verifies before rewrite** | Sees the Internet-facing request target and enforces path-encoding policy at ingress. | Gateway must align parsing with the router, strip caller-claimed principal headers, verify HMAC, and pass identity over a protected internal channel. |
| **Service verifies after rewrite** | Service checks the tag and credentials itself. | Must define which raw/logical path is signed and get the original from a **trusted source**; service must never trust caller-controlled `X-Original-URI`. |
| **Multiple layers check** | Can add enforcement at each trust boundary. | Every layer must understand the signing contract and avoid incompatible route representations. |

**Common failure example:**

```text
Client signs:
  POST /public/v1/files/a%2Bb

Gateway forwards:
  POST /v1/files/a%2Bb

Verifier reconstructs:
  POST /v1/files/a%2Bb
```

If the client signs `/public/v1/files/a%2Bb` while the server signs `/v1/files/a%2Bb`, the signature **does not match**. Do not fix this by removing the path from HMAC. Place verification before rewriting or specify a canonical **logical path** that both client and server construct and the gateway protects.

**Trust boundary testing:** the backend must have no direct Internet-exposed path bypassing the verifier, and any internal headers carrying principal or original-raw-path metadata must be stripped from untrusted requests before the gateway sets trusted values.

## 11. Security Invariants to Maintain When Handling Paths

1. **Sign the method together with the path.** `POST /v1/files/x` differs from `DELETE /v1/files/x`.
2. **Sign the authority when it affects routing/tenants.** The same path on another host may target a different resource.
3. **Never assume two byte-different paths are equivalent.** Normalize only when backend and verifier agree on exact semantics.
4. **Reject parser ambiguity.** Encoded slashes, backslashes, dot segments, double encoding, malformed UTF-8, and repeated slashes require decisive rules.
5. **Queries have a separate contract.** Never apply `URLEncoder` to paths and share a form-query parser indiscriminately.
6. **Hash the exact raw body bytes** when signing a body; semantically identical JSON with different bytes produces a different digest.
7. **Bind key ID, timestamp, and nonce** into the signing input. A key ID only looks up the secret; it is not proof of identity.
8. **Never use spoofed source paths.** `X-Original-URI` from the Internet is untrusted until a trusted gateway replaces and protects it.
9. **The executed route must match the verified route.** Avoid verifying a raw path while the handler runs on a double-decoded path.
10. **Do not confuse authentication with authorization.** A matching HMAC validates only the credential and signing input; the principal must still be authorized for the route/resource.

### Replay Remains a Risk Even When the Path Is Properly Signed

An attacker can copy a valid request with a canonical path and valid signature and **resend it**. HMAC has no memory of previously processed requests. You need:

- `X-Timestamp` and `X-Nonce` to be **signed**.
- Server verification of the freshness window and an **atomic nonce claim** on `(keyId, nonce)` in a shared store.
- Nonce TTL covering the entire validity window of the timestamp. With a symmetric ±300-second window, a 300-second TTL from first receipt can be too short.
- When the replay store fails on sensitive APIs, **fail closed** per policy.

For POST requests with business side effects, an **idempotency key** is a separate concern: legitimate retries can use a new nonce, new signature, and the same signed idempotency key to prevent recording a transaction twice. Do not substitute a replay cache for a transaction/idempotency policy.

### Rotation Remains a Separate Operational Risk

When rotating `client-A-k1` to `client-A-k2`:

- The server uses `keyId` to look up the **exact secret**, principal, environment, and credential status.
- Old `REVOKED`/`EXPIRED` credentials must be rejected even if the tag computed with the old key still matches.
- The client signs new requests with the new key; `PATH-V1` path encoding can remain unchanged if the contract has not changed.
- Never try every key until a matching HMAC is found.
- Java's `Mac.reset()` **does not change the key**; switching keys requires `init(newKey)` or a new `Mac` instance.

## 12. Path Encoding Test Suite for HMAC Requests

Execute in an authorized test environment using test clients/secrets, a real gateway, and a verifier with a replay store. First establish a valid request, then vary **one parameter at a time** to observe behavior.

| # | Test case | Expected result |
| --- | --- | --- |
| 1 | `/v1/files/alice` as a canonical ASCII path. | Client and server produce identical path/signing bytes; valid tag. |
| 2 | `/v1/files/h%E1%BB%93%20s%C6%A1` using standard UTF-8 percent-encoding. | Accepted if router/backend process the exact same raw path. |
| 3 | Send raw path containing literal space instead of `%20`. | Rejected under `PATH-V1`. |
| 4 | Use literal `+` instead of `%20`. | Rejected or treated as literal plus depending on contract; **never implicitly treated as space**. |
| 5 | `a%2Bb` vs. `a+b`. | Only the contract-compliant encoding is accepted; do not confuse plus with space. |
| 6 | `/a%2Fb` vs. `/a/b`. | Encoded slash rejected; no route structure change after verification. |
| 7 | `/a%5Cb` or literal backslash. | Rejected under the sample contract. |
| 8 | `/a/../admin` or `/a/%2e%2e/admin`. | Reject dot segments, including escaped ones. |
| 9 | `/a//b` or `/a/b/`. | Reject empty/trailing segments, except root `/`. |
| 10 | `/%41` vs. `/A`. | `/%41` rejected as noncanonical unreserved; `/A` accepted. |
| 11 | `/%2b` vs. `/%2B`. | Only uppercase percent-hex accepted when other bytes are allowed. |
| 12 | `/a%252Fb`. | Rejected because literal percent after decode carries double-decoding risk per contract. |
| 13 | `/%C0%AF` or `/%FF`. | Reject invalid/overlong UTF-8. |
| 14 | `/a%00b` and escaped control characters. | Reject control/NUL bytes. |
| 15 | `/a;b=1` or `/a%3Bb`. | Reject matrix-param semicolons per contract. |
| 16 | Unicode composed vs. decomposed (`é` vs. `e` + combining accent). | Not treated as identical unless the contract mandates NFC. |
| 17 | Change path `/v1/files/alice` to `/v1/files/bob`, keeping tag. | HMAC mismatch because the path is in the signing input. |
| 18 | Change method `POST` to `DELETE`, keeping path and tag. | HMAC mismatch because the method is signed. |
| 19 | Send identical URL over HTTP/1.1 and HTTP/2. | Same logical request and canonical bytes when components are preserved. |
| 20 | Gateway rewrites path prefix after client signs. | Verifier uses the contract-specified value; mismatches fail closed rather than dropping path signing. |
| 21 | Proxy auto-decodes `%2F` or collapses dot segments. | No bypass path; reject at ingress or canonicalize safely end-to-end. |
| 22 | Client injects fake `X-Original-URI` or `X-Forwarded-Host`. | Verifier does not treat them as a trusted path/authority source. |
| 23 | Key ID A with tag signed by secret B. | Authentication fails; principal A is not assigned. |
| 24 | Replay exact request with the same nonce. | Atomic nonce store rejects replay despite valid HMAC. |
| 25 | Revoked old key used to sign valid request. | Credential rejected; rotation is enforced. |
| 26 | Principal A signs valid path to a resource owned only by B. | Authentication may succeed; authorization must deny. |

### Diagnosing Path Signature Errors

Using **non-sensitive fixtures**, compare in order:

```text
[1] HTTP method (exact token)
[2] Authority / host at verification point
[3] Raw request target before proxy
[4] Raw path and order of percent-escapes
[5] Set of path segments; slash/encoded slash/dot segments
[6] UTF-8 decoding and Unicode normalization policy
[7] Actual canonical path signed by verifier
[8] Path used by business router/authorization
[9] Canonical query (separate from path)
[10] Signed headers and raw body digest
[11] Bytes of string-to-sign (UTF-8, LF, version)
[12] Key ID -> secret, HMAC tag bytes, Base64URL transport
[13] Timestamp/nonce, freshness, and replay store
```

Never log raw secrets, full signatures, or paths containing sensitive data in production. For high-security endpoints, log a **correlation ID**, sanitized key ID if needed, error category (`noncanonical_path`, `bad_signature`, `stale_timestamp`, `nonce_reused`, `forbidden`), and access-controlled diagnostics.

## 13. Self-Check Questions

**Question 1.** Why cannot `%2F` be arbitrarily treated as having the same meaning as `/`?

*Answer:* `/` separates path segments; `%2F` is an encoded slash byte **inside a single segment** per URI rules. Decoding at different layers can alter route structure, causing the verifier to sign something different from what the backend executes.

**Question 2.** For the Unicode character `ồ`, why can you not use `%1ED3`?

*Answer:* Percent-encoding encodes individual **bytes**, each triplet having exactly two hex digits. `ồ` encodes in UTF-8 as `E1 BB 93`, so the corresponding form is `%E1%BB%93`.

**Question 3.** Is `URLEncoder.encode("a b", UTF_8)` appropriate for encoding a path segment?

*Answer:* Not by default. `URLEncoder` follows form encoding and turns spaces into `+`, whereas path contracts normally require `%20`. Use a dedicated path-segment encoder or a URI builder with verified semantics.

**Question 4.** Why is `URI.getRawPath()` not synonymous with "canonical path"?

*Answer:* `getRawPath` returns the percent-encoded path from the URI object, without enforcing signing policies on encoded slashes, dot segments, percent-hex casing, UTF-8, and router/proxy boundaries.

**Question 5.** Why might `/caf%C3%A9` and `/cafe%CC%81` produce different signatures?

*Answer:* They contain different UTF-8 bytes representing composed and decomposed Unicode forms. Unless the contract applies the same Unicode normalization rule, they are two distinct signing inputs.

**Question 6.** Why does the `PATH-V1` example reject `/%41` even though byte `0x41` is the letter `A`?

*Answer:* Because the sample API allows unreserved characters only in literal form and rejects alternative representations. Reducing the number of valid path forms prevents parser mismatches; this is an API policy stricter than the URI RFC.

**Question 7.** If a proxy rewrites `/public/v1/files/a` to `/v1/files/a`, should the path be dropped from the signing input so HMAC matches?

*Answer:* No. Dropping the path allows a valid tag to be reused on a different endpoint. Align the verification point / canonical logical path or forward the original value across a protected trust boundary.

**Question 8.** If an HMAC is valid for `/v1/files/alice`, is the client's principal allowed to access all of Alice's files?

*Answer:* No. HMAC verifies possession of the secret and integrity of the signed data. **Authorization** must decide whether the principal has access to a specific file/resource.

**Question 9.** Does a valid HMAC signature over a canonical path prevent replay attacks by itself?

*Answer:* No. Signed timestamps and nonces, freshness checks, an atomic nonce store, and an appropriate TTL are required.

**Question 10.** Can the same secret be shared across all environments and remain "safe" thanks to canonical paths?

*Answer:* No. Separate credentials must be provisioned per client and environment, with key rotation/revocation and post-authentication permission checks. Path encoding does not solve secret protection.

---

## References

- [RFC 3986 – Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): distinguishing URI components, unreserved/reserved characters, percent-encoding, path segments, and dot-segment removal.
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP request target, methods, and semantics of HTTP fields.
- [RFC 9112 – HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request-line syntax and HTTP/1.1 message handling.
- [RFC 9421 – HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): binding HTTP components in a signature base.
- [Oracle Java SE 17 – `java.net.URI`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URI.html): `getRawPath` and `getPath`.
- [Oracle Java SE 17 – `URLEncoder`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLEncoder.html): how form encoding differs from path encoding.
- [Oracle Java SE 17 – `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): computing HMAC over signing input bytes.

**Key takeaway:** Path encoding is a convention for **byte representation and URI segment boundaries**, not "prettifying URLs". In HMAC request authentication, the client and verifier must use the **exact same byte-level canonical path**, and the router must execute the **exact verified path**. Handle `%2F`, `.`/`..`, percent-hex casing, UTF-8, `+`, double decoding, and gateway rewrites deliberately; at the same time, sign method/URI/headers/body per contract, prevent replay with timestamps/nonces, manage secret/key rotation, and perform separate authorization checks.
