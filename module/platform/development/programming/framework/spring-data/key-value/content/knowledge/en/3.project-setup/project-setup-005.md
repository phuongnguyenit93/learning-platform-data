# Organizing Configuration, Model, Repository, and Service Source Code

## Objective

An application using Spring Data KeyValue needs a sufficiently clear source code structure to separate the data model, access configuration, repositories, and business logic. This organization helps the development team determine where keyspaces are declared, where adapters are configured, where data operations are performed, and where business rules are applied.

In the `SPRING_DATA_KEY_VALUE` module, we practice with entities, keyspaces, `KeyValueTemplate`, and repositories over key–value data. The running example in this guide is a small customer management application using the in-memory Map adapter. The application illustrates how to set up a Spring Boot project, declare a `Customer` entity, create a repository and service, and expose the service through a REST controller.

The Map adapter allows running the example without installing a database server. Data resides only in process memory, so when the application restarts, records are usually lost. This characteristic must be accounted for right when choosing the project structure and configuration approach.

## 1. Initializing the Project

You can create the project from Spring Initializr or from an existing Gradle/Maven structure. The examples below assume Java 17 or higher and Spring Boot 3.x. Choose the Spring Boot version used by your project and let Spring Boot's dependency management handle the compatible Spring Data version.

With Gradle, dependencies can be declared as follows:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.data:spring-data-keyvalue'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

If the project uses Maven, add the corresponding dependencies to `pom.xml` and use the Spring Boot parent or BOM to manage versions. Do not manually choose a Spring Data KeyValue version that diverges from the release train managed by Spring Boot.

Points to check during initialization:

- The JDK satisfies the requirements of the chosen Spring Boot version.
- The `spring-data-keyvalue` dependency is on the classpath to use KeyValue APIs and Map repositories.
- Spring Web is only needed if the application exposes HTTP endpoints; the repository and service layers can run without a web layer.
- No database URL, username, or password configuration is needed when the example only uses the in-memory Map adapter.

Artifact names and version management approaches may vary across Spring Boot/Spring Data lines. Let the project's BOM determine compatible versions, and verify API packages if upgrading across major releases.

## 2. Package Organization and Layer Responsibilities

A simple structure might look like this:

```text
src/main/java/com/example/keyvaluestore/
├── KeyValueApplication.java
├── config/
│   └── KeyValueConfiguration.java
├── model/
│   └── Customer.java
├── repository/
│   └── CustomerRepository.java
├── service/
│   └── CustomerService.java
└── web/
    └── CustomerController.java

src/main/resources/
└── application.properties
```

| Package or File | Responsibility |
| --- | --- |
| `KeyValueApplication` | Spring Boot entry point and component scanning from the root package. |
| `config` | Declares KeyValue infrastructure, adapter, and repository creation mechanism. |
| `model` | Declares entities, IDs, keyspaces, and data attributes. |
| `repository` | Declares access and query interfaces aligned with the domain model. |
| `service` | Coordinates data operations and enforces business rules. |
| `web` | Receives HTTP requests, delegates to services, and converts results into HTTP responses. |
| `resources` | Holds application configuration such as application name or HTTP port. |

Placing the application class in the root package allows component scanning to cover subpackages. The `@EnableMapRepositories` configuration must also scan the package containing the repository interfaces. As the project grows, you can organize by feature—such as `customer`, `order`, `catalog`—while still keeping clear boundaries between the model, data access, and business logic.

## 3. Creating the Spring Boot Application Class

The main class that launches the Spring Application Context:

```java
package com.example.keyvaluestore;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class KeyValueApplication {

    public static void main(String[] args) {
        SpringApplication.run(KeyValueApplication.class, args);
    }
}
```

`@SpringBootApplication` combines configuration, auto-configuration, and component scanning. Because this class is in the root package `com.example.keyvaluestore`, Spring can discover components in `config`, `service`, and `web`.

## 4. Declaring the Entity and Keyspace

An entity describes the stored data. `@Id` marks the identifier property; `@KeySpace` specifies the keyspace name used to group values of the same type.

```java
package com.example.keyvaluestore.model;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String fullName;
    private String email;

    protected Customer() {
        // Default constructor for the mapping mechanism.
    }

    public Customer(String id, String fullName, String email) {
        this.id = id;
        this.fullName = fullName;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public String getEmail() {
        return email;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

In this example, `customers` is the keyspace and `id` is each customer's key. We use an application-supplied string ID to focus on mapping. In real applications, choose an appropriate ID assignment policy, ensure IDs are unique within the keyspace, and handle cases where clients submit duplicate IDs.

Do not place repository calls or HTTP handling logic inside entities. Entities should hold data and domain-model behavior; storage operations belong to repositories/services.

## 5. Configuring Map Repositories

For Map repositories, Spring Data provides `@EnableMapRepositories` to activate repository creation backed by the Map adapter.

```java
package com.example.keyvaluestore.config;

