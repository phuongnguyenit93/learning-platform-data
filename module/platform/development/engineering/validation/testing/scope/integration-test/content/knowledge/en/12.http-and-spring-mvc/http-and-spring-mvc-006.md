# Filters, Interceptors, Converters, and Processing Order

## 1. Why is it important to understand the processing order of an HTTP request?

In a Spring Boot application, an HTTP request may look as if it goes straight from the client into a controller and returns JSON. In reality, before the controller is invoked and after it returns a result, the request may pass through several layers:

- Servlet `Filter` to attach a correlation ID, handle CORS, enforce security, or normalize request metadata.
- `DispatcherServlet` to resolve the handler and invoke the corresponding Spring MVC components.
- `HandlerInterceptor` to run logic tied to the selected handler.
- `HandlerMethodArgumentResolver` and `HttpMessageConverter` to convert the HTTP request body into Java objects.
- Controller/service/repository to execute business logic and persist to PostgreSQL.
- `HandlerMethodReturnValueHandler` and `HttpMessageConverter` to convert a Java object into an HTTP response body.
- Exception resolvers, response advice, and filter/interceptor callbacks in error or asynchronous processing cases.

Without knowing **which component runs earlier, which runs later, and what state each sees**, integration tests can easily assert at the wrong layer. For example, a `HandlerInterceptor` runs before the controller, yet **that does not mean** it runs before servlet filters; `postHandle` runs after the handler, yet for `@ResponseBody`, the response body may already have been written by a converter beforehand. An HTTP `401` response may be blocked by Spring Security right inside the filter chain and never reach any controller interceptor.

This lesson belongs to the **HTTP and Spring MVC** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module focuses on building integration tests with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to test real interactions across APIs, services, databases, messaging, and external dependencies reliably in CI.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the request/response processing order in Spring MVC running on the Servlet stack.
2. Distinguish the scope and authority of `Filter`, `HandlerInterceptor`, and `HttpMessageConverter`.
3. Explain the order of `preHandle`, `postHandle`, `afterCompletion`, and filter wrappers.
4. Identify when deserialization, validation, controller invocation, and serialization occur.
5. Analyze variations such as JSON errors, exception handlers, Spring Security, CORS, and async dispatch.
6. Write JUnit/MockMvc integration tests that observe processing order and the HTTP contract.
7. Recognize when a real HTTP server, PostgreSQL Testcontainers, or real messaging is required to protect a broader boundary.

## 2. Scope: Servlet Spring MVC, not WebFlux

This lesson describes **Spring MVC on the Servlet stack** (e.g., Spring Boot with `spring-boot-starter-web`, `DispatcherServlet`, and an appropriate Tomcat/Jetty/Undertow container).

Do not apply this sequence verbatim to Spring WebFlux: WebFlux uses a reactive processing pipeline, `WebFilter`, handler/filter functions, and codecs, rather than Servlet `Filter` + Spring MVC `HandlerInterceptor` in the same structure.

Illustrative examples use Spring Boot 3.x, Java 17+, Jakarta Servlet `jakarta.servlet.*`, JUnit Jupiter, and Spring MVC. APIs and annotations in other Spring Boot/Spring Security versions may differ; choose compatible dependencies in real projects.

### 2.1. Understanding the layers

| Component | Which layer does it belong to? | What does it see or affect? | Primary limitation |
| --- | --- | --- | --- |
| Servlet `Filter` | Servlet container/filter chain | Request/response, headers, wrappers, dispatch type | Does not necessarily know which controller is selected |
| Spring Security filter chain | Usually inside the Servlet filter chain via `FilterChainProxy` | Authentication/authorization, CSRF, security headers | Can terminate the request before MVC |
| `DispatcherServlet` | Spring MVC front controller | Handler mapping, adapters, exception handling, view/result | Runs after the request passes required filters |
| `HandlerInterceptor` | Spring MVC handler execution chain | Selected handler, pre/post/after callbacks | Does not cover requests blocked by filters |
| `HttpMessageConverter` | Spring MVC argument/return-value handling | Converts bytes/media type ↔ Java object | Does not validate business rules or decide authorization |
| `@ControllerAdvice` / `@RestControllerAdvice` | Spring MVC exception/response processing | Standardizes errors or intercepts response bodies via advice | Cannot intercept errors blocked outside MVC |
| Controller/service | Application layer | Business behavior and transactions | Should not carry all HTTP infrastructure concerns |

**Decision point:** a request can fail at a filter, handler mapping, argument conversion, validation, controller, service, or response conversion. Each stage leaves different clues in tests and logs.

## 3. Diagram of synchronous HTTP request processing order

A **typical** path for `POST /api/orders` accepting JSON and returning JSON:

~~~mermaid
flowchart TD
    A[HTTP Client] --> B[Servlet container]
    B --> C[Filter A: before chain]
    C --> D[Filter B: before chain]
    D --> E[DispatcherServlet]
    E --> F[HandlerMapping selects Controller]
    F --> G[HandlerInterceptor preHandle]
    G --> H[HandlerAdapter / ArgumentResolvers]
    H --> I[HttpMessageConverter.read: JSON to DTO]
    I --> J[Validation / Binding]
    J --> K[Controller + Service + DB]
    K --> L[ReturnValueHandler]
    L --> M[HttpMessageConverter.write: DTO to JSON]
    M --> N[HandlerInterceptor postHandle]
    N --> O[HandlerInterceptor afterCompletion]
    O --> P[Filter B: after chain]
    P --> Q[Filter A: after chain]
    Q --> R[HTTP Response]
~~~

The diagram illustrates a **successful, synchronous flow with a response body via `@ResponseBody`/`ResponseEntity`**. Variations exist:

- If no handler is found, the same handler execution chain does not run.
- A converter may not run if there is no request/response body or the argument does not use one.
- A filter or interceptor can reject the request before the controller.
- An exception can prevent `postHandle` from running, while `afterCompletion` still runs for appropriate interceptors.
- View rendering instead of a JSON response changes the detailed ordering around `postHandle`.
- Async requests involve multiple dispatches and callbacks unlike the synchronous flow.
- Security, CORS, error handling, or the servlet container can return a response before the controller is invoked.

### 3.1. From the filter perspective: entering and exiting like nested wrappers

When a servlet filter calls `chain.doFilter(request, response)`, the next call may pass through another filter, `DispatcherServlet`, and then the controller. Once `chain.doFilter` returns, the remaining code in the filter executes.

~~~text
Filter A: before
  Filter B: before
    DispatcherServlet
      Interceptor 1: preHandle
      Interceptor 2: preHandle
        Read JSON, validation, controller, write response
      Interceptor 2: postHandle
      Interceptor 1: postHandle
      Interceptor 2: afterCompletion
      Interceptor 1: afterCompletion
  Filter B: after
Filter A: after
~~~

