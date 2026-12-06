# application/problem+json and Error Representation Negotiation

## 1. Why Does a REST API Need a Unified Error Representation?

An order-management API may reject a request due to invalid JSON, missing permissions, a nonexistent order, a state conflict, or temporary system overload. HTTP status codes help clients recognize the **outcome category**, but are often insufficient to identify the **specific error type, how to fix it, and how to trace it**. Two endpoints returning the same **400 Bad Request** can represent very different causes.

If each development team invents its own error body, clients encounter inconsistent shapes:

~~~json
{"error": "Invalid input"}
~~~

~~~json
{"success": false, "code": 1008, "message": "Invalid email"}
~~~

~~~json
{"errors": [{"field": "email", "msg": "required"}]}
~~~

To handle all of them, teams have to maintain different parsers and mappings. As API versions evolve or gateways are added, inconsistency becomes even harder to control.

**Problem Details for HTTP APIs (RFC 9457)** provides a standardized model for representing errors. Its JSON media type is **application/problem+json**. Within the **INTEGRATION_API_REST** module, this lesson connects **resources, URIs, HTTP methods, and status codes** with data contracts, authentication/authorization, idempotency, OpenAPI, and API testing in Java/Spring.

After this lesson, you can:

1. Design responses following **RFC 9457**, understanding each standard field and extension field.
2. Distinguish **HTTP status**, **Content-Type**, and **Accept** when clients and servers negotiate error representations.
3. Decide how to return **application/problem+json**, **406 Not Acceptable**, **415 Unsupported Media Type**, and other business errors.
4. Design **stable problem types**, structured validation errors, and internal codes for clients.
5. Apply the model with **Spring Framework 6 / Spring Boot 3**, OpenAPI documentation, and contract testing.
6. Avoid sensitive data leaks, caching bugs, missing HTTP headers, and proxy misbehavior.

## 2. How Does RFC 9457 Define Problem Details?

**Problem Details** is a model for describing a problem in an HTTP response. RFC 9457 replaces RFC 7807 and standardizes two media types:

- **application/problem+json**: JSON representation.
- **application/problem+xml**: XML representation per the specification.

In REST APIs using JSON, **application/problem+json** is usually the convenient choice. This is a media type **distinct from application/json**; the **+json** suffix indicates JSON syntax, but does not imply every negotiation mechanism treats the two media types as identical.

Example response when a shipped order cannot be cancelled:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-18ab7

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Order Cannot Be Cancelled",
  "status": 409,
  "detail": "The order has already been handed over to the carrier.",
  "instance": "/problems/occurrences/req-18ab7",
  "code": "ORDER_NOT_CANCELLABLE",
  "orderStatus": "SHIPPED"
}
~~~

In the example, **409** is the actual HTTP status; the body uses the standard fields **type, title, status, detail, instance** and two extension fields **code, orderStatus**. The domain, request ID, and order data are illustrative.

### The five standard fields

| Field | Meaning | Usage principle |
|---|---|---|
| **type** | URI reference identifying the **problem type** | Stable across occurrences of the same error; may link to docs |
| **title** | Short, human-readable title of the problem type | Generally stable per type, may be localized |
| **status** | Numeric HTTP status code in the body | Informational only; the **HTTP status line is authoritative** |
| **detail** | Specific explanation for **this error occurrence** | For human readers; do not use as a business logic key |
| **instance** | URI reference identifying the **problem occurrence** | Useful for support contact or tracing, avoid leaking secrets |

**Exact specification note:** The fields above are **not all required** for every Problem Details object. When **type** is omitted, its semantic default is **about:blank**. An organization can still specify in its **own contract** that every JSON error must include type, title, and status so clients are predictable; that is an API convention, not a universal mandate of RFC 9457.

### Status in the body is supplemental

If the server returns **HTTP/1.1 409 Conflict** yet the body contains **"status": 400**, the two signals contradict. Clients should rely on the **actual HTTP status** to classify the error; the server must fix the mismatch so both values agree. The RFC allows the status field because content is sometimes stored or passed through systems detached from the status line, but it **does not replace** the HTTP response status code.

### type and instance differ in identification scope

~~~text
type     = https://api.example.test/problems/order-not-cancellable
           └── Same error type, appearing across many requests

instance = /problems/occurrences/req-18ab7
           └── One specific occurrence, usable for tracing
~~~

Do not generate a **new type per request**, as clients will be unable to classify errors reliably. To mark individual incidents, use **instance**, **requestId**, or **traceId** depending on policy. A type URI does not have to be dereferenceable over HTTP, though a URL leading to explanatory docs and remediation steps is often helpful to integrators.

## 3. about:blank and Custom Problem Types

When generic HTTP semantics suffice, **about:blank** is the default problem type:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "detail": "The requested resource was not found."
}
~~~

With **about:blank**, title should normally match the HTTP status reason phrase (which may be localized). Do not set every business error to about:blank and force clients to distinguish them using **detail** text, since detail may change or be translated.

When clients need to behave differently, declare a **specific problem type**:

| Scenario | Suggested problem type | What can the client do? |
|---|---|---|
| Order cannot be cancelled in current state | **/problems/order-not-cancellable** | Update UI, do not infinitely retry cancellation |
| Coupon has expired | **/problems/coupon-expired** | Prompt user to select another code |
| Input validation failed | **/problems/validation-failed** | Display errors per corresponding field |
| API rate limit exceeded | **/problems/rate-limit-exceeded** | Slow down, check **Retry-After** |
| Resource version changed | **/problems/version-conflict** | Re-read ETag and consider updating |

The URIs in the table are **design conventions**; an API can choose different prefixes and names. What matters is that they are **stable, documented, and versioned when meanings change**. Do not reuse one type for errors clients must handle differently, nor create hundreds of types for differences that are purely cosmetic wording.

### What should documentation for a problem type include?

A helpful error type page may describe:

- **Business meaning**, triggering conditions, and typical HTTP status codes.
- **Extension members** and each field's schema/units.
- Allowed client actions: fix payload, re-authenticate, read resource, wait, or contact support.
- **Safe retryability** and idempotency requirements if the operation has side effects.
- Request/response examples, information-disclosure boundaries, and cross-version compatibility changes.

Clients should branch on **type** or a published **code** extension, never by searching for Vietnamese/English substrings inside detail.

## 4. Extension Members and Multi-Field Validation Errors

RFC 9457 allows adding **extension members** beyond the five standard fields. They can be strings, numbers, objects, or arrays structured appropriately for JSON. Document the names, values, and meanings of extension fields for each problem type.

Example of creating an account with two invalid fields:

~~~http
POST /api/customers HTTP/1.1
Host: api.example.test
Accept: application/problem+json
Content-Type: application/json

{"email":"not-an-email","age":-2}
~~~

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Validation Failed",
  "status": 422,
  "detail": "2 data fields do not meet business rules.",
  "instance": "/problems/occurrences/req-18ab8",
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "pointer": "#/email",
      "code": "EMAIL_FORMAT",
      "detail": "Email format is invalid."
    },
    {
      "pointer": "#/age",
      "code": "MIN_VALUE",
      "detail": "Age must be 0 or greater."
    }
  ]
}
~~~

**errors is an API-chosen extension, not a mandatory RFC 9457 field.** You may name it **invalidParams**, **violations**, or something else as long as the schema is agreed upon. In the example, **pointer** uses fragment-style JSON Pointer syntax indicating the location in the input document; define how arrays, nested fields, and non-JSON-body fields such as query/header parameters are handled.

### Why does a response with multiple errors still contain only one Problem Details?

Status **422** and problem type **validation-failed** describe the **overall problem of the request**, while the errors array explains each violation. This avoids wrapping dozens of separate Problem Details in one response and forcing the client to infer an overall status.

For syntactically invalid JSON, the server can return **400 Bad Request**, and may **not be able to determine a JSON Pointer** since the document failed to parse. For syntactically valid data violating business rules, **422** can be appropriate if that is the contract; some APIs use **400** for validation too. Pick one consistent policy and state it in OpenAPI.

### Designing stable extensions

- **code** can be a stable SDK identifier, e.g. **VALIDATION_FAILED**, independent of title/detail language.
- **errors** needs a fixed schema; never return an array of strings in one controller and objects in another.
- **requestId/traceId** should only be non-sensitive identifiers; never return session info or tokens.
- Never send sensitive input values inside errors if the user does not need to see them.
- If an extension changes meaning, evaluate backward compatibility or define a new problem type/version.

## 5. Do Not Turn Problem Details into a “Second Status Code”

HTTP status remains the **primary mechanism** for reporting request outcomes. Problem Details adds explanation; it must never be used to hide error states under **200 OK**:

~~~http
HTTP/1.1 200 OK
Content-Type: application/problem+json

{"status":409,"detail":"Order cannot be cancelled."}
~~~

This is an **anti-pattern**: the HTTP status signals success while the body signals failure. HTTP clients, caches, gateways, monitors, and retry policies may misbehave. If cancelling an order is rejected due to a state conflict, return **409 Conflict** with the appropriate body.

| HTTP status | Typical REST API scenario | Useful supplemental data |
|---|---|---|
| **400 Bad Request** | Malformed JSON, request-level invalid parameters | Error parameter location/count, stable code |
| **401 Unauthorized** | Missing valid credentials | **WWW-Authenticate** header when required by protocol |
| **403 Forbidden** | Caller identified but lacks permission | Safe notice without leaking sensitive policies |
| **404 Not Found** | Resource does not exist or server hides existence | Resource type code, requestId |
| **405 Method Not Allowed** | Resource does not support the HTTP method | Mandatory **Allow** header for origin servers |
| **406 Not Acceptable** | No acceptable representation per **Accept** and server does not fall back to default | Body may be omitted if client accepts no types |
| **409 Conflict** | Business state conflict | Current state, safe corrective actions |
| **412 Precondition Failed** | **If-Match/ETag** mismatch | Current ETag if policy permits |
| **415 Unsupported Media Type** | Request **Content-Type** not supported | Request media types supported by the API in docs |
| **422 Unprocessable Content** | Valid syntax, but data cannot be processed under rules | errors by field or business rule |
| **429 Too Many Requests** | Rate/quota policy exceeded | **Retry-After** when calculable, code/limitScope |
| **500 Internal Server Error** | Unexpected server failure | Tracing ID, avoid stack traces |
| **502 Bad Gateway** | Gateway received invalid response from upstream | Request ID, generic message |
| **503 Service Unavailable** | Service temporarily unavailable or overloaded | **Retry-After** if a reasonable estimate exists |

