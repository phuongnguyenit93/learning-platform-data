# Percent-Encoding, Unicode, and Special Characters

## 1. Why Does URI Design Need to Care About Encoding?

In the `INTEGRATION_API_REST` module, the URI is part of the contract between the client, API gateway, and service. An API with well-chosen resource names can still receive corrupted data if clients concatenate strings directly, the server decodes twice, or intermediaries interpret characters differently.

Suppose a user searches for products with the phrase:

```text
cà phê + trà
```

Concatenating this phrase directly into a URL does not produce a transmission representation with a clear contract:

```text
https://api.example.test/products?q=cà phê + trà
```

Spaces must be represented properly; `+` can be interpreted as a space by form-style decoders. For values containing `&`, bugs can even alter the number of query parameters.

A URI using the `%20` space convention can be constructed as:

```text
https://api.example.test/products?q=c%C3%A0%20ph%C3%AA%20%2B%20tr%C3%A0
```

Once the HTTP layer properly decodes the query component as UTF-8, the application receives `cà phê + trà` intact.

After this lesson, learners will be able to:

- Distinguish URI structure from the data carried inside each component.
- Explain byte-based percent-encoding and how Unicode is represented via UTF-8.
- Handle spaces, plus signs, delimiters, and already-encoded data properly.
- Use URI-building tools in Java/Spring without string concatenation or double decoding.
- Establish consistent URI rules for routing, caching, request signing, and resource authorization.

## 2. Separate URI Structure Before Encoding Data

Consider the URI:

```text
https://api.example.test/products/P123?name=green%20tea&limit=20#details
```

| Component | Value in example | Role |
| --- | --- | --- |
| Scheme | `https` | How to access the resource |
| Authority | `api.example.test` | Host and optional authority info |
| Path | `/products/P123` | Identifies the resource within the server's namespace |
| Query | `name=green%20tea&limit=20` | Query data per the API contract |
| Fragment | `details` | Client-side reference; not sent in a standard HTTP request-target |

In the API above, `/` separates path segments, `&` separates query pairs, and `=` separates names from values. The `key=value&key=value` convention belongs to how the API interprets the query; generic URI syntax does not itself mandate that queries be parameter maps.

When `&` is part of a product name, it must stay in its role as data:

```text
Value to search: tea & milk
URI: /products?q=tea%20%26%20milk
```

If concatenated as `/products?q=tea & milk`, the query parser may interpret `&` as starting another parameter.

The proper design pipeline is:

```text
Business data
    → choose path segment, query name, or query value
    → encode data according to that component
    → assemble into a URI using a library
```

Never encode the entire URL string as a single value: doing so turns structural delimiters you need to keep—such as `:` and `/`—into encoded data.

## 3. Percent-Encoding Represents Bytes, Not Characters Directly

A percent-encoded unit has the form:

```text
%HH
```

`HH` is two hexadecimal digits representing one byte. For example, byte `0x20` is written `%20`. Both `%2F` and `%2f` represent the same byte, though uppercase hex digits should be emitted for consistent output.

For Unicode text in a UTF-8 API contract, there are two steps:

1. Convert the character into one or more UTF-8 bytes.
2. Represent bytes requiring encoding as `%HH`.

| Data | UTF-8 bytes | Percent-encoded representation |
| --- | --- | --- |
| Space | `20` | `%20` |
| `+` | `2B` | `%2B` |
| `%` | `25` | `%25` |
| `à` | `C3 A0` | `%C3%A0` |
| `ê` | `C3 AA` | `%C3%AA` |
| `đ` | `C4 91` | `%C4%91` |
| `😀` | `F0 9F 98 80` | `%F0%9F%98%80` |

Because `à` is encoded in UTF-8 as two bytes, the result is `%C3%A0`. Writing `%E0` is not a valid UTF-8 representation of this character; never take a Unicode code point and stick it directly after `%`.

Full example:

```text
Data:  cà phê
UTF-8: 63 C3 A0 20 70 68 C3 AA
URI:   c%C3%A0%20ph%C3%AA
```

