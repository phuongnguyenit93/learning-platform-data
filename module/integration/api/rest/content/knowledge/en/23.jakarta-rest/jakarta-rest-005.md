# @Consumes, @Produces, and Media Type Mapping

## 1. Problem: Same URI, Not Every Content Format Is Accepted

A reporting REST API exposes **POST /reports** to create a report with JSON and **GET /reports/{id}** to read a report as JSON. Later, the product team wants to add a CSV format at **GET /reports/{id}/export**. Clients may send several kinds of requests:

- **POST** with **Content-Type: application/json** and a valid JSON body.
- **POST** with **Content-Type: text/plain** even though the endpoint only accepts JSON.
- **GET** with **Accept: application/json** to fetch the JSON representation.
- **GET** with **Accept: text/csv** to download CSV.
- **GET** with **Accept: application/xml** when the API does not yet support XML.

In Jakarta REST (formerly commonly known as **JAX-RS**), two key annotations handle media type selection: **@Consumes** declares the **request entity** media types a resource can accept; **@Produces** declares the **response representation** media types it can produce. They connect directly to **Content-Type, Accept**, and the **MessageBodyReader/MessageBodyWriter** mechanism.

In the **INTEGRATION_API_REST** module, this exercise connects content negotiation with resource/URI design, HTTP methods and status codes, OpenAPI contracts, authentication/authorization, caching, and Java/Jakarta REST testing. Spring MVC has similar declarations but is a **different framework**; this lesson compares both clearly so learners do not confuse the two annotation sets.

**Learning objectives:** After this lesson, you can explain and configure `@Consumes`/`@Produces` at class and method level, distinguish **415** from **406**, understand why annotations alone are not enough to serialize data, design multiple representations safely, and test the contract with HTTP/JUnit.

## 2. Content-Type and Accept Are Two Opposite HTTP Directions

A request's **Content-Type** describes **the body the client sends**. For example:

~~~http
POST /reports HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{"title":"Q4 Revenue"}
~~~

A method with **@Consumes("application/json")** accepts JSON request media types. Sending **text/plain** to a JSON-only endpoint typically returns **415 Unsupported Media Type**. Sending **syntactically invalid JSON** even with a JSON `Content-Type` is a parsing/validation error (usually **400**), not 415.

**Accept** describes the representation types **the client wants to receive**. A GET with **@Produces("application/json")** receiving **Accept: application/xml** typically returns **406 Not Acceptable**. Clients can specify multiple choices:

~~~http
Accept: application/json;q=0.9, text/csv;q=0.5
~~~

**q** expresses preference weight in the range 0–1; **q=0** means unacceptable. **Omitting Accept** or sending **Accept: */*** typically lets the server choose a supported representation. Selection also depends on specificity and media parameters, not just left-to-right order.

| Component | Meaning | Condition / Response |
|---|---|---|
| Request **Content-Type** | Client declares format of uploaded bytes | **@Consumes**, reader; mismatch → **415** |
| Request **Accept** | Client declares desired response byte format | **@Produces**, writer; unfulfillable → **406** |
| Response **Content-Type** | Server confirms actual representation | Must match actual body, not just annotation |
| **Content-Encoding** | Encoding applied to representation, e.g., gzip | Distinct from media type; must decode/limit safely |

Do not conflate 406 and 415. Authentication, authorization, routing, and providers can fail before negotiation; to test 406/415 specifically, send requests with **valid credentials** against a properly configured server.

## 3. How Do @Consumes and @Produces Select a Resource Method?

Jakarta REST uses annotations from package **jakarta.ws.rs**:

- **@Path** locates resources and sub-resources.
- **@GET, @POST, @PUT, @DELETE...** declare the HTTP method.
- **@Consumes("application/json")** declares accepted request entity media types.
- **@Produces("application/json")** declares producible response representation media types.

Both annotations can be placed on a **resource class** or **resource method**:

~~~java
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.MediaType;

@Path("/reports")
@Consumes(MediaType.APPLICATION_JSON)
@Produces(MediaType.APPLICATION_JSON)
public class ReportResource {

    @POST
    public void create(ReportCreateRequest body) { /* ... */ }

    @PUT
    @Path("{id}/description")
    @Consumes(MediaType.TEXT_PLAIN)
    public void replaceDescription(
            @PathParam("id") String id, String body) {
        /* ... */
    }
}
~~~

