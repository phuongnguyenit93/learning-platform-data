# Returning Data Representations and Relationship with APIs

## Objectives

In a web MVC application, the Controller receives an HTTP request and decides how to return the result to the client. The result may be an HTML page rendered by a View, a JSON document for an API, or another representation per the HTTP contract. Business data and the representation sent externally are related, yet they should not be treated as identical.

This lesson explains how to choose response representations, how MVC integrates with APIs, how to design DTOs and JSON contracts, and how to use status codes, headers, resource links, pagination, caching, and error handling. Examples use Spring MVC for illustration.

After studying this lesson, learners can:

- Distinguish business domain data from HTTP representations returned to clients.
- Explain the relationship between Controller, View, response DTO, and API.
- Choose HTML or JSON based on request purpose and endpoint contract.
- Use `Accept`, `Content-Type`, and content negotiation properly.
- Design stable, bounded, and safe response DTOs.
- Return appropriate status codes, headers, errors, and resource links.
- Design paginated lists and HTTP caching.
- Test the representation contract of an endpoint.

## 1. What Is a Data Representation?

A data representation is the form the server uses to transmit information about a resource or processing outcome to a client. The same business data can be presented in multiple ways depending on client type and intended use.

For example, a course has a code, title, description, schedule, and remaining seats. An application can return:

- HTML for a browser to display the course detail page.
- JSON for a mobile app or single-page frontend to consume data.
- CSV for a user to download a list.
- Another format if the API explicitly supports it in its contract.

Business data does not change simply because the representation changes. A course remains the same course whether rendered as HTML or serialized as JSON.

### Distinguishing Three Concepts

| Concept | Role | Example |
|---|---|---|
| Domain model | Represents business concepts, state, and rules | `Course`, `Registration`, `Schedule` |
| View model / response DTO | Selects and structures data suited for a screen or API contract | `CourseDetailsPage`, `CourseResponse` |
| HTTP representation | Actual data format sent over the network, accompanied by a media type | HTML with `text/html`, JSON with `application/json` |

Never return persistence entities directly just because the framework can serialize them. Entities often carry internal relationships, ORM-managed state, and fields not meant for clients. A DTO creates a clear boundary between the internal model and the public contract.

### Views Are Also a Way to Generate Representations

In server-side rendering, View templates receive data from the Controller and produce HTML. In APIs, Controllers can return DTOs for the framework to turn into JSON. Both produce a representation for the client, though their presentation and contracts differ.

A View does not always have to be a template file. In REST APIs, producing the response body is typically handled by message converters and serializers. The Controller still orchestrates the request and chooses the response type.

## 2. Relationship Between Web MVC and APIs

MVC and APIs address different questions:

- MVC separates responsibilities for handling interactions, processing data, and generating responses.
- An API defines the communication contract a client can invoke, including endpoints, methods, requests, responses, statuses, and compatibility rules.

A web API can be implemented using MVC. A Controller maps an endpoint, accepts a request DTO, invokes an application service, and returns a response DTO. In that case, JSON is the API's representation.

An application can also expose both an HTML interface and a JSON API over the same business domain:

    Browser
       |
       | GET /courses/42
       v
    CoursePageController
       |
       | call query/application service
       v
    CourseQueryService
       |
       v
    CourseDetails
       |
       v
    View Model ------> Thymeleaf View ------> HTML

    Mobile App
       |
       | GET /api/courses/42
       v
    CourseApiController
       |
       | call same query/application service
       v
    CourseQueryService
       |
       v
    CourseDetails
       |
       v
    CourseResponse DTO ------> JSON response

Both Controllers can share the same query or application service, while each creates an appropriate representation. HTML may need labels, formatted text, and navigation data; a JSON API may need identifiers, standardized timestamps, and resource links.

Do not force a single DTO onto every client when their needs and contract lifecycles differ. Share business and query logic where appropriate; tailor representations to each client's purpose.

### API Does Not Mean JSON

An API is a communication contract. JSON is a popular data representation format, not the definition of an API. An API can return HTML, XML, CSV, images, binary files, or specialized media types. What matters is that client and server agree on how to exchange data.

Similarly, not every endpoint returning JSON is automatically RESTful. REST also involves resources, methods, representations, communication state, and other architectural constraints. In practice, many systems called REST APIs apply only part of REST principles; describe the contract accurately rather than relying on labels.

