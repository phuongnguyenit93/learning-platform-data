# service, doGet, doPost, and HTTP Method Semantics

In a Servlet application, `service()` is the request-handling entry point of a Servlet instance. In `HttpServlet`, `service()` reads the request's HTTP method and dispatches it to the corresponding handler such as `doGet()`, `doPost()`, `doPut()`, or `doDelete()`. Consequently, when writing HTTP Servlets, you typically override `doGet()` and `doPost()` rather than rewriting the entire dispatch mechanism.

Apache Tomcat invokes the Servlet after receiving and parsing the HTTP request, routing to the target Context/Wrapper, executing the Filter chain, and preparing the request/response objects. A Servlet instance is initialized per the application lifecycle and is typically reused across multiple concurrent requests. Understanding the semantics of each HTTP method helps you pick the right handler, design safe APIs, avoid mutating data via GET, and return proper status codes.

## Learning Objectives

After this lesson, you will be able to:

- Describe the position of `Servlet.service()` in Tomcat's request processing flow.
- Distinguish between `service(ServletRequest, ServletResponse)` and `service(HttpServletRequest, HttpServletResponse)`.
- Explain how `HttpServlet` dispatches GET, HEAD, POST, PUT, DELETE, OPTIONS, and TRACE.
- Select HTTP methods based on safe, idempotent, and cacheable semantics.
- Implement `doGet()` and `doPost()` properly, reading parameters/body and producing suitable responses.
- Understand why GET should not alter business state and why POST is not inherently idempotent.
- Handle 405, 501, 201, 204, 304, and common deployment errors in Servlets.
- Design thread-safe Servlets and test method dispatch on Tomcat.

## 1. Where service() sits in Tomcat's processing flow

Tomcat accepts connections via the Connector/Coyote, passes the request into Catalina, and selects the target web application and Servlet. The Filter chain then processes the request before the container calls the Servlet.

```text
Client sends HTTP request
          |
          v
Connector / Coyote parses HTTP
          |
          v
CoyoteAdapter
          |
          v
Engine -> Host -> Context
          |
          v
Wrapper selects Servlet
          |
          v
Filter A -> Filter B -> Filter C
          |
          v
Servlet.service(request, response)
          |
          v
HttpServlet.service(...)
          |
          +--> doGet() / doPost() / doPut() / ...
          |
          v
Response returns to Connector and Client
```

A Filter can intercept and terminate a request before the Servlet is called. If the request passes through the entire Filter chain, the container invokes `service()` on the Servlet instance managed by the Wrapper. With `HttpServlet`, the base class handles dispatching by HTTP method.

## 2. Servlet lifecycle and when service() is invoked

A Servlet has three primary phases:

1. The container instantiates the Servlet.
2. The container calls `init(ServletConfig)` once per instance before it serves requests.
3. The container calls `service()` for each request routed to the Servlet; when the application stops or the Servlet is unloaded, the container calls `destroy()`.

```text
Web application / Context start
          |
          v
Create Servlet instance
          |
          v
init(ServletConfig)       once per instance
          |
          v
service(request, response) many times, potentially concurrently
          |
          v
destroy()                 when instance is removed
```

Servlets with a non-negative `load-on-startup` are usually initialized at application startup; Servlets without it or with a negative value are initialized at the container's discretion, commonly when the first request arrives. Eager-loaded Servlets with smaller `load-on-startup` values initialize first in ascending order.

One Servlet instance typically serves many requests. Multiple worker threads may invoke `service()` concurrently on the same instance, so never store request-specific data in mutable instance fields. Use local variables for request data and keep shared state only when the structure is thread-safe.

## 3. Two service() layers in Servlet and HttpServlet

The Servlet API defines the `Servlet` interface with the method:

```java
public void service(ServletRequest request,
                    ServletResponse response)
        throws ServletException, IOException;
```

This is the generic, protocol-agnostic entry point. `GenericServlet` provides the base implementation for the Servlet API while leaving subclasses to define request handling via `service()`.

`HttpServlet` specializes Servlets for HTTP. It implements `service(ServletRequest, ServletResponse)`, checks the request/response types, and delegates to the HTTP overload:

```java
protected void service(HttpServletRequest request,
                       HttpServletResponse response)
        throws ServletException, IOException;
```

The HTTP overload reads `request.getMethod()` and calls the corresponding `doXxx()` method. Most HTTP Servlets should extend `HttpServlet` and override the required `doGet()`, `doPost()`, etc. methods.

Do not override `service()` just to handle GET or POST. Overriding it improperly can bypass standard dispatching, break HEAD/OPTIONS handling, or alter how the container processes HTTP methods. Only override the HTTP `service()` overload when you genuinely need custom dispatch logic and fully understand all methods to support.

## 4. HttpServlet dispatching by HTTP method

`HttpServlet.service(HttpServletRequest, HttpServletResponse)` routes requests by method:

| HTTP method | Method invoked | General semantics |
|---|---|---|
| GET | `doGet()` | Read a resource representation |
| HEAD | `doHead()` | Same metadata as GET, without sending a response body |
| POST | `doPost()` | Submit data for processing, typically triggering an action or creating a sub-resource |
| PUT | `doPut()` | Create or replace a representation at the target URI |
| DELETE | `doDelete()` | Remove the resource association at the target URI |
| OPTIONS | `doOptions()` | Return information about supported methods/capabilities |
| TRACE | `doTrace()` | Used for request path diagnostics; often restricted for security reasons |

If the method is unrecognized by `HttpServlet.service()`, the standard implementation returns `501 Not Implemented`. If the method is recognized but the Servlet does not override the corresponding `doXxx()` method, the default implementation typically returns `405 Method Not Allowed`.

`PATCH` does not have a `doPatch()` method in standard `HttpServlet`. If an application requires PATCH, use a framework with built-in support or implement intentional dispatching; do not assume `HttpServlet` automatically invokes a `doPatch` method.

### 4.1. How do 405 and 501 differ?

- **405 Method Not Allowed:** the server understands the method, but the target resource/Servlet does not allow it. The response should include an `Allow` header listing supported methods for the resource.
- **501 Not Implemented:** the server does not support or recognize the requested method/functionality.

For example, a Servlet receiving POST without overriding `doPost()` may return 405. An extension method unhandled by `HttpServlet.service()` may receive 501. Clients should not automatically switch POST to GET upon receiving 405; consult the endpoint contract and `Allow` header.

## 5. HTTP method semantics: safe, idempotent, and cacheable

HTTP method semantics define how clients, proxies, and servers interpret requests. Three key concepts:

- **Safe:** the request is defined as read-only and does not ask to alter the business state of the resource. The server may still record logs, metrics, or operational data.
- **Idempotent:** executing the same request multiple times has the same intended effect on server state as executing it once. Responses across repeated calls may differ.
- **Cacheable:** responses can be cached according to HTTP rules and headers; this does not imply every response for that method is cached.

| Method | Safe | Idempotent | Cacheable per HTTP semantics | Design notes |
|---|---:|---:|---:|---|
| GET | Yes | Yes | Yes | Read resource; perform no data-mutating actions |
| HEAD | Yes | Yes | Yes | Same metadata as GET, no body |
| POST | No | Not by default | Conditionally | Submit data for processing; usually creates resources or executes commands |
| PUT | No | Yes | No | Create/replace representation at a known URI |
| DELETE | No | Yes | No | Request deletion; repeated call responses may differ |
| OPTIONS | Yes | Yes | No | Query server/resource capabilities |
| TRACE | Yes per protocol semantics | Yes | No | Diagnostics; commonly disabled or restricted |

### 5.1. GET must be safe

GET is meant for reading data. Clients, crawlers, proxies, or caches may automatically resend GET requests, prefetch URLs, or cache responses. Never use GET to cancel orders, process payments, change account state, or execute actions with business side effects.

Examples to avoid:

```text
GET /orders/42/cancel
GET /account/delete
GET /payments/charge?amount=100
```

These URLs trigger state changes via a method with safe semantics. Use an appropriate method such as POST or DELETE based on resource design and business requirements.

### 5.2. POST is not inherently idempotent

Resending a POST request can create duplicate orders or charge a payment twice if the server lacks deduplication. When clients may retry due to timeouts, critical write APIs should consider idempotency keys or unique transaction IDs persisted and verified server-side.

