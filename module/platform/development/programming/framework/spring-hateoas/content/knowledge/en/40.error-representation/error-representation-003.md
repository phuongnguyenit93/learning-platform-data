# Links to Error Documentation in Spring HATEOAS

When an API returns an error, the client needs to know what kind of error occurred and where to find resolution guidance. A response containing only an HTTP status and a brief message is often not enough for applications or operators to understand errors consistently.

With Problem Details, each error type can be identified by a stable URI. This URI can lead to a documentation page explaining the cause, triggering conditions, and how to recover. The API can also advertise the **describedby** link relation in an HTTP response header so clients recognize the documentation link without having to infer it from the message text.

This lesson focuses on how to design links to error documentation using RFC 9457, Spring MVC, and Spring HATEOAS. The example uses an order state conflict error when a client attempts to cancel an order that has already been shipped.

## 1. Why Do Error Responses Need Links to Documentation?

The HTTP status describes the outcome category at the protocol level. For example:

- **400 Bad Request** indicates an invalid request.
- **401 Unauthorized** indicates the request requires authentication.
- **403 Forbidden** indicates the server denied access.
- **404 Not Found** indicates the resource was not found.
- **409 Conflict** indicates the request conflicts with the current state.
- **422 Unprocessable Content** indicates the request content is syntactically valid but cannot be processed under business rules.

The status helps the client pick a general handling branch, but it does not explain a specific business error. For example, two errors that both return **409 Conflict** may have different resolutions: the order has already been shipped and cannot be canceled; the data version is stale so the client must reload the resource; or another operation currently holds an update lock on the resource.

An error documentation page can explain the triggering conditions, remediation steps, and related business rules. When a response provides a URI to the documentation, clients, support tools, and operators have a stable reference point.

## 2. Problem Details and Standard Fields

RFC 9457 defines Problem Details for describing HTTP errors using structured data. The JSON representation uses the media type:

~~~http
Content-Type: application/problem+json
~~~

An example response:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "The order cannot be cancelled because it has already been shipped.",
  "instance": "urn:uuid:6b6dfbf0-6a4f-4e2a-b4d4-ae41d68d8a13"
}
~~~

Each standard field has its own role:

| Field | Role |
|---|---|
| **type** | URI identifying the error type |
| **title** | Short, stable name of the error type |
| **status** | HTTP status code described in the body |
| **detail** | Specific explanation for the current occurrence |
| **instance** | URI identifying the specific error occurrence |

Among these, **type** is the most important field when designing error documentation. Clients use this URI as the primary identifier of the problem type. If the URI uses HTTP or HTTPS and is dereferenceable, RFC 9457 recommends that it serve HTML documentation explaining the error and how to resolve it.

If the **type** field is omitted, its default value is understood to be **about:blank**. This type carries only the semantics of the HTTP status code without adding domain-specific meaning.

## 3. Distinguishing the type URI and instance URI

These two fields are frequently misused.

The **Type URI** identifies an error category. Many different requests can encounter the same problem type.

~~~json
{
  "type": "https://api.example.com/problems/order-state-conflict"
}
~~~

The **Instance URI** identifies a specific occurrence of an error. Each occurrence can have a distinct instance.

~~~json
{
  "instance": "urn:uuid:6b6dfbf0-6a4f-4e2a-b4d4-ae41d68d8a13"
}
~~~

Another comparison:

| URI | Meaning | Should it lead to general documentation? |
|---|---|---|
| `/problems/order-state-conflict` | Business error category | Yes |
| `urn:uuid:...` | A specific error occurrence | Not required |
| `/problem-occurrences/12345` | Record of a specific occurrence if provided by the API | Possible, with appropriate access control |

Do not put the documentation URI into **instance** just to provide a help link. Doing so misleads clients into treating general documentation as a specific error occurrence.

## 4. Designing a Stable type URI

A type URI should have the following characteristics:

- Stable throughout the lifecycle of the problem type.
- Uses an absolute URI whenever possible.
- Independent of internal hosts or temporary deployment paths.
- Accessible from environments where clients need to read documentation.
- Points to documentation that explains the exact error type.
- Free of personal data, tokens, or request-specific details.

Examples:

~~~text
https://api.example.com/problems/order-state-conflict
https://api.example.com/problems/insufficient-credit
https://api.example.com/problems/invalid-shipping-address
~~~