The ASCII characters `c`, `p`, and `h` remain unencoded because they are allowed directly in this position.

### 3.1. Unreserved Character Group

The unreserved set consists of:

```text
A-Z  a-z  0-9  -  .  _  ~
```

These are normally left unencoded when generating URIs. Under URI normalization rules, an encoded or unencoded unreserved character can be equivalent representations, such as `%7E` and `~`.

That does not guarantee every deployed gateway, cache, or application uses the same storage key. APIs should emit one canonical representation rather than letting clients freely generate multiple variants.

### 3.2. Reserved Character Group

Reserved characters consist of:

```text
: / ? # [ ] @ ! $ & ' ( ) * + , ; =
```

Do not apply a blanket "always keep" or "always encode" rule to the whole group. The decision depends on the URI component and whether the character carries structural meaning or data meaning.

For example:

- `/` separates path segments in `/orders/42/items`.
- `%2F` can represent a `/` belonging to a segment's data, though encoded-slash handling depends on the gateway, server, and router.
- `&` separates parameters in typical query contracts.
- `%26` keeps `&` inside a query value.
- `#` starts the fragment when parsing a URL; `%23` keeps the hash mark as data.

`%` itself introduces percent-encoding and is not in the reserved list above. To pass a literal percent sign as data, use `%25`.

## 4. Paths and Queries Have Different Edge Cases

### 4.1. Path Segments and Slashes

With the contract:

```http
GET /products/{productId}
```

ID `P123` fits directly in a single segment:

```text
/products/P123
```

If an external ID is `A/B`, direct concatenation produces:

```text
/products/A/B
```

The router sees two segments after `products`; that may be a different route from a resource with intact ID `A/B`.

Encoding it as `/products/A%2FB` expresses the intent to keep the slash as data. However, this does not guarantee end-to-end support: an intermediate layer may reject encoded slashes, leave them untouched, or decode them before routing. Never design arbitrary IDs containing `/` and assume all infrastructure handles them identically.

For new APIs, a simple choice is using stable public IDs from a transport-friendly character set, such as `P123` or UUIDs, and storing external codes in a separate data field. If IDs containing delimiter characters are unavoidable, explicitly define support and test the entire gateway–server–router chain.

### 4.2. Query Values and Delimiter Characters

Suppose you need to search for a code with value:

```text
A&B=1
```

A proper query representation is:

```text
/products?externalCode=A%26B%3D1
```

After parsing and decoding the value, the API receives a single `externalCode` parameter with content `A&B=1`.

A query parser must never turn `%26` inside a value into a new parameter delimiter by decoding the entire string first and then splitting on `&`.

### 4.3. Fragments and Hash Marks

These two URLs have different meanings:

```text
/products?q=C#
/products?q=C%23
```

In the first URL, everything after `#` belongs to the fragment; the server never receives the hash mark as part of `q`. In the second URL, the API receives `q` as `C#` after decoding.

Never use fragments to send filters, pagination tokens, or identifiers that the server must process.

## 5. Distinguishing `%20`, `+`, and `%2B`

This is a common source of bugs when integrating Java, browsers, and API gateways.

- In general URI syntax, `+` does not default to meaning a space.
- In `application/x-www-form-urlencoded` encoding, spaces are typically represented by `+`, and a literal plus sign is represented by `%2B`.
- Many frameworks also apply form-style decoding to query parameters. Consequently, sending a raw `+` in a query can lose literal plus signs.

| Business value | Query using `%20` convention | Query using form convention |
| --- | --- | --- |
| `red tea` | `q=red%20tea` | `q=red+tea` |
| `red+tea` | `q=red%2Btea` | `q=red%2Btea` |
| `C++` | `q=C%2B%2B` | `q=C%2B%2B` |

To ensure an API receives `C++`, the unambiguous way to transmit literal plus signs as data is:

```text
/products?q=C%2B%2B
```

Do not apply the `+ → space` rule to paths in general. For example, the plus signs in `/tags/C++` do not automatically mean two spaces under path syntax.

API contracts should state query interpretation rules and charset clearly. Clients should use libraries compatible with that contract, especially when working with request signatures or external systems.

