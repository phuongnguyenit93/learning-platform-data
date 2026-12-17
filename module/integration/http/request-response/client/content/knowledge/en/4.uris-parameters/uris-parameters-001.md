# Building Safe Base URLs, Paths, and Path Variables for HTTP Clients

In service integration applications, most HTTP requests start with a familiar address: the partner system's **base URL**, a **path** identifying the resource, and one or more **path variables** taken from business data. For example, to retrieve order **ORD-42** of customer **CUS-7**, a client might call:

~~~text
GET https://api.example.com/v1/customers/CUS-7/orders/ORD-42
~~~

Problems arise when URI components are concatenated as plain strings. An ID containing **/**, **?**, **#**, **%**, spaces, or the sequence **..** can alter the path; joining with a missing or extra **/** can drop the **/v1** prefix; and incorrect encoding can cause the server to receive a different ID. More seriously, accepting an entire URL from untrusted input can cause the HTTP client to reach an unintended host.

This lesson belongs to the **URIs and Parameters** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module and focuses on building stable, accurate, and safe URLs when calling external services with **JDK HttpClient**, **Spring RestClient**, and **Spring WebClient**. This is the foundation for configuring authentication, timeouts, retries, connection management, observability, and testing abnormal network scenarios in subsequent sections.

After this lesson, the reader will be able to:

- Properly separate **scheme**, **authority/host**, **base path**, **resource path**, **path segment**, **path variable**, **query**, and **fragment**.
- Understand why **URI.resolve**, string concatenation, and path builders can produce different results when encountering **/**.
- Encode **a path variable value as a single segment**, avoiding unintended separators or query/fragment injection.
- Use the appropriate URI-building API for JDK HttpClient, Spring RestClient, and Spring WebClient, while defining data validation boundaries.
- Test values containing spaces, Unicode, special characters, percent signs, slashes, and special dot segments.

## 1. URIs Have Structure, Not Just a Character String

Consider the following URI:

~~~text
https://api.example.com:8443/v1/customers/CUS-7/orders/ORD-42?expand=items#summary
└┬─┘   └────────┬────────┘└───────────────────┬────────────────────┘└─────┬────┘└──┬──┘
scheme      authority                       path                       query   fragment
~~~

| Component | Example | Role |
| --- | --- | --- |
| **Scheme** | **https** | Access protocol; integration HTTP clients typically require HTTPS. |
| **Authority** | **api.example.com:8443** | Host and port; authority may also contain userinfo per URI syntax, but credentials should not be embedded here. |
| **Base URL** | **https://api.example.com:8443/v1/** | Fixed root configured for a service; may include an API prefix. |
| **Resource path** | **customers/CUS-7/orders/ORD-42** | Path to the resource under the base URL. |
| **Path segment** | **customers**, **CUS-7**, **orders**, **ORD-42** | Units of the path, separated by **/**. |
| **Path variable** | **CUS-7**, **ORD-42** | Value filled into a predefined position in a path template. |
| **Query** | **expand=items** | Parameters after **?**, which should be built using a dedicated query API. |
| **Fragment** | **summary** | Component after **#**, typically for client-side reference; not sent as part of the HTTP request target. |

In this document, **base URL** is a **trusted configuration value** for a specific upstream. The example **https://api.example.com/v1/** is a structurally valid base URL; this address is used for illustration only.

Three types of data must be distinguished:

1. **Path template** is the structure decided by the developer, for example **/customers/{customerId}/orders/{orderId}**.
2. **Path variable** is a data value substituted into a single slot, for example **customerId = "CUS-7"**. This data must not be allowed to add segments, hosts, or queries on its own.
3. **Query parameter** is a separate name–value pair, for example **expand = "items"**. Do not build queries by appending user data onto the path string.

Safe processing diagram:

~~~mermaid
flowchart LR
    A["Configured base URL"] --> D["URI builder"]
    B["Fixed path template"] --> D
    C["Raw path variable"] --> E["Business format validation"]
    E --> F["Encode as a single path segment"]
    F --> D
    D --> G["Complete URI"]
    G --> H["HTTP request"]
