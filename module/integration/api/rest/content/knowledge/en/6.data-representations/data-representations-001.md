# Separating Resources from JSON, XML, or Binary Representations

## 1. The problem: one invoice, multiple exchange formats

A sales system has an invoice `inv-1042`. The web application needs to read structured data to render the UI; the accounting partner consumes XML; the customer needs to download a PDF copy. If each requirement leads to a separate business model and a separate set of pricing calculation rules, the system can easily return three different results for the same invoice.

In the **Data Representations** chapter of the `INTEGRATION_API_REST` module, this lesson draws the boundary between the object managed by the API and the data format transmitted over HTTP. That boundary helps keep resource, URI, method, status code, and data contract design consistent, while laying the foundation for caching, authorization, OpenAPI, and API testing with Java/Spring or equivalent technologies.

After this lesson, you will be able to:

- Distinguish between a resource, resource state, a representation, and stored data.
- Use a single URI to serve appropriate representations to multiple clients.
- Correctly interpret `Accept`, `Content-Type`, `Content-Encoding`, and related errors.
- Separate business logic from DTOs, serializers, and binary document renderers.
- Determine when an export should become its own resource with an independent lifecycle.

## 2. Resource and representation are two distinct concepts

A **resource** is an object or concept that the API exposes for interaction through an identifier. A **representation** consists of data and metadata describing the state being transferred. A single resource can have multiple representations. This distinction is defined in [RFC 9110, Sections 3.1–3.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-3.1).

Using the invoice example:

| Concept | Example | Design responsibility |
| --- | --- | --- |
| Resource | Invoice `inv-1042` | Define the object, access control, and business lifecycle |
| Resource URI | `/invoices/inv-1042` | Provide a stable address for client interaction |
| Business state | Issued, total amount 1,250,000 VND | Enforce calculation rules and state transitions |
| Representation | JSON, XML, PDF of the invoice | Select published data and formatting rules |
| Stored data | Tables `invoice`, `invoice_line`, `payment` | Serve internal data organization |
| In-memory object | Java entity or domain object | Execute application logic and associations |

An invoice may be aggregated from multiple tables, a tax service, and a payment service. Therefore, a resource does not have to correspond one-to-one with a database row. Conversely, an entity may contain internal notes, optimistic locking versions, or operational metadata that the API does not publish.

A representation also does not have to be a full copy of all state. A list view only needs the invoice ID and total amount; a detail view also needs line items. However, each published form must have a clear contract so clients know which data is present and what it means.

```mermaid
flowchart LR
    URI["/invoices/inv-1042"] --> AUTH["Authentication and authorization"]
    AUTH --> QUERY["Read the same business state"]
    QUERY --> VIEW["Publishable data model"]
    VIEW --> JSON["JSON serializer"]
    VIEW --> XML["XML serializer"]
    VIEW --> PDF["PDF renderer"]
    JSON --> J["application/json"]
    XML --> X["application/xml"]
    PDF --> P["application/pdf"]
```

In this diagram, permission to read the invoice is decided before data reaches the representation builders. Adding PDF does not create a path that bypasses authorization.

## 3. Running example: one URI, three representations

Suppose the API publishes a simplified invoice contract containing the identifier, customer, status, issue timestamp, total amount, and a link to the invoice itself. The examples below are reads of the same state; unrelated headers have been omitted.

### 3.1. JSON representation for the application

The client requests:

```http
GET /invoices/inv-1042 HTTP/1.1
Host: api.example.com
Accept: application/json
```

The server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept
Cache-Control: no-store

{
  "id": "inv-1042",
  "customerId": "cus-27",
  "status": "ISSUED",
  "issuedAt": "2026-11-17T08:30:00Z",
  "total": {
    "amount": "1250000",
    "currency": "VND"
  },
  "links": {
    "self": "/invoices/inv-1042"
  }
}
```

The `status` field in JSON is the business status of the invoice. It differs from the HTTP `200` status code, which indicates the outcome of processing the read request.

### 3.2. XML representation for the partner

The client still reads the same URI:

```http
GET /invoices/inv-1042 HTTP/1.1
Host: api.example.com
Accept: application/xml
```

The server returns an XML structure with corresponding semantics:

```http
HTTP/1.1 200 OK
Content-Type: application/xml
Vary: Accept
Cache-Control: no-store

