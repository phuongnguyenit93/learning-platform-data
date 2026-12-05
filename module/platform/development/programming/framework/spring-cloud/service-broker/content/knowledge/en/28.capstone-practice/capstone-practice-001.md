# Building a Minimal Broker with a Static Catalog and a Mock Provider

In this capstone, you will build a small service broker using Spring Boot and Spring Cloud Open Service Broker. The broker publishes a mock PostgreSQL service along with a static service plan, receives requests to create service instances, creates bindings containing credentials, revokes bindings, and deprovisions instances. A mock provider layer keeps data in memory so you can observe the full OSB flow without installing a database or connecting to a real cloud provider.

This hands-on exercise focuses on how the components work together: the catalog describes the service that the platform can select; ServiceInstanceService manages instances; ServiceInstanceBindingService issues and revokes credentials; the provider adapter simulates side effects; Spring Security protects the endpoints; and tests verify responses along with idempotency. Operations in this exercise run synchronously for easy tracking. Once you understand the basic flow, you can extend it to a persistent database, asynchronous operations, workers, and a real provider.

The final result is an application with a /v2/catalog endpoint and lifecycle endpoints according to the Open Service Broker API (OSB API). You can call them with curl, observe HTTP status codes, test repeated requests, and verify that mock resources are cleaned up upon deletion.

## 1. Capstone Objectives and Scope

After completing this exercise, you will be able to:

- Initialize a Spring Boot application with Spring Cloud Open Service Broker.
- Publish a static catalog containing a service definition and a service plan.
- Implement service instance provisioning and deprovisioning.
- Implement binding creation and binding deletion for application consumers.
- Generate mock credentials and return them in the binding response.
- Store instance/binding state in a mock provider.
- Handle repeated requests according to the idempotency principle.
- Map resource conflicts to the appropriate OSB exceptions.
- Protect /v2/** with HTTP Basic authentication for the hands-on environment.
- Test the catalog and the entire lifecycle using HTTP requests.

The capstone only implements operations published by the catalog. The catalog does not enable plan updates, instance retrieval, or binding retrieval, so the application does not need to implement the corresponding methods yet. Provisioning, deprovisioning, binding, and unbinding all run synchronously; there is no last_operation in this first version.

### Mock Service Model

| Component | Value |
|---|---|
| Service ID | mock-postgres |
| Service name | mock-postgres |
| Plan ID | sandbox |
| Plan name | sandbox |
| Bindable service | Yes |
| Provider | MockDatabaseProvider |
| Instance state | In-memory map |
| Binding credentials | Mock URI, username, and password |
| Async operation | Not enabled |
| Persistence | Exists only for the process lifetime |

The provider does not create a real PostgreSQL database. The URI uses a hostname in the .invalid domain, so the credentials in the example cannot connect to a real system. Do not use this code to issue production credentials.

## 2. Architecture and Processing Flow

Spring Cloud Open Service Broker provides the HTTP controllers, models, and auto-configuration for the OSB API. You focus on writing the Spring beans that implement the catalog and service interfaces.

~~~mermaid
flowchart TD
    Platform["Platform / curl client"] -->|"GET /v2/catalog"| Catalog["Catalog bean"]
    Platform -->|"PUT /service_instances/{id}"| InstanceService["MockServiceInstanceService"]
    Platform -->|"PUT /service_bindings/{id}"| BindingService["MockServiceInstanceBindingService"]
    Platform -->|"DELETE binding / instance"| BindingService
    InstanceService --> Provider["MockDatabaseProvider"]
    BindingService --> Provider
    Provider --> Instances[("In-memory instances")]
    Provider --> Bindings[("In-memory bindings")]
~~~

Provisioning flow:

1. The platform sends PUT /v2/service_instances/{instance_id} with service_id, plan_id, and parameters.
2. Spring Cloud Open Service Broker validates the request and resolves the service/plan from the catalog.
3. MockServiceInstanceService calls MockDatabaseProvider.provision().
4. The provider creates a mock database reference or recognizes that the request has already been executed.
5. The broker returns a synchronous response.

Binding flow:

1. The platform sends PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}.
2. The binding service checks the instance and app GUID.
3. The provider generates a mock username/password and stores them by the instance/binding pair.
4. The broker returns credentials to the platform.
5. Upon unbinding, the provider removes the exact credentials for that binding.

Deprovisioning flow:

1. The platform removes active bindings.
2. The platform sends DELETE /v2/service_instances/{instance_id}.
3. The provider deletes the instance and cleans up any remaining bindings for that instance.
4. The broker returns the completion result.

## 3. Choosing Versions and Creating the Project

The example below uses Java 17, Spring Boot 4.1.2, and Spring Cloud Open Service Broker 5.2.1. Release 5.2.1 is built with Spring Boot 4.1.2, requires Java 17 or higher, and supports OSB API v2.17. When upgrading versions, check the Spring Cloud Open Service Broker compatibility matrix instead of upgrading the starter alone without checking Spring Boot.

Create a Maven project with the following dependencies:

- Spring Web to run an HTTP server with Spring MVC.
- Spring Cloud Open Service Broker to provide the OSB API.
- Spring Security to protect the broker endpoints.
- Spring Boot Test to write unit/integration tests.

Directory structure:

~~~text
mock-service-broker/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/com/example/mockbroker/
    │   │   ├── BrokerApplication.java
    │   │   ├── config/
    │   │   │   ├── CatalogConfiguration.java
    │   │   │   ├── BrokerSecurityConfiguration.java
    │   │   │   └── BrokerSecurityProperties.java
    │   │   ├── provider/
    │   │   │   └── MockDatabaseProvider.java
    │   │   └── service/
    │   │       ├── MockServiceInstanceService.java
    │   │       └── MockServiceInstanceBindingService.java
    │   └── resources/
    │       └── application.yml
    └── test/
        └── java/com/example/mockbroker/provider/
            └── MockDatabaseProviderTest.java
~~~

### 3.1. Maven Dependencies

Create pom.xml:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.1.2</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>mock-service-broker</artifactId>
    <version>0.1.0-SNAPSHOT</version>
    <name>mock-service-broker</name>
    <description>Minimal OSB broker with a mock database provider</description>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-starter-open-service-broker</artifactId>
            <version>5.2.1</version>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-security</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

### 3.2. Main Application

Create BrokerApplication.java:

~~~java
package com.example.mockbroker;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class BrokerApplication {

    public static void main(String[] args) {
        SpringApplication.run(BrokerApplication.class, args);
    }
}
~~~

@SpringBootApplication enables component scanning and auto-configuration. The Open Service Broker starter registers the OSB controllers when the application has Spring Web. @ConfigurationPropertiesScan discovers the record-based security configuration introduced later.

## 4. Declaring a Static Catalog

The catalog is metadata the platform uses to display service offerings and plans. In this capstone, the catalog has only one service and one plan. Because the content does not vary by request or tenant, providing a Catalog bean is the simplest approach.

Create CatalogConfiguration.java:

~~~java
package com.example.mockbroker.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.cloud.servicebroker.model.catalog.Catalog;
import org.springframework.cloud.servicebroker.model.catalog.Plan;
import org.springframework.cloud.servicebroker.model.catalog.ServiceDefinition;

@Configuration
public class CatalogConfiguration {

    @Bean
    public Catalog catalog() {
        Plan sandboxPlan = Plan.builder()
                .id("sandbox")
                .name("sandbox")
                .description("Mock PostgreSQL plan for hands-on practice")
                .free(true)
                .build();

        ServiceDefinition postgresService = ServiceDefinition.builder()
                .id("mock-postgres")
                .name("mock-postgres")
                .description("In-memory mocked PostgreSQL service")
                .bindable(true)
                .tags("database", "postgresql", "mock")
                .plans(sandboxPlan)
                .build();

        return Catalog.builder()
                .serviceDefinitions(postgresService)
                .build();
    }
}
~~~

Key fields to understand:

- The id of a service and plan is a stable identifier that the platform stores in the service instance.
- name is the display name in the marketplace.
- description describes the capabilities and limitations of the service.
- bindable(true) indicates that the service supports application binding.
- plans(...) publishes the configuration options the platform can offer to users.
- free(true) declares that the plan has no charge in the sample catalog.

Neither plan_updateable nor instances_retrievable is enabled in this exercise. Therefore, the broker does not advertise plan updates or service instance fetching. If you enable these capabilities later, you must implement the corresponding methods in the service interface and add tests.

Once the application starts, the framework provides the GET /v2/catalog endpoint. You do not need to write a controller for this endpoint yourself.

## 5. Creating the Mock PostgreSQL Provider

The provider adapter represents the real system managed by the broker. In production, an adapter might call a cloud database API, a Kubernetes operator, an internal provisioning system, or a vendor SDK. In this capstone, MockDatabaseProvider simulates those side effects using two maps:

- instances: stores provisioned service instances.
- bindings: stores credentials keyed by instance ID and binding ID.

Operations are marked synchronized so two concurrent requests in the same JVM cannot create the same instance or binding simultaneously. This is only concurrency protection for a single-process exercise; it does not replace transactions or distributed locks when running multiple replicas.

Create MockDatabaseProvider.java:

~~~java
package com.example.mockbroker.provider;

import org.springframework.stereotype.Component;

import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

@Component
public class MockDatabaseProvider {

    private final Map<String, MockInstance> instances = new HashMap<>();
    private final Map<BindingKey, MockBinding> bindings = new HashMap<>();

    public synchronized ProvisionResult provision(
            String instanceId,
            String serviceId,
            String planId,
            Map<String, Object> parameters) {

        Map<String, Object> requestedParameters = immutableCopy(parameters);
        MockInstance existing = instances.get(instanceId);

        if (existing != null) {
            boolean sameRequest =
                    existing.serviceId().equals(serviceId)
                    && existing.planId().equals(planId)
                    && existing.parameters().equals(requestedParameters);

            if (sameRequest) {
                return new ProvisionResult(true, existing.databaseName());
            }

            throw new InstanceConflictException();
        }

        String databaseName = "db_" + randomSuffix();

        MockInstance created = new MockInstance(
                serviceId,
                planId,
                requestedParameters,
                databaseName
        );

        instances.put(instanceId, created);
        return new ProvisionResult(false, databaseName);
    }

    public synchronized boolean deprovision(String instanceId) {
        boolean instanceExisted = instances.remove(instanceId) != null;

        Set<BindingKey> orphanBindings = new HashSet<>();
        for (BindingKey key : bindings.keySet()) {
            if (key.instanceId().equals(instanceId)) {
                orphanBindings.add(key);
            }
        }

        orphanBindings.forEach(bindings::remove);
        return instanceExisted;
    }

    public synchronized BindingResult bind(
            String instanceId,
            String bindingId,
            String appGuid,
            Map<String, Object> parameters) {

        MockInstance instance = instances.get(instanceId);
        if (instance == null) {
            throw new InstanceMissingException();
        }

        BindingKey key = new BindingKey(instanceId, bindingId);
        Map<String, Object> requestedParameters = immutableCopy(parameters);
        MockBinding existing = bindings.get(key);

        if (existing != null) {
            boolean sameRequest =
                    Objects.equals(existing.appGuid(), appGuid)
                    && existing.parameters().equals(requestedParameters);

            if (sameRequest) {
                return new BindingResult(true, existing.credentials());
            }

            throw new BindingConflictException();
        }

        String username = "mock_user_" + randomSuffix();
        String password = UUID.randomUUID().toString();

        Map<String, String> credentials = Map.of(
                "uri", "jdbc:postgresql://mock-db.invalid:5432/"
                        + instance.databaseName(),
                "username", username,
                "password", password
        );

        MockBinding created = new MockBinding(
                appGuid,
                requestedParameters,
                credentials
        );

        bindings.put(key, created);
        return new BindingResult(false, credentials);
    }

    public synchronized boolean unbind(
            String instanceId,
            String bindingId) {

        return bindings.remove(new BindingKey(instanceId, bindingId)) != null;
    }

    public synchronized boolean instanceExists(String instanceId) {
        return instances.containsKey(instanceId);
    }

    public synchronized boolean bindingExists(
            String instanceId,
            String bindingId) {

        return bindings.containsKey(new BindingKey(instanceId, bindingId));
    }

    private static Map<String, Object> immutableCopy(
            Map<String, Object> source) {

        if (source == null || source.isEmpty()) {
            return Map.of();
        }

        return Collections.unmodifiableMap(new HashMap<>(source));
    }

    private static String randomSuffix() {
        return UUID.randomUUID()
                .toString()
                .replace("-", "")
                .substring(0, 12);
    }

    public record ProvisionResult(
            boolean instanceExisted,
            String databaseName) {
    }

    public record BindingResult(
            boolean bindingExisted,
            Map<String, String> credentials) {
    }

    private record MockInstance(
            String serviceId,
            String planId,
            Map<String, Object> parameters,
            String databaseName) {
    }

    private record BindingKey(
            String instanceId,
            String bindingId) {
    }

    private record MockBinding(
            String appGuid,
            Map<String, Object> parameters,
            Map<String, String> credentials) {
    }

    public static class InstanceConflictException
            extends RuntimeException {
    }

    public static class InstanceMissingException
            extends RuntimeException {
    }

    public static class BindingConflictException
            extends RuntimeException {
    }
}
~~~

### 5.1. Understanding How the Provider Handles Idempotency

provision() uses the instance ID as the key. If the key does not exist yet, the provider creates the instance and returns instanceExisted=false. If a repeated request has the same service ID, plan ID, and parameters, the provider returns the stored result with instanceExisted=true. If the ID is the same but the content differs, the provider throws InstanceConflictException.

bind() uses the pair of instance ID and binding ID as the key. When a repeated request has the same app GUID and parameters, the provider returns the previously generated credentials. Thus, a retry does not create a new username/password and does not break connectivity for a consumer already using the old binding.

The provider handles unbind and deprovision idempotently at the state layer: the first call deletes the resource, and subsequent calls recognize that the resource is already gone. The service layer maps the missing binding or instance case to an OSB exception so the framework returns HTTP 410 Gone. deprovision() also cleans up any remaining bindings belonging to that instance. In the standard flow, the platform calls delete binding before deprovision; this extra cleanup ensures the mock provider does not leave orphan bindings behind.

### 5.2. Limitations of the In-Memory Provider

The maps exist only in the JVM. When the application restarts, all instances and bindings disappear. If you run two replicas, each replica has its own maps and results will be inconsistent. Therefore:

- Run only a single process when practicing the capstone.
- Do not use this provider to register with a production platform.
- Do not use mock credentials for real data.
- When extending the exercise, replace the maps with a shared repository/database and manage secrets with a secret manager.

## 6. Implementing ServiceInstanceService

ServiceInstanceService handles provision, update, and deprovision requests. Since the catalog does not enable plan updates, the capstone only overrides createServiceInstance() and deleteServiceInstance().

Create MockServiceInstanceService.java:

~~~java
package com.example.mockbroker.service;

import com.example.mockbroker.provider.MockDatabaseProvider;
import org.springframework.cloud.servicebroker.exception.ServiceInstanceExistsException;
import org.springframework.cloud.servicebroker.exception.ServiceInstanceDoesNotExistException;
import org.springframework.cloud.servicebroker.model.instance.CreateServiceInstanceRequest;
import org.springframework.cloud.servicebroker.model.instance.CreateServiceInstanceResponse;
import org.springframework.cloud.servicebroker.model.instance.DeleteServiceInstanceRequest;
import org.springframework.cloud.servicebroker.model.instance.DeleteServiceInstanceResponse;
import org.springframework.cloud.servicebroker.service.ServiceInstanceService;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class MockServiceInstanceService
        implements ServiceInstanceService {

    private final MockDatabaseProvider provider;

    public MockServiceInstanceService(
            MockDatabaseProvider provider) {
        this.provider = provider;
    }

    @Override
    public Mono<CreateServiceInstanceResponse> createServiceInstance(
            CreateServiceInstanceRequest request) {

        return Mono.fromCallable(() -> {
            try {
                MockDatabaseProvider.ProvisionResult result =
                        provider.provision(
                                request.getServiceInstanceId(),
                                request.getServiceDefinitionId(),
                                request.getPlanId(),
                                request.getParameters()
                        );

                return CreateServiceInstanceResponse.builder()
                        .instanceExisted(result.instanceExisted())
                        .build();

            } catch (MockDatabaseProvider.InstanceConflictException ex) {
                throw new ServiceInstanceExistsException(
                        request.getServiceInstanceId(),
                        request.getServiceDefinitionId()
                );
            }
        });
    }

    @Override
    public Mono<DeleteServiceInstanceResponse> deleteServiceInstance(
            DeleteServiceInstanceRequest request) {

        return Mono.fromCallable(() -> {
            boolean deleted = provider.deprovision(
                    request.getServiceInstanceId());
            if (!deleted) {
                throw new ServiceInstanceDoesNotExistException(
                        request.getServiceInstanceId());
            }

            return DeleteServiceInstanceResponse.builder().build();
        });
    }
}
~~~

Key points to note:

- Mono.fromCallable() creates a reactive publisher holding the result of the synchronous operation.
- instanceExisted(false) indicates the provider just created the resource; the framework returns HTTP 201 Created.
- instanceExisted(true) indicates a resource with the same request already exists; the framework returns HTTP 200 OK.
- ServiceInstanceExistsException represents the case where the instance ID is the same but the request has a different service, plan, or parameters; the framework maps this to HTTP 409 Conflict.
- Deprovision calls the provider to revoke the resource before returning the response.

In a real application, deprovision must handle errors from the provider and only report success once the resource state is confirmed. Never swallow exceptions and return a success response.

## 7. Implementing ServiceInstanceBindingService

A binding provides connection information to a consumer. For an application binding, the broker typically returns credentials in the response. The broker must retain credentials long enough so retries for the same binding return the exact same set of issued credentials, while revoking them upon unbind.

Create MockServiceInstanceBindingService.java:

~~~java
package com.example.mockbroker.service;

import com.example.mockbroker.provider.MockDatabaseProvider;
import org.springframework.cloud.servicebroker.exception.ServiceInstanceBindingExistsException;
import org.springframework.cloud.servicebroker.exception.ServiceInstanceBindingDoesNotExistException;
import org.springframework.cloud.servicebroker.exception.ServiceInstanceDoesNotExistException;
import org.springframework.cloud.servicebroker.model.binding.BindResource;
import org.springframework.cloud.servicebroker.model.binding.CreateServiceInstanceAppBindingResponse;
import org.springframework.cloud.servicebroker.model.binding.CreateServiceInstanceBindingRequest;
import org.springframework.cloud.servicebroker.model.binding.CreateServiceInstanceBindingResponse;
import org.springframework.cloud.servicebroker.model.binding.DeleteServiceInstanceBindingRequest;
import org.springframework.cloud.servicebroker.model.binding.DeleteServiceInstanceBindingResponse;
import org.springframework.cloud.servicebroker.service.ServiceInstanceBindingService;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class MockServiceInstanceBindingService
        implements ServiceInstanceBindingService {

    private final MockDatabaseProvider provider;

    public MockServiceInstanceBindingService(
            MockDatabaseProvider provider) {
        this.provider = provider;
    }

    @Override
    public Mono<CreateServiceInstanceBindingResponse>
    createServiceInstanceBinding(
            CreateServiceInstanceBindingRequest request) {

        return Mono.fromCallable(() -> {
            try {
                BindResource bindResource = request.getBindResource();
                String appGuid = bindResource == null
                        ? null
                        : bindResource.getAppGuid();

                MockDatabaseProvider.BindingResult result =
                        provider.bind(
                                request.getServiceInstanceId(),
                                request.getBindingId(),
                                appGuid,
                                request.getParameters()
                        );

                return (CreateServiceInstanceBindingResponse)
                        CreateServiceInstanceAppBindingResponse.builder()
                                .credentials(
                                        "uri",
                                        result.credentials().get("uri")
                                )
                                .credentials(
                                        "username",
                                        result.credentials().get("username")
                                )
                                .credentials(
                                        "password",
                                        result.credentials().get("password")
                                )
                                .bindingExisted(result.bindingExisted())
                                .build();

            } catch (MockDatabaseProvider.InstanceMissingException ex) {
                throw new ServiceInstanceDoesNotExistException(
                        request.getServiceInstanceId()
                );

            } catch (MockDatabaseProvider.BindingConflictException ex) {
                throw new ServiceInstanceBindingExistsException(
                        request.getServiceInstanceId(),
                        request.getBindingId()
                );
            }
        });
    }

    @Override
    public Mono<DeleteServiceInstanceBindingResponse>
    deleteServiceInstanceBinding(
            DeleteServiceInstanceBindingRequest request) {

        return Mono.fromCallable(() -> {
            boolean deleted = provider.unbind(
                    request.getServiceInstanceId(),
                    request.getBindingId()
            );
            if (!deleted) {
                throw new ServiceInstanceBindingDoesNotExistException(
                        request.getBindingId());
            }

            return DeleteServiceInstanceBindingResponse.builder().build();
        });
    }
}
~~~

CreateServiceInstanceAppBindingResponse is the response for an application binding. Credentials are returned as an object in the body. In practice, the platform can inject them into the application environment, such as VCAP_SERVICES on Cloud Foundry.

The framework provides default methods for binding retrieval and last operation. Since the capstone does not advertise bindings_retrievable and does not use asynchronous binding, there is no need to override those two methods.

## 8. Securing Broker Endpoints with Spring Security

Spring Cloud Open Service Broker provides OSB controllers but does not configure authentication or authorization for the broker on its own. You need to add Spring Security and apply a protection policy to /v2/**.

### 8.1. Declaring Configuration Credentials

Create BrokerSecurityProperties.java:

~~~java
package com.example.mockbroker.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "broker.security")
public record BrokerSecurityProperties(
        String username,
        String password) {
}
~~~

Create BrokerSecurityConfiguration.java:

~~~java
package com.example.mockbroker.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class BrokerSecurityConfiguration {

    @Bean
    SecurityFilterChain brokerSecurityFilterChain(
            HttpSecurity http) throws Exception {

        return http
                .csrf(AbstractHttpConfigurer::disable)
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers("/v2/**").authenticated()
                        .anyRequest().permitAll()
                )
                .httpBasic(Customizer.withDefaults())
                .sessionManagement(session -> session
                        .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
                )
                .build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService brokerUserDetailsService(
            BrokerSecurityProperties properties,
            PasswordEncoder passwordEncoder) {

        UserDetails brokerUser = User
                .withUsername(properties.username())
                .password(passwordEncoder.encode(properties.password()))
                .roles("BROKER")
                .build();

        return new InMemoryUserDetailsManager(brokerUser);
    }
}
~~~

### 8.2. Local Configuration

Create application.yml:

~~~yaml
server:
  port: 8080

spring:
  application:
    name: mock-service-broker
  cloud:
    openservicebroker:
      api-version: "2.17"

broker:
  security:
    username: local-broker
    password: change-me-local-only
~~~

The default credentials are only for local execution. Before exposing endpoints over a network, override them with a dedicated secret, enable HTTPS, configure rotation, and restrict access sources. Do not commit production passwords into application.yml.

Basic Auth does not replace TLS. Never transmit broker credentials over unencrypted HTTP. Additionally, distinguish platform-to-broker credentials from the credentials the broker returns to an application consumer in the binding response.

## 9. Starting the Application

From the project directory, run:

~~~bash
./mvnw clean test
./mvnw spring-boot:run
~~~

On Windows PowerShell, use the corresponding Maven Wrapper:

~~~powershell
.\mvnw.cmd clean test
.\mvnw.cmd spring-boot:run
~~~

When the application starts, verify that the logs show no bean or dependency errors. The broker runs at http://localhost:8080; the catalog endpoint is at /v2/catalog.

If you encounter an error stating that the ServiceInstanceService or ServiceInstanceBindingService bean does not exist, verify that:
- The implementation class has the @Service annotation.
- The class package lies under the root package scanned by @SpringBootApplication.
- The spring-cloud-starter-open-service-broker dependency is declared.
- The application includes spring-boot-starter-web to trigger web auto-configuration.

## 10. Checking the Catalog

Call:

~~~bash
curl -i \
  -u local-broker:change-me-local-only \
  -H "X-Broker-API-Version: 2.17" \
  http://localhost:8080/v2/catalog
~~~

The output should contain a service definition with ID mock-postgres, bindable: true, and plan sandbox.

Abbreviated example:

~~~json
{
  "services": [
    {
      "id": "mock-postgres",
      "name": "mock-postgres",
      "description": "In-memory mocked PostgreSQL service",
      "bindable": true,
      "tags": ["database", "postgresql", "mock"],
      "plans": [
        {
          "id": "sandbox",
          "name": "sandbox",
          "description": "Mock PostgreSQL plan for hands-on practice",
          "free": true
        }
      ]
    }
  ]
}
~~~

If the catalog is empty, check that the Catalog bean is created and returns Catalog.builder().serviceDefinitions(...). Do not create a separate REST controller for /v2/catalog when using the framework's auto-configuration.

## 11. Provisioning a Service Instance

Send a request to create an instance with ID inst-orders:

~~~bash
curl -i \
  -u local-broker:change-me-local-only \
  -X PUT \
  -H "X-Broker-API-Version: 2.17" \
  -H "Content-Type: application/json" \
  -d '{
    "service_id": "mock-postgres",
    "plan_id": "sandbox",
    "parameters": {
      "database": "orders"
    }
  }' \
  "http://localhost:8080/v2/service_instances/inst-orders?accepts_incomplete=false"
~~~

Because the mock provider completes immediately in-process, the response is synchronous. The first successful instance creation typically returns HTTP 201 Created. The broker does not return async=true and does not need a last_operation endpoint.

Send the exact same request again. The provider recognizes that the instance ID and parameters already exist and returns instanceExisted=true; the framework returns HTTP 200 OK. No second mock database is created.

If you send the same instance ID with a different plan or parameters, the provider throws InstanceConflictException, the service converts it to ServiceInstanceExistsException, and the framework returns HTTP 409 Conflict.

## 12. Creating a Service Binding

After provisioning succeeds, create a binding for an application with mock GUID app-orders-api:

~~~bash
curl -i \
  -u local-broker:change-me-local-only \
  -X PUT \
  -H "X-Broker-API-Version: 2.17" \
  -H "Content-Type: application/json" \
  -d '{
    "service_id": "mock-postgres",
    "plan_id": "sandbox",
    "bind_resource": {
      "app_guid": "app-orders-api"
    }
  }' \
  "http://localhost:8080/v2/service_instances/inst-orders/service_bindings/bind-orders-api?accepts_incomplete=false"
~~~

The response contains mock credentials:

~~~json
{
  "credentials": {
    "uri": "jdbc:postgresql://mock-db.invalid:5432/db_...",
    "username": "mock_user_...",
    "password": "..."
  }
}
~~~

The username/password values are randomly generated and stored in the provider's map. If the same binding ID and app GUID send the same parameters again, the broker returns the exact same previous credentials with binding_existed=true; the framework responds with HTTP 200 OK. If the binding ID is the same but the request differs, the broker returns HTTP 409 Conflict.

Try binding to a nonexistent instance. The provider throws InstanceMissingException, the service converts it to ServiceInstanceDoesNotExistException, and the framework returns a resource-not-found error.

Do not put credentials into logs, screenshots, tickets, or Git. When inspecting responses, use only a local environment and mock data.

## 13. Unbinding and Deprovisioning

### 13.1. Revoking a Binding

Call DELETE binding:

~~~bash
curl -i \
  -u local-broker:change-me-local-only \
  -X DELETE \
  -H "X-Broker-API-Version: 2.17" \
  "http://localhost:8080/v2/service_instances/inst-orders/service_bindings/bind-orders-api?service_id=mock-postgres&plan_id=sandbox&accepts_incomplete=false"
~~~

The provider removes the binding record and credentials. If the binding no longer exists, the broker throws ServiceInstanceBindingDoesNotExistException so the framework returns HTTP 410 Gone per OSB. Repeated delete requests preserve the deleted state of the resource; the platform receives the standard signal that the binding is gone.

### 13.2. Deprovisioning an Instance

After removing the bindings, delete the instance:

~~~bash
curl -i \
  -u local-broker:change-me-local-only \
  -X DELETE \
  -H "X-Broker-API-Version: 2.17" \
  "http://localhost:8080/v2/service_instances/inst-orders?service_id=mock-postgres&plan_id=sandbox&accepts_incomplete=false"
~~~

The provider deletes the instance and its remaining bindings. In practice, the platform must delete bindings before deprovisioning. If the instance does not exist, the broker throws ServiceInstanceDoesNotExistException so the framework returns HTTP 410 Gone. According to OSB, 410 is the correct result when the platform requests deletion of an instance that is already gone; do not return 200 for repeated DELETE requests on a nonexistent resource.

Verify again by attempting to bind to the deleted instance. The request must receive a nonexistent instance error. If you provision the same instance ID again, the provider generates a new mock database name.

## 14. Testing Idempotency and Conflicts

Key scenarios:

| Request | Expected Result |
|---|---|
| Provision a new instance ID | HTTP 201, creates an instance |
| Provision again with the same ID, service, plan, and parameters | HTTP 200, returns instance_existed=true |
| Provision with the same ID but different parameters | HTTP 409 |
| Bind to an existing instance | HTTP 201, creates credentials |
| Bind again with the same instance/binding/app/parameters | HTTP 200, returns stored credentials |
| Bind with the same ID but different app or parameters | HTTP 409 |
| Bind to a nonexistent instance | Resource not found error |
| Unbind a binding | HTTP 200, credentials deleted |
| Repeated unbind when the binding is already gone | HTTP 410 Gone |
| Deprovision an instance | HTTP 200, instance deleted |
| Repeated deprovision when the instance is already gone | HTTP 410 Gone |

### 14.1. Unit Tests for the Provider

Create MockDatabaseProviderTest.java:

~~~java
package com.example.mockbroker.provider;

import org.junit.jupiter.api.Test;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

class MockDatabaseProviderTest {

    private final MockDatabaseProvider provider =
            new MockDatabaseProvider();

    @Test
    void provisionSameRequestIsIdempotent() {
        var first = provider.provision(
                "instance-1",
                "mock-postgres",
                "sandbox",
                Map.of("database", "orders")
        );

        var retry = provider.provision(
                "instance-1",
                "mock-postgres",
                "sandbox",
                Map.of("database", "orders")
        );

        assertFalse(first.instanceExisted());
        assertTrue(retry.instanceExisted());
        assertEquals(first.databaseName(), retry.databaseName());
    }

    @Test
    void provisionDifferentParametersWithSameIdConflicts() {
        provider.provision(
                "instance-2",
                "mock-postgres",
                "sandbox",
                Map.of("database", "orders")
        );

        assertThrows(
                MockDatabaseProvider.InstanceConflictException.class,
                () -> provider.provision(
                        "instance-2",
                        "mock-postgres",
                        "sandbox",
                        Map.of("database", "billing")
                )
        );
    }

    @Test
    void bindingRetryReturnsTheSameCredentials() {
        provider.provision(
                "instance-3",
                "mock-postgres",
                "sandbox",
                Map.of()
        );

        var first = provider.bind(
                "instance-3",
                "binding-1",
                "app-1",
                Map.of()
        );

        var retry = provider.bind(
                "instance-3",
                "binding-1",
                "app-1",
                Map.of()
        );

        assertFalse(first.bindingExisted());
        assertTrue(retry.bindingExisted());
        assertEquals(first.credentials(), retry.credentials());
    }

    @Test
    void unbindRemovesCredentials() {
        provider.provision(
                "instance-4",
                "mock-postgres",
                "sandbox",
                Map.of()
        );

        provider.bind("instance-4", "binding-1", "app-1", Map.of());
        assertTrue(provider.bindingExists("instance-4", "binding-1"));

        assertTrue(provider.unbind("instance-4", "binding-1"));

        assertFalse(provider.bindingExists("instance-4", "binding-1"));
        assertFalse(provider.unbind("instance-4", "binding-1"));
    }

    @Test
    void deprovisionReturnsFalseWhenInstanceIsAlreadyGone() {
        provider.provision(
                "instance-5",
                "mock-postgres",
                "sandbox",
                Map.of()
        );

        provider.bind("instance-5", "binding-1", "app-1", Map.of());
        assertTrue(provider.bindingExists("instance-5", "binding-1"));

        assertTrue(provider.deprovision("instance-5"));
        assertFalse(provider.instanceExists("instance-5"));
        assertFalse(provider.bindingExists("instance-5", "binding-1"));
        assertFalse(provider.deprovision("instance-5"));
    }
}
~~~

Run the tests:

~~~bash
./mvnw test
~~~

These tests confirm that the mock provider handles idempotency and cleanup. You still need integration tests for HTTP controllers, authentication, catalog JSON, and response status codes if you want to verify the full OSB contract.

## 15. Tracing the Path of a Request

When a provision request is sent, Spring Cloud Open Service Broker handles the HTTP protocol layer:

1. Reads path and query parameters.
2. Validates the API version and request body.
3. Resolves the service definition and plan from the catalog.
4. Calls MockServiceInstanceService.createServiceInstance().
5. Serializes the response and selects the HTTP status based on the instanceExisted field.

The capstone code does not need to write:
- A @RestController for /v2/catalog.
- Separate controllers for provision/deprovision.
- A manual JSON parser for OSB requests.
- Logic to manually select HTTP status codes for success responses.
- A separate endpoint for last_operation when async is not enabled.

The framework takes care of these protocol responsibilities. Your code focuses on provider business logic.

### 15.1. Distinguishing OSB Models and Provider Models

| OSB model | Provider model in capstone |
|---|---|
| CreateServiceInstanceRequest | Parameters passed to provision() |
| CreateServiceInstanceResponse | ProvisionResult mapped into response |
| CreateServiceInstanceBindingRequest | Parameters passed to bind() |
| CreateServiceInstanceAppBindingResponse | Credentials from BindingResult |
| DeleteServiceInstanceBindingRequest | Instance ID + binding ID key |
| DeleteServiceInstanceRequest | Instance ID to deprovision |

Separating these two layers makes it possible to replace the mock provider with a real API later without rewriting the entire HTTP protocol layer.

## 16. What Is Not Included in the Capstone

This hands-on exercise is intentionally kept small so learners can focus on the catalog and basic lifecycle. Before deploying a broker to a real environment, the following components must be added:

| Component | Current Capstone | Upgrade Direction |
|---|---|---|
| Instance state | HashMap in JVM | Persistent database, transactions, and migrations |
| Binding state | HashMap in JVM | Dedicated repository, instance/binding constraints |
| Credentials | Random password in memory | Secret manager, encryption, and rotation |
| Provider | Mock database | Adapter calling real API/SDK |
| Idempotency | Compare ID, plan, and parameters in synchronized method | Unique constraints, request fingerprints, and transactions |
| Async operation | Not enabled | Operation table, outbox, worker, and last_operation |
| Concurrency | Single JVM | Optimistic/pessimistic locking or distributed coordination |
| Authentication | Local HTTP Basic | TLS, secret rotation, OAuth2/mTLS if supported by platform |
| Observability | Not implemented | Structured logging, correlation IDs, metrics, and tracing |
| Tenant isolation | Not implemented | Scoped by platform/organization/space/tenant |

Do not deploy multiple replicas with the in-memory provider. Two Pods could return different credentials or instance states for the same ID. When replacing the provider with a real system, persist broker state durably and ensure retries reaching any replica recognize the same operation.

## 17. Extending the Capstone in Phases

Once synchronous requests work, you can extend the exercise in sequence:

### Phase A: Add a Second Service Plan

Create small and standard plans, and add a capacity attribute to the mock instance. Verify that the catalog displays both plans and the provider stores the correct plan ID.

### Phase B: Add Parameter Validation

Use the service instance schema in the catalog to describe accepted parameters, such as database name or backup policy. Re-validate at the provider layer; do not rely solely on platform-side form validation.

### Phase C: Replace the In-Memory Map with a Database

Create broker_instance and broker_binding tables. Use unique constraints on the instance ID and the instance/binding ID pair. Store credential references, and do not store plaintext passwords unless explicitly required.

### Phase D: Add Asynchronous Provisioning

When a real provider takes a long time:
1. Commit the instance record, operation record, and outbox event.
2. Return async=true along with an operation token.
3. A worker processes the provider call.
4. getLastOperation() returns IN_PROGRESS, SUCCEEDED, or FAILED.
5. The platform polls until the operation completes.

If a request does not accept async, the broker must comply with OSB and return the appropriate error rather than arbitrarily returning 202.

### Phase E: Add Updates

Enable plan_updateable in the catalog only when the broker truly supports updates. Implement updateServiceInstance(), checking the previous plan, parameters, and instance state. Clearly define whether the instance remains usable if an update fails.

### Phase F: Integrate a Real Provider

Replace MockDatabaseProvider with an adapter:
- provision: call the API to create a database.
- bind: create a dedicated user or credential for the app.
- unbind: revoke the credential.
- deprovision: delete the resource according to policy.
- Every call has a timeout, bounded retries, and an idempotency key.
- A provider timeout after a side effect must be reconciled before retrying.

## 18. Common Errors and Troubleshooting

**GET /v2/catalog returns 404.** Check the starter dependency, Spring Web dependency, and component scanning. Do not write a custom controller before confirming auto-configuration.

**GET /v2/catalog returns 401.** Send the correct Basic Auth credentials or check the BrokerSecurityProperties configuration. Without a proper Spring Security filter chain, endpoints might be protected by unexpected default settings.

**Request returns 412 Precondition Failed.** The X-Broker-API-Version header does not match the broker's configured version. Use v2.17 for the 5.2.1 example or adjust the API version configuration accordingly.

**Provision returns 409 even for identical requests.** Check whether the provider compares the service ID, plan ID, and parameters consistently. Avoid including timestamps or random values in the parameters fingerprint.

**Bind returns 404.** The instance has not been provisioned or the instance ID in the binding path does not match.

**Bind returns 409 on retry.** The app GUID or binding parameters differ from the first request. Check whether the platform is reusing the binding ID for a different consumer.

**Bind retry returns new credentials.** The provider is not storing credentials by binding key or is generating a password before checking whether the binding already exists. Only generate credentials when a new binding is successfully created.

**Instance is deleted but bindings still exist.** Check whether deprovision cleans up bindings by instance ID and whether the platform unbinds first.

**Application loses all services after restart.** This is an intentional limitation of the in-memory provider. Replace the state store with a database before running outside the hands-on environment.

**One replica sees the instance, another replica does not.** Each process has its own map. Use a shared database or do not scale the in-memory capstone.

**Credentials appear in logs.** Check request/response logging, debug serialization, and exceptions. Do not log binding responses or the credentials map.

## 19. Capstone Completion Criteria

The capstone meets requirements when you can demonstrate the following conditions:

- [ ] The Spring Boot application starts successfully.
- [ ] GET /v2/catalog returns the mock-postgres service and sandbox plan.
- [ ] The /v2/** endpoints require authentication.
- [ ] Provisioning a new instance returns HTTP 201.
- [ ] Re-provisioning the same request returns HTTP 200 and does not create a second instance.
- [ ] Same instance ID with different parameters returns HTTP 409.
- [ ] Binding a valid instance returns mock credentials.
- [ ] Retrying a bind returns the exact same previous credentials.
- [ ] Duplicate binding ID with a different request returns HTTP 409.
- [ ] Binding to a nonexistent instance returns a resource not found error.
- [ ] Unbinding removes the credentials of the exact binding.
- [ ] Repeated unbind after the binding is gone returns HTTP 410.
- [ ] Deprovisioning removes the instance and cleans up any remaining bindings.
- [ ] Repeated deprovision after the instance is gone returns HTTP 410.
- [ ] Provider tests for idempotency and cleanup all pass.
- [ ] No production passwords or real credentials exist in the repository/logs.

When demonstrating, execute in this order: read catalog, provision, provision retry, bind, bind retry, unbind, and deprovision. After each step, explain which service handles the request and what data changes in the mock provider.

## 20. Implementation Principles in Spring Cloud Service Broker

A minimal broker needs a stable catalog, a service instance service, a binding service, and a provider adapter. Spring Cloud Open Service Broker provides the OSB controllers and models; the application beans implement the business logic. A static catalog is appropriate when services and plans rarely change. When metadata depends on configuration or external data sources, you can switch to CatalogService.

In this capstone, provisioning and binding are executed synchronously. The mock provider stores instances and bindings in memory, returns the previous result for repeated requests, and rejects requests with the same ID but different content. The binding response returns mock credentials; unbinding revokes credentials; deprovisioning cleans up the instance along with related bindings.

This serves as the foundation for extending to a real provider. When replacing the maps with a database, preserve idempotency and consistency across replicas. For long-running operations, persist the operation before returning an asynchronous response and implement last_operation. Before exposing the broker to a platform, secure endpoints with TLS and authentication, manage secrets separately, test the full lifecycle, and ensure broker state can always be reconciled against provider resources.

## References

- [Spring Cloud Open Service Broker – Reference Documentation](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/)
- [Spring Cloud Open Service Broker – Project and version information](https://spring.io/projects/spring-cloud-open-service-broker/)
- [Spring Cloud Open Service Broker – GitHub releases and compatibility matrix](https://github.com/spring-cloud/spring-cloud-open-service-broker/releases)
- [Open Service Broker API Specification](https://github.com/openservicebrokerapi/servicebroker/blob/master/spec.md)
- [Spring Cloud Open Service Broker – ServiceInstanceDoesNotExistException](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/exception/ServiceInstanceDoesNotExistException.html)
- [Spring Cloud Open Service Broker – ServiceInstanceBindingDoesNotExistException](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/exception/ServiceInstanceBindingDoesNotExistException.html)
- [Spring Boot – Building an Application](https://docs.spring.io/spring-boot/reference/using/build-systems.html)
- [Spring Security – HTTP Basic Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/basic.html)
