# Scoping Auto-Configuration in Spring Modulith Module Tests

## 1. Why Must Module Tests Care About Auto-Configuration?

In a *modular monolith* Spring Boot application, application modules like `order`, `inventory`, `billing`, and `reporting` share one process. Spring Boot commonly auto-configures infrastructure components based on available libraries, beans, and properties: datasources, JPA, transaction managers, MVC, messaging, metrics, etc. If every test bootstraps the entire application, a configuration error in an unrelated module could cause an `order` business test to fail before any assertion runs.

Spring Modulith's `@ApplicationModuleTest` enables testing **an application slice scoped to an application module**. Per its Javadoc, this bootstrap mechanism:

1. Restricts **component scanning** to the packages of the selected application modules.
2. Sets those packages as Spring Boot's **auto-configuration packages**.
3. Adjusts **entity scanning packages** accordingly.

**The most common misconception:** restricting *auto-configuration packages* does **not** mean **disabling all Spring Boot auto-configuration classes**. When conditions match, Spring Boot can still create a `DataSource`, `EntityManagerFactory`, `PlatformTransactionManager`, or other infrastructure beans inside a module test.

This lesson belongs to the **ApplicationModuleTest** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** curriculum: building skills in verifying boundaries with `ApplicationModules` and dependency rules, practicing module tests, testing events/databases/integrations, and building CI quality gates to prevent invalid dependencies and regressions.

### Learning Goals

After this lesson, you will be able to:

- Distinguish **auto-configuration classes**, **auto-configuration packages**, **component scanning**, and **entity scanning**.
- Predict the impact of `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES` on scanned packages.
- Write a JPA/H2 test verifying that target module beans, packages, and entities are present while unrelated modules are absent.
- Understand why auto-configured infrastructure beans still exist and how to inspect configuration conditions.
- Avoid leaking test scope via `@ComponentScan`, `@EntityScan`, `@Import`, or overly broad test configuration.
- Combine module tests with `ApplicationModules.verify()` and appropriate integration tests in CI.

## 2. Three Scanning Mechanisms and One Conditional Configuration Mechanism

In Spring Boot, these four concepts often appear together yet **are not the same**:

| Mechanism | What gets selected | Example | Effect when a module test restricts scope |
| --- | --- | --- | --- |
| **Component scanning** | Classes Spring discovers to create beans via `@Component`, `@Service`, `@Controller`, `@Configuration`, etc. | `OrderService` in `com.example.shop.order` | Beans in unselected modules are normally not scanned by default |
| **Auto-configuration packages** | Base packages used by certain auto-configuration features to locate application components | Packages used when auto-discovering Spring Data repositories | Switched from the application root package to the selected module package set |
| **Entity scanning packages** | Packages searched for JPA `@Entity`, `@Embeddable`, `@MappedSuperclass`, etc. via supported mechanisms | `OrderEntity` | Restricts the persistence model JPA manages in the test |
| **Auto-configuration classes** | Spring Boot configurations conditionally imported based on classpath, beans, properties, web environment... | `DataSourceAutoConfiguration`, `HibernateJpaAutoConfiguration` | **Not turned off wholesale merely because** a module test uses `STANDALONE` |

`@SpringBootApplication` includes `@EnableAutoConfiguration`. Spring Boot selects auto-configuration classes using conditions such as `@ConditionalOnClass`, `@ConditionalOnMissingBean`, or `@ConditionalOnProperty`. **Auto-configuration packages** are merely one input specifying the *default scan region* that some of those configurations consult.

For example, with Spring Data JPA and H2 on the classpath, Boot can configure a `DataSource` and transaction manager. Yet if the module test limits JPA scanning to the `order` package, entities in `billing` will not automatically join the persistence unit under standard configuration.

```mermaid
flowchart TD
    T[JUnit runs order @ApplicationModuleTest] --> M[Spring Modulith resolves module and BootstrapMode]
    M --> S[Restrict component scanning]
    M --> P[Set auto-configuration packages]
    M --> E[Set entity scanning packages]
    P --> A[Spring Boot applies conditional auto-configuration]
    E --> J[JPA scans entities in selected packages]
    S --> B[Instantiate scanned business beans]
    A --> I[Infrastructure beans may still exist]
    J --> X[Module repositories and persistence model]
    B --> C[Test ApplicationContext]
    I --> C
    X --> C
```

