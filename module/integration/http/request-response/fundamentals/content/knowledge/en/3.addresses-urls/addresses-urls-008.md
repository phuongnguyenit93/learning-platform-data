# Percent-Encoding and Reserved Characters

Suppose a search API receives the keyword **C# & HTTP**. If the client concatenates this value directly into a URL:

~~~text
https://api.example.com/search?q=C# & HTTP
~~~

then **#** can open a fragment, **&** can be treated by a query parser as a parameter delimiter, and raw spaces are not valid in standard URI syntax. The HTTP request reaching the server may therefore fail to contain the keyword the user intended.

To pass **data** without breaking **URL syntax**, we need to understand **percent-encoding**: representing bytes in the form **%HH**, where **HH** is two hexadecimal digits. The right approach is not “encode everything,” but rather **identify the URL component, choose the corresponding encoding rule, and parse/decode consistently on the receiving side**.

This lesson belongs to the **Addresses and URLs** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. These rules appear directly when reading HTTP request targets, building paths and queries, analyzing redirects, using caches, calling Java APIs, and troubleshooting transport or application errors.

**Learning objectives**

- Distinguish **unreserved** characters, **reserved** characters, URL delimiters, and the **%** sign of percent-encoding under RFC 3986.
- Understand the process of converting Unicode characters into UTF-8 bytes and representing them as **%HH**.
- Know when to encode **/**, **?**, **#**, **&**, **=**, **+**, spaces, and **%**, depending on context.
- Distinguish URI percent-encoding from the **application/x-www-form-urlencoded** convention.
- Read **raw path**, **decoded path**, **raw query**, and query values in Java without corrupting data boundaries.
- Recognize the impact of encoding on HTTP routing, caching, request signing, redirects, and security.

## 1. Two layers to keep separate: URL syntax and data inside URLs

A typical HTTP(S) URL:

~~~text
scheme://authority/path?query#fragment
~~~

Consider the example:

~~~text
https://api.example.com/v1/files/a%2Fb?name=C%23%20Guide&view=full#details

scheme    = https
authority = api.example.com
path      = /v1/files/a%2Fb
query     = name=C%23%20Guide&view=full
fragment  = details
~~~

**%2F** represents a byte of the **/** character inside the encoded path; **%23** represents **#** as query data; **%20** represents a space. They differ from the raw **/** and **#** characters acting as URL delimiters.

| Position | Raw syntax | Encoded data | Difference |
|---|---|---|---|
| Path | **/files/a/b** | **/files/a%2Fb** | Raw slash separates segments; encoded slash can be segment data |
| Query | **?q=a&b** | **?q=a%26b** | **&** normally separates parameters; **%26** is literal **&** data |
| Query | **?q=C#** | **?q=C%23** | Raw **#** starts fragment; **%23** represents **#** in the keyword |
| Query | **?q=a%2Bb** | **?q=a+b** | **+** can be interpreted by form-style parsers as a space |

Key point: **the same character can have syntactic meaning in one position, yet be data in another**. To encode accurately, you must know whether you are building a *path segment*, *query value*, or another URI component.

Do not treat percent-encoding as secret encryption. It is solely a **way of representing data in a URI**; it provides no confidentiality, integrity, or authentication.

## 2. Three character groups under RFC 3986

RFC 3986 defines key character groups to distinguish characters safe to use directly from those that may carry delimiter meaning.

### 2.1. Unreserved: can appear directly as URI data

The **unreserved** characters:

~~~text
A-Z  a-z  0-9  -  .  _  ~
~~~

Examples:

~~~text
/users/alice_2026
/docs/http-basics
?category=web_api
~~~

According to URI normalization rules, the percent-encoded form of an **unreserved** character can generally be normalized to the literal character:

~~~text
~    and %7E
A    and %41
~~~

They have equivalent URI character meaning at the general syntax layer; however, when dealing with signatures, caches, or servers with custom rules, do not alter the byte representation of a URL without knowing the receiving side's policy.

### 2.2. Reserved: can carry special meaning

The **reserved** group has two subgroups:

| Group | List | Example roles |
|---|---|---|
| **gen-delims** | **: / ? # [ ] @** | Separate scheme, path, query, fragment, authority |
| **sub-delims** | **! $ & ' ( ) * + , ; =** | Can serve as delimiters defined by component syntax or application rules |

For example:

- **:** separates scheme and can also separate host from port.
- **/** separates path segments.
- **?** starts the query component.
- **#** starts the fragment component.
- **[ ]** enclose IPv6 addresses in authority.
- **@** can separate userinfo from host in authority.
- **&** and **=** are commonly used by applications to separate query parameters in key=value form.

**Reserved does not mean it must be encoded everywhere.** **/** can be valid and useful in a query under general URI syntax; **?** can also appear inside a query. Meanwhile, a raw **#** in a URL always marks the start of a fragment. You must consider **position** and the **application contract** before deciding whether to encode.

### 2.3. The % sign introduces percent-encoding

The **%** sign does not belong to the unreserved/reserved groups above; it introduces percent-encoding:

~~~text
%HH
~~~

**HH** is two hexadecimal digits, each in **0–9**, **A–F**, or **a–f**. Examples:

~~~text
%20   -> byte 0x20 -> space in UTF-8/ASCII
%23   -> byte 0x23 -> #
%2F   -> byte 0x2F -> /
%26   -> byte 0x26 -> &
%25   -> byte 0x25 -> %
~~~

The two sequences **%2F** and **%2f** represent the same byte. Using **uppercase** hex digits when generating URLs usually produces consistent output, though lowercase is also valid in percent-encoding syntax.

To place a **literal percent sign** into URI data, use **%25**:

~~~text
Keyword: 50%
Query:   q=50%25
~~~

**%2**, **%GG**, or a lone **%** is not valid percent-encoding under standard URI syntax. Parsers or libraries may reject it rather than guessing intent.

## 3. Percent-encoding encodes bytes, not Unicode characters directly

This is the most important point when handling Vietnamese text. A Unicode character can occupy **multiple bytes** in UTF-8; each byte needing encoding must be represented as **%HH**.

Example keyword:

~~~text
cà phê
~~~

In the illustrated Unicode form, the UTF-8 bytes are:

| Character | UTF-8 bytes (hex) | URI representation |
|---|---|---|
| **c** | **63** | **c** — unreserved, kept as-is |
| **à** | **C3 A0** | **%C3%A0** |
| **(space)** | **20** | **%20** |
| **p** | **70** | **p** |
| **h** | **68** | **h** |
| **ê** | **C3 AA** | **%C3%AA** |

Result:

~~~text
Value:   cà phê
Encoded: c%C3%A0%20ph%C3%AA
URL:     https://example.com/search?q=c%C3%A0%20ph%C3%AA
~~~

Conceptual pipeline:

~~~text
Unicode string
   |
   v
Convert to UTF-8 byte sequence
   |
   v
Keep unreserved characters; represent bytes needing encoding as %HH
   |
   v
Place encoded string into the appropriate URI component
~~~

**Do not encode individual Unicode code points like %XXXX.** URI percent-encoding is **%HH per byte**, not a direct substitution for Unicode code points.

### Unicode normalization can produce different bytes

A visually identical letter sometimes has multiple Unicode representations, such as a precomposed character versus a base character plus a combining diacritic. These can produce different UTF-8 bytes and therefore different percent-encoded URIs.

When an API uses request signatures, key comparisons, or Unicode-based resource identifiers, a consistent normalization policy is required. **Percent-encoding by itself does not solve Unicode normalization**.

### Internationalized hostnames are not just percent-encoding

For a **hostname** containing internationalized characters, DNS representation uses rules such as **IDNA**. Do not apply a query-value percent-encoder to an entire hostname and assume the result is a valid DNS name.

IPv6 addresses containing **:** in host literals also need **[ ]** per URI syntax, rather than encoding colons as path data.

## 4. Encoding by component: delimiter or data?

Here is a practical reference table:

| Data character | Inside a path segment | Inside a key=value query value | Notes |
|---|---|---|---|
| **(space)** | **%20** | **%20**, or **+** with form encoding | Do not write raw spaces in standard URIs |
| **/** | **%2F** if truly data of *one* segment | May be kept per RFC, or encode **%2F** if API requires | Routers may handle encoded slashes differently |
| **?** | **%3F** when path data | May be kept per RFC, or encode **%3F** | First **?** separates query |
| **#** | **%23** | **%23** | Raw **#** starts fragment |
| **&** | Can be valid in path | Typically **%26** if data in query value | Many parsers split parameters on **&** |
| **=** | Can be valid in path | Typically **%3D** if explicit data encoding needed | Many parsers split key/value on **=** |
| **+** | Can appear in path | **%2B** if literal plus when using form decoding | **+** may be interpreted as a space |
| **%** | **%25** | **%25** | Avoid creating invalid escape sequences |

**This table is a guide for passing data**, not a claim that all reserved characters are forbidden in every component.

### 4.1. Scheme, host, and port are not query values

Do not do this:

~~~text
Full URL:
https://api.example.com:8443/v1/books?q=java

Wrong thinking:
Encode the entire string as a single query value, including "https://", ":", and "/".
~~~

When a client needs to call HTTP, **preserve the boundaries of scheme, authority, path, and query**, and encode **data** inside each component. Only when an entire URL is data inside a query parameter of *another URL* does it need encoding per the outer parameter's convention.

### 4.2. Path: / can be a segment delimiter

Example:

~~~text
/users/42/orders/987
~~~

Raw **/** characters split the path into segments. However, if a resource identifier contains a slash, a URL might represent it as:

~~~text
/files/a%2Fb
~~~

This **raw path** differs from:

~~~text
/files/a/b
~~~

Multiple layers such as reverse proxies, routers, and frameworks may reject, decode, or normalize **%2F** differently. **There is no universal guarantee that every API can pass a slash as data inside one path segment solely via %2F**. When IDs contain slashes, clarify the URL contract and test each processing layer.

### 4.3. Query: URI syntax does not require key=value

In RFC 3986, query is a URI component and **does not have to** take key-value form. These interpretations are defined by the application:

~~~text
/search?q=http
/search?debug
/search?q=
/search?tag=java&tag=network
~~~

Form-style parsers typically use **&** to separate pairs and **=** to separate key/value. Hence, when actual values contain **&** or **=**, encode them accordingly so the parser preserves boundaries.

Example searching for the exact string **a&b=c**:

~~~text
Wrong under key=value convention:
/search?q=a&b=c

Right when encoding q's value:
/search?q=a%26b%3Dc
~~~

If an API uses a different query convention, encode and decode according to that convention.

### 4.4. Fragment: # is a delimiter, yet fragment data is not sent automatically

~~~text
https://docs.example.com/guide#section-2
~~~

The fragment is **section-2**. If the *fragment content* itself needs to contain **#**, percent-encoding can be used inside the fragment:

~~~text
https://docs.example.com/guide#part%231
~~~

This is a fragment carrying data **part#1** when decoded appropriately; it is still not sent automatically in the HTTP request target.

## 5. Percent-encoding differs from application/x-www-form-urlencoded

In HTML forms and many query-parameter libraries, there is a separate encoding convention called **application/x-www-form-urlencoded**.

Key characteristics:

- Spaces are represented as **+** when serialized under this convention.
- A literal **+** in data is encoded as **%2B**.
- Other reserved characters are represented according to the form encoder's rules so structure is preserved.
- The receiving side **must decode using the same convention** to recover the original data.

Comparison:

| Original value | Percent-encoded in general URL | Form-encoded |
|---|---|---|
| **java http** | **java%20http** | **java+http** |
| **C++** | **C%2B%2B** if plus encoding needed | **C%2B%2B** |
| **a+b** | **a%2Bb** when preserving plus sign | **a%2Bb** |
| **a & b** | **a%20%26%20b** | **a+%26+b** |

**+ is not by default a space in every URI.** When using a general URI parser, the string **q=a+b** may retain the **+** character. When using a **form decoder**, the same string usually becomes **a b**.

Example:

~~~text
Raw query: q=C%2B%2B+and+Java
Form decoding:
q = "C++ and Java"
~~~

To send the exact text **C++ and Java**, you must not leave the **+** characters of **C++** raw if the receiver uses form decoding.

### URLDecoder in Java is a form decoder

In Java, **java.net.URLEncoder** and **java.net.URLDecoder** follow the **application/x-www-form-urlencoded** convention. They are **not** general-purpose encoders/decoders for every URI component.

Example:

~~~java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public class FormEncodingDemo {
    public static void main(String[] args) {
        String keyword = "C++ & Java";
        String encoded = URLEncoder.encode(
            keyword, StandardCharsets.UTF_8
        );
        String decoded = URLDecoder.decode(
            encoded, StandardCharsets.UTF_8
        );

        System.out.println(encoded);
        // C%2B%2B+%26+Java

        System.out.println(decoded);
        // C++ & Java
    }
}
~~~

Do not call **URLEncoder.encode()** on the full **https://api.example.com/...** string, because URL delimiter characters would then be treated as part of a form value.