The example above assumes two filters and two interceptors all match, every `preHandle` returns `true`, there is no async handling, and the response follows the normal MVC path.

**Specifically:** filters run in order A → B on the way in; on the way out, the code after `doFilter` typically runs B → A. For interceptors, `preHandle` runs in registration order, while `postHandle` and `afterCompletion` run in reverse order on a normal success path.

### 3.2. Do not confuse ordering with responsibility

- Filter A can read the `X-Request-Id` header before any handler runs.
- An interceptor can inspect `HandlerMethod` and observe annotations on the matched endpoint.
- A converter only transforms the body by media type; it does not need to know about a downstream Kafka listener.
- A service may write to the DB and emit an outbox event; that is business behavior needing its own assertions.

An ordering trace test cannot replace transaction or message delivery tests. Conversely, an order-creation API test may pass even if a trace header filter is misconfigured unless headers and correlation are asserted.

## 4. Servlet Filter: where does it live, what is it for?

A Servlet `Filter` belongs to the Servlet API. It is applied to requests according to filter registration and dispatcher types; it can be invoked **before** `DispatcherServlet` chooses a handler.

Common purposes:

- Reading, normalizing, or generating correlation/request IDs.
- Attaching/propagating headers, encoding, CORS, or security-related headers.
- Wrapping requests/responses for servlet-level observation or transformation.
- Tracking request duration and extracting shared metadata.
- Enforcing authentication/authorization through Spring Security filter infrastructure.
- Blocking an invalid request before it enters MVC.

A filter **should not** execute business transactions or arbitrarily consume the request body before Spring MVC reads it.

### 4.1. Example `OncePerRequestFilter` attaching a request ID

Spring provides `OncePerRequestFilter` to avoid duplicate filter execution within a matching request dispatch; note that async and error dispatches are controlled by dedicated hooks.

~~~java
package com.example.shop.http;

import java.io.IOException;
import java.util.UUID;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.web.filter.OncePerRequestFilter;

public class RequestIdFilter extends OncePerRequestFilter {

    public static final String ATTRIBUTE = "it.requestId";
    public static final String HEADER = "X-Request-Id";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String received = request.getHeader(HEADER);
        String requestId =
                (received == null || received.isBlank())
                    ? UUID.randomUUID().toString()
                    : received;

        request.setAttribute(ATTRIBUTE, requestId);
        response.setHeader(HEADER, requestId);

        try {
            chain.doFilter(request, response);
        } finally {
            // Record duration/logs or clear thread-local if the filter uses one.
            // Do not treat finally as proof the HTTP response body finished
            // in all async processing cases.
        }
    }
}
~~~

This example preserves the client-supplied ID for simplicity. In production, **validate the format, length, and trust boundary** of `X-Request-Id`; never use an arbitrary client-supplied ID as proof of user authentication, and prevent log injection via headers.

`OncePerRequestFilter` does not naively guarantee "called only once across all dispatcher types for the entire request." When async or error dispatches occur, check `shouldNotFilterAsyncDispatch()`, `shouldNotFilterErrorDispatch()`, and how the filter is mapped to dispatcher types.

### 4.2. Registering a filter and controlling order

An explicit approach in Spring Boot:

~~~java
package com.example.shop.http;

import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;

@Configuration(proxyBeanMethods = false)
class RequestFilterConfig {

    @Bean
    FilterRegistrationBean<RequestIdFilter> requestIdFilterRegistration() {
        FilterRegistrationBean<RequestIdFilter> registration =
                new FilterRegistrationBean<>();

        registration.setFilter(new RequestIdFilter());
        registration.addUrlPatterns("/api/*");
        registration.setOrder(Ordered.HIGHEST_PRECEDENCE + 20);
        return registration;
    }
}
~~~

This example uses **a single registration bean**; do not simultaneously annotate the same filter class with `@Component` in a way that causes duplicate registration. When using `@WebFilter` or `@Component`, understand the project's Servlet registration mechanism to avoid running the same filter twice unexpectedly.

The order of **Servlet filter registrations** can be set via `FilterRegistrationBean#setOrder` or related ordering mechanisms. This is separate from `HandlerInterceptor` or `HttpMessageConverter` ordering.

### 4.3. Notes on Spring Security

Spring Security on the Servlet stack is typically mounted into the filter chain via `DelegatingFilterProxy` and `FilterChainProxy`. Inside `SecurityFilterChain`, security filters have their own internal ordering.

Therefore:

- "RequestIdFilter has a lower order than another filter" must clarify whether it refers to **servlet-level registration order** or order **inside the security filter chain**.
- If a filter must run at a specific position relative to authentication/authorization, consider registering it in `HttpSecurity` using `addFilterBefore`/`addFilterAfter` against the appropriate filter rather than guessing from an outer servlet filter's order.
- A request rejected by Security with `401` or `403` may never reach MVC interceptors or controllers.
- To test security paths, run the real Security filter chain configuration in the test.

**Do not use `HandlerInterceptor` as the sole authorization layer.** It does not cover requests stopped before `DispatcherServlet`, nor does it replace full security mechanisms.

## 5. HandlerInterceptor: runs inside Spring MVC, after handler resolution

`HandlerInterceptor` belongs to the **Spring MVC handler execution chain**, not the Servlet filter chain. It typically provides three callbacks:

~~~java
public interface HandlerInterceptor {

    default boolean preHandle(
        HttpServletRequest request,
        HttpServletResponse response,
        Object handler) throws Exception {
        return true;
    }

    default void postHandle(
        HttpServletRequest request,
        HttpServletResponse response,
        Object handler,
        ModelAndView modelAndView) throws Exception {
    }

    default void afterCompletion(
        HttpServletRequest request,
        HttpServletResponse response,
        Object handler,
        Exception ex) throws Exception {
    }
}
~~~

### 5.1. `preHandle`

Invoked after Spring resolves the handler and before the handler is invoked. Suitable for:

- Recording metrics/logs per handler or annotation.
- Checking a condition dependent on `HandlerMethod`, provided it is not replacing Spring Security.
- Attaching handler-related metadata to request attributes.
- Short-circuiting the MVC chain by returning `false` and writing an appropriate response directly.

If `preHandle` returns `false`, Spring does not invoke the handler or subsequent interceptors. The `afterCompletion` method of the interceptor **itself** is generally not called when its own `preHandle` returned `false`; earlier interceptors whose `preHandle` returned `true` may still receive `afterCompletion` when chain cleanup triggers.

### 5.2. `postHandle`

Invoked after the handler executes successfully, **before view rendering** in a view-based MVC flow. However, with `@RestController`, `@ResponseBody`, or `ResponseEntity`, return-value handling may have already used `HttpMessageConverter` to write the response before `postHandle`.

Therefore:

- `postHandle` can observe handler outcomes or modify `ModelAndView` in view-based MVC flows.
- **Do not rely on `postHandle` to modify a JSON body or append final headers**: the response may already be written or committed.
- If the handler throws an exception, `postHandle` is normally skipped and Spring enters exception resolution.

