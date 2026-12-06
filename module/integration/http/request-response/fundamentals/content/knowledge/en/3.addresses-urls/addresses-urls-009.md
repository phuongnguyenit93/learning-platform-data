# Unicode in URLs and Avoiding Double Encoding

A user searches for the phrase **cà phê & C#**. If the client concatenates this string directly into a URL:

~~~text
https://api.example.com/search?q=cà phê & C#
~~~

the address looks readable, yet is not properly represented in ASCII URI syntax: Unicode characters and spaces need handling; **&** can be treated by a query parser as a parameter delimiter, while **#** opens a fragment. The server may receive a truncated keyword. Conversely, if the client **double-encodes**, the server may receive literal text containing **%C3%A0** instead of the letter **à**.

This lesson belongs to the **Addresses and URLs** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module, connecting directly to the HTTP request-response journey, routing, headers, caching, redirects, and client-server communication errors. The focus is on understanding **Unicode, UTF-8, percent-encoding, Unicode normalization, and the rule of exactly one encoding layer per URL component**.

After this lesson, you will be able to:

- Describe the pipeline **Unicode characters → UTF-8 bytes → percent-encoding**.
- Distinguish Unicode text, **IRI**, URI, and serialized URLs in HTTP requests.
- Understand why **NFC/NFD Unicode normalization** differs from percent-encoding.
- Separate **internationalized hostname handling (IDNA)** from Unicode in path/query.
- Detect double-encoding, double-decoding, and recognize intentional nested URI encoding.
- Use Java **URI**, **URLEncoder**, **URLDecoder**, **Normalizer**, and **IDN** at the right layer.
- Diagnose Unicode URL bugs affecting routing, redirects, caches, signatures, and HTTP responses.

## 1. How is Unicode represented in URLs?

Modern browsers may allow users to enter and see addresses containing internationalized characters:

~~~text
https://example.com/tìm-kiếm?q=cà phê
~~~

However, the string shown in the address bar, the URL object in memory, the raw HTTP request target, and the decoded value on the backend **do not necessarily match character-for-character**.

| Concept | Role |
|---|---|
| **Unicode** | Character and code point system for representing multilingual text |
| **UTF-8** | Encoding of Unicode characters into byte sequences |
| **Percent-encoding** | Writing bytes needing escaping as **%HH**, where HH is two hexadecimal digits |
| **IRI** | Internationalized Resource Identifier, allowing broad Unicode character representation |
| **URI** | Identifier syntax per RFC 3986, based on valid ASCII characters |
| **Browser URL** | Parsed/serialized per web rules; may display Unicode while sending encoded forms |

Example:

~~~text
User data:                    cà phê
Encoded UTF-8 bytes:          c%C3%A0%20ph%C3%AA
Raw query of an HTTP URI:     q=c%C3%A0%20ph%C3%AA
Full URL:                     https://example.com/search?q=c%C3%A0%20ph%C3%AA
~~~

If an API uses **application/x-www-form-urlencoded**, spaces can also be serialized as **+**:

~~~text
q=c%C3%A0+ph%C3%AA
~~~

However, **+ is not by default a space** in every URI; that is a convention of one form encoding.

## 2. From Unicode to UTF-8 bytes and percent escapes

Percent-encoding operates at the **byte** level, not at the Unicode code point level. Take **cà phê**, assuming **à** and **ê** are represented as precomposed characters:

| Character | UTF-8 bytes (hex) | Representation in URI |
|---|---|---|
| **c** | 63 | c |
| **à** | C3 A0 | **%C3%A0** |
| Space | 20 | **%20** |
| **p** | 70 | p |
| **h** | 68 | h |
| **ê** | C3 AA | **%C3%AA** |

ASCII letters like c, p, h belong to the **unreserved** group, so they can remain as-is. Each byte needing percent-encoding is written as one **%HH** escape. Thus **à** uses **%C3%A0**, rather than a four-digit escape.

~~~text
Unicode            UTF-8 bytes           URI representation
à                  C3 A0                 %C3%A0
ê                  C3 AA                 %C3%AA
~~~

Some characters from other scripts:

| Text | UTF-8 bytes | Percent-encoded |
|---|---|---|
| **é** (U+00E9) | C3 A9 | **%C3%A9** |
| **你** (U+4F60) | E4 BD A0 | **%E4%BD%A0** |
| **好** (U+597D) | E5 A5 BD | **%E5%A5%BD** |
| **😀** (U+1F600) | F0 9F 98 80 | **%F0%9F%98%80** |

If the keyword is **你好**, an appropriate raw query is:

~~~text
q=%E4%BD%A0%E5%A5%BD
~~~