> **Do not conflate them:** "No `BillingService` bean exists" results from **component scanning limits**; "A `DataSource` bean exists" results from **infrastructure auto-configuration**. Both can be true simultaneously in a `STANDALONE` module test.

## 3. `BootstrapMode` Determines the Restricted Package Set

Suppose the application is structured as follows:

```text
com.example.shop
├── ShopApplication.java       # @SpringBootApplication
├── order/
│   ├── OrderService.java
│   └── OrderEntity.java
├── inventory/
│   └── InventoryService.java
├── catalog/
│   └── CatalogService.java
└── billing/
    ├── BillingService.java
    └── BillingEntity.java
```

Business dependencies are designed along these directions:

```mermaid
flowchart LR
    O[order] --> I[inventory]
    I --> C[catalog]
    B[billing]
```

Arrow `A → B` means **module A depends on module B**. If the test class sits in `com.example.shop.order`, the selected scope per `mode` is predictable:

| `@ApplicationModuleTest` on `order` | Application modules in the run | Business packages considered |
| --- | --- | --- |
| `STANDALONE` (default) | `order` | `com.example.shop.order` and sub-packages |
| `DIRECT_DEPENDENCIES` | `order`, `inventory` | Packages of `order` and `inventory` |
| `ALL_DEPENDENCIES` | `order`, `inventory`, `catalog` | Packages of all three modules above |
| `STANDALONE` + `extraIncludes = "billing"` | `order`, `billing` | Adds `billing` packages by logical name |

`billing` is not included automatically just because it lies under the application's root package. If a module **depends on** `order` in the reverse direction, it also does not appear automatically in `order`'s `ALL_DEPENDENCIES`.

These package sets only govern **which application modules bootstrap**. Spring infrastructure, beans added via `@Import`, or certain custom auto-configurations may still exist in the context.

### Choosing the mode on the annotation

```java
package com.example.shop.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
class OrderStandaloneTests {
    // Tests the order module together with required infrastructure.
}
```

```java
package com.example.shop.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderWithInventoryTests {
    // The order module and order's direct dependencies.
}
```

Widening `mode` can pull more repositories/entities into scanning scope and require additional schemas, migrations, or datasources. Therefore, choose **the smallest dependency scope sufficient for your assertions** rather than switching to `ALL_DEPENDENCIES` merely to hide a missing-bean error.

## 4. Runnable Example: The `order` Module with JPA and H2

The example below demonstrates that **JPA auto-configuration still runs in a module test**, while entities and components from another module are excluded from default scanning.

The sample uses **Java 17+, Spring Boot 3.4/3.5, and a compatible Spring Modulith version**. `EntityScanPackages` imports follow Spring Boot **3.x** packages; Spring Boot 4.x relocated some auto-configuration packages, so check Javadoc and your BOM if targeting a newer version.

### 4.1. Project structure

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── order/
│   │   ├── OrderEntity.java
│   │   ├── OrderRepository.java
│   │   └── OrderService.java
│   └── billing/
│       ├── BillingEntity.java
│       └── BillingService.java
└── test/java/com/example/shop/
    ├── order/
    │   └── OrderJpaModuleTests.java
    ├── FullApplicationJpaTests.java
    └── ModuleArchitectureTests.java
```

Typical Maven dependencies (versions managed by compatible Spring Boot and Spring Modulith BOMs):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-jpa</artifactId>
</dependency>
<dependency>
    <groupId>com.h2database</groupId>
    <artifactId>h2</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

With H2 used solely for testing, the example needs no running production database. In projects using Flyway/Liquibase migrations or another database setup, adjust profiles/schemas accordingly so two mechanisms do not compete to create tables.

### 4.2. Root Spring Boot configuration

File `src/main/java/com/example/shop/ShopApplication.java`:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

In a regular `@SpringBootTest`, package `com.example.shop` acts as the component scan root and auto-configuration package. `@ApplicationModuleTest` narrows that scope to the application module containing the test class.

### 4.3. Entity, repository, and service in `order`

File `src/main/java/com/example/shop/order/OrderEntity.java`:

```java
package com.example.shop.order;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "shop_orders")
public class OrderEntity {