In this example, POST **inherits `@Consumes` JSON** from the class; PUT description **overrides `@Consumes` at the method level** to `text/plain`. Note: a method-level annotation **does not append** media types to the class-level list. To allow multiple formats, list them in **one annotation**:

~~~java
@Produces({MediaType.APPLICATION_JSON, "text/csv"})
~~~

Similarly, a method-level `@Produces` replaces the class-level setting. Placing annotations where differences matter prevents accidentally applying JSON to an endpoint that only returns CSV files.

### 3.1. @Consumes/@Produces Are Not Manual Body Inspection

A Jakarta REST runtime roughly performs:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Match URI and HTTP method]
    B --> C[Select method matching request Content-Type]
    C -->|Unsupported| D[415 Unsupported Media Type]
    C --> E[Select representation matching Accept]
    E -->|No matching representation| F[406 Not Acceptable]
    E --> G[MessageBodyReader reads entity]
    G --> H[Resource method + service]
    H --> I[MessageBodyWriter writes response entity]
    I --> J[HTTP response with Content-Type]
~~~

This is a **mental model**, not a strict ordering guaranteed by every container. Authentication, authorization, exception mapping, filters, and provider selection can alter or short-circuit requests earlier. Matching a resource method's annotations does not guarantee the body can be read or written; compatible providers are required.

### 3.2. Avoid Overly Broad Wildcards

**@Consumes("*/*")** signals that the resource accepts any media type during method selection, yet a body reader still must understand the entity; it does not magically enable handling XML, images, or binary data. **@Produces("*/*")** likewise does not convert Java objects into any format the caller asks for.

Declare concrete media types matching your contract:

- POST creating a report: **application/json**.
- PUT writing a text field: **text/plain**, if intentionally designed.
- GET exporting a report: **application/json** and/or **text/csv** if matching writers exist.

Never add **@Consumes** just to "broaden" a bodyless GET; follow real HTTP semantics and avoid misleading clients into thinking GET needs a request entity.

## 4. Jakarta REST Resource Example: Creating and Reading Reports

The example uses Java 17+, Jakarta REST 3.1+, and **an installed JSON provider**, such as a JSON-B or Jackson integration. **ReportService, ReportView, ReportCreateRequest** are application types, not built-in APIs.

~~~java
import java.net.URI;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.*;

record ReportCreateRequest(@NotBlank String title) {}
record ReportView(String id, String title, String state) {}

@Path("/reports")
@Consumes(MediaType.APPLICATION_JSON)
@Produces(MediaType.APPLICATION_JSON)
public class ReportResource {
    private final ReportService service;

    public ReportResource(ReportService service) {
        this.service = service;
    }

    @POST
    public Response create(
            @Valid ReportCreateRequest request,
            @Context UriInfo uriInfo,
            @Context SecurityContext security) {

        String actor = requireAuthenticatedActor(security);
        ReportView created = service.create(actor, request.title());
        URI location = uriInfo.getAbsolutePathBuilder()
            .path(created.id()).build();

        return Response.created(location)
            .entity(created)
            .type(MediaType.APPLICATION_JSON_TYPE)
            .build();
    }

    @GET
    @Path("{id}")
    public ReportView get(
            @PathParam("id") String id,
            @Context SecurityContext security) {

        String actor = requireAuthenticatedActor(security);
        return service.getVisible(actor, id);
    }