To standardize JSON response bodies, use `ResponseBodyAdvice` or an appropriate return-value handler. To attach headers to every Servlet-level response, consider a filter before `chain.doFilter`.

### 5.3. `afterCompletion`

Invoked when synchronous request processing finishes for interceptors whose `preHandle` succeeded. Commonly used to:

- Clean up ThreadLocal/trace context set by the interceptor.
- Record duration or processing outcome.
- Release resources tied to the MVC handler.

The `Exception ex` argument **is not complete proof** of whether the response failed or succeeded: an exception may be handled by `HandlerExceptionResolver` and rendered as an HTTP response while `ex` arrives as `null` in the callback. When verifying status/body, assert directly on the response/result in tests.

### 5.4. Example interceptor consuming the request ID created by the filter

~~~java
package com.example.shop.http;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.stereotype.Component;
import org.springframework.web.method.HandlerMethod;
import org.springframework.web.servlet.HandlerInterceptor;
import org.springframework.web.servlet.ModelAndView;

@Component
public class RequestTraceInterceptor implements HandlerInterceptor {

    @Override
    public boolean preHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) {

        Object requestId =
                request.getAttribute(RequestIdFilter.ATTRIBUTE);

        // Record trace per handler when needed.
        if (handler instanceof HandlerMethod method) {
            String action = method.getMethod().getName();
            // log.debug("requestId={} action={}", requestId, action);
        }

        return true;
    }

    @Override
    public void postHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler,
            ModelAndView modelAndView) {

        // Observe/log only; do not assume JSON has not been written yet.
    }

    @Override
    public void afterCompletion(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler,
            Exception exception) {

        // Clean up interceptor-attached metadata if any.
    }
}
~~~

This concise example keeps logging commented out to focus on callbacks. In production, you can use SLF4J and MDC, but you must clean up state along the right lifecycle—especially during async dispatches—so traces never leak onto another request on the thread pool.

### 5.5. Registering with `WebMvcConfigurer`

~~~java
package com.example.shop.http;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration(proxyBeanMethods = false)
class MvcInterceptorConfig implements WebMvcConfigurer {

    private final RequestTraceInterceptor requestTrace;

    MvcInterceptorConfig(RequestTraceInterceptor requestTrace) {
        this.requestTrace = requestTrace;
    }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(requestTrace)
                .addPathPatterns("/api/**")
                .order(10);
    }
}
~~~

Here `order(10)` governs ordering **within the interceptor registry**, not filter order. With multiple interceptors, `preHandle` follows order, whereas `postHandle`/`afterCompletion` typically run in reverse.

Path patterns also depend on `HandlerMapping` and path-matching configuration. Do not assume an interceptor on `/api/**` runs for every Actuator endpoint, static resource, or request bypassing the matching MVC handler mapping.

## 6. HttpMessageConverter: transforms bodies, does not replace controllers

Spring MVC uses `HttpMessageConverter` to **read** HTTP request bodies and **write** HTTP response bodies according to types and content negotiation. For example, in a REST API:

~~~http
POST /api/orders HTTP/1.1
Content-Type: application/json
Accept: application/json

{"clientOrderId":"6fe...","sku":"BOOK-001","quantity":2}
~~~

When a controller declares `@RequestBody CreateOrderRequest`, Spring MVC typically uses an argument resolver that delegates to an appropriate converter to deserialize JSON into a Java object. In Spring Boot with Jackson, that is usually the Jackson JSON message converter.

When a controller returns `ResponseEntity<OrderCreatedResponse>`, a return-value handler processes the response and chooses a suitable converter to serialize the body into JSON.

### 6.1. Two directions of conversion

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant D as DispatcherServlet
    participant A as HandlerAdapter/Resolvers
    participant M as HttpMessageConverter
    participant V as Validation
    participant H as Controller

    C->>D: POST /api/orders, JSON bytes
    D->>A: Invoke selected handler
    A->>M: read(request body, Content-Type, target type)
    M-->>A: CreateOrderRequest
    A->>V: @Valid on DTO
    V-->>A: Valid
    A->>H: create(request)
    H-->>A: ResponseEntity<OrderCreatedResponse>
    A->>M: write(response object, negotiated media type)
    M-->>C: 201 + JSON bytes
~~~

**Do not confuse responsibilities:** converters do not decide whether `sku` is sellable, whether an order exists, or whether a payment is valid. Those decisions belong to validation/business/service layers. Converters determine how to read and write HTTP representations for specific Java types.

### 6.2. `Content-Type` and `Accept` work differently

| Header | Applies to | Meaning |
| --- | --- | --- |
| `Content-Type: application/json` | Request body | Client sends a JSON-typed body; server finds a converter **able to read** this type |
| `Accept: application/json` | Response | Client accepts JSON; server picks a converter **able to write** the response per negotiation |
| `Content-Type: text/plain` | Request body | If handler expects a JSON DTO and no matching converter exists, it may return `415 Unsupported Media Type` |
| `Accept: application/xml` | Response | If no converter can write XML and no compatible media type exists, it may return `406 Not Acceptable` |

Do not assume every `406` or `415` is a controller bug. They can arise before the handler method runs or during return-value handling.

### 6.3. Status codes and where they originate

| Response | Possible cause | Component to inspect |
| --- | --- | --- |
| `400 Bad Request` | Malformed JSON, conversion failure, validation/binding failure | Converter, argument resolver, validator, exception resolver |
| `401 Unauthorized` | Unauthenticated | Spring Security filter chain |
| `403 Forbidden` | Authenticated but lacking permission, CSRF, or other policy | Security filters/authorization |
| `404 Not Found` | No matching handler/resource, or business not-found | Handler mapping or controller/service |
| `405 Method Not Allowed` | Path matches but HTTP method is not supported | Handler mapping |
| `406 Not Acceptable` | Cannot produce a response matching `Accept` | Content negotiation/converters |
| `415 Unsupported Media Type` | Cannot consume `Content-Type`/body | Handler mapping/argument conversion |
| `500 Internal Server Error` | Unhandled exception or infrastructure failure | Controller/service/converter/exception resolution |

This table lists common causes, not strict one-to-one rules. An application with custom `@ExceptionHandler` or error mappings may return different statuses. Integration tests must check **the application's own contract**, not merely assumed framework defaults.

## 7. Full-flow example: filter → interceptor → converter → controller

### 7.1. Illustrated API contract

Assume an ordering service uses:

- `POST /api/orders` receiving a JSON body with `clientOrderId`, `sku`, and `quantity`.
- `RequestIdFilter` reading or generating `X-Request-Id`, setting the request attribute and response header.
- `RequestTraceInterceptor` registered on `/api/**`.
- Jackson reading JSON into a Java record, and Jakarta Validation validating fields.
- Controller calling a real `OrderService`; the service persists the order in PostgreSQL.
- Controller returning HTTP `201` with JSON containing `orderId`, `clientOrderId`, and `requestId`.