**Do not encode Unicode code points like %XXXX**. Percent-encoding syntax represents **bytes** as **%HH**; Unicode must first be converted to bytes using the agreed charset, usually UTF-8 in modern HTTP APIs.

### The % sign introduces an escape

~~~text
%20  -> byte 0x20, space
%23  -> byte 0x23, #
%26  -> byte 0x26, &
%2F  -> byte 0x2F, /
%25  -> byte 0x25, %
~~~

**%2f** and **%2F** represent the same byte. Uppercase hex helps consistency, though lowercase is also valid. Forms like **%ZZ**, **%G1**, **%2**, or a lone **%** do not form valid percent escapes.

If the data to pass is **50%**, the raw query value should use **50%25**. This is representation, **not** security encryption.

## 3. Encode characters according to the exact URL component

Common URI syntax:

~~~text
scheme://authority/path?query#fragment
~~~

**Unreserved** group per RFC 3986:

~~~text
A-Z  a-z  0-9  -  .  _  ~
~~~

**Reserved** group includes:

~~~text
gen-delims: : / ? # [ ] @
sub-delims: ! $ & ' ( ) * + , ; =
~~~

**Reserved does not mean it must be encoded everywhere.** **/** separates path segments yet can appear in a query under general URI syntax. **?** opens the query when in delimiter position yet can also appear inside an already-started query. Raw **#** opens a fragment.

| Data to pass | Inside a path segment | Inside a key=value query value | Watch out for |
|---|---|---|---|
| Space | **%20** | **%20** or **+** in form encoding | Do not leave raw spaces in standard URIs |
| **#** | **%23** | **%23** | Raw **#** opens fragment |
| **&** | Can appear in path | Typically **%26** | Many parsers split pairs on **&** |
| **=** | Can appear in path | Typically **%3D** if literal data | Many parsers split key/value on **=** |
| **/** | **%2F** when wanting one segment and server supports it | May keep or encode per API contract | Raw slash splits path segments |
| **+** | Can appear in path | **%2B** if form decoder needs literal plus | **+** often becomes space when form-decoded |
| **%** | **%25** | **%25** | Avoid confusion with percent-escape introducer |

Examples:

~~~text
/search?q=C#        -> Query q=C, # starts an empty fragment
/search?q=C%23      -> Query value contains "C#"

/search?q=a&b       -> May be parsed as two parameters
/search?q=a%26b     -> Query value "a&b" under appropriate convention
~~~

**Parsing URI boundaries** must happen before decoding data. Do not decode **%23** to **#** and then find the fragment by splitting the decoded string.

### Queries are not required to have key=value form

RFC 3986 specifies URI syntax; a query can be a string that does not follow key=value conventions. Using **&** to separate pairs and **=** to separate key/value is a choice of many APIs and frameworks.

~~~text
/search?debug
/search?q=
/search?tag=java&tag=http
~~~

Format, duplicate parameter semantics, and empty values are decided by the API contract, not percent-encoding.

## 4. IRI, URI, and internationalized URLs

A readable address might be displayed as:

~~~text
https://example.com/bài-viết/cà-phê
~~~

The ASCII percent-encoded form of the path could be:

~~~text
https://example.com/b%C3%A0i-vi%E1%BA%BFt/c%C3%A0-ph%C3%AA
~~~

