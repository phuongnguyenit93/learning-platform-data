# Using Middleware, Filters, Interceptors, and Decorators According to Their Responsibilities

A request in an application often requires multiple operations alongside core business logic: authentication, logging, timing, attaching correlation IDs, checking access permissions, error handling, or caching. Copying these operations into every controller and service duplicates code and leads to inconsistent rule enforcement across endpoints. Dumping all of them into a single component makes that component hard to understand and hard to test.

Middleware, filters, interceptors, and decorators are common mechanisms for organizing cross-cutting concerns. They share the idea of wrapping behavior around a main flow, yet they differ in placement, contract, and scope. Picking the right mechanism keeps a layered architecture clean: HTTP concerns stay near the HTTP boundary, MVC hooks work only with the handler lifecycle, and additional behavior around an application service can be encapsulated in a decorator.

In the SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED module, the goal is learning how to organize software using layered architecture. This lesson uses Java and Spring for illustration while explaining middleware as a general pipeline concept. Not every application needs all four mechanisms; choose based on the interception point and actual responsibility.

## 1. Cross-Cutting Concerns and Processing Pipelines

A cross-cutting concern affects multiple components or use cases even though it is not core business logic. Examples:

- Logging and generating correlation IDs to trace a request across components.
- Timing, collecting metrics, and tracing.
- Authenticating identity and checking access permissions.
- Enforcing CORS, rate limiting, or normalizing HTTP headers.
- Translating exceptions into responses per the communication contract.
- Caching results, retrying, or recording audits around a specific service.

These concerns do not share the same scope. CORS and HTTP headers belong at the communication boundary; endpoint-level permission checks can belong in the security filter chain; caching query results belongs to a service's behavior; meanwhile, a rule like "customers may not order above the allowed quantity" remains business logic.

A pipeline organizes multiple processing steps into a chain. Each step can run work before passing control to the next step and run work after the next step returns. A step can also reject the request and short-circuit the chain early.

~~~mermaid
flowchart LR
    R["Request"] --> M["Middleware / Filter chain"]
    M --> I["MVC Interceptor"]
    I --> C["Controller"]
    C --> S["Application service"]
    S --> D["Domain / ports"]
    D --> O["Response"]
    O --> I
    I --> M
    M --> X["Client"]
~~~

This diagram outlines the inbound and outbound ordering. In Spring MVC, servlet filters wrap `DispatcherServlet`; `HandlerInterceptor` is invoked within the MVC handler lifecycle; decorators wrap a specific collaborating object and do not necessarily appear as an HTTP step. The diagram does not imply every concern should be implemented at all points.

## 2. Middleware — Pipeline Concept at the Processing Boundary

Middleware is a component sitting in a pipeline that receives a request or message context, executes pre/post processing, and delegates to the next component. Middleware can:

- Enrich context, such as adding a correlation ID.
- Evaluate conditions and reject processing.
- Measure elapsed time before and after the next step.
- Catch errors at a shared boundary and normalize outcomes.
- Forward the request to the next step in the pipeline.

Middleware is an architectural concept rather than the name of a single Java API. In Java Servlet web applications, `Filter` commonly acts as middleware for HTTP requests. Other frameworks have their own middleware pipelines; in message-driven applications, consumer middleware can wrap message receipt and handling.

Conceptual pipeline example:

~~~java
public interface Middleware {
    Response invoke(Request request, Next next);
}

@FunctionalInterface
public interface Next {
    Response handle(Request request);
}
~~~

A timing middleware can call the next step and record duration:

~~~java
public class TimingMiddleware implements Middleware {
    private final Metrics metrics;

    public TimingMiddleware(Metrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public Response invoke(Request request, Next next) {
        long started = System.nanoTime();
        try {
            return next.handle(request);
        } finally {
            metrics.record(
                "request.duration",
                System.nanoTime() - started
            );
        }
    }
}
~~~

This is an illustrative model, not Spring's standard middleware API. The key idea is that middleware wraps a next step and can perform work in both directions of the pipeline.

Middleware ordering matters. For instance, a request ID must be established before logging steps need to record it; an outer error-handling middleware can catch errors thrown by inner steps. Changing order can alter log data or error-handling scope. Declare ordering explicitly and test early rejection, exceptions, and normal requests.

## 3. Filter — Intervening at the Servlet/HTTP Boundary

In Java Servlets, a `Filter` receives `HttpServletRequest` and `HttpServletResponse` before and after the target servlet. A filter can modify headers, inspect requests, log, attach information to request context, or block requests before they reach `DispatcherServlet`.

Spring Boot applications can use `OncePerRequestFilter` to create a filter that normally runs once per appropriate dispatch. The following example creates a request correlation ID, puts it into MDC for logging, and returns it in the response:

~~~java
@Component
public class RequestIdFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain)
            throws ServletException, IOException {

        String requestId = UUID.randomUUID().toString();
        MDC.put("requestId", requestId);
        response.setHeader("X-Request-Id", requestId);

        try {
            filterChain.doFilter(request, response);
        } finally {
            MDC.remove("requestId");
        }
    }
}
~~~

