# Distinguishing Encoded URIs from Values That Need Encoding

In service integration applications, HTTP clients frequently place product codes, search keywords, transaction IDs, or filters into URI paths and queries. A very easy mistake to make is **passing an already percent-encoded value into an API expecting a raw value**, or **passing a raw value where a complete, syntactically encoded URI is required**. The request might still traverse the network, yet the target API receives a different parameter than intended, returns `404`, fails signature verification, or routes incorrectly.

This lesson belongs to the **URIs and Parameters** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. We will clearly define the boundary between business data and URI structure; practice with Java 21 `URI`, `URLEncoder`, and JDK `HttpClient`; use URI builders with Spring Framework 6.1 `RestClient`/`WebClient` on Spring Boot 3.3; and test cases where networks, gateways, or parsers interpret URIs differently.

## 1. URI Structure Differs from Values to Be Passed

Consider the HTTP request:

```http
GET /v1/items/ABC-123?region=hn&include=warehouse HTTP/1.1
Host: inventory.example.com
Accept: application/json
```

A URI has the general structure:

```text
scheme://authority/path?query#fragment

https://inventory.example.com/v1/items/ABC-123?region=hn&include=warehouse
^^^^^   ^^^^^^^^^^^^^^^^^^^^^ ^^^^^^^^^^^^^^^^^ ^^^^^^^^^^^^^^^^^^^^^^^^^^^
scheme          authority              path                  query
```

The characters `:`, `/`, `?`, and `#` play structural roles. Many APIs use `&` to separate query parameters and `=` to separate names from values. However, that is a common **query parameter parsing convention**, not a requirement that every query in a URI must be expressed as `key=value` pairs.

Suppose a partner's SKU is `AB/12`, where `/` **is part of the SKU content**:

```text
Raw value:         AB/12
Direct join:       /v1/items/AB/12    ← often interpreted as two path segments
Encoded as a
single segment:    /v1/items/AB%2F12  ← the / belongs to the value of {sku}
```

Conversely, if the API specifies `/v1/category/{category}/items/{item}`, the `/` between the two variables belongs to **path structure** and must not be turned into `%2F`. Therefore, no single “encode the whole URL” operation is always right. You must know whether each character is acting as a **delimiter** or as **data**.

## 2. Three Forms to Distinguish: Raw Value, Encoded Component, and Complete URI

| Form | Example | Meaning | How to handle |
|---|---|---|---|
| **Raw value** | `a/b` | Business data containing an actual `/` | Pass into URI template variables / URI builder to encode |
| **Encoded component** | `a%2Fb` | A percent-encoded representation of `a/b` within a single component | Use only with APIs whose contract accepts an encoded component |
| **Complete constructed URI** | `https://api.example.com/items/a%2Fb` | URI already having scheme, host, path, and required escapes | Pass to APIs accepting `URI`; do not re-encode the whole string |

You cannot infer the state of data just by looking for `%`. The string `a%2Fb` could be:

- An encoded URI component representing the raw data `a/b`.
- **The raw value itself** of a product code consisting of the five characters `a`, `%`, `2`, `F`, `b`.

These two meanings produce two different URIs:

```text
Raw SKU "a/b"   → encode component → "a%2Fb"
Raw SKU "a%2Fb" → encode component → "a%252Fb"
                                         ^^^
                                the % character became %25
```

This is **double encoding** when the first case gets encoded a second time, yet it is the exact right result when the input value genuinely contains the characters `%2F`. Therefore, you should not automatically `decode` a string before passing it to a URI builder to “fix” the data: doing so can corrupt real product codes.

### Percent-Encoding Encodes Bytes, Not Arbitrary Character Replacements

Percent-encoding represents a byte as `%HH`, where `HH` is two hexadecimal digits. For Unicode data, URIs typically encode **UTF-8 bytes**:

```text
Raw value:   cà phê
UTF-8:       63 C3 A0 20 70 68 C3 AA
Encoded:     c%C3%A0%20ph%C3%AA
```

The RFC 3986 **unreserved** character set consists of ASCII letters, digits, `-`, `.`, `_`, and `~`. Characters such as `/`, `?`, `#`, `&`, `=`, and `+` can carry special meaning depending on component position or API convention. When they are data, encode them appropriately for the component.