    private String requireAuthenticatedActor(
            SecurityContext security) {
        if (security == null || security.getUserPrincipal() == null) {
            throw new NotAuthorizedException("Bearer");
        }
        return security.getUserPrincipal().getName();
    }
}
~~~

**Assumption:** Reports are created synchronously and resource creation completes during POST, so it returns **201 Created** with **Location**. If work is only queued for later processing, return **202 Accepted and a monitor resource** per a separate contract rather than changing status solely because the HTTP call finishes fast.

**Remaining implementation work:** register the resource and JSON provider in your Jersey/RESTEasy/CXF runtime; configure validation, authentication, authorization, and exception mapping. Some providers have specific requirements for deserializing Java records; test your JSON-B/Jackson setup, or replace records with DTO classes having suitable constructors/accessors. The service must verify permissions per report rather than relying solely on the actor being logged in.

## 5. Annotations Do Not Read or Write Data Themselves

Jakarta REST separates **resource method selection** from converting request/response bodies to and from Java objects:

| Mechanism | Responsibility |
|---|---|
| **@Consumes** | Which request media types does the method accept? |
| **MessageBodyReader<T>** | Converts request bytes into Java type `T` |
| **@Produces** | Which response media types can the method return? |
| **MessageBodyWriter<T>** | Converts Java type `T` into response bytes |
| **ExceptionMapper<E>** | Builds a structured response from an error |

A method receiving a JSON **CreateReportRequest** needs a JSON reader; returning a JSON **ReportView** needs a JSON writer. Runtimes can configure JSON-B/Jackson, XML/JAXB, or `String`/`byte[]` providers—`@Produces` alone does not supply a serializer. When a provider is missing or fails, status depends on cause and timing; never assume all serialization errors produce **406**.

**When POST returns 415:** check **Content-Type**, class/method `@Consumes`, and the reader for the request type. **When GET returns 406:** check **Accept**, `@Produces`, and whether a writable representation exists. With malformed JSON under a supported media type, the error is parsing/validation (usually **400**), not 415.

### 5.1. Charset, Subtypes, and Actual Representation

~~~http
Content-Type: text/plain; charset=UTF-8
~~~

**charset** specifies character encoding; it does not turn plain text into JSON. For **application/problem+json** or **application/vnd.example.report+json**, never assume **@Consumes("application/json")** covers every `+json` subtype; test provider configuration and implementation media range matching.

A response declaring **Content-Type: application/json** whose body is **XML or non-JSON text** still breaks the contract. `@Produces` guides negotiation; **MessageBodyWriter and actual payload data** determine the true representation. Verify bodies with a real parser, not just header assertions.

## 6. Serving Multiple Representations: JSON and CSV

An export GET endpoint can support **Accept: application/json** or **Accept: text/csv**, both requiring authorization. Illustrative CSV response:

~~~http
GET /reports/r-101/export HTTP/1.1
Accept: text/csv
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: text/csv; charset=UTF-8
Content-Disposition: attachment; filename="report.csv"
Vary: Accept
Cache-Control: private, no-store

id,title,state
r-101,Q4 Revenue,READY
~~~

**Vary: Accept** tells caches to key representations by `Accept`; it **does not** replace `Cache-Control` or authorization for private data.

### 6.1. Selecting via HTTP Negotiation Instead of String Equality

Inside the resource class from Section 4, a method can select variants with **Request.selectVariant**:

~~~java
import java.util.List;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.*;

