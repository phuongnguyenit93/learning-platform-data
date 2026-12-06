# Distinguishing Character Encoding, URL Encoding, Compression, and Encryption

In HTTP communication, terms like **encode**, **decode**, **compress**, and **encrypt** all involve transforming data, yet they solve **four completely different problems**. A single request can carry JSON character-encoded as UTF-8, URL parameters using percent-encoding, a gzip-compressed body, and the entire exchange running over HTTPS protected by TLS. None of these transformations replaces any of the others.

This lesson belongs to the **Content and Formats** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. From URL, method, status code, headers, and body to HTTP versions and connections, we will examine the exact roles of **character encoding**, **URL encoding**, **content coding/compression**, and **cryptographic encryption**, learn when to use each technique, and diagnose bugs when client–server data exchange breaks semantically.

## 1. Four Questions, Four Mechanisms

Distinguish them by their core questions:

| Mechanism | Problem it solves | Example | Does it provide confidentiality? |
|---|---|---|---|
| **Character encoding** | Which bytes represent a Unicode string? | UTF-8, UTF-16 | No |
| **URL encoding** (*percent/form encoding*) | How are data characters placed safely and unambiguously inside a **URL component**? | `%20`, `%C3%A0`, `%26`, `+` in forms | No |
| **Compression** | How to reduce bytes needed for transport/storage? | gzip, br, zstd when supported | No |
| **Encryption** | How to prevent parties without the key from reading the content? | TLS for HTTPS; application-level encryption when specifically required | Yes, within the right scope and threat model |

Example with the Vietnamese phrase `Cà phê`:

- **UTF-8** defines the bytes representing `à` and `ê`.
- **Percent-encoding** places those bytes into a query or path as `%C3%A0`, `%C3%AA`, without colliding with URL delimiters.
- **gzip** can compress a JSON body containing that phrase; the output is **compressed bytes**, not directly readable text.
- **TLS** protects message bytes in transit between authenticated HTTPS endpoints; it does not alter the business value `"Cà phê"`.

Do not lump all four together as “encoding” or “encryption” while ignoring intent. Saying “the password was URL-encoded” **does not mean** the password is protected from observers or anyone with access to logs.

### Layer-by-Layer View

```mermaid
flowchart TD
    A["Application value: Cà phê"] --> B["Serializer: create JSON if body needs JSON"]
    B --> C["Character encoding: characters → UTF-8 bytes"]
    C --> D["Optional content coding: gzip/br"]
    D --> E["HTTP framing: body, headers, stream"]
    E --> F["TLS when using HTTPS"]
    F --> G["Network connection"]
    G --> H["Receiver: verify and decrypt TLS"]
    H --> I["HTTP framing and content decoding"]
    I --> J["UTF-8 decoding, JSON parser"]
    J --> K["Application data"]
```

**URL encoding is a separate branch:** it applies to **URL components** when building paths/queries, not as a mandatory step for JSON bodies. The path in the diagram illustrates a JSON body with compression; some requests have no body or do not enable content coding.

## 2. Character Encoding: From Unicode to Bytes

Inside a program, strings are Unicode characters/values. Over the wire, HTTP transmits **bytes**. Sender and receiver must share the same conversion rule.

Consider the string:

```text
Cà phê & trà
```

When encoded as UTF-8, the bytes can be written in hex:

```text
Chars:  C   à     ␠  p  h  ê     ␠  &  ␠  t  r  à
Hex:    43  C3 A0 20 70 68 C3 AA 20 26 20 74 72 C3 A0
```

The `␠` symbol marks a space; `C3 A0` is the **two UTF-8 bytes** of `à`, while `C3 AA` is the two bytes of `ê`. The whole string has **12 Unicode code points** and **15 UTF-8 bytes**, because non-ASCII characters use multiple bytes.

One character does not always equal one byte. Nor should you assume:

- `String.length()` in Java always equals Unicode code points (Java counts UTF-16 code units).
- Code point count always equals “user-perceived characters” (grapheme clusters can combine multiple code points).
- `Content-Length` equals character count in the body (it counts bytes per HTTP semantics).

### UTF-8, UTF-16, and Raw Bytes

Two different encodings produce different byte sequences from the same string. When one side sends UTF-8 and the other reads it using another encoding, characters can turn into `CÃ  phÃª` or replacement characters ``. That is a **character decoding bug**, not TLS “decrypting wrongly.”

Java example:

```java
import java.nio.charset.StandardCharsets;

public class Utf8Example {
    public static void main(String[] args) {
        String original = "Cà phê & trà";
        byte[] bytes = original.getBytes(StandardCharsets.UTF_8);

        System.out.println(bytes.length); // 15

        String restored = new String(bytes, StandardCharsets.UTF_8);
        System.out.println(restored); // Cà phê & trà

        // Hex bytes for comparison, not ASCII bytes of hex characters:
        for (byte b : bytes) {
            System.out.printf("%02X ", b & 0xFF);
        }
    }
}
```

**Do not use `new String(binaryFileBytes, UTF_8)` on arbitrary image/PDF/ZIP files.** Turning binary bytes into a string and re-encoding can alter the data. The content's media type—not the fact that “HTTP uses bytes”—determines whether a character decoder is needed.

## 3. `charset`, `Content-Type`, and Per-Format Rules

