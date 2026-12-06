# responses, Response Headers, and Multiple Media Types

## 1. Why Are Responses a Critical Part of the Contract?

Clients do not only need to know **URIs, HTTP methods, query parameters, and request bodies**. Clients also need to know the **HTTP status codes**, **response headers**, **body schemas**, and **media types** they will receive. If an API only says "returns JSON", clients struggle to handle unmodified resources, authentication errors, CSV downloads, or operations that return no body.

For example, on the same products collection:

~~~http
GET /api/v1/products?page=0&size=2 HTTP/1.1
Accept: application/json
~~~

~~~http
GET /api/v1/products?page=0&size=2 HTTP/1.1
Accept: text/csv
~~~

Both can receive **200 OK** with different representations. A GET with a valid **If-None-Match** can receive **304 Not Modified** with no body. If a client only accepts an unsupported format, the server can return **406 Not Acceptable**.

This lesson belongs to the **OpenAPI Contracts** chapter in the **INTEGRATION_API_REST** module: designing resources/URIs, HTTP methods and status codes, data contracts, caching, authorization, errors, and testing with Java/Spring. The focus is **OpenAPI 3.1**, where a response is expressed via **responses → status → description/headers/content**.

After this lesson, you will be able to: declare multiple response branches properly; document response headers; place multiple media types under **content** of a single status; distinguish **Accept** from **Content-Type**; handle **201, 204, 304, 400, 406, 415**; implement them in Spring; and write contract tests. Product data and VND prices in this lesson are illustrative.

## 2. Responses Object and Response Object

An operation has a **responses** map from status codes to **Response Objects**:

~~~yaml
paths:
  /api/v1/products:
    get:
      responses:
        '200':
          description: Product page returned successfully
          headers:
            X-Total-Count:
              description: Total number of matching items
              schema: { type: integer, minimum: 0 }
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProductPage'
        '400':
          description: Invalid query parameters
        '406':
          description: No supported representation available
~~~

| Component | Meaning |
| --- | --- |
| **responses** | The status codes published by the operation. |
| **'200'**, **'400'** | Specific HTTP status codes, written as YAML string keys. |
| **description** | **Required** property of a Response Object. |
| **headers** | Maps response header names to Header Objects or Reference Objects. |
| **content** | Maps media types to Media Type Objects with schema, example(s), and encoding where appropriate. |
| **links** | OpenAPI Link Object defining relationships between operations; **different from** the HTTP **Link** header. |

You can use **default** for unlisted statuses or patterned response keys such as **'4XX'**. When both a specific status code and a pattern match, the specific response takes precedence. For public APIs, explicitly document status codes that require different client behavior rather than collapsing all 4xx/5xx into a single generic error.

**A Response Object does not automatically emit HTTP headers or bodies.** OpenAPI is a contract; implementation and testing must ensure runtime matches the description.

## 3. Choose HTTP Status Codes Before Bodies and Headers

| Scenario | HTTP Status | Has Body? | Notable Headers |
| --- | --- | --- | --- |
| Collection GET succeeds | **200 OK** | JSON or CSV | Content-Type, ETag, Vary, X-Total-Count |
| GET validator matches | **304 Not Modified** | **No** | ETag, Cache-Control, Vary |
| GET only Accepts unsupported media type | **406 Not Acceptable** | Per contract | May have no body |
| Invalid page/size | **400 Bad Request** | Problem Details | Content-Type |
| POST finishes creating resource | **201 Created** | Optional JSON | Location |
| POST accepts incomplete async task | **202 Accepted** | Optional operation status | Location of operation |
| DELETE succeeds | **204 No Content** | **No** | No body |
| POST unsupported Content-Type | **415 Unsupported Media Type** | Error per contract | Content-Type |
| Business conflict | **409 Conflict** | Problem Details | Content-Type |
| Unauthenticated | **401 Unauthorized** | Error per scheme | WWW-Authenticate |
| Rate limit exceeded | **429 Too Many Requests** | Per contract | Retry-After if present |

**204 and 304 carry no message body**, so they normally do not declare **content**. A valid collection GET filter that yields empty results usually still returns **200 with items=[]**, not 404. **206 Partial Content** is tied to HTTP Range requests, not the default for page/size pagination.

## 4. A Single 200 Can Have Both JSON and CSV

### JSON for Applications

~~~http
GET /api/v1/products?page=0&size=2 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30
Vary: Accept
ETag: "products-json-3fda"
X-Total-Count: 34
Link: </api/v1/products?page=1&size=2>; rel="next"

