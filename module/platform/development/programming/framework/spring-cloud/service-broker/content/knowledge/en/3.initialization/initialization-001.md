# Prerequisites: Spring Boot, HTTP, JSON, Security, and Reactor

To build a service broker according to the Open Service Broker API (OSB API) using Spring Cloud, you need to understand several foundational concepts before diving into catalog, provision, update, deprovision, bind, and unbind handlers. A broker is a backend application that receives HTTP requests from a platform, parses JSON data, authenticates the caller, orchestrates operations against a resource-provisioning system, and returns synchronous or asynchronous results. Therefore, knowledge of Spring Boot, HTTP, JSON, security, and Reactor ties directly into every part of the work.

The `SPRING_CLOUD_SERVICE_BROKER` module uses the Spring ecosystem to implement the OSB API contract, publish a catalog, and manage resource lifecycles. You do not need to be an expert in every technology from the start, but you need to grasp the concepts and practical skills in this lesson to understand how the broker works and to read and write integration code safely.

## Learning Objectives

After completing this lesson, you will be able to:

- Explain the basic structure of a Spring Boot application and the roles of dependency injection, configuration, and beans.
- Read an HTTP request and understand methods, paths, query parameters, headers, bodies, and status codes.
- Understand how JSON is mapped to Java objects and vice versa, as well as how to validate input data.
- Distinguish between authentication and authorization, and know how to protect credentials, secrets, and sensitive data.
- Understand `Mono`, `Flux`, and how to compose asynchronous operations with Reactor.
- Relate the concepts above to the request processing flow of an OSB API request in Spring Cloud Service Broker.

## 1. The Big Picture: How Does a Request Flow Through a Broker?

Suppose a platform wants to provision a PostgreSQL service instance for an application. The platform sends an HTTP request to the broker. The Spring application receives the request, checks the authentication details and JSON data, and forwards the request to the business processing component. This component may call the database provider's API, wait for an asynchronous result, persist the operation state, and return a response according to the OSB API contract.

```mermaid
flowchart LR
    P[Platform] -->|HTTP + JSON| S[Spring Boot application]
    S --> A[Authentication and request validation]
    A --> H[OSB handler]
    H --> R[Reactor pipeline]
    R --> D[(State store)]
    R --> B[Backing service API]
    D --> H
    B --> H
    H -->|HTTP response + JSON| P
```

Each foundational skill handles a specific part of the flow:

| Knowledge Area | Role in the Broker |
|---|---|
| Spring Boot | Starts the application, manages beans, configures the environment, and integrates Spring components. |
| HTTP | Defines how the platform calls the broker and how the broker returns status codes, headers, and responses. |
| JSON | Represents the catalog, provision/update parameters, and binding credentials. |
| Security | Protects broker endpoints, verifies the platform, restricts permissions, and keeps secrets safe. |
| Reactor | Composes asynchronous operations and represents results using `Mono` or `Flux`. |

## 2. Spring Boot: The Runtime Foundation for the Broker Application

Spring Boot helps create and operate Spring applications with convenient startup configuration. Instead of manually wiring every component together, the application uses declared dependencies, auto-configuration, and Spring-managed beans.

### 2.1. Application Structure and Entry Point

A Spring Boot application typically has a bootstrap class:

```java
package com.example.broker;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class BrokerApplication {

    public static void main(String[] args) {
        SpringApplication.run(BrokerApplication.class, args);
    }
}
```

`@SpringBootApplication` combines configuration, auto-configuration, and component scanning. When `main` runs, Spring Boot creates the application context, initializes the appropriate beans, and starts the web server if the application includes a web starter.

In a service broker, components are typically separated by responsibility: application configuration, catalog declaration, lifecycle request handling, backing service integration, state persistence, and security. The exact layering depends on the project, but clear boundaries should be maintained so that OSB logic does not depend directly on the details of a specific database or cloud provider.

### 2.2. Beans and Dependency Injection

A bean is an object created and managed by Spring within the application context. Dependency injection (DI) allows a class to receive the components it needs from Spring instead of instantiating them everywhere with `new`.

For example, a business service receiving an adapter to call a provider:

```java
import org.springframework.stereotype.Service;

@Service
public class DatabaseProvisioningService {

    private final DatabaseProvider provider;

    public DatabaseProvisioningService(DatabaseProvider provider) {
        this.provider = provider;
    }
}
```

