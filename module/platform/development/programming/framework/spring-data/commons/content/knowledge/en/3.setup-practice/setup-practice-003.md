# Declare Your First Repository and Retrieve the Bean from Spring

A Spring Data repository begins with an interface describing operations against a domain type. To use that interface in an application, you need a repository bean created by Spring Data infrastructure and managed by Spring.

In this practice lesson belonging to the `SPRING_DATA_COMMONS` module, you will declare `CustomerRepository`, receive the bean via constructor injection, and retrieve the bean again using `ApplicationContext.getBean(...)` to observe how Spring supplies the object. The example uses Spring Data JPA and H2 so there is a concrete read/write data path.

After this lesson, you will be able to:

- Bind the right domain type and ID type to a repository interface.
- Organize packages so the application discovers entities, repositories, and services.
- Obtain a repository bean from Spring rather than looking for an implementation class to instantiate manually.
- Distinguish missing-bean errors from mapping, database configuration, or query execution errors.
- Write a small integration test covering both bean wiring and CRUD operations.

## 1. Scope of the Example and Starting Conditions

Commons provides `Repository`, `CrudRepository`, and many shared abstractions. Actual JPA access is handled by Spring Data JPA integrating with `EntityManager` and the JPA provider. H2 serves as the in-memory database for this practice run.

| Component | Role in the Example |
| --- | --- |
| Spring Data Commons | Provides the `CrudRepository<Customer, Long>` contract |
| Spring Data JPA | Creates JPA-backed repositories and supplies entity access implementation |
| Spring Boot | Initializes the application context and supports auto-configuration |
| H2 | Stores practice data in memory |
| Spring Framework | Manages beans and resolves dependency injection |

Prepare a Spring Boot project with Java and a build tool compatible with the chosen Boot version. The example uses the `jakarta.persistence` namespace; do not mix these annotations into a project running an older JPA stack based on `javax.persistence`.

With Maven and Boot dependency management set up, the dependencies needed for this lesson are:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>

    <dependency>
        <groupId>com.h2database</groupId>
        <artifactId>h2</artifactId>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

This is the dependencies block of a Boot project, not a complete `pom.xml`. A parent or BOM must manage versions before you omit version tags as shown above.

The JPA starter brings the Spring Data JPA module and related components into the project; Commons is pulled in transitively. Adding only `spring-data-commons` so `CrudRepository` compiles is not enough to create a working JPA repository.