{
  "items": [
    {"id":"prod-101","sku":"BOOK-42","priceVnd":120000,"status":"ACTIVE"},
    {"id":"prod-102","sku":"BOOK-43","priceVnd":150000,"status":"ACTIVE"}
  ],
  "page": 0,
  "size": 2,
  "totalItems": 34
}
~~~

### CSV for Analytics Tools

~~~http
GET /api/v1/products?page=0&size=2 HTTP/1.1
Accept: text/csv
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=UTF-8
Content-Disposition: attachment; filename="products.csv"
Cache-Control: public, max-age=30
Vary: Accept
ETag: "products-csv-7ab2"
X-Total-Count: 34

id,sku,priceVnd,status
prod-101,BOOK-42,120000,ACTIVE
prod-102,BOOK-43,150000,ACTIVE
~~~

Both responses represent the same first-page data, but CSV cannot carry object metadata in the body. **X-Total-Count** supplies the total count, while the URI and `Link` header can describe the next page. **Vary: Accept** informs caches that the format depends on `Accept`; strong ETags must be computed over the exact bytes of each representation—never reuse the same ETag across JSON and CSV representations that have different bytes.

## 5. Header Object: Describing Headers in the Right Place

In OpenAPI, **headers** is a map from header name → Header Object:

~~~yaml
'200':
  description: Product page
  headers:
    ETag:
      description: Representation validator
      schema: { type: string }
      example: '"products-json-3fda"'
    Cache-Control:
      schema: { type: string }
      example: public, max-age=30
    Vary:
      schema: { type: string }
      example: Accept
    X-Total-Count:
      description: Total items after filtering
      schema: { type: integer, minimum: 0 }
      example: 34
    Link:
      schema: { type: string }
      example: '</api/v1/products?page=1&size=2>; rel="next"'
~~~

Header Object supports **description, required, deprecated, schema, example/examples**, and certain serialization properties. **Do not declare `name` or `in: header`** inside a Header Object because the name is already the map key. HTTP header names are case-insensitive. Even with **schema: integer** for `X-Total-Count`, clients receive header values as digit strings over HTTP and must parse them.

| Header | Meaning |
| --- | --- |
| **Location** | URI of the new resource on 201 or operation URI on 202 per contract. |
| **ETag** | Validator of the exact representation, used in conditional GET. |
| **Cache-Control** | Controls storage and freshness according to data policy. |
| **Vary** | Request headers affecting representation selection. |
| **Link** | Next/previous links; distinct from OpenAPI's **links** property. |
| **Content-Disposition** | Download hint and filename; must sanitize input data. |
| **Retry-After** | Wait duration on 429/503 and applicable scenarios. |
| **WWW-Authenticate** | Scheme-specific challenge on 401. |
| **Allow** | Permitted methods on 405. |

**`Content-Type` is an important exception:** defining a Header Object named **Content-Type** under **responses.*.headers** is **ignored** according to OpenAPI. Define media types under **content**, while runtime must still emit the accurate `Content-Type` header.

**`required: true`** should only be used when the header is always sent on that contract branch. For instance, `Location` can be guaranteed on 201, whereas a `Link` to the next page may not exist on the final page.

## 6. One Status Code with Multiple Media Types

Right:

~~~yaml
responses:
  '200':
    description: Product page in requested representation
    content:
      application/json:
        schema:
          $ref: '#/components/schemas/ProductPage'
      text/csv:
        schema: { type: string }
        example: |
          id,sku,priceVnd,status
          prod-101,BOOK-42,120000,ACTIVE
~~~

**Wrong** is declaring two **'200'** keys at the same level and expecting YAML to keep both. A map with duplicate keys can have one branch overwritten and lost by tools. Media Type Object supports **schema, example/examples, encoding** where applicable.

- **application/json** uses a Schema Object for JSON objects/arrays.
- **text/csv** is usually described as `string`; prose specifies delimiter, UTF-8, header row, quoting, and newline rules.
- **application/pdf** is a binary representation; in OAS 3.1 it can be described with a schema and appropriate `contentMediaType`, depending on tooling.
- **application/problem+json** is used for structured errors following Problem Details.

Using concrete media types makes client generation and testing unambiguous. **OpenAPI does not automatically convert JSON into CSV/PDF**: the backend must genuinely serialize and return the right bytes.

## 7. `Accept` vs. Request `Content-Type`: 406 vs. 415

**Accept** on the request tells the server which representation the client wants back:

~~~http
Accept: text/csv;q=0.9, application/json;q=0.7
~~~

When a client omits `Accept` or sends **Accept: \*/\***, the server can choose a default format (such as JSON), but this must be documented and tested. Key order in OpenAPI **content** is not a content-negotiation algorithm.

**Request `Content-Type`** states what the body sent by the client is:

~~~http
POST /api/v1/products HTTP/1.1
Content-Type: application/json
Accept: application/json

{"sku":"BOOK-44","priceVnd":180000,"status":"ACTIVE"}
~~~

| Case | Result |
| --- | --- |
| GET `Accept: text/csv` | 200 with `text/csv` if supported |
| GET only `Accept: application/xml`, API only supports JSON/CSV | **406** under strict negotiation |
| POST only accepts JSON but `Content-Type: text/plain` | **415 Unsupported Media Type** |
| POST JSON with right media type but invalid content | 400/validation error per contract |
| `Accept` with multiple types and q-values | Select supported type by priority and policy |

Do not describe **Accept, Content-Type, or Authorization** as regular header parameters in OpenAPI. Use **responses.content**, **requestBody.content**, and **securitySchemes**. Error responses when a client only Accepts CSV yet sends an invalid request also need a clear response media type policy, because not every client parses Problem Details JSON.

## 8. Bodyless Responses: 204 and 304

**204 No Content** and **304 Not Modified** carry no body. OpenAPI only needs `description` and `headers`:

~~~yaml
'204':
  description: Deleted successfully, no body

'304':
  description: Representation has not changed
  headers:
    ETag:
      schema: { type: string }
    Cache-Control:
      schema: { type: string }
    Vary:
      schema: { type: string }
~~~

Do not place **content: application/json** or an empty object under 204/304. Conditional GET example:

~~~http
GET /api/v1/products?page=0&size=2 HTTP/1.1
Accept: application/json
If-None-Match: "products-json-3fda"
~~~

~~~http
HTTP/1.1 304 Not Modified
ETag: "products-json-3fda"
Cache-Control: public, max-age=30
Vary: Accept
~~~

Caches/clients reuse the stored representation according to HTTP caching rules. **ETag does not determine TTL**; it enables revalidation. ETags must reflect the exact variant, page/filters, and permissions whenever they affect the bytes.

**201 Created** can include a body and `Location`:

~~~yaml
'201':
  description: Product created
  headers:
    Location:
      required: true
      schema: { type: string, format: uri-reference }
  content:
    application/json:
      schema:
        $ref: '#/components/schemas/Product'
~~~

HTTP does not mandate a JSON body on every 201, but this contract promises one. **202 Accepted** only means accepted for processing with no final result yet; `Location` can point to an operation/status resource.

## 9. Error Bodies Need Their Own Schema

An error response should use media type **application/problem+json** per RFC 9457, rather than reusing the success product schema:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-query",
  "title": "Invalid query",
  "status": 400,
  "detail": "size must be within 1..100",
  "invalidParams": [
    {"name":"size","reason":"Value 200 exceeds limit"}
  ]
}
~~~

**invalidParams** is an API-defined extension, not a mandatory RFC field. A simple schema:

~~~yaml
Problem:
  type: object
  properties:
    type: { type: string, format: uri-reference }
    title: { type: string }
    status: { type: integer }
    detail: { type: string }
    invalidParams:
      type: array
      items:
        type: object
        properties:
          name: { type: string }
          reason: { type: string }
~~~

Shared error responses can live under **components.responses** and be referenced with **$ref**, yet **401/403/409/429** still need distinct semantics documented. 401 needs an appropriate **WWW-Authenticate** challenge, and 429 can include **Retry-After**. Never expose SQL, stack traces, tokens, or internal details in error bodies.

## 10. OpenAPI 3.1: Combining JSON, CSV, and Headers

This example describes a collection GET with two media types, a POST create, and a bodyless DELETE. Security illustrates Bearer auth for writes; catalog GET is public data.

~~~yaml
openapi: 3.1.0
info:
  title: Products API
  version: 1.0.0
