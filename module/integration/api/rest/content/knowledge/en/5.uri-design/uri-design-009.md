# URI Templates and Safe URI Construction

In the **URI Design** chapter of the `INTEGRATION_API_REST` module, a URI must accurately express the target resource and preserve that meaning when real-world data contains spaces, Vietnamese diacritics, or special characters. A URI template describes the link structure, while URI construction turns that structure into a usable address in requests, responses, or API documentation.

This lesson focuses on building URIs according to an explicit contract, encoding values per their component position, and controlling input data sources. The examples use Java/Spring, though the principles apply to any stack. These skills directly support generating pagination links, returning `Location` headers, documenting OpenAPI specs, and testing APIs.

After this lesson, you will be able to:

- Distinguish a URI template from an expanded URI and from a framework route pattern.
- Place data properly into path segments or query parameters.
- Avoid string concatenation that breaks URI structure, double encoding, and double decoding.
- Construct URIs in Spring from fixed templates and unencoded values.
- Recognize the limits of encoding regarding authorization, redirects, proxies, and SSRF.

## 1. From Resource Structure to URI Template

Suppose a multi-tenant document management system has:

```text
A single document:
https://api.example.com/v1/tenants/acme/documents/550e8400-e29b-41d4-a716-446655440000

Searching documents within a tenant:
https://api.example.com/v1/tenants/acme/documents?q=java&page=0&size=20
```

The fixed parts express resource structure. The variable parts are the tenant identifier, document identifier, and query criteria. A document's structure can be described by a template:

```text
https://api.example.com/v1/tenants/{tenantId}/documents/{documentId}
```

With variables:

```text
tenantId   = acme
documentId = 550e8400-e29b-41d4-a716-446655440000
```

After expansion, we obtain a concrete URI. An unexpanded template containing `{` and `}` is not a final address to pass directly to an HTTP client.

A template is a contract about **data placement**, not just a way to avoid repeating strings. If `tenantId` represents a single segment, its value must never arbitrarily create extra segments or query parameters.

### 1.1. Identifying URI Components

```text
https://api.example.com:443/v1/documents/123?q=java%20spring#summary
```

| Component | Value in example |
|---|---|
| Scheme | `https` |
| Authority | `api.example.com:443`, consisting of host and port |
| Path | `/v1/documents/123` |
| Query | `q=java%20spring` |
| Fragment | `summary` |

Fragments are not sent in the HTTP request-target. The address `/documents#draft` does not ask the server for a resource at path `/documents#draft`; the `#draft` part is meaningful on the client side. If `#` is part of a data value, it must be encoded as `%23` when constructing the URI.

For a REST API, define explicitly which variables belong to the path, which belong to the query, and which components are server-managed. Never use a single data string to choose the tenant, select the host, and append query parameters at the same time.

## 2. Three Commonly Confused Concepts

### 2.1. URI Templates per RFC 6570

RFC 6570 defines a template language with several expansion operators. Common forms include:

| Expression | Meaning | Expansion example |
|---|---|---|
| `{id}` | Simple expansion | `id = a/b` produces `a%2Fb` |
| `{+path}` | Reserved expansion allowing reserved characters | `path = reports/2026` produces `reports/2026` |
| `{/id}` | Path segment expansion, prepending `/` | `id = abc` produces `/abc` |
| `{?q,page}` | Query expansion for provided variables | `q = java spring`, `page = 2` produces `?q=java%20spring&page=2` |
| `{&sort}` | Query continuation after an existing query | `sort = title` produces `&sort=title` |
| `{/segments*}` | Explode list into separate segments | `segments = [reports, 2026]` produces `/reports/2026` |

These are RFC 6570 operators, not syntax supported by every library. The `*` in the last example is a list-explode operator, not a wildcard matching arbitrary paths.

In particular, `{+path}` intentionally allows reserved characters to retain structural roles. Never replace `{id}` with `{+id}` just to make `/` inside data "work." Doing so can turn one identifier into multiple segments or alter other URI components.

### 2.2. Templates Used by Framework URI Builders

Spring commonly uses simple placeholders such as:

```text
/v1/tenants/{tenantId}/documents/{documentId}
```

The builder substitutes placeholders with supplied variables. Do not assume the same builder understands all RFC 6570 operators such as `{?q,page}` or `{/segments*}`.

