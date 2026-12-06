# Vary When One URI Has Multiple Representations

## 1. Why can the same URI still return the wrong data?

In a REST API, the URI identifies a resource, while a representation expresses the resource's state in a given HTTP exchange. A product resource at `/products/42` can be represented in JSON or XML, in Vietnamese or English, compressed or uncompressed. Those choices do not necessarily create new resources.

Consider a public product catalog API in a Java/Spring application. The server reads `Accept-Language` to choose the product name:

```http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept-Language: vi
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=60
Vary: Accept-Language

{"id":42,"name":"Bàn phím"}
```

Another client requests the same URI with `Accept-Language: en` and expects `{"id":42,"name":"Keyboard"}`. If a cache keys strictly by URI, it could return the stored Vietnamese response, even while that entry remains fresh for 60 seconds.

`Vary: Accept-Language` supplies the missing instruction: when deciding whether to reuse this response, caches must also inspect the request header `Accept-Language`. Finding the matching variant and checking the stored entry's freshness are two separate conditions.

After this lesson, learners can identify headers that affect representations, design responses with appropriate `Vary`, coordinate with cache policies and validators, and test caching behavior when building REST APIs.

## 2. Reading the contract between request and response accurately

`Vary` is a **response** header, yet its value names the **request** headers that influenced representation selection. It tells caches and clients which dimensions beyond method and URI a response depends on. Syntax and semantics are defined in [RFC 9110, Section 12.5.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.5).

Common header pairs:

| Client sends in request | Server describes result with | When selection depends on this header |
| --- | --- | --- |
| `Accept: application/json` | `Content-Type: application/json` | `Vary: Accept` |
| `Accept-Language: vi` | `Content-Language: vi` | `Vary: Accept-Language` |
| `Accept-Encoding: gzip` | `Content-Encoding: gzip` when actually compressed | `Vary: Accept-Encoding` |
| `Origin: https://shop.example.test` | `Access-Control-Allow-Origin` per origin | Usually needs `Vary: Origin` if response varies by origin |

Keep three steps distinct:

1. **Select representation:** the server reads the request and decides format, language, or encoding.
2. **Describe selected representation:** headers like `Content-Type`, `Content-Language`, and `Content-Encoding` tell the client what it received.
3. **Describe reuse conditions:** `Vary` tells caches which request headers distinguish requests.

Adding `Vary` alone does not make the server convert JSON to XML, translate content, or compress data. Selectors and representation builders must perform those tasks.

Do not add a header to `Vary` simply because the response contains a header of that name. For APIs selecting formats by `Accept`, declare `Vary: Accept`; `Vary: Content-Type` tells caches to inspect the **request's Content-Type**, not the response's Content-Type.

## 3. Syntax, multiple dimensions, and default branches

Single selection dimension:

```http
Vary: Accept
```

Multiple selection dimensions:

```http
Vary: Accept, Accept-Language, Accept-Encoding
```

This response states that all listed request headers jointly participate in matching cached entries. It is not a list of supported formats. The following declaration is semantically wrong:

```http
Vary: application/json, vi, gzip
```

Header names are case-insensitive. `Accept-Language` and `accept-language` denote the same field name. Values inside each request header still follow that header's own rules; you cannot blindly lowercase every value and assume equivalence.

`Vary` is a list-based field. System components may emit multiple valid lines, such as:

```http
Vary: Accept-Language
Vary: Accept-Encoding
```

Combined, their meaning corresponds to:

```http
Vary: Accept-Language, Accept-Encoding
```

The application, CORS middleware, reverse proxy, and compression layer must preserve the union of selection dimensions. For instance, if the controller adds `Accept-Language`, compression adds `Accept-Encoding`, and CORS middleware adds `Origin`, the final response must keep all three if all three still affect the delivered response. Overwriting `Vary` in one layer erases dimensions added by earlier layers.

### Do not forget the default response

