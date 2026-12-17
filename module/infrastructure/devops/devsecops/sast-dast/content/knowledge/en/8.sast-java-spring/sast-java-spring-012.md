# Analyzing Asynchronous Code, Reactive Code, and Custom Abstractions

## 1. Lesson Objectives and DevSecOps Context

In **Java and Spring** applications, a request may travel from a controller through services, executors, callbacks, **Reactor Mono/Flux** streams, repositories, and internal libraries before performing a sensitive operation. User-supplied data does not become trustworthy simply because it hopped to another thread, was wrapped in a **CompletableFuture**, or passed through an abstraction named **SafeQuery**.

Within the **DEVSECOPS_SAST_DAST** module, we need to understand how **SAST** tools like **Semgrep** and **CodeQL** trace source code paths, detect source-to-sink flows, interpret results, and recognize false positives. Afterward, **DAST** such as **OWASP ZAP** and integration tests verify live application behavior in authorized environments. This lesson belongs to the **SAST Java and Spring** chapter and focuses on challenges introduced by asynchronous execution, reactive pipelines, and custom APIs.

After this lesson, you will be able to:

1. Identify **sources, propagation, sanitizers, and sinks** in Spring MVC, Spring WebFlux, and background tasks.
2. Explain the impact of **@Async**, **CompletableFuture**, **Executor**, **Mono/Flux**, **flatMap**, **map**, **publishOn**, and **subscribeOn** on reading traces.
3. Understand limits of **interprocedural, cross-file, callback, context, and cross-process** analysis; never conclude safety solely because tools stay silent.
4. Distinguish validation, SQL parameterization, output encoding, and authorization—especially when security context crosses asynchronous boundaries.
5. Inspect custom wrappers, repository abstractions, adapters, publishers, and taint models to reduce false positives/false negatives.
6. Design verification via unit/integration tests, staging DAST, and CI/CD quality controls.

**Scope:** Code snippets are strictly for learning inside a controlled lab application. Verify exact APIs/syntax against your active Spring, Java, Semgrep, and CodeQL versions; do not assume every engine supports every callback or library model.

## 2. Why Does Asynchronous Code Complicate Analysis?

Consider a simple synchronous flow:

~~~text
HTTP request
    -> controller reads query parameter
    -> service receives String
    -> repository builds SQL statement
    -> database executes
~~~

A taint engine can identify the **source** in the request, trace through variables/calls, and hit the **sink** in the SQL call. In asynchronous systems, the path can turn into:

~~~text
HTTP request
    -> controller
    -> CompletableFuture / @Async / Reactor publisher
    -> lambda or callback executed later
    -> custom query adapter
    -> repository
    -> SQL / HTTP client / file / log
~~~

These handoffs introduce:

- **Flow through callbacks:** values captured inside lambdas, submitted to schedulers/executors, or passed across operator chains.
- **Flow through objects/collections:** values wrapped in records, DTOs, Optionals, Futures, Monos, Fluxes, or messages.
- **Flow through libraries:** Spring Data, Reactor, R2DBC, WebClient, and adapter layers modeled to varying degrees by engines.
- **Conditional flows:** error branches, fallbacks, retries, cancellations, and operators altering feasible paths.
- **Process boundaries:** a producer enqueues a message and a consumer in another service reads it; local codebase analysis may not bridge both sides.
- **Security context:** principal, tenant, or transaction state does not automatically follow `ThreadLocal` across thread switches.

**Taint tracking and execution flow are not the same concept.** Data can reach a sink through a callback even if the sink executes on a different thread; a tool can trace that path when it models the API/call graph. Conversely, SAST may lose track when lacking library models, missing source code, or analyzing too narrow a scope.

~~~mermaid
flowchart LR
    S["HTTP input: source"] --> C["Controller"]
    C --> F["Future / Mono / event"]
    F --> L["Callback / lambda"]
    L --> W["Custom wrapper"]
    W --> K{"Appropriate controls?"}
    K -->|No| X["SQL / HTTP / file: sink"]
    K -->|Yes| Y["Bound query / allowlist / authorization"]
~~~

## 3. Four Core Concepts Applied to Java/Spring

| Concept | Java/Spring Example | What SAST Readers Should Ask |
| --- | --- | --- |
| **Source** | **@RequestParam**, **@PathVariable**, **@RequestBody**, **ServerRequest**, message consumers, gRPC requests | Who controls the data? Is it truly supplied by a client or low-trust origin? |
| **Propagation** | Assignments, DTO creation, **thenApply**, **flatMap**, constructors, wrappers, serialization | Which values continue onward? Are fields/types changed, captured in lambdas, or passed via callbacks? |
| **Sanitizer / guard** | SQL bind parameters, context-right encoding, allowlists, permission checks | Which **specific sink** does this control protect, and under what conditions? |
| **Sink** | **JdbcTemplate**, **DatabaseClient.sql**, **ProcessBuilder**, **WebClient** calling user-selected URLs, file APIs, HTML responses | Which argument can turn data into syntax or access out-of-scope resources? |

Example:

~~~java
String input = request.getParameter("name");      // Source
String normalized = input == null ? "" : input.trim(); // Propagation
String sql = "SELECT * FROM items WHERE name = '" + normalized + "'";
jdbcTemplate.queryForList(sql);                   // SQL sink
~~~

**trim() is not a sanitizer for SQL injection.** Remediation requires parameterized queries; if a valid input ID belongs to someone else, separate **authorization** is also required. Never treat class names like **SanitizedInput** or **TrustedSql** as proof of safety if the implementation is flawed.

## 4. Spring MVC with @Async: Paths Persist Across Thread Handoffs

