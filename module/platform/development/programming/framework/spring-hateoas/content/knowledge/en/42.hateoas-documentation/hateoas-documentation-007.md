# Error Documentation

A REST API must document both success responses and error responses. With APIs using Spring HATEOAS, clients typically discover resources and actions via links; when a request fails, clients still need a stable contract to understand the error, display appropriate messages, and decide the next step.

A good error contract separates **HTTP status**, **error type**, **specific occurrence details**, and **remediation guidance**. RFC 9457 defines Problem Details for HTTP APIs with the `application/problem+json` media type. Spring Framework provides ProblemDetail, ErrorResponse, and ResponseEntityExceptionHandler to build responses in this format.

In a hypermedia API, the type property of Problem Details is a URI identifying the error type and can point to documentation describing the error. A help link can be added via the HTTP Link header if clients need to navigate to guidance. Error responses must still maintain accurate HTTP statuses and never expose internal details.

## Why does an API need error documentation?

If the server only returns a string such as Something went wrong, clients cannot distinguish authentication errors, invalid data, conflicting states, or transient outages. Clients might retry a request that cannot succeed, or skip retrying a recoverable transient error.

Error documentation helps:

- Clients classify errors using stable codes and error types.
- Users receive meaningful messages.
- Clients know when to re-authenticate, fix data, or reload the resource.
- Support systems look up documentation from a stable URI.
- API teams keep error representations consistent across controllers.
- Tests and monitoring group errors by type instead of parsing message strings.

Do not create a separate error type for every phrasing variation or every record. Create error types based on business semantics that clients can handle differently.

## Problem Details per RFC 9457

RFC 9457 supersedes RFC 7807 and standardizes a JSON object describing HTTP errors. The standard members include:

| Member | Meaning |
| --- | --- |
| type | URI identifying the error type; defaults to about:blank if absent |
| title | Short, stable summary for the error type |
| status | HTTP status of this error occurrence; informational only, the HTTP response status is authoritative |
| detail | Specific explanation for this occurrence, aimed at clients/users |
| instance | URI reference identifying the specific error occurrence |

Example:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "The requested order does not exist or is unavailable.",
  "instance": "/orders/8d8c5c7b-2a5e-4f7e-a8e2-0c1d2e3f4a5b",
  "code": "ORDER_NOT_FOUND",
  "traceId": "01J8Q2D9G4M7K3"
}
~~~

code and traceId are API-defined extension members. RFC 9457 allows extending the object with additional members. Clients should rely on the stable type or code for handling; do not parse detail because its wording may change or be localized.

status in the body does not replace the HTTP status line. If the body says 404 while the actual response is 200, clients and intermediaries will process it as 200; the server must ensure the two values match.

## Choosing stable type URIs

Each error type has an identifying URI. This URI should be accessible and point to a documentation page explaining the error:

| Type URI | Code | HTTP status | Meaning |
| --- | --- | --- | --- |
| /problems/order-not-found | ORDER_NOT_FOUND | 404 | Order not found or resource unavailable |
| /problems/order-state-conflict | ORDER_STATE_CONFLICT | 409 | Current state does not allow the operation |
| /problems/validation-error | VALIDATION_FAILED | 400 or 422 per contract | One or more fields are invalid |
| /problems/insufficient-scope | INSUFFICIENT_SCOPE | 403 | Principal is authenticated but lacks permission |
| /problems/rate-limit-exceeded | RATE_LIMIT_EXCEEDED | 429 | Client exceeded request rate limit |

In actual responses, use absolute URIs:

~~~json
{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Operation cannot be performed in current state",
  "status": 409,
  "detail": "The order has already been shipped and cannot be cancelled.",
  "code": "ORDER_STATE_CONFLICT"
}
~~~

Keep type stable across deployments. If guidance content is updated, the URI can still point to the updated documentation. Only create a new type when error semantics change to the extent that clients must handle it differently. Do not embed record IDs, timestamps, or specific messages inside type.

about:blank is appropriate when the server only wants the default semantics of the HTTP status without defining a custom error type. When the API needs specific guidance, assign a dedicated type URI.

## Separating error type from error occurrence

type and title describe the general error type. detail and instance describe the specific occurrence.

- type: a stable URI, e.g., https://api.example.com/problems/order-state-conflict.
- title: general title, e.g., Operation cannot be performed in current state.
- detail: safe explanation for the specific request, e.g., the order has already been shipped.
- instance: occurrence identifier, which may be the request URI or a dedicated occurrence URI.
- traceId: correlation identifier for log lookup, defined by the system.

