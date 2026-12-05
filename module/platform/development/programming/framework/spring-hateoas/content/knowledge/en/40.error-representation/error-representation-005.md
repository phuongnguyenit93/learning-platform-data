# Support Links

When a REST API returns an error, the HTTP status code indicates the general outcome, but it may not tell the client what to do next. For example, a payment error might occur because of insufficient balance, invalid card details, or an account requiring verification. An appropriate support link helps the client or user locate the right guide, help page, or incident-handling channel.

In hypermedia, that link is advertised via a link relation. The standard IANA relation is `help`, provided by Spring HATEOAS via `IanaLinkRelations.HELP`. For Problem Details responses using the `application/problem+json` media type, the appropriate approach is to send the support link in the HTTP `Link` header. If the API uses a HAL-based error representation, you can add the `help` link directly to the `RepresentationModel`.

This lesson explains how to choose and advertise support links in error responses, how to combine Spring HATEOAS with Problem Details, and how to test so clients can discover guidance without parsing error message strings.

## Objectives

After this lesson, you will be able to:

- Explain the role of support links in error representations.
- Use the `help` relation from `IanaLinkRelations.HELP`.
- Distinguish a support link from a problem `type` URI and a problem `instance` URI.
- Advertise a support link in the HTTP `Link` header alongside Problem Details.
- Add a support link to a HAL-based error representation.
- Centralize error responses using `@RestControllerAdvice`.
- Test HTTP status, media type, Problem Details, and support links.
- Avoid leaking internal information through error bodies and support links.
- Recognize the legacy `VndErrors` API and the deprecated `REL_HELP` constant.

## Why Do Error Responses Need Support Links?

Suppose a client submits a payment request, and the server rejects it due to insufficient account balance. A response with only `403 Forbidden` informs the client that the server denied the request, but does not point to where to learn how to resolve it.

Problem Details can describe the error with structured data:

```json
{
  "type": "https://api.example.com/problems/out-of-credit",
  "title": "Insufficient balance",
  "status": 403,
  "detail": "Your current balance is insufficient to complete the payment.",
  "instance": "https://api.example.com/problem-occurrences/8a9c2d"
}
```

The server can additionally advertise a `help` link pointing to a troubleshooting page for this error. Clients can look up the link by the `help` relation, render it for the user, or record it in support logs.

A support link is useful when:

- Users need resolution instructions tailored to a specific business error type.
- Clients need to indicate where to view relevant documentation, FAQs, or policies.
- Support teams need a stable URI to refer users to.
- An error has multiple remediation paths and a short response message cannot explain them adequately.

Do not force clients to parse the `detail` string to infer a URL or action. `detail` is meant for human explanation; link relations provide structured navigation metadata.

## The help Relation in Spring HATEOAS

IANA defines the `help` relation to point to a resource providing context-sensitive help for the current resource. Spring HATEOAS provides the constant:

```java
import org.springframework.hateoas.IanaLinkRelations;
```

You can create a support link with `Link.of()`:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link help = Link.of(
    "https://support.example.com/payments/out-of-credit",
    IanaLinkRelations.HELP
);
```

This link has two parts:

- Target URI: the support page for insufficient-balance payment errors.
- Relation `help`: indicates the target is help documentation tied to the current context.

The relation describes the meaning of the link. Clients can locate the link by relation without needing to know how URLs are organized by path.

If display metadata is needed for users, you can attach a title and media type:

```java
Link help = Link.of(
        "https://support.example.com/payments/out-of-credit",
        IanaLinkRelations.HELP)
    .withTitle("How to resolve insufficient balance errors")
    .withType("text/html");
```

`Link` is an immutable value object. The `withTitle()` and `withType()` methods return a new instance; keep the returned value as shown.

## Distinguishing help Link, problem type, and problem instance

Problem Details under RFC 9457 has standard members with distinct purposes:

| Member | Role | Example |
|---|---|---|
| `type` | Identifies the problem category; URI can point to documentation describing the error type | `https://api.example.com/problems/out-of-credit` |
| `title` | Short name of the problem category | Insufficient balance |
| `detail` | Specific explanation for this error occurrence | Your current balance is insufficient to complete the payment. |
| `instance` | Identifies the specific occurrence of the error | `https://api.example.com/problem-occurrences/8a9c2d` |
| Link relation `help` | Navigates to a context-sensitive help resource | `https://support.example.com/payments/out-of-credit` |