HTTP uses the `Content-Type` header to describe a representation's media type. For certain textual media types, the `charset` parameter specifies how to decode bytes into characters:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

Cà phê & trà
```

The client decodes the text body as UTF-8. An HTML page might use:

```http
Content-Type: text/html; charset=utf-8
```

and inside the document also include:

```html
<meta charset="utf-8">
```

Avoid metadata contradicting the actual bytes. For HTML, encoding detection also follows format-specific and browser rules.

For JSON exchanged between systems:

```http
Content-Type: application/json
```

RFC 8259 requires **UTF-8** for JSON exchanged between systems outside a closed ecosystem; the `application/json` registration **does not define a `charset` parameter**. Thus do not require `; charset=utf-8` for JSON to be considered valid. What matters most is that the body is actually encoded properly.

For XML, encoding also depends on XML rules and declarations such as:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<message>Cà phê</message>
```

**There is no unconditional rule that “all HTTP text defaults to UTF-8” across every media type.** Rely on the format specification and integration contract.

### `Content-Language` Is Not a Charset

```http
Content-Language: vi
Content-Type: text/plain; charset=utf-8
```

`vi` describes **the natural language of the content**, whereas `utf-8` describes the byte encoding of the text. Vietnamese text can be sent in various character encodings; choosing UTF-8 maximizes compatibility, yet `Content-Language: vi` does not force bytes into UTF-8.

## 4. URL Encoding: Percent-Encoding per Component

A URL has **syntactic structure**: scheme, authority/host, path, query, and fragment. Characters such as `?`, `#`, `&`, or `=` can act as delimiters **in specific contexts**. When they appear inside **data values**, they must be encoded to avoid misinterpretation.

Percent-encoding uses **`%HH`**, where `HH` is two hexadecimal digits representing **one byte**. When a Unicode character requires multiple UTF-8 bytes, it produces multiple `%HH` sequences.

Example of a filename as **a path segment**:

```text
Original name:    Cà phê & trà
Path segment:     C%C3%A0%20ph%C3%AA%20%26%20tr%C3%A0
Illustrative URL: https://files.example.test/items/C%C3%A0%20ph%C3%AA%20%26%20tr%C3%A0
```

Explanation:

- `à` → UTF-8 bytes `C3 A0` → `%C3%A0`.
- `ê` → bytes `C3 AA` → `%C3%AA`.
- Space can be percent-encoded as `%20`.
- `&` becomes `%26` when included in a value without ambiguity.

### Never Encode an Entire URL as a Single Value String

Example:

```text
https://api.example.test/products/42?lang=vi
```

The `:`, `/`, and `?` characters here have structural roles. Percent-encoding **the whole URL** like a form name/value alters its structure so it no longer represents the intended route/query.

**Principle:** identify whether you are encoding a **path segment, query parameter name/value, or form field**, and use the right API for that component. Never run a blanket find-and-replace over `/` or `?` across an entire URL.

### Path and Query Have Different Rules

| Location | `+` sign | Space | Notes |
|---|---|---|---|
| Path segment `/files/a+b.txt` | Usually literal plus sign | Usually percent-encoded as `%20` | Use a proper path-segment encoding API |
| Query value per `application/x-www-form-urlencoded` | `+` is parsed as space | Form serializers emit `+` | Literal plus requires `%2B` |
| Query using a custom syntax parser | Depends on contract/parser | May use percent-encoding | Do not blindly apply form rules to all URLs |
| JSON body `{"x":"a+b"}` | Ordinary `+` character | JSON string character | Do not URL-encode JSON strings |

**Do not use a form URL decoder to decode an entire path.** In form contexts, `+` becomes a space; in a path, it may need to stay a literal plus sign.

## 5. Form URL Encoding: Space Becomes `+`, Literal Plus Becomes `%2B`

`application/x-www-form-urlencoded` is a format of name–value pairs, commonly used when submitting HTML forms or building queries with `URLSearchParams`.

Example data:

| Field | Value |
|---|---|
| `q` | `Cà phê & trà` |
| `note` | `a+b=c` |

Result when form-encoded in UTF-8:

```text
q=C%C3%A0+ph%C3%AA+%26+tr%C3%A0&note=a%2Bb%3Dc
```

The `&` separator between pairs and `=` between name and value belong to **form syntax**; literal `&`, `+`, `=` appearing as **data** must be encoded properly to avoid confusion.

| Original value | Form-encoded value | After proper decoding |
|---|---|---|
| `a b` | `a+b` | `a b` |
| `a+b` | `a%2Bb` | `a+b` |
| `a&b` | `a%26b` | `a&b` |
| `a=b` | `a%3Db` | `a=b` |
| `Cà phê` | `C%C3%A0+ph%C3%AA` | `Cà phê` |

In Java 11+:

```java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public class FormEncodingExample {
    public static void main(String[] args) {
        String value = "Cà phê & trà";

        String encoded = URLEncoder.encode(
            value, StandardCharsets.UTF_8
        );
        System.out.println(encoded);
        // C%C3%A0+ph%C3%AA+%26+tr%C3%A0

        System.out.println(URLDecoder.decode(
            encoded, StandardCharsets.UTF_8
        )); // Cà phê & trà
    }
}
```

