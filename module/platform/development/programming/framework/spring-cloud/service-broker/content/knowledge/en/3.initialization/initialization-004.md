# Choosing the Spring MVC or Spring WebFlux Web Starter

When initializing a **SPRING_CLOUD_SERVICE_BROKER** application, you must choose a web stack to receive HTTP requests from the cloud platform. Spring Boot offers two common options: **Spring MVC** via **spring-boot-starter-web** and **Spring WebFlux** via **spring-boot-starter-webflux**.

Both can be used to build HTTP applications, but they differ in request processing model, thread usage, and requirements for libraries that call external systems. The right choice depends on the broker's I/O characteristics, the capabilities of provider SDKs, the team's experience, and operational requirements.

In the **SPRING_CLOUD_SERVICE_BROKER** module, the broker application implements the Open Service Broker API (OSB API) to provide a catalog, service plans, and provision, update, bind, unbind, and deprovision operations. These requests belong to the control plane: they manage the lifecycle of resources such as databases, caches, or message brokers. The web starter handles the application's HTTP layer; provisioning logic and state management remain the responsibility of the broker's services.

## 1. What Does the Web Starter Determine?

A Spring Boot starter is a dependency that aggregates libraries and default configurations to bring a set of capabilities into an application. For a web application, the starter affects the web runtime auto-configured by Spring Boot.

The two primary options:

- **Spring MVC** runs on the Servlet API, typically using embedded Tomcat in a default Spring Boot setup.
- **Spring WebFlux** provides a reactive, non-blocking model and typically uses Reactor Netty as the default server when no other web stack takes precedence.

Both can accept HTTP requests, map endpoints, parse JSON, validate data, enforce security, and return HTTP responses. The difference lies in how the framework organizes request processing and how the application interacts with I/O.

The web starter does not create OSB business logic on its own. You still need to declare the catalog, implement service instance and binding handling, integrate provider APIs, persist operation state, and protect credentials.

## 2. Spring MVC with spring-boot-starter-web

Spring MVC is the Servlet API-based option. In the typical model, a request is accepted by the server and processed on a thread from a worker pool. When a handler calls a synchronous library to query a database or call a provider API, the request-processing thread generally waits for that operation to finish.

For example, the broker receives a PostgreSQL provision request. The handler invokes the provider's management SDK, which sends a synchronous HTTP request and waits for the response. With MVC, this programming style is straightforward because many traditional Java libraries are designed to be blocking.

Basic web dependency in Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
~~~

### When Is MVC Appropriate?

MVC is usually a good fit when:

- The broker uses provider SDKs with blocking APIs.
- The persistence layer uses JDBC or synchronous libraries.
- Provision, update, and binding logic is primarily written sequentially.
- Request traffic is within a range that the Servlet worker pool can handle.
- The team is familiar with Spring MVC, Servlet Filters, and the Servlet-based Spring Security model.
- Simplicity of reading, debugging, and compatibility with the existing Java ecosystem are prioritized.

A service broker typically performs management operations involving authentication, parameter validation, state persistence, and external API calls. If all integrated components are blocking, MVC avoids converting the entire processing chain to reactive just to use a reactive web runtime.

### What Must Be Managed with MVC

Each request waiting on I/O can occupy a thread in the worker pool. If a provider responds slowly or many operations occur concurrently, the pool can be exhausted. When that happens, new requests must wait, latency increases, and the broker may reject or time out requests.

Therefore, you need to:

- Configure connection limits, timeouts, and thread pools according to actual load.
- Avoid keeping an HTTP request waiting too long for a lengthy provisioning process.
- Use OSB API asynchronous operations when an action takes a long time.
- Monitor active requests, provider wait times, timeouts, and error rates.
- Ensure blocking operations are bounded and can be canceled or terminated on timeout.

MVC does not mean the application cannot use reactive types. Spring MVC can support certain reactive return types such as `Mono`. However, if the underlying processing still calls JDBC or blocking SDKs, the request still relies on blocking I/O and does not magically become non-blocking simply because the handler returns a reactive type.