Suppose omitting `Accept-Language` defaults to Vietnamese. The default response still needs:

```http
Content-Language: vi
Vary: Accept-Language
```

The first request omitting a header does not eliminate the selection dimension. If the default branch omits `Vary`, that cached entry may be treated as universally applicable and shadow other variants.

Keep the selection header set consistent across corresponding responses of the same endpoint—especially default branches, middleware-generated responses, and revalidation responses.

## 4. How do caches use Vary?

For a cacheable GET, think of the lookup key as expanded like this:

```text
Base key: method + target URI
Variant conditions: request header values named in Vary

GET https://api.example.test/products/42
  Accept-Language = vi
  Accept-Encoding = gzip
```

This is a conceptual model, not a mandatory internal key format for every cache product. The URI includes the query string; all other HTTP storage and reuse conditions must also hold.

A simple processing flow:

```mermaid
flowchart TD
    A[Receive GET for a URI] --> B[Look up stored responses for URI and method]
    B --> C{Any entry matches headers listed in Vary?}
    C -- No --> D[Forward to origin for matching variant]
    C -- Yes --> E{Does cache policy allow immediate reuse?}
    E -- Yes --> F[Return stored variant]
    E -- No --> G[Revalidate or fetch new response per policy]
    D --> H[Store if permitted with Vary and request header info]
    G --> H
```

RFC 9111 defines `Vary` matching and permitted normalizations. An absent header matches only a subsequent request also missing that header; missing headers are not automatically equated to a default value. A `Vary` containing `*` never matches in this check. See [RFC 9111, Section 4.1](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.1).

Suppose a cache stored a response for a request with `Accept-Language: vi`:

| Next request | Same variant based on this header alone? | Explanation |
| --- | --- | --- |
| `Accept-Language: vi` | Yes | Value matches; cache policy still applies |
| `Accept-Language: en` | No | Requests a different language |
| Missing `Accept-Language` | No | Absent header differs from explicitly sending `vi` |
| `Accept-Language: vi, en;q=0.8` | Not automatically | Different preference list; not equivalent merely because origin might still pick `vi` |

A server may produce the same body for several different `Accept-Language` strings. That does not mean caches automatically know they belong to the same equivalence class. Normalizing into `vi` or `en` buckets at a gateway is an additional design step: ensure those buckets determine the exact same response and preserve request semantics.

### Meaning of `Vary: *`

```http
Vary: *
```

`*` indicates that response selection may depend on factors that cannot be captured by a list of matching headers. It must not be misread as "cache by all headers and reuse normally."

When storing responses must be prohibited, design with `Cache-Control: no-store`. Never use `Vary: *` as a synonym for `no-store`: they express two different rules.

## 5. Common REST API scenarios

### 5.1. JSON and XML for the same resource

Suppose `/products/42` supports both JSON and XML, selected by `Accept`:

```http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
Vary: Accept

{"id":42,"name":"Keyboard"}
```

```http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept: application/xml
```

```http
HTTP/1.1 200 OK
Content-Type: application/xml
Cache-Control: public, max-age=60
Vary: Accept

<product><id>42</id><name>Keyboard</name></product>
```

Caches must avoid serving a JSON body to a client requesting XML. Even though both bodies describe the same product, they are representations in different formats.

If the server enforces a policy rejecting unsupported media types, it may return `406 Not Acceptable`. Choosing or rejecting representations belongs to the content negotiation contract; `Vary` simply reflects that contract's selection dimensions.

### 5.2. Compressed and uncompressed data