The `finally` block is critical. Servlet containers typically reuse threads; failing to clear MDC values can cause a subsequent request to log with the previous request's request ID. In systems accepting gateway-supplied request IDs, validate format and length before use; never blindly trust arbitrary client headers.

A filter can terminate the chain without calling `filterChain.doFilter`, such as when a request fails an HTTP-boundary condition. It can also wrap request/response streams to read or transform bodies, though reading bodies requires careful handling of single-read streams and payload size limits.

### 3.1. What is a Filter well-suited for?

Filters fit processing that does not need to know the specific MVC controller or handler:

- Attaching request IDs, boundary logging, general metrics.
- Normalizing headers or handling CORS.
- Enforcing HTTP-level rules prior to entering MVC.
- Wrapping request/response or blocking requests under general conditions.
- Security filter chains for authentication and authorization at the security boundary.

With Spring Security, configure dedicated security filters inside `SecurityFilterChain`. Do not write a custom simple filter to replace the framework's entire authentication, session management, CSRF, exception translation, and authorization machinery.

Filters should not execute business rules such as checking inventory, calculating prices, or deciding whether an order is accepted. Filters should also not access repositories to invoke use cases on behalf of controllers; doing so pushes business logic into the HTTP boundary and obscures control flow.

## 4. Interceptor — Hook in the MVC Handler Lifecycle

Spring MVC provides `HandlerInterceptor` to intervene around handler execution after `DispatcherServlet` has resolved a matching handler. An interceptor knows handler metadata and has access to request/response, making it suited for MVC lifecycle processing.

Three primary hooks:

- `preHandle` runs before the handler. Returning `false` stops the handler from being invoked; the interceptor must complete the response itself if blocking.
- `postHandle` runs after the handler succeeds but before view rendering. For REST responses written via `HttpMessageConverter`, this point should not be treated as a general hook to modify an already serialized response body.
- `afterCompletion` runs after request processing finishes, including when an exception goes through the MVC lifecycle; useful for context cleanup or recording final results.

Example interceptor recording handler start time and elapsed duration:

~~~java
@Component
public class HandlerTimingInterceptor implements HandlerInterceptor {
    private static final String START_ATTR = "handlerStartedAt";

    @Override
    public boolean preHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) {
        request.setAttribute(START_ATTR, System.nanoTime());
        return true;
    }

    @Override
    public void afterCompletion(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler,
            Exception ex) {
        Object value = request.getAttribute(START_ATTR);
        if (value instanceof Long started) {
            long elapsed = System.nanoTime() - started;
            // Send elapsed, status, and handler kind to metrics.
        }
    }
}
~~~

Register the interceptor with MVC:

~~~java
@Configuration
public class WebMvcConfiguration implements WebMvcConfigurer {
    private final HandlerTimingInterceptor timingInterceptor;

    public WebMvcConfiguration(HandlerTimingInterceptor timingInterceptor) {
        this.timingInterceptor = timingInterceptor;
    }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(timingInterceptor)
            .addPathPatterns("/api/**")
            .excludePathPatterns("/api/health");
    }
}
~~~

### 4.1. What is an Interceptor well-suited for?

Interceptors are useful when a concern depends on the MVC handler:

- Recording the handler type or endpoint being invoked.
- Attaching metadata for per-handler auditing or metrics.
- Checking a communication condition tied to a group of endpoints.
- Measuring timing specifically for handler execution.

Interceptors do not replace filters for all concerns. For instance, filters can run before `DispatcherServlet` and cover non-MVC-controller resources; interceptors only participate once MVC has selected a handler. For authentication and authorization, Spring Security's filter chain is usually a better fit. Interceptors are also not the right place for business transactions or complex resource-ownership checks; leave those to application services or proper security authorization.

With asynchronous processing, async dispatches, and multiple dispatches, hook lifecycles differ from simple synchronous requests. If metrics must cover full duration including async completion, understand the Servlet async lifecycle and configure interceptors/filters accordingly rather than assuming `afterCompletion` always marks final completion of background work.