### 4.1. Unsafe Example

Suppose a Spring MVC controller offloads a query to an asynchronous service:

~~~java
@RestController
@RequestMapping("/reports")
public class ReportController {
    private final ReportService reportService;

    public ReportController(ReportService reportService) {
        this.reportService = reportService;
    }

    @GetMapping
    public CompletableFuture<List<Map<String, Object>>> search(
            @RequestParam String name) {
        return reportService.searchAsync(name);
    }
}
~~~

~~~java
@Service
public class ReportService {
    private final JdbcTemplate jdbcTemplate;

    public ReportService(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Async("reportExecutor")
    public CompletableFuture<List<Map<String, Object>>> searchAsync(
            String rawName) {
        String sql = "SELECT id, name FROM reports WHERE name = '"
                + rawName + "'";
        List<Map<String, Object>> rows = jdbcTemplate.queryForList(sql);
        return CompletableFuture.completedFuture(rows);
    }
}
~~~

Assuming **@EnableAsync** is active with a **reportExecutor** configured, calls through the bean proxy execute **@Async** asynchronously. **@Async does not protect data automatically**; SQL is still concatenated from the user parameter. When reading an alert:

~~~text
@RequestParam name (source)
    -> ReportController.search(name)
    -> ReportService.searchAsync(rawName)
    -> string concatenation
    -> JdbcTemplate.queryForList(sql) (sink)
~~~

Two noteworthy points during review:

1. Under default proxy-based AOP, calling **an @Async method from another method on the same object (self-invocation)** typically bypasses the proxy and does not run asynchronously as intended. **That is an execution-mechanics bug, not something that removes the injection flaw.**
2. If the service immediately returns a **CompletableFuture** while SQL runs on an executor thread, observable timing and context can differ. Inspect both executor configuration and how exceptions propagate to callers.

### 4.2. Version Mitigating SQL Injection Risk

~~~java
@Async("reportExecutor")
public CompletableFuture<List<Map<String, Object>>> searchAsync(
        String rawName) {
    if (rawName.length() > 100) {
        throw new IllegalArgumentException("name too long");
    }

    String sql = "SELECT id, name FROM reports WHERE name = ?";
    List<Map<String, Object>> rows =
            jdbcTemplate.queryForList(sql, rawName);
    return CompletableFuture.completedFuture(rows);
}
~~~

**Bound parameters** pass separately from SQL syntax; input stays data. Length checks enforce business/resource limits without replacing parameterization. Production apps also need proper **null/validation error handling** so sensitive stack traces never leak to clients.

**SAST alerts remain valuable** when tracing a controller source to service string concatenation, even inside **@Async** methods. An alert-free scan does not prove safety; verify whether engines/rules trace across async calls and JdbcTemplate.

## 5. CompletableFuture: thenApply, thenCompose, and Executors

**CompletableFuture** passes values through multiple stages. Inspect each stage as propagation or a sink depending on internal logic.

~~~java
@GetMapping("/items")
public CompletableFuture<List<Item>> search(
        @RequestParam String keyword) {
    return CompletableFuture
            .supplyAsync(() -> keyword, queryExecutor)
            .thenApply(String::trim)
            .thenCompose(itemService::findByKeywordAsync)
            .exceptionally(error -> List.of());
}
~~~

Interpretation:

| API / Form | General Meaning | SAST Perspective |
| --- | --- | --- |
| **supplyAsync(supplier, executor)** | Runs supplier on given executor | Untrusted value captured/returned through stage |
| **thenApply(fn)** | Transforms prior stage result | If input is tainted, output generally stays tainted |
| **thenCompose(fn)** | Calls function returning CompletionStage and flattens nested stage | Must inspect called service code, not stop at Future type |
| **thenApplyAsync/thenComposeAsync** | Schedules async callback | Switching executors is not a sanitizer |
| **handle/exceptionally** | Handles result or error | Introduces fallback paths; does not make data safe |
| **allOf/anyOf** | Combines multiple futures | Inspect data/exceptions across all branches |
| **join/get** | Blocks for result; may throw | Blocking risk; does not sanitize values |

**thenApply** does not inherently spawn a new thread: dependent stages may run on whichever thread completed the previous stage or the registering thread, depending on timing. **thenApplyAsync** may fall back to a default executor if unspecified, yet executor choice is an operational concern; it neither confirms nor refutes a source-to-sink path.

When callbacks reference outer-scope variables, values are **captured**:

~~~java
String userInput = keyword; // source
return CompletableFuture.supplyAsync(
        () -> repository.findByNameUnsafe(userInput),
        queryExecutor
);
~~~

Engines must connect **userInput** into the lambda body. If **findByNameUnsafe** sits in another library or lacks source code, weak rules lose the trail. Reviewers must trace manually to the **sink** and verify whether queries are parameterized.

### 5.1. Do Not Treat Error Branches as Proof of Safety

~~~java
return service.lookupAsync(input)
        .exceptionally(error -> fallbackResult());
~~~

Returning a fallback value can mask that the sink already executed before throwing an exception. Similarly, on request timeout or client cancellation, background async tasks may already have performed writes. During DAST verification, check side effects, logs, and async outcomes rather than HTTP status alone.

## 6. Spring WebFlux and Reactor: Mono/Flux Does Not Mean Sanitized Data

### 6.1. Reading a Reactive Pipeline

In Spring WebFlux, **Mono** represents a stream of at most one value; **Flux** emits zero or more values. For many **cold** publishers, actual work starts only upon **subscription**. However, not all publishers are cold, and poorly written code can trigger work eagerly while constructing the publisher.

~~~java
@GetMapping("/products")
public Flux<Product> search(@RequestParam String q) {
    return productService.search(q)
            .map(productMapper::toResponse)
            .filter(Product::isVisible);
}
~~~

If **productService.search(q)** builds SQL via string concatenation on `q`, having **map** and **filter** in the pipeline does not eliminate SQL injection. Those operators process returned results; they do not validate input prior to repository query construction.

~~~mermaid
flowchart TD
    A["@RequestParam q"] --> B["Service builds Mono/Flux"]
    B --> C["flatMap / map / filter"]
    C --> D["Custom repository"]
    D --> E["DatabaseClient.sql"]
    F["Subscription in WebFlux runtime"] -.-> B
    E --> G["Response / error signal"]
~~~

The diagram depicts general data relationships and does not imply **every operator** always executes before queries. Inspect where publishers are created, operator chains, and real execution timing to tell when sources hit sinks.

### 6.2. Unsafe R2DBC SQL Example

~~~java
@Repository
public class ProductRepository {
    private final DatabaseClient databaseClient;

