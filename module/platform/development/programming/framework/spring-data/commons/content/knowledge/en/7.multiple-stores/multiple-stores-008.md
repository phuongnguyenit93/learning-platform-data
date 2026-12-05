# Testing the Same Use Case Across Selected Stores

## Lesson Objectives

Two repositories both using Spring Data Commons abstractions do not necessarily have equivalent business behavior. Mapping, queries, collation, pagination, and how data becomes visible can differ across stores.

To test substitutability for a specific use case, you need to define a shared behavioral contract, run the same expectations against each adapter, and keep infrastructure setup separate for each store.

This lesson belongs to the **Multiple Stores** chapter of the SPRING_DATA_COMMONS module. The example selects Spring Data JPA and Spring Data MongoDB to test a catalog search use case. After this lesson, you will be able to:

- Turn business requirements into a reusable contract test suite.
- Decouple input data and business results from each store's technical ID.
- Verify filtering, ordering, and pagination metadata against real data sources.
- Prepare fixtures with clear scope that are visible to read operations.
- Distinguish shared contract testing from store-specific tests and multi-store coordination tests.

Bootstrap examples use Spring Boot 3.x, Jakarta Persistence, and Java 17 namespaces. When a project uses another version set, the bootstrap must match that set; business expectations must still remain explicit.

## 1. Choosing a Concrete Enough Use Case

The use case in this lesson:

> Search for active products whose names start with a prefix, ordered by name ascending then SKU ascending, returning paginated results along with the total number of matching elements.

The contract is finalized as follows:

| Aspect | Specification |
| --- | --- |
| Active condition | Include only products where active equals true. |
| Name condition | Name starts with prefix under the chosen semantics. |
| Baseline test data | ASCII strings with consistent casing to verify the core flow. |
| Ordering | name ascending, then sku ascending. |
| Page | Zero-based index, positive size. |
| Result content | SKU and name, without exposing store technical IDs. |
| Total elements | Total of the filtered set, not the total across all products. |
| No matching results | Page with empty content and total equal to 0. |
| Page out of range | Empty content; still reflects the total of the matching set. |

Baseline data does not yet fully test case sensitivity, Vietnamese diacritics, or collation. Those requirements must be defined and added separately if the actual use case needs them.

This tests one selected capability, not a claim that the entire JPA and MongoDB APIs are interchangeable.

## 2. Decoupling Shared Contracts from Persistence Models

Two stores can use different IDs, such as Long for JPA and String for MongoDB. The catalog search use case uses SKU as the business identifier in test results.

The following two records go in identically named files in package `com.example.catalog.core`:

~~~java
package com.example.catalog.core;

public record ProductSeed(
    String sku,
    String name,
    boolean active
) {
}
~~~

~~~java
package com.example.catalog.core;

public record ProductView(String sku, String name) {
}
~~~

Query port:

~~~java
package com.example.catalog.core;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface CatalogSearchPort {

    Page<ProductView> searchActiveByNamePrefix(
        String prefix,
        Pageable pageable
    );
}
~~~

The port intentionally uses Commons Page and Pageable. That allows reusing the shared pagination model, though the port still carries a framework dependency under this design choice.

A shared service builds the query request:

~~~java
package com.example.catalog.core;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

public class CatalogSearchService {

    private final CatalogSearchPort port;

    public CatalogSearchService(CatalogSearchPort port) {
        this.port = port;
    }

    public Page<ProductView> search(
            String prefix,
            int page,
            int size) {

        if (prefix == null || prefix.isBlank()) {
            throw new IllegalArgumentException(
                "Name prefix must not be blank"
            );
        }

        Sort sort = Sort.by("name").ascending()
            .and(Sort.by("sku").ascending());

        return port.searchActiveByNamePrefix(
            prefix,
            PageRequest.of(page, size, sort)
        );
    }
}
~~~

The service has no branch choosing JPA or MongoDB. Differences live inside adapters and test configurations.

The properties name and sku are part of the agreement between the service and adapters in this example. If a persistence model names them differently, the adapter must map the request appropriately instead of blindly passing nonexistent property paths.

## 3. Designing a Fixture That Distinguishes Bugs