**The Problem Details body does not replace other required headers.** For example: **405** must include **Allow**; **401** under HTTP authentication needs an appropriate **WWW-Authenticate**; **429/503** can use **Retry-After**. Do not move the method list or wait duration solely into detail and omit the necessary headers.

### An error known only after the request entered the system

When a client sends a POST command to create a payment and the connection drops, the client cannot assume the request failed just because no response arrived. On retry, an **Idempotency-Key** and a status lookup mechanism per contract are needed. Problem Details only describes **responses the server actually emitted**; it does not solve every uncertain network outcome.

## 6. Content-Type and Accept: Two Different Questions

To understand error representation negotiation, clearly separate **request media type** from **response media type**.

| Header | Direction | Question |
|---|---|---|
| **Content-Type** in request | Client → server | “What format is the body I am sending?” |
| **Accept** in request | Client → server | “Which response formats do I accept?” |
| **Content-Type** in response | Server → client | “What format is the actual response body?” |
| **Accept-Language** in request | Client → server | “Which prose language do I prefer?” |
| **Content-Language** in response | Server → client | “Which language is the response content written in?” |

Example:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/problem+json, application/json;q=0.8
Accept-Language: vi

{"cartId":"cart-91"}
~~~

This request **sends application/json data** and **prefers receiving an application/problem+json response**, while also accepting application/json at lower priority. It **does not demand** that the response always be an error: on success, the server can return a success representation from the client's accepted set; on failure, it can return Problem Details per contract.

### Do not confuse +json with application/json

**application/problem+json** is a **distinct media type**. An **Accept: application/json** header does not automatically equate to **Accept: application/problem+json** merely because both contain JSON. Similarly, a request **Content-Type: application/json** does not compel the server to return errors as application/json.

If the system must serve legacy clients that only accept **application/json**, decide whether to support a separate **application/json error envelope** or update the client contract to accept **application/problem+json**. Avoid arbitrarily sending a Problem Details body labeled **Content-Type: application/json** and claiming full negotiation support.

## 7. Negotiating Error Representation via Accept

HTTP supports **proactive content negotiation** through the **Accept** header, which may include media ranges and **q** weights. If an API has multiple error representations, the server selects a format from the valid choices the client accepts.

Client example:

~~~http
GET /api/orders/not-found HTTP/1.1
Host: api.example.test
Accept: application/problem+json;q=1.0, text/plain;q=0.5

~~~

The server can pick **application/problem+json** because it has higher priority if both formats are supported. **q=0** indicates a media range is **not acceptable**, not merely low priority.

### Common Accept patterns

| Accept | Practical interpretation |
|---|---|
| **application/problem+json** | Client requests JSON Problem Details representation |
| **application/problem+json, application/json;q=0.8** | Allows both; prefers problem+json if supported |
| **application/json** | States only application/json; does not automatically include problem+json |
| `application/*` | Accepts application media subtypes, including problem+json |
| `*/*` | Accepts media types generally; server can choose default |
| **application/problem+json;q=0** | Rejects problem+json media type per that declaration |
| **application/xml** | Does not accept problem+json by default |
| **No Accept** | Client states no response format restriction; server can pick default representation |

**Syntax note:** In standard HTTP Accept, common media ranges are `type/subtype`, `type/*`, or `*/*`. Some frameworks support extensions like `application/*+json`, but do not assume that syntax is understood by every server. If an SDK wants Problem Details, the clearest way is declaring **application/problem+json** directly.

### Which format should take precedence?

A JSON API policy might be:

1. For errors, prefer **application/problem+json** if the client accepts it and the server can produce it.
2. If the client only accepts **application/json**, use an **application/json error format** when the API maintains a dedicated compatibility contract.
3. If the client accepts **text/plain** and the API deliberately supports it, return minimal text for certain errors.
4. If no format is acceptable and the server does not fall back to a default representation, return **406 Not Acceptable**.

This is an **illustrative policy**, not an HTTP mandate forcing every API to offer multiple error body types. An API supporting only JSON Problem Details is valid; clients must then send an appropriate Accept or matching wildcard.

### Do not force JSON when the client rejected it

Example:

~~~http
GET /api/orders/unknown HTTP/1.1
Host: api.example.test
Accept: application/xml

~~~

Suppose the server **only supports application/problem+json responses** and chooses not to override Accept constraints. When the resource does not exist, the server can return **406 Not Acceptable** because it offers no acceptable representation, and **no body** if no acceptable media type remains. Never forcibly return **Content-Type: application/problem+json** to a client that just declared it only accepts XML and claim negotiation succeeded.

If the server supports **application/problem+xml**, it can return **404 Not Found** with that media type and an XML Problem Details body. Precedence when **the underlying error is 404** while **Accept is incompatible** is a policy that must be tested consistently across framework and gateway; do not assume every stack picks the same status in this case.

## 8. 406 vs. 415: Response Selection Error vs. Request Reading Error

