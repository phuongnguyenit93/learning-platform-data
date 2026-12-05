# Links in Error Responses

## Objectives

A REST API can return errors when a request is invalid, a resource no longer exists, an operation conflicts with the current state, or the user has not met a business precondition. A good error response should help clients understand the problem type, identify the specific occurrence, and know what next steps are available.

Spring HATEOAS can help the server publish recovery URIs such as a help page, a list of payment methods, or a resource that needs updating. However, error representations typically use Problem Details per RFC 9457, not HAL. Therefore, you need to choose how to include links in the response so that clients understand them and the media type remains faithful to the error contract.

After this lesson, you will be able to:

- Distinguish Problem Details from HAL error representations.
- Understand the roles of the `type`, `title`, `status`, `detail`, and `instance` fields.
- Add recovery URIs to an extension member of Problem Details.
- Build URIs with `WebMvcLinkBuilder` inside `@ControllerAdvice`.
- Use the HTTP `Link` header for standard link relations.
- Choose between Spring Framework's `ProblemDetail` and Spring HATEOAS's `Problem`.
- Handle errors from Spring Security and test error links with `MockMvc`.

## What Can Error Responses Help Clients Do?

The HTTP status indicates the outcome at the protocol level, such as `400 Bad Request`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, or `422 Unprocessable Content`. The body can provide additional machine-readable information so clients can fix the request or navigate to a remediation step.

For example, when a payment is declined because the payment method has expired, the client may need:

- A stable error category code to distinguish it from other payment errors.
- A concise message for the user.
- The URI of the error occurrence for support or lookup.
- A link to a troubleshooting guide page.
- A link to the list of payment methods so the user can pick another method.

A response might look like this:

~~~http
HTTP/1.1 402 Payment Required
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/payment-declined",
  "title": "Payment was declined",
  "status": 402,
  "detail": "Choose another payment method and submit the payment again.",
  "instance": "https://api.example.com/problem-occurrences/7f8c2d",
  "links": [
    {
      "rel": "help",
      "href": "https://docs.example.com/payments/declined"
    },
    {
      "rel": "payment-methods",
      "href": "https://api.example.com/api/payment-methods"
    }
  ]
}
~~~

In this example, `links` is an API-defined extension member. It informs the client of URIs related to resolving the error. Clients should only process relations they understand; unrecognized extension members should be ignored so the API can evolve in the future.

## Distinguishing Problem Details Fields

RFC 9457 defines the following standard fields:

| Field | Meaning | Role in Navigation |
|---|---|---|
| `type` | URI identifying the problem type. | Can point to documentation describing the error type. |
| `title` | Short summary of the problem type. | For human readers; should not be used as an error code for comparison. |
| `status` | HTTP status of the error occurrence. | Must match the actual status in the HTTP response. |
| `detail` | Specific explanation for this error occurrence. | Should guide how to fix the request, without internal debug info. |
| `instance` | URI identifying the specific error occurrence. | Can be used for lookup or sent to support. |
| Extension members | Additional data defined by the problem type. | Can contain `links`, `errors`, `balance`, or relevant business data. |

Do not confuse `type`, `instance`, and recovery links:

- `type` identifies the error category, such as `payment-declined`. If this URI is dereferenceable, it should provide documentation describing the error type.
- `instance` identifies a specific occurrence of the error. It can be a dereferenceable URI or simply an opaque identifier.
- `links` advertises resources or next steps that the client can use.

Do not use `detail` as a place to embed URLs that clients must parse from text. Put URIs in clearly structured extension members so clients do not depend on language or message phrasing.

## Problem Details Does Not Automatically Have HAL _links

HAL has its own linking structure, typically placing links inside `_links`. Problem Details has the `application/problem+json` media type and its own set of standard fields. RFC 9457 does not define a `_links` field or a standard `links` structure.

Therefore, when an API uses Problem Details, there are two common approaches:

1. Define an extension member such as `links` containing objects with `rel` and `href`. This structure is part of the API contract.
2. Send link relations via the HTTP `Link` header per RFC 8288. This is useful for links with standard semantics that do not require adding structure to the body.

Header example:

~~~http
Link: <https://docs.example.com/payments/declined>; rel="help"
Link: </api/payment-methods>; rel="payment-methods"
~~~

Both approaches can be used together if clients need both extension data and header links. Do not serialize an `EntityModel<ProblemDetail>` into HAL and then set `Content-Type` to `application/problem+json`; a HAL body no longer conforms to the Problem Details structure.

If you want the error body to actually use `_links`, choose a hypermedia media type such as HAL and design the error representation according to that media type. When compatibility with RFC 9457-aware clients is needed, keep Problem Details and define a documented extension member.