Here, `DatabaseProvider` is an application-defined abstraction. A bean implementing that abstraction can call the API of a PostgreSQL service or cloud provider. Constructor injection makes dependencies explicit, facilitates testing, and allows swapping implementations when needed.

When multiple implementations exist, you must clearly configure which bean is used, for example via `@Qualifier` or profile-based configuration. Avoid creating circular dependencies between services because they make the application context difficult to initialize and hard to reason about.

### 2.3. Configuration and Runtime Environment

Spring Boot supports configuration via `application.yml`, environment variables, command-line arguments, and other configuration sources. Example of non-sensitive configuration:

```yaml
server:
  port: 8080

spring:
  application:
    name: service-broker

broker:
  provider:
    connect-timeout: 3s
    request-timeout: 20s
```

Values such as endpoint addresses, timeouts, retry limits, or environment names can vary across local, test, and production. Separate environment-specific configuration using profiles when needed, but never commit passwords, API tokens, or private keys to configuration files tracked in source control. Secrets should be supplied via a secret manager or the platform's secret management mechanism.

You should also understand how Spring Boot binds configuration to `@ConfigurationProperties`, how to validate required configuration at startup, and how to use logging. For a broker, timeouts and connection limits must be configured deliberately because they directly affect calls to the provider.

### 2.4. Dependencies and Auto-Configuration

Spring Boot manages dependencies through Maven or Gradle. Starters group commonly used libraries together, and auto-configuration creates beans based on the classpath and configuration. In a broker project, the Spring Cloud Open Service Broker library provides components that support implementing the OSB API. The application adds the adapters, state stores, and clients required for the backing service.

Do not add a library just because its name sounds right. You need to understand what functionality the dependency provides, which Spring Boot/Spring Cloud versions it is compatible with, and whether it is managed by the project's dependency management. Specific versions must follow the compatibility matrix chosen by the project; do not infer a fixed version from the examples in this lesson.

Key takeaway: when using Spring Cloud Open Service Broker, implement the extension points or handlers provided by the library for your project's version. Do not rewrite all OSB endpoints using regular controllers when the framework already handles the protocol layer, unless there is a special integration requirement and you thoroughly understand the contract that must be upheld.

## 3. HTTP: The Communication Contract Between Platform and Broker

HTTP is the foundational protocol of the OSB API. You need to be able to read a request and know which information resides in the URL, headers, query parameters, or body.

### 3.1. Request and Response Structure

An HTTP request typically consists of:

- **Method:** the action requested by the client, such as `GET`, `PUT`, `PATCH`, `DELETE`.
- **Path:** the resource or endpoint being called, such as `/v2/catalog`.
- **Query parameter:** options placed after the `?` character in the URL.
- **Header:** metadata such as API version, content type, and authentication credentials.
- **Body:** the payload sent, usually JSON for provision, update, or bind operations.

A response contains a status code, headers, and optionally a body. The status code indicates whether the request succeeded, was accepted for processing, or failed. Clients should never check only the body while ignoring the status code.

### 3.2. Common Methods in the OSB API

| Method | HTTP Semantics | Example in the Broker |
|---|---|---|
| `GET` | Read a resource without requesting state changes. | Fetch the catalog or operation status. |
| `PUT` | Create or replace the state of a resource at a specified URI; idempotent in HTTP semantics. | Provision an instance or create a binding using a platform-supplied ID. |
| `PATCH` | Request a partial update to a resource. | Update a service instance's plan or parameters. |
| `DELETE` | Request deletion or revocation of a resource. | Deprovision an instance or unbind. |

The HTTP method indicates intent at the protocol layer. The broker must still validate business state, permissions, and OSB API rules before executing the operation. For example, a `DELETE` request may be syntactically valid but not permitted to delete an instance belonging to another tenant.

### 3.3. Status Codes to Recognize