## 6. Common mistake: decoding before splitting parameters

Suppose the server receives a raw query:

~~~text
q=a%26b&lang=vi
~~~

Meaning under key=value query convention:

~~~text
q    = "a&b"
lang = "vi"
~~~

If you **decode the entire raw query first**, the string becomes:

~~~text
q=a&b&lang=vi
~~~

Splitting on **&** afterward, a hand-rolled parser produces three parts instead of two: it failed to distinguish **%26** (data) from **&** (the real delimiter).

### Safe processing order for a specific query convention

When an API specifies queries as key=value pairs separated by **&**:

1. Obtain the **raw query** without decoding the whole string.
2. Split pairs on raw **&**.
3. For each pair, locate the **=** separating key and value per API rules.
4. Decode **each key and each value** using the right convention (e.g., UTF-8 form decoder).
5. Preserve rules for **duplicate parameters, missing =, empty values, and ordering**.

Frameworks with standard query parsers already handle this; prefer them over splitting strings manually with a few replace calls.

### Duplicate parameters are also an API decision

~~~text
tag=java&tag=http
~~~

A parser might keep both values for **tag**, keep the first value, keep the last value, or reject the request. Percent-encoding does not specify how duplicate keys are handled. If caches, gateways, and applications choose different behaviors, unexpected outcomes can occur.

## 7. Dot segments, encoded slashes, and URI normalization

### 7.1. Dot segments in paths

Per the URI reference resolution algorithm, **.** and **..** are special path segments:

~~~text
Base:      https://example.com/docs/v1/intro.html
Reference: ../urls.html
Result:    https://example.com/docs/urls.html
~~~

They should not be confused with ordinary dots inside filenames like **readme.md**.

The dot character is unreserved, so percent-encoded forms like **%2E** can exist. Some percent-encoding/dot-segment normalization processes may resolve equivalent representations of dots. However, **do not assume every proxy, URI parser, router, and filesystem normalizes in the same order**.

### 7.2. Encoded slash changes boundaries when decoded

~~~text
Raw path A: /files/a%2Fb
Raw path B: /files/a/b
~~~

If a network layer or router decodes **%2F** before route matching, the two strings may route similarly. If it keeps encoded slashes within one segment or rejects encoded slashes, the outcome differs. Behavior depends on the stack.

Applications should design stable URLs and check decode/normalize policies at **each layer**: client, proxy, web server, framework, and filesystem (if applicable).

### 7.3. Normalization does not mean “freely mutating the URL string”

You may consider normalizing:

- Hex digits in percent-encoding to a consistent case, e.g., **%2f → %2F**.
- Percent-encoded **unreserved** characters to their literal form when appropriate.
- Dot-segment removal per the standard algorithm in permitted contexts.

However, **do not arbitrarily decode reserved characters**:

~~~text
%2F  -> /    (can change segments)
%3F  -> ?    (can create a query)
%23  -> #    (can create a fragment)
%26  -> &    (can create a new query parameter)
~~~

Likewise, do not sort queries or merge duplicate parameters unless the API, signature scheme, or cache key defines that transformation as equivalent.

### 7.4. Double encoding and double decoding

When **%** is data to encode, we use **%25**. Therefore:

~~~text
Data value:        #
Encoded once:      %23
Encode % of "%23": %2523
~~~

If a system decodes **%2523** once, it gets **%23**, not **#**. Decoding a second time yields **#**. Unexpectedly decoding a string multiple times can change syntactic meaning, cause bugs, or introduce security vulnerabilities.

**Operational rule:** encode data in the right context where the URL is constructed, and decode at the proper receiving layer; avoid inconsistent chains such as “proxy decodes, framework decodes again, application decodes a third time.”

## 8. Java: reading raw path/query and decoded path/query

**java.net.URI** helps distinguish raw components from decoded components. Example:

~~~java
import java.net.URI;

public class RawUriDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://api.example.com/files/a%2Fb"
            + "?q=C%23%20HTTP#top"
        );

        System.out.println(uri.getRawPath());
        // /files/a%2Fb

        System.out.println(uri.getPath());
        // /files/a/b

        System.out.println(uri.getRawQuery());
        // q=C%23%20HTTP

        System.out.println(uri.getQuery());
        // q=C# HTTP

        System.out.println(uri.getRawFragment());
        // top
    }
}
~~~

Analyzing the output:

- **getRawPath()** and **getRawQuery()** keep percent-encoding in the URI.
- **getPath()** and **getQuery()** return strings decoded per the URI API.
- **getQuery()** does not automatically build a parameter map and is not a form decoder; **+** signs may be kept as-is.
- **getPath()** shows that **%2F** has been decoded to **/** in the returned string, whereas the raw path preserves the original boundary information.

When checking routing, URL signatures, or external data, do not convert raw path to decoded path and forget that new **/** characters may appear in the result.

### 8.1. Parsing key-value pairs from a raw query in Java

The snippet below illustrates handling *a simple form-style convention*, not a parser for every query syntax:

~~~java
import java.net.URI;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public class QueryPairsDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://example.com/search?q=a%26b&tag=C%2B%2B&tag=java"
        );

        String rawQuery = uri.getRawQuery();
        for (String pair : rawQuery.split("&", -1)) {
            int separator = pair.indexOf('=');
            boolean hasEquals = separator >= 0;
            String rawKey = hasEquals ? pair.substring(0, separator) : pair;
            String rawValue = hasEquals ? pair.substring(separator + 1) : "";

            String key = URLDecoder.decode(
                rawKey, StandardCharsets.UTF_8
            );
            String value = URLDecoder.decode(
                rawValue, StandardCharsets.UTF_8
            );

            System.out.println(key + " = " + value);
        }
    }
}
~~~

Output:

~~~text
q = a&b
tag = C++
tag = java
~~~

Why does this example work on this data?

- Splits on **raw &** before decoding **%26**.
- Uses only the **first raw =** to separate key and value.
- Decodes each part using **URLDecoder** per the form convention.
- Keeps both **tag** entries instead of merging or dropping duplicates.

In production, use your library or web framework's query parser and enforce limits on size, parameter count, charset, malformed escapes, and duplicate key rules.

### 8.2. Building a URI with the component constructor

Java provides a constructor accepting individual components to apply appropriate quoting:

~~~java
import java.net.URI;
import java.net.URISyntaxException;

public class BuildUriDemo {
    public static void main(String[] args) throws URISyntaxException {
        URI uri = new URI(
            "https",
            "api.example.com",
            "/search",
            "q=C# HTTP",
            null
        );

        System.out.println(uri.toASCIIString());
        // https://api.example.com/search?q=C%23%20HTTP
    }
}
~~~

This constructor accepts the **query component as a string**; it does not treat **q** and **C# HTTP** as independent key/value objects. Nor does it replace a form encoder if the server expects **+** for spaces. **Do not pass already percent-encoded components into a constructor designed to quote unencoded components**, because **%** will be quoted to **%25**, creating double encoding.

When a URI is already a valid raw string, **URI.create()** can parse it directly; when building from scratch, prefer a builder with dedicated APIs for path segments, query parameters, and charset if your library provides one.

### 8.3. URI.create does not send an HTTP request

Example:

~~~java
URI uri = URI.create(
    "https://example.com/search?q=C%23%20HTTP"
);
System.out.println(uri.getRawQuery()); // q=C%23%20HTTP
~~~

Manipulating URI strings alone creates no network connection. When invoking **java.net.http.HttpClient**, the library constructs the request from the URI plus method/headers/body; those remain distinct parts of the HTTP exchange.

## 9. Percent-encoding on the wire in HTTP/1.1, HTTP/2, and HTTP/3

Take the URL:

~~~text
https://api.example.com:8443/v1/search?q=C%23%20HTTP#examples
~~~

In HTTP/1.1 sent directly to an origin server, an example request is:

~~~http
GET /v1/search?q=C%23%20HTTP HTTP/1.1
Host: api.example.com:8443
Accept: application/json
~~~

Here:

1. **Path** is **/v1/search**.
2. **Raw query** is **q=C%23%20HTTP**.
3. Fragment **#examples** is not included in the HTTP request target.
4. The **GET** method and **Accept** header belong to HTTP semantics, distinct from URL percent-encoding.

With HTTP/2, the equivalent information is usually in pseudo-headers:

~~~http
:method: GET
:scheme: https
:authority: api.example.com:8443
:path: /v1/search?q=C%23%20HTTP
accept: application/json
~~~

HTTP/3 has similar pseudo-header semantics despite using a different transport protocol. Switching HTTP versions **does not turn a literal # data value into a fragment or vice versa**.

### Percent-encoding is not Content-Encoding

Do not confuse three concepts:

| Mechanism | Purpose | Examples |
|---|---|---|
| **Percent-encoding** | Represents data bytes inside a URI | **%23**, **%20**, **%C3%A0** |
| **Content-Type** and charset | Describes representation/body type and how to interpret it | **application/json**, **text/plain; charset=utf-8** |
| **Content-Encoding** | Encodes representation payload in HTTP, typically for compression | **gzip**, **br** when supported |

A request with query **q=C%23** can still send a JSON body or receive a gzip-compressed response. These mechanisms serve different purposes.

## 10. Impact on caching, request signatures, redirects, and content negotiation

### 10.1. HTTP caches distinguish target URIs

In HTTP caching, lookup keys are typically based on method and target URI, plus relevant variant conditions such as **Vary**.

~~~text
GET /search?q=a%26b
GET /search?q=a&b
~~~

The two target URIs contain different strings. An application using key=value queries may interpret them differently: the first has **q = "a&b"**; the second may have **q = "a"** and another parameter named **b**.

Do not let a cache merge distinct URIs just because a custom normalizer decodes all reserved characters. Even though **%7E** and **~** can be equivalent in URI syntax, that does not mean every cache, signature, or routing layer automatically applies the same normalization.

### 10.2. Query order and request signatures

In APIs with signed requests, the **canonical request** string may require a service-defined parameter order and encoding rule. Example:

~~~text
?tag=java&tag=http
?tag=http&tag=java
~~~

RFC 3986 **does not assert** that the two strings always have the same application meaning. If a client sorts queries, changes hex case in percent escapes, or decodes and re-encodes, the signature may fail to match.

Follow the **canonicalization rules documented by the target API**, rather than assuming from general syntax rules that every syntactic transformation is safe.

### 10.3. Redirect Location is also a URI reference

A server may return:

~~~http
HTTP/1.1 302 Found
Location: /search?q=C%23%20HTTP
Content-Length: 0
~~~

A client following the redirect resolves the URI reference from **Location** against the request's target URI and may send a new request to the result. **%23** stays data inside the query and does not become a fragment.

If the server sends **Location: /search?q=C# HTTP**, the raw **#** can open a fragment, changing the target URL; raw spaces also violate standard URI syntax.

### 10.4. Content negotiation does not replace URL encoding

A request can carry both an encoded query and representation-selection headers:

~~~http
GET /books?q=c%C3%A0%20ph%C3%AA HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi
~~~

The raw query passes the keyword, while **Accept** and **Accept-Language** state the client's representation preferences. The server may consider both URL and headers to return an appropriate representation. Encoding **does not guarantee** the server returns the desired language or format.

## 11. Security risks from inconsistent encoding/decoding

Percent-encoding is only a data representation; it is **not a security check**. An application handling externally supplied URLs needs consistent interpretation across client, reverse proxy, router, framework, and business code.

### 11.1. Validate URLs after parsing and resolving

If a backend accepts user-supplied URLs to fetch data, checking “does the URL string contain a trusted domain name” is insufficient.

~~~text
https://trusted.example@other.example/path
~~~

Here the actual host is **other.example**; the part before **@** can be userinfo. Likewise, percent-encoding and relative URLs can make host/path interpretation differ from a naive string check.

To prevent **SSRF** or out-of-policy redirects, parse URIs properly, resolve references if needed, and validate scheme/host/port as well as the resolved connection address against network policy. With redirects, validate **each destination URL after redirection**.

### 11.2. Canonicalization and sensitive paths

Paths may have representations containing **.**, **..**, **%2E**, **%2F**, or multiple layers of encoding. If a proxy authorizes against the raw URL while the backend decodes and maps to a filesystem path, the two layers can disagree on the target.

For file-serving or access-controlled routers:

1. Define a clear canonicalization and decoding policy.
2. Enforce authorization on the actual destination **after context-appropriate normalization**.
3. Never concatenate user-supplied paths onto a filesystem root and rely only on string checks.
4. Align how every layer handles encoded slashes, dot segments, and invalid values.

**URI.normalize()** or **URLDecoder.decode()** alone is not a “security filter” against path traversal; they have no knowledge of filesystem or application access boundaries.

### 11.3. Queries containing sensitive data

Passwords, access tokens, and secrets can appear in logs, browser history, monitoring, or be forwarded if placed in the query. **Percent-encoding them hides nothing**: anyone with the URL can decode it.

Paths are also frequently logged; moving secrets from query to path does not solve the issue. Use HTTPS, proper authentication/authorization mechanisms, appropriate headers, and sound log-management policies.

