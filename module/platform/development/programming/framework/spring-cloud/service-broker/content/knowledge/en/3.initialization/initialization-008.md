# Building a Minimal Broker and Calling GET /v2/catalog

## Objectives and Scope

In the Spring Cloud Service Broker module, a service broker is an application sitting between a deployment platform and a service provisioning system. The broker advertises services that can be provisioned, describes available plans, and accepts lifecycle requests according to the Open Service Broker API (OSB API).

This lesson builds a minimal broker with Spring Boot and Spring Cloud Open Service Broker, declares a static catalog, starts the application, and calls the `GET /v2/catalog` endpoint. This initialization step verifies that three components are wired properly:

1. The Spring Boot application starts cleanly.
2. Spring Cloud Open Service Broker detects the `CatalogService` implementation and exposes the OSB API endpoints.
3. The platform or an HTTP tool can authenticate and read the catalog at `/v2/catalog`.

This scope tests only catalog publication. The broker does not provision databases, create bindings, or reclaim resources yet. Those operations require service implementations, state persistence, and backend adapters in subsequent lessons.

After completing this lesson, you will be able to explain the minimal structure of a broker, declare a service definition and service plan, run the application locally, inspect the HTTP response, and recognize common errors when the catalog endpoint fails.

## 1. Required Components

An initial broker requires the following components:

| Component | Role |
|---|---|
| Spring Boot application | Bootstraps the application, manages configuration, and provides dependency injection |
| Spring Cloud Open Service Broker | Provides HTTP integration and OSB API abstractions |
| `CatalogService` | Returns the list of service definitions and plans |
| Spring Security | Authenticates the platform when calling the broker |
| HTTP client | Sends a test `GET /v2/catalog` request |

Minimal processing flow:

~~~mermaid
flowchart LR
    CLIENT[Platform / curl] -->|HTTPS or local HTTP| SECURITY[Spring Security]
    SECURITY --> API[OSB API Endpoint]
    API --> CATALOG[CatalogService]
    CATALOG --> MODEL[Catalog]
    MODEL --> RESPONSE[JSON Response]
    RESPONSE --> CLIENT
~~~

Spring Cloud Open Service Broker integrates OSB API endpoints into the Spring application. Consequently, the broker's implementation focuses on the business abstractions required by the library. For this lesson, we only need to provide `CatalogService` so the catalog endpoint has data to return.

Do not create a custom REST controller mapped to `/v2/catalog`. Building your own endpoint may inadvertently bypass request/response rules, protocol version handling, or error handling already provided by the library.

## 2. Preparing the Spring Boot Project

### 2.1. Environment Requirements

Prepare:

- A JDK compatible with the project's Spring Boot version.
- Maven or Gradle matching your current build setup.
- An IDE or terminal to run the application.
- An HTTP client such as `curl`, `curl.exe` on Windows, Postman, or an IDE HTTP client.

Choose compatible versions of Spring Boot and Spring Cloud Open Service Broker. Do not randomly pick the latest version of each library, because Spring Cloud releases in release trains with specific compatibility matrices. If the project already has a Spring Cloud BOM, prefer the project's dependency management. Otherwise, select a release train compatible with your Spring Boot version and consult the library's version guide before locking versions.

### 2.2. Adding Dependencies

With Maven, the broker's core dependency looks like:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-open-service-broker</artifactId>
</dependency>
~~~

To protect endpoints with HTTP Basic in a test environment, add Spring Security:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
</dependency>
~~~

If the project manages Spring Cloud versions with a BOM, the dependency management section looks roughly like:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>SPRING_CLOUD_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

`SPRING_CLOUD_VERSION` is a placeholder for the release train compatible with your project's Spring Boot version. Never copy an illustrative version into a project without checking the compatibility matrix.

With Gradle, the core dependencies look like:

~~~groovy
dependencies {
    implementation("org.springframework.cloud:spring-cloud-starter-open-service-broker")
    implementation("org.springframework.boot:spring-boot-starter-security")
}
~~~

How versions or BOMs are declared in Gradle depends on the dependency management plugin used by your project. Stay consistent with your existing build configuration.

## 3. Creating the Spring Boot Application

A minimal main class:

~~~java
package com.example.broker;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ServiceBrokerApplication {

    public static void main(String[] args) {
        SpringApplication.run(ServiceBrokerApplication.class, args);
    }
}
~~~

Spring Boot scans components in the current package and its sub-packages. Therefore, place the `CatalogService` implementation in `com.example.broker` or a sub-package so component scanning discovers the bean.

Illustrative source layout:

~~~text
src/main/java/
└── com/example/broker/
    ├── ServiceBrokerApplication.java
    └── catalog/
        └── DemoCatalogService.java

src/main/resources/
└── application.yml
~~~

This is a small starter layout. As the broker grows, you can separate catalog, service instance, binding, domain, persistence, and backend adapters into dedicated packages.

## 4. Declaring the First Catalog

### 4.1. What Does a Catalog Contain?

A catalog is the list of services a broker advertises to the platform. A catalog consists of one or more service definitions. Each service definition describes a service type and contains selectable service plans.

Key concepts:

- **Service definition:** product definition, such as a managed PostgreSQL service.
- **Service ID:** stable identifier for the service definition. The platform sends this ID in lifecycle requests.
- **Service plan:** a tier or configuration of the service, such as `development` or `production`.
- **Plan ID:** stable identifier for the plan.
- **Bindable:** indicates whether the service supports creating service bindings.

In this example, the broker advertises one PostgreSQL service with a `development` plan. We set `bindable=false` because this lesson has not implemented service binding yet. The catalog must accurately reflect the broker's current capabilities—never enable a capability just to make an example look more complete.

### 4.2. Implementing CatalogService

Create the `DemoCatalogService` class:

~~~java
package com.example.broker.catalog;

import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.cloud.servicebroker.model.catalog.Catalog;
import org.springframework.cloud.servicebroker.model.catalog.Plan;
import org.springframework.cloud.servicebroker.model.catalog.ServiceDefinition;
import org.springframework.cloud.servicebroker.service.CatalogService;

import reactor.core.publisher.Mono;

@Service
public class DemoCatalogService implements CatalogService {

    private final Catalog catalog;

    public DemoCatalogService() {
        Plan developmentPlan = Plan.builder()
                .id("2b10d3a0-40a0-4b19-a0f4-12a9b8000001")
                .name("development")
                .description("PostgreSQL plan for development environment")
                .build();

        ServiceDefinition postgresql = ServiceDefinition.builder()
                .id("8b5d3d7a-1f10-4b2c-9e70-7f4e8d0a1001")
                .name("managed-postgresql")
                .description("PostgreSQL database managed by the broker")
                .bindable(false)
                .plans(List.of(developmentPlan))
                .build();

        this.catalog = Catalog.builder()
                .serviceDefinitions(List.of(postgresql))
                .build();
    }

    @Override
    public Mono<Catalog> getCatalog() {
        return Mono.just(catalog);
    }
}
~~~

The implementation constructs the catalog when Spring initializes the bean and returns it wrapped in a `Mono`. This is Spring Cloud Open Service Broker's reactive return type. For a static catalog, `Mono.just` is appropriate because the data is already in memory.

Important points to note:

- Service IDs and plan IDs must remain stable across restarts.
- Every plan must belong to a specific service definition.
- Names and descriptions should help users understand the service's purpose.
- `bindable=false` reflects that no binding flow exists yet.
- Never generate random IDs on each `getCatalog` call; the platform stores these IDs to reference in subsequent requests.

If your project's library version changes packages or builder signatures, consult the API for the exact dependency version in use. Do not mix classes from different versions.

### 4.3. Registering CatalogService with Spring

The `@Service` annotation instructs Spring to create a bean for `DemoCatalogService`. Spring Cloud Open Service Broker uses the `CatalogService` bean to retrieve the catalog when receiving a `GET /v2/catalog` request.

A common mistake is writing the class properly but placing it outside component scan scope or forgetting the bean registration annotation. In that case, the endpoint may exist, yet the application finds no implementation to return the catalog.

You can use `@Bean` configuration instead of `@Service` if you prefer managing the catalog in a configuration class. There should be only one primary `CatalogService` implementation for the catalog the broker advertises, unless your library version and application architecture intentionally support another split.

## 5. Configuring the Port and Local Authentication

Create `application.yml`:

~~~yaml
server:
  port: 8080

spring:
  application:
    name: service-broker
  security:
    user:
      name: broker-local
      password: local-dev-only
~~~

With the Spring Security dependency and user configuration above, Spring Boot protects HTTP endpoints with HTTP Basic via default auto-configuration. When calling the endpoint, you must send the matching username and password.

The `local-dev-only` value is strictly for testing on a personal machine. When running in shared or production environments, supply secrets via environment variables or a secret manager, enable TLS, and configure authentication according to the platform's security requirements.

Key notes:

- Never commit real passwords to the repository.
- Never reuse a single shared local account across multiple production platforms.
- Restrict the broker account's permissions to only the required scope.
- Never disable authentication just to make catalog requests work.
- When deploying behind a reverse proxy, verify TLS configuration and safe header forwarding.