## 5. Decorator — Adding Behavior Around an Abstraction

Decorator is a structural design pattern: an object implements the same interface as the wrapped object, holds a reference to it, and adds behavior before/after delegating calls. Unlike filters/interceptors tied to the HTTP/MVC lifecycle, a decorator wraps a specific dependency. It can be used in web apps, background jobs, or unit tests without an HTTP request.

Suppose the application has a port for querying product details:

~~~java
public interface ProductCatalog {
    Optional<Product> findBySku(String sku);
}

public class JpaProductCatalog implements ProductCatalog {
    private final ProductJpaRepository repository;

    public JpaProductCatalog(ProductJpaRepository repository) {
        this.repository = repository;
    }

    @Override
    public Optional<Product> findBySku(String sku) {
        return repository.findBySku(sku).map(ProductEntity::toDomain);
    }
}
~~~

You can add a timing decorator without modifying the JPA class:

~~~java
public class TimingProductCatalog implements ProductCatalog {
    private final ProductCatalog delegate;
    private final Metrics metrics;

    public TimingProductCatalog(ProductCatalog delegate, Metrics metrics) {
        this.delegate = delegate;
        this.metrics = metrics;
    }

    @Override
    public Optional<Product> findBySku(String sku) {
        long started = System.nanoTime();
        try {
            return delegate.findBySku(sku);
        } finally {
            metrics.record(
                "catalog.lookup.duration",
                System.nanoTime() - started
            );
        }
    }
}
~~~

The decorator implements the same `ProductCatalog` interface, so clients do not need to know whether they are calling `JpaProductCatalog` or `TimingProductCatalog`. Multiple decorators can be stacked:

~~~java
ProductCatalog catalog =
    new TimingProductCatalog(
        new CachingProductCatalog(
            new JpaProductCatalog(repository),
            cache
        ),
        metrics
    );
~~~

In this composition, caching checks before calling the adapter; timing measures the total duration used by inner decorators. Reversing the order changes both the measured duration scope and what work gets cached. Thus, decorator ordering is a meaningful design decision.

Decorators suit caching, metrics, auditing, policy-governed retries, or logging around a service. They can also wrap dependencies with fakes in tests. Decorators must not turn into a place for new business logic or silently alter contract semantics.

### 5.1. Assembling decorators

In Spring, decorators can be wired explicitly in configuration:

~~~java
@Configuration
public class CatalogConfiguration {

    @Bean
    ProductCatalog productCatalog(
            JpaProductCatalog jpaCatalog,
            Metrics metrics) {
        return new TimingProductCatalog(jpaCatalog, metrics);
    }
}
~~~

This is a simplified composition example. Ensure only one eligible `ProductCatalog` bean exists for injection, or use explicit qualifiers/`@Primary`. If you both component-scan the adapter as `ProductCatalog` and declare a decorator bean of the same type without a selection rule, Spring may report multiple candidate beans. Another approach is instantiating the inner implementation inside the configuration and exposing only the decorator as a bean.

## 6. Comparing the Four Mechanisms

| Mechanism | Interception Point | Available Context | Suitable Examples |
|---|---|---|---|
| Middleware | A step in a general pipeline | Request/message and next step | Timing, generic error handling, adding metadata |
| Servlet Filter | Servlet boundary before/after servlet | HttpServletRequest/Response, FilterChain | Request ID, headers, CORS, security chain |
| Spring MVC HandlerInterceptor | Handler lifecycle after MVC routing | Handler, request/response, MVC hooks | Per-endpoint metrics, per-handler metadata |
| Decorator | Around an interface-based dependency | Contract of the wrapped service | Caching, metrics, auditing, or retries around repository/service |

Middleware is a broad concept; Filter is a concrete Servlet mechanism that can serve as HTTP middleware. HandlerInterceptor is a Spring MVC hook. Decorator is a design pattern applied to a collaborating object. All of them can coexist in one application, yet they are not mechanically interchangeable.

## 7. Choosing the Right Place by Responsibility

When adding a concern, start by asking what it needs to know:

- If it only needs the HTTP request and must run before MVC selects a handler, consider a Filter.
- If it needs to know which MVC handler is invoked and hook into the handler lifecycle, consider a HandlerInterceptor.
- If it needs to wrap a service by its Java contract to add caching, metrics, or auditing everywhere that service is used, consider a Decorator.
- If the concern belongs to a framework's general pipeline or message processing, use the middleware mechanism provided by that framework.
- If it is a business rule, place it in the domain layer or application service according to ownership; never turn it into a filter merely because you want it applied across multiple endpoints.