paths:
  /api/v1/products:
    get:
      operationId: listProducts
      summary: List products
      description: >
        page starts at 0, max size 100.
        JSON is the default representation.
        CSV exports product rows without page metadata in the body.
      parameters:
        - in: query
          name: page
          schema: { type: integer, minimum: 0, default: 0 }
        - in: query
          name: size
          schema: { type: integer, minimum: 1, maximum: 100, default: 20 }
        - in: header
          name: If-None-Match
          schema: { type: string }
      responses:
        '200':
          description: Product page in requested representation
          headers:
            ETag:
              description: Validator for this representation
              schema: { type: string }
            Cache-Control:
              schema: { type: string }
              example: public, max-age=30
            Vary:
              schema: { type: string }
              example: Accept
            X-Total-Count:
              schema: { type: integer, minimum: 0 }
            Link:
              description: Next page URI if available
              schema: { type: string }
            Content-Disposition:
              description: Suggested filename for CSV when present
              schema: { type: string }
          content:
            application/json:
              schema: { $ref: '#/components/schemas/ProductPage' }
              example:
                items:
                  - id: prod-101
                    sku: BOOK-42
                    priceVnd: 120000
                    status: ACTIVE
                page: 0
                size: 2
                totalItems: 34
            text/csv:
              schema: { type: string }
              example: |
                id,sku,priceVnd,status
                prod-101,BOOK-42,120000,ACTIVE
        '304':
          description: Not modified, no body
          headers:
            ETag:
              schema: { type: string }
            Cache-Control:
              schema: { type: string }
            Vary:
              schema: { type: string }
        '400':
          description: Invalid query
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/Problem' }
        '406':
          description: No media type satisfies Accept
    post:
      operationId: createProduct
      summary: Create a product
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/CreateProduct' }
      responses:
        '201':
          description: Product created
          headers:
            Location:
              required: true
              schema: { type: string, format: uri-reference }
          content:
            application/json:
              schema: { $ref: '#/components/schemas/Product' }
        '400':
          description: Invalid JSON or data
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/Problem' }
        '401':
          description: Unauthenticated
          headers:
            WWW-Authenticate:
              schema: { type: string }
        '403': { description: Forbidden }
        '409': { description: SKU conflict }
        '415': { description: Unsupported request Content-Type }
  /api/v1/products/{id}:
    delete:
      operationId: deleteProduct
      summary: Delete product
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string }
      responses:
        '204':
          description: Deleted successfully, no body
        '401': { description: Unauthenticated }
        '403': { description: Forbidden }
        '404': { description: Product not found }
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    Product:
      type: object
      required: [id, sku, priceVnd, status]
      properties:
        id: { type: string }
        sku: { type: string }
        priceVnd: { type: integer, format: int64, minimum: 0 }
        status:
          type: string
          enum: [ACTIVE, INACTIVE]
    CreateProduct:
      type: object
      additionalProperties: false
      required: [sku, priceVnd, status]
      properties:
        sku: { type: string, minLength: 1 }
        priceVnd: { type: integer, format: int64, minimum: 0 }
        status:
          type: string
          enum: [ACTIVE, INACTIVE]
    ProductPage:
      type: object
      required: [items, page, size, totalItems]
      properties:
        items:
          type: array
          items: { $ref: '#/components/schemas/Product' }
        page: { type: integer, minimum: 0 }
        size: { type: integer, minimum: 1 }
        totalItems: { type: integer, format: int64, minimum: 0 }
    Problem:
      type: object
      properties:
        type: { type: string, format: uri-reference }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
~~~

**Points to verify:** 200 has only **one Response Object** with **two content entries**; 204/304 have no body; 201 includes `Location` per contract; 400 returns Problem Details. OpenAPI can reuse **components.headers** and **components.responses** via `$ref` when semantics match. Do not treat declaring schemas and security schemes as proof that code implements them properly.

## 11. Java/Spring: Two GETs by `Accept`, One Contract

Example using Java 17+, Spring Boot 3.x, Jackson. **ProductService** and **CsvEncoder** are custom application components.

~~~java
public record ProductView(
        String id, String sku, long priceVnd, String status) {}

public record ProductPage(
        List<ProductView> items, int page, int size, long totalItems) {}

@RestController
@RequestMapping("/api/v1/products")
public class ProductController {
    private final ProductService service;
    private final ObjectMapper mapper;
    private final CsvEncoder csv;

    // Constructor injection omitted.

    @GetMapping(produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<byte[]> json(
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size,
            WebRequest request) throws JsonProcessingException {

        ProductPage data = readPage(page, size);
        return respond(data, MediaType.APPLICATION_JSON,
                mapper.writeValueAsBytes(data), request, false);
    }

    @GetMapping(produces = "text/csv")
    public ResponseEntity<byte[]> csv(
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size,
            WebRequest request) {

        ProductPage data = readPage(page, size);
        return respond(data,
            MediaType.parseMediaType("text/csv;charset=UTF-8"),
            csv.renderUtf8(data.items()), request, true);
    }

    private ProductPage readPage(int page, int size) {
        if (page < 0 || size < 1 || size > 100) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid page or size");
        }
        return service.listPublic(page, size);
    }