## 6. Unicode: Wire Representation vs. Business Rules

### 6.1. Standardize on UTF-8

A REST API contract should specify UTF-8 for text data in paths and queries. Percent-encoding alone only describes bytes; recovering text requires knowing how to interpret those bytes.

For example, `%C3%A0` becomes `à` only when interpreted properly as UTF-8. Decoding those bytes with the wrong charset can produce garbled text such as `Ã `.

A `Content-Type: application/json` header describes the body payload, not how proxies and servers decode the URI. URI handling configuration and client contracts still must agree.

Some tools display Unicode characters in URLs for readability and convert them automatically on the wire. Never rely on address-bar appearance to infer what actually crossed the wire; when debugging, distinguish the raw request-target from decoded application parameters.

### 6.2. Visually Identical Strings Can Have Different Unicode Code Sequences

The word `café` can be represented as:

```text
Precomposed form: c a f U+00E9
Decomposed form:  c a f U+0065 U+0301
```

Two strings can look identical yet have different UTF-8 bytes:

```text
Precomposed form: caf%C3%A9
Decomposed form:  cafe%CC%81
```

Percent-encoding does not normalize Unicode. If resources are identified by Unicode slugs, the API must define how slugs are compared, stored, and generated. Choosing NFC for a class of text data is possible, provided it is an explicitly published business decision.

Never normalize every input string blindly. Signatures, tokens, opaque keys, or externally issued IDs may require preserving exact bytes or characters per their own contract.

### 6.3. Example of Intentional Normalization in Java

```java
import java.text.Normalizer;

String decomposed = "cafe\u0301";
String normalized = Normalizer.normalize(
        decomposed,
        Normalizer.Form.NFC
);

System.out.println(normalized.equals("caf\u00E9")); // true
```

Apply this processing only where the data contract allows it. Unicode normalization and percent-encoding serve different purposes: one determines canonical text form, while the other encodes bytes into a URI.

### 6.4. Unicode Domain Names Are a Separate Concern

Rules for internationalized hostnames differ from path and query encoding. Never take a hostname with diacritics and percent-encode the whole string to form a domain name. Hostname handling requires IDN-aware tooling; for typical APIs, use a stable ASCII hostname and handle Unicode in resource data.

## 7. Encode and Decode Only at Defined Boundaries

### 7.1. Double Encoding

Suppose the business value is `cà`:

```text
Original value:         cà
First UTF-8 encoding:   c%C3%A0
Encoding that again:    c%25C3%25A0
```

On the second pass, `%` characters are treated as data and converted to `%25`. A server decoding once receives the string `c%C3%A0`, not `cà`.

This bug commonly occurs when a client manually percent-encodes a value and then passes the result to a URI builder that also performs encoding.

An easy-to-maintain rule is passing raw data to the builder and letting the builder handle component-level encoding. If a library API has a mode for already-encoded URIs, understand that mode thoroughly; never mix raw and encoded data in the same variable without a clear convention.

### 7.2. Double Decoding

Consider the string:

```text
%252F
```

Decoding once yields `%2F`; decoding a second time yields `/`. If the authorization layer and routing layer see two different forms, the application may authorize one resource while accessing another.

In Spring MVC, standard `@RequestParam` values have already been processed from the request by the servlet/framework stack. Do not habitually call `URLDecoder.decode()` again on those values.

For example, if a client wants to pass the literal string `%2F`, the query value can be `%252F`. The application must preserve `%2F` after query decoding rather than turning it into a slash.

URI parsing should distinguish structure before decoding each component's data. In a multi-layer system, clarify which form is used for routing, signature verification, and access control checks.

## 8. Building URIs Safely in Java/Spring

### 8.1. Pass Raw Values Through URI Templates

The following example uses Spring Web's `UriComponentsBuilder`. The code configures encoding on the template before expanding variables so reserved characters inside variable values are treated as data.

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Map;

import org.springframework.web.util.UriComponentsBuilder;