Use a small dataset:

| SKU | name | active |
| --- | --- | --- |
| P01 | Java Basics | true |
| P02 | Java Basics | true |
| P03 | Java Data | true |
| P04 | Java Legacy | false |
| P05 | Kotlin Intro | true |

This dataset is intentional:

- P04 detects a query that forgets the active condition.
- P05 detects a query that forgets the name prefix condition.
- P01 and P02 share the same name to verify the secondary sort criterion.
- Three matching results with page size 2 produce one full page and a final partial page.

With prefix Java, the result order is P01, P02, P03. Total matching elements is 3 even though the fixture contains 5 products.

Do not sort by auto-generated technical IDs to compare two stores. ID values and generation strategies can differ without invalidating the use case.

The fixture in this lesson has distinct SKUs. If the application requires system-wide SKU uniqueness, set up appropriate constraints or indexes in each store and test that invariant separately.

## 4. JPA Adapter

The following classes belong to package `com.example.catalog.jpa`. Each public type resides in an identically named file.

### 4.1. Persistence Model

~~~java
package com.example.catalog.jpa;

import com.example.catalog.core.ProductSeed;
import com.example.catalog.core.ProductView;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "catalog_product")
public class JpaProduct {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String sku;

    private String name;

    private boolean active;

    protected JpaProduct() {
    }

    public JpaProduct(ProductSeed seed) {
        this.sku = seed.sku();
        this.name = seed.name();
        this.active = seed.active();
    }

    public ProductView toView() {
        return new ProductView(sku, name);
    }
}
~~~

JPA uses field access because mapping annotations are placed on fields. Getters are not needed solely for queries to reference mapped properties.

ID strategy and mapping must match the SQL engine chosen for testing.

### 4.2. Repository and Adapter

~~~java
package com.example.catalog.jpa;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

public interface JpaProductRepository
        extends JpaRepository<JpaProduct, Long> {

    Page<JpaProduct> findByActiveTrueAndNameStartingWith(
        String prefix,
        Pageable pageable
    );
}
~~~

~~~java
package com.example.catalog.jpa;

import com.example.catalog.core.CatalogSearchPort;
import com.example.catalog.core.ProductView;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public class JpaCatalogAdapter implements CatalogSearchPort {

    private final JpaProductRepository repository;

    public JpaCatalogAdapter(JpaProductRepository repository) {
        this.repository = repository;
    }

    @Override
    public Page<ProductView> searchActiveByNamePrefix(
            String prefix,
            Pageable pageable) {

        return repository
            .findByActiveTrueAndNameStartingWith(
                prefix,
                pageable
            )
            .map(JpaProduct::toView);
    }
}
~~~

Conditions are applied in the query before pagination. The adapter uses Page.map to transform content while preserving pagination metadata.

Do not fetch a page of all products and then filter active items in Java. That approach fails to properly verify the contract for total matching elements.

## 5. MongoDB Adapter

Corresponding classes belong to package `com.example.catalog.mongo`.

### 5.1. Separate Persistence Model

~~~java
package com.example.catalog.mongo;

import com.example.catalog.core.ProductSeed;
import com.example.catalog.core.ProductView;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "catalog_products")
public class MongoProduct {

    @Id
    private String id;

    private String sku;

    private String name;

    private boolean active;

    protected MongoProduct() {
    }

    public MongoProduct(ProductSeed seed) {
        this.sku = seed.sku();
        this.name = seed.name();
        this.active = seed.active();
    }

    public ProductView toView() {
        return new ProductView(sku, name);
    }
}
~~~

There is no need to put both @Entity and @Document on the same class to reuse tests. Separate models keep each store's mapping and identifier clear.

### 5.2. Repository and Adapter

~~~java
package com.example.catalog.mongo;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface MongoProductRepository
        extends MongoRepository<MongoProduct, String> {

    Page<MongoProduct> findByActiveTrueAndNameStartingWith(
        String prefix,
        Pageable pageable
    );
}
~~~

~~~java
package com.example.catalog.mongo;