If responses are compressed based on `Accept-Encoding`:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Cache-Control: public, max-age=60
Vary: Accept-Encoding
```

The response body must genuinely be gzip data. Adding `Content-Encoding: gzip` to uncompressed JSON causes clients to fail decoding.

Uncompressed variants omit `Content-Encoding: gzip`, yet retain `Vary: Accept-Encoding` whenever the endpoint chooses compression from that header. If the server also negotiates language, keep `Accept-Language` too.

Compression can live in the application server, reverse proxy, or CDN. Identify which layer performs the transformation and inspect responses where clients receive them; a correct controller alone is not enough to prove responses after a proxy are right.

### 5.3. CORS and Origin-dependent response headers

An API permits only specific websites to call from browsers. When a request arrives from an allowed site, the server replies:

```http
Access-Control-Allow-Origin: https://shop.example.test
Vary: Origin
```

If the server emits different `Access-Control-Allow-Origin` values per `Origin`, caches must distinguish responses accordingly. This matters even when the JSON bodies of two responses are byte-identical: critical response headers also vary.

`Vary: Origin` does not grant CORS access on its own. The server must still validate origins per its designed policy. If the server always sends `Access-Control-Allow-Origin: *` and never alters responses by origin, do not add `Origin` just because CORS is enabled.

This example addresses HTTP caching of regular responses. Caching for CORS preflight has its own mechanisms and settings; adding `Vary` does not configure preflight cache lifetimes.

## 6. Coordinating Vary with Cache-Control and user data

To make sound caching decisions, answer separate questions:

| Design question | Typical mechanism |
| --- | --- |
| May the response be stored? | `Cache-Control`, plus HTTP storage conditions |
| May shared caches store it for multiple users? | Directives such as `private`, `public`, and authentication rules |
| How long does the response stay fresh? | `max-age`, `s-maxage`, `Age`, and response timestamp |
| Which requests may reuse a stored variant? | URI, method, and `Vary` |
| Has the representation changed? | Validators such as `ETag` and conditional requests |

For a truly public catalog containing no per-user data:

```http
Cache-Control: public, max-age=60
Vary: Accept, Accept-Language
```

For personalized responses permitted in private client caches:

```http
Cache-Control: private, max-age=60
Vary: Accept-Language
```

For content that must not be stored:

```http
Cache-Control: no-store
```

`private` forbids shared caches from storing responses, not all caches. `no-cache` allows storage yet requires revalidation before reuse; it is not synonymous with `no-store`. These directives are defined in [RFC 9111, Section 5.2.2](https://www.rfc-editor.org/rfc/rfc9111.html#section-5.2.2).

### Never use Vary as a substitute for authentication and authorization

Suppose `/me` returns a profile based on an access token. Adding only:

```http
Vary: Authorization
```

is not a complete security design. The endpoint must still validate tokens, enforce permissions, and set appropriate cache policies. Shared caches have specific restrictions on requests carrying `Authorization`; never assume listing this header grants safe cacheability.

Similarly, `Vary: Cookie` creates excessive cache fragmentation and does not guarantee safe isolation of personal data. Never put `Cache-Control: public` on personalized responses merely because `Vary` was added.

In this lesson's catalog example, product data is assumed public and identical for all users once selection dimensions are fixed. If pricing, fields, or visibility vary by account or tenant, redesign the cache policy before applying the example.

## 7. Coordinating with ETag and 304 Not Modified

`Vary` distinguishes variants; `ETag` identifies the version of the selected representation. Both work together so caches never validate the wrong data.

Suppose responses for the same URI have validators:

| Representation | Illustrative ETag |
| --- | --- |
| Vietnamese JSON, uncompressed | `"product-42-vi-json-r8"` |
| English JSON, uncompressed | `"product-42-en-json-r8"` |
| Vietnamese JSON, gzip | `"product-42-vi-json-gzip-r8"` |

These labels are illustrative. With strong ETags, applications must ensure validators change whenever representation bytes change, including differences in content coding. Concatenating a database record version alone is insufficient if serialized output also depends on translations, formats, or encodings. Official examples of ETags across content codings appear in [RFC 9110, Section 8.8.3.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.8.3.3).

A client holding Vietnamese JSON sends:

```http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
Accept-Encoding: identity
If-None-Match: "product-42-vi-json-r8"
```

If the Vietnamese representation has not changed, the server may reply:

```http
HTTP/1.1 304 Not Modified
ETag: "product-42-vi-json-r8"
Cache-Control: public, max-age=60
Vary: Accept, Accept-Language, Accept-Encoding
```

Transport headers such as `Date` are omitted; `304` has no body. Whenever the corresponding `200` response includes `Vary`, the `304` response must send it as well, per [RFC 9110, Section 15.4.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4.5).

If the request switches to `Accept-Language: en` while carrying the Vietnamese ETag, the server must evaluate the validator of the **selected English representation**. For two distinct representations like these, never return `304` simply because the product record version is still `r8`.

The proper mental order is: select resource and representation for the request, determine that representation's validator, and then evaluate applicable HTTP preconditions. Never compare a single database-level ETag upfront while ignoring language or format selection.

## 8. Java/Spring example: language-aware catalog

The example below uses Java 17+ and a Spring MVC application with a JSON converter configured. The controller exposes one public resource, outputs JSON only, and supports two languages: `vi` and `en`.

Selection contract:

- `Accept-Language` omitted: default to `vi`.
- Header present: parse preference list with Java's locale API and filter against the two supported locales.
- No matching locale: return `406` per the example's policy.
- Unparseable syntax: return `400`.
- Error responses from this controller use `no-store`.

`Locale.filter` performs locale selection; regional subtag cases must be defined explicitly in the contract. The example does not promise mapping every regional request like `en-US` to `en`. See [Java Locale API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html#filter(java.util.List,java.util.Collection)).

```java
package example.api;