**`java.net.URLEncoder`/`URLDecoder` handle form encoding**, not encoding/decoding arbitrary URLs. They must be used specifically on form names/values, not automatically applied to paths or whole URLs containing schemes and hosts.

In JavaScript:

```javascript
const params = new URLSearchParams();
params.append("q", "Cà phê & trà");
params.append("note", "a+b=c");

console.log(params.toString());
// q=C%C3%A0+ph%C3%AA+%26+tr%C3%A0&note=a%2Bb%3Dc

console.log(params.get("note")); // a+b=c
```

`URLSearchParams` is the right API to avoid concatenating query strings by hand. For path segments, pick a path-segment encoder rather than misusing `URLSearchParams` to build paths.

## 6. Encoding, Decoding, and Out-of-Order Processing Bugs

Suppose a form body is:

```text
note=a%26b%3Dc&tag=http
```

The right order is:

1. Split pairs at **unencoded** `&` signs.
2. Split name and value at `=` according to form rules.
3. On each component, turn `+` into space and percent-decode into bytes.
4. Decode bytes into characters using the agreed encoding (usually UTF-8).
5. Apply name/value validation.

If you **decode everything before splitting**, `%26` turns into `&` and creates a phantom field. Out-of-order steps corrupt data or create discrepancies between gateways and backends.

### What Is Double Encoding?

```text
Original value:   a b
Form-encode:      a+b
Encode again:     a%2Bb
```

After one decode pass, `a%2Bb` yields `a+b`, **different** from the original `a b`. With percent-encoding:

```text
Encoded byte value:     %20
Encode % sign again:    %2520
```

One layer decodes `%2520` to `%20`; if another layer decodes again, it becomes a space. When proxies, routers, and applications **decode different numbers of times**, routing bugs, filter bypasses, or path traversal can occur.

**Do not loop decoding until “no `%` remains.”** Every layer must have a clear contract defining whether data is **raw, encoded, or decoded**, and perform the transformation exactly once at its designated boundary.

## 7. Compression: `Content-Encoding` Reduces Bytes Without Changing Media Type

Suppose a server returns JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"message":"Cà phê & trà"}
```

If the server chooses gzip compression, the response can be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip

[gzip bytes, not directly printable JSON text]
```

In both cases, **the content type remains JSON**. `Content-Encoding: gzip` indicates the representation was compressed with gzip; the client must decode the content coding (or rely on the HTTP library doing so) before parsing JSON.

`Content-Encoding` differs from `Content-Type`:

| Header | Example | Question answered |
|---|---|---|
| `Content-Type` | `application/json` | After handling content coding, what format is the content? |
| `Content-Encoding` | `gzip` | How was the representation content-coded? |
| `Content-Language` | `vi` | Which natural language does the content use? |
| `Content-Length` | `357` | What byte length is reported per HTTP rules? |
| `Transfer-Encoding` (HTTP/1.1) | `chunked` | How the message is transported/framed, not a data format |

Common content codings include `gzip`, `br` (Brotli), and `zstd` when supported by both sides. **Not every server or client supports every algorithm.** When no content coding is applied, representations are sent without `Content-Encoding`; `identity` indicates no additional content coding in negotiation.

### `application/gzip` Is Not the Same as `Content-Encoding: gzip`

Two scenarios:

```http
Content-Type: application/gzip
```

This can be a **gzip archive file** that the user wants to download and keep as-is.

```http
Content-Type: application/json
Content-Encoding: gzip
```

This is a **compressed JSON representation** for transfer. The client gunzips and then parses JSON; saving the raw gzip bytes straight to `output.json` without decoding content coding yields a file that is not directly readable JSON text.

Do not rely on a `.gz` filename extension to infer what a header means. **Media type and content coding are two separate metadata axes.**

## 8. Client Compression Negotiation with `Accept-Encoding`

A request can state which compressed codings the client accepts in responses:

```http
GET /api/products HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Encoding: gzip, br
```

The server can pick a suitable coding:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[gzip bytes of JSON document]
```

`Accept-Encoding` in the **request** indicates which content codings the client accepts for the **response**. `Content-Encoding` in the **response** states which coding was **actually applied**. Never assume the server definitely used gzip simply because the client accepted gzip.

Quality values can express preference:

```http
Accept-Encoding: br;q=1.0, gzip;q=0.8, identity;q=0.5
```

`q` ranges from `0` to `1`; `q=0` means the coding is unacceptable under negotiation rules. The server also weighs its capabilities and compression policy. If no representation with an acceptable coding exists, the server can return `406 Not Acceptable`; in practice, inspect all headers and `identity` policies in such cases.

### Request Bodies Can Also Use `Content-Encoding`

Example of a client sending **gzip-compressed JSON**:

```http
POST /api/import HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: gzip
Accept: application/json

[gzip bytes of JSON]
```

The server processes this properly only if the endpoint and its HTTP layer support `gzip` content coding for requests. If unsupported, the server may reject with `415 Unsupported Media Type` per HTTP semantics.

Distinguish carefully: `Accept-Encoding` does not compress the **request body** into gzip. **The sender must actually compress the bytes first**, and then declare `Content-Encoding: gzip`.

## 9. `Content-Length`, gzip, and HTTP Framing

When a response is compressed:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 124

[124 bytes of gzipped representation]
```

`Content-Length: 124` in the example describes **the 124 bytes of content-coded data**, not the JSON length after decompression. Nor is it the total bytes of network frames, TLS records, or HTTP headers.