    @Id
    private String id;
    private String sku;

    protected OrderEntity() {} // JPA requires a no-arg constructor.

    public OrderEntity(String id, String sku) {
        this.id = id;
        this.sku = sku;
    }

    public String getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }
}
```

File `src/main/java/com/example/shop/order/OrderRepository.java`:

```java
package com.example.shop.order;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository extends JpaRepository<OrderEntity, String> {}
```

File `src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void create(String id, String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU must not be blank");
        }
        repository.save(new OrderEntity(id, sku));
    }
}
```

The repository and entity belong to the same module as the service. Thus a `STANDALONE` test can verify real beans and persistence without starting the `billing` module.

### 4.4. Unrelated entity and service in `billing`

File `src/main/java/com/example/shop/billing/BillingEntity.java`:

```java
package com.example.shop.billing;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "billing_records")
public class BillingEntity {

    @Id
    private String id;

    protected BillingEntity() {}

    public BillingEntity(String id) {
        this.id = id;
    }
}
```

File `src/main/java/com/example/shop/billing/BillingService.java`:

```java
package com.example.shop.billing;

import org.springframework.stereotype.Service;

@Service
public class BillingService {
    public String status() {
        return "billing-ready";
    }
}
```

These two classes exist **in source and on the classpath**, yet `billing` lies outside the `STANDALONE` scope of `order` tests. Importing `BillingEntity` in a test class solely for assertions **does not instantiate a bean or register the entity**.

## 5. Directly Inspecting Auto-Configuration Packages and Entity Scanning

Place `src/test/java/com/example/shop/order/OrderJpaModuleTests.java` inside the `order` module package:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import java.util.UUID;
import java.util.stream.Collectors;
import javax.sql.DataSource;

import com.example.shop.billing.BillingEntity;
import com.example.shop.billing.BillingService;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.autoconfigure.AutoConfigurationPackages;
import org.springframework.boot.autoconfigure.domain.EntityScanPackages;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.TestPropertySource;
import org.springframework.transaction.annotation.Transactional;

@ApplicationModuleTest
@TestPropertySource(properties = "spring.jpa.hibernate.ddl-auto=create-drop")
class OrderJpaModuleTests {

    @Autowired ApplicationContext context;
    @Autowired OrderService orders;
    @Autowired OrderRepository repository;
    @Autowired DataSource dataSource;
    @PersistenceContext EntityManager entityManager;

    @Test
    void limitsApplicationPackagesButKeepsJpaInfrastructure() {
        assertThat(AutoConfigurationPackages.get(context))
                .contains("com.example.shop.order")
                .doesNotContain("com.example.shop", "com.example.shop.billing");

        assertThat(EntityScanPackages.get(context).getPackageNames())
                .contains("com.example.shop.order")
                .doesNotContain("com.example.shop.billing");

        assertThat(context.getBeansOfType(BillingService.class)).isEmpty();
        assertThat(dataSource).isNotNull();

        Set<Class<?>> managedEntities = entityManager.getMetamodel()
                .getEntities()
                .stream()
                .map(entity -> (Class<?>) entity.getJavaType())
                .collect(Collectors.toSet());

        assertThat(managedEntities)
                .contains(OrderEntity.class)
                .doesNotContain(BillingEntity.class);
    }

    @Test
    @Transactional
    void persistsAnOrderInsideTheModule() {
        String orderId = UUID.randomUUID().toString();

        orders.create(orderId, "SKU-01");

        assertThat(repository.existsById(orderId)).isTrue();
        // The test transaction rolls back after this method.
    }
}
```

This sample yields **four independent pieces of evidence**:

1. `AutoConfigurationPackages.get(context)` shows the base packages Spring Boot uses for supported auto-scanning features. Under standard `STANDALONE`, this region is `order`, not all of `com.example.shop`.
2. `EntityScanPackages.get(context).getPackageNames()` records the JPA entity-scan packages configured by Spring Modulith. `OrderEntity` appears in the JPA metamodel, whereas `BillingEntity` does not.
3. `BillingService` **is not registered as a bean** because it sits outside component scanning scope; `DataSource` **is still created** because JPA/H2 auto-configuration triggers conditionally.
4. `OrderService` and the real repository can write/read data. `@Transactional` on the test method rolls back synchronous operations in the test's transaction to avoid leaving fixtures behind.