<?xml version="1.0" encoding="UTF-8"?>
<invoice>
  <id>inv-1042</id>
  <customerId>cus-27</customerId>
  <status>ISSUED</status>
  <issuedAt>2026-11-17T08:30:00Z</issuedAt>
  <total>
    <amount>1250000</amount>
    <currency>VND</currency>
  </total>
  <links>
    <self>/invoices/inv-1042</self>
  </links>
</invoice>
```

The development team must decide on the root element name, how collections are represented, namespaces, and null or empty values. Letting a library automatically convert an object to XML is not enough to guarantee that the output matches the partner contract.

### 3.3. PDF representation for the recipient

```http
GET /invoices/inv-1042 HTTP/1.1
Host: api.example.com
Accept: application/pdf
```

The response headers might be:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice-inv-1042.pdf"
Vary: Accept
Cache-Control: no-store
```

The body of this response consists of the actual PDF bytes. Do not put a JSON string containing a filename in the body and label it `Content-Type: application/pdf`. `Content-Disposition` helps determine how the file is downloaded or named; it does not replace the media type.

In this design, the PDF is a presentation rendered from the same invoice state. Layout, fonts, and item positioning may differ from JSON/XML, but the invoice ID, amount, and status must match the same data snapshot. If rendering the PDF requires calling multiple services again, avoid mixing data from different points in time.

## 4. Identify by object, select representation by contract

A group of endpoints often emerges when design starts from export actions:

```text
/getInvoiceJson?id=inv-1042
/getInvoiceXml?id=inv-1042
/downloadInvoicePdf?id=inv-1042
```

With the model where one invoice has multiple representations, you can use:

```text
GET /invoices/inv-1042
Accept: application/json | application/xml | application/pdf
```

Then invoice lookup, permission checks, and missing-invoice handling share a single control point. Adding a new presentation format does not force clients using JSON to change their URI.

Suffixes such as `.json`, `.xml`, or a `?format=pdf` parameter can still be deliberate choices—for example, for clients that cannot easily customize headers or file distribution systems with established conventions. However, they create distinct URIs and require clear policies for linking, caching, and selection precedence. If the API supports both `format` and `Accept`, it must document how conflicts between them are resolved.

You cannot conclude that a URI ending in `.pdf` violates REST based solely on its syntax. The question to answer is what that URI identifies and what behavior clients are guaranteed.

### When is an export its own resource?

Compare two requirements:

| Need | Potentially suitable design |
| --- | --- |
| View the current invoice as a PDF, rendered on read | `GET /invoices/{id}` with `Accept: application/pdf` |
| Track an export job for millions of invoices | Create and track `/invoice-exports/{exportId}` |
| Download a signed document with its own archive ID and retention period | Identify `/documents/{documentId}` and link from the invoice |
| View published document versions | Define explicit version resources or versioned URIs |

When a document has its own identifier, processing status, access control, or storage lifecycle, modeling it as a separate resource usually makes the contract more accurate. This decision comes from the domain, not merely from the fact that the output bytes are binary.

## 5. Distinguish data-control headers

### 5.1. `Accept` and `Content-Type`

`Accept` in a request states the media types the client wants to receive; `Content-Type` describes the content type actually sent in the corresponding message. These are two different directions of data exchange. Definitions can be found in [RFC 9110, Section 8.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.3) and [Section 12.5.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.1).

For example, a client sends a request to create an invoice in JSON but wants the result in XML:

```http
POST /invoices HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/xml

{
  "customerId": "cus-27",
  "lines": [
    { "productId": "prd-9", "quantity": 2 }
  ]
}
```

