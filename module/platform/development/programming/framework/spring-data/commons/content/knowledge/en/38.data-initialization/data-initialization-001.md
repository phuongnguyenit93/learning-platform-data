# Repository populator and the purpose of loading sample data

## 1. Why does an application need sample data?

In the **Data Initialization** chapter of the **SPRING_DATA_COMMONS** module, a repository populator is a mechanism that loads objects into repositories from prepared resources, typically JSON or XML.

An application that only has a schema and repositories does not necessarily have data to observe behavior. A small sample dataset helps to:

- Open list screens without manually entering every record.
- Demonstrate CRUD operations and derived queries.
- Test filters, pagination, sorting, or projections against known data.
- Establish a reproducible initial state for demos and certain integration tests.
- Share the same learning scenario across a team.

For example, a catalog with two products having stable SKUs and different prices helps test a price-range query. Sample values are chosen to distinguish correct and incorrect results, rather than merely putting "a few rows" into the database.

The goal of a populator is to load data through the repository abstraction. It does not create schemas on its own, automatically resolve every relationship, or replace operational data management workflows.

## 2. Populator lives at the repository layer

High-level flow:

~~~mermaid
flowchart LR
    A["JSON or XML resource"] --> B["ResourceReader / Unmarshaller"]
    B --> C["Domain-typed object"]
    C --> D["Matching repository"]
    D --> E["save via data module"]
    E --> F["Store"]
~~~

Spring Data Commons provides an abstraction for loading at the repository layer instead of requiring data to be described in SQL. The documentation introduces JSON via Jackson and XML via Spring OXM. [Spring Data Repository Populators](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.repository-populators)

Reusability lies at the repository interface layer, not in a promise that every fixture will run unchanged on every store.

Differences that can still affect behavior include:

- Domain type mapping.
- ID generation strategy and new-entity detection.
- Converters and data types.
- How aggregates or relationships are saved.
- Transactions, constraints, and indexes.
- Callbacks or auditing actually applied by the module.

### 2.1. Core components

| Component | Responsibility |
| --- | --- |
| RepositoryPopulator | Contract for loading objects into a set of repositories |
| ResourceReader | Reads a resource into an object or collection of objects |
| ResourceReaderRepositoryPopulator | Combines a reader with repositories to perform loading |
| Corresponding FactoryBean | Configures the reader, resources, and lifecycle integration |
| Domain type repository | Executes the save operation according to the active module |

RepositoryPopulator receives the Repositories abstraction to look up repositories available in the context. Once an object is read, the infrastructure selects the repository handling that object's type. [RepositoryPopulator API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/init/RepositoryPopulator.html)

Do not think of a populator as a renamed SQL script runner. It goes through the object model and the repository save path.

## 3. Distinguishing from other initialization mechanisms

| Need | Mechanism to evaluate |
| --- | --- |
| Create tables, columns, constraints, indexes by version | Schema migration or the stack's schema mechanism |
| Insert data via database-specific SQL | Appropriate SQL data initialization or migration |
| Load sample objects through repositories | Repository populator |
| Data that must go through business use cases and invariants | Initializer purposefully calling services/domain |
| Per-test fixtures | Setup/fixtures for that specific test |
| Large data imports with progress tracking | A dedicated import pipeline |

A repository populator is not a migration tool with built-in version history and a run-once policy.

Similarly, mandatory reference data for every environment should not be treated as "demo data" just because it is written in JSON. Classify the purpose before choosing a loading mechanism.

