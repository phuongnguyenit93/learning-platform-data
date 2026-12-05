# Regression Testing with the Same Use-Case Suite Across Target Versions or Stores

## 1. Regressions Must Be Evaluated Against the Application Contract

In the **Testing** chapter of the **SPRING_DATA_COMMONS** module, a dependency or data-store change must be evaluated through the behaviors the application actually uses: CRUD, derived queries, pagination, sorting, projections, auditing, or custom fragments.

Successful application startup does not prove those behaviors remain intact. A query might execute while dropping a tenant condition, pagination order might shift, or a projection constructor might receive different data than before.

The idea behind a shared regression suite is:

~~~text
Same logical data + same actions + same expectations
                         |
          +--------------+--------------+
          |                             |
          v                             v
Pinned baseline config        Pinned candidate config
          |                             |
          v                             v
  Results and evidence          Results and evidence
          +--------------+--------------+
                         |
                         v
         Compare against application contract
~~~

The baseline configuration is a comparison reference, not the sole source of truth. If the old version already had a bug, preserving wrong behavior is not the goal of regression testing.

This lesson illustrates a catalog-reading contract using **Java 17, JUnit Jupiter, and Spring Boot 3.5**, with two adapters using **Spring Data JPA 3.5** and **Spring Data MongoDB 4.5**. These numbers define the example scope, not claims about the latest available versions.

## 2. Two Testing Axes to Distinguish

### 2.1. Same Store, Different Versions

For example, keep PostgreSQL and test data fixed while swapping the application's dependency set. The goal is detecting changes in mapping, query derivation, drivers, providers, or default configuration.

Each run must record the actual resolved dependency versions. Labels like “new” or “current” are insufficient to reproduce a defect.