~~~

An important principle: **only trusted positions determine URI structure; untrusted data may only fill defined data slots**.

## 2. Base URLs and Trailing Slashes

URIs have their own **resolve** rules. It is not simply equivalent to string concatenation, especially when the base URL has a path. Consider **java.net.URI.resolve** in Java:

| Base URI | Reference passed to **resolve** | Resulting URI |
| --- | --- | --- |
| **https://api.example.com/v1/** | **customers/42** | **https://api.example.com/v1/customers/42** |
| **https://api.example.com/v1/** | **/customers/42** | **https://api.example.com/customers/42** |
| **https://api.example.com/v1** | **customers/42** | **https://api.example.com/customers/42** |
| **https://api.example.com/v1/** | **../admin** | **https://api.example.com/admin** |
| **https://api.example.com/v1/** | **//other.example.net/x** | **https://other.example.net/x** |
| **https://api.example.com/v1/** | **https://other.example.net/x** | **https://other.example.net/x** |

Explanation:

- Under URI resolution, a base path **/v1** without a trailing **/** is treated as a final segment to be replaced. Therefore, the reference **customers/42** replaces **v1**.
- A reference starting with **/** is an absolute-path reference: it starts from the host root and does not preserve **/v1**.
- A **..** reference means moving up to the parent level under the dot-segment mechanism.
- A **//host/path** reference can change the authority; a full URL can replace the scheme, authority, and path.

Example:

~~~java
import java.net.URI;

URI base = URI.create("https://api.example.com/v1/");

System.out.println(base.resolve("customers/42"));
// https://api.example.com/v1/customers/42

System.out.println(base.resolve("/customers/42"));
// https://api.example.com/customers/42

System.out.println(URI.create("https://api.example.com/v1")
        .resolve("customers/42"));
// https://api.example.com/customers/42
~~~

**URI.resolve** is appropriate when the intent is to resolve a standard **URI reference**, such as a trusted relative link. It is **not** a safe operation for directly substituting an untrusted ID into a path segment. With external data, **../**, **//**, **?**, and **#** can carry structural meaning.

When using a base URL with Spring **RestClient/WebClient**, standardize on a convention for the **/v1** or **/v1/** prefix and build the rest using **UriBuilder.pathSegment**. Do not mix multiple joining strategies within the same client: using **URI.resolve** in one place, string concatenation in another, and a builder elsewhere; these approaches can handle slashes differently.

## 3. Paths with Segments and Variables Inside Segments

The path **/customers/CUS-7/orders/ORD-42** has four segments:

~~~text
/ customers / CUS-7 / orders / ORD-42
  fixed       var     fixed    var
~~~

Suppose the customer variable receives the raw value **a/b**. If inserted verbatim:

~~~text
/customers/a/b
~~~

the server will typically interpret this as **two segments**, **a** and **b**, rather than one ID containing a slash. A path variable represented as **a single segment** must encode the slash as **%2F**, namely:

~~~text
/customers/a%2Fb
~~~

Similarly, the variable **"alice?admin=true"** must not create the query **admin=true**, and the variable **"a#b"** must not create a fragment. To understand why, we need to understand character encoding.

### 3.1. Percent-Encoding and UTF-8

URIs use **%HH** notation for bytes that require encoding (hexadecimal). For Unicode text, the standard practice in HTTP is to convert characters to **UTF-8** bytes, and then percent-encode those bytes according to the corresponding URI component.

Example when encoding **a value as a single path segment** under a strict strategy that leaves only unreserved characters untouched:

| Raw value | Representation in segment | Why |
| --- | --- | --- |
| **CUS-7** | **CUS-7** | Letters, digits, and hyphens do not need encoding. |
| **Mai Lan** | **Mai%20Lan** | Space becomes **%20**. |
| **a/b** | **a%2Fb** | A slash inside data must not become a separator. |
| **a?b** | **a%3Fb** | **?** must not start a query. |
| **a#b** | **a%23b** | **#** must not start a fragment. |
| **a%b** | **a%25b** | A raw **%** must be encoded as **%25**. |
| **a&b** | **a%26b** | Do not interpret special data characters as syntax. |
| **München** | **M%C3%BCnchen** | **ü** produces two UTF-8 bytes **C3 BC**. |
| **a+b** | **a%2Bb** | **+** is preserved as data through encoding. |