If the application uses SQL, the schema must be created and ready before the save operation. Spring Boot has its own database initialization mechanisms and migration integrations; they need to be coordinated in the appropriate order. [Database initialization in Spring Boot](https://docs.spring.io/spring-boot/3.5/how-to/data-initialization.html)

## 4. A clearly scoped example

The example chooses:

- Java 17 or higher.
- Spring Data Commons 3.5.1 and Jackson 2.
- Spring Boot 3.5 to illustrate application configuration.
- Spring Data JDBC for concrete mapping.
- An empty demo/test database with the schema already ready.
- The sample-data profile explicitly enabled.

This is an illustrative baseline, not an assumption about a specific project's environment.

If moving to a line using Jackson 3, you must choose an API/factory and mapper configuration compatible with that Spring Data version. Do not pass a mapper from a different major version into the Jackson 2 factory in the example.

### 4.1. Simple domain type

~~~java
package com.example.seed;

import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Table;

@Table("catalog_product")
public class Product {

    @Id
    private Long id;

    private String sku;
    private String name;
    private BigDecimal price;

    public Product() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }
}
~~~

Table here belongs to relational mapping, while Id belongs to Spring Data. If using JPA or a document store, use the corresponding mapping; do not mix annotations across stacks.

The example chooses a class with a no-arg constructor and accessors to make JSON reading easy to observe. That is not a requirement that every domain type must be a Java bean; using other constructors, records, or converters must be verified against the actual mapper and module.

### 4.2. Repository

~~~java
package com.example.seed;

import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, Long> {

    Optional<Product> findBySku(String sku);

    List<Product> findByPriceLessThan(BigDecimal maximum);
}
~~~

The methods querying by SKU and price help verify sample data after loading, rather than just looking at startup logs.

### 4.3. Illustrative schema

With a SQL dialect supporting the corresponding syntax:

~~~sql
CREATE TABLE catalog_product (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(32) NOT NULL,
    name VARCHAR(120) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    CONSTRAINT uq_catalog_product_sku UNIQUE (sku)
);
~~~

The DDL must be adjusted for the chosen database and executed by the application's schema mechanism. The populator does not automatically create tables from JSON content.

## 5. JSON fixture and the meaning of _class

Assume the resource is located at sample-data/products.json on the classpath:

~~~json
[
  {
    "_class": "com.example.seed.Product",
    "sku": "SAMPLE_BOOK_01",
    "name": "Spring Data Handbook",
    "price": 125000.00
  },
  {
    "_class": "com.example.seed.Product",
    "sku": "SAMPLE_BOOK_02",
    "name": "Repository Practice",
    "price": 200000.00
  }
]
~~~

In the Jackson 2 reader of the illustrative version:

- _class is the default type key used to determine the class to instantiate.
- The value is a class name that the class loader can resolve.
- A JSON array is read into a collection of objects.
- Once objects are created, the populator passes them to the matching repository.

_class in this fixture is not a repository name or a table name. Nor is it a request to create a schema. [Spring Data Commons 3.5.1 JSON Reader](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/repository/init/Jackson2ResourceReader.java)

Do not assume that an alias used by a store when persisting data will automatically be a valid type name for the fixture reader. Check the contract of the reader in use.

### 5.1. Why doesn't the fixture set an ID?

The example uses backend-assigned IDs when saving new entities. Omitting the ID expresses the intent to create new records under the chosen mapping configuration.

However, this also means reloading does not automatically look up the existing product by SKU. The populator does not infer that SKU is a key for performing a merge.

Stable SKUs help tests and demos find the right object without hard-coding generated IDs. A unique constraint protects uniqueness at the schema level, but does not make the loader automatically skip duplicate records.

### 5.2. Type metadata couples the fixture to the Java model

If you change the package or rename Product, fixtures containing the old class name must also be updated.

This is one reason internal fixtures should not be assumed to be a long-term public exchange format. For import flows needing a contract independent of domain classes, use-case-specific DTOs and mappings may be more appropriate.

## 6. Controlled populator registration

The following configuration uses the application-provided Jackson 2 mapper, creates a separate copy for fixtures, and ignores only the _class metadata field on Product:

~~~java
package com.example.seed;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.springframework.boot.sql.init.dependency
        .DependsOnDatabaseInitialization;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.Resource;
import org.springframework.data.repository.init
        .Jackson2RepositoryPopulatorFactoryBean;

@Configuration(proxyBeanMethods = false)
@Profile("sample-data")
public class SampleDataConfiguration {