@GET
@Path("{id}/export")
@Produces({MediaType.APPLICATION_JSON, "text/csv"})
public Response export(
        @PathParam("id") String id,
        @Context Request request,
        @Context SecurityContext security) {

    String actor = requireAuthenticatedActor(security);
    ReportView report = service.getVisible(actor, id);

    List<Variant> variants = List.of(
        new Variant(MediaType.APPLICATION_JSON_TYPE, null, null),
        new Variant(MediaType.valueOf("text/csv"), null, null)
    );
    Variant chosen = request.selectVariant(variants);
    if (chosen == null) {
        return Response.notAcceptable(variants).build();
    }

    if (chosen.getMediaType().isCompatible(
            MediaType.valueOf("text/csv"))) {
        // Encoder must escape CSV and prevent formula injection.
        String csv = reportCsvEncoder.encode(report);
        return Response.ok(csv)
            .type("text/csv; charset=UTF-8")
            .header("Content-Disposition",
                "attachment; filename=\"report.csv\"")
            .header("Vary", "Accept")
            .header("Cache-Control", "private, no-store")
            .build();
    }
    return Response.ok(report)
        .type(MediaType.APPLICATION_JSON_TYPE)
        .header("Vary", "Accept")
        .header("Cache-Control", "private, no-store")
        .build();
}
~~~

This is an **illustrative method** meant for a resource with injected **service** and **reportCsvEncoder**. Matching providers are required: a JSON writer for `ReportView` and a String/CSV writer for CSV. For large files, stream or serve downloadable resources instead of building huge `String`s. **Request.selectVariant** handles `Accept` lists and q-values far better than `Accept.equals("text/csv")`.

If only JSON is supported, the runtime usually negotiates via `@Produces(JSON)`. Alternatively, two methods sharing the path/HTTP method with distinct `@Produces` can be used if unambiguous. Test **Accept JSON, CSV, wildcards, q-values, unsupported types, and missing Accept**.

## 7. HTTP Status Codes, Structured Errors, and Check Order

| Request | Appropriate HTTP Status in Example Contract | What Must Be Guaranteed |
|---|---|---|
| POST valid JSON | **201 Created** | Location to report, JSON body matches schema |
| POST **text/plain** to JSON-only method | **415 Unsupported Media Type** | No report created |
| POST syntactically malformed JSON | **400 Bad Request** | Not processed as valid JSON |
| POST valid JSON missing title | **400/422** per validation contract | No report created |
| GET accepting only XML when server supports JSON only | **406 Not Acceptable** | Does not pretend to return XML |
| GET accepted JSON/CSV | **200 OK** | Content-Type matches actual bytes and schema |
| GET nonexistent report | **404 Not Found** | Does not disclose another tenant's report |
| Missing/invalid credentials | **401 Unauthorized** | Auth mechanism responds properly, no resource leak |
| Valid credentials without permission | **403 Forbidden**, or 404 concealment | Resource-level authorization |
| Server error serializing selected media type | Appropriate **5xx** | Not misreported as 406 when cause is a data bug |

**Subtlety:** if a request both lacks credentials and specifies an unsupported `Accept`, the system may return the security error before evaluating media types depending on the filter chain and implementation. Never write tests assuming "Accept XML must always return 406" for unauthenticated requests. Use an authenticated fixture to test negotiation cleanly.

### 7.1. Error Responses Are Also Representations

For modern REST APIs, **application/problem+json** (RFC 9457) is a solid choice:

~~~http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/unsupported-media-type",
  "title":"Unsupported Media Type",
  "status":415,
  "code":"UNSUPPORTED_REPORT_FORMAT",
  "detail":"POST /reports only accepts application/json."
}
~~~

Never treat **@Produces(application/json)** on the happy path as automatically guaranteeing every exception returns **application/problem+json**. Error responses generated by the framework, filters, or exception mappers follow separate paths. If a client sends **Accept: application/xml** while the API only supports Problem JSON, design and test **error representation negotiation/fallback** rather than claiming every error always returns JSON even when the client rejects it.

### 7.2. ExceptionMapper and WebApplicationException

Jakarta REST provides **ExceptionMapper<E>** to convert exceptions to `Response`. Example for domain validation:

~~~java
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.core.Response;
import jakarta.ws.rs.ext.ExceptionMapper;
import jakarta.ws.rs.ext.Provider;

record ApiProblem(String type, String title,
                  int status, String code, String detail) {}