According to RFC 3986, the **unreserved** set consists of Latin letters A–Z/a–z, digits 0–9, and **-**, **.**, **_**, **~**. Within a path segment, some syntactically reserved characters may be permitted, but **strictly encoding dynamic variables** is usually easier to control when the variable is data. The ability to encode a character does not guarantee every server or proxy will accept that representation.

### 3.2. Do Not Use URLEncoder as a Path Segment Encoder

In Java, **java.net.URLEncoder** serves the **application/x-www-form-urlencoded** convention (typically used for form/query data), not as a general-purpose path segment encoder. In particular, it represents spaces as **+**:

~~~java
URLEncoder.encode("Mai Lan", StandardCharsets.UTF_8)
// "Mai+Lan"  -- appropriate for form encoding, not the space
// representation usually expected in a URI path segment.
~~~

In a path, the plus sign **+** is a character with its own meaning as data, not implicitly equivalent to a space. Using the wrong encoder can cause the backend to misinterpret the ID. With Spring, prefer the **UriBuilder** API and URI template variable encoding; in plain Java, use an encoder dedicated to **path segments** (illustrated in Section 5).

### 3.3. Raw Values and Percent-Encoded Values Must Be Distinguished

These two strings are not synonymous:

- **a/b** is an ID consisting of three characters **a**, **/**, **b**; if the ID allows slashes, it is represented as **a%2Fb**.
- **a%2Fb** is a raw ID of **five** characters (**a**, **%**, **2**, **F**, **b**). If you want to preserve this exact raw data, the representation is **a%252Fb**.

If input is treated as a **raw value**, the percent sign is always data and must be encoded. If part of a system passes an already-encoded URI into a template encoder again, it can suffer **double encoding**: **%2F** becomes **%252F**. Conversely, automatically decoding and inserting verbatim risks turning data into path syntax.

The API contract should clearly agree: **the business layer passes raw values; the URI-building layer is responsible for encoding exactly once**. For data extracted from an existing URI, clearly determine whether the value is **raw/encoded** or **decoded** before forwarding it.

## 4. Validate Values Before Building the URI

Correct encoding is a necessary condition, but some values still violate the endpoint contract. For example, if **customerId** is a system code containing only letters, digits, **-**, and **_**, the safest approach is **business format validation** before encoding:

~~~java
private static String validateCustomerId(String value) {
    if (value == null || !value.matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IllegalArgumentException("Invalid customerId");
    }
    return value;
}
~~~

The rule above is only an example for **one specific ID type**; it should not be copied verbatim for personal names, Unicode codes, or identifiers with different rules. Restrict only to the characters and lengths that the upstream actually supports.

Pay special attention to **"."** and **".."**: these are **dot-segments** with special semantics during path normalization. If business IDs are not permitted to have them, reject them. Even though the dot is an unreserved character, a segment equal to **"."** or **".."** should not be accepted as an ordinary ID solely because of the encoder. Some proxies, routers, and servers may also decode or normalize paths multiple times, so **%2E%2E**, **%2F**, or doubly encoded forms should not be relied upon as the sole protection against path traversal.

For IDs that may contain slashes, spaces, or Unicode characters, check the server's **API contract**. Percent-encoding can represent a slash as data, but some routers/proxies **reject encoded slashes** or decode them before routing. When the upstream does not support IDs containing slashes within a path segment, use an appropriate opaque identifier or a parameter slot specified by the API; do not try to bypass this with multiple rounds of encoding.

Examples of values to classify by business rules:

| Value | Sample decision | Reason |
| --- | --- | --- |
| **CUS-7** | Accept | Matches the example ID format. |
| **CUS/7** | Reject if ID only allows letters, digits, **-**, **_** | Violates the ID contract; encoding the slash does not make the data valid. |
| **..** or **.** | Reject | Special segment; avoid relying on normalization behavior across layers. |
| Empty string | Reject | Easily causes missing segments or unintended route matching. |
| Abnormally long ID | Reject per business limit | Avoids overly long URLs, log noise, and unnecessary requests. |
| **https://evil.example/x** | Reject if field is only for an ID | A URL is not an ID format; this data must not change the host. |

**Encoding** answers “how do we represent this data in a URI?”. **Validation** answers “is this data permitted as an identifier?”. The two steps serve different purposes and both are usually required.

## 5. JDK HttpClient: Building URIs from a Fixed Base and Individually Encoded Segments

**JDK HttpClient** sends requests using a complete **java.net.URI**; it does not have the same URI template API as Spring **UriBuilder**. Therefore, when substituting path variables, you can use a helper that encodes only the **data segment** and appends it to a **fixed structure controlled by the developer**.

The example below accepts a raw ID, rejects empty segments and special dot-segments, UTF-8 encodes excluding unreserved characters, and builds the URI:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;

public final class CustomerGateway {
    // Configured/controlled by the application, never taken from user parameters.
    private static final URI BASE =
            URI.create("https://api.example.com/v1/");
    private static final char[] HEX = "0123456789ABCDEF".toCharArray();

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public URI customerUri(String customerId) {
        // Append only a single encoded path segment to the fixed path.
        return URI.create(BASE.toASCIIString()
                + "customers/" + encodePathSegment(customerId));
    }

    private static String encodePathSegment(String raw) {
        Objects.requireNonNull(raw, "path variable must not be null");
        if (raw.isEmpty() || raw.equals(".") || raw.equals("..")) {
            throw new IllegalArgumentException("Invalid path segment");
        }

        byte[] bytes = raw.getBytes(StandardCharsets.UTF_8);
        StringBuilder out = new StringBuilder(bytes.length * 3);
        for (byte value : bytes) {
            int b = value & 0xFF;
            if (isUnreserved(b)) {
                out.append((char) b);
            } else {
                out.append('%');
                out.append(HEX[b >>> 4]);
                out.append(HEX[b & 0x0F]);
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

    public HttpRequest buildGetRequest(String customerId) {
        return HttpRequest.newBuilder(customerUri(customerId))
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
    }

    // Actual response handling can choose send or sendAsync.
    public String fetchCustomer(String customerId) throws Exception {
        HttpResponse<String> response = client.send(
                buildGetRequest(customerId),
                HttpResponse.BodyHandlers.ofString());
        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IllegalStateException(
                    "Upstream returned HTTP " + response.statusCode());
        }
        return response.body();
    }
}
~~~

Key takeaways from the example:

- **BASE** ends with **/** and has no query/fragment; the **customers/** path is a fixed structure. The encoding function applies only to **customerId**, not again to the entire URL.
- **%** in the complete URI string is used to represent valid escapes. **URI.create** here parses the already constructed percent-encoded string; do not apply another encoder afterward.
- **/**, **?**, **#**, **%**, spaces, and UTF-8 bytes outside the unreserved set are all encoded, keeping the variable in a single segment position.
- **"."** and **".."** are rejected before concatenation. If the endpoint's ID has a stricter format, add the **validateCustomerId** step from Section 4.
- **HttpClient** is reused; redirects are disabled to illustrate keeping requests to the configured upstream. Redirect policy is only one part of destination control and does not replace SSRF defenses.