Under this example's contract, the server reads JSON to create the business command. If creation succeeds and returns the new invoice in XML, the response uses `201 Created`, `Location` pointing to the new invoice URI, and `Content-Type: application/xml`. The request does not need to be sent in XML to receive XML.

| Position | Header | Practical question |
| --- | --- | --- |
| Request with body | `Content-Type` | Which reader should the server use for the data sent by the client? |
| Request | `Accept` | Which successful response types does the client accept? |
| Response with body | `Content-Type` | Which reader does the client need for the received data? |

Attaching `Content-Type: application/json` to a GET request without a body is not how you ask the server to return JSON. The client needs to send `Accept: application/json`.

### 5.2. Content negotiation policy

This lesson adopts an API policy: default to JSON if no preference is given; if the client specifies unsupported types, return `406`. This policy must be configured and documented in the contract. HTTP allows a server to ignore negotiation preferences in certain cases, so not every server returning a type outside `Accept` violates the protocol. [RFC 9110, Section 12.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.4).

The following example expresses preference weights:

```http
Accept: application/xml;q=1, application/json;q=0.8
```

In this API, XML is preferred if available; if only JSON is supported, JSON is still an acceptable choice for the client. With `q=0`, a type is excluded from selection under this policy that honors `Accept`. When priorities tie, the API must have a documented, deterministic tie-breaking rule.

In application code, avoid parsing the entire header with a simple `contains("json")` check. That approach easily picks the wrong type when `q=0`, wildcards, or media type parameters are present. Use the framework's negotiation mechanism and configure an explicit default policy.

### 5.3. `406`, `415`, and `400` solve different problems

Suppose the read endpoint supports JSON/XML/PDF and the create endpoint only accepts JSON:

| Situation under this contract | Appropriate response | Client fix |
| --- | --- | --- |
| GET with `Accept: image/png` | `406 Not Acceptable` | Choose a supported response type |
| POST with XML body and `Content-Type: application/xml` | `415 Unsupported Media Type` | Send the body using a media type the endpoint accepts |
| POST declaring JSON but body is missing a closing brace | `400 Bad Request` | Fix the payload syntax |
| POST with valid JSON but item quantity is 0 | Validation error code per contract, e.g. `422 Unprocessable Content` | Fix the business value |

Do not collapse all read/write data errors into `500`. Also do not label a JSON error message as XML. If the API uses a dedicated media type for errors, that policy must be documented, including cases where `Accept` cannot be satisfied and error responses without a body.

### 5.4. Media type differs from compression

A client can receive compressed JSON:

```http
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept, Accept-Encoding
```

In this design, the client decompresses gzip and then parses JSON. If an endpoint serves a `.gz` file as a downloadable object, that is a different file contract. Do not choose `application/octet-stream` just because JSON has been compressed.

## 6. Data contracts must preserve meaning across formats

JSON and XML only provide structure. Parties still need to agree on the meaning of each field. The invoice example above uses the following conventions:

| Field | Example convention | Purpose |
| --- | --- | --- |
| `id`, `customerId` | Identifier string carrying no calculation rules | Clients do not depend on database key types |
| `status` | One of `ISSUED`, `PAID`, `CANCELLED` | Clear set of business values |
| `issuedAt` | UTC timestamp string, e.g. `2026-11-17T08:30:00Z` | Avoid depending on machine default timezone |
| `total.amount` | Digit string, non-negative whole VND amount | Avoid floating-point conversion on the client |
| `total.currency` | `VND` within the scope of this example | State the currency unit of the monetary value |
| `links.self` | Reference URI to the invoice | Allow clients to locate the resource link |

Choosing a string for `amount` is an example contract decision. Another API might use an integer in the smallest currency unit, as long as limits and units are published. When expanding to multiple currencies, define fractional rules or minor units; do not assume every currency has two decimal places.

