# Prepare the Domain Model, Data, and Minimal Configuration

A Spring Data Commons practice environment needs to help you distinguish two parts: the **shared data access contract** and the **component that executes the contract against a specific data store**. If you only add Commons and declare a repository, you do not yet have an application capable of storing and querying data.

This lesson belongs to the **Setup Practice** chapter of the **SPRING_DATA_COMMONS** module. We will prepare a small product model, an intentional dataset, and a minimal configuration to practice CRUD, derived queries, pagination, and sorting. The same model can also serve as a starting point for projections, Query by Example, auditing, and repository extensions.

## 1. Scope of the Practice Environment

This lesson chooses **Spring Data JPA and in-memory H2** as a concrete execution environment.

| Component | Role in This Lesson |
| --- | --- |
| Spring Data Commons | Provides contracts such as `CrudRepository`, `PagingAndSortingRepository`, `Pageable`, `Page`, and `Sort` |
| Spring Data JPA | Creates repositories implementing the contracts and queries on JPA |
| JPA provider | Handles entity mapping and persistence operations |
| H2 | Stores practice data in the process's memory |
| Spring Boot | Auto-configures appropriate components and bootstraps the application |

H2 is not part of Commons. Nor are the JPA annotations in the model mandatory shared annotations across every Spring Data module.

Code examples in this lesson use **Spring Boot 3.x, Jakarta Persistence, and Java 17 or newer**, with a compatible set of versions chosen for the project. The test section uses the annotation package from the Spring Boot 3.x line. Do not mix `javax.persistence` with `jakarta.persistence` in this model.

The lesson presents code snippets to build the practice environment; it does not assume they have already been run in a project of yours.

## 2. Prepare Dependencies According to the Chosen Version Set

Assume the Spring Boot project already has an appropriate parent or dependency management setup. The dependencies needed for the Maven example are:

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

This is the dependencies section, not a complete standalone `pom.xml`. Versions come from the project's dependency management mechanism.

The JPA starter brings in the JPA module and related dependencies, including Commons. You do not need to pick a separate Commons version manually for this lesson.

H2 is used at application runtime. The test starter provides the infrastructure needed for verification at the end of the lesson. This environment does not yet need a web starter, controllers, or HTTP APIs to observe repository behavior.

## 3. Organize Packages for Correct Auto-Configuration Detection

Illustrative structure:

```text
src/main/java/example/commonspractice/
  CommonsPracticeApplication.java
  domain/
    Product.java
  repository/
    ProductRepository.java
  config/
    PracticeDataConfiguration.java

src/main/resources/
  application-practice.yml

src/test/java/example/commonspractice/repository/
  ProductRepositoryTest.java
```

The application class sits in the parent package:

```java
package example.commonspractice;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CommonsPracticeApplication {

    public static void main(String[] args) {
        SpringApplication.run(
            CommonsPracticeApplication.class,
            args
        );
    }
}
```

With this structure and appropriate auto-configuration from the JPA starter, entities and repositories fall within the package scope the application uses to detect related components.

You do not need to add `@EnableJpaRepositories` or `@EntityScan` for the simple structure above. If you move entities or repositories outside that scope, you must adjust configuration accordingly; do not add annotations randomly before identifying a package issue.

## 4. Choose a Small Model That Still Creates Distinct Scenarios

The domain object in this lesson is `Product`:

| Property | Java Type | Practice Purpose |
| --- | --- | --- |
| `id` | `Long` | Find, save, and delete by identifier |
| `name` | `String` | String queries and projections |
| `category` | `String` | Filtering product groups |
| `price` | `BigDecimal` | Price range filtering and sorting |
| `active` | `boolean` | Status condition and default values when using QBE |

The model does not yet have relationships to other entities. This keeps the focus on repository abstractions without having to deal with associations, lazy loading, or cascading.

Several decisions should be understood clearly:

- Use `Long` instead of `long` for the generated ID so the unassigned state can be represented by `null`.
- Use `BigDecimal` to represent prices with an explicit number of decimal places.
- Use stable category codes like `ACCESSORY` instead of relying on casing of display labels.
- Do not treat product names as unique.
- Include both active and discontinued products so queries missing a filter condition are easy to spot.

With a different data store, you can keep many of these domain concepts, but you must revisit mapping, ID types, and query capabilities. Do not assume a JPA entity can be used as-is for every module.

## 5. Implement the Product Entity

Illustrative contents for `domain/Product.java`:

```java
package example.commonspractice.domain;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 120)
    private String name;

    @Column(nullable = false, length = 40)
    private String category;

    @Column(nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean active;

    protected Product() {
        // JPA uses the no-arg constructor.
    }

    public Product(
            String name,
            String category,
            BigDecimal price,
            boolean active) {
        this.name = requiredText(name, "name", 120);
        this.category = requiredText(category, "category", 40);
        this.price = validPrice(price);
        this.active = active;
    }

    private static String requiredText(
            String value,
            String field,
            int maxLength) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                field + " must not be blank"
            );
        }

        String result = value.trim();

        if (result.length() > maxLength) {
            throw new IllegalArgumentException(
                field + " exceeds maximum allowed length"
            );
        }

        return result;
    }

    private static BigDecimal validPrice(BigDecimal value) {
        Objects.requireNonNull(value, "price must not be null");

        BigDecimal result = value.setScale(
            2,
            RoundingMode.UNNECESSARY
        );

        if (result.signum() < 0 || result.precision() > 12) {
            throw new IllegalArgumentException(
                "price must be non-negative and fit precision 12, scale 2"
            );
        }

        return result;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getCategory() {
        return category;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public boolean isActive() {
        return active;
    }
}
```

### Why Is the Mapping Configured This Way?

The identifier annotation sits on the field, so JPA uses field access for this model. You do not need to generate public setters merely so JPA can populate fields.

The no-argument constructor has `protected` visibility for JPA's use. The public constructor is used to create new products with valid data.

`GenerationType.IDENTITY` is a choice for this JPA/H2 practice exercise. It is not a universal identifier strategy imposed by Commons.

Prices are normalized to two decimal places. `RoundingMode.UNNECESSARY` requires normalization not to lose precision; a price needing rounding, such as `1.234`, will be rejected. This is a decision of the example model, not built-in repository behavior.

When constructing prices in code, use strings like `new BigDecimal("350000.00")` to express decimal values cleanly.

## 6. Declare the Repository Using Commons Contracts

Illustrative contents for `repository/ProductRepository.java`:

```java
package example.commonspractice.repository;

import example.commonspractice.domain.Product;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface ProductRepository
        extends CrudRepository<Product, Long>,
                PagingAndSortingRepository<Product, Long> {

    Page<Product> findByActiveTrueAndCategory(
        String category,
        Pageable pageable
    );
}
```

This repository lets you practice three groups of behavior:

| Declaration | Capability Used |
| --- | --- |
| `CrudRepository<Product, Long>` | `save`, `saveAll`, `findById`, `count`, and delete via the CRUD contract |
| `PagingAndSortingRepository<Product, Long>` | `findAll(Pageable)` and `findAll(Sort)` |
| `findByActiveTrueAndCategory` | Derived query by status and category accepting a page request |

Explicitly extending both interfaces avoids assuming the paging contract always extends CRUD across every API line.

The names `Active` and `Category` in the method are based on the Java model's properties. Do not replace them with SQL table or column names.

You do not need to write an implementation for this method in a properly configured JPA environment. Spring Data JPA infrastructure uses shared mechanisms and JPA integration to supply the implementation.

Conversely, if only Commons is on the classpath, the interface above still has no engine to persist data to H2 on its own.

## 7. Configure a Dedicated Practice Profile

Illustrative contents for `application-practice.yml`:

```yaml
spring:
  datasource:
    url: jdbc:h2:mem:commons_practice
    username: sa
    password: ""
  jpa:
    hibernate:
      ddl-auto: create-drop
    show-sql: true
```

Meaning of each setting:

| Setting | Effect |
| --- | --- |
| `jdbc:h2:mem:commons_practice` | Connects to an in-memory H2 database for the process |
| `username`, `password` | Connection credentials for the practice database |
| `ddl-auto: create-drop` | Tells Hibernate to create the schema on startup and drop it on shutdown |
| `show-sql: true` | Helps observe the SQL executed by the provider |

H2 data in this configuration is not persistent after the process exits. The `create-drop` mechanism serves this temporary practice environment and does not replace migration workflows in a system that needs durable data storage.

You do not need to set a dialect or driver class manually for the minimal case if auto-configuration detects H2 from the URL and dependencies.

To use this configuration, run the application class in your IDE with the program argument:

```text
--spring.profiles.active=practice
```

The filename `application-practice.yml` does not activate the profile by itself. If you do not enable the profile, neither this configuration nor the profile-bound data loader in the next section will be applied as the lesson expects.

## 8. Design a Referenceable Sample Dataset

The sample data needs more than one row and deliberate variations to serve different query patterns:

| Name | Category | Price | Active |
| --- | --- | ---: | --- |
| Mechanical Keyboard | ACCESSORY | 850000.00 | true |
| Wireless Mouse | ACCESSORY | 350000.00 | true |
| Laptop Stand | ACCESSORY | 350000.00 | true |
| Used Headphones | ACCESSORY | 250000.00 | false |
| 24-inch Monitor | DISPLAY | 3200000.00 | true |
| USB-C Cable | CABLE | 120000.00 | true |

The dataset has intentional characteristics:

- Three categories to test filter conditions.
- The `ACCESSORY` category has four products, but only three are active.
- The inactive product is priced lower than the active products in the same category, making it easy to catch a missing `active` condition.
- Two products share the same price so you can observe the need for a secondary sort key.
- Three active products in `ACCESSORY` neatly produce two pages when the page size is two.

Do not attach expectations to specific IDs such as 1, 2, or 3. Generated IDs are an implementation detail of the storage mechanism; a well-written check should use IDs returned from persistence.

## 9. Load Data After Application Startup

Illustrative contents for `config/PracticeDataConfiguration.java`:

```java
package example.commonspractice.config;

import java.math.BigDecimal;
import java.util.List;

import example.commonspractice.domain.Product;
import example.commonspractice.repository.ProductRepository;

import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("practice")
public class PracticeDataConfiguration {

    @Bean
    ApplicationRunner seedPracticeData(
            ProductRepository products) {
        return args -> {
            if (products.count() != 0) {
                throw new IllegalStateException(
                    "The practice exercise requires an initially empty data store"
                );
            }

            products.saveAll(List.of(
                new Product(
                    "Mechanical Keyboard", "ACCESSORY",
                    new BigDecimal("850000.00"), true
                ),
                new Product(
                    "Wireless Mouse", "ACCESSORY",
                    new BigDecimal("350000.00"), true
                ),
                new Product(
                    "Laptop Stand", "ACCESSORY",
                    new BigDecimal("350000.00"), true
                ),
                new Product(
                    "Used Headphones", "ACCESSORY",
                    new BigDecimal("250000.00"), false
                ),
                new Product(
                    "24-inch Monitor", "DISPLAY",
                    new BigDecimal("3200000.00"), true
                ),
                new Product(
                    "USB-C Cable", "CABLE",
                    new BigDecimal("120000.00"), true
                )
            ));

            System.out.println(
                "Loaded " + products.count()
                    + " practice products."
            );
        };
    }
}
```

`ApplicationRunner` runs after the required application components have been initialized. In this environment, it uses the created repository to load data.