**Encoding is not security encryption.** Recipients can decode `%2F` back to `/`; URIs can also be stored in proxies, logs, traces, and observability systems. Do not place tokens, passwords, or sensitive data into queries or paths just because they are percent-encoded.

## 3. Same Value, Different Encoding by Position

| Raw value | Position / interpretation | Appropriate representation | Consequence if mishandled |
|---|---|---|---|
| `a/b` | **One** path segment | `a%2Fb` | Unintended extra path segment |
| `a/b` | Structure with **two** path segments | `a/b` | Wrong route if `/` is encoded as data |
| `C++ & Java` | A query value via component percent-encoding | `C%2B%2B%20%26%20Java` | `&` splits parameters; `+` may become a space |
| `C++ & Java` | A query value via form encoding | `C%2B%2B+%26+Java` | Confuses `+` with a literal plus sign |
| `a%2Fb` | A raw value with a literal percent sign | `a%252Fb` | Accidentally decodes the original value |
| `a=b&x=y` | A single query value | `a%3Db%26x%3Dy` | Confuses data with `=` and `&` delimiters |
| `red#blue?` | A strictly encoded path segment | `red%23blue%3F` | `#` starts a fragment; `?` starts a query |
| `cà phê` | UTF-8 Unicode text | `c%C3%A0%20ph%C3%AA` | Charset errors or data loss |

### The `+` Sign and Spaces in Queries

Under generic URI syntax, `+` does not inherently mean a space. However, the `application/x-www-form-urlencoded` convention uses `+` to represent a space, and many web framework query parsers follow that convention:

```text
Raw:               C++ & Java
RFC 3986 component C%2B%2B%20%26%20Java
Form-url-encoded:  C%2B%2B+%26+Java
```

In both approaches, a **literal** plus sign must become `%2B`. With a parser using form rules, the string `?q=C++` risks being interpreted as a value with two spaces. Verify the target API specification, especially when computing HMAC signatures, defining canonical URIs, or using queries as cache keys.

## 4. Java 21: `URI.create` vs. Component Constructors

`java.net.URI` preserves URI structure and provides both **raw** and **decoded** accessors.

### 4.1. When Input Is a Complete URI String

```java
import java.net.URI;

URI uri = URI.create(
        "https://api.example.com/v1/items/a%2Fb?q=C%2B%2B");

System.out.println(uri.getRawPath());   // /v1/items/a%2Fb
System.out.println(uri.getPath());      // /v1/items/a/b
System.out.println(uri.getRawQuery());  // q=C%2B%2B
System.out.println(uri.getQuery());     // q=C++
```

`URI.create(String)` **parses an existing string**; it does not automatically encode raw values. If the string contains unescaped spaces, the API may throw `IllegalArgumentException`. Nor does it know that `/` inside an SKU should be preserved as data.

`getRawPath()` and `getRawQuery()` preserve percent escapes; `getPath()` and `getQuery()` return decoded forms. **Do not call `getQuery()` and then split on `&`** to parse query parameters. For example:

```text
Raw query:        q=a%26b&page=2
True meaning:     q="a&b", page="2"
Decoded first:    q=a&b&page=2
Split now:        q="a", b="", page="2"  ← wrong
```

When parsing key–value queries, split pairs on the raw form first and then decode names/values individually according to the right convention, or use an appropriate query parameter library.

### 4.2. When Calling the Component Constructor with Unencoded Components

```java
import java.net.URI;

URI uri = new URI(
        "https",
        "api.example.com",
        "/v1/items/a%2Fb",
        "q=C%2B%2B",
        null);

System.out.println(uri.getRawPath());   // /v1/items/a%252Fb
System.out.println(uri.getRawQuery());  // q=C%252B%252B
```

The multi-argument constructor `URI(scheme, authority, path, query, fragment)` treats components as **unencoded (not yet percent-encoded) inputs**; hence `%` is quoted as `%25`. This result is right if `%2F` truly belongs to the raw SKU, but wrong if you accidentally passed an encoded component.

Rule:

- Have a **complete encoded URI string** → parse with `URI.create(...)`, checking its origin and destination before sending.
- Have **raw values** → encode each component at the URI-building step, or use a URI template/builder.
- Have **an encoded component** → use only at APIs whose contract expects an encoded component; avoid mixing with raw input.

### 4.3. Do Not Use `URLDecoder` for Entire URIs or Arbitrary Paths

`java.net.URLEncoder`/`URLDecoder` serves the **HTML form encoding** convention, which treats `+` as a space. By contrast, `URI.getPath()` decodes percent-escapes without automatically treating `+` as a space. Calling `URLDecoder.decode(...)` on an entire URI or a path containing a literal plus sign can corrupt the data.

The string `a%252Fb` after one percent-escape decode becomes `a%2Fb`. After a second decode, it becomes `a/b`. Do not write a loop that “decodes until no `%` remains”: it can easily turn valid data into a path separator or create vulnerabilities when proxy and backend layers decode differently.

## 5. Java 21: Building URIs from Raw Values

### 5.1. Use `URLEncoder` Only When the Contract Expects Form/Query Encoding

If the target API uses form/query conventions, encode the **values** while keeping the structural delimiters of the query intact:

```java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String rawKeyword = "C++ & Java";
String encodedKeyword =
        URLEncoder.encode(rawKeyword, StandardCharsets.UTF_8);
// C%2B%2B+%26+Java

URI requestUri = URI.create(
        "https://inventory.example.com/v1/search?q=" + encodedKeyword);
```

Do not use `URLEncoder` as a general-purpose path encoder:

```java
String encoded = URLEncoder.encode(
        "red blue", StandardCharsets.UTF_8);
// red+blue

// Suitable for query/form parsers that treat + as space.
// In a path, + may be a literal plus sign, not a space.
```

Also never pass an entire URI such as `https://api.example.com/v1/items?q=a` into `URLEncoder.encode(...)`: `:`, `/`, `?`, and `=` will be encoded as data inside **one** form field.

### 5.2. Strict Component Encoding via UTF-8 Bytes

If working in plain Java and requiring RFC 3986 percent-encoding at the component level, you can define a helper that takes a **raw component**, keeps unreserved characters, and encodes the remaining UTF-8 bytes:

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Objects;

public final class InventoryUris {
    private static final String HEX = "0123456789ABCDEF";

    private InventoryUris() {}

    public static String encodeComponent(String raw) {
        Objects.requireNonNull(raw, "raw");
        StringBuilder out = new StringBuilder();

        for (byte value : raw.getBytes(StandardCharsets.UTF_8)) {
            int c = value & 0xff;
            boolean unreserved =
                    (c >= 'A' && c <= 'Z') ||
                    (c >= 'a' && c <= 'z') ||
                    (c >= '0' && c <= '9') ||
                    c == '-' || c == '.' || c == '_' || c == '~';

            if (unreserved) {
                out.append((char) c);
            } else {
                out.append('%')
                   .append(HEX.charAt(c >>> 4))
                   .append(HEX.charAt(c & 15));
            }
        }
        return out.toString();
    }

    public static URI stockUri(String rawSku, String rawRegion) {
        return URI.create(
                "https://inventory.example.com/v1/items/" +
                encodeComponent(rawSku) +
                "?region=" + encodeComponent(rawRegion));
    }
}
```

Example:

```java
URI uri = InventoryUris.stockUri("AB/12", "Hồ Chí Minh");

System.out.println(uri.getRawPath());
// /v1/items/AB%2F12

System.out.println(uri.getRawQuery());
// region=H%E1%BB%93%20Ch%C3%AD%20Minh
```

The helper above is intended for **a single data component**, not for accepting an arbitrary full URL, host, or path. If an API uses a custom canonical encoding scheme, follow that exact contract. Built-in URI builder libraries are usually more convenient when requests have many parameters.

### 5.3. Passing the Constructed URI to JDK HttpClient

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

URI uri = InventoryUris.stockUri("AB/12", "Hồ Chí Minh");

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(3))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());
```

`HttpRequest.newBuilder(URI)` accepts an already complete URI; do not call encode again. Timeouts, headers, response handling, authentication, and retries are HTTP client policies independent of encoding. When retrying, build the URI consistently from the **same raw data**; avoid feeding the encoded output from a previous attempt back into a URI builder.