The **/** characters separating path segments remain intact; Unicode data in each segment is converted to UTF-8 and percent-encoded.

RFC 3987 describes **IRI** and how to map IRIs to URIs. Browsers generally follow the **WHATWG URL Standard** for web parsing and serialization rules. A general Java URI parser and a browser may differ on edge cases such as IDN hostnames, spaces, invalid characters, or raw percent escapes.

### Unicode in hostname differs from Unicode in path

~~~text
https://bücher.example/catalog
        ^^^^^^^^^^^^^^ internationalized hostname

https://example.com/sách
                    ^^^^ Unicode data in path
~~~

Internationalized hostnames generally require **IDNA/Punycode** to obtain ASCII labels for DNS. Unicode in path/query is converted to UTF-8 bytes and percent-encoded. Using **URLEncoder** on an entire URI or hostname does not solve either task correctly.

## 5. Unicode normalization: looks identical yet differs in bytes

Unicode allows certain visually identical strings to consist of different code points. Take the letter **é**:

~~~text
Precomposed form:  U+00E9              "é"
Combining form:    U+0065 + U+0301     "e" + combining acute accent
~~~

| Unicode form | UTF-8 bytes | Percent-encoding |
|---|---|---|
| Precomposed **é** | C3 A9 | **%C3%A9** |
| **e** + combining acute accent | 65 CC 81 | **e%CC%81** |

Both render like **é**, yet if an application compares raw bytes to look up resources, compute signatures, or generate cache keys, results can differ.

**NFC** and **NFD** are **Unicode normalization** forms:

- **NFC:** normalization by canonical composition as defined by Unicode.
- **NFD:** normalization by canonical decomposition as defined by Unicode.

Unicode normalization **is not percent-encoding**. An intentional pipeline when a system stores text identifiers might be:

~~~text
Unicode text -> (If contract requires) normalize NFC
             -> UTF-8 bytes
             -> Percent-encode for the right URI component
~~~

Do not blindly apply NFC to every target URI before verifying signatures: a system may intentionally distinguish representations or require its own canonicalization rules.

### Java illustrating NFC/NFD

~~~java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;

public class UnicodeNormalizationDemo {
    public static void main(String[] args) {
        String composed = "café";
        String decomposed = "cafe" + "\u0301";

        System.out.println(composed.equals(decomposed));
        // false

        String nfc = Normalizer.normalize(
            decomposed, Normalizer.Form.NFC
        );
        System.out.println(composed.equals(nfc));
        // true

        System.out.println(
            URLEncoder.encode(composed, StandardCharsets.UTF_8)
        );
        // caf%C3%A9

        System.out.println(
            URLEncoder.encode(decomposed, StandardCharsets.UTF_8)
        );
        // cafe%CC%81
    }
}
~~~

This example shows how **the same visible content can produce different raw URIs** if normalization is not aligned. Do not infer that every URL must use NFC.

## 6. Double-encoding: spotting %25

**Double-encoding** is re-encoding an already percent-encoded string **as if it were unencoded data**, when only one encoding layer was intended.

~~~text
Original data:           /
First encode:            %2F
Second encode:           %252F

Decode %252F once:       %2F
Decode %2F once more:    /
~~~

On the second pass, the **%** in **%2F** becomes **%25**; the characters **2F** remain ordinary ASCII characters.

| Data | Single-layer encode | Extra layer encode | Single decode of two-layer form |
|---|---|---|---|
| Space | **%20** | **%2520** | **%20** |
| **#** | **%23** | **%2523** | **%23** |
| **/** | **%2F** | **%252F** | **%2F** |
| **&** | **%26** | **%2526** | **%26** |
| **à** | **%C3%A0** | **%25C3%25A0** | **%C3%A0** |

If a user sends **cà phê** yet the server receives the literal string **c%C3%A0+ph%C3%AA**, check both whether the client over-encoded and whether the server decodes values using the right convention.

**Do not conclude “seeing %25 is always a bug.”** Data might genuinely contain a percent sign, or an encoded URI might be placed as a **value inside another URI**. In those cases multiple encoding layers are intentional.

## 7. Double-encoding and double-decoding are different

**Double-encoding** is repeated encoding when building output; **double-decoding** is repeated decoding when reading input.

~~~text
Raw value:       %2523
First decode:    %23
Second decode:   #
~~~

If the contract specifies **one layer of percent-encoded query value**, decoding a second time can turn data into reserved characters that downstream layers interpret differently.

### Mistake of decoding the whole query before splitting

Raw query:

~~~text
q=a%26b&lang=vi
~~~

Meaning under key=value query convention:

~~~text
q    = "a&b"
lang = "vi"
~~~

If you decode the **entire raw query** first:

~~~text
q=a&b&lang=vi
~~~

and then split on **&**, a custom parser can misinterpret q's data as a parameter delimiter.

**Reasonable processing order for key=value queries:**

1. Parse the URI to extract the **raw query**.
2. Split on **raw &** to get each pair.
3. Split key/value on **raw =** per contract.
4. Decode **each key/value**, using the right charset and convention (e.g., form decoding).
5. Preserve policies for repeated, empty, or **=**-less parameters.

Prefer a framework parser with clear rules rather than decoding and splitting strings multiple times yourself.

### Each layer has its own decoding boundary

You cannot say “every string in the world must be decoded exactly once.” Valid nested URLs can have multiple layers. The accurate rule is:

> **Each representation layer is decoded exactly once at the boundary defined for that layer; do not decode repeatedly merely because percent signs still remain in the output.**

## 8. When are multiple encoding layers valid?

An application needs to build a login link with a **next** parameter, where next holds an entire destination URL:

~~~text
Destination URL:
https://example.com/books?q=C%23
~~~

When the destination URL becomes **a query value** of the outer URL, the structural characters of the inner URL must be escaped so they do not act as delimiters of the outer URL:

~~~text
Login URL:
https://app.example.com/login?next=https%3A%2F%2Fexample.com%2Fbooks%3Fq%3DC%2523
~~~