The empty-store check prevents accidentally accepting a different dataset while assuming you are using the lesson's exact fixture. With temporary H2 and `create-drop`, each startup as designed begins with a fresh schema.

The lesson chooses a single Java-based data loading approach. Do not simultaneously add `data.sql` to re-insert the same rows, as that can cause duplicate data or make actual counts differ from expectations.

When run successfully, the expected output is:

```text
Loaded 6 practice products.
```

This is the expected result for comparison, not a report of an execution run in this article.

## 10. Determine Expected Query Results Before Running

From the dataset above, the following call should return three matching products across two pages:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

// Snippet resides inside a method that already has productRepository.
Pageable request = PageRequest.of(
    0,
    2,
    Sort.by("price").ascending()
        .and(Sort.by("id").ascending())
);

Page<Product> firstPage = productRepository
    .findByActiveTrueAndCategory("ACCESSORY", request);
```

In the snippet above, `Product` is the declared entity; if used in another class, import the type from package `example.commonspractice.domain`.

Expectations:

| Result Property | Value |
| --- | --- |
| Total matching products | 3 |
| Total pages | 2 |
| Elements on first page | 2 |
| Prices of the two elements on first page | 350000.00 and 350000.00 |
| Has next page | true |
| Elements on second page | 1 |
| Price of element on second page | 850000.00 |

The additional `id` sort key makes the order between the two equally priced products deterministic within the current dataset. You do not need to assert which product has the smaller ID unless the test relies on the actually persisted IDs.

Explicit sorting does not create a consistent snapshot across multiple reads while data is concurrently changing. At this setup stage, a fixed dataset isolates that concern from learning the API.

## 11. Code to Verify the Practice Environment

A JPA slice test can be used to verify that mapping, repository, and queries work together.

Example for `ProductRepositoryTest.java`:

```java
package example.commonspractice.repository;

import java.math.BigDecimal;
import java.util.List;