    @Bean
    @DependsOnDatabaseInitialization
    Jackson2RepositoryPopulatorFactoryBean productPopulator(
            ObjectMapper applicationMapper) {

        ObjectMapper fixtureMapper = applicationMapper.copy();
        fixtureMapper.enable(
                DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
        fixtureMapper.addMixIn(
                Product.class, FixtureMetadata.class);

        var factory = new Jackson2RepositoryPopulatorFactoryBean();
        factory.setMapper(fixtureMapper);
        factory.setResources(new Resource[] {
                new ClassPathResource("sample-data/products.json")
        });

        return factory;
    }

    @JsonIgnoreProperties("_class")
    abstract static class FixtureMetadata {
    }
}
~~~

Each public type in the example is understood to be a separate type in the same package.

Key points to note:

1. The sample-data profile ensures loading is enabled deliberately.
2. Resources are explicitly specified, making it clear which dataset will be loaded.
3. The mapper used for fixtures is not configured by directly mutating the shared mapper.
4. _class is used by the reader as metadata, while the mixin allows ignoring it when binding Product.
5. Other unknown fields, such as prcie instead of price, are rejected according to the chosen policy.
6. Schema initialization is a condition handled separately in the SQL/Boot example.

The factory has a setter for ObjectMapper and creates a Jackson2ResourceReader from that mapper. The default reader in the illustrative version ignores unknown properties; supplying your own mapper can change this behavior. Therefore, configure and test deliberately. [Jackson 2 Factory](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/repository/init/Jackson2RepositoryPopulatorFactoryBean.java)

DependsOnDatabaseInitialization expresses a dependency on database initialization within Boot integration. It does not create schemas and does not replace ordering management with custom initialization systems outside Boot's awareness. [DependsOnDatabaseInitialization API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/sql/init/dependency/DependsOnDatabaseInitialization.html)

There is no need to add EnableSpringDataWebSupport just to load this fixture. The populator feature is configured at the repository layer; other web examples in Spring Data do not mean this is an HTTP operation.

## 7. Execution timing in the lifecycle

With the 3.5.1 factory, population is invoked when the factory receives the ContextRefreshedEvent of the ApplicationContext it belongs to.

This integration path is not merely "calling save right when Java executes the Bean method." The factory creates the populator and participates in context event handling. [Factory lifecycle](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/repository/init/AbstractRepositoryPopulatorFactoryBean.java)

Consequences to account for:

- Repositories must be ready when loading runs.
- The store and required schemas/indexes must be usable.
- A service or endpoint used after initialization needs to know whether sample data has been loaded successfully.
- A new context or a lifecycle refresh can trigger another loading pass.

Do not treat ContextRefreshedEvent as a persistent history proving the fixture ran exactly once against this database.

In tests, data loaded at startup belongs to the context lifecycle. A transaction started separately for a test method does not automatically make previously loaded data roll back with the test.

## 8. Loading via repository does not mean running full use cases

ResourceReaderRepositoryPopulator reads the resource, retrieves each object, and then invokes the save operation through the appropriate repository invoker.

It does not implicitly call ProductService.create, does not send an HTTP request, and does not apply Valid from a controller. [Object reading and saving flow](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/repository/init/ResourceReaderRepositoryPopulator.java)

It is important to distinguish:

| Component | Automatically guaranteed by the populator? |
| --- | --- |
| Deserialize into object | Yes, via the configured reader |
| Select repository for domain type | Yes, via repository infrastructure |
| Business rules placed in service | Does not automatically pass through that service |
| Validation placed at controller | No controller request exists to trigger it |
| Repository mapping/converters | Depends on the actual save path and module |
| Module callbacks/auditing | Must be configured and verified for the specific module |
| Creating accounts, sending emails, triggering workflows | Not an automatic purpose of a populator |

If an aggregate is only valid after a sequence of use cases, loading an object directly may bypass important invariants or business side effects.

In that case, choose an initializer calling the appropriate domain/service or a fixture with its own contract. Do not put every rule into setters just so JSON looks like a complete creation command.

### 8.1. Validation must be verified separately

A mapper can reject unknown fields, but that does not automatically check all business constraints.

For example, a negative price can be deserialized into a type-valid BigDecimal. If the schema only declares NOT NULL and the domain does not validate price, loading can still persist an unwanted value.

Conversely, a store/provider may trigger validation in the save lifecycle according to its own configuration. Do not generalize one provider's behavior into a Commons guarantee.

A good fixture must be verified by meaningful acceptance conditions, not just by whether the JSON parses.

## 9. Re-running and idempotency are separate problems

Idempotency in this context means subsequent runs reach the intended target state without accidentally creating duplicates or corrupting data.

A standard populator does not automatically provide a universal business policy such as:

~~~text
If SKU does not exist, create it,
if it already exists, keep it as is,
if the price differs, report an error.
~~~

With the example's fixture, no ID is sent and the store assigns a new ID. A subsequent load on a non-empty database may attempt to create two more products. The unique constraint on SKU can cause that run to fail.

Do not assume that:

- Identical filenames will be remembered by the framework as already loaded.
- A profile can only run once.
- Having fixed IDs makes every module upsert safely by default.
- Adding a version field to the fixture always makes all saves compatible.
- count equal to 0 is a complete control mechanism for reloading.

### 9.1. Fixed IDs are not a universal solution

Save behavior also depends on new-entity detection and store capabilities. ID, version, Persistable, or custom strategies can alter the execution branch.

A fixture carrying assigned IDs may require different handling than a fixture leaving IDs null. Do not take a result observed on one backend and declare it a universal Spring Data merge mechanism.

### 9.2. Choosing a policy by environment

| Environment/need | Policy options |
| --- | --- |
| Demo on an isolated database recreated each time | Load fixture into a known empty state |
| Tests needing different data per case | Prepare fixtures at the appropriate test scope |
| Local environment needing data preserved across runs | Initializer with a business-key policy |
| Mandatory versioned reference data | Migration or data change management mechanism |
| Imports that can resume after failure | Import flow with progress tracking and retry |

An initializer keyed by business key still has to handle concurrency and store constraints. Checking exists then save does not prevent two processes from creating concurrently.

Do not put a full data wipe into a startup path just to "prevent duplicates" unless that is the explicitly defined policy for an isolated dedicated database.

## 10. Transactions and partial load states

By default, do not treat the entire set of resources as a single atomic transaction.

How save calls and transactions actually behave depends on the repository/module and surrounding transactions. The object-by-object loading mechanism does not automatically create a single shared transaction across all resources, all repositories, or multiple stores.

For example, given three syntactically valid JSON objects:

1. The first product saves successfully.
2. The second product saves successfully.
3. The third product violates a constraint on write.

Without an appropriate surrounding transaction, the first two records may remain even though startup reports an error.

A JSON read error in a subsequent resource can also occur after the previous resource has already been saved. Conversely, a reader may read/deserialize an entire resource before starting to save objects from that resource. Distinguish read-step failures from write-step failures; do not infer write order solely from a line's position in JSON.

### 10.1. Post-failure outcomes need a policy

Before using a populator for a specific scenario, answer:

- Should an error fail context initialization?
- Is data written before the error kept or rolled back?
- How does a retry handle a partial state?
- Can the target state be verified independently?
- Which repositories participate and do they share a transaction resource?

Do not simply catch all exceptions and continue running the application as if sample data were complete. A demo missing half its fixtures can lead to false conclusions about queries or screens under test.

If atomicity requirements exceed what the current loading path provides, use an appropriate transaction/import coordinator instead of attributing that expectation to the name RepositoryPopulator.

## 11. Relationships and resource ordering

The Product example was kept standalone to avoid resolving relationships across multiple aggregates in the first lesson.

For data with references:

- A child entity may need the parent entity's key.
- Store-generated IDs may not be known in the fixture file.
- How nested objects are saved varies by module and mapping.
- Database constraints may require a specific write order.
- Callbacks may alter state or metadata during save.

Do not assume the loader will automatically resolve an arbitrary dependency graph or reassign every reference by business key.

If using multiple resources where order matters, list them explicitly:

~~~java
factory.setResources(new Resource[] {
        new ClassPathResource("sample-data/categories.json"),
        new ClassPathResource("sample-data/products.json")
});
~~~

Actual types and relationships still must be designed properly. Resource ordering does not automatically resolve a reference to a newly generated ID unknown to the fixture.

Nor should you rely on naming files 01, 02 to assume every wildcard resource resolver always provides the required business order.

For aggregates with complex relationships, an initializer using services/domain can express intent and capture resulting IDs more clearly.

## 12. Testing sample data through real read behavior

Example integration test in a Boot application with a JDBC repository, test schema ready, and an isolated, empty database before the context is created:

~~~java
package com.example.seed;

import java.math.BigDecimal;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.ActiveProfiles;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

@SpringBootTest
@ActiveProfiles("sample-data")
@Import(SampleDataConfiguration.class)
class ProductSampleDataTest {