### 7.2. Request/response DTOs

~~~java
package com.example.shop.ordering;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

public record CreateOrderRequest(
        @NotBlank String clientOrderId,
        @NotBlank String sku,
        @Min(1) int quantity) {
}

public record OrderCreatedResponse(
        String orderId,
        String clientOrderId,
        String requestId) {
}
~~~

Requirements: the project has Spring MVC, Jackson, and a Bean Validation provider (typically via `spring-boot-starter-validation` in Spring Boot 3.x). `@Valid` on the controller parameter activates validation in this example.

### 7.3. REST controller calling a real service

~~~java
package com.example.shop.ordering;

import com.example.shop.http.RequestIdFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<OrderCreatedResponse> create(
            @Valid @RequestBody CreateOrderRequest request,
            HttpServletRequest servletRequest) {

        String orderId = service.createOrder(
                request.clientOrderId(),
                request.sku(),
                request.quantity());

        String requestId = (String) servletRequest.getAttribute(
                RequestIdFilter.ATTRIBUTE);

        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new OrderCreatedResponse(
                        orderId,
                        request.clientOrderId(),
                        requestId));
    }
}
~~~

`OrderService` is a hypothetical project application service with contract `String createOrder(String clientOrderId, String sku, int quantity)`; this snippet focuses on the HTTP/MVC path and does not define full persistence logic. In a full Spring Boot integration test, the real `OrderService` bean and datasource must exist.

### 7.4. Expected observable sequence

For a valid request:

~~~text
1. RequestIdFilter before chain:
     reads/generates X-Request-Id, sets request attribute
2. RequestTraceInterceptor.preHandle:
     sees the selected handler and request attribute
3. Spring MVC argument resolver + JSON converter:
     reads bytes → CreateOrderRequest
4. Bean Validation:
     @NotBlank/@Min pass
5. OrderController.create:
     calls OrderService → PostgreSQL
6. Return-value handling:
     picks JSON converter, serializes OrderCreatedResponse
7. RequestTraceInterceptor.postHandle:
     note body may already have been written
8. RequestTraceInterceptor.afterCompletion
9. RequestIdFilter after chain (if post-chain logic exists)
10. Response returns to client
~~~

This represents the synchronous happy path; application filters, Security/CORS, and custom resolvers can add steps or reject the request earlier.

## 8. Order verification: do not assert only the HTTP status

### 8.1. Why asserting only status 201 is insufficient

An API can return `201` even when:

- `X-Request-Id` is not echoed as contracted.
- The interceptor was not registered on the intended path.
- A custom converter deserialized the request body into the wrong type.
- The controller used another test's ID or failed to persist the order to the database.
- A filter ran twice or failed to run on error dispatch.

Combine **HTTP contract assertions**, suitable observation points, and—when needed—DB/messaging assertions.

### 8.2. MockMvc testing with a full Spring context

The example assumes the components in section 7 are registered and the service creates real orders:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderHttpPipelineIT {

    @Autowired MockMvc mvc;

    @Test
    void propagatesRequestIdAndConvertsJson() throws Exception {
        String clientOrderId = UUID.randomUUID().toString();
        String requestId = "it-" + UUID.randomUUID();

        mvc.perform(post("/api/orders")
                .header("X-Request-Id", requestId)
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "clientOrderId": "%s",
                      "sku": "BOOK-001",
                      "quantity": 2
                    }
                    """.formatted(clientOrderId)))
            .andExpect(status().isCreated())
            .andExpect(header().string("X-Request-Id", requestId))
            .andExpect(jsonPath("$.clientOrderId")
                    .value(clientOrderId))
            .andExpect(jsonPath("$.requestId")
                    .value(requestId))
            .andExpect(jsonPath("$.orderId").isNotEmpty());
    }
}
~~~

**Conditions for the example:** `OrderService` and required DB/service dependencies work, Spring Security permits or authenticates the test request properly, the request ID filter is configured, and Jackson/Validation are on the classpath.

`MockMvc` simulates Servlet requests/responses and invokes Spring MVC test infrastructure; with `@SpringBootTest` + `@AutoConfigureMockMvc`, filters present in the application context are included per configuration, with `addFilters=true` by default. This is **not a real HTTP socket**.

### 8.3. Verifying exact ordering with a test event recorder

If ordering itself is the behavior under test, you can create a test-infrastructure recorder (simplified):

~~~java
public class PipelineEvents {

    private final java.util.List<String> events =
            new java.util.ArrayList<>();

    public void add(String name) {
        events.add(name);
    }

    public java.util.List<String> snapshot() {
        return java.util.List.copyOf(events);
    }
}
~~~

In a sequentially executed test, hooks in filters, interceptors, and body advice can record events:

~~~text
filter-before
interceptor-pre
converter-read        (commonly observed via RequestBodyAdvice)
controller
converter-write       (commonly observed via ResponseBodyAdvice)
interceptor-post
interceptor-complete
filter-after
~~~

Do not claim `RequestBodyAdvice` and `ResponseBodyAdvice` are the converter itself; advice runs around the converter's read/write phases. To test converter internals specifically, use an instrumented converter or check media types and body output directly.

**Important:** a recorder is mutable state. If kept as a singleton in the context while multiple requests/tests run in parallel, use a thread-safe recorder **and** partition by correlation ID, or inject a test/request-scoped recorder so events from different requests never mix. Tests checking only status/headers/body may not need a recorder.

### 8.4. Ordering tests should assert key milestones

A less brittle alternative to asserting every internal framework step is observing:

- The filter provided the request ID before the controller read the attribute.
- Interceptor `preHandle` ran for the selected path.
- The controller was invoked only when JSON was valid and validation passed.
- The response body has the expected JSON shape/media type.
- On security errors, the controller was never invoked.
- `postHandle` was not relied upon to alter the body after serialization.

Assert the entire sequence only when **that ordering is genuinely a contract you must preserve**. If the framework inserts an internal interceptor without changing external behavior, tests should not break over unrelated details.

## 9. Testing JSON errors, validation, and content negotiation

### 9.1. Malformed JSON: controller not yet invoked

~~~java
@Test
void rejectsMalformedJson() throws Exception {
    mvc.perform(post("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\": "))
        .andExpect(status().isBadRequest());
}
~~~

Under typical Spring MVC/exception resolver configuration, the converter cannot read the JSON and an `HttpMessageNotReadableException` is translated to HTTP `400`. The controller method is never called. Filters entered the request, and `preHandle` usually ran because a handler matched, yet `postHandle` may be skipped due to the exception during argument resolution.

If the app has a custom `@RestControllerAdvice`, the error body may be serialized as JSON per the error contract. Tests should assert that contract rather than inferring solely from status.

### 9.2. Validation: deserialized, not yet inside service

~~~java
@Test
void rejectsInvalidQuantity() throws Exception {
    mvc.perform(post("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "clientOrderId": "it-invalid-quantity",
                  "sku": "BOOK-001",
                  "quantity": 0
                }
                """))
        .andExpect(status().isBadRequest());
}
~~~