Running **customerUri("a/b ?#%")** individually produces a URI with the raw path:

~~~text
/v1/customers/a%2Fb%20%3F%23%25
~~~

Similarly, **customerUri("München")** has the raw path:

~~~text
/v1/customers/M%C3%BCnchen
~~~

Limitations of the example: **BASE** is a trusted constant in the expected format; this helper intentionally encodes very strictly and is only suitable when appending a single segment to a fixed path. If the URL has multiple path segments, queries, or complex optional segments, build each segment intentionally or use a capable URI builder library. If the ID is client-supplied data and may contain invalid UTF-16 Unicode, the application must define a validation policy for that data rather than relying solely on converting the string to UTF-8.

### 5.1. Why Not Use the URI Constructor to Automatically Split Segments?

An approach that looks reasonable but is **insufficient** to guarantee the ID stays one path segment:

~~~java
new URI("https", "api.example.com",
        "/v1/customers/" + customerId, null, null);
~~~

This constructor accepts a **raw path** for the **entire** path. If **customerId = "a/b"**, the slash still retains separator semantics in the path; it is not marked as data belonging to a single segment. This constructor is useful when working with URI components, but it cannot automatically tell which slashes in the **path** parameter are structural slashes and which belong to the ID.

Similarly, **URI.normalize()** only normalizes according to URI semantics; it does not validate access permissions or guarantee the path remains under the expected base path.