Do not use a single generic URI like **https://api.example.com/errors** for all error types if that URI does not help clients distinguish problem types. If every error points to the same index page, clients still have to manually search for the right error type to read.

Likewise, do not construct a type URI with query parameters that change per request:

~~~text
https://api.example.com/problems/order-state-conflict?orderId=42
~~~

Error type identification must be kept separate from data about a specific occurrence. Place the order ID in **instance** or an appropriate extension member if the client actually needs that information.

## 5. Content of an Error Documentation Page

When a type URI is opened in a browser, the documentation should help readers understand and resolve the error.

A documentation page for **order-state-conflict** might include:

1. Error name and official type URI.
2. Commonly returned HTTP status code.
3. Brief description of triggering conditions.
4. Common business causes.
5. How the client can recover.
6. When operator intervention is needed.
7. Example Problem Details response.
8. Extension members that may appear.
9. Related link relations or actions.
10. Compatibility and change policy for the problem type.

Example content:

~~~text
Problem type: Order state conflict
Type URI: https://api.example.com/problems/order-state-conflict
HTTP status: 409 Conflict

When it occurs:
The requested operation is not valid for the current order state.

Common cause:
The order has already been shipped or delivered.

How to resolve:
Refresh the order representation and inspect its current state.
If the order has already shipped, contact the support workflow for
a return or cancellation exception.
~~~

The documentation should distinguish between actions the client can take automatically and actions requiring a user or support staff. Do not instruct clients to retry indefinitely if the business state cannot change on its own.

## 6. The describedby Link Relation

HTTP Web Linking defines link relations to describe the relationship between a response and a target resource.

The **describedby** relation means: the link target provides descriptive information about the resource in the current context.

Example response header:

~~~http
Link: <https://api.example.com/problems/order-state-conflict>; rel="describedby"; type="text/html"
~~~

This header tells the client there is an HTML document describing the current error.

Spring HATEOAS provides the corresponding relation:

~~~java
IanaLinkRelations.DESCRIBED_BY
~~~

You can construct a `Link` object:

~~~java
Link documentationLink = Link.of(
    "https://api.example.com/problems/order-state-conflict",
    IanaLinkRelations.DESCRIBED_BY
).withType(MediaType.TEXT_HTML_VALUE)
 .withTitle("Order state conflict documentation");
~~~

The **help** relation is also a standard relation and fits when the target is a context-sensitive help resource. The two relations have different nuances:

| Relation | When to use |
|---|---|
| `describedby` | Documentation describing the problem type or response |
| `help` | Context-sensitive help page guiding the user |
| `about` | Resource that is the subject referred to in the link context |

For a documentation page defining a problem type, **describedby** is usually more accurate.

## 7. Using the type URI and Link Header Together

**type** and the HTTP **Link** header can both point to documentation, yet they do not serve the same role.

- **type** is the primary identifier of the problem type under RFC 9457.
- **Link: rel="describedby"** advertises a link with a descriptive relation under RFC 8288.

If the type URI is dereferenceable and serves the error documentation directly, both URIs can be identical. If the API has a dedicated page identifying the problem type and a separate support guide page, they can differ.

Example:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Link: <https://api.example.com/docs/order-state-conflict>; rel="describedby"; type="text/html"

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "The order cannot be cancelled because it has already shipped.",
  "instance": "urn:uuid:6b6dfbf0-6a4f-4e2a-b4d4-ae41d68d8a13"
}
~~~

Clients can use **type** to classify the error and use the **describedby** relation to display the documentation guide. Do not force clients to parse **detail** text to infer the documentation URL.

## 8. Creating ProblemDetail in Spring MVC

Spring Framework supports RFC 9457 via **ProblemDetail**, **ErrorResponse**, **ErrorResponseException**, and **ResponseEntityExceptionHandler**.

Example using **@RestControllerAdvice** to handle a business error:

~~~java
import java.net.URI;
import java.util.UUID;