Here **%2523** is intentional:

~~~text
In destination URL: q=C%23         (query data is "C#")
In outer URL:       q%3DC%2523     (% of inner URL is escaped)
~~~

Decoding **the outer URL's next value once** gives:

~~~text
https://example.com/books?q=C%23
~~~

Only then does the application parse the inner URL and handle its **q** query as a separate layer. That differs from accidentally encoding a single query value twice with the same encoder.

**Design warning:** The destination URL in the **next** parameter can come from a user. Validate scheme, host, port, redirects, and connection address against policy to prevent open redirects or SSRF. Proper decoding alone does not make a destination URL safe.

## 9. Unicode in hostnames: IDNA/Punycode

An internationalized domain name might look like:

~~~text
https://bücher.example/catalog
~~~

For DNS lookup, the hostname usually must be converted into ASCII labels per **IDNA** rules. This process differs from encoding path/query values using UTF-8 percent-encoding.

Java:

~~~java
import java.net.IDN;
import java.net.URI;

public class InternationalHostDemo {
    public static void main(String[] args) {
        String unicodeHost = "bücher.example";
        String asciiHost = IDN.toASCII(unicodeHost);
        URI uri = URI.create(
            "https://" + asciiHost + "/catalog"
        );

        System.out.println(asciiHost);
        System.out.println(uri.getHost());
    }
}
~~~

**URLEncoder does not replace IDN.toASCII.** Moreover, a Java library's IDN algorithm and policy may not match modern browsers identically; verify your actual stack.

Unicode contains characters from different scripts that look nearly identical. Do not judge hostname trustworthiness by eye; parse the host, apply IDNA policy, compare canonical hostnames, and verify TLS certificates against the requested host.

## 10. Java: raw URI, form encoding, and causes of repeated encoding

Java offers multiple APIs, and they do not perform the same job:

| API | Responsibility | Should not be used as |
|---|---|---|
| **java.net.URI** | Parse/resolve URIs, access raw and decoded components | Automatic query parser returning a key/value Map |
| **java.net.URLEncoder** | Serialize data per **application/x-www-form-urlencoded** | Encoder for a full URL or arbitrary path segments |
| **java.net.URLDecoder** | Decode a form-encoded value | Decoder for an entire URL before parsing |
| **java.text.Normalizer** | Normalize Unicode strings (NFC/NFD, etc.) | URL encoder |
| **java.net.IDN** | Convert internationalized hostnames | Path/query encoder |
| **java.net.http.HttpClient** | Send HTTP requests with URI, method, headers, body | Tool that guesses query data was double-encoded |

### 10.1. Distinguishing getRawQuery and getQuery

~~~java
import java.net.URI;

public class RawAndDecodedDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://api.example.com/search?q=c%C3%A0%20ph%C3%AA"
        );

        System.out.println(uri.getRawPath());
        // /search

        System.out.println(uri.getRawQuery());
        // q=c%C3%A0%20ph%C3%AA

        System.out.println(uri.getQuery());
        // q=cà phê
    }
}
~~~

**getRawQuery()** retains percent escapes. **getQuery()** returns the query decoded per Java URI rules, yet it is still **a single query string**, not a parameter map. If the raw query is **q=a%26b**, the decoded query result may be **q=a&b**; splitting the decoded result on **&** mistakes data for a parameter delimiter.