For example, request IDs usually belong in a filter because they are needed before controllers run and across all request logs. Per-controller-type metrics fit an interceptor. Caching catalog lookups fits a `ProductCatalog` decorator because that service may be called from HTTP controllers, background jobs, or message consumers.

## 8. Ordering, Scope, and Lifecycle

Flow-wrapping mechanisms are sensitive to ordering and scope:

- Filters have an ordering in the servlet filter chain. Outer filters wrap the full execution duration of inner filters and `DispatcherServlet`.
- Interceptors are registered in MVC configuration and can apply by path patterns or exclusions. Multiple interceptors follow corresponding `preHandle` and exit-hook ordering.
- Decorators follow composition order. The outermost layer receives calls first and can handle results or exceptions from inner layers.
- Middleware pipeline order is governed by framework or application configuration.

Test both success paths and failure paths. When a downstream step throws an exception, `finally` blocks can still clean up context and record metrics. When a step rejects a request, downstream steps are skipped. For thread-bound contexts such as MDC, always clean up in `finally`; for asynchronous tasks, propagate context explicitly rather than assuming thread-locals follow automatically.

Avoid executing a concern multiple times unintentionally. For example, if both a filter and an interceptor write a full access log entry, each request produces two duplicate records. If both a decorator and a service retry, call counts multiply. Designate one owner per behavior and clarify which concerns only observe versus which may block or retry.

## 9. Common Mistakes

- **Putting business logic into Filters:** A filter queries the database to check stock or calculate fees. This gives the HTTP layer business policy and makes reuse from other callers difficult.
- **Using Interceptors instead of Spring Security:** Rolling your own token or permission checks in an interceptor can miss resources, async dispatches, or non-MVC entry points. Use security filter chains and proper authorization mechanisms.
- **Using Interceptors to edit all response bodies:** `postHandle` is not a general hook for modifying already-serialized REST bodies. Use `HttpMessageConverter`, `ResponseBodyAdvice`, or a purposeful abstraction if body transformation is genuinely needed.
- **Letting a Filter read the request body without stream handling:** The controller may fail to read the body afterward. If re-reading is required, use proper wrapper/caching mechanisms with size limits.
- **Decorators altering contracts:** Caches returning overly stale data or retrying non-idempotent operations can corrupt outcomes. Added behavior must respect interface semantics.
- **Ambiguous bean wiring:** Multiple implementations or decorators of the same type without selection rules cause startup failures or wrong bean injection.
- **Failing to clean up context:** MDC or `ThreadLocal` lingers after a request and leaks into another request on the same thread.
- **Building a monolithic interceptor:** Packing logging, auth, transactions, caching, auditing, and business validation into one class causes changes in one concern to impact everything else.

## 10. Testing Cross-Cutting Concerns

Tests should verify the right interception point and scope:

| Component | How to Test | What to Verify |
|---|---|---|
| Filter | Mock request/response and FilterChain or use Servlet integration test | Headers set, chain invoked properly, context cleaned even on exception |
| HandlerInterceptor | Run MVC test with matching handlers | `preHandle`, `afterCompletion`, and path exclusions behave properly |
| Decorator | Unit test with fake/mock delegate | Delegate invoked properly, results/exceptions preserved, metrics/cache/audit honor contract |
| Middleware pipeline | Test chain of multiple middlewares | Execution order, short-circuiting, error handling, and `finally` work properly |
| Full application integration | Send request through Spring test context | Filters, interceptors, controllers, and services wire properly without unintended duplicate processing |

Do not merely assert that a method was called. Test important edge cases: blocked requests, delegates throwing exceptions, committed responses, async dispatches, cache hits/misses, or multiple requests on the same thread pool. For security concerns, test both allowed and denied cases across relevant paths and HTTP methods.

## 11. Checklist Before Adding a Mechanism

Before writing a filter, interceptor, middleware, or decorator, answer:

1. Does this concern belong to the HTTP boundary, MVC lifecycle, general pipeline, or a specific service?
2. Does it need to know the request, handler, or only a Java interface?
3. May it block flow, modify data, retry, or only observe?
4. Does execution order relative to other steps affect the outcome?
5. How are context and resources cleaned up upon exceptions or async dispatches?
6. Is there any risk of duplicate handling, amplified retries, or altering contract semantics?
7. Are there tests for success paths, failure paths, and short-circuit cases?

Middleware, filters, interceptors, and decorators all help separate cross-cutting concerns from core logic, yet each has its own interception point. Placing handling at the right point keeps code understandable, testable, and lets layers in a layered architecture focus on the responsibilities they own.