## 6. Spring RestClient: Base URL and UriBuilder.pathSegment

In Spring applications using a synchronous calling model, **RestClient** supports a base URL and template-based URI construction. Using **pathSegment** clearly expresses that the variable belongs to a single segment, while the builder API manages URL syntax:

~~~java
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com/v1")
        .build();

String customerId = "CUS-7";

String body = restClient.get()
        .uri(uriBuilder -> uriBuilder
                .pathSegment("customers", "{customerId}")
                .build(customerId))
        .header("Accept", "application/json")
        .retrieve()
        .body(String.class);
~~~

This is an application-level code example: **restClient** is typically created once and injected via dependency injection, and the illustrative endpoint is not actually deployed. The two arguments passed to **pathSegment** correspond to **customers** and **{customerId}**, so the developer does not need to manually add slashes between variables.

With the default URI builder configuration in modern Spring versions, **template variable** values are encoded when expanding the template. Encoding behavior can also be altered through **UriBuilderFactory** configuration. Therefore, when working with IDs containing reserved characters, verify the actual URI in integration tests and do not assume “Spring always encodes every input string”.

If you want to make the template/variable encoding policy explicit where the client is created, you can configure the factory:

~~~java
import org.springframework.web.util.DefaultUriBuilderFactory;
import org.springframework.web.client.RestClient;

DefaultUriBuilderFactory uriFactory =
        new DefaultUriBuilderFactory("https://api.example.com/v1");
uriFactory.setEncodingMode(
        DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES);

RestClient restClient = RestClient.builder()
        .uriBuilderFactory(uriFactory)
        .build();
~~~

With **TEMPLATE_AND_VALUES** mode, the template is treated as structure, while expanded values are encoded more strictly as data. Pass **raw values** into **build(customerId)**; do not call another encoder beforehand and then ask the builder to encode again.

### 6.1. Building Multiple Segments and Queries in the Right Place

~~~java
String customerId = "CUS-7";
String orderId = "ORD-42";

String orderJson = restClient.get()
        .uri(uriBuilder -> uriBuilder
                .pathSegment(
                        "customers", "{customerId}", "orders", "{orderId}")
                .queryParam("expand", "items")
                .build(customerId, orderId))
        .retrieve()
        .body(String.class);
~~~

In the resulting URI, **expand=items** belongs to the query and is not mixed into the path. If query names/values come from external input, pass them via **queryParam** (with an appropriate encoding policy) rather than manually concatenating **?expand=...** onto the path string. Other concerns must still be separated: query validation, sensitive data in queries, and URL length limits are independent requirements.

### 6.2. Distinguishing URI Templates from Complete URIs

Depending on the overload, Spring accepts different inputs:

| Usage | Meaning | Notes |
| --- | --- | --- |
| **.uri("/customers/{id}", id)** | Passes a URI template and raw variable | Uses the URI builder factory's expand/encode mechanism; ensure the template relates properly to the base URL. |
| **.uri(builder -> builder.pathSegment("customers", "{id}").build(id))** | Builds the path segment by segment intentionally | Clearer when there are multiple segments and variables with special characters. |
| **.uri(URI.create("https://..."))** | Passes a complete URI | Treats the constructed URI as the final value; base URL and template encoding are not reapplied as in the overloads above. |