**Conditions for the example to behave as described:** the project has no overly broad `@EntityScan`/`@EnableJpaRepositories`, no custom `@ComponentScan` bypassing Modulith's filters, no manual import of `BillingService` or `BillingEntity`, and H2/schema creation matches the test properties.

> **Version compatibility:** In Spring Boot 3.x, `EntityScanPackages` lives in `org.springframework.boot.autoconfigure.domain`. Starting in Boot 4.x, this API moved to `org.springframework.boot.persistence.autoconfigure`. Adjust imports to your actual stack rather than assuming Boot 3.x package names stay identical across versions.

## 6. Comparing with Full-Application `@SpringBootTest`

Place `src/test/java/com/example/shop/FullApplicationJpaTests.java` in the root package:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import java.util.stream.Collectors;

import com.example.shop.billing.BillingEntity;
import com.example.shop.billing.BillingService;
import com.example.shop.order.OrderEntity;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.autoconfigure.AutoConfigurationPackages;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.TestPropertySource;

@SpringBootTest
@TestPropertySource(properties = "spring.jpa.hibernate.ddl-auto=create-drop")
class FullApplicationJpaTests {

    @Autowired ApplicationContext context;
    @Autowired BillingService billingService;
    @PersistenceContext EntityManager entityManager;

    @Test
    void bootsBothModulesWithTheDefaultApplicationRoot() {
        assertThat(AutoConfigurationPackages.get(context))
                .contains("com.example.shop");
        assertThat(billingService.status()).isEqualTo("billing-ready");

        Set<Class<?>> managedEntities = entityManager.getMetamodel()
                .getEntities()
                .stream()
                .map(entity -> (Class<?>) entity.getJavaType())
                .collect(Collectors.toSet());

        assertThat(managedEntities)
                .contains(OrderEntity.class, BillingEntity.class);
    }
}
```

`@SpringBootTest` typically uses `ShopApplication` to scan all modules under the root package. Consequently, `BillingService` and `BillingEntity` are present in the full-context example. This provides **different evidence** from the module test: verifying that multiple modules boot together and share infrastructure configuration.

Do not use a `@SpringBootTest` alone to conclude `order` can bootstrap independently; equally, do not use a single `@ApplicationModuleTest` to conclude the full application is guaranteed to boot with all modules together.

## 7. Scoping Packages Is Different from Disabling Auto-Configuration

A frequent misconception is:

> "`STANDALONE` only loads `order`, so there will be no datasource, transaction manager, security, or messaging infrastructure."

That conclusion is **false**. Spring Boot still evaluates auto-configuration classes based on conditions. In the JPA/H2 example:

- `spring-boot-starter-data-jpa` and H2 are on the classpath, so Boot configures `DataSource`, Hibernate/JPA, and a transaction manager.
- Spring Modulith narrows the **auto-scanned packages** for repositories/entities.
- `OrderRepository` is instantiated within the module scope because its repository and entity are discovered.
- Entities/beans in `billing` do not appear automatically unless selected by the module test or added via special configuration.

The same applies to web or events:

| Infrastructure | Can it exist in `STANDALONE`? | Why? |
| --- | --- | --- |
| `ApplicationEventPublisher` | Yes | Built-in event mechanism of the Spring context |
| `DataSource` / `PlatformTransactionManager` | Yes | Matching auto-configurations and database conditions |
| JPA `EntityManagerFactory` | Yes | JPA starter, datasource, entity scan, and required config are present |
| `MockMvc` | Yes **if auto-configured** | For Spring MVC tests, `@AutoConfigureMockMvc` is usually required |
| Security filters | Possible | Depends on Spring Security, web environment, and security config |
| External business bean `BillingService` | **No** by default | Component scanning is scoped to the module |
| Event listener in another module | **No** by default | The listener's module is not bootstrapped |

**There is no absolute guarantee that the context contains solely beans from the `order` package.** Beans registered via `@Bean`, `@Import`, test configurations, conditional configurations, or other auto-configurations can appear without component scanning that package.

## 8. Safely Adjusting Auto-Configuration in Module Tests

When the context contains unwanted beans or infrastructure dependencies, diagnose **why a bean was created** before changing configuration.

### 8.1. Using test-specific profiles/properties

For databases, use `@ActiveProfiles("test")` paired with your project's `application-test.yml`, or `@TestPropertySource` for small property overrides:

```java
package com.example.shop.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;