With `UriComponentsBuilder` in this lesson, query parameters are declared via `queryParam(...)`, and dynamic values are supplied when expanding placeholders.

### 2.3. Route Patterns Used to Receive Requests

A controller can also declare:

```java
@GetMapping("/v1/tenants/{tenantId}/documents/{documentId}")
```

This is a pattern for the framework to match incoming requests to a handler. Some frameworks also provide route constraints or wildcard syntax.

A route pattern and a link-generation template may look alike, yet they serve opposite directions:

```text
Incoming request -> route matching -> binding -> validation -> authorization

Resource data -> template + builder -> URI -> response/client request
```

A matching route does not prove an outgoing URI was encoded safely. Conversely, a syntactically valid URI does not prove the caller has permission to access the resource.

## 3. Enforce the Boundary Between Structure and Data

Consider this code:

```java
// Do not use to build URIs from uncontrolled data.
String url = "/v1/documents?q=" + query + "&page=" + page;
```

If `query` is:

```text
java&size=1000
```

with `page = 0`, the result is:

```text
/v1/documents?q=java&size=1000&page=0
```

Data intended for `q` injected an extra `size` parameter. This alters the request structure even though the resulting string is still a syntactically valid URI.

The same issue occurs in paths:

```java
String url = "/v1/documents/" + documentId;
```

If `documentId` contains `/`, `?`, or `#`, string concatenation can add extra segments, start a query, or start a fragment.

The right approach has three layers:

1. **Fixed structure:** trusted code or configuration defines the scheme, host, path template, and parameter names.
2. **Contract validation:** validate tenant IDs, UUIDs, pagination bounds, and query lengths.
3. **Component-aware encoding:** the builder places each value into its exact URI slot.

Validation and encoding solve different problems. Validation asks "is this value permitted by the API?". Encoding asks "how must this value be represented in the URI to preserve structural boundaries?".

For instance, `A&B` may be a valid search query whose literal data must be preserved. Do not strip `&` just to avoid using a builder. Conversely, if the contract requires `documentId` to be a UUID, `A&B` must be rejected for invalid type even though it can easily be encoded.

## 4. Percent-Encoding: Encode Values According to Position

Percent-encoding represents bytes as `%` followed by two hex digits. For Unicode text, characters are normally converted to UTF-8 bytes before encoding those bytes.

The unreserved character set consists of:

```text
A-Z a-z 0-9 - . _ ~
```

Characters in this set can appear directly in URI values. Many other characters act as structural delimiters depending on the component, such as `/`, `?`, `#`, `&`, `=`, `+`, and `;`.

Representations under strict variable encoding:

| Raw data | Encoded form | Notes |
|---|---|---|
| Space | `%20` | Typically used in builder-generated URIs |
| `&` | `%26` | Keeps it inside the value instead of starting a new query parameter |
| `+` | `%2B` | Distinguishes a literal plus sign from form space conventions |
| `/` | `%2F` | Keeps `/` as data when building URIs; does not guarantee server accepts it in paths |
| `?` | `%3F` | Does not start a query |
| `#` | `%23` | Does not start a fragment |
| `%` | `%25` | Represents a literal percent sign |
| `Đ` | `%C4%90` | Two UTF-8 bytes of the character `Đ` |

"Reserved" does not mean a character is banned everywhere. For instance, `/` is a delimiter in paths and can be allowed in queries. Still, strictly encoding variable data ensures values are never interpreted as unintended structure.

### 4.1. Never Encode an Entire URI as a Single Value

If you encode the entire string:

```text
https://api.example.com/v1/documents?q=java
```

as one single value, you encode `:`, `/`, `?`, and `=` that form the URI's structure. The output is no longer a properly structured address.

The proper sequence is constructing the structure with a builder and inserting data into each placeholder or parameter. Never concatenate a string and then hunt for an "encode everything" method to repair it.

### 4.2. `URLEncoder` Is Not a General-Purpose Path Segment Encoder

`java.net.URLEncoder` serves the `application/x-www-form-urlencoded` format. In that convention, spaces are typically represented by `+`.

```java
String encoded = URLEncoder.encode(
        "java spring", StandardCharsets.UTF_8);
// java+spring
```