`type` and `help` may both lead to documentation, but they do not have to be the same URI:

- `type` is the primary identifier of the problem type. If it is a dereferenceable URI, RFC 9457 recommends that it serve human-readable documentation about the error type.
- `help` is a navigation relation to a help source relevant to the current response. The target can be a troubleshooting guide, support page, or operational documentation.
- `instance` identifies a single error occurrence. It is not by default a help page or an endpoint for creating a support ticket.

Keeping these roles separate ensures clients do not have to guess a URI's meaning from its path structure.

RFC 9457 recommends using absolute URIs for `type` and `instance` whenever possible. An `instance` URI may be non-dereferenceable and simply serve as an occurrence identifier; if dereferenceable, the server can expose additional incident details subject to security policies.

## Why Use the HTTP Link Header with Problem Details?

Spring HATEOAS provides the `Problem` type in the `org.springframework.hateoas.mediatype.problem` package. This type represents Problem Details properties and supports adding extension properties. However, `Problem` does not extend `RepresentationModel` and does not have an `add(Link)` API like `EntityModel` or HAL models.

The Javadoc of `Problem` in Spring HATEOAS 3.1.2 still references the RFC 7807 model. RFC 9457 has superseded RFC 7807; the core members used in this lesson remain compatible with the current Problem Details format. When designing new APIs, use RFC 9457 as the communication standard.

Therefore, when a response uses `application/problem+json`, keep the body in the Problem Details structure and advertise the support link via the HTTP `Link` header per RFC 8288:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Link: <https://support.example.com/payments/out-of-credit>; rel="help"; type="text/html"

{
  "type": "https://api.example.com/problems/out-of-credit",
  "title": "Insufficient balance",
  "status": 403,
  "detail": "Your current balance is insufficient to complete the payment.",
  "instance": "https://api.example.com/problem-occurrences/8a9c2d"
}
```

The HTTP `Link` header can accompany many kinds of response bodies. Clients do not need to know whether the body is Problem Details, plain JSON, or another format to recognize the `help` relation.

This also maintains clear boundaries:

- The Problem Details body describes the issue.
- The HTTP `Link` header supplies hypermedia links per the Web Linking standard.
- `Content-Type` identifies the body format.
- The HTTP status describes the request outcome.

## Building Problem Details and the help Header

The following example uses Spring HATEOAS `Problem` to construct the body and uses `Link` with `IanaLinkRelations.HELP` to describe the support target. The header is serialized in RFC 8288 syntax:

```java
import java.net.URI;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.mediatype.problem.Problem;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

class PaymentErrorResponses {

    ResponseEntity<Problem> outOfCredit(String occurrenceId) {

        Problem problem = Problem.create()
            .withType(URI.create(
                "https://api.example.com/problems/out-of-credit"))
            .withTitle("Insufficient balance")
            .withStatus(HttpStatus.FORBIDDEN)
            .withDetail(
                "Your current balance is insufficient to complete the payment.")
            .withInstance(URI.create(
                "https://api.example.com/problem-occurrences/" + occurrenceId));

        Link help = Link.of(
            "https://support.example.com/payments/out-of-credit",
            IanaLinkRelations.HELP);

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaTypes.HTTP_PROBLEM_DETAILS_JSON);
        headers.add(
            HttpHeaders.LINK,
            "<" + help.getHref() + ">; rel=\""
                + help.getRel().value() + "\"");

        return ResponseEntity.status(HttpStatus.FORBIDDEN)
            .headers(headers)
            .body(problem);
    }
}
```

The snippet uses `Link` to hold the relation and URI within the Spring HATEOAS model. When writing to the HTTP header, it constructs the `Link` string in RFC 8288 syntax using `getHref()` and `getRel().value()`.

If you want to add `title` or `type` to the header link, append the corresponding parameters:

```http
Link: <https://support.example.com/payments/out-of-credit>; rel="help"; type="text/html"; title="How to resolve insufficient balance errors"
```

When manually constructing header values, ensure URIs and parameters are properly escaped per HTTP syntax. If a title contains quotes or special characters, escape them or omit the `title` parameter and let the target document provide its own title.

### Using Spring HATEOAS MediaTypes

Spring HATEOAS provides a media type constant for Problem Details:

```java
import org.springframework.hateoas.MediaTypes;