## 6. Spring Framework 6.1: URI Templates Protect Parameter Semantics

Spring Framework 6.1 provides `UriComponentsBuilder` and `UriBuilderFactory` to separate the **URI structural template** from **variable values**. These work with `RestClient` or `WebClient`; a Spring Boot 3.3 application can provide builders already configured with customizers and system settings.

### 6.1. Encode the Template **Before** Expanding Variables

SKU `AB/12` is data for **one** path segment:

```java
import java.net.URI;
import org.springframework.web.util.UriComponentsBuilder;

URI uri = UriComponentsBuilder
        .fromUriString("https://inventory.example.com")
        .path("/v1/items/{sku}")
        .encode()
        .buildAndExpand("AB/12")
        .toUri();

System.out.println(uri.getRawPath());
// /v1/items/AB%2F12
```

Order matters: calling `encode()` **on the builder before expanding** encodes the template and strictly encodes variable values, including reserved characters. Do not assume the following two forms are equivalent:

```java
// Encode variables before assembling the complete URI structure:
URI oneSegment = UriComponentsBuilder
        .fromUriString("https://inventory.example.com")
        .path("/v1/items/{sku}")
        .encode()
        .buildAndExpand("AB/12")
        .toUri();

// Expand first, then encode the URI components:
// '/' which is valid in a path may be preserved.
URI twoSegments = UriComponentsBuilder
        .fromUriString("https://inventory.example.com")
        .path("/v1/items/{sku}")
        .buildAndExpand("AB/12")
        .encode()
        .toUri();
```

`UriComponentsBuilder.encode()` and `UriComponents.encode()` serve different roles. If a variable represents **an opaque value**, you must control variable encoding so delimiter characters do not escape into URI syntax.

### 6.2. Configuring `DefaultUriBuilderFactory` to Accept Raw Variables

`DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES` fits the model of passing raw variables into URI templates:

```java
import java.net.URI;
import java.util.Map;
import org.springframework.web.util.DefaultUriBuilderFactory;

DefaultUriBuilderFactory factory =
        new DefaultUriBuilderFactory("https://inventory.example.com");
factory.setEncodingMode(
        DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES);

URI uri = factory.uriString("/v1/items/{sku}")
        .queryParam("q", "{keyword}")
        .build(Map.of(
                "sku", "AB/12",
                "keyword", "C++ & Java"));

System.out.println(uri.getRawPath());
// /v1/items/AB%2F12

System.out.println(uri.getRawQuery());
// q=C%2B%2B%20%26%20Java
```

Spring also has other encoding modes such as `URI_COMPONENT`, `VALUES_ONLY`, and `NONE`; they differ in how templates/variables and valid reserved characters are handled. Do not change the mode by guesswork just because you see a `%` sign: determine whether the code provides **raw variables** or an **already-encoded URI**, and what the downstream expects to receive.

### 6.3. Using the Same Factory for RestClient in Boot 3.3

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;
import org.springframework.web.util.DefaultUriBuilderFactory;

@Configuration
public class InventoryClientConfiguration {
    @Bean
    RestClient inventoryRestClient(RestClient.Builder bootBuilder) {
        DefaultUriBuilderFactory factory =
                new DefaultUriBuilderFactory(
                        "https://inventory.example.com");
        factory.setEncodingMode(
                DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES);

        return bootBuilder.uriBuilderFactory(factory).build();
    }
}
```

In the adapter:

```java
import java.util.Map;
import org.springframework.web.client.RestClient;

public final class InventoryRestGateway {
    private final RestClient client;

    public InventoryRestGateway(RestClient client) {
        this.client = client;
    }

    public String getStock(String rawSku, String rawKeyword) {
        return client.get()
                .uri(builder -> builder
                        .path("/v1/items/{sku}")
                        .queryParam("q", "{keyword}")
                        .build(Map.of(
                                "sku", rawSku,
                                "keyword", rawKeyword)))
                .retrieve()
                .body(String.class);
    }
}
```

The adapter **accepts raw values** and lets the factory encode once. If a caller passes `rawSku = "AB%2F12"` intending to represent `AB/12`, the builder will encode `%` into `%25`: yielding `AB%252F12` and causing a business error.

Conversely, when you already have a complete URI built once properly, use the `URI` overload:

```java
import java.net.URI;