If you use that string directly as a path segment, `+` does not automatically mean a space as it does in form decoders. You can end up with a different identifier from the original data.

When a contract requires form encoding, use form-encoding tools. When building URIs, use an API that understands URI components and proper variable expansion. Never treat every method named `encode` as interchangeable.

### 4.3. Encode Exactly Once at a Defined Boundary

Suppose the actual search value is `A/B`:

```text
Original value:    A/B
Encoded once:      A%2FB
Encoded again:     A%252FB
```

`%25` is an encoded `%` sign. After one decode, `A%252FB` becomes the literal string `A%2FB`, not `A/B`.

A maintainable convention is:

> Business layers pass unencoded values. One URI-building layer encodes exactly once.

Distinguish two cases:

- Input is raw data `A/B`: the builder produces `A%2FB` under strict variable encoding.
- Input genuinely consists of the five characters `A%2FB`: the builder rightly produces `A%252FB` to preserve the literal `%` in the data.

Never guess whether a string "looks already encoded" to skip encoding. If you must accept pre-encoded URIs from outside, design a separate contract and pipeline instead of mixing them with raw values.

## 5. Building URIs with Java/Spring

The example below uses Java 17+ and Spring Web's `UriComponentsBuilder`. The API assumes:

- Tenant ID is 1 to 64 characters, consisting only of ASCII letters, digits, `_`, `-`; starting with a letter or digit.
- Document ID is a UUID.
- Search query is non-blank and at most 200 Unicode code points.
- `page` starts at `0`; `size` is within `1..100`.
- System-managed public origin is `https://api.example.com`.

These are contract choices for the example, not mandatory rules for all REST APIs.

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import java.util.regex.Pattern;

import org.springframework.web.util.UriComponentsBuilder;

public final class DocumentUris {

    private static final String PUBLIC_ORIGIN =
            "https://api.example.com";

    private static final Pattern TENANT_ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9_-]{0,63}");

    public URI document(String tenantId, UUID documentId) {
        String tenant = requireTenantId(tenantId);
        Objects.requireNonNull(documentId, "documentId");

        return UriComponentsBuilder
                .fromUriString(PUBLIC_ORIGIN)
                .path("/v1/tenants/{tenantId}/documents/{documentId}")
                .encode(StandardCharsets.UTF_8)
                .buildAndExpand(Map.of(
                        "tenantId", tenant,
                        "documentId", documentId.toString()))
                .toUri();
    }

    public URI search(
            String tenantId, String query, int page, int size) {

        String tenant = requireTenantId(tenantId);
        String checkedQuery = requireQuery(query);
        requirePagination(page, size);

        return UriComponentsBuilder
                .fromUriString(PUBLIC_ORIGIN)
                .path("/v1/tenants/{tenantId}/documents")
                .queryParam("q", "{query}")
                .queryParam("page", page)
                .queryParam("size", size)
                .encode(StandardCharsets.UTF_8)
                .buildAndExpand(Map.of(
                        "tenantId", tenant,
                        "query", checkedQuery))
                .toUri();
    }

    private static String requireTenantId(String value) {
        if (value == null || !TENANT_ID.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid tenantId");
        }
        return value;
    }

    private static String requireQuery(String value) {
        Objects.requireNonNull(value, "query");
        int length = value.codePointCount(0, value.length());
        if (value.isBlank() || length > 200) {
            throw new IllegalArgumentException("Invalid query");
        }
        return value;
    }

    private static void requirePagination(int page, int size) {
        if (page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException("Invalid pagination");
        }
    }
}
```

Exceptions in the example illustrate rejecting contract-violating data. When used in an API, the HTTP layer must map input validation errors to a consistent error response, typically `400 Bad Request`, rather than letting them accidentally turn into `500` errors.

### 5.1. Why Call `encode()` Before Expanding Variables?

In this example's usage, calling `encode(...)` on the builder before `buildAndExpand(...)` encodes the template and strictly encodes variable values during expansion. As a result, characters like `&` or `+` are not left unencoded as reserved characters capable of changing query parsing.

The processing flow is:

```text
Fixed template + raw values
        |
        v
Builder recognizes path and query
        |
        v
encode() configures encoding during build/expansion
        |
        v