@Provider
public class InvalidReportMapper
        implements ExceptionMapper<InvalidReportException> {
    @Override
    public Response toResponse(InvalidReportException error) {
        ApiProblem p = new ApiProblem(
            "https://api.example.test/problems/invalid-report",
            "Invalid Report", 422, "INVALID_REPORT",
            "Report details do not satisfy business rules."
        );
        return Response.status(422)
            .type("application/problem+json")
            .header("Cache-Control", "no-store")
            .entity(p)
            .build();
    }
}
~~~

**InvalidReportException** is a hypothetical application type; **ApiProblem** requires a provider able to serialize JSON for **application/problem+json** (do not assume every JSON provider supports every `+json` subtype). In Jakarta REST, HTTP errors can be represented with **BadRequestException, NotAcceptableException, NotSupportedException, NotFoundException**, or runtime-generated responses; custom mapping must preserve status codes, `WWW-Authenticate`, and critical headers.

**Never catch all Exceptions and return 400, 406, or 415**. In particular, database failures, provider misconfigurations, encoding bugs, or storage outages must be observed and mapped to their true cause. Never echo stack traces, SQL, credentials, or raw request bodies in `detail`.

## 8. Security and Content Safety

**Content-Type is client-asserted metadata**, not proof of safe content or permissions. APIs accepting JSON/CSV must still verify tokens and enforce **report/tenant** authorization when reading, creating, and exporting.

| Risk | Control |
|---|---|
| Malformed, oversized, or deeply nested JSON | Parser/DTO validation, byte/depth limits, timeouts |
| Client-injected **ownerId, tenantId, role** fields | Request DTO allowlist; derive identity from verified `SecurityContext` |
| Report ID belonging to another tenant | Check permissions before returning body, ETag, or representation |
| CSV containing spreadsheet formulas | CSV escaping and anti-formula-injection policy |
| Browser content sniffing / active content execution | Accurate `Content-Type`, `Content-Disposition`, consider **nosniff** and origin isolation |
| Problem Details leaking internals | Stable codes, safe messages; separate redacted logs |
| Shared cache mixing private data | `Cache-Control: private, no-store`; `Vary` is not authorization |

For example, a POST with **Content-Type: application/json** and **{"title":null,"ownerId":"other-tenant"}** still matches `@Consumes`, but must be caught by Bean Validation and disallowed-field policies. That error is **400/422** per contract, not 415. **SecurityContext.getUserPrincipal()** is trustworthy only when an authentication filter/runtime has truly verified the principal; CORS is not authorization.

## 9. Relating to Spring MVC: Similar Syntax, Different Runtime

Jakarta REST:

~~~java
@POST
@Consumes(MediaType.APPLICATION_JSON)
@Produces(MediaType.APPLICATION_JSON)
public Response create(ReportCreateRequest request) { /* ... */ }
~~~

Spring MVC equivalent:

~~~java
@RestController
@RequestMapping("/reports")
class SpringReportController {
    private final ReportService service;

    SpringReportController(ReportService service) {
        this.service = service;
    }