| Status | General Meaning | Typical Scenarios |
|---|---|---|
| `200 OK` | Request succeeded; the response may contain a result. | Returning the catalog or operation status. |
| `201 Created` | Resource created successfully. | Provisioning or binding completes synchronously per the API response. |
| `202 Accepted` | Request accepted, but processing is not yet complete. | Asynchronous provision/update/deprovision when accepted. |
| `204 No Content` | Success with no response body. | Certain deletion or revocation operations completing. |
| `400 Bad Request` | Malformed request or invalid parameters. | Missing required fields or out-of-range parameter values. |
| `401 Unauthorized` | Client is not authenticated. | Missing or invalid authentication credentials. |
| `403 Forbidden` | Client is identified but lacks permission to perform the action. | Client is not allowed to act on the resource. |
| `404 Not Found` | Resource or endpoint not found. | Instance/binding does not exist in the request context. |
| `409 Conflict` | Request conflicts with the current state. | An operation cannot be performed due to the existing state. |
| `5xx` | Server or dependency error. | Broker or backing service encounters a failure. |

This is how statuses are interpreted at the general HTTP level; during implementation, each scenario must be mapped accurately according to the OSB API version and the library in use. Never return `200 OK` for every case just to indicate that the controller received the request.

### 3.4. Headers, Content Type, and API Version

The OSB API uses the `X-Broker-API-Version` header so the platform and broker agree on the contract version. Requests and responses with JSON bodies typically use `Content-Type: application/json` and `Accept: application/json`. The broker must validate supported versions according to API rules rather than assuming every client always sends the same version.

Illustrative request example:

```http
PUT /v2/service_instances/instance-123?accepts_incomplete=true HTTP/1.1
Host: broker.example.internal
X-Broker-API-Version: 2.17
Content-Type: application/json
Accept: application/json
Authorization: Basic <credentials>

{
  "service_id": "postgres-service",
  "plan_id": "small-plan",
  "organization_guid": "org-42",
  "space_guid": "space-dev",
  "parameters": {
    "database_name": "orders"
  }
}
```

This is a structural example, not production credentials or a real endpoint. The version value in the example only illustrates header placement; the client and broker must use a version supported by both parties.

### 3.5. Timeouts, Retries, and Idempotency

Calling a backing service can take significant time. HTTP clients need appropriate connection timeouts and response timeouts. If a timeout occurs, the client cannot conclude with certainty that the server did not execute the operation: the server may have completed it while the response was lost in transit.

Therefore, before retrying a state-mutating request, the broker must look up the instance or binding identifier, the operation state, and any stored result. Do not blindly retry a resource creation command. Business-level idempotency allows the same request to be resent without creating duplicate databases, users, or secrets.

## 4. JSON: The Data Format of the OSB API

JSON is the text format commonly used to exchange data in the OSB API. You need to recognize objects, arrays, strings, numbers, booleans, `null`, and how data types can be nested.

Example of part of a catalog:

```json
{
  "services": [
    {
      "id": "postgres-service",
      "name": "postgresql",
      "description": "Managed PostgreSQL",
      "bindable": true,
      "plans": [
        {
          "id": "small-plan",
          "name": "small",
          "description": "Development database"
        }
      ]
    }
  ]
}
```

`services` is an array. Each element is an object; `id`, `name`, and `description` are strings; `bindable` is a boolean; `plans` is another array of objects. When reading JSON, pay attention to distinguishing strings from numbers, `false` from `null`, objects from arrays, and missing fields from fields with a `null` value.

### 4.1. Mapping JSON to Java Objects

In Spring applications, Jackson is commonly used to serialize and deserialize JSON. The web framework can automatically convert a request body into a Java object based on the handler's parameter type.

Example DTO for part of a request:

```java
public record ProvisionRequest(
        String service_id,
        String plan_id,
        String organization_guid,
        String space_guid
) {}
```