buildAndExpand(...) substitutes variables and encodes values
        |
        v
Complete URI
```

Do not swap this order arbitrarily. Encoding components after expansion can preserve reserved characters that are valid within a component; that behavior is not always equivalent to strictly encoding variable data before it becomes part of the URI.

Nor should you treat `build(true)` as a "safer" option. That parameter declares that the components are already encoded; it does not mean "encode all input data."

### 5.2. Output with Special Characters

```java
DocumentUris uris = new DocumentUris();

URI searchUri = uris.search(
        "acme",
        "A&B + C/Đ",
        0,
        20);

System.out.println(searchUri.toASCIIString());
```

Expected output:

```text
https://api.example.com/v1/tenants/acme/documents?q=A%26B%20%2B%20C%2F%C4%90&page=0&size=20
```

The `&` inside `q` becomes `%26`, while the `&` delimiters placed by the builder between `q`, `page`, and `size` remain delimiters. The plus sign in the data becomes `%2B`, distinguishing it from form decoders' space convention.

`toASCIIString()` renders a `URI` in ASCII form. It does not replace the builder's validation, structural construction, or value encoding steps.

### 5.3. Use the `URI` Type at the HTTP Boundary

Once the link-building layer produces a `URI`, pass that object into an HTTP client or response API overload that accepts `URI` when supported.

```java
URI location = uris.document(tenantId, documentId);

return ResponseEntity.created(location).body(responseBody);
```

This snippet illustrates the return statement in a handler that successfully created a document. `tenantId`, `documentId`, and `responseBody` are data already obtained after creating the resource.

`Location` must point to the newly created resource per the system's public URL policy. Never rebuild the header by concatenating an ID onto a URL string or passing an already-encoded URI into another API that treats it as a template to encode again.

## 6. A Path Segment Containing `/` Does Not Always Work

When building URIs, a `/` inside variable data can be represented as `%2F`. However, the request processing chain also includes reverse proxies, firewalls, servlet containers, and routers. Those components may reject encoded slashes or handle them differently.

Example:

```text
Business ID:   sales/2026
Generated URI: /v1/documents/sales%2F2026
```

You cannot conclude that the URI above will be parsed as a single `documentId` across every deployment environment. Nor should you switch to an expansion operator that leaves `/` unencoded as a workaround, because that changes the path structure.

Design alternatives:

- Use a stable ID without delimiter characters, such as a UUID, and store the business code in a resource attribute.
- If `/` represents a real hierarchical relationship, model that relationship using fixed API segments.
- If lookup by a business code containing `/` is required, consider a search endpoint with a well-documented query parameter.
- Support encoded slashes in paths only after verifying the behavior of the entire infrastructure stack with integration tests.

For filenames or user-chosen titles, never assume they make good path identifiers. Display names can change, collide, or contain characters handled inconsistently by infrastructure.

## 7. Dot Segments, Unicode, and Decoding Boundaries

### 7.1. Encoding Does Not Eliminate `.` and `..`

`.` is an unreserved character. Therefore, strictly encoding a variable does not turn `..` into a safe identifier. The sequence `..` can still mean "move up one level" during certain path-resolution steps.

Inputs to examine include:

```text
..
%2e%2e
%252e%252e
```

Actual interpretation depends on which components decode or normalize, and how many times they do so. Never assume adding an encoding pass prevents path traversal.

In `DocumentUris`, the tenant ID contract forbids `.` and the document ID is a UUID. Constraining identifier syntax prevents arbitrary path sequences from entering the path.

If a resource represents a file, never concatenate a URI variable directly onto a filesystem path. Map the ID to a specific database record or storage object instead. When filesystem path handling is unavoidable, separately enforce root-directory confinement, canonicalized path checks, and symlink policies; a URI builder does not do any of that.

### 7.2. Never Re-Decode Data Already Bound by the Framework

In standard configurations, Spring already converts query parameters from their HTTP wire representation into bound values. For example:

```text
On request:         q=A%26B%20%2B%20C
Application value:  A&B + C
```

Never call `URLDecoder.decode(...)` again just because you see `%` or `+` in an application value. A literal `+` can turn into a space, and `%252F` can keep mutating across layers.

For path variables—especially encoded delimiters—verify how your container and router are configured. Do not infer from query binding that every path encoding scenario behaves the same way.

Internal contracts should clearly establish:

```text
HTTP representation -> one defined parse/decode boundary
                    -> validation of bound data
                    -> business processing