Each layer has a distinct job:

| Layer | Responsibility |
|---|---|
| JSON/HTML/XML | Data syntax and meaning |
| UTF-8 | Convert characters to bytes |
| gzip/br/zstd | Compress representation bytes |
| HTTP/1.1 chunked or HTTP/2/3 framing | Organize bytes over the protocol |
| TLS/HTTPS | Protect communication over the established channel |

In HTTP/1.1, you may see:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Transfer-Encoding: chunked

4
null
0

```

This shows one chunk carrying the four JSON bytes `null`, followed by the terminating `0` chunk. On the wire, HTTP/1.1 requires CRLF per syntax; the layout above is for readability.

**`chunked` is not a compression algorithm**: it is solely a transfer coding/framing mechanism in HTTP/1.1. HTTP/2 and HTTP/3 use their own frames and do not use HTTP/1.1 `Transfer-Encoding: chunked`.

If a body consists of `gzip` bytes, decompress **after the HTTP layer handles framing**. Clients must never treat each chunk or DATA frame as an independently parseable JSON snippet: transport boundaries can split right through a UTF-8 character or JSON token.

## 10. Encryption: HTTPS/TLS Solves a Different Problem

**HTTPS** is HTTP protected by **TLS** over an appropriate connection. When TLS is established and the server certificate is properly verified, it provides:

- **Confidentiality:** observers lacking the appropriate keys cannot read protected application content on the channel.
- **Integrity:** detects tampering with transmitted content using TLS authentication mechanisms.
- **Endpoint authentication:** the client verifies the server's identity via certificate/hostname; mTLS can provide certificate-based client authentication when configured.

Example request:

```http
GET /api/payments?invoice=INV-42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

When using `https://api.example.test/...`, the HTTP exchange is protected over the TLS channel between the respective TLS endpoints. **There is no `Content-Encoding: tls` header**: TLS is not a content coding of an HTTP representation.

### What HTTPS Protects and What It Does Not

- HTTPS protects **HTTP paths, queries, headers, and bodies** while in transit on the TLS channel, yet that data can still be visible at **both endpoints**, such as the browser/server, a reverse proxy terminating TLS, and logging systems.
- Connection **IP addresses** remain observable. Certain TLS/DNS setup metadata may also be visible depending on connection mechanisms and deployed protections; never equate HTTPS with complete traffic anonymity.
- If TLS terminates at a reverse proxy, the hop **from proxy to backend** must be separately secured/controlled; external HTTPS does not automatically protect internal hops.
- If users share URLs, queries can appear in browser history, logs, analytics, and downstream systems. **URL encoding does not hide query data**, and HTTPS does not strip queries from endpoint logs.
- TLS does not encrypt files **at rest** on disk or data in databases. Design storage encryption, key management, and access controls separately when needed.
- HTTPS does not prove **business content is valid**: JSON may still violate schemas, permissions may be missing, or a server may be compromised.

**Never disable TLS certificate validation just to “make an HTTP request work.”** Skipping certificate/hostname verification destroys assurance that the client is talking to the right server and opens the door to man-in-the-middle attacks.

## 11. Base64, Hashes, and Digital Signatures Are None of the Above

The four main mechanisms are already easy to confuse; several other techniques common in APIs and logs must also be kept distinct.

| Technique | Purpose | Recovers original data? | Secures content by itself? |
|---|---|---|---|
| UTF-8 | Unicode characters → bytes | Yes, when bytes are valid | No |
| Percent/form encoding | Represent bytes/chars inside URL/form components | Yes, per parser rules | No |
| gzip | Compress bytes | Yes, if stream is valid | No |
| Base64 | Represent bytes as ASCII characters | Yes | **No** |
| Hex encoding | Represent bytes as hex digits | Yes | **No** |
| Cryptographic hash (SHA-256...) | One-way fingerprint | Cannot invert directly | Does not provide confidentiality; context required |
| MAC/digital signature | Verify integrity and origin via key/algorithm | Not a decryption operation | Does not hide plaintext |
| Symmetric encryption (AEAD...) | Protect confidentiality with key and authenticated integrity | Yes, with valid key and authenticated data | Yes, if designed properly |
| TLS in HTTPS | Protect HTTP communication channel | Valid recipient decrypts TLS | Yes, on the protected TLS channel |

### Base64 Is Merely Binary-to-Text Encoding

Example:

```text
Original text: Hi
UTF-8 hex:     48 69
Base64:        SGk=
```

Anyone who knows the Base64 algorithm can decode `SGk=` back to the two bytes `48 69` and recover `Hi`. **No password or secret key is needed.** Never transmit sensitive information in Base64 and treat it as encrypted.

Some APIs embed small files inside JSON using Base64:

```json
{"fileBase64":"SGk="}
```

This creates a text representation of bytes, **not compression**; standard Base64 expands size by roughly one-third before other overhead. For large files, streaming bytes or multipart per contract is usually preferable.

### Hashes Are Not Encryption

Cryptographic hashes verify received bytes against a **trusted hash value**. Yet hashing does not keep data confidential, nor does it prove who created a message without a hash-source authentication mechanism. For passwords, use **dedicated password hashing with salts and appropriate cost parameters**, not raw fast hashes like plain SHA-256.