## 3. Spring WebFlux with spring-boot-starter-webflux

Spring WebFlux is Spring's reactive web stack. It uses a non-blocking I/O model and Project Reactor, with two common data types: **Mono** for zero or one result, and **Flux** for a stream of elements.

In the WebFlux model, the server can handle many concurrent connections without dedicating a blocked thread to each I/O operation. When a handler invokes a reactive client, execution can yield while waiting for a response; callbacks or the reactive pipeline resume once data arrives.

Basic web dependency in Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
~~~

Illustrative example of a reactive pipeline calling an external service:

~~~java
public Mono<ProviderResult> provision(ProvisionCommand command) {
    return webClient.post()
        .uri("/resources")
        .bodyValue(command)
        .retrieve()
        .bodyToMono(ProviderResult.class);
}
~~~

This example shows how a reactive client can return a result without blocking a thread while waiting for I/O. In a real application, you must add error handling, timeouts, authentication, conditional retries, and operation state persistence.

### When Is WebFlux Appropriate?

WebFlux can be a good fit when:

- The broker performs high-concurrency I/O against management APIs or storage systems.
- Key HTTP clients, database drivers, and integration libraries have non-blocking versions.
- The team has experience with Reactor, `Mono`, `Flux`, and debugging reactive pipelines.
- The application needs to handle many concurrent connections with limited thread resources.
- Layers from HTTP handlers down to persistence and provider clients can maintain a non-blocking model.

The benefits of WebFlux are clearer when the entire I/O chain is non-blocking. If a handler calls a blocking SDK directly on an event-loop thread, that call can block the thread serving many other requests. When a blocking library must be used, isolate it on a dedicated scheduler, cap concurrency, and manage timeouts. Doing so can reduce WebFlux's advantages and make the system harder to operate.

### What Must Be Managed with WebFlux

A reactive pipeline does not automatically guarantee that a business operation is safe or retryable. The broker still must address issues such as:

- Retrying only idempotent operations or operations protected against duplicate resource creation.
- Never blindly retrying a provision command without knowing whether the provider already created the resource.
- Setting appropriate timeouts for each I/O call and for the overall workflow.
- Handling errors inside the pipeline, translating them into meaningful operation states, and recording correlation IDs.
- Avoiding blocking API calls on event-loop threads.
- Managing backpressure when a pipeline produces or receives data faster than it can process it.

WebFlux does not replace durable state persistence. If the broker must recover after a process restart, operations and resource states must still be persisted in an appropriate store.

## 4. Comparing Spring MVC and Spring WebFlux

| Criterion | Spring MVC | Spring WebFlux |
|---|---|---|
| Common dependency | `spring-boot-starter-web` | `spring-boot-starter-webflux` |
| Web foundation | Servlet API | Reactive web stack |
| I/O model | Typically blocking | Non-blocking when using suitable libraries |
| Concurrency handling | Worker threads process requests; pool must be managed | Event loop and reactive pipelines |
| Programming style | Imperative, sequential | Reactive with `Mono` and `Flux` |
| Integration libraries | Convenient with JDBC and blocking SDKs | Suitable for reactive clients and drivers |
| Complexity | Usually more approachable for traditional Spring teams | Requires understanding Reactor, schedulers, backpressure, and error handling |
| When blocking I/O exists | Natural model; still needs timeouts and pool limits | Must isolate blocking I/O to avoid blocking the event loop |
| Best-fit scenarios | Brokers using predominantly synchronous libraries | Brokers with end-to-end non-blocking I/O and high concurrency |

Do not pick WebFlux just because it is newer or sounds faster. Neither should you assume MVC is always enough for every load. Evaluate I/O patterns, provider latency, concurrent operations, resource limits, and the capabilities of the libraries in use.

## 5. Choosing a Web Starter for Spring Cloud Service Broker

Inspect the actual components of your broker before adding dependencies. A broker may integrate with several kinds of systems:

| Integration Component | Characteristics to Check |
|---|---|
| Cloud management API | Does the SDK provide a blocking or reactive client? Does it support timeouts and retries? |
| Database storing instances and operations | Does it use JDBC/JPA or a reactive database driver? |
| Secret store | Is the access API synchronous or non-blocking? |
| Queue/job system | Does long-running provisioning need to be offloaded to a separate worker? |
| Authentication and security | Is Servlet security or reactive security being used? |
| Observability | Can traces, correlation IDs, and metrics propagate across requests and operations? |

A selection process can follow these steps:

1. List the OSB operations the broker supports: catalog, provision, update, bind, unbind, deprovision, and last operation lookup.
2. Identify the libraries each operation must call, especially provider SDKs and persistence drivers.
3. Check whether each library's API is blocking or non-blocking.
4. Select the web stack that matches the dominant I/O model and the team's capabilities.
5. Inspect the dependency tree to see which starters are pulled in directly or transitively.
6. Exercise the OSB endpoints and measure latency, thread usage, connections, timeouts, and load behavior.
7. Document the architectural decision so team members do not accidentally add the wrong web starter when expanding modules.

### Example: Choosing MVC

Suppose a broker manages PostgreSQL on a cloud provider. The application uses a blocking management SDK to create databases, JDBC to store service instances and bindings, and a background worker to process long-running provision operations.

In this case, MVC is usually the simpler and more appropriate choice:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-open-service-broker</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
~~~

This snippet illustrates declaring the MVC web starter alongside the Spring Cloud Open Service Broker starter. Spring Boot and Spring Cloud versions must be managed using a compatible BOM or release train. Check the documentation for the exact framework version in use to confirm the web runtime and framework-required dependencies.

### Example: Choosing WebFlux

Suppose a broker manages multiple cloud services, where each operation calls several external APIs via `WebClient`, persists state through a reactive database driver, and handles many concurrent I/O requests. The team already uses Reactor in other services and knows how to operate reactive pipelines.

In that case, WebFlux may be a sensible choice:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-open-service-broker</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webflux</artifactId>
    </dependency>
</dependencies>
~~~

This is also an illustrative configuration. Confirm that the Spring Cloud Open Service Broker version in use supports the selected web stack and that no other dependency causes Spring Boot to auto-configure the other web stack.

## 6. Do Not Confuse Reactive Programming with OSB API Asynchronous Processing

This is a critical distinction when building a service broker.

**Reactive/non-blocking** describes how the application uses threads and waits for I/O. **OSB API asynchronous operations** describe the contract between the platform and the broker when a lifecycle operation cannot finish within the duration of the initial HTTP request.

These two concepts are independent:

- A broker using MVC can still support asynchronous provisioning under the OSB API.
- A broker using WebFlux must still implement operation states, durable storage, and a progress lookup endpoint.
- Returning a `Mono` does not mean the cloud resource has finished provisioning.
- Using a background worker does not require using WebFlux.

For example, the platform sends a request to provision a large database. The broker validates the request, checks the service plan, records the operation in a database, and enqueues the job. The broker returns a response indicating the operation was accepted and that the platform can poll status via the last operation endpoint. The worker calls the provider, updates progress, and persists the result.

~~~mermaid
sequenceDiagram
    participant P as Cloud platform
    participant B as Service broker
    participant DB as State store
    participant W as Worker
    participant C as Cloud provider

    P->>B: Provision request
    B->>DB: Save instance and operation
    B-->>P: Accept asynchronous operation
    B->>W: Enqueue job
    W->>C: Create resource
    C-->>W: Provisioning result
    W->>DB: Update operation
    P->>B: Last operation
    B->>DB: Read state
    B-->>P: Current state
~~~

This pattern can be implemented on the HTTP layer using either MVC or WebFlux. Long-running work should be designed to recover from failures, prevent duplicate resource creation, and not depend on whether the initial HTTP request remains open.

## 7. Notes When Both Web Starters Are Present in Dependencies