## 3. Choosing HTML or JSON for a Request

An application can design separate routes for HTML and APIs:

- `GET /courses/42` returns an HTML page.
- `GET /api/courses/42` returns JSON.

This approach is easy to understand and generally fits when browser pages and APIs have different purposes, access permissions, or release cycles.

An endpoint can also support multiple representations via HTTP content negotiation. The client sends an `Accept` header indicating acceptable media types. The server selects a supported representation or rejects the request if no suitable option exists.

Example:

    GET /courses/42
    Accept: text/html

The server can return:

    HTTP/1.1 200 OK
    Content-Type: text/html; charset=UTF-8

If the client sends:

    GET /courses/42
    Accept: application/json

The server can return:

    HTTP/1.1 200 OK
    Content-Type: application/json

### Accept and Content-Type Differ

| Header | Direction | Meaning |
|---|---|---|
| `Accept` | Sent by client | Which media types the client wants to receive as a representation |
| `Content-Type` | Sent with request or response body | Which media type encodes the current body |

For example, when a client sends JSON in a request body:

    POST /api/registrations
    Content-Type: application/json
    Accept: application/json

`Content-Type` describes the registration body the client is sending. `Accept` describes the response type the client wants to receive.

If the server does not support the media type requested via `Accept`, the response is usually `406 Not Acceptable`. If the server does not support the format of the body sent by the client, the server can return `415 Unsupported Media Type`.

### When to Use Separate Routes

Separate routes are usually easier to manage when:

- HTML and APIs have different authentication models.
- The two client groups have different contracts and release cycles.
- The API needs separate versioning or rate limits.
- One representation requires completely different data.
- The team wants to document and monitor the API independently.

Content negotiation is useful when multiple representations are genuinely alternative views of the same resource and can share the same semantics. Do not add complexity if only one response type is needed.

## 4. Content Negotiation in Spring MVC

Spring MVC supports mapping endpoints by media type via the `produces` and `consumes` attributes.

Example of a JSON-only API:

    @RestController
    @RequestMapping("/api/courses")
    public class CourseApiController {
        private final CourseQueryService courses;

        public CourseApiController(CourseQueryService courses) {
            this.courses = courses;
        }

        @GetMapping(
                value = "/{id}",
                produces = MediaType.APPLICATION_JSON_VALUE)
        public CourseResponse detail(@PathVariable UUID id) {
            CourseDetails details = courses.getDetails(id);
            return CourseResponse.from(details);
        }
    }

`@RestController` combines `@Controller` and `@ResponseBody`. Return values are written to the HTTP response body via `HttpMessageConverter`; for JSON, converters typically use Jackson when the corresponding library is configured in the project.

Example of an HTML controller:

    @Controller
    @RequestMapping("/courses")
    public class CoursePageController {
        private final CourseQueryService courses;

        public CoursePageController(CourseQueryService courses) {
            this.courses = courses;
        }

        @GetMapping("/{id}")
        public String detail(@PathVariable UUID id, Model model) {
            CourseDetails details = courses.getDetails(id);
            model.addAttribute("page", CourseDetailsPage.from(details));
            return "courses/detail";
        }
    }

Here, the string `courses/detail` is a View template name. It is not a JSON response body.

### One Endpoint Supporting Multiple Media Types