    public ProductRepository(DatabaseClient databaseClient) {
        this.databaseClient = databaseClient;
    }

    public Flux<Product> searchUnsafe(String keyword) {
        String sql =
                "SELECT id, name FROM products WHERE name LIKE '%"
                + keyword + "%'";
        return databaseClient.sql(sql)
                .map((row, metadata) -> new Product(
                        row.get("id", Long.class),
                        row.get("name", String.class)))
                .all();
    }
}
~~~

Taint flow to identify:

~~~text
HTTP q
  -> WebFlux controller
  -> ProductRepository.searchUnsafe(keyword)
  -> SQL string concatenation
  -> DatabaseClient.sql(sql)                 [SQL sink]
  -> Flux<Product>
~~~

The hazard occurs in **how the SQL string is built**. Returning **Flux<Product>** guarantees no input validation, and calling **.all()** does not replace parameterization.

### 6.3. Parameterized Queries with DatabaseClient

~~~java
public Flux<Product> searchSafe(String keyword) {
    if (keyword == null || keyword.length() > 100) {
        return Flux.error(new IllegalArgumentException("invalid keyword"));
    }

    return databaseClient
            .sql("SELECT id, name FROM products WHERE name LIKE :pattern")
            .bind("pattern", "%" + keyword + "%")
            .map((row, metadata) -> new Product(
                    row.get("id", Long.class),
                    row.get("name", String.class)))
            .all();
}
~~~

With Spring **DatabaseClient** supporting named parameters, **:pattern** is a data-bound placeholder; use compatible drivers/binding APIs. For **column names, table names, or sort directions**, SQL placeholders generally cannot substitute identifiers; pick from permitted constant sets. Note that concatenating **%** here merely builds the LIKE pattern value without injecting characters into SQL syntax.

**Good SAST** must distinguish the **sql(...)** SQL-syntax argument from **bind(...)** data parameters. Rules flagging any input touching **DatabaseClient** create false positives on properly bound queries.

## 7. Operators, Schedulers, and Common Misconceptions

| Operator / Mechanism | What to Understand | Security Analysis Mistake |
| --- | --- | --- |
| **map** | Transforms elements synchronously | Assuming map sanitizes input |
| **flatMap** | Maps elements to inner publishers and merges results | Missing sources/sinks inside callbacks or concurrent execution |
| **concatMap** | Processes inner publishers sequentially | Assuming sequential order removes business logic risks |
| **filter** | Drops elements failing predicate | Confusing output filtering with pre-sink input validation |
| **onErrorResume** | Switches to fallback publisher on error | Treating fallback as proof the sink did not execute |
| **retry** | Resubscribes on failure if publisher allows | Overlooking duplicate writes/charges/emails |
| **publishOn** | Switches downstream execution context to a Scheduler | Assuming thread switches make data trusted |
| **subscribeOn** | Affects subscription and upstream execution context | Ignoring sources running on another scheduler |
| **defer** | Defers publisher creation until subscribe | Assuming work outside defer is also deferred |
| **cache/share** | Reuses or multicasts signals with specific semantics | Missing cross-user/tenant data leaks from mis-scoped caching |
| **block** | Waits synchronously for result | Assuming block restores authorization or sanitizes data |

A **flatMap** example:

~~~java
Mono<String> raw = Mono.just(userProvidedUrl);

return raw
        .flatMap(url -> customFetchService.fetch(url))
        .map(response -> response.getBody());
~~~

If **customFetchService.fetch** uses **WebClient** to fetch arbitrary URLs without destination controls, this is a data flow toward an **SSRF-related sink**. Taint does not vanish inside **Mono.just** and **flatMap**. Still, confirming SSRF requires inspecting **scheme, host, DNS, target IPs, redirects, network, and wrapper policy**—reading the name **fetch** alone is insufficient.

### 7.1. Reactive Streams Are Lazy, Yet Side Effects Can Repeat

~~~java
Mono<Void> operation = Mono.defer(
        () -> paymentService.captureInTestSandbox(orderId)
);
~~~

With cold publishers like this, **resubscribing** can re-execute the operation. Adding **retry** to payment flows requires idempotency keys and duplicate-charge protection rather than blindly adding retries for resilience.

The example explicitly names **TestSandbox** to remind practitioners that side-effect testing belongs strictly in isolated/authorized sandboxes. DAST scans can inadvertently cause real effects on routes sending emails, charging payments, or enqueuing jobs.

### 7.2. Context and ThreadLocal Are Not the Same Mechanism

Imperative frameworks often rely on **ThreadLocal** for request/security state. Reactor uses subscription-attached **Context** to pass contextual data across thread hops; use proper framework integrations rather than assuming `ThreadLocal` keeps its value after **publishOn**, **subscribeOn**, or executor handoffs.

This distinction matters critically for **Spring Security**, MDC logging, trace IDs, and tenant context. Losing context can cause wrong-tenant queries, unattributed audits, or skipped authorization checks. Severity depends on the code and how missing context is handled.

## 8. Security Context and Authorization in Asynchronous Flows

### 8.1. A Valid Identifier Does Not Imply Access Permission

Suppose an API accepts a valid **orderId**:

~~~java
@GetMapping("/orders/{orderId}")
public Mono<Order> find(@PathVariable UUID orderId) {
    return orderRepository.findById(orderId);
}
~~~

Valid UUID format does not guarantee the caller may view the order. Querying solely by ID allows **BOLA/IDOR** even when all SQL is parameterized. That requires object-level authorization—never solved by escaping, encoding, or SQL sanitizers.

### 8.2. Fetching Principal from Reactive Security Context

In **Spring WebFlux with reactive Spring Security properly configured**:

~~~java
@GetMapping("/orders/{orderId}")
public Mono<Order> find(@PathVariable UUID orderId) {
    return ReactiveSecurityContextHolder.getContext()
            .switchIfEmpty(Mono.error(
                    new AccessDeniedException("No security context")))
            .flatMap(ctx -> {
                Authentication auth = ctx.getAuthentication();
                if (auth == null || !auth.isAuthenticated()
                        || auth instanceof AnonymousAuthenticationToken) {
                    return Mono.error(new AccessDeniedException("Not authenticated"));
                }
                return orderRepository.findByIdAndOwner(
                        orderId, auth.getName());
            })
            .switchIfEmpty(Mono.error(
                    new ResponseStatusException(HttpStatus.NOT_FOUND)));
}
~~~

This assumes **findByIdAndOwner** enforces owner constraints tied to server-verified identity and all access paths obey matching policies. In Spring Security, **anonymous authentication** can have **isAuthenticated()** set to true, so checking that flag alone is insufficient; explicitly reject anonymous tokens as illustrated or via **AuthenticationTrustResolver**. Real apps must also account for tenants, roles, shared permissions, **Authentication** subtypes, and HTTP error mapping. Code snippets illustrate logic, not full Spring Security configuration.

**Never do this:** accept **ownerId** from client query/body parameters and treat it as equivalent to the authenticated principal. Even with parameterized queries, callers can swap owner IDs unless server-side authorization checks them.

### 8.3. @Async and Security Context

In Spring code using thread-bound security contexts, **@Async/Executor** tasks may run on threads lacking the original request's security state. Use appropriate integrations such as **DelegatingSecurityContextAsyncTaskExecutor** or explicit propagation configs, verifying identity attaches accurately per task without leaking across tasks.

**SAST may flag** sensitive service calls missing nearby authorization checks; treat that as an alert to investigate rather than an immediate vulnerability verdict, since guards may live in interceptors, policy layers, or repositories. Conversely, controller annotations alone do not prove background tasks or alternate entry points share the same guards.

### 8.4. Scenarios Requiring Testing

| Scenario | What to Verify |
| --- | --- |
| User A requests reading A's order | Returns scoped data and audits exact user |
| User B requests A's ID | Returns no unauthorized data, including in callbacks/streams |
| Tasks running via @Async | Principal and tenant context propagate accurately when needed |
| Scheduler switches in Reactor | Authorization still uses the subscription's valid identity |
| Session/token expires mid-job | Appropriate auth/revocation policy applies |
| Retries or background jobs | Never reuse stale privileges; re-verify permissions when needed |
| Missing/invalid context | Fail closed; never default to admin or system privileges |

## 9. Custom Abstractions: Where Taint Easily Hides

Teams often build **Repository**, **Gateway**, **QueryBuilder**, **ExecutorWrapper**, **ResultMapper**, or **SecurityFacade** classes to avoid duplication. Good engineering design aside, SAST engines need to know which methods **propagate taint**, which **sanitize for the right context**, and which act as **sinks**.

### 9.1. Wrappers Changing Types Do Not Make Data Safe

~~~java
public record SqlFragment(String value) {}

public class CustomQueryBuilder {
    public SqlFragment byName(String input) {
        String rawSql =
                "SELECT id, name FROM customers WHERE name = '"
                + input + "'";
        return new SqlFragment(rawSql);
    }
}
~~~

~~~java
public Flux<Customer> lookup(String name) {
    SqlFragment fragment = queryBuilder.byName(name);
    return databaseClient.sql(fragment.value())
            .map(customerMapper::fromRow)
            .all();
}
~~~

Data path:

~~~text
HTTP query name
  -> CustomQueryBuilder.byName(name)
  -> SqlFragment.value
  -> DatabaseClient.sql(...)
  -> SQL sink
~~~

Type names like **SqlFragment** or **TrustedSql** do not replace parameterization. Rules expecting a raw **String** flowing directly into **sql(...)** can lose flows wrapped inside constructors or records. Check field/record tracking, method summaries, and tool scope.

### 9.2. Safe Wrappers Must Preserve Separation Between SQL and Data

An interface can enforce choosing **fixed queries** and passing **bound parameters** separately:

~~~java
public Flux<Customer> lookupSafe(String name) {
    return databaseClient
            .sql("SELECT id, name FROM customers WHERE name = :name")
            .bind("name", name)
            .map(customerMapper::fromRow)
            .all();
}
~~~

When designing custom abstractions, explicitly document:

- Which part is an application-controlled **SQL constant**?
- Which part is **data** bound to the query?
- Are identifiers like **ORDER BY columns** restricted via allowlists?
- Which methods ingest untrusted inputs from controllers/events?
- Do internals ever use **String.format**, concatenation, raw SQL, or APIs bypassing binding?
- Can error/exception paths trigger unintended execution branches?

Never mark **every method prefixed validate/safe/escape** as a sanitizer in SAST rules. Protections must match the sink and context: parameterization for SQL, context-right encoding for HTML, allowlists/network controls for SSRF, and authorization for object access.

### 9.3. Asynchronous Abstractions via Callbacks

~~~java
public <T> CompletionStage<T> submit(
        Supplier<CompletionStage<T>> work) {
    return work.get();
}
~~~

Here **submit** invokes the callback and returns its stage. If the lambda captures untrusted input flowing to a sink, taint tracking must cross **Supplier.get** into the lambda body. In real libraries, executor wrappers add queues, retries, tracing, context propagation, or timeouts—inspect what happens to data across all of them.

### 9.4. Do Not Restrict Sources Only to HTTP Controllers

~~~java
@KafkaListener(topics = "orders-events")
public void onOrderEvent(OrderEvent event) {
    orderService.processEvent(event);
}
~~~

Queue messages may originate from clients, partner services, or untrusted systems. Parsers, serializers, and message brokers **are not sanitizers**. When producer and consumer sit in separate services, single-codebase SAST may not bridge the inter-process boundary.

Threat models should flag **event.getField()** or consumer entry points as sources where trust requires it. Audit **message → handler → repository/payment/email/HTTP client** paths just like REST APIs, testing side effects strictly in lab environments.

## 10. Structuring SAST Checks for Sources, Sinks, and Wrappers

| Category | Where to Look in Spring | What Tooling Must Understand |
| --- | --- | --- |
| HTTP sources | **@RequestParam**, **@PathVariable**, **@RequestBody**, **ServerRequest** | Controller parameter binding, DTOs, and validation |
| Message sources | **@KafkaListener**, JMS listeners, webhooks, gRPC handlers | Payload deserialization and caller-controlled fields |
| Async propagation | **@Async**, **CompletableFuture**, callbacks, **Executor** | Lambda captures and future calls/returns |
| Reactive propagation | **Mono**, **Flux**, **flatMap**, **map**, custom operators | Values traversing publishers/lambdas, potentially hidden by wrappers |
| SQL sinks | **JdbcTemplate**, JPA native queries, **DatabaseClient.sql** | SQL syntax arguments vs. bound parameters |
| HTTP sinks | **WebClient**, RestClient, HttpClient | Input-influenced destination URLs and SSRF policies |
| Command/file sinks | **ProcessBuilder**, Runtime.exec, Files/Path | Program arguments, shells, paths, and containment |
| Authorization guards | Spring Security, method security, repository policies | Principals, roles, tenants, and object-level checks |
| Custom abstractions | QueryBuilder, RequestFacade, SecurityContext wrappers | Team-defined propagators, sinks, and sanitizers |

Never equate every **WebClient** with SSRF, every **sql()** with SQL injection, or every callback with a security bug. Rules should state concrete conditions, and reports should present source-to-sink paths explaining why **existing guards are insufficient**.

## 11. Semgrep: Rule Patterns and Flow Analysis Limits

**Semgrep** supports pattern matching and taint mode. For Java Spring codebases, begin with narrow rules, test vulnerable and fixed samples, and then expand sources/sinks/propagators matching your framework.

### 11.1. Simple Rule to Audit Direct SQL Concatenation

**Training rule** matching only direct string concatenation inside **DatabaseClient.sql(...)**:

~~~yaml
rules:
  - id: training.spring.r2dbc-direct-sql-concat
    languages: [java]
    severity: WARNING
    message: "Review SQL string concatenation in DatabaseClient.sql"
    pattern: $DB.sql($LEFT + $INPUT)
~~~

Code examples targeted by this rule:

~~~java
// Matched if AST shape aligns:
databaseClient.sql("SELECT * FROM products WHERE name = '" + input + "'");

// Parameterized form contains no concatenation in the sql() argument:
databaseClient.sql("SELECT * FROM products WHERE name = :name")
              .bind("name", input);
~~~

**Critical limitations:** this pattern rule misses SQL concatenated into an earlier variable, across functions, or inside wrappers. It may also alert on joining two constant strings or unexploitable cases. Thus it is a **review** rule, not a complete SQL injection detector.

### 11.2. Taint Rule Skeleton with Sources and Sinks

For Spring WebFlux functional endpoints, an **illustrative technique for defining sources/sinks**:

~~~yaml
rules:
  - id: training.webflux.query-to-r2dbc-sql
    languages: [java]
    mode: taint
    severity: ERROR
    message: "Request query data may reach the SQL string argument"
    pattern-sources:
      - pattern: $REQ.queryParam(...).orElse(...)
    pattern-sinks:
      - patterns:
          - pattern: $DB.sql($QUERY)
          - focus-metavariable: $QUERY
~~~

Concept: **queryParam** values from **ServerRequest** act as sources, while the **SQL string argument** of **DatabaseClient.sql** is the sink. This sample rule does not constrain **$REQ** or **$DB** types, and does not cover **@RequestParam**, Optional wrappers, custom repositories, lambdas, or libraries; test false positives/negatives before production CI use. Never add every **bind(...)** call as a sanitizer just to silence alerts; model SQL syntax versus bound parameters accurately.

For **@RequestParam annotation sources**, dedicated rules/models may be needed to recognize method parameters as data sources. Do not expect a **ServerRequest.queryParam** rule to automatically catch annotated controllers.

### 11.3. Testing and Trial Runs

With a compatible Semgrep CLI installed in a **lab repository**, save training rules in a separate lab file and run:

~~~bash
semgrep scan --config security/semgrep/java-reactive.yml .
semgrep scan --config security/semgrep/java-reactive.yml --json --output semgrep-result.json .
~~~

**security/semgrep/java-reactive.yml is a hypothetical lab filename**, not a metadata file of this lesson. Check rule syntax against your actual Semgrep version and test against vulnerable Java code, fixed versions, and callback/lambda variants. Semgrep's interprocedural and cross-file depth depends on the engine, features, and version used.

Accuracy-improvement workflow:

1. Build **positive tests** from HTTP source → lambda → wrapper → concatenated SQL.
2. Build **negative tests** with the same input and parameter-bound SQL.
3. Add tests for **@Async**, **CompletableFuture**, **Mono.flatMap**, **Flux.map**, and record wrappers.
4. Run rules and inspect both findings and **data paths** if reported.
5. Where engines cannot trace wrappers, consider local rules at wrappers/sinks or supported propagation models.
6. Document **unmodeled gaps** instead of judging solely by alert counts.

## 12. CodeQL: Tracing Paths Across Callbacks and Abstractions

**CodeQL** analyzes code relationships, types, calls, and dataflow/taint tracking via Java queries/models. Many security queries emit **path explanations** from source to sink, clarifying which callbacks and libraries data traversed.

### 12.1. Appropriate Setup Sequence

1. Identify **Java modules**, JDK version, Maven/Gradle build, and libraries holding wrappers to analyze.
2. Build the CodeQL database with appropriate sources and build commands. In multi-module projects, confirm controllers, services, and shared libraries all enter extraction scope.
3. Run an appropriate Java query suite and export SARIF for review.
4. Read traces and confirm steps crossing **CompletableFuture**, **Reactor**, repositories, and custom adapters.
5. Verify whether queries/library models recognize sources/sinks/sanitizers in your active framework versions.
6. Where models are missing, test custom queries or model/data extensions supported by your organization's CodeQL version.

Illustrative **CodeQL CLI** run in a lab after installing dependencies and verifying build commands:

~~~bash
codeql database create codeql-db-java \
  --language=java-kotlin \
  --source-root=. \
  --command="mvn -q -DskipTests compile"

codeql database analyze codeql-db-java codeql/java-queries \
  --format=sarif-latest --output=codeql-java.sarif
~~~

Check language names, build modes, query packs, and CLI flags for your CodeQL version; the Maven command assumes a Maven build extracting relevant sources. **Never build only the controller module** and assume queries inspected repositories and abstractions in other modules.

### 12.2. Reading a Path-Problem Alert

| Trace Position | Verification Questions |
| --- | --- |
| **Source** | Is the HTTP input, event, field, or config genuinely untrusted? |
| **Intermediates** | Which Optionals/Futures/Monos/records/lambdas does data pass through? Are any branches infeasible? |
| **Wrapper call** | Did CodeQL see wrapper source code or only binary/library models? |
| **Sink** | Exact dangerous argument or merely a common API? |
| **Sanitizer/guard** | Which context does parameterization, validation, encoding, or authorization protect? |
| **Reachability** | Do routes, feature flags, and security policies allow execution? |
| **Context** | Do executors, Reactor Context, and identity/tenant propagate cleanly at runtime? |

**A tool-inferred path does not prove an exploit is confirmed.** A framework guard may exist, sink input may be constant, or branches may rely on unreachable runtime states. Conversely, absence of a path may indicate missing custom-operator or message-queue models causing a false negative.

### 12.3. Modeling Custom APIs

For internal wrappers, you may need to specify:

- Which APIs act as new **sources**, e.g., **RequestFacade.getQueryValue**.
- Which functions **propagate data** from parameters to return values or DTO fields.
- Which methods are **sinks**, e.g., **RawQueryExecutor.executeSqlString**.
- Which controls sanitize data **for the specific context**.
- Differences between **bound values** and **SQL syntax**, and between **user IDs** and **authenticated principals**.

CodeQL provides taint/dataflow libraries and, depending on version/language, model/data extensions for APIs. Never guess exact syntax: write **unit tests for queries/models**, version them in packs, and verify against vulnerable and fixed fixtures.

## 13. False Positives, False Negatives, and Verification Methods

| Situation | Possible Cause | Action |
| --- | --- | --- |
| SAST flags SQL injection on **constant SQL + bind** | Rule flags any data entering DatabaseClient | Inspect exact arguments, driver, and binding API; tune rule/model |
| SAST alerts on both branches while only one runs | Analysis lacks path/condition sensitivity | Check feature flags, types, null guards, and runtime tests |
| Misses flow through **@Async** | Missing interprocedural model or controller source | Check scope, call graph, sources/sinks, and callbacks |
| Misses flow through **flatMap** | Unmodeled operator/lambda or custom wrapper | Build minimal fixture, add propagation model if supported |
| Misses flaw after enqueuing a message | Inter-process boundary or store-and-read flow | Model consumer as source and test downstream path |
| Finds SQLi yet misses BOLA | BOLA requires object authorization, not just SQL taint | Add user/tenant tests and policy reviews |
| Flags token leak from context despite proper masking | Missing logger/redaction model | Inspect masking implementation, real log outputs, update model |
| Zero alerts because CodeQL build skipped a module | Extraction/coverage gap | Check build logs, database contents, rescan full modules |

Classifications:

- **True positive (TP):** evidenced dangerous path in code under valid context.
- **False positive (FP):** evidence proving the rule mis-modeled code or real conditions prevent the reported flaw.
- **False negative (FN):** real issue missed by rules/engines, e.g., missing callback models.
- **Needs verification:** insufficient facts or incomplete checks; never default to FP.

A wrapper named **safeRequest** or helper named **sanitize** is insufficient to mark FP. Open its implementation and verify whether it enforces **allowlists, binding, encoding, or authorization** properly. If a real risk is temporarily accepted, record **risk acceptance** with owner and review deadline—never call it FP.

## 14. Controlled Dynamic Verification with Tests and DAST

A SAST alert tracing HTTP query input into R2DBC SQL can be verified via:

1. **Unit tests** on repositories/query builders: with quotes and special characters, ensure queries bind parameters rather than concatenating syntax.
2. **Integration tests** against a lab database: confirm queries execute accurately without unintended data changes.
3. **WebFlux tests** with **WebTestClient**: check endpoints, statuses, bodies, and error flows using dummy data.
4. **Authentication/authorization tests**: user A and user B accessing different IDs, including through Mono/Flux or CompletableFuture.
5. **Async execution tests**: check context, timeouts, retries, events, and post-response side effects.
6. **DAST** using ZAP or suitable clients against **authorized staging/lab** environments to inspect live requests/responses.

Note: an HTTP **200**, **202**, or early error response does not indicate whether background tasks wrote data, emitted events, or called external services. With reactive streams or queues, **await and inspect across an appropriate observation window**, cross-checking logs, fixtures, and fake dependencies.

### 14.1. WebFlux Authorization Test Example

~~~java
// Pseudo integration test: seed test data first; never use real accounts.
webTestClient.get()
        .uri("/orders/{id}", orderOwnedByUserA)
        .headers(headers -> headers.setBearerAuth(testTokenForUserB))
        .exchange()
        .expectStatus().is4xxClientError();
~~~

This verifies **HTTP-layer access denial**, yet full confirmation requires checking **no sensitive data leaks in bodies/events/logs** and ensuring repositories/streams emit no unauthorized rows. APIs may return 403 or 404 per policy; never force identical status codes across unrelated systems.

### 14.2. Testing Without Unintended Side Effects

| Operation Type | Safe Verification Strategy |
| --- | --- |
| SQL reads | Lab database, fixture tables, read-only role where appropriate |
| SQL writes | Isolated database, snapshots/resets, restricted privileges |
| Outbound WebClient URL calls | MockWebServer/fake endpoints or egress-restricted lab network |
| Sending emails/events | Mail sinks, fake event producers, isolated queues |
| Payments | Payment sandbox/stubs, test credentials, never production |
| Background task retries | Verify idempotency and side-effect counts via fake adapters |

Never point active scans or payload scripts at unauthorized systems. **POST/PATCH/DELETE** endpoints, GraphQL mutations, and WebSocket/gRPC messages can trigger real changes; even **GET** can mutate state if HTTP semantics are misused.

## 15. Designing SAST Coverage in CI/CD

A sound plan for Java/Spring projects mixing imperative and reactive code:

| Timing | Activity | Metrics to Track |
| --- | --- | --- |
| Pull request | Semgrep Java/Spring rules and CodeQL per matching build | New findings, rule failures, file coverage |
| Pull request | Unit tests for query builders, authz, callbacks, and sanitizers | Zero regressions on fixed flaws |
| Main/merge | Deep analysis across all backend modules and custom wrappers | No modules dropped by path/build filters |
| Staging | WebTestClient/integration tests; scoped HTTP DAST | Verified behavior and test-user permissions |
| Periodic | Check new Spring/Reactor rules/models; triage FP/FN | Positive/negative regression coverage |

Illustrative **pipeline logic** (not a directly runnable GitHub Actions file):

~~~yaml
sast_java_spring:
  preflight:
    - verify_java_build_and_modules
    - verify_scanner_and_rule_versions
  static_analysis:
    - semgrep_java_spring_rules
    - codeql_java_database_and_queries
    - inspect_skipped_files_and_scan_errors
  tests:
    - repository_parameterization_tests
    - async_context_and_authorization_tests
    - reactive_operator_and_custom_wrapper_tests
  staging:
    - deploy_isolated_build
    - run_authorized_dynamic_tests
    - verify_async_side_effects
  reporting:
    - correlate_sast_and_runtime_evidence
    - triage_new_findings
    - publish_sanitized_reports
~~~

In real CI, define Maven/Gradle builds explicitly, pin Semgrep/CodeQL and rule pack versions, restrict runner permissions, manage dependency downloads, and retain SARIF/JSON. Never place tokens, cookies, sensitive internal URLs, or customer data in public artifacts.

### 15.1. Measuring Coverage Properly

- **Module coverage:** which modules' controllers, services, repositories, wrappers, and listeners were scanned?
- **Source coverage:** are Spring MVC annotations, WebFlux handlers, message consumers, and gRPC request fields modeled?
- **Sink coverage:** do rules/queries cover JDBC, R2DBC, WebClient, shell/file APIs, and custom adapters?
- **Propagation coverage:** tested across **@Async**, CompletableFuture, **Mono/Flux**, callbacks/lambdas, records, and wrappers?
- **Security control coverage:** is principal/tenant authorization tested across threads and Reactor Context?
- **Scan health:** build failures, skipped files, parser errors, timeouts, failing query packs, or incompatible rules?

A run reporting **0 findings** may be healthy, or may reflect missing build modules or unmodeled sources/sinks; every verdict must state scope and scan health.

## 16. Practical Investigation Workflow for a Finding

Suppose CodeQL or Semgrep reports **@RequestParam q** flowing to **DatabaseClient.sql** through **createAsyncQuery**.

1. **Read the rule/query and risk category.** Does it detect controllable SQL strings or simply flag API usage for review?
2. **Confirm the real source.** Which controller receives `q`, and do Kafka inputs or other wrappers also invoke that code?
3. **Trace propagation.** Inspect lambdas, CompletableFutures, Monos/Fluxes, and every custom method in the trace.
4. **Inspect the exact sink.** Does the SQL string contain input or is it a fixed statement with bound parameters?
5. **Check guards.** Does validation check length only? Is parameterization present? Is separate object authorization enforced?
6. **Verify reachability.** Which registered APIs, feature flags, build profiles, and dependencies execute this path?
7. **Use lab fixtures.** Write regression tests confirming the flaw or safe handling; run authorized scoped DAST if needed.
8. **Fix and re-scan.** Remediate in the shared repository/wrapper and add positive/negative rule tests.
9. **Record verdict.** TP, FP, needs verification, or risk accepted, linked to commit, evidence, owner, and scope.

Tracking template:

| Field | Example |
| --- | --- |
| Finding | SQL built from HTTP input in WebFlux repository |
| Source | @RequestParam q |
| Propagation | Controller → Mono.flatMap → CustomQueryBuilder |
| Sink | DatabaseClient.sql(SQL string) |
| Existing guards | trim() and length check; insufficient for SQL injection |
| Fix | Fixed query + DatabaseClient.bind |
| Runtime evidence | Lab database tests and special-character input requests |
| Impact | Scoped strictly to modules invoking the identified wrapper |
| Status | Confirmed / fixed / re-scanned per workflow |

## 17. Comprehensive Lab Exercise

**Scenario:** a lab Spring project contains:

- A REST controller accepting **name** from a query string;
- A service using **@Async** to look up records;
- Another WebFlux endpoint using **Mono.flatMap** and **DatabaseClient**;
- A **CustomQueryBuilder** encapsulating SQL queries;
- A message consumer processing **OrderEvent** from a queue;
- A security policy requiring user A cannot view user B's data.

Tasks:

1. Diagram every **source** to its sensitive repository/API, marking **async boundaries** and **reactive boundaries**.
2. For concatenated SQL, pinpoint the **sink argument** and explain why **trim** is not an SQL sanitizer.
3. Fix SQL using placeholders and bound parameters; for resource IDs, add object-level authorization checks.
4. Write at least one test via **CompletableFuture**, one via **Mono/Flux**, and one for the **custom wrapper**.
5. Author a simple Semgrep rule or run an appropriate CodeQL query, recording **pre/post-fix** outcomes and noting any missed cases.
6. Test principal/tenant context across executor/scheduler hops; fail closed when context is absent.
7. Test users A/B using separate data fixtures; verify zero leakage across responses, errors, or events.
8. Propose two CI jobs (static analysis and integration) and explain how **scan failures** stay distinct from **no findings**.

**Completion criteria:** clearly explain data paths across callbacks/lambdas and wrappers, specify sink-appropriate protections, provide evidence for fixes, and candidly document engine limitations on asynchronous steps.

## 18. Self-Assessment Questions

**Question 1.** Input from **@RequestParam** passes to an **@Async** service and gets concatenated into SQL. Does running on another thread remove the data's untrusted status?

**Question 2.** Why might a rule matching **DatabaseClient.sql("..." + input)** miss SQL assembled inside **CustomQueryBuilder** before **sql(...)** is called?

**Question 3.** A WebFlux pipeline uses **map**, **filter**, **publishOn**, and **onErrorResume**. Do any of these operators sanitize data against SQL injection by default?

**Question 4.** Does replacing SQL concatenation with **bind(...)** eliminate the risk of accessing another user's orders?

**Question 5.** When **SecurityContextHolder** loses its value after an executor hop, should code default to admin privileges, or propagate/check identity properly and fail closed?

**Question 6.** A **Mono.defer** payment call retries on timeout. Can you assume at most one charge occurs?

**Question 7.** SAST sees no flow from a Kafka producer in service A to a consumer in service B. Does that prove the payload is safe?

**Question 8.** The CodeQL database builds cleanly yet omits the shared wrapper module. Can you conclude zero findings pass through the wrapper?

**Suggested Answers:**

1. No. Taint attaches to origin and usage, not thread identity.
2. Pattern rules match only direct syntax; concatenation inside another function requires interprocedural flow analysis or wrapper modeling.
3. No. Apply context-appropriate protections such as SQL parameterization; stream operators are not sanitizers.
4. Not yet. Bound parameters stop SQL injection in the statement, yet resource/tenant authorization is still required.
5. Use framework-appropriate propagation and authorization checks, failing closed when context is missing.
6. No. Retries can re-execute the operation; enforce idempotency and test in controlled sandboxes.
7. No. Inter-process boundaries can lie outside SAST scope; consumers must still treat data as untrusted where required.
8. No. This is a build/extraction coverage gap; fix scope and re-scan.

**Key takeaway:** For Java/Spring SAST, map **source → CompletableFuture/@Async/Mono/Flux → lambda/wrapper → sink**, verify context-right guards, and confirm authorization across context switches. **Semgrep/CodeQL** locate and explain data flows, yet rules/models need testing before drawing conclusions; **DAST and integration tests** verify runtime behavior in safe environments. The goal of CI/CD is not merely producing reports, but knowing **which paths were analyzed, which were not, and why**.