An application should not include both web starters unintentionally. Spring Boot must determine the web application type to configure the server, dispatcher, and auto-configured components.

In standard Spring Boot configuration, if both MVC and WebFlux are on the classpath, auto-configuration usually prioritizes Spring MVC. This can cause the application to boot with the Servlet stack even though the developer intended WebFlux.

Some MVC projects still need `WebClient` to call external APIs. Needing a reactive HTTP client does not mean the entire web server must switch to WebFlux. Inspect the dependencies and the application type detected by Spring Boot, and verify the configuration appropriate for your version.

You can inspect dependencies with Maven:

~~~bash
mvn dependency:tree
~~~

Or with Gradle:

~~~bash
./gradlew dependencies
~~~

When both starters are detected, identify which dependency brings them in and choose the web stack intentionally. Avoid excluding dependencies arbitrarily if the broker framework requires them.

## 8. Security, Testing, and Operations by Web Stack

Whether you choose MVC or WebFlux, the broker must still protect OSB endpoints and managed resources.

**Authentication and Authorization**

- Allow only the platform or authenticated callers to access broker management APIs.
- Enforce authorization policies across catalog retrieval, provision, update, bind, unbind, and deprovision operations.
- Protect endpoints and credential data; never place secrets in logs or error messages.
- Configure TLS and manage certificate lifecycles appropriately for the deployment environment.

**Request and Error Control**

- Validate service ID, plan ID, instance ID, binding ID, and parameters.
- Limit request size and processing time.
- Return HTTP status codes and error structures conforming to the OSB API contract.
- Record correlation IDs to link HTTP requests with background operations and provider calls.
- Never expose sensitive details from provider exceptions.

**Endpoint Testing**

At a minimum, test the following categories of scenarios:

| Test Category | Verification Scope |
|---|---|
| Catalog | Service and plan list has valid structure and stable IDs |
| Provision | Valid request, invalid plan request, retry with same instance ID |
| Update | Plan and parameters validated against supported capabilities |
| Bind and unbind | Credentials created, returned, and revoked properly |
| Deprovision | Resource reclaimed and retries do not delete unintended resources |
| Last operation | In-progress, succeeded, and failed states reflected accurately |
| Timeouts and provider errors | Broker handles errors safely and does not report false success |
| Security | Unauthenticated or unauthorized requests rejected |
| Concurrent load | No exhaustion of threads, connection pools, or event loops under load |

With MVC, monitor the worker thread pool, wait times, and blocked request counts. With WebFlux, monitor the event loop, schedulers, offloaded blocking tasks, connection pools, and reactive pipeline latency. Both require metrics for operations and provider APIs because those are usually where significant broker latency originates.

## 9. Finalizing the Decision for Your Project

You can use the following questions to finalize your choice:

| Question | If the Answer Is Yes |
|---|---|
| Are most provider SDKs and persistence libraries blocking? | Prioritize evaluating Spring MVC |
| Does the team operate Reactor well and are all integration libraries non-blocking? | Evaluate Spring WebFlux |
| Does the broker mainly serve management requests at moderate load with synchronous Java libraries? | MVC is usually a sensible starting point |
| Does the broker handle high concurrent I/O and does the entire call chain support reactive? | WebFlux can deliver benefits |
| Do you only want to handle long-running provisioning without holding HTTP requests open? | Design asynchronous operations and workers; no need to switch web stacks just for this |

There is no single right choice for every service broker. Pick the stack compatible with your libraries and operational model, then validate it with integration and load tests. If the project starts with MVC, you can still structure the service layer cleanly to swap clients or persistence later. If you choose WebFlux, keep the pipeline non-blocking end to end and isolate unavoidable blocking components.

With Spring Cloud Open Service Broker, the ultimate quality of the broker depends on OSB API compliance, durable state management, idempotency, provider error handling, and credential protection. MVC vs. WebFlux is a web-runtime decision; it needs to support those requirements reliably and operationally.