import com.example.catalog.core.CatalogSearchPort;
import com.example.catalog.core.ProductView;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public class MongoCatalogAdapter implements CatalogSearchPort {

    private final MongoProductRepository repository;

    public MongoCatalogAdapter(
            MongoProductRepository repository) {
        this.repository = repository;
    }

    @Override
    public Page<ProductView> searchActiveByNamePrefix(
            String prefix,
            Pageable pageable) {

        return repository
            .findByActiveTrueAndNameStartingWith(
                prefix,
                pageable
            )
            .map(MongoProduct::toView);
    }
}
~~~

Both repositories have similar method names, yet queries are generated and executed by two different modules. Actual results from real data sources provide the evidence that both adapters satisfy the contract under test.

## 6. Writing the Shared Contract Test Suite

The test suite depends on the port and business data. It knows nothing about JPA entities, MongoDB documents, or technical ID types.

File `CatalogSearchContract.java` in package `com.example.catalog.contract`:

~~~java
package com.example.catalog.contract;

import com.example.catalog.core.CatalogSearchPort;
import com.example.catalog.core.CatalogSearchService;
import com.example.catalog.core.ProductSeed;
import com.example.catalog.core.ProductView;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.domain.Page;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

public abstract class CatalogSearchContract {

    private CatalogSearchService service;

    protected abstract CatalogSearchPort searchPort();

    protected abstract void replaceFixture(
        List<ProductSeed> products
    );

    @BeforeEach
    protected void prepareFixture() {
        replaceFixture(List.of(
            new ProductSeed("P01", "Java Basics", true),
            new ProductSeed("P02", "Java Basics", true),
            new ProductSeed("P03", "Java Data", true),
            new ProductSeed("P04", "Java Legacy", false),
            new ProductSeed("P05", "Kotlin Intro", true)
        ));

        service = new CatalogSearchService(searchPort());
    }

    @Test
    protected void returnsOnlyActiveProductsWithPrefix() {
        Page<ProductView> result =
            service.search("Java", 0, 10);

        assertEquals(
            List.of("P01", "P02", "P03"),
            skus(result)
        );
        assertEquals(
            "Java Basics",
            result.getContent().get(0).name()
        );
        assertEquals(3L, result.getTotalElements());
    }

    @Test
    protected void keepsOrderAndMetadataAcrossPages() {
        Page<ProductView> first =
            service.search("Java", 0, 2);

        Page<ProductView> second =
            service.search("Java", 1, 2);

        assertEquals(List.of("P01", "P02"), skus(first));
        assertEquals(List.of("P03"), skus(second));

        assertEquals(3L, first.getTotalElements());
        assertEquals(3L, second.getTotalElements());
        assertEquals(2, first.getTotalPages());

        assertEquals(1, second.getNumber());
        assertEquals(2, second.getSize());
        assertEquals(1, second.getNumberOfElements());

        assertTrue(first.hasNext());
        assertFalse(second.hasNext());
    }

    @Test
    protected void returnsEmptyResultForMissingPrefix() {
        Page<ProductView> result =
            service.search("Rust", 0, 2);

        assertTrue(result.getContent().isEmpty());
        assertEquals(0L, result.getTotalElements());
    }

    @Test
    protected void keepsFilteredTotalForPageBeyondEnd() {
        Page<ProductView> result =
            service.search("Java", 2, 2);

        assertTrue(result.getContent().isEmpty());
        assertEquals(3L, result.getTotalElements());
    }

    private static List<String> skus(
            Page<ProductView> page) {

        return page.getContent().stream()
            .map(ProductView::sku)
            .toList();
    }
}
~~~

Making the test methods protected lets subclasses in other packages inherit the behavioral suite to execute. The two hooks supply only the port and fixture replacement; all expectations remain shared.

These tests target observable behavior:

- Correct filtered dataset.
- Correct DTO content.
- Correct ordering when names tie.
- Correct page boundaries and total element counts.
- Distinguishing zero matching results from requesting a page beyond the end.

They do not compare proxy classes, SQL query counts, or MongoDB query shapes.

## 7. Running the Same Contract in Two Separate Test Contexts

A suitable practical layout:

~~~text
catalog-core
    Port, service, ProductSeed, ProductView

catalog-contract-testkit
    CatalogSearchContract