## Building Recovery Links with WebMvcLinkBuilder

Spring HATEOAS can generate URIs for error links based on controller mappings. For example, a `help` link points to API documentation, and `payment-methods` points to the payment methods collection:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link help = linkTo(methodOn(HelpController.class)
        .paymentDeclined())
        .withRel(IanaLinkRelations.HELP);

Link paymentMethods = linkTo(methodOn(PaymentMethodController.class)
        .findAll())
        .withRel(LinkRelation.of("payment-methods"));
~~~

`methodOn(...)` creates a proxy so Spring HATEOAS reads the method mapping without invoking the actual controller method. `linkTo(...)` builds the URI from the mapping and the current request context. The `help` relation uses a standard relation; `payment-methods` is an API-specific business relation.

If a link points to an external URI such as a documentation page hosted on another system, you can create it using `Link.of(...)` with a configured public URI. Never assemble internal URLs or service hostnames into the error body.

## Adding Links to Spring Framework's ProblemDetail

Spring Framework provides `ProblemDetail` for RFC 9457. `ProblemDetail` has standard fields and a `properties` map for adding extension members. With Jackson, Spring registers a mixin so additional properties are serialized as top-level JSON fields.

Example `@RestControllerAdvice` handling a payment error:

~~~java
import java.net.URI;
import java.util.List;
import java.util.Map;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestControllerAdvice
class PaymentExceptionHandler {

    @ExceptionHandler(PaymentDeclinedException.class)
    ResponseEntity<ProblemDetail> handlePaymentDeclined(
            PaymentDeclinedException exception) {

        Link help = linkTo(methodOn(HelpController.class)
                .paymentDeclined())
                .withRel(IanaLinkRelations.HELP);

        Link paymentMethods = linkTo(methodOn(PaymentMethodController.class)
                .findAll())
                .withRel(LinkRelation.of("payment-methods"));

        List<Map<String, String>> links = List.of(
                Map.of(
                        "rel", "help",
                        "href", help.getHref()),
                Map.of(
                        "rel", "payment-methods",
                        "href", paymentMethods.getHref()));

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.PAYMENT_REQUIRED,
                "Choose another payment method and submit the payment again.");

        problem.setType(URI.create(
                "https://api.example.com/problems/payment-declined"));
        problem.setTitle("Payment was declined");
        problem.setInstance(URI.create(
                "https://api.example.com/problem-occurrences/"
                        + exception.getOccurrenceId()));
        problem.setProperty("links", links);

        return ResponseEntity.status(HttpStatus.PAYMENT_REQUIRED)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }
}
~~~

This example assumes `PaymentDeclinedException` has `getOccurrenceId()` and the target controllers have the corresponding methods. `ProblemDetail.setProperty("links", links)` adds the `links` extension member; each element contains a `rel` and `href`. Clients can look up the `payment-methods` relation to navigate the user to the collection.

The status inside `ProblemDetail` and the HTTP response status must match. Here both are `402`. If you return `ProblemDetail` directly from an `@ExceptionHandler`, Spring MVC can also use its `status` field to build the response. Use `ResponseEntity` when you want to set additional headers or explicitly control the status.

## Using Spring HATEOAS's Problem Type

Spring HATEOAS also provides `Problem` in the `org.springframework.hateoas.mediatype.problem` package. This is a domain type for Problem Details with methods to set `type`, `title`, `status`, `detail`, `instance`, and `withProperties(...)`.

Example creating a `Problem` with extension links:

~~~java
import java.net.URI;
import java.util.List;
import java.util.Map;

import org.springframework.hateoas.mediatype.problem.Problem;
import org.springframework.http.HttpStatus;

Problem problem = Problem.create()
        .withType(URI.create(
                "https://api.example.com/problems/payment-declined"))
        .withTitle("Payment was declined")
        .withStatus(HttpStatus.PAYMENT_REQUIRED)
        .withDetail("Choose another payment method and submit the payment again.")
        .withInstance(URI.create(
                "https://api.example.com/problem-occurrences/7f8c2d"))
        .withProperties(Map.of(
                "links",
                List.of(
                        Map.of(
                                "rel", "help",
                                "href", "https://docs.example.com/payments/declined"),
                        Map.of(
                                "rel", "payment-methods",
                                "href", "/api/payment-methods"))));
~~~

When using Spring HATEOAS's `Problem` type, configure the corresponding HTTP Problem Details media type with `@EnableHypermediaSupport(type = HypermediaType.HTTP_PROBLEM_DETAILS)` if the application needs to register this support explicitly:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HTTP_PROBLEM_DETAILS)
class ProblemDetailsConfiguration {
}
~~~