    private ResponseEntity<byte[]> respond(
            ProductPage data, MediaType media,
            byte[] bytes, WebRequest request, boolean download) {

        String etag = "\"" + sha256Hex(bytes) + "\"";
        CacheControl policy =
            CacheControl.maxAge(Duration.ofSeconds(30)).cachePublic();

        if (request.checkNotModified(etag)) {
            return ResponseEntity.status(HttpStatus.NOT_MODIFIED)
                .eTag(etag).cacheControl(policy)
                .varyBy(HttpHeaders.ACCEPT).build();
        }

        ResponseEntity.BodyBuilder builder = ResponseEntity.ok()
            .contentType(media)
            .cacheControl(policy)
            .varyBy(HttpHeaders.ACCEPT)
            .eTag(etag)
            .header("X-Total-Count",
                    Long.toString(data.totalItems()));

        if (download) {
            builder.header(HttpHeaders.CONTENT_DISPOSITION,
                "attachment; filename=\"products.csv\"");
        }
        return builder.body(bytes);
    }

    private static String sha256Hex(byte[] bytes) {
        try {
            return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(ex);
        }
    }
}
~~~

Spring MVC/HTTP, Java `Duration`, `HexFormat`, `MessageDigest`, Jackson, and collection imports are required; this illustrative snippet is not a complete project. The two handlers differ in **produces** while sharing the same URI. The HTTP response is serialized first and then hashed over the **exact bytes** to compute a strong ETag per variant, avoiding sharing JSON's validator with CSV.

Test the default JSON behavior when `Accept` is unspecified and 406 when no supported format matches. For large collections, serializing and hashing on every request has a cost; you can use a reliable representation version provided it is guaranteed to change on any body modification. Never apply **public, max-age=30** to user/tenant-private data.

### Creating and Deleting Resources

~~~java
@PostMapping(
    consumes = MediaType.APPLICATION_JSON_VALUE,
    produces = MediaType.APPLICATION_JSON_VALUE)
public ResponseEntity<ProductView> create(
        @Valid @RequestBody CreateProductRequest body,
        Authentication caller) {

    ProductView created = service.createAuthorized(caller, body);
    URI location = URI.create("/api/v1/products/" + created.id());
    return ResponseEntity.created(location).body(created);
}

@DeleteMapping("/{id}")
public ResponseEntity<Void> delete(
        @PathVariable String id, Authentication caller) {
    service.deleteAuthorized(caller, id);
    return ResponseEntity.noContent().build();
}
~~~

**CreateProductRequest** and the authorization-enforcing services must be implemented in the real application. Return 201 only after the creation transaction has committed; `Location` must be valid and never built from an untrusted host. **204 has no JSON body**.

## 12. CSV, Authorization, and Caching Must Accompany Responses

CSV is not simply joining strings with commas. Text containing commas, quotes, or newlines must be quoted and escaped; untrusted input starting with **=, +, -, @** can be interpreted as formulas by spreadsheets. Simple helper:

~~~java
static String csvCell(String text) {
    String value = text == null ? "" : text;
    if (!value.isEmpty()
            && "=+-@\t\r".indexOf(value.charAt(0)) >= 0) {
        value = "'" + value;
    }
    return "\"" + value.replace("\"", "\"\"") + "\"";
}
~~~

This is only an initial defense layer and must be tested against target spreadsheets/consumers, Unicode, whitespace, control characters, and data export policies. Never treat a single quoting helper as absolute protection against CSV injection.

**Headers can also leak data:** `X-Total-Count` counting out-of-scope records; `Location`/`Link` revealing another tenant's ID; `ETag`/cache keys mixing responses across users; `Content-Disposition` containing unsafe filenames. Enforce authorization before counting/pagination and before replaying cached responses. Private data should use appropriate **Cache-Control: private/no-store**, never shared public caching just because URIs match.

For cross-origin frontends, JS cannot read every response header automatically. If clients need **Location, ETag, X-Total-Count**, configure **Access-Control-Expose-Headers** and CORS for trusted origins. **securitySchemes** in OpenAPI only describe authentication methods and do not enforce authorization.

## 13. Testing HTTP Responses with MockMvc

Contract tests must verify **status, Content-Type, headers, schemas, and body/no-body** against a real server, not just invoke serializers.