```

### 7.3. Unicode Requires Its Own Business Policy

Two Unicode strings can look identical while having different code point sequences. Percent-encoding does not unify those representations, nor does it define case-sensitivity rules for identifiers.

If an API allows Unicode slugs, decide normalization, comparison, and collision-handling policies at resource creation time. Apply the exact same policy on storage and lookup. Never strip Vietnamese diacritics or lowercase strings during URI construction unless the contract specifies it.

## 8. Query Parameters: Optional, Repeated, and Opaque Values

### 8.1. Distinguish Absent from Empty String

Three requests can have different meanings:

```text
/documents
/documents?q=
/documents?q=java
```

The API must define whether an omitted parameter means no filter, a default, or an error, and whether `q=` is accepted. A builder does not make that business rule for you.

In `DocumentUris.search(...)`, blank queries are rejected by contract. If you want to list without a search term, add a separate URI-building method that omits `q` completely when not provided. Never put the string `"null"` into a query to represent absence.

### 8.2. One Parameter Name with Multiple Values

If the contract uses repeated query parameters:

```text
/documents?tag=java&tag=spring
```

add each value through the builder. For instance, the query-building portion might use:

```java
.queryParam("tag", "{firstTag}", "{secondTag}")
.encode(StandardCharsets.UTF_8)
.buildAndExpand(Map.of(
        "firstTag", "java",
        "secondTag", "spring"))