### 11.4. Raw and decoded logs should not be conflated

When debugging, it can help to compare:

~~~text
Raw path:      /files/a%2Fb
Decoded path:  /files/a/b
Raw query:     q=a%26b
Parsed q:      a&b
~~~

These are **four distinct views**. Overwriting everything with decoded strings and reusing them for request signing, cache keys, or routing destroys the original boundary information. When logging URLs, mask or omit sensitive details per policy.

## 12. Workflow for debugging a percent-encoding bug

If an API returns **400**, **404**, or unexpected filter results, check in order:

1. **Identify the final URL** the client intended to use, including scheme, authority, raw path, and raw query. Remember that base URLs and redirects can change the target.
2. **Identify the original user data** (in permitted environments) and the component it belongs in: a path segment, query key, query value, or a separate URI nested inside a parameter.
3. **Check which encoder is used:** URI percent-encoder, form encoder, or URI builder; is it encoding the entire URL or encoding data multiple times?
4. **Inspect the raw request target** at the client/proxy and see how the framework parses it into path variables/query parameters.
5. **Check charset and form rules:** UTF-8, **%20** vs. **+**, literal plus **%2B**, Unicode characters, and malformed percent escapes.
6. **Check decode and normalize order** in gateway/router/application if the bug involves encoded slashes, dot segments, or delimiters.
7. **Read the HTTP response in context:** status code, response headers, body, redirect Location, and cache policy; do not diagnose an encoding bug from a single status code alone.

### Comparison example using curl

Illustrative commands; the target URL uses a documentation domain:

~~~bash
curl -v 'https://example.com/search?q=C%23%20HTTP'
curl -v 'https://example.com/search?q=a%26b'
~~~

On Windows PowerShell, use **curl.exe** if **curl** is an alias for another command. Both tool and server may show the raw request target in debug output; be careful not to share cookies, tokens, or private data when posting logs.

### Which layer does the error belong to?

| Symptom | Possible explanation |
|---|---|
| Cannot resolve hostname | DNS/host, not query-value encoding |
| Connection refused or TLS handshake error | Scheme, port, connection, or TLS |
| HTTP **400 Bad Request** | Request or parameter rejected; could be encoding, validation, or other reasons |
| HTTP **404 Not Found** | Path/route/resource differs from expectation or server logic; check encoded slash |
| Search results miss text after **#** | **#** was not encoded in the query value |
| Search turns **+** into spaces | Server is using form decoding |
| Inconsistent cache results | Possibly raw URI/canonicalization/query/caching conditions |

Receiving a valid HTTP status generally indicates the request reached an HTTP component. Earlier DNS, TCP/QUIC, or TLS failures can prevent any HTTP response from the origin.

## 13. Exercises with answers

### Exercise 1 — Character groups

Classify **A**, **~**, **/**, **#**, **&**, **%** into unreserved, reserved, or percent-encoding introducer.

**Answer:** **A** and **~** are unreserved; **/** and **#** are gen-delims; **&** is a sub-delim; **%** introduces percent-encoding syntax.

### Exercise 2 — # in query

To send query parameter **q** with value **C#**, which URL is right under key=value convention?

~~~text
A. /search?q=C#
B. /search?q=C%23
~~~

**Answer:** **B**. In A, **#** opens the fragment; in B, **%23** represents the hash sign as query data.

### Exercise 3 — & as data

The true search value is **a&b**. Write the raw query in **q=value** form.

**Answer:** **q=a%26b**. Raw **&** typically separates parameter pairs; encoded **%26** belongs to the value.

### Exercise 4 — UTF-8 and Vietnamese

The value **cà phê** is placed in a query using **%20** for spaces. What is the raw value representation?

**Answer:** **c%C3%A0%20ph%C3%AA**. **à** corresponds to UTF-8 bytes **C3 A0**, **ê** is **C3 AA**.

### Exercise 5 — Plus sign in form encoding

An API uses a form decoder. To represent the value **C++**, should you use **q=C++** or **q=C%2B%2B**?

**Answer:** **q=C%2B%2B**. Raw **+** signs will be interpreted by a form decoder as spaces; **%2B** is a literal plus sign.

### Exercise 6 — Encoded slash in path

Compare raw path **/files/a%2Fb** and **/files/a/b**. Can we assert all servers route them identically?

**Answer:** **No.** The raw paths differ. One server may decode encoded slashes before routing, while another preserves or rejects them. Check the actual gateway/framework policy.