The example above illustrates data mapping and is not a mandatory Spring Cloud Open Service Broker DTO. In real code, prefer data types and naming conventions that fit the project; you can use `@JsonProperty("service_id")` to map a JSON field name to a Java property such as `serviceId`.

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public record ProvisionInput(
        @JsonProperty("service_id") String serviceId,
        @JsonProperty("plan_id") String planId
) {}
```

Avoid receiving the entire JSON payload as a `Map<String, Object>` when the structure is well known and can be represented with a DTO. DTOs express the data contract, support validation, reduce manual casting, and make code easier to read. `Map` remains useful for extensible `parameters` or dynamic data, but its types and contents must be validated before use.

### 4.2. Validating Input Data

Syntactically valid JSON is not necessarily valid from a business standpoint. For instance, a request may contain a string `service_id` that does not exist in the catalog; `plan_id` may not belong to the chosen service; `storage_gb` may be negative or exceed quota.

Validate across multiple layers:

1. **Syntax and data types:** JSON parses cleanly and fields have appropriate types.
2. **Structural constraints:** required fields are present, and string lengths and formats are valid.
3. **Business rules:** service and plan exist, the plan belongs to the service, and parameters are supported.
4. **Policies and permissions:** the tenant has quota, the client has permission, and the current state permits the operation.

You can use Bean Validation with annotations such as `@NotBlank`, `@Min`, `@Max`, or custom validators. Do not rely on UI-side validation; the broker must validate on its own because requests can arrive from any client.

### 4.3. JSON Responses and Credentials

Upon a successful bind, the broker may return a `credentials` object containing a URL, username, password, or connection details suitable for the service type. The exact structure depends on the backing service and the published contract.

```json
{
  "credentials": {
    "uri": "postgresql://db.example.internal:5432/orders",
    "username": "orders_app",
    "password": "<secret>",
    "sslmode": "require"
  }
}
```

In the example, `<secret>` is merely a placeholder. Never hard-code passwords into source code, catalogs, shared fixtures, or logs. Control where credentials are generated, stored, returned, and revoked. Also avoid serializing internal attributes that are not part of the response contract simply because they exist on a Java entity.

## 5. Security: Authentication, Authorization, and Secret Management

A service broker can create, modify, and delete resources; a single security flaw can impact the data and costs of many applications. You must understand several fundamental concepts before implementation.

### 5.1. Authentication and Authorization

**Authentication** answers the question "who is the client?". **Authorization** answers the question "what is that client allowed to do?". These two steps complement each other.

The OSB API requires brokers to support HTTP Basic Authentication for broker-platform communication. Credentials are sent via the `Authorization` header; therefore, endpoints must be protected with HTTPS to prevent exposing credentials in transit. In real systems, credentials must be managed as secrets with rotation procedures and restricted access.

After authentication, the broker must still enforce authorization policies. Never assume that an authenticated client is allowed to act on every instance. Verify permissions for the corresponding tenant or scope, the relationship between the instance and its owner, and permission to execute the requested operation.

### 5.2. Principle of Least Privilege

The account the broker uses to call the backing service should only have the permissions it needs. If the broker only needs to create databases and users within a cluster, do not grant administrative privileges over the entire cloud account if the provider supports narrower permissions.

When creating a binding, credentials issued to an application should also follow least privilege. For example, a reporting application might only need `SELECT` permission; an order-writing application might need read and write permissions on a specific schema. Separating credentials per binding makes it possible to revoke one application's access without affecting other consumers.

### 5.3. Secret Management

Secrets include passwords, tokens, private keys, client secrets, and information that grants access to resources. Fundamental principles:

- Never commit secrets to Git or include real secrets in examples, documentation, or logs.
- Retrieve secrets from a secret manager or a secure provisioning mechanism of the deployment environment.
- Restrict read access to secrets and encrypt sensitive data at rest.
- Maintain procedures for rotating, revoking, and replacing credentials.
- Never include secrets in exception messages, traces, metric labels, or operation descriptions.
- Mask sensitive data in logs and control log retention periods.

### 5.4. Input Validation and Trust Boundary Protection

Fields such as `organization_guid`, `space_guid`, `instance_id`, and `parameters` are request-supplied data. They help identify context, but on their own they do not prove that the client owns the resource. The broker must cross-check them against the authenticated identity and stored ownership data.

Never concatenate parameters directly into SQL, shell commands, or URLs without validation. Use APIs or libraries with safe parameterization, validate value ranges, enforce request size limits, and set timeouts for dependencies. For errors returned to clients, provide only the information necessary for handling; internal details and secrets must remain within controlled observability systems.

## 6. Reactor: Asynchronous Processing in Spring

A broker operation may need to call multiple remote services: create a database, create a user, save an instance record, and update operation state. If these calls block threads for long periods, concurrent request capacity can degrade. Reactor provides a reactive programming model to represent one or more asynchronous results.

### 6.1. `Mono` and `Flux`

Reactor has two common publisher types:

| Type | Element Count | Example |
|---|---|---|
| `Mono<T>` | Zero or at most one element `T`, then completes. | Create a service instance, read an operation, or fetch a binding. |
| `Flux<T>` | Zero, one, or many elements `T`, then completes. | Read an event stream or a list of items from a reactive source. |

`Mono` and `Flux` describe a pipeline that will emit data, an error, or a completion signal. Declaring a pipeline does not mean the operation runs immediately; a publisher is typically executed when subscribed to by an orchestrating component such as WebFlux or another subscriber.

Example of a method calling a provider that returns a single result:

```java
import reactor.core.publisher.Mono;