URI alreadyEncoded = URI.create(
        "https://inventory.example.com/v1/items/AB%2F12");

String body = client.get()
        .uri(alreadyEncoded)
        .retrieve()
        .body(String.class);
```

Here `URI` is treated as a complete URI, not a template waiting for a raw SKU. Only trust this approach after validating the host, scheme, and origin of the URI.

### 6.4. WebClient Follows the Same Raw Variable Principle

```java
import java.util.Map;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.util.DefaultUriBuilderFactory;
import reactor.core.publisher.Mono;

DefaultUriBuilderFactory factory =
        new DefaultUriBuilderFactory("https://inventory.example.com");
factory.setEncodingMode(
        DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES);

WebClient webClient = WebClient.builder()
        .uriBuilderFactory(factory)
        .build();

Mono<String> result = webClient.get()
        .uri(builder -> builder
                .path("/v1/items/{sku}")
                .queryParam("q", "{keyword}")
                .build(Map.of(
                        "sku", "AB/12",
                        "keyword", "C++ & Java")))
        .retrieve()
        .bodyToMono(String.class);
```

The difference between `RestClient` and `WebClient` is the send/receive model (synchronous vs. reactive with `Mono`/`Flux`), **not the rule distinguishing raw values from encoded URIs**. WebClient also has a `uri(URI)` overload when sending a pre-built URI.

Spring Boot 3.3 can provide `RestClient.Builder` and `WebClient.Builder` when the corresponding dependencies are present; injecting Boot-configured builders applies system-wide customizers, converters/codecs, and observability. However, Boot **does not automatically detect whether an input string is already encoded**. Each adapter's data contract must state that explicitly.

## 7. Five Scenarios That Cause Encoding Bugs in HTTP Integration

### 7.1. Controller Encodes, Adapter Encodes Again

```text
Controller receives rawSku: AB/12
Controller encodes:         AB%2F12
Adapter treats as rawSku,
uses URI template:          AB%252F12
Backend decodes once:       AB%2F12   ← wrong SKU
```

Fix this by standardizing on **one place responsible for encoding** at the HTTP client boundary. The business layer only passes raw values. Do not use a rule like “if a string has `%`, decode it first” because `AB%2F12` could be a valid SKU itself.

### 7.2. Decoding the Query Before Splitting Parameters

```text
Raw:          q=a%26b&page=2
Early decode: q=a&b&page=2
Split on &:   q=a, b, page=2   ← wrong
```

Parse according to the raw query and encoding convention first, then decode each key/value, or use a query parser that understands form/URI rules properly. If the API allows multiple values with the same name such as `tag=java&tag=spring`, do not accidentally collapse them into a single-value Map and lose data.

### 7.3. Inconsistent `+` Handling in Queries

```text
Raw keyword:     "C++"
Wrong query:     ?q=C++
Right form query:?q=C%2B%2B

Raw keyword:     "C C"
Form query:      ?q=C+C
URI component:   ?q=C%20C
```

Both `%20` and `+` may be interpreted as spaces by a form parser; yet they are different bytes on the wire. For APIs using canonical request signatures, follow the partner's specification to the letter.

### 7.4. Encoded Slashes Altered by Gateways

`/v1/items/AB%2F12` preserves `/` as data at URI construction time. However, a reverse proxy or web server may **reject encoded slashes**, or decode/normalize them before the router matches an endpoint. Thus, a valid client URI does not guarantee the API handler receives the same path segment.

```mermaid
flowchart LR
    A["Raw SKU: AB/12"] --> B["URI builder: AB%2F12"]
    B --> C["HTTP client"]
    C --> D["Proxy / Gateway"]
    D --> E["Target API Router"]
    E --> F["SKU inside handler"]