public class ProductUriExample {
    public static void main(String[] args) {
        String productId = "P+123";
        String query = "cà phê + trà";

        URI uri = UriComponentsBuilder
                .fromUriString("https://api.example.test")
                .pathSegment("products", "{productId}")
                .queryParam("q", "{q}")
                .encode(StandardCharsets.UTF_8)
                .buildAndExpand(Map.of(
                        "productId", productId,
                        "q", query
                ))
                .toUri();

        System.out.println(uri.toASCIIString());
    }
}
```

Expected output:

```text
https://api.example.test/products/P%2B123?q=c%C3%A0%20ph%C3%AA%20%2B%20tr%C3%A0
```

Key practices to maintain in this usage:

- `productId` and `query` are raw data strings.
- `pathSegment()` enforces segment boundaries instead of concatenating the ID into the path as a string.
- Untrusted values are passed as template variables; they are never interpolated directly into the template string.
- Calling `encode()` on the builder before `buildAndExpand()` is intentional in this example. Encoding already-expanded components can leave reserved characters unencoded if they are valid within that component.
- If an HTTP client consumes the URI next, use an overload accepting the constructed `URI` or clarify who is responsible for encoding to avoid double encoding.

This demonstrates the URI construction mechanism. In an actual resource contract, add `q` to a detail route only if it has business meaning there; searching a product list normally uses `/products?q=...`.

### 8.2. Do Not Use `URLEncoder` as a Universal URI Component Encoder

`java.net.URLEncoder` implements `application/x-www-form-urlencoded` encoding. It is useful when a contract requires that format, but it is not a general-purpose path encoder.

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String encoded = URLEncoder.encode(
        "cà phê + trà",
        StandardCharsets.UTF_8
);

// c%C3%A0+ph%C3%AA+%2B+tr%C3%A0
```

Unencoded `+` characters in the output represent spaces under form rules; `%2B` represents a literal plus sign. Using that result as a path segment while expecting `+` to mean spaces will corrupt the data.

Never bulk-patch strings by replacing all plus signs or all `%` characters after building a URL. Pick the right tool and contract when constructing the URI.

### 8.3. Controllers Receive Already-Processed Values

The following snippet illustrates a Spring MVC controller; `catalog` and `ProductSummary` are application domain components:

```java
@GetMapping("/products")
public List<ProductSummary> findProducts(@RequestParam String q) {
    // q is the parameter value already parsed and decoded by the framework.
    // For example: "cà phê + trà".
    return catalog.search(q);
}
```

Do not add `URLDecoder.decode(q, ...)` inside this method just to "support Vietnamese." If Vietnamese text arrives corrupted, inspect the charset, the actual wire request, and how the client builds the URI before adding another decode pass.

## 9. Error Contracts and Multi-Layer Safety

### 9.1. Malformed Input

Cases that require explicit handling include:

| Input | Problem |
| --- | --- |
| `%` | Missing two hex digits |
| `%2` | Missing one hex digit |
| `%GG` | Contains non-hex characters |
| `%C3%28` | Bytes do not form a valid UTF-8 sequence |
| `%00` | NUL byte; inappropriate for typical text/ID contracts |
| `%0D%0A` | CR/LF; inappropriate for data entering headers or log contexts |

An API contract may choose `400 Bad Request` for invalid URIs or values. However, gateways or HTTP servers can reject requests before the controller runs. Thus, edge error responses may not share the application's standard error JSON; documentation should reflect real deployment behavior.

Never silently replace invalid UTF-8 with replacement characters and use the result as an identifier if the contract requires exact matching. Explicit rejection prevents distinct malformed inputs from collapsing into an unintended ID.

### 9.2. Path Traversal and Inconsistent Interpretation

Segments `.` and `..` carry special meaning in path resolution. Encoded variants like `%2E%2E` or multiply encoded data may be normalized differently across layers.

For standard resource APIs, specify that IDs disallow dot-segments, slashes, backslashes, and control characters when they carry no business meaning. Apply checks to the identifier form the application actually uses, and align behavior with the gateway and router.