public Mono<DatabaseInstance> provision(ProvisionCommand command) {
    return provider.createDatabase(command)
            .map(providerResult -> new DatabaseInstance(
                    command.instanceId(),
                    providerResult.resourceId()
            ));
}
```

`provider.createDatabase` is assumed to return `Mono<ProviderResult>`. `map` transforms the result from one type to another without creating an additional publisher layer.

### 6.2. Essential Operators

| Operator | Purpose | How to Think About It |
|---|---|---|
| `map` | Transform an element synchronously. | Construct `DatabaseInstance` from `ProviderResult`. |
| `flatMap` | Transform an element into another publisher and chain the pipeline. | After creating the database, call the API to create a user. |
| `filter` | Emit only elements matching a condition. | Proceed only when the plan is supported. |
| `switchIfEmpty` | Switch to an alternative publisher if the source completes with no element. | Return a business error when the instance is not found. |
| `onErrorResume` | Switch to another publisher when an error occurs. | Map a provider error to an appropriate business error. |
| `doOnNext` / `doOnError` | Perform side effects on signals. | Log sanitized status without sensitive data. |
| `timeout` | Limit how long to wait for the publisher. | Avoid waiting indefinitely for the provider. |

Example of chaining two asynchronous calls:

```java
public Mono<BindingResult> bind(BindCommand command) {
    return provider.createDatabaseUser(command)
            .flatMap(user -> provider.grantPermissions(command, user)
                    .map(ignored -> new BindingResult(
                            user.username(),
                            user.password()
                    )));
}
```

`flatMap` is required because both `createDatabaseUser` and `grantPermissions` return publishers. Using `map` here would produce a `Mono<Mono<...>>` instead of a flat pipeline.

### 6.3. Error Handling and Timeouts

Errors can occur when the provider is unavailable, a request times out, credentials are invalid, or an operation conflicts with the current state. The pipeline should map errors at the right boundaries: connection errors, provider authentication errors, parameter errors, and business errors require different handling.

```java
return provider.createDatabase(command)
        .timeout(Duration.ofSeconds(20))
        .onErrorResume(ProviderUnavailableException.class,
                error -> Mono.error(new ProvisionFailedException(
                        "Service provider is currently unavailable", error
                )));
```

This snippet illustrates setting a timeout and mapping an error type. In real code, determine which timeouts apply to connections, provider operations, and the overall operation; not every error should be retried. If the provider already executed the task while the response timed out, look up the state or use an idempotent identifier before resending a resource creation command.

### 6.4. Avoiding Thread Blocking in Reactive Pipelines

Calls such as `block()`, `blockFirst()`, or `blockLast()` wait for results synchronously. Calling them on a reactive request path can tie up threads and negate the benefits of the non-blocking model. Chain publishers with `map`, `flatMap`, and appropriate operators so the pipeline is orchestrated naturally.

If you must integrate a blocking library without a reactive API, isolate that call, schedule it on an appropriate scheduler, and bound concurrency. Do not arbitrarily offload every operation onto another scheduler, as doing so can increase resource usage and mask design issues.

### 6.5. Backpressure and Concurrency Limits

Backpressure is a mechanism allowing a consumer to signal its capacity to receive data from a publisher, which is especially useful for multi-element streams. In a service broker, it matters when processing event streams, batch tasks, or large resource lists. For resource creation/deletion operations, you also need to limit concurrent provider calls to avoid overloading the backing service.

Reactive programming does not automatically make an operation safe or idempotent. The broker must still persist state durably, track operations, handle partial failures, and control retries. Reactor helps express asynchronous flows; resource lifecycle correctness remains the responsibility of business design.

## 7. Putting It Together in a Provision Operation

Consider the workflow for provisioning a PostgreSQL instance:

1. The platform sends an HTTP `PUT` to the service instance endpoint, accompanied by the API version header and a JSON body.
2. The Spring application's transport layer authenticates the client, checks the API version, and routes the request to the corresponding Spring Cloud Open Service Broker handler.
3. The handler validates the service ID, plan ID, parameters, permissions, and instance state.
4. The application creates an operation and persists the `provisioning` state to the store.
5. The Reactor pipeline calls the provider to create the database, then saves the resource ID and updates the state.
6. If the operation finishes synchronously, the broker returns a success response per the contract. If accepted asynchronously, the broker returns an accepted status and an operation ID for the platform to poll.
7. If an error occurs, the broker persists an actionable error state, maps the error to an appropriate response, and avoids exposing secrets.

```mermaid
sequenceDiagram
    participant Platform as Platform
    participant Spring as Spring Boot / OSB handler
    participant Security as Security layer
    participant State as State repository
    participant Provider as Backing service

    Platform->>Spring: HTTP PUT + JSON
    Spring->>Security: Authenticate client and check permissions
    Security-->>Spring: Authentication result
    Spring->>State: Check instance and record operation
    State-->>Spring: Provisioning state
    Spring->>Provider: Reactive call to create database
    Provider-->>Spring: Result or error
    Spring->>State: Save result and state
    State-->>Spring: Saved
    Spring-->>Platform: HTTP response per OSB API