When application-layer encryption is required beyond TLS termination, design key management, nonces, integrity authentication, and data lifecycles carefully. Use vetted **authenticated encryption libraries** configured properly; never invent custom ciphers or mistake encoding for encryption.

## 12. Putting It All Together: URL-Encode, UTF-8 JSON, gzip, and HTTPS

Suppose a client wants to search for `Cà phê` and send a JSON body describing filters.

First, build the query using UTF-8 form encoding:

```text
Original keyword: Cà phê
Encoded query:    q=C%C3%A0+ph%C3%AA
```

Next, create the JSON representation:

```json
{"filter":{"inStock":true},"note":"Cà phê & trà"}
```

The JSON string must be encoded into UTF-8 bytes before compression; if the request uses gzip, the body is the gzip bytes of that JSON.

A readable HTTP/1.1 depiction:

```http
POST /search?q=C%C3%A0+ph%C3%AA HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: gzip
Accept: application/json
Accept-Encoding: gzip

[body is gzip bytes of UTF-8 JSON, not the bracketed text]
```

The client sends the request to `https://api.example.test/search?...` over an HTTPS connection. TLS protects the HTTP stream at the transport layer, **without appearing as `Content-Encoding`**.

On the server side:

1. Receive and verify the HTTP/TLS message at the appropriate connection layer.
2. Parse path `/search` and query `q=...` per application semantics (e.g., form-style query).
3. Receive the HTTP body and handle framing; enforce byte limits.
4. Check `Content-Encoding: gzip`: if supported, **decompress with bounds**.
5. Check `Content-Type: application/json`: decode UTF-8 and parse JSON.
6. Validate schema, check permissions and business rules; never assume data is valid merely because TLS succeeded.
7. Return the status and matching representation, such as gzipped JSON if response negotiation allows.

If the server returns a compressed response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[gzip bytes of response JSON]
```

To read the body, the client must handle content coding first and then parse JSON. The HTTP library may **auto-decompress** depending on configuration; do not manually gunzip a second time if the library already supplies decompressed JSON bytes.

### What Happens If a Step Is Skipped?

| Skipped/wrong step | Symptom |
|---|---|
| Wrong URL-encoding of `&` in query value | Server misreads it as a new parameter |
| Using Latin-1 to decode UTF-8 bytes | Vietnamese characters break |
| Omitting `Content-Encoding: gzip` when sending gzip bytes | JSON parser reads gzip bytes and reports syntax error |
| Setting `Content-Encoding: gzip` while sending plain JSON | Decompressor reports invalid gzip stream |
| Setting only `Accept-Encoding: gzip` and assuming response is compressed | Misreads actual body if server did not compress |
| Using HTTP instead of HTTPS | No TLS protection for HTTP on the wire |
| Only Base64-encoding sensitive data | Anyone reading Base64 bytes decodes the data |

## 13. Compression and Caching: Role of `Vary: Accept-Encoding`

A server can return **the same resource** uncompressed or gzipped depending on `Accept-Encoding`.

Request A:

```http
GET /catalog HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Encoding: gzip
```

Response A:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: public, max-age=60

[gzipped JSON]
```

Client B, lacking gzip support, may request an identity response. If a shared cache ignores `Vary: Accept-Encoding`, it risks serving gzip bytes to a receiver that cannot decode that coding.

**`Vary: Accept-Encoding`** tells caches that representation selection depends on the `Accept-Encoding` request header. When a server also switches between JSON and HTML via `Accept`, `Vary: Accept` or a combined list of relevant headers may be required.

### `ETag` and Compressed Variants

`ETag` is a representation validator. Note that **strong validators** must respect byte differences between representations; gzipped and uncompressed variants normally cannot share the same **strong ETag** once their representation bytes differ. Servers and caches must manage validators per HTTP rules, rather than hashing the uncompressed JSON and assuming it serves as a valid strong ETag for all compressed variants.

If a client sends `If-None-Match` and receives `304 Not Modified`, the response **has no body** to decompress or parse. The client/cache reuses the stored representation when HTTP caching conditions are satisfied.

### `Content-Length` Is Not the Decompressed JSON Size

A server using gzip may report a 200-byte body even though the decompressed JSON is 1,000 bytes. When `Content-Encoding` is present, `Content-Length` reports the length of the **content-coded** content when that header applies; clients must distinguish wire size, decompressed size, and Unicode string length.

## 14. Redirects and URLs: HTTPS Does Not Fix Encoding Bugs

Suppose a client calls:

```http
GET /download?name=C%C3%A0+ph%C3%AA HTTP/1.1
Host: files.example.test
```

The server returns a redirect:

```http
HTTP/1.1 302 Found
Location: /files/C%C3%A0%20ph%C3%AA.pdf
```

The two URLs use different encodings because one uses a **form-style query** and the other uses a **path segment**. The client must process `Location` with a semantically sound URL parser; do not form-decode the entire `Location`, and do not decode `%2F` into `/` before routing if doing so alters path segments.

Redirects do not guarantee request safety. Moving from `https://...` to `http://...` leaves the new channel without the original TLS protection; clients should enforce policies **against automatic security downgrades** for sensitive data. Check `301`/`302`/`303`/`307`/`308` statuses and method/body redirect rules, particularly for POST requests or uploads.

### URL Encoding Is Not Validation or HTML Escaping