In Spring, **path(...)** appends path content as a string, whereas **pathSegment(...)** expresses segment boundaries. Do not pass user data containing slashes directly into **path(...)** assuming the framework will know which slashes are valid separators.

## 7. Spring WebClient: Same URI Principles, Different Response Model

**WebClient** returns reactive results (**Mono/Flux**), but the URI construction strategy is the same as RestClient. Whether the HTTP sending API is blocking, asynchronous, or reactive, **the rule separating path from path variables remains unchanged**:

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com/v1")
        .build();

String customerId = "CUS-7";

Mono<String> customer = webClient.get()
        .uri(uriBuilder -> uriBuilder
                .pathSegment("customers", "{customerId}")
                .build(customerId))
        .retrieve()
        .bodyToMono(String.class);
~~~

The snippet declares a pipeline; in normal WebClient usage, the HTTP request is executed when the Publisher has a subscriber. Notes regarding **baseUrl**, **pathSegment**, raw values, and encoding apply just as with RestClient. WebClient also supports configuring **uriBuilderFactory(...)** if the application wants to consistently manage URI template expansion.

For both Spring clients, you can create a shared factory from service configuration and use it consistently to reduce encoding rule drift across call sites. However, **do not use a single shared factory** to accidentally merge the authorities of different upstreams; each upstream should have its own appropriate base URL, authentication, timeouts, pool, and redirect policy.

## 8. Error-Prone Ways to Construct URIs

### 8.1. Concatenating IDs Directly into URL Strings

~~~java
String unsafeUrl =
        "https://api.example.com/v1/customers/" + customerId;
~~~

When **customerId** contains **/**, **?**, **#**, **%**, or Unicode, the result can become syntactically invalid, lose information, or change the route. For IDs consisting only of letters, digits, hyphens, and underscores, this snippet might work by coincidence, but it does not clearly express data boundaries. Prefer a builder or path segment encoder together with validation.

### 8.2. Using an Arbitrary User-Provided URI as the Request Destination

~~~java
// Unsuitable if targetUrl comes from untrusted user data.
HttpRequest.newBuilder(URI.create(targetUrl)).GET().build();
~~~

If **targetUrl** can be **http://127.0.0.1:...**, an internal hostname, an attacker-controlled host, or redirected to another destination, the client can access unintended locations. This is a form of **server-side request forgery (SSRF)** risk.

The fundamental design solution is to **predefine valid upstreams**, letting users supply only validated data parameters. If the business genuinely requires fetching dynamic URLs, a dedicated defense policy is needed: scheme/host/port allowlists, DNS and post-resolution IP address handling, blocking internal/link-local network destinations as needed, protecting against host-changing redirects, and enforcing network egress restrictions. Checking only the host string before connecting is insufficient against DNS rebinding or IP changes.

### 8.3. Inserting the Entire Path Before Encoding

~~~text
Raw value: customers/CUS-7/orders/ORD-42
~~~

If this entire string is encoded as **a single path segment**, the fixed **/** characters also become **%2F** and the server will no longer recognize the route structure. Conversely, keeping all slashes without distinguishing whether they come from the template or a variable allows slashes inside an ID to become new segments.

The **path structure** must be created first using fixed segments. **Each variable** is encoded according to its slot.

### 8.4. Decoding Strings Multiple Times or Trusting Post-Normalization Paths

Suppose one layer sees **%252E%252E** and decodes it to **%2E%2E**; the next layer decodes it again to **..**. In systems with multiple proxies, routers, and frameworks applying different normalization rules, this can cause security vulnerabilities or routing bugs. Avoid ambiguous communication contracts such as “pass an already URL-encoded ID, and the receiver will decode as appropriate”.

If an application must handle paths from external requests, clearly define:

- Which layer decodes the URI, how many times decoding occurs, and whether validation runs before or after decoding.
- Which characters the endpoint permits in an ID.
- Whether encoded slashes are accepted.
- How the **normalized logical value** should be checked against allowlists and access permissions.