```

In this flow, Spring Boot manages the application and dependencies; HTTP defines communication; JSON carries data; security verifies the caller and protects information; and Reactor orchestrates asynchronous calls to the backing service. Without any one of these foundations, implementing and operating a broker becomes much harder to understand and maintain.

## 8. Self-Assessment Checklist Before the Implementation Section

You are ready to move on when you can do the following:

- [ ] Create and run a simple Spring Boot application.
- [ ] Explain `@SpringBootApplication`, beans, component scanning, and constructor injection.
- [ ] Read YAML configuration, understand profiles, and know how to inject secrets from the environment into the application.
- [ ] Use an HTTP client to send `GET`, `PUT`, `PATCH`, `DELETE` and inspect status codes, headers, and bodies.
- [ ] Explain the differences between `200`, `201`, `202`, `204`, `400`, `401`, `403`, `404`, `409`, and `5xx`.
- [ ] Read nested JSON and map JSON to Java DTOs using Jackson.
- [ ] Validate input data at both the structural and business levels.
- [ ] Distinguish between authentication and authorization and explain why HTTPS is required.
- [ ] Describe how to store, rotate, and revoke secrets without logging them.
- [ ] Write a `Mono` pipeline with `map`, `flatMap`, timeouts, and basic error handling.
- [ ] Explain why `block()` should not be called on a reactive request path.
- [ ] Describe how to retry safely when a resource creation call times out.

If you are not yet confident in an item, practice it with a small application before combining the components into a service broker. You do not need to build an entire broker during this review step; the goal is to understand how the foundational technologies cooperate within a single request.

## 9. Short Practice Exercises

### Exercise 1: Reading an HTTP Request

Given the request:

```http
GET /v2/catalog HTTP/1.1
Host: broker.local
X-Broker-API-Version: 2.17
Accept: application/json
Authorization: Basic <credentials>
```

Identify the method, path, the two headers indicating version/format, the authentication header, and why this request does not need a JSON body.

### Exercise 2: Validating JSON

Given the payload:

```json
{
  "service_id": "postgres-service",
  "plan_id": "small-plan",
  "parameters": {
    "storage_gb": -5
  }
}
```

This JSON is syntactically valid but may be invalid from a business perspective. Propose checks to reject negative storage, verify that the service/plan exists, and ensure the plan belongs to the corresponding service.

### Exercise 3: Chaining a Reactor Pipeline

Suppose `createDatabase(command)` returns `Mono<Database>` and `saveInstance(database)` returns `Mono<InstanceRecord>`. Write a pipeline that calls the two methods sequentially and returns `Mono<InstanceRecord>`. Then add a timeout and map provider errors to a business error.

Hint: use `flatMap` to chain the two publishers; use `timeout` to limit duration; use `onErrorResume` or an appropriate error-mapping mechanism to translate errors.

## Conclusion

Spring Boot provides the runtime and configuration foundation for the broker application; HTTP is the communication contract with the platform; JSON is the data format for the catalog and lifecycle operations; security protects clients, resources, and credentials; and Reactor coordinates asynchronous calls to the backing service. Once you understand how these five parts combine in a single request, you have the foundation to learn OSB API handlers, operation state management, provision/update/deprovision, and binding with Spring Cloud Open Service Broker.