An idempotency key is an application-level convention, not something automatically guaranteed merely by sending a header with a particular name. The server must validate the key, bind it to the user/operation, store the result, and handle concurrent requests carrying the same key.

### 5.3. PUT and DELETE are idempotent

PUT typically represents placing a resource representation at a known URI. Sending the same PUT multiple times converges on the same final state. DELETE similarly intends for the resource to no longer exist; the first call might return 204 and subsequent calls might return 404, because idempotency describes state effects rather than requiring identical responses.

## 6. doGet(): reading data and returning representations

`doGet()` is called when a client sends a GET request. It typically reads path variables, query parameters, session state, or stored data and returns a representation. With GET, responses can be cached if headers and cache conditions permit.

Example Servlet returning product details by query parameter:

```java
package com.example.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public final class ProductServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {
        String productId = request.getParameter("id");
        if (productId == null || productId.isBlank()) {
            response.sendError(HttpServletResponse.SC_BAD_REQUEST,
                    "Missing product id");
            return;
        }

        response.setStatus(HttpServletResponse.SC_OK);
        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().write("Product: " + productId);
    }
}
```

This example demonstrates reading a query parameter and writing a response. Real applications must enforce authentication/authorization, validate ID formats, fetch data from a service/repository, and serialize representations according to the API format.

### 6.1. Query parameters and path mapping

Given the request:

```http
GET /products?id=42&view=full HTTP/1.1
Host: shop.example.test
Accept: application/json
```

The Servlet can read `id` and `view` via `request.getParameter("id")` and `request.getParameter("view")`. If the ID resides in the path like `/products/42`, the Servlet/framework must parse the path or use matching URL mappings; `getParameter()` does not automatically extract path segments.

### 6.2. Conditional GET and caching

`HttpServlet` exposes a `getLastModified(HttpServletRequest)` hook. If a Servlet returns a valid modification timestamp, `HttpServlet.service()` can evaluate `If-Modified-Since` and return `304 Not Modified` when the representation has not changed, saving client bandwidth.

In modern APIs, caching can rely on `ETag`/`If-None-Match`, `Cache-Control`, `Expires`, and other validators. Design cache keys around representation and access permissions; avoid letting shared caches store private or user-specific content unless headers explicitly permit it.

## 7. doHead(): metadata without a response body

HEAD is identical to GET except the server does not send a response body. Clients use HEAD to check resource existence, metadata, size, or cache validators without downloading the full payload.

In `HttpServlet`, the default `doHead()` invokes the GET logic using a response wrapper that discards the body while tracking byte counts to support headers like `Content-Length` when determinable. Therefore, when overriding `doGet()`, a Servlet typically supports HEAD automatically without writing a custom `doHead()`.

If you override `doHead()` separately, ensure status codes and headers remain consistent with GET and write no body. HEAD remains both safe and idempotent.

## 8. doPost(): accepting data and performing processing

POST is typically used when a client sends data for server processing—such as creating orders, submitting forms, logging in, executing commands, or sending payloads subject to business rules.

Example accepting a URL-encoded form:

```java
package com.example.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public final class ContactServlet extends HttpServlet {

    @Override
    protected void doPost(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {
        request.setCharacterEncoding("UTF-8");

        String name = request.getParameter("name");
        if (name == null || name.isBlank()) {
            response.sendError(HttpServletResponse.SC_BAD_REQUEST,
                    "Name is required");
            return;
        }

        // Call application service to validate and persist data.
        // String contactId = contactService.create(name);

        response.setStatus(HttpServletResponse.SC_CREATED);
        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().write("Contact accepted: " + name);
    }
}
```

In real applications, never echo raw user input directly without proper output-context encoding; enforce validation, authorization, CSRF protection for cookie-based authentication, and deduplication if clients retry. When creating a resource, a `201 Created` response should usually include a `Location` header pointing to the new resource.

### 8.1. Reading form parameters and request bodies

For `application/x-www-form-urlencoded`, the container can parse the body into parameters readable via `getParameter()`. For JSON, Servlets typically read the body via `getInputStream()` or `getReader()` and pass it to a JSON parser.