import com.example.keyvaluestore.repository.CustomerRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = CustomerRepository.class)
public class KeyValueConfiguration {
}
```

`basePackageClasses` specifies the package containing repositories to scan and avoids writing package names as strings. Spring Data registers the Map repository infrastructure for matching interfaces in that package.

With this configuration, the application can inject `CustomerRepository` directly. You do not need to manually create a separate `MapKeyValueAdapter` for the same repository. If you simultaneously create a `KeyValueTemplate` with a new adapter, that template may use a different Map store than the one the repository uses. When both a template and repositories need to operate on the same data store, configure them to share the exact same adapter/store according to the API of the version in use.

## 6. Declaring the Repository

A repository expresses data operations in domain terms. For example, `CustomerRepository` extends `CrudRepository` to gain basic CRUD operations:

```java
package com.example.keyvaluestore.repository;

import java.util.List;
import com.example.keyvaluestore.model.Customer;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {

    List<Customer> findByEmail(String email);
}
```

The first type parameter is the entity `Customer`; the second type parameter is the ID type `String`. Spring Data provides implementations for inherited methods such as `save`, `findById`, `findAll`, and `deleteById`. The `findByEmail` method expresses the intent to look up customers by their email attribute.

Derived queries depend on the configured query creator, query engine, and adapter. With the Map adapter, filtering by an attribute may require scanning values in memory. Do not assume that a repository method automatically creates an index or has the same cost characteristics as querying a dedicated database.

## 7. Placing Business Logic in the Service

The service is the coordination layer between the web layer and repositories. It can validate input data, apply business rules, combine multiple operations, and decide how to handle missing entities.

```java
package com.example.keyvaluestore.service;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import com.example.keyvaluestore.model.Customer;
import com.example.keyvaluestore.repository.CustomerRepository;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository customers;

    public CustomerService(CustomerRepository customers) {
        this.customers = customers;
    }

    public Customer create(Customer customer) {
        if (customer.getId() == null || customer.getId().isBlank()) {
            throw new IllegalArgumentException("Customer ID is required");
        }
        return customers.save(customer);
    }

    public Optional<Customer> findById(String id) {
        return customers.findById(id);
    }

    public List<Customer> findAll() {
        List<Customer> result = new ArrayList<>();
        customers.findAll().forEach(result::add);
        return result;
    }

    public List<Customer> findByEmail(String email) {
        return customers.findByEmail(email);
    }

    public void deleteById(String id) {
        customers.deleteById(id);
    }
}
```

The ID check in the example clarifies that the application uses caller-supplied IDs. This is only minimal validation; real systems may need email validation, authorization checks, data normalization, and handling of already-existing IDs. You also need to decide clearly whether `save` represents creation or update under your application's rules.

In the example, `findAll()` converts the `Iterable` returned by `CrudRepository` into a `List` so the controller can serialize results easily. For large datasets, avoid loading all data into memory by default; design pagination or query APIs suited to the adapter's capabilities.

## 8. Creating the REST Controller

The controller should only handle the HTTP protocol and invoke the service. Do not place direct queries or complex business rules inside the controller.

```java
package com.example.keyvaluestore.web;

import java.util.List;
import com.example.keyvaluestore.model.Customer;
import com.example.keyvaluestore.service.CustomerService;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/customers")
public class CustomerController {

    private final CustomerService service;