```

If identifiers frequently contain `/`, test across the entire path. When needed, design the API to accept identifiers via query parameters or use safer opaque identifiers (if the contract allows), rather than assuming every gateway preserves `%2F`.

### 7.5. HMAC Signing URI Mismatches Request Target

Some APIs sign the method, encoded path, canonical query, and headers. If the request signer encodes spaces as `%20` while the HTTP client actually sends `+`, or if query parameter order changes, the signature may fail even if the server could decode both to the same value. For signed requests, standardize on **the exact same representation** for signing and sending. Do not re-encode, reorder, or normalize the URI after computing the signature.

## 8. Encoding Is Syntax, Not a Replacement for Validation and Security

In service integration applications, URI builders must go hand in hand with validation rules and connection management:

- **SSRF:** if input contains an entire URL/host, percent-encoding alone will not prevent requests to unauthorized hosts. Enforce scheme/host allowlists, check target addresses, DNS, proxies, and redirects per policy; do not accept arbitrary URLs just because `URI.create` parses them.
- **Path traversal:** `..` consists of unreserved characters so it may pass through unchanged. When an identifier is used in a path, validate its format and do not allow user data to arbitrarily alter route structure.
- **Double decode:** some layers decode percent-escapes multiple times; a representation like `%252e%252e%252f` can become `../` after consecutive decodes. Do not loop-decode until no `%` remains, and test actual behavior across proxies and backends.
- **Redirects and credentials:** when receiving an encoded `Location` header, you may parse and resolve relative URIs; however, verify scheme/host before following redirects or forwarding the `Authorization` header.
- **Sensitive data:** tokens, cookies, personal data, and secrets should not be placed in queries or paths with the expectation that percent-encoding hides them.
- **Observability:** logs and metrics should use route templates like `/v1/items/{sku}` and avoid attaching dynamic raw identifiers/queries as metric labels, which causes high cardinality. When debugging, log request targets with sensitive data redacted.
- **Retry/timeout:** every attempt must use the same raw input, one encoding rule, and the same deadline policy. Never take the encoded URI from a previous attempt and pass it back as raw input on retry.

The data boundary can be illustrated as follows:

```text
Raw business input: rawSku, rawQuery
      ↓
Validation against business contract
      ↓
URI builder: select path/query/segment, percent-encode once
      ↓
Complete URI with verified scheme/host
      ↓
HttpRequest / RestClient / WebClient
      ↓
Gateway / target service: test actual decoding behavior
```

## 9. Testing Error-Prone Values

### 9.1. Test Vector Table

| Input treated as **raw value** | Policy | Expected encoded component |
|---|---|---|
| `ABC-123` | Path segment | `ABC-123` |
| `AB/12` | Path segment | `AB%2F12` |
| `a%2Fb` | Path segment, literal `%` | `a%252Fb` |
| `a b` | Path segment | `a%20b` |
| `C++ & Java` | RFC 3986 query component | `C%2B%2B%20%26%20Java` |
| `C++ & Java` | Form query encoding | `C%2B%2B+%26+Java` |
| `cà phê` | UTF-8 query component | `c%C3%A0%20ph%C3%AA` |
| `a=b&x=y` | Single query value | `a%3Db%26x%3Dy` |
| `x#y?z` | Path segment | `x%23y%3Fz` |

Do not assert only decoded values such as `getPath()`: `AB/12`, `AB%2F12`, and `AB%252F12` can all cause confusion when inspecting logs after decoding layers. Inspect **`getRawPath()`, `getRawQuery()`, and the actual request target**.

### 9.2. Java Unit Tests with JUnit 5

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.net.URI;
import org.junit.jupiter.api.Test;

class InventoryUrisTest {
    @Test
    void rawSlashInsideSkuMustBeEncoded() {
        URI uri = InventoryUris.stockUri("AB/12", "Hồ Chí Minh");

        assertEquals("/v1/items/AB%2F12", uri.getRawPath());
        assertEquals(
                "region=H%E1%BB%93%20Ch%C3%AD%20Minh",
                uri.getRawQuery());
    }

    @Test
    void literalPercentTextMustNotBeTreatedAsPreEncoded() {
        URI uri = InventoryUris.stockUri("a%2Fb", "vi");
        assertEquals("/v1/items/a%252Fb", uri.getRawPath());
    }