**URI.getRawPath()** returns the path with escapes intact; **URI.getPath()** returns the decoded path. Do not use the decoded value to infer segment boundaries back without considering that the data might contain an encoded slash.

## 9. Safe Rules for Choosing a Base URL

Path variables are only one part of the design. The base URL defines **which server** the application is allowed to send requests to, so it should be managed as connection configuration:

| Rule | Reason |
| --- | --- |
| Configure base URLs from trusted sources with change control | Prevents business data from altering where requests are sent. |
| Validate **https** scheme and valid host per environment | Prevents unintended downgrades and host typos. |
| Clearly define API prefix, e.g., **/v1/** | Avoids losing the root path during joining; easier to test. |
| Do not let base URLs contain unexpected queries or fragments | Avoids inconsistent URL construction or duplicate queries. |
| Clearly define redirect policy | 3xx responses may lead to another host; evaluate security policy and forwarding of sensitive headers. |
| Create and reuse clients per upstream | Standardizes base URL, connections, TLS, authentication, timeouts, proxy, retries, and observability. |
| Do not attach tokens, passwords, or API keys to URLs if the API supports auth headers | URIs frequently appear in access logs, proxies, tracing, and metrics. |

If base URLs need to be configured for multiple environments (dev/test/staging/prod), each environment should have an explicit base URL. Startup checks should detect improper schemes, hosts, ports, or path prefixes before the application serves traffic.

For services integrating multiple partners, a gateway or client wrapper layer should accept **business IDs** rather than **complete URLs**. Good method signature examples:

~~~java
Customer getCustomer(String customerId);
Order getOrder(String customerId, String orderId);
~~~

These signatures allow the integration layer to control each endpoint's path template, query, timeouts, headers, and errors. A **get(String targetUrl)** signature makes trust boundaries harder to enforce if `targetUrl` originates from multiple sources.

## 10. Testing URIs Before Even Connecting to the Network

A large share of path bugs can be caught with unit tests on the URI builder function, **without making network calls**. For the code in Section 5, the minimum cases are:

| customerId input | Expected raw path | What to verify |
| --- | --- | --- |
| **CUS-7** | **/v1/customers/CUS-7** | Basic variable, preserves base prefix. |
| **Mai Lan** | **/v1/customers/Mai%20Lan** | Space becomes **%20**. |
| **München** | **/v1/customers/M%C3%BCnchen** | Unicode data in UTF-8. |
| **a/b** | **/v1/customers/a%2Fb** | Slash is data within the segment. |
| **a?b#c** | **/v1/customers/a%3Fb%23c** | Does not create query/fragment. |
| **a%b** | **/v1/customers/a%25b** | Encodes raw **%** exactly once. |
| **a%2Fb** | **/v1/customers/a%252Fb** | Does not assume input is pre-escaped. |
| **"."**, **".."**, empty | Throws validation error | Rejects special dot-segments or missing ID. |

Example self-check of key fields on **URI**:

~~~java
CustomerGateway gateway = new CustomerGateway();
URI uri = gateway.customerUri("a/b ?#%");

assert uri.getScheme().equals("https");
assert uri.getHost().equals("api.example.com");
assert uri.getRawPath().equals("/v1/customers/a%2Fb%20%3F%23%25");
assert uri.getRawQuery() == null;
assert uri.getRawFragment() == null;
~~~

In real Java programs, **assert** only executes when assertions are enabled (e.g., **-ea**); in test suites, use assertions from JUnit or the corresponding test framework so checks always run.

With Spring, you can build URIs using the exact **UriBuilderFactory** used in production and assert **getRawPath()**, **getRawQuery()**, and **getHost()** before sending requests. These checks are especially valuable when upgrading Spring versions or changing URI encoding policies.

Next, use a mock server (such as **MockWebServer** or **WireMock**) to verify the request actually hits the intended route and the server receives the exact ID. Things to distinguish:

- **URI building tests:** verify escaped path, authority, query, fragment, and invalid value handling.
- **HTTP integration tests:** verify the client and server/proxy agree on encoded slashes, Unicode, and base prefixes.
- **Security configuration tests:** verify the client does not switch hosts via parameters, redirects, or misconfiguration.
- **Operational tests:** verify timeouts, authentication, retries, and logging/tracing match the selected endpoint without exposing sensitive data.

In logs/metrics, prefer template labels like **/v1/customers/{customerId}** instead of using every URI with a concrete ID as a metric label. This avoids high cardinality and reduces the risk of leaking sensitive data. When concrete URIs must be logged for diagnostics, redact tokens and private information according to application policy.

## 11. Practical Scenario: Partner Order API

Suppose a sales management system calls an upstream:

~~~text
Base URL:       https://partner.example.com/api/v2
Path template:  /customers/{customerId}/orders/{orderId}
Query:          includeDetails=true
~~~

Requirement: from two raw business IDs, build a GET request where **customerId** and **orderId** each occupy exactly one segment; do not let data change the host, do not lose the **/api/v2** prefix, and support expanding queries via a builder.

One implementation approach with **WebClient**:

~~~java
WebClient partnerClient = WebClient.builder()
        .baseUrl("https://partner.example.com/api/v2")
        .build();

Mono<OrderDto> order = partnerClient.get()
        .uri(builder -> builder
                .pathSegment(
                        "customers", "{customerId}", "orders", "{orderId}")
                .queryParam("includeDetails", true)
                .build(customerId, orderId))
        .retrieve()
        .bodyToMono(OrderDto.class);
~~~

Here **OrderDto** is an application data type; **customerId** and **orderId** are received from business logic after validation. Expected URI when **customerId = "CUS-7"**, **orderId = "ORD-42"**:

~~~text
https://partner.example.com/api/v2/customers/CUS-7/orders/ORD-42?includeDetails=true
~~~

If the partner specifies IDs only use **[A-Za-z0-9_-]**, the code should reject any ID outside that format during validation, even though the URI builder could percent-encode it. If the partner accepts Unicode characters or slashes in IDs, explicitly verify the server API's routing and decoding rules with integration tests.

In an application using **RestClient**, the URI-building part can stay identical while the call ends with **retrieve().body(OrderDto.class)**. With **JDK HttpClient**, you can reuse the **encodePathSegment** idea from Section 5 for each ID and use fixed paths/queries; there is no need to adopt reactive programming just to get URIs right.

## 12. Pre-Request Checklist

Before deploying an HTTP client that integrates external services into production, verify:

1. The base URL comes from trusted configuration, using the right scheme/host/port and API prefix.
2. The path structure is a fixed template; do not accept entire arbitrary paths or URLs from business parameters.
3. Each path variable is validated against the ID contract, passed in **raw** form, and encoded exactly **once** as segment data.
4. **/**, **?**, **#**, **%**, spaces, Unicode, and dot-segments have dedicated test cases.
5. Query parameters are added via a query API, not injected into the path.
6. The built URI has the expected **scheme**, **host**, **raw path**, and **query**; it contains no unintended fragments.
7. Handling of encoded slashes, redirects, and normalized paths has been verified with the upstream and relevant proxies.
8. The HTTP client uses appropriate timeouts, TLS, connection pooling, authentication, and observability; logs do not leak sensitive data.

**Key takeaway:** A URL has a **structural** part decided by the application and a **data** part supplied by business logic. Keeping these two parts separate, validating data before insertion, and encoding according to the **exact URI component** prevents routing errors, double encoding, and many security risks in HTTP clients.

### References

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) — URI structure, path segments, reserved/unreserved characters, and reference resolution.
- [Java SE URI API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html) — constructors, resolve, normalize, raw/decoded paths.
- [Java SE HttpClient API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — sending requests with complete URIs, redirect policies, and connections.
- [Spring Framework: URI Links](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-uri-building.html) — UriComponentsBuilder and URI template encoding.
- [Spring Framework: REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — building URIs with RestClient and WebClient.
- [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — guidance on preventing SSRF when applications send outbound requests.