A properly percent-encoded query value can still hold **dangerous data** once decoded by the server. For instance, encoding quotes or `<` does not prevent SQL injection or XSS if the program continues using the decoded value unsafely.

Use dedicated defenses in the right contexts:

- **Parameterized queries** for SQL access.
- **Context-aware output encoding** (HTML/JavaScript) when rendering untrusted content.
- **Path normalization and access checks** for file paths.
- **Validation** of ranges, types, and size limits.

Never treat percent-encoding as a general “security filter” for inputs.

## 15. Practicing with `curl`

The `example.test` hosts here are illustrative addresses; replace them with a real API you control when running commands. Commands use Bash quoting; adjust quoting in PowerShell.

### A. URL-Encoding Queries Properly

```bash
curl -i -G 'https://api.example.test/search' \
  --data-urlencode 'q=Cà phê & trà'
```

`-G` places form data into the URL query of a GET request. `--data-urlencode` encodes the value per curl syntax; input must use **UTF-8 bytes** if the server expects UTF-8.

The generated query can contain:

```text
q=C%C3%A0+ph%C3%AA+%26+tr%C3%A0
```

Do not manually replace spaces with `%20` before passing to `--data-urlencode`, as that can cause double encoding.

### B. Requesting Compressed Responses and Letting curl Decompress

```bash
curl -i --compressed \
  -H 'Accept: application/json' \
  'https://api.example.test/products'
```

`--compressed` requests responses using codings curl supports and **automatically decompresses the response**. Therefore, the body displayed by the command is typically **the decompressed content**, not raw gzip bytes.

Manually sending only:

```bash
curl -i \
  -H 'Accept-Encoding: gzip' \
  'https://api.example.test/products'
```

does not guarantee curl will auto-decompress as `--compressed` does; it risks dumping binary gzip bytes to the terminal. When debugging compressed responses, save bytes to a file and inspect safely if raw bytes are needed.

### C. Sending Gzip-Compressed JSON

On operating systems with the `gzip` command, assuming you have a valid UTF-8 file `body.json`:

```bash
gzip -c body.json > body.json.gz

curl -i 'https://api.example.test/import' \
  -H 'Content-Type: application/json' \
  -H 'Content-Encoding: gzip' \
  -H 'Accept: application/json' \
  --data-binary @body.json.gz
```

`--data-binary @body.json.gz` sends **the pre-existing gzip bytes**; curl does not compress content just because `Content-Encoding: gzip` is set. The server must support gzip request bodies; otherwise it may return `415 Unsupported Media Type`.

### D. Comparing `HEAD` and `GET`

```bash
curl -I 'https://api.example.test/products'

curl -i --compressed 'https://api.example.test/products'
```

`-I` sends HEAD and reads headers only; a HEAD response has no body. Headers such as `Content-Type` or `Content-Length` on HEAD may describe the corresponding GET response. Never try to `JSON.parse` a HEAD body.

### E. Inspecting TLS

```bash
curl --verbose 'https://api.example.test/products'
```

In live environments, verbose output helps observe the TLS handshake and response headers. **Never add `--insecure` to bypass certificate verification** in normal workflows. Do not share traces containing cookies, tokens, or private data.

## 16. Java: UTF-8, Form Encoding, and gzip in One Example

The Java 11+ example below builds a gzip-compressed JSON POST request while also constructing a URL query using form-style encoding. The endpoint is illustrative; the snippet shows how to construct the request **without executing a network call to a nonexistent host**.

```java
import java.io.ByteArrayOutputStream;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.util.zip.GZIPOutputStream;

public class EncodingLayersExample {
    public static void main(String[] args) throws Exception {
        String keyword = "Cà phê";
        String encodedQuery = URLEncoder.encode(
            keyword, StandardCharsets.UTF_8
        );

        String json = "{\"note\":\"Cà phê & trà\"}";
        byte[] utf8 = json.getBytes(StandardCharsets.UTF_8);

        ByteArrayOutputStream compressed = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip = new GZIPOutputStream(compressed)) {
            gzip.write(utf8);
        }

        byte[] gzipBytes = compressed.toByteArray();
        URI uri = URI.create(
            "https://api.example.test/search?q=" + encodedQuery
        );

        HttpRequest request = HttpRequest.newBuilder()
            .uri(uri)
            .header("Content-Type", "application/json")
            .header("Content-Encoding", "gzip")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofByteArray(gzipBytes))
            .build();

        System.out.println(uri);
        // https://api.example.test/search?q=C%C3%A0+ph%C3%AA

        System.out.println("JSON UTF-8 bytes: " + utf8.length);
        System.out.println("gzip bytes: " + gzipBytes.length);
        System.out.println("Request coding: " +
            request.headers().firstValue("Content-Encoding").orElse(""));
    }
}
```

Four verifiable points:

1. `URLEncoder.encode` is used only on **the query parameter value** (`keyword`), not the whole URL.
2. `json.getBytes(UTF_8)` turns the JSON string into **UTF-8 bytes**.
3. `GZIPOutputStream` compresses those bytes; **gzip bytes are not JSON text**.
4. `Content-Type: application/json` and `Content-Encoding: gzip` describe two different data layers. `https://` in the URI means that if an HTTP client executes the request properly over HTTPS, the HTTP channel will be protected by TLS.