`Problem` is not a `RepresentationModel` and does not automatically convert extension members into HAL `_links`. URIs added via `withProperties(...)` remain extension data according to the Problem Details contract. If the application already configures another hypermedia type, check how media types are registered in your application before adding a separate `@EnableHypermediaSupport` configuration.

`@EnableHypermediaSupport` accepts one hypermedia type configuration per annotation. If the application uses HAL for success responses and needs Problem Details for errors, do not assume a single annotation will automatically enable both formats at the same time. With Spring MVC, you can continue using `ProblemDetail` and `setProperty(...)` as in the earlier example; this approach does not require changing the application's primary hypermedia type.

## Spring MVC and Centralized Error Handling

Spring Framework supports the following abstractions:

| Abstraction | Role |
|---|---|
| `ProblemDetail` | RFC 9457 body with standard fields and extension properties. |
| `ErrorResponse` | Contract providing HTTP status, headers, and a `ProblemDetail` body for errors. |
| `ErrorResponseException` | Convenient base class for exceptions carrying HTTP error response details. |
| `ResponseEntityExceptionHandler` | Base class for `@ControllerAdvice`, handling many built-in MVC exceptions. |

You can extend `ResponseEntityExceptionHandler` to standardize Spring MVC errors and add dedicated handlers for business exceptions. In Spring Boot, the property `spring.mvc.problemdetails.enabled=true` enables auto-configuration for Problem Details on built-in MVC exceptions.

If you need to customize a built-in exception when Boot has already configured a handler, ensure the custom `@ControllerAdvice` takes precedence over the auto-configured handler. Do not create two handlers that catch the same exception without controlling their order.

Authentication and authorization errors from Spring Security may be handled inside the security filter chain before a request reaches a controller. `@ControllerAdvice` will not necessarily catch them. For `401` and `403` errors originating from Spring Security, configure `AuthenticationEntryPoint` and `AccessDeniedHandler` to produce Problem Details and appropriate links.

## Link Headers in Error Responses

The HTTP `Link` header per RFC 8288 can advertise one or more link relations without modifying the Problem Details body structure:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Link: </docs/orders/conflict>; rel="help"
Link: </api/orders/order-42>; rel="current"
~~~

A link header is useful when clients already support Web Linking and need a standard relation or reference URI without reading JSON extension members. A body extension is more suitable when the application needs a custom structure with multiple fields per link, such as `rel`, `href`, `title`, or `type`.

In a controller, you can add `Link` header values to a `ResponseEntity` using `HttpHeaders.LINK`. The header value follows RFC 8288 syntax, with the URI reference enclosed in angle brackets and a `rel` attribute. When there are multiple links, send multiple `Link` header values rather than concatenating them in an arbitrary format.

Not every link should appear in an error response. Only publish links helpful for resolving the error, such as `help`, `payment-methods`, or `current` representation. If the target resource requires permissions, that endpoint must still perform authentication and authorization as usual.

## Choosing Relations and Designing Recovery Paths

Relations must describe the meaning of the link, not Java class or method names. Use standard relations like `help` when the semantics fit, and custom relations like `payment-methods` for domain-specific needs.

Examples:

| Error Type | Useful Links | Purpose |
|---|---|---|
| Payment declined | `help`, `payment-methods` | Read instructions or choose another method. |
| Data conflict | `current`, `help` | Fetch the current representation and see how to resolve the conflict. |
| Validation failed | `help`, `profile` | View field rules or the data contract. |
| Session expired | `login` or an API-defined login relation | Restart the authentication flow. |
| Rate limited | `help`, `status` | View rate-limit policies or service status. |

For validation errors, provide an `errors` extension containing error codes and JSON Pointers to locations in the request body. A `help` link can point to schema or validation rule documentation. Do not require clients to parse the `detail` sentence to find field names.

A retry link should only appear when the operation can be safely retried. For non-idempotent requests, clients must know the idempotency rules or use an idempotency key before retrying. Do not publish a generic retry link for every `5xx` error if the operation could create duplicate transactions.

## Security and Error Response Content

An error response is public API output. Do not include stack traces, SQL queries, table names, internal file paths, access tokens, secrets, unnecessary personal data, or raw exception messages in `detail` or extension members.

When generating links, keep in mind:

- Do not expose URIs of resources the caller is not permitted to know about.
- Do not put tokens or sensitive data in query strings.
- Do not rely on hidden links as a security mechanism; target endpoints must still enforce authorization.
- Do not build links from untrusted `Host` or forwarded headers.
- Do not let `instance` leak sequential IDs or internal information unnecessarily.
- Only link to external systems when the destination is controlled and intentional.

The `type` URI can point to public documentation describing the problem type. `instance` should be a unique identifier for the occurrence and can correlate with internal logs. Do not return sensitive correlation IDs or raw log data directly to clients.