Do not include stack traces, SQL statements, table names, file paths, internal hostnames, access tokens, or credentials in detail. If investigation is needed, return a traceId so operations teams can look up logs in a controlled way.

Do not use instance as a place to store stack traces or messages. It is an occurrence identifier, not an error description field.

## Classifying HTTP statuses and client handling

Statuses must reflect the nature of the error at the HTTP layer. A convention table helps align server and clients:

| Status | Common scenarios | Client-side handling |
| --- | --- | --- |
| 400 Bad Request | Malformed JSON, invalid parameters, or invalid request structure | Fix the request per documentation |
| 401 Unauthorized | Missing, expired, or invalid token | Re-authenticate; inspect WWW-Authenticate |
| 403 Forbidden | Authenticated but lacks permission or scope | Do not retry with same credentials; request appropriate permissions |
| 404 Not Found | Resource does not exist or is hidden by policy | Check URI or return to collection |
| 409 Conflict | Resource state conflicts with the action | Reload resource and discover current links |
| 412 Precondition Failed | Conditions such as If-Match are no longer true | Fetch latest representation and decide again |
| 422 Unprocessable Content | Syntactically valid content that violates business rules | Display field errors or prompt to fix data |
| 429 Too Many Requests | Rate limit exceeded | Wait per Retry-After if provided |
| 500 Internal Server Error | Unexpected server error | Do not loop indefinitely; bounded retry if operation is safe |
| 503 Service Unavailable | Server or dependency temporarily unavailable | Respect Retry-After, retry with backoff if appropriate |

401 and 403 are not synonymous: 401 is an authentication issue, while 403 means the principal is authenticated but not permitted to perform the operation. 409 typically describes a business state conflict; 412 describes an HTTP precondition sent by the client that is no longer satisfied.

Choose 400 or 422 for validation according to the API contract and stay consistent. 400 is generally used for invalid requests broadly; 422 fits when the server understands the syntax and content but cannot process it due to semantic or business rule violations.

## Spring ProblemDetail

Spring Framework provides ProblemDetail in the org.springframework.http package. Jackson integrated with Spring can serialize standard members and extension properties to JSON.

Example creating Problem Details for a missing order:

~~~java
import java.net.URI;

import jakarta.servlet.http.HttpServletRequest;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiProblemHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> handleOrderNotFound(
            OrderNotFoundException exception,
            HttpServletRequest request) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.NOT_FOUND,
            "The requested order does not exist or is unavailable."
        );

        problem.setType(URI.create(
            "https://api.example.com/problems/order-not-found"));
        problem.setTitle("Order not found");
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("code", "ORDER_NOT_FOUND");

        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .header(
                HttpHeaders.LINK,
                "<https://api.example.com/problems/order-not-found>; rel=\"help\""
            )
            .body(problem);
    }
}
~~~

ProblemDetail holds standard members; setProperty adds extensions such as code. The example also adds an HTTP Link header with relation help, pointing to the error type documentation. Clients can use type as a machine-readable identifier and the Link header to discover the guidance page.

An HTTP Link header is a link per Web Linking; an application/problem+json response does not automatically become HAL. If an API chooses to place _links inside the Problem Details body, that is a custom extension and must be clearly documented. Do not assume every HAL client can treat it as a HAL document.

## Mapping business exceptions

Business exceptions should be translated into error types with stable semantics. Example of a state conflict:

~~~java
@ExceptionHandler(OrderStateConflictException.class)
ResponseEntity<ProblemDetail> handleOrderStateConflict(
        OrderStateConflictException exception,
        HttpServletRequest request) {

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.CONFLICT,
        "The order has changed and cannot perform this operation."
    );

    problem.setType(URI.create(
        "https://api.example.com/problems/order-state-conflict"));
    problem.setTitle("Order state conflict");
    problem.setInstance(URI.create(request.getRequestURI()));
    problem.setProperty("code", "ORDER_STATE_CONFLICT");

    return ResponseEntity.status(HttpStatus.CONFLICT)
        .contentType(MediaType.APPLICATION_PROBLEM_JSON)
        .body(problem);
}
~~~

detail should say enough for the client to understand the next step without exposing internal details. If the API wants the client to reload the order, describe that action in the error documentation page or provide the current resource URI as a defined extension. Do not emit a generic retry link if repeating the request is guaranteed to fail.