These two statuses are very easily swapped when building APIs.

### 415 Unsupported Media Type

The client sends a body format the endpoint does not handle:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: text/plain
Accept: application/problem+json

cart=123
~~~

If the endpoint only accepts JSON, the server can return:

~~~http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/unsupported-request-format",
  "title": "Unsupported Media Type",
  "status": 415,
  "detail": "This endpoint requires Content-Type: application/json.",
  "code": "UNSUPPORTED_MEDIA_TYPE"
}
~~~

**The reason is the request's Content-Type**, not Accept. In the example, the client accepted problem+json, so returning a Problem Details body is appropriate.

### 406 Not Acceptable

The client sends an **Accept** header matching none of the representations the server is willing to return. This is a **response format** problem, not an inability to read the request. For example, the client only accepts **application/xml**, whereas the API only outputs JSON and uses no default fallback.

### Minimal decision tree

~~~mermaid
flowchart TD
    A["Receive HTTP request"] --> B{"Request body media type valid?"}
    B -- "No" --> C["415 Unsupported Media Type"]
    B -- "Yes" --> D["Execute routing, validation, auth, and business logic"]
    D --> E{"Acceptable response media type found?"}
    E -- "Yes" --> F["Return appropriate status + matching Content-Type"]
    E -- "No" --> G["406 Not Acceptable or published default policy"]
    C --> H["If Accept allows, describe 415 with Problem Details"]
~~~

The diagram only illustrates **the two negotiation concepts**. In practice, a server might choose the response type **before running the controller**, a security filter might return 401/403 before checking Content-Type, and 406 handling may be decided by the framework. What matters is **never mixing request-body media type semantics with response Accept**.

## 9. Localizing title/detail and the Vary Header

Information used by clients for **programmatic decisions** must stay stable; information for **human readers** can be localized.

Suppose the client sends:

~~~http
GET /api/orders/unknown HTTP/1.1
Host: api.example.test
Accept: application/problem+json
Accept-Language: vi

~~~

The server can return:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Content-Language: vi
Vary: Accept, Accept-Language

{
  "type": "https://api.example.test/problems/order-not-found",
  "title": "Không tìm thấy đơn hàng",
  "status": 404,
  "detail": "Không có đơn hàng phù hợp với mã được yêu cầu.",
  "code": "ORDER_NOT_FOUND"
}
~~~

For the same type, a client sending **Accept-Language: en** can receive English title/detail; **type** and **code** remain stable. **Vary: Accept, Accept-Language** instructs caches that the representation varies based on those request headers, provided the server actually uses them to select content.

### Caching notes

Some error codes, such as **404** and **405**, are cacheable by HTTP caches under caching rules when conditions permit; **429** has its own rule forbidding HTTP caching in RFC 6585. For sensitive errors carrying account, document, permission, or personal data, **Cache-Control: no-store** is typically the safe choice.

Do not assume all errors share the same cacheability. Setting **Vary** does not replace cache and access controls, and **no-store** does not replace keeping sensitive data out of error bodies.

## 10. Security and Privacy in Error Messages

Error representations are part of the **attack surface**. An API can inadvertently disclose system information even when it fails to return business data.

| Information | Risk | Handling guidance |
|---|---|---|
| Stack traces, class names, server paths | Exposes tech stack and deployment layout | Record in internal logs, return generic message to client |
| SQL queries, table/column names, connection strings | Exposes data model or secrets | Keep out of detail/extensions |
| Access tokens, cookies, API keys | Credential theft | Mask in logs, never echo sensitive request headers |
| Other accounts' email/phone | Personal data breach | Return generic error or only data caller is permitted to see |
| Unauthorized resource info | Enables resource enumeration | May use **404** to avoid revealing existence, per policy |
| Unstable error codes/instances | Hard for clients and support to handle | Keep type/code stable; instance/requestId contain no secrets |

### Do not expose internal causes of 500 errors

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-a72e

{
  "type": "https://api.example.test/problems/internal-error",
  "title": "Internal Server Error",
  "status": 500,
  "detail": "The request could not be completed. Please try again later.",
  "instance": "/problems/occurrences/req-a72e",
  "code": "INTERNAL_ERROR"
}
~~~

Server logs should record **requestId/traceId**, exception, dependency, and stack trace under proper access controls. Clients send requestId to support to correlate the incident; they do not need stack traces. If the operation involves money or side effects, retry guidance must rely on **idempotency and status lookup**, not merely on the 500 code.

### CORS when JavaScript needs to read Problem Details

If the frontend resides on a different origin, error responses must also include appropriate **CORS** headers so JavaScript can read the status and body. Browsers hide response contents when CORS policies disallow them, leaving the frontend seeing only a network/CORS error. This does not mean the API failed to emit a response.

Never use CORS as an authorization mechanism. Actual requests must still be authenticated and authorized, even when preflight succeeds. If clients need to read non-safelisted response headers such as **Retry-After** or **X-Request-ID**, configure **Access-Control-Expose-Headers** as permitted.

## 11. Error-Handling Flow Diagram in an API

A sound pipeline separates **error detection** from **error representation**:

~~~mermaid
flowchart TD
    C["Client / SDK"] --> G["Gateway / WAF / Security"]
    G --> R["Routing + Content-Type parsing"]
    R --> V["Validation + AuthZ + Application"]
    V --> E["Exception / ErrorResponse / Domain outcome"]
    E --> M["Error mapping<br/>HTTP status + problem type + extensions"]
    M --> N["Content negotiation<br/>Accept, Accept-Language"]
    N --> J["Serializer<br/>problem+json / supported choice"]
    J --> C
    G -. "May emit 401/403/429/503 before controller" .-> M
    E -. "exception, trace ID, safe context" .-> L["Structured logs + metrics"]
    M -. "status, type, requestId" .-> L
~~~

Cases where a **gateway** returns 429/503 or a security filter returns 401/403 may **bypass the controller exception handler**. To achieve uniform Problem Details across the whole API, coordinate configuration across **gateway, security, framework, and application**.

### Exception-to-contract mapping table

| Error origin | Reference HTTP status | Problem type / extension |
|---|---|---|
| JSON parser cannot read payload | **400** | invalid-json |
| Syntactically valid data failing rules | **400** or **422** per contract | validation-failed, errors |
| Missing or invalid token | **401** | unauthenticated, matching WWW-Authenticate |
| Missing access permission | **403** or **404** per disclosure policy | forbidden / not-found |
| Resource does not exist | **404** | order-not-found |
| Action invalid for state | **409** | order-not-cancellable |
| Stale ETag on update | **412** | version-conflict |
| Quota exhausted | **429** | rate-limit-exceeded, Retry-After if known |
| Dependency temporarily unavailable | **503** or **502** per gateway responsibility | service-unavailable, requestId |
| Unexpected failure | **500** | internal-error, requestId |

Do not turn arbitrary exceptions into **400**, as that obscures programming or server data bugs and misattributes blame to the client.

## 12. Implementation in Spring Framework 6 / Spring Boot 3

Spring Framework 6 provides **ProblemDetail**, **ErrorResponse**, and **ResponseEntityExceptionHandler** to support the Problem Details model. Additionally, **@RestControllerAdvice** can map business exceptions to statuses and bodies.

### 12.1. Example handling business conflicts and validation

The example below illustrates an advice class for Spring MVC. It assumes the application has an **OrderConflictException** thrown from the service when the order state disallows the operation.

~~~java
import java.net.URI;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;

class OrderConflictException extends RuntimeException {
    OrderConflictException(String message) {
        super(message);
    }
}

@RestControllerAdvice
public class ApiProblemAdvice extends ResponseEntityExceptionHandler {

    @ExceptionHandler(OrderConflictException.class)
    public ResponseEntity<ProblemDetail> onOrderConflict(
            OrderConflictException ex) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT, ex.getMessage());
        problem.setType(URI.create(
                "https://api.example.test/problems/order-conflict"));
        problem.setTitle("Order Conflict");
        problem.setProperty("code", "ORDER_CONFLICT");

        return ResponseEntity.status(HttpStatus.CONFLICT)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }

    @Override
    protected ResponseEntity<Object> handleMethodArgumentNotValid(
            MethodArgumentNotValidException ex,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                status, "One or more fields are invalid.");
        problem.setType(URI.create(
                "https://api.example.test/problems/validation-failed"));
        problem.setTitle("Validation Failed");
        problem.setProperty("code", "VALIDATION_FAILED");

        List<Map<String, String>> errors = ex.getBindingResult()
                .getFieldErrors()
                .stream()
                .map(error -> Map.of(
                        "field", error.getField(),
                        "detail", Objects.toString(
                                error.getDefaultMessage(),
                                "Invalid value")))
                .toList();
        problem.setProperty("errors", errors);

        return ResponseEntity.status(status)
                .headers(headers)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }
}
~~~

**Scope of example:** This handler demonstrates **how to construct ProblemDetail** when the application has already determined that the client accepts **application/problem+json**. The snippet hardcodes Content-Type to illustrate the lesson's media type; in production, add/verify **content negotiation** across the entire pipeline for clients that only accept XML, text, or application/json. Do not treat this example as a complete Accept handler.

In a real application:

- Replace the problem type domain/URI with your organization's documentation address.
- Never put raw exception messages into responses if they could contain internal details; domain exceptions should supply controlled messages.
- Use **MessageSource** or an equivalent mechanism to localize title/detail when needed.
- For JSON body validation errors, you can construct **JSON Pointers** from the request structure; the code example uses simple field names.
- Exceptions such as **HttpMessageNotReadableException**, **HttpMediaTypeNotSupportedException**, **NoHandlerFoundException**, or security exceptions must be properly classified in the pipeline; not all of them go through this method.

### 12.2. Spring Boot Problem Details configuration

Spring Boot 3 versions include built-in Problem Details support for MVC exceptions, typically enabled with this setting when matching your application version:

~~~properties
spring.mvc.problemdetails.enabled=true
~~~

Depending on the **Spring Boot version, WebFlux/Spring MVC configuration, and custom advices/filters**, default behavior, the list of mapped exceptions, and chosen media types may differ. Verify against your actual version and test responses through the gateway/security layers too. Never assume enabling one property automatically turns every business exception, authentication failure, and gateway error into Problem Details.