For `@Valid @RequestBody`, the JSON converter can deserialize the DTO, then Bean Validation catches the `@Min(1)` violation and Spring MVC can return `400` via exception resolution. To prove no order was created, add a DB check by ID or verify the service was not called in an appropriately mocked slice test.

### 9.3. Unsupported `Content-Type`

~~~java
@Test
void rejectsPlainTextForJsonDto() throws Exception {
    mvc.perform(post("/api/orders")
            .contentType(MediaType.TEXT_PLAIN)
            .content("not-a-json-dto"))
        .andExpect(status().isUnsupportedMediaType());
}
~~~

Expecting `415` fits when the handler expects a DTO and no converter can read `text/plain` into that type. If the project registers a custom converter supporting it, adjust expectations to the real contract.

### 9.4. Incompatible `Accept`

~~~java
@Test
void rejectsUnsupportedResponseRepresentation() throws Exception {
    mvc.perform(post("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_XML)
            .content("""
                {
                  "clientOrderId": "it-xml-probe",
                  "sku": "BOOK-001",
                  "quantity": 1
                }
                """))
        .andExpect(status().isNotAcceptable());
}
~~~

This snippet **is only meaningful if the app supports JSON but has no XML converter or fallback content negotiation**. Moreover, the handler may **already have executed side effects** before Spring discovers it cannot serialize the response as XML. Therefore, do not trigger a real order with a fixed ID like above without controlled cleanup; generate a unique ID, verify/clean up by ID, or use a read-only endpoint for negative content-negotiation tests.

Academic point: a `406` error can occur **after the controller has already run**, not always before business logic. API/service design must proactively guard transactions and idempotency per contract rather than assuming response serialization always succeeds.

## 10. Exception resolution and callback ordering

### 10.1. When a controller throws an exception

In the success flow, `postHandle` is called; in the error flow, Spring MVC delegates to `HandlerExceptionResolver` implementations such as:

- `ExceptionHandlerExceptionResolver` handling `@ExceptionHandler` on controllers/advice.
- `ResponseStatusExceptionResolver` handling status exceptions and annotations.
- `DefaultHandlerExceptionResolver` handling many standard framework exceptions and statuses.

Once an error is handled by a resolver and a response is produced, outer filters still execute their post-`chain.doFilter` code. Interceptor `afterCompletion` can run for cleanup, yet **never assume `postHandle` runs after every exception**.

~~~mermaid
flowchart TD
    A[DispatcherServlet] --> B[Interceptor preHandle]
    B --> C[Argument conversion / Controller]
    C --> D{Exception thrown?}
    D -- No --> E[Return value + converter.write]
    E --> F[Interceptor postHandle]
    F --> G[afterCompletion]
    D -- Yes --> H[HandlerExceptionResolver]
    H --> I{Exception handled?}
    I -- Yes --> J[Error response created/serialized]
    J --> G
    I -- No --> K[Exception propagates / container error]
    K --> L[Servlet ERROR dispatch may occur]
~~~

This diagram is an overview; errors inside a filter, handler mapping, or an interceptor itself can take different branches. Do not use this diagram to infer that all callbacks always run in every scenario.

### 10.2. `@RestControllerAdvice` example

~~~java
package com.example.shop.http;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OrderErrorAdvice {

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ErrorBody> notFound(OrderNotFoundException ex) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ErrorBody("ORDER_NOT_FOUND", ex.getMessage()));
    }

    record ErrorBody(String code, String message) {}
}
~~~

`OrderNotFoundException` is a hypothetical business exception; it can be a custom class. For applications using `ProblemDetail`/RFC 9457 error representations, apply that error contract instead of `ErrorBody`.

The path here typically involves the controller throwing the exception, the resolver finding the advice, the advice building the error body, the converter writing JSON, and outer filters finishing. Tests should assert `404` and `$.code = ORDER_NOT_FOUND` when that is the official contract.

### 10.3. `ResponseBodyAdvice` vs. `HandlerInterceptor.postHandle`

To attach metadata to bodies of selected endpoints, `ResponseBodyAdvice` provides the `beforeBodyWrite` callback before the message converter writes the result:

~~~java
@RestControllerAdvice
class ResponseEnvelopeAdvice implements ResponseBodyAdvice<Object> {

    @Override
    public boolean supports(
            MethodParameter returnType,
            Class<? extends HttpMessageConverter<?>> converterType) {
        return false; // Safe example: body transformation not enabled by default.
    }

    @Override
    public Object beforeBodyWrite(
            Object body,
            MethodParameter returnType,
            MediaType selectedContentType,
            Class<? extends HttpMessageConverter<?>> selectedConverterType,
            ServerHttpRequest request,
            ServerHttpResponse response) {
        return body;
    }
}
~~~

This is an **API skeleton illustration** to distinguish lifecycles and requires appropriate Spring MVC/HTTP imports. `supports=false` is chosen intentionally so it does not unexpectedly alter the app's JSON contract. If enabling an envelope, account for body types, `StringHttpMessageConverter`, streaming responses, already-selected `Content-Type`, and contract boundaries.

Never use interceptor `postHandle` to rewrite JSON via string manipulation after a converter has written the response; that easily corrupts response length, encoding, or streams.

## 11. Reading the request body in a filter: the InputStream consumption trap

### 11.1. A body can normally be read only once from the stream

Wrong filter example:

~~~java
String rawBody = new String(
        request.getInputStream().readAllBytes(),
        java.nio.charset.StandardCharsets.UTF_8);

chain.doFilter(request, response);
~~~

After the filter drains the request `InputStream`, the `@RequestBody` converter has no remaining data to deserialize. The result is `400`, empty body, or another failure depending on controller/framework.

**Avoid** reading the body before MVC solely for filter logging. For logging, evaluate body size limits, redaction, privacy, performance, and compliance; never log passwords/tokens/PII in CI.

### 11.2. `ContentCachingRequestWrapper` is not an arbitrary replay wrapper

Spring's `ContentCachingRequestWrapper` **caches data as it is read**. It does not read the body upfront, nor does it **by default provide a fresh InputStream for parsers to re-read from the beginning** arbitrarily. If you want to log bytes consumed by MVC, wrap the request before `chain.doFilter` and read cached content afterward; understand when the body gets read, async responses, and size limits.

Skeleton example:

~~~java
ContentCachingRequestWrapper wrapped =
        new ContentCachingRequestWrapper(request, 8 * 1024);