If the same route genuinely needs to return HTML or JSON, handlers can be declared using `produces`:

    @GetMapping(value = "/{id}", produces = MediaType.TEXT_HTML_VALUE)
    public String htmlDetail(@PathVariable UUID id, Model model) {
        CourseDetails details = courses.getDetails(id);
        model.addAttribute("page", CourseDetailsPage.from(details));
        return "courses/detail";
    }

    @GetMapping(value = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
    @ResponseBody
    public CourseResponse jsonDetail(@PathVariable UUID id) {
        return CourseResponse.from(courses.getDetails(id));
    }

Spring selects the handler matching the request mapping and media type. Inspect content negotiation settings and other mappings across the application to avoid duplicate routes or unpredictable handler selection.

Do not use arbitrary query parameters like `format=html` or `format=json` when the application already has clear HTTP conventions. If a custom format mechanism must be supported for legacy compatibility, document it explicitly in the contract.

## 5. Designing Response DTOs Instead of Returning Entities

A response DTO is the data contract exposed by the API. DTOs should present information the client needs while avoiding leaking internal details.

Suppose the domain model has:

- Course code.
- Title and description.
- Registration open status.
- Maximum capacity.
- List of enrolled students.
- Instructor info and relationships to other entities.

The public API might only need a subset:

    public record CourseResponse(
            UUID id,
            String code,
            String title,
            String description,
            boolean registrationOpen,
            int availableSeats) {

        public static CourseResponse from(CourseDetails details) {
            return new CourseResponse(
                    details.id(),
                    details.code(),
                    details.title(),
                    details.description(),
                    details.registrationOpen(),
                    details.availableSeats());
        }
    }

The Controller calls the query service and converts the result to a DTO. Clients do not need to know which collection type the entity uses to store registrations, which ORM is used, or how internal relationships are structured.

### Why Avoid Serializing Entities Directly?

Serializing entities directly can cause:

- Exposure of internal fields such as admin notes, private emails, or operational flags.
- Circular references when two entities point to each other.
- Unexpected extra queries when the serializer traverses lazy relationships.
- Coupling the API to column names or entity structure.
- Breaking clients when the persistence schema changes.
- Difficulty controlling exactly which fields are permitted to appear.

DTOs create an explicit control point. Each endpoint returns only the data required for its purpose.

### DTOs Are Not for Business Logic

DTOs may contain simple conversions or formatting, but they should not enforce rules such as checking enrollment eligibility, determining prices, or transitioning order state. Those decisions belong in the domain/application layer.

You can separate:

- Domain model: business rules and state.
- Query result: data retrieved from required sources.
- Response DTO: public JSON contract.
- View model: data tailored for an HTML screen.

You do not need all four classes on every endpoint. Introduce classes when they clarify responsibilities and stabilize contracts.

## 6. JSON Representation: Data Types, Null, and Time

JSON has a few primitive/composite types: object, array, string, number, boolean, and null. When designing an API, explicitly specify the meaning of every field.

Example:

    {
      "id": "2f3a5e2b-2b4d-4c1f-8b0a-5c92f2c43d11",
      "code": "JAVA-101",
      "title": "Java Programming Fundamentals",
      "registrationOpen": true,
      "availableSeats": 12,
      "startsAt": "2026-12-01T09:00:00Z"
    }

This is a structural illustration, not data from a real system.

### Conventions for Null and Missing Fields

A field with a `null` value and an omitted field can carry different meanings:

- `null`: the property is known, currently having no value.
- Omitted: the property was not supplied, does not apply, or was excluded from the representation per convention.

For partial update APIs, this distinction can matter: an omitted field may mean "leave unchanged", whereas `null` may mean "clear value". Define clear semantics and test them.

### Dates and Times

Use well-defined formats, typically ISO 8601/RFC 3339 for timestamps. Distinguish absolute instants from calendar dates:

- A timestamp like `2026-12-01T09:00:00Z` represents an instant with a timezone/offset.
- A date like `2026-12-01` represents a calendar date without an intrinsic timezone.
- Local class schedules may require a timezone such as `Asia/Ho_Chi_Minh` for accurate conversion.

Do not return dates/times as custom human strings like `01/12/26 9h` in an API if clients need machine-parseable values. Human-friendly formatting fits better in HTML Views.

### Money and Decimals

Never use floating-point types to represent money in business logic when decimal precision is required. APIs can represent monetary amounts as JSON decimals or decimal strings per contract, paired with currency:

    {
      "amount": "125000.00",
      "currency": "VND"
    }

Using strings prevents clients using binary floating-point numbers from introducing unintended rounding, though clients must parse per the published convention. The key is defining precision, scale, and currency.

### Enums and Status Values

If returning enums as strings like `PENDING`, `CONFIRMED`, treat those names as part of the contract. Renaming an internal enum must not accidentally break clients. A mapper can translate domain statuses to stable API values.

## 7. Status Codes and Headers Are Part of the Representation

A response is more than its body. Status codes and headers provide context so clients understand the outcome and decide how to proceed.

### Common Status Codes

| Scenario | Common Status | Meaning |
|---|---|---|
| Read resource successfully | `200 OK` | Representation returned |
| Create resource successfully | `201 Created` | New resource was created |
| Accept asynchronous job | `202 Accepted` | Request received, processing incomplete |
| Update succeeds without body | `204 No Content` | No representation in response |
| Malformed request structure or data | `400 Bad Request` | Client must fix the request |
| Missing or invalid authentication | `401 Unauthorized` | Valid authentication required |
| Insufficient permissions | `403 Forbidden` | Client is not allowed to perform action |
| Resource not found | `404 Not Found` | Resource does not exist or is not disclosed |
| State conflict | `409 Conflict` | Request conflicts with current state |
| Unsupported request media type | `415 Unsupported Media Type` | Server does not accept that body format |
| Response media type fails `Accept` | `406 Not Acceptable` | Server has no matching representation |

Choose status codes by semantics and stay consistent across endpoints. Never return `200` for everything just to make client handling seem easier; wrong status codes mislead caches, monitoring tools, and clients.

### Location When Creating Resources

When creating a resource, a `201 Created` response typically includes a `Location` header pointing to the URI of the newly created resource:

    @PostMapping
    public ResponseEntity<CourseResponse> create(
            @Valid @RequestBody CreateCourseRequest request) {

        CourseDetails created = createCourse.execute(request.toCommand());
        CourseResponse body = CourseResponse.from(created);

        URI location = URI.create("/api/courses/" + created.id());

        return ResponseEntity.created(location).body(body);
    }

Clients can use that URI to read or interact further with the newly created resource. In real applications, construct URIs using appropriate deployment and routing configuration instead of hardcoding fixed hosts or context paths.

### Content-Type Header

The server should declare an accurate media type for the response body. When returning JSON, frameworks typically set `Content-Type: application/json`. When returning HTML, template rendering sets `Content-Type: text/html; charset=UTF-8`.

Never return JSON with `Content-Type: text/plain` or return HTML content under a JSON media type.

## 8. Error Representations for APIs

Errors are also representations and require a stable contract. Clients need to know which category an error falls into, whether to modify the request or take another action, and which reference ID helps with troubleshooting.

A custom error structure might be:

    public record ApiError(
            String code,
            String message,
            Map<String, String> fieldErrors,
            String traceId) {
    }

Example:

    {
      "code": "VALIDATION_FAILED",
      "message": "Submitted data is invalid",
      "fieldErrors": {
        "courseId": "Course ID must not be blank"
      },
      "traceId": "req-8f21"
    }

Never return stack traces, SQL queries, internal paths, or raw exception messages to clients.

### Problem Details

HTTP defines the standardized Problem Details format in RFC 9457, with media type `application/problem+json`. It provides common fields such as `type`, `title`, `status`, `detail`, and `instance`; applications can add extension members when needed.

Example:

    {
      "type": "https://api.example.test/problems/registration-conflict",
      "title": "Registration conflict",
      "status": 409,
      "detail": "Learner is already enrolled in this course.",
      "instance": "/api/registrations"
    }

Spring Framework 6 provides `ProblemDetail` to construct responses in this format. Example:

    @ExceptionHandler(RegistrationConflictException.class)
    ResponseEntity<ProblemDetail> handleConflict(
            RegistrationConflictException exception) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "Learner is already enrolled in this course.");

        problem.setTitle("Registration conflict");
        problem.setType(URI.create(
                "https://api.example.test/problems/registration-conflict"));

        return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
    }