@ApplicationModuleTest
@ActiveProfiles("test")
@TestPropertySource(properties = {
    "spring.jpa.hibernate.ddl-auto=create-drop"
})
class OrderPersistenceWithProfileTests {
    // Add @Test methods verifying repository and transaction behavior.
}
```

`@ActiveProfiles` does not create a datasource automatically; the profile must carry real configuration or the classpath must satisfy matching auto-configuration. Prefer explicit test profiles over editing production configuration just to make a test pass.

### 8.2. Adding a specific mock bean instead of loading a whole external module

If `OrderService` requires a public API from `inventory` while the test only cares about `order` business logic, keep `STANDALONE` and use `@MockitoBean` for a mock dependency:

```java
package com.example.shop.order;

import com.example.shop.inventory.InventoryAvailability;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OrderWithInventoryMockTests {

    @MockitoBean InventoryAvailability inventoryAvailability;

    // @Test: stub inventory API results and assert order behavior.
}
```

This is a **separate extended scenario**, assuming the application declares `InventoryAvailability` in `inventory` and an `order` bean injects it; this interface is not part of the minimal JPA example in section 4. `@MockitoBean` requires Spring Framework 6.2+ (with compatible Spring Boot); older projects can use `@MockBean`.

Mocks replace dependencies at **business boundaries**, not to turn off all of `DataSourceAutoConfiguration` or alter `EntityScanPackages`. When you genuinely need integration with `inventory`'s implementation, choose `DIRECT_DEPENDENCIES` and provide matching infrastructure.

### 8.3. Intentionally excluding an auto-configuration

Spring Boot supports disabling a **specific auto-configuration class** via `@SpringBootApplication(exclude = ...)`, `@EnableAutoConfiguration(exclude = ...)`, or `spring.autoconfigure.exclude`. This is a **different mechanism** from Spring Modulith narrowing auto-configuration packages.

Before excluding an auto-configuration, ask yourself:

1. Is that auto-configuration genuinely unnecessary for the test goal, or is it flagging a real infrastructure misconfiguration?
2. Will excluding it prevent `OrderRepository` or the transaction manager from initializing?
3. Should the change apply only to a **test profile/test class**, or is it a valid application-wide rule?

For instance, **do not** disable datasource auto-configuration in section 5's JPA test: it needs a datasource to build `EntityManagerFactory`. If you only want to test pure Java calculation logic without repositories, consider a **unit test** or separate JPA-free use case rather than excluding auto-configurations wholesale.

When adding a specific auto-configuration to a **slice test** (such as `@DataJpaTest`/`@WebMvcTest`), Spring Boot provides `@ImportAutoConfiguration`. Never use regular `@Import` to import an auto-configuration class, because Spring Boot processes auto-configurations through a distinct mechanism. For custom test beans/fakes, `@TestConfiguration` and `@Import` are the right choices.

## 9. Configurations That Can "Leak" Module Scope

If a `STANDALONE` test unexpectedly contains beans/entities from `billing`, the culprit is usually an **explicit** scanning configuration broader than defaults:

| Influencing configuration | What can happen | Resolution |
| --- | --- | --- |
| Manually declared `@ComponentScan("com.example.shop")` | Module/slice test filters may be bypassed if not preserved properly | Prefer `@SpringBootApplication` default component scanning; isolate custom scans by responsibility |
| `@EntityScan("com.example.shop")` | Can pull external module entities into the JPA persistence unit | Narrow entity scanning or let module test mechanics control it |
| `@EnableJpaRepositories("com.example.shop")` | Can discover repositories outside the target module | Scope repositories to strictly needed packages/modules |
| `@Import(BillingConfiguration.class)` | Instantiates beans declared by the imported configuration | Import configurations only when an integration scenario truly needs them |
| `@TestConfiguration` containing external module beans | Beans are registered directly, bypassing standard scanning | Document why the fake/test bean is needed; minimize side effects |
| `extraIncludes = "billing"` | Spring Modulith **intentionally** loads the `billing` module | Valid scope adjustment when aligned with test intent |
| `mode = ALL_DEPENDENCIES` | Loads transitive dependencies, bringing extra infrastructure and entities | Narrow the mode or split test cases |

Spring Boot warns that an explicit `@ComponentScan` on the main configuration can cause slice tests to scan unwanted components if type-exclusion filters are not applied properly. Keep `@SpringBootApplication` in the root package with default scanning and place specialized configuration in appropriate modules.

Similarly, application-wide `@EntityScan` and `@EnableJpaRepositories` declarations can counteract module slicing. If a system requires custom scanning configuration, verify the **actually instantiated beans** and **JPA metamodel** rather than relying solely on annotation names.

## 10. Diagnosing Auto-Configuration Errors in Module Tests

When an `@ApplicationModuleTest` fails, inspect the **root cause** before changing `BootstrapMode`.

| Symptom | Possible cause | Check / Resolution |
| --- | --- | --- |
| `No qualifying bean` for a service in another module | `STANDALONE` omits external dependencies | Mock/fake the public API or pick a real integration mode |
| `OrderRepository` is not created | Repository scan misses the package, missing JPA starter, or unmet bean conditions | Inspect auto-configuration packages, dependencies, and repository setup |
| `Not a managed type: OrderEntity` | Entity scan misses the entity class | Check entity package, `EntityScanPackages`, and custom `@EntityScan` |
| DB table does not exist | H2/schema/migrations not set up | Supply datasource, migrations, and proper `ddl-auto`; never widen modules to mask DB errors |
| `BillingService` appears in `STANDALONE` | `@Import`, custom scan, or test config creates the bean | Trace bean definition/source and narrow configuration |
| `BillingEntity` appears in JPA metamodel | Entity scanning widened beyond scope | Inspect `@EntityScan` and persistence config |
| `DataSource` still exists in `STANDALONE` | Spring Boot auto-configuration is working as designed | Not an error; check whether the test needs a DB |
| Security/MVC configuration causes test failure | Web stack auto-configuration and filters remain active | Pick appropriate web environment and profiles; test security separately |
| Full-app test is green while module test is red | Module depends on external beans or custom scanning | Inspect module boundaries, excluded beans, and test goal |
| Module test is green while full-app test is red | Bug appears only when multiple modules load together | Keep both full-application smoke tests and module tests |

### Enabling logs and auto-configuration conditions

In `src/test/resources/application-test.properties` or test logging configuration:

```properties
logging.level.org.springframework.modulith=DEBUG
logging.level.org.springframework.boot.autoconfigure=DEBUG
```

Spring Modulith logs typically report the **selected module**, bootstrap mode, and scanning package reconfiguration details. With Spring Boot, `debug=true` or the condition evaluation report shows which auto-configurations matched or were skipped and why. Exact log phrasing varies across versions.

To pinpoint root causes, check these questions in order:

1. **Is the target module right?** Does the test class package belong to the intended module?
2. **Is the scope right?** Do `mode` and `extraIncludes` bring the right modules into context?
3. **Which bean is missing?** An external business bean, a test/fake bean, or an infrastructure bean?
4. **Which auto-configuration condition failed?** Missing classpath dependency, property, `@ConditionalOnBean`, or profile?
5. **Was scanning customized unintentionally?** Is there an `@ComponentScan`, `@EntityScan`, `@Import`, or `@EnableJpaRepositories`?
6. **Is test infrastructure complete?** Are datasource, schema, transaction manager, broker, or web config actually provided as required by the scenario?

## 11. Relation to Event Flows, Architectural Boundaries, and CI

**Events.** An `order` test in `STANDALONE` can still inject `ApplicationEventPublisher` and use `PublishedEvents` to verify domain event publication. Yet listeners in `billing` do not start automatically just because an event is published. To verify listeners actually process events, load the listener module (via `mode`/`extraIncludes` when appropriate) and use `Scenario` or persistent state assertions. Auto-configuration cannot substitute for choosing the right module scope.

**Databases.** When a module contains repositories, a module test remains an integration test against real JPA/SQL. Use H2 or Testcontainers per compatibility needs, manage schemas via explicit migrations/DDL, and isolate transactions and data. If listeners run after commit on another thread or transaction, **test-method rollbacks do not roll back all side effects**; use deliberate cleanup.

**Architecture.** A Spring context booting cleanly does not prove source code avoids depending on another module's `internal` package. Add a dedicated structural test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesRespectArchitecturalBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` validates constraints and dependency relationships across the module model. `@ApplicationModuleTest` also defaults to automatic verification via `verifyAutomatically` (`true`), yet an independent architecture test makes architectural quality an **unambiguous quality gate** even if CI selectively runs only a subset of integration tests.