**Do not expect gzip to always be smaller** for very short bodies: gzip overhead can make compressed bytes larger than the original bytes. Whether compression pays off depends on size, content type, and CPU cost.

### Receiver Must Decode Layer by Layer

Given a byte array that genuinely holds gzipped JSON, an application can read it via `GZIPInputStream`:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

public class DecompressExample {
    public static void main(String[] args) throws Exception {
        byte[] gzipBytes = buildGzipSample();

        try (GZIPInputStream input = new GZIPInputStream(
                new ByteArrayInputStream(gzipBytes))) {
            ByteArrayOutputStream jsonBytes = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            int count;

            while ((count = input.read(buffer)) != -1) {
                jsonBytes.write(buffer, 0, count);
                if (jsonBytes.size() > 1_048_576) {
                    throw new IllegalStateException(
                        "Decompressed JSON is too large"
                    );
                }
            }

            String json = jsonBytes.toString(
                StandardCharsets.UTF_8.name()
            );
            System.out.println(json);
        }
    }

    // Builds a self-contained gzip sample; real apps get bytes from HTTP layer.
    static byte[] buildGzipSample() throws Exception {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip = new GZIPOutputStream(output)) {
            gzip.write("{\"ok\":true}".getBytes(StandardCharsets.UTF_8));
        }
        return output.toByteArray();
    }
}
```

This example creates gzip bytes from fixed JSON so it runs standalone and demonstrates decompression. When handling real requests/responses, the HTTP layer may **have already decoded content coding** or not; check library docs/configuration before decoding a second time. Also limit **input compressed bytes, decompressed bytes, time, and CPU** to guard against amplified compression loads.

With real JSON, after obtaining decompressed and properly decoded bytes, use a JSON parser to instantiate DTOs; do not extract JSON fields with `String.split` or regex.

## 17. Diagnostics: Pinpointing the Broken Layer

| Symptom | Potentially broken layer | How to verify |
|---|---|---|
| `CÃ  phÃª` instead of `Cà phê` | Character encoding/decoding | Check UTF-8 bytes and charset/media-type rules |
| Server receives `a b` instead of `a+b` | Form URL decoding | Literal `+` must be encoded as `%2B` |
| Query `a%2520b` appears | Double percent-encoding | Find the layer encoding `%` into `%25` |
| URL routing breaks after decoding `%2F` | Path percent-decoding/normalization | Inspect URL handling in proxy and router |
| JSON parser reports invalid bytes at start of body | May be parsing gzip as JSON | Check `Content-Encoding` and actual bytes |
| Gzip decoder reports invalid header | May have declared gzip while sending uncompressed body | Compare headers with actual bytes |
| Response has small `Content-Length` yet expands huge | Compression amplification | Enforce decompressed byte limits |
| Client cannot decode `br` response | Unsupported content coding | Check `Accept-Encoding` and `Content-Encoding` |
| `415 Unsupported Media Type` | Request media type/content coding unsupported | Read request `Content-Type`/`Content-Encoding` |
| `406 Not Acceptable` | Response negotiation failed client preferences | Read `Accept`/`Accept-Encoding` and server policy |
| TLS handshake/certificate failed | TLS/hostname/certificate | Check HTTPS URL, expiration/trust chain/hostname without skipping verification |
| `200 OK` yet client gets HTML instead of JSON | Proxy/login page/redirect | Check final URL, status, `Content-Type`, and body |
| `304 Not Modified` has empty body | Cache validation | Reuse valid cached representation; do not parse `304` |
| File bytes corrupted after read/write | Confused binary with character encoding | Use byte streams; do not convert through `String` |

### Multi-Layer Failure Cases

An API returns `502 Bad Gateway` with a `text/html` body, while the client expects `application/json` and throws `SyntaxError`. The parser error is only a **symptom**; the root cause may be upstream disconnecting. Never try to fix it by URL-encoding the body, enabling gzip, or changing the charset.

Similarly, when HTTPS succeeds yet the client receives schema-invalid JSON, TLS only proves the channel was secured under connection assumptions; **it does not validate business data**. Inspect the representation and API contract.

## 18. Security: Using the Right Mechanism Within Its Limits

### URL Encoding Does Not Hide Data

`https://example.test/reset?token=...` may be protected in transit by HTTPS, yet **the token can still appear in browser history, logs, or URL-accessing systems**. Percent-encoding the token does not change that risk. Avoid placing secrets in URLs when a more suitable mechanism can be designed.

### Compression Can Introduce Context-Dependent Risks

Compression does not encrypt data. Beyond **decompression bombs**, systems that compress **secrets** alongside attacker-controllable input and expose output length can face **compression side-channel** attacks under certain threat models (such as techniques related to CRIME/BREACH).

This **does not mean every gzip response is dangerous**; rather, evaluate cases where secrets are compressed together with externally controlled input, whether attackers can observe sizes, and appropriate mitigations. Never jump to “HTTPS makes compressing anything safe” or “enabling gzip is encryption.”

### Encrypting Data Properly

If the security goal is **preventing eavesdropping in transit**, use HTTPS/TLS with valid certificate verification. If the goal is **ensuring only the final recipient can decrypt even across proxies or storage**, application-layer encryption may be required, complete with key management, access policies, nonces, and library-supported authenticated encryption.