headers.setContentType(MediaTypes.HTTP_PROBLEM_DETAILS_JSON);
```

Using this constant avoids repeating the `"application/problem+json"` string across controllers. If the response is built with Spring Framework's `ProblemDetail`, you can still use the same media type and HTTP `Link` header.

## Centralizing Error Responses with ControllerAdvice

In real-world applications, avoid duplicating Problem Details and `help` link creation in every controller. You can centralize exception-to-error-response mapping in `@RestControllerAdvice`:

```java
import java.net.URI;
import java.util.UUID;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.mediatype.problem.Problem;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(InsufficientBalanceException.class)
    ResponseEntity<Problem> handleInsufficientBalance(
            InsufficientBalanceException exception) {

        String occurrenceId = UUID.randomUUID().toString();

        Problem problem = Problem.create()
            .withType(URI.create(
                "https://api.example.com/problems/out-of-credit"))
            .withTitle("Insufficient balance")
            .withStatus(HttpStatus.FORBIDDEN)
            .withDetail(
                "Please check your balance or choose another payment method.")
            .withInstance(URI.create(
                "https://api.example.com/problem-occurrences/" + occurrenceId));

        Link help = Link.of(
            "https://support.example.com/payments/out-of-credit",
            IanaLinkRelations.HELP);

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaTypes.HTTP_PROBLEM_DETAILS_JSON);
        headers.add(
            HttpHeaders.LINK,
            "<" + help.getHref() + ">; rel=\""
                + help.getRel().value() + "\"");

        return ResponseEntity.status(HttpStatus.FORBIDDEN)
            .headers(headers)
            .body(problem);
    }
}
```

This example assumes `InsufficientBalanceException` is a business exception thrown by an application service. In a real application, you can use a dedicated factory or component to standardize `type` URI, `title`, `detail`, `instance`, and `help` links for each error type.

Do not use the same generic support page for every error if users need different instructions. You can define a map from problem type to help URI or create a policy service to select links based on exception type.

## Adding a help Link to a HAL Error Representation

Some APIs want error responses to also be HAL hypermedia representations. In that case, you can create a custom model extending `RepresentationModel` and add the `help` relation directly:

```java
import org.springframework.hateoas.RepresentationModel;

class ApiErrorModel extends RepresentationModel<ApiErrorModel> {

    private final String code;
    private final String message;

    ApiErrorModel(String code, String message) {
        this.code = code;
        this.message = message;
    }

    public String getCode() {
        return code;
    }

    public String getMessage() {
        return message;
    }
}
```

The controller can attach the link:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class InventoryController {

    @GetMapping(
        value = "/inventory/check",
        produces = MediaTypes.HAL_JSON_VALUE)
    ResponseEntity<ApiErrorModel> checkInventory() {

        ApiErrorModel error = new ApiErrorModel(
            "INVENTORY_UNAVAILABLE",
            "The product is currently out of stock.");

        error.add(Link.of(
            "https://support.example.com/inventory/unavailable",
            IanaLinkRelations.HELP));

        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(error);
    }
}
```

If the application returns this model as HAL, the response looks like:

```json
{
  "code": "INVENTORY_UNAVAILABLE",
  "message": "The product is currently out of stock.",
  "_links": {
    "help": {
      "href": "https://support.example.com/inventory/unavailable"
    }
  }
}
```

This is a custom application error representation. Its content type must be HAL, such as `application/hal+json`, so clients know how to interpret the `_links` structure.

Do not attach `_links` to a Problem Details body and still claim the response conforms to plain `application/problem+json`, unless that extension is explicitly defined in the problem type contract. If you want to keep standard Problem Details, prefer the HTTP `Link` header for the `help` relation.

## VndErrors and REL_HELP in Legacy APIs