A sound pipeline can run: **architecture verification → `STANDALONE` module tests → direct/transitive dependency tests when needed → full-app integration smoke tests**. Maven/Gradle projects usually run JUnit via `./mvnw test` or `./gradlew test`; tests requiring Testcontainers/brokers need capable runners. Never disable auto-configuration or widen every module test just to turn a pipeline temporarily green.

## 12. Practice Exercises and Checklist

1. Run `OrderJpaModuleTests` and inspect the results of `AutoConfigurationPackages.get(context)`, `EntityScanPackages.get(context)`, and the JPA metamodel. Why is `DataSource` present while `BillingService` is absent?
2. Run `FullApplicationJpaTests` against the same test database. Compare package and entity scopes; explain why the two tests answer different verification questions.
3. Add `InventoryRepository` to `inventory` and have `order` validly depend on `inventory`'s public API. Compare `STANDALONE` + mocks against `DIRECT_DEPENDENCIES` with real beans and resulting schema requirements.
4. Add an explicit `@EntityScan("com.example.shop")` in test configuration, inspect the JPA metamodel, and explain why entity scope can leak beyond the target module.
5. Add a custom `@ComponentScan` on the root configuration; use logs and bean inspection to detect the risk of loading `BillingService` outside intended scope.
6. Remove the H2 test dependency or misconfigure the datasource and observe the `DataSource`/Hibernate failure. Explain why this is not evidence that Spring Modulith disabled auto-configuration.
7. Emit an event from `order` to a listener in `billing`; test both `STANDALONE` and `extraIncludes = "billing"`. Compare assertions on **published events** versus **processed events**.
8. Intentionally make `order` depend on `billing.internal`; run `ApplicationModules.verify()` and demonstrate why changing `mode` or importing extra configuration does not fix the boundary violation.