`type` should be a URI identifying the problem type; it does not have to be an active documentation endpoint, though it should be stable and documented. If using an older Spring version, you may need custom DTOs and exception handlers.

### HTML Form Errors and API Errors Differ

HTML forms usually return the template along with errors next to input fields so users can correct them immediately. JSON APIs typically return a status code and error representation for the client to present. Both may originate from the same business error, yet each representation must suit its client.

Never return a full HTML error page to an API client expecting JSON, unless the endpoint contract specifies doing so.

## 9. Resource Links and Relationship with APIs

An API does not return data attributes alone. In many designs, responses also contain links helping clients discover related resources or actions.

For example, a course response might include:

    {
      "id": "course-42",
      "title": "Java Programming Fundamentals",
      "links": {
        "self": "/api/courses/course-42",
        "registrations": "/api/courses/course-42/registrations"
      }
    }

Links tell clients the URIs to access related resources. The hypermedia approach (HATEOAS) goes further by representing available actions or relationships within the response. This is a strict REST constraint; not every JSON API needs full HATEOAS.

### Link Header

HTTP also has the `Link` header to supply link relations. For instance, a list endpoint can return links to the next or previous page. If using headers, follow standard syntax and relation types instead of inventing an incompatible format.

### Do Not Confuse Links with Access Permissions