```

This chains after initializing the builder and path. For real-world values containing `&`, commas, or Unicode, placeholders still keep them safely inside their respective values.

Never concatenate a list into `java,spring` unless the API defines comma-delimited serialization. The contract must state how lists are serialized and how unexpected repeated parameters are handled, especially when a proxy and backend might pick different values.

### 8.3. Cursors and Opaque Tokens Still Need Encoding

A cursor is data whose internal structure clients do not need to understand. It can contain `+`, `/`, or `=` if produced with certain Base64 variants.

```text
Raw cursor: abc+/==
```

Never append a cursor directly after `?cursor=`. Pass it as a query parameter value so the builder encodes it. Base64url reduces awkward characters, yet does not replace cursor validation or make cursors trustworthy.

If a cursor affects tenant scope, sort order, or read position, the server must still verify its validity and bind it to the proper query context. Encoding does not prove a cursor was server-issued.

## 9. Pagination Links and Resource Contracts

Suppose the first-page response uses these criteria:

```text
tenantId = acme
q        = java spring
page     = 0
size     = 20
```

If more data remains, the next link must preserve tenant and query, changing only the page:

```text
https://api.example.com/v1/tenants/acme/documents?q=java%20spring&page=1&size=20
```

Helpful guidelines:

- Use the same URI-building layer for `self`, `next`, and `previous`.
- Take parsed and contract-validated values, then build a fresh URI.
- Retain only parameters defined in the contract; never copy the raw query string blindly from the request.
- Do not emit `next` when no next page exists; do not generate negative pages for `previous`.
- If `sort` is present, accept only allowed field names and directions.

Query parameter order is usually not semantically meaningful to the API, yet two different URI strings can produce different cache keys in some layers. Emitting parameters in a stable order keeps links consistent, eases testing, and reduces unnecessary variants. If signing requests or canonicalizing URIs, define explicit rules for ordering, encoding, and repeated keys; never infer signing rules solely from a URI builder.

Never place access tokens, passwords, or unnecessary sensitive data in URIs. URIs can appear in logs, histories, and monitoring tools even when sent over HTTPS.

## 10. Scheme, Host, and Link-Generation Sources

### 10.1. Prefer a Managed Public Origin

The example uses a fixed origin:

```text
https://api.example.com
```

In real deployments, the origin can come from environment configuration. Configuration should be validated at startup: verify scheme, host, port, and base path match the deployment contract.

If the service is published under a `/catalog` prefix, the URI-building layer must include that prefix exactly once. Never let individual handlers stitch together public base URLs on their own.

Some APIs choose to return relative links, such as:

```text
/v1/tenants/acme/documents/550e8400-e29b-41d4-a716-446655440000
```

Relative links reduce host coupling when compatible with clients and the API contract. When using absolute links, host and scheme must accurately reflect the controlled public address.

### 10.2. Do Not Blindly Trust `Host` and Forwarded Headers

Behind a reverse proxy, the application may see only an internal address. Headers such as `Forwarded` or `X-Forwarded-*` relay public origin details, but are trustworthy only when set by trusted proxies and processed with proper configuration.

Reading an arbitrary client-supplied `Host` or `X-Forwarded-Host` to construct `Location` can point API links at an unintended host. That is an authority-source selection vulnerability.

The fix belongs in public origin configuration or trusted-proxy chains. A builder only assembles whatever components you give it; it does not know which hosts belong to your system.

## 11. A Valid URI Does Not Mean an Allowed Destination

### 11.1. `URI.create()` Only Solves Syntax Parsing

```java
URI target = URI.create(userProvidedValue);
```

Successfully constructing a `URI` object does not prove that:

- The URI is absolute or uses HTTPS.
- The host belongs to an allowed domain.
- The destination is not an internal service.
- The user is permitted to redirect to that address.
- The server is permitted to send requests to it.

`URI.normalize()` is likewise not a network security or authorization policy. It does not verify host ownership and does not resolve all URI interpretation differences across layers.

### 11.2. `resolve()` Does Not Confine Targets to the Base URI

Example:

```java
URI base = URI.create("https://api.example.com/v1/");
URI target = base.resolve("//outside.example/documents");
```

The result uses host `outside.example`. An absolute URI passed to `resolve()` also replaces the base completely.

Therefore, never take arbitrary user input and call `base.resolve(input)` assuming the destination stays under `/v1/`. If the business flow only needs a document ID, accept the document ID, validate it, and expand a fixed template.

Trailing `/` on the base also matters when resolving relative paths: a base ending in `/v1/` behaves differently from `/v1`. When fixed structure is needed, a builder with a path template is easier to control than reasoning through chained `resolve()` calls.

### 11.3. Redirects and Server-Side Requests Need Dedicated Policies

If an application accepts `returnUrl`, restrict it per a redirect policy, such as allowed internal paths. Allowing absolute URIs requires validating parsed scheme, host, and port against an allowlist; never rely on string prefix checks like `startsWith("https://trusted.example")`.

If the server makes HTTP calls to URIs influenced by user input, SSRF risks apply. Beyond syntax validation and target allowlists, control redirects, DNS resolution results, actual connected IP addresses, and outbound network policies. An initially allowed host does not guarantee every target after redirects is also allowed.

In both scenarios, percent-encoding does not replace destination policies. A safer design usually accepts a business key and maps it to a configured endpoint instead of letting clients control full URLs.

## 12. Documenting URI Contracts in OpenAPI

In OpenAPI, path templates declare placeholders with names inside `{}`. Every placeholder must have a matching path parameter declaration, and path parameters must be required.

```yaml
openapi: 3.0.3
info:
  title: Tenant Document API
  version: 1.0.0
servers:
  - url: https://api.example.com
paths:
  /v1/tenants/{tenantId}/documents/{documentId}:
    get:
      summary: Read a document within a tenant
      parameters:
        - name: tenantId
          in: path
          required: true
          schema:
            type: string
            pattern: '^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$'
        - name: documentId
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        '200':
          description: Document retrieved successfully
        '400':
          description: Identifier does not match contract
        '404':
          description: Document not found within access scope