JSON has no native date-time or currency type. Furthermore, exact representation of large numbers depends on the parser implementation; UTF-8 is required for JSON exchanged across open systems. These characteristics must be considered when building the contract. [RFC 8259, Sections 6–8](https://www.rfc-editor.org/rfc/rfc8259.html#section-6).

### Distinguish absent, `null`, and empty

Suppose a recipient note is added later:

```json
{ "note": null }
```

```json
{ "note": "" }
```

```json
{}
```

These are three distinct structures. The contract must state clearly whether `note` is required, whether `null` is allowed, and whether an empty string is valid. In XML, omitting `<note>`, including `<note/>`, or using a null-representation mechanism must also be defined accordingly.

For partial updates, this distinction matters even more: omitting a field may mean leaving it unchanged, while `null` may mean clearing it. Do not infer update rules just because two outputs look similar. The media type and update operation contract determine that meaning.

### Changing formats does not create a new business version

Switching the same information from JSON to XML is a representation change. Changing `amount` from VND to thousands of VND, changing the meaning of `status`, or removing a required field is a contract change. The same `application/json` media type can still carry two incompatible contracts.

Clients should read published fields and not depend on JSON property order. The server must assess client impact when changing enums, required fields, data types, or nested structures. A change that looks like a mere serializer configuration tweak can still break integrations.

## 7. Separate domain, DTO, and representation builders in Java/Spring

A processing flow can be organized as follows:

```text
HTTP request
  -> select operation and media type
  -> check authorization, execute use case
  -> retrieve consistent business data
  -> map to publishable DTO
  -> serialize JSON/XML or render PDF
  -> HTTP response
```

For write requests, the flow goes from decoder into request DTO, validation, and business command. Do not take every field sent by the client and assign it directly onto an entity. Fields like `approvedBy`, `internalCost`, or server-calculated totals do not become client-writable simply because an entity has setters.

### 7.1. A response model independent of persistence

The following Java snippet illustrates data mapping. `InvoiceSnapshot` is the read result from the business layer; the example uses Java 17 or later with records. The business layer guarantees that an issued invoice has `issuedAt` and a non-negative integer VND amount.

```java
import java.time.Instant;

record InvoiceSnapshot(
        String id,
        String customerId,
        String status,
        Instant issuedAt,
        long totalVnd) {
}

record MoneyView(String amount, String currency) {
}

record LinksView(String self) {
}

record InvoiceView(
        String id,
        String customerId,
        String status,
        String issuedAt,
        MoneyView total,
        LinksView links) {

    static InvoiceView from(InvoiceSnapshot invoice) {
        return new InvoiceView(
                invoice.id(),
                invoice.customerId(),
                invoice.status(),
                invoice.issuedAt().toString(),
                new MoneyView(Long.toString(invoice.totalVnd()), "VND"),
                new LinksView("/invoices/" + invoice.id()));
    }
}
```

The example assumes invoice IDs use a safe character set such as `inv-1042`. If identifiers can contain special characters, use a URI builder to encode path segments properly. In a real application, records and controllers are placed in appropriate files and packages; combining all illustrative snippets does not form a single complete Java file.

Separating DTOs keeps the public schema independent of new columns added to the database. DTOs also prevent accidentally serializing ORM relationships, circular references, private data, or lazy-loading details.

### 7.2. Controller selects representation, sharing the same data source

Spring MVC uses `produces` to restrict response types, `consumes` to restrict request body types, and `HttpMessageConverter` to read/write bodies. These mechanisms are described in [Spring's request mapping documentation](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html) and [HTTP message conversion documentation](https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html).

The example below uses a preconfigured JSON converter. XML and PDF are built into bytes by application-provided components so the boundary of each representation is explicit:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

interface InvoiceQueries {
    // Implementations must check read permission for the current principal.
    InvoiceSnapshot findVisibleToCurrentUser(String id);
}

interface InvoiceXmlWriter {
    // Produce UTF-8 XML matching the published schema using an XML library.
    byte[] writeUtf8(InvoiceView invoice);
}

interface InvoicePdfRenderer {
    // Produce a valid PDF document from the same publishable data.
    byte[] render(InvoiceView invoice);
}

@RestController
@RequestMapping("/invoices")
public class InvoiceController {
    private final InvoiceQueries queries;
    private final InvoiceXmlWriter xmlWriter;
    private final InvoicePdfRenderer pdfRenderer;

    public InvoiceController(
            InvoiceQueries queries,
            InvoiceXmlWriter xmlWriter,
            InvoicePdfRenderer pdfRenderer) {
        this.queries = queries;
        this.xmlWriter = xmlWriter;
        this.pdfRenderer = pdfRenderer;
    }

    @GetMapping(value = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<InvoiceView> getJson(@PathVariable("id") String id) {
        return response(load(id), MediaType.APPLICATION_JSON);
    }

    @GetMapping(value = "/{id}", produces = MediaType.APPLICATION_XML_VALUE)
    public ResponseEntity<byte[]> getXml(@PathVariable("id") String id) {
        return response(xmlWriter.writeUtf8(load(id)), MediaType.APPLICATION_XML);
    }

    @GetMapping(value = "/{id}", produces = MediaType.APPLICATION_PDF_VALUE)
    public ResponseEntity<byte[]> getPdf(@PathVariable("id") String id) {
        return response(pdfRenderer.render(load(id)), MediaType.APPLICATION_PDF);
    }

    private InvoiceView load(String id) {
        return InvoiceView.from(queries.findVisibleToCurrentUser(id));
    }

    private <T> ResponseEntity<T> response(T body, MediaType mediaType) {
        return ResponseEntity.ok()
                .contentType(mediaType)
                .header(HttpHeaders.VARY, HttpHeaders.ACCEPT)
                .cacheControl(CacheControl.noStore())
                .body(body);
    }
}
```

Handlers with the same method and path are distinguished by `produces`. This example requires beans implementing the three interfaces, a record-compatible JSON converter, and a byte-array converter. It also requires configuring JSON precedence when a request omits `Accept` or sends `*/*`; do not rely on method declaration order as a default rule.

If you choose to let Spring serialize the same DTO directly to both JSON and XML, you must install and configure the appropriate XML converter while controlling root elements, collections, and nulls. Simply adding `application/xml` to `produces` does not guarantee that XML is generated according to the contract. Separate DTOs per format can be used when needed; pricing calculation and authorization logic remain shared.

The controller above focuses on the happy path. Mapping for not-found, access-denied, `406`, and document rendering failures must be added in the application's error-handling layer. Media type values, actual bodies, and error responses should be verified after the application is fully configured.

## 8. Binary data: choosing the right object and transfer approach

All data on the wire ultimately consists of bytes. When designers say "binary representation," they usually want to distinguish PDFs, images, audio, or a binary encoding format from text-based JSON/XML.

| Option | When appropriate | What must be published |
| --- | --- | --- |
| JSON | Structured application data, broad client support | Schema, data types, and value rules |
| XML | Integrations with schemas/namespaces or partner requirements | Element structure, namespaces, and validation rules |
| PDF, image, audio | Clients need a document or media content directly | Exact media type, size, and download behavior |
| Binary structured format | Both sides have compatible codecs and schemas | Encoding format, schema, and evolution strategy |

### Avoid embedding large files as Base64

A structure like the following can be used for small data under a dedicated contract:

```json
{
  "id": "doc-81",
  "fileName": "invoice.pdf",
  "contentBase64": "..."
}
```

It increases payload size and requires clients to decode before use. Base64 uses roughly four characters for every three input bytes, excluding the outer JSON and before compression. For large files, consider returning bytes directly or providing a link to a content resource protected by access control.

The `byte[]` pattern in the controller is only suitable for illustration or sufficiently small data. For large files, use an appropriate streaming mechanism instead of loading the entire file onto the heap, and handle download cancellation and resource cleanup. Do not add `Accept-Ranges: bytes` unless the system implements byte-range reads.

For XML input, configure the parser not to arbitrarily fetch external entities or network resources. For binary file input, enforce size limits and validate the actual format. Separating resource from representation does not remove the responsibility to validate untrusted input.

## 9. Caches store a specific representation

Suppose the system begins allowing private client caches to store invoice responses. Client A chooses JSON and Client B chooses XML. If the cache keys solely on URI and ignores `Accept`, one client may receive a structure intended for the other.

`Vary: Accept` adds the header selection dimension to matching stored responses. Caching rules for `Vary` are defined in [RFC 9111, Section 4.1](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.1). Send this header consistently even on default responses. When compression also participates in selection, retain the `Accept-Encoding` dimension as well.

An illustrative pair of validators might be:

```http
Content-Type: application/json
ETag: "inv-1042-json-a91f"
Vary: Accept
Cache-Control: private, max-age=60
```

```http
Content-Type: application/xml
ETag: "inv-1042-xml-b73c"
Vary: Accept
Cache-Control: private, max-age=60
```

The two ETag values above only illustrate the idea; the suffixes are not a hashing algorithm to copy verbatim into an application. With strong ETags, generation must distinguish different representation data, even if only the template or serialization changes. Do not share a single strong ETag simply because JSON and XML are built from the same database row version.

A client that cached JSON should revalidate within the same JSON selection context:

```http
GET /invoices/inv-1042 HTTP/1.1
Host: api.example.com
Accept: application/json
If-None-Match: "inv-1042-json-a91f"
```

If the revalidation condition is satisfied, the client may reuse the stored representation upon a `304` response. Do not use a validator obtained from a PDF copy to conclude that all other representations are still valid. The distinction between strong/weak validators and content-coded representations is explained in [RFC 9110, Section 8.8](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.8).

The earlier success examples and controller use `no-store`, so implementing this cache flow is not required to use them. When caching is enabled, choose the policy according to data sensitivity. `Vary` does not replace authorization and does not isolate data across users; `private`, `no-store`, and application cache layout must be decided separately. `private` allows private caches to store when other conditions are met, whereas `no-store` forbids storing the response. [RFC 9111, Section 5.2.2](https://www.rfc-editor.org/rfc/rfc9111.html#section-5.2.2).

## 10. Describe multiple representations in OpenAPI

In OpenAPI, a response can describe multiple media types under `content`. JSON/XML can reference the same logical schema when mapping aligns; PDF is file data. Describing `content` and binary files below uses [OpenAPI 3.0.3](https://spec.openapis.org/oas/v3.0.3.html#media-type-object).

The abbreviated specification below only describes the read path and status codes directly related to representations. A production specification also needs security policies and application error responses.

```yaml
openapi: 3.0.3
info:
  title: Invoice Representation Example
  version: 1.0.0
paths:
  /invoices/{id}:
    get:
      summary: Read an invoice in the media type accepted by the client
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Invoice representation
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Invoice'
            application/xml:
              schema:
                $ref: '#/components/schemas/Invoice'
            application/pdf:
              schema:
                type: string
                format: binary
        '406':
          description: Cannot provide a media type accepted by the client
components:
  schemas:
    Invoice:
      type: object
      xml:
        name: invoice
      required: [id, customerId, status, issuedAt, total, links]
      properties:
        id:
          type: string
          example: inv-1042
        customerId:
          type: string
          example: cus-27
        status:
          type: string
          enum: [ISSUED, PAID, CANCELLED]
        issuedAt:
          type: string
          format: date-time
        total:
          type: object
          required: [amount, currency]
          properties:
            amount:
              type: string
              pattern: '^[0-9]+$'
              example: '1250000'
            currency:
              type: string
              enum: [VND]
        links:
          type: object
          required: [self]
          properties:
            self:
              type: string
              example: /invoices/inv-1042
```

`format: binary` here describes a file in an OpenAPI 3.0.3 response; it does not require wrapping the PDF in a JSON string. For write requests, declare accepted media types under `requestBody.content`, independent of the response media type list.

The specification should also document default and precedence rules when the client sends multiple media types. Listing JSON before XML in documentation is not enough to configure server behavior. Response examples, serializer configuration, and OpenAPI schemas must describe the same contract.

## 11. Verify the contract over HTTP

When implementing this lesson as an application, you can test manually with the following commands. This is a practical guide; hostnames, invoices, and credentials must be replaced for your actual environment. Use `curl.exe` on Windows to avoid confusion with the PowerShell alias.

```powershell
curl.exe -i -H "Accept: application/json" "https://api.example.com/invoices/inv-1042"
```

```powershell
curl.exe -i -H "Accept: application/xml" "https://api.example.com/invoices/inv-1042"
```

```powershell
curl.exe --fail --dump-header - -H "Accept: application/pdf" --output "invoice-inv-1042.pdf" "https://api.example.com/invoices/inv-1042"
```

The PDF command writes the file to the current directory and prints headers to the terminal. Checking only the filename or extension is insufficient: verify the status, `Content-Type`, and that the PDF opens in an appropriate viewer.

Integration test cases should focus on the boundary between resource and representation:

| Scenario | What to observe |
| --- | --- |
| Read JSON and XML on the same fixed data | Same identifier, status, and total after parsing |
| Read PDF on that data | Valid document with matching invoice details |
| Omit `Accept` or send `*/*` | Default JSON policy behaves consistently |
| Accept only an unsupported media type | Receive `406` per contract |
| Send a request body type not supported by the endpoint | Receive `415`, no data written |
| Send malformed syntax for the declared body type | Receive syntax error per contract, e.g. `400` |
| Read another user's invoice in each format | Same authorization policy, no leaks via PDF/XML |
| Read a non-existent invoice | Same not-found handling across formats |
| Change template or serializer when caching is enabled | Validators and cache variants remain consistent |

For JSON/XML, comparing parsed values is usually more meaningful than comparing raw strings: whitespace and property order are not business requirements. For PDF, avoid using full-byte equality as the sole criterion because renderers may embed dynamic metadata. Inspect document structure and key details with appropriate tools.

Write requests also need tests for business command consistency. A `PUT` does not lose or gain idempotency merely by switching the body from JSON to XML; the operation contract and state handling determine that. Similarly, retrying a create command requires an appropriate deduplication policy, which cannot be solved by the serializer alone.

## 12. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Recalculating total inside each JSON/XML/PDF handler | Same invoice returns different results | Use a shared use case and shared business data |
| Returning ORM entities directly | Exposes internal fields, associations, and persistence coupling | Map to DTOs per public contract |
| Using request `Content-Type` to select response format | Sending JSON prevents properly requesting XML | Separate body reading from response selection |
| Changing `Content-Type` label while keeping the same body | Client uses the wrong parser | Generate properly formatted data and set the matching media type |
| Treating binary as synonymous with `application/octet-stream` | Loses specific content type information | Use `application/pdf`, `image/png`, or a specific defined type |
| Enforcing permissions only in the JSON handler | XML/PDF can become a leak path | Check permissions in the shared use case |
| Enabling caching while ignoring the `Accept` selection dimension | Clients receive the wrong cached representation | Use `Vary` and configure caching properly |
| Assuming every export is only a current representation | Cannot manage jobs, signatures, or versions | Create document/job resources when they have an independent lifecycle |

## 13. Applying this when designing a new endpoint

Before choosing JSON, XML, or binary, write down clearly what object is being identified, what state may be published, and who is allowed to read or modify that state. Then identify which representation each client group needs and whether they are viewing the same state or accessing documents with an independent lifecycle.

Once the boundary is clear, define the public schema, data mappings, input/output media types, negotiation policy, and error codes. Every representation of the same business entity must go through appropriate calculation rules and permission checks. If caching is used, design variant distinction and validators alongside the representation contract.

In the invoice example, the identifier `inv-1042` and business rules remain the shared core. JSON serves the application, XML serves the partner, and PDF serves document reading; each form has its own builder while relying on the invoice's publishable data.