    @PostMapping(
        consumes = org.springframework.http.MediaType.APPLICATION_JSON_VALUE,
        produces = org.springframework.http.MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<ReportView> create(
            @Valid @RequestBody ReportCreateRequest request,
            Principal principal) {

        ReportView view = service.create(
            principal.getName(), request.title());
        return ResponseEntity.created(
            URI.create("/reports/" + view.id())).body(view);
    }
}
~~~

This is a **Spring MVC controller** and requires the appropriate imports, DTOs/service, and security configuration. **@RequestBody** converts the request into a Java object via an **HttpMessageConverter** (such as `MappingJackson2HttpMessageConverter`), while **@PostMapping(consumes/produces)** sets mapping conditions; response media types must match the converter and body. Status codes correspond similarly: unsupported request format → **415**, unfulfillable response type → **406**.

| Jakarta REST | Spring MVC |
|---|---|
| **@Consumes / @Produces** | **@RequestMapping, @PostMapping... consumes/produces** |
| **MessageBodyReader/MessageBodyWriter** | **HttpMessageConverter** |
| **@Provider ExceptionMapper** | **@RestControllerAdvice / @ExceptionHandler** |
| **Response** | **ResponseEntity** |
| **@Context SecurityContext** | Spring Security Authentication/Principal |

Never assume **@Consumes** works inside a plain Spring MVC controller without a Jakarta REST runtime, or conversely that Spring **@PostMapping** is automatically discovered by a Jakarta REST implementation. Pick the right stack/dependencies, register providers/converters, and run integration tests.

## 10. HTTP Testing: Status, Headers, and Actual Bytes

### 10.1. Minimum Test Matrix

| ID | Authorized Request | Expected Outcome |
|---|---|---|
| M01 | POST schema-valid JSON, Accept JSON | **201**, Location, Content-Type JSON, parseable body |
| M02 | POST `text/plain` to JSON-only endpoint | **415**, no report created |
| M03 | POST syntactically invalid JSON | **400** per provider/contract, no report created |
| M04 | POST JSON missing title | Validation status **400/422**, not saved |
| M05 | GET with Accept JSON | **200**, schema-valid JSON |
| M06 | GET with Accept XML when JSON-only | **406** |
| M07 | GET export with Accept CSV | **200**, Content-Type `text/csv`, valid CSV body, `Content-Disposition` |
| M08 | GET export with Accept JSON | **200**, JSON; **Vary: Accept** when cache negotiates |
| M09 | GET export with Accept q-values and wildcard | Negotiated selection, not naive string `equals` |
| M10 | GET another tenant's report | **403/404** per policy; no JSON/CSV/ETag leak |
| M11 | Unregistered JSON/CSV provider | Config test catches it; never emits fake Content-Type |
| M12 | Error response from gateway/security filter | Published status and error schema, no internals leaked |

**Important:** M02 and M06 require a **valid authentication fixture**; if unauthenticated, the server may return 401/403 before media negotiation runs. Do not misdiagnose 406/415 as broken simply because a test omitted a token.

### 10.2. JUnit 5 + Java HttpClient Example

An integration test hitting a **real HTTP server** (Jakarta REST runtime started, JSON provider registered):

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import java.net.http.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class ReportMediaTypeIT {
    private final HttpClient client = HttpClient.newHttpClient();

    // Test fixture supplies baseUri, testToken, and report r-101
    // readable by the authorized principal.
    URI baseUri;
    String testToken;

    @Test
    void rejectsUnsupportedRequestMediaType() throws Exception {
        HttpRequest request = HttpRequest.newBuilder(
                baseUri.resolve("/reports"))
            .header("Authorization", "Bearer " + testToken)
            .header("Content-Type", "text/plain")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString("not-json"))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
        assertEquals(415, response.statusCode());
        // Add DB assertion: no new report was created.
    }

    @Test
    void rejectsUnsupportedResponseMediaType() throws Exception {
        HttpRequest request = HttpRequest.newBuilder(
                baseUri.resolve("/reports/r-101"))
            .header("Authorization", "Bearer " + testToken)
            .header("Accept", "application/xml")
            .GET().build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
        assertEquals(406, response.statusCode());
    }
}
~~~

**The fixture must initialize `baseUri` and `testToken`**, rather than leaving them null in a standalone test. **`baseUri.resolve("/reports")`** resolves from the root; if the deployment has a base path such as `/api/v1`, use a builder that preserves it at runtime. Tests must also initialize/clean up test state and seed an authorized report before M06.

To test serialization, do not merely assert **Content-Type: application/json**; parse the **actual body bytes** with a JSON parser and check the schema. For CSV, read using the declared charset, verify comma/quote/newline escaping, and check formula-injection prevention. For q-values, validate against the server's supported media types without hardcoding one choice when multiple options are valid.