Never write custom “encryption” using XOR, Base64, or percent-encoding. No matter how cleverly data is encoded, anyone can decode it without a key.

### TLS Does Not Replace Authentication and Authorization

TLS guarantees properties of the **connection channel**; it does not decide which accounts a user can view or which transactions they may run. APIs still require authentication, authorization, validation, abuse prevention, and controlled logging.

## 19. Self-Check Exercises

**Question 1.** The string `Cà phê` in JSON is UTF-8 encoded and sent over HTTP. Does UTF-8 make the content confidential?

**Answer:** No. UTF-8 is a character encoding that turns Unicode into bytes. Any receiver knowing UTF-8 can decode it back; transport confidentiality requires HTTPS/TLS.

**Question 2.** In form query `q=a+b`, how does an `application/x-www-form-urlencoded` parser interpret it?

**Answer:** `q` has the value `a b`. To pass a literal plus sign, use `q=a%2Bb`.

**Question 3.** Should you call `URLEncoder` on the entire string `https://api.example.test/a/b?q=x`?

**Answer:** No. `URLEncoder` is for form names/values, not full URLs. Build each URL component with semantically proper encoding.

**Question 4.** A response declares `Content-Type: application/json` and `Content-Encoding: gzip`. Should the JSON parser read the gzip bytes directly?

**Answer:** No. Decompress gzip first (if the HTTP library has not already done so), then decode and parse JSON. `Content-Type` stays JSON because it describes the representation format.

**Question 5.** Is `Content-Type: application/gzip` synonymous with `Content-Encoding: gzip`?

**Answer:** No. The former can designate a gzip file as the application content; the latter indicates a content coding applied to a representation, such as compressed JSON.

**Question 6.** A server returns gzip to requests that accept gzip. Why consider `Vary: Accept-Encoding`?

**Answer:** So caches distinguish response variants selected via the `Accept-Encoding` header, avoiding serving gzip bodies to clients that do not support it.

**Question 7.** Does HTTP/1.1 `Transfer-Encoding: chunked` mean the body is compressed?

**Answer:** No. Chunked is an HTTP/1.1 transfer coding/framing mechanism. Compression is expressed separately via content codings like gzip.

**Question 8.** Is sending a password in Base64 over plain HTTP without TLS safe?

**Answer:** No. Base64 decodes without any key; use HTTPS and a properly designed authentication mechanism.

**Question 9.** A response has `Content-Length: 150` and `Content-Encoding: gzip`. Must the decompressed JSON be 150 bytes long?

**Answer:** No. `Content-Length` in this example measures the gzipped content bytes; the decompressed JSON can be longer or shorter.

**Question 10.** If HTTPS is used, do you still need to validate JSON and user permissions?

**Answer:** Yes. TLS protects the channel; it does not prove a payload matches the schema, the sender has permission to modify data, or an uploaded file is safe.

**Question 11.** An API sends a gzip request, but the server does not support that coding. Which status is typically appropriate?

**Answer:** `415 Unsupported Media Type` can apply when the request's content coding is unsupported. Check the contract and server error details.

**Question 12.** A request sends `Accept: application/json`, yet the final response after redirect is `text/html`. Is the bug in UTF-8 or URL encoding?

**Answer:** There is insufficient evidence for either. Check the redirect chain, authentication, final URL, status, and `Content-Type` first; the JSON parser may simply be running on an HTML page.

## Key Takeaways

- **Character encoding** (UTF-8) turns characters into bytes; **URL encoding** represents bytes inside URL/form components; **compression** reduces bytes; **encryption** protects confidentiality/integrity per security model.
- The `+` sign means space only under **form URL encoding rules**; paths and JSON bodies do not automatically share that interpretation. Encode and decode **the right component, exactly once**.
- **`Content-Type` describes media type**, **`Content-Encoding` describes content coding**, **`Accept-Encoding` states accepted response codings**, while **HTTPS TLS sits at the connection layer**, not as an HTTP content coding.
- **`Content-Length` measures bytes**, not characters or decompressed data size. `Transfer-Encoding: chunked` is not compression and applies only to HTTP/1.1 framing.
- Caching and redirects must preserve variants and URL semantics. On errors, check **status, URL, headers, actual bytes, and parser** before choosing a fix.
- URL encoding, Base64, hashing, compression, and TLS each have distinct roles; **never substitute one technique for another**.

### References

- [RFC 9110 — HTTP Semantics: Content-Type, Content-Encoding, Accept-Encoding, and status](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9112 — HTTP/1.1: message framing and chunked transfer coding](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 3986 — URI Generic Syntax: percent-encoding](https://www.rfc-editor.org/rfc/rfc3986.html)
- [WHATWG URL Standard — application/x-www-form-urlencoded](https://url.spec.whatwg.org/#application/x-www-form-urlencoded)
- [WHATWG Encoding Standard](https://encoding.spec.whatwg.org/)
- [RFC 8259 — JSON Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html)
- [RFC 1952 — GZIP File Format Specification](https://www.rfc-editor.org/rfc/rfc1952.html)
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [MDN — Content-Encoding](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Encoding)
- [MDN — Accept-Encoding](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Accept-Encoding)
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html)
- [Java SE 17 — URLEncoder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLEncoder.html)
- [Java SE 17 — GZIPOutputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/zip/GZIPOutputStream.html)