Similarly, **getRawPath()** retains raw escapes in the path. **getPath()** may decode **%2F** into **/**, making the segment structure look different from the raw path. For routers or request signatures, keep these two layers distinct.

### 10.2. URLEncoder is for form-value data

User keyword example:

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

public class SingleEncodingDemo {
    public static void main(String[] args) {
        String keyword = "cà phê & C#";

        String encoded = URLEncoder.encode(
            keyword, StandardCharsets.UTF_8
        );
        URI target = URI.create(
            "https://api.example.com/search?q=" + encoded
        );

        System.out.println(encoded);
        // c%C3%A0+ph%C3%AA+%26+C%23

        System.out.println(target.getRawQuery());
        // q=c%C3%A0+ph%C3%AA+%26+C%23
    }
}
~~~

In form encoding, spaces become **+**, **&** becomes **%26**, and **#** becomes **%23**. This approach fits when the query expects form-style values; if an API requires spaces as **%20**, use a builder/encoder matching that contract.

### 10.3. Error when encoding an already-encoded value

~~~java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

public class DoubleEncodingDemo {
    public static void main(String[] args) {
        String raw = "C#";

        String once = URLEncoder.encode(
            raw, StandardCharsets.UTF_8
        );
        String twice = URLEncoder.encode(
            once, StandardCharsets.UTF_8
        );

        System.out.println(once);  // C%23
        System.out.println(twice); // C%2523
    }
}
~~~

If the server expects **C#** after one form-decoding pass, sending **C%2523** makes it receive **C%23**, leaving the percent sign and hex digits intact. The fix is to locate where the URI is built and remove the extra encoding step—not blindly enabling double-decoding on the backend.

### 10.4. Mixing encoded components with constructors expecting unencoded data

~~~java
import java.net.URI;

public class UriConstructionDemo {
    public static void main(String[] args) throws Exception {
        URI rawUri = URI.create(
            "https://example.com/files/a%2Fb"
        );

        URI constructed = new URI(
            "https",
            "example.com",
            "/files/a%2Fb",
            null,
            null
        );

        System.out.println(rawUri.getRawPath());
        // /files/a%2Fb

        System.out.println(constructed.getRawPath());
        // /files/a%252Fb
    }
}
~~~

The second constructor takes a path component and **quotes** reserved characters as needed; **%** inside component data gets quoted to **%25**. Thus **already-present %2F** becomes **%252F**. Do not pass percent-encoded strings into an API expecting raw data.

A helpful variable-naming convention:

~~~text
userInput       -> original Unicode string
normalizedInput -> data after Unicode normalization (if any)
encodedValue    -> data encoded for placement in a URI component
rawQuery        -> undecoded query part of the URI
decodedValue    -> application value after decoding per convention
~~~

Do not name all of them **value** and re-encode without knowing their state.

### 10.5. URLDecoder performs form decoding

~~~java
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public class FormDecodeDemo {
    public static void main(String[] args) {
        String encodedValue = "C%2B%2B+%26+Java";
        String value = URLDecoder.decode(
            encodedValue, StandardCharsets.UTF_8
        );

        System.out.println(value);
        // C++ & Java
    }
}
~~~

**URLDecoder** treats **+** as a space per form convention. It is not a general “decode entire URL” utility. Parse the URI and establish raw key/value boundaries first.

### 10.6. HTTP client does not fix improperly encoded URLs automatically

~~~java
import java.net.URI;
import java.net.http.HttpRequest;

URI target = URI.create(
    "https://api.example.com/search?q=c%C3%A0%20ph%C3%AA"
);

HttpRequest request = HttpRequest.newBuilder(target)
    .header("Accept", "application/json")
    .GET()
    .build();

System.out.println(request.uri());
~~~

This snippet only **builds the request object** without sending it. When calling **HttpClient.send()**, the library sends the request per the URI and client configuration. It cannot guess from **%25C3%25A0** that the developer actually meant **%C3%A0**.

## 11. Browser JavaScript: URLSearchParams and encodeURIComponent

In web apps, let URL APIs handle query values rather than concatenating strings manually:

~~~javascript
const url = new URL("https://api.example.com/search");
url.searchParams.set("q", "cà phê & C#");
url.searchParams.set("lang", "vi");

console.log(url.toString());
// https://api.example.com/search?q=c%C3%A0+ph%C3%AA+%26+C%23&lang=vi
~~~

**URLSearchParams** normally serializes spaces as **+** per form encoding convention. This differs from:

~~~javascript
console.log(encodeURIComponent("C# & Java"));
// C%23%20%26%20Java
~~~

**encodeURIComponent()** is typically used for a single data segment needing encoding, not an entire URL:

~~~text
Avoid:
encodeURIComponent("https://api.example.com/search?q=C#")

Because it also encodes the URL delimiters : / ? =.
~~~

If a URL carries a signature, modifying it with **URLSearchParams** may re-serialize the query differently than when signed. Follow the API's canonical URL format and do not swap encoders between signing and sending.

## 12. Unicode and HTTP request-response

Consider the URL:

~~~text
https://api.example.com:8443/search?q=c%C3%A0%20ph%C3%AA#results
~~~

An illustrative HTTP/1.1 request directly to the origin server:

~~~http
GET /search?q=c%C3%A0%20ph%C3%AA HTTP/1.1
Host: api.example.com:8443
Accept: application/json
Accept-Language: vi
~~~

Observations:

- The **raw request target** contains percent-encoded UTF-8 for the query value.
- Fragment **#results** is not put into the request target.
- **Accept** and **Accept-Language** pertain to representation selection, distinct from URL encoding.
- Even with HTTPS, **percent-encoding must still be right**; TLS protects the transport rather than fixing URI boundaries.

With HTTP/2, the corresponding target information can reside in pseudo-headers:

~~~http
:method: GET
:scheme: https
:authority: api.example.com:8443
:path: /search?q=c%C3%A0%20ph%C3%AA
accept: application/json
accept-language: vi
~~~

HTTP/3 preserves similar target URI semantics despite running over QUIC. If the raw query was over-encoded as **q=c%25C3%25A0**, switching HTTP/1.1 to HTTP/2 or HTTP/3 will not turn it back into **cà**.

### Percent-encoding, charset, and Content-Encoding differ

| Mechanism | Effect | Examples |
|---|---|---|
| **Percent-encoding** | Represents bytes in a URI | **%C3%A0**, **%23** |
| **Content-Type / charset** | States representation/body type and interpretation | **application/json**, **text/plain; charset=utf-8** |
| **Content-Encoding** | Transforms representation, usually compressing data | **gzip**, **br** |
| **TLS (HTTPS)** | Protects transmitted data between TLS endpoints | Secure connection channel |

A percent-encoded Unicode URI can still accompany a JSON request body and a compressed response. These mechanisms operate at different layers.

## 13. Unicode normalization, caching, redirects, and request signatures

### 13.1. Cache keys can distinguish two raw target URIs

Standard HTTP caches rely on **method and target URI** in their primary key; headers like **Vary** can distinguish variants.

~~~text
GET /search?q=caf%C3%A9
GET /search?q=cafe%CC%81
~~~

Both strings contain the same visible letter **é**, yet their raw target URIs differ due to NFC/NFD. The application may normalize to treat them as the same keyword, but you cannot assert that every cache or proxy will automatically merge those URIs.

If a cache normalizes more aggressively than the backend, responses can be conflated incorrectly. If a cache normalizes less than the backend, duplicate cache entries can occur. A consistent canonicalization policy across the entire system is needed.

### 13.2. Already-encoded redirect Location can be re-encoded

Suppose a server returns:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /docs/c%C3%A0-ph%C3%AA
Content-Length: 0
~~~

The client should parse/resolve Location as a URI reference per HTTP semantics. If middleware mistakes it for an unencoded path string and encodes it again, **%C3%A0** can become **%25C3%25A0** and the redirected request hits a different path.

### 13.3. Canonicalization in APIs with signed requests

An API that signs requests may require exact byte/canonical URI rules. The following pairs do not necessarily yield the same signature:

~~~text
q=caf%C3%A9        vs. q=cafe%CC%81
q=C%23             vs. q=C%2523
q=java%20http      vs. q=java+http
~~~

When signing requests, follow the API documentation precisely regarding normalization, charset, percent escapes, query parameter order, and duplicate keys. **Do not sort or re-encode the query by guesswork after signing**.

### 13.4. Content negotiation does not fix Unicode encoding

~~~http
GET /articles?q=ti%E1%BA%BFng%20Vi%E1%BB%87t HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi
~~~

The raw query transmits the keyword. **Accept** and **Accept-Language** suggest response format and language. The server may consider both URL and headers, yet Accept-Language cannot recover a double-encoded query.

## 14. Security: do not use double-decoding as a quick workaround

In practice a URL may pass through:

~~~text
HTTP client -> CDN/reverse proxy -> API gateway -> framework -> application
~~~

If layers decode path/query inconsistently, the same raw URI can be interpreted differently.

~~~text
Raw path:      /files/a%2Fb
Decoded path:  /files/a/b
~~~

A router treating **%2F** as data in one segment may pick a different route than a router decoding it to **/** before routing. With **%252F**, repeated decoding can introduce further transformations.