import org.springframework.hateoas.MediaTypes;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiProblemHandler {

    private static final URI ORDER_STATE_CONFLICT_TYPE =
        URI.create(
            "https://api.example.com/problems/order-state-conflict"
        );

    @ExceptionHandler(OrderStateConflictException.class)
    ResponseEntity<ProblemDetail> handleOrderStateConflict(
            OrderStateConflictException exception) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT,
            "The order cannot be cancelled because it has already shipped."
        );

        problem.setType(ORDER_STATE_CONFLICT_TYPE);
        problem.setTitle("Order state conflict");
        problem.setInstance(
            URI.create("urn:uuid:" + UUID.randomUUID())
        );

        HttpHeaders headers = new HttpHeaders();
        headers.add(
            HttpHeaders.LINK,
            "<" + ORDER_STATE_CONFLICT_TYPE + ">; rel=\"describedby\"; type=\"text/html\""
        );

        return ResponseEntity
            .status(HttpStatus.CONFLICT)
            .headers(headers)
            .contentType(MediaTypes.HTTP_PROBLEM_DETAILS_JSON)
            .body(problem);
    }
}
~~~

In this example:

- **ProblemDetail** holds the standard RFC 9457 fields.
- **type** points to a stable documentation URI.
- **instance** is generated separately for each error occurrence.
- The **Link** header advertises the **describedby** relation.
- **MediaTypes.HTTP_PROBLEM_DETAILS_JSON** specifies the **application/problem+json** media type.

If the application already has a **@ControllerAdvice** extending **ResponseEntityExceptionHandler**, you can place the additional logic inside an exception handler or appropriate handler method. Spring MVC also provides **ErrorResponse** so exceptions can carry status, headers, and a Problem Details body.

## 9. Using Link Objects to Build the HTTP Link Header

When an API has many error types, centralize documentation link creation in a helper to avoid repeating relation strings and header formatting.

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;

final class ProblemDocumentationLinks {

    private ProblemDocumentationLinks() {
    }

    static Link orderStateConflict() {
        return Link.of(
            "https://api.example.com/problems/order-state-conflict",
            IanaLinkRelations.DESCRIBED_BY
        )
        .withType(MediaType.TEXT_HTML_VALUE)
        .withTitle("Order state conflict documentation");
    }

    static void addTo(HttpHeaders headers, Link link) {
        String value = "<" + link.getHref() + ">; rel=\""
            + link.getRel().value() + "\"";

        if (link.getType() != null) {
            value += "; type=\"" + link.getType() + "\"";
        }

        if (link.getTitle() != null) {
            value += "; title=\"" + link.getTitle() + "\"";
        }

        headers.add(HttpHeaders.LINK, value);
    }
}
~~~

Usage:

~~~java
HttpHeaders headers = new HttpHeaders();

ProblemDocumentationLinks.addTo(
    headers,
    ProblemDocumentationLinks.orderStateConflict()
);
~~~

This helper builds a `Link` with the Spring HATEOAS API, then serializes the required attributes into HTTP `Link` header syntax. If extended to accept dynamic URIs or titles, ensure the values are validated and properly escaped according to header syntax.

## 10. Adding Links as an Extension Member in Problem Details

The HTTP `Link` header is the standard way to advertise links outside the response body. An API can also define an extension member if clients need to read the link list directly from JSON.

RFC 9457 allows problem types to define extension members, which may contain typed links for automated systems to consume.

Example **links** extension:

~~~json
{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "The order cannot be cancelled because it has already shipped.",
  "instance": "urn:uuid:6b6dfbf0-6a4f-4e2a-b4d4-ae41d68d8a13",
  "links": [
    {
      "rel": "describedby",
      "href": "https://api.example.com/problems/order-state-conflict",
      "type": "text/html",
      "title": "Order state conflict documentation"
    }
  ]
}
~~~

**links** here is an API-defined extension, not a standard RFC 9457 field with a fixed structure. The API must publish the extension schema so clients know how to read `rel`, `href`, `type`, and `title`.

In Spring MVC, you can add the extension via **ProblemDetail.setProperty**:

~~~java
Link documentationLink =
    ProblemDocumentationLinks.orderStateConflict();

problem.setProperty(
    "links",
    List.of(Map.of(
        "rel", documentationLink.getRel().value(),
        "href", documentationLink.getHref(),
        "type", documentationLink.getType(),
        "title", documentationLink.getTitle()
    ))
);
~~~

Spring Framework with Jackson maps `ProblemDetail` properties as top-level extension members in JSON. Therefore, the `links` property is serialized alongside `type`, `title`, `status`, `detail`, and `instance`.