catalog-jpa-it
    JPA model, repository, adapter, bootstrap, and JPA test

catalog-mongo-it
    MongoDB model, repository, adapter, bootstrap, and MongoDB test
~~~

Package the testkit as a library or test fixture usable by both test modules. The testkit needs Commons and JUnit Jupiter; each integration module needs Spring Boot test plus its respective store's dependencies.

In this layout, the JPA test module places only the JPA repository module on the classpath; the MongoDB test module places only the MongoDB repository module. That isolates adapter verification and avoids accidentally initializing an unrelated connection.

The full application containing both stores still needs a separate combined-configuration test. Two independent test suites do not replace verifying strict repository configuration, scanning, and injection in the real multi-store application.

### 7.1. JPA Bootstrap

~~~java
package com.example.catalog.jpa;

import com.example.catalog.core.CatalogSearchPort;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.autoconfigure.domain.EntityScan;
import org.springframework.context.annotation.Bean;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@SpringBootConfiguration
@EnableAutoConfiguration
@EntityScan(basePackageClasses = JpaProduct.class)
@EnableJpaRepositories(
    basePackageClasses = JpaProductRepository.class
)
public class JpaContractConfiguration {

    @Bean
    CatalogSearchPort searchPort(
            JpaProductRepository repository) {
        return new JpaCatalogAdapter(repository);
    }
}
~~~

Class executing the test suite:

~~~java
package com.example.catalog.jpa;

import com.example.catalog.contract.CatalogSearchContract;
import com.example.catalog.core.CatalogSearchPort;
import com.example.catalog.core.ProductSeed;
import java.util.List;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest(classes = JpaContractConfiguration.class)
@ActiveProfiles("jpa-contract")
public class JpaCatalogContractTest
        extends CatalogSearchContract {

    @Autowired
    private CatalogSearchPort port;

    @Autowired
    private JpaProductRepository repository;

    @Override
    protected CatalogSearchPort searchPort() {
        return port;
    }

    @Override
    protected void replaceFixture(
            List<ProductSeed> products) {

        repository.deleteAll();
        repository.saveAll(
            products.stream()
                .map(JpaProduct::new)
                .toList()
        );
    }
}
~~~

### 7.2. MongoDB Bootstrap

~~~java
package com.example.catalog.mongo;

import com.example.catalog.core.CatalogSearchPort;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.data.mongodb.repository.config.EnableMongoRepositories;

@SpringBootConfiguration
@EnableAutoConfiguration
@EnableMongoRepositories(
    basePackageClasses = MongoProductRepository.class
)
public class MongoContractConfiguration {

    @Bean
    CatalogSearchPort searchPort(
            MongoProductRepository repository) {
        return new MongoCatalogAdapter(repository);
    }
}
~~~

Class running the contract against MongoDB:

~~~java
package com.example.catalog.mongo;

import com.example.catalog.contract.CatalogSearchContract;
import com.example.catalog.core.CatalogSearchPort;
import com.example.catalog.core.ProductSeed;
import java.util.List;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest(classes = MongoContractConfiguration.class)
@ActiveProfiles("mongo-contract")
public class MongoCatalogContractTest
        extends CatalogSearchContract {

    @Autowired
    private CatalogSearchPort port;

    @Autowired
    private MongoProductRepository repository;

    @Override
    protected CatalogSearchPort searchPort() {
        return port;
    }

    @Override
    protected void replaceFixture(
            List<ProductSeed> products) {

        repository.deleteAll();
        repository.saveAll(
            products.stream()
                .map(MongoProduct::new)
                .toList()
        );
    }
}
~~~

The classes end with Test to match common test-discovery conventions. If a project uses IT names or a custom integration-test mechanism, the runner configuration must actually select those classes; an undiscovered test suite is not a PASS result.

## 8. Provisioning Reproducible Test Environments

Choose the SQL engine and MongoDB version matching the stores the application actually intends to support. Services can be provided via containers or a dedicated test environment.

With the Boot 3.x bootstrap above, JPA test configuration can be placed in the respective module's `application-jpa-contract.yml`:

~~~yaml
spring:
  datasource:
    url: ${CATALOG_TEST_JDBC_URL}
    username: ${CATALOG_TEST_JDBC_USER}
    password: ${CATALOG_TEST_JDBC_PASSWORD}

  jpa:
    hibernate:
      ddl-auto: create-drop
~~~

The JDBC driver for the chosen engine must be in test dependencies. Create-drop is only suitable when the database/schema is dedicated to the test suite and creating/dropping schema is permitted.

MongoDB configuration in `application-mongo-contract.yml`:

~~~yaml
spring:
  data:
    mongodb:
      uri: ${CATALOG_TEST_MONGODB_URI}
~~~

The URI must point to a database dedicated to the test run. Because the fixture uses deleteAll, that scope must be tightly controlled—never use a shared database holding other data.

Connection values must be provided explicitly. Do not add a silent fallback to a local database just so tests can start up.

Details to record alongside results:

| Information | Purpose |
| --- | --- |
| Spring Data modules and version set | Know the exact implementations verified. |
| Server engine and version | Avoid drawing conclusions from a substitute engine that differs from production. |
| Collation, read preference, or relevant read settings | Explain comparison semantics and data visibility. |
| Profiles and bootstrap configuration | Confirm the right adapter ran. |
| Discovered test count and per-store results | Avoid missing one branch while treating the entire suite as supported. |

Do not record credentials in reports. When saving configuration for reproducibility, record only properties and parameters appropriate for diagnostic purposes.

## 9. Fixtures, Transactions, and Data Visibility

### 9.1. Do Not Rely on Shared Rollback Across All Stores

The classes above use SpringBootTest and do not place @Transactional on the test class. SpringBootTest itself does not create a transaction around each test.

With typical JPA configuration, inherited write calls on the repository have corresponding transactions. Without an outer test transaction, the fixture can complete its write scopes before the service queries.

MongoDB does not automatically gain the same rollback mechanism just because JPA tests are often written with transactions. Fixtures must be cleaned within their own data scope.

This example tests queries and does not require multi-document MongoDB transactions. It assumes writes are acknowledged and reads target the primary consistently with the chosen environment.

### 9.2. Avoid Reading Back Only from Managed State

In JPA, the persistence context can hold already-managed entities. A test that mutates an entity and reads back the same instance may not verify the intended data path.

With the harness above, the fixture does not share an outer test transaction with the service call. Queries must actually execute through the adapter's repository and mapping.

If you change the harness to a test with an outer transaction, determine the need to flush, clear, or read in another scope according to your verification goal. Flush is not equivalent to commit.

### 9.3. Do Not Run Tests That Delete the Same Dataset in Parallel

Two tests calling deleteAll on the same database/schema or collection at once will wipe each other's fixtures.

Choose one of these organization strategies:

- Each run or test group has its own data source.
- Each case has its own namespace/data along with corresponding cleanup.
- Cases sharing a cleanup region execute sequentially.

Do not fix flakiness by relaxing assertions or adding a fixed sleep duration.

If you select a store where data becomes searchable via eventual consistency, the adapter fixture needs a store-appropriate synchronization mechanism or bounded wait condition. That must be an explicitly documented part of the test environment.

## 10. Which Expectations Are Shared, Which Must Be Separate?

| Group | Example | Organization |
| --- | --- | --- |
| Shared business contract | Active, prefix, ordering, DTO content, page metadata. | Same assertion suite for every adapter committed to support it. |
| Pure Java service checks | Rejecting null or blank prefix before calling port. | Fast single test for the service. |
| Mapping specifics | ID conversion, column/field names, nulls, and data types. | Per-adapter/store tests. |
| Constraints and concurrency | Unique indexes, optimistic locking, transactions. | Tests per store capabilities and contracts. |
| Performance | Indexes, count queries, deep pages, data volume. | Separate benchmark scenarios with representative data. |
| Multi-store configuration | Correct module scanning, right template/factory/manager. | Combined application context tests. |
| Multi-store write workflows | One side failing, synchronization, or data compensation. | Separate coordination flow tests. |

Do not re-run a null-prefix check against every database and treat it as proof that stores handle invalid input identically. If the service rejects before calling the port, that test never reaches the adapter.