try {
    chain.doFilter(wrapped, response);
} finally {
    byte[] consumed = wrapped.getContentAsByteArray();
    // Data may be empty if the body was never read.
    // If used for observability, enforce redaction and size limits.
}
~~~

Do not treat this snippet as a complete production logging strategy; also account for async, sensitive data, binary uploads, and response/error dispatches.

### 11.3. When transforming the request body is truly necessary

If business requirements demand decrypting, decompressing, or verifying a body signature, you may need a custom servlet request wrapper that buffers bytes within a bound and exposes a fresh `ServletInputStream` with accurate semantics. This is complex infrastructure with security/DoS risks if bodies are huge. Prefer standard argument resolvers, request advice, or endpoint-specific logic when they solve the requirement with fewer side effects.

## 12. Async processing and `ERROR` dispatch

### 12.1. Async processing changes the callback timeline

Spring MVC supports asynchronous handling, e.g., controllers returning `Callable`, `DeferredResult`, or streaming responses. In such cases, the controller starting execution **does not mean** the HTTP response is complete before the initial dispatch exits.

Key differences:

- The initial Servlet filter invocation can return while async work continues running.
- Ordinary `HandlerInterceptor`s may not receive `postHandle`/`afterCompletion` during the initial dispatch of an async request.
- `AsyncHandlerInterceptor#afterConcurrentHandlingStarted` enables handling when the controller transitions to concurrent execution.
- Once the async result completes, the Servlet container may redispatch the request; the interceptor chain can run during the async dispatch and then receive completion callbacks under corresponding semantics.
- `OncePerRequestFilter` provides mechanisms to opt in/out of async/error dispatches; do not treat the first thread's execution as the entire request lifecycle.

### 12.2. Never use ThreadLocal/MDC without cleanup

If a filter/interceptor populates an MDC request ID, ensure proper cleanup or propagation:

~~~text
Request thread #1:
  setup MDC
  start async
  cleanup state thread #1

Worker thread:
  if tracing is needed, propagate context explicitly
  execute async logic
  cleanup state worker thread

Async dispatch thread:
  restore/derive trace if needed
  serialize response
  cleanup state
~~~

Do not rely on the initial dispatch filter's `finally` block to measure total duration for async responses; that may measure only dispatch handoff time, not completion time.

### 12.3. Error dispatch is a separate flow

When an exception escapes MVC unhandled, the servlet container may perform an `ERROR` dispatch to an error endpoint such as `/error` depending on configuration. Some filters may run again during the `ERROR` dispatch if registration and hooks allow it.

When tests show a filter logging twice for a failed request, check dispatcher types, `shouldNotFilterErrorDispatch`, and error handling before jumping to duplicate filter registration. Conversely, if a filter actually was auto-registered twice, inspect the real beans and registrations.

## 13. Impact of CORS and Spring Security on processing order

### 13.1. Preflight requests can be handled before the controller

Browsers may send CORS preflight requests:

~~~http
OPTIONS /api/orders HTTP/1.1
Origin: https://client.example
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
~~~

Depending on CORS configuration in filters, Spring MVC, or Security, preflight can be handled early **without invoking the POST controller**. Do not assert that `OrderController.create()` must run for a preflight. Some paths may be handled by Spring MVC's handler mapping/CORS processor; others can be blocked by Security earlier if CORS is not integrated properly.

### 13.2. Security can return 401/403 before MVC

If the API uses Spring Security:

- An authentication/authorization filter can stop the request before `DispatcherServlet`.
- `HandlerInterceptor.preHandle` cannot replace security enforcement.
- In MockMvc, disabling servlet filters removes part of your security evidence.
- Tests using `@WithMockUser` simulate authentication but do not verify the full flow of extracting a JWT from the network. To test the real JWT filter, send an Authorization header and configure an appropriate security chain/issuer setup.

Tests must verify the intended boundary: if the requirement is "requests without a token are rejected by the security filter chain," do not strip `SecurityFilterChain` just to pass API tests.

### 13.3. Do not guess CORS and security ordering

Preflight requests usually omit credentials/tokens carried by main requests. If Security runs before CORS improperly, preflight can be rejected. Configure CORS inside Security/the filter chain per your stack's recommendations; test `OPTIONS` and actual `POST` separately.

## 14. How MockMvc, `@WebMvcTest`, and a real HTTP server differ

### 14.1. `MockMvc` tests Spring MVC without opening a socket

`MockMvc` simulates servlet requests/responses and runs MVC infrastructure. It is suitable for checking:

- Routing, HTTP methods, and statuses.
- `Content-Type`/`Accept` and conversions.
- Bean Validation and exception advice.
- Header/filter/interceptor behavior **if registered in the test setup**.
- Controller/service/DB behavior when using a full Spring Boot test context with a real datasource.

However, `MockMvc` does not test TCP/TLS networking, container-specific behavior of an embedded server, reverse proxies, or deployment topology.

### 14.2. `@WebMvcTest` is an MVC slice

~~~java
@WebMvcTest(OrderController.class)
class OrderControllerMvcTest {

    @Autowired MockMvc mvc;

    @MockitoBean
    OrderService service;

    // Verifies the MVC contract within a scoped context.
}
~~~

`@MockitoBean` exists in Spring Framework 6.2+/compatible Spring Boot versions; older projects may use `@MockBean`. Examples require appropriate imports. The MVC slice usually loads only MVC components without starting databases or all services. Which filters, interceptors, advice, and security rules are present depends on slice scanning/config and imported classes.

**Warning:** `@WebMvcTest` is not the right tool to prove `OrderService` committed data to PostgreSQL or a Kafka producer succeeded.

### 14.3. `@SpringBootTest` + `@AutoConfigureMockMvc`

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderFullMvcIT {
    @Autowired MockMvc mvc;
}
~~~

This loads a broader application context and can use real services, repositories, and Testcontainers datasources. Still, HTTP requests pass through MockMvc, not a real socket.

Do not accidentally add:

~~~java
@AutoConfigureMockMvc(addFilters = false)
~~~

when the test must prove Servlet filters or the Spring Security filter chain executed. Depending on test config, disabling filters lets requests pass without hitting the logic you meant to verify.

### 14.4. `MockMvcBuilders.standaloneSetup` requires explicit registration

With manual setup:

~~~java
MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new OrderController(orderService))
        .addFilters(new RequestIdFilter())
        .addInterceptors(new RequestTraceInterceptor())
        .build();
~~~

This skeleton highlights **manual registration**: standalone setup does not automatically load full Spring Boot configuration, security filters, or custom Jackson modules. When integration tests need a pipeline closer to the real app, prefer `webAppContextSetup` with appropriate config or `@SpringBootTest` + `@AutoConfigureMockMvc`.

### 14.5. When must you run a real HTTP server?