For exceptions that can occur across multiple controllers, keep mappings in a shared @RestControllerAdvice rather than duplicating logic in every endpoint.

## Handling validation errors

Validation errors often need to indicate which fields are invalid. RFC 9457 permits extension members; an API can define errors as a list of violations:

~~~json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Invalid data",
  "status": 400,
  "detail": "One or more fields need to be reviewed.",
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "quantity",
      "code": "Min"
    },
    {
      "field": "shippingAddress.postalCode",
      "code": "Pattern"
    }
  ]
}
~~~

Keep errors as an extension with a stable schema. field identifies the field path in the request; code is a machine-readable validation code. If localized messages are needed, you can add a message field, but clients should not branch logic on that wording.

Example customizing ResponseEntityExceptionHandler in Spring MVC:

~~~java
import java.net.URI;
import java.util.List;
import java.util.Map;
import java.util.Objects;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;
import org.springframework.web.bind.annotation.ControllerAdvice;

@ControllerAdvice
class ValidationProblemHandler extends ResponseEntityExceptionHandler {

    @Override
    protected ResponseEntity<Object> handleMethodArgumentNotValid(
            MethodArgumentNotValidException exception,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        List<Map<String, String>> errors =
            exception.getBindingResult().getFieldErrors().stream()
                .map(error -> Map.of(
                    "field", error.getField(),
                    "code", Objects.requireNonNullElse(
                        error.getCode(), "invalid")
                ))
                .toList();

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            status,
            "One or more fields need to be reviewed."
        );
        problem.setType(URI.create(
            "https://api.example.com/problems/validation-error"));
        problem.setTitle("Invalid data");
        problem.setProperty("code", "VALIDATION_FAILED");
        problem.setProperty("errors", errors);

        headers.setContentType(MediaType.APPLICATION_PROBLEM_JSON);
        return handleExceptionInternal(
            exception, problem, headers, status, request);
    }
}
~~~

The snippet illustrates handling MethodArgumentNotValidException from Bean Validation on a request body. Other validation types such as method parameter constraints or binding errors may raise different exceptions; clearly define the scope and override/handle accordingly if the API wants a unified schema.

ResponseEntityExceptionHandler already handles many standard Spring MVC exceptions. Overriding the appropriate method preserves the framework's header and status handling while customizing the body.

## Enabling Problem Details in Spring Boot

With Spring Boot MVC, automatic Problem Details support for certain framework errors can be enabled via configuration:

~~~yaml
spring:
  mvc:
    problemdetails:
      enabled: true
~~~

This feature ensures MVC exceptions are handled in the Problem Details format. Custom business exceptions still need appropriate mappings to provide type, code, detail, and extensions per the API contract. If a custom @ControllerAdvice is already present, check handler precedence and avoid two handlers competing for the same exception.

If the application builds error responses manually, always return the proper Content-Type: application/problem+json and the corresponding HTTP status. Do not serialize ProblemDetail as application/hal+json simply because normal endpoints return HAL.

## ErrorResponse and ErrorResponseException

Spring Framework includes ErrorResponse to represent HTTP errors along with ProblemDetail and HTTP headers. Many framework exceptions implement this interface. ResponseEntityExceptionHandler uses that mechanism to convert framework errors into responses.

For business exceptions, ErrorResponseException is an option when you want the exception to carry status, headers, and ProblemDetail:

~~~java
import java.net.URI;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.ErrorResponseException;

class OrderNotFoundException extends ErrorResponseException {

    OrderNotFoundException() {
        super(
            HttpStatus.NOT_FOUND,
            createProblem(),
            null
        );
    }

    private static ProblemDetail createProblem() {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.NOT_FOUND,
            "The requested order does not exist or is unavailable."
        );
        problem.setType(URI.create(
            "https://api.example.com/problems/order-not-found"));
        problem.setTitle("Order not found");
        problem.setProperty("code", "ORDER_NOT_FOUND");
        return problem;
    }
}
~~~

When using ErrorResponseException, Spring MVC can handle it via ErrorResponse infrastructure. If you need to add request-specific instance, trace ID, or Link headers, you can customize the handler or use a dedicated @ExceptionHandler as in the earlier example. Pick one consistent mapping mechanism so you do not accidentally serialize the same error under two different schemas.

The two OrderNotFoundException examples above illustrate two alternative choices. If the exception extends ErrorResponseException, do not keep a separate handler for the same exception unless you intentionally want to override how the framework builds the response.

## Discoverable error documentation via hypermedia

In an error response, type is the standard starting point for clients to locate documentation. Example:

~~~json
{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "The order has already been shipped and cannot be cancelled.",
  "code": "ORDER_STATE_CONFLICT"
}
~~~

Documentation at the type URI should describe:

- Meaning and scope of the error.
- Conditions under which the error typically occurs.
- Returned HTTP status and code.
- Extension members and their data types.
- What the client should do next.
- Whether to retry or reload the resource.
- Complete response examples.

If you want to provide a help link directly in the response, the HTTP Link header can use the help relation:

~~~http
Link: <https://api.example.com/problems/order-state-conflict>; rel="help"
~~~

type and the help relation may point to the same page. type belongs to the Problem Details body and identifies the error type; help is an optional HTTP link helping clients discover documentation. Clients should not depend on help if the contract designates type as the canonical documentation source.

Do not advertise a link for a denied action as if it were guaranteed to be available. For example, a 403 response should not include an approve link if the current principal lacks approval permission. If the client needs to know valid actions, fetch the resource representation after authenticating or obtaining proper permissions.

## Content template for individual error documentation pages

A documentation page for a type URI should have an easy-to-scan structure:

| Section | Content |
| --- | --- |
| Error name | Short, stable title |
| Type URI | Official identifying URI |
| HTTP status | Returned status |
| Code | Machine-readable code, e.g., ORDER_STATE_CONFLICT |
| Conditions | When the server produces the error |
| Common causes | State, permissions, or data causing the request to fail |
| How to handle | Fix request, reload resource, log in, or contact support |
| Retry | Whether retry is safe, how long to wait, and what condition must change |
| Extensions | Schema of additional fields in Problem Details |
| Examples | Illustrative request and response |

The type URI documentation page should be kept stable and accessible independently of API login sessions if the content is non-sensitive. Do not require clients to call business APIs to read error documentation.

## Describing error responses in OpenAPI

OpenAPI should declare possible error responses, the application/problem+json media type, schemas, and examples. You can define a shared schema:

~~~yaml
components:
  schemas:
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
          format: int32
        detail:
          type: string
        instance:
          type: string
          format: uri-reference
        code:
          type: string
        traceId:
          type: string
        errors:
          type: array
          items:
            type: object
            properties:
              field:
                type: string
              code:
                type: string
~~~

Declaring responses for an order cancellation endpoint:

~~~yaml
paths:
  /orders/{id}/cancellation:
    post:
      responses:
        "204":
          description: Order has been cancelled
        "401":
          description: Unauthenticated or invalid token
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "403":
          description: Principal does not have permission to cancel order
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "404":
          description: Order not found
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "409":
          description: Order status does not allow cancellation
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
~~~

Schemas can declare additional extensions for validation or rate limiting. Do not mark every member as required if the API does not guarantee always providing them; standard Problem Details members may be omitted per the RFC. For each response, provide concrete type, title, status, and code examples so clients understand the error kind.

## Retry and recovery guidance

Error documentation should clearly state whether clients should retry or modify the request:

| Error | Should retry immediately? | Appropriate action |
| --- | --- | --- |
| 400 / 422 | No | Fix data or request structure |
| 401 | No with old token | Refresh credentials or re-authenticate |
| 403 | No with same permissions | Request permissions; do not repeat futile requests |
| 404 | Usually no | Verify URI or return to collection |
| 409 | No before refreshing state | GET resource, read current links, then decide |
| 412 | No with old validator | Fetch new representation and send new precondition |
| 429 | Possible after waiting | Respect Retry-After and cap retries |
| 500 / 503 | Conditionally possible | Backoff, jitter, retry cap, and only retry safe operations |

Do not blindly retry state-changing POST requests. If the API supports Idempotency-Key, documentation must explain key scope, retention window, and how the server handles duplicate requests. Retries must consider method idempotency, business state, and the possibility that the prior request already succeeded even if the response was lost.

For 409 in a HATEOAS API, clients should typically reload the resource and discover the links advertised under the new state. Stale cached links do not guarantee an action remains available.

## Security when returning errors

Error responses are a surface that can leak data. Apply these rules:

- Do not return stack traces or exception class names to clients.
- Do not include SQL, database schemas, internal paths, or private hostnames in detail.
- Do not echo secrets, tokens, cookies, or sensitive request content.
- Do not disclose whether a resource exists if policy requires hiding it; use 404 consistently.
- Do not include another user's data in validation errors.
- Use random trace IDs or correlation IDs containing no personal information.
- Record technical details in controlled logs, linked to the trace ID with appropriate retention.