Do not read the body with `getReader()` and then call `getInputStream()`, or vice versa, on the same request. Both APIs access the same underlying request body. To parse parameters with a specific encoding, call `request.setCharacterEncoding("UTF-8")` before accessing any parameters or body content.

Example JSON request:

```http
POST /api/orders HTTP/1.1
Host: shop.example.test
Content-Type: application/json

{"productId":"42","quantity":2}
```

Here, `getParameter("productId")` does not automatically parse the JSON body. The Servlet must read the input stream using an appropriate parser. Never parse JSON using naive string manipulation in production.

### 8.2. Common status codes for POST

| Situation | Suggested status |
|---|---|
| Resource created successfully | `201 Created`, usually with `Location` |
| Processed successfully with result representation | `200 OK` |
| Processed successfully with no body needed | `204 No Content` |
| Syntactically invalid request / missing data | `400 Bad Request` |
| Unauthenticated | `401 Unauthorized` |
| Authenticated but lacking permission | `403 Forbidden` |
| Conflict with current state | `409 Conflict` |
| Unsupported media type | `415 Unsupported Media Type` |
| Syntactically valid content that cannot be processed | `422 Unprocessable Content` if API follows these semantics |

Choose status codes based on the API contract and actual failure reason. Do not return `200 OK` for every outcome simply because the Servlet finished executing.

## 9. doPut() and doDelete()

### 9.1. PUT

PUT usually represents creating or replacing the representation at a specified URI. Example:

```http
PUT /api/profiles/42 HTTP/1.1
Content-Type: application/json

{"displayName":"Lan"}
```

If the URI already identifies a resource and the server replaces its representation with the request body, the response may be `200 OK` or `204 No Content`. If the request creates a new resource at that URI, `201 Created` may be returned. PUT is defined as idempotent; clients can retry the same request while expecting the same final state.

### 9.2. DELETE

DELETE requests removal of the resource association at the URI:

```http
DELETE /api/profiles/42 HTTP/1.1
Host: api.example.test
```

If deletion succeeds and no body is needed, servers commonly return `204 No Content`; if returning a result summary, `200 OK` can be used. DELETE is idempotent in intended effect, though repeated calls may return 404 once the resource no longer exists.

When implementing `doPut()` or `doDelete()`, still enforce authentication, authorization, validation, optimistic locking, and CSRF checks per your application architecture. Never rely on the HTTP method alone to protect operations.

## 10. OPTIONS and TRACE

### 10.1. OPTIONS

OPTIONS queries which capabilities a server or resource supports. By default, `HttpServlet.doOptions()` inspects the methods implemented by the Servlet and populates the `Allow` header.

Browsers also send OPTIONS for CORS preflight requests. Preflights typically include headers such as `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`. CORS is a browser access-control mechanism; handling OPTIONS for CORS is usually configured through a Filter or dedicated framework. Do not confuse `Allow` with `Access-Control-Allow-Methods`: they serve different purposes.

### 10.2. TRACE

TRACE is a diagnostic method defined in HTTP. It can echo request details as specified by the protocol. Because of the risk of exposing sensitive headers or data in certain setups, many production systems restrict or disable TRACE at the proxy or container level. Enable it only for controlled testing after a security review.

## 11. PATCH and extension methods

Standard `HttpServlet` does not define `doPatch()`. If an API requires PATCH for partial updates, use an MVC framework with method mapping support or implement controlled custom dispatching.

If overriding `service(HttpServletRequest, HttpServletResponse)` to handle PATCH, delegate all other methods to `super.service(request, response)` to preserve standard behavior for GET/HEAD/POST/PUT/DELETE/OPTIONS/TRACE. Avoid writing an ad-hoc switch statement that breaks conditional GET, HEAD, or OPTIONS handling.

Extension methods such as WebDAV also require dedicated Servlet/framework support; do not assume Tomcat or `HttpServlet` understands their semantics out of the box.

## 12. Headers, bodies, and response semantics

### 12.1. Reading requests properly