### 12.3. Errors in Spring Security

**401/403** can be returned from the **filter chain** before the request reaches a controller. With Spring Security, configure **AuthenticationEntryPoint** for authentication errors and **AccessDeniedHandler** for authorization errors if you want them to also emit Problem Details.

At the same time:

- For **401**, preserve the **WWW-Authenticate** header appropriate to the HTTP authentication scheme in use.
- For **403**, avoid disclosing details about permissions or unauthorized resources.
- Share the same problem type/code set with controllers, without misusing 200 responses with error bodies.
- Test requests both with and without credentials, expired tokens, missing permissions, and CORS preflight.

### 12.4. ErrorResponse and framework handling

Spring provides **ErrorResponse** for many web-layer errors, uniting status, headers, and ProblemDetail. **ResponseEntityExceptionHandler** can serve as a base to customize common MVC cases. If adding your own advice, check precedence order, duplicate exception catching, and headers provided by default handlers.

A **405 Method Not Allowed** error still needs **Allow** in the response; a **415** must not become 500 due to a missing converter; a **406** must not be handled by **forcing an application/problem+json response regardless of Accept**.

## 13. Documenting the Contract in OpenAPI 3.1

Condensed example describing **Problem Details** for an order creation endpoint:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /api/orders:
    post:
      summary: Create order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [cartId]
              properties:
                cartId:
                  type: string
      responses:
        '201':
          description: Order created
        '400':
          description: Malformed request or validation error
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '409':
          description: Order state conflict
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '415':
          description: Request Content-Type is not supported
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '406':
          description: Could not select a matching response representation
          # Do not require a JSON body if the client does not accept JSON.
components:
  schemas:
    ApiProblem:
      type: object
      description: >
        The API's Problem Details profile; besides common fields
        it may include an errors extension for validation.
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        instance:
          type: string
          format: uri-reference
        code:
          type: string
        errors:
          type: array
          items:
            type: object
            properties:
              field:
                type: string
              detail:
                type: string
~~~

Here, **required: [type, title, status]** is a **profile defined by this API**; RFC 9457 does not require all three fields to always exist. When an API supports XML or text/plain, declare those media types under content for the relevant responses. If **406** may have no body, do not guarantee it always returns application/problem+json.

### Contract details to specify beyond the schema

- **Supported Accept values** for success and error, plus behavior when Accept is absent.
- **Request Content-Type** allowed per endpoint, including charset/format constraints if any.
- Stable **problem types/codes** and extensions per error category.
- Status codes and headers such as **Allow**, **WWW-Authenticate**, **Retry-After**, **ETag** when applicable.
- **Localization** strategy and handling when no acceptable representation exists.
- **Versioning** rules when adding or changing the meaning of a problem type/extension.

## 14. Testing HTTP, Negotiation, and Consistency

### 14.1. Inspecting an actual Problem Details response

~~~bash
curl -i \
  -H 'Accept: application/problem+json' \
  https://api.example.test/api/orders/unknown
~~~

When the resource does not exist and the request passed policy auth, example expectations are:

- HTTP status **404**.
- **Content-Type: application/problem+json**.
- Body contains **type/title/status** per chosen contract; body status **404**.
- No stack traces, tokens, SQL, or another user's order data leaked.
- If instance/requestId is returned, it correlates with safe internal logs.

### 14.2. Testing Accept negotiation

~~~bash
curl -i \
  -H 'Accept: application/problem+json' \
  https://api.example.test/api/orders/unknown

curl -i \
  -H 'Accept: application/json' \
  https://api.example.test/api/orders/unknown

curl -i \
  -H 'Accept: application/xml' \
  https://api.example.test/api/orders/unknown

curl -i \
  -H 'Accept: application/problem+json;q=0, text/plain;q=1' \
  https://api.example.test/api/orders/unknown
~~~

These commands test **different cases**; do not expect all of them to return 404 JSON. The exact response depends on which media types the API supports and its published negotiation policy. If the API does not support text/plain/XML and refuses to return a default contradicting Accept, the corresponding requests may receive **406**. The goal is **not returning content that violates the contract and leaving the client guessing**.

### 14.3. Testing 415 and validation

~~~bash
curl -i -X POST \
  -H 'Accept: application/problem+json' \
  -H 'Content-Type: text/plain' \
  --data 'cartId=123' \
  https://api.example.test/api/orders

curl -i -X POST \
  -H 'Accept: application/problem+json' \
  -H 'Content-Type: application/json' \
  --data '{"cartId":""}' \
  https://api.example.test/api/orders
~~~

The first command uses an **unsupported request Content-Type** and should be evaluated as **415** if the endpoint only accepts JSON. The second command has valid JSON syntax but may fail validation; the API can return **400 or 422** per contract. Always use a **test environment** or endpoint guaranteed not to create unintended data.

### 14.4. Contract test matrix