A response containing a link does not guarantee the client is permitted to invoke that endpoint. The server must still verify authentication and authorization on every request. Links aid resource or action discovery; they are not a security mechanism.

### APIs Should Use Stable URIs

URIs are part of the contract. Avoid coupling clients to internal file paths, table names, or deployment locations. When changing internal structures, preserve public URIs or provide a clear versioning strategy.

## 10. Pagination, Filtering, and Sorting

Large lists should not be returned in full in a single response. APIs typically provide pagination to bound payload size and help clients navigate results.

Example:

    GET /api/courses?page=0&size=20&sort=title,asc

The response might contain:

    {
      "items": [
        {
          "id": "course-42",
          "title": "Java Programming Fundamentals"
        }
      ],
      "page": 0,
      "size": 20,
      "totalElements": 135,
      "totalPages": 7
    }

Exact structure depends on the contract. Another API might use cursor-based pagination with `nextCursor` instead of page numbers.

### Offset Pagination

The `page` and `size` form is easy to understand and suits lists navigated by page number. However, if data changes frequently, records can shift between pages, causing duplicates or skipped entries while browsing.

### Cursor Pagination

Cursors rely on a stable sort key and are useful for large lists or continuously arriving data. Clients pass the cursor from the previous response to fetch the next slice. Cursors should be generated and validated on the server; never let clients alter internal query conditions arbitrarily.

### Filtering and Sorting

Query parameters should have clear names and semantics, such as `status=OPEN`, `q=java`, `sort=startsAt,asc`. The server must restrict which fields are allowed for sorting/filtering, validate data types, and apply access permissions before returning results.

Pagination is part of the API representation: metadata and navigation links help clients interpret result sets. Never let a View or client fetch an entire dataset just to paginate locally.

## 11. HTTP Caching and Representation Consistency

Caching reduces server load and speeds up responses, but only works safely when responses declare appropriate policies.

### Cache-Control

The `Cache-Control` header describes how responses may be cached. Examples:

- `public, max-age=60`: response may be cached publicly for 60 seconds if content is suitable.
- `private, max-age=60`: cache privately on the client only.
- `no-store`: do not store the response in any cache.

Never use public cache policies for personal data or data dependent on user permissions. Consider cookies, authorization, and intermediary caches when designing policies.

### ETag and If-None-Match

An `ETag` is a validator representing a version of a representation. Clients can send `If-None-Match` in a later request. If the representation has not changed, the server can return `304 Not Modified` without resending the body.

Flow example:

    Client                         Server
      |                               |
      | GET /api/courses/42           |
      |------------------------------>|
      | 200 OK                        |
      | ETag: "course-v7"             |
      | JSON body                     |
      |<------------------------------|
      |                               |
      | GET /api/courses/42           |
      | If-None-Match: "course-v7"    |
      |------------------------------>|
      | 304 Not Modified              |
      |<------------------------------|

`ETag` must be computed against the representation or data version the server intends to validate. If a resource has multiple representations, ensure validators and cache keys reflect those differences; `Vary: Accept` may be required when content depends on `Accept`.

### Caching Does Not Replace Authorization

Even when a response has an `ETag` or is cached, the server must design access controls and cache policies properly. A personalized response must never be shared across users. Never use `304` to skip resource permission checks.

## 12. Security When Producing Representations

Every response must follow the principle of exposing only data the client is permitted to know.

Checklist items:

- Include only necessary fields in DTOs.
- Enforce authorization before loading or returning resource data.
- Prevent clients from sending internal fields via request DTOs.
- Escape content when rendering HTML.
- Serialize JSON using an appropriate library/framework; never concatenate JSON strings manually.
- Never return passwords, access tokens, secrets, sensitive payment data, or unneeded personal info.
- Never expose stack traces, SQL queries, or configuration details in error responses.
- Evaluate CORS policies if the API is called from other origins; CORS does not replace authentication and authorization.
- Use HTTPS in deployed environments to protect data in transit.