- Use `getParameter()` for query parameters and container-parsed form parameters.
- Use `getInputStream()` or `getReader()` to read raw bodies, depending on content type.
- Check `Content-Type` and `Content-Length`/size limits before parsing large payloads.
- Set request character encoding before reading text parameters or bodies.
- Never trust client-supplied filenames, content types, or data without validation.

### 12.2. Writing responses properly

- Set status, content type, and character encoding before obtaining the writer or writing body bytes.
- Use `getWriter()` for text and `getOutputStream()` for binary/bytes; never use both on the same response.
- Return status codes matching business outcomes.
- Avoid flushing early if you still need to change status/headers or trigger error dispatching.
- For `204 No Content` and `304 Not Modified`, send no response body.
- For redirects, use proper APIs and validate target URLs to prevent open redirects.

### 12.3. Methods and cache validators

GET/HEAD can use `ETag`, `Last-Modified`, `Cache-Control`, `If-None-Match`, and `If-Modified-Since`. If the representation is unchanged, the server can return `304 Not Modified` instead of resending the body. For personal data, responses typically need `Cache-Control: private` or `no-store` depending on requirements; prevent shared caches from storing private content.

## 13. Servlet configuration and URL mapping in Tomcat

Servlets can be declared using annotations:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet(
    name = "ProductServlet",
    urlPatterns = "/products",
    loadOnStartup = 1
)
public final class ProductServlet extends HttpServlet {
    // Override doGet(), doPost() as needed.
}
```

Or declared in `WEB-INF/web.xml`:

```xml
<servlet>
    <servlet-name>ProductServlet</servlet-name>
    <servlet-class>com.example.web.ProductServlet</servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>ProductServlet</servlet-name>
    <url-pattern>/products</url-pattern>
</servlet-mapping>
```

If the same Servlet is mapped to multiple URL patterns, those URLs still route to the same Wrapper/Servlet instance per application configuration. When debugging why `doGet()` does not run, verify the request path, Context path, servlet mapping, Filter chain, and actual HTTP method.

On Tomcat 10 and later, examples use `jakarta.servlet`. Tomcat 9 uses the `javax.servlet` namespace. Build applications against the matching major API version; changing namespaces requires more than updating imports if dependencies and frameworks still depend on the legacy API.

## 14. Security when implementing HTTP methods

HTTP methods are not an authorization mechanism. An endpoint supporting DELETE must still verify the caller is authorized to delete that specific resource; a GET endpoint may expose private data requiring authentication and authorization.

Checks to verify:

- Authenticate principals before handling sensitive data.
- Check permissions at the resource level, not merely whether the user is logged in.
- Protect state-changing requests against CSRF when using cookie/session authentication; `SameSite` cookies are a defense-in-depth layer, not a complete replacement for CSRF defenses.
- Never perform business mutations via GET/HEAD.
- Use idempotency keys or deduplication mechanisms for critical retryable POST operations.
- Enforce body size limits, timeouts, and rate limits to prevent excessive resource consumption.
- Never return stack traces, SQL, or secrets in error responses.
- Restrict TRACE and unnecessary methods at the Connector, proxy, or application level.

## 15. Common issues and diagnostics

**GET works but POST returns 405:** the Servlet has not overridden `doPost()`, the request maps to a different Servlet, or a framework/security Filter blocks the method. Check the `Allow` header, mappings, and Filter chain logs.

**POST reads empty parameters:** check `Content-Type`, body format, request encoding, and whether an earlier Filter already consumed the body. JSON bodies do not automatically populate `getParameter()`.

**GET modifies data:** audit endpoints and side effects inside `doGet()`. Crawlers, browser prefetchers, or caches can fire GET requests automatically; move mutating operations to a method with proper semantics.

**POST processed twice:** a client or proxy retried after a timeout while the server completed the operation. For creation/payment operations, use idempotency keys and transaction semantics.

**HEAD returns a body or different headers than GET:** check custom `doHead()` overrides, response wrappers, and how headers are generated. Default `HttpServlet` runs GET logic for metadata while suppressing the body.

**Unknown method returns 501:** `HttpServlet.service()` does not recognize that method. If PATCH or extension methods are needed, configure framework or intentional Servlet dispatch.

**OPTIONS/CORS fails:** distinguish `Allow` from CORS response headers; inspect the preflight request, `Origin`, requested method/headers, and CORS Filter.

**Request fails while reading body:** check request size limits in proxies, Connector, and application; never read the same body via both reader and input stream; ensure encoding is set before parsing.

**Concurrency bugs:** the Servlet stores request data in mutable instance fields or shares non-thread-safe resources. Use local variables, proper pools, and analyze thread dumps when needed.

## 16. Testing method dispatch

You can test Servlets with curl. Replace URLs with your deployed application's endpoints:

```bash
# Read resource
curl -i -X GET "http://localhost:8080/app/products?id=42"