```

This minimal specification illustrates the path contract; a complete API still needs response schemas, error schemas, and authentication/authorization definitions.

For search endpoints, query parameters are declared separately with `in: query`; never include `?q={q}` in the path key. For lists, document serialization options such as `style` and `explode` so client generators and servers agree on `tag=java&tag=spring` versus another format.

Do not assume OpenAPI path templates support all RFC 6570 operators. Templates in docs, link builders, and request routers share the same resource contract, though their exact syntax and support levels must be evaluated separately.

Schemas like `format: uuid` document the contract. Whether a framework or validator actually enforces it must be configured and verified in the application; documentation does not execute validation by itself.

## 13. Test Scenario Matrix for Implementation

The table below lists scenarios for testing the URI-building layer and infrastructure path. It is not a claim that the example was executed across every Spring or proxy setup.

| Scenario | Outcome to verify |
|---|---|
| Tenant `acme`, valid document UUID | Path matches the published resource structure |
| Tenant containing `/`, `..`, or spaces | Rejected per the example's tenant ID contract |
| `q = A&B` | URI has `q=A%26B`; no extra `B` parameter appears |
| `q = A+B` | URI has `q=A%2BB`; bound value receives the literal plus sign |
| `q = java spring` | URI uses `%20`; application receives exact space |
| `q` with Vietnamese diacritics | UTF-8 bytes are encoded and received intact |
| `q = A%2FB` as raw data | URI contains `A%252FB`; after one decode it stays `A%2FB` |
| Cursor containing `+`, `/`, `=` | All characters remain inside one `cursor` value |
| `page < 0`, `size = 0`, or `size > 100` | Rejected before generating links |
| Query parameter repeated outside contract | Consistent rejection or interpretation policy |
| Data with encoded slash in path | Confirm proxy, container, and router behavior if supported |
| Tampered `Host` or forwarded header | Output links still follow the trusted origin source |
| Final page of results | No misleading `next` link emitted |

In unit tests, assert individual URI components and expected values per contract. Do not hardcode arbitrary map iteration order unless the builder guarantees that order. If the API explicitly publishes a deterministic URI string format, verify the exact output string matches the chosen rule.

In integration tests, send requests through the same proxy/container setup planned for deployment to catch parsing and decoding discrepancies. A test that only constructs a `URI` inside the JVM does not cover the request path into the controller.

Authorization must be tested separately. For example, a valid document ID belonging to another tenant must still be denied even when the URI is built and decoded cleanly.

## 14. Practice Exercises

### Exercise 1: Find the Data Boundary Bug

Consider the snippet:

```java
String uri = "/v1/tenants/" + tenantId
        + "/documents?q=" + query;
```

With `tenantId = acme` and `query = java&size=500`, explain why the query altered the request structure. Then rewrite it using a fixed template, query placeholder, and encoding during variable expansion.

Expected outcome: the data `java&size=500` stays inside a single `q` value, represented as `java%26size%3D500` under strict variable encoding; no new `size` parameter is injected by the input.

### Exercise 2: Design an Identifier Contract

A system currently uses document titles like `Báo cáo/2026` as `documentId` in the path. Propose an alternative contract that preserves the display name while keeping resource links stable.

One approach is assigning a UUID to the resource, placing the UUID in the path, and keeping the Vietnamese title in the response body. If lookup by title is needed, add search criteria with a properly encoded query parameter.

### Exercise 3: Build the Next-Page Link

Given `tenantId = acme`, `q = REST + HTTP`, `page = 2`, `size = 20`, build `next` when more data exists. Specify clearly whether the API uses `0`-based or `1`-based pages.

Following the example's contract, the URI must point to `page=3`, preserve `size=20`, and represent the query as `q=REST%20%2B%20HTTP`.

### Exercise 4: Identify Layer Responsibilities

A developer says: "Since we use a URI builder, we don't need to validate tenant or host anymore." Point out three checks that are still required.

Suggested answer:

- Tenant ID must match the data contract.
- The caller must be authorized to access the target tenant and document.
- Host, scheme, and destination policies must fit the type of link or outbound request the system is creating.

## 15. Pre-Implementation Checklist

1. Are templates and parameter names managed by trusted code or configuration?
2. Does every variable have a clear data type, length limit, and value domain?
3. Are values passed to the builder still unencoded (not pre-percent-encoded)?
4. Is encoding performed exactly once, matching path or query position?
5. Do `+`, `%`, `/`, `&`, `#`, and Vietnamese characters survive round-tripping with exact meaning?
6. Are public origin sources and forwarded headers properly controlled?
7. Do pagination links preserve criteria and tenant scope accurately?
8. Do routes, OpenAPI, and the URI-building layer agree on the contract?
9. Are validation, authorization, and endpoint-calling policies enforced in their respective layers?

A well-designed URI template clarifies resource structure. A sound URI-building layer keeps data in its proper place within that structure. Combining validation, intentional encoding, and origin control enables the API to emit stable, testable links aligned with its published contract.