Risks to consider:

- **Path traversal:** handling dot segments, encoded slashes, or multi-layered encoded data inconsistently with filesystem policy.
- **Authorization bypass:** gateway inspects one raw path while the backend processes a different decoded path.
- **Request signing mismatch:** client and server canonicalize Unicode or percent-encoding differently.
- **Open redirect / SSRF:** an external URL is decoded/resolved to a host, port, or IP outside permitted zones.
- **Logging confusion:** raw URI and decoded value are logged as if they were the same string, hindering inspection and potentially leaking secrets.

Practical measures:

1. Parse the URL into **scheme, authority, raw path, raw query** before processing data.
2. Align **normalize/decode** policy at clear boundaries; do not re-decode arbitrarily.
3. Enforce permissions against the **actual target handled by the router/file server**.
4. For user-supplied URLs, validate scheme/host/port, connection address, and each redirect against policy.
5. Use UTF-8 and Unicode normalization consistently when required by the API spec.
6. Do not place passwords or access tokens in URLs merely because they are percent-encoded.

**Percent-encoding does not conceal data.** URLs can still be recorded in history, access logs, or telemetry; moving secrets from query to path does not protect them.

## 15. Diagnosing Unicode and double-encoding bugs

When an endpoint returns **400 Bad Request**, **404 Not Found**, search results with mangled accents, or invalid signatures, work through these steps:

1. Record the **original Unicode input** in permitted environments, avoiding logging secrets.
2. Parse the **final URL built by the client**: scheme, host, raw path, raw query, fragment.
3. Check whether an **NFC/NFD** policy exists and whether client/server apply it consistently.
4. Compare expected **UTF-8 bytes** with actual **percent escapes**.
5. Identify which encoder is used: form encoder, URI constructor, URLSearchParams, encodeURIComponent, or framework builder.
6. Check whether **%25** comes from repeated encoding or intentional nested URLs.
7. Trace **decode/normalize at each layer**: proxy, gateway, web server, and application.
8. If redirects occur, inspect each resolved **Location** and the raw URI of the subsequent request.
9. If caching or signing is involved, compare the canonical target against service documentation.
10. Read status, headers, and body to pinpoint application errors; DNS, TCP/QUIC, or TLS errors can occur before any HTTP response.

### Symptom table

| Symptom | Hypothesis worth checking |
|---|---|
| Server receives **caf%C3%A9** instead of **café** | Double-encoded or value not properly decoded |
| Server receives replacement character **** | Incompatible byte/charset or invalid UTF-8 |
| **C++** turns into C with spaces | Raw **+** interpreted as space by form decoder |
| Query **q=a&b** splits into multiple parameters | Literal **&** not encoded or entire query decoded first |
| File URL containing slash hits wrong route | Encoded slash **%2F** handled inconsistently |
| 404 when path has Vietnamese letters | URI differs from expectation due to normalization, encoding, or router |
| Redirect produces many **%25** | Already-encoded Location was quoted again |
| API reports invalid signature | Canonical query/URI, Unicode normalization, or encoding differs |
| Unicode host fails to resolve | IDNA/DNS or hostname issue, distinct from query encoding |
| HTTPS reports certificate mismatch | Hostname and TLS configuration; cannot be fixed with URLEncoder |

### curl illustration

~~~bash
curl -v 'https://example.com/search?q=c%C3%A0%20ph%C3%AA'
curl -v 'https://example.com/search?q=c%25C3%25A0%2520ph%25C3%25AA'
~~~

The first line illustrates single-layer percent-encoding; the second simulates escaping the **%** of an already-encoded string. Actual results are determined by the server. In PowerShell, invoke **curl.exe** to avoid the environment alias; do not share output containing tokens/cookies.

## 16. Exercises with answers

### Exercise 1 — UTF-8 bytes

The letter **à** has UTF-8 bytes **C3 A0**. Write its corresponding percent-encoding.

**Answer:** **%C3%A0** — one **%HH** per byte.

### Exercise 2 — Vietnamese and whitespace

Encode the phrase **cà phê** in UTF-8, using **%20** for spaces.

**Answer:** **c%C3%A0%20ph%C3%AA**.

### Exercise 3 — Space in form encoding

How can the phrase **cà phê** be represented when using form encoding for a query value?

**Answer:** **c%C3%A0+ph%C3%AA**; **+** represents a space in this convention.

### Exercise 4 — # as data

To give parameter **q** the value **C#**, should you choose **q=C#** or **q=C%23**?

**Answer:** **q=C%23**. A raw **#** opens a fragment.

### Exercise 5 — Spotting a second encoding pass

The **/** character is encoded once as **%2F**. If that string is encoded a second time as data, what is the result?

**Answer:** **%252F**, because **%** is encoded as **%25**.

### Exercise 6 — Double decoding

What does **%2523** become after one and after two percent-decodes?

**Answer:** After one pass it is **%23**; after the second pass it is **#**. Do not decode again if the contract specifies only one layer.

### Exercise 7 — Query boundaries

With raw query **q=a%26b&lang=vi**, what are the application values under form-style queries?

**Answer:** **q="a&b"** and **lang="vi"**. Split on raw **&** before decoding each value.

### Exercise 8 — NFC/NFD

Do precomposed **é** and **e** plus combining acute accent have identical UTF-8 bytes?

**Answer:** **No.** Precomposed is **C3 A9**, decomposed is **65 CC 81**. Systems may normalize to NFC if the data contract requires it.

### Exercise 9 — Unicode hostname

Why should you not use **URLEncoder.encode("bücher.example")** to normalize a hostname?

**Answer:** URLEncoder uses form-encoding conventions for data, not the **IDNA** process for internationalized domain names.

### Exercise 10 — Nested URI

Why can **%2523** be legitimate when destination URL **https://example.com/?q=C%23** is placed into query parameter **next** of another URL?

**Answer:** Percent signs in the destination URL must be escaped when the entire destination URL becomes a query value of the outer URL layer. Decoding the outer layer properly restores **q=C%23** in the inner URL.

### Exercise 11 — Java URI

For **https://example.com/search?q=c%C3%A0**, what do Java's **getRawQuery()** and **getQuery()** return?

**Answer:** **q=c%C3%A0** and **q=cà** respectively. The second method does not turn the query into a parameter map.

### Exercise 12 — URI constructor

Why can passing **/files/a%2Fb** into a **URI** constructor taking an unquoted path component produce **/files/a%252Fb**?