Do not name the extension **_links** and assume the response will become HAL. **application/problem+json** remains Problem Details; extension links only carry the semantics published by the API.

## 11. Spring HATEOAS Problem and Extension Links

Spring HATEOAS provides the **org.springframework.hateoas.mediatype.problem.Problem** class to build representations in the RFC 7807 Problem Details format. RFC 9457 succeeds RFC 7807 and retains this core field model.

You can construct a `Problem` and add extensions:

~~~java
import java.net.URI;
import java.util.List;
import java.util.Map;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.mediatype.problem.Problem;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;

URI type = URI.create(
    "https://api.example.com/problems/order-state-conflict"
);

Link documentationLink = Link.of(
    type.toString(),
    IanaLinkRelations.DESCRIBED_BY
)
.withType(MediaType.TEXT_HTML_VALUE)
.withTitle("Order state conflict documentation");

Problem baseProblem = Problem.create()
    .withType(type)
    .withTitle("Order state conflict")
    .withStatus(HttpStatus.CONFLICT)
    .withDetail(
        "The order cannot be cancelled because it has already shipped."
    )
    .withInstance(
        URI.create("urn:uuid:6b6dfbf0-6a4f-4e2a-b4d4-ae41d68d8a13")
    );

Problem.ExtendedProblem<Map<String, Object>> problem =
    baseProblem.withProperties(Map.of(
        "links",
        List.of(Map.of(
            "rel", documentationLink.getRel().value(),
            "href", documentationLink.getHref(),
            "type", documentationLink.getType(),
            "title", documentationLink.getTitle()
        ))
    ));
~~~

**Problem** provides a builder for standard problem fields and **withProperties** for adding extensions. Note that **Problem** does not extend **RepresentationModel** and does not have a `Links` collection to call **add(Link)** directly. When you need links in the body, use an extension member with a clear schema; when you need standard links outside the body, use the HTTP **Link** header.

In new Spring MVC projects, Spring Framework's **ProblemDetail** is the direct choice for building RFC 9457 responses. Spring HATEOAS's **Problem** remains useful when an application already uses this abstraction or needs its builder for extension properties.

## 12. Error Documentation Is a Content-Negotiable Resource

A type URI does not have to return only a static HTML page. The API can serve multiple representations for the same documentation URI:

~~~http
GET /problems/order-state-conflict
Accept: text/html
~~~

The server returns an explanatory page for users or developers:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
~~~

An integration tool might request documentation in JSON format:

~~~http
GET /problems/order-state-conflict
Accept: application/json
~~~

If the API provides a JSON representation, the response can describe schema, causes, and remediation metadata.

The important point is that the type URI must preserve the problem type's identity. Documentation content can be improved or expanded without changing the error's identity.

Not every type URI is required to be machine-dereferenceable. RFC 9457 permits non-dereferenceable URIs, though resolvable URIs are encouraged so documentation discovery tooling can be added later.

## 13. Documentation Content and Remediation Links Are Different Things

Documentation explaining an error is not necessarily the endpoint to fix the error.

For example, a missing payment method error:

- **describedby** points to documentation explaining why a valid payment method is required.
- **payment** or an extension relation can point to the endpoint allowing the user to update their payment method.
- **instance** identifies the current error occurrence.

Example:

~~~json
{
  "type": "https://api.example.com/problems/payment-method-required",
  "title": "Payment method required",
  "status": 402,
  "detail": "Add a valid payment method before continuing.",
  "instance": "urn:uuid:7e7a8d3d-fc39-4fd2-86a4-9d5b42d4f90",
  "links": [
    {
      "rel": "describedby",
      "href": "https://api.example.com/problems/payment-method-required",
      "type": "text/html"
    },
    {
      "rel": "https://api.example.com/rels/payment-method",
      "href": "https://api.example.com/customers/7/payment-methods",
      "type": "application/hal+json"
    }
  ]
}
~~~

The relation URI **https://api.example.com/rels/payment-method** is an API-defined extension relation. Documentation must describe the meaning of the relation and how to use the target endpoint.

Do not turn every link in an error into an executable action. A documentation link only helps explain the issue; a remediation link indicates an endpoint capable of changing state. The server must still check permissions and business preconditions when the client calls the action endpoint.

## 14. Keeping Documentation Stable When the API Evolves

A problem type URI is part of the contract. Changing the URI simply because a page was renamed or a website was restructured can break clients' ability to recognize the error type.