### Checklist Before Finalizing a Module Test

| Question | Action if unclear |
| --- | --- |
| Does the target module match the test class package? | Inspect the `ApplicationModules` model and Modulith logs |
| Does the test need real module repositories and entities? | Configure JPA/datasource/schema instead of disabling auto-configuration |
| Are unexpected infrastructure beans present? | Check the condition evaluation report and bean origins |
| Do business beans from other modules appear? | Check `mode`, `extraIncludes`, custom scanning, and `@Import` |
| Has entity scan scope been verified? | Inspect `EntityScanPackages` and the JPA metamodel |
| Does the test mock external module APIs? | Add integration/contract tests if real implementations must be verified |
| Does CI block invalid dependencies? | Run `ApplicationModules.verify()` as an independent quality gate |

**Takeaway:** Spring Modulith restricts **component scanning, auto-configuration packages, and entity scanning packages** to the selected application modules; it **does not disable all Spring Boot auto-configuration**. Consequently, a `STANDALONE` test can still use real JPA, datasources, and transaction managers while external module beans/entities stay absent. Use logs, real bean/package/entity inspections, and `ApplicationModules.verify()` to protect architectural boundaries and prevent regressions in CI.

### References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Javadoc — `ApplicationModuleTest`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith Javadoc — `ModuleTestAutoConfiguration`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ModuleTestAutoConfiguration.html)
- [Spring Boot Reference — Auto-configuration and Auto-configuration Packages](https://docs.spring.io/spring-boot/reference/using/auto-configuration.html)
- [Spring Boot Reference — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Boot Javadoc — `AutoConfigurationPackages`](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/autoconfigure/AutoConfigurationPackages.html)
- [Spring Boot 3.x Javadoc — `EntityScanPackages`](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/autoconfigure/domain/EntityScanPackages.html)