**Answer:** Because the constructor quotes **%** in component data to **%25**. This can be unintended extra encoding when code already constructed a raw path beforehand.

### Exercise 13 — Form decoding the plus sign

How must the value **C++** be represented if the server uses a form decoder?

**Answer:** **C%2B%2B**. Raw **+** signs in form decoding typically become spaces.

### Exercise 14 — HTTP cache

Are **/search?q=caf%C3%A9** and **/search?q=cafe%CC%81** guaranteed to be treated by every HTTP cache as the same target?

**Answer:** **No.** The raw target URIs differ; caches and applications may follow different canonicalization rules.

### Exercise 15 — HTTP request line

Given **https://api.example.com/search?q=C%23%20HTTP#results**. Write the HTTP/1.1 GET request line when calling the origin directly.

**Answer:**

~~~http
GET /search?q=C%23%20HTTP HTTP/1.1
Host: api.example.com
~~~

Fragment **#results** is not in the request target.

### Exercise 16 — Does encoding secure data?

An access token is percent-encoded and placed in the query. Is it safely hidden from people who inspect the URL?

**Answer:** **No.** Percent-encoding is easily reversed; URLs can still appear in history/logs. Proper authentication, secret management, and HTTPS are needed.

### Exercise 17 — Invalid signature after serialization

A client signs raw query **q=java%20http** yet middleware re-sends it as **q=java+http**. Why can the signature become invalid?

**Answer:** The two raw strings differ; the signing algorithm's canonicalization may distinguish them. Do not swap encoders after the signing step.

### Exercise 18 — Path or query?

In **https://example.com/s%C3%A1ch?q=%C4%91%E1%BB%8Dc**, in which parts does the Unicode data reside?

**Answer:** Raw path **/s%C3%A1ch** and raw query **q=%C4%91%E1%BB%8Dc**. Component boundaries can be parsed from the URL before decoding data.

## 17. Summary

~~~text
Unicode text
   |
   +--> (If contract requires) normalize NFC/NFD
   |
   v
UTF-8 bytes
   |
   v
Encode data for the right URI component
   |
   v
Raw URI -> HTTP request target -> Server parse/route
                                       |
                                       v
                           Decode right layer and charset
~~~

Three principles to remember:

1. **Unicode has multiple representation layers:** character string, normalization form, UTF-8 bytes, raw percent-encoded URI, decoded application value. Do not use them interchangeably when comparing or signing requests.
2. **Encode per component and layer:** internationalized hostnames use IDNA, path/query use context-appropriate percent-encoding; do not feed already-encoded values into encoders expecting raw values. **%25** may indicate a double-encoding bug, or it may be literal data or an intentional nested URI.
3. **Parse first, decode at exact boundaries:** do not decode the whole URL before splitting **/**, **&**, and **#**. When debugging HTTP, trace **Unicode input → raw URI → decoded value → response** to locate which layer introduced the error.

Understanding these rules helps HTTP clients send accurate request targets, gateways and applications route consistently, caches/redirects avoid unintentionally changing resources, and request signatures match an agreed representation.

### References

- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): reserved/unreserved, percent-encoding, path/query, and normalization.
- [RFC 3987 — Internationalized Resource Identifiers](https://www.rfc-editor.org/rfc/rfc3987): IRI and mapping to URI.
- [RFC 3629 — UTF-8](https://www.rfc-editor.org/rfc/rfc3629): Unicode and UTF-8 bytes.
- [Unicode Standard Annex #15 — Normalization Forms](https://unicode.org/reports/tr15/): NFC/NFD and normalization.
- [RFC 5890 — Internationalized Domain Names for Applications](https://www.rfc-editor.org/rfc/rfc5890): IDNA terminology.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URL parsing and serialization in browsers.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, redirection, and HTTP semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache key and response selection.
- [Java SE API — URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html), [URLEncoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLEncoder.html), [URLDecoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLDecoder.html), [Normalizer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/Normalizer.html), [IDN](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/IDN.html): corresponding Java APIs.