import example.commonspractice.domain.Product;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
class ProductRepositoryTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void prepareData() {
        products.saveAll(List.of(
            new Product(
                "Mechanical Keyboard", "ACCESSORY",
                new BigDecimal("850000.00"), true
            ),
            new Product(
                "Wireless Mouse", "ACCESSORY",
                new BigDecimal("350000.00"), true
            ),
            new Product(
                "Laptop Stand", "ACCESSORY",
                new BigDecimal("350000.00"), true
            ),
            new Product(
                "Used Headphones", "ACCESSORY",
                new BigDecimal("250000.00"), false
            ),
            new Product(
                "24-inch Monitor", "DISPLAY",
                new BigDecimal("3200000.00"), true
            ),
            new Product(
                "USB-C Cable", "CABLE",
                new BigDecimal("120000.00"), true
            )
        ));
    }

    @Test
    void filtersActiveProductsAndBuildsTwoPages() {
        assertThat(products.count()).isEqualTo(6);

        Page<Product> first = products
            .findByActiveTrueAndCategory(
                "ACCESSORY",
                PageRequest.of(
                    0,
                    2,
                    Sort.by("price").ascending()
                        .and(Sort.by("id").ascending())
                )
            );

        assertThat(first.getTotalElements()).isEqualTo(3);
        assertThat(first.getTotalPages()).isEqualTo(2);
        assertThat(first.hasNext()).isTrue();

        assertThat(first.getContent())
            .hasSize(2)
            .allSatisfy(product -> {
                assertThat(product.isActive()).isTrue();
                assertThat(product.getCategory())
                    .isEqualTo("ACCESSORY");
            });

        assertThat(first.getContent())
            .extracting(Product::getPrice)
            .containsExactly(
                new BigDecimal("350000.00"),
                new BigDecimal("350000.00")
            );

        Page<Product> second = products
            .findByActiveTrueAndCategory(
                "ACCESSORY",
                first.nextPageable()
            );

        assertThat(second.getContent())
            .extracting(Product::getPrice)
            .containsExactly(new BigDecimal("850000.00"));

        assertThat(second.hasNext()).isFalse();
    }

    @Test
    void savesAndFindsUsingTheGeneratedId() {
        Product saved = products.save(
            new Product(
                "Notebook", "STATIONERY",
                new BigDecimal("45000.00"), true
            )
        );

        assertThat(saved.getId()).isNotNull();

        assertThat(products.findById(saved.getId()))
            .hasValueSatisfying(found -> {
                assertThat(found.getName()).isEqualTo("Notebook");
                assertThat(found.getPrice())
                    .isEqualByComparingTo("45000.00");
            });
    }
}
```

In the default configuration suitable for this example, `@DataJpaTest` sets up a JPA test environment using the embedded database on the classpath and rolls back the transaction after each test. Thus, each test loads its own fixture and does not depend on the outcome of other tests.

Do not activate the `practice` profile for this test class. The `ApplicationRunner` loader belongs to the application startup flow, not the data source that the test relies on.

The test code verifies two meaningful things:

- Data is mapped, saved, and retrieved using the ID generated by the data store.
- Status filtering, category filtering, pagination, and sorting produce the expected result set.

This is an integration test within the chosen JPA/H2 environment. It does not prove every other data store has the same mapping, SQL, or transactional behavior.

## 12. Identify Setup Errors from Concrete Symptoms

| Symptom | What to Check First |
| --- | --- |
| No `ProductRepository` bean | JPA dependency, auto-configuration, and repository package scope |
| Entity is not managed | `@Entity` annotation, Jakarta Persistence import, and entity scan scope |
| Driver not found or datasource cannot be created | Runtime H2 dependency and actual connection configuration |
| Six sample rows do not appear | Whether the `practice` profile is enabled and the runner executed successfully |
| Data count is greater than six | Whether another runner, SQL initializer, or loading mechanism is also active |
| Query reports missing property | Whether Java names in the derived query and sort match the entity |
| Cannot call `findAll(Pageable)` | Whether the interface extends the appropriate paging contract |
| Price does not match expected data | `BigDecimal` construction, scale, and precision constraints |
| Tests depend on execution order | Whether the fixture is self-contained per test and transactions are isolated as expected |

Do not treat every error by blindly adding dependencies or annotations. Identify first whether the issue belongs to the classpath, mapping, repository, connection, or data.

## 13. What Is Ready Now and What Will Be Added in Later Lessons

The current environment is sufficient to:

- Practice identifier-based CRUD methods.
- Create simple derived queries on properties.
- Observe the difference between filtered data and the full dataset.
- Practice `Pageable`, `Sort`, and `Page` results.
- Add projections based on existing properties.

Several capabilities will need extra preparation when reaching their corresponding lessons:

| Capability | Additions or Decisions Needed |
| --- | --- |
| Query by Example | Suitable executor contract, how to build the probe and `ExampleMatcher`; note that `active` is a primitive type |
| Auditing | Timestamp/actor fields, annotations, and the module's auditing activation mechanism |
| Repository fragment | Custom behavior interface and corresponding implementation |
| Concurrency control | Versioning strategy or store mechanism as required |
| Relationship mapping | Aggregate boundaries, relationship types, and required loading/saving behavior |

You do not need to enable everything from the start. A good minimal configuration lets you see exactly which components a new capability adds and where it changes behavior.

## 14. Key Takeaways

A practice environment is useful when the model is small, the data is intentional, and expected results can be verified directly. In this lesson, `Product`, six fixture rows, and a dedicated H2 profile establish the foundation for learning Spring Data Commons abstractions through a concrete JPA module.

Keep the three layers of responsibility clear: **Commons defines the contract**, **the storage module executes the contract**, and **configuration along with sample data enables observing behavior**. When those three parts are clear, adding projections, QBE, auditing, and repository extension points becomes much easier to control.