import java.time.Duration;
import java.util.List;
import java.util.Locale;
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductController {
    private static final List<Locale> SUPPORTED_LANGUAGES = List.of(
        Locale.forLanguageTag("vi"),
        Locale.ENGLISH
    );

    public record ProductView(long id, String name) {}

    @GetMapping(
        value = "/products/42",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<?> getProduct(
        @RequestHeader(
            name = HttpHeaders.ACCEPT_LANGUAGE,
            required = false
        ) String acceptLanguage
    ) {
        final String language;

        if (acceptLanguage == null) {
            language = "vi";
        } else {
            final List<Locale> matches;
            try {
                List<Locale.LanguageRange> ranges =
                    Locale.LanguageRange.parse(acceptLanguage);
                matches = Locale.filter(ranges, SUPPORTED_LANGUAGES);
            } catch (IllegalArgumentException exception) {
                return ResponseEntity.badRequest()
                    .cacheControl(CacheControl.noStore())
                    .varyBy(HttpHeaders.ACCEPT, HttpHeaders.ACCEPT_LANGUAGE)
                    .body(Map.of("error", "invalid_accept_language"));
            }

            if (matches.isEmpty()) {
                return ResponseEntity.status(HttpStatus.NOT_ACCEPTABLE)
                    .cacheControl(CacheControl.noStore())
                    .varyBy(HttpHeaders.ACCEPT, HttpHeaders.ACCEPT_LANGUAGE)
                    .body(Map.of("error", "supported_languages_are_vi_and_en"));
            }
            language = matches.get(0).getLanguage();
        }

        String name = language.equals("vi") ? "Bàn phím" : "Keyboard";

        return ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_JSON)
            .header(HttpHeaders.CONTENT_LANGUAGE, language)
            .cacheControl(CacheControl.maxAge(Duration.ofSeconds(60)).cachePublic())
            .varyBy(HttpHeaders.ACCEPT, HttpHeaders.ACCEPT_LANGUAGE)
            .body(new ProductView(42L, name));
    }
}
```

`varyBy(...)` adds request header names to `Vary` on the built response, per [Spring ResponseEntity.HeadersBuilder API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.HeadersBuilder.html#varyBy(java.lang.String...)).

In this example, `Accept-Language` drives language. `Accept` is declared alongside it because the mapping participates in media type selection via `produces`. Do not add `Accept-Encoding` inside the controller when this layer performs no compression; if a compression filter or proxy selects encoding from the request, that layer must preserve or append its variant dimension.

Errors produced by Spring or middleware before the controller runs—such as no matching media type—need a consistent response and cache policy in the global error handler. Do not assume error branches inside this method cover every response across the entire application.

This controller does not yet implement ETag, XML, CORS, or intermediary caching. Earlier sections explain how to coordinate when adding those features; setting headers alone does not implement them.

## 9. Describing the contract in OpenAPI

OpenAPI should document response formats, influencing request headers, and key response headers. Abbreviated example for the controller above:

```yaml
openapi: 3.0.3
info:
  title: Product representation API
  version: '1.0'