In production environments, you may need a custom `SecurityFilterChain` to explicitly specify authentication mechanisms, access rules, and CSRF policies for API endpoints. That configuration must match your Spring Security version and the authentication mechanism supported by the platform.

## 6. Starting the Broker

With Maven Wrapper on Windows:

~~~powershell
.\mvnw.cmd spring-boot:run
~~~

With Maven on Linux or macOS:

~~~bash
./mvnw spring-boot:run
~~~

If the project uses Gradle Wrapper:

~~~powershell
.\gradlew.bat bootRun
~~~

~~~bash
./gradlew bootRun
~~~

Pick the command matching your project's actual build system. When the application starts successfully, Spring Boot logs indicate the application is running and which HTTP port it is listening on. If port 8080 is already in use, change `server.port` in `application.yml` or pass the corresponding setting at launch.

When the application fails to start:

1. Check the JDK version and Spring Boot version.
2. Check that the Spring Cloud Open Service Broker dependency resolved properly.
3. Check dependency management for version conflicts.
4. Check for compilation errors in `DemoCatalogService`.
5. Check that the `CatalogService` bean was picked up by component scanning.
6. Check whether another process is occupying `server.port`.

Do not begin HTTP testing before the application finishes starting up.

## 7. Testing GET /v2/catalog

### 7.1. Request with curl

Open a separate terminal from the one running the broker and send the request:

~~~bash
curl -i -u broker-local:local-dev-only -H "Accept: application/json" -H "X-Broker-API-Version: 2.16" http://localhost:8080/v2/catalog
~~~

The `X-Broker-API-Version` header illustrates the OSB API version requested by the client. Replace this value with a version supported by both your broker library version and the target platform. For local environments, plain HTTP is used for workstation testing. In real deployments, broker endpoints must be protected with HTTPS.

In Windows PowerShell, invoke `curl.exe` to run the actual `curl` binary rather than the `Invoke-WebRequest` alias:

~~~powershell
curl.exe -i -u broker-local:local-dev-only -H "Accept: application/json" -H "X-Broker-API-Version: 2.16" http://localhost:8080/v2/catalog
~~~

Never leave real passwords in shell history or shared documentation. Configure local environment variables or use your HTTP tool's secure secret input features.

### 7.2. Expected Response

If authentication succeeds and `CatalogService` is registered, the server returns `HTTP 200 OK` with the catalog JSON. The response structure looks like:

~~~json
{
  "services": [
    {
      "id": "8b5d3d7a-1f10-4b2c-9e70-7f4e8d0a1001",
      "name": "managed-postgresql",
      "description": "PostgreSQL database managed by the broker",
      "bindable": false,
      "plans": [
        {
          "id": "2b10d3a0-40a0-4b19-a0f4-12a9b8000001",
          "name": "development",
          "description": "PostgreSQL plan for development environment"
        }
      ]
    }
  ]
}
~~~

The actual response may contain additional metadata or capability fields depending on configuration and library version. What you need to verify in the smoke test:

- HTTP status is `200`.
- JSON contains the `services` array.
- Service ID and service name match what was declared.
- The service has at least one plan with a stable plan ID.
- `bindable` is `false` because binding is not implemented yet.
- The response contains no passwords or secrets.

### 7.3. Testing with an HTTP Client

In Postman or an IDE HTTP client, create a request:

| Property | Value |
|---|---|
| Method | `GET` |
| URL | `http://localhost:8080/v2/catalog` |
| Authorization | Basic Auth |
| Username | `broker-local` |
| Password | Configured local password value |
| Accept | `application/json` |
| `X-Broker-API-Version` | OSB API version supported by the broker |

Send the request and compare the response with the catalog declared in `DemoCatalogService`. For local development, you can keep the request in a collection to rerun after modifying the catalog.

## 8. Interpreting Smoke Test Results

`GET /v2/catalog` is the broker's first verification step because it confirms the application can advertise its service catalog over the OSB API protocol.

| Result | Possible Meaning | What to Check |
|---|---|---|
| `200 OK` | Request processed and catalog returned | Verify service ID, plan ID, and capabilities |
| `401 Unauthorized` | Missing or invalid authentication credentials | Check Basic Auth and local secret |
| `403 Forbidden` | Authenticated but not permitted to access | Check authorization configuration |
| `404 Not Found` | Path is not mapped | Check starter, auto-configuration, and path |
| `406 Not Acceptable` | Server cannot produce the requested media type | Check `Accept` header |
| `5xx` | Error inside the application or catalog processing | Read server logs and inspect the `CatalogService` bean |

Specific root causes:

**`401 Unauthorized`:** the request lacks an `Authorization` header or the username/password does not match configuration. If the application uses Spring Security, inspect user settings and check whether custom security configuration overrides auto-configuration.

**`404 Not Found`:** the Open Service Broker dependency may not be added properly, auto-configuration did not trigger, or the URL includes a context path. Check effective endpoints and startup logs.

**`500 Internal Server Error`:** `CatalogService` may throw an exception while constructing the catalog or a required value may be missing. Inspect the server-side stack trace; never include stack traces in responses sent to the platform.

**Empty catalog:** check the `serviceDefinitions` list passed into `Catalog.builder`. An empty catalog may be structurally valid JSON, but it is useless to platform users.

**Newly declared service missing:** verify the bean is created by Spring, `getCatalog` returns the right object, and the application is running with the intended profile/configuration.

## 9. Why Must the Catalog Be Stable?

The platform does not display the catalog only once. It may fetch the catalog when registering the broker, refreshing service listings, or during normal operations. Afterward, the platform sends service IDs and plan IDs in provision, update, or deprovision requests.

If the broker generates new IDs on every restart, the platform can no longer accurately reference previously created service instances. Therefore:

- Use stable IDs for service definitions and plans.
- Never generate random UUIDs inside `getCatalog`.
- Do not change IDs simply because a display name changed.
- If a plan's semantics change, consider publishing a new plan.
- Only advertise capabilities that the broker actually implements.

Service and plan names can be refined for readability, but IDs are protocol identifiers and must be managed as long-lived compatibility data.

## 10. From a Minimal Broker to a Full-Lifecycle Broker

Once `GET /v2/catalog` works, you can expand the broker capability by capability:

~~~mermaid
flowchart TD
    A[Spring Boot startup] --> B[CatalogService]
    B --> C[GET /v2/catalog working]
    C --> D[ServiceInstanceService]
    D --> E[Provision / Retrieve / Update / Deprovision]
    E --> F[Persistence and Operation State]
    F --> G[Async Worker, Retry, Reconciliation]
    G --> H[Binding Service]
    H --> I[Credentials and Unbind]
    I --> J[Backend Adapters]
    J --> K[Cloud Foundry / Kubernetes / Resource APIs]
~~~

Expansion steps can be organized as follows:

1. **Service instance:** implement the service handling provision and deprovision; validate service ID, plan ID, instance ID, and parameters.
2. **Persistence:** persist instances, tenants, plans, backend references, and states in a database.
3. **Async operation:** add operation records and workers when backend provisioning takes significant time.
4. **Idempotency:** handle retried requests with stable identifiers, unique constraints, and backend state verification.
5. **Binding:** create per-consumer credentials and revoke credentials on unbind.
6. **Backend adapter:** connect to PostgreSQL, Redis, queues, object storage, or Kubernetes.
7. **Security and observability:** finalize authentication, tenant authorization, secret management, auditing, metrics, and tracing.
8. **Platform integration:** register the broker with Cloud Foundry or build controllers/adapters for Kubernetes integration.

Each stage should have independent verification. For example, before attempting provisioning through the platform, verify the catalog returns the right service ID and plan ID; before attempting binding, confirm the instance is READY and the backend can create dedicated credentials.

## 11. Limitations of the Broker in This Exercise

The broker in this lesson only publishes a catalog. Receiving `HTTP 200` from `GET /v2/catalog` does not prove the full service lifecycle works.

In this state:

- The platform can read service definitions and plans.
- The broker has no logic to create service instances yet.
- The broker does not persist instance or operation state yet.
- The broker does not handle updates or deprovisioning yet.
- The broker does not create bindings or return credentials yet.
- No adapter connects to an underlying resource system yet.

Therefore, do not register this broker as a production service capable of actual provisioning. When the platform sends lifecycle requests the broker has not implemented yet, requests will fail or lack an appropriate service handler.

The minimal catalog is the foundation for verifying protocol integration and continuing development. It also helps the team align on service names, service IDs, plan IDs, and capabilities before implementing the backend.

## Conclusion

A minimal Spring Cloud broker requires a Spring Boot application, the Spring Cloud Open Service Broker dependency, a `CatalogService` implementation, and authentication configuration for platform requests. When the application starts, the library exposes `GET /v2/catalog` and invokes `CatalogService` to produce the JSON response.

The smoke test succeeds when the request authenticates, the endpoint returns `HTTP 200`, and the response contains the exact declared service definitions and service plans. This is an essential initialization milestone before building out the service instance lifecycle, durable operations, asynchronous processing, idempotency, binding, and backend adapters for Cloud Foundry or Kubernetes.