    @Autowired
    ProductRepository products;

    @Test
    void loadsExpectedProductsAndSupportsDerivedQuery() {
        Product first = products.findBySku("SAMPLE_BOOK_01")
                .orElseThrow();

        assertNotNull(first.getId());
        assertEquals("Spring Data Handbook", first.getName());
        assertEquals(0,
                new BigDecimal("125000.00")
                        .compareTo(first.getPrice()));

        List<String> cheaperSkus = products
                .findByPriceLessThan(new BigDecimal("150000.00"))
                .stream()
                .map(Product::getSku)
                .toList();

        assertEquals(List.of("SAMPLE_BOOK_01"), cheaperSkus);
        assertEquals(2L, products.count());
    }
}
~~~

Asserting count equal to 2 is only meaningful provided the test database contains solely this fixture and no other operation adds data. Do not use it on an uncontrolled shared database.

Testing by SKU avoids depending on auto-generated IDs. Price assertion uses BigDecimal value comparison instead of forcing exact JSON scale after a read/write round-trip.

The code snippets in this lesson illustrate test design; they do not confirm execution in any specific environment.

### 12.1. Recommended test matrix

| Case | What to verify |
| --- | --- |
| sample-data profile enabled | Resource is loaded and data reads back accurately |
| Profile not enabled | Fixture is not loaded merely because the file is on the classpath |
| Resource does not exist | Failure matches initialization policy |
| _class missing or wrong | Reader does not misinterpret the type |
| Misspelled property | Detected per the configured mapper policy |
| Constraint-violating value | Failure outcome and post-error state are understood |
| Reload on existing data | Behavior matches restart policy |
| Two processes initializing concurrently | Constraints/concurrency policy take effect |
| Object relationships | References and write order are correct |
| Auditing/version in use | Metadata matches the module and initialization context |
| Sample data for pagination/sorting | Values chosen suffice to distinguish results |

A mock repository merely recording that save was called does not prove mapping, converters, or store constraints work. Read-back integration tests are necessary evidence for the sample loading path.

Conversely, a passing context test does not mean all business use cases were executed: the populator can still bypass them straight through the repository.

## 13. JSON, XML, and reader configuration

JSON is usually easy to read for small fixtures. XML can be suitable when the application already has a corresponding OXM model and configuration.

In version 3.5.1:

| Option | Typical components |
| --- | --- |
| JSON with Jackson 2 | Jackson2RepositoryPopulatorFactoryBean and Jackson2ResourceReader |
| XML via Spring OXM | UnmarshallerRepositoryPopulatorFactoryBean and Unmarshaller |

The unmarshaller factory requires a configured Unmarshaller. It does not automatically infer the full JAXB/OXM setup from an arbitrary XML file. [Unmarshaller repository populator](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/repository/init/UnmarshallerRepositoryPopulatorFactoryBean.java)

Do not turn the _class rule from the JSON example into a mandatory assumption for every XML format. The reader and mapping mechanism determine how objects are created.

### 13.1. Choosing the right mapper for fixtures

If fixtures contain Instant, UUID, enums, or custom value objects, verify the mapper can read the chosen representation.

Creating a default ObjectMapper does not automatically include all application modules. Conversely, using the application mapper without checking its unknown-property policy can cause fixture behavior to shift with web customizations.

For readers traversing a JSON tree, large decimals must also be tested for precision through both tree reading and binding to the domain type. Do not look only at the final BigDecimal field type and ignore the pipeline before it.

Fixtures should only contain data from controlled sources. Type metadata lets the reader determine which class to instantiate, so do not treat this populator example as an untrusted JSON import endpoint.

If you need to accept user-supplied data, use an input contract, type restrictions, validation, and mapping suited to that import flow.

## 14. Designing a valuable sample dataset

A useful fixture does not need to be large, but each group of records should have a reason to exist.

Examples for learning repositories:

| Goal | Data to prepare |
| --- | --- |
| Derived query by price | Two or more values on either side of a threshold |
| Sorting with secondary key | Records sharing the same primary price or timestamp |
| Pagination | Enough items for multiple pages with a partial last page |
| Projection | Fields to expose and fields excluded from the response |
| Nullable field | Present and null values where the domain permits |
| Unicode | Deterministic Vietnamese strings |
| Auditing | Actor/timestamps matching the test configuration |

Do not add illustrative fields to real entities just to create more scenarios. The dataset should reflect the model and lesson objectives.

Practices that keep fixtures maintainable:

- Use clear, stable business keys so tests can look up data.
- Use synthetic data instead of real user information.
- Keep timestamps and values deterministic when they participate in assertions.
- Document assumptions about an empty database, schema, and profile.
- Update fixtures alongside domain/mapping changes.
- Check key values after loading, not just record counts.

If a fixture starts needing thousands of relationships, multiple business steps, retries, and granular error control, re-evaluate whether a simple populator is still the right abstraction.

## 15. Diagnosing common issues

| Symptom | Likely causes to check |
| --- | --- |
| Context fails to start because type is not found | Misspelled _class, missing class, or incompatible class loader |
| No repository found to save | Domain type is unmanaged or repository was not discovered |
| Table/column does not exist error | Schema is missing or mapping does not match |
| Resource reads but fields are null | Misspelled property, creator/accessor mismatch, or unsuitable mapper |
| First run succeeds, next run fails with duplicate error | No idempotency policy for a non-empty database |
| Data is only partially loaded | Write error mid-way and transaction does not span everything |
| Fixture does not appear in tests | Profile/configuration not loaded or test slice uses a different context |
| Tests pass individually, fail together | Shared database, context, or initialization data |
| Auditing has no actor | No actor defined for the startup path or auditing not configured |
| Valid JSON yet wrong business data | Populator bypassed expected service/domain rules |

A "reading resource" log only proves one step started. Distinguish reading, deserialization, calling save, and verifying data after saving.

The infrastructure may publish a RepositoriesPopulatedEvent after completing the population pass. That event does not replace business assertions or automatically prove atomicity across all participating resources.

## 16. Self-check

1. At which layer does a repository populator operate, and how does it differ from a SQL script runner?
2. Why is _class a domain type name rather than a table or repository name?
3. What issue can a fixture without IDs run into when reloaded?
4. Why do fixed IDs not automatically guarantee idempotency across all stores?
5. Does a populator automatically invoke controller validation or the product creation use case?
6. When the third object fails on write, can you conclude the first two objects were rolled back?
7. Why should you verify by querying the repository instead of only checking logs?
8. Does a test method's transaction automatically roll back data loaded earlier at startup?
9. When should you choose an initializer calling services or another migration/import mechanism?
10. How should data be prepared to test sorting and pagination meaningfully?

A repository populator provides a convenient way to get controlled sample data into repositories. Its value lies in reproducing a clear learning, demo, or test state, backed by explicit assumptions about schema, environment, storage lifecycle, and reload behavior.