| Case | Key verification |
|---|---|
| No Accept header | Published default media type |
| Accept problem+json | Problem Details JSON matching schema |
| Accept application/json | Do not assume application/json implies problem+json |
| Accept wildcard | Picks a supported representation |
| Accept with q=0 | Does not send the rejected media type |
| No matching media type | Consistent **406**/fallback policy |
| Wrong request Content-Type | **415**, not confused with 406 |
| Malformed JSON | 400 with appropriate problem type |
| Multiple validation errors | errors array has stable schema; status per contract |
| Authentication/authorization | Accurate 401/403 without data leakage |
| Unsupported method | 405 preserves **Allow** |
| Quota / wait time | 429 preserves **Retry-After** when present |
| Unexpected failure | 500 hides internal details, includes requestId |
| Accept-Language changes | type/code stable, title/detail match locale if supported |
| Passing through gateway | Status, Content-Type, headers, and problem body do not contradict |
| Cross-origin frontend | CORS permits reading Problem Details when authorized |

### 14.5. MockMvc contract test example

A Spring MVC test snippet:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ProblemContractTest {
    @Autowired MockMvc mvc;

    @Test
    void missingOrderUsesProblemJson() throws Exception {
        mvc.perform(get("/api/orders/missing")
                  .accept(MediaType.APPLICATION_PROBLEM_JSON))
           .andExpect(status().isNotFound())
           .andExpect(content().contentTypeCompatibleWith(
                   MediaType.APPLICATION_PROBLEM_JSON))
           .andExpect(jsonPath("$.status").value(404))
           .andExpect(jsonPath("$.type").exists());
    }
}
~~~

This test assumes the application has a **GET /api/orders/{id}** endpoint that handles 404 as Problem Details. With Spring Security, set up authentication or mock users per policy so the test reaches the controller. This is a **sample contract test**, not a test executed while authoring the docs; paths and auth setup must match the real application.

Do not write tests that only compare a fixed prose detail message; assert **HTTP status, media type, type/code, schema, and required headers**. For localized content, also verify Content-Language and representative language fields.

## 15. Common Design Mistakes

| Anti-pattern | Why it causes bugs | Fix |
|---|---|---|
| Returning **200** with an error status in the body | HTTP stacks and clients treat it as success | Return actual HTTP status and matching Problem Details body |
| Always returning **application/json** with an RFC 9457 body | Media type inaccurately describes representation | Use **application/problem+json** when client accepts; publish separate fallback if needed |
| Thinking **Accept: application/json** automatically includes problem+json | Client/server may pick wrong format | Declare exact media type or valid wildcard |
| Forcing problem+json for every Accept | Violates client negotiation expectations | Configure negotiation, support alternatives, or return 406 |
| Using 415 when client only Accepts XML | Confuses request Content-Type with response Accept | Use **406** for response selection failure |
| Using 406 when client POSTs text/plain to a JSON endpoint | Confuses response negotiation with request parsing | Use **415** |
| New problem type per request | Clients cannot categorize errors | Keep type stable; use instance per occurrence |
| Only detail identifies the error | Text may be translated/edited | Use stable type or code extension |
| 500 with stack trace or SQL | Leaks internal details and possibly secrets | Return generic message and requestId; log safely on server |
| Generic body for all validation errors | Clients do not know which field to fix | Use documented errors extension |
| Omitting **WWW-Authenticate**, **Allow**, **Retry-After** | Loses HTTP semantics and recovery cues | Keep headers corresponding to the status code |
| Ignoring gateway/security errors | Controller emits clean JSON while 401/429 return HTML | Standardize handling across every layer under one contract |
| Shared caching for errors with private data | Risks leaking user content | Verify Cache-Control/Vary and shared cache policies |
| Catching every exception and returning 400 | Masks server errors as client errors | Map domain/client/server exceptions clearly |

## 16. Case Study Exercise: Multilingual Orders API

A retail system publishes:

- **GET /api/orders/{id}** to read an order; unauthorized callers must not learn whether the order exists.
- **POST /api/orders** accepts **Content-Type: application/json**; the API uses **422** for syntactically valid validation failures violating business rules.
- **PATCH /api/orders/{id}** uses **If-Match** to prevent overwriting stale versions.
- **DELETE /api/orders/{id}** can fail if cancellation is disallowed due to shipment (**409**).
- New clients accept **application/problem+json**; legacy clients only send **Accept: application/json**.
- The UI supports Vietnamese and English, and an API gateway can return **429** when rate limits are exceeded.
- The system runs **Spring Boot 3** with controllers, Spring Security, and a gateway.

### Practice requirements

1. Propose at least **six suitable problem types**, each with a status and a useful extension field if needed.
2. Write a **422 Problem Details** for a payload with an invalid email and empty shipping address; specify the errors array schema.
3. Write a **409** response when deleting a shipped order, distinguishing **type** and **instance**.
4. Explain how to handle **Accept: application/json** from legacy clients: migrating clients, providing a fallback, or when to respond with 406.
5. Compare a request with wrong **Content-Type: text/plain** against a request with **Accept: application/xml** when the API outputs only JSON.
6. Specify how to ensure **401/403 from Security** and **429 from the gateway** use a format consistent with controller errors.
7. Propose at least **eight contract tests** covering localization, authentication, status/headers, negotiation, and redacted 500 content.

### Suggested answers