Separate the problem type identifier from deployment file paths:

~~~text
/problem-types/order-state-conflict
/docs/problems/order-state-conflict
/static/content/errors/order-state-conflict.html
~~~

You can use redirects from the type URI to the current documentation location, but keep the identifier URI long-lived and manage redirects carefully. Ideally, design the type URI from the start so it can remain stable.

When the semantics of an error change significantly, consider creating a new problem type instead of altering the meaning of an existing URI. For instance, if **order-state-conflict** originally applied only when an order had already shipped, but is later used for any data conflict, clients could misinterpret it if the same type URI is reused.

## 15. Localization for Error Documentation Pages

Documentation can support multiple languages. The URI identifying the problem type stays stable, while the server selects the language based on **Accept-Language**.

Example:

~~~http
GET /problems/order-state-conflict
Accept: text/html
Accept-Language: vi
~~~

The server can return the Vietnamese page:

~~~http
Content-Language: vi
Vary: Accept-Language
~~~

If the same URI serves multiple languages, caches must vary by `Accept-Language`. Do not embed the locale into the type URI solely to select a translation, unless the API genuinely defines distinct problem types per language.

The **title** and **detail** fields in Problem Details can also be internationalized. `title` should preserve stable semantics, while the wording can be translated according to the language requested by the client.

## 16. Do Not Let Error Documentation Expose Internal Information

Error documentation pages are public or semi-public resources depending on the API. Include only the information needed for callers to understand and resolve the error.

Do not publish:

- Stack traces or internal class names.
- SQL, table names, and database structures.
- Internal hostnames, private IPs, or server paths.
- Access tokens, session IDs, or credentials.
- Personal data of other users.
- Security details that could aid system reconnaissance.

The **detail** field should guide the client in fixing the request. Diagnostic information meant for support should be retrieved using the instance ID through an authenticated and authorized system.

If the instance URI is dereferenceable, that endpoint must verify permissions before returning details of the occurrence. An unguessable UUID is not a substitute for authorization.

## 17. Integrating with ErrorResponse and ResponseEntityExceptionHandler

Spring MVC can return Problem Details from **@ExceptionHandler** or **@RequestMapping**. For framework errors, built-in Spring MVC exceptions can implement **ErrorResponse**.

To centralize handling of multiple exceptions, extend **ResponseEntityExceptionHandler** inside a **@ControllerAdvice**. There, the application can attach the type URI or `Link` header per error type.

One way to organize this is to create a registry for problem metadata:

~~~java
record ProblemDocumentation(
    URI type,
    URI documentation,
    String title
) {}

final class ProblemCatalog {

    static final ProblemDocumentation ORDER_STATE_CONFLICT =
        new ProblemDocumentation(
            URI.create(
                "https://api.example.com/problems/order-state-conflict"
            ),
            URI.create(
                "https://api.example.com/problems/order-state-conflict"
            ),
            "Order state conflict"
        );

    private ProblemCatalog() {
    }
}
~~~

Handlers use the catalog to build the body and headers. When multiple exceptions share the same problem type, they can share the same metadata. If an exception needs its own type URI, add a new entry and corresponding documentation.

Centralizing metadata prevents situations where the body uses one type URI while the `Link` header points to different documentation.

## 18. Testing type URI and Documentation Links with MockMvc

Tests should verify both the Problem Details body and the HTTP `Link` header.

Example key assertions:

~~~java
mockMvc.perform(
        post("/orders/42/cancel")
            .accept(MediaTypes.HTTP_PROBLEM_DETAILS_JSON)
    )
    .andExpect(status().isConflict())
    .andExpect(content().contentTypeCompatibleWith(
        MediaTypes.HTTP_PROBLEM_DETAILS_JSON
    ))
    .andExpect(jsonPath("$.type")
        .value(
            "https://api.example.com/problems/order-state-conflict"
        ))
    .andExpect(jsonPath("$.title")
        .value("Order state conflict"))
    .andExpect(jsonPath("$.instance").isNotEmpty())
    .andExpect(header().string(
        HttpHeaders.LINK,
        org.hamcrest.Matchers.containsString("rel=\"describedby\"")
    ));
~~~

You can assert the exact `href` of the documentation link:

~~~java
.andExpect(header().string(
    HttpHeaders.LINK,
    org.hamcrest.Matchers.containsString(
        "https://api.example.com/problems/order-state-conflict"
    )
));
~~~

If the API defines a **links** extension, verify both the relation and `href` in the body:

~~~java
.andExpect(jsonPath("$.links[0].rel").value("describedby"))
.andExpect(jsonPath("$.links[0].href")
    .value("https://api.example.com/problems/order-state-conflict"));
~~~

Write separate tests for the documentation page:

- The type URI returns HTTP 200.
- `Content-Type` is compatible with `text/html`.
- The page has the correct heading and problem type.
- The content describes how to resolve the error.
- Translations include the appropriate `Content-Language`.
- Caches include `Vary: Accept-Language` when the representation varies by language.

## 19. How Clients Use Error Documentation Links

Clients should process errors in sequence:

1. Read the HTTP status to pick the general handling branch.
2. If the body is Problem Details, read `type` to classify the problem type.
3. Use the extension member or HTTP `Link` header to locate related documentation.
4. Display `detail` as guidance for the current request.
5. Only follow a remediation link when the client understands the relation and the user is authorized.
6. Log `instance` to aid support lookup when needed.

RFC 9457 advises clients not to automatically dereference the type URI in every situation. Developer tools, admin consoles, or support interfaces can offer a button to open documentation so users can view guidance intentionally.

Clients should not parse `detail` text to infer actions or URLs. If machine-processable data is required, publish an extension member or typed link with an explicit schema.

## 20. Common Pitfalls

| Mistake | Consequence | Resolution |
|---|---|---|
| Using `instance` as a documentation link | Every error looks like a separate error type | Use `type` to identify the problem type |
| Using the same `type` for all errors | Clients cannot distinguish business errors | Define a `type` URI per problem type |
| Using relative URIs without a clear base | Clients resolve to different URIs | Prefer absolute URIs |
| Changing the `type` URI when moving HTML files | Clients lose a stable identifier | Maintain the URI and use controlled redirects |
| Putting stack traces into `detail` | Exposes internal structure | Return only safe guidance for clients |
| Treating `links` as a standard RFC 9457 field | Clients do not know the extension schema | Document the extension contract or use the `Link` header |
| Treating `ProblemDetail` as a HAL resource | Clients expect `_links` that are absent | Use Problem Details and extension links properly |
| Automatically fetching every `type` URI | Can trigger unnecessary requests | Only open documentation in developer/support contexts |
| Using `describedby` for an update action | Clients misunderstand the link's purpose | Use a dedicated relation describing the action |
| Publishing remediation links without checking permissions | May leak or trigger unauthorized operations | Enforce authorization on the target endpoint |

## 21. Workflow for Designing Links to Error Documentation

When building error representations for Spring HATEOAS, follow these steps:

1. Identify a distinct problem type for each business error that needs differentiation.
2. Choose an absolute `type` URI and keep it stable.
3. Publish HTML documentation explaining causes and resolutions at the `type` URI.
4. Use `ProblemDetail` or `Problem` to construct responses per Problem Details.
5. Set the `type` URI in the `type` field and a unique `instance` URI for the specific occurrence.
6. Advertise documentation using the `Link` header with the `describedby` relation.
7. If links are needed in the JSON body, define an extension member and its schema.
8. Use a separate relation for remediation actions; do not confuse them with documentation links.
9. Audit security, access control, and disclosed information.
10. Test the body, `type` URI, `Link` header, docs endpoint, and localization.
11. Keep the `type` URI compatible as the website or documentation layout evolves.

Links to error documentation make HTTP responses more understandable and discoverable. RFC 9457 provides the `type` URI to identify the problem type; RFC 8288 provides the `describedby` relation to advertise descriptive links; Spring MVC and Spring HATEOAS provide the abstractions to construct Problem Details and structured links. When `type` URIs are stable, documentation is clear, and links carry accurate semantics, clients can handle errors consistently across API versions.

## References

- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [IANA — Link Relation Types](https://www.iana.org/assignments/link-relations/)
- [Spring Framework — Error Responses and ProblemDetail](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html)
- [Spring HATEOAS API — Problem](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/problem/Problem.html)
- [Spring HATEOAS API — Link](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [Spring HATEOAS API — IanaLinkRelations](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [Spring HATEOAS API — MediaTypes](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/MediaTypes.html)