Older versions of Spring HATEOAS included `VndErrors` and `VndErrors.VndError` for the `application/vnd.error+json` media type. That type extended `RepresentationModel`, making it possible to attach a `help` link relation to error items.

Legacy examples often looked like:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.mediatype.vnderrors.VndErrors;

new VndErrors(
    "PAYMENT-42",
    "Insufficient balance",
    Link.of(
        "https://support.example.com/payments/out-of-credit",
        IanaLinkRelations.HELP)
);
```

However, `VndErrors` and `VndErrors.VndError` have been deprecated since Spring HATEOAS 1.1. The API documentation recommends using `Problem` for more neutral error representations. The `VndErrors.REL_HELP` constant is also deprecated; replace it with `IanaLinkRelations.HELP`.

When maintaining legacy APIs, you can continue supporting `application/vnd.error+json` during your committed compatibility window. For new APIs, prefer Problem Details and advertise support links via the HTTP `Link` header or via a HAL error representation with its own explicit contract.

## Designing URIs for Support Pages

A good `help` link should be stable and tailored to the error type:

- Use HTTPS and stable URIs.
- Point to documentation organized by problem type or business error group.
- Explain how to resolve the error, preconditions to check, and next steps.
- Avoid URLs containing tokens, session IDs, emails, account numbers, or sensitive data.
- If documentation is multilingual, use content negotiation or locale-based URIs.
- If users need to contact support, the target page should explain how to open a ticket and what information to provide.

Do not embed personal error details directly into a support URI. A shared `help` URI can be reused across many error occurrences; individual correlation codes belong in `instance` or a safe reference code.

### Help Links and Support Tickets

The `help` relation normally points to documentation or a help center page. If the system needs to create a new support request, that is a separate operation:

- A `help` link leads to guidance or a help portal.
- A `create-form` link can lead to a form for creating a support request if the API provides a form with those semantics.
- A ticket-creation action can be described via an affordance in media types that support affordances.

Do not use `help` as an implicit way to submit a ticket or trigger a state-changing operation.

## How Clients Use help Links

With HTTP Problem Details, the client reads the `Link` response header and searches for the link with the `help` relation. The client does not need to parse the `detail` body to construct a URL:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Link: <https://support.example.com/payments/out-of-credit>; rel="help"
```

Client processing flow:

1. Read the HTTP status and content type.
2. If the body is Problem Details, read `type`, `title`, `detail`, and `instance`.
3. Parse the HTTP `Link` headers.
4. Look for the `help` relation.
5. Display or record the help URI per client policy.

Clients should continue functioning gracefully if no `help` link is present. Not every error has dedicated documentation, and some responses may be generated by proxies or gateways unaware of the application's support URIs.

With HAL responses, clients locate the `help` relation inside `_links` using the link-discovery mechanism appropriate for that media type.

## Testing help Links

For Problem Details responses, tests should verify both the body and the HTTP `Link` header:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class PaymentErrorHelpLinkTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void publishesHelpLinkForOutOfCreditProblem() throws Exception {
        mockMvc.perform(post("/payments")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaTypes.HTTP_PROBLEM_DETAILS_JSON)
                .content("""
                    {
                      "accountId": "account-42",
                      "amount": 500
                    }
                    """))
            .andExpect(status().isForbidden())
            .andExpect(content().contentTypeCompatibleWith(
                MediaTypes.HTTP_PROBLEM_DETAILS_JSON))
            .andExpect(jsonPath("$.type")
                .value("https://api.example.com/problems/out-of-credit"))
            .andExpect(header().string(
                "Link",
                containsString(
                    "<https://support.example.com/payments/out-of-credit>")))
            .andExpect(header().string(
                "Link",
                containsString("rel=\"help\"")));
    }
}
```

This is an integration test template. The endpoint, request body, and account fixture data should be adapted to your application. If there are multiple `Link` headers, inspect all header values rather than assuming only one value exists.

For HAL error representations, verify the relation in the body:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/inventory/check")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isConflict())
    .andExpect(jsonPath("$._links.help.href")
        .value("https://support.example.com/inventory/unavailable"));
```

You should also test that:

- Error responses return the exact HTTP status matching the business scenario.
- `Content-Type` is `application/problem+json` when returning Problem Details.
- The `help` relation has an absolute URI using HTTPS.
- The support link points to documentation matching the problem type.
- Responses contain no stack traces, SQL statements, secrets, or personal data.
- Clients still handle errors cleanly when no `help` link is present.
- HAL and Problem Details responses do not mix structures or media types.

## CORS and the HTTP Link Header

If a client runs in a browser and calls a cross-origin API, JavaScript cannot read the `Link` header unless the server exposes it via CORS.

Example Spring MVC configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class ApiCorsConfiguration implements WebMvcConfigurer {

    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins("https://app.example.com")
            .allowedMethods("GET", "POST", "PUT", "PATCH", "DELETE")
            .exposedHeaders("Link");
    }
}
```

`exposedHeaders("Link")` allows browser clients to read the `Link` header once the CORS policy allows the request. If your application configures CORS through Spring Security or an API gateway, expose the header in the layer that actually manages CORS; do not duplicate declarations.

## Security of Error Responses and help Links

Error responses are public-facing data sent to clients, so their content must be controlled:

- Do not send stack traces, internal class names, filesystem paths, or SQL queries.
- Do not put tokens, session IDs, secrets, or credentials into URIs.
- Do not put personal data into `detail`, `instance`, or the query string of a `help` link.
- Do not let a `help` URI act as an endpoint that bypasses authorization.
- Do not disclose information about resources the caller is not permitted to know about.
- Use occurrence codes that can be looked up in internal logs without embedding sensitive data.

If a support page allows creating tickets or viewing account details, that endpoint must still enforce authentication and authorization independently. Knowing a `help` URI must never grant access to sensitive content.

## Common Pitfalls

| Mistake | Consequence | Resolution |
|---|---|---|
| Embedding links in the `detail` string | Clients must parse prose text and depend on language | Use the `help` relation in an HTTP `Link` header or HAL |
| Using the `self` relation for a help page | Clients mistake the support URI for the error resource itself | Use `IanaLinkRelations.HELP` |
| Confusing `type` with a `help` link | Blurs the distinction between problem type identity and context-sensitive help | Keep `type` stable and add a separate `help` link when needed |
| Trying to call `add(Link)` on `Problem` | `Problem` is not a `RepresentationModel` | Use the HTTP `Link` header or a dedicated HAL error model |
| Using `VndErrors` for new APIs | Depends on a deprecated API | Use Problem Details and the `help` relation |
| Using `VndErrors.REL_HELP` | Uses a deprecated constant | Use `IanaLinkRelations.HELP` |
| Returning a Problem Details body with arbitrary `_links` | Standard Problem Details clients may not understand the custom structure | Use the HTTP `Link` header or define an explicit extension member |
| Returning HAL without declaring the HAL media type | Clients do not know how to parse `_links` | Use content negotiation and `application/hal+json` |
| Using one unrelated `help` URI for all errors | Users cannot find relevant guidance | Map each problem type to its specific support page |
| Putting sensitive data into a `help` URI | Data can leak into logs, browser history, or referrers | Use generic documentation URIs and safe occurrence identifiers |
| Forgetting to expose the `Link` header via CORS | Browser JavaScript cannot read the `help` link | Add `Link` to `Access-Control-Expose-Headers` |

## Key Takeaways

Support links help clients discover documentation or help resources appropriate to an error's context. Spring HATEOAS provides the standard relation `IanaLinkRelations.HELP`. With Problem Details, `Problem` is an error-description data type rather than a `RepresentationModel`, so advertise support links using the HTTP `Link` header per RFC 8288. If using a HAL-based error representation, you can add the `help` link directly to the `RepresentationModel` and return the proper HAL media type. Distinguish the `help` URI from `type` and `instance`, test both the body and headers, and never let error responses leak internal details.

## References

- [Spring HATEOAS – HTTP Problem Details](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.problem)
- [Spring HATEOAS – Problem API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/problem/Problem.html)
- [Spring HATEOAS – IanaLinkRelations API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [Spring HATEOAS – VndErrors API and deprecation notice](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/vnderrors/VndErrors.html)
- [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [Spring Framework – Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html)