## Testing Error Links with MockMvc

Test the response status, media type, and extension links:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@Test
void paymentDeclinedResponseContainsRecoveryLinks() throws Exception {
    mockMvc.perform(post("/api/payments")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("""
                            {
                              "orderId": "order-42",
                              "paymentMethodId": "expired-card"
                            }
                            """))
            .andExpect(status().isPaymentRequired())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(jsonPath("$.type").value(
                    "https://api.example.com/problems/payment-declined"))
            .andExpect(jsonPath("$.status").value(402))
            .andExpect(jsonPath("$.links[0].rel").value("help"))
            .andExpect(jsonPath("$.links[0].href").exists())
            .andExpect(jsonPath("$.links[1].rel").value("payment-methods"))
            .andExpect(jsonPath("$.links[1].href").exists());
}
~~~

The test assumes the endpoint and service are configured to throw `PaymentDeclinedException`. If links are created with `WebMvcLinkBuilder`, assert `href` against the mapped path and avoid hardcoding absolute hostnames or ports if they vary in the test environment.

If the API sends a `Link` header, test the header separately:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;

// requestBody is the input JSON prepared in the test fixture.
mockMvc.perform(post("/api/payments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody))
        .andExpect(status().isPaymentRequired())
        .andExpect(header().string(
                HttpHeaders.LINK,
                containsString("rel=\"help\"")));
~~~

With `@ControllerAdvice`, you should test that:

- Business exceptions map to the expected HTTP status.
- `Content-Type` is `application/problem+json`.
- `status` in the body matches the HTTP status.
- `type` is stable and `instance` properly identifies the occurrence.
- Extension `links` contain the expected `rel` and `href`.
- Links are generated from controller mappings with the correct context path.
- Error responses do not leak exception messages or sensitive data.

For `401`/`403` errors from Spring Security, use `MockMvc` with the security filter chain enabled and test `AuthenticationEntryPoint`/`AccessDeniedHandler`. Do not test `@ControllerAdvice` alone and assume all security errors are covered.

## Common Pitfalls

- **Treating Problem Details as HAL:** `application/problem+json` does not automatically have `_links`; use an extension member or the `Link` header.
- **Putting URLs inside `detail`:** Clients should not parse prose text; use structured links.
- **Confusing `type` with a recovery link:** `type` identifies the error category and usually points to documentation describing the problem type.
- **Using `instance` as an action link:** `instance` identifies the error occurrence, not an endpoint for the client to perform an action.
- **Desynchronized status:** The `status` field in the body must match the actual HTTP status.
- **Returning a HAL body with a Problem Details `Content-Type`:** The media type and JSON structure must agree.
- **Using `VndErrors` for new projects:** This type is deprecated; use Problem Details or Spring HATEOAS's `Problem`.
- **Assuming `ControllerAdvice` handles all errors:** Errors from the Spring Security filter chain require dedicated entry points and access denied handlers.
- **Publishing links to forbidden resources:** Only publish links usable in the current context; endpoints must still check authorization.
- **Publishing unsafe retries:** Consider idempotency and potential side effects before offering a retry link.
- **Putting stack traces in `detail`:** Only provide information that helps clients fix the request; keep debug data in internal logs.

## Error Link Design Workflow

1. Choose the HTTP status that matches the error semantics.
2. Define a stable problem `type` URI and safe displayable `title`/`detail` text.
3. Generate an `instance` to identify the specific occurrence.
4. Determine which relations and URIs genuinely help the client recover from the error.
5. Build URIs using `WebMvcLinkBuilder` or a trusted public configuration source.
6. Add links to a Problem Details extension member or the HTTP `Link` header.
7. Ensure the media type, body `status`, and HTTP status are consistent.
8. Verify authorization on target resources and strip sensitive information.
9. Test the error body, link headers, and errors generated by the security filter chain.

Links in error responses help clients understand the next step after a request fails. When using Problem Details as the error format, preserve RFC 9457 semantics and publish links via a structured extension member or the HTTP `Link` header. Spring HATEOAS helps build URIs from mappings so recovery paths stay aligned with the API, while Spring MVC provides `ProblemDetail` and `ResponseEntityExceptionHandler` to standardize error content.

## References

- Spring HATEOAS Reference Documentation, HTTP Problem Details: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.problem
- Spring HATEOAS API, Problem: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/problem/Problem.html
- Spring Framework Reference Documentation, Error Responses: https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html
- Spring Framework API, ProblemDetail: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ProblemDetail.html
- RFC 9457, Problem Details for HTTP APIs: https://www.rfc-editor.org/rfc/rfc9457
- RFC 8288, Web Linking: https://www.rfc-editor.org/rfc/rfc8288