Spring Data modules can carry different version numbers while belonging to the same release train. Use compatible dependency management/BOMs rather than pairing Commons, JPA, and MongoDB by superficially matching version numbers. See [Spring Data Commons Dependencies](https://docs.spring.io/spring-data/commons/reference/3.5/dependencies.html).

### 2.2. Same Use Case, Different Stores

For example, given the same requirement “list active products for a tenant, ordered and paginated,” one adapter uses JPA and another uses MongoDB.

What must match is the behavior promised to callers. Do not force SQL, BSON, index names, physical IDs, or internal access counts to match if they are not part of that contract.

Query capabilities and certain operators depend on the store. Commons provides abstractions, not a guarantee that every backend supports the identical query set. See [Defining Query Methods](https://docs.spring.io/spring-data/commons/reference/3.5/repositories/query-methods-details.html).

If a mandatory requirement cannot work properly on a candidate store, report that the target fails the requirement. Never drop that requirement from the test suite just to produce a green build.

## 3. Lock Down the Contract Before Building the Matrix

The illustrative use case has this contract:

- Return only active products belonging to the requested tenant.
- Sort ascending by `label`, then by `key` to break ties when labels match.
- Page numbers are 0-based.
- Total element count counts only products matching the filter conditions.
- A tenant with no data receives an empty list and total equal to 0.
- An out-of-range page receives an empty list while preserving the matching total count.

The fixture uses simple test-controlled keys and strings. For requirements involving Vietnamese text, diacritics, letter case, or collation, add specific data and expectations; an ASCII dataset does not prove those cases.

| Key | Tenant | Label | Active |
| --- | --- | --- | --- |
| A2 | north | Shared | true |
| A1 | north | Shared | true |
| A3 | north | Zulu | true |
| A4 | north | Hidden | false |
| B1 | south | Shared | true |

The two `Shared` records exercise the secondary sort key. The inactive record and alternate-tenant record catch missing filter conditions.

Never let the baseline implementation generate expected results on its own. Expectations must derive from requirements and fixtures, such as `A1`, `A2`, `A3` in that exact order.

## 4. Result Model and Test Harness Interface

The public types below reside in separate Java files. The shared package is `example.regression.contract`; JPA and MongoDB adapters sit in separate packages.

### 4.1. Input Data and View

~~~java
package example.regression.contract;

public record ProductSeed(
        String key,
        String tenant,
        String label,
        boolean active) {
}
~~~

~~~java
package example.regression.contract;

public record CatalogCard(String key, String label) {
}
~~~

~~~java
package example.regression.contract;

import java.util.List;
import java.util.function.Function;

import org.springframework.data.domain.Page;

public record SearchPage(
        List<CatalogCard> items,
        long total,
        int number,
        int size) {

    public SearchPage {
        items = List.copyOf(items);
    }

    public static <T> SearchPage from(
            Page<T> source,
            Function<T, CatalogCard> mapper) {

        return new SearchPage(
                source.getContent().stream()
                        .map(mapper)
                        .toList(),
                source.getTotalElements(),
                source.getNumber(),
                source.getSize());
    }
}
~~~

The conversion helper only reshapes the result. It does not re-filter, re-sort, or recompute totals to hide query bugs in an adapter.

### 4.2. Fixture Interface

~~~java
package example.regression.contract;

import java.util.List;

public interface CatalogHarness {

    void reset();

    void seed(List<ProductSeed> products);

    SearchPage searchActive(
            String tenant,
            int page,
            int size);
}
~~~

This is the harness interface for the illustrative test suite. `reset` and `seed` manage fixtures on an isolated test database; `searchActive` must go through the real repository.

In a project that already has a suitable application port, you can run the use case through that port. There is no need to invent a new abstraction solely to use contract tests.

## 5. Write the Shared Suite Using JUnit Jupiter

JUnit Jupiter allows tests and lifecycle methods to live in interface default methods. Concrete test classes implement the interface to rerun the exact same cases. See [Test Interfaces and Default Methods](https://docs.junit.org/5.12.2/user-guide/#writing-tests-test-interfaces-and-default-methods).

~~~java
package example.regression.contract;

import java.util.List;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

public interface CatalogRegressionContract {

    CatalogHarness harness();

    @BeforeEach
    default void seedScenario() {
        harness().reset();

        harness().seed(List.of(
                new ProductSeed(
                        "A2", "north", "Shared", true),
                new ProductSeed(
                        "A1", "north", "Shared", true),
                new ProductSeed(
                        "A3", "north", "Zulu", true),
                new ProductSeed(
                        "A4", "north", "Hidden", false),
                new ProductSeed(
                        "B1", "south", "Shared", true)));
    }

    @AfterEach
    default void cleanScenario() {
        harness().reset();
    }

    @Test
    default void filtersTenantAndActiveWithStableOrder() {
        SearchPage result =
                harness().searchActive("north", 0, 10);

        assertThat(result.items()).containsExactly(
                new CatalogCard("A1", "Shared"),
                new CatalogCard("A2", "Shared"),
                new CatalogCard("A3", "Zulu"));

        assertThat(result.total()).isEqualTo(3);
    }

    @Test
    default void returnsSecondPageAndTotal() {
        SearchPage result =
                harness().searchActive("north", 1, 2);

        assertThat(result.items()).containsExactly(
                new CatalogCard("A3", "Zulu"));

        assertThat(result.total()).isEqualTo(3);
        assertThat(result.number()).isEqualTo(1);
        assertThat(result.size()).isEqualTo(2);
    }

    @Test
    default void unknownTenantHasNoMatches() {
        SearchPage result =
                harness().searchActive("missing", 0, 2);

        assertThat(result.items()).isEmpty();
        assertThat(result.total()).isZero();
    }

    @Test
    default void pageBeyondEndKeepsMatchingTotal() {
        SearchPage result =
                harness().searchActive("north", 4, 2);

        assertThat(result.items()).isEmpty();
        assertThat(result.total()).isEqualTo(3);
        assertThat(result.number()).isEqualTo(4);
    }
}
~~~

The suite has no `if (mongo)` branch relaxing expectations. Shared read requirements are tested identically.

These cases protect the described read flow. They do not yet test update contracts, auditing, optimized projections, or concurrency; those requirements need additional cases.

If you run the same interface against a `Map`-backed fake, results only show that the fake satisfies the suite. To evaluate persistence regressions, each target configuration must use real repositories, mappings, and backends.

## 6. JPA Adapter for the Same Suite

The example uses a dedicated entity for JPA. Keys are provided directly by the fixture; do not compare sequences or auto-generated IDs across stores.

### 6.1. Entity and Repository

~~~java
package example.regression.jpa;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import example.regression.contract.ProductSeed;

@Entity
@Table(name = "catalog_regression_product")
public class JpaProduct {

    @Id
    @Column(name = "product_key")
    private String key;

    @Column(name = "tenant_key", nullable = false)
    private String tenant;

    @Column(name = "product_label", nullable = false)
    private String label;

    private boolean active;

    protected JpaProduct() {
    }

    public JpaProduct(ProductSeed source) {
        this.key = source.key();
        this.tenant = source.tenant();
        this.label = source.label();
        this.active = source.active();
    }

    public String getKey() {
        return key;
    }

    public String getLabel() {
        return label;
    }
}
~~~

~~~java
package example.regression.jpa;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

public interface JpaProductRepository
        extends JpaRepository<JpaProduct, String> {

    Page<JpaProduct> findByTenantAndActiveTrue(
            String tenant,
            Pageable pageable);
}
~~~

JPA uses field access based on the `@Id` annotation placement, so the example does not need getters on every field for query derivation to read metadata.

### 6.2. Contract Runner Class

~~~java
package example.regression.jpa;

import java.util.List;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

import example.regression.contract.CatalogCard;
import example.regression.contract.CatalogHarness;
import example.regression.contract.CatalogRegressionContract;
import example.regression.contract.ProductSeed;
import example.regression.contract.SearchPage;

@DataJpaTest(
        properties = "spring.jpa.hibernate.ddl-auto=create-drop")
@AutoConfigureTestDatabase(
        replace = AutoConfigureTestDatabase.Replace.NONE)
class JpaCatalogRegressionTest
        implements CatalogRegressionContract {

    @Autowired
    private JpaProductRepository repository;

    @Autowired
    private TestEntityManager entityManager;

    @Override
    public CatalogHarness harness() {
        return new CatalogHarness() {

            @Override
            public void reset() {
                repository.deleteAllInBatch();
                entityManager.clear();
            }

            @Override
            public void seed(List<ProductSeed> products) {
                products.forEach(source ->
                        entityManager.persist(
                                new JpaProduct(source)));

                entityManager.flush();
                entityManager.clear();
            }

            @Override
            public SearchPage searchActive(
                    String tenant,
                    int page,
                    int size) {

                Sort sort = Sort.by("label").ascending()
                        .and(Sort.by("key").ascending());

                var result =
                        repository.findByTenantAndActiveTrue(
                                tenant,
                                PageRequest.of(page, size, sort));

                return SearchPage.from(
                        result,
                        row -> new CatalogCard(
                                row.getKey(),
                                row.getLabel()));
            }
        };
    }
}
~~~

The test class requires a preconfigured test `DataSource`. `Replace.NONE` keeps that backend, preventing a PostgreSQL job from accidentally switching to an embedded database.

`@DataJpaTest` has test transactions enabled by default. See the [DataJpaTest API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/orm/jpa/DataJpaTest.html). The example uses flush/clear so queries do not merely observe entities still cached in the persistence context.

The auto-generated schema here serves a minimal read example. When real schema/migration compatibility is the goal, the job must use real migrations and corresponding schema settings.

## 7. Run the Exact Same Contract on MongoDB

MongoDB uses its own domain class, avoiding mixing persistence annotations of both stores onto the same type.

### 7.1. Document and Repository

~~~java
package example.regression.mongo;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

import example.regression.contract.ProductSeed;

@Document("catalog_regression_product")
public record MongoProduct(
        @Id String key,
        String tenant,
        String label,
        boolean active) {

    public static MongoProduct from(ProductSeed source) {
        return new MongoProduct(
                source.key(),
                source.tenant(),
                source.label(),
                source.active());
    }
}
~~~

~~~java
package example.regression.mongo;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface MongoProductRepository
        extends MongoRepository<MongoProduct, String> {

    Page<MongoProduct> findByTenantAndActiveTrue(
            String tenant,
            Pageable pageable);
}
~~~

Keys `A1`, `A2` in the fixture are test-controlled strings. There is no need to rely on `ObjectId` formats or auto-generated IDs to compare catalog behavior.

### 7.2. Contract Runner Class

~~~java
package example.regression.mongo;

import java.util.List;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.mongo.DataMongoTest;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

import example.regression.contract.CatalogCard;
import example.regression.contract.CatalogHarness;
import example.regression.contract.CatalogRegressionContract;
import example.regression.contract.ProductSeed;
import example.regression.contract.SearchPage;

@DataMongoTest
class MongoCatalogRegressionTest
        implements CatalogRegressionContract {

    @Autowired
    private MongoProductRepository repository;

    @Override
    public CatalogHarness harness() {
        return new CatalogHarness() {

            @Override
            public void reset() {
                repository.deleteAll();
            }

            @Override
            public void seed(List<ProductSeed> products) {
                repository.saveAll(
                        products.stream()
                                .map(MongoProduct::from)
                                .toList());
            }

            @Override
            public SearchPage searchActive(
                    String tenant,
                    int page,
                    int size) {

                Sort sort = Sort.by("label").ascending()
                        .and(Sort.by("key").ascending());

                var result =
                        repository.findByTenantAndActiveTrue(
                                tenant,
                                PageRequest.of(page, size, sort));

                return SearchPage.from(
                        result,
                        row -> new CatalogCard(
                                row.key(),
                                row.label()));
            }
        };
    }
}
~~~

`@DataMongoTest` focuses on MongoDB components; see the [DataMongoTest API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/data/mongo/DataMongoTest.html). The test class requires a configured test MongoDB connection.

The same four default test methods run with the exact same expected results. What differs is how fixtures are seeded, how real queries run, and how results are mapped to the view.

`reset` deletes data in a collection dedicated to this scenario. Do not rely on JPA's rollback to assume MongoDB is cleaned up the same way. When sharing a backend, use isolated namespaces/databases or equivalent isolation per job.

### 7.3. Keep Metadata Bound to the Right Module

If both JPA and MongoDB are present in the application, use store-specific repository base interfaces and domain annotations while controlling package scanning.

Do not turn a single domain class into both a JPA entity and a MongoDB document just to share test code. Rules for disambiguating repositories when multiple modules are present are described in [Defining Repository Interfaces](https://docs.spring.io/spring-data/commons/reference/3.5/repositories/definition.html).

The shared suite reuses behavioral checks and logical fixtures; physical mappings can remain independent.

## 8. Build a Reproducible Version Matrix

An illustrative matrix:

| Target | Dependency set | Store | Backend | Change under test |
| --- | --- | --- | --- | --- |
| JPA-A | Pinned baseline | JPA | PostgreSQL P0 | Comparison baseline |
| JPA-B | Pinned candidate | JPA | PostgreSQL P0 | Dependencies |
| MONGO-A | Pinned baseline | MongoDB | MongoDB M0 | Comparison baseline |
| MONGO-B | Pinned candidate | MongoDB | MongoDB M0 | Dependencies |
| JPA-C | Pinned candidate | JPA | PostgreSQL P1 | Backend version |
| MONGO-C | Pinned candidate | MongoDB | MongoDB M1 | Backend version |

`P0`/`P1` and `M0`/`M1` are planning placeholders. When implementing jobs, replace them with exact versions, image tags/digests, and chosen settings; never leave them as vague labels in real reports.

The first four targets evaluate dependency upgrades against each store's fixed backend. The last two evaluate backend upgrades while holding dependencies constant.

If you change JDK, framework, driver, and backend simultaneously in one run, a new bug is hard to attribute to its cause. When an entire group must change together for compatibility, record the changed group explicitly and add a valid control run when possible.

Do not build the full Cartesian product across all versions. Only include meaningful, compatible combinations that the project commits to supporting.

### 8.1. Each Combination Needs an Isolated Environment

Each job should have:

- Deterministic dependency set, JDK, and runtime configuration.
- Dedicated test backend or isolated data scope.
- The exact same revision of the contract and fixtures.
- The exact same selected mandatory case group.
- Connection details pointing to the right target backend.

Do not swap dependencies inside a single running application context to simulate two versions. Run separate classpaths/processes or isolated build environments per combination.

Testcontainers can provide real backends and manage test environment lifecycles; Boot supports service connections and containers managed as beans. See [Spring Boot Testcontainers](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html).

Running the same container image does not mean all backend configurations match. Timezones, collation, extensions, indexes, and replica/cluster modes can also affect behavior.

### 8.2. Separate Contract Code from Framework Integration Code

The four cases in the interface are the behavior to keep stable. Test slice annotations, package imports, or connection settings may need updates per platform version.

If an upgrade changes a test configuration API, you may adapt the environment-wiring layer to build on the new target. Do not casually alter business assertions while adjusting that configuration layer.

A compilation error in the integration test layer is an actionable outcome, not proof that the four cases ran and passed.

## 9. Classify Mandatory Capabilities vs. Extensions

The shared suite should not be watered down until only trivial operations remain. It must protect the requirements the application genuinely promises across all declared targets.

| Group | Example | How to organize |
| --- | --- | --- |
| Shared mandatory contract | Tenant, active, order, page, and total | Same cases, same expectations on every target |
| Application-wide extended contract | Projections, auditing, versioned updates | Add to shared suite when every target must satisfy them |
| Module-specific capability | JPA lock modes or store-specific queries | Dedicated suite for targets declaring support |
| Unmet target requirement | Candidate store cannot fulfill a mandatory requirement | Report as failing the target goal |
| Environment failure | Backend failed to start or lacks connectivity | Report as no behavioral result available |

JPA has lock metadata on repository methods; see [Spring Data JPA Locking](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/locking.html). Do not carry that annotation or expectation verbatim over to MongoDB simply because both have repositories.

Even optimistic locking requires checking operations alongside real settings. MongoDB documentation notes write-acknowledgment requirements for detecting version mismatches; see [Spring Data MongoDB Optimistic Locking](https://docs.spring.io/spring-data/mongodb/reference/4.5/mongodb/template-crud-operations.html#mongo-template.optimistic-locking).

If the application requires “updates from stale copies must be rejected,” use the same business scenario while setting up versions and execution conditions suited to each adapter. You do not have to assert identical physical exception names unless that is part of the public contract.

Never use a flag inferred by tests from a failing run to skip mandatory cases. Supported capabilities must be declared and evaluated upfront against target goals.

## 10. Choose Comparisons That Do Not Mask Regressions

### 10.1. Normalize Shape, Preserve Meaning

Converting an entity/document into `CatalogCard` normalizes shape. The following actions can mask bugs if they are not part of the contract:

- Re-sorting results in Java before asserting backend order.
- Re-filtering tenant in Java after the query returned data.
- Recomputing `total` from the fixture instead of reading query metadata.
- Lowercasing all strings to ignore collation differences.
- Truncating time components or rounding currency amounts when requirements forbid it.

If the application intentionally normalizes strings or precision before saving, test that exact rule and its published expectation. Do not add normalization solely inside the regression suite's comparator.

### 10.2. Compare Against Requirements First, Baseline Second

When JPA-A returns `A1, A2, A3` and JPA-B returns `A2, A1, A3`, the sorting test must pinpoint the tie-breaker regression.

When both return an extra `B1`, both violate the tenant condition. Comparing the two results for equality would miss that bug; assertions against the contract catch it.

Snapshots can help inspect differences, provided unstable fields are controlled. Never auto-update snapshots to accept new outputs without evaluating the meaning of the change.

### 10.3. Do Not Mix Performance Numbers into Functional Assertions

One target may issue more than one query for `Page`; another target may have a different mechanism for computing totals. When requirements only specify content and metadata, do not force statement counts to match.

If there are explicit requirements such as “do not load body” or “no per-row extra queries,” add store-appropriate measurements. Keep expectations anchored to data-usage constraints rather than demanding identical SQL and MongoDB commands.

Latency evaluation requires its own environment, load profile, and methodology. A container startup timeout does not prove the new version's query is slower.

## 11. Read Results Without Confusing Skips with Passes

Each target must report both environment health and the number of cases actually executed.

Sample report template for a job:

~~~text
TARGET=<combination name>
SOURCE_REVISION=<application revision>
CONTRACT_REVISION=<suite revision>
JDK=<actual version>
DEPENDENCIES=<resolved version set>
STORE=<actual module>
BACKEND=<detected version and configuration>
EXPECTED_SHARED_CASES=4
DISCOVERED_SHARED_CASES=<count found by runner>
PASSED=<passed count>
FAILED=<failed count>
SKIPPED_OR_ABORTED=<count not reaching conclusion>
SETUP_STATUS=<environment status>
~~~

This is a template for designing reports, not an execution log of the lesson's examples.

| Summary status | Meaning |
| --- | --- |
| PASS | Environment matches target; all mandatory cases discovered and passed |
| FAIL | Behavior violates contract or a mandatory check failed |
| BLOCKED | Behavior could not be evaluated because the environment was unavailable |
| UNSUPPORTED | An out-of-scope capability was explicitly identified |
| NOT_RUN | Case or target has not been executed |

`UNSUPPORTED` must never be used to turn a missing mandatory requirement into `PASS`. A target missing a mandatory requirement still fails to meet the application's goal.

With six targets and four shared cases in the example, the plan has 24 shared-case executions. If a runner discovers only a subset, investigate test filters, discovery, or job configuration even if all executed cases passed.

Also watch for dependencies failing to actually change: two jobs with different names resolving the exact same dependency versions do not form the intended comparison.

## 12. Handle Discrepancies Systematically

When a case fails, capture enough information to reproduce the exact combination, then classify:

1. **Environment:** wrong backend, missing schema/indexes, connection failure, or unready container.
2. **Framework integration:** repository bound to the wrong module, package scanning, converters, or test settings.
3. **Data differences:** null/missing handling, collation, numeric types, timezones, or precision.
4. **Behavioral regression:** query predicates, ordering, page metadata, mapping, or write behavior changed.
5. **Intentional contract change:** new requirement needs documenting and updating together with the matching test suite.

Shrink the fixture to find the root cause, while keeping the failing case in the regression suite. Once fixed, rerun both the relevant baseline and candidate configurations to confirm required behaviors remain intact.

Never catch exceptions and return an empty list just to keep tests green. Never downgrade `containsExactly` to a non-empty check when ordering and exact result sets remain required.

For transactional cases, pay special attention to transactions wrapping the test. Test-managed transactions can make the environment differ from the real application call path; see [Spring TestContext Transaction Management](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/tx.html).

A shared regression suite provides a consistent evaluation standard when upgrading versions or switching stores. Its value lies in an explicit contract, adapters executing real backends, and complete evidence for every target rather than a single green badge across the matrix.