If requirements cover socket behavior, the real servlet container, TLS, reverse proxies, deployed filters, forwarded headers, or runtime networking, consider:

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderHttpSocketIT {

    @LocalServerPort
    int port;

    @Autowired
    TestRestTemplate rest;

    @Test
    void servesRequestOverHttpSocket() {
        // Send request to the app listening on a random port.
        // Assert HTTP status, headers, content type, and body.
    }
}
~~~

This example requires importing `org.springframework.boot.test.web.server.LocalServerPort`, `org.springframework.boot.test.web.client.TestRestTemplate`, and Spring Boot test/JUnit. It is a skeleton to distinguish scope; concrete API requests and fixtures must be added. `RANDOM_PORT` runs a real server, yet does not automatically test production reverse proxies or TLS unless those are present in the test environment.

**Sensible balance:** use MockMvc for fast feedback on MVC contracts, and a targeted set of real HTTP socket tests for risks requiring container/network semantics.

## 15. Practice HTTP + PostgreSQL Testcontainers: proving multiple layers

### 15.1. Why a green HTTP pipeline still does not guarantee DB correctness

In the controller example in section 7, `201` and the JSON contract show that filter/MVC/converters work, yet proving the service wrote to a real database requires querying the exact row created by the request.

Scenario goal:

> `POST /api/orders` with a unique ID must return `201`, echo the request ID, serialize JSON accurately, and persist exactly one order in PostgreSQL.

With an app having PostgreSQL Testcontainers configured via `@ServiceConnection` or `@DynamicPropertySource`:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderApiDatabaseIT {

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    void passesHttpPipelineAndPersistsOrder() throws Exception {
        String clientOrderId = UUID.randomUUID().toString();
        String trace = "it-" + UUID.randomUUID();

        mvc.perform(post("/api/orders")
                .header("X-Request-Id", trace)
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "clientOrderId": "%s",
                      "sku": "BOOK-001",
                      "quantity": 1
                    }
                    """.formatted(clientOrderId)))
            .andExpect(status().isCreated())
            .andExpect(header().string("X-Request-Id", trace))
            .andExpect(jsonPath("$.requestId").value(trace))
            .andExpect(jsonPath("$.clientOrderId")
                    .value(clientOrderId));

        Integer count = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM orders
            WHERE client_order_id = ?
            """,
            Integer.class,
            clientOrderId);

        assertThat(count).isEqualTo(1);
    }
}
~~~

This example is the body of an illustrative JUnit class requiring imports and the infrastructure/schema/service described earlier. Specifically:

- Do not claim real DB testing if the datasource still points to H2/in-memory.
- Do not blindly add `@Transactional` to the test if you want to verify committed data from the controller/service's application transaction.
- If the request processes asynchronously, wait for the business outcome with a deadline before querying.
- Query by the unique `clientOrderId` to avoid false passes from other tests' data.
- Clean up by ownership; never `TRUNCATE` shared tables while tests run in parallel.

### 15.2. When behavior also involves Kafka/outbox

A fuller test can:

1. Send the HTTP request through filters/interceptors/converters.
2. Assert the database row and outbox event matching the unique ID.
3. Trigger the real outbox publisher.
4. Read a Kafka record matching topic/key/event ID.
5. Assert consumer or downstream effects via ID-scoped polling.

Do not force Kafka into every filter/interceptor test just because the system uses Kafka. Split into HTTP pipeline tests, transaction/outbox tests, and messaging tests so failures are easy to localize. When a full flow is genuinely needed, use real infrastructure and correlation IDs to trace every boundary.

## 16. Symptom-based diagnostic table

| Symptom | Suspect component | How to verify |
| --- | --- | --- |
| `X-Request-Id` missing on response | Unregistered filter, path mismatch, or header logic | Check `FilterRegistrationBean`, MockMvc `addFilters`, request/response headers |
| Filter logs twice on failed request | `ERROR` dispatch or duplicate registration | Inspect `DispatcherType` and filter registration mechanism |
| Interceptor does not run on 401 | Security blocks before MVC | Check Spring Security filter chain and authorization |
| `preHandle` runs, controller does not | Validation/converter error or another `preHandle` returned false | Check handler mapping, exception type, interceptor order |
| `postHandle` skips on malformed JSON | Exception during argument conversion | Check `HandlerExceptionResolver`/`afterCompletion` |
| `postHandle` cannot edit JSON | Body written by converter before callback | Use `ResponseBodyAdvice` or appropriate return-value handling |
| Controller receives null/missing DTO fields | Converter/JSON naming/binding differs from contract | Assert raw request, Content-Type, Jackson config, validation |
| Request returns `415` | No converter reads media type / handler `consumes` mismatch | Check Content-Type, converters, `@PostMapping(consumes=...)` |
| Response returns `406` | No converter writes client-accepted representation | Check `Accept`, `produces`, converter list |
| API returns 200 with broken UTF-8 body | Wrong encoding/serialization/header handling | Check charset, actual bytes, response headers |
| `MockMvc` passes, HTTP socket test fails | Different server/filter/forwarded header/TLS behavior | Use `RANDOM_PORT` and real client |
| Empty body reaches `@RequestBody` | Filter read request InputStream before converter | Use wrapper or move logging point |
| Async request logs finish too early | Filter measures initial dispatch rather than completion | Use async-aware instrumentation |
| DB query passes due to old data | Assertion does not filter by test ID | Generate unique IDs, query/clean up by ID |
| CI fails only in full suite | Mutable state, context cache, container lifecycle | Inspect filter chain logs, Spring cache, Testcontainers, fixtures |

## 17. Anti-patterns to avoid

### 17.1. Using a Filter for business transactions

Filters lack full service contract awareness, do not naturally manage business transactions, and may apply to every endpoint including health/error. Keep transactions in the service/application layer; filters handle servlet-level cross-cutting concerns.

### 17.2. Using an Interceptor for security instead of `SecurityFilterChain`

Interceptors do not cover requests stopped by filters or flows that never reach handler mapping. Authorization belongs in Spring Security and proper protective mechanisms; interceptors only support MVC-specific metadata/observation when needed.

### 17.3. Relying on `postHandle` to modify JSON responses

For `@ResponseBody`/`ResponseEntity`, the converter may already have written the body by the time `postHandle` runs. Use `ResponseBodyAdvice` or design response DTOs/serializers properly before the write step.

### 17.4. Reading the request body twice without a proper wrapper

Servlet input streams are not arbitrarily replayable buffers. Logging filters must not break `@RequestBody` conversion. Be extra careful with large file uploads or sensitive data.

### 17.5. Guessing Filter order by class name

Filter order is a registration parameter; the security chain has its own ordering; dispatcher types affect how many times a filter runs. Test ordering against real scenarios and inspect configuration.

### 17.6. Running MockMvc with all filters disabled

`@AutoConfigureMockMvc(addFilters=false)` simplifies certain tests but invalidates scope when the test is meant to guard security, CORS, or request ID filters.