For HTML, output encoding must fit the context—text, attribute, URL, or JavaScript. For JSON, serializers guarantee valid syntax, not sensitive-data filtering or access control.

## 13. Testing Representations and API Contracts

API tests must verify not only that the use case succeeds, but also that the returned representation matches the contract.

| Scenario | What to Verify |
|---|---|
| GET JSON endpoint | Status `200`, right `Content-Type`, and body contains public fields |
| GET HTML endpoint | Controller selects right View and model contains required data |
| Request with unsupported `Accept` | Server returns `406` per configuration |
| Request body with unsupported `Content-Type` | Server returns `415` per configuration |
| Resource creation | Status `201` and `Location` points to new resource |
| Resource not found | Status `404` and consistent error representation |
| Business violation | Status and error code match the contract |
| Private data | Response contains no unauthorized fields |
| Paginated list | Metadata, sorting, and links/cursors are consistent |
| Matching cache validator | Server returns `304` when representation is unchanged |

With Spring MVC, `MockMvc` can verify headers and JSON:

    mockMvc.perform(get("/api/courses/{id}", courseId)
            .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
        .andExpect(jsonPath("$.id").value(courseId.toString()))
        .andExpect(jsonPath("$.title").exists());

HTML can be tested separately by verifying the View name and model attributes:

    mockMvc.perform(get("/courses/{id}", courseId)
            .accept(MediaType.TEXT_HTML))
        .andExpect(status().isOk())
        .andExpect(view().name("courses/detail"))
        .andExpect(model().attributeExists("page"));

These tests verify the contract at the HTTP boundary. Business rules such as whether a course is open for enrollment still need dedicated unit or application tests.

### Contract Tests and Client Compatibility

When an API serves multiple clients, contract tests can verify response structure, field types, and status codes against the published contract. Whenever renaming fields, removing fields, or changing semantics, evaluate the impact on existing clients.

Passing controller tests alone does not prove every client remains compatible. APIs require documentation and explicit change policies.

## 14. Versioning and API Evolution

Once a contract is consumed by clients, response changes can affect applications running older versions.

Relatively safe changes if properly defined:

- Adding optional fields ignored by older clients.
- Adding a new endpoint.
- Adding a new link relation that clients are not required to consume.

Changes that risk breaking compatibility:

- Removing or renaming fields.
- Changing field data types.
- Changing the meaning of `null` or default values.
- Changing timestamp formats.
- Changing status codes or error codes clients rely on.
- Changing endpoint URIs or semantics.

When breaking changes are necessary, path versioning like `/api/v2/courses` or another agreed versioning scheme can be used. No single versioning strategy suits every system; pick one clients can discover and migrate to on schedule.

Avoid unnecessary versioning. Before creating a new version, check whether the contract can be extended compatibly. Whichever strategy you choose, document support windows and migration paths clearly.

## 15. Process for Designing an Endpoint Response

When building a new endpoint, follow these steps:

1. Identify the client and request purpose: browser page, frontend, mobile app, or system integration.
2. Choose the representation to return: HTML, JSON, or another media type.
3. Define request and response contracts independent of persistence entities.
4. Identify the application service/query service supplying data and enforcing rules.
5. Choose status codes, `Content-Type`, `Location`, and required headers.
6. Design error representations for common failure cases.
7. Define pagination, filtering, sorting, and caching if the endpoint returns collections.
8. Audit sensitive data, access permissions, and output encoding.
9. Write tests covering status, headers, body, media types, and error cases.
10. Document the contract and assess impact when evolving it.

## Conclusion

In web MVC, the Controller converts processing results into representations clients understand. For server-side UIs, Views produce HTML; for APIs, response DTOs are serialized to JSON or an agreed format. Both can share application services and domain models, while each representation matches its client's purpose and contract.

A clear API defines requests, responses, media types, status codes, headers, errors, links, and evolution policies. Using DTOs to govern public data, applying content negotiation only when multiple representations are truly needed, and testing HTTP contracts help applications maintain stable boundaries as interfaces, clients, and internals evolve.