paths:
  /products/42:
    get:
      summary: Get product in a supported language
      parameters:
        - in: header
          name: Accept-Language
          required: false
          description: >-
            HTTP language preference list. Supports vi and en;
            omitting header defaults to vi. Returns 406 if no locale matches.
          schema:
            type: string
          example: 'en, vi;q=0.8'
      responses:
        '200':
          description: JSON representation of public product
          headers:
            Content-Language:
              description: Actual language of the representation
              schema:
                type: string
                enum: [vi, en]
            Vary:
              description: >-
                Includes Accept and Accept-Language; infrastructure may add
                variant dimensions if performing additional response selection.
              schema:
                type: string
              example: 'Accept, Accept-Language'
            Cache-Control:
              description: Cache policy for public data
              schema:
                type: string
              example: 'public, max-age=60'
          content:
            application/json:
              schema:
                type: object
                required: [id, name]
                properties:
                  id:
                    type: integer
                    format: int64
                  name:
                    type: string
              example:
                id: 42
                name: Bàn phím
        '400':
          description: Unparseable Accept-Language; response not cached
        '406':
          description: No matching media type or language
```

Documenting headers helps API consumers predict behavior. Documentation does not configure CDN caches, alter Spring filters, or prove that headers survive reverse proxies intact.

## 10. Observing and testing behavior

The commands below are for learners running the sample app at `localhost:8080`. On PowerShell, use `curl.exe` to invoke the real cURL binary:

```powershell
curl.exe -i "http://localhost:8080/products/42" -H "Accept: application/json" -H "Accept-Language: vi"
curl.exe -i "http://localhost:8080/products/42" -H "Accept: application/json" -H "Accept-Language: en"
curl.exe -i "http://localhost:8080/products/42" -H "Accept: application/json"
curl.exe -i "http://localhost:8080/products/42" -H "Accept: application/json" -H "Accept-Language: en, vi;q=0.8"
curl.exe -i "http://localhost:8080/products/42" -H "Accept: application/json" -H "Accept-Language: fr"
curl.exe -i "http://localhost:8080/products/42" -H "Accept: application/json" -H "Accept-Language: vi;q=0, en;q=1"
```

Expected results under the controller's contract:

| Scenario | Primary result |
| --- | --- |
| `vi` | `200`, `Content-Language: vi`, name `Bàn phím` |
| `en` | `200`, `Content-Language: en`, name `Keyboard` |
| No language header | `200`, Vietnamese and still includes `Vary` |
| `en, vi;q=0.8` | `200`, English |
| Requesting only `fr` | `406`, `Cache-Control: no-store` |
| `vi;q=0, en;q=1` | `200`, English; never selects the `q=0` language |

On success responses, verify `Vary` contains the required names by parsing the header list rather than comparing against a fixed ordered string. Proxies may append headers or split across multiple lines while keeping the same meaning.

### Why calling the controller directly is not enough

By default, cURL does not create a shared HTTP cache across independent invocations. Two calls returning the right languages from the origin prove only that response generation works along that path.

To test variant isolation, run the same request sequence through a reverse proxy or cache configured in your lab environment:

1. Purge the endpoint's cache in the test environment.
2. Request the Vietnamese version to warm the cache.
3. Request the English version and inspect body, `Content-Language`, and `Content-Type`.
4. Request the Vietnamese version again to verify reuse behavior.
5. Repeat in reverse order: English first, Vietnamese second.
6. Test requests omitting the language header and requests explicitly sending `vi`.

Inspect `Age`, infrastructure cache diagnostic headers, and origin logs if available. Do not rely on `Age` alone to infer every hit or miss: observe both response source and infrastructure policy together.

If the system adds XML or gzip, expand tests along each selection dimension. With gzip, verify decompression and actual decoded content; a response with the right header and wrong body encoding is still a bug.

If the system adds ETags, test conditional requests with matching-variant and mismatched-variant validators. A Vietnamese validator sent alongside an English request must be evaluated against the English representation.

## 11. Preventing unbounded variant explosion

Each selection dimension multiplies the response groups that may need storage. With 2 media types, 2 languages, and 2 encodings genuinely distinguished, the ideal combinations already total:

```text
2 × 2 × 2 = 8 variants for one resource
```

Actual stored entries can be much higher: clients send many distinct `Accept` or `Accept-Language` strings, while caches do not automatically bucket them by the application's chosen output.

Headers requiring extra caution:

| Header | Why it easily degrades cache efficiency |
| --- | --- |
| `User-Agent` | High cardinality across browsers, devices, and versions |
| `Cookie` | Varies per session, user, and tracking data |
| `Authorization` | High-cardinality tokens tied to authentication data |
| `X-Request-Id` | Typically unique per request, even when representation is unchanged |

Include in `Vary` only headers that genuinely influence distinguishable response selection. An `X-Request-Id` used for tracing does not become a representation dimension merely because the server logs it.

If the API contract uses distinct URIs, such as `/products/42?lang=vi` and `/products/42?lang=en`, the URI already separates the two requests. There is no `Vary: lang` syntax for query parameters. Only include `Vary: Accept-Language` if responses at a given URI also depend on the language header.

When considering header normalization or custom cache keys at a CDN, verify response equivalence after normalization. A rule keeping only the first two characters of `Accept-Language` can break preference lists, `q=0` exclusions, and complex language tags.

## 12. Diagnosing issues by symptom

| Symptom | Cause to check | Fix |
| --- | --- | --- |
| English request receives Vietnamese body after cache warms | Missing `Accept-Language` in `Vary`, or cache ignores that dimension | Inspect response after proxy and cache key config |
| Client requesting XML receives JSON | Missing `Vary: Accept` or buggy format selector | Check origin negotiation and cache store/reuse |
| Client fails to decode body | `Content-Encoding` mismatches actual bytes, or mixed compressed variants | Verify compression layer and `Vary: Accept-Encoding` |
| CORS fails only for certain sites once cached | Origin-dependent response headers served cross-origin | Check `Vary: Origin` and origin allowlist policy |
| Default response prevents other variants from appearing | Branch missing request header omitted `Vary` | Include selection dimensions on default responses too |
| `Vary` present yet cache hit rate is near zero | Header has high cardinality or policy forbids immediate reuse | Evaluate variant count, valid normalization, and cache directives |
| Adding compression erases language distinction | One layer overwrote `Vary` from an earlier layer | Merge header names and inspect final response |
| `304` causes client to keep wrong representation | Validator not bound to selected variant or wrong revalidation metadata | Check per-variant ETags and `Vary` on `304` |

When fixing `Vary` configuration, stale entries may already exist in caches. Deployment plans must handle affected entries, such as purging the endpoint's variants or waiting for expiration per policy. Fixing the origin alone does not immediately repair responses already sitting in caches.

For any specific endpoint, document which URI identifies the resource, which headers the server reads to select responses, which layer compresses or alters headers, and which caches sit along the path. With those facts clear, implementers can determine the exact `Vary` set and verify every client receives the right representation under the API contract.