    public CustomerController(CustomerService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<Customer> create(@RequestBody Customer customer) {
        return ResponseEntity.ok(service.create(customer));
    }

    @GetMapping("/{id}")
    public ResponseEntity<Customer> findById(@PathVariable String id) {
        return service.findById(id)
                .map(ResponseEntity::ok)
                .orElseGet(() -> ResponseEntity.notFound().build());
    }

    @GetMapping
    public List<Customer> findAll() {
        return service.findAll();
    }

    @GetMapping("/by-email")
    public List<Customer> findByEmail(@RequestParam String email) {
        return service.findByEmail(email);
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> delete(@PathVariable String id) {
        service.deleteById(id);
        return ResponseEntity.noContent().build();
    }
}
```

This API illustrates the request → controller → service → repository flow. Real-world applications should use DTOs to control input/output data and avoid turning storage entities into long-term API contracts. You can also add `@Valid`, centralized exception handling, and appropriate HTTP status codes for duplicate IDs or invalid input.

## 9. Application Configuration

With the Map adapter, the minimal configuration in `src/main/resources/application.properties` can be as simple as:

```properties
spring.application.name=key-value-store
server.port=8080
```

There are no database connection properties because data resides in the process's Map. If the project switches to an adapter connecting to an external service, endpoint, credential, timeout, and connection options should be placed in appropriate environment configuration; never hardcode secrets directly in source code.

## 10. When You Need to Use KeyValueTemplate Directly

Repositories fit CRUD and interface-based queries. When a service needs low-level operation control or needs to invoke `KeyValueOperations` APIs, you can configure `KeyValueTemplate` directly.

Minimal configuration example for an application choosing the template as its primary access API:

```java
package com.example.keyvaluestore.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class TemplateConfiguration {

    @Bean
    KeyValueOperations keyValueOperations() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

The service can inject `KeyValueOperations`:

```java
package com.example.keyvaluestore.service;

import java.util.Optional;
import com.example.keyvaluestore.model.Customer;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerTemplateService {

    private final KeyValueOperations operations;

    public CustomerTemplateService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Customer insert(Customer customer) {
        return operations.insert(customer.getId(), customer);
    }

    public Optional<Customer> find(String id) {
        return operations.findById(id, Customer.class);
    }

    public void delete(String id) {
        operations.delete(id, Customer.class);
    }
}
```

These two snippets illustrate direct template wiring. If the project already enables `@EnableMapRepositories`, do not mechanically add a separate template configuration assuming both share the same Map. Choose one configuration approach as the primary source, or explicitly configure them to share the adapter/store according to the API of your release train.

## 11. Processing Flow and How to Test the Application

When a create-customer request arrives at `/customers`, processing goes through these steps:

```mermaid
sequenceDiagram
    participant Client
    participant Controller
    participant Service
    participant Repository
    participant Map as Map adapter
    Client->>Controller: POST /customers
    Controller->>Service: create(customer)
    Service->>Service: Validate ID
    Service->>Repository: save(customer)
    Repository->>Map: Write value by keyspace and ID
    Map-->>Repository: Save result
    Repository-->>Service: Customer
    Service-->>Controller: Customer
    Controller-->>Client: HTTP response
```

You can verify the project in this order:

1. Confirm the application starts and Spring creates the `CustomerRepository` bean.
2. Send a request to create a customer with ID, name, and email.
3. Read the customer back by ID to confirm the data is stored in the Map.
4. Try querying by email and deleting the customer.
5. Restart the application to observe that the Map starts fresh and previous records are gone.

Example request:

```http
POST /customers
Content-Type: application/json

{
  "id": "customer-42",
  "fullName": "Nguyen An",
  "email": "an@example.com"
}
```

After creation, you can call `GET /customers/customer-42`. Demonstration data should not be treated as durable data. In a test environment, create explicit input data for each test and do not depend on test execution order or Map state from previous runs.

## 12. Considerations When Scaling the Project

As the application grows, keep the following points in mind:

- **Package scan scope:** ensure repositories reside in the package scanned by `@EnableMapRepositories` and services/controllers reside within component scan coverage.
- **One clear configuration source:** avoid creating multiple independent Map adapters if services need to see the same data.
- **IDs and keyspaces:** choose stable IDs, define duplicate-ID handling rules, and keep keyspace names consistent.
- **Queries:** verify which query methods are actually supported by the adapter and measure cost as the number of values grows.
- **Testing:** test CRUD, not-found cases, invalid IDs, and data behavior after recreating the application context.
- **Durability:** if data must survive restarts or be shared across multiple instances, choose a backend with appropriate storage characteristics and its corresponding adapter.
- **Security:** do not leave all data operations publicly exposed on a controller without authentication, authorization, and input validation when deployed in production.

The Map adapter is a compact choice for learning and experimenting with the repository model. When switching to another backend, you can retain entities, services, and part of the repository API if supported by the adapter, but you must re-verify configuration, query capabilities, update semantics, and operational characteristics.

## Conclusion

A Spring Data KeyValue project is easy to maintain when each layer has a clear responsibility: entities describe data and keyspaces; configuration activates adapters/repositories; repositories provide the access API; services coordinate business logic; and controllers handle HTTP requests. Package structure and component scanning must be designed consistently so Spring creates the right beans.

With the Map adapter, the application can run without a data server, though data exists only in process memory. `KeyValueTemplate` and Map repositories are two access mechanisms that must be wired intentionally; when used together, ensure they share the same store if they need to see the same data. As durability, querying, or data-sharing requirements grow, evaluate the backend and adapter before expanding the application.