Conversely, mocking a repository to return an expected Page only verifies how the service uses a mocked result. It does not verify derived queries, mappings, filters, or counts against a real data source.

## 11. Differences That Must Be Decided Before Expanding the Contract

### 11.1. Case Sensitivity, Diacritics, and Collation

ASCII data in the test suite helps isolate the baseline flow. If business logic requires case-insensitive or accent-insensitive name matching, add data capable of distinguishing those cases.

Do not assume IgnoreCase or an identical derived query name produces equivalent semantics across every engine and collation.

### 11.2. Null Values and Empty Strings

Nulls, empty strings, and missing document fields are not always stored and matched identically.

If a product name can be missing, the contract must specify whether it is excluded from results, where it sorts, and how the DTO represents it. Only then choose test data and corresponding mapping mechanisms.

### 11.3. Pagination and Concurrent Changes

The test suite keeps the fixture unchanged to verify page boundaries. It does not yet verify data inserted or deleted between two reads.

An ordering with a secondary criterion makes order deterministic, yet does not automatically create a snapshot across calls. If business logic needs stronger guarantees, add scenarios and an appropriate traversal strategy.

### 11.4. Supported Capability Set

JPA and MongoDB were chosen in this example because both can supply the Page contract for that query.

If you add a store that does not support the exact requirement, adjust the adapter design or supported contract. Do not skip the total-elements assertion for that store and still declare the same contract met.

A feature matrix helps express clearly: which cases are shared commitments, which are unsupported, and which have store-specific semantics.

## 12. Reading Errors by Layer, Not Bending Expectations to Mask Differences

| Observation | Investigation question |
| --- | --- |
| Test fails to start. | Are bootstrap, dependencies, connectivity, or mappings right? |
| One store has no test classes executed. | Did the runner discover the concrete class and inherited tests? |
| P04 appears in results. | Was the active condition included in the query? |
| P05 appears with prefix Java. | Does the query filter the name prefix properly? |
| P01/P02 order fluctuates inconsistently. | Was the secondary sku criterion passed and applied? |
| Content is right yet total equals 5. | Does count reflect the filter or is it counting the entire fixture? |
| Passes individually, fails as full suite. | Are shared fixtures, parallel execution, profiles, or contexts interfering? |
| JPA passes on H2 yet fails on target engine. | Which SQL semantics, collation, mapping, or settings differ? |
| MongoDB intermittently misses freshly seeded data. | Do read preference, write concern, and environment match assumptions? |

If an assertion reflects an agreed business requirement, its failure is diagnostic information to investigate. Never alter expected result lists per store just to make both report indicators turn green.

If the initial requirement was wrong or unclear, update the contract deliberately and then update all related adapters and expectations.

## 13. Practice Exercises

### Exercise 1: Adding a Case That Distinguishes Operators

Add a product named "Advanced Java" with active equal to true. Determine why that product is not returned when the prefix is Java.

This case distinguishes prefix matching from substring containment at any position.

### Exercise 2: Adding a Case-Insensitivity Requirement

Business logic wants "java" and "Java" to yield the same results. Write the data table and expectations first, then evaluate how each adapter implements the requirement.

Explain why changing test data alone without specifying collation or operators can produce an ungrounded test suite.

### Exercise 3: Adding a Third Store

List what should stay unchanged and what must be added:

- Shared contract and assertions.
- Mapping models, repositories, or query APIs.
- Fixtures and connection infrastructure.
- Data visibility mechanisms.
- Limitations or unmet capabilities.

Do not add a store-name branch inside shared assertions if the goal remains guaranteeing identical behavior.

### Exercise 4: Verifying the Combined Application

After both adapters pass the contract independently, design a context test for an application having both JPA and MongoDB.

Separately specify how to verify repositories belong to the right modules and how to verify a write use case coordinating both stores. Explain why the shared lookup suite does not automatically prove cross-store transactions are atomic.

A reusable test suite is valuable when it keeps business requirements constant while allowing each store its own mapping, data provisioning, and execution. A passing result confirms only the verified use case, data, and configuration; the scope of equivalence must be expanded through subsequent concrete contracts.