| Error kind | Suggested status | Problem type | Useful extension |
|---|---:|---|---|
| Order missing or hidden | 404 | **/problems/order-not-found** | code |
| Payload fails validation | 422 | **/problems/validation-failed** | errors |
| Shipped order cannot be cancelled | 409 | **/problems/order-not-cancellable** | orderStatus |
| If-Match mismatch | 412 | **/problems/version-conflict** | code, currentVersion if allowed |
| Unauthenticated | 401 | **/problems/unauthenticated** | code and WWW-Authenticate |
| Gateway rate limit exceeded | 429 | **/problems/rate-limit-exceeded** | code and Retry-After |
| Unsupported method | 405 | **about:blank** or custom type | Allow |
| Unexpected failure | 500 | **/problems/internal-error** | requestId |

422 example:

~~~json
{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Invalid data",
  "status": 422,
  "detail": "There are 2 fields that need fixing.",
  "code": "VALIDATION_FAILED",
  "errors": [
    {"pointer": "#/email", "code": "EMAIL_FORMAT",
     "detail": "Email format is invalid."},
    {"pointer": "#/shippingAddress", "code": "REQUIRED",
     "detail": "Shipping address is required."}
  ]
}
~~~

409 example:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Order Cannot Be Cancelled",
  "status": 409,
  "detail": "The order has already been delivered and cannot be cancelled.",
  "instance": "/problems/occurrences/req-83bf",
  "code": "ORDER_NOT_CANCELLABLE",
  "orderStatus": "DELIVERED"
}
~~~

**Legacy clients only Accepting application/json:** Do not assume clients accept problem+json. A compatibility plan can support a dedicated application/json error envelope with documentation and a deprecation deadline, or update SDKs/clients to declare Accept for problem+json. If the server provides no valid format accepted by the client and uses no default fallback, **406** is an expected outcome.

**Wrong Content-Type** triggers **415**; **no matching response type per Accept** triggers **406**. For **401**, configure AuthenticationEntryPoint properly; for **429** generated by the gateway, apply the unified error template and headers directly at the gateway. Test the real request path across these layers rather than only testing controllers.

**Recommended contract tests:** 404 without resource leak; 422 with two schema-compliant errors; 409 type/code/instance; 412 precondition; 401/WWW-Authenticate; 429/Retry-After; incompatible Accept; wrong request Content-Type; Accept-Language vi/en; 500 hiding stack trace; and gateway-emitted errors having the right media type.

### Self-assessment rubric

| Criterion | Max points | Passing indicators |
|---|---:|---|
| Understanding RFC 9457 and type/title/status/detail/instance | 25 | Distinguishes type from instance, body status from HTTP |
| Error representation negotiation | 25 | Distinguishes Accept/Content-Type, problem+json/JSON, 406/415 |
| HTTP mapping and security | 20 | Proper statuses and headers; avoids data exposure |
| Spring/OpenAPI/contract testing | 20 | Describes multi-layer handling and verification |
| Client behavior and compatibility | 10 | Provides migration strategy for legacy clients |

## 17. Checklist Before Publishing an API Error Contract

- [ ] Error responses use **real HTTP statuses**, never returning 200 with an error status in the body.
- [ ] API recognizes **application/problem+json** as a distinct media type and documents supported Accept values.
- [ ] Policies exist for **missing Accept, q-values, wildcards, and unacceptable media types**.
- [ ] **406** (response representation) is never confused with **415** (request Content-Type).
- [ ] RFC 9457 standard fields are understood properly; mandatory fields are **an API profile convention**, not inferred from the RFC.
- [ ] **type/code** are stable per error type; **instance/requestId** represent specific occurrences.
- [ ] Title/detail are for human readers; clients never classify errors from detail text.
- [ ] Validation extensions have clear schemas, contain no sensitive data, and keep uniform shapes across endpoints.
- [ ] 400/401/403/404/405/406/409/412/415/422/429/500/503 mappings are consistent with business logic.
- [ ] Headers **WWW-Authenticate, Allow, Retry-After** are preserved when needed; never replaced by body fields.
- [ ] CORS, **Cache-Control**, **Vary**, and localization are tested where applicable.
- [ ] 500 errors do not expose stack traces, SQL, tokens, user data, or internal config.
- [ ] **Spring Security, gateway, Spring MVC, and controllers** agree on statuses, media types, and problem types.
- [ ] OpenAPI documents error responses and extensions; implementation is verified by contract tests.
- [ ] A compatibility plan exists for legacy clients and cases where clients do not accept Problem Details.

**Key takeaway:** **application/problem+json** standardizes the **error description structure**, while the **HTTP status code** tells whether the request succeeded or failed and **Accept/Content-Type** determine the formats both sides send and receive. A strong REST API error contract preserves all three pillars simultaneously: **accurate HTTP semantics, consistently negotiated representations, and useful yet safe information**.

### Reference Materials

- **RFC 9457 — Problem Details for HTTP APIs:** type, title, status, detail, instance, extension members, and media types.
- **RFC 9110 — HTTP Semantics:** status codes, Accept, Content-Type, Content-Language, Vary, and content negotiation.
- **RFC 9111 — HTTP Caching:** caching rules and shared caches.
- **Spring Framework 6 Reference Documentation:** ProblemDetail, ErrorResponse, ResponseEntityExceptionHandler.
- **OpenAPI Specification 3.1:** response content by media type and error schemas.