Messages should be useful enough for clients to act on without giving extra information to unauthorized callers. For authentication errors, retain the required WWW-Authenticate header per the security scheme.

## Testing the Problem Details contract

MockMvc can verify status, media type, and key members:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import(ApiProblemHandler.class)
class OrderProblemTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsDocumentedProblemWhenOrderDoesNotExist()
            throws Exception {

        mockMvc.perform(get("/orders/{id}", UNKNOWN_ORDER_ID)
                .accept(MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(status().isNotFound())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(jsonPath("$.type").value(
                "https://api.example.com/problems/order-not-found"))
            .andExpect(jsonPath("$.title").value(
                "Order not found"))
            .andExpect(jsonPath("$.status").value(404))
            .andExpect(jsonPath("$.code").value("ORDER_NOT_FOUND"));
    }
}
~~~

The test must configure mocks for OrderController's dependencies and use an ID that does not exist per test data. UNKNOWN_ORDER_ID is a test suite constant. If the handler adds Link: ...; rel="help", you can additionally assert header().string(HttpHeaders.LINK, containsString("rel=\"help\"")).

Testing validation:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import org.springframework.http.MediaType;

mockMvc.perform(post("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_PROBLEM_JSON)
        .content("""
            {
              "quantity": 0
            }
            """))
    .andExpect(status().isBadRequest())
    .andExpect(jsonPath("$.type").value(
        "https://api.example.com/problems/validation-error"))
    .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
    .andExpect(jsonPath("$.errors[0].field").value("quantity"));
~~~

Beyond the body, verify:

- The HTTP status line matches the status member.
- Content-Type is application/problem+json.
- type and code remain stable across runs.
- 401 preserves WWW-Authenticate when required.
- 429/503 preserve Retry-After if advertised by the server.
- 500 does not leak stack traces or internal details.
- Clients send Accept for application/problem+json or the server clearly documents how it behaves when Accept only lists success media types.

## Common mistakes when documenting errors

- Returning only free-form messages: clients cannot classify errors reliably.
- Using one type for multiple semantics: clients do not know whether to fix data or reload the resource.
- Putting internal details into detail: can expose system structure.
- Mismatched HTTP status and body status: clients, proxies, and logs may interpret them differently.
- Using detail as an error code: wording changes or localization will break client logic.
- Confusing 401 with 403: causes clients to refresh tokens or request permissions incorrectly.
- Treating application/problem+json as HAL: the two media types have different contracts.
- Adding arbitrary _links without documenting them: clients do not know what semantics that extension carries.
- Not documenting retry semantics: clients retry infinitely or miss recoverable transient errors.
- Creating unstable type URIs: clients store logic tied to URIs that change every release.
- Omitting errors in OpenAPI: integrators only know success responses.
- Assuming stale links remain valid: endpoints must still verify permissions and state upon receiving requests.

## Checklist for error documentation

| Item | Question to confirm |
| --- | --- |
| HTTP status | Does the status accurately reflect the HTTP error? |
| Media type | Does the response use application/problem+json? |
| Type URI | Is the type stable and backed by a documentation page? |
| Title/detail | Is title stable; is detail safe and helpful? |
| Extensions | Do code, errors, and traceId have published schemas? |
| HATEOAS | Is there a type URI or help link to discover documentation? |
| Retry | Do clients know when to retry, how long to wait, or to reload the resource? |
| Security | Does the response avoid leaking stack traces and sensitive data? |
| OpenAPI | Has each endpoint declared all possible error responses? |
| Tests | Have status, media type, type, code, and extensions been tested? |

Error documentation is part of the REST API contract. Use RFC 9457 Problem Details to represent errors consistently, use type URIs as stable identifiers and documentation destinations, and use code along with extension members to provide machine-readable data. In Spring, ProblemDetail, @RestControllerAdvice, and ResponseEntityExceptionHandler help implement this contract. With Spring HATEOAS, help clients discover error guidance via type URIs or help links, while always keeping HTTP statuses accurate, protecting internal information, and re-checking permissions and state at endpoints.

## References

- [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [Spring Framework – Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html)
- [Spring Framework API – ProblemDetail](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ProblemDetail.html)
- [Spring Framework API – ResponseEntityExceptionHandler](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/servlet/mvc/method/annotation/ResponseEntityExceptionHandler.html)
- [Spring Boot – Error Handling](https://docs.spring.io/spring-boot/reference/web/servlet.html)