~~~java
@Test
void jsonReturnsHeadersAndItems() throws Exception {
    mockMvc.perform(get("/api/v1/products")
            .param("page", "0").param("size", "2")
            .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
        .andExpect(header().exists("ETag"))
        .andExpect(header().exists("X-Total-Count"))
        .andExpect(jsonPath("$.items").isArray());
}

@Test
void csvIsSelectedByAccept() throws Exception {
    mockMvc.perform(get("/api/v1/products").accept("text/csv"))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith("text/csv"))
        .andExpect(header().exists("Content-Disposition"))
        .andExpect(content().string(startsWith(
                "id,sku,priceVnd,status")));
}

@Test
void unsupportedAcceptGets406() throws Exception {
    mockMvc.perform(get("/api/v1/products")
            .accept(MediaType.APPLICATION_XML))
        .andExpect(status().isNotAcceptable());
}

@Test
void matchingEtagGets304WithoutBody() throws Exception {
    MvcResult first = mockMvc.perform(get("/api/v1/products")
            .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk()).andReturn();
    String etag = first.getResponse().getHeader("ETag");

    mockMvc.perform(get("/api/v1/products")
            .accept(MediaType.APPLICATION_JSON)
            .header("If-None-Match", etag))
        .andExpect(status().isNotModified())
        .andExpect(content().string(""));
}
~~~

These examples require real fixtures, imports, and Spring configuration. Additional tests must confirm **201 with `Location`**, **204 with no body**, **415 on POST with wrong `Content-Type`**, **409 on duplicate SKU**, and **400 returning Problem Details** when published in the contract. With Spring Security, create a principal with valid roles; never disable authorization just to make tests pass.

| Additional Test | Invariant to Prove |
| --- | --- |
| JSON ETag sent on a CSV request | Does not erroneously return 304 by mixing variants |
| Empty page | 200 with empty `items` / CSV header row per contract |
| CSV data containing commas/quotes or formulas | Encoder and spreadsheet handling remain safe |
| Two tenants | No leakage of counts, `Location`, `Link`, cache, or unauthorized bodies |
| Cross-origin browser | Only exposes headers permitted by CORS policy |
| CDN/proxy integration | Cache respects `Vary`, `ETag`, and permissions |
| OpenAPI vs. runtime | Every status code, header, media type, and schema matches |

Run an **OpenAPI linter/schema validator** in CI combined with HTTP server integration tests. Whenever code adds media types or changes status codes, update the spec and tests together.

## 14. Exercise: Returning Orders as JSON and CSV

Design a multi-tenant contract:

~~~text
GET /api/v1/orders?status=PAID&page=0&size=25
POST /api/v1/orders
DELETE /api/v1/orders/{id}
~~~

GET supports **application/json** and **text/csv**; POST accepts JSON and returns **201 + Location**; DELETE returns **204**. Orders belong to a tenant, and CSV includes a client-supplied recipient name.

Complete the following:

1. Write **responses** for 200, 201, 204, 304, and appropriate errors 400/401/403/404/406/409/415.
2. Describe **two media types under one 200 response**, including JSON schema and CSV UTF-8/quoting/header-row rules.
3. Declare **Location, ETag, Cache-Control, Vary, X-Total-Count, Content-Disposition**, without placing `Content-Type` inside the headers map.
4. Design ETags scoped by **tenant, filter, page, media type** and a **private/no-store** policy for private data; 304 has no body.
5. Write a Spring controller with **produces JSON/CSV**, POST **consumes JSON**, DELETE returning 204, and proper authorization.
6. Write at least 8 tests: 200 JSON/CSV, 406, 415, 201 `Location`, 204, 304, and cross-tenant isolation T1/T2; include a CSV injection test.
7. Validate the OpenAPI document with a schema checker and compare it against runtime responses.

**Deliverables:** OpenAPI 3.1 spec, HTTP examples, Java/Spring code, test matrix, and security/caching notes.

## 15. Checklist and Conclusion

Before publishing an API, verify: **accurate descriptions per status**, **headers** with clear schemas and presence conditions, **media types grouped under the same response code**, **no content declared on 204/304**, **Accept/Content-Type clearly distinguished**, **406/415** tested, Problem Details free of data leaks, and **Vary/ETag/cache** preserving variants and permission scopes.

**Core takeaway:** OpenAPI describes responses via **responses → status → headers + content[media type]**. When Spring implementations and HTTP tests follow that exact structure, clients know precisely **when to read a body, when to read only headers, which format is being returned, and which error codes to handle**.