### Exercise 7 — Decode before or after splitting parameters?

Raw query is **q=a%26b&lang=vi**. Using the convention where **&** separates pairs and **=** splits key/value, explain the processing order.

**Answer:** Split the raw query on **&** first: **q=a%26b** and **lang=vi**; then decode values to get **q="a&b"** and **lang="vi"**. Decoding the whole query first would mistake **%26** for a delimiter.

### Exercise 8 — Double encoding

Why is **%2523** not yet **#** after a single percent-decode?

**Answer:** **%25** decodes to **%**, so **%2523** becomes **%23** after one decode. Only a second decode turns **%23** into **#**. Do not decode multiple times unexpectedly.

### Exercise 9 — Java URI raw/decoded

For URI **https://example.com/search?q=C%23%20HTTP**, what do **getRawQuery()** and **getQuery()** return?

**Answer:** **getRawQuery()** returns **q=C%23%20HTTP**; **getQuery()** returns **q=C# HTTP**. Do not use the decoded string to re-split arbitrarily on reserved characters.

### Exercise 10 — Are %20 and + always the same?

Compare **q=a%20b** and **q=a+b**. Can we conclude the two raw URIs are equivalent in every parser?

**Answer:** **No.** Under form decoding, both can yield **a b**; under general URI decoding, **+** may be preserved as a literal plus sign.

### Exercise 11 — HTTP request target

Given the URL:

~~~text
https://api.example.com:8443/books?q=C%23#summary
~~~

Write the request line and Host header for an HTTP/1.1 GET directly to the origin.

**Answer:**

~~~http
GET /books?q=C%23 HTTP/1.1
Host: api.example.com:8443
~~~

The **#summary** fragment does not appear in the request target.

### Exercise 12 — Query order and signature

An API uses canonical request signing. Can you change **?tag=java&tag=http** to **?tag=http&tag=java** and be sure the signature stays valid?

**Answer:** **No.** Follow the API's canonicalization contract. RFC 3986 does not guarantee that reordering parameters preserves semantics or signatures.

### Exercise 13 — Does percent-encoding hide secrets?

An application puts a token in the query in percent-encoded form. Can the token be considered secured from anyone reading the URL?

**Answer:** **No.** Percent-encoding is trivially reversible. URLs can appear in logs or history; proper credential transport and storage policies with HTTPS are required.

### Exercise 14 — Reserved characters in query

Does RFC 3986 syntax forbid all **/** and **?** characters inside a query?

**Answer:** **No.** A query per RFC may contain those characters. However, applications can have their own query parameter rules, so encode appropriately when they are data to avoid ambiguity or when required by the API contract.

### Exercise 15 — Literal percent sign

A user searches for **50%**. How should a raw query in **q=value** form represent **%**?

**Answer:** **q=50%25**. The percent-encoding of the **%** byte is **%25**.

## 14. Summary

~~~text
Reserved char    -> can be URL syntax or data
Unreserved char  -> can normally stay as-is in URI
% char           -> introduces %HH percent-encoding
Unicode          -> convert to UTF-8 bytes before %HH

Building a URL:
  Identify component -> Encode data per context -> Assemble valid URI

Reading a URL:
  Parse URI -> Get raw component -> Split per appropriate structure
            -> Decode each part using the right convention
~~~

**Percent-encoding protects URL syntactic boundaries, not data confidentiality.** **/** can separate path segments, **?** opens the query, **#** opens the fragment, and **&** and **=** are commonly used by applications for query parameter pairs. When they are **data**, represent them according to context so client and server do not misinterpret the request target.

In real HTTP systems, distinguish **raw URI** from **decoded values**, **URI percent-encoding** from **form encoding**, and **URL encoding** from HTTP body **Content-Encoding**. When encountering 400, 404, wrong cache results, or mismatched request signatures, check the final URI, encode/decode order, and proxy/router rules before concluding the bug lies in method, status, or business logic.

### References

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): Section 2 on characters and percent-encoding, Section 3 on URI structure, Section 6 on normalization.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, method, response, and redirection.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target and Host.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): **:path** pseudo-header.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache key, Vary, and HTTP caching rules.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URL parsing and form-urlencoded serialization in web environments.
- [Java SE API — URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): raw and decoded components, constructors.
- [Java SE API — URLEncoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLEncoder.html) and [URLDecoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLDecoder.html): HTML form encoder/decoder.