### 17.7. Assuming HTTP 201 proves DB/Kafka

A good response does not prove transactions, outbox writes, or message delivery. Query/probe by unique ID at critical boundaries or test each seam separately.

### 17.8. Rigidly asserting callback order across all async/error paths

Exceptions and async processing can prevent `postHandle` from running on the initial dispatch; error dispatches may invoke filters again. Assert only expectations matching the specific scenario's semantics.

## 18. Practical exercises

### Exercise 1 — Predict log ordering

Two filters A and B share the same URL mapping with A ordered before B; two interceptors X and Y are ordered X before Y. Every `preHandle` returns `true` and the synchronous handler succeeds, returning `ResponseEntity` JSON.

**Task:** write the order of filter `before`/`after` logs and interceptor `pre`/`post`/`complete` logs. Does the converter write JSON before or after `postHandle`?

**Hint:** filter A-before, B-before; interceptor X-pre, Y-pre; controller and conversion; Y-post, X-post; Y-complete, X-complete; B-after, A-after. With a direct response body, the converter may write before interceptor post callbacks.

### Exercise 2 — Interceptor returns false

Interceptor X runs before Y. X.`preHandle` returns `true`; Y.`preHandle` returns `false` and writes HTTP 403 directly.

**Task:** does the controller run? Which `postHandle` callbacks run? How do `afterCompletion` callbacks of X and Y behave?

**Hint:** the handler is not invoked; `postHandle` does not run for the aborted chain; X's `afterCompletion` can run for cleanup, whereas Y never completed `preHandle` returning `true`, so `afterCompletion` is normally not called for Y itself per standard chain logic.

### Exercise 3 — HTTP 400 before controller runs

A test sends body `{"quantity":0}` to a `@Valid @RequestBody` endpoint whose DTO has `@NotBlank sku` and `@Min(1) quantity`.

**Task:** which converters, validation, controllers, and interceptors may have executed? Write matching MockMvc assertions.

**Hint:** a handler matched, `preHandle` may have run, the converter read the JSON, and validation failed before the controller/service; the exception resolver produced 400; `postHandle` likely did not run. Assert status, error contract, and absence of a test DB row.

### Exercise 4 — Debugging a lost request body

A Servlet Filter calls `request.getInputStream().readAllBytes()` to log before `chain.doFilter`. The controller reports a missing required request body.

**Task:** identify the problem and propose a production-safe fix.

**Hint:** the filter consumed the stream. Do not read the body upfront; consider `ContentCachingRequestWrapper` to observe bytes after downstream reads, with redaction and size limits, or a specialized replay wrapper if body transformation is genuinely required.

### Exercise 5 — MockMvc test passes, production returns 401

A test uses `@AutoConfigureMockMvc(addFilters=false)` and sends an unauthenticated request. Production uses Spring Security.

**Task:** why does the test still pass? How do you test both authentication and business status?

**Hint:** servlet security filters were excluded from the test. Enable filters and configure test authentication accordingly; add a no-token case expecting 401 and a valid-token case reaching the controller.

### Exercise 6 — Distinguishing `406` and `415`

An endpoint accepts a JSON DTO and returns JSON, with no XML converter registered.

**Task:** predict the outcome when sending `Content-Type: text/plain`, and when sending valid JSON with `Accept: application/xml`. Could the controller have run in each case?

**Hint:** `415` occurs when no converter can read the request body. With `406` during response serialization, side effects may already have executed before the converter discovers it cannot write XML. Design test cleanup and business/idempotency protections accordingly.

### Exercise 7 — Extending to real integration tests

An application persists orders and outbox rows in PostgreSQL, then an outbox publisher sends to Kafka. A filter attaches a request ID and the controller returns JSON.

**Task:** propose a low-duplication test suite providing sufficient evidence for filters/headers, transactions/outbox, and Kafka delivery.

**Hint:** one MVC HTTP contract test; one PostgreSQL IT through API/service asserting order/outbox post-commit plus a rollback negative path; one Kafka IT asserting exact event key/payload/delivery. Use unique correlation IDs and fixtures per scenario, avoiding enabling Kafka for every test.

## 19. Checklist when reviewing an HTTP/Spring MVC test

- [ ] Confirms the application runs Servlet Spring MVC, not confused with WebFlux.
- [ ] Understands requests traverse servlet filters before reaching DispatcherServlet/handlers.
- [ ] Filter registration, URL patterns, and dispatcher types are checked, not just class names.
- [ ] Spring Security filter order is understood separately from Servlet filter order.
- [ ] Interceptors are registered via HandlerMapping/WebMvcConfigurer with proper paths and order.
- [ ] `preHandle`, `postHandle`, and `afterCompletion` are used at the right lifecycle points.
- [ ] Does not rely on `postHandle` to modify JSON after conversion.
- [ ] `Content-Type` and `Accept` are tested separately when required by the API contract.
- [ ] JSON conversion and Bean Validation are treated as distinct steps.
- [ ] Malformed JSON/invalid DTOs do not accidentally trigger business side effects.
- [ ] Error handling asserts status and body rather than inferring callbacks from HTTP status.
- [ ] Any filter reading bodies uses an appropriate wrapper, size limits, and redaction.
- [ ] Async and `ERROR` dispatches are accounted for if used by the app.
- [ ] CORS preflight and Security `401/403` have dedicated tests when needed.
- [ ] `MockMvc` keeps real filters enabled when testing filters or security.
- [ ] Tests truly needing sockets/TLS/containers use a real HTTP server instead of MockMvc alone.
- [ ] When DB/messaging evidence is needed, Testcontainers or real dependencies are wired.
- [ ] Fixtures use unique IDs; queries and cleanup target only test-owned resources.
- [ ] Spring context cache and container lifecycles never leave a stale datasource.
- [ ] Logs/correlation IDs and test reports help CI diagnose the exact failing layer.

## 20. Conclusion

**Servlet Filters, Spring MVC HandlerInterceptors, and HttpMessageConverters operate at three distinct points in the HTTP request pipeline.** Filters wrap processing at the Servlet layer; interceptors observe/control the MVC-selected handler; converters transform bodies by Java type and media type during argument/return-value handling. Callback order varies across synchronous paths, exceptions, Security, CORS, and async dispatches.

For REST controllers returning `@ResponseBody` or `ResponseEntity`, do not assume `postHandle` can edit JSON after the controller: the body has often already been serialized before that callback. Likewise, a request rejected by Security may never enter MVC interceptors, and filters may run again during `ERROR` dispatches.

Good integration tests choose the right observation points: **MockMvc** for MVC/filter/converter contracts with proper infrastructure registered, **real HTTP servers** for socket/container behavior, and **Testcontainers + isolated fixtures/transactions** to prove the API genuinely interacts with PostgreSQL, Kafka, or external services. Understanding the exact processing order helps tests catch bugs at the right layer, avoid false passes, and remain stable in CI.