# Fetch headers only
curl -I "http://localhost:8080/app/products?id=42"

# Send form-urlencoded
curl -i -X POST "http://localhost:8080/app/contacts" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "name=Lan"

# Send JSON
curl -i -X POST "http://localhost:8080/app/api/orders" \
  -H "Content-Type: application/json" \
  -d '{"productId":"42","quantity":2}'

# Query supported methods
curl -i -X OPTIONS "http://localhost:8080/app/products"

# Send unsupported method to observe response
curl -i -X PATCH "http://localhost:8080/app/products/42" \
  -H "Content-Type: application/json" \
  -d '{"displayName":"New name"}'
```

There is no need for `-X HEAD` when `curl -I` is available; `-I` issues a HEAD request. When testing POST, PUT, or DELETE against real data, use test environments and recoverable resources.

### 16.1. Basic test matrix

| Test | Expected verification |
|---|---|
| GET existing resource | `doGet()` runs and returns appropriate representation/status |
| GET missing parameter | Validation returns 400 or contract-defined response |
| HEAD existing resource | Status/headers match GET, no body |
| POST valid data | `doPost()` processes and returns 201/200/204 per contract |
| POST invalid data | 400/415/422 depending on error type |
| Repeated POST with same idempotency key | Operation is not duplicated if API commits to support |
| Repeated PUT with same payload | Final state remains consistent with idempotent semantics |
| Repeated DELETE | Final resource state remains deleted; response matches contract |
| OPTIONS | Appropriate `Allow` and CORS headers (if applicable) |
| Unsupported PATCH | Returns appropriate error, typically 501 under standard `HttpServlet` dispatch if no custom handler exists |

## 17. Checklist for designing Servlets by HTTP method

- [ ] Choose methods according to resource and HTTP semantics rather than habit.
- [ ] Keep GET/HEAD read-only with no business side effects.
- [ ] Handle POST bodies per `Content-Type` and deduplicate when needed.
- [ ] Implement idempotent semantics and resource-level authorization checks for PUT/DELETE.
- [ ] Keep `doGet()`, `doPost()`, and other `doXxx()` methods focused on their respective methods.
- [ ] Avoid overriding `service()` unless custom dispatching is required.
- [ ] Return status codes and headers accurately reflecting business outcomes.
- [ ] Set request encoding before reading parameters or body.
- [ ] Never use both `getReader()` and `getInputStream()` on the same request, nor both response writer and output stream.
- [ ] Ensure Servlet instances are safe under concurrent requests.
- [ ] Configure authentication, authorization, CSRF protection, body size limits, and timeouts appropriately.
- [ ] Test GET, HEAD, POST, PUT, DELETE, OPTIONS, and unsupported methods.

## 18. Key points to remember

- Tomcat calls `service()` after routing the request to the Servlet and running through the Filter chain.
- `HttpServlet.service()` dispatches HTTP methods to `doGet()`, `doPost()`, `doPut()`, `doDelete()`, `doHead()`, `doOptions()`, or `doTrace()`.
- GET/HEAD have safe semantics; POST is not idempotent by default; PUT/DELETE are idempotent in intended effect.
- Recognized methods unsupported by the Servlet typically return 405; methods unrecognized by `HttpServlet` may return 501.
- POST bodies must be read according to `Content-Type`; JSON does not automatically become request parameters.
- Servlet instances are reused and may handle requests concurrently; code must be thread-safe.

Understanding `service()` and HTTP method semantics allows you to write Servlets compliant with HTTP contracts, handle requests and responses cleanly, and operate Tomcat applications more safely.