    @Test
    void queryDelimiterInsideValueIsData() {
        assertEquals(
                "C%2B%2B%20%26%20Java",
                InventoryUris.encodeComponent("C++ & Java"));
    }
}
```

With Spring, build URIs via `DefaultUriBuilderFactory` and inspect `getRawPath()` and `getRawQuery()`. Then use WireMock, MockWebServer, or an equivalent HTTP test server to observe the actual request target on the transport. Tests that only construct URIs in memory cannot verify that a gateway preserves encoded slashes, TLS/proxies route hosts properly, or interceptors leave the request target unmodified.

### 9.3. HTTP Client Scenarios to Verify

| Scenario | Condition to verify |
|---|---|
| SKU with `/`, `%`, `?`, `#`, or Unicode | Backend receives the exact single identifier |
| Query with `+`, space, `&`, `=` | Server receives the exact input string |
| Query with multiple values of the same name | No lost values or order if required by contract |
| Upstream returns relative or cross-host `Location` | Resolves URI properly, controls destination and headers on redirect |
| Gateway rejects/decodes encoded slash | Actual behavior detected by integration tests |
| API requires canonical URI signature | Signed string and sent request target match |
| Request times out then retries | Does not double-encode or alter business intent |
| Logs/traces/metrics | No sensitive info exposed and no high-cardinality labels created |

## 10. Comprehensive Scenario

The Inventory API has two endpoints:

```text
GET /v1/items/{sku}
GET /v1/search?q={keyword}&lang={lang}
```

The user enters `sku = "AB/12"` and `keyword = "C++ & Java"`. The application runs Java 21 + Spring Boot 3.3 using Spring Framework 6.1.

**Fetch item request:** `{sku}` per contract is one path segment. Pass the **raw SKU** into a URI template configured for strict encoding; the expected request target is `/v1/items/AB%2F12`. Verify whether the gateway accepts encoded slashes.

**Search request:** pass `rawKeyword` into `queryParam("q", "{keyword}")` and `lang = "vi"` as a separate parameter via `DefaultUriBuilderFactory` with `TEMPLATE_AND_VALUES`. The `q` value in the request takes the form `C%2B%2B%20%26%20Java`; the `&` separating `lang` appears only outside the encoded keyword.

**When a timeout occurs:** a sensible retry policy may allow retrying `GET` within the deadline, but each attempt must be built from the same raw data and the same URI contract. Never pass `AB%2F12` back as a raw SKU for a retry and generate `AB%252F12`.

**When receiving a URL from another system:** if the contract returns a **complete percent-encoded URI**, parse it into a `URI` and use the `uri(URI)` overload after verifying host/scheme. If the contract returns a **literal SKU value** `AB%2F12`, encode `%` as data to produce `AB%252F12`. Handling is determined by the **contract**, not string appearance.

## 11. Self-Check Questions

1. Is the adapter's input a raw value, an encoded component, or a complete URI? Does the contract state this explicitly?
2. Does `/` belong to the SKU or the path structure? Does `&` belong to the keyword or separate query parameters?
3. Why does raw SKU `a/b` produce `a%2Fb` whereas raw SKU `a%2Fb` produces `a%252Fb`?
4. Are `URLEncoder` and `URLDecoder` suitable for handling all path segments and entire URLs? Why or why not?
5. In Spring, how does `UriComponentsBuilder.encode().buildAndExpand(...)` differ from `buildAndExpand(...).encode()`?
6. When should you pass raw variables via the `RestClient`/`WebClient` URI builder, and when should you use the `uri(URI)` overload?
7. Why can a URI built properly on the client side still be misinterpreted by the backend behind a proxy/gateway?
8. At which stages should tests inspect `getRawPath()`, `getRawQuery()`, and the request target?
9. Why does percent-encoding not replace validation, SSRF controls, redirect policies, authentication, or observability?

**Remember:** To encode correctly, you must first know whether a string is **business data** or **already-built URI syntax**, and whether that data sits inside a **path segment, query value, or another component**. With JDK HttpClient, Spring RestClient, and WebClient, the most reliable practice is to keep raw values up to the URI builder boundary, encode once per the contract, and hand the complete URI to the HTTP transport. This prevents routing bugs, double encoding, data corruption, request signing failures, and hard-to-diagnose network integration issues.