Never map an arbitrary path variable directly to a filesystem path. If an API serves documents, use the document ID to look up metadata and permissions rather than treating the URI as a filesystem path.

Percent-encoding enables transmitting data in a URI; it does not make data trustworthy and never replaces authentication, authorization, input validation, or injection defenses.

### 9.3. Caching and Signatures Need Consistent Representations

A URI can have multiple spellings regarding encoding or query ordering. For example:

```text
/products?q=green%20tea
/products?q=green+tea
```

Both queries may yield the same value in a form-style parser, yet they remain two distinct request-target strings. Caches or request-signing schemes may treat them differently.

If an API uses request signing, canonicalization rules must specify encoding, parameter ordering, repeated parameters, spaces, and accepted Unicode forms. Never decode and re-encode a signed URL unless the protocol specifies it.

Similarly, opaque IDs or idempotency keys should not be transformed arbitrarily. Transmit keys in their contracted location, such as headers, and preserve their exact semantics.

## 10. Designing Integration-Friendly URI Contracts

For a product search API, you can publish rules like:

```text
Resource: GET /products
Parameter: q, UTF-8 search string
Spaces emitted by client: %20
Plus signs in data: %2B
Delimiter characters in data: percent-encoded per position
Value of q at controller: parsed and decoded text
Malformed encoding input: rejected per gateway/server/API policy
```

In OpenAPI, document `q` as a query parameter and publish the serialization style supported by the API. The human-readable example value can be `cà phê + trà`; the illustrative wire URI must preserve that exact value.

If a tool has an option allowing reserved characters in queries, do not enable it blindly: leaving `&` or `#` unencoded can break URL parsing. Verify how the tool serializes values and what the server receives.

When returning `Location`, pagination links, or resource URLs, the server should use a URI builder with the same encoding rules. Clients should consume server-returned links per the contract instead of decoding full links and reassembling them manually.

With pagination cursors, tokens should be treated as opaque data. Clients do not need to understand the token's contents; they simply place the exact token into the proper URI component using an appropriate builder.

## 11. Scenarios to Verify During Integration

The scenarios below help confirm whether an API preserves data across clients, proxies, and servers. These are expected outcomes for hands-on verification, not claims that the example code was executed in a specific runtime.

| Raw data | Illustrative query representation | Expected value at application |
| --- | --- | --- |
| `cà phê` | `q=c%C3%A0%20ph%C3%AA` | `cà phê` |
| `C++` | `q=C%2B%2B` | `C++` |
| `tea & milk` | `q=tea%20%26%20milk` | `tea & milk` |
| `A=B` | `q=A%3DB` | `A=B` |
| `C#` | `q=C%23` | `C#` |
| `100%` | `q=100%25` | `100%` |
| Literal string `%2F` | `q=%252F` | `%2F`, not `/` |
| `😀` | `q=%F0%9F%98%80` | `😀` |

In addition to success cases, verify:

- At which layer malformed percent-encoding and invalid UTF-8 are rejected.
- Whether IDs with encoded slashes are supported per contract or explicitly rejected.
- Whether two equivalent Unicode forms are handled according to business policy.
- Whether repeated parameters like `q=a&q=b` are accepted or rejected, without layers picking different values during validation versus handling.
- That signed URLs, pagination links, and cache keys are not altered outside published rules.

When comparing results, record both the URI sent on the wire and the value received by the controller. Inspecting only the decoded value can miss gateway bugs or URI construction errors. Inspecting only the encoded string can miss charset bugs or double decoding in the application.

## 12. Takeaways in Practice

Percent-encoding puts bytes into a URI via `%HH`. For text, standardize on UTF-8; for each value, determine whether it belongs to a path segment or query before encoding.

Delimiters should keep their structural role only where the contract defines them. Literal plus signs must remain distinct from spaces; hash marks belonging to data must not be interpreted as fragments. Raw data should go through a URI builder with clear responsibility, while the server must avoid double decoding.

A sound REST API contract also defines how to handle Unicode, identifiers with special characters, malformed URIs, and representations used for caching or signing. These rules ensure clients and servers consistently access the right resource with the exact intended data.