Spring Boot supports auto-configuration for embedded databases like H2 when dependencies and conditions align. In this lesson, we declare the URL explicitly so it is easy to track which database is being used. [Spring Boot — SQL Databases](https://docs.spring.io/spring-boot/reference/data/sql.html)

## 2. Organize Packages so Spring Finds the Right Components

Use the following structure in the sample project:

```text
src/main/java/com/example/repositorydemo/
├── RepositoryDemoApplication.java
├── customer/
│   ├── Customer.java
│   ├── CustomerRepository.java
│   └── CustomerService.java
└── config/
    └── RepositoryDemoConfig.java

src/main/resources/
└── application.properties

src/test/java/com/example/repositorydemo/
└── CustomerRepositoryContextTest.java
```

The application class sits in `com.example.repositorydemo`, above the subpackages. With standard Boot configuration in the example, this layout keeps component, entity, and repository discovery consistent.

Do not place the application class in a subpackage that does not cover the remaining components. Also avoid the default package, meaning Java classes without a `package` declaration. Boot documentation recommends placing the application class in the application's root package. [Spring Boot — Structuring Your Code](https://docs.spring.io/spring-boot/reference/using/structuring-your-code.html)

Startup class:

```java
package com.example.repositorydemo;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class RepositoryDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(RepositoryDemoApplication.class, args);
    }
}
```

`SpringApplication.run(...)` creates and starts the application context. Within that context, Spring manages beans and Spring Data infrastructure registers matching repositories.

A repository is not created merely because the JVM sees the interface on the classpath. Repository configuration, scan scope, and storage resources must all satisfy the requirements together.

## 3. Create a Domain Type with a Clear Identifier

In `Customer.java`:

```java
package com.example.repositorydemo.customer;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, unique = true)
    private String email;

    protected Customer() {
    }

    public Customer(String name, String email) {
        this.name = name;
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
```

Choices to understand:

- `@Entity` marks the type as managed by JPA.
- `@Id` identifies the identifier property.
- `Long` is the ID type that will be used in the repository.
- The `protected` no-argument constructor serves JPA.
- Placing mappings on fields enables field access for JPA; the example does not need extra setters just for persistence to work.
- The table name `customers` is declared to distinguish the Java entity name from the table name.
- A unique email constraint gives the practice model a concrete data rule.

This is JPA mapping, not a mandatory annotation template for every data store. With MongoDB or another module, how domains and metadata are declared may differ.

This lesson does not yet need relationships between entities, auditing, or projections. Focusing on a simple domain type makes observing bean creation and retrieval clearer.

## 4. Declare the First Repository

In `CustomerRepository.java`:

```java
package com.example.repositorydemo.customer;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long> {
}
```

The two generic parameters mean:

| Declaration | Meaning |
| --- | --- |
| `Customer` | Domain type managed by the repository |
| `Long` | ID type of the domain type |
| `CrudRepository` | Contract for create, read, update, and delete operations |

Some inherited methods:

```java
<S extends Customer> S save(S entity);

java.util.Optional<Customer> findById(Long id);

boolean existsById(Long id);

Iterable<Customer> findAll();

long count();

void deleteById(Long id);
```

The snippet above illustrates the signatures after substituting the generics with this lesson's types; do not copy them into `CustomerRepository`.

`Repository` is the foundational contract, while `CrudRepository` provides the CRUD methods. Extending only `Repository<Customer, Long>` does not automatically let your code call all CRUD methods. [Spring Data Commons — Defining Repository Interfaces](https://docs.spring.io/spring-data/commons/reference/repositories/definition.html)

### 4.1. Is It Necessary to Add `@Repository`?

For a repository interface detected by Spring Data infrastructure under appropriate configuration, you do not need to add `@Repository` just to create a bean as in this example.

What matters is that the interface falls within repository scanning scope and has a supporting module. Placing `@Repository` on an arbitrary interface does not automatically teach Spring how to implement every method of that interface.

### 4.2. Is It Necessary to Write `CustomerRepositoryImpl`?

Not for CRUD methods already supported by the module. Spring Data uses a factory to create an object implementing the repository contract and wires the underlying execution.

In JPA, the typical base implementation is `SimpleJpaRepository`. The object your application receives is usually a proxy implementing the `CustomerRepository` interface. Do not assume the framework must generate a `CustomerRepositoryImpl.java` file in your source tree for you to call `new`.

A custom fragment with its own implementation is an extension mechanism for different needs; there is no need to include it in this first repository lesson.

## 5. Configure the Practice Database

In `application.properties`:

```properties
spring.application.name=repository-demo
spring.main.web-application-type=none

spring.datasource.url=jdbc:h2:mem:repository-demo
spring.datasource.username=sa
spring.datasource.password=

spring.jpa.hibernate.ddl-auto=create-drop
spring.jpa.show-sql=true
```

The application runs without a web server. The goal is to start the context and exercise the repository, so no controllers or HTTP endpoints are needed yet.

`create-drop` actively creates and drops the schema for this lesson on in-memory H2. This setting is meant for practice data that can be discarded after a run, not a choice for retaining data long-term.

`show-sql` lets you inspect operations generated by the provider. SQL, column names, and formatting can vary by provider, version, and naming strategy; do not treat a specific SQL log line as a Commons contract.

You do not need to declare `DataSource` and `EntityManagerFactory` manually in this Boot example when auto-configuration meets all conditions. If an application has custom configuration or multiple data sources, setup will differ.

## 6. Receive the Repository via Constructor Injection

In `CustomerService.java`:

```java
package com.example.repositorydemo.customer;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerService {

    private final CustomerRepository customers;

    public CustomerService(CustomerRepository customers) {
        this.customers = customers;
    }

    @Transactional
    public Customer register(String name, String email) {
        return customers.save(new Customer(name, email));
    }

    @Transactional(readOnly = true)
    public Customer getRequired(Long id) {
        return customers.findById(id)
                .orElseThrow(() ->
                        new IllegalArgumentException(
                                "Customer not found with ID " + id));
    }
}
```

The dependency injection flow is:

1. Spring detects `CustomerService` as a component.
2. The constructor requires a bean of type `CustomerRepository`.
3. Repository infrastructure supplies a bean implementing that interface.
4. Spring passes the bean into the constructor and manages the initialized service.

In typical configuration, a single constructor does not need `@Autowired`. The dependency is kept in a `final` field, showing that the service requires the repository to operate.

Constructor injection makes mandatory dependencies explicit in the class design and helps initialize objects in a valid state. Spring Framework documentation recommends this approach for mandatory dependencies. [Spring Framework — Dependency Injection](https://docs.spring.io/spring-framework/reference/7.0/core/beans/dependencies/factory-collaborators.html)

The two `@Transactional` annotations on the service define boundaries for business operations. In the example, methods are called from another bean through the Spring-managed service. If you instantiate the service yourself or invoke it internally in a way that bypasses the proxy, do not assume transactional advice still applies as shown here.

### Common Mistake with `new`

An expression like the following cannot instantiate a repository interface:

```java
// Invalid: CustomerRepository is an interface.
// CustomerRepository customers = new CustomerRepository();
```

You can call `new Customer(...)` yourself because the entity is a data object. By contrast, the repository bean must be obtained from the configured infrastructure.

Calling `new CustomerService(repository)` yourself can be useful in a unit test with a test double. That service instance does not automatically become a bean and does not get a Spring transaction proxy.

## 7. Retrieve the Bean Again with `ApplicationContext.getBean(...)`

Constructor injection is how a service uses a repository. To observe the container directly, we add a runner with a dedicated profile.

In `RepositoryDemoConfig.java`:

```java
package com.example.repositorydemo.config;

import com.example.repositorydemo.customer.Customer;
import com.example.repositorydemo.customer.CustomerRepository;
import com.example.repositorydemo.customer.CustomerService;

import org.springframework.boot.ApplicationRunner;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("demo")
public class RepositoryDemoConfig {

    @Bean
    ApplicationRunner repositoryDemo(
            CustomerRepository customers,
            CustomerService customerService,
            ApplicationContext context) {

        return args -> {
            CustomerRepository fromContext =
                    context.getBean(CustomerRepository.class);

            System.out.println(
                    "Correct repository type: "
                            + CustomerRepository.class.isInstance(fromContext));

            System.out.println(
                    "Same singleton bean: " + (customers == fromContext));

            Customer saved = customerService.register(
                    "An Nguyen", "an@example.com");

            Customer loaded = customerService.getRequired(saved.getId());

            System.out.println(
                    "Found again by ID: "
                            + saved.getId().equals(loaded.getId()));

            System.out.println("Email: " + loaded.getEmail());
        };
    }
}
```

The runner performs two distinct tasks:

- Compares the Spring bean passed into the `@Bean` parameter with the bean looked up by type.
- Calls the service to save and read back data through the repository.

`context.getBean(CustomerRepository.class)` asks the container to find a bean matching that type. You receive an object implementing the contract, not a `Class` object or a class name to instantiate manually.

In this example, which has a matching singleton repository bean, the two compared references point to the same bean. This check applies to this lesson's specific configuration; do not generalize it to mean every bean in Spring has singleton scope.

`ApplicationContext` inherits bean lookup capabilities from `BeanFactory`. When no matching bean exists or multiple candidates cannot be resolved, a lookup by type can fail. [Spring Framework — BeanFactory API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/beans/factory/BeanFactory.html)

### 7.1. Why Use the `demo` Profile?

This profile ensures the data-seeding and printing code only runs when you explicitly activate the demo. When running the integration test later, we use the `test` profile so the runner does not execute again.

When launching the application class from your IDE, add the program argument:

```text
--spring.profiles.active=demo
```

This is an argument to the application, not a Java annotation declaration or a bean name.

If the `demo` profile is not activated, the application can still initialize the repository and service, but the lesson's runner will not be registered. Not seeing the runner's output lines in that case does not prove the repository bean is missing.

### 7.2. Expected Output

Ignoring infrastructure and SQL logs, the lines printed by the runner look like:

```text
Correct repository type: true
Same singleton bean: true
Found again by ID: true
Email: an@example.com
```

This is the expected output from the illustrative code, not a measured log from a specific project. The lesson does not require the ID to be `1`, nor does it fix the proxy class name.

If you want to inspect the runtime class name for learning purposes, you can print `fromContext.getClass().getName()`. That class name is an implementation detail and should not appear in business logic or mandatory assertions.

### 7.3. Why Not Use `getBean` Throughout Services?

If every service held onto `ApplicationContext` and looked up repositories when needed, service dependencies would be hidden from constructors and isolated testing would become more complex.

Using `getBean` here is for learning how the container works. In the lesson's normal business flow, the service receives `CustomerRepository` via its constructor and calls that contract directly.

Do not create a second application context just to retrieve a repository. A new context requires its own configuration and resources; it does not automatically share beans with the context created by `SpringApplication.run(...)`.

## 8. What Happens From Startup to the First Call?

```mermaid
sequenceDiagram
    participant Boot as Spring Boot
    participant Context as ApplicationContext
    participant Data as Spring Data JPA Infrastructure
    participant Service as CustomerService
    participant Runner as Demo Profile Runner
    participant DB as H2

    Boot->>Context: Initialize context and configuration
    Context->>Data: Activate repository per conditions
    Data->>Context: Register and provide CustomerRepository
    Context->>Service: Inject repository into constructor
    Context->>Runner: Supply repository, service, and context
    Runner->>Context: getBean(CustomerRepository.class)
    Context-->>Runner: Bean implementing interface
    Runner->>Service: register(name, email)
    Service->>Data: repository.save(customer)
    Data->>DB: Save via JPA infrastructure
    DB-->>Data: Operation result
    Data-->>Service: Resulting entity
    Service-->>Runner: Customer with ID
```

The diagram shows high-level responsibilities, not the exact order of every initialization callback or interceptor.

Three milestones should be distinguished:

| Milestone | What Has Been Proven | What Has Not Yet Been Proven From That Milestone Alone |
| --- | --- | --- |
| Java compiles | The interface and required types are on the compile classpath | That the repository bean has been created |
| Bean retrieved from context | Repository wiring and registration met requirements at that time | That all database operations will succeed |
| Save and read back succeed | The access path worked for test data | That all queries, constraints, and concurrency scenarios are correct |

An application may successfully retrieve a bean yet hit a connection error when executing an operation. Depending on bootstrap mode, some repository creation failures may also surface later than startup.

## 9. If You Do Not Use Boot's Default Scan Mechanism

With explicit Spring Data JPA configuration, the annotation that activates repositories is `@EnableJpaRepositories`. You can specify the scope using a representative class:

```java
@EnableJpaRepositories(basePackageClasses = CustomerRepository.class)
```

This is a configuration snippet for cases where you need explicit scope control; do not add it to the default example merely because the repository is an interface.

This annotation controls repository scanning. Entity discovery and providing `EntityManagerFactory` and a transaction manager still require appropriate configuration. Broadening component scan for services does not automatically mean every entity and repository scope has been broadened properly.

Commons describes repository creation per module; the JPA example uses JPA annotations and resources, while other modules require configuration matching their technology. [Spring Data Commons — Creating Repository Instances](https://docs.spring.io/spring-data/commons/reference/repositories/create-instances.html)

For this first lesson, keeping the application class in the root package and placing components underneath is the simplest way to avoid tuning multiple scan scopes at once.

## 10. Integration Test: Verify the Bean Exists and Performs CRUD

A proper check should verify both bean retrieval and the data access path. Asserting only that a field is non-`null` does not test mapping or save/read operations.

In `CustomerRepositoryContextTest.java`:

```java
package com.example.repositorydemo;

import com.example.repositorydemo.customer.Customer;
import com.example.repositorydemo.customer.CustomerRepository;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(properties = {
        "spring.datasource.url=jdbc:h2:mem:repository-bean-test"
})
@ActiveProfiles("test")
@Transactional
class CustomerRepositoryContextTest {

    @Autowired
    private ApplicationContext context;

    @Autowired
    private CustomerRepository customers;

    @PersistenceContext
    private EntityManager entityManager;

    @Test
    void getsRepositoryBeanAndReadsPersistedCustomer() {
        CustomerRepository fromContext =
                context.getBean(CustomerRepository.class);

        assertThat(fromContext).isSameAs(customers);

        Customer saved = customers.save(
                new Customer("Test User", "bean-test@example.com"));

        Long savedId = saved.getId();
        assertThat(savedId).isNotNull();

        entityManager.flush();
        entityManager.clear();

        Customer loaded = customers.findById(savedId).orElseThrow();

        assertThat(loaded.getId()).isEqualTo(savedId);
        assertThat(loaded.getEmail()).isEqualTo("bean-test@example.com");
    }
}
```

Meaning of the choices:

- `@SpringBootTest` boots the context according to the application to test real wiring.
- The `test` profile keeps the `demo`-profile runner out of this lesson's test configuration.
- A separate URL gives the test database a different name from the demo database.
- Spring's `@Transactional` places the test inside a transaction managed by test infrastructure.
- `flush` sends pending changes to the database; `clear` ensures the subsequent read does not simply return the entity already sitting in the persistence context.
- No assertions on proxy class names or assumptions that IDs start at a specific number.

The two calls on `EntityManager` are JPA details to strengthen the read-back check. They are not mandatory methods of the Commons repository contract.

With Spring TestContext and a properly configured transaction manager, a `@Transactional` test transaction rolls back by default after the test. This does not mean work running on another thread or in an independent transaction automatically rolls back the same way. [Spring Framework — Transaction Management in Tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)

This test snippet is code to place in the practice project. When the test passes in that environment, you have evidence for wiring and one concrete CRUD path; do not infer that every repository feature has been tested.

## 11. Common Errors and Where to Start Diagnosing

| Symptom | Cause to Check | Resolution Direction |
| --- | --- | --- |
| Cannot import `CrudRepository` | Missing dependency on compile classpath | Check starter/module and dependency scope |
| No `CustomerRepository` bean | Repository outside scan scope or missing module | Check packages, repository activation, and configuration conditions |
| `UnsatisfiedDependencyException` creating service | Repository dependency cannot be resolved | Read the root cause rather than only the service-level error name |
| `Not a managed type` | JPA has not recognized `Customer` as an entity | Check `@Entity`, namespace, and entity scanning |
| Error saying no suitable datasource | H2 missing at runtime or configuration altered | Check runtime dependency and connection URL |
| Context starts but no demo output | `demo` profile is not active | Check active profiles and startup arguments |
| Multiple beans match requested type | Custom configuration or bean created multiple candidates | Identify the beans, then resolve via design or an appropriate qualifier |
| Unique email constraint error | Data with the same email already exists in the active database | Check data and the lesson's database lifecycle |
| `@Transactional` does not take effect as expected | Manually constructed object or call bypassing required proxy | Trace the origin of the service and call boundaries |

Do not fix every error by adding `@Component` or `@Repository`. Repository scanning, component scanning, entity mapping, and datasource setup are related but distinct responsibilities.

When reading a stack trace, trace down to the root cause. A failure to create a service may simply be the downstream consequence of an earlier entity mapping or database connection failure.

## 12. Reinforcement Exercises

### Exercise 1: Omit the Demo Runner

Start the application without activating the `demo` profile. Predict which components are still registered and why none of the runner's print lines appear.

**Hint:** The profile is placed on the runner's configuration class, not on the repository or service.

### Exercise 2: Move the Repository Location

In the trial project, move the repository outside the root package. Separately describe the requirements for repository scanning, service scanning, and entity detection before choosing additional configuration.

**Hint:** An annotation that expands component scanning is not an automatic fix for every scope.

### Exercise 3: Distinguish a Bean From a Manually Instantiated Object

Compare a service injected from the context with a service created via `new CustomerService(repository)` in a unit test.

**Hint:** Both can invoke Java methods, yet only an object routed through the proper infrastructure receives behaviors provided by a Spring proxy.

### Exercise 4: Explain Generics

If you change the entity's ID to `String` while leaving the repository as `CrudRepository<Customer, Long>`, point out which metadata conflicts and where changes are needed.

**Hint:** Generics are part of the repository contract, not decoration ignored by the compiler.

The goal of this lesson is a contract-compliant interface, a Spring-supplied bean, a service receiving explicit dependencies, and a working save/read path in the chosen configuration. From this foundation, you can add query methods, pagination, projections, or auditing according to your storage module's capabilities.