### 10.3. Comparing with OpenAPI

In OpenAPI 3.x, **requestBody.content** declares accepted input media types and **responses.<status>.content** declares response types. Example:

~~~yaml
requestBody:
  required: true
  content:
    application/json:
      schema:
        $ref: "#/components/schemas/CreateReport"
responses:
  "201":
    description: Created
    content:
      application/json:
        schema:
          $ref: "#/components/schemas/Report"
  "415":
    description: Unsupported request Content-Type
~~~

For GET export, declare both **application/json** and **text/csv** under response 200, and document **406** when no acceptable representation exists. Errors can use **application/problem+json**. OpenAPI does not install providers or annotations; verify the contract with HTTP tests.

## 11. Practice Assignment: Fixing a Broken Media Type Contract

An invoicing API exposes:

~~~text
POST /invoices          -- accepts JSON
GET  /invoices/{id}     -- returns JSON
GET  /invoices/{id}/export -- returns JSON or CSV
~~~

Current defects: POST accepts **text/plain** and fails in the parser; GET returns JSON even when the client sends **Accept: application/xml**; CSV returns a valid CSV body with **Content-Type: application/json**; a tenant can export another tenant's invoice if they know its ID.

**Tasks:**

1. Place **@Consumes/@Produces** at class/method level so POST accepts JSON only, standard GET returns JSON only, and export supports JSON and CSV.
2. State the expected status for **POST text/plain**, **POST malformed JSON**, **GET Accept XML**, **GET export Accept CSV**, and **unauthorized GET**.
3. Explain why declaring **@Produces("text/csv")** is insufficient without a writer or if the app emits the wrong bytes.
4. Write three HTTP integration tests: 415 error, 406 error, and valid CSV response checking **Content-Type/Vary/body**.
5. Verify CSV output can be pasted into a spreadsheet without executing formulas, and verify tenant isolation.

**Solution Hints:** POST **@Consumes(application/json)**, export method **@Produces({application/json, text/csv})**, standard GET inherits JSON `@Produces` from the class. **415** for unsupported request media type, **400** for malformed JSON, **406** for unfulfillable Accept XML, **200 + text/csv** for valid export, **403/404** per authorization policy. Requires registered providers/writers, a safe CSV encoder, authorization before exporting, and tests over a real runtime.

## 12. Checklist and References

- [ ] **@Consumes** aligns with **request Content-Type**; **@Produces** aligns with **Accept and response Content-Type**.
- [ ] Class/method override rules are clear; wildcards are never used to mask missing providers or validation.
- [ ] **MessageBodyReader/Writer** registered for every supported Java type and media type.
- [ ] Distinguish **415 request media type**, **406 response negotiation**, and **400/422** for accepted but invalid content.
- [ ] JSON/CSV/XML serialized with proper writers, matching declared charset and bytes to `Content-Type`.
- [ ] With multiple representations, test **Accept q-values, wildcards, Vary: Accept**, and cache/privacy rules.
- [ ] Authentication, resource/tenant authorization, and DTO validation are independent of media type.
- [ ] Error mappers preserve security status/headers and never leak stack traces or internal data.
- [ ] Tested on a real Jakarta REST runtime inspecting **HTTP status, headers, and body**, aligned with OpenAPI.
- [ ] Never confuse Jakarta REST annotations with **Spring MVC consumes/produces** despite similar concepts.

References: [Jakarta RESTful Web Services Specification](https://jakarta.ee/specifications/restful-ws/); [Jakarta REST API](https://jakarta.ee/specifications/restful-ws/); [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (Content-Type, Accept, 406, 415); [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457); [Spring MVC — Mapping Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html).

**Remember:** **@Consumes** declares what content can be **accepted**, and **@Produces** declares which representations can be **returned**. They are only resource-selection criteria; **providers, valid data, access control, and real HTTP tests** determine whether an API honors its contract.
